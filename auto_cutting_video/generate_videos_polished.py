import os
import random
import json
import numpy as np
from moviepy.editor import VideoFileClip, AudioFileClip, CompositeAudioClip, concatenate_videoclips, afx, vfx
from moviepy.video.fx.all import resize, crop, colorx, lum_contrast

# Config
BASE_DIR = r"c:\auto_cutting_video"
MUSIC_DIR = os.path.join(BASE_DIR, "背景音乐")
VOICE_DIR = os.path.join(BASE_DIR, "文案脚本（口播内容）")
FOOTAGE_DIR = os.path.join(BASE_DIR, "实拍素材")
OUTPUT_DIR = BASE_DIR 
TAGS_FILE = os.path.join(BASE_DIR, "video_tags.json")

TARGET_SIZE = (1080, 1920) # 9:16 Vertical
# FASTER PACING: 1.5s to 3.0s
CLIP_DURATION_RANGE = (1.5, 3.0) 
MUSIC_VOLUME = 0.15

# Assets Mapping
PAIRS = [
    {
        "voice": "1月30日_shrinked.WAV",
        "music": "deadman.WAV",
        "output": "video_output_polished_1.mp4"
    },
    {
        "voice": "1月30日1_shrinked.WAV",
        "music": "say it right.WAV",
        "output": "video_output_polished_2.mp4"
    },
    {
        "voice": "1月30日2_shrinked.WAV",
        "music": "慵懒穿搭(1).WAV",
        "output": "video_output_polished_3.mp4"
    }
]

class VideoSelector:
    def __init__(self, tags_file):
        with open(tags_file, 'r', encoding='utf-8') as f:
            self.metadata = json.load(f)
        
        self.by_type = {}
        for item in self.metadata:
            fname = item['filename']
            for tag in item['tags']:
                t_type = tag['type']
                if t_type not in self.by_type:
                    self.by_type[t_type] = []
                self.by_type[t_type].append({
                    'filename': fname,
                    'start': tag['start'],
                    'end': tag['end'],
                    'desc': tag['desc']
                })
        
        self.used_intersections = []

    def reset_usage(self):
        self.used_intersections = []

    def get_clip(self, preferred_type):
        # 1. Preferred
        candidates = self.by_type.get(preferred_type, [])
        # Strict shuffle
        random.shuffle(candidates)
        
        for cand in candidates:
            # Simple unique check
            if self._is_usable(cand):
                self._mark_used(cand)
                return cand
        
        # 2. Fallback (Full Body)
        if preferred_type != 'full_body':
             candidates = self.by_type.get('full_body', [])
             random.shuffle(candidates)
             for cand in candidates:
                if self._is_usable(cand):
                    self._mark_used(cand)
                    return cand

        # 3. Any (Last resort)
        all_cands = []
        for k in self.by_type:
            all_cands.extend(self.by_type[k])
        
        # If we used everything, we might need to reset or just pick random
        # Ideally we pick one that was used longest ago? 
        # For now, just random choice of any allowed
        return random.choice(all_cands)

    def _is_usable(self, candidate):
        # Allow reuse if we're desperate, but try to avoid immediate repeat?
        # The simplest constraint: just don't pick the EXACT same segment index if possible?
        # But our list is small. Let's rely on the shuffle order and only mark used.
        # If we run out of unique 'candidates', we might crash or return None?
        # My logic above returns random.choice if loops fail, so it's safe.
        # But we want to prefer unused.
        return candidate not in self.used_intersections

    def _mark_used(self, candidate):
        self.used_intersections.append(candidate)


def apply_polish_fx(clip, target_size, duration):
    """
    Applies static zoom (tight framing) and color grading.
    Dynamic zoom caused rendering errors, so we focus on tight cropping + color + pacing.
    """
    w, h = clip.size
    target_w, target_h = target_size
    
    # 1. Scaling to fill target (Base)
    scale_base = max(target_w / w, target_h / h)
    base_w = int(w * scale_base)
    base_h = int(h * scale_base)
    
    clip_base = clip.resize((base_w, base_h))
    
    # 2. Tighter Crop (Static Zoom 1.1x) to focus attention
    # We crop a window of target_size from the center of the resized clip
    # But wait, clip_base is already > target_size usually? 
    # Be safe: Resize clip to be slightly LARGER than target (1.1x)
    zoom_factor = 1.1
    zoomed_w = int(base_w * zoom_factor)
    zoomed_h = int(base_h * zoom_factor)
    
    clip_zoom = clip_base.resize((zoomed_w, zoomed_h))
    
    # Center crop to exact target_size
    x_center = zoomed_w // 2
    y_center = zoomed_h // 2
    x1 = x_center - target_w // 2
    y1 = y_center - target_h // 2
    
    final_clip = clip_zoom.crop(x1=x1, y1=y1, width=target_w, height=target_h)
    
    return final_clip

def process_polished_clip(clip, duration, target_size):
    if duration:
        clip = clip.subclip(0, duration)
    
    # 1. Color Grading
    # Saturation boost (1.2x) is safe and effective
    clip = clip.fx(colorx, 1.2)
    
    # 2. Framing
    clip = apply_polish_fx(clip, target_size, duration)
    
    return clip

def main():
    print("Starting POLISHED video generation...")
    selector = VideoSelector(TAGS_FILE)

    for i, item in enumerate(PAIRS):
        print(f"Processing Video {i+1}: {item['output']}...")
        selector.reset_usage() 
        
        voice_path = os.path.join(VOICE_DIR, item['voice'])
        music_path = os.path.join(MUSIC_DIR, item['music'])
        output_path = os.path.join(OUTPUT_DIR, item['output'])
        
        if not os.path.exists(voice_path) or not os.path.exists(music_path):
            continue

        # Audio
        voice_clip = AudioFileClip(voice_path)
        total_duration = voice_clip.duration
        
        music_clip = AudioFileClip(music_path)
        if music_clip.duration < total_duration:
            music_clip = afx.audio_loop(music_clip, duration=total_duration + 5)
        music_clip = music_clip.subclip(0, total_duration)
        music_clip = music_clip.volumex(MUSIC_VOLUME)
        final_audio = CompositeAudioClip([music_clip, voice_clip])
        
        # Video
        clips = []
        current_duration = 0
        
        while current_duration < total_duration:
            # Phase Logic
            progress = current_duration / total_duration
            if progress < 0.25:
                target_type = "full_body"
            elif progress < 0.8:
                target_type = random.choice(["detail", "feature"])
            else:
                target_type = "full_body"
                
            cand = selector.get_clip(target_type)
            
            f_path = os.path.join(FOOTAGE_DIR, cand['filename'])
            src_clip = VideoFileClip(f_path)
            
            tag_duration = cand['end'] - cand['start']
            remaining = total_duration - current_duration
            
            desired_len = random.uniform(*CLIP_DURATION_RANGE)
            if desired_len > remaining:
                desired_len = remaining
            
            if tag_duration <= desired_len:
                final_len = tag_duration
                start_t = cand['start']
            else:
                final_len = desired_len
                max_start_offset = tag_duration - final_len
                offset = random.uniform(0, max_start_offset)
                start_t = cand['start'] + offset
            
            # Extract subclip first
            sub = src_clip.subclip(start_t, start_t + final_len)
            
            # Apply Polish (Zoom + Color)
            sub = process_polished_clip(sub, final_len, TARGET_SIZE)
            
            clips.append(sub)
            current_duration += final_len
            
        final_video = concatenate_videoclips(clips, method="compose")
        final_video = final_video.set_audio(final_audio)
        final_video = final_video.set_duration(total_duration)
        
        final_video.write_videofile(
            output_path, 
            fps=30, 
            codec="libx264", 
            audio_codec="aac",
            threads=4,
            preset='medium' 
        )
        
        voice_clip.close()
        music_clip.close()
        print(f"Finished {item['output']}")

    print("All POLISHED videos generated.")

if __name__ == "__main__":
    main()
