import os
import sys

def verify():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    output_dirs = [d for d in os.listdir(current_dir) if d.startswith("Converted_GPU_")]
    if not output_dirs: return
    
    latest_output_dir = sorted(output_dirs)[-1]
    target_path = os.path.join(current_dir, latest_output_dir)
    
    # 修改校验逻辑：寻找转换后的 .mp4
    converted = []
    for root, dirs, files in os.walk(target_path):
        for f in files:
            if f.lower().endswith(".mp4"): converted.append(f)
            
    print(f"\n【校验结果】文件夹: {latest_output_dir}")
    print(f"成功产出 MP4 数量: {len(converted)}")

if __name__ == "__main__":
    verify()