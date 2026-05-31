import argparse
from datetime import datetime
from pathlib import Path
from typing import List

from precheck_batch import (
    CSV_PATH_CANDIDATES,
    HORIZONTAL_COVER_DIR_CANDIDATES,
    VERTICAL_COVER_DIR_CANDIDATES,
    VIDEO_DIR_CANDIDATES,
    check_slot,
    earliest_valid_time,
    first_existing_path,
    format_publish_time,
    load_rows,
    save_rows,
)


UPLOAD_URL = "https://creator.douyin.com/creator-micro/content/upload"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="为单槽位生成 live 执行清单，先预检再收口")
    parser.add_argument("--batch-dir", default=".", help="发布工作台目录，默认当前项目目录")
    parser.add_argument("--slot", required=True, help="槽位，例如 01")
    parser.add_argument("--csv-name", default=None, help="CSV 相对路径，默认 视频信息/发布映射.csv")
    parser.add_argument("--video-dir-name", default=None, help="槽位视频目录相对路径，默认 待发布视频")
    parser.add_argument("--vertical-cover-dir-name", default=None, help="竖封面目录相对路径，默认 竖封面")
    parser.add_argument("--horizontal-cover-dir-name", default=None, help="横封面目录相对路径，默认 横封面")
    parser.add_argument("--apply-time-fixes", action="store_true", help="如时间过早，则回写为当前最早可用时间")
    return parser.parse_args()


def normalize_slot(slot: str) -> str:
    return str(slot).zfill(2)


def build_live_steps(slot: str, row: dict, batch_dir: Path) -> List[str]:
    vertical_cover_name = (row.get("竖封面文件名") or row.get("封面文件名") or "").strip()
    horizontal_cover_name = (row.get("横封面文件名") or "").strip()
    return [
        f"打开上传入口：{UPLOAD_URL}",
        f"上传视频：{batch_dir / '待发布视频' / slot / row['视频文件名']}",
        "作品标题默认留空",
        f"作品简介填写 CSV 视频描述：{row['视频描述']}",
        f"上传竖封面：{batch_dir / '竖封面' / vertical_cover_name}",
        f"进入 横封面4:3 弹窗并上传：{batch_dir / '横封面' / horizontal_cover_name}",
        "添加标签切换到 购物车",
        f"粘贴商品链接：{row['商品链接']}",
        f"在 编辑商品 中填写 商品短标题：{row['商品短标题']}",
        f"切到 定时发布，填写：{row['定时发布时间']}",
        "停在最终 发布 前，不点击发布",
    ]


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
    check = check_slot(slot, rows, video_root, vertical_cover_root, horizontal_cover_root, now)

    if args.apply_time_fixes and check.csv_row is not None and check.time_fix is not None:
        _, corrected = check.time_fix
        check.csv_row["定时发布时间"] = corrected
        save_rows(csv_path, rows, fieldnames)
        check = check_slot(slot, rows, video_root, vertical_cover_root, horizontal_cover_root, now)

    print(f"当前时间: {format_publish_time(now)}")
    print(f"槽位: {slot}")
    print(f"批次目录: {batch_dir}")
    print(f"最早可用发布时间: {format_publish_time(earliest_valid_time(now))}")

    if check.csv_row is None:
        print("预检失败：CSV 中缺少该槽位")
        return 1

    if not check.active:
        print(f"预检失败：槽位 {slot} 当前不是活跃槽位，视频数={check.video_count}")
        return 1

    if check.issues:
        print("预检失败：")
        for issue in check.issues:
            print(f"- {issue}")
        return 1

    print("预检通过")
    print("--- 单槽位执行清单 ---")
    for index, step in enumerate(build_live_steps(slot, check.csv_row, batch_dir), start=1):
        print(f"{index}. {step}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
