# Uploading and publishing in YouTube Studio (Claude in Chrome)

Use the owner's own signed-in Chrome through the Claude in Chrome extension. One upload at a time.
YouTube Studio loads slowly in a background tab: wait, and re-navigate once if the page stays blank. Do not open
Studio in a second tab while an upload dialog is open in the first (the second one may never load).

## 1. Open the upload dialog
Navigate to `youtube.studio_upload_url` from config.toml (`.../videos/upload?d=ud`), wait ~10 s, then `find`
"file-input (hidden) in Upload videos dialog" and call `file_upload` with the MP4 path (must be under 10 MB per call;
see § Big files).

## 2. Fill the details (page JavaScript)
```js
const sl = ms => new Promise(r => setTimeout(r, ms)); await sl(4000);
const boxes = [...document.querySelectorAll('ytcp-social-suggestions-textbox #textbox, #textbox[contenteditable="true"]')];
const put = (el, txt) => { el.focus(); document.execCommand('selectAll', false, null); document.execCommand('insertText', false, txt); };
put(boxes[0], 'TITLE');
put(boxes[1], 'DESCRIPTION LINE\n\n#GTA6 #GTAVI #Shorts');
document.querySelector('[name="VIDEO_MADE_FOR_KIDS_NOT_MFK"]')?.click(); await sl(800);
for (let i = 0; i < 3; i++) { document.querySelector('#next-button')?.click(); await sl(1800); }
document.querySelector('tp-yt-paper-radio-button[name="PUBLIC"]')?.click();
```
A clickable @mention (campaign rule): put the caret at the end of the title, `type` "@Handle", wait 3 s, `find` the
suggestion option for that channel and click it (it must come from Studio's @ list).

## 3. Wait for Checks, then publish
Wait about 3-4 minutes (a background `sleep 210`), then read the dialog text:
- "Checks complete. No issues found." -> click `#done-button` (publishes Public).
- "Claimed content found" -> open View details. If it says **blocked** anywhere: do NOT publish. Fix first
  (Erase song / re-cut). A monetisation-only claim under 60 s is fine.
- Anything else -> wait and read again.
The share dialog ("Video published") gives the link `youtube.com/shorts/<id>`.

## 4. Comment
Navigate to `studio.youtube.com/video/<id>/comments`, wait, click "Add a comment", `type` the question, then click the
visible "Comment" button (JS: the last visible button whose text is exactly "Comment").

## 5. Change visibility of an existing video (only when the owner asks)
`studio.youtube.com/video/<id>/edit` -> "Edit video visibility status" -> Private / Public -> Done -> Save.

## Big files (over 10 MB, e.g. a 2-minute story clip)
The browser extension sends at most 10 MB per `file_upload`. Split and re-join in the page:
```bash
split -b 9000000 -d out/shorts/BIG.mp4 out/upchunks/part_
```
```js
for (let i = 0; i < 4; i++) { const x = document.createElement('input'); x.type = 'file'; x.id = 'cc' + i;
  x.setAttribute('aria-label', 'chunk input ' + i); x.style.cssText = 'position:fixed;left:0;top:' + (i * 20) + 'px;opacity:0.01';
  document.body.appendChild(x); }
```
`find` "chunk input 0..3", `file_upload` each part into its own input, then:
```js
const parts = [0,1,2,3].map(i => document.getElementById('cc' + i).files[0]).filter(Boolean);
const f = new File(parts, 'clip.mp4', {type: 'video/mp4'});
const inp = document.querySelector('input[type=file][name=Filedata]');
const dt = new DataTransfer(); dt.items.add(f); inp.files = dt.files; inp.dispatchEvent(new Event('change', {bubbles: true}));
```
Then continue at § 2.

## Mistakes to avoid
- Clicking `#done-button` while PUBLIC is selected publishes immediately; to keep a draft, select Private first or
  close the dialog with its X.
- Never publish while Checks are still running on a campaign clip whose brief has music rules.
- Publish and submit the campaign link in one go (30-minute window).
