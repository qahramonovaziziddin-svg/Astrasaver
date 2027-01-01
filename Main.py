import requests, time, threading, os, tempfile, itertools
from http.server import HTTPServer, BaseHTTPRequestHandler
import yt_dlp

TOKEN = os.environ["BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}"
havolalar = {}
sanagich = itertools.count(1)

def send(chat, text, markup=None):
    data = {"chat_id": chat, "text": text}
    if markup:
        data["reply_markup"] = markup
    requests.post(f"{API}/sendMessage", timeout=20, json=data)

def yozmoqda(chat, action="typing"):
    try:
        requests.post(f"{API}/sendChatAction", timeout=10, json={"chat_id": chat, "action": action})
    except Exception:
        pass

def fayl_top(papka, info, ydl):
    yol = ydl.prepare_filename(info)
    if os.path.exists(yol):
        return yol
    fayllar = os.listdir(papka)
    if not fayllar:
        raise Exception("Fayl topilmadi")
    return os.path.join(papka, fayllar[0])

def yukla(chat, url):
    send(chat, "⏳ Yuklanyapti, kutib tur...")
    yozmoqda(chat, "upload_video")
    with tempfile.TemporaryDirectory() as papka:
        sozlama = {
            "outtmpl": f"{papka}/video.%(ext)s",
            "format": "best[ext=mp4][filesize<48M]/best[filesize<48M]/best",
            "noplaylist": True,
            "quiet": True,
            "merge_output_format": "mp4",
        }
        with yt_dlp.YoutubeDL(sozlama) as ydl:
            info = ydl.extract_info(url, download=True)
            yol = fayl_top(papka, info, ydl)
        hajm = os.path.getsize(yol) / 1024 / 1024
        if hajm > 49:
            send(chat, f"❌ Video juda katta: {hajm:.0f} MB\nTelegram bot 50 MB dan katta yubora olmaydi.")
            return
        raqam = next(sanagich)
        havolalar[raqam] = url
        tugma = {"inline_keyboard": [[{"text": "🎵 MP3 qilib ber", "callback_data": f"mp3_{raqam}"}]]}
        sarlavha = (info.get("title") or "")[:200]
        import json
        with open(yol, "rb") as f:
            r = requests.post(f"{API}/sendVideo", timeout=180,
                              data={"chat_id": chat, "caption": sarlavha,
                                    "supports_streaming": "true",
                                    "reply_markup": json.dumps(tugma)},
                              files={"video": f})
        if not r.json().get("ok"):
            print(r.text)
            with open(yol, "rb") as f:
                requests.post(f"{API}/sendDocument", timeout=180,
                              data={"chat_id": chat, "caption": sarlavha,
                                    "reply_markup": json.dumps(tugma)},
                              files={"document": f})

def mp3(chat, url):
    send(chat, "🎵 Musiqasi ajratilyapti...")
    yozmoqda(chat, "upload_audio")
    with tempfile.TemporaryDirectory() as papka:
        sozlama = {
            "outtmpl": f"{papka}/audio.%(ext)s",
            "format": "bestaudio/best",
            "noplaylist": True,
            "quiet": True,
        }
        with yt_dlp.YoutubeDL(sozlama) as ydl:
            info = ydl.extract_info(url, download=True)
            yol = fayl_top(papka, info, ydl)
        # ffmpeg bilan haqiqiy MP3 ga aylantiramiz
        import subprocess, imageio_ffmpeg
        mp3_yol = f"{papka}/audio.mp3"
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", yol, "-vn", "-codec:a", "libmp3lame", "-q:a", "2", mp3_yol], check=True, capture_output=True, text=True)
        yol = mp3_yol
        if os.path.getsize(yol) / 1024 / 1024 > 49:
            send(chat, "❌ Audio juda katta chiqdi.")
            return
        sarlavha = (info.get("title") or "AstraSaver")[:100]
        with open(yol, "rb") as f:
            r = requests.post(f"{API}/sendAudio", timeout=180,
                              data={"chat_id": chat, "title": sarlavha,
                                    "performer": "AstraSaver"},
                              files={"audio": f})
        if not r.json().get("ok"):
            print(r.text)
            with open(yol, "rb") as f:
                requests.post(f"{API}/sendDocument", timeout=180,
                              data={"chat_id": chat, "caption": sarlavha},
                              files={"document": f})

def bot():
    print("AstraSaver ishladi")
    offset = 0
    while True:
        try:
            data = requests.get(f"{API}/getUpdates", timeout=40,
                                params={"offset": offset, "timeout": 30}).json()
            for u in data.get("result", []):
                offset = u["update_id"] + 1
                if "callback_query" in u:
                    cq = u["callback_query"]
                    chat = cq["message"]["chat"]["id"]
                    requests.post(f"{API}/answerCallbackQuery", timeout=10,
                                  json={"callback_query_id": cq["id"]})
                    if cq["data"].startswith("mp3_"):
                        url = havolalar.get(int(cq["data"][4:]))
                        if not url:
                            send(chat, "Havola eskiribdi, videoni qayta yubor 🙏")
                        else:
                            try:
                                mp3(chat, url)
                            except Exception as e:
                                print(e)
                                send(chat, f"❌ Musiqasini ajratib bo'lmadi.\n{str(e)[:400]}")
                    continue
                m = u.get("message", {})
                text = (m.get("text") or "").strip()
                chat = m.get("chat", {}).get("id")
                if not chat or not text:
                    continue
                if text == "/start":
                    send(chat, "Salom! Men AstraSaver 📥\n\n"
                               "Menga havola yubor, videoni tashlab beraman:\n"
                               "• Instagram Reels\n• TikTok\n• YouTube / Shorts\n\n"
                               "Video ostidagi 🎵 tugmani bossang, musiqasini ham ajratib beraman.\n\n"
                               "Shunchaki linkni qo'y 👇")
                elif text.startswith("http"):
                    try:
                        yukla(chat, text.split()[0])
                    except Exception as e:
                        print(e)
                        send(chat, "❌ Yuklab bo'lmadi.\nHavola ochiqmi tekshir, yoki boshqa video bilan urinib ko'r.")
                else:
                    send(chat, "Menga video havolasini yubor 👇")
        except Exception as e:
            print(e)
        time.sleep(1)

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers()
        self.wfile.write(b"AstraSaver ishlayapti")
    def log_message(self, *a):
        pass

threading.Thread(target=bot, daemon=True).start()
HTTPServer(("0.0.0.0", int(os.environ.get("PORT", 10000))), H).serve_forever()
