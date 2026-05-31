"""
简化版 pipeline：
- 扫描 input_dir 下的 mp4
- 抽取 16k/mono/16bit wav（命名 <stem>_16k_mono.wav）
- 调用已验证可用的 doubao_asr_stream_demo.py 生成 _doubao.json / _doubao.srt
后续 DeepSeek 分段与切片可在生成 SRT 后继续衔接。
"""

import argparse
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List, Tuple

import yaml
from tqdm import tqdm

from .utils import ensure_dir, list_videos, log, run_ffmpeg_extract_wav, load_env_if_exists, sanitize_env
from .cut_segments import cut_one
from .deepseek_seg import process_srt
from .asr_client import asr_one_wav, save_outputs, WS_URL_DEFAULT


def load_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


# ---- helpers ----
def run_asr_with_retry(wav: Path, app_id: str, access_key: str, resource_id: str, ws_url: str, retries: int):
    for i in range(retries + 1):
        try:
            uts = asr_one_wav(wav, app_id, access_key, resource_id, ws_url=ws_url)
            save_outputs(wav, uts)
            return True, ""
        except Exception as e:
            err = str(e)
            if i == retries:
                return False, err
    return False, "未知错误"


def run_ds_with_retry(srt: Path, model: str, max_tokens: int, temperature: float, retries: int):
    for i in range(retries + 1):
        try:
            process_srt(srt, model=model, max_tokens=max_tokens, temperature=temperature)
            return True, ""
        except Exception as e:
            err = str(e)
            if i == retries:
                return False, err
    return False, "未知错误"


def ensure_wav_for_video(video: Path, sample_rate: int, channels: int, sample_width: int) -> Path:
    wav_path = video.parent / f"{video.stem}_16k_mono.wav"
    if wav_path.exists():
        log(f"[WAV] 复用 {wav_path.name}")
        return wav_path
    log(f"[WAV] 抽取音频 -> {wav_path.name}")
    run_ffmpeg_extract_wav(video, wav_path, sample_rate=sample_rate, channels=channels, sample_width=sample_width)
    return wav_path


def run_demo_asr(script_path: Path) -> None:
    """
    调用外部已验证的 doubao_asr_stream_demo.py，对 in/ 下所有 wav 批量生成 JSON/SRT。
    """
    cmd = [sys.executable, str(script_path)]
    log(f"[ASR] 调用外部脚本: {' '.join(cmd)}")
    completed = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")
    if completed.returncode != 0:
        _safe_log(completed.stdout)
        _safe_log(completed.stderr)
        raise RuntimeError(f"调用 {script_path.name} 失败，返回码 {completed.returncode}")
    else:
        _safe_log(completed.stdout)


def _safe_log(text: str) -> None:
    try:
        log(text)
    except UnicodeEncodeError:
        # 控制台编码不支持时，忽略无法编码的字符
        log(text.encode("utf-8", errors="ignore").decode("utf-8", errors="ignore"))


def run(config_path: Path) -> None:
    load_env_if_exists()
    conf = load_config(config_path)
    input_dir = Path(conf.get("input_dir", "in")).resolve()
    output_dir = Path(conf.get("output_dir", "out")).resolve()
    pattern = conf.get("glob", "*.mp4")
    sample_rate = conf.get("asr", {}).get("sample_rate", 16000)
    channels = conf.get("asr", {}).get("channels", 1)
    sample_width = conf.get("asr", {}).get("sample_width", 2)
    # 并发与重试配置
    asr_workers = conf.get("asr_workers", 1)
    asr_retries = conf.get("asr_retries", 2)
    deepseek_workers = conf.get("deepseek_workers", 8)
    deepseek_retries = conf.get("deepseek_retries", 1)
    asr_conf = conf.get("asr", {}) or {}
    deep_conf = conf.get("deepseek", {}) or {}
    model = deep_conf.get("model", "doubao-seed-1-6-251015")
    max_tokens = deep_conf.get("max_completion_tokens") or deep_conf.get("max_tokens", 800)
    ds_override = os.getenv("DEEPSEEK_MAX_TOKENS_OVERRIDE")
    if ds_override:
        try:
            max_tokens = int(ds_override)
        except ValueError:
            pass
    temperature = deep_conf.get("temperature", 0.0)
    app_id = sanitize_env(asr_conf.get("app_id") or os.getenv("DOUBAO_APP_ID"))
    access_key = sanitize_env(asr_conf.get("access_key") or os.getenv("DOUBAO_ACCESS_KEY"))
    resource_id = sanitize_env(asr_conf.get("resource_id") or os.getenv("DOUBAO_RESOURCE_ID"))
    ws_url = sanitize_env(asr_conf.get("ws_url") or os.getenv("DOUBAO_WS_URL") or WS_URL_DEFAULT)
    force_segments = conf.get("force_segments", False)
    ff_conf = conf.get("ffmpeg", {}) or {}
    prefer_nvenc = ff_conf.get("prefer_nvenc", True)
    crf = ff_conf.get("crf", 18)
    preset = ff_conf.get("preset", "medium")
    extra_args = ff_conf.get("extra_args", [])
    # 覆盖旧的重复配置（保持向后兼容）
    model = model or deep_conf.get("model", "doubao-seed-1-6-251015")
    max_tokens = max_tokens or deep_conf.get("max_completion_tokens", 800)
    temperature = temperature if temperature is not None else deep_conf.get("temperature", 0.0)

    if not input_dir.exists():
        raise FileNotFoundError(f"输入目录不存在: {input_dir}")
    ensure_dir(output_dir)

    videos: List[Path] = list_videos(input_dir, pattern)
    if not videos:
        log(f"未找到匹配文件 ({pattern}) 于 {input_dir}")
        return

    log(f"总计 {len(videos)} 个视频，准备抽取 wav")
    for video in tqdm(videos, desc="Extract wav"):
        try:
            ensure_wav_for_video(video, sample_rate, channels, sample_width)
        except Exception as exc:
            tqdm.write(f"[失败] {video.name}: {exc}")
            return

    # 统一调用已验证可用的 ASR demo，对 in/ 下全部 wav 批量识别
    if not (app_id and access_key and resource_id):
        raise RuntimeError("缺少豆包密钥，请在 config.yml asr.* 或环境变量中提供")

    # 并发 ASR
    log("开始 ASR (并发={}) ...".format(asr_workers))
    wavs = list(input_dir.glob("*_16k_mono.wav"))
    asr_results: List[Tuple[Path, bool, str]] = []
    with ThreadPoolExecutor(max_workers=asr_workers) as ex:
        futures = {
            ex.submit(run_asr_with_retry, wav, app_id, access_key, resource_id, ws_url, asr_retries): wav
            for wav in wavs
        }
        for fut in tqdm(as_completed(futures), total=len(futures), desc="ASR"):
            wav = futures[fut]
            ok, err = fut.result()
            asr_results.append((wav, ok, err))
            if not ok:
                log(f"[ASR失败] {wav.name}: {err}")

    # 并发 DeepSeek
    log("开始 Doubao Seed 拆段 (并发={}) ...".format(deepseek_workers))
    ds_targets = []
    for wav, ok, err in asr_results:
        stem = wav.stem
        srt_path = wav.parent / f"{stem}_doubao.srt"
        if ok and srt_path.exists():
            ds_targets.append((wav, srt_path))
        else:
            log(f"[跳过 DeepSeek] {stem}, 原因: ASR 失败或缺 SRT")

    ds_done = []
    with ThreadPoolExecutor(max_workers=deepseek_workers) as ex:
        futures = {
            ex.submit(run_ds_with_retry, srt, model, max_tokens, temperature, deepseek_retries): (wav, srt)
            for wav, srt in ds_targets
        }
        for fut in tqdm(as_completed(futures), total=len(futures), desc="DeepSeek"):
            wav, srt = futures[fut]
            ok, err = fut.result()
            if ok:
                ds_done.append((wav, srt))
            else:
                log(f"[DeepSeek失败] {srt.name}: {err}")

    # 切片（串行）
    log("开始切片...")
    for wav, srt in ds_done:
        stem = wav.stem
        seg_json = wav.parent / f"{stem}_doubao_segments.json"
        seg_txt = wav.parent / f"{stem}_doubao_segments.txt"
        seg_file = seg_json if seg_json.exists() else seg_txt
        if not seg_file.exists():
            log(f"[跳过切片] 未找到 segments: {seg_file.name}")
            continue
        out_dir = output_dir / stem.replace("_16k_mono", "")
        try:
            cut_one(
                input_dir / f"{stem.replace('_16k_mono','')}.mp4",
                srt,
                seg_file,
                out_dir,
                prefer_nvenc,
                crf,
                preset,
                extra_args,
            )
            log(f"[切片完成] {out_dir}")
        except Exception as exc:
            log(f"[切片失败] {out_dir}: {exc}")

    log("流水线完成。")


def parse_args(argv):
    parser = argparse.ArgumentParser(description="简化版批量 ASR 流水线（调用外部 doubao_asr_stream_demo.py）")
    parser.add_argument("--config", type=Path, default=Path("config.yml"), help="配置文件路径")
    parser.add_argument("--deepseek-max-tokens", type=int, default=None, help="覆盖 DeepSeek max_tokens")
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = parse_args(sys.argv[1:])
    if args.deepseek_max_tokens is not None:
        # 通过环境变量传递覆盖值，避免改动 pipeline_batch 的调用方式
        os.environ["DEEPSEEK_MAX_TOKENS_OVERRIDE"] = str(args.deepseek_max_tokens)
    run(args.config)
