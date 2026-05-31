# -*- coding: utf-8 -*-  
import argparse, json, os, sys  
from pathlib import Path  
import yaml  
from openai import OpenAI  
  
def zh(s):  
    return s.encode('ascii').decode('unicode_escape')  
  
def find_root(start):  
    cur = start.resolve()  
    while True:  
        if (cur / '.env').exists(): return cur  
        if cur.parent == cur: raise RuntimeError('root not found')  
        cur = cur.parent  
  
ROOT = find_root(Path(__file__).resolve().parent)  
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))  
from scripts.audio_asr import process_single_video  
from scripts.utils import load_env_if_exists, log, sanitize_env  
  
FACTORY = zh(r'\u6587\u6848\u5185\u5bb9\u5de5\u5382')  
LIVE_DIR = '06_' + zh(r'\u76f4\u64ad\u5f55\u5c4f\u89c6\u9891')  
SUFFIX = '_' + zh(r'\u76f4\u64ad\u8bdd\u672f')  
PAYLOAD = '_live_summary_payload.json'  
SIGNATURE = '_live_summary_signature.json'  
RAW = '_live_summary_raw_response.txt'  
SKIP = {'.DS_Store', '__pycache__', 'wenan_tools', 'wenan_summary_tools', 'wenan_live_tools'}  
FIELDS = ['basic_info', 'sales_tactics', 'filler_words', 'spoken_style_analysis', 'reusable_phrases', 'conversion_triggers', 'usage_advice']  
H1 = zh(r'\u76f4\u64ad\u8bdd\u672f')  
BASE = zh(r'\u57fa\u7840\u4fe1\u606f')  
TRANS = zh(r'\u8f6c\u5f55\u6b63\u6587')  
ANALYSIS = zh(r'\u76f4\u64ad\u8bdd\u672f\u5206\u6790')  
FILLER = zh(r'\u9ad8\u9891\u6c34\u8bcd')  
SPOKEN = zh(r'\u53e3\u8bed\u5316\u8868\u8fbe\u5206\u6790')  
REUSE = zh(r'\u53ef\u590d\u7528\u76f4\u64ad\u8bdd\u672f')  
TRIGGER = zh(r'\u76f4\u64ad\u6210\u4ea4\u89e6\u53d1\u70b9')  
ADVICE = zh(r'\u5f53\u524d\u8d44\u6599\u7528\u9014\u5efa\u8bae')  
PROD_L = zh(r'\u5546\u54c1\u540d\u79f0')  
FOLDER_L = zh(r'\u5f53\u524d\u6587\u4ef6\u5939')  
COUNT_L = zh(r'\u8f6c\u5f55\u4efd\u6570')  
  
def parse_args():  
    ap = argparse.ArgumentParser(description='build live talk summaries')  
    ap.add_argument('--product')  
    ap.add_argument('--force', action='store_true')  
    ap.add_argument('--force-render', action='store_true')  
    return ap.parse_args()  
  
def live_root():  
    return ROOT / FACTORY / LIVE_DIR  
  
def load_cfg():  
    data = yaml.safe_load((ROOT / 'config.yml').read_text(encoding='utf-8')) or {}  
    deep = data.get('deepseek', {})  
    asr = data.get('asr', {})  
    return {'model': str(deep.get('model', 'doubao-seed-1-6-251015')), 'max_tokens': int(deep.get('max_completion_tokens', 12000)), 'temperature': float(deep.get('temperature', 0)), 'base_url': sanitize_env(os.getenv('DEEPSEEK_BASE_URL') or 'https://ark.cn-beijing.volces.com/api/v3'), 'asr': {'sample_rate': int(asr.get('sample_rate', 16000)), 'channels': int(asr.get('channels', 1)), 'sample_width': int(asr.get('sample_width', 2)), 'ws_url': str(asr.get('ws_url', 'wss://openspeech.bytedance.com/api/v3/sauc/bigmodel_nostream')), 'connect_timeout': int(asr.get('connect_timeout', 10)), 'recv_timeout': int(asr.get('recv_timeout', 60))}}  
  
def iter_dirs():  
    for p in sorted(live_root().iterdir()):  
        if p.is_dir() and p.name not in SKIP and not p.name.startswith('.') and p.name.endswith(SUFFIX): yield p  
  
def file_sig(p):  
    st = p.stat()  
    return {'name': p.name, 'size': st.st_size, 'mtime': st.st_mtime}  
  
def build_sig(d):  
    files = []  
    for pat in ('*.mp4', '*.MP4', '*_doubao.json', '*_doubao.srt'): files.extend(sorted(d.glob(pat)))  
    return {'files': [file_sig(p) for p in files]}  
  
def load_json_text(p):  
    raw = json.loads(p.read_text(encoding='utf-8'))  
    if isinstance(raw, list):
        return "".join(str(x.get("text", "")).strip() for x in raw if isinstance(x, dict)).strip()
    items = raw.get("result", {}).get("utterances") or raw.get("utterances") or raw.get("data", {}).get("utterances", [])
    text = raw.get("result", {}).get("text") or raw.get("text") or "".join(str(x.get("text", "")).strip() for x in items if isinstance(x, dict))
  
def collect_blocks(d, asr_cfg, force):  
    rows = []  
    seen = set()  
    for v in sorted(list(d.glob('*.mp4')) + list(d.glob('*.MP4'))):  
        res = process_single_video(v, asr_cfg, force_asr=force)  
        text = (res.get('text') or '').strip() or ''.join(str(x.get('text', '')) for x in res.get('utterances', []))  
        if text: rows.append({'source': v.name, 'text': text})  
        seen.add(str((v.parent / (v.stem + '_doubao.json')).resolve()))  
    for jp in sorted(d.glob('*_doubao.json')):  
        if str(jp.resolve()) in seen: continue  
        text = load_json_text(jp)  
        if text: rows.append({'source': jp.name.replace('_doubao.json', ''), 'text': text})  
  
    return rows
def get_client(base_url):  
    key = sanitize_env(os.getenv('ARK_API_KEY'))  
    if not key: raise RuntimeError('missing ARK_API_KEY')  
    return OpenAI(api_key=key, base_url=base_url)  
  
def extract_json(raw):  
    raw = raw.strip()  
    if raw.startswith('```'): raw = raw.strip('`').replace('json', '', 1).strip()  
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        s = raw.find("{")
        if s == -1: raise ValueError("non-json response")
        data, _ = json.JSONDecoder().raw_decode(raw[s:])
    if not isinstance(data, dict): raise ValueError('response is not a dict')  
    return data  
  
def ask_doubao(cfg, name, blocks):  
    text = '\n\n'.join('[{}] {}\n{}'.format(i, b['source'], b['text']) for i, b in enumerate(blocks, 1))  
    prompt = 'You are analyzing ecommerce live transcripts. Return exactly one JSON object and no explanation. Write all content in Simplified Chinese. Do not invent unsupported facts.\n' + 'Product name: {}\n'.format(name) + 'Required top-level fields: basic_info, sales_tactics, filler_words, spoken_style_analysis, reusable_phrases, conversion_triggers, usage_advice\n' + 'basic_info must contain product_name, current_folder, transcript_count, transcript_sources. sales_tactics and spoken_style_analysis must be arrays of objects with title and bullets. Other fields must be arrays of strings.\n\n' + text  
    client = get_client(cfg['base_url']); last = None  
    for n in (1, 2):  
        try:  
            rsp = client.chat.completions.create(model=cfg['model'], messages=[{'role': 'user', 'content': prompt}], max_completion_tokens=cfg['max_tokens'], temperature=cfg['temperature'], stream=False, extra_body={'thinking': {'type': 'disabled'}})  
            raw = (rsp.choices[0].message.content or '').strip(); payload = extract_json(raw)  
            for k in FIELDS:
                if k not in payload: payload[k] = {} if k == "basic_info" else []
            payload['transcript_blocks'] = blocks; return payload, raw  
        except Exception as exc:  
            last = exc; log('[live] Doubao attempt {} failed: {}'.format(n, exc))  
    raise RuntimeError('Doubao request failed: {}'.format(last))  
  
def lines_of(v):  
    if isinstance(v, list): return [str(x).strip() for x in v if str(x).strip()]  
    if isinstance(v, str) and v.strip(): return [v.strip()]  
    return []  
  
def groups_of(v):  
    out = []  
    if not isinstance(v, list): return out  
    for it in v:  
        if not isinstance(it, dict): continue  
        title = str(it.get('title', '')).strip(); bullets = lines_of(it.get('bullets', []))  
        if title or bullets: out.append({'title': title, 'bullets': bullets})  
    return out
  
def render_md(name, d, payload):  
    blocks = payload.get('transcript_blocks', [])  
    basic = payload.get('basic_info', {}) if isinstance(payload.get('basic_info'), dict) else {}  
    out = ['# {} {}'.format(name, H1), '', '## ' + BASE, '', '- {}: **{}**'.format(PROD_L, (str(basic.get('product_name') or name).strip() or name)), '- {}: **{}**'.format(FOLDER_L, str(basic.get('current_folder') or (LIVE_DIR + ' / ' + d.name)).strip()), '- {}: **{}**'.format(COUNT_L, str(basic.get('transcript_count') or len(blocks)).strip()), '', '## ' + TRANS, '']  
    for i, b in enumerate(blocks, 1): out.extend(["### {} {} - {}".format(zh(r"\u5f55\u5c4f"), i, b["source"]), "", b["text"], ""])
    out.extend(['## ' + ANALYSIS, ''])  
    for i, g in enumerate(groups_of(payload.get('sales_tactics', [])), 1):  
        out.extend(['### {}. {}'.format(i, g['title'] or ('section ' + str(i))), ''])  
        for x in g['bullets']: out.append('- ' + x)  
        out.append('')  
    out.extend(['## ' + FILLER, ''])  
    for x in lines_of(payload.get('filler_words', [])): out.append('- ' + x)  
    out.extend(['', '## ' + SPOKEN, ''])  
    for i, g in enumerate(groups_of(payload.get('spoken_style_analysis', [])), 1):  
        out.extend(['### {}. {}'.format(i, g['title'] or ('style ' + str(i))), ''])  
        for x in g['bullets']: out.append('- ' + x)  
        out.append('')  
    out.extend(['## ' + REUSE, ''])  
    for x in lines_of(payload.get('reusable_phrases', [])): out.append('- ' + x)  
    out.extend(['', '## ' + TRIGGER, ''])  
    for x in lines_of(payload.get('conversion_triggers', [])): out.append('- ' + x)  
    out.extend(['', '## ' + ADVICE, ''])  
    for x in lines_of(payload.get('usage_advice', [])): out.append('- ' + x)  
    return '\n'.join(out).rstrip() + '\n'  
  
def can_reuse(md, sig_path, sig, force, force_render):  
    if force or force_render or (not md.exists()) or (not sig_path.exists()): return False  
    try: return json.loads(sig_path.read_text(encoding='utf-8')) == sig  
    except Exception: return False  
  
def process_dir(d, cfg, args):  
    name = d.name[:-len(SUFFIX)]  
    md = d / (name + SUFFIX + '.md')  
    payload_path = d / PAYLOAD  
    sig_path = d / SIGNATURE  
    raw_path = d / RAW  
    sig = build_sig(d)  
    if can_reuse(md, sig_path, sig, args.force, args.force_render): log('[reuse] product: ' + name); return  
    blocks = collect_blocks(d, cfg['asr'], args.force)  
    if not blocks: log('[skip] no transcript source: ' + name); return  
    payload = None  
    if (not args.force) and payload_path.exists() and sig_path.exists():  
        try:  
            if json.loads(sig_path.read_text(encoding='utf-8')) == sig: payload = json.loads(payload_path.read_text(encoding='utf-8'))  
        except Exception: payload = None  
    if payload is None and (not args.force_render):  
        payload, raw = ask_doubao(cfg, name, blocks)  
        raw_path.write_text(raw, encoding='utf-8')  
        payload_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')  
    elif payload is None:  
        if not payload_path.exists(): raise RuntimeError(name + ' missing ' + PAYLOAD)  
        payload = json.loads(payload_path.read_text(encoding='utf-8'))  
    md.write_text(render_md(name, d, payload), encoding='utf-8')  
    sig_path.write_text(json.dumps(sig, ensure_ascii=False, indent=2), encoding='utf-8')  
    log('[ok] product: ' + name)  
  
def main():  
    args = parse_args(); load_env_if_exists(); cfg = load_cfg(); dirs = list(iter_dirs())  
    if args.product: dirs = [d for d in dirs if d.name == args.product or d.name == args.product + SUFFIX]  
    for d in dirs:  
        try: process_dir(d, cfg, args)
        except Exception as exc: log("[error] product {}: {}".format(d.name, exc))
  
if __name__ == '__main__':  
    main()  
