import os
import subprocess
import datetime
import sys
import re

def convert_videos_gpu(source_dir):
    # 1. 创建输出目录（标记为 GPU 转换）
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    output_root = os.path.join(source_dir, f"Converted_GPU_{timestamp}")
    
    print(f"【GPU 加速模式】已检测到 RTX 3060")
    print(f"当前工作目录: {source_dir}")
    print(f"输出目录: {output_root}")
    
    video_extensions = ('.mov', '.mp4', '.mkv', '.avi', '.m4v', '.flv', '.wmv')
    
    files_to_convert = []
    # 避开已存在的转换文件夹
    for root, dirs, files in os.walk(source_dir):
        if "Converted_" in root:
            continue
        for file in files:
            if file.lower().endswith(video_extensions):
                files_to_convert.append((root, file))

    if not files_to_convert:
        print("未发现可转换的视频文件。")
        return

    if not os.path.exists(output_root):
        os.makedirs(output_root)

    converted_count = 0
    skipped_count = 0

    # 2. 核心转换逻辑
    for root, file in files_to_convert:
        input_path = os.path.join(root, file)
        rel_path = os.path.relpath(root, source_dir)
        target_dir = os.path.join(output_root, rel_path)
        
        if not os.path.exists(target_dir):
            os.makedirs(target_dir)
        
        file_name_no_ext = os.path.splitext(file)[0]
        
        # --- 核心修改点 1：后缀名改为 .mp4 ---
        output_path = os.path.join(target_dir, file_name_no_ext + ".mp4")
        
        if os.path.exists(output_path):
            print(f"[跳过] {file_name_no_ext}.mp4 已存在")
            skipped_count += 1
            continue
        
        print(f"[GPU 转码中] {file} -> MP4 ...")
        
        # RTX 3060 专用 FFmpeg 参数
        cmd = [
            'ffmpeg', '-n',
            '-hwaccel', 'cuda',        # 启用 CUDA 硬件加速解码
            '-i', input_path,
            '-c:v', 'h264_nvenc',      # 使用 NVIDIA GPU 编码器
            '-preset', 'p6',           # 调优预设：高质量
            '-rc', 'vbr',              # 动态比特率控制
            '-cq', '19',               # 质量系数（19 为高画质）
            '-pix_fmt', 'yuv420p',     # 移动端兼容性
            '-c:a', 'aac',
            '-ac', '2',                # 4声道自动混成双声道
            '-b:a', '192k',
            output_path                # --- 核心修改点 2：引用新的 .mp4 路径 ---
        ]
        
        try:
            # 运行并隐藏 FFmpeg 冗长日志
            subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            converted_count += 1
            print(f"    -> 成功")
        except subprocess.CalledProcessError as e:
            print(f"    [错误] 转换失败: {file}")

    print("-" * 50)
    print(f"GPU 任务执行完毕！")
    print(f"成功: {converted_count}, 跳过: {skipped_count}")

if __name__ == "__main__":
    if sys.platform.startswith('win'):
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    
    # 自动获取脚本所在位置
    current_folder = os.path.dirname(os.path.abspath(__file__))
    convert_videos_gpu(current_folder)