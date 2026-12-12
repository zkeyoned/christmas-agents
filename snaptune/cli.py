"""命令行跑一张照片，打印结果。"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from snaptune import core, itunes, picker, store  # noqa: E402
from snaptune.config import settings  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Snaptune: one photo, one song.")
    parser.add_argument("image", help="path to the photo")
    parser.add_argument("--owner", default="test-user", help="journal owner (any string)")
    parser.add_argument("--pref", default="", help='song preference, e.g. "something in Chinese"')
    args = parser.parse_args()

    path = Path(args.image)
    if not path.exists():
        print(f"File not found: {path}")
        return 1

    try:
        moment = core.make_moment(path.read_bytes(), owner=args.owner, prefs=args.pref or None)
    except core.TooLarge as exc:
        print(f"Image too large: {exc}")
        return 1
    except core.BadImage as exc:
        print(f"Not an image: {exc}")
        return 1
    except (picker.SongUnavailable, itunes.ItunesError) as exc:
        print(f"Could not pick a song: {exc}")
        return 1

    cfg = settings()
    token = store.journal_token(moment["owner"])
    song = moment["song"]

    print(f"mood      {moment['mood']}")
    print(f"caption   {moment['caption']}")
    print(f"song      {song['title']} — {song['artist']}  ({song['album']})")
    print(f"preview   {song['preview_url']}")
    for i, alt in enumerate(moment["alternatives"], 1):
        print(f"alt #{i}     {alt['title']} — {alt['artist']}")
    print(f"moment    {cfg.public_base_url}/m/{moment['id']}")
    print(f"journal   {cfg.public_base_url}/j/{token}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
