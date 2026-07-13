"""类型 & 异常模块测试。"""

import unittest

from xici4399 import (
    AuthError,
    CodecError,
    NetworkError,
    SignError,
    Xici4399Error,
    GameID,
    UID,
    Index,
    CookieJar,
)
from xici4399.exceptions import Xici4399Error as _Base


class TestNewTypes(unittest.TestCase):
    def test_game_id_constructor(self):
        gid = GameID("100027788")
        self.assertEqual(gid, "100027788")
        self.assertIsInstance(gid, str)

    def test_uid_constructor(self):
        u = UID("12345")
        self.assertEqual(u, "12345")

    def test_index_constructor(self):
        i = Index("0")
        self.assertEqual(i, "0")


class TestCookieJar(unittest.TestCase):
    def test_construction(self):
        jar = CookieJar({"a": "1", "b": "2"})
        self.assertEqual(dict(jar), {"a": "1", "b": "2"})

    def test_empty(self):
        jar = CookieJar({})
        self.assertEqual(dict(jar), {})


class TestExceptionHierarchy(unittest.TestCase):
    def test_all_subclass_of_base(self):
        self.assertTrue(issubclass(AuthError, Xici4399Error))
        self.assertTrue(issubclass(NetworkError, Xici4399Error))
        self.assertTrue(issubclass(SignError, Xici4399Error))
        self.assertTrue(issubclass(CodecError, Xici4399Error))

    def test_can_catch_all_with_base(self):
        for exc_cls in (AuthError, NetworkError, SignError, CodecError):
            with self.assertRaises(_Base):
                raise exc_cls("test")

    def test_messages(self):
        for exc_cls in (AuthError, NetworkError, SignError, CodecError):
            exc = exc_cls("custom message")
            self.assertIn("custom message", str(exc))


if __name__ == "__main__":
    unittest.main()
