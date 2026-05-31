# -*- coding: utf-8 -*-
# 遍历 C:\cutting\in（含子文件夹），将 >=MIN_SILENCE_LEN_MS 的静音按 KEEP_RATIO 压缩
# 输出到 C:\cutting\out，保持目录结构，文件名加 _shrinked

import os, sys
from pydub import AudioSegment
from pydub.silence import detect_silence
from pydub.utils import which

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IN_DIR   = os.path.join(BASE_DIR, "in")
OUT_DIR  = os.path.join(BASE_DIR, "out")

# 参数（按需改）
KEEP_RATIO = 1/3          # 静音保留比例（900ms->300ms）
MIN_SILENCE_LEN_MS = 300  # 仅处理 ≥300ms 的静音
SILENCE_THRESH_DBFS = -40 # 静音阈值：-35更敏感，-45更保守
MIN_KEEP_MS = 120         # 每段静音压缩后至少保留
CROSSFADE_MS = 5          # 拼接交叉淡化，防点击声
ADD_SUFFIX = True         # 输出是否加 _shrinked

SUPPORT_EXT = {".wav",".mp3",".m4a",".aac",".flac",".ogg",".wma"}

def is_audio(name): return os.path.splitext(name)[1].lower() in SUPPORT_EXT
def ensure_dir(p): os.makedirs(p, exist_ok=True)

def merge_intervals(iv):
    if not iv: return []
    iv = sorted(iv)
    m = [iv[0]]
    for s,e in iv[1:]:
        if s <= m[-1][1]: m[-1][1] = max(m[-1][1], e)
        else: m.append([s,e])
    return m

def out_path_for(in_abs):
    rel = os.path.relpath(in_abs, start=IN_DIR)
    base, ext = os.path.splitext(rel)
    if ADD_SUFFIX: rel = f"{base}_shrinked{ext or '.wav'}"
    return os.path.join(OUT_DIR, rel)

def process_one(infile, outfile):
    try:
        audio = AudioSegment.from_file(infile)
    except Exception as e:
        print(f"[失败:读入] {infile} -> {e}"); return

    sil = merge_intervals(detect_silence(
        audio, min_silence_len=MIN_SILENCE_LEN_MS, silence_thresh=SILENCE_THRESH_DBFS
    ))

    if not sil:
        ensure_dir(os.path.dirname(outfile))
        audio.export(outfile, format=(os.path.splitext(outfile)[1][1:] or "wav"))
        print(f"[复制] 无≥{MIN_SILENCE_LEN_MS}ms静音：{infile}"); return

    out = AudioSegment.silent(duration=0, frame_rate=audio.frame_rate)
    cur = 0
    for s,e in sil:
        if s > cur:
            seg = audio[cur:s]
            out = out.append(seg, crossfade=CROSSFADE_MS if len(out) and len(seg) else 0)
        dur = e - s
        keep = int(max(MIN_KEEP_MS, dur * KEEP_RATIO))
        seg = audio[s:s+keep]
        out = out.append(seg, crossfade=CROSSFADE_MS if len(out) and len(seg) else 0)
        cur = e
    if cur < len(audio):
        tail = audio[cur:]
        out = out.append(tail, crossfade=CROSSFADE_MS if len(out) and len(tail) else 0)

    ensure_dir(os.path.dirname(outfile))
    out.export(outfile, format=(os.path.splitext(outfile)[1][1:] or "wav"))
    print(f"[完成] {infile}")

def main():
    if which("ffmpeg") is None or which("ffprobe") is None:
        print("[警告] 未检测到 ffmpeg/ffprobe；若报错请修复 PATH。")
    if not os.path.exists(IN_DIR):
        print(f"[错误] 输入目录不存在：{IN_DIR}"); sys.exit(1)
    ensure_dir(OUT_DIR)

    total = sum(is_audio(n) for r,_,fs in os.walk(IN_DIR) for n in fs)
    print(f"[开始] 发现 {total} 个音频。输出到：{OUT_DIR}")
    if total == 0: return

    done = 0
    for r,_,fs in os.walk(IN_DIR):
        for n in fs:
            if not is_audio(n): continue
            infile  = os.path.join(r,n)
            outfile = out_path_for(infile)
            process_one(infile, outfile)
            done += 1
    print(f"[全部完成] {done}/{total}")

if __name__ == "__main__":
    main()
