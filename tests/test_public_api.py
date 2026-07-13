"""冒烟测试 — 验证 import 路径 + 版本号。"""

import importlib
import unittest


class TestPublicAPI(unittest.TestCase):
    def test_import_top_level(self):
        import xici4399
        self.assertTrue(hasattr(xici4399, "__version__"))
        self.assertTrue(hasattr(xici4399, "Xici4399Client"))
        self.assertTrue(hasattr(xici4399, "amf_decode"))
        self.assertTrue(hasattr(xici4399, "amf_encode"))
        self.assertTrue(hasattr(xici4399, "decode_save_blob"))
        self.assertTrue(hasattr(xici4399, "encode_save_blob"))
        self.assertTrue(hasattr(xici4399, "compute_game_key"))
        self.assertTrue(hasattr(xici4399, "compute_verify"))
        self.assertTrue(hasattr(xici4399, "GameID"))
        self.assertTrue(hasattr(xici4399, "UID"))

    def test_all_list_matches(self):
        import xici4399
        # 至少检查关键的几个
        for name in (
            "Xici4399Client",
            "amf_decode", "amf_encode",
            "decode_save_blob", "encode_save_blob",
            "compute_game_key", "compute_verify",
            "GameID", "UID", "Index", "SaveDict", "CookieJar",
            "Xici4399Error", "AuthError", "NetworkError", "CodecError", "SignError",
        ):
            self.assertIn(name, xici4399.__all__, f"{name!r} missing from __all__")

    def test_submodule_imports(self):
        # 单独 import 各个子模块
        for mod in ("xici4399.client", "xici4399.codec",
                    "xici4399.signing", "xici4399.types",
                    "xici4399.exceptions", "xici4399._version"):
            importlib.import_module(mod)


class TestClientInstantiation(unittest.TestCase):
    def test_construct_no_network(self):
        from xici4399 import Xici4399Client, GameID
        client = Xici4399Client("user", "pass", GameID("100027788"))
        self.assertEqual(client.username, "user")
        self.assertEqual(client.password, "pass")
        self.assertEqual(client.game_id, "100027788")
        self.assertEqual(client.captcha, "")

    def test_context_manager(self):
        from xici4399 import Xici4399Client, GameID
        with Xici4399Client("u", "p", GameID("g")) as client:
            self.assertIsNotNone(client)

    def test_game_key_method(self):
        from xici4399 import Xici4399Client, GameID
        client = Xici4399Client("u", "p", GameID("100027788"))
        # 验证 game_key() 是 16 字符 hex
        key = client.game_key()
        self.assertEqual(len(key), 16)
        self.assertTrue(all(c in "0123456789abcdef" for c in key))


if __name__ == "__main__":
    unittest.main()
