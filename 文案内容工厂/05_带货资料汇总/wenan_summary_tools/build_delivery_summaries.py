# -*- coding: utf-8 -*-  
import argparse 
import json 
import os 
import re 
import sys 
from pathlib import Path 
 
import yaml 
from openai import OpenAI 
 
def find_root(start): 
    current = start 
    while True: 
        if (current / ".env").exists(): 
            return current 
        if current.parent == current: 
            raise RuntimeError("root not found") 
        current = current.parent 
 
ROOT = find_root(Path(__file__).resolve().parent) 
if str(ROOT) not in sys.path: 
    sys.path.insert(0, str(ROOT)) 
 
from scripts.utils import load_env_if_exists, log, sanitize_env 
 
FACTORY_DIR = "\u6587\u6848\u5185\u5bb9\u5de5\u5382" 
PRODUCT_DIR = "01_\u5546\u54c1\u8d44\u6599" 
DECOMP_DIR = "04_\u5bf9\u6807\u6587\u6848\u62c6\u89e3" 
SUMMARY_DIR = "05_\u5e26\u8d27\u8d44\u6599\u6c47\u603b" 
PRODUCT_SUFFIX = "_\u5546\u54c1\u8d44\u6599" 
DECOMP_SUFFIX = "_\u5bf9\u6807\u6587\u6848\u62c6\u89e3" 
SUMMARY_SUFFIX = "_\u5e26\u8d27\u8d44\u6599\u6c47\u603b" 
SKIP_DIRS = {".DS_Store", "__pycache__", "wenan_tools", "wenan_decompose_tools", "wenan_summary_tools"} 
PAYLOAD_FILE = "_summary_payload.json" 
SIGNATURE_FILE = "_summary_signature.json" 
RAW_RESPONSE_FILE = "_summary_raw_response.txt" 
FIELDS = ["basic_info", "hero_points", "product_positioning", "core_selling_points", "pain_points", "usage_scenarios", "target_people", "conversion_triggers", "keywords", "sales_structure", "usage_advice"] 
PRODUCT_ROOT = ROOT / FACTORY_DIR / PRODUCT_DIR 
DECOMP_ROOT = ROOT / FACTORY_DIR / DECOMP_DIR 
SUMMARY_ROOT = ROOT / FACTORY_DIR / SUMMARY_DIR 
 
def parse_args(): 
    parser = argparse.ArgumentParser(description="build 05 summaries with Doubao") 
    parser.add_argument("--product") 
    parser.add_argument("--force", action="store_true") 
    parser.add_argument("--force-render", action="store_true") 
    return parser.parse_args() 
 
def load_config(): 
    data = yaml.safe_load((ROOT / "config.yml").read_text(encoding="utf-8")) or {} 
    deepseek = data.get("deepseek", {}) 
    model = str(deepseek.get("model", "doubao-seed-1-6-251015")) 
    max_tokens = int(deepseek.get("max_completion_tokens", 12000)) 
    temperature = float(deepseek.get("temperature", 0)) 
    base_url = sanitize_env(os.getenv("DEEPSEEK_BASE_URL") or "https://ark.cn-beijing.volces.com/api/v3") 
    return model, max_tokens, temperature, base_url 
 
def iter_product_names(): 
    product_names = set() 
    decomp_names = set() 
    for item in sorted(PRODUCT_ROOT.iterdir()): 
        if item.is_dir() and item.name not in SKIP_DIRS and not item.name.startswith(".") and item.name.endswith(PRODUCT_SUFFIX): 
            product_names.add(item.name[:-len(PRODUCT_SUFFIX)]) 
    for item in sorted(DECOMP_ROOT.iterdir()): 
        if item.is_dir() and item.name not in SKIP_DIRS and not item.name.startswith(".") and item.name.endswith(DECOMP_SUFFIX): 
            decomp_names.add(item.name[:-len(DECOMP_SUFFIX)]) 
    for name in sorted(product_names & decomp_names): 
        yield name
 
def paths_for(name): 
    output_dir = SUMMARY_ROOT / f"{name}{SUMMARY_SUFFIX}" 
    return { 
        "product_md": PRODUCT_ROOT / f"{name}{PRODUCT_SUFFIX}" / f"{name}{PRODUCT_SUFFIX}.md", 
        "decomp_md": DECOMP_ROOT / f"{name}{DECOMP_SUFFIX}" / f"{name}{DECOMP_SUFFIX}.md", 
        "output_dir": output_dir, 
        "output_md": output_dir / f"{name}{SUMMARY_SUFFIX}.md", 
        "payload_json": output_dir / PAYLOAD_FILE, 
        "signature_json": output_dir / SIGNATURE_FILE, 
        "raw_response": output_dir / RAW_RESPONSE_FILE, 
    } 
 
def file_signature(path): 
    stat = path.stat() 
    return {"name": path.name, "size": stat.st_size, "mtime": stat.st_mtime} 
 
def build_signature(paths): 
    return {"product_md": file_signature(paths["product_md"]), "decomp_md": file_signature(paths["decomp_md"])} 
 
def extract_shop_name(text): 
    patterns = [r"-\s*\u5e97\u94fa\u540d\u79f0[:\uff1a]\s*\*\*(.+?)\*\*", r"-\s*\u5e97\u94fa\u540d\u79f0[:\uff1a]\s*(.+)"] 
    for pattern in patterns: 
        match = re.search(pattern, text) 
        if match: 
            return match.group(1).strip() 
    return "" 
 
def build_prompt(name, product_text, decomp_text): 
    return ( 
        "You are an ecommerce copy summary assistant. Return exactly one JSON object and no explanation.\n" 
        "Write all summary text in Simplified Chinese. Do not fabricate unsupported facts.\n" 
        f"Product name: {name}\n" 
        "Required top-level fields: basic_info, hero_points, product_positioning, core_selling_points, pain_points, usage_scenarios, target_people, conversion_triggers, keywords, sales_structure, usage_advice\n" 
        "basic_info must have product_name, shop_name, current_folder, source_product, source_decomposition.\n" 
        "product_positioning must have arrays: product_type, core_value, target_users.\n" 
        "core_selling_points and sales_structure must be arrays of objects with title and bullets.\n" 
        f"current_folder must be '{SUMMARY_DIR} / {name}{SUMMARY_SUFFIX}'.\n" 
        f"source_product must be '{PRODUCT_DIR} / {name}{PRODUCT_SUFFIX}'.\n" 
        f"source_decomposition must be '{DECOMP_DIR} / {name}{DECOMP_SUFFIX}'.\n\n" 
        "PRODUCT MATERIAL:\n" + product_text + "\n\nDECOMPOSITION MATERIAL:\n" + decomp_text 
    ) 
 
def get_client(base_url): 
    api_key = sanitize_env(os.getenv("ARK_API_KEY")) 
    if not api_key: 
        raise RuntimeError("missing ARK_API_KEY") 
    return OpenAI(api_key=api_key, base_url=base_url) 
 
def extract_json(text): 
    raw = text.strip() 
    if raw.startswith("```") : 
        raw = raw.strip("`") 
        raw = raw.replace("json", "", 1).strip() 
    try: 
        data = json.loads(raw) 
    except json.JSONDecodeError: 
        start = raw.find("{") 
        end = raw.rfind("}") 
        if start == -1 or end == -1 or end - start < 1: 
            raise ValueError("non-json response") 
        data = json.loads(raw[start:end+1]) 
    if not isinstance(data, dict): 
        raise ValueError("response is not a dict") 
    return data
 
def validate_payload(payload): 
    for key in FIELDS: 
        if key not in payload: 
            raise ValueError(f"missing field: {key}") 
    return payload 
 
def ask_doubao(prompt, model, max_tokens, temperature, base_url): 
    client = get_client(base_url) 
    last_error = None 
    for attempt in (1, 2): 
        try: 
            response = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], max_completion_tokens=max_tokens, temperature=temperature, stream=False, extra_body={"thinking": {"type": "disabled"}}) 
            raw_text = (response.choices[0].message.content or "").strip() 
            return validate_payload(extract_json(raw_text)), raw_text 
        except Exception as exc: 
            last_error = exc 
            log(f"[summary] Doubao attempt {attempt} failed: {exc}") 
    raise RuntimeError(f"Doubao request failed: {last_error}") 
 
def normalize_lines(value): 
    if isinstance(value, list): 
        return [str(item).strip() for item in value if str(item).strip()] 
    if isinstance(value, str) and value.strip(): 
        return [value.strip()] 
    return [] 
 
def normalize_groups(value): 
    result = [] 
    if not isinstance(value, list): 
        return result 
    for item in value: 
        if not isinstance(item, dict): 
            continue 
        title = str(item.get("title", "")).strip() 
        bullets = normalize_lines(item.get("bullets", [])) 
        if title or bullets: 
            result.append({"title": title, "bullets": bullets}) 
    return result 
 
def render_md(name, payload, paths): 
    basic = payload.get("basic_info", {}) if isinstance(payload.get("basic_info"), dict) else {} 
    positioning = payload.get("product_positioning", {}) if isinstance(payload.get("product_positioning"), dict) else {} 
    product_name = str(basic.get("product_name") or name).strip() or name 
    shop_name = str(basic.get("shop_name") or "").strip() 
    if not shop_name: 
        shop_name = extract_shop_name(paths["product_md"].read_text(encoding="utf-8", errors="ignore")) 
    current_folder = str(basic.get("current_folder") or f"{SUMMARY_DIR} / {name}{SUMMARY_SUFFIX}").strip() 
    source_product = str(basic.get("source_product") or f"{PRODUCT_DIR} / {name}{PRODUCT_SUFFIX}").strip() 
    source_decomp = str(basic.get("source_decomposition") or f"{DECOMP_DIR} / {name}{DECOMP_SUFFIX}").strip() 
    lines = ["# \u5e26\u8d27\u8d44\u6599\u6c47\u603b", "", "## \u57fa\u7840\u4fe1\u606f", "", f"- \u5546\u54c1\u540d\u79f0\uff1a**{product_name}**", f"- \u5e97\u94fa\u540d\u79f0\uff1a**{shop_name}**", f"- \u5f53\u524d\u6587\u4ef6\u5939\uff1a**{current_folder}**", f"- \u5bf9\u5e94\u5546\u54c1\u8d44\u6599\uff1a**{source_product}**", f"- \u5bf9\u5e94\u6587\u6848\u62c6\u89e3\uff1a**{source_decomp}**", "", "## \u4e3b\u56fe\u5df2\u6709\u5356\u70b9", ""] 
    for item in normalize_lines(payload.get("hero_points", [])): 
        lines.append(f"- {item}")
    product_types = " / ".join(normalize_lines(positioning.get("product_type", [])))
    core_values = "；".join(normalize_lines(positioning.get("core_value", [])))
    target_users = " / ".join(normalize_lines(positioning.get("target_users", [])))
    lines.extend(["", "## 商品核心定位", "", "- 产品类型：**" + product_types + "**", "- 核心价值：**" + core_values + "**", "- 主要人群：**" + target_users + "**", "", "## 对标文案提炼出的核心卖点", ""])
    for idx, group in enumerate(normalize_groups(payload.get("core_selling_points", [])), start=1): 
        title = group["title"] or f"\u5356\u70b9 {idx}" 
        lines.append(f"### {idx}. {title}") 
        lines.append("") 
        for bullet in group["bullets"]: 
            lines.append(f"- {bullet}") 
        lines.append("") 
    section_pairs = [("\u9ad8\u9891\u75db\u70b9", "pain_points"), ("\u9ad8\u9891\u4f7f\u7528\u573a\u666f", "usage_scenarios"), ("\u9ad8\u9891\u76ee\u6807\u4eba\u7fa4\u8868\u8fbe", "target_people"), ("\u9ad8\u9891\u6210\u4ea4\u89e6\u53d1\u70b9", "conversion_triggers"), ("\u53ef\u590d\u7528\u53e3\u64ad\u5173\u952e\u8bcd", "keywords")] 
    for title, field in section_pairs: 
        lines.append(f"## {title}") 
        lines.append("") 
        for item in normalize_lines(payload.get(field, [])): 
            lines.append(f"- {item}") 
        lines.append("") 
    lines.append("## \u53ef\u590d\u7528\u5e26\u8d27\u7ed3\u6784") 
    lines.append("") 
    for group in normalize_groups(payload.get("sales_structure", [])): 
        lines.append(f"### {group['title']}") 
        lines.append("") 
        for bullet in group["bullets"]: 
            lines.append(f"- {bullet}") 
        lines.append("") 
    lines.append("## \u5f53\u524d\u8d44\u6599\u7528\u9014\u5efa\u8bae") 
    lines.append("") 
    for item in normalize_lines(payload.get("usage_advice", [])): 
        lines.append(f"- {item}") 
    return "\n".join(lines).rstrip() + "\n" 
 
def should_reuse(paths, signature, force, force_render): 
    if force or force_render: 
        return False 
    if not paths["output_md"].exists() or not paths["signature_json"].exists(): 
        return False 
    try: 
        old_signature = json.loads(paths["signature_json"].read_text(encoding="utf-8")) 
    except Exception: 
        return False 
    return old_signature == signature 
 
def process_product(name, model, max_tokens, temperature, base_url, force, force_render): 
    paths = paths_for(name) 
    if not paths["product_md"].exists(): 
        log(f"[skip] missing product md: {name}") 
        return 
    if not paths["decomp_md"].exists(): 
        log(f"[skip] missing decomposition md: {name}") 
        return 
    paths["output_dir"].mkdir(parents=True, exist_ok=True) 
    signature = build_signature(paths) 
    if should_reuse(paths, signature, force, force_render): 
        log(f"[reuse] product: {name}") 
        return
    payload = None 
    if not force and paths["payload_json"].exists(): 
        if force_render: 
            payload = json.loads(paths["payload_json"].read_text(encoding="utf-8")) 
        elif paths["signature_json"].exists(): 
            try: 
                old_signature = json.loads(paths["signature_json"].read_text(encoding="utf-8")) 
            except Exception: 
                old_signature = None 
            if old_signature == signature: 
                payload = json.loads(paths["payload_json"].read_text(encoding="utf-8")) 
    if payload is None and not force_render: 
        product_text = paths["product_md"].read_text(encoding="utf-8", errors="ignore") 
        decomp_text = paths["decomp_md"].read_text(encoding="utf-8", errors="ignore") 
        payload, raw_text = ask_doubao(build_prompt(name, product_text, decomp_text), model, max_tokens, temperature, base_url) 
        paths["raw_response"].write_text(raw_text, encoding="utf-8") 
        paths["payload_json"].write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8") 
    elif payload is None: 
        if not paths["payload_json"].exists(): 
            raise RuntimeError(f"{name} missing {PAYLOAD_FILE}") 
        payload = json.loads(paths["payload_json"].read_text(encoding="utf-8")) 
    paths["output_md"].write_text(render_md(name, payload, paths), encoding="utf-8") 
    paths["signature_json"].write_text(json.dumps(signature, ensure_ascii=False, indent=2), encoding="utf-8") 
    log(f"[ok] product: {name}") 
 
def main(): 
    args = parse_args() 
    load_env_if_exists() 
    model, max_tokens, temperature, base_url = load_config() 
    names = list(iter_product_names()) 
    if args.product: 
        names = [name for name in names if name == args.product] 
    for name in names: 
        try: 
            process_product(name, model, max_tokens, temperature, base_url, args.force, args.force_render) 
        except Exception as exc: 
            log(f"[error] product {name}: {exc}") 
 
if __name__ == "__main__": 
    main() 
