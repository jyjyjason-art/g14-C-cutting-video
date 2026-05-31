import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from organize_and_transcribe import (
    INNER_SKIP,
    MARK,
    TOP_SKIP,
    load_creds,
    normalize,
    outputs,
    write_md,
)

from scripts.asr_client import asr_one_wav, save_outputs
from scripts.utils import run_ffmpeg_extract_wav


def iter_product_dirs(target_dir: Path):
    for p in sorted(target_dir.iterdir()):
        if p.is_dir() and p.name not in TOP_SKIP and not p.name.startswith("."):
            yield p


def iter_author_videos(product_dir: Path):
    for d in sorted(product_dir.iterdir()):
        if d.is_dir() and d.name not in INNER_SKIP and not d.name.startswith("."):
            for v in sorted(d.glob("*.mp4")):
                yield v


def author_name(name: str):
    if MARK not in name:
        return None
    x = name.split(MARK, 1)[1].strip()
    return x[:-4].strip() if x.lower().endswith(".mp4") else x or None


def organize_product_dir(product_dir: Path):
    for item in sorted(product_dir.iterdir()):
        if not item.is_file() or item.suffix.lower() != ".mp4":
            continue
        author = author_name(item.name)
        if not author:
            print(f"[skip] author not found: {item}")
            continue
        out_dir = product_dir / author
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / item.name
        if out.exists():
            print(f"[reuse] archived: {out}")
            continue
        item.rename(out)
        print(f"[archive] {out}")


def transcribe_with_retry(video: Path, app_id: str, access_key: str, resource_id: str, retries: int):
    wav, js, srt, md = outputs(video)
    if not wav.exists():
        print(f"[audio] extract: {video.name}")
        run_ffmpeg_extract_wav(video, wav, sample_rate=16000, channels=1, sample_width=2)
    else:
        print(f"[reuse] wav: {wav.name}")

    utterances = None
    if js.exists() and srt.exists():
        print(f"[reuse] asr: {js.name}")
        utterances = normalize(json.loads(js.read_text(encoding="utf-8")))
    else:
        last_err = None
        for attempt in range(1, retries + 2):
            try:
                print(f"[asr] upload {attempt}/{retries + 1}: {wav.name}")
                utterances = normalize(asr_one_wav(wav, app_id, access_key, resource_id))
                save_outputs(wav, utterances)
                break
            except Exception as exc:
                last_err = exc
                print(f"[retry] {video.name}: {exc}")
                time.sleep(min(attempt * 2, 8))
        if utterances is None:
            raise RuntimeError(str(last_err))

    if not md.exists():
        write_md(md, utterances)
        print(f"[output] md: {md.name}")
    else:
        print(f"[reuse] md: {md.name}")


def parse_args():
    p = argparse.ArgumentParser(description="Transcribe missing benchmark videos with retry.")
    p.add_argument("--target-dir", type=Path, default=Path(__file__).resolve().parent.parent)
    p.add_argument("--retries", type=int, default=3)
    p.add_argument("--workers", type=int, default=3)
    return p.parse_args()


def main():
    args = parse_args()
    target = args.target_dir.resolve()
    app_id, access_key, resource_id = load_creds()
    failures = []
    for product_dir in iter_product_dirs(target):
        print(f"[product] {product_dir}")
        organize_product_dir(product_dir)
        videos = list(iter_author_videos(product_dir))
        print(f"[product] videos: {len(videos)}")
        pending = []
        for video in videos:
            wav, js, srt, md = outputs(video)
            if wav.exists() and js.exists() and srt.exists() and md.exists():
                print(f"[reuse] complete: {video.name}")
                continue
            pending.append(video)
        if not pending:
            continue
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futures = {
                ex.submit(
                    transcribe_with_retry,
                    video,
                    app_id,
                    access_key,
                    resource_id,
                    args.retries,
                ): video
                for video in pending
            }
            for fut in as_completed(futures):
                video = futures[fut]
                try:
                    fut.result()
                except Exception as exc:
                    failures.append((str(video), str(exc)))
                    print(f"[failed] {video}: {exc}")
    if failures:
        print("[done] with failures")
        for video, err in failures:
            print(f"[failed] {video} -> {err}")
    else:
        print("[done] all videos transcribed")


if __name__ == "__main__":
    main()
