import io
import sys
from pathlib import Path

import pytest
from PIL import Image

APP_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP_DIR))


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("NEBIUS_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("JOURNAL_SECRET", "test-secret")
    monkeypatch.delenv("CARD_BASE_URL", raising=False)
    # 海报里的专辑封面要联网抓，测试里一律当作抓不到（走占位图）
    from snaptune import poster

    monkeypatch.setattr(poster, "fetch_art", lambda url: None)
    yield


def make_jpeg(size=(320, 240), color=(110, 130, 90), exif_gps=False) -> bytes:
    img = Image.new("RGB", size, color)
    buf = io.BytesIO()
    if exif_gps:
        exif = Image.Exif()
        exif[0x0112] = 6
        exif[0x010F] = "Apple"
        exif[0x8825] = {1: "N", 2: (31.0, 14.0, 0.0), 3: "E", 4: (121.0, 28.0, 0.0)}
        img.save(buf, "JPEG", exif=exif)
    else:
        img.save(buf, "JPEG")
    return buf.getvalue()


def fake_track(title: str, artist: str, n: int = 1) -> dict:
    return {
        "title": title,
        "artist": artist,
        "album": "Test Album",
        "artwork_url": "https://example.com/art.jpg",
        "preview_url": f"https://example.com/{n}.m4a",
        "apple_url": "https://music.apple.com/test",
        "spotify_url": "https://open.spotify.com/search/test",
        "youtube_url": "https://www.youtube.com/results?search_query=test",
    }


@pytest.fixture
def jpeg():
    return make_jpeg


@pytest.fixture
def track():
    return fake_track
