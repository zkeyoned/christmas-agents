/* ============================================================
   Photo Tree —— 圈照片、挂满圣诞树（纯前端，照片不离开浏览器）
   一张 2D canvas 上做伪 3D：每个挂件有（角度、高度、半径），绕树轴旋转后
   投影到屏幕，按前后排序画。存图、录视频都直接拿这张 canvas。
   画面用 720×1280 的虚拟坐标，实际像素 ×1.5 = 1080×1920。
   选项清单在 options.js（agent 也读它）。
   ============================================================ */
(() => {
  "use strict";

  const O = window.TREE_OPTIONS;
  const VW = 720, VH = 1280, TAU = Math.PI * 2;
  const CX = 360, BASE_Y = 1010, TREE_H = 740, RB = 250, TILT = 0.2, TOP_Y = BASE_Y - TREE_H - 18;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const cv = (w, h) => { const c = document.createElement("canvas"); c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h)); return c; };
  const easeOut = (t) => 1 - Math.pow(1 - t, 3);
  const easeInOut = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const easeBack = (t) => { const c = 1.7; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); };
  const rnd = (a, b) => a + Math.random() * (b - a);
  function seeded(seed) {
    let a = seed >>> 0;
    return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  function shade(hex, amt) {
    const n = parseInt(hex.slice(1), 16);
    const f = (v) => clamp(Math.round(amt < 0 ? v * (1 + amt) : v + (255 - v) * amt), 0, 255);
    return `rgb(${f(n >> 16)},${f((n >> 8) & 255)},${f(n & 255)})`;
  }
  function rgba(hex, a) { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; }
  function starPath(g, cx, cy, spikes, R, r, rot = -Math.PI / 2) {
    g.beginPath();
    for (let i = 0; i < spikes * 2; i++) { const rad = i % 2 ? r : R, a = rot + (i * Math.PI) / spikes; g[i ? "lineTo" : "moveTo"](cx + Math.cos(a) * rad, cy + Math.sin(a) * rad); }
    g.closePath();
  }
  function heartPath(g, x, y, k) {
    g.beginPath(); g.moveTo(x, y + 16 * k);
    g.bezierCurveTo(x - 24 * k, y - 2 * k, x - 13 * k, y - 19 * k, x, y - 8 * k);
    g.bezierCurveTo(x + 13 * k, y - 19 * k, x + 24 * k, y - 2 * k, x, y + 16 * k); g.closePath();
  }
  const rr = (g, x, y, w, h, r) => { g.beginPath(); if (g.roundRect) g.roundRect(x, y, w, h, r); else g.rect(x, y, w, h); };

  /* ---------------- 状态 ---------------- */

  const D = O.defaults;
  const state = {
    style: D.style, colors: D.colors, backdrop: D.backdrop, topper: D.topper, ornaments: D.ornaments.slice(), extras: D.extras.slice(),
    hat: D.hat, density: D.density, weather: D.weather, headline: D.headline, note: D.note,
    intro: D.intro, outro: D.outro, music: D.music, length: D.length, motion: D.motion,
    stickers: [],
  };
  const pal = () => O.colors[state.colors];
  const has = (key, id) => state[key].indexOf(id) >= 0;

  // 外部来的设计（链接、预设、小精灵、agent）统一走这里，只认清单里有的值
  function applyDesign(o) {
    if (!o || typeof o !== "object") return;
    for (const key of ["style", "colors", "backdrop", "topper", "hat", "density", "weather", "intro", "outro", "music", "length", "motion"]) {
      const v = o[key] == null ? null : String(o[key]);
      if (v && Object.prototype.hasOwnProperty.call(O[key], v)) state[key] = v;
    }
    for (const key of ["ornaments", "extras"]) {
      let v = o[key]; if (typeof v === "string") v = v.split(",");
      if (Array.isArray(v)) state[key] = v.map(String).filter((x) => Object.prototype.hasOwnProperty.call(O[key], x));
    }
    if (typeof o.headline === "string") state.headline = o.headline.slice(0, 26);
    if (typeof o.note === "string") state.note = o.note.slice(0, 44);
  }
  function designOf() {
    const o = {};
    for (const k of ["style", "colors", "backdrop", "topper", "hat", "density", "weather", "intro", "outro", "music", "length", "motion", "headline", "note"]) o[k] = state[k];
    o.ornaments = state.ornaments.slice(); o.extras = state.extras.slice();
    return o;
  }

  /* ---------------- 挂件小图 ---------------- */

  const DRAW = {
    ball(g, S, col) {
      const r = S * 0.36, cx = S / 2, cy = S * 0.57;
      const gr = g.createRadialGradient(cx - r * 0.35, cy - r * 0.4, r * 0.08, cx, cy, r);
      gr.addColorStop(0, shade(col, 0.6)); gr.addColorStop(0.5, col); gr.addColorStop(1, shade(col, -0.5));
      g.fillStyle = gr; g.beginPath(); g.arc(cx, cy, r, 0, TAU); g.fill();
      g.fillStyle = "rgba(255,255,255,.8)"; g.beginPath(); g.ellipse(cx - r * 0.4, cy - r * 0.44, r * 0.17, r * 0.1, -0.6, 0, TAU); g.fill();
      g.fillStyle = "#d9c07a"; g.fillRect(cx - S * 0.06, cy - r - S * 0.07, S * 0.12, S * 0.09);
      g.strokeStyle = "#d9c07a"; g.lineWidth = S * 0.028; g.beginPath(); g.arc(cx, cy - r - S * 0.1, S * 0.045, 0, TAU); g.stroke();
    },
    star(g, S, col) {
      const gr = g.createLinearGradient(0, S * 0.1, 0, S * 0.9); gr.addColorStop(0, shade(col, 0.55)); gr.addColorStop(1, shade(col, -0.25));
      g.fillStyle = gr; starPath(g, S / 2, S * 0.53, 5, S * 0.42, S * 0.18); g.fill();
      g.strokeStyle = "rgba(255,255,255,.55)"; g.lineWidth = S * 0.02; g.stroke();
    },
    diamond(g, S, col) {
      const gr = g.createLinearGradient(S * 0.2, 0, S * 0.8, S); gr.addColorStop(0, shade(col, 0.7)); gr.addColorStop(0.5, col); gr.addColorStop(1, shade(col, -0.35));
      g.fillStyle = gr; starPath(g, S / 2, S / 2, 4, S * 0.44, S * 0.15); g.fill();
    },
    cane(g, S, col) {
      const t = cv(S, S), h = t.getContext("2d");
      h.lineCap = "round"; h.lineWidth = S * 0.14; h.strokeStyle = "#fff";
      h.beginPath(); h.moveTo(S * 0.4, S * 0.9); h.lineTo(S * 0.4, S * 0.36); h.arc(S * 0.55, S * 0.36, S * 0.15, Math.PI, 0); h.lineTo(S * 0.7, S * 0.46); h.stroke();
      const light = parseInt(col.slice(1, 3), 16) > 0xe0 && parseInt(col.slice(3, 5), 16) > 0xe0;
      h.globalCompositeOperation = "source-atop"; h.strokeStyle = light ? "#d21f3c" : col; h.lineWidth = S * 0.07; h.lineCap = "butt";
      for (let x = -S; x < S * 2; x += S * 0.19) { h.beginPath(); h.moveTo(x, S); h.lineTo(x + S, 0); h.stroke(); }
      g.drawImage(t, 0, 0);
    },
    gift(g, S, col, p) {
      const rib = col === p.c ? p.a : p.c;
      const x = S * 0.2, y = S * 0.42, w = S * 0.6, h = S * 0.46;
      const gr = g.createLinearGradient(x, 0, x + w, 0); gr.addColorStop(0, shade(col, 0.15)); gr.addColorStop(1, shade(col, -0.3));
      g.fillStyle = gr; g.fillRect(x, y, w, h);
      g.fillStyle = shade(col, 0.25); g.fillRect(x - S * 0.035, y - S * 0.1, w + S * 0.07, S * 0.12);
      g.fillStyle = rib; g.fillRect(S * 0.455, y - S * 0.1, S * 0.09, h + S * 0.1); g.fillRect(x, y + h * 0.42, w, S * 0.08);
      g.beginPath(); g.ellipse(S * 0.41, S * 0.25, S * 0.11, S * 0.07, -0.5, 0, TAU); g.ellipse(S * 0.59, S * 0.25, S * 0.11, S * 0.07, 0.5, 0, TAU); g.fill();
    },
    bell(g, S, col) {
      const cx = S / 2;
      const gr = g.createLinearGradient(S * 0.25, 0, S * 0.75, 0); gr.addColorStop(0, shade(col, 0.5)); gr.addColorStop(0.5, col); gr.addColorStop(1, shade(col, -0.4));
      g.fillStyle = gr; g.beginPath(); g.moveTo(cx - S * 0.3, S * 0.72); g.quadraticCurveTo(cx - S * 0.2, S * 0.62, cx - S * 0.2, S * 0.44);
      g.bezierCurveTo(cx - S * 0.2, S * 0.13, cx + S * 0.2, S * 0.13, cx + S * 0.2, S * 0.44); g.quadraticCurveTo(cx + S * 0.2, S * 0.62, cx + S * 0.3, S * 0.72); g.closePath(); g.fill();
      g.beginPath(); g.arc(cx, S * 0.79, S * 0.065, 0, TAU); g.fill();
      g.strokeStyle = shade(col, 0.3); g.lineWidth = S * 0.03; g.beginPath(); g.arc(cx, S * 0.17, S * 0.05, 0, TAU); g.stroke();
    },
    bow(g, S, col) {
      g.fillStyle = col;
      g.beginPath(); g.moveTo(S * 0.5, S * 0.45); g.bezierCurveTo(S * 0.38, S * 0.12, S * 0.06, S * 0.18, S * 0.12, S * 0.46); g.bezierCurveTo(S * 0.16, S * 0.62, S * 0.36, S * 0.56, S * 0.5, S * 0.45);
      g.moveTo(S * 0.5, S * 0.45); g.bezierCurveTo(S * 0.62, S * 0.12, S * 0.94, S * 0.18, S * 0.88, S * 0.46); g.bezierCurveTo(S * 0.84, S * 0.62, S * 0.64, S * 0.56, S * 0.5, S * 0.45); g.fill();
      g.beginPath(); g.moveTo(S * 0.46, S * 0.48); g.lineTo(S * 0.3, S * 0.9); g.lineTo(S * 0.42, S * 0.84); g.lineTo(S * 0.5, S * 0.52); g.lineTo(S * 0.58, S * 0.84); g.lineTo(S * 0.7, S * 0.9); g.lineTo(S * 0.54, S * 0.48); g.fill();
      g.fillStyle = shade(col, 0.3); g.beginPath(); g.arc(S * 0.5, S * 0.46, S * 0.08, 0, TAU); g.fill();
    },
    heart(g, S, col) {
      const gr = g.createLinearGradient(0, S * 0.15, 0, S * 0.9); gr.addColorStop(0, shade(col, 0.45)); gr.addColorStop(1, shade(col, -0.3));
      g.fillStyle = gr; heartPath(g, S / 2, S * 0.48, S * 0.022); g.fill();
      g.fillStyle = "rgba(255,255,255,.6)"; g.beginPath(); g.ellipse(S * 0.36, S * 0.36, S * 0.06, S * 0.035, -0.7, 0, TAU); g.fill();
    },
    flake(g, S) {
      g.strokeStyle = "#ffffff"; g.lineWidth = S * 0.045; g.lineCap = "round";
      for (let i = 0; i < 6; i++) {
        g.save(); g.translate(S / 2, S / 2); g.rotate((i * Math.PI) / 3);
        g.beginPath(); g.moveTo(0, 0); g.lineTo(0, -S * 0.4); g.moveTo(0, -S * 0.24); g.lineTo(-S * 0.09, -S * 0.33); g.moveTo(0, -S * 0.24); g.lineTo(S * 0.09, -S * 0.33); g.stroke(); g.restore();
      }
    },
  };
  const spriteCache = new Map();
  function sprite(kind, col, p) {
    const key = kind + col + p.name;
    if (!spriteCache.has(key)) { const S = 128, c = cv(S, S); DRAW[kind](c.getContext("2d"), S, col, p); spriteCache.set(key, c); }
    return spriteCache.get(key);
  }

  // 贴纸白边：轮廓涂白后向四周错位画一圈，再把原图盖上去
  function stickerize(src, w) {
    const out = cv(src.width + w * 2, src.height + w * 2), g = out.getContext("2d");
    const sil = cv(src.width, src.height), s = sil.getContext("2d");
    s.drawImage(src, 0, 0); s.globalCompositeOperation = "source-in"; s.fillStyle = "#fff"; s.fillRect(0, 0, sil.width, sil.height);
    for (let i = 0; i < 24; i++) { const a = (i / 24) * TAU; g.drawImage(sil, w + Math.cos(a) * w, w + Math.sin(a) * w); }
    g.drawImage(src, w, w);
    return out;
  }

  /* 自带贴纸包（没加照片时挂这些）：猫、狗、姜饼人、圣诞袜、雪人，全是代码画的 */
  function makePack() {
    const S = 240, list = [];
    const add = (draw, noHat) => { const c = cv(S, S); draw(c.getContext("2d")); const s = stickerize(c, 7); s.noHat = !!noHat; list.push(s); };
    add((g) => { // cat
      g.fillStyle = "#f2a65a"; g.beginPath(); g.moveTo(34, 112); g.lineTo(50, 22); g.lineTo(108, 70); g.fill(); g.beginPath(); g.moveTo(206, 112); g.lineTo(190, 22); g.lineTo(132, 70); g.fill();
      g.fillStyle = "#f7c4a0"; g.beginPath(); g.moveTo(52, 92); g.lineTo(58, 46); g.lineTo(88, 72); g.fill(); g.beginPath(); g.moveTo(188, 92); g.lineTo(182, 46); g.lineTo(152, 72); g.fill();
      g.fillStyle = "#f2a65a"; g.beginPath(); g.ellipse(120, 140, 104, 90, 0, 0, TAU); g.fill();
      g.fillStyle = "#e08a3e"; [[120, 64, 10], [100, 70, 7], [140, 70, 7]].forEach(([x, y, w]) => { g.fillRect(x - w / 2, y, w, 26); });
      g.fillStyle = "#fff"; g.beginPath(); g.ellipse(120, 176, 50, 38, 0, 0, TAU); g.fill();
      g.fillStyle = "#222"; [[80, 128], [160, 128]].forEach(([x, y]) => { g.beginPath(); g.ellipse(x, y, 11, 15, 0, 0, TAU); g.fill(); });
      g.fillStyle = "#fff"; [[84, 122], [164, 122]].forEach(([x, y]) => { g.beginPath(); g.arc(x, y, 4, 0, TAU); g.fill(); });
      g.fillStyle = "#e0607e"; g.beginPath(); g.moveTo(110, 158); g.lineTo(130, 158); g.lineTo(120, 170); g.fill();
      g.strokeStyle = "#222"; g.lineWidth = 3.5; g.lineCap = "round"; g.beginPath(); g.moveTo(120, 170); g.quadraticCurveTo(108, 192, 94, 180); g.moveTo(120, 170); g.quadraticCurveTo(132, 192, 146, 180); g.stroke();
      g.lineWidth = 2.2; for (const s of [-1, 1]) for (const dy of [-8, 2, 12]) { g.beginPath(); g.moveTo(120 + s * 58, 168 + dy / 2); g.lineTo(120 + s * 112, 166 + dy * 1.6); g.stroke(); }
    });
    add((g) => { // dog
      g.fillStyle = "#8a5a3c"; g.beginPath(); g.ellipse(42, 112, 32, 70, 0.3, 0, TAU); g.fill(); g.beginPath(); g.ellipse(198, 112, 32, 70, -0.3, 0, TAU); g.fill();
      g.fillStyle = "#e8c9a0"; g.beginPath(); g.ellipse(120, 124, 88, 98, 0, 0, TAU); g.fill();
      g.fillStyle = "#c9935f"; g.beginPath(); g.ellipse(84, 100, 26, 30, 0, 0, TAU); g.fill();
      g.fillStyle = "#fff7ea"; g.beginPath(); g.ellipse(120, 170, 54, 46, 0, 0, TAU); g.fill();
      g.fillStyle = "#222"; [[84, 104], [156, 104]].forEach(([x, y]) => { g.beginPath(); g.arc(x, y, 11, 0, TAU); g.fill(); });
      g.fillStyle = "#fff"; [[88, 100], [160, 100]].forEach(([x, y]) => { g.beginPath(); g.arc(x, y, 3.5, 0, TAU); g.fill(); });
      g.fillStyle = "#222"; g.beginPath(); g.ellipse(120, 148, 20, 14, 0, 0, TAU); g.fill();
      g.fillStyle = "#e0607e"; g.beginPath(); g.ellipse(120, 196, 15, 20, 0, 0, TAU); g.fill();
      g.strokeStyle = "#222"; g.lineWidth = 3.5; g.lineCap = "round"; g.beginPath(); g.moveTo(120, 162); g.lineTo(120, 178); g.moveTo(120, 178); g.quadraticCurveTo(104, 190, 94, 178); g.moveTo(120, 178); g.quadraticCurveTo(136, 190, 146, 178); g.stroke();
    });
    add((g) => { // gingerbread
      g.fillStyle = "#b9702f"; g.strokeStyle = "#b9702f"; g.lineCap = "round"; g.lineWidth = 40;
      g.beginPath(); g.arc(120, 62, 40, 0, TAU); g.fill();
      g.beginPath(); g.moveTo(120, 100); g.lineTo(120, 160); g.moveTo(58, 118); g.lineTo(182, 118); g.moveTo(112, 160); g.lineTo(84, 214); g.moveTo(128, 160); g.lineTo(156, 214); g.stroke();
      g.strokeStyle = "#fff"; g.lineWidth = 5; g.beginPath(); g.arc(120, 68, 16, 0.15 * Math.PI, 0.85 * Math.PI); g.stroke();
      [[52, 118], [188, 118], [80, 208], [160, 208]].forEach(([x, y]) => { g.beginPath(); g.moveTo(x - 9, y - 6); g.quadraticCurveTo(x, y + 6, x + 9, y - 6); g.stroke(); });
      g.fillStyle = "#fff"; [[106, 54], [134, 54]].forEach(([x, y]) => { g.beginPath(); g.arc(x, y, 5, 0, TAU); g.fill(); });
      g.fillStyle = "#d21f3c"; [[120, 116], [120, 140]].forEach(([x, y]) => { g.beginPath(); g.arc(x, y, 7, 0, TAU); g.fill(); });
    });
    add((g) => { // stocking
      g.fillStyle = "#d21f3c"; g.beginPath(); g.moveTo(84, 50); g.lineTo(150, 50); g.lineTo(150, 150);
      g.bezierCurveTo(150, 196, 120, 222, 78, 222); g.bezierCurveTo(40, 222, 34, 176, 70, 170); g.lineTo(84, 166); g.closePath(); g.fill();
      g.fillStyle = "#fff"; rr(g, 72, 26, 90, 40, 16); g.fill();
      g.fillStyle = "#1f8a56"; starPath(g, 116, 118, 5, 22, 9); g.fill();
      g.fillStyle = "#fff"; g.beginPath(); g.ellipse(58, 196, 22, 16, -0.4, 0, TAU); g.fill();
    }, true);
    add((g) => { // snowman
      g.fillStyle = "#fbfdff"; g.beginPath(); g.arc(120, 168, 58, 0, TAU); g.fill(); g.beginPath(); g.arc(120, 92, 42, 0, TAU); g.fill();
      g.fillStyle = "#1c2a33"; g.fillRect(84, 44, 72, 12); g.fillRect(96, 6, 48, 42); g.fillStyle = "#d21f3c"; g.fillRect(96, 36, 48, 9);
      g.fillStyle = "#1c2a33"; [[106, 86], [134, 86], [120, 150], [120, 172], [120, 194]].forEach(([x, y]) => { g.beginPath(); g.arc(x, y, 5, 0, TAU); g.fill(); });
      g.fillStyle = "#f08a24"; g.beginPath(); g.moveTo(120, 94); g.lineTo(150, 102); g.lineTo(120, 106); g.closePath(); g.fill();
      g.strokeStyle = "#1f8a56"; g.lineWidth = 14; g.lineCap = "round"; g.beginPath(); g.moveTo(84, 126); g.quadraticCurveTo(120, 140, 156, 126); g.stroke();
      g.beginPath(); g.moveTo(146, 130); g.lineTo(154, 166); g.stroke();
    }, true);
    return list;
  }
  const PACK = makePack();

  /* ---------------- 给照片戴帽子 ---------------- */

  function drawHat(kind, w) {
    if (kind === "santa") {
      const h = w * 0.86, c = cv(w, h), g = c.getContext("2d");
      const gr = g.createLinearGradient(0, 0, w, h); gr.addColorStop(0, "#ef3b4f"); gr.addColorStop(1, "#a8102a");
      g.fillStyle = gr; g.beginPath(); g.moveTo(w * 0.08, h * 0.8); g.quadraticCurveTo(w * 0.28, h * 0.02, w * 0.74, h * 0.1);
      g.quadraticCurveTo(w * 0.93, h * 0.16, w * 0.88, h * 0.42); g.lineTo(w * 0.8, h * 0.4); g.quadraticCurveTo(w * 0.78, h * 0.26, w * 0.64, h * 0.28);
      g.quadraticCurveTo(w * 0.86, h * 0.5, w * 0.92, h * 0.8); g.closePath(); g.fill();
      g.fillStyle = "#fff"; rr(g, 0, h * 0.66, w, h * 0.26, h * 0.13); g.fill();
      g.fillStyle = "rgba(0,0,0,.08)"; rr(g, 0, h * 0.82, w, h * 0.1, h * 0.05); g.fill();
      g.fillStyle = "#fff"; g.beginPath(); g.arc(w * 0.86, h * 0.42, w * 0.1, 0, TAU); g.fill();
      return c;
    }
    if (kind === "elf") {
      const h = w * 1.0, c = cv(w, h), g = c.getContext("2d");
      const gr = g.createLinearGradient(0, 0, w, 0); gr.addColorStop(0, "#2fae5f"); gr.addColorStop(1, "#16703a");
      g.fillStyle = gr; g.beginPath(); g.moveTo(w * 0.12, h * 0.8); g.quadraticCurveTo(w * 0.4, h * 0.42, w * 0.66, h * 0.06); g.quadraticCurveTo(w * 0.7, h * 0.46, w * 0.9, h * 0.8); g.closePath(); g.fill();
      g.fillStyle = "#d21f3c"; rr(g, w * 0.04, h * 0.72, w * 0.92, h * 0.2, h * 0.06); g.fill();
      g.fillStyle = "#fff"; for (let i = 0; i < 6; i++) { const x = w * (0.08 + i * 0.15); g.beginPath(); g.moveTo(x, h * 0.92); g.lineTo(x + w * 0.07, h * 0.75); g.lineTo(x + w * 0.14, h * 0.92); g.fill(); }
      g.fillStyle = "#f0c95c"; g.beginPath(); g.arc(w * 0.66, h * 0.07, w * 0.075, 0, TAU); g.fill();
      return c;
    }
    if (kind === "antlers") {
      const h = w * 0.5, c = cv(w, h), g = c.getContext("2d");
      g.strokeStyle = "#8a5a3c"; g.lineCap = "round"; g.lineJoin = "round"; g.lineWidth = w * 0.055;
      for (const s of [-1, 1]) {
        const x = (v) => w / 2 + s * v * w;
        g.beginPath(); g.moveTo(x(0.2), h); g.quadraticCurveTo(x(0.24), h * 0.45, x(0.42), h * 0.08); g.stroke();
        g.beginPath(); g.moveTo(x(0.25), h * 0.55); g.quadraticCurveTo(x(0.36), h * 0.5, x(0.46), h * 0.42); g.stroke();
        g.beginPath(); g.moveTo(x(0.3), h * 0.3); g.quadraticCurveTo(x(0.3), h * 0.12, x(0.26), h * 0.04); g.stroke();
      }
      g.fillStyle = "#1f8a56"; [[-0.07, 0.86], [0.07, 0.86]].forEach(([dx, y]) => { g.beginPath(); g.ellipse(w / 2 + dx * w, h * y, w * 0.06, w * 0.03, dx * 8, 0, TAU); g.fill(); });
      g.fillStyle = "#d21f3c"; g.beginPath(); g.arc(w / 2, h * 0.86, w * 0.03, 0, TAU); g.fill();
      return c;
    }
    const c = cv(w, w * 0.8); c.getContext("2d").drawImage(sprite("bow", "#d21f3c", O.colors.classic), 0, -w * 0.1, w, w); return c;
  }
  function topOf(img) {
    if (img.__top) return img.__top;
    const g = img.getContext("2d", { willReadFrequently: true }), W = img.width, H = img.height, d = g.getImageData(0, 0, W, H).data;
    let y0 = 0;
    find: for (let y = 0; y < H; y++) for (let x = 0; x < W; x += 2) if (d[(y * W + x) * 4 + 3] > 200) { y0 = y; break find; }
    let x0 = W, x1 = 0; const band = Math.min(H, y0 + Math.round(H * 0.2));
    for (let y = y0; y < band; y += 2) for (let x = 0; x < W; x += 2) if (d[(y * W + x) * 4 + 3] > 200) { if (x < x0) x0 = x; if (x > x1) x1 = x; }
    if (x1 <= x0) { x0 = W * 0.3; x1 = W * 0.7; }
    img.__top = { x: (x0 + x1) / 2, y: y0, w: x1 - x0 };
    return img.__top;
  }
  const HATS = ["santa", "antlers", "elf", "bow"];
  function dress(img, kind) {
    if (kind === "none" || img.noHat) return img;
    img.__dress = img.__dress || {};
    if (img.__dress[kind]) return img.__dress[kind];
    const t = topOf(img);
    const w = kind === "antlers" ? Math.max(t.w * 1.3, img.width * 0.75) : kind === "bow" ? img.width * 0.42 : clamp(t.w * 0.95, img.width * 0.42, img.width * 0.72);
    const hat = stickerize(drawHat(kind, w), 4);
    const sink = hat.height * (kind === "antlers" ? 0.28 : kind === "bow" ? 0.4 : 0.3);
    const tilt = kind === "santa" ? -0.14 : 0;
    const top = Math.max(0, hat.height - sink - t.y + 6);
    const out = cv(Math.max(img.width, hat.width + 20), img.height + top), g = out.getContext("2d");
    const ox = (out.width - img.width) / 2;
    g.drawImage(img, ox, top);
    g.save(); g.translate(ox + t.x, top + t.y + sink); g.rotate(tilt); g.drawImage(hat, -hat.width / 2, -hat.height); g.restore();
    img.__dress[kind] = out;
    return out;
  }

  /* ---------------- 树顶 ---------------- */

  function drawTopper(g, kind, p, time, alpha = 1) {
    if (alpha <= 0) return;
    g.save(); g.globalAlpha = alpha; g.translate(CX, TOP_Y);
    const pulse = 1 + Math.sin(time * 2.2) * 0.05;
    const halo = g.createRadialGradient(0, 0, 4, 0, 0, 120 * pulse); halo.addColorStop(0, rgba(p.light, 0.5)); halo.addColorStop(1, rgba(p.light, 0));
    g.fillStyle = halo; g.beginPath(); g.arc(0, 0, 120 * pulse, 0, TAU); g.fill();
    g.shadowColor = p.glow; g.shadowBlur = 26;
    if (kind === "north") {
      g.fillStyle = "#ffffff"; starPath(g, 0, 0, 4, 56 * pulse, 13); g.fill();
      g.shadowBlur = 0; g.strokeStyle = rgba(p.light, 0.8); g.lineWidth = 2.5; g.beginPath(); g.ellipse(0, 4, 50, 13, -0.18, 0, TAU); g.stroke();
    } else if (kind === "star") {
      const gr = g.createLinearGradient(0, -50, 0, 50); gr.addColorStop(0, "#fff6cf"); gr.addColorStop(1, "#e9b93c");
      g.fillStyle = gr; starPath(g, 0, 0, 5, 54 * pulse, 23); g.fill();
    } else if (kind === "burst") {
      g.shadowBlur = 0; g.rotate(time * 0.4);
      for (let i = 0; i < 16; i++) { g.rotate(TAU / 16); g.fillStyle = rgba(i % 2 ? p.light : p.c, 0.85); g.beginPath(); g.moveTo(-4, 0); g.lineTo(0, -(i % 2 ? 46 : 74) * pulse); g.lineTo(4, 0); g.fill(); }
      g.shadowBlur = 20; g.fillStyle = "#fff"; g.beginPath(); g.arc(0, 0, 14, 0, TAU); g.fill();
    } else if (kind === "flake") {
      g.strokeStyle = "#ffffff"; g.lineWidth = 5; g.lineCap = "round";
      for (let i = 0; i < 6; i++) { g.save(); g.rotate((i * Math.PI) / 3 + time * 0.3); g.beginPath(); g.moveTo(0, 0); g.lineTo(0, -50); g.moveTo(0, -30); g.lineTo(-12, -42); g.moveTo(0, -30); g.lineTo(12, -42); g.stroke(); g.restore(); }
    } else if (kind === "heart") {
      g.fillStyle = p.a === "#f0c95c" || p.a === "#f2c14e" ? "#d21f3c" : p.a; heartPath(g, 0, 0, 2.9 * pulse); g.fill();
    } else if (kind === "bow") {
      g.shadowBlur = 10; g.drawImage(sprite("bow", p.a, p), -64, -50, 128, 128);
    } else if (kind === "hat") {
      g.shadowBlur = 0; const hat = drawHat("santa", 120); g.rotate(-0.12); g.drawImage(hat, -60, -70);
    } else if (kind === "moon") {
      g.fillStyle = "#fff3c4"; g.beginPath(); g.arc(0, 0, 44, 0.25 * Math.PI, 1.75 * Math.PI); g.bezierCurveTo(4, -22, 4, 22, 31, 31); g.fill();
    }
    g.restore();
  }

  /* ---------------- 背景 ---------------- */

  function drawBack(g, kind, p) {
    const R = seeded(kind.length * 977 + 13);
    g.save();
    const sky = (top, mid, bot) => { const gr = g.createLinearGradient(0, 0, 0, VH); gr.addColorStop(0, top); gr.addColorStop(0.6, mid); gr.addColorStop(1, bot); g.fillStyle = gr; g.fillRect(0, 0, VW, VH); };
    const stars = (n, maxY) => { for (let i = 0; i < n; i++) { g.fillStyle = `rgba(255,255,255,${0.15 + R() * 0.5})`; g.beginPath(); g.arc(R() * VW, R() * maxY, R() * 1.6 + 0.4, 0, TAU); g.fill(); } };
    const beams = () => { for (let i = 0; i < 2; i++) { g.save(); g.translate(i ? VW : 0, 0); g.rotate(i ? 0.5 : -0.5); const b = g.createLinearGradient(0, 0, 0, 1100); b.addColorStop(0, rgba(p.glow, 0.13)); b.addColorStop(1, rgba(p.glow, 0)); g.fillStyle = b; g.fillRect(-110, 0, 220, 1100); g.restore(); } };
    if (kind === "night" || kind === "globe") {
      const gr = g.createRadialGradient(CX, 600, 60, CX, 640, 900); gr.addColorStop(0, shade(p.bg, 0.16)); gr.addColorStop(0.55, p.bg); gr.addColorStop(1, "#000");
      g.fillStyle = gr; g.fillRect(0, 0, VW, VH); beams(); stars(70, 700);
      if (kind === "globe") { // 玻璃球里面：淡蓝的空气和一小堆雪
        g.save(); g.beginPath(); g.arc(CX, 630, 330, 0, TAU); g.clip();
        const inner = g.createRadialGradient(CX, 560, 40, CX, 630, 330); inner.addColorStop(0, "rgba(160,200,255,.16)"); inner.addColorStop(1, "rgba(160,200,255,.04)");
        g.fillStyle = inner; g.fillRect(0, 0, VW, VH);
        g.fillStyle = "#eef4fb"; g.beginPath(); g.ellipse(CX, 960, 330, 60, 0, 0, TAU); g.fill(); g.restore();
      }
    } else if (kind === "dusk") {
      const gr = g.createLinearGradient(0, 0, 0, VH);
      gr.addColorStop(0, "#0a0f2e"); gr.addColorStop(0.5, "#2c2452"); gr.addColorStop(0.74, "#8a4f6b"); gr.addColorStop(0.82, "#d98a62"); gr.addColorStop(1, "#1a1f3a");
      g.fillStyle = gr; g.fillRect(0, 0, VW, VH); stars(60, 600);
      g.fillStyle = "#5f6c9c"; g.beginPath(); g.moveTo(0, 1090); g.quadraticCurveTo(180, 1010, 380, 1070); g.quadraticCurveTo(560, 1120, 720, 1040); g.lineTo(720, VH); g.lineTo(0, VH); g.fill();
      g.fillStyle = "#7e8bb8"; g.beginPath(); g.moveTo(0, 1150); g.quadraticCurveTo(260, 1080, 460, 1140); g.quadraticCurveTo(620, 1180, 720, 1130); g.lineTo(720, VH); g.lineTo(0, VH); g.fill();
    } else if (kind === "fireside") {
      sky("#140803", "#2e1206", "#120602");
      g.globalCompositeOperation = "lighter";
      for (let i = 0; i < 46; i++) {
        const x = R() * VW, y = R() * VH * 0.9, r = 18 + R() * 70, col = ["#ffb347", "#ff7a3c", "#ffd98a"][i % 3];
        const b = g.createRadialGradient(x, y, 0, x, y, r); b.addColorStop(0, rgba(col, 0.1 + R() * 0.12)); b.addColorStop(0.7, rgba(col, 0.06)); b.addColorStop(1, rgba(col, 0));
        g.fillStyle = b; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
      }
      g.globalCompositeOperation = "source-over";
    } else if (kind === "window") {
      sky("#3b2416", "#2a170d", "#1a0e07");
      g.fillStyle = "rgba(255,220,170,.035)"; for (let x = 0; x < VW; x += 46) g.fillRect(x, 0, 18, 1040);
      const wx0 = 120, wy0 = 150, ww = 480, wh = 600;
      const night = g.createLinearGradient(0, wy0, 0, wy0 + wh); night.addColorStop(0, "#0b1530"); night.addColorStop(1, "#28406e");
      g.fillStyle = night; g.fillRect(wx0, wy0, ww, wh);
      g.save(); g.beginPath(); g.rect(wx0, wy0, ww, wh); g.clip();
      g.fillStyle = "#fff6d8"; g.beginPath(); g.arc(wx0 + 370, wy0 + 110, 34, 0, TAU); g.fill();
      for (let i = 0; i < 80; i++) { g.fillStyle = `rgba(255,255,255,${0.35 + R() * 0.5})`; g.beginPath(); g.arc(wx0 + R() * ww, wy0 + R() * wh, R() * 2.4 + 0.6, 0, TAU); g.fill(); }
      g.fillStyle = "#e8eef8"; g.beginPath(); g.moveTo(wx0, wy0 + wh - 70); g.quadraticCurveTo(wx0 + ww * 0.4, wy0 + wh - 120, wx0 + ww, wy0 + wh - 60); g.lineTo(wx0 + ww, wy0 + wh); g.lineTo(wx0, wy0 + wh); g.fill();
      g.fillStyle = "#16233f"; for (let i = 0; i < 6; i++) { const x = wx0 + 30 + i * 80, h = 70 + R() * 70; g.beginPath(); g.moveTo(x, wy0 + wh - 80 - h); g.lineTo(x - 26, wy0 + wh - 70); g.lineTo(x + 26, wy0 + wh - 70); g.fill(); }
      g.restore();
      g.strokeStyle = "#6b4429"; g.lineWidth = 26; g.strokeRect(wx0, wy0, ww, wh);
      g.lineWidth = 12; g.beginPath(); g.moveTo(wx0 + ww / 2, wy0); g.lineTo(wx0 + ww / 2, wy0 + wh); g.moveTo(wx0, wy0 + wh * 0.45); g.lineTo(wx0 + ww, wy0 + wh * 0.45); g.stroke();
      g.fillStyle = "#7d5032"; g.fillRect(wx0 - 40, wy0 + wh + 10, ww + 80, 26);
      g.fillStyle = "#3d2414"; g.fillRect(0, 1040, VW, VH - 1040);
      g.strokeStyle = "rgba(0,0,0,.25)"; g.lineWidth = 2; for (let y = 1060; y < VH; y += 34) { g.beginPath(); g.moveTo(0, y); g.lineTo(VW, y); g.stroke(); }
      const lamp = g.createRadialGradient(CX, 640, 50, CX, 640, 640); lamp.addColorStop(0, "rgba(255,190,120,.16)"); lamp.addColorStop(1, "rgba(255,190,120,0)");
      g.fillStyle = lamp; g.fillRect(0, 0, VW, VH);
    } else if (kind === "city") {
      sky("#070a1f", "#1d1640", "#0a0a18");
      g.globalCompositeOperation = "lighter";
      for (let i = 0; i < 40; i++) {
        const x = R() * VW, y = 300 + R() * 600, r = 14 + R() * 40, col = ["#ffcf6e", "#ff6f91", "#7fb8ff", "#ffffff"][i % 4];
        const b = g.createRadialGradient(x, y, 0, x, y, r); b.addColorStop(0, rgba(col, 0.22)); b.addColorStop(1, rgba(col, 0)); g.fillStyle = b; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
      }
      g.globalCompositeOperation = "source-over";
      let x = -10;
      while (x < VW) {
        const w = 50 + R() * 70, h = 240 + R() * 380, top = 1080 - h;
        g.fillStyle = "#0a0d1e"; g.fillRect(x, top, w, h);
        for (let wy2 = top + 14; wy2 < 1060; wy2 += 20) for (let wx2 = x + 8; wx2 < x + w - 10; wx2 += 15) if (R() < 0.38) { g.fillStyle = R() < 0.8 ? "rgba(255,214,140,.75)" : "rgba(160,200,255,.7)"; g.fillRect(wx2, wy2, 7, 10); }
        x += w + 4;
      }
      stars(40, 300);
      g.fillStyle = "#0d1022"; g.fillRect(0, 1060, VW, VH - 1060);
    } else if (kind === "plaid") {
      g.fillStyle = shade(p.a === "#f0c95c" ? "#8a1c2c" : p.a, -0.45); g.fillRect(0, 0, VW, VH);
      const band = shade(p.tree, -0.2), thin = rgba(p.c, 0.5);
      for (let x = -40; x < VW; x += 180) { g.fillStyle = "rgba(0,0,0,.28)"; g.fillRect(x, 0, 78, VH); g.fillStyle = band; g.globalAlpha = 0.55; g.fillRect(x + 90, 0, 44, VH); g.globalAlpha = 1; g.fillStyle = thin; g.fillRect(x + 150, 0, 4, VH); }
      for (let y = -40; y < VH; y += 180) { g.fillStyle = "rgba(0,0,0,.28)"; g.fillRect(0, y, VW, 78); g.fillStyle = band; g.globalAlpha = 0.55; g.fillRect(0, y + 90, VW, 44); g.globalAlpha = 1; g.fillStyle = thin; g.fillRect(0, y + 150, VW, 4); }
      const v = g.createRadialGradient(CX, 640, 120, CX, 640, 820); v.addColorStop(0, "rgba(0,0,0,.42)"); v.addColorStop(1, "rgba(0,0,0,.8)"); g.fillStyle = v; g.fillRect(0, 0, VW, VH);
    } else if (kind === "aurora") {
      g.fillStyle = "#03060f"; g.fillRect(0, 0, VW, VH);
      g.globalCompositeOperation = "lighter";
      [["#27e0a3", 150, 260, 520, 210], ["#3aa0ff", 520, 380, 460, 230], ["#a06bff", 330, 170, 420, 170], ["#27e0a3", 600, 620, 380, 260]].forEach(([col, x, y, rx, ry]) => {
        g.save(); g.translate(x, y); g.scale(1, ry / rx); const b = g.createRadialGradient(0, 0, 0, 0, 0, rx); b.addColorStop(0, rgba(col, 0.3)); b.addColorStop(1, rgba(col, 0)); g.fillStyle = b; g.beginPath(); g.arc(0, 0, rx, 0, TAU); g.fill(); g.restore();
      });
      g.globalCompositeOperation = "source-over"; stars(70, 700);
    }
    const scrim = g.createLinearGradient(0, 1030, 0, VH); scrim.addColorStop(0, "rgba(0,0,0,0)"); scrim.addColorStop(1, "rgba(0,0,0,.5)");
    g.fillStyle = scrim; g.fillRect(0, 1030, VW, VH - 1030);
    g.restore();
  }

  // 雪景球的玻璃罩和底座，画在树前面
  function drawGlobeFront(g) {
    g.save();
    g.strokeStyle = "rgba(220,235,255,.5)"; g.lineWidth = 4; g.beginPath(); g.arc(CX, 630, 330, 0, TAU); g.stroke();
    g.strokeStyle = "rgba(255,255,255,.35)"; g.lineWidth = 14; g.lineCap = "round"; g.beginPath(); g.arc(CX, 630, 300, Math.PI * 1.08, Math.PI * 1.38); g.stroke();
    g.lineWidth = 6; g.beginPath(); g.arc(CX, 630, 300, Math.PI * 1.44, Math.PI * 1.5); g.stroke();
    const wood = g.createLinearGradient(0, 940, 0, 1060); wood.addColorStop(0, "#7a4a2a"); wood.addColorStop(1, "#3b2010");
    g.fillStyle = wood; g.beginPath(); g.moveTo(CX - 250, 940); g.lineTo(CX + 250, 940); g.lineTo(CX + 300, 1060); g.lineTo(CX - 300, 1060); g.closePath(); g.fill();
    const gold = g.createLinearGradient(CX - 260, 0, CX + 260, 0); gold.addColorStop(0, "#9c7a35"); gold.addColorStop(0.5, "#f3d98a"); gold.addColorStop(1, "#9c7a35");
    g.fillStyle = gold; g.fillRect(CX - 262, 984, 524, 14);
    g.restore();
  }

  /* ---------------- 树身 ---------------- */

  const radiusAt = (h) => Math.pow(1 - h, 0.9) + 0.03;
  function drawEvergreen(g, p) {
    g.save();
    g.fillStyle = "#5a3a1f"; g.fillRect(CX - 20, BASE_Y - 30, 40, 62);
    const tiers = 7;
    for (let i = 0; i < tiers; i++) {
      const hb = i / (tiers + 0.6), ht = Math.min(1, hb + 0.34);
      const yb = BASE_Y - hb * TREE_H, yt = BASE_Y - ht * TREE_H, w = RB * radiusAt(hb) * 1.1 + 14;
      const gr = g.createLinearGradient(CX - w, 0, CX + w, 0);
      gr.addColorStop(0, shade(p.tree, -0.45)); gr.addColorStop(0.42, p.tree); gr.addColorStop(0.68, p.treeHi); gr.addColorStop(1, shade(p.tree, -0.3));
      g.fillStyle = gr; g.beginPath(); g.moveTo(CX, yt);
      g.quadraticCurveTo(CX + w * 0.35, yt + (yb - yt) * 0.55, CX + w, yb);
      const lobes = 7;
      for (let k = 0; k < lobes; k++) { const x0 = CX + w - (k * 2 * w) / lobes, x1 = CX + w - ((k + 1) * 2 * w) / lobes; g.quadraticCurveTo((x0 + x1) / 2, yb + 30 * (1 - Math.abs((k + 0.5) / lobes - 0.5)) + 14, x1, yb); }
      g.quadraticCurveTo(CX - w * 0.35, yt + (yb - yt) * 0.55, CX, yt); g.fill();
      g.strokeStyle = "rgba(255,255,255,.1)"; g.lineWidth = 2; g.stroke();
    }
    g.restore();
  }
  function drawTower(g, p, rot) {
    const levels = 6, cols = [p.a, p.b, p.c];
    g.save();
    for (let i = 0; i < levels; i++) {
      const h0 = (i / levels) * 0.9, h1 = ((i + 1) / levels) * 0.9;
      const yb = BASE_Y - h0 * TREE_H, yt = BASE_Y - h1 * TREE_H + 8, w = RB * radiusAt((h0 + h1) / 2) * 1.55, col = cols[i % 3];
      const gr = g.createLinearGradient(CX - w / 2, 0, CX + w / 2, 0); gr.addColorStop(0, shade(col, -0.35)); gr.addColorStop(0.55, col); gr.addColorStop(1, shade(col, -0.45));
      g.fillStyle = gr; g.fillRect(CX - w / 2, yt, w, yb - yt);
      g.fillStyle = shade(col, 0.3); g.fillRect(CX - w / 2 - 8, yt - 4, w + 16, 16);
      const rib = col === p.c ? p.a : p.c, rx = CX + Math.sin(rot + i * 1.3) * w * 0.32;
      g.fillStyle = rib; g.fillRect(rx - 9, yt - 4, 18, yb - yt + 4); g.fillRect(CX - w / 2, (yt + yb) / 2 - 7, w, 14);
      g.fillStyle = "rgba(255,255,255,.12)"; g.fillRect(CX - w / 2, yt + 12, w, 4);
    }
    g.restore();
  }

  /* ---------------- 树上的东西 ---------------- */

  let items = [], lights = [], points = [], ribbon = [], beads = [], rings = [], presents = [];

  function mk(kind, img, theta, h, rf, size) {
    const a = Math.random() * TAU;
    return { kind, img, theta, h, rf, size, ph: Math.random() * TAU, sx: Math.cos(a) * rnd(0.5, 1), sy: Math.sin(a) * rnd(0.5, 1) - 0.2, sr: rnd(-2.4, 2.4),
      pop: 0, popV: 0, dx: 0, dy: 0, drag: false, X: 0, Y: 0, Z: 0, S: 1, R: 0, V: 1, ring: null };
  }

  function build() {
    const p = pal();
    const photos = state.stickers.length ? state.stickers : PACK;
    const kinds = state.ornaments.slice();
    const cols = [p.a, p.b, p.c];
    const dens = { light: 0.72, full: 1, packed: 1.3 }[state.density];
    items = []; lights = []; points = []; ribbon = []; beads = []; rings = []; presents = [];
    let pi = 0, oi = 0;
    const photo = (theta, h, rf, size) => {
      const idx = pi++, base = photos[idx % photos.length];
      const hat = state.hat === "mix" ? HATS[(Math.floor(idx / photos.length) + idx) % HATS.length] : state.hat;
      return items.push(mk("photo", dress(base, hat), theta, h, rf, size)) - 1;
    };
    const orn = (theta, h, rf, size) => { if (!kinds.length) return -1; const k = kinds[oi % kinds.length]; items.push(mk("orn", sprite(k, cols[(oi * 5 + (oi >> 2)) % 3], p), theta, h, rf, size)); oi++; return items.length - 1; };
    const s = state.style;

    if (s === "tiers") {
      for (let i = 0; i < 8; i++) {
        const h = 0.04 + i * 0.112, size = 126 - i * 10, rpx = RB * radiusAt(h);
        const n = Math.max(3, Math.round(((TAU * rpx) / (size * 0.78)) * dens));
        for (let j = 0; j < n; j++) photo((j / n) * TAU + i * 0.41, h, 1, size);
        const m = Math.max(3, Math.round(n * 0.55));
        for (let j = 0; j < m; j++) orn((j / m) * TAU + i * 0.9 + 0.3, h + 0.058, 1.1, rnd(30, 46));
      }
    } else if (s === "spiral") {
      const N = Math.round(112 * dens), turns = 6.5;
      for (let i = 0; i < N; i++) { const t = i / N, h = 0.03 + t * 0.86, theta = t * turns * TAU; if (i % 3 !== 2) photo(theta, h, 1.02, 116 - 60 * t); else orn(theta, h + 0.012, 1.06, rnd(34, 50)); }
      for (let i = 0; i < 260; i++) { const t = i / 260; ribbon.push({ theta: t * turns * TAU - 0.12, h: t * 0.9, t }); }
    } else if (s === "evergreen") {
      for (let i = 0; i < 7; i++) {
        const h = 0.07 + i * 0.118, n = Math.max(3, Math.round((9 - i) * dens)), size = 92 - i * 7;
        for (let j = 0; j < n; j++) photo((j / n) * TAU + i * 0.7, h, 0.96, size);
        for (let j = 0; j < n + 1; j++) orn(((j + 0.5) / (n + 1)) * TAU + i * 0.33, h + 0.055, 0.99, rnd(32, 46));
      }
    } else if (s === "sparkle") {
      const R = seeded(42);
      for (let i = 0; i < 1500; i++) { const h = Math.pow(R(), 1.35) * 0.97; points.push({ theta: R() * TAU, h, rf: 0.35 + R() * 0.7, col: i % 5 === 0 ? p.light : cols[i % 3], tw: R() * TAU, r: 1.4 + R() * 2.6 }); }
      for (let i = 0; i < 6; i++) {
        const h = 0.06 + i * 0.14, n = Math.max(3, Math.round((10 - i * 1.3) * dens)), size = 104 - i * 9;
        for (let j = 0; j < n; j++) photo((j / n) * TAU + i * 0.8, h, 1.04, size);
        for (let j = 0; j < n; j++) orn(((j + 0.5) / n) * TAU + i * 0.5, h + 0.07, 1.06, rnd(30, 44));
      }
    } else if (s === "lights") { // 两条灯带绕着转（思路来自 anvaka/atree）
      const turns = 7;
      for (let k = 0; k < 2; k++) for (let i = 0; i < 260; i++) { const t = i / 260; points.push({ theta: t * turns * TAU + k * Math.PI, h: t * 0.95, rf: 1.02, col: k ? p.a : p.light, tw: t * 30, r: 3.2 - t * 1.4, helix: true }); }
      const N = Math.round(34 * dens);
      for (let i = 0; i < N; i++) { const t = (i + 0.5) / N; photo(t * turns * TAU + (i % 2) * Math.PI, t * 0.92, 1.08, 108 - 54 * t); if (i % 2) orn(t * turns * TAU + Math.PI * 0.5, t * 0.92, 1.1, rnd(30, 42)); }
    } else if (s === "wire") { // 金色圆环，照片用细线吊在环下面
      const hs = [0.06, 0.2, 0.34, 0.48, 0.62, 0.76, 0.88];
      hs.forEach((hr, i) => {
        rings.push(hr);
        const n = Math.max(3, Math.round((11 - i * 1.3) * dens)), size = 100 - i * 9;
        for (let j = 0; j < n; j++) { const at = photo((j / n) * TAU + i * 0.5, hr - 0.06, 1.04, size); items[at].ring = hr; }
        for (let j = 0; j < n; j++) { const at = orn(((j + 0.5) / n) * TAU + i * 0.5, hr - 0.025, 1.04, rnd(28, 40)); if (at >= 0) items[at].ring = hr; }
      });
    } else if (s === "tower") {
      for (let i = 0; i < 6; i++) {
        const h = 0.04 + i * 0.15, n = Math.max(3, Math.round((9 - i) * dens)), size = 96 - i * 8, m = Math.ceil(n / 2);
        for (let j = 0; j < n; j++) photo((j / n) * TAU + i * 0.6, h + 0.05, 1.12, size);
        for (let j = 0; j < m; j++) orn(((j + 0.5) / m) * TAU + i, h + 0.1, 1.14, rnd(30, 42));
      }
    }
    if (s !== "lights") {
      const solid = s === "evergreen" || s === "tower";
      const bulbs = s === "evergreen" ? 150 : 110;
      for (let i = 0; i < bulbs; i++) { const t = i / bulbs; lights.push({ theta: t * 7 * TAU + 1, h: 0.02 + t * 0.93, rf: solid ? 1.0 : 1.04, tw: Math.random() * TAU, col: i % 4 === 0 ? p.a : i % 4 === 2 ? p.c : p.light }); }
    }
    if (has("extras", "garland")) for (let i = 0; i < 320; i++) { const t = i / 320; beads.push({ theta: -t * 4.5 * TAU, h: 0.03 + t * 0.85, t, i }); }
    if (has("extras", "presents")) {
      const R = seeded(7), spots = [[-250, 22, 108], [-150, 34, 92], [-60, 40, 78], [190, 28, 104], [270, 18, 86], [90, 42, 82], [-310, 34, 70]];
      spots.forEach(([dx, dy, size], i) => presents.push({ x: CX + dx, y: BASE_Y + dy, size: size * (0.9 + R() * 0.2), img: sprite("gift", cols[i % 3], p) }));
      presents.sort((a, b) => a.y - b.y);
    }
  }

  /* ---------------- 动作 ---------------- */

  const fx = { rot: 0.4, vel: 0.42, spin: true, speed: 0.42, shake: 0, wave: 0, scatter: 0, scatterT: -1, zoom: null, zoomAmt: 0, grow: 1, growDir: "up", text: 1 };
  let sparks = [], fw = [], rockets = [], wx = [], time = 0;

  function makeWeather() {
    wx = [];
    const n = { snow: 90, confetti: 70, hearts: 34, gold: 70, sparkle: 60, clear: 0 }[state.weather] || 0;
    const p = pal(), cols = [p.a, p.b, p.c, p.light];
    for (let i = 0; i < n; i++) wx.push({ x: Math.random() * VW, y: Math.random() * VH, r: rnd(1.2, 3.6), vy: rnd(26, 70), ph: Math.random() * TAU, rot: Math.random() * TAU, vr: rnd(-3, 3), col: cols[i % 4] });
  }

  function burst(x, y, n = 16, list = sparks, speed = 1) {
    const p = pal();
    for (let i = 0; i < n; i++) { const a = Math.random() * TAU, v = rnd(90, 320) * speed; list.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 60, life: rnd(0.6, 1.1), age: 0, col: [p.a, p.c, p.light, p.b][i % 4], r: rnd(1.5, 3.6), g: 420 }); }
  }
  function firework(x, y) {
    const p = pal(), col = [p.a, p.c, p.light, "#ffffff"][Math.floor(Math.random() * 4)];
    for (let i = 0; i < 70; i++) { const a = (i / 70) * TAU, v = rnd(200, 300); fw.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: rnd(1.1, 1.6), age: 0, col, r: rnd(1.8, 3), g: 110, trail: true }); }
  }

  const MOVES = {
    recolor() { const keys = Object.keys(O.colors); setOption("colors", keys[(keys.indexOf(state.colors) + 1) % keys.length]); if (!show.on) toast(pal().name); },
    spin() { fx.spin = !fx.spin; syncMoves(); },
    shake() { fx.shake = 1; },
    wave() { fx.wave = 1; },
    scatter() { if (fx.scatterT < 0) fx.scatterT = 0; },
  };

  /* ---------------- 视频节目单：开头 → 正片 → 结尾 ---------------- */

  const show = { on: false, t: 0, iD: 0, oD: 0, total: 0, cues: [], next: 0, grow: null, done: null, fwFired: 0, trail: [], giftBurst: false };

  function startShow(done) {
    const total = +state.length;
    let iD = state.intro === "none" ? 0 : 2.4, oD = state.outro === "none" ? 0 : 2.8;
    const k = Math.min(1, (total - 2.4) / Math.max(0.01, iD + oD)); iD *= k; oD *= k;
    Object.assign(show, { on: true, t: 0, iD, oD, total, cues: [], next: 0, done, fwFired: 0, trail: [], giftBurst: false });
    Object.assign(fx, { scatter: 0, scatterT: -1, wave: 0, shake: 0, zoom: null, spin: true, text: 1 });
    fx.speed = state.motion === "calm" ? 0.32 : 0.5; fx.vel = fx.speed; syncMoves();
    sparks = []; fw = []; rockets = [];
    const gr = { countdown: [1.65, 2.75, "up"], gift: [0.85, 2.0, "up"], stardrop: [1.0, 2.3, "down"] }[state.intro];
    show.grow = gr && iD > 0 ? { a: gr[0] * (iD / 2.4), b: gr[1] * (iD / 2.4) } : null;
    fx.growDir = gr ? gr[2] : "up"; fx.grow = show.grow ? 0 : 1;
    const m0 = iD, mD = total - iD - oD, cue = (at, fn) => show.cues.push({ at, fn });
    if (state.motion === "party") {
      const seq = ["wave", "shake", "recolor"];
      let i = 0; for (let t = m0 + 0.3; t < m0 + mD - (mD > 4 ? 2.4 : 0.6); t += 1.1) cue(t, MOVES[seq[i++ % seq.length]]);
      for (let t = m0 + 0.6; t < m0 + mD; t += 1.4) cue(t, () => burst(CX + rnd(-200, 200), rnd(400, 900), 24));
    } else if (state.motion === "calm") {
      cue(m0 + mD * 0.35, MOVES.wave);
    } else {
      cue(m0 + mD * 0.12, MOVES.wave); cue(m0 + mD * 0.42, MOVES.shake);
    }
    if (state.motion !== "calm" && mD >= 3.6) cue(m0 + mD - 2.3, MOVES.scatter);
    show.cues.sort((a, b) => a.at - b.at);
  }
  function endShow() {
    show.on = false; fx.grow = 1; fx.text = 1; fx.speed = 0.42;
    const cb = show.done; show.done = null; if (cb) cb();
  }

  function update(dt) {
    time += dt;
    if (show.on) {
      show.t += dt;
      while (show.next < show.cues.length && show.cues[show.next].at <= show.t) show.cues[show.next++].fn();
      if (show.grow) fx.grow = easeInOut(clamp((show.t - show.grow.a) / (show.grow.b - show.grow.a)));
      const ot = show.t - (show.total - show.oD);
      if (show.oD && ot >= 0 && state.outro === "fireworks") {
        const at = [0.02, 0.28, 0.52, 0.7];
        while (show.fwFired < at.length && ot >= at[show.fwFired] * show.oD) { const i = show.fwFired++; rockets.push({ x: [200, 520, 360, 140][i], ty: [330, 300, 220, 420][i], y: VH + 10, t: 0 }); }
      }
      if (show.t >= show.total) endShow();
    }
    const target = fx.spin ? fx.speed : 0;
    fx.vel += (target - fx.vel) * Math.min(1, dt * 1.6);
    if (!pointer.rotating) fx.rot += fx.vel * dt;
    fx.shake = Math.max(0, fx.shake - dt / 1.5);
    fx.wave = Math.max(0, fx.wave - dt / 3.2);
    if (fx.scatterT >= 0) {
      fx.scatterT += dt; const t = fx.scatterT;
      if (t < 0.45) fx.scatter = 1 - Math.pow(1 - t / 0.45, 3);
      else if (t < 1.1) fx.scatter = 1;
      else if (t < 2.1) { const u = (t - 1.1) / 1.0; fx.scatter = Math.pow(1 - u, 3) - Math.sin(u * Math.PI) * 0.06; }
      else { fx.scatter = 0; fx.scatterT = -1; }
    }
    fx.zoomAmt += ((fx.zoom ? 1 : 0) - fx.zoomAmt) * Math.min(1, dt * 12);
    for (const it of items) { it.popV += (-190 * it.pop - 13 * it.popV) * dt; it.pop += it.popV * dt; if (!it.drag) { it.dx *= Math.pow(0.0006, dt); it.dy *= Math.pow(0.0006, dt); } }
    for (const list of [sparks, fw]) for (const sp of list) { sp.age += dt; sp.x += sp.vx * dt; sp.y += sp.vy * dt; sp.vy += sp.g * dt; if (sp.trail) { sp.vx *= 0.985; sp.vy *= 0.985; } }
    sparks = sparks.filter((sp) => sp.age < sp.life); fw = fw.filter((sp) => sp.age < sp.life);
    for (const r of rockets) { r.t += dt; r.y = VH + 10 - (VH + 10 - r.ty) * easeOut(clamp(r.t / 0.6)); if (r.t >= 0.6 && !r.boom) { r.boom = true; firework(r.x, r.ty); } }
    rockets = rockets.filter((r) => !r.boom);
    const w = state.weather;
    if (w !== "sparkle") for (const f of wx) {
      const up = w === "hearts" ? -0.6 : 1;
      f.y += f.vy * dt * up; f.x += Math.sin(time * 0.8 + f.ph) * 14 * dt; f.rot += f.vr * dt;
      if (f.y > VH + 10) { f.y = -10; f.x = Math.random() * VW; }
      if (f.y < -10) { f.y = VH + 10; f.x = Math.random() * VW; }
    }
  }

  /* ---------------- 画一帧 ---------------- */

  const view = () => (state.backdrop === "globe" ? { k: 0.78, oy: 640 } : { k: 1, oy: 640 });
  const toScreen = (x, y) => { const v = view(); return { x: CX + (x - CX) * v.k, y: v.oy + (y - v.oy) * v.k }; };
  const toTree = (x, y) => { const v = view(); return { x: CX + (x - CX) / v.k, y: v.oy + (y - v.oy) / v.k }; };

  const backCache = { key: "", canvas: null };
  function backFor(scale) {
    const key = `${state.backdrop}|${state.colors}|${scale}`;
    if (backCache.key !== key) {
      const c = cv(VW * scale, VH * scale), g = c.getContext("2d");
      g.scale(scale, scale); drawBack(g, state.backdrop, pal());
      backCache.key = key; backCache.canvas = c;
      const px = (y) => { const d = g.getImageData(8, y, 1, 1).data; return `rgb(${d[0]},${d[1]},${d[2]})`; };
      const stage = scene.parentElement; if (stage) stage.style.background = `linear-gradient(${px(2)} 0 12%, ${px(c.height - 3)} 88% 100%)`;
    }
    return backCache.canvas;
  }

  function project(theta, h, rf) {
    const ang = theta + fx.rot, z = Math.cos(ang), r = RB * rf * radiusAt(h);
    return { x: CX + r * Math.sin(ang), y: BASE_Y - h * TREE_H + r * TILT * z, z };
  }
  const vis = (h) => { if (fx.grow >= 1) return 1; const v = fx.growDir === "up" ? h : 1 - h; return clamp((fx.grow * 1.18 - v) / 0.18); };

  let post = null;
  function render(g, scale, useCache = true) {
    const p = pal(), s = state.style, solid = s === "evergreen" || s === "tower";
    if (useCache) { g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(backFor(scale), 0, 0); }
    g.setTransform(scale, 0, 0, scale, 0, 0);
    if (!useCache) drawBack(g, state.backdrop, p);

    // 树这一层（雪景球时整体缩小）
    const v = view();
    g.save(); g.translate(CX, v.oy); g.scale(v.k, v.k); g.translate(-CX, -v.oy);
    if (has("extras", "glow")) {
      const gy = BASE_Y - TREE_H * 0.42, gl = g.createRadialGradient(CX, gy, 20, CX, gy, 420);
      gl.addColorStop(0, rgba(p.glow, 0.2 * fx.grow)); gl.addColorStop(1, rgba(p.glow, 0)); g.fillStyle = gl; g.fillRect(CX - 420, gy - 420, 840, 840);
    }
    const fy = BASE_Y + 16;
    g.strokeStyle = rgba(p.light, 0.26); g.lineWidth = 1.6;
    [1.08, 1.3].forEach((kk) => { g.beginPath(); g.ellipse(CX, fy, RB * kk, RB * kk * TILT, 0, 0, TAU); g.stroke(); });
    const fl = g.createRadialGradient(CX, fy, 10, CX, fy, 360); fl.addColorStop(0, rgba(p.glow, 0.24)); fl.addColorStop(1, rgba(p.glow, 0));
    g.save(); g.translate(CX, fy); g.scale(1, 0.24); g.translate(-CX, -fy); g.fillStyle = fl; g.beginPath(); g.arc(CX, fy, 360, 0, TAU); g.fill(); g.restore();

    for (const it of items) {
      const pr = project(it.theta, it.h, it.rf);
      let x = pr.x, y = pr.y;
      const wv = Math.sin(time * 5.2 - it.h * 9);
      y += wv * 24 * fx.wave; x += Math.sin(time * 38 + it.ph) * 7 * fx.shake;
      x += it.sx * fx.scatter * 560 + it.dx; y += it.sy * fx.scatter * 620 + it.dy;
      it.X = x; it.Y = y; it.Z = pr.z;
      it.V = Math.max(0, easeBack(vis(it.h)));
      it.S = (0.76 + 0.24 * pr.z) * (1 + it.pop * 0.5) * (1 + fx.wave * 0.06 * wv) * it.V;
      it.R = Math.sin(time * 1.3 + it.ph) * 0.06 + Math.sin(time * 30 + it.ph) * 0.34 * fx.shake + it.sr * fx.scatter + it.pop * 0.25;
    }
    const order = items.slice().sort((a, b) => a.Z - b.Z);

    const dot = (pt, r, col, alpha) => { if (alpha <= 0.01) return; g.globalAlpha = alpha; g.fillStyle = col; g.beginPath(); g.arc(pt.x, pt.y, r, 0, TAU); g.fill(); };
    const drawPoints = (front) => {
      for (const pt of points) {
        const pr = project(pt.theta, pt.h, pt.rf); if (pr.z >= 0 !== front) continue;
        const tw = pt.helix ? 0.35 + 0.65 * Math.pow(0.5 + 0.5 * Math.sin(time * 4 - pt.tw), 2) : 0.55 + 0.45 * Math.sin(time * 3 + pt.tw);
        const a = (front ? 0.95 : 0.35) * tw * vis(pt.h);
        if (pt.helix) dot(pr, pt.r * 3, rgba(pt.col, 0.18), a);
        dot(pr, pt.r * (0.8 + 0.3 * pr.z), pt.col, a);
      }
      g.globalAlpha = 1;
    };
    const drawStrand = (list, front, rf, draw) => {
      for (let i = 1; i < list.length; i++) {
        const a = project(list[i - 1].theta, list[i - 1].h, rf), b = project(list[i].theta, list[i].h, rf);
        if (a.z >= 0 !== front) continue; const vv = vis(list[i].h); if (vv <= 0) continue;
        draw(a, b, list[i], vv);
      }
      g.globalAlpha = 1;
    };
    const drawRibbon = (front) => drawStrand(ribbon, front, 1.0, (a, b, pt, vv) => {
      g.lineCap = "round"; g.globalAlpha = (front ? 0.95 : 0.3) * vv; g.strokeStyle = front ? p.a : shade(p.a, -0.4); g.lineWidth = (front ? 15 : 9) * (1 - pt.t * 0.6);
      g.beginPath(); g.moveTo(a.x, a.y + 26); g.lineTo(b.x, b.y + 26); g.stroke();
      if (front) { g.globalAlpha = 0.5 * vv; g.strokeStyle = shade(p.a, 0.5); g.lineWidth = 2.5; g.beginPath(); g.moveTo(a.x, a.y + 22); g.lineTo(b.x, b.y + 22); g.stroke(); }
    });
    const drawBeads = (front) => drawStrand(beads, front, 1.05, (a, b, pt, vv) => { if (pt.i % 2) return; dot(b, front ? 3.4 : 2.2, front ? p.c : shade(p.c, -0.4), (front ? 1 : 0.4) * vv); });
    const drawRings = (front) => {
      for (const hr of rings) {
        const yc = BASE_Y - hr * TREE_H, r = RB * 1.04 * radiusAt(hr), a = vis(hr); if (a <= 0) continue;
        const gr = g.createLinearGradient(CX - r, 0, CX + r, 0); gr.addColorStop(0, shade(p.pole, -0.4)); gr.addColorStop(0.5, shade(p.pole, 0.4)); gr.addColorStop(1, shade(p.pole, -0.4));
        g.globalAlpha = (front ? 1 : 0.45) * a; g.strokeStyle = gr; g.lineWidth = front ? 3.5 : 2.5;
        g.beginPath(); g.ellipse(CX, yc, r, r * TILT, 0, front ? 0 : Math.PI, front ? Math.PI : TAU); g.stroke();
      }
      g.globalAlpha = 1;
    };
    const drawLights = (front) => {
      for (const l of lights) {
        const pr = project(l.theta, l.h, l.rf); if (pr.z >= 0 !== front) continue; if (!front && solid) continue;
        const tw = 0.5 + 0.5 * Math.sin(time * 4 + l.tw), a = (front ? 1 : 0.4) * (0.45 + 0.55 * tw) * vis(l.h);
        dot(pr, 7.5, rgba(l.col, 0.22), a); dot(pr, 2.6, l.col, a);
      }
      g.globalAlpha = 1;
    };
    const drawItem = (it) => {
      if (it === fx.zoom || it.V <= 0.01) return;
      const img = it.img, k = (it.size * it.S) / Math.max(img.width, img.height), w = img.width * k, h = img.height * k;
      const alpha = it.Z < 0 ? 0.4 + 0.5 * (it.Z + 1) : 1;
      if (it.ring != null && fx.scatter < 0.05 && !it.drag) {
        const top = project(it.theta, it.ring, 1.04);
        g.globalAlpha = alpha * 0.7 * clamp(it.V); g.strokeStyle = rgba(p.light, 0.75); g.lineWidth = 1.2;
        g.beginPath(); g.moveTo(top.x, top.y); g.lineTo(it.X, it.Y - h / 2 + 4); g.stroke();
      }
      g.save(); g.translate(it.X, it.Y); g.rotate(it.R); g.globalAlpha = alpha;
      g.drawImage(img, -w / 2, -h / 2, w, h); g.restore();
    };
    const clipGrow = () => {
      if (fx.grow >= 1) return false;
      g.save(); g.beginPath();
      const reach = fx.grow * 1.18 * TREE_H;
      if (fx.growDir === "up") g.rect(0, BASE_Y - reach, VW, VH); else g.rect(0, 0, VW, TOP_Y + reach + 40);
      g.clip(); return true;
    };

    drawPoints(false); if (ribbon.length) drawRibbon(false); if (beads.length) drawBeads(false); drawRings(false); drawLights(false);
    for (const it of order) if (it.Z < 0 && !(solid && it.Z < -0.12 && fx.scatter < 0.05 && !it.drag)) drawItem(it);
    g.globalAlpha = 1;
    const clipped = clipGrow();
    if (s === "evergreen") drawEvergreen(g, p);
    else if (s === "tower") drawTower(g, p, fx.rot);
    else {
      const pole = g.createLinearGradient(CX - 9, 0, CX + 9, 0);
      pole.addColorStop(0, shade(p.pole, -0.45)); pole.addColorStop(0.5, shade(p.pole, 0.25)); pole.addColorStop(1, shade(p.pole, -0.35));
      g.fillStyle = pole; g.beginPath(); g.moveTo(CX - 3, TOP_Y + 38); g.lineTo(CX + 3, TOP_Y + 38); g.lineTo(CX + 11, BASE_Y + 14); g.lineTo(CX - 11, BASE_Y + 14); g.closePath(); g.fill();
    }
    if (clipped) g.restore();
    drawPoints(true); if (ribbon.length) drawRibbon(true); drawRings(true); if (beads.length) drawBeads(true);
    for (const it of order) if (it.Z >= 0) drawItem(it);
    g.globalAlpha = 1;
    drawLights(true);
    const ta = fx.grow >= 1 ? 1 : fx.growDir === "up" ? clamp((fx.grow - 0.8) / 0.2) : clamp(fx.grow / 0.15);
    drawTopper(g, state.topper, p, time, ta);
    for (const pr of presents) { const k = pr.size / 128; g.globalAlpha = clamp(fx.grow * 3); g.drawImage(pr.img, pr.x - pr.size / 2, pr.y - pr.size * 0.85, 128 * k, 128 * k); }
    g.globalAlpha = 1;
    for (const sp of sparks) { g.globalAlpha = 1 - sp.age / sp.life; g.fillStyle = sp.col; g.beginPath(); g.arc(sp.x, sp.y, sp.r, 0, TAU); g.fill(); }
    g.globalAlpha = 1;
    g.restore();

    if (state.backdrop === "globe") drawGlobeFront(g);
    drawWeather(g, p);
    drawText(g, p);
    for (const r of rockets) { g.fillStyle = "#fff"; g.globalAlpha = 0.9; g.beginPath(); g.arc(r.x, r.y, 3, 0, TAU); g.fill(); g.fillStyle = rgba(p.light, 0.4); g.fillRect(r.x - 1.5, r.y, 3, 40); }
    for (const sp of fw) { const a = 1 - sp.age / sp.life; g.globalAlpha = a; g.fillStyle = sp.col; g.beginPath(); g.arc(sp.x, sp.y, sp.r, 0, TAU); g.fill(); g.globalAlpha = a * 0.35; g.beginPath(); g.arc(sp.x - sp.vx * 0.03, sp.y - sp.vy * 0.03, sp.r * 0.7, 0, TAU); g.fill(); }
    g.globalAlpha = 1;
    if (show.on) drawShow(g, scale, p);

    if (fx.zoom && fx.zoomAmt > 0.01) {
      const it = fx.zoom, a = fx.zoomAmt, img = it.img, at = toScreen(it.X, it.Y), vk = view().k;
      g.fillStyle = `rgba(0,0,0,${0.6 * a})`; g.fillRect(0, 0, VW, VH);
      const big = 470 / Math.max(img.width, img.height), small = (it.size * it.S * vk) / Math.max(img.width, img.height), k = small + (big - small) * a;
      const x = at.x + (CX - at.x) * a, y = at.y + (600 - at.y) * a;
      g.save(); g.translate(x, y); g.rotate(it.R * (1 - a)); g.drawImage(img, (-img.width * k) / 2, (-img.height * k) / 2, img.width * k, img.height * k); g.restore();
    }
  }

  function drawWeather(g, p) {
    const w = state.weather;
    for (const f of wx) {
      if (w === "snow") { g.globalAlpha = 0.25 + (f.r / 3.6) * 0.6; g.fillStyle = "#fff"; g.beginPath(); g.arc(f.x, f.y, f.r, 0, TAU); g.fill(); }
      else if (w === "confetti") { g.save(); g.translate(f.x, f.y); g.rotate(f.rot); g.scale(1, Math.sin(f.rot * 2)); g.globalAlpha = 0.9; g.fillStyle = f.col; g.fillRect(-f.r * 1.6, -f.r, f.r * 3.2, f.r * 2); g.restore(); }
      else if (w === "hearts") { g.globalAlpha = 0.55; g.fillStyle = f.col === p.b ? p.a : f.col; heartPath(g, f.x, f.y, f.r * 0.45); g.fill(); }
      else if (w === "gold") { g.save(); g.translate(f.x, f.y); g.rotate(f.rot); g.globalAlpha = 0.5 + 0.5 * Math.abs(Math.sin(f.rot * 1.7)); g.fillStyle = "#f3d27a"; g.beginPath(); g.ellipse(0, 0, f.r * 1.4, f.r * 0.6, 0, 0, TAU); g.fill(); g.restore(); }
      else if (w === "sparkle") { const tw = Math.max(0, Math.sin(time * 2 + f.ph * 3)); if (tw < 0.05) continue; g.globalAlpha = tw; g.fillStyle = "#fff"; starPath(g, f.x, f.y * 0.75, 4, f.r * 2.4 * tw + 1, 0.8); g.fill(); }
    }
    g.globalAlpha = 1;
  }

  function fitFont(g, text, size, min, maxW, face) { g.font = face(size); while (g.measureText(text).width > maxW && size > min) { size -= 2; g.font = face(size); } return size; }
  const SCRIPT = (sz) => `${sz}px "Great Vibes", cursive`;
  const SERIF_I = (sz) => `italic 500 ${sz}px "Playfair Display", Georgia, serif`;
  function drawText(g, p) {
    g.textAlign = "center"; g.textBaseline = "alphabetic";
    const a = fx.text;
    if (a > 0.01 && state.headline) { g.save(); g.globalAlpha = a; g.shadowColor = rgba(p.glow, 0.7); g.shadowBlur = 22; g.fillStyle = "#fffaf0"; fitFont(g, state.headline, 78, 40, VW - 70, SCRIPT); g.fillText(state.headline, CX, 1146); g.restore(); }
    if (a > 0.01 && state.note) { g.save(); g.globalAlpha = a; g.fillStyle = "rgba(255,250,240,.88)"; fitFont(g, state.note, 27, 16, VW - 80, SERIF_I); g.fillText(state.note, CX, 1192); g.restore(); }
    g.fillStyle = "rgba(255,255,255,.34)"; g.font = `600 13px -apple-system, "Helvetica Neue", Arial, sans-serif`; g.fillText(WATERMARK, CX, 1250);
  }

  // 开头、结尾的画面盖在最上面
  function drawShow(g, scale, p) {
    const t = show.t, iD = show.iD;
    if (iD && t < iD) {
      const u = t / iD, k = iD / 2.4;
      if (state.intro === "countdown") {
        const dim = t < 1.8 * k ? 0.82 : 0.82 * (1 - (t - 1.8 * k) / (0.6 * k));
        g.fillStyle = `rgba(0,0,0,${clamp(dim)})`; g.fillRect(0, 0, VW, VH);
        if (t < 1.8 * k) {
          const seg = 0.6 * k, n = 3 - Math.floor(t / seg), l = (t % seg) / seg;
          g.save(); g.translate(CX, 600);
          g.strokeStyle = rgba(p.c, 0.9); g.lineWidth = 5; g.beginPath(); g.arc(0, 0, 150, -Math.PI / 2, -Math.PI / 2 + l * TAU); g.stroke();
          g.strokeStyle = "rgba(255,255,255,.15)"; g.lineWidth = 2; g.beginPath(); g.arc(0, 0, 150, 0, TAU); g.stroke();
          const sc = 1.35 - 0.35 * easeOut(clamp(l / 0.4)); g.scale(sc, sc); g.globalAlpha = l > 0.75 ? 1 - (l - 0.75) / 0.25 : 1;
          g.fillStyle = "#fffaf0"; g.textAlign = "center"; g.textBaseline = "middle"; g.font = `600 190px "Playfair Display", Georgia, serif`; g.fillText(String(n), 0, 8);
          g.restore();
        }
      } else if (state.intro === "curtain") {
        const open = easeInOut(clamp((t - 0.35 * k) / (1.55 * k))), half = (VW / 2) * (1 - open);
        for (const side of [-1, 1]) {
          const x0 = side < 0 ? 0 : VW - half - 30, wd = half + 30;
          const gr = g.createLinearGradient(x0, 0, x0 + wd, 0);
          for (let i = 0; i <= 10; i++) gr.addColorStop(i / 10, i % 2 ? "#7a0f1f" : "#b3172f");
          g.fillStyle = gr; g.fillRect(x0, 0, wd, VH);
          const sh = g.createLinearGradient(0, 0, 0, VH); sh.addColorStop(0, "rgba(0,0,0,.35)"); sh.addColorStop(0.5, "rgba(0,0,0,0)"); sh.addColorStop(1, "rgba(0,0,0,.45)"); g.fillStyle = sh; g.fillRect(x0, 0, wd, VH);
        }
        const vy = -open * 160; g.fillStyle = "#8f1226"; g.fillRect(0, vy, VW, 96);
        g.fillStyle = "#e9c46a"; g.fillRect(0, vy + 92, VW, 6);
        for (let x = 0; x < VW; x += 60) { g.fillStyle = "#8f1226"; g.beginPath(); g.arc(x + 30, vy + 96, 30, 0, Math.PI); g.fill(); }
      } else if (state.intro === "gift") {
        const pop = 0.85 * k;
        g.fillStyle = `rgba(0,0,0,${0.65 * (1 - clamp((t - pop) / (0.6 * k)))})`; g.fillRect(0, 0, VW, VH);
        const appear = easeBack(clamp(t / (0.35 * k))), wig = t < pop ? Math.sin(t * 28) * 0.06 * clamp((t - 0.35 * k) / 0.2) : 0;
        const S = 280 * appear, fade = 1 - clamp((t - pop) / (0.5 * k));
        if (fade > 0 && S > 1) {
          g.save(); g.translate(CX, 660); g.rotate(wig); g.globalAlpha = fade; g.scale(1 - (1 - fade) * 0.3, 1 - (1 - fade) * 0.3);
          const bx = -S / 2, by = -S * 0.35, bw = S, bh = S * 0.75;
          const gr = g.createLinearGradient(bx, 0, bx + bw, 0); gr.addColorStop(0, shade(p.a, 0.1)); gr.addColorStop(1, shade(p.a, -0.35));
          g.fillStyle = gr; g.fillRect(bx, by, bw, bh); g.fillStyle = p.c; g.fillRect(-S * 0.07, by, S * 0.14, bh); g.fillRect(bx, by + bh * 0.45, bw, S * 0.1); g.restore();
        }
        const lt = Math.max(0, t - pop), lift = lt * lt * 1400 + lt * 300;
        if (S > 1 && lt < 0.8 * k) {
          g.save(); g.translate(CX + lt * 220, 660 - S * 0.35 - lift); g.rotate(wig + lt * 2.6); g.globalAlpha = 1 - clamp(lt / (0.8 * k));
          g.fillStyle = shade(p.a, 0.25); g.fillRect(-S * 0.56, -S * 0.12, S * 1.12, S * 0.16); g.fillStyle = p.c; g.fillRect(-S * 0.07, -S * 0.12, S * 0.14, S * 0.16);
          g.beginPath(); g.ellipse(-S * 0.14, -S * 0.2, S * 0.15, S * 0.09, -0.5, 0, TAU); g.ellipse(S * 0.14, -S * 0.2, S * 0.15, S * 0.09, 0.5, 0, TAU); g.fill(); g.restore();
        }
        if (t >= pop && !show.giftBurst) { show.giftBurst = true; for (let i = 0; i < 3; i++) burst(CX + rnd(-60, 60), 560, 30, fw, 1.6); }
      } else if (state.intro === "stardrop") {
        g.fillStyle = `rgba(0,0,0,${0.55 * (1 - u)})`; g.fillRect(0, 0, VW, VH);
        const land = 1.0 * k, end = toScreen(CX, TOP_Y), q = clamp(t / land), e = q * q;
        const x = 700 + (end.x - 700) * e - Math.sin(q * Math.PI) * 60, y = -60 + (end.y + 60) * e;
        if (q < 1) { show.trail.push({ x, y }); if (show.trail.length > 26) show.trail.shift(); }
        const fadeT = 1 - clamp((t - land) / 0.4);
        show.trail.forEach((pt, i) => { g.globalAlpha = (i / show.trail.length) * fadeT * 0.8; g.fillStyle = "#fff6d8"; g.beginPath(); g.arc(pt.x, pt.y, 1 + i * 0.16, 0, TAU); g.fill(); });
        g.globalAlpha = 1;
        if (q < 1) { g.save(); g.shadowColor = "#fff"; g.shadowBlur = 24; g.fillStyle = "#fff"; starPath(g, x, y, 4, 24, 6, time * 4); g.fill(); g.restore(); }
        else { const f = clamp((t - land) / (0.5 * k)); g.globalAlpha = 1 - f; const fl = g.createRadialGradient(end.x, end.y, 0, end.x, end.y, 60 + f * 300); fl.addColorStop(0, "rgba(255,255,255,.9)"); fl.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = fl; g.fillRect(0, 0, VW, VH); g.globalAlpha = 1; }
      }
    }
    const ot = t - (show.total - show.oD);
    if (show.oD && ot >= 0) {
      const u = clamp(ot / show.oD), head = state.headline || "Merry Christmas";
      if (state.outro === "card") {
        const e = easeOut(clamp(u / 0.35)); fx.text = 1 - e;
        g.fillStyle = `rgba(0,0,0,${0.62 * e})`; g.fillRect(0, 0, VW, VH);
        g.save(); g.globalAlpha = e; g.textAlign = "center"; g.textBaseline = "alphabetic";
        g.shadowColor = rgba(p.glow, 0.8); g.shadowBlur = 30; g.fillStyle = "#fffaf0";
        fitFont(g, head, 118, 50, VW - 60, SCRIPT); g.fillText(head, CX, 610 - (1 - e) * 30);
        g.shadowBlur = 0; g.strokeStyle = rgba(p.c, 0.85); g.lineWidth = 1.5;
        g.beginPath(); g.moveTo(CX - 170, 668); g.lineTo(CX - 24, 668); g.moveTo(CX + 24, 668); g.lineTo(CX + 170, 668); g.stroke();
        g.fillStyle = p.c; starPath(g, CX, 668, 4, 12, 3); g.fill();
        if (state.note) { g.fillStyle = "rgba(255,250,240,.92)"; fitFont(g, state.note, 34, 18, VW - 100, SERIF_I); g.fillText(state.note, CX, 728); }
        g.restore();
      } else if (state.outro === "fireworks") {
        g.fillStyle = `rgba(0,0,0,${0.25 * easeOut(clamp(u / 0.3))})`; g.fillRect(0, 0, VW, VH);
      } else if (state.outro === "polaroid") {
        const e = easeInOut(clamp(u / 0.45)); fx.text = 1 - e;
        const src = g.canvas;
        if (!post || post.width !== src.width || post.height !== src.height) post = cv(src.width, src.height);
        const pg = post.getContext("2d"); pg.setTransform(1, 0, 0, 1, 0, 0); pg.clearRect(0, 0, post.width, post.height); pg.drawImage(src, 0, 0);
        g.save(); g.setTransform(scale, 0, 0, scale, 0, 0);
        g.fillStyle = "#1b1410"; g.fillRect(0, 0, VW, VH);
        g.globalAlpha = 0.35; g.drawImage(post, -40, -70, VW + 80, VH + 140); g.globalAlpha = 1;
        g.fillStyle = `rgba(20,12,8,${0.55 * e})`; g.fillRect(0, 0, VW, VH);
        const sc = 1 - 0.3 * e, w = VW * sc, h = VH * 0.8 * sc, b = 22 * e, bottom = 150 * e;
        g.translate(CX, 600); g.rotate(-0.06 * e);
        g.shadowColor = "rgba(0,0,0,.5)"; g.shadowBlur = 40 * e; g.fillStyle = "#fbf8f1"; g.fillRect(-w / 2 - b, -h / 2 - b, w + b * 2, h + b + bottom); g.shadowBlur = 0;
        g.drawImage(post, 0, post.height * 0.06, post.width, post.height * 0.8, -w / 2, -h / 2, w, h);
        if (e > 0.6) {
          g.globalAlpha = clamp((e - 0.6) / 0.4); g.fillStyle = "#2c2622"; g.textAlign = "center"; g.textBaseline = "middle";
          fitFont(g, head, 66, 30, w - 40, SCRIPT); g.fillText(head, 0, h / 2 + bottom / 2 + 4);
          if (state.note) { g.font = SERIF_I(20); g.fillStyle = "#6b5f55"; g.fillText(state.note, 0, h / 2 + bottom - 22); }
        }
        g.restore();
      } else if (state.outro === "endcard") {
        const e = clamp(u / 0.35), e2 = easeOut(clamp((u - 0.25) / 0.3));
        fx.text = 1 - e;
        g.fillStyle = rgba(p.bg, e); g.fillRect(0, 0, VW, VH);
        g.save(); g.globalAlpha = e2; g.textAlign = "center"; g.textBaseline = "alphabetic";
        for (let i = 0; i < 46; i++) { const r = i / 46, a = r * 6 * TAU + time, rad = 90 * (1 - r); g.fillStyle = i % 3 ? p.light : p.a; g.beginPath(); g.arc(CX + Math.sin(a) * rad, 520 - r * 200 + Math.cos(a) * rad * TILT, 3.4, 0, TAU); g.fill(); }
        g.fillStyle = "#fff"; starPath(g, CX, 300, 4, 18, 4); g.fill();
        g.fillStyle = "#fffaf0"; g.font = `600 52px "Playfair Display", Georgia, serif`; g.fillText("Circle anything.", CX, 640); g.fillText("Hang it on a tree.", CX, 706);
        g.fillStyle = p.c; g.font = `700 22px -apple-system, "Helvetica Neue", Arial, sans-serif`; g.fillText("MAKE YOURS AT", CX, 800);
        g.fillStyle = "#fffaf0"; g.font = `600 30px -apple-system, "Helvetica Neue", Arial, sans-serif`; g.fillText(SHARE_HOST, CX, 846);
        g.restore();
      }
    }
  }

  const host = location.hostname;
  const LOCAL = !host || host === "localhost" || host === "127.0.0.1";
  const SHARE_HOST = LOCAL ? "noel.zkeyoned.com/tree" : host + location.pathname.replace(/\/(index\.html)?$/, "");
  const WATERMARK = LOCAL ? "PHOTO TREE" : SHARE_HOST.toUpperCase();

  /* ---------------- 配乐（Web Audio 现合成，四首都是公版老歌） ---------------- */

  const SONGS = {
    jingle: { bpm: 168, bells: true, notes: "E5 1,E5 1,E5 2,E5 1,E5 1,E5 2,E5 1,G5 1,C5 1.5,D5 .5,E5 4,F5 1,F5 1,F5 1.5,F5 .5,F5 1,E5 1,E5 1,E5 .5,E5 .5,E5 1,D5 1,D5 1,E5 1,D5 2,G5 2,E5 1,E5 1,E5 2,E5 1,E5 1,E5 2,E5 1,G5 1,C5 1.5,D5 .5,E5 4,F5 1,F5 1,F5 1.5,F5 .5,F5 1,E5 1,E5 1,E5 .5,E5 .5,G5 1,G5 1,F5 1,D5 1,C5 4" },
    deck: { bpm: 150, bells: true, notes: "G5 1.5,F5 .5,E5 1,D5 1,C5 1,D5 1,E5 1,C5 1,D5 .5,E5 .5,F5 .5,D5 .5,E5 1.5,D5 .5,C5 1,B4 1,C5 2,R 2,G5 1.5,F5 .5,E5 1,D5 1,C5 1,D5 1,E5 1,C5 1,D5 .5,E5 .5,F5 .5,D5 .5,E5 1.5,D5 .5,C5 1,B4 1,C5 2,R 2" },
    wish: { bpm: 168, bells: true, notes: "D5 1,G5 1,G5 .5,A5 .5,G5 .5,F#5 .5,E5 1,E5 1,E5 1,A5 1,A5 .5,B5 .5,A5 .5,G5 .5,F#5 1,D5 1,D5 1,B5 1,B5 .5,C6 .5,B5 .5,A5 .5,G5 1,E5 1,D5 .5,D5 .5,E5 1,A5 1,F#5 1,G5 3" },
    silent: { bpm: 96, bells: false, notes: "G5 1.5,A5 .5,G5 1,E5 3,G5 1.5,A5 .5,G5 1,E5 3,D6 2,D6 1,B5 3,C6 2,C6 1,G5 3,A5 2,A5 1,C6 1.5,B5 .5,A5 1,G5 1.5,A5 .5,G5 1,E5 3,A5 2,A5 1,C6 1.5,B5 .5,A5 1,G5 1.5,A5 .5,G5 1,E5 3,D6 2,D6 1,F6 1.5,D6 .5,B5 1,C6 3,E6 3,C6 1,G5 1,E5 1,G5 1.5,F5 .5,D5 1,C5 6" },
  };
  const NOTE = { C: -9, D: -7, E: -5, F: -4, G: -2, A: 0, B: 2 };
  const freq = (n) => { const m = /^([A-G])(#?)(\d)$/.exec(n); if (!m) return 0; return 440 * Math.pow(2, (NOTE[m[1]] + (m[2] ? 1 : 0) + (m[3] - 4) * 12) / 12); };
  const parsed = {};
  for (const id in SONGS) parsed[id] = SONGS[id].notes.split(",").map((x) => { const [n, b] = x.trim().split(" "); return [n === "R" ? 0 : freq(n), +b]; });

  const music = { ctx: null, master: null, speaker: null, dest: null, bus: null, timer: 0, on: false };
  function audio() {
    if (music.ctx) return music.ctx;
    const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return null;
    const ac = new AC(); music.ctx = ac;
    music.master = ac.createGain(); music.master.gain.value = 0.55;
    music.speaker = ac.createGain(); music.speaker.gain.value = 0;
    const delay = ac.createDelay(); delay.delayTime.value = 0.23; const fb = ac.createGain(); fb.gain.value = 0.28;
    music.master.connect(delay); delay.connect(fb); fb.connect(delay);
    const out = ac.createGain(); music.master.connect(out); delay.connect(out);
    out.connect(music.speaker); music.speaker.connect(ac.destination);
    if (ac.createMediaStreamDestination) { music.dest = ac.createMediaStreamDestination(); out.connect(music.dest); }
    return ac;
  }
  function bell(ac, bus, f, t, dur) {
    const env = ac.createGain(); env.connect(bus);
    env.gain.setValueAtTime(0.0001, t); env.gain.exponentialRampToValueAtTime(0.32, t + 0.008); env.gain.exponentialRampToValueAtTime(0.0008, t + Math.min(2.2, 0.5 + dur * 0.9));
    [[1, 1, "sine"], [2, 0.32, "sine"], [3.01, 0.08, "triangle"]].forEach(([m, gn, type]) => {
      const o = ac.createOscillator(), gg = ac.createGain(); o.type = type; o.frequency.value = f * m; gg.gain.value = gn; o.connect(gg); gg.connect(env); o.start(t); o.stop(t + 2.4);
    });
  }
  let noiseBuf = null;
  function jingle(ac, bus, t) {
    if (!noiseBuf) { noiseBuf = ac.createBuffer(1, Math.floor(ac.sampleRate * 0.2), ac.sampleRate); const d = noiseBuf.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / d.length, 3); }
    const src = ac.createBufferSource(), hp = ac.createBiquadFilter(), gg = ac.createGain();
    src.buffer = noiseBuf; hp.type = "highpass"; hp.frequency.value = 6500; gg.gain.value = 0.16; src.connect(hp); hp.connect(gg); gg.connect(bus); src.start(t);
  }
  function playSong(id) {
    stopSong();
    if (id === "none" || !SONGS[id]) return;
    const ac = audio(); if (!ac) return;
    if (ac.state === "suspended") ac.resume();
    const bus = ac.createGain(); bus.connect(music.master); music.bus = bus;
    const song = SONGS[id], notes = parsed[id], beat = 60 / song.bpm;
    let i = 0, at = ac.currentTime + 0.08, nextBeat = at;
    const tick = () => {
      const horizon = ac.currentTime + 0.3;
      while (at < horizon) { const [f, b] = notes[i]; if (f) bell(ac, bus, f, at, b * beat); at += b * beat; i = (i + 1) % notes.length; if (i === 0) at += beat; }
      if (song.bells) while (nextBeat < horizon) { jingle(ac, bus, nextBeat); nextBeat += beat; }
    };
    tick(); music.timer = setInterval(tick, 60);
  }
  function stopSong() {
    clearInterval(music.timer); music.timer = 0;
    if (music.bus && music.ctx) { const b = music.bus; b.gain.setTargetAtTime(0, music.ctx.currentTime, 0.05); setTimeout(() => b.disconnect(), 400); }
    music.bus = null;
  }
  function setSound(on) {
    music.on = on; const ac = audio();
    if (ac) { if (ac.state === "suspended") ac.resume(); music.speaker.gain.setTargetAtTime(on ? 1 : 0, ac.currentTime, 0.05); }
    if (on && !music.timer) playSong(state.music);
    if (!on && !recording && !show.on) stopSong();
    $("#sound").setAttribute("aria-pressed", String(on)); $("#sound").textContent = on ? "Sound on" : "Sound off";
  }

  /* ---------------- 舞台 ---------------- */

  const scene = $("#scene");
  const SCALE = 1.5; // 1080×1920，存图、录视频都是这个尺寸
  scene.width = VW * SCALE; scene.height = VH * SCALE;
  const ctx = scene.getContext("2d");
  let last = performance.now();
  function frame(now) {
    const dt = Math.min(show.on ? 0.1 : 0.05, (now - last) / 1000); last = now; // 录视频时掉帧也按真实时间走，不拖慢
    update(dt); render(ctx, SCALE);
    requestAnimationFrame(frame);
  }

  /* ---------------- 戳、拖、长按 ---------------- */

  const pointer = { down: null, rotating: false, hold: 0 };
  function toV(e) { const r = scene.getBoundingClientRect(); return { x: ((e.clientX - r.left) / r.width) * VW, y: ((e.clientY - r.top) / r.height) * VH }; }
  function pick(pt) {
    let best = null;
    for (const it of items) { if (it.Z < -0.15 || it.V < 0.5) continue; const k = (it.size * it.S) / 2; if (Math.abs(pt.x - it.X) < k * 0.8 && Math.abs(pt.y - it.Y) < k * 0.8 && (!best || it.Z > best.Z)) best = it; }
    return best;
  }
  scene.addEventListener("pointerdown", (e) => {
    panel.classList.remove("open");
    const sv = toV(e), pt = toTree(sv.x, sv.y), hit = pick(pt);
    pointer.down = { x: pt.x, y: pt.y, lx: pt.x, item: hit, moved: false };
    try { scene.setPointerCapture(e.pointerId); } catch (err) { /* 合成事件没有真指针 */ }
    clearTimeout(pointer.hold);
    if (hit) pointer.hold = setTimeout(() => { if (pointer.down && !pointer.down.moved) fx.zoom = hit; }, 420);
    $("#hint").classList.add("off");
  });
  scene.addEventListener("pointermove", (e) => {
    const d = pointer.down; if (!d) return;
    const sv = toV(e), pt = toTree(sv.x, sv.y);
    if (Math.hypot(pt.x - d.x, pt.y - d.y) > 9 && !d.moved) { d.moved = true; clearTimeout(pointer.hold); }
    if (fx.zoom || !d.moved) return;
    if (d.item) { d.item.drag = true; d.item.dx = pt.x - d.x; d.item.dy = pt.y - d.y; }
    else { pointer.rotating = true; const dx = pt.x - d.lx; fx.rot += dx * 0.009; fx.vel = clamp(dx * 0.5, -5, 5); }
    d.lx = pt.x;
  });
  function release() {
    const d = pointer.down; clearTimeout(pointer.hold); pointer.down = null; pointer.rotating = false;
    if (!d) return;
    if (fx.zoom) { fx.zoom = null; return; }
    if (d.item) { if (!d.moved) { d.item.popV = 11; burst(d.item.X, d.item.Y); } else d.item.popV = 5; d.item.drag = false; }
  }
  scene.addEventListener("pointerup", release);
  scene.addEventListener("pointercancel", release);

  /* ---------------- 面板 ---------------- */

  const panel = $("#panel");
  const toastEl = $("#toast"); let toastT = 0;
  function toast(text) { toastEl.textContent = text; toastEl.classList.add("on"); clearTimeout(toastT); toastT = setTimeout(() => toastEl.classList.remove("on"), 1900); }

  function refresh(rebuild = true) {
    if (rebuild) build();
    makeWeather(); syncChips();
    $("#headline").value = state.headline; $("#noteline").value = state.note;
    if (music.on) playSong(state.music);
  }
  function setOption(key, value) {
    if (key === "ornaments" || key === "extras") { const arr = state[key], i = arr.indexOf(value); if (i >= 0) arr.splice(i, 1); else arr.push(value); }
    else state[key] = value;
    if (key === "music") { if (music.on) playSong(value); syncChips(); return; }
    refresh(["colors", "style", "density", "ornaments", "extras", "hat"].indexOf(key) >= 0);
  }

  const icon = (draw, size = 52) => { const c = cv(size, size); draw(c.getContext("2d")); return c; };
  function chipRow(hostSel, key, deco) {
    const hostEl = $(hostSel); hostEl.textContent = "";
    for (const id of Object.keys(O[key])) {
      const b = document.createElement("button"); b.type = "button"; b.className = "chip"; b.dataset.key = key; b.dataset.id = id;
      const label = typeof O[key][id] === "string" ? O[key][id] : O[key][id].name;
      if (deco) { const d = deco(id); if (d) b.appendChild(d); }
      b.appendChild(document.createTextNode(label));
      b.addEventListener("click", () => setOption(key, id));
      hostEl.appendChild(b);
    }
  }
  function buildPanel() {
    chipRow("#styles", "style"); chipRow("#density", "density"); chipRow("#backs", "backdrop"); chipRow("#weather", "weather");
    chipRow("#intros", "intro"); chipRow("#outros", "outro"); chipRow("#musics", "music"); chipRow("#lengths", "length"); chipRow("#motions", "motion");
    chipRow("#extras", "extras");
    chipRow("#toppers", "topper", (id) => icon((g) => { g.translate(26, 26); g.scale(0.36, 0.36); g.translate(-CX, -TOP_Y); drawTopper(g, id, O.colors.classic, 0); }));
    chipRow("#palettes", "colors", (id) => { const sp = document.createElement("span"); sp.className = "dots"; const c = O.colors[id]; [c.a, c.b, c.c].forEach((x) => { const i = document.createElement("i"); i.style.background = x; sp.appendChild(i); }); return sp; });
    const ornCols = { ball: "#d21f3c", star: "#f0c95c", diamond: "#1f8a56", cane: "#d21f3c", gift: "#1f8a56", bell: "#f0c95c", bow: "#d21f3c", heart: "#ff4d6d", flake: "#ffffff" };
    chipRow("#ornaments", "ornaments", (id) => icon((g) => { g.scale(52 / 128, 52 / 128); DRAW[id](g, 128, ornCols[id], O.colors.classic); }));
    chipRow("#hats", "hat", (id) => (id === "none" || id === "mix" ? null : icon((g) => { const h = drawHat(id, 46); g.drawImage(h, 3, (52 - h.height) / 2); })));
    const lines = ["Merry Christmas", "Happy Holidays", "Season's Greetings", "Meowy Christmas", "Happy Howlidays", "Merry & Bright", "Ho Ho Ho", "Feliz Navidad"];
    const hl = $("#headlines"); hl.textContent = "";
    lines.forEach((t) => { const b = document.createElement("button"); b.type = "button"; b.className = "chip"; b.textContent = t; b.addEventListener("click", () => { state.headline = t; $("#headline").value = t; }); hl.appendChild(b); });
    buildLooks();
  }
  function syncChips() {
    $$(".chip[data-key]").forEach((b) => {
      const k = b.dataset.key, val = state[k];
      b.setAttribute("aria-pressed", String(Array.isArray(val) ? val.indexOf(b.dataset.id) >= 0 : val === b.dataset.id));
    });
  }
  function syncMoves() { $('[data-move="spin"]').setAttribute("aria-pressed", String(fx.spin)); }

  // 预设：每张卡片上画一棵小树当预览
  function lookThumb(set) {
    const saved = designOf(), savedFx = { rot: fx.rot, grow: fx.grow, scatter: fx.scatter, wave: fx.wave, shake: fx.shake, zoom: fx.zoom, text: fx.text };
    applyDesign(set); build(); Object.assign(fx, { rot: 0.5, grow: 1, scatter: 0, wave: 0, shake: 0, zoom: null, text: 1 });
    const c = cv(VW * 0.25, VH * 0.25), g = c.getContext("2d"), keepShow = show.on; show.on = false;
    const hl = state.headline; state.headline = ""; render(g, 0.25, false); state.headline = hl;
    show.on = keepShow;
    applyDesign(saved); Object.assign(fx, savedFx);
    return c;
  }
  function buildLooks() {
    const hostEl = $("#looks"); hostEl.textContent = "";
    for (const id of Object.keys(O.looks)) {
      const L = O.looks[id], b = document.createElement("button"); b.type = "button"; b.className = "look"; b.dataset.look = id;
      b.appendChild(lookThumb(L.set));
      const sp = document.createElement("span"); sp.textContent = L.name; b.appendChild(sp);
      b.addEventListener("click", () => { applyDesign(L.set); refresh(); toast(L.name); });
      hostEl.appendChild(b);
    }
    build();
  }

  function syncThumbs() {
    const hostEl = $("#thumbs"); hostEl.textContent = "";
    state.stickers.forEach((img, i) => {
      const t = document.createElement("div"); t.className = "thumb";
      const c = cv(120, 120), g = c.getContext("2d"), k = 120 / Math.max(img.width, img.height);
      g.drawImage(img, (120 - img.width * k) / 2, (120 - img.height * k) / 2, img.width * k, img.height * k);
      const x = document.createElement("button"); x.type = "button"; x.textContent = "×"; x.setAttribute("aria-label", "Remove this cutout");
      x.addEventListener("click", () => { state.stickers.splice(i, 1); build(); syncThumbs(); relook(); });
      t.appendChild(c); t.appendChild(x); hostEl.appendChild(t);
    });
    if (state.stickers.length < 6) {
      const add = document.createElement("button"); add.type = "button"; add.className = "add"; add.textContent = "+"; add.setAttribute("aria-label", "Add a photo");
      add.addEventListener("click", () => $("#file").click()); hostEl.appendChild(add);
    }
    $("#pack-note").hidden = state.stickers.length > 0;
  }
  let relookT = 0;
  const relook = () => { clearTimeout(relookT); relookT = setTimeout(buildLooks, 300); };

  function openTab(id) {
    $$(".tabs [data-tab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === id)));
    $$(".sec").forEach((sec) => sec.classList.toggle("on", sec.dataset.sec === id));
    panel.classList.add("open");
  }
  $$(".tabs [data-tab]").forEach((b) => b.addEventListener("click", () => openTab(b.dataset.tab)));
  $$("[data-open]").forEach((b) => b.addEventListener("click", () => { if (b.dataset.open === "photos" && !state.stickers.length) $("#file").click(); openTab(b.dataset.open); }));
  $("#close").addEventListener("click", () => panel.classList.remove("open"));
  $$("#moves button").forEach((b) => b.addEventListener("click", () => MOVES[b.dataset.move]()));
  $("#headline").addEventListener("input", (e) => { state.headline = e.target.value.slice(0, 26); });
  $("#noteline").addEventListener("input", (e) => { state.note = e.target.value.slice(0, 44); });
  $("#sound").addEventListener("click", () => setSound(!music.on));
  $("#surprise").addEventListener("click", () => {
    const pickOne = (k) => { const ks = Object.keys(O[k]); return ks[Math.floor(Math.random() * ks.length)]; };
    const o = {}; ["style", "colors", "backdrop", "topper", "hat", "weather", "intro", "outro", "music", "motion"].forEach((k) => (o[k] = pickOne(k)));
    o.ornaments = Object.keys(O.ornaments).filter(() => Math.random() < 0.55); if (!o.ornaments.length) o.ornaments = ["ball"];
    o.extras = Object.keys(O.extras).filter(() => Math.random() < 0.5);
    if (o.intro === "none") o.intro = "gift"; if (o.outro === "none") o.outro = "card";
    applyDesign(o); refresh(); toast("Surprise!");
  });

  /* ---------------- 小精灵：一句话设计（先问 agent，没有就用本地规则） ---------------- */

  const STOP = ["the", "a", "an", "my", "our", "your", "christmas", "xmas", "holidays", "holiday", "party", "everyone", "all", "us", "you", "me", "him", "her", "them", "work", "fun", "kids"];
  // 「for my cat Mochi」→ Mochi；「for mom」→ Mom；「for my cat」→ 不写名字
  const PETS = ["cat", "cats", "kitty", "kitten", "dog", "dogs", "puppy", "pup", "pet", "pets", "bunny", "hamster", "bird", "parrot", "fish", "horse"];
  const KIN = { mom: "Mom", mum: "Mom", mother: "Mom", dad: "Dad", father: "Dad", grandma: "Grandma", grandpa: "Grandpa", nana: "Nana", sis: "Sis", sister: "Sis", bro: "Bro", brother: "Bro", wife: "my love", husband: "my love", babe: "Babe", girlfriend: "my love", boyfriend: "my love", bestie: "Bestie", team: "Team", family: "Family" };
  const cap = (w) => w.replace(/^\w/, (c) => c.toUpperCase());
  function forName(text) {
    const m = /\bfor\s+(?:my\s+|our\s+|the\s+)?([a-z][a-z'-]{1,16})(?:\s+([a-z][a-z'-]{1,16}))?/i.exec(text);
    if (!m) return "";
    const w1 = m[1].toLowerCase(), w2 = m[2] || "";
    if (PETS.indexOf(w1) >= 0) return w2 && STOP.indexOf(w2.toLowerCase()) < 0 && !/^(and|with|who|that|from|in|on)$/i.test(w2) ? cap(w2) : "";
    if (KIN[w1]) return KIN[w1] === "my love" ? "My Love" : KIN[w1];
    return STOP.indexOf(w1) < 0 ? cap(m[1]) : "";
  }
  function elfRules(text) {
    const s = " " + text.toLowerCase().replace(/[^a-z0-9'&\s-]/g, " ").replace(/\s+/g, " ") + " ";
    const out = {}, hits = [];
    for (const rule of O.elf) if (rule.words.some((w) => s.indexOf(" " + w + " ") >= 0)) { Object.assign(out, rule.set); hits.push(rule.words[0]); }
    const q = /["“]([^"”]{2,26})["”]/.exec(text); if (q) out.headline = q[1];
    const from = /\b(?:from|love,?)\s+(the\s+)?([a-z][a-z'-]{1,20}(?:\s[a-z][a-z'-]{1,20})?)/i.exec(text);
    if (from) { const nm = from[2].replace(/\b\w/g, (c) => c.toUpperCase()); out.note = (from[1] ? "Love, the " : "Love, ") + nm; }
    const who = forName(text);
    if (who && !q) out.headline = "Merry Christmas, " + who;
    return { design: out, hits };
  }
  async function askElf(text) {
    const url = (document.querySelector('meta[name="tree-agent"]') || {}).content || window.TREE_AGENT_URL || "";
    if (url) {
      try {
        const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 7000);
        const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }), signal: ctl.signal });
        clearTimeout(timer);
        if (r.ok) { const j = await r.json(); if (j && j.design) return { design: j.design, by: j.by || "agent" }; }
      } catch (e) { /* agent 不在就用本地规则 */ }
    }
    const res = elfRules(text);
    return { design: res.design, by: "rules", hits: res.hits };
  }
  $("#elf-go").addEventListener("click", async () => {
    const text = $("#elf-text").value.trim();
    if (!text) { toast("Tell the elf what you want first"); return; }
    $("#elf-go").disabled = true; $("#elf-go").textContent = "Designing…";
    const res = await askElf(text);
    $("#elf-go").disabled = false; $("#elf-go").textContent = "Design it";
    applyDesign(res.design); refresh();
    const n = Object.keys(res.design).length;
    $("#elf-note").textContent = n ? `Picked ${n} settings${res.by === "rules" ? "" : " with the Christmas Agent"}. Tweak anything, or hit Preview in Save.` : "Nothing matched yet. Try words like cozy, frozen, pink, gold, party, or a name.";
  });

  /* ---------------- 圈照片 ---------------- */

  const lasso = { img: null, path: [], closed: false, drawing: false, k: 1 };
  const cut = $("#cut"), cg = cut.getContext("2d");
  $("#file").addEventListener("change", (e) => {
    const file = e.target.files && e.target.files[0]; e.target.value = "";
    if (!file) return;
    const url = URL.createObjectURL(file), img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      const k = Math.min(1, 1600 / Math.max(img.naturalWidth, img.naturalHeight));
      const base = cv(img.naturalWidth * k, img.naturalHeight * k); base.getContext("2d").drawImage(img, 0, 0, base.width, base.height);
      lasso.img = base; lasso.path = []; lasso.closed = false;
      $("#lasso").hidden = false; fitCut(); paintCut();
    };
    img.onerror = () => { URL.revokeObjectURL(url); toast("That file isn't a photo we can open"); };
    img.src = url;
  });
  function fitCut() {
    const wrap = cut.parentElement.getBoundingClientRect(), img = lasso.img;
    const k = Math.min((wrap.width - 24) / img.width, (wrap.height - 12) / img.height);
    cut.style.width = Math.round(img.width * k) + "px"; cut.style.height = Math.round(img.height * k) + "px";
    cut.width = img.width; cut.height = img.height; lasso.k = k;
  }
  function tracePath(g) { g.beginPath(); lasso.path.forEach((pt, i) => g[i ? "lineTo" : "moveTo"](pt.x, pt.y)); if (lasso.closed) g.closePath(); }
  function paintCut() {
    cg.clearRect(0, 0, cut.width, cut.height); cg.drawImage(lasso.img, 0, 0);
    const lw = 3 / lasso.k;
    if (lasso.closed) { cg.save(); cg.beginPath(); cg.rect(0, 0, cut.width, cut.height); lasso.path.forEach((pt, i) => cg[i ? "lineTo" : "moveTo"](pt.x, pt.y)); cg.closePath(); cg.fillStyle = "rgba(255,255,255,.62)"; cg.fill("evenodd"); cg.restore(); }
    if (lasso.path.length > 1) { cg.lineJoin = cg.lineCap = "round"; tracePath(cg); cg.strokeStyle = "rgba(0,0,0,.55)"; cg.lineWidth = lw * 2.2; cg.stroke(); tracePath(cg); cg.strokeStyle = "#ffffff"; cg.lineWidth = lw; cg.stroke(); }
    $("#cut-done").disabled = !lasso.closed;
    $("#lasso-tip").textContent = lasso.closed ? "Looks good? Tap Done, or Redo to try again." : "Draw a loop around it with your finger or mouse.";
  }
  const cutPoint = (e) => { const r = cut.getBoundingClientRect(); return { x: ((e.clientX - r.left) / r.width) * cut.width, y: ((e.clientY - r.top) / r.height) * cut.height }; };
  cut.addEventListener("pointerdown", (e) => { lasso.path = [cutPoint(e)]; lasso.closed = false; lasso.drawing = true; try { cut.setPointerCapture(e.pointerId); } catch (err) { /* 同上 */ } paintCut(); });
  cut.addEventListener("pointermove", (e) => { if (!lasso.drawing) return; const pt = cutPoint(e), q = lasso.path[lasso.path.length - 1]; if (Math.hypot(pt.x - q.x, pt.y - q.y) > 3 / lasso.k) { lasso.path.push(pt); paintCut(); } });
  function endStroke() {
    if (!lasso.drawing) return; lasso.drawing = false;
    const xs = lasso.path.map((pt) => pt.x), ys = lasso.path.map((pt) => pt.y);
    lasso.closed = lasso.path.length > 8 && (Math.max(...xs) - Math.min(...xs)) * lasso.k > 40 && (Math.max(...ys) - Math.min(...ys)) * lasso.k > 40;
    if (!lasso.closed) lasso.path = [];
    paintCut();
  }
  cut.addEventListener("pointerup", endStroke); cut.addEventListener("pointercancel", endStroke);
  function addSticker(c) {
    const k = Math.min(1, 300 / Math.max(c.width, c.height));
    const small = cv(c.width * k, c.height * k); small.getContext("2d").drawImage(c, 0, 0, small.width, small.height);
    state.stickers.push(stickerize(small, 6));
    $("#lasso").hidden = true; build(); syncThumbs(); openTab("photos"); relook();
    fx.scatterT = 1.1; fx.scatter = 1;
    toast("On the tree");
  }
  $("#cut-done").addEventListener("click", () => {
    if (!lasso.closed) return;
    const xs = lasso.path.map((pt) => pt.x), ys = lasso.path.map((pt) => pt.y);
    const x0 = Math.max(0, Math.min(...xs)), y0 = Math.max(0, Math.min(...ys)), x1 = Math.min(cut.width, Math.max(...xs)), y1 = Math.min(cut.height, Math.max(...ys));
    const out = cv(x1 - x0, y1 - y0), g = out.getContext("2d");
    g.translate(-x0, -y0); tracePath(g); g.clip(); g.drawImage(lasso.img, 0, 0);
    addSticker(out);
  });
  $("#cut-whole").addEventListener("click", () => {
    const img = lasso.img, side = Math.min(img.width, img.height), out = cv(side, side), g = out.getContext("2d");
    rr(g, 0, 0, side, side, side * 0.16); g.clip();
    g.drawImage(img, (img.width - side) / 2, (img.height - side) / 2, side, side, 0, 0, side, side);
    addSticker(out);
  });
  $("#cut-redo").addEventListener("click", () => { lasso.path = []; lasso.closed = false; paintCut(); });
  $("#cut-cancel").addEventListener("click", () => { $("#lasso").hidden = true; });
  window.addEventListener("resize", () => { if (!$("#lasso").hidden && lasso.img) { fitCut(); paintCut(); } });

  /* ---------------- 预览、存图、录视频、链接 ---------------- */

  const result = $("#result");
  let resultUrl = "";
  function showResult(blob, name, kind, note) {
    if (resultUrl) URL.revokeObjectURL(resultUrl);
    resultUrl = URL.createObjectURL(blob);
    const media = $("#result-media"); media.textContent = "";
    const el = document.createElement(kind === "video" ? "video" : "img");
    el.src = resultUrl; if (kind === "video") { el.controls = true; el.loop = true; el.playsInline = true; el.autoplay = true; }
    media.appendChild(el);
    const dl = $("#result-download"); dl.href = resultUrl; dl.download = name; dl.textContent = kind === "video" ? "Download video" : "Download picture";
    const file = new File([blob], name, { type: blob.type });
    const share = $("#result-share");
    share.hidden = !(navigator.canShare && navigator.canShare({ files: [file] }));
    share.onclick = () => navigator.share({ files: [file], title: state.headline || "Photo Tree" }).catch(() => {});
    $("#result-note").textContent = note || "";
    result.hidden = false;
  }
  $("#result-close").addEventListener("click", () => { result.hidden = true; const vd = $("#result-media video"); if (vd) vd.pause(); });

  $("#save-image").addEventListener("click", () => {
    const out = cv(1080, 1920), keep = show.on; show.on = false; render(out.getContext("2d"), 1.5, false); show.on = keep;
    out.toBlob((blob) => { if (blob) showResult(blob, "photo-tree.png", "image", "1080 × 1920, ready for a Story or a text."); }, "image/png");
  });

  const V_ONLY = ["video/mp4;codecs=avc1.42E01E", "video/mp4", "video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"];
  const V_AUDIO = ["video/mp4;codecs=avc1.42E01E,mp4a.40.2", "video/mp4;codecs=avc1,opus", "video/mp4", "video/webm;codecs=vp9,opus", "video/webm;codecs=vp8,opus", "video/webm"];
  const videoType = (withAudio) => (window.MediaRecorder ? (withAudio ? V_AUDIO : V_ONLY).find((t) => MediaRecorder.isTypeSupported(t)) : "") || "";
  let recording = false;

  function setBusy(on, label) {
    recording = on; $("#rec").hidden = !on; $("#rec-text").textContent = label || "Recording";
    $$("#save-video, #preview, #save-image").forEach((b) => (b.disabled = on));
  }
  function progress(total) {
    const t0 = performance.now();
    const tick = () => { const u = (performance.now() - t0) / (total * 1000); $("#rec-bar").style.width = Math.min(100, u * 100) + "%"; if (u < 1 && (recording || show.on)) requestAnimationFrame(tick); };
    tick();
  }
  $("#preview").addEventListener("click", () => {
    if (recording || show.on) return;
    panel.classList.remove("open");
    if (state.music !== "none") setSound(true);
    $("#rec").hidden = false; $("#rec-text").textContent = "Preview"; progress(+state.length);
    startShow(() => { $("#rec").hidden = true; });
  });
  $("#save-video").addEventListener("click", () => {
    if (recording || show.on) return;
    const withMusic = state.music !== "none" && !!audio() && !!music.dest;
    const type = videoType(withMusic);
    if (!type || !scene.captureStream) { toast("This browser can't record video. Try Chrome or Safari."); return; }
    panel.classList.remove("open"); setBusy(true, "Recording");
    const stream = scene.captureStream(30), chunks = [];
    if (withMusic) { if (music.ctx.state === "suspended") music.ctx.resume(); const tr = music.dest.stream.getAudioTracks()[0]; if (tr) stream.addTrack(tr); playSong(state.music); }
    let rec;
    try { rec = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: 8000000 }); }
    catch (e) { setBusy(false); toast("Recording failed to start"); return; }
    rec.ondataavailable = (e) => { if (e.data && e.data.size) chunks.push(e.data); };
    rec.onstop = () => {
      setBusy(false); stream.getVideoTracks().forEach((t) => t.stop());
      if (!music.on) stopSong();
      const mp4 = type.indexOf("mp4") >= 0, blob = new Blob(chunks, { type: mp4 ? "video/mp4" : "video/webm" });
      showResult(blob, mp4 ? "photo-tree.mp4" : "photo-tree.webm", "video",
        (mp4 ? "MP4, ready for Instagram, TikTok or a text." : "This browser saved a WebM file. For an MP4 that iMessage and Instagram accept, open this page in Safari or a recent Chrome.") + (withMusic ? " Music: " + O.music[state.music] + " (public domain)." : ""));
    };
    progress(+state.length);
    rec.start(250);
    startShow(() => { if (rec.state !== "inactive") rec.stop(); });
  });

  function encodeDesign() { return btoa(unescape(encodeURIComponent(JSON.stringify(designOf())))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }
  function readDesign() {
    // 1) 方便 agent 拼的明文参数：?style=spiral&colors=candy&headline=...  2) # 后面的整包设计
    const q = new URLSearchParams(location.search), o = {};
    q.forEach((val, key) => { o[key] = val; });
    if (Object.keys(o).length) applyDesign(o);
    const raw = location.hash.replace(/^#/, "").replace(/-/g, "+").replace(/_/g, "/");
    if (raw) { try { applyDesign(JSON.parse(decodeURIComponent(escape(atob(raw))))); } catch (e) { /* 坏链接就用默认设计 */ } }
  }
  $("#copy-link").addEventListener("click", () => {
    const url = location.origin + location.pathname + "#" + encodeDesign();
    const done = () => toast("Link copied");
    const legacy = () => { const a = document.createElement("textarea"); a.value = url; a.style.position = "fixed"; a.style.opacity = "0"; document.body.appendChild(a); a.select(); let ok = false; try { ok = document.execCommand("copy"); } catch (e) { ok = false; } a.remove(); if (ok) done(); else toast("Copy the address bar instead"); };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(url).then(done, legacy); else legacy();
    history.replaceState(null, "", location.pathname + "#" + encodeDesign());
  });

  /* ---------------- 开始 ---------------- */

  readDesign();
  if (!videoType(false)) { $("#save-video").disabled = true; $("#save-note").textContent = "This browser can't record video, so only the picture is available here."; }
  build(); makeWeather(); syncThumbs(); syncMoves();
  setTimeout(() => $("#hint").classList.add("off"), 7000);
  const fontsReady = document.fonts && document.fonts.load ? Promise.all([document.fonts.load('78px "Great Vibes"'), document.fonts.load('italic 500 27px "Playfair Display"'), document.fonts.load('600 52px "Playfair Display"')]) : Promise.resolve();
  fontsReady.catch(() => {}).then(() => { buildPanel(); syncChips(); $("#headline").value = state.headline; $("#noteline").value = state.note; requestAnimationFrame(frame); });

  // 给截图脚本和调试用
  window.__tree = { step: (dt) => { update(dt); render(ctx, SCALE); }, music, state, fx, show, MOVES, setOption, applyDesign, designOf, elfRules, build, refresh, startShow, addSticker: (c) => addSticker(c), items: () => items };
})();
