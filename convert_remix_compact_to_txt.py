"""遍历 out 下的子目录，找到 remix_index_compact.json 并复制内容到同名 .txt。"""

from pathlib import Path


def convert_one(json_path: Path) -> None:
    txt_path = json_path.with_suffix(".txt")
    content = json_path.read_text(encoding="utf-8")
    txt_path.write_text(content, encoding="utf-8")
    print(f"[OK] {json_path} -> {txt_path}")


def main() -> None:
    base = Path("out")
    if not base.exists():
        print("out 目录不存在")
        return

    json_files = list(base.rglob("remix_index_compact.json"))
    if not json_files:
        print("未找到 remix_index_compact.json")
        return

    for jp in json_files:
        try:
            convert_one(jp)
        except Exception as exc:
            print(f"[ERR] 处理 {jp} 失败: {exc}")


if __name__ == "__main__":
    main()
