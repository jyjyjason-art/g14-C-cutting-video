@echo off
setlocal
cd /d "%~dp0"

REM 批量转换 output 目录下所有 jsonl 为同名 xlsx
for %%f in ("output\*.jsonl") do (
    echo Converting %%~nxf ...
    python json_to_excel.py --input "%%~f" --output "%%~dpnf.xlsx"
)

echo Done.
endlocal
