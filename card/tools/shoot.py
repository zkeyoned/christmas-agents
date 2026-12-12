#!/usr/bin/env python3
"""截图 + 浏览器端一致性检查（P1.5）。

用法（在 card/ 下）：.venv/bin/python tools/shoot.py
脚本自己起 http://127.0.0.1:8765（card/ 为根目录），跑完自动关。

输出：
  screens/cover-desktop.png / cover-mobile.png          开卡封面
  screens/ending-desktop.png / ending-mobile.png        结尾操作条
  screens/export-portrait.png / export-landscape.png    导出图（1080×1920 / 1920×1080）
  screens/<theme>-desktop.png / <theme>-mobile.png      8 套主题
  screens/xss.png / cover-xss.png                       用户文字按纯文字显示
  screens/make-desktop.png / make-mobile.png            做卡页
  og.jpg                                                链接预览图（1200×630，写回 card/ 根目录）
旧截图在 screens/_p1/。
"""

import asyncio
import base64
import os
import shutil
import struct
import sys
import threading
import time
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "screens")
P1 = os.path.join(OUT, "_p1")
PORT = 8765
BASE = f"http://127.0.0.1:{PORT}"
ARTIFACTS = os.environ.get("SHOOT_ARTIFACTS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screens", "artifacts"))
DEMO = {"theme": "candy-cane", "to": "Mom", "from": "Key", "music": "jazz",
        "msg": ["another year of you putting up with me —", "thank you for that."]}

sys.path.insert(0, ROOT)
import cardlink  # noqa: E402

LAUNCH_ARGS = [
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
    "--disable-gpu-sandbox",
]

CONSOLE_ERRORS = []
NET_WARNINGS = []
RESULTS = []

# 代理 / 网络环境的临时故障，不算页面代码的错；单独列出来
NET_NOISE = (
    "ERR_TUNNEL_CONNECTION_FAILED",
    "ERR_NETWORK_CHANGED",
    "ERR_INTERNET_DISCONNECTED",
    "ERR_NAME_NOT_RESOLVED",
)


def ok(cond, msg, extra=""):
    RESULTS.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + msg + (f"  {extra}" if extra and not cond else ""))


def start_server():
    handler = partial(SimpleHTTPRequestHandler, directory=ROOT)
    handler.log_message = lambda *a, **k: None
    httpd = ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    for _ in range(60):
        try:
            urllib.request.urlopen(f"{BASE}/c/", timeout=1)
            return httpd
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("http.server 没能起来")


def url(cfg, seek=None, preview=True, music=None):
    params = []
    if preview:
        params.append("preview=1")
    if seek is not None:
        params += [f"seek={seek}", "freeze=1"]
    q = ("?" + "&".join(params)) if params else ""
    return f"{BASE}/c/{q}#{cardlink.encode(cfg)}"


def watch(pg, tag):
    pg.on("pageerror", lambda e: CONSOLE_ERRORS.append(f"[{tag}] pageerror: {e}"))
    pg.on("console", lambda m: log_console(tag, m))


def log_console(tag, m):
    if m.type != "error":
        return
    line = f"[{tag}] console.error: {m.text}"
    if any(n in m.text for n in NET_NOISE):
        NET_WARNINGS.append(line)
    else:
        CONSOLE_ERRORS.append(line)


async def open_page(ctx, href, tag="", need_fonts=True):
    pg = await ctx.new_page()
    watch(pg, tag or "page")
    await pg.goto(href, wait_until="networkidle", timeout=120000)
    await pg.wait_for_function("window.__READY__ === true", timeout=120000)
    if need_fonts:
        await pg.wait_for_function("window.__FONTS_READY__ === true", timeout=60000)
        await pg.evaluate("document.fonts.ready.then(() => true)")
    await pg.wait_for_timeout(600)
    return pg


async def shot(ctx, href, name, tag="", wait=600):
    pg = await open_page(ctx, href, tag or name)
    await pg.wait_for_timeout(wait)
    await pg.screenshot(path=os.path.join(OUT, name))
    await pg.close()
    print("shot", name)


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    return struct.unpack(">II", head[16:24])


async def export_png(pg, mode, name):
    data = await pg.evaluate(f"window.__CARD__.exportDataURL('{mode}')")
    raw = base64.b64decode(data.split(",", 1)[1])
    path = os.path.join(OUT, name)
    with open(path, "wb") as f:
        f.write(raw)
    print("shot", name, len(raw) // 1024, "KB")
    return png_size(path)


async def main():
    os.makedirs(OUT, exist_ok=True)
    # 旧截图先挪到 screens/_p1/（只在第一次跑时做，之后不再挪）
    if not os.path.isdir(P1):
        os.makedirs(P1, exist_ok=True)
        moved = 0
        for f in os.listdir(OUT):
            if f.endswith(".png") and os.path.isfile(os.path.join(OUT, f)):
                shutil.move(os.path.join(OUT, f), os.path.join(P1, f))
                moved += 1
        if moved:
            print(f"{moved} 张旧截图已移到 screens/_p1/")

    httpd = start_server()
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=LAUNCH_ARGS)
        desk = await browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        mob = await browser.new_context(
            viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True
        )

        # ---------- 1. 封面 ----------
        await shot(desk, url(DEMO, preview=False), "cover-desktop.png", "cover-desk", wait=300)
        await shot(mob, url(DEMO, preview=False), "cover-mobile.png", "cover-mob", wait=300)

        pg = await open_page(desk, url(DEMO, preview=False), "gate-flow")
        has_gate = await pg.evaluate("!!document.getElementById('gate') && window.__CARD__.gateOn()")
        ok(has_gate, "封面存在，gate=true 时先看封面")
        before = await pg.evaluate("window.__TREE__.info().progress")
        await pg.click("#gate")
        await pg.wait_for_timeout(1200)
        music = await pg.evaluate("window.__CARD__.music()")
        ok(music["started"] and music["ready"], "点开后配乐开始播（iTunes 试听）", str(music))
        ok(music["url"].startswith("https://music.apple.com/"), "配乐标签有 Apple Music 链接")
        await pg.wait_for_function("window.__TREE__.info().progress > 0.02", timeout=20000)
        after = await pg.evaluate("window.__TREE__.info().progress")
        ok(before == 0 and after > 0, "封面期间时间线不动，点开后才开始", f"{before} → {after:.3f}")
        # 静音 / 恢复
        await pg.click("#mToggle")
        muted = await pg.evaluate("window.__CARD__.music().muted")
        await pg.click("#mToggle")
        unmuted = await pg.evaluate("window.__CARD__.music().muted")
        ok(muted and not unmuted, "配乐标签可静音 / 恢复")
        await pg.close()

        # ---------- 2. 8 套主题 ----------
        for theme in cardlink.THEMES:
            await shot(desk, url({"theme": theme}, 40), f"{theme}-desktop.png", theme)
            await shot(mob, url({"theme": theme}, 40), f"{theme}-mobile.png", theme + "-mob")

        extras = [
            (desk, {"theme": "rose-night", "ending": "letter"}, "rose-night-letter-desktop.png"),
            (desk, {"theme": "golden-hearth", "lang": "zh", "to": "妈妈",
                    "msg": ["愿这个冬天温柔待你，", "灯是暖的，夜是长的，", "我一直都在。"], "from": "小得"},
             "golden-hearth-zh-desktop.png"),
            (desk, {"theme": "silver-snow", "meteors": False, "ribbon": False}, "silver-snow-nometeor-ribbonoff-desktop.png"),
            (desk, {"theme": "emerald-velvet", "code": True}, "emerald-velvet-code-desktop.png"),
        ]
        for ctx, cfg, name in extras:
            await shot(ctx, url(cfg, 40), name, name)

        # ---------- 3. 结尾操作条 ----------
        bar_cfg = {"theme": "rose-night", "to": "Mom", "from": "Key",
                   "msg": ["may this winter be gentle with you —", "warm lights, cozy nights,"]}
        await shot(desk, url(bar_cfg, 40), "ending-desktop.png", "ending-desk")
        await shot(mob, url(bar_cfg, 40), "ending-mobile.png", "ending-mob")

        pg = await open_page(desk, url(bar_cfg, 40), "bar")
        labels = await pg.evaluate("[...document.querySelectorAll('#bar button')].map(b => b.innerText.trim())")
        ok(labels == ["Replay", "Reply", "Make your own", "Save image", "Share"], "操作条 5 个按钮", str(labels))
        reply = await pg.evaluate("window.__CARD__.replyUrl()")
        ok("to=Key" in reply and "from=Mom" in reply, "Reply 预填 To=原落款、From=原收件人", reply)
        faded = await pg.evaluate(
            "new Promise(r => setTimeout(() => r(document.getElementById('bar').classList.contains('dim')), 5400))"
        )
        ok(faded, "5 秒无操作后操作条变淡")
        await pg.mouse.move(700, 400)
        await pg.wait_for_timeout(300)
        bright = await pg.evaluate("!document.getElementById('bar').classList.contains('dim')")
        ok(bright, "鼠标一动操作条恢复")
        # 点一下炸星屑 + Tap anywhere
        await pg.mouse.click(520, 460)
        await pg.wait_for_timeout(200)
        hint = await pg.evaluate("document.getElementById('tapHint').classList.contains('on')")
        await pg.screenshot(path=os.path.join(OUT, "burst-desktop.png"))
        ok(hint, "第一次点屏幕出现 Tap anywhere 提示")
        # Save image（下载事件）
        try:
            async with pg.expect_download(timeout=30000) as dl:
                await pg.click("#bar button[data-act=save]")
            d = await dl.value
            ok(d.suggested_filename.endswith(".png"), "Save image 下载 PNG", d.suggested_filename)
        except Exception as exc:  # noqa: BLE001
            ok(False, "Save image 下载 PNG", repr(exc))
        # Share：无 Web Share 时复制并提示
        await pg.click("#bar button[data-act=share]")
        await pg.wait_for_timeout(400)
        toast = await pg.evaluate("document.getElementById('toast').textContent")
        ok(bool(toast), "Share 在无 Web Share 时给出提示", toast)
        # Replay 回到开头
        await pg.click("#bar button[data-act=replay]")
        await pg.wait_for_timeout(300)
        again = await pg.evaluate("window.__CARD__.barShown()")
        ok(not again, "Replay 隐藏操作条并重播")
        await pg.close()

        # Reply 打开做卡页，预填正确
        pg = await desk.new_page()
        watch(pg, "reply")
        await pg.goto(reply, wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(800)
        to_v = await pg.input_value("#to")
        from_v = await pg.input_value("#from")
        await pg.close()
        ok(to_v == "Key" and from_v == "Mom", "Reply 打开做卡页时预填正确", f"{to_v} / {from_v}")

        # ---------- 4. 导出图片 ----------
        pg = await open_page(mob, url(bar_cfg, 40), "export-portrait")
        ok(await export_png(pg, "portrait", "export-portrait.png") == (1080, 1920), "竖版导出 1080×1920")
        await pg.close()
        pg = await open_page(desk, url(bar_cfg, 40), "export-landscape")
        ok(await export_png(pg, "landscape", "export-landscape.png") == (1920, 1080), "横版导出 1920×1080")
        await pg.close()

        # ---------- 5. XSS：纯文字 ----------
        payload = "<img src=x onerror=alert(1)>"
        dialogs = []

        async def open_xss(ctx, link, tag, need_fonts=True):
            pg = await ctx.new_page()
            watch(pg, tag)
            pg.on("dialog", lambda d: (dialogs.append(d.message), asyncio.ensure_future(d.dismiss())))
            await pg.goto(link, wait_until="networkidle", timeout=120000)
            await pg.wait_for_function("window.__READY__ === true", timeout=120000)
            if need_fonts:
                await pg.wait_for_function("window.__FONTS_READY__ === true", timeout=60000)
            await pg.wait_for_timeout(700)
            return pg

        pg = await open_xss(desk, url({"msg": [payload, "this is just text"]}, 40), "xss")
        body = (await pg.evaluate("document.body.innerText")).replace("\xa0", " ")
        await pg.screenshot(path=os.path.join(OUT, "xss.png"))
        await export_png(pg, "landscape", "export-xss.png")
        await pg.close()
        ok(not dialogs and payload in body, "XSS 文本在页面里按纯文字显示", str(dialogs))

        pg = await open_xss(desk, url({"to": payload, "from": payload, "msg": ["hello"]}, preview=False), "cover-xss")
        gate_text = await pg.evaluate("document.getElementById('gate').innerText")
        await pg.screenshot(path=os.path.join(OUT, "cover-xss.png"))
        await pg.close()
        ok(not dialogs and payload in gate_text, "XSS 文本在封面上按纯文字显示", str(dialogs))

        # ---------- 6. 做卡页 ----------
        make_q = "?to=Mom&from=Key&theme=candy-cane&music=jazz&msg=hello|there"
        for ctx, name in [(desk, "make-desktop.png"), (mob, "make-mobile.png")]:
            pg = await ctx.new_page()
            watch(pg, name)
            await pg.goto(f"{BASE}/make.html{make_q}", wait_until="networkidle", timeout=90000)
            await pg.wait_for_timeout(2500)
            info = await pg.evaluate(
                """() => ({
                  looks: document.querySelectorAll('#looks .look').length,
                  themes: document.querySelectorAll('#themes .theme').length,
                  songs: document.querySelectorAll('.song').length,
                  qr: (() => { const c = document.getElementById('qr');
                    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
                    let dark = 0; for (let i = 0; i < d.length; i += 4) if (d[i] < 60) dark++; return dark; })(),
                  prefill: document.getElementById('to').value + '/' + document.getElementById('from').value,
                  theme: document.querySelector('#themes .theme[aria-pressed=true]').dataset.id,
                  music: document.querySelector('.song-pick[aria-pressed=true]').dataset.key,
                })"""
            )
            ok(info["looks"] == 9, f"{name}: 8 套搭配 + Surprise me", str(info))
            ok(info["themes"] == 8, f"{name}: 8 套主题")
            ok(info["songs"] == 7, f"{name}: 配乐 6 首 + 无声")
            ok(info["qr"] > 400, f"{name}: 二维码已生成", str(info["qr"]))
            ok(info["prefill"] == "Mom/Key", f"{name}: 预填 to/from", info["prefill"])
            ok(info["theme"] == "candy-cane" and info["music"] == "jazz", f"{name}: 预填主题与配乐")
            await pg.screenshot(path=os.path.join(OUT, name), full_page=True)
            print("shot", name)
            await pg.close()

        # ---------- 7. OG 预览图 ----------
        og_ctx = await browser.new_context(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
        pg = await open_page(og_ctx, url({"theme": "rose-night"}, 18), "og")
        await pg.screenshot(path=os.path.join(OUT, "og.jpg"), type="jpeg", quality=86)
        shutil.copy(os.path.join(OUT, "og.jpg"), os.path.join(ROOT, "og.jpg"))
        await pg.close()
        await og_ctx.close()
        print("shot og.jpg (1200×630) → card/og.jpg")

        # ---------- 8. 旧链接照常打开 ----------
        legacy = [
            "/c/?theme=aurora&to=Mom",
            "/c/?theme=pink&msg=第一行|第二行&from=Me",
            "/c/#" + cardlink.encode({"theme": "golden-hearth", "to": "Sam", "msg": ["旧链接", "仍然能开"]}),
        ]
        for i, path in enumerate(legacy, 1):
            pg = await open_page(desk, BASE + path + ("&preview=1" if "?" in path else ""), f"legacy{i}")
            if await pg.evaluate("!!document.getElementById('gate')"):
                await pg.click("#gate")
                await pg.wait_for_timeout(900)
            got = await pg.evaluate(
                """() => ({
                  theme: window.__TREE__.info().theme,
                  to: Array.from(document.querySelectorAll('[data-role=to]')).map(e => e.textContent).join(''),
                  script: document.getElementById('scriptLine').textContent.replace(/\\u00a0/g, ' '),
                })"""
            )
            await pg.close()
            ok(got["script"] == "Merry Christmas", f"旧链接 {i} 照常打开", str(got))

        # ---------- 9. 8 套主题完整播放 ----------
        for theme in cardlink.THEMES:
            pg = await open_page(desk, url({"theme": theme}, preview=False), f"play-{theme}", need_fonts=False)
            if await pg.evaluate("!!document.getElementById('gate')"):
                await pg.click("#gate")
            await pg.wait_for_timeout(21500)
            info = await pg.evaluate("window.__TREE__.info()")
            await pg.close()
            ok(
                info["progress"] >= 0.999 and (info["heart"] is None or info["heart"] >= 0.999),
                f"playback {theme}: progress={info['progress']:.2f}",
            )

        await browser.close()

    httpd.shutdown()

    if NET_WARNINGS:
        print("\n网络噪声（代理/网络临时故障，不算页面错误）：")
        for e in NET_WARNINGS[:10]:
            print(" ", e)
    if CONSOLE_ERRORS:
        print("\n控制台报错：")
        for e in CONSOLE_ERRORS[:20]:
            print(" ", e)
    else:
        print("\n控制台 0 报错")

    os.makedirs(ARTIFACTS, exist_ok=True)
    shutil.copytree(OUT, os.path.join(ARTIFACTS, "screens"), dirs_exist_ok=True)
    shutil.copy(os.path.join(ROOT, "og.jpg"), os.path.join(ARTIFACTS, "og.jpg"))
    print("\nscreens 已复制到", os.path.join(ARTIFACTS, "screens"))

    failed = len([r for r in RESULTS if not r])
    print(f"\n检查 {len(RESULTS)} 项，失败 {failed} 项")
    if failed or CONSOLE_ERRORS:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
