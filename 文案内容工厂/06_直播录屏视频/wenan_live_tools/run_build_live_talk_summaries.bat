@echo off
setlocal
cd /d %~dp0
python build_live_talk_summaries.py %*
endlocal
