import argparse
import json
import os
from pathlib import Path

import requests


API_URL_TEMPLATE = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks/{task_id}"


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


def main() -> None:
    parser = argparse.ArgumentParser(description="查询 Seedance 视频生成任务状态")
    parser.add_argument("task_id", help="创建任务接口返回的任务 ID")
    args = parser.parse_args()

    api_key = load_api_key()
    if not api_key:
        raise SystemExit("缺少 ARK_API_KEY，请先设置环境变量或 .env。")

    resp = requests.get(
        API_URL_TEMPLATE.format(task_id=args.task_id),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        timeout=120,
    )
    print("HTTP status:", resp.status_code)
    print("raw response:", resp.text)
    resp.raise_for_status()

    data = resp.json()
    print("parsed response:")
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
