"""「为什么是这首」：一句短话，把照片读到的东西和歌连起来。

模型给了 why 就用模型的；没有就按 mood + 主色拼。每种 mood 4 种说法，
按照片指纹选，同一张照片每次说法相同。
"""
from __future__ import annotations

import colorsys

# {tone} 会被替换成由主色得到的短语，例如 "Warm amber light"
LINES: dict[str, list[str]] = {
    "calm": [
        "{tone} and nothing in a hurry. It needed a song that takes its time.",
        "{tone}, a lot of open space. So: something that breathes.",
        "{tone} and a steady horizon. Slow tempo, no drums up front.",
        "{tone}. A quiet frame gets a quiet song.",
    ],
    "nostalgic": [
        "{tone}, like a photo from a shoebox. It wanted a song with some years on it.",
        "{tone} and a little grain in the air. Something you already know by heart.",
        "{tone}. This one sounds like a memory, so the song should too.",
        "{tone} and a long shadow. A song that looks back fits best.",
    ],
    "joyful": [
        "{tone} and everything turned up. It needed a chorus you can shout.",
        "{tone}, wide open. A song that smiles first.",
        "{tone} and no clouds in the mood. Up-tempo, major key, done.",
        "{tone}. The photo is grinning, so the song is too.",
    ],
    "cozy": [
        "{tone}, soft around the edges. A song for staying in.",
        "{tone} and a low lamp kind of feeling. Warm voice, easy swing.",
        "{tone}. Blanket weather calls for something familiar.",
        "{tone} and nowhere to be. Something slow and warm.",
    ],
    "lonely": [
        "{tone} and one small thing holding the frame. A song that sits with you.",
        "{tone}, mostly empty space. Sparse photo, sparse song.",
        "{tone} and a long way to the edge. Something honest and a little blue.",
        "{tone}. Quiet, but not sad about it, and the song agrees.",
    ],
    "dreamy": [
        "{tone}, soft focus all the way through. A song that floats.",
        "{tone} and the edges gone hazy. Reverb felt right.",
        "{tone}, halfway between real and remembered. Something weightless.",
        "{tone}. It looks like the start of a dream, so here is the soundtrack.",
    ],
    "energetic": [
        "{tone} and everything leaning forward. It needed a beat that pushes.",
        "{tone}, loud in the best way. Turn this one up.",
        "{tone} and no room to sit still. Fast song, big hook.",
        "{tone}. The frame is moving, so the song has to keep up.",
    ],
    "tender": [
        "{tone}, close and careful. A song you would play quietly for someone.",
        "{tone} and a small moment worth keeping. Something gentle.",
        "{tone}. This one is soft on purpose, and so is the song.",
        "{tone}, held close. A love song, more or less.",
    ],
}

XMAS_TAILS: dict[str, str] = {
    "calm": "The holiday version of that is a slow classic.",
    "nostalgic": "At Christmas, that means one of the old ones.",
    "joyful": "At Christmas, that means the one everybody sings.",
    "cozy": "That is fireplace-and-cocoa music.",
    "lonely": "Every Christmas has a blue song. This is yours.",
    "dreamy": "Snow-globe music, basically.",
    "energetic": "That is a wrap-the-presents-fast kind of song.",
    "tender": "The kind you play while the tree lights are on.",
}


def _tone(colors: list[str]) -> str:
    """把主色说成人话：Warm amber light / Cool blue tones / Deep shadows ..."""
    best = (0.5, 0.5, 0.0)
    best_score = -1.0
    for value in (colors or ["#808080"])[:5]:
        value = str(value).lstrip("#")
        try:
            r, g, b = (int(value[i : i + 2], 16) / 255 for i in (0, 2, 4))
        except (ValueError, IndexError):
            continue
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        # 挑最「有颜色」的那个：饱和、且不太黑不太白
        score = s * (1 - abs(l - 0.5) * 1.2) + (0.05 if l > 0.16 else 0)
        if score > best_score:
            best, best_score = (h, l, s), score
    h, l, s = best
    deg = h * 360
    if l < 0.16:
        return "Deep shadows"
    if s < 0.12:
        return "Soft gray light" if l < 0.7 else "Pale, even light"
    if deg < 20 or deg >= 340:
        name = "red"
    elif deg < 45:
        name = "amber"
    elif deg < 70:
        name = "golden"
    elif deg < 165:
        name = "green"
    elif deg < 200:
        name = "teal"
    elif deg < 255:
        name = "blue"
    elif deg < 300:
        name = "violet"
    else:
        name = "pink"
    warm = name in ("red", "amber", "golden", "pink")
    if l > 0.68:
        return f"Bright {name} light"
    if l < 0.32:
        return f"Dark {name} tones"
    return f"Warm {name} light" if warm else f"Cool {name} tones"


def explain(reading: dict, song: dict, christmas: bool = False, seed: int = 0) -> str:
    """返回一句英文，不超过约 110 个字符。"""
    model_why = str((song or {}).get("why") or "").strip()
    if model_why and not christmas:
        text = model_why[0].upper() + model_why[1:]
        return text if text.endswith((".", "!", "?")) else text + "."
    mood = reading.get("mood") or "calm"
    lines = LINES.get(mood) or LINES["calm"]
    tone = _tone(reading.get("colors") or [])
    line = lines[seed % len(lines)].format(tone=tone)
    if christmas:
        first = line.split(". ")[0].rstrip(".") + "."
        return f"{first} {XMAS_TAILS.get(mood, XMAS_TAILS['cozy'])}"
    return line
