"""
豆包声音复刻模型 2.0 最小客户端。

当前实现使用官方 HTTP Chunked/SSE 单向流式 V3 接口：
https://openspeech.bytedance.com/api/v3/tts/unidirectional
"""

from __future__ import annotations

import base64
import json
import os
import ssl
import uuid
from dataclasses import dataclass
from http.client import HTTPSConnection, HTTPResponse
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence


DEFAULT_TTS_URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"


class TTSClientError(RuntimeError):
    """Raised when the remote TTS service returns an error or invalid payload."""


@dataclass
class TTSConfig:
    app_id: str
    access_key: str
    resource_id: str
    voice_id: str
    endpoint: str = DEFAULT_TTS_URL


def _sanitize_env(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        value = value[1:-1]
    return value.strip()


def load_env_file(env_path: Path) -> None:
    """Load a simple KEY=VALUE .env file without overriding existing env vars."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = _sanitize_env(value)
        if key and value is not None and key not in os.environ:
            os.environ[key] = value


def load_config(env_path: Optional[Path] = None) -> TTSConfig:
    if env_path is None:
        env_path = Path(__file__).resolve().parent.parent / ".env"
    load_env_file(env_path)

    app_id = _sanitize_env(os.getenv("DOUBAO_TTS_APP_ID"))
    access_key = _sanitize_env(os.getenv("DOUBAO_TTS_ACCESS_KEY"))
    resource_id = _sanitize_env(os.getenv("DOUBAO_TTS_RESOURCE_ID"))
    voice_id = _sanitize_env(os.getenv("DOUBAO_TTS_VOICE_ID"))
    endpoint = _sanitize_env(os.getenv("DOUBAO_TTS_URL")) or DEFAULT_TTS_URL

    missing = [
        name
        for name, value in [
            ("DOUBAO_TTS_APP_ID", app_id),
            ("DOUBAO_TTS_ACCESS_KEY", access_key),
            ("DOUBAO_TTS_RESOURCE_ID", resource_id),
            ("DOUBAO_TTS_VOICE_ID", voice_id),
        ]
        if not value
    ]
    if missing:
        raise TTSClientError(f"缺少配置项: {', '.join(missing)}")

    return TTSConfig(
        app_id=app_id or "",
        access_key=access_key or "",
        resource_id=resource_id or "",
        voice_id=voice_id or "",
        endpoint=endpoint,
    )


def _parse_endpoint(url: str) -> tuple[str, str]:
    if not url.startswith("https://"):
        raise TTSClientError(f"仅支持 https 接口地址，当前为: {url}")
    without_scheme = url[len("https://") :]
    host, _, path = without_scheme.partition("/")
    path = "/" + path if path else "/"
    if not host:
        raise TTSClientError(f"无效的接口地址: {url}")
    return host, path


def _build_payload(
    text: str,
    voice_id: str,
    audio_format: str,
    sample_rate: int,
    include_subtitle: bool,
    uid: str,
    voice_mode: str,
) -> bytes:
    req_params = {
        "text": text,
        "audio_params": {
            "format": audio_format,
            "sample_rate": sample_rate,
        },
    }
    if voice_mode == "speaker":
        req_params["speaker"] = voice_id
    elif voice_mode == "speaker_id":
        req_params["speaker_id"] = voice_id
    elif voice_mode == "voice_type":
        req_params["voice_type"] = voice_id
    elif voice_mode == "speaker_map":
        req_params["speaker"] = {"id": voice_id}
    elif voice_mode == "voice_type_map":
        req_params["voice_type"] = {"id": voice_id}
    else:
        raise TTSClientError(f"不支持的音色字段模式: {voice_mode}")

    payload = {
        "user": {"uid": uid},
        "req_params": req_params,
    }
    if include_subtitle:
        payload["req_params"]["enable_subtitle"] = True
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def _iter_stream_json(response: HTTPResponse) -> Iterable[Dict]:
    buffer = ""
    while True:
        chunk = response.read(4096)
        if not chunk:
            break
        buffer += chunk.decode("utf-8", errors="ignore")
        while "\n" in buffer:
            line, buffer = buffer.split("\n", 1)
            line = line.strip()
            if not line:
                continue
            if line.startswith("data:"):
                line = line[5:].strip()
            if line in ("[DONE]", "DONE"):
                return
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                # 某些分片可能被拆断，留到下一个 chunk 再解析。
                buffer = line + "\n" + buffer
                break
    tail = buffer.strip()
    if tail:
        if tail.startswith("data:"):
            tail = tail[5:].strip()
        if tail not in ("[DONE]", "DONE"):
            yield json.loads(tail)


def synthesize_to_wav(
    text: str,
    output_path: Path | str,
    voice_id: Optional[str] = None,
    *,
    config: Optional[TTSConfig] = None,
    sample_rate: int = 24000,
    include_subtitle: bool = True,
    request_usage: bool = True,
    voice_mode: str = "speaker",
) -> Dict:
    """
    调用豆包声音复刻模型 2.0，并将音频流落地为 wav 文件。
    """
    text = text.strip()
    if not text:
        raise TTSClientError("text 不能为空")

    config = config or load_config()
    voice_id = (voice_id or config.voice_id).strip()
    if not voice_id:
        raise TTSClientError("未提供音色 ID")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    host, path = _parse_endpoint(config.endpoint)
    request_id = str(uuid.uuid4())
    uid = f"codex-{request_id[:8]}"
    body = _build_payload(
        text=text,
        voice_id=voice_id,
        audio_format="wav",
        sample_rate=sample_rate,
        include_subtitle=include_subtitle,
        uid=uid,
        voice_mode=voice_mode,
    )
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "X-Api-App-Id": config.app_id,
        "X-Api-Access-Key": config.access_key,
        "X-Api-Resource-Id": config.resource_id,
        "X-Api-Request-Id": request_id,
    }
    if request_usage:
        headers["X-Control-Require-Usage-Tokens-Return"] = "*"

    connection = HTTPSConnection(host, timeout=120, context=ssl.create_default_context())
    audio_chunks: List[bytes] = []
    subtitles: List[Dict] = []
    final_event: Optional[Dict] = None

    try:
        connection.request("POST", path, body=body, headers=headers)
        response = connection.getresponse()
        log_id = response.getheader("X-Tt-Logid")
        if response.status != 200:
            error_body = response.read().decode("utf-8", errors="ignore")
            raise TTSClientError(
                f"TTS 请求失败: HTTP {response.status} {response.reason}; "
                f"logid={log_id or '-'}; body={error_body[:500]}"
            )

        for event in _iter_stream_json(response):
            code = event.get("code")
            if code == 0:
                audio_b64 = event.get("data")
                if audio_b64:
                    try:
                        audio_chunks.append(base64.b64decode(audio_b64))
                    except Exception as exc:  # pragma: no cover - remote format issue
                        raise TTSClientError(f"音频分片解码失败: {exc}") from exc
                sentence = event.get("sentence")
                if sentence:
                    subtitles.append(sentence)
                continue

            if code == 20000000:
                final_event = event
                break

            message = event.get("message", "未知错误")
            raise TTSClientError(f"TTS 接口返回错误 code={code}: {message}")

        if not audio_chunks:
            raise TTSClientError("未收到任何音频数据")
        if final_event is None:
            raise TTSClientError("未收到合成完成事件")

        output_path.write_bytes(b"".join(audio_chunks))
        return {
            "output_path": str(output_path),
            "request_id": request_id,
            "voice_id": voice_id,
            "voice_mode": voice_mode,
            "log_id": response.getheader("X-Tt-Logid"),
            "usage": final_event.get("usage"),
            "subtitles": subtitles,
        }
    finally:
        connection.close()


def probe_voice_modes(
    text: str,
    output_dir: Path | str,
    voice_id: Optional[str] = None,
    *,
    config: Optional[TTSConfig] = None,
    sample_rate: int = 24000,
    include_subtitle: bool = False,
    voice_modes: Optional[Sequence[str]] = None,
) -> List[Dict]:
    """
    依次尝试多种音色字段写法，返回每种模式的结果，便于快速定位接口要求。
    """
    config = config or load_config()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    voice_modes = list(voice_modes or ["speaker", "speaker_id", "voice_type", "speaker_map", "voice_type_map"])
    results: List[Dict] = []
    for mode in voice_modes:
        target = output_dir / f"probe_{mode}.wav"
        try:
            result = synthesize_to_wav(
                text=text,
                output_path=target,
                voice_id=voice_id,
                config=config,
                sample_rate=sample_rate,
                include_subtitle=include_subtitle,
                voice_mode=mode,
            )
            result["status"] = "ok"
            results.append(result)
        except Exception as exc:
            results.append(
                {
                    "status": "error",
                    "voice_mode": mode,
                    "output_path": str(target),
                    "error": str(exc),
                }
            )
    return results
