"""SQLite 存储 + 相册 token。"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS moments (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    created_at TEXT NOT NULL,
    img_path TEXT NOT NULL,
    mood TEXT NOT NULL DEFAULT '',
    caption TEXT NOT NULL DEFAULT '',
    colors TEXT NOT NULL DEFAULT '[]',
    song TEXT NOT NULL DEFAULT '{}',
    alternatives TEXT NOT NULL DEFAULT '[]',
    source TEXT NOT NULL DEFAULT 'local',
    xmas INTEGER NOT NULL DEFAULT 0,
    why TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_moments_owner ON moments(owner, created_at DESC);

CREATE TABLE IF NOT EXISTS own_songs (
    owner TEXT NOT NULL,
    song_key TEXT NOT NULL,
    song TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    added_at TEXT NOT NULL,
    PRIMARY KEY (owner, song_key)
);

CREATE TABLE IF NOT EXISTS owners (
    owner TEXT PRIMARY KEY,
    token TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _db_path() -> Path:
    cfg = settings()
    cfg.ensure_dirs()
    return cfg.data_dir / "snaptune.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path(), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    _migrate(conn)
    return conn


# P1 建的库没有这些列：按需补上（老数据走默认值）
_ADDED_COLUMNS = {
    "xmas": "INTEGER NOT NULL DEFAULT 0",
    "why": "TEXT NOT NULL DEFAULT ''",
}


def _migrate(conn: sqlite3.Connection) -> None:
    have = {row["name"] for row in conn.execute("PRAGMA table_info(moments)")}
    for name, ddl in _ADDED_COLUMNS.items():
        if name not in have:
            conn.execute(f"ALTER TABLE moments ADD COLUMN {name} {ddl}")


def new_id() -> str:
    """8 位 base32 随机 id。"""
    return base64.b32encode(os.urandom(5)).decode("ascii").lower()


def secret() -> bytes:
    """JOURNAL_SECRET，没有就首次生成并存进 DATA_DIR/secret。"""
    value = os.environ.get("JOURNAL_SECRET", "").strip()
    if value:
        return value.encode("utf-8")
    path = settings().data_dir / "secret"
    if path.exists():
        payload = path.read_bytes().strip()
        if payload:
            return payload
    payload = secrets.token_hex(32).encode("ascii")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    path.chmod(0o600)
    return payload


def journal_token(owner: str) -> str:
    return hmac.new(secret(), owner.encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def touch_owner(owner: str) -> str:
    token = journal_token(owner)
    with _connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO owners (owner, token, created_at) VALUES (?, ?, ?)",
            (owner, token, datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )
    return token


def save(moment: dict) -> dict:
    with _connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO moments "
            "(id, owner, created_at, img_path, mood, caption, colors, song, alternatives, source, xmas, why) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                moment["id"],
                moment["owner"],
                moment["created_at"],
                moment["img_path"],
                moment.get("mood", ""),
                moment.get("caption", ""),
                json.dumps(moment.get("colors", []), ensure_ascii=False),
                json.dumps(moment.get("song", {}), ensure_ascii=False),
                json.dumps(moment.get("alternatives", []), ensure_ascii=False),
                moment.get("source", "local"),
                1 if moment.get("xmas") else 0,
                moment.get("why", ""),
            ),
        )
    return moment


def _row_to_moment(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "owner": row["owner"],
        "created_at": row["created_at"],
        "img_path": row["img_path"],
        "mood": row["mood"],
        "caption": row["caption"],
        "colors": json.loads(row["colors"] or "[]"),
        "song": json.loads(row["song"] or "{}"),
        "alternatives": json.loads(row["alternatives"] or "[]"),
        "source": row["source"],
        "xmas": bool(row["xmas"]),
        "why": row["why"] or "",
    }


def get(moment_id: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM moments WHERE id = ?", (moment_id,)).fetchone()
    return _row_to_moment(row) if row else None


def list_by_owner(owner: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM moments WHERE owner = ? ORDER BY created_at DESC, rowid DESC", (owner,)
        ).fetchall()
    return [_row_to_moment(r) for r in rows]


def count_all() -> int:
    with _connect() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM moments").fetchone()[0])


def own_key(moment_id: str) -> str:
    """管理链接里的短口令：只对这一条记录有效，和相册 token 无关。"""
    return hmac.new(secret(), f"own:{moment_id}".encode("utf-8"), hashlib.sha256).hexdigest()[:12]


def delete(moment_id: str) -> dict | None:
    moment = get(moment_id)
    if not moment:
        return None
    with _connect() as conn:
        conn.execute("DELETE FROM moments WHERE id = ?", (moment_id,))
    Path(moment["img_path"]).unlink(missing_ok=True)
    return moment


def owner_by_token(token: str) -> str | None:
    if not token or len(token) != 16:
        return None
    with _connect() as conn:
        row = conn.execute("SELECT owner FROM owners WHERE token = ?", (token,)).fetchone()
    if not row:
        return None
    owner = row["owner"]
    # 双保险：token 必须能由 owner 重新算出（防止库被改）
    if hmac.compare_digest(journal_token(owner), token):
        return owner
    return None


# ---- 自己导入的歌（playlist.py）：选歌时先从这里挑 ----
OWN_LIMIT = 500


def add_own_songs(owner: str, songs: list[dict], source: str = "") -> int:
    """并进这个人的歌单，同一首（歌名＋歌手归一化）不重复；返回新加了几首。"""
    from .itunes import normalize

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    added = 0
    with _connect() as conn:
        have = int(conn.execute("SELECT COUNT(*) FROM own_songs WHERE owner = ?", (owner,)).fetchone()[0])
        for song in songs:
            if have + added >= OWN_LIMIT:
                break
            key = normalize(f"{song.get('title', '')} {song.get('artist', '')}")
            if not key:
                continue
            cur = conn.execute(
                "INSERT OR IGNORE INTO own_songs (owner, song_key, song, source, added_at) VALUES (?, ?, ?, ?, ?)",
                (owner, key, json.dumps(song, ensure_ascii=False), source, now),
            )
            added += cur.rowcount
    return added


def own_songs(owner: str) -> list[dict]:
    if not owner:
        return []
    with _connect() as conn:
        rows = conn.execute("SELECT song FROM own_songs WHERE owner = ? ORDER BY added_at, rowid", (owner,)).fetchall()
    return [json.loads(r["song"]) for r in rows]


def clear_own_songs(owner: str) -> int:
    with _connect() as conn:
        return conn.execute("DELETE FROM own_songs WHERE owner = ?", (owner,)).rowcount
