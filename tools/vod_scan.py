"""Find the best minutes of a finished stream (Twitch VOD or YouTube replay) without downloading it in full.

  1. audio only (about 90 MB per hour) for the hours you choose:
       python tools/vod_scan.py scan <url> --from 4:47:00 --to 6:07:00 [--top 20]
     -> out/vod/<id>_scan.md : the loudest windows with a transcript and stream time, best first
  2. only the minutes you picked, in 1080p:
       python tools/vod_scan.py grab <url> 5:10:55-5:12:40 5:14:10-5:16:00
     -> out/vod/<id>_<start>.mp4  (then cut / edit with clipper/mk_live_short.py)

Downloads run in parallel 20-minute pieces (YouTube throttles single connections). If yt-dlp reports YouTube's
"confirm you're not a bot" check, retry once later; never pass browser cookies.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
OUT = Path(__file__).resolve().parents[1] / "out" / "vod"
REACT = ["no way", "oh my god", "oh my gosh", "what the", "holy", "insane", "crazy", "bro look", "are you serious",
         "let's go", "wow", "beautiful", "realistic", "i can't believe", "what just happened"]


def hms(t: float) -> str:
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}"


def sec(s: str) -> float:
    p = [float(x) for x in s.split(":")]
    return sum(v * 60 ** i for i, v in enumerate(reversed(p)))


def vid(url: str) -> str:
    m = re.search(r"(?:videos/|v=|live/|youtu\.be/)([\w-]+)", url)
    return m.group(1) if m else "vod"


def dl(url: str, a: float, b: float, fmt: str, out: Path) -> Path:
    subprocess.run([sys.executable, "-m", "yt_dlp", "-q", "-f", fmt, "--download-sections", f"*{hms(a)}-{hms(b)}",
                    "-o", str(out), url], check=False)
    return out


def scan(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    s0, s1, v = sec(a.frm), sec(a.to), vid(a.url)
    pieces = [(t, min(t + 1200, s1)) for t in np.arange(s0, s1, 1200)]
    fmt = "Audio_Only/bestaudio[ext=m4a]/bestaudio"
    with cf.ThreadPoolExecutor(4) as ex:
        files = list(ex.map(lambda p: (p[0], dl(a.url, p[0], p[1], fmt, OUT / f"{v}_a{int(p[0])}.m4a")), pieces))
    from faster_whisper import WhisperModel
    model = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=4)
    cands = []
    for off, f in files:
        if not f.exists():
            print(f"missing piece at {hms(off)} (download failed or cut short)")
            continue
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                             capture_output=True).stdout
        x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        db = 20 * np.log10(np.sqrt((x[: len(x) // 16000 * 16000].reshape(-1, 16000) ** 2).mean(1)) + 1e-6)
        z = (db - np.median(db)) / (np.median(np.abs(db - np.median(db))) * 1.48 + 1e-6)
        loud = np.convolve(z, np.ones(5) / 5, mode="same")
        for i in np.argsort(-loud)[: a.top * 3]:
            if all(abs(i - j) > 60 for j, _ in [(c["i"], 0) for c in cands if c["off"] == off]):
                cands.append({"off": off, "i": int(i), "t": off + int(i), "loud": float(loud[i]), "audio": x})
    cands.sort(key=lambda c: -c["loud"])
    rows = []
    for c in cands[: a.top * 2]:
        seg = c["audio"][max(0, c["i"] - 30) * 16000:(c["i"] + 45) * 16000]
        text = " ".join(s.text.strip() for s in model.transcribe(seg, vad_filter=True, beam_size=1)[0])
        react = sum(text.lower().count(w) for w in REACT)
        rows.append({"at": hms(c["t"] - 30), "score": round(c["loud"] + 0.8 * react, 2), "text": text})
    rows.sort(key=lambda r: -r["score"])
    rows = rows[: a.top]
    md = [f"# {a.url}  {a.frm}-{a.to}", ""] + [f"- **{r['at']}** (score {r['score']}): {r['text'][:400]}" for r in rows]
    (OUT / f"{v}_scan.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (OUT / f"{v}_scan.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(md))
    for _, f in files:
        f.unlink(missing_ok=True)  # audio is only for scoring


def grab(a) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    v = vid(a.url)
    fmt = "1080p60/1080p/bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080]"
    jobs = [(sec(r.split("-")[0]), sec(r.split("-")[1])) for r in a.ranges]
    with cf.ThreadPoolExecutor(4) as ex:
        for f in ex.map(lambda r: dl(a.url, r[0], r[1], fmt, OUT / f"{v}_{int(r[0])}.mp4"), jobs):
            print(f, "ok" if f.exists() else "FAILED (retry once)")


def main() -> None:
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("scan")
    s.add_argument("url")
    s.add_argument("--from", dest="frm", default="0:00:00")
    s.add_argument("--to", required=True)
    s.add_argument("--top", type=int, default=20)
    g = sp.add_parser("grab")
    g.add_argument("url")
    g.add_argument("ranges", nargs="+", help="H:MM:SS-H:MM:SS")
    a = ap.parse_args()
    scan(a) if a.cmd == "scan" else grab(a)


if __name__ == "__main__":
    main()
