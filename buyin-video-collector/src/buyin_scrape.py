import argparse
import json
import logging
import random
import re
import sys
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from playwright.sync_api import Browser, BrowserContext, Error, Page, TimeoutError, sync_playwright


LOG_DIR = Path("output") / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


def setup_logging(verbose: bool = False) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(LOG_DIR / "run.log", encoding="utf-8"),
        ],
    )


@dataclass
class RunConfig:
    start_url: str
    pages: int = 2
    output: Path = Path("data") / "buyin_videos.jsonl"
    cdp_host: str = "127.0.0.1"
    cdp_port: int = 9222
    slow_min: float = 0.8
    slow_max: float = 2.2


@dataclass
class Record:
    creator_name: str = ""
    publish_date: str = ""
    product_sales_volume: str = ""
    product_sales_amount: str = ""
    order_conversion_rate: str = ""
    script_title: str = ""
    asr_text: str = ""
    douyin_video_url: str = ""
    commodity_id: str = ""
    product_id: str = ""
    shop_id: str = ""
    filter_window: str = "近30天"
    page_no: int = 1
    card_index: int = 1
    collected_at: str = ""


def parse_args() -> RunConfig:
    parser = argparse.ArgumentParser(description="Buyin selection page scraper (Playwright + CDP).")
    parser.add_argument("--start-url", required=True, help="Full starting URL of the merch picking page.")
    parser.add_argument("--pages", type=int, default=2, help="Number of pages to collect (default 2).")
    parser.add_argument("--output", type=Path, default=Path("data") / "buyin_videos.jsonl", help="Output JSONL path.")
    parser.add_argument("--cdp-host", default="127.0.0.1", help="CDP host (default 127.0.0.1).")
    parser.add_argument("--cdp-port", type=int, default=9222, help="CDP port (default 9222).")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    args = parser.parse_args()
    setup_logging(args.verbose)
    return RunConfig(
        start_url=args.start_url,
        pages=args.pages,
        output=args.output,
        cdp_host=args.cdp_host,
        cdp_port=args.cdp_port,
        slow_min=0.8,
        slow_max=2.2,
    )


def random_wait(a: float, b: float) -> None:
    delay = random.uniform(a, b)
    logging.debug("Sleeping for %.2f seconds", delay)
    time.sleep(delay)


def load_seen_keys(path: Path) -> Set[str]:
    seen: Set[str] = set()
    if not path.exists():
        return seen
    try:
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue
                key = dedup_key(data)
                if key:
                    seen.add(key)
    except Exception as exc:  # noqa: BLE001
        logging.warning("Failed to read existing output for dedup: %s", exc)
    return seen


def append_record(path: Path, record: Record) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(asdict(record), ensure_ascii=False) + "\n")


def dedup_key(data: Dict) -> str:
    if data.get("douyin_video_url"):
        return data["douyin_video_url"]
    if data.get("creator_name") and data.get("publish_date"):
        return f"{data['creator_name']}|{data['publish_date']}"
    return ""


def make_slim_url(full_url: str) -> str:
    try:
        from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
    except ImportError:  # pragma: no cover
        return full_url
    parsed = urlparse(full_url)
    qs = parse_qs(parsed.query)
    keep_keys = ["commodity_id", "product_id", "shop_id", "commodity_location", "id"]
    slim_qs = {k: qs[k] for k in keep_keys if k in qs}
    query = urlencode(slim_qs, doseq=True)
    slim = urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", query, ""))
    logging.info("Slim URL built: %s", slim)
    return slim


def connect_browser(host: str, port: int) -> Browser:
    endpoint = f"http://{host}:{port}"
    logging.info("Connecting to Chrome over CDP at %s", endpoint)
    try:
        p = sync_playwright().start()
        browser = p.chromium.connect_over_cdp(endpoint)
    except Exception as exc:  # noqa: BLE001
        logging.error("Failed to connect to Chrome at %s: %s", endpoint, exc)
        raise
    return browser


def active_context(browser: Browser) -> BrowserContext:
    if browser.contexts:
        return browser.contexts[0]
    raise RuntimeError("No browser context found; ensure Chrome is started with --remote-debugging-port.")


def scroll_list_area(page: Page) -> None:
    try:
        page.mouse.wheel(0, random.randint(500, 900))
        page.wait_for_timeout(random.randint(400, 800))
        page.mouse.wheel(0, random.randint(400, 800))
        page.wait_for_timeout(random.randint(300, 600))
    except Exception:
        page.wait_for_timeout(500)


def ensure_content_tab(page: Page) -> None:
    try:
        candidates = ["带货内容", "常用内容", "视频", "常用"]
        for text in candidates:
            tab = page.get_by_role("tab", name=text, exact=False)
            if tab.count() > 0:
                tab.nth(0).scroll_into_view_if_needed()
                tab.nth(0).click(timeout=4000)
                page.wait_for_timeout(500)
                return
        for text in candidates:
            tab = page.get_by_text(text, exact=False)
            if tab.count() > 0:
                tab.nth(0).scroll_into_view_if_needed()
                tab.nth(0).click(timeout=4000)
                page.wait_for_timeout(500)
                return
    except Exception as exc:  # noqa: BLE001
        logging.debug("Tab click skipped: %s", exc)


def ensure_video_tab(page: Page) -> None:
    try:
        tab = page.get_by_role("tab", name="视频", exact=False)
        if tab.count() == 0:
            tab = page.get_by_text("视频", exact=False)
        if tab.count() > 0:
            tab.nth(0).scroll_into_view_if_needed()
            tab.nth(0).click(timeout=4000)
            page.wait_for_timeout(500)
    except Exception as exc:  # noqa: BLE001
        logging.debug("Video tab click skipped: %s", exc)


def find_listing_frame(page: Page) -> Optional[Page]:
    frames = [page] + list(page.frames)
    selectors = ["text=提取文案", "text=提取口播文案", "text=视频详情"]
    for frame in frames:
        try:
            for sel in selectors:
                if frame.locator(sel).count() > 0:
                    return frame
        except Exception:
            continue
    return None


def wait_for_cards(page: Page, timeout: int = 30000) -> Page:
    start = time.time()
    while time.time() - start < timeout / 1000:
        ensure_content_tab(page)
        ensure_video_tab(page)
        ensure_filter_30d(page)
        scroll_list_area(page)
        try:
            search_box = page.get_by_placeholder("请输入达人昵称或视频标题")
            if search_box.count() > 0:
                search_box.nth(0).scroll_into_view_if_needed()
        except Exception:
            pass
        frame = find_listing_frame(page)
        if frame:
            btns = frame.locator("text=提取文案").or_(frame.locator("text=提取口播文案"))
            details = frame.locator("text=视频详情")
            if btns.count() > 0 or details.count() > 0:
                return frame
        page.wait_for_timeout(800)
    take_screenshot(page, "ready_state_failed")
    logging.error("Ready state not reached within timeout; please prepare page manually then press Enter.")
    input("Manually点击 带货内容 -> 视频 -> 近30天，并滚动列表至少1屏后按 Enter 继续...")
    frame = find_listing_frame(page)
    if frame:
        return frame
    raise TimeoutError("Ready state not reached and no frame with cards found.")


def ensure_filter_30d(page: Page) -> None:
    logging.info("Ensuring filter set to 近30天")
    try:
        filter_btn = page.get_by_text("近30天", exact=False)
        if filter_btn.count() > 0:
            btn = filter_btn.nth(0)
            btn.scroll_into_view_if_needed()
            btn.click(timeout=5000)
            page.wait_for_timeout(500)
    except Exception as exc:  # noqa: BLE001
        logging.warning("Failed to ensure 近30天 filter: %s", exc)


def ensure_content_tab(page: Page) -> None:
    try:
        candidates = ["带货内容", "常用内容", "视频", "常用"]
        for text in candidates:
            tab = page.get_by_role("tab", name=text, exact=False)
            if tab.count() > 0:
                tab.nth(0).scroll_into_view_if_needed()
                tab.nth(0).click(timeout=4000)
                page.wait_for_timeout(500)
                return
        for text in candidates:
            tab = page.get_by_text(text, exact=False)
            if tab.count() > 0:
                tab.nth(0).scroll_into_view_if_needed()
                tab.nth(0).click(timeout=4000)
                page.wait_for_timeout(500)
                return
    except Exception as exc:  # noqa: BLE001
        logging.debug("Tab click skipped: %s", exc)


def detect_verification(page: Page) -> bool:
    keywords = ["验证", "滑块", "扫码", "人机", "请完成验证", "安全验证"]
    body_text = ""
    try:
        body_text = page.inner_text("body")
    except Exception:  # noqa: BLE001
        return False
    for word in keywords:
        if word in body_text:
            logging.warning("Verification detected: %s", word)
            return True
    return False


def prompt_for_manual_resume(page: Page) -> None:
    logging.warning("Manual verification needed. Please handle in the attached Chrome window.")
    take_screenshot(page, "needs_verification")
    input("Handle verification in Chrome, then press Enter to continue...")


def take_screenshot(page: Page, name: str) -> None:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = LOG_DIR / f"{name}_{ts}.png"
    try:
        page.screenshot(path=str(path), full_page=True)
        logging.info("Saved screenshot: %s", path)
    except Exception as exc:  # noqa: BLE001
        logging.warning("Failed to save screenshot: %s", exc)


def navigate_with_fallback(context: BrowserContext, full_url: str, slim_url: str) -> Page:
    page = context.new_page()
    for idx, url in enumerate([full_url, slim_url]):
        try:
            logging.info("Navigating with url[%d]: %s", idx + 1, url)
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            wait_for_cards(page, timeout=45000)
            return page
        except Exception as exc:  # noqa: BLE001
            logging.warning("Navigation attempt %d failed: %s", idx + 1, exc)
            take_screenshot(page, f"nav_fail_{idx+1}")
    logging.error("Both URL attempts failed. Please open the target page manually in the controlled Chrome.")
    input("Open the target product page in Chrome, focus it, then press Enter to continue...")
    try:
        page = context.pages[-1]
    except IndexError:
        page = context.new_page()
    return page


def get_card_containers(frame: Page) -> List:
    btns = frame.locator("text=提取文案").or_(frame.locator("text=提取口播文案"))
    containers = []
    count = btns.count()
    for i in range(count):
        btn = btns.nth(i)
        try:
            container = btn.evaluate_handle(
                """
                (btn) => {
                  const candidates = ['[data-log-node]', '[data-collectlog]', '.card', '.selection-card', '.semi-card', 'li', 'tr', '.video-card'];
                  for (const sel of candidates) {
                    const found = btn.closest(sel);
                    if (found) return found;
                  }
                  return btn.parentElement;
                }
                """
            )
            containers.append((btn, container))
        except Exception as exc:  # noqa: BLE001
            logging.debug("Failed to resolve container for card %d: %s", i + 1, exc)
    return containers


def parse_card_text(raw: str, field: str) -> str:
    patterns: Dict[str, List[str]] = {
        "creator_name": [r"(?:达人|作者)[:：]\s*([^\n]+)"],
        "publish_date": [r"(?:发布时间|发布于)[:：]?\s*([0-9]{4}[-/年][0-9]{1,2}[-/月][0-9]{1,2}[^\\n]*)"],
        "product_sales_volume": [r"(?:本品?销量|销量)[:：]?\s*([0-9\\.万wW]+)"],
        "product_sales_amount": [r"(?:销售额|本品销售额)[:：]?\s*([0-9\\.,万wW¥￥]+)"],
        "order_conversion_rate": [r"(?:下单转化率|转化率)[:：]?\s*([0-9\\.]+%)"],
    }
    for pattern in patterns.get(field, []):
        match = re.search(pattern, raw)
        if match:
            return match.group(1).strip()
    return ""


def extract_card_fields(page: Page, container_handle) -> Tuple[str, str, str, str, str]:
    raw_text = ""
    try:
        raw_text = page.evaluate("(node) => node.innerText", container_handle)
    except Exception as exc:  # noqa: BLE001
        logging.debug("Failed to read card text: %s", exc)
    creator_name = parse_card_text(raw_text, "creator_name")
    publish_date = parse_card_text(raw_text, "publish_date")
    volume = parse_card_text(raw_text, "product_sales_volume")
    amount = parse_card_text(raw_text, "product_sales_amount")
    conversion = parse_card_text(raw_text, "order_conversion_rate")
    return creator_name, publish_date, volume, amount, conversion


def scroll_modal_to_bottom(modal: Page, container_selector: str) -> None:
    modal.wait_for_timeout(300)
    try:
        modal.evaluate(
            """(sel) => {
              const el = typeof sel === 'string' ? document.querySelector(sel) : sel;
              if (!el) return;
              const step = Math.max(80, Math.floor(el.clientHeight * 0.3));
              let pos = 0;
              const total = el.scrollHeight - el.clientHeight;
              while (pos < total) {
                pos = Math.min(total, pos + step);
                el.scrollTo({ top: pos, behavior: 'smooth' });
              }
            }""",
            container_selector,
        )
    except Exception as exc:  # noqa: BLE001
        logging.debug("Scroll modal failed: %s", exc)
    modal.wait_for_timeout(700)


def read_modal_fields(page: Page) -> Tuple[str, str]:
    dialogs = page.locator('div[role="dialog"], div[aria-modal="true"]')
    if dialogs.count() == 0:
        return "", ""
    modal = dialogs.nth(dialogs.count() - 1)
    modal.wait_for_timeout(500)
    script_title = ""
    asr_text = ""
    try:
        # title input/textarea heuristics
        title_field = modal.locator("input, textarea").first
        if title_field.count() > 0:
            script_title = title_field.input_value(timeout=2000)
    except Exception:
        script_title = ""
    try:
        scrollable = modal.locator('div[aria-label*="语音"], div[role="textbox"], textarea, [contenteditable="true"]').first
        if scrollable.count() > 0:
            element = scrollable.nth(0)
            element.scroll_into_view_if_needed()
            try:
                element.evaluate("el => { el.scrollTop = 0; }")
            except Exception:
                pass
            try:
                scroll_modal_to_bottom(page, element)
            except Exception:
                pass
            try:
                asr_text = element.inner_text(timeout=2000)
            except Exception:
                asr_text = ""
    except Exception:
        asr_text = ""
    if not asr_text:
        try:
            asr_text = modal.inner_text(timeout=2000)
        except Exception:
            asr_text = ""
    return script_title.strip(), asr_text.strip()


def close_modal(page: Page) -> None:
    candidates = [
        'button:has-text("关闭")',
        'button:has-text("取消")',
        '[aria-label="Close"]',
        'button[aria-label="close"]',
    ]
    for sel in candidates:
        btn = page.locator(sel)
        if btn.count() > 0:
            try:
                btn.nth(0).click(timeout=3000)
                page.wait_for_timeout(300)
                return
            except Exception:
                continue
    page.keyboard.press("Escape")


def fetch_video_detail_url(context: BrowserContext, frame: Page, container_handle) -> str:
    video_url = ""
    try:
        link = frame.evaluate_handle(
            """
            (node) => {
              const candidates = node.querySelectorAll('a, button, [role="button"]');
              for (const el of candidates) {
                if ((el.textContent || '').includes('视频详情')) return el;
              }
              const dataBtn = node.querySelector('[data-log_node*="video_detail"]');
              return dataBtn || null;
            }
            """,
            container_handle,
        )
    except Exception:
        link = None
    if not link:
        return ""
    try:
        with context.expect_page(timeout=15000) as new_page_info:
            frame.evaluate("(btn) => btn.click()", link)
        new_page = new_page_info.value
        new_page.wait_for_load_state("domcontentloaded", timeout=10000)
        video_url = new_page.url
    except Exception as exc:  # noqa: BLE001
        logging.debug("Failed to open detail page: %s", exc)
    finally:
        try:
            if "new_page" in locals():
                new_page.close()
        except Exception:
            pass
    return video_url


def apply_humanized_breaks(page: Page, idx: int, slow_min: float, slow_max: float) -> None:
    random_wait(slow_min, slow_max)
    if idx > 0 and (idx + 1) % 3 == 0:
        delta = random.randint(200, 600)
        direction = 1 if random.random() > 0.5 else -1
        try:
            page.mouse.wheel(0, direction * delta)
        except Exception:
            pass
        try:
            w = page.viewport_size["width"] if page.viewport_size else 1200
            h = page.viewport_size["height"] if page.viewport_size else 800
            page.mouse.click(int(w * 0.1), int(h * 0.95))
        except Exception:
            pass
        random_wait(2, 5)


def parse_ids_from_url(url: str) -> Dict[str, str]:
    try:
        from urllib.parse import urlparse, parse_qs
    except ImportError:  # pragma: no cover
        return {}
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    return {k: (qs.get(k, [""])[0]) for k in ["commodity_id", "product_id", "shop_id"]}


def go_next_page(page: Page, current_page_no: int) -> bool:
    try:
        next_btn = page.get_by_text("下一页", exact=False)
        if next_btn.count() == 0:
            next_btn = page.locator('button[aria-label="Next"], button[title="Next"]')
        if next_btn.count() == 0:
            logging.warning("Next page button not found.")
            return False
        first_text = page.inner_text("body")
        next_btn.nth(0).click(timeout=5000)
        page.wait_for_timeout(500)
        page.wait_for_function(
            """(prev) => document.body && document.body.innerText !== prev""",
            arg=first_text,
            timeout=15000,
        )
        logging.info("Turned to page %d", current_page_no + 1)
        return True
    except TimeoutError:
        logging.warning("Page did not change after clicking next.")
    except Exception as exc:  # noqa: BLE001
        logging.warning("Failed to go next page: %s", exc)
    return False


def handle_card(
    context: BrowserContext,
    page: Page,
    frame: Page,
    btn,
    container_handle,
    ids: Dict[str, str],
    page_no: int,
    idx: int,
    seen: Set[str],
    cfg: RunConfig,
) -> Optional[Record]:
    logging.info("Processing card %d on page %d", idx + 1, page_no)
    if detect_verification(page):
        prompt_for_manual_resume(page)
    creator_name, publish_date, volume, amount, conversion = extract_card_fields(page, container_handle)
    try:
        btn.click(timeout=5000)
    except Exception as exc:  # noqa: BLE001
        logging.warning("Failed to open copy modal: %s", exc)
        return None
    if detect_verification(page):
        prompt_for_manual_resume(page)
    script_title, asr_text = read_modal_fields(page)
    close_modal(page)
    video_url = fetch_video_detail_url(context, frame, container_handle)
    record = Record(
        creator_name=creator_name,
        publish_date=publish_date,
        product_sales_volume=volume,
        product_sales_amount=amount,
        order_conversion_rate=conversion,
        script_title=script_title,
        asr_text=asr_text,
        douyin_video_url=video_url,
        commodity_id=ids.get("commodity_id", ""),
        product_id=ids.get("product_id", ""),
        shop_id=ids.get("shop_id", ""),
        filter_window="近30天",
        page_no=page_no,
        card_index=idx + 1,
        collected_at=datetime.utcnow().isoformat() + "Z",
    )
    key = dedup_key(asdict(record))
    if key and key in seen:
        logging.info("Skip duplicate card %s", key)
        return None
    append_record(cfg.output, record)
    if key:
        seen.add(key)
    logging.info("Recorded card %d on page %d", idx + 1, page_no)
    return record


def run() -> None:
    cfg = parse_args()
    full_url = cfg.start_url
    slim_url = make_slim_url(full_url)
    seen = load_seen_keys(cfg.output)
    browser = None
    playwright_instance = None
    try:
        playwright_instance = sync_playwright().start()
        browser = playwright_instance.chromium.connect_over_cdp(f"http://{cfg.cdp_host}:{cfg.cdp_port}")
        context = active_context(browser)
        page = navigate_with_fallback(context, full_url, slim_url)
        ids = parse_ids_from_url(page.url)
        for page_no in range(1, cfg.pages + 1):
            logging.info("Starting page %d", page_no)
            frame = wait_for_cards(page, timeout=45000)
            cards = get_card_containers(frame)
            if not cards:
                logging.warning("No cards found on page %d", page_no)
            for idx, (btn, container) in enumerate(cards):
                try:
                    record = handle_card(context, page, frame, btn, container, ids, page_no, idx, seen, cfg)
                except Exception as exc:  # noqa: BLE001
                    logging.exception("Error processing card %d on page %d: %s", idx + 1, page_no, exc)
                    take_screenshot(page, f"error_page{page_no}_card{idx+1}")
                apply_humanized_breaks(page, idx, cfg.slow_min, cfg.slow_max)
            if page_no >= cfg.pages:
                logging.info("Reached configured page limit.")
                break
            random_wait(10, 20)
            if not go_next_page(page, page_no):
                logging.warning("Pagination failed, stopping.")
                break
    finally:
        try:
            if browser:
                browser.close()
        except Error:
            pass
        try:
            if playwright_instance:
                playwright_instance.stop()
        except Exception:
            pass


if __name__ == "__main__":
    run()
