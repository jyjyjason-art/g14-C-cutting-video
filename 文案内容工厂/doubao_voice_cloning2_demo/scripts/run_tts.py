from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Optional

from tts_client import TTSClientError, TTSConfig, load_config, probe_voice_modes, synthesize_to_wav


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="豆包声音复刻模型 2.0 -> 本地 wav")
    parser.add_argument("--text", help="要合成的文本")
    parser.add_argument("--text-file", help="从文本文件读取内容", default=None)
    parser.add_argument("--voice", help="覆盖默认音色 ID", default=None)
    parser.add_argument("--out", help="输出 wav 路径", default=None)
    parser.add_argument("--app-id", help="覆盖 App ID", default=None)
    parser.add_argument("--access-key", help="覆盖 Access Key", default=None)
    parser.add_argument("--resource-id", help="覆盖 Resource ID", default=None)
    parser.add_argument("--url", help="覆盖 TTS 接口地址", default=None)
    parser.add_argument("--sample-rate", help="采样率，默认 24000", type=int, default=24000)
    parser.add_argument(
        "--voice-mode",
        help="指定音色字段写法，默认 speaker",
        choices=["speaker", "speaker_id", "voice_type", "speaker_map", "voice_type_map"],
        default="speaker",
    )
    parser.add_argument(
        "--probe-voice-modes",
        help="自动尝试多种音色字段写法",
        action="store_true",
    )
    parser.add_argument(
        "--no-subtitle",
        help="不请求字幕时间戳",
        action="store_true",
    )
    return parser


def _read_text(text: Optional[str], text_file: Optional[str]) -> str:
    if text and text.strip():
        return text.strip()
    if text_file:
        return Path(text_file).read_text(encoding="utf-8").strip()
    raise TTSClientError("请通过 --text 或 --text-file 提供要合成的文本")


def _default_output_path(base_dir: Path) -> Path:
    out_dir = base_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return out_dir / f"tts_{timestamp}.wav"


def main() -> int:
    args = build_parser().parse_args()
    base_dir = Path(__file__).resolve().parent.parent
    try:
        config = load_config(base_dir / ".env")
        config = TTSConfig(
            app_id=args.app_id or config.app_id,
            access_key=args.access_key or config.access_key,
            resource_id=args.resource_id or config.resource_id,
            voice_id=args.voice or config.voice_id,
            endpoint=args.url or config.endpoint,
        )
        text = _read_text(args.text, args.text_file)
        output_path = Path(args.out) if args.out else _default_output_path(base_dir)
        if args.probe_voice_modes:
            results = probe_voice_modes(
                text=text,
                output_dir=output_path if output_path.suffix == "" else output_path.parent,
                voice_id=config.voice_id,
                config=config,
                sample_rate=args.sample_rate,
                include_subtitle=not args.no_subtitle,
            )
            for item in results:
                if item["status"] == "ok":
                    print(
                        f"[OK] mode={item['voice_mode']} output={item['output_path']} "
                        f"log_id={item.get('log_id', '-')}"
                    )
                else:
                    print(f"[ERROR] mode={item['voice_mode']} {item['error']}")
            return 0 if any(item["status"] == "ok" for item in results) else 1

        result = synthesize_to_wav(
            text=text,
            output_path=output_path,
            voice_id=config.voice_id,
            config=config,
            sample_rate=args.sample_rate,
            include_subtitle=not args.no_subtitle,
            voice_mode=args.voice_mode,
        )
    except TTSClientError as exc:
        print(f"[ERROR] {exc}")
        return 1
    except FileNotFoundError as exc:
        print(f"[ERROR] 文件不存在: {exc}")
        return 1

    print(f"[OK] 输出文件: {result['output_path']}")
    if result.get("log_id"):
        print(f"[INFO] log_id: {result['log_id']}")
    if result.get("usage"):
        print(f"[INFO] usage: {result['usage']}")
    if result.get("subtitles"):
        print(f"[INFO] subtitle_events: {len(result['subtitles'])}")
    print(f"[INFO] voice_mode: {result['voice_mode']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
