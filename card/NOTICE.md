# NOTICE · 依赖与移植代码的许可证

本目录的贺卡页基于 `workspace-mine/圣诞树粒子/`（2026-12-06 定稿版）的 `index.html` 与 `main.js` 修改而来，
代码为本项目原创，未复制其他闭源项目代码。以下为第三方依赖与移植片段的许可说明。

## 1. Three.js

- 版本：`three@0.160.0`（通过 importmap 从 unpkg CDN 加载 `build/three.module.js` 与 `examples/jsm/`）
- 许可证：MIT License
- 版权：Copyright © 2010-2024 three.js authors
- 地址：https://github.com/mrdoob/three.js

## 2. Aurora Stardust（极光星尘）

开场「星核 / 十字星芒 / 树脚星河旋涡盘」移植自该 MIT 开源项目：

- 项目：Aurora Stardust / 极光星尘
- 地址：https://github.com/primaryyh/aurora-stardust-christmas
- 许可证：MIT License
- 版权：Copyright (c) 2026 Aurora Stardust contributors

移植内容（`c/main.js` 中对应代码块头部保留了出处与版权说明）：

- `source/src/star.js` 的 `stellarCore()` → 五角星珠串几何（`buildBigStar` / `STAR_CORE_VERT`）
- `source/src/ground-dust.js` 的 `groundDust()` → 星河旋涡盘（`buildVortexDisk` / `VORTEX_VERT`）
- `source/src/magic.js` 的 `flareMat` → 十字星芒（`buildStarFlare`）

改动：接入本项目的世界单位与粒子着色约定，配色改为各主题的粉 / 蓝 / 金 / 银 / 绿。

## 3. 字体（Google Fonts）

- **Great Vibes**（花体 Merry Christmas 与英文正文）— SIL Open Font License 1.1
- **Noto Serif SC**（中文正文，weight 400）— SIL Open Font License 1.1

均通过 `https://fonts.googleapis.com/css2?...` 加载，未在本仓库内分发字体文件。

## 4. qrcode-generator

- 版本：`qrcode-generator@1.4.4`（`vendor/qrcode.js`，做卡页二维码用，本地文件、不走 CDN）
- 许可证：MIT License
- 版权：Copyright (c) 2009 Kazuhiko Arase
- 地址：https://github.com/kazuhikoarase/qrcode-generator
- 改动：未修改，原样放在 `vendor/` 下；只调用 `qrcode(0, "M")` 的 `addData / make / getModuleCount / isDark`。

## 5. iTunes Search / Lookup API（配乐试听）

- 用途：按 trackId 取 30 秒试听地址（`previewUrl`）、歌名歌手、Apple Music 页面地址（`trackViewUrl`）
- 接口：`https://itunes.apple.com/lookup?id=<trackId>&country=us`（跨域被挡时退到 `&callback=` JSONP）
- 音频不托管在本仓库，也不下载音频文件；只存 6 个 trackId 与显示名（`c/config.js` 的 `MUSIC_PRESETS`）
- 使用需遵守 Apple 的 iTunes Search API 条款；试听不可用时贺卡静音，功能不受影响

## 6. 本目录新增代码

`c/config.js`、`c/itunes.js`、`make.html`、`cardlink.py`、`test_cardlink.py`、`tools/*`、README / NOTICE / 交付说明
为本阶段新写，随项目一起使用。
