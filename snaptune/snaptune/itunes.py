"""iTunes Search API 封装（公开、免 key），带 24 小时本地缓存。"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from urllib.parse import quote

import httpx

from .config import settings

SEARCH_URL = "https://itunes.apple.com/search"
CACHE_TTL = 24 * 3600
TIMEOUT = 10.0
# iTunes 对同一 IP 有约 20 次/分钟的软限制，串行请求之间留出间隔。
MIN_INTERVAL = 1.1
_last_call = 0.0
_lock = threading.Lock()

_BRACKETS = re.compile(r"[\(\（\[\【].*?[\)\）\]\】]")
_FEAT = re.compile(r"\b(feat\b|ft\b|featuring\b).*$", re.IGNORECASE)
_PUNCT = re.compile(r"[^0-9a-z\u4e00-\u9fff]+")


class ItunesError(RuntimeError):
    """曲库接口不可达（网络错误 / 非 200）。"""


def normalize(text: str) -> str:
    """小写、去括号内容、去 feat.、去标点，用于宽松比对。"""
    s = (text or "").lower()
    s = _BRACKETS.sub(" ", s)
    s = _FEAT.sub(" ", s)
    s = s.replace("&", " and ")
    s = _PUNCT.sub(" ", s)
    return " ".join(s.split())


def matches(want_title: str, want_artist: str, result: dict) -> bool:
    """标题与歌手都宽松匹配（互相包含即算）。"""
    title = normalize(want_title)
    artist = normalize(want_artist)
    got_title = normalize(result.get("trackName", ""))
    got_artist = normalize(result.get("artistName", ""))
    if not title or not got_title:
        return False
    if title not in got_title and got_title not in title:
        return False
    if artist:
        if artist not in got_artist and got_artist not in artist:
            return False
    return True


def _cache_file(term: str, entity: str, limit: int, country: str):
    key = hashlib.sha256(f"{term}|{entity}|{limit}|{country}".encode("utf-8")).hexdigest()[:32]
    return settings().cache_dir / "itunes" / f"{key}.json"


def _read_cache(path) -> list[dict] | None:
    try:
        raw = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict) or time.time() - raw.get("ts", 0) > CACHE_TTL:
        return None
    results = raw.get("results")
    return results if isinstance(results, list) else None


def _write_cache(path, results: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"ts": time.time(), "results": results}, ensure_ascii=False), "utf-8")


def _throttle() -> None:
    global _last_call
    with _lock:
        wait = MIN_INTERVAL - (time.time() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.time()


def _fetch(params: dict) -> list[dict]:
    """带退避重试的请求；403/429/5xx 会被当成限流处理。"""
    last_error = ""
    with httpx.Client(timeout=TIMEOUT, headers={"User-Agent": "Snaptune/1.0"}) as client:
        for attempt in range(4):
            _throttle()
            try:
                resp = client.get(SEARCH_URL, params=params)
            except httpx.HTTPError as exc:
                last_error = str(exc)
                time.sleep(1.5 * (attempt + 1))
                continue
            if resp.status_code == 200:
                payload = resp.json()
                results = payload.get("results") if isinstance(payload, dict) else None
                return results if isinstance(results, list) else []
            if resp.status_code in (403, 429, 500, 502, 503):
                last_error = f"HTTP {resp.status_code}"
                time.sleep(2.0 * (attempt + 1))
                continue
            raise ItunesError(f"Music catalog returned HTTP {resp.status_code}")
    raise ItunesError(f"Could not reach the music catalog: {last_error}")


def search(term: str, entity: str = "song", limit: int = 5, country: str | None = None) -> list[dict]:
    """返回原始 track 列表；网络问题抛 ItunesError。"""
    cfg = settings()
    cfg.ensure_dirs()
    country = country or cfg.itunes_country
    path = _cache_file(term, entity, limit, country)
    cached = _read_cache(path)
    if cached is not None:
        return cached

    params = {
        "term": term,
        "media": "music",
        "entity": entity,
        "limit": str(limit),
        "country": country,
    }
    try:
        results = _fetch(params)
    except ValueError as exc:
        raise ItunesError(f"Music catalog returned unreadable data: {exc}") from exc
    _write_cache(path, results)
    return results


def artwork(url: str, size: int = 600) -> str:
    """把 artworkUrl100 换成 600x600。"""
    if not url:
        return ""
    return re.sub(r"/\d+x\d+bb\.", f"/{size}x{size}bb.", url)


def shape(result: dict) -> dict:
    """把 iTunes 结果整理成 Moment.song 的形状。"""
    title = result.get("trackName", "")
    artist = result.get("artistName", "")
    term = quote(f"{title} {artist}")
    return {
        "track_id": result.get("trackId") or 0,
        "title": title,
        "artist": artist,
        "album": result.get("collectionName", ""),
        "artwork_url": artwork(result.get("artworkUrl100", "")),
        "preview_url": result.get("previewUrl", ""),
        "apple_url": result.get("trackViewUrl", ""),
        "spotify_url": "https://open.spotify.com/search/" + term,
        "youtube_url": "https://www.youtube.com/results?search_query=" + term,
    }


def find(title: str, artist: str, limit: int = 8, country: str | None = None) -> dict | None:
    """按「歌名 歌手」搜，宽松匹配且必须有 previewUrl 才返回。"""
    try:
        results = search(f"{title} {artist}".strip(), entity="song", limit=limit, country=country)
    except ItunesError:
        raise
    for item in results:
        if not isinstance(item, dict):
            continue
        if item.get("previewUrl") and matches(title, artist, item):
            return shape(item)
    return None
