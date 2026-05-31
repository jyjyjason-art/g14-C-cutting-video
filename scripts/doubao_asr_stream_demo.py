import json
import uuid
import websocket
from pathlib import Path

# ====== 需要你自己填写的配置 ======
APP_ID = "8935127378"              # 例如 "8935127378"
ACCESS_KEY = "MJUJW4X3u2FLZVsXoebuwj_hohLf1Pda"    # 控制台里的 Access Token
RESOURCE_ID = "volc.seedasr.sauc.duration"  # 流式语音识别 2.0 小时版示例

# 使用“流式输入模式”（非实时，但精度更高）
WS_URL = "wss://openspeech.bytedance.com/api/v3/sauc/bigmodel_nostream"

# 要批量识别的 wav 所在目录
IN_DIR = r"C:\cutting video\in"
# ==================================


def build_header(message_type: int, flags: int,
                 serialization: int, compression: int) -> bytes:
    """
    构造 4 字节 header：
    Byte0: [version(4bit)=1][header_size(4bit)=1] => 0x11
    Byte1: [message_type(4bit)][flags(4bit)]
    Byte2: [serialization(4bit)][compression(4bit)]
    Byte3: reserved=0
    """
    version = 0x1
    header_size = 0x1
    b0 = (version << 4) | header_size
    b1 = (message_type << 4) | (flags & 0x0F)
    b2 = (serialization << 4) | (compression & 0x0F)
    b3 = 0x00
    return bytes([b0, b1, b2, b3])


def ms_to_srt_time(ms: int) -> str:
    """把毫秒转成 SRT 时间格式 00:00:00,000"""
    ms = int(ms)
    s, ms = divmod(ms, 1000)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(utterances, out_path: Path):
    """
    根据豆包返回的 utterances 列表，写出 SRT 字幕文件
    utterances: [{ "text": ..., "start_time": ..., "end_time": ... }, ...]
    """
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

        start = ms_to_srt_time(start_ms)
        end = ms_to_srt_time(end_ms)

        lines.append(f"{idx}")
        lines.append(f"{start} --> {end}")
        lines.append(text)
        lines.append("")  # 空行分隔
        idx += 1

    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[OK] 已写入 SRT: {out_path}")


def asr_one_wav(wav_path: str):
    """
    识别单个 wav 文件，返回 utterances 列表：
    [{ "text": ..., "start_time": ..., "end_time": ... }, ...]
    """
    wav_path = Path(wav_path)
    if not wav_path.exists():
        raise FileNotFoundError(f"找不到音频文件：{wav_path}")

    audio_bytes = wav_path.read_bytes()
    print(f"[INFO] 读取音频 {wav_path.name}，大小 {len(audio_bytes)} 字节")

    # 构造 WebSocket 连接
    connect_id = str(uuid.uuid4())
    headers = [
        f"X-Api-App-Key: {APP_ID}",
        f"X-Api-Access-Key: {ACCESS_KEY}",
        f"X-Api-Resource-Id: {RESOURCE_ID}",
        f"X-Api-Connect-Id: {connect_id}",
    ]

    print("[INFO] 正在连接豆包流式 ASR ...")
    ws = websocket.create_connection(WS_URL, header=headers)

    try:
        # 1) 发送 full client request（JSON 配置）
        req_payload = {
            "user": {"uid": "jun-demo"},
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
        header = build_header(
            message_type=0b0001,
            flags=0b0000,
            serialization=0b0001,
            compression=0b0000,
        )
        packet = header + len(payload_bytes).to_bytes(4, "big") + payload_bytes
        ws.send(packet, opcode=websocket.ABNF.OPCODE_BINARY)
        print("[INFO] 已发送 full client request")

        # 2) 发送 audio only request：按 0.2s 分包，最后一包标记 last
        bytes_per_sec = 16000 * 1 * 2  # rate * channel * sample_width
        chunk_size = int(bytes_per_sec * 0.2)  # 约 0.2s
        chunks = [audio_bytes[i : i + chunk_size] for i in range(0, len(audio_bytes), chunk_size)]
        for idx, chunk in enumerate(chunks, start=1):
            is_last = idx == len(chunks)
            if is_last:
                flags = 0b0010  # 最后一包，不带 sequence
                seq_bytes = b""
            else:
                flags = 0b0000  # 中间包不带 sequence，让服务端自动分配
                seq_bytes = b""
            header_audio = build_header(
                message_type=0b0010,
                flags=flags,
                serialization=0b0000,
                compression=0b0000,
            )
            audio_packet = header_audio + seq_bytes + len(chunk).to_bytes(4, "big") + chunk
            ws.send(audio_packet, opcode=websocket.ABNF.OPCODE_BINARY)
        print(f"[INFO] 已发送音频分包，共 {len(chunks)} 包，约 0.2s/包")

        # 3) 循环接收结果
        full_result = None
        while True:
            resp = ws.recv()
            if isinstance(resp, str):
                # 我们用的是二进制协议，正常不会走这里
                continue

            if len(resp) < 12:
                continue

            h0, h1, h2, h3 = resp[0], resp[1], resp[2], resp[3]
            msg_type = h1 >> 4
            flags = h1 & 0x0F
            serialization = h2 >> 4
            compression = h2 & 0x0F

            # 错误帧（message_type=0b1111）
            if msg_type == 0b1111:
                err_code = int.from_bytes(resp[4:8], "big")
                err_size = int.from_bytes(resp[8:12], "big")
                err_msg = resp[12:12 + err_size].decode("utf-8", errors="ignore")
                raise RuntimeError(f"服务端错误 {err_code}: {err_msg}")

            # 只关心 full server response（0b1001）
            if msg_type != 0b1001:
                continue

            # server 这边的格式：header(4) + sequence(4) + payload_size(4) + payload
            seq = int.from_bytes(resp[4:8], "big")
            payload_size = int.from_bytes(resp[8:12], "big")
            payload = resp[12:12 + payload_size]

            if compression == 0b0001:
                import gzip
                payload = gzip.decompress(payload)

            if serialization == 0b0001:
                data = json.loads(payload.decode("utf-8"))
            else:
                continue

            full_result = data
            print(f"[INFO] 收到结果包 seq={seq}, flags={flags}, "
                  f"有无 result={ 'result' in data }")

            # flags=0b0011 通常表示“最后一包结果”
            if flags == 0b0011:
                break

        if not full_result or "result" not in full_result:
            raise RuntimeError("没有拿到有效的识别结果 result 字段")

        result = full_result["result"]
        text = result.get("text", "")
        utterances = result.get("utterances", [])

        print("\n===== 整体文本 =====")
        print(text)
        print("===================\n")

        return utterances

    finally:
        ws.close()
        print("[INFO] 连接已关闭")


if __name__ == "__main__":
    in_dir = Path(IN_DIR)

    if not in_dir.exists():
        print(f"[ERROR] 输入目录不存在: {IN_DIR}")
        raise SystemExit(1)

    wav_files = sorted(
        p for p in in_dir.iterdir()
        if p.is_file() and p.suffix.lower() == ".wav"
    )

    if not wav_files:
        print(f"[WARN] 在 {IN_DIR} 里没有找到任何 .wav 文件")
        raise SystemExit(0)

    print(f"[INFO] 在 {IN_DIR} 找到 {len(wav_files)} 个 wav 文件，开始批量识别...\n")

    for wav_path in wav_files:
        print("=" * 60)
        print(f"[INFO] 开始识别: {wav_path.name}")
        print("-" * 60)

        try:
            uts = asr_one_wav(str(wav_path))
        except Exception as e:
            print(f"[ERROR] 识别 {wav_path.name} 失败：{e}")
            continue

        if not uts:
            print(f"[WARN] {wav_path.name} 没有返回任何分句结果，跳过保存。")
            continue

        # 保存 JSON：直接保存 utterances 列表，简单好用
        base_name = wav_path.stem + "_doubao"
        json_path = wav_path.with_name(base_name + ".json")
        json_path.write_text(
            json.dumps(uts, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"[OK] 已写入 JSON: {json_path}")

        # 保存 SRT 字幕
        srt_path = wav_path.with_name(base_name + ".srt")
        write_srt(uts, srt_path)

    print("\n[INFO] 所有 wav 文件识别完成。")
