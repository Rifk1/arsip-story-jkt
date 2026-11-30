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


def fetch_mobile_api_urls(context, item_id):
    mobile_candidates = []
    api_endpoints = [
        f"https://api22-normal-c-useast2a.tiktokv.com/aweme/v1/feed/?aweme_id={item_id}&iid=7318518857994389254&device_id=7318517321748022790&channel=googleplay&app_name=musical_ly&version_code=350103&device_platform=android&device_type=Pixel+7&os_version=13",
        f"https://api16-normal-c-useast1a.tiktokv.com/aweme/v1/feed/?aweme_id={item_id}&iid=7318518857994389254&device_id=7318517321748022790&channel=googleplay&app_name=musical_ly&version_code=350103&device_platform=android&device_type=Pixel+7&os_version=13"
    ]
    headers = {
        "User-Agent": "com.zhiliaoapp.musically/2023501030 (Linux; U; Android 13; en_US; Pixel 7; Build/TD1A.220804.031; Cronet/TTNetVersion:b4d74d15 2024-04-23 QuicVersion:0144d358 2024-03-24)"
    }

    for ep in api_endpoints:
        try:
            resp = context.request.get(ep, headers=headers, timeout=15000)
            if not resp.ok:
                continue
            data = resp.json()
            aweme_list = data.get("aweme_list", [])
            for aweme in aweme_list:
                if str(aweme.get("aweme_id")) == str(item_id):
                    video = aweme.get("video", {})
                    for br_item in video.get("bit_rate", []):
                        play_addr = br_item.get("play_addr", {})
                        urls = play_addr.get("url_list", [])
                        w = play_addr.get("width", 0)
                        h = play_addr.get("height", 0)
                        br = br_item.get("bit_rate", 0)
                        if urls:
                            mobile_candidates.append((f"MobileAPI-{w}x{h}-br{br}", urls[0]))
                    main_urls = video.get("play_addr", {}).get("url_list", [])
                    if main_urls:
                        mobile_candidates.append(("MobileAPI-play_addr", main_urls[0]))
            if mobile_candidates:
                break
        except Exception:
            continue

    mobile_candidates.sort(key=lambda x: ("1080" in x[0], x[0]), reverse=True)
    return mobile_candidates


def get_all_candidate_urls(item):
    video = item.get("video", {})
    candidates = []

    bitrate_list = video.get("bitrateInfo", [])
    if bitrate_list:
        sorted_streams = sorted(
            bitrate_list,
            key=lambda x: (
                x.get("PlayAddr", {}).get("DataSize", 0),
                x.get("PlayAddr", {}).get("Width", 0),
                x.get("Bitrate", 0)
            ),
            reverse=True
        )
        for stream in sorted_streams:
            urls = stream.get("PlayAddr", {}).get("UrlList", [])
            w = stream.get("PlayAddr", {}).get("Width", "?")
            h = stream.get("PlayAddr", {}).get("Height", "?")
            br = stream.get("Bitrate", 0)
            if urls:
                candidates.append((f"TikTok-{w}x{h}-br{br}", urls[0]))

    dl_addr = video.get("downloadAddr")
    if isinstance(dl_addr, dict):
        dl_urls = dl_addr.get("urlList", [])
        if dl_urls:
            candidates.append(("TikTok-downloadAddr", dl_urls[0]))
    elif isinstance(dl_addr, str) and dl_addr.startswith("http"):
        candidates.append(("TikTok-downloadAddr", dl_addr))

    play_addr = video.get("playAddr")
    if isinstance(play_addr, dict):
        pl_urls = play_addr.get("urlList", [])
        if pl_urls:
            candidates.append(("TikTok-playAddr", pl_urls[0]))
    elif isinstance(play_addr, str) and play_addr.startswith("http"):
        candidates.append(("TikTok-playAddr", play_addr))

    return candidates


with open(ACCOUNTS_FILE, encoding="utf-8") as f:
    usernames =   [line.strip().lstrip("@") for line in f if line.strip()]  #Ubah kembali ke ["jkt48.lily"] setelah tes selesai 

cookies = load_netscape_cookies(COOKIES_FILE)
archived_ids =  load_archive(ARCHIVE_FILE) # Ubah kembali ke set()  setelah tes selesai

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
        viewport={"width": 1080, "height": 1920},
        screen={"width": 1080, "height": 1920},
        device_scale_factor=2
    )
    context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    if cookies:
        context.add_cookies(cookies)

    page = context.new_page()

    for idx, user in enumerate(usernames, 1):
        print("==========================================")
        print(f"[{idx}/{len(usernames)}] Mengecek TikTok Story akun: {user}")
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
                    for img_idx, img in enumerate(images, 1):
                        url_list = img.get("imageURL", {}).get("urlList", [])
                        if url_list:
                            img_resp = context.request.get(url_list[0])
                            if img_resp.ok:
                                out_file = os.path.join(user_dir, f"{user}_{date_str}_{item_id}_{img_idx}.jpg")
                                with open(out_file, "wb") as f:
                                    f.write(img_resp.body())
                                print(f"[FOTO] Tersimpan: {out_file}")
                    save_archive(ARCHIVE_FILE, item_id)
                    archived_ids.add(item_id)
                    continue

                # 2. Gabungkan sumber API Android Mobile (1080p) + Web JSON + TikWM /story/
                story_url_mobile = f"https://www.tiktok.com/@{user}/story/{item_id}"
                story_url_video = f"https://www.tiktok.com/@{user}/video/{item_id}"
                out_mp4 = os.path.join(user_dir, f"{user}_{date_str}_{item_id}.mp4")

                mobile_urls = fetch_mobile_api_urls(context, item_id)
                web_urls = get_all_candidate_urls(item)
                candidates = mobile_urls + web_urls

                # Tambahkan kandidat dari TikWM HD API memakai format URL /story/
                try:
                    api_resp = context.request.post(
                        "https://www.tikwm.com/api/",
                        form={"url": story_url_mobile, "hd": "1"},
                        timeout=20000
                    )
                    if api_resp.ok:
                        res_json = api_resp.json()
                        hd_url = res_json.get("data", {}).get("hdplay")
                        if hd_url:
                            if hd_url.startswith("/"):
                                hd_url = "https://www.tikwm.com" + hd_url
                            candidates.insert(0, ("TikWM-story-hdplay", hd_url))
                except Exception:
                    pass

                best_body = None
                best_size = 0
                best_source = ""

                for label, url in candidates[:6]:
                    try:
                        resp = context.request.get(
                            url,
                            headers={"Referer": "https://www.tiktok.com/"},
                            timeout=60000
                        )
                        if resp.ok:
                            body = resp.body()
                            size_kb = len(body) // 1024
                            print(f"   [Cek Kualitas] {label}: {size_kb} KB")
                            if len(body) > best_size and len(body) > 50000:
                                best_size = len(body)
                                best_body = body
                                best_source = label
                    except Exception:
                        continue

                if best_body:
                    with open(out_mp4, "wb") as f:
                        f.write(best_body)
                    save_archive(ARCHIVE_FILE, item_id)
                    print(f"[VIDEO-TERBAIK] {best_source} -> Tersimpan ({best_size // 1024} KB): {out_mp4}")
                else:
                    user_out = os.path.join(user_dir, f"{user}_{date_str}_{item_id}.%(ext)s")
                    cmd = [
                        sys.executable, "-m", "yt_dlp",
                        "--cookies", COOKIES_FILE,
                        "--download-archive", ARCHIVE_FILE,
                        "-S", "res,br,size",
                        "-f", "bv*+ba/b",
                        "--no-warnings",
                        "-o", user_out,
                        story_url_video
                    ]
                    subprocess.run(cmd)

                archived_ids.add(item_id)
                time.sleep(random.uniform(1.5, 3.0))

        if idx < len(usernames):
            jeda = random.randint(2, 5)
            print(f"Menunggu {jeda} detik sebelum lanjut ke akun berikutnya...\n")
            time.sleep(jeda)

    browser.close()

print("Selesai! Semua TikTok Story aktif sudah diperiksa.")
