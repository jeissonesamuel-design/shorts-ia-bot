// "¿Qué pasa si no duermes 11 días?" — Randy Gardner, vertical short
import { camFromKeys, idle, blinkAt, walk, easeOut, back, ramp, lerp, clamp01, noise1 } from "./motion.js";
import { person2, A2, textCard, burst2, exclam, bang, qmark2, zzz, clock } from "./cast5.js";
import { MOUTH, WO } from "./data.js";

const FPS = 30, F = (s) => Math.round(s * FPS);
const norm = (s) => s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]/g, "");
const wf = (w, after = 0) => { const n = norm(w); for (const [x, s] of WO) if (s >= after - 0.01 && norm(x).startsWith(n)) return F(s); (globalThis.__miss = globalThis.__miss || []).push(w + "@" + after); return F(after); };
export const TOTAL = 2359;
const pp = (id, pos, look, f, o = {}) => {
  const seed = o.seed ?? (id.charCodeAt(0) * 7 + id.length * 13 + (id.charCodeAt(id.length - 1) || 0));
  const li = idle(f, seed, o.idle ?? 1);
  const talk = o.talk ?? (o.spk && MOUTH[o.spk] ? MOUTH[o.spk][f] || 0 : 0);
  const c = { ...look, ...(o.c || {}), expr: o.expr || "neutral", talk, armL: o.armL, armR: o.armR, propL: o.propL, propR: o.propR, propArg: o.propArg, legs: o.legs, phase: o.phase,
    blink: o.blink ?? blinkAt(f, seed), look: o.look ?? li.look * 0.6, facing: o.facing || 0, tilt: (o.tilt || 0) + li.tilt * 0.5, sweat: o.sweat, blush: o.blush };
  const [key, draw] = person2(c);
  return { id, pos: [pos[0], pos[1] + (o.legs === "walk" || o.legs === "run" ? 0 : li.bob * 0.5) + (o.jump || 0), pos[2]], key, draw, cw: 600, ch: 1000, height: 2.25, s: o.s ?? 0.84, ground: 0.975, ...(o.opacity != null ? { opacity: o.opacity } : {}), ...(o.shadow === false ? { shadow: false, blob: false } : {}) };
};
const fx = (id, pos, kd, h, o = {}) => ({ id, pos, key: kd[0], draw: kd[1], cw: 300, ch: 300, height: 1, s: Math.max(0.001, h), ground: 0.5, shadow: false, blob: false, face: true, ...o });
const tx = (id, pos, kd, h, o = {}) => ({ id, pos, key: kd[0], draw: kd[1], cw: kd[2] || 600, ch: 300, height: 1, s: Math.max(0.001, h), ground: 0.5, shadow: false, blob: false, face: true, res: 2.4, ...o });
const pop = (f, a, d = 9) => back(ramp(f, a, a + d), 2.2);
const K = (f, pos, look, fov = 40, o = {}) => ({ f, pos, look, fov, ...o });
const hud = (id, f, kd, dy, wfrac = 0.86, t = 1, o = {}) => {
  const c = camAt(f), d = [c.look[0] - c.pos[0], c.look[1] - c.pos[1], c.look[2] - c.pos[2]], n = Math.hypot(...d), Dd = 1.2;
  const fh = 2 * Dd * Math.tan(((c.fov || 40) * Math.PI) / 360), fw = fh * 0.5625, W = kd[2] || 600, h = (wfrac * fw * 300) / W;
  const dn = [d[0] / n, d[1] / n, d[2] / n], u0 = [-dn[1] * dn[0], 1 - dn[1] * dn[1], -dn[1] * dn[2]], un = Math.hypot(...u0), up = u0.map((v) => v / un);
  return tx(id, [c.pos[0] + dn[0] * Dd + up[0] * dy * fh, c.pos[1] + dn[1] * Dd + up[1] * dy * fh, c.pos[2] + dn[2] * Dd + up[2] * dy * fh], kd, h * t, o);
};
const TC = (s, bg, col = "#ffffff") => textCard(s, { size: 90, col, bg });
const DAY = (n) => textCard("DÍA " + n, { size: 160, col: "#f2c13a", bg: "#1d1420" });

const RANDY = { build: "slim", skin: "#ffe6d2", jaw: "normal", hair: { style: "short", col: "#6a3a1e" }, top: "sweater", topCol: "#2f5a8a", shirtCol: "#ffffff", pants: "#3a4a6a", shoes: "#e9e5dc", brows: "normal" };
const TIRED = { ...RANDY, bags: true, hair: { style: "curly", col: "#6a3a1e" } };
const FOOT = { ...RANDY, hat: "helmet", hatCol: "#1f3a6a", top: "track", topCol: "#f2c13a", pants: "#ffffff", shoes: "#1d1b22", bags: true };
const OLD = { ...RANDY, bags: true, hair: { style: "short", col: "#c9c3b8" }, brows: "heavy", browCol: "#b8b2a8", top: "shirt", topCol: "#8aa0b8", jaw: "square" };
const BRUCE = { build: "normal", skin: "#ffdcc0", hair: { style: "curly", col: "#1a1210" }, glasses: true, top: "shirt", topCol: "#e8e0c8", tie: "#2f3f6a", pants: "#4a4030", shoes: "#2a1e18" };
const JOE = { build: "normal", skin: "#e9b48c", hair: { style: "slick", col: "#2a1a14" }, top: "wind", topCol: "#b5302a", pants: "#2a3a5a", shoes: "#e9e5dc" };
const SIGNMAN = { build: "slim", skin: "#f2c6a4", jaw: "long", hair: { style: "none" }, hat: "beanie", hatCol: "#c2302a", top: "suit", topCol: "#c2302a", shirtCol: "#ffffff", tie: "#ffffff", pants: "#8d949c", shoes: "#8d949c", eyes: "narrow" };

export const LIGHTS = {
  room: { top: "#e8d8b8", hor: "#e8d8b8", sky: "#fff4e4", ground: "#9a6a40", hemiI: 1.45, sunCol: "#fff0d8", sunI: 2.1, az: -30, el: 58, fog: [30, 90], tint: "#fff9f2", shadowSize: 8, exposure: 1.0, sat: 1.12 },
  night: { top: "#2a2a5a", hor: "#3a3a6a", sky: "#c8d0ff", ground: "#3a3440", hemiI: 1.15, sunCol: "#c8d4ff", sunI: 1.6, az: 30, el: 50, fog: [20, 70], tint: "#e8ecff", shadowSize: 10, exposure: 0.98, sat: 1.05 },
  fair: { top: "#dfe6ee", hor: "#dfe6ee", sky: "#ffffff", ground: "#c9c3b8", hemiI: 1.5, sunCol: "#fff4e0", sunI: 2.2, az: -20, el: 60, fog: [30, 90], tint: "#fffaf4", shadowSize: 10, exposure: 1.02, sat: 1.12 },
  stadium: { top: "#5aa6e8", hor: "#cfe6f8", sky: "#fff6e0", ground: "#3f8a3a", hemiI: 1.35, sunCol: "#fff0d0", sunI: 2.4, az: -30, el: 50, fog: [50, 160], tint: "#fffaf2", shadowSize: 14, exposure: 1.02, sat: 1.18 },
  clinic: { top: "#eef4f2", hor: "#eef4f2", sky: "#ffffff", ground: "#c9d4d2", hemiI: 1.5, sunCol: "#f4fbff", sunI: 2.0, az: -25, el: 60, fog: [30, 90], tint: "#f8fcff", shadowSize: 8, exposure: 1.0, sat: 1.05 },
};

const D = {
  once: wf("once", 1), mil: wf("mil", 2.5), chico: wf("chico", 4.4), feria: wf("feria", 7.5), randy: wf("randy", 9.4), amigos: wf("amigos", 11), coca: wf("cocacola", 13.6), musica: wf("musica", 14.3), duchas: wf("duchas", 15.3),
  dia2: wf("dia", 16.5), vista: wf("vista", 18.8), dia4: wf("dia", 19.5), alucinar: wf("alucinar", 21.2), senal: wf("senal", 22.5), persona: wf("persona", 24.6),
  x1: F(25.57), esuna: wf("es", 28.9), n2: F(30.318), famoso: wf("famoso", 31.6), aunque: wf("aunque", 33.6), kilos: wf("kilos", 34.8), dia11: wf("dia", 35.6), pidieron: wf("pidieron", 36.8),
  x2: F(39.138), x3: F(43.361), c100: F(43.55), c93: wf("tres", 44.9), c86: wf("ochenta", 45.9), c79: wf("setenta", 47.5), c72: wf("setenta", 48.8), c65: wf("sesenta", 50.3), que: wf("que", 51.8),
  n3: F(53.486), aguanto: wf("aguanto", 54.2), horas: wf("horas", 56.2), record: wf("record", 57.3), luego: wf("luego", 58.4), catorce: wf("catorce", 59.3), nuevo: wf("casi", 61.5), pero: wf("pero", 62.7), raro: wf("raro", 63.8),
  anos: wf("anos", 64.4), insomnio: wf("insomnio", 66.4), chico2: wf("chico", 68), sinpoder: wf("sin", 69.9), guiness: wf("guiness", 71.1), peligroso: wf("peligroso", 74), asi: wf("asi", 74.9), noche: wf("noche", 76.5), duerme: wf("duerme", 77.1),
};
const SR = 100, FR = 200, SD = 300, HP = 400;
const wob = (f, k = 1) => ({ roll: k * 3 * noise1(f / 18, 4) });

export const SHOTS = [
  // 1 hook: what happens if you don't sleep for 11 days?
  { a: 0, b: D.mil - 3, light: "night", cam: [K(0, [0, 1.5, 1.2], [0, 1.4, -1.2], 32), K(D.mil - 3, [0, 1.48, 0.7], [0, 1.42, -1.2], 29)], kicks: [{ f: D.once, a: 1.2 }],
    actors(f) { const t = f > D.once; return [pp("r", [0, 0, -1.2], t ? TIRED : RANDY, f, { expr: t ? "dizzy" : "wow", blink: 0, c: { bags: t } }),
      hud("q", f, TC("¿QUÉ PASA SI NO DUERMES…", "#1d1420"), 0.4, 0.92, pop(f, 2)), hud("11", f, textCard("¡11 DÍAS!", { size: 170, col: "#ffffff", bg: "#b5302a" }), -0.34, 0.72, pop(f, D.once, 6), { tilt: -6 })]; } },
  // 2 1964, a 17-year-old
  { a: D.mil - 3, b: D.feria - 3, light: "room", cam: [K(D.mil - 3, [0.2, 1.6, 2.6], [0, 1.1, -1.4], 46), K(D.feria - 3, [0.1, 1.5, 1.4], [0, 1.15, -1.4], 42)],
    actors(f) { return [pp("r", [0, 0, -1.3], RANDY, f, { expr: "grin", armR: A2.wave, facing: 0.1 }), hud("64", f, TC("1964", "#1f3a6a", "#f2c13a"), 0.4, 0.5, pop(f, D.mil)), hud("17", f, TC("17 AÑOS", "#1d1420"), -0.36, 0.56, pop(f, D.chico))]; },
    world(f, W) { W.bd.mG.rotation.z = -f * 0.01; W.bd.hG.rotation.z = -f * 0.001; } },
  // 3 for a science fair — Randy Gardner
  { a: D.feria - 3, b: D.amigos - 3, light: "fair", cam: [K(D.feria - 3, [FR, 2.4, 3.6], [FR, 2.2, -3], 50), K(D.amigos - 3, [FR, 1.8, 2.0], [FR, 1.5, -3], 44)],
    actors(f) { return [pp("r", [FR, 0, -1.5], RANDY, f, { expr: "happy", armR: A2.point, armL: A2.hip, facing: -0.2 }), pp("b", [FR - 0.75, 0, -1.8], BRUCE, f, { expr: "smile", propR: "clipboard", armR: A2.hold }), pp("j", [FR + 0.75, 0, -1.8], JOE, f, { expr: "grin", armR: A2.cheer }),
      hud("fc", f, TC("PARA UNA FERIA DE CIENCIAS", "#1d1420"), 0.4, 0.9, pop(f, D.feria)), hud("rg", f, TC("RANDY GARDNER", "#2f5a8a"), -0.38, 0.66, pop(f, D.randy))]; } },
  // 4 watched day and night: cola, loud music, cold showers
  { a: D.amigos - 3, b: D.dia2 - 3, light: "room", cam: [K(D.amigos - 3, [0, 1.55, 2.2], [0, 1.15, -1.3], 46), K(D.dia2 - 3, [0, 1.5, 1.4], [0, 1.2, -1.3], 42)],
    actors(f) { const out = [pp("r", [0, 0, -1.35], RANDY, f, { expr: f > D.duchas ? "shock" : "neutral", propR: f > D.coca ? "cola" : undefined, armR: f > D.coca ? A2.phone : undefined, sweat: f > D.duchas }),
      pp("b", [-0.75, 0, -1.05], BRUCE, f, { expr: "stern", propR: "clipboard", armR: A2.hold, facing: 0.5 }), pp("j", [0.75, 0, -1.05], JOE, f, { expr: "smile", armR: f > D.musica ? A2.cheer : A2.hip, facing: -0.5 }),
      hud("vg", f, TC("VIGILADO DÍA Y NOCHE", "#1d1420"), 0.42, 0.8, pop(f, D.amigos))];
      [["COCA-COLA", D.coca, "#c2302a"], ["MÚSICA ALTA", D.musica, "#7a3aa8"], ["DUCHAS FRÍAS", D.duchas, "#2f7ab8"]].forEach(([s, a, bg], i) => out.push(hud("it" + i, f, TC(s, bg), -0.18 - i * 0.1, 0.58, pop(f, a))));
      return out; },
    world(f, W) { W.bd.mG.rotation.z = -f * 0.08; W.bd.hG.rotation.z = -f * 0.007; } },
  // 5 day 2: can't focus
  { a: D.dia2 - 3, b: D.dia4 - 3, light: "room", cam: [K(D.dia2 - 3, [0, 1.5, 0.7], [0, 1.42, -1.3], 32), K(D.dia4 - 3, [0, 1.48, 0.3], [0, 1.44, -1.3], 28)], wobble: 1, blur: (f) => (f > D.vista - 10 ? 9 * (0.6 + 0.4 * Math.sin(f / 5)) : 0),
    actors(f) { return [pp("r", [0, 0, -1.3], TIRED, f, { expr: "tired", c: { bags: true } }), hud("d2", f, DAY(2), 0.38, 0.5, pop(f, D.dia2, 6)), hud("vb", f, TC("NO ENFOCA LA VISTA", "#1d1420"), -0.38, 0.8, pop(f, D.vista - 6))]; } },
  // 6 day 4: hallucinations — the stop sign becomes a person
  { a: D.dia4 - 3, b: D.x1 - 2, light: "night", cam: [K(D.dia4 - 3, [SR + 0.08, 1.5, 3.0], [SR + 0.08, 1.3, -1.4], 40), K(D.x1 - 2, [SR + 0.08, 1.5, 2.3], [SR + 0.08, 1.35, -1.4], 38)],
    actors(f) { const man = f > D.persona - 4; const out = [pp("r", [SR - 0.35, 0, -1.2], TIRED, f, { expr: man ? "wow" : "tired", facing: 0.6, look: 0.8 }), hud("d4", f, DAY(4), 0.38, 0.5, pop(f, D.dia4, 6)), hud("al", f, TC("ALUCINACIONES", "#7a3aa8"), -0.38, 0.66, pop(f, D.alucinar))];
      if (man) out.push(pp("sm", [SR + 0.45, 0, -1.4], SIGNMAN, f, { expr: "neutral", opacity: 0.85 * ramp(f, D.persona - 4, D.persona + 8), armL: A2.down, armR: A2.down, idle: 0.4 }));
      return out; },
    world(f, W) { W.sr.sg.visible = f < D.persona + 4; } },
  // 7 "Hey you! what are you doing standing there?… oh. it's a sign."
  { a: D.x1 - 2, b: D.n2 - 2, light: "night", cam: [K(D.x1 - 2, [SR + 0.08, 1.5, 2.1], [SR + 0.08, 1.38, -1.4], 36), K(D.n2 - 2, [SR + 0.08, 1.5, 1.7], [SR + 0.08, 1.4, -1.4], 34)],
    actors(f) { const real = f > D.esuna - 4; const out = [pp("r", [SR - 0.3, 0, -1.2], TIRED, f, { spk: "randy", expr: real ? "worried" : "angry", armR: real ? A2.head : A2.point, facing: 0.6, blush: real })];
      if (!real) out.push(pp("sm", [SR + 0.45, 0, -1.4], SIGNMAN, f, { expr: "neutral", opacity: 0.85, armL: A2.down, armR: A2.down, idle: 0.4 }));
      if (real) out.push(hud("es", f, TC("…ERA UNA SEÑAL", "#c2302a"), -0.38, 0.66, pop(f, D.esuna)));
      return out; },
    world(f, W) { W.sr.sg.visible = f > D.esuna - 4; } },
  // 8 he believed he was a famous football player… weighing 60 kg
  { a: D.n2 - 2, b: D.dia11 - 3, light: "stadium", cam: [K(D.n2 - 2, [SD, 0.9, 2.4], [SD, 1.6, -1.2], 46), K(D.dia11 - 3, [SD, 1.1, 1.6], [SD, 1.4, -1.2], 40)],
    actors(f) { const out = [pp("r", [SD, 0, -1.2], FOOT, f, { expr: f > D.aunque ? "worried" : "happy", armR: f > D.aunque ? A2.down : A2.cheer, armL: f > D.aunque ? A2.down : A2.up, jump: f < D.aunque ? 0.06 * Math.abs(Math.sin(f / 4)) : 0 }),
      hud("st", f, TC("«SOY UNA ESTRELLA DEL FÚTBOL»", "#1f3a6a"), 0.4, 0.92, pop(f, D.famoso))];
      if (f > D.kilos - 4) out.push(hud("kg", f, textCard("60 KG", { size: 170, col: "#ffffff", bg: "#b5302a" }), -0.34, 0.5, pop(f, D.kilos - 4, 6), { tilt: 6 }));
      return out; } },
  // 9 day 11
  { a: D.dia11 - 3, b: D.x2 - 2, light: "night", cam: [K(D.dia11 - 3, [0, 1.6, 2.2], [0, 1.2, -1.3], 44), K(D.x2 - 2, [0, 1.5, 1.2], [0, 1.3, -1.3], 38)], wobble: 1.5,
    actors(f) { return [pp("r", [0, 0, -1.35], TIRED, f, { expr: "dizzy", tilt: 6 * Math.sin(f / 12) }), pp("b", [-0.8, 0, -1.05], BRUCE, f, { expr: "worried", propR: "clipboard", armR: A2.hold, facing: 0.5 }),
      hud("d11", f, DAY(11), 0.38, 0.56, pop(f, D.dia11, 6)), hud("rs", f, TC("UNA RESTA SENCILLA", "#1d1420"), -0.38, 0.76, pop(f, D.pidieron))]; },
    world(f, W) { W.bd.mG.rotation.z = -f * 0.2; W.bd.hG.rotation.z = -f * 0.02; } },
  // 10 friend: count back from 100 by sevens
  { a: D.x2 - 2, b: D.x3 - 2, light: "night", cam: [K(D.x2 - 2, [-0.65, 1.5, 0.6], [-0.8, 1.4, -1.05], 32), K(D.x3 - 2, [-0.68, 1.5, 0.3], [-0.8, 1.42, -1.05], 30)],
    actors(f) { return [pp("b", [-0.8, 0, -1.05], BRUCE, f, { spk: "am", expr: "stern", propR: "clipboard", armR: A2.hold, armL: A2.explain, facing: 0.3 }), hud("100", f, TC("100 − 7 − 7 − 7…", "#2f5a8a"), -0.38, 0.7, pop(f, D.x2 + 30))]; } },
  // 11 Randy counts… and forgets what he was doing
  { a: D.x3 - 2, b: D.n3 - 2, light: "night", cam: [K(D.x3 - 2, [0, 1.48, 0.8], [0, 1.4, -1.35], 32), K(D.n3 - 2, [0, 1.48, 0.35], [0, 1.42, -1.35], 28)], wobble: 1,
    actors(f) { const lost = f > D.que - 6; const out = [pp("r", [0, 0, -1.35], TIRED, f, { spk: "randy", expr: lost ? "dizzy" : "tired", armR: lost ? A2.head : A2.chin })];
      const NUM = [["100", D.c100], ["93", D.c93], ["86", D.c86], ["79", D.c79], ["72", D.c72], ["65", D.c65]];
      NUM.forEach(([s, a], i) => { const nx = i < 5 ? NUM[i + 1][1] : D.que - 4; if (f > a && f < nx) out.push(hud("n" + i, f, textCard(s, { size: 170, col: "#ffffff", bg: i > 3 ? "#b5302a" : "#1d1420" }), 0.3, 0.52, pop(f, a, 6))); });
      if (lost) { out.push(fx("q", [0.28, 1.95, -1.25], qmark2(), 0.3 * pop(f, D.que - 4))); out.push(hud("qe", f, TC("¿QUÉ ESTABA HACIENDO?", "#7a3aa8"), -0.38, 0.86, pop(f, D.que))); }
      return out; } },
  // 12 even so: 264 hours, world record
  { a: D.n3 - 2, b: D.luego - 3, light: "fair", cam: [K(D.n3 - 2, [FR, 1.7, 2.6], [FR, 1.4, -2], 44), K(D.luego - 3, [FR, 1.6, 1.4], [FR, 1.4, -2], 40)], kicks: [{ f: D.record, a: 1 }],
    actors(f) { const out = [pp("r", [FR, 0, -1.5], TIRED, f, { expr: "happy", armR: A2.cheer, armL: A2.up, jump: f > D.record ? 0.05 * Math.abs(Math.sin(f / 4)) : 0 }), pp("b", [FR - 0.75, 0, -1.8], BRUCE, f, { expr: "laugh", armR: A2.cheer, propL: "clipboard", armL: A2.hold }), pp("j", [FR + 0.75, 0, -1.8], JOE, f, { expr: "laugh", armR: A2.clap, armL: A2.clap }),
      hud("264", f, textCard("264 HORAS", { size: 150, col: "#1d1420", bg: "#f2c13a" }), 0.38, 0.8, pop(f, D.horas - 6))];
      if (f > D.record) { out.push(hud("rm", f, TC("¡RÉCORD MUNDIAL!", "#2f7a4a"), -0.38, 0.8, pop(f, D.record))); out.push(fx("bs", [FR, 2.1, -1.4], burst2(ramp(f, D.record, D.record + 14)), 1.4 * (f < D.record + 14 ? 1 : 0))); }
      return out; } },
  // 13 slept 14 hours… woke up almost as new
  { a: D.luego - 3, b: D.pero - 3, light: "clinic", cam: [K(D.luego - 3, [HP + 0.3, 1.5, 1.2], [HP, 0.8, -2.0], 42), K(D.nuevo - 4, [HP + 0.3, 1.4, 0.6], [HP, 0.85, -2.0], 38), K(D.nuevo + 2, [HP + 0.5, 1.5, 1.4], [HP + 0.6, 1.2, -1.0], 42), K(D.pero - 3, [HP + 0.5, 1.5, 1.0], [HP + 0.6, 1.25, -1.0], 40)],
    actors(f) { const up = f > D.nuevo; const out = up ? [pp("r", [HP + 0.75, 0, -0.9], RANDY, f, { expr: "happy", armR: A2.cheer, armL: A2.up })]
        : [pp("r", [HP, -0.55, -2.3], RANDY, f, { expr: "neutral", blink: 1, shadow: false, idle: 0.3 }), fx("z", [HP + 0.35, 1.55 + 0.05 * Math.sin(f / 10), -2.2], zzz(), 0.4)];
      out.push(hud("14", f, TC("14 HORAS DURMIENDO", "#2f5a8a"), 0.38, 0.8, pop(f, D.catorce)));
      if (up) out.push(hud("nv", f, TC("¡CASI COMO NUEVO!", "#2f7a4a"), -0.38, 0.7, pop(f, D.nuevo + 2)));
      return out; } },
  // 14 the weird part: years later, terrible insomnia
  { a: D.pero - 3, b: D.guiness - 3, light: "night", cam: [K(D.pero - 3, [-1.6, 1.6, 0.4], [-1.8, 0.8, -2.2], 44), K(D.chico2, [-1.7, 1.35, -0.4], [-1.8, 0.95, -2.3], 36), K(D.guiness - 3, [-1.75, 1.25, -0.8], [-1.8, 1.0, -2.3], 32)],
    actors(f) { const out = [pp("r", [-1.8, -0.55, -2.3], f > D.anos ? OLD : RANDY, f, { expr: f > D.anos ? "worried" : "neutral", blink: f > D.anos ? 0 : 1, shadow: false, idle: 0.3, look: Math.sin(f / 20) })];
      if (f < D.anos) out.push(hud("lr", f, textCard("LO RARO…", { size: 150, col: "#f2c13a", bg: "#1d1420" }), 0.05, 0.62, pop(f, D.raro - 6, 6)));
      if (f > D.anos) out.push(hud("ad", f, TC("AÑOS DESPUÉS", "#1d1420"), 0.4, 0.62, pop(f, D.anos)));
      if (f > D.insomnio) out.push(hud("in", f, TC("INSOMNIO TERRIBLE", "#7a3aa8"), -0.38, 0.72, pop(f, D.insomnio)));
      if (f > D.sinpoder - 4) out.push(hud("sp", f, TC("…NO PODÍA DORMIR", "#b5302a"), -0.27, 0.62, pop(f, D.sinpoder - 4)));
      return out; },
    world(f, W) { W.bd.mG.rotation.z = -f * 0.12; W.bd.hG.rotation.z = -f * 0.01; } },
  // 15 Guinness stopped accepting the record
  { a: D.guiness - 3, b: D.asi - 3, light: "fair", cam: [K(D.guiness - 3, [FR, 2.0, 2.0], [FR, 2.1, -3], 46), K(D.asi - 3, [FR, 1.9, 1.2], [FR, 2.0, -3], 42)], kicks: [{ f: D.guiness + 20, a: 1.2 }],
    actors(f) { const out = [hud("gw", f, TC("GUINNESS", "#1d1420", "#f2c13a"), 0.36, 0.56, pop(f, D.guiness))];
      if (f > D.guiness + 20) out.push(hud("x", f, textCard("✖ RÉCORD PROHIBIDO", { size: 120, col: "#ffffff", bg: "#b5302a" }), 0.02, 0.9, pop(f, D.guiness + 20, 6), { tilt: -6 }));
      if (f > D.peligroso - 6) out.push(hud("pl", f, TC("DEMASIADO PELIGROSO", "#1d1420"), -0.36, 0.8, pop(f, D.peligroso - 6)));
      return out; } },
  // 16 so tonight: sleep
  { a: D.asi - 3, b: TOTAL, light: "night", cam: [K(D.asi - 3, [-1.6, 1.5, 0.4], [-1.8, 0.85, -2.2], 42), K(TOTAL, [-1.7, 1.3, -0.4], [-1.8, 0.95, -2.3], 36)],
    actors(f) { const sl = f > D.duerme; const out = [pp("r", [-1.8, -0.55, -2.3], RANDY, f, { expr: sl ? "happy" : "smile", blink: sl ? 1 : undefined, shadow: false, idle: 0.3 })];
      out.push(hud("en", f, TC("ESTA NOCHE…", "#1d1420"), 0.4, 0.6, pop(f, D.noche - 6)));
      if (sl) { out.push(hud("du", f, textCard("¡DUERME!", { size: 160, col: "#ffffff", bg: "#2f5a8a" }), -0.34, 0.6, pop(f, D.duerme))); out.push(fx("z", [-1.45, 1.4 + 0.05 * Math.sin(f / 10), -2.2], zzz(), 0.4 * pop(f, D.duerme + 4))); }
      return out; } },
];

export const shotAt = (f) => SHOTS.filter((s) => f >= s.a && f < s.b).pop() || SHOTS[SHOTS.length - 1];
export const camAt = (f) => { const s = shotAt(f); const c = camFromKeys(s.cam, f, { kicks: s.kicks || [] }); if (s.wobble) c.roll += wob(f, s.wobble).roll; return c; };
export const lightKey = (f) => shotAt(f).light;
export const dofAt = (f) => { const s = shotAt(f); const b = s.blur ? s.blur(f) : 0; if (b <= 0.5) return { cInf: 0 }; const c = camAt(f); return { cInf: b, focus: [c.pos[0], c.pos[1], c.pos[2] - 0.25] }; };
export const flashAt = (f) => { for (const Fl of [D.once, D.persona - 4, D.record, D.guiness + 20]) { const d = f - Fl; if (d >= 0 && d < 5) return [0.45, 0.3, 0.18, 0.08, 0.02][d]; } return 0; };
export const worldAt = (f, W) => { W.sr.sg.visible = true; const s = shotAt(f); if (s.world) s.world(f, W); };
export const actorsAt = (f) => shotAt(f).actors(f) || [];
