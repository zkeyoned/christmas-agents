"""Snaptune — send a photo in chat, get the song that fits it.

    python snaptune_agent.py      # SNAPTUNE_AGENT_SEED set → mailbox agent for Agentverse / ASI:One; unset → local try-out
"""
import os

import talk
from chat import attach_chat, make_agent
from snaptune_brain import HELP, step

SNAPTUNE_BASE_URL = os.getenv("SNAPTUNE_BASE_URL", "https://snaptune.zkeyoned.com").rstrip("/")

agent = make_agent(
    name="snaptune-photo-dj",
    seed_env="SNAPTUNE_AGENT_SEED",
    port=int(os.getenv("SNAPTUNE_AGENT_PORT", "8102")),
    description="Send a photo. I pick the song that fits it, tell you why, and give you a 30-second preview and a poster to share. Christmas mode included.",
)


async def reply(sender: str, text: str, images: list, state: dict):
    return await step(state, sender, text, images, SNAPTUNE_BASE_URL)


def _snap_state(state: dict) -> str:
    s = state or {}
    bits = []
    if s.get("last"):
        bits.append("a song was already picked for their last photo (they can say another / 1 / 2 / 3)")
    if s.get("xmas"):
        bits.append("Christmas mode is on")
    return ("In this chat: " + "; ".join(bits) + ".") if bits else "No photo yet in this chat."


PERSONA = ("You are Snaptune, a photo DJ on ASI:One. Someone sends a photo; you pick the one song that fits it, say why, "
           "and give a 30-second preview, a song page and a poster to share.")

EXAMPLES = """- (photo) "配首安静点的歌" -> ["something calm"]   (photo) "来点爵士" -> ["something jazzy"]   (photo, no words) -> [""]
- "换一首" -> ["another"]   "要第二首" -> ["2"]   "不要人声" -> ["no vocals"]
- "弄成圣诞风" -> ["make it Christmas"]   "不要圣诞歌了" -> ["not Christmas"]
- "看看我存过的" / "我的相册" -> ["journal"]
- "这张图配首歌 https://example.com/p.jpg" -> ["https://example.com/p.jpg"]
- a playlist link -> ["<the link>"]"""

attach_chat(agent, talk.wrap(reply, PERSONA, HELP, _snap_state, EXAMPLES), HELP)

if __name__ == "__main__":
    print(f"[snaptune-photo-dj] address: {agent.address}")
    agent.run()
