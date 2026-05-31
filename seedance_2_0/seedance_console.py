import json
import os
import threading
import time
import mimetypes
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse, unquote
from uuid import uuid4
from email.parser import BytesParser
from email.policy import default

import boto3
import requests
from botocore.client import Config


BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
DATA_DIR = BASE_DIR / "data"
TASKS_FILE = DATA_DIR / "tasks.json"
SETTINGS_FILE = DATA_DIR / "settings.json"
DOWNLOAD_DIR = Path.cwd() / "outputs" / "seedance_downloads"
UPLOADS_DIR = BASE_DIR / "uploads"
API_URL = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks"
API_URL_TEMPLATE = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks/{task_id}"
DEFAULT_MODEL = "doubao-seedance-2-0-260128"
MODEL_OPTIONS = [
    {"id": "doubao-seedance-2-0-260128", "label": "Doubao-Seedance-2.0"},
    {"id": "doubao-seedance-1-5-pro-251215", "label": "Doubao-Seedance-1.5-pro"},
]
DEFAULT_PORT = 8765
AUTO_REFRESH_SECONDS = 30
TERMINAL_STATUSES = {"succeeded", "failed", "expired", "cancelled"}
LOCK = threading.Lock()
_TOS_CLIENT = None


def load_env_value(name: str) -> str | None:
    value = os.getenv(name)
    if value:
        return value
    candidate_paths = [BASE_DIR / ".env", Path.cwd() / ".env"]
    seen = set()
    for env_path in candidate_paths:
        if env_path in seen or not env_path.exists():
            continue
        seen.add(env_path)
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if not line.strip().startswith(name):
                continue
            _, value = line.split("=", 1)
            return value.strip().strip('"').strip("'")
    return None


def load_api_key() -> str | None:
    return load_env_value("ARK_API_KEY")


def load_tos_config() -> dict | None:
    bucket = load_env_value("TOS_BUCKET")
    region = load_env_value("TOS_REGION")
    endpoint = load_env_value("TOS_ENDPOINT")
    access_key = load_env_value("TOS_ACCESS_KEY")
    secret_key = load_env_value("TOS_SECRET_KEY")
    if not all([bucket, region, endpoint, access_key, secret_key]):
        return None
    return {
        "bucket": bucket,
        "region": region,
        "endpoint": endpoint.rstrip("/"),
        "s3_endpoint": endpoint.rstrip("/").replace("://tos-", "://tos-s3-"),
        "access_key": access_key,
        "secret_key": secret_key,
    }


def get_tos_client():
    global _TOS_CLIENT
    if _TOS_CLIENT is not None:
        return _TOS_CLIENT
    cfg = load_tos_config()
    if not cfg:
        raise RuntimeError("缺少 TOS 配置。")
    _TOS_CLIENT = boto3.client(
        "s3",
        endpoint_url=cfg["s3_endpoint"],
        region_name=cfg["region"],
        aws_access_key_id=cfg["access_key"],
        aws_secret_access_key=cfg["secret_key"],
        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
    )
    return _TOS_CLIENT


def load_tasks() -> dict:
    if not TASKS_FILE.exists():
        return {"tasks": []}
    return json.loads(TASKS_FILE.read_text(encoding="utf-8"))


def save_tasks(data: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    TASKS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_settings() -> dict:
    defaults = {
        "price_per_million_tokens": None,
        "currency": "CNY",
        "price_note": "可填写你实际采购或结算口径的每百万 token 单价，用于估算单条视频成本。",
    }
    if not SETTINGS_FILE.exists():
        return defaults
    data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    return {**defaults, **data}


def save_settings(data: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def now_ts() -> int:
    return int(time.time())


def sanitize_filename(name: str) -> str:
    keep = []
    for ch in name:
        if ch.isalnum() or ch in {".", "-", "_"}:
            keep.append(ch)
        else:
            keep.append("_")
    cleaned = "".join(keep).strip("._")
    return cleaned or "upload.bin"


def save_uploaded_file_local(filename: str, content: bytes) -> dict:
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = sanitize_filename(filename)
    target = UPLOADS_DIR / safe_name
    if target.exists():
        stem = target.stem
        suffix = target.suffix
        target = UPLOADS_DIR / f"{stem}_{uuid4().hex[:8]}{suffix}"
    target.write_bytes(content)
    return {
        "filename": target.name,
        "path": str(target),
        "url": f"http://127.0.0.1:{DEFAULT_PORT}/uploads/{target.name}",
        "size": len(content),
        "storage": "local",
    }


def build_tos_object_key(filename: str) -> str:
    safe_name = sanitize_filename(filename)
    return f"seedance_uploads/{time.strftime('%Y%m%d')}/{uuid4().hex[:8]}_{safe_name}"


def save_uploaded_file_tos(filename: str, content: bytes) -> dict:
    cfg = load_tos_config()
    if not cfg:
        raise RuntimeError("缺少 TOS 配置。")
    object_key = build_tos_object_key(filename)
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    client = get_tos_client()
    client.put_object(
        Bucket=cfg["bucket"],
        Key=object_key,
        Body=content,
        ContentType=content_type,
    )
    public_url = f"{cfg['endpoint'].replace('://', '://' + cfg['bucket'] + '.')}/{quote(object_key)}"
    presigned_url = client.generate_presigned_url(
        "get_object",
        Params={"Bucket": cfg["bucket"], "Key": object_key},
        ExpiresIn=3600,
    )
    return {
        "filename": Path(object_key).name,
        "key": object_key,
        "url": presigned_url,
        "public_url": public_url,
        "size": len(content),
        "storage": "tos",
        "bucket": cfg["bucket"],
    }


def save_uploaded_file(filename: str, content: bytes) -> dict:
    if load_tos_config():
        return save_uploaded_file_tos(filename, content)
    return save_uploaded_file_local(filename, content)


def submit_first_last_frame_job(
    *,
    first_frame_path: str,
    last_frame_path: str,
    prompt: str,
    resolution: str,
    ratio: str,
    duration: int,
    generate_audio: bool,
    seed: int,
    watermark: bool,
) -> dict:
    first_path = Path(first_frame_path).expanduser().resolve()
    last_path = Path(last_frame_path).expanduser().resolve()
    if not first_path.exists() or not first_path.is_file():
        raise FileNotFoundError(f"鎵句笉鍒伴甯х粯鍍? {first_frame_path}")
    if not last_path.exists() or not last_path.is_file():
        raise FileNotFoundError(f"鎵句笉鍒板熬甯х粯鍍? {last_frame_path}")

    first_uploaded = save_uploaded_file(first_path.name, first_path.read_bytes())
    last_uploaded = save_uploaded_file(last_path.name, last_path.read_bytes())

    options = {
        "input_mode": "first_last_frame",
        "model": DEFAULT_MODEL,
        "resolution": resolution,
        "ratio": ratio,
        "duration": int(duration),
        "generate_audio": bool(generate_audio),
        "seed": int(seed),
        "watermark": bool(watermark),
    }
    media = {
        "first_frame_url": first_uploaded["url"],
        "last_frame_url": last_uploaded["url"],
    }

    payload = default_payload(prompt=prompt, options=options, media=media)
    created = submit_generation(payload)
    task_id = created.get("id") or created.get("task_id")
    if not task_id:
        raise RuntimeError(f"鍒涘缓 Seedance 浠诲姟杩斿洖缂哄皯 task_id: {created}")

    started = time.time()
    while True:
        result = query_generation(task_id)
        status = result.get("status", "")
        if status == "succeeded":
            content = result.get("content") or {}
            video_url = content.get("video_url")
            if not video_url:
                raise RuntimeError(f"Seedance 浠诲姟鎴愬姛浣嗘病鏈夎繑鍥?video_url: {result}")
            downloaded_path = download_file(video_url, f"{task_id}.mp4")
            return {
                "status": "succeeded",
                "task_id": task_id,
                "video_url": video_url,
                "downloaded_path": downloaded_path,
                "first_frame_url": first_uploaded["url"],
                "last_frame_url": last_uploaded["url"],
                "result": result,
            }
        if status == "failed":
            raise RuntimeError((result.get("error") or "Seedance 浠诲姟澶辫触"))
        if time.time() - started > 900:
            raise TimeoutError(f"Seedance 浠诲姟瓒呮椂, task_id={task_id}, last_status={status or 'unknown'}")
        time.sleep(5)


def upload_path_from_url(url: str) -> Path:
    parsed = urlparse(url)
    if parsed.path.startswith("/uploads/"):
        return UPLOADS_DIR / Path(unquote(parsed.path.removeprefix("/uploads/"))).name
    raise ValueError("不是当前服务托管的上传文件。")


def tos_object_key_from_url(url: str) -> str:
    cfg = load_tos_config()
    if not cfg:
        raise ValueError("缺少 TOS 配置。")
    parsed = urlparse(url)
    expected_hosts = {
        f"{cfg['bucket']}.{urlparse(cfg['endpoint']).netloc}",
        f"{cfg['bucket']}.{urlparse(cfg['s3_endpoint']).netloc}",
    }
    if parsed.netloc not in expected_hosts:
        raise ValueError("不是当前 TOS 桶托管的上传文件。")
    object_key = unquote(parsed.path.lstrip("/")).strip()
    if not object_key:
        raise ValueError("无法从 URL 中解析对象 Key。")
    return object_key


def delete_uploaded_file(url: str) -> None:
    if url.startswith(f"http://127.0.0.1:{DEFAULT_PORT}/uploads/"):
        file_path = upload_path_from_url(url)
        if file_path.exists():
            file_path.unlink()
        return
    cfg = load_tos_config()
    if cfg:
        expected_hosts = {
            f"{cfg['bucket']}.{urlparse(cfg['endpoint']).netloc}",
            f"{cfg['bucket']}.{urlparse(cfg['s3_endpoint']).netloc}",
        }
        if urlparse(url).netloc in expected_hosts:
            object_key = tos_object_key_from_url(url)
            get_tos_client().delete_object(Bucket=cfg["bucket"], Key=object_key)
            return
    raise ValueError("不支持删除该上传文件 URL。")


def parse_multipart_upload(headers, raw: bytes) -> tuple[str, bytes]:
    content_type = headers.get("Content-Type", "")
    if "multipart/form-data" not in content_type:
        raise ValueError("上传请求必须使用 multipart/form-data。")
    parser = BytesParser(policy=default)
    message = parser.parsebytes(
        f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + raw
    )
    for part in message.iter_parts():
        disposition = part.get("Content-Disposition", "")
        if "name=\"file\"" not in disposition:
            continue
        filename = part.get_filename()
        if not filename:
            raise ValueError("上传文件缺少文件名。")
        content = part.get_payload(decode=True) or b""
        return filename, content
    raise ValueError("未找到 file 字段。")


def split_multiline_urls(value: str | list | None) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [line.strip() for line in str(value).splitlines() if line.strip()]


def build_content(prompt: str, mode: str, media: dict | None = None) -> list[dict]:
    media = media or {}
    content: list[dict] = []
    prompt = (prompt or "").strip()
    if prompt:
        content.append({"type": "text", "text": prompt})

    first_frame_url = (media.get("first_frame_url") or "").strip()
    last_frame_url = (media.get("last_frame_url") or "").strip()
    reference_images = split_multiline_urls(media.get("reference_images"))
    reference_videos = split_multiline_urls(media.get("reference_videos"))
    reference_audios = split_multiline_urls(media.get("reference_audios"))

    if mode == "text":
        if not content:
            raise ValueError("文生视频模式至少需要填写提示词。")
        return content

    if mode == "first_frame":
        if not first_frame_url:
            raise ValueError("首帧模式需要 first_frame_url。")
        content.append(
            {
                "type": "image_url",
                "role": "first_frame",
                "image_url": {"url": first_frame_url},
            }
        )
        return content

    if mode == "first_last_frame":
        if not first_frame_url or not last_frame_url:
            raise ValueError("首尾帧模式需要 first_frame_url 和 last_frame_url。")
        content.extend(
            [
                {
                    "type": "image_url",
                    "role": "first_frame",
                    "image_url": {"url": first_frame_url},
                },
                {
                    "type": "image_url",
                    "role": "last_frame",
                    "image_url": {"url": last_frame_url},
                },
            ]
        )
        return content

    if mode == "reference":
        for url in reference_images:
            content.append(
                {
                    "type": "image_url",
                    "role": "reference_image",
                    "image_url": {"url": url},
                }
            )
        for url in reference_videos:
            content.append(
                {
                    "type": "video_url",
                    "role": "reference_video",
                    "video_url": {"url": url},
                }
            )
        for url in reference_audios:
            content.append(
                {
                    "type": "audio_url",
                    "role": "reference_audio",
                    "audio_url": {"url": url},
                }
            )
        if not (reference_images or reference_videos or reference_audios):
            raise ValueError("参考模式至少需要一条参考图片、参考视频或参考音频。")
        if reference_audios and not (reference_images or reference_videos):
            raise ValueError("参考音频不能单独使用，至少还需要一条参考图片或参考视频。")
        return content

    raise ValueError(f"不支持的输入模式: {mode}")


def default_payload(prompt: str, options: dict | None = None, media: dict | None = None) -> dict:
    options = options or {}
    mode = options.get("input_mode") or "text"
    return {
        "model": options.get("model") or DEFAULT_MODEL,
        "content": build_content(prompt, mode, media),
        "resolution": options.get("resolution") or "720p",
        "ratio": options.get("ratio") or "16:9",
        "duration": int(options.get("duration") or 5),
        "generate_audio": bool(options.get("generate_audio", False)),
        "watermark": bool(options.get("watermark", False)),
        "return_last_frame": bool(options.get("return_last_frame", False)),
    }


def submit_generation(payload: dict) -> dict:
    api_key = load_api_key()
    if not api_key:
        raise RuntimeError("缺少 ARK_API_KEY，请先在环境变量或根目录 .env 中配置。")

    resp = requests.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=180,
    )
    if not resp.ok:
        raise RuntimeError(resp.text)
    return resp.json()


def query_generation(task_id: str) -> dict:
    api_key = load_api_key()
    if not api_key:
        raise RuntimeError("缺少 ARK_API_KEY，请先在环境变量或根目录 .env 中配置。")

    resp = requests.get(
        API_URL_TEMPLATE.format(task_id=task_id),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        timeout=180,
    )
    if not resp.ok:
        raise RuntimeError(resp.text)
    return resp.json()


def infer_filename(url: str, fallback_name: str) -> str:
    parsed = urlparse(url)
    name = Path(parsed.path).name
    return name or fallback_name


def download_file(url: str, fallback_name: str) -> str:
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DOWNLOAD_DIR / infer_filename(url, fallback_name)
    with requests.get(url, stream=True, timeout=300) as resp:
        resp.raise_for_status()
        with out_path.open("wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
    return str(out_path)


def serialize_task(task: dict) -> dict:
    result = dict(task)
    usage = (task.get("result") or {}).get("usage") or {}
    total_tokens = usage.get("total_tokens")
    settings = load_settings()
    unit_price = settings.get("price_per_million_tokens")
    result["usage_total_tokens"] = total_tokens
    result["estimated_cost"] = None
    if total_tokens is not None and unit_price not in (None, ""):
        try:
            result["estimated_cost"] = round(float(total_tokens) / 1_000_000 * float(unit_price), 6)
        except (TypeError, ValueError):
            result["estimated_cost"] = None
    result["has_video_url"] = bool((task.get("result") or {}).get("content", {}).get("video_url"))
    return result


def refresh_task_record(task: dict) -> dict:
    result = query_generation(task["remote_task_id"])
    task["status"] = result.get("status", task.get("status"))
    task["result"] = result
    task["updated_at"] = now_ts()
    task["error"] = None
    return task


def auto_refresh_loop() -> None:
    while True:
        time.sleep(AUTO_REFRESH_SECONDS)
        with LOCK:
            data = load_tasks()
            dirty = False
            for task in data["tasks"]:
                if task.get("remote_task_id") and task.get("status") not in TERMINAL_STATUSES:
                    try:
                        refresh_task_record(task)
                        dirty = True
                    except Exception as exc:
                        task["error"] = str(exc)
                        task["updated_at"] = now_ts()
                        dirty = True
            if dirty:
                save_tasks(data)


class SeedanceConsoleHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def log_message(self, format: str, *args) -> None:
        return

    def _send_json(self, payload: dict | list, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8"))

    def _read_raw_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length) if length else b""

    def _send_file(self, file_path: Path) -> None:
        if not file_path.exists() or not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        body = file_path.read_bytes()
        content_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/uploads/"):
            relative = unquote(parsed.path.removeprefix("/uploads/")).strip("/")
            file_path = UPLOADS_DIR / Path(relative).name
            self._send_file(file_path)
            return

        if parsed.path == "/api/tasks":
            with LOCK:
                data = load_tasks()
                self._send_json({"tasks": [serialize_task(task) for task in data["tasks"]]})
            return

        if parsed.path == "/api/config":
            settings = load_settings()
            self._send_json(
                {
                    "default_model": DEFAULT_MODEL,
                    "model_options": MODEL_OPTIONS,
                    "api_key_configured": bool(load_api_key()),
                    "tos_configured": bool(load_tos_config()),
                    "download_dir": str(DOWNLOAD_DIR),
                    "settings": settings,
                }
            )
            return

        if parsed.path == "/api/settings":
            self._send_json(load_settings())
            return

        if parsed.path == "/api/upload/delete":
            self._send_json({"error": "use POST"}, status=405)
            return

        if parsed.path == "/api/download":
            query = parse_qs(parsed.query)
            task_id = query.get("task_id", [""])[0]
            if not task_id:
                self._send_json({"error": "missing task_id"}, status=400)
                return
            with LOCK:
                data = load_tasks()
                task = next((item for item in data["tasks"] if item["id"] == task_id), None)
                if not task:
                    self._send_json({"error": "task not found"}, status=404)
                    return
                try:
                    content = (task.get("result") or {}).get("content", {})
                    video_url = content.get("video_url")
                    if not video_url:
                        raise RuntimeError("当前任务还没有返回 video_url。")
                    task["downloaded_video_path"] = download_file(video_url, f"{task['remote_task_id']}.mp4")
                    last_frame_url = content.get("last_frame_url")
                    if last_frame_url:
                        task["downloaded_last_frame_path"] = download_file(
                            last_frame_url,
                            f"{task['remote_task_id']}_last_frame.png",
                        )
                    task["updated_at"] = now_ts()
                    save_tasks(data)
                    self._send_json({"task": serialize_task(task)})
                except Exception as exc:
                    self._send_json({"error": str(exc)}, status=500)
            return

        super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/upload":
            try:
                raw = self._read_raw_body()
                filename, content = parse_multipart_upload(self.headers, raw)
                result = save_uploaded_file(filename, content)
                self._send_json(result, status=201)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/upload/delete":
            try:
                body = self._read_json()
                url = (body.get("url") or "").strip()
                if not url:
                    raise ValueError("缺少 url。")
                delete_uploaded_file(url)
                self._send_json({"ok": True})
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/comfy/seedance/first-last-frame":
            try:
                body = self._read_json()
                result = submit_first_last_frame_job(
                    first_frame_path=(body.get("first_frame_path") or "").strip(),
                    last_frame_path=(body.get("last_frame_path") or "").strip(),
                    prompt=(body.get("prompt") or "").strip(),
                    resolution=(body.get("resolution") or "480p").strip() or "480p",
                    ratio=(body.get("ratio") or "9:16").strip() or "9:16",
                    duration=int(body.get("duration") or 4),
                    generate_audio=bool(body.get("generate_audio", False)),
                    seed=int(body.get("seed") or 0),
                    watermark=bool(body.get("watermark", False)),
                )
                self._send_json(result, status=201)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/tasks":
            body = self._read_json()
            drafts = body.get("drafts") or []
            if not drafts:
                self._send_json({"error": "drafts is required"}, status=400)
                return

            created = []
            with LOCK:
                data = load_tasks()
                for draft in drafts:
                    prompt = (draft.get("prompt") or "").strip()
                    options = draft.get("options") or {}
                    media = draft.get("media") or {}
                    try:
                        payload = draft.get("payload") or default_payload(prompt, options, media)
                    except Exception as exc:
                        local_id = str(uuid4())
                        task_record = {
                            "id": local_id,
                            "name": draft.get("name") or prompt[:40] or "未命名任务",
                            "prompt": prompt,
                            "payload": None,
                            "status": "failed",
                            "created_at": now_ts(),
                            "updated_at": now_ts(),
                            "remote_task_id": None,
                            "result": None,
                            "error": str(exc),
                            "downloaded_video_path": None,
                            "downloaded_last_frame_path": None,
                        }
                        data["tasks"].insert(0, task_record)
                        created.append(serialize_task(task_record))
                        continue
                    local_id = str(uuid4())
                    task_record = {
                        "id": local_id,
                        "name": draft.get("name") or prompt[:40] or "未命名任务",
                        "prompt": prompt,
                        "payload": payload,
                        "status": "submitting",
                        "created_at": now_ts(),
                        "updated_at": now_ts(),
                        "remote_task_id": None,
                        "result": None,
                        "error": None,
                        "downloaded_video_path": None,
                        "downloaded_last_frame_path": None,
                    }
                    try:
                        resp = submit_generation(payload)
                        task_record["remote_task_id"] = resp.get("id")
                        task_record["status"] = "queued"
                        if task_record["remote_task_id"]:
                            refresh_task_record(task_record)
                    except Exception as exc:
                        task_record["status"] = "failed"
                        task_record["error"] = str(exc)
                    data["tasks"].insert(0, task_record)
                    created.append(serialize_task(task_record))
                save_tasks(data)
            self._send_json({"tasks": created}, status=201)
            return

        if parsed.path == "/api/settings":
            body = self._read_json()
            settings = load_settings()
            price = body.get("price_per_million_tokens")
            settings["price_per_million_tokens"] = None if price in ("", None) else float(price)
            settings["currency"] = body.get("currency") or settings.get("currency") or "CNY"
            note = body.get("price_note")
            if note is not None:
                settings["price_note"] = note
            with LOCK:
                save_settings(settings)
            self._send_json(settings)
            return

        if parsed.path == "/api/tasks/refresh":
            body = self._read_json()
            task_ids = body.get("task_ids") or []
            with LOCK:
                data = load_tasks()
                refreshed = []
                for task in data["tasks"]:
                    if task_ids and task["id"] not in task_ids:
                        continue
                    if not task.get("remote_task_id"):
                        continue
                    try:
                        refresh_task_record(task)
                    except Exception as exc:
                        task["error"] = str(exc)
                        task["updated_at"] = now_ts()
                    refreshed.append(serialize_task(task))
                save_tasks(data)
            self._send_json({"tasks": refreshed})
            return

        if parsed.path == "/api/tasks/delete":
            body = self._read_json()
            task_ids = set(body.get("task_ids") or [])
            with LOCK:
                data = load_tasks()
                data["tasks"] = [task for task in data["tasks"] if task["id"] not in task_ids]
                save_tasks(data)
            self._send_json({"ok": True})
            return

        self._send_json({"error": "not found"}, status=404)


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    WEB_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    if not TASKS_FILE.exists():
        save_tasks({"tasks": []})
    if not SETTINGS_FILE.exists():
        save_settings(load_settings())

    threading.Thread(target=auto_refresh_loop, daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", DEFAULT_PORT), SeedanceConsoleHandler)
    print(f"Seedance console running at http://127.0.0.1:{DEFAULT_PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
