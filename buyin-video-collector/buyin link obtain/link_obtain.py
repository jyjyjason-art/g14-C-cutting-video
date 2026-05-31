import time
import random
import os
import re
import pandas as pd
from playwright.sync_api import sync_playwright

# --- 路径配置 ---
INPUT_FILE = os.path.join("input", "urls.txt")
OUTPUT_FILE = os.path.join("output", "result.xlsx")

# --- 拟人化配置 ---
BATCH_SIZE = 20           
BATCH_REST_MIN = 30       
BATCH_REST_MAX = 60       

def extract_id_from_url(text):
    text = text.strip()
    if text.isdigit() and len(text) > 15: return text
    match = re.search(r"id=(\d+)", text)
    if match: return match.group(1)
    match_digits = re.search(r"\d{17,21}", text)
    if match_digits: return match_digits.group(0)
    return None

def human_wait(min_seconds=2.0, max_seconds=5.0):
    time.sleep(random.uniform(min_seconds, max_seconds))

def human_type(element, text):
    element.click()
    for char in text:
        element.type(char, delay=random.randint(50, 150))
    human_wait(0.5, 1.0)

def find_search_input(page):
    inputs = page.locator("input:not([type='hidden']):not([type='checkbox']):not([type='radio'])").all()
    for inp in inputs:
        try:
            if not inp.is_visible(): continue
            box = inp.bounding_box()
            if not box: continue
            if box['y'] < 400 and box['width'] > 100:
                return inp
        except:
            continue
    return None

def save_to_excel(data_dict):
    data_dict["商品id"] = str(data_dict["商品id"]) + "\t"
    df_new = pd.DataFrame([data_dict])
    if os.path.exists(OUTPUT_FILE):
        try:
            df_old = pd.read_excel(OUTPUT_FILE)
            df_final = pd.concat([df_old, df_new], ignore_index=True)
            df_final.to_excel(OUTPUT_FILE, index=False)
        except PermissionError:
            print(f"[ERROR] Excel文件被占用！请关闭 '{OUTPUT_FILE}'！")
        except Exception as e:
            print(f"[ERROR] Save failed: {e}")
    else:
        df_new.to_excel(OUTPUT_FILE, index=False)

def get_visual_title(page):
    """通用视觉算法获取标题"""
    try:
        page.wait_for_load_state("domcontentloaded")
        time.sleep(1)
        product_title = page.evaluate("""() => {
            const elements = document.querySelectorAll('h1, h2, h3, div, span, p, a');
            let maxScore = -1000;
            let bestCandidate = "";

            elements.forEach(el => {
                let text = el.innerText.trim();
                if (!text || text.length < 5) return;
                if (text.startsWith('¥') || text.startsWith('￥') || /^[0-9\.]+$/.test(text)) return;
                if (text.includes('首页') || text.includes('选品') || text.includes('立即开通')) return;

                const style = window.getComputedStyle(el);
                const rect = el.getBoundingClientRect();
                
                if (rect.width === 0 || rect.height === 0 || rect.top < 80 || rect.left < 150 || rect.top > 900) return;

                let score = parseFloat(style.fontSize) * 5;
                if (style.fontWeight === 'bold' || parseInt(style.fontWeight) >= 600) score += 50;
                if (text.length > 10) score += 200;

                if (score > maxScore) {
                    maxScore = score;
                    bestCandidate = text;
                }
            });
            return bestCandidate;
        }""")
        return product_title if product_title else "标题获取失败"
    except:
        return "标题获取失败"

def find_product_image_by_geometry(page):
    """
    【核心逻辑升级】几何定位法
    不看文字，只看是不是一张“长得像商品”的图。
    """
    print("[DEBUG] Scanning for product image by geometry...")
    try:
        # 等待任意图片加载
        page.wait_for_selector("img", timeout=5000)
        imgs = page.locator("img").all()
        
        for img in imgs:
            if not img.is_visible(): continue
            box = img.bounding_box()
            if not box: continue
            
            # --- 筛选条件 ---
            # 1. 必须在头部下方 (y > 150)
            # 2. 必须在左菜单右侧 (x > 180)
            # 3. 尺寸必须够大 (宽高 > 60, 排除小图标)
            if box['y'] > 150 and box['x'] > 180 and box['width'] > 60 and box['height'] > 60:
                print(f"[DEBUG] Found Candidate Image at ({box['x']}, {box['y']}) Size: {box['width']}x{box['height']}")
                return img
                
    except Exception as e:
        print(f"[WARN] Geometry scan error: {e}")
    
    return None

def main():
    print("[INFO] Script started (Geometry Locator + JS Click)...")
    os.makedirs("output", exist_ok=True)

    if not os.path.exists(INPUT_FILE):
        print(f"[ERROR] Input file not found: {INPUT_FILE}")
        return
        
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        raw_lines = [line.strip() for line in f if line.strip()]
    
    tasks = []
    for line in raw_lines:
        extracted_id = extract_id_from_url(line)
        if extracted_id:
            tasks.append(extracted_id)

    print(f"[INFO] Loaded {len(tasks)} valid IDs.")
    if len(tasks) == 0: return

    with sync_playwright() as p:
        try:
            print("[INFO] Connecting to Chrome (port 9333)...")
            browser = p.chromium.connect_over_cdp("http://localhost:9333")
            context = browser.contexts[0]
            page = context.pages[0]
            page.set_viewport_size({"width": 1920, "height": 1080})
        except Exception as e:
            print(f"[ERROR] Connection failed: {e}")
            return

        print("[ACTION] Navigating/Refreshing Buyin Square...")
        if "merch-picking-library" not in page.url:
            page.goto("https://buyin.jinritemai.com/dashboard/merch-picking-library")
        else:
            page.reload()
        page.wait_for_load_state("domcontentloaded")
        time.sleep(3)

        for index, product_id in enumerate(tasks):
            current_result = {
                "商品名称": "N/A",
                "商品id": product_id,
                "巨量百应链接": "N/A",
                "采集状态": "初始化",
                "失败原因": ""
            }

            if index > 0 and index % BATCH_SIZE == 0:
                rest_time = random.randint(BATCH_REST_MIN, BATCH_REST_MAX)
                print(f"\n[HUMAN] Coffee break ({rest_time}s)...")
                time.sleep(rest_time)
                page.reload()
                time.sleep(5)

            print(f"\n---------------------------------------------------")
            print(f"[{index+1}/{len(tasks)}] Processing ID: {product_id}")
            
            try:
                # 1. 搜索
                search_input = find_search_input(page)
                if not search_input:
                    raise Exception("找不到搜索框")

                search_input.click(force=True)
                search_input.press("Control+A")
                search_input.press("Backspace")
                human_wait(0.2, 0.5)

                human_type(search_input, product_id)
                page.keyboard.press("Enter")
                print("[WAIT] Searching...")
                time.sleep(random.uniform(4.0, 6.0)) 

                # 2. 定位 (新算法：几何定位)
                target_element = find_product_image_by_geometry(page)

                if not target_element:
                    print(f"[WARN] No product image found for {product_id}.")
                    current_result["采集状态"] = "失败"
                    current_result["失败原因"] = "页面无商品图/搜索无结果"
                    save_to_excel(current_result)
                    continue

                # 3. 点击 (JS 穿透点击)
                print("[ACTION] Performing JS Click...")
                with page.context.expect_page(timeout=15000) as new_page_info:
                    # 直接执行JS点击，无视遮罩
                    target_element.evaluate("el => el.click()")
                
                new_page = new_page_info.value
                
                # 4. 等待跳转
                print("[WAIT] Waiting for redirect...")
                time.sleep(3)
                
                final_url = ""
                redirect_success = False
                for i in range(15):
                    try:
                        current_url = new_page.url
                        if "http" in current_url and "waiter-selection" not in current_url:
                            final_url = current_url
                            redirect_success = True
                            print(f"[INFO] URL settled.")
                            human_wait(1, 2)
                            break
                        else:
                            time.sleep(1)
                    except:
                        time.sleep(1)
                
                if not redirect_success:
                    final_url = new_page.url
                    current_result["失败原因"] = "链接跳转超时"

                # 5. 获取标题
                print("[ACTION] Extracting Title...")
                product_name = get_visual_title(new_page)
                print(f"[SUCCESS] Name: {product_name[:15]}...")

                # 6. 保存
                current_result["商品名称"] = product_name
                current_result["巨量百应链接"] = final_url
                current_result["采集状态"] = "成功"
                if not current_result["失败原因"]:
                    current_result["失败原因"] = "-"
                
                save_to_excel(current_result)
                print(f"[SAVE] Success record saved.")

                new_page.close()
                print("[HUMAN] Resting...")
                human_wait(3.0, 6.0)

            except Exception as e:
                err_msg = str(e)
                print(f"[ERROR] Failed on {product_id}: {err_msg}")
                current_result["采集状态"] = "报错"
                current_result["失败原因"] = err_msg[:50]
                save_to_excel(current_result)
                try: 
                    if 'new_page' in locals(): new_page.close()
                except: pass

    print("\n[INFO] All tasks processed. Check output/result.xlsx")

if __name__ == "__main__":
    main()