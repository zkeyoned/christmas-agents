"""FastAPI 路由：这一刻页、相册、上传页、API。"""
from __future__ import annotations

import hmac
import re
import secrets
import time
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import core, itunes, picker, playlist, poster, store
from .config import APP_DIR, settings

TEMPLATES_DIR = APP_DIR / "templates"
STATIC_DIR = APP_DIR / "static"

app = FastAPI(title="Snaptune", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

UPLOAD_TTL = 30 * 60
RATE_LIMIT = 6
RATE_WINDOW = 60

_uploads: dict[str, dict] = {}
_hits: dict[str, deque] = defaultdict(deque)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _human_date(iso: str) -> str:
    try:
        dt = datetime.fromisoformat(iso).astimezone()
    except ValueError:
        return ""
    return dt.strftime("%b %-d, %Y · %H:%M")


templates.env.filters["human_date"] = _human_date

_EDITION = re.compile(
    r"\s*[\(\[][^\)\]]*\b(remaster(ed)?|version|edit|mono|stereo|deluxe|live|mix)\b[^\)\]]*[\)\]]",
    re.IGNORECASE,
)


def _clean_title(title: str) -> str:
    """页面上去掉「(2017 Remaster)」「(Greatest Hits Version)」这类版本后缀，原数据不动。"""
    cleaned = _EDITION.sub("", title or "").strip()
    return cleaned or (title or "")


templates.env.filters["clean_title"] = _clean_title


def _error_page(title: str, message: str, status: int) -> HTMLResponse:
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · Snaptune</title>
<link rel="stylesheet" href="/static/app.css">
</head><body class="page">
<main class="notice">
  <h1>{escape(title)}</h1>
  <p>{escape(message)}</p>
</main>
</body></html>"""
    return HTMLResponse(html, status_code=status)


def _issue_upload_token(owner: str) -> str:
    cutoff = time.time()
    for key in [k for k, v in _uploads.items() if v["expires"] < cutoff]:
        _uploads.pop(key, None)
    token = secrets.token_urlsafe(12)
    _uploads[token] = {"owner": owner, "expires": cutoff + UPLOAD_TTL, "used": False}
    return token


def _consume_upload_token(token: str) -> str | None:
    entry = _uploads.pop(token, None)
    if not entry:
        return None
    if entry["expires"] < time.time():
        return None
    return entry["owner"]


def _rate_ok(owner: str) -> bool:
    now = time.time()
    bucket = _hits[owner]
    while bucket and now - bucket[0] > RATE_WINDOW:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT:
        return False
    bucket.append(now)
    return True


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


VISITOR_COOKIE = "snap_owner"
OWN_COOKIE = "snap_own"  # 通过管理链接认领过的记录 id，逗号分隔
COOKIE_AGE = 365 * 24 * 3600
SHOW_COUNT_FROM = 20


def _owned_ids(request: Request) -> list[str]:
    raw = request.cookies.get(OWN_COOKIE, "")
    return [part for part in raw.split(",") if part.isalnum() and len(part) == 8][:60]


def _is_owner(request: Request, moment: dict) -> bool:
    """本人 = 网页访客 cookie 就是这条记录的 owner，或用管理链接认领过这条记录。"""
    visitor = request.cookies.get(VISITOR_COOKIE, "")
    if visitor and hmac.compare_digest(visitor, moment["owner"]):
        return True
    return moment["id"] in _owned_ids(request)


def _christmas_default() -> bool:
    return _now().astimezone().month == 12


def _truthy(value: str) -> bool:
    return str(value or "").strip().lower() in ("1", "true", "on", "yes")


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    # 每个网页访客一个独立 owner（存 cookie），避免所有访客共用一本相册
    owner = request.cookies.get(VISITOR_COOKIE, "")
    if not owner.startswith("web-") or len(owner) > 40:
        owner = "web-" + secrets.token_urlsafe(12)
    token = _issue_upload_token(owner)
    base = settings().public_base_url
    # 首页本身只是跳转，但别人转发首页链接时，预览卡片读的是这一页的标签
    resp = HTMLResponse(
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f'<meta http-equiv="refresh" content="0;url=/u/{escape(token)}">'
        "<title>Snaptune — What does your photo sound like?</title>"
        '<meta property="og:site_name" content="Snaptune">'
        '<meta property="og:title" content="What does your photo sound like?">'
        '<meta property="og:description" content="Drop in a photo. Get the one song that fits it.">'
        f'<meta property="og:image" content="{escape(base)}/static/og-home.png">'
        f'<meta property="og:url" content="{escape(base)}/">'
        '<meta name="twitter:card" content="summary_large_image">'
        "</head><body></body></html>"
    )
    resp.set_cookie(VISITOR_COOKIE, owner, max_age=COOKIE_AGE, httponly=True, samesite="lax")
    return resp


@app.get("/img/{filename}")
def image(filename: str) -> FileResponse:
    if not filename.endswith(".jpg"):
        raise HTTPException(status_code=404)
    moment_id = filename[:-4]
    moment = store.get(moment_id)
    if not moment:
        raise HTTPException(status_code=404)
    path = Path(moment["img_path"])
    if not path.exists():
        raise HTTPException(status_code=404)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/m/{moment_id}", response_class=HTMLResponse)
def moment_page(request: Request, moment_id: str, o: str = ""):
    moment = store.get(moment_id)
    if not moment:
        return _error_page("Moment not found", "This moment is no longer here.", 404)
    if o:
        # 管理链接：口令对就记进 cookie，然后跳回不带口令的地址（分享出去的永远是干净地址）
        resp = RedirectResponse(f"/m/{moment_id}", status_code=303)
        if hmac.compare_digest(store.own_key(moment_id), o):
            ids = [moment_id] + [i for i in _owned_ids(request) if i != moment_id]
            resp.set_cookie(OWN_COOKIE, ",".join(ids[:60]), max_age=COOKIE_AGE, httponly=True, samesite="lax")
        return resp

    view = core.public_view(moment)
    cfg = settings()
    is_owner = _is_owner(request, moment)
    song = view["song"]
    total = store.count_all()
    card_url = ""
    if is_owner and cfg.card_base_url:
        music = f"&music=id:{song['track_id']}" if song.get("track_id") else ""
        card_url = f"{cfg.card_base_url}/make.html?msg={quote(view['caption'])}{music}"
    return templates.TemplateResponse(
        request,
        "moment.html",
        {
            "moment": view,
            "song": song,
            "alternatives": view["alternatives"][:2],
            "accent": (view["colors"] or ["#8a8a8a"])[0],
            "page_url": f"{cfg.public_base_url}/m/{moment_id}",
            "og_image": f"{cfg.public_base_url}/m/{moment_id}/poster.png?fmt=og",
            "title": f"{_clean_title(song.get('title', '')) or 'A moment'} · Snaptune",
            "is_owner": is_owner,
            "journal_url": f"/j/{store.journal_token(moment['owner'])}" if is_owner else "",
            "card_url": card_url,
            "total": total if total >= SHOW_COUNT_FROM else 0,
        },
    )


@app.get("/m/{moment_id}/poster.png")
def moment_poster(moment_id: str, fmt: str = "story", dl: str = "") -> Response:
    moment = store.get(moment_id)
    if not moment or not Path(moment["img_path"]).exists():
        raise HTTPException(status_code=404)
    if fmt not in poster.SIZES:
        fmt = "story"
    path = poster.moment_poster(moment, fmt)
    headers = {"Cache-Control": "public, max-age=300"}
    if dl:
        headers["Content-Disposition"] = f'attachment; filename="snaptune-{moment_id}-{fmt}.png"'
    return FileResponse(path, media_type="image/png", headers=headers)


def _recap_stats(moments: list[dict]) -> dict:
    """相册回顾用的统计。moments 按时间倒序。"""
    moods = Counter(m["mood"] or "calm" for m in moments)
    artists = Counter((m["song"].get("artist") or "").strip() for m in moments)
    artists.pop("", None)
    top_mood = moods.most_common(1)[0][0] if moods else "calm"
    top_artist, top_artist_n = artists.most_common(1)[0] if artists else ("", 0)
    seen: set[str] = set()
    songs: list[dict] = []
    ordered = [m for m in moments if (m["song"].get("artist") or "") == top_artist] + moments
    for m in ordered:
        key = f"{m['song'].get('title')}|{m['song'].get('artist')}"
        if key in seen:
            continue
        seen.add(key)
        songs.append(m["song"])
    span = ""
    try:
        first = datetime.fromisoformat(moments[-1]["created_at"]).astimezone()
        last = datetime.fromisoformat(moments[0]["created_at"]).astimezone()
        span = last.strftime("%b %Y").upper()
        if (first.year, first.month) != (last.year, last.month):
            span = first.strftime("%b").upper() + " – " + span
    except (ValueError, IndexError):
        pass
    return {
        "count": len(moments),
        "span": span,
        "top_mood": top_mood,
        "mood_count": moods.get(top_mood, 0),
        "mood_moments": [m for m in moments if (m["mood"] or "calm") == top_mood][:4],
        "top_artist": top_artist if top_artist_n >= 2 else "",
        "top_artist_count": top_artist_n,
        "top_songs": songs[:3],
    }


RECAP_MIN = 3


@app.get("/j/{token}", response_class=HTMLResponse)
def journal_page(request: Request, token: str) -> HTMLResponse:
    owner = store.owner_by_token(token)
    if not owner:
        return _error_page("Journal not found", "This journal link is not valid any more.", 404)
    moments = [core.public_view(m) for m in store.list_by_owner(owner)]
    context = {
        "moments": moments,
        "token": token,
        "count": len(moments),
        "upload_url": f"/u/{_issue_upload_token(owner)}",
    }
    return templates.TemplateResponse(request, "journal.html", context)


@app.get("/j/{token}/recap", response_class=HTMLResponse)
def recap_page(request: Request, token: str) -> HTMLResponse:
    owner = store.owner_by_token(token)
    if not owner:
        return _error_page("Journal not found", "This journal link is not valid any more.", 404)
    raw = store.list_by_owner(owner)
    moments = [core.public_view(m) for m in raw]
    context = {
        "token": token,
        "moments": moments,
        "enough": len(moments) >= RECAP_MIN,
        "need": max(0, RECAP_MIN - len(moments)),
        "upload_url": f"/u/{_issue_upload_token(owner)}",
        "stats": _recap_stats(moments) if moments else {},
        "accent": (moments[0]["colors"] or ["#8a8a8a"])[0] if moments else "#8a8a8a",
    }
    return templates.TemplateResponse(request, "recap.html", context)


@app.get("/j/{token}/recap.png")
def recap_png(token: str, dl: str = "") -> Response:
    owner = store.owner_by_token(token)
    if not owner:
        raise HTTPException(status_code=404)
    moments = store.list_by_owner(owner)
    if len(moments) < RECAP_MIN:
        raise HTTPException(status_code=404)
    data = poster.recap_poster(moments, _recap_stats(moments))
    headers = {"Cache-Control": "private, max-age=60"}
    if dl:
        headers["Content-Disposition"] = 'attachment; filename="snaptune-recap.png"'
    return Response(data, media_type="image/png", headers=headers)


@app.get("/u/{token}", response_class=HTMLResponse)
def upload_page(request: Request, token: str) -> HTMLResponse:
    entry = _uploads.get(token)
    if not entry or entry["expires"] < time.time():
        return _error_page("Link expired", "This upload link has expired. Ask for a new one.", 410)
    return templates.TemplateResponse(
        request,
        "upload.html",
        {"token": token, "owner": entry["owner"], "christmas": _christmas_default()},
    )


@app.post("/api/upload-token")
def create_upload_token(payload: dict) -> JSONResponse:
    owner = str((payload or {}).get("owner") or "").strip()
    if not owner:
        return JSONResponse({"error": "owner is required."}, status_code=400)
    token = _issue_upload_token(owner)
    base = settings().public_base_url
    return JSONResponse({"token": token, "upload_url": f"{base}/u/{token}", "expires_in": UPLOAD_TTL})


async def _fields(request: Request) -> dict:
    """JSON 或表单都收（agent 发 JSON，网页发表单）。"""
    ctype = request.headers.get("content-type", "")
    try:
        if "application/json" in ctype:
            data = await request.json()
            return data if isinstance(data, dict) else {}
        form = await request.form()
        return {k: v for k, v in form.items() if isinstance(v, str)}
    except Exception:
        return {}


def _playlist_owner(request: Request, fields: dict) -> str:
    owner = str(fields.get("owner") or request.query_params.get("owner") or "").strip()
    return owner or request.cookies.get(VISITOR_COOKIE, "")


@app.post("/api/playlist")
async def import_playlist(request: Request) -> JSONResponse:
    """导入歌单：owner＋url（Apple Music / Spotify 公开歌单链接，或一行一首的歌名列表）。
    返回 {ok, kind, name, found, added, total, sample}。导入的歌之后选歌时优先用。"""
    fields = await _fields(request)
    owner = _playlist_owner(request, fields)
    if not owner or len(owner) > 80:
        return JSONResponse({"error": "owner is required."}, status_code=400)
    if not _rate_ok(owner):
        return JSONResponse({"error": "Too many tries. Wait a minute and try again."}, status_code=429)
    source = str(fields.get("url") or fields.get("text") or "")[:20000]
    try:
        got = playlist.read(source)
    except playlist.PlaylistError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except itunes.ItunesError:
        return JSONResponse({"error": "The music catalog is unreachable right now. Try again in a moment."}, status_code=503)
    added = store.add_own_songs(owner, got["songs"], source=got["kind"])
    total = len(store.own_songs(owner))
    sample = [f"{s.get('title', '')} — {s.get('artist', '')}".strip(" —") for s in got["songs"][:3]]
    return JSONResponse({"ok": True, "kind": got["kind"], "name": got["name"], "found": len(got["songs"]),
                         "added": added, "total": total, "sample": sample})


@app.get("/api/playlist")
def list_playlist(request: Request, owner: str = "") -> JSONResponse:
    owner = owner.strip() or request.cookies.get(VISITOR_COOKIE, "")
    songs = store.own_songs(owner) if owner else []
    return JSONResponse({"total": len(songs), "songs": [{"title": s.get("title", ""), "artist": s.get("artist", "")} for s in songs[:100]]})


@app.post("/api/playlist/clear")
async def clear_playlist(request: Request) -> JSONResponse:
    fields = await _fields(request)
    owner = _playlist_owner(request, fields)
    if not owner:
        return JSONResponse({"error": "owner is required."}, status_code=400)
    return JSONResponse({"ok": True, "removed": store.clear_own_songs(owner)})


def _moment_payload(moment: dict, with_manage: bool = False) -> dict:
    cfg = settings()
    token = store.journal_token(moment["owner"])
    body = core.public_view(moment)
    body["moment_url"] = f"{cfg.public_base_url}/m/{moment['id']}"
    body["journal_url"] = f"{cfg.public_base_url}/j/{token}"
    body["img_url"] = f"{cfg.public_base_url}/img/{moment['id']}.jpg"
    body["poster_url"] = f"{cfg.public_base_url}/m/{moment['id']}/poster.png"
    if with_manage:
        # 给发起人自己用的管理链接（打开后会跳回干净地址）；不要转发这条
        body["manage_url"] = f"{cfg.public_base_url}/m/{moment['id']}?o={store.own_key(moment['id'])}"
    return body


@app.post("/api/moment")
def create_moment(
    image: UploadFile = File(...),
    owner: str = Form(...),
    prefs: str = Form(""),
    upload_token: str = Form(""),
    christmas: str = Form(""),
) -> JSONResponse:
    owner = (owner or "").strip()
    if not owner:
        return JSONResponse({"error": "owner is required."}, status_code=400)
    if upload_token:
        token_owner = _consume_upload_token(upload_token)
        if token_owner is None or token_owner != owner:
            return JSONResponse({"error": "This upload link has already been used or has expired."}, status_code=403)
    if not _rate_ok(owner):
        return JSONResponse({"error": "Too many tries. Wait a minute and try again."}, status_code=429)

    data = image.file.read()
    if len(data) > core.MAX_BYTES:
        return JSONResponse({"error": "That image is over 10 MB. Try a smaller one."}, status_code=413)
    try:
        moment = core.make_moment(data, owner=owner, prefs=prefs or None, christmas=_truthy(christmas))
    except core.TooLarge as exc:
        return JSONResponse({"error": str(exc)}, status_code=413)
    except core.BadImage as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except picker.SongUnavailable as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)
    except itunes.ItunesError:
        return JSONResponse({"error": "The music catalog is unreachable right now. Try again in a moment."}, status_code=503)
    return JSONResponse(_moment_payload(moment, with_manage=True))


@app.post("/api/moment/{moment_id}/another")
def another_moment(request: Request, moment_id: str) -> JSONResponse:
    moment = store.get(moment_id)
    if not moment:
        return JSONResponse({"error": "Moment not found."}, status_code=404)
    if not _rate_ok(moment["owner"]):
        return JSONResponse({"error": "Too many tries. Wait a minute and try again."}, status_code=429)

    exclude = [moment["song"], *moment["alternatives"]]
    path = Path(moment["img_path"])
    if not path.exists():
        return JSONResponse({"error": "This photo is no longer available."}, status_code=410)
    try:
        new_moment = core.make_moment(
            path.read_bytes(), owner=moment["owner"], exclude=exclude, christmas=bool(moment.get("xmas"))
        )
    except picker.SongUnavailable as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)
    except itunes.ItunesError:
        return JSONResponse({"error": "The music catalog is unreachable right now. Try again in a moment."}, status_code=503)
    except core.BadImage:
        return JSONResponse({"error": "This photo can't be read."}, status_code=400)
    return JSONResponse(_moment_payload(new_moment, with_manage=_is_owner(request, moment)))


@app.post("/api/moment/{moment_id}/use")
def use_alternative(request: Request, moment_id: str, index: int = Form(0), key: str = Form("")) -> JSONResponse:
    """把 Also fits 里的一首换成主歌（原主歌退到备选）。只有本人能换。"""
    moment = store.get(moment_id)
    if not moment:
        return JSONResponse({"error": "Moment not found."}, status_code=404)
    allowed = _is_owner(request, moment) or (key and hmac.compare_digest(store.own_key(moment_id), key))
    if not allowed:
        return JSONResponse({"error": "Only the person who made this moment can change its song."}, status_code=403)
    alternatives = list(moment["alternatives"])
    if index < 0 or index >= len(alternatives):
        return JSONResponse({"error": "That song isn't on the list."}, status_code=400)
    chosen = alternatives.pop(index)
    alternatives.insert(index, moment["song"])
    moment["song"], moment["alternatives"] = chosen, alternatives
    store.save(moment)
    poster.clear(moment_id)
    return JSONResponse(_moment_payload(moment))


@app.post("/api/moment/{moment_id}/delete")
def delete_moment(moment_id: str, token: str = Form(...)) -> JSONResponse:
    moment = store.get(moment_id)
    if not moment:
        return JSONResponse({"error": "Moment not found."}, status_code=404)
    expected = store.journal_token(moment["owner"])
    if not token or not hmac.compare_digest(expected, token):
        return JSONResponse({"error": "Wrong token. Not deleted."}, status_code=403)
    store.delete(moment_id)
    poster.clear(moment_id)
    return JSONResponse({"ok": True})
