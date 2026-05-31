import os
import subprocess
import datetime
import sys
import re

def convert_videos(source_dir):
    # 1. 创建以“日期-时间”命名的输出根目录
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    output_root = os.path.join(source_dir, f"Converted_{timestamp}")
    
    print(f"当前工作目录: {source_dir}")
    print(f"转换结果将存放在: {output_root}")
    
    # 支持的视频后缀
    video_extensions = ('.mov', '.mp4', '.mkv', '.avi', '.m4v', '.flv', '.wmv')
    
    files_to_convert = []

    # 2. 遍历文件夹
    for root, dirs, files in os.walk(source_dir):
        # 排除掉转换输出目录，防止死循环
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

    # 3. 执行转换
    for root, file in files_to_convert:
        input_path = os.path.join(root, file)
        
        # 保持原有子文件夹结构
        rel_path = os.path.relpath(root, source_dir)
        target_dir = os.path.join(output_root, rel_path)
        
        if not os.path.exists(target_dir):
            os.makedirs(target_dir)
        
        # --- 核心修改点：将后缀名改为 .mp4 ---
        file_name_no_ext = os.path.splitext(file)[0]
        output_path = os.path.join(target_dir, file_name_no_ext + ".mp4")
        
        if os.path.exists(output_path):
            print(f"[跳过] {file_name_no_ext}.mp4 已存在")
            skipped_count += 1
            continue
        
        print(f"[转换中] {file} -> MP4 ...")
        
        # FFmpeg 参数：H.264 编码, CRF 18, 自动混音双声道
        cmd = [
            'ffmpeg', '-n', '-i', input_path,
            '-c:v', 'libx264', '-crf', '18', '-preset', 'slow',
            '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-ac', '2', '-b:a', '192k',
            output_path
        ]
        
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            converted_count += 1
            print(f"    -> 成功")
        except subprocess.CalledProcessError:
            print(f"    [错误] 转换失败: {file}")

    print("-" * 50)
    print(f"处理完成！成功: {converted_count}, 跳过: {skipped_count}")

if __name__ == "__main__":
    if sys.platform.startswith('win'):
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    
    current_folder = os.path.dirname(os.path.abspath(__file__))
    convert_videos(current_folder)