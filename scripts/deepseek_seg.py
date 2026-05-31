"""
调用豆包拆分（默认 seed 1.6）将 SRT 文本拆分为结构化段落。
输入：SRT 文件
输出：<stem>_segments.json 与 <stem>_segments.txt
依赖：环境变量 ARK_API_KEY（或 .env 中配置）
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from openai import OpenAI

from .utils import load_env_if_exists, log, sanitize_env


LABELS = [
    "钩子",
    "优点1",
    "优点2",
    "个人情绪",
    "同类商品缺点1",
    "同类商品缺点2",
    "同类商品缺点3",
    "同类商品缺点4",
    "优点3",
    "优点4",
    "优点5",
    "优点6",
    "穿搭意见",
    "个人感受",
    "督促购买",
]

DEBUG_REASONING = os.getenv("DEBUG_REASONING", "0") == "1"
REASONING_EFFORT_DEFAULT = os.getenv("REASONING_EFFORT", "medium")


def read_srt_text(srt_path: Path) -> List[str]:
    """读取 SRT 返回 id|text 列表，便于喂给模型。"""
    lines = srt_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    result = []
    buf = []
    for line in lines:
        if line.strip().isdigit():
            if buf:
                result.append(buf)
            buf = [line.strip()]
        elif "-->" in line:
            continue
        else:
            buf.append(line.strip())
    if buf:
        result.append(buf)
    merged = []
    for block in result:
        if not block:
            continue
        try:
            sid = int(block[0])
            text = " ".join(block[1:]).strip()
            if text:
                merged.append(f"{sid}|{text}")
        except ValueError:
            continue
    return merged


def build_prompt(items: List[str]) -> str:
    content = "\n".join(items)
    return f"""你将看到一份字幕，每行格式为“id|文本”。请按下列类别拆分连续的字幕片段（起止 id 为闭区间），输出严格 JSON 数组：
["钩子","优点1","优点2","个人情绪","同类商品缺点1","同类商品缺点2","同类商品缺点3","同类商品缺点4","优点3","优点4","优点5","优点6","穿搭意见","个人感受","督促购买"]

要求：
- 每个片段是连续的字幕 id 区间，格式：{{"label": "...", "start_id": x, "end_id": y}}
- 可以跳过不存在的类型，不要伪造
- 不要修改字幕内容，只负责标注起止 id
- 严格返回 JSON 数组，不要附加解释

字幕：
{content}
"""


def _write_reasoning(text: Optional[str]) -> None:
    if not (DEBUG_REASONING and text):
        return
    out_dir = Path("logs") / "reasoning"
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    (out_dir / f"{ts}.txt").write_text(text, encoding="utf-8")


def call_deepseek(
    prompt: str,
    model: str = "doubao-seed-1-6-251015",
    max_tokens: int = 800,
    temperature: float = 0.0,
    reasoning_effort: str = REASONING_EFFORT_DEFAULT,
    fallback_model: Optional[str] = None,
) -> List[Dict]:
    load_env_if_exists()
    api_key = sanitize_env(os.getenv("ARK_API_KEY"))
    if not api_key:
        raise RuntimeError("缺少 ARK_API_KEY")
    base_url = sanitize_env(os.getenv("DEEPSEEK_BASE_URL") or "https://ark.cn-beijing.volces.com/api/v3")
    client = OpenAI(api_key=api_key, base_url=base_url)

    def _log_exception(use_model: str, exc: Exception) -> None:
        status = getattr(exc, "status_code", None)
        body = getattr(exc, "body", None)
        parts = [f"[DoubaoSeed] 请求异常 (model={use_model})"]
        if status is not None:
            parts.append(f"status={status}")
        if body is not None:
            parts.append(f"body={body}")
        log(" ".join(parts))

    def _ask(
        use_model: str,
        tokens_override: Optional[int] = None,
        thinking_enabled: bool = False,
    ) -> tuple[str, str, int, str | None]:
        use_tokens = tokens_override if tokens_override is not None else max_tokens
        kwargs = {
            "model": use_model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": use_tokens,
            "stream": False,
        }
        # 默认开启思考，附带 reasoning_effort（minimal/low/medium/high）
        kwargs["extra_body"] = {
            "thinking": {"type": "enabled" if thinking_enabled else "disabled"},
            "reasoning_effort": reasoning_effort,
        }
        if temperature is not None:
            kwargs["temperature"] = temperature
        try:
            resp = client.chat.completions.create(**kwargs)
        except Exception as exc:
            _log_exception(use_model, exc)
            raise
        msg = resp.choices[0].message
        text = (msg.content or "").strip()
        reasoning = getattr(msg, "reasoning_content", None)
        finish_reason = resp.choices[0].finish_reason
        log(
            "[DoubaoSeed] finish_reason={} content_len={} reasoning_len={} model={}".format(
                finish_reason,
                len(text),
                len(reasoning or ""),
                use_model,
            )
        )
        _write_reasoning(reasoning)
        if not text:
            raise ValueError("EMPTY_CONTENT_WITH_REASONING" if reasoning else "EMPTY_CONTENT")
        return text, finish_reason, len(reasoning or ""), reasoning

    try:
        text, finish_reason, reasoning_len, reasoning = _ask(model, thinking_enabled=True)
    except Exception as e:
        text = ""
        if isinstance(e, ValueError) and str(e) == "EMPTY_CONTENT_WITH_REASONING":
            log(f"[DoubaoSeed] content 为空但 reasoning 有内容，提升 max_tokens 重试（启用 thinking）")
            try:
                text, finish_reason, reasoning_len, reasoning = _ask(
                    model, tokens_override=max_tokens * 2, thinking_enabled=True
                )
            except Exception as retry_err:
                log(f"[DoubaoSeed] 重试失败: {retry_err}")
                text = ""
        if not text and isinstance(e, ValueError) and "length" in str(e).lower():
            log(f"[DoubaoSeed] finish_reason=length，content 为空，提升 max_tokens 重试一次")
            try:
                text, finish_reason, reasoning_len, reasoning = _ask(
                    model, tokens_override=max_tokens * 2, thinking_enabled=True
                )
            except Exception as retry_err:
                log(f"[DoubaoSeed] 长度重试失败: {retry_err}")
                text = ""
        if not text:
            log(f"[DoubaoSeed] 主模型 {model} 解析失败: {e}")

    if not text and fallback_model:
        log(f"[DoubaoSeed] 尝试备用模型 {fallback_model}（禁用 thinking）...")
        text, finish_reason, reasoning_len, reasoning = _ask(
            fallback_model, thinking_enabled=False
        )

    if not text:
        raise ValueError(f"Doubao 返回空响应（model={model}）")

    return _parse_segments(text)


def _parse_segments(text: str) -> List[Dict]:
    """解析模型返回的 JSON/文本，提取 segments 数组。"""
    # 去掉围栏 ```json ... ```
    if text.strip().startswith("```"):
        text = text.strip().strip("`")
        # 去除可能的json标签
        text = text.replace("json", "", 1).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("[")
        end = text.rfind("]")
        if start != -1 and end != -1 and end > start:
            data = json.loads(text[start : end + 1])
        else:
            raise ValueError(f"Doubao 返回非 JSON：{text[:200]}")
    if isinstance(data, dict) and "segments" in data:
        data = data["segments"]
    if not isinstance(data, list):
        raise ValueError(f"Doubao 返回格式非数组：{text[:200]}")
    return data


def save_segments(base: Path, segments: List[Dict]) -> None:
    stem = base.stem  # base 可能已经去掉原始后缀
    parent = base.parent
    json_path = parent / f"{stem}_segments.json"
    txt_path = parent / f"{stem}_segments.txt"
    json_path.write_text(json.dumps(segments, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = []
    for idx, seg in enumerate(segments, start=1):
        lines.append(f"{idx}|{seg.get('label')}|{seg.get('start_id')}|{seg.get('end_id')}")
    txt_path.write_text("\n".join(lines), encoding="utf-8")
    log(f"[DoubaoSeed] 写入 {json_path.name} / {txt_path.name}")


def process_srt(srt_path: Path, model: str, max_tokens: int, temperature: float) -> Path:
    items = read_srt_text(srt_path)
    prompt = build_prompt(items)
    segments = call_deepseek(prompt, model=model, max_tokens=max_tokens, temperature=temperature)
    base = srt_path.parent / srt_path.stem  # 去掉原始后缀
    save_segments(base, segments)
    return base.with_name(f"{srt_path.stem}_segments.json")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="调用 Doubao-Seed（默认 1.6）拆分 SRT 字幕为结构片段")
    parser.add_argument("srt", type=Path, help="输入 SRT 路径")
    parser.add_argument("--model", default="doubao-seed-1-6-251015")
    parser.add_argument("--max_tokens", type=int, default=800)
    parser.add_argument("--temperature", type=float, default=0.2)
    args = parser.parse_args()

    process_srt(args.srt, args.model, args.max_tokens, args.temperature)
