# 抖音带货视频挂车自动发布系统（Windows 版）

本目录是从 Mac 已跑通版本迁移到本机 Windows 的可执行版本。当前主流程只按 Windows 执行，Mac 上的 `.command`、`/Users/...`、`.venv/bin/python` 等口径不再作为本机发布入口。

## 当前结论

- 系统适用于本机 Windows 部署。
- 封面上传方案可以迁移：竖封面、横封面仍按两个独立入口处理，横封面使用离线准备好的 4:3 文件，通过 `横封面4:3` 弹窗上传。
- Windows 执行必须复用已登录 Chrome 的 CDP 调试端口，避免 Playwright 打开未登录的隔离浏览器。
- 大牙妹账号正式 dry_run / 发布必须使用日常 Chrome 原始 profile：`%LOCALAPPDATA%\Google\Chrome\User Data` + `Profile 1`，并通过 `http://127.0.0.1:9222` 接管。
- 由于路径 `C:\cutting video\...` 带空格，手工从 PowerShell 启动 Chrome 时必须把 `--user-data-dir="C:\cutting video\chrome_user_data_daily_junction"` 整体加引号；否则 Chrome 子进程可能退化成 `--user-data-dir="C:\cutting"`，不能作为正式发布环境。
- 默认验证模式是 `dry_run=true`，会停在最终 `发布` 按钮前，不会自动点击发布。

## 项目路径

```text
C:\cutting video\douyin_auto_publish
├─ 待发布视频\01..10
├─ 视频信息\发布映射.csv
├─ 竖封面
├─ 横封面
├─ selectors\douyin_default_selectors.json
├─ run_publish.py
├─ run_win.ps1
├─ run_win.bat
├─ 启动Chrome调试端口_win.bat
└─ 启动发布前端_win.bat
```

`发布映射.csv` 固定字段：

```text
槽位, 视频文件名, 视频描述, 商品链接, 商品短标题, 竖封面文件名, 横封面文件名, 定时发布时间, 发布状态, 抖音作品链接, 备注
```

## Windows 固定执行流程

1. 双击 `启动Chrome调试端口_win.bat`。
2. 在打开的 Chrome 中确认已登录抖音创作者后台。
3. 打开或保持发布页：`https://creator.douyin.com/creator-micro/content/upload`
4. 双击 `run_win.bat` 执行 01..10 槽位。

`run_win.bat` 会调用 `run_win.ps1`，自动执行：

```powershell
.\.venv\Scripts\python.exe sync_publish_mapping.py
.\.venv\Scripts\python.exe precheck_batch.py --apply-time-fixes
.\.venv\Scripts\python.exe run_publish.py --slots all --keep-open --cdp-url http://127.0.0.1:9222 --require-cdp
```

如果 Chrome CDP 未启动，脚本会停止并提示先运行 `启动Chrome调试端口_win.bat`。

## 前端控制台

需要网页按钮操作时，双击：

```text
启动发布前端_win.bat
```

默认打开：

```text
http://127.0.0.1:8766
```

前端的“运行发布”在 Windows 下同样调用 `run_win.ps1`，不会调用 Mac 的 `run.command`。

## 单槽位调试命令

```powershell
cd "C:\cutting video\douyin_auto_publish"
.\.venv\Scripts\python.exe run_publish.py --slots 10 --keep-open --cdp-url http://127.0.0.1:9222 --require-cdp
```

默认配置文件里 `dry_run=true`，最终不会点击 `发布`。只有在用户明确授权正式发布后，才允许改成真实发布模式。

## 封面策略

- 竖封面：从 `竖封面\` 按映射表文件名上传。
- 横封面：从 `横封面\` 上传预生成的 4:3 图片。
- 横封面必须进入独立 `横封面4:3` / `设置横封面` 流程。
- 当底部 `设置横封面` 按钮暂不可用时，优先使用弹窗顶部 `设置横封面` 标签切换。
- `封面效果检测通过` 是理想结果；页面偶发质量提示时，以主表单是否回填成功和流程是否能继续为准，需截图留证。
- 封面文件名含 emoji 或需要裁切时，脚本会生成 `artifacts\normalized_*_<hash>.png` 安全副本再上传。
- 横封面上传后页面处理较慢时，脚本按 45 秒等待完成按钮和弹窗关闭。

## 大牙妹日常 profile 经验

- CDP 模式下，大于 50MB 的视频不能依赖 Playwright 直接传输给浏览器；脚本已 fallback 到 Chrome 原生 `DOM.setFileInputFiles`。
- 不要为了绕过 CDP 上传问题改用隔离 `browser_profile`，否则会丢失大牙妹登录态。
- 正式 dry_run / 发布前必须关闭所有 Chrome，再使用 `启动Chrome调试端口_win.bat` 或严格引用参数启动：

```powershell
Start-Process -FilePath "C:\Program Files\Google\Chrome\Application\chrome.exe" -ArgumentList '--remote-debugging-port=9222 --remote-debugging-address=127.0.0.1 --remote-allow-origins=* --no-first-run --no-default-browser-check --user-data-dir="C:\cutting video\chrome_user_data_daily_junction" --profile-directory="Profile 1" "https://creator.douyin.com/creator-micro/content/upload"'
```

- 启动后必须确认进程参数中存在完整的 `--user-data-dir="C:\cutting video\chrome_user_data_daily_junction"` 和 `--profile-directory="Profile 1"`。
- 最近完整 dry run 证据：`artifacts\dry_run_01_20260517_184838.png` 到 `artifacts\dry_run_10_20260517_191636.png`。

## 已验证结果（Windows）

验证日期：2026-05-16。

- `python -m py_compile run_publish.py precheck_batch.py publish_frontend.py sync_publish_mapping.py batch_overview.py prepare_horizontal_covers.py` 通过。
- `precheck_batch.py --apply-time-fixes` 后，10 个槽位均无预检问题。
- CDP Chrome 登录态可用，发布页可打开。
- 槽位 `01..09` 批量 `dry_run` 成功，日志：`artifacts\all_slots_dry_run_20260515_235335.log`。
- 槽位 `10` 在横封面等待超时修复后单独 `dry_run` 成功，日志：`artifacts\slot10_dry_run_20260516_001652.log`。
- 截图证据位于 `artifacts\dry_run_01_20260515_235544.png` 到 `artifacts\dry_run_10_20260516_001855.png`。

验证日期：2026-05-17。

- 大牙妹 profile 预检 10 个槽位无问题。
- `01..10` 均 dry run 到最终发布前，最终 `发布` 未点击。
- 已修复并复用：CDP 大视频上传、emoji 封面文件名、横封面弹窗慢关闭。

验证日期：2026-05-20。

- 预检通过：10 个 active slots，0 problems，发布时间为 `2026/5/20 7:00:00` 到 `2026/5/20 16:00:00`。
- 已按风控要求关闭所有 Chrome，再用日常大牙妹 profile 启动 CDP。
- 启动问题：第一次手工 `Start-Process -ArgumentList @(...)` 时，带空格的 user-data-dir 在 Chrome 子进程中被拆成 `C:\cutting`。处理方式：停止 Chrome，改用单个参数字符串并显式引用 `--user-data-dir="C:\cutting video\chrome_user_data_daily_junction"`。
- 修复后 CDP 返回 `Chrome/148.0.7778.168`，进程参数显示完整 junction 路径和 `Profile 1`。
- `01..10` 均 dry run 到最终发布前，最终 `发布` 未点击。
- 证据截图：`artifacts\dry_run_01_20260520_034008.png` 到 `artifacts\dry_run_10_20260520_040506.png`。

## 安全边界

- 未经明确授权，不点击最终 `发布`。
- 不使用未登录的 `browser_profile` 作为真实发布默认入口。
- 不再按 Mac 路径执行。
- 同一错误连续 3 次无新线索时停止重试，先汇报卡点。
# 浏览器使用硬规则

正式 dry_run / 发布前必须先关闭所有 Chrome，然后使用日常 Chrome 的“大牙妹”原始 profile 启动 CDP：

```text
C:\cutting video\chrome_user_data_daily_junction
  -> %LOCALAPPDATA%\Google\Chrome\User Data
--profile-directory="Profile 1"
--remote-debugging-port=9222
```

启动脚本使用 Junction 指向日常 Chrome 数据目录，避免 Chrome 136+ 不开放默认 User Data CDP 的限制；`chrome_dayamei_profile`、`chrome_debug_profile_win` 等项目内 profile 只作为排障备选，不作为正式发布默认路径。

关闭 Chrome 必须由用户正常退出，不能由自动化强杀。不得执行 `Stop-Process chrome`、`taskkill /F` 等命令去替用户关闭浏览器，否则会影响其它 Chrome profile、日常网页登录态和未保存页面。若 Chrome 正在运行，标准做法是停止自动发布启动并提示用户手动关闭。
