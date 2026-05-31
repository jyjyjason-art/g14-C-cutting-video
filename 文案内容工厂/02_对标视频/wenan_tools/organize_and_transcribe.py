import argparse, json, os, shutil, sys 
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path 
 
def find_root(start): 
    for p in [start] + list(start.parents): 
        if (p / '.env').exists() and (p / 'scripts').is_dir(): 
            return p 
    raise RuntimeError('project root not found') 
 
SCRIPT_DIR = Path(__file__).resolve().parent 
ROOT = find_root(SCRIPT_DIR) 
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT)) 
from scripts.asr_client import asr_one_wav, save_outputs 
from scripts.utils import load_env_if_exists, run_ffmpeg_extract_wav, sanitize_env 
 
MARK = chr(38) + 'zz' 
PLAIN_MD = '\u7eaf\u6587\u6848.md' 
TOP_SKIP = {'wenan_tools', '__pycache__'} 
INNER_SKIP = {'wenan_tools', '__pycache__', '\u97f3\u9891'} 
 
def parse_args(): 
    p = argparse.ArgumentParser(description='Process all product folders under 02 benchmark videos') 
    p.add_argument('--target-dir', type=Path, default=SCRIPT_DIR.parent) 
    p.add_argument('--force-asr', action='store_true') 
    p.add_argument('--keep-root-videos', action='store_true') 
    p.add_argument('--workers', type=int, default=3) 
    return p.parse_args()
 
def iter_product_dirs(target_dir): 
    for p in sorted(target_dir.iterdir()): 
        if p.is_dir() and p.name not in TOP_SKIP and not p.name.startswith('.'): yield p 
 
def author_name(name): 
    if MARK not in name: return None 
    x = name.split(MARK, 1)[1].strip() 
    return x[:-4].strip() if x.lower().endswith('.mp4') else x or None 
 
def organize_product_dir(product_dir, keep_root_videos): 
    for item in sorted(product_dir.iterdir()): 
        if not item.is_file() or item.suffix.lower() != '.mp4': continue 
        author = author_name(item.name) 
        if not author: 
            print(f'[skip] author not found: {item}') 
            continue 
        out_dir = product_dir / author 
        out_dir.mkdir(parents=True, exist_ok=True) 
        out = out_dir / item.name 
        if out.exists(): 
            print(f'[reuse] archived: {out}') 
            continue 
        if keep_root_videos: shutil.copy2(item, out) 
        else: shutil.move(str(item), str(out)) 
        print(f'[archive] {out}') 
 
def iter_author_videos(product_dir): 
    for d in sorted(product_dir.iterdir()): 
        if d.is_dir() and d.name not in INNER_SKIP and not d.name.startswith('.'): 
            for v in sorted(d.glob('*.mp4')): yield v
 
def load_creds(): 
    load_env_if_exists() 
    app_id = sanitize_env(os.environ.get('DOUBAO_APP_ID')) 
    access_key = sanitize_env(os.environ.get('DOUBAO_ACCESS_KEY')) 
    resource_id = sanitize_env(os.environ.get('DOUBAO_RESOURCE_ID')) 
    if not all([app_id, access_key, resource_id]): raise RuntimeError('missing doubao credentials') 
    return app_id, access_key, resource_id 
 
def normalize(raw): 
    if isinstance(raw, dict): raw = raw.get('result', {}).get('utterances') or raw.get('utterances') or raw.get('data', {}).get('utterances') or [] 
    out = [] 
    for i, item in enumerate(raw, start=1): 
        if isinstance(item, dict) and str(item.get('text', '')).strip(): out.append({'id': i, 'start_time': int(item.get('start_time', 0)), 'end_time': int(item.get('end_time', 0)), 'text': str(item.get('text', '')).strip()}) 
    return out 
 
def outputs(video): 
    wav = video.with_name(f'{video.stem}_16k_mono.wav') 
    js = wav.with_name(f'{wav.stem}_doubao.json') 
    srt = wav.with_name(f'{wav.stem}_doubao.srt') 
    md = video.with_name(f'{video.stem}_' + PLAIN_MD) 
    return wav, js, srt, md 
 
def write_md(md, utterances): 
    lines = [u['text'] for u in utterances if u.get('text')] 
    if not lines: raise RuntimeError(f'empty transcript: {md.name}') 
    md.write_text('\n'.join(lines) + '\n', encoding='utf-8')
 
def transcribe(video, app_id, access_key, resource_id, force_asr): 
    wav, js, srt, md = outputs(video) 
    complete = wav.exists() and js.exists() and srt.exists() and md.exists() 
    if complete and not force_asr: 
        print(f'[reuse] complete: {video.name}') 
        return 
    if force_asr or not wav.exists(): 
        print(f'[audio] extract: {video.name}') 
        run_ffmpeg_extract_wav(video, wav, sample_rate=16000, channels=1, sample_width=2) 
    else: 
        print(f'[reuse] wav: {wav.name}') 
    if force_asr or not (js.exists() and srt.exists()): 
        print(f'[asr] upload: {wav.name}') 
        utterances = normalize(asr_one_wav(wav, app_id, access_key, resource_id)) 
        save_outputs(wav, utterances) 
    else: 
        print(f'[reuse] asr: {js.name}') 
        utterances = normalize(json.loads(js.read_text(encoding='utf-8'))) 
    if force_asr or not md.exists(): 
        write_md(md, utterances) 
        print(f'[output] md: {md.name}') 
    else: 
        print(f'[reuse] md: {md.name}') 
 
def process_product_dir(product_dir, keep_root_videos, force_asr, creds, workers): 
    print(f'[product] {product_dir}') 
    organize_product_dir(product_dir, keep_root_videos) 
    videos = list(iter_author_videos(product_dir)) 
    print(f'[product] videos: {len(videos)}') 
    if not videos:
        return
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {
            ex.submit(transcribe, video, creds[0], creds[1], creds[2], force_asr): video
            for video in videos
        }
        for fut in as_completed(futures):
            video = futures[fut]
            fut.result()
 
def main(): 
    args = parse_args() 
    target = args.target_dir.resolve() 
    if not target.exists(): raise RuntimeError(f'target dir not found: {target}') 
    creds = load_creds() 
    print(f'[start] root: {target}') 
    for product_dir in iter_product_dirs(target): process_product_dir(product_dir, args.keep_root_videos, args.force_asr, creds, args.workers) 
    print('[done] all product folders finished') 
 
if __name__ == '__main__': main()
