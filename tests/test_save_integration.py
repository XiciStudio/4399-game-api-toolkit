"""集成测试 — 真实账号的 save() round-trip。

⚠️ **这个测试会真的改 4399 账号的存档！**

启用方法::

    $env:RUN_SAVE_TEST = "1"
    python -m unittest tests.test_save_integration -v

测试流程（保证用户存档最终状态不变）：

1. 备份 index=0 的原始 blob + title
2. 备份：保存 raw blob 到 ``xici4399_backup_<index>.b64``
3. 解析：``decode_save_blob`` → XML 字符串 → ``parse_bqtj_save_xml`` → dict
4. 改：注入 ``__xici4399_test_marker__`` 字段
5. 编码：``dict_to_bqtj_save_xml`` → XML → ``encode_save_blob`` → blob
6. save：``client.save(0, new_blob, "test")``
7. 验证：``get_save_raw`` 拿回，确认 marker 存在
8. **恢复**：用第 1 步的 raw blob 再 save 一次
9. 最终验证：marker 消失，blob 与原始一致

如果中途任何步骤失败，会留下 ``xici4399_backup_*.b64`` 文件，用户可手动恢复。
"""

import os
import sys
import unittest

sys.path.insert(0, r"E:\Projects\Python\4399游戏相关")

from xici4399 import (
    GameID,
    Xici4399Client,
    decode_save_blob,
    dict_to_bqtj_save_xml,
    encode_save_blob,
    parse_bqtj_save_xml,
)

USERNAME = os.environ.get("XICI4399_TEST_USERNAME", "")
PASSWORD = os.environ.get("XICI4399_TEST_PASSWORD", "")
GAME_ID = "100027788"
TEST_INDEX = "0"
MARKER_KEY = "__xici4399_test_marker__"
MARKER_VAL = f"round-trip-{USERNAME or 'test'}"


def _backup_path(index: str) -> str:
    return os.path.join(
        r"E:\Projects\Python\4399游戏相关",
        f"xici4399_backup_{index}.b64",
    )


@unittest.skipUnless(
    os.environ.get("RUN_SAVE_TEST") == "1",
    "需要设置环境变量 RUN_SAVE_TEST=1 才运行（会真改 4399 存档）",
)
class TestSaveIntegration(unittest.TestCase):
    """真实账号 save() round-trip 测试。

    运行前必须设置：
        $env:RUN_SAVE_TEST = "1"
        $env:XICI4399_TEST_USERNAME = "your_username"
        $env:XICI4399_TEST_PASSWORD = "your_password"
    """

    def setUp(self):
        if not USERNAME or not PASSWORD:
            self.skipTest(
                "需要 XICI4399_TEST_USERNAME 和 XICI4399_TEST_PASSWORD 环境变量"
            )
        self.client = Xici4399Client(USERNAME, PASSWORD, GameID(GAME_ID), timeout=15)
        self.client.__enter__()
        try:
            self.client.get_uid()
            self.client.login()
        except Exception:
            self.client.__exit__(None, None, None)
            raise

    def tearDown(self):
        try:
            self.client.__exit__(None, None, None)
        except Exception:
            pass

    def test_save_round_trip_with_marker(self):
        """完整 round-trip：备份 → 改 → save → 验证 → 恢复 → 验证。"""
        print("\n" + "=" * 60)
        print("  真实账号 save() round-trip 测试")
        print("=" * 60)

        # 1. 拿原始 title
        saves = self.client.list_saves()
        original_title = None
        for s in saves:
            if s["index"] == TEST_INDEX:
                original_title = s.get("title", "")
                break
        self.assertIsNotNone(original_title, f"index {TEST_INDEX} not found in saves")
        print(f"\n  1. 原始 title: {original_title!r}")

        # 2. 备份原始 blob
        original_blob = self.client.get_save_raw(TEST_INDEX)
        with open(_backup_path(TEST_INDEX), "w", encoding="utf-8") as f:
            f.write(original_blob)
        print(f"  2. 备份: {_backup_path(TEST_INDEX)} ({len(original_blob)} chars)")

        # 3. 解码 → dict
        original_data = decode_save_blob(original_blob)
        self.assertIsInstance(original_data, str, "BQTJ 应该是 XML 字符串")
        save_dict = parse_bqtj_save_xml(original_data)
        print(f"  3. 解码: type=str, parse 后 {len(save_dict)} 个顶层字段")

        # 4. 注入 marker
        save_dict[MARKER_KEY] = MARKER_VAL
        modified_xml = dict_to_bqtj_save_xml(save_dict)
        modified_blob = encode_save_blob(modified_xml)
        print(f"  4. 修改: 注入 {MARKER_KEY}={MARKER_VAL!r}")

        # 5. save
        print(f"  5. 正在 save index={TEST_INDEX}...")
        test_title = original_title + " [xici4399-test]"
        ok = self.client.save(TEST_INDEX, modified_xml, test_title)
        self.assertTrue(ok, "save 失败（返回 False）")
        print("     save OK")

        # 6. 验证 marker 真的写进去了
        verify_blob = self.client.get_save_raw(TEST_INDEX)
        verify_data = decode_save_blob(verify_blob)
        verify_dict = parse_bqtj_save_xml(verify_data)
        # 看 list_saves 的 title 是不是也变了
        verify_saves = self.client.list_saves()
        for s in verify_saves:
            if s["index"] == TEST_INDEX:
                self.assertEqual(s["title"], test_title, "title 没更新")
                print(f"     title 已更新: {s['title']!r}")
                break
        self.assertEqual(
            verify_dict.get(MARKER_KEY),
            MARKER_VAL,
            f"marker 没写进去：实际 {verify_dict.get(MARKER_KEY)!r}",
        )
        print(f"     marker 已写入: {verify_dict[MARKER_KEY]!r}")

        # 7. 恢复 — 用原始 blob 重新 save
        print(f"  6. 正在恢复原状...")
        ok2 = self.client.save(TEST_INDEX, original_data, original_title)
        self.assertTrue(ok2, "恢复失败")
        print("     restore OK")

        # 8. 验证恢复成功（marker 消失，blob 与原始一致）
        restored_blob = self.client.get_save_raw(TEST_INDEX)
        # blob 字节级别可能因 AMF3 重编有微小差异，但 base64 字符串应该相同
        self.assertEqual(
            restored_blob,
            original_blob,
            "恢复后 blob 与原始不一致 — 用户的存档可能没完全还原！",
        )
        restored_dict = parse_bqtj_save_xml(decode_save_blob(restored_blob))
        self.assertNotIn(
            MARKER_KEY,
            restored_dict,
            "marker 还在 — 恢复没成功！",
        )
        # title 也应该恢复了
        final_saves = self.client.list_saves()
        for s in final_saves:
            if s["index"] == TEST_INDEX:
                self.assertEqual(s["title"], original_title, "title 没恢复")
                break
        print(f"     marker 已清除, title 恢复为 {original_title!r}")

        # 9. 清理备份
        try:
            os.remove(_backup_path(TEST_INDEX))
        except OSError:
            pass
        print(f"\n  ✓ round-trip OK — 用户存档完全恢复")

    def test_save_no_change(self):
        """不做任何修改，直接 save 同一份数据。

        注意：服务端对存档 blob 做归一化（重新压缩、可能加时间戳），
        所以 round-trip 后的 blob 字节级不会完全一致。
        这里只验证：
        1. save 接受
        2. save 后字段（顶层 keys + 关键字段）保持一致
        """
        print("\n" + "=" * 60)
        print("  真实账号 save() 无修改 round-trip（字段级校验）")
        print("=" * 60)

        saves = self.client.list_saves()
        original_title = None
        for s in saves:
            if s["index"] == TEST_INDEX:
                original_title = s.get("title", "")
                break
        self.assertIsNotNone(original_title)

        original_blob = self.client.get_save_raw(TEST_INDEX)
        original_data = decode_save_blob(original_blob)
        original_dict = parse_bqtj_save_xml(original_data)
        original_keys = set(original_dict.keys())

        # 不改任何字段，save 同一份
        ok = self.client.save(TEST_INDEX, original_data, original_title)
        self.assertTrue(ok, "save 失败")
        print(f"  save OK — title={original_title!r}")

        # 验证字段不丢
        verify_blob = self.client.get_save_raw(TEST_INDEX)
        verify_data = decode_save_blob(verify_blob)
        verify_dict = parse_bqtj_save_xml(verify_data)
        verify_keys = set(verify_dict.keys())
        self.assertEqual(original_keys, verify_keys, "顶层字段不匹配")
        # 关键字段不变
        for key in ('partner', 'wilder', 'vip', 'thingsBag', 'state', 'worldMap'):
            if key in original_dict:
                self.assertEqual(
                    original_dict[key],
                    verify_dict[key],
                    f"字段 {key!r} 变了",
                )
        print(f"  verify OK — 顶层字段 {len(original_keys)} 个全部保持，关键字段一致")
        print(f"  备注：blob 字节数 {len(original_blob)} -> {len(verify_blob)}（服务端归一化）")


if __name__ == "__main__":
    unittest.main()
