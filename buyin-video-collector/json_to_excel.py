import argparse
import glob
import os
from datetime import datetime

import pandas as pd


COLUMN_MAP = {
    "index": "序号",
    "product_title": "商品名称",
    "shop_name": "店铺名称",
    "account_name": "达人名称",
    "follower_count": "粉丝数",
    "location": "地区",
    "video_title": "视频标题",
    "publish_date": "发布日期",
    "item_sales": "本品销量",
    "item_gmv": "本品销售额",
    "play_count": "播放量",
    "like_count": "点赞数",
    "comment_count": "评论数",
    "share_count": "转发数",
    "click_rate": "点击率",
    "order_cvr": "下单转化率",
    "douyin_video_url": "抖音视频链接",
    "source_url": "来源页面URL",
}

# 输出列顺序
ORDERED_COLUMNS = [
    "序号",
    "商品名称",
    "店铺名称",
    "达人名称",
    "粉丝数",
    "地区",
    "视频标题",
    "发布日期",
    "本品销量",
    "本品销售额",
    "播放量",
    "点赞数",
    "评论数",
    "转发数",
    "点击率",
    "下单转化率",
    "抖音视频链接",
    "来源页面URL",
]


def find_latest_jsonl() -> str:
    files = glob.glob("*.jsonl")
    if not files:
        return ""
    files.sort(key=lambda f: os.path.getmtime(f), reverse=True)
    return files[0]


def convert(jsonl_path: str, out_path: str):
    df = pd.read_json(jsonl_path, lines=True)
    df = df.rename(columns=COLUMN_MAP)
    # 只保留映射到的列，按指定顺序排列
    df = df.reindex(columns=ORDERED_COLUMNS)
    df.to_excel(out_path, index=False)


def main():
    ap = argparse.ArgumentParser(description="Convert JSONL to Excel with mapped headers.")
    ap.add_argument("--input", "-i", help="输入的 jsonl 文件路径", default="")
    ap.add_argument("--output", "-o", help="输出 Excel 路径（默认同名 xlsx）", default="")
    args = ap.parse_args()

    jsonl_path = args.input.strip()
    if not jsonl_path:
        jsonl_path = find_latest_jsonl()
        if not jsonl_path:
            raise SystemExit("未找到 jsonl 文件，请指定 --input")
        print(f"[INFO] 未指定输入，使用最新文件: {jsonl_path}")

    if not os.path.exists(jsonl_path):
        raise SystemExit(f"输入文件不存在: {jsonl_path}")

    out_path = args.output.strip()
    if not out_path:
        base = os.path.splitext(jsonl_path)[0]
        out_path = f"{base}.xlsx"

    convert(jsonl_path, out_path)
    print(f"[OK] 转换完成: {out_path}")


if __name__ == "__main__":
    main()
