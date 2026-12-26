// Cast v2 for "Operación Flagship": fuller cartoon people (ears, noses, eye whites, hands, shoes, clothes), lip-sync mouths,
// dangerous-looking fugitives, agents in disguise, SWAT, chicken mascot. Design canvas 600 x 1000, soles at y = 975.
import { INK, mix, shade, toHex } from "./toon.js";

const rad = (d) => (d * Math.PI) / 180;
const L = (a, b, t) => a + (b - a) * t;
const quad = (a, k, b, n = 10) => { const o = []; for (let i = 0; i <= n; i++) { const t = i / n, s = 1 - t; o.push([s * s * a[0] + 2 * s * t * k[0] + t * t * b[0], s * s * a[1] + 2 * s * t * k[1] + t * t * b[1]]); } return o; };
const ellP = (cx, cy, rx, ry, a0 = 0, a1 = 360, n = 40) => { const o = []; for (let i = 0; i <= n; i++) { const a = rad(a0 + ((a1 - a0) * i) / n); o.push([cx + rx * Math.cos(a), cy + ry * Math.sin(a)]); } return o; };
const sq = (cx, cy, a, b, nT, nB, n = 64, jaw = 0) => { // superellipse head, flatter jaw with nB
  const o = [];
  for (let i = 0; i < n; i++) {
    const t = (i / n) * Math.PI * 2, c = Math.cos(t), s = Math.sin(t), e = 2 / (s < 0 ? nT : nB);
    let X = Math.sign(c) * Math.abs(c) ** e; const Y = Math.sign(s) * Math.abs(s) ** e;
    if (Y > 0) X *= 1 - jaw * Y * Y;
    o.push([cx + a * X, cy + b * Y]);
  }
  return o;
};
export const SKINS = { light: "#ffdcc0", tan: "#e9b48c", olive: "#d9a477", brown: "#a8714a", dark: "#7a4e32", pale: "#ffe6d2" };
const MOUTH = "#5a1e28", TEETH = "#ffffff", TONGUE = "#e0707a", WHITE = "#ffffff";

// ---------------------------------------------------------------------------------------------------- characters
// look presets. Every field optional; see person2() for meaning.
const thug = (o) => ({ build: "big", jaw: "square", brows: "heavy", eyes: "narrow", stubble: true, ...o });
export const CHAR = {
  // narrator-world fugitives (dangerous look)
  fugi: thug({ skin: SKINS.tan, hair: { style: "buzz", col: "#2a1f1c" }, top: "leather", topCol: "#2b2426", shirtCol: "#7a1f24", pants: "#2c3442", shoes: "#141218", scar: true, tattoo: "neck", earring: true, chain: true }),
  fugiB: thug({ skin: SKINS.brown, hair: { style: "none" }, hat: "beanie", hatCol: "#3a4048", top: "hoodie", topCol: "#4a5240", pants: "#25262c", shoes: "#e9e5dc", beard: "goatee", beardCol: "#1d1614", tattoo: "hand", chain: true }),
  fugiC: thug({ build: "normal", skin: SKINS.light, hair: { style: "slick", col: "#1c1716" }, top: "tank", topCol: "#ece9e0", pants: "#3a3f5a", shoes: "#1d1a1e", sunglasses: true, tattoo: "arms", scar: true, beard: "moustache", beardCol: "#1c1716" }),
  fugiD: thug({ skin: SKINS.olive, hair: { style: "mohawk", col: "#151214" }, top: "leather", topCol: "#1e1b20", shirtCol: "#d8d4c8", pants: "#3b2f2a", shoes: "#141218", beard: "full", beardCol: "#2a1d18", tattoo: "neck", earring: true }),
  fugiE: thug({ build: "normal", skin: SKINS.dark, hat: "cap", hatCol: "#7a1f24", hair: { style: "none" }, top: "track", topCol: "#26304a", pants: "#26304a", shoes: "#e9e5dc", eyes: "narrow", chain: true, scar: true }),
  // agents
  jefe: { build: "big", skin: SKINS.light, jaw: "square", hair: { style: "short", col: "#9a958e" }, brows: "heavy", browCol: "#7a756e", beard: "moustache", beardCol: "#8a857e", top: "shirt", topCol: "#eef0f2", tie: "#2f3f6a", holster: true, pants: "#3a3d48", shoes: "#2a1e18", nose: "big" },
  joven: { build: "slim", skin: SKINS.pale, hair: { style: "curly", col: "#6a3a1e" }, top: "sweater", topCol: "#8a5a3a", shirtCol: "#e8eef6", tie: "#7a2a2a", pants: "#4a4a52", shoes: "#3a2a20", glasses: true },
  mujer: { build: "woman", skin: SKINS.tan, hair: { style: "long", col: "#3a2418" }, top: "blouse", topCol: "#c2553e", pants: "#2e3448", skirt: "#2e3448", shoes: "#2a1e22", headset: true, lipstick: true },
  presentador: { build: "normal", skin: SKINS.light, jaw: "round", hair: { style: "slick", col: "#c9a05a" }, top: "tux", topCol: "#d6a32a", shirtCol: "#ffffff", bowtie: "#b5302a", pants: "#1e1c24", shoes: "#141218", grin: true },
  usher: (v = 0) => ({ build: v % 2 ? "big" : "normal", skin: [SKINS.light, SKINS.brown, SKINS.olive][v % 3], jaw: "square", hair: { style: ["short", "buzz", "slick"][v % 3], col: ["#3a2a22", "#1a1614", "#4a3020"][v % 3] }, top: "tux", topCol: "#1d1b22", shirtCol: "#ffffff", bowtie: "#1d1b22", pants: "#1d1b22", shoes: "#141218", beard: v === 1 ? "moustache" : null, beardCol: "#1a1614" }),
  cheer: (v = 0) => ({ build: "woman", skin: [SKINS.light, SKINS.brown, SKINS.tan][v % 3], hair: { style: "ponytail", col: ["#e0b860", "#1e1614", "#7a3a1e"][v % 3] }, top: "cheer", topCol: "#8a1f2c", shirtCol: "#f2c13a", skirt: "#8a1f2c", pants: null, shoes: "#ffffff", lipstick: true }),
  swat: (v = 0) => ({ build: "big", skin: [SKINS.light, SKINS.brown, SKINS.olive, SKINS.dark][v % 4], jaw: "square", hair: { style: "none" }, hat: "helmet", hatCol: "#1c2028", top: "swat", topCol: "#26303e", pants: "#26303e", shoes: "#111114", brows: "heavy", eyes: "narrow", beard: v % 3 === 1 ? "moustache" : null, beardCol: "#2a1d18" }),
  marshal: (v = 0) => ({ build: v % 2 ? "big" : "normal", skin: [SKINS.olive, SKINS.light, SKINS.brown][v % 3], hair: { style: ["short", "buzz", "slick"][v % 3], col: ["#2a1f1c", "#4a3020", "#151214"][v % 3] }, top: "wind", topCol: "#1f2c4a", shirtCol: "#d8dce6", pants: "#3a3d48", shoes: "#1d1a1e", jaw: "square" }),
  phoneAg: (v = 0) => ({ build: v % 2 ? "woman" : "normal", skin: [SKINS.light, SKINS.brown, SKINS.tan, SKINS.olive][v % 4], hair: { style: v % 2 ? ["long", "bob"][v % 4 > 1 ? 1 : 0] : ["short", "slick"][v % 4 > 1 ? 1 : 0], col: ["#3a2418", "#1a1614", "#7a3a1e", "#c9a05a"][v % 4] }, top: v % 2 ? "blouse" : "shirt", topCol: ["#eef0f2", "#5a8ab5", "#e9dcc0", "#a8c49a"][v % 4], tie: v % 2 ? null : "#3a4a7a", pants: "#3a3d48", skirt: v % 2 ? "#3a3d48" : null, shoes: "#2a1e18", headset: true }),
  lawyer: { build: "slim", skin: SKINS.pale, jaw: "long", hair: { style: "slick", col: "#2a2226" }, top: "suit", topCol: "#3a3f4a", shirtCol: "#ffffff", tie: "#8a1f2c", pants: "#3a3f4a", shoes: "#141218", glasses: true, nose: "hook" },
  guest: (v = 0) => thug({ build: ["big", "normal", "big", "normal", "big"][v % 5], skin: [SKINS.tan, SKINS.dark, SKINS.light, SKINS.olive, SKINS.brown][v % 5], hair: { style: ["buzz", "none", "short", "slick", "mohawk"][v % 5], col: ["#2a1f1c", "#151214", "#5a3a22", "#1c1716", "#151214"][v % 5] }, hat: [null, "beanie", null, null, null][v % 5], hatCol: "#5a2a2a", top: ["leather", "hoodie", "track", "leather", "tank"][v % 5], topCol: ["#3a2a22", "#2a3a4a", "#5a1f2a", "#1e1b20", "#e9e5dc"][v % 5], shirtCol: "#c9c3b8", pants: ["#2c3442", "#25262c", "#5a1f2a", "#3b2f2a", "#2a2a3a"][v % 5], shoes: ["#141218", "#e9e5dc", "#e9e5dc", "#141218", "#141218"][v % 5], beard: [null, "goatee", "full", "moustache", null][v % 5], beardCol: "#1d1614", scar: v % 2 === 0, tattoo: ["neck", "hand", null, "neck", "arms"][v % 5], sunglasses: v === 3, chain: v % 2 === 1 }),
};

// arm poses: [elbow dx, dy, hand dx, dy] in design units from the shoulder; dx mirrored per side (+ = outward)
export const A2 = {
  down: [22, 112, 26, 214], hip: [62, 92, 22, 170], point: [70, -10, 150, -40], up: [30, -100, 40, -210], wave: [70, -40, 90, -170],
  phone: [76, 20, 26, -118], hold: [30, 110, -40, 160], present: [60, 90, 120, 120], explain: [50, 110, 80, 150], shrug: [70, 60, 110, 10],
  fist: [60, 60, 40, -60], cross: [40, 110, -90, 120], cuffed: [26, 120, -40, 200], letter: [36, 112, -30, 130], stop: [70, 20, 110, -60],
  chin: [50, 110, -10, 20], head: [80, -40, 30, -150], mic: [40, 110, -10, 40], pom: [60, -60, 100, -180], pomLow: [70, 60, 120, 130],
  clap: [40, 110, -50, 100], cheer: [40, -90, 70, -200], carry: [20, 120, 30, 220], back: [-10, 120, -40, 200],
};
export const mixA = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);

const PROPS = {
  letter: (p, h, s) => { const [x, y] = h; p.poly([[x - 34, y - 52], [x + 34, y - 52], [x + 34, y + 2], [x - 34, y + 2]], "#fbf6e8", 4); p.stroke([[x - 34, y - 52], [x, y - 24], [x + 34, y - 52]], 3); p.poly([[x - 6, y - 30], [x + 6, y - 30], [x + 6, y - 20], [x - 6, y - 20]], "#c2453c", 0); },
  tickets: (p, h) => { const [x, y] = h; for (const [dx, r] of [[-12, -12], [10, 10]]) { const c = Math.cos(rad(r)), s = Math.sin(rad(r)), P = (a, b) => [x + dx + a * c - b * s, y - 30 + a * s + b * c]; p.poly([P(-30, -16), P(30, -16), P(30, 16), P(-30, 16)], "#f2c13a", 3.5); p.stroke([P(14, -16), P(14, 16)], 2.5, "#8a1f2c"); } },
  phone: (p, h) => { const [x, y] = h; p.poly([[x - 8, y - 46], [x + 10, y - 46], [x + 14, y + 22], [x - 4, y + 22]], "#2a2a30", 3); p.ell(x - 2, y - 50, 14, 10, "#2a2a30", 3); p.ell(x + 6, y + 26, 14, 10, "#2a2a30", 3); },
  clipboard: (p, h) => { const [x, y] = h; p.poly([[x - 30, y - 70], [x + 30, y - 70], [x + 30, y + 10], [x - 30, y + 10]], "#a8784a", 4); p.poly([[x - 24, y - 62], [x + 24, y - 62], [x + 24, y + 4], [x - 24, y + 4]], "#fbf6e8", 2); for (let i = 0; i < 4; i++) p.stroke([[x - 16, y - 46 + i * 12], [x + 16, y - 46 + i * 12]], 2.5, "#8a90a0"); p.poly([[x - 10, y - 76], [x + 10, y - 76], [x + 10, y - 66], [x - 10, y - 66]], "#9aa0a8", 2.5); },
  mic: (p, h) => { const [x, y] = h; p.band([[x, y + 10], [x + 6, y - 50]], "#2a2a30", 10, 3, "round"); p.ell(x + 7, y - 62, 15, 17, "#8d949c", 3.5); for (let i = -1; i <= 1; i++) p.stroke([[x - 4, y - 62 + i * 7], [x + 18, y - 62 + i * 7]], 1.5, "#5a6068"); },
  pom: (p, h, col = "#f2c13a") => { const [x, y] = h; for (let i = 0; i < 14; i++) { const a = (i / 14) * 6.283; p.ell(x + Math.cos(a) * 24, y - 8 + Math.sin(a) * 22, 16, 13, i % 2 ? col : shade(col, 0.85), 2.5); } p.ell(x, y - 8, 22, 20, col, 0); },
  briefcase: (p, h) => { const [x, y] = h; p.arc(x, y + 6, 12, 9, 180, 360, 5); p.poly([[x - 42, y + 10], [x + 42, y + 10], [x + 42, y + 70], [x - 42, y + 70]], "#5a3420", 4); p.stroke([[x - 42, y + 32], [x + 42, y + 32]], 3, "#3a2014"); p.dot(x, y + 32, 5, "#e2b64a"); },
  folder: (p, h) => { const [x, y] = h; p.poly([[x - 38, y - 60], [x + 38, y - 60], [x + 38, y + 4], [x - 38, y + 4]], "#d8b86a", 4); p.poly([[x - 38, y - 60], [x - 10, y - 60], [x - 4, y - 70], [x - 38, y - 70]], "#d8b86a", 3); p.poly([[x - 22, y - 44], [x + 22, y - 44], [x + 22, y - 16], [x - 22, y - 16]], "#ffffff", 2); },
  cash: (p, h) => { const [x, y] = h; for (let i = 0; i < 4; i++) { p.poly([[x - 44, y - 30 - i * 12], [x + 44, y - 30 - i * 12], [x + 44, y + 8 - i * 12], [x - 44, y + 8 - i * 12]], i % 2 ? "#8fc77a" : "#7ab866", 3.5); } p.ell(x, y - 47, 14, 12, "#5a9a4a", 3); p.poly([[x - 6, y - 70], [x + 6, y - 70], [x + 6, y - 20], [x - 6, y - 20]], "#e8d8a0", 2); },
  paper: (p, h) => { const [x, y] = h; p.poly([[x - 70, y - 120], [x + 60, y - 112], [x + 56, y + 20], [x - 74, y + 12]], "#efece2", 4.5); p.poly([[x - 60, y - 104], [x + 48, y - 98], [x + 47, y - 78], [x - 61, y - 84]], "#2a2a30", 0); for (let i = 0; i < 6; i++) p.stroke([[x - 60, y - 60 + i * 13], [x + (i % 2 ? 20 : 44), y - 56 + i * 13]], 3.5, "#9a9a9a"); p.stroke([[x - 4, y - 116], [x - 8, y + 16]], 2.5, "#b8b4a8"); },
  cola: (p, h) => { const [x, y] = h; p.poly([[x - 5, y - 74], [x + 5, y - 74], [x + 6, y - 50], [x + 14, y - 30], [x + 14, y + 14], [x - 14, y + 14], [x - 14, y - 30], [x - 6, y - 50]], "#6a2a1a", 3.5); p.poly([[x - 14, y - 22], [x + 14, y - 22], [x + 14, y - 4], [x - 14, y - 4]], "#c2302a", 2.5); p.stroke([[x - 8, y - 13], [x + 8, y - 13]], 3, "#ffffff"); p.poly([[x - 6, y - 80], [x + 6, y - 80], [x + 6, y - 74], [x - 6, y - 74]], "#c9c3b8", 2.5); },
  coffee: (p, h) => { const [x, y] = h; p.poly([[x - 16, y - 40], [x + 16, y - 40], [x + 12, y + 2], [x - 12, y + 2]], "#ffffff", 3.5); p.ell(x, y - 40, 16, 5, "#5a3420", 3); p.arc(x + 18, y - 22, 9, 11, -80, 80, 4); },
  cuffs: (p, h) => { const [x, y] = h; p.ell(x - 14, y + 2, 16, 12, null, 6); p.ell(x - 14, y + 2, 16, 12, null, 3, 0, 360); p.ell(x + 14, y + 2, 16, 12, null, 6); p.stroke([[x - 2, y + 2], [x + 2, y + 2]], 5, "#b8c0c8"); },
  sign: (p, h, text = "") => { const [x, y] = h; p.band([[x, y + 10], [x, y - 120]], "#8a5a34", 10, 3); p.poly([[x - 70, y - 200], [x + 70, y - 200], [x + 70, y - 110], [x - 70, y - 110]], "#ffffff", 5); p.g.fillStyle = "#b5302a"; p.g.font = "bold 34px 'DejaVu Sans', sans-serif"; p.g.textAlign = "center"; p.g.textBaseline = "middle"; p.g.fillText(text, x, y - 155); },
};

/** person2(c) -> [key, draw]. c: look preset fields + {expr, talk(0..3), armL, armR, frontL, frontR, propL, propR, propArg, legs:"stand"|"walk"|"sit"|"run",
 *  phase, blink, look, facing(-1..1), tilt, headTilt, tag (name-tag colour), cuffed, sweat, seed} */
export const person2 = (c) => {
  const r = (v) => (v === undefined || v === null ? "" : Array.isArray(v) ? v.map((x) => Math.round(x)).join(",") : typeof v === "number" ? Math.round(v * 20) / 20 : typeof v === "object" ? JSON.stringify(v) : String(v));
  const key = ["P2", r(c), c.expr, r(c.talk), r(c.armL), r(c.armR), r(c.phase), r(c.blink), r(c.look), r(c.facing), r(c.tilt), r(c.headTilt)].join("|");
  return [key, (p) => drawPerson(p, c)];
};

const BUILDS = { normal: { S: 92, Wa: 78, hipY: 640, sh: 392, head: 1.3, legW: 48 }, big: { S: 112, Wa: 104, hipY: 640, sh: 396, head: 1.34, legW: 56 }, slim: { S: 84, Wa: 68, hipY: 640, sh: 390, head: 1.27, legW: 44 }, woman: { S: 80, Wa: 62, hipY: 650, sh: 410, head: 1.24, legW: 40 } };

const drawPerson = (p, c) => {
  const B = BUILDS[c.build || "normal"] || BUILDS.normal;
  const skin = toHex(typeof c.skin === "string" && SKINS[c.skin] ? SKINS[c.skin] : c.skin, SKINS.light);
  const facing = c.facing || 0, two = Math.PI * 2;
  const tilt = c.tilt || 0, sole = 975, cx = 300;
  const legs = c.legs || "stand", ph = c.phase || 0;
  const bob = legs === "walk" ? 8 * Math.abs(Math.sin(two * ph)) : legs === "run" ? 16 * Math.abs(Math.sin(two * ph)) : 0;
  const sitDrop = legs === "sit" ? 170 : 0;
  const hipY = B.hipY - bob + sitDrop, shY = B.sh - bob + sitDrop;
  const topC = toHex(c.topCol, "#888888"), pantsC = toHex(c.pants, "#333333"), shoeC = toHex(c.shoes, "#222222");
  const sleeveC = c.top === "tank" || c.top === "cheer" ? skin : c.top === "tux" && topC !== "#1d1b22" ? topC : c.top === "swat" ? "#26303e" : topC;
  // ---------- legs ----------
  p.rot = null;
  const legPts = (side, phase) => {
    const hx = cx + side * (B.Wa * 0.42);
    if (legs === "sit") { const k = [hx + side * 4 + 18 * facing, hipY + 6], a = [hx + side * 8 + 40 * facing, sole - 18]; return [[hx, hipY - 10], [L(hx, k[0], 0.5), hipY], k, a]; }
    const sw = legs === "walk" ? 0.35 : legs === "run" ? 0.75 : 0;
    const s = Math.sin(two * phase) * sw, up = Math.max(0, Math.cos(two * phase)) * (legs === "run" ? 70 : legs === "walk" ? 26 : 0);
    const ax = hx + s * 110 * (facing || 0.6) + side * 6, ay = sole - 16 - up;
    const kx = L(hx, ax, 0.5) + (up * 0.5) * (facing || 0.6), ky = L(hipY, ay, 0.5) - up * 0.15;
    return [[hx, hipY - 10], [kx, ky], [ax, ay]];
  };
  const shoe = (a, side) => {
    const f = facing || side * 0.25, x = a[0] + f * 22, y = a[1] + 10;
    p.ell(x, y, 34 + Math.abs(f) * 10, 17, shoeC, 5);
    p.ell(x + f * 8 - 6, y - 7, 12, 5, "rgba(255,255,255,0.35)", 0);
  };
  const legOrder = facing > 0 ? [-1, 1] : [1, -1];
  if (c.skirt && legs !== "sit") {
    for (const side of legOrder) { const P = legPts(side, ph + (side > 0 ? 0.5 : 0)); p.line(quad(P[0], P[1], P[2]), skin, B.legW * 0.62); shoe(P[2], side); }
  } else for (const side of legOrder) {
    const P = legPts(side, ph + (side > 0 ? 0.5 : 0));
    const pts = P.length === 4 ? [P[0], P[2], P[3]] : quad(P[0], P[1], P[2]);
    p.line(pts, side === legOrder[0] ? shade(pantsC, 0.86) : pantsC, B.legW);
    shoe(pts[pts.length - 1], side);
  }
  // ---------- upper body (tilts about the hips) ----------
  p.rot = tilt ? [rad(tilt), cx, hipY] : null;
  const S = B.S, Wa = B.Wa, tx = cx + facing * 6;
  const shoulder = (side) => [tx + side * (S - 14), shY + 18];
  const armPts = (side, A) => { const s0 = shoulder(side), dx = side; return [s0, [s0[0] + dx * A[0], s0[1] + A[1]], [s0[0] + dx * A[2], s0[1] + A[3]]]; };
  const normArm = (v) => (Array.isArray(v) && v.length === 4 && v.every(Number.isFinite) ? v : typeof v === "string" && A2[v] ? A2[v] : A2.down);
  const armL = c.cuffed ? A2.cuffed : normArm(c.armL), armR = c.cuffed ? A2.cuffed : normArm(c.armR);
  const arms = [{ side: -1, A: armL, front: c.cuffed || (c.frontL ?? true), prop: c.propL }, { side: 1, A: armR, front: c.cuffed || (c.frontR ?? true), prop: c.propR }];
  const armW = c.build === "big" ? 42 : c.build === "woman" ? 30 : 36;
  const hand = (h, side) => { p.ell(h[0], h[1], 19, 18, skin, 4.5); p.ell(h[0] - side * 13, h[1] - 8, 8, 10, skin, 4); if (c.tattoo === "hand") { p.stroke([[h[0] - 8, h[1] - 4], [h[0] + 8, h[1] + 4]], 2.5, "#3a4a7a"); p.stroke([[h[0] + 8, h[1] - 4], [h[0] - 8, h[1] + 4]], 2.5, "#3a4a7a"); } };
  const drawArm = (a) => {
    const P = armPts(a.side, a.A), pts = quad(P[0], P[1], P[2], 12);
    p.line(pts, sleeveC, armW);
    if (sleeveC === skin && (c.tattoo === "arms")) { const m = pts[4]; p.ell(m[0], m[1], 12, 9, null, 3); p.stroke([[m[0] - 8, m[1] + 12], [m[0] + 8, m[1] + 18]], 3, "#2f4a7a"); p.dot(m[0], m[1], 4, "#b5302a"); }
    if (c.top === "swat") { const m = pts[3]; p.ell(m[0], m[1], 15, 12, "#1c2028", 3); }
    if (c.top === "tux" || c.top === "suit" || c.top === "shirt" || c.top === "wind") { const h = pts[pts.length - 2]; p.ell(h[0], h[1], armW * 0.42, armW * 0.32, c.top === "shirt" ? topC : "#ffffff", 3); }
    hand(P[2], a.side);
    if (a.prop && PROPS[a.prop]) PROPS[a.prop](p, P[2], c.propArg);
  };
  for (const a of arms) if (!a.front) drawArm(a);
  // torso
  const top = shY, bot = hipY + 8;
  const torso = [[tx - S + 18, top], [tx + S - 18, top], [tx + S, top + 22], [tx + Wa + 4, bot - 70], [tx + Wa, bot], [tx - Wa, bot], [tx - Wa - 4, bot - 70], [tx - S, top + 22]];
  const tp = quad(torso[0], [tx, top - 14], torso[1], 8).concat(quad(torso[1], [tx + S + 2, top + 2], torso[2], 4).slice(1)).concat(quad(torso[2], [tx + S - 2, L(top, bot, 0.45)], torso[3], 6).slice(1)).concat([torso[4], torso[5]]).concat(quad(torso[6], [tx - S + 2, L(top, bot, 0.45)], torso[7], 6)).concat(quad(torso[7], [tx - S - 2, top + 2], torso[0], 4).slice(1));
  const tc = c.top === "swat" ? "#26303e" : topC;
  if (c.top === "hoodie") p.ell(tx, top + 2, S * 0.62, 30, shade(tc, 0.85), 5);
  p.gradFill(tp, tc, shade(tc, 0.72), rad(-130), 0.3);
  p.clip(tp, () => clothes(p, c, tx, top, bot, S, Wa, skin, tc));
  p.poly(tp, null, 6);
  const skirtC = c.skirt ? toHex(c.skirt, "#3a3d48") : null;
  if (skirtC) { const y0 = hipY - 6; p.poly([[tx - Wa - 4, y0], [tx + Wa + 4, y0], [tx + Wa + 30, y0 + (legs === "sit" ? 70 : 120)], [tx - Wa - 30, y0 + (legs === "sit" ? 70 : 120)]], skirtC, 5); if (c.top === "cheer") for (let i = -3; i <= 3; i++) p.stroke([[tx + i * 24, y0 + 8], [tx + i * 30, y0 + 112]], 3, shade(skirtC, 0.7)); }
  if (c.tag) { const tagC = toHex(c.tag, "#f2c13a"); p.poly([[tx + 26, top + 70], [tx + 74, top + 70], [tx + 74, top + 104], [tx + 26, top + 104]], tagC, 3.5); p.stroke([[tx + 34, top + 86], [tx + 66, top + 86]], 3, "rgba(0,0,0,0.45)"); }
  // neck + head
  const neckTop = top - 20, hc = [tx + facing * 8, neckTop - 84 * B.head];
  p.poly([[tx - 22, top + 6], [tx + 22, top + 6], [tx + 20, neckTop - 10], [tx - 20, neckTop - 10]], shade(skin, 0.86), 4.5);
  if (c.top === "leather" || c.top === "wind" || c.top === "track") { for (const s of [-1, 1]) p.poly([[tx + s * 20, top + 4], [tx + s * 60, top + 4], [tx + s * 46, top + 46], [tx + s * 8, top + 20]], shade(tc, 0.85), 4); }
  if (c.chain) p.arc(tx, top + 10, 34, 34, 20, 160, 5, "#e6c34a");
  if (c.tattoo === "neck") { p.stroke([[tx - 14, top - 14], [tx - 4, top - 4], [tx - 14, top + 4]], 3, "#2f4a7a"); p.dot(tx + 10, top - 8, 4, "#2f4a7a"); }
  for (const a of arms) if (a.front) drawArm(a);
  if (c.cuffed) { const h = armPts(1, A2.cuffed)[2], h2 = armPts(-1, A2.cuffed)[2]; PROPS.cuffs(p, [(h[0] + h2[0]) / 2, (h[1] + h2[1]) / 2 + 4]); }
  p.rot = tilt || c.headTilt ? [rad(tilt + (c.headTilt || 0)), cx, hipY] : null;
  drawHead(p, c, hc[0], hc[1], B.head, skin, facing);
  p.rot = null;
};

const clothes = (p, c, tx, top, bot, S, Wa, skin, tc) => {
  const H = bot - top;
  switch (c.top) {
    case "suit": case "tux": {
      const sc = c.shirtCol || "#fff";
      p.poly([[tx - 34, top - 4], [tx + 34, top - 4], [tx, top + H * 0.5]], sc, 3);
      for (const s of [-1, 1]) p.poly([[tx + s * 34, top - 4], [tx + s * 8, top + H * 0.52], [tx + s * 54, top + H * 0.3], [tx + s * 44, top + 26]], shade(tc, c.top === "tux" ? 0.6 : 0.8), 3.5);
      if (c.tie) { const tieC = toHex(c.tie, "#2f3f6a"); p.poly([[tx - 8, top + 10], [tx + 8, top + 10], [tx + 12, top + H * 0.44], [tx, top + H * 0.52], [tx - 12, top + H * 0.44]], tieC, 3); }
      if (c.bowtie) { const bowC = toHex(c.bowtie, "#b5302a"); const y = top + 14; p.poly([[tx, y], [tx - 26, y - 13], [tx - 26, y + 13]], bowC, 3); p.poly([[tx, y], [tx + 26, y - 13], [tx + 26, y + 13]], bowC, 3); p.ell(tx, y, 7, 7, shade(bowC, 0.8), 2.5); }
      for (let i = 0; i < 2; i++) p.dot(tx + 4, top + H * (0.62 + i * 0.16), 6, shade(tc, 0.5));
      if (c.top === "tux" && tc !== "#1d1b22") p.poly([[tx - 64, top + H * 0.3], [tx - 40, top + H * 0.3], [tx - 40, top + H * 0.36], [tx - 64, top + H * 0.36]], "#ffffff", 2);
      break;
    }
    case "shirt": {
      p.stroke([[tx, top + 30], [tx, bot]], 3, shade(tc, 0.8));
      for (let i = 0; i < 4; i++) p.dot(tx + 6, top + 50 + i * 55, 4.5, shade(tc, 0.7));
      if (c.tie) { const tieC = toHex(c.tie, "#2f3f6a"); p.poly([[tx - 9, top + 8], [tx + 9, top + 8], [tx + 14, top + H * 0.55], [tx + 2, top + H * 0.64], [tx - 10, top + H * 0.55]], tieC, 3); }
      for (const s of [-1, 1]) p.poly([[tx + s * 8, top - 6], [tx + s * 40, top - 6], [tx + s * 30, top + 26]], shade(tc, 0.9), 3);
      if (c.holster) for (const s of [-1, 1]) { p.band([[tx + s * (S - 30), top + 4], [tx + s * (Wa - 18), top + H * 0.62]], "#5a3420", 11, 2.5); }
      if (c.holster) p.poly([[tx + Wa - 44, top + H * 0.5], [tx + Wa - 6, top + H * 0.5], [tx + Wa - 10, top + H * 0.8], [tx + Wa - 40, top + H * 0.8]], "#4a2a18", 3);
      p.stroke([[tx - Wa, bot - 30], [tx + Wa, bot - 30]], 16, "#3a2a22"); p.poly([[tx - 14, bot - 40], [tx + 14, bot - 40], [tx + 14, bot - 20], [tx - 14, bot - 20]], "#c9a75a", 2.5);
      break;
    }
    case "sweater": {
      p.poly([[tx - 30, top - 4], [tx + 30, top - 4], [tx, top + 52]], toHex(c.shirtCol, "#ffffff"), 3);
      if (c.tie) p.poly([[tx - 7, top + 6], [tx + 7, top + 6], [tx + 6, top + 50], [tx - 6, top + 50]], toHex(c.tie, "#2f3f6a"), 2.5);
      for (let y = top + 70; y < bot; y += 22) p.stroke([[tx - Wa - 10, y], [tx + Wa + 10, y + 4]], 2, shade(tc, 0.88));
      p.stroke([[tx - Wa, bot - 14], [tx + Wa, bot - 14]], 14, shade(tc, 0.8));
      break;
    }
    case "leather": {
      p.poly([[tx - 26, top - 4], [tx + 26, top - 4], [tx + 18, top + H * 0.55], [tx - 18, top + H * 0.55]], c.shirtCol || "#7a1f24", 3);
      p.stroke([[tx + 22, top + 30], [tx + 18, bot]], 4, "#b8c0c8");
      for (const s of [-1, 1]) p.stroke([[tx + s * 70, top + H * 0.55], [tx + s * 30, top + H * 0.62]], 4, "#b8c0c8");
      p.stroke([[tx - S + 10, top + 30], [tx - S + 40, top + 60]], 6, "rgba(255,255,255,0.22)");
      break;
    }
    case "hoodie": {
      p.poly([[tx - 56, bot - 110], [tx + 56, bot - 110], [tx + 70, bot - 30], [tx - 70, bot - 30]], shade(tc, 0.88), 4);
      for (const s of [-1, 1]) { p.stroke([[tx + s * 16, top + 10], [tx + s * 20, top + 80]], 4, "#e9e5dc"); p.dot(tx + s * 20, top + 84, 5, "#e9e5dc"); }
      p.stroke([[tx - Wa, bot - 12], [tx + Wa, bot - 12]], 14, shade(tc, 0.8));
      break;
    }
    case "track": {
      p.stroke([[tx, top + 20], [tx, bot]], 4, "#d8dce6");
      for (const s of [-1, 1]) p.stroke([[tx + s * (S - 6), top + 20], [tx + s * (Wa + 2), bot]], 9, "#e9e5dc");
      break;
    }
    case "tank": {
      p.ell(tx, top - 6, 36, 52, skin, 3.5);
      p.poly([[tx - S - 30, top - 30], [tx - 58, top - 30], [tx - 56, top + 80], [tx - S - 30, top + 80]], skin, 0);
      p.poly([[tx + 58, top - 30], [tx + S + 30, top - 30], [tx + S + 30, top + 80], [tx + 56, top + 80]], skin, 0);
      p.stroke([[tx - 56, top - 10], [tx - 54, top + 78]], 4); p.stroke([[tx + 56, top - 10], [tx + 54, top + 78]], 4);
      if (c.tattoo === "arms") { p.ell(tx - 30, top + 30, 16, 12, null, 3); p.dot(tx - 30, top + 30, 5, "#b5302a"); }
      break;
    }
    case "blouse": {
      p.poly([[tx - 30, top - 6], [tx + 30, top - 6], [tx, top + 40]], skin, 3);
      for (const s of [-1, 1]) p.poly([[tx + s * 30, top - 6], [tx + s * 4, top + 40], [tx + s * 46, top + 30]], shade(tc, 0.85), 3);
      for (let i = 0; i < 3; i++) p.dot(tx, top + 70 + i * 50, 5, shade(tc, 0.6));
      p.stroke([[tx - Wa, bot - 20], [tx + Wa, bot - 20]], 10, "#2a1e22");
      break;
    }
    case "cheer": {
      const chC = toHex(c.shirtCol, "#f2c13a");
      p.poly([[tx - S - 10, top + H * 0.42], [tx + S + 10, top + H * 0.42], [tx + S + 10, bot + 10], [tx - S - 10, bot + 10]], skin, 3);
      p.poly([[tx - 26, top - 4], [tx, top + 40], [tx + 26, top - 4]], chC, 3);
      p.stroke([[tx - S, top + H * 0.38], [tx + S, top + H * 0.38]], 12, chC);
      p.g.fillStyle = chC; p.g.font = "bold 46px 'DejaVu Sans', sans-serif"; p.g.textAlign = "center"; p.g.textBaseline = "middle"; p.g.fillText("W", tx, top + H * 0.2);
      break;
    }
    case "swat": {
      p.poly([[tx - S + 6, top + 26], [tx + S - 6, top + 26], [tx + Wa + 6, bot - 20], [tx - Wa - 6, bot - 20]], "#16191f", 4);
      for (let i = -1; i <= 1; i++) p.poly([[tx + i * 46 - 18, bot - 96], [tx + i * 46 + 18, bot - 96], [tx + i * 46 + 18, bot - 44], [tx + i * 46 - 18, bot - 44]], "#2a3038", 3);
      p.g.fillStyle = "#e9e5dc"; p.g.font = "bold 40px 'DejaVu Sans', sans-serif"; p.g.textAlign = "center"; p.g.textBaseline = "middle"; p.g.fillText("POLICE", tx, top + 74);
      break;
    }
    case "wind": {
      p.stroke([[tx + 4, top + 20], [tx + 2, bot]], 4, "#b8c0c8");
      p.g.fillStyle = "#f2c13a"; p.g.font = "bold 28px 'DejaVu Sans', sans-serif"; p.g.textAlign = "center"; p.g.textBaseline = "middle"; p.g.fillText("U.S. MARSHAL", tx - 4, top + 80);
      p.stroke([[tx - Wa, bot - 12], [tx + Wa, bot - 12]], 14, shade(tc, 0.8));
      break;
    }
  }
};

// --------------------------------------------------------------------------------------------------- heads
const FX = {
  neutral: { br: [0, 0], m: "line", e: "open" }, smile: { br: [-3, -3], m: "smile", e: "open" }, grin: { br: [-5, -5], m: "grin", e: "open" },
  laugh: { br: [-6, -6], m: "laugh", e: "happy" }, happy: { br: [-4, -4], m: "grin", e: "happy" }, angry: { br: [10, -6], m: "frown", e: "open" },
  mean: { br: [9, -4], m: "smirk", e: "open" }, sly: { br: [6, -6], m: "smirk", e: "half" }, shock: { br: [-14, -12], m: "O", e: "wide" },
  worried: { br: [-9, 6], m: "wave", e: "open" }, sad: { br: [-8, 8], m: "frown", e: "half" }, wow: { br: [-12, -10], m: "o", e: "wide" },
  stern: { br: [7, -2], m: "frown", e: "open" }, tired: { br: [0, 4], m: "line", e: "half" }, smug: { br: [-2, -6], m: "smirk", e: "half" },
  greedy: { br: [-8, -8], m: "grin", e: "wide" }, dizzy: { br: [-6, 4], m: "wave", e: "spiral" },
};

const drawHead = (p, c, hx, hy, k, skin, facing) => {
  const a = 76 * k, b = 90 * k, jaw = c.jaw || "normal", F = FX[c.expr || "neutral"] || FX.neutral;
  const fx = facing * a * 0.2, look = (c.look || 0) + facing * 0.4;
  const hp = jaw === "square" ? sq(hx, hy, a * 1.04, b, 2.3, 3.4, 64, 0.08) : jaw === "long" ? sq(hx, hy, a * 0.92, b * 1.06, 2.2, 2.4, 64, 0.22) : jaw === "round" ? sq(hx, hy, a * 1.02, b * 0.97, 2.2, 2.2) : sq(hx, hy, a, b, 2.2, 2.7, 64, 0.12);
  const hair = typeof c.hair === "string"
    ? { style: c.hair, col: "#3a2a22" }
    : { style: c.hair?.style || "short", col: toHex(c.hair?.col, "#3a2a22") };
  // hair behind the head (long / ponytail / bob)
  if (hair.style === "long") p.poly([[hx - a * 1.12, hy - b * 0.3], [hx + a * 1.12, hy - b * 0.3], [hx + a * 1.2, hy + b * 1.25], [hx - a * 1.2, hy + b * 1.25]].map((q, i) => q), hair.col, 5);
  if (hair.style === "bob") p.ell(hx, hy + b * 0.1, a * 1.18, b * 1.0, hair.col, 5);
  if (hair.style === "ponytail") { p.ell(hx - facing * a * 0.9 + a * 0.6, hy - b * 0.6, a * 0.42, b * 0.75, hair.col, 5, 0, 360); }
  // ears
  const earCol = c.hat === "balaclava" ? toHex(c.hatCol, "#1c1c22") : shade(skin, 0.95);
  for (const s of [-1, 1]) { const ex = hx + s * a * (0.98 - 0.2 * s * facing) + fx * 0.3; p.ell(ex, hy + b * 0.08, a * 0.2, b * 0.22, earCol, 4.5); p.arc(ex, hy + b * 0.08, a * 0.09, b * 0.11, s > 0 ? -70 : 110, s > 0 ? 70 : 250, 3, shade(skin, 0.75)); if (c.earring && s === 1) p.ell(ex + s * 4, hy + b * 0.3, 6, 6, null, 3.5, 0, 360); }
  p.shadedFill(hp, skin, shade(skin, 0.88), rad(-120), a, 0.4);
  p.poly(hp, null, 6);
  const masked = c.hat === "balaclava", mk = toHex(c.hatCol, "#1c1c22");
  if (masked) {
    p.shadedFill(hp, mk, shade(mk, 0.75), rad(-120), a, 0.4); p.poly(hp, null, 6);
    for (let i = -3; i <= 3; i++) p.stroke([[hx + i * a * 0.28, hy - b * 0.95], [hx + i * a * 0.3, hy + b * 0.95]], 2, "rgba(255,255,255,0.07)");
    const ey0 = hy - b * 0.04, fx0 = facing * a * 0.2;
    p.poly(sq(hx + fx0, ey0 - b * 0.08, a * 0.78, b * 0.3, 2.6, 2.6, 40), skin, 4.5);
    p.ell(hx + fx0 * 1.3, hy + b * 0.58, a * 0.3, b * 0.17, skin, 4.5);
  }
  // stubble / beard
  if (!masked && (c.stubble || c.beard === "full")) p.clip(hp, () => { p.ell(hx + fx, hy + b * 0.78, a * 1.1, b * 0.62, c.beard === "full" ? c.beardCol : "rgba(40,30,34,0.20)", 0); if (c.beard !== "full") for (let i = 0; i < 30; i++) p.dot(hx + fx + (((i * 37) % 100) / 100 - 0.5) * a * 1.4, hy + b * (0.35 + (((i * 53) % 100) / 100) * 0.55), 1.8, "rgba(30,20,24,0.45)"); });
  if (c.beard === "full") p.poly(sq(hx + fx, hy + b * 0.62, a * 0.72, b * 0.55, 2, 2.2, 40).filter(([x, y]) => y > hy + b * 0.45), null, 0);
  if (c.beard === "goatee") { p.poly([[hx + fx - a * 0.2, hy + b * 0.72], [hx + fx + a * 0.2, hy + b * 0.72], [hx + fx + a * 0.12, hy + b * 1.02], [hx + fx - a * 0.12, hy + b * 1.02]], c.beardCol, 3); }
  // eyes
  const ey = hy - b * 0.04, ex = a * 0.4, lid = c.blink || 0;
  for (const s of [-1, 1]) {
    const x = hx + fx + s * ex * (1 - 0.15 * s * facing), rx = a * 0.17, ry = b * (F.e === "wide" ? 0.2 : 0.17);
    if (c.sunglasses) continue;
    if (lid >= 1 || F.e === "happy") { p.arc(x, ey + (F.e === "happy" ? 6 : 0), rx, ry * 0.6, F.e === "happy" ? 200 : 20, F.e === "happy" ? 340 : 160, 5); continue; }
    if (F.e === "spiral") { const sp = []; for (let t = 1; t < 16; t++) sp.push([x + Math.cos(t * 0.9) * t * 1.1, ey + Math.sin(t * 0.9) * t * 1.1]); p.stroke(sp, 3.5); continue; }
    p.ell(x, ey, rx, ry, WHITE, 4);
    const pr = a * (F.e === "wide" ? 0.075 : 0.085);
    p.dot(x + look * rx * 0.45, ey + ry * 0.12, pr, INK); p.dot(x + look * rx * 0.45 - pr * 0.35, ey - ry * 0.12, pr * 0.32, "#ffffff");
    const narrow = (c.eyes === "narrow" ? 0.42 : 0) + (F.e === "half" ? 0.45 : 0) + lid * 0.5;
    if (narrow > 0) p.clip(ellP(x, ey, rx + 1, ry + 1), () => p.poly([[x - rx - 4, ey - ry - 4], [x + rx + 4, ey - ry - 4], [x + rx + 4, ey - ry + 2 * ry * Math.min(0.9, narrow) + s * (c.eyes === "narrow" ? -4 : 0)], [x - rx - 4, ey - ry + 2 * ry * Math.min(0.9, narrow) - s * (c.eyes === "narrow" ? -4 : 0)]], shade(skin, 0.9), 0));
    if (narrow > 0) p.stroke([[x - rx, ey - ry + 2 * ry * Math.min(0.9, narrow) + s * (c.eyes === "narrow" ? 4 : 0)], [x + rx, ey - ry + 2 * ry * Math.min(0.9, narrow) - s * (c.eyes === "narrow" ? 4 : 0)]], 4.5);
    if (c.lipstick) p.stroke([[x + s * rx * 0.6, ey - ry * 0.7], [x + s * rx * 1.2, ey - ry * 1.2]], 3);
  }
  if (c.sunglasses) { for (const s of [-1, 1]) { const x = hx + fx + s * ex; p.poly([[x - a * 0.26, ey - b * 0.14], [x + a * 0.26, ey - b * 0.14], [x + a * 0.22, ey + b * 0.14], [x - a * 0.22, ey + b * 0.14]], "#16161c", 4); p.stroke([[x - a * 0.14, ey - b * 0.06], [x - a * 0.02, ey - b * 0.1]], 3, "rgba(255,255,255,0.5)"); } p.stroke([[hx + fx - ex + a * 0.26, ey - b * 0.08], [hx + fx + ex - a * 0.26, ey - b * 0.08]], 4); }
  if (c.glasses) { for (const s of [-1, 1]) p.ell(hx + fx + s * ex, ey, a * 0.25, b * 0.22, null, 4); p.stroke([[hx + fx - ex + a * 0.25, ey], [hx + fx + ex - a * 0.25, ey]], 4); }
  // brows
  const by = ey - b * 0.3, bw = c.brows === "heavy" ? 11 : 7, bcol = c.browCol || (c.hair && c.hair.style !== "none" ? c.hair.col : "#2a1f1c");
  for (const s of [-1, 1]) {
    const x = hx + fx + s * ex, [dI, dO] = F.br, k2 = c.eyes === "narrow" && dI >= 0 ? 4 : 0;
    const A = [x - s * a * 0.2, by + (dI + k2) * k], Bq = [x + s * a * 0.22, by + dO * k - 4];
    p.poly([[A[0], A[1] - bw / 2], [Bq[0], Bq[1] - bw / 3], [Bq[0], Bq[1] + bw / 3], [A[0], A[1] + bw / 2]], bcol, 2.5);
  }
  // scar across the left brow/cheek
  if (c.scar && !masked) { const x = hx + fx - ex * 1.05; p.stroke([[x - 14, ey - b * 0.42], [x + 10, ey + b * 0.3]], 5, "#d88a8a"); for (let i = 0; i < 3; i++) { const t = 0.25 + i * 0.25, mx = L(x - 14, x + 10, t), my = L(ey - b * 0.42, ey + b * 0.3, t); p.stroke([[mx - 7, my + 2], [mx + 7, my - 2]], 2.5, "#b86a6a"); } }
  // nose
  const nx = hx + fx * 1.5, ny = hy + b * 0.26, nr = c.nose === "big" ? 1.35 : c.nose === "hook" ? 1.15 : 1;
  if (!masked) p.ell(nx, ny, a * 0.13 * nr, b * 0.1 * nr, shade(skin, 0.93), 0);
  p.arc(nx + (facing >= 0 ? 1 : -1) * a * 0.04, ny, a * 0.13 * nr, b * 0.1 * nr, facing >= 0 ? -40 : 140, facing >= 0 ? 140 : 320, 4);
  // mouth: talk level overrides
  const mx = hx + fx * 1.3, my = hy + b * 0.56, t = c.talk || 0;
  if (c.beard === "moustache" && !masked) { for (const s of [-1, 1]) p.poly([[mx, my - b * 0.13], [mx + s * a * 0.36, my - b * 0.08], [mx + s * a * 0.4, my + b * 0.02], [mx, my - b * 0.04]], c.beardCol, 2.5); }
  const lipC = c.lipstick ? "#b5302a" : INK;
  if (t > 0) {
    const w = a * (0.22 + 0.05 * t), h = b * (0.06 + 0.07 * t);
    p.ell(mx, my + h * 0.3, w, h, MOUTH, 4.5);
    if (t >= 2) p.clip(ellP(mx, my + h * 0.3, w, h), () => p.ell(mx, my - h * 0.75, w, h * 0.55, TEETH, 0));
    if (t >= 2) p.clip(ellP(mx, my + h * 0.3, w, h), () => p.ell(mx, my + h * 1.1, w * 0.6, h * 0.55, TONGUE, 0));
    if (c.lipstick) p.ell(mx, my + h * 0.3, w, h, null, 4, 0, 360);
  } else switch (F.m) {
    case "line": p.stroke([[mx - a * 0.2, my], [mx + a * 0.2, my - 1]], 4.5, lipC); break;
    case "smile": p.arc(mx, my - b * 0.07, a * 0.26, b * 0.1, 20, 160, 4.5, lipC); break;
    case "smirk": p.stroke(quad([mx - a * 0.22, my + 2], [mx + a * 0.05, my + 6], [mx + a * 0.26, my - b * 0.08]), 4.5, lipC); break;
    case "frown": p.arc(mx, my + b * 0.09, a * 0.24, b * 0.08, 200, 340, 4.5, lipC); break;
    case "grin": { const w = a * 0.34, h = b * 0.16; p.ell(mx, my - 2, w, h, MOUTH, 4.5, 0, 180); p.clip(ellP(mx, my - 2, w, h, 0, 180).concat([[mx - w, my - 2]]), () => p.poly([[mx - w, my - 4], [mx + w, my - 4], [mx + w, my + h * 0.38], [mx - w, my + h * 0.38]], TEETH, 0)); p.ell(mx, my - 2, w, h, null, 4.5, 0, 180); p.stroke([[mx - w, my - 2], [mx + w, my - 2]], 4.5); break; }
    case "laugh": { const w = a * 0.36, h = b * 0.26; p.ell(mx, my - 4, w, h, MOUTH, 4.5, 0, 180); p.clip(ellP(mx, my - 4, w, h, 0, 180), () => p.ell(mx, my + h * 0.85, w * 0.55, h * 0.4, TONGUE, 0)); p.stroke([[mx - w, my - 4], [mx + w, my - 4]], 4.5); break; }
    case "O": p.ell(mx, my + 4, a * 0.16, b * 0.18, MOUTH, 4.5); break;
    case "o": p.ell(mx, my, a * 0.08, b * 0.08, MOUTH, 4); break;
    case "wave": { const s = []; for (let i = 0; i <= 12; i++) s.push([mx - a * 0.24 + i * a * 0.04, my + 3 * Math.sin(i * 1.4)]); p.stroke(s, 4, lipC); break; }
  }
  // hair / hats on top
  const crown = hy - b;
  const cap = (h0, col, ol = 5) => { const pts = sq(hx, hy - b * 0.04, a * 1.06, b * 1.04, 2.2, 2.2, 64).filter(([x, y]) => y < hy - b * h0); p.poly(pts, col, ol); return pts; };
  switch (c.hat) {
    case "beanie": { cap(0.32, c.hatCol); p.poly([[hx - a * 1.08, hy - b * 0.5], [hx + a * 1.08, hy - b * 0.5], [hx + a * 1.06, hy - b * 0.3], [hx - a * 1.06, hy - b * 0.3]], shade(c.hatCol, 0.8), 5); for (let i = -4; i <= 4; i++) p.stroke([[hx + i * a * 0.2, hy - b * 0.48], [hx + i * a * 0.2, hy - b * 0.33]], 2.5, shade(c.hatCol, 0.65)); break; }
    case "cap": { cap(0.42, c.hatCol); const s = facing >= 0 ? 1 : -1; p.poly([[hx - a * 0.7 + s * a * 0.3, hy - b * 0.44], [hx + a * 0.7 + s * a * 0.6, hy - b * 0.44], [hx + a * 0.5 + s * a * 0.7, hy - b * 0.3], [hx - a * 0.6 + s * a * 0.3, hy - b * 0.34]], shade(c.hatCol, 0.75), 5); p.dot(hx, crown + 6, 7, shade(c.hatCol, 0.6)); break; }
    case "balaclava": break;
    case "bowler": case "tophat": {
      const col = c.hatCol || "#1d1b22";
      if (hair.style !== "none") for (const s of [-1, 1]) p.poly([[hx + s * a * 0.98, hy - b * 0.5], [hx + s * a * 1.04, hy - b * 0.02], [hx + s * a * 0.9, hy - b * 0.08], [hx + s * a * 0.84, hy - b * 0.5]], hair.col, 4);
      if (c.hat === "bowler") { p.poly(ellP(hx, hy - b * 0.46, a * 0.9, b * 0.66, 180, 360, 40), col, 5); p.poly([[hx - a * 0.88, hy - b * 0.62], [hx + a * 0.88, hy - b * 0.62], [hx + a * 0.9, hy - b * 0.48], [hx - a * 0.9, hy - b * 0.48]], c.hatBand || "#7a2a2a", 3); }
      else { p.poly([[hx - a * 0.74, hy - b * 0.46], [hx + a * 0.74, hy - b * 0.46], [hx + a * 0.8, hy - b * 1.75], [hx - a * 0.8, hy - b * 1.75]], col, 5); p.poly([[hx - a * 0.74, hy - b * 0.7], [hx + a * 0.74, hy - b * 0.7], [hx + a * 0.75, hy - b * 0.86], [hx - a * 0.75, hy - b * 0.86]], c.hatBand || "#7a2a2a", 3); p.ell(hx, hy - b * 1.75, a * 0.8, b * 0.1, shade(col, 1.4), 4); }
      p.ell(hx, hy - b * 0.44, a * 1.32, b * 0.13, shade(col, 1.25), 5);
      p.stroke([[hx - a * 0.5, hy - b * (c.hat === "bowler" ? 0.95 : 1.5)], [hx - a * 0.2, hy - b * (c.hat === "bowler" ? 1.05 : 1.6)]], 5, "rgba(255,255,255,0.3)");
      break;
    }
    case "helmet": { const hcol = toHex(c.hatCol, "#1c2028"); const pts = sq(hx, hy - b * 0.08, a * 1.16, b * 1.1, 2.2, 2.2, 64).filter(([x, y]) => y < hy - b * 0.28); p.gradFill(pts, hcol, shade(hcol, 0.6), rad(-120), 0.3); p.poly(pts, null, 5); p.poly([[hx - a * 1.16, hy - b * 0.36], [hx + a * 1.16, hy - b * 0.36], [hx + a * 1.1, hy - b * 0.24], [hx - a * 1.1, hy - b * 0.24]], "#111318", 4); p.stroke([[hx - a * 0.5, crown + 30], [hx - a * 0.1, crown + 16]], 5, "rgba(255,255,255,0.25)"); for (const s of [-1, 1]) p.band([[hx + s * a * 0.95, hy - b * 0.25], [hx + s * a * 0.62, hy + b * 0.9]], "#16191f", 6, 2); break; }
    default:
      switch (hair.style) {
        case "short": { const pts = cap(0.4, hair.col); p.poly([[hx - a * 0.75, hy - b * 0.5], [hx + a * 0.3, hy - b * 0.62], [hx + a * 0.9, hy - b * 0.42], [hx + a * 0.9, hy - b * 0.7], [hx - a * 0.8, hy - b * 0.78]], hair.col, 0); for (const s of [-1, 1]) p.poly([[hx + s * a * 0.98, hy - b * 0.5], [hx + s * a * 1.04, hy - b * 0.04], [hx + s * a * 0.92, hy - b * 0.1], [hx + s * a * 0.86, hy - b * 0.5]], hair.col, 4); p.stroke([[hx + a * 0.2, crown + 20], [hx - a * 0.2, crown + 42]], 2.5, shade(hair.col, 0.7)); break; }
        case "buzz": { p.clip(hp, () => p.poly(sq(hx, hy - b * 0.02, a * 1.06, b * 1.04, 2.2, 2.2, 64).filter(([x, y]) => y < hy - b * 0.36), hair.col + "bb", 0)); for (let i = 0; i < 24; i++) p.dot(hx + (((i * 41) % 100) / 100 - 0.5) * a * 1.6, crown + 14 + ((i * 29) % 30), 2, "rgba(0,0,0,0.25)"); break; }
        case "slick": { const pts = cap(0.36, hair.col); p.stroke(quad([hx - a * 0.3, crown + 4], [hx - a * 0.2, hy - b * 0.6], [hx - a * 0.4, hy - b * 0.42]), 3, shade(hair.col, 1.4)); for (let i = 0; i < 4; i++) p.stroke(quad([hx - a * 0.1 + i * 18, crown + 8], [hx + a * 0.4 + i * 12, hy - b * 0.7], [hx + a * 0.7 + i * 8, hy - b * 0.42]), 2.5, shade(hair.col, 0.6)); break; }
        case "curly": { for (let i = 0; i < 13; i++) { const t = rad(195 + i * 12.5); p.ell(hx + Math.cos(t) * a * 0.92, hy - b * 0.1 + Math.sin(t) * b * 0.9, a * 0.26, b * 0.22, hair.col, 4); } p.ell(hx, crown + b * 0.3, a * 0.8, b * 0.32, hair.col, 0); break; }
        case "mohawk": { p.clip(hp, () => p.poly(sq(hx, hy, a * 1.06, b * 1.04, 2.2, 2.2, 64).filter(([x, y]) => y < hy - b * 0.3), "rgba(30,25,28,0.35)", 0)); for (let i = 0; i < 6; i++) { const x = hx - a * 0.25 + i * a * 0.1; p.poly([[x - 12, crown + 20], [x + 12, crown + 20], [x + 4, crown - 46 + Math.abs(i - 2.5) * 8]], hair.col, 4); } break; }
        case "long": case "bob": case "ponytail": { cap(0.38, hair.col); p.poly([[hx - a * 0.9, hy - b * 0.4], [hx - a * 0.1, hy - b * 0.72], [hx + a * 0.7, hy - b * 0.44], [hx + a * 0.6, hy - b * 0.8], [hx - a * 0.8, hy - b * 0.8]], hair.col, 0); for (const s of [-1, 1]) if (hair.style !== "ponytail") p.poly([[hx + s * a * 0.96, hy - b * 0.5], [hx + s * a * 1.1, hy + b * (hair.style === "bob" ? 0.5 : 0.9)], [hx + s * a * 0.9, hy + b * (hair.style === "bob" ? 0.5 : 0.9)], [hx + s * a * 0.84, hy - b * 0.3]], hair.col, 4); if (hair.style === "ponytail") p.ell(hx + a * 0.4, crown + 8, 12, 10, "#c2453c", 3); break; }
        default: break;
      }
  }
  if (c.headset) { p.arc(hx, hy - b * 0.1, a * 1.08, b * 1.02, 190, 350, 7, "#2a2a30"); const s = 1; p.ell(hx + s * a * 1.02, hy + b * 0.05, 14, 22, "#2a2a30", 4); p.stroke(quad([hx + s * a * 1.0, hy + b * 0.25], [hx + a * 0.8, hy + b * 0.7], [mx + a * 0.3, my + 2]), 4, "#2a2a30"); p.dot(mx + a * 0.3, my + 2, 7, "#2a2a30"); }
  if (c.bags) for (const s of [-1, 1]) { p.arc(hx + fx + s * ex, ey + b * 0.16, a * 0.2, b * 0.07, 10, 170, 4, "rgba(110,70,120,0.7)"); p.arc(hx + fx + s * ex, ey + b * 0.24, a * 0.16, b * 0.05, 20, 160, 3, "rgba(110,70,120,0.45)"); }
  if (c.blush) for (const s of [-1, 1]) p.ell(hx + fx * 0.6 + s * a * 0.55, hy + b * 0.42, a * 0.24, b * 0.12, "rgba(235,80,90,0.55)", 0);
  if (c.sweat) for (const [dx, dy] of [[1.15, -0.45], [-1.2, -0.2]]) p.poly([[hx + dx * a, hy + dy * b - 16], [hx + dx * a + 9, hy + dy * b + 4], [hx + dx * a, hy + dy * b + 12], [hx + dx * a - 9, hy + dy * b + 4]], "#9fd8f5", 3);
};

// --------------------------------------------------------------------------------------------------- mascot
/** giant chicken costume (agent inside). dance 0..1 phase, wave */
export const chicken = (ph = 0, expr = "happy") => [`CH|${Math.round(ph * 16) % 16}|${expr}`, (p) => {
  const two = Math.PI * 2, sw = Math.sin(two * ph), bob = Math.abs(Math.sin(two * ph)) * 14, cx = 300, cy = 560 - bob;
  for (const s of [-1, 1]) { const fx = cx + s * 60, lift = s * sw > 0 ? 30 * s * sw : 0; p.line([[fx, cy + 230], [fx, 935 - lift]], "#f08a2c", 18); p.poly([[fx - 50, 960 - lift], [fx + 50, 960 - lift], [fx, 925 - lift]], "#f08a2c", 5); p.stroke([[fx - 30, 958 - lift], [fx - 20, 930 - lift]], 3); p.stroke([[fx + 30, 958 - lift], [fx + 20, 930 - lift]], 3); }
  for (const s of [-1, 1]) { const up = s > 0 ? 0.5 + 0.5 * sw : 0.5 - 0.5 * sw; const wx = cx + s * 170, wy = cy - 40 - up * 120; p.poly([[cx + s * 120, cy - 60], [wx + s * 50, wy - 20], [wx + s * 70, wy + 30], [wx + s * 40, wy + 50], [wx + s * 50, wy + 80], [cx + s * 130, cy + 60]], "#ffd23a", 6); }
  p.ell(cx, cy + 20, 170, 220, "#ffd23a", 7);
  p.ell(cx, cy + 70, 110, 150, "#fff3c8", 0);
  for (let i = 0; i < 6; i++) p.arc(cx - 60 + (i % 3) * 60, cy + 40 + Math.floor(i / 3) * 70, 22, 14, 20, 160, 3, "#e8c45a");
  const hy = cy - 230;
  p.ell(cx, hy, 120, 115, "#ffd23a", 7);
  for (let i = 0; i < 3; i++) p.ell(cx - 34 + i * 34, hy - 120 + Math.abs(i - 1) * 14, 26, 34, "#e2453c", 5);
  for (const s of [-1, 1]) { p.ell(cx + s * 46, hy - 14, 30, 36, "#ffffff", 5); p.dot(cx + s * 46 + 6, hy - 6, 13); p.dot(cx + s * 46 + 2, hy - 14, 4, "#fff"); }
  p.poly([[cx - 40, hy + 34], [cx + 40, hy + 34], [cx, hy + 90]], "#f08a2c", 5); p.stroke([[cx - 40, hy + 34], [cx + 40, hy + 34]], 4);
  p.ell(cx + 20, hy + 104, 18, 30, "#e2453c", 4);
  // the agent's face peeking through the beak gap
  if (expr === "peek") { p.ell(cx, hy + 50, 30, 18, "#16141a", 0); for (const s of [-1, 1]) p.dot(cx + s * 12, hy + 48, 4, "#ffffff"); }
}];

// --------------------------------------------------------------------------------------------------- fx & graphics
export const textCard = (txt, { size = 120, col = "#ffffff", stroke = INK, sw = 16, font = "bold", bg = null, w = 600, h = 300 } = {}) => {
  const s = String(txt ?? "");
  const W = Math.min(1500, Math.max(w, Math.round(size * 0.66 * [...s].length + (bg ? 140 : 60))));
  return [`TX|${s}|${size}|${col}|${bg}|${W}`, (p) => {
    const g = p.g; g.font = `${font} ${size}px 'DejaVu Sans', sans-serif`; g.textAlign = "center"; g.textBaseline = "middle";
    while (g.measureText(s).width > W - (bg ? 110 : 40) && size > 12) { size -= 2; g.font = `${font} ${size}px 'DejaVu Sans', sans-serif`; }
    if (bg) { const m = g.measureText(s).width; p.poly([[W / 2 - m / 2 - 40, h / 2 - size * 0.75], [W / 2 + m / 2 + 40, h / 2 - size * 0.75], [W / 2 + m / 2 + 40, h / 2 + size * 0.75], [W / 2 - m / 2 - 40, h / 2 + size * 0.75]], bg, 10); }
    g.lineJoin = "round"; g.strokeStyle = stroke; g.lineWidth = sw; g.strokeText(s, W / 2, h / 2); g.fillStyle = col; g.fillText(s, W / 2, h / 2);
  }, W];
};
export const envelope = (open = 0, label = true) => [`EN|${Math.round(open * 10)}|${label}`, (p) => {
  p.poly([[40, 90], [560, 90], [560, 380], [40, 380]], "#fbf6e8", 9);
  if (open > 0) { p.poly([[40, 90], [560, 90], [300, 90 - 200 * open]], "#efe6cc", 8); p.poly([[90, 110 - 170 * open], [510, 110 - 170 * open], [510, 260], [90, 260]], "#ffffff", 6); p.g.fillStyle = "#1f2a44"; p.g.font = "bold 44px 'DejaVu Sans', sans-serif"; p.g.textAlign = "center"; if (open > 0.6) p.g.fillText("¡ENHORABUENA!", 300, 150 - 170 * open + 60); }
  else p.stroke([[40, 90], [300, 250], [560, 90]], 8);
  if (label) { p.poly([[70, 300], [300, 300], [300, 350], [70, 350]], "#1f3a6a", 0); p.g.fillStyle = "#ffffff"; p.g.font = "bold 30px 'DejaVu Sans', sans-serif"; p.g.textAlign = "left"; p.g.fillText("FLAGSHIP TV", 84, 336); }
  p.poly([[460, 120], [530, 120], [530, 200], [460, 200]], "#c2453c", 5);
}];
export const burst2 = (t, col = "#ffe27a") => [`B2|${Math.round(t * 12)}|${col}`, (p) => {
  const e = 1 - (1 - Math.min(1, t)) ** 3;
  for (let i = 0; i < 12; i++) { const a = (i / 12) * 6.283, r0 = 60 + 120 * e, r1 = 120 + 160 * e, w = 18 * (1 - t) + 3; p.stroke([[150 + Math.cos(a) * r0 * 0.5, 150 + Math.sin(a) * r0 * 0.5], [150 + Math.cos(a) * r1 * 0.5, 150 + Math.sin(a) * r1 * 0.5]], w, col); }
}];
export const bang = (t) => [`BG|${Math.round(t * 10)}`, (p) => {
  const s = 0.7 + 0.3 * Math.min(1, t * 3), pts = []; for (let i = 0; i < 24; i++) { const r = (i % 2 ? 90 : 140) * s; const a = (i / 24) * 6.283; pts.push([150 + Math.cos(a) * r, 150 + Math.sin(a) * r * 0.8]); }
  p.poly(pts, "#ffd23a", 8);
}];
export const heart = () => ["HT", (p) => { const pts = []; for (let i = 0; i <= 40; i++) { const t = (i / 40) * 6.283; pts.push([150 + 110 * Math.sin(t) ** 3, 150 - 90 * Math.cos(t) + 34 * Math.cos(2 * t) + 14 * Math.cos(3 * t) + 10 * Math.cos(4 * t)]); } p.poly(pts, "#e2453c", 9); }];
export const clock = (h = 8, m = 0) => [`CK|${h}|${Math.round(m)}`, (p) => {
  p.ell(150, 150, 120, 120, "#ffffff", 10); for (let i = 0; i < 12; i++) { const a = (i / 12) * 6.283; p.stroke([[150 + Math.cos(a) * 96, 150 + Math.sin(a) * 96], [150 + Math.cos(a) * 108, 150 + Math.sin(a) * 108]], 6); }
  const ah = ((h % 12) / 12 + m / 720) * 6.283 - Math.PI / 2, am = (m / 60) * 6.283 - Math.PI / 2;
  p.stroke([[150, 150], [150 + Math.cos(ah) * 58, 150 + Math.sin(ah) * 58]], 12); p.stroke([[150, 150], [150 + Math.cos(am) * 88, 150 + Math.sin(am) * 88]], 7, "#c2453c"); p.dot(150, 150, 10);
}];
export const phoneRing = (t) => [`PR|${Math.round(t * 8) % 8}`, (p) => {
  const w = Math.sin(t * 40) * 8;
  p.poly([[70 + w, 200], [230 + w, 200], [250 + w, 270], [50 + w, 270]], "#c2453c", 8); p.ell(150 + w, 190, 90, 34, "#c2453c", 8); p.ell(150 + w, 235, 26, 26, "#ffffff", 6);
  for (const s of [-1, 1]) for (let i = 0; i < 2; i++) p.arc(150, 170, 120 + i * 30, 90 + i * 20, s > 0 ? -40 : 200, s > 0 ? 10 : 250, 7);
}];
export const dollar = () => ["DL", (p) => { p.poly([[30, 90], [270, 90], [270, 210], [30, 210]], "#8fc77a", 8); p.ell(150, 150, 34, 40, "#6aa85a", 5); p.g.fillStyle = "#2f5a2a"; p.g.font = "bold 60px 'DejaVu Sans', sans-serif"; p.g.textAlign = "center"; p.g.textBaseline = "middle"; p.g.fillText("$", 150, 152); }];
export const cuffsFx = () => ["CF", (p) => { p.ell(100, 160, 60, 50, null, 22); p.ell(100, 160, 60, 50, null, 9, 0, 360); p.ell(200, 160, 60, 50, null, 22); p.stroke([[150, 160], [160, 160]], 14, "#b8c0c8"); }];
export const qmark2 = () => ["QM2", (p) => { const g = p.g; g.font = "bold 240px 'DejaVu Sans', sans-serif"; g.textAlign = "center"; g.textBaseline = "middle"; g.lineWidth = 18; g.strokeStyle = INK; g.strokeText("?", 150, 160); g.fillStyle = "#ffffff"; g.fillText("?", 150, 160); }];
export const exclam = () => ["EX2", (p) => { const g = p.g; g.font = "bold 240px 'DejaVu Sans', sans-serif"; g.textAlign = "center"; g.textBaseline = "middle"; g.lineWidth = 18; g.strokeStyle = INK; g.strokeText("!", 150, 160); g.fillStyle = "#ffd23a"; g.fillText("!", 150, 160); }];
export const zzz = () => ["ZZ", (p) => { const g = p.g; g.font = "bold 90px 'DejaVu Sans', sans-serif"; g.lineWidth = 10; g.strokeStyle = INK; g.fillStyle = "#ffffff"; [["Z", 80, 220], ["Z", 150, 150], ["Z", 220, 80]].forEach(([t, x, y]) => { g.strokeText(t, x, y); g.fillText(t, x, y); }); }];
export const speech = (txt, w = 600, h = 300) => { const s = String(txt ?? ""); return [`SB|${s}`, (p) => {
  p.poly([...ellP(300, 130, 270, 110, 0, 360, 48)], "#ffffff", 9); p.poly([[200, 220], [150, 290], [260, 228]], "#ffffff", 0); p.stroke([[200, 230], [150, 290], [262, 232]], 9);
  const g = p.g; g.fillStyle = INK; g.font = "bold 64px 'DejaVu Sans', sans-serif"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(s, 300, 132);
}]; };
