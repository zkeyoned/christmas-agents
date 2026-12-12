"""选歌：模型提候选 → iTunes 核验；全不过 / 无 key 时走保底曲单。"""
from __future__ import annotations

import json
import random
from pathlib import Path

import httpx

from . import itunes
from .config import settings

FALLBACK_FILE = Path(__file__).resolve().parent / "fallback_songs.json"
CHRISTMAS_FILE = Path(__file__).resolve().parent / "christmas_songs.json"

ZH_HINTS = ("chinese", "mandarin", "cantonese", "中文", "华语", "普通话", "国语", "粤语", "中文歌")

PICK_PROMPT = """You are a music supervisor. Given a photo reading, choose exactly 6 real, existing songs
that fit it. Reply with ONLY a JSON array, no prose, no code fences:
[{"title": "exact song title", "artist": "primary artist", "why": "one short English clause"}]
Rules:
- Only real released songs. Never invent titles.
- Prefer songs that exist on Apple Music with a 30-second preview.
- Vary era and artist; avoid picking six hits by the same person.
- If the listener preference asks for a language, era, tempo or mood, follow it.
- If a song is in the avoid list, do not choose it."""


class SongUnavailable(RuntimeError):
    """曲库连不上、或一首可用的歌都找不到。"""


def wants_chinese(prefs: str | None) -> bool:
    text = (prefs or "").lower()
    return any(hint in text for hint in ZH_HINTS)


def _key(song: dict | str) -> str:
    if isinstance(song, dict):
        return itunes.normalize(f"{song.get('title', '')} {song.get('artist', '')}")
    return itunes.normalize(str(song))


def _blocked(candidate: dict, exclude: set[str]) -> bool:
    key = _key(candidate)
    if not key:
        return True
    for item in exclude:
        if not item:
            continue
        if item == key or item in key or key in item:
            return True
    return False


def _model_candidates(reading: dict, prefs: str | None, exclude: set[str]) -> list[dict]:
    cfg = settings()
    avoid = ", ".join(sorted(exclude)) or "none"
    user = json.dumps(
        {
            "reading": reading,
            "preference": (prefs or "").strip() or "none",
            "avoid": avoid,
        },
        ensure_ascii=False,
    )
    payload = {
        "model": cfg.llm_model,
        "messages": [
            {"role": "system", "content": PICK_PROMPT},
            {"role": "user", "content": user},
        ],
        "temperature": 0.7,
        "max_tokens": 700,
    }
    try:
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(
                cfg.llm_base_url + "chat/completions",
                headers={"Authorization": f"Bearer {cfg.llm_api_key}"},
                json=payload,
            )
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"]
    except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError):
        return []

    text = (text or "").strip()
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end <= start:
        return []
    try:
        data = json.loads(text[start : end + 1])
    except ValueError:
        return []
    if not isinstance(data, list):
        return []

    out: list[dict] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        artist = str(item.get("artist") or "").strip()
        if not title or not artist:
            continue
        out.append({"title": title, "artist": artist, "why": str(item.get("why") or "").strip()})
    return out


def _load_fallback(christmas: bool = False) -> dict:
    try:
        return json.loads((CHRISTMAS_FILE if christmas else FALLBACK_FILE).read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _fallback_pools(mood: str, prefs: str | None, christmas: bool = False) -> list[list[dict]]:
    """中文需求优先用 zh 子列表，zh 用尽再退到 en。圣诞模式用圣诞曲单。"""
    data = _load_fallback(christmas)
    bucket = data.get(mood) or data.get("calm") or {}
    english = list(bucket.get("en") or [])
    chinese = list(bucket.get("zh") or [])
    if wants_chinese(prefs) and chinese:
        return [chinese, english]
    return [english or chinese]


def christmas_keys() -> set[str]:
    """圣诞曲单里所有歌的归一化 key（测试和校验用）。"""
    keys: set[str] = set()
    for bucket in _load_fallback(True).values():
        for items in bucket.values():
            keys.update(_key(item) for item in items)
    return keys


def _christmas_pools(mood: str) -> list[list[dict]]:
    """本 mood 的圣诞歌先上；被排除光了再用其他 mood 的补。"""
    data = _load_fallback(True)
    own = list((data.get(mood) or data.get("cozy") or {}).get("en") or [])
    rest = [item for key, bucket in data.items() if key != mood for item in (bucket.get("en") or [])]
    return [own, rest]


# 偏好里说到的风格 → 保底曲单里的风格标签 "g"（12/13 曲库扩到每类 30+ 首时加）
STYLE_WORDS = {
    "jazz": ("jazz", "jazzy", "swing", "bossa"),
    "rock": ("rock", "guitar", "punk", "grunge"),
    "hiphop": ("hip hop", "hip-hop", "hiphop", "rap", "rapper"),
    "rnb": ("r&b", "rnb", "r and b", "neo soul"),
    "acoustic": ("acoustic", "folk", "unplugged", "singer-songwriter"),
    "electronic": ("electronic", "edm", "house", "synth", "techno", "club"),
    "classical": ("classical", "orchestra", "orchestral", "piano", "instrumental", "no vocals", "no lyrics"),
    "country": ("country", "nashville", "cowboy"),
    "soul": ("soul", "funk", "motown", "groove"),
    "pop": ("pop",),
    "indie": ("indie", "alternative", "alt"),
    "latin": ("latin", "reggaeton", "salsa", "spanish"),
    "reggae": ("reggae",),
}


def styles_of(prefs: str | None) -> set[str]:
    text = f" {(prefs or '').lower()} "
    out = set()
    for style, words in STYLE_WORDS.items():
        if any(f" {w} " in text or f" {w}," in text or f" {w}." in text for w in words):
            out.add(style)
    if "classical" in out and ("no vocals" in text or "instrumental" in text):
        out.add("jazz")
    return out


def _fallback(reading: dict, prefs: str | None, exclude: set[str], seed: int, christmas: bool = False) -> list[dict]:
    rng = random.Random(seed)
    verified: list[dict] = []
    mood = reading.get("mood", "calm")
    pools = _christmas_pools(mood) if christmas else _fallback_pools(mood, prefs)
    styles = set() if christmas else styles_of(prefs)
    for pool in pools:
        if not pool:
            continue
        rng.shuffle(pool)
        if styles:  # 说了风格就先试这个风格的歌（稳定排序，同风格内仍是随机顺序）
            pool.sort(key=lambda item: item.get("g") not in styles)
        attempts = 0
        for item in pool:
            title = str(item.get("title") or "").strip()
            artist = str(item.get("artist") or "").strip()
            if not title:
                continue
            if _blocked({"title": title, "artist": artist}, exclude):
                continue
            attempts += 1
            if attempts > 10:
                break
            try:
                track = itunes.find(title, artist)
            except itunes.ItunesError as exc:
                raise SongUnavailable("The music catalog is unreachable right now. Try again in a moment.") from exc
            if track:
                verified.append(track)
            if len(verified) >= 3:
                return verified
        if verified:
            return verified
    raise SongUnavailable("Couldn't find a fitting song this time. Try another photo.")


XMAS_WORDS = ("christmas", "xmas", "santa", "snow", "jingle", "holiday", "noel", "sleigh", "mistletoe", "reindeer",
              "winter", "bells", "navidad", "december", "merry", "silent night", "holy night", "carol")


def _own(reading: dict, own: list[dict], exclude: set[str], seed: int, christmas: bool) -> list[dict]:
    """这个人自己导入的歌里挑最多 3 首：和这张照片情绪对得上的先试；没核验过的现场查 iTunes。"""
    rng = random.Random(seed ^ 0x5EED)
    pool = [dict(s) for s in own if not _blocked(s, exclude)]
    if christmas:
        xmas = christmas_keys()
        pool = [s for s in pool if _key(s) in xmas or any(w in f"{s.get('title', '')}".lower() for w in XMAS_WORDS)]
    if not pool:
        return []
    rng.shuffle(pool)
    mood_keys = set()
    for bucket in (_load_fallback(christmas).get(reading.get("mood", "calm")) or {}).values():
        mood_keys.update(_key(item) for item in bucket)
    pool.sort(key=lambda s: _key(s) not in mood_keys)
    verified: list[dict] = []
    lookups = 0
    for song in pool:
        if song.get("preview_url"):
            song.pop("g", None)
            verified.append(song)
        elif lookups < 8:
            lookups += 1
            try:
                track = itunes.find(str(song.get("title") or ""), str(song.get("artist") or ""))
            except itunes.ItunesError as exc:
                raise SongUnavailable("The music catalog is unreachable right now. Try again in a moment.") from exc
            if track:
                verified.append(track)
        if len(verified) >= 3:
            break
    return verified


def pick(
    reading: dict,
    prefs: str | None = None,
    exclude: list | None = None,
    seed: int = 0,
    christmas: bool = False,
    own: list[dict] | None = None,
) -> dict:
    """返回 {song, alternatives, source}。圣诞模式固定走核验过的圣诞曲单，不问模型。
    own＝这个人自己导入的歌，有就先从里面挑（source 记成 "yours"），不够 3 首用曲库补备选。"""
    exclude_set = {_key(item) for item in (exclude or [])}
    exclude_set.discard("")

    if own:
        mine = _own(reading, own, exclude_set, seed, christmas)
        if mine:
            if len(mine) < 3:
                try:
                    more = _fallback(reading, prefs, exclude_set | {_key(s) for s in mine}, seed, christmas=christmas)
                except SongUnavailable:
                    more = []
                mine += more[: 3 - len(mine)]
            return {"song": mine[0], "alternatives": mine[1:3], "source": "yours"}

    cfg = settings()
    if christmas:
        verified = _fallback(reading, prefs, exclude_set, seed, christmas=True)
        return {"song": verified[0], "alternatives": verified[1:3], "source": "christmas"}
    if cfg.has_model:
        candidates = _model_candidates(reading, prefs, exclude_set)
        if candidates:
            verified: list[dict] = []
            for candidate in candidates:
                if _blocked(candidate, exclude_set):
                    continue
                try:
                    track = itunes.find(candidate["title"], candidate["artist"])
                except itunes.ItunesError as exc:
                    raise SongUnavailable("The music catalog is unreachable right now. Try again in a moment.") from exc
                if track:
                    track["why"] = candidate.get("why", "")
                    verified.append(track)
                if len(verified) >= 3:
                    break
            if verified:
                return {
                    "song": verified[0],
                    "alternatives": verified[1:3],
                    "source": "model",
                }

    verified = _fallback(reading, prefs, exclude_set, seed)
    return {"song": verified[0], "alternatives": verified[1:3], "source": "local"}
