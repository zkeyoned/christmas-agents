/* ============================================================
   贺卡配置：主题表 / 校验 / 编解码
   —— 贺卡页（main.js）与做卡页（make.html）共用；
      与 cardlink.py 的规则逐条对应，改动请两边一起改。
   编码：JSON → UTF-8 → base64url（去掉 = 号），放在 URL 的 hash。
   ============================================================ */

/* 站点根地址（不带结尾斜杠）。存图右下角的水印、分享链接、做卡页的二维码都用它。
   换域名时改这里，同时改 c/index.html 与 make.html 里标了 SITE_BASE 的 og:image 绝对地址。 */
export const SITE_BASE = "https://noel.zkeyoned.com";

export const THEME_IDS = [
  "rose-night",
  "aurora-ice",
  "golden-hearth",
  "silver-snow",
  "emerald-velvet",
  "candy-cane",
  "midnight-gold",
  "gingerbread",
];

export const LIMITS = { to: 30, from: 30, line: 60, lines: 6 };

/* ---------------- 预置配乐 ----------------
   只存 iTunes trackId 与显示名，不托管音频：播放时用 lookup 拿 30 秒试听地址。
   music 配置可以是这里的 key，也可以是 "id:<trackId>"（另一个作品传歌用）。 */
export const MUSIC_PRESETS = {
  classic: { name: "The Christmas Song", artist: 'Nat "King" Cole', trackId: "716432406" },
  upbeat: { name: "All I Want for Christmas Is You", artist: "Mariah Carey", trackId: "585972803" },
  quiet: { name: "Have Yourself a Merry Little Christmas", artist: "Judy Garland", trackId: "1434927132" },
  jazz: { name: "Christmas Time Is Here", artist: "Vince Guaraldi Trio", trackId: "1440949308" },
  pop: { name: "It's Beginning to Look a Lot Like Christmas", artist: "Michael Bublé", trackId: "669854831" },
  choir: { name: "Little Drummer Boy", artist: "Pentatonix", trackId: "877653106" },
};

export const DEFAULT_MSG = {
  en: ["may this winter be gentle with you —", "warm lights, cozy nights,", "and me, right here, always."],
  zh: ["愿这个冬天温柔待你，", "灯是暖的，夜是长的，", "我一直都在。"],
};

/* ---------------- 五套主题 ----------------
   颜色顺序沿用原版：tree[0] 是外沿（最亮），最后一个是树心（最深）。
   ink / inkDim / accent / scriptGlow 控制文字；code 控制左上代码框的高亮色；
   top / snowDefault 是树顶与雪的默认值（配置里没写时用）。 */
export const THEMES = {
  "rose-night": {
    name: "Rose Night",
    bgTop: "#020104",
    bgBottom: "#000000",
    bgGlow: "#ff4b9d",
    bgGlowStrength: 0.0,
    tree: ["#ffe9f4", "#ffd9ec", "#ffc6e3", "#ffaed8", "#ff93c8", "#f476b0", "#da5b98"],
    ribbon: ["#ffd6ec", "#ffa6d7", "#ff78bf", "#ff52a6"],
    heart: ["#fff0f8", "#ffd0e8", "#ffa8d4"],
    snow: "#ffffff",
    dust: "#ffc9e3",
    haze: "#ff5fa8",
    bloom: { strength: 0.52, radius: 0.36, threshold: 0.22 },
    pointBright: 1.12,
    starCore: "#fff2f8", starMid: "#ffb8dd", starDust: "#ff77bd",
    stream: ["#ffe3f1", "#ffb3d8", "#ff7fbe"],
    vortexA: "#ffd0e8", vortexB: "#ff5fa8",
    top: "heart", snowDefault: "light",
    ink: "#ffe6f2", inkDim: "rgba(255,220,236,.75)", accent: "#ff9fd0",
    scriptGlow: "rgba(255,120,190,.55)",
    code: { k: "#ffb3d8", s: "#ffe8c4", f: "#bcd3ff" },
  },

  "aurora-ice": {
    name: "Aurora Ice",
    bgTop: "#02040a",
    bgBottom: "#000000",
    bgGlow: "#2be0c0",
    bgGlowStrength: 0.0,
    tree: ["#d9efff", "#a8d8ff", "#6fbdfa", "#3f9fee", "#2a80d0", "#1f68b0", "#175291"],
    ribbon: ["#ffffff", "#eef9ff", "#cfeaff", "#a9d8ff"],
    heart: ["#ffffff", "#e4f5ff", "#c5e9ff"],
    snow: "#eaf6ff",
    dust: "#bfe4ff",
    haze: "#5fd8ff",
    bloom: { strength: 0.4, radius: 0.34, threshold: 0.26 },
    pointBright: 0.85,
    starCore: "#f4feff", starMid: "#bfe8ff", starDust: "#7cc6ff",
    stream: ["#eaf8ff", "#c2e6ff", "#8fd0ff"],
    vortexA: "#d2ecff", vortexB: "#5fa8ff",
    top: "star", snowDefault: "heavy",
    ink: "#eaf7ff", inkDim: "rgba(220,240,255,.78)", accent: "#9fe8dc",
    scriptGlow: "rgba(110,210,255,.5)",
    code: { k: "#a9d8ff", s: "#e8f6ff", f: "#bfe4ff" },
  },

  "golden-hearth": {
    name: "Golden Hearth",
    bgTop: "#0a0703",
    bgBottom: "#000000",
    bgGlow: "#e8b96a",
    bgGlowStrength: 0.02,
    tree: ["#fff8e6", "#f8e6bd", "#efcf93", "#e3b96e", "#d4a453", "#c1913f", "#a87c35"],
    ribbon: ["#fffdf6", "#fdf4e2", "#f8e9cc", "#eed9b0"],
    heart: ["#fffdf8", "#fdf2e2", "#f6e2c4"],
    snow: "#fff6e8",
    dust: "#f3dfb9",
    haze: "#e8c98e",
    bloom: { strength: 0.5, radius: 0.35, threshold: 0.25 },
    pointBright: 1.02,
    starCore: "#fffdf4", starMid: "#f7e3bb", starDust: "#dcb877",
    stream: ["#fff8e8", "#f7e6c8", "#e3c391"],
    vortexA: "#f6e3c2", vortexB: "#c9a25f",
    top: "star", snowDefault: "light",
    ink: "#fdf3e4", inkDim: "rgba(248,234,212,.76)", accent: "#e8c98e",
    scriptGlow: "rgba(232,196,132,.5)",
    code: { k: "#f0d9ab", s: "#fff6e6", f: "#e6c58e" },
  },

  "silver-snow": {
    name: "Silver Snow",
    bgTop: "#030406",
    bgBottom: "#000000",
    bgGlow: "#9fb0c4",
    bgGlowStrength: 0.0,
    tree: ["#ffffff", "#f7f9fb", "#edf1f5", "#e2e8ee", "#d5dde5", "#c6d0db", "#b4c0cd"],
    ribbon: ["#ffffff", "#f2f5f8", "#e0e6ec", "#cfd7e0"],
    heart: ["#ffffff", "#f0f4f8", "#dde5ee"],
    snow: "#ffffff",
    dust: "#e3e9f0",
    haze: "#b9c4d0",
    bloom: { strength: 0.42, radius: 0.34, threshold: 0.24 },
    pointBright: 1.02,
    starCore: "#ffffff", starMid: "#eef3f8", starDust: "#cbd5e0",
    stream: ["#ffffff", "#eef3f8", "#d8e1ea"],
    vortexA: "#eaf0f6", vortexB: "#aab6c4",
    top: "star", snowDefault: "heavy",
    ink: "#f2f6fa", inkDim: "rgba(226,235,244,.74)", accent: "#cfd8e2",
    scriptGlow: "rgba(200,214,230,.45)",
    code: { k: "#dbe1e8", s: "#f4f7fa", f: "#c9d1da" },
  },

  "emerald-velvet": {
    name: "Emerald Velvet",
    bgTop: "#010503",
    bgBottom: "#000000",
    bgGlow: "#1f6b52",
    bgGlowStrength: 0.0,
    tree: ["#d9f7e6", "#94e0bc", "#4fc094", "#1f9c6e", "#0f7a52", "#0a5c3e", "#074433"],
    ribbon: ["#a52f4e", "#8e2240", "#7c1c33", "#691529"],
    ribbonBright: 1.45,
    heart: ["#f2fff9", "#d6f5e6", "#b6e6d0"],
    snow: "#eafff5",
    dust: "#bfe9d6",
    haze: "#2f8f70",
    bloom: { strength: 0.45, radius: 0.35, threshold: 0.25 },
    pointBright: 1.05,
    starCore: "#fffbe8", starMid: "#f2dfae", starDust: "#d8b96f",
    stream: ["#e9fff6", "#c4edda", "#8fd2b4"],
    vortexA: "#cdeee0", vortexB: "#2f8f70",
    sparkle: "#f4d79c",
    top: "star", snowDefault: "light",
    ink: "#f7f1e3", inkDim: "rgba(238,231,213,.74)", accent: "#d8c28c",
    scriptGlow: "rgba(214,190,130,.45)",
    code: { k: "#a8e6cf", s: "#f7f1e3", f: "#d8c28c" },
  },

  "candy-cane": {
    name: "Candy Cane",
    bgTop: "#070203",
    bgBottom: "#000000",
    bgGlow: "#e8364f",
    bgGlowStrength: 0.05,
    tree: ["#ffe8ec", "#ffcdd5", "#ffadb9", "#fa8798", "#ec6277", "#d3445e", "#a92b45"],
    ribbon: ["#ffffff", "#fff2f4", "#ffe2e6", "#ffcdd4"],
    heart: ["#fff2f4", "#ffccd5", "#ff7d92"],
    snow: "#ffffff",
    dust: "#ff9aa8",
    haze: "#e02a44",
    bloom: { strength: 0.5, radius: 0.36, threshold: 0.24 },
    pointBright: 1.06,
    starCore: "#fffaf7", starMid: "#ffc9d1", starDust: "#ea6a7e",
    stream: ["#fff6f6", "#ffd0d7", "#f0617a"],
    vortexA: "#ffe0e5", vortexB: "#c22f4d",
    top: "star", snowDefault: "light",
    ink: "#fff1f2", inkDim: "rgba(255,226,230,.76)", accent: "#ff9aa8",
    scriptGlow: "rgba(255,90,120,.5)",
    code: { k: "#ffb3bd", s: "#fff1e6", f: "#ffd7dd" },
  },

  "midnight-gold": {
    name: "Midnight Gold",
    bgTop: "#0a1834",
    bgBottom: "#020509",
    bgGlow: "#1b3f8f",
    bgGlowStrength: 0.14,
    tree: ["#fff6db", "#ffe9b4", "#f8d388", "#e9bd5f", "#d3a145", "#b3832f", "#8d6321"],
    ribbon: ["#fff8e2", "#ffe9b6", "#f3cf80", "#d9ac55"],
    heart: ["#fffdf2", "#ffeec2", "#f2d68f"],
    snow: "#fdf7e6",
    dust: "#f0dcae",
    haze: "#3b5fa8",
    bloom: { strength: 0.52, radius: 0.35, threshold: 0.22 },
    pointBright: 1.06,
    starCore: "#fffdf0", starMid: "#ffe7ad", starDust: "#d9ae57",
    stream: ["#fff9e7", "#ffe7b8", "#e6c37b"],
    vortexA: "#ffe9b8", vortexB: "#3b5fa8",
    top: "star", snowDefault: "light",
    ink: "#fdf4dd", inkDim: "rgba(246,235,206,.76)", accent: "#e7c777",
    scriptGlow: "rgba(230,196,120,.5)",
    code: { k: "#ffe1a3", s: "#fff8e6", f: "#c9d8ff" },
  },

  "gingerbread": {
    name: "Gingerbread",
    bgTop: "#080503",
    bgBottom: "#000000",
    bgGlow: "#8a4b28",
    bgGlowStrength: 0.05,
    tree: ["#c08d5e", "#ae7a4d", "#9a673f", "#845534", "#6d4429", "#573620", "#3f2615"],
    ribbon: ["#fff8ec", "#fbeed8", "#f4dfc2", "#e8cca6"],
    heart: ["#fff6e8", "#f6e2c3", "#e0bc8e"],
    snow: "#fff4e4",
    dust: "#d9b489",
    haze: "#8f5530",
    bloom: { strength: 0.44, radius: 0.35, threshold: 0.26 },
    pointBright: 1.0,
    starCore: "#fffdf4", starMid: "#f6e0b8", starDust: "#c9955f",
    stream: ["#fff7ea", "#f6e2c4", "#d9a877"],
    vortexA: "#f5e2c6", vortexB: "#96684a",
    sparkle: "#f3c98f",
    top: "heart", snowDefault: "light",
    ink: "#f9edd9", inkDim: "rgba(240,226,205,.75)", accent: "#dcae7d",
    scriptGlow: "rgba(220,170,110,.45)",
    code: { k: "#e8c9a3", s: "#fbf1df", f: "#d8b27f" },
  },
};

const TOP_VALUES = ["heart", "star"];
const SNOW_VALUES = ["none", "light", "heavy"];
const ENDING_VALUES = ["script", "letter"];
const LANG_VALUES = ["en", "zh"];
const MUSIC_ID_RE = /^id:\d{1,12}$/;

function cleanMusic(v) {
  if (typeof v !== "string") return "";
  const s = v.trim();
  if (Object.prototype.hasOwnProperty.call(MUSIC_PRESETS, s)) return s;
  if (MUSIC_ID_RE.test(s)) return s;
  return "";
}

// 中日韩字符（含假名、谚文、CJK 扩展、全角标点）
const CJK_RE = /[\u2e80-\u9fff\u3040-\u30ff\uac00-\ud7af\uf900-\ufaff\ufe30-\ufe4f\uff00-\uffef]/;
const ZWJ = 0x200d;

const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

function stripControl(s) {
  return s.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f\u200b-\u200f\u2028\u2029]/g, "");
}

/* 按字符（码位）截断：不切坏中文；尽量不把 emoji 的 ZWJ 组合切开 */
export function truncateChars(s, n) {
  const arr = Array.from(s);
  if (arr.length <= n) return s;
  const out = arr.slice(0, n);
  const next = arr[n];
  const cp = next ? next.codePointAt(0) : 0;
  const joining =
    cp === ZWJ ||
    (cp >= 0xfe00 && cp <= 0xfe0f) ||
    (cp >= 0x1f3fb && cp <= 0x1f3ff) ||
    (cp >= 0x0300 && cp <= 0x036f) ||
    (cp >= 0xe0020 && cp <= 0xe007f);
  if (joining && out.length) out.pop();
  while (out.length && out[out.length - 1].codePointAt(0) === ZWJ) out.pop();
  return out.join("");
}

function cleanText(v, max, fallback) {
  if (typeof v !== "string") return fallback;
  const s = truncateChars(stripControl(v).trim(), max);
  return s || fallback;
}

/* ---------------- 校验 ---------------- */
export function normalize(raw) {
  const src = isObj(raw) ? raw : {};

  // 先把能看出语言的部分取出来，lang 缺省时据此判断
  const probeTo = typeof src.to === "string" ? src.to : "";
  const probeFrom = typeof src.from === "string" ? src.from : "";
  let probeMsg = "";
  if (Array.isArray(src.msg)) probeMsg = src.msg.filter((x) => typeof x === "string").join("");
  else if (typeof src.msg === "string") probeMsg = src.msg;
  const autoZh = CJK_RE.test(probeTo + probeMsg + probeFrom);

  const lang = LANG_VALUES.includes(src.lang) ? src.lang : autoZh ? "zh" : "en";
  const zh = lang === "zh";

  const theme = THEME_IDS.includes(src.theme) ? src.theme : "rose-night";
  const t = THEMES[theme];

  const defTo = zh ? "亲爱的你" : "my dearest";
  const defFrom = zh ? "我" : "Me";

  const to = cleanText(src.to, LIMITS.to, defTo);
  const from = cleanText(src.from, LIMITS.from, defFrom);

  let lines = [];
  if (Array.isArray(src.msg)) {
    lines = src.msg.filter((x) => typeof x === "string");
  } else if (typeof src.msg === "string") {
    // 兼容旧链接：msg=a|b|c
    lines = src.msg.split(/[|\n]/);
  }
  const msg = lines
    .map((x) => truncateChars(stripControl(x).trim(), LIMITS.line))
    .filter(Boolean)
    .slice(0, LIMITS.lines);

  return {
    v: 1,
    theme,
    to,
    msg: msg.length ? msg : DEFAULT_MSG[lang].slice(),
    from,
    lang,
    top: TOP_VALUES.includes(src.top) ? src.top : t.top,
    snow: SNOW_VALUES.includes(src.snow) ? src.snow : t.snowDefault,
    meteors: typeof src.meteors === "boolean" ? src.meteors : true,
    ribbon: typeof src.ribbon === "boolean" ? src.ribbon : true,
    ending: ENDING_VALUES.includes(src.ending) ? src.ending : "script",
    code: typeof src.code === "boolean" ? src.code : false,
    gate: typeof src.gate === "boolean" ? src.gate : true,
    music: cleanMusic(src.music),
  };
}

/* ---------------- 编解码 ---------------- */
export function encode(cfg) {
  const json = JSON.stringify(normalize(cfg));
  const bytes = new TextEncoder().encode(json);
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

export function decode(s) {
  try {
    if (typeof s !== "string" || !s) return normalize({});
    let t = s.replace(/-/g, "+").replace(/_/g, "/");
    while (t.length % 4) t += "=";
    const bin = atob(t);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const json = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    const obj = JSON.parse(json);
    return normalize(obj);
  } catch {
    return normalize({});
  }
}

/* ---------------- 从当前地址读配置 ---------------- */
export function cfgFromLocation(href = location.href) {
  try {
    const u = new URL(href);
    if (u.hash && u.hash.length > 1) return decode(u.hash.slice(1));
    const q = u.searchParams;
    const raw = {};
    if (q.get("to")) raw.to = q.get("to");
    if (q.get("msg")) raw.msg = q.get("msg").split("|");
    if (q.get("from")) raw.from = q.get("from");
    const th = q.get("theme");
    if (th) raw.theme = th === "pink" ? "rose-night" : th === "aurora" ? "aurora-ice" : th;
    return normalize(raw);
  } catch {
    return normalize({});
  }
}

export function buildHashUrl(base, cfg) {
  return base.replace(/\/+$/, "") + "/c/#" + encode(cfg);
}

/* 原始地址里到底写了哪些字段（校验前）。回复卡时用来判断原卡有没有落款。 */
export function rawFromLocation(href = location.href) {
  try {
    const u = new URL(href);
    if (u.hash && u.hash.length > 1) {
      let t = u.hash.slice(1).replace(/-/g, "+").replace(/_/g, "/");
      while (t.length % 4) t += "=";
      const bin = atob(t);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      const obj = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
      return isObj(obj) ? obj : {};
    }
    const out = {};
    u.searchParams.forEach((v, k) => {
      if (k !== "seek" && k !== "freeze" && k !== "preview" && k !== "p") out[k] = v;
    });
    return out;
  } catch {
    return {};
  }
}
