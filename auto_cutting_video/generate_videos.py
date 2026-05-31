import os
import random
from moviepy.editor import VideoFileClip, AudioFileClip, CompositeAudioClip, concatenate_videoclips, afx
from moviepy.video.fx.all import resize, crop

# Config
BASE_DIR = r"c:\auto_cutting_video"
MUSIC_DIR = os.path.join(BASE_DIR, "背景音乐")
VOICE_DIR = os.path.join(BASE_DIR, "文案脚本（口播内容）")
FOOTAGE_DIR = os.path.join(BASE_DIR, "实拍素材")
OUTPUT_DIR = BASE_DIR # Output to root for easy access

TARGET_SIZE = (1080, 1920) # 9:16 Vertical
CLIP_DURATION_RANGE = (2, 4) # Duration of each cut in seconds
MUSIC_VOLUME = 0.15

# Assets Mapping
PAIRS = [
    {
        "voice": "1月30日_shrinked.WAV",
        "music": "deadman.WAV",
        "output": "video_output_1.mp4"
    },
    {
        "voice": "1月30日1_shrinked.WAV",
        "music": "say it right.WAV",
        "output": "video_output_2.mp4"
    },
    {
        "voice": "1月30日2_shrinked.WAV",
        "music": "慵懒穿搭(1).WAV",
        "output": "video_output_3.mp4"
    }
]

def get_files(directory, extensions):
    return [os.path.join(directory, f) for f in os.listdir(directory) if f.endswith(extensions)]

def process_video_clip(clip, duration, target_size):
    """Resizes and crops a clip to fill target_size centrally."""
    w, h = clip.size
    target_w, target_h = target_size
    
    # Scale to fill
    scale = max(target_w / w, target_h / h)
    new_w = int(w * scale)
    new_h = int(h * scale)
    
    clip = clip.resize((new_w, new_h))
    
    # Center crop
    x1 = (new_w - target_w) // 2
    y1 = (new_h - target_h) // 2
    
    clip = clip.crop(x1=x1, y1=y1, width=target_w, height=target_h)
    
    if duration:
        clip = clip.subclip(0, duration)
        
    return clip

def main():
    print("Starting video generation...")
    
    # Load all footage paths
    footage_files = get_files(FOOTAGE_DIR, (".mp4", ".MOV"))
    if not footage_files:
        print("No footage found!")
        return

    for i, item in enumerate(PAIRS):
        print(f"Processing Video {i+1}: {item['output']}...")
        
        voice_path = os.path.join(VOICE_DIR, item['voice'])
        music_path = os.path.join(MUSIC_DIR, item['music'])
        output_path = os.path.join(OUTPUT_DIR, item['output'])
        
        if not os.path.exists(voice_path):
            print(f"Voice file not found: {voice_path}")
            continue
        if not os.path.exists(music_path):
            print(f"Music file not found: {music_path}")
            continue

        # 1. Prepare Audio
        voice_clip = AudioFileClip(voice_path)
        total_duration = voice_clip.duration
        
        music_clip = AudioFileClip(music_path)
        # Loop music if shorter, or subclip if longer
        if music_clip.duration < total_duration:
            music_clip = afx.audio_loop(music_clip, duration=total_duration)
        else:
            music_clip = music_clip.subclip(0, total_duration)
            
        music_clip = music_clip.volumex(MUSIC_VOLUME)
        
        final_audio = CompositeAudioClip([voice_clip, music_clip])
        
        # 2. Prepare Video Content
        clips = []
        current_duration = 0
        
        # Keep picking random clips until we fill the duration
        while current_duration < total_duration:
            # Pick random file
            f_path = random.choice(footage_files)
            src_clip = VideoFileClip(f_path)
            
            # Determine segment length
            needed = total_duration - current_duration
            seg_len = random.uniform(*CLIP_DURATION_RANGE)
            if seg_len > needed:
                seg_len = needed
            
            # Pick random start point
            max_start = max(0, src_clip.duration - seg_len)
            start_t = random.uniform(0, max_start)
            
            sub = src_clip.subclip(start_t, start_t + seg_len)
            
            # Resize/Crop to vertical
            sub = process_video_clip(sub, None, TARGET_SIZE)
            
            clips.append(sub)
            current_duration += seg_len
            
            # Close source to save memory? MoviePy handles this somewhat but good to be careful
            # actually we need src_clip open for subclip to render, so we close later or rely on GC
            
        final_video = concatenate_videoclips(clips, method="compose")
        final_video = final_video.set_audio(final_audio)
        final_video = final_video.set_duration(total_duration)
        
        # 3. Write Output
        final_video.write_videofile(
            output_path, 
            fps=30, 
            codec="libx264", 
            audio_codec="aac",
            threads=4
        )
        
        # Cleanup
        voice_clip.close()
        music_clip.close()
        # final_video.close() # Can sometimes cause issues if called too early, let script end handle it
        print(f"Finished {item['output']}")

    print("All videos generated.")

if __name__ == "__main__":
    main()
