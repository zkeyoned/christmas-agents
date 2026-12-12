"""Playwright 截图：手机 390x844（DPR 2）与桌面 1440x900。

用法（服务要先跑起来，DATA_DIR 要和服务用的是同一个）：
  DATA_DIR=... python tools/shoot.py --base http://127.0.0.1:8795 \
      --owner <本人版用的 moment id> --viewer <访客版用的 moment id> --journal-owner <owner 名>
本人版通过管理链接（?o=口令）进入，所以要能读到 DATA_DIR 里的密钥。
"""
from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "screens"

PHONE = {"width": 390, "height": 844}
DESK = {"width": 1440, "height": 900}


def shoot(page, url: str, path: Path, full: bool = True) -> None:
    page.goto(url, wait_until="networkidle")
    page.wait_for_timeout(700)
    page.screenshot(path=str(path), full_page=full)
    print(f"  -> {path.name}")


def save(url: str, path: Path) -> None:
    with urllib.request.urlopen(url, timeout=30) as resp:
        path.write_bytes(resp.read())
    print(f"  -> {path.name}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8795")
    parser.add_argument("--owner", default="", help="拍本人版的 moment id（建议用圣诞模式那条）")
    parser.add_argument("--viewer", default="", help="拍访客版的 moment id")
    parser.add_argument("--journal-owner", default="", help="拍相册和回顾页用的 owner")
    args = parser.parse_args()

    from snaptune import store  # 读 DATA_DIR 里的密钥算口令

    OUT.mkdir(exist_ok=True)
    base = args.base.rstrip("/")

    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        def phone():
            return browser.new_context(viewport=PHONE, device_scale_factor=2, is_mobile=True, has_touch=True)

        def desk():
            return browser.new_context(viewport=DESK, device_scale_factor=1)

        shoot(phone().new_page(), f"{base}/", OUT / "upload-phone.png")
        shoot(desk().new_page(), f"{base}/", OUT / "upload-desktop.png")

        if args.owner:
            manage = f"{base}/m/{args.owner}?o={store.own_key(args.owner)}"
            ctx = phone()
            page = ctx.new_page()
            shoot(page, manage, OUT / "moment-owner-phone.png")
            page.click(".player .play")
            page.wait_for_timeout(2500)
            page.screenshot(path=str(OUT / "moment-owner-playing-phone.png"), full_page=False)
            print("  -> moment-owner-playing-phone.png")
            shoot(desk().new_page(), manage, OUT / "moment-owner-desktop.png")
            for fmt in ("story", "square", "og"):
                save(f"{base}/m/{args.owner}/poster.png?fmt={fmt}", OUT / f"poster-xmas-{fmt}.png")

        if args.viewer:
            shoot(phone().new_page(), f"{base}/m/{args.viewer}", OUT / "moment-viewer-phone.png")
            shoot(desk().new_page(), f"{base}/m/{args.viewer}", OUT / "moment-viewer-desktop.png")
            for fmt in ("story", "square", "og"):
                save(f"{base}/m/{args.viewer}/poster.png?fmt={fmt}", OUT / f"poster-{fmt}.png")

        if args.journal_owner:
            token = store.journal_token(args.journal_owner)
            shoot(phone().new_page(), f"{base}/j/{token}", OUT / "journal-phone.png")
            shoot(desk().new_page(), f"{base}/j/{token}", OUT / "journal-desktop.png")
            page = phone().new_page()
            page.goto(f"{base}/j/{token}/recap", wait_until="networkidle")
            slides = page.locator(".slide").count()
            for index in range(slides):
                page.evaluate("i => document.querySelector('.recap').scrollTo(0, i * window.innerHeight)", index)
                page.wait_for_timeout(900)
                page.screenshot(path=str(OUT / f"recap-{index + 1}-phone.png"), full_page=False)
                print(f"  -> recap-{index + 1}-phone.png")
            if slides:
                save(f"{base}/j/{token}/recap.png", OUT / "recap-poster.png")

        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
