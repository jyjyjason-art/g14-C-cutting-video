"""
批处理入口：遍历 in_batch_processing/ 下的子文件夹，每个子文件夹单独调用原有 pipeline。
输出按子目录归档到 out/<子目录名>/。
"""

import argparse
import copy
import sys
import tempfile
from pathlib import Path

import yaml

from . import pipeline
from .utils import ensure_dir, list_videos, load_env_if_exists, log


def parse_args(argv):
    parser = argparse.ArgumentParser(description="批量处理 in_batch_processing 下的子目录")
    parser.add_argument("--config", type=Path, default=Path("config.yml"), help="基础配置文件路径")
    parser.add_argument(
        "--batch-dir",
        type=Path,
        default=Path("in_batch_processing"),
        help="批处理根目录（内部每个子目录含待处理 mp4）",
    )
    return parser.parse_args(argv)


def _build_sub_config(base_conf: dict, input_dir: Path, output_root: Path) -> dict:
    conf = copy.deepcopy(base_conf)
    conf["input_dir"] = str(input_dir)
    conf["output_dir"] = str(output_root / input_dir.name)
    return conf


def _write_temp_config(conf: dict) -> Path:
    tmp = tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False, encoding="utf-8")
    yaml.safe_dump(conf, tmp, allow_unicode=True, sort_keys=False)
    tmp_path = Path(tmp.name)
    tmp.close()
    return tmp_path


def run_batch(config_path: Path, batch_dir: Path) -> None:
    load_env_if_exists()
    base_conf = pipeline.load_config(config_path)
    pattern = base_conf.get("glob", "*.mp4")
    output_root = Path(base_conf.get("output_dir", "out")).resolve()

    ensure_dir(batch_dir)
    subdirs = [p for p in sorted(batch_dir.iterdir()) if p.is_dir()]
    if not subdirs:
        log(f"[batch] {batch_dir} 为空，无需处理")
        return

    for subdir in subdirs:
        videos = list_videos(subdir, pattern)
        if not videos:
            log(f"[batch] 跳过 {subdir.name}: 未找到匹配 {pattern} 的视频")
            continue
        log(f"[batch] 处理子目录 {subdir.name}，发现 {len(videos)} 个视频")
        sub_conf = _build_sub_config(base_conf, subdir, output_root)
        tmp_conf = _write_temp_config(sub_conf)
        try:
            pipeline.run(tmp_conf)
        except Exception as exc:  # noqa: BLE001 - 顶层入口需要记录异常
            log(f"[batch] 子目录 {subdir.name} 失败: {exc}")
        finally:
            tmp_conf.unlink(missing_ok=True)


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    run_batch(args.config, args.batch_dir)


if __name__ == "__main__":
    main()
