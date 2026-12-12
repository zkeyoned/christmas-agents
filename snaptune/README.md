# Snaptune

一张照片进去，一首**真实存在的歌**出来：读出画面的情绪，从 iTunes 曲库里核验过的歌里挑一首，
生成一个能试听 30 秒、能跳去 Apple Music / Spotify / YouTube 的「这一刻」页面，并存进个人相册。

本仓库是 P1：后端服务、页面、核心选歌流程、命令行。Fetch.ai agent 在 P2。

## 快速开始

```bash
cd app
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest playwright

cp .env.example .env          # 不填 LLM_API_KEY 也能跑，会走本地读图 + 保底曲单

# 命令行一张
.venv/bin/python cli.py samples/coastline.jpg --owner test-user

# 起服务
.venv/bin/uvicorn snaptune.web:app --port 8790
```

- 这一刻页：`http://127.0.0.1:8790/m/<id>`
- 相册页：`http://127.0.0.1:8790/j/<token>`
- 上传页：先 `POST /api/upload-token {"owner": "..."}` 拿链接，再打开 `/u/<token>`

## 环境变量

| 变量 | 说明 |
| --- | --- |
| `LLM_API_KEY` | 可选。任何 OpenAI 兼容接口的 key；没有就走本地兜底（读图用像素规则、选歌用核验过的曲库） |
| `LLM_BASE_URL` | 接口地址（到 `/v1/` 为止），配了 `LLM_API_KEY` 时默认 `https://api.openai.com/v1/` |
| `LLM_VISION_MODEL` | 读图模型 |
| `LLM_MODEL` | 选歌用的文本模型 |
| `NEBIUS_*` | 旧名字，仍然认（`LLM_*` 没配时才读） |
| `PUBLIC_BASE_URL` | 生成链接用，默认 `http://127.0.0.1:8790` |
| `DATA_DIR` | 默认 `app/data`（SQLite、缩略图、iTunes 缓存、secret） |
| `ITUNES_COUNTRY` | 默认 `US` |
| `CARD_BASE_URL` | 圣诞贺卡站点地址；配了本人才看到「Send as a Christmas card」 |
| `JOURNAL_SECRET` | 相册 token 的 HMAC 密钥；不填会生成到 `DATA_DIR/secret` |

## 结构

```
snaptune/
  config.py    环境变量
  vision.py    读图：视觉模型（OpenAI 兼容接口）→ 本地像素规则兜底
  playlist.py  导入歌单：Apple Music / Spotify 公开链接，或粘贴「歌名 - 歌手」
  picker.py    选歌：模型提候选 → iTunes 核验 → 保底曲单
  itunes.py    iTunes Search API（24h 本地缓存、串行限速、退避重试）
  store.py     SQLite + 相册 token（HMAC-SHA256 前 16 位）
  core.py      make_moment()，P2 的 agent 只调这个
  web.py       FastAPI 路由
templates/     服务端渲染页面
static/        app.css、player.js
cli.py         命令行
tools/         verify_fallback.py（曲单核验）、shoot.py（截图）
tests/         pytest
```

## 自测

```bash
.venv/bin/python -m pytest -q
.venv/bin/python tools/verify_fallback.py     # 需要能访问 itunes.apple.com
```

`verify_fallback.py` 会逐首核验 `snaptune/fallback_songs.json` 里的歌是否在 iTunes US 能搜到且有 `previewUrl`。
iTunes 对同一 IP 有频率限制，脚本会放慢节奏；被限流时等几分钟再跑。

## 已知边界

- 没有 key 时情绪只有 8 种、文案是预写的；曲库每种情绪 30 首以上（全部在 iTunes 核验过），能听出风格词（jazzy / no vocals / hip hop…）。
- 相册 token 不可猜但没有过期时间；删记录用同一个 token。
- 试听来自 Apple 的 30 秒 preview，链接是 Apple 的 CDN。
