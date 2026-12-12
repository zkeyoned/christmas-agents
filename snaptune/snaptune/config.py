"""环境变量配置。

所有值在运行时读取，测试里改环境变量后调用 settings() 即可拿到新值。
"""
from __future__ import annotations

import os
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent


def _env(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    if value is None or not value.strip():
        return default
    return value.strip()


class Settings:
    def __init__(self) -> None:
        # 模型：任何 OpenAI 兼容接口都行（/chat/completions）。优先读通用的 LLM_*，
        # 旧的 NEBIUS_* 名字继续认（12/13 起 Nebius 赛道放弃，不再写死它）。都没配就走本地兜底，照样出歌。
        generic = bool(_env("LLM_API_KEY"))
        self.llm_api_key = _env("LLM_API_KEY") or _env("NEBIUS_API_KEY")
        default_base = "https://api.openai.com/v1/" if generic else "https://api.tokenfactory.nebius.com/v1/"
        base = _env("LLM_BASE_URL") or _env("NEBIUS_BASE_URL", default_base)
        self.llm_base_url = base.rstrip("/") + "/"
        self.llm_vision_model = _env("LLM_VISION_MODEL") or _env("NEBIUS_VISION_MODEL", "Qwen/Qwen2.5-VL-72B-Instruct")
        self.llm_model = _env("LLM_MODEL") or _env("NEBIUS_MODEL", "meta-llama/Llama-3.3-70B-Instruct")
        # 旧属性名，保留给已有代码
        self.nebius_api_key = self.llm_api_key
        self.nebius_base_url = self.llm_base_url
        self.nebius_vision_model = self.llm_vision_model
        self.nebius_model = self.llm_model
        self.public_base_url = _env("PUBLIC_BASE_URL", "http://127.0.0.1:8790").rstrip("/")
        self.data_dir = Path(_env("DATA_DIR") or (APP_DIR / "data")).expanduser().resolve()
        self.itunes_country = _env("ITUNES_COUNTRY", "US").upper()
        # 圣诞贺卡站点地址；配了才显示「Send as a Christmas card」
        self.card_base_url = _env("CARD_BASE_URL").rstrip("/")

    @property
    def has_model(self) -> bool:
        return bool(self.llm_api_key)

    @property
    def img_dir(self) -> Path:
        return self.data_dir / "img"

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"

    def ensure_dirs(self) -> None:
        self.img_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)


def settings() -> Settings:
    """每次都从环境变量重建，保证测试可通过 monkeypatch 覆盖。"""
    return Settings()
