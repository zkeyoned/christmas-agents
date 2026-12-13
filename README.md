# Christmas Agents — Noel & Snaptune

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

Two small agents for **Merry Shipmas 2026** (Fetch.ai track). Both work entirely inside an ASI:One chat — you talk, they do the work, you get something you actually want to send to someone.

| Agent | You say | You get |
| --- | --- | --- |
| **Noel** · `noel-card-maker` | "a card for Mom from Sam, gold theme, with jazz: thank you for every Christmas morning" | A link to an animated Christmas-tree card: sealed envelope → the tree grows out of particles → your words write themselves in, with music. The person who opens it can replay it, save it as an image or a video, or reply with a card of their own. |
| **Snaptune** · `snaptune-photo-dj` | *(attach a photo)* "something calm" | The one song that fits the photo, a line on why, a 30-second preview, a song page and an Instagram-style poster. Paste your Apple Music / Spotify playlist and it picks from *your* songs first. |

**Live:** card maker <https://noel.zkeyoned.com> · photo-to-song <https://snaptune.zkeyoned.com>

## Agent names and addresses

| Name | Address |
| --- | --- |
| `noel-card-maker` | `agent1qgzj39867fx4varqz43egfn2fesd5mtz5s8rq8pz6hvk0adlzk59w75g0h7` |
| `snaptune-photo-dj` | `agent1qgfah4jf73u89nme3u0w9d3jev0un555uj2u4alv23zxeett686n56mlunt` |

The address comes from the seed you set (`CARD_AGENT_SEED`, `SNAPTUNE_AGENT_SEED`); it is printed when the agent starts.

## Talking to them

**Noel** — one message is enough; then change anything in plain words:

```
a card for my team from all of us
make it icy blue and more snow
another message
add jazz            no music            put a heart on top
surprise me         start over: card for Nana
```

8 themes (Rose Night, Aurora Ice, Golden Hearth, Silver Snow, Emerald Velvet, Candy Cane, Midnight Gold, Gingerbread), 6 songs, three kinds of snow, star or heart on top. If you don't write a message, Noel writes one that fits who it's for (family, partner, friend, teammate, teacher) — `another message` gives a different one.

**Snaptune** — attach a photo (or paste a link to one), optionally with a wish:

```
something jazzy      no vocals      make it Christmas
another              2  (take runner-up #2)
journal              (every photo + song you've saved, and a shareable recap)
https://music.apple.com/us/playlist/...   (import your playlist)
```

## Talking in your own words

Both agents put **ASI:One (`asi1-mini`)** in front of their engines: it reads what you say in any language, turns it into the engine's commands (one or several, in order), and rewrites the engine's answer back in your language. Links are swapped for tokens before the rewrite and put back after, so the model can never break a card or song link; if the model is slow or down, you still get the engine's own answer. Set `ASI1_API_KEY` to turn it on (`agents/talk.py`).

## What's real here

- **Noel** builds the card link with the same validator the card page uses (`card/cardlink.py` ↔ `card/c/config.js`, byte-identical encoding, 13 cross-checked cases), so every link it hands out opens. The card is a static page; everything about it lives in the link.
- **Snaptune** calls its own web service: it reads the photo (colors, light, mood), picks from 30+ iTunes-verified songs per mood (or from your imported playlist), writes the "why" line, stores the moment and renders posters server-side. Previews stream from Apple's iTunes Search API; no audio is hosted. No AI model key is required — an OpenAI-compatible vision model can be plugged in (`LLM_*` env vars) but the agent works without one.

## Run it yourself

Python 3.11–3.13 (uAgents 0.26 fails on 3.14).

```bash
# 1. the agents
cd agents
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest -q tests          # 18 tests
cp .env.example .env                         # set the two seeds — they are the agents' private keys
set -a; . ./.env; set +a
.venv/bin/python card_agent.py               # prints its address and an Agent Inspector link → Connect → Mailbox
.venv/bin/python snaptune_agent.py

# try both in one process, no account needed (uses the live sites by default)
.venv/bin/python try_local.py
```

```bash
# 2. Snaptune's web service (the agent talks to it over HTTP)
cd snaptune
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest -q
.venv/bin/uvicorn snaptune.web:app --port 8795
# then SNAPTUNE_BASE_URL=http://127.0.0.1:8795 for the agent
```

```bash
# 3. the card site is static
cd card && python3 -m http.server 8796       # open http://127.0.0.1:8796/make.html
python3 test_cardlink.py && node tools/crosscheck.mjs
```

## Layout

```
agents/     the two uAgents (Agent Chat Protocol, mailbox) + their logic + tests
card/       the card site: make.html (builder), c/ (the card), tree/ (photo tree), cardlink.py
snaptune/   FastAPI service: photo → song, journal, posters, playlist import
```

## Credits

Three.js, Google Fonts (Great Vibes, Noto Serif SC, Poppins), qrcode.js, the iTunes Search API. See `card/NOTICE.md`. Song previews belong to their owners and are played through Apple's preview URLs.
