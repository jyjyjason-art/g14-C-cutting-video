@echo off
setlocal
cd /d "%~dp0"

REM 批量模式：读取 input/urls.txt，输出到 output 目录
REM 如需手动就位后采集，可追加 --attach_only 或 --skip_prepare
python buyin_scrape_videos.py --file urls.txt --max_per_page 12 %*

endlocal
