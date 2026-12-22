// Painted canvas textures for this short: flat colour, dark seams, a little hand-made noise.
import * as THREE from "three";
import { ctex, rng, jit } from "./paint_src.js";
export { ctex, rng, jit };
export * as P from "./paint_src.js";

const SEAM = "rgba(45,30,40,.75)";
const blotch = (g, r, w, h, cols, n = 60, s = 60) => {
  for (let i = 0; i < n; i++) { g.fillStyle = cols[Math.floor(r() * cols.length)]; g.beginPath(); g.ellipse(r() * w, r() * h, s * (0.5 + r()), s * (0.3 + r() * 0.6), r() * 3, 0, 7); g.fill(); }
};
export const plaster = (col, key = "plaster" + col) => ctex(key, 512, 512, (g, r) => {
  g.fillStyle = col; g.fillRect(0, 0, 512, 512);
  blotch(g, r, 512, 512, ["rgba(255,255,255,.07)", "rgba(60,40,40,.05)"], 80, 50);
  g.strokeStyle = "rgba(60,40,45,.35)"; g.lineWidth = 2;
  for (let i = 0; i < 4; i++) { let x = r() * 512, y = r() * 512; g.beginPath(); g.moveTo(x, y); for (let k = 0; k < 5; k++) { x += (r() - 0.5) * 30; y += 8 + r() * 14; g.lineTo(x, y); } g.stroke(); }
});
export const planks = (base = "#a8703f", key = "floor" + base) => ctex(key, 512, 512, (g, r) => {
  const n = 8, hgt = 512 / n;
  for (let i = 0; i < n; i++) {
    let x = -r() * 200;
    while (x < 512) {
      const l = 160 + r() * 220;
      g.fillStyle = jit(r, base, 0.12, 4, 0.1); g.fillRect(x, i * hgt, l, hgt);
      g.strokeStyle = "rgba(60,35,20,.25)"; g.lineWidth = 2;
      for (let k = 0; k < 3; k++) { const y = i * hgt + 8 + r() * (hgt - 16); g.beginPath(); g.moveTo(x + 6, y); g.bezierCurveTo(x + l * 0.3, y + 4, x + l * 0.6, y - 4, x + l - 6, y); g.stroke(); }
      g.fillStyle = SEAM; g.fillRect(x, i * hgt, 3, hgt);
      x += l;
    }
    g.fillStyle = SEAM; g.fillRect(0, i * hgt, 512, 3);
  }
});
export const tiles = (base = "#f2f4f0", seam = "#b9c4c4", key = "tiles" + base, n = 8) => ctex(key, 512, 512, (g, r) => {
  const s = 512 / n;
  g.fillStyle = seam; g.fillRect(0, 0, 512, 512);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    g.fillStyle = jit(r, base, 0.02, 2, 0.1); g.fillRect(x * s + 3, y * s + 3, s - 6, s - 6);
    g.fillStyle = "rgba(255,255,255,.5)"; g.fillRect(x * s + 8, y * s + 8, s * 0.25, 4);
  }
});
export const checker = (a, b, key = "chk" + a + b, n = 8) => ctex(key, 512, 512, (g, r) => {
  const s = 512 / n;
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { g.fillStyle = jit(r, (x + y) % 2 ? a : b, 0.03, 2, 0.05); g.fillRect(x * s, y * s, s, s); }
  g.strokeStyle = "rgba(40,30,40,.35)"; g.lineWidth = 2;
  for (let i = 0; i <= n; i++) { g.beginPath(); g.moveTo(i * s, 0); g.lineTo(i * s, 512); g.moveTo(0, i * s); g.lineTo(512, i * s); g.stroke(); }
});
export const wainscot = (base = "#6f8f6a", key = "wain" + base) => ctex(key, 512, 512, (g, r) => {
  g.fillStyle = base; g.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 4; i++) {
    const x = i * 128;
    g.fillStyle = "rgba(0,0,0,.12)"; g.fillRect(x + 14, 40, 100, 430);
    g.fillStyle = "rgba(255,255,255,.12)"; g.fillRect(x + 18, 44, 92, 4);
    g.fillStyle = SEAM; g.fillRect(x, 0, 3, 512);
  }
  g.fillStyle = SEAM; g.fillRect(0, 0, 512, 6);
});
export const wallpaper = (a, b, key = "wp" + a + b) => ctex(key, 512, 512, (g, r) => {
  g.fillStyle = a; g.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 8; i++) { g.fillStyle = b; g.fillRect(i * 64 + 22, 0, 20, 512); }
  for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) { g.fillStyle = "rgba(255,255,255,.35)"; g.beginPath(); g.arc(x * 64 + 10, y * 64 + 32 + (x % 2) * 32, 5, 0, 7); g.fill(); }
});
export const metal = (base = "#b7c0c8", key = "metal" + base) => ctex(key, 512, 512, (g, r) => {
  g.fillStyle = base; g.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 120; i++) { g.fillStyle = r() < 0.5 ? "rgba(255,255,255,.08)" : "rgba(30,40,50,.07)"; g.fillRect(r() * 512, 0, 2 + r() * 8, 512); }
  g.fillStyle = SEAM; g.fillRect(0, 0, 512, 4); g.fillRect(0, 256, 512, 4);
  for (let x = 16; x < 512; x += 40) for (const y of [14, 270]) { g.fillStyle = "#6d7680"; g.beginPath(); g.arc(x, y, 5, 0, 7); g.fill(); }
});
export const fabric = (base, key = "fab" + base) => ctex(key, 256, 256, (g, r) => {
  g.fillStyle = base; g.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 16; i++) { g.fillStyle = i % 2 ? "rgba(0,0,0,.12)" : "rgba(255,255,255,.08)"; g.fillRect(i * 16, 0, 16, 256); }
});
export const rug = (key = "rug") => ctex(key, 512, 512, (g, r) => {
  g.fillStyle = "#c2453c"; g.fillRect(0, 0, 512, 512);
  g.strokeStyle = "#f0c75a"; g.lineWidth = 18; g.strokeRect(30, 30, 452, 452);
  g.strokeStyle = "#2f5f8a"; g.lineWidth = 10; g.strokeRect(70, 70, 372, 372);
  g.fillStyle = "#f0c75a"; for (let i = 0; i < 5; i++) for (let k = 0; k < 5; k++) { g.beginPath(); g.arc(130 + i * 63, 130 + k * 63, 10, 0, 7); g.fill(); }
});
/** sheet of paper with scribbled lines */
export const paper = (key = "paper") => ctex(key, 256, 256, (g, r) => {
  g.fillStyle = "#f4ecd8"; g.fillRect(0, 0, 256, 256);
  g.strokeStyle = "rgba(60,60,90,.55)"; g.lineWidth = 3;
  for (let y = 40; y < 230; y += 22) { g.beginPath(); g.moveTo(30, y); let x = 30; while (x < 200 + r() * 30) { x += 10; g.lineTo(x, y + (r() - 0.5) * 5); } g.stroke(); }
});
/** text sign: bg, fg, border; mirrored check is done at placement */
export const sign = (text, { w = 1024, h = 256, bg = "#24324d", fg = "#f3e3b5", font = "bold 150px 'DejaVu Serif', serif", border = "#c9a75a", key } = {}) =>
  ctex(key || "sign" + text + w + h + bg, w, h, (g) => {
    g.fillStyle = bg; g.fillRect(0, 0, w, h);
    if (border) { g.strokeStyle = border; g.lineWidth = h * 0.06; g.strokeRect(h * 0.06, h * 0.06, w - h * 0.12, h - h * 0.12); }
    g.fillStyle = fg; g.textAlign = "center"; g.textBaseline = "middle"; g.font = font;
    let size = parseFloat(font.match(/(\d+)px/)[1]);
    while (g.measureText(text).width > w * 0.86 && size > 10) { size -= 4; g.font = font.replace(/\d+px/, size + "px"); }
    g.fillText(text, w / 2, h / 2 + size * 0.04);
  });
/** wall calendar page */
export const calendar = (month, year = "1928", key) => ctex(key || "cal" + month + year, 512, 640, (g) => {
  g.fillStyle = "#fbf6e8"; g.fillRect(0, 0, 512, 640);
  g.fillStyle = "#c2453c"; g.fillRect(0, 0, 512, 150);
  g.fillStyle = "#fff"; g.textAlign = "center"; g.font = "bold 72px 'DejaVu Serif', serif"; g.textBaseline = "middle";
  g.fillText(month, 256, 60); g.font = "bold 50px 'DejaVu Serif', serif"; g.fillText(year, 256, 120);
  g.fillStyle = "#3a3040"; g.font = "bold 34px 'DejaVu Sans', sans-serif";
  for (let i = 0; i < 31; i++) g.fillText(String(i + 1), 50 + (i % 7) * 69, 200 + Math.floor(i / 7) * 88);
  g.strokeStyle = "#3a3040"; g.lineWidth = 6; g.strokeRect(3, 3, 506, 634);
});
/** agar disc: pale yellow with soft rim */
export const agar = (key = "agar") => ctex(key, 512, 512, (g, r) => {
  const gr = g.createRadialGradient(256, 256, 40, 256, 256, 256);
  gr.addColorStop(0, "#f6e6a8"); gr.addColorStop(0.85, "#efd98e"); gr.addColorStop(1, "#d9bf72");
  g.fillStyle = gr; g.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 30; i++) { g.fillStyle = "rgba(255,255,255,.12)"; g.beginPath(); g.ellipse(r() * 512, r() * 512, 20 + r() * 40, 10 + r() * 20, r() * 3, 0, 7); g.fill(); }
});
/** colonies of bacteria painted on agar; ring = cleared radius (0..1 of disc) around a centre mold */
export const colonies = (seed, ring = 0, key) => ctex(key || `col${seed}_${ring}`, 512, 512, (g, r) => {
  g.clearRect(0, 0, 512, 512);
  for (let i = 0; i < 260; i++) {
    const a = r() * 6.283, d = Math.sqrt(r()) * 230, x = 256 + Math.cos(a) * d, y = 256 + Math.sin(a) * d;
    if (d < ring * 256) continue;
    const s = 5 + r() * 9;
    g.fillStyle = "#f0b84a"; g.strokeStyle = "rgba(120,70,20,.8)"; g.lineWidth = 2;
    g.beginPath(); g.arc(x, y, s, 0, 7); g.fill(); g.stroke();
    g.fillStyle = "rgba(255,255,255,.45)"; g.beginPath(); g.arc(x - s * 0.3, y - s * 0.3, s * 0.3, 0, 7); g.fill();
  }
});
/** fuzzy green-blue mold blob, white fringe */
export const mold = (key = "mold") => ctex(key, 512, 512, (g, r) => {
  g.clearRect(0, 0, 512, 512);
  const ring = (rad, col, n, lump) => {
    g.fillStyle = col; g.beginPath();
    for (let i = 0; i <= n; i++) { const a = (i / n) * 6.283, rr = rad * (1 + lump * Math.sin(a * 7 + 1) * 0.5 + (r() - 0.5) * lump); const x = 256 + Math.cos(a) * rr, y = 256 + Math.sin(a) * rr; i ? g.lineTo(x, y) : g.moveTo(x, y); }
    g.fill();
  };
  ring(240, "#f4f7ee", 90, 0.12);
  ring(215, "#9fc96a", 90, 0.1);
  ring(170, "#4f9a5a", 80, 0.1);
  ring(110, "#2f7a63", 70, 0.12);
  ring(55, "#e8e1a0", 40, 0.2);
  for (let i = 0; i < 400; i++) { const a = r() * 6.283, d = r() * 220; g.fillStyle = r() < 0.5 ? "rgba(255,255,255,.35)" : "rgba(20,70,50,.3)"; g.beginPath(); g.arc(256 + Math.cos(a) * d, 256 + Math.sin(a) * d, 2 + r() * 4, 0, 7); g.fill(); }
  g.strokeStyle = "rgba(30,50,40,.6)"; g.lineWidth = 5; g.beginPath(); g.arc(256, 256, 236, 0, 7); g.stroke();
});
/** cleared halo: transparent agar ring (lighter, glassy) */
export const halo = (key = "halo") => ctex(key, 512, 512, (g) => {
  const gr = g.createRadialGradient(256, 256, 0, 256, 256, 256);
  gr.addColorStop(0, "rgba(250,248,225,1)"); gr.addColorStop(0.88, "rgba(250,248,225,1)"); gr.addColorStop(1, "rgba(250,248,225,0)");
  g.fillStyle = gr; g.fillRect(0, 0, 512, 512);
});
/** London rooftops backdrop for windows */
export const rooftops = (night = false, key = "roofs" + night) => ctex(key, 1024, 512, (g, r) => {
  const sky = g.createLinearGradient(0, 0, 0, 512);
  if (night) { sky.addColorStop(0, "#1d2a5a"); sky.addColorStop(1, "#4d5f96"); } else { sky.addColorStop(0, "#7fbdf0"); sky.addColorStop(1, "#dcecf6"); }
  g.fillStyle = sky; g.fillRect(0, 0, 1024, 512);
  if (night) for (let i = 0; i < 60; i++) { g.fillStyle = "rgba(255,255,230,.8)"; g.fillRect(r() * 1024, r() * 250, 3, 3); }
  if (night) { g.fillStyle = "#fff6cf"; g.beginPath(); g.arc(800, 110, 50, 0, 7); g.fill(); }
  for (let layer = 0; layer < 2; layer++) {
    let x = 0;
    while (x < 1024) {
      const w = 80 + r() * 120, h = 160 + r() * 140 + layer * -60, y = 512 - h + layer * 90;
      g.fillStyle = night ? (layer ? "#2a2f55" : "#3a4170") : layer ? "#9a6a58" : "#b58a78";
      g.fillRect(x, y, w, 512);
      g.fillStyle = night ? "#20244a" : "#6d4b44"; g.beginPath(); g.moveTo(x - 6, y); g.lineTo(x + w / 2, y - 40); g.lineTo(x + w + 6, y); g.fill();
      g.fillRect(x + w * 0.7, y - 60, 18, 50);
      for (let k = 0; k < 4; k++) { g.fillStyle = night ? (r() < 0.4 ? "#ffd86b" : "#262a4a") : "#e9e1c8"; g.fillRect(x + 12 + (k % 2) * (w / 2), y + 30 + Math.floor(k / 2) * 60, 18, 28); }
      x += w + 4;
    }
  }
});
