# Solo Clip Studio

**A one-person, Claude-run Shorts clipping studio: it records live streams, finds the best moments, edits vertical
Shorts with voice-synced captions, publishes them to YouTube and submits them to Content Rewards campaigns.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PowerShell](https://img.shields.io/badge/PowerShell-7-5391FE?logo=powershell&logoColor=white)
![FFmpeg](https://img.shields.io/badge/FFmpeg-video-007808?logo=ffmpeg&logoColor=white)
![Whisper](https://img.shields.io/badge/faster--whisper-captions-black)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

Built for a GTA 6 streamer-moments Shorts channel and trimmed down from a two-person setup to a single-owner
workflow that fits on one Windows PC: no Docker, no servers, about 1 MB of code.

## Features

- **Live recording** of Twitch and YouTube streams in 10-minute pieces (stream copy, almost no CPU), with a watchdog
  that restarts a hung recorder and processes that survive the terminal closing.
- **Moment finder**: scores every second from the streamer's loudness, reaction phrases ("no way", "oh my god"),
  and how many *different* chatters react; skips ad breaks and pause menus; keeps the 3 best 60-second moments per
  piece with an accurate transcript and a suggested cut start.
- **Short renderer** (1080x1920): facecam on top, gameplay below, a title box on the seam, and **captions synced to
  the voice** (each word pops in yellow the moment it is spoken). Cold-open hooks, punch-in zooms, player-tracking
  crop, automatic webcam detection, campaign logo overlays, swear masking, 2-pass encode to a target size.
- **Audio**: music bed ducked under the voice, one-shot sound effects.
- **Replay scanner**: finds the best minutes of a finished stream from audio only, then downloads just those minutes
  in 1080p.
- **Content Rewards**: a campaign scanner (public API) ranked by rate, budget left and competition, plus guides for
  joining, following briefs, submitting within the 30-minute window and proof recordings.
- **Post log**: every Short, its campaign submit deadline and its 24 h / 72 h / 7 d views, as plain files.
- **`CLAUDE.md`**: an operating manual that lets Claude Code run the whole daily loop for one owner.

## How it works

```
live stream -> recorder -> moment finder -> pick -> Short renderer -> viewer check
            -> YouTube Studio (Claude in Chrome) -> comment -> Content Rewards submit (< 30 min) -> post log
```
Details: [docs/WORKFLOW.md](docs/WORKFLOW.md) · style rules: [docs/STYLE.md](docs/STYLE.md) ·
uploading: [docs/STUDIO_UPLOAD.md](docs/STUDIO_UPLOAD.md) · campaigns: [docs/CONTENT_REWARDS.md](docs/CONTENT_REWARDS.md)

## Install (Windows 10/11)

```powershell
git clone https://github.com/shayan429/solo-clip-studio.git
cd solo-clip-studio
winget install Gyan.FFmpeg          # once, if ffmpeg is missing
powershell -ExecutionPolicy Bypass -File setup.ps1
notepad config.toml                 # your channel, posting slots, niche, streamers
```
Then open the folder in Claude Code (desktop app, Code tab), sign in to YouTube Studio and Content Rewards in Chrome
yourself, enable the Claude in Chrome extension, and say **"start the daily run"**.

## Run the tools by hand

```powershell
powershell -File clipper\start_live.ps1 https://www.twitch.tv/<channel>             # record + find moments
python clipper\mk_live_short.py --src out\picked\m1.mp4 --start 19 --dur 25 `
    --cam 393:220:0:432 --game-x auto --snap --cold 40:2 `
    --title "Streamer Hits A Huge Stunt Jump In GTA 6 🚀" --out out\shorts\clip1.mp4
python tools\audio_mix.py --src out\shorts\clip1.mp4 --out out\shorts\clip1_final.mp4 --music "bed.mp3:0:-19:2"
python tools\vod_scan.py scan https://www.twitch.tv/videos/<id> --from 4:00:00 --to 6:00:00
python campaigns\cr_scan.py
python log\post_log.py add --title "..." --url https://youtube.com/shorts/<id> --campaign "..."
powershell -File clipper\stop_live.ps1 all
```

## Project structure

```
clipper/     record_live.py, stream_url.py, twitch_chat.py, live_moments.py, vod_moments.py,
             mk_live_short.py, player_track.py, start/stop/restart scripts, find_live.ps1, models/
tools/       audio_mix.py, vod_scan.py
campaigns/   cr_scan.py, briefs/
log/         post_log.py
docs/        WORKFLOW, STYLE, STUDIO_UPLOAD, CONTENT_REWARDS, LESSONS
tests/       renderer helper tests (pytest)
CLAUDE.md    the operating manual Claude follows
```

## Roadmap

- [ ] YouTube live chat scoring without an API key
- [ ] One-command "next slot" helper (shortlist + contact sheets)
- [ ] Per-streamer webcam presets learned automatically
- [ ] Weekly view report from the post log

## Responsible use

Clip only footage you are allowed to use (campaign footage only from the campaign's own links). Upload like a person:
one video at a time from your own signed-in browser, no bots, no bought views, no VPN tricks. Titles must be true to
the clip. Never put passwords or API keys into the tools or into Claude.

## License

[MIT](LICENSE). Includes ideas and `player_track.py` from
[GTA-Auto-Clipper](https://github.com/AnIntellectualBeing/GTA-Auto-Clipper) (MIT) and the YuNet face model from the
OpenCV Zoo (MIT).
