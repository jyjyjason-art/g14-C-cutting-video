import json
import os
import re
import subprocess
from pathlib import Path
from typing import Dict, Tuple, List

# ================== 全局配置 ==================

# 是否优先使用 GPU（NVIDIA NVENC）
# True：先用 h264_nvenc，不行再自动回退 CPU
# False：直接用 CPU libx264
USE_GPU = True

# 输入 / 输出目录（以当前脚本所在目录为基准）
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
IN_ROOT = os.path.join(SCRIPT_DIR, "in")
OUT_ROOT = os.path.join(SCRIPT_DIR, "out")

# 豆包 SRT 文件后缀：<stem> + SRT_SUFFIX
# 例如：7476xxx.mp4 -> 7476xxx_16k_mono_doubao.srt
SRT_SUFFIX = "_16k_mono_doubao.srt"

# segments 配置后缀：<stem> + SEG_SUFFIX
# 默认用豆包/DeepSeek 生成的 json：<stem>_16k_mono_doubao_segments.json
# 兼容老的 txt：<stem>_segments.txt
SEG_SUFFIX_JSON = "_16k_mono_doubao_segments.json"
SEG_SUFFIX_TXT = "_segments.txt"

# ======================================================


def parse_time_to_seconds(time_str: str) -> float:
    """
    把 SRT 里的时间格式 00:00:00,183 转成秒（float）
    """
    hms, ms = time_str.split(",")
    hours, minutes, seconds = hms.split(":")
    return (
        int(hours) * 3600
        + int(minutes) * 60
        + float(seconds)
        + int(ms) / 1000.0
    )


def parse_srt(srt_path: str) -> Dict[int, Tuple[float, float]]:
    """
    解析 SRT，返回一个字典：
    { 字幕编号:int : (start_sec:float, end_sec:float) }
    """
    entries: Dict[int, Tuple[float, float]] = {}

    try:
        with open(srt_path, "r", encoding="utf-8-sig") as f:
            lines = f.readlines()
    except UnicodeDecodeError:
        with open(srt_path, "r") as f:
            lines = f.readlines()

    i = 0
    n = len(lines)

    while i < n:
        line = lines[i].strip()
        if not line:
            i += 1
            continue

        # 第一行：字幕编号
        if line.isdigit():
            index = int(line)
            i += 1
            if i >= n:
                break

            # 第二行：时间戳
            time_line = lines[i].strip()
            if "-->" not in time_line:
                i += 1
                continue

            start_str, end_str = [p.strip() for p in time_line.split("-->")]
            start_sec = parse_time_to_seconds(start_str)
            end_sec = parse_time_to_seconds(end_str)

            # 跳过正文行，直到空行
            i += 1
            while i < n and lines[i].strip():
                i += 1

            entries[index] = (start_sec, end_sec)
        else:
            i += 1

    return entries


def parse_segments_config(cfg_path: str) -> List[Dict]:
    """
    解析 segments：
    - 优先 JSON：[
        {"label": "钩子", "start_id": 1, "end_id": 3},
        ...
      ]
    - 兼容 TXT：
    支持两种格式：

    1）老格式（你上午那版）：
        seg_id|分段名称|起始字幕编号|结束字幕编号
        例如： 01|钩子|1|4

    2）新格式（现在 DeepSeek 输出的）：
        分段名称 起始字幕编号 结束字幕编号
        例如： 钩子 1 3
        （空格或 Tab 分隔，没有 seg_id）

    返回按 seg_id 排好序的列表：
    [
      {seg_id, label, start_idx, end_idx},
      ...
    ]
    """
    segments: List[Dict] = []

    # 优先尝试 JSON
    if cfg_path.lower().endswith(".json"):
        try:
            data = json.loads(Path(cfg_path).read_text(encoding="utf-8"))
            for idx, seg in enumerate(data, 1):
                segments.append(
                    {
                        "seg_id": idx,
                        "label": seg.get("label", f"seg{idx}"),
                        "start_idx": int(seg["start_id"]),
                        "end_idx": int(seg["end_id"]),
                    }
                )
            return segments
        except Exception as e:
            print(f"警告：解析 JSON 失败，尝试按 txt 解析。{e}")

    try:
        with open(cfg_path, "r", encoding="utf-8-sig") as f:
            lines = f.readlines()
    except UnicodeDecodeError:
        with open(cfg_path, "r") as f:
            lines = f.readlines()
    auto_id = 1  # 用于新格式下自动编号

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            continue

        # 有 '|' 的情况下，当成老格式处理
        if "|" in line:
            parts = line.split("|")
            if len(parts) < 4:
                print(f"警告：配置文件 {cfg_path} 中存在格式异常行：{line}")
                continue

            seg_id_str, label, start_idx_str, end_idx_str = parts[:4]
            try:
                seg_id = int(seg_id_str)
                start_idx = int(start_idx_str)
                end_idx = int(end_idx_str)
            except ValueError:
                print(f"警告：配置文件 {cfg_path} 中存在非整数编号：{line}")
                continue
        else:
            # 新格式：标签 + 起始ID + 结束ID
            parts = line.split()
            if len(parts) < 3:
                print(f"警告：配置文件 {cfg_path} 中存在格式异常行：{line}")
                continue

            label = parts[0]
            start_idx_str, end_idx_str = parts[1:3]
            try:
                start_idx = int(start_idx_str)
                end_idx = int(end_idx_str)
            except ValueError:
                print(f"警告：配置文件 {cfg_path} 中存在非整数编号：{line}")
                continue

            seg_id = auto_id
            auto_id += 1

        segments.append(
            {
                "seg_id": seg_id,
                "label": label,
                "start_idx": start_idx,
                "end_idx": end_idx,
            }
        )

    segments.sort(key=lambda x: x["seg_id"])
    return segments


def safe_name(name: str) -> str:
    """
    把分段名称里的非法文件名字符替换掉
    """
    name = name.strip()
    return re.sub(r'[\\/:*?"<>|]', "_", name)


def run_ffmpeg_cut(
    input_path: str,
    output_path: str,
    start_sec: float,
    end_sec: float,
) -> bool:
    """
    调用 ffmpeg 把 input_path 从 start_sec 到 end_sec 裁出一段到 output_path。

    策略：
    - 如果 USE_GPU=True，优先用 NVIDIA NVENC (h264_nvenc, constqp qp=18)
    - 如果 ffmpeg 报错或不支持 nvenc，则自动回退到 CPU libx264 CRF18
    - 音频始终 copy，无损
    """
    duration = max(0.01, end_sec - start_sec)

    # 公共参数（输入 + 时间）
    common = [
        "ffmpeg",
        "-y",
        "-i",
        input_path,
        "-ss",
        f"{start_sec:.3f}",
        "-t",
        f"{duration:.3f}",
    ]

    # GPU 方案（NVIDIA NVENC）
    if USE_GPU:
        cmd_gpu = common + [
            "-c:v",
            "h264_nvenc",
            "-rc",
            "constqp",
            "-qp",
            "18",
            "-preset",
            "p5",  # 速度 / 质量折中
            "-c:a",
            "copy",
            output_path,
        ]

        print("尝试使用 GPU (NVENC) 编码：", " ".join(cmd_gpu))
        try:
            result = subprocess.run(
                cmd_gpu,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            if result.returncode == 0:
                return True
            else:
                print("GPU 编码失败，ffmpeg 输出如下，将回退到 CPU：")
                print(result.stderr)
        except FileNotFoundError:
            print("错误：没有找到 ffmpeg，请确认已安装并加入系统 PATH。")
            return False

    # CPU 回退方案：libx264 CRF18
    cmd_cpu = common + [
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-c:a",
        "copy",
        output_path,
    ]

    print("使用 CPU (libx264) 编码：", " ".join(cmd_cpu))
    try:
        result = subprocess.run(
            cmd_cpu,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    except FileNotFoundError:
        print("错误：没有找到 ffmpeg，请确认已安装并加入系统 PATH。")
        return False

    if result.returncode != 0:
        print("ffmpeg 出错：")
        print(result.stderr)
        return False

    return True


def process_single_video(video_path: str):
    """
    处理单个视频：根据 segments 配置切成若干小视频。

    输入：
      video_path = C:/cutting video/in/7476xxx.mp4

    需要存在：
      C:/cutting video/in/7476xxx_16k_mono_doubao.srt
      C:/cutting video/in/7476xxx_segments.txt

    输出：
      C:/cutting video/out/7476xxx/*.mp4
    """
    base_name = os.path.splitext(os.path.basename(video_path))[0]
    print(f"\n==== 开始处理视频：{base_name} ====")

    # 对应的 SRT & segments 配置
    srt_path = os.path.join(IN_ROOT, base_name + SRT_SUFFIX.replace(base_name, ""))
    if not os.path.isfile(srt_path):
        # 上面那句有点绕，直接拼最稳
        srt_path = os.path.join(IN_ROOT, base_name + SRT_SUFFIX)

    seg_cfg_path = os.path.join(IN_ROOT, base_name + SEG_SUFFIX_JSON)
    if not os.path.isfile(seg_cfg_path):
        # 回退 txt
        seg_cfg_path = os.path.join(IN_ROOT, base_name + SEG_SUFFIX_TXT)

    if not os.path.isfile(srt_path):
        print(f"  警告：未找到豆包 SRT：{srt_path}，跳过该视频。")
        return

    if not os.path.isfile(seg_cfg_path):
        print(f"  警告：未找到 segments 配置：{seg_cfg_path}，跳过该视频。")
        return

    entries = parse_srt(srt_path)
    if not entries:
        print(f"  警告：SRT 解析失败或为空，跳过该视频：{srt_path}")
        return

    segments = parse_segments_config(seg_cfg_path)
    if not segments:
        print(f"  警告：segments 配置为空或解析失败，跳过该视频：{seg_cfg_path}")
        return

    # 输出目录：out/<视频stem>/
    video_out_dir = os.path.join(OUT_ROOT, base_name)
    os.makedirs(video_out_dir, exist_ok=True)

    for seg in segments:
        seg_id = seg["seg_id"]
        label = seg["label"]
        start_idx = seg["start_idx"]
        end_idx = seg["end_idx"]

        if start_idx not in entries or end_idx not in entries:
            print(
                f"  警告：分段 {seg_id}-{label} 使用的字幕编号 "
                f"{start_idx} 或 {end_idx} 不存在于 SRT，已跳过。"
            )
            continue

        start_sec = entries[start_idx][0]
        end_sec = entries[end_idx][1]

        if end_sec <= start_sec:
            print(
                f"  警告：分段 {seg_id}-{label} 结束时间 <= 开始时间 "
                f"({start_sec:.3f} >= {end_sec:.3f})，已跳过。"
            )
            continue

        safe_label = safe_name(label)
        out_filename = f"{seg_id:02d}_{safe_label}.mp4"
        out_path = os.path.join(video_out_dir, out_filename)

        print(
            f"  分段 {seg_id:02d} [{label}]  ->  字幕 {start_idx}-{end_idx} "
            f"({start_sec:.3f}s ~ {end_sec:.3f}s)"
        )

        ok = run_ffmpeg_cut(video_path, out_path, start_sec, end_sec)
        if not ok:
            print(f"  分段 {seg_id:02d} [{label}] 裁剪失败。")
        else:
            print(f"  分段 {seg_id:02d} [{label}] 已输出：{out_filename}")


def main():
    if not os.path.isdir(IN_ROOT):
        print(f"错误：找不到输入目录：{IN_ROOT}")
        return

    os.makedirs(OUT_ROOT, exist_ok=True)

    # 遍历 in 根目录下的所有 mp4（不再按“品类子目录”）
    files = os.listdir(IN_ROOT)
    mp4_files = [f for f in files if f.lower().endswith(".mp4")]

    if not mp4_files:
        print("输入目录下没有 mp4 文件。")
        return

    for mp4_name in mp4_files:
        video_path = os.path.join(IN_ROOT, mp4_name)
        process_single_video(video_path)

    print("\n全部处理完毕。")


if __name__ == "__main__":
    main()
