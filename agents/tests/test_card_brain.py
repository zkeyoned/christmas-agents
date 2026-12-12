import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import card_brain as b  # noqa: E402
import cardlink  # noqa: E402

BASE = "https://cards.example"


def cfg_of(reply: str) -> dict:
    link = reply.split("](")[1].split(")")[0]
    assert link.startswith(BASE + "/c/#")
    return cardlink.decode(link.split("#")[1])


def test_help_on_greeting():
    state, reply = b.step(None, "hi", BASE)
    assert "Christmas-tree cards" in reply and "](" not in reply


def test_one_message_makes_a_card():
    state, reply = b.step(None, "a card for Mom from Sam, gold theme, with jazz: thank you for every Christmas morning", BASE)
    cfg = cfg_of(reply)
    assert (cfg["to"], cfg["from"], cfg["theme"], cfg["music"]) == ("Mom", "Sam", "golden-hearth", "jazz")
    assert cfg["msg"] == ["thank you for every Christmas morning"]


def test_follow_ups_change_only_what_was_asked():
    state, _ = b.step(None, "a card for Mom from Sam: thank you for everything", BASE)
    state, reply = b.step(state, "make it icy blue and more snow", BASE)
    cfg = cfg_of(reply)
    assert (cfg["theme"], cfg["snow"], cfg["to"], cfg["from"]) == ("aurora-ice", "heavy", "Mom", "Sam")
    assert cfg["msg"] == ["thank you for everything"]
    state, reply = b.step(state, "no music, and put a heart on top", BASE)
    cfg = cfg_of(reply)
    assert cfg["music"] == "" and cfg["top"] == "heart" and cfg["theme"] == "aurora-ice"


def test_writes_a_message_that_fits_the_person_and_can_rewrite_it():
    state, reply = b.step(None, "card for my team from all of us", BASE)
    cfg = cfg_of(reply)
    assert cfg["to"] == "Team" and cfg["from"] == "All of us"
    assert cfg["msg"] in b.MESSAGES["teammate"]
    state, reply2 = b.step(state, "another message", BASE)
    assert cfg_of(reply2)["msg"] in b.MESSAGES["teammate"] and cfg_of(reply2)["msg"] != cfg["msg"]


def test_long_message_is_broken_into_lines_that_fit():
    text = "card for Alex: I know this year was heavier than either of us planned, and I just want you to know that you were the best part of it, every single week"
    _, reply = b.step(None, text, BASE)
    msg = cfg_of(reply)["msg"]
    assert len(msg) >= 2 and all(len(line) <= cardlink.LIMITS["line"] for line in msg)
    assert " ".join(msg).startswith("I know this year was heavier") and msg[-1].endswith("every single week")


def test_gibberish_does_not_remake_the_card():
    state, _ = b.step(None, "card for Dad from Jo", BASE)
    made = state["made"]
    state, reply = b.step(state, "asdf qwer", BASE)
    assert state["made"] == made and "didn't catch" in reply
    _, reply = b.step(None, "asdf qwer", BASE)
    assert "didn't catch" in reply


def test_surprise_and_start_over():
    state, reply = b.step(None, "surprise me, it's for Alex", BASE)
    cfg = cfg_of(reply)
    assert cfg["to"] == "Alex" and cfg["music"] in cardlink.MUSIC_KEYS
    state, reply = b.step(state, "start over: card for Nana", BASE)
    assert cfg_of(reply)["to"] == "Nana" and "is ready" in reply


def test_every_theme_and_music_word_is_reachable():
    for theme, words in b.THEME_WORDS.items():
        _, reply = b.step(None, f"card for Sam, {b.THEME_NAMES[theme]} theme", BASE)
        assert cfg_of(reply)["theme"] == theme, theme
    for key in cardlink.MUSIC_KEYS:
        _, reply = b.step(None, f"card for Sam with {b.MUSIC_WORDS[key][-1]} music", BASE)
        assert cfg_of(reply)["music"] == key, key
