import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from organize_and_transcribe import load_creds, normalize, outputs, write_md
from scripts.asr_client import asr_one_wav, save_outputs
from scripts.utils import run_ffmpeg_extract_wav


def transcribe_one(video: Path, app_id: str, access_key: str, resource_id: str, retries: int):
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


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--retries", type=int, default=3)
    args = p.parse_args()

    folder = args.folder.resolve()
    videos = sorted(folder.glob("*.mp4"))
    if not videos:
        print(f"[info] no mp4 files in {folder}")
        return

    app_id, access_key, resource_id = load_creds()
    failures = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {
            ex.submit(transcribe_one, video, app_id, access_key, resource_id, args.retries): video
            for video in videos
        }
        for fut in as_completed(futures):
            video = futures[fut]
            try:
                fut.result()
            except Exception as exc:
                failures.append((video, exc))
                print(f"[failed] {video.name}: {exc}")
    if failures:
        print("[done] with failures")
    else:
        print("[done] all videos transcribed")


if __name__ == "__main__":
    main()
