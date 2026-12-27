// Sets for "¿Qué pasa si no duermes 11 días?": bedroom 1964 (x=0), night street (x=100), science fair (x=200), stadium (x=300), hospital (x=400)
import * as THREE from "three";
import { scene, toon, add, tbox, cyl, basic } from "./engine.js";
import * as T from "./paint2.js";
import { ctex } from "./paint2.js";

const rep = (t, x = 1, y = 1) => { const c = t.clone(); c.wrapS = c.wrapT = THREE.RepeatWrapping; c.repeat.set(x, y); c.needsUpdate = true; return c; };
const plane = (parent, w, h, mat, x, y, z, o = {}) => add(parent, new THREE.PlaneGeometry(w, h), mat, x, y, z, { cast: false, ...o });
const group = (x) => { const g = new THREE.Group(); g.position.set(x, 0, 0); scene.add(g); return g; };
const room = (g, w, d, h, wallTex, floorTex) => {
  tbox(g, w, 0.1, d, toon("#ffffff", floorTex), 0, -0.1, 0, 1);
  const wall = toon("#ffffff", wallTex); tbox(g, w, h, 0.15, wall, 0, 0, -d / 2, 2); tbox(g, 0.15, h, d, wall, -w / 2, 0, 0, 2); tbox(g, 0.15, h, d, wall, w / 2, 0, 0, 2);
};
const SIGN = (txt, bg, fg, w = 1024, h = 256, font = "bold 120px 'DejaVu Sans', sans-serif") => T.sign(txt, { w, h, bg, fg, font, border: fg });
const bed = (g, x, z, col = "#3f6fd5", ry = 0) => {
  const b = new THREE.Group(); b.position.set(x, 0, z); b.rotation.y = ry; g.add(b);
  tbox(b, 1.1, 0.45, 2.1, toon("#7a4a2a"), 0, 0, 0); tbox(b, 1.05, 0.14, 2.0, toon("#ffffff"), 0, 0.45, 0); tbox(b, 1.08, 0.08, 1.4, toon(col), 0, 0.56, 0.3);
  tbox(b, 0.7, 0.12, 0.38, toon("#f4f0e6"), 0, 0.58, -0.75); tbox(b, 1.1, 0.9, 0.08, toon("#7a4a2a"), 0, 0, -1.06);
  return b;
};

const buildBedroom = () => {
  const g = group(0);
  room(g, 7, 6, 3.0, rep(T.wallpaper("#e8d49a", "#e0ca8a", "bdW"), 3, 2), rep(T.planks("#9a6a40", "bdF"), 3, 3));
  bed(g, -1.8, -1.6, "#3f6fd5");
  // window (night)
  plane(g, 1.4, 1.2, basic("#1a2448"), 1.6, 1.75, -2.9, { kind: "noink" });
  for (let i = 0; i < 14; i++) add(g, new THREE.SphereGeometry(0.012, 6, 4), basic("#fff6c8"), 1.0 + ((i * 37) % 120) / 100, 1.25 + ((i * 53) % 100) / 100, -2.88, { cast: false, kind: "noink" });
  add(g, new THREE.CircleGeometry(0.12, 20), basic("#fff2b0"), 2.0, 2.1, -2.87, { cast: false, kind: "noink" });
  for (const [w, h, x, y] of [[1.5, 0.08, 1.6, 1.11], [1.5, 0.08, 1.6, 2.35], [0.08, 1.3, 0.87, 1.11], [0.08, 1.3, 2.33, 1.11], [0.05, 1.2, 1.6, 1.15]]) tbox(g, w, h, 0.08, toon("#f4f0e6"), x, y, -2.88);
  // posters + pennant
  plane(g, 0.7, 0.95, toon("#ffffff", SIGN("ROCK", "#b5302a", "#ffffff", 512, 700, "bold 140px 'DejaVu Sans', sans-serif")), -0.3, 1.9, -2.9, { kind: "noink" });
  plane(g, 0.9, 0.6, toon("#ffffff", SIGN("1964", "#1f3a6a", "#f2c13a", 512, 340, "bold 150px 'DejaVu Sans', sans-serif")), -2.7, 2.0, -2.9, { kind: "noink" });
  // desk with record player, cola bottles, clock
  tbox(g, 1.4, 0.75, 0.6, toon("#7a4a2a"), 1.5, 0, -2.4); tbox(g, 0.5, 0.12, 0.4, toon("#b5302a"), 1.2, 0.75, -2.4); cyl(g, 0.16, 0.16, 0.02, toon("#1d1b22"), 1.2, 0.87, -2.4, 24);
  for (let i = 0; i < 6; i++) { cyl(g, 0.035, 0.045, 0.2, new THREE.MeshToonMaterial({ color: "#6a2a1a", transparent: true, opacity: 0.85 }), 1.6 + (i % 3) * 0.12, 0.75, -2.5 + Math.floor(i / 3) * 0.12, 10); }
  const clockTex = ctex("clk", 256, 256, (c) => { c.fillStyle = "#ffffff"; c.beginPath(); c.arc(128, 128, 120, 0, 7); c.fill(); c.lineWidth = 10; c.strokeStyle = "#1d1420"; c.stroke(); for (let i = 0; i < 12; i++) { const a = (i / 12) * 6.283; c.beginPath(); c.moveTo(128 + Math.cos(a) * 95, 128 + Math.sin(a) * 95); c.lineTo(128 + Math.cos(a) * 110, 128 + Math.sin(a) * 110); c.stroke(); } });
  plane(g, 0.5, 0.5, new THREE.MeshBasicMaterial({ map: clockTex, transparent: true }), 0.6, 2.35, -2.9, { kind: "noink" });
  const hands = new THREE.Group(); hands.position.set(0.6, 2.35, -2.88); g.add(hands);
  const hh = add(hands, new THREE.BoxGeometry(0.02, 0.12, 0.005), basic("#1d1420"), 0, 0.05, 0, { cast: false, kind: "noink" });
  const mh = add(hands, new THREE.BoxGeometry(0.014, 0.19, 0.005), basic("#c2302a"), 0, 0.085, 0.002, { cast: false, kind: "noink" });
  const hG = new THREE.Group(), mG = new THREE.Group(); hands.add(hG); hands.add(mG); hands.remove(hh); hands.remove(mh); hG.add(hh); mG.add(mh);
  tbox(g, 2.4, 0.02, 1.6, toon("#ffffff", T.rug("bdRug")), 0.2, 0, -0.6);
  return { g, hG, mG };
};

const buildStreet = () => {
  const X = 100, g = group(X);
  tbox(g, 60, 0.1, 60, toon("#3a3a42"), 0, -0.1, -10, 1);
  tbox(g, 60, 0.15, 3, toon("#6a6a72"), 0, 0, -2.2, 1);
  for (let i = 0; i < 12; i++) tbox(g, 1.2, 0.01, 0.15, basic("#e8e0b0"), -14 + i * 2.6, 0, 1.2);
  // houses silhouettes
  for (let i = 0; i < 6; i++) { const w = 3 + (i % 2), h = 3 + (i % 3) * 0.8; tbox(g, w, h, 3, toon(["#3a3248", "#2f2a40", "#443a52"][i % 3]), -9 + i * 4, 0, -6); for (let k = 0; k < 2; k++) plane(g, 0.6, 0.6, basic(i % 2 ? "#f6d27a" : "#3a4a6a"), -9.6 + i * 4 + k * 1.2, 1.6 + (k % 2) * 0.6, -4.48, { kind: "noink" }); }
  // street sign the hallucination targets
  const sg = new THREE.Group(); sg.position.set(0.45, 0, -1.5); g.add(sg);
  cyl(sg, 0.04, 0.04, 2.0, toon("#8d949c"), 0, 0, 0, 8);
  add(sg, new THREE.CylinderGeometry(0.32, 0.32, 0.03, 8), toon("#c2302a"), 0, 2.15, 0, { rx: Math.PI / 2, ry: Math.PI / 8 });
  plane(sg, 0.5, 0.18, toon("#ffffff", SIGN("STOP", "#c2302a", "#ffffff", 512, 180, "bold 130px 'DejaVu Sans', sans-serif")), 0, 2.15, 0.02, { kind: "noink" });
  // street lamp
  cyl(g, 0.05, 0.06, 3.4, toon("#1d1b22"), -1.6, 0, -1.8, 8); add(g, new THREE.SphereGeometry(0.2, 12, 10), basic("#fff2b0"), -1.6, 3.5, -1.8, { cast: false, kind: "noink" });
  return { g, X, sg };
};

const buildFair = () => {
  const X = 200, g = group(X);
  room(g, 12, 8, 4.5, rep(T.plaster("#dfe6ee", "frW"), 4, 2), rep(T.checker("#e8e5dc", "#c9c3b8", "frF", 10), 5, 4));
  plane(g, 5, 0.9, toon("#ffffff", SIGN("CIENCIA 1964", "#1f3a6a", "#f2c13a", 1536, 360, "bold 170px 'DejaVu Sans', sans-serif")), 0, 3.4, -3.9, { kind: "noink" });
  tbox(g, 2.6, 0.8, 0.8, toon("#ffffff"), 0, 0, -2.6); tbox(g, 2.7, 0.05, 0.9, toon("#b5302a"), 0, 0.8, -2.6);
  plane(g, 2.2, 1.4, toon("#ffffff", SIGN("¿CUÁNTO AGUANTA SIN DORMIR?", "#ffffff", "#1d1420", 1536, 980, "bold 92px 'DejaVu Sans', sans-serif")), 0, 1.75, -2.9, { kind: "noink" });
  for (const s of [-1, 1]) { tbox(g, 2.0, 0.8, 0.8, toon("#e9e5dc"), s * 3.6, 0, -2.6); plane(g, 1.6, 1.2, basic(s > 0 ? "#3f9a4a" : "#f2c13a"), s * 3.6, 1.7, -2.9, { kind: "noink" }); }
  return { g, X };
};

const buildStadium = () => {
  const X = 300, g = group(X);
  tbox(g, 80, 0.1, 60, toon("#3f8a3a"), 0, -0.1, -10, 1);
  for (let i = -6; i <= 6; i++) tbox(g, 0.12, 0.01, 40, basic("#ffffff"), i * 4, 0, -10);
  const crowd = ctex("crowdSt", 1024, 256, (c, r) => { c.fillStyle = "#2a3a5a"; c.fillRect(0, 0, 1024, 256); for (let i = 0; i < 220; i++) { c.fillStyle = ["#f2c13a", "#ffffff", "#3f6fd5", "#e2453c"][i % 4]; c.beginPath(); c.arc(r() * 1024, 30 + r() * 220, 9 + r() * 4, 0, 7); c.fill(); } });
  plane(g, 60, 10, new THREE.MeshBasicMaterial({ map: crowd }), 0, 5, -22, { kind: "noink" });
  plane(g, 8, 2, toon("#ffffff", SIGN("SAN DIEGO", "#1f3a6a", "#f2c13a")), 0, 10.5, -21.8, { kind: "noink" });
  return { g, X };
};

const buildHospital = () => {
  const X = 400, g = group(X);
  room(g, 7, 6, 3.0, rep(T.tiles("#eef4f2", "#b9c4c4", "hpW", 6), 3, 2), rep(T.checker("#dfe8e6", "#c9d4d2", "hpF", 8), 3, 3));
  bed(g, 0, -1.6, "#a8d0e6");
  cyl(g, 0.03, 0.03, 1.8, toon("#c9c3b8"), 0.9, 0, -2.2, 8); tbox(g, 0.22, 0.32, 0.06, new THREE.MeshToonMaterial({ color: "#cfe6f0", transparent: true, opacity: 0.7 }), 0.9, 1.5, -2.2);
  tbox(g, 0.6, 1.1, 0.4, toon("#e9e5dc"), -1.2, 0, -2.4); plane(g, 0.5, 0.35, basic("#1d2a24"), -1.2, 1.35, -2.19, { kind: "noink" });
  plane(g, 1.2, 0.8, basic("#1a2448"), 1.8, 1.8, -2.9, { kind: "noink" });
  return { g, X };
};

const buildTown = () => {
  const X = 1000, g = group(X);
  // Wide cobblestone plaza and main street kept well inside the 1000 m gap.
  tbox(g, 90, 0.1, 90, toon("#454856"), 0, -0.1, -12, 2);
  tbox(g, 90, 0.08, 22, toon("#707382"), 0, 0, -14, 2);
  // Road lane & crosswalk markings
  tbox(g, 90, 0.02, 7.5, toon("#2b2d38"), 0, 0, -0.5, 2);
  for (let i = -8; i <= 8; i++) tbox(g, 1.8, 0.015, 0.18, basic("#f2df9e"), i * 4.2, 0.02, -0.5);
  for (let i = 0; i < 6; i++) tbox(g, 0.45, 0.015, 6.2, basic("#e8e4da"), -1.8 + i * 0.72, 0.022, -0.5);

  // Stylized colorful houses lining both sides of the town square
  const housePalette = [
    ["#e6c38e", "#8f3c32"],
    ["#b7d3e3", "#364d63"],
    ["#e8a898", "#5f3644"],
    ["#c8d8a8", "#3f5d42"],
    ["#dfd0f0", "#4b3863"],
    ["#f0d8a0", "#7c4c28"],
  ];
  const makeHouse = (x, z, w, h, d, wallCol, roofCol, lit) => {
    const hGrp = new THREE.Group();
    hGrp.position.set(x, 0, z);
    g.add(hGrp);
    tbox(hGrp, w, h, d, toon(wallCol), 0, 0, 0, 2);
    // Pitched stylized roof
    const roof = new THREE.Mesh(new THREE.ConeGeometry(Math.max(w, d) * 0.78, 1.8, 4), toon(roofCol));
    roof.position.set(0, h + 0.9, 0);
    roof.rotation.y = Math.PI / 4;
    roof.castShadow = true; roof.receiveShadow = true;
    hGrp.add(roof);
    // Door
    tbox(hGrp, 0.9, 1.65, 0.08, toon("#4a2d1c"), 0, 0, d / 2 + 0.02);
    // Glowing or dark windows
    const winCol = lit ? "#ffe296" : "#242c44";
    for (const wx of [-w * 0.28, w * 0.28]) {
      plane(hGrp, 0.72, 0.85, basic(winCol), wx, h * 0.62, d / 2 + 0.03, { kind: "noink" });
      if (h > 4.2) plane(hGrp, 0.68, 0.75, basic(lit ? "#ffd166" : "#1f2538"), wx, h * 0.34, d / 2 + 0.03, { kind: "noink" });
    }
    return hGrp;
  };
  makeHouse(-11.5, -13, 5.2, 4.4, 4.8, ...housePalette[0], true);
  makeHouse(-6.0, -14.2, 4.6, 5.6, 4.8, ...housePalette[1], true);
  makeHouse(6.0, -14.2, 4.8, 5.2, 4.8, ...housePalette[2], false);
  makeHouse(11.6, -13, 5.4, 4.5, 4.8, ...housePalette[3], true);
  makeHouse(-16.5, -11.5, 4.8, 4.0, 4.6, ...housePalette[4], false);
  makeHouse(16.8, -11.5, 4.8, 4.2, 4.6, ...housePalette[5], true);

  // Central Clock Tower (iconic landmark for "En este pueblo...")
  const tower = new THREE.Group();
  tower.position.set(0, 0, -16);
  g.add(tower);
  tbox(tower, 4.2, 10.5, 4.2, toon("#d6cbb8"), 0, 0, 0, 2);
  tbox(tower, 4.6, 0.5, 4.6, toon("#4b4358"), 0, 10.5, 0, 1);
  const spire = new THREE.Mesh(new THREE.ConeGeometry(3.1, 4.2, 4), toon("#38324a"));
  spire.position.set(0, 13.1, 0);
  spire.rotation.y = Math.PI / 4;
  spire.castShadow = true;
  tower.add(spire);
  tbox(tower, 1.4, 2.5, 0.14, toon("#3a2318"), 0, 0, 2.12);
  const clkFace = ctex("twClk", 256, 256, (c) => {
    c.fillStyle = "#fff8e8"; c.beginPath(); c.arc(128, 128, 118, 0, 7); c.fill();
    c.lineWidth = 14; c.strokeStyle = "#2b2232"; c.stroke();
    for (let i = 0; i < 12; i++) {
      const a = (i / 12) * Math.PI * 2;
      c.lineWidth = i % 3 === 0 ? 10 : 5;
      c.beginPath(); c.moveTo(128 + Math.cos(a) * 86, 128 + Math.sin(a) * 86);
      c.lineTo(128 + Math.cos(a) * 108, 128 + Math.sin(a) * 108); c.stroke();
    }
  });
  plane(tower, 2.3, 2.3, new THREE.MeshBasicMaterial({ map: clkFace, transparent: true }), 0, 8.2, 2.14, { kind: "noink" });
  const hands = new THREE.Group(); hands.position.set(0, 8.2, 2.18); tower.add(hands);
  const hG = new THREE.Group(), mG = new THREE.Group();
  hands.add(hG, mG);
  add(hG, new THREE.BoxGeometry(0.11, 0.62, 0.03), basic("#1d1420"), 0, 0.25, 0, { cast: false, kind: "noink" });
  add(mG, new THREE.BoxGeometry(0.07, 0.88, 0.03), basic("#c2302a"), 0, 0.36, 0.01, { cast: false, kind: "noink" });

  // Central Plaza Fountain
  const fountain = new THREE.Group();
  fountain.position.set(0, 0, -8.5);
  g.add(fountain);
  cyl(fountain, 1.9, 2.1, 0.48, toon("#a8adb8"), 0, 0, 0, 16);
  cyl(fountain, 1.65, 1.65, 0.14, basic("#5bb2d6"), 0, 0.4, 0, 16, { kind: "noink", cast: false });
  cyl(fountain, 0.32, 0.42, 1.35, toon("#969ca8"), 0, 0.42, 0, 12);
  cyl(fountain, 0.85, 0.4, 0.24, toon("#a8adb8"), 0, 1.6, 0, 14);

  // Town Banner Sign ("BIENVENIDOS")
  const signGrp = new THREE.Group(); signGrp.position.set(-4.6, 0, -4.4); g.add(signGrp);
  cyl(signGrp, 0.06, 0.06, 2.6, toon("#3a3a44"), -1.1, 0, 0, 8);
  cyl(signGrp, 0.06, 0.06, 2.6, toon("#3a3a44"), 1.1, 0, 0, 8);
  plane(signGrp, 2.6, 0.8, toon("#ffffff", SIGN("PUEBLO", "#1f2438", "#f6c84c", 768, 256, "bold 120px 'DejaVu Sans', sans-serif")), 0, 2.25, 0.05, { kind: "noink" });

  // Street lamps casting a dramatic moody town feel
  for (const lx of [-8.2, -3.4, 3.4, 8.2]) {
    cyl(g, 0.06, 0.08, 3.8, toon("#1f2029"), lx, 0, -4.3, 8);
    add(g, new THREE.SphereGeometry(0.24, 12, 10), basic("#ffea9e"), lx, 3.92, -4.3, { cast: false, kind: "noink" });
  }

  // Stylized low-poly trees
  const makeTree = (tx, tz, sc = 1) => {
    const tr = new THREE.Group(); tr.position.set(tx, 0, tz); tr.scale.setScalar(sc); g.add(tr);
    cyl(tr, 0.16, 0.24, 1.5, toon("#6a4228"), 0, 0, 0, 8);
    add(tr, new THREE.IcosahedronGeometry(0.95, 0), toon("#3d7c47"), 0, 2.1, 0);
    add(tr, new THREE.IcosahedronGeometry(0.65, 0), toon("#4c9253"), 0.35, 2.55, 0.18);
  };
  makeTree(-8.6, -9.2, 1.15);
  makeTree(8.6, -9.2, 1.1);
  makeTree(-13.8, -6.5, 0.95);
  makeTree(13.8, -6.5, 1.0);

  // Bus stop & bench
  const busStop = new THREE.Group(); busStop.position.set(4.8, 0, -4.2); g.add(busStop);
  cyl(busStop, 0.06, 0.06, 2.4, toon("#2e323d"), -1.2, 0, 0, 8);
  cyl(busStop, 0.06, 0.06, 2.4, toon("#2e323d"), 1.2, 0, 0, 8);
  tbox(busStop, 2.8, 0.12, 1.3, toon("#454b5c"), 0, 2.4, -0.2);
  tbox(busStop, 1.9, 0.1, 0.52, toon("#7a4a2a"), 0, 0.44, -0.2);
  tbox(busStop, 0.12, 0.44, 0.46, toon("#22252e"), -0.8, 0, -0.2);
  tbox(busStop, 0.12, 0.44, 0.46, toon("#22252e"), 0.8, 0, -0.2);

  // Mystery bus (stories can toggle/animate bus.position.x and bus.visible)
  const bus = new THREE.Group(); bus.position.set(-22, 0, -0.5); bus.visible = false; g.add(bus);
  tbox(bus, 6.2, 2.4, 2.1, toon("#c84b31"), 0, 0.45, 0);
  tbox(bus, 6.3, 0.2, 2.16, toon("#f6e5c3"), 0, 2.85, 0);
  for (let i = -2; i <= 2; i++) plane(bus, 0.9, 0.72, basic("#ffe699"), i * 1.12, 2.0, 1.07, { kind: "noink" });
  for (const wx of [-2.0, 2.0]) for (const wz of [-1.05, 1.05]) add(bus, new THREE.CylinderGeometry(0.42, 0.42, 0.22, 14), toon("#1d1b22"), wx, 0.42, wz, { rx: Math.PI / 2 });

  // Mystery glowing portal / door (optional story prop)
  const door = new THREE.Group(); door.position.set(0, 0, -6.2); door.visible = false; g.add(door);
  tbox(door, 1.4, 2.35, 0.18, toon("#2d1b42"), 0, 0, 0);
  plane(door, 1.08, 2.08, basic("#8be9fd"), 0, 1.12, 0.11, { kind: "noink" });

  return { g, X, hG, mG, bus, door, fountain, signGrp };
};

export const buildAll = () => ({ bd: buildBedroom(), sr: buildStreet(), fr: buildFair(), sd: buildStadium(), hp: buildHospital(), tw: buildTown() });
