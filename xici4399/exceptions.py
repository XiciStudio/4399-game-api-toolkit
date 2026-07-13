"""异常层级。

所有公开异常都派生自 :class:`Xici4399Error`，便于调用方 ``except Xici4399Error`` 一把抓。
"""

from __future__ import annotations


class Xici4399Error(Exception):
    """xici4399 的基类异常。"""


class AuthError(Xici4399Error):
    """登录 / Cookie / UID 查询失败。"""


class NetworkError(Xici4399Error):
    """HTTP 请求失败（超时、连接错误、4xx/5xx 等）。"""


class SignError(Xici4399Error):
    """签名 / 哈希计算失败（通常是参数错误）。"""


class CodecError(Xici4399Error):
    """AMF3 / Base64 / zlib 编解码失败（输入数据非法）。"""
