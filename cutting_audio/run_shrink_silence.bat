@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title cutting - 批量压缩静音（递归）

set "BASE=%~dp0"
set "IN=%BASE%in"
set "OUT=%BASE%out"
set "SCRIPT=%BASE%shrink_silence.py"

echo [1/5] 切换到 %BASE%
cd /d "%BASE%" || (echo [错误] 无法进入 %BASE% & pause & exit /b 1)

echo [2/5] 检查 Python...
where python >nul 2>&1 || (echo [错误] 未检测到 Python 3.x & pause & exit /b 1)

echo [3/5] 安装/检测 pydub...
python -c "import importlib; importlib.import_module('pydub')" 1>nul 2>nul
if errorlevel 1 (
  python -m pip install --upgrade pip
  if errorlevel 1 (echo [错误] pip 升级失败 & pause & exit /b 1)
  python -m pip install pydub
  if errorlevel 1 (echo [错误] pydub 安装失败 & pause & exit /b 1)
)

echo [4/5] 准备目录...
if not exist "%IN%"  (mkdir "%IN%")
if not exist "%OUT%" (mkdir "%OUT%")
if not exist "%SCRIPT%" (echo [错误] 缺少 %SCRIPT% & pause & exit /b 1)

echo [5/5] 开始处理：%IN% -> %OUT%
echo.
python "%SCRIPT%"
set "ERR=%ERRORLEVEL%"
echo.
if "%ERR%"=="0" (echo [完成] 全部处理完成。) else (echo [完成] 脚本返回码=%ERR%)
start "" "%OUT%"
echo.
pause
endlocal
