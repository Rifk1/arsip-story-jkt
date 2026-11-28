import os
import sys
import time
import random
import subprocess
from datetime import datetime, timezone, timedelta
from playwright.sync_api import sync_playwright

WIB = timezone(timedelta(hours=7))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COOKIES_FILE = os.path.join(BASE_DIR, "cookies_tiktok.txt")
ACCOUNTS_FILE = os.path.join(BASE_DIR, "daftar_tiktok.txt")
ARCHIVE_FILE = os.path.join(BASE_DIR, "riwayat_tiktok.txt")
OUTPUT_DIR = os.path.join(BASE_DIR, "tiktok_story")

def load_netscape_cookies(filepath):
    cookies = []
    if not os.path.exists(filepath):
        return cookies
    with open(filepath, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith("#HttpOnly_"):
                line = line.replace("#HttpOnly_", "", 1)
            elif line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 7:
                domain, _, path, secure, expires, name, value = parts[:7]
                cookie = {
                    "name": name,
                    "value": value,
                    "domain": domain,
                    "path": path,
                    "secure": secure.upper() == "TRUE"
                }
                if expires.isdigit() and int(expires) > 0:
                    cookie["expires"] = int(expires)
                cookies.append(cookie)
    return cookies

def load_archive(filepath):
    if not os.path.exists(filepath):
        return set()
    with open(filepath, encoding="utf-8") as f:
        return set(line.strip().split()[-1] for line in f if line.strip())

def save_archive(filepath, item_id):
    with open(filepath, "a", encoding="utf-8") as f:
        f.write(f"tiktok {item_id}\n")

with open(ACCOUNTS_FILE, encoding="utf-8") as f:
    usernames = [line.strip().lstrip("@") for line in f if line.strip()]

cookies = load_netscape_cookies(COOKIES_FILE)
archived_ids = load_archive(ARCHIVE_FILE)

with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=True,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
            "--disable-dev-shm-usage"
        ]
    )
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        viewport={"width": 1280, "height": 800}
    )
    context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    if cookies:
        context.add_cookies(cookies)

    page = context.new_page()

    for user in usernames:
        print("==========================================")
        print(f"Mengecek TikTok Story akun: {user}")
        print("==========================================")

        story_items = {}

        def handle_response(response):
            if "/api/story/" in response.url and response.status == 200:
                try:
                    data = response.json()
                    items = data.get("itemList") or data.get("items") or []
                    now_ts = int(time.time())
                    for item in items:
                        item_id = str(item.get("id", ""))
                        author_id = item.get("author", {}).get("uniqueId", "")
                        create_time = int(item.get("createTime", 0))
                        is_recent_story = (now_ts - create_time) <= 90000
                        has_story_flag = bool(item.get("isStory") or item.get("storyInfo"))
                        if item_id and (not author_id or author_id.lower() == user.lower()):
                            if has_story_flag or is_recent_story:
                                story_items[item_id] = item
                except Exception:
                    pass

        page.on("response", handle_response)

        try:
            page.goto(f"https://www.tiktok.com/@{user}", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(4000)

            avatar = page.locator('[data-e2e="user-avatar"]').first
            if avatar.count() > 0:
                avatar.click(force=True)
                page.wait_for_timeout(4000)
                print(f"   [Awal] Total story terkumpul: {len(story_items)}")

                no_new_count = 0
                for step in range(15):
                    prev_count = len(story_items)

                    next_btn = page.locator('button[aria-label*="Next"], button[data-e2e*="arrow-right"], [class*="Story"] button svg').last
                    if next_btn.count() > 0 and next_btn.is_visible():
                        try:
                            next_btn.click(force=True)
                        except Exception:
                            page.keyboard.press("ArrowRight")
                    else:
                        page.keyboard.press("ArrowRight")

                    page.wait_for_timeout(2000)
                    curr_count = len(story_items)
                    print(f"   [Slide {step+2}] Total story terkumpul: {curr_count}")

                    if curr_count == prev_count:
                        no_new_count += 1
                    else:
                        no_new_count = 0

                    if no_new_count >= 3:
                        break
        except Exception as e:
            print(f"[WARN] Kendala memuat profil {user}: {e}")

        page.remove_listener("response", handle_response)

        if not story_items:
            print(f"[INFO] Tidak ada Story aktif untuk {user} saat ini.")
        else:
            print(f"[OK] Ditemukan {len(story_items)} Story aktif! Memproses...")
            user_dir = os.path.join(OUTPUT_DIR, user)
            os.makedirs(user_dir, exist_ok=True)

            for item_id, item in story_items.items():
                if item_id in archived_ids:
                    print(f"[SKIP] {item_id} sudah pernah diunduh.")
                    continue

                create_time = item.get("createTime", int(time.time()))
                date_str = datetime.fromtimestamp(int(create_time), tz=WIB).strftime("%Y%m%d")

                # 1. Story Foto (ImagePost)
                images = item.get("imagePost", {}).get("images", [])
                if images:
                    for idx, img in enumerate(images, 1):
                        url_list = img.get("imageURL", {}).get("urlList", [])
                        if url_list:
                            img_resp = context.request.get(url_list[0])
                            if img_resp.ok:
                                out_file = os.path.join(user_dir, f"{user}_{date_str}_{item_id}_{idx}.jpg")
                                with open(out_file, "wb") as f:
                                    f.write(img_resp.body())
                                print(f"[FOTO] Tersimpan: {out_file}")
                    save_archive(ARCHIVE_FILE, item_id)
                    archived_ids.add(item_id)
                    continue

                # 2. Unduh Video via yt-dlp (API mobile TikTok untuk kualitas asli tertinggi)
                story_url = f"https://www.tiktok.com/@{user}/video/{item_id}"
                user_out = os.path.join(user_dir, f"{user}_{date_str}_{item_id}.%(ext)s")
                cmd = [
                    sys.executable, "-m", "yt_dlp",
                    "--cookies", COOKIES_FILE,
                    "--impersonate", "chrome",
                    "--download-archive", ARCHIVE_FILE,
                    "-S", "res,br,size",
                    "-f", "bv*+ba/b",
                    "--no-warnings",
                    "-o", user_out,
                    story_url
                ]
                subprocess.run(cmd)
                archived_ids.add(item_id)

                time.sleep(random.uniform(1.5, 3.0))

        jeda = random.randint(2, 5)
        print(f"Menunggu {jeda} detik sebelum lanjut ke akun berikutnya...\n")
        time.sleep(jeda)

    browser.close()

print("Selesai! Semua TikTok Story aktif sudah diperiksa.")
