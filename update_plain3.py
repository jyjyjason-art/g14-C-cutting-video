import json
import subprocess
import shlex
import sys
import pathlib
from copy import deepcopy

# 运行前请先备份 draft_content.json
CLIP_PATHS = [
    r"C:\cutting video\out\id7405546505060273419&dz25&sc8&zz佳佳～（孕期）\01_钩子.mp4",
    r"C:\cutting video\out\id7412296057071226148&dz45&sc15&zz小金条妈妈（孕期）\02_同类商品缺点1.mp4",
    r"C:\cutting video\out\id7550982810556452153&dz14&sc5&zz施宝贝的妈妈\04_同类商品缺点1.mp4",
    r"C:\cutting video\out\id7555125344878578959&dz8&sc3&zz多米的饭饭（孕晚期）\03_同类商品缺点1.mp4",
    r"C:\cutting video\out\id7285531827446500663&dz3979&sc1304&zz小亦baby\01_钩子.mp4",
    r"C:\cutting video\out\id7417094406525701395&dz2790&sc1509&zz小金条妈妈（孕期）\08_优点5.mp4",
    r"C:\cutting video\out\id7549272463814790439&dz4247&sc2585&zz国庆妈妈（孕期）\12_优点8.mp4",
    r"C:\cutting video\out\id7553218966945844523&dz11&sc4&zz国庆妈妈（孕期）\05_优点4.mp4",
    r"C:\cutting video\out\id7555087928695819558&dz5&sc1&zz夏夏吖(孕期)\02_优点1.mp4",
    r"C:\cutting video\out\id7415827996633746688&dz20&sc3&zz小团圆麻麻（孕期带娃版）\05_优点4.mp4",
    r"C:\cutting video\out\id7285531827446500663&dz3979&sc1304&zz小亦baby\04_优点3.mp4",
    r"C:\cutting video\out\id7550982810556452153&dz14&sc5&zz施宝贝的妈妈\07_优点3.mp4",
    r"C:\cutting video\out\id7549272463814790439&dz4247&sc2585&zz国庆妈妈（孕期）\14_优点9.mp4",
    r"C:\cutting video\out\id7553218966945844523&dz11&sc4&zz国庆妈妈（孕期）\11_督促购买.mp4",
]

def probe_us(path: str) -> int:
    cmd = f'ffprobe -v error -select_streams v:0 -show_entries format=duration -of csv=p=0 "{path}"'
    out = subprocess.check_output(shlex.split(cmd), text=True).strip()
    return int(float(out) * 1_000_000)

def main():
    if len(sys.argv) != 2:
        print("用法: python update_plain3.py <draft_content.json>")
        return
    draft_path = pathlib.Path(sys.argv[1])
    obj = json.loads(draft_path.read_text(encoding="utf-8"))

    # 取模板
    if not obj.get("materials", {}).get("videos"):
        print("materials.videos 为空，无法取模板")
        return
    vid_tpl = deepcopy(obj["materials"]["videos"][0])
    seg_tpl = deepcopy(obj["tracks"][0]["segments"][0]) if obj.get("tracks") and obj["tracks"][0].get("segments") else {}

    videos = []
    segments = []
    t = 0
    for i, p in enumerate(CLIP_PATHS, 1):
        if not pathlib.Path(p).exists():
            print("未找到文件：", p); return
        dur = probe_us(p)
        vid_id = f"v{i:02d}"

        v = deepcopy(vid_tpl)
        v.update({
            "id": vid_id,
            "local_material_id": vid_id,
            "material_id": "",
            "material_name": pathlib.Path(p).name,
            "path": p.replace("\\", "/"),
            "duration": dur,
            "width": 1080,
            "height": 1920,
        })
        videos.append(v)

        s = deepcopy(seg_tpl)
        s.update({
            "material_id": vid_id,
            "target_timerange": {"start": t, "duration": dur},
            "source_timerange": {"start": 0, "duration": dur},
            "speed": 1.0,
            "visible": True,
            "volume": 1.0,
            "render_index": 0,
        })
        segments.append(s)
        t += dur

    # 更新 materials：保留视频，清空其他素材
    obj["materials"]["videos"] = videos
    for k in ["audios","texts","text_templates","stickers","effects","images","placeholders","drafts"]:
        if k in obj["materials"]:
            obj["materials"][k] = []

    # 只保留一个视频轨道
    track = deepcopy(obj["tracks"][0])
    track["segments"] = segments
    obj["tracks"] = [track]

    obj["duration"] = t
    obj["fps"] = 30.0
    obj.setdefault("canvas_config", {})
    obj["canvas_config"]["width"] = 1080
    obj["canvas_config"]["height"] = 1920

    draft_path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print("已写入，片段数：", len(segments), "总时长(微秒)：", t)

if __name__ == "__main__":
    main()
