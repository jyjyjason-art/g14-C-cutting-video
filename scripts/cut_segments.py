"""
根据 SRT 和 segments（JSON/TXT）调用 ffmpeg 分段输出。
"""

import json
import subprocess
from pathlib import Path
from typing import Dict, List, Tuple

from .utils import ensure_dir, log


def parse_srt_times(srt_path: Path) -> Dict[int, Tuple[float, float]]:
    """解析 SRT，返回 {id: (start_sec, end_sec)}"""
    mapping: Dict[int, Tuple[float, float]] = {}
    lines = srt_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.isdigit():
            sid = int(line)
            i += 1
            if i >= len(lines):
                break
            ts_line = lines[i]
            if "-->" not in ts_line:
                i += 1
                continue
            start, end = ts_line.split("-->")
            start_sec = _ts_to_sec(start.strip())
            end_sec = _ts_to_sec(end.strip())
            mapping[sid] = (start_sec, end_sec)
        i += 1
    return mapping


def _ts_to_sec(ts: str) -> float:
    # "00:00:01,234"
    hms, ms = ts.split(",")
    h, m, s = hms.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s) + int(ms) / 1000.0


def load_segments(seg_path: Path) -> List[Dict]:
    if seg_path.suffix.lower() == ".json":
        return json.loads(seg_path.read_text(encoding="utf-8"))
    else:
        lines = seg_path.read_text(encoding="utf-8").splitlines()
        segments = []
        for line in lines:
            parts = line.split("|")
            if len(parts) < 4:
                continue
            segments.append({"label": parts[1], "start_id": int(parts[2]), "end_id": int(parts[3])})
        return segments


def cut_one(video: Path, srt: Path, seg_file: Path, out_dir: Path, prefer_nvenc: bool, crf: int, preset: str, extra_args: List[str]):
    ensure_dir(out_dir)
    ts_map = parse_srt_times(srt)
    segments = load_segments(seg_file)
    for idx, seg in enumerate(segments, start=1):
        start_id = int(seg["start_id"])
        end_id = int(seg["end_id"])
        label = str(seg["label"])
        if start_id not in ts_map or end_id not in ts_map:
            log(f"[Cut] 跳过 {label} ({start_id}-{end_id})，缺少时间戳")
            continue
        start_sec = ts_map[start_id][0]
        end_sec = ts_map[end_id][1]
        dur = end_sec - start_sec
        if dur <= 0:
            log(f"[Cut] 跳过 {label} 时长<=0 ({dur})")
            continue
        out_path = out_dir / f"{idx:02d}_{label}{video.suffix}"
        run_ffmpeg_cut(video, out_path, start_sec, dur, prefer_nvenc, crf, preset, extra_args)


def run_ffmpeg_cut(video: Path, out_path: Path, start: float, duration: float, prefer_nvenc: bool, crf: int, preset: str, extra_args: List[str]) -> None:
    """
    精确切割：解码后重编码，避免音画不同步。
    -ss 放在输入前 + 重编码；添加 -avoid_negative_ts make_zero，-vsync 1，音频重编码为 aac。
    """
    base_cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{start:.3f}",
        "-i",
        str(video),
        "-t",
        f"{duration:.3f}",
        "-avoid_negative_ts",
        "make_zero",
        "-vsync",
        "1",
    ]

    if prefer_nvenc:
        cmd = base_cmd + [
            "-c:v",
            "h264_nvenc",
            "-preset",
            preset,
            "-cq",
            str(crf),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
        ] + extra_args + [str(out_path)]
        ok, err = _run(cmd)
        if ok:
            log(f"[Cut] 使用 NVENC 输出: {out_path.name}")
            return
        else:
            log(f"[Cut] NVENC 失败，回退 CPU。stderr: {err[:200]}")

    # CPU 回退，质量优先
    cmd = base_cmd + [
        "-c:v",
        "libx264",
        "-preset",
        preset,
        "-crf",
        str(crf),
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
    ] + extra_args + [str(out_path)]
    ok, err = _run(cmd, must_success=True)
    log(f"[Cut] 使用 libx264 输出: {out_path.name}")


def _run(cmd: List[str], must_success: bool = False) -> (bool, str):
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")
    if proc.returncode != 0 and must_success:
        raise RuntimeError(proc.stderr)
    return proc.returncode == 0, proc.stderr


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="根据 SRT + segments 切片")
    parser.add_argument("video", type=Path)
    parser.add_argument("srt", type=Path)
    parser.add_argument("segments", type=Path)
    parser.add_argument("--out_dir", type=Path, default=Path("out"))
    parser.add_argument("--prefer_nvenc", action="store_true", default=True)
    parser.add_argument("--crf", type=int, default=18)
    parser.add_argument("--preset", default="medium")
    parser.add_argument("--extra_args", nargs="*", default=[])
    args = parser.parse_args()

    cut_one(args.video, args.srt, args.segments, args.out_dir, args.prefer_nvenc, args.crf, args.preset, args.extra_args)
