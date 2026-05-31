import argparse
import csv
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable


URL_RE = re.compile(r"https?://[^\s\"'<>]+")


@dataclass(frozen=True)
class DownloadItem:
    url: str
    platform: str


def classify_platform(url: str) -> str:
    lowered = url.lower()
    if "douyin.com" in lowered or "iesdouyin.com" in lowered or "v.douyin.com" in lowered:
        return "douyin"
    if "xiaohongshu.com" in lowered or "xhslink.com" in lowered:
        return "xiaohongshu"
    return "other"


def extract_urls_from_text(text: str) -> list[str]:
    return URL_RE.findall(text)


def extract_urls_from_obj(obj: object) -> list[str]:
    urls: list[str] = []
    if isinstance(obj, str):
        urls.extend(extract_urls_from_text(obj))
    elif isinstance(obj, dict):
        for value in obj.values():
            urls.extend(extract_urls_from_obj(value))
    elif isinstance(obj, list):
        for value in obj:
            urls.extend(extract_urls_from_obj(value))
    return urls


def load_urls(path: Path) -> list[str]:
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md", ".log"}:
        return extract_urls_from_text(path.read_text(encoding="utf-8", errors="ignore"))
    if suffix == ".csv":
        urls: list[str] = []
        with path.open("r", encoding="utf-8-sig", errors="ignore", newline="") as fh:
            for row in csv.reader(fh):
                for cell in row:
                    urls.extend(extract_urls_from_text(cell))
        return urls
    if suffix in {".json", ".jsonl"}:
        text = path.read_text(encoding="utf-8", errors="ignore")
        if suffix == ".jsonl":
            urls: list[str] = []
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    urls.extend(extract_urls_from_obj(json.loads(line)))
                except json.JSONDecodeError:
                    urls.extend(extract_urls_from_text(line))
            return urls
        try:
            return extract_urls_from_obj(json.loads(text))
        except json.JSONDecodeError:
            return extract_urls_from_text(text)
    return extract_urls_from_text(path.read_text(encoding="utf-8", errors="ignore"))


def dedupe_keep_order(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        normalized = item.strip()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        result.append(normalized)
    return result


def find_yt_dlp(explicit: str | None) -> str:
    candidates = [
        explicit,
        r"C:\Users\Junzhang\AppData\Local\Programs\Python\Python310\Scripts\yt-dlp.exe",
        r"C:\Users\Junzhang\Documents\江湖工具箱文件夹\江湖工具箱\MinApp\yt-dlp.exe",
        "yt-dlp",
    ]
    for candidate in candidates:
        if not candidate:
            continue
        if Path(candidate).exists():
            return candidate
        try:
            subprocess.run(
                [candidate, "--version"],
                check=True,
                capture_output=True,
                text=True,
            )
            return candidate
        except Exception:
            continue
    raise FileNotFoundError("未找到可用的 yt-dlp。")


def find_ffmpeg(explicit: str | None) -> str | None:
    candidates = [
        explicit,
        r"C:\ffmpeg\ffmpeg-7.1.1-full_build\bin",
        r"C:\Users\Junzhang\Documents\江湖工具箱文件夹\江湖工具箱\JHlib\ffmpeg",
    ]
    for candidate in candidates:
        if not candidate:
            continue
        path = Path(candidate)
        if path.is_dir() and (path / "ffmpeg.exe").exists():
            return str(path)
        if path.is_file() and path.name.lower() == "ffmpeg.exe":
            return str(path.parent)
    return None


def build_items(urls: list[str]) -> list[DownloadItem]:
    return [DownloadItem(url=url, platform=classify_platform(url)) for url in urls]


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def run_downloads(
    items: list[DownloadItem],
    archive_root: Path,
    yt_dlp_bin: str,
    ffmpeg_dir: str | None,
    cookies: str | None,
    cookies_from_browser: str | None,
    dry_run: bool,
) -> dict[str, object]:
    ensure_dir(archive_root)
    archive_file = archive_root / "downloaded_urls.txt"
    reports_dir = archive_root / "_reports"
    ensure_dir(reports_dir)

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = reports_dir / f"run_{run_id}.json"
    run_report: dict[str, object] = {
        "run_id": run_id,
        "started_at": datetime.now().isoformat(timespec="seconds"),
        "archive_root": str(archive_root),
        "yt_dlp": yt_dlp_bin,
        "ffmpeg_dir": ffmpeg_dir,
        "dry_run": dry_run,
        "items": [],
    }

    grouped: dict[str, list[str]] = {}
    for item in items:
        grouped.setdefault(item.platform, []).append(item.url)

    base_args = [
        yt_dlp_bin,
        "--no-update",
        "--no-playlist",
        "--no-overwrites",
        "--download-archive",
        str(archive_file),
        "--write-info-json",
        "--write-description",
        "--write-thumbnail",
        "--windows-filenames",
        "--concurrent-fragments",
        "4",
    ]
    if ffmpeg_dir:
        base_args.extend(["--ffmpeg-location", ffmpeg_dir])
    if cookies:
        base_args.extend(["--cookies", cookies])
    if cookies_from_browser:
        base_args.extend(["--cookies-from-browser", cookies_from_browser])
    if dry_run:
        base_args.append("--simulate")

    for platform, urls in grouped.items():
        platform_root = archive_root / platform
        ensure_dir(platform_root)
        output_template = (
            str(platform_root / "%(upload_date,release_date|unknown_date)s" / "%(id)s" / "%(title)s [%(id)s].%(ext)s")
        )
        cmd = list(base_args)
        cmd.extend(["-o", output_template])
        cmd.extend(urls)

        result = subprocess.run(cmd, capture_output=True, text=True)
        item_report = {
            "platform": platform,
            "count": len(urls),
            "returncode": result.returncode,
            "command": cmd,
            "stdout_tail": result.stdout[-4000:],
            "stderr_tail": result.stderr[-4000:],
            "urls": urls,
        }
        cast_items = run_report["items"]
        assert isinstance(cast_items, list)
        cast_items.append(item_report)

    run_report["finished_at"] = datetime.now().isoformat(timespec="seconds")
    report_path.write_text(json.dumps(run_report, ensure_ascii=False, indent=2), encoding="utf-8")
    run_report["report_path"] = str(report_path)
    return run_report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="批量下载抖音/小红书链接，并按平台归档。",
    )
    parser.add_argument(
        "inputs",
        nargs="+",
        help="链接文件路径，支持 txt/csv/json/jsonl；也可以直接传单个 URL。",
    )
    parser.add_argument(
        "--archive-root",
        default=str(Path(r"c:\cutting video\in\social_archive")),
        help="归档根目录。",
    )
    parser.add_argument(
        "--yt-dlp",
        dest="yt_dlp_bin",
        help="自定义 yt-dlp 路径。",
    )
    parser.add_argument(
        "--ffmpeg-dir",
        help="自定义 ffmpeg 目录。",
    )
    parser.add_argument(
        "--cookies",
        help="cookies.txt 路径。",
    )
    parser.add_argument(
        "--cookies-from-browser",
        choices=["chrome", "edge", "firefox", "brave", "safari", "chromium"],
        help="从浏览器读取 cookies。",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只验证和打印流程，不真正下载。",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    raw_urls: list[str] = []

    for raw_input in args.inputs:
        if raw_input.startswith("http://") or raw_input.startswith("https://"):
            raw_urls.append(raw_input)
            continue
        path = Path(raw_input)
        if not path.exists():
            print(f"[warn] 输入不存在，跳过: {raw_input}")
            continue
        raw_urls.extend(load_urls(path))

    urls = dedupe_keep_order(raw_urls)
    if not urls:
        print("没有解析到可下载链接。")
        return 2

    items = build_items(urls)
    unsupported = [item.url for item in items if item.platform == "other"]
    if unsupported:
        print("以下链接域名未识别，仍会尝试下载：")
        for url in unsupported:
            print(f"  - {url}")

    yt_dlp_bin = find_yt_dlp(args.yt_dlp_bin)
    ffmpeg_dir = find_ffmpeg(args.ffmpeg_dir)
    archive_root = Path(args.archive_root)

    print(f"待处理链接数: {len(items)}")
    print(f"归档目录: {archive_root}")
    print(f"yt-dlp: {yt_dlp_bin}")
    if ffmpeg_dir:
        print(f"ffmpeg: {ffmpeg_dir}")

    report = run_downloads(
        items=items,
        archive_root=archive_root,
        yt_dlp_bin=yt_dlp_bin,
        ffmpeg_dir=ffmpeg_dir,
        cookies=args.cookies,
        cookies_from_browser=args.cookies_from_browser,
        dry_run=args.dry_run,
    )

    print(f"运行报告: {report['report_path']}")
    item_reports = report.get("items", [])
    if isinstance(item_reports, list):
        failures = [item for item in item_reports if item.get("returncode") != 0]
        if failures:
            print(f"失败分组数: {len(failures)}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
