# xici4399

> 整合自原项目 `4399/4399.py` + `编码_zilb_Base64/Codec.py` 的现代化版本

一个 Python 3.11+ 库，把 4399 平台存档云端 API（登录、UID 查询、存档读写、排行榜）
和 4399 私有 AMF3 + zlib + Base64 三层编解码整合到一个包里。

## 设计目标

* **100% 算法兼容** — MD5 次数、payload 拼接顺序、压缩/编码顺序与原 4399 私有协议完全一致
* **类型驱动** — `GameID` / `UID` / `Index` 用 `NewType` 强类型，所有公共 API 带签名
* **错误分层** — `Xici4399Error` 基类下分 `AuthError` / `NetworkError` / `CodecError` / `SignError`
* **离线可测** — 签名 + 编解码是纯函数，0 网络依赖
* **可注入** — `Xici4399Client` 接受自定义 `requests.Session`，方便 mock
* **CLI 即用** — `python -m xici4399 encode/decode` 直接处理 stdin/stdout

## 安装

```bash
# 从源码
pip install -e .

# 或从 PyPI
# pip install xici4399

# 依赖
#   - Python ≥ 3.10
#   - requests
#   - miniamf
```

## 快速上手

### 1. 编解码（纯函数，无网络）

```python
from xici4399 import decode_save_blob, encode_save_blob

# 解码 4399 接口返回的存档 blob
save = decode_save_blob("eNpj48wrzckBAASyAcs=...")
print(save)  # {'money': 100, 'weapons': [...], ...}

# 修改后重新编码
save["money"] = 99999
new_blob = encode_save_blob(save)  # 同样可 POST 回 4399
```

### 2. 签名（纯函数）

```python
from xici4399 import (
    compute_game_key, compute_verify, compute_session_verify,
    GameID, UID,
)

game_key = compute_game_key(GameID("100027788"))        # 16 字符 hex
verify = compute_verify(
    index="0",
    game_key=game_key,
    data="eNpj...",
    title="无限金币版",
    uid=UID("12345"),
    game_id=GameID("100027788"),
)
```

### 3. 完整 API 客户端

```python
from xici4399 import Xici4399Client, GameID

with Xici4399Client("alice", "secret", GameID("100027788")) as client:
    client.login()                        # → CookieJar
    saves = client.list_saves()           # → [{"index": "0", "title": "...", ...}, ...]
    data = client.get_save(0)             # → decoded dict
    data["money"] = 99999
    ok = client.save(0, data, "无限金币")  # → True/False
```

### 4. 命令行

```bash
# 解码 Base64 字符串为 JSON
echo "eNpj48w..." | python -m xici4399 decode

# 编码 JSON 为 Base64（完整 4399 路径，含 zlib）
python -m xici4399 encode save.json > save.b64

# 不带 zlib 的纯 AMF3 编码（输出仍是 Base64）
python -m xici4399 encode --raw save.json

# 显示版本
python -m xici4399 version
```

## API 参考

| 函数 / 类 | 模块 | 说明 |
|-----------|------|------|
| `Xici4399Client` | `client` | 完整 API 客户端 |
| `amf_decode` / `amf_encode` | `codec` | AMF3 ↔ bytes/str |
| `decode_save_blob` / `encode_save_blob` | `codec` | 完整 4399 三层编码 |
| `md5_hash` / `triple_md5` | `signing` | 单/三重 MD5 |
| `compute_game_key` | `signing` | 16 字符 gamekey |
| `compute_verify` | `signing` | 存档写入 / 列表的 verify |
| `compute_session_verify` | `signing` | get_session 的 verify |
| `compute_data_verify` | `signing` | ranging.php get 的 verify |
| `GameID` / `UID` / `Index` / `SaveDict` / `CookieJar` | `types` | NewType 强类型 |
| `Xici4399Error` / `AuthError` / `NetworkError` / `CodecError` / `SignError` | `exceptions` | 异常层级 |

## 测试

```bash
# 在仓库根目录
python -m unittest discover -s tests -v
```

83 个测试（74 单元 + 9 mock 排名 + 2 集成默认 skip）覆盖：编解码往返、错误输入、
签名 payload 顺序、title 编码 quirk、NewType 构造、异常层级、客户端实例化、真账号
save round-trip。

## 与原代码的差异

| 原文件 | 整合后 |
|--------|--------|
| `4399/4399.py`（120 行）| `xici4399/client.py`（351 行）+ `xici4399/signing.py` |
| `编码_zilb_Base64/Codec.py`（26 行）| `xici4399/codec.py` |
| — | `xici4399/types.py` / `xici4399/exceptions.py` / `xici4399/__main__.py` |
| — | `tests/`（43 个测试）|
| 散落的 `Get_Cookie("alice","hunter2")` 调试代码 | 不存在 — 客户端是 `dataclass`，无 module-level side effect |
| `Title.encode("gb2312").decode("utf-8")`（Python 3 中文会崩）| `.encode("gb2312").decode("latin-1")` + try/except fallback |
| `dict` cookie，无类型 | `CookieJar` NewType + `Xici4399Client` 缓存 |
| 4 份几乎一样的 4399 API 实现 | 1 份 |

## 端到端实测状态（2026-07）

| 端点 | 状态 |
|------|------|
| `cz.4399.com/get_role_info.php?ac=cuid` | ✅ 200 |
| `ptlogin.4399.com/ptlogin/login.do` | ✅ 200（需 captcha preflight + 浏览器 UA + Referer/Origin）|
| `save.api.4399.com/?ac=get_list` | ✅ 200 |
| `save.api.4399.com/ranging.php/?ac=get` | ✅ 200 |
| `save.api.4399.com/?ac=save` | ✅ 200（真账号 round-trip 验证通过）|
| `save.api.4399.com/?ac=get_session` | ✅ 200 |
| `save.api.4399.com/rank/FlashScoreApi` | ⚠ 200 + 空 body（Thrift 后端 2026 年下线）|
| `save.api.4399.com/_4399/getRankingByPage` | ❌ 404（端点已删）|

完整诊断过程（含 2 个真实 bug 修复：gamekey 层数 + title 编码）见 [`DIAGNOSIS.md`](DIAGNOSIS.md)。

## ⚠️ 协议 quirk 速查

* `title` 字段要 `encode("gb2312").decode("latin-1")` — 服务端按 GBK 读字节流
* `gamekey` 公式：`md5(md5(md5(gameid + SALT + gameid)))[4:20]`
* `verify` 公式：`md5(md5(md5(PREFIX + index + gamekey + data + title + uid + gameid + SUFFIX)))`
* 排行榜是 Thrift 二进制协议 — 当前库只返回原始响应文本，结构化解析需要 thrift 库
