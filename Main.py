import requests, time, threading, os, tempfile
from http.server import HTTPServer, BaseHTTPRequestHandler
import yt_dlp

TOKEN = os.environ["BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}"

def send(chat, text):
    requests.post(f"{API}/sendMessage", timeout=20, json={"chat_id": chat, "text": text})

def yozmoqda(chat, action="typing"):
    try:
        requests.post(f"{API}/sendChatAction", timeout=10, json={"chat_id": chat, "action": action})
    except Exception:
        pass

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
            yol = ydl.prepare_filename(info)
            if not os.path.exists(yol):
                fayllar = os.listdir(papka)
                if not fayllar:
                    raise Exception("Fayl topilmadi")
                yol = os.path.join(papka, fayllar[0])
        hajm = os.path.getsize(yol) / 1024 / 1024
        if hajm > 49:
            send(chat, f"❌ Video juda katta: {hajm:.0f} MB\nTelegram bot 50 MB dan katta yubora olmaydi.")
            return
        sarlavha = (info.get("title") or "")[:200]
        with open(yol, "rb") as f:
            r = requests.post(f"{API}/sendVideo", timeout=180,
                              data={"chat_id": chat, "caption": sarlavha, "supports_streaming": "true"},
                              files={"video": f})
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
            data = requests.get(f"{API}/getUpdates", timeout=40, params={"offset": offset, "timeout": 30}).json()
            for u in data.get("result", []):
                offset = u["update_id"] + 1
                m = u.get("message", {})
                text = (m.get("text") or "").strip()
                chat = m.get("chat", {}).get("id")
                if not chat or not text:
                    continue
                if text == "/start":
                    send(chat, "Salom! Men AstraSaver 📥\n\nMenga havola yubor, videoni tashlab beraman:\n• Instagram Reels\n• TikTok\n• YouTube / Shorts\n\nShunchaki linkni qo'y 👇")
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
