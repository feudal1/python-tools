# bt_volume_fix — 蓝牙耳机连接音量自动归 6

EM037 / Sleep Buas 等蓝牙耳机每次连接都会通过 AVRCP 绝对音量把系统音量推到 50%，太吵。
Windows 注册表（`MMDevices` / `Bluetooth\Audio\AVRCP`）不保存按设备的音量记忆值，
实验确认改注册表没用，只能连接后用 Core Audio API 强制压回。

## 行为

- 检测 EM037 / Sleep Buas 音乐端点（按友好名匹配 `MMDevices\Audio\Render` 下的端点，GUID 变了也能跟上）从断开变激活（不要把显示器 S25e-30 等非耳机端点写进匹配，否则会把电脑默认输出音量压到 6%）
- 连接瞬间右下角弹置顶小窗（`popup.ps1`），实时显示音量，到 6 自动关闭
- 等 1 秒，设音量为 6（守护期内被推高也会压回）
- 之后 25 秒守护期内被推高就再压回；过了守护期不再干预手动调节
- 单实例（全局互斥体），重复启动自动退出
- 经 `run_hidden.vbs` 由 wscript 拉起，运行全程无控制台窗口
- 日志：`%LOCALAPPDATA%\bt_volume_fix\log.txt`（超 200KB 自动清）

## 安装

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

注册登录计划任务 `BT-Earphone-Volume-Fix` 并立即启动。

## 卸载

```powershell
Unregister-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix' -Confirm:$false
```

## 换耳机 / 改目标音量

编辑 `bt_volume_fix.ps1` 顶部配置：

- `$endpointNamePatterns`：耳机名片段（正则），如 `'EM037'`、`'Sleep Buas'`；同时匹配端点友好名
  `…\Properties` 的 `{a45c254e-df1c-4efd-8020-67d146a850e0},2` 和设备描述
  `{b3f8fa53-0004-438e-9003-51a46e139bfc},6` —— Win11 中文版 BT 端点友好名统一是“耳机”，
  真实设备名（EM037 等）在 ,6 里
- `$endpointGuids`：备用，直接写死端点 GUID（一般用不到，重新配对 GUID 会变）
- `$targetVolume`：目标音量（6/100 = `0.06`）

改完重启任务：

```powershell
Stop-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix'; Start-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix'
```
