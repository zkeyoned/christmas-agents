"""Bring your own songs: import a playlist into one person's candidates (12/13).

Accepted input, all without logging in anywhere:
- Apple Music public playlist link (music.apple.com/.../playlist/...): the page lists the song ids; one iTunes
  lookup turns up to 200 of them into playable tracks with 30-second previews.
- Spotify public playlist / album link (open.spotify.com/playlist/...): the public embed page lists titles and
  artists (up to about 100). They are checked against iTunes lazily, when the picker reaches them.
- Pasted text, one song per line: "Title - Artist", "Title — Artist", "Title by Artist" or "Artist: Title".
  This covers any other app (NetEase, QQ Music, YouTube Music...): copy the song list, paste it.

Imported songs go into the person's own pool; the picker tries those first (picker.pick(own=...)).
"""
from __future__ import annotations

import json
import re

import httpx

from . import itunes
from .config import settings

MAX_SONGS = 200
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
APPLE = re.compile(r"^https?://(?:embed\.)?music\.apple\.com/[a-z]{2}/(playlist|album)/[^?#\s]*?/((?:pl\.)?[\w.-]+)", re.I)
SPOTIFY = re.compile(r"^https?://open\.spotify\.com/(?:intl-[a-z]+/)?(playlist|album)/([A-Za-z0-9]{10,40})", re.I)
LOOKUP_URL = "https://itunes.apple.com/lookup"


class PlaylistError(ValueError):
    """The link can't be read (not public, wrong kind of link, site unreachable)."""


def _get(url: str, want: str = "") -> str:
    """want：最终地址里必须还带着这个 id，否则说明被跳到别的页面了（比如在中国大陆访问美区歌单会跳到 /cn/new）。"""
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True, headers={"User-Agent": UA, "Accept-Language": "en-US,en"}) as client:
            resp = client.get(url)
    except httpx.HTTPError as exc:
        raise PlaylistError("Couldn't reach that playlist right now. Try again in a moment.") from exc
    if resp.status_code == 404:
        raise PlaylistError("That playlist wasn't found. Is it public?")
    if resp.status_code != 200:
        raise PlaylistError(f"That playlist page answered with HTTP {resp.status_code}.")
    if want and want not in str(resp.url):
        raise PlaylistError(REGION_MSG)
    return resp.text


REGION_MSG = ("Apple Music didn't show us that playlist from our server's region. Paste the songs instead: in Apple Music, "
              "open the playlist, select all songs, copy, and paste them here.")


def _lookup(ids: list[str]) -> list[dict]:
    """iTunes lookup by id, up to 200 per call; only tracks with a preview come back."""
    out: list[dict] = []
    country = settings().itunes_country
    for i in range(0, len(ids), 200):
        chunk = ids[i : i + 200]
        itunes._throttle()
        try:
            with httpx.Client(timeout=15.0, headers={"User-Agent": "Snaptune/1.0"}) as client:
                resp = client.get(LOOKUP_URL, params={"id": ",".join(chunk), "entity": "song", "country": country})
            data = resp.json() if resp.status_code == 200 else {}
        except (httpx.HTTPError, ValueError) as exc:
            raise itunes.ItunesError("The music catalog is unreachable right now.") from exc
        for item in data.get("results") or []:
            if isinstance(item, dict) and item.get("wrapperType") == "track" and item.get("previewUrl"):
                out.append(itunes.shape(item))
    return out


def from_apple(url: str) -> tuple[str, list[dict]]:
    m = APPLE.match(url)
    html = _get(url, want=m.group(2) if m else "")
    m = re.search(r'<script[^>]*id="serialized-server-data"[^>]*>(.*?)</script>', html, re.S)
    raw = m.group(1) if m else html
    ids = list(dict.fromkeys(re.findall(r'"kind":"song"[^}]*?"storeAdamID":"(\d+)"', raw)))
    if not ids:  # older page shape: song links carry ?i=<id>
        ids = list(dict.fromkeys(re.findall(r"[?&]i=(\d{6,})", html)))
    if not ids:
        raise PlaylistError("Couldn't find any songs on that Apple Music page. Is the playlist public?")
    name = _title(html, " - Apple Music")
    return name, _lookup(ids[:MAX_SONGS])


def from_spotify(kind: str, pid: str) -> tuple[str, list[dict]]:
    html = _get(f"https://open.spotify.com/embed/{kind}/{pid}")
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise PlaylistError("Couldn't read that Spotify link. Is the playlist public?")
    try:
        data = json.loads(m.group(1))
    except ValueError as exc:
        raise PlaylistError("Couldn't read that Spotify link.") from exc
    entity = _find_key(data, "entity") or {}
    tracks = entity.get("trackList") or _find_key(data, "trackList") or []
    songs = []
    for t in tracks[:MAX_SONGS]:
        title = _strip_feat(str(t.get("title") or ""))
        artist = re.split(r",\s*", str(t.get("subtitle") or "").replace(" ", " "))[0].strip()
        if title:
            songs.append({"title": title, "artist": artist})
    if not songs:
        raise PlaylistError("That Spotify playlist looks empty or private.")
    return str(entity.get("name") or entity.get("title") or "Spotify playlist"), songs


LINE = [
    re.compile(r"^\s*(?:\d+[.)]\s*)?(?P<t>.+?)\s+[-–—]\s+(?P<a>.+?)\s*$"),
    re.compile(r"^\s*(?:\d+[.)]\s*)?(?P<t>.+?)\s+by\s+(?P<a>.+?)\s*$", re.I),
    re.compile(r"^\s*(?:\d+[.)]\s*)?(?P<a>[^:]{1,60}):\s*(?P<t>.+?)\s*$"),
]


DURATION = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?$")


def from_text(text: str) -> list[dict]:
    songs = []
    for line in text.splitlines():
        if "\t" in line:  # 从 Apple Music / iTunes 里全选复制出来的：歌名\t时长\t歌手\t专辑…
            cells = [c.strip() for c in line.split("\t") if c.strip()]
            rest = [c for c in cells[1:] if not DURATION.match(c)]
            if cells and rest:
                songs.append({"title": _strip_feat(cells[0]), "artist": rest[0]})
                continue
        line = line.strip().strip("•*·")
        if not line or line.startswith(("http://", "https://")):
            continue
        for rx in LINE:
            m = rx.match(line)
            if m:
                songs.append({"title": _strip_feat(m.group("t").strip(' "“”')), "artist": m.group("a").strip(' "“”')})
                break
    return songs[:MAX_SONGS]


def read(source: str) -> dict:
    """Any of the three inputs → {kind, name, songs}; songs with preview_url are already verified."""
    source = (source or "").strip()
    if not source:
        raise PlaylistError("Paste a playlist link, or a list of songs (one per line, like `Title - Artist`).")
    first = source.split()[0]
    m = APPLE.match(first)
    if m:
        name, songs = from_apple(first)
        kind = "apple"
    elif SPOTIFY.match(first):
        sm = SPOTIFY.match(first)
        name, songs = from_spotify(sm.group(1).lower(), sm.group(2))
        kind = "spotify"
    elif re.match(r"^https?://", first):
        raise PlaylistError("I can read public Apple Music and Spotify playlists. For other apps, paste the song list instead (one per line, like `Title - Artist`).")
    else:
        songs, name, kind = from_text(source), "Pasted list", "text"
        if not songs:
            raise PlaylistError("I couldn't read any songs there. Put one per line, like `Title - Artist`.")
    if not songs:
        raise PlaylistError("None of those songs have a preview on Apple Music, so I can't play them.")
    return {"kind": kind, "name": name[:80], "songs": songs[:MAX_SONGS]}


def _title(html: str, suffix: str = "") -> str:
    m = (re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', html)
         or re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:title"', html)
         or re.search(r"<title>(.*?)</title>", html, re.S))
    t = re.sub(r"\s+", " ", m.group(1)).strip() if m else "Playlist"
    t = t.replace("&amp;", "&").replace("&#39;", "'").replace("&quot;", '"').replace("\u200e", "").replace("\u200f", "")
    return t.split(suffix)[0].strip() if suffix and suffix in t else t


def _strip_feat(title: str) -> str:
    return re.sub(r"\s*[\(\[](?:feat|ft|with)\.?\s[^\)\]]*[\)\]]", "", title, flags=re.I).strip()


def _find_key(obj, key):
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            r = _find_key(v, key)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = _find_key(v, key)
            if r is not None:
                return r
    return None
