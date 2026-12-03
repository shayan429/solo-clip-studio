# Lessons (add one line per lesson, newest first)

- A Short over 60 s with any Content ID claim is blocked worldwide; game endings and credits contain licensed songs.
  Studio > Claims > Take action > Erase song fixed it in about 10 minutes and kept the speech.
- Content Rewards refuses a submit more than 30 minutes after the clip went public. Publish and submit together;
  never publish right before the session might end.
- Background processes die when the session or PC restarts: check recorders at the start of every session.
- Whisper timestamps drift over a 10-minute piece; transcribe each 60 s clip itself (done by live_moments.py).
- Whisper also transcribes in-game NPC lines and off-screen talk; read the captions before every upload.
- Voice detection (VAD) can drop whole lines under game music; for captions use no VAD and
  condition_on_previous_text=False, or hand-checked words (`--words`).
- Kill only the exact process you mean (match the full command line); a broad pattern killed other downloads.
- A waiting loop that searches process command lines must not match its own command line.
- Twitch ad breaks and pause menus score high on loudness; the still-screen check skips them, but look at frames.
- Dark night scenes and tiny subjects make weak Shorts; punch in or pick a brighter moment.
- Adult-themed in-game scenes (e.g. a parody film shoot) are not worth the risk for streamer campaigns.
- The browser extension uploads at most 10 MB per file; split + re-join in the page for bigger, sharper files.
- Keep the gameplay crop off side webcams and follower-counter / alert overlays.
- Campaign briefs can forbid links in captions; a clickable @mention is still allowed when it is not a URL.
