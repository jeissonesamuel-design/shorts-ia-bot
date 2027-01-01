import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { ShaderPass } from "three/addons/postprocessing/ShaderPass.js";

import { PLAN } from "./story.js";
import { WO } from "./data.js";

const qs = new URLSearchParams(location.search);
const W = +(qs.get("w") || 720), H = +(qs.get("h") || 1280);
const R = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
R.setSize(W, H); R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFSoftShadowMap;
R.toneMapping = THREE.NoToneMapping; document.body.appendChild(R.domElement);

let seed = 5; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
const M = (c, o = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.65, ...o });
const G = (c, i = 3) => new THREE.MeshStandardMaterial({ color: "#000", emissive: c, emissiveIntensity: i });
const tex = (w, h, fn, rx = 1, ry = 1) => { const c = document.createElement("canvas"); c.width = w; c.height = h; fn(c.getContext("2d"), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx, ry); t.anisotropy = 8; return t; };
const bricks = (a, mort, rx, ry) => tex(256, 256, (g) => { g.fillStyle = mort; g.fillRect(0, 0, 256, 256); for (let r = 0; r < 8; r++) for (let k = -1; k < 4; k++) { g.fillStyle = a; g.globalAlpha = 0.8 + rnd() * 0.2; g.fillRect(k * 64 + (r % 2) * 32 + 2, r * 32 + 2, 60, 28); } }, rx, ry);
const noise = (base, dots, rx, ry) => tex(256, 256, (g) => { g.fillStyle = base; g.fillRect(0, 0, 256, 256); for (let i = 0; i < 2500; i++) { g.fillStyle = dots[i % dots.length]; g.fillRect(rnd() * 256, rnd() * 256, 2 + rnd() * 3, 2 + rnd() * 5); } }, rx, ry);
const planks = (rx, ry) => tex(256, 256, (g) => { for (let i = 0; i < 8; i++) { g.fillStyle = ["#b97a45", "#a86c3a", "#c58750"][i % 3]; g.fillRect(i * 32, 0, 32, 256); g.fillStyle = "#6e4122"; g.fillRect(i * 32, 0, 2, 256); g.fillRect(i * 32, (i * 77) % 256, 32, 2); } }, rx, ry);

function mesh(p, geo, mat, x = 0, y = 0, z = 0) { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; p.add(m); return m; }
const box = (p, w, h, d, mat, x, y, z, r = 0) => mesh(p, r ? new RoundedBoxGeometry(w, h, d, 3, r) : new THREE.BoxGeometry(w, h, d), mat, x, y, z);
const grp = (p, x = 0, y = 0, z = 0) => { const g = new THREE.Group(); g.position.set(x, y, z); p.add(g); return g; };

// ---------- personajes ----------
function faceTex(expr, iris, skin) {
  return tex(512, 448, (g) => {
    g.clearRect(0, 0, 512, 448); g.lineCap = "round";
    for (const [x, s] of [[150, -1], [362, 1]]) {
      const big = expr === "shock" || expr === "scream";
      g.fillStyle = "#fff"; g.beginPath(); g.ellipse(x, 200, big ? 66 : 58, big ? 76 : expr === "angry" ? 46 : 62, 0, 0, 7); g.fill();
      g.fillStyle = iris; g.beginPath(); g.arc(x - s * 6, 206, big ? 30 : 40, 0, 7); g.fill();
      g.fillStyle = "#14141c"; g.beginPath(); g.arc(x - s * 6, 206, big ? 16 : 22, 0, 7); g.fill();
      g.fillStyle = "#fff"; g.beginPath(); g.arc(x - s * 6 + 14, 188, 12, 0, 7); g.fill();
      g.strokeStyle = "#20140f"; g.lineWidth = 16; g.beginPath(); g.ellipse(x, 200, big ? 66 : 58, big ? 76 : expr === "angry" ? 46 : 62, 0, Math.PI * 1.08, Math.PI * 1.92); g.stroke();
      const a = { angry: -0.36, worried: 0.32, scream: 0.3, shock: 0.1 }[expr] || 0;
      g.save(); g.translate(x, big ? 92 : 108); g.rotate(a * s); g.lineWidth = 22; g.beginPath(); g.moveTo(-52, 0); g.lineTo(52, 0); g.stroke(); g.restore();
    }
    g.strokeStyle = "#4a1c1c"; g.fillStyle = "#5a1a22"; g.lineWidth = 14; g.beginPath();
    if (expr === "shock") { g.ellipse(256, 352, 30, 40, 0, 0, 7); g.fill(); }
    else if (expr === "scream") { g.ellipse(256, 356, 66, 56, 0, 0, 7); g.fill(); g.fillStyle = "#fff"; g.fillRect(212, 308, 88, 16); }
    else if (expr === "happy") { g.arc(256, 318, 70, 0.1, Math.PI - 0.1); g.closePath(); g.fill(); g.fillStyle = "#fff"; g.fillRect(208, 320, 96, 14); }
    else if (expr === "worried") { g.arc(256, 390, 40, 1.2 * Math.PI, 1.8 * Math.PI); g.stroke(); }
    else if (expr === "angry") { g.moveTo(215, 355); g.lineTo(297, 345); g.stroke(); }
    else { g.arc(256, 305, 55, 0.25 * Math.PI, 0.75 * Math.PI); g.stroke(); }
  });
}
function person(parent, o) {
  const L = { skin: "#f0bd93", shirt: "#2f6fe4", pants: "#27304f", hair: "#3a2418", style: "spiky", iris: "#2a8ae8", h: 1, ...o };
  const root = grp(parent); root.scale.setScalar(L.h);
  const shadow = !!L.shadow, sm = M("#05030a", { roughness: 1 });
  const m = (c) => (shadow ? sm : M(c));
  const cap = (p, r, len, mat, x, y, z) => mesh(p, new THREE.CapsuleGeometry(r, len, 6, 16), mat, x, y, z);
  const bola = (p, r, mat, x, y, z, sx = 1, sy = 1, sz = 1) => { const q = mesh(p, new THREE.SphereGeometry(r, 28, 20), mat, x, y, z); q.scale.set(sx, sy, sz); return q; };
  const legs = [-1, 1].map((s) => { const p = grp(root, s * 0.15, 0.78, 0); cap(p, 0.125, 0.4, m(L.pants), 0, -0.33, 0); bola(p, 0.15, m("#f4f4f8"), 0, -0.68, 0.06, 1, 0.72, 1.35); bola(p, 0.152, m(L.shirt), 0, -0.715, 0.06, 1.02, 0.28, 1.37); return p; });
  const torso = grp(root, 0, 0.76, 0);
  cap(torso, 0.27, 0.22, m(L.shirt), 0, 0.33, 0).scale.set(1.13, 1, 0.82);
  bola(torso, 0.27, m(L.pants), 0, 0.09, 0, 1.12, 0.62, 0.84);
  if (!shadow) { // sudadera: bolsillo, capucha y cordones
    bola(torso, 0.16, M(L.shirt), 0, 0.24, 0.17, 1.35, 0.7, 0.45); mesh(torso, new THREE.TorusGeometry(0.17, 0.065, 12, 28), M(L.shirt), 0, 0.66, -0.01).rotation.x = 1.45;
    for (const s of [-1, 1]) { cap(torso, 0.012, 0.16, M("#fff"), s * 0.06, 0.47, 0.232); bola(torso, 0.025, M("#fff"), s * 0.06, 0.37, 0.235); } }
  if (L.overall) { box(torso, 0.4, 0.3, 0.05, M(L.pants), 0, 0.22, 0.22, 0.02); for (const s of [-1, 1]) cap(torso, 0.035, 0.3, M(L.pants), s * 0.16, 0.5, 0.2); }
  const arms = [-1, 1].map((s) => { const p = grp(torso, s * 0.4, 0.57, 0); cap(p, 0.105, 0.22, m(L.shirt), 0, -0.16, 0); const e = grp(p, 0, -0.36, 0); cap(e, 0.08, 0.13, m(L.skin), 0, -0.09, 0); bola(e, 0.125, m(L.skin), 0, -0.25, 0); return { p, e }; });
  const head = grp(torso, 0, 0.99, 0);
  const HS = [1.06, 0.97, 0.96];
  bola(head, 0.34, m(L.skin), 0, 0, 0, ...HS);
  // la cara va curvada sobre la cabeza
  const face = new THREE.Mesh(new THREE.SphereGeometry(0.344, 32, 24, Math.PI / 2 - 0.82, 1.64, 0.82, 1.5), new THREE.MeshStandardMaterial({ transparent: true, roughness: 0.5, depthWrite: false }));
  face.scale.set(...HS); if (!shadow) head.add(face);
  for (const s of [-1, 1]) bola(head, 0.07, m(L.skin), s * 0.36, -0.03, 0, 0.6, 1, 0.9);
  if (!shadow) bola(head, 0.035, M(L.skin), 0, -0.045, 0.335, 1, 0.8, 0.8);
  if (shadow) for (const s of [-1, 1]) box(head, 0.11, 0.05, 0.02, G("#ff1830", 9), s * 0.12, 0.02, 0.335).rotation.z = s * 0.35;
  const hm = m(L.hair);
  const casquete = (r, hasta, mat, y, tilt) => { const q = mesh(head, new THREE.SphereGeometry(r, 28, 18, 0, Math.PI * 2, 0, hasta), mat, 0, y, -0.012); q.scale.set(...HS); q.rotation.x = tilt; return q; };
  casquete(0.362, 1.5, hm, 0.012, -0.5);
  const mechon = (x, y, z, r, h, rx, rz) => { const c = mesh(head, new THREE.ConeGeometry(r, h, 10), hm, x, y, z); c.rotation.set(rx, 0, rz); return c; };
  if (L.style === "spiky") { mechon(0.02, 0.42, 0.06, 0.13, 0.3, 0.5, -0.5); mechon(-0.14, 0.38, 0.03, 0.11, 0.24, 0.3, 0.6); mechon(0.17, 0.36, 0, 0.1, 0.22, 0.2, -0.9); }
  if (L.style === "tails") { for (const s of [-1, 1]) { bola(head, 0.16, hm, s * 0.43, 0.06, -0.08, 0.9, 1.25, 0.9); bola(head, 0.06, M("#ffd21f"), s * 0.34, 0.17, -0.05); } bola(head, 0.2, hm, 0, 0.27, 0.17, 1.35, 0.42, 0.75); }
  if (L.style === "side") bola(head, 0.2, hm, -0.09, 0.28, 0.16, 1.35, 0.55, 0.9).rotation.z = 0.28;
  if (L.style === "cap") { casquete(0.38, 1.35, M("#d8342c"), 0.03, -0.22); bola(head, 0.17, M("#d8342c"), 0, 0.22, 0.34, 1.3, 0.18, 1); bola(head, 0.04, M("#fff"), 0, 0.42, -0.04); }
  if (L.style === "long") { cap(head, 0.24, 0.36, hm, 0, -0.14, -0.17).scale.set(1.35, 1, 0.65); for (const s of [-1, 1]) cap(head, 0.07, 0.4, hm, s * 0.33, -0.1, -0.02); bola(head, 0.2, hm, 0.1, 0.28, 0.15, 1.25, 0.45, 0.85); }
  const lids = [-1, 1].map((s) => { const q = mesh(head, new THREE.SphereGeometry(0.083, 16, 12), m(L.skin), s * 0.125, 0.015, 0.305); q.scale.set(1, 1.1, 0.5); q.visible = false; return q; });
  let last = "";
  const c = { root, head, torso, arms, legs, h: L.h,
    set({ at = [0, 0, 0], ry = 0, expr = "neutral", pose = "idle", t = 0, jump = 0, sq = 1, nod = 0, gesto = 0 }) {
      root.visible = true; root.position.set(at[0], at[1] + jump, at[2]); root.rotation.set(0, ry, 0);
      // estirar y aplastar conservando el volumen
      root.scale.set(L.h / Math.sqrt(sq), L.h * sq, L.h / Math.sqrt(sq));
      const parpadeo = !shadow && (t + L.h * 7) % 2.7 < 0.11; lids.forEach((q) => (q.visible = parpadeo));
      if (!shadow && expr !== last) { face.material.map = faceTex(expr, L.iris, L.skin); face.material.needsUpdate = true; last = expr; }
      const w = Math.sin(t * 11), b = Math.sin(t * 2.4);
      torso.rotation.set(pose === "run" ? 0.28 : 0, 0, 0); torso.position.y = 0.76 + (pose === "run" ? Math.abs(w) * 0.08 : b * 0.008);
      head.rotation.set((pose === "scared" ? -0.06 : 0) + nod, b * 0.05, gesto * 0.06);
      legs.forEach((l, i) => l.rotation.set(pose === "run" ? (i ? -w : w) * 0.9 : pose === "sit" ? -1.55 : 0, 0, 0));
      arms.forEach((a, i) => { const s = i ? 1 : -1; let x = b * 0.04, z = s * 0.06, el = -0.1;
        if (pose === "run") { x = (i ? w : -w) * 1.1; el = -1.1; }
        if (pose === "scared") { x = -0.9 + w * 0.04; z = s * 0.45; el = -1.5; }
        if (pose === "up") { x = -0.2; z = s * (2.45 + b * 0.05); el = -0.2; }
        if (pose === "sit") { x = -0.75; el = -0.8; }
        if (pose === "wrist" && !i) { x = -1.25; z = 0.35; el = -1.25; }
        if (pose === "reach" && i) { x = -1.5; z = 0.05; el = -0.05; }
        if (pose === "menace") { x = -0.5; z = s * (0.9 + b * 0.1); el = -0.7; }
        if (pose === "idle" && gesto && i === (gesto > 0 ? 1 : 0)) { const g = Math.abs(gesto); x -= 0.9 * g; el -= 1.0 * g; z += s * 0.25 * g; }
        a.p.rotation.set(x, 0, z); a.e.rotation.set(el, 0, 0); });
    } };
  return c;
}

// ---------- efectos ----------
function aura(p, color, r = 0.8, h = 2.2) { const g = grp(p); for (let k = 0; k < 3; k++) { const pts = []; for (let i = 0; i <= 80; i++) { const a = i / 80 * Math.PI * 4 + k * 2.1, q = r * (0.75 + 0.3 * Math.sin(i / 9 + k)); pts.push(new THREE.Vector3(Math.cos(a) * q, i / 80 * h, Math.sin(a) * q)); }
  g.add(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 120, 0.008, 6), G(color, 1.5))); } return g; }
function sparks(p, color, n, sx, sy, sz) { const g = grp(p), m = G(color, 2), geo = new THREE.SphereGeometry(0.016, 6, 4); for (let i = 0; i < n; i++) { const s = new THREE.Mesh(geo, m); s.userData.p = [(rnd() - 0.5) * sx, rnd() * sy, (rnd() - 0.5) * sz]; g.add(s); }
  g.userData.tick = (t) => g.children.forEach((s, i) => { const [x, y, z] = s.userData.p; s.position.set(x + Math.sin(t + i) * 0.1, (y + t * 0.25) % sy, z); }); return g; }

// ---------- lugares ----------
function newScene({ top, bot, hemi, sun, sunI, hemiI = 0.9, fog = [30, 120] }) {
  const s = new THREE.Scene();
  s.background = tex(4, 256, (g) => { const gr = g.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, top); gr.addColorStop(0.62, bot); g.fillStyle = gr; g.fillRect(0, 0, 4, 256); });
  s.fog = new THREE.Fog(bot, ...fog);
  s.add(new THREE.HemisphereLight(hemi, "#4a3a44", hemiI));
  const d = new THREE.DirectionalLight(sun, sunI); d.position.set(-6, 10, 7); d.castShadow = true; d.shadow.mapSize.set(2048, 2048);
  Object.assign(d.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16 }); d.shadow.normalBias = 0.03; s.add(d);
  return s;
}
function house(p, x, z, ry, col, roof, lit) {
  const h = grp(p, x, 0, z); h.rotation.y = ry;
  box(h, 3.6, 3.2, 3, M("#fff", { map: bricks(col, "#e8d8c8", 2, 2) }), 0, 1.6, 0);
  const r = mesh(h, new THREE.CylinderGeometry(2.25, 2.25, 4, 3), M(roof), 0, 3.75, 0); r.rotation.z = Math.PI / 2; r.scale.set(0.55, 1, 0.82);
  box(h, 0.8, 1.6, 0.12, M("#5a3424"), -0.8, 0.8, 1.52, 0.03); box(h, 0.08, 0.08, 0.08, M("#e8b83a", { metalness: 0.8 }), -0.55, 0.8, 1.6);
  for (const [wx, wy] of [[0.8, 1.2], [-0.8, 2.5], [0.8, 2.5]]) { box(h, 0.9, 0.8, 0.08, M("#fbf7ee"), wx, wy, 1.51); box(h, 0.76, 0.66, 0.1, lit ? G("#ffb850", 1.6) : M("#7fb8e8", { roughness: 0.15, metalness: 0.3 }), wx, wy, 1.52); box(h, 0.05, 0.66, 0.12, M("#fbf7ee"), wx, wy, 1.53); box(h, 1, 0.1, 0.22, M(roof), wx, wy - 0.45, 1.58); }
}
function tree(p, x, z, s = 1) { mesh(p, new THREE.CylinderGeometry(0.14 * s, 0.2 * s, 1.4 * s, 8), M("#7a4e2e"), x, 0.7 * s, z); for (const [dx, dy, r] of [[0, 1.9, 0.85], [-0.5, 1.55, 0.55], [0.5, 1.65, 0.6], [0.1, 2.5, 0.55]]) mesh(p, new THREE.IcosahedronGeometry(r * s, 1), M("#3f9a48", { flatShading: true }), x + dx * s, dy * s, z); }
function lamp(p, x, z, on) { mesh(p, new THREE.CylinderGeometry(0.05, 0.08, 3, 8), M("#20232e"), x, 1.5, z); mesh(p, new THREE.SphereGeometry(0.2, 16, 12), on ? G("#ffd27a", 4) : M("#eef"), x, 3.1, z); if (on) { const l = new THREE.PointLight("#ffb860", 8, 7); l.position.set(x, 2.9, z); p.add(l); } }
function stars(s) { const m = new THREE.MeshBasicMaterial({ color: "#dfe8ff", fog: false }); for (let i = 0; i < 160; i++) { const q = new THREE.Mesh(new THREE.SphereGeometry(0.09, 4, 3), m); q.position.set((rnd() - 0.5) * 90, 6 + rnd() * 45, -60 - rnd() * 10); s.add(q); } }
function town(s, night) {
  box(s, 120, 0.2, 120, M("#fff", { map: noise("#3ccc3a", ["#55e046", "#2cb038", "#70ec50"], 40, 40) }), 0, -0.11, 0);
  box(s, 5, 0.04, 80, M("#fff", { map: noise("#5a48c0", ["#6856d0", "#4c3cac"], 3, 40) }), 0, 0.02, -20);
  for (const x of [-3.2, 3.2]) box(s, 1.4, 0.14, 80, M("#fff", { map: bricks("#ffb0d0", "#e0709c", 1, 40) }), x, 0.07, -20);
  for (let z = 16; z > -55; z -= 2.6) box(s, 0.14, 0.02, 1.2, M("#f4c430"), 0, 0.05, z);
  const C = ["#ff6040", "#ffb818", "#28a8ff", "#b050f0", "#30cc78", "#ff5898"], RF = ["#8c3430", "#35507e", "#5a3a72", "#2f6658"];
  for (let i = 0; i < 9; i++) for (const d of [-1, 1]) { house(s, d * 7.4, -i * 4.6 + 2, -d * Math.PI / 2, C[(i * 2 + (d > 0)) % 6], RF[(i + (d > 0)) % 4], night && (i + (d > 0)) % 3 > 0); if (i < 8) { tree(s, d * 4.8, -i * 4.6 - 0.3, 0.75); lamp(s, d * 3.6, -i * 4.6 + 2, night && i < 3); } }
}
const PAREDES = { hospital: ["#18c8c0", "#4ee0d4"], cuarto: ["#3a78ff", "#62a0ff"], sala: ["#ff7a1c", "#ff9c3c"], cocina: ["#ffc414", "#ffda4a"], aula: ["#28c060", "#4cd87c"], pasillo: ["#a040e8", "#bc68f8"],
  biblioteca: ["#d82c48", "#f04c64"], tienda: ["#ff3c94", "#ff68b0"], refugio: ["#3c54c8", "#5874e4"], policia: ["#1c88e0", "#40a8f8"] };
let PARED = PAREDES.sala;
// rayas o lunares, segun la escena
const pintura = () => M("#ffffff", { map: tex(256, 256, (g) => { g.fillStyle = PARED[0]; g.fillRect(0, 0, 256, 256); g.fillStyle = PARED[1];
  if (PARED[0] < "#9") for (let i = 0; i < 4; i++) g.fillRect(i * 64, 0, 30, 256); else for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { g.beginPath(); g.arc(i * 64 + (j % 2) * 32 + 16, j * 64 + 32, 13, 0, 7); g.fill(); } }, 5, 2), roughness: 0.9 });
function classroom(s) {
  box(s, 12, 0.2, 12, M("#fff", { map: planks(3, 3) }), 0, -0.1, 0);
  const wall = pintura(); box(s, 12, 5, 0.2, wall, 0, 2.5, -4.6); for (const d of [-1, 1]) box(s, 0.2, 5, 12, wall, d * 5, 2.5, 0);
  for (const x of [-5, 0, 5]) box(s, 0.1, 1.1, 0.2, M("#8a5a38"), x, 0.55, -4.45);
  box(s, 12, 0.14, 0.14, M("#8a5a38"), 0, 1.1, -4.46);
  box(s, 4.6, 2, 0.1, M("#8a5a38"), 0, 2.6, -4.45); box(s, 4.4, 1.8, 0.1, M("#fff", { map: tex(512, 220, (g) => { g.fillStyle = "#24503e"; g.fillRect(0, 0, 512, 220); g.fillStyle = "#eef"; g.font = "bold 44px DejaVu Sans"; g.fillText("REGLA N.º 1:", 40, 70); g.fillText("no apagues tu luz", 40, 140); }) }), 0, 2.6, -4.4);
  for (const x of [-3.6, 3.6]) { box(s, 1.5, 1.9, 0.1, M("#fbf7ee"), x, 2.8, -4.45); box(s, 1.3, 1.7, 0.12, G("#8fc8ff", 0.8), x, 2.8, -4.44); box(s, 0.07, 1.7, 0.16, M("#fbf7ee"), x, 2.8, -4.42); }
  for (const x of [-2, 0, 2]) for (const z of [0.55, -1.7]) { const d = grp(s, x, 0, z); box(d, 1.15, 0.09, 0.62, M("#c98c52"), 0, 0.92, 0, 0.02); for (const a of [-0.5, 0.5]) box(d, 0.08, 0.9, 0.5, M("#4a5068"), a, 0.45, 0); box(d, 0.34, 0.05, 0.26, M(["#d8453c", "#2f7ae0", "#f0b428"][(x + 2) / 2]), -0.2, 0.99, 0, 0.01); }
}
function corridor(s) {
  box(s, 5, 0.2, 40, M("#fff", { map: tex(128, 128, (g) => { g.fillStyle = "#d8d2c4"; g.fillRect(0, 0, 128, 128); g.fillStyle = "#9a3f3a"; g.fillRect(0, 0, 64, 64); g.fillRect(64, 64, 64, 64); }, 4, 32) }), 0, -0.1, -12);
  for (const d of [-1, 1]) { box(s, 0.2, 4.4, 40, M(PARED[1]), d * 2.6, 2.2, -12); for (let z = 6; z > -30; z -= 0.72) { box(s, 0.12, 2.1, 0.66, M(["#2e66c4", "#3878da"][Math.round(Math.abs(z)) % 2], { metalness: 0.4, roughness: 0.35 }), d * 2.48, 1.05, z, 0.02); box(s, 0.05, 0.2, 0.04, M("#ddd", { metalness: 0.9 }), d * 2.4, 1.15, z); } }
  box(s, 5.4, 0.2, 40, M("#6a5c52"), 0, 4.5, -12);
  for (let z = 3; z > -28; z -= 4) { box(s, 1.6, 0.06, 0.5, G("#ffedc8", 2), 0, 4.37, z); const l = new THREE.PointLight("#ffe0b0", 7, 8); l.position.set(0, 3.8, z); s.add(l); }
  box(s, 5, 4.4, 0.2, M("#2a2030"), 0, 2.2, -32);
}


// ================= CATALOGO =================
const cyl = (p, r0, r1, h, m, x, y, z, n = 18) => mesh(p, new THREE.CylinderGeometry(r0, r1, h, n), m, x, y, z);
const ball = (p, r, m, x, y, z) => mesh(p, new THREE.SphereGeometry(r, 18, 14), m, x, y, z);
const cone = (p, r, h, m, x, y, z, n = 16) => mesh(p, new THREE.ConeGeometry(r, h, n), m, x, y, z);
const metal = (c) => M(c, { metalness: 0.75, roughness: 0.3 });
const label = (text, bg, fg, w = 512, h = 256) => tex(w, h, (g) => {
  g.fillStyle = bg; g.fillRect(0, 0, w, h); g.fillStyle = fg; g.textAlign = "center"; g.textBaseline = "middle";
  const words = String(text).split(" "), lines = [""];
  for (const wd of words) { if ((lines.at(-1) + " " + wd).length > 12 && lines.at(-1)) lines.push(wd); else lines[lines.length - 1] = (lines.at(-1) + " " + wd).trim(); }
  let size = Math.min(w / 7, h / (lines.length + 1));
  g.font = `bold ${size}px DejaVu Sans`;
  const widest = Math.max(...lines.map((l) => g.measureText(l).width));
  if (widest > w * 0.9) g.font = `bold ${(size *= (w * 0.9) / widest)}px DejaVu Sans`;
  lines.forEach((l, i) => g.fillText(l, w / 2, h / 2 + (i - (lines.length - 1) / 2) * size * 1.15));
});
const plano = (p, w, h, map, x, y, z) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshStandardMaterial({ map, roughness: 0.8 })); m.position.set(x, y, z); p.add(m); return m; };

// --- accesorios de mano (origen = la mano, +z hacia delante) ---
const MANO = {
  celular: (g) => { box(g, 0.24, 0.42, 0.05, M("#10131c"), 0, 0.1, 0, 0.03); box(g, 0.2, 0.36, 0.01, G("#7fd4ff", 1.4), 0, 0.1, 0.03); },
  linterna: (g) => { const c = cyl(g, 0.07, 0.07, 0.34, metal("#444a58"), 0, 0, 0.1); c.rotation.x = Math.PI / 2; ball(g, 0.075, G("#fff2b0", 1.6), 0, 0, 0.28); const l = new THREE.PointLight("#fff0b0", 0.6, 3); l.position.z = 0.5; g.add(l); },
  llave: (g) => { const m = metal("#f2c230"); mesh(g, new THREE.TorusGeometry(0.1, 0.03, 10, 24), m, 0, 0.3, 0); box(g, 0.05, 0.34, 0.05, m, 0, 0.05, 0); for (const y of [-0.08, 0.02]) box(g, 0.11, 0.04, 0.05, m, 0.06, y, 0); },
  espada: (g) => { box(g, 0.1, 0.9, 0.03, metal("#dfe6f2"), 0, 0.55, 0); box(g, 0.34, 0.07, 0.09, metal("#e8b030"), 0, 0.09, 0); cyl(g, 0.035, 0.035, 0.22, M("#5a3424"), 0, -0.04, 0); },
  hacha: (g) => { cyl(g, 0.035, 0.035, 0.8, M("#7a4e2e"), 0, 0.3, 0); box(g, 0.32, 0.24, 0.06, metal("#c8ced8"), 0.14, 0.62, 0); },
  martillo: (g) => { cyl(g, 0.035, 0.035, 0.6, M("#7a4e2e"), 0, 0.2, 0); box(g, 0.34, 0.18, 0.18, metal("#8890a0"), 0, 0.52, 0, 0.02); },
  pala: (g) => { cyl(g, 0.03, 0.03, 0.9, M("#7a4e2e"), 0, 0.25, 0); box(g, 0.24, 0.28, 0.05, metal("#9aa2b0"), 0, -0.3, 0, 0.04); },
  escoba: (g) => { cyl(g, 0.025, 0.025, 1.1, M("#a0703c"), 0, 0.2, 0); cone(g, 0.2, 0.34, M("#e0b850"), 0, -0.42, 0); },
  paraguas: (g) => { cyl(g, 0.02, 0.02, 0.9, metal("#333"), 0, 0.4, 0); cone(g, 0.65, 0.3, M("#d8342c", { side: THREE.DoubleSide }), 0, 0.92, 0, 10); },
  globo: (g) => { cyl(g, 0.006, 0.006, 0.8, M("#eee"), 0, 0.4, 0, 6); ball(g, 0.25, M("#ff2f50", { roughness: 0.2 }), 0, 1.02, 0).scale.y = 1.2; },
  libro: (g) => { box(g, 0.36, 0.44, 0.1, M("#8a2a2a"), 0, 0.08, 0, 0.02); box(g, 0.32, 0.4, 0.11, M("#f4ecd8"), 0.03, 0.08, 0); box(g, 0.1, 0.1, 0.13, metal("#e8b030"), -0.03, 0.12, 0); },
  carta: (g) => { box(g, 0.42, 0.28, 0.02, M("#fbf6e8"), 0, 0.1, 0); ball(g, 0.05, M("#c0202c"), 0, 0.1, 0.015); },
  mapa: (g) => { plano(g, 0.55, 0.42, tex(256, 196, (c) => { c.fillStyle = "#e8d29a"; c.fillRect(0, 0, 256, 196); c.strokeStyle = "#8a5a2a"; c.lineWidth = 5; c.setLineDash([12, 8]); c.beginPath(); c.moveTo(20, 170); c.bezierCurveTo(90, 40, 150, 200, 215, 50); c.stroke(); c.fillStyle = "#c0202c"; c.font = "bold 60px DejaVu Sans"; c.fillText("X", 195, 65); }), 0, 0.15, 0.02); },
  regalo: (g) => { box(g, 0.4, 0.34, 0.4, M("#2f6fe4"), 0, 0.12, 0, 0.02); box(g, 0.42, 0.36, 0.09, M("#ffd21f"), 0, 0.12, 0); box(g, 0.09, 0.36, 0.42, M("#ffd21f"), 0, 0.12, 0); for (const s of [-1, 1]) ball(g, 0.08, M("#ffd21f"), s * 0.08, 0.34, 0); },
  cofre: (g) => { box(g, 0.56, 0.3, 0.36, M("#7a4a26"), 0, 0.05, 0.05, 0.03); const t = cyl(g, 0.18, 0.18, 0.56, M("#8a5830"), 0, 0.2, 0.05); t.rotation.z = Math.PI / 2; for (const x of [-0.2, 0.2]) box(g, 0.05, 0.34, 0.39, metal("#e8b030"), x, 0.07, 0.05); box(g, 0.1, 0.1, 0.05, metal("#e8b030"), 0, 0.14, 0.25); },
  vela: (g) => { cyl(g, 0.06, 0.06, 0.34, M("#f4ecd8"), 0, 0.1, 0); cone(g, 0.05, 0.14, G("#ff9a20", 6), 0, 0.35, 0); const l = new THREE.PointLight("#ff9a30", 4, 4); l.position.y = 0.45; g.add(l); },
  flor: (g) => { cyl(g, 0.015, 0.015, 0.45, M("#3f8a3a"), 0, 0.16, 0, 6); ball(g, 0.06, M("#ffd21f"), 0, 0.42, 0); for (let i = 0; i < 6; i++) ball(g, 0.07, M("#ff4f7a"), Math.cos(i) * 0.1, 0.42 + Math.sin(i) * 0.1, -0.02); },
  moneda: (g) => { const c = cyl(g, 0.17, 0.17, 0.04, metal("#ffc820"), 0, 0.2, 0, 28); c.rotation.x = Math.PI / 2; plano(g, 0.2, 0.2, label("$", "#ffc820", "#8a5a00", 128, 128), 0, 0.2, 0.025); },
  dinero: (g) => { for (let i = 0; i < 4; i++) { box(g, 0.42, 0.06, 0.22, M("#4fae5a"), 0.02 * (i % 2), 0.03 + i * 0.07, 0, 0.01); box(g, 0.1, 0.065, 0.23, M("#f4ecd8"), 0.02 * (i % 2), 0.03 + i * 0.07, 0); } },
  camara: (g) => { box(g, 0.42, 0.27, 0.16, M("#22252e"), 0, 0.1, 0, 0.03); const c = cyl(g, 0.09, 0.09, 0.14, metal("#555"), 0, 0.1, 0.12); c.rotation.x = Math.PI / 2; ball(g, 0.03, G("#ff2030", 5), 0.14, 0.27, 0); },
  pizza: (g) => { const c = cyl(g, 0.3, 0.3, 0.04, M("#e8a840"), 0, 0.14, 0.1, 24); c.rotation.x = 0.5; for (let i = 0; i < 6; i++) ball(g, 0.04, M("#c0302a"), Math.cos(i) * 0.16, 0.18 - Math.sin(i) * 0.07, 0.1 + Math.sin(i) * 0.14); },
  pocion: (g) => { ball(g, 0.16, G("#40ff90", 2), 0, 0.08, 0); cyl(g, 0.05, 0.05, 0.14, M("#cfe8ff"), 0, 0.27, 0); cyl(g, 0.06, 0.06, 0.06, M("#8a5a30"), 0, 0.36, 0); },
  megafono: (g) => { const c = cone(g, 0.2, 0.42, M("#e8eaf0"), 0, 0.1, 0.22, 20); c.rotation.x = -Math.PI / 2; box(g, 0.1, 0.18, 0.08, M("#d8342c"), 0, -0.02, 0.05); },
  maleta: (g) => { box(g, 0.62, 0.44, 0.2, M("#8a4a26"), 0, -0.3, 0, 0.05); mesh(g, new THREE.TorusGeometry(0.11, 0.025, 8, 20, Math.PI), M("#222"), 0, -0.08, 0); },
  osito: (g) => { const m = M("#b07840"); ball(g, 0.18, m, 0, 0.05, 0.05); ball(g, 0.14, m, 0, 0.31, 0.05); for (const s of [-1, 1]) { ball(g, 0.055, m, s * 0.1, 0.44, 0.05); ball(g, 0.02, M("#111"), s * 0.05, 0.33, 0.18); ball(g, 0.07, m, s * 0.17, 0.08, 0.1); } },
  guitarra: (g) => { const m = M("#c8702a"); for (const [r, y] of [[0.23, -0.1], [0.17, 0.2]]) { const c = cyl(g, r, r, 0.1, m, -0.2, y, 0.08, 24); c.rotation.x = Math.PI / 2; } box(g, 0.07, 0.62, 0.05, M("#5a3424"), -0.2, 0.6, 0.08); },
  pelota: (g) => { ball(g, 0.24, M("#e8742a"), 0, 0.1, 0.1); for (const r of [0, 1.57]) { const t = mesh(g, new THREE.TorusGeometry(0.242, 0.008, 6, 40), M("#222"), 0, 0.1, 0.1); t.rotation.y = r; } },
  reloj: (g) => { const c = cyl(g, 0.2, 0.2, 0.06, metal("#e8b030"), 0, 0.15, 0, 28); c.rotation.x = Math.PI / 2; plano(g, 0.3, 0.3, tex(128, 128, (q) => { q.fillStyle = "#fff"; q.beginPath(); q.arc(64, 64, 60, 0, 7); q.fill(); q.strokeStyle = "#111"; q.lineWidth = 7; q.beginPath(); q.moveTo(64, 20); q.lineTo(64, 64); q.lineTo(98, 78); q.stroke(); }), 0, 0.15, 0.035).material.transparent = true; },
  cartel: (g, t) => { cyl(g, 0.025, 0.025, 0.7, M("#8a5a30"), 0, 0.2, 0); box(g, 0.84, 0.48, 0.04, M("#c8b890"), 0, 0.72, 0); plano(g, 0.8, 0.44, label(t || "¡AYUDA!", "#c8b890", "#1b1b22"), 0, 0.72, 0.025); },
};
// --- accesorios que se llevan puestos ---
const PUESTO = {
  corona: (c) => { const m = metal("#ffc820"); cyl(c.head, 0.3, 0.3, 0.14, m, 0, 0.43, 0, 24); for (let i = 0; i < 8; i++) cone(c.head, 0.06, 0.16, m, Math.cos(i * 0.785) * 0.27, 0.57, Math.sin(i * 0.785) * 0.27, 6); ball(c.head, 0.05, G("#ff2a50", 2), 0, 0.44, 0.31); },
  mascara: (c) => { box(c.head, 0.54, 0.42, 0.05, M("#f4f1e8"), 0, -0.02, 0.35, 0.1); for (const s of [-1, 1]) ball(c.head, 0.07, M("#0a0a0f"), s * 0.12, 0.04, 0.37).scale.z = 0.4; box(c.head, 0.2, 0.025, 0.02, M("#a0202c"), 0, -0.13, 0.385); },
  antifaz: (c) => { box(c.head, 0.56, 0.16, 0.03, M("#15151d"), 0, 0.04, 0.345, 0.05); for (const s of [-1, 1]) box(c.head, 0.12, 0.05, 0.02, M("#fff"), s * 0.12, 0.04, 0.365); },
  lentes: (c) => { const m = M("#111"); for (const s of [-1, 1]) mesh(c.head, new THREE.TorusGeometry(0.095, 0.017, 8, 24), m, s * 0.12, 0.01, 0.36); box(c.head, 0.06, 0.018, 0.02, m, 0, 0.02, 0.37); },
  audifonos: (c) => { const m = M("#d8342c"); mesh(c.head, new THREE.TorusGeometry(0.36, 0.035, 10, 30, Math.PI), M("#222"), 0, 0.06, 0); for (const s of [-1, 1]) box(c.head, 0.1, 0.22, 0.2, m, s * 0.35, 0, 0, 0.05); },
  casco: (c) => { const h = mesh(c.head, new THREE.SphereGeometry(0.42, 24, 14, 0, 6.3, 0, 1.6), M("#f2c230"), 0, 0.16, 0); h.scale.y = 0.85; box(c.head, 0.7, 0.04, 0.72, M("#f2c230"), 0, 0.17, 0.05, 0.02); },
  gorro_mago: (c) => { cone(c.head, 0.38, 0.8, M("#4a2aa0"), 0, 0.74, 0); cyl(c.head, 0.52, 0.52, 0.04, M("#4a2aa0"), 0, 0.34, 0, 24); ball(c.head, 0.06, G("#ffe040", 4), 0, 0.72, 0.21); },
  cuernos: (c) => { for (const s of [-1, 1]) cone(c.head, 0.09, 0.34, M("#b01828"), s * 0.22, 0.46, 0).rotation.z = -s * 0.45; },
  aureola: (c) => { mesh(c.head, new THREE.TorusGeometry(0.27, 0.035, 10, 32), G("#ffe070", 4), 0, 0.6, 0).rotation.x = 1.57; },
  capa: (c) => { box(c.torso, 0.74, 1.15, 0.05, M("#b01c2c"), 0, 0.05, -0.23, 0.02).rotation.x = 0.14; },
  alas: (c) => { for (const s of [-1, 1]) for (let i = 0; i < 4; i++) { const f = box(c.torso, 0.62 - i * 0.09, 0.14, 0.04, M("#f8f8ff"), s * (0.5 - i * 0.04), 0.62 - i * 0.14, -0.24, 0.05); f.rotation.z = s * (0.45 - i * 0.12); } },
  mochila: (c) => { box(c.torso, 0.48, 0.52, 0.26, M("#d8342c"), 0, 0.32, -0.3, 0.09); for (const s of [-1, 1]) box(c.torso, 0.07, 0.52, 0.02, M("#8a1c20"), s * 0.2, 0.4, 0.19); },
  pulsera: (c) => { const e = c.arms[0].e; box(e, 0.26, 0.11, 0.29, M("#10131c"), 0, -0.2, 0, 0.03); box(e, 0.16, 0.06, 0.02, G("#32ffd0", 4), 0, -0.2, 0.155); },
};

// --- objetos grandes del escenario ---
const GRANDE = {
  puerta: (s) => { box(s, 1.7, 2.7, 0.2, M("#4a2a70"), 1.5, 1.35, -1.8, 0.05); box(s, 1.35, 2.4, 0.22, G("#40c8ff", 0.9), 1.5, 1.25, -1.78); },
  autobus: (s) => { const g = grp(s, 0.6, 0, -4.2); box(g, 5.4, 2, 1.8, M("#e8a81c"), 0, 1.45, 0, 0.25); for (let i = -2; i <= 2; i++) box(g, 0.8, 0.7, 0.05, G("#bfe4ff", 0.7), i, 1.85, 0.91); for (const x of [-1.8, 1.8]) { const w = cyl(g, 0.45, 0.45, 2, M("#15161c"), x, 0.45, 0, 24); w.rotation.x = 1.57; } },
  reloj_gigante: (s) => { const g = grp(s, -2.2, 0, -4); box(g, 1.5, 4.6, 1.2, M("#d8cfc0"), 0, 2.3, 0, 0.08); cone(g, 1.2, 1.3, M("#35507e"), 0, 5.25, 0, 4).rotation.y = 0.785; const f = new THREE.Mesh(new THREE.CircleGeometry(0.6, 32), new THREE.MeshStandardMaterial({ map: tex(256, 256, (q) => { q.fillStyle = "#fffdf4"; q.fillRect(0, 0, 256, 256); q.strokeStyle = "#1b1b22"; q.lineWidth = 12; q.beginPath(); q.moveTo(128, 30); q.lineTo(128, 128); q.lineTo(196, 150); q.stroke(); for (let i = 0; i < 12; i++) { q.fillStyle = "#1b1b22"; q.beginPath(); q.arc(128 + 108 * Math.cos(i * 0.5236), 128 + 108 * Math.sin(i * 0.5236), 7, 0, 7); q.fill(); } }) })); f.position.set(0, 3.7, 0.62); g.add(f); },
  agujero_negro: (s) => { const g = grp(s, 0, 4.6, -9); ball(g, 1.6, new THREE.MeshBasicMaterial({ color: "#000", fog: false }), 0, 0, 0); for (const [r, c] of [[1.9, "#ff9a30"], [2.4, "#c050ff"], [3, "#5060ff"]]) mesh(g, new THREE.TorusGeometry(r, 0.09, 10, 64), G(c, 4), 0, 0, 0).rotation.x = 0.35; },
  ovni: (s) => { const g = grp(s, 0.4, 4.4, -3); ball(g, 1.5, metal("#aab4c8"), 0, 0, 0).scale.y = 0.25; ball(g, 0.6, G("#80ffb0", 1.6), 0, 0.3, 0); const b = cone(g, 1.3, 4.2, new THREE.MeshBasicMaterial({ color: "#80ffb0", transparent: true, opacity: 0.18, depthWrite: false }), 0, -2.3, 0, 24); b.castShadow = false; },
  vecino_gigante: (s) => gigante(s, ELENCO.amigo),
  abuela_gigante: (s) => gigante(s, ELENCO.abuela),
  luna_roja: (s) => { ball(s, 2.2, new THREE.MeshBasicMaterial({ color: "#ff3a2a", fog: false }), 4, 14, -30); },
};

function gigante(s, quien) {
  const c = person(s, quien);
  return (t) => { const sube = Math.min(1, t / 0.7); c.set({ at: [1.5, -4 * (1 - sube * sube * (3 - 2 * sube)), -9.5], ry: -0.15, expr: "happy", pose: "idle", t: t * 0.6, gesto: 0.8 + 0.2 * Math.sin(t * 5) });
    c.root.scale.multiplyScalar(3.1); };
}

// --- objeto nuevo descrito por la IA con formas simples ---
function objetoLibre(parent, partes) {
  const g = grp(parent);
  for (const p of partes) {
    const [x, y, z] = p.tam, mat = p.brilla ? G(p.color, 2.5) : M(p.color);
    const o = p.forma === "esfera" ? ball(g, x / 2, mat, ...p.pos) : p.forma === "cilindro" ? cyl(g, x / 2, x / 2, y, mat, ...p.pos) : p.forma === "cono" ? cone(g, x / 2, y, mat, ...p.pos) : box(g, x, y, z, mat, ...p.pos, 0.02);
    if (p.forma === "esfera") o.scale.set(1, y / x, z / x);
  }
  return g;
}

// --- lugares (los actores estan en el origen mirando a +z) ---
const HORA = {
  dia: { top: "#0f8cff", bot: "#b8f0ff", hemi: "#ffffff", sun: "#fff2d0", sunI: 1.6, hemiI: 1.35 },
  tarde: { top: "#7a2cff", bot: "#ff8a3c", hemi: "#ffe0d0", sun: "#ffb060", sunI: 1.5, hemiI: 1.25 },
  noche: { top: "#1c1480", bot: "#8a4cf0", hemi: "#b8b0ff", sun: "#c0c8ff", sunI: 1.1, hemiI: 1.35 },
};
const suelo = (s, map) => box(s, 60, 0.2, 60, M("#fff", { map }), 0, -0.11, 0);
function cuartoBase(s, pared, piso) {
  suelo(s, piso);
  const m = pintura(); box(s, 12, 5, 0.2, m, 0, 2.5, -4.6); for (const d of [-1, 1]) box(s, 0.2, 5, 12, m, d * 5, 2.5, 0);
  box(s, 10, 0.25, 0.1, M("#8a5a38"), 0, 0.12, -4.46);
}
const ventana = (s, x, noche) => { box(s, 1.5, 1.7, 0.1, M("#fbf7ee"), x, 2.6, -4.45); box(s, 1.3, 1.5, 0.12, G(noche ? "#1c2a6a" : "#9fd0ff", 0.9), x, 2.6, -4.44); box(s, 0.07, 1.5, 0.16, M("#fbf7ee"), x, 2.6, -4.42); };
const cama = (s, x, z, c) => { box(s, 1.6, 0.5, 2.6, M("#7a4a2a"), x, 0.25, z, 0.05); box(s, 1.5, 0.22, 2.4, M("#f4f4fa"), x, 0.6, z, 0.08); box(s, 1.54, 0.16, 1.6, M(c), x, 0.72, z + 0.4, 0.06); box(s, 1, 0.2, 0.5, M("#fff"), x, 0.78, z - 0.8, 0.09); box(s, 1.7, 1.2, 0.15, M("#7a4a2a"), x, 0.6, z - 1.3, 0.05); };
const estante = (s, x, z, cols) => { box(s, 2.4, 2.6, 0.5, M("#9a6a40"), x, 1.3, z); for (let j = 0; j < 4; j++) for (let i = 0; i < 6; i++) box(s, 0.26, 0.36, 0.3, M(cols[(i + j * 2) % cols.length]), x - 0.95 + i * 0.38, 0.42 + j * 0.62, z + 0.18, 0.03); };

const LUGAR = {
  calle: (s, e) => town(s, e.hora !== "dia"),
  plaza: (s, e) => { suelo(s, bricks("#ffc04a", "#f07a38", 24, 24)); cyl(s, 2, 2.2, 0.5, M("#cfd4de"), 0, 0.25, -4, 28); cyl(s, 1.75, 1.75, 0.1, G("#3aa8ff", 0.5), 0, 0.52, -4, 28); cyl(s, 0.2, 0.3, 1.8, M("#cfd4de"), 0, 1.2, -4); cyl(s, 0.8, 0.3, 0.2, M("#cfd4de"), 0, 2.1, -4); for (let i = -3; i <= 3; i++) house(s, i * 4.3, -11 - Math.abs(i) * 0.4, 0, ["#d8705a", "#e0a84e", "#6f9ec8", "#b884c0"][(i + 3) % 4], "#8c3430", e.hora !== "dia"); for (const x of [-4.5, 4.5]) { tree(s, x, -5); lamp(s, x * 0.7, -1.5, e.hora === "noche"); } },
  parque: (s, e) => { suelo(s, noise("#44cc38", ["#60e448", "#34b030"], 20, 20)); box(s, 2.4, 0.03, 40, M("#d8c49a"), 0, 0.01, -8); for (let i = 0; i < 16; i++) tree(s, (i % 2 ? 1 : -1) * (3.4 + rnd() * 5), 1 - i * 1.1, 0.8 + rnd() * 0.5); for (const x of [-2.2, 2.2]) { box(s, 0.6, 0.1, 1.6, M("#a06a38"), x, 0.55, -2.5); box(s, 0.1, 0.6, 1.6, M("#a06a38"), x * 1.13, 0.9, -2.5); lamp(s, x, -5, e.hora === "noche"); } },
  bosque: (s) => { suelo(s, noise("#35602e", ["#47783a", "#284a24", "#6a5030"], 20, 20)); for (let i = 0; i < 70; i++) { const x = (rnd() - 0.5) * 26, z = -2.5 - rnd() * 16; const h = 2.5 + rnd() * 2.5; cyl(s, 0.14, 0.22, h * 0.5, M("#5a3a24"), x, h * 0.25, z, 8); for (let k = 0; k < 3; k++) cone(s, 1.1 - k * 0.25, h * 0.4, M("#245a30", { flatShading: true }), x, h * (0.5 + k * 0.22), z, 8); } },
  cementerio: (s) => { suelo(s, noise("#3c4a34", ["#4a5a40", "#2e3a2a"], 20, 20)); for (let i = 0; i < 24; i++) { const x = ((i % 6) - 2.5) * 1.8, z = -2.6 - Math.floor(i / 6) * 2; box(s, 0.7, 0.95, 0.18, M("#8a8e98"), x, 0.45, z, 0.09).rotation.z = (rnd() - 0.5) * 0.15; box(s, 0.34, 0.06, 0.02, M("#3a3e48"), x, 0.65, z + 0.1); } for (const x of [-6, 6]) { cyl(s, 0.2, 0.35, 3, M("#2a1e18"), x, 1.5, -6); for (const d of [-1, 1]) cyl(s, 0.06, 0.1, 1.6, M("#2a1e18"), x + d * 0.5, 3.1, -6).rotation.z = -d * 0.8; } },
  playa: (s) => { suelo(s, noise("#e8cc8c", ["#f4dca0", "#d4b470"], 20, 20)); box(s, 60, 0.05, 26, M("#2a90d8", { roughness: 0.15, metalness: 0.3 }), 0, 0.01, -17); for (let i = 0; i < 6; i++) box(s, 5 + rnd() * 5, 0.03, 0.14, G("#ffffff", 0.5), (rnd() - 0.5) * 16, 0.05, -4.5 - i * 1.8); for (const x of [-4.5, 5]) { cyl(s, 0.14, 0.22, 3.4, M("#8a6034"), x, 1.7, -2.5).rotation.z = x > 0 ? 0.14 : -0.14; for (let i = 0; i < 6; i++) { const l = box(s, 1.7, 0.06, 0.45, M("#2f9a48"), x * 1.05 + Math.cos(i) * 0.7, 3.4, -2.5 + Math.sin(i) * 0.7, 0.03); l.rotation.y = -i; l.rotation.z = -0.3 * Math.sign(Math.cos(i)); } } },
  aula: (s) => classroom(s),
  pasillo: (s) => corridor(s),
  cuarto: (s, e) => { cuartoBase(s, "#8fb0e0", planks(3, 3)); cama(s, -2.6, -2.8, "#2f6fe4"); ventana(s, 1.4, e.hora === "noche"); estante(s, 3.6, -4.2, ["#d8453c", "#f0b428", "#2f9a55"]); box(s, 3, 0.03, 2.2, M("#c0405a"), 0, 0.02, -0.6, 0.01); },
  sala: (s, e) => { cuartoBase(s, "#e8c89a", planks(3, 3)); box(s, 3.6, 0.55, 1.1, M("#2f8a70"), -0.8, 0.5, -3.4, 0.15); box(s, 3.6, 0.9, 0.35, M("#2f8a70"), -0.8, 1.0, -3.9, 0.15); for (const x of [-2.6, 1]) box(s, 0.4, 0.85, 1.1, M("#267060"), x, 0.65, -3.4, 0.15); box(s, 1.6, 1, 0.1, M("#111"), 3, 1.9, -4.4, 0.03); box(s, 1.45, 0.85, 0.02, G("#5a80d0", 0.7), 3, 1.9, -4.33); ventana(s, -3.4, e.hora === "noche"); },
  cocina: (s, e) => { cuartoBase(s, "#f4e4b0", tex(128, 128, (g) => { g.fillStyle = "#eee"; g.fillRect(0, 0, 128, 128); g.fillStyle = "#70909a"; g.fillRect(0, 0, 64, 64); g.fillRect(64, 64, 64, 64); }, 20, 20)); for (let x = -4; x <= 1; x += 1.25) { box(s, 1.2, 1, 0.8, M("#e86a50"), x, 0.5, -4.1, 0.04); box(s, 1.2, 0.9, 0.5, M("#e86a50"), x, 3.2, -4.3, 0.04); } box(s, 6.3, 0.1, 0.9, M("#5a5e68"), -1.5, 1.05, -4.1); box(s, 1.3, 2.7, 0.9, M("#e8eef4", { metalness: 0.4 }), 3.4, 1.35, -4, 0.1); ventana(s, -1.2, e.hora === "noche"); },
  hospital: (s, e) => { cuartoBase(s, "#dceee8", tex(128, 128, (g) => { g.fillStyle = "#e8f0ee"; g.fillRect(0, 0, 128, 128); g.strokeStyle = "#b8c8c4"; g.lineWidth = 4; g.strokeRect(0, 0, 128, 128); }, 30, 30)); cama(s, -2.4, -2.8, "#8ac8e8"); box(s, 1.1, 0.8, 0.15, M("#222a34"), 1.2, 2.3, -4.4, 0.05); box(s, 0.9, 0.05, 0.02, G("#40ff80", 3), 1.2, 2.3, -4.3); box(s, 0.9, 0.24, 0.05, G("#ff2a3a", 1.5), 3.2, 3.2, -4.45); box(s, 0.24, 0.9, 0.05, G("#ff2a3a", 1.5), 3.2, 3.2, -4.45); },
  biblioteca: (s) => { cuartoBase(s, "#7a5238", planks(4, 4)); for (const x of [-3.6, -1.2, 1.2, 3.6]) estante(s, x, -4.2, ["#8a2a2a", "#2a5a8a", "#2a7a4a", "#c89a30", "#6a3a8a"]); },
  tienda: (s) => { cuartoBase(s, "#f0e8d8", bricks("#d8d0c0", "#a8a090", 16, 16)); for (const x of [-3.4, 0, 3.4]) estante(s, x, -4.2, ["#e8403c", "#f8c028", "#38a0e8", "#40b860", "#e870b0"]); box(s, 1.8, 1.05, 0.8, M("#c85a30"), 2.8, 0.52, -1.8, 0.05); },
  cancha: (s) => { suelo(s, planks(14, 14)); box(s, 16, 5, 0.3, M("#d8dce8"), 0, 2.5, -8); box(s, 16, 1.2, 0.35, M("#2456b8"), 0, 0.6, -7.95); box(s, 1.8, 1.2, 0.08, M("#fff"), 0, 3.2, -7.7); mesh(s, new THREE.TorusGeometry(0.4, 0.04, 8, 30), M("#e8622a"), 0, 2.8, -7.2).rotation.x = 1.57; for (const x of [-5, 5]) for (let j = 0; j < 3; j++) box(s, 3.6, 0.3, 0.8, M("#8a5a38"), x, 0.4 + j * 0.55, -5.4 - j * 0.7); },
  refugio: (s) => { cuartoBase(s, "#6a7078", noise("#4a4c54", ["#5a5c64", "#3c3e46"], 16, 16)); box(s, 2.6, 3.2, 0.2, metal("#8a929c"), 0, 1.6, -4.45, 0.1); mesh(s, new THREE.TorusGeometry(0.5, 0.08, 10, 30), metal("#d8a020"), 0, 1.7, -4.25); for (const x of [-3.6, 3.6]) for (let j = 0; j < 3; j++) box(s, 1.1, 0.8, 0.8, M("#8a6a40"), x, 0.4 + j * 0.82, -3.9, 0.04); const l = new THREE.PointLight("#ffb050", 10, 9); l.position.set(0, 3.6, -1); s.add(l); },
  cueva: (s) => { suelo(s, noise("#3a3038", ["#4a3e48", "#2a2228"], 16, 16)); for (let i = 0; i < 90; i++) mesh(s, new THREE.IcosahedronGeometry(0.6 + rnd() * 1.4, 0), M("#584858", { flatShading: true }), (rnd() - 0.5) * 16, rnd() * 6, -4.5 - rnd() * 3); for (let i = 0; i < 10; i++) { const x = (rnd() - 0.5) * 8; cone(s, 0.16, 0.7 + rnd(), G(["#40e0ff", "#b060ff"][i % 2], 2), x, 0.3, -3 - rnd(), 6); } },
  policia: (s) => { cuartoBase(s, "#a8b8cc", bricks("#8a8e98", "#60646c", 14, 14)); box(s, 2.8, 1.1, 0.9, M("#2a3a5a"), 2.4, 0.55, -3.2, 0.06); plano(s, 2.6, 0.8, label("POLICÍA", "#1a2a5a", "#ffd21f"), 0, 3.4, -4.45); for (let x = -4.4; x < -1.4; x += 0.4) cyl(s, 0.04, 0.04, 3, metal("#444c58"), x, 1.5, -3.6); },
  faro: (s, e) => { suelo(s, noise("#5a6a50", ["#6a7a5c", "#48563e"], 20, 20)); const g = grp(s, 0, 0, -8); for (let i = 0; i < 6; i++) cyl(g, 1.38 - i * 0.12, 1.5 - i * 0.12, 1.3, M(i % 2 ? "#e8e4da" : "#c83c34"), 0, 0.65 + i * 1.3, 0, 24); cyl(g, 0.62, 0.62, 0.8, G("#ffe9a0", 3), 0, 8.2, 0); cone(g, 1, 0.9, M("#7a2420"), 0, 9.05, 0); box(g, 1.1, 1.8, 0.2, M("#5a3424"), 0, 0.9, 1.45, 0.04); },
};
// --- relleno de cada lugar: muebles y detalles para que nunca se vea una pared vacia ---
const cuadro = (s, x, y, c) => { box(s, 1, 0.75, 0.08, M("#5a3a22"), x, y, -4.44); box(s, 0.86, 0.61, 0.1, M(c), x, y, -4.43); ball(s, 0.13, M("#ffd860"), x - 0.2, y + 0.1, -4.37).scale.z = 0.2; };
const planta = (s, x, z) => { cyl(s, 0.28, 0.2, 0.5, M("#c0603a"), x, 0.25, z); for (let i = 0; i < 7; i++) ball(s, 0.22, M("#3a8a44", { flatShading: true }), x + Math.cos(i) * 0.2, 0.75 + (i % 3) * 0.2, z + Math.sin(i) * 0.2); };
const lampara = (s, x) => { cyl(s, 0.02, 0.02, 0.7, M("#333"), x, 4.4, -2.5); cone(s, 0.4, 0.3, M("#e8a030"), x, 4, -2.5); ball(s, 0.12, G("#fff0b0", 2), x, 3.86, -2.5); };
const puertaPared = (s, x, c) => { box(s, 1.5, 3, 0.1, M("#f4efe4"), x, 1.5, -4.45); box(s, 1.3, 2.85, 0.14, M(c), x, 1.43, -4.43, 0.02); ball(s, 0.07, metal("#e8b030"), x + 0.45, 1.4, -4.32); };
const RELLENO = {
  hospital: (s) => { cama(s, 2.7, -2.8, "#f0a0b0"); for (const x of [-4, 1]) { box(s, 0.9, 2.6, 0.08, M("#58b0b8"), x, 1.6, -3.2, 0.03); box(s, 1, 0.07, 0.1, metal("#aaa"), x, 2.95, -3.2); }
    cyl(s, 0.03, 0.03, 2.2, metal("#b8c0cc"), -1.1, 1.1, -3); box(s, 0.3, 0.42, 0.12, M("#d8f0ff"), -1.1, 2.1, -3, 0.06); puertaPared(s, -3.2, "#7aa8c8"); ventana(s, 2.6, false); cuadro(s, -0.6, 2.9, "#e86a70"); planta(s, 4.3, -3.6); lampara(s, 0); },
  cuarto: (s) => { cuadro(s, -1.2, 2.8, "#e8806a"); cuadro(s, -2.6, 3.2, "#58b888"); planta(s, 0.2, -3.8); puertaPared(s, -0.2, "#a86a3a"); box(s, 0.6, 0.6, 0.5, M("#8a5a38"), -1.1, 0.3, -3.9, 0.04); ball(s, 0.2, G("#ffd880", 1.5), -1.1, 0.85, -3.9); lampara(s, 1); },
  sala: (s) => { cuadro(s, -1.4, 2.7, "#6a8ad8"); cuadro(s, 0.1, 2.9, "#e8b848"); planta(s, 1.9, -3.8); planta(s, -4.3, -3); puertaPared(s, 4.3, "#8a4a2a"); box(s, 1.4, 0.35, 0.8, M("#8a5a38"), -0.6, 0.3, -1.9, 0.05); lampara(s, -1); },
  cocina: (s) => { box(s, 2, 0.12, 1.2, M("#a86a3a"), 2, 0.95, -2.2, 0.03); for (const x of [1.2, 2.8]) cyl(s, 0.06, 0.06, 0.95, M("#7a4a26"), x, 0.47, -2.2); ball(s, 0.16, M("#e8402c"), 1.7, 1.17, -2.2); ball(s, 0.14, M("#f0b820"), 2.1, 1.15, -2.1); cyl(s, 0.22, 0.18, 0.3, metal("#c8ced8"), -2.8, 1.25, -4.1); cuadro(s, 1.4, 3.1, "#58a860"); lampara(s, 2); },
  aula: (s) => { cuadro(s, -4, 2.8, "#e8806a"); planta(s, 4.4, -3.8); lampara(s, -2); lampara(s, 2); },
  pasillo: (s) => { planta(s, -1.9, -3); planta(s, 1.9, -6); },
  biblioteca: (s) => { box(s, 2.2, 0.12, 1, M("#8a5a38"), 2.4, 0.9, -2, 0.03); for (let i = 0; i < 4; i++) box(s, 0.5, 0.1, 0.36, M(["#8a2a2a", "#2a5a8a", "#2a7a4a", "#c89a30"][i]), 2.4, 1.02 + i * 0.1, -2); lampara(s, -2); lampara(s, 2); },
  tienda: (s) => { for (const x of [-4, -3]) box(s, 0.8, 0.8, 0.8, M("#b88a50"), x, 0.4, -2.4, 0.04); box(s, 0.5, 0.35, 0.4, M("#333a48"), 2.8, 1.25, -1.8, 0.04); plano(s, 3, 0.7, label("LA TIENDA", "#c0302a", "#fff"), 0, 3.6, -4.4); lampara(s, -2); lampara(s, 2); },
  policia: (s) => { cuadro(s, -0.4, 2.3, "#88a0c0"); puertaPared(s, 4.2, "#3a4a6a"); planta(s, 0.6, -3.8); lampara(s, 0); },
  calle: (s) => { for (const x of [-2.6, 2.7]) { box(s, 1.3, 0.1, 0.5, M("#a06a38"), x, 0.5, -3.5); box(s, 1.3, 0.5, 0.08, M("#a06a38"), x, 0.85, -3.75); } cyl(s, 0.2, 0.2, 0.6, M("#d8342c"), -3.2, 0.3, -1.8); planta(s, 3.3, -2); },
  plaza: (s) => { for (const x of [-3, 3]) { cyl(s, 0.05, 0.05, 1.6, M("#eee"), x, 0.8, -2.6); cone(s, 0.9, 0.4, M(x < 0 ? "#e8403c" : "#38a0e8"), x, 1.8, -2.6, 10); box(s, 1.2, 0.7, 0.7, M("#c8904a"), x, 0.35, -2.6, 0.04); for (let i = 0; i < 6; i++) ball(s, 0.11, M(["#f0b820", "#e8402c", "#60b840"][i % 3]), x - 0.4 + i * 0.16, 0.8, -2.5); } },
};
// gente al fondo, para que el pueblo se vea vivo
const FONDO = { hospital: ["doctor", "abuela"], calle: ["amigo", "abuela"], plaza: ["mama", "hermano", "abuelo"], parque: ["amiga", "hermano"], aula: ["amigo", "amiga", "hermana"], pasillo: ["maestra", "amigo"], tienda: ["abuelo"], biblioteca: ["anciano"], policia: ["policia"], cancha: ["amigo", "hermano"], playa: ["amiga"] };

const INTERIOR = ["aula", "pasillo", "cuarto", "sala", "cocina", "hospital", "biblioteca", "tienda", "refugio", "policia", "cueva"];

// --- personajes ---
const ELENCO = {
  protagonista: { shirt: "#2458d8", hair: "#4a2a18", style: "spiky", iris: "#1f86e8" },
  hermana: { shirt: "#f4c21f", pants: "#2756b8", hair: "#171218", style: "tails", iris: "#7a4a22", overall: true, h: 0.86 },
  hermano: { shirt: "#e8742a", style: "cap", h: 0.86 },
  mama: { shirt: "#c8407a", style: "long", hair: "#5a2a14", iris: "#6a3a1a", h: 1.06 },
  papa: { shirt: "#3a6a50", pants: "#3a3430", style: "side", hair: "#2a1a10", h: 1.12 },
  abuelo: { shirt: "#8a7a5a", style: "side", hair: "#d8d8e0", h: 1.02 },
  abuela: { shirt: "#8a62a8", style: "long", hair: "#e4e4ea", h: 0.96 },
  amigo: { shirt: "#2f9a55", style: "side", hair: "#e2b23c", skin: "#f6cfaa", iris: "#3a8a4a" },
  amiga: { shirt: "#8a52c8", style: "long", hair: "#8a3a1c", skin: "#c98a5e", iris: "#4a2a14" },
  maestra: { shirt: "#b8383c", style: "long", hair: "#1c1410", skin: "#b87a50", h: 1.08 },
  policia: { shirt: "#1c2e5a", pants: "#141c34", style: "cap", h: 1.1 },
  doctor: { shirt: "#eef4f8", pants: "#4a90a8", style: "side", hair: "#3a2a1a", h: 1.08 },
  anciano: { shirt: "#4a4038", style: "long", hair: "#b8b8c0", skin: "#d8a880" },
  alcalde: { shirt: "#22222c", pants: "#181820", style: "side", hair: "#70707a", h: 1.1 },
  misterioso: { shirt: "#14121c", pants: "#0c0a12", hair: "#08060c", style: "long", iris: "#e02030", skin: "#cfc8d8", h: 1.15 },
  sombra: { shadow: true, style: "spiky", h: 1.45 },
};
const GENTE = [ELENCO.amigo, ELENCO.amiga, { shirt: "#c83a3a", style: "cap" }, { shirt: "#e8742a", hair: "#14100e", skin: "#8a5436", iris: "#3a2010" }, { shirt: "#3aa8b8", style: "tails", hair: "#c8642a" }, ELENCO.mama, ELENCO.abuelo, ELENCO.papa];

// --- efectos ---
function lluvia(s, color, n, largo, vel) { const g = grp(s), m = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.65 }), geo = new THREE.BoxGeometry(0.012, largo, 0.012); if (largo < 0.05) { geo.dispose(); } const geo2 = largo < 0.05 ? new THREE.SphereGeometry(0.025, 6, 4) : geo;
  for (let i = 0; i < n; i++) { const q = new THREE.Mesh(geo2, m); q.userData.p = [(rnd() - 0.5) * 9, rnd() * 6, (rnd() - 0.6) * 6]; g.add(q); }
  return (t) => g.children.forEach((q) => { const [x, y, z] = q.userData.p; q.position.set(x, (((y - t * vel) % 6) + 6) % 6, z); }); }
function confeti(s) { const cols = ["#ff3860", "#ffd21f", "#32c8ff", "#50e070", "#b060ff"], g = grp(s); for (let i = 0; i < 130; i++) { const q = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.04, 0.01), G(cols[i % 5], 1)); q.userData.p = [(rnd() - 0.5) * 7, rnd() * 5, (rnd() - 0.6) * 4]; g.add(q); }
  return (t) => g.children.forEach((q, i) => { const [x, y, z] = q.userData.p; q.position.set(x, (((y - t * 1.3) % 5) + 5) % 5, z); q.rotation.set(t * 3 + i, t * 2, i); }); }
const AURA = { aura_azul: "#38c8ff", aura_roja: "#ff3040", aura_morada: "#a040ff", aura_dorada: "#ffc820", aura_verde: "#40ff80" };
function efecto(s, nombre) {
  if (AURA[nombre]) { const a = aura(s, AURA[nombre], 0.8, 2.6), sp = sparks(s, AURA[nombre], 60, 3, 3, 2); const l = new THREE.PointLight(AURA[nombre], 1.2, 4); l.position.set(0, 1.4, 1); s.add(l); return (t) => { a.rotation.y = t * 3; sp.userData.tick(t); }; }
  if (nombre === "chispas") { const sp = sparks(s, "#ffd860", 90, 4, 3.5, 3); return (t) => sp.userData.tick(t); }
  if (nombre === "lluvia") return lluvia(s, "#a8c8ff", 420, 0.28, 7);
  if (nombre === "nieve") return lluvia(s, "#ffffff", 260, 0.01, 0.8);
  if (nombre === "niebla") { s.fog = new THREE.Fog("#8a90a8", 4.5, 24); }
  if (nombre === "fuego") { const g = grp(s); for (let i = 0; i < 36; i++) { const x = (i % 2 ? 1 : -1) * (1.2 + rnd() * 2.6), z = -0.6 - rnd() * 3; const c = cone(g, 0.16 + rnd() * 0.18, 0.6 + rnd(), G(["#ff5a10", "#ffb020"][i % 2], 2.2), x, 0.4, z, 7); c.castShadow = false; } const l = new THREE.PointLight("#ff7020", 14, 9); l.position.set(0, 1.5, -0.5); s.add(l); return (t) => g.children.forEach((c, i) => c.scale.set(1, 0.8 + 0.35 * Math.abs(Math.sin(t * 9 + i)), 1)); }
  if (nombre === "corazones") { const g = grp(s); for (let i = 0; i < 26; i++) { const h = grp(g, (rnd() - 0.5) * 3, rnd() * 2.6, (rnd() - 0.5) * 1.5); for (const d of [-1, 1]) ball(h, 0.06, G("#ff3870", 2), d * 0.045, 0.03, 0); cone(h, 0.093, 0.12, G("#ff3870", 2), 0, -0.045, 0).rotation.z = Math.PI; } return (t) => g.children.forEach((h, i) => (h.position.y = (i * 0.37 + t * 0.6) % 2.8)); }
  if (nombre === "confeti") return confeti(s);
  return null;
}

function nubes(s, hora) {
  const m = new THREE.MeshStandardMaterial({ color: hora === "tarde" ? "#ffb8c8" : "#ffffff", emissive: hora === "tarde" ? "#6a2a40" : "#8a96b0", emissiveIntensity: 0.45, flatShading: false, fog: false });
  for (let i = 0; i < 9; i++) { const g = grp(s, (i - 4) * 9 + rnd() * 5, 9 + rnd() * 12, -48 - rnd() * 8); for (let k = 0; k < 7; k++) ball(g, 1.3 + rnd() * 1.4, m, (k - 3) * 1.4, rnd() * 1.2, rnd()).castShadow = false; }
}
// polvo al caer, para que se note el peso
function polvo(s) {
  const m = new THREE.MeshBasicMaterial({ color: "#f4ead8", transparent: true, depthWrite: false }), g = grp(s);
  for (let i = 0; i < 12; i++) ball(g, 0.11, m, 0, 0, 0).castShadow = false;
  return (x, z, k) => { g.visible = k > 0 && k < 1; m.opacity = 0.75 * (1 - k); g.children.forEach((q, i) => { const a = i * 0.524; q.position.set(x + Math.cos(a) * (0.3 + k * 0.8), 0.08 + k * 0.2, z + Math.sin(a) * (0.3 + k * 0.8)); q.scale.setScalar(1 - k * 0.5); }); };
}
// destello de rayos al cambiar de lugar
const rayos = (() => {
  const t = tex(512, 512, (g) => { g.translate(256, 256); g.rotate(-0.5); ["#7a3cff", "#ffd21f", "#21d0b2"].forEach((c, i) => { g.fillStyle = c; g.fillRect(-400, -150 + i * 100, 800, 104); }); });
  const q = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 1.2), new THREE.MeshBasicMaterial({ map: t, transparent: true, depthTest: false, depthWrite: false, fog: false }));
  q.renderOrder = 99; return q;
})();

const FIESTA = ["#ff2d6f", "#ffd21f", "#21d0ff", "#5ee04a", "#b45cff", "#ff8a1c"];
function adornos(s, lugar, interior, ticks) {
  if (["cueva", "cementerio", "bosque"].includes(lugar)) return;
  const y = interior ? 4.0 : 4.6, z = interior ? -3.6 : -4.5, ancho = interior ? 9 : 14, bombillos = [];
  for (let i = 0; i <= 26; i++) { const k = i / 26, x = (k - 0.5) * ancho, cuelga = y - Math.sin(k * Math.PI * 3) ** 2 * 0.45;
    if (interior || i % 2) bombillos.push(ball(s, 0.08, G(FIESTA[i % 6], 1.6), x, cuelga, z));
    else { const b = cone(s, 0.22, 0.44, M(FIESTA[i % 6], { side: THREE.DoubleSide }), x, cuelga - 0.2, z, 3); b.rotation.x = Math.PI; b.scale.z = 0.12; } }
  const brillo = grp(s), geo = new THREE.OctahedronGeometry(0.045, 0);
  for (let i = 0; i < 26; i++) { const q = new THREE.Mesh(geo, G(FIESTA[i % 6], 1.3)); q.userData.p = [(rnd() - 0.5) * 7, 0.4 + rnd() * 3.6, -0.8 - rnd() * 2.6]; brillo.add(q); }
  ticks.push((t) => { bombillos.forEach((b, i) => b.scale.setScalar(1 + 0.3 * Math.sin(t * 7 + i * 2))); brillo.children.forEach((q, i) => { const [x, yy, zz] = q.userData.p; q.position.set(x, yy + Math.sin(t * 1.5 + i) * 0.2, zz); q.rotation.y = t * 3 + i; q.scale.setScalar(0.5 + Math.abs(Math.sin(t * 3 + i))); }); });
}

// ================= MOTOR DE ESCENAS =================
const camera = new THREE.PerspectiveCamera(45, W / H, 0.1, 300);
const comp = new EffectComposer(R);
const pass = new RenderPass(new THREE.Scene(), camera);
comp.addPass(pass); comp.addPass(new UnrealBloomPass(new THREE.Vector2(W, H), 0.6, 0.45, 0.93)); comp.addPass(new OutputPass());
comp.addPass(new ShaderPass({ uniforms: { tDiffuse: { value: null } },
  vertexShader: "varying vec2 v; void main(){ v = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
  fragmentShader: "uniform sampler2D tDiffuse; varying vec2 v; void main(){ vec3 c = texture2D(tDiffuse, v).rgb; float g = dot(c, vec3(0.299, 0.587, 0.114)); c = mix(vec3(g), c, 1.32); c = (c - 0.5) * 1.06 + 0.515; gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0); }" }));

function armar(i) {
  const e = PLAN[i]; seed = 31 + i * 97;
  const interior = INTERIOR.includes(e.lugar);
  const hora = HORA[e.hora] || HORA.dia;
  const s = newScene(interior && e.hora !== "noche" ? { top: "#3a1c70", bot: "#6a34b0", hemi: "#ffffff", sun: "#fff0d8", sunI: 1.3, hemiI: 1.35 } : { ...hora, fog: [28, 110] });
  if (e.hora === "noche" && !interior) stars(s);
  const ticks = [];
  PARED = PAREDES[e.lugar] || PAREDES.sala;
  (LUGAR[e.lugar] || LUGAR.calle)(s, e);
  adornos(s, e.lugar, interior, ticks);
  if (RELLENO[e.lugar]) RELLENO[e.lugar](s);
  if (e.efecto === "apagon") s.children.filter((c) => c.isLight).forEach((c) => (c.intensity *= 0.25));
  if (!interior && e.hora !== "noche") nubes(s, e.hora);
  const fx = efecto(s, e.efecto || (e.accion === "celebrar" ? "confeti" : "")); if (fx) ticks.push(fx);
  if (e.grande && GRANDE[e.grande]) { const anima = GRANDE[e.grande](s); if (typeof anima === "function") ticks.push(anima); }
  const POS = [[0, 0, 0], [-1.05, 0, -0.5], [1.1, 0, -0.7], [-1.9, 0, -1.5]];
  const nombres = (e.personajes && e.personajes.length ? e.personajes : ["protagonista"]).slice(0, 4);
  const actores = [];
  nombres.forEach((n, k) => {
    if (n === "todos") { for (let j = 0; j < 7; j++) actores.push({ c: person(s, GENTE[j]), at: [(j % 4 - 1.5) * 1.3 + (j > 3 ? 0.6 : 0), 0, -1.6 - Math.floor(j / 4) * 1.3], extra: true }); return; }
    actores.push({ c: person(s, ELENCO[n] || ELENCO.protagonista), at: POS[k], n });
  });
  const fondo = [];
  if (e.toma !== "pantalla" && !nombres.includes("todos")) (FONDO[e.lugar] || []).filter((n) => !nombres.includes(n)).forEach((n, k) => {
    fondo.push({ c: person(s, ELENCO[n]), x: [-2.7, 2.6, -0.9][k], z: [-1.9, -2.3, -2.9][k], fase: k * 2 + i });
  });
  const lider = actores.find((a) => !a.extra) || actores[0];
  if (lider.extra) lider.at = [0, 0, 0];
  let obj = e.accesorio;
  const enMano = MANO[obj] || (e.objeto && e.objeto.length);
  if (PUESTO[obj]) PUESTO[obj](lider.c);
  if (MANO[obj]) { const g = grp(lider.c.arms[1].e, 0, -0.3, 0.06); MANO[obj](g, e.texto); lider.mano = g; }
  else if (e.objeto && e.objeto.length) { const g = grp(lider.c.arms[1].e, 0, -0.3, 0.1); objetoLibre(g, e.objeto); lider.mano = g; }
  // texto en pizarra / cartel flotante / pantalla de alerta
  if (e.texto && obj !== "cartel") {
    if (e.toma === "pantalla") { const g = grp(s, 0, 1.5, 1.5); box(g, 0.82, 1.45, 0.07, M("#0c0e14"), 0, 0, 0, 0.07); const p = new THREE.Mesh(new THREE.PlaneGeometry(0.72, 1.32), new THREE.MeshBasicMaterial({ map: label(e.texto, "#5a0814", "#ffffff", 400, 730), toneMapped: false })); p.position.z = 0.037; g.add(p); }
    else plano(s, 3, 0.9, label(e.texto, "#1c3a30", "#ffffff", 768, 230), 0, 3.0, interior ? -4.3 : -3);
  }
  const l = new THREE.PointLight("#fff0e0", e.hora === "noche" ? 3 : 1.5, 6); l.position.set(1, 2, 2); s.add(l);
  ticks.push((t) => fondo.forEach((f, k) => { const anda = k === 0; const x = anda ? f.x + ((t * 0.7 + i) % 3) - 1 : f.x;
    f.c.set({ at: [x, 0, f.z], ry: anda ? 1.3 : -f.x * 0.3, expr: e.expresion === "scream" ? "shock" : "neutral", pose: anda ? "run" : "idle", t: anda ? t * 0.45 : t + f.fase }); }));
  const cambio = i > 0 && PLAN[i - 1].lugar !== e.lugar;
  return { polvo: polvo(s), cambio, s, e, actores, lider, ticks, enMano, dos: actores.length > 1 && !actores[1].extra && !actores[0].extra, i };
}

// camara: [posicion inicial, posicion final, mirada, fov]
function camara(e, h, interior) {
  const y = 1.55 * h;
  const C = {
    general: [[3, 3.2, 7.4], [1, 2.4, 5.6], [0, 1.3, -1.2], 48],
    medio: [[-2.3, 2.3, 5], [-1.2, 2, 4], [-0.3, 1.25 * h, -0.3], 42],
    cara: [[0.45, y + 0.1, 3], [0.15, y + 0.05, 2.5], [0, y - 0.1, 0], 37],
    ojos: [[0.05, y + 0.06, 2.2], [0, y + 0.05, 1.85], [0, y, 0], 34],
    bajo: [[-1.4, 0.45, 3.4], [-0.6, 0.55, 3], [0, 1.6 * h, 0], 52],
    arriba: [[4, interior ? 4.2 : 9, 6], [2.4, interior ? 3.9 : 7.5, 4.6], [0, 0.6, -1], 48],
    lado: [[4.4, 1.9, 3.2], [3.6, 1.75, 2], [-0.4, 1.25, -0.6], 44],
    espalda: [[0.9, 2.3, -2.7], [0.6, 2.2, -2.2], [-0.2, 1.4, 2], 52],
    seguir: [[0.6, 2.1, 5.2], [0.3, 1.9, 4.2], [0, 1.2, 0], 48],
    pantalla: [[0, 1.6, 4], [0, 1.55, 3.6], [0, 1.45, 0], 40],
  };
  const c = C[e.toma] || C.medio;
  if (e.lugar === "pasillo" && ["lado", "arriba", "espalda"].includes(e.toma)) return C.medio;
  if (e.toma === "espalda" && !["correr", "caminar"].includes(e.accion)) return C.medio;
  if (e.toma === "espalda" && interior) return C.lado;
  return c;
}

// ---------- tiempos: cada escena empieza cuando se dice su palabra ----------
const norm = (w) => String(w).toLowerCase().normalize("NFKD").replace(/[^a-z0-9]/g, "");
const TOTAL = Math.max(30 * 20, Math.ceil(((WO.length ? WO[WO.length - 1][1] : 40) + 1.2) * 30));
const inicios = [0];
let idx = 0;
for (let i = 1; i < PLAN.length; i++) {
  const prev = inicios[i - 1], par = prev + Math.max(30, Math.round((TOTAL - prev) / (PLAN.length - i + 1)));
  let f = par;
  for (let j = idx; j < WO.length; j++) { const wf = Math.round(WO[j][1] * 30); if (norm(WO[j][0]) === PLAN[i].palabra && wf >= prev + 30 && wf <= par + 60) { f = wf; idx = j + 1; break; } }
  if (f >= TOTAL - 20) break;
  inicios.push(f);
}

let actual = null, actualI = -1;
window.TOTAL = TOTAL;
window.renderFrame = (f) => {
  let i = inicios.length - 1; while (i > 0 && f < inicios[i]) i--;
  if (i !== actualI) {
    rayos.parent?.remove(rayos);
    if (actual) actual.s.traverse((o) => { o.geometry?.dispose(); for (const m of [].concat(o.material || [])) { m.map?.dispose(); m.dispose(); } o.shadow?.map?.dispose(); });
    actual = armar(i); actualI = i;
  }
  const { s, e, actores, lider, ticks, enMano, dos, cambio: cambioDe, polvo: puff } = actual;
  const dur = (i + 1 < inicios.length ? inicios[i + 1] : TOTAL) - inicios[i];
  const t = (f - inicios[i]) / 30, u = (f - inicios[i]) / dur;
  // cada palabra de la voz mueve a los personajes
  let pw = 0, n = 0; for (let j = 0; j < WO.length && WO[j][1] <= f / 30; j++) { pw = WO[j][1]; n = j; }
  const voz = WO.length ? Math.exp(-Math.max(0, f / 30 - pw) * 9) : 0;
  const susto = ["shock", "scream"].includes(e.expresion);
  let golpe = 0, caida = -1;
  const avanza = e.accion === "correr" ? -2.6 : e.accion === "caminar" ? -1 : 0;
  actores.forEach((a, k) => {
    const soy = a === lider;
    let pose = { quieto: "idle", correr: "run", caminar: "run", asustado: "scared", celebrar: "up", sentado: "sit", muneca: "wrist", dar_mano: "reach", pelear: "menace", caer: "idle" }[e.accion] || "idle";
    if (a.n === "sombra" || a.n === "misterioso") pose = "menace";
    else if (!soy && ["muneca", "dar_mano"].includes(pose.replace("wrist", "muneca").replace("reach", "dar_mano"))) pose = "idle";
    const z = a.at[2] - avanza * u * (e.toma === "espalda" ? -1 : 1) - (avanza ? 1 : 0);
    let ry = e.toma === "espalda" && avanza ? Math.PI : a.at[0] * -0.2;
    // conversacion: los dos primeros se miran
    if (dos && !avanza && k < 2 && ["lado", "medio", "general", "arriba"].includes(e.toma)) ry = k === 0 ? -0.75 : 0.95;
    // impulso, salto y golpe al caer
    let jump = 0, sq = 1, giro = 0, manotea = 0;
    const salto = (x, alto) => { // x en segundos desde que empieza el impulso
      if (x < 0) return; if (x < 0.14) sq = 1 - 0.2 * (x / 0.14);
      else if (x < 0.56) { const q = (x - 0.14) / 0.42; jump = alto * 4 * q * (1 - q); sq = 1 + 0.16 * (1 - q); }
      else if (x < 0.86) { const q = (x - 0.56) / 0.3; sq = 1 - 0.26 * (1 - q) * Math.cos(q * 7); if (soy) { golpe = Math.max(golpe, 1 - q); caida = q; } } };
    if (e.accion === "celebrar") salto((t + k * 0.13) % 1.1, 0.55);
    else if (e.accion === "caer" && soy) { const q = Math.max(0, t - 0.35); if (q < 0.55) { giro = Math.sin(q * 38) * 0.22 * (q / 0.55); manotea = t > 0.35 ? 1 : 0; } else { const z = Math.min(1, (q - 0.55) / 0.3); giro = 1.45 * z * z; manotea = 1 - z; if (z >= 1) { const w = Math.min(1, (q - 0.85) / 0.4); caida = w; golpe = Math.max(golpe, 1 - w); } } }
    else if (susto && pose !== "sit") salto(t - 0.08 - k * 0.17, a.n === "sombra" ? 0 : 0.35); // los demas reaccionan despues
    else if (soy && cambioDe && t < 0.9) salto(t + 0.3, 0.9);
    const gesto = soy && pose === "idle" && !enMano && n % 7 < 3 ? (n % 14 < 7 ? 1 : -1) * (0.35 + 0.65 * voz) : 0;
    a.c.set({ at: [a.at[0], pose === "sit" ? -0.3 : 0, avanza ? z : a.at[2]], ry, expr: a.extra ? (susto ? "shock" : "neutral") : e.expresion, pose, t: t + k * 0.4,
      jump, sq: sq * (1 + (soy ? 0.025 : 0) * voz), nod: soy ? voz * 0.12 : 0, gesto });
    if (giro || manotea) { a.c.root.rotation.z = giro; a.c.root.position.x += giro * 0.6; if (manotea) a.c.arms.forEach((br, j) => br.p.rotation.set(Math.sin(t * 22 + j * 3) * 1.2, 0, (j ? 1 : -1) * 1.9)); }
    if (soy && enMano && !["run", "up", "scared"].includes(pose)) { const br = a.c.arms[1]; br.p.rotation.set(-0.55, 0, 0.12); br.e.rotation.set(-1.1, 0, 0); if (a.mano) a.mano.rotation.x = 1.65; }
  });
  ticks.forEach((fn) => fn(t));
  puff(lider.at[0], lider.at[2], caida);
  let [p0, p1, look, fov] = camara(e, lider.c.h, INTERIOR.includes(e.lugar));
  // con un gigante la camara mira hacia arriba; en una caida, hacia abajo
  if (/_gigante$/.test(e.grande || "")) { p0 = [1.2, 1.3, 7.5]; p1 = [0.5, 1.2, 6.2]; look = [0.3, 2.7, -2]; fov = 55; }
  else if (e.accion === "caer") { const q = Math.min(1, Math.max(0, t - 0.8) * 2.5); look = [look[0], look[1] - 0.8 * q, look[2]]; }
  camera.position.set(p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u, p0[2] + (p1[2] - p0[2]) * u + (avanza && e.toma !== "espalda" ? -avanza * u - 1 : 0));
  if (e.efecto === "temblor") camera.position.x += Math.sin(t * 47) * 0.06;
  camera.position.y += Math.sin(t * 40) * 0.07 * golpe;
  // golpe de zoom al entrar y lado alterno para que no todo sea de frente
  const lado = actual.i % 2 && INTERIOR.includes(e.lugar) ? -1 : 1;
  camera.position.x = look[0] + (camera.position.x - look[0]) * lado;
  camera.fov = fov * (1 + 0.14 * Math.max(0, 1 - t * 5)); camera.updateProjectionMatrix(); camera.lookAt(look[0], look[1], look[2] + (avanza && e.toma !== "espalda" ? -avanza * u - 1 : 0));
  const k = (f - inicios[i]) / 9;
  if (cambioDe && k < 1) { s.add(rayos); camera.getWorldDirection(rayos.position).multiplyScalar(0.5).add(camera.position); rayos.quaternion.copy(camera.quaternion); rayos.translateY((k * 1.6 - 0.35) * 0.5); }
  else if (rayos.parent) rayos.parent.remove(rayos);
  pass.scene = s; comp.render();
  return true;
};
window.ready = true;
