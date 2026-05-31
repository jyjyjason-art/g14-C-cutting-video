@echo off
setlocal

if "%~1"=="" (
  echo Usage:
  echo   run_social_batch_download.bat links.txt
  echo   run_social_batch_download.bat links.csv --cookies-from-browser edge
  exit /b 1
)

python "%~dp0scripts\social_batch_download.py" %*
