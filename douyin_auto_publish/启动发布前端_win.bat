@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv. Run Windows environment setup first.
  echo python -m venv .venv
  echo .\.venv\Scripts\python.exe -m pip install -r requirements.txt
  echo .\.venv\Scripts\python.exe -m playwright install chromium
  pause
  exit /b 1
)
if "%DOUYIN_FRONTEND_PORT%"=="" set "DOUYIN_FRONTEND_PORT=8766"
echo Starting frontend at http://127.0.0.1:%DOUYIN_FRONTEND_PORT%
".venv\Scripts\python.exe" "publish_frontend.py"
pause
