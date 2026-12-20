import html
import json
import math
import subprocess
from pathlib import Path
from typing import Any, Dict, List


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=__WIDTH__, height=__HEIGHT__, initial-scale=1.0" />
<style>
  * {
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }
  html, body {
    width: __WIDTH__px;
    height: __HEIGHT__px;
    overflow: hidden;
    background: var(--bg-dark);
    font-family: "Noto Sans", "Liberation Sans", "DejaVu Sans", Arial, sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  :root {
    --bg-dark: __BG_DARK__;
    --bg-light: __BG_LIGHT__;
    --primary: __PRIMARY__;
    --secondary: __SECONDARY__;
    --accent: __ACCENT__;
    --hud-yellow: #FFD60A;
    --ink: #FFFFFF;
  }
  #stage {
    position: relative;
    width: __WIDTH__px;
    height: __HEIGHT__px;
    overflow: hidden;
    background: linear-gradient(180deg, var(--bg-dark) 0%, var(--bg-light) 100%);
  }
  #camera {
    position: absolute;
    inset: 0;
    transform-origin: center center;
    will-change: transform;
  }
  #bg-layer {
    position: absolute;
    inset: -5%;
    width: 110%;
    height: 110%;
    pointer-events: none;
  }
  #bg-layer > svg {
    width: 100%;
    height: 100%;
    display: block;
  }
  #entities {
    position: absolute;
    inset: 0;
    pointer-events: none;
  }
  .entity-char {
    position: absolute;
    transform-origin: 50% 100%;
    will-change: transform, opacity;
  }
  .entity-char-inner {
    position: relative;
    width: 100%;
    height: 100%;
    transform-origin: 50% 100%;
    filter: drop-shadow(0 20px 24px rgba(0, 0, 0, 0.48));
  }
  .entity-char-inner > svg {
    width: 100%;
    height: 100%;
    display: block;
    overflow: visible;
  }
  .ground-shadow {
    position: absolute;
    left: 50%;
    bottom: -12px;
    width: 70%;
    height: 34px;
    transform: translateX(-50%);
    background: radial-gradient(ellipse at center, rgba(0, 0, 0, 0.56) 0%, rgba(0, 0, 0, 0) 72%);
    border-radius: 50%;
    z-index: -1;
  }
  .entity-prop {
    position: absolute;
    will-change: opacity;
  }
  .entity-prop-inner {
    position: relative;
    width: 100%;
    height: 100%;
    transform-origin: 50% 50%;
    filter: drop-shadow(0 16px 22px rgba(0, 0, 0, 0.48));
    will-change: transform, opacity;
  }
  .entity-prop-inner > svg {
    width: 100%;
    height: 100%;
    display: block;
    overflow: visible;
  }
  /* Label vive FUERA de .entity-prop-inner para no girar ni ponerse al reves */
  .prop-label {
    position: absolute;
    left: 50%;
    top: calc(100% + 14px);
    transform: translateX(-50%);
    background: rgba(10, 14, 24, 0.90);
    color: #FFFFFF;
    border: 3px solid var(--hud-yellow);
    padding: 7px 20px;
    border-radius: 999px;
    font-size: 26px;
    font-weight: 800;
    letter-spacing: 0.4px;
    white-space: nowrap;
    box-shadow: 0 10px 22px rgba(0, 0, 0, 0.52);
    z-index: 5;
  }
  #atmosphere {
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 40;
  }
  #grade-top {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 290px;
    background: linear-gradient(180deg, rgba(6, 9, 18, 0.72) 0%, rgba(6, 9, 18, 0.28) 60%, rgba(6, 9, 18, 0) 100%);
    pointer-events: none;
    z-index: 44;
  }
  #vignette {
    position: absolute;
    inset: 0;
    background: radial-gradient(
      ellipse at 50% 44%,
      rgba(0, 0, 0, 0) 50%,
      rgba(0, 0, 0, 0.28) 82%,
      rgba(0, 0, 0, 0.58) 100%
    );
    pointer-events: none;
    z-index: 45;
  }
  #grade-bottom {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 500px;
    background: linear-gradient(180deg, rgba(6, 9, 18, 0) 0%, rgba(6, 9, 18, 0.62) 58%, rgba(6, 9, 18, 0.88) 100%);
    pointer-events: none;
    z-index: 46;
  }

  /* ----- HUD Documental Superior ----- */
  #hud-top {
    position: absolute;
    top: 52px;
    left: 48px;
    right: 48px;
    z-index: 62;
    pointer-events: none;
  }
  #hud-meta-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 18px;
  }
  #topic-pill {
    display: inline-flex;
    align-items: center;
    gap: 12px;
    padding: 10px 22px;
    background: rgba(10, 14, 24, 0.82);
    border: 2px solid rgba(255, 255, 255, 0.20);
    border-left: 6px solid var(--hud-yellow);
    border-radius: 14px;
    color: #F8FAFC;
    font-size: 24px;
    font-weight: 800;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    max-width: 720px;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    box-shadow: 0 10px 24px rgba(0, 0, 0, 0.42);
  }
  #topic-dot {
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: var(--hud-yellow);
    box-shadow: 0 0 12px var(--hud-yellow);
    flex-shrink: 0;
  }
  #scene-counter {
    padding: 10px 20px;
    background: rgba(10, 14, 24, 0.84);
    border: 2px solid var(--hud-yellow);
    border-radius: 14px;
    color: var(--hud-yellow);
    font-size: 25px;
    font-weight: 900;
    letter-spacing: 1.5px;
    white-space: nowrap;
    box-shadow: 0 10px 24px rgba(0, 0, 0, 0.42);
  }
  #stage-banner-wrap {
    display: flex;
    justify-content: center;
    width: 100%;
  }
  #stage-banner {
    display: inline-block;
    max-width: 960px;
    padding: 14px 34px;
    background: rgba(10, 14, 24, 0.88);
    border: 3px solid rgba(255, 214, 10, 0.92);
    border-bottom: 7px solid var(--hud-yellow);
    border-radius: 18px;
    color: #FFFFFF;
    font-size: 40px;
    font-weight: 900;
    line-height: 1.12;
    text-align: center;
    text-transform: uppercase;
    letter-spacing: 0.9px;
    box-shadow: 0 16px 36px rgba(0, 0, 0, 0.55);
    transform-origin: center center;
  }

  /* ----- Tarjeta de Dato / KPI ----- */
  #data-card {
    position: absolute;
    top: 285px;
    right: 48px;
    min-width: 240px;
    max-width: 390px;
    padding: 16px 26px;
    background: rgba(10, 14, 24, 0.88);
    border: 2px solid rgba(255, 255, 255, 0.18);
    border-top: 6px solid var(--hud-yellow);
    border-radius: 18px;
    text-align: right;
    z-index: 60;
    box-shadow: 0 16px 32px rgba(0, 0, 0, 0.50);
    transform-origin: right center;
  }
  #data-value {
    color: var(--hud-yellow);
    font-size: 46px;
    font-weight: 900;
    line-height: 1.05;
    letter-spacing: 0.4px;
    text-shadow: 0 4px 12px rgba(0, 0, 0, 0.45);
  }
  #data-label {
    margin-top: 4px;
    color: #E2E8F0;
    font-size: 21px;
    font-weight: 800;
    letter-spacing: 0.9px;
    text-transform: uppercase;
  }

  /* ----- Subtítulos Karaoke de Alto Contraste ----- */
  #subtitles-wrap {
    position: absolute;
    left: 44px;
    right: 44px;
    bottom: 205px;
    min-height: 190px;
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 72;
    pointer-events: none;
  }
  #subtitles {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    align-items: center;
    gap: 8px 6px;
    max-width: 980px;
    padding: 14px 26px;
    background: rgba(7, 10, 18, 0.42);
    border-radius: 24px;
    text-align: center;
    transform-origin: center center;
  }
  .sub-word {
    display: inline-block;
    margin: 0 11px;
    padding: 0 3px;
    font-size: 56px;
    font-weight: 900;
    line-height: 1.18;
    color: #FFFFFF;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    -webkit-text-stroke: 6px #070A10;
    paint-order: stroke fill;
    text-shadow: 0 6px 0 rgba(0, 0, 0, 0.78), 0 12px 24px rgba(0, 0, 0, 0.65);
    transform-origin: center center;
  }
  .sub-word.active {
    color: var(--hud-yellow);
    -webkit-text-stroke: 7px #05070B;
    text-shadow: 0 6px 0 rgba(0, 0, 0, 0.85), 0 0 22px rgba(255, 214, 10, 0.45);
  }
  .sub-word.spoken {
    color: #F8FAFC;
  }
  .sub-word.upcoming {
    color: rgba(255, 255, 255, 0.88);
  }

  /* ----- Barra de progreso segmentada por escenas ----- */
  #progress-segments {
    position: absolute;
    left: 36px;
    right: 36px;
    bottom: 34px;
    height: 12px;
    display: flex;
    gap: 8px;
    z-index: 80;
    pointer-events: none;
  }
  .prog-seg {
    position: relative;
    flex: 1;
    height: 100%;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.24);
    overflow: hidden;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.45);
  }
  .prog-seg-fill {
    width: 0%;
    height: 100%;
    background: var(--hud-yellow);
    border-radius: 999px;
    box-shadow: 0 0 12px rgba(255, 214, 10, 0.7);
  }
  #transition-overlay {
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 90;
    opacity: 0;
  }
</style>
</head>
<body>
  <div id="stage">
    <div id="camera">
      <div id="bg-layer">__BG_SVG__</div>
      <div id="entities">__ENTITIES_HTML__</div>
    </div>
    <div id="atmosphere"></div>
    <div id="grade-top"></div>
    <div id="vignette"></div>
    <div id="grade-bottom"></div>

    <div id="hud-top">
      <div id="hud-meta-row">
        <div id="topic-pill"><span id="topic-dot"></span><span>__TOPIC_SHORT__</span></div>
        <div id="scene-counter">__SCENE_COUNTER__</div>
      </div>
      <div id="stage-banner-wrap">__STAGE_BANNER_HTML__</div>
    </div>

    __DATA_CARD_HTML__

    <div id="subtitles-wrap">
      <div id="subtitles"></div>
    </div>

    <div id="progress-segments">__PROGRESS_SEGMENTS_HTML__</div>
    <div id="transition-overlay"></div>
  </div>

<script>
const DATA = __SCENE_JSON__;

function clamp(v, min, max) {
  return Math.max(min, Math.min(max, v));
}

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function easeOutBack(x) {
  const c1 = 1.70158;
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
}

function easeOutCubic(x) {
  return 1 - Math.pow(1 - x, 3);
}

function easeInOutQuad(x) {
  return x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2;
}

function easeOutBounce(x) {
  const n1 = 7.5625;
  const d1 = 2.75;
  if (x < 1 / d1) return n1 * x * x;
  if (x < 2 / d1) return n1 * (x -= 1.5 / d1) * x + 0.75;
  if (x < 2.5 / d1) return n1 * (x -= 2.25 / d1) * x + 0.9375;
  return n1 * (x -= 2.625 / d1) * x + 0.984375;
}

function findPart(root, names) {
  for (const name of names) {
    let el = root.querySelector(`[data-part="${name}"]`);
    if (el) return el;
    el = root.querySelector(`[id$="__${name}"]`);
    if (el) return el;
    el = root.querySelector(`[id="${name}"]`);
    if (el) return el;
  }
  return null;
}

function parseExplicitPivot(el) {
  if (!el) return null;
  const raw = el.getAttribute("data-pivot");
  if (!raw) return null;
  const m = raw.trim().match(/^(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)$/);
  if (!m) return null;
  return { x: parseFloat(m[1]), y: parseFloat(m[2]) };
}

function computeSmartPivot(el, mode, torsoCenterX) {
  if (!el) return null;
  const explicit = parseExplicitPivot(el);
  if (explicit) return explicit;
  try {
    const b = el.getBBox();
    if (!b || (b.width === 0 && b.height === 0)) return null;
    if (mode === "arm") {
      // El hombro SIEMPRE es el borde superior mas cercano al centro del torso
      const armCx = b.x + b.width * 0.5;
      const isViewerLeft = torsoCenterX !== null ? (armCx < torsoCenterX) : true;
      const px = isViewerLeft ? (b.x + b.width * 0.84) : (b.x + b.width * 0.16);
      const py = b.y + Math.min(20, b.height * 0.14);
      return { x: px, y: py };
    }
    if (mode === "top") {
      return { x: b.x + b.width * 0.5, y: b.y + Math.min(16, b.height * 0.11) };
    }
    if (mode === "bottom") {
      return { x: b.x + b.width * 0.5, y: b.y + b.height - Math.min(12, b.height * 0.10) };
    }
    return { x: b.x + b.width * 0.5, y: b.y + b.height * 0.5 };
  } catch (e) {
    return null;
  }
}

function setSvgRot(partInfo, deg, dx = 0, dy = 0, sx = 1, sy = 1) {
  if (!partInfo || !partInfo.el) return;
  const base = partInfo.baseTransform ? (" " + partInfo.baseTransform) : "";
  if (partInfo.pivot) {
    const px = partInfo.pivot.x;
    const py = partInfo.pivot.y;
    partInfo.el.setAttribute(
      "transform",
      `translate(${(px + dx).toFixed(2)} ${(py + dy).toFixed(2)}) rotate(${deg.toFixed(2)}) scale(${sx.toFixed(3)} ${sy.toFixed(3)}) translate(${(-px).toFixed(2)} ${(-py).toFixed(2)})${base}`
    );
  } else {
    partInfo.el.setAttribute(
      "transform",
      `translate(${dx.toFixed(2)} ${dy.toFixed(2)}) rotate(${deg.toFixed(2)}) scale(${sx.toFixed(3)} ${sy.toFixed(3)})${base}`
    );
  }
}

const cameraEl = document.getElementById("camera");
const bannerEl = document.getElementById("stage-banner");
const dataCardEl = document.getElementById("data-card");
const subsEl = document.getElementById("subtitles");
const transEl = document.getElementById("transition-overlay");
const atmosphereEl = document.getElementById("atmosphere");
const segFills = Array.from(document.querySelectorAll(".prog-seg-fill"));

const bgSvg = document.querySelector("#bg-layer svg");
const bgLayers = bgSvg ? {
  far: findPart(bgSvg, ["layer_far", "layer-far", "fondo_lejano", "far"]),
  mid: findPart(bgSvg, ["layer_mid", "layer-mid", "plano_medio", "mid"]),
  fg: findPart(bgSvg, ["layer_fg", "layer-fg", "primer_plano", "fg"]),
} : { far: null, mid: null, fg: null };

const moodOverlays = {
  noche: "linear-gradient(180deg, rgba(12,20,48,0.20) 0%, rgba(0,0,0,0) 60%)",
  atardecer: "linear-gradient(180deg, rgba(255,112,48,0.14) 0%, rgba(90,20,55,0.10) 100%)",
  dramatico: "linear-gradient(180deg, rgba(12,12,20,0.28) 0%, rgba(120,16,32,0.10) 100%)",
  neon: "radial-gradient(circle at 20% 20%, rgba(0,220,255,0.14), rgba(0,0,0,0) 50%), radial-gradient(circle at 80% 75%, rgba(255,0,180,0.12), rgba(0,0,0,0) 45%)",
  estadio: "radial-gradient(circle at 18% 12%, rgba(255,250,210,0.24), rgba(0,0,0,0) 42%), radial-gradient(circle at 82% 12%, rgba(255,250,210,0.24), rgba(0,0,0,0) 42%)",
  dia: "linear-gradient(180deg, rgba(255,248,220,0.06) 0%, rgba(0,0,0,0) 50%)",
  interior: "linear-gradient(180deg, rgba(255,230,190,0.08) 0%, rgba(0,0,0,0.10) 100%)"
};
atmosphereEl.style.background = moodOverlays[DATA.ambiente] || moodOverlays.dia;

// Preparar rigs articulados respetando transformaciones previas y hombro mas cercano al torso
const charRigs = Array.from(document.querySelectorAll(".entity-char")).map((wrap, idx) => {
  const inner = wrap.querySelector(".entity-char-inner");
  const svg = inner.querySelector("svg");
  const action = wrap.dataset.action || "idle";
  const flip = wrap.dataset.flip === "1" ? -1 : 1;
  const makePart = (names) => {
    const el = svg ? findPart(svg, names) : null;
    return { el, pivot: null, baseTransform: el ? (el.getAttribute("transform") || "") : "" };
  };
  const parts = {
    head: makePart(["head", "cabeza"]),
    mouth: makePart(["mouth", "boca"]),
    torso: makePart(["torso", "body", "cuerpo"]),
    leftArm: makePart(["left_arm", "left-arm", "brazo_izq", "arm_left"]),
    rightArm: makePart(["right_arm", "right-arm", "brazo_der", "arm_right"]),
    leftLeg: makePart(["left_leg", "left-leg", "pierna_izq", "leg_left"]),
    rightLeg: makePart(["right_leg", "right-leg", "pierna_der", "leg_right"]),
  };
  let torsoCx = 180;
  if (parts.torso.el) {
    try {
      const tb = parts.torso.el.getBBox();
      if (tb && tb.width > 0) torsoCx = tb.x + tb.width * 0.5;
    } catch (e) {}
  }
  parts.head.pivot = computeSmartPivot(parts.head.el, "bottom", torsoCx);
  parts.mouth.pivot = computeSmartPivot(parts.mouth.el, "center", torsoCx);
  parts.torso.pivot = computeSmartPivot(parts.torso.el, "bottom", torsoCx);
  parts.leftArm.pivot = computeSmartPivot(parts.leftArm.el, "arm", torsoCx);
  parts.rightArm.pivot = computeSmartPivot(parts.rightArm.el, "arm", torsoCx);
  parts.leftLeg.pivot = computeSmartPivot(parts.leftLeg.el, "top", torsoCx);
  parts.rightLeg.pivot = computeSmartPivot(parts.rightLeg.el, "top", torsoCx);
  return { wrap, inner, action, flip, idx, parts };
});

// Preparar props (el .prop-label queda afuera de .entity-prop-inner para no rotar)
const propItems = Array.from(document.querySelectorAll(".entity-prop")).map((wrap, idx) => {
  return {
    wrap,
    inner: wrap.querySelector(".entity-prop-inner"),
    label: wrap.querySelector(".prop-label"),
    anim: wrap.dataset.anim || "pop_in",
    baseRot: parseFloat(wrap.dataset.rot || "0"),
    idx
  };
});

// Subtítulos agrupados en bloques cortos (max 4 palabras o 24 caracteres)
const chunks = [];
(function buildChunks() {
  const words = DATA.words || [];
  let cur = [];
  let charCount = 0;
  for (const w of words) {
    const clean = String(w.word || "").trim();
    if (!clean) continue;
    if (cur.length >= 4 || (cur.length > 0 && charCount + clean.length + 1 > 24)) {
      chunks.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end });
      cur = [];
      charCount = 0;
    }
    cur.push({ word: clean, start: Number(w.start), end: Number(w.end) });
    charCount += clean.length + 1;
  }
  if (cur.length > 0) {
    chunks.push({ words: cur, start: cur[0].start, end: cur[cur.length - 1].end });
  }
})();

let activeChunkIndex = -1;
let wordSpans = [];

function updateSubtitles(t) {
  if (chunks.length === 0) {
    subsEl.innerHTML = "";
    subsEl.style.opacity = "0";
    return false;
  }
  let foundIdx = -1;
  for (let i = 0; i < chunks.length; i++) {
    const nextStart = i + 1 < chunks.length ? chunks[i + 1].start : DATA.duration + 1;
    if (t >= chunks[i].start - 0.08 && t < nextStart - 0.02) {
      foundIdx = i;
      break;
    }
  }
  if (foundIdx === -1) {
    subsEl.style.opacity = "0";
    if (activeChunkIndex !== -1) {
      subsEl.innerHTML = "";
      activeChunkIndex = -1;
      wordSpans = [];
    }
    return false;
  }
  subsEl.style.opacity = "1";
  const chunk = chunks[foundIdx];
  if (foundIdx !== activeChunkIndex) {
    activeChunkIndex = foundIdx;
    subsEl.innerHTML = "";
    wordSpans = chunk.words.map((w) => {
      const span = document.createElement("span");
      span.className = "sub-word upcoming";
      span.textContent = w.word;
      subsEl.appendChild(span);
      return span;
    });
  }
  const age = clamp((t - chunk.start) / 0.14, 0, 1);
  const popScale = lerp(0.90, 1.0, easeOutBack(age));
  subsEl.style.transform = `scale(${popScale.toFixed(3)})`;

  let speakingNow = false;
  chunk.words.forEach((w, idx) => {
    const span = wordSpans[idx];
    const isActive = t >= w.start - 0.04 && t <= w.end + 0.08;
    const isSpoken = t > w.end + 0.08;
    if (isActive) {
      speakingNow = true;
      span.className = "sub-word active";
      const wp = clamp((t - w.start) / Math.max(0.08, (w.end - w.start)), 0, 1);
      const pulse = 1.0 + Math.sin(wp * Math.PI) * 0.08;
      span.style.transform = `scale(${pulse.toFixed(3)}) translateY(-4px)`;
    } else if (isSpoken) {
      span.className = "sub-word spoken";
      span.style.transform = "scale(1)";
    } else {
      span.className = "sub-word upcoming";
      span.style.transform = "scale(0.98)";
    }
  });
  return speakingNow;
}

function updateCharacter(rig, t, speaking) {
  const { inner, action, flip, idx, parts } = rig;
  const enterT = clamp((t - idx * 0.08) / 0.36, 0, 1);
  const enterScale = lerp(0.86, 1.0, easeOutBack(enterT));
  const enterY = lerp(38, 0, easeOutCubic(enterT));
  const breath = Math.sin(t * 2.5 + idx * 1.2);

  let dx = 0;
  let dy = enterY;
  let bodyRot = 0;
  let sx = flip * enterScale;
  let sy = enterScale * (1 + breath * 0.012);

  // Rotaciones contenidas para que las extremidades NUNCA se despeguen del torso
  let headRot = breath * 1.6;
  let lArmRot = 0;
  let rArmRot = 0;
  let lLegRot = 0;
  let rLegRot = 0;
  let mouthSy = speaking ? (0.45 + 0.65 * Math.abs(Math.sin(t * 17 + idx))) : 0.32;

  if (action === "hablar" || action === "explicar") {
    headRot = Math.sin(t * 4.5 + idx) * (speaking ? 3.2 : 1.2);
    rArmRot = -10 + Math.sin(t * 4.0) * (speaking ? 11 : 4);
    lArmRot = 6 + Math.cos(t * 2.8) * 5;
    bodyRot = Math.sin(t * 1.8) * 1.1;
  } else if (action === "caminar") {
    const ph = t * 5.2 + idx;
    lLegRot = Math.sin(ph) * 15;
    rLegRot = -Math.sin(ph) * 15;
    lArmRot = -Math.sin(ph) * 14;
    rArmRot = Math.sin(ph) * 14;
    dy += -Math.abs(Math.sin(ph)) * 12;
  } else if (action === "correr") {
    const ph = t * 9.5 + idx;
    lLegRot = Math.sin(ph) * 24;
    rLegRot = -Math.sin(ph) * 24;
    lArmRot = -Math.sin(ph) * 22;
    rArmRot = Math.sin(ph) * 22;
    dy += -Math.abs(Math.sin(ph)) * 20;
    bodyRot = 5;
  } else if (action === "celebrar" || action === "saltar") {
    const hop = Math.abs(Math.sin(t * 5.6 + idx));
    dy += -hop * 32;
    rArmRot = -38 + Math.sin(t * 8) * 8;
    lArmRot = 38 - Math.sin(t * 8) * 8;
    headRot = Math.sin(t * 5) * 3;
  } else if (action === "patear") {
    const cycle = (t * 1.3) % 1.0;
    if (cycle < 0.35) {
      rLegRot = lerp(0, 18, cycle / 0.35);
      bodyRot = lerp(0, -4, cycle / 0.35);
    } else if (cycle < 0.55) {
      rLegRot = lerp(18, -32, easeOutCubic((cycle - 0.35) / 0.2));
      bodyRot = lerp(-4, 6, (cycle - 0.35) / 0.2);
    } else {
      rLegRot = lerp(-32, 0, easeInOutQuad((cycle - 0.55) / 0.45));
      bodyRot = lerp(6, 0, (cycle - 0.55) / 0.45);
    }
    lArmRot = 12;
    rArmRot = -10;
  } else if (action === "senalar") {
    rArmRot = -30 + Math.sin(t * 4.2) * 5;
    lArmRot = 6;
    headRot = -2 + Math.sin(t * 2.5) * 1.8;
  } else if (action === "pensar") {
    rArmRot = -24 + Math.sin(t * 2.0) * 3;
    headRot = 4 + Math.sin(t * 1.6) * 1.5;
    bodyRot = -1;
  } else if (action === "triste" || action === "solemne") {
    headRot = 5 + Math.sin(t * 1.2) * 1.4;
    bodyRot = Math.sin(t * 1.0) * 0.6;
    lArmRot = 3;
    rArmRot = -3;
    dy += Math.sin(t * 1.8) * 3;
  } else if (action === "tension") {
    bodyRot = Math.sin(t * 3.0) * 1.2;
    lArmRot = 12 + Math.sin(t * 5.0) * 4;
    rArmRot = -12 - Math.sin(t * 5.0) * 4;
    headRot = Math.sin(t * 2.6) * 2.5;
  } else if (action === "sorpresa") {
    const p = clamp(t / 0.32, 0, 1);
    dy += -Math.sin(p * Math.PI) * 18;
    lArmRot = 22 + Math.sin(t * 6) * 4;
    rArmRot = -22 - Math.sin(t * 6) * 4;
    mouthSy = 1.15;
  } else if (action === "heroico") {
    lArmRot = 10 + Math.sin(t * 2.0) * 2;
    rArmRot = -10 - Math.sin(t * 2.0) * 2;
    headRot = -2.5;
    dy += Math.sin(t * 2.0) * 4;
  } else {
    lArmRot = Math.sin(t * 2.0 + idx) * 3;
    rArmRot = -Math.sin(t * 2.0 + idx) * 3;
  }

  inner.style.opacity = clamp(enterT * 1.7, 0, 1).toFixed(3);
  inner.style.transform = `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px) rotate(${bodyRot.toFixed(2)}deg) scale(${sx.toFixed(3)}, ${sy.toFixed(3)})`;

  setSvgRot(parts.head, headRot);
  setSvgRot(parts.leftArm, lArmRot);
  setSvgRot(parts.rightArm, rArmRot);
  setSvgRot(parts.leftLeg, lLegRot);
  setSvgRot(parts.rightLeg, rLegRot);
  setSvgRot(parts.mouth, 0, 0, 0, 1, clamp(mouthSy, 0.3, 1.3));
}

function updateProp(item, t) {
  const { inner, label, anim, baseRot, idx } = item;
  const delay = 0.08 + idx * 0.12;
  const local = Math.max(0, t - delay);
  const p = clamp(local / 0.42, 0, 1);

  let dx = 0;
  let dy = 0;
  let rot = clamp(baseRot, -20, 20);
  let scale = 1.0;
  let opacity = 1.0;

  if (anim === "pop_in") {
    scale = lerp(0.18, 1.0, easeOutBack(p));
    opacity = clamp(p * 2.2, 0, 1);
    dy = Math.sin(t * 2.6 + idx) * 7;
  } else if (anim === "flotar") {
    scale = lerp(0.65, 1.0, easeOutCubic(p));
    opacity = clamp(p * 2, 0, 1);
    dy = Math.sin(t * 2.5 + idx * 1.4) * 16;
    rot = baseRot + Math.sin(t * 1.6 + idx) * 4;
  } else if (anim === "girar") {
    scale = lerp(0.55, 1.0, easeOutBack(p));
    opacity = clamp(p * 2, 0, 1);
    rot = baseRot + t * 90;
  } else if (anim === "rebotar") {
    scale = lerp(0.7, 1.0, easeOutCubic(p));
    opacity = clamp(p * 2, 0, 1);
    dy = -Math.abs(Math.sin(t * 4.6 + idx)) * 46;
    rot = baseRot + Math.sin(t * 4.6 + idx) * 10;
  } else if (anim === "pulsar") {
    opacity = clamp(p * 2, 0, 1);
    scale = 1.0 + Math.sin(t * 5.2 + idx) * 0.09;
  } else if (anim === "sacudir") {
    opacity = clamp(p * 2, 0, 1);
    dx = Math.sin(t * 28 + idx) * 8;
    rot = baseRot + Math.cos(t * 24 + idx) * 6;
  } else if (anim === "entrar_izq") {
    dx = lerp(-340, 0, easeOutCubic(p));
    opacity = clamp(p * 2, 0, 1);
    dy = Math.sin(t * 2.4 + idx) * 5;
  } else if (anim === "entrar_der") {
    dx = lerp(340, 0, easeOutCubic(p));
    opacity = clamp(p * 2, 0, 1);
    dy = Math.sin(t * 2.4 + idx) * 5;
  } else if (anim === "subir") {
    dy = lerp(210, 0, easeOutBack(p)) + Math.sin(t * 2.4 + idx) * 6;
    opacity = clamp(p * 2, 0, 1);
  } else if (anim === "caer") {
    dy = lerp(-280, 0, easeOutBounce(clamp(local / 0.68, 0, 1)));
    opacity = clamp(local / 0.16, 0, 1);
  } else if (anim === "lanzar_arco") {
    const cycle = (local % 2.4) / 2.4;
    dx = lerp(-140, 170, cycle);
    dy = -Math.sin(cycle * Math.PI) * 190;
    rot = baseRot + cycle * 360;
    opacity = Math.sin(clamp(cycle, 0.02, 0.98) * Math.PI) > 0.15 ? 1 : 0.4;
  } else {
    opacity = clamp(p * 2.2, 0, 1);
  }

  inner.style.opacity = opacity.toFixed(3);
  inner.style.transform = `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px) rotate(${rot.toFixed(2)}deg) scale(${scale.toFixed(3)})`;

  // Label SIEMPRE derecho, horizontal y legible
  if (label) {
    const lp = clamp((local - 0.1) / 0.25, 0, 1);
    label.style.opacity = lp.toFixed(3);
    label.style.transform = `translateX(-50%) translateY(${(lerp(12, 0, easeOutCubic(lp)) + dy * 0.15).toFixed(1)}px)`;
  }
}

window.__renderAt = function(t) {
  const dur = Math.max(0.1, DATA.duration);
  const progress = clamp(t / dur, 0, 1);

  // Cámara zoom-punch inicial + Ken Burns + sacudida con decaimiento
  const cam = DATA.camera || {};
  const zoomPunch = 0.035 * Math.exp(-t * 9.0);
  const zoom = lerp(cam.zoom_inicio ?? 1.0, cam.zoom_fin ?? 1.07, easeInOutQuad(progress)) + zoomPunch;
  const panX = lerp(cam.pan_x_inicio ?? 0, cam.pan_x_fin ?? 0, easeInOutQuad(progress));
  const panY = lerp(cam.pan_y_inicio ?? 0, cam.pan_y_fin ?? 0, easeInOutQuad(progress));
  const shakeAmp = Number(cam.sacudida || 0);
  const shakeDecay = shakeAmp > 0 ? Math.exp(-t * 2.6) : 0;
  const sx = shakeDecay * shakeAmp * Math.sin(t * 42);
  const sy = shakeDecay * shakeAmp * Math.cos(t * 35);

  cameraEl.style.transform = `translate(${(panX + sx).toFixed(2)}px, ${(panY + sy).toFixed(2)}px) scale(${zoom.toFixed(4)})`;

  // Parallax 2.5D del escenario
  if (bgLayers.far) bgLayers.far.setAttribute("transform", `translate(${(-panX * 0.16).toFixed(2)} ${(-panY * 0.10).toFixed(2)})`);
  if (bgLayers.mid) bgLayers.mid.setAttribute("transform", `translate(${(-panX * 0.36).toFixed(2)} ${(-panY * 0.22).toFixed(2)})`);
  if (bgLayers.fg) bgLayers.fg.setAttribute("transform", `translate(${(panX * 0.28).toFixed(2)} ${(panY * 0.18).toFixed(2)})`);

  // Animación de banner superior
  if (bannerEl) {
    const bp = clamp(t / 0.28, 0, 1);
    bannerEl.style.opacity = clamp(bp * 2, 0, 1).toFixed(3);
    bannerEl.style.transform = `scale(${lerp(0.84, 1.0, easeOutBack(bp)).toFixed(3)})`;
  }

  // Animación de tarjeta de dato
  if (dataCardEl) {
    const dp = clamp((t - 0.16) / 0.34, 0, 1);
    dataCardEl.style.opacity = clamp(dp * 2, 0, 1).toFixed(3);
    dataCardEl.style.transform = `translateX(${lerp(56, 0, easeOutCubic(dp)).toFixed(1)}px)`;
  }

  // Subtítulos karaoke
  const speaking = updateSubtitles(t);

  // Personajes y objetos
  for (const rig of charRigs) updateCharacter(rig, t, speaking);
  for (const item of propItems) updateProp(item, t);

  // Progreso segmentado por escena
  const curIdx = DATA.sceneIndex || 1;
  segFills.forEach((fill, idx) => {
    const segNum = idx + 1;
    if (segNum < curIdx) fill.style.width = "100%";
    else if (segNum === curIdx) fill.style.width = `${(progress * 100).toFixed(2)}%`;
    else fill.style.width = "0%";
  });

  // Transiciones
  const trans = DATA.transicion || "fade";
  if (trans === "flash" && t < 0.20) {
    transEl.style.background = "#FFFFFF";
    transEl.style.opacity = ((1 - t / 0.20) * 0.85).toFixed(3);
  } else if (trans === "fade" && t < 0.24) {
    transEl.style.background = "#05070B";
    transEl.style.opacity = (1 - t / 0.24).toFixed(3);
  } else if (trans === "zoom" && t < 0.20) {
    transEl.style.background = "#05070B";
    transEl.style.opacity = ((1 - t / 0.20) * 0.45).toFixed(3);
  } else {
    transEl.style.opacity = "0";
  }
};

window.__renderAt(0);
</script>
</body>
</html>
"""


def _z_index_for_layer(layer: str, is_prop: bool) -> int:
    mapping = {"detras": 12, "medio": 24, "frente": 34}
    base = mapping.get(str(layer or "medio").lower(), 24)
    return base + (2 if is_prop else 0)


def build_scene_html(
    scene: Dict[str, Any],
    plan: Dict[str, Any],
    assets_svg: Dict[str, Dict[str, str]],
    word_timings: List[Dict[str, Any]],
    scene_duration: float,
    total_duration: float,
    elapsed_before: float,
    scene_index: int = 1,
    scene_count: int = 1,
    width: int = 1080,
    height: int = 1920,
) -> str:
    paleta = plan.get("paleta") or {}
    bg_dark = str(paleta.get("fondo_oscuro") or "#0E1629")
    bg_light = str(paleta.get("fondo_claro") or "#1E325C")
    primary = str(paleta.get("primario") or "#2563EB")
    secondary = str(paleta.get("secundario") or "#10B981")
    accent = str(paleta.get("acento") or "#FFD60A")

    escenario_id = str(scene.get("escenario_id") or "")
    bg_svg = (assets_svg.get("escenarios") or {}).get(escenario_id, "")
    if not bg_svg:
        bg_svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="100%" height="100%" preserveAspectRatio="xMidYMid slice">'
            f'<defs><linearGradient id="fb_bg" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{html.escape(bg_dark)}"/>'
            f'<stop offset="100%" stop-color="{html.escape(bg_light)}"/>'
            f'</linearGradient></defs>'
            f'<rect width="{width}" height="{height}" fill="url(#fb_bg)"/>'
            f'<rect y="{int(height * 0.72)}" width="{width}" height="{int(height * 0.28)}" fill="#0A0F1A" opacity="0.55"/>'
            f'</svg>'
        )

    entities_parts: List[str] = []

    for ch in scene.get("personajes_en_escena") or []:
        cid = str(ch.get("id") or "")
        svg = (assets_svg.get("personajes") or {}).get(cid, "")
        if not svg:
            continue
        x = max(14.0, min(86.0, float(ch.get("x", 50))))
        y = max(62.0, min(84.0, float(ch.get("y", 78))))
        scale = max(0.55, min(1.5, float(ch.get("escala", 1.0))))
        flip = "1" if ch.get("voltear") else "0"
        action = html.escape(str(ch.get("accion") or "hablar"))
        z_idx = _z_index_for_layer(ch.get("z_capa", "medio"), is_prop=False)
        char_w = int(round(360 * scale))
        char_h = int(round(560 * scale))

        entities_parts.append(
            f'<div class="entity-char" data-action="{action}" data-flip="{flip}" '
            f'style="left:{x:.2f}%; top:{y:.2f}%; width:{char_w}px; height:{char_h}px; '
            f'transform:translate(-50%, -100%); z-index:{z_idx};">'
            f'<div class="ground-shadow"></div>'
            f'<div class="entity-char-inner">{svg}</div>'
            f'</div>'
        )

    for obj in scene.get("objetos_en_escena") or []:
        oid = str(obj.get("id") or "")
        svg = (assets_svg.get("objetos") or {}).get(oid, "")
        if not svg:
            continue
        x = max(12.0, min(88.0, float(obj.get("x", 50))))
        y = max(24.0, min(72.0, float(obj.get("y", 48))))
        scale = max(0.45, min(1.9, float(obj.get("escala", 1.0))))
        rot = max(-20.0, min(20.0, float(obj.get("rotacion", 0))))
        anim = html.escape(str(obj.get("animacion") or "pop_in"))
        z_idx = _z_index_for_layer(obj.get("z_capa", "medio"), is_prop=True)
        size = int(round(270 * scale))
        etiqueta = str(obj.get("etiqueta") or "").strip()
        label_html = f'<div class="prop-label">{html.escape(etiqueta)}</div>' if etiqueta else ""

        entities_parts.append(
            f'<div class="entity-prop" data-anim="{anim}" data-rot="{rot:.2f}" '
            f'style="left:{x:.2f}%; top:{y:.2f}%; width:{size}px; height:{size}px; '
            f'transform:translate(-50%, -50%); z-index:{z_idx};">'
            f'<div class="entity-prop-inner">{svg}</div>'
            f'{label_html}'
            f'</div>'
        )

    topic_short = str(plan.get("titulo_corto") or plan.get("titulo") or "HISTORIA").strip()[:34]
    counter_txt = f"{scene_index:02d} / {max(1, scene_count):02d}"

    stage_txt = str(scene.get("texto_clave") or scene.get("titulo_escena") or "").strip()
    stage_banner_html = f'<div id="stage-banner">{html.escape(stage_txt)}</div>' if stage_txt else ""

    dato_valor = str(scene.get("dato_valor") or "").strip()
    dato_etiqueta = str(scene.get("dato_etiqueta") or "").strip()
    data_card_html = ""
    if dato_valor:
        lbl_part = f'<div id="data-label">{html.escape(dato_etiqueta)}</div>' if dato_etiqueta else ""
        data_card_html = (
            f'<div id="data-card">'
            f'<div id="data-value">{html.escape(dato_valor)}</div>'
            f'{lbl_part}'
            f'</div>'
        )

    seg_html = "".join(
        '<div class="prog-seg"><div class="prog-seg-fill"></div></div>'
        for _ in range(max(1, scene_count))
    )

    scene_payload = {
        "duration": round(float(scene_duration), 4),
        "totalDuration": round(float(total_duration), 4),
        "elapsedBefore": round(float(elapsed_before), 4),
        "sceneIndex": scene_index,
        "sceneCount": max(1, scene_count),
        "ambiente": str(scene.get("ambiente") or "dia"),
        "transicion": str(scene.get("transicion") or "fade"),
        "camera": scene.get("camara") or {},
        "words": word_timings,
    }
    safe_json = json.dumps(scene_payload, ensure_ascii=False).replace("</", "<\\/")

    return (
        HTML_TEMPLATE.replace("__WIDTH__", str(width))
        .replace("__HEIGHT__", str(height))
        .replace("__BG_DARK__", html.escape(bg_dark))
        .replace("__BG_LIGHT__", html.escape(bg_light))
        .replace("__PRIMARY__", html.escape(primary))
        .replace("__SECONDARY__", html.escape(secondary))
        .replace("__ACCENT__", html.escape(accent))
        .replace("__BG_SVG__", bg_svg)
        .replace("__ENTITIES_HTML__", "\n".join(entities_parts))
        .replace("__TOPIC_SHORT__", html.escape(topic_short))
        .replace("__SCENE_COUNTER__", html.escape(counter_txt))
        .replace("__STAGE_BANNER_HTML__", stage_banner_html)
        .replace("__DATA_CARD_HTML__", data_card_html)
        .replace("__PROGRESS_SEGMENTS_HTML__", seg_html)
        .replace("__SCENE_JSON__", safe_json)
    )


def render_scene_video(
    page: Any,
    html_path: Path,
    out_mp4: Path,
    duration: float,
    fps: int = 30,
    width: int = 1080,
    height: int = 1920,
    capture_format: str = "jpeg",
) -> int:
    num_frames = max(1, int(math.floor(duration * fps + 0.5)))
    fmt = "png" if str(capture_format).lower() == "png" else "jpeg"
    codec = "png" if fmt == "png" else "mjpeg"

    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "image2pipe",
        "-vcodec",
        codec,
        "-framerate",
        str(fps),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(fps),
        "-s",
        f"{width}x{height}",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]

    page.goto(html_path.resolve().as_uri(), wait_until="load")
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    try:
        for i in range(num_frames):
            t = i / float(fps)
            page.evaluate("(t) => window.__renderAt(t)", t)
            if fmt == "png":
                img_bytes = page.screenshot(type="png", animations="allow")
            else:
                img_bytes = page.screenshot(type="jpeg", quality=92, animations="allow")
            try:
                proc.stdin.write(img_bytes)
            except BrokenPipeError:
                break
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass

    stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg falló al renderizar {out_mp4.name} (code={ret}): {stderr_out[-1200:]}")
    return num_frames
