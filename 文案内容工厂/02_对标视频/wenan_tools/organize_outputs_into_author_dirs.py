from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parent.parent
TOP_SKIP = {"wenan_tools", "__pycache__"}
KEEP_ROOT_SUFFIXES = {".md"}


def author_from_name(name: str):
    mark = "&zz"
    if mark not in name:
        return None
    tail = name.split(mark, 1)[1]
    tail = tail.replace("_16k_mono_doubao_segments", "")
    tail = tail.replace("_16k_mono_doubao", "")
    tail = tail.replace("_16k_mono", "")
    tail = tail.replace("_纯文案", "")
    for suffix in [".mp4", ".wav", ".json", ".srt", ".txt", ".md"]:
        if tail.endswith(suffix):
            tail = tail[: -len(suffix)]
    return tail.strip() or None


def should_move(path: Path):
    if not path.is_file():
        return False
    if path.suffix.lower() in KEEP_ROOT_SUFFIXES:
        return False
    return "&zz" in path.name


def process_product_dir(product_dir: Path):
    moved = 0
    for item in sorted(product_dir.iterdir()):
        if not should_move(item):
            continue
        author = author_from_name(item.name)
        if not author:
            continue
        target_dir = product_dir / author
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / item.name
        if target.exists():
            item.unlink()
            continue
        shutil.move(str(item), str(target))
        moved += 1
    return moved


def main():
    total = 0
    for product_dir in sorted(ROOT.iterdir()):
        if not product_dir.is_dir() or product_dir.name in TOP_SKIP or product_dir.name.startswith("."):
            continue
        moved = process_product_dir(product_dir)
        print(f"[product] {product_dir.name}: moved {moved}")
        total += moved
    print(f"[done] moved total {total}")


if __name__ == "__main__":
    main()
