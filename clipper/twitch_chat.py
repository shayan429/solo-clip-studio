"""Log Twitch chat activity (anonymous read-only login, no account, no token) so live_moments.py can see when chat
explodes.   python -u twitch_chat.py <channel>
Writes one line per message to <LIVE_BASE>/chat_<channel>.log: "epoch<TAB>user-hash<TAB>reaction(0/1)".
No names and no message text are stored: the user is an 8-character hash (so one spammer counts once), the text
only becomes a 1 when it is a viewer reaction (idea from GTA Auto Clipper, MIT: lol, lmao, KEKW, 💀, clip it ...).
Old logs (time only) are still read by live_moments.py."""
import hashlib
import os
import re
import socket
import sys
import time

REACTION = re.compile(
    r"\b(?:lol|lmao|lmfao|rofl|wtf|omg|no way|clip it|clip that|insane|crazy|rip|bruh|that was close|"
    r"what just happened|holy (?:shit|crap)|lul|kekw|pog|poggers|pogchamp|monkas|omegalul|w+|l+|aint no way)\b|"
    r"😂|🤣|💀|😱|😮|🔥|‼️", re.I)
ch = sys.argv[1].lower()
log = os.path.join(os.environ.get("LIVE_BASE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out")), f"chat_{ch}.log")
while True:
    try:
        s = socket.create_connection(("irc.chat.twitch.tv", 6667), timeout=300)
        s.sendall(f"NICK justinfan{int(time.time()) % 100000}\r\nJOIN #{ch}\r\n".encode())
        buf = b""
        with open(log, "a", encoding="utf-8") as f:
            while True:
                data = s.recv(65536)
                if not data:
                    break
                buf += data
                *lines, buf = buf.split(b"\r\n")
                for line in lines:
                    if line.startswith(b"PING"):
                        s.sendall(line.replace(b"PING", b"PONG", 1) + b"\r\n")
                    elif b" PRIVMSG " in line:
                        txt = line.decode("utf-8", "replace")
                        nick = txt[1:txt.find("!")] if txt.startswith(":") and "!" in txt else "?"
                        msg = txt.split(" :", 1)[1] if " :" in txt else ""
                        user = hashlib.sha1(nick.encode()).hexdigest()[:8]
                        f.write(f"{time.time():.1f}\t{user}\t{int(bool(REACTION.search(msg)))}\n")
                f.flush()
    except Exception as e:
        print(f"{time.strftime('%H:%M:%S')} chat reconnect: {e}", flush=True)
        time.sleep(10)
