#!/usr/bin/env python3
"""Photo Tree 的 agent 接口：一句话 → 设计 → 链接。只用标准库。

选项清单只有一份，就是同目录的 options.js（网页也读它），这里直接解析它，
所以网页加了新树形/背景/开头结尾，agent 不用改代码就能用上。

    import treelink
    d = treelink.design_from_text("cozy cabin tree for my cat Mochi, from the Parkers")
    url = treelink.build_url("https://noel.zkeyoned.com", d["design"])

命令行：
    python3 treelink.py "frozen blue tree for mom"      # 打印设计和链接
    python3 treelink.py --schema > design.schema.json   # 给别的 agent / 工具调用用的 JSON Schema
    python3 treelink.py --serve 8798                    # 本机小服务：POST {"text": "..."} → {"design", "by", "url"}

想接大模型（可选）：设 TREE_LLM_URL（任意 OpenAI 兼容的 /chat/completions 地址）、TREE_LLM_KEY、TREE_LLM_MODEL。
没设、超时或回了坏 JSON，一律退回本地规则，功能不缺。不写死任何一家（Nebius 用不了也没关系）。
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SINGLE = ["style", "colors", "backdrop", "topper", "hat", "density", "weather", "intro", "outro", "music", "length", "motion"]
MULTI = ["ornaments", "extras"]
LIMITS = {"headline": 26, "note": 44}


def load_options(path: Path = HERE / "options.js") -> dict:
    raw = path.read_text(encoding="utf-8")
    body = raw[raw.index("{"): raw.rindex("}") + 1]
    return json.loads(body)


O = load_options()


def _clean(s: str, n: int) -> str:
    s = re.sub(r"[\x00-\x1f\x7f]", "", str(s)).strip()
    return s[:n]


def normalize(design: dict) -> dict:
    """只留清单里有的值；和网页 applyDesign 同一套规则。没给的键不出现（网页用默认值）。"""
    out: dict = {}
    if not isinstance(design, dict):
        return out
    for k in SINGLE:
        v = design.get(k)
        if v is not None and str(v) in O[k]:
            out[k] = str(v)
    for k in MULTI:
        v = design.get(k)
        if isinstance(v, str):
            v = v.split(",")
        if isinstance(v, list):
            out[k] = [str(x) for x in v if str(x) in O[k]]
    for k, n in LIMITS.items():
        if isinstance(design.get(k), str):
            out[k] = _clean(design[k], n)
    return out


# ---- 本地规则：关键词表在 options.js 的 elf 里，和网页共用；名字识别和网页 elfRules 同一套写法 ----

STOP = {"the", "a", "an", "my", "our", "your", "christmas", "xmas", "holidays", "holiday", "party", "everyone", "all", "us", "you",
        "me", "him", "her", "them", "work", "fun", "kids"}
PETS = {"cat", "cats", "kitty", "kitten", "dog", "dogs", "puppy", "pup", "pet", "pets", "bunny", "hamster", "bird", "parrot", "fish", "horse"}
KIN = {"mom": "Mom", "mum": "Mom", "mother": "Mom", "dad": "Dad", "father": "Dad", "grandma": "Grandma", "grandpa": "Grandpa", "nana": "Nana",
       "sis": "Sis", "sister": "Sis", "bro": "Bro", "brother": "Bro", "wife": "My Love", "husband": "My Love", "babe": "Babe",
       "girlfriend": "My Love", "boyfriend": "My Love", "bestie": "Bestie", "team": "Team", "family": "Family"}


def _cap(w: str) -> str:
    return w[:1].upper() + w[1:]


def for_name(text: str) -> str:
    m = re.search(r"\bfor\s+(?:my\s+|our\s+|the\s+)?([a-z][a-z'-]{1,16})(?:\s+([a-z][a-z'-]{1,16}))?", text, re.I)
    if not m:
        return ""
    w1, w2 = m.group(1).lower(), m.group(2) or ""
    if w1 in PETS:
        return _cap(w2) if w2 and w2.lower() not in STOP and not re.fullmatch(r"and|with|who|that|from|in|on", w2, re.I) else ""
    if w1 in KIN:
        return KIN[w1]
    return "" if w1 in STOP else _cap(m.group(1))


def rules(text: str) -> tuple[dict, list[str]]:
    s = " " + re.sub(r"\s+", " ", re.sub(r"[^a-z0-9'&\s-]", " ", text.lower())) + " "
    out: dict = {}
    hits: list[str] = []
    for rule in O["elf"]:
        if any(f" {w} " in s for w in rule["words"]):
            out.update(rule["set"])
            hits.append(rule["words"][0])
    q = re.search(r"[\"“]([^\"”]{2,26})[\"”]", text)
    if q:
        out["headline"] = q.group(1)
    frm = re.search(r"\b(?:from|love,?)\s+(the\s+)?([a-z][a-z'-]{1,20}(?:\s[a-z][a-z'-]{1,20})?)", text, re.I)
    if frm:
        name = re.sub(r"\b\w", lambda c: c.group(0).upper(), frm.group(2))
        out["note"] = ("Love, the " if frm.group(1) else "Love, ") + name
    who = for_name(text)
    if who and not q:
        out["headline"] = "Merry Christmas, " + who
    return normalize(out), hits


# ---- 可选：大模型适配层（任意 OpenAI 兼容接口） ----

def _menu() -> str:
    lines = []
    for k in SINGLE + MULTI:
        names = {i: (v if isinstance(v, str) else v.get("name", i)) for i, v in O[k].items()}
        lines.append(f"- {k}{' (list)' if k in MULTI else ''}: " + ", ".join(f"{i} ({n})" for i, n in names.items()))
    return "\n".join(lines)


def llm(text: str, timeout: float = 12.0) -> dict | None:
    url, key, model = os.getenv("TREE_LLM_URL", ""), os.getenv("TREE_LLM_KEY", ""), os.getenv("TREE_LLM_MODEL", "")
    if not (url and model):
        return None
    prompt = ("You design a Christmas photo-tree card. Pick options ONLY from this menu, by id:\n" + _menu() +
              f"\nAlso write 'headline' (<= {LIMITS['headline']} chars) and optionally 'note' (<= {LIMITS['note']} chars, e.g. 'Love, Sam'). "
              "Reply with one JSON object and nothing else.")
    body = json.dumps({"model": model, "temperature": 0.7, "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": text}]}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            content = json.loads(r.read())["choices"][0]["message"]["content"]
        m = re.search(r"\{.*\}", content, re.S)
        d = normalize(json.loads(m.group(0))) if m else {}
        return d or None
    except Exception:  # 模型挂了就用规则，不让用户等
        return None


def design_from_text(text: str, use_llm: bool = True) -> dict:
    """{'design': {...}, 'by': 'model'|'rules', 'hits': [...]}；规则结果打底，模型的结果盖在上面。"""
    base, hits = rules(text)
    smart = llm(text) if use_llm else None
    if smart:
        merged = {**base, **smart}
        return {"design": merged, "by": "model", "hits": hits}
    return {"design": base, "by": "rules", "hits": hits}


def build_url(base_url: str, design: dict) -> str:
    """明文参数链接（人和 agent 都看得懂）：https://host/tree/?style=spiral&colors=candy&headline=..."""
    d = normalize(design)
    q = {k: (",".join(v) if isinstance(v, list) else v) for k, v in d.items()}
    root = base_url.rstrip("/")
    if not root.endswith("/tree"):
        root += "/tree"
    return root + "/" + ("?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote) if q else "")


def describe(design: dict) -> str:
    """一行人话，给聊天回复用：Evergreen · Cabin Window · Santa hats · Gift box opening → Card ending · Jingle Bells"""
    d = {**O["defaults"], **normalize(design)}
    nm = lambda k: (O[k][d[k]] if isinstance(O[k][d[k]], str) else O[k][d[k]]["name"])  # noqa: E731
    bits = [nm("style"), nm("backdrop"), nm("colors")]
    if d["hat"] != "none":
        bits.append("Mixed hats" if d["hat"] == "mix" else nm("hat"))
    bits.append(f"{nm('intro')} → {nm('outro')}")
    bits.append(nm("music") if d["music"] != "none" else "no music")
    return " · ".join(bits)


def schema() -> dict:
    props: dict = {}
    for k in SINGLE:
        props[k] = {"type": "string", "enum": list(O[k].keys()), "default": O["defaults"][k]}
    for k in MULTI:
        props[k] = {"type": "array", "items": {"type": "string", "enum": list(O[k].keys())}, "default": O["defaults"][k]}
    for k, n in LIMITS.items():
        props[k] = {"type": "string", "maxLength": n}
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "title": "Photo Tree design", "type": "object",
            "additionalProperties": False, "properties": props}


def serve(port: int) -> None:
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    base = os.getenv("CARD_BASE_URL", "https://noel.zkeyoned.com")

    class H(BaseHTTPRequestHandler):
        def _send(self, code: int, obj: dict) -> None:
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):  # noqa: N802
            self._send(204, {})

        def do_POST(self):  # noqa: N802
            try:
                n = min(int(self.headers.get("Content-Length", 0)), 4000)
                text = str(json.loads(self.rfile.read(n) or b"{}").get("text", ""))[:300]
            except Exception:
                return self._send(400, {"error": "send JSON like {\"text\": \"cozy tree for mom\"}"})
            r = design_from_text(text)
            self._send(200, {**r, "url": build_url(base, r["design"])})

        def log_message(self, *a):
            pass

    print(f"treelink listening on http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--schema"]:
        print(json.dumps(schema(), indent=2))
    elif args[:1] == ["--serve"]:
        serve(int(args[1]) if len(args) > 1 else 8798)
    else:
        text = " ".join(args) or "cozy cabin tree for my cat Mochi, from the Parkers"
        r = design_from_text(text)
        print(json.dumps(r, indent=2))
        print(describe(r["design"]))
        print(build_url(os.getenv("CARD_BASE_URL", "https://noel.zkeyoned.com"), r["design"]))
