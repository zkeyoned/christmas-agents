"""核心流程：make_moment —— P2 的 agent 只需要调这一个函数。"""
from __future__ import annotations

import hashlib
import io
from datetime import datetime, timezone

from PIL import Image, ImageOps

from . import picker, store, vision, why as why_mod
from .config import settings

MAX_BYTES = 10 * 1024 * 1024
MAX_EDGE = 1024
JPEG_QUALITY = 85


class BadImage(ValueError):
    """不是可识别的图片。"""


class TooLarge(BadImage):
    """超过 10MB。"""


def prepare_image(image_bytes: bytes) -> Image.Image:
    """校验、转正、去 EXIF、缩到长边 1024。"""
    if not image_bytes:
        raise BadImage("No image received.")
    if len(image_bytes) > MAX_BYTES:
        raise TooLarge("That image is over 10 MB. Try a smaller one.")
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img.load()
    except Exception as exc:  # Pillow 抛的异常类型很杂，统一收口
        raise BadImage("That file isn't an image we can read.") from exc
    try:
        img = ImageOps.exif_transpose(img)
    except Exception:
        pass
    # 重建像素，彻底丢掉 info / EXIF / ICC
    img = img.convert("RGB")
    img = Image.frombytes("RGB", img.size, img.tobytes())
    img.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)
    return img


def make_moment(
    image_bytes: bytes,
    owner: str,
    prefs: str | None = None,
    exclude: list | None = None,
    christmas: bool = False,
) -> dict:
    """把一张照片变成一个 moment（读图 → 选歌 → 存库）。christmas=True 时只从圣诞曲单里选。"""
    owner = (owner or "").strip()
    if not owner:
        raise ValueError("owner is required.")

    img = prepare_image(image_bytes)
    moment_id = store.new_id()

    cfg = settings()
    cfg.ensure_dirs()
    path = cfg.img_dir / f"{moment_id}.jpg"
    img.save(path, "JPEG", quality=JPEG_QUALITY, optimize=True)

    try:
        jpeg = path.read_bytes()
        reading = vision.read(jpeg)
        seed = int(hashlib.sha256(jpeg).hexdigest()[:16], 16)
        choice = picker.pick(reading, prefs=prefs, exclude=exclude, seed=seed, christmas=christmas, own=store.own_songs(owner))
    except Exception:
        path.unlink(missing_ok=True)
        raise

    moment = {
        "id": moment_id,
        "owner": owner,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "img_path": str(path),
        "mood": reading["mood"],
        "caption": reading["caption"],
        "colors": reading["colors"],
        "song": choice["song"],
        "alternatives": choice["alternatives"],
        "source": choice["source"],
        "xmas": bool(christmas),
        "why": _why(reading, choice, christmas, seed),
    }
    store.save(moment)
    store.touch_owner(owner)
    return moment


def _why(reading: dict, choice: dict, christmas: bool, seed: int) -> str:
    text = why_mod.explain(reading, choice["song"], christmas=christmas, seed=seed)
    if choice.get("source") == "yours":  # 从他自己导入的歌里挑的，说一声
        return "From your own playlist. " + text
    return text


def public_view(moment: dict) -> dict:
    """去掉服务器路径等内部字段，给 API / 模板用。"""
    return {
        "id": moment["id"],
        "owner": moment["owner"],
        "created_at": moment["created_at"],
        "mood": moment["mood"],
        "caption": moment["caption"],
        "colors": moment["colors"],
        "song": moment["song"],
        "alternatives": moment["alternatives"],
        "source": moment["source"],
        "xmas": bool(moment.get("xmas")),
        "why": moment.get("why", ""),
        "img_url": f"/img/{moment['id']}.jpg",
    }
