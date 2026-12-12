import pytest
from PIL import Image

from snaptune import core


def test_exif_is_stripped(jpeg, track, monkeypatch):
    from snaptune import itunes

    monkeypatch.setattr(itunes, "find", lambda t, a, limit=8, country=None: track(t, a))
    data = jpeg(exif_gps=True)

    # 原图确实带 EXIF
    src = Image.open(__import__("io").BytesIO(data))
    assert dict(src.getexif()), "构造的测试图应该带 EXIF"

    moment = core.make_moment(data, owner="exif-test")
    out = Image.open(moment["img_path"])
    assert dict(out.getexif()) == {}
    assert "exif" not in out.info
    assert "icc_profile" not in out.info


def test_long_edge_is_limited(jpeg, track, monkeypatch):
    from snaptune import itunes

    monkeypatch.setattr(itunes, "find", lambda t, a, limit=8, country=None: track(t, a))
    moment = core.make_moment(jpeg(size=(2400, 1600)), owner="resize-test")
    out = Image.open(moment["img_path"])
    assert max(out.size) == 1024
    assert out.mode == "RGB"


def test_rejects_oversize(monkeypatch):
    blob = b"\xff\xd8\xff\xe0" + b"\x00" * (10 * 1024 * 1024 + 16)
    with pytest.raises(core.TooLarge):
        core.make_moment(blob, owner="big")


def test_rejects_non_image():
    with pytest.raises(core.BadImage):
        core.make_moment(b"definitely not a jpeg", owner="nope")


def test_empty_image_rejected():
    with pytest.raises(core.BadImage):
        core.make_moment(b"", owner="empty")


def test_moment_shape_and_local_source(jpeg, track, monkeypatch):
    from snaptune import itunes

    monkeypatch.setattr(itunes, "find", lambda t, a, limit=8, country=None: track(t, a))
    moment = core.make_moment(jpeg(), owner="shape-test")

    assert len(moment["id"]) == 8
    assert moment["source"] == "local"
    assert moment["mood"]
    assert 0 < len(moment["caption"]) <= 140
    assert len(moment["colors"]) == 3
    song = moment["song"]
    for key in ("title", "artist", "album", "artwork_url", "preview_url", "apple_url", "spotify_url", "youtube_url"):
        assert key in song
    assert song["spotify_url"].startswith("https://open.spotify.com/search/")
    assert song["youtube_url"].startswith("https://www.youtube.com/results?search_query=")
    assert len(moment["alternatives"]) == 2
