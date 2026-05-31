# Windows 部署说明

## 1. 环境安装

```powershell
cd "C:\cutting video\douyin_auto_publish"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

当前依赖：

- `playwright==1.53.0`
- `pillow==11.3.0`

## 2. 启动 Chrome 登录态

双击：

```text
启动Chrome调试端口_win.bat
```

然后在该 Chrome 内确认抖音创作者后台已登录。

默认 CDP 地址：

```text
http://127.0.0.1:9222
```

大牙妹正式 dry_run / 发布当前使用日常 Chrome 原始 profile：

```text
C:\cutting video\chrome_user_data_daily_junction
  -> %LOCALAPPDATA%\Google\Chrome\User Data
--profile-directory="Profile 1"
--remote-debugging-port=9222
```

正式执行前必须由用户正常关闭所有 Chrome，再启动上述 profile。当该 profile 已经以 9222 端口启动时，直接复用它，不要切换到隔离 `browser_profile` 或复制出来的 `chrome_dayamei_profile`。

不要用 `Stop-Process chrome`、`taskkill /F` 或类似方式强制关闭用户 Chrome。强杀会影响其它 Chrome profile、网页登录态、未保存页面和窗口恢复状态。

手工启动时必须引用带空格路径：

```powershell
Start-Process -FilePath "C:\Program Files\Google\Chrome\Application\chrome.exe" -ArgumentList '--remote-debugging-port=9222 --remote-debugging-address=127.0.0.1 --remote-allow-origins=* --no-first-run --no-default-browser-check --user-data-dir="C:\cutting video\chrome_user_data_daily_junction" --profile-directory="Profile 1" "https://creator.douyin.com/creator-micro/content/upload"'
```

如果 Chrome 子进程显示 `--user-data-dir="C:\cutting"`，说明路径被空格截断，不能继续发布，必须关闭 Chrome 后重新启动。

## 3. 一键执行

双击：

```text
run_win.bat
```

或：

```powershell
cd "C:\cutting video\douyin_auto_publish"
.\run_win.ps1
```

脚本会自动执行：

```powershell
.\.venv\Scripts\python.exe sync_publish_mapping.py
.\.venv\Scripts\python.exe precheck_batch.py --apply-time-fixes
.\.venv\Scripts\python.exe run_publish.py --slots all --keep-open --cdp-url http://127.0.0.1:9222 --require-cdp
```

## 4. 前端启动

双击：

```text
启动发布前端_win.bat
```

访问：

```text
http://127.0.0.1:8766
```

## 5. 非默认端口

如需改 CDP 端口：

```powershell
$env:DOUYIN_CDP_URL="http://127.0.0.1:9223"
.\run_win.bat
```

## 6. 当前 Windows 验证

2026-05-16 已确认：

- 环境可安装。
- Chrome CDP 登录态可连接并可访问抖音发布页。
- 10 个槽位预检通过。
- `01..09` 批量 dry_run 成功。
- `10` 修复后 dry_run 成功。
- 脚本默认停在最终发布前，不点击 `发布`。

2026-05-17 已确认：

- 大牙妹 profile 通过 `http://127.0.0.1:9222` dry run。
- 10 个槽位预检通过。
- `01..10` 均到最终发布前，最终 `发布` 未点击。
- 已修复 CDP 大视频上传限制：大于 50MB 视频通过 Chrome 原生 `DOM.setFileInputFiles` 设置本机路径。
- 已修复 emoji 封面文件名问题：生成 `artifacts\normalized_*_<hash>.png` 安全副本上传。
- 已修复横封面慢处理误判：横封面完成和弹窗关闭按 45 秒等待。

2026-05-20 已确认：

- 已关闭所有 Chrome 后使用日常大牙妹 profile dry run。
- 预检 10 个槽位通过，问题数 0。
- 已修复手工启动时 `C:\cutting video\...` 空格路径被截断的问题。
- `01..10` 均到最终发布前，最终 `发布` 未点击。
- 证据截图：`artifacts\dry_run_01_20260520_034008.png` 到 `artifacts\dry_run_10_20260520_040506.png`。
