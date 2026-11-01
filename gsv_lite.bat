@echo off
setlocal EnableExtensions
chcp 65001 >nul 2>&1
cd /d "%~dp0"

rem 优先 CUDA venv（.venv 装 torch+gsv-tts-lite）；旧 my_python\.venv 已弃用
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=%~dp0my_python\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

echo 启动常驻 gsv-tts-lite（http://127.0.0.1:8791 ，模型只加载一次；say.bat 语音时会自动拉起，无需手动常驻）
"%PY%" -m game_buddy.gsv_lite_server %*

endlocal
exit /b %ERRORLEVEL%
