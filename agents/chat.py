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

import requests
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


STORAGE = os.getenv("AGENTVERSE_STORAGE_URL", "https://agentverse.ai/v1/storage").rstrip("/")


def _fetch_url(ctx: Context, url: str) -> bytes:
    try:
        r = requests.get(url, timeout=20)
        ok = r.ok and (r.headers.get("content-type", "").startswith("image/") or r.content[:4] in (b"\xff\xd8\xff\xe0", b"\xff\xd8\xff\xe1", b"\x89PNG") or r.content[:3] == b"\xff\xd8\xff")
        ctx.logger.info(f"attachment GET {url[:100]}: {r.status_code} {r.headers.get('content-type', '')} {len(r.content)} bytes")
        return r.content if ok else b""
    except Exception as exc:
        ctx.logger.warning(f"attachment GET failed {url[:100]}: {exc}")
        return b""


def _images(ctx: Context, item: ResourceContent) -> list[bytes]:
    """Bytes of every image attached to one chat item.

    The chat interface sends an attachment URL in ResourceContent (resource.uri, or metadata url/uri/source/image_url).
    Fetch it directly; if that is an Agentverse storage asset that needs the agent's identity, read it through storage.
    """
    out: list[bytes] = []
    resources = item.resource if isinstance(item.resource, list) else [item.resource]
    for res in resources:
        uri = str(getattr(res, "uri", "") or "")
        meta = getattr(res, "metadata", None) or {}
        ctx.logger.info(f"attachment: id={item.resource_id} uri={uri[:120]} meta={str(meta)[:300]}")
        # ASI:One sends mime_type "image" (no subtype); only skip what is clearly something else. _fetch_url checks the bytes.
        mime = str(meta.get("mime_type", "") or meta.get("mimeType", "")).lower()
        if mime and not mime.startswith("image") and mime.split("/")[0] in ("video", "audio", "text", "application"):
            continue
        urls = [u for u in [uri] + [str(meta.get(k, "")) for k in ("url", "uri", "source", "image_url")] if u.startswith("http")]
        raw = b""
        for u in dict.fromkeys(urls):
            raw = _fetch_url(ctx, u)
            if raw:
                break
        if not raw:
            tries = [(STORAGE, str(item.resource_id))]
            for u in urls:
                if "/assets/" in u:
                    base, rest = u.split("/assets/", 1)
                    tries.append((base, rest.strip("/").split("/")[0]))
            for base, asset_id in tries:
                try:
                    data = ExternalStorage(identity=ctx.agent.identity, storage_url=base).download(asset_id)
                    raw = base64.b64decode(data.get("contents", "") or "")
                    ctx.logger.info(f"attachment read from storage {base} ({asset_id}): {len(raw)} bytes")
                    if raw:
                        break
                except Exception as exc:
                    ctx.logger.warning(f"attachment not readable at {base} ({asset_id}): {str(exc)[:200]}")
        if raw and len(raw) <= MAX_IMAGE:
            out.append(raw)
    return out


def _images_from_metadata(ctx: Context, meta: dict) -> list[bytes]:
    """Some clients describe an attached image in a metadata item (a URL or an Agentverse asset id) instead of a resource item."""
    out: list[bytes] = []
    for key, val in meta.items():
        val = str(val)
        if re.match(r"https?://\S+$", val) and key.lower() != "attachments":
            try:
                if "/assets/" in val:
                    base, rest = val.split("/assets/", 1)
                    data = ExternalStorage(identity=ctx.agent.identity, storage_url=base).download(rest.strip("/").split("/")[0])
                    raw = base64.b64decode(data.get("contents", "") or "")
                else:
                    raw = _fetch_url(ctx, val)
                ctx.logger.info(f"metadata image {key}: {len(raw)} bytes")
                if raw and len(raw) <= MAX_IMAGE:
                    out.append(raw)
            except Exception as exc:
                ctx.logger.warning(f"metadata image {key} unreadable: {str(exc)[:200]}")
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
        attached = 0
        ctx.logger.info(f"message from {sender[:16]}…: " + ", ".join(type(i).__name__ for i in msg.content))
        for item in msg.content:
            if isinstance(item, StartSessionContent):
                started = True
            elif isinstance(item, EndSessionContent):
                ended = True
            elif isinstance(item, TextContent):
                texts.append(item.text)
            elif isinstance(item, ResourceContent):
                attached += 1
                images.extend(_images(ctx, item))
            elif isinstance(item, MetadataContent):
                meta = dict(item.metadata or {})
                ctx.logger.info(f"metadata: {str(meta)[:600]}")
                images.extend(_images_from_metadata(ctx, meta))

        if started:
            # tell the chat UI this agent takes attachments, so the paperclip shows up
            await ctx.send(sender, ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(),
                                               content=[MetadataContent(type="metadata", metadata={"attachments": "true"})]))
        text = _clean("\n".join(t for t in texts if t))
        if attached and not images:
            # say so plainly instead of answering as if nothing had been attached
            ctx.logger.warning(f"{attached} attachment(s) from {sender[:16]}… could not be read as an image")
            await ctx.send(sender, ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(), content=[
                TextContent(type="text", text="I got your attachment but couldn't open it as a photo. Please send it again as a JPG or PNG (under 10 MB), or paste a direct link to the image."),
                MetadataContent(type="metadata", metadata={"attachments": "true"})]))
            return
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
        await ctx.send(sender, ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(),
                                           content=[TextContent(type="text", text=answer),
                                                    MetadataContent(type="metadata", metadata={"attachments": "true"})]))

    @proto.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        pass

    agent.include(proto, publish_manifest=True)
    return proto
