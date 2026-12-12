"""Noel — makes an animated Christmas-tree card from a chat message and hands back the link.

    python card_agent.py          # CARD_AGENT_SEED set → mailbox agent for Agentverse / ASI:One; unset → local try-out

Everything it knows how to do is in card_brain.py; this file only connects that to the chat protocol.
"""
import os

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


attach_chat(agent, reply, HELP + tree_brain.HELP_LINE)

if __name__ == "__main__":
    print(f"[noel-card-maker] address: {agent.address}")
    agent.run()
