from snaptune import store


def test_journal_token_is_stable_and_hex():
    first = store.journal_token("agent1://somewhere")
    second = store.journal_token("agent1://somewhere")
    assert first == second
    assert len(first) == 16
    int(first, 16)
    assert store.journal_token("someone-else") != first


def test_owner_lookup_roundtrip():
    token = store.touch_owner("owner-a")
    assert token == store.journal_token("owner-a")
    assert store.owner_by_token(token) == "owner-a"
    assert store.owner_by_token("0" * 16) is None
    assert store.owner_by_token("bad") is None


def test_save_get_delete():
    moment = {
        "id": store.new_id(),
        "owner": "o",
        "created_at": "2026-12-12T12:00:00+00:00",
        "img_path": "/tmp/nonexistent.jpg",
        "mood": "calm",
        "caption": "test",
        "colors": ["#112233"],
        "song": {"title": "T", "artist": "A"},
        "alternatives": [],
        "source": "local",
    }
    store.save(moment)
    got = store.get(moment["id"])
    assert got["song"]["title"] == "T"
    assert store.list_by_owner("o")[0]["id"] == moment["id"]
    store.delete(moment["id"])
    assert store.get(moment["id"]) is None
