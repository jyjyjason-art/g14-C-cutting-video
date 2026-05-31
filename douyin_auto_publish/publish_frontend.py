import csv
import cgi
import json
import os
import random
import subprocess
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Tuple

from sync_publish_mapping import FIELDNAMES, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS


BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR / "视频信息" / "发布映射.csv"
VIDEO_ROOT = BASE_DIR / "待发布视频"
VERTICAL_ROOT = BASE_DIR / "竖封面"
HORIZONTAL_ROOT = BASE_DIR / "横封面"
RUN_PATTERN = "run_publish.py .*--slots all --keep-open"
SLOT_FIELD = FIELDNAMES[0]
VIDEO_FIELD = FIELDNAMES[1]
VERTICAL_FIELD = FIELDNAMES[5]
HORIZONTAL_FIELD = FIELDNAMES[6]
POWERSHELL_EXE = (
    Path(os.environ.get("SystemRoot", r"C:\Windows"))
    / "System32"
    / "WindowsPowerShell"
    / "v1.0"
    / "powershell.exe"
)


def read_csv_rows() -> List[Dict[str, str]]:
    if not CSV_PATH.exists():
        return [{field: "" for field in FIELDNAMES} | {"槽位": f"{index:02d}"} for index in range(1, 11)]
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    by_slot = {normalize_slot(row.get("槽位") or row.get("文件夹编号") or ""): row for row in rows}
    return [compact_row(by_slot.get(f"{index:02d}", {}), f"{index:02d}") for index in range(1, 11)]


def write_csv_rows(rows: List[Dict[str, str]]) -> None:
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows([compact_row(row, normalize_slot(row.get("槽位", ""))) for row in rows])


def update_csv_field(slot: str, field: str, value: str) -> None:
    rows = read_csv_rows()
    found = False
    for row in rows:
        if row["槽位"] == slot:
            row[field] = value
            found = True
            break
    if not found:
        row = {field_name: "" for field_name in FIELDNAMES}
        row["槽位"] = slot
        row[field] = value
        rows.append(row)
    write_csv_rows(rows)


def normalize_slot(value: str) -> str:
    return str(value).strip().zfill(2)


def compact_row(row: Dict[str, str], slot: str) -> Dict[str, str]:
    return {
        "槽位": slot,
        "视频文件名": (row.get("视频文件名") or "").strip(),
        "视频描述": (row.get("视频描述") or "").strip(),
        "商品链接": (row.get("商品链接") or "").strip(),
        "商品短标题": (row.get("商品短标题") or "").strip(),
        "竖封面文件名": (row.get("竖封面文件名") or row.get("封面文件名") or "").strip(),
        "横封面文件名": (row.get("横封面文件名") or "").strip(),
        "定时发布时间": (row.get("定时发布时间") or "").strip(),
        "发布状态": (row.get("发布状态") or "").strip(),
        "抖音作品链接": (row.get("抖音作品链接") or "").strip(),
        "备注": (row.get("备注") or "").strip(),
    }


def list_slot_videos(slot: str) -> List[str]:
    slot_dir = VIDEO_ROOT / slot
    if not slot_dir.exists():
        return []
    return sorted(path.name for path in slot_dir.iterdir() if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS)


def list_images(root: Path) -> List[str]:
    if not root.exists():
        return []
    return sorted(path.name for path in root.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS)


def horizontal_name_for(vertical_name: str, horizontal_files: set[str]) -> str:
    if not vertical_name:
        return ""
    stem = Path(vertical_name).stem
    for suffix in (".png", ".jpg", ".jpeg", ".webp"):
        candidate = f"{stem}_横封面{suffix}"
        if candidate in horizontal_files:
            return candidate
    return ""


def needs_cover_reassignment(rows: List[Dict[str, str]], horizontal_files: set[str]) -> bool:
    used = []
    for row in rows:
        vertical = row.get(VERTICAL_FIELD, "")
        horizontal = row.get(HORIZONTAL_FIELD, "")
        if not file_exists(VERTICAL_ROOT, vertical, IMAGE_EXTENSIONS):
            return True
        expected_horizontal = horizontal_name_for(vertical, horizontal_files)
        if not expected_horizontal or horizontal != expected_horizontal:
            return True
        if not file_exists(HORIZONTAL_ROOT, horizontal, IMAGE_EXTENSIONS):
            return True
        used.append(vertical)
    return len(used) != len(set(used))


def file_exists(root: Path, filename: str, extensions: set[str]) -> bool:
    if not filename:
        return False
    path = root / filename
    return path.is_file() and path.suffix.lower() in extensions


def safe_filename(value: str) -> str:
    return Path(value).name.strip()


def clear_slot_videos(slot: str) -> None:
    slot_dir = VIDEO_ROOT / slot
    if not slot_dir.exists():
        return
    for path in slot_dir.iterdir():
        if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS:
            path.unlink()


def save_upload(slot: str, upload_type: str, field_storage: cgi.FieldStorage) -> Dict[str, str]:
    if not field_storage.filename:
        raise ValueError("未选择文件")
    filename = safe_filename(field_storage.filename)
    if not filename:
        raise ValueError("文件名为空")

    if upload_type == "video":
        if Path(filename).suffix.lower() not in VIDEO_EXTENSIONS:
            raise ValueError("视频文件格式不支持")
        target_dir = VIDEO_ROOT / slot
        target_dir.mkdir(parents=True, exist_ok=True)
        clear_slot_videos(slot)
        csv_field = "视频文件名"
    elif upload_type == "vertical":
        if Path(filename).suffix.lower() not in IMAGE_EXTENSIONS:
            raise ValueError("竖封面文件格式不支持")
        target_dir = VERTICAL_ROOT
        target_dir.mkdir(parents=True, exist_ok=True)
        csv_field = "竖封面文件名"
    elif upload_type == "horizontal":
        if Path(filename).suffix.lower() not in IMAGE_EXTENSIONS:
            raise ValueError("横封面文件格式不支持")
        target_dir = HORIZONTAL_ROOT
        target_dir.mkdir(parents=True, exist_ok=True)
        csv_field = "横封面文件名"
    else:
        raise ValueError("未知上传类型")

    target_path = target_dir / filename
    with target_path.open("wb") as file:
        while True:
            chunk = field_storage.file.read(1024 * 1024)
            if not chunk:
                break
            file.write(chunk)
    update_csv_field(slot, csv_field, filename)
    return {"field": csv_field, "filename": filename, "path": str(target_path)}


def run_command(args: List[str], timeout: int = 60) -> Tuple[int, str]:
    completed = subprocess.run(
        args,
        cwd=str(BASE_DIR),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return completed.returncode, (completed.stdout + completed.stderr).strip()


def running_publish_processes() -> str:
    if os.name == "nt":
        completed = subprocess.run(
            [
                str(POWERSHELL_EXE),
                "-NoProfile",
                "-Command",
                (
                    "Get-CimInstance Win32_Process | "
                    "Where-Object { $_.CommandLine -match 'run_publish\\.py' -and "
                    "$_.CommandLine -match '--slots all' -and "
                    "$_.CommandLine -match '--keep-open' } | "
                    "Select-Object -ExpandProperty CommandLine"
                ),
            ],
            capture_output=True,
            text=True,
        )
        return completed.stdout.strip()

    completed = subprocess.run(
        ["pgrep", "-fl", RUN_PATTERN],
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def build_state() -> Dict[str, object]:
    rows = read_csv_rows()
    changed = False
    sync_warning = ""
    vertical_files = list_images(VERTICAL_ROOT)
    horizontal_files = set(list_images(HORIZONTAL_ROOT))
    for row in rows:
        slot = row[SLOT_FIELD]
        videos = list_slot_videos(slot)
        if len(videos) == 1 and row.get(VIDEO_FIELD) != videos[0]:
            row[VIDEO_FIELD] = videos[0]
            changed = True
    active_rows = [row for row in rows if len(list_slot_videos(row[SLOT_FIELD])) == 1]
    if active_rows and needs_cover_reassignment(active_rows, horizontal_files):
        cover_pool = [name for name in vertical_files if horizontal_name_for(name, horizontal_files)]
        if len(cover_pool) >= len(active_rows):
            random.SystemRandom().shuffle(cover_pool)
            for row, vertical_name in zip(active_rows, cover_pool):
                row[VERTICAL_FIELD] = vertical_name
                row[HORIZONTAL_FIELD] = horizontal_name_for(vertical_name, horizontal_files)
            changed = True
        else:
            sync_warning = (
                f"Not enough cover pairs: active slots={len(active_rows)}, "
                f"available cover pairs={len(cover_pool)}"
            )
    if changed:
        try:
            write_csv_rows(rows)
        except PermissionError as exc:
            sync_warning = f"CSV is locked, showing refreshed slot/video/cover names without saving yet: {exc}"

    slots = []
    for row in rows:
        slot = row[SLOT_FIELD]
        videos = list_slot_videos(slot)
        if len(videos) == 1:
            row[VIDEO_FIELD] = videos[0]
        issues = []
        if len(videos) == 0:
            issues.append("缺少视频")
        elif len(videos) > 1:
            issues.append("槽位有多个视频")
        if row[VIDEO_FIELD] and videos and row[VIDEO_FIELD] not in videos:
            issues.append("CSV 视频名与槽位文件不一致")
        if not row["视频描述"]:
            issues.append("缺少视频描述")
        if not row["商品链接"]:
            issues.append("缺少商品链接")
        if not row["商品短标题"]:
            issues.append("缺少商品短标题")
        if not file_exists(VERTICAL_ROOT, row["竖封面文件名"], IMAGE_EXTENSIONS):
            issues.append("竖封面不存在")
        if not file_exists(HORIZONTAL_ROOT, row["横封面文件名"], IMAGE_EXTENSIONS):
            issues.append("横封面不存在")

        slots.append(
            {
                "row": row,
                "videos": videos,
                "verticalOk": file_exists(VERTICAL_ROOT, row["竖封面文件名"], IMAGE_EXTENSIONS),
                "horizontalOk": file_exists(HORIZONTAL_ROOT, row["横封面文件名"], IMAGE_EXTENSIONS),
                "issues": issues,
            }
        )
    return {
        "slots": slots,
        "csvPath": str(CSV_PATH),
        "workspace": str(BASE_DIR),
        "publishProcess": running_publish_processes(),
        "updatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "syncWarning": sync_warning,
    }


def json_response(handler: BaseHTTPRequestHandler, payload: object, status: int = 200) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/":
            self._send_html()
            return
        if parsed.path == "/api/state":
            json_response(self, build_state())
            return
        json_response(self, {"error": "not found"}, 404)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/upload":
            query = urllib.parse.parse_qs(parsed.query)
            slot = normalize_slot((query.get("slot") or [""])[0])
            upload_type = (query.get("type") or [""])[0]
            try:
                form = cgi.FieldStorage(
                    fp=self.rfile,
                    headers=self.headers,
                    environ={
                        "REQUEST_METHOD": "POST",
                        "CONTENT_TYPE": self.headers.get("Content-Type", ""),
                        "CONTENT_LENGTH": self.headers.get("Content-Length", "0"),
                    },
                )
                file_item = form["file"] if "file" in form else None
                if file_item is None:
                    raise ValueError("缺少上传文件")
                result = save_upload(slot, upload_type, file_item)
                json_response(self, {"ok": True, "result": result, "state": build_state()})
            except Exception as exc:
                json_response(self, {"ok": False, "error": str(exc), "state": build_state()}, 400)
            return

        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            json_response(self, {"error": "invalid json"}, 400)
            return

        if parsed.path == "/api/save":
            rows = data.get("rows")
            if not isinstance(rows, list):
                json_response(self, {"error": "rows must be a list"}, 400)
                return
            write_csv_rows(rows)
            json_response(self, {"ok": True, "state": build_state()})
            return

        if parsed.path == "/api/sync":
            code, output = run_command([sys.executable, "sync_publish_mapping.py"])
            json_response(self, {"ok": code == 0, "code": code, "output": output, "state": build_state()})
            return

        if parsed.path == "/api/precheck":
            apply_fixes = bool(data.get("applyTimeFixes"))
            args = [sys.executable, "precheck_batch.py"]
            if apply_fixes:
                args.append("--apply-time-fixes")
            code, output = run_command(args)
            json_response(self, {"ok": code == 0, "code": code, "output": output, "state": build_state()})
            return

        if parsed.path == "/api/run":
            existing = running_publish_processes()
            if existing:
                json_response(self, {"ok": False, "output": f"自动发布流程已经在运行:\\n{existing}", "state": build_state()})
                return
            log_path = BASE_DIR / "artifacts" / f"frontend_run_{time.strftime('%Y%m%d_%H%M%S')}.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open("w", encoding="utf-8") as log_file:
                if os.name == "nt":
                    subprocess.Popen(
                        [str(POWERSHELL_EXE), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "run_win.ps1"],
                        cwd=str(BASE_DIR),
                        stdout=log_file,
                        stderr=subprocess.STDOUT,
                    )
                else:
                    subprocess.Popen(["/bin/zsh", "run.command"], cwd=str(BASE_DIR), stdout=log_file, stderr=subprocess.STDOUT)
            json_response(self, {"ok": True, "output": f"已启动自动发布流程，日志: {log_path}", "state": build_state()})
            return

        json_response(self, {"error": "not found"}, 404)

    def _send_html(self) -> None:
        body = HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>抖音发布工作台</title>
  <style>
    :root {
      --bg: #f5f7f8;
      --panel: #ffffff;
      --ink: #182026;
      --muted: #66717a;
      --line: #d9e0e5;
      --brand: #185c7a;
      --ok: #25734d;
      --warn: #9b5b00;
      --bad: #a93535;
      --soft: #eef3f5;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font: 14px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    header {
      position: sticky;
      top: 0;
      z-index: 10;
      background: rgba(245, 247, 248, .96);
      border-bottom: 1px solid var(--line);
      padding: 14px 18px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
    }
    h1 { font-size: 18px; margin: 0; letter-spacing: 0; }
    .sub { color: var(--muted); font-size: 12px; margin-top: 2px; }
    .actions { display: flex; gap: 8px; flex-wrap: wrap; justify-content: flex-end; }
    button {
      border: 1px solid var(--line);
      background: var(--panel);
      color: var(--ink);
      border-radius: 6px;
      padding: 8px 10px;
      cursor: pointer;
      font: inherit;
    }
    button.primary { background: var(--brand); border-color: var(--brand); color: white; }
    button.danger { border-color: #cfa3a3; color: var(--bad); }
    button:disabled { opacity: .55; cursor: not-allowed; }
    .step-button {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .step-no {
      display: inline-grid;
      place-items: center;
      width: 20px;
      height: 20px;
      border-radius: 50%;
      background: #edf3f6;
      color: #2d4d5d;
      font-size: 12px;
      font-weight: 800;
    }
    .primary .step-no {
      background: rgba(255,255,255,.22);
      color: white;
    }
    main { padding: 16px 18px 30px; }
    .guide {
      margin-bottom: 14px;
      background: #f3f8fb;
      border: 1px solid #c9dce7;
      border-radius: 8px;
      padding: 12px;
    }
    .guide-title {
      font-weight: 800;
      margin-bottom: 9px;
    }
    .guide-steps {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 8px;
    }
    .guide-step {
      display: grid;
      grid-template-columns: auto 1fr;
      gap: 8px;
      align-items: start;
      background: white;
      border: 1px solid #d8e4eb;
      border-radius: 7px;
      padding: 9px;
      min-height: 70px;
    }
    .guide-step-num {
      display: grid;
      place-items: center;
      width: 24px;
      height: 24px;
      border-radius: 50%;
      background: var(--brand);
      color: white;
      font-weight: 800;
      font-size: 12px;
    }
    .guide-step strong {
      display: block;
      margin-bottom: 2px;
    }
    .guide-step span {
      color: var(--muted);
      font-size: 12px;
    }
    .statusbar {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 14px;
    }
    .metric {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px 12px;
      min-height: 64px;
    }
    .metric strong { display: block; font-size: 20px; margin-top: 2px; }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(390px, 1fr));
      gap: 12px;
    }
    .slot {
      background: var(--slot-bg, var(--panel));
      border: 1px solid var(--slot-line, var(--line));
      border-radius: 8px;
      overflow: hidden;
    }
    .slot[data-tone="1"] { --slot-bg: #eaf4fb; --slot-head: #d5eaf6; --slot-field: #f4f9fc; --slot-input: #fbfdff; --slot-line: #abc9dc; }
    .slot[data-tone="2"] { --slot-bg: #f8efd9; --slot-head: #eddcaf; --slot-field: #fcf7ea; --slot-input: #fffdf8; --slot-line: #d7bd83; }
    .slot[data-tone="3"] { --slot-bg: #e7f4e9; --slot-head: #cfe8d3; --slot-field: #f3faf4; --slot-input: #fbfffb; --slot-line: #a8cdae; }
    .slot[data-tone="4"] { --slot-bg: #f7e8e8; --slot-head: #eccfcf; --slot-field: #fcf4f4; --slot-input: #fffafa; --slot-line: #d8abab; }
    .slot[data-tone="5"] { --slot-bg: #efe9f7; --slot-head: #ded0ee; --slot-field: #f8f4fc; --slot-input: #fdfbff; --slot-line: #c5addd; }
    .slot[data-tone="6"] { --slot-bg: #ddf1ef; --slot-head: #c3e3df; --slot-field: #f0faf8; --slot-input: #f8fefd; --slot-line: #9dc8c3; }
    .slot[data-tone="7"] { --slot-bg: #f6e9dc; --slot-head: #ead2bb; --slot-field: #fcf5ee; --slot-input: #fffaf6; --slot-line: #d1b08f; }
    .slot[data-tone="8"] { --slot-bg: #e5edf8; --slot-head: #cfddf1; --slot-field: #f3f7fd; --slot-input: #fafcff; --slot-line: #aebfd8; }
    .slot[data-tone="9"] { --slot-bg: #f3e8ed; --slot-head: #e5d0da; --slot-field: #fbf4f7; --slot-input: #fffdfd; --slot-line: #cbaebb; }
    .slot[data-tone="10"] { --slot-bg: #edf2dc; --slot-head: #dce6bf; --slot-field: #f7faef; --slot-input: #fbfcf7; --slot-line: #bdca9b; }
    .slot-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 10px 12px;
      background: var(--slot-head, var(--soft));
      border-bottom: 1px solid var(--slot-line, var(--line));
    }
    .slot-title { font-weight: 700; }
    .slot-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; justify-content: flex-end; }
    .slot-actions button { padding: 6px 10px; border-radius: 7px; font-size: 13px; background: #fbfcfd; }
    .pill {
      border-radius: 999px;
      padding: 3px 8px;
      font-size: 12px;
      background: #e9edf0;
      color: var(--muted);
      white-space: nowrap;
    }
    .pill.ok { background: #e6f2eb; color: var(--ok); }
    .pill.warn { background: #fff3db; color: var(--warn); }
    .pill.bad { background: #fdeaea; color: var(--bad); }
    .slot-body { padding: 12px; display: grid; gap: 10px; }
    .field {
      display: grid;
      gap: 6px;
      padding: 8px;
      border: 1px solid color-mix(in srgb, var(--slot-line) 48%, transparent);
      border-radius: 7px;
      background: var(--slot-field, rgba(255,255,255,.68));
    }
    .field-name {
      color: #43505a;
      font-size: 12px;
      font-weight: 700;
      line-height: 1.2;
    }
    .field-note {
      color: #7a858d;
      font-size: 11px;
      font-weight: 500;
    }
    input, textarea {
      width: 100%;
      border: 1px solid #cfd9df;
      border-radius: 6px;
      padding: 9px 10px;
      background: var(--slot-input, white);
      color: var(--ink);
      font: inherit;
      font-size: 14px;
      font-weight: 600;
    }
    textarea { min-height: 86px; resize: vertical; }
    .two { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .readonly { background: color-mix(in srgb, var(--slot-input, #f7f9fa) 70%, #eef3f5); color: #2b353c; font-weight: 500; }
    .file-row { display: grid; grid-template-columns: 1fr auto; gap: 7px; }
    .file-row button { min-width: 54px; background: #fbfcfd; }
    .datetime-row {
      display: grid;
      grid-template-columns: minmax(150px, 1fr) 84px 84px;
      gap: 7px;
      align-items: center;
    }
    .datetime-row select {
      width: 100%;
      border: 1px solid #cfd9df;
      border-radius: 7px;
      padding: 9px 10px;
      font: inherit;
      background: var(--slot-input, #fff);
      color: #122333;
      font-weight: 700;
    }
    .issues { display: flex; flex-wrap: wrap; gap: 5px; min-height: 23px; }
    pre {
      white-space: pre-wrap;
      background: #111820;
      color: #d7e4ee;
      padding: 12px;
      border-radius: 8px;
      max-height: 260px;
      overflow: auto;
      margin: 14px 0 0;
    }
    .toast {
      position: fixed;
      right: 18px;
      top: 18px;
      z-index: 20;
      display: none;
      max-width: min(420px, calc(100vw - 36px));
      padding: 12px 16px;
      border-radius: 8px;
      box-shadow: 0 12px 34px rgba(20, 33, 45, .18);
      background: #10202d;
      color: #fff;
      font-size: 15px;
      font-weight: 700;
    }
    .toast.show { display: block; }
    .toast.ok { background: #17633f; }
    .toast.bad { background: #9f2f2f; }
    @media (max-width: 780px) {
      header { align-items: flex-start; flex-direction: column; }
      .actions { justify-content: flex-start; }
      .guide-steps { grid-template-columns: 1fr; }
      .statusbar { grid-template-columns: 1fr 1fr; }
      .grid { grid-template-columns: 1fr; }
      .two { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>抖音发布工作台</h1>
      <div class="sub" id="meta">加载中</div>
    </div>
    <div class="actions">
      <button id="reload">刷新</button>
      <button id="save" class="primary step-button"><span class="step-no">1</span>保存资料</button>
      <button id="sync" class="step-button"><span class="step-no">2</span>同步文件名</button>
      <button id="precheck" class="step-button"><span class="step-no">3</span>预检并修正时间</button>
      <button id="run" class="danger step-button"><span class="step-no">5</span>启动自动发布</button>
    </div>
  </header>
  <main>
    <section class="guide">
      <div class="guide-title">发布前操作步骤</div>
      <div class="guide-steps">
        <div class="guide-step"><div class="guide-step-num">1</div><div><strong>保存资料</strong><span>填写或修改文案、商品链接、短标题、发布时间后先保存。</span></div></div>
        <div class="guide-step"><div class="guide-step-num">2</div><div><strong>同步文件名</strong><span>从待发布视频、竖封面、横封面目录同步文件名。</span></div></div>
        <div class="guide-step"><div class="guide-step-num">3</div><div><strong>预检并修正时间</strong><span>检查 10 个槽位，自动修正过期发布时间。</span></div></div>
        <div class="guide-step"><div class="guide-step-num">4</div><div><strong>确认状态</strong><span>确认活跃槽位为 10，问题槽位为 0。</span></div></div>
        <div class="guide-step"><div class="guide-step-num">5</div><div><strong>启动自动发布</strong><span>执行 01-10，停在最终发布前并保留页面。</span></div></div>
      </div>
    </section>
    <section class="statusbar">
      <div class="metric">活跃槽位<strong id="activeCount">-</strong></div>
      <div class="metric">问题槽位<strong id="issueCount">-</strong></div>
      <div class="metric">运行状态<strong id="runState">-</strong></div>
      <div class="metric">CSV<strong id="csvName">-</strong></div>
    </section>
    <section class="grid" id="slots"></section>
    <pre id="output"></pre>
  </main>
  <div id="toast" class="toast"></div>
  <script>
    let state = null;
    const fields = ["视频描述", "商品链接", "商品短标题", "定时发布时间"];
    const readonly = ["视频文件名", "竖封面文件名", "横封面文件名", "发布状态", "抖音作品链接", "备注"];

    async function api(path, body) {
      const options = body === undefined ? {} : {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(body)
      };
      const res = await fetch(path, options);
      return await res.json();
    }

    function rowsFromDom() {
      return state.slots.map(slot => {
        const row = {...slot.row};
        for (const name of fields) {
          if (name === "定时发布时间") {
            row[name] = composeDateTime(row.槽位);
          } else {
            const input = document.querySelector(`[data-slot="${row.槽位}"][data-field="${name}"]`);
            row[name] = input.value.trim();
          }
        }
        return row;
      });
    }

    function statusClass(issues) {
      if (!issues.length) return "ok";
      return issues.some(x => x.includes("缺少") || x.includes("不存在") || x.includes("多个")) ? "bad" : "warn";
    }

    function render(nextState) {
      state = nextState;
      const active = state.slots.filter(s => s.videos.length === 1).length;
      const issues = state.slots.filter(s => s.issues.length).length;
      document.getElementById("activeCount").textContent = active;
      document.getElementById("issueCount").textContent = issues;
      document.getElementById("runState").textContent = state.publishProcess ? "运行中" : "未运行";
      document.getElementById("csvName").textContent = "发布映射.csv";
      document.getElementById("meta").textContent = `${state.workspace} · ${state.updatedAt}`;
      document.getElementById("run").disabled = Boolean(state.publishProcess);

      const root = document.getElementById("slots");
      root.innerHTML = "";
      for (const item of state.slots) {
        const row = item.row;
        const card = document.createElement("article");
        card.className = "slot";
        card.dataset.tone = String(((Number(row.槽位) - 1) % 10) + 1);
        const cls = statusClass(item.issues);
        const label = item.issues.length ? `${item.issues.length} 个问题` : "可执行";
        card.innerHTML = `
          <div class="slot-head">
            <div class="slot-title">槽位 ${row.槽位}</div>
            <div class="slot-actions">
              <button type="button" data-save-slot="${row.槽位}">保存本槽位</button>
              <span class="pill ${cls}">${label}</span>
            </div>
          </div>
          <div class="slot-body">
            <div class="issues">${item.issues.map(x => `<span class="pill bad">${escapeHtml(x)}</span>`).join("")}</div>
            ${fileFieldHtml(row, "视频文件名", "video")}
            ${fileFieldHtml(row, "竖封面文件名", "vertical")}
            ${fileFieldHtml(row, "横封面文件名", "horizontal")}
            ${fieldHtml(row, "视频描述", false, true)}
            ${fieldHtml(row, "商品链接", false)}
            <div class="two">
              ${fieldHtml(row, "商品短标题", false)}
              ${dateTimeFieldHtml(row)}
            </div>
            <div class="two">
              ${fieldHtml(row, "发布状态", true)}
              ${fieldHtml(row, "抖音作品链接", true)}
            </div>
            ${fieldHtml(row, "备注", true, true)}
          </div>
        `;
        root.appendChild(card);
      }
    }

    function fieldHtml(row, name, isReadonly, multi=false) {
      const attrs = `data-slot="${row.槽位}" data-field="${name}" ${isReadonly ? "readonly" : ""} class="${isReadonly ? "readonly" : ""}"`;
      const value = escapeHtml(row[name] || "");
      return `<label class="field"><span class="field-name">${name}</span>${multi ? `<textarea ${attrs}>${value}</textarea>` : `<input ${attrs} value="${value}">`}</label>`;
    }

    function dateTimeFieldHtml(row) {
      const parts = dateTimeParts(row["定时发布时间"] || "");
      return `
        <label class="field">
          <span class="field-name">定时发布时间</span>
          <div class="datetime-row" data-slot="${row.槽位}" data-field="定时发布时间">
            <input type="date" data-slot="${row.槽位}" data-time-part="date" value="${parts.date}">
            <select data-slot="${row.槽位}" data-time-part="hour">${optionRange(0, 23, parts.hour)}</select>
            <select data-slot="${row.槽位}" data-time-part="minute">${optionRange(0, 59, parts.minute)}</select>
          </div>
        </label>
      `;
    }

    function optionRange(start, end, selected) {
      const current = pad2(selected);
      let html = "";
      for (let value = start; value <= end; value += 1) {
        const text = pad2(value);
        html += `<option value="${text}" ${text === current ? "selected" : ""}>${text}</option>`;
      }
      return html;
    }

    function composeDateTime(slotId) {
      const date = document.querySelector(`[data-slot="${slotId}"][data-time-part="date"]`).value;
      const hour = document.querySelector(`[data-slot="${slotId}"][data-time-part="hour"]`).value;
      const minute = document.querySelector(`[data-slot="${slotId}"][data-time-part="minute"]`).value;
      const [year, month, day] = date.split("-").map(Number);
      return `${year}/${month}/${day} ${Number(hour)}:${minute}:00`;
    }

    function dateTimeParts(value) {
      const normalized = normalizeDateTimeText(value);
      const match = normalized.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?$/);
      if (match) {
        const [, year, month, day, hour, minute] = match;
        return {
          date: `${year}-${pad2(month)}-${pad2(day)}`,
          hour: pad2(hour),
          minute: pad2(minute)
        };
      }
      const now = new Date();
      return {
        date: `${now.getFullYear()}-${pad2(now.getMonth() + 1)}-${pad2(now.getDate())}`,
        hour: pad2(now.getHours()),
        minute: pad2(now.getMinutes())
      };
    }

    function normalizeDateTimeText(value) {
      const text = String(value || "").trim();
      const cnMatch = text.match(/^(\d{4})年(\d{1,2})月(\d{1,2})日\s+(\d{1,2}):(\d{2})(?::(\d{2}))?$/);
      if (cnMatch) {
        const [, year, month, day, hour, minute, second = "00"] = cnMatch;
        return `${year}/${Number(month)}/${Number(day)} ${Number(hour)}:${minute}:${second}`;
      }
      const match = text.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?$/);
      if (match) {
        const [, year, month, day, hour, minute, second = "00"] = match;
        return `${year}/${Number(month)}/${Number(day)} ${Number(hour)}:${minute}:${second}`;
      }
      return text;
    }

    function pad2(value) {
      return String(value).padStart(2, "0");
    }

    function fileFieldHtml(row, name, type) {
      const value = escapeHtml(row[name] || "");
      return `
        <label class="field">
          <span class="field-name">${name}</span>
          <div class="file-row">
            <input readonly class="readonly" data-slot="${row.槽位}" data-field="${name}" value="${value}">
            <button type="button" data-upload-slot="${row.槽位}" data-upload-type="${type}">选择</button>
          </div>
        </label>
      `;
    }

    function escapeHtml(value) {
      return String(value).replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#039;"}[ch]));
    }

    async function refresh() {
      render(await api("/api/state"));
    }

    function showToast(message, ok=true) {
      const toast = document.getElementById("toast");
      toast.textContent = message;
      toast.className = `toast show ${ok ? "ok" : "bad"}`;
      clearTimeout(showToast.timer);
      showToast.timer = setTimeout(() => {
        toast.className = "toast";
      }, 2600);
    }

    async function save() {
      const res = await api("/api/save", {rows: rowsFromDom()});
      render(res.state);
      document.getElementById("output").textContent = res.ok ? "已保存" : JSON.stringify(res, null, 2);
      showToast(res.ok ? "已保存到 CSV" : "保存失败", Boolean(res.ok));
    }

    async function saveSlot(slotId, button) {
      const originalText = button ? button.textContent : "";
      if (button) {
        button.disabled = true;
        button.textContent = "保存中";
      }
      try {
        const res = await api("/api/save", {rows: rowsFromDom()});
        render(res.state);
        const ok = Boolean(res.ok);
        document.getElementById("output").textContent = ok ? `槽位 ${slotId} 已保存到 CSV` : JSON.stringify(res, null, 2);
        showToast(ok ? `槽位 ${slotId} 已保存到 CSV` : `槽位 ${slotId} 保存失败`, ok);
        const nextButton = document.querySelector(`[data-save-slot="${slotId}"]`);
        if (nextButton) {
          nextButton.textContent = ok ? "已保存" : "保存失败";
          nextButton.disabled = false;
          setTimeout(() => {
            const latestButton = document.querySelector(`[data-save-slot="${slotId}"]`);
            if (latestButton) latestButton.textContent = originalText || "保存本槽位";
          }, 1800);
        }
      } catch (error) {
        if (button) {
          button.disabled = false;
          button.textContent = originalText || "保存本槽位";
        }
        showToast(`槽位 ${slotId} 保存失败`, false);
        document.getElementById("output").textContent = String(error);
      }
    }

    async function uploadFile(slot, type, file) {
      const form = new FormData();
      form.append("file", file);
      const res = await fetch(`/api/upload?slot=${encodeURIComponent(slot)}&type=${encodeURIComponent(type)}`, {
        method: "POST",
        body: form
      });
      const payload = await res.json();
      if (payload.state) render(payload.state);
      document.getElementById("output").textContent = payload.ok ? `已选择文件: ${payload.result.filename}` : (payload.error || JSON.stringify(payload, null, 2));
    }

    async function runAction(path, body={}) {
      await save();
      const res = await api(path, body);
      if (res.state) render(res.state);
      document.getElementById("output").textContent = res.output || JSON.stringify(res, null, 2);
    }

    document.getElementById("reload").onclick = refresh;
    document.getElementById("save").onclick = save;
    document.getElementById("sync").onclick = () => runAction("/api/sync");
    document.getElementById("precheck").onclick = () => runAction("/api/precheck", {applyTimeFixes: true});
    document.getElementById("run").onclick = () => {
      if (confirm("将启动 01..10 自动发布前流程，最终发布按钮不会点击。继续？")) runAction("/api/run");
    };
    document.addEventListener("click", event => {
      const button = event.target.closest("[data-upload-slot]");
      if (!button) return;
      const input = document.createElement("input");
      input.type = "file";
      const type = button.dataset.uploadType;
      input.accept = type === "video" ? ".mp4,.mov,.m4v,.avi,.mkv,.webm" : ".jpg,.jpeg,.png,.webp";
      input.onchange = () => {
        if (input.files && input.files[0]) uploadFile(button.dataset.uploadSlot, type, input.files[0]);
      };
      input.click();
    });
    document.addEventListener("click", event => {
      const button = event.target.closest("[data-save-slot]");
      if (!button) return;
      saveSlot(button.dataset.saveSlot, button);
    });
    refresh();
  </script>
</body>
</html>"""


def main() -> int:
    port = int(os.environ.get("DOUYIN_FRONTEND_PORT", "8765"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"发布前端已启动: http://127.0.0.1:{port}")
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
