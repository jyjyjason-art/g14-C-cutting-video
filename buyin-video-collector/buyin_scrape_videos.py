import argparse
import json
import re
import time
import os
import math
import random
from typing import Dict, Optional, List

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeoutError

BANNED_CLICK_TEXTS = ["短视频带货享曝光"]
last_tag = "init"


def set_tag(tag: str):
    global last_tag
    last_tag = tag


def now_tag() -> str:
    return last_tag


def now_ts() -> str:
    return time.strftime("%Y%m%d_%H%M%S")


def clean_text(s: str) -> str:
    return re.sub(r"[ \t\r\n]+", " ", (s or "").strip())


def pick_by_label(block_text: str, label: str) -> Optional[str]:
    pattern = rf"([^\s]+)\s*{re.escape(label)}"
    m = re.search(pattern, block_text)
    if m:
        return clean_text(m.group(1))
    return None


def extract_card_fields(row) -> Dict[str, Optional[str]]:
    """
    列表模式列序：
    0: 视频信息, 1: 达人, 2: 销量, 3: 销售额, 4: 播放, 5: 点赞,
    6: 评论, 7: 转发, 8: 点击率, 9: 下单转化率
    """
    try:
        cells = row.locator("xpath=./div | ./td")
        if cells.count() > 0:
            cells.first.wait_for(timeout=1000)
        texts = [clean_text(t) for t in cells.all_inner_texts()]
    except Exception as e:
        print(f"Error extracting row: {e}")
        texts = []

    def get(i):
        return texts[i] if i < len(texts) else ""

    video_info = get(0)
    account_raw = get(1)
    item_sales = get(2)
    item_gmv = get(3)
    play_count = get(4)
    like_count = get(5)
    comment_count = get(6)
    share_count = get(7)
    click_rate = get(8)
    order_cvr = get(9)

    lines_video = [x for x in video_info.split("\n") if x.strip()]
    video_title = lines_video[0] if lines_video else None
    publish_date = None
    m_date = re.search(r"\b(\d{4}/\d{2}/\d{2}|\d{1,2}/\d{1,2})\b", video_info)
    if m_date:
        publish_date = m_date.group(1)

    lines_acc = [x for x in account_raw.split("\n") if x.strip()]
    account_name = lines_acc[0] if lines_acc else None
    follower_count = None
    m_follow = re.search(r"粉丝数\s*([\d\.,wW万]+)", account_raw)
    if m_follow:
        follower_count = m_follow.group(1)
    location = None
    if lines_acc:
        last_line = lines_acc[-1]
        if "|" in last_line:
            location = last_line.split("|")[-1].strip()
        else:
            parts = last_line.split()
            if len(parts) > 1:
                location = parts[-1]

    return {
        "account_name": account_name or None,
        "follower_count": follower_count or None,
        "location": location or None,
        "video_title": video_title or None,
        "publish_date": publish_date,
        "item_sales": item_sales or None,
        "item_gmv": item_gmv or None,
        "order_cvr": order_cvr or None,
        "play_count": play_count or None,
        "like_count": like_count or None,
        "comment_count": comment_count or None,
        "share_count": share_count or None,
        "click_rate": click_rate or None,
    }


def log_url(page, tag: str):
    set_tag(tag)
    print(f"[URL][{tag}] {page.url}")


def log_step(msg: str):
    print(f"[STEP] {msg}")


def save_debug(page, label: str):
    ts = now_ts()
    safe_label = re.sub(r"[^\w\-]+", "_", label)
    shot = f"debug_{safe_label}_{ts}.png"
    html = f"debug_{safe_label}_{ts}.html"
    try:
        page.screenshot(path=shot, full_page=True)
        log_step(f"saved screenshot: {shot}")
    except Exception:
        pass
    try:
        with open(html, "w", encoding="utf-8") as f:
            f.write(page.content())
        log_step(f"saved html: {html}")
    except Exception:
        pass


def assert_not_waiter(page):
    if "waiter-selection" in page.url:
        raise RuntimeError(f"Hit waiter-selection redirect: {page.url}")


def disable_banned_clickables(page):
    try:
        page.evaluate(
            """
            (texts) => {
                texts.forEach(text => {
                    let xpath = "//*[contains(text(), '" + text + "')]";
                    let result = document.evaluate(xpath, document, null, XPathResult.ORDERED_NODE_SNAPSHOT_TYPE, null);
                    for (let i = 0; i < result.snapshotLength; i++) {
                        let el = result.snapshotItem(i);
                        let target = el;
                        for(let k=0; k<6; k++) {
                            if (!target || target.tagName === 'BODY' || target.tagName === 'HTML') break;
                            target.style.display = 'none';
                            target.style.visibility = 'hidden';
                            target = target.parentElement;
                        }
                    }
                });
            }
            """,
            BANNED_CLICK_TEXTS,
        )
    except Exception:
        pass


def wait_page_interactable(page, tag: str, timeout=15000):
    log_step(f"wait interactable: {tag}")
    try:
        page.wait_for_load_state("domcontentloaded", timeout=timeout)
        page.wait_for_load_state("networkidle", timeout=timeout)
    except Exception:
        pass
    end = time.time() + timeout / 1000
    while time.time() < end:
        try:
            has_mask = page.evaluate(
                """
                () => {
                  const masks = Array.from(document.querySelectorAll('*')).filter(el => {
                    const cls = (el.className || '').toString().toLowerCase();
                    const role = el.getAttribute && el.getAttribute('role');
                    const busy = el.getAttribute && el.getAttribute('aria-busy');
                    const styles = window.getComputedStyle(el);
                    const full = el === document.body || el === document.documentElement;
                    const big = el.clientWidth >= window.innerWidth * 0.8 && el.clientHeight >= window.innerHeight * 0.5;
                    const maskLike = cls.includes('mask') || cls.includes('loading') || cls.includes('spin');
                    const dialogLike = role === 'dialog' || busy === 'true';
                    const visible = styles && styles.visibility != 'hidden' && styles.display != 'none' && parseFloat(styles.opacity || '1') > 0.01;
                    return !full && big && visible && (maskLike || dialogLike);
                  });
                  return {hasMask: masks.length > 0};
                }
                """
            )
            if not has_mask.get("hasMask"):
                return
        except Exception:
            pass
        page.wait_for_timeout(300)
    log_step(f"wait interactable timeout: {tag}")


def safe_click(locator, page, desc: str, timeout=15000):
    wait_page_interactable(page, desc)
    try:
        locator.scroll_into_view_if_needed(timeout=timeout)
    except Exception:
        pass
    try:
        box = locator.bounding_box()
        if box:
            jitter_x = random.randint(-10, 10)
            jitter_y = random.randint(-10, 10)
            page.mouse.move(box["x"] + box["width"] / 2 + jitter_x, box["y"] + box["height"] / 2 + jitter_y, steps=5)
            page.wait_for_timeout(500)
    except Exception:
        pass

    log_url(page, f"before {desc}")
    clicked = False
    err = None
    for step in ("normal", "force", "js"):
        try:
            if step == "normal":
                locator.click(timeout=timeout)
            elif step == "force":
                locator.click(timeout=timeout, force=True)
            else:
                handle = locator.element_handle(timeout=2000)
                if handle:
                    page.evaluate("(el)=>{el.click();}", handle)
                else:
                    locator.dispatch_event("click", timeout=timeout)
            clicked = True
            break
        except Exception as e:
            err = e
            continue
    if not clicked:
        save_debug(page, desc)
        raise err or RuntimeError(f"click failed: {desc}")
    page.wait_for_timeout(random.uniform(0.5, 1.5) * 1000)
    log_url(page, f"after {desc}")
    assert_not_waiter(page)


def click_filter(page, filter_text: str, timeout=15000):
    btn = page.get_by_text(filter_text, exact=True)
    if btn.count() == 0:
        btn = page.locator(f"text={filter_text}").first
    try:
        cls = btn.get_attribute("class") or ""
        if "active" in cls or "activeItem" in cls:
            log_step(f"click {filter_text} -> already active, skip")
            return
    except Exception:
        pass
    try:
        safe_click(btn, page, f"click filter {filter_text}", timeout=timeout)
    except Exception:
        try:
            handle = btn.element_handle(timeout=2000)
            if handle:
                log_url(page, f"before js click filter {filter_text}")
                page.evaluate("(el)=>{el.click();}", handle)
                page.wait_for_timeout(300)
                log_url(page, f"after js click filter {filter_text}")
        except Exception:
            raise
    page.wait_for_timeout(800)


def ensure_active(locator, page, name: str):
    try:
        active = locator.get_attribute("class") or locator.get_attribute("aria-selected") or ""
        if "active" in active or "true" in active:
            return True
    except Exception:
        pass
    log_step(f"{name} not active after click, url={page.url}")
    save_debug(page, f"not_active_{name}")
    return False


def goto_and_prepare(page, url: str):
    set_tag("before goto")
    try:
        page.goto(url, wait_until="domcontentloaded")
    except Exception:
        pass
    
    # 等待页面基础元素加载
    try:
        page.wait_for_selector("text=推广数据", timeout=15000)
    except:
        pass
    page.wait_for_timeout(1000)

    # 滚轮激活
    try:
        page.mouse.wheel(0, -2000)
    except Exception:
        pass

    disable_banned_clickables(page)

    # ==================================================
    # 核心修改：死磕“带货内容” Tab
    # ==================================================
    print("[STEP] 正在暴力定位 '带货内容' Tab...")
    
    # 这是一个循环，最多尝试 5 次
    for attempt in range(5):
        # 1. 检查是否已经切换成功
        # 逻辑：检查第一个 Tab "推广数据" 的 class 是否包含 active，
        # 或者直接检查 "带货内容" 下面是否出现了特有的筛选器
        try:
            # 获取“推广数据”Tab
            tab1 = page.get_by_text("推广数据", exact=True).locator("xpath=..")
            cls1 = tab1.get_attribute("class") or ""
            
            # 获取“带货内容”Tab
            target_tab_text = page.get_by_text("带货内容", exact=True)
            
            # 如果能找到“近30天”这个按钮，说明肯定切过来了，直接跳出
            if page.locator("text=近30天").is_visible():
                print(f"✅ (第{attempt+1}次检测) 页面已在带货内容，无需点击。")
                break
                
        except:
            pass

        # 2. 执行点击
        print(f"[DEBUG] 点击尝试 {attempt+1}/5 ...")
        try:
            # 方法A: 精确文本点击
            page.get_by_text("带货内容", exact=True).click(force=True)
        except Exception as e:
            print(f"[DEBUG] 文本点击失败，尝试坐标点击: {e}")
            # 方法B: 假如文本点不到，尝试查找父级元素点击
            try:
                page.locator("xpath=//*[text()='带货内容']/..").click(force=True)
            except:
                pass
        
        # 3. 点击后等待反应
        page.wait_for_timeout(1500)
        
        # 4. 再次验证：如果出现了“近30天”或者“视频”字样，说明成功
        if page.locator("text=近30天").is_visible() or page.locator("text=视频详情").is_visible():
             print("✅ Tab 切换成功！")
             break
    else:
        print("❌ 警告：尝试 5 次仍未检测到 Tab 切换成功，后续可能失败。")

    disable_banned_clickables(page)

    # ==================================================
    # 确保切到“视频”子 Tab
    # ==================================================
    try:
        # 查找“视频”按钮，排除“视频详情”
        subtab = page.locator("xpath=//div[contains(text(), '视频') and not(contains(text(), '详情'))]").first
        if subtab.is_visible():
            subtab.click(force=True)
            page.wait_for_timeout(800)
    except:
        pass

    # ==================================================
    # 列表模式切换
    # ==================================================
    print("[STEP] 正在检测列表模式...")
    
    # 只有当 Tab 切过来后，这里才有意义
    if page.locator("tr").count() > 2:
        print("✅ 检测到已经是列表模式。")
    else:
        print("[STEP] 尝试切换列表模式...")
        list_view_selectors = [
            "xpath=//*[@data-popup='列表模式']",
            "xpath=//*[@aria-label='列表模式']",
            ".semi-icon-list",
            "xpath=//*[name()='svg' and contains(@class,'icon-list')]",
            "xpath=//div[contains(@class,'switch-view')]//*[contains(@class,'list')]"
        ]
        
        switched = False
        for _ in range(3):
            for sel in list_view_selectors:
                try:
                    btn = page.locator(sel).first
                    if btn.is_visible(timeout=500):
                        btn.click(force=True)
                        page.wait_for_timeout(1000)
                        if page.locator("tr").count() > 0:
                            switched = True
                            break
                except:
                    pass
            if switched: break
            page.wait_for_timeout(1000)

    # ==================================================
    # 等待数据行加载
    # ==================================================
    print("[STEP] 等待数据加载...")
    for i in range(15):
        if page.locator("tr").count() > 0:
            break
        page.wait_for_timeout(1000)
    
    assert_not_waiter(page)


def get_cards_locator(page):
    return page.locator("text=视频详情")


def detect_captcha(page):
    try:
        if page.locator("text=验证码").first.count() > 0:
            return True
        if page.locator("text=拖动滑块").first.count() > 0:
            return True
        if page.locator("iframe[title*='验证']").first.count() > 0:
            return True
    except Exception:
        pass
    return False


def wait_captcha_clear(page):
    if not detect_captcha(page):
        return
    while True:
        print("[ALERT] 检测到风控验证码！脚本暂停，请人工处理！")
        try:
            page.wait_for_timeout(5000)
        except Exception:
            pass
        if not detect_captcha(page):
            print("[INFO] 验证码已消失，继续采集")
            break


def get_page_meta(page):
    """
    精准采集商品标题和店铺名称，避开导航栏误判。
    """
    product_title = ""
    shop_name = ""
    try:
        page.wait_for_timeout(1000)

        # 商品标题：尽量锁定右侧详情区的标题，剔除“首页”等
        candidates_title = [
            "xpath=//div[contains(@class,'product-card')]//div[contains(@class,'title')][1]",
            "xpath=//div[contains(@class,'title') and string-length(normalize-space())>5][1]",
            "h3",
            "h2",
            "h1",
        ]
        for sel in candidates_title:
            try:
                elements = page.locator(sel).all()
                for el in elements[:3]:
                    txt = clean_text(el.inner_text())
                    if len(txt) > 4 and "首页" not in txt and "巨量" not in txt:
                        product_title = txt
                        break
                if product_title:
                    break
            except Exception:
                pass

        # 店铺名称：更精准锚定“进店”区域和左侧店铺卡片，避免抓到达人
        shop_candidates = [
            # 1. 锚定“进店”按钮附近的店铺名
            "xpath=//button[contains(text(), '进店')]/preceding-sibling::div[contains(@class, 'name')]",
            "xpath=//a[contains(text(), '进店')]/../preceding-sibling::div[contains(@class, 'name')]",
            # 2. 左侧店铺卡片/信息块
            "xpath=//div[contains(@class, 'shop-card')]//div[contains(@class, 'name')]",
            "xpath=//div[contains(@class, 'shop-info')]//div[contains(@class, 'title')]",
            # 3. 兜底：Logo 旁的名称
            "xpath=//div[contains(@class, 'left')]//img/following-sibling::div[contains(@class, 'name')]",
            # 4. 最后备选
            "xpath=//div[contains(@class, 'shop-name')]",
        ]
        for sel in shop_candidates:
            try:
                loc = page.locator(sel).first
                if loc.count() > 0:
                    txt = clean_text(loc.inner_text())
                    if txt and "随心推" not in txt and "达人" not in txt:
                        shop_name = txt
                        break
            except Exception:
                pass

        # JS 兜底：以“进店”按钮为锚，向上查找文本
        if not shop_name:
            try:
                shop_name = page.evaluate(
                    """
                    () => {
                      const btns = Array.from(document.querySelectorAll('button,a')).filter(el => /进店|进入店铺/.test(el.innerText));
                      for (const btn of btns) {
                        let node = btn.parentElement;
                        for (let i = 0; i < 4 && node; i++, node = node.parentElement) {
                          const cand = Array.from(node.querySelectorAll('div,span,p'))
                            .map(el => (el.innerText || '').trim())
                            .find(t => t && t.length > 2 && !/达人|随心推/.test(t));
                          if (cand) return cand;
                        }
                      }
                      return '';
                    }
                    """
                ) or ""
                shop_name = clean_text(shop_name)
            except Exception:
                pass
    except Exception as e:
        print(f"[WARN] Meta info extract failed: {e}")

    print(f"🔎 [Meta] 商品: {product_title} | 店铺: {shop_name}")
    return {"product_title": product_title, "shop_name": shop_name}


def open_video_detail_and_get_url(page, card, context, timeout=20000) -> Optional[str]:
    btn = card.locator("text=视频详情").first

    with context.expect_page(timeout=timeout) as new_page_info:
        log_url(page, "before 视频详情")
        try:
            box = btn.bounding_box()
            if box:
                jitter_x = random.randint(-10, 10)
                jitter_y = random.randint(-10, 10)
                page.mouse.move(box["x"] + box["width"] / 2 + jitter_x, box["y"] + box["height"] / 2 + jitter_y, steps=5)
                page.wait_for_timeout(500)
        except Exception:
            pass
        btn.click(force=True)

    newp = new_page_info.value
    url = newp.url
    if "video/" not in url:
        try:
            newp.wait_for_timeout(2000)
            url = newp.url
        except Exception:
            pass
    log_url(newp, "after 视频详情")
    assert_not_waiter(newp)

    try:
        newp.close()
    except Exception:
        pass
    try:
        page.bring_to_front()
    except Exception:
        pass
    return url


def scrape_first_n(page, context, n: int, source_url: str, out_path: str, product_title: str, shop_name: str):
    seen_video_urls = set()
    try:
        page.mouse.wheel(0, -2000)
        page.wait_for_timeout(300)
    except Exception:
        pass

    attempts = 0
    max_attempts = max(10, n * 3)
    no_button_rounds = 0
    no_progress_rounds = 0

    while len(seen_video_urls) < n and attempts < max_attempts and no_progress_rounds < 3 and no_button_rounds < 5:
        attempts += 1

        wait_captcha_clear(page)
        assert_not_waiter(page)
        disable_banned_clickables(page)

        buttons = get_cards_locator(page)
        count = buttons.count()
        if count == 0:
            no_button_rounds += 1
            for _ in range(random.randint(3, 5)):
                page.mouse.wheel(0, random.randint(200, 400))
                page.wait_for_timeout(random.randint(100, 300))
            continue

        processed = False
        before_len = len(seen_video_urls)
        for i in range(count):
            btn = buttons.nth(i)
            try:
                mark = btn.get_attribute("data-scraped") or ""
                if mark == "true":
                    continue
            except Exception:
                pass

            processed = True

            row_container = btn.locator("xpath=ancestor::tr[1]")
            if row_container.count() == 0:
                row_container = btn.locator("xpath=ancestor::div[1]")

            try:
                row_container.scroll_into_view_if_needed(timeout=3000)
            except Exception:
                pass
            try:
                row_container.locator("td").first.hover(timeout=2000)
                page.wait_for_timeout(300)
            except Exception:
                try:
                    row_container.hover(timeout=2000)
                    page.wait_for_timeout(300)
                except Exception:
                    pass

            try:
                for _ in range(15):
                    page.keyboard.press("ArrowRight")
                page.mouse.wheel(2000, 0)
                page.wait_for_timeout(1000)
            except Exception:
                pass

            fields = extract_card_fields(row_container)

            douyin_url = None
            try:
                with context.expect_page(timeout=20000) as new_page_info:
                    try:
                        box = btn.bounding_box()
                        if box:
                            jitter_x = random.randint(-10, 10)
                            jitter_y = random.randint(-10, 10)
                            page.mouse.move(
                                box["x"] + box["width"] / 2 + jitter_x,
                                box["y"] + box["height"] / 2 + jitter_y,
                                steps=5,
                            )
                            page.wait_for_timeout(500)
                    except Exception:
                        pass
                    btn.click(force=True)
                newp = new_page_info.value
                url = newp.url
                if "video/" not in url:
                    try:
                        newp.wait_for_timeout(2000)
                        url = newp.url
                    except Exception:
                        pass
                douyin_url = url
                try:
                    newp.close()
                except Exception:
                    pass
                try:
                    page.bring_to_front()
                except Exception:
                    pass
            except Exception:
                douyin_url = None

            if douyin_url and douyin_url in seen_video_urls:
                dup = True
            else:
                dup = False
                if douyin_url:
                    seen_video_urls.add(douyin_url)

            row = {
                "index": len(seen_video_urls),
                "product_title": product_title,
                "shop_name": shop_name,
                "source_url": source_url,
                **fields,
                "douyin_video_url": douyin_url,
                "is_duplicate": dup,
            }

            try:
                with open(out_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            except Exception as e:
                print(f"[ERR] 写入失败: {e}")

            try:
                btn.evaluate("el => el.setAttribute('data-scraped', 'true')")
            except Exception:
                pass

            try:
                page.mouse.wheel(-2000, 0)
                for _ in range(15):
                    page.keyboard.press("ArrowLeft")
                page.wait_for_timeout(500)
            except Exception:
                pass

            try:
                page.mouse.wheel(0, 300)
            except Exception:
                pass

            sleep_time = random.uniform(3.5, 7.0)
            log_step(f"Sleeping for {sleep_time:.2f}s to avoid detection...")
            page.wait_for_timeout(sleep_time * 1000)

            if len(seen_video_urls) >= n:
                break

        if processed:
            no_button_rounds = 0
            if len(seen_video_urls) == before_len:
                no_progress_rounds += 1
            else:
                no_progress_rounds = 0
        else:
            no_progress_rounds += 1
            for _ in range(random.randint(3, 5)):
                page.mouse.wheel(0, random.randint(200, 400))
                page.wait_for_timeout(random.randint(100, 300))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="urls.txt", help="任务文件名（默认在 input/ 目录下查找）")
    ap.add_argument("--max_per_page", type=int, default=12, help="每个商品页采集多少个视频，默认 12")
    ap.add_argument("--out", default="", help="自定义输出文件名（可选）")
    ap.add_argument("--cdp", default="http://127.0.0.1:9222", help="Chrome 调试端口")
    args = ap.parse_args()

    base_dir = os.path.dirname(os.path.abspath(__file__))
    input_dir = os.path.join(base_dir, "input")
    output_dir = os.path.join(base_dir, "output")
    os.makedirs(output_dir, exist_ok=True)

    input_path = os.path.join(input_dir, args.file)
    if not os.path.exists(input_path):
        if os.path.exists(args.file):
            input_path = args.file
        else:
            print(f"[ERR] ❌ 找不到任务文件: {input_path}")
            print(f"💡 请在脚本目录下创建 'input' 文件夹，并放入 '{args.file}'")
            return

    if args.out:
        filename = args.out
    else:
        filename = f"buyin_batch_{now_ts()}.jsonl"
    out_path = os.path.join(output_dir, filename)

    target_urls = []
    try:
        with open(input_path, "r", encoding="utf-8") as f:
            for line in f:
                url = line.strip()
                if url and not url.startswith("#"):
                    target_urls.append(url)
    except Exception as e:
        print(f"[ERR] 读取文件失败: {e}")
        return
    if not target_urls:
        print("[ERR] 任务文件是空的！")
        return

    print(f"🚀 启动批量任务 | 任务源: {input_path}")
    print(f"📂 结果将保存至: {out_path}")
    print(f"📊 待采商品页: {len(target_urls)} | 预计视频数: {len(target_urls) * args.max_per_page}")

    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp(args.cdp)
            context = browser.contexts[0] if browser.contexts else browser.new_context()
            page = context.pages[0] if context.pages else context.new_page()
        except Exception as e:
            print(f"[FATAL] 无法连接浏览器: {e}")
            print("请确保 Chrome 已通过命令启动: chrome.exe --remote-debugging-port=9222")
            return

        for idx, url in enumerate(target_urls):
            print(f"\n{'='*60}")
            print(f"📦 [{idx+1}/{len(target_urls)}] 正在处理: {url[:60]}...")

            try:
                goto_and_prepare(page, url)
                meta = get_page_meta(page)
                scrape_first_n(
                    page,
                    context,
                    args.max_per_page,
                    url,
                    out_path,
                    meta.get("product_title", ""),
                    meta.get("shop_name", ""),
                )
            except Exception as e:
                print(f"❌ 本页采集异常，跳过: {e}")
                save_debug(page, f"error_page_{idx+1}")

            if idx < len(target_urls) - 1:
                sleep_time = random.uniform(20, 40)
                if (idx + 1) % 10 == 0:
                    print(f"☕ 已采集 10 个品，触发【长时休眠】...")
                    print("💡 建议：此刻可手动切换飞行模式更换 IP")
                    sleep_time = random.uniform(180, 300)
                print(f"💤 休息 {sleep_time:.1f} 秒...")
                page.wait_for_timeout(sleep_time * 1000)

    print(f"\n✅ ✅ 全部任务完成！请查看: {out_path}")


if __name__ == "__main__":
    main()