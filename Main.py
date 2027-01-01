import requests, time, threading, os, tempfile, subprocess, uuid
from http.server import HTTPServer, BaseHTTPRequestHandler
import yt_dlp
import imageio_ffmpeg

TOKEN = os.environ["BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}"
havolalar = {}

def send(chat, text):
    requests.post(f"{API}/sendMessage", timeout=20, json={"chat_id": chat, "text": text})

def yozmoqda(chat, action="typing"):
    try:
        requests.post(f"{API}/sendChatAction", timeout=10, json={"chat_id": chat, "action": action})
    except Exception:
        pass

def fayl_top(papka, ydl, info):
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
            "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
        }
        with yt_dlp.YoutubeDL(sozlama) as ydl:
            info = ydl.extract_info(url, download=True)
            yol = fayl_top(papka, ydl, info)
        hajm = os.path.getsize(yol) / 1024 / 1024
        if hajm > 49:
            send(chat, f"❌ Video juda katta: {hajm:.0f} MB\nTelegram bot 50 MB dan katta yubora olmaydi.")
            return
        sarlavha = (info.get("title") or "")[:200]
        kalit = uuid.uuid4().hex[:12]
        havolalar[kalit] = url
        tugma = {"inline_keyboard": [[{"text": "🎵 MP3 qilib ber", "callback_data": f"mp3:{kalit}"}]]}
        import json
        with open(yol, "rb") as f:
            r = requests.post(f"{API}/sendVideo", timeout=180,
                              data={"chat_id": chat, "caption": sarlavha, "supports_streaming": "true",
                                    "reply_markup": json.dumps(tugma)},
                              files={"video": f})
        if not r.json().get("ok"):
            print(r.text)
            with open(yol, "rb") as f:
                requests.post(f"{API}/sendDocument", timeout=180,
                              data={"chat_id": chat, "caption": sarlavha, "reply_markup": json.dumps(tugma)},
                              files={"document": f})

def mp3_qil(chat, url):
    send(chat, "🎵 Musiqasi ajratilyapti...")
    yozmoqda(chat, "upload_voice")
    with tempfile.TemporaryDirectory() as papka:
        sozlama = {
            "outtmpl": f"{papka}/audio.%(ext)s",
            "format": "best[filesize<48M]/best",
            "noplaylist": True,
            "quiet": True,
            "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
        }
        with yt_dlp.YoutubeDL(sozlama) as ydl:
            info = ydl.extract_info(url, download=True)
            yol = fayl_top(papka, ydl, info)
        chiqish = os.path.join(papka, "musiqa.m4a")
        # libmp3lame bu ffmpegda yo'q, shuning uchun AAC (m4a) qilamiz
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", yol,
                        "-vn", "-codec:a", "aac", "-b:a", "192k", chiqish],
                       check=True, capture_output=True, text=True)
        sarlavha = (info.get("title") or "AstraSaver")[:100]
        with open(chiqish, "rb") as f:
            r = requests.post(f"{API}/sendAudio", timeout=180,
                              data={"chat_id": chat, "title": sarlavha, "performer": "AstraSaver"},
                              files={"audio": ("musiqa.m4a", f, "audio/mp4")})
        if not r.json().get("ok"):
            print(r.text)
            with open(chiqish, "rb") as f:
                requests.post(f"{API}/sendDocument", timeout=180,
                              data={"chat_id": chat},
                              files={"document": ("musiqa.m4a", f, "audio/mp4")})

def bot():
    print("AstraSaver ishladi")
    offset = 0
    while True:
        try:
            data = requests.get(f"{API}/getUpdates", timeout=40, params={"offset": offset, "timeout": 30}).json()
            for u in data.get("result", []):
                offset = u["update_id"] + 1
                if "callback_query" in u:
                    cq = u["callback_query"]
                    chat = cq["message"]["chat"]["id"]
                    requests.post(f"{API}/answerCallbackQuery", timeout=10, json={"callback_query_id": cq["id"]})
                    kalit = (cq.get("data") or "").split(":", 1)[-1]
                    url = havolalar.get(kalit)
                    if not url:
                        send(chat, "Havola eskiribdi, videoni qayta yubor 🙏")
                        continue
                    try:
                        mp3_qil(chat, url)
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
                    send(chat, "Salom! Men AstraSaver 📥\n\nMenga havola yubor, videoni tashlab beraman:\n• Instagram Reels\n• TikTok\n• YouTube / Shorts\n\nVideo ostidagi 🎵 tugmani bossang, musiqasini ham ajratib beraman.\n\nShunchaki linkni qo'y 👇")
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
