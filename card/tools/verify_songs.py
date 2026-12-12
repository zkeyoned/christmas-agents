#!/usr/bin/env python3
"""核验预置的 6 首配乐：trackId 现在还能查到、有 previewUrl、歌名歌手对得上。

用法（在 card/ 下）：python3 tools/verify_songs.py
曲目表从 c/config.js 的 MUSIC_PRESETS 里读，避免两边各存一份。
只用标准库；本机 Python 缺根证书时自动退回 curl。
"""

import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "c" / "config.js"

ENTRY = re.compile(
    r"(\w+):\s*\{\s*name:\s*(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'),\s*"
    r"artist:\s*(\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'),\s*trackId:\s*\"(\d+)\"\s*\}"
)


def unquote(s):
    return s[1:-1].replace('\\"', '"').replace("\\'", "'")


def load_presets():
    src = CONFIG.read_text(encoding="utf-8")
    block = src.split("MUSIC_PRESETS", 1)
    if len(block) < 2:
        raise SystemExit("c/config.js 里找不到 MUSIC_PRESETS")
    out = []
    for key, name, artist, track in ENTRY.findall(block[1]):
        out.append(
            {
                "key": key,
                "name": unquote(name),
                "artist": unquote(artist),
                "trackId": track,
            }
        )
        if len(out) == 6:
            break
    if len(out) != 6:
        raise SystemExit(f"MUSIC_PRESETS 应有 6 首，解析到 {len(out)} 首")
    return out


def lookup(track_id):
    url = f"https://itunes.apple.com/lookup?id={track_id}&country=us"
    raw = ""
    global _CURL_WARNED
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            raw = r.read().decode("utf-8")
    except Exception as exc:  # 证书 / 代理问题都退回 curl
        if not _CURL_WARNED:
            print(f"  (urllib 失败：{type(exc).__name__}，这个环境改用 curl)")
            _CURL_WARNED = True
        raw = subprocess.run(
            ["curl", "-sS", "--max-time", "25", url], capture_output=True, text=True
        ).stdout
    return json.loads(raw) if raw.strip() else {}


_CURL_WARNED = False


def norm(s):
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def main():
    presets = load_presets()
    failed = 0
    for p in presets:
        data = lookup(p["trackId"])
        results = data.get("results") or []
        row = results[0] if results else None
        if not row:
            print(f"FAIL {p['key']:<8} {p['trackId']}  查不到这个 trackId")
            failed += 1
            continue
        preview = row.get("previewUrl") or ""
        view = row.get("trackViewUrl") or ""
        store_name = row.get("trackName") or ""
        # 显示名是短标题，商店名可能带括号副标题，允许前缀匹配
        name_ok = norm(store_name).startswith(norm(p["name"]))
        artist_ok = norm(row.get("artistName")) == norm(p["artist"])
        ok = bool(preview) and bool(view) and name_ok and artist_ok
        if not ok:
            failed += 1
        print(
            ("PASS " if ok else "FAIL ")
            + f"{p['key']:<8} {p['trackId']:<11} {store_name} — {row.get('artistName')}"
        )
        if not name_ok:
            print(f"       歌名对不上，config.js 写的是：{p['name']}")
        if not artist_ok:
            print(f"       歌手对不上，config.js 写的是：{p['artist']}")
        if not preview:
            print("       没有 previewUrl（试听拿不到）")
        else:
            print(f"       试听 {preview.split('?')[0].rsplit('/', 1)[-1][:44]}…")
        if not view:
            print("       没有 trackViewUrl")
    print(f"\n6 首中 {6 - failed} 首通过")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
