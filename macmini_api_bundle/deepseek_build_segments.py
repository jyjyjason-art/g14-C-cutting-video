import os
import json
from datetime import datetime
from pathlib import Path

from openai import OpenAI

# ================== 基础配置 ==================

# 放豆包识别结果（*_doubao.json）的目录
BASE_DIR = r"C:\cutting video\in"

# DeepSeek API 相关配置
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY")
if not DEEPSEEK_API_KEY:
    raise RuntimeError("请先在系统/终端里设置环境变量 DEEPSEEK_API_KEY 再运行本脚本。")

DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")

client = OpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url=DEEPSEEK_BASE_URL,
)

# 使用火山方舟 chat，默认禁用 thinking
DEEPSEEK_MODEL = "doubao-seed-1-6-251015"
DEEPSEEK_FALLBACK_MODEL = "deepseek-reasoner"
MAX_TOKENS = int(os.getenv("DEEPSEEK_MAX_TOKENS", "12000"))

DEBUG_REASONING = os.getenv("DEBUG_REASONING", "0") == "1"


def _write_reasoning(text: str | None) -> None:
    if not (DEBUG_REASONING and text):
        return
    out_dir = Path("logs") / "reasoning"
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    (out_dir / f"{ts}.txt").write_text(text, encoding="utf-8")

# ================== 提示词模板 ==================

STRUCTURE_PROMPT = """
你是一个短视频脚本结构分析助手。

【任务目标】
- 我会给你一段完整字幕，包含「字幕 id + 起止时间 + 文本」。
- 你要根据下面的结构要求，把这整段字幕拆分成若干个连续的区间，每个区间属于某一个结构类型。
- 你**只负责划分区间和标注类型**，不能改动任何字幕的文字，不要重新写文案。

【结构要求】
- 把整个字幕分成以下几类（顺序按实际内容，而不是固定死）：
  1. 钩子
  2. 优点1
  3. 优点2
  4. 个人情绪
  5. 同类商品缺点1
  6. 同类商品缺点2
  7. 同类商品缺点3
  8. 同类商品缺点4
  9. 优点3
  10. 优点4
  11. 优点5
  12. 优点6
  13. 穿搭意见
  14. 个人感受
  15. 督促购买

- 每一段必须是「连续的字幕 id 区间」，不能跳着选。
  - 比如可以是 id=1~4, 5~7, 8~10 ...，但不能是 1,3,5 这种不连续方式。
- 一个字幕 id 只能属于一个结构段，不能重复归属。
- 可以跳过不存在的类型（比如没有“同类商品缺点2”，就不要强行造）。
- 不要改动字幕内容，只负责决定：哪一段属于哪个类别。

【输出格式（务必严格遵守）】
- 只输出一个 JSON 对象，不要输出任何解释性文字。
- JSON 结构必须是：

{
  "segments": [
    { "label": "钩子", "from_id": 1, "to_id": 4 },
    { "label": "优点1", "from_id": 5, "to_id": 9 }
    ...
  ]
}

- 说明：
  - "label" 必须是上面列表里的中文结构名之一（例如："钩子", "优点1", "同类商品缺点1", "穿搭意见", "督促购买" 等）。
  - "from_id" 和 "to_id" 是整数，对应我给你的字幕中的 id，且 from_id <= to_id。
  - 所有区间之间不能重叠。
  - 如果某个结构不存在，就不要在列表里出现，也不要凭空创造内容。

【重要】
- 只输出 JSON，不要带任何多余文字，不要加注释，不要加「```json」这样的包裹。
"""


def build_subtitle_block(utterances):
    """
    把豆包的 utterances 列表，整理成「带 id 的字幕列表」文本，给 DeepSeek 看。
    形式：
    [1] 0-1000ms | 姐妹们真的毫不夸张
    [2] 1000-2000ms | 这是我整个孕期啊
    ...
    """
    lines = []
    for idx, u in enumerate(utterances, start=1):
        text = str(u.get("text", "")).strip()
        if not text:
            continue
        start = int(u.get("start_time", 0))
        end = int(u.get("end_time", start + 1000))
        lines.append(f"[{idx}] {start}-{end}ms | {text}")
    return "\n".join(lines)


def call_deepseek_for_segments(utterances, video_stem: str):
    """
    调 DeepSeek 一次，返回解析好的 segments 列表：
    [
      {"label": "钩子", "from_id": 1, "to_id": 4},
      ...
    ]
    """
    subtitle_block = build_subtitle_block(utterances)

    user_content = f"""
现在给你这段字幕，请按【结构要求】拆成若干个连续区间，并按【输出格式】返回 JSON。

视频标识：{video_stem}

字幕列表如下（id / 时间 / 文本）：
{subtitle_block}
""".strip()

    def _ask(
        model: str,
        tokens_override: int | None = None,
        thinking_enabled: bool = False,
    ) -> str:
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": STRUCTURE_PROMPT},
                {"role": "user", "content": user_content},
            ],
            stream=False,
            max_tokens=tokens_override or MAX_TOKENS,
            extra_body={"thinking": {"type": "enabled" if thinking_enabled else "disabled"}},
            # 如果 DeepSeek 未来支持 OpenAI 的 JSON 强制格式，可以打开：
            # response_format={"type": "json_object"},
        )
        msg = resp.choices[0].message
        content = (msg.content or "").strip()
        reasoning = getattr(msg, "reasoning_content", None)
        finish_reason = resp.choices[0].finish_reason
        print(
            "[DeepSeek] finish_reason={} content_len={} reasoning_len={} model={}".format(
                finish_reason,
                len(content),
                len(reasoning or ""),
                model,
            )
        )
        _write_reasoning(reasoning)
        if not content:
            raise RuntimeError("EMPTY_CONTENT_WITH_REASONING" if reasoning else "EMPTY_CONTENT")
        return content

    try:
        content = _ask(DEEPSEEK_MODEL, thinking_enabled=False)
    except Exception as exc:
        if str(exc) == "EMPTY_CONTENT_WITH_REASONING":
            print("[DeepSeek] content 为空但 reasoning 有内容，提升 max_tokens 重试")
            try:
                content = _ask(DEEPSEEK_MODEL, tokens_override=MAX_TOKENS * 2, thinking_enabled=False)
            except Exception as retry_err:
                print("[DeepSeek] 重试失败:", retry_err)
                content = ""
        else:
            print("[DeepSeek] 主模型失败:", exc)
            content = ""

    if not content:
        print(f"[DeepSeek] 尝试备用模型 {DEEPSEEK_FALLBACK_MODEL}（禁用 thinking）...")
        content = _ask(DEEPSEEK_FALLBACK_MODEL, thinking_enabled=False)
    # 保险起见，去掉前后空白
    content = content.strip()

    # 尝试解析为 JSON
    try:
        data = json.loads(content)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"DeepSeek 返回内容不是合法 JSON，请人工检查：\n{content}") from e

    if not isinstance(data, dict) or "segments" not in data:
        raise RuntimeError(f"DeepSeek 返回 JSON 中没有 'segments' 字段：\n{data}")

    segments = data["segments"]
    if not isinstance(segments, list):
        raise RuntimeError(f"'segments' 字段应该是列表：\n{data}")

    # 简单校验一下字段
    cleaned = []
    for seg in segments:
        label = str(seg.get("label", "")).strip()
        from_id = seg.get("from_id")
        to_id = seg.get("to_id")
        if not label:
            continue
        if not isinstance(from_id, int) or not isinstance(to_id, int):
            continue
        if from_id > to_id:
            from_id, to_id = to_id, from_id
        cleaned.append({
            "label": label,
            "from_id": from_id,
            "to_id": to_id
        })

    return cleaned


def infer_video_stem_from_json(json_path: Path) -> str:
    """
    约定：豆包 JSON 文件名类似：
      孕妇内裤A_16k_mono_doubao.json
    那我们希望最终视频基名是：
      孕妇内裤A

    逻辑：
    1. 去掉后缀 .json -> 孕妇内裤A_16k_mono_doubao
    2. 连续去掉尾部的几个标记后缀：
       - "_doubao"
       - "_16k_mono"
    """
    stem = json_path.stem  # e.g. "孕妇内裤A_16k_mono_doubao"

    for suffix in ["_doubao", "_16k_mono"]:
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]

    return stem  # e.g. "孕妇内裤A"


def process_one_json(json_path: Path):
    print(f"\n===== 处理豆包 JSON：{json_path.name} =====")

    # 1. 读取豆包识别结果（utterances 列表）
    with json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        utterances = data
    elif isinstance(data, dict) and "result" in data:
        # 兼容一种可能的完整返回格式
        utterances = data["result"].get("utterances", [])
    else:
        raise RuntimeError(f"无法识别 JSON 结构，请检查文件内容：{json_path}")

    if not utterances:
        print("[WARN] 该文件没有 utterances 内容，跳过。")
        return

    # 2. 推断视频基名（video_stem），后面分割脚本会用
    video_stem = infer_video_stem_from_json(json_path)
    print(f"[INFO] 推断视频基名 video_stem = {video_stem}")

    # 3. 调用 DeepSeek 拆结构
    segments = call_deepseek_for_segments(utterances, video_stem)
    print(f"[INFO] DeepSeek 返回 {len(segments)} 段结构：")
    for seg in segments:
        print(f"  - {seg['label']}: {seg['from_id']} ~ {seg['to_id']}")

    # 4. 保存为 JSON（方便人工校对）
    seg_json_path = json_path.with_name(f"{video_stem}_segments.json")
    with seg_json_path.open("w", encoding="utf-8") as f:
        json.dump({
            "video_stem": video_stem,
            "segments": segments
        }, f, ensure_ascii=False, indent=2)
    print(f"[OK] 已写入结构 JSON：{seg_json_path}")

    # 5. 保存为 _segments.txt（给分割脚本用）
    seg_txt_path = json_path.with_name(f"{video_stem}_segments.txt")
    lines = []
    for seg in segments:
        # 格式：label \t from_id \t to_id
        lines.append(f"{seg['label']}\t{seg['from_id']}\t{seg['to_id']}")
    with seg_txt_path.open("w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[OK] 已写入结构 TXT：{seg_txt_path}")


def main():
    base = Path(BASE_DIR)
    if not base.exists():
        raise FileNotFoundError(f"BASE_DIR 不存在：{BASE_DIR}")

    json_files = list(base.glob("*_doubao.json"))
    if not json_files:
        print(f"[WARN] 在 {BASE_DIR} 里没有找到 *_doubao.json 文件，请先跑豆包 ASR。")
        return

    print(f"[INFO] 共找到 {len(json_files)} 个豆包 JSON：")
    for p in json_files:
        print(" -", p.name)

    for p in json_files:
        try:
            process_one_json(p)
        except Exception as e:
            print(f"[ERROR] 处理 {p.name} 时出错：{e}")


if __name__ == "__main__":
    main()
