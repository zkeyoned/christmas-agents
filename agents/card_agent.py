"""Noel — makes an animated Christmas-tree card from a chat message and hands back the link.

    python card_agent.py          # CARD_AGENT_SEED set → mailbox agent for Agentverse / ASI:One; unset → local try-out

Everything it knows how to do is in card_brain.py; this file only connects that to the chat protocol.
"""
import json
import os

import talk
import tree_brain
from card_brain import HELP, step
from chat import attach_chat, make_agent

CARD_BASE_URL = os.getenv("CARD_BASE_URL", "https://noel.zkeyoned.com").rstrip("/")

agent = make_agent(
    name="noel-card-maker",
    seed_env="CARD_AGENT_SEED",
    port=int(os.getenv("CARD_AGENT_PORT", "8101")),
    description="Tell me who it's for and what to say. I make an animated Christmas-tree card (8 themes, music, snow, envelope) and give you a link to send.",
)


async def reply(sender: str, text: str, images: list, state: dict):
    if tree_brain.wants_tree(text):
        return state, tree_brain.reply(text, CARD_BASE_URL, with_photo=bool(images))
    if images and not text:
        # a photo with no words: the photo tree is the thing that uses photos
        return state, tree_brain.reply("", CARD_BASE_URL, with_photo=True) + (
            "\n\nOr, for a card with words, tell me who it's for: `a card for Mom from Sam: thank you for every Christmas morning`.")
    return step(state or None, text, CARD_BASE_URL)


def _card_state(state: dict) -> str:
    cfg = (state or {}).get("cfg")
    if not cfg:
        return "No card has been made in this chat yet."
    return ("Current card in this chat: " + json.dumps({k: cfg.get(k) for k in ("to", "from", "theme", "music", "msg") if cfg.get(k)},
                                                      ensure_ascii=False) + ". Changes apply to this card.")


PERSONA = ("You are Noel, a cheerful Christmas card maker on ASI:One. You turn a few words into an animated Christmas-tree "
           "card (envelope, particle tree, handwritten message, music) and hand back a link, and you can design a photo tree.")

EXAMPLES = """- "帮我给我妈做张卡，就说谢谢你每年都陪着我，我是小一" -> ["a card for 妈妈 from 小一: 谢谢你每年都陪着我"]
- "make a card for my team, something festive" -> ["a card for my team"]
- "换成蓝色的，雪多一点" -> ["make it icy blue", "more snow"]
- "加点爵士乐" -> ["add jazz"]   "不要音乐" -> ["no music"]   "顶上放个爱心" -> ["put a heart on top"]
- "换一句祝福" -> ["another message"]   "署名改成全家" -> ["sign it from 全家"]   "重新来，给奶奶的" -> ["start over: card for 奶奶"]
- "随便来一张给 Alex" -> ["surprise me, it's for Alex"]
- "做一棵挂照片的树，给我家猫 Mochi" -> ["a photo tree for my cat Mochi"]
- "what themes do you have?" / "help" -> ["help"]"""

INTRO = """\
🎄 **I'm Noel — I make Christmas cards that come alive.** You send one link; they open an envelope and watch it happen.

**1 · Animated tree card** — a tree grows out of glowing particles, a ribbon winds around it, and your words write themselves in by hand.
- Just tell me who it's for: `a card for Mom from Sam: thank you for every Christmas morning`
- 8 looks: Rose Night, Aurora Ice, Golden Hearth, Silver Snow, Emerald Velvet, Candy Cane, Midnight Gold, Gingerbread
- 🎵 Music: classic carols, upbeat, quiet piano, jazz, pop or choir — or silence
- Light snow to a blizzard, a star or a heart on top. No words yet? I'll write a message that fits who it's for.

**2 · Photo tree** — hang your own photos on a Christmas tree, pick an opening and an ending, add a carol, and save it as a video for Stories.
- `a photo tree for my family, cozy`

Change anything afterwards in plain words — "make it blue", "more snow", "add jazz", "another message"."""

attach_chat(agent, talk.wrap(reply, PERSONA, HELP + tree_brain.HELP_LINE, _card_state, EXAMPLES, INTRO), INTRO)

if __name__ == "__main__":
    print(f"[noel-card-maker] address: {agent.address}")
    agent.run()
