// char3d.js — Blocky Roblox R6-style 3D articulated characters for viral "En este pueblo..." Shorts.
// Clean matte-plastic geometry (beveled R6 torso, arms, legs, rounded-cube head), minimal expressive faces,
// lip-sync support, blocky hair & hats, and hand-held props (e.g. makePhoneProp()).
//   import { Char, P, makePhoneProp } from "./char3d.js";
//   const hero = new Char({ skin, hair:{style,col}, topCol, pants, shoes, hat, hatCol, glasses, mask });
//   Char.hideAll(); hero.set(f, { pos:[x,y,z], rot:0, pose:P.walk(f), expr:"smile", talk:0..3, look:[yaw,pitch] });
//   hero.hold("R", makePhoneProp(), [0, -0.02, 0.08], [0, 0, 0]);
// Units: metres. Height ≈ 1.62 m. rot = yaw in radians (0 = facing +z toward camera).
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { rbx, toon, scene } from "./engine.js";

const D2R = Math.PI / 180;
const rbox = (w, h, d, r = 0.025) =>
  new RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 2 - 0.002, h / 2 - 0.002, d / 2 - 0.002));
const mat = (hex, extra = {}) => (typeof rbx === "function" ? rbx(hex, null, extra) : toon(hex));
const mesh = (parent, geo, m, x = 0, y = 0, z = 0) => {
  const o = new THREE.Mesh(geo, m);
  o.position.set(x, y, z);
  o.castShadow = true;
  o.receiveShadow = true;
  parent.add(o);
  return o;
};
const grp = (parent, x = 0, y = 0, z = 0) => {
  const g = new THREE.Group();
  g.position.set(x, y, z);
  parent.add(g);
  return g;
};
const shade = (hex, k) => {
  const c = new THREE.Color(hex || "#888888");
  c.multiplyScalar(k);
  return "#" + c.getHexString();
};

// ---------------- minimal iconic Roblox-style faces ----------------
const faceCache = new Map();
const faceTex = (key, draw) => {
  let t = faceCache.get(key);
  if (t) return t;
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 440;
  const g = c.getContext("2d");
  draw(g);
  t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  faceCache.set(key, t);
  return t;
};

export const EXPR = {
  neutral: { eyes: "dot", brows: "none", mouth: "smile" },
  smile: { eyes: "dot", brows: "none", mouth: "smile" },
  happy: { eyes: "dot", brows: "up", mouth: "bigSmile" },
  grin: { eyes: "happy", brows: "none", mouth: "grin" },
  laugh: { eyes: "happy", brows: "up", mouth: "laugh" },
  shock: { eyes: "wide", brows: "high", mouth: "O" },
  wow: { eyes: "wide", brows: "high", mouth: "smileOpen" },
  worried: { eyes: "dot", brows: "worried", mouth: "wavy" },
  sad: { eyes: "dot", brows: "worried", mouth: "frown" },
  angry: { eyes: "dot", brows: "angry", mouth: "frown" },
  scream: { eyes: "wide", brows: "angry", mouth: "scream" },
  sly: { eyes: "half", brows: "sly", mouth: "smirk" },
  sleep: { eyes: "closed", brows: "none", mouth: "flat" },
  tired: { eyes: "half", brows: "worried", mouth: "flat" },
  cold: { eyes: "dot", brows: "worried", mouth: "chatter" },
};

const drawFace = (g, e, blink, talk, skin, blush) => {
  g.clearRect(0, 0, 512, 440);
  const ink = "#1e1e24", L = 178, R = 334, EY = 192;
  if (blush) {
    g.fillStyle = "rgba(244,120,130,0.40)";
    for (const x of [L - 52, R + 52]) {
      g.beginPath();
      g.ellipse(x, EY + 72, 34, 20, 0, 0, Math.PI * 2);
      g.fill();
    }
  }
  const eyes = blink ? "closed" : e.eyes;
  for (const x of [L, R]) {
    g.strokeStyle = ink;
    g.fillStyle = ink;
    g.lineCap = "round";
    if (eyes === "closed") {
      g.lineWidth = 14;
      g.beginPath();
      g.moveTo(x - 24, EY + 4);
      g.lineTo(x + 24, EY + 4);
      g.stroke();
    } else if (eyes === "happy") {
      g.lineWidth = 14;
      g.beginPath();
      g.arc(x, EY + 14, 26, 1.15 * Math.PI, 1.85 * Math.PI);
      g.stroke();
    } else if (eyes === "wide") {
      g.fillStyle = "#ffffff";
      g.lineWidth = 9;
      g.beginPath();
      g.ellipse(x, EY, 38, 44, 0, 0, Math.PI * 2);
      g.fill();
      g.stroke();
      g.fillStyle = ink;
      g.beginPath();
      g.arc(x, EY + 2, 16, 0, Math.PI * 2);
      g.fill();
      g.fillStyle = "#ffffff";
      g.beginPath();
      g.arc(x + 6, EY - 6, 5, 0, Math.PI * 2);
      g.fill();
    } else if (eyes === "half") {
      g.beginPath();
      g.roundRect(x - 16, EY - 14, 32, 34, 14);
      g.fill();
      g.fillStyle = skin;
      g.fillRect(x - 26, EY - 24, 52, 22);
      g.lineWidth = 10;
      g.beginPath();
      g.moveTo(x - 24, EY - 2);
      g.lineTo(x + 24, EY - 2);
      g.stroke();
    } else {
      // Classic clean Roblox pill/dot eyes
      g.beginPath();
      g.ellipse(x, EY, 17, 23, 0, 0, Math.PI * 2);
      g.fill();
      g.fillStyle = "rgba(255,255,255,0.65)";
      g.beginPath();
      g.arc(x + 5, EY - 7, 5, 0, Math.PI * 2);
      g.fill();
    }
  }
  // Brows (clean & minimal)
  const b = e.brows || "none";
  if (b !== "none") {
    g.lineWidth = 12;
    g.strokeStyle = ink;
    g.lineCap = "round";
    const brow = (x, s) => {
      let a = 0, dy = 0;
      const y = EY - 54;
      if (b === "up") dy = -8;
      if (b === "high") dy = -18;
      if (b === "worried") a = 0.34 * s;
      if (b === "angry") a = -0.38 * s;
      if (b === "sly") a = s < 0 ? -0.25 : 0.14;
      g.save();
      g.translate(x, y + dy);
      g.rotate(a);
      g.beginPath();
      g.moveTo(-26, 0);
      g.lineTo(26, 0);
      g.stroke();
      g.restore();
    };
    brow(L, -1);
    brow(R, 1);
  }
  // Mouth
  const MX = 256, MY = 292;
  g.strokeStyle = ink;
  g.lineWidth = 14;
  g.lineCap = "round";
  let m = e.mouth || "smile";
  if (talk > 0) m = "talk" + Math.min(3, Math.round(talk));
  const open = (w, h, teeth = false) => {
    g.fillStyle = "#561a24";
    g.beginPath();
    g.ellipse(MX, MY + 4, w, h, 0, 0, Math.PI * 2);
    g.fill();
    g.lineWidth = 10;
    g.stroke();
    if (teeth) {
      g.fillStyle = "#ffffff";
      g.fillRect(MX - w * 0.6, MY - h + 6, w * 1.2, Math.min(14, h * 0.36));
    }
    g.fillStyle = "#e3687a";
    g.beginPath();
    g.ellipse(MX, MY + h * 0.56, w * 0.5, h * 0.3, 0, 0, Math.PI);
    g.fill();
  };
  switch (m) {
    case "flat":
      g.beginPath(); g.moveTo(MX - 30, MY); g.lineTo(MX + 30, MY); g.stroke(); break;
    case "smile":
      g.beginPath(); g.arc(MX, MY - 36, 56, 0.24 * Math.PI, 0.76 * Math.PI); g.stroke(); break;
    case "bigSmile":
      g.beginPath(); g.arc(MX, MY - 32, 64, 0.16 * Math.PI, 0.84 * Math.PI); g.stroke(); break;
    case "smirk":
      g.beginPath(); g.moveTo(MX - 28, MY + 6); g.quadraticCurveTo(MX + 12, MY + 10, MX + 38, MY - 14); g.stroke(); break;
    case "frown":
      g.beginPath(); g.arc(MX, MY + 48, 48, 1.22 * Math.PI, 1.78 * Math.PI); g.stroke(); break;
    case "wavy":
      g.beginPath(); g.moveTo(MX - 38, MY);
      for (let i = 0; i <= 4; i++) g.lineTo(MX - 38 + i * 19, MY + (i % 2 ? -10 : 8));
      g.stroke(); break;
    case "chatter":
      g.fillStyle = "#ffffff"; g.fillRect(MX - 36, MY - 12, 72, 24);
      g.strokeRect(MX - 36, MY - 12, 72, 24);
      g.beginPath(); g.moveTo(MX - 36, MY); g.lineTo(MX + 36, MY); g.stroke(); break;
    case "grin":
      g.fillStyle = "#ffffff";
      g.beginPath(); g.moveTo(MX - 52, MY - 14); g.quadraticCurveTo(MX, MY + 48, MX + 52, MY - 14);
      g.closePath(); g.fill(); g.lineWidth = 10; g.stroke(); break;
    case "smileOpen": open(34, 24, true); break;
    case "laugh": open(44, 34, true); break;
    case "O": open(22, 30, false); break;
    case "scream": open(44, 46, true); break;
    case "talk1": open(22, 12, false); break;
    case "talk2": open(30, 22, true); break;
    case "talk3": open(38, 32, true); break;
    default:
      g.beginPath(); g.arc(MX, MY - 36, 56, 0.24 * Math.PI, 0.76 * Math.PI); g.stroke();
  }
};

// ---------------- built-in smartphone prop (matches reference video) ----------------
let phoneTexCache = null;
const makePhoneScreenTex = () => {
  if (phoneTexCache) return phoneTexCache;
  const c = document.createElement("canvas");
  c.width = 160;
  c.height = 256;
  const g = c.getContext("2d");
  // Mini bright pastel street scene inside the phone screen
  const sky = g.createLinearGradient(0, 0, 0, 150);
  sky.addColorStop(0, "#75c2ff");
  sky.addColorStop(1, "#dff2ff");
  g.fillStyle = sky;
  g.fillRect(0, 0, 160, 150);
  // Mini snowy peaks
  g.fillStyle = "#eef6ff";
  g.beginPath(); g.moveTo(0, 140); g.lineTo(35, 82); g.lineTo(75, 140); g.fill();
  g.beginPath(); g.moveTo(95, 140); g.lineTo(132, 86); g.lineTo(165, 140); g.fill();
  // Mini pastel skyscrapers
  const towers = [
    [22, 72, 26, 78, "#b59ae6"],
    [54, 46, 30, 104, "#f5f7fb"],
    [88, 80, 24, 70, "#85bce6"],
    [116, 58, 28, 92, "#f29ba2"],
  ];
  for (const [x, y, w, h, col] of towers) {
    g.fillStyle = col;
    g.fillRect(x, y, w, h);
    g.fillStyle = "rgba(255,255,255,0.65)";
    for (let r = y + 6; r < y + h - 8; r += 9)
      for (let q = x + 4; q < x + w - 5; q += 7) g.fillRect(q, r, 4, 5);
  }
  // Mini road & crosswalk
  g.fillStyle = "#cbd2dc";
  g.fillRect(0, 150, 160, 106);
  g.fillStyle = "#4d5058";
  g.beginPath(); g.moveTo(58, 150); g.lineTo(102, 150); g.lineTo(138, 256); g.lineTo(22, 256); g.fill();
  g.fillStyle = "#f2cb50";
  g.fillRect(78, 174, 4, 18);
  g.fillRect(77, 210, 6, 24);
  // Mini colorful houses
  g.fillStyle = "#e8c86a"; g.fillRect(0, 130, 34, 42);
  g.fillStyle = "#d95b4e"; g.fillRect(126, 132, 34, 40);
  // Mini blocky dots (characters)
  g.fillStyle = "#f4cb42"; g.fillRect(42, 192, 18, 22);
  g.fillStyle = "#4da6e8"; g.fillRect(100, 188, 18, 22);
  g.fillStyle = "#f28da2"; g.fillRect(68, 204, 18, 22);
  phoneTexCache = new THREE.CanvasTexture(c);
  phoneTexCache.colorSpace = THREE.SRGBColorSpace;
  return phoneTexCache;
};

/** Returns a sleek blocky smartphone prop facing +z (toward camera when held out front). */
export const makePhoneProp = () => {
  const g = new THREE.Group();
  const body = new THREE.Mesh(rbox(0.28, 0.44, 0.036, 0.016), mat("#242936", { roughness: 0.45 }));
  body.castShadow = true;
  body.receiveShadow = true;
  g.add(body);
  const screen = new THREE.Mesh(
    new THREE.PlaneGeometry(0.238, 0.382),
    new THREE.MeshBasicMaterial({ map: makePhoneScreenTex() })
  );
  screen.position.set(0, 0, 0.02);
  screen.userData.kind = "noink";
  g.add(screen);
  return g;
};

// ---------------- poses (all angles in degrees) ----------------
const base = () => ({
  torso: [0, 0, 0],
  head: [0, 0, 0],
  armL: [0, 6, 0, 4],
  armR: [0, 6, 0, 4],
  legL: [0, 0, 0],
  legR: [0, 0, 0],
  hipY: 0,
  root: [0, 0],
});
const mix = (a, b, t) => {
  const o = {};
  for (const k in a) {
    o[k] = Array.isArray(a[k])
      ? a[k].map((v, i) => v + ((b[k] ? b[k][i] : v) - v) * t)
      : a[k] + ((b[k] ?? a[k]) - a[k]) * t;
  }
  return o;
};
const with_ = (o) => ({ ...base(), ...o });

export const P = {
  stand: () => base(),
  idle: (f = 0) =>
    with_({
      torso: [1.2 * Math.sin(f / 26), 0, 0.8 * Math.sin(f / 32)],
      head: [2.5 * Math.sin(f / 40), 0, 0],
      armL: [2 * Math.sin(f / 26), 6, 0, 4],
      armR: [-2 * Math.sin(f / 26), 6, 0, 4],
    }),
  walk: (f = 0, speed = 1) => {
    const s = Math.sin((f / 30) * Math.PI * 2 * 1.6 * speed);
    const c = Math.cos((f / 30) * Math.PI * 2 * 1.6 * speed);
    return with_({
      torso: [2, 0, 0],
      armL: [-32 * s, 6, 0, 8],
      armR: [32 * s, 6, 0, 8],
      legL: [30 * s, 0, 0],
      legR: [-30 * s, 0, 0],
      hipY: 0.025 * Math.abs(s),
    });
  },
  run: (f = 0) => {
    const s = Math.sin((f / 30) * Math.PI * 2 * 2.7);
    return with_({
      torso: [10, 0, 0],
      armL: [-58 * s, 10, 0, 35],
      armR: [58 * s, 10, 0, 35],
      legL: [52 * s, 0, Math.max(0, -35 * s)],
      legR: [-52 * s, 0, Math.max(0, 35 * s)],
      hipY: 0.06 * Math.abs(s),
    });
  },
  holdFront: (f = 0, walkSpeed = 0) => {
    const s = walkSpeed ? Math.sin((f / 30) * Math.PI * 2 * 1.35 * walkSpeed) : 0;
    const bob = Math.sin(f / 16) * 1.5;
    return with_({
      torso: [1.5, 0, 0],
      head: [2 * Math.sin(f / 38), 1.5, 0],
      armL: [38 + bob, -15, 0, 28],
      armR: [38 + bob, -15, 0, 28],
      legL: [24 * s, 0, 0],
      legR: [-24 * s, 0, 0],
      hipY: 0.02 * Math.abs(s),
    });
  },
  sit: (o = {}) =>
    with_({ legL: [88, 3, 2], legR: [88, -3, 2], hipY: -0.34, armL: [20, 8, 0, 22], armR: [20, 8, 0, 22], ...o }),
  lie: (o = {}) => with_({ root: [-90, 0], head: [0, 30, 0], armL: [0, 5, 0, 2], armR: [0, 5, 0, 2], ...o }),
  point: (side = "R") => with_({ [side === "R" ? "armR" : "armL"]: [88, 8, 0, 0], head: [side === "R" ? -10 : 10, 0, 0] }),
  up: () => with_({ armL: [168, 12, 0, 4], armR: [168, 12, 0, 4] }),
  cheer: () => with_({ armL: [152, 34, 0, 12], armR: [152, 34, 0, 12], head: [0, -8, 0] }),
  wave: (f = 0) => with_({ armR: [152, 26 + 14 * Math.sin(f / 3), 0, 20] }),
  hold: () => with_({ armL: [58, -14, 0, 38], armR: [58, -14, 0, 38] }),
  holdUp: () => with_({ armL: [160, 18, 0, 16], armR: [160, 18, 0, 16] }),
  headScratch: () => with_({ armR: [148, 34, 0, 108], head: [0, 6, -6] }),
  handsHead: () => with_({ armL: [148, 38, 0, 118], armR: [148, 38, 0, 118], head: [0, 6, 0] }),
  shrug: () => with_({ armL: [20, 40, 0, 60], armR: [20, 40, 0, 60], head: [0, 0, 6] }),
  kick: () => with_({ torso: [-12, 0, 0], legR: [85, 0, 0], legL: [-8, 0, 0], armL: [35, 42, 0, 12], armR: [-25, 34, 0, 8] }),
  hammer: (f = 0) => with_({ armR: [100 + 48 * Math.max(0, Math.sin(f / 3)), 8, 0, 40], torso: [6, 0, 0] }),
  reach: (side = "R", fwd = 60, out = 8, el = 8) => with_({ [side === "R" ? "armR" : "armL"]: [fwd, out, 0, el], torso: [8, 0, 0] }),
  mix,
  with: with_,
};

// ---------------- R6 Blocky Character ----------------
const ALL = [];
export class Char {
  constructor(look = {}, parent = scene) {
    const L = {
      skin: "#ecc29b",
      hair: { style: "short", col: "#5a3a22" },
      top: "tee",
      topCol: "#4da6e8",
      pants: "#3a4575",
      shoes: "#2a2d3a",
      ...look,
    };
    this.L = L;
    this.root = grp(parent);
    this.root.visible = false;
    ALL.push(this);

    const skinM = mat(L.skin, { roughness: 0.72 });
    const topM = mat(L.topCol, { roughness: 0.76 });
    const pantsM = mat(L.pants, { roughness: 0.82 });
    const shoesM = mat(L.shoes, { roughness: 0.8 });
    const sleeveM = L.longSleeve ? topM : skinM;

    // Hips anchor at y=0.62 (leg height = 0.62 -> feet sit squarely at y=0)
    this.hips = grp(this.root, 0, 0.62, 0);

    // Blocky R6 Legs (chunky beveled rectangular blocks)
    this.leg = {};
    for (const s of [-1, 1]) {
      const k = s < 0 ? "L" : "R";
      const hip = grp(this.hips, s * 0.125, -0.02, 0);
      mesh(hip, rbox(0.22, 0.34, 0.24, 0.024), L.shorts ? pantsM : pantsM, 0, -0.15, 0);
      const knee = grp(hip, 0, -0.31, 0);
      mesh(knee, rbox(0.215, 0.24, 0.235, 0.022), L.shorts ? skinM : pantsM, 0, -0.11, 0);
      mesh(knee, rbox(0.22, 0.08, 0.25, 0.02), L.shorts ? shoesM : shade(L.pants, 0.88) === L.pants ? pantsM : mat(shade(L.pants, 0.88)), 0, -0.25, 0.006);
      this.leg[k] = { hip, knee };
    }

    // Blocky R6 Torso (wide rectangular brick matching reference screenshot)
    this.torso = grp(this.hips, 0, 0.0, 0);
    mesh(this.torso, rbox(0.49, 0.56, 0.26, 0.028), topM, 0, 0.28, 0);
    if (L.top === "hoodie") {
      mesh(this.torso, rbox(0.34, 0.08, 0.22, 0.02), mat(shade(L.topCol, 0.88)), 0, 0.57, -0.03);
      mesh(this.torso, rbox(0.26, 0.14, 0.024, 0.01), mat(shade(L.topCol, 0.84)), 0, 0.14, 0.13);
    }
    if (L.top === "pyjama") {
      for (const y of [0.14, 0.28, 0.42]) {
        mesh(this.torso, rbox(0.04, 0.04, 0.02, 0.01), mat("#ffffff"), 0, y, 0.135);
      }
    }
    if (L.belly) {
      mesh(this.torso, rbox(0.42, 0.34, 0.14, 0.04), topM, 0, 0.22, 0.12);
    }

    // Neck (very short subtle connector)
    this.neck = grp(this.torso, 0, 0.56, 0);
    this.head = grp(this.neck, 0, 0.19, 0);

    // Classic blocky rounded-cube Roblox head (NO ears, NO nose — clean silhouette!)
    const headCol = L.mask ? mat(L.mask) : skinM;
    mesh(this.head, rbox(0.38, 0.36, 0.34, 0.082), headCol, 0, 0, 0);

    // Crisp front face decal plane
    this.faceMat = new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, alphaTest: 0.02 });
    this.face = new THREE.Mesh(new THREE.PlaneGeometry(0.34, 0.29), this.faceMat);
    this.face.position.set(0, -0.005, 0.173);
    this.face.userData.kind = "noink";
    this.face.renderOrder = 2;
    this.head.add(this.face);

    // Blocky layered Roblox Hair styles (matching the flat-top & fringe blocks in the reference!)
    const hcol = mat(L.hair?.col || "#5a3a22", { roughness: 0.84 });
    const st = L.hair?.style || "short";
    if (st !== "none" && st !== "bald" && !L.mask) {
      // Main blocky hair crown sitting flush over the top & back of the head
      mesh(this.head, rbox(0.41, 0.13, 0.37, 0.03), hcol, 0, 0.155, -0.01);
      if (st === "short" || st === "fringe" || st === "side") {
        // Crisp flat back slab + clean brow bangs
        mesh(this.head, rbox(0.40, 0.24, 0.14, 0.025), hcol, 0, 0.04, -0.12);
        const fx = st === "side" ? -0.04 : 0;
        const fw = st === "side" ? 0.32 : 0.39;
        mesh(this.head, rbox(fw, 0.085, 0.09, 0.02), hcol, fx, 0.125, 0.145);
      } else if (st === "spiky") {
        mesh(this.head, rbox(0.40, 0.22, 0.14, 0.025), hcol, 0, 0.05, -0.12);
        for (let i = 0; i < 4; i++) {
          mesh(this.head, rbox(0.09, 0.12, 0.12, 0.018), hcol, -0.13 + i * 0.087, 0.24, 0.02 + (i % 2) * 0.05);
        }
      } else if (st === "bob" || st === "long") {
        const lh = st === "long" ? 0.44 : 0.28;
        const ly = st === "long" ? -0.04 : 0.02;
        mesh(this.head, rbox(0.42, lh, 0.18, 0.028), hcol, 0, ly, -0.11);
        for (const s of [-1, 1]) {
          mesh(this.head, rbox(0.08, lh * 0.9, 0.22, 0.02), hcol, s * 0.19, ly, -0.01);
        }
        mesh(this.head, rbox(0.39, 0.085, 0.08, 0.02), hcol, 0, 0.125, 0.15);
      } else if (st === "ponytail") {
        mesh(this.head, rbox(0.40, 0.24, 0.14, 0.025), hcol, 0, 0.04, -0.12);
        mesh(this.head, rbox(0.14, 0.26, 0.12, 0.03), hcol, 0, 0.0, -0.22);
      }
    }

    // Blocky Hats
    if (L.hat === "helmet") {
      mesh(this.head, rbox(0.43, 0.16, 0.39, 0.04), mat(L.hatCol || "#f2c13a"), 0, 0.16, 0);
      mesh(this.head, rbox(0.49, 0.035, 0.46, 0.015), mat(L.hatCol || "#f2c13a"), 0, 0.09, 0.03);
    }
    if (L.hat === "cap") {
      mesh(this.head, rbox(0.41, 0.14, 0.38, 0.035), mat(L.hatCol || "#c0302a"), 0, 0.16, -0.01);
      mesh(this.head, rbox(0.34, 0.035, 0.20, 0.012), mat(L.hatCol || "#c0302a"), 0, 0.10, 0.22);
    }
    if (L.hat === "beanie") {
      mesh(this.head, rbox(0.42, 0.19, 0.39, 0.055), mat(L.hatCol || "#363c48"), 0, 0.17, 0);
      mesh(this.head, rbox(0.44, 0.075, 0.41, 0.02), mat(shade(L.hatCol || "#363c48", 0.85)), 0, 0.105, 0);
    }
    if (L.glasses) {
      const gm = mat("#1f2028", { roughness: 0.35 });
      for (const s of [-1, 1]) {
        const ring = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.085, 0.02), gm);
        ring.position.set(s * 0.078, 0.02, 0.178);
        this.head.add(ring);
      }
      mesh(this.head, new THREE.BoxGeometry(0.05, 0.02, 0.02), gm, 0, 0.025, 0.178);
    }

    // Blocky R6 Arms (wide shirt sleeve upper block + skin lower arm/hand block!)
    this.arm = {};
    for (const s of [-1, 1]) {
      const k = s < 0 ? "L" : "R";
      const sh = grp(this.torso, s * 0.355, 0.49, 0);
      // Upper arm (solid blocky sleeve matching torso)
      mesh(sh, rbox(0.21, 0.28, 0.23, 0.024), topM, 0, -0.09, 0);
      // Elbow pivot
      const el = grp(sh, 0, -0.23, 0);
      mesh(el, rbox(0.195, 0.28, 0.215, 0.024), sleeveM, 0, -0.12, 0);
      const hand = grp(el, 0, -0.24, 0);
      const grip = grp(hand, 0, -0.02, 0.08);
      this.arm[k] = { sh, el, hand, grip };
    }
  }

  static hideAll() {
    for (const c of ALL) c.root.visible = false;
  }

  set(f, o = {}) {
    const r = this.root;
    r.visible = true;
    const pos = Array.isArray(o.pos) && o.pos.length >= 3 ? o.pos : [0, 0, 0];
    r.position.set(pos[0], pos[1], pos[2]);
    r.rotation.set(0, o.rot || 0, 0);
    r.scale.setScalar(o.scale || 1);

    const p = { ...base(), ...(o.pose || P.idle(f)) };
    r.rotation.x = p.root[0] * D2R;
    r.rotation.z = p.root[1] * D2R;
    this.hips.position.y = 0.62 + p.hipY;
    this.torso.rotation.set(p.torso[0] * D2R, p.torso[1] * D2R, p.torso[2] * D2R);

    const lk = o.look || [0, 0];
    this.head.rotation.set((p.head[1] + lk[1]) * D2R, (p.head[0] + lk[0]) * D2R, p.head[2] * D2R, "YXZ");

    for (const k of ["L", "R"]) {
      const a = p["arm" + k], s = k === "L" ? -1 : 1, A = this.arm[k];
      A.sh.rotation.set(-a[0] * D2R, a[2] * D2R * s, a[1] * D2R * s, "XZY");
      A.el.rotation.set(-a[3] * D2R, 0, 0);
      const l = p["leg" + k], G = this.leg[k];
      G.hip.rotation.set(-l[0] * D2R, 0, l[1] * D2R * s);
      G.knee.rotation.set(l[2] * D2R, 0, 0);
    }

    const e = typeof o.expr === "object" ? o.expr : EXPR[o.expr || "smile"] || EXPR.smile;
    const blink = o.blink ?? ((f % 103) < 3);
    const talk = o.talk || 0;
    const key = [e.eyes, e.brows, e.mouth, blink ? 1 : 0, Math.round(talk), o.blush ? 1 : 0, this.L.skin].join("|");
    this.faceMat.map = faceTex(key, (g) => drawFace(g, e, blink, talk, this.L.skin, o.blush));
    this.faceMat.needsUpdate = true;
    r.updateMatrixWorld(true);
    return this;
  }

  hand(k = "R") {
    return this.arm[k].grip.getWorldPosition(new THREE.Vector3());
  }

  hold(k, obj, off = [0, 0, 0], rot = [0, 0, 0]) {
    if (obj.parent !== this.arm[k].grip) this.arm[k].grip.add(obj);
    obj.position.set(...off);
    obj.rotation.set(...rot);
    obj.visible = true;
    return obj;
  }

  /** Attach a centered prop (like a phone or sign) directly to the torso front so both hands frame it cleanly. */
  holdChest(obj, off = [0, 0.24, 0.34], rot = [0, 0, 0]) {
    if (obj.parent !== this.torso) this.torso.add(obj);
    obj.position.set(...off);
    obj.rotation.set(...rot);
    obj.visible = true;
    return obj;
  }

  headPos() {
    return this.head.getWorldPosition(new THREE.Vector3());
  }
}
