"""The Agent Chat Protocol part both agents share.

An agent here is one function: `reply(sender, text, images, state) -> (state, markdown)`.
This module turns that into a uAgent that ASI:One can talk to: it acknowledges every message,
tells the chat it accepts attachments, fetches attached images, keeps a small per-person state
between messages, and never lets an exception leave the person without an answer.
"""
from __future__ import annotations

import base64
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Awaitable, Callable
from uuid import uuid4

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    MetadataContent,
    ResourceContent,
    StartSessionContent,
    TextContent,
    chat_protocol_spec,
)
from uagents_core.storage import ExternalStorage

Reply = Callable[[str, str, list[bytes], dict], Awaitable[tuple[dict, str]]]
MAX_IMAGE = 10 * 1024 * 1024


def message(text: str) -> ChatMessage:
    return ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(), content=[TextContent(type="text", text=text)])


def make_agent(name: str, seed_env: str, port: int, description: str) -> Agent:
    """Mailbox agent when a seed is configured (how it reaches Agentverse from any machine); plain local agent otherwise."""
    seed = os.getenv(seed_env, "").strip()
    if seed:
        # the profile page shown on Agentverse / ASI:One, published with the agent's details
        readme = Path(__file__).resolve().parent / "profile" / f"{name}.md"
        return Agent(name=name, seed=seed, port=port, mailbox=True, publish_agent_details=True, description=description,
                     readme_path=str(readme) if readme.exists() else None, handle=name)
    # no seed in the environment: local try-out only. The address is throwaway and nothing is registered.
    return Agent(name=name, seed=f"local-tryout-{name}", port=port, endpoint=[f"http://127.0.0.1:{port}/submit"], description=description)


def _images(ctx: Context, item: ResourceContent) -> list[bytes]:
    """Bytes of every image attached to one chat item. Attachments live in Agentverse storage, readable with the agent's own identity."""
    out: list[bytes] = []
    resources = item.resource if isinstance(item.resource, list) else [item.resource]
    for res in resources:
        mime = (res.metadata or {}).get("mime_type", "")
        if mime and not mime.startswith("image/"):
            continue
        try:
            storage = ExternalStorage(identity=ctx.agent.identity, storage_url=res.uri.rsplit("/assets/", 1)[0] if "/assets/" in res.uri else None)
            asset_id = res.uri.rstrip("/").split("/")[-1] if "/" in res.uri else str(item.resource_id)
            data = storage.download(asset_id)
            raw = base64.b64decode(data.get("contents", ""))
            if raw and len(raw) <= MAX_IMAGE:
                out.append(raw)
        except Exception as exc:  # one unreadable attachment must not sink the whole message
            ctx.logger.warning(f"could not read attachment {res.uri}: {exc}")
    return out


MENTION = re.compile(r"(?<!\S)@[\w.\-]+")
GREETING = re.compile(r"(你好|您好|嗨|哈喽|哈啰|在吗|在不在|hello|hi|hey)[啊呀呢吗!！~～。.\s]*", re.I)


def _clean(text: str) -> str:
    """Drop @mentions (ASI:One keeps them in the text) and read a bare greeting in any language as `hi`."""
    text = MENTION.sub("", text).strip()
    return "hi" if GREETING.fullmatch(text) else text


def attach_chat(agent: Agent, reply: Reply, hello: str) -> Protocol:
    proto = Protocol(spec=chat_protocol_spec)

    @proto.on_message(ChatMessage)
    async def on_chat(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ChatAcknowledgement(timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id))

        texts: list[str] = []
        images: list[bytes] = []
        started = ended = False
        for item in msg.content:
            if isinstance(item, StartSessionContent):
                started = True
            elif isinstance(item, EndSessionContent):
                ended = True
            elif isinstance(item, TextContent):
                texts.append(item.text)
            elif isinstance(item, ResourceContent):
                images.extend(_images(ctx, item))

        if started:
            # tell the chat UI this agent takes attachments, so the paperclip shows up
            await ctx.send(sender, ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(),
                                               content=[MetadataContent(type="metadata", metadata={"attachments": "true"})]))
        text = _clean("\n".join(t for t in texts if t))
        if not text and not images:
            if started and not ended:
                await ctx.send(sender, message(hello))
            return

        key = f"chat:{sender}"
        state = ctx.storage.get(key) or {}
        try:
            state, answer = await reply(sender, text, images, state)
            ctx.storage.set(key, state)
        except Exception as exc:
            ctx.logger.exception(f"reply failed for {sender}: {exc}")
            answer = "Something went wrong on my side and I couldn't finish that. Please send it once more."
        await ctx.send(sender, message(answer))

    @proto.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        pass

    agent.include(proto, publish_manifest=True)
    return proto
