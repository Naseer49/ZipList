# PlaylistZip

## Install once
1. Python 3.10 or newer: https://python.org (on Windows, tick "Add to PATH")
2. FFmpeg: `winget install ffmpeg` (Windows), `brew install ffmpeg` (Mac), `sudo apt install ffmpeg` (Linux)
3. Deno, which yt-dlp needs for YouTube: `winget install DenoLand.Deno`, `brew install deno`, or see https://deno.com
4. In this folder: `pip install -r requirements.txt`

## Run
`python app.py`, then open http://127.0.0.1:5000

Paste a YouTube playlist link and choose MP4 video (up to 720p or up to 1080p) or MP3 audio.
The app includes up to the first 150 available playlist videos in one ZIP file.

## If downloads stop working
YouTube changes often. Update with `pip install -U "yt-dlp[default]"`.

## Notes
Runs on your own computer. Don't put it on the public internet: it has no login or limits,
and downloading from YouTube can break its Terms of Service.
Zips stay in your system temp folder (`playlistzip-...`) until you delete them.
