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
    --ink: __TEXT_COLOR__;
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
    inset: -4%;
    width: 108%;
    height: 108%;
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
    filter: drop-shadow(0 18px 22px rgba(0, 0, 0, 0.42));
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
    bottom: -14px;
    width: 72%;
    height: 36px;
    transform: translateX(-50%);
    background: radial-gradient(ellipse at center, rgba(0, 0, 0, 0.52) 0%, rgba(0, 0, 0, 0) 72%);
    border-radius: 50%;
    z-index: -1;
  }
  .entity-prop {
    position: absolute;
    transform-origin: 50% 50%;
    will-change: transform, opacity;
  }
  .entity-prop-inner {
    position: relative;
    width: 100%;
    height: 100%;
    transform-origin: 50% 50%;
    filter: drop-shadow(0 14px 20px rgba(0, 0, 0, 0.45));
  }
  .entity-prop-inner > svg {
    width: 100%;
    height: 100%;
    display: block;
    overflow: visible;
  }
  .prop-label {
    position: absolute;
    left: 50%;
    bottom: -44px;
    transform: translateX(-50%);
    background: rgba(12, 16, 28, 0.86);
    color: var(--ink);
    border: 3px solid var(--accent);
    padding: 6px 18px;
    border-radius: 999px;
    font-size: 28px;
    font-weight: 800;
    letter-spacing: 0.4px;
    white-space: nowrap;
    box-shadow: 0 8px 18px rgba(0, 0, 0, 0.4);
  }
  #atmosphere {
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 40;
  }
  #vignette {
    position: absolute;
    inset: 0;
    background: radial-gradient(
      ellipse at 50% 44%,
      rgba(0, 0, 0, 0) 48%,
      rgba(0, 0, 0, 0.34) 84%,
      rgba(0, 0, 0, 0.62) 100%
    );
    pointer-events: none;
    z-index: 45;
  }
  #grade-bottom {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 460px;
    background: linear-gradient(180deg, rgba(0, 0, 0, 0) 0%, rgba(0, 0, 0, 0.58) 65%, rgba(0, 0, 0, 0.82) 100%);
    pointer-events: none;
    z-index: 46;
  }
  #callout-wrap {
    position: absolute;
    top: 120px;
    left: 60px;
    right: 60px;
    display: flex;
    justify-content: center;
    z-index: 60;
    pointer-events: none;
  }
  #callout {
    display: inline-block;
    max-width: 960px;
    padding: 18px 34px;
    background: rgba(10, 14, 24, 0.84);
    border: 4px solid var(--accent);
    border-radius: 24px;
    color: var(--ink);
    font-size: 46px;
    font-weight: 900;
    line-height: 1.15;
    text-align: center;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.52);
    transform-origin: center center;
  }
  #subtitles-wrap {
    position: absolute;
    left: 56px;
    right: 56px;
    bottom: 240px;
    min-height: 180px;
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 70;
    pointer-events: none;
  }
  #subtitles {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    align-items: center;
    gap: 14px 18px;
    max-width: 960px;
    text-align: center;
  }
  .sub-word {
    display: inline-block;
    font-size: 62px;
    font-weight: 900;
    line-height: 1.12;
    color: #FFFFFF;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    -webkit-text-stroke: 10px #090C14;
    paint-order: stroke fill;
    text-shadow: 0 8px 0 rgba(0, 0, 0, 0.65), 0 12px 24px rgba(0, 0, 0, 0.6);
    transform-origin: center center;
  }
  .sub-word.active {
    color: var(--accent);
    -webkit-text-stroke: 11px #05070B;
  }
  .sub-word.spoken {
    color: #EEF2FF;
  }
  #progress-bg {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 12px;
    background: rgba(255, 255, 255, 0.2);
    z-index: 80;
  }
  #progress-fill {
    width: 0%;
    height: 100%;
    background: linear-gradient(90deg, var(--primary), var(--accent));
    box-shadow: 0 0 16px var(--accent);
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
    <div id="vignette"></div>
    <div id="grade-bottom"></div>
    <div id="callout-wrap">__CALLOUT_HTML__</div>
    <div id="subtitles-wrap">
      <div id="subtitles"></div>
    </div>
    <div id="progress-bg"><div id="progress-fill"></div></div>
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

function computePivot(el, mode) {
  if (!el) return null;
  try {
    const b = el.getBBox();
    if (!b || (b.width === 0 && b.height === 0)) return null;
    if (mode === "top") return { x: b.x + b.width * 0.5, y: b.y + Math.min(10, b.height * 0.14) };
    if (mode === "bottom") return { x: b.x + b.width * 0.5, y: b.y + b.height - Math.min(8, b.height * 0.12) };
    if (mode === "left") return { x: b.x + b.width * 0.15, y: b.y + b.height * 0.5 };
    return { x: b.x + b.width * 0.5, y: b.y + b.height * 0.5 };
  } catch (e) {
    return null;
  }
}

function setSvgRot(partInfo, deg, dx = 0, dy = 0, sx = 1, sy = 1) {
  if (!partInfo || !partInfo.el) return;
  if (partInfo.pivot) {
    const px = partInfo.pivot.x;
    const py = partInfo.pivot.y;
    partInfo.el.setAttribute(
      "transform",
      `translate(${(px + dx).toFixed(2)} ${(py + dy).toFixed(2)}) rotate(${deg.toFixed(2)}) scale(${sx.toFixed(3)} ${sy.toFixed(3)}) translate(${(-px).toFixed(2)} ${(-py).toFixed(2)})`
    );
  } else {
    partInfo.el.setAttribute(
      "transform",
      `translate(${dx.toFixed(2)} ${dy.toFixed(2)}) rotate(${deg.toFixed(2)}) scale(${sx.toFixed(3)} ${sy.toFixed(3)})`
    );
  }
}

const cameraEl = document.getElementById("camera");
const calloutEl = document.getElementById("callout");
const subsEl = document.getElementById("subtitles");
const progressEl = document.getElementById("progress-fill");
const transEl = document.getElementById("transition-overlay");
const atmosphereEl = document.getElementById("atmosphere");

const bgSvg = document.querySelector("#bg-layer svg");
const bgLayers = bgSvg ? {
  far: findPart(bgSvg, ["layer_far", "layer-far", "fondo_lejano", "far"]),
  mid: findPart(bgSvg, ["layer_mid", "layer-mid", "plano_medio", "mid"]),
  fg: findPart(bgSvg, ["layer_fg", "layer-fg", "primer_plano", "fg"]),
} : { far: null, mid: null, fg: null };

// Ambient lighting tint per scene mood
const moodOverlays = {
  noche: "linear-gradient(180deg, rgba(10,18,46,0.22) 0%, rgba(0,0,0,0) 60%)",
  atardecer: "linear-gradient(180deg, rgba(255,112,48,0.16) 0%, rgba(120,25,65,0.12) 100%)",
  dramatico: "linear-gradient(180deg, rgba(12,12,18,0.34) 0%, rgba(120,16,32,0.10) 100%)",
  neon: "radial-gradient(circle at 20% 20%, rgba(0,220,255,0.14), rgba(0,0,0,0) 50%), radial-gradient(circle at 80% 75%, rgba(255,0,180,0.12), rgba(0,0,0,0) 45%)",
  estadio: "radial-gradient(circle at 18% 12%, rgba(255,250,210,0.26), rgba(0,0,0,0) 42%), radial-gradient(circle at 82% 12%, rgba(255,250,210,0.26), rgba(0,0,0,0) 42%)",
  dia: "linear-gradient(180deg, rgba(255,248,220,0.08) 0%, rgba(0,0,0,0) 50%)",
  interior: "linear-gradient(180deg, rgba(255,230,190,0.09) 0%, rgba(0,0,0,0.12) 100%)"
};
atmosphereEl.style.background = moodOverlays[DATA.ambiente] || moodOverlays.dia;

// Prepare articulated character rigs using exact SVG bounding boxes
const charRigs = Array.from(document.querySelectorAll(".entity-char")).map((wrap, idx) => {
  const inner = wrap.querySelector(".entity-char-inner");
  const svg = inner.querySelector("svg");
  const action = wrap.dataset.action || "idle";
  const flip = wrap.dataset.flip === "1" ? -1 : 1;
  const parts = svg ? {
    head: { el: findPart(svg, ["head", "cabeza"]), pivot: null },
    mouth: { el: findPart(svg, ["mouth", "boca"]), pivot: null },
    torso: { el: findPart(svg, ["torso", "body", "cuerpo"]), pivot: null },
    leftArm: { el: findPart(svg, ["left_arm", "left-arm", "brazo_izq", "arm_left"]), pivot: null },
    rightArm: { el: findPart(svg, ["right_arm", "right-arm", "brazo_der", "arm_right"]), pivot: null },
    leftLeg: { el: findPart(svg, ["left_leg", "left-leg", "pierna_izq", "leg_left"]), pivot: null },
    rightLeg: { el: findPart(svg, ["right_leg", "right-leg", "pierna_der", "leg_right"]), pivot: null },
  } : {};
  if (parts.head) parts.head.pivot = computePivot(parts.head.el, "bottom");
  if (parts.mouth) parts.mouth.pivot = computePivot(parts.mouth.el, "center");
  if (parts.torso) parts.torso.pivot = computePivot(parts.torso.el, "bottom");
  if (parts.leftArm) parts.leftArm.pivot = computePivot(parts.leftArm.el, "top");
  if (parts.rightArm) parts.rightArm.pivot = computePivot(parts.rightArm.el, "top");
  if (parts.leftLeg) parts.leftLeg.pivot = computePivot(parts.leftLeg.el, "top");
  if (parts.rightLeg) parts.rightLeg.pivot = computePivot(parts.rightLeg.el, "top");
  return { wrap, inner, action, flip, idx, parts };
});

// Prepare props
const propItems = Array.from(document.querySelectorAll(".entity-prop")).map((wrap, idx) => {
  return {
    wrap,
    inner: wrap.querySelector(".entity-prop-inner"),
    anim: wrap.dataset.anim || "pop_in",
    baseRot: parseFloat(wrap.dataset.rot || "0"),
    idx
  };
});

// Group word timings into crisp readable chunks (max 4 words or 24 chars)
const chunks = [];
(function buildChunks() {
  const words = DATA.words || [];
  let cur = [];
  let charCount = 0;
  for (const w of words) {
    const clean = String(w.word || "").trim();
    if (!clean) continue;
    if (cur.length >= 4 || (cur.length > 0 && charCount + clean.length + 1 > 24)) {
      chunks.push({
        words: cur,
        start: cur[0].start,
        end: cur[cur.length - 1].end
      });
      cur = [];
      charCount = 0;
    }
    cur.push({ word: clean, start: Number(w.start), end: Number(w.end) });
    charCount += clean.length + 1;
  }
  if (cur.length > 0) {
    chunks.push({
      words: cur,
      start: cur[0].start,
      end: cur[cur.length - 1].end
    });
  }
})();

let activeChunkIndex = -1;
let wordSpans = [];

function updateSubtitles(t) {
  if (chunks.length === 0) {
    subsEl.innerHTML = "";
    return;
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
    if (activeChunkIndex !== -1) {
      subsEl.innerHTML = "";
      activeChunkIndex = -1;
      wordSpans = [];
    }
    return;
  }
  const chunk = chunks[foundIdx];
  if (foundIdx !== activeChunkIndex) {
    activeChunkIndex = foundIdx;
    subsEl.innerHTML = "";
    wordSpans = chunk.words.map((w) => {
      const span = document.createElement("span");
      span.className = "sub-word";
      span.textContent = w.word;
      subsEl.appendChild(span);
      return span;
    });
  }
  const age = clamp((t - chunk.start) / 0.14, 0, 1);
  const popScale = lerp(0.84, 1.0, easeOutBack(age));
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
      const pulse = 1.0 + Math.sin(wp * Math.PI) * 0.12;
      span.style.transform = `scale(${pulse.toFixed(3)}) translateY(-4px)`;
    } else if (isSpoken) {
      span.className = "sub-word spoken";
      span.style.transform = "scale(1)";
    } else {
      span.className = "sub-word";
      span.style.transform = "scale(0.96)";
    }
  });
  return speakingNow;
}

function updateCharacter(rig, t, speaking) {
  const { inner, action, flip, idx, parts } = rig;
  const enterT = clamp((t - idx * 0.09) / 0.38, 0, 1);
  const enterScale = lerp(0.72, 1.0, easeOutBack(enterT));
  const enterY = lerp(55, 0, easeOutCubic(enterT));
  const breath = Math.sin(t * 2.6 + idx * 1.3);

  let dx = 0;
  let dy = enterY;
  let bodyRot = 0;
  let sx = flip * enterScale;
  let sy = enterScale * (1 + breath * 0.015);

  let headRot = breath * 2.2;
  let lArmRot = 0;
  let rArmRot = 0;
  let lLegRot = 0;
  let rLegRot = 0;
  let mouthSy = speaking ? (0.45 + 0.75 * Math.abs(Math.sin(t * 18 + idx))) : 0.28;

  if (action === "hablar" || action === "explicar") {
    headRot = Math.sin(t * 5.2 + idx) * (speaking ? 4.5 : 1.5);
    rArmRot = -18 + Math.sin(t * 4.8) * (speaking ? 22 : 6);
    lArmRot = 10 + Math.cos(t * 3.2) * 8;
    bodyRot = Math.sin(t * 2.2) * 1.6;
  } else if (action === "caminar") {
    const ph = t * 5.8 + idx;
    lLegRot = Math.sin(ph) * 24;
    rLegRot = -Math.sin(ph) * 24;
    lArmRot = -Math.sin(ph) * 20;
    rArmRot = Math.sin(ph) * 20;
    dy += -Math.abs(Math.sin(ph)) * 18;
    dx += Math.sin(t * 1.1) * 18;
  } else if (action === "correr") {
    const ph = t * 11.5 + idx;
    lLegRot = Math.sin(ph) * 38;
    rLegRot = -Math.sin(ph) * 38;
    lArmRot = -Math.sin(ph) * 34;
    rArmRot = Math.sin(ph) * 34;
    dy += -Math.abs(Math.sin(ph)) * 30;
    bodyRot = 7;
    dx += (easeInOutQuad(clamp(t / Math.max(0.5, DATA.duration), 0, 1)) - 0.5) * 44;
  } else if (action === "celebrar" || action === "saltar") {
    const hop = Math.abs(Math.sin(t * 6.4 + idx));
    dy += -hop * 52;
    rArmRot = -132 + Math.sin(t * 10) * 14;
    lArmRot = 132 - Math.sin(t * 10) * 14;
    lLegRot = -hop * 12;
    rLegRot = hop * 12;
    headRot = Math.sin(t * 6) * 5;
  } else if (action === "patear") {
    const cycle = (t * 1.35) % 1.0;
    if (cycle < 0.35) {
      rLegRot = lerp(0, 32, cycle / 0.35);
      bodyRot = lerp(0, -6, cycle / 0.35);
    } else if (cycle < 0.55) {
      rLegRot = lerp(32, -58, easeOutCubic((cycle - 0.35) / 0.2));
      bodyRot = lerp(-6, 9, (cycle - 0.35) / 0.2);
    } else {
      rLegRot = lerp(-58, 0, easeInOutQuad((cycle - 0.55) / 0.45));
      bodyRot = lerp(9, 0, (cycle - 0.55) / 0.45);
    }
    lArmRot = 24 + Math.sin(t * 4) * 8;
    rArmRot = -16;
  } else if (action === "senalar") {
    rArmRot = -78 + Math.sin(t * 5.0) * 7;
    lArmRot = 14;
    headRot = -4 + Math.sin(t * 3.0) * 2.5;
  } else if (action === "pensar") {
    rArmRot = -112 + Math.sin(t * 2.0) * 4;
    headRot = 7 + Math.sin(t * 1.8) * 2.2;
    bodyRot = -2;
  } else if (action === "triste") {
    headRot = 14 + Math.sin(t * 1.5) * 2;
    bodyRot = -2;
    dy += 8;
    lArmRot = 4;
    rArmRot = -4;
    sy *= 0.96;
  } else if (action === "sorpresa") {
    const p = clamp(t / 0.35, 0, 1);
    dy += -Math.sin(p * Math.PI) * 32;
    lArmRot = 88 + Math.sin(t * 8) * 6;
    rArmRot = -88 - Math.sin(t * 8) * 6;
    headRot = Math.sin(t * 7) * 3;
    mouthSy = 1.25;
  } else if (action === "heroico") {
    sy *= 1.03;
    lArmRot = 36 + Math.sin(t * 2.2) * 3;
    rArmRot = -36 - Math.sin(t * 2.2) * 3;
    headRot = -4;
    dy += Math.sin(t * 2.2) * 6;
  } else {
    lArmRot = Math.sin(t * 2.1 + idx) * 4;
    rArmRot = -Math.sin(t * 2.1 + idx) * 4;
  }

  inner.style.opacity = clamp(enterT * 1.6, 0, 1).toFixed(3);
  inner.style.transform = `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px) rotate(${bodyRot.toFixed(2)}deg) scale(${sx.toFixed(3)}, ${sy.toFixed(3)})`;

  setSvgRot(parts.head, headRot);
  setSvgRot(parts.leftArm, lArmRot);
  setSvgRot(parts.rightArm, rArmRot);
  setSvgRot(parts.leftLeg, lLegRot);
  setSvgRot(parts.rightLeg, rLegRot);
  setSvgRot(parts.mouth, 0, 0, 0, 1, clamp(mouthSy, 0.25, 1.35));
}

function updateProp(item, t) {
  const { inner, anim, baseRot, idx } = item;
  const delay = 0.08 + idx * 0.12;
  const local = Math.max(0, t - delay);
  const p = clamp(local / 0.45, 0, 1);

  let dx = 0;
  let dy = 0;
  let rot = baseRot;
  let scale = 1.0;
  let opacity = 1.0;

  if (anim === "pop_in") {
    scale = lerp(0.05, 1.0, easeOutBack(p));
    opacity = clamp(p * 2.2, 0, 1);
    dy = Math.sin(t * 3.0 + idx) * 8;
  } else if (anim === "flotar") {
    scale = lerp(0.6, 1.0, easeOutCubic(p));
    opacity = clamp(p * 2, 0, 1);
    dy = Math.sin(t * 2.8 + idx * 1.4) * 20;
    rot = baseRot + Math.sin(t * 1.7 + idx) * 5;
  } else if (anim === "girar") {
    scale = lerp(0.5, 1.0, easeOutBack(p));
    opacity = clamp(p * 2, 0, 1);
    rot = baseRot + t * 145;
  } else if (anim === "rebotar") {
    scale = lerp(0.65, 1.0, easeOutCubic(p));
    opacity = clamp(p * 2, 0, 1);
    dy = -Math.abs(Math.sin(t * 5.2 + idx)) * 68;
    rot = baseRot + Math.sin(t * 5.2 + idx) * 14;
  } else if (anim === "pulsar") {
    opacity = clamp(p * 2, 0, 1);
    scale = 1.0 + Math.sin(t * 6.0 + idx) * 0.11;
  } else if (anim === "sacudir") {
    opacity = clamp(p * 2, 0, 1);
    dx = Math.sin(t * 32 + idx) * 10;
    rot = baseRot + Math.cos(t * 28 + idx) * 8;
  } else if (anim === "entrar_izq") {
    const e = easeOutCubic(p);
    dx = lerp(-420, 0, e);
    opacity = clamp(p * 2, 0, 1);
    dy = Math.sin(t * 2.5 + idx) * 6;
  } else if (anim === "entrar_der") {
    const e = easeOutCubic(p);
    dx = lerp(420, 0, e);
    opacity = clamp(p * 2, 0, 1);
    dy = Math.sin(t * 2.5 + idx) * 6;
  } else if (anim === "subir") {
    const e = easeOutBack(p);
    dy = lerp(260, 0, e) + Math.sin(t * 2.6 + idx) * 8;
    opacity = clamp(p * 2, 0, 1);
  } else if (anim === "caer") {
    const e = easeOutBounce(clamp(local / 0.72, 0, 1));
    dy = lerp(-360, 0, e);
    opacity = clamp(local / 0.16, 0, 1);
  } else if (anim === "lanzar_arco") {
    const cycle = (local % 2.4) / 2.4;
    dx = lerp(-180, 220, cycle);
    dy = -Math.sin(cycle * Math.PI) * 240;
    rot = baseRot + cycle * 720;
    opacity = Math.sin(clamp(cycle, 0.02, 0.98) * Math.PI) > 0.15 ? 1 : 0.35;
  } else {
    opacity = clamp(p * 2.2, 0, 1);
  }

  inner.style.opacity = opacity.toFixed(3);
  inner.style.transform = `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px) rotate(${rot.toFixed(2)}deg) scale(${scale.toFixed(3)})`;
}

window.__renderAt = function(t) {
  const dur = Math.max(0.1, DATA.duration);
  const progress = clamp(t / dur, 0, 1);

  // Camera zoom, pan & decaying shake
  const cam = DATA.camera || {};
  const zoom = lerp(cam.zoom_inicio ?? 1.0, cam.zoom_fin ?? 1.08, easeInOutQuad(progress));
  const panX = lerp(cam.pan_x_inicio ?? 0, cam.pan_x_fin ?? 0, easeInOutQuad(progress));
  const panY = lerp(cam.pan_y_inicio ?? 0, cam.pan_y_fin ?? 0, easeInOutQuad(progress));
  const shakeAmp = Number(cam.sacudida || 0);
  const shakeDecay = shakeAmp > 0 ? Math.exp(-t * 2.2) : 0;
  const sx = shakeDecay * shakeAmp * Math.sin(t * 44);
  const sy = shakeDecay * shakeAmp * Math.cos(t * 37);

  cameraEl.style.transform = `translate(${(panX + sx).toFixed(2)}px, ${(panY + sy).toFixed(2)}px) scale(${zoom.toFixed(4)})`;

  // 2.5D background parallax layers
  if (bgLayers.far) bgLayers.far.setAttribute("transform", `translate(${(-panX * 0.18).toFixed(2)} ${(-panY * 0.12).toFixed(2)})`);
  if (bgLayers.mid) bgLayers.mid.setAttribute("transform", `translate(${(-panX * 0.42).toFixed(2)} ${(-panY * 0.25).toFixed(2)})`);
  if (bgLayers.fg) bgLayers.fg.setAttribute("transform", `translate(${(panX * 0.35).toFixed(2)} ${(panY * 0.2).toFixed(2)})`);

  // Callout pop-in
  if (calloutEl) {
    const cp = clamp(t / 0.32, 0, 1);
    const cScale = lerp(0.75, 1.0, easeOutBack(cp));
    calloutEl.style.opacity = clamp(cp * 2, 0, 1).toFixed(3);
    calloutEl.style.transform = `scale(${cScale.toFixed(3)})`;
  }

  // Subtitles & lip/head sync flag
  const speaking = updateSubtitles(t);

  // Characters & props
  for (const rig of charRigs) updateCharacter(rig, t, speaking);
  for (const item of propItems) updateProp(item, t);

  // Global video progress bar
  const totalDur = Math.max(0.1, DATA.totalDuration || dur);
  const globalP = clamp(((DATA.elapsedBefore || 0) + t) / totalDur, 0, 1);
  progressEl.style.width = `${(globalP * 100).toFixed(2)}%`;

  // Transitions
  const trans = DATA.transicion || "fade";
  if (trans === "flash" && t < 0.22) {
    transEl.style.background = "#FFFFFF";
    transEl.style.opacity = (1 - t / 0.22).toFixed(3);
  } else if (trans === "fade" && t < 0.26) {
    transEl.style.background = "#05070B";
    transEl.style.opacity = (1 - t / 0.26).toFixed(3);
  } else if (trans === "zoom" && t < 0.22) {
    transEl.style.background = "#05070B";
    transEl.style.opacity = ((1 - t / 0.22) * 0.5).toFixed(3);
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
    width: int = 1080,
    height: int = 1920,
) -> str:
    paleta = plan.get("paleta") or {}
    bg_dark = str(paleta.get("fondo_oscuro") or "#0E1629")
    bg_light = str(paleta.get("fondo_claro") or "#1E325C")
    primary = str(paleta.get("primario") or "#2563EB")
    secondary = str(paleta.get("secundario") or "#10B981")
    accent = str(paleta.get("acento") or "#FACC15")
    text_color = str(paleta.get("texto") or "#FFFFFF")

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

    # Dynamic characters positioned by feet anchor (x%, y%)
    for ch in scene.get("personajes_en_escena") or []:
        cid = str(ch.get("id") or "")
        svg = (assets_svg.get("personajes") or {}).get(cid, "")
        if not svg:
            continue
        x = max(10.0, min(90.0, float(ch.get("x", 50))))
        y = max(56.0, min(86.0, float(ch.get("y", 78))))
        scale = max(0.35, min(2.0, float(ch.get("escala", 1.0))))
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

    # Dynamic props positioned by center anchor (x%, y%)
    for obj in scene.get("objetos_en_escena") or []:
        oid = str(obj.get("id") or "")
        svg = (assets_svg.get("objetos") or {}).get(oid, "")
        if not svg:
            continue
        x = max(8.0, min(92.0, float(obj.get("x", 50))))
        y = max(18.0, min(82.0, float(obj.get("y", 48))))
        scale = max(0.25, min(2.6, float(obj.get("escala", 1.0))))
        rot = float(obj.get("rotacion", 0))
        anim = html.escape(str(obj.get("animacion") or "pop_in"))
        z_idx = _z_index_for_layer(obj.get("z_capa", "medio"), is_prop=True)
        size = int(round(250 * scale))
        etiqueta = str(obj.get("etiqueta") or "").strip()
        label_html = f'<div class="prop-label">{html.escape(etiqueta)}</div>' if etiqueta else ""

        entities_parts.append(
            f'<div class="entity-prop" data-anim="{anim}" data-rot="{rot:.2f}" '
            f'style="left:{x:.2f}%; top:{y:.2f}%; width:{size}px; height:{size}px; '
            f'transform:translate(-50%, -50%); z-index:{z_idx};">'
            f'<div class="entity-prop-inner">{svg}{label_html}</div>'
            f'</div>'
        )

    texto_clave = str(scene.get("texto_clave") or "").strip()
    callout_html = f'<div id="callout">{html.escape(texto_clave)}</div>' if texto_clave else ""

    scene_payload = {
        "duration": round(float(scene_duration), 4),
        "totalDuration": round(float(total_duration), 4),
        "elapsedBefore": round(float(elapsed_before), 4),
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
        .replace("__TEXT_COLOR__", html.escape(text_color))
        .replace("__BG_SVG__", bg_svg)
        .replace("__ENTITIES_HTML__", "\n".join(entities_parts))
        .replace("__CALLOUT_HTML__", callout_html)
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
    """Renderiza una escena frame a frame usando un reloj determinista hacia FFmpeg."""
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
        raise RuntimeError(f"FFmpeg fallo al renderizar {out_mp4.name} (code={ret}): {stderr_out[-1200:]}")
    return num_frames
