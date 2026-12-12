# 注册登录时启动机电工坊3D阅读器（8898）。可重复执行覆盖原任务。加 -Test 会立即试跑一次。
# 与懒石3D / ts-assistant 一致：conhost --headless 无可见终端窗口。
param([switch]$Test)
$ErrorActionPreference = 'Stop'

$user = "$env:USERDOMAIN\$env:USERNAME"
$conhost = "$env:SystemRoot\System32\conhost.exe"
$runCmd = Join-Path $PSScriptRoot 'run-jlc3d.cmd'

$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew
$action = New-ScheduledTaskAction -Execute $conhost -Argument "--headless C:\Windows\System32\cmd.exe /c `"$runCmd`""
Register-ScheduledTask -TaskName '机电工坊3D-8898' -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Write-Output "registered '机电工坊3D-8898'"

$fwRule = '机电工坊3D 8898'
$existing = Get-NetFirewallRule -DisplayName $fwRule -ErrorAction SilentlyContinue
if (-not $existing) {
  New-NetFirewallRule -DisplayName $fwRule -Direction Inbound -Protocol TCP -LocalPort 8898 -Action Allow | Out-Null
  Write-Output "firewall inbound TCP 8898 allowed ($fwRule)"
} else {
  Write-Output "firewall rule '$fwRule' already exists"
}

if ($Test) {
  Start-ScheduledTask -TaskName '机电工坊3D-8898'
  Write-Output 'test run dispatched'
}