@echo off
setlocal EnableDelayedExpansion

start "OpenClaw Gateway" cmd.exe /k "%~dp0openclaw-gateway.cmd"
timeout /t 12 /nobreak >nul

set "DASHBOARD_URL="
for /f "usebackq delims=" %%I in (`python "%~dp0openclaw_dashboard_url.py"`) do (
  set "DASHBOARD_URL=%%I"
)

if not defined DASHBOARD_URL (
  echo Gateway started, but failed to read dashboard URL.
  echo Try this:
  echo python "%~dp0openclaw_dashboard_url.py"
  pause
  exit /b 1
)

echo OpenClaw Control Panel:
echo !DASHBOARD_URL!
start "" "!DASHBOARD_URL!"
echo Keep the "OpenClaw Gateway" terminal window open while using OpenClaw.
