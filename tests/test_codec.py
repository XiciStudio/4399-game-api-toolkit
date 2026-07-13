"""Codec 模块测试。"""

import base64
import unittest
import zlib

from xici4399.codec import (
    amf_decode,
    amf_encode,
    decode_save_blob,
    encode_save_blob,
)
from xici4399.exceptions import CodecError


class TestAmfRoundTrip(unittest.TestCase):
    def test_dict_round_trip(self):
        obj = {"name": "TestPlayer", "level": 99, "items": ["sword", "shield"]}
        encoded = amf_encode(obj)
        decoded = amf_decode(encoded)
        self.assertEqual(decoded, obj)

    def test_nested_dict_round_trip(self):
        obj = {"player": {"money": 99999, "weapons": [{"id": 1}, {"id": 2}]}}
        encoded = amf_encode(obj)
        decoded = amf_decode(encoded)
        self.assertEqual(decoded, obj)

    def test_list_round_trip(self):
        obj = [1, 2, 3, "four", {"five": 5}]
        encoded = amf_encode(obj)
        decoded = amf_decode(encoded)
        self.assertEqual(decoded, obj)

    def test_int_round_trip(self):
        self.assertEqual(amf_decode(amf_encode(42)), 42)
        self.assertEqual(amf_decode(amf_encode(0)), 0)
        self.assertEqual(amf_decode(amf_encode(-1)), -1)

    def test_string_round_trip(self):
        self.assertEqual(amf_decode(amf_encode("hello")), "hello")
        self.assertEqual(amf_decode(amf_encode("")), "")

    def test_bool_round_trip(self):
        self.assertEqual(amf_decode(amf_encode(True)), True)
        self.assertEqual(amf_decode(amf_encode(False)), False)


class TestAmfDecodeBadInput(unittest.TestCase):
    def test_invalid_base64(self):
        with self.assertRaises(CodecError):
            amf_decode("not!valid!base64!@#")

    def test_valid_base64_but_not_amf3(self):
        # 合法 base64，但不是 AMF3 — 应该抛 CodecError
        junk = base64.b64encode(b"\xff\xff\xff\xff").decode()
        with self.assertRaises(CodecError):
            amf_decode(junk)


class TestAmfDecodeBytesInput(unittest.TestCase):
    def test_accepts_bytes(self):
        encoded_bytes = amf_encode({"k": "v"})
        decoded = amf_decode(encoded_bytes)
        self.assertEqual(decoded, {"k": "v"})

    def test_accepts_bytearray(self):
        encoded_bytes = amf_encode({"k": "v"})
        decoded = amf_decode(bytearray(encoded_bytes))
        self.assertEqual(decoded, {"k": "v"})


class TestSaveBlobRoundTrip(unittest.TestCase):
    def test_basic_dict(self):
        save = {"money": 99999, "level": 50, "weapons": ["gun1", "gun2"]}
        blob = encode_save_blob(save)
        decoded = decode_save_blob(blob)
        self.assertEqual(decoded, save)

    def test_blob_is_ascii(self):
        save = {"a": 1}
        blob = encode_save_blob(save)
        # Base64 输出必须是 ASCII 字符串
        self.assertTrue(all(ord(c) < 128 for c in blob))
        # 且必须能被 base64 解码
        base64.b64decode(blob)

    def test_blob_includes_zlib_compression(self):
        # 长重复字符串走 zlib 应该比 base64-only 短
        save = {"long": "A" * 1000}
        blob = encode_save_blob(save)
        # 估算下限：zlib 1000 个 A 应该 ≤ 30 字节，加上 base64 包装 ≤ 60 字节
        self.assertLess(len(blob), 100)

    def test_internals(self):
        # 验证中间步骤确实是 zlib + base64
        save = {"key": "value"}
        amf3 = amf_encode(save)
        compressed = zlib.compress(amf3)
        expected_blob = base64.b64encode(compressed).decode("ascii")
        actual_blob = encode_save_blob(save)
        self.assertEqual(actual_blob, expected_blob)


class TestDecodeSaveBlobBadInput(unittest.TestCase):
    def test_invalid_base64(self):
        with self.assertRaises(CodecError):
            decode_save_blob("not base64 @@@")

    def test_valid_base64_but_not_zlib(self):
        # 合法 base64 但不是 zlib
        junk = base64.b64encode(b"hello world").decode()
        with self.assertRaises(CodecError):
            decode_save_blob(junk)


if __name__ == "__main__":
    unittest.main()
