import json
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - optional dependency
    load_dotenv = None


def log(msg: str) -> None:
    """Simple stdout logger."""
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        sys.stdout.buffer.write((str(msg) + "\n").encode("utf-8", errors="ignore"))
        sys.stdout.buffer.flush()


def ensure_dir(path: Path) -> None:
    """Create directory if missing."""
    path.mkdir(parents=True, exist_ok=True)


def read_yaml(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def write_json(path: Path, data: Any) -> None:
    ensure_dir(path.parent)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def ms_to_srt_timestamp(ms: int) -> str:
    """毫秒转 SRT 时间戳 00:00:00,000"""
    total_ms = int(ms)
    hours = total_ms // 3_600_000
    minutes = (total_ms % 3_600_000) // 60_000
    seconds = (total_ms % 60_000) // 1000
    millis = total_ms % 1000
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def run_ffmpeg_extract_wav(
    video_path: Path,
    wav_path: Path,
    sample_rate: int = 16000,
    channels: int = 1,
    sample_width: int = 2,
) -> None:
    """
    用 ffmpeg 抽音频为 PCM wav。
    sample_width=2 表示 16-bit。
    """
    ensure_dir(wav_path.parent)
    cmd: List[str] = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-ac",
        str(channels),
        "-ar",
        str(sample_rate),
        "-sample_fmt",
        f"s{sample_width * 8}",
        str(wav_path),
    ]
    _run_cmd(cmd, name=f"ffmpeg extract audio -> {wav_path.name}")


def _run_cmd(cmd: List[str], name: str = "") -> None:
    completed = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    if completed.returncode != 0:
        raise RuntimeError(f"{name} failed\nstderr:\n{completed.stderr}")


def load_wav_bytes(path: Path) -> bytes:
    with path.open("rb") as f:
        return f.read()


def new_uuid() -> str:
    return str(uuid.uuid4())


def load_env_if_exists() -> None:
    """
    若存在根目录 .env 则加载（不覆盖已有环境变量）。
    """
    if load_dotenv:
        root = Path(__file__).resolve().parent.parent
        dotenv_path = root / ".env"
        if dotenv_path.exists():
            load_dotenv(dotenv_path, override=False)


def sanitize_env(value: Optional[str]) -> Optional[str]:
    """去掉首尾空格和引号。"""
    if value is None:
        return None
    value = value.strip()
    if value.startswith('"') and value.endswith('"'):
        value = value[1:-1]
    if value.startswith("'") and value.endswith("'"):
        value = value[1:-1]
    return value.strip()


def list_videos(input_dir: Path, pattern: str) -> List[Path]:
    """返回按名称排序的匹配视频列表。"""
    return sorted(input_dir.glob(pattern))
