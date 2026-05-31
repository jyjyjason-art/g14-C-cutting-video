# Skill: Windows Douyin Auto Publish

Use this skill when maintaining, testing, or operating this Windows deployment of the Douyin product-video auto-publish system.

## Scope

Primary project path:

```text
C:\cutting video\douyin_auto_publish
```

Primary purpose:

- Upload product videos to Douyin Creator Center.
- Attach product links.
- Upload separate vertical and horizontal covers.
- Set scheduled publish time.
- Stop before final publish in `dry_run` unless explicitly authorized.

## Required Windows Path

Use the Windows scripts first:

```text
启动Chrome调试端口_win.bat
run_win.bat
run_win.ps1
启动发布前端_win.bat
```

Do not use Mac `.command` scripts as the Windows operating path.

## Minimum Read Order

For debugging, read only the smallest relevant files first:

1. `run_win.ps1`
2. `run_publish.py`
3. `selectors\douyin_default_selectors.json`
4. `视频信息\发布映射.csv`
5. latest `artifacts\*.log`

Avoid broad rewrites unless the evidence points to a shared failure.

## Standard Validation

```powershell
cd "C:\cutting video\douyin_auto_publish"
.\.venv\Scripts\python.exe sync_publish_mapping.py
.\.venv\Scripts\python.exe precheck_batch.py --apply-time-fixes
.\.venv\Scripts\python.exe run_publish.py --slots all --keep-open --cdp-url http://127.0.0.1:9222 --require-cdp
```

For one slot:

```powershell
.\.venv\Scripts\python.exe run_publish.py --slots 10 --keep-open --cdp-url http://127.0.0.1:9222 --require-cdp
```

Objective success evidence must include stdout/log output and, for browser behavior, screenshots under `artifacts\`.

## Cover Handling

Rules:

- `竖封面\` contains vertical covers.
- `横封面\` contains prepared 4:3 horizontal covers.
- Horizontal cover must be uploaded through the horizontal-cover popup.
- If the lower `设置横封面` button is disabled, use the top `设置横封面` tab.
- Do not rely on temporary in-page cropping as the final horizontal-cover asset.
- If a cover filename contains emoji/high Unicode, use the generated `artifacts\normalized_*_<hash>.png` copy instead of uploading the original filename directly.
- Wait up to 45 seconds for horizontal-cover processing and popup closing before declaring failure.

## CDP File Upload Notes

- Formal Dayamei dry_run/publish uses the daily Chrome profile through `C:\cutting video\chrome_user_data_daily_junction` pointing to `%LOCALAPPDATA%\Google\Chrome\User Data`, with `--profile-directory="Profile 1"` and `http://127.0.0.1:9222`.
- `chrome_dayamei_profile` is only a troubleshooting fallback, not the formal publish path.
- Because `C:\cutting video\...` contains a space, manual Chrome launch must quote `--user-data-dir="C:\cutting video\chrome_user_data_daily_junction"` and verify the Chrome process did not truncate it to `C:\cutting`.
- In CDP mode, Playwright cannot transfer files larger than 50MB to a non-co-located browser. Keep the Chrome-native `DOM.setFileInputFiles` fallback for product videos.
- Do not switch back to the isolated `browser_profile` to work around CDP upload errors; that loses the logged-in account state.

## Safety

- Default to `dry_run=true`.
- Never click final `发布` without explicit user approval.
- Never force-kill the user's Chrome to prepare automation unless explicitly authorized. If Chrome is running, tell the user to close it normally; forced termination can disrupt other Chrome profiles and web login sessions.
- If the same failure repeats three times without new evidence, stop and report the blocker.
- Treat CDP connectivity as transport only; verify logged-in Douyin page access separately.

## Current Verified Baseline

Windows verified on 2026-05-16:

- Syntax checks passed.
- Precheck passed for 10 slots.
- CDP Chrome login state worked.
- Slot `01..09` batch dry_run passed.
- Slot `10` passed after horizontal-cover wait adjustment.

Dayamei profile verified on 2026-05-17:

- Precheck passed for 10 active slots.
- Slots `01..10` dry_run reached final publish state; final `发布` was not clicked.
- Evidence screenshots are `artifacts\dry_run_01_20260517_184838.png` through `artifacts\dry_run_10_20260517_191636.png`.
- Reusable fixes: CDP large-video upload fallback, emoji cover normalization, 45-second horizontal-cover waits.

Daily Dayamei profile verified on 2026-05-20:

- Precheck passed for 10 active slots.
- Chrome was launched after all Chrome processes were closed.
- Manual launch issue fixed: a space in `C:\cutting video\...` can truncate `--user-data-dir` unless quoted as one argument.
- Slots `01..10` dry_run reached final publish state; final `发布` was not clicked.
- Evidence screenshots are `artifacts\dry_run_01_20260520_034008.png` through `artifacts\dry_run_10_20260520_040506.png`.
