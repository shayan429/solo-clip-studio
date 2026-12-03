"""Record a live stream (Twitch or a YouTube live link) in 10-minute 1080p pieces with ffmpeg stream copy (almost
no CPU) and keep waiting for the channel when it goes offline. Runs natively on Windows: no Docker, no Streamlink
(its crypto library is blocked by Windows Application Control here); stream_url.py finds the playlist.
    python -u record_live.py <url> <out dir>"""
import subprocess
import sys
import time
from pathlib import Path

from stream_url import stream_url

url, out = sys.argv[1], Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
while True:
    inputs = stream_url(url)
    if not inputs:
        print(f"{time.strftime('%H:%M:%S')} {url} not live, checking again in 60 s", flush=True)
        time.sleep(60)
        continue
    print(f"{time.strftime('%H:%M:%S')} recording {url} ({len(inputs)} input(s))", flush=True)
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "warning"]
    if len(inputs) == 2:
        cmd += ["-copyts"]  # video + audio playlists keep their own (shared) clock: lips stay in sync
    for u in inputs:
        cmd += ["-reconnect", "1", "-reconnect_streamed", "1", "-i", u]
    cmd += ["-map", "0:v:0", "-map", f"{len(inputs) - 1}:a:0", "-c", "copy", "-f", "segment", "-segment_time", "600",
            "-reset_timestamps", "1", "-strftime", "1", str(out / "piece_%Y%m%d_%H%M%S.mp4")]
    with open(out / "ffmpeg.log", "a") as log:
        proc, seen, changed = subprocess.Popen(cmd, stderr=log), None, time.time()
        while proc.poll() is None:  # watchdog: a network glitch can leave ffmpeg hung with no new data (19 Nov)
            time.sleep(30)
            pieces = sorted(out.glob("piece_*.mp4"))  # names are timestamps: the last one is being written
            now = None
            if pieces:
                with open(pieces[-1], "rb") as f:  # size from an open handle (the directory entry lags on Windows)
                    now = (pieces[-1].name, f.seek(0, 2))
            if now != seen:
                seen, changed = now, time.time()
            elif time.time() - changed > 120:
                print(f"{time.strftime('%H:%M:%S')} no new data for 2 min, restarting ffmpeg", flush=True)
                proc.kill()
                proc.wait()
    print(f"{time.strftime('%H:%M:%S')} stream ended or the playlist expired, reconnecting", flush=True)
    time.sleep(5)
