// Fallback 3D Roblox R6 pastel avenue ("En este pueblo...") synced dynamically to WO
import { camFromKeys, back, ramp } from "./motion.js";
import { textCard } from "./cast5.js";
import { Char, P, makePhoneProp } from "./char3d.js";
import { WO } from "./data.js";

const lastSec = WO.length ? WO[WO.length - 1][1] : 75;
export const TOTAL = Math.max(30 * 48, Math.ceil((lastSec + 1.2) * 30));
const T = 1000;
const K = (f, pos, look, fov = 48, o = {}) => ({ f, pos, look, fov, ...o });
const pop = (f, a, d = 10) => back(ramp(f, a, a + d), 2.0);
const tx = (id, pos, kd, h, o = {}) => ({ id, pos, key: kd[0], draw: kd[1], cw: kd[2] || 600, ch: 300, height: 1, s: Math.max(0.001, h), ground: 0.5, shadow: false, blob: false, face: true, res: 2.2, ...o });
const hud = (id, f, kd, dy, wfrac = 0.80, t = 1, o = {}) => {
  const c = camAt(f), d = [c.look[0] - c.pos[0], c.look[1] - c.pos[1], c.look[2] - c.pos[2]], n = Math.hypot(...d) || 1, Dd = 1.2;
  const fh = 2 * Dd * Math.tan(((c.fov || 46) * Math.PI) / 360), fw = fh * 0.5625, Wd = kd[2] || 600, h = (wfrac * fw * 300) / Wd;
  const dn = [d[0] / n, d[1] / n, d[2] / n], u0 = [-dn[1] * dn[0], 1 - dn[1] * dn[1], -dn[1] * dn[2]], un = Math.hypot(...u0) || 1, up = u0.map((v) => v / un);
  return tx(id, [c.pos[0] + dn[0] * Dd + up[0] * dy * fh, c.pos[1] + dn[1] * Dd + up[1] * dy * fh, c.pos[2] + dn[2] * Dd + up[2] * dy * fh], kd, h * t, o);
};
const TC = (s, bg = "#1c2234", col = "#ffffff") => textCard(String(s), { size: 80, col, bg });

export const LIGHTS = {
  townDay:    { top: "#69b9ff", hor: "#c8e8ff", sky: "#f4f9ff", ground: "#b2bbc6", hemiI: 1.48, sunCol: "#fffaf0", sunI: 1.80, az: -22, el: 56, fog: [78, 190], tint: "#ffffff", shadowSize: 24, exposure: 0.93, sat: 1.14, vig: 0.02, ink: false },
  townSunset: { top: "#6f86d6", hor: "#ffbe9a", sky: "#ffe6d4", ground: "#9aa0b4", hemiI: 1.30, sunCol: "#ffd2a2", sunI: 1.65, az: -36, el: 30, fog: [65, 160], tint: "#fff4eb", shadowSize: 24, exposure: 0.94, sat: 1.15, vig: 0.05, ink: false },
  townNight:  { top: "#203060", hor: "#4a649c", sky: "#9cb4e8", ground: "#464a64", hemiI: 1.15, sunCol: "#b8d0ff", sunI: 1.35, az: 30,  el: 44, fog: [50, 130], tint: "#e8f0ff", shadowSize: 22, exposure: 0.95, sat: 1.10, vig: 0.08, ink: false },
  night:      { top: "#1e284e", hor: "#3a4a78", sky: "#b8c8ff", ground: "#38384c", hemiI: 1.15, sunCol: "#c8d8ff", sunI: 1.4,  az: 28,  el: 48, fog: [24, 80],  tint: "#e8ecff", shadowSize: 12, exposure: 0.98, sat: 1.06, vig: 0.12, ink: false },
  room:       { top: "#e8d8b8", hor: "#e8d8b8", sky: "#fff4e4", ground: "#9a6a40", hemiI: 1.45, sunCol: "#fff0d8", sunI: 2.0,  az: -30, el: 58, fog: [30, 90],  tint: "#fff9f2", shadowSize: 8,  exposure: 0.96, sat: 1.10, vig: 0.08, ink: false },
  fair:       { top: "#dfe6ee", hor: "#dfe6ee", sky: "#ffffff", ground: "#c9c3b8", hemiI: 1.5,  sunCol: "#fff4e0", sunI: 2.1,  az: -20, el: 60, fog: [30, 90],  tint: "#fffaf4", shadowSize: 10, exposure: 0.98, sat: 1.10, vig: 0.06, ink: false },
  stadium:    { top: "#5aa6e8", hor: "#cfe6f8", sky: "#fff6e0", ground: "#3f8a3a", hemiI: 1.35, sunCol: "#fff0d0", sunI: 2.2,  az: -30, el: 50, fog: [50, 160], tint: "#fffaf2", shadowSize: 14, exposure: 0.98, sat: 1.14, vig: 0.04, ink: false },
  clinic:     { top: "#eef4f2", hor: "#eef4f2", sky: "#ffffff", ground: "#c9d4d2", hemiI: 1.5,  sunCol: "#f4fbff", sunI: 1.9,  az: -25, el: 60, fog: [30, 90],  tint: "#f8fcff", shadowSize: 8,  exposure: 0.98, sat: 1.04, vig: 0.05, ink: false },
};

const CROWD_DEFS = [
  { x: -2.0,  y: 0.0,  z: -2.2,  top: "#f6d24e", pants: "#3f4678", hair: "#c29448", st: "short",  skin: "#e8bb92", phone: true },
  { x:  1.8,  y: 0.0,  z: -3.4,  top: "#f28ea4", pants: "#3e4272", hair: "#ca9c50", st: "fringe", skin: "#f0c8a4", phone: true },
  { x: -0.75, y: 0.0,  z: -6.2,  top: "#50ace8", pants: "#2e3c5c", hair: "#4a3020", st: "short",  skin: "#ecc29b", phone: true },
  { x:  4.25, y: 0.14, z: -1.8,  top: "#86d85e", pants: "#2a2e3a", hair: "#2b2420", st: "short",  skin: "#e8be96", phone: true },
  { x: -4.25, y: 0.14, z: -4.2,  top: "#56a6e6", pants: "#282c38", hair: "#262630", st: "side",   skin: "#ecc29b", phone: true },
  { x:  0.85, y: 0.0,  z: -9.8,  top: "#f6d45a", pants: "#3c446a", hair: "#c09248", st: "bob",    skin: "#f2cba6", phone: true },
  { x:  4.25, y: 0.14, z: -8.2,  top: "#82d462", pants: "#2f3444", hair: "#4f3220", st: "short",  skin: "#e6b892", phone: true },
  { x: -4.25, y: 0.14, z: -9.5,  top: "#4da2e2", pants: "#2f3a5c", hair: "#2e2824", st: "short",  skin: "#ecc29b", phone: true },
  { x: -1.45, y: 0.0,  z: -13.2, top: "#8ad464", pants: "#383c54", hair: "#5a3a22", st: "fringe", skin: "#ecc29b", phone: true },
  { x:  2.75, y: 0.0,  z: -15.6, top: "#c494e8", pants: "#2f3246", hair: "#32241c", st: "short",  skin: "#f0c8a4", phone: true },
];

let CAST = null;
const getCast = () => {
  if (CAST) return CAST;
  const crowd = CROWD_DEFS.map((d) => {
    const ch = new Char({ skin: d.skin, topCol: d.top, pants: d.pants, hair: { style: d.st, col: d.hair } });
    if (d.phone && typeof makePhoneProp === "function") ch.holdChest(makePhoneProp(), [0, 0.25, 0.34], [0, 0, 0]);
    return ch;
  });
  CAST = { crowd, hero: crowd[0], chica: crowd[1], vecino: crowd[2] };
  return CAST;
};

const showTown = (W) => {
  W.tw.g.visible = true; W.bd.g.visible = false; W.sr.g.visible = false; W.fr.g.visible = false; W.sd.g.visible = false; W.hp.g.visible = false;
  if (W.tw.bus) W.tw.bus.visible = false;
  if (W.tw.door) W.tw.door.visible = false;
  if (W.tw.fountain) W.tw.fountain.visible = false;
  if (W.tw.signGrp) W.tw.signGrp.visible = false;
};

const animateCars = (W, f) => {
  if (!Array.isArray(W.tw.cars)) return;
  const speeds = [0.06, -0.05, 0.045];
  const bases = [-24, -34, -44];
  W.tw.cars.forEach((car, i) => {
    if (!car) return;
    const z = bases[i % bases.length] + ((f * speeds[i % speeds.length]) % 18);
    car.position.z = z;
  });
};

const placeCrowd = (C, f, walkAmp = 0.7, drift = 0, expr = "smile") => {
  C.crowd.forEach((ch, i) => {
    const d = CROWD_DEFS[i];
    const dz = drift * ((i % 2 === 0 ? 1 : 0.75));
    const phase = f + i * 11;
    ch.set(phase, {
      pos: [T + d.x, d.y, d.z + dz],
      rot: i % 3 === 0 ? 0.05 : i % 3 === 1 ? -0.05 : 0,
      pose: d.phone ? P.holdFront(phase, walkAmp) : P.walk(phase, walkAmp),
      expr: i === 0 ? expr : (i % 4 === 0 ? "happy" : "smile"),
    });
  });
};

const S = (i, n = 10) => Math.round((TOTAL * i) / n);
export const SHOTS = [
  // 0: Iconic high establishing avenue shot (dead-ringer framing for viral reference!)
  { a: S(0), b: S(1), light: "townDay",
    cam: [K(S(0), [T, 4.1, 7.6], [T, 3.0, -24], 50), K(S(1), [T, 3.4, 5.6], [T, 2.5, -20], 48)],
    world(f, W) { showTown(W); animateCars(W, f); const C = getCast(); placeCrowd(C, f, 0.65, ramp(f, S(0), S(1)) * 0.9, "smile"); },
    actors() { return []; } },
  // 1: Push in closer to the yellow-shirt hero & townsfolk crossing
  { a: S(1), b: S(2), light: "townDay",
    cam: [K(S(1), [T - 2.3, 2.1, 3.4], [T - 1.6, 1.35, -3.5], 44), K(S(2), [T - 1.2, 1.85, 2.0], [T - 0.9, 1.35, -4.8], 42)],
    world(f, W) { showTown(W); animateCars(W, f); const C = getCast(); placeCrowd(C, f, 0.85, ramp(f, S(1), S(2)) * 1.2, "wow"); },
    actors() { return []; } },
  // 2: Side angle across the colorful gabled houses
  { a: S(2), b: S(3), light: "townDay",
    cam: [K(S(2), [T + 3.2, 2.2, 2.4], [T - 1.2, 1.4, -5.0], 46), K(S(3), [T + 1.8, 1.9, 1.2], [T - 0.6, 1.4, -6.0], 42)],
    world(f, W) { showTown(W); animateCars(W, f); const C = getCast(); placeCrowd(C, f, 0.5, 0.4, "smile"); },
    actors() { return []; } },
  // 3: Mystery bus rolls into the pastel avenue
  { a: S(3), b: S(4), light: "townSunset",
    cam: [K(S(3), [T - 1.6, 2.6, 4.8], [T + 0.4, 1.7, -8.0], 48), K(S(4), [T + 0.8, 2.1, 3.6], [T, 1.6, -7.5], 44)],
    world(f, W) {
      showTown(W); animateCars(W, f);
      const t = ramp(f, S(3), S(4));
      if (W.tw.bus) { W.tw.bus.visible = true; W.tw.bus.position.x = -18 + 20 * t; }
      const C = getCast(); placeCrowd(C, f, 0, 0, "shock");
    },
    actors() { return []; } },
  // 4: Glowing portal appears in the center of the avenue
  { a: S(4), b: S(5), light: "townSunset",
    cam: [K(S(4), [T + 1.0, 2.6, 3.4], [T, 1.6, -14.5], 46), K(S(5), [T + 0.4, 2.1, -0.8], [T, 1.5, -14.5], 42)],
    kicks: [{ f: S(4) + 10, a: 0.7 }],
    world(f, W) {
      showTown(W); animateCars(W, f);
      if (W.tw.door) W.tw.door.visible = true;
      const C = getCast(); placeCrowd(C, f, 0.2, 0, "shock");
      C.hero.set(f, { pos: [T - 1.6, 0, -5.8], rot: Math.PI - 0.35, pose: P.handsHead(), expr: "shock" });
    },
    actors() { return []; } },
  // 5: Dynamic low-angle reaction of the hero
  { a: S(5), b: S(6), light: "townDay",
    cam: [K(S(5), [T - 2.6, 1.5, -1.2], [T - 1.0, 1.35, -5.5], 40), K(S(6), [T - 1.8, 1.45, -2.0], [T - 1.0, 1.35, -5.5], 36)],
    world(f, W) {
      showTown(W); animateCars(W, f);
      const C = getCast(); placeCrowd(C, f, 0.6, 0, "worried");
      C.hero.set(f, { pos: [T - 1.0, 0, -5.5], rot: 0.2, pose: P.point("R"), expr: "wow" });
    },
    actors() { return []; } },
  // 6: Wide avenue view looking straight up at the pastel skyscrapers & snowy peaks
  { a: S(6), b: S(7), light: "townDay",
    cam: [K(S(6), [T, 2.2, 5.2], [T, 7.5, -48], 52), K(S(7), [T, 2.8, 3.0], [T, 9.0, -52], 50)],
    world(f, W) { showTown(W); animateCars(W, f); W.tw.mG.rotation.z = -f * 0.14; const C = getCast(); placeCrowd(C, f, 0.8, 0.3, "wow"); },
    actors() { return []; } },
  // 7: Sunset dramatic beat along the crosswalk
  { a: S(7), b: S(8), light: "townSunset",
    cam: [K(S(7), [T + 2.8, 1.9, 1.8], [T, 1.35, -5.2], 42), K(S(8), [T + 1.2, 1.75, 0.8], [T, 1.35, -5.0], 38)],
    world(f, W) { showTown(W); animateCars(W, f); const C = getCast(); placeCrowd(C, f, 0.3, 0, "sly"); },
    actors() { return []; } },
  // 8: Hero walks toward camera smiling/waving
  { a: S(8), b: S(9), light: "townDay",
    cam: [K(S(8), [T - 1.0, 1.9, 3.8], [T, 1.35, -4.0], 42), K(S(9), [T + 0.6, 1.85, 2.8], [T, 1.35, -3.6], 38)],
    world(f, W) {
      showTown(W); animateCars(W, f);
      const C = getCast(); placeCrowd(C, f, 0.75, 0.4, "grin");
      C.hero.set(f, { pos: [T, 0, -2.5 + ramp(f, S(8), S(9)) * 1.4], rot: 0, pose: P.wave(f), expr: "grin" });
    },
    actors() { return []; } },
  // 9: Clean loop back to the iconic establishing avenue shot
  { a: S(9), b: TOTAL, light: "townDay",
    cam: [K(S(9), [T, 3.1, 4.6], [T, 2.0, -16], 48), K(TOTAL, [T, 3.8, 6.2], [T, 2.3, -18], 50)],
    world(f, W) { showTown(W); animateCars(W, f); const C = getCast(); placeCrowd(C, f, 0.65, 0, "smile"); },
    actors(f) { return [hud("end", f, TC('EN ESTE PUEBLO…'), 0.38, 0.76, pop(f, S(9) + 6))]; } },
];

export const shotAt = (f) => SHOTS.filter((s) => f >= s.a && f < s.b).pop() || SHOTS[SHOTS.length - 1];
export const camAt = (f) => camFromKeys(shotAt(f).cam, f, { kicks: shotAt(f).kicks || [] });
export const lightKey = (f) => shotAt(f).light || "townDay";
export const dofAt = () => ({ cInf: 0 });
export const flashAt = (f) => {
  for (const fl of [S(4)]) {
    const d = f - fl;
    if (d >= 0 && d < 5) return [0.35, 0.22, 0.12, 0.06, 0.02][d];
  }
  return 0;
};
export const worldAt = (f, W) => { const s = shotAt(f); if (s.world) s.world(f, W); };
export const actorsAt = (f) => (shotAt(f).actors ? shotAt(f).actors(f) : []);
