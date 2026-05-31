from __future__ import annotations

import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from tts_client import TTSClientError, load_config, synthesize_to_wav


ROOT = Path(__file__).resolve().parent.parent


def parse_sections(path: Path) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"^##\s+(.+?)\n(.*?)(?=^##\s+|\Z)", re.M | re.S)
    items: list[tuple[str, str]] = []
    for title, body in pattern.findall(text):
        title = title.strip()
        if not title.startswith("文案") and not title.startswith("口播文案"):
            continue
        body = body.strip().replace("\r\n", "\n").replace("\r", "\n")
        if not body:
            continue
        merged = " ".join(line.strip() for line in body.splitlines() if line.strip())
        items.append((title, merged))
    return items


def iter_product_markdowns(library_dir: Path, exclude_name: str):
    for product_dir in sorted(library_dir.iterdir()):
        if not product_dir.is_dir():
            continue
        if product_dir.name == exclude_name:
            continue
        if product_dir.name in {"大码孕妈开头钩子"}:
            continue
        mds = sorted(product_dir.glob("*_成品文案.md"))
        if not mds:
            continue
        yield product_dir.name, mds[0]


def main() -> int:
    if len(sys.argv) not in {4, 5}:
        print(
            "usage: python scripts/generate_from_library.py <library_dir> <raw_output_dir> <exclude_product_name> [workers]"
        )
        return 1

    library_dir = Path(sys.argv[1])
    raw_output_dir = Path(sys.argv[2])
    exclude_name = sys.argv[3]
    workers = int(sys.argv[4]) if len(sys.argv) == 5 else 3

    try:
        config = load_config(ROOT / ".env")
        raw_output_dir.mkdir(parents=True, exist_ok=True)

        jobs = list(iter_product_markdowns(library_dir, exclude_name))
        if not jobs:
            raise TTSClientError("未找到可生成的商品文案")

        for product_name, md_path in jobs:
            sections = parse_sections(md_path)
            if not sections:
                print(f"[SKIP] {product_name}: no script sections")
                continue
            product_out = raw_output_dir / product_name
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
                    fut.result()
                    print(f"[OK] {out_path}")
    except Exception as exc:
        print(f"[ERROR] {exc}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
