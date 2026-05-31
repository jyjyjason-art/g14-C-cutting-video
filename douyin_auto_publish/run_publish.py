import argparse
import csv
import hashlib
import json
import os
import re
import sys
import time
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from PIL import Image
from playwright.sync_api import Locator, Page, TimeoutError, sync_playwright


DEFAULT_UPLOAD_URL = "https://creator.douyin.com/creator-micro/content/upload"
DOUYIN_PAGE_URL_MARKERS = [
    "creator.douyin.com/creator-micro/content/upload",
    "creator.douyin.com/creator-micro/content/post/video",
    "creator.douyin.com/creator-micro",
]
BASE_DIR = Path(__file__).resolve().parent
PROFILE_DIR = BASE_DIR / "browser_profile"
ARTIFACTS_DIR = BASE_DIR / "artifacts"
DEFAULT_SELECTORS_PATH = BASE_DIR / "selectors" / "douyin_default_selectors.json"
VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}
DEFAULT_BATCH_SLOTS = [f"{index:02d}" for index in range(1, 11)]
CSV_PATH_CANDIDATES = ["视频信息/发布映射.csv", "视频信息/10条发布映射.csv"]
VIDEO_DIR_CANDIDATES = ["待发布视频", "待发布视频文件"]
VERTICAL_COVER_DIR_CANDIDATES = ["竖封面", "竖封面文件", "封面文件"]
HORIZONTAL_COVER_DIR_CANDIDATES = ["横封面", "横封面文件"]


def parse_publish_time(value: str) -> datetime:
    formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y/%m/%d %H:%M",
        "%Y-%m-%dT%H:%M",
        "%Y/%m/%d %H:%M",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    raise ValueError("publish_time 格式错误，请使用 YYYY-MM-DD HH:MM")


def load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def load_csv_rows(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def read_image_size(path: Path) -> tuple[int, int]:
    with Image.open(path) as image:
        return image.size


def normalize_cover_image(path: Optional[Path], mode: str) -> Optional[Path]:
    if path is None:
        return None
    if not path.exists():
        raise FileNotFoundError(f"{mode}封面文件不存在: {path}")

    target_ratio = 3 / 4 if mode == "竖" else 4 / 3
    width, height = read_image_size(path)
    ratio = width / height
    needs_safe_copy = any(ord(char) > 0xFFFF for char in path.name)
    if abs(ratio - target_ratio) <= 0.02 and not needs_safe_copy:
        return path

    if ratio < target_ratio:
        crop_width = width
        crop_height = round(width / target_ratio)
    else:
        crop_height = height
        crop_width = round(height * target_ratio)

    normalized_hash = hashlib.md5(str(path).encode("utf-8")).hexdigest()
    normalized_name = f"normalized_{'vertical' if mode == '竖' else 'horizontal'}_{normalized_hash}.png"
    normalized_path = ARTIFACTS_DIR / normalized_name
    left = max((width - crop_width) // 2, 0)
    top = max((height - crop_height) // 2, 0)
    with Image.open(path) as image:
        image.convert("RGB").crop((left, top, left + crop_width, top + crop_height)).save(normalized_path)
    new_width, new_height = read_image_size(normalized_path)
    print(
        f"{mode}封面尺寸不符合要求，已生成裁剪版本: {normalized_path} "
        f"({width}x{height} -> {new_width}x{new_height})"
    )
    return normalized_path


def normalize_task(task: Dict[str, Any]) -> Dict[str, Any]:
    if task.get("cover_image_path") and not task.get("vertical_cover_path"):
        task["vertical_cover_path"] = task["cover_image_path"]
    if task.get("cover_path") and not task.get("vertical_cover_path"):
        task["vertical_cover_path"] = task["cover_path"]
    if task.get("product_description") and not task.get("product_short_title"):
        task["product_short_title"] = task["product_description"]
    if "dry_run" not in task:
        task["dry_run"] = True
    if "hold_seconds" not in task:
        task["hold_seconds"] = 30

    required_fields = [
        "video_path",
        "video_description",
        "product_link",
        "product_short_title",
        "publish_time",
    ]
    missing = [field for field in required_fields if not task.get(field)]
    if missing:
        raise ValueError(f"任务文件缺少字段: {', '.join(missing)}")

    publish_time = parse_publish_time(str(task["publish_time"]))
    task["publish_time"] = publish_time.strftime("%Y-%m-%d %H:%M")
    return task


def load_task(task_path: Path) -> Dict[str, Any]:
    task = load_json(task_path)
    return normalize_task(task)


def load_selectors(selectors_path: Path) -> Dict[str, List[str]]:
    selectors = load_json(selectors_path)
    if not isinstance(selectors, dict):
        raise ValueError("selectors 配置格式错误，根节点必须是对象")

    normalized: Dict[str, List[str]] = {}
    for key, value in selectors.items():
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ValueError(f"selectors.{key} 必须是字符串数组")
        normalized[key] = value
    return normalized


def resolve_path(task_path: Path, raw_path: Optional[str]) -> Optional[Path]:
    if not raw_path:
        return None
    candidate = Path(raw_path)
    if candidate.is_absolute():
        return candidate
    return (task_path.parent / candidate).resolve()


def normalize_slot(slot: str) -> str:
    return str(slot).zfill(2)


def row_slot(row: Dict[str, str]) -> str:
    return normalize_slot((row.get("槽位") or row.get("文件夹编号") or "").strip())


def find_single_video(slot_dir: Path) -> Path:
    files = [path for path in sorted(slot_dir.iterdir()) if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS]
    if not files:
        raise RuntimeError(f"槽位目录没有视频: {slot_dir}")
    if len(files) > 1:
        raise RuntimeError(f"槽位目录存在多个视频: {slot_dir}")
    return files[0]


def resolve_cover_from_batch(batch_dir: Path, filename: str, preferred_dirs: List[str]) -> Optional[Path]:
    if not filename:
        return None
    for dir_name in preferred_dirs:
        candidate = batch_dir / dir_name / filename
        if candidate.exists():
            return candidate
    return None


def first_existing_path(base_dir: Path, relative_paths: List[str], label: str) -> Path:
    for relative_path in relative_paths:
        candidate = base_dir / relative_path
        if candidate.exists():
            return candidate
    return base_dir / relative_paths[0]


def load_slot_task(batch_dir: Path, slot: str) -> Dict[str, Any]:
    normalized_slot = normalize_slot(slot)
    video_root = first_existing_path(batch_dir, VIDEO_DIR_CANDIDATES, "待发布视频目录")
    slot_dir = video_root / normalized_slot
    csv_path = first_existing_path(batch_dir, CSV_PATH_CANDIDATES, "发布映射 CSV")
    if not slot_dir.exists():
        raise FileNotFoundError(f"槽位目录不存在: {slot_dir}")
    if not csv_path.exists():
        raise FileNotFoundError(f"映射文件不存在: {csv_path}")

    video_path = find_single_video(slot_dir)
    rows = load_csv_rows(csv_path)
    row = next((item for item in rows if row_slot(item) == normalized_slot), None)
    if row is None:
        raise RuntimeError(f"映射文件中未找到槽位 {normalized_slot}")

    vertical_cover_name = (row.get("竖封面文件名") or row.get("封面文件名") or "").strip()
    horizontal_cover_name = (row.get("横封面文件名") or "").strip()
    vertical_cover_path = resolve_cover_from_batch(batch_dir, vertical_cover_name, VERTICAL_COVER_DIR_CANDIDATES)
    horizontal_cover_path = resolve_cover_from_batch(batch_dir, horizontal_cover_name, HORIZONTAL_COVER_DIR_CANDIDATES)

    task = {
        "video_path": str(video_path),
        "vertical_cover_path": str(vertical_cover_path) if vertical_cover_path else None,
        "horizontal_cover_path": str(horizontal_cover_path) if horizontal_cover_path else None,
        "video_description": (row.get("视频描述") or "").strip(),
        "product_link": (row.get("商品链接") or "").strip(),
        "product_short_title": (row.get("商品短标题") or "").strip(),
        "publish_time": (row.get("定时发布时间") or "").strip(),
        "dry_run": True,
        "hold_seconds": 30,
    }
    return normalize_task(task)


def first_visible(page: Page, selectors: Iterable[str], timeout_ms: int = 2000) -> Optional[Locator]:
    for selector in selectors:
        locator = page.locator(selector).first
        try:
            locator.wait_for(state="visible", timeout=timeout_ms)
            return locator
        except TimeoutError:
            continue
    return None


def require_visible(page: Page, selectors: Iterable[str], field_name: str, timeout_ms: int = 2000) -> Locator:
    locator = first_visible(page, selectors, timeout_ms=timeout_ms)
    if locator is None:
        raise RuntimeError(f"未找到 {field_name}")
    return locator


def click_first(page: Page, selectors: Iterable[str], field_name: str, timeout_ms: int = 2000) -> Locator:
    locator = require_visible(page, selectors, field_name, timeout_ms=timeout_ms)
    locator.click()
    return locator


def dismiss_known_overlays(page: Page) -> None:
    with suppress(Exception):
        page.keyboard.press("Escape")
        time.sleep(0.2)
    candidates = [
        "button:has-text('我知道了')",
        "text=我知道了",
        "button:has-text('知道了')",
        "text=知道了",
        "button:has-text('关闭')",
    ]
    for selector in candidates:
        locator = first_visible(page, [selector], timeout_ms=500)
        if locator is None:
            continue
        try:
            locator.click(timeout=1000)
            time.sleep(0.3)
        except Exception:
            continue


def discard_previous_draft_prompt(page: Page) -> bool:
    try:
        clicked = page.evaluate(
            """() => {
                const nodes = Array.from(document.querySelectorAll('button, span, div, a'));
                const discardText = String.fromCharCode(25918, 24323);
                const target = nodes.find((node) => (node.innerText || '').trim() === discardText);
                if (!target) return false;
                target.click();
                return true;
            }"""
        )
        if clicked:
            time.sleep(1)
            print("已放弃上次未发布草稿，继续本次上传")
            return True
    except Exception:
        pass
    return False


def fill_locator(locator: Locator, value: str) -> None:
    tag_name = (locator.evaluate("el => el.tagName") or "").lower()
    is_contenteditable = bool(locator.evaluate("el => el.isContentEditable"))
    locator.click()
    if tag_name in {"input", "textarea"}:
        locator.fill("")
        locator.fill(value)
        return

    if is_contenteditable:
        locator.press("ControlOrMeta+a")
        locator.press("Delete")
        locator.type(value, delay=20)
        return

    raise RuntimeError("定位到的元素不支持输入")


def fill_first(page: Page, selectors: Iterable[str], value: str, field_name: str, timeout_ms: int = 2000) -> Locator:
    locator = require_visible(page, selectors, field_name, timeout_ms=timeout_ms)
    fill_locator(locator, value)
    return locator


def set_file_on_visible_input(page: Page, file_path: Path, field_name: str) -> None:
    inputs = page.locator("input[type='file']")
    count = inputs.count()
    last_error: Optional[Exception] = None
    for index in range(count - 1, -1, -1):
        candidate = inputs.nth(index)
        try:
            candidate.set_input_files(str(file_path), timeout=1500)
            print(f"已设置 {field_name}: {file_path}")
            return
        except Exception as exc:
            last_error = exc
            continue
    if set_file_on_input_via_cdp(page, file_path, field_name):
        return
    if last_error is not None:
        print(f"{field_name} 文件上传框设置失败: {last_error}", file=sys.stderr)
    raise RuntimeError(f"未找到可用的 {field_name} 文件上传框")


def set_file_on_input_via_cdp(page: Page, file_path: Path, field_name: str) -> bool:
    try:
        cdp = page.context.new_cdp_session(page)
        document = cdp.send("DOM.getDocument", {"depth": 1})
        node_id = cdp.send(
            "DOM.querySelector",
            {"nodeId": document["root"]["nodeId"], "selector": "input[type='file']"},
        ).get("nodeId", 0)
        if not node_id:
            return False
        cdp.send("DOM.setFileInputFiles", {"nodeId": node_id, "files": [str(file_path)]})
        print(f"已通过 CDP 设置 {field_name}: {file_path}")
        return True
    except Exception as exc:
        print(f"CDP 设置 {field_name} 失败: {exc}", file=sys.stderr)
        return False


def first_visible_in_scope(scope: Locator, selectors: Iterable[str], timeout_ms: int = 2000) -> Optional[Locator]:
    for selector in selectors:
        locator = scope.locator(selector).first
        try:
            locator.wait_for(state="visible", timeout=timeout_ms)
            return locator
        except TimeoutError:
            continue
    return None


def find_visible_modal(page: Page, timeout_ms: int = 5000) -> Optional[Locator]:
    deadline = time.time() + (timeout_ms / 1000)
    modal_selectors = [
        ".dy-creator-content-modal:has(input[type='file'])",
        ".dy-creator-content-modal-content:has(input[type='file'])",
        ".dy-creator-content-modal-wrap:has(input[type='file'])",
        ".dy-creator-content-modal",
        ".semi-modal-wrap:has(.crop-origin-ZLBzHB)",
        ".semi-modal-wrap:has(.ReactCrop__crop-selection)",
        ".semi-modal-wrap:has(input[type='file'])",
        "[role='dialog']:has(.crop-origin-ZLBzHB)",
        "[role='dialog']:has(.ReactCrop__crop-selection)",
        "[role='dialog']:has(input[type='file'])",
        ".semi-modal-wrap",
        "[role='dialog']",
    ]
    while time.time() < deadline:
        for selector in modal_selectors:
            candidate = page.locator(selector).last
            try:
                candidate.wait_for(state="visible", timeout=500)
                return candidate
            except Exception:
                continue
        time.sleep(0.2)
    return None


def set_file_on_visible_input_in_scope(scope: Locator, file_path: Path, field_name: str) -> None:
    inputs = scope.locator("input[type='file']")
    count = inputs.count()
    for index in range(count - 1, -1, -1):
        candidate = inputs.nth(index)
        try:
            candidate.set_input_files(str(file_path), timeout=1500)
            print(f"已设置 {field_name}: {file_path}")
            return
        except Exception:
            continue
    raise RuntimeError(f"未在当前弹窗中找到可用的 {field_name} 文件上传框")


def wait_until_hidden(locator: Locator, timeout_ms: int = 10000) -> bool:
    try:
        locator.wait_for(state="hidden", timeout=timeout_ms)
        return True
    except Exception:
        return False


def click_first_in_scope(scope: Locator, selectors: Iterable[str], field_name: str, timeout_ms: int = 2000) -> Locator:
    locator = first_visible_in_scope(scope, selectors, timeout_ms=timeout_ms)
    if locator is None:
        raise RuntimeError(f"未找到 {field_name}")
    locator.click()
    return locator


def wait_until_enabled(locator: Locator, timeout_ms: int = 15000) -> bool:
    deadline = time.time() + (timeout_ms / 1000)
    while time.time() < deadline:
        try:
            if locator.is_visible(timeout=200) and locator.is_enabled():
                return True
        except Exception:
            pass
        time.sleep(0.3)
    return False


def wait_until_enabled_with_cover_retry(
    page: Page,
    locator: Locator,
    timeout_ms: int = 60000,
) -> bool:
    deadline = time.time() + (timeout_ms / 1000)
    while time.time() < deadline:
        if wait_until_enabled(locator, timeout_ms=1500):
            return True
        click_cover_thumbnail_candidate(page)
    return False


def click_cover_thumbnail_candidate(page: Page) -> bool:
    direct_selectors = [
        ".presetItem-ZUfo3X",
        "[class*='presetItem']",
    ]
    for selector in direct_selectors:
        locator_group = page.locator(selector)
        count = locator_group.count()
        if count == 0:
            continue
        for index in range(count):
            locator = locator_group.nth(index)
            try:
                if not locator.is_visible(timeout=300):
                    continue
                box = locator.bounding_box()
                if box is None or box["y"] < 560:
                    continue
                locator.click(timeout=1500, force=True)
                print(f"已选择封面缩略图: {selector}[{index}]")
                return True
            except Exception:
                continue

    images = page.locator("img")
    count = images.count()
    for index in range(count):
        candidate = images.nth(index)
        try:
            if not candidate.is_visible(timeout=200):
                continue
            box = candidate.bounding_box()
            if box is None:
                continue
            if box["x"] > 500 or box["y"] < 500:
                continue
            if box["width"] < 20 or box["width"] > 140:
                continue
            if box["height"] < 20 or box["height"] > 140:
                continue
            candidate.click(timeout=1500)
            print("已选择封面缩略图")
            return True
        except Exception:
            continue
    return False


def wait_for_cover_dialog(page: Page, mode: str, timeout_ms: int = 8000) -> None:
    markers = [
        "button:has-text('设置横封面')",
        "text=设置横封面",
        "button:has-text('完成')",
        "text=完成",
        "button:has-text('上传封面')",
        "text=上传封面",
    ]
    if first_visible(page, markers, timeout_ms=timeout_ms) is None:
        raise RuntimeError(f"未进入{mode}封面弹窗")


def switch_to_horizontal_cover_tab(page: Page) -> None:
    tab = require_visible(
        page,
        [
            "[role='tab']:has-text('设置横封面')",
            ".semi-tabs-tab:has-text('设置横封面')",
            "text=设置横封面",
        ],
        "设置横封面标签",
        timeout_ms=10000,
    )
    try:
        tab.click(timeout=2000)
    except Exception:
        tab.click(force=True)
    time.sleep(0.8)
    print("已切换到横封面标签")


def take_snapshot(page: Page, name_prefix: str) -> Path:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    snapshot_path = ARTIFACTS_DIR / f"{name_prefix}_{timestamp}.png"
    page.screenshot(path=str(snapshot_path), full_page=True)
    return snapshot_path


def save_page_html(page: Page, name_prefix: str) -> Path:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    html_path = ARTIFACTS_DIR / f"{name_prefix}_{timestamp}.html"
    html_path.write_text(page.content(), encoding="utf-8")
    return html_path


def wait_for_login(page: Page, selectors: Dict[str, List[str]]) -> None:
    print("检查登录状态...")
    for _ in range(180):
        if "/creator-micro/home" in page.url and "login" not in page.url:
            print("已登录，当前位于首页，准备跳转上传页")
            page.goto(DEFAULT_UPLOAD_URL, wait_until="domcontentloaded")

        if "/creator-micro/content/upload" in page.url and "login" not in page.url:
            ready = first_visible(page, selectors["upload_ready"], timeout_ms=1000)
            if ready is not None:
                print("已进入上传页")
                return
        time.sleep(1)
    raise RuntimeError("等待登录超时，请确认已完成扫码登录")


def upload_video(page: Page, selectors: Dict[str, List[str]], video_file: Path) -> None:
    if not video_file.exists():
        raise FileNotFoundError(f"???????: {video_file}")

    discard_previous_draft_prompt(page)
    dismiss_known_overlays(page)

    inputs = page.locator("input[type='file']")
    count = inputs.count()
    last_error: Optional[Exception] = None
    for index in range(count):
        candidate = inputs.nth(index)
        try:
            accept = (candidate.get_attribute("accept") or "").lower()
            if accept and not any(token in accept for token in ["video", ".mp4", ".mov", ".webm", ".m4v", ".avi", ".mkv"]):
                continue
            candidate.set_input_files(str(video_file), timeout=60000)
            print(f"???????: {video_file}")
            if first_visible(page, selectors["post_upload_ready"], timeout_ms=180000) is None:
                raise RuntimeError("???????????????")
            return
        except Exception as exc:
            last_error = exc
            continue

    upload_button_text = "".join(chr(code) for code in [19978, 20256, 35270, 39057])
    click_upload_text = "".join(chr(code) for code in [28857, 20987, 19978, 20256])
    trigger = first_visible(
        page,
        [f"button:has-text('{upload_button_text}')", f"button:has-text('{click_upload_text}')"],
        timeout_ms=5000,
    )
    if trigger is not None:
        try:
            with page.expect_file_chooser(timeout=3000) as chooser_info:
                trigger.click()
            chooser_info.value.set_files(str(video_file))
            print(f"已通过文件选择器选择视频文件: {video_file}")
            if first_visible(page, selectors["post_upload_ready"], timeout_ms=180000) is None:
                raise RuntimeError("视频上传后页面未进入可编辑状态")
            return
        except Exception:
            pass

    set_file_on_visible_input(page, video_file, "视频")
    print(f"已选择视频文件: {video_file}")
    if first_visible(page, selectors["post_upload_ready"], timeout_ms=180000) is None:
        raise RuntimeError("视频上传后页面未进入可编辑状态")


def upload_cover(page: Page, selectors: Dict[str, List[str]], cover_file: Optional[Path], mode: str) -> None:
    if cover_file is None:
        print(f"未提供{mode}封面，跳过")
        return
    if not cover_file.exists():
        raise FileNotFoundError(f"{mode}封面文件不存在: {cover_file}")

    entry_key = "vertical_cover_entry" if mode == "竖" else "horizontal_cover_entry"
    if mode == "横":
        dialog_open = first_visible(
            page,
            [
                "button:has-text('设置横封面')",
                "text=设置横封面",
                "button:has-text('完成')",
                "text=完成",
            ],
            timeout_ms=1500,
        )
        if dialog_open is None:
            dismiss_known_overlays(page)
            click_first(page, selectors[entry_key], f"{mode}封面入口", timeout_ms=10000)
        else:
            switch_to_horizontal_cover_tab(page)
    else:
        dismiss_known_overlays(page)
        click_first(page, selectors[entry_key], f"{mode}封面入口", timeout_ms=10000)

    wait_for_cover_dialog(page, mode, timeout_ms=8000)
    modal = find_visible_modal(page, timeout_ms=5000)
    if modal is None:
        raise RuntimeError(f"未找到{mode}封面弹窗容器")

    trigger = first_visible_in_scope(modal, selectors["cover_upload_button"], timeout_ms=4000)
    if trigger is not None:
        try:
            with page.expect_file_chooser(timeout=8000) as chooser_info:
                trigger.click(force=True)
            chooser_info.value.set_files(str(cover_file))
            print(f"已通过文件选择器设置 {mode}封面: {cover_file}")
        except Exception:
            set_file_on_visible_input_in_scope(modal, cover_file, f"{mode}封面")
    else:
        set_file_on_visible_input_in_scope(modal, cover_file, f"{mode}封面")

    print(f"已上传{mode}封面: {cover_file}")
    if mode == "竖":
        click_cover_thumbnail_candidate(page)
        next_button = require_visible(
            page,
            [
                "button:has-text('设置横封面')",
                "text=设置横封面",
            ],
            "设置横封面按钮",
            timeout_ms=10000,
        )
        if wait_until_enabled_with_cover_retry(page, next_button, timeout_ms=10000):
            next_button.click()
            print("已从竖封面切换到横封面")
        else:
            print("设置横封面按钮暂不可点，稍后通过顶部标签切换")
        return

    complete = require_visible(page, selectors["cover_complete_button"], "横封面完成按钮", timeout_ms=10000)
    if wait_until_enabled_with_cover_retry(page, complete, timeout_ms=45000):
        complete.click()
    else:
        complete.click(force=True)
    if not wait_until_hidden(modal, timeout_ms=45000):
        if find_visible_modal(page, timeout_ms=1000) is not None:
            raise RuntimeError(f"{mode}封面弹窗未正常关闭")
    dismiss_known_overlays(page)
    snapshot = take_snapshot(page, "cover_uploaded")
    print(f"封面步骤截图已保存: {snapshot}")


def fill_video_description(page: Page, selectors: Dict[str, List[str]], content: str) -> None:
    normalized = content if content.endswith(" ") else f"{content} "
    fill_first(page, selectors["video_description"], normalized, "作品简介", timeout_ms=10000)
    dismiss_known_overlays(page)
    print("已填写作品简介")


def select_shopping_cart(page: Page, selectors: Dict[str, List[str]]) -> None:
    current = first_visible(page, selectors["shopping_cart_current"], timeout_ms=1500)
    if current is not None:
        print("当前标签已是购物车")
        return

    click_first(page, selectors["product_label_dropdown"], "添加标签下拉框", timeout_ms=10000)
    click_first(page, selectors["shopping_cart_option"], "购物车选项", timeout_ms=10000)
    print("已切换到购物车")


def fill_product_info(
    page: Page,
    selectors: Dict[str, List[str]],
    product_link: str,
    product_short_title: str,
) -> None:
    dismiss_known_overlays(page)
    select_shopping_cart(page, selectors)
    fill_first(page, selectors["product_link_input"], product_link, "商品链接", timeout_ms=10000)
    click_first(page, selectors["product_add_link"], "添加链接", timeout_ms=10000)
    fill_first(page, selectors["product_short_title_input"], product_short_title, "商品短标题", timeout_ms=10000)
    click_first(page, selectors["product_edit_confirm"], "完成编辑", timeout_ms=10000)
    print("已填写商品链接和商品短标题")


def set_publish_time(page: Page, selectors: Dict[str, List[str]], publish_time_text: str) -> None:
    toggle = require_visible(page, selectors["schedule_toggle"], "定时发布开关", timeout_ms=10000)
    try:
        toggle.click(timeout=3000)
    except Exception:
        toggle.click(force=True)
    fill_first(page, selectors["schedule_input"], publish_time_text, "定时发布时间", timeout_ms=10000)
    page.keyboard.press("Enter")
    print(f"已填写定时发布时间: {publish_time_text}")


def submit(page: Page, selectors: Dict[str, List[str]], dry_run: bool) -> None:
    button = require_visible(page, selectors["publish_button"], "发布按钮", timeout_ms=10000)
    if dry_run:
        print("dry_run=true，未点击发布按钮")
        return
    button.click()
    print("已点击发布按钮")


def ensure_runtime_dirs() -> None:
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


def load_execution_task(task_path: Optional[Path], batch_dir: Optional[Path], slot: Optional[str]) -> Dict[str, Any]:
    if task_path is not None:
        return load_task(task_path)
    if batch_dir is not None and slot is not None:
        return load_slot_task(batch_dir, slot)
    raise ValueError("必须提供 --task，或者同时提供 --batch-dir 与 --slot")


def select_douyin_page(context: Any) -> Page:
    pages = list(context.pages)
    for marker in DOUYIN_PAGE_URL_MARKERS:
        for page in pages:
            if marker in page.url:
                print(f"已复用现有抖音标签页: {page.url}")
                page.bring_to_front()
                return page

    page = context.new_page()
    print("未找到现有抖音标签页，已在当前登录上下文中新建标签页")
    return page


def open_managed_page(
    playwright: Any,
    headless: bool,
    cdp_url: Optional[str],
    require_cdp: bool,
) -> tuple[Any, Page]:
    if require_cdp and not cdp_url:
        raise RuntimeError("已启用 --require-cdp，但未提供 --cdp-url。为避免丢失登录态，已停止执行。")

    if cdp_url:
        browser = playwright.chromium.connect_over_cdp(cdp_url)
        if not browser.contexts:
            raise RuntimeError(f"CDP 已连接，但没有可用浏览器上下文: {cdp_url}")
        context = browser.contexts[0]
        page = select_douyin_page(context)
        return browser, page

    print(f"未提供 --cdp-url，将使用隔离浏览器目录: {PROFILE_DIR}")
    context = playwright.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE_DIR),
        headless=headless,
        viewport={"width": 1440, "height": 960},
    )
    page = context.new_page()
    return context, page


def close_managed_browser(managed: Any, cdp_url: Optional[str]) -> None:
    if cdp_url:
        with suppress(Exception):
            managed.close()
        return
    with suppress(Exception):
        managed.close()


def run_task_on_page(page: Page, selectors: Dict[str, List[str]], task: Dict[str, Any], slot_label: str = "") -> None:
    video_file = Path(task["video_path"]).resolve()
    vertical_cover_file = Path(task["vertical_cover_path"]).resolve() if task.get("vertical_cover_path") else None
    horizontal_cover_file = Path(task["horizontal_cover_path"]).resolve() if task.get("horizontal_cover_path") else None

    ensure_runtime_dirs()
    vertical_cover_file = normalize_cover_image(vertical_cover_file, "竖")
    horizontal_cover_file = normalize_cover_image(horizontal_cover_file, "横")

    if slot_label:
        print(f"开始执行槽位 {slot_label}")
    page.goto(DEFAULT_UPLOAD_URL, wait_until="domcontentloaded")
    wait_for_login(page, selectors)
    upload_video(page, selectors, video_file)
    fill_video_description(page, selectors, task["video_description"])
    upload_cover(page, selectors, vertical_cover_file, "竖")
    upload_cover(page, selectors, horizontal_cover_file, "横")
    fill_product_info(page, selectors, task["product_link"], task["product_short_title"])
    set_publish_time(page, selectors, task["publish_time"])
    submit(page, selectors, bool(task.get("dry_run", True)))

    if bool(task.get("dry_run", True)):
        snapshot = take_snapshot(page, f"dry_run_{slot_label}" if slot_label else "dry_run")
        print(f"dry_run 截图已保存: {snapshot}")
    if slot_label:
        print(f"槽位 {slot_label} 已到发布前，当前页签保持打开")


def open_managed_context(
    playwright: Any,
    headless: bool,
    cdp_url: Optional[str],
    require_cdp: bool,
) -> tuple[Any, Any]:
    if require_cdp and not cdp_url:
        raise RuntimeError("已启用 --require-cdp，但未提供 --cdp-url。为避免丢失登录态，已停止执行。")

    if cdp_url:
        browser = playwright.chromium.connect_over_cdp(cdp_url)
        if not browser.contexts:
            raise RuntimeError(f"CDP 已连接，但没有可用浏览器上下文: {cdp_url}")
        return browser, browser.contexts[0]

    print(f"未提供 --cdp-url，将使用隔离浏览器目录: {PROFILE_DIR}")
    context = playwright.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE_DIR),
        headless=headless,
        viewport={"width": 1440, "height": 960},
    )
    return context, context


def run(
    task_path: Optional[Path],
    batch_dir: Optional[Path],
    slot: Optional[str],
    selectors_path: Path,
    headless: bool,
    cdp_url: Optional[str],
    require_cdp: bool,
    keep_open: bool,
) -> int:
    task = load_execution_task(task_path, batch_dir, slot)
    selectors = load_selectors(selectors_path)

    with sync_playwright() as playwright:
        managed, page = open_managed_page(
            playwright,
            headless=headless,
            cdp_url=cdp_url,
            require_cdp=require_cdp,
        )
        try:
            run_task_on_page(page, selectors, task, normalize_slot(slot) if slot else "")

            if bool(task.get("dry_run", True)):
                hold_seconds = int(task.get("hold_seconds", 30))
                if keep_open:
                    print("keep_open=true，浏览器将保持打开，便于人工验收；需要结束时请停止该进程")
                    while True:
                        time.sleep(3600)
                else:
                    print(f"保留浏览器 {hold_seconds} 秒，便于人工检查")
                    time.sleep(hold_seconds)
        except Exception:
            snapshot = take_snapshot(page, "failed")
            html_path = save_page_html(page, "failed")
            print(f"执行失败，已保存截图: {snapshot}", file=sys.stderr)
            print(f"执行失败，已保存页面源码: {html_path}", file=sys.stderr)
            raise
        finally:
            close_managed_browser(managed, cdp_url=cdp_url)
    return 0


def parse_slots(raw_slots: str) -> List[str]:
    if raw_slots.strip().lower() == "all":
        return DEFAULT_BATCH_SLOTS.copy()
    slots = [normalize_slot(item.strip()) for item in raw_slots.split(",") if item.strip()]
    if not slots:
        raise ValueError("--slots 至少需要一个槽位，例如 01,02,10")
    return slots


def slot_video_count(batch_dir: Path, slot: str) -> int:
    video_root = first_existing_path(batch_dir, VIDEO_DIR_CANDIDATES, "待发布视频目录")
    slot_dir = video_root / slot
    if not slot_dir.exists():
        return 0
    return len(
        [
            path for path in slot_dir.iterdir()
            if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS
        ]
    )


def resolve_runnable_slots(batch_dir: Path, requested_slots: List[str]) -> List[str]:
    runnable_slots: List[str] = []
    for slot in requested_slots:
        count = slot_video_count(batch_dir, slot)
        if count == 0:
            print(f"槽位 {slot} 为空，跳过")
            continue
        if count > 1:
            raise RuntimeError(f"槽位 {slot} 存在多个视频，停止执行")
        runnable_slots.append(slot)
    if not runnable_slots:
        raise RuntimeError("没有可执行槽位：所有目标槽位都为空")
    return runnable_slots


def run_slots(
    batch_dir: Path,
    slots: List[str],
    selectors_path: Path,
    headless: bool,
    cdp_url: Optional[str],
    require_cdp: bool,
    keep_open: bool,
) -> int:
    selectors = load_selectors(selectors_path)
    ensure_runtime_dirs()
    runnable_slots = resolve_runnable_slots(batch_dir, slots)

    with sync_playwright() as playwright:
        managed, context = open_managed_context(
            playwright,
            headless=headless,
            cdp_url=cdp_url,
            require_cdp=require_cdp,
        )
        try:
            for slot in runnable_slots:
                task = load_slot_task(batch_dir, slot)
                page = context.new_page()
                print(f"已为槽位 {slot} 打开新页签")
                try:
                    run_task_on_page(page, selectors, task, slot)
                except Exception:
                    snapshot = take_snapshot(page, f"failed_{slot}")
                    html_path = save_page_html(page, f"failed_{slot}")
                    print(f"槽位 {slot} 执行失败，已保存截图: {snapshot}", file=sys.stderr)
                    print(f"槽位 {slot} 执行失败，已保存页面源码: {html_path}", file=sys.stderr)
                    raise

            hold_seconds = max(int(load_slot_task(batch_dir, runnable_slots[-1]).get("hold_seconds", 30)), 30)
            if keep_open:
                print("所有目标槽位已到发布前，keep_open=true，浏览器和页签将保持打开，便于人工验收；需要结束时请停止该进程")
                while True:
                    time.sleep(3600)
            else:
                print(f"所有目标槽位已到发布前，页签保持打开 {hold_seconds} 秒，便于人工检查")
                time.sleep(hold_seconds)
        finally:
            close_managed_browser(managed, cdp_url=cdp_url)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="抖音挂车视频发布自动化工具")
    parser.add_argument("--task", help="任务 JSON 路径")
    parser.add_argument("--batch-dir", default=".", help="发布工作台目录路径，默认当前项目目录")
    parser.add_argument("--slot", help="槽位编号，如 01")
    parser.add_argument(
        "--slots",
        help="连续执行多个槽位，例如 01,02,10；使用 all 表示按 01..10 扫描，空槽位跳过",
    )
    parser.add_argument(
        "--selectors",
        default=str(DEFAULT_SELECTORS_PATH),
        help="选择器 JSON 路径",
    )
    parser.add_argument("--headless", action="store_true", help="使用无头浏览器")
    parser.add_argument(
        "--cdp-url",
        help="连接已开启远程调试的 Chromium/Chrome，例如 http://127.0.0.1:9222",
    )
    parser.add_argument(
        "--require-cdp",
        action="store_true",
        help="要求必须通过 --cdp-url 复用当前 Chrome；未提供 CDP 时直接停止，避免误用隔离浏览器登录态",
    )
    parser.add_argument(
        "--keep-open",
        action="store_true",
        help="执行到发布前后保持浏览器和页签打开，直到人工停止进程",
    )
    args = parser.parse_args()

    task_path = Path(args.task).resolve() if args.task else None
    batch_dir = Path(args.batch_dir).resolve() if args.batch_dir else None
    selectors_path = Path(args.selectors).resolve()

    if args.slots:
        if task_path is not None:
            raise ValueError("--slots 不能与 --task 同时使用")
        return run_slots(
            batch_dir,
            parse_slots(args.slots),
            selectors_path,
            args.headless,
            args.cdp_url,
            args.require_cdp,
            args.keep_open,
        )

    return run(
        task_path,
        batch_dir,
        args.slot,
        selectors_path,
        args.headless,
        args.cdp_url,
        args.require_cdp,
        args.keep_open,
    )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"执行失败: {exc}", file=sys.stderr)
        raise SystemExit(1)
