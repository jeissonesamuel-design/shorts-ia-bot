// Sets for "¿Qué pasa si no duermes 11 días?": bedroom 1964 (x=0), night street (x=100), science fair (x=200), stadium (x=300), hospital (x=400)
import * as THREE from "three";
import { scene, toon, rbx, add, tbox, cyl, basic } from "./engine.js";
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

const makeSkyscraperTex = (key, baseCol, winCol, borderCol, cols = 4, rows = 12) =>
  ctex(key, 256, 512, (c) => {
    c.fillStyle = baseCol;
    c.fillRect(0, 0, 256, 512);
    const padX = 24, padY = 26;
    const cellW = (256 - padX * 2) / cols;
    const cellH = (512 - padY * 2) / rows;
    const ww = cellW * 0.62, wh = cellH * 0.62;
    for (let r = 0; r < rows; r++) {
      for (let q = 0; q < cols; q++) {
        const x = padX + q * cellW + (cellW - ww) * 0.5;
        const y = padY + r * cellH + (cellH - wh) * 0.5;
        c.fillStyle = borderCol;
        c.fillRect(x - 3, y - 3, ww + 6, wh + 6);
        c.fillStyle = winCol;
        c.fillRect(x, y, ww, wh);
      }
    }
  });

const makeGableRoofGeo = (width, depth, height) => {
  const shape = new THREE.Shape();
  shape.moveTo(-width / 2, 0);
  shape.lineTo(0, height);
  shape.lineTo(width / 2, 0);
  shape.closePath();
  const geo = new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: false });
  geo.translate(0, 0, -depth / 2);
  geo.computeVertexNormals();
  return geo;
};

const makeCar = (bodyCol, roofCol = "#eef4fb") => {
  const car = new THREE.Group();
  const m = (col, extra = {}) => rbx(col, null, { roughness: 0.62, ...extra });
  tbox(car, 1.35, 0.48, 2.35, m(bodyCol), 0, 0.22, 0);
  tbox(car, 1.18, 0.44, 1.25, m(bodyCol), 0, 0.68, -0.08);
  tbox(car, 1.1, 0.3, 1.29, m("#c7e4f8", { roughness: 0.25 }), 0, 0.74, -0.08);
  tbox(car, 1.22, 0.08, 1.3, m(roofCol), 0, 1.1, -0.08);
  for (const wx of [-0.66, 0.66]) {
    for (const wz of [-0.72, 0.72]) {
      add(car, new THREE.CylinderGeometry(0.24, 0.24, 0.16, 12), rbx("#262830"), wx, 0.24, wz, { rz: Math.PI / 2 });
    }
  }
  return car;
};

const buildTown = () => {
  const X = 1000, g = group(X);
  const M = (col, extra = {}) => rbx(col, null, extra);

  // Outer pastel ground plane (well inside 1000m gap)
  tbox(g, 160, 0.2, 160, M("#b9c4cf", { roughness: 0.92 }), 0, -0.2, -32, 1, { cast: false });

  // Central straight asphalt avenue running from foreground (+20) to skyline (-56)
  const roadW = 7.4, roadLen = 84, roadCZ = -18;
  tbox(g, roadW, 0.04, roadLen, M("#52545c", { roughness: 0.9 }), 0, -0.02, roadCZ, 1, { cast: false });

  // Dashed yellow center line markings (matching reference!)
  for (let z = 14; z >= -48; z -= 4.2) {
    tbox(g, 0.22, 0.016, 2.0, basic("#f6cb46"), 0, 0.02, z, 1, { cast: false, kind: "noink" });
  }

  // Crisp white zebra crosswalks across the avenue
  for (const cz of [-6.0, -24.5]) {
    for (let i = -3; i <= 3; i++) {
      tbox(g, 0.56, 0.018, 2.8, basic("#f5f7fa"), i * 0.95, 0.022, cz, 1, { cast: false, kind: "noink" });
    }
  }

  // Raised concrete sidewalks & crisp white curbs on both sides
  for (const s of [-1, 1]) {
    tbox(g, 4.4, 0.14, roadLen, M("#d0d5de", { roughness: 0.88 }), s * (roadW / 2 + 2.2), 0, roadCZ, 1, { cast: false });
    tbox(g, 0.18, 0.15, roadLen, M("#ebeff5", { roughness: 0.85 }), s * (roadW / 2 + 0.09), 0, roadCZ, 1, { cast: false });
  }

  // Pastel colorful houses lining both sides of the avenue with true triangular gable roofs
  const leftHouses = [
    ["#f2dc84", "#d15646", 4.6, 4.2],
    ["#f0a888", "#be4c3c", 4.4, 3.8],
    ["#8ec8c0", "#466e98", 4.6, 4.0],
    ["#f4e29a", "#b84f42", 4.8, 3.9],
    ["#a8cde6", "#50649e", 4.6, 4.2],
    ["#f0b6c2", "#724e92", 4.5, 3.8],
    ["#bde0b4", "#cc6844", 4.6, 4.1],
    ["#e6d0f4", "#55689e", 4.6, 4.0],
  ];
  const rightHouses = [
    ["#8fc8a8", "#5078a8", 4.6, 4.0],
    ["#f2a8b8", "#c84e48", 4.5, 4.2],
    ["#c8b0e6", "#6c4b94", 4.6, 3.9],
    ["#f2cc88", "#3e70a6", 4.8, 4.1],
    ["#96c8e8", "#c85242", 4.6, 3.8],
    ["#f4b898", "#5d4c90", 4.5, 4.2],
    ["#b4dcb6", "#c45c3c", 4.6, 4.0],
    ["#e8d0f2", "#4668a0", 4.6, 3.9],
  ];

  const makeAvenueHouse = (side, z, wallCol, roofCol, w, h, hasSign = false) => {
    const hGrp = new THREE.Group();
    const d = 5.4;
    // Rotate so house front (+z local) faces inward toward the central avenue
    hGrp.position.set(side * (roadW / 2 + 4.4 + d / 2 - 0.8), 0.14, z);
    hGrp.rotation.y = side < 0 ? Math.PI / 2 : -Math.PI / 2;
    g.add(hGrp);

    // Main pastel box body
    tbox(hGrp, w, h, d, M(wallCol, { roughness: 0.82 }), 0, 0, 0);
    // Pitched triangular gable roof overhanging slightly
    const roofGeo = makeGableRoofGeo(w + 0.5, d + 0.6, 1.95);
    const roof = new THREE.Mesh(roofGeo, M(roofCol, { roughness: 0.78 }));
    roof.position.set(0, h, 0);
    roof.castShadow = true;
    roof.receiveShadow = true;
    hGrp.add(roof);
    // Door
    tbox(hGrp, 0.9, 1.65, 0.1, M("#583c2c"), -w * 0.18, 0, d / 2 + 0.03);
    // Framed pastel windows
    for (const wx of [w * 0.22]) {
      tbox(hGrp, 1.02, 1.02, 0.08, M("#f5f7fa"), wx, 1.05, d / 2 + 0.02);
      tbox(hGrp, 0.82, 0.82, 0.1, M("#c4e4fa", { roughness: 0.25 }), wx, 1.15, d / 2 + 0.03);
    }
    for (const wx of [-w * 0.24, w * 0.24]) {
      if (h > 3.9) {
        tbox(hGrp, 0.9, 0.9, 0.08, M("#f5f7fa"), wx, h - 1.45, d / 2 + 0.02);
        tbox(hGrp, 0.7, 0.7, 0.1, M("#b9dff8", { roughness: 0.25 }), wx, h - 1.35, d / 2 + 0.03);
      }
    }
    // Optional shop awning/signboard
    if (hasSign) {
      tbox(hGrp, w * 0.78, 0.42, 0.14, M("#40485c"), 0, 2.05, d / 2 + 0.16);
      tbox(hGrp, w * 0.82, 0.16, 0.65, M("#f5f7fa"), 0, 1.85, d / 2 + 0.34);
    }
  };

  leftHouses.forEach(([wc, rc, w, h], i) => {
    makeAvenueHouse(-1, 3.0 - i * 5.6, wc, rc, w, h, i === 2 || i === 5);
  });
  rightHouses.forEach(([wc, rc, w, h], i) => {
    makeAvenueHouse(1, 3.0 - i * 5.6, wc, rc, w, h, i === 1 || i === 4);
  });

  // Black lampposts with glowing white spherical globes lining BOTH sidewalks
  for (let z = 3.5; z >= -39; z -= 5.4) {
    for (const s of [-1, 1]) {
      const lx = s * (roadW / 2 + 0.62);
      cyl(g, 0.06, 0.08, 2.85, M("#252832", { roughness: 0.55 }), lx, 0.14, z, 8);
      add(g, new THREE.SphereGeometry(0.24, 14, 12), basic("#ffffff"), lx, 3.08, z, { cast: false, kind: "noink" });
    }
  }

  // Bright low-poly faceted green trees along both sidewalks
  const makeTree = (tx, tz, sc = 1) => {
    const tr = new THREE.Group();
    tr.position.set(tx, 0.14, tz);
    tr.scale.setScalar(sc);
    g.add(tr);
    cyl(tr, 0.18, 0.24, 1.25, M("#845c3c", { roughness: 0.9 }), 0, 0, 0, 7);
    const leafMat1 = M("#60be4e", { flatShading: true, roughness: 0.84 });
    const leafMat2 = M("#7ad45a", { flatShading: true, roughness: 0.84 });
    add(tr, new THREE.IcosahedronGeometry(0.92, 0), leafMat1, 0, 1.78, 0);
    add(tr, new THREE.IcosahedronGeometry(0.62, 0), leafMat2, 0.34, 2.25, 0.16);
    add(tr, new THREE.IcosahedronGeometry(0.56, 0), leafMat1, -0.38, 2.1, -0.1);
  };
  for (let z = 1.0; z >= -36; z -= 6.8) {
    makeTree(-(roadW / 2 + 2.3), z, 0.92 + ((Math.abs(z) * 13) % 3) * 0.08);
    makeTree(roadW / 2 + 2.3, z - 2.6, 0.95 + ((Math.abs(z) * 7) % 3) * 0.08);
  }

  // Tall Pastel Skyscraper Skyline (unclipped, balanced with blue sky, clouds & snowy peaks!)
  const towers = [
    { x: -16.8, z: -56, w: 5.8, h: 13.5, d: 5.6, col: "#f6d878", win: "#ffffff", bdr: "#e8c45a", cols: 4, rows: 7 },
    { x: -10.8, z: -58, w: 6.2, h: 19.5, d: 5.8, col: "#b69ae8", win: "#c8d6f6", bdr: "#f4f2fc", cols: 4, rows: 9 },
    { x: -2.0,  z: -62, w: 5.6, h: 25.0, d: 5.6, col: "#f2f5fa", win: "#d4e6f8", bdr: "#b8cce2", cols: 4, rows: 12 },
    { x: 5.6,   z: -57, w: 6.0, h: 17.5, d: 5.8, col: "#7dbbe8", win: "#b8e0fa", bdr: "#eef7fe", cols: 4, rows: 8 },
    { x: 12.6,  z: -59, w: 6.2, h: 22.0, d: 5.8, col: "#f099a2", win: "#f9c6cc", bdr: "#fef2f4", cols: 4, rows: 10 },
    { x: 18.8,  z: -56, w: 5.6, h: 14.5, d: 5.6, col: "#8ad4b2", win: "#ccf2df", bdr: "#f0fcf6", cols: 4, rows: 7 },
  ];
  towers.forEach((tw, i) => {
    const tex = makeSkyscraperTex(`skyT${i}`, tw.col, tw.win, tw.bdr, tw.cols, tw.rows);
    const matTw = rbx("#ffffff", tex, { roughness: 0.72 });
    const box = new THREE.Mesh(new THREE.BoxGeometry(tw.w, tw.h, tw.d), matTw);
    box.position.set(tw.x, tw.h / 2, tw.z);
    box.castShadow = false;
    box.receiveShadow = true;
    g.add(box);
    // Subtle roof cap
    tbox(g, tw.w + 0.25, 0.42, tw.d + 0.25, M("#f8fafc", { roughness: 0.65 }), tw.x, tw.h, tw.z, 1, { cast: false });
  });

  // Distant Snow-Capped Low-Poly Mountains peeking clearly between skyscrapers
  const makeMountain = (mx, mz, rad, h) => {
    const mt = new THREE.Group();
    mt.position.set(mx, 0, mz);
    g.add(mt);
    add(mt, new THREE.ConeGeometry(rad, h, 4), M("#d0dae8", { flatShading: true, roughness: 0.92 }), 0, h / 2, 0, { ry: Math.PI * 0.22, cast: false });
    add(mt, new THREE.ConeGeometry(rad * 0.48, h * 0.48, 4), M("#ffffff", { flatShading: true, roughness: 0.9 }), 0, h * 0.76, 0, { ry: Math.PI * 0.22, cast: false });
  };
  makeMountain(-20.5, -72, 13.5, 25);
  makeMountain(2.4, -74, 15.0, 27);
  makeMountain(22.5, -72, 14.0, 24);

  // Fluffy White Low-Poly Clouds hovering right behind the skyscraper tops
  const makeCloud = (cx, cy, cz, sc = 1) => {
    const cl = new THREE.Group();
    cl.position.set(cx, cy, cz);
    cl.scale.setScalar(sc);
    g.add(cl);
    const cm = basic("#ffffff");
    for (const [ox, oy, r] of [[-1.9, -0.2, 1.3], [-0.5, 0.5, 1.75], [1.1, 0.25, 1.5], [2.3, -0.25, 1.1]]) {
      add(cl, new THREE.SphereGeometry(r, 12, 10), cm, ox, oy, 0, { cast: false, kind: "noink" });
    }
  };
  makeCloud(-10.2, 20.6, -61, 1.25);
  makeCloud(12.2, 23.0, -62, 1.2);
  makeCloud(-19, 15.8, -64, 0.95);
  makeCloud(3.5, 19.2, -64, 0.9);

  // Low-poly cars driving along the avenue (animated in story.js via W.tw.cars)
  const car1 = makeCar("#f2ca44");
  car1.position.set(-1.6, 0.02, -26);
  g.add(car1);
  const car2 = makeCar("#4e84dc");
  car2.position.set(1.6, 0.02, -33);
  g.add(car2);
  const car3 = makeCar("#e86670");
  car3.position.set(-1.6, 0.02, -41);
  g.add(car3);
  const cars = [car1, car2, car3];

  // ---------------- Optional / Backwards-Compatible Story Props ----------------
  // Compact town clock tower set slightly off-center (behind left house row) so it never blocks the skyline
  const tower = new THREE.Group();
  tower.position.set(-13.5, 0, -34);
  g.add(tower);
  tbox(tower, 3.6, 10.5, 3.6, M("#ece6dc"), 0, 0, 0);
  tbox(tower, 4.0, 0.45, 4.0, M("#4e5a78"), 0, 10.5, 0);
  const spire = new THREE.Mesh(new THREE.ConeGeometry(2.7, 3.6, 4), M("#485c88"));
  spire.position.set(0, 12.5, 0);
  spire.rotation.y = Math.PI / 4;
  tower.add(spire);
  const clkFace = ctex("twClk", 256, 256, (c) => {
    c.fillStyle = "#fffdf6"; c.beginPath(); c.arc(128, 128, 118, 0, 7); c.fill();
    c.lineWidth = 14; c.strokeStyle = "#2b3040"; c.stroke();
    for (let i = 0; i < 12; i++) {
      const a = (i / 12) * Math.PI * 2;
      c.lineWidth = i % 3 === 0 ? 10 : 5;
      c.beginPath(); c.moveTo(128 + Math.cos(a) * 86, 128 + Math.sin(a) * 86);
      c.lineTo(128 + Math.cos(a) * 108, 128 + Math.sin(a) * 108); c.stroke();
    }
  });
  plane(tower, 2.0, 2.0, new THREE.MeshBasicMaterial({ map: clkFace, transparent: true }), 0, 8.2, 1.84, { kind: "noink" });
  const hands = new THREE.Group(); hands.position.set(0, 8.2, 1.88); tower.add(hands);
  const hG = new THREE.Group(), mG = new THREE.Group();
  hands.add(hG, mG);
  add(hG, new THREE.BoxGeometry(0.11, 0.56, 0.03), basic("#1d1420"), 0, 0.22, 0, { cast: false, kind: "noink" });
  add(mG, new THREE.BoxGeometry(0.07, 0.78, 0.03), basic("#c2302a"), 0, 0.32, 0.01, { cast: false, kind: "noink" });

  // Toggleable fountain prop (hidden by default so central avenue stays clean)
  const fountain = new THREE.Group();
  fountain.position.set(0, 0, -14);
  fountain.visible = false;
  g.add(fountain);
  cyl(fountain, 1.7, 1.9, 0.46, M("#cfd4de"), 0, 0, 0, 14);
  cyl(fountain, 1.48, 1.48, 0.14, basic("#68c4ec"), 0, 0.4, 0, 14, { kind: "noink", cast: false });
  cyl(fountain, 0.28, 0.38, 1.2, M("#bcc4d0"), 0, 0.42, 0, 12);
  cyl(fountain, 0.78, 0.35, 0.22, M("#cfd4de"), 0, 1.48, 0, 12);

  // Town signboard tucked cleanly along left sidewalk (toggleable)
  const signGrp = new THREE.Group();
  signGrp.position.set(-5.3, 0.14, -13.5);
  signGrp.rotation.y = 0.28;
  signGrp.visible = false;
  g.add(signGrp);
  cyl(signGrp, 0.06, 0.06, 2.3, M("#3a3f4e"), -1.0, 0, 0, 8);
  cyl(signGrp, 0.06, 0.06, 2.3, M("#3a3f4e"), 1.0, 0, 0, 8);
  plane(signGrp, 2.4, 0.76, rbx("#ffffff", SIGN("PUEBLO", "#3f6fd5", "#ffffff", 768, 256, "bold 116px 'DejaVu Sans', sans-serif")), 0, 2.0, 0.05, { kind: "noink" });

  // Mystery bus prop (hidden by default; toggle/move via W.tw.bus)
  const bus = new THREE.Group();
  bus.position.set(-22, 0.02, -6.0);
  bus.visible = false;
  g.add(bus);
  tbox(bus, 5.8, 2.3, 2.0, M("#e05a47"), 0, 0.42, 0);
  tbox(bus, 5.9, 0.2, 2.06, M("#f8f4e8"), 0, 2.72, 0);
  for (let i = -2; i <= 2; i++) plane(bus, 0.85, 0.68, basic("#d8f0ff"), i * 1.06, 1.9, 1.02, { kind: "noink" });
  for (const wx of [-1.85, 1.85]) for (const wz of [-1.0, 1.0]) add(bus, new THREE.CylinderGeometry(0.4, 0.4, 0.22, 12), M("#252830"), wx, 0.4, wz, { rx: Math.PI / 2 });

  // Mystery glowing portal / door (hidden by default; toggle via W.tw.door)
  const door = new THREE.Group();
  door.position.set(0, 0, -14.5);
  door.visible = false;
  g.add(door);
  tbox(door, 1.5, 2.5, 0.22, M("#5c40a8"), 0, 0, 0);
  plane(door, 1.15, 2.2, basic("#7ceeff"), 0, 1.18, 0.13, { kind: "noink" });

  return { g, X, hG, mG, bus, door, fountain, signGrp, tower, cars };
};

export const buildAll = () => ({ bd: buildBedroom(), sr: buildStreet(), fr: buildFair(), sd: buildStadium(), hp: buildHospital(), tw: buildTown() });
