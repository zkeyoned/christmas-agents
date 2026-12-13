"""The photo an ASI:One chat attaches must reach the agent (12/13: mime_type came as "image" and the photo was skipped)."""
import logging
import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chat  # noqa: E402
from uagents_core.contrib.protocols.chat import Resource, ResourceContent  # noqa: E402

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 2000
CTX = SimpleNamespace(logger=logging.getLogger("test"), agent=SimpleNamespace(identity=None))


def item(mime):
    meta = {"mime_type": mime, "description": "photo.jpg"} if mime is not None else {}
    return ResourceContent(type="resource", resource_id=uuid4(),
                           resource=Resource(uri="https://res.cloudinary.com/fetch-ai/image/upload/v1/chat-images/x.jpg", metadata=meta))


def fake_get(monkeypatch, content=JPEG, ctype="image/jpeg"):
    seen = []

    def get(url, timeout=20):
        seen.append(url)
        return SimpleNamespace(ok=True, status_code=200, headers={"content-type": ctype}, content=content)
    monkeypatch.setattr(chat.requests, "get", get)
    return seen


def test_asi_one_photo_with_bare_image_mime_is_fetched(monkeypatch):
    seen = fake_get(monkeypatch)
    assert chat._images(CTX, item("image")) == [JPEG]
    assert seen == ["https://res.cloudinary.com/fetch-ai/image/upload/v1/chat-images/x.jpg"]


def test_full_and_missing_mime_are_fetched(monkeypatch):
    fake_get(monkeypatch)
    assert chat._images(CTX, item("image/jpeg")) == [JPEG]
    assert chat._images(CTX, item("IMAGE/PNG")) == [JPEG]
    assert chat._images(CTX, item(None)) == [JPEG]


def test_other_kinds_are_not_fetched(monkeypatch):
    seen = fake_get(monkeypatch)
    assert chat._images(CTX, item("application/pdf")) == []
    assert chat._images(CTX, item("video/mp4")) == []
    assert seen == []
