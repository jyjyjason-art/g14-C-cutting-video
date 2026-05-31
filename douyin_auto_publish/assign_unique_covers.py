import argparse
import csv
import random
import sys
from pathlib import Path
from typing import List, Optional


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}


def list_files(directory: Path, extensions: set[str]) -> List[Path]:
    if not directory.exists():
        raise FileNotFoundError(f"目录不存在: {directory}")
    files = [path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in extensions]
    return sorted(files)


def load_csv_rows(csv_path: Path) -> List[dict]:
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV 文件不存在: {csv_path}")
    with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        rows = list(reader)
        fieldnames = reader.fieldnames or []
    if "视频文件名" not in fieldnames or not ({"竖封面文件名", "封面文件名"} & set(fieldnames)):
        raise ValueError("CSV 必须包含“视频文件名”和“竖封面文件名”列")
    return rows


def save_csv_rows(csv_path: Path, rows: List[dict]) -> None:
    if not rows:
        raise ValueError("CSV 没有可写入的内容")
    fieldnames = list(rows[0].keys())
    with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def fill_missing_video_rows(rows: List[dict], video_files: List[Path]) -> None:
    existing_videos = {row.get("视频文件名", "").strip() for row in rows if row.get("视频文件名", "").strip()}
    unused_video_names = [path.name for path in video_files if path.name not in existing_videos]

    for row in rows:
        video_name = row.get("视频文件名", "").strip()
        if video_name:
            continue
        if not unused_video_names:
            break
        row["视频文件名"] = unused_video_names.pop(0)


def cover_field(rows: List[dict]) -> str:
    if rows and "竖封面文件名" in rows[0]:
        return "竖封面文件名"
    return "封面文件名"


def assign_unique_covers(rows: List[dict], cover_files: List[Path], seed: Optional[int]) -> int:
    target_rows = [row for row in rows if row.get("视频文件名", "").strip()]
    if not target_rows:
        raise ValueError("CSV 中没有可分配封面的视频行")

    field = cover_field(rows)
    already_used = {
        row.get(field, "").strip()
        for row in target_rows
        if row.get(field, "").strip()
    }
    available_cover_names = [path.name for path in cover_files if path.name not in already_used]
    missing_cover_rows = [row for row in target_rows if not row.get(field, "").strip()]

    if len(available_cover_names) < len(missing_cover_rows):
        raise ValueError(
            f"封面数量不足，需要 {len(missing_cover_rows)} 张未使用封面，实际只有 {len(available_cover_names)} 张"
        )

    rng = random.Random(seed)
    rng.shuffle(available_cover_names)

    for row, cover_name in zip(missing_cover_rows, available_cover_names):
        row[field] = cover_name

    return len(missing_cover_rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="为一批抖音发布任务随机分配不重复封面")
    parser.add_argument("--batch-dir", default=".", help="发布工作台目录，默认当前项目目录")
    parser.add_argument("--csv-name", default="视频信息/发布映射.csv", help="CSV 相对路径")
    parser.add_argument("--video-dir-name", default="待发布视频", help="视频目录相对路径")
    parser.add_argument("--cover-dir-name", default="竖封面", help="封面目录相对路径")
    parser.add_argument("--seed", type=int, default=None, help="随机种子，便于复现分配结果")
    args = parser.parse_args()

    batch_dir = Path(args.batch_dir).resolve()
    csv_path = batch_dir / args.csv_name
    video_dir = batch_dir / args.video_dir_name
    cover_dir = batch_dir / args.cover_dir_name

    rows = load_csv_rows(csv_path)
    video_files = list_files(video_dir, VIDEO_EXTENSIONS)
    cover_files = list_files(cover_dir, IMAGE_EXTENSIONS)

    fill_missing_video_rows(rows, video_files)
    assigned_count = assign_unique_covers(rows, cover_files, args.seed)
    save_csv_rows(csv_path, rows)

    print(f"已分配 {assigned_count} 个不重复封面")
    print(f"视频数量: {len([row for row in rows if row.get('视频文件名', '').strip()])}")
    print(f"封面数量: {len(cover_files)}")
    print(f"CSV 已更新: {csv_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"执行失败: {exc}", file=sys.stderr)
        raise SystemExit(1)
