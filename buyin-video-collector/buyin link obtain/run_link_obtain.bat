@echo off
setlocal enabledelayedexpansion

REM ==========================================
REM CONFIGURATION
REM ==========================================
set "ROOT=%~dp0"
set "SCRIPT_NAME=link_obtain.py"
set "SCRIPT_PATH=%ROOT%%SCRIPT_NAME%"
set "CHROME_USER_DATA=%ROOT%chrome_data_link"
set "PORT=9333"
set "CDP_URL=http://127.0.0.1:%PORT%"

echo [INFO] Working Directory: "%ROOT%"
echo [INFO] Script Path: "%SCRIPT_PATH%"

REM ==========================================
REM 1. LOCATE CHROME
REM ==========================================
set "CHROME_EXE="

REM Check common installation paths
if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" (
    set "CHROME_EXE=C:\Program Files\Google\Chrome\Application\chrome.exe"
) else if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" (
    set "CHROME_EXE=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
) else if exist "%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" (
    set "CHROME_EXE=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
)

REM If not found, try to find from Registry (Advanced fallback)
if not defined CHROME_EXE (
    for /f "tokens=2*" %%A in ('reg query "HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe" /ve 2^>nul') do set "CHROME_EXE=%%B"
)

if not defined CHROME_EXE (
    echo.
    echo [ERROR] Chrome.exe not found!
    echo Please ensure Google Chrome is installed.
    echo.
    pause
    exit /b 1
)

echo [INFO] Found Chrome: "!CHROME_EXE!"

REM ==========================================
REM 2. START CHROME (Detached)
REM ==========================================
echo [INFO] Launching Chrome on port %PORT%...
if not exist "%CHROME_USER_DATA%" mkdir "%CHROME_USER_DATA%"

start "" "!CHROME_EXE!" --remote-debugging-port=%PORT% --user-data-dir="%CHROME_USER_DATA%" --force-device-scale-factor=0.8

echo [INFO] Waiting 3 seconds for Chrome to initialize...
timeout /t 3 >nul

REM ==========================================
REM 3. RUN PYTHON SCRIPT
REM ==========================================
echo [INFO] Starting Python script...
echo ---------------------------------------------------

python "%SCRIPT_PATH%" --cdp "%CDP_URL%"

if errorlevel 1 (
    echo.
    echo [ERROR] The Python script encountered an error.
    echo Please check the error message above.
    echo.
    pause
    exit /b 1
)

echo.
echo [SUCCESS] Task completed.
pause