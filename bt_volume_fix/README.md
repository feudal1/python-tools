# bt_volume_fix — 蓝牙耳机连接音量自动归 6

EM037 蓝牙耳机每次连接都会通过 AVRCP 绝对音量把系统音量推到 50%，太吵。
Windows 注册表（`MMDevices` / `Bluetooth\Audio\AVRCP`）不保存按设备的音量记忆值，
实验确认改注册表没用，只能连接后用 Core Audio API 强制压回。

## 行为

- 检测 EM037 音乐端点（`MMDevices\Audio\Render\{b3f2d3c2-...}`）从断开变激活
- 等 2.5 秒（让耳机先把 50 推上来），设音量为 6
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

- `$endpointGuids`：端点 GUID 从
  `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render\{GUID}\Properties`
  的友好名（如 "BH919 Stereo"）对应 GUID 查到，或跑 `Get-PnpDevice -Class Bluetooth` 配 MAC 对照
- `$targetVolume`：目标音量（6/100 = `0.06`）

改完重启任务：

```powershell
Stop-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix'; Start-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix'
```
