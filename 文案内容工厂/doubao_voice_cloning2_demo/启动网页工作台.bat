@echo off
setlocal

set "BASE_DIR=%~dp0"
set "SCRIPT_PATH=%BASE_DIR%scripts\web_app.py"
set "PORT=8787"
if not "%~1"=="" set "PORT=%~1"
set "URL=http://127.0.0.1:%PORT%"

cd /d "%BASE_DIR%" || goto :path_error

where python >nul 2>nul
if errorlevel 1 goto :python_missing

echo Starting Doubao voice cloning web UI...
echo Project dir: %BASE_DIR%
echo URL: %URL%
echo.

start "" "%URL%"
python "%SCRIPT_PATH%" %PORT%
if errorlevel 1 goto :python_failed

endlocal
exit /b 0

:path_error
echo Failed to enter project directory:
echo %BASE_DIR%
pause
endlocal
exit /b 1

:python_missing
echo Python was not found in PATH.
echo Install Python 3 and make sure "python" works in cmd.
pause
endlocal
exit /b 1

:python_failed
echo.
echo Web UI exited with an error.
pause
endlocal
exit /b 1
