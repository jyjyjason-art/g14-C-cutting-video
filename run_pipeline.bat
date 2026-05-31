@echo off
cd /d "C:\cutting video"
python -m scripts.pipeline --config config.yml
pause
