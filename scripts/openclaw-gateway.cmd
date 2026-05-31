@echo off
title OpenClaw Gateway
echo Disabling OpenClaw user service...
wsl -d Ubuntu -u jun -- systemctl --user disable --now openclaw-gateway >nul 2>nul
echo Stopping old OpenClaw processes...
wsl -d Ubuntu -u jun -- pkill -f openclaw >nul 2>nul
wsl -d Ubuntu -u root -- pkill -f openclaw >nul 2>nul
echo.
echo Starting OpenClaw Gateway in WSL user jun...
echo Do not close this window while using OpenClaw.
echo.
wsl -d Ubuntu -u jun -- bash -lc "cd ~ && exec openclaw gateway run"
echo.
echo OpenClaw Gateway exited.
pause
