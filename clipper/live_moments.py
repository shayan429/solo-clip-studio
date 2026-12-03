"""Live moment finder: about 2 minutes of CPU per 10-minute recording piece.

    python -u live_moments.py <out>/live_<name> [twitch_channel]

For every finished piece written by record_live.py it scores each second from the streamer's loudness, reaction
phrases in a whisper transcript, and (for Twitch) how many different chatters react a few seconds later
(twitch_chat.py). The top 3 moments (60 s each, 75 s+ apart, still screens skipped) are cut from the 1080p piece
(re-encoded so lip sync stays right) into <out>/moments/<name>/ and listed in moments.jsonl with a transcript of the
clip itself and a suggested cut start (cut_from). Then the piece is deleted. Make the Short with mk_live_short.py.
"""
import calendar
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

BASE = Path(os.environ.get("LIVE_BASE", Path(__file__).resolve().parents[1] / "out"))
OUT = Path(sys.argv[1])
NAME = OUT.name.replace("live_", "")
CHAT = BASE / f"chat_{sys.argv[2].lower()}.log" if len(sys.argv) > 2 else None
MOM = BASE / "moments" / NAME
MOM.mkdir(parents=True, exist_ok=True)
LIST = MOM / "moments.jsonl"
DONE = MOM / "done.txt"
KEEP = 10  # newest moment clips kept on disk (D: ran down to 6.5 GB on 20 Nov)
MIN_SCORE = 1.0  # weaker peaks are not cut at all (GTA Auto Clipper --min-score idea)
LEAD_IN = 6  # suggested cut starts ~6 s before the peak, on a sentence start (GTA Auto Clipper idea)
model = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=2)
FPS = ["-r", "30"]  # 30 fps moment clips: half the encode work of 60 fps, Shorts are made at 30 anyway


def load_audio(path):
    """16 kHz mono float audio via ffmpeg (the PyAV that faster-whisper uses for files breaks on Windows here)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def loudness(piece):
    """RMS level (dB) per second of audio."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(piece), "-vn", "-af",
                        "aresample=16000,asetnsamples=n=16000,astats=metadata=1:reset=1,"
                        "ametadata=mode=print:key=lavfi.astats.Overall.RMS_level:file=-", "-f", "null", "-"],
                       capture_output=True, text=True)
    vals = [float(m) if m not in ("-inf", "inf", "nan") else -90.0
            for m in re.findall(r"RMS_level=(\S+)", r.stdout)]
    return np.array(vals) if vals else np.zeros(1)


def chat_activity(t0, n):
    """Per second: distinct chatters and distinct REACTING chatters (GTA Auto Clipper idea, MIT: one spammer counts
    once, a burst of different people reacting ranks highest). Old time-only logs count each line as its own user."""
    users, react = [set() for _ in range(n)], [set() for _ in range(n)]
    if CHAT and CHAT.exists():
        for k, line in enumerate(CHAT.read_text(encoding="utf-8", errors="replace").splitlines()):
            parts = line.split("\t")
            try:
                i = int(float(parts[0]) - t0)
            except ValueError:
                continue
            if 0 <= i < n:
                u = parts[1] if len(parts) > 1 else str(k)
                users[i].add(u)
                if len(parts) > 2 and parts[2] == "1":
                    react[i].add(u)
    return np.array([len(u) for u in users], float), np.array([len(r) for r in react], float)


# Clip the streamers' REACTIONS to what is NEW in GTA 6 (features, graphics, the things the world was
# waiting for), not random loud moments.
REACT = ["no way", "insane", "crazy", "oh my god", "oh my gosh", "wow", "look at", "look how", "holy", "what the",
         "how is this", "realistic", "real life", "beautiful", "gorgeous", "unreal", "next gen", "detail", "graphics",
         "incredible", "amazing", "can't believe", "this game", "rockstar", "they added", "you can", "it's so",
         "bro look", "are you serious", "that's crazy", "ten years", "13 years", "waited"]
FEATURE = ["graphic", "water", "rain", "storm", "hurricane", "weather", "sunset", "alligator", "gator", "animal",
           "npc", "police", "cop", "wanted", "vice city", "leonida", "beach", "ocean", "boat", "damage", "physics",
           "gym", "workout", "phone", "social", "instagram", "shop", "store", "rob", "heist", "lucia", "jason",
           "map", "interior", "house", "haircut", "tattoo", "clothes", "outfit", "dog", "snake", "flamingo", "swamp",
           "plane", "helicopter", "traffic", "radio", "weapon", "arrest", "jail", "prison", "hospital", "atm", "food",
           "eat", "drift", "ragdoll", "crash", "mall", "club", "strip", "skyline", "city", "reflection", "shadow",
           "hair", "face", "sweat", "mud", "sand", "wave", "bird", "deer", "bear", "horse", "fish", "car wash"]


# GTA Auto Clipper (MIT) reaction scoring: weighted phrases, strong words, game events
PHRASES = {("oh", "my", "god"): 1.2, ("holy", "shit"): 1.5, ("holy", "crap"): 1.2, ("no", "way"): 1.4,
           ("what", "the", "hell"): 1.3, ("are", "you", "kidding"): 1.4, ("what", "just", "happened"): 1.0,
           ("no", "fucking", "way"): 2.0, ("oh", "my", "gosh"): 1.0, ("let's", "go"): 0.8}
STRONG = {"wow", "crazy", "insane", "shit", "fuck", "fucking", "damn", "unbelievable", "ridiculous", "nuts", "wild",
          "sick", "amazing", "brilliant", "beautiful", "gorgeous", "realistic", "unreal", "incredible"}
EVENTS = {"crash", "crashed", "explode", "exploded", "boom", "chase", "chasing", "wreck", "wrecked", "jump", "flip",
          "flipped", "shark", "gator", "alligator", "cops", "police", "wanted"}


def reaction_points(text):
    toks = [w for w in re.sub(r"[^a-z' ]", " ", text.lower()).split() if w]
    pts = sum(wt for ph, wt in PHRASES.items()
              if any(tuple(toks[i:i + len(ph)]) == ph for i in range(len(toks) - len(ph) + 1)))
    return min(3.0, pts + min(len(set(toks) & STRONG), 3) * 0.45 + min(len(set(toks) & EVENTS), 2) * 0.25)


def keyword_score(segs, n):
    kw, react = np.zeros(n), np.zeros(n)
    for sg in segs:
        t = sg.text.lower()
        hit = min(3.0, sum(t.count(w) for w in REACT) + 0.6 * sum(1 for w in FEATURE if w in t))
        rp = reaction_points(t)
        for i in range(int(sg.start), min(n, int(sg.end) + 1)):
            kw[i] += hit + rp
            react[i] = max(react[i], rp + (1.0 if hit >= 1 else 0.0))
    return kw, react


def z(x):
    med = np.median(x)  # robust: median / MAD, a few huge spikes don't flatten everything else
    return (x - med) / (np.median(np.abs(x - med)) * 1.4826 + 1e-6)


def static_frames(piece, peak, n_samples=6):
    """True when the moment is a still screen (Twitch ad break, pause menu, loading screen): GTA Auto Clipper's
    'confirm you see gameplay' rule, automated. Six tiny grey frames from peak-20 s to peak+20 s."""
    frames = []
    for k in range(n_samples):
        t = max(0, peak - 20 + k * 8)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(piece), "-frames:v", "1", "-vf",
                              "scale=64:36,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
        if len(raw) == 64 * 36:
            frames.append(np.frombuffer(raw, np.uint8).astype(float))
    if len(frames) < 3:
        return False
    diffs = [np.abs(a - b).mean() for a, b in zip(frames, frames[1:])]
    return float(np.median(diffs)) < 3.0


def moments(piece):
    m = re.search(r"piece_(\d{8}_\d{6})", piece.name)
    tm = time.strptime(m.group(1), "%Y%m%d_%H%M%S")
    t0 = time.mktime(tm) if os.name == "nt" else calendar.timegm(tm)  # ffmpeg names pieces in local time on Windows, UTC in the container
    loud = loudness(piece)
    n = len(loud)
    if n < 90:  # a few-second piece left by a reconnect: nothing to cut (and the 17 s windows would not fit)
        return [], np.zeros(max(n, 1)), []
    smooth = lambda x, k: np.convolve(x, np.ones(k) / k, mode="same")
    segs = list(model.transcribe(load_audio(piece), vad_filter=True, beam_size=1)[0])  # VAD: less timestamp drift
    kw, react = keyword_score(segs, n)
    near_react = np.convolve(react, np.ones(17), mode="same") > 0  # a reaction within ~8 s
    zl = np.clip(z(smooth(loud, 3)), -3, 5)
    score = np.where(near_react, zl, np.minimum(zl, zl * 0.45))  # loud but nobody reacts = probably just noise
    score = score + 1.2 * np.convolve(kw, np.ones(5) / 5, mode="same")
    users, reacting = chat_activity(t0, n)
    if users.sum() > 20:
        act = users + 2.0 * reacting
        ahead = np.array([act[i:i + 10].sum() for i in range(n)])  # chat reacts after the moment
        score = score + 1.5 * np.clip(z(smooth(ahead, 3)), -2, 4)
    picks = []
    for i in np.argsort(-score):
        if len(picks) == 3 or score[i] < MIN_SCORE:
            break
        if 25 <= i <= n - 20 and all(abs(i - p) >= 75 for p in picks):
            if static_frames(piece, int(i)):
                print(f"{time.strftime('%H:%M:%S')} skip {piece.name} @{i}s: still screen (ad / menu)", flush=True)
                continue
            picks.append(int(i))
    return sorted(picks), score, segs


def handle(piece):
    picks, score, segs = moments(piece)
    for k, peak in enumerate(picks, 1):
        start = max(0, peak - 25)  # reference reel: one uncut ~60 s arc (exploring -> encounter -> escape -> next)
        clip = MOM / f"{piece.stem}_m{k}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-i", str(piece), "-t", "60", *FPS, "-c:v",
                        "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k", str(clip)])
        # the text comes from the 60 s clip ITSELF: whisper's timestamps drift over a 10-minute piece, so the old
        # piece-level text often did not match the clip's video (20 Nov)
        csegs = list(model.transcribe(load_audio(clip), vad_filter=True, beam_size=1)[0])
        text = " ".join(f"[{sg.start:.0f}] {sg.text.strip()}" for sg in csegs)
        lead = peak - start - LEAD_IN  # suggested --start inside the moment clip, moved onto a sentence start
        near = [sg.start for sg in csegs if abs(sg.start - lead) <= 2.5]
        cut_from = round(max(0.0, min(near, key=lambda t: abs(t - lead)) if near else lead), 1)
        with LIST.open("a") as f:
            f.write(json.dumps({"clip": str(clip), "piece": piece.name, "start": start, "peak": peak,
                                "score": round(float(score[peak]), 2), "cut_from": cut_from, "text": text}) + "\n")
        print(f"{time.strftime('%H:%M:%S')} {clip.name} score {score[peak]:.1f}: {text[:120]}", flush=True)


while True:
    done = set(DONE.read_text().split()) if DONE.exists() else set()
    pieces = [p for p in sorted(OUT.glob("piece_*.mp4"))[:-1] if p.name not in done]  # newest is still recording
    for p in pieces[:-2]:  # fell behind: keep only the 2 newest finished pieces, the moments must be fresh
        p.unlink(missing_ok=True)
        with DONE.open("a") as f:
            f.write(p.name + "\n")
    for p in pieces[-2:]:
        try:
            handle(p)
        except Exception as e:  # never stop the loop on one bad piece
            print(f"{p.name}: {e}", flush=True)
        p.unlink(missing_ok=True)
        with DONE.open("a") as f:
            f.write(p.name + "\n")
    for old in sorted(MOM.glob("*_m?.mp4"), key=lambda x: x.stat().st_mtime)[:-KEEP]:
        old.unlink(missing_ok=True)
    time.sleep(30)
