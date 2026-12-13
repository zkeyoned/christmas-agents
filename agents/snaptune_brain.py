"""What the Snaptune agent does: a photo comes in, a song goes out.

It calls the Snaptune service over HTTP (the same service behind the website), so what the agent
hands back in chat is the real thing: a song picked for that photo, why it fits, a 30-second
preview, a page to play it on and a poster to share.
"""
from __future__ import annotations

import hashlib
import re

import httpx

HELP = (
    "Send me a photo and I'll find the song that fits it — with a 30-second preview, a line on why it fits, "
    "and a poster you can share.\n\n"
    "- Attach a photo (or paste a link to one)\n"
    "- Add a wish if you like: `something jazzy`, `no vocals`, `make it Christmas`\n"
    "- Paste a public Apple Music or Spotify playlist link (or a list of songs, one per line) and I'll pick from *your* songs first\n"
    "- Then: `another` for a different song, `1`/`2`/`3` to take one of the runners-up, `journal` for everything you've saved"
)
URL = re.compile(r"https?://\S+", re.I)
PLAYLIST = re.compile(r"https?://(?:music\.apple\.com/\S*/playlist/|open\.spotify\.com/(?:[a-z-]+/)?playlist/|embed\.music\.apple\.com/\S*/playlist/)\S+", re.I)
TIMEOUT = httpx.Timeout(40.0, connect=10.0)


def owner_of(sender: str) -> str:
    """A stable, anonymous journal name for one chat partner (their address never leaves the agent)."""
    return "asi-" + hashlib.sha256(sender.encode()).hexdigest()[:12]


def wants_christmas(text: str) -> bool | None:
    low = URL.sub(" ", text).lower()       # a playlist called christmas-classics is not a request for Christmas mode
    if re.search(r"\b(not|no|non)[- ]?(christmas|xmas|holiday)\b", low):
        return False
    if re.search(r"\b(christmas|xmas|holiday|festive|carol)\b", low):
        return True
    return None


def prefs_of(text: str) -> str:
    """The words that describe the music wanted, with links and command words taken out."""
    rest = URL.sub(" ", text)
    rest = re.sub(r"\b(another|different|next|journal|history|help|please|song|music|for this( photo| picture)?|here('s| is)|pick|find|give me|make it)\b", " ", rest, flags=re.I)
    return re.sub(r"\s+", " ", rest).strip(" ,.!:;-")[:120]


def describe(m: dict, first: bool = True) -> str:
    song = m["song"]
    lines = [
        f"### 🎧 [Open your photo with its song]({m['moment_url']})",
        "_Your photo, the song playing over it, why it fits, and a poster to share — one page, made for this photo._",
        "",
        f"**{song['title']}** — {song['artist']}",
        f"_{m['why']}_" if m.get("why") else f"_{m.get('caption', '')}_",
        "",
        f"![your photo with its song]({m['poster_url']}?fmt=square)",
        "",
        (f"[Share the poster]({m['poster_url']}?fmt=story)"
         + (f" · [just the 30-second audio]({song['preview_url']})" if song.get("preview_url") else "")),
    ]
    alts = m.get("alternatives") or []
    if alts:
        lines += ["", "Also fits:"] + [f"{i}. {a['title']} — {a['artist']}" for i, a in enumerate(alts[:3], 1)]
    lines += ["", "Say `another` for a different pick, a number to take a runner-up, or send the next photo." if first
              else "`another`, a number, `journal`, or the next photo."]
    return "\n".join(line for i, line in enumerate(lines) if line or (i and lines[i - 1]))


def _local(url: str) -> bool:
    return bool(re.match(r"https?://(127\.0\.0\.1|localhost|\[::1\])(:|/|$)", url))


async def _fetch_image(client: httpx.AsyncClient, url: str) -> bytes | None:
    try:
        # a machine-wide HTTP proxy must not swallow requests to this machine itself
        async with httpx.AsyncClient(timeout=TIMEOUT, trust_env=not _local(url)) as fetcher:
            r = await fetcher.get(url, follow_redirects=True, headers={"User-Agent": "snaptune-agent"})
        if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/") and len(r.content) <= 10 * 1024 * 1024:
            return r.content
    except httpx.HTTPError:
        pass
    return None


def _problem(r: httpx.Response) -> str:
    try:
        return str(r.json().get("error") or "")
    except ValueError:
        return ""


async def step(state: dict | None, sender: str, text: str, images: list[bytes], base_url: str,
               client: httpx.AsyncClient | None = None) -> tuple[dict, str]:
    """One turn. `client` is injectable so tests can run it against the app in-process."""
    state = dict(state or {})
    low = text.strip().lower()
    owner = owner_of(sender)
    own = client is None
    client = client or httpx.AsyncClient(base_url=base_url, timeout=TIMEOUT, trust_env=not _local(base_url))
    try:
        if not images and (not low or re.fullmatch(r"(hi|hello|hey|help|\?|start|menu|what can you do\??)[.! ]*", low)):
            return state, HELP

        xmas = wants_christmas(text)
        if xmas is not None:
            state["xmas"] = xmas

        pl = PLAYLIST.search(text)
        if pl and not images:
            r = await client.post("/api/playlist", data={"owner": owner, "url": pl.group(0).rstrip(").,")})
            if r.status_code != 200:
                return state, _problem(r) or "I couldn't read that playlist. Make sure it's public, then paste the link again."
            got = r.json()
            state["songs"] = got.get("total", 0)
            sample = "\n".join(f"- {x}" for x in got.get("sample", []))
            name = f" from **{got['name']}**" if got.get("name") else ""
            return state, (f"Imported {got.get('added', 0)} songs{name} — you now have {got.get('total', 0)} of your own.\n\n{sample}\n\n"
                           "From now on I'll pick from your songs first. Send a photo to try it.")

        songs = [ln for ln in text.splitlines() if re.search(r"\S\s*[—–-]\s*\S|\bby\b|\t", ln)]
        if not images and not URL.search(text) and len(songs) >= 3:
            r = await client.post("/api/playlist", data={"owner": owner, "text": text})
            if r.status_code != 200:
                return state, _problem(r) or "I couldn't read those songs. One per line, like `Holocene — Bon Iver`."
            got = r.json()
            state["songs"] = got.get("total", 0)
            return state, (f"Added {got.get('added', 0)} of the {got.get('found', 0)} songs I could find — you now have {got.get('total', 0)} of your own. "
                           "I'll pick from them first. Send a photo to try it.")

        if not images:
            link = URL.search(text)
            if link:
                data = await _fetch_image(client, link.group(0).rstrip(").,"))
                if not data:
                    return state, "I couldn't read an image at that link. Attach the photo here, or paste a direct link to a .jpg or .png."
                images = [data]

        if images:
            files = {"image": ("photo.jpg", images[0], "application/octet-stream")}
            form = {"owner": owner, "prefs": prefs_of(text), "christmas": "1" if state.get("xmas") else ""}
            r = await client.post("/api/moment", data=form, files=files)
            if r.status_code != 200:
                return state, _problem(r) or "I couldn't pick a song for that photo just now. Try again in a moment."
            m = r.json()
            state.update(last=m["id"], key=(m.get("manage_url") or "").partition("?o=")[2], journal=m["journal_url"])
            extra = "\n\n_You sent a few photos — I took the first. Send the others one at a time._" if len(images) > 1 else ""
            return state, describe(m) + extra

        last = state.get("last")
        if re.search(r"\b(journal|history|saved|recap|all my)\b", low):
            if not state.get("journal"):
                return state, "Nothing saved yet — send me a photo first."
            return state, f"[Your journal]({state['journal']}) — every photo and its song. [Your recap]({state['journal']}/recap) turns them into one shareable card."
        if not last:
            return state, "Send me a photo first — attach one here or paste a link to it. Say `help` for what I can do."

        if re.search(r"\b(another|different|next|again|else|change|skip|nah|nope)\b", low) or xmas is not None:
            if xmas is not None:
                # switching Christmas mode means picking again from the other catalogue, from the stored photo
                img = await client.get(f"/img/{last}.jpg")
                if img.status_code == 200:
                    r = await client.post("/api/moment", data={"owner": owner, "prefs": prefs_of(text), "christmas": "1" if xmas else ""},
                                          files={"image": ("photo.jpg", img.content, "image/jpeg")})
                else:
                    r = img
            else:
                r = await client.post(f"/api/moment/{last}/another")
            if r.status_code != 200:
                return state, _problem(r) or "I couldn't find another one right now. Try again in a moment."
            m = r.json()
            state.update(last=m["id"], key=(m.get("manage_url") or "").partition("?o=")[2] or state.get("key", ""))
            return state, describe(m, first=False)

        pick = re.fullmatch(r"\D*([1-3])\D*", low)
        if pick:
            r = await client.post(f"/api/moment/{last}/use", data={"index": int(pick.group(1)) - 1, "key": state.get("key", "")})
            if r.status_code != 200:
                return state, _problem(r) or "I couldn't switch to that one."
            return state, describe(r.json(), first=False)

        return state, "I didn't catch that. Send a photo, or say `another`, `1`/`2`/`3`, `make it Christmas`, or `journal`."
    finally:
        if own:
            await client.aclose()
