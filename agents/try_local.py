"""Talk to both agents on this machine, no account and no network registration.

    python try_local.py                       # scripted conversation with both, prints every reply, exits
    SNAPTUNE_BASE_URL=http://127.0.0.1:8795 python try_local.py

A stand-in for the person in ASI:One: it opens a session, sends each line, waits for the answer, sends the next.
Exit code 0 only if every line got an answer.
"""
import os
import sys
import time
from datetime import datetime, timezone
from uuid import uuid4

from uagents import Agent, Bureau, Context, Protocol
from uagents_core.contrib.protocols.chat import (ChatAcknowledgement, ChatMessage, MetadataContent, StartSessionContent,
                                                 TextContent, chat_protocol_spec)

import card_agent
import snaptune_agent

PHOTO = os.getenv("TRY_PHOTO_URL", "https://images.unsplash.com/photo-1482517967863-00e15c9b44be?w=900")
SCRIPT = [
    (card_agent.agent, "hi"),
    (card_agent.agent, "a card for Mom from Sam, gold theme, with jazz: thank you for every Christmas morning"),
    (card_agent.agent, "make it icy blue and more snow"),
    (card_agent.agent, "another message"),
    (snaptune_agent.agent, "hello"),
    (snaptune_agent.agent, f"something warm for this photo {PHOTO}"),
    (snaptune_agent.agent, "another"),
    (snaptune_agent.agent, "make it Christmas"),
    (snaptune_agent.agent, "journal"),
]

person = Agent(name="person", seed="local-tryout-person", port=8109, endpoint=["http://127.0.0.1:8109/submit"])
proto = Protocol(spec=chat_protocol_spec)
at = {"i": 0, "sent": 0.0, "acks": 0, "attachments": set(), "opened": set()}


async def say(ctx: Context):
    target, text = SCRIPT[at["i"]]
    content = [TextContent(type="text", text=text)]
    if target.address not in at["opened"]:
        at["opened"].add(target.address)
        content.insert(0, StartSessionContent(type="start-session"))
    print(f"\n>>> to {target.name}: {text}")
    at["sent"] = time.time()
    await ctx.send(target.address, ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(), content=content))


@proto.on_message(ChatMessage)
async def on_reply(ctx: Context, sender: str, msg: ChatMessage):
    await ctx.send(sender, ChatAcknowledgement(timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id))
    for item in msg.content:
        if isinstance(item, MetadataContent) and item.metadata.get("attachments") == "true":
            at["attachments"].add(sender)
        elif isinstance(item, TextContent):
            print(f"<<< ({time.time() - at['sent']:.1f}s)\n{item.text}")
            at["i"] += 1
            if at["i"] >= len(SCRIPT):
                ok = at["acks"] >= len(SCRIPT) and len(at["attachments"]) == 2
                print(f"\n{len(SCRIPT)} of {len(SCRIPT)} answered · acknowledgements {at['acks']} · agents advertising attachments {len(at['attachments'])}")
                os._exit(0 if ok else 2)
            await say(ctx)


@proto.on_message(ChatAcknowledgement)
async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    at["acks"] += 1


@person.on_event("startup")
async def begin(ctx: Context):
    await say(ctx)


@person.on_interval(period=2.0)
async def watchdog(ctx: Context):
    if at["sent"] and time.time() - at["sent"] > 90:
        print(f"\nno answer to line {at['i'] + 1}: {SCRIPT[at['i']][1]}", file=sys.stderr)
        os._exit(1)


person.include(proto)

if __name__ == "__main__":
    bureau = Bureau()
    for a in (card_agent.agent, snaptune_agent.agent, person):
        bureau.add(a)
    bureau.run()
