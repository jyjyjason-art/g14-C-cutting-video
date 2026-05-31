@echo off
wsl -d Ubuntu -u jun -- bash -lc "ps -ef | grep -E 'openclaw gateway run|openclaw-gateway' | grep -v grep"
echo.
python "%~dp0openclaw_dashboard_url.py"
