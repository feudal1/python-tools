# QQ 群聊表情学习服务

本机开机常驻（登录触发计划任务），通过 SnowLuma 的本机 OneBot HTTP 接口读取群历史。每天随机选 3 个已加入群，最多 200 条当天消息、20 张不重复图片；每分钟补采，到北京时间 22 点后调用工作助手的模型筛选表情、标注情绪/含义/使用场景，并总结对话表达规律。不会发消息或读私聊。累计的是素材与检索参考，不训练模型权重。

## 本机部署

- SnowLuma v2.4.2（2026-11-12 起替代 NapCat）：`E:/my_data/snowluma`，发布来源 `https://github.com/TomyJan/SnowLuma/releases`（github 直连不通时走 gh-proxy.com 加速）。启动 `launcher.bat`（可见终端）或 `node index.mjs`；WebUI `127.0.0.1:5099`（密码首次启动打在控制台，改密后存哈希），OneBot HTTP `127.0.0.1:5700` 令牌同 `config.json` 的 `token`。机器号 457655738，网络配置在 `config/onebot_<uin>.json`（改配置后需重启进程；写 JSON 不要带 BOM）。
- 数据与含令牌配置：`C:/my_data/feudalworld/qq-learning/`，不要提交。SQLite 存去标识化样本、每日群选择与去重记录；`images/` 是候选图片；只有 AI 标注 `isSticker=true` 才进入 `catalog.json`。普通照片不供游戏使用。
- 标注命令：`node E:/code/ts-assistant/scripts/qq-learning-label.mjs`，使用工作助手“出题”模型配置（图片会发给该视觉/模型提供商，文本先用本机规则隐去账号、链接、邮箱；仍需将此资料视为私有）。此处没有另存模型密钥。
- `status.json` 查看真实采集状态；没有登录/接口不可达显示 blocked，不会假装完成。诊断：`service.err.log`、`E:/my_data/snowluma/logs/snowluma-*.log` 与 `console.err.log`。
- 运行 `.venv/Scripts/python.exe -m qq_learning.service --once` 进行一次采集，或 `qq_learning/start.ps1` 常驻。5711 仅用作单实例锁。
- 注册并启动：`powershell -ExecutionPolicy Bypass -File qq_learning/register-boot.ps1`。计划任务名 `QQ表情学习-开机采集`。停用可禁用该计划任务并结束对应 `pythonw -m qq_learning.service` 进程。

SnowLuma 桥接本机已登录的 QQ 会话（账号由 WebUI 管理，可切换）；`start.ps1` 只拉起 SnowLuma 进程。登录态失效时在 WebUI 里重新扫码/登录，腾讯要求再次验证时需用户处理。旧 NapCat 方案（`E:/my_data/napcat`，WinBoot 注入 + `-q` 快捷登录）已弃用：扫码登录路径在本机 QQ 9.9.30 下无法拉起 WebUI/OneBot 服务。

FeudalWorld 从本机目录动态读取已标注目录与最近三天的对话规律，通过 `/api/endfield/qq-sticker?id=...` 提供图片。聊天原文、群号、账号、令牌和采集图片都不入 Git。

验证：`.venv/Scripts/python.exe -m unittest qq_learning.test_service`。
