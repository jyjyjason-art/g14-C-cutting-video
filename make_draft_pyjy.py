# -*- coding: utf-8 -*-
"""
通过 pyJianYingDraft 从零生成剪映草稿，直接排好 14 段视频。
运行方式（在 cmd / PowerShell 中）：
    cd "C:\cutting video"
    python make_draft_pyjy.py
"""

import os
import subprocess
import sys
import pyJianYingDraft as draft
import shutil

# 目标草稿名与草稿根目录（剪映 5.9 明文草稿）
DRAFT_ROOT = r"C:\Users\Junzhang\AppData\Local\JianyingPro\User Data\Projects\com.lveditor.draft"
DRAFT_NAME = "20251210"

# 片段顺序列表（需要全部存在）
CLIPS = [
    r"C:\cutting video\out\id7405546505060273419&dz25&sc8&zz佳佳～（孕期）\01_钩子.mp4",
    r"C:\cutting video\out\id7412296057071226148&dz45&sc15&zz小金条妈妈（孕期）\02_同类商品缺点1.mp4",
    r"C:\cutting video\out\id7550982810556452153&dz14&sc5&zz施宝贝的妈妈\04_同类商品缺点1.mp4",
    r"C:\cutting video\out\id7555125344878578959&dz8&sc3&zz多米的饭饭（孕晚期）\03_同类商品缺点1.mp4",
    r"C:\cutting video\out\id7285531827446500663&dz3979&sc1304&zz小亦baby\01_钩子.mp4",
    r"C:\cutting video\out\id7417094406525701395&dz2790&sc1509&zz小金条妈妈（孕期）\08_优点5.mp4",
    r"C:\cutting video\out\id7549272463814790439&dz4247&sc2585&zz国庆妈妈（孕期）\12_优点8.mp4",
    r"C:\cutting video\out\id7553218966945844523&dz11&sc4&zz国庆妈妈（孕期）\05_优点4.mp4",
    r"C:\cutting video\out\id7555087928695819558&dz5&sc1&zz夏夏吖(孕期)\02_优点1.mp4",
    r"C:\cutting video\out\id7415827996633746688&dz20&sc3&zz小团圆麻麻（孕期带娃版）\05_优点4.mp4",
    r"C:\cutting video\out\id7285531827446500663&dz3979&sc1304&zz小亦baby\04_优点3.mp4",
    r"C:\cutting video\out\id7550982810556452153&dz14&sc5&zz施宝贝的妈妈\07_优点3.mp4",
    r"C:\cutting video\out\id7549272463814790439&dz4247&sc2585&zz国庆妈妈（孕期）\14_优点9.mp4",
    r"C:\cutting video\out\id7553218966945844523&dz11&sc4&zz国庆妈妈（孕期）\11_督促购买.mp4",
]


def probe_ms(path: str) -> int:
    """用 ffprobe 读取视频时长（微秒）。"""
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            path,
        ],
        text=True,
    ).strip()
    return int(float(out) * 1_000_000)


def main() -> None:
    missing = [p for p in CLIPS if not os.path.exists(p)]
    if missing:
        print("以下文件不存在，请检查路径后重试：", file=sys.stderr)
        for m in missing:
            print("  ", m, file=sys.stderr)
        sys.exit(1)

    folder = draft.DraftFolder(DRAFT_ROOT)
    # 若已存在同名草稿，先删除再建
    draft_path = os.path.join(DRAFT_ROOT, DRAFT_NAME)
    if os.path.isdir(draft_path):
        shutil.rmtree(draft_path, ignore_errors=True)

    # 创建草稿（不存在则新建，存在会覆盖同名草稿）
    script = folder.create_draft(DRAFT_NAME, 1080, 1920)
    # 确保只有一条视频轨道 V1
    script.add_track(draft.TrackType.video, "V1")

    t_start = 0
    total = 0
    for p in CLIPS:
        dur = probe_ms(p)
        seg = draft.VideoSegment(
            p,
            draft.Timerange(t_start, dur),  # 时间线上的位置与时长
            source_timerange=draft.Timerange(0, dur),  # 素材截取全长
        )
        script.add_segment(seg, "V1")
        t_start += dur
        total += dur

    out_path = os.path.join(DRAFT_ROOT, DRAFT_NAME, "draft_content.json")
    script.save()
    print(f"写入完成：{out_path}")
    print(f"片段数：{len(CLIPS)} 总时长(微秒)：{total}")


if __name__ == "__main__":
    main()
