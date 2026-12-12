#!/usr/bin/env python3
"""贺卡配置校验与分享链接生成（P2 的 agent 会 import 这个模块）。

规则与 c/config.js 一一对应：未知字段丢弃、类型/枚举不对用默认、
字符串去首尾空白与控制字符、按字符截断；编码为 JSON → UTF-8 → base64url（去掉 =）。

只用标准库。
"""

import base64
import json
import re

THEMES = [
    "rose-night",
    "aurora-ice",
    "golden-hearth",
    "silver-snow",
    "emerald-velvet",
    "candy-cane",
    "midnight-gold",
    "gingerbread",
]

# 预置配乐（与 c/config.js 的 MUSIC_PRESETS 同一批 key；音频不托管，播放时查 iTunes）
MUSIC_KEYS = ["classic", "upbeat", "quiet", "jazz", "pop", "choir"]
_MUSIC_ID = re.compile(r"^id:\d{1,12}$")

LIMITS = {"to": 30, "from": 30, "line": 60, "lines": 6}

DEFAULT_MSG = {
    "en": [
        "may this winter be gentle with you —",
        "warm lights, cozy nights,",
        "and me, right here, always.",
    ],
    "zh": ["愿这个冬天温柔待你，", "灯是暖的，夜是长的，", "我一直都在。"],
}

# 主题默认的树顶与雪量（与 c/config.js 的 THEMES[x].top / snowDefault 相同）
THEME_DEFAULTS = {
    "rose-night": {"top": "heart", "snow": "light"},
    "aurora-ice": {"top": "star", "snow": "heavy"},
    "golden-hearth": {"top": "star", "snow": "light"},
    "silver-snow": {"top": "star", "snow": "heavy"},
    "emerald-velvet": {"top": "star", "snow": "light"},
    "candy-cane": {"top": "star", "snow": "light"},
    "midnight-gold": {"top": "star", "snow": "light"},
    "gingerbread": {"top": "heart", "snow": "light"},
}

_CJK = re.compile(r"[\u2e80-\u9fff\u3040-\u30ff\uac00-\ud7af\uf900-\ufaff\ufe30-\ufe4f\uff00-\uffef]")
_CTRL = re.compile(r"[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f\u200b-\u200f\u2028\u2029]")
_ZWJ = 0x200D


def _strip_control(s):
    return _CTRL.sub("", s)


def truncate_chars(s, n):
    """按字符（码位）截断，不切坏中文；尽量不把 emoji 的 ZWJ 组合切开。"""
    if len(s) <= n:
        return s
    out = list(s[:n])
    nxt = s[n] if n < len(s) else ""
    cp = ord(nxt) if nxt else 0
    joining = (
        cp == _ZWJ
        or 0xFE00 <= cp <= 0xFE0F
        or 0x1F3FB <= cp <= 0x1F3FF
        or 0x0300 <= cp <= 0x036F
        or 0xE0020 <= cp <= 0xE007F
    )
    if joining and out:
        out.pop()
    while out and ord(out[-1]) == _ZWJ:
        out.pop()
    return "".join(out)


def _clean_text(v, max_len, fallback):
    if not isinstance(v, str):
        return fallback
    s = truncate_chars(_strip_control(v).strip(), max_len)
    return s or fallback


def normalize(cfg):
    """按 schema 校验，返回只含合法字段的干净配置。"""
    src = cfg if isinstance(cfg, dict) else {}

    probe_to = src.get("to") if isinstance(src.get("to"), str) else ""
    probe_from = src.get("from") if isinstance(src.get("from"), str) else ""
    raw_msg = src.get("msg")
    if isinstance(raw_msg, list):
        probe_msg = "".join(x for x in raw_msg if isinstance(x, str))
    elif isinstance(raw_msg, str):
        probe_msg = raw_msg
    else:
        probe_msg = ""

    lang = src.get("lang") if src.get("lang") in ("en", "zh") else None
    if not lang:
        lang = "zh" if _CJK.search(probe_to + probe_msg + probe_from) else "en"
    zh = lang == "zh"

    theme = src.get("theme") if src.get("theme") in THEMES else "rose-night"

    to = _clean_text(src.get("to"), LIMITS["to"], "亲爱的你" if zh else "my dearest")
    sender = _clean_text(src.get("from"), LIMITS["from"], "我" if zh else "Me")

    if isinstance(raw_msg, list):
        lines = [x for x in raw_msg if isinstance(x, str)]
    elif isinstance(raw_msg, str):
        lines = re.split(r"[|\n]", raw_msg)  # 兼容旧链接 msg=a|b|c
    else:
        lines = []
    msg = [truncate_chars(_strip_control(x).strip(), LIMITS["line"]) for x in lines]
    msg = [x for x in msg if x][: LIMITS["lines"]]
    if not msg:
        msg = list(DEFAULT_MSG[lang])

    top = src.get("top") if src.get("top") in ("heart", "star") else THEME_DEFAULTS[theme]["top"]
    snow = src.get("snow") if src.get("snow") in ("none", "light", "heavy") else THEME_DEFAULTS[theme]["snow"]
    ending = src.get("ending") if src.get("ending") in ("script", "letter") else "script"
    meteors = src.get("meteors") if isinstance(src.get("meteors"), bool) else True
    ribbon = src.get("ribbon") if isinstance(src.get("ribbon"), bool) else True
    code = src.get("code") if isinstance(src.get("code"), bool) else False
    gate = src.get("gate") if isinstance(src.get("gate"), bool) else True

    music = src.get("music")
    music = music.strip() if isinstance(music, str) else ""
    if music not in MUSIC_KEYS and not _MUSIC_ID.match(music):
        music = ""

    # 字段顺序与 c/config.js 的 normalize 一致（跨语言 encode 结果逐字节可比）
    return {
        "v": 1,
        "theme": theme,
        "to": to,
        "msg": msg,
        "from": sender,
        "lang": lang,
        "top": top,
        "snow": snow,
        "meteors": meteors,
        "ribbon": ribbon,
        "ending": ending,
        "code": code,
        "gate": gate,
        "music": music,
    }


def encode(cfg):
    """normalize 后编码成 base64url（无 = 号）。"""
    data = json.dumps(normalize(cfg), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def decode(s):
    """解不开就返回默认配置，永不抛异常。"""
    try:
        if not isinstance(s, str) or not s:
            return normalize({})
        t = s.replace("-", "+").replace("_", "/")
        t += "=" * (-len(t) % 4)
        obj = json.loads(base64.b64decode(t).decode("utf-8"))
        if not isinstance(obj, dict):
            return normalize({})
        return normalize(obj)
    except Exception:
        return normalize({})


def build_url(base_url, cfg):
    return f"{base_url.rstrip('/')}/c/#{encode(cfg)}"


if __name__ == "__main__":
    base = "http://127.0.0.1:8765"
    for theme in THEMES:
        print(build_url(base, {"theme": theme}))
