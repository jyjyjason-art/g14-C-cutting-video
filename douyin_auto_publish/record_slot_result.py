import argparse
import csv
from pathlib import Path
from typing import List, Optional, Tuple


CSV_PATH_CANDIDATES = ["视频信息/发布映射.csv", "视频信息/10条发布映射.csv"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="回写单槽位执行结果到映射 CSV")
    parser.add_argument("--batch-dir", default=".", help="发布工作台目录，默认当前项目目录")
    parser.add_argument("--slot", required=True, help="槽位，例如 01")
    parser.add_argument("--csv-name", default=None, help="CSV 相对路径，默认 视频信息/发布映射.csv")
    parser.add_argument("--publish-status", required=True, help="发布状态，例如 待发布 / 已准备发布前 / 已发布")
    parser.add_argument("--publish-time", default=None, help="实际接受的发布时间，例如 2026/5/1 18:00")
    parser.add_argument("--douyin-url", default=None, help="抖音作品链接")
    parser.add_argument("--note", default=None, help="备注，会追加写入")
    return parser.parse_args()


def first_existing_path(base_dir: Path, explicit_value: Optional[str], candidates: List[str]) -> Path:
    if explicit_value:
        return base_dir / explicit_value
    for relative_path in candidates:
        candidate = base_dir / relative_path
        if candidate.exists():
            return candidate
    return base_dir / candidates[0]


def normalize_slot(slot: str) -> str:
    return str(slot).zfill(2)


def load_rows(csv_path: Path) -> Tuple[List[dict], List[str]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        rows = list(reader)
        fieldnames = reader.fieldnames or []
    return rows, fieldnames


def save_rows(csv_path: Path, rows: List[dict], fieldnames: List[str]) -> None:
    with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def append_note(existing: str, new_note: str) -> str:
    existing = (existing or "").strip()
    new_note = (new_note or "").strip()
    if not new_note:
        return existing
    if not existing:
        return new_note
    if new_note in existing:
        return existing
    return f"{existing} | {new_note}"


def main() -> int:
    args = parse_args()
    batch_dir = Path(args.batch_dir).resolve()
    csv_path = first_existing_path(batch_dir, args.csv_name, CSV_PATH_CANDIDATES)
    slot = normalize_slot(args.slot)

    rows, fieldnames = load_rows(csv_path)
    row = next((item for item in rows if normalize_slot(item.get("槽位") or item.get("文件夹编号", "")) == slot), None)
    if row is None:
        raise RuntimeError(f"CSV 中未找到槽位: {slot}")

    row["发布状态"] = args.publish_status
    if args.publish_time:
        row["定时发布时间"] = args.publish_time
    if args.douyin_url is not None:
        row["抖音作品链接"] = args.douyin_url
    if args.note:
        row["备注"] = append_note(row.get("备注", ""), args.note)

    save_rows(csv_path, rows, fieldnames)

    print(f"已回写槽位: {slot}")
    print(f"发布状态: {row['发布状态']}")
    print(f"定时发布时间: {row.get('定时发布时间', '').strip()}")
    print(f"抖音作品链接: {row.get('抖音作品链接', '').strip()}")
    print(f"备注: {row.get('备注', '').strip()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
