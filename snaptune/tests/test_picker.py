import pytest

from snaptune import itunes, picker

READING = {
    "mood": "calm",
    "caption": "Nothing moves fast here.",
    "scene": "quiet sea",
    "colors": ["#334455", "#223344", "#112233"],
    "energy": "low",
    "direction": "soft indie",
}


def test_model_song_must_survive_itunes_check(monkeypatch, track):
    monkeypatch.setenv("NEBIUS_API_KEY", "test-key")
    monkeypatch.setattr(
        picker,
        "_model_candidates",
        lambda reading, prefs, exclude: [
            {"title": "Zeppelin of the Moon", "artist": "Nobody At All", "why": "invented"},
        ],
    )

    def fake_find(title, artist, limit=8, country=None):
        if "zeppelin" in title.lower():
            return None
        return track(title, artist)

    monkeypatch.setattr(itunes, "find", fake_find)
    result = picker.pick(READING, seed=7)

    assert "Zeppelin" not in result["song"]["title"]
    assert result["source"] == "local"
    assert result["song"]["preview_url"]


def test_verified_model_song_wins(monkeypatch, track):
    monkeypatch.setenv("NEBIUS_API_KEY", "test-key")
    monkeypatch.setattr(
        picker,
        "_model_candidates",
        lambda reading, prefs, exclude: [
            {"title": "Holocene", "artist": "Bon Iver", "why": "wide and quiet"},
            {"title": "Pink Moon", "artist": "Nick Drake", "why": "sparse"},
        ],
    )
    monkeypatch.setattr(itunes, "find", lambda t, a, limit=8, country=None: track(t, a))
    result = picker.pick(READING, seed=1)

    assert result["source"] == "model"
    assert result["song"]["title"] == "Holocene"
    assert len(result["alternatives"]) == 1


def test_itunes_down_raises_friendly_error(monkeypatch):
    def boom(*args, **kwargs):
        raise itunes.ItunesError("down")

    monkeypatch.setattr(itunes, "find", boom)
    with pytest.raises(picker.SongUnavailable) as err:
        picker.pick(READING, seed=3)
    assert "catalog" in str(err.value)


def test_fallback_skips_excluded(monkeypatch, track):
    monkeypatch.setattr(itunes, "find", lambda t, a, limit=8, country=None: track(t, a))
    first = picker.pick(READING, seed=11)
    second = picker.pick(READING, seed=11, exclude=[first["song"], *first["alternatives"]])

    seen = {first["song"]["title"], *(alt["title"] for alt in first["alternatives"])}
    assert second["song"]["title"] not in seen


def test_chinese_preference_prefers_zh_pool(monkeypatch, track):
    monkeypatch.setattr(itunes, "find", lambda t, a, limit=8, country=None: track(t, a))
    result = picker.pick(READING, prefs="something in Chinese", seed=5)
    zh = picker._load_fallback()["calm"]["zh"]
    titles = {item["title"] for item in zh}
    assert result["song"]["title"] in titles


def test_wants_chinese_detection():
    assert picker.wants_chinese("something in Chinese")
    assert picker.wants_chinese("来点中文歌")
    assert picker.wants_chinese("华语")
    assert not picker.wants_chinese("quieter")
    assert not picker.wants_chinese(None)
