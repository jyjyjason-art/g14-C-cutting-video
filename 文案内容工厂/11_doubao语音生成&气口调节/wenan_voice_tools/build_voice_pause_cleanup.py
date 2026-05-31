import argparse 
import importlib.util 
import os 
from pathlib import Path 
 
TOOL_DIRNAME = 'wenan_voice_tools' 
OUT_DIRNAME = 'out' 
REF_SCRIPT = Path(r'C:/cutting/shrink_silence.py') 
 
def load_ref(): 
    spec = importlib.util.spec_from_file_location('shrink_ref', REF_SCRIPT) 
    mod = importlib.util.module_from_spec(spec) 
    assert spec and spec.loader 
    spec.loader.exec_module(mod) 
    return mod 
 
def detect_project_root(): 
    script_dir = Path(__file__).resolve().parent 
    return script_dir.parent if script_dir.name == TOOL_DIRNAME else script_dir 
 
def map_output_path(project_root, infile): 
    rel = infile.relative_to(project_root) 
    base = rel.with_suffix('') 
    suffix = infile.suffix or ".wav"
    return project_root / OUT_DIRNAME / base.parent / f"{base.name}_shrinked{suffix}"
 
def is_reusable(infile, outfile, force): 
    if force or not outfile.exists(): 
        return False 
    return outfile.stat().st_mtime >= infile.stat().st_mtime and bool(outfile.stat().st_size)
 
def find_audio_files(project_root, ref): 
    files = [] 
    for path in project_root.rglob('*'): 
        if not path.is_file(): 
            continue 
        rel_parts = path.relative_to(project_root).parts
        if TOOL_DIRNAME in rel_parts or OUT_DIRNAME in rel_parts:
            continue 
        if ref.is_audio_file(str(path)): 
            files.append(path) 
    return sorted(files) 
 
def main(): 
    parser = argparse.ArgumentParser() 
    parser.add_argument('--force', action='store_true') 
    args = parser.parse_args() 
    if not REF_SCRIPT.exists(): 
        print(f'[fail] reference script not found: {REF_SCRIPT}') 
        return int(1) 
    ref = load_ref() 
    project_root = detect_project_root() 
    out_root = project_root / OUT_DIRNAME 
    out_root.mkdir(parents=True, exist_ok=True)
 
    audio_files = find_audio_files(project_root, ref) 
    if not audio_files: 
        print(f'[info] no audio files found under: {project_root}') 
        return int(0) 
    ok_count = int(0) 
    reuse_count = int(0) 
    fail_count = int(0) 
    print(f'[start] {len(audio_files)} audio files') 
    for infile in audio_files: 
        outfile = map_output_path(project_root, infile) 
        outfile.parent.mkdir(parents=True, exist_ok=True) 
        if is_reusable(infile, outfile, args.force): 
            print(f'[reuse] {infile.name}') 
            reuse_count += int(1)
            continue 
        ref.process_one(str(infile), str(outfile)) 
        if outfile.exists(): 
            os.utime(outfile, (infile.stat().st_atime, infile.stat().st_mtime)) 
            ok_count += int(1)
        else: 
            fail_count += int(1)
    print(f'[done] ok={ok_count} reuse={reuse_count} fail={fail_count} out={out_root}') 
    return int(fail_count != 0) 
 
if __name__ == '__main__': 
    raise SystemExit(main())
