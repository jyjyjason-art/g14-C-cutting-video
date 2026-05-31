@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title 11 voice pause cleanup

set "BASE=%~dp0"
set "PROJECT=%BASE%.."
set "SCRIPT=%BASE%build_voice_pause_cleanup.py"
set "OUT=%PROJECT%\out"

cd /d "%BASE%" || (echo [error] failed to enter tool dir & pause & exit /b 1)
where python >nul 2>&1 || (echo [error] python not found & pause & exit /b 1)
python -m pip show pydub 1>nul 2>nul
if errorlevel 1 (
  echo [info] installing pydub...
  python -m pip install pydub
  if errorlevel 1 (echo [error] install pydub failed & pause & exit /b 1)
)
where ffmpeg >nul 2>&1 || echo [warn] ffmpeg not found in PATH
where ffprobe >nul 2>&1 || echo [warn] ffprobe not found in PATH
if not exist "%SCRIPT%" (echo [error] script not found: %SCRIPT% & pause & exit /b 1)
echo [run] cleaning pauses under "%PROJECT%"
python "%SCRIPT%" %*
set "ERR=%ERRORLEVEL%"
if exist "%OUT%" start "" "%OUT%"
echo.
if not "%ERR%"=="0" (echo [done] finished with exit code %ERR%) else (echo [done] finished successfully)
pause
endlocal
