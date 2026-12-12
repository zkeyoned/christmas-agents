# Merry Christmas · 粒子圣诞树贺卡（P1.5 好分享版）

一张会自己长出来的粒子圣诞树贺卡：开卡封面 → 流星 → 星核 → 树 → 丝带 → 树顶（爱心 / 星）→ 花体 Merry Christmas + 收件人 + 祝福 + 落款 → 结尾操作条（重播 / 回复 / 自己做 / 存图 / 分享）。
配置全部编码在链接的 `#` 后面，不需要后端、不收集数据。

本阶段只包含：贺卡页、做卡页、Python 链接模块、自测与截图。不含 agent、不联网部署。

## 怎么跑

```bash
cd card
python3 -m http.server 8765
```

浏览器打开：

- 做卡页：<http://127.0.0.1:8765/make.html>
- 贺卡页（默认卡）：<http://127.0.0.1:8765/c/>
- 带配置：`http://127.0.0.1:8765/c/#<base64url>`（做卡页和 `cardlink.py` 生成）

首次打开需要联网加载 Three.js（`three@0.160.0`，unpkg CDN）和 Google Fonts（Great Vibes、Noto Serif SC）。
配乐只在选了歌时请求 `itunes.apple.com` 拿 30 秒试听；拿不到就静音，贺卡照常播完。

### 快捷操作

- 封面：点一下开卡（开卡那一下才开始播音乐）
- 左下角配乐标签：点它静音 / 恢复，右侧 ↗ 去 Apple Music
- 结尾操作条：`Replay` `Reply` `Make your own` `Save image` `Share`；5 秒不动会淡到 35%
- 结尾点屏幕：在该处炸一小团星屑；按住左右拖可以转树，松手慢慢回正
- `H`：纯净模式（隐藏所有 UI，可再按恢复，适合录屏）
- `R`：从头重播
- 调试参数：`?seek=20&freeze=1` 定格到第 20 秒；`preview=1` 跳过封面（做卡页预览框用这个）

> 编辑面板（原 `E` 键 / 手机长按）已删除，做卡统一走 `make.html`。

## 链接格式

```
c/#<base64url(JSON)>
```

`JSON → UTF-8 → base64url（去掉 = 号）`。读取时也兼容旧参数：

```
c/?to=Mom&msg=第一行|第二行|第三行&from=Me&theme=aurora
```

`theme=pink → rose-night`，`theme=aurora → aurora-ice`。旧链接（没有 `gate` / `music` 字段）照常打开，默认带封面、无配乐。

## 配置字段

全部可选；缺省用默认值。校验规则 JS（`c/config.js`）与 Python（`cardlink.py`）一致：
未知字段丢弃；类型或枚举不对用默认；字符串去首尾空白与控制字符、按字符截断（不切坏中文/emoji）；
`msg` 去空行、超过 6 行截断；hash 解不开→整张默认卡，绝不白屏。

| 字段 | 类型 | 取值 | 默认 |
| --- | --- | --- | --- |
| `v` | int | 固定 `1` | `1` |
| `theme` | str | `rose-night` `aurora-ice` `golden-hearth` `silver-snow` `emerald-velvet` `candy-cane` `midnight-gold` `gingerbread` | `rose-night` |
| `to` | str | ≤ 30 字符 | `my dearest`（zh：`亲爱的你`） |
| `msg` | str[] | 1–6 行，每行 ≤ 60 字符 | 英文三行 / 中文三行（见下） |
| `from` | str | ≤ 30 字符 | `Me`（zh：`我`） |
| `lang` | str | `en` / `zh` | 自动：msg+to+from 含中日韩字符→zh，否则 en |
| `top` | str | `heart` / `star` | 由主题决定 |
| `snow` | str | `none` / `light` / `heavy` | 由主题决定 |
| `meteors` | bool | 开场流星雨 + 背景流星 | `true` |
| `ribbon` | bool | 丝带 | `true` |
| `ending` | str | `script`（右侧花体）/ `letter`（下部居中信笺） | `script` |
| `code` | bool | 左上角打字代码框 | `false` |
| `gate` | bool | 开卡封面（点一下才启动时间线） | `true` |
| `music` | str | `""` 无声 / 预置 key / `id:<iTunes trackId>` | `""` |

默认祝福：

- en：`may this winter be gentle with you —` / `warm lights, cozy nights,` / `and me, right here, always.`
- zh：`愿这个冬天温柔待你，` / `灯是暖的，夜是长的，` / `我一直都在。`

## 预置配乐

只存 iTunes trackId 与显示名，不托管音频。`python3 tools/verify_songs.py` 可逐首核验（查得到、有 previewUrl、歌名歌手对得上）。

| key | 曲目 | 歌手 | trackId |
| --- | --- | --- | --- |
| `classic` | The Christmas Song | Nat "King" Cole | 716432406 |
| `upbeat` | All I Want for Christmas Is You | Mariah Carey | 585972803 |
| `quiet` | Have Yourself a Merry Little Christmas | Judy Garland | 1434927132 |
| `jazz` | Christmas Time Is Here | Vince Guaraldi Trio | 1440949308 |
| `pop` | It's Beginning to Look a Lot Like Christmas | Michael Bublé | 669854831 |
| `choir` | Little Drummer Boy | Pentatonix | 877653106 |

## 主题表

| id | 名称 | 观感 | 默认 top / snow |
| --- | --- | --- | --- |
| `rose-night` | Rose Night | 12/6 定稿原样：粉白粒子树、粉丝带、粒子爱心 | heart / light |
| `aurora-ice` | Aurora Ice | 蓝白树、冷白丝带、星形树顶、雪偏多 | star / heavy |
| `golden-hearth` | Golden Hearth | 香槟金到暖白的树、暖白金丝带、暖色细雪、纯黑微暖背景 | star / light |
| `silver-snow` | Silver Snow | 近乎单色银白树、淡银丝带、纯白雪、最安静 | star / heavy |
| `emerald-velvet` | Emerald Velvet | 深祖母绿树心到薄荷白外沿、暗玫红丝带、金色闪点、金白星核 | star / light |
| `candy-cane` | Candy Cane | 红白：粉白外沿到深红树心、纯白丝带、红调文字 | star / light |
| `midnight-gold` | Midnight Gold | 深蓝夜空底、金树、金白丝带 | star / light |
| `gingerbread` | Gingerbread | 暖棕树、奶油丝带、奶油文字 | heart / light |

主题色值定义在 [c/config.js](c/config.js) 的 `THEMES`：`tree / ribbon / heart / snow / dust / haze / stream / vortexA / vortexB / starCore / starMid / starDust / bloom / pointBright`，另加 `top`、`snowDefault`、文字色 `ink / inkDim / accent / scriptGlow` 与代码框高亮色 `code`。

## Python 模块

```python
import cardlink

cfg = cardlink.normalize({"theme": "golden-hearth", "to": "Mom", "msg": ["warm lights,"]})
url = cardlink.build_url("https://example.com", cfg)   # https://example.com/c/#...
cfg2 = cardlink.decode(url.split("#", 1)[1])           # 解不开返回默认配置
```

- `THEMES`：主题 id 列表
- `normalize(cfg)` / `encode(cfg)` / `decode(s)` / `build_url(base_url, cfg)`
- 只用标准库；`python3 cardlink.py` 打印 5 个主题各一条示例链接（base `http://127.0.0.1:8765`）

## 自测与截图

```bash
python3 test_cardlink.py         # Python 规则自测（18 项，也可 pytest）
node tools/crosscheck.mjs       # JS / Python 编码逐字节一致性（13 组）
python3 tools/verify_songs.py   # 6 首预置曲的 trackId / previewUrl 核验
.venv/bin/python tools/shoot.py # Playwright 截图 + 浏览器端检查（约 6 分钟）
```

截图脚本会自己在 `card/` 起 `http://127.0.0.1:8765`，结束时关掉；产出在 `screens/`（P1 旧图在 `screens/_p1/`），并复制一份到调度单的 artifacts 目录。
依赖：`card/.venv`（`python3 -m venv --system-site-packages .venv` 后可用系统里的 playwright，或在该环境下 `pip install playwright && playwright install chromium`）。

`tools/shoot.py` 除了截图，还会检查：封面存在且点开前时间线不动、点开后有配乐、静音开关、8 套主题完整播放、
结尾操作条 5 个按钮 / 回复预填 / 5 秒变淡 / 点一下出星屑、存图尺寸（1080×1920 与 1920×1080）、
做卡页 8 个搭配 / 8 套主题 / 7 个配乐选项 / 二维码、XSS 文本在页面与封面按纯文字显示、3 条旧链接照常打开、控制台报错。

## 链接预览（OG）

`c/index.html` 与 `make.html` 的 `og:image` 指向绝对地址 `<SITE_BASE>/og.jpg`（1200×630，`tools/shoot.py` 每次重出）。
`SITE_BASE` 默认 `https://noel.zkeyoned.com`，定义在 `c/config.js`；换域名要改两处：

1. `c/config.js` 的 `export const SITE_BASE = ...`（存图右下角水印、分享链接用它）
2. `c/index.html` 与 `make.html` 里标了 `SITE_BASE` 注释的 `og:url` / `og:image` / `twitter:image` 绝对地址

## 安全

所有用户文字（收件人、祝福、落款）只用 `textContent` / `createTextNode` 渲染，不拼 `innerHTML`；
封面、导出图同样只用 `textContent` / `ctx.fillText`；代码框的 `innerHTML` 只处理固定代码文本，并做 `& < >` 转义。

## 目录

```
card/
├── c/index.html      # 贺卡页（含封面 / 配乐标签 / 操作条 / OG）
├── c/main.js         # 场景 / 粒子 / 时间线 / 封面 / 配乐 / 存图
├── c/config.js       # 配置解析、校验、主题表、预置配乐、SITE_BASE、编解码
├── c/itunes.js       # iTunes lookup（fetch + JSONP 兜底）
├── make.html         # 做卡页（8 套搭配 / 模板 / 配乐 / 主题 / 二维码）
├── vendor/qrcode.js  # qrcode-generator 1.4.4（MIT）
├── og.jpg            # 链接预览图 1200×630
├── cardlink.py       # Python 配置校验 + 链接生成
├── test_cardlink.py
├── tools/shoot.py    # Playwright 截图与检查
├── tools/crosscheck.mjs
├── tools/verify_songs.py
├── screens/          # 截图输出（_p1/ 是 P1 的旧图）
├── README.md
├── NOTICE.md
└── 交付说明.md
```
