"""4399 平台存档 API 客户端。

:class:`Xici4399Client` 把所有 4399 平台 HTTP API 封装成一个
``requests.Session`` + 数据缓存的对象。

典型用法::

    from xici4399 import Xici4399Client, GameID

    client = Xici4399Client("alice", "secret", GameID("100027788"))
    client.login()
    saves = client.list_saves()                  # 拉存档列表
    data = client.get_save(0)                    # 取第 1 个存档
    data["money"] = 99999                        # 改
    ok = client.save(0, data, "无限金币版")        # 上传
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Union

import requests

from .codec import decode_save_blob, encode_save_blob
from .exceptions import AuthError, NetworkError, Xici4399Error
from .signing import (
    compute_data_verify,
    compute_game_key,
    compute_session_verify,
    compute_verify,
)
from .types import CookieJar, GameID, Index, SaveDict, UID

# ``http`` 字段接受任何带 ``post/get``/``cookies`` 属性的对象，便于 mock；
# 默认为 :class:`requests.Session`。完整协议定义见 :mod:`xici4399.types`。
HTTPFactory = Any

log = logging.getLogger(__name__)

# ---------- 端点常量 ----------

_HOST_LOGIN = "http://ptlogin.4399.com/ptlogin/login.do?v=1"
#: captcha 端点 — 必须在 login 前先访问一次拿到 ``USESSIONID`` cookie
#: （否则服务端会直接返回 "请稍后再试"）
_HOST_CAPTCHA = "https://ptlogin.4399.com/ptlogin/captcha.do?captchaId=captchaReq30f84742cd19694403"
_HOST_UID = "http://cz.4399.com/get_role_info.php?ac=cuid&uname={username}"
_HOST_SAVE_LIST = "https://save.api.4399.com/?ac=get_list"
_HOST_SAVE_GET = "https://save.api.4399.com/ranging.php/?ac=get"
_HOST_SAVE_UPLOAD = "http://save.api.4399.com/?ac=save"
_HOST_SESSION = "http://save.api.4399.com/?ac=get_session"

#: ptlogin 登录表单模板（URL-encoded 形式）
_LOGIN_FORM_TEMPLATE = (
    "loginFrom=uframe&postLoginHandler=default&layoutSelfAdapting=true"
    "&externalLogin=qq&displayMode=popup&layout=vertical&appId=www_home"
    "&gameId=&css=&redirectUrl=&sessionId=&mainDivId=popup_login_div"
    "&includeFcmInfo=false"
    "&userNameLabel=4399%E7%94%A8%E6%88%B7%E5%90%8D"
    "&userNameTip=%E8%AF%B7%E8%BE%93%E5%85%A54399%E7%94%A8%E6%88%B7%E5%90%8D"
    "&welcomeTip=%E6%AC%A2%E8%BF%8E%E5%9B%9E%E5%88%B04399"
    "&username={username}&password={password}&inputCaptcha={captcha}"
)

_DEFAULT_TIMEOUT: float = 15.0
_DEFAULT_SAVE_SLOTS = 8  # 4399 大多数游戏支持 8 个存档槽

# 4399 服务端会拒绝非浏览器 UA（实测 2026-07：默认 `python-requests/X.Y`
# 会被直接打回 "请稍后再试"）
_BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


def _build_browser_like_session() -> requests.Session:
    """构造一个伪装成 Chrome 120 的 requests.Session。

    4399 服务端的"请稍后再试"风控对脚本 UA 一律拦截。
    """
    sess = requests.Session()
    sess.headers.update({
        "User-Agent": _BROWSER_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    })
    return sess


# ---------- 客户端 ----------

@dataclass
class Xici4399Client:
    """4399 平台存档 API 客户端（线程不安全，每个线程/协程构造一个实例）。

    Attributes:
        username: 4399 平台用户名。
        password: 密码（明文，仅在内存中保留）。
        game_id: 游戏 ID。
        captcha: 登录验证码（如果服务端要求）。
        timeout: HTTP 超时秒数。
        http: 内部使用的 ``requests.Session``（默认新建）；可注入 mock 对象。
    """

    username: str
    password: str
    game_id: GameID
    captcha: str = ""
    timeout: float = _DEFAULT_TIMEOUT
    http: HTTPFactory = field(
        default_factory=lambda: _build_browser_like_session(),
        repr=False,
    )

    # 缓存
    _uid: UID | None = field(default=None, init=False, repr=False)
    _cookies: CookieJar = field(default_factory=dict, init=False, repr=False)

    # ----- 基础 -----

    def _post_form(
        self,
        url: str,
        data: dict[str, Any],
        *,
        use_cookies: bool = False,
    ) -> requests.Response:
        """统一的表单 POST，封装 timeout / raise_for_status / 错误转换。"""
        try:
            resp = self.http.post(
                url,
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                cookies=self._cookies if use_cookies else None,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            return resp
        except requests.HTTPError as exc:
            raise NetworkError(
                f"{exc.response.status_code} {exc.response.reason} from {url}"
            ) from exc
        except requests.RequestException as exc:
            raise NetworkError(f"request to {url} failed: {exc}") from exc

    def _post_raw(self, url: str, payload: bytes, headers: dict[str, str]) -> requests.Response:
        """发送 raw body（Thrift 排行榜用）。"""
        try:
            resp = self.http.post(
                url,
                data=payload,
                headers=headers,
                cookies=self._cookies or None,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            raise NetworkError(f"raw POST to {url} failed: {exc}") from exc

    # ----- 认证 -----

    def login(self) -> CookieJar:
        """通过 ptlogin 登录，把返回的 cookie 缓存到 ``self._cookies``。

        流程（4399 私有协议要求顺序，2026-07 实测）：

        1. 先访问 :data:`_HOST_CAPTCHA` 拿 ``USESSIONID`` cookie
        2. POST 登录表单，**必须带 ``Referer: https://ptlogin.4399.com/`` 和
           ``Origin: https://ptlogin.4399.com`` 头**（否则 4399 服务端返回
           202 + "请稍后再试"，是 CORS / 防盗链 检查）
        3. 成功标志：响应里有 ``Uauth`` cookie（4399 私有认证令牌）

        Returns:
            cookie 字典。

        Raises:
            AuthError: 登录失败。
            NetworkError: 网络层错误。
        """
        # Step 1: 访问 captcha 端点拿 USESSIONID cookie
        # （即便不填 inputCaptcha，也必须先建立这个会话）
        try:
            cap_resp = self.http.post(_HOST_CAPTCHA, timeout=self.timeout)
            cap_resp.raise_for_status()
        except requests.RequestException as exc:
            raise NetworkError(f"captcha preflight failed: {exc}") from exc

        # Step 2: POST 登录表单（必须带 Referer + Origin！）
        form = _LOGIN_FORM_TEMPLATE.format(
            username=self.username,
            password=self.password,
            captcha=self.captcha,
        )
        try:
            resp = self.http.post(
                _HOST_LOGIN,
                data=form,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Referer": "https://ptlogin.4399.com/",
                    "Origin": "https://ptlogin.4399.com",
                },
                timeout=self.timeout,
            )
            resp.raise_for_status()
        except requests.HTTPError as exc:
            raise NetworkError(
                f"{exc.response.status_code} {exc.response.reason} from {_HOST_LOGIN}"
            ) from exc
        except requests.RequestException as exc:
            raise NetworkError(f"login request failed: {exc}") from exc

        # Step 3: 收集 cookies
        self._cookies = CookieJar({c.name: c.value for c in self.http.cookies})
        log.debug("login attempt: cookies=%s", list(self._cookies))

        # 成功标志：Uauth cookie（4399 私有认证令牌）
        if not self._cookies or "Uauth" not in self._cookies:
            body_preview = resp.text[:80] if resp.text else ""
            raise AuthError(
                f"login failed (no Uauth cookie); response body starts with {body_preview!r}"
            )
        return self._cookies

    def fetch_captcha_image(self) -> bytes:
        """获取 captcha 图片的二进制数据（如果需要图形验证码）。

        Returns:
            JPEG 字节流，可以写到文件或交给 OCR。
        """
        try:
            resp = self.http.post(_HOST_CAPTCHA, timeout=self.timeout)
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise NetworkError(f"fetch_captcha_image failed: {exc}") from exc
        return resp.content

    def get_uid(self) -> UID:
        """通过用户名反查 UID（无需登录）。"""
        try:
            resp = self.http.get(
                _HOST_UID.format(username=self.username),
                timeout=self.timeout,
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise NetworkError(f"get_uid request failed: {exc}") from exc

        uid_text = resp.text.strip()
        if not uid_text.isdigit():
            raise AuthError(
                f"get_uid returned non-numeric text {uid_text!r} for user {self.username!r}"
            )
        self._uid = UID(uid_text)
        return self._uid

    def require_uid(self) -> UID:
        """获取 UID（必要时自动调用 :meth:`get_uid`）。"""
        if self._uid is None:
            return self.get_uid()
        return self._uid

    # ----- 存档 -----

    def game_key(self) -> str:
        """当前游戏的 16 字符 gamekey。"""
        return compute_game_key(self.game_id)

    def list_saves(self) -> list[dict[str, Any]]:
        """拉取当前用户当前游戏的存档列表。

        Returns:
            每条存档是 ``{"index": str, "title": str, "datetime": str, "status": int}`` 形式。

        Raises:
            NetworkError, AuthError, Xici4399Error: 各种失败。
        """
        uid = self.require_uid()
        game_key = self.game_key()
        verify = compute_verify("", game_key, "", "", uid, self.game_id)
        resp = self._post_form(
            _HOST_SAVE_LIST,
            data={"uid": uid, "verify": verify, "gameid": self.game_id, "gamekey": game_key},
            use_cookies=True,
        )
        try:
            return json.loads(resp.text)
        except json.JSONDecodeError as exc:
            raise Xici4399Error(f"list_saves returned non-JSON: {resp.text!r}") from exc

    def get_session(self) -> str:
        """向 ``?ac=get_session`` 申请一个写存档用的 session token。"""
        uid = self.require_uid()
        game_key = self.game_key()
        verify = compute_session_verify(game_key, uid, self.game_id)
        resp = self._post_form(
            _HOST_SESSION,
            data={"uid": uid, "gamekey": game_key, "verify": verify, "gameid": self.game_id},
        )
        return resp.text.strip()

    def get_save(self, index: Union[int, Index, str]) -> SaveDict:
        """下载并解码单个存档。

        Args:
            index: 0-based 存档索引（``0`` 到 ``7``）。

        Returns:
            解码后的存档对象（BQTJ 是 XML 字符串，其它游戏可能是 dict）。
        """
        blob = self.get_save_raw(index)
        return decode_save_blob(blob)

    def get_save_raw(self, index: Union[int, Index, str]) -> str:
        """下载单个存档的 **原始 Base64 blob**（不做 AMF3 解码）。

        用于 round-trip 测试、备份恢复、和对存档做原始分析。

        Args:
            index: 0-based 存档索引。

        Returns:
            Base64 字符串 — 可以直接传给 :func:`decode_save_blob` 或 :func:`save`。
        """
        uid = self.require_uid()
        game_key = self.game_key()
        idx = str(index)
        verify = compute_data_verify(idx, game_key, uid, self.game_id)
        resp = self._post_form(
            _HOST_SAVE_GET,
            data={
                "gameid": self.game_id,
                "verify": verify,
                "gamekey": game_key,
                "index": idx,
                "uid": uid,
            },
        )
        try:
            payload = resp.json()
        except json.JSONDecodeError as exc:
            raise Xici4399Error(f"get_save returned non-JSON: {resp.text!r}") from exc
        try:
            return payload["data"]
        except KeyError as exc:
            raise Xici4399Error(f"get_save response missing 'data': {payload!r}") from exc

    def save(
        self,
        index: Union[int, Index, str],
        data: SaveDict,
        title: str = "",
    ) -> bool:
        """上传 / 覆盖单个存档。

        Args:
            index: 0-based 索引。
            data: 存档数据（任意 AMF3 可序列化对象）。
            title: 存档标题。

        Returns:
            服务端返回 ``"1"`` 时为 ``True``，否则 ``False``（含错误信息时返回 ``False``）。
        """
        uid = self.require_uid()
        game_key = self.game_key()
        idx = str(index)
        blob = encode_save_blob(data)
        verify = compute_verify(idx, game_key, blob, title, uid, self.game_id)
        session = self.get_session()
        resp = self._post_form(
            _HOST_SAVE_UPLOAD,
            data={
                "index": idx,
                "data": blob,
                "gamekey": game_key,
                "verify": verify,
                "gameid": self.game_id,
                "uid": uid,
                "title": title,
                "session": session,
            },
            use_cookies=True,
        )
        return resp.text.strip() == "1"

    def get_ranking(
        self,
        rank_id: int,
        page: int = 1,
    ) -> str:
        """拉取排行榜（Thrift 二进制协议，返回原始响应文本）。

        Args:
            rank_id: 排行榜 ID（如 ``2109``）。
            page: 页码（从 1 开始）。

        Returns:
            原始响应文本 — 需要用 Thrift 解析器才能拿到结构化数据。
        """
        uid = self.require_uid()
        # 手工拼 Thrift payload (协议见 reverse engineering)
        payload = (
            b"\x80\x01\x00\x01\x00\x00\x00\x10getRankingByPage"
            b"\x00\x00\x00\x00\x0c\x00\x01\x0b\x00\x01\x00\x00\x00\n"
            + uid.encode("utf-8")
            + b"\x0b\x00\x02\x00\x00\x00\t"
            + self.game_id.encode("utf-8")
            + b"\x00\x08\x00\x02\x00\x00"
            + rank_id.to_bytes(2, "big")
            + b"\x08\x00\x03\x00\x00\x00\n\x08\x00\x04\x00\x00\x00"
            + page.to_bytes(2, "little")
            + b"\x00"
        )
        # 把 cookie 字典序列化成 ``k=v; k=v`` 形式
        cookie_str = "; ".join(f"{k}={v}" for k, v in self._cookies.items()) or None
        headers = {
            "Content-Type": "application/x-thrift",
            "Accept": "*/*",
            "User-Agent": "Mozilla/4.0 (compatible; MSIE 9.0; Windows NT 6.1)",
        }
        resp = self._post_raw(
            "http://save.api.4399.com/rank/FlashScoreApi",
            payload,
            {**headers, **({"Cookie": cookie_str} if cookie_str else {})},
        )
        return resp.text

    # ----- 上下文 -----

    def close(self) -> None:
        """关闭底层 HTTP 连接。"""
        close = getattr(self.http, "close", None)
        if callable(close):
            close()

    def __enter__(self) -> "Xici4399Client":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()
