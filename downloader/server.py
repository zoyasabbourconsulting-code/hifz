#!/usr/bin/env python3
"""محمّل الفيديوهات — سيرفر محلي فوق yt-dlp.

شغّله على الموبايل (Termux) أو الكمبيوتر، وافتح الواجهة من المتصفح:
    python server.py            -> http://127.0.0.1:8765
    python server.py --lan      -> متاح لباقي الأجهزة على نفس الواي فاي
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urlparse

try:
    import yt_dlp
except ImportError:
    sys.exit("yt-dlp مش متسطب. نفّذ:  pip install -U yt-dlp")

HERE = Path(__file__).resolve().parent
DATA_FILE = HERE / "data.json"
HAS_FFMPEG = shutil.which("ffmpeg") is not None
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}  # بيتوسّع مع --lan


def default_download_dir() -> str:
    # Termux بعد termux-setup-storage
    for p in ("/sdcard/Download", "/storage/emulated/0/Download"):
        if os.path.isdir(p) and os.access(p, os.W_OK):
            return os.path.join(p, "VideoDownloader")
    return str(Path.home() / "Downloads" / "VideoDownloader")


DEFAULT_SETTINGS = {
    "download_dir": default_download_dir(),
    "fragments": 8,          # عدد الاتصالات لكل ملف
    "max_parallel": 2,       # عدد التنزيلات في نفس الوقت
    "audio_format": "m4a",   # m4a أو mp3 (mp3 يحتاج ffmpeg)
    "default_quality": "best",
}

QUALITIES = {"best": None, "2160": 2160, "1440": 1440, "1080": 1080, "720": 720, "480": 480, "360": 360}

lock = threading.RLock()
jobs: dict = {}
settings = dict(DEFAULT_SETTINGS)
slots = threading.Semaphore(DEFAULT_SETTINGS["max_parallel"])


# ---------------------------------------------------------------- persistence
def load_state():
    global slots
    if DATA_FILE.exists():
        try:
            data = json.loads(DATA_FILE.read_text("utf-8"))
            saved = data.get("settings", {})
            if not saved.get("custom_dir"):  # الفولدر الافتراضي يتحسب من جديد كل مرة
                saved.pop("download_dir", None)
            settings.update(saved)
            for j in data.get("jobs", []):
                if j["status"] not in ("done", "error", "cancelled"):
                    j["status"], j["error"] = "error", "اتقطع لما السيرفر اتقفل — دوس إعادة"
                jobs[j["id"]] = j
        except Exception as e:  # noqa: BLE001
            print("تعذر قراءة data.json:", e)
    slots = threading.Semaphore(int(settings["max_parallel"]))
    # تنضيف ملفات مؤقتة لتنزيلات اتشالت من القائمة
    tmp_root = Path(settings["download_dir"]) / ".tmp"
    if tmp_root.is_dir():
        for d in tmp_root.iterdir():
            if d.name not in jobs:
                shutil.rmtree(d, ignore_errors=True)


def save_state():
    with lock:
        data = {"settings": settings, "jobs": [public(j) for j in jobs.values()]}
    tmp = DATA_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(DATA_FILE)


def public(job):
    return {k: v for k, v in job.items() if not k.startswith("_")}


# ---------------------------------------------------------------- yt-dlp
class Cancelled(Exception):
    pass


def build_format(mode, quality):
    h = QUALITIES.get(str(quality))
    if mode == "audio":
        return "ba[ext=m4a]/ba/b"
    lim = f"[height<={h}]" if h else ""
    if HAS_FFMPEG:
        return f"bv*{lim}[ext=mp4]+ba[ext=m4a]/bv*{lim}+ba/b{lim}/b"
    # بدون ffmpeg: ملف واحد فيه صوت وصورة (جودة أقل غالباً)
    return f"b{lim}[ext=mp4]/b{lim}/b"


class JobLogger:
    """يمسك رسائل الخطأ الحقيقية من yt-dlp عشان تظهر للمستخدم."""
    def __init__(self, job):
        self.job = job

    def debug(self, msg):
        pass

    info = warning = debug

    def error(self, msg):
        self.job["_last_error"] = str(msg).replace("\x1b[0;31mERROR:\x1b[0m ", "").replace("ERROR: ", "")[:400]


def job_tmp(job):
    return os.path.join(settings["download_dir"], ".tmp", job["id"])


def ydl_options(job):
    out = "%(playlist_autonumber&{:03d} - |)s%(title).150B.%(ext)s"
    opts = {
        "format": build_format(job["mode"], job["quality"]),
        "paths": {"home": settings["download_dir"], "temp": job_tmp(job)},
        "outtmpl": out,
        "noplaylist": not job["playlist"],
        "concurrent_fragment_downloads": int(settings["fragments"]),
        "windowsfilenames": True,
        "continuedl": True,
        # لو عملت إعادة لبلايليست، اللي اتحمّل قبل كده ما يتحمّلش تاني
        "download_archive": os.path.join(job_tmp(job), "archive.txt"),
        "retries": 10,
        "fragment_retries": 10,
        "ignoreerrors": "only_download",
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "logger": JobLogger(job),
        "progress_hooks": [lambda d: on_progress(job, d)],
        "postprocessor_hooks": [lambda d: on_post(job, d)],
        "post_hooks": [lambda path: on_file_ready(job, path)],
    }
    if job["mode"] == "video" and HAS_FFMPEG:
        opts["merge_output_format"] = "mp4"
    if job["mode"] == "audio" and HAS_FFMPEG and settings["audio_format"] == "mp3":
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
    return opts


class PlaylistFolder(yt_dlp.postprocessor.PostProcessor):
    """بيحط كل فيديو من البلايليست في فولدر باسم البلايليست."""
    def run(self, info):
        path, pl = info.get("filepath"), info.get("playlist_title")
        if path and pl and info.get("n_entries") and os.path.isfile(path):
            folder = os.path.join(os.path.dirname(path), yt_dlp.utils.sanitize_filename(pl)[:120] or "Playlist")
            os.makedirs(folder, exist_ok=True)
            dest = os.path.join(folder, os.path.basename(path))
            os.replace(path, dest)
            info["filepath"] = dest
        return [], info


def on_progress(job, d):
    if job.get("_cancel"):
        raise Cancelled()
    info = d.get("info_dict") or {}
    with lock:
        if info.get("playlist_title"):
            job["title"], job["current"] = info["playlist_title"], info.get("title")
        else:
            job["title"] = info.get("title") or job["title"]
        if info.get("n_entries"):
            job["playlist_count"] = info["n_entries"]
            job["playlist_index"] = info.get("playlist_autonumber") or info.get("playlist_index")
        if d["status"] == "downloading":
            done = d.get("downloaded_bytes") or 0
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            job.update(status="downloading", downloaded=done, total=total,
                       speed=d.get("speed") or 0, eta=d.get("eta"),
                       percent=round(done * 100 / total, 1) if total else job.get("percent", 0))
        elif d["status"] == "finished":
            job.update(percent=100, speed=0, eta=0)


def on_post(job, d):
    if job.get("_cancel"):
        raise Cancelled()
    with lock:
        if d["status"] == "started":
            job["status"] = "processing"


def on_file_ready(job, path):
    """yt-dlp بينادي دي بعد ما الملف النهائي يتحط في مكانه."""
    with lock:
        if path and path not in job["files"]:
            job["files"].append(path)
            job["completed"] = len(job["files"])


def run_job(job_id, gen):
    job = jobs[job_id]
    with slots:
        if job.get("_cancel") or job.get("_gen") != gen:
            return  # اتلغى، أو اتعمله إعادة وفيه تشغيلة أحدث
        with lock:
            job.update(status="starting", error=None, started=time.time())
        try:
            os.makedirs(settings["download_dir"], exist_ok=True)
            os.makedirs(job_tmp(job), exist_ok=True)
            with yt_dlp.YoutubeDL(ydl_options(job)) as ydl:
                ydl.add_post_processor(PlaylistFolder(), when="after_move")
                rc = ydl.download([job["url"]])
            if job.get("_cancel"):  # yt-dlp بيبلع استثناء الإلغاء أحياناً
                raise Cancelled()
            with lock:
                if job["files"] and not rc:
                    job["status"] = "done"
                elif job["files"]:  # بلايليست اتحمّل جزء منها
                    total = job.get("playlist_count") or "?"
                    job.update(status="error", error=f"اتحمّل {len(job['files'])} من {total} — دوس ↻ إعادة عشان يكمّل "
                               f"الباقي بس. آخر خطأ: {job.get('_last_error', '')}")
                else:
                    job.update(status="error", error=job.get("_last_error")
                               or "مفيش ملف اتحمّل — اللينك ممكن يكون خاص أو محتاج تسجيل دخول")
        except Cancelled:
            with lock:
                job.update(status="cancelled", speed=0)
        except Exception as e:  # noqa: BLE001
            msg = str(e).replace("\x1b[0;31mERROR:\x1b[0m ", "").replace("ERROR: ", "")
            with lock:
                job.update(status="cancelled" if job.get("_cancel") else "error", error=msg[:400], speed=0)
        finally:
            with lock:
                job["finished"] = time.time()
            if job["status"] == "done":  # الملغي/الفاشل يفضل عشان الاستكمال
                shutil.rmtree(job_tmp(job), ignore_errors=True)
            save_state()


def launch(job):
    job["_gen"] = job.get("_gen", 0) + 1
    t = threading.Thread(target=run_job, args=(job["id"], job["_gen"]), daemon=True)
    t.start()
    return t


def start_job(url, mode="video", quality=None, playlist=True):
    job = {
        "id": uuid.uuid4().hex[:10], "url": url, "mode": mode if mode in ("video", "audio") else "video",
        "quality": str(quality or settings["default_quality"]), "playlist": bool(playlist),
        "title": url, "status": "queued", "percent": 0, "downloaded": 0, "total": 0, "speed": 0,
        "eta": None, "files": [], "completed": 0, "playlist_count": None, "playlist_index": None,
        "error": None, "created": time.time(),
    }
    with lock:
        jobs[job["id"]] = job
    job["_thread"] = launch(job)
    return job


def probe(url, playlist=True):
    opts = {"quiet": True, "no_warnings": True, "skip_download": True,
            "extract_flat": "in_playlist", "noplaylist": not playlist}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    entries = info.get("entries")
    thumb = info.get("thumbnail") or ((info.get("thumbnails") or [{}])[-1].get("url"))
    return {
        "title": info.get("title"), "uploader": info.get("uploader") or info.get("channel"),
        "duration": info.get("duration"), "thumbnail": thumb, "site": info.get("extractor_key"),
        "is_playlist": entries is not None, "count": len(list(entries)) if entries is not None else 1,
        "heights": sorted({f["height"] for f in info.get("formats") or [] if f.get("height")}, reverse=True),
    }


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "VideoDownloader/1.0"

    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def trusted(self):
        """يمنع أي موقع تاني مفتوح في المتصفح إنه يبعت أوامر للبرنامج."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        if host not in ALLOWED_HOSTS:
            return False
        if self.command == "POST":
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if ctype != "application/json":  # بيجبر المتصفح يعمل فحص CORS، واحنا مش بنسمح بيه
                return False
            origin = self.headers.get("Origin")
            if origin and urlparse(origin).hostname not in ALLOWED_HOSTS:
                return False
        return True

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def do_GET(self):
        if not self.trusted():
            return self.send_error(403)
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            data = (HERE / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        elif path == "/api/jobs":
            with lock:
                lst = sorted((public(j) for j in jobs.values()), key=lambda j: -j["created"])
            active = [j for j in lst if j["status"] in ("downloading", "processing", "starting")]
            self.send_json({"jobs": lst, "speed": sum(j["speed"] or 0 for j in active),
                            "active": len(active), "done": sum(j["status"] == "done" for j in lst)})
        elif path == "/api/settings":
            self.send_json({**settings, "ffmpeg": HAS_FFMPEG, "engine": yt_dlp.version.__version__})
        elif path.startswith("/files/"):
            self.serve_file(path)
        else:
            self.send_error(404)

    def serve_file(self, path):
        try:
            _, _, job_id, idx = path.split("/", 3)
            fp = Path(jobs[job_id]["files"][int(idx)])
        except Exception:  # noqa: BLE001
            return self.send_error(404)
        if not fp.is_file():
            return self.send_error(404, "الملف اتمسح أو اتنقل")
        size = fp.stat().st_size
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(size))
        self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(fp.name)}")
        self.end_headers()
        try:
            with fp.open("rb") as f:
                shutil.copyfileobj(f, self.wfile, 1024 * 1024)
        except (BrokenPipeError, ConnectionResetError):
            pass  # المستخدم قفل التحميل من المتصفح

    def do_POST(self):
        if not self.trusted():
            return self.send_error(403)
        path = urlparse(self.path).path
        try:
            data = self.body()
        except Exception:  # noqa: BLE001
            return self.send_json({"error": "JSON غلط"}, 400)
        if not isinstance(data, dict):
            return self.send_json({"error": "JSON غلط"}, 400)
        if path == "/api/info":
            try:
                self.send_json(probe(str(data.get("url", "")).strip(), data.get("playlist", True)))
            except Exception as e:  # noqa: BLE001
                self.send_json({"error": str(e).replace("ERROR: ", "")[:400]}, 400)
        elif path == "/api/download":
            urls = [u.strip() for u in str(data.get("url", "")).split() if u.strip()]
            if not urls:
                return self.send_json({"error": "حط لينك الأول"}, 400)
            made = [public(start_job(u, data.get("mode", "video"), data.get("quality"), data.get("playlist", True)))
                    for u in urls]
            save_state()
            self.send_json({"jobs": made})
        elif path.startswith("/api/jobs/"):
            self.job_action(path.split("/")[3:], data)
        elif path == "/api/clear":
            with lock:
                for k in [k for k, j in jobs.items() if j["status"] in ("done", "error", "cancelled")]:
                    del jobs[k]
            save_state()
            self.send_json({"ok": True})
        elif path == "/api/settings":
            try:
                self.update_settings(data)
            except (TypeError, ValueError):
                self.send_json({"error": "قيمة غلط في الإعدادات"}, 400)
        elif path == "/api/update-engine":
            r = subprocess.run([sys.executable, "-m", "pip", "install", "-U", "yt-dlp"],
                               capture_output=True, text=True)
            busy = any(j["status"] in ("queued", "starting", "downloading", "processing") for j in jobs.values())
            restart = r.returncode == 0 and not busy
            self.send_json({"ok": r.returncode == 0, "log": (r.stdout + r.stderr)[-1500:],
                            "note": "البرنامج بيعيد تشغيل نفسه بالنسخة الجديدة..." if restart
                            else "النسخة الجديدة هتشتغل بعد ما التنزيلات الحالية تخلص وتعيد تشغيل البرنامج"})
            if restart:
                threading.Timer(1.0, restart_self).start()
        else:
            self.send_error(404)

    def job_action(self, parts, data):
        if len(parts) != 2 or parts[0] not in jobs:
            return self.send_json({"error": "مش موجود"}, 404)
        jid, action = parts
        job = jobs[jid]
        if action == "cancel":
            job["_cancel"] = True
            if job["status"] == "queued":
                job["status"] = "cancelled"
        elif action == "retry":
            if job["status"] in ("downloading", "processing", "starting", "queued"):
                return self.send_json({"error": "لسه شغال"}, 409)
            job.update(_cancel=False, status="queued", error=None, percent=0, speed=0)
            launch(job)
        elif action == "remove":
            job["_cancel"] = True
            with lock:
                jobs.pop(jid, None)
            save_state()
        self.send_json({"ok": True})

    def update_settings(self, data):
        global slots
        with lock:
            if "download_dir" in data and str(data["download_dir"]).strip():
                d = os.path.expanduser(str(data["download_dir"]).strip())
                try:
                    os.makedirs(d, exist_ok=True)
                except OSError as e:
                    return self.send_json({"error": f"مش قادر أعمل الفولدر: {e}"}, 400)
                settings["download_dir"], settings["custom_dir"] = d, True
            if "fragments" in data:
                settings["fragments"] = max(1, min(32, int(data["fragments"])))
            if "max_parallel" in data:
                settings["max_parallel"] = max(1, min(6, int(data["max_parallel"])))
                slots = threading.Semaphore(settings["max_parallel"])
            if data.get("audio_format") in ("m4a", "mp3"):
                settings["audio_format"] = data["audio_format"]
            if str(data.get("default_quality")) in QUALITIES:
                settings["default_quality"] = str(data["default_quality"])
        save_state()
        self.send_json({**settings, "ffmpeg": HAS_FFMPEG, "engine": yt_dlp.version.__version__})


def lan_names():
    import socket
    names = {socket.gethostname()}
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        names.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        names.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    return names


def restart_self():
    save_state()
    os.execv(sys.executable, [sys.executable] + sys.argv)


def main():
    ap = argparse.ArgumentParser(description="محمّل الفيديوهات")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--lan", action="store_true", help="افتحه لباقي الأجهزة على نفس الشبكة")
    ap.add_argument("url", nargs="?", help="لو اديته لينك هنا يحمّله ويقفل (من غير واجهة)")
    a = ap.parse_args()
    load_state()

    if a.url:  # وضع سطر الأوامر
        job = start_job(a.url)
        while job["status"] not in ("done", "error", "cancelled"):
            if job["status"] == "downloading":
                print(f"\r{job['percent']:5.1f}%  {(job['speed'] or 0)/1e6:6.2f} MB/s  {job['title'][:50]}", end="", flush=True)
            time.sleep(0.5)
        job["_thread"].join()
        print("\n" + ("✔ اتحمّل في: " + settings["download_dir"] if job["status"] == "done" else "✘ " + str(job["error"])))
        return

    host = "0.0.0.0" if a.lan else "127.0.0.1"
    if a.lan:
        ALLOWED_HOSTS.update(lan_names())
    ThreadingHTTPServer.allow_reuse_address = True
    srv = ThreadingHTTPServer((host, a.port), Handler)
    print(f"✔ المحمّل شغال:  http://127.0.0.1:{a.port}")
    if a.lan:
        print("   من جهاز تاني افتح: " + "  أو  ".join(f"http://{n}:{a.port}" for n in sorted(lan_names()) if n.count(".") == 3))
    print(f"   الملفات بتتحفظ في: {settings['download_dir']}")
    print(f"   ffmpeg: {'موجود ✔' if HAS_FFMPEG else 'مش موجود — الجودات العالية هتبقى محدودة'}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        save_state()


if __name__ == "__main__":
    main()
