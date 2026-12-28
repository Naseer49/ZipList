import os, shutil, tempfile, threading, uuid, zipfile
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from flask import Flask, abort, jsonify, render_template, request, send_file
import yt_dlp

app = Flask(__name__)
jobs = {}
ROOT = Path(tempfile.mkdtemp(prefix="playlistzip-"))


def playlist_url(raw):
    """Return a clean playlist URL, or None if the link isn't a YouTube playlist."""
    u = urlparse(raw.strip())
    ids = parse_qs(u.query).get("list")
    if u.hostname not in {"youtube.com", "www.youtube.com", "m.youtube.com",
                          "music.youtube.com", "youtu.be"} or not ids:
        return None
    return "https://www.youtube.com/playlist?list=" + ids[0]


def prepare_tool_path():
    """Find winget-installed tools even when this process predates the install."""
    if os.name != "nt":
        return
    package_root = Path.home() / "AppData/Local/Microsoft/WinGet/Packages"
    candidates = []
    for pattern in ("Gyan.FFmpeg.Shared_*/ffmpeg-*/bin", "DenoLand.Deno_*"):
        candidates.extend(str(p) for p in package_root.glob(pattern) if p.is_dir())
    os.environ["PATH"] = os.pathsep.join(candidates + [os.environ.get("PATH", "")])


def run(job_id, url, kind, quality):
    job, folder = jobs[job_id], ROOT / job_id
    files = folder / "files"
    files.mkdir(parents=True)

    def progress(d):
        info = d.get("info_dict", {})
        index, total = info.get("playlist_index"), info.get("n_entries")
        if index and total:
            job["message"] = f"Downloading video {index} of {total}: {info.get('title', '')}"
            job["percent"] = int((index - 1) / total * 95)

    opts = {
        "outtmpl": str(files / "%(playlist_index)03d - %(title).100B.%(ext)s"),
        "progress_hooks": [progress],
        "ignoreerrors": True,  # skip private or deleted videos
        "windowsfilenames": True,
        "quiet": True,
        "playlistend": 150,
        "noplaylist": False,
    }
    if kind == "mp3":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}]
    else:
        height = 180 if quality == "180" else 720
        opts["format"] = (
            f"bv*[height<={height}][ext=mp4]+ba[ext=m4a]/"
            f"b[height<={height}][ext=mp4]/b[height<={height}]"
        )
        opts["merge_output_format"] = "mp4"

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])
        done = sorted(p for p in files.iterdir()
                      if p.suffix not in {".part", ".ytdl"})
        if not done:
            raise RuntimeError("No videos could be downloaded. Check that the playlist is "
                               "public and see the terminal for details.")
        job.update(message="Creating the zip file", percent=97)
        with zipfile.ZipFile(folder / "playlist.zip", "w", zipfile.ZIP_STORED) as z:
            for p in done:
                z.write(p, p.name)
        job.update(state="done", percent=100, message=f"Ready. {len(done)} files in the zip.")
    except Exception as e:
        job.update(state="error", message=str(e))
    finally:
        shutil.rmtree(files, ignore_errors=True)


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/start")
def start():
    data = request.get_json(silent=True) or {}
    url = playlist_url(data.get("url", ""))
    kind = data.get("kind", "mp4")
    quality = str(data.get("quality", "720"))
    if not url:
        return jsonify(error="Paste a YouTube playlist link that contains list=..."), 400
    if kind not in {"mp4", "mp3"}:
        return jsonify(error="Choose MP4 video or MP3 audio."), 400
    if quality not in {"720", "1080"}:
        return jsonify(error="Choose 720p or 1080p video quality."), 400
    prepare_tool_path()
    if not shutil.which("ffmpeg"):
        return jsonify(error="FFmpeg could not be found. Restart the app after installing FFmpeg."), 500
    job_id = uuid.uuid4().hex
    jobs[job_id] = {"state": "working", "percent": 0, "message": "Reading the playlist"}
    threading.Thread(target=run, args=(job_id, url, kind, quality), daemon=True).start()
    return jsonify(id=job_id)


@app.get("/status/<job_id>")
def status(job_id):
    return jsonify(jobs.get(job_id) or abort(404))


@app.get("/zip/<job_id>")
def get_zip(job_id):
    if jobs.get(job_id, {}).get("state") != "done":
        abort(404)
    return send_file(ROOT / job_id / "playlist.zip", as_attachment=True)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
