# extract_audio_16k.py
# 作用：遍历 C:\cutting video\in 目录下所有 .mp4 文件，
#      为每个视频提取一条符合豆包 ASR 要求的 16k 单声道 WAV 音频

import subprocess
import pathlib

# 1. 输入视频所在文件夹
IN_DIR = r"C:\cutting video\in"

# 2. ffmpeg 可执行文件名（已加入环境变量就保持 "ffmpeg"）
FFMPEG_BIN = "ffmpeg"


def extract_one_video(video_path: pathlib.Path) -> None:
    """对单个 mp4 提取 16k 单声道 wav"""
    # 输出文件名：原名 + _16k_mono.wav
    out_wav = video_path.with_name(video_path.stem + "_16k_mono.wav")

    print(f"\n[INFO] 处理视频: {video_path.name}")
    print(f"[INFO] 输出音频: {out_wav.name}")

    cmd = [
        FFMPEG_BIN,
        "-y",                  # 覆盖同名输出文件
        "-i", str(video_path), # 输入
        "-vn",                 # 不要视频流
        "-acodec", "pcm_s16le",# 16bit PCM
        "-ac", "1",            # 单声道
        "-ar", "16000",        # 16k 采样率
        str(out_wav),
    ]

    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
        )
    except FileNotFoundError:
        print("[ERROR] 找不到 ffmpeg，可检查：")
        print("        1）是否已安装 ffmpeg")
        print("        2）是否已把 ffmpeg 加入环境变量，或把 FFMPEG_BIN 改成完整路径")
        return

    if result.returncode == 0:
        print("[OK] 提取成功")
    else:
        print("[ERROR] 提取失败，ffmpeg 输出如下：")
        print(result.stdout)


def main():
    in_dir = pathlib.Path(IN_DIR)
    if not in_dir.exists():
        print(f"[ERROR] 输入文件夹不存在: {IN_DIR}")
        return

    # 找出所有 .mp4（不区分大小写）
    videos = sorted([p for p in in_dir.iterdir()
                     if p.is_file() and p.suffix.lower() == ".mp4"])

    if not videos:
        print(f"[WARN] 在 {IN_DIR} 里没有找到任何 .mp4 文件")
        return

    print(f"[INFO] 在 {IN_DIR} 找到 {len(videos)} 个 mp4 文件，开始批量提取音频...")

    for v in videos:
        extract_one_video(v)

    print("\n[INFO] 所有视频处理完成。")


if __name__ == "__main__":
    main()
