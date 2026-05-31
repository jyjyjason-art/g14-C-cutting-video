# -*- coding: utf-8 -*-
"""
从 ffmpeg concat 格式的列表文件生成剪映草稿主轨。
用法：
    cd "C:\\cutting video"
    python build_from_concat.py
"""

import os
import pyJianYingDraft as draft

# -------- 可按需修改的参数 --------
DRAFT_ROOT = r"C:\Users\Junzhang\AppData\Local\JianyingPro\User Data\Projects\com.lveditor.draft"
DRAFT_NAME = "py_remix_concat"
CONCAT_FILE = r"C:\cutting video\out\remix_concat_list.txt"
WIDTH, HEIGHT, FPS = 1080, 1920, 30  # 竖版
TRACK_NAME = "video_main"
# ---------------------------------


def load_concat_list(path: str):
    clips = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line.lower().startswith("file"):
                continue
            _, rest = line.split("file", 1)
            rest = rest.strip()
            if rest and rest[0] in "\"'":
                rest = rest[1:]
            if rest and rest[-1] in "\"'":
                rest = rest[:-1]
            rest = rest.replace("/", os.sep)
            clips.append(os.path.normpath(rest))
    return clips


def main():
    clips = load_concat_list(CONCAT_FILE)
    if not clips:
        print("未从 concat 文件中读到片段，请检查：", CONCAT_FILE)
        return

    missing = [p for p in clips if not os.path.exists(p)]
    if missing:
        print("以下文件不存在，无法生成草稿：")
        for m in missing:
            print("  ", m)
        return

    folder = draft.DraftFolder(DRAFT_ROOT)
    script = folder.create_draft(
        DRAFT_NAME,
        width=WIDTH,
        height=HEIGHT,
        fps=FPS,
        allow_replace=True,  # 覆盖同名草稿
    )

    script.add_track(draft.TrackType.video, track_name=TRACK_NAME)

    current_start = 0
    total = 0
    for idx, clip_path in enumerate(clips, 1):
        mat = draft.VideoMaterial(clip_path)
        dur = mat.duration
        seg = draft.VideoSegment(
            mat,
            draft.Timerange(current_start, dur),
            source_timerange=draft.Timerange(0, dur),
        )
        script.add_segment(seg, TRACK_NAME)
        current_start += dur
        total += dur
        print(f"[{idx}] 加入 {clip_path} 时长(微秒)={dur}")

    if total > 0:
        script.duration = total

    script.save()
    out_path = os.path.join(DRAFT_ROOT, DRAFT_NAME, "draft_content.json")
    print(f"\n✅ 草稿已生成：{out_path}")
    print(f"片段数：{len(clips)}，总时长(微秒)：{total}")


if __name__ == "__main__":
    main()
