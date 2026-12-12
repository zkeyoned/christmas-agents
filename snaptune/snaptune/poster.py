"""分享海报：服务端用 Pillow 画，三种尺寸 + 相册回顾海报。

story  1080×1920  Instagram / 微信竖版
square 1080×1080  方版
og     1200×630   链接预览图（不放二维码）

约束：海报里只出现这一条记录的公开地址，绝不出现相册 token。
专辑封面抓不到就画占位块，任何网络问题都不能让海报出不来。
"""
from __future__ import annotations

import hashlib
import io
import random
import threading
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import httpx
import qrcode
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from .config import APP_DIR, settings

FONT_DIR = APP_DIR / "static" / "fonts"
SIZES = {"story": (1080, 1920), "square": (1080, 1080), "og": (1200, 630)}
VERSION = "v5"  # 改版式时 +1，旧缓存自动作废

WHITE = (255, 255, 255)
CTA = "What does your photo sound like?"
LABEL = "THIS MOMENT SOUNDS LIKE"


# ---------------------------------------------------------------- 字体与文字

@lru_cache(maxsize=64)
def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size)


def _needs_cjk(text: str) -> bool:
    return any(ord(ch) > 0x2E7F for ch in text)


def _pick(name: str, text: str, size: int) -> ImageFont.FreeTypeFont:
    """含中日文时整行换成 Noto Sans SC，避免豆腐块。"""
    if _needs_cjk(text):
        return _font("NotoSansSC-Bold.otf", size)
    return _font(name, size)


def _width(text: str, font: ImageFont.FreeTypeFont, tracking: float = 0) -> float:
    return font.getlength(text) + tracking * max(0, len(text) - 1)


def _ellipsize(text: str, font: ImageFont.FreeTypeFont, max_width: float) -> str:
    if font.getlength(text) <= max_width:
        return text
    while text and font.getlength(text.rstrip() + "…") > max_width:
        text = text[:-1]
    return text.rstrip() + "…"


def _wrap(text: str, font: ImageFont.FreeTypeFont, max_width: float, max_lines: int) -> list[str]:
    """按词折行；没有空格的长串（中文）按字折。超出行数的最后一行加省略号。"""
    text = " ".join((text or "").split())
    if not text:
        return []
    units = text.split(" ") if " " in text and not _needs_cjk(text) else list(text)
    joiner = " " if " " in text and not _needs_cjk(text) else ""
    lines: list[str] = []
    current = ""
    index = 0
    while index < len(units):
        trial = (current + joiner + units[index]) if current else units[index]
        if font.getlength(trial) <= max_width or not current:
            current = trial
            index += 1
            continue
        lines.append(current)
        current = ""
        if len(lines) == max_lines - 1:
            rest = joiner.join(units[index:])
            lines.append(_ellipsize(rest, font, max_width))
            return lines
    if current:
        lines.append(_ellipsize(current, font, max_width))
    return lines[:max_lines]


def _fit(text: str, name: str, max_size: int, min_size: int, max_width: float, max_lines: int):
    """从大到小找一个字号，让文字在 max_lines 行内放下且不被截断；都不行就用最小号截断。"""
    size = max_size
    while size > min_size:
        font = _pick(name, text, size)
        lines = _wrap(text, font, max_width, max_lines)
        if lines and not lines[-1].endswith("…") and all(font.getlength(l) <= max_width for l in lines):
            return font, lines
        size -= 4
    font = _pick(name, text, min_size)
    return font, _wrap(text, font, max_width, max_lines)


def _text(draw: ImageDraw.ImageDraw, xy, text: str, font, fill, tracking: float = 0, anchor: str = "la") -> None:
    if not tracking:
        draw.text(xy, text, font=font, fill=fill, anchor=anchor)
        return
    x, y = xy
    if anchor[0] == "m":
        x -= _width(text, font, tracking) / 2
    elif anchor[0] == "r":
        x -= _width(text, font, tracking)
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill, anchor="l" + anchor[1])
        x += font.getlength(ch) + tracking


# ---------------------------------------------------------------- 图像小工具

def _rounded(img: Image.Image, radius: int) -> Image.Image:
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.size[0] - 1, img.size[1] - 1), radius=radius, fill=255)
    out = img.convert("RGBA")
    out.putalpha(mask)
    return out


def _paste_card(canvas: Image.Image, img: Image.Image, xy: tuple[int, int], radius: int, shadow: int = 46) -> None:
    """带柔和投影和一圈细白边贴上去。"""
    x, y = xy
    w, h = img.size
    if shadow:
        pad = shadow * 2
        layer = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle(
            (pad, pad + shadow // 2, pad + w, pad + h + shadow // 2), radius=radius, fill=(0, 0, 0, 150)
        )
        layer = layer.filter(ImageFilter.GaussianBlur(shadow))
        canvas.alpha_composite(layer, (x - pad, y - pad))
    canvas.alpha_composite(_rounded(img, radius), (x, y))
    ImageDraw.Draw(canvas).rounded_rectangle(
        (x, y, x + w - 1, y + h - 1), radius=radius, outline=(255, 255, 255, 46), width=2
    )


def _vivid(rgb: tuple[int, int, int], sat: float = 0.62, light: float = 0.52) -> tuple[int, int, int]:
    """把照片里偏灰、偏暗的主色提亮提饱和，做背景渐变用（不然整张海报发黑发闷）。"""
    import colorsys

    h, l, s_ = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
    if s_ < 0.08:  # 几乎是灰：给一点暖色，别出现纯灰
        h = 0.08
    r, g, b = colorsys.hls_to_rgb(h, max(l, light) if l < light else min(l, 0.7), max(s_, sat))
    return int(r * 255), int(g * 255), int(b * 255)


def _palette(colors: list, n: int = 3) -> list[tuple[int, int, int]]:
    base = [_hex(c) for c in (colors or []) if c] or [(196, 120, 92), (88, 92, 170)]
    while len(base) < n:
        r, g, b = base[-1]
        base.append((b, r, g))  # 不够就转一下色相凑
    return [_vivid(c) for c in base[:n]]


def _gradient(size: tuple[int, int], c1, c2, angle: int = -35) -> Image.Image:
    """对角线渐变（整张小图算好再放大，很快）。"""
    import math

    w, h = size
    n = 48
    sw, sh = (n, max(2, round(n * h / w))) if w >= h else (max(2, round(n * w / h)), n)
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    vals = [(x / (sw - 1) - 0.5) * ca * w / max(w, h) - (y / (sh - 1) - 0.5) * sa * h / max(w, h)
            for y in range(sh) for x in range(sw)]
    lo, hi = min(vals), max(vals)
    small = Image.new("L", (sw, sh))
    small.putdata([int(255 * (v - lo) / (hi - lo or 1)) for v in vals])
    mask = small.resize(size, Image.BICUBIC)
    return Image.composite(Image.new("RGB", size, c2), Image.new("RGB", size, c1), mask)


def _glow(canvas: Image.Image, spots: list[tuple[float, float, float, tuple[int, int, int], int]]) -> None:
    """柔光：几团大光斑（x, y, 半径占宽比, 颜色, 透明度），四分之一分辨率画好放大。"""
    w, h = canvas.size
    q = 4
    layer = Image.new("RGBA", (w // q, h // q), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for fx, fy, fr, color, alpha in spots:
        cx, cy, r = fx * w / q, fy * h / q, fr * w / q
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(w / q / 7)).resize((w, h), Image.BICUBIC)
    canvas.alpha_composite(layer)


def _grain(canvas: Image.Image, strength: int = 16, seed: int = 0) -> None:
    """胶片颗粒：中性灰噪点，低透明度叠上去。"""
    w, h = canvas.size
    noise = Image.effect_noise((w // 2, h // 2), 64).resize((w, h), Image.NEAREST)
    layer = Image.merge("RGBA", (noise, noise, noise, Image.new("L", (w, h), strength)))
    canvas.alpha_composite(layer)


def _backdrop(photo: Image.Image | None, size: tuple[int, int], colors: list) -> Image.Image:
    """照片放大模糊、提亮提饱和，再叠一层照片主色渐变和柔光。照片读不出来就只用渐变，绝不出现黑底。"""
    w, h = size
    pal = _palette(colors)
    wash = _gradient(size, pal[0], pal[1])
    if photo is not None:
        small = ImageOps.fit(photo, (max(8, w // 10), max(8, h // 10)), Image.LANCZOS)
        small = ImageEnhance.Color(small).enhance(1.6)
        small = small.filter(ImageFilter.GaussianBlur(6))
        bg = small.resize(size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(18))
        from PIL import ImageStat

        lum = ImageStat.Stat(bg.convert("L").resize((16, 16))).mean[0]
        if lum < 110:  # 夜景、暗照片：往上提，别让整张海报发黑
            bg = ImageEnhance.Brightness(bg).enhance(min(2.2, 110 / max(lum, 20)))
        bg = Image.blend(bg, wash, 0.34)
    else:
        bg = wash
    canvas = bg.convert("RGBA")
    _glow(canvas, [(0.12, 0.08, 0.45, (255, 244, 230), 70), (0.92, 0.55, 0.5, pal[2], 90), (0.3, 0.95, 0.5, pal[0], 70)])
    # 底部轻轻压一点，白字和二维码更清楚；顶部留亮
    shade = Image.linear_gradient("L").resize((1, h)).point(lambda v: int(max(0, v - 150) * 0.9))
    dark = Image.new("RGBA", size, (10, 8, 14, 255))
    dark.putalpha(shade.resize(size))
    canvas.alpha_composite(dark)
    return canvas


def _frost(canvas: Image.Image, box: tuple[int, int, int, int], radius: int, tint: int = 40, outline: int = 70,
           dark: bool = True) -> None:
    """毛玻璃块（Instagram 贴纸那种）：把底下这块模糊，压暗一点（白字在亮背景上也清楚），圆角贴回去。"""
    x0, y0, x1, y1 = [int(v) for v in box]
    region = canvas.crop((x0, y0, x1, y1)).convert("RGB").filter(ImageFilter.GaussianBlur(22))
    region = Image.blend(region, Image.new("RGB", region.size, (14, 12, 20) if dark else (255, 255, 255)), tint / 100)
    canvas.alpha_composite(_rounded(region, radius), (x0, y0))
    ImageDraw.Draw(canvas).rounded_rectangle((x0, y0, x1 - 1, y1 - 1), radius=radius, outline=(255, 255, 255, outline), width=2)


def _shadow_text(canvas: Image.Image, xy, text: str, font, fill=WHITE, anchor: str = "la", blur: int = 10, alpha: int = 120) -> None:
    """白字下面垫一层模糊暗影，亮背景上也读得清。"""
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((xy[0], xy[1] + 3), text, font=font, fill=(0, 0, 0, alpha), anchor=anchor)
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))
    ImageDraw.Draw(canvas).text(xy, text, font=font, fill=fill, anchor=anchor)


def _chip(canvas: Image.Image, xy, text: str, font, anchor: str = "l", tracking: float = 0, pad=(26, 16)) -> int:
    """毛玻璃小胶囊 + 字；返回胶囊宽度。anchor l/r 指 x 是左边还是右边。"""
    tw = _width(text, font, tracking)
    w, h = int(tw + pad[0] * 2), int(font.size + pad[1] * 2)
    x = xy[0] if anchor == "l" else xy[0] - w
    y = xy[1]
    _frost(canvas, (x, y, x + w, y + h), radius=h // 2, tint=30, outline=60)
    _text(ImageDraw.Draw(canvas), (x + pad[0], y + h / 2), text, font, WHITE, tracking=tracking, anchor="lm")
    return w


def _tilt(img: Image.Image, degrees: float) -> Image.Image:
    return img.convert("RGBA").rotate(degrees, resample=Image.BICUBIC, expand=True)


def _photo_card(photo: Image.Image, w: int, h: int, radius: int, border: int = 0) -> Image.Image:
    """圆角照片；border>0 时外面包一圈白边（拍立得感）。"""
    pic = _rounded(ImageOps.fit(photo, (w, h), Image.LANCZOS), max(4, radius - border // 2))
    if not border:
        return pic
    card = Image.new("RGBA", (w + border * 2, h + border * 2), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle((0, 0, card.width - 1, card.height - 1), radius=radius, fill=(250, 248, 244, 255))
    card.alpha_composite(pic, (border, border))
    return card


def _drop(canvas: Image.Image, img: Image.Image, xy: tuple[int, int], shadow: int = 34, alpha: int = 120) -> None:
    """按图片自身的透明轮廓投影后贴上（旋转过的卡片也能用）。"""
    x, y = xy
    if shadow:
        pad = shadow * 2
        sh = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
        a = img.getchannel("A").point(lambda v: v * alpha // 255)
        black = Image.new("RGBA", img.size, (8, 6, 12, 255))
        black.putalpha(a)
        sh.alpha_composite(black, (pad, pad + shadow // 2))
        canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(shadow * 0.8)), (x - pad, y - pad))
    canvas.alpha_composite(img, (x, y))


def _bars(draw: ImageDraw.ImageDraw, x: int, y: int, h: int, color, n: int = 4, seed: int = 0) -> None:
    """音乐贴纸右边那几根跳动的竖条。"""
    rng = random.Random(seed)
    bw = max(5, h // 7)
    for i in range(n):
        bh = int(h * rng.uniform(0.35, 1.0))
        bx = x + i * (bw + bw // 1.4)
        draw.rounded_rectangle((bx, y + h - bh, bx + bw, y + h), radius=bw // 2, fill=color)


def _sticker(song: dict, width: int, accent, seed: int = 0, scale: float = 1.0) -> Image.Image:
    """Instagram 音乐贴纸：白底圆角，封面＋粗体歌名＋歌手＋跳动竖条。"""
    art_size = int(150 * scale)
    pad = int(26 * scale)
    h = art_size + pad * 2
    card = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle((0, 0, width - 1, h - 1), radius=int(36 * scale), fill=(255, 255, 255, 246))
    art = _rounded(_art(song, art_size, accent=accent), int(22 * scale))
    card.alpha_composite(art, (pad, pad))
    draw = ImageDraw.Draw(card)
    bars_w = int(60 * scale)
    tx = pad + art_size + int(26 * scale)
    text_w = width - tx - pad - bars_w - int(18 * scale)
    title = _clean_title(str(song.get("title") or "Untitled"))
    artist = str(song.get("artist") or "")
    font, lines = _fit(title, "Poppins-ExtraBold.ttf", int(54 * scale), int(34 * scale), text_w, 2)
    line_h = int(font.size * (1.36 if _needs_cjk(title) else 1.1))
    artist_font = _pick("Poppins-Medium.ttf", artist, int(32 * scale))
    block = line_h * len(lines) + int(artist_font.size * 1.35)
    ty = (h - block) // 2
    for line in lines:
        draw.text((tx, ty), line, font=font, fill=(17, 17, 20))
        ty += line_h
    draw.text((tx, ty + int(4 * scale)), _ellipsize(artist, artist_font, text_w), font=artist_font, fill=(110, 110, 118))
    _bars(draw, width - pad - bars_w + int(6 * scale), h // 2 - int(26 * scale), int(52 * scale), _deepen(accent), seed=seed)
    return card


def _deepen(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    import colorsys

    h, l, s_ = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
    r, g, b = colorsys.hls_to_rgb(h, min(l, 0.45), max(s_, 0.55))
    return int(r * 255), int(g * 255), int(b * 255)


def _note_tile(size: int, accent=(196, 120, 92), seed: int = 0) -> Image.Image:
    """读不到封面/照片时的占位：主色渐变＋一个音符圈，不出现黑块。"""
    pal = _palette([("#%02x%02x%02x" % accent)], 2)
    tile = _gradient((size, size), pal[0], pal[1], angle=-45 + seed % 30).convert("RGBA")
    draw = ImageDraw.Draw(tile)
    c, r = size // 2, int(size * 0.26)
    wdt = max(3, size // 28)
    draw.ellipse((c - r, c - r, c + r, c + r), outline=(255, 255, 255, 210), width=wdt)
    draw.ellipse((c - wdt * 1.6, c - wdt * 1.6, c + wdt * 1.6, c + wdt * 1.6), fill=(255, 255, 255, 230))
    return tile.convert("RGB")


def _snow(canvas: Image.Image, seed: int, keep_clear: tuple[int, int, int, int] | None = None) -> None:
    """圣诞模式的淡雪点：小而稀，照片区域不落雪。"""
    w, h = canvas.size
    rng = random.Random(seed)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for _ in range(int(w * h / 9000)):
        x, y = rng.randrange(w), rng.randrange(h)
        if keep_clear and keep_clear[0] <= x <= keep_clear[2] and keep_clear[1] <= y <= keep_clear[3]:
            continue
        r = rng.choice((2, 2, 3, 3, 4, 6))
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, rng.randrange(40, 150)))
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(1.2)))


def _qr_tile(url: str, size: int) -> Image.Image:
    qr = qrcode.QRCode(border=0, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(url)
    qr.make(fit=True)
    code = qr.make_image(fill_color=(12, 12, 14), back_color="white").convert("RGB")
    pad = max(10, size // 12)
    code = code.resize((size - pad * 2, size - pad * 2), Image.NEAREST)
    tile = Image.new("RGB", (size, size), "white")
    tile.paste(code, (pad, pad))
    return _rounded(tile, max(12, size // 9))


def _hex(value: str, default=(138, 138, 138)) -> tuple[int, int, int]:
    value = (value or "").lstrip("#")
    try:
        return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except (ValueError, IndexError):
        return default


def _host() -> str:
    return settings().public_base_url.split("://", 1)[-1].rstrip("/")


# ---------------------------------------------------------------- 专辑封面

def fetch_art(url: str) -> bytes | None:
    """抓专辑封面（Apple 的图床）。任何失败都返回 None。测试里会换成假的。"""
    if not url or not url.startswith("https://"):
        return None
    try:
        with httpx.Client(timeout=5.0, follow_redirects=True) as client:
            resp = client.get(url)
        if resp.status_code == 200 and resp.content:
            return resp.content
    except httpx.HTTPError:
        return None
    return None


def _art(song: dict, size: int, accent=(196, 120, 92)) -> Image.Image:
    url = str(song.get("artwork_url") or "")
    cfg = settings()
    cfg.ensure_dirs()
    cache = cfg.cache_dir / ("art-" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:20] + ".jpg")
    data: bytes | None = None
    if url:
        if cache.exists():
            data = cache.read_bytes()
        else:
            data = fetch_art(url)
            if data:
                cache.write_bytes(data)
    if data:
        try:
            return ImageOps.fit(Image.open(io.BytesIO(data)).convert("RGB"), (size, size), Image.LANCZOS)
        except Exception:
            pass
    return _note_tile(size, accent, seed=len(url))


def _clean_title(title: str) -> str:
    from .web import _clean_title as clean  # 延迟导入，避免循环

    return clean(title)


# ---------------------------------------------------------------- 三种版式

def _photo_box(photo: Image.Image, max_w: int, min_h: int, max_h: int) -> Image.Image:
    """照片尽量保留原比例：横图占满宽，竖图限高；极端比例才裁。"""
    aspect = photo.width / photo.height
    w = max_w
    h = int(round(w / aspect))
    if h > max_h:
        h = max_h
        w = max(int(max_w * 0.6), min(max_w, int(round(h * aspect))))
    if h < min_h:
        h = min_h
    return ImageOps.fit(photo, (w, h), Image.LANCZOS)


def _song_block(canvas, draw, song, x, y, art_size, text_w, title_max, title_min, artist_size, lines=2) -> int:
    """专辑封面 + 粗体歌名 + 歌手，返回这块的底部 y。"""
    art = _art(song, art_size)
    _paste_card(canvas, art, (x, y), radius=max(12, art_size // 8), shadow=18)
    tx = x + art_size + int(art_size * 0.2)
    title = _clean_title(str(song.get("title") or "Untitled"))
    artist = str(song.get("artist") or "")
    font, title_lines = _fit(title, "Poppins-ExtraBold.ttf", title_max, title_min, text_w, lines)
    line_h = int(font.size * (1.42 if _needs_cjk(title) else 1.12))
    artist_font = _pick("Poppins-Regular.ttf", artist, artist_size)
    block_h = line_h * len(title_lines) + int(artist_size * 1.5)
    ty = y + max(0, (art_size - block_h) // 2)
    for line in title_lines:
        draw.text((tx, ty), line, font=font, fill=WHITE)
        ty += line_h
    draw.text((tx, ty + int(artist_size * 0.18)), _ellipsize(artist, artist_font, text_w), font=artist_font,
              fill=(255, 255, 255, 200))
    return max(y + art_size, ty + int(artist_size * 1.5))


def _footer(canvas, draw, url, x, y, qr_size, cta_size, host_size, text_w) -> None:
    canvas.alpha_composite(_qr_tile(url, qr_size), (x, y))
    tx = x + qr_size + 32
    font = _font("Poppins-SemiBold.ttf", cta_size)
    lines = _wrap(CTA, font, text_w, 2)
    line_h = int(cta_size * 1.22)
    host_font = _font("Poppins-Regular.ttf", host_size)
    block = line_h * len(lines) + int(host_size * 1.6)
    ty = y + (qr_size - block) // 2
    for line in lines:
        draw.text((tx, ty), line, font=font, fill=WHITE)
        ty += line_h
    draw.text((tx, ty + int(host_size * 0.3)), _host(), font=host_font, fill=(255, 255, 255, 150))


def _date(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).astimezone().strftime("%b %-d, %Y").upper()
    except ValueError:
        return ""


def _seed(moment: dict) -> int:
    return int(hashlib.sha256(str(moment.get("id", "x")).encode()).hexdigest()[:8], 16)


def _qr_chip(canvas: Image.Image, url: str, box: tuple[int, int, int, int], qr: int, cta: int, host: int) -> None:
    """底部毛玻璃条：二维码 + 一句邀请 + 域名。"""
    x0, y0, x1, y1 = box
    _frost(canvas, box, radius=36, tint=26, outline=50)
    pad = (y1 - y0 - qr) // 2
    canvas.alpha_composite(_qr_tile(url, qr), (x0 + pad, y0 + pad))
    draw = ImageDraw.Draw(canvas)
    tx = x0 + pad * 2 + qr
    font = _font("Poppins-SemiBold.ttf", cta)
    lines = _wrap(CTA, font, x1 - tx - pad, 2)
    lh = int(cta * 1.2)
    host_font = _font("Poppins-Regular.ttf", host)
    ty = y0 + (y1 - y0 - (lh * len(lines) + int(host * 1.5))) // 2
    for line in lines:
        draw.text((tx, ty), line, font=font, fill=WHITE)
        ty += lh
    draw.text((tx, ty + int(host * 0.25)), _host(), font=host_font, fill=(255, 255, 255, 200))


def _caption(canvas, text: str, cx: int, y: int, max_w: int, size: int, max_lines: int) -> int:
    if not text or max_lines < 1:
        return y
    font = _pick("DMSerifDisplay-Italic.ttf", text, size)
    for line in _wrap(text, font, max_w, max_lines):
        _shadow_text(canvas, (cx, y), line, font, anchor="ma", blur=12, alpha=110)
        y += int(size * 1.28)
    return y


def _story(moment: dict, photo: Image.Image, url: str) -> Image.Image:
    W, H = SIZES["story"]
    colors = moment.get("colors") or []
    pal = _palette(colors)
    canvas = _backdrop(photo, (W, H), colors)
    xmas = bool(moment.get("xmas"))
    seed = _seed(moment)
    M = 72

    _chip(canvas, (M, 104), "SNAPTUNE", _font("Poppins-SemiBold.ttf", 26), tracking=6)
    date = _date(moment.get("created_at", ""))
    if date:
        _chip(canvas, (W - M, 104), date, _font("Poppins-Medium.ttf", 24), anchor="r", tracking=3)

    footer = (M, H - 76 - 196, W - M, H - 76)
    # 内容块（标题＋照片＋贴纸＋配文）在顶栏和底栏之间竖直居中，不留大空白
    head_h = 120 if xmas else 0
    aspect = photo.width / photo.height
    pw = W - M * 2 - 56
    ph = int(min(1000 if not xmas else 880, max(620, pw / aspect)))
    pw_fit = pw if pw / aspect >= 620 else pw
    border = 18
    card = _photo_card(photo, pw_fit, ph, radius=40, border=border)
    tilt = -2.2 if seed % 2 else 2.0
    card = _tilt(card, tilt)
    sticker = _sticker(moment.get("song") or {}, W - M * 2 - 40, pal[0], seed=seed)
    overlap = 92
    caption = str(moment.get("caption") or "")
    cap_size = 50
    cap_lines = 3 if caption else 0
    block = head_h + card.height + sticker.height - overlap + (40 + cap_size * 1.28 * cap_lines if caption else 0)
    top_room, bottom_room = 200, footer[1] - 40
    y = int(top_room + max(0, (bottom_room - top_room - block) / 2))

    if xmas:
        _snow(canvas, seed=seed)
        _shadow_text(canvas, (W // 2, y + 50), "Merry Christmas", _font("GreatVibes-Regular.ttf", 110), anchor="mm", blur=14, alpha=110)
        y += head_h
    _drop(canvas, card, ((W - card.width) // 2, y), shadow=40, alpha=130)
    y += card.height - overlap
    sticker = _tilt(sticker, -tilt * 0.45)
    _drop(canvas, sticker, ((W - sticker.width) // 2, y), shadow=26, alpha=110)
    y += sticker.height + 40
    room = footer[1] - 36 - y
    _caption(canvas, caption, W // 2, y, W - M * 2, cap_size, min(3, int(room // (cap_size * 1.28))))

    _qr_chip(canvas, url, footer, 148, 36, 25)
    _grain(canvas, 14, seed)
    return canvas


def _square(moment: dict, photo: Image.Image, url: str) -> Image.Image:
    W, H = SIZES["square"]
    colors = moment.get("colors") or []
    pal = _palette(colors)
    canvas = _backdrop(photo, (W, H), colors)
    xmas = bool(moment.get("xmas"))
    seed = _seed(moment)
    M = 64

    _chip(canvas, (M, 56), "SNAPTUNE", _font("Poppins-SemiBold.ttf", 22), tracking=5, pad=(22, 13))
    if xmas:
        _snow(canvas, seed=seed)
        _shadow_text(canvas, (W - M, 82), "Merry Christmas", _font("GreatVibes-Regular.ttf", 64), anchor="rm")
    else:
        date = _date(moment.get("created_at", ""))
        if date:
            _chip(canvas, (W - M, 56), date, _font("Poppins-Medium.ttf", 20), anchor="r", tracking=3, pad=(22, 13))

    card = _tilt(_photo_card(photo, 700, 560, radius=34, border=14), -2.0 if seed % 2 else 2.0)
    _drop(canvas, card, ((W - card.width) // 2, 140), shadow=32)
    sticker = _tilt(_sticker(moment.get("song") or {}, 780, pal[0], seed=seed, scale=0.8), 1.0 if seed % 2 else -1.0)
    sy = 140 + card.height - 80
    _drop(canvas, sticker, ((W - sticker.width) // 2, sy), shadow=22)

    qr = 104
    bar = (M, H - 48 - 136, W - M, H - 48)
    _qr_chip(canvas, url, bar, qr, 30, 21)
    _grain(canvas, 14, seed)
    return canvas


def _og(moment: dict, photo: Image.Image, url: str) -> Image.Image:
    W, H = SIZES["og"]
    colors = moment.get("colors") or []
    pal = _palette(colors)
    canvas = _backdrop(photo, (W, H), colors)
    seed = _seed(moment)
    if moment.get("xmas"):
        _snow(canvas, seed=seed)
    card = _tilt(_photo_card(photo, 420, 470, radius=30, border=12), -3.0)
    _drop(canvas, card, (40, (H - card.height) // 2), shadow=26)
    x = 40 + card.width + 30
    _chip(canvas, (x, 70), "SNAPTUNE", _font("Poppins-SemiBold.ttf", 20), tracking=5, pad=(20, 12))
    _shadow_text(canvas, (x, 158), "This moment sounds like", _font("DMSerifDisplay-Italic.ttf", 40), blur=10)
    sticker = _sticker(moment.get("song") or {}, W - x - 50, pal[0], seed=seed, scale=0.82)
    _drop(canvas, sticker, (x, 238), shadow=20)
    draw = ImageDraw.Draw(canvas)
    _shadow_text(canvas, (x + 4, 238 + sticker.height + 44), "Tap to hear it. Then try your own photo.",
                 _font("Poppins-SemiBold.ttf", 25), blur=8)
    _grain(canvas, 12, seed)
    return canvas


RENDERERS = {"story": _story, "square": _square, "og": _og}
_render_lock = threading.Lock()  # 画图吃 CPU，一次只画一张；也避免同一张海报被并发写两次


# ---------------------------------------------------------------- 对外入口

def _dir() -> Path:
    path = settings().data_dir / "posters"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _song_stamp(moment: dict) -> str:
    song = moment.get("song") or {}
    raw = f"{song.get('title', '')}|{song.get('artist', '')}|{moment.get('xmas')}|{settings().public_base_url}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]


def moment_poster(moment: dict, fmt: str = "story") -> Path:
    """返回海报 PNG 的路径（有缓存就直接用）。fmt 不认识时按 story。"""
    if fmt not in RENDERERS:
        fmt = "story"
    path = _dir() / f"{moment['id']}-{fmt}-{VERSION}-{_song_stamp(moment)}.png"
    if path.exists():
        return path
    with _render_lock:
        if path.exists():
            return path
        try:
            photo = Image.open(moment["img_path"]).convert("RGB")
        except Exception:  # 照片丢了也照样出海报：用主色渐变当照片
            photo = _note_tile(900, _palette(moment.get("colors") or [])[0])
        url = f"{settings().public_base_url}/m/{moment['id']}"
        image = RENDERERS[fmt](moment, photo, url).convert("RGB")
        tmp = path.with_name(f"{path.stem}.{threading.get_ident()}.tmp")
        image.save(tmp, "PNG", optimize=True)
        tmp.replace(path)
    return path


def clear(moment_id: str) -> None:
    """换主歌或删除记录后调用。"""
    for path in _dir().glob(f"{moment_id}-*.png"):
        path.unlink(missing_ok=True)


def recap_poster(moments: list[dict], stats: dict) -> bytes:
    """相册回顾海报（竖版，Spotify Wrapped 的感觉）：大字标题＋最多的 mood＋拍立得拼贴＋常听的歌。
    二维码指向首页，不指向相册。照片读不出来就用主色渐变块，绝不出现黑块。"""
    W, H = SIZES["story"]
    M = 72
    photos: list[Image.Image] = []
    seen_files: set[str] = set()
    for moment in moments:
        try:
            img = Image.open(moment["img_path"]).convert("RGB")
            # 「换一首」会留下同一张照片的多条记录：按缩略图指纹去重，拼图里只放一次
            digest = bytes(v >> 4 for v in img.resize((8, 8), Image.BILINEAR).convert("L").tobytes()).hex()
            if digest in seen_files:
                continue
            seen_files.add(digest)
            photos.append(img)
        except Exception:
            continue
        if len(photos) >= 6:
            break
    colors: list = []
    for m in moments[:6]:
        colors += (m.get("colors") or [])[:1]
    pal = _palette(colors)
    canvas = _backdrop(photos[0] if photos else None, (W, H), colors)
    rng = random.Random(len(moments) * 7919 + len(photos))

    _chip(canvas, (M, 104), "SNAPTUNE", _font("Poppins-SemiBold.ttf", 26), tracking=6)
    span = str(stats.get("span") or "")
    if span:
        _chip(canvas, (W - M, 104), span, _font("Poppins-Medium.ttf", 24), anchor="r", tracking=3)

    count = int(stats.get("count") or len(moments))
    _shadow_text(canvas, (M, 210), "My", _font("Poppins-ExtraBold.ttf", 132), blur=14, alpha=90)
    _shadow_text(canvas, (M, 338), "soundtrack", _font("Poppins-ExtraBold.ttf", 132), blur=14, alpha=90)
    mood = str(stats.get("top_mood") or "calm")
    _shadow_text(canvas, (M + 4, 508), f"{count} moment{'' if count == 1 else 's'}. Mostly {mood}.", _font("DMSerifDisplay-Italic.ttf", 54), blur=12)

    # 拍立得拼贴：最多 6 张，两行三列，每张轻微歪一点；不够 3 张用渐变块补满一行
    tiles: list[Image.Image] = list(photos)
    while len(tiles) < 3:
        tiles.append(_note_tile(400, pal[len(tiles) % 3], seed=len(tiles) * 13))
    tiles = tiles[:6]
    cols = 3
    rows = (len(tiles) + cols - 1) // cols
    cell = (W - M * 2) // cols
    pic = cell - 64
    gy = 606
    row_h = pic + 30
    for i, img in enumerate(tiles):
        r, c = divmod(i, cols)
        card = _photo_card(img, pic, pic, radius=14, border=11)
        card = _tilt(card, rng.uniform(-6, 6))
        cx = M + c * cell + cell // 2
        cy = gy + r * row_h + row_h // 2
        _drop(canvas, card, (cx - card.width // 2, cy - card.height // 2), shadow=22, alpha=120)
    y = gy + rows * row_h + 24

    # 常听的歌：白色贴纸卡片
    top_songs = list(stats.get("top_songs") or [])[:3]
    footer = (M, H - 76 - 196, W - M, H - 76)
    if top_songs:
        row = 96
        card_h = 92 + row * len(top_songs)
        if y + card_h > footer[1] - 30:  # 位置不够就少列几首
            top_songs = top_songs[: max(1, (footer[1] - 30 - y - 92) // row)]
            card_h = 92 + row * len(top_songs)
        y = max(y, (y + footer[1] - 30 - card_h) // 2)
        sheet = Image.new("RGBA", (W - M * 2, card_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(sheet)
        d.rounded_rectangle((0, 0, sheet.width - 1, card_h - 1), radius=40, fill=(255, 255, 255, 246))
        _text(d, (40, 52), "ON REPEAT", _font("Poppins-SemiBold.ttf", 24), _deepen(pal[0]), tracking=5, anchor="lm")
        ry = 88
        for index, song in enumerate(top_songs, start=1):
            art = _rounded(_art(song, 76, accent=pal[index % 3]), 14)
            d.text((40, ry + 38), str(index), font=_font("Poppins-ExtraBold.ttf", 40), fill=(17, 17, 20, 90), anchor="lm")
            sheet.alpha_composite(art, (92, ry + 2))
            title = _clean_title(str(song.get("title") or ""))
            tw = sheet.width - 92 - 76 - 28 - 40
            tf = _pick("Poppins-Bold.ttf" if (FONT_DIR / "Poppins-Bold.ttf").exists() else "Poppins-SemiBold.ttf", title, 36)
            d.text((92 + 76 + 24, ry + 2), _ellipsize(title, tf, tw), font=tf, fill=(17, 17, 20))
            artist = str(song.get("artist") or "")
            af = _pick("Poppins-Medium.ttf", artist, 28)
            d.text((92 + 76 + 24, ry + 46), _ellipsize(artist, af, tw), font=af, fill=(110, 110, 118))
            ry += row
        _drop(canvas, _tilt(sheet, -1.0), (M - 8, y), shadow=28, alpha=110)

    _qr_chip(canvas, settings().public_base_url + "/", footer, 148, 36, 25)
    _grain(canvas, 14, count)
    buf = io.BytesIO()
    canvas.convert("RGB").save(buf, "PNG", optimize=True)
    return buf.getvalue()
