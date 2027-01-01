import requests, time, threading, os, tempfile, subprocess, uuid, json, re
from http.server import HTTPServer, BaseHTTPRequestHandler
import yt_dlp
import imageio_ffmpeg

TOKEN = os.environ["BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}"
havolalar = {}
qoshiq_kesh = {}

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
    fayllar = [f for f in os.listdir(papka) if not f.endswith(".part")]
    if not fayllar:
        raise Exception("Fayl topilmadi")
    return os.path.join(papka, fayllar[0])

def asos_sozlama(papka, nom):
    return {"outtmpl": f"{papka}/{nom}.%(ext)s", "noplaylist": True, "quiet": True,
            "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
            "socket_timeout": 20, "retries": 2, "fragment_retries": 2}

def audio_yubor(chat, yol, sarlavha):
    with tempfile.TemporaryDirectory() as papka:
        chiqish = os.path.join(papka, "musiqa.m4a")
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", yol,
                        "-vn", "-codec:a", "aac", "-b:a", "192k", chiqish],
                       check=True, capture_output=True, text=True)
        with open(chiqish, "rb") as f:
            r = requests.post(f"{API}/sendAudio", timeout=180,
                              data={"chat_id": chat, "title": sarlavha[:100], "performer": "AstraSaver"},
                              files={"audio": ("musiqa.m4a", f, "audio/mp4")})
        javob = r.json()
        if javob.get("ok"):
            return javob["result"]["audio"]["file_id"]
        print(r.text)
        with open(chiqish, "rb") as f:
            requests.post(f"{API}/sendDocument", timeout=180, data={"chat_id": chat},
                          files={"document": ("musiqa.m4a", f, "audio/mp4")})

def video_yukla(url, papka):
    if "youtube." in url or "youtu.be" in url:
        urinishlar = [{"extractor_args": {"youtube": {"player_client": [m]}}}
                      for m in ["android_vr", "web_embedded", "mweb", "ios", "tv"]] + [{}]
    else:
        urinishlar = [{}, {"format": "best"}, {"format": "worst[ext=mp4]/worst"}]
    xato = None
    for i, qoshimcha in enumerate(urinishlar):
        try:
            ichki = os.path.join(papka, str(i)); os.makedirs(ichki)
            sozlama = asos_sozlama(ichki, "video")
            sozlama.update({"format": "best[ext=mp4][vcodec^=avc1][height<=720]/best[ext=mp4][height<=720]/best[height<=720]/best",
                            "merge_output_format": "mp4"})
            sozlama.update(qoshimcha)
            with yt_dlp.YoutubeDL(sozlama) as ydl:
                info = ydl.extract_info(url, download=True)
                if info and info.get("entries"):
                    entries = [e for e in info["entries"] if e]
                    if not entries:
                        raise Exception("Topilmadi")
                    info = entries[0]
                yol = fayl_top(ichki, ydl, info)
            tayyor = os.path.join(ichki, "tayyor.mp4")
            natija = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", yol,
                                     "-c", "copy", "-movflags", "+faststart", tayyor],
                                    capture_output=True)
            if natija.returncode == 0 and os.path.exists(tayyor) and os.path.getsize(tayyor) > 0:
                yol = tayyor
            return info, yol
        except Exception as e:
            print(i, e); xato = e; time.sleep(2)
    raise xato or Exception("Yuklab bo'lmadi")


def piped_yukla(url, papka):
    m = re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{11})", url)
    if not m:
        raise Exception("Video ID topilmadi")
    vid = m.group(1)
    instansiyalar = ["https://pipedapi.kavin.rocks", "https://pipedapi.adminforge.de",
                     "https://api.piped.yt", "https://pipedapi.leptons.xyz",
                     "https://piped-api.garudalinux.org"]
    xato = None
    for baza in instansiyalar:
        try:
            r = requests.get(f"{baza}/streams/{vid}", timeout=20)
            data = r.json()
            videolar = [v for v in data.get("videoStreams", [])
                        if v.get("url") and (v.get("height") or 0) <= 720]
            audiolar = [a for a in data.get("audioStreams", []) if a.get("url")]
            if not videolar:
                raise Exception("Stream topilmadi")
            video = max(videolar, key=lambda v: v.get("height") or 0)
            v_yol = os.path.join(papka, "piped_video")
            with requests.get(video["url"], timeout=120, stream=True) as javob:
                javob.raise_for_status()
                with open(v_yol, "wb") as f:
                    for bolak in javob.iter_content(1024 * 256):
                        f.write(bolak)
            tayyor = os.path.join(papka, "tayyor.mp4")
            if audiolar and video.get("videoOnly"):
                audio = max(audiolar, key=lambda a: a.get("bitrate") or 0)
                a_yol = os.path.join(papka, "piped_audio")
                with requests.get(audio["url"], timeout=120, stream=True) as javob:
                    javob.raise_for_status()
                    with open(a_yol, "wb") as f:
                        for bolak in javob.iter_content(1024 * 256):
                            f.write(bolak)
                subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", v_yol, "-i", a_yol,
                                "-c", "copy", "-movflags", "+faststart", tayyor],
                               check=True, capture_output=True)
            else:
                subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", v_yol,
                                "-c", "copy", "-movflags", "+faststart", tayyor],
                               check=True, capture_output=True)
            info = {"title": data.get("title"), "duration": data.get("duration"),
                    "width": video.get("width"), "height": video.get("height")}
            return info, tayyor
        except Exception as e:
            print(baza, e); xato = e
    raise xato or Exception("Piped ishlamadi")


def yukla(chat, url):
    send(chat, "⏳ Yuklanyapti, kutib tur...")
    yozmoqda(chat, "upload_video")
    with tempfile.TemporaryDirectory() as papka:
        info, yol = video_yukla(url, papka)
        if os.path.getsize(yol) / 1024 / 1024 > 49:
            send(chat, "❌ Video juda katta, Telegram bot 50 MB dan katta yubora olmaydi.")
            return
        kalit = uuid.uuid4().hex[:12]
        havolalar[kalit] = {"url": url, "track": info.get("track"),
                            "artist": info.get("artist") or info.get("creator")}
        tugma = {"inline_keyboard": [
            [{"text": "🎵 Videodagi musiqa", "callback_data": f"mp3:{kalit}"}],
            [{"text": "🔎 To'liq musiqani top", "callback_data": f"toliq:{kalit}"}]]}
        sarlavha = (info.get("title") or "")[:200]
        with open(yol, "rb") as f:
            r = requests.post(f"{API}/sendVideo", timeout=180,
                              data={"chat_id": chat, "caption": sarlavha, "supports_streaming": "true", "duration": int(info.get("duration") or 0),
                                    "reply_markup": json.dumps(tugma)}, files={"video": f})
        if not r.json().get("ok"):
            print(r.text)
            with open(yol, "rb") as f:
                requests.post(f"{API}/sendDocument", timeout=180,
                              data={"chat_id": chat, "caption": sarlavha,
                                    "reply_markup": json.dumps(tugma)}, files={"document": f})
        if not havolalar[kalit]["track"]:
            # foydalanuvchi tugmani bosguncha fonda tanib qo'yamiz
            namuna = f"/tmp/{kalit}.mp3"
            davomiylik = info.get("duration") or 30
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y",
                            "-ss", str(max(0, davomiylik // 2 - 6)), "-t", "12",
                            "-i", yol, "-vn", namuna], capture_output=True)
            def fonda():
                try:
                    artist, track = namuna_tani(namuna)
                    if track:
                        havolalar[kalit].update({"artist": artist, "track": track})
                except Exception as e:
                    print(e)
                finally:
                    if os.path.exists(namuna):
                        os.remove(namuna)
            threading.Thread(target=fonda, daemon=True).start()

def mp3_qil(chat, url):
    send(chat, "🎵 Musiqasi ajratilyapti...")
    yozmoqda(chat, "upload_voice")
    with tempfile.TemporaryDirectory() as papka:
        sozlama = asos_sozlama(papka, "audio")
        sozlama["format"] = "best[filesize<48M]/best"
        with yt_dlp.YoutubeDL(sozlama) as ydl:
            info = ydl.extract_info(url, download=True)
            yol = fayl_top(papka, ydl, info)
        audio_yubor(chat, yol, info.get("title") or "AstraSaver")

def qoshiq_yukla(chat, sorov):
    if sorov.lower() in qoshiq_kesh:
        requests.post(f"{API}/sendAudio", timeout=60,
                      json={"chat_id": chat, "audio": qoshiq_kesh[sorov.lower()]})
        return
    send(chat, f"🔎 Qidirilyapti: {sorov}")
    yozmoqda(chat, "upload_voice")
    # YouTube ba'zan Renderni bloklaydi: har xil mijoz bilan, keyin SoundCloud dan urinamiz
    variantlar = [sorov, sorov.replace(" - ", " ")]
    if " - " in sorov:
        variantlar.append(sorov.split(" - ", 1)[1])
    urinishlar = []
    for v in variantlar:
        urinishlar.append(("ytsearch1:" + v, {"extractor_args": {"youtube": {"player_client": ["android_vr"]}}}))
        urinishlar.append(("scsearch1:" + v, {}))
    urinishlar.append(("ytsearch1:" + sorov, {"extractor_args": {"youtube": {"player_client": ["ios"]}}}))
    urinishlar.append(("ytsearch1:" + sorov, {"extractor_args": {"youtube": {"player_client": ["tv"]}}}))
    xato = None
    for prefiks, qoshimcha in urinishlar:
        try:
            with tempfile.TemporaryDirectory() as papka:
                sozlama = asos_sozlama(papka, "qoshiq")
                sozlama.update({"format": "bestaudio[ext=m4a]/bestaudio/best",
                                "ignoreerrors": True})
                sozlama.update(qoshimcha)
                with yt_dlp.YoutubeDL(sozlama) as ydl:
                    info = ydl.extract_info(prefiks, download=True)
                    if info and info.get("entries"):
                        entries = [e for e in info["entries"] if e]
                        if not entries:
                            raise Exception("Topilmadi")
                        info = entries[0]
                    yol = fayl_top(papka, ydl, info)
                file_id = audio_yubor(chat, yol, info.get("title") or sorov)
                if file_id:
                    qoshiq_kesh[sorov.lower()] = file_id
                return
        except Exception as e:
            print(prefiks, qoshimcha, e)
            xato = e
    raise xato or Exception("Topilmadi")

def namuna_tani(namuna):
    import asyncio
    from shazamio import Shazam
    bin_papka = "/tmp/bin"
    os.makedirs(bin_papka, exist_ok=True)
    havola = os.path.join(bin_papka, "ffmpeg")
    if not os.path.exists(havola):
        os.symlink(imageio_ffmpeg.get_ffmpeg_exe(), havola)
    os.environ["PATH"] = bin_papka + ":" + os.environ.get("PATH", "")
    natija = asyncio.run(Shazam().recognize(namuna))
    track = (natija or {}).get("track") or {}
    if track.get("title"):
        return track.get("subtitle"), track["title"]
    return None, None

def tani(url):
    with tempfile.TemporaryDirectory() as papka:
        sozlama = asos_sozlama(papka, "audio")
        sozlama["format"] = "best[filesize<48M]/best"
        with yt_dlp.YoutubeDL(sozlama) as ydl:
            info = ydl.extract_info(url, download=True)
            yol = fayl_top(papka, ydl, info)
        namuna = os.path.join(papka, "namuna.mp3")
        davomiylik = info.get("duration") or 30
        boshlanish = max(0, davomiylik // 2 - 6)
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-ss", str(boshlanish),
                        "-t", "12", "-i", yol, "-vn", namuna],
                       check=True, capture_output=True, text=True)
        return namuna_tani(namuna)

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
    qoshiq_yukla(chat, sorov)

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
                        send(chat, f"❌ Bo'lmadi.\n{str(e)[:300]}")
                    continue
                m = u.get("message", {})
                text = (m.get("text") or m.get("caption") or "").strip()
                chat = m.get("chat", {}).get("id")
                if not chat or not text:
                    continue
                if text.startswith("/start"):
                    send(chat, "Salom! Men AstraSaver 📥\n\nMenga havola yubor, videoni tashlab beraman:\n• Instagram Reels\n• TikTok\n• YouTube / Shorts\n\nVideo ostidagi tugmalar: 🎵 videodagi musiqa, 🔎 to'liq qo'shiq.\nQo'shiq nomini yozsang ham topib beraman.\n\nShunchaki linkni qo'y 👇")
                elif re.search(r"https?://\S+", text):
                    try:
                        yukla(chat, re.search(r"https?://\S+", text).group(0))
                    except Exception as e:
                        print(e)
                        send(chat, f"❌ Yuklab bo'lmadi.\n{str(e)[:250]}")
                elif len(text) > 80 or "\n" in text:
                    send(chat, "Menga video havolasini yoki qo'shiq nomini yubor 👇")
                else:
                    try:
                        qoshiq_yukla(chat, text)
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
