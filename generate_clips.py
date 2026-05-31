import json
from pathlib import Path
from typing import List, Dict, Any


def parse_time(t: str) -> float:
    h, m, rest = t.split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def load_srt(path: Path) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    cur: List[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() == "" and cur:
            if len(cur) >= 3:
                times = cur[1].split("-->")
                start = parse_time(times[0].strip())
                end = parse_time(times[1].strip())
                text = " ".join(cur[2:]).strip()
                items.append({"start": start, "end": end, "text": text})
            cur = []
        else:
            cur.append(line)
    if len(cur) >= 3:
        times = cur[1].split("-->")
        start = parse_time(times[0].strip())
        end = parse_time(times[1].strip())
        text = " ".join(cur[2:]).strip()
        items.append({"start": start, "end": end, "text": text})
    return items


def build_clip_manifest(
    srt_path: Path, segments_path: Path, out_path: Path, base_video: Path
) -> Dict[str, Any]:
    srt_items = load_srt(srt_path)
    segments = json.loads(segments_path.read_text(encoding="utf-8"))
    clips = []
    for idx, seg in enumerate(segments, 1):
        block = srt_items[seg["start_id"] - 1 : seg["end_id"]]
        if not block:
            continue
        start_s = block[0]["start"]
        end_s = block[-1]["end"]
        text = " ".join(b["text"] for b in block)
        label = seg["label"]
        clip_id = f"{idx:02d}_{label}"
        clips.append(
            {
                "clip_id": clip_id,
                "file": str(out_path.parent / f"{clip_id}.mp4"),
                "origin": str(base_video),
                "start_s": start_s,
                "end_s": end_s,
                "duration_s": round(end_s - start_s, 3),
                "label": label,
                "text": text,
            }
        )
    return {"origin": str(base_video), "clips": clips}


def main():
    # 读取根目录改为 in_batch_processing，递归查找所有商品类别子目录下的 SRT
    input_dir = Path("in_batch_processing")
    output_dir = Path("out")
    srt_files = list(input_dir.rglob("*_16k_mono_doubao.srt"))
    if not srt_files:
        print("No SRT files found in 'in_batch_processing/'")
        return

    for srt_path in srt_files:
        try:
            # 解析基础文件名与类别路径（相对于 in_batch_processing）
            base = srt_path.name.replace("_16k_mono_doubao.srt", "")
            rel_parent = srt_path.parent.relative_to(input_dir)  # 商品类别子路径

            segments_path = srt_path.with_name(f"{base}_16k_mono_doubao_segments.json")
            if not segments_path.exists():
                print(f"Skip {base}: segments json not found")
                continue
            base_video = srt_path.with_name(f"{base}.mp4")

            # 输出到 out/<商品类别子路径>/<视频名>/
            out_dir = output_dir / rel_parent / base
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path = out_dir / f"{base}_clips.json"

            # 若 clips.json 已存在则跳过
            if out_path.exists():
                print(f"Skip {base}: clips already exists -> {out_path}")
                continue

            data = build_clip_manifest(srt_path, segments_path, out_path, base_video)
            out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Wrote {out_path}")
        except Exception as e:
            print(f"Error on {srt_path}: {e}")
            continue


if __name__ == "__main__":
    main()
