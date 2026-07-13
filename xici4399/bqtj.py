"""4399 爆枪突击存档 XML 解析器。

4399 爆枪突击存档的反序列化结果是 **XML 字符串**（AMF3 包装游戏自定义 XML），
不是直接的 dict。本模块把这段 XML 解析成嵌套 ``dict``，方便用户编辑字段后
重新编码上传。

XML 节点结构::

    <saveXml type="Object" game4399="true">
      <s type="Object" name="null">       <!-- 根 -->
        <s type="Object" name="partner">   <!-- 一组数据 -->
          <s type="Number" name="exploit">0</s>
          <s type="Array" name="aiArr">
            <s type="Object" name="null">
              <s type="Object" name="obj"/>
            </s>
          </s>
          ...
        </s>
      </s>
    </saveXml>

每个 ``<s>`` 节点带两个属性：

* ``type`` — 节点值的类型 (``Object`` / ``Array`` / ``Number`` / ``String`` / ``Boolean``)
* ``name`` — 字段名（在父节点内的 key）

文本内容是值。
"""

from __future__ import annotations

from typing import Any, Union
from xml.etree import ElementTree as ET

_XML_HEADER = '<?xml version="1.0" encoding="UTF-8"?>\n'

_TYPE_MAP = {
    "Number": lambda s: _to_number(s),
    "String": lambda s: s,
    "Boolean": lambda s: s.lower() == "true",
}


def _to_number(s: str) -> Union[int, float]:
    """把字符串解析成 int 或 float（根据是否有小数点）。"""
    s = (s or "").strip()
    try:
        return int(s)
    except ValueError:
        try:
            return float(s)
        except ValueError:
            return 0


def _node_to_value(node: ET.Element) -> Any:
    """递归把一个 ``<s>`` 节点转成 Python 值。

    空 ``Object`` 节点（如 ``<s type="Object" name="saveObj"/>``）返回 ``""``
    而不是 ``{}``，方便调用方判断"无子字段"。
    """
    ntype = node.get("type", "")
    name = node.get("name")

    if ntype == "Object":
        children = list(node)
        if not children:
            return node.text or ""
        return {child.get("name"): _node_to_value(child) for child in children}
    if ntype == "Array":
        return [_node_to_value(child) for child in node]
    if ntype in _TYPE_MAP:
        return _TYPE_MAP[ntype](node.text or "")

    # 未知类型：返回原始文本
    return node.text or ""


def parse_bqtj_save_xml(xml_text: str) -> dict[str, Any]:
    """把 BQTJ 存档 XML 字符串解析成嵌套 ``dict``。

    Args:
        xml_text: :func:`decode_save_blob` 返回的 XML 字符串。

    Returns:
        嵌套字典 — 外层 key 是字段名，value 是数字/字符串/数组/嵌套 dict。

    Raises:
        ValueError: 不是合法 XML 或结构不对。
    """
    if not xml_text.strip():
        raise ValueError("empty XML input")
    try:
        root = ET.fromstring(xml_text.strip())
    except ET.ParseError as exc:
        raise ValueError(f"invalid XML: {exc}") from exc

    # 根节点 <saveXml>，其下是一个 <s type="Object" name="null">
    # 那个 <s> 的内容才是真正的数据
    children = list(root)
    if not children:
        raise ValueError("XML root has no children")
    inner = children[0]
    if inner.get("type") != "Object":
        raise ValueError(
            f"expected <s type='Object'> under <saveXml>, got type={inner.get('type')!r}"
        )

    return {child.get("name"): _node_to_value(child) for child in inner}


def dict_to_bqtj_save_xml(data: dict[str, Any], *, root_name: str = "null") -> str:
    """把嵌套 ``dict`` 重新打包成 BQTJ 存档 XML 字符串。

    生成的 XML 与 :func:`parse_bqtj_save_xml` 的输入格式完全一致，
    可以直接用 :func:`xici4399.encode_save_blob` 再编码回 4399 接受的 blob。

    Args:
        data: 嵌套 dict（字段名 → 值）。
        root_name: 根 <s> 节点的 ``name`` 属性（默认 "null"）。

    Returns:
        完整 XML 字符串（带 ``<?xml ?>`` 头）。
    """
    root = ET.Element("saveXml", {"type": "Object", "game4399": "true"})
    inner = ET.SubElement(root, "s", {"type": "Object", "name": root_name})
    for key, val in data.items():
        _append_node(inner, key, val)
    ET.indent(root, space="  ")
    return _XML_HEADER + ET.tostring(root, encoding="unicode")


def _append_node(parent: ET.Element, name: str, value: Any) -> None:
    """把一个 (name, value) 追加到 parent 上。"""
    if isinstance(value, dict):
        node = ET.SubElement(parent, "s", {"type": "Object", "name": name})
        for k, v in value.items():
            _append_node(node, k, v)
    elif isinstance(value, list):
        node = ET.SubElement(parent, "s", {"type": "Array", "name": name})
        for item in value:
            # 数组元素 name 用 "null"（按 BQTJ 协议惯例）
            _append_node(node, "null", item)
    elif isinstance(value, bool):
        ET.SubElement(parent, "s", {
            "type": "Boolean", "name": name,
        }).text = "true" if value else "false"
    elif isinstance(value, (int, float)):
        ET.SubElement(parent, "s", {
            "type": "Number", "name": name,
        }).text = str(value)
    else:
        ET.SubElement(parent, "s", {
            "type": "String", "name": name,
        }).text = str(value)
