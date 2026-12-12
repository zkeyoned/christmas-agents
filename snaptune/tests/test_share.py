"""P1.5「好分享」：海报、本人/访客、圣诞模式、换主歌、回顾页。"""
import io
import sqlite3

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from snaptune import itunes, picker, poster, store, why
from snaptune.web import app


@pytest.fixture
def live_itunes(monkeypatch, track):
    monkeypatch.setattr(itunes, "find", lambda t, a, limit=8, country=None: track(t, a))


def new_client() -> TestClient:
    """每个角色一个独立的客户端（各自的 cookie）。"""
    return TestClient(app, follow_redirects=False)


def post_moment(client, jpeg_bytes, owner, **extra):
    data = {"owner": owner, "prefs": ""}
    data.update(extra)
    res = client.post("/api/moment", data=data, files={"image": ("photo.jpg", jpeg_bytes, "image/jpeg")})
    assert res.status_code == 200, res.text
    return res.json()


def png_size(content: bytes) -> tuple[int, int]:
    return Image.open(io.BytesIO(content)).size


@pytest.mark.parametrize("fmt,size", [("story", (1080, 1920)), ("square", (1080, 1080)), ("og", (1200, 630))])
def test_poster_sizes(jpeg, live_itunes, fmt, size):
    client = new_client()
    body = post_moment(client, jpeg(), "web-poster")
    res = client.get(f"/m/{body['id']}/poster.png?fmt={fmt}")
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/png"
    assert png_size(res.content) == size


def test_poster_download_header_and_unknown_fmt(jpeg, live_itunes):
    client = new_client()
    body = post_moment(client, jpeg(), "web-poster-dl")
    res = client.get(f"/m/{body['id']}/poster.png?fmt=nope&dl=1")
    assert res.status_code == 200
    assert png_size(res.content) == (1080, 1920)
    assert "attachment" in res.headers["content-disposition"]
    assert client.get("/m/zzzzzzzz/poster.png").status_code == 404


def test_poster_handles_long_and_cjk_titles(jpeg, monkeypatch, track):
    titles = iter(["華麗的冒險", "An Extremely Long Song Title That Keeps Going And Going Past Any Sensible Width (Live)"])
    monkeypatch.setattr(itunes, "find", lambda t, a, limit=8, country=None: track(next(titles, t), a))
    client = new_client()
    body = post_moment(client, jpeg(size=(300, 900)), "web-poster-long")
    for fmt in ("story", "square", "og"):
        assert client.get(f"/m/{body['id']}/poster.png?fmt={fmt}").status_code == 200


def test_poster_cache_cleared_when_song_changes(jpeg, live_itunes):
    client = new_client()
    client.cookies.set("snap_owner", "web-cache")
    body = post_moment(client, jpeg(), "web-cache")
    first = poster.moment_poster(store.get(body["id"]), "story")
    assert first.exists()
    assert poster.moment_poster(store.get(body["id"]), "story") == first  # 命中缓存

    res = client.post(f"/api/moment/{body['id']}/use", data={"index": 0})
    assert res.status_code == 200, res.text
    assert not first.exists()
    second = poster.moment_poster(store.get(body["id"]), "story")
    assert second != first and second.exists()


def test_owner_and_visitor_see_different_pages(jpeg, live_itunes):
    owner_client = new_client()
    owner_client.cookies.set("snap_owner", "web-me")
    body = post_moment(owner_client, jpeg(), "web-me")

    mine = owner_client.get(f"/m/{body['id']}").text
    assert "Try another song" in mine
    assert "Your moments" in mine
    assert "Use this one" in mine
    assert "Try it with your photo" not in mine

    theirs = new_client().get(f"/m/{body['id']}").text
    assert "Try it with your photo" in theirs
    assert "What does your photo sound like?" in theirs
    assert "Try another song" not in theirs
    assert "Use this one" not in theirs
    assert "Your moments" not in theirs
    assert "Also fits" in theirs  # 访客能听备选


def test_manage_link_claims_the_moment_and_redirects_clean(jpeg, live_itunes):
    body = post_moment(new_client(), jpeg(), "agent-user-1")
    assert "?o=" in body["manage_url"]
    path = body["manage_url"].split("://", 1)[1].split("/", 1)[1]

    client = new_client()
    hop = client.get("/" + path)
    assert hop.status_code == 303
    assert hop.headers["location"] == f"/m/{body['id']}"  # 跳回不带口令的地址
    assert "Try another song" in client.get(f"/m/{body['id']}").text

    stranger = new_client()
    assert stranger.get(f"/m/{body['id']}?o=wrongwrong00").status_code == 303
    assert "Try another song" not in stranger.get(f"/m/{body['id']}").text


def test_use_alternative_requires_owner(jpeg, live_itunes):
    owner_client = new_client()
    owner_client.cookies.set("snap_owner", "web-use")
    body = post_moment(owner_client, jpeg(), "web-use")
    assert len(body["alternatives"]) == 2
    wanted = body["alternatives"][1]["title"]

    assert new_client().post(f"/api/moment/{body['id']}/use", data={"index": 1}).status_code == 403
    assert owner_client.post(f"/api/moment/{body['id']}/use", data={"index": 9}).status_code == 400

    res = owner_client.post(f"/api/moment/{body['id']}/use", data={"index": 1})
    assert res.status_code == 200
    after = store.get(body["id"])
    assert after["song"]["title"] == wanted
    assert body["song"]["title"] in [a["title"] for a in after["alternatives"]]

    with_key = new_client().post(
        f"/api/moment/{body['id']}/use", data={"index": 0, "key": store.own_key(body["id"])}
    )
    assert with_key.status_code == 200


def test_christmas_mode_picks_from_the_christmas_list(jpeg, live_itunes):
    client = new_client()
    client.cookies.set("snap_owner", "web-xmas")
    keys = picker.christmas_keys()
    assert len(keys) >= 32

    body = post_moment(client, jpeg(), "web-xmas", christmas="1")
    assert body["xmas"] is True
    assert body["source"] == "christmas"
    for song in [body["song"], *body["alternatives"]]:
        assert picker._key(song) in keys
    assert "Christmas mode" in client.get(f"/m/{body['id']}").text

    other = client.post(f"/api/moment/{body['id']}/another").json()
    assert other["xmas"] is True  # 换一首沿用圣诞模式
    assert picker._key(other["song"]) in keys
    assert other["song"]["title"] != body["song"]["title"]

    plain = post_moment(client, jpeg(), "web-xmas")
    assert plain["xmas"] is False
    assert picker._key(plain["song"]) not in keys


def test_christmas_list_shape():
    data = picker._load_fallback(True)
    assert set(data) == {"calm", "nostalgic", "joyful", "cozy", "lonely", "dreamy", "energetic", "tender"}
    for mood, bucket in data.items():
        assert len(bucket["en"]) >= 4, mood


def test_why_line_is_stored_and_varies():
    reading = {"mood": "cozy", "colors": ["#c98a4b"]}
    lines = {why.explain(reading, {}, seed=i) for i in range(4)}
    assert len(lines) == 4
    assert all(line.startswith("Warm amber light") for line in lines)
    assert why.explain(reading, {"why": "soft guitars for a slow evening"}) == "Soft guitars for a slow evening."
    assert "cocoa" in why.explain(reading, {}, christmas=True)
    for mood, options in why.LINES.items():
        assert len(options) >= 4, mood


def test_why_shows_on_page(jpeg, live_itunes):
    client = new_client()
    body = post_moment(client, jpeg(), "web-why")
    assert body["why"]
    assert body["why"].split(".")[0] in client.get(f"/m/{body['id']}").text


def test_recap_needs_three_moments(jpeg, live_itunes):
    client = new_client()
    owner = "web-recap"
    token = store.journal_token(owner)
    post_moment(client, jpeg(), owner)

    few = client.get(f"/j/{token}/recap")
    assert few.status_code == 200
    assert "needs a few more moments" in few.text
    assert client.get(f"/j/{token}/recap.png").status_code == 404

    post_moment(client, jpeg(color=(200, 120, 60)), owner)
    post_moment(client, jpeg(color=(40, 60, 140)), owner)
    page = client.get(f"/j/{token}/recap")
    assert page.status_code == 200
    assert "Your<br>soundtrack" in page.text
    assert "3 moments. 3 songs." in page.text

    png = client.get(f"/j/{token}/recap.png")
    assert png.status_code == 200
    assert png_size(png.content) == (1080, 1920)
    assert client.get("/j/" + "0" * 16 + "/recap").status_code == 404


def test_journal_has_recap_and_add_photo(jpeg, live_itunes):
    client = new_client()
    owner = "web-journal"
    post_moment(client, jpeg(), owner)
    text = client.get(f"/j/{store.journal_token(owner)}").text
    assert "Recap" in text and "Add a photo" in text and "/u/" in text


def test_journal_token_never_leaks_to_shared_surfaces(jpeg, live_itunes, monkeypatch):
    owner = "web-private"
    token = store.journal_token(owner)
    body = post_moment(new_client(), jpeg(), owner)

    visitor_page = new_client().get(f"/m/{body['id']}").text
    assert token not in visitor_page  # 页面、og 标签里都没有

    seen: list[str] = []
    real = poster._qr_tile
    monkeypatch.setattr(poster, "_qr_tile", lambda url, size: (seen.append(url), real(url, size))[1])
    poster.clear(body["id"])
    for fmt in ("story", "square"):
        poster.moment_poster(store.get(body["id"]), fmt)
    post_moment(new_client(), jpeg(), owner)
    post_moment(new_client(), jpeg(), owner)
    poster.recap_poster(store.list_by_owner(owner), {"count": 3, "top_mood": "calm", "top_songs": []})
    assert seen and all(token not in url for url in seen)
    assert seen[-1].endswith("/")  # 回顾海报的二维码指向首页
    assert not any(token in p.name for p in poster._dir().iterdir())


def test_card_button_only_when_configured(jpeg, live_itunes, monkeypatch):
    client = new_client()
    client.cookies.set("snap_owner", "web-card")
    body = post_moment(client, jpeg(), "web-card")
    assert "Send as a Christmas card" not in client.get(f"/m/{body['id']}").text

    monkeypatch.setenv("CARD_BASE_URL", "https://noel.example.com/")
    page = client.get(f"/m/{body['id']}").text
    assert "Send as a Christmas card" in page
    assert "https://noel.example.com/make.html?msg=" in page
    assert "Send as a Christmas card" not in new_client().get(f"/m/{body['id']}").text


def test_old_database_is_migrated(tmp_path, monkeypatch):
    data_dir = tmp_path / "old"
    data_dir.mkdir()
    conn = sqlite3.connect(data_dir / "snaptune.db")
    conn.executescript(
        """CREATE TABLE moments (id TEXT PRIMARY KEY, owner TEXT NOT NULL, created_at TEXT NOT NULL,
        img_path TEXT NOT NULL, mood TEXT NOT NULL DEFAULT '', caption TEXT NOT NULL DEFAULT '',
        colors TEXT NOT NULL DEFAULT '[]', song TEXT NOT NULL DEFAULT '{}',
        alternatives TEXT NOT NULL DEFAULT '[]', source TEXT NOT NULL DEFAULT 'local');
        INSERT INTO moments (id, owner, created_at, img_path) VALUES ('oldoldol', 'web-old', '2026-12-12T10:00:00+00:00', '/nope.jpg');"""
    )
    conn.commit()
    conn.close()
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    old = store.get("oldoldol")
    assert old["xmas"] is False and old["why"] == ""
    assert store.count_all() == 1
