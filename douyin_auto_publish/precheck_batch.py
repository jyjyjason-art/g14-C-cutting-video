import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable, List, Optional, Tuple


VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
REQUIRED_FIELDS = [
    "商品短标题",
    "商品链接",
    "视频描述",
    "定时发布时间",
]
TIME_FIX_BUFFER_MINUTES = 90
CSV_PATH_CANDIDATES = ["视频信息/发布映射.csv", "视频信息/10条发布映射.csv"]
VIDEO_DIR_CANDIDATES = ["待发布视频", "待发布视频文件"]
VERTICAL_COVER_DIR_CANDIDATES = ["竖封面", "竖封面文件"]
HORIZONTAL_COVER_DIR_CANDIDATES = ["横封面", "横封面文件"]


@dataclass
class SlotCheck:
    slot: str
    video_count: int
    videos: List[Path]
    active: bool
    csv_row: Optional[dict]
    issues: List[str]
    time_fix: Optional[Tuple[str, str]] = None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="批次预检并可选修正发布时间")
    parser.add_argument("--batch-dir", default=".", help="发布工作台目录，默认当前项目目录")
    parser.add_argument("--csv-name", default=None, help="CSV 相对路径，默认 视频信息/发布映射.csv")
    parser.add_argument("--video-dir-name", default=None, help="槽位视频目录相对路径，默认 待发布视频")
    parser.add_argument("--vertical-cover-dir-name", default=None, help="竖封面目录相对路径，默认 竖封面")
    parser.add_argument("--horizontal-cover-dir-name", default=None, help="横封面目录相对路径，默认 横封面")
    parser.add_argument("--apply-time-fixes", action="store_true", help="将无效发布时间回写为当前最早可用时间并加入执行缓冲")
    return parser.parse_args()


def load_rows(csv_path: Path) -> Tuple[List[dict], List[str]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        rows = list(reader)
        fieldnames = reader.fieldnames or []
    return rows, fieldnames


def first_existing_path(base_dir: Path, explicit_value: Optional[str], candidates: List[str]) -> Path:
    if explicit_value:
        return base_dir / explicit_value
    for relative_path in candidates:
        candidate = base_dir / relative_path
        if candidate.exists():
            return candidate
    return base_dir / candidates[0]


def save_rows(csv_path: Path, rows: List[dict], fieldnames: List[str]) -> None:
    with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def iter_slot_videos(slot_dir: Path) -> List[Path]:
    if not slot_dir.exists():
        return []
    return sorted(
        path for path in slot_dir.iterdir()
        if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS
    )


def parse_publish_time(value: str) -> Optional[datetime]:
    text = value.strip()
    if not text:
        return None
    for fmt in ("%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def format_publish_time(value: datetime) -> str:
    return f"{value.year}/{value.month}/{value.day} {value.hour}:{value.minute:02d}"


def rounded_publish_time(value: datetime) -> datetime:
    rounded = value
    if rounded.second or rounded.microsecond:
        rounded = rounded.replace(second=0, microsecond=0) + timedelta(minutes=1)
    else:
        rounded = rounded.replace(second=0, microsecond=0)
    return rounded


def earliest_valid_time(now: datetime) -> datetime:
    min_time = rounded_publish_time(now + timedelta(hours=2, minutes=20))
    return min_time


def corrected_publish_time(now: datetime) -> datetime:
    min_time = rounded_publish_time(now + timedelta(hours=2, minutes=20 + TIME_FIX_BUFFER_MINUTES))
    if min_time.second or min_time.microsecond:
        min_time = min_time.replace(second=0, microsecond=0) + timedelta(minutes=1)
    else:
        min_time = min_time.replace(second=0, microsecond=0)
    return min_time


def check_file_exists(base_dir: Path, filename: str, extensions: Optional[set[str]] = None) -> bool:
    if not filename.strip():
        return False
    path = base_dir / filename.strip()
    if not path.exists():
        return False
    if extensions is None:
        return True
    return path.is_file() and path.suffix.lower() in extensions


def find_row_by_slot(rows: Iterable[dict], slot: str) -> Optional[dict]:
    for row in rows:
        if (row.get("槽位") or row.get("文件夹编号") or "").strip().zfill(2) == slot:
            return row
    return None


def check_slot(
    slot: str,
    rows: list[dict],
    video_root: Path,
    vertical_cover_root: Path,
    horizontal_cover_root: Path,
    now: datetime,
) -> SlotCheck:
    issues: List[str] = []
    slot_dir = video_root / slot
    videos = iter_slot_videos(slot_dir)
    row = find_row_by_slot(rows, slot)

    if len(videos) > 1:
        issues.append(f"槽位 {slot} 有多个视频: {[p.name for p in videos]}")
    if row is None:
        issues.append(f"CSV 缺少槽位 {slot} 的行")
        return SlotCheck(slot=slot, video_count=len(videos), videos=videos, active=False, csv_row=None, issues=issues)

    active = len(videos) == 1
    if not active:
        return SlotCheck(slot=slot, video_count=len(videos), videos=videos, active=False, csv_row=row, issues=issues)

    video_name = (row.get("视频文件名") or "").strip()
    if not video_name:
        issues.append("缺少 视频文件名")
    elif video_name != videos[0].name:
        issues.append(f"视频文件名与槽位目录不一致: CSV={video_name} 目录={videos[0].name}")

    for field in REQUIRED_FIELDS:
        if not (row.get(field) or "").strip():
            issues.append(f"缺少 {field}")

    vertical_name = (row.get("竖封面文件名") or "").strip()
    if not vertical_name:
        issues.append("缺少 竖封面文件名")
    elif not check_file_exists(vertical_cover_root, vertical_name, IMAGE_EXTENSIONS):
        issues.append(f"竖封面文件不存在: {vertical_name}")

    horizontal_name = (row.get("横封面文件名") or "").strip()
    if not horizontal_name:
        issues.append("缺少 横封面文件名")
    elif not check_file_exists(horizontal_cover_root, horizontal_name, IMAGE_EXTENSIONS):
        issues.append(f"横封面文件不存在: {horizontal_name}")

    time_fix = None
    publish_time_text = (row.get("定时发布时间") or "").strip()
    publish_time = parse_publish_time(publish_time_text)
    if publish_time_text and publish_time is None:
        issues.append(f"定时发布时间格式无法识别: {publish_time_text}")
    elif publish_time is not None:
        min_time = earliest_valid_time(now)
        if publish_time < min_time:
            corrected = format_publish_time(corrected_publish_time(now))
            issues.append(f"定时发布时间过早: {publish_time_text} -> 最早可用 {corrected}")
            time_fix = (publish_time_text, corrected)

    return SlotCheck(
        slot=slot,
        video_count=len(videos),
        videos=videos,
        active=active,
        csv_row=row,
        issues=issues,
        time_fix=time_fix,
    )


def main() -> int:
    args = parse_args()
    batch_dir = Path(args.batch_dir).resolve()
    csv_path = first_existing_path(batch_dir, args.csv_name, CSV_PATH_CANDIDATES)
    video_root = first_existing_path(batch_dir, args.video_dir_name, VIDEO_DIR_CANDIDATES)
    vertical_cover_root = first_existing_path(batch_dir, args.vertical_cover_dir_name, VERTICAL_COVER_DIR_CANDIDATES)
    horizontal_cover_root = first_existing_path(batch_dir, args.horizontal_cover_dir_name, HORIZONTAL_COVER_DIR_CANDIDATES)

    if not csv_path.exists():
        raise FileNotFoundError(f"CSV 不存在: {csv_path}")

    rows, fieldnames = load_rows(csv_path)
    now = datetime.now()
    slots = [f"{index:02d}" for index in range(1, 11)]
    checks = [
        check_slot(slot, rows, video_root, vertical_cover_root, horizontal_cover_root, now)
        for slot in slots
    ]

    applied_fixes = 0
    if args.apply_time_fixes:
        for check in checks:
            if check.csv_row is None or check.time_fix is None:
                continue
            _, corrected = check.time_fix
            check.csv_row["定时发布时间"] = corrected
            applied_fixes += 1
        if applied_fixes:
            save_rows(csv_path, rows, fieldnames)

    active_slots = [check.slot for check in checks if check.active]
    invalid_slots = [check.slot for check in checks if check.issues]

    print(f"当前时间: {format_publish_time(now)}")
    print(f"批次目录: {batch_dir}")
    print(f"活跃槽位: {active_slots if active_slots else '无'}")
    print(f"时间修正回写: {applied_fixes}")
    print("--- 逐槽位结果 ---")

    for check in checks:
        state = "ACTIVE" if check.active else ("INVALID" if check.issues else "SKIP")
        print(f"[{check.slot}] {state} 视频数={check.video_count}")
        if check.video_count:
            print(f"  视频: {[path.name for path in check.videos]}")
        if check.csv_row is not None:
            print(f"  CSV时间: {(check.csv_row.get('定时发布时间') or '').strip()}")
        for issue in check.issues:
            print(f"  - {issue}")

    print("--- 汇总 ---")
    print(f"活跃槽位数量: {len(active_slots)}")
    print(f"存在问题槽位数量: {len(set(invalid_slots))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
