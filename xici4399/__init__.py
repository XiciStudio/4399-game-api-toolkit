"""xici4399 — 4399 平台存档 API 与 AMF3 编解码整合库。

整合自原项目中的两个零散模块：

* :mod:`4399.4399`  — 4399 平台 HTTP API（登录 / UID / 存档 / 排行榜）
* :mod:`编码_zilb_Base64.Codec` — AMF3 + zlib + Base64 编解码

设计原则：

* **100% 算法兼容** — 签名 payload 顺序、MD5 次数、压缩/编码顺序与原实现完全一致
* **类型驱动** — 全部公共 API 带类型提示，``GameID``/``UID``/``Index`` 用 NewType 强类型
* **错误分层** — 单一基类 :class:`Xici4399Error`，按失败原因细分
* **离线可测** — 签名与编解码模块是纯函数，无网络依赖
* **可注入** — :class:`Xici4399Client` 接受自定义 ``requests.Session``，方便 mock 测试
"""

from ._version import __version__
from .bqtj import dict_to_bqtj_save_xml, parse_bqtj_save_xml
from .client import Xici4399Client
from .codec import amf_decode, amf_encode, decode_save_blob, encode_save_blob
from .exceptions import (
    AuthError,
    CodecError,
    NetworkError,
    SignError,
    Xici4399Error,
)
from .signing import (
    compute_data_verify,
    compute_game_key,
    compute_session_verify,
    compute_verify,
    double_md5,
    md5_hash,
    triple_md5,
)
from .types import CookieJar, GameID, Index, SaveDict, UID

__all__ = [
    "__version__",
    # client
    "Xici4399Client",
    # codec
    "amf_decode", "amf_encode", "decode_save_blob", "encode_save_blob",
    # bqtj (XML 解析)
    "parse_bqtj_save_xml", "dict_to_bqtj_save_xml",
    # signing
    "md5_hash", "double_md5", "triple_md5",
    "compute_game_key", "compute_verify",
    "compute_session_verify", "compute_data_verify",
    # types
    "GameID", "UID", "Index", "SaveDict", "CookieJar",
    # exceptions
    "Xici4399Error", "AuthError", "NetworkError", "CodecError", "SignError",
]
