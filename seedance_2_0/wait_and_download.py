import argparse
import json
import os
import time
from pathlib import Path
from urllib.parse import urlparse

import requests


API_URL_TEMPLATE = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks/{task_id}"
TERMINAL_STATUSES = {"succeeded", "failed", "expired", "cancelled"}


def load_api_key() -> str | None:
    api_key = os.getenv("ARK_API_KEY")
    if api_key:
        return api_key

    env_path = Path(__file__).resolve().parents[1] / ".env"
    if not env_path.exists():
        return None

    for line in env_path.read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("ARK_API_KEY"):
            continue
        _, value = line.split("=", 1)
        return value.strip().strip('"').strip("'")
    return None


def query_task(task_id: str, api_key: str) -> dict:
    resp = requests.get(
        API_URL_TEMPLATE.format(task_id=task_id),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()


def infer_filename(url: str, fallback_name: str) -> str:
    parsed = urlparse(url)
    name = Path(parsed.path).name
    return name or fallback_name


def download_file(url: str, out_dir: Path, fallback_name: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = infer_filename(url, fallback_name)
    out_path = out_dir / filename

    with requests.get(url, stream=True, timeout=300) as resp:
        resp.raise_for_status()
        with out_path.open("wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="轮询 Seedance 任务并自动下载结果视频")
    parser.add_argument("task_id", help="创建任务接口返回的任务 ID")
    parser.add_argument(
        "--interval",
        type=int,
        default=20,
        help="轮询间隔秒数，默认 20 秒",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=3600,
        help="总等待超时秒数，默认 3600 秒",
    )
    parser.add_argument(
        "--out-dir",
        default="outputs/seedance_downloads",
        help="下载输出目录，默认 outputs/seedance_downloads",
    )
    args = parser.parse_args()

    api_key = load_api_key()
    if not api_key:
        raise SystemExit("缺少 ARK_API_KEY，请先设置环境变量或 .env。")

    out_dir = Path(args.out_dir)
    deadline = time.time() + args.timeout

    while True:
        data = query_task(args.task_id, api_key)
        status = data.get("status")
        print(json.dumps(data, ensure_ascii=False, indent=2))

        if status in TERMINAL_STATUSES:
            if status != "succeeded":
                raise SystemExit(f"任务结束但未成功，status={status}")

            content = data.get("content") or {}
            video_url = content.get("video_url")
            last_frame_url = content.get("last_frame_url")

            if not video_url:
                raise SystemExit("任务已成功，但返回中没有 content.video_url")

            video_path = download_file(video_url, out_dir, f"{args.task_id}.mp4")
            print(f"video saved: {video_path}")

            if last_frame_url:
                image_path = download_file(
                    last_frame_url,
                    out_dir,
                    f"{args.task_id}_last_frame.png",
                )
                print(f"last frame saved: {image_path}")
            return

        if time.time() >= deadline:
            raise SystemExit("等待超时，任务仍未结束。")

        time.sleep(args.interval)


if __name__ == "__main__":
    main()
