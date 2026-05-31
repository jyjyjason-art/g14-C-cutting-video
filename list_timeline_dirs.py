import pathlib

# 在草稿目录运行：python list_timeline_dirs.py
base = pathlib.Path("Timelines")
if not base.exists():
    print("Timelines 目录不存在")
else:
    for p in base.iterdir():
        if p.is_dir():
            print(p.name)
