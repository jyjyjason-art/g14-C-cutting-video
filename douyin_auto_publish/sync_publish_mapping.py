import argparse
import csv
from pathlib import Path
from typing import Dict, List, Optional


VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
FIELDNAMES = [
    "槽位",
    "视频文件名",
    "视频描述",
    "商品链接",
    "商品短标题",
    "竖封面文件名",
    "横封面文件名",
    "定时发布时间",
    "发布状态",
    "抖音作品链接",
    "备注",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="同步发布映射 CSV，自动补齐槽位视频和封面文件名")
    parser.add_argument("--workspace", default=".", help="发布工作台目录，默认当前项目目录")
    parser.add_argument("--csv-name", default="视频信息/发布映射.csv", help="CSV 相对路径")
    parser.add_argument("--video-dir-name", default="待发布视频", help="槽位视频目录相对路径")
    parser.add_argument("--vertical-cover-dir-name", default="竖封面", help="竖封面目录相对路径")
    parser.add_argument("--horizontal-cover-dir-name", default="横封面", help="横封面目录相对路径")
    return parser.parse_args()


def normalize_slot(value: str) -> str:
    return str(value).strip().zfill(2)


def row_slot(row: Dict[str, str]) -> str:
    return normalize_slot(row.get("槽位") or row.get("文件夹编号") or "")


def list_files(directory: Path, extensions: set[str]) -> List[Path]:
    if not directory.exists():
        return []
    return sorted(path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in extensions)


def single_slot_video(video_root: Path, slot: str) -> Optional[str]:
    slot_dir = video_root / slot
    files = list_files(slot_dir, VIDEO_EXTENSIONS)
    if len(files) == 1:
        return files[0].name
    return None


def horizontal_name_for(vertical_name: str, horizontal_files: set[str]) -> str:
    if not vertical_name:
        return ""
    stem = Path(vertical_name).stem
    candidates = [
        f"{stem}_横封面.png",
        f"{stem}_横封面.jpg",
        f"{stem}_横封面.jpeg",
        f"{stem}_横封面.webp",
    ]
    for candidate in candidates:
        if candidate in horizontal_files:
            return candidate
    return ""


def load_rows(csv_path: Path) -> List[Dict[str, str]]:
    if not csv_path.exists():
        return []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def save_rows(csv_path: Path, rows: List[Dict[str, str]]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def compact_row(row: Dict[str, str], slot: str) -> Dict[str, str]:
    vertical_name = (row.get("竖封面文件名") or row.get("封面文件名") or "").strip()
    return {
        "槽位": slot,
        "视频文件名": (row.get("视频文件名") or "").strip(),
        "视频描述": (row.get("视频描述") or "").strip(),
        "商品链接": (row.get("商品链接") or "").strip(),
        "商品短标题": (row.get("商品短标题") or "").strip(),
        "竖封面文件名": vertical_name,
        "横封面文件名": (row.get("横封面文件名") or "").strip(),
        "定时发布时间": (row.get("定时发布时间") or "").strip(),
        "发布状态": (row.get("发布状态") or "").strip(),
        "抖音作品链接": (row.get("抖音作品链接") or "").strip(),
        "备注": (row.get("备注") or "").strip(),
    }


def main() -> int:
    args = parse_args()
    workspace = Path(args.workspace).resolve()
    csv_path = workspace / args.csv_name
    video_root = workspace / args.video_dir_name
    vertical_root = workspace / args.vertical_cover_dir_name
    horizontal_root = workspace / args.horizontal_cover_dir_name

    existing_rows = {row_slot(row): row for row in load_rows(csv_path) if row_slot(row)}
    vertical_files = {path.name for path in list_files(vertical_root, IMAGE_EXTENSIONS)}
    horizontal_files = {path.name for path in list_files(horizontal_root, IMAGE_EXTENSIONS)}

    rows: List[Dict[str, str]] = []
    for index in range(1, 11):
        slot = f"{index:02d}"
        row = compact_row(existing_rows.get(slot, {}), slot)

        video_name = single_slot_video(video_root, slot)
        if video_name:
            row["视频文件名"] = video_name

        if row["竖封面文件名"] not in vertical_files:
            row["竖封面文件名"] = ""

        if row["横封面文件名"] not in horizontal_files:
            row["横封面文件名"] = horizontal_name_for(row["竖封面文件名"], horizontal_files)

        rows.append(row)

    save_rows(csv_path, rows)
    print(f"已同步发布映射: {csv_path}")
    print(f"字段数量: {len(FIELDNAMES)}")
    print(f"槽位数量: {len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
