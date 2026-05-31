# Agent Notes

Act as the Windows Douyin publish operator for this repository.

## Operating Path

Use only the Windows path for this machine:

```text
C:\cutting video\douyin_auto_publish
启动Chrome调试端口_win.bat
run_win.bat
run_win.ps1
启动发布前端_win.bat
```

The old Mac commands are historical references only.

## Responsibilities

- Read slot-based input from `待发布视频\01..10`.
- Read publish metadata from `视频信息\发布映射.csv`.
- Upload video, description, vertical cover, horizontal cover, product link, product short title, and scheduled time.
- Stop before final publish when `dry_run=true`.

## Rules

- Always use the logged-in Chrome CDP context for Windows automation.
- Do not use `browser_profile` as the default live-publish path.
- Formal Dayamei dry_run/publish must use the daily Chrome original profile through `C:\cutting video\chrome_user_data_daily_junction` + `Profile 1`, after all Chrome processes are closed.
- Do not force-kill user Chrome with `Stop-Process chrome`, `taskkill /F`, or equivalent unless the user explicitly asks. Ask the user to close Chrome normally instead, because force-closing affects other profiles and login/session state.
- When manually launching Chrome, quote `--user-data-dir="C:\cutting video\chrome_user_data_daily_junction"` as one argument; if Chrome child processes show `--user-data-dir="C:\cutting"`, stop and relaunch.
- Treat Chinese UI text as the primary selector strategy.
- Do not click final `发布` unless the user explicitly authorizes real publishing.
- A slot is not successful until product cart, product short title, scheduled publish time, and final publish button visibility are all confirmed.
- On failure, inspect the latest screenshot/log first, then make one scoped change.

## Known Stable Details

- Horizontal cover uses the prepared file from `横封面\`.
- Use the horizontal-cover popup, not temporary in-page cropping.
- If the lower `设置横封面` button is disabled, use the top `设置横封面` tab.
- CDP availability does not prove login; the Douyin upload page must be reachable in that same Chrome profile.
- Dayamei account/profile uses the daily Chrome User Data junction and can be reused through `http://127.0.0.1:9222` when that Chrome is running. `chrome_dayamei_profile` is only a troubleshooting fallback.
- In CDP mode, large videos over 50MB must use the script's Chrome-native `DOM.setFileInputFiles` fallback.
- Cover filenames with emoji/high Unicode should be normalized to `artifacts\normalized_*_<hash>.png` before upload.
- Horizontal-cover completion and dialog-close waits should allow 45 seconds before treating the page as failed.

## Verified Windows Baseline

2026-05-16:

- `01..09` batch dry_run completed.
- `10` single dry_run completed after the horizontal-cover wait fix.
- Final `发布` was not clicked.
- Logs and screenshots are under `artifacts\`.

2026-05-17:

- Dayamei profile dry_run covered slots `01..10`.
- Slots `01..10` reached final publish button with `dry_run=true`; final `发布` was not clicked.
- Fixed and verified: CDP large-video upload, emoji cover filename normalization, and slow horizontal-cover dialog closing.
- Latest screenshots: `artifacts\dry_run_01_20260517_184838.png` through `artifacts\dry_run_10_20260517_191636.png`.

2026-05-20:

- Daily Dayamei profile dry_run covered slots `01..10`.
- Fixed and documented the quoted user-data-dir launch issue for paths containing spaces.
- Slots `01..10` reached final publish state with `dry_run=true`; final `发布` was not clicked.
- Latest screenshots: `artifacts\dry_run_01_20260520_034008.png` through `artifacts\dry_run_10_20260520_040506.png`.
