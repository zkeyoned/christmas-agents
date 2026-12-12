"""python3 -m pytest card/tree/test_treelink.py"""
import json
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import treelink as t  # noqa: E402

BASE = "https://cards.example"


def q(url: str) -> dict:
    return dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))


def test_options_parse_and_defaults_are_valid():
    for k in t.SINGLE:
        assert t.O["defaults"][k] in t.O[k], k
    for k in t.MULTI:
        assert all(x in t.O[k] for x in t.O["defaults"][k]), k
    for look in t.O["looks"].values():
        assert t.normalize(look["set"]) == {k: v for k, v in look["set"].items()}, look["name"]
    for rule in t.O["elf"]:
        assert t.normalize(rule["set"]) == rule["set"], rule["words"]


def test_normalize_drops_unknown_values_and_trims():
    d = t.normalize({"style": "spiral", "colors": "nope", "ornaments": "ball,bogus,heart", "headline": "x" * 80, "evil": 1})
    assert d == {"style": "spiral", "ornaments": ["ball", "heart"], "headline": "x" * 26}


def test_rules_read_vibe_and_names():
    d, hits = t.rules("cozy cabin tree for my cat Mochi, from the Parkers")
    assert d["headline"] == "Merry Christmas, Mochi" and d["note"] == "Love, the Parkers"
    assert d["backdrop"] == "window" and hits
    assert t.rules("frozen blue tree for mom")[0]["headline"] == "Merry Christmas, Mom"
    assert "headline" not in t.rules("pink party tree for my dog")[0]
    d, _ = t.rules('gold elegant "Cheers to 2027" love, Sam')
    assert d["headline"] == "Cheers to 2027" and d["note"] == "Love, Sam"


def test_no_model_configured_falls_back_to_rules(monkeypatch):
    monkeypatch.delenv("TREE_LLM_URL", raising=False)
    r = t.design_from_text("party tree with confetti")
    assert r["by"] == "rules" and r["design"]


def test_broken_model_endpoint_falls_back(monkeypatch):
    monkeypatch.setenv("TREE_LLM_URL", "http://127.0.0.1:9/v1/chat/completions")
    monkeypatch.setenv("TREE_LLM_MODEL", "x")
    assert t.design_from_text("snow globe tree")["by"] == "rules"


def test_url_round_trips_through_plain_params():
    d = {"style": "lights", "colors": "midnight", "extras": ["presents", "glow"], "headline": "Merry & Bright!", "note": "Love, Sam"}
    url = t.build_url(BASE, d)
    assert url.startswith(BASE + "/tree/?")
    p = q(url)
    assert p["style"] == "lights" and p["extras"] == "presents,glow" and p["headline"] == "Merry & Bright!"
    assert t.build_url(BASE + "/tree/", {}) == BASE + "/tree/"


def test_schema_lists_every_option():
    s = t.schema()
    assert set(s["properties"]) == set(t.SINGLE + t.MULTI + list(t.LIMITS))
    assert s["properties"]["intro"]["enum"] == list(t.O["intro"])
    json.dumps(s)


def test_describe_is_one_readable_line():
    line = t.describe({"style": "evergreen", "hat": "santa", "intro": "gift", "outro": "card", "music": "jingle"})
    assert "Santa hats" in line and "→" in line and "\n" not in line
