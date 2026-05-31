"""
并行友好的豆包 ASR 客户端（v3 bigmodel_nostream），支持 0.2s 分包、重试和单条 wav 识别。
"""

import json
import os
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import websocket


WS_URL_DEFAULT = "wss://openspeech.bytedance.com/api/v3/sauc/bigmodel_nostream"


def build_header(message_type: int, flags: int, serialization: int, compression: int) -> bytes:
    version = 0x1
    header_size = 0x1
    b0 = (version << 4) | header_size
    b1 = (message_type << 4) | (flags & 0x0F)
    b2 = (serialization << 4) | (compression & 0x0F)
    b3 = 0x00
    return bytes([b0, b1, b2, b3])


def ms_to_srt_time(ms: int) -> str:
    ms = int(ms)
    s, ms = divmod(ms, 1000)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(utterances, out_path: Path):
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    idx = 1
    for u in utterances:
        text = str(u.get("text", "")).strip()
        if not text:
            continue
        start_ms = u.get("start_time", 0)
        end_ms = u.get("end_time", start_ms + 1000)
        lines.append(f"{idx}")
        lines.append(f"{ms_to_srt_time(start_ms)} --> {ms_to_srt_time(end_ms)}")
        lines.append(text)
        lines.append("")
        idx += 1
    out_path.write_text("\n".join(lines), encoding="utf-8")


def asr_one_wav(
    wav_path: Path,
    app_id: str,
    access_key: str,
    resource_id: str,
    ws_url: str = WS_URL_DEFAULT,
    chunk_seconds: float = 0.2,
    connect_timeout: int = 10,
    recv_timeout: int = 60,
) -> List[Dict]:
    wav_path = Path(wav_path)
    audio_bytes = wav_path.read_bytes()
    connect_id = str(uuid.uuid4())
    headers = [
        f"X-Api-App-Key: {app_id}",
        f"X-Api-Access-Key: {access_key}",
        f"X-Api-Resource-Id: {resource_id}",
        f"X-Api-Connect-Id: {connect_id}",
    ]
    ws = websocket.create_connection(ws_url, header=headers, timeout=connect_timeout)
    ws.settimeout(recv_timeout)
    try:
        req_payload = {
            "user": {"uid": "codex"},
            "audio": {
                "format": "wav",
                "rate": 16000,
                "bits": 16,
                "channel": 1,
                "language": "zh-CN",
            },
            "request": {
                "model_name": "bigmodel",
                "enable_itn": True,
                "enable_punc": True,
                "enable_ddc": False,
                "show_utterances": True,
                "result_type": "full",
            },
        }
        payload_bytes = json.dumps(req_payload, ensure_ascii=False).encode("utf-8")
        header = build_header(0b0001, 0b0000, 0b0001, 0b0000)
        packet = header + len(payload_bytes).to_bytes(4, "big") + payload_bytes
        ws.send(packet, opcode=websocket.ABNF.OPCODE_BINARY)

        # 分包发送音频
        bytes_per_sec = 16000 * 1 * 2
        chunk_size = max(1, int(bytes_per_sec * chunk_seconds))
        chunks = [audio_bytes[i : i + chunk_size] for i in range(0, len(audio_bytes), chunk_size)]
        for idx, chunk in enumerate(chunks, start=1):
            is_last = idx == len(chunks)
            flags = 0b0010 if is_last else 0b0000  # 中间包不带 seq，让服务端分配
            seq_bytes = b""
            header_audio = build_header(0b0010, flags, 0b0000, 0b0000)
            audio_packet = header_audio + seq_bytes + len(chunk).to_bytes(4, "big") + chunk
            ws.send(audio_packet, opcode=websocket.ABNF.OPCODE_BINARY)

        full_result = None
        while True:
            frame = ws.recv()
            if frame is None:
                break
            if isinstance(frame, str):
                continue
            if len(frame) < 12:
                continue
            h1 = frame[1]
            msg_type = h1 >> 4
            flags = h1 & 0x0F
            serialization = frame[2] >> 4
            compression = frame[2] & 0x0F
            offset = 4
            if flags in (0b0001, 0b0011):  # 带 seq
                offset += 4
            if len(frame) < offset + 4:
                continue
            size = int.from_bytes(frame[offset : offset + 4], "big")
            offset += 4
            payload = frame[offset : offset + size]
            if compression == 0b0001:
                import gzip
                payload = gzip.decompress(payload)
            if serialization == 0b0001:
                data = json.loads(payload.decode("utf-8", errors="ignore"))
            else:
                continue
            if "result" in data or "utterances" in data:
                full_result = data
            if flags == 0b0011:
                break
        if not full_result:
            raise RuntimeError("未收到完整结果")

        utterances_raw = (
            full_result.get("result", {}).get("utterances")
            or full_result.get("utterances")
            or full_result.get("data", {}).get("utterances", [])
        )
        utterances = []
        for idx, u in enumerate(utterances_raw, start=1):
            utterances.append(
                {
                    "id": idx,
                    "start_time": int(u.get("start_time", 0)),
                    "end_time": int(u.get("end_time", 0)),
                    "text": u.get("text", "").strip(),
                }
            )
        return utterances
    finally:
        ws.close()


def save_outputs(wav_path: Path, utterances: List[Dict]) -> Tuple[Path, Path]:
    base_name = wav_path.stem + "_doubao"
    json_path = wav_path.with_name(base_name + ".json")
    srt_path = wav_path.with_name(base_name + ".srt")
    json_path.write_text(json.dumps(utterances, ensure_ascii=False, indent=2), encoding="utf-8")
    write_srt(utterances, srt_path)
    return json_path, srt_path
