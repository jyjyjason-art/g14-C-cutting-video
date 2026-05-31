# -*- coding: utf-8 -*-
"""
批量读取 out 文件夹下的所有 concat 文本（ffmpeg concat 格式），
为每个 txt 生成一个剪映草稿，主轨按列表顺序拼接。

用法：
    cd "C:\\cutting video"
    python build_all_concat.py
"""

import os
import pyJianYingDraft as draft

DRAFT_ROOT = r"C:\Users\Junzhang\AppData\Local\JianyingPro\User Data\Projects\com.lveditor.draft"
OUT_DIR = r"C:\cutting video\out"
WIDTH, HEIGHT, FPS = 1080, 1920, 30
TRACK_NAME = "video_main"


def load_concat_list(path: str):
    """从 concat 文件读取路径列表，形如：file 'c:/.../xx.mp4'"""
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


def build_draft(concat_file: str, folder: draft.DraftFolder):
    base = os.path.splitext(os.path.basename(concat_file))[0]
    draft_name = f"py_{base}"

    clips = load_concat_list(concat_file)
    if not clips:
        print(f"[跳过] {concat_file} 未读到片段")
        return

    missing = [p for p in clips if not os.path.exists(p)]
    if missing:
        print(f"[跳过] {concat_file} 有缺失文件：")
        for m in missing:
            print("  ", m)
        return

    script = folder.create_draft(
        draft_name,
        width=WIDTH,
        height=HEIGHT,
        fps=FPS,
        allow_replace=True,
    )
    script.add_track(draft.TrackType.video, track_name=TRACK_NAME)

    current = 0
    total = 0
    for idx, clip_path in enumerate(clips, 1):
        mat = draft.VideoMaterial(clip_path)
        dur = mat.duration
        seg = draft.VideoSegment(
            mat,
            draft.Timerange(current, dur),
            source_timerange=draft.Timerange(0, dur),
        )
        script.add_segment(seg, TRACK_NAME)
        current += dur
        total += dur
        print(f"[{draft_name}] 加入 {idx}/{len(clips)} {clip_path}")

    script.duration = total
    script.save()
    print(f"✅ 生成草稿：{draft_name}，总时长(微秒)：{total}\n")


def main():
    folder = draft.DraftFolder(DRAFT_ROOT)
    txt_files = [os.path.join(OUT_DIR, f) for f in os.listdir(OUT_DIR) if f.lower().endswith(".txt")]
    if not txt_files:
        print("out 目录下没有找到任何 .txt 指导文件。")
        return

    for fpath in sorted(txt_files):
        try:
            build_draft(fpath, folder)
        except Exception as e:
            print(f"[错误] 处理 {fpath} 失败：{e}\n")


if __name__ == "__main__":
    main()
