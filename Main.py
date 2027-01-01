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
        havolalar[kalit] = {"url": url, "track": info.get("track"), "artist": info.get("artist") or info.get("creator")}
        tugma = {"inline_keyboard": [
            [{"text": "🎵 Videodagi musiqa", "callback_data": f"mp3:{kalit}"}],
            [{"text": "🔎 To'liq musiqani top", "callback_data": f"toliq:{kalit}"}],
        ]}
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

def qoshiq_yukla(chat, sorov):
    send(chat, f"🔎 Qidirilyapti: {sorov}")
    yozmoqda(chat, "upload_voice")
    with tempfile.TemporaryDirectory() as papka:
        sozlama = {
            "outtmpl": f"{papka}/qoshiq.%(ext)s",
            "format": "bestaudio[ext=m4a]/bestaudio/best",
            "noplaylist": True,
            "quiet": True,
            "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
            "default_search": "ytsearch1",
        }
        with yt_dlp.YoutubeDL(sozlama) as ydl:
            info = ydl.extract_info(sorov, download=True)
            if info.get("entries"):
                info = info["entries"][0]
            yol = fayl_top(papka, ydl, info)
        chiqish = os.path.join(papka, "toliq.m4a")
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", yol,
                        "-vn", "-codec:a", "aac", "-b:a", "192k", chiqish],
                       check=True, capture_output=True, text=True)
        sarlavha = (info.get("title") or sorov)[:100]
        with open(chiqish, "rb") as f:
            r = requests.post(f"{API}/sendAudio", timeout=180,
                              data={"chat_id": chat, "title": sarlavha, "performer": "AstraSaver"},
                              files={"audio": ("toliq.m4a", f, "audio/mp4")})
        if not r.json().get("ok"):
            print(r.text)
            with open(chiqish, "rb") as f:
                requests.post(f"{API}/sendDocument", timeout=180, data={"chat_id": chat},
                              files={"document": ("toliq.m4a", f, "audio/mp4")})

def tani(url):
    """Shazam kabi: videodagi musiqani eshitib nomini topadi."""
    import asyncio
    from shazamio import Shazam
    # pydub ffmpeg ni PATH dan qidiradi, unga yo'l ko'rsatamiz
    bin_papka = "/tmp/bin"
    os.makedirs(bin_papka, exist_ok=True)
    havola = os.path.join(bin_papka, "ffmpeg")
    if not os.path.exists(havola):
        os.symlink(imageio_ffmpeg.get_ffmpeg_exe(), havola)
    os.environ["PATH"] = bin_papka + ":" + os.environ.get("PATH", "")
    with tempfile.TemporaryDirectory() as papka:
        sozlama = {"outtmpl": f"{papka}/audio.%(ext)s", "format": "best[filesize<48M]/best",
                   "noplaylist": True, "quiet": True,
                   "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe()}
        with yt_dlp.YoutubeDL(sozlama) as ydl:
            info = ydl.extract_info(url, download=True)
            yol = fayl_top(papka, ydl, info)
        namuna = os.path.join(papka, "namuna.mp3")
        # o'rtasidan 12 soniya kesib olamiz, tanishga yetadi
        davomiylik = info.get("duration") or 30
        boshlanish = max(0, davomiylik // 2 - 6)
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-ss", str(boshlanish),
                        "-t", "12", "-i", yol, "-vn", namuna],
                       check=True, capture_output=True, text=True)
        natija = asyncio.run(Shazam().recognize(namuna))
        track = (natija or {}).get("track") or {}
        if track.get("title"):
            return track.get("subtitle"), track["title"]
    return None, None


def toliq_qil(chat, malumot):
    track, artist = malumot.get("track"), malumot.get("artist")
    if not track:
        send(chat, "👂 Nomini bilmayman, eshitib taniyapman...")
        artist, track = tani(malumot["url"])
    if not track:
        send(chat, "😕 Taniy olmadim. Qo'shiq nomini bilsang yozib yubor 👇")
        return
    send(chat, f"🎧 Tanidim: {artist} - {track}" if artist else f"🎧 Tanidim: {track}")
    sorov = f"{artist} - {track}" if artist else track
    qoshiq_yukla(chat, sorov + " official audio")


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
                    amal, _, kalit = (cq.get("data") or "").partition(":")
                    malumot = havolalar.get(kalit)
                    if not malumot:
                        send(chat, "Havola eskiribdi, videoni qayta yubor 🙏")
                        continue
                    try:
                        if amal == "toliq":
                            toliq_qil(chat, malumot)
                        else:
                            mp3_qil(chat, malumot["url"])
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
                    send(chat, "Salom! Men AstraSaver 📥\n\nMenga havola yubor, videoni tashlab beraman:\n• Instagram Reels\n• TikTok\n• YouTube / Shorts\n\nVideo ostidagi tugmalar: 🎵 videodagi musiqa, 🔎 to'liq qo'shiq.\nQo'shiq nomini yozsang ham topib beraman.\n\nShunchaki linkni qo'y 👇")
                elif text.startswith("http"):
                    try:
                        yukla(chat, text.split()[0])
                    except Exception as e:
                        print(e)
                        send(chat, "❌ Yuklab bo'lmadi.\nHavola ochiqmi tekshir, yoki boshqa video bilan urinib ko'r.")
                else:
                    try:
                        qoshiq_yukla(chat, text + " official audio")
                    except Exception as e:
                        print(e)
                        send(chat, f"❌ Qo'shiqni topib bo'lmadi.\n{str(e)[:300]}")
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
