@echo off
setlocal

for /f "usebackq delims=" %%I in (`python "%~dp0openclaw_dashboard_url.py"`) do set "DASHBOARD_URL=%%I"
if not defined DASHBOARD_URL (
  echo Failed to read dashboard URL.
  pause
  exit /b 1
)

echo OpenClaw Control Panel:
echo %DASHBOARD_URL%
start "" "%DASHBOARD_URL%"
