import os
import random
import json
from moviepy.editor import VideoFileClip, AudioFileClip, CompositeAudioClip, concatenate_videoclips, afx
from moviepy.video.fx.all import resize, crop

# Config
BASE_DIR = r"c:\auto_cutting_video"
MUSIC_DIR = os.path.join(BASE_DIR, "背景音乐")
VOICE_DIR = os.path.join(BASE_DIR, "文案脚本（口播内容）")
FOOTAGE_DIR = os.path.join(BASE_DIR, "实拍素材")
OUTPUT_DIR = BASE_DIR 
TAGS_FILE = os.path.join(BASE_DIR, "video_tags.json")

TARGET_SIZE = (1080, 1920) # 9:16 Vertical
CLIP_DURATION_RANGE = (2.0, 4.0) # Duration of each cut
MUSIC_VOLUME = 0.15

# Assets Mapping
PAIRS = [
    {
        "voice": "1月30日_shrinked.WAV",
        "music": "deadman.WAV",
        "output": "video_output_semantic_1.mp4"
    },
    {
        "voice": "1月30日1_shrinked.WAV",
        "music": "say it right.WAV",
        "output": "video_output_semantic_2.mp4"
    },
    {
        "voice": "1月30日2_shrinked.WAV",
        "music": "慵懒穿搭(1).WAV",
        "output": "video_output_semantic_3.mp4"
    }
]

class VideoSelector:
    def __init__(self, tags_file):
        with open(tags_file, 'r', encoding='utf-8') as f:
            self.metadata = json.load(f)
        
        # Organize by type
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
        
        # Track usage to avoid repetition within a video
        # usage key: f"{video_id}_{filename}_{start_int}" (rough tracking)
        self.used_intersections = []

    def reset_usage(self):
        self.used_intersections = []

    def get_clip(self, preferred_type, min_duration=2.0):
        # 1. Try preferred type
        candidates = self.by_type.get(preferred_type, [])
        random.shuffle(candidates)
        
        for cand in candidates:
            if self._is_usable(cand):
                self._mark_used(cand)
                return cand
        
        # 2. Fallback: try 'full_body' if preferred was different
        if preferred_type != 'full_body':
             candidates = self.by_type.get('full_body', [])
             random.shuffle(candidates)
             for cand in candidates:
                if self._is_usable(cand):
                    self._mark_used(cand)
                    return cand

        # 3. Fallback: Any available
        all_cands = []
        for k in self.by_type:
            all_cands.extend(self.by_type[k])
        random.shuffle(all_cands)
        for cand in all_cands:
             if self._is_usable(cand):
                self._mark_used(cand)
                return cand
        
        # 4. Last resort (reuse allowed if we ran out of unique footage)
        return random.choice(all_cands)

    def _is_usable(self, candidate):
        # Check if this candidate overlaps significantly with any used range
        # Simple string check for now since we usually pick the whole tag or random chunk
        # Actually simpler: just ensure we don't pick the *exact same tag object* again 
        # But we need to be careful if we subclip.
        # For simplicity in this version: Once a "semantic tag block" is used, discard it for this video.
        return candidate not in self.used_intersections

    def _mark_used(self, candidate):
        self.used_intersections.append(candidate)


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
    print("Starting SEMANTIC video generation...")
    selector = VideoSelector(TAGS_FILE)

    for i, item in enumerate(PAIRS):
        print(f"Processing Video {i+1}: {item['output']}...")
        selector.reset_usage() # Reset usage tracker for new video
        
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
        if music_clip.duration < total_duration:
            music_clip = afx.audio_loop(music_clip, duration=total_duration + 5) # +5 buffer
        
        music_clip = music_clip.subclip(0, total_duration)
        music_clip = music_clip.volumex(MUSIC_VOLUME)
        
        # Explicit composite to ensure mixing works
        final_audio = CompositeAudioClip([music_clip, voice_clip])
        
        # 2. Prepare Video Content (Semantic Logic)
        clips = []
        current_duration = 0
        
        while current_duration < total_duration:
            # Determine phase
            progress = current_duration / total_duration
            
            if progress < 0.3:
                # Intro -> Full Body
                target_type = "full_body"
            elif progress < 0.8:
                # Body -> Detail/Feature
                # Randomize slightly between detail and feature
                target_type = random.choice(["detail", "feature"])
            else:
                # Outro -> Full Body (or Pose)
                target_type = "full_body"
                
            # Get candidate metadata
            cand = selector.get_clip(target_type)
            
            # Load actual file
            f_path = os.path.join(FOOTAGE_DIR, cand['filename'])
            src_clip = VideoFileClip(f_path)
            
            # Determine usable duration from tag
            tag_duration = cand['end'] - cand['start']
            
            # Determine needed duration
            remaining = total_duration - current_duration
            
            # Ideally we want 2-4 seconds
            desired_len = random.uniform(*CLIP_DURATION_RANGE)
            if desired_len > remaining:
                desired_len = remaining
            
            # If tag is too short, take all of it. If tag is long, take random subclip within tag range.
            if tag_duration <= desired_len:
                final_len = tag_duration
                start_t = cand['start']
            else:
                final_len = desired_len
                # Random start within tag
                max_start_offset = tag_duration - final_len
                offset = random.uniform(0, max_start_offset)
                start_t = cand['start'] + offset
            
            sub = src_clip.subclip(start_t, start_t + final_len)
            sub = process_video_clip(sub, None, TARGET_SIZE)
            
            clips.append(sub)
            current_duration += final_len
            
        final_video = concatenate_videoclips(clips, method="compose")
        final_video = final_video.set_audio(final_audio)
        final_video = final_video.set_duration(total_duration)
        
        # 3. Write Output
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

    print("All SEMANTIC videos generated.")

if __name__ == "__main__":
    main()
