@echo off
wsl -d Ubuntu -u jun -- systemctl --user disable --now openclaw-gateway
wsl -d Ubuntu -u jun -- pkill -f openclaw
wsl -d Ubuntu -u root -- pkill -f openclaw
pause
