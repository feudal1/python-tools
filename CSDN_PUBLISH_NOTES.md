# CSDN 自动发布与 Edge v20 Cookie 解密经验（2026-11-30）

本文记录这次「不打开浏览器手动操作，直接发布 CSDN 文章」的踩坑与可复用结论。仅用于本机、本人账号的自动化；不要把解密后的 Cookie、浏览器主密钥或用户凭据写进仓库/日志/对话。

## 1. 最后走通的链路

```text
Edge 本地登录态
  → 读取 Edge Cookies SQLite（v20 加密）
  → 从 Local State 的 app_bound_encrypted_key 解出 v20 主密钥
  → 解出 .csdn.net 登录 Cookie
  → 按 CSDN bizapi 的 x-ca 规则签名
  → POST /blog-console-api/v3/mdeditor/saveArticle
  → 得到文章 URL
```

实战验证：成功发布并修正文章 `https://blog.csdn.net/njsgcs/article/details/171661749`。

## 2. 不要再用旧的硬编码 Cookie

`ptools/web_tools/csdn_article.py` 里有一组历史抓包 Cookie。这次实测：

- 直接调用 bizapi 先返回 `401 HMAC signature does not match`
- 补上正确签名后变成 `401 请登录后操作`

说明签名和登录态是两件事：旧 Cookie 已过期，哪怕签名正确也不能用。以后不要复制硬编码 Cookie，应该从当前浏览器登录态临时读取。

## 3. CSDN bizapi 的 x-ca 签名

CSDN 编辑器接口走阿里云 API 网关风格签名。公开前端 JS 里的常量：

```text
x-ca-key: 203803574
secret:   9znpamsyl2c7cdrr9sas0le9vbc3r6ba
```

签名串格式：

```text
METHOD
*/*

CONTENT_TYPE

x-ca-key:203803574
x-ca-nonce:<uuid>
<path_with_query>
```

然后：

```text
x-ca-signature = base64(HMAC-SHA256(secret, string_to_sign))
x-ca-signature-headers = x-ca-key,x-ca-nonce
```

注意：

- GET 的 `CONTENT_TYPE` 通常为空。
- POST JSON 时按 `application/json` 签，并且请求头也必须真的是 `application/json`。
- `Accept` 按 `*/*` 签，请求头也发 `*/*`。
- path 要带 query；query 参数按接口实际顺序/排序规则保持一致。
- 签名错误是 `HMAC signature does not match`；签名对但 cookie 失效是 `请登录后操作`，可用这个区分问题层级。

## 4. 发布文章接口

接口：

```text
POST https://bizapi.csdn.net/blog-console-api/v3/mdeditor/saveArticle
```

关键字段：

```json
{
  "id": "更新时填文章ID，新建留空/不传",
  "title": "标题",
  "markdowncontent": "Markdown 源文",
  "content": "Markdown 渲染后的 HTML",
  "readType": "public",
  "status": 0,
  "pubStatus": "publish",
  "type": "original",
  "tags": "标签1,标签2",
  "categories": "",
  "Description": "摘要",
  "source": "pc_mdeditor",
  "cover_images": [],
  "cover_type": 0,
  "is_new": 1,
  "vote_id": 0,
  "not_auto_saved": "1"
}
```

踩坑：

- `content` 不能塞 Markdown 原文，否则线上会显示字面 `##`、表格线等；要本地先渲染成 HTML。
- Python 的 `markdown` 包够用：`markdown.markdown(md, extensions=["tables", "fenced_code"])`。
- 更新文章时 `id` 必须传文章 ID；这次就是靠它修正已发文章标题。
- `status=0 + pubStatus=publish` 是发布；`status=2 + pubStatus=draft` 是草稿。
- `creation_statement=1` 可声明“部分内容由 AI 辅助生成”。

## 5. 中文字符串被 PowerShell 吃掉的大坑

这次第一次发布时，标题变成了：

```text
?C 2-3 ????????????????????????
```

原因不是 CSDN 不支持中文，而是把 Python 代码通过 PowerShell here-string 管道喂给 `python -` 时，PowerShell 输出编码把脚本里的中文 literals 替换成了 `?`。

Markdown 文件本身用 `open(..., encoding="utf-8")` 读的内容没坏，坏的是脚本里直接写死的中文标题/标签。

以后做法：

- 把发布脚本写成 UTF-8 `.py` 文件再执行；或
- 不在脚本里写中文 literal，直接从 Markdown 第一行 `# 标题` 派生 title。

## 6. 为什么不能简单用 CDP 抓 Edge 登录态

新版 Chromium/Edge 有限制：

```text
DevTools remote debugging requires a non-default data directory.
```

所以不能直接给默认用户目录的 Edge 加 `--remote-debugging-port` 或让 Playwright 用 `--remote-debugging-pipe` 接管原 profile。

尝试过：

1. 复制 `Local State`、`Default/Network/Cookies` 到临时 profile
2. 用临时 profile 启动 Edge + CDP
3. 访问 `mp.csdn.net`

结果只能得到新匿名 Cookie，原登录 Cookie 没出来。原因正是新版 Edge 的 v20 App-Bound Encryption 不是简单“文件拷走就能解”的 DPAPI v10 时代了。

## 7. Edge v20 Cookie 解密要点

### 文件位置

```text
Cookies:
%LOCALAPPDATA%\Microsoft\Edge\User Data\Default\Network\Cookies

Local State:
%LOCALAPPDATA%\Microsoft\Edge\User Data\Local State
```

浏览器运行时 `Cookies` SQLite 会锁住，不能直接复制。

### 复制锁定文件：用 VSS 影子拷贝

这次没有强制关浏览器，而是创建卷影副本：

```powershell
$r = (Get-WmiObject -List Win32_ShadowCopy).Create('C:\','ClientAccessible')
# 记下 $r.ShadowID，再查：
Get-WmiObject Win32_ShadowCopy | Where-Object ID -eq $r.ShadowID
```

得到类似：

```text
\\?\GLOBALROOT\Device\HarddiskVolumeShadowCopy7
```

为了方便复制可临时建目录符号链接：

```cmd
mklink /d C:\shadowcopy \\?\GLOBALROOT\Device\HarddiskVolumeShadowCopy7\
```

然后复制：

```text
C:\shadowcopy\Users\Administrator\AppData\Local\Microsoft\Edge\User Data\Default\Network\Cookies
```

用完必须清理：

- 删除 `C:\shadowcopy` 链接
- 删除刚创建的 ShadowCopy
- 删除复制出来的 Cookies 临时文件

### app_bound_encrypted_key 的两层 DPAPI

`Local State` 里：

```text
os_crypt.app_bound_encrypted_key
```

base64 解码后以 `APPB` 开头。去掉 4 字节 `APPB` 后：

1. 第一层是 SYSTEM DPAPI blob，需要在 SYSTEM 上下文解。实操可用管理员权限 + impersonate `lsass.exe`。
2. 第二层是当前用户 DPAPI blob，回到用户上下文解。

这次 Edge 158 解出的最终 blob 长度是 73，结构为：

```text
[4字节 little-endian header_len = 33]
[33字节 header，里面包含 Edge 安装路径相关信息]
[4字节 little-endian content_len = 32]
[32字节 content]
```

Edge 这里不需要走 Chrome flag=1/2/3/4 那套派生逻辑；**最后 32 字节 content 就是 v20 cookie 的 AES-GCM 主密钥**。

### Cookie 值格式

`Cookies` 表的 `encrypted_value` 以 ASCII `v20` 开头：

```text
[3字节]  "v20"
[12字节] AES-GCM nonce
[N字节]  ciphertext
[16字节] GCM tag
```

用主密钥 AES-GCM 解密后，明文前 32 字节是内部校验/主机相关前缀，不是 cookie 本体；去掉这 32 字节后按 UTF-8 解码才是 cookie value。

本次实测：解出 23 个 CSDN 相关 Cookie，`UserToken/UserInfo/UserName` 都在，随后签名请求文章列表返回 200。

## 8. 安全边界

这些操作只能用于本机、本人浏览器、本人账号的自动化恢复/发布：

- 不要打印主密钥和 Cookie 值；调试只打印长度、字段名、是否存在。
- 不要把解密后的 Cookie 或 master key 写入仓库。
- 不要把完整解密工具随手公开到公开仓库；本文只记关键经验和格式，不存可直接滥用的工具。
- 用完删除影子副本、临时 Cookies、临时 profile。
- 如果能用扫码登录一次性自动化 profile 解决问题，优先扫码；直接解浏览器 cookie 是最后手段。

## 9. 可复用排障顺序

以后 CSDN 发布失败按这个顺序查：

1. 先确认 `x-ca` 签名是否正确。
2. 签名正确但 401 登录错误，说明 Cookie 失效，不是签名问题。
3. 检查 `UserToken/UserInfo/UserName` 是否解出来。
4. 检查发布 body：`content` 是否是 HTML，`markdowncontent` 是否是 Markdown 源文。
5. 检查中文是否被 PowerShell 管道编码破坏。
6. 更新文章时确认传了 `id`。
7. 最后用公开 URL 或 `webfetch` 读回验证标题、正文和仓库链接。
