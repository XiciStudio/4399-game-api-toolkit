"""BQTJ XML 解析测试。"""
import unittest

from xici4399.bqtj import (
    dict_to_bqtj_save_xml,
    parse_bqtj_save_xml,
)

# 一段真实 BQTJ 存档的开头（截取自 debug_save_blob.py）
REAL_XML = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<saveXml type="Object" game4399="true">'
    '<s type="Object" name="null">'
    '<s type="Object" name="partner">'
    '<s type="Number" name="exploit">0</s>'
    '<s type="Number" name="aiIndex">0</s>'
    '<s type="Object" name="ability">'
    '<s type="Object" name="saveObj"/>'
    '</s>'
    '<s type="Array" name="aiArr">'
    '<s type="Object" name="null">'
    '<s type="Object" name="obj"/>'
    '</s>'
    '</s>'
    '</s>'
    '<s type="Number" name="money">12345</s>'
    '<s type="String" name="name">TestPlayer</s>'
    '<s type="Boolean" name="vip">true</s>'
    '</s>'
    '</saveXml>'
)


class TestParseBqtjSaveXml(unittest.TestCase):
    def setUp(self):
        self.data = parse_bqtj_save_xml(REAL_XML)

    def test_real_xml(self):
        self.assertIn("partner", self.data)
        self.assertEqual(self.data["partner"]["exploit"], 0)
        self.assertEqual(self.data["partner"]["aiIndex"], 0)
        self.assertEqual(self.data["money"], 12345)
        self.assertEqual(self.data["name"], "TestPlayer")
        self.assertEqual(self.data["vip"], True)

    def test_nested_object(self):
        self.assertEqual(self.data["partner"]["ability"], {"saveObj": ""})

    def test_array(self):
        ai_arr = self.data["partner"]["aiArr"]
        self.assertEqual(len(ai_arr), 1)
        self.assertEqual(ai_arr[0], {"obj": ""})


class TestDictToBqtjSaveXml(unittest.TestCase):
    def test_simple_dict(self):
        data = {
            "money": 99999,
            "name": "test",
            "vip": False,
            "partner": {
                "exploit": 100,
            },
        }
        xml = dict_to_bqtj_save_xml(data)
        self.assertIn("<saveXml", xml)
        self.assertIn('name="money">99999', xml)
        self.assertIn('name="vip">false', xml)

    def test_round_trip(self):
        data = {
            "money": 12345,
            "name": "TestPlayer",
            "vip": True,
            "partner": {
                "exploit": 0,
                "aiArr": [{"obj": ""}],
            },
        }
        xml = dict_to_bqtj_save_xml(data)
        parsed = parse_bqtj_save_xml(xml)
        self.assertEqual(parsed["money"], 12345)
        self.assertEqual(parsed["name"], "TestPlayer")
        self.assertEqual(parsed["vip"], True)
        self.assertEqual(parsed["partner"]["exploit"], 0)
        self.assertEqual(parsed["partner"]["aiArr"][0], {"obj": ""})


class TestEdgeCases(unittest.TestCase):
    def test_empty_input_raises(self):
        with self.assertRaises(ValueError):
            parse_bqtj_save_xml("")

    def test_invalid_xml_raises(self):
        with self.assertRaises(ValueError):
            parse_bqtj_save_xml("not xml at all <<<")

    def test_number_with_float(self):
        xml = (
            '<?xml version="1.0"?><saveXml type="Object" game4399="true">'
            '<s type="Object" name="null">'
            '<s type="Number" name="hp">3.14</s>'
            '</s></saveXml>'
        )
        data = parse_bqtj_save_xml(xml)
        self.assertEqual(data["hp"], 3.14)


if __name__ == "__main__":
    unittest.main()
