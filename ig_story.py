import os
import sys
import time
import random
import subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COOKIES_FILE = os.path.join(BASE_DIR, "cookies.txt")
ACCOUNTS_FILE = os.path.join(BASE_DIR, "daftar_ig.txt")
ARCHIVE_FILE = os.path.join(BASE_DIR, "riwayat_ig.txt")
OUTPUT_DIR = os.path.join(BASE_DIR, "ig_story")

if not os.path.exists(ACCOUNTS_FILE):
    print(f"[ERROR] File {ACCOUNTS_FILE} tidak ditemukan!")
    sys.exit(1)

with open(ACCOUNTS_FILE, encoding="utf-8") as f:
    usernames = [line.strip().lstrip("@") for line in f if line.strip()]

for idx, user in enumerate(usernames, 1):
    print("==========================================")
    print(f"[{idx}/{len(usernames)}] Mengecek Instagram Story akun: {user}")
    print("==========================================")

    story_url = f"https://www.instagram.com/stories/{user}/"
    cmd = [
        sys.executable, "-m", "gallery_dl",
        "--cookies", COOKIES_FILE,
        "--download-archive", ARCHIVE_FILE,
        "--sleep-request", "3.0-6.0",
        "-d", OUTPUT_DIR,
        "-o", "extractor.instagram.filename={username}_{date:%Y%m%d}_{media_id}.{extension}",
        story_url
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    output_lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    downloaded_files = [line for line in output_lines if not line.startswith("#")]

    if downloaded_files:
        print(f"[OK] Berhasil mengunduh {len(downloaded_files)} Story baru untuk {user}:")
        for f_path in downloaded_files:
            print(f"   -> {f_path}")
    else:
        print(f"[INFO] Tidak ada Story baru untuk {user} saat ini.")

    if result.stderr.strip():
        print(f"[WARN] Catatan gallery-dl: {result.stderr.strip()}")

    if idx < len(usernames):
        jeda = random.randint(8, 15)
        print(f"Menunggu {jeda} detik sebelum lanjut ke akun berikutnya...\n")
        time.sleep(jeda)

print("\nSelesai! Semua Instagram Story aktif sudah diperiksa.")
