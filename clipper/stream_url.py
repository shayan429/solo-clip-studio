"""Live stream URL without Streamlink (Windows Application Control blocks its crypto library on this PC).
Returns the list of ffmpeg inputs. Twitch: the public web GraphQL playback token + usher playlist, best variant
(source 1080p60, one muxed input). YouTube: yt-dlp module, 1080p60 video + audio playlists; record them with
ffmpeg -copyts so both keep YouTube's own timestamps (without it the voice drifts off the lips).     python stream_url.py <url>"""
import json
import random
import re
import subprocess
import sys
import urllib.parse
import urllib.request

CID = "kimne78kx3ncx6brgo4mv6wki5h1ko"  # Twitch's public web client id
Q = ("query PlaybackAccessToken_Template($login: String!, $isLive: Boolean!, $vodID: ID!, $isVod: Boolean!, "
     "$playerType: String!) { streamPlaybackAccessToken(channelName: $login, params: {platform: \"web\", "
     "playerBackend: \"mediaplayer\", playerType: $playerType}) @include(if: $isLive) { value signature } "
     "videoPlaybackAccessToken(id: $vodID, params: {platform: \"web\", playerBackend: \"mediaplayer\", "
     "playerType: $playerType}) @include(if: $isVod) { value signature } }")


def twitch(login):
    body = json.dumps({"operationName": "PlaybackAccessToken_Template", "query": Q, "variables": {
        "isLive": True, "login": login, "isVod": False, "vodID": "", "playerType": "site"}}).encode()
    req = urllib.request.Request("https://gql.twitch.tv/gql", body, {"Client-ID": CID, "Content-Type": "application/json"})
    tok = json.load(urllib.request.urlopen(req, timeout=20))["data"]["streamPlaybackAccessToken"]
    if not tok:
        return None
    q = urllib.parse.urlencode({"sig": tok["signature"], "token": tok["value"], "allow_source": "true",
                                "allow_audio_only": "true", "fast_bread": "true", "p": random.randint(0, 999999),
                                "player_backend": "mediaplayer", "playlist_include_framerate": "true",
                                "supported_codecs": "avc1"})
    master = urllib.request.urlopen(f"https://usher.ttvnw.net/api/channel/hls/{login}.m3u8?{q}", timeout=20).read().decode()
    best, bw = None, -1
    lines = master.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("#EXT-X-STREAM-INF") and "audio_only" not in line:
            b = int(re.search(r"BANDWIDTH=(\d+)", line).group(1))
            if b > bw:
                best, bw = lines[i + 1], b
    return best


def youtube(url):
    """1080p60 video + audio playlists (YouTube live has no muxed format any more)."""
    r = subprocess.run([sys.executable, "-m", "yt_dlp", "-g", "-f", "bv*[height>1080]+234/312+234/301+234/311+234/96/95", "--no-warnings",
                        url], capture_output=True, text=True)
    urls = r.stdout.strip().splitlines() if r.returncode == 0 else []
    return urls or None


def stream_url(url):
    m = re.search(r"twitch\.tv/([A-Za-z0-9_]+)", url)
    try:
        if m:
            u = twitch(m.group(1).lower())
            return [u] if u else None
        return youtube(url)
    except Exception as e:
        print(f"stream url error: {e}", file=sys.stderr)
        return None


if __name__ == "__main__":
    print(stream_url(sys.argv[1]))
