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

    play_addr = video.get("playAddr
