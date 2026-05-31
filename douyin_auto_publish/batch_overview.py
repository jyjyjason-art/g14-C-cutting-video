import argparse
import csv
from pathlib import Path
from typing import Dict, List, Optional, Tuple


VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}
CSV_PATH_CANDIDATES = ["视频信息/发布映射.csv", "视频信息/10条发布映射.csv"]
VIDEO_DIR_CANDIDATES = ["待发布视频", "待发布视频文件"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="输出批次总览：槽位状态、时间、备注、待分配视频")
    parser.add_argument("--batch-dir", default=".", help="发布工作台目录，默认当前项目目录")
    parser.add_argument("--csv-name", default=None, help="CSV 相对路径，默认 视频信息/发布映射.csv")
    parser.add_argument("--video-dir-name", default=None, help="槽位视频目录相对路径，默认 待发布视频")
    return parser.parse_args()


def first_existing_path(base_dir: Path, explicit_value: Optional[str], candidates: List[str]) -> Path:
    if explicit_value:
        return base_dir / explicit_value
    for relative_path in candidates:
        candidate = base_dir / relative_path
        if candidate.exists():
            return candidate
    return base_dir / candidates[0]


def load_rows(csv_path: Path) -> Tuple[List[dict], List[str]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        rows = list(reader)
        fieldnames = reader.fieldnames or []
    return rows, fieldnames


def normalize_slot(slot: str) -> str:
    return str(slot).zfill(2)


def slot_video_count(slot_dir: Path) -> int:
    if not slot_dir.exists():
        return 0
    return len([
        path for path in slot_dir.iterdir()
        if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS
    ])


def orphan_videos(video_root: Path) -> List[str]:
    if not video_root.exists():
        return []
    result = []
    for path in sorted(video_root.iterdir()):
        if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS:
            result.append(path.name)
    return result


def find_row_map(rows: List[dict]) -> Dict[str, dict]:
    return {normalize_slot(row.get("槽位") or row.get("文件夹编号", "")): row for row in rows}


def main() -> int:
    args = parse_args()
    batch_dir = Path(args.batch_dir).resolve()
    csv_path = first_existing_path(batch_dir, args.csv_name, CSV_PATH_CANDIDATES)
    video_root = first_existing_path(batch_dir, args.video_dir_name, VIDEO_DIR_CANDIDATES)

    rows, _ = load_rows(csv_path)
    row_map = find_row_map(rows)
    slots = [f"{index:02d}" for index in range(1, 11)]

    print(f"批次目录: {batch_dir}")
    print("--- 槽位总览 ---")
    for slot in slots:
        row = row_map.get(slot, {})
        count = slot_video_count(video_root / slot)
        publish_time = (row.get("定时发布时间") or "").strip()
        status = (row.get("发布状态") or "").strip()
        note = (row.get("备注") or "").strip()
        print(f"[{slot}] 视频数={count} 时间={publish_time or '-'} 状态={status or '-'}")
        if note:
            print(f"  备注: {note}")

    root_videos = orphan_videos(video_root)
    print("--- 根目录未分配视频 ---")
    if not root_videos:
        print("无")
    else:
        for name in root_videos:
            print(name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
