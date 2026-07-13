"""4399 私有签名算法。

⚠️ 这些函数实现的是 4399 私有 HTTP 协议中的签名 / 哈希算法，**仅供合法研究使用**。
所有函数都是纯函数（无 IO、无全局状态），便于单元测试。

算法小知识
==========

* 单次 MD5 → UTF-8 编码后取十六进制
* 三层嵌套 MD5 是 4399 大部分接口的 verify 通用套路
* ``title`` 字段需要先 ``.encode("gb2312").decode("utf-8")`` — 这是 4399
  协议实现中的 quirk，把中文按 GBK 编码再按 Latin-1 风格解码，保证某些
  旧版服务端能正确处理 title
"""

from __future__ import annotations

import hashlib
from typing import Union

from .types import GameID, Index, UID

#: 私有协议中夹在 ``gameid`` 之间的盐（39 字符版本；35 字符版本在
#: :file:`4399/4399.py` 出现过但服务端不识别）
_GAME_KEY_SALT = "LPislKLodlLKKOSNlSDOAADLKADJAOADALAklsd"

#: 私有 verify payload 的前后缀（见 4399 存档 API 反编译）
_VERIFY_PREFIX = "SDALPlsldlnSLWPElsdslSE"
_VERIFY_SUFFIX = "PKslsO"


def md5_hash(text: str) -> str:
    """对 UTF-8 文本计算单次 MD5 十六进制摘要。

    Examples:
        >>> md5_hash("hello")
        '5d41402abc4b2a76b9719d911017c592'
    """
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def double_md5(payload: str) -> str:
    """2 层嵌套 MD5（用于计算 gamekey）。

    公式: ``md5(md5(payload))``
    """
    return md5_hash(md5_hash(payload))


def triple_md5(payload: str) -> str:
    """3 层嵌套 MD5（用于 verify 签名）。

    公式: ``md5(md5(md5(payload)))``
    """
    return md5_hash(md5_hash(md5_hash(payload)))


def _process_title(title: str) -> str:
    """4399 协议 quirk：title 先用 GB2312 编码再按 UTF-8 解码（**用 ``replace`` 错误处理**）。

    实测（2026-07）：服务端校验 verify 时用的就是这个公式 —
    ``title.encode("gb2312").decode("utf-8", errors="replace")``。

    对纯 ASCII title 是恒等变换（GB2312 ⊂ ASCII ⊂ UTF-8）；
    对中文 title 会得到一串含 ``?`` 的字符串（GBK 字节无法用 UTF-8 解码的位被替换），
    这正是服务端期望的（hash 用的是字节流层面的等价）。

    之前我改过这个函数（v2.0.0 → 改成 ``decode("latin-1")``），导致 save 接口
    返回 "Error: verify error." — 改回 ``decode("utf-8", errors="replace")`` 后
    服务端接受。
    """
    if not title:
        return ""
    try:
        return title.encode("gb2312").decode("utf-8", errors="replace")
    except (UnicodeEncodeError, UnicodeDecodeError):
        # 非可编码字符（罕见）— 直接用原值，hash 会变，但不会崩
        return title


def compute_game_key(game_id: Union[GameID, str]) -> str:
    """根据 ``game_id`` 计算 16 字符的 gamekey。

    ⚠️ **算法关键**：4399 的 gamekey 是 **2 层 MD5**（不是 3 层！），
    用 39 字符盐（不是 35 字符）。35 字符的版本在 :file:`4399/4399.py` 出现过
    但服务端不识别（返回 "Error: game key error"）。

    公式: ``double_md5(gameid + SALT + gameid)[4:20]``

    Args:
        game_id: 4399 平台分配的数字游戏 ID。

    Returns:
        16 字符的 gamekey。

    Examples:
        >>> compute_game_key("100027788")
        '34008a2844a1a569'
    """
    return double_md5(f"{game_id}{_GAME_KEY_SALT}{game_id}")[4:20]


def compute_verify(
    index: Union[Index, str],
    game_key: str,
    data: str,
    title: str,
    uid: Union[UID, str],
    game_id: Union[GameID, str],
) -> str:
    """计算存档写入 / 列表的 verify 签名。

    Payload 拼接顺序: ``PREFIX + index + gamekey + data + title + uid + gameid + SUFFIX``
    Title 会先经过 :func:`_process_title` 转换。

    Args:
        index: 存档索引（列表请求传空串）。
        game_key: 由 :func:`compute_game_key` 算得。
        data: 存档 Base64 字符串（列表请求传空串）。
        title: 存档标题（列表请求传空串）。
        uid: 用户 ID。
        game_id: 游戏 ID。

    Returns:
        32 字符的十六进制 verify。
    """
    payload = (
        f"{_VERIFY_PREFIX}{index}{game_key}{data}"
        f"{_process_title(title)}{uid}{game_id}{_VERIFY_SUFFIX}"
    )
    return triple_md5(payload)


def compute_session_verify(
    game_key: str,
    uid: Union[UID, str],
    game_id: Union[GameID, str],
) -> str:
    """计算 ``get_session`` 接口的 verify（无 data / title / index）。

    Payload 顺序: ``PREFIX + gamekey + uid + gameid + SUFFIX``
    """
    return triple_md5(f"{_VERIFY_PREFIX}{game_key}{uid}{game_id}{_VERIFY_SUFFIX}")


def compute_data_verify(
    index: Union[Index, str],
    game_key: str,
    uid: Union[UID, str],
    game_id: Union[GameID, str],
) -> str:
    """计算 ``ranging.php/?ac=get`` 接口的 verify（无 data / title）。

    Payload 顺序: ``PREFIX + index + gamekey + uid + gameid + SUFFIX``
    """
    return triple_md5(f"{_VERIFY_PREFIX}{index}{game_key}{uid}{game_id}{_VERIFY_SUFFIX}")
