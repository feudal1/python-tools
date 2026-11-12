$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$data = 'C:\my_data\feudalworld\qq-learning'
New-Item -ItemType Directory -Force $data | Out-Null
$snowluma = 'E:\my_data\snowluma'
# SnowLuma bridges a QQ session itself (v2.4.2+, replaced NapCat 2026-11-12); it exposes the
# WebUI on 127.0.0.1:5099 and OneBot per account config. Bot account: 457655738.
$snowlumaUp = Get-NetTCPConnection -LocalPort 5099 -State Bound,Listen -ErrorAction SilentlyContinue
if (-not $snowlumaUp -and (Test-Path (Join-Path $snowluma 'index.mjs'))) {
    Start-Process -FilePath (Join-Path $snowluma 'node.exe') -ArgumentList 'index.mjs' -WorkingDirectory $snowluma -WindowStyle Hidden -RedirectStandardOutput (Join-Path $snowluma 'console.out.log') -RedirectStandardError (Join-Path $snowluma 'console.err.log')
}
$python = Join-Path $repo '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $python)) { throw "Python runtime missing: $python" }
$existing = Get-NetTCPConnection -LocalPort 5711 -State Bound,Listen -ErrorAction SilentlyContinue
if (-not $existing) {
    Start-Process -FilePath $python -ArgumentList '-m','qq_learning.service' -WorkingDirectory $repo -WindowStyle Hidden -RedirectStandardOutput (Join-Path $data 'service.out.log') -RedirectStandardError (Join-Path $data 'service.err.log')
}
