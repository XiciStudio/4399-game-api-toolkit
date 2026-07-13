---
name: 4399
description: Use when working with 4399.com platform save data, AMF3+Base64+zlib encoded blobs, or the 4399 game HTTP APIs (ptlogin, save.api.4399.com, cz.4399.com, FlashScoreApi). Triggers: mentions 4399, BQTJ (爆枪突击), save editing, AMF3 save blob, save.api, compute_game_key, verify signature, eNpj, miniamf, "4399 平台", "4399 存档", or "3 层 MD5".
---

# 4399 Platform Toolkit

> Mavis skill for working with 4399.com platform save data and private protocol.
> Bundled library: `xici4399/` (Python 3.10+).

## When to Use

Use when: 4399 平台存档 / 卡牌 / 排行榜数据需要解码或修改；看到 `eNpj...` Base64 前缀；看到魔数 `SDALPlsldlnSLWPElsdslSE` / `LPislKLodlLKKOSNlSDOAADLKADJAOADALAklsd`。

**Don't use for**: 非 4399 平台、纯加密需求、非 Base64 数据。

## Setup

This skill assumes `xici4399` is importable. The two common ways:

```bash
# Option 1: install the bundled library from this repo
cd /path/to/4399-game-api-toolkit
pip install -e .

# Option 2: install from PyPI (when published)
pip install xici4399
```

Verify the install worked:

```python
python -c "import xici4399; print(xici4399.__version__)"  # → 2.1.1
```

## Quick Reference

| 任务 | 函数 / 类 |
|------|----------|
| 解码 4399 存档 blob（Base64 + zlib + AMF3）| `decode_save_blob(s) -> AMF3 object` |
| 编码 AMF3 object 为存档 blob | `encode_save_blob(obj) -> str` |
| 纯 AMF3 ↔ bytes（无 zlib / Base64）| `amf_decode` / `amf_encode` |
| 算 gamekey（**2 层 MD5** + 39 字符盐）| `compute_game_key(GameID)` |
| 算存档写入 verify（**3 层 MD5**）| `compute_verify(index, game_key, data, title, uid, game_id)` |
| 算 get_session / ranging verify | `compute_session_verify` / `compute_data_verify` |
| 完整 API 客户端 | `Xici4399Client(user, pwd, GameID, ...)`（自动用浏览器 UA + captcha preflight + Referer/Origin）|
| 登录 / 拉存档 / 读 / 写 | `client.login()` / `list_saves()` / `get_save(0)` / `save(0, data, "title")` |
| 拉排行榜（Thrift 原始响应）| `client.get_ranking(rank_id, page)` | ⚠ 2026 实测：端点 200 但返回空 body（已下线）；方法本身正确，需要 Thrift 库解析 |
| **BQTJ 存档 XML → dict** | `parse_bqtj_save_xml(xml_str)` |
| **dict → BQTJ 存档 XML** | `dict_to_bqtj_save_xml(data)` |

强类型：`GameID` / `UID` / `Index` / `CookieJar` / `SaveDict`（AMF3 反序列化结果）。

## Common Patterns

```python
from xici4399 import (
    Xici4399Client, GameID, decode_save_blob,
    parse_bqtj_save_xml, dict_to_bqtj_save_xml,
)

with Xici4399Client("alice", "secret", GameID("100027788")) as c:
    c.login()
    saves = c.list_saves()                    # 8 槽
    raw = decode_save_blob(c.get_save(0)["data"])
    # BQTJ 存档是 XML 字符串，解析成 dict 才能改
    data = parse_bqtj_save_xml(raw)
    data["money"] = 99999
    new_xml = dict_to_bqtj_save_xml(data)
    c.save(0, encode_blob(new_xml), "无限金币版")
```

```bash
echo "eNpj48w..." | python -m xici4399 decode
python -m xici4399 encode save.json > save.b64
python -m xici4399 encode --raw save.json   # 不带 zlib
```

## Common Mistakes

| 症状 | 原因 | 修复 |
|------|------|------|
| `UnicodeDecodeError 'utf-8' byte 0xb4` | 原 4399.py 用 `.decode("utf-8")` 处理 GBK title | 用本库 `compute_verify`，内部走 `decode("utf-8", errors="replace")` |
| `binascii.Error: Excess data after padding` | CLI 管道带 trailing `\n` 触发 strict mode | 库已自动 `strip()` |
| `AMF3 decode failed` | 输入不是合法 AMF3 | 用 `decode_save_blob`（自动剥 zlib） |
| login 返回 "请稍后再试" | 缺 `USESSIONID` cookie / 缺 `Referer`+`Origin` 头 / UA 是 `python-requests` | v2.0.1+ 默认已修：captcha preflight + 浏览器 UA + Referer/Origin |
| list_saves 返回 "Error: game key error" | gamekey 算法错（3 层 vs 2 层；35 vs 39 字符盐）| v2.0.1+ 已修；`client.game_key()` 应 = `34008a2844a1a569`（gameid=100027788）|
| list_saves 返回 "Error: no login" | 没登录 | `client.login()` |
| save 返回 "Error: verify error" | title 编码错（必须 `decode("utf-8", errors="replace")`，不是 `decode("latin-1")`）| v2.1.1+ 已修 |
| BQTJ get_save 返回 dict 但改字段后存档坏 | BQTJ 存档是 XML 字符串不是 dict | 用 `parse_bqtj_save_xml` / `dict_to_bqtj_save_xml` 转换 |
| 排行榜 `get_ranking` 返回空 | 端点 2026 年已下线（Nginx 200 但后端空响应）| 方法实现正确，端点死了；10 个 mock 测试覆盖 Thrift 拼装 |

## ⚠️ 2026 年实测状态（v2.1.1）

4 个核心端点全部 work；排行榜已下线：

| 端点 | 状态 |
|------|------|
| `cz.4399.com/get_role_info.php` | ✅ 200 |
| `ptlogin.4399.com/ptlogin/login.do` | ✅ 200（需 captcha preflight + Referer/Origin + 浏览器 UA）|
| `save.api.4399.com/?ac=get_list` | ✅ 200，8 槽正常 |
| `save.api.4399.com/ranging.php/?ac=get` | ✅ 200，~11.5KB blob |
| `save.api.4399.com/?ac=save` | ✅ 200（真账号 round-trip 验证通过）|
| `save.api.4399.com/rank/FlashScoreApi` | ⚠ 200 + 空 body（Thrift 后端下线）；`get_ranking()` 方法实现正确，10 个 mock 测试覆盖 Thrift 拼装 |

**BQTJ 存档**：AMF3 反序列化后是 **XML 字符串**（不是 dict），用 `parse_bqtj_save_xml` 转 dict 才能改字段。

**已知限制**：高频登录可能触发 captcha（用 `client.fetch_captcha_image()` + OCR）；同 IP 短时间多次登录会触发风控。

## Verify

```bash
# 在仓库根目录（pip install -e . 之后）
python -m unittest discover -s tests -v
# 期望输出: Ran 83 tests in ~0.05s — OK (skipped=2)
```

## Red Flags

- 用户没提 4399 / 爆枪突击 / 存档编辑
- "我想加密我的 JSON" — 用通用加密库
- 数据没有 `eNpj` 前缀 / 不是 Base64
- 4399 端点返回 "game key error" — 检查 gamekey 是 2 层 MD5 + 39 字符盐
- 4399 端点返回 "请稍后再试" — login 风控，需要 captcha OCR

## Repository

- Source: https://github.com/XiciStudio/4399-game-api-toolkit
- License: MIT
- Bundled library: [`xici4399/`](xici4399/) (Python 3.10+, deps: `requests`, `miniamf`)
- Test suite: [`tests/`](tests/) (83 tests, 0 network required)
- End-to-end diagnosis: [`xici4399/DIAGNOSIS.md`](xici4399/DIAGNOSIS.md)
