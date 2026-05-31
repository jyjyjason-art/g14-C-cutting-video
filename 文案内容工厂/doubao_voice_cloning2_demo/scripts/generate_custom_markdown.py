from __future__ import annotations

import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from tts_client import TTSConfig, TTSClientError, load_config, synthesize_to_wav


ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "out"


def parse_sections(path: Path) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"^##\s+(.+?)\n(.*?)(?=^##\s+|\Z)", re.M | re.S)
    items: list[tuple[str, str]] = []
    for title, body in pattern.findall(text):
        title = title.strip()
        body = body.strip().replace("\r\n", "\n").replace("\r", "\n")
        if not title.startswith("口播文案") and not title.startswith("文案"):
            continue
        if not body:
            continue
        merged = " ".join(line.strip() for line in body.splitlines() if line.strip())
        items.append((title, merged))
    return items


def main() -> int:
    if len(sys.argv) not in {3, 4}:
        print("usage: python scripts/generate_custom_markdown.py <markdown_path> <product_name> [workers]")
        return 1

    md_path = Path(sys.argv[1])
    product_name = sys.argv[2]
    workers = int(sys.argv[3]) if len(sys.argv) == 4 else 3

    try:
        config = load_config(ROOT / ".env")
        sections = parse_sections(md_path)
        if not sections:
            raise TTSClientError(f"未在 {md_path} 中解析到口播文案")

        product_out = OUT_DIR / product_name
        product_out.mkdir(parents=True, exist_ok=True)

        with ThreadPoolExecutor(max_workers=workers) as ex:
            futures = {}
            for idx, (_, body) in enumerate(sections, start=1):
                out_path = product_out / f"{idx:02d}.wav"
                print(f"[INFO] generating {product_name} #{idx} -> {out_path}")
                futures[
                    ex.submit(
                        synthesize_to_wav,
                        text=body,
                        output_path=out_path,
                        voice_id=config.voice_id,
                        config=config,
                        sample_rate=24000,
                        include_subtitle=True,
                        voice_mode="speaker",
                    )
                ] = out_path
            for fut in as_completed(futures):
                out_path = futures[fut]
                result = fut.result()
                print(f"[OK] {result['output_path'] if isinstance(result, dict) else out_path}")
    except Exception as exc:
        print(f"[ERROR] {exc}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
