"""What the card agent understands and does, with no network and no agent framework in it.

A person describes a Christmas card in plain words, in one message or over several:
    "a card for Mom from Sam, gold theme, with jazz: thank you for every Christmas morning"
    "make it snowier" / "change the message to ..." / "surprise me" / "reply card for Alex"
`step(state, text)` folds one message into the card being built and returns the new state plus
the reply to send. The link itself comes from cardlink.py, the same module the card page's
own tests check against, so a link the agent hands out always opens.
"""
from __future__ import annotations

import random
import re
import sys
from pathlib import Path

CARD_DIR = Path(__file__).resolve().parent.parent / "01-贺卡agent" / "card"
for candidate in (Path(__file__).resolve().parent.parent / "card", CARD_DIR):   # public repo layout first, then the working tree
    if (candidate / "cardlink.py").exists():
        sys.path.insert(0, str(candidate))
        break
import cardlink  # noqa: E402

THEME_WORDS = {
    "rose-night": ["rose", "pink", "blush", "romantic"],
    "aurora-ice": ["ice", "icy", "blue", "aurora", "frost", "frozen"],
    "golden-hearth": ["gold", "golden", "champagne", "hearth", "warm"],
    "silver-snow": ["silver", "white", "snowy white", "platinum"],
    "emerald-velvet": ["green", "emerald", "evergreen", "classic", "traditional"],
    "candy-cane": ["candy", "candy cane", "red", "red and white", "peppermint"],
    "midnight-gold": ["midnight", "navy", "dark blue", "elegant"],
    "gingerbread": ["gingerbread", "brown", "cookie", "cinnamon", "cozy"],
}
THEME_NAMES = {
    "rose-night": "Rose Night", "aurora-ice": "Aurora Ice", "golden-hearth": "Golden Hearth", "silver-snow": "Silver Snow",
    "emerald-velvet": "Emerald Velvet", "candy-cane": "Candy Cane", "midnight-gold": "Midnight Gold", "gingerbread": "Gingerbread",
}
MUSIC_WORDS = {
    "classic": ["classic", "classics", "old", "crooner", "sinatra", "bing"],
    "upbeat": ["upbeat", "fun", "happy", "dance", "party"],
    "quiet": ["quiet", "calm", "soft", "piano", "peaceful", "gentle"],
    "jazz": ["jazz", "jazzy", "swing"],
    "pop": ["pop", "modern", "mariah"],
    "choir": ["choir", "carol", "carols", "kids", "children"],
}
MUSIC_NAMES = {"classic": "a classic", "upbeat": "something upbeat", "quiet": "something quiet", "jazz": "jazz", "pop": "pop", "choir": "a choir"}

# written to sound like a person, not a greeting-card aisle; three per relationship, picked by a seed so "another message" really changes it
MESSAGES = {
    "family": [
        ["thank you for every Christmas morning,", "the ones I remember and the ones I was too small to.", "I'm coming home hungry."],
        ["the house, the lights, your cooking —", "none of it works without you.", "Merry Christmas. Save me a seat."],
        ["I got the good parts from you.", "this year I'm finally saying so.", "Merry Christmas."],
    ],
    "friend": [
        ["another year of you answering at 2 a.m.", "I don't say it enough: I'm lucky.", "Merry Christmas, you menace."],
        ["we're older, not wiser,", "and I wouldn't trade a single dumb story.", "Merry Christmas."],
        ["somewhere there's a couch with our names on it.", "see you on it soon.", "Merry Christmas."],
    ],
    "partner": [
        ["may this winter be gentle with you —", "warm lights, cozy nights,", "and me, right here, always."],
        ["every year I think it can't get better.", "every year you prove me wrong.", "Merry Christmas, love."],
        ["the tree is nice. the lights are nice.", "you're the part I'd keep.", "Merry Christmas."],
    ],
    "teammate": [
        ["we shipped a lot this year,", "and you made the hard days lighter.", "Rest well. Merry Christmas."],
        ["thanks for catching what I missed", "and never making it weird.", "Happy holidays — see you in January."],
        ["good work is rare. good people rarer.", "you're both.", "Merry Christmas."],
    ],
    "teacher": [
        ["I still use what you taught me,", "usually without noticing.", "Thank you. Merry Christmas."],
        ["you were patient when I wasn't easy to teach.", "I noticed, and I'm grateful.", "Merry Christmas."],
        ["some classes end. some stay with you.", "yours stayed.", "Happy holidays."],
    ],
}
RELATION_WORDS = {
    "family": ["mom", "mum", "mother", "dad", "father", "grandma", "grandpa", "nana", "papa", "sister", "brother", "aunt", "uncle", "family", "parents", "son", "daughter"],
    "partner": ["wife", "husband", "girlfriend", "boyfriend", "partner", "love", "babe", "honey", "fiance", "fiancee", "darling"],
    "teammate": ["team", "teammate", "coworker", "colleague", "boss", "manager", "client"],
    "teacher": ["teacher", "professor", "prof", "coach", "mentor", "tutor"],
    "friend": ["friend", "bestie", "buddy", "roommate", "pal", "bff"],
}

NAME = r"([A-Z][\w'’\-]*(?: (?:and|&) [A-Z][\w'’\-]*| [A-Z][\w'’\-]*){0,2}|my \w+(?: \w+)?|the \w+(?: \w+)?|\w+)"
HELP = (
    "I make animated Christmas-tree cards you can send as a link. Tell me who it's for and, if you like, what to say:\n\n"
    "- `a card for Mom from Sam: thank you for every Christmas morning`\n"
    "- `card for my team, gold theme, with jazz`\n"
    "- `surprise me, it's for Alex`\n\n"
    "Then adjust it in plain words — `make it icy blue`, `more snow`, `add music`, `another message`, `sign it from all of us`.\n"
    f"Themes: {', '.join(THEME_NAMES.values())}. Music: classic, upbeat, quiet, jazz, pop, choir."
)


def _word_in(text: str, words: list[str]) -> bool:
    return any(re.search(rf"(?<![\w]){re.escape(w)}(?![\w])", text) for w in words)


def relation_of(to: str, text: str = "") -> str:
    probe = f"{to} {text}".lower()
    for rel, words in RELATION_WORDS.items():
        if _word_in(probe, words):
            return rel
    return "friend"


def _clean_name(name: str) -> str:
    name = re.sub(r"\s+", " ", name).strip(" .,;:!\"'“”")
    name = re.sub(r"^(?:my|the)\s+", "", name, flags=re.I)
    # stop at the first word that starts an option ("for Mom with jazz", "for Alex in gold")
    name = re.split(r"\s+(?:with|in|using|and make|but|please|theme|who|that|saying|say|from|signed|love)\b|[,;]", name, flags=re.I)[0].strip()
    return name[:1].upper() + name[1:] if name else ""


def parse(text: str) -> dict:
    """What one message asks for. Only the keys it actually mentions are present."""
    out: dict = {}
    raw = text.strip()
    lead = re.match(r"\s*(?:ok(?:ay)?[, ]+)?(?:let'?s )?(start over|reset|new card|from scratch)\b[\s:,.!—-]*", raw, flags=re.I)
    if lead:                                         # "start over: card for Nana" — the rest is a fresh request, not the message
        out["reset"] = True
        raw = raw[lead.end():]
    low = raw.lower()

    # the message to put on the card: quoted, or after a colon / "saying" / "message:"
    m = (re.search(r"[\"“]([^\"”]{3,})[\"”]", raw)
         or re.search(r"(?:message|saying|say|that says|write)\s*(?:to\s+)?[:：]?\s+(.{6,})$", raw, flags=re.I | re.S)
         or re.search(r"[:：]\s*(.{6,})$", raw, flags=re.S))
    body = raw
    if m:
        lines = [ln.strip() for ln in re.split(r"\s*(?:\n|\|| / )\s*", m.group(1).strip()) if ln.strip()]
        if len(lines) == 1 and len(lines[0]) > cardlink.LIMITS["line"]:      # one long sentence: break it where a person would
            lines = _wrap(lines[0], cardlink.LIMITS["line"])
        out["msg"] = lines
        body = raw[: m.start()]
        low = body.lower()

    m = re.search(rf"\b(?:for|to)\s+{NAME}", body)
    if m and m.group(1).lower() not in ("me", "make", "send", "it", "a", "the", "be", "have", "say", "you", "christmas"):
        name = _clean_name(m.group(1))
        if name:
            out["to"] = name
    m = re.search(rf"\b(?:from|signed(?: by)?|sign it(?: from)?|love,?)\s+{NAME}", body)
    if m:
        name = _clean_name(m.group(1))
        if name and name.lower() not in ("me", "it"):
            out["from"] = "All of us" if name.lower() in ("all of us", "all", "us") or re.search(r"from all of us", low) else name
    if re.search(r"from all of us", low):
        out["from"] = "All of us"

    for theme, words in THEME_WORDS.items():
        if _word_in(low, [THEME_NAMES[theme].lower(), theme, *words]) and not (theme == "golden-hearth" and "midnight" in low):
            out["theme"] = theme
            break

    if re.search(r"\b(no|without|remove|drop|stop the) (music|song|sound)\b|\bsilent\b|\bmute", low):
        out["music"] = ""
    elif re.search(r"\b(music|song|soundtrack|jazz|carol|choir)\b", low):
        out["music"] = next((k for k, words in MUSIC_WORDS.items() if _word_in(low, words)), "classic")

    if re.search(r"\b(no|without) snow\b", low):
        out["snow"] = "none"
    elif re.search(r"\b(more snow|snowier|heavy snow|blizzard|lots of snow)\b", low):
        out["snow"] = "heavy"
    elif re.search(r"\b(less snow|light snow|a little snow)\b", low):
        out["snow"] = "light"
    if re.search(r"\bstar\b", low):
        out["top"] = "star"
    elif re.search(r"\bheart\b", low):
        out["top"] = "heart"
    if re.search(r"\b(letter|centered|centred)\b", low):
        out["ending"] = "letter"
    if re.search(r"\b(no|without) (envelope|cover)\b|\bopen right away\b", low):
        out["gate"] = False
    if re.search(r"\b(no|without) (meteors|shooting stars)\b", low):
        out["meteors"] = False
    if re.search(r"\b(no|without) ribbon\b", low):
        out["ribbon"] = False

    if re.search(r"\bsurprise me\b|\brandom\b|\byou (choose|pick|decide)\b|\bdealer'?s choice\b", low):
        out["surprise"] = True
    if re.search(r"\b(another|different|new|change the|rewrite the) (message|wording|words|text)\b|\breword\b", low) and "msg" not in out:
        out["remix"] = True
    if re.search(r"\b(start over|reset|new card|from scratch)\b", low):
        out["reset"] = True
    return out


def _wrap(sentence: str, width: int) -> list[str]:
    parts = re.split(r"(?<=[,;.!?—])\s+", sentence)
    lines, cur = [], ""
    for part in parts:
        for word in part.split(" "):
            if len(cur) + len(word) + 1 > width and cur:
                lines.append(cur)
                cur = word
            else:
                cur = f"{cur} {word}".strip()
        if len(cur) > width * 0.55:
            lines.append(cur)
            cur = ""
    if cur:
        lines.append(cur)
    return lines[: cardlink.LIMITS["lines"]]


def new_state() -> dict:
    return {"cfg": {}, "seed": random.randrange(1 << 30), "wrote": False, "made": 0}


def step(state: dict | None, text: str, base_url: str) -> tuple[dict, str]:
    """One turn of the conversation. Returns (state, reply in Markdown)."""
    state = dict(state or new_state())
    cfg = dict(state.get("cfg") or {})
    low = text.strip().lower()

    if not low or re.fullmatch(r"(hi|hello|hey|help|\?|what can you do\??|start|menu)[.! ]*", low):
        return state, HELP

    ask = parse(text)
    if ask.pop("reset", False):
        state, cfg = new_state(), {}
    rng = random.Random(state["seed"] + state["made"])

    surprise = ask.pop("surprise", False)
    remix = ask.pop("remix", False)
    if not ask and not surprise and not remix:
        if not cfg:
            return state, "I didn't catch who the card is for. Try: `a card for Mom from Sam: thank you for every Christmas morning` — or say `help`."
        return state, ("I didn't catch what to change. Try `make it icy blue`, `more snow`, `add jazz`, `no music`, `another message`, "
                       "`from <your name>`, `for <their name>`, or `start over`. Your last card link still works.")
    if surprise:
        cfg["theme"] = rng.choice(cardlink.THEMES)
        cfg["music"] = rng.choice(cardlink.MUSIC_KEYS)
        cfg["snow"] = rng.choice(["light", "heavy"])
        cfg.pop("top", None)
    wrote_now = "msg" in ask
    if "to" in ask and ask["to"] != cfg.get("to") and not wrote_now and not state.get("wrote"):
        state.pop("remix", None)                      # new person, start from the first message written for them
    cfg.update(ask)

    if wrote_now:
        state["wrote"] = True
    if not state.get("wrote"):
        # no message given: write one that fits who it is for; "another message" walks to the next
        rel = relation_of(cfg.get("to", ""), text)
        pool = MESSAGES[rel]
        idx = (state["seed"] + state.get("remix", 0) + (1 if remix else 0)) % len(pool)
        if remix:
            state["remix"] = state.get("remix", 0) + 1
        cfg["msg"] = pool[idx]
        state["rel"] = rel
    elif remix:
        state["wrote"] = False
        rel = relation_of(cfg.get("to", ""), text)
        state["remix"] = state.get("remix", 0) + 1
        cfg["msg"] = MESSAGES[rel][(state["seed"] + state["remix"]) % len(MESSAGES[rel])]

    clean = cardlink.normalize(cfg)
    url = cardlink.build_url(base_url, cfg)
    state["cfg"] = cfg
    state["made"] = state.get("made", 0) + 1
    return state, _reply(clean, cfg, url, base_url, first=state["made"] == 1)


def _reply(clean: dict, cfg: dict, url: str, base_url: str, first: bool) -> str:
    to = clean["to"] if cfg.get("to") else "someone special"
    details = [THEME_NAMES[clean["theme"]], f"{clean['top']} on top", {"none": "no snow", "light": "light snow", "heavy": "heavy snow"}[clean["snow"]]]
    details.append(f"music: {MUSIC_NAMES.get(clean['music'], 'a song you picked')}" if clean["music"] else "no music")
    if not clean["gate"]:
        details.append("opens right away")
    lines = [
        f"**Your card for {to} is ready.**" if first else f"**Updated — here's the new card for {to}.**",
        "",
        f"[Open the card]({url})",
        "",
        f"![{THEME_NAMES[clean['theme']]} preview]({base_url.rstrip('/')}/previews/{clean['theme']}.jpg)",
        "",
        "> " + "  \n> ".join(clean["msg"]),
        f"> — {clean['from']}" if cfg.get("from") else "> — (not signed yet: say `from <your name>`)",
        "",
        "_" + " · ".join(details) + "_",
        "",
    ]
    if first:
        lines.append("Send that link to them: they tap the envelope, the tree grows, and your words appear. "
                     "Want changes? Say things like `make it icy blue`, `more snow`, `add jazz`, `another message`, or `surprise me`.")
    else:
        lines.append("Anything else? Themes, snow, music, the message and the signature can all change — or say `start over`.")
    return "\n".join(lines)
