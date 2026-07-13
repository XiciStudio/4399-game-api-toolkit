"""类型定义。

本模块集中放置所有 NewType 与协议定义，避免循环引用。
"""

from __future__ import annotations

from typing import Any, NewType, Protocol

# ---------- 强类型别名 ----------

#: 4399 平台游戏 ID（字符串形式，如 ``"100027788"``）
GameID = NewType("GameID", str)

#: 4399 平台用户 ID（数字字符串）
UID = NewType("UID", str)

#: 存档槽位索引（0-7 的字符串）
Index = NewType("Index", str)

#: 4399 平台登录后的 cookie 字典
CookieJar = NewType("CookieJar", dict[str, str])

#: 单条存档的反序列化数据 — AMF3 序列化后可以返回任何类型：
#: ``dict`` / ``list`` / ``str`` / ``int`` / ``float`` / ``bool`` / ``None``。
#: 注意 4399 爆枪突击的存档恰好是 **XML 字符串**（AMF3 包装游戏自定义 XML）；
#: 其它游戏可能是 ``dict``。用 :func:`xici4399.bqtj.parse_bqtj_save_xml` 把 BQTJ
#: 的 XML 字符串解析成嵌套 ``dict``。
SaveDict = Any


# ---------- 网络层可注入的协议 ----------

class SupportsHTTP(Protocol):
    """``requests.Session`` 的最小子集，方便 mock 与测试注入。"""

    def post(self, url: str, *, data: Any = None, headers: Any = None,
             cookies: Any = None, timeout: float = ...) -> Any: ...

    def get(self, url: str, *, headers: Any = None, cookies: Any = None,
            timeout: float = ...) -> Any: ...

    @property
    def cookies(self) -> Any: ...
