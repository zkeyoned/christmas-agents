"""Snaptune — send a photo in chat, get the song that fits it.

    python snaptune_agent.py      # SNAPTUNE_AGENT_SEED set → mailbox agent for Agentverse / ASI:One; unset → local try-out
"""
import os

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


attach_chat(agent, reply, HELP)

if __name__ == "__main__":
    print(f"[snaptune-photo-dj] address: {agent.address}")
    agent.run()
