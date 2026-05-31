import argparse
import json
import os
from pathlib import Path

import requests


API_URL = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks"
DEFAULT_MODEL = "doubao-seedance-2-0-260128"


def load_api_key() -> str | None:
    api_key = os.getenv("ARK_API_KEY")
    if api_key:
        return api_key

    env_path = Path(".env")
    if not env_path.exists():
        return None

    for line in env_path.read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("ARK_API_KEY"):
            continue
        _, value = line.split("=", 1)
        return value.strip().strip('"').strip("'")
    return None


def build_default_payload(prompt: str) -> dict:
    return {
        "model": DEFAULT_MODEL,
        "content": [
            {
                "type": "text",
                "text": prompt,
            }
        ],
        "resolution": "720p",
        "ratio": "16:9",
        "duration": 5,
        "generate_audio": False,
        "watermark": False,
    }


def load_payload(payload_file: str | None, prompt: str) -> dict:
    if payload_file:
        return json.loads(Path(payload_file).read_text(encoding="utf-8"))
    return build_default_payload(prompt)


def submit_task(payload: dict) -> requests.Response:
    api_key = load_api_key()
    if not api_key:
        raise SystemExit("缺少 ARK_API_KEY，请先设置环境变量。")

    return requests.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=120,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="提交火山方舟视频生成任务（POST /contents/generations/tasks）"
    )
    parser.add_argument(
        "--payload-file",
        help="自定义请求体 JSON 文件路径。未传时走默认文生视频请求。",
    )
    parser.add_argument(
        "--prompt",
        default="一只橘猫坐在窗边看雨，电影感，真实光影，镜头缓慢推进",
        help="默认文生视频提示词，仅在未传 --payload-file 时生效。",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="仅打印最终请求体，不实际调用接口。",
    )
    args = parser.parse_args()

    payload = load_payload(args.payload_file, args.prompt)
    print("request payload:")
    print(json.dumps(payload, ensure_ascii=False, indent=2))

    if args.dry_run:
        print("dry run only, request not sent")
        return

    resp = submit_task(payload)
    print("HTTP status:", resp.status_code)
    print("raw response:", resp.text)
    resp.raise_for_status()

    data = resp.json()
    print("task id:", data.get("id"))


if __name__ == "__main__":
    main()
