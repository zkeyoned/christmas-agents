#!/usr/bin/env node
/* JS ↔ Python 一致性检查：同样的配置，两边 normalize + encode 必须逐字节相同。
   用法：cd card && node tools/crosscheck.mjs */

import { execFileSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { encode, decode, normalize } from "../c/config.js";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const pySnippet = [
  "import json, sys",
  `sys.path.insert(0, ${JSON.stringify(root)})`,
  "import cardlink",
  "print(cardlink.encode(json.loads(sys.argv[1])))",
].join("\n");

const cases = [
  {},
  { theme: "aurora-ice" },
  { theme: "golden-hearth", to: "Mom", ending: "letter" },
  { theme: "emerald-velvet", to: "妈妈", msg: ["愿这个冬天温柔待你，", "🎄"], from: "小得" },
  { to: "A".repeat(40), msg: ["b".repeat(80)] },
  { to: "👨‍👩‍👧‍👦".repeat(9), msg: ["🎄".repeat(70)] },
  { theme: "rainbow", top: "moon", snow: "blizzard", ending: "poem", lang: "fr" },
  { msg: ['<img src=x onerror=alert(1)>', "<script>alert(1)</script>"], from: "Key" },
  { theme: "silver-snow", meteors: false, ribbon: false, code: true, snow: "none", top: "heart" },
  { msg: "a|b|  |c", to: "  Mom  ", from: " Me " },
  { theme: "candy-cane", gate: false, music: "jazz" },
  { theme: "midnight-gold", music: "id:585972803", ending: "letter" },
  { theme: "gingerbread", gate: "yes", music: "mp3" },
];

let failed = 0;
for (const cfg of cases) {
  const js = encode(cfg);
  const py = execFileSync("python3", ["-c", pySnippet, JSON.stringify(cfg)]).toString().trim();
  const okEnc = js === py;
  const okDec = JSON.stringify(decode(py)) === JSON.stringify(normalize(cfg));
  if (!okEnc || !okDec) {
    failed++;
    console.error("FAIL", JSON.stringify(cfg));
    console.error("  js:", js);
    console.error("  py:", py);
  } else {
    console.log("PASS", js.slice(0, 28) + (js.length > 28 ? "…" : ""));
  }
}
console.log(failed ? `\n${failed} cases failed` : `\n${cases.length} cases identical`);
process.exit(failed ? 1 : 0);
