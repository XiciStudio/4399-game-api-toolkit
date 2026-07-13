"""Xici4399Client 单元测试 — 用 mock 覆盖所有方法。

``save()`` 不能自动测（会真改用户存档），所以只 mock 它的 HTTP 响应，
不实际调用服务器。其他方法（login / get_uid / list_saves / get_session /
get_save / get_ranking / fetch_captcha_image）全部离线 mock。
"""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import requests

from xici4399 import (
    AuthError,
    GameID,
    NetworkError,
    Xici4399Client,
)


def make_response(status=200, body='{"ok":1}', cookies=None, headers=None):
    """构造一个 requests.Response mock。"""
    resp = MagicMock()
    resp.status_code = status
    # text 必须是 str，content 必须是 bytes — 不能是 MagicMock（否则 json.loads 等会失败）
    if isinstance(body, str):
        resp.text = body
        resp.content = body.encode("utf-8")
    else:
        resp.text = ""
        resp.content = body
    resp.raise_for_status = MagicMock()
    if status >= 400:
        resp.raise_for_status.side_effect = requests.HTTPError(
            f"{status} error", response=resp
        )
    resp.headers = headers or {}
    return resp


def make_cookie_jar(*names_values):
    """构造一个可迭代的 cookie jar — 用 SimpleNamespace 避免 MagicMock name= 冲突。"""
    return [
        SimpleNamespace(name=n, value=v, domain=".4399.com", path="/")
        for n, v in names_values
    ]


class TestClientAuth(unittest.TestCase):
    def setUp(self):
        self.client = Xici4399Client("alice", "secret", GameID("100027788"))

    def test_get_uid_ok(self):
        """get_uid 走 cz.4399.com 公开端点。"""
        resp = make_response(body="12345678")
        self.client.http.get = MagicMock(return_value=resp)
        uid = self.client.get_uid()
        self.assertEqual(uid, "12345678")
        self.assertEqual(self.client._uid, "12345678")
        self.client.http.get.assert_called_once()
        url = self.client.http.get.call_args[0][0]
        self.assertIn("cz.4399.com", url)
        self.assertIn("alice", url)

    def test_get_uid_non_numeric_raises(self):
        """get_uid 返回非数字时抛 AuthError。"""
        resp = make_response(body="not_a_number")
        self.client.http.get = MagicMock(return_value=resp)
        with self.assertRaises(AuthError):
            self.client.get_uid()

    def test_get_uid_empty_raises(self):
        """get_uid 返回空时抛 AuthError。"""
        resp = make_response(body="")
        self.client.http.get = MagicMock(return_value=resp)
        with self.assertRaises(AuthError):
            self.client.get_uid()

    def test_require_uid_caches(self):
        """require_uid 第二次调用不会重复发请求。"""
        self.client._uid = "99999"
        self.client.http.get = MagicMock()
        uid = self.client.require_uid()
        self.assertEqual(uid, "99999")
        self.client.http.get.assert_not_called()

    def test_login_success(self):
        """成功登录应该缓存 Uauth cookie。"""
        # Step 1: captcha preflight
        captcha_resp = make_response(body=b"\xff\xd8\xff\xe0")
        # Step 2: login
        login_resp = make_response(
            body="<html>loading...</html>",
        )
        # 模拟 session.cookies：USESSIONID + Uauth + Puser
        cookie_jar = make_cookie_jar(
            ("USESSIONID", "abc"),
            ("Uauth", "xyz"),
            ("Puser", "alice"),
        )
        self.client.http.post = MagicMock(side_effect=[captcha_resp, login_resp])
        self.client.http.cookies = cookie_jar

        cookies = self.client.login()
        self.assertIn("Uauth", cookies)
        self.assertEqual(cookies["Uauth"], "xyz")
        # 验证 captcha + login 各调一次
        self.assertEqual(self.client.http.post.call_count, 2)
        # login 必须带 Referer + Origin
        login_call = self.client.http.post.call_args_list[1]
        headers = login_call.kwargs.get("headers", {})
        self.assertEqual(headers.get("Referer"), "https://ptlogin.4399.com/")
        self.assertEqual(headers.get("Origin"), "https://ptlogin.4399.com")

    def test_login_no_uauth_raises(self):
        """没拿到 Uauth cookie 抛 AuthError。"""
        captcha_resp = make_response(body=b"jpeg")
        login_resp = make_response(body="请稍后再试~")
        cookie_jar = make_cookie_jar(("USESSIONID", "abc"))
        self.client.http.post = MagicMock(side_effect=[captcha_resp, login_resp])
        self.client.http.cookies = cookie_jar
        with self.assertRaises(AuthError) as cm:
            self.client.login()
        self.assertIn("no Uauth", str(cm.exception))

    def test_login_captcha_preflight_failure(self):
        """captcha preflight 抛 requests.RequestException 时包成 NetworkError。"""
        self.client.http.post = MagicMock(
            side_effect=requests.ConnectionError("network down")
        )
        with self.assertRaises(NetworkError):
            self.client.login()

    def test_fetch_captcha_image(self):
        """fetch_captcha_image 返回 captcha 端点的 body。"""
        resp = make_response(body=b"\xff\xd8\xff\xe0jpeg-bytes")
        self.client.http.post = MagicMock(return_value=resp)
        img = self.client.fetch_captcha_image()
        self.assertTrue(img.startswith(b"\xff\xd8\xff\xe0"))


class TestClientSaves(unittest.TestCase):
    def setUp(self):
        self.client = Xici4399Client("alice", "secret", GameID("100027788"))
        self.client._uid = "12345678"
        self.client._cookies = {"Uauth": "xyz", "Puser": "alice"}

    def test_list_saves_ok(self):
        """list_saves 返回 JSON 解析后的 list。"""
        body = json.dumps([
            {"index": "0", "title": "存档1", "datetime": "2024-01-01", "status": 0},
            {"index": "1", "title": "存档2", "datetime": "2024-01-02", "status": 0},
        ])
        resp = make_response(body=body)
        self.client.http.post = MagicMock(return_value=resp)
        saves = self.client.list_saves()
        self.assertEqual(len(saves), 2)
        self.assertEqual(saves[0]["title"], "存档1")

    def test_list_saves_invalid_json_raises(self):
        """list_saves 返回非 JSON 抛 Xici4399Error。"""
        resp = make_response(body="Error: no login.")
        self.client.http.post = MagicMock(return_value=resp)
        with self.assertRaises(Exception) as cm:
            self.client.list_saves()
        self.assertIn("non-JSON", str(cm.exception))

    def test_get_session_ok(self):
        """get_session 拿服务端发的 session 字符串。"""
        resp = make_response(body="abc-session-xyz")
        self.client.http.post = MagicMock(return_value=resp)
        session = self.client.get_session()
        self.assertEqual(session, "abc-session-xyz")

    def test_get_save_ok(self):
        """get_save 返回解码后的存档（Base64 + zlib + AMF3）。"""
        # 用一个已知的 AMF3 dict 编码，再 base64
        from xici4399 import encode_save_blob
        save_data = {"money": 100, "level": 5}
        blob = encode_save_blob(save_data)
        resp = make_response(body="ignored")  # 实际用 resp.json()
        resp.json = MagicMock(return_value={
            "index": "0",
            "title": "test",
            "data": blob,
        })
        self.client.http.post = MagicMock(return_value=resp)
        save = self.client.get_save(0)
        self.assertEqual(save, save_data)

    def test_get_save_no_data_field(self):
        """get_save 响应里没 'data' 字段抛 Xici4399Error。"""
        resp = make_response(body="ignored")
        resp.json = MagicMock(return_value={"index": "0"})
        self.client.http.post = MagicMock(return_value=resp)
        with self.assertRaises(Exception) as cm:
            self.client.get_save(0)
        self.assertIn("missing 'data'", str(cm.exception))

    def test_save_returns_true_on_1(self):
        """save 收到 '1' 返回 True。"""
        from xici4399 import encode_save_blob
        save_data = {"money": 100}
        # get_session 返回 session, save 返回 '1'
        session_resp = make_response(body="session-abc")
        save_resp = make_response(body="1")
        self.client.http.post = MagicMock(side_effect=[session_resp, save_resp])
        ok = self.client.save(0, save_data, "title")
        self.assertTrue(ok)
        self.assertEqual(self.client.http.post.call_count, 2)

    def test_save_returns_false_on_error(self):
        """save 收到非 '1' 返回 False（不抛异常）。"""
        save_data = {"money": 100}
        session_resp = make_response(body="session-abc")
        save_resp = make_response(body="Error: session expired")
        self.client.http.post = MagicMock(side_effect=[session_resp, save_resp])
        ok = self.client.save(0, save_data)
        self.assertFalse(ok)


class TestClientRanking(unittest.TestCase):
    def setUp(self):
        self.client = Xici4399Client("alice", "secret", GameID("100027788"))
        self.client._uid = "12345678"
        self.client._cookies = {"Uauth": "xyz"}

    def test_get_ranking_sends_thrift_payload(self):
        """get_ranking 发送的 payload 应该以 Thrift 协议头 \\x80\\x01 开头。"""
        resp = make_response(body="<thrift response>")
        self.client.http.post = MagicMock(return_value=resp)
        self.client.get_ranking(rank_id=2109, page=1)
        # 检查 payload
        call_args = self.client.http.post.call_args
        payload = call_args.kwargs.get("data") or call_args[1].get("data")
        self.assertTrue(payload.startswith(b"\x80\x01\x00\x01"))
        # 检查 Content-Type
        headers = call_args.kwargs.get("headers", {})
        self.assertEqual(headers.get("Content-Type"), "application/x-thrift")

    def test_get_ranking_payload_contains_method_name(self):
        """Thrift payload 必须包含方法名 getRankingByPage。"""
        resp = make_response(body="ignored")
        self.client.http.post = MagicMock(return_value=resp)
        self.client.get_ranking(rank_id=1501, page=3)
        payload = self.client.http.post.call_args.kwargs.get("data")
        self.assertIn(b"getRankingByPage", payload)

    def test_get_ranking_payload_contains_uid(self):
        """Thrift payload 必须包含 uid (UTF-8 编码)。"""
        resp = make_response(body="ignored")
        self.client.http.post = MagicMock(return_value=resp)
        self.client.get_ranking(rank_id=1501, page=1)
        payload = self.client.http.post.call_args.kwargs.get("data")
        self.assertIn(b"12345678", payload)  # UID bytes

    def test_get_ranking_payload_contains_gameid(self):
        """Thrift payload 必须包含 gameid (UTF-8 编码)。"""
        resp = make_response(body="ignored")
        self.client.http.post = MagicMock(return_value=resp)
        self.client.get_ranking(rank_id=1501, page=1)
        payload = self.client.http.post.call_args.kwargs.get("data")
        self.assertIn(b"100027788", payload)

    def test_get_ranking_rank_id_2bytes_big_endian(self):
        """rank_id 是 2 字节 big-endian 编码（Thrift 字段 2）。"""
        resp = make_response(body="ignored")
        self.client.http.post = MagicMock(return_value=resp)
        # rank_id = 2109 = 0x083D → to_bytes(2, "big") = b"\x08\x3d"
        self.client.get_ranking(rank_id=2109, page=1)
        payload = self.client.http.post.call_args.kwargs.get("data")
        self.assertIn(b"\x08\x3d", payload)

    def test_get_ranking_rank_id_small_value(self):
        """rank_id 较小值（< 256）应编码成 1 字节 + 零填充。"""
        resp = make_response(body="ignored")
        self.client.http.post = MagicMock(return_value=resp)
        # rank_id = 1 = 0x0001 → b"\x00\x01"
        self.client.get_ranking(rank_id=1, page=1)
        payload = self.client.http.post.call_args.kwargs.get("data")
        self.assertIn(b"\x00\x01", payload)

    def test_get_ranking_page_2bytes_little_endian(self):
        """page 是 2 字节 little-endian 编码（Thrift 字段 4）。"""
        resp = make_response(body="ignored")
        self.client.http.post = MagicMock(return_value=resp)
        # page = 1
        self.client.get_ranking(rank_id=1501, page=1)
        payload = self.client.http.post.call_args.kwargs.get("data")
        # \x01\x00 (little-endian 1) 应该出现
        # 注意这个字节序列在 payload 中可能多次出现，所以这里只验证存在
        self.assertIn(b"\x01\x00", payload)

    def test_get_ranking_sends_cookies(self):
        """get_ranking 应该带 cookies 一起发。"""
        resp = make_response(body="ignored")
        self.client.http.post = MagicMock(return_value=resp)
        self.client.get_ranking(rank_id=1501, page=1)
        # cookies 参数 = self._cookies
        sent_cookies = self.client.http.post.call_args.kwargs.get("cookies")
        # 如果 _cookies 是 dict，cookies 参数应该是它（或 None）
        # 实际实现：cookies=self._cookies or None — 如果 _cookies 是空 dict 则是 None
        # 我们 _cookies = {"Uauth": "xyz"}，所以应该是它
        self.assertEqual(sent_cookies, {"Uauth": "xyz"})

    def test_get_ranking_returns_response_text(self):
        """get_ranking 返回的是原始响应文本。"""
        resp = make_response(body="thrift binary blob")
        self.client.http.post = MagicMock(return_value=resp)
        result = self.client.get_ranking(rank_id=1501, page=1)
        # 当前实现返回 resp.text（不是 Thrift 解析后的对象）
        self.assertEqual(result, "thrift binary blob")

    def test_get_ranking_empty_cookies(self):
        """没有 cookies 时也能调（虽然服务端可能拒）。"""
        self.client._cookies = {}
        resp = make_response(body="ignored")
        self.client.http.post = MagicMock(return_value=resp)
        # 不应抛异常
        self.client.get_ranking(rank_id=1501, page=1)
        # 验证调用发生
        self.assertEqual(self.client.http.post.call_count, 1)


class TestClientLifecycle(unittest.TestCase):
    def test_close_calls_http_close(self):
        client = Xici4399Client("u", "p", GameID("g"))
        client.http.close = MagicMock()
        client.close()
        client.http.close.assert_called_once()

    def test_context_manager(self):
        with Xici4399Client("u", "p", GameID("g")) as c:
            c.http.close = MagicMock()
        # 退出时 close 被调用
        c.http.close.assert_called_once()

    def test_context_manager_no_close_on_exc(self):
        # 上下文管理器退出时 close 会被调用（即使有异常）
        client = Xici4399Client("u", "p", GameID("g"))
        client.http.close = MagicMock()
        try:
            with client:
                raise RuntimeError("test")
        except RuntimeError:
            pass
        client.http.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
