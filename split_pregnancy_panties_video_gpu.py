import os
import re
import subprocess
from typing import Dict, Tuple, List


# 是否优先使用 GPU（NVIDIA NVENC）
USE_GPU = True


def parse_time_to_seconds(time_str: str) -> float:
    """
    把 SRT 里的时间格式 00:00:00,183 转成秒（float）
    """
    hms, ms = time_str.split(',')
    hours, minutes, seconds = hms.split(':')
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
        with open(srt_path, 'r', encoding='utf-8-sig') as f:
            lines = f.readlines()
    except UnicodeDecodeError:
        with open(srt_path, 'r') as f:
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
            if '-->' not in time_line:
                i += 1
                continue

            start_str, end_str = [p.strip() for p in time_line.split('-->')]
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
    解析 xxx_segments.txt：
    每一行格式： 分段编号|分段名称|起始字幕编号|结束字幕编号
    例如： 01|钩子|1|4
    """
    segments = []

    try:
        with open(cfg_path, 'r', encoding='utf-8-sig') as f:
            lines = f.readlines()
    except UnicodeDecodeError:
        with open(cfg_path, 'r') as f:
            lines = f.readlines()

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            continue

        parts = line.split('|')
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
            # NVENC 的“恒定量化模式”，类似 CRF，18 基本是高质量
            "-rc",
            "constqp",
            "-qp",
            "18",
            "-preset",
            "p5",  # 介于速度和质量的折中，具体取值视 ffmpeg 版本而定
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


def process_single_video(
    category_out_dir: str,
    video_path: str,
    srt_path: str,
    seg_cfg_path: str,
):
    """
    处理单个视频：根据 segments 配置切成若干小视频。
    输出目录： out/类别名/原视频文件名(去扩展名)/ 若干片段 .
    """
    base_name = os.path.splitext(os.path.basename(video_path))[0]
    print(f"\n开始处理视频：{base_name}")

    entries = parse_srt(srt_path)
    if not entries:
        print(f"  警告：SRT 解析失败或为空，跳过该视频：{srt_path}")
        return

    segments = parse_segments_config(seg_cfg_path)
    if not segments:
        print(f"  警告：segments 配置为空或解析失败，跳过该视频：{seg_cfg_path}")
        return

    video_out_dir = os.path.join(category_out_dir, base_name)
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
    script_dir = os.path.dirname(os.path.abspath(__file__))
    in_root = os.path.join(script_dir, "in")
    out_root = os.path.join(script_dir, "out")

    if not os.path.isdir(in_root):
        print(f"错误：找不到输入目录：{in_root}")
        return

    os.makedirs(out_root, exist_ok=True)

    # 遍历 in/ 下的子目录（每个子目录可以视为一个“品类”/批次）
    for entry in os.listdir(in_root):
        category_path = os.path.join(in_root, entry)
        if not os.path.isdir(category_path):
            continue

        category_name = entry
        print(f"\n====== 处理子目录：{category_name} ======")

        category_out_dir = os.path.join(out_root, category_name)
        os.makedirs(category_out_dir, exist_ok=True)

        files = os.listdir(category_path)
        mp4_files = [f for f in files if f.lower().endswith(".mp4")]

        if not mp4_files:
            print("  该子目录下没有 mp4 文件，跳过。")
            continue

        for mp4_name in mp4_files:
            base_name, _ = os.path.splitext(mp4_name)
            video_path = os.path.join(category_path, mp4_name)
            srt_path = os.path.join(category_path, base_name + ".srt")
            seg_cfg_path = os.path.join(
                category_path, base_name + "_segments.txt"
            )

            if not os.path.isfile(srt_path):
                print(
                    f"\n  警告：视频 {mp4_name} 没有找到同名 SRT：{srt_path}，跳过。"
                )
                continue

            if not os.path.isfile(seg_cfg_path):
                print(
                    f"\n  警告：视频 {mp4_name} 没有找到 segments 配置："
                    f"{seg_cfg_path}，跳过。"
                )
                continue

            process_single_video(
                category_out_dir, video_path, srt_path, seg_cfg_path
            )

    print("\n全部处理完毕。")


if __name__ == "__main__":
    main()
