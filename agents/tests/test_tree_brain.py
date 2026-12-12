import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tree_brain as tb  # noqa: E402

BASE = "https://cards.example"


def link(reply: str) -> str:
    return reply.split("](")[1].split(")")[0]


def test_knows_when_someone_asks_for_a_photo_tree():
    for t in ["a photo tree for my cat Mochi", "make a tree of my photos", "hang my dog all over a tree", "pics on the tree please", "photo-tree, pink party"]:
        assert tb.wants_tree(t), t
    for t in ["a card for Mom from Sam: thank you", "make it icy blue", "card for my team, gold theme", "another message"]:
        assert not tb.wants_tree(t), t


def test_reply_carries_the_design_in_the_link():
    r = tb.reply("photo tree for my cat Mochi, cozy, from the Parkers", BASE)
    url = link(r)
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
    assert url.startswith(BASE + "/tree/?")
    assert q["headline"] == "Merry Christmas, Mochi" and q["note"] == "Love, the Parkers" and q["backdrop"] == "window"
    assert "Your photos stay on your phone" in r


def test_a_bare_photo_still_gets_a_tree():
    r = tb.reply("", BASE, with_photo=True)
    assert link(r).startswith(BASE + "/tree/") and "photo you just sent" in r
