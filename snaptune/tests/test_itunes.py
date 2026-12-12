from snaptune import itunes


def test_normalize_strips_brackets_and_feat():
    assert itunes.normalize("Skinny Love (Live)") == "skinny love"
    assert itunes.normalize("Titanium (feat. Sia)") == "titanium"
    assert itunes.normalize("Weird Fishes / Arpeggi") == "weird fishes arpeggi"
    assert itunes.normalize("歌名（Live）") == "歌名"


def test_matches_allows_bracket_variants():
    assert itunes.matches(
        "Skinny Love", "Bon Iver", {"trackName": "Skinny Love (Live)", "artistName": "Bon Iver"}
    )


def test_matches_rejects_wrong_artist():
    assert not itunes.matches(
        "Skinny Love",
        "Bon Iver",
        {"trackName": "Skinny Love (feat. Someone)", "artistName": "Vitamin String Quartet"},
    )


def test_matches_feat_artist():
    assert itunes.matches(
        "Titanium", "David Guetta feat. Sia", {"trackName": "Titanium (feat. Sia)", "artistName": "David Guetta"}
    )


def test_matches_requires_title():
    assert not itunes.matches("Unknown Song", "Nobody", {"trackName": "Different Song", "artistName": "Nobody"})


def test_artwork_scaled_to_600():
    url = "https://is1-ssl.mzstatic.com/image/thumb/x/100x100bb.jpg"
    assert itunes.artwork(url).endswith("/600x600bb.jpg")


def test_shape_builds_links():
    song = itunes.shape(
        {
            "trackName": "Holocene",
            "artistName": "Bon Iver",
            "collectionName": "Bon Iver",
            "artworkUrl100": "https://x/100x100bb.jpg",
            "previewUrl": "https://x/p.m4a",
            "trackViewUrl": "https://music.apple.com/x",
        }
    )
    assert song["preview_url"].endswith(".m4a")
    assert "open.spotify.com/search/Holocene" in song["spotify_url"]
    assert "youtube.com/results?search_query=Holocene" in song["youtube_url"]
    assert song["artwork_url"].endswith("600x600bb.jpg")
