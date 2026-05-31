@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo ==========================================
echo   Video Recombine - Start
echo ==========================================
echo.
echo Running: python scripts\recombine_template.py %*
echo.
python scripts\recombine_template.py %*
echo.
pause
endlocal
