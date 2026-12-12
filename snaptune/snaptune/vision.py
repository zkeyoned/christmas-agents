"""读图：优先用视觉模型（任何 OpenAI 兼容接口），失败或无 key 时走本地规则兜底。"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import re

import httpx
from PIL import Image

from .config import settings

MOODS = ["calm", "nostalgic", "joyful", "cozy", "lonely", "dreamy", "energetic", "tender"]

ENERGY = ("low", "mid", "high")

# 本地兜底文案：每种情绪 3 句，克制、像人写的。
CAPTIONS: dict[str, list[str]] = {
    "calm": [
        "Nothing moves fast here, and nothing needs to.",
        "A quiet frame. The light does all the talking.",
        "Still water, still air, and no reason to hurry.",
    ],
    "nostalgic": [
        "The kind of light that makes you remember a year you can't name.",
        "It looks like a photo someone kept in a drawer for years.",
        "Late sun, old colours, and a feeling you almost recognise.",
    ],
    "joyful": [
        "Everything in the frame is in a good mood.",
        "Bright, open, and a little bit giddy.",
        "Colour doing a small, happy lap around the picture.",
    ],
    "cozy": [
        "Warm enough to want to stay a while.",
        "Soft edges, low light, the good kind of quiet.",
        "It smells like the inside of a house on a cold evening.",
    ],
    "lonely": [
        "One small thing carrying the whole frame.",
        "Wide, empty, and not entirely unhappy about it.",
        "The light is leaving and nobody is in a rush to follow.",
    ],
    "dreamy": [
        "Somewhere between a photograph and a memory.",
        "The edges have gone soft on purpose.",
        "A scene that feels half-remembered, half-invented.",
    ],
    "energetic": [
        "Everything is leaning forward.",
        "Bright, loud, and already halfway somewhere else.",
        "The frame can barely hold still.",
    ],
    "tender": [
        "Close, quiet, and careful with you.",
        "A small scene that asks to be kept.",
        "Soft light on something worth protecting.",
    ],
}

DIRECTIONS: dict[str, str] = {
    "calm": "sparse ambient / soft indie, slow tempo, English",
    "nostalgic": "classic singer-songwriter, 70s-00s, English",
    "joyful": "bright indie pop, 2010s, English",
    "cozy": "warm acoustic folk, 2010s, English",
    "lonely": "quiet bedroom folk, 2000s-now, English",
    "dreamy": "dream pop / shoegaze, 2010s, English",
    "energetic": "indie rock / dance, upbeat, English",
    "tender": "tender acoustic ballad, 2000s-now, English",
}

VISION_PROMPT = """You are a careful photo reader for a music app.
Look at the photo and reply with ONLY a JSON object, no prose, no code fences:
{
  "mood": "one to three English words, lowercase, e.g. quiet nostalgia",
  "caption": "one English sentence, max 140 characters, concrete and observant, no clichés, no addresses like 'you'",
  "scene": "3-6 English words describing the place or subject",
  "colors": ["#rrggbb", "#rrggbb", "#rrggbb"],
  "energy": "low" | "mid" | "high",
  "direction": "short phrase: genre / era / language tendency"
}
Rules: colours must be sampled from the photo, closest to what dominates the frame.
Never mention the app, the model, or the fact that this is an analysis."""


def _extract_json(text: str) -> dict | None:
    if not text:
        return None
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _clean_hex(value: str) -> str:
    value = (value or "").strip().lower()
    if re.fullmatch(r"#[0-9a-f]{6}", value):
        return value
    if re.fullmatch(r"[0-9a-f]{6}", value):
        return "#" + value
    return "#8a8a8a"


def _validate(data: dict | None) -> dict | None:
    if not data:
        return None
    caption = str(data.get("caption") or "").strip().replace("\n", " ")
    if len(caption) < 8:
        return None
    mood = " ".join(str(data.get("mood") or "").strip().lower().split()[:3])
    if not mood:
        return None
    energy = str(data.get("energy") or "").strip().lower()
    if energy not in ENERGY:
        energy = "mid"
    colors = data.get("colors")
    if not isinstance(colors, list):
        colors = []
    colors = [_clean_hex(str(c)) for c in colors][:3]
    while len(colors) < 3:
        colors.append("#8a8a8a")
    return {
        "mood": mood,
        "caption": caption[:140],
        "scene": str(data.get("scene") or "").strip()[:80],
        "colors": colors,
        "energy": energy,
        "direction": str(data.get("direction") or "").strip()[:120],
    }


def _read_model(jpeg: bytes) -> dict | None:
    cfg = settings()
    payload = {
        "model": cfg.llm_vision_model,
        "messages": [
            {"role": "system", "content": VISION_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Read this photo."},
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")},
                    },
                ],
            },
        ],
        "temperature": 0.3,
        "max_tokens": 400,
    }
    for _ in range(2):  # 首次 + 重试 1 次
        try:
            with httpx.Client(timeout=25.0) as client:
                resp = client.post(
                    cfg.llm_base_url + "chat/completions",
                    headers={"Authorization": f"Bearer {cfg.llm_api_key}"},
                    json=payload,
                )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError):
            continue
        reading = _validate(_extract_json(content if isinstance(content, str) else ""))
        if reading:
            return reading
    return None


def _mean_color(img: Image.Image) -> tuple[float, float, float]:
    small = img.resize((64, 64), Image.BILINEAR)
    raw = small.tobytes()
    n = len(raw) // 3
    r = sum(raw[0::3]) / n
    g = sum(raw[1::3]) / n
    b = sum(raw[2::3]) / n
    return r, g, b


def _dominant_colors(img: Image.Image) -> list[str]:
    small = img.resize((96, 96), Image.BILINEAR)
    quantized = small.quantize(colors=3, method=Image.MEDIANCUT).convert("RGB")
    counts = quantized.getcolors(maxcolors=96 * 96) or []
    counts.sort(reverse=True)
    colors = ["#{:02x}{:02x}{:02x}".format(*c[1]) for c in counts[:3]]
    while len(colors) < 3:
        colors.append(colors[-1] if colors else "#8a8a8a")
    return colors


def _mood_from_stats(brightness: float, saturation: float, warmth: float) -> str:
    if brightness < 0.24:
        return "dreamy" if saturation > 0.28 else "lonely"
    if saturation < 0.12:
        return "nostalgic" if brightness < 0.62 else "calm"
    if warmth > 22 and brightness > 0.58:
        return "joyful"
    if warmth > 12 and brightness < 0.58:
        return "cozy"
    if saturation > 0.45 and brightness > 0.52:
        return "energetic"
    if brightness < 0.45:
        return "dreamy"
    if warmth > 6:
        return "tender"
    return "calm"


def _read_local(jpeg: bytes) -> dict:
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    r, g, b = _mean_color(img)
    brightness = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    high, low = max(r, g, b), min(r, g, b)
    saturation = 0.0 if high <= 0 else (high - low) / high
    warmth = r - b
    mood = _mood_from_stats(brightness, saturation, warmth)
    digest = int(hashlib.sha256(jpeg).hexdigest(), 16)
    caption = CAPTIONS[mood][digest % 3]
    energy = "low" if brightness < 0.3 else ("high" if brightness > 0.62 and saturation > 0.3 else "mid")
    return {
        "mood": mood,
        "caption": caption,
        "scene": "",
        "colors": _dominant_colors(img),
        "energy": energy,
        "direction": DIRECTIONS.get(mood, ""),
    }


def read(jpeg: bytes) -> dict:
    """读一张 JPEG，返回 mood/caption/scene/colors/energy/direction。"""
    cfg = settings()
    if cfg.has_model:
        reading = _read_model(jpeg)
        if reading:
            return reading
    return _read_local(jpeg)
