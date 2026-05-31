import json
from pathlib import Path
from typing import Any, Dict, List


def gather_clips(out_dir: Path) -> List[Dict[str, Any]]:
    videos: List[Dict[str, Any]] = []
    for clips_file in out_dir.rglob("*_clips.json"):
        try:
            data = json.loads(clips_file.read_text(encoding="utf-8"))
            stem = clips_file.stem.replace("_clips", "")
            videos.append(
                {
                    "stem": stem,
                    "origin": data.get("origin", ""),
                    "clips": data.get("clips", []),
                    "manifest": str(clips_file),
                }
            )
        except Exception as e:
            print(f"Skip {clips_file}: {e}")
    return videos


def write_compact(out_dir: Path, videos: List[Dict[str, Any]], target: Path):
    compact_clips: List[Dict[str, Any]] = []
    for v in videos:
        stem = v.get("stem", "")
        for c in v.get("clips", []):
            cid = c.get("clip_id") or c.get("id") or ""
            if not stem or not cid:
                continue
            uid = f"{stem}:{cid}"
            text = (c.get("text") or "")[:200]
            path = c.get("file") or str(Path("out") / stem / f"{cid}.mp4")

            dur = c.get("duration_s")
            if dur is None:
                dur = c.get("duration")
            if dur is None and c.get("end_s") is not None and c.get("start_s") is not None:
                dur = c["end_s"] - c["start_s"]
            if dur is None and c.get("end") is not None and c.get("start") is not None:
                dur = c["end"] - c["start"]

            label = c.get("label") or cid
            compact_clips.append(
                {
                    "uid": uid,
                    "label": label,
                    "text": text,
                    "duration_s": dur,
                    "path": path,
                    "source": stem,
                }
            )

    compact = {"clips": compact_clips}
    target.write_text(json.dumps(compact, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {target} (clips: {len(compact_clips)})")


def main():
    out_dir = Path("out")
    if not out_dir.exists():
        print("out/ not found")
        return
    videos = gather_clips(out_dir)
    if not videos:
        print("No *_clips.json found under out/")
        return

    # 仅输出品类级精简版（每个顶层目录生成一份 compact）
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for v in videos:
        manifest = v.get("manifest", "")
        try:
            rel = Path(manifest).relative_to(out_dir)
            category = rel.parts[0]  # 顶层品类目录名
        except Exception:
            category = "misc"
        groups.setdefault(category, []).append(v)

    for cat, vids in groups.items():
        cat_dir = out_dir / cat
        cat_dir.mkdir(parents=True, exist_ok=True)
        write_compact(out_dir, vids, cat_dir / "remix_index_compact.json")


if __name__ == "__main__":
    main()
