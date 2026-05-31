import librosa

p = r"c:\cutting video\AutoCut-Ecomm\assets\bgm_templates\bgm_013.mp3"
y, sr = librosa.load(p, sr=None)
on = librosa.frames_to_time(librosa.onset.onset_detect(y=y, sr=sr), sr=sr).tolist()
_, bf = librosa.beat.beat_track(y=y, sr=sr)
bt = librosa.frames_to_time(bf, sr=sr).tolist()
total = float(librosa.get_duration(y=y, sr=sr))

raw = sorted(set(round(x, 3) for x in ([0.0] + on + bt + [total]) if 0 <= x <= total))
min_gap = 0.45
pts = [0.0]
for x in raw[1:]:
    if x - pts[-1] >= min_gap:
        pts.append(x)
if pts[-1] < total:
    pts.append(round(total, 3))

print(len(pts))
print(round(total, 3))
