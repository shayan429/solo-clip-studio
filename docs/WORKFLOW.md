# A to Z workflow (one person, one channel)

```
 live streams ──► clipper/start_live.ps1 ──► out/live_<name>/piece_*.mp4 (10-min pieces, stream copy)
                     │                         │
                     ├─ twitch_chat.py ──► chat activity (who reacts, no names stored)
                     └─ live_moments.py ◄──────┘  loudness + reactions + chat + still-screen skip
                                   │
                                   ▼
                    out/moments/<name>/*.mp4 + moments.jsonl  (3 best per piece, 60 s each)
                                   │  pick (STYLE §1) + copy to out/picked/
                                   ▼
            clipper/mk_live_short.py ──► 1080x1920 Short (facecam top, title box, voice-synced captions)
                                   │  tools/audio_mix.py (music bed / sfx)   viewer check 8+/10
                                   ▼
           YouTube Studio upload (STUDIO_UPLOAD.md) ──► Public ──► comment ──► Content Rewards submit < 30 min
                                   │
                                   ▼
                 log/post_log.py add / submitted / views  ──► data/STATUS.md
```

## 0. First time
1. `powershell -ExecutionPolicy Bypass -File setup.ps1`
2. Fill `config.toml`: channel id + upload URL, posting slots, niche words, streamers (+ webcam boxes).
3. In Chrome: sign in to YouTube Studio (the channel) and Content Rewards yourself; install the Claude in Chrome
   extension and allow studio.youtube.com and contentrewards.com.
4. Optional: put your music beds in `assets/music/` and sound effects in `assets/sfx/` (files you have the right to use).

## 1. Start of every session
- `python log/post_log.py due` -> submit anything still inside its 30 minutes, take due view checks.
- Disk above `min_free_gb`? Recorders still running? (A PC or app restart stops them.)
- Which streamers are live in the niche? Start recorders for them (max ~5).

## 2. Each posting slot (3-4 a day, 45+ min apart)
1. Shortlist from `moments.jsonl` (newest), check frames, pick one (STYLE §1). Copy to `out/picked/`.
2. Measure the webcam once per streamer (save it in config.toml).
3. Render: `python clipper/mk_live_short.py --src out/picked/X.mp4 --start <cut_from> --dur 25 --cam <box>
   --game-x auto --snap --cold <payoff>:2 --title "<Streamer> ... In GTA 6 😭" --out out/shorts/X.mp4`
4. Check: contact sheet (`ffmpeg -i X.mp4 -vf "fps=1/2,scale=200:-2,tile=12x1" sheet.jpg`) + caption list
   (`out/shorts/X.ass`). Fix and re-render until 8+/10.
5. Upload, publish, comment, (submit), log, delete the files.

## 3. Missed a stream or want an older moment?
`python tools/vod_scan.py scan <replay url> --from H:MM:SS --to H:MM:SS` then
`python tools/vod_scan.py grab <url> <start-end> ...` and render from the downloaded section.

## 4. Campaign day
`python campaigns/cr_scan.py` -> check (CONTENT_REWARDS.md) -> join -> save brief -> record that streamer -> clips
with the brief's overlay / caption / hashtags -> submit within 30 min -> proof when the minimum is reached.

## 5. End of day
Write what worked and what failed into `docs/LESSONS.md` (one line each). Clean `out/`.
