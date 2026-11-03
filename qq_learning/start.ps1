$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$data = 'C:\my_data\feudalworld\qq-learning'
New-Item -ItemType Directory -Force $data | Out-Null
$napcat = 'E:\my_data\napcat\runtime'
# NapCat uses a second QQ process; leave the user's ordinary QQ session alone.
$launcher = Get-CimInstance Win32_Process -Filter "Name='NapCatWinBootMain.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.ExecutablePath -eq (Join-Path $napcat 'NapCatWinBootMain.exe') }
if (-not $launcher -and (Test-Path (Join-Path $napcat 'napcat.mjs'))) {
    # QQ hot updates change its resource directory. Recreate only our bridge there.
    $versionConfig = Get-Content 'D:\qq\versions\config.json' -Raw | ConvertFrom-Json
    $appDir = Join-Path 'D:\qq\versions' ($versionConfig.curVersion + '\resources\app')
    $loader = Join-Path $appDir 'loadNapCat.js'
    $bridge = "require('E:/my_data/napcat/runtime/loadNapCat.cjs');"
    if ((Test-Path $loader) -and ((Get-Content $loader -Raw).Trim() -ne $bridge)) { throw 'QQ loader already exists; refusing to overwrite it' }
    [IO.File]::WriteAllText($loader, $bridge, [Text.UTF8Encoding]::new($false))
    $package = Get-Content (Join-Path $appDir 'package.json') -Raw | ConvertFrom-Json
    $package.main = './loadNapCat.js'
    [IO.File]::WriteAllText((Join-Path $napcat 'qqnt.json'), ($package | ConvertTo-Json -Depth 8), [Text.UTF8Encoding]::new($false))
    $env:NAPCAT_PATCH_PACKAGE = Join-Path $napcat 'qqnt.json'
    $env:NAPCAT_LOAD_PATH = Join-Path $napcat 'loadNapCat.cjs'
    $env:NAPCAT_MAIN_PATH = Join-Path $napcat 'napcat.mjs'
    $launchArgs = @('D:\qq\QQ.exe',(Join-Path $napcat 'NapCatWinBootHook.dll'))
    if (Test-Path (Join-Path $data 'config.json')) {
        $config = Get-Content (Join-Path $data 'config.json') -Raw | ConvertFrom-Json
        if ($config.account -match '^\d+$') { $launchArgs += @('-q', $config.account) }
    }
    Start-Process -FilePath (Join-Path $napcat 'NapCatWinBootMain.exe') -ArgumentList $launchArgs -WorkingDirectory $napcat -WindowStyle Hidden -RedirectStandardOutput 'E:\my_data\napcat\boot.out.log' -RedirectStandardError 'E:\my_data\napcat\boot.err.log'
}
$python = Join-Path $repo '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $python)) { throw "Python runtime missing: $python" }
$existing = Get-NetTCPConnection -LocalPort 5711 -State Bound,Listen -ErrorAction SilentlyContinue
if (-not $existing) {
    Start-Process -FilePath $python -ArgumentList '-m','qq_learning.service' -WorkingDirectory $repo -WindowStyle Hidden -RedirectStandardOutput (Join-Path $data 'service.out.log') -RedirectStandardError (Join-Path $data 'service.err.log')
}
