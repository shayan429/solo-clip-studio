# House style: moments, hooks, editing, titles, captions, sound

Everything here was learned on a live GTA 6 Shorts channel. Follow it on every clip; improve it in `LESSONS.md`.

## 1. Moment test (pick)

A moment is worth a Short only if all are true:
1. **A clear payoff you can see**: something happens on screen (a jump, a crash, a chase, a discovery, a twist) or a
   big, real reaction to it. Random driving, menus, ad breaks, loading screens and long cutscene talk fail.
2. **The streamer reacts out loud** (laugh, scream, "no way", "this game is so good") within a few seconds of it.
3. **It is NEW or surprising** to a viewer: a GTA 6 feature, a detail nobody expected, a funny fail, an emotional
   story beat (an ending), the streamer's personality (trolling, rage, joy).
4. **It is understandable without context** in the first 2 seconds, and the whole story fits in 13 to 35 s
   (longer only for a story like an ending, up to 3 min, see § 8).
5. **The picture is clear**: bright enough, the subject big enough (or punch in with `--zoom`).
6. **Safe**: no sexual content, no real-life injury, no hate; brand-safe for the campaign.

Always read the transcript of the clip itself and look at frames before cutting: the moment finder's text can be
NPC dialogue or the streamer talking about something off screen (food, chat), not what the game shows.

## 2. Hook (first 1-2 seconds)

- **Cold open**: open on the payoff (`--cold START:DUR`, 1.5-2.4 s), then play the story from its start. The first
  frame must be the most striking frame of the clip; the first word heard by ~0.5 s.
- The cold-open slice must have clean, clear speech (its captions show first); never open on a garbled line.
- If the payoff happens in the first 0.5 s of the story anyway, skip `--cold` (the story is its own hook).
- Hook / title text is short (about 7 words of meaning), names the streamer, and says what happens.

## 3. Layout (vertical 1080x1920, never cropped, full 9:16)

- **Split screen**: the streamer's facecam fills the top third (`--top 680`), the gameplay fills the rest.
  A small webcam is enlarged at most 2x (`--max-zoom 2`) on a blurred copy of itself; never stretch it further.
- **Title box**: black, slightly see-through box on the seam with the one-line story title in white bold
  (2 lines max), streamer name first, one emoji at the end.
- Measure each streamer's webcam once (`--cam w:h:x:y` on a 1920x1080 frame); keep follower counters, alerts and
  sub goals OUT of the crop. `--cam auto` finds a face; check its box before trusting it.
- Gameplay crop: centred on the action (`--game-x`), or `--game-x auto` to follow the player. The crop never reaches
  into a side webcam (the renderer clamps it).
- `--layout fill` (gameplay full screen) only for streams with no useful facecam.
- No channel logo, watermark or extra labels, EXCEPT what a campaign brief requires (e.g. its logo overlay all clip
  long: `--logo PNG:640:40`, top centre).

## 4. Captions (synced to the voice)

- One phrase at a time (up to 3 words / 18 letters, one line), centred under the title box.
- **Each word appears the moment it is spoken**: the word being said is yellow with a small bounce, words already
  said are white, words not said yet are invisible. Never show a phrase before it is spoken.
- UPPERCASE, bold, black outline. No commas or full stops (`?` and `!` stay). Swear words masked (`F***`).
- Read every caption before upload. Whisper mishears names, game words and NPC lines: fix with `--fix "wrong=right"`
  or give hand-checked words with `--words words.json` (needed for multi-piece edits). Drop garbled words.
- For multi-piece edits, transcribe each piece on its own (short audio = accurate), then join.

## 5. Cuts and pacing

- Prefer **one continuous take** of 15-35 s. Cut only in a pause, never mid-word or mid-sentence (`--snap` moves the
  start onto a word). Never chop speech so the streamer sounds broken.
- Multi-piece edits (stories, endings): every piece starts and ends on a whole sentence (pad 0.1-0.2 s); remove only
  dead silence and repeats; keep the story order.
- Punch in (`--zoom "S-E:1.4:x:y"`) when the subject is small (an animal, a plane far away), only while it matters.
- Never end on dead air: end on the payoff, the reaction, or a line that loops back to the start.

## 6. Sound

- The streamer's voice first and clear; loudness normalised (the renderer does -14 LUFS).
- **Funny / chaotic** clip: at most 1-3 sound effects, each on a real beat (a fail, a reveal); never on every cut.
- **Emotional** clip (an ending, a sad story beat): no memes and no meme sounds; a soft music bed under the voice
  (e.g. a cinematic piano / Interstellar-style track) at about -19 dB, ducked by the voice (`tools/audio_mix.py`).
- Pure gameplay + streamer talk: no music unless it clearly helps.
- A campaign that bans music: no music. Never pitch / speed a song to dodge Content ID.
- **Content ID**: a Short UNDER 60 s with a music claim only loses earnings; a Short OVER 60 s with any claim is
  BLOCKED worldwide. Game endings and credits contain licensed songs. Fix a block with Studio > Claims > Take action >
  Erase song (keeps speech), or stay under 60 s.

## 7. Titles, descriptions, comments

- Title: `<Streamer> <does / finds / reacts to> <the thing> In GTA 6 <emoji>`, Title Case, 40-80 characters,
  literally true, no commas or full stops. Examples: "xQc Hits A Massive Stunt Jump In GTA 6 🚀",
  "Typical Gamer Spots A Crop Duster In GTA 6 ✈️", "IShowSpeed Reacts To The Full GTA 6 Ending After 52 Hours Without Sleep 😭".
- Campaign clips: the campaign's required @mention (picked from Studio's @ list so it is a clickable mention), caption
  line and hashtags exactly as the brief says; no links if the brief forbids them.
- Description: one keyword-rich line saying what happens, an empty line, 4-5 hashtags (#GTA6 #GTAVI #<Streamer>
  #GTA6Gameplay #Shorts or the campaign's).
- Right after publishing, post one comment that asks a real question about the clip ("Would you try this jump in
  GTA 6 🚀"), from the channel (Studio > Comments).

## 8. Long story clips (endings, big missions)

- A to Z: the setup line, the event itself uncut, the streamer's full first reaction, then a short epilogue / closing
  line. Trim silence, not story. Keep it under 3 minutes (Shorts limit); aim for 1:30-2:30.
- Use the soft music bed; check Content ID before publishing (see § 6).
- Over 10 MB to upload: see `STUDIO_UPLOAD.md` § Big files.

## 9. Viewer check (before every upload)

Watch the contact sheet and read the caption list as a stranger scrolling:
1. Do I know what is happening in the first 2 s?  2. Is there a reason to keep watching?  3. Is the payoff on screen?
4. Captions right and in sync?  5. Picture clear, webcam crop clean (no counters / alerts)?  6. Title true?
Score out of 10; ship only at 8+. Otherwise re-cut, re-crop, fix captions, or pick another moment.

## 10. Cadence

- 3-4 strong Shorts a day beats 10 weak ones. Post in the US peak slots from `config.toml`, at least 45 minutes apart.
- Publish straight to Public (no Studio schedule) unless the owner says otherwise.
