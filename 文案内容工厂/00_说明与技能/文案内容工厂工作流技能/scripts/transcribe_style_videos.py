#!/usr/bin/env python3

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/Users/jun/Desktop/automatic_tool/文案内容工厂/07_文案风格模仿")
WORKSPACE = Path("/Users/jun/Desktop/automatic_tool")
ASR_ROOT = WORKSPACE / "macmini_api_bundle"
sys.path.insert(0, str(ASR_ROOT))
sys.path.insert(0, str(ASR_ROOT / "scripts"))

from doubao_asr_stream_demo import APP_ID, ACCESS_KEY, RESOURCE_ID, WS_URL  # type: ignore
from scripts.asr_client import asr_one_wav, save_outputs  # type: ignore


def ffmpeg_bin() -> str:
    bundled = ASR_ROOT / ".venv/lib/python3.9/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1"
    if bundled.exists():
        return str(bundled)
    return "ffmpeg"


def extract_wav(mp4_path: Path, wav_path: Path) -> None:
    if wav_path.exists() and wav_path.stat().st_size > 0:
        return
    cmd = [
        ffmpeg_bin(),
        "-y",
        "-i",
        str(mp4_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "16000",
        "-ac",
        "1",
        str(wav_path),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def srt_to_text(srt_path: Path) -> str:
    lines = []
    for raw in srt_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.isdigit() or "-->" in line:
            continue
        lines.append(line)
    return "\n".join(lines)


def prune_extra_files(video_dir: Path) -> None:
    for pattern in ("*_cover.jpg", "*_music.mp3"):
        for path in video_dir.glob(pattern):
            path.unlink(missing_ok=True)


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def transcribe_video(mp4_path: Path) -> dict:
    base = mp4_path.with_suffix("")
    video_dir = mp4_path.parent
    wav_path = base.with_suffix(".wav")
    json_path = Path(str(base) + "_doubao.json")
    srt_path = Path(str(base) + "_doubao.srt")
    meta_path = Path(str(base) + "_data.json")

    extract_wav(mp4_path, wav_path)

    if not srt_path.exists() or not json_path.exists():
        utterances = asr_one_wav(
            app_id=APP_ID,
            access_key=ACCESS_KEY,
            resource_id=RESOURCE_ID,
            ws_url=WS_URL,
            wav_path=str(wav_path),
            chunk_seconds=0.2,
        )
        save_outputs(wav_path, utterances)

    meta = load_json(meta_path) if meta_path.exists() else {}
    prune_extra_files(video_dir)
    return {
        "title": meta.get("desc") or mp4_path.stem,
        "share_url": meta.get("share_url", ""),
        "mp4": mp4_path,
        "wav": wav_path,
        "json": json_path,
        "srt": srt_path,
        "text": srt_to_text(srt_path),
    }


def iter_author_videos(author_dir: Path):
    author_name = author_dir.name
    for nested_author in author_dir.iterdir():
        if not nested_author.is_dir() or nested_author.name != author_name:
            continue
        for video_dir in sorted(p for p in nested_author.iterdir() if p.is_dir()):
            prune_extra_files(video_dir)
            mp4_files = sorted(video_dir.glob("*.mp4"))
            if not mp4_files:
                continue
            for mp4 in mp4_files:
                yield transcribe_video(mp4)


def write_markdown(author_dir: Path, items: list[dict]) -> None:
    if not items:
        return
    md_path = author_dir / f"{author_dir.name}_文案风格模仿.md"
    parts = [f"# {author_dir.name} 文案风格模仿", "", f"共收录 {len(items)} 条视频转录。", ""]
    for idx, item in enumerate(items, start=1):
        parts.extend(
            [
                f"## 视频 {idx}",
                "",
                f"- 标题：{item['title']}",
                f"- 链接：{item['share_url'] or '未获取到'}",
                f"- 视频文件：{item['mp4'].name}",
                "",
                "### 转录正文",
                "",
                item["text"] or "转录为空",
                "",
            ]
        )
    md_path.write_text("\n".join(parts), encoding="utf-8")


def main() -> int:
    for author_dir in sorted(p for p in ROOT.iterdir() if p.is_dir()):
        items = list(iter_author_videos(author_dir))
        if items:
            write_markdown(author_dir, items)
            print(f"[done] {author_dir.name}: {len(items)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
