import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import talk  # noqa: E402

LINK = "https://noel.zkeyoned.com/c/#abc"


async def brain(sender, text, images, state):
    state = dict(state or {})
    state["seen"] = text
    return state, f"Here is your card for Mom: [Open the card]({LINK})"


def run(monkeypatch, answers, text, images=None, state=None, key="k"):
    if key:
        monkeypatch.setenv("ASI1_API_KEY", key)
    else:
        monkeypatch.delenv("ASI1_API_KEY", raising=False)
    calls = []

    async def fake_ask(messages, max_tokens=700):
        calls.append(messages)
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a

    monkeypatch.setattr(talk, "_ask", fake_ask)
    fn = talk.wrap(brain, "You are Noel.", "a card for X from Y: message")
    return asyncio.run(fn("s", text, images or [], state or {})), calls


def test_without_key_goes_straight_to_brain(monkeypatch):
    (state, ans), calls = run(monkeypatch, [], "a card for Mom", key="")
    assert calls == [] and state["seen"] == "a card for Mom" and LINK in ans


def test_chinese_request_becomes_command_and_reply_keeps_link(monkeypatch):
    (state, ans), _ = run(monkeypatch, ['{"do":"engine","command":"a card for 妈妈 from 小明: 谢谢你"}',
                                        "给妈妈的卡片做好啦：[打开卡片]([[L1]])"], "帮我给妈妈做张卡，说谢谢你，我是小明")
    assert state["seen"] == "a card for 妈妈 from 小明: 谢谢你"
    assert ans.startswith("给妈妈") and LINK in ans
    assert state["_talk"][-1]["content"] == ans


def test_polish_that_drops_the_link_is_rejected(monkeypatch):
    (_, ans), _ = run(monkeypatch, ['{"do":"engine","command":"a card for Mom"}', "做好啦！"], "card for mom")
    assert LINK in ans


def test_small_talk_does_not_touch_brain(monkeypatch):
    (state, ans), _ = run(monkeypatch, ['{"do":"chat","reply":"你好！我能做圣诞贺卡，试试说：给妈妈做张卡"}'], "你好啊")
    assert "seen" not in state and ans.startswith("你好")


def test_model_down_still_answers(monkeypatch):
    (state, ans), _ = run(monkeypatch, [RuntimeError("down"), RuntimeError("down")], "a card for Mom")
    assert state["seen"] == "a card for Mom" and LINK in ans


def test_pasted_link_is_never_lost(monkeypatch):
    (state, _), _ = run(monkeypatch, ['{"do":"engine","command":"pick a calm song for this photo"}', f"[x]({LINK})"],
                        "这张图配首安静的歌 https://img.example/p.jpg")
    assert "https://img.example/p.jpg" in state["seen"]


def test_photo_always_goes_to_brain(monkeypatch):
    (state, _), _ = run(monkeypatch, ['{"do":"chat","reply":"nice photo"}', f"[x]({LINK})"], "", images=[b"img"])
    assert "seen" in state


def test_several_changes_run_in_order(monkeypatch):
    (state, _), calls = run(monkeypatch, ['{"do":"engine","commands":["make it icy blue","more snow"]}', "ok [[L1]]"],
                            "换成蓝色的，雪多一点")
    assert state["seen"] == "more snow"
    assert "Simplified Chinese" in calls[1][0]["content"]
