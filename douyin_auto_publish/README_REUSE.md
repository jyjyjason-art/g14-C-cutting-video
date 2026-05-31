# Reuse Notes

下次继续本项目时，先按以下顺序接手，不要重新摸索旧 Mac 流程。

1. 读 `README.md`，确认 Windows 主流程。
2. 读 `RUNBOOK.md`，确认执行和故障处理。
3. 读 `AGENTS.md`，确认安全边界和验证要求。
4. 看最近的 `artifacts\*.log` 与 `artifacts\dry_run_*.png`。
5. 如需调试，再读 `run_win.ps1`、`run_publish.py`、`selectors\douyin_default_selectors.json`。

当前可复用结论：

- 本机执行入口是 `run_win.bat` / `run_win.ps1`。
- Chrome 必须通过 `启动Chrome调试端口_win.bat` 启动并保持登录。
- 横封面方案已迁移到 Windows：使用 `横封面\` 中的 4:3 文件，通过独立横封面弹窗上传。
- 默认 `dry_run`，未授权不点击最终发布。

2026-05-17 新增复用结论：

- 大牙妹 profile 对应 `chrome_dayamei_profile`，当前可通过 `http://127.0.0.1:9222` 复用登录态。
- CDP 下大视频上传必须允许脚本 fallback 到 Chrome 原生 `DOM.setFileInputFiles`，不要回退到隔离浏览器。
- 封面文件名含 emoji 时，先使用脚本生成的 `artifacts\normalized_*_<hash>.png` 安全副本上传。
- 横封面弹窗处理慢时按 45 秒等待，不按短等待误判失败。
- 最近完整 dry run 证据：`artifacts\dry_run_01_20260517_184838.png` 到 `artifacts\dry_run_10_20260517_191636.png`。
