# -*- coding: utf-8 -*-
"""
视频重组脚本 - 从拆分好的带货视频片段中，按语义连贯性重新组合生成新视频
"""

import json
import os
import random
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from collections import defaultdict

# ============================================================
# 配置
# ============================================================
BASE_DIR = Path(r"c:\cutting video\out\有痕孕~1")
OUTPUT_DIR = BASE_DIR / "重组合成"
PLAN_DIR = OUTPUT_DIR / "方案明细"
MAX_DURATION = 60.0  # 秒
MIN_SOURCES = 5      # 每个重组视频至少来自几个不同源

# 不可用的文件夹（空clips或非产品内容）
EXCLUDED_FOLDERS = {
    "id6853bf610000000017033451&pl&sc&zz半夏蜜糖",
    "id6873629c0000000022033f60&pl&sc&zz半夏蜜糖",
    "id6892f03b00000000230289d2&pl&sc&zz半夏蜜糖",
    "id684d24d500000000230035c8&pl&sc&zz半夏蜜糖",
    "id68870d5d000000002400c7d2&pl&sc&zz半夏蜜糖",
}

# ============================================================
# 语义主题定义 - 关键词匹配
# ============================================================
SEMANTIC_THEMES = {
    "面料透气": ["轻薄", "透气", "不闷热", "薄款", "冰凉", "凉感", "凉爽", "单层"],
    "弹力大": ["弹性", "弹力", "包住肚子", "富余的空间", "富足的空间", "包裹"],
    "穿到生": ["穿到生", "不需要换尺码", "不需要再换尺码", "中间不需要换", "孕早期到孕后期", "一件穿到生"],
    "无调节扣": ["调节扣", "没有调节扣", "无束缚", "不会勒", "不勒", "不勒肚子", "不勒胃"],
    "不掉裆": ["掉裆", "掉档", "服帖", "服贴", "高腰", "不往下滑", "不会往下"],
    "面料哑光": ["哑光", "不反光", "不发亮", "隐形缝线", "雾面", "不透"],
    "颜色百搭": ["颜色", "百搭", "浅灰色", "蓝色", "灰紫色", "深灰色", "不撞色", "色差"],
    "长度合适": ["五分", "九分", "不压身高", "小个子", "高个子", "膝盖", "长度"],
    "运动自如": ["瑜伽", "健身", "运动", "下蹲", "骑行"],
    "洗护方便": ["洗过", "不变形", "不掉色", "容易干", "不起球"],
    "性价比": ["价格", "实惠", "物尽其用", "划算", "不贵"],
    "产检方便": ["产检", "胎心", "b超", "b 超"],
    "月子可穿": ["月子", "生完", "剖腹产", "顺产"],
    "对比竞品": ["以前买的", "低腰", "勒痕", "有些孕妇裤", "有些姐妹", "宽松的裤子", "阔腿裤", "裙子"],
    "搭配建议": ["T恤", "t恤", "裙子", "搭配", "出门", "逛超市", "丢垃圾", "安全裤"],
    "身材焦虑": ["显瘦", "臃肿", "身材焦虑", "显眼"],
    "安全感": ["安全感", "包裹感"],
}


def extract_themes(text: str) -> set:
    """从文案文本中提取语义主题集合"""
    themes = set()
    text_lower = text.lower()
    for theme, keywords in SEMANTIC_THEMES.items():
        for kw in keywords:
            if kw.lower() in text_lower:
                themes.add(theme)
                break
    return themes


# ============================================================
# 数据加载
# ============================================================
def load_all_clips() -> dict:
    """
    加载所有可用的clips数据
    返回: {source_id: [clip_dict, ...]}
    其中每个clip_dict新增 'source_id', 'themes', 'abs_file' 字段
    """
    all_clips = {}
    
    for folder in BASE_DIR.iterdir():
        if not folder.is_dir():
            continue
        if folder.name in EXCLUDED_FOLDERS:
            continue
        
        # 找JSON文件
        json_files = list(folder.glob("*_clips.json"))
        if not json_files:
            continue
        
        with open(json_files[0], "r", encoding="utf-8") as f:
            data = json.load(f)
        
        clips = data.get("clips", [])
        if not clips:
            continue
        
        source_id = folder.name
        enriched_clips = []
        
        for clip in clips:
            # 构建绝对路径
            clip_filename = clip["file"].split("\\")[-1]
            abs_file = folder / clip_filename
            
            if not abs_file.exists():
                print(f"  [WARN] 文件不存在: {abs_file}")
                continue
            
            clip["source_id"] = source_id
            clip["themes"] = extract_themes(clip.get("text", ""))
            clip["abs_file"] = str(abs_file)
            enriched_clips.append(clip)
        
        if enriched_clips:
            all_clips[source_id] = enriched_clips
    
    return all_clips


def get_clips_by_label(all_clips: dict) -> dict:
    """
    按label分组所有clips
    返回: {label_base: [clip, ...]}  其中 label_base 如 "优点", "钩子", "督促购买" 等
    """
    by_label = defaultdict(list)
    for source_id, clips in all_clips.items():
        for clip in clips:
            label = clip["label"]
            # 将 优点1, 优点2... 统一归为 "优点"
            # 将 同类商品缺点1, 同类商品缺点2... 统一归为 "同类商品缺点"
            base_label = label.rstrip("0123456789")
            by_label[base_label].append(clip)
    return dict(by_label)


# ============================================================
# 组合生成器
# ============================================================
def select_clip(candidates: list, used_sources: set, used_themes: set,
                max_duration: float, prefer_short: bool = False) -> dict | None:
    """
    从候选clip列表中选择一个：
    1. 优先选择来自未使用过的source
    2. 语义主题不与已使用的重复
    3. 时长不超过剩余可用时长
    """
    # 过滤掉超时长的
    valid = [c for c in candidates if c["duration_s"] <= max_duration]
    if not valid:
        return None
    
    # 按新source优先 + 语义不重叠优先排序
    def score(c):
        new_source = 1 if c["source_id"] not in used_sources else 0
        theme_overlap = len(c["themes"] & used_themes)
        # 高分更优先
        return (new_source, -theme_overlap, -c["duration_s"] if prefer_short else 0)
    
    valid.sort(key=score, reverse=True)
    
    # 取得分最高的候选组（同分随机选）
    best_score = score(valid[0])
    top_candidates = [c for c in valid if score(c) == best_score]
    
    return random.choice(top_candidates)


def generate_combination(all_clips: dict, by_label: dict, structure: str,
                         used_clip_ids: set, seed: int = None) -> list | None:
    """
    按指定结构生成一个组合方案
    
    structure: 'A' 或 'B'
    结构A: 钩子 → 优点×2~3 → 同类商品缺点×0~1 → 个人感受 → 穿搭意见 → 督促购买
    结构B: 个人感受 → 优点×2~3 → 同类商品缺点×0~1 → 穿搭意见 → 督促购买
    
    返回: [clip_dict, ...] 或 None（如果无法满足约束）
    """
    if seed is not None:
        random.seed(seed)
    
    selected = []
    used_sources = set()
    used_themes = set()
    remaining = MAX_DURATION
    
    def pick(label_base, required=True):
        nonlocal remaining
        candidates = [c for c in by_label.get(label_base, [])
                      if c["clip_id"] not in used_clip_ids]
        if not candidates:
            return required is False  # 如果不是必须的，跳过也OK
        
        clip = select_clip(candidates, used_sources, used_themes, remaining)
        if clip is None:
            return required is False
        
        selected.append(clip)
        used_sources.add(clip["source_id"])
        used_themes.update(clip["themes"])
        used_clip_ids.add(clip["clip_id"] + "_" + clip["source_id"])
        remaining -= clip["duration_s"]
        return True
    
    def pick_multiple(label_base, min_count, max_count):
        nonlocal remaining
        count = 0
        for _ in range(max_count):
            candidates = [c for c in by_label.get(label_base, [])
                          if c["clip_id"] + "_" + c["source_id"] not in used_clip_ids]
            if not candidates:
                break
            
            clip = select_clip(candidates, used_sources, used_themes, remaining)
            if clip is None:
                break
            
            selected.append(clip)
            used_sources.add(clip["source_id"])
            used_themes.update(clip["themes"])
            used_clip_ids.add(clip["clip_id"] + "_" + clip["source_id"])
            remaining -= clip["duration_s"]
            count += 1
        
        return count >= min_count
    
    # 根据结构执行选择
    if structure == "A":
        # 钩子 → 优点×2~3 → 同类商品缺点×0~1 → 个人感受 → 穿搭意见 → 督促购买
        if not pick("钩子"):
            return None
        if not pick_multiple("优点", 2, 3):
            return None
        pick("同类商品缺点", required=False)
        # 个人感受 可以匹配 "个人感受" 或 "个人情绪"
        got_feeling = pick("个人感受", required=False)
        if not got_feeling:
            pick("个人情绪", required=False)
        if not pick("穿搭意见"):
            return None
        if not pick("督促购买"):
            return None
    
    elif structure == "B":
        # 个人感受 → 优点×2~3 → 同类商品缺点×0~1 → 穿搭意见 → 督促购买
        got_feeling = pick("个人感受", required=False)
        if not got_feeling:
            if not pick("个人情绪"):
                return None
        if not pick_multiple("优点", 2, 3):
            return None
        pick("同类商品缺点", required=False)
        if not pick("穿搭意见"):
            return None
        if not pick("督促购买"):
            return None
    
    # 验证约束
    if len(used_sources) < MIN_SOURCES:
        # 尝试补充更多不同来源的优点片段
        needed = MIN_SOURCES - len(used_sources)
        for _ in range(needed):
            candidates = [c for c in by_label.get("优点", [])
                          if c["source_id"] not in used_sources
                          and c["clip_id"] + "_" + c["source_id"] not in used_clip_ids]
            if not candidates:
                break
            clip = select_clip(candidates, used_sources, used_themes, remaining)
            if clip is None:
                break
            # 在督促购买之前插入
            insert_pos = len(selected) - 1  # 在最后一个(督促购买)之前
            selected.insert(insert_pos, clip)
            used_sources.add(clip["source_id"])
            used_themes.update(clip["themes"])
            used_clip_ids.add(clip["clip_id"] + "_" + clip["source_id"])
            remaining -= clip["duration_s"]
    
    total_duration = sum(c["duration_s"] for c in selected)
    source_count = len(set(c["source_id"] for c in selected))
    
    if total_duration > MAX_DURATION:
        print(f"  [WARN] 总时长 {total_duration:.1f}s 超过 {MAX_DURATION}s 限制")
        return None
    
    if source_count < MIN_SOURCES:
        print(f"  [WARN] 仅来自 {source_count} 个源，不足 {MIN_SOURCES} 个")
        return None
    
    return selected


# ============================================================
# ffmpeg 拼接
# ============================================================
def probe_video(filepath: str) -> dict:
    """获取视频的编码参数"""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json",
        "-show_streams",
        str(filepath)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    info = json.loads(result.stdout)
    
    video_stream = None
    audio_stream = None
    for s in info.get("streams", []):
        if s["codec_type"] == "video" and video_stream is None:
            video_stream = s
        elif s["codec_type"] == "audio" and audio_stream is None:
            audio_stream = s
    
    return {
        "width": int(video_stream.get("width", 0)) if video_stream else 0,
        "height": int(video_stream.get("height", 0)) if video_stream else 0,
        "codec": video_stream.get("codec_name", "") if video_stream else "",
        "fps": video_stream.get("r_frame_rate", "") if video_stream else "",
        "pix_fmt": video_stream.get("pix_fmt", "") if video_stream else "",
        "audio_codec": audio_stream.get("codec_name", "") if audio_stream else "",
        "sample_rate": audio_stream.get("sample_rate", "") if audio_stream else "",
        "channels": int(audio_stream.get("channels", 0)) if audio_stream else 0,
    }


def concat_videos(clips: list, output_path: str):
    """
    使用ffmpeg拼接视频片段
    先检测参数是否一致，一致则无损concat，否则re-encode
    """
    # 检测所有片段参数
    print("  正在检测视频参数...")
    probes = []
    for clip in clips:
        p = probe_video(clip["abs_file"])
        probes.append(p)
        print(f"    {clip['clip_id']}: {p['width']}x{p['height']} {p['codec']} {p['fps']} {p['pix_fmt']}")
    
    # 检查参数是否一致
    ref = probes[0]
    all_same = all(
        p["width"] == ref["width"] and
        p["height"] == ref["height"] and
        p["codec"] == ref["codec"] and
        p["fps"] == ref["fps"] and
        p["pix_fmt"] == ref["pix_fmt"] and
        p["audio_codec"] == ref["audio_codec"] and
        p["sample_rate"] == ref["sample_rate"]
        for p in probes
    )
    
    if all_same:
        print("  ✓ 所有片段参数一致，使用无损concat拼接")
        _concat_demuxer(clips, output_path)
    else:
        print("  ⚠ 片段参数不一致，使用re-encode拼接（高质量CRF 18）")
        _concat_reencode(clips, output_path, ref)


def _concat_demuxer(clips: list, output_path: str):
    """无损concat demuxer拼接"""
    # 写入concat文件列表
    concat_file = os.path.join(os.path.dirname(output_path), "_concat_list.txt")
    with open(concat_file, "w", encoding="utf-8") as f:
        for clip in clips:
            # ffmpeg concat要求路径使用正斜杠
            safe_path = clip["abs_file"].replace("\\", "/")
            f.write(f"file '{safe_path}'\n")
    
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", concat_file,
        "-c", "copy",
        str(output_path)
    ]
    
    print(f"  执行: {' '.join(cmd[:6])}...")
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    
    if result.returncode != 0:
        print(f"  [ERROR] ffmpeg concat失败: {result.stderr[-500:]}")
        # 降级到re-encode
        print("  降级到re-encode模式...")
        ref = probe_video(clips[0]["abs_file"])
        _concat_reencode(clips, output_path, ref)
    else:
        print(f"  ✓ 无损拼接完成: {output_path}")
    
    # 清理临时文件
    if os.path.exists(concat_file):
        os.remove(concat_file)


def _concat_reencode(clips: list, output_path: str, ref_params: dict):
    """re-encode拼接，保持高质量"""
    # 构建filter_complex输入
    inputs = []
    filter_parts = []
    
    for i, clip in enumerate(clips):
        inputs.extend(["-i", clip["abs_file"]])
        # 统一分辨率和帧率
        filter_parts.append(
            f"[{i}:v]scale={ref_params['width']}:{ref_params['height']},"
            f"fps={ref_params['fps']},"
            f"format={ref_params['pix_fmt']}[v{i}]"
        )
    
    # video concat
    video_inputs = "".join(f"[v{i}]" for i in range(len(clips)))
    filter_parts.append(f"{video_inputs}concat=n={len(clips)}:v=1:a=0[outv]")
    
    # audio concat
    audio_inputs = "".join(f"[{i}:a]" for i in range(len(clips)))
    filter_parts.append(f"{audio_inputs}concat=n={len(clips)}:v=0:a=1[outa]")
    
    filter_complex = ";".join(filter_parts)
    
    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", filter_complex,
        "-map", "[outv]",
        "-map", "[outa]",
        "-c:v", "libx264",
        "-crf", "18",
        "-preset", "slow",
        "-c:a", "aac",
        "-b:a", "192k",
        str(output_path)
    ]
    
    print(f"  执行re-encode拼接...")
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    
    if result.returncode != 0:
        print(f"  [ERROR] ffmpeg re-encode失败:")
        print(result.stderr[-1000:])
    else:
        print(f"  ✓ Re-encode拼接完成: {output_path}")


# ============================================================
# 方案明细 TXT 生成
# ============================================================
def save_plan_txt(idx: int, structure: str, combo: list, output_video_name: str):
    """为每个重组视频保存一份方案明细 .txt 文件"""
    PLAN_DIR.mkdir(parents=True, exist_ok=True)

    txt_name = f"重组_{idx+1:02d}_结构{structure}_方案明细.txt"
    txt_path = PLAN_DIR / txt_name

    total_dur = sum(c["duration_s"] for c in combo)
    sources = sorted(set(c["source_id"] for c in combo))
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = []
    lines.append(f"{'='*60}")
    lines.append(f"  重组视频方案明细")
    lines.append(f"{'='*60}")
    lines.append(f"")
    lines.append(f"输出文件:  {output_video_name}")
    lines.append(f"制作时间:  {now_str}")
    lines.append(f"脚本结构:  结构{structure}")
    if structure == "A":
        lines.append(f"             钩子 → 优点×2~3 → 同类商品缺点×0~1 → 个人感受 → 穿搭意见 → 督促购买")
    else:
        lines.append(f"             个人感受 → 优点×2~3 → 同类商品缺点×0~1 → 穿搭意见 → 督促购买")
    lines.append(f"总时长:    {total_dur:.2f}秒")
    lines.append(f"片段数量:  {len(combo)} 个")
    lines.append(f"来源数量:  {len(sources)} 个不同源视频")
    lines.append(f"")
    lines.append(f"{'-'*60}")
    lines.append(f"  来源视频列表")
    lines.append(f"{'-'*60}")
    for i, src in enumerate(sources, 1):
        lines.append(f"  {i}. {src}")
    lines.append(f"")
    lines.append(f"{'-'*60}")
    lines.append(f"  片段选择明细")
    lines.append(f"{'-'*60}")
    for j, c in enumerate(combo, 1):
        themes_str = ", ".join(sorted(c["themes"])) if c["themes"] else "(无特定主题)"
        lines.append(f"")
        lines.append(f"  [{j}] {c['label']}")
        lines.append(f"      时长:    {c['duration_s']:.2f}秒")
        lines.append(f"      来源:    {c['source_id']}")
        lines.append(f"      片段ID:  {c['clip_id']}")
        lines.append(f"      语义主题: {themes_str}")
        lines.append(f"      源文件:  {c['abs_file']}")
        lines.append(f"      文案全文:")
        # 文案按行宽换行
        text = c["text"]
        while len(text) > 50:
            lines.append(f"        {text[:50]}")
            text = text[50:]
        lines.append(f"        {text}")
    lines.append(f"")
    lines.append(f"{'='*60}")
    lines.append(f"  END")
    lines.append(f"{'='*60}")

    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"  ✓ 方案明细已保存: {txt_path.name}")


# ============================================================
# 主流程
# ============================================================
def main(count: int = 1):
    print("=" * 60)
    print("视频重组系统 - 孕妇鲨鱼裤带货视频")
    print("=" * 60)

    # 创建输出目录
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    PLAN_DIR.mkdir(parents=True, exist_ok=True)

    # 加载数据
    print("\n[1/4] 加载所有片段数据...")
    all_clips = load_all_clips()
    print(f"  ✓ 加载了 {len(all_clips)} 个源视频")

    total_clips = sum(len(v) for v in all_clips.values())
    print(f"  ✓ 共 {total_clips} 个可用片段")

    # 按label分组
    by_label = get_clips_by_label(all_clips)
    print(f"\n  各标签片段数量:")
    for label, clips in sorted(by_label.items()):
        print(f"    {label}: {len(clips)} 个")

    # 生成组合方案
    print(f"\n[2/4] 生成 {count} 个组合方案...")
    used_clip_ids = set()
    combinations = []

    for i in range(count):
        structure = "A" if i % 2 == 0 else "B"
        print(f"\n  --- 第 {i+1} 个视频 (结构{structure}) ---")

        combo = generate_combination(all_clips, by_label, structure, used_clip_ids, seed=42 + i)

        if combo is None:
            print(f"  [FAIL] 无法生成满足约束的组合")
            continue

        total_dur = sum(c["duration_s"] for c in combo)
        sources = set(c["source_id"] for c in combo)
        print(f"  ✓ 选取 {len(combo)} 个片段，共 {total_dur:.1f}s，来自 {len(sources)} 个源")

        for j, c in enumerate(combo):
            themes_str = ", ".join(c["themes"]) if c["themes"] else "(无)"
            print(f"    {j+1}. [{c['label']}] {c['duration_s']:.1f}s | 源: ...{c['source_id'][-15:]} | 主题: {themes_str}")
            print(f"       文案: {c['text'][:60]}...")

        combinations.append((i, structure, combo))

    if not combinations:
        print("\n[ERROR] 没有生成任何有效组合！")
        return

    # 保存组合方案 (JSON + TXT)
    print(f"\n[3/4] 保存组合方案...")
    plan_data = []
    for idx, structure, combo in combinations:
        output_name = f"重组_{idx+1:02d}_结构{structure}.mp4"
        plan_data.append({
            "video_index": idx + 1,
            "structure": structure,
            "total_duration_s": round(sum(c["duration_s"] for c in combo), 2),
            "source_count": len(set(c["source_id"] for c in combo)),
            "clips": [
                {
                    "clip_id": c["clip_id"],
                    "label": c["label"],
                    "source_id": c["source_id"],
                    "duration_s": c["duration_s"],
                    "text": c["text"],
                    "themes": list(c["themes"]),
                    "file": c["abs_file"],
                }
                for c in combo
            ]
        })
        # 保存每个视频的方案明细 TXT
        save_plan_txt(idx, structure, combo, output_name)

    plan_file = OUTPUT_DIR / "组合方案.json"
    with open(plan_file, "w", encoding="utf-8") as f:
        json.dump(plan_data, f, ensure_ascii=False, indent=2)
    print(f"  ✓ 总方案JSON已保存: {plan_file}")

    # ffmpeg拼接
    print(f"\n[4/4] ffmpeg拼接视频...")
    success_count = 0
    for idx, structure, combo in combinations:
        output_name = f"重组_{idx+1:02d}_结构{structure}.mp4"
        output_path = OUTPUT_DIR / output_name
        print(f"\n  拼接: {output_name}")
        concat_videos(combo, str(output_path))

        # 验证输出
        if output_path.exists():
            size_mb = output_path.stat().st_size / (1024 * 1024)
            print(f"  ✓ 文件大小: {size_mb:.1f} MB")
            success_count += 1

    print("\n" + "=" * 60)
    print(f"完成！成功生成 {success_count}/{len(combinations)} 个视频")
    print(f"视频输出:   {OUTPUT_DIR}")
    print(f"方案明细:   {PLAN_DIR}")
    print("=" * 60)


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    main(count)

