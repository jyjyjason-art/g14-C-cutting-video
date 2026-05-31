import os
import subprocess

# ========= 需要按你自己的情况改的地方 =========
# 根目录：里面放你要处理的视频，或者视频所在的子文件夹
INPUT_ROOT = r"C:\cutting video\in"

# ffmpeg 命令名；如果你装好了 ffmpeg 并加到环境变量里，保持 "ffmpeg" 即可。
# 如果没加环境变量，可以写成 r"C:\ffmpeg\bin\ffmpeg.exe" 这样的绝对路径。
FFMPEG_BIN = "ffmpeg"
# ===========================================


def extract_wav_for_mp4(mp4_path: str):
    """
    给一个 mp4 路径，在同目录下生成同名的 wav（16k 单声道，适合 ASR）。
    例如：C:\...\123456.mp4 -> C:\...\123456.wav
    """
    base, _ = os.path.splitext(mp4_path)
    wav_path = base + ".wav"

    # 已经有 wav 了就跳过，避免重复转
    if os.path.exists(wav_path):
        print(f"[跳过] 已存在 wav：{wav_path}")
        return

    # 构造 ffmpeg 命令
    cmd = [
        FFMPEG_BIN,
        "-y",               # 覆盖输出（万一已经存在）
        "-i", mp4_path,     # 输入文件
        "-vn",              # 不要视频
        "-acodec", "pcm_s16le",  # 16bit PCM
        "-ac", "1",         # 单声道
        "-ar", "16000",     # 16k 采样率
        wav_path,
    ]

    print(f"[开始] 抽取音频：{mp4_path}")
    try:
        subprocess.run(cmd, check=True)
        print(f"[完成] 生成 wav：{wav_path}")
    except subprocess.CalledProcessError as e:
        print(f"[错误] ffmpeg 执行失败：{e}")


def main():
    if not os.path.exists(INPUT_ROOT):
        print(f"[错误] 找不到目录：{INPUT_ROOT}")
        return

    # 支持两种情况：
    # 1）mp4 直接丢在 INPUT_ROOT 下面
    # 2）INPUT_ROOT 下面是一堆子文件夹，mp4 在子文件夹里
    #  （只遍历一层子目录，不会无限递归）
    entries = os.listdir(INPUT_ROOT)
    if not entries:
        print(f"[提示] 目录为空：{INPUT_ROOT}")
        return

    for name in entries:
        path = os.path.join(INPUT_ROOT, name)

        # 情况一：直接是 mp4 文件
        if os.path.isfile(path) and name.lower().endswith(".mp4"):
            extract_wav_for_mp4(path)

        # 情况二：是子文件夹，里面有 mp4
        elif os.path.isdir(path):
            sub_files = os.listdir(path)
            for f in sub_files:
                if f.lower().endswith(".mp4"):
                    mp4_path = os.path.join(path, f)
                    extract_wav_for_mp4(mp4_path)

    print("\n[全部处理完成]")


if __name__ == "__main__":
    main()
