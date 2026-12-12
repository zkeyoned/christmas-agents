#!/usr/bin/env python3
"""cardlink.py 自测：python3 test_cardlink.py 或 pytest 都行。"""

import json

import cardlink
from cardlink import THEMES, build_url, decode, encode, normalize

DEFAULT = normalize({})


def expect(cond, msg):
    assert cond, msg


def test_truncate_long():
    cfg = normalize({"to": "A" * 40, "from": "B" * 45})
    expect(len(cfg["to"]) == 30, "to 应截到 30 字符")
    expect(len(cfg["from"]) == 30, "from 应截到 30 字符")
    expect(cfg["to"] == "A" * 30, "to 截断内容不对")


def test_zh_emoji_not_broken():
    cfg = normalize({"to": "愿这个冬天温柔待你愿这个冬天温柔待你愿这个冬天温柔待你愿这个冬天温柔待你"})
    expect(len(cfg["to"]) == 30, "中文按字符截断应为 30")
    expect("\ufffd" not in cfg["to"], "中文截断不应出现替换字符")
    cfg = normalize({"msg": ["🎄" * 80]})
    expect(len(cfg["msg"][0]) == 60, "emoji 行应截到 60 个字符")
    expect(cfg["msg"][0] == "🎄" * 60, "emoji 截断内容不对")
    # ZWJ 家庭 emoji：不留下断开的组合
    fam = "👨‍👩‍👧‍👦"
    cfg = normalize({"to": fam * 10})
    expect(len(cfg["to"]) <= 30, "组合 emoji 截断超长")
    expect(not cfg["to"].endswith("\u200d"), "截断后不应以 ZWJ 结尾")


def test_invalid_enum():
    cfg = normalize({"theme": "rainbow", "top": "moon", "snow": "blizzard", "ending": "poem", "lang": "fr"})
    expect(cfg["theme"] == "rose-night", "非法主题应回默认")
    expect(cfg["top"] == "heart", "rose-night 默认树顶是 heart")
    expect(cfg["snow"] == "light", "rose-night 默认雪量是 light")
    expect(cfg["ending"] == "script", "非法结尾应回默认")
    expect(cfg["lang"] == "en", "非法语言应自动判断")


def test_unknown_fields_dropped():
    cfg = normalize({"to": "A", "hack": "x", "__proto__": {"a": 1}, "v": 99})
    expect(
        set(cfg.keys())
        == {"v", "theme", "to", "msg", "from", "lang", "top", "snow", "meteors", "ribbon", "ending", "code", "gate", "music"},
        "字段集合不对",
    )
    expect(cfg["v"] == 1, "v 固定为 1")
    expect("hack" not in cfg, "未知字段应丢弃")


def test_bad_base64():
    for bad in ["乱码", "%%%", "a", "eyJ0Ijoi", "!!!!", "____"]:
        cfg = decode(bad)
        expect(cfg == DEFAULT, f"坏 base64 {bad!r} 应回默认卡")


def test_roundtrip():
    raw = {
        "theme": "emerald-velvet",
        "to": "妈妈",
        "msg": ["愿这个冬天温柔待你，", "灯是暖的，夜是长的，", "🎄🎄🎄"],
        "from": "小得",
        "top": "star",
        "snow": "heavy",
        "meteors": False,
        "ribbon": False,
        "ending": "letter",
        "code": True,
    }
    got = decode(encode(raw))
    expect(got == normalize(raw), "encode→decode 往返应一致")


def test_script_text_preserved():
    payload = '<img src=x onerror=alert(1)>'
    cfg = normalize({"msg": [payload, "<script>alert(1)</script>"]})
    expect(cfg["msg"][0] == payload, "标签文本应原样保留在数据里（转义是页面的事）")
    back = decode(encode({"msg": [payload]}))
    expect(back["msg"] == [payload], "往返后标签文本应不变")


def test_msg_limits():
    cfg = normalize({"msg": [f"line{i}" for i in range(10)]})
    expect(len(cfg["msg"]) == 6, "msg 最多 6 行")
    cfg = normalize({"msg": ["  ", "", "only"]})
    expect(cfg["msg"] == ["only"], "空行应去掉")
    cfg = normalize({"msg": ["x" * 100]})
    expect(len(cfg["msg"][0]) == 60, "单行最多 60 字符")
    cfg = normalize({"msg": "a|b|c"})
    expect(cfg["msg"] == ["a", "b", "c"], "字符串 msg 应兼容 | 分隔")


def test_type_fallbacks():
    cfg = normalize({"to": 123, "from": None, "msg": 42, "meteors": "yes", "ribbon": 0, "code": "1"})
    expect(cfg["to"] == "my dearest", "非字符串 to 应回默认")
    expect(cfg["from"] == "Me", "非字符串 from 应回默认")
    expect(cfg["msg"] == cardlink.DEFAULT_MSG["en"], "非数组 msg 应回默认")
    expect(cfg["meteors"] is True, "非布尔 meteors 应回 true")
    expect(cfg["ribbon"] is True, "非布尔 ribbon 应回 true")
    expect(cfg["code"] is False, "非布尔 code 应回 false")


def test_lang_auto_and_defaults():
    zh = normalize({"to": "妈妈"})
    expect(zh["lang"] == "zh", "中文应自动判为 zh")
    expect(zh["msg"] == cardlink.DEFAULT_MSG["zh"], "zh 默认祝福是中文")
    expect(zh["from"] == "我", "zh 默认落款是我")
    en = normalize({"to": "Mom"})
    expect(en["lang"] == "en", "英文应自动判为 en")
    expect(en["msg"] == cardlink.DEFAULT_MSG["en"], "en 默认祝福是英文")
    # 显式 lang 优先
    forced = normalize({"lang": "en", "to": "妈妈"})
    expect(forced["lang"] == "en", "显式 lang 应优先")


def test_theme_defaults():
    expect(normalize({"theme": "aurora-ice"})["top"] == "star", "aurora-ice 默认星形")
    expect(normalize({"theme": "silver-snow"})["snow"] == "heavy", "silver-snow 默认大雪")
    expect(normalize({"theme": "golden-hearth"})["top"] == "star", "golden-hearth 默认星形")


def test_build_url():
    url = build_url("http://127.0.0.1:8765/", {"theme": "aurora-ice"})
    expect(url.startswith("http://127.0.0.1:8765/c/#"), "链接格式不对")
    expect("?" not in url and "=" not in url.split("#", 1)[1], "hash 里不应有 = 号与查询参数")
    cfg = decode(url.split("#", 1)[1])
    expect(cfg["theme"] == "aurora-ice", "链接里的配置应能解回")


def test_all_themes_encode():
    for t in THEMES:
        cfg = decode(encode({"theme": t}))
        expect(cfg["theme"] == t, f"主题 {t} 往返失败")


def test_empty_default():
    expect(normalize(None) == DEFAULT, "None 应回默认")
    expect(normalize([]) == DEFAULT, "数组应回默认")
    expect(normalize("x") == DEFAULT, "字符串应回默认")
    expect(decode("") == DEFAULT, "空串应回默认")


def test_new_themes():
    for t in ["candy-cane", "midnight-gold", "gingerbread"]:
        expect(t in THEMES, f"{t} 应在主题表里")
        cfg = decode(encode({"theme": t}))
        expect(cfg["theme"] == t, f"新主题 {t} 往返失败")
    expect(normalize({"theme": "gingerbread"})["top"] == "heart", "gingerbread 默认爱心")
    expect(normalize({"theme": "candy-cane"})["snow"] == "light", "candy-cane 默认小雪")


def test_gate_default_and_types():
    expect(DEFAULT["gate"] is True, "gate 默认 true")
    expect(normalize({"gate": False})["gate"] is False, "gate=false 应保留")
    expect(normalize({"gate": "no"})["gate"] is True, "非布尔 gate 回默认 true")
    expect(normalize({"gate": 0})["gate"] is True, "数字 0 不算布尔")


def test_music_values():
    expect(DEFAULT["music"] == "", "music 默认空（无声）")
    for k in cardlink.MUSIC_KEYS:
        expect(normalize({"music": k})["music"] == k, f"预置曲 {k} 应保留")
    expect(normalize({"music": "id:585972803"})["music"] == "id:585972803", "id:<trackId> 应保留")
    expect(normalize({"music": "  classic "})["music"] == "classic", "music 应去首尾空白")
    for bad in ["mp3", "id:", "id:abc", "id:1234567890123", "https://x/a.mp3", 3, None]:
        expect(normalize({"music": bad})["music"] == "", f"非法 music {bad!r} 应回空")


def test_roundtrip_new_fields():
    raw = {"theme": "midnight-gold", "gate": False, "music": "jazz", "msg": ["hi"]}
    expect(decode(encode(raw)) == normalize(raw), "新字段往返应一致")


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print(f"PASS {name}")
    print(f"\n{len(tests)} tests passed · 默认配置 {json.dumps(DEFAULT, ensure_ascii=False)}")
