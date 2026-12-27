// char3d.js — real 3D articulated cartoon characters (chunky toy style), posable, with face expressions,
// lip-sync, props in the hands, and any camera angle (front, side, back, top).
//   import { Char, P } from "./char3d.js";
//   const pepe = new Char({ skin, hair:{style,col}, top, topCol, pants, shoes, hat, hatCol, glasses, mask });
//   // every frame (worldAt):  Char.hideAll();  pepe.set(f, { pos:[x,y,z], rot:0, pose:P.walk(f), expr:"smile", talk:0..3, look:[yaw,pitch] });
//   pepe.hand("R") -> THREE.Vector3 world position of the right hand;  pepe.hold("R", object3d) parents a prop to the hand.
// Units: metres. Height ≈ 1.55 m. rot = yaw in radians (0 = facing +z, i.e. toward a camera placed at +z).
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { toon, scene } from "./engine.js";

const D2R = Math.PI / 180;
const rbox = (w, h, d, r = 0.04) => new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2 - 0.001, h / 2 - 0.001, d / 2 - 0.001));
const mesh = (parent, geo, mat, x = 0, y = 0, z = 0) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; parent.add(m); return m; };
const grp = (parent, x = 0, y = 0, z = 0) => { const g = new THREE.Group(); g.position.set(x, y, z); parent.add(g); return g; };
const shade = (hex, k) => { const c = new THREE.Color(hex || "#888888"); c.multiplyScalar(k); return "#" + c.getHexString(); };

const faceCache = new Map();
const faceTex = (key, draw) => {
  let t = faceCache.get(key); if (t) return t;
  const c = document.createElement("canvas"); c.width = 512; c.height = 376; const g = c.getContext("2d");
  draw(g); t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; faceCache.set(key, t); return t;
};
export const EXPR = {
  neutral: { eyes: "open", brows: "flat", mouth: "flat" },
  smile: { eyes: "open", brows: "up", mouth: "smile" },
  happy: { eyes: "open", brows: "up", mouth: "smile" },
  grin: { eyes: "happy", brows: "up", mouth: "grin" },
  laugh: { eyes: "happy", brows: "up", mouth: "laugh" },
  shock: { eyes: "wide", brows: "high", mouth: "O" },
  wow: { eyes: "wide", brows: "high", mouth: "smileOpen" },
  worried: { eyes: "open", brows: "worried", mouth: "wavy" },
  sad: { eyes: "half", brows: "worried", mouth: "frown" },
  angry: { eyes: "open", brows: "angry", mouth: "shout" },
  scream: { eyes: "wide", brows: "angry", mouth: "scream" },
  sly: { eyes: "half", brows: "sly", mouth: "smirk" },
  sleep: { eyes: "closed", brows: "flat", mouth: "flat" },
  tired: { eyes: "half", brows: "worried", mouth: "flat" },
  cold: { eyes: "open", brows: "worried", mouth: "chatter" },
};
const drawFace = (g, e, blink, talk, skin, blush) => {
  g.clearRect(0, 0, 512, 376);
  const ink = "#1d1420", L = 168, R = 344, EY = 128;
  if (blush) { g.fillStyle = "rgba(240,110,110,0.35)"; for (const x of [L - 50, R + 50]) { g.beginPath(); g.ellipse(x, EY + 90, 40, 22, 0, 0, 7); g.fill(); } }
  const eyes = blink ? "closed" : e.eyes;
  for (const x of [L, R]) {
    g.lineWidth = 12; g.strokeStyle = ink; g.lineCap = "round";
    if (eyes === "closed") { g.beginPath(); g.arc(x, EY - 10, 36, 0.2 * Math.PI, 0.8 * Math.PI); g.stroke(); continue; }
    if (eyes === "happy") { g.beginPath(); g.arc(x, EY + 20, 36, 1.15 * Math.PI, 1.85 * Math.PI); g.stroke(); continue; }
    const r = eyes === "wide" ? 60 : 50, ry = eyes === "half" ? r * 0.55 : r;
    g.fillStyle = "#ffffff"; g.beginPath(); g.ellipse(x, EY, r * 0.9, ry, 0, 0, 7); g.fill(); g.lineWidth = 6; g.stroke();
    g.fillStyle = ink; g.beginPath(); g.ellipse(x + 2, EY + (eyes === "half" ? 4 : 2), r * 0.42, Math.min(ry, r * 0.5), 0, 0, 7); g.fill();
    g.fillStyle = "#ffffff"; g.beginPath(); g.arc(x + 13, EY - 12, 9, 0, 7); g.fill();
    if (eyes === "half") { g.fillStyle = skin; g.fillRect(x - r - 4, EY - r - 10, 2 * r + 8, r * 0.75); g.lineWidth = 7; g.beginPath(); g.moveTo(x - r * 0.95, EY - ry * 0.55); g.lineTo(x + r * 0.95, EY - ry * 0.55); g.stroke(); }
  }
  g.lineWidth = 14; g.strokeStyle = ink;
  const brow = (x, s) => {
    const b = e.brows, y = EY - 72; let a = 0, dy = 0;
    if (b === "up") dy = -6; if (b === "high") dy = -16; if (b === "worried") a = 0.35 * s; if (b === "angry") a = -0.4 * s; if (b === "sly") a = s < 0 ? -0.3 : 0.15;
    g.save(); g.translate(x, y + dy); g.rotate(a); g.beginPath(); g.moveTo(-36, 0); g.quadraticCurveTo(0, -10, 36, 0); g.stroke(); g.restore();
  };
  brow(L, -1); brow(R, 1);
  const MX = 256, MY = 292; g.lineWidth = 11; g.save(); g.translate(MX, MY); g.scale(1.45, 1.45); g.translate(-MX, -MY); g.strokeStyle = ink;
  let m = e.mouth; if (talk > 0) m = "talk" + Math.min(3, Math.round(talk));
  const open = (w, h, teeth) => { g.fillStyle = "#5a1a24"; g.beginPath(); g.ellipse(MX, MY, w, h, 0, 0, 7); g.fill(); g.stroke(); if (teeth) { g.fillStyle = "#ffffff"; g.fillRect(MX - w * 0.6, MY - h + 3, w * 1.2, Math.min(12, h * 0.4)); } g.fillStyle = "#e06070"; g.beginPath(); g.ellipse(MX, MY + h * 0.5, w * 0.55, h * 0.35, 0, 0, Math.PI); g.fill(); };
  switch (m) {
    case "flat": g.beginPath(); g.moveTo(MX - 22, MY); g.lineTo(MX + 22, MY); g.stroke(); break;
    case "smile": g.beginPath(); g.arc(MX, MY - 22, 30, 0.2 * Math.PI, 0.8 * Math.PI); g.stroke(); break;
    case "smirk": g.beginPath(); g.moveTo(MX - 22, MY + 2); g.quadraticCurveTo(MX + 8, MY + 8, MX + 26, MY - 8); g.stroke(); break;
    case "frown": g.beginPath(); g.arc(MX, MY + 26, 26, 1.2 * Math.PI, 1.8 * Math.PI); g.stroke(); break;
    case "wavy": g.beginPath(); g.moveTo(MX - 26, MY); for (let i = 0; i <= 4; i++) g.lineTo(MX - 26 + i * 13, MY + (i % 2 ? -6 : 4)); g.stroke(); break;
    case "chatter": g.fillStyle = "#ffffff"; g.fillRect(MX - 26, MY - 9, 52, 18); g.strokeRect(MX - 26, MY - 9, 52, 18); g.beginPath(); g.moveTo(MX - 26, MY); g.lineTo(MX + 26, MY); g.stroke(); break;
    case "grin": g.fillStyle = "#ffffff"; g.beginPath(); g.moveTo(MX - 34, MY - 12); g.quadraticCurveTo(MX, MY + 34, MX + 34, MY - 12); g.closePath(); g.fill(); g.stroke(); break;
    case "smileOpen": open(24, 20, true); break;
    case "laugh": open(30, 26, true); break;
    case "O": open(16, 22); break;
    case "shout": open(30, 22, true); break;
    case "scream": open(36, 36, true); break;
    case "talk1": open(16, 8); break;
    case "talk2": open(20, 15, true); break;
    case "talk3": open(24, 22, true); break;
    default: g.beginPath(); g.moveTo(MX - 22, MY); g.lineTo(MX + 22, MY); g.stroke();
  }
  g.restore();
};

const base = () => ({ torso: [0, 0, 0], head: [0, 0, 0], armL: [0, 8, 0, 8], armR: [0, 8, 0, 8], legL: [0, 0, 0], legR: [0, 0, 0], hipY: 0, root: [0, 0] });
const mix = (a, b, t) => { const o = {}; for (const k in a) o[k] = Array.isArray(a[k]) ? a[k].map((v, i) => v + ((b[k] ? b[k][i] : v) - v) * t) : a[k] + ((b[k] ?? a[k]) - a[k]) * t; return o; };
const with_ = (o) => ({ ...base(), ...o });
export const P = {
  stand: () => base(),
  idle: (f = 0) => with_({ torso: [1.5 * Math.sin(f / 25), 0, 1.2 * Math.sin(f / 31)], head: [3 * Math.sin(f / 40), 0, 0], armL: [2 * Math.sin(f / 25), 8, 0, 10], armR: [-2 * Math.sin(f / 25), 8, 0, 10] }),
  walk: (f = 0, speed = 1) => {
    const s = Math.sin((f / 30) * Math.PI * 2 * 1.6 * speed), c = Math.cos((f / 30) * Math.PI * 2 * 1.6 * speed);
    return with_({ torso: [4, 0, 0], armL: [-35 * s, 8, 0, 20], armR: [35 * s, 8, 0, 20], legL: [32 * s, 0, Math.max(0, -40 * c)], legR: [-32 * s, 0, Math.max(0, 40 * c)], hipY: -0.02 * Math.abs(c) });
  },
  run: (f = 0) => {
    const s = Math.sin((f / 30) * Math.PI * 2 * 2.6), c = Math.cos((f / 30) * Math.PI * 2 * 2.6);
    return with_({ torso: [14, 0, 0], armL: [-60 * s, 12, 0, 85], armR: [60 * s, 12, 0, 85], legL: [55 * s, 0, Math.max(10, -80 * c)], legR: [-55 * s, 0, Math.max(10, 80 * c)], hipY: 0.05 * Math.abs(s) });
  },
  sit: (o = {}) => with_({ legL: [88, 4, 88], legR: [88, -4, 88], hipY: -0.36, armL: [25, 8, 0, 40], armR: [25, 8, 0, 40], ...o }),
  lie: (o = {}) => with_({ root: [-90, 0], head: [0, 32, 0], armL: [0, 6, 0, 5], armR: [0, 6, 0, 5], ...o }),
  point: (side = "R") => with_({ [side === "R" ? "armR" : "armL"]: [85, 10, 0, 0], head: [side === "R" ? -10 : 10, 0, 0] }),
  up: () => with_({ armL: [170, 15, 0, 5], armR: [170, 15, 0, 5] }),
  cheer: () => with_({ armL: [150, 40, 0, 20], armR: [150, 40, 0, 20], head: [0, -10, 0] }),
  wave: (f = 0) => with_({ armR: [150, 30 + 15 * Math.sin(f / 3), 0, 30] }),
  hold: () => with_({ armL: [55, 18, 0, 45], armR: [55, 18, 0, 45] }),
  holdUp: () => with_({ armL: [160, 25, 0, 30], armR: [160, 25, 0, 30] }),
  headScratch: () => with_({ armR: [150, 40, 0, 120], head: [0, 8, -8] }),
  handsHead: () => with_({ armL: [150, 45, 0, 130], armR: [150, 45, 0, 130], head: [0, 8, 0] }),
  shrug: () => with_({ armL: [20, 45, 0, 90], armR: [20, 45, 0, 90], head: [0, 0, 8] }),
  kick: () => with_({ torso: [-15, 0, 0], legR: [95, 0, 0], legL: [-10, 0, 0], armL: [40, 50, 0, 20], armR: [-30, 40, 0, 10] }),
  hammer: (f = 0) => with_({ armR: [100 + 50 * Math.max(0, Math.sin(f / 3)), 10, 0, 60], torso: [8, 0, 0] }),
  reach: (side = "R", fwd = 60, out = 10, el = 10) => with_({ [side === "R" ? "armR" : "armL"]: [fwd, out, 0, el], torso: [10, 0, 0] }),
  mix, with: with_,
};

const ALL = [];
export class Char {
  constructor(look = {}, parent = scene) {
    const L = { skin: "#f0c8a0", hair: { style: "short", col: "#3a2418" }, top: "hoodie", topCol: "#3f7ad8", pants: "#2a3a5a", shoes: "#f4f4f4", ...look };
    this.L = L; this.root = grp(parent); this.root.visible = false; ALL.push(this);
    const skin = toon(L.skin), top = toon(L.topCol), pants = toon(L.pants), shoes = toon(L.shoes);
    const sleeve = L.short ? skin : top, leg = L.shorts ? skin : pants;
    this.hips = grp(this.root, 0, 0.72, 0);
    mesh(this.hips, rbox(0.36, 0.16, 0.22, 0.05), pants, 0, -0.02, 0);
    this.leg = {};
    for (const s of [-1, 1]) {
      const k = s < 0 ? "L" : "R", hip = grp(this.hips, s * 0.1, -0.06, 0);
      mesh(hip, rbox(0.15, 0.34, 0.17, 0.05), L.shorts ? pants : leg, 0, -0.15, 0);
      const knee = grp(hip, 0, -0.32, 0);
      mesh(knee, rbox(0.14, 0.3, 0.15, 0.05), leg, 0, -0.14, 0);
      mesh(knee, rbox(0.15, 0.09, 0.24, 0.04), shoes, 0, -0.31, 0.04);
      this.leg[k] = { hip, knee };
    }
    this.torso = grp(this.hips, 0, 0.04, 0);
    mesh(this.torso, rbox(0.42, 0.46, 0.26, 0.09), top, 0, 0.24, 0);
    if (L.top === "hoodie") {
      mesh(this.torso, rbox(0.3, 0.06, 0.2, 0.03), toon(shade(L.topCol, 0.85)), 0, 0.48, -0.03);
      mesh(this.torso, new THREE.BoxGeometry(0.2, 0.1, 0.02), toon(shade(L.topCol, 0.82)), 0, 0.12, 0.13);
    }
    if (L.top === "pyjama") for (const y of [0.1, 0.22, 0.34]) mesh(this.torso, new THREE.SphereGeometry(0.018, 8, 6), toon("#ffffff"), 0, y, 0.135);
    if (L.belly) mesh(this.torso, new THREE.SphereGeometry(0.2, 16, 12), top, 0, 0.18, 0.06).scale.set(1, 0.9, 0.7);
    this.neck = grp(this.torso, 0, 0.5, 0);
    mesh(this.neck, new THREE.CylinderGeometry(0.06, 0.07, 0.08, 10), skin, 0, 0.03, 0);
    this.head = grp(this.neck, 0, 0.2, 0);
    const HR = 0.21;
    mesh(this.head, new THREE.SphereGeometry(HR, 28, 20), L.mask ? toon(L.mask) : skin, 0, 0, 0).scale.set(1.0, 0.98, 0.95);
    for (const s of [-1, 1]) mesh(this.head, new THREE.SphereGeometry(0.045, 10, 8), L.mask ? toon(L.mask) : skin, s * 0.195, -0.01, 0).scale.set(0.6, 1, 0.9);
    mesh(this.head, new THREE.SphereGeometry(0.026, 10, 8), L.mask ? toon(L.mask) : toon(shade(L.skin, 0.93)), 0, -0.018, 0.2);
    this.faceMat = new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, alphaTest: 0.02 });
    const fg = new THREE.SphereGeometry(HR * 1.012, 32, 16, Math.PI * 0.5 - 0.72, 1.44, Math.PI * 0.5 - 0.5, 1.05);
    this.face = new THREE.Mesh(fg, this.faceMat); this.face.scale.set(1.0, 0.98, 0.95); this.face.userData.kind = "noink"; this.face.renderOrder = 2; this.head.add(this.face);
    const hcol = toon(L.hair?.col || "#3a2418");
    const st = L.hair?.style || "short";
    if (st !== "none" && st !== "bald" && !L.mask) {
      const cap = mesh(this.head, new THREE.SphereGeometry(HR * 1.06, 24, 14, 0, Math.PI * 2, 0, Math.PI * 0.5), hcol, 0, 0.0, -0.025);
      cap.rotation.x = -0.62;
      if (st === "short" || st === "spiky") { const fr = mesh(this.head, rbox(0.3, 0.06, 0.07, 0.03), hcol, 0, 0.165, 0.11); fr.rotation.x = -0.7; }
      if (st === "spiky") for (let i = 0; i < 6; i++) mesh(this.head, new THREE.ConeGeometry(0.05, 0.12, 6), hcol, -0.12 + i * 0.05, 0.19, -0.02 + (i % 2) * 0.05);
      if (st === "bob" || st === "long") { mesh(this.head, rbox(0.44, st === "long" ? 0.42 : 0.26, 0.3, 0.1), hcol, 0, st === "long" ? -0.08 : 0.0, -0.08); }
      if (st === "ponytail") mesh(this.head, new THREE.SphereGeometry(0.08, 10, 8), hcol, 0, 0.05, -0.22).scale.set(1, 1.4, 1);
    }
    if (L.hat === "helmet") { mesh(this.head, new THREE.SphereGeometry(HR * 1.1, 24, 12, 0, Math.PI * 2, 0, Math.PI * 0.5), toon(L.hatCol || "#f2c13a"), 0, 0.09, -0.01); mesh(this.head, new THREE.CylinderGeometry(HR * 1.22, HR * 1.22, 0.025, 24), toon(L.hatCol || "#f2c13a"), 0, 0.1, 0.02); }
    if (L.hat === "cap") { mesh(this.head, new THREE.SphereGeometry(HR * 1.08, 24, 12, 0, Math.PI * 2, 0, Math.PI * 0.5), toon(L.hatCol || "#c0302a"), 0, 0.08, 0); mesh(this.head, rbox(0.26, 0.03, 0.16, 0.01), toon(L.hatCol || "#c0302a"), 0, 0.05, 0.24); }
    if (L.hat === "beanie") mesh(this.head, new THREE.SphereGeometry(HR * 1.09, 24, 12, 0, Math.PI * 2, 0, Math.PI * 0.5), toon(L.hatCol || "#3a4048"), 0, 0.07, 0);
    if (L.glasses) for (const s of [-1, 1]) { const r = new THREE.Mesh(new THREE.TorusGeometry(0.055, 0.012, 6, 16), toon("#1d1420")); r.position.set(s * 0.075, 0.035, 0.19); this.head.add(r); }
    this.arm = {};
    for (const s of [-1, 1]) {
      const k = s < 0 ? "L" : "R", sh = grp(this.torso, s * 0.27, 0.42, 0);
      mesh(sh, new THREE.SphereGeometry(0.075, 12, 10), sleeve === skin ? top : sleeve, 0, 0, 0);
      mesh(sh, rbox(0.12, 0.28, 0.13, 0.05), sleeve, 0, -0.13, 0);
      const el = grp(sh, 0, -0.27, 0);
      mesh(el, rbox(0.11, 0.24, 0.12, 0.05), L.short ? skin : sleeve, 0, -0.11, 0);
      const hand = grp(el, 0, -0.27, 0);
      mesh(hand, new THREE.SphereGeometry(0.07, 14, 10), skin, 0, 0, 0).scale.set(0.95, 1.05, 0.9);
      mesh(hand, new THREE.SphereGeometry(0.03, 8, 6), skin, s * -0.05, 0.02, 0.03);
      const grip = grp(hand, 0, -0.03, 0.04);
      this.arm[k] = { sh, el, hand, grip };
    }
  }
  static hideAll() { for (const c of ALL) c.root.visible = false; }
  set(f, o = {}) {
    const r = this.root; r.visible = true;
    const pos = Array.isArray(o.pos) && o.pos.length >= 3 ? o.pos : [0, 0, 0];
    r.position.set(pos[0], pos[1], pos[2]); r.rotation.set(0, o.rot || 0, 0); r.scale.setScalar(o.scale || 1);
    const p = { ...base(), ...(o.pose || P.idle(f)) };
    r.rotation.x = p.root[0] * D2R; r.rotation.z = p.root[1] * D2R;
    this.hips.position.y = 0.72 + p.hipY;
    this.torso.rotation.set(p.torso[0] * D2R, p.torso[1] * D2R, p.torso[2] * D2R);
    const lk = o.look || [0, 0];
    this.head.rotation.set((p.head[1] + lk[1]) * D2R, (p.head[0] + lk[0]) * D2R, p.head[2] * D2R, "YXZ");
    for (const k of ["L", "R"]) {
      const a = p["arm" + k], s = k === "L" ? -1 : 1, A = this.arm[k];
      A.sh.rotation.set(-a[0] * D2R, a[2] * D2R * s, a[1] * D2R * s, "XZY");
      A.el.rotation.set(-a[3] * D2R, 0, 0);
      const l = p["leg" + k], G = this.leg[k];
      G.hip.rotation.set(-l[0] * D2R, 0, l[1] * D2R * s); G.knee.rotation.set(l[2] * D2R, 0, 0);
    }
    const e = typeof o.expr === "object" ? o.expr : EXPR[o.expr || "neutral"] || EXPR.neutral;
    const blink = o.blink ?? ((f % 97) < 3);
    const talk = o.talk || 0;
    const key = [e.eyes, e.brows, e.mouth, blink ? 1 : 0, Math.round(talk), o.blush ? 1 : 0, this.L.skin].join("|");
    this.faceMat.map = faceTex(key, (g) => drawFace(g, e, blink, talk, this.L.skin, o.blush)); this.faceMat.needsUpdate = true;
    r.updateMatrixWorld(true);
    return this;
  }
  hand(k = "R") { return this.arm[k].grip.getWorldPosition(new THREE.Vector3()); }
  hold(k, obj, off = [0, 0, 0], rot = [0, 0, 0]) {
    if (obj.parent !== this.arm[k].grip) this.arm[k].grip.add(obj);
    obj.position.set(...off); obj.rotation.set(...rot); obj.visible = true; return obj;
  }
  headPos() { return this.head.getWorldPosition(new THREE.Vector3()); }
}
