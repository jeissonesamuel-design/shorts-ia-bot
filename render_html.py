"""Renderizador 2.5D cinematográfico estilo 3D low-poly crepuscular (@pingucuriosso).

Combina:
- Imagen 3D generada por IA a pantalla completa (9:16) con cámara Ken Burns suave (easing cúbico).
- Capa de paralaje con neblina/resplandor crepuscular en movimiento.
- Partículas deterministas en HTML5 Canvas (estrellas, luciérnagas, nieve, brasas, polvo, burbujas).
- Icono vectorial limpio gratis (Iconify) en burbuja de cristal flotante en el centro.
- Subtítulos blancos minimalistas y limpios (estilo @pingucuriosso, zona segura superior o inferior).
- Transiciones suaves con 0ms de desincronización de audio.
"""

from __future__ import annotations

import html
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List


def _js_safe(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def _ambient_css(ambiente: str) -> Dict[str, str]:
    amb = (ambiente or "crepusculo").strip().lower()
    configs = {
        "crepusculo": {
            "tint": "linear-gradient(180deg, rgba(16,10,42,0.44) 0%, rgba(76,34,92,0.08) 38%, rgba(235,126,68,0.14) 68%, rgba(10,12,24,0.34) 100%)",
            "glow": "radial-gradient(ellipse 85% 42% at 50% 62%, rgba(255,152,86,0.22) 0%, rgba(124,58,148,0.08) 52%, transparent 80%)",
            "fog": "rgba(232,160,132,0.14)",
        },
        "noche": {
            "tint": "linear-gradient(180deg, rgba(6,10,28,0.50) 0%, rgba(14,24,56,0.10) 42%, rgba(30,52,96,0.10) 70%, rgba(4,8,20,0.42) 100%)",
            "glow": "radial-gradient(ellipse 75% 40% at 50% 35%, rgba(148,197,255,0.16) 0%, transparent 72%)",
            "fog": "rgba(148,182,226,0.12)",
        },
        "atardecer": {
            "tint": "linear-gradient(180deg, rgba(42,14,42,0.38) 0%, rgba(164,58,64,0.10) 45%, rgba(252,158,66,0.16) 72%, rgba(16,10,22,0.34) 100%)",
            "glow": "radial-gradient(ellipse 90% 45% at 50% 58%, rgba(255,180,82,0.26) 0%, transparent 75%)",
            "fog": "rgba(255,178,118,0.16)",
        },
        "misterio": {
            "tint": "linear-gradient(180deg, rgba(14,8,34,0.52) 0%, rgba(56,28,92,0.12) 45%, rgba(112,56,148,0.14) 72%, rgba(8,6,20,0.46) 100%)",
            "glow": "radial-gradient(ellipse 80% 42% at 50% 52%, rgba(186,132,255,0.20) 0%, transparent 75%)",
            "fog": "rgba(176,142,218,0.14)",
        },
        "bosque": {
            "tint": "linear-gradient(180deg, rgba(10,22,30,0.42) 0%, rgba(24,52,44,0.08) 45%, rgba(186,146,88,0.10) 72%, rgba(8,18,16,0.38) 100%)",
            "glow": "radial-gradient(ellipse 80% 38% at 50% 48%, rgba(252,216,142,0.15) 0%, transparent 72%)",
            "fog": "rgba(196,220,192,0.12)",
        },
        "oceano": {
            "tint": "linear-gradient(180deg, rgba(6,18,40,0.48) 0%, rgba(14,62,98,0.12) 45%, rgba(44,162,192,0.12) 72%, rgba(4,16,32,0.44) 100%)",
            "glow": "radial-gradient(ellipse 85% 45% at 50% 42%, rgba(92,226,255,0.18) 0%, transparent 74%)",
            "fog": "rgba(128,216,238,0.12)",
        },
        "fuego": {
            "tint": "linear-gradient(180deg, rgba(24,6,14,0.46) 0%, rgba(108,26,18,0.10) 45%, rgba(248,108,34,0.16) 72%, rgba(18,6,8,0.42) 100%)",
            "glow": "radial-gradient(ellipse 90% 42% at 50% 68%, rgba(255,142,48,0.28) 0%, transparent 75%)",
            "fog": "rgba(255,148,92,0.12)",
        },
        "nieve": {
            "tint": "linear-gradient(180deg, rgba(16,24,52,0.42) 0%, rgba(62,84,132,0.08) 45%, rgba(212,198,226,0.10) 74%, rgba(16,24,42,0.28) 100%)",
            "glow": "radial-gradient(ellipse 85% 40% at 50% 42%, rgba(226,214,255,0.18) 0%, transparent 72%)",
            "fog": "rgba(232,240,255,0.16)",
        },
    }
    return configs.get(amb, configs["crepusculo"])


def _group_words_into_chunks(word_timings: List[Dict[str, Any]], max_words: int = 4) -> List[List[Dict[str, Any]]]:
    cleaned: List[Dict[str, Any]] = []
    for item in word_timings or []:
        w = str(item.get("word", "")).strip()
        if not w:
            continue
        cleaned.append(
            {
                "word": w,
                "start": float(item.get("start", 0.0)),
                "end": float(item.get("end", 0.0)),
            }
        )
    if not cleaned:
        return []
    chunks: List[List[Dict[str, Any]]] = []
    cur: List[Dict[str, Any]] = []
    for w in cleaned:
        cur.append(w)
        ends_pause = w["word"][-1:] in (".", "!", "?", ":", ";", ",")
        char_len = sum(len(x["word"]) for x in cur) + len(cur)
        if len(cur) >= max_words or char_len >= 26 or (ends_pause and len(cur) >= 2):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


def build_scene_html(
    scene: Dict[str, Any],
    plan: Dict[str, Any],
    image_path: Path,
    word_timings: List[Dict[str, Any]],
    scene_duration: float,
    total_duration: float,
    elapsed_before: float,
    scene_index: int = 1,
    scene_count: int = 1,
    width: int = 1080,
    height: int = 1920,
    subtitle_position: str = "top",
    icon_svg: str = "",
) -> str:
    img_uri = image_path.resolve().as_uri()
    ambiente = str(scene.get("ambiente") or "crepusculo").strip().lower()
    amb_css = _ambient_css(ambiente)
    cam_move = str(scene.get("movimiento_camara") or "zoom_in").strip().lower()
    particles = str(scene.get("particulas") or "estrellas").strip().lower()
    transicion = str(scene.get("transicion") or "crossfade").strip().lower()
    dato_superior = html.escape(str(scene.get("dato_superior") or "").strip()[:26])

    sub_pos = "bottom" if (subtitle_position or "top").strip().lower() == "bottom" else "top"
    sub_pos_css = "top: 170px;" if sub_pos == "top" else "bottom: 245px;"
    badge_pos_css = "top: 96px;" if sub_pos == "top" else "top: 118px;"
    vignette_css = (
        "linear-gradient(180deg, rgba(6,5,18,0.56) 0%, rgba(6,5,18,0.18) 26%, transparent 48%, rgba(6,5,18,0.34) 100%)"
        if sub_pos == "top"
        else "linear-gradient(180deg, rgba(6,5,18,0.28) 0%, transparent 40%, rgba(6,5,18,0.58) 100%)"
    )

    dato_html = f'<div class="meta-pill">{dato_superior}</div>' if dato_superior else ""
    icon_block = (
        f'<div id="scene-icon"><div id="scene-icon-inner">{icon_svg}</div></div>'
        if icon_svg and "<svg" in icon_svg
        else ""
    )

    chunks = _group_words_into_chunks(word_timings, max_words=4)
    progress_start = (elapsed_before / max(0.01, total_duration)) * 100.0
    progress_end = ((elapsed_before + scene_duration) / max(0.01, total_duration)) * 100.0

    is_first = scene_index == 1
    is_last = scene_index == scene_count

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width={width}, height={height}, initial-scale=1.0" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    background: #070614;
    font-family: "Noto Sans", "Liberation Sans", "Inter", system-ui, -apple-system, sans-serif;
    color: #FFFFFF;
    -webkit-font-smoothing: antialiased;
  }}

  #viewport {{
    position: absolute;
    inset: 0;
    overflow: hidden;
  }}

  /* Imagen 3D IA con overscan para evitar bordes durante cámara Ken Burns */
  #bg-img-wrap {{
    position: absolute;
    inset: -7%;
    width: 114%;
    height: 114%;
    transform-origin: 50% 50%;
    will-change: transform;
  }}
  #bg-img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: 50% 50%;
    display: block;
    filter: saturate(1.06) contrast(1.04);
  }}

  /* Capas atmosféricas crepusculares */
  #ambient-tint {{
    position: absolute;
    inset: 0;
    background: {amb_css["tint"]};
    pointer-events: none;
    z-index: 4;
  }}
  #ambient-glow {{
    position: absolute;
    inset: 0;
    background: {amb_css["glow"]};
    mix-blend-mode: screen;
    pointer-events: none;
    z-index: 5;
  }}

  /* Neblina de paralaje */
  #parallax-fog {{
    position: absolute;
    left: -25%;
    right: -25%;
    bottom: -4%;
    height: 44%;
    background:
      radial-gradient(ellipse 46% 52% at 22% 70%, {amb_css["fog"]} 0%, transparent 72%),
      radial-gradient(ellipse 52% 48% at 76% 62%, {amb_css["fog"]} 0%, transparent 72%);
    filter: blur(26px);
    pointer-events: none;
    z-index: 6;
    will-change: transform, opacity;
  }}

  /* Partículas deterministas 2.5D */
  #particles-canvas {{
    position: absolute;
    inset: 0;
    width: {width}px;
    height: {height}px;
    pointer-events: none;
    z-index: 8;
  }}

  /* Icono vectorial limpio (Iconify) flotante en zona segura central */
  #scene-icon {{
    position: absolute;
    left: 50%;
    top: 52%;
    width: 280px;
    height: 280px;
    margin-left: -140px;
    margin-top: -140px;
    border-radius: 50%;
    background: radial-gradient(circle at 30% 28%, rgba(255,255,255,0.18), rgba(12,10,28,0.34));
    border: 2px solid rgba(255,255,255,0.22);
    backdrop-filter: blur(10px);
    box-shadow:
      0 24px 60px rgba(0, 0, 0, 0.42),
      0 0 42px rgba(255, 224, 180, 0.14);
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 16;
    pointer-events: none;
    will-change: transform, opacity;
  }}
  #scene-icon-inner {{
    width: 156px;
    height: 156px;
    display: flex;
    align-items: center;
    justify-content: center;
    filter: drop-shadow(0 8px 20px rgba(0,0,0,0.5));
  }}
  #scene-icon-inner svg {{
    width: 100%;
    height: 100%;
    display: block;
  }}

  /* Viñeta sutil para contraste de subtítulos blancos */
  #readability-vignette {{
    position: absolute;
    inset: 0;
    background: {vignette_css};
    pointer-events: none;
    z-index: 12;
  }}

  /* Badge minimalista superior opcional */
  .meta-pill {{
    position: absolute;
    {badge_pos_css}
    left: 50%;
    transform: translateX(-50%);
    z-index: 30;
    padding: 8px 22px;
    border-radius: 999px;
    background: rgba(12, 10, 28, 0.42);
    border: 1.5px solid rgba(255, 255, 255, 0.24);
    backdrop-filter: blur(8px);
    font-size: 24px;
    font-weight: 700;
    letter-spacing: 2.2px;
    text-transform: uppercase;
    color: rgba(255, 255, 255, 0.90);
    text-shadow: 0 2px 10px rgba(0, 0, 0, 0.45);
    white-space: nowrap;
  }}

  /* Subtítulos blancos minimalistas estilo @pingucuriosso */
  #subtitle-wrap {{
    position: absolute;
    left: 72px;
    right: 72px;
    {sub_pos_css}
    z-index: 40;
    display: flex;
    justify-content: center;
    align-items: center;
    min-height: 180px;
    pointer-events: none;
  }}
  #subtitle-box {{
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    align-items: baseline;
    column-gap: 18px;
    row-gap: 10px;
    max-width: 920px;
    text-align: center;
    will-change: transform, opacity;
  }}
  .sub-word {{
    display: inline-block;
    font-size: 62px;
    font-weight: 700;
    line-height: 1.22;
    letter-spacing: -0.4px;
    color: rgba(255, 255, 255, 0.68);
    text-shadow:
      0 4px 18px rgba(0, 0, 0, 0.68),
      0 2px 6px rgba(0, 0, 0, 0.85);
    transform-origin: 50% 60%;
  }}
  .sub-word.active {{
    color: #FFFFFF;
    font-weight: 800;
    transform: translateY(-2px) scale(1.045);
    text-shadow:
      0 4px 24px rgba(0, 0, 0, 0.78),
      0 0 18px rgba(255, 232, 198, 0.32);
  }}
  .sub-word.past {{
    color: rgba(255, 255, 255, 0.94);
  }}

  /* Barra de progreso ultra sutil inferior */
  #progress-track {{
    position: absolute;
    left: 64px;
    right: 64px;
    bottom: 58px;
    height: 5px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.16);
    z-index: 50;
    overflow: hidden;
  }}
  #progress-fill {{
    height: 100%;
    width: {progress_start:.2f}%;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.82);
  }}

  /* Capa de transición suave entre escenas */
  #transition-fx {{
    position: absolute;
    inset: 0;
    z-index: 60;
    pointer-events: none;
    background: #070614;
    opacity: 0;
  }}
</style>
</head>
<body>
  <div id="viewport">
    <div id="bg-img-wrap">
      <img id="bg-img" src="{img_uri}" alt="" />
    </div>
    <div id="ambient-tint"></div>
    <div id="ambient-glow"></div>
    <div id="parallax-fog"></div>
    <canvas id="particles-canvas" width="{width}" height="{height}"></canvas>
    <div id="readability-vignette"></div>
    {icon_block}
    {dato_html}
    <div id="subtitle-wrap">
      <div id="subtitle-box"></div>
    </div>
    <div id="progress-track">
      <div id="progress-fill"></div>
    </div>
    <div id="transition-fx"></div>
  </div>

<script>
(() => {{
  const W = {int(width)};
  const H = {int(height)};
  const DURATION = {float(scene_duration):.6f};
  const CAM_MOVE = {_js_safe(cam_move)};
  const PARTICLES = {_js_safe(particles)};
  const TRANSITION = {_js_safe(transicion)};
  const CHUNKS = {_js_safe(chunks)};
  const PROG_START = {progress_start:.4f};
  const PROG_END = {progress_end:.4f};
  const SCENE_SEED = {int(scene_index) * 131 + 17};
  const IS_FIRST = {"true" if is_first else "false"};
  const IS_LAST = {"true" if is_last else "false"};

  const bgWrap = document.getElementById("bg-img-wrap");
  const glowEl = document.getElementById("ambient-glow");
  const fogEl = document.getElementById("parallax-fog");
  const iconEl = document.getElementById("scene-icon");
  const subBox = document.getElementById("subtitle-box");
  const progFill = document.getElementById("progress-fill");
  const transFx = document.getElementById("transition-fx");
  const canvas = document.getElementById("particles-canvas");
  const ctx = canvas.getContext("2d");

  function makeRng(seed) {{
    let a = seed >>> 0;
    return () => {{
      a |= 0;
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    }};
  }}

  const rng = makeRng(SCENE_SEED);
  const particleItems = [];
  const countMap = {{
    estrellas: 68,
    luciernagas: 36,
    nieve: 84,
    brasas: 48,
    polvo: 56,
    burbujas: 38,
    ninguna: 0,
  }};
  const pCount = countMap[PARTICLES] !== undefined ? countMap[PARTICLES] : 52;
  for (let i = 0; i < pCount; i++) {{
    particleItems.push({{
      x: rng() * W,
      y: rng() * H,
      size: rng(),
      speed: 0.4 + rng() * 1.15,
      phase: rng() * Math.PI * 2,
      drift: (rng() - 0.5) * 34,
      depth: 0.35 + rng() * 0.85,
    }});
  }}

  function easeInOutSine(x) {{
    const u = Math.max(0, Math.min(1, x));
    return -(Math.cos(Math.PI * u) - 1) / 2;
  }}

  function easeOutCubic(x) {{
    const u = Math.max(0, Math.min(1, x));
    return 1 - Math.pow(1 - u, 3);
  }}

  function easeOutBack(x) {{
    const c1 = 1.70158;
    const c3 = c1 + 1;
    const u = Math.max(0, Math.min(1, x));
    return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
  }}

  function lerp(a, b, p) {{
    return a + (b - a) * p;
  }}

  function drawParticles(t) {{
    ctx.clearRect(0, 0, W, H);
    if (!particleItems.length) return;

    if (PARTICLES === "estrellas") {{
      for (const p of particleItems) {{
        const y = p.y * 0.58;
        const twinkle = 0.28 + 0.72 * Math.pow(0.5 + 0.5 * Math.sin(t * (1.2 + p.speed * 1.4) + p.phase), 2);
        const r = 1.2 + p.size * 2.8;
        ctx.beginPath();
        ctx.arc(p.x, y, r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(255, 248, 232, ${{(twinkle * 0.88).toFixed(3)}})`;
        ctx.fill();
        if (p.size > 0.78) {{
          const g = ctx.createRadialGradient(p.x, y, 0, p.x, y, r * 4.5);
          g.addColorStop(0, `rgba(255, 236, 198, ${{(twinkle * 0.35).toFixed(3)}})`);
          g.addColorStop(1, "rgba(255, 236, 198, 0)");
          ctx.fillStyle = g;
          ctx.beginPath();
          ctx.arc(p.x, y, r * 4.5, 0, Math.PI * 2);
          ctx.fill();
        }}
      }}
      const meteorStart = 1.4 + (SCENE_SEED % 3) * 0.6;
      const mt = t - meteorStart;
      if (mt > 0 && mt < 0.95) {{
        const u = mt / 0.95;
        const mx = lerp(W * 0.14, W * 0.82, u);
        const my = lerp(H * 0.12, H * 0.32, u);
        const op = Math.sin(u * Math.PI) * 0.78;
        const grad = ctx.createLinearGradient(mx - 120, my - 34, mx, my);
        grad.addColorStop(0, "rgba(255,250,235,0)");
        grad.addColorStop(1, `rgba(255,250,235,${{op.toFixed(3)}})`);
        ctx.strokeStyle = grad;
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(mx - 120, my - 34);
        ctx.lineTo(mx, my);
        ctx.stroke();
      }}
      return;
    }}

    if (PARTICLES === "luciernagas") {{
      for (const p of particleItems) {{
        const x = (p.x + Math.sin(t * 0.65 * p.speed + p.phase) * 42 + W) % W;
        const y = ((p.y * 0.75 + H * 0.25) - t * 18 * p.speed + Math.cos(t * 0.8 + p.phase) * 24 + H * 4) % H;
        const pulse = 0.25 + 0.75 * Math.pow(0.5 + 0.5 * Math.sin(t * 2.1 * p.speed + p.phase), 2);
        const r = 4 + p.size * 10 * p.depth;
        const g = ctx.createRadialGradient(x, y, 0, x, y, r * 2.4);
        g.addColorStop(0, `rgba(255, 240, 168, ${{(pulse * 0.92).toFixed(3)}})`);
        g.addColorStop(0.35, `rgba(255, 198, 92, ${{(pulse * 0.44).toFixed(3)}})`);
        g.addColorStop(1, "rgba(255, 180, 64, 0)");
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.arc(x, y, r * 2.4, 0, Math.PI * 2);
        ctx.fill();
      }}
      return;
    }}

    if (PARTICLES === "nieve") {{
      for (const p of particleItems) {{
        const fall = t * (48 + p.depth * 92) * p.speed;
        const x = (p.x + Math.sin(t * 0.9 + p.phase) * (20 + p.depth * 24) + W * 4) % W;
        const y = (p.y + fall) % H;
        const r = 2 + p.size * 5.2 * p.depth;
        const alpha = 0.24 + p.depth * 0.48;
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(244, 248, 255, ${{alpha.toFixed(3)}})`;
        ctx.fill();
      }}
      return;
    }}

    if (PARTICLES === "brasas") {{
      for (const p of particleItems) {{
        const rise = t * (70 + p.depth * 115) * p.speed;
        const x = (p.x + Math.sin(t * 1.4 + p.phase) * 32 + W * 4) % W;
        const y = (H - ((p.y + rise) % H));
        const flicker = 0.4 + 0.6 * Math.abs(Math.sin(t * 5.0 + p.phase));
        const r = 2.5 + p.size * 5.5 * p.depth;
        const g = ctx.createRadialGradient(x, y, 0, x, y, r * 2.5);
        g.addColorStop(0, `rgba(255, 224, 130, ${{(flicker * 0.92).toFixed(3)}})`);
        g.addColorStop(0.45, `rgba(255, 108, 36, ${{(flicker * 0.52).toFixed(3)}})`);
        g.addColorStop(1, "rgba(255, 72, 16, 0)");
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.arc(x, y, r * 2.5, 0, Math.PI * 2);
        ctx.fill();
      }}
      return;
    }}

    if (PARTICLES === "burbujas") {{
      for (const p of particleItems) {{
        const rise = t * (40 + p.depth * 70) * p.speed;
        const x = (p.x + Math.sin(t * 1.2 + p.phase) * 26 + W * 4) % W;
        const y = H - ((p.y + rise) % H);
        const r = 4 + p.size * 11 * p.depth;
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(186, 240, 255, ${{(0.22 + p.depth * 0.32).toFixed(3)}})`;
        ctx.lineWidth = 2;
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(x - r * 0.32, y - r * 0.32, r * 0.22, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(255, 255, 255, 0.42)";
        ctx.fill();
      }}
      return;
    }}

    for (const p of particleItems) {{
      const x = (p.x + Math.sin(t * 0.45 + p.phase) * 30 + t * p.drift * 0.25 + W * 4) % W;
      const y = (p.y - t * 14 * p.speed + Math.cos(t * 0.5 + p.phase) * 18 + H * 4) % H;
      const op = (0.18 + 0.38 * (0.5 + 0.5 * Math.sin(t * 1.4 + p.phase))) * p.depth;
      const r = 2.0 + p.size * 4.5 * p.depth;
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(255, 232, 192, ${{op.toFixed(3)}})`;
      ctx.fill();
    }}
  }}

  function applyCamera(t, p) {{
    const e = easeInOutSine(p);
    let sc = 1.03;
    let tx = 0;
    let ty = 0;
    let rot = 0;

    if (CAM_MOVE === "zoom_out") {{
      sc = lerp(1.14, 1.01, e);
      ty = lerp(-18, 12, e);
    }} else if (CAM_MOVE === "pan_izq") {{
      sc = lerp(1.07, 1.11, e);
      tx = lerp(34, -34, e);
      ty = Math.sin(p * Math.PI) * -10;
    }} else if (CAM_MOVE === "pan_der") {{
      sc = lerp(1.07, 1.11, e);
      tx = lerp(-34, 34, e);
      ty = Math.sin(p * Math.PI) * -10;
    }} else if (CAM_MOVE === "drift_up") {{
      sc = lerp(1.06, 1.12, e);
      ty = lerp(34, -30, e);
    }} else if (CAM_MOVE === "dolly_tilt") {{
      sc = lerp(1.02, 1.13, e);
      tx = lerp(-16, 16, e);
      rot = lerp(-0.9, 0.9, e);
    }} else {{
      sc = lerp(1.01, 1.13, e);
      ty = lerp(12, -16, e);
    }}

    if (TRANSITION === "zoom_blur" && t < 0.35) {{
      const k = 1 - easeOutCubic(t / 0.35);
      sc += k * 0.08;
    }}

    const breatheX = Math.sin(t * 0.65 + SCENE_SEED) * 4;
    const breatheY = Math.cos(t * 0.52 + SCENE_SEED) * 4;
    bgWrap.style.transform = `translate3d(${{(tx + breatheX).toFixed(2)}}px, ${{(ty + breatheY).toFixed(2)}}px, 0) scale(${{sc.toFixed(4)}}) rotate(${{rot.toFixed(3)}}deg)`;

    const fogX = lerp(-42, 42, e) + tx * 0.55;
    fogEl.style.transform = `translate3d(${{fogX.toFixed(2)}}px, 0, 0)`;
    glowEl.style.opacity = (0.78 + 0.22 * Math.sin(t * 1.1)).toFixed(3);
  }}

  function animateIcon(t) {{
    if (!iconEl) return;
    const enter = easeOutBack(Math.min(1, t / 0.42));
    const fadeIn = Math.min(1, t / 0.22);
    const fadeOut = t > DURATION - 0.32 ? Math.max(0, (DURATION - t) / 0.32) : 1;
    const floatY = Math.sin(t * 1.9 + SCENE_SEED) * 10;
    const sc = (0.65 + 0.35 * enter) * (1 + Math.sin(t * 1.4) * 0.025);
    iconEl.style.opacity = (fadeIn * fadeOut * 0.96).toFixed(3);
    iconEl.style.transform = `translate3d(0, ${{floatY.toFixed(2)}}px, 0) scale(${{sc.toFixed(3)}})`;
  }}

  let currentChunkIdx = -1;
  let currentWordEls = [];

  function renderSubtitles(t) {{
    if (!CHUNKS.length) {{
      subBox.style.opacity = "0";
      return;
    }}
    let chosen = -1;
    for (let i = 0; i < CHUNKS.length; i++) {{
      const ch = CHUNKS[i];
      const nextStart = i < CHUNKS.length - 1 ? CHUNKS[i + 1][0].start : DURATION + 10;
      if (t >= ch[0].start - 0.14 && t < nextStart - 0.04) {{
        chosen = i;
        break;
      }}
    }}
    if (chosen === -1) {{
      subBox.style.opacity = "0";
      return;
    }}

    const ch = CHUNKS[chosen];
    if (chosen !== currentChunkIdx) {{
      currentChunkIdx = chosen;
      subBox.innerHTML = "";
      currentWordEls = [];
      for (let j = 0; j < ch.length; j++) {{
        const sp = document.createElement("span");
        sp.className = "sub-word";
        sp.textContent = ch[j].word;
        subBox.appendChild(sp);
        if (j < ch.length - 1) {{
          subBox.appendChild(document.createTextNode(" "));
        }}
        currentWordEls.push(sp);
      }}
    }}

    const localT = Math.max(0, t - (ch[0].start - 0.14));
    const fadeIn = Math.min(1, localT / 0.18);
    const yOff = (1 - easeOutCubic(fadeIn)) * 12;
    subBox.style.opacity = fadeIn.toFixed(3);
    subBox.style.transform = `translate3d(0, ${{yOff.toFixed(2)}}px, 0)`;

    for (let j = 0; j < ch.length; j++) {{
      const w = ch[j];
      const el = currentWordEls[j];
      if (!el) continue;
      if (t >= w.start - 0.03 && t <= w.end + 0.06) {{
        el.className = "sub-word active";
      }} else if (t > w.end + 0.06) {{
        el.className = "sub-word past";
      }} else {{
        el.className = "sub-word";
      }}
    }}
  }}

  function applyTransition(t) {{
    const inDur = IS_FIRST ? 0.35 : 0.28;
    const outDur = IS_LAST ? 0.45 : 0.26;
    let op = 0;
    let bg = "#070614";

    if (t < inDur) {{
      const k = 1 - t / inDur;
      if (TRANSITION === "flash_soft" && !IS_FIRST) {{
        bg = "#FFEAD1";
        op = k * k * 0.58;
      }} else {{
        bg = "#070614";
        op = k * k * 0.92;
      }}
    }} else if (t > DURATION - outDur) {{
      const k = (t - (DURATION - outDur)) / outDur;
      bg = "#070614";
      op = Math.min(1, k * k * (IS_LAST ? 1.0 : 0.85));
    }}

    transFx.style.background = bg;
    transFx.style.opacity = op.toFixed(3);
  }}

  window.__setTime = function(tRaw) {{
    const t = Math.max(0, Math.min(DURATION, Number(tRaw) || 0));
    const p = DURATION > 0 ? t / DURATION : 0;

    applyCamera(t, p);
    drawParticles(t);
    animateIcon(t);
    renderSubtitles(t);
    applyTransition(t);
    progFill.style.width = `${{lerp(PROG_START, PROG_END, p).toFixed(2)}}%`;
  }};

  window.__setTime(0);
}})();
</script>
</body>
</html>"""


def render_scene_video(
    page: Any,
    html_path: Path,
    out_mp4: Path,
    duration: float,
    fps: int = 30,
    width: int = 1080,
    height: int = 1920,
    capture_format: str = "jpeg",
) -> None:
    fmt = "png" if (capture_format or "").strip().lower() == "png" else "jpeg"
    total_frames = max(1, int(round(float(duration) * int(fps))))

    page.goto(html_path.resolve().as_uri(), wait_until="load")
    page.evaluate(
        """() => Promise.all(
            Array.from(document.images).map(img => img.complete ? null : new Promise(res => { img.onload = img.onerror = res; }))
        ).then(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))))"""
    )

    codec_in = "png" if fmt == "png" else "mjpeg"
    ffmpeg_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "image2pipe",
        "-vcodec", codec_in,
        "-r", str(int(fps)),
        "-i", "-",
        "-an",
        "-vf", f"scale={int(width)}:{int(height)}:flags=lanczos",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-r", str(int(fps)),
        str(out_mp4),
    ]

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for i in range(total_frames):
            t = i / float(fps)
            page.evaluate("(t) => window.__setTime(t)", t)
            shot_kwargs: Dict[str, Any] = {"type": fmt}
            if fmt == "jpeg":
                shot_kwargs["quality"] = 88
            frame_bytes = page.screenshot(**shot_kwargs)
            proc.stdin.write(frame_bytes)
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg falló renderizando {out_mp4} (code={ret})")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
