# install.ps1 — 注册“耳机音量自动归 6”登录计划任务并立即启动
# 卸载：
#   Unregister-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix' -Confirm:$false

$ErrorActionPreference = 'Stop'
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$script = Join-Path $dir 'bt_volume_fix.ps1'

$action = New-ScheduledTaskAction -Execute 'powershell.exe' `
    -Argument ('-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{0}"' -f $script)
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
    -Hidden

Register-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix' -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix'

$state = (Get-ScheduledTask -TaskName 'BT-Earphone-Volume-Fix').State
Write-Output ('task registered and started, state: ' + $state)

