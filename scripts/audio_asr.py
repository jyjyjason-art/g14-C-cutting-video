"""
音频抽取 + 豆包流式 ASR。
依赖：
  - ffmpeg 可执行程序（已在 PATH）
  - 环境变量：DOUBAO_APP_ID, DOUBAO_ACCESS_KEY, DOUBAO_RESOURCE_ID
"""

import json
import os
import struct
import time
import zlib
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import websocket

from .utils import (
    load_env_if_exists,
    sanitize_env,
    ensure_dir,
    load_wav_bytes,
    log,
    new_uuid,
    run_ffmpeg_extract_wav,
    write_json,
)

# ---- v3 协议辅助函数（提前定义，避免主流程引用时未定义） ----
# Header 位定义
# byte0: bits7-4 protocol version (0b0001), bits3-0 header size (0b0001 => 4 bytes)
# byte1: bits7-4 message type, bits3-0 message type flags
# byte2: bits7-4 serialization method, bits3-0 compression
# byte3: reserved

PROTOCOL_VERSION = 0b0001
HEADER_SIZE_VAL = 0b0001  # 1 * 4bytes

# Message types
MSG_FULL_CLIENT = 0b0001
MSG_AUDIO_ONLY = 0b0010
MSG_FULL_SERVER = 0b1001
MSG_ERROR = 0b1111

# Flags
FLAG_SEQ_POSITIVE = 0b0001  # header后4字节为正sequence
FLAG_LAST_PACKET = 0b0010   # 无seq，标记最后一包
FLAG_SEQ_NEGATIVE = 0b0011  # header后4字节为负sequence（最后一包）

# Serialization
SER_JSON = 0b0001
SER_NONE = 0b0000

# Compression
COMP_NONE = 0b0000
COMP_GZIP = 0b0001


def build_header(message_type: int, flags: int, serialization: int, compression: int) -> bytes:
    b0 = (PROTOCOL_VERSION << 4) | HEADER_SIZE_VAL
    b1 = (message_type << 4) | flags
    b2 = (serialization << 4) | compression
    b3 = 0
    return bytes([b0, b1, b2, b3])


def gzip_bytes(data: bytes) -> bytes:
    return zlib.compress(data)


def send_full_client_request(ws, payload: Dict[str, Any]) -> None:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    # 按用户可用 demo：不压缩、不带 sequence，flags=0
    header = build_header(MSG_FULL_CLIENT, 0b0000, SER_JSON, COMP_NONE)
    size = struct.pack(">I", len(raw))
    frame = header + size + raw
    ws.send(frame, opcode=websocket.ABNF.OPCODE_BINARY)


def send_audio_only_request(ws, audio_chunk: bytes, sequence: Optional[int], last: bool) -> None:
    compression = COMP_NONE
    payload = audio_chunk
    flags = FLAG_LAST_PACKET if last else 0b0000
    seq_bytes = b""
    if sequence is not None and not last:
        flags = FLAG_SEQ_POSITIVE
        seq_bytes = struct.pack(">i", sequence)
    header = build_header(MSG_AUDIO_ONLY, flags, SER_NONE, compression)
    size = struct.pack(">I", len(payload))
    frame = header + seq_bytes + size + payload
    ws.send(frame, opcode=websocket.ABNF.OPCODE_BINARY)


def parse_server_response(frame: bytes) -> Optional[Dict[str, Any]]:
    """
    解析 full server response（JSON gzip）并返回 dict；错误帧抛出异常。
    """
    if len(frame) < 8:
        return None
    b0, b1, b2, b3 = frame[0], frame[1], frame[2], frame[3]
    msg_type = b1 >> 4
    flags = b1 & 0x0F
    serialization = b2 >> 4
    compression = b2 & 0x0F

    offset = 4
    seq = None
    if flags in (FLAG_SEQ_POSITIVE, FLAG_SEQ_NEGATIVE):
        if len(frame) < 8:
            return None
        seq = struct.unpack(">i", frame[offset:offset+4])[0]
        offset += 4
    # payload size
    if len(frame) < offset + 4:
        return None
    size = struct.unpack(">I", frame[offset:offset+4])[0]
    offset += 4
    payload = frame[offset:offset+size]

    if msg_type == MSG_ERROR:
        raise RuntimeError(f"ASR server error frame (seq={seq}, flags={flags})")
    if msg_type != MSG_FULL_SERVER:
        return None

    if compression == COMP_GZIP:
        payload = zlib.decompress(payload)

    if serialization == SER_JSON:
        try:
            data = json.loads(payload.decode("utf-8", errors="ignore"))
            return data
        except json.JSONDecodeError:
            return None
    return None


def extract_audio(
    video_path: Path,
    sample_rate: int = 16000,
    channels: int = 1,
    sample_width: int = 2,
    reuse: bool = True,
) -> Tuple[Path, bytes]:
    """
    抽取 wav（16k/mono/16bit），返回路径与字节数据。
    默认复用已存在的 wav 以节省时间。
    """
    wav_path = video_path.parent / f"{video_path.stem}_16k_mono.wav"
    if not (reuse and wav_path.exists()):
        log(f"[ASR] 抽取音频 -> {wav_path.name}")
        run_ffmpeg_extract_wav(
            video_path,
            wav_path,
            sample_rate=sample_rate,
            channels=channels,
            sample_width=sample_width,
        )
    wav_bytes = load_wav_bytes(wav_path)
    return wav_path, wav_bytes


def run_doubao_asr(
    wav_bytes: bytes,
    video_name: str,
    ws_url: str,
    sample_rate: int,
    channels: int,
    sample_width: int,
    json_out: Path,
    connect_timeout: int = 10,
    recv_timeout: int = 60,
) -> Dict[str, Any]:
    """
    调用豆包流式 ASR（v3 bigmodel_async 二进制协议），返回标准化结果并落盘原始 JSON。
    """
    load_env_if_exists()
    # 允许通过环境变量 DOUBAO_WS_URL 覆盖，默认使用 config.yml 设置
    ws_url = sanitize_env(os.environ.get("DOUBAO_WS_URL", ws_url))

    app_id = sanitize_env(os.environ.get("DOUBAO_APP_ID") or os.environ.get("DOUBAO_APP_ID".lower()))
    access_key = sanitize_env(os.environ.get("DOUBAO_ACCESS_KEY") or os.environ.get("DOUBAO_ACCESS_KEY".lower()))
    resource_id = sanitize_env(os.environ.get("DOUBAO_RESOURCE_ID") or os.environ.get("DOUBAO_RESOURCE_ID".lower()))
    if not (app_id and access_key and resource_id):
        raise RuntimeError("缺少 DOUBAO_APP_ID / DOUBAO_ACCESS_KEY / DOUBAO_RESOURCE_ID 环境变量")

    log(f"[ASR] 使用 WS_URL: {ws_url}")

    # 按官方文档（与老脚本一致）使用连字符的 header 名称
    headers = {
        "X-Api-App-Key": app_id,
        "X-Api-Access-Key": access_key,
        "X-Api-Resource-Id": resource_id,
        "X-Api-Connect-Id": new_uuid(),
    }

    ws = websocket.create_connection(
        ws_url,
        header=[f"{k}: {v}" for k, v in headers.items()],
        timeout=connect_timeout,
    )
    ws.settimeout(recv_timeout)

    reqid = new_uuid()
    # full client request payload（按用户可用 demo，对齐：JSON + 无压缩 + 无 seq）
    payload = {
        "user": {},
        "audio": {
            "format": "wav",
            "rate": sample_rate,
            "bits": sample_width * 8,
            "channel": channels,
            "language": "zh-CN",
        },
        "request": {
            "reqid": reqid,
            "model_name": "bigmodel",
            "enable_itn": True,
            "enable_punc": True,
            "enable_ddc": False,
            "show_utterances": True,
            "result_type": "full",
        },
    }
    send_full_client_request(ws, payload)

    # 音频整体一次性发送 audio only request，最后一包标记终止（无 seq，flags=last）
    send_audio_only_request(ws, wav_bytes, sequence=None, last=True)

    full_result: Optional[Dict[str, Any]] = None
    start_ts = time.time()
    while True:
        try:
            frame = ws.recv()
        except websocket.WebSocketTimeoutException:
            raise TimeoutError("等待豆包 ASR 响应超时")
        if frame is None:
            break
        if isinstance(frame, (bytes, bytearray)):
            data = parse_server_response(frame)
            if data:
                full_result = data
                if data.get("is_end") or data.get("end") or data.get("final") or data.get("finish"):
                    break
        if time.time() - start_ts > recv_timeout:
            break

    ws.close()

    if not full_result:
        raise RuntimeError("未收到豆包 ASR 的完整结果")

    write_json(json_out, full_result)

    # 标准化结构
    utterances_raw = (
        full_result.get("result", {}).get("utterances")
        or full_result.get("utterances")
        or []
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

    return {
        "video_name": video_name,
        "text": full_result.get("result", {}).get("text")
        or full_result.get("text", ""),
        "utterances": utterances,
    }


def process_single_video(
    video_path: Path,
    cfg: Dict[str, Any],
    force_asr: bool = False,
) -> Dict[str, Any]:
    """
    针对单个视频：抽音频 + 调用 ASR，返回标准化结果。
    若已有 JSON 且不强制重跑，则直接读取已有 JSON。
    """
    # 规范化路径，剥离可能的引号，转绝对路径
    video_path = Path(str(video_path).strip("\"'")).resolve()
    sample_rate = cfg["asr"]["sample_rate"]
    channels = cfg["asr"]["channels"]
    sample_width = cfg["asr"]["sample_width"]
    ws_url = cfg["asr"]["ws_url"]
    json_out = video_path.parent / f"{video_path.stem}_doubao.json"

    if json_out.exists() and not force_asr:
        log(f"[ASR] 复用已有 {json_out.name}")
        with json_out.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        utterances_raw = (
            raw.get("result", {}).get("utterances")
            or raw.get("utterances")
            or raw.get("data", {}).get("utterances", [])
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
        return {
            "video_name": video_path.name,
            "text": raw.get("result", {}).get("text") or raw.get("text", ""),
            "utterances": utterances,
        }

    wav_path, wav_bytes = extract_audio(
        video_path,
        sample_rate=sample_rate,
        channels=channels,
        sample_width=sample_width,
        reuse=not force_asr,
    )
    log("[ASR] 调用豆包流式 ASR ...")
    result = run_doubao_asr(
        wav_bytes=wav_bytes,
        video_name=video_path.name,
        ws_url=ws_url,
        sample_rate=sample_rate,
        channels=channels,
        sample_width=sample_width,
        json_out=json_out,
        connect_timeout=cfg["asr"]["connect_timeout"],
        recv_timeout=cfg["asr"]["recv_timeout"],
    )
    log(f"[ASR] 完成，字幕条数：{len(result['utterances'])}")
    return result


if __name__ == "__main__":
    # 便于单独测试：python -m scripts.audio_asr path/to/video.mp4
    import argparse

    parser = argparse.ArgumentParser(description="抽音频并调用豆包 ASR")
    parser.add_argument("video", type=Path, help="输入视频路径")
    parser.add_argument("--ws_url", default="wss://openspeech.bytedance.com/api/v3/sauc/bigmodel_nostream")
    args = parser.parse_args()

    cfg = {
        "asr": {
            "sample_rate": 16000,
            "channels": 1,
            "sample_width": 2,
            "ws_url": args.ws_url,
            "connect_timeout": 10,
            "recv_timeout": 60,
        }
    }
    res = process_single_video(args.video, cfg, force_asr=True)
    log(json.dumps(res, ensure_ascii=False, indent=2))


# ---- v3 协议辅助函数 ----

# Header 位定义
# byte0: bits7-4 protocol version (0b0001), bits3-0 header size (0b0001 => 4 bytes)
# byte1: bits7-4 message type, bits3-0 message type flags
# byte2: bits7-4 serialization method, bits3-0 compression
# byte3: reserved

PROTOCOL_VERSION = 0b0001
HEADER_SIZE_VAL = 0b0001  # 1 * 4bytes

# Message types
MSG_FULL_CLIENT = 0b0001
MSG_AUDIO_ONLY = 0b0010
MSG_FULL_SERVER = 0b1001
MSG_ERROR = 0b1111

# Flags
FLAG_SEQ_POSITIVE = 0b0001  # header后4字节为正sequence
FLAG_LAST_PACKET = 0b0010   # 无seq，标记最后一包
FLAG_SEQ_NEGATIVE = 0b0011  # header后4字节为负sequence（最后一包）

# Serialization
SER_JSON = 0b0001
SER_NONE = 0b0000

# Compression
COMP_NONE = 0b0000
COMP_GZIP = 0b0001


def build_header(message_type: int, flags: int, serialization: int, compression: int) -> bytes:
    b0 = (PROTOCOL_VERSION << 4) | HEADER_SIZE_VAL
    b1 = (message_type << 4) | flags
    b2 = (serialization << 4) | compression
    b3 = 0
    return bytes([b0, b1, b2, b3])


def gzip_bytes(data: bytes) -> bytes:
    return zlib.compress(data)


def send_full_client_request(ws, payload: Dict[str, Any]) -> None:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    # 按用户可用 demo：不压缩、不带 sequence，flags=0
    header = build_header(MSG_FULL_CLIENT, 0b0000, SER_JSON, COMP_NONE)
    size = struct.pack(">I", len(raw))
    frame = header + size + raw
    ws.send(frame, opcode=websocket.ABNF.OPCODE_BINARY)


def send_audio_only_request(ws, audio_chunk: bytes, sequence: Optional[int], last: bool) -> None:
    compression = COMP_NONE
    payload = audio_chunk
    flags = FLAG_LAST_PACKET if last else 0b0000
    seq_bytes = b""
    if sequence is not None and not last:
        flags = FLAG_SEQ_POSITIVE
        seq_bytes = struct.pack(">i", sequence)
    header = build_header(MSG_AUDIO_ONLY, flags, SER_NONE, compression)
    size = struct.pack(">I", len(payload))
    frame = header + seq_bytes + size + payload
    ws.send(frame, opcode=websocket.ABNF.OPCODE_BINARY)


def parse_server_response(frame: bytes) -> Optional[Dict[str, Any]]:
    """
    解析 full server response（JSON gzip）并返回 dict；错误帧抛出异常。
    """
    if len(frame) < 8:
        return None
    b0, b1, b2, b3 = frame[0], frame[1], frame[2], frame[3]
    msg_type = b1 >> 4
    flags = b1 & 0x0F
    serialization = b2 >> 4
    compression = b2 & 0x0F

    offset = 4
    seq = None
    if flags in (FLAG_SEQ_POSITIVE, FLAG_SEQ_NEGATIVE):
        if len(frame) < 8:
            return None
        seq = struct.unpack(">i", frame[offset:offset+4])[0]
        offset += 4
    # payload size
    if len(frame) < offset + 4:
        return None
    size = struct.unpack(">I", frame[offset:offset+4])[0]
    offset += 4
    payload = frame[offset:offset+size]

    if msg_type == MSG_ERROR:
        raise RuntimeError(f"ASR server error frame (seq={seq}, flags={flags})")
    if msg_type != MSG_FULL_SERVER:
        return None

    if compression == COMP_GZIP:
        payload = zlib.decompress(payload)

    if serialization == SER_JSON:
        try:
            data = json.loads(payload.decode("utf-8", errors="ignore"))
            return data
        except json.JSONDecodeError:
            return None
    return None
