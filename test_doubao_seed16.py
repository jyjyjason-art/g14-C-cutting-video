import json
import os
import sys
from pathlib import Path

import requests

# 简化为「纯文本」调用豆包 seed1.6，用于视频重组方案。
# 使用方法（在项目根目录）：
#   set ARK_API_KEY=f9f2ef53-642d-4def-9b9d-0a14d8b3d13b
#   python test_doubao_seed16.py           # 自动读取 out/remix_index.json 的第一个视频前若干片段
#   python test_doubao_seed16.py prompt.txt # 若想自定义提示词，传入文本文件路径
#
# 如无专用 endpoint，默认直接使用 seed 1.6 模型。

API_KEY = os.getenv("ARK_API_KEY") or "8d53a976-e2ea-4609-b2f7-af89147389b4"
MODEL_ID = "doubao-seed-1-6-251015"


def load_default_prompt() -> str:
    remix_path = Path("out/remix_index.json")
    if remix_path.exists():
        try:
            remix = json.loads(remix_path.read_text(encoding="utf-8"))
            vids = remix.get("videos", [])
            if not vids:
                raise ValueError("no videos")

            # 将 remix_index 全量传给模型：为每个片段补充唯一 uid=stem:clip_id
            combined = []
            for vid in vids:
                stem = Path(vid.get("manifest", "")).stem.replace("_clips", "") if vid.get("manifest") else vid.get("stem", "")
                if not stem:
                    continue
                for clip in vid.get("clips", []):
                    combined.append(
                        {
                            "uid": f"{stem}:{clip['clip_id']}",
                            "clip_id": clip["clip_id"],
                            "stem": stem,
                            "text": clip.get("text", ""),
                            "duration_s": clip.get("duration_s", 0),
                        }
                    )

            prompt = f"""你现在是抖音电商短视频编排专家，目标是【提升带货转化率】，而不是随便好看就行。

你会拿到一批来自不同达人拆分好的带货片段，每个片段包含：
- uid：唯一标识，格式为 stem:clip_id
- stem：原始视频标识
- text：该片段的完整转写文案
- duration_s：该片段时长（单位：秒）

请在这些片段中进行筛选和重组，输出 1 个用于抖音电商带货视频的高转化方案。

### 一、整体结构（固定顺序）

请尽量按下面这一套「高转化短视频销售链路」来填充，每个位置选择**最符合语义和转化逻辑的片段**：

1. 黄金留存：强情绪 / 强反差 / 强好奇 / 典型场景，引发停留和注意力（3 秒内最好）。
2. 痛点1：明确一个核心问题或困扰，用具体场景+感受表达。
3. 痛点2：继续补充相关痛点，可以是更严重的后果/影响。
4. 痛点3：进一步补刀（可选），体现“原来问题比想象中更严重”。
5. 产品出场：自然接上“怎么解决”，让产品或方案第一次出现。
6. 细节验证1：功能细节 / 面料细节 / 使用细节，用具体描述或动作说明“不是嘴上说说”。
7. 细节验证2：再给一个不同角度的验证（舒适度对比、前后对比、真实体验等）。
8. 补充卖点1：从另一个维度补充卖点（安全性、性价比、适用人群等）。
9. 补充卖点2：继续补充卖点，可以来自不同达人/不同表述。
10. 补充卖点3：最后一个补充点，用来加强“值得买”的感觉（可选）。
11. 使用场景延伸：描述更多使用场景、适用人群或长期价值。
12. 场景解决方案：强调“用了之后生活/孕期发生了什么变化”，给出解决后的具体图景。
13. 价值提升：做一次价值锚定，比如和同类产品对比、成本/寿命对比等。
14. 促单收尾：包含行动号召（现在就…）、稀缺/优惠信息（活动、库存、时限等），推动下单。

### 二、选择与约束规则（重点是“高转化”逻辑）

在为每个结构位置选择片段时，请遵守以下原则：

1. **先分类后选择**  
   - 请先阅读 text，根据语义判断该片段更适合归类为「黄金留存 / 痛点 / 产品出场 / 细节验证 / 补充卖点 / 使用场景 / 价值提升 / 促单收尾」中的哪一类。
   - 在每一类中，优先选择那些：
     - 情绪浓度高（有明显的情绪词、语气、夸张表达）；
     - 场景具体（提到明确人物、时间、场景，如“晚上睡觉”“上班路上”）；
     - 问题/收益清晰（用户能立刻明白“为什么要关心这件事”）；
     - 语气偏对话化，常用“我/你/姐妹们/宝子们”等称呼。

2. **多达人、多视角，提高信任感**  
   - 必须至少使用 7 个不同 stem（不同原视频来源）。
   - 同一个 stem 下尽量不要连续使用太多片段，避免画面单一；优先交替不同 stem，让观众感觉“很多人都在说好 / 有真实口碑”。

3. **避免重复、避免废话**  
   - 如果两个片段表达的痛点或卖点几乎一样，只保留更有冲击力、更具体的那一个。
   - 尽量不要选择纯寒暄、纯打招呼、纯过场没有实质信息的片段。

4. **节奏和时长控制**  
   - 优先选择单段时长 3–8 秒的片段，避免单个片段过长导致节奏拖慢。
   - 按 duration_s 累加，总时长**必须不超过 90 秒**。
   - 在保证信息完整的前提下，整体节奏要紧凑：前半段多用痛点+解决方案，后半段多用验证+价值+促单。

5. **只用整段，不改动文案内容**  
   - 必须整段使用片段，不拆分、不修改 text，只能调整片段的顺序和组合。

### 三、输出格式（必须严格遵守）

仅输出 JSON，不要解释，不要加代码块标记，格式如下：

{{
  "videos": [
    {{
      "title": "重组方案",
      "description": "一句话描述该方案的核心卖点或打法，例如：强痛点+多达人验证+限时促单",
      "clips": [
        {{"uid": "stem:clip_id"}}
      ]
    }}
  ]
}}

其中：
- clips 数组中的 uid 列表顺序必须严格按照上面定义的结构顺序来排列；
- 同一个 uid 只能出现一次。

### 四、可用片段列表

下面是可以使用的片段列表（JSON 数组）：
{json.dumps(combined, ensure_ascii=False)}
"""
            return prompt
        except Exception:
            pass
    return (
        "你是短视频编排助手。输入会提供片段列表(JSON)，请输出 1 个重组方案，"
        "仅输出 JSON，格式：{\"videos\":[{\"title\":\"方案1\",\"clips\":[{\"uid\":\"stem:clip_id\"}]}]}。"
    )


def build_payload(text: str) -> dict:
    return {
        "model": MODEL_ID,
        "input": [
            {
                "role": "user",
                "content": [{"type": "input_text", "text": text}],
            }
        ],
    }


def main() -> None:
    if not API_KEY or API_KEY.startswith("REPLACE_WITH_"):
        raise SystemExit(
            "缺少 API Key：请设置环境变量 ARK_API_KEY，或直接把 API Key 写入 API_KEY 变量。"
        )

    # 若传入文件路径，则用文件内容作为提示词；否则自动构造默认提示词
    if len(sys.argv) > 1 and Path(sys.argv[1]).exists():
        prompt_text = Path(sys.argv[1]).read_text(encoding="utf-8")
    else:
        prompt_text = load_default_prompt()

    payload = build_payload(prompt_text)

    resp = requests.post(
        "https://ark.cn-beijing.volces.com/api/v3/responses",
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=120,
    )

    print("HTTP status:", resp.status_code)
    print("raw response:", resp.text)

    try:
        resp.raise_for_status()
    except requests.HTTPError:
        raise SystemExit("请求失败，请检查 API Key、模型权限、网络或参数。")

    data = resp.json()
    print("parsed output:", json.dumps(data.get("output"), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
