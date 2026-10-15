# install.ps1 — 注册“耳机音量自动归 6”登录计划任务并立即启动
# 卸载：
#   Unregister-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix' -Confirm:$false

$ErrorActionPreference = 'Stop'
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path

# 通过 wscript + run_hidden.vbs 拉起，运行全程无控制台窗口
$launcher = Join-Path $dir 'run_hidden.vbs'
$action = New-ScheduledTaskAction -Execute 'wscript.exe' `
    -Argument ('"{0}"' -f $launcher)
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
    -Hidden

# 旧实例在跑先停掉（释放单实例互斥体），否则新实例会立即退出
if (Get-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix' -ErrorAction SilentlyContinue) {
    Stop-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix' -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 1
}

Register-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix' -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix'

$state = (Get-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix').State
Write-Output ('task registered and started, state: ' + $state)

