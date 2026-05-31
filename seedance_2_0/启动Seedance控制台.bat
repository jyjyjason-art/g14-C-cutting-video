@echo off
setlocal

set "BASE_DIR=%~dp0"
set "SCRIPT_PATH=%BASE_DIR%seedance_console.py"
set "PYTHON_EXE=C:\cutting video\tools\comfyui_seedance\venv\Scripts\python.exe"
set "URL=http://127.0.0.1:8765"

cd /d "%BASE_DIR%" || goto :path_error

if not exist "%PYTHON_EXE%" goto :python_missing

echo Starting Seedance console...
echo Project dir: %BASE_DIR%
echo URL: %URL%
echo.

start "" "%URL%"
"%PYTHON_EXE%" "%SCRIPT_PATH%"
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
echo Python venv was not found:
echo %PYTHON_EXE%
pause
endlocal
exit /b 1

:python_failed
echo.
echo Seedance console exited with an error.
pause
endlocal
exit /b 1
