import json
from pathlib import Path

# ========== 配置区域：按你现在目录来 ==========
BASE_DIR = Path(r"C:\cutting video")
IN_DIR = BASE_DIR / "in"
# =========================================


def ms_to_ffmpeg_time(ms: int) -> str:
    """
    把毫秒转成 ffmpeg 友好的时间格式：HH:MM:SS.mmm
    例如 3123 -> "00:00:03.123"
    """
    ms = int(ms)
    s, ms = divmod(ms, 1000)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def load_utterances(json_path: Path):
    """
    读取豆包 JSON 里的逐句结果。
    - 你之前的 doubao 脚本：顶层就是一个 list[utterance]
    - 保险一点：如果顶层是 dict 且有 'utterances'，也兼容一下
    """
    with json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, dict) and "utterances" in data:
        uts = data["utterances"]
    else:
        uts = data

    if not isinstance(uts, list):
        raise ValueError(f"{json_path.name} 格式异常，无法解析 utterances 列表")

    # 补一个 id，方便 debug（1 开始，对应 SRT 序号）
    for idx, u in enumerate(uts, 1):
        u.setdefault("id", idx)

    return uts


def load_segments_txt(seg_path: Path):
    """
    读取 *_segments.txt
    每行结构：<类型名>\t<起始ID>\t<结束ID>
    例如：  钩子\t1\t3
    返回：list[{"type": str, "start_id": int, "end_id": int}]
    """
    segments = []
    with seg_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            parts = line.split()
            if len(parts) != 3:
                print(f"[WARN] {seg_path.name} 这一行无法解析，跳过：{line}")
                continue

            seg_type, start_str, end_str = parts
            try:
                start_id = int(start_str)
                end_id = int(end_str)
            except ValueError:
                print(f"[WARN] {seg_path.name} 行中 ID 不是整数，跳过：{line}")
                continue

            if start_id > end_id:
                print(f"[WARN] {seg_path.name} 行中 start_id > end_id，跳过：{line}")
                continue

            segments.append({
                "type": seg_type,
                "start_id": start_id,
                "end_id": end_id,
            })

    return segments


def find_related_files(video_stem: str):
    """
    根据 video_stem 尝试找：
    - 原始 mp4
    - 16k wav
    - 豆包 srt

    都找不到也没关系，后面 cut_plan.json 里只是 None，占位一下。
    """
    video_file = None
    wav_file = None
    srt_file = None

    # 原始 mp4
    candidate = IN_DIR / f"{video_stem}.mp4"
    if candidate.exists():
        video_file = candidate

    # 16k wav
    candidate = IN_DIR / f"{video_stem}_16k_mono.wav"
    if candidate.exists():
        wav_file = candidate

    # 豆包 srt
    candidate = IN_DIR / f"{video_stem}_16k_mono_doubao.srt"
    if candidate.exists():
        srt_file = candidate

    return video_file, wav_file, srt_file


def build_cut_plan_for_one(json_path: Path):
    """
    针对单个 *_doubao.json + 对应 *_segments.txt
    构建剪辑计划，输出 <video_stem>_cut_plan.json / .txt
    """
    print(f"\n========== 处理 {json_path.name} ==========")

    # 1）确定 video_stem
    stem = json_path.stem  # 比如 "7476..._16k_mono_doubao"
    if stem.endswith("_16k_mono_doubao"):
        video_stem = stem[:-len("_16k_mono_doubao")]
    elif stem.endswith("_doubao"):
        video_stem = stem[:-len("_doubao")]
    else:
        # 兜底：去掉最后一个下划线及后面的内容
        video_stem = stem.split("_")[0]

    seg_txt_path = IN_DIR / f"{video_stem}_segments.txt"
    if not seg_txt_path.exists():
        print(f"[WARN] 找不到 {video_stem}_segments.txt，跳过这个文件。")
        return

    # 2）载入逐句 ASR 结果
    uts = load_utterances(json_path)
    total_utt = len(uts)
    print(f"[INFO] 共 {total_utt} 条 utterances")

    # 3）载入 DeepSeek 划分结果
    segments_basic = load_segments_txt(seg_txt_path)
    if not segments_basic:
        print(f"[WARN] {seg_txt_path.name} 解析不到任何段落，跳过。")
        return

    # 4）补足时间 / 文本，生成可用于剪辑的段落列表
    segments_final = []
    for idx, seg in enumerate(segments_basic, 1):
        seg_type = seg["type"]
        start_id = seg["start_id"]
        end_id = seg["end_id"]

        if start_id < 1 or end_id > total_utt:
            print(f"[WARN] {seg_txt_path.name} 中 {seg_type} [{start_id}-{end_id}] 超出范围，跳过。")
            continue

        # 从 utterances 中切片
        sub_uts = uts[start_id - 1:end_id]

        start_ms = sub_uts[0].get("start_time", 0)
        end_ms = sub_uts[-1].get("end_time", start_ms)

        # 文本拼接：中间加空格，避免粘连在一起
        segment_text = " ".join(str(u.get("text", "")).strip() for u in sub_uts if str(u.get("text", "")).strip())

        segments_final.append({
            "segment_index": idx,                 # 段落序号（1 开始）
            "type": seg_type,                     # 类别：钩子 / 优点1 / ...
            "start_utterance_id": start_id,       # 对应逐句字幕的起止 ID
            "end_utterance_id": end_id,
            "start_ms": int(start_ms),
            "end_ms": int(end_ms),
            "start_time_ffmpeg": ms_to_ffmpeg_time(start_ms),
            "end_time_ffmpeg": ms_to_ffmpeg_time(end_ms),
            "text": segment_text,
        })

    if not segments_final:
        print(f"[WARN] {json_path.name} 没有任何合法段落，跳过。")
        return

    # 5）补充文件路径信息
    video_file, wav_file, srt_file = find_related_files(video_stem)

    cut_plan = {
        "video_stem": video_stem,
        "source_files": {
            "video": str(video_file) if video_file else None,
            "wav_16k": str(wav_file) if wav_file else None,
            "srt_doubao": str(srt_file) if srt_file else None,
            "asr_json": str(json_path),
            "segments_txt": str(seg_txt_path),
        },
        "segments": segments_final,
    }

    # 6）写 JSON
    json_out = IN_DIR / f"{video_stem}_cut_plan.json"
    with json_out.open("w", encoding="utf-8") as f:
        json.dump(cut_plan, f, ensure_ascii=False, indent=2)
    print(f"[OK] 写入剪辑计划 JSON：{json_out.name}")

    # 7）写一个人类可读的 txt 预览
    txt_out = IN_DIR / f"{video_stem}_cut_plan.txt"
    lines = []
    for seg in segments_final:
        lines.append(f"#{seg['segment_index']}  [{seg['type']}]")
        lines.append(
            f"  SRT ID: {seg['start_utterance_id']} - {seg['end_utterance_id']}  "
            f"时间: {seg['start_time_ffmpeg']} --> {seg['end_time_ffmpeg']}"
        )
        lines.append(f"  文本: {seg['text']}")
        lines.append("")  # 空行分隔

    with txt_out.open("w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"[OK] 写入剪辑计划预览 TXT：{txt_out.name}")


def main():
    print(f"[INFO] IN_DIR = {IN_DIR}")
    if not IN_DIR.exists():
        print("[ERROR] in 目录不存在，先检查一下路径配置。")
        return

    # 找所有 *_doubao.json
    json_files = sorted(IN_DIR.glob("*doubao.json"))
    if not json_files:
        print("[ERROR] in 目录下找不到 *_doubao.json，先运行模块 A / B。")
        return

    print(f"[INFO] 找到 {len(json_files)} 个豆包 JSON：")
    for p in json_files:
        print(" -", p.name)

    for p in json_files:
        build_cut_plan_for_one(p)

    print("\n[INFO] 模块 C 完成。")


if __name__ == "__main__":
    main()
