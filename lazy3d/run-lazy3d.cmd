@echo off
rem 懒石3D阅读器（8897）。计划任务「懒石3D-8897」与手动启动共用。
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "if (Get-NetTCPConnection -LocalPort 8897 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
if %ERRORLEVEL%==0 exit /b 0
python serve.py 8897