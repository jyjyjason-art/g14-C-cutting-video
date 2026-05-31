# 浏览器风控硬规则

- 自动发布 / dry_run 必须优先使用日常 Chrome 里的“大牙妹”原始 profile：`%LOCALAPPDATA%\Google\Chrome\User Data` + `--profile-directory="Profile 1"`。
- 执行自动发布 / dry_run 前必须由用户手动、正常关闭所有 Chrome 窗口，让自动发布独占启动 Chrome。
- 严禁为了启动自动发布而用 `Stop-Process chrome`、`taskkill /F` 或其它强制杀进程方式关闭用户 Chrome，除非用户明确要求。强杀会影响其它 Chrome profile、网页登录态、窗口恢复状态和未保存页面。
- 不再默认使用复制出来的 `chrome_dayamei_profile` 或其它隔离 profile 作为正式发布路径；这些只能作为排障备选，并且必须明确告知用户。
- 如果 9222 已经存在但不是按上述原始 profile 启动，不能直接复用，必须先停下并重新按标准流程启动。
- `C:\cutting video\...` 路径含空格，手工启动 Chrome 时必须检查进程参数，确认子进程也是完整的 `--user-data-dir="C:\cutting video\chrome_user_data_daily_junction"`，不能是被截断的 `C:\cutting`。

# Agents

本文件定义本项目在 Windows 上继续维护和执行时的固定口径。

## 当前任务类型判断

涉及发布系统时，默认先判断是：

- 调研：只读代码、日志、文档或页面状态。
- 修复：针对已出现的脚本/页面错误做最小改动。
- 实现：新增明确要求的能力。
- 审查：找风险、回归、缺测试，不主动大改。

任何执行前先找最短可验证路径：入口脚本、配置、映射表、选择器、最近日志。

## Windows 主流程

项目根目录：

```text
C:\cutting video\douyin_auto_publish
```

本机固定入口：

- `启动Chrome调试端口_win.bat`
- `run_win.bat`
- `run_win.ps1`
- `启动发布前端_win.bat`

不再把 Mac 的 `.command` 文件作为 Windows 执行入口。

## 数据结构

当前工作台目录：

```text
待发布视频\01..10
视频信息\发布映射.csv
竖封面
横封面
```

`发布映射.csv` 字段：

```text
槽位, 视频文件名, 视频描述, 商品链接, 商品短标题, 竖封面文件名, 横封面文件名, 定时发布时间, 发布状态, 抖音作品链接, 备注
```

## 执行规则

1. 先运行同步和预检。
2. 只使用已登录 Chrome 的 CDP 会话。
3. CDP 端口可用不等于登录态可用，必须确认页面能访问抖音创作者后台。
4. 默认 `dry_run=true`，停在最终发布前。
5. 未经用户明确授权，不点击最终 `发布`。
6. 同一种错误最多连续尝试 3 次；没有新证据时停止并汇报卡点。

标准命令：

```powershell
cd "C:\cutting video\douyin_auto_publish"
.\.venv\Scripts\python.exe sync_publish_mapping.py
.\.venv\Scripts\python.exe precheck_batch.py --apply-time-fixes
.\.venv\Scripts\python.exe run_publish.py --slots all --keep-open --cdp-url http://127.0.0.1:9222 --require-cdp
```

## 封面规则

- 竖封面和横封面是两个独立入口。
- 竖封面从 `竖封面\` 上传。
- 横封面从 `横封面\` 上传，不依赖页面内临时裁切结果。
- 横封面优先走 `横封面4:3` / `设置横封面` 弹窗。
- 底部切换按钮不可用时，使用顶部 `设置横封面` 标签。

## 已知 Windows 适配点

- 图片尺寸读取、横封面裁切已从 Mac `sips` 改为 Pillow。
- 文件上传等待时间已按 Windows 文件选择/页面响应放宽。
- `publish_frontend.py` 在 Windows 调用 `run_win.ps1`，不调用 `run.command`。
- `run_win.ps1` 默认强制 `--require-cdp`，避免误用未登录隔离浏览器。
- `selectors\douyin_default_selectors.json` 已补充上传解析和封面入口识别文本。
- 大牙妹正式 dry_run / 发布必须使用日常 Chrome 原始 profile：`%LOCALAPPDATA%\Google\Chrome\User Data` + `Profile 1`，并通过 `http://127.0.0.1:9222` 接管。
- CDP 下大于 50MB 的视频不能依赖 Playwright 传输文件，脚本必须允许 fallback 到 Chrome 原生 `DOM.setFileInputFiles`。
- 封面文件名包含 emoji 等高位 Unicode 时，先用 Pillow 生成 `artifacts\normalized_*_<hash>.png` 安全副本再上传。
- 横封面上传后页面处理可能较慢，完成按钮和弹窗关闭等待按 45 秒处理。
- 手工 PowerShell 启动 Chrome 时，不要让 `--user-data-dir` 路径被空格截断；优先使用 `启动Chrome调试端口_win.bat`，必要时用单个 `-ArgumentList` 字符串并显式引用 user-data-dir。
- “关闭所有 Chrome”只表示用户正常退出 Chrome；维护者不能主动强杀用户浏览器。若 Chrome 仍在运行，应提示用户自行处理，而不是代替用户关闭。

## 验证基线

2026-05-16 Windows 已验证：

- Python 编译检查通过。
- `precheck_batch.py --apply-time-fixes` 后 10 个槽位无问题。
- CDP 登录态发布页可用。
- `01..09` 批量 dry_run 成功。
- `10` 横封面等待修复后单槽位 dry_run 成功。
- dry_run 截图和日志保存在 `artifacts\`。

2026-05-17 大牙妹 profile 已验证：

- 预检 10 个 active slots，0 problems。
- 槽位 `01..10` 均 dry run 到最终发布前，日志输出 `dry_run=true，未点击发布按钮`。
- 修复并验证了 3 个卡点：CDP 大视频上传、emoji 封面文件名、横封面弹窗慢关闭。
- 证据截图：`artifacts\dry_run_01_20260517_184838.png` 到 `artifacts\dry_run_10_20260517_191636.png`。
- 证据日志见 `RUNBOOK.md` 的 2026-05-17 验证记录。

2026-05-20 日常大牙妹 profile 已验证：

- 预检 10 个 active slots，0 problems。
- Chrome 启动前已关闭所有 Chrome。
- 修复启动卡点：带空格的 user-data-dir 必须完整引用，否则 Chrome 子进程会显示 `--user-data-dir="C:\cutting"`。
- 槽位 `01..10` 均 dry run 到最终发布前，最终 `发布` 未点击。
- 证据截图：`artifacts\dry_run_01_20260520_034008.png` 到 `artifacts\dry_run_10_20260520_040506.png`。

维护者后续改动必须重新跑对应验证命令，不能只凭阅读判断完成。
