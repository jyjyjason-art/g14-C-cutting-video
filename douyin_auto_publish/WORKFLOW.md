# Windows Workflow

本 Workflow 记录当前 Windows 版抖音带货视频挂车发布链路。

## 目标

把 `01..10` 槽位的视频、描述、商品链接、竖封面、横封面、定时发布时间自动填入抖音创作者后台，并在 `dry_run` 下停在最终 `发布` 前。

## 固定链路

1. 准备数据：
   - `待发布视频\01..10`
   - `视频信息\发布映射.csv`
   - `竖封面\`
   - `横封面\`
2. 用户正常关闭所有 Chrome 后启动 Windows CDP Chrome：
   - `启动Chrome调试端口_win.bat`
3. 确认 CDP Chrome 使用日常“大牙妹”profile：`C:\cutting video\chrome_user_data_daily_junction` + `Profile 1`。
4. 确认登录抖音创作者后台。
5. 执行：
   - `run_win.bat`
6. 检查：
   - 控制台日志。
   - `artifacts\dry_run_*.png` 截图。
   - 映射表发布状态。

## 脚本顺序

```powershell
.\.venv\Scripts\python.exe sync_publish_mapping.py
.\.venv\Scripts\python.exe precheck_batch.py --apply-time-fixes
.\.venv\Scripts\python.exe run_publish.py --slots all --keep-open --cdp-url http://127.0.0.1:9222 --require-cdp
```

`run_win.ps1` 已封装以上顺序。

## 页面动作顺序

每个槽位：

1. 进入上传页。
2. 上传视频。
3. 等待视频解析到可编辑状态。
4. 填写视频描述。
5. 打开封面设置。
6. 上传 `竖封面\` 对应图片。
7. 切到 `横封面4:3` / `设置横封面`。
8. 上传 `横封面\` 对应 4:3 图片。
9. 添加商品链接并选择商品。
10. 填写商品短标题。
11. 设置定时发布时间。
12. `dry_run=true` 时停止，不点击最终发布。

## 关键选择器经验

- 上传完成不只看单一文本，`文件解析中`、`设置封面`、`竖封面3:4`、`横封面4:3` 都可作为页面进入可操作状态的证据。
- 横封面切换不能只依赖底部按钮，顶部 `设置横封面` 标签更稳。
- 横封面弹窗关闭判断以弹窗容器状态为准，避免全页仍有同名文本导致误判。
- 大牙妹正式 dry_run / 发布通过日常 Chrome User Data 的 junction + `Profile 1` + `http://127.0.0.1:9222` 复用；`chrome_dayamei_profile` 只作为排障备选。
- 因 `C:\cutting video\...` 路径带空格，手工启动时必须显式引用 `--user-data-dir="C:\cutting video\chrome_user_data_daily_junction"`，并检查 Chrome 子进程没有退化成 `--user-data-dir="C:\cutting"`。
- CDP 模式上传大视频时，如果 Playwright 文件传输触发 50MB 限制，使用 Chrome 原生 `DOM.setFileInputFiles` 设置本机文件路径。
- 封面原文件名含 emoji 时，不直接交给网页上传控件，先上传 `artifacts\normalized_*_<hash>.png`。
- 横封面上传后如果页面仍在处理中，允许 45 秒等待完成按钮可用和弹窗关闭。

## Windows 验证结果

2026-05-16：

- `01..09` 全槽位 dry_run 批量通过。
- `10` 修复横封面等待后 dry_run 单独通过。
- 最终发布按钮均未点击。
- 证据日志：
  - `artifacts\all_slots_dry_run_20260515_235335.log`
  - `artifacts\slot10_dry_run_20260516_001652.log`
- 截图：
  - `artifacts\dry_run_01_20260515_235544.png`
  - `artifacts\dry_run_10_20260516_001855.png`

2026-05-17：

- 使用大牙妹 Chrome profile dry_run。
- `01..10` 均到发布前，最终 `发布` 未点击。
- 中间卡点已修复并复测：CDP 大视频上传、emoji 封面、横封面慢关闭。
- 截图：
  - `artifacts\dry_run_01_20260517_184838.png`
  - `artifacts\dry_run_10_20260517_191636.png`

2026-05-20：

- 使用日常“大牙妹”profile dry_run。
- 预检 10 个 active slots，0 problems。
- 启动卡点：手工 PowerShell 数组参数导致带空格的 user-data-dir 在子进程里被截断为 `C:\cutting`。
- 解决：停止 Chrome，改用单个参数字符串并显式引用 `--user-data-dir="C:\cutting video\chrome_user_data_daily_junction"`。
- 修复后 `01..10` 均到发布前，最终 `发布` 未点击。
- 截图：
  - `artifacts\dry_run_01_20260520_034008.png`
  - `artifacts\dry_run_10_20260520_040506.png`

## 不再采用的旧路径

- 不在 Windows 上执行 Mac `.command`。
- 不使用 `/Users/...` 路径。
- 不使用 `.venv/bin/python`。
- 不把 CDP 端口可连接当作登录态验证完成。
- 不用 `Stop-Process chrome`、`taskkill /F` 或类似强杀方式替用户关闭 Chrome；只能提示用户手动正常退出。
## 批量 dry_run 中断策略

单个槽位失败不等于整批失败。遇到商品不可推广、商品未搜索到、商品短标题输入框未出现、页面弹窗等单槽位问题时：

- 先保存 `failed_*.png`、`failed_*.html` 和日志。
- 明确记录失败槽位和页面原因。
- 继续跑后续槽位。
- 最后只补跑失败槽位。

2026-05-18 的槽位 `09` 已按此规则处理：页面提示该商品属于限制推广商品，先跳过并继续补跑 `10`，避免 `09` 阻断整批 dry_run。
