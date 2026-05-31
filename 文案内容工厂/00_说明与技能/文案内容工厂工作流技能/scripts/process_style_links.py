#!/usr/bin/env python3

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import yaml


WORKSPACE = Path("/Users/jun/Desktop/automatic_tool")
FACTORY_ROOT = WORKSPACE / "文案内容工厂/07_文案风格模仿"
DOWNLOADER_ROOT = WORKSPACE / "douyin-downloader"
DOWNLOADER_PY = DOWNLOADER_ROOT / ".venv/bin/python"
DOWNLOADER_ENTRY = DOWNLOADER_ROOT / "run.py"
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


def load_specs(spec_path: Path) -> list[dict]:
    with spec_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("spec 文件必须是数组")
    return data


def run_downloader(output_dir: Path, urls: list[str]) -> None:
    base_config = {}
    config_path = DOWNLOADER_ROOT / "config.yml"
    if config_path.exists():
        with config_path.open("r", encoding="utf-8") as f:
            base_config = yaml.safe_load(f) or {}

    temp_config = {
        "link": urls,
        "path": str(output_dir),
        "music": False,
        "cover": False,
        "avatar": False,
        "json": True,
        "folderstyle": True,
        "thread": base_config.get("thread", 5),
        "retry_times": base_config.get("retry_times", 3),
        "database": False,
        "progress": {"quiet_logs": True},
        "browser_fallback": base_config.get("browser_fallback", {"enabled": True}),
        "cookies": base_config.get("cookies", {}),
    }

    with tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False, encoding="utf-8") as temp_file:
        yaml.safe_dump(temp_config, temp_file, allow_unicode=True, sort_keys=False)
        temp_config_path = temp_file.name

    cmd = [str(DOWNLOADER_PY), str(DOWNLOADER_ENTRY), "-c", temp_config_path]
    subprocess.run(cmd, check=False)
    Path(temp_config_path).unlink(missing_ok=True)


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

    meta = {}
    if meta_path.exists():
        with meta_path.open("r", encoding="utf-8") as f:
            meta = json.load(f)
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


def write_markdown(author_dir: Path, items: list[dict]) -> None:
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


def find_downloaded_candidates(tmp_dir: Path) -> list[Path]:
    return [p for p in tmp_dir.rglob("*_data.json") if p.is_file()]


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def move_video_dir(src_dir: Path, dest_root: Path) -> Path:
    dest_dir = dest_root / src_dir.name
    if dest_dir.exists():
        shutil.rmtree(dest_dir)
    shutil.move(str(src_dir), str(dest_dir))
    prune_extra_files(dest_dir)
    return dest_dir


def process_author(spec: dict) -> dict:
    author_name = spec["author"]
    urls = spec["urls"]
    match_names = set(spec.get("match_names", [author_name]))
    target_root = FACTORY_ROOT / author_name
    nested_root = target_root / author_name
    ensure_dir(nested_root)

    report = {
        "author": author_name,
        "downloaded": 0,
        "accepted": 0,
        "rejected": [],
        "missing_mp4": [],
    }

    with tempfile.TemporaryDirectory(prefix="style_ingest_") as tmp:
        tmp_dir = Path(tmp)
        run_downloader(tmp_dir, urls)
        for meta_path in find_downloaded_candidates(tmp_dir):
            video_dir = meta_path.parent
            with meta_path.open("r", encoding="utf-8") as f:
                meta = json.load(f)
            nickname = ((meta.get("author") or {}).get("nickname")) or video_dir.parent.name
            report["downloaded"] += 1
            if nickname not in match_names:
                report["rejected"].append({"dir": str(video_dir), "nickname": nickname, "reason": "author_mismatch"})
                continue
            mp4_files = sorted(video_dir.glob("*.mp4"))
            if not mp4_files:
                report["missing_mp4"].append({"dir": str(video_dir), "nickname": nickname})
                continue
            move_video_dir(video_dir, nested_root)
            report["accepted"] += 1

    items = []
    for video_dir in sorted(p for p in nested_root.iterdir() if p.is_dir()):
        mp4_files = sorted(video_dir.glob("*.mp4"))
        if not mp4_files:
            continue
        items.append(transcribe_video(mp4_files[0]))
    write_markdown(target_root, items)

    report_path = target_root / f"{author_name}_处理报告.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> int:
    spec_path = Path(sys.argv[1]) if len(sys.argv) > 1 else FACTORY_ROOT / "style_links.json"
    reports = [process_author(spec) for spec in load_specs(spec_path)]
    summary_path = FACTORY_ROOT / "style_links_summary.json"
    summary_path.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    for report in reports:
        print(
            f"[done] {report['author']}: accepted={report['accepted']} "
            f"missing_mp4={len(report['missing_mp4'])} rejected={len(report['rejected'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
