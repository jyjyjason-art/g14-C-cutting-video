@echo off
:: Force kill chrome to reset window size
taskkill /F /IM chrome.exe /T >nul 2>&1

:: Change directory
cd /d "%~dp0"

:: Create cache folder
if not exist "chrome_data_task1" mkdir "chrome_data_task1"

:: Start Chrome (0.8 scale, maximized)
echo [Step 1] Launching Chrome...
start "" /max "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="%~dp0chrome_data_task1" --window-size=1920,1080 --force-device-scale-factor=0.8 --start-maximized --disable-backgrounding-occluded-windows

:: Wait for Chrome to load
echo [Step 2] Waiting 5 seconds...
timeout /t 5 >nul

:: Run Python script
echo [Step 3] Running Python script...
python buyin_scrape_videos.py

pause