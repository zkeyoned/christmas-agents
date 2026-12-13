import asyncio
import json
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import snaptune_brain as b  # noqa: E402

SONG = {"title": "Banana Pancakes", "artist": "Jack Johnson", "preview_url": "https://audio.example/p.m4a"}


def moment(mid: str) -> dict:
    return {"id": mid, "song": SONG, "why": "Warm light, slow morning.", "alternatives": [SONG, SONG],
            "moment_url": f"https://s.example/m/{mid}", "poster_url": f"https://s.example/m/{mid}/poster.png",
            "journal_url": "https://s.example/j/tok", "manage_url": f"https://s.example/m/{mid}?o=key{mid}"}


def run(state, text, images, seen):
    def handler(req: httpx.Request):
        seen.append((req.method, req.url.path, req.content[:2000]))
        if req.url.path == "/api/moment":
            return httpx.Response(200, json=moment("m1"))
        if req.url.path.endswith("/another"):
            return httpx.Response(200, json=moment("m2"))
        if req.url.path.endswith("/use"):
            return httpx.Response(200, json=moment("m1"))
        return httpx.Response(404, json={"error": "nope"})

    async def go():
        async with httpx.AsyncClient(base_url="https://s.example", transport=httpx.MockTransport(handler)) as c:
            return await b.step(state, "agent1qperson", text, images, "https://s.example", client=c)
    return asyncio.run(go())


def test_photo_in_gives_song_why_preview_and_poster():
    seen = []
    state, reply = run({}, "something jazzy", [b"\xff\xd8fakejpeg"], seen)
    assert "**Banana Pancakes** — Jack Johnson" in reply and "Warm light" in reply
    assert "Open your photo with its song" in reply and "30-second audio" in reply and "poster.png" in reply and "Also fits" in reply
    method, path, body = seen[0]
    assert path == "/api/moment" and b"jazzy" in body and b"asi-" in body and b"agent1qperson" not in body
    assert state["last"] == "m1" and state["key"] == "keym1"


def test_follow_ups_use_the_last_photo():
    seen = []
    state, _ = run({}, "", [b"x"], seen)
    state, reply = run(state, "another", [], seen)
    assert seen[-1][1] == "/api/moment/m1/another" and state["last"] == "m2"
    state, reply = run(state, "2", [], seen)
    assert seen[-1][1] == "/api/moment/m2/use" and b"index" in seen[-1][2]
    state, reply = run(state, "journal", [], seen)
    assert "/j/tok" in reply and "/recap" in reply


def test_nothing_to_act_on():
    _, reply = run({}, "hi", [], [])
    assert "Send me a photo" in reply
    _, reply = run({}, "another", [], [])
    assert "photo first" in reply


def test_owner_is_anonymous_and_stable():
    assert b.owner_of("agent1qabc") == b.owner_of("agent1qabc") != b.owner_of("agent1qxyz")
    assert "agent1q" not in b.owner_of("agent1qabc")


def test_christmas_words():
    assert b.wants_christmas("make it Christmas") is True
    assert b.wants_christmas("not christmas please") is False
    assert b.wants_christmas("something warm") is None


def test_playlist_link_imports_songs():
    seen = []

    def handler(req):
        seen.append((req.url.path, req.content))
        return httpx.Response(200, json={"ok": True, "kind": "apple", "name": "Late Night", "found": 25, "added": 25, "total": 25,
                                         "sample": ["Song A — X", "Song B — Y"]})

    async def go():
        async with httpx.AsyncClient(base_url="https://s.example", transport=httpx.MockTransport(handler)) as c:
            return await b.step({}, "agent1qperson", "use my playlist https://music.apple.com/us/playlist/late-night/pl.u-abc123", [], "https://s.example", client=c)
    state, reply = asyncio.run(go())
    assert seen[0][0] == "/api/playlist" and b"pl.u-abc123" in seen[0][1] and b"asi-" in seen[0][1]
    assert "Imported 25 songs" in reply and "Late Night" in reply and state["songs"] == 25


def test_playlist_name_is_not_christmas_mode():
    assert b.wants_christmas("https://music.apple.com/us/playlist/christmas-classics/pl.x") is None
