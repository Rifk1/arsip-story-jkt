import os
import sys
import subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COOKIES_FILE = os.path.join(BASE_DIR, "cookies.txt")
ARCHIVE_FILE = os.path.join(BASE_DIR, "riwayat_feed.txt")
OUTPUT_DIR = os.path.join(BASE_DIR, "ig_feed")

# Ganti dengan username akun privat tujuan (tanpa tanda @)
TARGET_USER = "nainare"

# Batasi jumlah postingan per sekali run agar aman di IP server GitHub.
# Mulai dari "1-30" untuk 30 post terbaru. Jika post-nya banyak, ubah ke "31-60" pada run berikutnya.
BATAS_POST = "1-30"

if not os.path.exists(COOKIES_FILE):
    print(f"[ERROR] File {COOKIES_FILE} tidak ditemukan!")
    sys.exit(1)

clean_user = TARGET_USER.strip().lstrip("@")
feed_url = f"https://www.instagram.com/{clean_user}/posts/"

cmd = [
    sys.executable, "-m", "gallery_dl",
    "--cookies", COOKIES_FILE,
    "--download-archive", ARCHIVE_FILE,
    "--sleep-request", "4.0-7.0",
    "--sleep", "2.0-4.0",
    "-d", OUTPUT_DIR,
    "-o", "extractor.instagram.filename={username}_{date:%Y%m%d}_{media_id}.{extension}",
]

if BATAS_POST:
    cmd.extend(["--range", BATAS_POST])

cmd.append(feed_url)

print(f"Mengunduh feed dari akun privat: {clean_user}...")
subprocess.run(cmd)
print(f"\nSelesai! File tersimpan di: {os.path.join(OUTPUT_DIR, 'instagram', clean_user)}")
