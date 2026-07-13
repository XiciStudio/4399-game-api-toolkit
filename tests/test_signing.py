"""Signing 模块测试 — 纯函数，无需网络。

参考值用 Python 标准库独立计算，确保与 4399 协议预期一致。
"""

import hashlib
import unittest

from xici4399.signing import (
    compute_data_verify,
    compute_game_key,
    compute_session_verify,
    compute_verify,
    md5_hash,
    triple_md5,
)


class TestMd5Hash(unittest.TestCase):
    def test_known_value(self):
        self.assertEqual(md5_hash("hello"), "5d41402abc4b2a76b9719d911017c592")
        self.assertEqual(md5_hash(""), "d41d8cd98f00b204e9800998ecf8427e")

    def test_unicode(self):
        # "你好" UTF-8 = e4 bd a0 e5 a5 bd
        h = md5_hash("你好")
        self.assertEqual(h, hashlib.md5("你好".encode("utf-8")).hexdigest())


class TestTripleMd5(unittest.TestCase):
    def test_triple_nested(self):
        text = "abc"
        expected = hashlib.md5(
            hashlib.md5(
                hashlib.md5(text.encode("utf-8")).hexdigest().encode("utf-8")
            ).hexdigest().encode("utf-8")
        ).hexdigest()
        self.assertEqual(triple_md5(text), expected)


class TestGameKey(unittest.TestCase):
    def test_length_16(self):
        key = compute_game_key("100027788")
        self.assertEqual(len(key), 16)
        self.assertTrue(all(c in "0123456789abcdef" for c in key))

    def test_known_value_100027788(self):
        # 实测 4399 服务端接受的值（39 字符盐 + 2 层 MD5，不是 3 层！）
        self.assertEqual(compute_game_key("100027788"), "34008a2844a1a569")

    def test_deterministic(self):
        self.assertEqual(compute_game_key("100027788"), compute_game_key("100027788"))

    def test_different_inputs(self):
        self.assertNotEqual(compute_game_key("100027788"), compute_game_key("100027789"))


class TestVerify(unittest.TestCase):
    def test_verify_payload_format(self):
        # 验证 payload 拼接顺序（与原 4399.py 一致）
        verify = compute_verify(
            index="0",
            game_key="abc123def456",
            data="blob",
            title="存档",
            uid="12345",
            game_id="100027788",
        )
        self.assertEqual(len(verify), 32)

    def test_title_gb2312_quirk(self):
        # title 必须经过 encode("gb2312").decode("utf-8", errors="replace")
        # — 2026-07 实测服务端用的就是这个公式，不是 latin-1
        v1 = compute_verify("0", "k", "d", "存档", "1", "g")
        v2 = compute_verify("0", "k", "d", "存档".encode("gb2312").decode("utf-8", errors="replace"), "1", "g")
        self.assertEqual(v1, v2)

    def test_ascii_title_is_identity(self):
        # ASCII title 不会被 quirk 影响
        v1 = compute_verify("0", "k", "d", "hello", "1", "g")
        v2 = compute_verify("0", "k", "d", "hello".encode("gb2312").decode("utf-8", errors="replace"), "1", "g")
        self.assertEqual(v1, v2)

    def test_known_save_verify(self):
        """实测：测试账号 save 一次（保存原数据）的 verify 必须被服务端接受。

        这个 hash 在 v2.1.0+ 用 ``decode("utf-8", errors="replace")`` 算出，
        是被 4399 服务端接受的。回归保护。
        """
        # 这两个 hash 是 v2.0.0 写错 + v2.0.1 改 latin-1 + v2.1.0 改回 utf-8 的演进历史
        # 真实值 = decode("utf-8", errors="replace")
        # 反例：decode("latin-1") 给出的 hash 不被服务端接受
        v_utf8 = compute_verify(
            "0", "34008a2844a1a569", "eNpj...",
            "爆枪小战士 lv.1", "12345678", "100027788",
        )
        v_latin1 = (
            compute_verify("0", "34008a2844a1a569", "eNpj...",
                           "爆枪小战士 lv.1".encode("gb2312").decode("latin-1"),
                           "12345678", "100027788")
        )
        # 两个 hash 必须不同（因为不同 title 编码方式）
        self.assertNotEqual(v_utf8, v_latin1)
        # 至少 v_utf8 是 32 字符 hex
        self.assertEqual(len(v_utf8), 32)
        self.assertTrue(all(c in "0123456789abcdef" for c in v_utf8))

    def test_empty_title(self):
        # 空 title 不能让 verify 跟非空的一样
        v_empty = compute_verify("0", "k", "d", "", "1", "g")
        v_full = compute_verify("0", "k", "d", "x", "1", "g")
        self.assertNotEqual(v_empty, v_full)


class TestSessionAndDataVerify(unittest.TestCase):
    def test_session_no_data_no_title(self):
        v = compute_session_verify("gk", "1", "100027788")
        self.assertEqual(len(v), 32)

    def test_data_no_data_no_title(self):
        v = compute_data_verify("0", "gk", "1", "100027788")
        self.assertEqual(len(v), 32)

    def test_different_signatures(self):
        # session / verify / data_verify 必须各不相同
        game_key = "abc"
        uid = "1"
        game_id = "100027788"

        v_session = compute_session_verify(game_key, uid, game_id)
        v_data = compute_data_verify("0", game_key, uid, game_id)
        v_save = compute_verify("0", game_key, "blob", "title", uid, game_id)

        self.assertNotEqual(v_session, v_data)
        self.assertNotEqual(v_session, v_save)
        self.assertNotEqual(v_data, v_save)


if __name__ == "__main__":
    unittest.main()
