$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'start.ps1'
# conhost --headless: no console window even when Windows Terminal is the
# default console host (2026-11-11); still runs in the interactive session.
$action = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\conhost.exe" `
  -Argument "--headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$script`""
$trigger = New-ScheduledTaskTrigger -AtLogOn -User ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'QQ表情学习-开机采集' -Action $action -Trigger $trigger -Settings $settings -Description 'QQ随机群聊表情采样，每日2点表情标注与对话学习' -Force | Out-Null
& $script
