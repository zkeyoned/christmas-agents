"""Lets people talk to an agent in their own words, in any language.

The agents' brains (card_brain, snaptune_brain, tree_brain) understand a small set of plain-English commands
and produce the real result: a card link, a song, a poster. This module puts a language model in front of and
behind that brain:

    person's message ──► model: is this small talk, or something for the brain? ──► brain command (English)
                                                                               ──► brain answer (links, song)
    reply in the person's language  ◄── model rewrites the brain's answer, keeping every link ◄──┘

The model is ASI:One (`asi1-mini` by default, OpenAI-compatible API). With no ASI1_API_KEY the agent behaves exactly as
before (commands only), and any model failure falls back to the brain's own answer, so a person always gets a reply.
"""
from __future__ import annotations

import json
import os
import re
from typing import Awaitable, Callable

import httpx

API = os.getenv("ASI1_BASE_URL", "https://api.asi1.ai/v1").rstrip("/")
MODEL = os.getenv("ASI1_MODEL", "asi1-mini")
HISTORY = 8                      # past turns the model sees
URL = re.compile(r"https?://[^\s)\]>`]+")

Reply = Callable[[str, str, list[bytes], dict], Awaitable[tuple[dict, str]]]


def enabled() -> bool:
    return bool(os.getenv("ASI1_API_KEY", "").strip())


async def _ask(messages: list[dict], max_tokens: int = 700) -> str:
    async with httpx.AsyncClient(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
        r = await client.post(f"{API}/chat/completions",
                              headers={"Authorization": f"Bearer {os.environ['ASI1_API_KEY'].strip()}"},
                              json={"model": MODEL, "messages": messages, "temperature": 0.4, "max_tokens": max_tokens})
        r.raise_for_status()
        return (r.json()["choices"][0]["message"].get("content") or "").strip()


def _json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else {}


def _route_prompt(persona: str, commands: str, examples: str, state_note: str) -> str:
    return f"""You are the front desk of a chat agent. {persona}

The agent's engine only understands short plain-English commands. Its own help text:
{commands}

Examples of turning a person's words into engine commands:
{examples}

Read the person's latest message (any language) with the conversation so far, and answer with ONE JSON object only:
- {{"do": "engine", "commands": ["<command>", ...]}} when they want something the engine does. Use the engine's own
  wording from the help text and examples, one change per command, in the order they asked. Names and the words to be
  written on a card stay EXACTLY in the person's own language and characters — never translate or romanize them.
  If they attached a photo, give their wish about the music as the command, or "" if they gave none.
- {{"do": "chat", "reply": "<short friendly answer>"}} only for small talk or questions about what you can do; write it
  in {{LANG}} and end by suggesting one concrete thing to try.

{state_note}
Answer with the JSON object only."""


def _polish_prompt(persona: str, lang: str) -> str:
    return f"""You are the voice of a chat agent. {persona}
You get the engine's answer (markdown) and the person's message. Rewrite the answer as a short, warm chat reply written
in {lang}. Rules: links appear as tokens like [[L1]] — copy every token unchanged, in markdown form exactly as given
(e.g. [Open the card]([[L1]]) or ![preview]([[L2]])), you may translate the visible link text; keep song titles,
artist names and the card's own wording (quoted lines) unchanged; the person can talk to you freely, so turn any example commands in
backticks into natural suggestions in {lang} (keep backticks only when {lang} is English); add no facts; about 120 words at most unless it lists options."""


CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def _lang(text: str) -> str:
    if re.search(r"[\uac00-\ud7af]", text or ""):
        return "Korean"
    if re.search(r"[\u3040-\u30ff]", text or ""):
        return "Japanese"
    if CJK.search(text or ""):
        return "Simplified Chinese"
    return "the same language as the person's message (English if unsure)"


def _hide_links(md: str) -> tuple[str, dict[str, str]]:
    links: dict[str, str] = {}

    def keep(m):
        token = f"[[L{len(links) + 1}]]"
        links[token] = m.group(0)
        return token
    return URL.sub(keep, md), links


def wrap(reply: Reply, persona: str, commands: str, describe_state: Callable[[dict], str] | None = None,
         examples: str = "", intro: str = "") -> Reply:
    """Return a reply function that understands free conversation; falls back to `reply` alone without a model key."""

    async def talk(sender: str, text: str, images: list, state: dict):
        if not enabled():
            return await reply(sender, text, images, state)
        state = state or {}
        hist: list[dict] = list(state.get("_talk", []))
        note = describe_state(state) if describe_state else ""
        lang = _lang(text)
        steps, chat = [text], None
        try:
            routed = _json(await _ask(
                [{"role": "system", "content": _route_prompt(persona, commands, examples, note).replace("{LANG}", lang)}, *hist,
                 {"role": "user", "content": (text or "(no words)") + ("\n[photo attached]" if images else "")}], 300))
            if routed.get("do") == "chat" and routed.get("reply") and not images:
                chat = str(routed["reply"]).strip()
            elif routed.get("do") == "engine":
                got = routed.get("commands", routed.get("command"))
                got = [got] if isinstance(got, str) else got
                if isinstance(got, list) and all(isinstance(c, str) for c in got) and got:
                    steps = [c.strip() for c in got][:4]
                    if URL.search(text):                               # a pasted link goes in one message with its wish
                        pasted = [u for u in URL.findall(text) if not any(u in c for c in steps)]
                        steps = [" ".join([c for c in steps if c] + pasted).strip()]
        except Exception:
            steps = [text]

        first = not hist
        if chat is not None and first and intro:
            # first contact: show everything the agent can do, not a one-line hello
            chat, steps = None, []
            raw_intro = intro
        else:
            raw_intro = ""

        if chat is not None:
            answer = chat
        else:
            core = {k: v for k, v in state.items() if k != "_talk"}
            raw = raw_intro
            for i, command in enumerate(steps):
                core, raw = await reply(sender, command, images if i == 0 else [], core or {})
            state = {**(core or {}), "_talk": hist}
            answer = raw
            hidden, links = _hide_links(raw)
            if raw_intro and not steps:
                system = (f"Translate this chat agent's self-introduction faithfully into {lang}. Keep every section, bullet, "
                          "emoji and bold heading; keep the names of the looks/themes in English; turn example commands in "
                          f"backticks into natural phrases a person would type in {lang}. Output only the translation.")
            else:
                system = _polish_prompt(persona, lang) if links else _polish_prompt(persona, lang).split(" Rules:")[0] + (
                    " Rules: keep song titles, artist names and the card's own wording unchanged; add no facts.")
            ask = [{"role": "system", "content": system},
                   {"role": "user", "content": f"Person's message:\n{text or '(sent a photo)'}\n\nEngine's answer:\n{hidden}"}]
            for attempt in range(2):                                   # one retry if a link token went missing
                try:
                    polished = await _ask(ask, 800)
                except Exception:
                    break
                missing = [t for t in links if t not in polished]
                if polished and not missing:
                    for t, u in links.items():
                        polished = polished.replace(t, u)
                    if not re.search(r"\[\[\s*L\s*\d+\s*\]\]", polished):   # no stray or invented tokens left
                        answer = polished
                    break
                ask = ask + [{"role": "assistant", "content": polished},
                             {"role": "user", "content": "You left out " + ", ".join(missing) + ". Rewrite it with every token included."}]

        hist = (hist + [{"role": "user", "content": text or "(photo)"}, {"role": "assistant", "content": answer}])[-2 * HISTORY:]
        state["_talk"] = hist
        return state, answer

    return talk
