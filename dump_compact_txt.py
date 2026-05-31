import pathlib


def main():
    out_dir = pathlib.Path("out")
    targets = list(out_dir.rglob("remix_index_compact.json"))
    if not targets:
        print("No remix_index_compact.json found under out/")
        return

    for js in targets:
        try:
            txt = js.with_suffix(".txt")
            txt.write_text(js.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"Wrote {txt}")
        except Exception as e:
            print(f"Skip {js}: {e}")


if __name__ == "__main__":
    main()
