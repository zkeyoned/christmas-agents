/* ============================================================
   3D 粒子圣诞树 · 电子贺卡
   Three.js r160（CDN，固定版本）· 无构建步骤
   配置解析与主题表在 config.js（与 cardlink.py 同规则）。
   ============================================================ */
import * as THREE from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { THEMES, THEME_IDS, MUSIC_PRESETS, SITE_BASE, cfgFromLocation, rawFromLocation } from "./config.js";
import { lookupTrack } from "./itunes.js";

/* ---------------- 基础工具 ---------------- */
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smoothstep = (a, b, x) => {
  const t = clamp((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
const easeInOutCubic = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
const lerp = (a, b, t) => a + (b - a) * t;

function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/* ---------------- 参数与文案（来自 config.js，与 cardlink.py 同规则） ---------------- */
const q = new URLSearchParams(location.search);
const FREEZE = q.get("freeze") === "1";
// 做卡页的预览框带 preview=1：不显示封面、直接播到结尾定格
const PREVIEW = q.get("preview") === "1";
const CFG = cfgFromLocation();

const state = {
  to: CFG.to,
  msg: CFG.msg.slice(),
  from: CFG.from,
  theme: CFG.theme,
  lang: CFG.lang,
  top: CFG.top,
  snow: CFG.snow,
  meteors: CFG.meteors,
  ribbon: CFG.ribbon,
  ending: CFG.ending,
  code: CFG.code,
  gate: CFG.gate,
  music: CFG.music,
};

const SEEK = clamp(parseFloat(q.get("seek") || "0") || 0, 0, 60);

/* ---------------- 开卡封面 ----------------
   gate=true 时先看封面，点一下才启动时间线（省电，也保证收件人从头看到）。
   预览框（preview=1）与带 seek= 的调试地址不显示封面。 */
const GATE_ON = state.gate && !PREVIEW && !q.has("seek");
let started = !GATE_ON;
let gateOpening = false;
const gateEl = document.getElementById("gate");

function buildGate() {
  if (!GATE_ON) {
    gateEl.remove();
    return;
  }
  document.body.dataset.gate = "1";
  document.getElementById("gateKicker").textContent = state.lang === "zh" ? "致" : "To";
  document.getElementById("gateTo").textContent = state.to;
  document.getElementById("gateFrom").textContent =
    (state.lang === "zh" ? "来自 " : "from ") + state.from;
  gateEl.addEventListener("click", openGate);
  gateEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      openGate();
    }
  });
}

function openGate() {
  if (!GATE_ON || gateOpening) return;
  gateOpening = true;
  gateEl.classList.add("open");
  playMusic();
  setTimeout(() => {
    started = true;
    startMs = performance.now();
    gateEl.classList.add("gone");
    setTimeout(() => gateEl.remove(), 700);
  }, 560);
}

/* ---------------- 时间线 ---------------- */
const T = {
  // Key 12/6：开头做成流星雨，其中一颗流星减速停下来、留在夜空里变成那颗星
  // 04:1x Key：流星雨太短 → 拉长约 2 秒；树长好到丝带开始再紧 0.5 秒
  meteorKeyStart: 2.0,
  meteorKeyDur: 1.6,
  streamStart: 0.15,
  streamSweep: 2.15,
  starIntroStart: 3.1,
  starIntroEnd: 4.3,
  starSinkStart: 4.4,
  starSinkEnd: 5.75,
  vortexStart: 4.35,
  gatherStart: 4.95,
  gatherEnd: 10.4,
  form: 10.35,
  ribbonStart: 10.25,
  ribbonEnd: 13.05,
  heartStart: 10.5,
  heartEnd: 12.95,
  merry: 13.55,
  zhBase: 14.2,
  ambientMeteors: 11.2,
  introMeteorsFade: 5.0,
};

/* ---------------- 渲染器 / 相机 ---------------- */
const canvas = document.getElementById("scene");
const renderer = new THREE.WebGLRenderer({
  canvas,
  antialias: false,
  alpha: false,
  powerPreference: "high-performance",
});
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NoToneMapping;
renderer.setClearColor(0x000000, 1);

const isTouch = window.matchMedia("(pointer: coarse)").matches;
const isSmall = window.innerWidth < 760;
const LOW = isTouch || isSmall || (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 4);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 400);

const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const bloomPass = new UnrealBloomPass(new THREE.Vector2(1280, 800), 0.72, 0.62, 0.2);
composer.addPass(bloomPass);
composer.addPass(new OutputPass());

/* ---------------- 全屏背景 ---------------- */
const bgUniforms = {
  uTop: { value: new THREE.Color(THEMES[state.theme].bgTop) },
  uBottom: { value: new THREE.Color(THEMES[state.theme].bgBottom) },
  uGlow: { value: new THREE.Color(THEMES[state.theme].bgGlow) },
  uGlowStrength: { value: THEMES[state.theme].bgGlowStrength },
  uTime: { value: 0 },
};
const bgMat = new THREE.ShaderMaterial({
  uniforms: bgUniforms,
  depthTest: false,
  depthWrite: false,
  vertexShader: /* glsl */ `
    varying vec2 vUv;
    void main(){ vUv = uv; gl_Position = vec4(position.xy, 1.0, 1.0); }
  `,
  fragmentShader: /* glsl */ `
    uniform vec3 uTop, uBottom, uGlow;
    uniform float uGlowStrength, uTime;
    varying vec2 vUv;
    float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
    void main(){
      vec3 col = mix(uBottom, uTop, smoothstep(0.0, 1.0, vUv.y));
      col += (hash(vUv * 913.0 + uTime * 0.02) - 0.5) * 0.006;
      gl_FragColor = vec4(max(col, 0.0), 1.0);
    }
  `,
});
const bgQuad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), bgMat);
bgQuad.frustumCulled = false;
bgQuad.renderOrder = -100;
scene.add(bgQuad);

/* ---------------- 光晕贴图 ---------------- */
function makeGlowTexture() {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const ctx = c.getContext("2d");
  const g = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
  g.addColorStop(0.0, "rgba(255,255,255,1)");
  g.addColorStop(0.18, "rgba(255,255,255,0.55)");
  g.addColorStop(0.45, "rgba(255,255,255,0.14)");
  g.addColorStop(1.0, "rgba(255,255,255,0)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}
const GLOW_TEX = makeGlowTexture();

function makeFlareTexture() {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 32;
  const x = c.getContext("2d");
  const g = x.createLinearGradient(0, 0, 256, 0);
  g.addColorStop(0.0, "rgba(255,255,255,0)");
  g.addColorStop(0.32, "rgba(255,190,225,0.28)");
  g.addColorStop(0.47, "rgba(255,220,240,0.85)");
  g.addColorStop(0.5, "rgba(255,255,255,1)");
  g.addColorStop(0.53, "rgba(255,220,240,0.85)");
  g.addColorStop(0.68, "rgba(255,190,225,0.28)");
  g.addColorStop(1.0, "rgba(255,255,255,0)");
  x.fillStyle = g;
  x.fillRect(0, 0, 256, 32);
  const v = x.createLinearGradient(0, 0, 0, 32);
  v.addColorStop(0.0, "rgba(255,255,255,0)");
  v.addColorStop(0.5, "rgba(255,255,255,1)");
  v.addColorStop(1.0, "rgba(255,255,255,0)");
  x.globalCompositeOperation = "destination-in";
  x.fillStyle = v;
  x.fillRect(0, 0, 256, 32);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}
const FLARE_TEX = makeFlareTexture();

/* ---------------- 着色器 ---------------- */
const PARTICLE_VERT = /* glsl */ `
  uniform float uTime;
  uniform float uProgress;
  uniform float uPixelScale;
  uniform float uBright;
  uniform float uCloud;
  uniform float uCloudAlpha;
  attribute vec3 aStart;
  attribute vec3 aColor;
  attribute float aSize;
  attribute float aSeed;
  attribute float aDelay;
  attribute float aAlpha;
  varying vec3 vColor;
  varying float vAlpha;

  vec3 rotY(vec3 p, float a){
    float c = cos(a), s = sin(a);
    return vec3(c * p.x + s * p.z, p.y, -s * p.x + c * p.z);
  }
  float easeInOutCubic(float x){
    return x < 0.5 ? 4.0 * x * x * x : 1.0 - pow(-2.0 * x + 2.0, 3.0) / 2.0;
  }

  void main(){
    float local = clamp((uProgress - aDelay * 0.5) / max(1.0 - aDelay * 0.5, 0.001), 0.0, 1.0);
    float e = easeInOutCubic(local);

    vec3 s = aStart * (1.0 + uCloud * 0.42);
    vec3 p = mix(s, position, e);

    float swirl = (1.0 - e) * (0.85 + aSeed * 3.6) + uTime * 0.15 * (1.0 - e);
    p = rotY(p, swirl);
    p.y += sin(e * 3.14159265) * (aSeed - 0.42) * 1.3;

    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;

    float tw = 0.72 + 0.28 * sin(uTime * (0.22 + aSeed * 0.5) + aSeed * 43.0);
    gl_PointSize = max(aSize * uPixelScale / max(-mv.z, 1.0), 1.15);

    vColor = aColor * uBright;
    vAlpha = aAlpha * tw * mix(0.32, 1.0, e) * uCloudAlpha;
  }
`;

const PARTICLE_FRAG = /* glsl */ `
  varying vec3 vColor;
  varying float vAlpha;
  void main(){
    vec2 uv = gl_PointCoord - 0.5;
    float d = dot(uv, uv);
    if (d > 0.25) discard;
    float core = exp(-d * 30.0);
    float halo = exp(-d * 8.5) * 0.42;
    float a = (core + halo) * vAlpha;
    if (a < 0.002) discard;
    gl_FragColor = vec4(vColor, a);
  }
`;

const RIBBON_VERT = /* glsl */ `
  uniform float uTime;
  uniform float uDraw;
  uniform float uPixelScale;
  uniform float uBright;
  attribute vec3 aColor;
  attribute float aPath;
  attribute float aSize;
  attribute float aSeed;
  attribute float aAlpha;
  varying vec3 vColor;
  varying float vAlpha;

  void main(){
    vec3 p = position;
    p.y += sin(uTime * 0.45 + aSeed * 6.2831) * 0.01;

    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;

    // 转到树后的那一段变暗，做出前后遮挡的立体感
    vec4 wp = modelMatrix * vec4(p, 1.0);
    float front = smoothstep(-2.4, 2.4, wp.z);

    float vis = smoothstep(aPath - 0.003, aPath + 0.003, uDraw);
    float head = smoothstep(0.045, 0.0, abs(aPath - uDraw)) * step(uDraw, 0.998);
    float flow = 0.78 + 0.22 * sin(aPath * 34.0 - uTime * 1.3 + aSeed * 2.0);
    float topFade = mix(1.0, 0.78, smoothstep(5.8, 9.2, p.y));

    gl_PointSize = max(aSize * uPixelScale / max(-mv.z, 1.0), 1.0);
    vColor = aColor * uBright * flow * (1.0 + 1.2 * head) * topFade * mix(0.1, 1.0, front);
    vAlpha = aAlpha * vis * (0.85 + 0.5 * head) * topFade * mix(0.12, 1.0, front);
  }
`;

const SNOW_VERT = /* glsl */ `
  uniform float uTime;
  uniform float uPixelScale;
  attribute float aSize;
  attribute float aSpeed;
  attribute float aPhase;
  attribute float aAlpha;
  varying float vAlpha;
  void main(){
    vec3 p = position;
    p.y = mod(p.y - uTime * aSpeed, 22.0) - 4.0;
    p.x += sin(uTime * 0.28 + aPhase * 6.2831) * 1.5;
    p.z += cos(uTime * 0.19 + aPhase * 6.2831) * 0.7;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = max(aSize * uPixelScale / max(-mv.z, 1.0), 1.0);
    vAlpha = aAlpha * (0.55 + 0.45 * sin(uTime * 0.6 + aPhase * 23.0));
  }
`;

const STAR_VERT = /* glsl */ `
  uniform float uTime;
  uniform float uPR;
  attribute float aSize;
  attribute float aSeed;
  attribute float aAlpha;
  attribute vec3 aColor;
  varying vec3 vColor;
  varying float vAlpha;
  void main(){
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = aSize * uPR;
    float tw = pow(0.5 + 0.5 * sin(uTime * (0.18 + aSeed * 0.35) + aSeed * 31.0), 2.0);
    vColor = aColor;
    vAlpha = aAlpha * (0.3 + 0.7 * tw);
  }
`;

const DUST_VERT = /* glsl */ `
  uniform float uTime;
  uniform float uPixelScale;
  attribute float aSize;
  attribute float aSeed;
  attribute float aAlpha;
  varying float vAlpha;
  vec3 rotY(vec3 p, float a){
    float c = cos(a), s = sin(a);
    return vec3(c * p.x + s * p.z, p.y, -s * p.x + c * p.z);
  }
  void main(){
    vec3 p = rotY(position, uTime * 0.018 * (0.4 + aSeed));
    p.y += sin(uTime * 0.13 + aSeed * 21.0) * 0.5;
    p.x += sin(uTime * 0.09 + aSeed * 9.0) * 0.4;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = max(aSize * uPixelScale / max(-mv.z, 1.0), 1.0);
    vAlpha = aAlpha * (0.55 + 0.45 * sin(uTime * 0.25 + aSeed * 17.0));
  }
`;

const SIMPLE_FRAG = /* glsl */ `
  uniform vec3 uColor;
  varying float vAlpha;
  void main(){
    vec2 uv = gl_PointCoord - 0.5;
    float d = dot(uv, uv);
    if (d > 0.25) discard;
    float a = exp(-d * 16.0) * vAlpha;
    if (a < 0.002) discard;
    gl_FragColor = vec4(uColor, a);
  }
`;

/* ---------------- 世界构建 ---------------- */
const H = 9.7;
const R = 4.15;
const LAYERS = 8;
let world = null;
let worldParts = null;

// 松树：一根根树枝长出来（12 层、每层十几根，越往外越下垂），粒子像松针一样沿树枝撒；
// 另有少量内部填充和外圈光晕，剪影才是一层层往下垂的。思路参考 Key 给的极光版，代码自写。
let BRANCHES = null;
function makeBranches() {
  const rand = mulberry32(240611);
  const list = [];
  const tiers = 12;
  for (let i = 0; i < tiers; i++) {
    const h = 0.025 + i * 0.074;
    const n = Math.round(18 - i * 1.05);
    for (let j = 0; j < n; j++) {
      const ang = (j + (rand() - 0.5) * 0.7) * (Math.PI * 2) / n + i * 1.37;
      const len = R * Math.pow(1 - h, 0.92) * (0.84 + 0.2 * rand());
      const drop = H * (0.095 + 0.085 * rand());
      list.push({ y: H * (h + (rand() - 0.5) * 0.03), ang, len, drop });
    }
  }
  return list;
}

function treeSurface(rand, out) {
  if (!BRANCHES) BRANCHES = makeBranches();
  const pick = rand();
  if (pick < 0.04) {
    // 树尖
    const t = rand();
    out.y = 8.55 + t * (H - 8.55);
    const rr = Math.pow(1 - t, 1.2) * 0.8 * Math.sqrt(rand());
    const a = rand() * Math.PI * 2;
    out.x = Math.cos(a) * rr; out.z = Math.sin(a) * rr;
    out.u = 0.6; out.yn = out.y / H;
    return out;
  }
  if (pick < 0.80) {
    // 松针：沿某根树枝分布，靠外更下垂、更细
    const br = BRANCHES[Math.floor(rand() * BRANCHES.length)];
    const l = 0.18 + 0.82 * Math.pow(rand(), 0.72);
    const along = br.len * l;
    const spread = br.len * (0.66 - 0.52 * l);
    const side = (rand() + rand() - 1) * spread * 0.5;
    const tuft = (rand() + rand() - 1) * spread * 0.1;
    const a = br.ang + (1 - l) * 0.2 * Math.sin(br.ang * 3);
    out.x = Math.cos(a) * along - Math.sin(a) * side;
    out.z = Math.sin(a) * along + Math.cos(a) * side;
    out.y = Math.max(0.02, br.y + br.drop * Math.pow(1 - l, 1.6) - br.drop * 0.55 + tuft + 0.02 * H * Math.pow(l, 5));
    out.u = l; out.yn = out.y / H;
    return out;
  }
  const yy = Math.pow(rand(), 0.9);
  out.y = 0.1 + yy * (H - 0.6);
  const env = R * Math.pow(Math.max(1 - out.y / H, 0.02), 0.92);
  const a = rand() * Math.PI * 2;
  let rr;
  if (pick < 0.93) {
    // 内部填充：让树身「满」
    rr = env * (rand() < 0.6 ? 0.55 + 0.35 * Math.pow(rand(), 0.8) : 0.15 + 0.5 * Math.sqrt(rand()));
    out.u = rr / Math.max(env, 0.02) * 0.8;
  } else {
    // 外圈光晕：边缘柔一点
    rr = env * (0.78 + 0.3 * Math.pow(rand(), 0.7)) * (1 + 0.05 * Math.sin(out.y * 8 + Math.sin(a * 3)));
    out.u = 0.7;
  }
  out.x = Math.cos(a) * rr; out.z = Math.sin(a) * rr; out.yn = out.y / H;
  return out;
}

// 任意高度处的树体轮廓半径（用于让丝带贴着树枝外沿绕）
function silhouetteR(y) {
  let best = 0.05;
  for (let k = 0; k < LAYERS; k++) {
    const top = 1.15 + k * 1.07;
    const rk = R * Math.pow(1 - k / (LAYERS + 0.15), 0.92);
    const dy = top - y;
    if (dy <= 0.02 || dy >= 1.58) continue;
    const u = Math.pow(dy / 1.45, 1 / 1.85);
    if (u <= 1) best = Math.max(best, rk * u * (1 + 0.34 * Math.pow(u, 2.2)));
  }
  const base = R * Math.pow(Math.max(1 - y / H, 0.02), 0.92);
  return Math.max(best, base * 0.86);
}

function makeMat(theme) {
  return {
    vertexShader: PARTICLE_VERT,
    fragmentShader: PARTICLE_FRAG,
    uniforms: {
      uTime: { value: 0 },
      uProgress: { value: 0 },
      uPixelScale: { value: 1000 },
      uBright: { value: 1 },
      uCloud: { value: 0 },
      uCloudAlpha: { value: 1 },
    },
    transparent: true,
    depthWrite: false,
    depthTest: true,
    blending: THREE.AdditiveBlending,
  };
}

function randomUnit(rand) {
  const u = rand() * 2 - 1;
  const a = rand() * Math.PI * 2;
  const r = Math.sqrt(1 - u * u);
  return [r * Math.cos(a), u, r * Math.sin(a)];
}

function pickColor(list, rand) {
  return new THREE.Color(list[Math.floor(rand() * list.length)]);
}

function buildTree(theme, count) {
  const rand = mulberry32(20251224 + (LOW ? 7 : 0) + THEME_IDS.indexOf(state.theme) * 11);
  const pos = new Float32Array(count * 3);
  const start = new Float32Array(count * 3);
  const col = new Float32Array(count * 3);
  const size = new Float32Array(count);
  const seed = new Float32Array(count);
  const delay = new Float32Array(count);
  const alpha = new Float32Array(count);
  const sizeBase = LOW ? 0.032 : 0.0195;
  const sizeVar = LOW ? 0.045 : 0.023;
  const pal = theme.tree;
  const p = { x: 0, y: 0, z: 0, u: 0, yn: 0 };

  for (let i = 0; i < count; i++) {
    const ground = i >= count - (LOW ? 40 : 80);
    if (ground) {
      const ga = rand() * Math.PI * 2;
      const gr = 2.4 + Math.pow(rand(), 0.7) * 2.2;
      pos[i * 3] = Math.cos(ga) * gr;
      pos[i * 3 + 1] = rand() * 0.22;
      pos[i * 3 + 2] = Math.sin(ga) * gr * 0.8;

      const ca0 = rand() * Math.PI * 2;
      const cr0 = 1.2 + Math.sqrt(rand()) * 4.3;
      start[i * 3] = Math.cos(ca0) * cr0 * 1.06;
      start[i * 3 + 1] = 0.05 + rand() * 0.32;
      start[i * 3 + 2] = Math.sin(ca0) * cr0 * 0.8;

      const cg = new THREE.Color(theme.dust);
      cg.multiplyScalar(0.7 + rand() * 0.35);
      col[i * 3] = cg.r; col[i * 3 + 1] = cg.g; col[i * 3 + 2] = cg.b;
      size[i] = sizeBase * (0.75 + rand() * 0.85);
      alpha[i] = 0.2 + rand() * 0.24;
      seed[i] = rand();
      delay[i] = 0.85 + rand() * 0.15;
      continue;
    }

    treeSurface(rand, p);
    pos[i * 3] = p.x;
    pos[i * 3 + 1] = p.y;
    pos[i * 3 + 2] = p.z;

    const ca = rand() * Math.PI * 2;
    const cr = 1.2 + Math.sqrt(rand()) * 4.3;
    start[i * 3] = Math.cos(ca) * cr * 1.06;
    start[i * 3 + 1] = 0.05 + rand() * 0.32;
    start[i * 3 + 2] = Math.sin(ca) * cr * 0.8 + (rand() - 0.5) * 0.6;

    // 外沿偏白偏亮，往树心逐渐变成深玫瑰粉
    const outer = smoothstep(0.42, 0.97, p.u);
    const idx = clamp(Math.floor((1 - p.u) * (pal.length - 1) + (rand() - 0.5) * 1.7), 0, pal.length - 1);
    const c = new THREE.Color(pal[idx]);
    c.lerp(new THREE.Color("#ffffff"), outer * 0.05);
    c.multiplyScalar(0.8 + rand() * 0.3);
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;

    let s = sizeBase + Math.pow(rand(), 2.6) * sizeVar;
    s *= 0.9 + outer * 0.2;
    let a = (0.55 + 0.26 * outer) * (0.85 + rand() * 0.15);
    const ang = Math.atan2(p.z, p.x);
    a *= 0.9 + 0.1 * Math.sin(ang * 6.0 + p.y * 1.7);
    if (p.yn > 0.82) a *= 1 - smoothstep(0.82, 0.99, p.yn) * 0.35;
    if (p.yn < 0.16) a *= 0.72 + p.yn * 1.75;
    size[i] = s;
    alpha[i] = a;
    seed[i] = rand();
    delay[i] = clamp(p.yn * 0.5 + rand() * 0.3);
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("aStart", new THREE.BufferAttribute(start, 3));
  geo.setAttribute("aColor", new THREE.BufferAttribute(col, 3));
  geo.setAttribute("aSize", new THREE.BufferAttribute(size, 1));
  geo.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  geo.setAttribute("aDelay", new THREE.BufferAttribute(delay, 1));
  geo.setAttribute("aAlpha", new THREE.BufferAttribute(alpha, 1));

  const mat = new THREE.ShaderMaterial(makeMat(theme));
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  return { pts, mat };
}

// 树上稀疏散落的四芒星闪光
const SPARKLE_VERT = /* glsl */ `
  uniform float uTime;
  uniform float uPixelScale;
  uniform float uProgress;
  attribute vec3 aColor;
  attribute float aSize;
  attribute float aSeed;
  attribute float aAlpha;
  varying vec3 vColor;
  varying float vAlpha;
  float easeInOutCubic(float x){
    return x < 0.5 ? 4.0 * x * x * x : 1.0 - pow(-2.0 * x + 2.0, 3.0) / 2.0;
  }
  void main(){
    float e = easeInOutCubic(clamp((uProgress - aSeed * 0.35) / 0.65, 0.0, 1.0));
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    gl_Position = projectionMatrix * mv;
    float tw = pow(0.5 + 0.5 * sin(uTime * (0.55 + aSeed * 0.7) + aSeed * 47.0), 5.0);
    gl_PointSize = max(aSize * uPixelScale / max(-mv.z, 1.0), 1.5);
    vColor = aColor * (0.75 + tw * 1.25);
    vAlpha = aAlpha * (0.18 + tw * 1.35) * e;
  }
`;

const SPARKLE_FRAG = /* glsl */ `
  varying vec3 vColor;
  varying float vAlpha;
  void main(){
    vec2 uv = gl_PointCoord - 0.5;
    float ax = abs(uv.x), ay = abs(uv.y);
    float core = exp(-dot(uv, uv) * 110.0) * 1.5;
    float arms = exp(-ax * 22.0 - ay * 3.6) + exp(-ay * 22.0 - ax * 3.6);
    float a = (core + arms * 0.6) * vAlpha;
    if (a < 0.002) discard;
    gl_FragColor = vec4(vColor, a);
  }
`;

function buildSparkles(theme, count) {
  const rand = mulberry32(424242);
  const pos = new Float32Array(count * 3);
  const col = new Float32Array(count * 3);
  const size = new Float32Array(count);
  const seed = new Float32Array(count);
  const alpha = new Float32Array(count);
  const p = { x: 0, y: 0, z: 0, u: 0, yn: 0 };
  for (let i = 0; i < count; i++) {
    do { treeSurface(rand, p); } while (p.u < 0.7);
    pos[i * 3] = p.x;
    pos[i * 3 + 1] = p.y;
    pos[i * 3 + 2] = p.z;
    const c = new THREE.Color(theme.sparkle || theme.tree[Math.floor(rand() * 3)]);
    c.lerp(new THREE.Color("#ffffff"), theme.sparkle ? 0.15 : 0.6);
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
    size[i] = (LOW ? 0.12 : 0.085) + rand() * (LOW ? 0.09 : 0.07);
    alpha[i] = 0.8 + rand() * 0.6;
    seed[i] = rand();
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("aColor", new THREE.BufferAttribute(col, 3));
  geo.setAttribute("aSize", new THREE.BufferAttribute(size, 1));
  geo.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  geo.setAttribute("aAlpha", new THREE.BufferAttribute(alpha, 1));
  const mat = new THREE.ShaderMaterial({
    vertexShader: SPARKLE_VERT,
    fragmentShader: SPARKLE_FRAG,
    uniforms: {
      uTime: { value: 0 },
      uPixelScale: { value: 1000 },
      uProgress: { value: 0 },
    },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  return { pts, mat };
}

function helixPoint(s, out = new THREE.Vector3()) {
  const y = 0.55 + s * 8.55;
  // 贴着树的平滑外包络绕（不跟着每层锯齿进出），只略浮在树枝外沿
  const r = R * 1.02 * Math.pow(Math.max(1 - y / H, 0.03), 0.92) + 0.18;
  const ang = s * Math.PI * 2 * 4.2 + 0.55;
  const wob = Math.sin(s * 24.0) * 0.04;
  return out.set(Math.cos(ang) * (r + wob), y, Math.sin(ang) * (r + wob));
}

function buildRibbon(theme, count) {
  const rand = mulberry32(99117);
  const pos = new Float32Array(count * 3);
  const col = new Float32Array(count * 3);
  const path = new Float32Array(count);
  const size = new Float32Array(count);
  const seed = new Float32Array(count);
  const alpha = new Float32Array(count);
  const sizeBase = LOW ? 0.062 : 0.034;
  const v = new THREE.Vector3();

  for (let i = 0; i < count; i++) {
    let s = rand();
    let tail = false;
    if (rand() < 0.2) { s = clamp(s - 0.003 * (1 + rand() * 4)); tail = true; }
    helixPoint(s, v);

    // 宽的柔光带：沿竖直方向铺开，向上逐渐变细，边缘虚化
    const bandW = 0.46 - 0.22 * s;
    const off = (rand() * 2 - 1) * bandW * 0.5;
    const edge = 1 - Math.min(1, Math.abs(off) / (bandW * 0.5 + 0.001));
    const ang = Math.atan2(v.z, v.x);
    const radial = (rand() - 0.5) * 0.10;
    const halo = rand() < 0.3;

    pos[i * 3] = v.x + Math.cos(ang) * radial;
    pos[i * 3 + 1] = v.y + off;
    pos[i * 3 + 2] = v.z + Math.sin(ang) * radial;
    path[i] = s;

    const c = pickColor(theme.ribbon, rand);
    c.multiplyScalar(0.92 + rand() * 0.16);
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;

    let sz = sizeBase * (0.8 + rand() * 0.8) * (tail ? 0.7 : 1);
    let al = (tail ? 0.6 : 1.0) * (0.55 + edge * 0.45) * (0.85 + rand() * 0.15) * 0.92;
    if (halo) { sz *= 2.6; al *= 0.2; }
    size[i] = sz;
    alpha[i] = al;
    seed[i] = rand();
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("aColor", new THREE.BufferAttribute(col, 3));
  geo.setAttribute("aPath", new THREE.BufferAttribute(path, 1));
  geo.setAttribute("aSize", new THREE.BufferAttribute(size, 1));
  geo.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  geo.setAttribute("aAlpha", new THREE.BufferAttribute(alpha, 1));

  const mat = new THREE.ShaderMaterial({
    vertexShader: RIBBON_VERT,
    fragmentShader: PARTICLE_FRAG,
    uniforms: {
      uTime: { value: 0 },
      uDraw: { value: 0 },
      uPixelScale: { value: 1000 },
      uBright: { value: 1 },
    },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  pts.renderOrder = 5;
  return { pts, mat };
}

function sdHeart(px, py) {
  const x = Math.abs(px);
  if (py + x > 1) {
    const dx = x - 0.25, dy = py - 0.75;
    return Math.sqrt(dx * dx + dy * dy) - 0.353553;
  }
  const qx = 0.5 * Math.max(x + py, 0);
  const a = Math.hypot(x, py - 1);
  const b = Math.hypot(x - qx, py - qx);
  return Math.sqrt(Math.min(a * a, b * b)) * (x - py < 0 ? -1 : 1);
}

function buildHeart(theme, count) {
  const rand = mulberry32(775511);
  const pos = new Float32Array(count * 3);
  const start = new Float32Array(count * 3);
  const col = new Float32Array(count * 3);
  const size = new Float32Array(count);
  const seed = new Float32Array(count);
  const delay = new Float32Array(count);
  const alpha = new Float32Array(count);
  const SC = 1.05;           // 半宽约 1.05，整颗心约树宽的 1/4
  const cy = 9.6;   // 心尖压在树尖（H=9.7）上，不让树尖戳进心里
  const sizeBase = LOW ? 0.022 : 0.0145;

  for (let i = 0; i < count; i++) {
    // 在心形 SDF 的包围盒里均匀撒点，填满心形内部（避免参数方程在中心轴上堆出亮线）
    const edge = rand() < 0.16;
    let hx = 0, hy = 0, d = 1;
    for (let g = 0; g < 48; g++) {
      hx = rand() * 2 - 1;
      hy = rand() * 2.2 - 1.1;
      d = sdHeart(hx, hy);
      if (edge ? (d > -0.07 && d <= 0.02) : d < -0.015) break;
    }
    if (d > 0.02) { hx *= 0.68; hy *= 0.68; }

    pos[i * 3] = hx * SC + (rand() - 0.5) * 0.03;
    pos[i * 3 + 1] = cy + hy * SC + (rand() - 0.5) * 0.03;
    pos[i * 3 + 2] = 0.45 + (rand() - 0.5) * 0.22;

    const dd = randomUnit(rand);
    const rr = 0.3 + Math.sqrt(rand()) * 1.1;
    start[i * 3] = dd[0] * rr;
    start[i * 3 + 1] = cy + dd[1] * rr;
    start[i * 3 + 2] = 0.45 + dd[2] * rr;

    const c = pickColor(theme.heart, rand);
    c.multiplyScalar(0.88 + rand() * 0.22);
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;

    size[i] = sizeBase * (0.7 + rand() * 1.0);
    alpha[i] = 0.34 + rand() * 0.36;
    if (rand() < 0.03) { size[i] *= 2.2; alpha[i] = 0.95; }
    seed[i] = rand();
    delay[i] = rand() * 0.45;
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("aStart", new THREE.BufferAttribute(start, 3));
  geo.setAttribute("aColor", new THREE.BufferAttribute(col, 3));
  geo.setAttribute("aSize", new THREE.BufferAttribute(size, 1));
  geo.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  geo.setAttribute("aDelay", new THREE.BufferAttribute(delay, 1));
  geo.setAttribute("aAlpha", new THREE.BufferAttribute(alpha, 1));

  const mat = new THREE.ShaderMaterial(makeMat(theme));
  mat.uniforms.uBright.value = 0.78;
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  return { pts, mat };
}

function buildSnow(theme, count) {
  const rand = mulberry32(314159);
  const pos = new Float32Array(count * 3);
  const size = new Float32Array(count);
  const speed = new Float32Array(count);
  const phase = new Float32Array(count);
  const alpha = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    pos[i * 3] = (rand() - 0.5) * 36;
    pos[i * 3 + 1] = rand() * 22;
    pos[i * 3 + 2] = -5 + rand() * 20;
    const r = rand();
    size[i] = (LOW ? 0.055 : 0.028) + Math.pow(r, 2.2) * (LOW ? 0.09 : 0.06);
    speed[i] = 0.3 + rand() * 0.55;
    phase[i] = rand();
    alpha[i] = 0.28 + rand() * 0.5;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("aSize", new THREE.BufferAttribute(size, 1));
  geo.setAttribute("aSpeed", new THREE.BufferAttribute(speed, 1));
  geo.setAttribute("aPhase", new THREE.BufferAttribute(phase, 1));
  geo.setAttribute("aAlpha", new THREE.BufferAttribute(alpha, 1));
  const mat = new THREE.ShaderMaterial({
    vertexShader: SNOW_VERT,
    fragmentShader: SIMPLE_FRAG,
    uniforms: {
      uTime: { value: 0 },
      uPixelScale: { value: 1000 },
      uColor: { value: new THREE.Color(theme.snow) },
    },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  return { pts, mat };
}

function buildStars(theme, count) {
  const rand = mulberry32(818181);
  const pos = new Float32Array(count * 3);
  const size = new Float32Array(count);
  const seed = new Float32Array(count);
  const alpha = new Float32Array(count);
  const col = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const d = randomUnit(rand);
    const r = 38 + rand() * 55;
    pos[i * 3] = d[0] * r;
    pos[i * 3 + 1] = 5 + d[1] * r * 0.55;
    pos[i * 3 + 2] = -Math.abs(d[2]) * r - 5;
    const big = rand() < 0.06;
    size[i] = (big ? 1.4 : 0.5) + rand() * (big ? 1.1 : 0.8);
    alpha[i] = 0.2 + rand() * 0.55;
    seed[i] = rand();
    const c = new THREE.Color(i % 9 === 0 ? theme.dust : "#ffffff");
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("aSize", new THREE.BufferAttribute(size, 1));
  geo.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  geo.setAttribute("aAlpha", new THREE.BufferAttribute(alpha, 1));
  geo.setAttribute("aColor", new THREE.BufferAttribute(col, 3));
  const mat = new THREE.ShaderMaterial({
    vertexShader: STAR_VERT,
    fragmentShader: /* glsl */ `
      varying vec3 vColor;
      varying float vAlpha;
      void main(){
        vec2 uv = gl_PointCoord - 0.5;
        float d = dot(uv, uv);
        if (d > 0.25) discard;
        float a = exp(-d * 22.0) * vAlpha;
        gl_FragColor = vec4(vColor, a);
      }
    `,
    uniforms: { uTime: { value: 0 }, uPR: { value: renderer.getPixelRatio() } },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  return { pts, mat };
}

function buildDust(theme, count) {
  const rand = mulberry32(666333);
  const pos = new Float32Array(count * 3);
  const size = new Float32Array(count);
  const seed = new Float32Array(count);
  const alpha = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    const a = rand() * Math.PI * 2;
    const r = 4.2 + rand() * 8.5;
    pos[i * 3] = Math.cos(a) * r;
    pos[i * 3 + 1] = -1 + rand() * 15;
    pos[i * 3 + 2] = Math.sin(a) * r * 0.8;
    size[i] = (LOW ? 0.04 : 0.018) * (0.6 + rand() * 1.2);
    seed[i] = rand();
    alpha[i] = 0.1 + rand() * 0.28;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("aSize", new THREE.BufferAttribute(size, 1));
  geo.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  geo.setAttribute("aAlpha", new THREE.BufferAttribute(alpha, 1));
  const mat = new THREE.ShaderMaterial({
    vertexShader: DUST_VERT,
    fragmentShader: SIMPLE_FRAG,
    uniforms: {
      uTime: { value: 0 },
      uPixelScale: { value: 1000 },
      uColor: { value: new THREE.Color(theme.dust) },
    },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  return { pts, mat };
}

/* ============================================================================
   第四轮 · 开场「极光星尘」
   移植自 MIT 开源项目 Aurora Stardust（极光星尘）
   https://github.com/primaryyh/aurora-stardust-christmas
   Copyright (c) 2026 Aurora Stardust contributors — MIT License
   许可证原文见 参考/aurora-stardust-MIT/LICENSE，以下函数保留其版权说明：
     · 五角星珠串几何 → 改编自 source/src/star.js 的 stellarCore()
     · 树脚星河旋涡盘 → 改编自 source/src/ground-dust.js 的 groundDust()
     · 十字星芒       → 改编自 source/src/magic.js 的 flareMat
   改动：接入本项目的粒子着色约定（uPixelScale / 世界单位），配色改为粉/蓝白。
   ========================================================================== */

const STAR_CORE_VERT = /* glsl */ `
  uniform float uTime, uPixelScale, uIntro, uPulse, uBright, uOpacity;
  uniform vec3 uCore, uMid, uDust;
  attribute vec4 grains;
  attribute vec2 filament;
  varying vec3 vColor;
  varying float vAlpha;
  void main(){
    float k = smoothstep(-0.30 + grains.w * 0.52 + filament.y * 0.21, 1.23 + grains.z * 0.32, uIntro);
    float free = 1.0 - k;
    float angle = filament.y * 6.2831 + position.y * 2.0 + free * (2.8 + grains.y * 2.4) + uTime * 0.22;
    vec3 p = position;
    // 开场：星尘从四周夜空里慢慢飘过来、旋着收拢成星星（不再有一条线拖进来）
    vec3 dir = normalize(vec3(grains.y - 0.5, grains.w - 0.5, grains.z - 0.5) + 0.001);
    float drift = free * free * (0.5 + 0.9 * grains.z);
    p += dir * drift + vec3(cos(angle), sin(angle) * 0.5, sin(angle)) * free * 0.35;

    float flash = 0.5 + 0.5 * sin(uTime * (1.3 + grains.y) + grains.w * 36.0);
    float flow = pow(max(0.0, cos(length(position) * 17.0 - uTime * 2.4 + filament.y * 4.0)), 6.0);
    float light = 0.31 + 0.34 * filament.x + 0.25 * flash + 0.23 * flow;

    vec3 col = mix(uMid, uCore, k);
    col = mix(col, uDust, step(0.84, grains.z) * 0.69);
    vColor = col * uBright;

    float size = (0.0029 + 0.0053 * grains.x * grains.x + 0.009 * step(0.982, grains.x)) * (1.0 + flow * 0.26) * 3.0;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = clamp(size * uPixelScale / max(0.4, -mv.z), 1.0, 42.0);
    vAlpha = (0.10 + 0.62 * k) * light * (1.0 + uPulse * 0.4) * uOpacity;
  }
`;
const STAR_CORE_FRAG = /* glsl */ `
  varying vec3 vColor;
  varying float vAlpha;
  void main(){
    vec2 q = gl_PointCoord * 2.0 - 1.0;
    float d = dot(q, q);
    if (d > 1.0 || vAlpha < 0.002) discard;
    gl_FragColor = vec4(vColor * (0.78 + 1.15 * exp(-9.0 * d)), vAlpha * exp(-3.8 * d));
  }
`;

function buildBigStar(theme, count) {
  const rand = mulberry32(20261206 + 14011);
  const pos = [], grains = [], filament = [];
  const R = 1.0;
  for (let i = 0; i < count; i++) {
    const lobe = i % 5, phi = Math.PI / 2 + lobe * Math.PI * 2 / 5;
    const channel = rand(), u = rand(), thread = Math.floor(rand() * 7), w = thread / 6;
    let x, y, z, kind;
    if (channel < 0.24) {
      const sign = rand() < 0.5 ? -1 : 1;
      const along = 0.105 + 0.895 * u;
      const envelope = Math.pow(Math.sin(Math.PI * u), 0.88);
      const off = sign * ((1 - u) * 0.10 + envelope * (0.05 + 0.15 * w) * (1 - u * 0.65)) * R * 0.60;
      x = along * R; y = off;
      z = envelope * (0.15 * Math.cos(w * Math.PI + u * 1.4)) + (1 - u) * 0.038;
      kind = thread === 0 || thread === 6 ? 0.94 : 0.40;
    } else if (channel < 0.935) {
      const inner = phi + Math.PI * 2 / 10;
      const ux = Math.cos(phi), uy = Math.sin(phi);
      const vx = ux * R + (Math.cos(inner) * R * 0.40 - ux * R) * u;
      const vy = uy * R + (Math.sin(inner) * R * 0.40 - uy * R) * u;
      const lx = vx * ux + vy * uy, ly = -vx * uy + vy * ux;
      x = lx; y = rand() < 0.5 ? -ly : ly;
      z = 0.04 * Math.sin(Math.PI * u);
      const scale = thread % 3 === 0 ? 0.88 : 1.0;
      x *= scale; y *= scale; kind = 1;
    } else if (channel < 0.965) {
      const a = Math.PI * 2 * rand(), rad = 0.104 * Math.sqrt(rand());
      x = rad * Math.cos(a); y = rad * Math.sin(a); z = (rand() - 0.5) * 0.13; kind = 0.48;
    } else {
      x = R * (0.12 + 0.88 * u); y = (rand() - 0.5) * 0.18 * (1 - u); z = (rand() - 0.5) * 0.22 * (1 - u); kind = 0.23;
    }
    const jitter = 0.0018 + 0.0045 * (1 - kind);
    pos.push(
      x * Math.cos(phi) - y * Math.sin(phi) + (rand() - 0.5) * jitter,
      x * Math.sin(phi) + y * Math.cos(phi) + (rand() - 0.5) * jitter,
      z + (rand() - 0.5) * jitter
    );
    grains.push(rand(), rand(), rand(), rand());
    filament.push(kind, lobe / 5);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(pos), 3));
  geo.setAttribute("grains", new THREE.BufferAttribute(new Float32Array(grains), 4));
  geo.setAttribute("filament", new THREE.BufferAttribute(new Float32Array(filament), 2));
  const mat = new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0 }, uPixelScale: { value: 1000 }, uIntro: { value: 0 },
      uPulse: { value: 0 }, uBright: { value: 0.72 }, uOpacity: { value: 1 },
      uCore: { value: new THREE.Color(theme.starCore) },
      uMid: { value: new THREE.Color(theme.starMid) },
      uDust: { value: new THREE.Color(theme.starDust) },
    },
    vertexShader: STAR_CORE_VERT,
    fragmentShader: STAR_CORE_FRAG,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  pts.renderOrder = 9;
  const group = new THREE.Group();
  group.add(pts);
  return { group, pts, mat };
}

// 十字星芒（改编自 magic.js 的 flareMat）
function buildStarFlare(theme) {
  const mat = new THREE.ShaderMaterial({
    uniforms: {
      uBurst: { value: 0 }, uGlow: { value: 0 }, uSize: { value: 3.4 },
      uColorA: { value: new THREE.Color(theme.starCore) },
      uColorB: { value: new THREE.Color(theme.starMid) },
    },
    transparent: true,
    depthWrite: false,
    depthTest: false,
    blending: THREE.AdditiveBlending,
    vertexShader: /* glsl */ `
      varying vec2 q;
      uniform float uBurst, uSize;
      void main(){
        q = position.xy;
        vec4 p = modelViewMatrix * vec4(0.0, 0.0, 0.0, 1.0);
        p.xy += q * uSize * (1.0 + uBurst * 0.75);
        gl_Position = projectionMatrix * p;
      }
    `,
    fragmentShader: /* glsl */ `
      varying vec2 q;
      uniform float uBurst, uGlow;
      uniform vec3 uColorA, uColorB;
      void main(){
        float d = length(q);
        float a = atan(q.y, q.x);
        float ray = pow(abs(cos(a * 3.0 + 0.43)), 160.0) * exp(-d * (23.0 - uBurst * 12.0));
        float glint = exp(-abs(q.y + 0.09 * q.x) * 420.0) * exp(-abs(q.x) * 11.0);
        float halo = exp(-d * 15.5), core = exp(-d * 74.0);
        vec3 rgb = uColorB * (halo * 0.07 + ray * 0.10) + uColorA * glint * (0.15 + 0.22 * uBurst) + uColorA * core * 0.55;
        gl_FragColor = vec4(rgb * (1.0 + uBurst * 0.8) * smoothstep(1.0, 0.68, d), uGlow);
      }
    `,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat);
  mesh.frustumCulled = false;
  mesh.renderOrder = 10;
  return { mesh, mat };
}

// 树脚星河旋涡盘（改编自 ground-dust.js 的 groundDust）
const VORTEX_VERT = /* glsl */ `
  uniform float elapsed, clock, uPixelScale, radius, intensity, uOpacity;
  uniform vec3 tint, tintB;
  attribute vec4 seed, grain;
  varying vec3 colorGrain;
  varying float luminosity;
  void main(){
    float a = seed.x, band = seed.y;
    float age = elapsed - band * 0.45 - 0.12 * seed.w;
    float reach = 1.0 - exp(-max(0.0, age) * (0.52 + 0.04 * band));
    float turn = 0.17 * (1.0 - reach) + 0.023 * sin(clock * 0.24 + a * 3.0 + band);
    float theta = a + turn;
    float folds = 0.035 * sin(3.0 * theta + band * 0.34 + clock * 0.12) + 0.014 * sin(theta * 7.0 - band * 0.42 - clock * 0.18);
    float r = max(0.01, (radius * (1.0 - band * 0.204) * (1.0 + folds) + seed.z) * reach);
    float ridge = 1.0 - grain.w, tip = 0.5 + 0.5 * cos(theta * 5.0 + band * 1.8 + clock * 0.57);
    float y = -0.047 + reach * (0.018 + 0.034 * grain.z + 0.042 * tip * ridge + 0.038 * sin(3.0 * theta + band + clock * 0.28));
    vec3 p = vec3(cos(theta) * r, y, sin(theta) * r);
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    float bright = 0.5 + 0.5 * sin(grain.y * 38.0 + clock * (0.63 + grain.z * 0.63));
    float crest = 0.38 + 0.62 * pow(0.5 + 0.5 * sin(theta * 6.0 + band * 0.72 + clock * 0.49), 2.0);
    float flicker = pow(bright, 7.0) * smoothstep(0.83, 1.0, grain.x);
    float lit = smoothstep(0.015, 0.55, age) * (0.23 + 0.77 * reach) * intensity;
    luminosity = lit * (0.43 + 0.60 * ridge) * (0.46 + 0.52 * grain.z + 0.54 * flicker) * crest * uOpacity;
    vec3 base = mix(tintB, tint, 0.5 + 0.5 * sin(theta * 2.3 + 0.6 * band));
    colorGrain = base * (0.85 + 0.76 * grain.x);
    float size = (0.006 + 0.0125 * grain.x * grain.x + 0.017 * flicker) * (1.0 + 0.11 * ridge);
    gl_PointSize = clamp(size * uPixelScale / max(0.4, -mv.z), 1.05, 36.0);
  }
`;
const VORTEX_FRAG = /* glsl */ `
  varying vec3 colorGrain;
  varying float luminosity;
  void main(){
    vec2 q = gl_PointCoord * 2.0 - 1.0;
    float rr = dot(q, q);
    if (rr > 1.0 || luminosity < 0.002) discard;
    float core = exp(-9.0 * rr);
    gl_FragColor = vec4(colorGrain * (0.85 + 0.68 * core), luminosity * exp(-3.7 * rr));
  }
`;

function buildVortexDisk(theme, count) {
  const rand = mulberry32(20261206 + 771);
  const pos = [], seeds = [], grains = [];
  for (let i = 0; i < count; i++) {
    const band = i % 4, angle = rand() * Math.PI * 2, scattered = rand() < 0.45;
    const offset = scattered
      ? (rand() + rand() - 1) * 1.76
      : (rand() + rand() + rand() - 1.5) * (0.055 + 0.155 * rand());
    pos.push(Math.cos(angle), 0, Math.sin(angle));
    seeds.push(angle, band, offset, rand());
    grains.push(rand(), rand(), rand(), scattered ? 1 : 0);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(pos), 3));
  geo.setAttribute("seed", new THREE.BufferAttribute(new Float32Array(seeds), 4));
  geo.setAttribute("grain", new THREE.BufferAttribute(new Float32Array(grains), 4));
  const mat = new THREE.ShaderMaterial({
    uniforms: {
      elapsed: { value: 0 }, clock: { value: 0 }, uPixelScale: { value: 1000 },
      radius: { value: 5.1 }, intensity: { value: 1.15 }, uOpacity: { value: 0 },
      tint: { value: new THREE.Color(theme.vortexA) },
      tintB: { value: new THREE.Color(theme.vortexB) },
    },
    vertexShader: VORTEX_VERT,
    fragmentShader: VORTEX_FRAG,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  pts.renderOrder = 3;
  return { pts, mat };
}

// 星尘流：一条波浪状光尘从左下扫向中心，再被星核吸拢
const STREAM_VERT = /* glsl */ `
  // 星尘流：一条宽的、会翻转的星尘绸带从左下扫向画面中上方，扫过的地方星尘慢慢飘落、淡出，
  // 到头后汇进星星。不是一根细线。
  uniform float uTime, uPixelScale, uSweep, uOpacity, uBright;
  attribute float aU;
  attribute vec3 aJit;
  attribute float aSize;
  attribute float aSeed;
  attribute vec3 aColor;
  varying vec3 vColor;
  varying float vAlpha;
  vec3 path(float u){
    float x = -11.5 + 11.5 * u;
    float y = 3.0 + 6.6 * u + sin(u * 5.2 + 0.4) * 1.1 * (1.0 - u);
    float z = -1.6 + 1.8 * u + 0.8 * sin(u * 3.6);
    return vec3(x, y, z);
  }
  void main(){
    float u = aU;
    vec3 p = path(u);
    vec3 t = normalize(path(min(u + 0.01, 1.0)) - path(max(u - 0.01, 0.0)));
    vec3 n = normalize(cross(t, vec3(0.0, 0.0, 1.0)));
    vec3 b = cross(t, n);
    // 绸带宽度：中段最宽，两头收细；整条带子沿长度方向翻转
    float w = 0.25 + 1.55 * pow(sin(3.14159 * clamp(u * 1.05, 0.0, 1.0)), 0.7);
    float tw = u * 8.5 - uTime * 1.1;
    float across = aJit.x * 2.0;
    p += (n * cos(tw) + b * sin(tw)) * across * w * 0.5;
    p += vec3(aJit.y, aJit.z, aJit.y * 0.7) * 0.09;

    float head = uSweep;
    float vis = smoothstep(u - 0.02, u + 0.005, head);
    float age = max(0.0, head - u) * 2.0;
    // 扫过之后：星尘往下飘、往外散，慢慢淡掉
    p.y -= age * age * (0.5 + 1.3 * aSeed);
    p.xz += vec2(aJit.z, aJit.y) * age * 1.6;
    float tail = exp(-age * 1.35);
    float pull = smoothstep(0.95, 1.35, head) * smoothstep(0.55, 1.0, u);
    p = mix(p, vec3(0.0, 11.0, 0.2), pull * 0.9);

    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    float glint = step(0.965, aSeed);
    gl_PointSize = max(aSize * (1.0 + glint * 1.8) * uPixelScale / max(-mv.z, 1.0), 1.0);
    float twinkle = 0.55 + 0.45 * sin(uTime * (2.0 + aSeed * 3.0) + aSeed * 40.0);
    float edge = 1.0 - 0.55 * abs(across);
    float headGlow = 1.0 + 1.4 * exp(-pow((head - u) * 22.0, 2.0));
    vColor = aColor * uBright * headGlow;
    vAlpha = vis * (0.12 + 0.88 * tail) * edge * uOpacity * twinkle;
  }
`;

function buildStardustStream(theme, count) {
  const rand = mulberry32(20261206 + 313);
  const pos = new Float32Array(count * 3);
  const u = new Float32Array(count);
  const jit = new Float32Array(count * 3);
  const size = new Float32Array(count);
  const seed = new Float32Array(count);
  const col = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    u[i] = rand();
    jit[i * 3] = (rand() + rand() - 1) * 0.5;
    jit[i * 3 + 1] = (rand() - 0.5) * 2.0;
    jit[i * 3 + 2] = (rand() - 0.5) * 2.0;
    size[i] = (LOW ? 0.026 : 0.017) * (0.5 + Math.pow(rand(), 3.0) * 2.6);
    seed[i] = rand();
    const c = new THREE.Color(theme.stream[Math.floor(rand() * theme.stream.length)]);
    c.multiplyScalar(0.82 + rand() * 0.3);
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("aU", new THREE.BufferAttribute(u, 1));
  geo.setAttribute("aJit", new THREE.BufferAttribute(jit, 3));
  geo.setAttribute("aSize", new THREE.BufferAttribute(size, 1));
  geo.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  geo.setAttribute("aColor", new THREE.BufferAttribute(col, 3));
  const mat = new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0 }, uPixelScale: { value: 1000 }, uSweep: { value: 0 },
      uOpacity: { value: 1 }, uBright: { value: 1 },
    },
    vertexShader: STREAM_VERT,
    fragmentShader: PARTICLE_FRAG,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  pts.renderOrder = 8;
  return { pts, mat };
}

// 流星雨：每颗流星是一串粒子（头亮尾淡、尾巴带点散开的星屑）；其中「主流星」减速停在星星的位置
const METEOR_VERT = /* glsl */ `
  uniform float uTime, uPixelScale, uOpacity;
  attribute vec3 aStart;
  attribute vec3 aDir;
  attribute vec4 aParam;   // t0, 时长, 尾长, 是否主流星
  attribute vec2 aOff;     // 在尾巴上的位置(0=头), 随机数
  attribute float aLoop;   // >0：背景流星，按这个周期循环
  uniform float uAmb;
  attribute vec3 aColor;
  varying vec3 vColor;
  varying float vAlpha;
  void main(){
    float t0 = aParam.x, dur = aParam.y, len = aParam.z, key = aParam.w;
    float age = uTime - t0;
    if (aLoop > 0.0) age = mod(uTime - t0, aLoop);
    float off = aOff.x, rnd = aOff.y;
    vec3 head, d;
    float L = len, life, squash = 1.0;
    if (key > 0.5) {
      float k = clamp(age / dur, 0.0, 1.0);
      float e = 1.0 - pow(1.0 - k, 3.0);
      head = mix(aStart, aDir, e);
      d = normalize(aDir - aStart);
      L = len * pow(1.0 - e, 0.55) + 0.04;
      squash = clamp(L / len * 1.6, 0.05, 1.0);   // 尾巴收短时粒子叠在一起，压低亮度免得叠成白方块
      life = step(0.0, age) * (1.0 - smoothstep(dur - 0.05, dur + 0.45, age));
    } else {
      d = aDir;
      head = aStart + d * age * (len * 1.9);
      life = step(0.0, age) * smoothstep(0.0, 0.12, age) * (1.0 - smoothstep(dur * 0.55, dur, age));
    }
    vec3 side = normalize(cross(d, vec3(0.0, 0.0, 1.0)));
    vec3 p = head - d * off * L;
    p += side * (rnd - 0.5) * off * 0.22 + vec3(0.0, -1.0, 0.0) * off * off * 0.12 * rnd;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    float headK = exp(-off * 30.0);
    headK *= squash;
    gl_PointSize = clamp((0.026 + 0.03 * headK) * (0.7 + 0.6 * rnd) * uPixelScale / max(-mv.z, 1.0), 1.0, 14.0);
    vColor = mix(aColor, vec3(1.0, 0.97, 0.99), headK) * (1.0 + 0.8 * headK);
    vAlpha = life * pow(1.0 - off, 1.15) * (0.55 + 0.45 * sin(uTime * 9.0 + rnd * 50.0)) * (aLoop > 0.0 ? uAmb : uOpacity) * squash;
  }
`;

function buildMeteors(theme) {
  const rand = mulberry32(20261206 + 777);
  const STAR = new THREE.Vector3(0, 11.0, 0.2);
  const list = [];
  // 主流星：从右上方飞进来，减速停在星星的位置
  list.push({ t0: T.meteorKeyStart, dur: T.meteorKeyDur, len: 8.0, key: 1,
    start: new THREE.Vector3(13.5, 17.5, -3.0), dir: STAR, n: LOW ? 360 : 900 });
  // 陪衬流星：从右上往左下划过，前后错开
  const n = LOW ? 9 : 16;
  for (let i = 0; i < n; i++) {
    const t0 = -0.4 + i * 0.27 + rand() * 0.15;
    const sx = -4 + rand() * 22, sy = 12 + rand() * 7;
    const dir = new THREE.Vector3(-1, -0.62 - rand() * 0.2, (rand() - 0.5) * 0.2).normalize();
    list.push({ t0, dur: 1.0 + rand() * 0.5, len: 5.0 + rand() * 4.0, key: 0,
      start: new THREE.Vector3(sx, sy, -6 + rand() * 4), dir, n: LOW ? 160 : 420 });
  }
  // 背景流星：树长好之后循环着下，比开场稀、淡
  const na = LOW ? 6 : 11;
  for (let i = 0; i < na; i++) {
    const sx = -6 + rand() * 22, sy = 9.5 + rand() * 5.5;
    const dir = new THREE.Vector3(-1, -0.6 - rand() * 0.2, (rand() - 0.5) * 0.2).normalize();
    list.push({ t0: T.ambientMeteors + i * 0.55 + rand() * 0.5, dur: 1.0 + rand() * 0.4, len: 5.0 + rand() * 3.0, key: 0,
      loop: 3.8 + rand() * 2.6, start: new THREE.Vector3(sx, sy, -5 + rand() * 3), dir, n: LOW ? 140 : 360 });
  }
  const total = list.reduce((a, m) => a + m.n, 0);
  const A = (k) => new Float32Array(total * k);
  const st = A(3), dr = A(3), pr = A(4), of = A(2), co = A(3), pos = A(3), lp = A(1);
  let i = 0;
  for (const m of list) {
    for (let j = 0; j < m.n; j++, i++) {
      st.set([m.start.x, m.start.y, m.start.z], i * 3);
      dr.set([m.dir.x, m.dir.y, m.dir.z], i * 3);
      pr.set([m.t0, m.dur, m.len, m.key], i * 4);
      lp[i] = m.loop || 0;
      of.set([Math.pow(rand(), 1.15), rand()], i * 2);
      const c = new THREE.Color(theme.starMid || "#ffc6e3");
      c.lerp(new THREE.Color("#ffffff"), rand() * 0.5);
      co.set([c.r, c.g, c.b], i * 3);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("aStart", new THREE.BufferAttribute(st, 3));
  geo.setAttribute("aDir", new THREE.BufferAttribute(dr, 3));
  geo.setAttribute("aParam", new THREE.BufferAttribute(pr, 4));
  geo.setAttribute("aOff", new THREE.BufferAttribute(of, 2));
  geo.setAttribute("aColor", new THREE.BufferAttribute(co, 3));
  geo.setAttribute("aLoop", new THREE.BufferAttribute(lp, 1));
  const mat = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uPixelScale: { value: 1000 }, uOpacity: { value: 1 }, uAmb: { value: 0 } },
    vertexShader: METEOR_VERT,
    fragmentShader: PARTICLE_FRAG,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  pts.renderOrder = 9;
  return { pts, mat };
}

/* ---------------- 结尾的小星屑（预分配粒子池，不新建对象） ---------------- */
const BURST_MAX = 260;
const BURST_VERT = /* glsl */ `
  uniform float uTime, uPixelScale;
  attribute vec3 aColor;
  attribute float aSize;
  attribute float aAlpha;
  attribute float aSeed;
  varying vec3 vColor;
  varying float vAlpha;
  void main(){
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = max(aSize * uPixelScale / max(-mv.z, 1.0), 1.0);
    float tw = 0.78 + 0.22 * sin(uTime * (4.0 + aSeed * 6.0) + aSeed * 30.0);
    vColor = aColor;
    vAlpha = aAlpha * tw;
  }
`;

function buildBurst(theme) {
  const pos = new Float32Array(BURST_MAX * 3);
  const col = new Float32Array(BURST_MAX * 3);
  const size = new Float32Array(BURST_MAX);
  const alpha = new Float32Array(BURST_MAX);
  const seed = new Float32Array(BURST_MAX);
  for (let i = 0; i < BURST_MAX; i++) seed[i] = Math.random();
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("aColor", new THREE.BufferAttribute(col, 3));
  geo.setAttribute("aSize", new THREE.BufferAttribute(size, 1));
  geo.setAttribute("aAlpha", new THREE.BufferAttribute(alpha, 1));
  geo.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  const mat = new THREE.ShaderMaterial({
    vertexShader: BURST_VERT,
    fragmentShader: PARTICLE_FRAG,
    uniforms: { uTime: { value: 0 }, uPixelScale: { value: 1000 } },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false;
  pts.renderOrder = 12;
  return {
    pts, geo, mat, pos, col, size, alpha,
    vel: new Float32Array(BURST_MAX * 3),
    life: new Float32Array(BURST_MAX),
    cursor: 0,
  };
}

function spawnBurstAt(px, py) {
  const b = worldParts && worldParts.burst;
  if (!b) return;
  const theme = THEMES[state.theme];
  const ndc = new THREE.Vector3((px / window.innerWidth) * 2 - 1, -(py / window.innerHeight) * 2 + 1, 0.5);
  ndc.unproject(camera);
  const dir = ndc.sub(camera.position).normalize();
  const tz = (1.6 - camera.position.z) / dir.z;
  if (!(tz > 0)) return;
  const ox = camera.position.x + dir.x * tz;
  const oy = camera.position.y + dir.y * tz;
  const n = LOW ? 14 : 26;
  const palette = [theme.dust, theme.accent, theme.snow, theme.tree[1]];
  for (let k = 0; k < n; k++) {
    const i = b.cursor;
    b.cursor = (b.cursor + 1) % BURST_MAX;
    const a = Math.random() * Math.PI * 2;
    const sp = 0.7 + Math.random() * 2.3;
    const up = 0.4 + Math.random() * 1.9;
    b.pos[i * 3] = ox + (Math.random() - 0.5) * 0.16;
    b.pos[i * 3 + 1] = oy + (Math.random() - 0.5) * 0.16;
    b.pos[i * 3 + 2] = 0.4 + Math.random() * 0.5;
    b.vel[i * 3] = Math.cos(a) * sp;
    b.vel[i * 3 + 1] = up;
    b.vel[i * 3 + 2] = Math.sin(a) * sp * 0.5;
    b.life[i] = 0.8 + Math.random() * 0.45;
    b.size[i] = 0.04 + Math.random() * 0.07;
    const c = new THREE.Color(palette[Math.floor(Math.random() * palette.length)]);
    c.multiplyScalar(0.85 + Math.random() * 0.3);
    b.col[i * 3] = c.r;
    b.col[i * 3 + 1] = c.g;
    b.col[i * 3 + 2] = c.b;
    b.alpha[i] = 1;
  }
  b.geo.attributes.aColor.needsUpdate = true;
  b.geo.attributes.aSize.needsUpdate = true;
  flash = 1;
}

function updateBurst(dt, time) {
  const b = worldParts && worldParts.burst;
  if (!b) return;
  b.mat.uniforms.uTime.value = time;
  let touched = false;
  for (let i = 0; i < BURST_MAX; i++) {
    if (b.life[i] <= 0) continue;
    b.life[i] -= dt;
    if (b.life[i] <= 0) {
      b.life[i] = 0;
      b.alpha[i] = 0;
      touched = true;
      continue;
    }
    const k = b.life[i];
    b.pos[i * 3] += b.vel[i * 3] * dt;
    b.pos[i * 3 + 1] += b.vel[i * 3 + 1] * dt;
    b.pos[i * 3 + 2] += b.vel[i * 3 + 2] * dt;
    b.vel[i * 3 + 1] -= 2.2 * dt;
    b.vel[i * 3] *= 0.985;
    b.vel[i * 3 + 1] *= 0.99;
    b.vel[i * 3 + 2] *= 0.985;
    b.alpha[i] = Math.min(1, k * 1.4);
    touched = true;
  }
  if (touched) {
    b.geo.attributes.position.needsUpdate = true;
    b.geo.attributes.aAlpha.needsUpdate = true;
  }
}

/* ---------------- 把主题 / 配置写到 DOM ---------------- */
function applyConfigToDom() {
  const theme = THEMES[state.theme];
  const root = document.documentElement.style;
  root.setProperty("--ink", theme.ink);
  root.setProperty("--ink-dim", theme.inkDim);
  root.setProperty("--accent", theme.accent);
  root.setProperty("--script-glow", theme.scriptGlow);
  root.setProperty("--code-k", theme.code.k);
  root.setProperty("--code-s", theme.code.s);
  root.setProperty("--code-f", theme.code.f);
  document.body.dataset.theme = state.theme;
  document.body.dataset.lang = state.lang;
  document.body.dataset.ending = state.ending;
  document.body.dataset.code = state.code ? "1" : "0";
  document.documentElement.lang = state.lang === "zh" ? "zh-CN" : "en";
}

function buildWorld() {
  if (world) {
    scene.remove(world);
    world.traverse((o) => {
      if (o.geometry) o.geometry.dispose();
      if (o.material) o.material.dispose();
    });
  }
  const theme = THEMES[state.theme];
  world = new THREE.Group();
  worldParts = {};

  const counts = LOW
    ? { tree: 18000, ribbon: 11000, heart: 2800, snow: 110, stars: 500, dust: 360, stream: 3600, star: 4200, vortex: 6000 }
    : { tree: 62000, ribbon: 30000, heart: 9000, snow: 440, stars: 700, dust: 700, stream: 11000, star: 9600, vortex: 16000 };
  if (state.snow === "none") counts.snow = 0;
  else if (state.snow === "heavy") counts.snow = Math.round(counts.snow * (LOW ? 1.6 : 2.2));

  const tree = buildTree(theme, counts.tree);
  tree.mat.uniforms.uCloudAlpha.value = 0;
  world.add(tree.pts);
  worldParts.tree = tree.mat;

  const sparkles = buildSparkles(theme, Math.round(counts.tree * 0.011));
  world.add(sparkles.pts);
  worldParts.sparkles = sparkles.mat;

  // 树脚星河旋涡盘（替换原来的小光环）
  const vortex = buildVortexDisk(theme, counts.vortex);
  vortex.pts.visible = false;
  world.add(vortex.pts);
  worldParts.vortex = vortex.mat;
  worldParts.vortexPts = vortex.pts;

  // 开场星尘流 + 星核 + 十字星芒
  const stream = buildStardustStream(theme, counts.stream);
  world.add(stream.pts);
  worldParts.stream = stream.mat;
  if (state.meteors) {
    const meteors = buildMeteors(theme);
    world.add(meteors.pts);
    worldParts.meteors = meteors.mat;
  }

  const star = buildBigStar(theme, counts.star);
  world.add(star.group);
  worldParts.star = star.mat;
  worldParts.starPts = star.pts;
  worldParts.starGroup = star.group;

  const starFlare = buildStarFlare(theme);
  world.add(starFlare.mesh);
  worldParts.starFlare = starFlare;

  if (state.ribbon) {
    const ribbon = buildRibbon(theme, counts.ribbon);
    world.add(ribbon.pts);
    worldParts.ribbon = ribbon.mat;
    worldParts.ribbonPts = ribbon.pts;
  }

  if (state.top === "heart") {
    const heart = buildHeart(theme, counts.heart);
    world.add(heart.pts);
    worldParts.heart = heart.mat;
    worldParts.heartPts = heart.pts;
  }

  if (counts.snow > 0) {
    const snow = buildSnow(theme, counts.snow);
    world.add(snow.pts);
    worldParts.snow = snow.mat;
  }

  const stars = buildStars(theme, counts.stars);
  world.add(stars.pts);
  worldParts.stars = stars.mat;

  const dust = buildDust(theme, counts.dust);
  world.add(dust.pts);
  worldParts.dust = dust.mat;

  const burst = buildBurst(theme);
  world.add(burst.pts);
  worldParts.burst = burst;

  // 树后柔光
  const haze = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: GLOW_TEX,
      color: new THREE.Color(theme.haze),
      transparent: true,
      opacity: 0.0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      depthTest: false,
    })
  );
  haze.position.set(0, 5.3, -9);
  haze.scale.set(26, 30, 1);
  world.add(haze);
  worldParts.haze = haze.material;

  // 丝带描画的光头
  const head = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: GLOW_TEX,
      color: new THREE.Color(theme.ribbon[0]),
      transparent: true,
      opacity: 0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    })
  );
  head.scale.set(1.2, 1.2, 1);
  world.add(head);
  worldParts.head = head;

  // 爱心光晕
  const heartGlow = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: GLOW_TEX,
      color: new THREE.Color(theme.heart[1]),
      transparent: true,
      opacity: 0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      depthTest: false,
    })
  );
  heartGlow.position.set(0, 10.03, 0.4);
  heartGlow.scale.set(1.8, 1.7, 1);
  world.add(heartGlow);
  worldParts.heartGlow = heartGlow.material;

  // 树体柔光（让粒子团更像一团粉雾）
  const bodyGlow = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: GLOW_TEX,
      color: new THREE.Color(theme.haze),
      transparent: true,
      opacity: 0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      depthTest: false,
    })
  );
  bodyGlow.position.set(0, 4.7, -1.2);
  bodyGlow.scale.set(9, 13.5, 1);
  world.add(bodyGlow);
  worldParts.bodyGlow = bodyGlow.material;

  // 树自转容器
  worldParts.treeGroup = new THREE.Group();
  world.remove(tree.pts);
  world.remove(sparkles.pts);
  worldParts.treeGroup.add(tree.pts, sparkles.pts);
  if (worldParts.ribbonPts) {
    world.remove(worldParts.ribbonPts);
    worldParts.treeGroup.add(worldParts.ribbonPts);
  }
  world.add(worldParts.treeGroup);

  scene.add(world);

  bgUniforms.uTop.value.set(theme.bgTop);
  bgUniforms.uBottom.value.set(theme.bgBottom);
  bgUniforms.uGlow.value.set(theme.bgGlow);
  bgUniforms.uGlowStrength.value = theme.bgGlowStrength;

  bloomPass.strength = theme.bloom.strength;
  bloomPass.radius = theme.bloom.radius;
  bloomPass.threshold = theme.bloom.threshold;

  document.body.dataset.theme = state.theme;
  applyConfigToDom();
  resize();
}

/* ---------------- 布局 ---------------- */
let portrait = false;
let camBaseY = 6.3;
function resize() {
  const w = window.innerWidth;
  const h = window.innerHeight;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  renderer.setPixelRatio(dpr);
  renderer.setSize(w, h);
  composer.setPixelRatio(dpr);
  composer.setSize(w, h);

  const aspect = w / h;
  portrait = aspect < 1.0;
  const letter = state.ending === "letter";
  if (portrait) {
    const tablet = w >= 700;
    const letterNow = state.ending === "letter";
    camera.fov = 48;
    camera.position.set(0, 6.4, tablet ? (letterNow ? 31 : 28.5) : letterNow ? 37.5 : 34.5);
    camera.lookAt(-0.8, tablet ? 4.1 : 4.4, 0);
    camBaseY = 6.4;
  } else if (h < 560) {
    camera.fov = 46;
    camera.position.set(0, 6.1, 20.5);
    camera.lookAt(1.8, 5.0, 0);
    camBaseY = 6.1;
  } else if (letter) {
    // 信笺版式：树往上收、整体缩小，下部留白给居中文字
    const tablet = w < 1200;
    camera.fov = aspect < 1.15 ? 46 : 42;
    camera.position.set(0, 6.0, tablet ? 32 : 35);
    camera.lookAt(0, 1.55, 0);
    camBaseY = 6.0;
  } else {
    const tablet = w < 1200;
    camera.fov = aspect < 1.15 ? 46 : 42;
    camera.position.set(0, 6.3, tablet ? 22.5 : aspect < 1.15 ? 24 : 20.2);
    camera.lookAt(tablet ? 1.95 : 1.35, 5.5, 0);
    camBaseY = 6.3;
  }
  camera.aspect = aspect;
  camera.updateProjectionMatrix();

  const drawH = renderer.getDrawingBufferSize(new THREE.Vector2()).y;
  const scale = drawH / (2 * Math.tan((camera.fov * Math.PI) / 360));
  if (worldParts) {
    ["tree", "sparkles", "ribbon", "heart", "snow", "dust", "stream", "star", "vortex", "meteors"].forEach((k) => {
      if (worldParts[k] && worldParts[k].uniforms.uPixelScale) worldParts[k].uniforms.uPixelScale.value = scale;
    });
    if (worldParts.stars) worldParts.stars.uniforms.uPR.value = renderer.getPixelRatio();
    if (worldParts.burst) worldParts.burst.mat.uniforms.uPixelScale.value = scale;
  }
}
window.addEventListener("resize", resize);

/* ---------------- 文案渲染 ---------------- */
const scriptEl = document.getElementById("scriptLine");
const cnBlock = document.getElementById("cnBlock");
let scriptChars = [];
let cnLines = [];
let cnFrom = null;

function splitChars(text) {
  return Array.from(text).map((ch) => {
    const s = document.createElement("span");
    s.className = "ch";
    s.textContent = ch === " " ? "\u00A0" : ch;
    return s;
  });
}

function buildText() {
  scriptEl.innerHTML = "";
  scriptChars = splitChars("Merry Christmas");
  scriptChars.forEach((s) => scriptEl.appendChild(s));

  cnBlock.innerHTML = "";
  cnLines = [];
  cnFrom = null;

  const zh = state.lang === "zh";
  const lines = [];
  lines.push({ text: zh ? "致 " + state.to + "：" : "To " + state.to + ",", cls: "to", role: "to" });
  state.msg.forEach((m) => lines.push({ text: m, cls: "", role: "msg" }));

  let t = T.zhBase;
  lines.forEach((ln) => {
    const el = document.createElement("div");
    el.className = "line " + ln.cls;
    el.dataset.role = ln.role;
    const chars = splitChars(ln.text);
    chars.forEach((c) => el.appendChild(c));
    cnBlock.appendChild(el);
    cnLines.push({ el, chars, start: t, last: 0, done: false });
    el.style.opacity = "1";
    t += 0.52;
  });

  const fromEl = document.createElement("div");
  fromEl.className = "line from";
  fromEl.dataset.role = "from";
  const fromChars = splitChars(zh ? "—— " + state.from : "— with love, " + state.from);
  fromChars.forEach((c) => fromEl.appendChild(c));
  cnBlock.appendChild(fromEl);
  fromEl.style.opacity = "1";
  const fromStart = t + 0.35;
  cnFrom = { el: fromEl, chars: fromChars, start: fromStart, last: 0, done: false };
  cnLines.push(cnFrom);

  // 文字全部出现后再等 2 秒，底部操作条淡入
  const lineEnd = (o) => o.start + Math.max(0, o.chars.length - 1) * 0.045 + 0.42;
  barAt = Math.max(...cnLines.map(lineEnd)) + 2.0;
}

function revealLine(line, now) {
  if (line.done) return;
  const n = Math.max(0, Math.floor((now - line.start) / 0.045) + 1);
  const upto = Math.min(line.chars.length, n);
  for (let i = 0; i < upto; i++) {
    const a = clamp((now - line.start - i * 0.045) / 0.42).toFixed(3);
    if (line.chars[i].style.opacity !== a) line.chars[i].style.opacity = a;
  }
  line.last = Math.max(line.last, upto);
  if (upto >= line.chars.length) {
    const lastT = line.start + (line.chars.length - 1) * 0.045 + 0.42;
    if (now >= lastT) line.done = true;
  }
}

/* ---------------- 代码打字 ---------------- */
const codeEl = document.getElementById("code");
const CODE_LINES = [
  [0.2, "// Christmas Eve", "c"],
  [0.5, 'import { Sky, Pine, Heart } from "winter";', ""],
  [1.05, "", "blank"],
  [1.1, 'const sky = new Sky({ hue: theme });', ""],
  [1.65, "sky.rain(meteors, { count: 16 });", ""],
  [2.3, "for (const m of meteors) m.fall();", ""],
  [2.95, "await sky.wait(wishes);", ""],
  [3.5, "", "blank"],
  [4.2, "const wish = await sky.catch(meteor);", ""],
  [4.75, "const star = wish.settle();", ""],
  [5.15, "", "blank"],
  [5.2, 'star.sink({ to: "treetop" });', ""],
  [5.7, "const ground = vortex(dust, 2.4);", ""],
  [6.2, "", "blank"],
  [6.25, "const tree = new Pine({ tiers: 12 });", ""],
  [6.85, "for (const layer of tree.layers) {", ""],
  [7.45, "  await layer.grow(dust, 0.6);", ""],
  [8, "}", ""],
  [8.1, "", "blank"],
  [8.4, "tree.glow = 0.86;", ""],
  [8.9, "tree.sparkle(twinkle, 0.011);", ""],
  [9.45, "", "blank"],
  [9.2, "const ribbon = spiral(tree, 4.35);", ""],
  [9.7, "ribbon.color = theme.ribbon[1];", ""],
  [10.15, "", "blank"],
  [10.25, "await dust.trace(ribbon);", ""],
  [10.8, "tree.tip = heart(star);", ""],
  [11.25, "", "blank"],
  [11.9, "const card = letter(to, msg, from);", ""],
  [12.6, "card.font = script(\"Great Vibes\");", ""],
  [13.1, "", "blank"],
  [13.55, 'write("Merry Christmas");', ""],
  [14.2, "await card.reveal();", ""],
  [14.7, "", "blank"],
  [14.9, "while (night) {", ""],
  [15.4, "  sky.rain(meteors, { slow: true });", ""],
  [16, "  await tick();", ""],
  [16.5, "}", ""],
];
let codeLines = [];

function esc(s) {
  return s.replace(/[&<>]/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[m]));
}
function highlight(src) {
  let out = "";
  let i = 0;
  while (i < src.length) {
    const rest = src.slice(i);
    if (rest.startsWith("//")) {
      out += '<span class="tok-c">' + esc(rest) + "</span>";
      break;
    }
    const mS = rest.match(/^"(?:[^"\\]|\\.)*"?/);
    if (mS) {
      out += '<span class="tok-s">' + esc(mS[0]) + "</span>";
      i += mS[0].length;
      continue;
    }
    const mK = rest.match(/^(const|await|new|let|return|async|import|from|for|of|while)\b/);
    if (mK) {
      out += '<span class="tok-k">' + esc(mK[0]) + "</span>";
      i += mK[0].length;
      continue;
    }
    const mF = rest.match(/^([A-Za-z_$][\w$]*)(?=\()/);
    if (mF) {
      out += '<span class="tok-f">' + esc(mF[0]) + "</span>";
      i += mF[0].length;
      continue;
    }
    out += esc(src[i]);
    i++;
  }
  return out;
}

function buildCode() {
  codeEl.innerHTML = "";
  codeLines = CODE_LINES.map(([start, raw, kind]) => {
    const text = raw === "tree.tip = heart(star);" && state.top === "star" ? "tree.tip = star;" : raw;
    const el = document.createElement("span");
    el.className = "ln";
    const line = { el, text, start, kind, typed: -1 };
    if (kind === "blank") {
      el.innerHTML = "&nbsp;";
      line.typed = 0;
    }
    codeEl.appendChild(el);
    return line;
  });
}

function updateCode(now) {
  for (const line of codeLines) {
    if (!line.text) continue;
    let n = 0;
    if (now >= line.start) n = Math.min(line.text.length, Math.floor((now - line.start) * 46) + 1);
    if (n === line.typed) continue;
    line.typed = n;
    if (n === 0) { line.el.innerHTML = ""; continue; }
    const active = n < line.text.length;
    line.el.innerHTML = highlight(line.text.slice(0, n)) + (active ? '<span class="caret"></span>' : "");
    // 代码满了就往上滚，正在打的那行保持在框的下半部分
    const want = Math.max(0, line.el.offsetTop - codeEl.offsetTop - codeEl.clientHeight * 0.68);
    if (Math.abs(codeEl.scrollTop - want) > 2) codeEl.scrollTo({ top: want, behavior: "smooth" });
  }
}

/* ---------------- 主循环状态 ---------------- */
let startMs = performance.now() - SEEK * 1000;
let seekTime = SEEK;
let frameDt = 1 / 60;
let lastFrameMs = performance.now();
let flash = 0;
let dragRot = 0;
let dragging = false;
const headVec = new THREE.Vector3();

function restart() {
  codeEl.scrollTop = 0;
  startMs = performance.now();
  seekTime = 0;
  hideBar();
  dragRot = 0;
  flash = 0;
  dragging = false;
  codeLines.forEach((l) => {
    l.typed = -1;
    if (!l.text) { l.el.innerHTML = "&nbsp;"; l.typed = 0; }
    else l.el.innerHTML = "";
  });
  scriptChars.forEach((c) => (c.style.opacity = "0"));
  cnLines.forEach((l) => {
    l.last = 0;
    l.done = false;
    l.el.style.opacity = "1";
    l.chars.forEach((c) => (c.style.opacity = "0"));
  });
  document.getElementById("codebox").classList.remove("on");
}

function update(now) {
  const t = now;
  const theme = THEMES[state.theme];
  flash *= Math.exp(-frameDt * 3.2);

  // 粒子聚合
  const gp = easeInOutCubic(clamp((t - T.gatherStart) / (T.gatherEnd - T.gatherStart)));
  const cloud = 0;
  const formRamp = smoothstep(T.form - 0.2, T.form + 1.2, t);
  const flare = Math.exp(-Math.pow((t - T.form - 0.1) / 0.35, 2));
  const bright = theme.pointBright * (0.9 + formRamp * 0.35 + flare * 0.55);

  if (worldParts) {
    worldParts.tree.uniforms.uTime.value = t;
    worldParts.tree.uniforms.uProgress.value = gp;
    worldParts.tree.uniforms.uCloud.value = cloud;
    worldParts.tree.uniforms.uCloudAlpha.value = smoothstep(T.gatherStart - 0.4, T.gatherStart + 0.5, t);
    worldParts.tree.uniforms.uBright.value = bright * 1.18 * (1 + flash * 0.55);
    worldParts.sparkles.uniforms.uTime.value = t;
    worldParts.sparkles.uniforms.uProgress.value = gp;

    // 开场：星尘流 → 星核 + 十字星芒 → 下沉 → 星河旋涡盘 → 树由下往上生长
    const sx = clamp((t - T.streamStart) / (T.streamSweep - T.streamStart), 0, 1);
    const sweep = 1.35 * (1 - Math.pow(1 - sx, 1.5));
    worldParts.stream.uniforms.uTime.value = t;
    worldParts.stream.uniforms.uSweep.value = sweep;
    worldParts.stream.uniforms.uOpacity.value = 1 - smoothstep(T.starIntroEnd + 0.2, T.starIntroEnd + 1.05, t);
    worldParts.stream.uniforms.uBright.value = theme.pointBright * 1.2;

    const starIn = smoothstep(T.starIntroStart, T.starIntroEnd, t);
    const sink = easeInOutCubic(clamp((t - T.starSinkStart) / (T.starSinkEnd - T.starSinkStart)));
    const starY = lerp(11.0, 10.2, sink);
    // top=star：星核留在树顶不淡出（缩到与原爱心相近）；top=heart：原版星核淡出、化成爱心
    const keepStar = state.top === "star";
    const starFade = keepStar ? 1 : 1 - smoothstep(T.heartStart - 0.05, T.heartStart + 0.55, t);
    worldParts.starGroup.position.set(0, starY, 0.2);
    worldParts.starGroup.scale.setScalar(keepStar ? 1.02 : 1.25);
    worldParts.starGroup.rotation.y = Math.sin(t * 0.4) * 0.12;
    worldParts.star.uniforms.uTime.value = t;
    worldParts.star.uniforms.uIntro.value = starIn;
    worldParts.star.uniforms.uPulse.value = Math.max(0, 1 - Math.abs(t - (T.starIntroEnd + 0.12)) / 0.45) * 0.5;
    worldParts.star.uniforms.uOpacity.value = starFade * smoothstep(T.starIntroStart - 0.1, T.starIntroStart + 0.6, t);
    if (worldParts.meteors) {
      worldParts.meteors.uniforms.uTime.value = t;
      worldParts.meteors.uniforms.uOpacity.value = 1 - smoothstep(T.introMeteorsFade, T.introMeteorsFade + 0.6, t);
      worldParts.meteors.uniforms.uAmb.value = smoothstep(T.ambientMeteors, T.ambientMeteors + 1.0, t);
    }
    worldParts.stream.visible = false;
    const flareGlow = smoothstep(T.starIntroStart + 0.35, T.starIntroEnd + 0.1, t) * starFade;
    worldParts.starFlare.mat.uniforms.uGlow.value = flareGlow * (keepStar ? 0.45 : 1);
    worldParts.starFlare.mat.uniforms.uBurst.value =
      smoothstep(T.starIntroStart + 0.4, T.starIntroEnd, t) * (1 - 0.6 * smoothstep(T.starSinkEnd, T.starSinkEnd + 0.8, t));
    worldParts.starFlare.mesh.position.set(0, starY, 0.25);

    // 星河旋涡盘：开场在树脚展开，之后一直缓慢旋转
    worldParts.vortex.uniforms.clock.value = t;
    worldParts.vortex.uniforms.elapsed.value = Math.max(0, t - T.vortexStart);
    worldParts.vortex.uniforms.uOpacity.value = smoothstep(T.vortexStart, T.vortexStart + 0.9, t);
    worldParts.vortexPts.visible = t > T.vortexStart - 0.05;

    let draw = 0;
    if (worldParts.ribbon) {
      draw = easeInOutCubic(clamp((t - T.ribbonStart) / (T.ribbonEnd - T.ribbonStart)));
      worldParts.ribbon.uniforms.uTime.value = t;
      worldParts.ribbon.uniforms.uDraw.value = draw < 0.002 ? -1 : draw;
      worldParts.ribbon.uniforms.uBright.value = theme.pointBright * ((theme.ribbonBright || 1.55) + formRamp * 0.1);
    }

    const hp = easeInOutCubic(clamp((t - T.heartStart) / (T.heartEnd - T.heartStart)));
    if (worldParts.heart) {
      worldParts.heart.uniforms.uTime.value = t;
      worldParts.heart.uniforms.uProgress.value = hp;
      worldParts.heart.uniforms.uCloudAlpha.value = smoothstep(T.heartStart - 0.25, T.heartStart + 0.5, t);
    }

    if (worldParts.snow) worldParts.snow.uniforms.uTime.value = t;
    worldParts.stars.uniforms.uTime.value = t;
    worldParts.dust.uniforms.uTime.value = t;
    bgUniforms.uTime.value = t;

    worldParts.haze.opacity = 0;

    // 树自转：约 42 秒一圈；结尾按住拖动可以左右转，松手慢慢回正
    if (!dragging) dragRot *= Math.exp(-frameDt * 1.5);
    worldParts.treeGroup.rotation.y = t * 0.15 + dragRot;

    updateBurst(frameDt, t);

    // 丝带光头
    if (worldParts.head) {
      if (draw > 0.001 && draw < 0.999) {
        helixPoint(draw, headVec);
        worldParts.head.position.copy(headVec);
        worldParts.head.material.opacity = 0.95;
      } else {
        worldParts.head.material.opacity *= 0.94;
      }
    }

    // 爱心光晕（压到很淡，靠粒子本身成形）
    if (worldParts.heart) {
      worldParts.heartGlow.opacity = hp * 0.05;
      worldParts.heartPts.position.y = Math.sin(t * 1.1) * 0.045;
      const pulse = 1 + Math.sin(t * 1.6) * 0.012;
      worldParts.heartPts.scale.setScalar(pulse);
    }

    if (worldParts.bodyGlow) {
      worldParts.bodyGlow.opacity = 0;
    }

    // 相机轻微呼吸
    if (!portrait) camera.position.y = camBaseY + Math.sin(t * 0.23) * 0.05;
  }

  // 代码框（默认不显示；code=true 时才打字）
  if (state.code) {
    const box = document.getElementById("codebox");
    if (t > 0.15) box.classList.add("on");
    updateCode(t);
  }

  // Merry Christmas
  const mIdx = (t - T.merry) / 0.052;
  for (let i = 0; i < scriptChars.length; i++) {
    const a = clamp((mIdx - i) / 3.2);
    if (scriptChars[i].style.opacity !== a.toFixed(3)) scriptChars[i].style.opacity = a.toFixed(3);
  }

  // 中文
  for (const line of cnLines) revealLine(line, t);

  // 结尾操作条
  if (started && t >= barAt) showBar();
}

/* ============================================================================
   P1.5：配乐 / 结尾操作条 / 存图 / 分享
   ========================================================================== */

/* ---------------- 配乐 ----------------
   不托管音频：用 iTunes lookup 拿 30 秒试听地址（fetch 有 CORS 头，挡了就退 JSONP）。
   拿不到就静音，贺卡照常放完。 */
const musicEl = document.getElementById("music");
const mToggle = document.getElementById("mToggle");
const mLink = document.getElementById("mLink");
const audio = new Audio();
let track = null;
let musicStarted = false;
let musicMuted = false;
let playRounds = 0;

async function setupMusic() {
  if (!state.music) return;
  const preset = MUSIC_PRESETS[state.music] || null;
  const id = preset ? preset.trackId : state.music.startsWith("id:") ? state.music.slice(3) : "";
  if (!id) return;
  const row = await lookupTrack(id);
  if (!row || !row.previewUrl) return;
  track = {
    src: row.previewUrl,
    title: preset ? preset.name : row.trackName || "Untitled",
    artist: preset ? preset.artist : row.artistName || "",
    view: row.trackViewUrl || "",
  };
  audio.preload = "auto";
  audio.crossOrigin = "anonymous"; // iTunes previews send Access-Control-Allow-Origin: *, so the video can carry the music
  audio.src = track.src;
  audio.volume = 0.55;
  document.getElementById("mName").textContent = track.artist
    ? `${track.title} — ${track.artist}`
    : track.title;
  if (track.view) mLink.href = track.view;
  else mLink.remove();
  musicEl.classList.add("on");
  if (!GATE_ON) armFirstGesture();
}

function playMusic() {
  if (!track || musicStarted) return;
  musicStarted = true;
  audio.play().catch(() => {
    musicStarted = false;
  });
}

audio.addEventListener("ended", () => {
  playRounds += 1;
  if (playRounds === 1) {
    // 播完再循环一次就停
    audio.currentTime = 0;
    audio.play().catch(() => {});
  }
});

function setMuted(v) {
  musicMuted = v;
  audio.muted = v;
  mToggle.classList.toggle("muted", v);
  mToggle.setAttribute("aria-pressed", v ? "false" : "true");
}

musicEl.addEventListener("click", (e) => {
  if (e.target.closest(".m-link")) return;
  if (!musicStarted) playMusic();
  else setMuted(!musicMuted);
});

let gestureArmed = false;
function armFirstGesture() {
  if (gestureArmed) return;
  gestureArmed = true;
  const go = () => {
    playMusic();
    document.removeEventListener("pointerdown", go);
    document.removeEventListener("keydown", go);
  };
  document.addEventListener("pointerdown", go);
  document.addEventListener("keydown", go);
}

/* ---------------- 结尾操作条 ---------------- */
const barEl = document.getElementById("bar");
let barShown = false;
let barAt = 120;
let dimTimer = 0;
let lastBump = 0;

function showBar() {
  if (barShown) return;
  barShown = true;
  barEl.classList.add("on");
  document.body.classList.add("bar-on");
  resetDim();
}

function hideBar() {
  barShown = false;
  barEl.classList.remove("on", "dim");
  document.body.classList.remove("bar-on");
  clearTimeout(dimTimer);
}

function resetDim() {
  barEl.classList.remove("dim");
  clearTimeout(dimTimer);
  dimTimer = setTimeout(() => {
    if (barShown) barEl.classList.add("dim");
  }, 5000);
}

function bump() {
  if (!barShown) return;
  const now = performance.now();
  if (now - lastBump < 400) return;
  lastBump = now;
  resetDim();
}

["pointermove", "pointerdown", "keydown", "touchstart"].forEach((ev) =>
  window.addEventListener(ev, bump, { passive: true })
);

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("on");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => el.classList.remove("on"), 1900);
}

function replyHref() {
  const raw = rawFromLocation();
  const p = new URLSearchParams();
  if (raw && typeof raw.from === "string" && raw.from.trim()) p.set("to", state.from);
  p.set("from", state.to);
  p.set("theme", state.theme);
  return new URL(`../make.html?${p.toString()}`, location.href).href;
}

function makeHref() {
  return new URL("../make.html", location.href).href;
}

/* ---------------- 存成图片 ----------------
   WebGL 画面 + canvas 2D 排的文字（同字体、同版式），竖 1080×1920 / 横 1920×1080。 */
const SITE_HOST = SITE_BASE.replace(/^https?:\/\//, "").replace(/\/+$/, "");

function wrapToWidth(ctx, text, maxW) {
  if (ctx.measureText(text).width <= maxW) return [text];
  const out = [];
  let cur = "";
  for (const ch of Array.from(text)) {
    const next = cur + ch;
    if (cur && ctx.measureText(next).width > maxW) {
      out.push(cur);
      cur = ch;
    } else {
      cur = next;
    }
  }
  if (cur) out.push(cur);
  return out;
}

// opts.canvas: draw into this canvas (video frames reuse one); opts.scale: output size factor;
// opts.t: seconds into the card — text appears as it does on screen (typed letter by letter). Omitted = everything shown.
async function renderCardImage(portrait, opts = {}) {
  const W = portrait ? 1080 : 1920;
  const H = portrait ? 1920 : 1080;
  const sc = opts.scale || 1;
  const c = opts.canvas || document.createElement("canvas");
  if (c.width !== Math.round(W * sc)) c.width = Math.round(W * sc);
  if (c.height !== Math.round(H * sc)) c.height = Math.round(H * sc);
  const ctx = c.getContext("2d");
  ctx.setTransform(sc, 0, 0, sc, 0, 0);
  ctx.globalAlpha = 1;
  ctx.fillStyle = "#000";
  ctx.fillRect(0, 0, W, H);
  const tNow = typeof opts.t === "number" ? opts.t : Infinity;
  const typed = (text, start) => {
    if (tNow === Infinity) return text;
    const chars = Array.from(text);
    const n = Math.floor((tNow - start) / 0.045) + 1;
    return n <= 0 ? "" : chars.slice(0, Math.min(chars.length, n)).join("");
  };

  // 同一帧里先渲再取，避免 WebGL 缓冲区被清空
  composer.render();
  const bw = canvas.width;
  const bh = canvas.height;
  const k = Math.max(W / bw, H / bh);
  ctx.drawImage(canvas, (W - bw * k) / 2, (H - bh * k) / 2, bw * k, bh * k);

  const theme = THEMES[state.theme];
  const zh = state.lang === "zh";
  const bodyFont = zh ? '"Noto Serif SC","Songti SC",serif' : '"Great Vibes",cursive';
  const center = state.ending === "letter";
  const x = portrait ? (center ? W / 2 : 92) : center ? W / 2 : Math.round(W * 0.62);
  const maxW = portrait ? W - (center ? 200 : 184) : center ? W * 0.78 : W * 0.34;

  let fs = portrait
    ? { script: 96, to: 44, msg: 38, from: 30 }
    : { script: 92, to: 40, msg: 34, from: 27 };
  const hang = (s) => ({
    script: s.script * 1.2,
    gap1: 30,
    to: s.to * 1.5,
    gap2: 18,
    msg: s.msg * 1.9,
    gap3: 34,
    from: s.from * 1.5,
  });

  const layout = (s) => {
    const hh = hang(s);
    ctx.font = `${s.msg}px ${bodyFont}`;
    const lines = [];
    state.msg.forEach((m) => lines.push(...wrapToWidth(ctx, m, maxW)));
    const total = hh.script + hh.gap1 + hh.to + hh.gap2 + lines.length * hh.msg + hh.gap3 + hh.from;
    return { hh, lines, total };
  };

  let lay = layout(fs);
  const availH = portrait ? H * 0.6 : center ? H * 0.62 : H * 0.64;
  if (lay.total > availH) {
    const s = availH / lay.total;
    fs = { script: fs.script * s, to: fs.to * s, msg: fs.msg * s, from: fs.from * s };
    lay = layout(fs);
  }

  // 底部压暗一点，文字压得住
  const grad = ctx.createLinearGradient(0, H * 0.42, 0, H);
  grad.addColorStop(0, "rgba(0,0,0,0)");
  grad.addColorStop(1, "rgba(0,0,0,.42)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, H * 0.42, W, H * 0.58);

  const bottom = portrait ? H - H * 0.085 : H * 0.86;
  let y = bottom - lay.total;
  ctx.textAlign = center ? "center" : "left";
  ctx.textBaseline = "top";

  ctx.font = `${fs.script}px "Great Vibes",cursive`;
  ctx.fillStyle = "#ffffff";
  ctx.shadowColor = theme.scriptGlow;
  ctx.shadowBlur = 30;
  ctx.globalAlpha = tNow === Infinity ? 1 : clamp((tNow - T.merry) / 1.1);
  ctx.fillText("Merry Christmas", x, y);
  ctx.globalAlpha = 1;
  ctx.shadowBlur = 0;
  y += lay.hh.script + lay.hh.gap1;

  ctx.font = `${fs.to}px ${bodyFont}`;
  ctx.fillStyle = theme.ink;
  const starts = cnLines.map((l) => l.start);
  ctx.fillText(typed(zh ? `致 ${state.to}：` : `To ${state.to},`, starts[0] ?? 0), x, y);
  y += lay.hh.to + lay.hh.gap2;

  ctx.font = `${fs.msg}px ${bodyFont}`;
  // wrapped lines inherit their message's start; later pieces of one message start after the earlier pieces are typed
  let mi = 0, used = 0;
  const pieces = [];
  state.msg.forEach((m, i) => wrapToWidth(ctx, m, maxW).forEach((piece) => pieces.push({ piece, i })));
  for (const { piece, i } of pieces) {
    if (i !== mi) { mi = i; used = 0; }
    const start = (starts[i + 1] ?? 0) + used * 0.045;
    used += Array.from(piece).length;
    ctx.fillText(typed(piece, start), x, y);
    y += lay.hh.msg;
  }
  y += lay.hh.gap3;

  ctx.font = `${fs.from}px ${bodyFont}`;
  ctx.fillStyle = theme.inkDim;
  ctx.fillText(typed(zh ? `—— ${state.from}` : `— with love, ${state.from}`, cnFrom ? cnFrom.start : 0), x, y);

  // 右下角站点字样
  ctx.textAlign = "right";
  ctx.textBaseline = "alphabetic";
  ctx.font = "22px -apple-system, BlinkMacSystemFont, 'Helvetica Neue', sans-serif";
  ctx.fillStyle = "rgba(255,255,255,.34)";
  ctx.fillText(SITE_HOST, W - 44, H - 42);

  return c;
}

function canvasToBlob(c) {
  return new Promise((resolve) => c.toBlob(resolve, "image/png"));
}

function downloadBlob(blob, name) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

let exporting = false;
async function saveImage(btn) {
  if (exporting) return;
  exporting = true;
  const old = btn ? btn.textContent : "";
  if (btn) {
    btn.disabled = true;
    btn.textContent = "Saving…";
  }
  try {
    const portrait = window.innerHeight >= window.innerWidth;
    const c = await renderCardImage(portrait);
    const blob = await canvasToBlob(c);
    if (!blob) throw new Error("empty");
    downloadBlob(blob, portrait ? "merry-christmas-portrait.png" : "merry-christmas-landscape.png");
    if (btn) btn.textContent = "Saved";
  } catch {
    toast("Couldn't save the image");
    if (btn) btn.textContent = old;
  } finally {
    exporting = false;
    setTimeout(() => {
      if (btn) {
        btn.disabled = false;
        btn.textContent = old;
      }
    }, 1600);
  }
}

/* ---------------- Save video: replay from the start and record it, music included ---------------- */
let recording = false;
let audioGraph = null;
function videoMime() {
  if (typeof MediaRecorder === "undefined" || !HTMLCanvasElement.prototype.captureStream) return "";
  for (const m of ["video/mp4;codecs=avc1.42E01E,mp4a.40.2", "video/mp4", "video/webm;codecs=vp9,opus", "video/webm;codecs=vp8,opus", "video/webm"]) {
    if (MediaRecorder.isTypeSupported(m)) return m;
  }
  return "";
}
function musicStream() {
  if (!track) return null;
  try {
    if (!audioGraph) {
      const ac = new (window.AudioContext || window.webkitAudioContext)();
      const src = ac.createMediaElementSource(audio);
      const dest = ac.createMediaStreamDestination();
      src.connect(ac.destination);
      src.connect(dest);
      audioGraph = { ac, dest };
    }
    audioGraph.ac.resume();
    return audioGraph.dest.stream;
  } catch {
    return null;
  }
}

async function saveVideo(btn) {
  const mime = videoMime();
  if (!mime) { toast("This browser can't record video — try Save image"); return; }
  if (recording || exporting) return;
  recording = true;
  const portrait = window.innerHeight >= window.innerWidth;
  const out = document.createElement("canvas");
  // Size the canvas before capturing: Safari's recorder keeps the size the canvas had when capture began (default 300×150).
  await renderCardImage(portrait, { canvas: out, scale: 2 / 3, t: 0 });
  const stream = out.captureStream(30);
  const music = musicStream();
  if (music) music.getAudioTracks().forEach((tr) => stream.addTrack(tr));
  const chunks = [];
  const rec = new MediaRecorder(stream, { mimeType: mime, videoBitsPerSecond: 6_000_000 });
  rec.ondataavailable = (e) => e.data && e.data.size && chunks.push(e.data);
  const done = new Promise((resolve) => (rec.onstop = resolve));
  const old = btn ? btn.innerHTML : "";
  document.body.classList.add("recording");
  restart();
  if (track) {
    audio.currentTime = 0;
    playRounds = 0;
    musicStarted = false;
    playMusic();
  }
  const end = barAt + 1.2;
  rec.start(500);
  await new Promise((resolve) => {
    const frame = async () => {
      const t = (performance.now() - startMs) / 1000;
      await renderCardImage(portrait, { canvas: out, scale: 2 / 3, t });
      if (btn) btn.textContent = `● ${Math.max(0, Math.ceil(end - t))}s`;
      if (t >= end) resolve();
      else requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  });
  rec.stop();
  await done;
  document.body.classList.remove("recording");
  recording = false;
  if (btn) btn.innerHTML = old;
  const ext = mime.startsWith("video/mp4") ? "mp4" : "webm";
  const blob = new Blob(chunks, { type: mime.split(";")[0] });
  const file = new File([blob], `merry-christmas.${ext}`, { type: blob.type });
  if (navigator.canShare && navigator.canShare({ files: [file] })) {
    try { await navigator.share({ files: [file], title: "Merry Christmas" }); return; } catch (err) { if (err && err.name === "AbortError") return; }
  }
  downloadBlob(blob, file.name);
  toast("Video saved");
}

async function imageFile() {
  const portrait = window.innerHeight >= window.innerWidth;
  const c = await renderCardImage(portrait);
  const blob = await canvasToBlob(c);
  return blob ? new File([blob], "merry-christmas.png", { type: "image/png" }) : null;
}

async function copyLink() {
  try {
    await navigator.clipboard.writeText(location.href);
    toast("Link copied");
  } catch {
    toast("Copy the link from the address bar");
  }
}

async function doShare() {
  const url = location.href;
  const title = state.lang === "zh" ? `来自 ${state.from} 的圣诞贺卡` : `A Christmas card from ${state.from}`;
  if (navigator.share) {
    try {
      if (navigator.canShare) {
        const file = await imageFile().catch(() => null);
        if (file && navigator.canShare({ files: [file] })) {
          await navigator.share({ files: [file], title, url });
          return;
        }
      }
      await navigator.share({ title, url });
      return;
    } catch (err) {
      if (err && err.name === "AbortError") return;
    }
  }
  await copyLink();
}

barEl.addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-act]");
  if (!btn) return;
  bump();
  const act = btn.dataset.act;
  if (act === "replay") restart();
  else if (act === "reply") location.assign(replyHref());
  else if (act === "make") location.assign(makeHref());
  else if (act === "save") saveImage(btn);
  else if (act === "video") saveVideo(btn);
  else if (act === "share") doShare();
});

/* ---------------- 结尾：点一下炸星屑 / 按住拖动转树 ---------------- */
let hintShown = false;
function showTapHint() {
  if (hintShown) return;
  hintShown = true;
  const el = document.getElementById("tapHint");
  el.classList.add("on");
  setTimeout(() => el.classList.remove("on"), 3000);
}

let dragStartX = 0;
let dragBase = 0;
canvas.addEventListener("pointerdown", (e) => {
  if (!barShown) return;
  dragging = true;
  dragStartX = e.clientX;
  dragBase = dragRot;
  spawnBurstAt(e.clientX, e.clientY);
  showTapHint();
});
window.addEventListener("pointermove", (e) => {
  if (!dragging) return;
  dragRot = clamp(dragBase + (e.clientX - dragStartX) * 0.006, -1.15, 1.15);
});
window.addEventListener("pointerup", () => (dragging = false));
window.addEventListener("pointercancel", () => (dragging = false));

/* ---------------- 渲染循环 ---------------- */
window.__TREE__ = {
  info() {
    return {
      theme: state.theme,
      lang: state.lang,
      top: state.top,
      snow: state.snow,
      meteors: state.meteors,
      ribbon: state.ribbon,
      ending: state.ending,
      code: state.code,
      draw: worldParts.ribbon ? worldParts.ribbon.uniforms.uDraw.value : null,
      ribbonVisible: worldParts.ribbonPts ? worldParts.ribbonPts.visible : false,
      ribbonCount: worldParts.ribbonPts ? worldParts.ribbonPts.geometry.attributes.position.count : 0,
      headOpacity: worldParts.head ? worldParts.head.material.opacity : 0,
      headPos: worldParts.head ? worldParts.head.position.toArray() : null,
      pixelScale: worldParts.tree.uniforms.uPixelScale.value,
      progress: worldParts.tree.uniforms.uProgress.value,
      heart: worldParts.heart ? worldParts.heart.uniforms.uProgress.value : null,
      autoRotate: worldParts.treeGroup.rotation.y,
    };
  },
  seek(s) {
    startMs = performance.now() - s * 1000;
    seekTime = s;
  },
};

// 给截图 / 自测用的钩子（不影响正常使用）
window.__CARD__ = {
  gateOn: () => GATE_ON,
  gateOpen: () => gateOpening,
  open: () => openGate(),
  barShown: () => barShown,
  barAt: () => barAt,
  replyUrl: () => replyHref(),
  makeUrl: () => makeHref(),
  videoMime: () => videoMime(),
  exportDataURL: async (mode) => (await renderCardImage(mode !== "landscape")).toDataURL("image/png"),
  music: () => ({
    key: state.music,
    ready: !!track,
    started: musicStarted,
    muted: musicMuted,
    title: track ? track.title : "",
    url: track ? track.view : "",
    src: track ? track.src : "",
    elSrc: audio.src,
    paused: audio.paused,
  }),
};
let ready = false;
function tick() {
  requestAnimationFrame(tick);
  const frameNow = performance.now();
  frameDt = Math.min(0.05, Math.max(0.001, (frameNow - lastFrameMs) / 1000));
  lastFrameMs = frameNow;
  // 第四轮：开场回来了（星尘流 → 星核 → 星河旋涡盘 → 树生长）
  const now = FREEZE ? seekTime : started ? (frameNow - startMs) / 1000 : 0;  canvas.style.opacity = Math.min(1, now / 0.55).toFixed(3);
  update(now);
  composer.render();
  if (!ready) {
    ready = true;
    const load = document.getElementById("loading");
    load.classList.add("off");
    setTimeout(() => (load.style.display = "none"), 1000);
    window.__READY__ = true;
  }
}

/* ---------------- 快捷键 ---------------- */
document.addEventListener("keydown", (e) => {
  const tag = (document.activeElement && document.activeElement.tagName) || "";
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  const k = e.key.toLowerCase();
  if (k === "h") { e.preventDefault(); document.body.classList.toggle("pure"); }
  else if (k === "r") { e.preventDefault(); restart(); }
});

/* ---------------- 启动 ---------------- */
applyConfigToDom();
if (state.code) buildCode();
buildWorld();
buildText();
resize();
buildGate();
setupMusic();
tick();

if (document.fonts && document.fonts.ready) {
  Promise.all([
    document.fonts.load('30px "Great Vibes"', "To my dearest, may this winter be gentle with you"),
    document.fonts.load('40px "Great Vibes"', "Merry Christmas"),
    document.fonts.load('400 24px "Noto Serif SC"', "愿这个冬天温柔待你亲爱的我"),
  ]).then(() => document.fonts.ready).then(() => { window.__FONTS_READY__ = true; }).catch(() => { window.__FONTS_READY__ = true; });
} else {
  window.__FONTS_READY__ = true;
}
