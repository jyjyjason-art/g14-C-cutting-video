import argparse
from datetime import datetime
from pathlib import Path
from typing import List

from precheck_batch import (
    CSV_PATH_CANDIDATES,
    HORIZONTAL_COVER_DIR_CANDIDATES,
    SlotCheck,
    VERTICAL_COVER_DIR_CANDIDATES,
    VIDEO_DIR_CANDIDATES,
    check_slot,
    earliest_valid_time,
    first_existing_path,
    format_publish_time,
    load_rows,
    save_rows,
)
from prepare_live_slot import build_live_steps


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="单槽位统一入口：预检 -> 清单 -> 可选回写")
    parser.add_argument("--batch-dir", default=".", help="发布工作台目录，默认当前项目目录")
    parser.add_argument("--slot", required=True, help="槽位，例如 01")
    parser.add_argument("--csv-name", default=None, help="CSV 相对路径，默认 视频信息/发布映射.csv")
    parser.add_argument("--video-dir-name", default=None, help="槽位视频目录相对路径，默认 待发布视频")
    parser.add_argument("--vertical-cover-dir-name", default=None, help="竖封面目录相对路径，默认 竖封面")
    parser.add_argument("--horizontal-cover-dir-name", default=None, help="横封面目录相对路径，默认 横封面")
    parser.add_argument("--apply-time-fixes", action="store_true", help="如果时间过早，则回写为当前最早可用时间")
    parser.add_argument("--record-ready", action="store_true", help="顺手把该槽位回写为 已准备发布前")
    parser.add_argument("--ready-note", default="已生成 live 执行清单", help="record-ready 时追加到备注")
    return parser.parse_args()


def normalize_slot(slot: str) -> str:
    return str(slot).zfill(2)


def summarize_active_slots(
    rows: List[dict],
    video_root: Path,
    vertical_cover_root: Path,
    horizontal_cover_root: Path,
    now: datetime,
) -> List[SlotCheck]:
    slots = [f"{index:02d}" for index in range(1, 11)]
    return [
        check_slot(slot, rows, video_root, vertical_cover_root, horizontal_cover_root, now)
        for slot in slots
    ]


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


def maybe_apply_time_fix(check: SlotCheck, rows: List[dict], fieldnames: List[str], csv_path: Path) -> SlotCheck:
    if check.csv_row is None or check.time_fix is None:
        return check
    _, corrected = check.time_fix
    check.csv_row["定时发布时间"] = corrected
    save_rows(csv_path, rows, fieldnames)
    return check


def maybe_record_ready(check: SlotCheck, rows: List[dict], fieldnames: List[str], csv_path: Path, note: str) -> None:
    if check.csv_row is None:
        return
    check.csv_row["发布状态"] = "已准备发布前"
    check.csv_row["备注"] = append_note(check.csv_row.get("备注", ""), note)
    save_rows(csv_path, rows, fieldnames)


def main() -> int:
    args = parse_args()
    batch_dir = Path(args.batch_dir).resolve()
    slot = normalize_slot(args.slot)
    csv_path = first_existing_path(batch_dir, args.csv_name, CSV_PATH_CANDIDATES)
    video_root = first_existing_path(batch_dir, args.video_dir_name, VIDEO_DIR_CANDIDATES)
    vertical_cover_root = first_existing_path(batch_dir, args.vertical_cover_dir_name, VERTICAL_COVER_DIR_CANDIDATES)
    horizontal_cover_root = first_existing_path(batch_dir, args.horizontal_cover_dir_name, HORIZONTAL_COVER_DIR_CANDIDATES)

    rows, fieldnames = load_rows(csv_path)
    now = datetime.now()
    all_checks = summarize_active_slots(rows, video_root, vertical_cover_root, horizontal_cover_root, now)
    active_slots = [check.slot for check in all_checks if check.active]
    target = next(check for check in all_checks if check.slot == slot)

    if args.apply_time_fixes and target.time_fix is not None:
        maybe_apply_time_fix(target, rows, fieldnames, csv_path)
        rows, fieldnames = load_rows(csv_path)
        target = check_slot(slot, rows, video_root, vertical_cover_root, horizontal_cover_root, now)

    print(f"当前时间: {format_publish_time(now)}")
    print(f"批次目录: {batch_dir}")
    print(f"活跃槽位: {active_slots if active_slots else '无'}")
    print(f"目标槽位: {slot}")
    print(f"最早可用发布时间: {format_publish_time(earliest_valid_time(now))}")

    if target.csv_row is None:
        print("预检失败：CSV 中缺少该槽位")
        return 1
    if not target.active:
        print(f"预检失败：槽位 {slot} 当前不是活跃槽位，视频数={target.video_count}")
        return 1
    if target.issues:
        print("预检失败：")
        for issue in target.issues:
            print(f"- {issue}")
        return 1

    print("预检通过")
    print("--- 单槽位执行清单 ---")
    for index, step in enumerate(build_live_steps(slot, target.csv_row, batch_dir), start=1):
        print(f"{index}. {step}")

    if args.record_ready:
        maybe_record_ready(target, rows, fieldnames, csv_path, args.ready_note)
        print("--- 已回写结果 ---")
        print("发布状态: 已准备发布前")
        print(f"备注: {args.ready_note}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
