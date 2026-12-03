"""Best moments from a finished video (VOD / YouTube upload), same scoring as live_moments.py: loudness per second +
reactions to what is NEW in GTA 6 (transcript keywords). Writes <out>/m<k>.mp4 (60 s, 1080p, 30 fps) + moments.jsonl.
    python vod_moments.py <video> <out dir> [n=10]"""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

sys.path.insert(0, str(Path(__file__).parent))
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
N = int(sys.argv[3]) if len(sys.argv) > 3 else 10
OUT.mkdir(parents=True, exist_ok=True)
REACT = ["no way", "insane", "crazy", "oh my god", "oh my gosh", "wow", "look at", "look how", "holy", "what the",
         "how is this", "realistic", "real life", "beautiful", "gorgeous", "unreal", "next gen", "detail", "graphics",
         "incredible", "amazing", "can't believe", "this game", "rockstar", "they added", "you can", "bro look",
         "are you serious", "that's crazy", "waited", "dude", "oh no", "run", "get out"]
FEATURE = ["graphic", "water", "rain", "storm", "hurricane", "weather", "alligator", "gator", "animal", "npc", "police",
           "cop", "wanted", "vice city", "leonida", "beach", "ocean", "boat", "damage", "physics", "phone", "rob",
           "heist", "lucia", "jason", "map", "interior", "car", "chase", "shark", "swamp", "plane", "helicopter",
           "traffic", "weapon", "arrest", "jail", "prison", "crash", "explosion", "fire", "reflection", "city"]


def audio(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


a = audio(SRC)
n = len(a) // 16000
rms = np.array([20 * np.log10(np.sqrt(np.mean(a[i * 16000:(i + 1) * 16000] ** 2)) + 1e-9) for i in range(n)])
z = lambda x: (x - x.mean()) / (x.std() + 1e-6)
sm = lambda x, k: np.convolve(x, np.ones(k) / k, mode="same")
segs = list(WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=4).transcribe(a, beam_size=1)[0])
kw = np.zeros(n)
for sg in segs:
    t = sg.text.lower()
    hit = min(3.0, sum(t.count(w) for w in REACT) + 0.6 * sum(1 for w in FEATURE if w in t))
    kw[int(sg.start):min(n, int(sg.end) + 1)] += hit
score = z(sm(rms, 3)) + 1.2 * sm(kw, 5)
picks = []
for i in np.argsort(-score):
    if len(picks) == N:
        break
    if 25 <= i <= n - 35 and all(abs(i - p) >= 90 for p in picks):
        picks.append(int(i))
with (OUT / "moments.jsonl").open("w") as f:
    for k, peak in enumerate(sorted(picks), 1):
        start = peak - 25
        clip = OUT / f"m{k}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-i", str(SRC), "-t", "60", "-r", "30",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
                        str(clip)])
        text = " ".join(f"[{sg.start - start:.0f}] {sg.text.strip()}" for sg in segs
                        if sg.end > start and sg.start < start + 60)
        f.write(json.dumps({"clip": str(clip), "start": start, "score": round(float(score[peak]), 2),
                            "text": text}) + "\n")
        print(f"m{k} @{start // 60}:{start % 60:02d} score {score[peak]:.1f}: {text[:200]}", flush=True)
