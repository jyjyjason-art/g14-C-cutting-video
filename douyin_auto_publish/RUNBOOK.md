# Windows Runbook

本 Runbook 是本机 Windows 的唯一执行手册。Mac 版本已经验证过可行，但本机执行以 `run_win.ps1` / `run_win.bat` 为准。

## 1. 发布前检查

在 `C:\cutting video\douyin_auto_publish` 下确认：

- `待发布视频\01..10` 每个槽位有目标视频。
- `竖封面\` 有映射表指定的竖封面。
- `横封面\` 有映射表指定的横封面。
- `视频信息\发布映射.csv` 字段完整。
- Chrome 已通过 `启动Chrome调试端口_win.bat` 打开，并已登录抖音。

执行预检：

```powershell
cd "C:\cutting video\douyin_auto_publish"
.\.venv\Scripts\python.exe sync_publish_mapping.py
.\.venv\Scripts\python.exe precheck_batch.py --apply-time-fixes
```

预期：输出 10 个有效槽位，问题数为 0。

## 2. 启动登录态 Chrome

双击：

```text
启动Chrome调试端口_win.bat
```

该入口必须使用日常 Chrome 的“大牙妹”原始 profile。实现方式是用 junction 指向日常 Chrome User Data：

```text
C:\cutting video\chrome_user_data_daily_junction
  -> %LOCALAPPDATA%\Google\Chrome\User Data
--profile-directory="Profile 1"
--remote-debugging-port=9222
```

确认端口：

```powershell
Invoke-RestMethod http://127.0.0.1:9222/json/version
```

能返回浏览器信息只代表 CDP 可连接；仍需确认当前 Chrome 已登录抖音并能打开发布页。

如果手工从 PowerShell 启动 Chrome，不要把 `--user-data-dir` 拆成数组参数。路径 `C:\cutting video\...` 带空格，必须整体加引号：

```powershell
Start-Process -FilePath "C:\Program Files\Google\Chrome\Application\chrome.exe" -ArgumentList '--remote-debugging-port=9222 --remote-debugging-address=127.0.0.1 --remote-allow-origins=* --no-first-run --no-default-browser-check --user-data-dir="C:\cutting video\chrome_user_data_daily_junction" --profile-directory="Profile 1" "https://creator.douyin.com/creator-micro/content/upload"'
```

验证进程参数：

```powershell
Get-CimInstance Win32_Process |
  Where-Object { $_.Name -eq "chrome.exe" -and $_.CommandLine -match "remote-debugging-port=9222" } |
  Select-Object -First 1 -ExpandProperty CommandLine
```

必须看到完整的 `--user-data-dir="C:\cutting video\chrome_user_data_daily_junction"`，不能是 `--user-data-dir="C:\cutting"`。

## 3. 全槽位 dry_run

双击：

```text
run_win.bat
```

或手动执行：

```powershell
cd "C:\cutting video\douyin_auto_publish"
.\run_win.ps1
```

默认会运行：

```powershell
.\.venv\Scripts\python.exe run_publish.py --slots all --keep-open --cdp-url http://127.0.0.1:9222 --require-cdp
```

预期：

- 依次处理 `01..10`。
- 上传视频。
- 填写标题/描述。
- 上传竖封面。
- 上传横封面。
- 添加商品链接并选择商品。
- 设置定时发布时间。
- 输出 `dry_run=true，未点击发布按钮`。

## 4. 单槽位复测

```powershell
cd "C:\cutting video\douyin_auto_publish"
.\.venv\Scripts\python.exe run_publish.py --slots 10 --keep-open --cdp-url http://127.0.0.1:9222 --require-cdp
```

适用场景：

- 某一个槽位上传失败。
- 横封面弹窗关闭等待异常。
- 商品选择或定时发布时间需要单独复核。

## 5. 前端方式

双击：

```text
启动发布前端_win.bat
```

打开：

```text
http://127.0.0.1:8766
```

前端的 Windows 运行按钮会调用 `run_win.ps1`。如果已有任务在跑，前端会拒绝重复启动。

## 6. 横封面故障处理

稳定策略：

- 不依赖页面内临时裁切作为最终横封面。
- 使用 `横封面\` 中的正式 4:3 图片。
- 先进入 `横封面4:3`。
- 若底部 `设置横封面` 不可点，使用顶部 `设置横封面` 标签。
- 等待弹窗关闭时以弹窗容器状态为准，不用全页文本判断。

已在 Windows 修复：

- 图片尺寸读取和裁切从 Mac `sips` 改为 Pillow。
- 上传输入框等待时间提高到 60 秒。
- 横封面弹窗关闭等待提高到 45 秒。

## 7. 正式发布边界

当前默认只做 `dry_run`。正式发布前必须再次确认：

- 10 个槽位发布时间正确。
- 商品链接和商品短标题正确。
- 竖封面、横封面回填正确。
- 用户明确授权点击最终 `发布`。

未经明确授权，不修改脚本去点击最终发布按钮。

## 8. Windows 验证记录

验证日期：2026-05-16。

- 语法验证通过：`run_publish.py`、`precheck_batch.py`、`publish_frontend.py`、`sync_publish_mapping.py`、`batch_overview.py`、`prepare_horizontal_covers.py`。
- 预检通过：10 个 active slots，0 problems。
- 全槽位 `01..09` 批量 dry_run 成功：`artifacts\all_slots_dry_run_20260515_235335.log`。
- 槽位 `10` 修复后 dry_run 成功：`artifacts\slot10_dry_run_20260516_001652.log`。
- 最终截图：`artifacts\dry_run_01_20260515_235544.png` 到 `artifacts\dry_run_10_20260516_001855.png`。

验证日期：2026-05-17，大牙妹 Chrome profile。

- 旧验证曾使用 `chrome_dayamei_profile` 排障；正式 dry_run / 发布改为使用日常 Chrome 原始 profile：`%LOCALAPPDATA%\Google\Chrome\User Data` + `Profile 1`。
- 预检通过：10 个 active slots，0 problems。
- 失败经验 1：CDP 模式下，Playwright `set_input_files` 不能把大于 50MB 的视频传给非同进程浏览器，表现为找不到可用视频上传框或 `Cannot transfer files larger than 50Mb`。已修复：失败后走 Chrome 原生 `DOM.setFileInputFiles`，把本机文件路径交给大牙妹 Chrome。
- 失败经验 2：槽位 04 的竖封面文件名包含 emoji，页面提示“不支持的图片格式”。已修复：封面标准化时遇到非 BMP 文件名或需要裁切，生成 `artifacts\normalized_*_<hash>.png` 再上传。
- 失败经验 3：槽位 09 横封面上传后，页面处理时间超过原等待，误判“横封面弹窗未正常关闭”。已修复：横封面完成按钮和弹窗关闭等待恢复为 45 秒。
- 成功证据：槽位 `01..10` 均 dry run 到最终发布前，日志输出 `dry_run=true，未点击发布按钮`。
- 证据日志：
  - `artifacts\dayamei_slot01_dryrun_after_cdp_file_20260517_184341.log`
  - `artifacts\dayamei_all_slots_dryrun_after_cdp_file_20260517_184628.log`
  - `artifacts\dayamei_slot04_dryrun_after_cover_normalize_20260517_185529.log`
  - `artifacts\dayamei_slots05_10_dryrun_after_fixes_20260517_185854.log`
  - `artifacts\dayamei_slots09_10_dryrun_after_cover_wait_20260517_191104.log`
- 最终截图：`artifacts\dry_run_01_20260517_184838.png` 到 `artifacts\dry_run_10_20260517_191636.png`。
- 说明：本次为分段 dry run，修复后补跑失败槽位完成全覆盖；最终 `发布` 未点击。
## 浏览器风控启动规则

正式 dry_run / 发布前：

1. 用户手动、正常关闭所有 Chrome 窗口。不要用强制结束进程的方式关闭。
2. 用 `启动Chrome调试端口_win.bat` 启动日常 Chrome 的“大牙妹”原始 profile。
3. 脚本会通过 `C:\cutting video\chrome_user_data_daily_junction` 指向 `%LOCALAPPDATA%\Google\Chrome\User Data`，绕过 Chrome 136+ 对默认 User Data 的 CDP 限制，同时实际读写仍是日常 Chrome 数据目录。
4. 确认 9222 Chrome 是 `C:\cutting video\chrome_user_data_daily_junction` + `Profile 1`。
5. 再执行 `run_win.bat` 或 `run_publish.py --slots ... --cdp-url http://127.0.0.1:9222 --require-cdp`。

不要默认使用复制 profile。复制 profile 只用于排障，不能作为正式发布路径。

注意：为了保护其它 Chrome profile 和网页登录态，自动化流程不得主动执行 `Stop-Process chrome`、`taskkill /F` 或类似强杀命令。若 Chrome 仍在运行，启动脚本应拒绝启动并提示用户手动正常退出。强制结束 Chrome 可能导致其它账号窗口被关闭、页面恢复异常、部分网站要求重新登录。

## 单槽位失败处理规则

批量 dry_run 时，如果某个槽位因为商品链接不可推广、商品未搜索到、页面弹窗或单槽位资料问题卡住，不要反复重试阻断整批流程。

标准处理：

1. 保留失败截图、HTML 和日志。
2. 记录失败槽位和明确原因。
3. 跳过该槽位，继续 dry_run 后续槽位。
4. 全部可继续槽位跑完后，只针对失败槽位更换资料或修复问题，再单独补跑。

2026-05-18 验证案例：槽位 `09` 商品链接在抖音页面提示“未搜索到对应商品 / 平台限制推广商品”，因此先跳过 `09`，继续补跑 `10`。`10` 已成功到最终发布前，`09` 等更换可推广商品链接后单独补跑。

## 2026-05-20 验证记录

- 预检通过：10 个 active slots，0 problems。
- Chrome 启动前已关闭所有 Chrome。
- 第一次手工启动时发现带空格路径未被完整传给 Chrome 子进程，子进程显示 `--user-data-dir="C:\cutting"`；该状态不能用于正式 dry run。
- 解决：停止 Chrome，改用单个 `-ArgumentList` 字符串，并显式写成 `--user-data-dir="C:\cutting video\chrome_user_data_daily_junction"`。
- 修复后验证：CDP `http://127.0.0.1:9222/json/version` 返回 `Chrome/148.0.7778.168`，Chrome 主进程参数为完整 junction 路径 + `Profile 1`。
- `01..10` 均生成 dry run 截图，最终 `发布` 未点击。
- 证据截图：`artifacts\dry_run_01_20260520_034008.png` 到 `artifacts\dry_run_10_20260520_040506.png`。
