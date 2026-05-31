@echo off
setlocal
set "CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe"
set "CHROME_USER_DATA=%LOCALAPPDATA%\Google\Chrome\User Data"
set "CHROME_USER_DATA_JUNCTION=C:\cutting video\chrome_user_data_daily_junction"
set "CHROME_PROFILE=Profile 1"
if not exist "%CHROME%" (
  echo Chrome was not found: %CHROME%
  pause
  exit /b 1
)
tasklist /FI "IMAGENAME eq chrome.exe" | find /I "chrome.exe" >nul
if not errorlevel 1 (
  echo Chrome is still running.
  echo Close ALL Chrome windows first, including your normal daily browser, then run this file again.
  echo This is required so automation can start the daily Dayamei profile with CDP cleanly.
  pause
  exit /b 1
)
echo Starting daily Dayamei Chrome profile with remote debugging port 9222.
if not exist "%CHROME_USER_DATA_JUNCTION%" (
  mklink /J "%CHROME_USER_DATA_JUNCTION%" "%CHROME_USER_DATA%" >nul
)
echo User data junction: %CHROME_USER_DATA_JUNCTION%
echo Junction target: %CHROME_USER_DATA%
echo Profile: %CHROME_PROFILE%
start "" "%CHROME%" --remote-debugging-port=9222 --remote-debugging-address=127.0.0.1 --remote-allow-origins=* --no-first-run --no-default-browser-check --user-data-dir="%CHROME_USER_DATA_JUNCTION%" --profile-directory="%CHROME_PROFILE%" "https://creator.douyin.com/creator-micro/content/upload"
echo Chrome started with the daily Dayamei profile. Confirm Douyin Creator Center is logged in, then run run_win.bat.
pause
