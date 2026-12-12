"""Photo Tree in chat: one sentence in, a designed tree link out.

The page itself (card/tree/) lets people circle their photos and hang them on the tree; photos never leave
their phone, so the agent can't hang them itself. What it does in chat: read the vibe, the names and who it's
from, pick a full design (tree, scene, hats, video opening and ending, music) and hand back the link with
the design already applied. All the option knowledge lives in card/tree/options.js through treelink.py.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for candidate in (ROOT / "card" / "tree", ROOT / "01-贺卡agent" / "card" / "tree"):   # public repo layout first, then the working tree
    if (candidate / "treelink.py").exists():
        sys.path.insert(0, str(candidate))
        break
import treelink  # noqa: E402

ASKS_FOR_TREE = re.compile(
    r"\bphoto[- ]?tree\b|\btree (?:of|with|made of|full of) (?:my |our )?(?:photos?|pics?|pictures?|selfies?|cats?|dogs?|pets?|family|friends)\b"
    r"|\bhang\b.{0,40}\b(?:on|all over) (?:a|the|my) (?:christmas )?tree\b|\b(?:photos?|pics?|pictures?) on (?:a|the) tree\b",
    re.I,
)
HELP_LINE = ("\n\nPhoto Tree: say `a photo tree for my cat Mochi, cozy, from the Parkers` and I'll design a tree you can hang "
             "your own photos on, with a video opening, ending and music.")


def wants_tree(text: str) -> bool:
    return bool(ASKS_FOR_TREE.search(text or ""))


def reply(text: str, base_url: str, with_photo: bool = False) -> str:
    r = treelink.design_from_text(text or "")
    d = r["design"]
    url = treelink.build_url(base_url, d)
    lines = [
        "**Your photo tree is designed.**",
        "",
        f"[Open your photo tree]({url})",
        "",
        "_" + treelink.describe(d) + "_",
    ]
    if d.get("headline") or d.get("note"):
        lines += ["", "> " + (d.get("headline") or "Merry Christmas") + (f"  \n> {d['note']}" if d.get("note") else "")]
    lines += [
        "",
        ("Open the link, add the photo you just sent and circle the part you want (a face, your pet, anything). "
         if with_photo else "Open it, add a photo and circle the part you want (a face, your pet, anything). ")
        + "It gets hung all over the tree. Your photos stay on your phone. Then save it as a video with music or a picture.",
        "",
        "Want a different look? Try `photo tree, frozen and blue`, `photo tree, pink party with confetti`, or `photo tree in a snow globe`.",
    ]
    return "\n".join(lines)
