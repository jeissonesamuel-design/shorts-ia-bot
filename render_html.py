import html
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(val)))


def _js_safe(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def _ambient_overlay_css(ambiente: str) -> str:
    amb = (ambiente or "interior").strip().lower()
    mapping = {
        "dia": "linear-gradient(180deg, rgba(255,255,255,0.06) 0%, rgba(15,23,42,0.08) 100%)",
        "noche": "linear-gradient(180deg, rgba(2,6,23,0.45) 0%, rgba(15,23,42,0.22) 100%)",
        "atardecer": "linear-gradient(180deg, rgba(249,115,22,0.22) 0%, rgba(15,23,42,0.26) 100%)",
        "interior": "linear-gradient(180deg, rgba(15,23,42,0.16) 0%, rgba(15,23,42,0.28) 100%)",
        "dramatico": "radial-gradient(circle at 50% 45%, rgba(0,0,0,0.05) 0%, rgba(2,6,23,0.58) 100%)",
        "neon": "radial-gradient(circle at 50% 40%, rgba(56,189,248,0.16) 0%, rgba(15,23,42,0.45) 100%)",
        "estadio": "radial-gradient(circle at 50% 25%, rgba(255,255,255,0.16) 0%, rgba(15,23,42,0.34) 100%)",
    }
    return mapping.get(amb, mapping["interior"])


def _group_words_into_chunks(word_timings: List[Dict[str, Any]], max_words: int = 5) -> List[List[Dict[str, Any]]]:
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
        ends_sentence = w["word"][-1:] in (".", "!", "?", ":")
        if len(cur) >= max_words or (ends_sentence and len(cur) >= 2):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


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
    bg_dark = paleta.get("fondo_oscuro") or "#0E1629"
    bg_light = paleta.get("fondo_claro") or "#1E3A5F"
    primario = paleta.get("primario") or "#38BDF8"
    secundario = paleta.get("secundario") or "#F97316"
    acento = paleta.get("acento") or "#FFD60A"

    esc_id = str(scene.get("escenario_id") or "")
    bg_svg = (assets_svg.get("escenarios") or {}).get(esc_id, "")
    if not bg_svg:
        bg_map = assets_svg.get("escenarios") or {}
        bg_svg = next(iter(bg_map.values()), "")

    titulo_corto = html.escape(str(plan.get("titulo_corto") or plan.get("titulo") or "")[:30])
    texto_clave = html.escape(str(scene.get("texto_clave") or scene.get("titulo_escena") or "")[:34])
    dato_valor = html.escape(str(scene.get("dato_valor") or "").strip()[:18])
    dato_etiqueta = html.escape(str(scene.get("dato_etiqueta") or "").strip()[:28])

    ambiente_css = _ambient_overlay_css(str(scene.get("ambiente") or "interior"))
    transicion = str(scene.get("transicion") or "corte").lower()
    cam = scene.get("camara") or {}
    cam_cfg = {
        "zoom_inicio": _clamp(cam.get("zoom_inicio", 1.0), 0.96, 1.18),
        "zoom_fin": _clamp(cam.get("zoom_fin", 1.06), 0.96, 1.22),
        "pan_x_inicio": _clamp(cam.get("pan_x_inicio", 0.0), -45, 45),
        "pan_x_fin": _clamp(cam.get("pan_x_fin", 0.0), -45, 45),
        "pan_y_inicio": _clamp(cam.get("pan_y_inicio", 0.0), -35, 35),
        "pan_y_fin": _clamp(cam.get("pan_y_fin", 0.0), -35, 35),
        "sacudida": _clamp(cam.get("sacudida", 0.0), 0, 14),
    }

    z_map = {"detras": 12, "medio": 20, "frente": 28}

    # Personajes con posición blindada dentro de la zona segura
    chars_html: List[str] = []
    chars_meta: List[Dict[str, Any]] = []
    for idx, ch in enumerate(scene.get("personajes_en_escena") or []):
        cid = str(ch.get("id") or "")
        svg = (assets_svg.get("personajes") or {}).get(cid, "")
        if not svg:
            continue
        x = _clamp(ch.get("x", 50), 20, 80)
        y = _clamp(ch.get("y", 78), 66, 80)
        esc = _clamp(ch.get("escala", 1.0), 0.72, 1.15)
        voltear = bool(ch.get("voltear", False))
        accion = str(ch.get("accion") or "idle")
        z_idx = z_map.get(str(ch.get("z_capa") or "medio"), 20)
        dom_id = f"char_{idx}"
        chars_html.append(
            f'<div id="{dom_id}" class="actor char-actor" '
            f'style="left:{x:.2f}%; top:{y:.2f}%; z-index:{z_idx};">'
            f'<div class="actor-inner">{svg}</div>'
            f'</div>'
        )
        chars_meta.append(
            {
                "dom_id": dom_id,
                "scale": esc,
                "flip": -1 if voltear else 1,
                "action": accion,
                "phase": idx * 1.1,
            }
        )

    # Objetos con posición blindada (nunca chocan con HUD superior ni subtítulos)
    objs_html: List[str] = []
    objs_meta: List[Dict[str, Any]] = []
    for idx, ob in enumerate(scene.get("objetos_en_escena") or []):
        oid = str(ob.get("id") or "")
        svg = (assets_svg.get("objetos") or {}).get(oid, "")
        if not svg:
            continue
        x = _clamp(ob.get("x", 50), 18, 82)
        y = _clamp(ob.get("y", 46), 31, 61)
        esc = _clamp(ob.get("escala", 1.0), 0.65, 1.25)
        rot = _clamp(ob.get("rotacion", 0.0), -18, 18)
        anim = str(ob.get("animacion") or "pop_in")
        z_idx = z_map.get(str(ob.get("z_capa") or "medio"), 22)
        etq = html.escape(str(ob.get("etiqueta") or "").strip()[:22])
        if anim in ("girar", "lanzar_arco"):
            etq = ""
        etq_html = f'<div class="obj-tag">{etq}</div>' if etq else ""
        dom_id = f"obj_{idx}"
        objs_html.append(
            f'<div id="{dom_id}" class="actor obj-actor" '
            f'style="left:{x:.2f}%; top:{y:.2f}%; z-index:{z_idx};">'
            f'<div class="actor-inner">{svg}</div>'
            f'{etq_html}'
            f'</div>'
        )
        objs_meta.append(
            {
                "dom_id": dom_id,
                "scale": esc,
                "rot": rot,
                "anim": anim,
                "delay": min(0.55, idx * 0.14),
            }
        )

    dato_html = ""
    if dato_valor or dato_etiqueta:
        val_block = f'<div class="dato-val">{dato_valor}</div>' if dato_valor else ""
        lbl_block = f'<div class="dato-lbl">{dato_etiqueta}</div>' if dato_etiqueta else ""
        dato_html = f'<div class="dato-card">{val_block}{lbl_block}</div>'

    chunks = _group_words_into_chunks(word_timings, max_words=5)
    progress_start = (elapsed_before / max(0.01, total_duration)) * 100.0
    progress_end = ((elapsed_before + scene_duration) / max(0.01, total_duration)) * 100.0

    scene_badge = f"{scene_index:02d}/{scene_count:02d}"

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
    background: linear-gradient(180deg, {bg_dark} 0%, {bg_light} 100%);
    font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
    color: #F8FAFC;
  }}

  #world {{
    position: absolute;
    inset: 0;
    transform-origin: 50% 50%;
    will-change: transform;
  }}

  #bg-layer {{
    position: absolute;
    inset: 0;
    z-index: 1;
  }}
  #bg-layer svg {{
    width: 100%;
    height: 100%;
    display: block;
  }}

  #ambient-layer {{
    position: absolute;
    inset: 0;
    z-index: 5;
    background: {ambiente_css};
    pointer-events: none;
  }}

  /* Zona segura central para actores y utilería (evita HUD y subtítulos) */
  #stage-safe {{
    position: absolute;
    top: 220px;
    bottom: 330px;
    left: 24px;
    right: 24px;
    z-index: 10;
    overflow: visible;
    pointer-events: none;
  }}

  .actor {{
    position: absolute;
    transform-origin: 50% 50%;
    will-change: transform, opacity;
  }}

  .char-actor {{
    width: 310px;
    height: 480px;
    margin-left: -155px;
    margin-top: -420px;
    transform-origin: 50% 88%;
  }}

  .obj-actor {{
    width: 250px;
    height: 250px;
    margin-left: -125px;
    margin-top: -125px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
  }}

  .actor-inner {{
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    filter: drop-shadow(0 12px 18px rgba(0,0,0,0.38));
  }}
  .actor-inner svg {{
    width: 100%;
    height: 100%;
    display: block;
    overflow: visible;
  }}

  .obj-tag {{
    margin-top: 8px;
    padding: 8px 18px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.9);
    border: 3px solid {acento};
    color: #FFFFFF;
    font-size: 24px;
    font-weight: 900;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    white-space: nowrap;
    box-shadow: 0 6px 0 rgba(0,0,0,0.35);
  }}

  /* HUD SUPERIOR FIJO (0px - 220px) */
  #hud-top {{
    position: absolute;
    top: 48px;
    left: 48px;
    right: 48px;
    z-index: 40;
    display: flex;
    flex-direction: column;
    gap: 14px;
    pointer-events: none;
  }}
  .hud-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }}
  .topic-pill {{
    padding: 12px 24px;
    border-radius: 999px;
    background: rgba(11, 18, 32, 0.86);
    border: 3px solid {primario};
    font-size: 26px;
    font-weight: 900;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    color: #FFFFFF;
    box-shadow: 0 8px 0 rgba(0,0,0,0.32);
  }}
  .scene-pill {{
    padding: 12px 20px;
    border-radius: 999px;
    background: rgba(11, 18, 32, 0.86);
    border: 3px solid rgba(255,255,255,0.22);
    font-size: 24px;
    font-weight: 900;
    color: {acento};
    letter-spacing: 1px;
  }}
  .keyword-banner {{
    align-self: flex-start;
    padding: 14px 28px;
    border-radius: 20px;
    background: rgba(11, 18, 32, 0.9);
    border-left: 10px solid {acento};
    font-size: 40px;
    font-weight: 900;
    text-transform: uppercase;
    letter-spacing: 1px;
    text-shadow: 0 4px 0 rgba(0,0,0,0.45);
    box-shadow: 0 10px 20px rgba(0,0,0,0.35);
    max-width: 960px;
  }}

  /* TARJETA DE DATO (arriba derecha, dentro de la franja HUD/alta) */
  .dato-card {{
    position: absolute;
    top: 232px;
    right: 48px;
    z-index: 38;
    background: rgba(11, 18, 32, 0.9);
    border: 4px solid {secundario};
    border-radius: 24px;
    padding: 14px 26px;
    text-align: right;
    box-shadow: 0 10px 0 rgba(0,0,0,0.35);
    pointer-events: none;
  }}
  .dato-val {{
    font-size: 44px;
    font-weight: 900;
    color: {acento};
    line-height: 1.05;
  }}
  .dato-lbl {{
    font-size: 22px;
    font-weight: 800;
    text-transform: uppercase;
    color: #E2E8F0;
    letter-spacing: 1px;
    margin-top: 4px;
  }}

  /* SUBTÍTULOS INFERIORES CON ESPACIADO GARANTIZADO */
  #subtitle-wrap {{
    position: absolute;
    left: 48px;
    right: 48px;
    bottom: 108px;
    z-index: 50;
    display: flex;
    justify-content: center;
    align-items: center;
    min-height: 170px;
    pointer-events: none;
  }}
  #subtitle-box {{
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    align-items: center;
    column-gap: 20px;
    row-gap: 10px;
    padding: 16px 26px;
    border-radius: 26px;
    background: rgba(2, 6, 23, 0.56);
    max-width: 980px;
  }}
  .sub-word {{
    display: inline-block;
    font-size: 54px;
    font-weight: 900;
    line-height: 1.12;
    text-transform: uppercase;
    color: #FFFFFF;
    -webkit-text-stroke: 3.5px #000000;
    paint-order: stroke fill;
    text-shadow: 0 6px 0 rgba(0,0,0,0.9);
    transform-origin: 50% 60%;
    transition: none;
  }}
  .sub-word.active {{
    color: {acento};
    transform: scale(1.08);
  }}
  .sub-word.past {{
    color: #E2E8F0;
  }}

  /* Barra de progreso inferior */
  #progress-track {{
    position: absolute;
    left: 48px;
    right: 48px;
    bottom: 52px;
    height: 12px;
    border-radius: 999px;
    background: rgba(255,255,255,0.2);
    z-index: 60;
    overflow: hidden;
  }}
  #progress-fill {{
    height: 100%;
    width: {progress_start:.2f}%;
    border-radius: 999px;
    background: linear-gradient(90deg, {primario}, {acento});
  }}

  /* Capa de transición (flash / fade) */
  #transition-fx {{
    position: absolute;
    inset: 0;
    z-index: 70;
    pointer-events: none;
    opacity: 0;
    background: #FFFFFF;
  }}
</style>
</head>
<body>
  <div id="world">
    <div id="bg-layer">{bg_svg}</div>
    <div id="ambient-layer"></div>
    <div id="stage-safe">
      {"".join(chars_html)}
      {"".join(objs_html)}
    </div>
  </div>

  <div id="hud-top">
    <div class="hud-row">
      <div class="topic-pill">{titulo_corto}</div>
      <div class="scene-pill">{scene_badge}</div>
    </div>
    <div class="keyword-banner">{texto_clave}</div>
  </div>

  {dato_html}

  <div id="subtitle-wrap">
    <div id="subtitle-box"></div>
  </div>

  <div id="progress-track">
    <div id="progress-fill"></div>
  </div>

  <div id="transition-fx"></div>

<script>
(() => {{
  const DURATION = {float(scene_duration):.6f};
  const CAM = {_js_safe(cam_cfg)};
  const TRANSITION = {_js_safe(transicion)};
  const CHARS = {_js_safe(chars_meta)};
  const OBJS = {_js_safe(objs_meta)};
  const CHUNKS = {_js_safe(chunks)};
  const PROG_START = {progress_start:.4f};
  const PROG_END = {progress_end:.4f};

  const world = document.getElementById("world");
  const subBox = document.getElementById("subtitle-box");
  const progFill = document.getElementById("progress-fill");
  const transFx = document.getElementById("transition-fx");

  function easeOutBack(x) {{
    const c1 = 1.70158;
    const c3 = c1 + 1;
    const u = Math.max(0, Math.min(1, x));
    return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
  }}

  function lerp(a, b, p) {{
    return a + (b - a) * p;
  }}

  let currentChunkIdx = -1;
  let currentWordEls = [];

  function renderSubtitles(t) {{
    if (!CHUNKS.length) {{
      subBox.style.opacity = "0";
      return;
    }}
    subBox.style.opacity = "1";

    let chosen = CHUNKS.length - 1;
    for (let i = 0; i < CHUNKS.length; i++) {{
      const ch = CHUNKS[i];
      const nextStart = i < CHUNKS.length - 1 ? CHUNKS[i + 1][0].start : DURATION + 10;
      if (t >= ch[0].start - 0.08 && t < nextStart - 0.04) {{
        chosen = i;
        break;
      }}
      if (t < ch[0].start) {{
        chosen = 0;
        break;
      }}
    }}

    if (chosen !== currentChunkIdx) {{
      currentChunkIdx = chosen;
      subBox.innerHTML = "";
      currentWordEls = [];
      const ch = CHUNKS[chosen];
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

    const ch = CHUNKS[currentChunkIdx];
    for (let j = 0; j < ch.length; j++) {{
      const w = ch[j];
      const el = currentWordEls[j];
      if (!el) continue;
      if (t >= w.start && t <= w.end + 0.06) {{
        el.className = "sub-word active";
      }} else if (t > w.end + 0.06) {{
        el.className = "sub-word past";
      }} else {{
        el.className = "sub-word";
      }}
    }}
  }}

  function animateCharacters(t) {{
    for (const c of CHARS) {{
      const el = document.getElementById(c.dom_id);
      if (!el) continue;
      const ph = c.phase || 0;
      let dy = Math.sin(t * 2.6 + ph) * 4;
      let dx = 0;
      let rot = 0;
      let sy = 1;

      if (c.action === "hablar" || c.action === "explicar" || c.action === "senalar") {{
        dy = Math.sin(t * 4.2 + ph) * 5;
        rot = Math.sin(t * 2.4 + ph) * 1.6;
      }} else if (c.action === "caminar" || c.action === "correr") {{
        const spd = c.action === "correr" ? 9.0 : 5.5;
        dy = -Math.abs(Math.sin(t * spd + ph)) * (c.action === "correr" ? 18 : 10);
        rot = Math.sin(t * spd + ph) * 2.5;
      }} else if (c.action === "celebrar" || c.action === "saltar") {{
        dy = -Math.abs(Math.sin(t * 5.2 + ph)) * 24;
      }} else if (c.action === "tension") {{
        dx = Math.sin(t * 22 + ph) * 2;
      }} else if (c.action === "sorpresa") {{
        sy = 1 + Math.max(0, Math.sin(Math.min(1, t * 4) * Math.PI)) * 0.06;
      }}

      el.style.transform = `translate3d(${{dx.toFixed(2)}}px, ${{dy.toFixed(2)}}px, 0) scale(${{(c.scale * c.flip).toFixed(3)}}, ${{(c.scale * sy).toFixed(3)}}) rotate(${{rot.toFixed(2)}}deg)`;

      // Movimiento sutil de boca si el SVG trae #mouth / data-part="mouth"
      const mouth = el.querySelector('[data-part="mouth"], [id$="__mouth"], #mouth');
      if (mouth) {{
        const open = (c.action === "hablar" || c.action === "explicar") ? (0.65 + 0.55 * Math.abs(Math.sin(t * 11 + ph))) : 1.0;
        mouth.style.transformOrigin = "center center";
        mouth.style.transformBox = "fill-box";
        mouth.style.transform = `scaleY(${{open.toFixed(2)}})`;
      }}
    }}
  }}

  function animateObjects(t) {{
    for (const o of OBJS) {{
      const el = document.getElementById(o.dom_id);
      if (!el) continue;
      const lt = Math.max(0, t - o.delay);
      let dx = 0, dy = 0, rot = o.rot, sc = o.scale, op = 1;

      if (o.anim === "pop_in") {{
        const k = easeOutBack(lt / 0.35);
        sc = o.scale * (0.2 + 0.8 * k);
        op = Math.min(1, lt / 0.16);
      }} else if (o.anim === "flotar") {{
        dy = Math.sin(t * 2.8 + o.delay * 3) * 14;
      }} else if (o.anim === "girar") {{
        rot = o.rot + t * 55;
      }} else if (o.anim === "rebotar") {{
        dy = -Math.abs(Math.sin(t * 4.5 + o.delay)) * 24;
      }} else if (o.anim === "pulsar") {{
        sc = o.scale * (1 + Math.sin(t * 5.0 + o.delay) * 0.08);
      }} else if (o.anim === "sacudir") {{
        dx = Math.sin(t * 24 + o.delay) * 6;
      }} else if (o.anim === "entrar_izq") {{
        const k = Math.min(1, lt / 0.45);
        dx = -280 * (1 - easeOutBack(k));
        op = Math.min(1, lt / 0.18);
      }} else if (o.anim === "entrar_der") {{
        const k = Math.min(1, lt / 0.45);
        dx = 280 * (1 - easeOutBack(k));
        op = Math.min(1, lt / 0.18);
      }} else if (o.anim === "subir") {{
        const k = Math.min(1, lt / 0.45);
        dy = 180 * (1 - easeOutBack(k));
        op = Math.min(1, lt / 0.18);
      }} else if (o.anim === "lanzar_arco") {{
        const p = Math.min(1, t / Math.max(0.5, DURATION));
        dx = lerp(-120, 120, p);
        dy = -Math.sin(p * Math.PI) * 120;
        rot = p * 220;
      }} else if (o.anim === "caer") {{
        const k = Math.min(1, lt / 0.55);
        dy = -160 * (1 - k * k);
        op = Math.min(1, lt / 0.15);
      }}

      el.style.opacity = op.toFixed(3);
      el.style.transform = `translate3d(${{dx.toFixed(2)}}px, ${{dy.toFixed(2)}}px, 0) scale(${{sc.toFixed(3)}}) rotate(${{rot.toFixed(2)}}deg)`;
    }}
  }}

  window.__setTime = function(tRaw) {{
    const t = Math.max(0, Math.min(DURATION, Number(tRaw) || 0));
    const p = DURATION > 0 ? t / DURATION : 0;

    // Cámara
    let zoom = lerp(CAM.zoom_inicio, CAM.zoom_fin, p);
    const px = lerp(CAM.pan_x_inicio, CAM.pan_x_fin, p);
    const py = lerp(CAM.pan_y_inicio, CAM.pan_y_fin, p);
    const shakeX = CAM.sacudida > 0 ? Math.sin(t * 37) * CAM.sacudida : 0;
    const shakeY = CAM.sacudida > 0 ? Math.cos(t * 31) * CAM.sacudida : 0;

    if (TRANSITION === "zoom" && t < 0.25) {{
      zoom *= 1 + (1 - t / 0.25) * 0.12;
    }}
    world.style.transform = `translate3d(${{(px + shakeX).toFixed(2)}}px, ${{(py + shakeY).toFixed(2)}}px, 0) scale(${{zoom.toFixed(4)}})`;

    // Transición inicial
    if (TRANSITION === "flash" && t < 0.22) {{
      transFx.style.background = "#FFFFFF";
      transFx.style.opacity = ((1 - t / 0.22) * 0.75).toFixed(3);
    }} else if (TRANSITION === "fade" && t < 0.24) {{
      transFx.style.background = "#020617";
      transFx.style.opacity = ((1 - t / 0.24) * 0.9).toFixed(3);
    }} else {{
      transFx.style.opacity = "0";
    }}

    // Progreso
    progFill.style.width = `${{lerp(PROG_START, PROG_END, p).toFixed(2)}}%`;

    animateCharacters(t);
    animateObjects(t);
    renderSubtitles(t);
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
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")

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
