import html
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List


# ---------------------------------------------------------------------------
# Utilidades de sanitización y color
# ---------------------------------------------------------------------------
def _safe_color(value: Any, fallback: str) -> str:
    txt = str(value or "").strip()
    if txt.startswith("#") and len(txt) in (4, 7, 9):
        hex_part = txt[1:]
        if all(c in "0123456789abcdefABCDEF" for c in hex_part):
            return txt
    return fallback


def _safe_float(value: Any, default: float, min_val: float = -1e6, max_val: float = 1e6) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if num != num:  # NaN
        return default
    return max(min_val, min(max_val, num))


def _json_for_script(data: Any) -> str:
    return (
        json.dumps(data, ensure_ascii=False)
        .replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _z_index_for_layer(layer: Any) -> int:
    low = str(layer or "medio").strip().lower()
    if low == "detras":
        return 12
    if low == "frente":
        return 28
    return 20


def _build_atmosphere_style(ambiente: str, paleta: Dict[str, str]) -> Dict[str, str]:
    amb = str(ambiente or "dramatico").strip().lower()
    dark = _safe_color(paleta.get("fondo_oscuro"), "#0B1120")
    accent = _safe_color(paleta.get("acento"), "#F59E0B")
    prim = _safe_color(paleta.get("primario"), "#2563EB")

    presets: Dict[str, Dict[str, str]] = {
        "dia": {
            "tint": "linear-gradient(180deg, rgba(186,230,253,0.16) 0%, rgba(255,255,255,0.0) 45%, rgba(15,23,42,0.34) 100%)",
            "particle_color": "#FEF9C3",
            "particle_mode": "dust",
            "glow": "rgba(255, 245, 200, 0.20)",
            "bg_fallback": f"linear-gradient(180deg, #0EA5E9 0%, #BAE6FD 62%, {dark} 100%)",
        },
        "noche": {
            "tint": "linear-gradient(180deg, rgba(2,6,23,0.42) 0%, rgba(15,23,42,0.14) 55%, rgba(2,6,23,0.58) 100%)",
            "particle_color": "#E0F2FE",
            "particle_mode": "stars",
            "glow": "rgba(96, 165, 250, 0.22)",
            "bg_fallback": f"linear-gradient(180deg, #020617 0%, #0F172A 68%, {dark} 100%)",
        },
        "atardecer": {
            "tint": "linear-gradient(180deg, rgba(234,88,12,0.22) 0%, rgba(251,146,60,0.08) 48%, rgba(15,23,42,0.52) 100%)",
            "particle_color": "#FDBA74",
            "particle_mode": "embers",
            "glow": "rgba(251, 146, 60, 0.28)",
            "bg_fallback": f"linear-gradient(180deg, #431407 0%, #C2410C 52%, {dark} 100%)",
        },
        "interior": {
            "tint": "linear-gradient(180deg, rgba(15,23,42,0.26) 0%, rgba(251,191,36,0.07) 48%, rgba(15,23,42,0.56) 100%)",
            "particle_color": "#FDE68A",
            "particle_mode": "dust",
            "glow": "rgba(253, 224, 71, 0.16)",
            "bg_fallback": "linear-gradient(180deg, #1E293B 0%, #0F172A 100%)",
        },
        "dramatico": {
            "tint": "linear-gradient(180deg, rgba(2,6,23,0.48) 0%, rgba(127,29,29,0.10) 48%, rgba(2,6,23,0.68) 100%)",
            "particle_color": "#FCA5A5",
            "particle_mode": "embers",
            "glow": "rgba(239, 68, 68, 0.20)",
            "bg_fallback": f"linear-gradient(180deg, #090D16 0%, #1E1B2E 60%, {dark} 100%)",
        },
        "neon": {
            "tint": "linear-gradient(180deg, rgba(88,28,135,0.24) 0%, rgba(6,182,212,0.08) 50%, rgba(2,6,23,0.60) 100%)",
            "particle_color": "#22D3EE",
            "particle_mode": "sparks",
            "glow": "rgba(34, 211, 238, 0.26)",
            "bg_fallback": f"linear-gradient(180deg, #09051A 0%, {prim} 55%, #020617 100%)",
        },
        "estadio": {
            "tint": "linear-gradient(180deg, rgba(15,23,42,0.30) 0%, rgba(255,255,255,0.08) 38%, rgba(2,6,23,0.52) 100%)",
            "particle_color": accent,
            "particle_mode": "sparks",
            "glow": "rgba(255, 255, 255, 0.24)",
            "bg_fallback": "linear-gradient(180deg, #0F172A 0%, #1E3A5F 60%, #14532D 100%)",
        },
    }
    return presets.get(amb, presets["dramatico"])


def _group_word_timings(word_timings: List[Dict[str, Any]], max_words: int = 4, max_chars: int = 24) -> List[Dict[str, Any]]:
    """Agrupa las palabras sincronizadas en bloques cortos y legibles estilo Shorts."""
    clean_words: List[Dict[str, Any]] = []
    for item in word_timings or []:
        if not isinstance(item, dict):
            continue
        w = str(item.get("word") or "").strip()
        if not w:
            continue
        start = _safe_float(item.get("start"), 0.0, 0.0, 600.0)
        end = max(start + 0.05, _safe_float(item.get("end"), start + 0.16, 0.05, 600.0))
        clean_words.append({"word": w, "start": round(start, 4), "end": round(end, 4)})

    if not clean_words:
        return []

    chunks: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []
    buf_chars = 0

    for idx, w in enumerate(clean_words):
        wlen = len(w["word"])
        would_overflow = buf and (len(buf) >= max_words or (buf_chars + 1 + wlen) > max_chars)
        if would_overflow:
            chunks.append({"start": buf[0]["start"], "end": buf[-1]["end"], "words": buf})
            buf = []
            buf_chars = 0

        buf.append(w)
        buf_chars += wlen + (1 if len(buf) > 1 else 0)

        ends_sentence = w["word"][-1] in ".?!;:"
        ends_clause = w["word"][-1] == "," and len(buf) >= 2
        if ends_sentence or ends_clause or idx == len(clean_words) - 1:
            chunks.append({"start": buf[0]["start"], "end": buf[-1]["end"], "words": buf})
            buf = []
            buf_chars = 0

    for i in range(len(chunks) - 1):
        gap = chunks[i + 1]["start"] - chunks[i]["end"]
        if 0 < gap <= 0.45:
            chunks[i]["end"] = round(chunks[i + 1]["start"], 4)

    return chunks


# ---------------------------------------------------------------------------
# Constructor HTML/CSS/SVG/JS determinístico por escena
# ---------------------------------------------------------------------------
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
    paleta = plan.get("paleta") if isinstance(plan.get("paleta"), dict) else {}
    fondo_oscuro = _safe_color(paleta.get("fondo_oscuro"), "#0B1120")
    fondo_claro = _safe_color(paleta.get("fondo_claro"), "#1E3A5F")
    primario = _safe_color(paleta.get("primario"), "#2563EB")
    secundario = _safe_color(paleta.get("secundario"), "#0EA5E9")
    acento = _safe_color(paleta.get("acento"), "#FACC15")

    scene_index = max(1, int(scene_index))
    scene_count = max(scene_index, int(scene_count))
    scene_duration = max(0.5, float(scene_duration))
    total_duration = max(scene_duration, float(total_duration))
    elapsed_before = max(0.0, float(elapsed_before))

    ambiente = str(scene.get("ambiente") or "dramatico").strip().lower()
    transicion = str(scene.get("transicion") or "corte").strip().lower()
    atm = _build_atmosphere_style(ambiente, paleta)

    escenarios_svg = assets_svg.get("escenarios") or {}
    personajes_svg = assets_svg.get("personajes") or {}
    objetos_svg = assets_svg.get("objetos") or {}

    escenario_id = str(scene.get("escenario_id") or "")
    bg_svg = escenarios_svg.get(escenario_id) or (next(iter(escenarios_svg.values()), "") if escenarios_svg else "")

    titulo_corto = str(plan.get("titulo_corto") or plan.get("titulo") or "DOCUMENTAL").strip()[:30]
    texto_clave = str(scene.get("texto_clave") or "").strip()[:36]
    dato_valor = str(scene.get("dato_valor") or "").strip()[:26]
    dato_etiqueta = str(scene.get("dato_etiqueta") or "").strip()[:38]

    raw_cam = scene.get("camara") if isinstance(scene.get("camara"), dict) else {}
    camara = {
        "zoom_inicio": _safe_float(raw_cam.get("zoom_inicio"), 1.0, 0.92, 1.35),
        "zoom_fin": _safe_float(raw_cam.get("zoom_fin"), 1.07, 0.92, 1.38),
        "pan_x_inicio": _safe_float(raw_cam.get("pan_x_inicio"), -6.0, -80.0, 80.0),
        "pan_x_fin": _safe_float(raw_cam.get("pan_x_fin"), 6.0, -80.0, 80.0),
        "pan_y_inicio": _safe_float(raw_cam.get("pan_y_inicio"), 0.0, -80.0, 80.0),
        "pan_y_fin": _safe_float(raw_cam.get("pan_y_fin"), -8.0, -80.0, 80.0),
        "sacudida": _safe_float(raw_cam.get("sacudida"), 0.0, 0.0, 22.0),
    }

    chars_html_parts: List[str] = []
    chars_meta: List[Dict[str, Any]] = []
    for idx, ch in enumerate(scene.get("personajes_en_escena") or []):
        if not isinstance(ch, dict):
            continue
        cid = str(ch.get("id") or "")
        svg = personajes_svg.get(cid) or ""
        if not svg:
            continue
        x = _safe_float(ch.get("x"), 50.0, 8.0, 92.0)
        y = _safe_float(ch.get("y"), 80.0, 50.0, 92.0)
        escala = _safe_float(ch.get("escala"), 1.0, 0.45, 1.8)
        voltear = bool(ch.get("voltear", False))
        accion = str(ch.get("accion") or "idle").strip().lower()
        z_idx = _z_index_for_layer(ch.get("z_capa"))
        dom_id = f"char_{idx}"

        chars_html_parts.append(
            f'<div class="actor character-node" id="{dom_id}" '
            f'style="left:{x:.2f}%; top:{y:.2f}%; z-index:{z_idx};">'
            f'<div class="char-shadow" id="{dom_id}_shadow"></div>'
            f'<div class="char-motion" id="{dom_id}_motion">'
            f'<div class="char-flip" style="transform:scaleX({-1 if voltear else 1});">{svg}</div>'
            f'</div></div>'
        )
        chars_meta.append({
            "domId": dom_id,
            "scale": escala,
            "flip": voltear,
            "action": accion,
            "phase": round(idx * 1.17 + scene_index * 0.53, 3),
        })

    objs_html_parts: List[str] = []
    objs_meta: List[Dict[str, Any]] = []
    for idx, obj in enumerate(scene.get("objetos_en_escena") or []):
        if not isinstance(obj, dict):
            continue
        oid = str(obj.get("id") or "")
        svg = objetos_svg.get(oid) or ""
        if not svg:
            continue
        x = _safe_float(obj.get("x"), 50.0, 8.0, 92.0)
        y = _safe_float(obj.get("y"), 46.0, 18.0, 74.0)
        escala = _safe_float(obj.get("escala"), 1.0, 0.35, 2.0)
        rotacion = _safe_float(obj.get("rotacion"), 0.0, -45.0, 45.0)
        animacion = str(obj.get("animacion") or "pop_in").strip().lower()
        z_idx = _z_index_for_layer(obj.get("z_capa"))
        etiqueta = str(obj.get("etiqueta") or "").strip()[:28]
        if animacion in ("girar", "lanzar_arco"):
            etiqueta = ""
        dom_id = f"obj_{idx}"

        label_html = (
            f'<div class="obj-label" id="{dom_id}_label">{html.escape(etiqueta)}</div>'
            if etiqueta
            else ""
        )
        objs_html_parts.append(
            f'<div class="actor object-node" id="{dom_id}" '
            f'style="left:{x:.2f}%; top:{y:.2f}%; z-index:{z_idx};">'
            f'<div class="obj-motion" id="{dom_id}_motion">{svg}</div>'
            f'{label_html}'
            f'</div>'
        )
        objs_meta.append({
            "domId": dom_id,
            "scale": escala,
            "rot": rotacion,
            "anim": animacion,
            "delay": round(min(0.95, 0.08 + idx * 0.14), 3),
            "phase": round(idx * 1.31 + scene_index * 0.41, 3),
            "hasLabel": bool(etiqueta),
        })

    dato_align_class = "dato-center"
    obj_top_xs = [
        _safe_float(o.get("x"), 50.0)
        for o in (scene.get("objetos_en_escena") or [])
        if isinstance(o, dict) and _safe_float(o.get("y"), 46.0) < 44.0
    ]
    if obj_top_xs:
        avg_x = sum(obj_top_xs) / len(obj_top_xs)
        dato_align_class = "dato-left" if avg_x >= 52.0 else "dato-right"

    seg_html = []
    for s_i in range(1, scene_count + 1):
        fill_pct = "100%" if s_i < scene_index else "0%"
        active_cls = " current" if s_i == scene_index else ""
        seg_html.append(
            f'<div class="prog-seg{active_cls}">'
            f'<div class="prog-fill" id="prog_fill_{s_i}" style="width:{fill_pct};"></div>'
            f'</div>'
        )

    particle_count = 22 if atm["particle_mode"] in ("stars", "dust") else 18
    particles_html = [f'<div class="pt" id="pt_{p_i}"></div>' for p_i in range(particle_count)]
    sub_chunks = _group_word_timings(word_timings, max_words=4, max_chars=24)

    dato_html = ""
    if dato_valor or dato_etiqueta:
        val_el = f'<div class="dato-val">{html.escape(dato_valor)}</div>' if dato_valor else ""
        lbl_el = f'<div class="dato-lbl">{html.escape(dato_etiqueta.upper())}</div>' if dato_etiqueta else ""
        dato_html = f'<div class="dato-card {dato_align_class}" id="dato_card">{val_el}{lbl_el}</div>'

    clave_html = (
        f'<div class="key-banner" id="key_banner"><span>{html.escape(texto_clave.upper())}</span></div>'
        if texto_clave
        else ""
    )

    state_payload = {
        "duration": round(scene_duration, 5),
        "totalDuration": round(total_duration, 5),
        "elapsedBefore": round(elapsed_before, 5),
        "sceneIndex": scene_index,
        "sceneCount": scene_count,
        "transition": transicion,
        "camera": camara,
        "chars": chars_meta,
        "objs": objs_meta,
        "chunks": sub_chunks,
        "words": word_timings or [],
        "particleMode": atm["particle_mode"],
        "particleCount": particle_count,
    }

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width={width}, height={height}, initial-scale=1.0" />
<style>
  :root {{
    --bg-dark: {fondo_oscuro};
    --bg-light: {fondo_claro};
    --primary: {primario};
    --secondary: {secundario};
    --accent: {acento};
    --pt-color: {atm["particle_color"]};
    --glow-color: {atm["glow"]};
  }}
  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}
  html, body {{
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    background: var(--bg-dark);
    font-family: "DejaVu Sans", "Liberation Sans", "Noto Sans", "Segoe UI", system-ui, -apple-system, sans-serif;
    color: #F8FAFC;
    -webkit-font-smoothing: antialiased;
  }}
  .stage {{
    position: relative;
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    background: {atm["bg_fallback"]};
  }}
  .camera-rig {{
    position: absolute;
    inset: -40px;
    width: {width + 80}px;
    height: {height + 80}px;
    transform-origin: 50% 50%;
    will-change: transform;
  }}
  .world {{
    position: absolute;
    left: 40px;
    top: 40px;
    width: {width}px;
    height: {height}px;
    overflow: hidden;
  }}
  .bg-layer {{
    position: absolute;
    inset: -36px;
    z-index: 1;
  }}
  .bg-layer svg {{
    width: 100%;
    height: 100%;
    display: block;
  }}
  .atm-tint {{
    position: absolute;
    inset: 0;
    z-index: 5;
    background: {atm["tint"]};
    pointer-events: none;
  }}
  .atm-glow {{
    position: absolute;
    left: 50%;
    top: 38%;
    width: 960px;
    height: 960px;
    transform: translate(-50%, -50%);
    background: radial-gradient(circle, var(--glow-color) 0%, rgba(0,0,0,0) 68%);
    z-index: 6;
    pointer-events: none;
  }}
  .ground-band {{
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 29%;
    z-index: 7;
    background: linear-gradient(180deg, rgba(2,6,23,0) 0%, rgba(2,6,23,0.42) 55%, rgba(2,6,23,0.82) 100%);
    pointer-events: none;
  }}
  .actor {{
    position: absolute;
    pointer-events: none;
    transform-origin: center center;
  }}
  .character-node {{
    width: 356px;
    height: 554px;
    transform: translate(-50%, -94%);
  }}
  .char-shadow {{
    position: absolute;
    left: 50%;
    bottom: 18px;
    width: 186px;
    height: 36px;
    border-radius: 50%;
    background: radial-gradient(ellipse at center, rgba(2,6,23,0.62) 0%, rgba(2,6,23,0) 74%);
    transform: translateX(-50%);
    z-index: 1;
  }}
  .char-motion {{
    position: relative;
    width: 100%;
    height: 100%;
    z-index: 2;
    transform-origin: 50% 94%;
    filter: drop-shadow(0 18px 24px rgba(0,0,0,0.40));
    will-change: transform;
  }}
  .char-flip {{
    width: 100%;
    height: 100%;
    transform-origin: 50% 50%;
  }}
  .char-flip svg {{
    width: 100%;
    height: 100%;
    overflow: visible;
    display: block;
  }}
  .object-node {{
    width: 280px;
    height: 280px;
    transform: translate(-50%, -50%);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
  }}
  .obj-motion {{
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    transform-origin: 50% 50%;
    filter: drop-shadow(0 16px 26px rgba(0,0,0,0.44));
    will-change: transform, opacity;
  }}
  .obj-motion svg {{
    width: 100%;
    height: 100%;
    overflow: visible;
    display: block;
  }}
  .obj-label {{
    position: absolute;
    left: 50%;
    top: calc(100% + 10px);
    transform: translateX(-50%);
    background: rgba(11, 17, 32, 0.88);
    border: 2px solid var(--accent);
    color: #F8FAFC;
    padding: 7px 18px;
    border-radius: 999px;
    font-size: 24px;
    font-weight: 800;
    letter-spacing: 0.4px;
    white-space: nowrap;
    box-shadow: 0 8px 20px rgba(0,0,0,0.45);
  }}
  .particles {{
    position: absolute;
    inset: 0;
    z-index: 35;
    pointer-events: none;
    overflow: hidden;
  }}
  .pt {{
    position: absolute;
    border-radius: 50%;
    background: var(--pt-color);
    opacity: 0.4;
    will-change: transform, opacity;
  }}
  .vignette {{
    position: absolute;
    inset: 0;
    z-index: 42;
    pointer-events: none;
    background:
      linear-gradient(180deg, rgba(2,6,23,0.68) 0%, rgba(2,6,23,0.0) 18%, rgba(2,6,23,0.0) 76%, rgba(2,6,23,0.72) 100%),
      radial-gradient(ellipse at 50% 48%, rgba(0,0,0,0) 56%, rgba(2,6,23,0.46) 100%);
  }}
  .trans-overlay {{
    position: absolute;
    inset: 0;
    z-index: 60;
    pointer-events: none;
    opacity: 0;
  }}
  .hud-top {{
    position: absolute;
    top: 42px;
    left: 48px;
    right: 48px;
    z-index: 70;
    display: flex;
    flex-direction: column;
    gap: 18px;
  }}
  .prog-row {{
    display: flex;
    gap: 8px;
    width: 100%;
    height: 8px;
  }}
  .prog-seg {{
    flex: 1;
    height: 8px;
    border-radius: 999px;
    background: rgba(255,255,255,0.24);
    overflow: hidden;
  }}
  .prog-fill {{
    height: 100%;
    background: linear-gradient(90deg, var(--accent), #FFFFFF);
    border-radius: 999px;
    width: 0%;
  }}
  .hud-meta {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }}
  .topic-pill {{
    display: inline-flex;
    align-items: center;
    gap: 12px;
    background: rgba(11, 17, 32, 0.78);
    border: 2px solid rgba(255,255,255,0.20);
    border-left: 7px solid var(--accent);
    padding: 12px 22px;
    border-radius: 16px;
    font-size: 25px;
    font-weight: 900;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    box-shadow: 0 10px 24px rgba(0,0,0,0.34);
    max-width: 78%;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .scene-counter {{
    background: rgba(11, 17, 32, 0.80);
    border: 2px solid rgba(255,255,255,0.22);
    padding: 11px 20px;
    border-radius: 999px;
    font-size: 25px;
    font-weight: 900;
    color: var(--accent);
    letter-spacing: 1px;
    font-variant-numeric: tabular-nums;
  }}
  .key-banner {{
    position: absolute;
    top: 158px;
    left: 48px;
    right: 48px;
    z-index: 70;
    display: flex;
    justify-content: center;
    will-change: transform, opacity;
  }}
  .key-banner span {{
    display: inline-block;
    background: rgba(11, 17, 32, 0.82);
    border: 2px solid rgba(255,255,255,0.18);
    border-bottom: 6px solid var(--accent);
    padding: 12px 30px;
    border-radius: 18px;
    font-size: 38px;
    font-weight: 900;
    letter-spacing: 1.5px;
    color: #FFFFFF;
    text-align: center;
    text-shadow: 0 4px 12px rgba(0,0,0,0.55);
    box-shadow: 0 14px 32px rgba(0,0,0,0.42);
  }}
  .dato-card {{
    position: absolute;
    top: 268px;
    z-index: 70;
    background: rgba(11, 17, 32, 0.84);
    border: 2px solid rgba(255,255,255,0.18);
    border-left: 8px solid var(--accent);
    border-radius: 20px;
    padding: 16px 26px;
    box-shadow: 0 16px 34px rgba(0,0,0,0.44);
    min-width: 240px;
    max-width: 470px;
    will-change: transform, opacity;
  }}
  .dato-center {{
    left: 50%;
    transform: translateX(-50%);
    text-align: center;
    border-left: 2px solid rgba(255,255,255,0.18);
    border-bottom: 6px solid var(--accent);
  }}
  .dato-left {{
    left: 52px;
    text-align: left;
  }}
  .dato-right {{
    right: 52px;
    text-align: right;
    border-left: 2px solid rgba(255,255,255,0.18);
    border-right: 8px solid var(--accent);
  }}
  .dato-val {{
    font-size: 46px;
    font-weight: 900;
    line-height: 1.05;
    color: var(--accent);
    letter-spacing: 0.4px;
    text-shadow: 0 3px 10px rgba(0,0,0,0.45);
  }}
  .dato-lbl {{
    margin-top: 6px;
    font-size: 21px;
    font-weight: 800;
    letter-spacing: 1px;
    color: #E2E8F0;
  }}
  .subtitles-zone {{
    position: absolute;
    left: 56px;
    right: 56px;
    bottom: 220px;
    z-index: 80;
    display: flex;
    justify-content: center;
    align-items: center;
    min-height: 136px;
    pointer-events: none;
  }}
  .sub-box {{
    display: inline-flex;
    flex-wrap: wrap;
    justify-content: center;
    align-items: center;
    gap: 10px 16px;
    background: rgba(8, 12, 24, 0.80);
    border: 2px solid rgba(255,255,255,0.14);
    border-radius: 26px;
    padding: 18px 30px;
    max-width: 960px;
    box-shadow: 0 18px 38px rgba(0,0,0,0.52);
    opacity: 0;
  }}
  .sub-word {{
    display: inline-block;
    font-size: 52px;
    font-weight: 900;
    line-height: 1.15;
    color: #F8FAFC;
    text-shadow:
      -3px -3px 0 #020617,
       3px -3px 0 #020617,
      -3px  3px 0 #020617,
       3px  3px 0 #020617,
       0px  5px 10px rgba(0,0,0,0.72);
    transform-origin: center center;
    will-change: transform, color;
  }}
  .sub-word.active {{
    color: var(--accent);
    transform: scale(1.13) translateY(-3px);
  }}
  .sub-word.past {{
    color: #E2E8F0;
  }}
</style>
</head>
<body>
<div class="stage" id="stage">
  <div class="camera-rig" id="camera_rig">
    <div class="world">
      <div class="bg-layer" id="bg_layer">{bg_svg}</div>
      <div class="atm-tint"></div>
      <div class="atm-glow" id="atm_glow"></div>
      <div class="ground-band"></div>
      {''.join(chars_html_parts)}
      {''.join(objs_html_parts)}
      <div class="particles" id="particles">{''.join(particles_html)}</div>
    </div>
  </div>

  <div class="vignette"></div>
  <div class="trans-overlay" id="trans_overlay"></div>

  <div class="hud-top">
    <div class="prog-row">{''.join(seg_html)}</div>
    <div class="hud-meta">
      <div class="topic-pill">{html.escape(titulo_corto)}</div>
      <div class="scene-counter">{scene_index:02d} / {scene_count:02d}</div>
    </div>
  </div>

  {clave_html}
  {dato_html}

  <div class="subtitles-zone">
    <div class="sub-box" id="sub_box"></div>
  </div>
</div>

<script>
(function() {{
  const S = {_json_for_script(state_payload)};
  const W = {width};
  const H = {height};

  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const lerp = (a, b, p) => a + (b - a) * p;
  const easeOutCubic = (p) => 1 - Math.pow(1 - clamp(p, 0, 1), 3);
  const easeOutBack = (p) => {{
    const x = clamp(p, 0, 1);
    const c1 = 1.70158;
    const c3 = c1 + 1;
    return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
  }};
  const easeInOutSine = (p) => -(Math.cos(Math.PI * clamp(p, 0, 1)) - 1) / 2;

  const hash = (n) => {{
    const x = Math.sin(n * 127.1 + S.sceneIndex * 311.7) * 43758.5453123;
    return x - Math.floor(x);
  }};

  const camEl = document.getElementById("camera_rig");
  const bgLayer = document.getElementById("bg_layer");
  const glowEl = document.getElementById("atm_glow");
  const transEl = document.getElementById("trans_overlay");
  const keyBanner = document.getElementById("key_banner");
  const datoCard = document.getElementById("dato_card");
  const subBox = document.getElementById("sub_box");
  const curProgFill = document.getElementById("prog_fill_" + S.sceneIndex);

  const findBgLayer = (name) => {{
    if (!bgLayer) return null;
    return (
      bgLayer.querySelector(`[id$="__${{name}}"]`) ||
      bgLayer.querySelector(`#${{name}}`) ||
      bgLayer.querySelector(`[id*="${{name}}"]`)
    );
  }};
  const bgFar = findBgLayer("layer_far");
  const bgMid = findBgLayer("layer_mid");
  const bgFg = findBgLayer("layer_fg");

  const ptNodes = [];
  for (let i = 0; i < S.particleCount; i++) {{
    const el = document.getElementById("pt_" + i);
    if (!el) continue;
    const size = S.particleMode === "stars" ? (3 + hash(i + 3) * 5) : (5 + hash(i + 11) * 11);
    el.style.width = size.toFixed(1) + "px";
    el.style.height = size.toFixed(1) + "px";
    ptNodes.push({{
      el,
      bx: hash(i + 1) * W,
      by: hash(i + 2) * (H * 0.85),
      vx: (hash(i + 4) - 0.5) * 34,
      vy: S.particleMode === "embers" || S.particleMode === "sparks" ? -(28 + hash(i + 5) * 65) : (hash(i + 5) - 0.5) * 20,
      phase: hash(i + 7) * Math.PI * 2,
      baseAlpha: 0.16 + hash(i + 9) * 0.36,
    }});
  }}

  const DEFAULT_PIVOTS = {{
    left_leg: [154, 358],
    right_leg: [206, 358],
    left_arm: [122, 206],
    right_arm: [238, 206],
    torso: [180, 358],
    head: [180, 178],
    mouth: [180, 142],
  }};

  const getPart = (root, partName) => {{
    if (!root) return null;
    const el =
      root.querySelector(`[data-part="${{partName}}"]`) ||
      root.querySelector(`[id$="__${{partName}}"]`) ||
      root.querySelector(`#${{partName}}`);
    if (!el) return null;
    let pv = DEFAULT_PIVOTS[partName] || [180, 280];
    const attr = el.getAttribute("data-pivot");
    if (attr) {{
      const parts = attr.split(",").map((n) => parseFloat(n.trim()));
      if (parts.length === 2 && Number.isFinite(parts[0]) && Number.isFinite(parts[1])) {{
        pv = parts;
      }}
    }}
    return {{ el, px: pv[0], py: pv[1] }};
  }};

  const applyPivotTransform = (part, deg, tx, ty, sx, sy) => {{
    if (!part) return;
    const rot = deg || 0;
    const dx = tx || 0;
    const dy = ty || 0;
    const scx = sx == null ? 1 : sx;
    const scy = sy == null ? 1 : sy;
    part.el.setAttribute(
      "transform",
      `translate(${{dx.toFixed(2)}} ${{dy.toFixed(2)}}) translate(${{part.px}} ${{part.py}}) rotate(${{rot.toFixed(2)}}) scale(${{scx.toFixed(4)}} ${{scy.toFixed(4)}}) translate(${{-part.px}} ${{-part.py}})`
    );
  }};

  const charRigs = S.chars.map((c) => {{
    const node = document.getElementById(c.domId);
    const motion = document.getElementById(c.domId + "_motion");
    const shadow = document.getElementById(c.domId + "_shadow");
    return {{
      ...c,
      node,
      motion,
      shadow,
      leftLeg: getPart(node, "left_leg"),
      rightLeg: getPart(node, "right_leg"),
      leftArm: getPart(node, "left_arm"),
      rightArm: getPart(node, "right_arm"),
      torso: getPart(node, "torso"),
      head: getPart(node, "head"),
      mouth: getPart(node, "mouth"),
    }};
  }});

  const objRigs = S.objs.map((o) => ({{
    ...o,
    motion: document.getElementById(o.domId + "_motion"),
    label: document.getElementById(o.domId + "_label"),
  }}));

  let activeChunkIdx = -1;
  let activeWordEls = [];

  const isSpeakingAt = (t) => {{
    for (let i = 0; i < S.words.length; i++) {{
      const w = S.words[i];
      if (t >= w.start && t <= w.end) return true;
    }}
    return false;
  }};

  const updateSubtitles = (t) => {{
    if (!subBox || !S.chunks.length) {{
      if (subBox) subBox.style.opacity = "0";
      return;
    }}
    let found = -1;
    for (let i = 0; i < S.chunks.length; i++) {{
      const ch = S.chunks[i];
      if (t >= ch.start - 0.08 && t <= ch.end + 0.14) {{
        found = i;
        break;
      }}
    }}
    if (found === -1) {{
      subBox.style.opacity = "0";
      return;
    }}
    subBox.style.opacity = "1";
    if (found !== activeChunkIdx) {{
      activeChunkIdx = found;
      const ch = S.chunks[found];
      subBox.innerHTML = "";
      activeWordEls = ch.words.map((w) => {{
        const sp = document.createElement("span");
        sp.className = "sub-word";
        sp.textContent = w.word;
        subBox.appendChild(sp);
        return sp;
      }});
    }}
    const curChunk = S.chunks[found];
    for (let j = 0; j < curChunk.words.length; j++) {{
      const w = curChunk.words[j];
      const sp = activeWordEls[j];
      if (!sp) continue;
      if (t >= w.start - 0.02 && t <= w.end + 0.06) {{
        sp.className = "sub-word active";
      }} else if (t > w.end + 0.06) {{
        sp.className = "sub-word past";
      }} else {{
        sp.className = "sub-word";
      }}
    }}
  }};

  // En coordenadas SVG (+x derecha, +y abajo): rotación (+) es horaria (hacia izq en brazos/piernas colgantes)
  const animateCharacter = (rig, t, speaking) => {{
    if (!rig.motion) return;
    const ph = rig.phase;
    const a = rig.action;
    const baseScale = rig.scale;

    let bodyX = 0, bodyY = 0, bodyRot = 0, bodySy = 1;
    let lArm = 0, rArm = 0, lLeg = 0, rLeg = 0, torsoRot = 0, headRot = 0, headY = 0;

    const breath = Math.sin(t * 2.4 + ph);
    bodySy = 1 + breath * 0.012;

    if (a === "hablar") {{
      lArm = 14 + Math.sin(t * 4.5 + ph) * 12;
      rArm = -18 + Math.cos(t * 5.2 + ph) * 16;
      headRot = Math.sin(t * 3.1 + ph) * 4.5;
      torsoRot = Math.sin(t * 2.2 + ph) * 2;
      bodyY = Math.sin(t * 4.4 + ph) * -3;
    }} else if (a === "explicar") {{
      lArm = 26 + Math.sin(t * 4.0 + ph) * 14;
      rArm = -34 + Math.sin(t * 4.6 + ph + 0.8) * 18;
      headRot = Math.sin(t * 2.5 + ph) * 5;
      torsoRot = Math.sin(t * 1.9 + ph) * 3;
      bodyY = Math.abs(Math.sin(t * 2.8 + ph)) * -3;
    }} else if (a === "caminar") {{
      const w = Math.sin(t * 5.2 + ph);
      lLeg = w * 22;
      rLeg = -w * 22;
      lArm = -w * 18;
      rArm = w * 18;
      bodyY = -Math.abs(Math.cos(t * 5.2 + ph)) * 10;
      bodyX = Math.sin(t * 0.9 + ph) * 16;
      torsoRot = w * 2.5;
    }} else if (a === "correr") {{
      const w = Math.sin(t * 10.2 + ph);
      lLeg = w * 38;
      rLeg = -w * 38;
      lArm = -w * 34;
      rArm = w * 34;
      bodyY = -Math.abs(Math.cos(t * 10.2 + ph)) * 22;
      bodyRot = 7;
      torsoRot = w * 4;
      headRot = -4;
    }} else if (a === "celebrar") {{
      const j = Math.abs(Math.sin(t * 6.4 + ph));
      lArm = 142 + Math.sin(t * 9.0 + ph) * 14;
      rArm = -142 + Math.cos(t * 9.0 + ph) * 14;
      bodyY = -j * 26;
      lLeg = j * 10;
      rLeg = -j * 10;
      headRot = Math.sin(t * 4.5 + ph) * 6;
    }} else if (a === "saltar") {{
      const j = Math.max(0, Math.sin(t * 5.0 + ph));
      bodyY = -j * 52;
      lArm = 40 + j * 85;
      rArm = -40 - j * 85;
      lLeg = j * 14;
      rLeg = -j * 12;
      bodySy = 1 + (j > 0.2 ? 0.03 : -0.04);
    }} else if (a === "patear") {{
      const k = Math.max(0, Math.sin(t * 4.2 + ph));
      rLeg = -k * 52;
      lLeg = k * 8;
      lArm = k * 28;
      rArm = -k * 24;
      bodyRot = -k * 6;
      bodyY = -k * 10;
    }} else if (a === "senalar") {{
      rArm = -82 + Math.sin(t * 3.8 + ph) * 7;
      lArm = 10 - breath * 5;
      headRot = 6 + Math.sin(t * 2.0 + ph) * 3;
      torsoRot = 4;
    }} else if (a === "pensar") {{
      rArm = 128 + Math.sin(t * 1.8 + ph) * 4;
      lArm = -14;
      headRot = -7 + Math.sin(t * 1.4 + ph) * 3;
      headY = 2;
      torsoRot = -2;
    }} else if (a === "triste") {{
      bodyY = 6 + breath * 2;
      headRot = 10 + Math.sin(t * 1.3 + ph) * 2.5;
      headY = 6;
      lArm = -8;
      rArm = 8;
      torsoRot = 2;
    }} else if (a === "solemne") {{
      lArm = 4 + breath * 2;
      rArm = -4 - breath * 2;
      headRot = Math.sin(t * 1.1 + ph) * 2.5;
      bodyY = breath * -1.5;
    }} else if (a === "tension") {{
      const sh = Math.sin(t * 22.0 + ph) * 1.8;
      lArm = 22 + Math.sin(t * 6.0 + ph) * 8;
      rArm = -22 - Math.sin(t * 6.0 + ph) * 8;
      headRot = sh * 1.6;
      bodyX = sh;
      torsoRot = -2 + sh * 0.5;
    }} else if (a === "sorpresa") {{
      const pop = easeOutBack(Math.min(1, t / 0.35));
      bodyY = -Math.sin(t * 2.2) * 4 - (1 - Math.abs(1 - pop)) * 18;
      lArm = 75 * pop + Math.sin(t * 5.0) * 8;
      rArm = -75 * pop - Math.sin(t * 5.0) * 8;
      headY = -4 * pop;
    }} else if (a === "heroico") {{
      lArm = 28;
      rArm = -28;
      bodySy = 1.02 + breath * 0.01;
      headRot = -4 + Math.sin(t * 1.6 + ph) * 2;
      bodyY = breath * -2;
    }} else {{
      lArm = 6 + breath * 4;
      rArm = -6 - breath * 4;
      headRot = Math.sin(t * 1.7 + ph) * 3;
      bodyY = breath * -2.5;
    }}

    const enterP = easeOutCubic(clamp(t / 0.36, 0, 1));
    const enterOffset = (1 - enterP) * 26;

    rig.motion.style.transform =
      `translate(${{bodyX.toFixed(2)}}px, ${{(bodyY + enterOffset).toFixed(2)}}px) rotate(${{bodyRot.toFixed(2)}}deg) scale(${{baseScale.toFixed(4)}}, ${{(baseScale * bodySy).toFixed(4)}})`;

    if (rig.shadow) {{
      const lift = clamp(-bodyY / 60, 0, 0.7);
      const sScale = (1 - lift * 0.45) * baseScale;
      rig.shadow.style.transform = `translateX(-50%) scale(${{sScale.toFixed(3)}}, ${{(1 - lift * 0.35).toFixed(3)}})`;
      rig.shadow.style.opacity = (0.85 - lift * 0.45).toFixed(3);
    }}

    applyPivotTransform(rig.leftLeg, lLeg, 0, 0, 1, 1);
    applyPivotTransform(rig.rightLeg, rLeg, 0, 0, 1, 1);
    applyPivotTransform(rig.leftArm, lArm, 0, 0, 1, 1);
    applyPivotTransform(rig.rightArm, rArm, 0, 0, 1, 1);
    applyPivotTransform(rig.torso, torsoRot, 0, 0, 1, 1);
    applyPivotTransform(rig.head, headRot, 0, headY, 1, 1);

    if (rig.mouth) {{
      const mouthOpen = speaking ? (0.85 + Math.abs(Math.sin(t * 16.5 + ph)) * 0.95) : 0.7;
      const mouthScaleX = speaking ? (0.95 + Math.abs(Math.cos(t * 12.0)) * 0.14) : 1.0;
      applyPivotTransform(rig.mouth, 0, 0, 0, mouthScaleX, mouthOpen);
    }}
  }};

  const animateObject = (o, t) => {{
    if (!o.motion) return;
    const localT = t - o.delay;
    const anim = o.anim;
    const ph = o.phase;
    let tx = 0, ty = 0, rot = o.rot, sc = o.scale, op = 1;

    if (anim === "pop_in") {{
      const p = clamp(localT / 0.42, 0, 1);
      sc = o.scale * Math.max(0.01, easeOutBack(p));
      op = clamp(localT / 0.18, 0, 1);
      ty = Math.sin(t * 2.4 + ph) * 8 * p;
    }} else if (anim === "flotar") {{
      const p = clamp(localT / 0.35, 0, 1);
      op = p;
      ty = Math.sin(t * 2.6 + ph) * 16;
      rot = o.rot + Math.sin(t * 1.5 + ph) * 4;
    }} else if (anim === "girar") {{
      const p = clamp(localT / 0.30, 0, 1);
      op = p;
      rot = o.rot + t * 88;
      sc = o.scale * (0.85 + 0.15 * easeOutCubic(p));
    }} else if (anim === "rebotar") {{
      const p = clamp(localT / 0.35, 0, 1);
      op = p;
      ty = -Math.abs(Math.sin(t * 4.4 + ph)) * 32;
      const squash = 1 + (Math.abs(Math.sin(t * 4.4 + ph)) < 0.15 ? 0.06 : 0);
      sc = o.scale * squash;
    }} else if (anim === "pulsar") {{
      const p = clamp(localT / 0.35, 0, 1);
      op = p;
      sc = o.scale * (1 + Math.sin(t * 5.2 + ph) * 0.09);
    }} else if (anim === "sacudir") {{
      const p = clamp(localT / 0.25, 0, 1);
      op = p;
      tx = Math.sin(t * 24.0 + ph) * 7;
      rot = o.rot + Math.sin(t * 20.0 + ph) * 6;
    }} else if (anim === "entrar_izq") {{
      const p = easeOutCubic(clamp(localT / 0.55, 0, 1));
      op = clamp(localT / 0.20, 0, 1);
      tx = lerp(-420, 0, p);
      ty = Math.sin(t * 2.4 + ph) * 6 * p;
    }} else if (anim === "entrar_der") {{
      const p = easeOutCubic(clamp(localT / 0.55, 0, 1));
      op = clamp(localT / 0.20, 0, 1);
      tx = lerp(420, 0, p);
      ty = Math.sin(t * 2.4 + ph) * 6 * p;
    }} else if (anim === "subir") {{
      const p = easeOutCubic(clamp(localT / 0.65, 0, 1));
      op = clamp(localT / 0.24, 0, 1);
      ty = lerp(240, 0, p) + Math.sin(t * 2.2 + ph) * 6 * p;
    }} else if (anim === "lanzar_arco") {{
      const u = clamp(t / Math.max(0.8, S.duration * 0.85), 0, 1);
      tx = lerp(-260, 260, u);
      ty = -Math.sin(u * Math.PI) * 210;
      rot = o.rot + u * 540;
      op = u < 0.04 ? u / 0.04 : (u > 0.96 ? (1 - u) / 0.04 : 1);
    }} else if (anim === "caer") {{
      const p = clamp(localT / 0.62, 0, 1);
      const bounce = p < 0.72
        ? (p / 0.72) * (p / 0.72)
        : 1 - Math.sin(((p - 0.72) / 0.28) * Math.PI) * 0.14;
      ty = lerp(-320, 0, bounce);
      op = clamp(localT / 0.18, 0, 1);
    }} else {{
      op = clamp(localT / 0.25, 0, 1);
      ty = Math.sin(t * 1.4 + ph) * 3;
    }}

    o.motion.style.opacity = op.toFixed(3);
    o.motion.style.transform =
      `translate(${{tx.toFixed(2)}}px, ${{ty.toFixed(2)}}px) rotate(${{rot.toFixed(2)}}deg) scale(${{sc.toFixed(4)}})`;
    if (o.label) {{
      o.label.style.opacity = clamp((op - 0.2) / 0.5, 0, 1).toFixed(3);
    }}
  }};

  window.__setTime = function(rawT) {{
    const t = clamp(Number(rawT) || 0, 0, S.duration);
    const p = S.duration > 0 ? clamp(t / S.duration, 0, 1) : 0;
    const ep = easeInOutSine(p);

    if (curProgFill) {{
      curProgFill.style.width = (p * 100).toFixed(2) + "%";
    }}

    const c = S.camera;
    const zoom = lerp(c.zoom_inicio, c.zoom_fin, ep);
    const panX = lerp(c.pan_x_inicio, c.pan_x_fin, ep);
    const panY = lerp(c.pan_y_inicio, c.pan_y_fin, ep);
    let shakeX = 0, shakeY = 0;
    if (c.sacudida > 0) {{
      const decay = Math.max(0.2, 1 - p * 0.65);
      shakeX = Math.sin(t * 38.0 + S.sceneIndex) * c.sacudida * decay;
      shakeY = Math.cos(t * 43.0 + S.sceneIndex) * c.sacudida * 0.7 * decay;
    }}
    let transScale = 1;
    if (S.transition === "zoom" && t < 0.35) {{
      transScale = lerp(1.14, 1.0, easeOutCubic(t / 0.35));
    }}
    if (camEl) {{
      camEl.style.transform =
        `translate(${{(panX + shakeX).toFixed(2)}}px, ${{(panY + shakeY).toFixed(2)}}px) scale(${{(zoom * transScale).toFixed(4)}})`;
    }}

    if (bgFar) bgFar.setAttribute("transform", `translate(${{(-panX * 0.35).toFixed(2)}} ${{(panY * 0.2).toFixed(2)}})`);
    if (bgMid) bgMid.setAttribute("transform", `translate(${{(-panX * 0.65).toFixed(2)}} ${{(panY * 0.35).toFixed(2)}})`);
    if (bgFg) bgFg.setAttribute("transform", `translate(${{(-panX * 1.15).toFixed(2)}} ${{(panY * 0.5).toFixed(2)}})`);
    if (glowEl) {{
      glowEl.style.opacity = (0.78 + Math.sin(t * 2.1) * 0.22).toFixed(3);
    }}

    if (transEl) {{
      if (S.transition === "fade" && t < 0.32) {{
        transEl.style.background = "#020617";
        transEl.style.opacity = (1 - easeOutCubic(t / 0.32)).toFixed(3);
      }} else if (S.transition === "flash" && t < 0.24) {{
        transEl.style.background = "#FFFFFF";
        transEl.style.opacity = ((1 - easeOutCubic(t / 0.24)) * 0.82).toFixed(3);
      }} else {{
        transEl.style.opacity = "0";
      }}
    }}

    if (keyBanner) {{
      const kp = easeOutBack(clamp(t / 0.38, 0, 1));
      const ko = clamp(t / 0.20, 0, 1);
      keyBanner.style.opacity = ko.toFixed(3);
      keyBanner.style.transform = `translateY(${{lerp(-22, 0, clamp(kp, 0, 1)).toFixed(2)}}px) scale(${{lerp(0.92, 1.0, kp).toFixed(4)}})`;
    }}
    if (datoCard) {{
      const dp = easeOutCubic(clamp((t - 0.14) / 0.38, 0, 1));
      const isCenter = datoCard.classList.contains("dato-center");
      const baseTx = isCenter ? "translateX(-50%) " : "";
      datoCard.style.opacity = dp.toFixed(3);
      datoCard.style.transform = `${{baseTx}}translateY(${{lerp(18, 0, dp).toFixed(2)}}px)`;
    }}

    const speaking = isSpeakingAt(t);
    for (let i = 0; i < charRigs.length; i++) animateCharacter(charRigs[i], t, speaking);
    for (let i = 0; i < objRigs.length; i++) animateObject(objRigs[i], t);

    for (let i = 0; i < ptNodes.length; i++) {{
      const pt = ptNodes[i];
      const px = ((pt.bx + pt.vx * t) % W + W) % W;
      const py = ((pt.by + pt.vy * t) % (H * 0.9) + H * 0.9) % (H * 0.9);
      const twinkle = 0.55 + 0.45 * Math.sin(t * 2.8 + pt.phase);
      pt.el.style.transform = `translate(${{px.toFixed(1)}}px, ${{py.toFixed(1)}}px)`;
      pt.el.style.opacity = (pt.baseAlpha * twinkle).toFixed(3);
    }}

    updateSubtitles(t);
  }};

  window.__setTime(0);
}})();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Renderizado frame a frame en Playwright Chromium -> pipe FFmpeg H.264
# ---------------------------------------------------------------------------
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
    html_file = Path(html_path).resolve()
    out_file = Path(out_mp4).resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)

    fmt = str(capture_format or "jpeg").strip().lower()
    if fmt not in ("jpeg", "png"):
        fmt = "jpeg"
    input_codec = "mjpeg" if fmt == "jpeg" else "png"

    fps = max(15, min(60, int(fps)))
    duration = max(0.5, float(duration))
    num_frames = max(1, int(round(duration * fps)))

    page.goto(html_file.as_uri(), wait_until="load")
    page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "image2pipe",
        "-framerate", str(fps),
        "-vcodec", input_codec,
        "-i", "-",
        "-an",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-r", str(fps),
        "-movflags", "+faststart",
        str(out_file),
    ]

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    screenshot_kwargs: Dict[str, Any] = {
        "type": fmt,
        "animations": "disabled",
        "clip": {"x": 0, "y": 0, "width": width, "height": height},
    }
    if fmt == "jpeg":
        screenshot_kwargs["quality"] = 92

    pipe_error = None
    try:
        assert proc.stdin is not None
        for frame_idx in range(num_frames):
            t = frame_idx / float(fps)
            page.evaluate("(ts) => window.__setTime(ts)", t)
            frame_bytes = page.screenshot(**screenshot_kwargs)
            proc.stdin.write(frame_bytes)
    except BrokenPipeError as exc:
        pipe_error = exc
    finally:
        if proc.stdin and not proc.stdin.closed:
            try:
                proc.stdin.close()
            except BrokenPipeError:
                pass

    stderr_bytes = proc.stderr.read() if proc.stderr else b""
    ret = proc.wait()
    if ret != 0 or pipe_error is not None:
        err_msg = stderr_bytes.decode("utf-8", errors="replace").strip()
        raise RuntimeError(
            f"FFmpeg falló renderizando {out_file.name} (rc={ret}): {err_msg or pipe_error}"
        )
