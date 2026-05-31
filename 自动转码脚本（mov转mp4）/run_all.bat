@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================================
echo       Video Conversion ^& Verification Automation
echo ========================================================
echo.
echo [1/2] Starting Conversion Step...
python convert_videos.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Conversion script encountered an error or was interrupted.
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo [2/2] Starting Verification Step...
python verify_conversion.py

echo.
echo ========================================================
echo                 All Operations Completed
echo ========================================================
pause
