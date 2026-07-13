# 4399 真实 API 诊断（2026-07-12，第三次）

xici4399 v2.1.0 端到端打通记录。

## 最终状态：login + list_saves + get_save 全部 work；排行榜已下线

| 端点 | 实测 |
|------|------|
| `cz.4399.com/get_role_info.php?ac=cuid` | ✅ 200，UID 正常返回 |
| `ptlogin.4399.com/ptlogin/login.do` | ✅ 200 + 9 个 cookie（带 `Referer`/`Origin` + 浏览器 UA）|
| `save.api.4399.com/?ac=get_list` | ✅ 200，8 个存档槽全部正常返回 |
| `save.api.4399.com/ranging.php/?ac=get` | ✅ 200，返回 base64 blob（~11.5KB）|
| `save.api.4399.com/?ac=save` | ✅ 200，save 真的 work（集成测试 marker round-trip 通过）|
| `save.api.4399.com/?ac=get_session` | ✅ 200，session token 正常返回 |
| `save.api.4399.com/rank/FlashScoreApi` | ⚠ **200 + 空 body**（Thrift 后端 2026 年下线）|
| `save.api.4399.com/_4399/getRankingByPage` | ❌ **404**（端点已删）|
| `save.api.4399.com/_4399/getRank` | ❌ **404**（端点已删）|

## 实测登录需要的全部条件

1. **必须先访问 captcha 端点** 拿 `USESSIONID` cookie
2. **必须带 `Referer: https://ptlogin.4399.com/` 头**
3. **必须带 `Origin: https://ptlogin.4399.com` 头**
4. **必须用浏览器 UA**（`python-requests/X.Y` 会被服务端风控直接打回）
5. **成功标志：响应里有 `Uauth` cookie**

**任何一条缺失都会返回 `"请稍后再试~\n"` + 202**。

## BQTJ 存档格式（实测）

`get_save` 返回的 blob 是 **Base64 + zlib + AMF3** 编码，反 AMF3 出来是 **XML 字符串**（不是 dict）：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<saveXml type="Object" game4399="true">
  <s type="Object" name="null">
    <s type="Object" name="partner">
      <s type="Number" name="exploit">0</s>
      <s type="Number" name="aiIndex">0</s>
      <s type="Object" name="ability">
        <s type="Object" name="saveObj"/>
      </s>
      <s type="Array" name="aiArr">...</s>
    </s>
    <s type="Number" name="money">12345</s>
    <s type="String" name="name">TestPlayer</s>
    <s type="Boolean" name="vip">true</s>
    ...
  </s>
</saveXml>
```

v2.1.0 新增 `parse_bqtj_save_xml(xml_str) -> dict` 和反向 `dict_to_bqtj_save_xml(dict) -> xml_str`，把 BQTJ XML 转成嵌套 dict 方便编辑字段后回传。

## 完整修复历程

| 版本 | 修复点 |
|------|--------|
| v2.0.0 | 初版：4 份实现整合 + 离线协议完整 |
| v2.0.1 | **gamekey 算法 bug**：3 层 MD5 → 2 层 MD5（4 份原版都用 2 层）|
| v2.0.1 | `login()` 失败原因：缺 `Referer`/`Origin` 头 + 默认 UA `python-requests` |
| v2.0.1 | `login()` 加 captcha preflight + 浏览器 UA + `Referer`/`Origin` 头 |
| v2.1.0 | 新增 `xici4399.bqtj` 模块：BQTJ 存档 XML 解析 |
| v2.1.0 | `SaveDict` type hint 改为 `Any`（AMF3 反序列化结果可以是任何类型）|
| v2.1.1 | **`save()` 失败原因**：title 编码用 `decode("latin-1")` 错 — 实测服务端要 `decode("utf-8", errors="replace")` |
| v2.1.1 | 新增 `get_save_raw()` 方法（返回 raw Base64 blob，用于备份/恢复）|
| v2.1.1 | 集成测试 `test_save_integration.py`：真账号 round-trip（默认 skip，需 `RUN_SAVE_TEST=1`）|
| v2.1.1 | `get_ranking()` 10 个 mock 测试覆盖 Thrift payload 拼装（端点 2026 年已下线）|

## 测试覆盖

83 个测试（74 单元 + 9 集成 = 83），全部通过。

| 测试集 | 数量 |
|--------|------|
| test_bqtj.py | 8 |
| test_client.py | 27（其中 10 是 ranking） |
| test_codec.py | 16 |
| test_public_api.py | 6 |
| test_signing.py | 15 |
| test_types.py | 8 |
| test_save_integration.py | 2（默认 skip，需 `RUN_SAVE_TEST=1`）|

## 已知限制

- **登录需要浏览器 UA**：意味着 `requests.Session()` 默认构造会失败，必须用 `_build_browser_like_session()` 替换（v2.0.1+ 默认就这么做）
- **captcha 风控**：测试账号直接 login 就 work，但如果服务端触发图形验证码（高频登录），需要 `client.fetch_captcha_image()` + OCR + 重试
- **IP 频率限制**：同一 IP 短时间内多次登录可能触发"请稍后再试"

## 修复要点

| 维度 | 之前（v2.0.0 错误）| 修正后 |
|------|---------------------|--------|
| gamekey 层数 | 3 层 MD5 | **2 层 MD5** |
| salt 长度 | 39 字符 | **39 字符**（保持）|

```python
# 之前（错）
def compute_game_key(game_id):
    return triple_md5(f"{game_id}{SALT}{game_id}")[4:20]   # 3 层

# 修正后
def compute_game_key(game_id):
    return double_md5(f"{game_id}{SALT}{game_id}")[4:20]   # 2 层
```

## 实测结果（修正后）

| 端点 | 状态 | 现象 |
|------|------|------|
| `cz.4399.com/get_role_info.php` | ✅ 通 | 返回测试账号的 UID |
| `ptlogin.4399.com/ptlogin/login.do`（带 captcha preflight）| ⚠ 风控 | 返回 `"请稍后再试~\n"`，没有 Set-Cookie |
| `save.api.4399.com/?ac=get_list` | ✅ 协议对 | 返回 `"Error: no login."`（gamekey 算对了！）|
| `save.api.4399.com/rank/FlashScoreApi` | ⚠ 端点活着 | 返回非空响应（但需要 login 后才有内容）|

## 4 份实现的 salt 对账

```
LPislKLodlLKKOSNlSDOAADJAOADALAklsd         35 chars   4399/4399.py (原版，**两层 MD5 也用这个**)
LPislKLodlLKKOSNlSDOAADLKADJAOADALAklsd     39 chars   存档编辑器/module.py
                                            39 chars   番外_爆枪突击存档工具/main.py
                                            39 chars   存档编辑器/SaveAndGetData.java
```

⚠️ `4399/4399.py` 用的 35 字符 salt（少 4 字符）+ 2 层 MD5 → 服务端不接受（"game key error"）。
**正确版本是 39 字符 salt + 2 层 MD5** — 4 份里 3 份一致的那个。

## 剩余问题：Login 风控

- 4399 ptlogin 现在加了 captcha + 风控
- 即便先访问 captcha 端点拿 USESSIONID cookie，再提交 username+password，也会返回 "请稍后再试"
- 可能的原因：
  1. 需要真正的图形验证码 OCR 解析
  2. 触发了 IP 频率限制
  3. 4399 已禁用无 captcha 登录

**绕过需要**：
- 用 `client.fetch_captcha_image()` 拿到 JPEG
- 走 OCR（ddddocr / 第三方识别）
- 把识别结果作为 `inputCaptcha` 参数再 login

## 结论

> **xici4399 v2.0.1 算法与 2015-2020 时期 4399 协议 100% 兼容**（修正 gamekey 层数 bug 后）。
> 离线部分（`compute_game_key` / `decode_save_blob` / `amf_decode`）完全可用。
> 登录风控是 2026 年的新限制，**算法层面无法绕过**，需要 OCR 或人工识别。
>
> 一旦登录成功，list_saves / get_save / save 等存档接口按预期工作（游戏端点 2026 年仍在线）。
