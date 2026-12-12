"""Bigger library, style wishes, playlist import, own songs first (12/13)."""
import json

import pytest
from fastapi.testclient import TestClient

from snaptune import itunes, picker, playlist, store
from snaptune.web import app

client = TestClient(app)
READING = {"mood": "cozy", "caption": "x", "scene": "x", "colors": ["#553322", "#221100", "#aa7744"], "energy": "low", "direction": ""}


def test_every_mood_has_thirty_songs_in_both_lists():
    for christmas in (False, True):
        data = picker._load_fallback(christmas)
        for mood, bucket in data.items():
            assert len(bucket.get("en") or []) >= 30, (christmas, mood)


def test_style_words_are_understood():
    assert picker.styles_of("something jazzy please") == {"jazz"}
    assert "hiphop" in picker.styles_of("some hip hop")
    assert {"classical", "jazz"} <= picker.styles_of("no vocals")
    assert picker.styles_of("whatever fits") == set()


def test_style_wish_leans_the_pick(monkeypatch, track):
    monkeypatch.setattr(itunes, "find", lambda t, a, limit=8, country=None: track(t, a))
    jazz = {(s["title"], s["artist"]) for s in picker._load_fallback()["cozy"]["en"] if s.get("g") == "jazz"}
    for seed in range(5):
        got = picker.pick(READING, prefs="something jazzy", seed=seed)
        assert (got["song"]["title"], got["song"]["artist"]) in jazz


SPOTIFY_HTML = '<script id="__NEXT_DATA__" type="application/json">' + json.dumps(
    {"props": {"pageProps": {"state": {"data": {"entity": {"name": "Road Trip", "trackList": [
        {"title": "Go Easy (feat. Someone)", "subtitle": "Dua Lipa, Someone"},
        {"title": "Cardigan", "subtitle": "Taylor Swift"},
    ]}}}}}}) + "</script>"


def test_spotify_embed_is_read(monkeypatch):
    monkeypatch.setattr(playlist, "_get", lambda url, want="": SPOTIFY_HTML)
    got = playlist.read("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M?si=x")
    assert got["kind"] == "spotify" and got["name"] == "Road Trip"
    assert got["songs"] == [{"title": "Go Easy", "artist": "Dua Lipa"}, {"title": "Cardigan", "artist": "Taylor Swift"}]


def test_apple_page_ids_go_through_one_lookup(monkeypatch, track):
    html = ('<meta property="og:title" content="Late Night"><script id="serialized-server-data">'
            '{"contentDescriptor":{"kind":"song","identifiers":{"storeAdamID":"111"}}}'
            '{"contentDescriptor":{"kind":"song","identifiers":{"storeAdamID":"222"}}}</script>')
    seen = {}
    monkeypatch.setattr(playlist, "_get", lambda url, want="": html)
    monkeypatch.setattr(playlist, "_lookup", lambda ids: seen.setdefault("ids", ids) and [track("A", "B")])
    got = playlist.read("https://music.apple.com/us/playlist/late-night/pl.u-abc123")
    assert seen["ids"] == ["111", "222"] and got["name"] == "Late Night" and got["songs"][0]["preview_url"]


def test_redirected_apple_page_is_refused_not_misread(monkeypatch):
    class Resp:
        status_code, text, url = 200, "<html>browse page</html>", "https://music.apple.com/cn/new"

    class Client:
        def __init__(self, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def get(self, url): return Resp()

    monkeypatch.setattr(playlist.httpx, "Client", Client)
    with pytest.raises(playlist.PlaylistError, match="region"):
        playlist.read("https://music.apple.com/us/playlist/todays-hits/pl.f4d106fed2bd41149aaacabb233eb5eb")


def test_pasted_lists_in_every_shape():
    text = "1. Blinding Lights - The Weeknd\nLevitating by Dua Lipa\nTaylor Swift: cardigan\nGo Easy\t2:58\tDua Lipa\tX\nhttps://x.y"
    assert [s["title"] for s in playlist.from_text(text)] == ["Blinding Lights", "Levitating", "cardigan", "Go Easy"]
    with pytest.raises(playlist.PlaylistError):
        playlist.read("https://www.youtube.com/playlist?list=abc")


def test_own_songs_are_picked_first_and_said_so(monkeypatch, track, jpeg):
    monkeypatch.setattr(itunes, "find", lambda t, a, limit=8, country=None: track(t, a))
    res = client.post("/api/playlist", json={"owner": "asi-me", "url": "Song One - Artist A\nSong Two - Artist B\nSong Three - Artist C"})
    assert res.status_code == 200 and res.json()["added"] == 3 and res.json()["total"] == 3
    again = client.post("/api/playlist", json={"owner": "asi-me", "url": "Song One - Artist A"})
    assert again.json()["added"] == 0  # no duplicates
    body = client.post("/api/moment", data={"owner": "asi-me"}, files={"image": ("p.jpg", jpeg(), "image/jpeg")}).json()
    assert body["source"] == "yours" and body["song"]["title"].startswith("Song")
    assert body["why"].startswith("From your own playlist.")
    other = client.post("/api/moment", data={"owner": "asi-someone-else"}, files={"image": ("p.jpg", jpeg(), "image/jpeg")}).json()
    assert other["source"] != "yours"
    assert client.get("/api/playlist", params={"owner": "asi-me"}).json()["total"] == 3
    assert client.post("/api/playlist/clear", json={"owner": "asi-me"}).json()["removed"] == 3


def test_christmas_mode_only_takes_christmas_songs_from_your_list(monkeypatch, track):
    monkeypatch.setattr(itunes, "find", lambda t, a, limit=8, country=None: track(t, a))
    own = [{"title": "Cardigan", "artist": "Taylor Swift"}, {"title": "Christmas Tree Farm", "artist": "Taylor Swift"}]
    got = picker.pick(READING, own=own, christmas=True, seed=3)
    assert got["source"] == "yours" and got["song"]["title"] == "Christmas Tree Farm"
    assert all(a["title"] != "Cardigan" for a in got["alternatives"])
    plain = picker.pick(READING, own=[{"title": "Cardigan", "artist": "Taylor Swift"}], christmas=True, seed=3)
    assert plain["source"] == "christmas"


def test_bad_import_answers_plainly():
    assert client.post("/api/playlist", json={"owner": "asi-x", "url": ""}).status_code == 400
    assert client.post("/api/playlist", json={"url": "A - B"}).status_code == 400
    assert store.own_songs("asi-x") == []


def test_model_config_is_generic(monkeypatch):
    from snaptune.config import settings

    assert not settings().has_model
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("LLM_MODEL", "some-model")
    cfg = settings()
    assert cfg.has_model and cfg.llm_base_url == "https://example.com/v1/" and cfg.llm_model == "some-model"
    monkeypatch.delenv("LLM_API_KEY")
    monkeypatch.delenv("LLM_BASE_URL")
    monkeypatch.setenv("NEBIUS_API_KEY", "old")
    assert settings().has_model and "nebius" in settings().llm_base_url  # old names still work
