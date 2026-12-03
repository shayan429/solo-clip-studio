"""Add a music bed and/or sound effects to a finished Short. The picture is copied untouched.

    python tools/audio_mix.py --src clip.mp4 --out final.mp4 --music "song.mp3:0:-19:12" --sfx "4.2:vine_boom.mp3:-6"

--music FILE:SONG_START:GAIN_DB[:IN_AT[:OUT_AT]]  song, where in the song to start (s), level (about -19 dB under a
        talking streamer), when it comes in / goes out in the clip (s). The voice ducks the song (sidechain), so it
        rises only in the gaps. The song itself is never sped up, pitched or altered.
--sfx   T:FILE:GAIN_DB,...  one-shot sounds at clip time T (s). Files are looked up as given, then in assets/sfx/.
Windows paths with a drive letter work (the last fields are split from the right).
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def find(name: str) -> Path:
    p = Path(name)
    for cand in (p, ROOT / "assets" / "sfx" / name, ROOT / "assets" / "music" / name):
        if cand.exists():
            return cand
    raise SystemExit(f"not found: {name}")


def duration(f: Path | str) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                                capture_output=True, text=True).stdout.strip())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--music", default="")
    ap.add_argument("--sfx", default="")
    a = ap.parse_args()
    dur = duration(a.src)
    inputs, chains, mix = ["-i", a.src], [], ["[voice]"]
    chains.append("[0:a]aresample=48000,asplit=2[voice][key]")
    n = 1
    if a.music:
        parts = a.music.rsplit(":", 4)
        while len(parts) > 2 and not parts[1].replace(".", "").replace("-", "").isdigit():
            parts = [parts[0] + ":" + parts[1]] + parts[2:]  # re-join a drive letter split off by mistake
        song, start, gain = find(parts[0]), float(parts[1]), float(parts[2])
        t_in = float(parts[3]) if len(parts) > 3 else 0.0
        t_out = float(parts[4]) if len(parts) > 4 else dur
        inputs += ["-ss", str(start), "-i", str(song)]
        ms = int(t_in * 1000)
        chains.append(f"[{n}:a]aresample=48000,atrim=0:{t_out - t_in:.2f},afade=t=in:d=1.5,"
                      f"afade=t=out:st={max(0.0, t_out - t_in - 2):.2f}:d=2,volume={gain}dB,adelay={ms}|{ms}[bed]")
        chains.append("[bed][key]sidechaincompress=threshold=0.04:ratio=6:attack=15:release=450[duck]")
        mix.append("[duck]")
        n += 1
    else:
        chains[0] = "[0:a]aresample=48000[voice]"
    for i, item in enumerate(x for x in a.sfx.split(",") if x.strip()):
        t, name, gain = item.split(":", 1)[0], *item.split(":", 1)[1].rsplit(":", 1)
        inputs += ["-i", str(find(name))]
        ms = int(float(t) * 1000)
        chains.append(f"[{n}:a]aresample=48000,volume={float(gain)}dB,adelay={ms}|{ms}[s{i}]")
        mix.append(f"[s{i}]")
        n += 1
    graph = ";".join(chains) + f";{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0,alimiter=limit=0.95[a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "0:v", "-map", "[a]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", a.out], check=True)
    print(f"{a.out}  {Path(a.out).stat().st_size / 1048576:.1f} MB")


if __name__ == "__main__":
    main()
