@echo off
setlocal
REM 启动带远程调试端口的 Chrome，使用独立用户数据目录
"%ProgramFiles%\Google\Chrome\Application\chrome.exe" ^
  --remote-debugging-port=9222 ^
  --user-data-dir="C:\chrome_buyin_profile"
endlocal
