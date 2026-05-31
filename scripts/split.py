from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import yaml

from .utils import ensure_dir, format_filename, parse_time, run_ffmpeg


@dataclass
class Segment:
    name: str
    start: float
    end: float
    text: Optional[str] = None


def load_config(path: Path) -> Dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def segments_from_config(conf: Dict, video_name: str) -> List[Segment]:
    per_video = conf.get("per_video", {}) or {}
    if video_name in per_video:
        segs = per_video[video_name]
    else:
        segs = conf.get("segments", []) or []
    return [
        Segment(
            name=seg["name"],
            start=parse_time(seg["start"]),
            end=parse_time(seg["end"]),
            text=seg.get("text"),
        )
        for seg in segs
    ]


def split_video(
    video_path: Path,
    output_dir: Path,
    conf: Dict,
) -> List[Path]:
    """Split one video using segments resolved from config."""
    segments = segments_from_config(conf, video_path.name)
    if not segments:
        return []

    ensure_dir(output_dir)
    template = conf.get("filename_template", "{stem}_{seg_index:02d}_{seg_name}{ext}")
    ff_conf = conf.get("ffmpeg", {}) or {}
    copy = ff_conf.get("copy", True)
    accurate = ff_conf.get("accurate", False)
    extra_args = ff_conf.get("extra_args", [])
    video_codec = ff_conf.get("video_codec")
    audio_codec = ff_conf.get("audio_codec")
    crf = ff_conf.get("crf", 23)
    preset = ff_conf.get("preset", "medium")

    output_paths: List[Path] = []
    for idx, seg in enumerate(segments, start=1):
        out_name = format_filename(template, video_path.stem, video_path.suffix, seg.name, idx)
        out_path = output_dir / out_name
        run_ffmpeg(
            video_path,
            out_path,
            seg.start,
            seg.end,
            copy=copy,
            extra_args=extra_args,
            accurate=accurate,
            video_codec=video_codec,
            audio_codec=audio_codec,
            crf=crf,
            preset=preset,
        )
        output_paths.append(out_path)
    return output_paths
