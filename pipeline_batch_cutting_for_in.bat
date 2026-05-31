@echo off
cd /d "C:\cutting video"
python -m scripts.pipeline_batch --config config.yml
pause
