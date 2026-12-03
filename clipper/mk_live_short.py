"""Vertical Short (1080x1920) from a 16:9 streamer clip in the split-screen clip-page style.

The streamer's facecam fills the top, the gameplay fills the bottom, a black box on the seam carries a one-line story
title (streamer name + emoji), bold captions sit on the gameplay. Loud clean audio, 2-pass encode to a target size
(--mb, default 9.3 MB so it fits a 10 MB browser upload). One accurate re-encoded cut (never -c copy: lip sync).

  python mk_live_short.py --src <moment.mp4> --start 11 --dur 24.6 --cam 393:220:0:432 --title "Streamer does X 😭"
      --out out/shorts/CLIP_001.mp4 [--game-x 960|auto] [--top 680] [--cold 33.5:1.8] [--fix "get=gets"]
      [--logo PNG:W:Y] [--layout split|fill] [--snap] [--caption-pos top|lower] [--words words.json] [--mb 9.3]
--cam w:h:x:y = the facecam box on the source scaled to 1920x1080, `auto` = find it with the YuNet face detector,
`none` = no webcam. --game-x = centre of the gameplay crop, `auto` = follow the player (YOLOX person tracking).

Captions are SYNCED TO THE VOICE: each word pops in (yellow, small bounce) the moment it is spoken, words already said
turn white, words not said yet stay invisible so the line never shifts. Swear and sexual words are masked in the
captions (audio unchanged). Ideas from github.com/AnIntellectualBeing/GTA-Auto-Clipper (MIT).
"""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONTS = Path(os.environ.get("LIVE_FONTS", HERE.parent / "fonts"))
WINFONTS = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
# TikTok Sans (OFL) if setup.ps1 found it, else Arial Black; colour emoji from Windows (Segoe UI Emoji)
TEXT_FONT = next((p for p in (FONTS / "TikTokSans.ttf", WINFONTS / "ariblk.ttf", WINFONTS / "arialbd.ttf") if p.exists()),
                 FONTS / "TikTokSans.ttf")
EMOJI_FONT = next((p for p in (FONTS / "seguiemj.ttf", WINFONTS / "seguiemj.ttf") if p.exists()), FONTS / "seguiemj.ttf")
CAP_FONT = "TikTok Sans" if TEXT_FONT.name == "TikTokSans.ttf" else "Arial Black"
FACE_MODEL = HERE / "models" / "face_detection_yunet_2023mar.onnx"
EMOJI = re.compile("([\U0001F000-\U0001FAFF☀-➿⬀-⯿][️‍\U0001F3FB-\U0001F3FF]*)")
MASK = {"fuck", "fucking", "fucked", "fucker", "motherfucker", "shit", "shitty", "bullshit", "bitch", "bitches",
        "pussy", "dick", "cock", "cunt", "nigga", "niggas", "nigger", "whore", "slut", "porn", "sex", "sexy", "ass",
        "asshole", "bastard", "boobs", "tits"}
YELLOW, WHITE = "&H00FFFF&", "&HFFFFFF&"


def fpath(p):
    """Path for an ffmpeg filter argument (Windows drive colon must be escaped)."""
    return str(p).replace("\\", "/").replace(":", "\\:")


def load_audio(path, ss=None, t=None):
    """16 kHz mono float audio via ffmpeg (the PyAV that faster-whisper uses for files breaks on Windows here)."""
    cut = (["-ss", str(ss)] if ss is not None else []) + (["-t", str(t)] if t is not None else [])
    raw = subprocess.run(["ffmpeg", "-v", "error", *cut, "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", "16000",
                          "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def run(*a):
    subprocess.run(a, check=True)


def probe_dur(f):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f],
                                capture_output=True, text=True).stdout.strip())


def ass_time(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def mask_word(w):
    core = re.sub(r"[^a-z]", "", w.lower())
    if core in MASK or any(core.startswith(x) for x in ("fuck", "motherf", "shit", "nigg")):
        return w[:1] + "*" * max(2, len(w) - 1)
    return w


def text_font(size):
    f = ImageFont.truetype(str(TEXT_FONT), size)
    for name in (b"Bold", "Bold", b"ExtraBold", "ExtraBold"):
        try:
            f.set_variation_by_name(name)
            break
        except Exception:
            continue
    return f


def title_png(title, path, size=56, max_w=960, pad=(28, 20)):
    """Black box with a white bold title; emojis drawn in colour from the emoji font."""
    tf, ef = text_font(size), ImageFont.truetype(str(EMOJI_FONT), size)

    def runs(s):
        return [(p, bool(EMOJI.fullmatch(p))) for p in EMOJI.split(s) if p]

    def width(s):
        return sum((ef if e else tf).getlength(p) for p, e in runs(s))

    lines, cur = [], ""
    for w in title.split():
        t = f"{cur} {w}".strip()
        if cur and width(t) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines.append(cur)
    lh = int(size * 1.22)
    bw = int(max(width(l) for l in lines)) + 2 * pad[0]
    bh = lh * len(lines) + 2 * pad[1]
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 205))
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        x = (bw - width(line)) / 2
        y = pad[1] + i * lh
        for p, e in runs(line):
            if e:
                d.text((x, y + size * 0.08), p, font=ef, embedded_color=True)
            else:
                d.text((x, y), p, font=tf, fill="white")
            x += (ef if e else tf).getlength(p)
    img.save(path)
    return bw, bh


def auto_cam(video, samples=11):
    """Facecam box w:h:x:y on 1920x1080: the face found at the SAME spot in most sampled frames (game faces move)."""
    import cv2
    det = cv2.FaceDetectorYN.create(str(FACE_MODEL), "", (640, 360), 0.6)
    cap = cv2.VideoCapture(str(video))
    n = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 1
    boxes = []
    for k in range(samples):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * (k + 0.5) / samples))
        ok, fr = cap.read()
        if not ok:
            continue
        sx, sy = fr.shape[1] / 640, fr.shape[0] / 360
        _, faces = det.detect(cv2.resize(fr, (640, 360)))
        for f in (faces if faces is not None else []):
            boxes.append((f[0] * sx, f[1] * sy, f[2] * sx, f[3] * sy))
    cap.release()
    best = []
    for b in boxes:
        near = [c for c in boxes if abs(c[0] + c[2] / 2 - b[0] - b[2] / 2) < 50 and abs(c[1] + c[3] / 2 - b[1] - b[3] / 2) < 50]
        if len(near) > len(best):
            best = near
    if len(best) < max(3, samples // 3):
        return None
    x, y, w, h = np.median(np.array(best), axis=0)
    # head + shoulders only: 0.9 face-heights above, 0.6 below (stops above follower counters / alerts under the cam)
    cw, ch = min(1920, w * 3.2), min(1080, h * 2.5)
    cx, cy = x + w / 2 - cw / 2, y - h * 0.9
    cx, cy = min(max(0, cx), 1920 - cw), min(max(0, cy), 1080 - ch)
    return f"{int(cw) // 2 * 2}:{int(ch) // 2 * 2}:{int(cx)}:{int(cy)}"


def pan_x(keys, crop_w, lo=0, hi=1920):
    """ffmpeg crop-x expression (source 1920 wide) that follows the tracked player keyframes [(t, x_fraction)],
    kept between lo and hi so the crop never shows the streamer's webcam / alerts at the side."""
    at = lambda f: f"(1920*{f:.4f}-{crop_w // 2})"
    expr = at(keys[-1][1])
    for (t0, x0), (t1, x1) in reversed(list(zip(keys, keys[1:]))):
        if t1 > t0:
            expr = f"if(lt(t,{t1:.2f}),({at(x0)}+({at(x1)}-{at(x0)})*(t-{t0:.2f})/{t1 - t0:.2f}),{expr})"
    return f"'max({lo},min({hi - crop_w},{expr}))'"  # quoted: the commas stay inside the crop option


def side_bounds(cam, crop_w):
    """Gameplay x range that leaves out a webcam glued to the left or right edge (if the rest is still wide enough)."""
    if cam in ("none", "auto"):
        return 0, 1920
    cw, ch, cx, cy = (int(v) for v in cam.split(":"))
    lo, hi = (cx + cw, 1920) if cx < 60 else ((0, cx) if cx + cw > 1860 else (0, 1920))
    return (lo, hi) if hi - lo >= crop_w else (0, 1920)


def pop_captions(words, dur, cap_y):
    """ASS events: phrases of up to 3 words / 18 letters at one spot; each word appears exactly when spoken."""
    groups, g = [], []
    for w in words:
        if g and (w["s"] - g[-1]["e"] > 0.6 or len(g) >= 3 or sum(len(x["t"]) + 1 for x in g) + len(w["t"]) > 18
                  or g[-1]["end_mark"]):
            groups.append(g)
            g = []
        g.append(w)
    if g:
        groups.append(g)
    ev = []
    for gi, ph in enumerate(groups):
        end = ph[-1]["e"] + 0.35
        if gi + 1 < len(groups):
            end = min(end, groups[gi + 1][0]["s"])
        chars = sum(len(x["t"]) for x in ph) + len(ph) - 1
        fs = max(64, min(96, int(1000 / (0.74 * max(1, chars)))))  # big, always one line on 1080 px
        for i, w in enumerate(ph):
            t_on, t_off = w["s"], (ph[i + 1]["s"] if i + 1 < len(ph) else end)
            t_on, t_off = max(0.0, t_on), min(dur, t_off)
            if ass_time(t_off) <= ass_time(t_on):
                continue
            parts = []
            for j, x in enumerate(ph):
                if j < i:
                    parts.append(f"{{\\alpha&H00&\\c{WHITE}\\fscx100\\fscy100}}{x['t']}")
                elif j == i:
                    parts.append(f"{{\\alpha&H00&\\c{YELLOW}\\fscx118\\fscy118\\t(0,110,\\fscx100\\fscy100)}}{x['t']}")
                else:
                    parts.append(f"{{\\alpha&HFF&\\fscx100\\fscy100}}{x['t']}")
            ev.append(f"Dialogue: 0,{ass_time(t_on)},{ass_time(t_off)},Cap,,0,0,0,,{{\\pos(540,{cap_y})\\fs{fs}}}"
                      + " ".join(parts))
    return ev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--start", type=float, required=True)
    ap.add_argument("--dur", type=float, required=True)
    ap.add_argument("--cam", required=True, help="w:h:x:y | auto | none")
    ap.add_argument("--title", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--game-x", default="960", help="pixel centre of the gameplay crop, or auto = follow the player")
    ap.add_argument("--top", type=int, default=680,
                    help="facecam panel height in px (680 = about a third of the screen)")
    ap.add_argument("--cold", default="")
    ap.add_argument("--fix", default="")
    ap.add_argument("--zoom", default="",
                    help="punch-ins on the gameplay, OUTPUT seconds: 'S-E:Z:CX:CY,...' (CX:CY = point in the source frame)")
    ap.add_argument("--max-zoom", type=float, default=2.0,
                    help="most the webcam is enlarged (above 2x it looks broken); a small webcam then sits "
                         "sharp in the middle of a blurred copy of itself instead of filling the width")
    ap.add_argument("--box-overlap", type=float, default=0.5,
                    help="share of the title box over the facecam (lower it when the face sits low in the webcam)")
    ap.add_argument("--logo", default="",
                    help="campaign overlay shown the WHOLE clip: 'PNG:WIDTH:Y' (for briefs that require a logo), top centre")
    ap.add_argument("--layout", default="split", choices=["split", "fill"],
                    help="split = facecam top + gameplay bottom (house style); fill = gameplay fills the 9:16 screen")
    ap.add_argument("--snap", action="store_true", help="move --start to the nearest word start within 2 s")
    ap.add_argument("--caption-pos", default="top", choices=["top", "lower"],
                    help="top = just under the title box; lower = lower third of the gameplay (above the Shorts UI)")
    ap.add_argument("--mb", type=float, default=9.3, help="target file size in MB (long Shorts need more)")
    ap.add_argument("--words", default="",
                    help="JSON list of caption words [{t, s, e, end_mark}] in OUTPUT seconds (hand-checked text for "
                         "multi-piece edits); skips whisper")
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    work = str(out.with_suffix(""))
    cut, ass, png = f"{work}_cut.mp4", f"{work}.ass", f"{work}_title.png"
    model = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=3)

    # 0. never start mid-word: snap the start to the closest word start within 2 s
    if a.snap:
        lo = max(0.0, a.start - 2.5)
        segs, _ = model.transcribe(load_audio(a.src, lo, 5), word_timestamps=True, vad_filter=False)
        near = [lo + w.start for s in segs for w in (s.words or []) if abs(lo + w.start - a.start) <= 2]
        if near:
            new = max(0.0, min(near, key=lambda t: abs(t - a.start)) - 0.08)
            a.dur += a.start - new
            a.start = round(new, 2)
            print(f"snap: start {a.start}")

    # 1. accurate cut at 1920x1080 30 fps (optional flash-forward first)
    norm = "scale=1920:1080,fps=30,setsar=1"
    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-c:a", "aac", "-b:a", "192k", cut]
    if a.cold:
        cs, cd = (float(x) for x in a.cold.split(":"))
        run("ffmpeg", "-v", "error", "-y", "-ss", str(cs), "-t", str(cd), "-i", a.src, "-ss", str(a.start), "-t",
            str(a.dur), "-i", a.src, "-filter_complex",
            f"[0:v]{norm}[v0];[1:v]{norm}[v1];[v0][0:a][v1][1:a]concat=n=2:v=1:a=1[v][a]",
            "-map", "[v]", "-map", "[a]", *enc)
    else:
        run("ffmpeg", "-v", "error", "-y", "-ss", str(a.start), "-t", str(a.dur), "-i", a.src, "-vf", norm, *enc)
    dur = probe_dur(cut)

    # 2. words with their own timestamps (small.en for caption accuracy)
    fixes = dict(x.split("=", 1) for x in a.fix.split(",") if "=" in x)
    # no VAD (it dropped whole lines under game music, 21 Nov) and no carry-over between windows (stops skipped lines)
    segs = [] if a.words else model.transcribe(load_audio(cut), word_timestamps=True, vad_filter=False,
                                               condition_on_previous_text=False)[0]
    words = json.loads(Path(a.words).read_text(encoding="utf-8")) if a.words else []  # hand-checked words
    for w in words:
        w["t"] = mask_word(re.sub(r"[^\w'?!*]", "", w["t"])).upper()
    for s in segs:
        for w in s.words or []:
            raw = w.word.strip()
            key = re.sub(r"[^\w']", "", raw).lower()
            if not key:
                continue
            raw = fixes.get(key, raw)
            txt = mask_word(re.sub(r"[^\w'?!]", "", raw)).upper()  # no commas or full stops in captions
            if txt:
                words.append({"t": txt, "s": w.start, "e": w.end, "end_mark": raw[-1:] in ".?!"})
    print(" ".join(w["t"] for w in words))

    # 3. framing: facecam box (given / auto / none) and the gameplay crop centre (given / tracked player)
    if a.cam == "auto":
        a.cam = auto_cam(cut) or "none"
        print(f"cam auto: {a.cam}")
    keys = None
    if a.game_x == "auto":
        try:
            from player_track import track_player
            keys = track_player(cut, 0, dur)
        except Exception as e:
            print(f"player tracking off: {e}")
        gxc = int(1920 * float(np.median([k[1] for k in keys]))) if keys else 960
        print(f"game-x auto: {gxc}" + (f" (pan through {len(keys)} keyframes)" if keys else " (no clear player)"))
    else:
        gxc = int(a.game_x)

    # 4. layout: cam fills the top, game fills the bottom, title box on the seam, captions on the game
    nocam = a.cam == "none"  # gameplay with no webcam (e.g. theRadBrad): framed 4:5 gameplay on a blurred copy
    fill = a.layout == "fill"
    cw, ch, cx, cy = (1, 1, 0, 0) if nocam or fill else (int(x) for x in a.cam.split(":"))
    z = a.max_zoom
    sharp = "flags=lanczos,hqdn3d=1.5:1.5:3:3,unsharp=5:5:0.8:3:3:0.0"
    cam_f, top = "", a.top
    if not (nocam or fill):
        if cw * z >= 1080:  # big webcam: fill the width, crop to the panel shape
            k = 1080 / top
            w2, h2 = (cw, round(cw / k)) if cw / ch < k else (round(ch * k), ch)
            if 1080 / w2 > z:
                w2 = round(1080 / z)
                h2 = min(ch, round(w2 / k))
                top = round(1080 * h2 / w2 / 2) * 2
            cam_f = f"[a]crop={w2}:{h2}:{cx + (cw - w2) // 2}:{cy + (ch - h2) // 2},scale=1080:{top}:{sharp}[cam];"
        else:  # small webcam: enlarge only z times (and never taller than --top), centred on a blurred copy
            z = min(z, top / ch)
            dw, dh = round(cw * z / 2) * 2, round(ch * z / 2) * 2
            top = max(dh, 480)
            cam_f = (f"[a]crop={cw}:{ch}:{cx}:{cy},split[c1][c2];"
                     f"[c1]scale=1080:{top}:force_original_aspect_ratio=increase,crop=1080:{top},boxblur=20:2,"
                     f"eq=brightness=-0.12[cbg];[c2]scale={dw}:{dh}:{sharp}[cs];"
                     f"[cbg][cs]overlay=(W-w)/2:(H-h)/2[cam];")
    bot = 1920 - top
    gw = round(1080 * 1080 / bot)
    lo, hi = side_bounds(a.cam, gw)
    gx = min(max(lo, gxc - gw // 2), hi - gw)
    bw, bh = title_png(a.title, png)
    title_y = top - int(bh * a.box_overlap)
    cap_y = title_y + bh + 130 if a.caption_pos == "top" else top + int(bot * 0.62)
    fy = 300  # no-webcam layout: framed 4:5 gameplay starts here
    if nocam and not fill:
        title_y = max(40, fy - bh // 2)
        cap_y = fy + 1350 - 260
    if fill:
        title_y = 300
        cap_y = title_y + bh + 130 if a.caption_pos == "top" else 1250

    lines = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "WrapStyle: 2",
             "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
             "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
             "MarginL, MarginR, MarginV, Encoding",
             f"Style: Cap,{CAP_FONT},80,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,6,3,5,"
             "40,40,0,1",
             "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    lines += pop_captions(words, dur, cap_y)
    Path(ass).write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 5. 2-pass render to ~9.3 MB
    vk = min(8000, int(a.mb * 8192 / dur - 140))  # --mb: 9.3 fits the 10 MB browser-upload limit
    zooms, zoom_f = [z for z in a.zoom.split(",") if z], ""
    for i, zz in enumerate(zooms):  # a sharper, closer crop of the same gameplay shown only between S and E
        rng, zf, zcx, zcy = zz.split(":")
        s0, e0 = (float(v) for v in rng.split("-"))
        zw, zh = int(gw / float(zf)) // 2 * 2, int(1080 / float(zf)) // 2 * 2
        zx, zy = min(max(0, int(zcx) - zw // 2), 1920 - zw), min(max(0, int(zcy) - zh // 2), 1080 - zh)
        zoom_f += (f"[z{i}]crop={zw}:{zh}:{zx}:{zy},scale=1080:{bot}:flags=lanczos,unsharp=5:5:0.6[zg{i}];"
                   f"[g{i}][zg{i}]overlay=0:0:enable='between(t,{s0},{e0})'[g{i + 1}];")
    subs = f"subtitles='{fpath(ass)}':fontsdir='{fpath(TEXT_FONT.parent)}'"
    if fill:  # gameplay covers the whole screen (608x1080 slice, following the player when tracked)
        fx = pan_x(keys, 608) if keys else str(min(max(0, gxc - 304), 1312))
        f = (f"[0:v]crop=608:1080:{fx}:0,scale=1080:1920:flags=lanczos[st];"
             f"[st][1:v]overlay=(W-w)/2:{title_y},{subs}[v]")
    elif nocam:
        gx4 = min(max(0, gxc - 432), 1920 - 864)
        f = (f"[0:v]split=2[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:2,"
             f"eq=brightness=-0.2[bgf];[b]crop=864:1080:{gx4}:0,scale=1080:1350:flags=lanczos[g4];"
             f"[bgf][g4]overlay=0:{fy}[st];[st][1:v]overlay=(W-w)/2:{title_y},{subs}[v]")
    else:
        gxe = pan_x(keys, gw, lo, hi) if keys else str(gx)
        f = (f"[0:v]split={2 + len(zooms)}[a][b]{''.join(f'[z{i}]' for i in range(len(zooms)))};{cam_f}"
             f"[b]crop={gw}:1080:{gxe}:0,scale=1080:{bot}:flags=lanczos[g0];{zoom_f}[cam][g{len(zooms)}]vstack[st];"
             f"[st][1:v]overlay=(W-w)/2:{title_y},{subs}[v]")
    logo_in = []
    if a.logo:  # a still PNG on top of everything; overlay repeats its one frame for the whole clip
        lp, lw, ly = a.logo.rsplit(":", 2)
        f = f[:-3] + f"[sv];[2:v]scale={int(lw)}:-1:flags=lanczos[lg];[sv][lg]overlay=(W-w)/2:{int(ly)}[v]"
        logo_in = ["-i", lp]
    base = ["ffmpeg", "-v", "error", "-y", "-i", cut, "-i", png, *logo_in, "-filter_complex", f, "-map", "[v]",
            "-c:v", "libx264", "-preset", "slow", "-b:v", f"{vk}k", "-r", "30", "-passlogfile", work]
    run(*base, "-pass", "1", "-an", "-f", "null", os.devnull)
    run(*base, "-pass", "2", "-map", "0:a", "-c:a", "aac", "-b:a", "128k", "-af", "loudnorm=I=-14:TP=-1.5",
        "-movflags", "+faststart", str(out))
    for t in (cut, png, f"{work}-0.log", f"{work}-0.log.mbtree"):
        Path(t).unlink(missing_ok=True)
    meta = {"out": str(out), "sec": round(dur, 1), "MB": round(out.stat().st_size / 1048576, 1), "src": a.src,
            "start": a.start, "dur": a.dur, "cold": a.cold, "cam": a.cam, "game_x": gxc, "tracked": bool(keys),
            "layout": a.layout, "logo": a.logo, "title": a.title, "captions": " ".join(w["t"] for w in words)}
    Path(work + ".json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: meta[k] for k in ("out", "sec", "MB")}))


if __name__ == "__main__":
    main()
