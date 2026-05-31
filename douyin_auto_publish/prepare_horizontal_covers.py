import argparse
import sys
from pathlib import Path

from PIL import Image


DEFAULT_OUTPUT_WIDTH = 1440
DEFAULT_OUTPUT_HEIGHT = 1080


def safe_print(message: str) -> None:
    encoding = sys.stdout.encoding or "utf-8"
    print(message.encode(encoding, errors="replace").decode(encoding))


def build_horizontal_cover(
    source_path: Path,
    dest_path: Path,
    output_width: int,
    output_height: int,
) -> None:
    with Image.open(source_path) as image:
        image = image.convert("RGB")
        src_w, src_h = image.size

        target_ratio = output_width / output_height
        crop_h = min(src_h, int(round(src_w / target_ratio)))
        crop = image.crop((0, 0, src_w, crop_h))
        canvas = crop.resize((output_width, output_height), Image.Resampling.LANCZOS)

        dest_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(dest_path, format="PNG")


def iter_source_files(source_dir: Path):
    for path in sorted(source_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
            yield path


def main() -> int:
    parser = argparse.ArgumentParser(description="根据竖封面生成 4:3 横封面")
    parser.add_argument("--source-dir", required=True, help="竖封面目录")
    parser.add_argument("--output-dir", required=True, help="横封面输出目录")
    parser.add_argument("--width", type=int, default=DEFAULT_OUTPUT_WIDTH, help="输出宽度")
    parser.add_argument("--height", type=int, default=DEFAULT_OUTPUT_HEIGHT, help="输出高度")
    parser.add_argument("--suffix", default="_横封面", help="横封面文件名后缀")
    args = parser.parse_args()

    source_dir = Path(args.source_dir).resolve()
    output_dir = Path(args.output_dir).resolve()
    if not source_dir.exists():
        raise FileNotFoundError(f"source-dir 不存在: {source_dir}")

    count = 0
    for source_path in iter_source_files(source_dir):
        dest_name = f"{source_path.stem}{args.suffix}.png"
        dest_path = output_dir / dest_name
        build_horizontal_cover(source_path, dest_path, args.width, args.height)
        safe_print(f"已生成横封面: {dest_path}")
        count += 1

    if count == 0:
        raise RuntimeError("source-dir 中没有可处理的图片文件")

    safe_print(f"横封面生成完成，共 {count} 张")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
