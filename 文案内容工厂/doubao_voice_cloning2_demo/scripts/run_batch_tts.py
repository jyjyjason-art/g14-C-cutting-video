from __future__ import annotations

import argparse
from pathlib import Path

from tts_client import TTSClientError, TTSConfig, load_config, synthesize_to_wav


SUPPORTED_INPUT_SUFFIXES = {".txt", ".md"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="批量将 in 下文案转为 wav")
    parser.add_argument("--in-dir", default="in", help="输入目录，默认 ./in")
    parser.add_argument("--out-dir", default="out", help="输出目录，默认 ./out")
    parser.add_argument("--voice", default=None, help="覆盖默认音色 ID")
    parser.add_argument("--app-id", default=None, help="覆盖 App ID")
    parser.add_argument("--access-key", default=None, help="覆盖 Access Key")
    parser.add_argument("--resource-id", default=None, help="覆盖 Resource ID")
    parser.add_argument("--url", default=None, help="覆盖 TTS 接口地址")
    parser.add_argument("--sample-rate", type=int, default=24000, help="采样率，默认 24000")
    parser.add_argument("--overwrite", action="store_true", help="如输出已存在则覆盖")
    parser.add_argument("--no-subtitle", action="store_true", help="不请求字幕时间戳")
    return parser


def iter_input_files(in_dir: Path) -> list[Path]:
    files = [
        path
        for path in sorted(in_dir.iterdir())
        if path.is_file() and path.suffix.lower() in SUPPORTED_INPUT_SUFFIXES
    ]
    return files


def main() -> int:
    args = build_parser().parse_args()
    base_dir = Path(__file__).resolve().parent.parent
    in_dir = (base_dir / args.in_dir).resolve()
    out_dir = (base_dir / args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if not in_dir.exists():
        print(f"[ERROR] 输入目录不存在: {in_dir}")
        return 1

    files = iter_input_files(in_dir)
    if not files:
        print(f"[ERROR] 输入目录里没有 .txt 或 .md 文件: {in_dir}")
        return 1

    try:
        config = load_config(base_dir / ".env")
        config = TTSConfig(
            app_id=args.app_id or config.app_id,
            access_key=args.access_key or config.access_key,
            resource_id=args.resource_id or config.resource_id,
            voice_id=args.voice or config.voice_id,
            endpoint=args.url or config.endpoint,
        )
    except TTSClientError as exc:
        print(f"[ERROR] {exc}")
        return 1

    ok_count = 0
    fail_count = 0
    for src in files:
        text = src.read_text(encoding="utf-8").strip()
        if not text:
            print(f"[SKIP] 空文件: {src.name}")
            continue

        target = out_dir / f"{src.stem}.wav"
        if target.exists() and not args.overwrite:
            print(f"[SKIP] 已存在: {target.name}")
            continue

        try:
            result = synthesize_to_wav(
                text=text,
                output_path=target,
                voice_id=config.voice_id,
                config=config,
                sample_rate=args.sample_rate,
                include_subtitle=not args.no_subtitle,
                voice_mode="speaker",
            )
        except Exception as exc:
            fail_count += 1
            print(f"[ERROR] {src.name}: {exc}")
            continue

        ok_count += 1
        print(f"[OK] {src.name} -> {result['output_path']}")

    print(f"[INFO] 完成: success={ok_count}, failed={fail_count}")
    return 0 if ok_count > 0 and fail_count == 0 else 1 if ok_count == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
