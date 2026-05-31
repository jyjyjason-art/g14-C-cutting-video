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
        items.append((title, " ".join(line.strip() for line in body.splitlines() if line.strip())))
    return items


def synthesize_markdown(md_path: Path, product_name: str, config: TTSConfig, workers: int = 3) -> None:
    product_out = OUT_DIR / product_name
    product_out.mkdir(parents=True, exist_ok=True)
    sections = parse_sections(md_path)
    if not sections:
        raise TTSClientError(f"未在 {md_path} 中解析到口播文案")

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
            result = fut.result()
            print(f"[OK] {result['output_path']}")


def main() -> int:
    config = load_config(ROOT / ".env")
    workers = 3
    targets = [
        (
            Path(r"C:\cutting video\文案内容工厂\10_文案生成库（按照规则生成好的文案库）\孕妇冰丝安全裤\孕妇冰丝安全裤_成品文案.md"),
            "孕妇冰丝安全裤",
        ),
        (
            Path(r"C:\cutting video\文案内容工厂\10_文案生成库（按照规则生成好的文案库）\冰丝孕妇五分鲨鱼裤\冰丝孕妇五分鲨鱼裤_成品文案.md"),
            "冰丝孕妇五分鲨鱼裤",
        ),
    ]

    try:
        for md_path, product_name in targets:
            synthesize_markdown(md_path, product_name, config, workers=workers)
    except Exception as exc:
        print(f"[ERROR] {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
