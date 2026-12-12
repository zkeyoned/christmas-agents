"""逐首核验保底曲单：必须能在 iTunes US 搜到且有 previewUrl。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from snaptune import itunes  # noqa: E402
from snaptune.picker import CHRISTMAS_FILE, FALLBACK_FILE  # noqa: E402

import json  # noqa: E402


def main() -> int:
    itunes.MIN_INTERVAL = float(os.environ.get("VERIFY_INTERVAL", "6.0"))  # 逐首核验是批量请求，放慢一点避免被 iTunes 限流
    # 用法：verify_fallback.py            核验普通保底曲单
    #       verify_fallback.py christmas  核验圣诞曲单（只有 en）
    christmas = len(sys.argv) > 1 and sys.argv[1] == "christmas"
    data = json.loads((CHRISTMAS_FILE if christmas else FALLBACK_FILE).read_text("utf-8"))
    total = passed = 0
    failures: list[str] = []

    for mood, bucket in data.items():
        for lang in ("en", "zh"):
            items = bucket.get(lang) or []
            if christmas and lang == "zh":
                continue
            if not items:
                failures.append(f"{mood}/{lang}: 列表为空")
                continue
            print(f"\n[{mood} / {lang}] {len(items)} 首")
            for item in items:
                total += 1
                label = f"{item['title']} — {item['artist']}"
                try:
                    track = itunes.find(item["title"], item["artist"])
                except itunes.ItunesError as exc:
                    print(f"  ERROR  {label}  ({exc})")
                    failures.append(f"{mood}/{lang}: {label} 网络错误")
                    continue
                if track and track.get("preview_url"):
                    passed += 1
                    print(f"  ok     {label}  ->  {track['title']} / {track['artist']}")
                else:
                    print(f"  FAIL   {label}")
                    failures.append(f"{mood}/{lang}: {label}")

    rate = (passed / total * 100) if total else 0.0
    print(f"\n通过 {passed}/{total}（{rate:.1f}%）")
    if failures:
        print("\n未通过：")
        for item in failures:
            print("  - " + item)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
