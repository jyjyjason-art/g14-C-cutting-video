# Cutting Video Workspace Audit

Date: 2026-05-11

## Safety Correction

This report is an inventory and risk audit only. It is not an approved migration plan.

Important correction: every directory and file in this workspace may be part of the user's current working system. Do not move, rename, merge, archive, or delete business folders based only on this report.

The only safe default is to preserve existing paths. Any future cleanup must first map the real workflow dependencies for each folder/script and then get explicit confirmation for each concrete action.

The earlier "target structure" section should be treated as a conceptual filing model, not an instruction to reorganize this workspace. Executing it directly could break existing scripts and workflows.

Path:

```text
C:\cutting video
```

## Executive Summary

This workspace is currently a mixed storage root, not a clean code repository. It contains:

- video source/input material,
- generated video outputs,
- multiple Python/Node projects,
- temporary scripts,
- downloaded dependencies,
- generated reports,
- old Git metadata that was inflated by failed `git add -A` attempts.

The most urgent issue is not ordinary source cleanup. The largest abnormal item is the disabled Git directory:

```text
.git.disabled_codex_git_loop_20260511
```

It is about `116.47GB` and contains about `64050` files. This likely came from repeated `git add -A` attempts that wrote large video/material blobs into Git's object database before being killed. Because this repository has no valid HEAD commit and no tracked files, this disabled Git directory is very likely disposable after confirmation.

## Current Size Snapshot

Measured with PowerShell file statistics.

| Scope | Files | Size |
| --- | ---: | ---: |
| Whole workspace | 95110 | 234.189GB |
| Excluding disabled `.git` | 31060 | 117.719GB |
| Disabled `.git` only | 64050 | 116.47GB |

The workspace is roughly half real working data and half accidental Git object storage.

## Largest Directories

| Directory | Files | Size | Role |
| --- | ---: | ---: | --- |
| `.git.disabled_codex_git_loop_20260511` | 64050 | 116.47GB | Abnormal disabled Git object store |
| `out` | 7949 | 85.049GB | Generated/processed video outputs |
| `AutoCut-Ecomm` | 1415 | 12.382GB | Project or project + media bundle |
| `in_batch_processing` | 4030 | 9.176GB | Batch input/processed media |
| `buyin-video-collector` | 10141 | 2.173GB | Collector project, includes many files |
| `social-auto-upload` | 1061 | 1.807GB | Upload automation project |
| `AutoCutRawVideo` | 567 | 1.733GB | Raw video material/project |
| `文案内容工厂` | 1162 | 1.34GB | Copywriting/content factory workspace |
| `audio` | 137 | 1.275GB | Audio material/output |
| `auto_cutting_video` | 217 | 0.864GB | Cutting project/material |
| `video_dedup` | 4019 | 0.27GB | Video dedup project, likely has venv |
| `node_modules` | 7237 | 0.252GB | Root dependency cache |
| `cutting_audio` | 43 | 0.236GB | Audio cutting material/project |

## File Type Distribution

| Extension | Files | Size |
| --- | ---: | ---: |
| `[none]` | 73003 | 118.403GB |
| `.mp4` | 8068 | 107.91GB |
| `.mov` | 361 | 3.048GB |
| `.WAV` | 1219 | 2.121GB |
| `.zip` | 8 | 1.775GB |
| `.txt` | 1354 | 0.122GB |
| `.json` | 3755 | 0.024GB |
| `.py` | 1961 | 0.022GB |

The `[none]` category is huge because Git object files do not use extensions. This further supports the conclusion that disabled `.git` is the largest abnormal item.

## Notable Large Root Files

| File | Size | Note |
| --- | ---: | --- |
| `文案内容工厂.zip` | 1.384GB | Archive duplicate of `文案内容工厂` or transfer package |
| `users_dir.txt` | 125.6MB | Large directory listing/cache |
| `seedance_2_0.zip` | 34KB | Small archive |

Most very large media files are under `out`, `in_batch_processing`, and project/media folders.

## Project Markers Found

Likely project/code roots:

- `AutoCut-Ecomm`
  - `README.md`
  - `setup.py`
- `buyin-video-collector`
  - `requirements.txt`
- `douyin-mvp`
  - `AGENTS.md`
  - `README.md`
- `macmini_api_bundle`
  - `README.md`
  - `requirements.txt`
- `social-auto-upload/social-auto-upload-main`
  - `README.md`
  - `requirements.txt`
  - `sau_frontend/package.json`
- `video_dedup`
  - `requirements.txt`
  - likely includes a Python virtual environment
- `video-recombine`
  - `README.md`
- `文案内容工厂`
  - multiple sub-workflows and README files

Root-level project files:

- `AGENTS.md`
- `README.md`
- `requirements.txt`
- `config.yml`
- many standalone Python scripts

## Current Git Situation

Before cleanup, `C:\cutting video` had a root `.git`, but:

```text
git ls-files = 0
git rev-parse --verify HEAD = failed
no original .gitignore
```

That means it was effectively an empty Git repository wrapped around a huge mixed workspace. This is the worst shape for tools that call:

```text
git add -A
git ls-files --others --exclude-standard
git status --porcelain
```

The root `.git` was renamed to:

```text
.git.disabled_codex_git_loop_20260511
```

This stopped the repeated Codex/Git for Windows process loop.

A new `.gitignore` was added at root to reduce future Git scanning if Git is re-enabled. It ignores:

- `.codex`
- `.playwright-mcp`
- `.vscode`
- `.env`
- `node_modules`
- large media directories
- output directories
- archives
- media extensions
- `tmp_*`
- logs/caches

## Main Problems

### 1. Root is doing too many jobs

`C:\cutting video` is simultaneously:

- a media storage root,
- a script dump,
- a multi-project parent,
- an output folder,
- a temporary workspace,
- a Codex working directory,
- formerly a Git repository.

This makes automation and Git tools expensive and risky.

### 2. Disabled Git metadata is massive

`.git.disabled_codex_git_loop_20260511` is about `116.47GB`.

This is almost certainly duplicate object data produced by accidental staging of large files. Keeping it wastes space and may confuse future tools if renamed back.

### 3. Generated outputs dominate storage

`out` alone is about `85GB`. This should not be inside a code repo or scanned by Git/Codex unless a task specifically targets video recombination outputs.

### 4. Inputs, outputs, code, cache, and dependencies are mixed

Examples:

- root `node_modules`,
- root `tmp_*` scripts,
- root generated `.txt` companion files,
- project directories beside media directories,
- zip archives beside extracted folders.

### 5. Root scripts have accumulated without ownership

There are many root-level scripts from earlier experiments:

- `build_*`
- `tmp_*`
- `test_*`
- `show_*`
- `update_*`
- video/audio extraction/cutting scripts

Some are likely still useful; others are one-off diagnostics. They need classification before deletion.

## Conceptual Structure Only, Not A Move Plan

Use `C:\cutting video` as a top-level workspace, not as one Git repository. The structure below is only a conceptual model for thinking about categories. It must not be executed as a bulk move plan.

Conceptual layout:

```text
C:\cutting video
  00_admin\
    AGENTS.md
    docs\
    _agents\
    skills\
  01_projects\
    AutoCut-Ecomm\
    buyin-video-collector\
    social-auto-upload\
    douyin-mvp\
    video_dedup\
    video-recombine\
    文案内容工厂\
  02_scripts\
    active\
    legacy\
    temp_review\
  03_inputs\
    in\
    in_batch_processing\
    AutoCutRawVideo\
    audio\
  04_outputs\
    out\
    outputs\
  05_archives\
    *.zip
  06_cache_delete_candidates\
    node_modules\
    __pycache__\
    tmp_runs\
```

Each real code project should have its own Git repository only if needed. Do not re-enable Git at the root unless the workspace is dramatically cleaned and ignored.

Do not move any existing folder into this layout without first checking path dependencies and confirming the action with the user.

## Safe Next Steps, No Bulk Moves

### Phase 0: Current state

Already done:

- stopped Git process loop,
- disabled root `.git`,
- added `.gitignore`.

Do not rename `.git.disabled...` back unless necessary.

### Phase 1: Confirm abnormal Git metadata only

Candidate action after explicit confirmation:

```text
Delete .git.disabled_codex_git_loop_20260511
```

Expected recovery:

```text
~116.47GB
```

Risk:

- If you intended to keep staged-but-uncommitted Git object data, deleting loses it.
- Given there is no HEAD and no tracked files, this is likely safe, but confirm before deletion.

Recommended validation before deletion:

```powershell
Test-Path ".git.disabled_codex_git_loop_20260511"
git --git-dir=".git.disabled_codex_git_loop_20260511" rev-parse --verify HEAD
```

If HEAD still fails and you do not need staged Git data, delete it.

### Phase 2: Build a dependency map before any move

Before moving anything, build a dependency map showing which scripts, batch files, configs, and workflows reference each folder. Do not move project/code directories based on folder names alone.

High-confidence project candidates:

- `AutoCut-Ecomm`
- `buyin-video-collector`
- `social-auto-upload`
- `douyin-mvp`
- `video_dedup`
- `video-recombine`
- `文案内容工厂`
- `macmini_api_bundle`
- `seedance_2_0`

Media/output candidates:

- `out`
- `in`
- `in_batch_processing`
- `audio`
- `cutting_audio`
- `AutoCutRawVideo`
- `auto_cutting_video`

### Phase 3: Classify root scripts without moving

Create a report first, not folders:

```text
root_script_inventory.md
```

Rules:

- identify what each script does,
- identify whether it is referenced by another script,
- identify last modified time and likely owner workflow,
- do not move or delete until confirmed.

### Phase 4: Handle archives only after verification

Possible archive category:

```text
05_archives
```

Current obvious candidates:

- `文案内容工厂.zip`
- `seedance_2_0.zip`

Do not move or delete archives until confirming the extracted folders are complete, newer, and not used as transfer packages.

### Phase 5: Reintroduce Git carefully

Do not use root Git.

Instead:

1. Pick one actual code project.
2. Add a project-level `.gitignore`.
3. Run:

```powershell
git init
git status --short
```

4. Stage only explicit files:

```powershell
git add README.md requirements.txt src scripts
```

5. Avoid:

```powershell
git add -A
```

at the workspace root.

## Immediate Recommendations

1. Keep root `.git` disabled.
2. Delete `.git.disabled_codex_git_loop_20260511` only after confirming you do not need its accidental staged data.
3. Treat `out` as generated output and keep it outside Git forever.
4. Treat `in`, `in_batch_processing`, `audio`, and raw video folders as media storage.
5. Do not move documentation/workflow files either unless the user explicitly asks.
6. Do not do bulk moves. First create dependency maps and per-folder explanations.

## Suggested Next Command Set

If you want to proceed safely, the next useful action is a dry-run cleanup plan:

```powershell
# List delete candidates without deleting
Get-ChildItem -Force -Directory |
  Where-Object { $_.Name -in @('__pycache__','tmp_runs','node_modules') } |
  Select-Object FullName

# Confirm disabled git has no HEAD
git --git-dir=".git.disabled_codex_git_loop_20260511" rev-parse --verify HEAD

# List scripts that reference root paths before moving anything
rg "C:\\cutting video|out/|out\\|in_batch_processing|AutoCut" -n --glob "*.py" --glob "*.bat"
```

Only after this should files be moved or deleted.
