"""AMF3 + zlib + Base64 编解码。

4399 存档 / Boss 卡牌等数据结构采用这套三层编码：

* 最内层: Python 对象 → AMF3 字节
* 中间层: AMF3 字节 → zlib 压缩
* 最外层: 压缩结果 → Base64 字符串（ASCII 可打印）

本模块提供两个层级的 API：

* :func:`amf_decode` / :func:`amf_encode` — 仅 AMF3 ↔ bytes
* :func:`decode_save_blob` / :func:`encode_save_blob` — 完整 4399 三层编码
"""

from __future__ import annotations

import base64
import binascii
import zlib
from typing import Any, Union

import miniamf.amf3

from .exceptions import CodecError
from .types import SaveDict

_AMF3EmptyBytes = b""


def amf_decode(data: Union[bytes, bytearray, str]) -> Any:
    """从 AMF3 字节（或其 Base64 字符串形式）反序列化为 Python 对象。

    Args:
        data: AMF3 字节，或 Base64 字符串（会自动识别）。

    Returns:
        反序列化得到的 Python 对象（通常是 ``dict`` 或 ``list``）。

    Raises:
        CodecError: 输入不是合法 Base64 或 AMF3 字节流。
    """
    if isinstance(data, str):
        # 允许前后空白 / 换行（命令行管道经常附带 trailing \n）
        data = data.strip()
        try:
            raw = base64.b64decode(data, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise CodecError(f"invalid Base64 input: {exc}") from exc
    else:
        raw = bytes(data)

    try:
        arr = miniamf.amf3.ByteArray()
        arr.append(raw)
        return arr.readObject()
    except Exception as exc:  # miniamf 内部异常没有公共基类
        raise CodecError(f"AMF3 decode failed: {exc}") from exc


def amf_encode(obj: Any) -> bytes:
    """把 Python 对象序列化为 AMF3 字节。

    Args:
        obj: 任何 ``miniamf`` 支持的对象（dict / list / str / int / float / bool / None）。

    Returns:
        AMF3 编码后的字节。

    Raises:
        CodecError: 对象无法被 AMF3 序列化。
    """
    try:
        arr = miniamf.amf3.ByteArray()
        arr.writeObject(obj)
        return arr.encode()
    except Exception as exc:
        raise CodecError(f"AMF3 encode failed: {exc}") from exc


def decode_save_blob(blob: str) -> SaveDict:
    """把 4399 存档 blob 字符串（Base64 + zlib + AMF3）解码为 Python dict。

    解码顺序: Base64 → zlib → AMF3。

    Args:
        blob: 4399 接口返回的 Base64 字符串。

    Returns:
        存档的 Python 表示（通常是嵌套 dict）。

    Raises:
        CodecError: 任何一层解码失败。
    """
    try:
        compressed = base64.b64decode(blob.strip(), validate=True)
    except (ValueError, binascii.Error) as exc:
        raise CodecError(f"invalid Base64: {exc}") from exc

    try:
        inflated = zlib.decompress(compressed)
    except zlib.error as exc:
        raise CodecError(f"zlib decompress failed: {exc}") from exc

    try:
        arr = miniamf.amf3.ByteArray()
        arr.append(inflated)
        return arr.readObject()
    except Exception as exc:
        raise CodecError(f"AMF3 readObject failed: {exc}") from exc


def encode_save_blob(obj: SaveDict) -> str:
    """把 Python 对象编码为 4399 存档 blob 字符串（AMF3 + zlib + Base64）。

    编码顺序（与解码逆序）: AMF3 → zlib → Base64。

    Args:
        obj: 要编码的对象。

    Returns:
        ASCII 字符串形式的存档 blob，可直接 POST 到 4399 ``?ac=save`` 接口。
    """
    arr = miniamf.amf3.ByteArray()
    arr.writeObject(obj)
    amf3_bytes = arr.encode()
    compressed = zlib.compress(amf3_bytes)
    return base64.b64encode(compressed).decode("ascii")
