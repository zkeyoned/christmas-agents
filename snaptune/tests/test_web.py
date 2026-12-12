import pytest
from fastapi.testclient import TestClient

from snaptune import itunes, store
from snaptune.web import app

client = TestClient(app)


@pytest.fixture
def live_itunes(monkeypatch, track):
    monkeypatch.setattr(itunes, "find", lambda t, a, limit=8, country=None: track(t, a))


def post_moment(jpeg_bytes, owner, **extra):
    data = {"owner": owner, "prefs": ""}
    data.update(extra)
    return client.post(
        "/api/moment",
        data=data,
        files={"image": ("photo.jpg", jpeg_bytes, "image/jpeg")},
    )


def test_healthz():
    assert client.get("/healthz").json() == {"ok": True}


def test_full_flow(jpeg, live_itunes):
    owner = "web-flow"
    res = post_moment(jpeg(), owner)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["id"] and len(body["id"]) == 8
    assert body["song"]["preview_url"]
    assert body["moment_url"].endswith("/m/" + body["id"])

    page = client.get(f"/m/{body['id']}")
    assert page.status_code == 200
    assert body["song"]["title"] in page.text
    assert "Made with Snaptune" in page.text

    token = store.journal_token(owner)
    journal = client.get(f"/j/{token}")
    assert journal.status_code == 200
    assert "Your moments" in journal.text
    assert body["song"]["title"] in journal.text

    image = client.get(f"/img/{body['id']}.jpg")
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/jpeg"


def test_another_gives_a_different_song(jpeg, live_itunes):
    body = post_moment(jpeg(), "web-another").json()
    res = client.post(f"/api/moment/{body['id']}/another")
    assert res.status_code == 200, res.text
    other = res.json()
    assert other["id"] != body["id"]
    assert other["song"]["title"] != body["song"]["title"]


def test_delete_requires_token(jpeg, live_itunes):
    owner = "web-delete"
    body = post_moment(jpeg(), owner).json()
    url = f"/api/moment/{body['id']}/delete"

    assert client.post(url, data={"token": "0" * 16}).status_code == 403
    assert client.post(url, data={"token": "short"}).status_code == 403
    assert client.get(f"/m/{body['id']}").status_code == 200

    ok = client.post(url, data={"token": store.journal_token(owner)})
    assert ok.status_code == 200 and ok.json()["ok"] is True
    assert client.get(f"/m/{body['id']}").status_code == 404
    assert client.get(f"/img/{body['id']}.jpg").status_code == 404


def test_rejects_non_image():
    res = post_moment(b"hello there", "web-bad")
    assert res.status_code == 400
    assert "error" in res.json()


def test_rejects_oversize():
    blob = b"\xff\xd8\xff\xe0" + b"\x00" * (10 * 1024 * 1024 + 8)
    res = post_moment(blob, "web-huge")
    assert res.status_code == 413


def test_itunes_down_returns_friendly_503(jpeg, monkeypatch):
    def boom(*args, **kwargs):
        raise itunes.ItunesError("down")

    monkeypatch.setattr(itunes, "find", boom)
    res = post_moment(jpeg(), "web-down")
    assert res.status_code == 503
    assert "error" in res.json()
    assert "Traceback" not in res.text


def test_rate_limit(jpeg, live_itunes):
    owner = "web-rate"
    for _ in range(6):
        assert post_moment(jpeg(), owner).status_code == 200
    blocked = post_moment(jpeg(), owner)
    assert blocked.status_code == 429


def test_upload_token_flow(jpeg, live_itunes):
    created = client.post("/api/upload-token", json={"owner": "web-upload"}).json()
    token = created["token"]
    assert created["upload_url"].endswith("/u/" + token)

    page = client.get(f"/u/{token}")
    assert page.status_code == 200
    assert "Find my song" in page.text

    res = post_moment(jpeg(), "web-upload", upload_token=token)
    assert res.status_code == 200

    # 单次使用
    again = post_moment(jpeg(), "web-upload", upload_token=token)
    assert again.status_code == 403


def test_missing_moment_is_404():
    assert client.get("/m/zzzzzzzz").status_code == 404
    assert client.get("/j/" + "f" * 16).status_code == 404
