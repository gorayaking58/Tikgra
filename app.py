import os, re, shutil, tempfile
from urllib.parse import urlparse
from flask import Flask, request, jsonify, send_file, send_from_directory
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import yt_dlp

app = Flask(__name__, static_folder="static")
limiter = Limiter(get_remote_address, app=app, default_limits=["200 per day"])

ALLOWED = ("tiktok.com", "vm.tiktok.com", "vt.tiktok.com")
MAX_SECONDS = 600  # 10 min se lambi video nahi

def valid(url):
    try:
        h = (urlparse(url).hostname or "").lower()
    except Exception:
        return False
    return url.startswith("https://") and any(h == d or h.endswith("." + d) for d in ALLOWED)

@app.get("/")
def home():
    return send_from_directory("static", "index.html")

@app.post("/api/download")
@limiter.limit("5 per minute")
def download():
    data = request.get_json(silent=True) or {}
    url, mode = (data.get("url") or "").strip(), data.get("mode", "video")
    if not valid(url):
        return jsonify(error="Sahi TikTok link daalein (https://...)"), 400

    tmp = tempfile.mkdtemp()
    opts = {"outtmpl": os.path.join(tmp, "%(id)s.%(ext)s"), "quiet": True,
            "noplaylist": True, "max_filesize": 150 * 1024 * 1024}
    if mode == "audio":
        opts.update(format="bestaudio/best", postprocessors=[
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}])
    else:
        opts.update(format="best[ext=mp4]/best")
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(url, download=False)
            if (info.get("duration") or 0) > MAX_SECONDS:
                shutil.rmtree(tmp, ignore_errors=True)
                return jsonify(error="Video bohat lambi hai"), 400
            y.download([url])
        f = os.path.join(tmp, os.listdir(tmp)[0])
        resp = send_file(f, as_attachment=True,
                         download_name=f"tikgrab_{info['id']}{os.path.splitext(f)[1]}")
        resp.call_on_close(lambda: shutil.rmtree(tmp, ignore_errors=True))
        return resp
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        return jsonify(error="Download nahi ho saka. Link check karein ya baad mein try karein."), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
