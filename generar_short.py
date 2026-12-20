import asyncio
import html
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import edge_tts
import requests
from playwright.sync_api import sync_playwright

from render_html import build_scene_html, render_scene_video


# ---------------------------------------------------------------------------
# Configuración por variables de entorno / GitHub Secrets
# ---------------------------------------------------------------------------
TEMA = os.getenv("TEMA", "").strip()
ESTILO = os.getenv("ESTILO", "2D vectorial editorial con contornos definidos").strip()
CHAT_ID = os.getenv("CHAT_ID", "").strip()
SUBIR_YT = os.getenv("SUBIR_YT", "false").strip().lower() in ("1", "true", "yes", "si")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
GEMINI_SVG_MODEL = os.getenv("GEMINI_SVG_MODEL", "").strip() or GEMINI_MODEL
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite").strip()

TTS_VOICE = os.getenv("TTS_VOICE", "es-MX-JorgeNeural").strip() or "es-MX-JorgeNeural"
TTS_RATE = os.getenv("TTS_RATE", "+5%").strip() or "+5%"
FPS = max(15, min(60, int(os.getenv("FPS", "30"))))
WIDTH = int(os.getenv("WIDTH", "1080"))
HEIGHT = int(os.getenv("HEIGHT", "1920"))
CAPTURE_FORMAT = os.getenv("CAPTURE_FORMAT", "jpeg").strip().lower()
SCENE_TAIL_SEC = float(os.getenv("SCENE_TAIL_SEC", "0.26"))
MAX_SVG_WORKERS = max(1, min(3, int(os.getenv("MAX_SVG_WORKERS", "2"))))

YT_CLIENT_ID = os.getenv("YT_CLIENT_ID", "").strip()
YT_CLIENT_SECRET = os.getenv("YT_CLIENT_SECRET", "").strip()
YT_REFRESH_TOKEN = os.getenv("YT_REFRESH_TOKEN", "").strip()

OUT_DIR = Path("salida")
DEBUG_DIR = OUT_DIR / "debug"
AUDIO_DIR = OUT_DIR / "audio"
VIDEO_DIR = OUT_DIR / "video_scenes"


# ---------------------------------------------------------------------------
# Schema dinámico (8 a 9 escenas = ~48-55s, SIN límites fijos de escenarios u objetos)
# ---------------------------------------------------------------------------
PLAN_SCHEMA: Dict[str, Any] = {
    "type": "OBJECT",
    "required": [
        "titulo",
        "titulo_corto",
        "descripcion",
        "tags",
        "paleta",
        "escenarios",
        "personajes",
        "objetos",
        "escenas",
    ],
    "properties": {
        "titulo": {"type": "STRING", "description": "Título viral para YouTube Shorts en español con tildes y ñ."},
        "titulo_corto": {"type": "STRING", "description": "Etiqueta corta del tema para el HUD superior (max 28 chars)."},
        "descripcion": {"type": "STRING", "description": "Descripción breve en español con tildes y hashtags."},
        "tags": {"type": "ARRAY", "items": {"type": "STRING"}},
        "paleta": {
            "type": "OBJECT",
            "required": ["fondo_oscuro", "fondo_claro", "primario", "secundario", "acento"],
            "properties": {
                "fondo_oscuro": {"type": "STRING"},
                "fondo_claro": {"type": "STRING"},
                "primario": {"type": "STRING"},
                "secundario": {"type": "STRING"},
                "acento": {"type": "STRING"},
            },
        },
        "escenarios": {
            "type": "ARRAY",
            "description": "Lista dinámica de escenarios únicos creados específicamente para ESTA historia.",
            "items": {
                "type": "OBJECT",
                "required": ["id", "nombre", "descripcion_visual", "iluminacion"],
                "properties": {
                    "id": {"type": "STRING"},
                    "nombre": {"type": "STRING"},
                    "descripcion_visual": {"type": "STRING"},
                    "iluminacion": {"type": "STRING"},
                },
            },
        },
        "personajes": {
            "type": "ARRAY",
            "description": "Lista dinámica de personajes específicos de ESTA historia.",
            "items": {
                "type": "OBJECT",
                "required": ["id", "nombre", "tipo", "apariencia", "vestimenta", "colores_clave"],
                "properties": {
                    "id": {"type": "STRING"},
                    "nombre": {"type": "STRING"},
                    "tipo": {"type": "STRING", "enum": ["humanoide", "no_humanoide"]},
                    "apariencia": {"type": "STRING"},
                    "vestimenta": {"type": "STRING"},
                    "colores_clave": {"type": "ARRAY", "items": {"type": "STRING"}},
                },
            },
        },
        "objetos": {
            "type": "ARRAY",
            "description": "Lista dinámica de utilería exacta que pide la narración de ESTA historia.",
            "items": {
                "type": "OBJECT",
                "required": ["id", "nombre", "descripcion_visual", "colores_clave"],
                "properties": {
                    "id": {"type": "STRING"},
                    "nombre": {"type": "STRING"},
                    "descripcion_visual": {"type": "STRING"},
                    "colores_clave": {"type": "ARRAY", "items": {"type": "STRING"}},
                },
            },
        },
        "escenas": {
            "type": "ARRAY",
            "minItems": 8,
            "maxItems": 9,
            "description": "Exactamente 8 a 9 escenas para un Short completo de 48 a 55 segundos.",
            "items": {
                "type": "OBJECT",
                "required": [
                    "id",
                    "titulo_escena",
                    "escenario_id",
                    "narracion",
                    "texto_clave",
                    "dato_valor",
                    "dato_etiqueta",
                    "ambiente",
                    "transicion",
                    "camara",
                    "personajes_en_escena",
                    "objetos_en_escena",
                ],
                "properties": {
                    "id": {"type": "STRING"},
                    "titulo_escena": {"type": "STRING"},
                    "escenario_id": {"type": "STRING"},
                    "narracion": {"type": "STRING"},
                    "texto_clave": {"type": "STRING"},
                    "dato_valor": {"type": "STRING", "description": "Dato o cifra corta para tarjeta HUD (ej. '476 d.C.', '900+', '2 MITADES') o ''."},
                    "dato_etiqueta": {"type": "STRING", "description": "Subtítulo corto bajo dato_valor (max 22 chars) o ''."},
                    "ambiente": {
                        "type": "STRING",
                        "enum": ["dia", "noche", "atardecer", "interior", "dramatico", "neon", "estadio"],
                    },
                    "transicion": {"type": "STRING", "enum": ["corte", "fade", "flash", "zoom"]},
                    "camara": {
                        "type": "OBJECT",
                        "required": ["zoom_inicio", "zoom_fin", "pan_x_inicio", "pan_x_fin", "pan_y_inicio", "pan_y_fin", "sacudida"],
                        "properties": {
                            "zoom_inicio": {"type": "NUMBER"},
                            "zoom_fin": {"type": "NUMBER"},
                            "pan_x_inicio": {"type": "NUMBER"},
                            "pan_x_fin": {"type": "NUMBER"},
                            "pan_y_inicio": {"type": "NUMBER"},
                            "pan_y_fin": {"type": "NUMBER"},
                            "sacudida": {"type": "NUMBER"},
                        },
                    },
                    "personajes_en_escena": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "required": ["id", "x", "y", "escala", "voltear", "accion", "z_capa"],
                            "properties": {
                                "id": {"type": "STRING"},
                                "x": {"type": "NUMBER"},
                                "y": {"type": "NUMBER"},
                                "escala": {"type": "NUMBER"},
                                "voltear": {"type": "BOOLEAN"},
                                "accion": {
                                    "type": "STRING",
                                    "enum": [
                                        "idle",
                                        "hablar",
                                        "explicar",
                                        "caminar",
                                        "correr",
                                        "celebrar",
                                        "saltar",
                                        "patear",
                                        "senalar",
                                        "pensar",
                                        "triste",
                                        "solemne",
                                        "tension",
                                        "sorpresa",
                                        "heroico",
                                    ],
                                },
                                "z_capa": {"type": "STRING", "enum": ["detras", "medio", "frente"]},
                            },
                        },
                    },
                    "objetos_en_escena": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "required": ["id", "x", "y", "escala", "rotacion", "animacion", "z_capa", "etiqueta"],
                            "properties": {
                                "id": {"type": "STRING"},
                                "x": {"type": "NUMBER"},
                                "y": {"type": "NUMBER"},
                                "escala": {"type": "NUMBER"},
                                "rotacion": {"type": "NUMBER"},
                                "animacion": {
                                    "type": "STRING",
                                    "enum": [
                                        "estatico",
                                        "pop_in",
                                        "flotar",
                                        "girar",
                                        "rebotar",
                                        "pulsar",
                                        "sacudir",
                                        "entrar_izq",
                                        "entrar_der",
                                        "subir",
                                        "lanzar_arco",
                                        "caer",
                                    ],
                                },
                                "z_capa": {"type": "STRING", "enum": ["detras", "medio", "frente"]},
                                "etiqueta": {"type": "STRING"},
                            },
                        },
                    },
                },
            },
        },
    },
}


# ---------------------------------------------------------------------------
# Utilidad de estilo (evita polígonos rotos/escombros cuando el bot envía low_poly)
# ---------------------------------------------------------------------------
def enhance_style_prompt(raw_style: str) -> str:
    low = (raw_style or "").strip().lower()
    if "low" in low or "poly" in low:
        return (
            "Ilustración vectorial 2D limpia estilo documental / motion graphics moderno con planos "
            "geométricos cohesivos y contornos oscuros nítidos (#111827, stroke-width 4), "
            "luces/sombras planas bien definidas y anatomía sólida y unida (PROHIBIDO usar triángulos "
            "sueltos, polígonos rotos o escombros flotando)."
        )
    return (
        f"{raw_style}. Acabado vectorial 2D profesional estilo documental / motion graphics de alto "
        "contraste, contornos oscuros definidos (#111827), degradados suaves, formas sólidas y reconocibles "
        "(PROHIBIDO piezas sueltas o figuras abstractas sin sentido)."
    )


# ---------------------------------------------------------------------------
# Telegram helpers
# ---------------------------------------------------------------------------
def tg_notify(text: str) -> None:
    if not BOT_TOKEN or not CHAT_ID:
        print(f"[INFO] {text}")
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            json={"chat_id": CHAT_ID, "text": text[:4000], "disable_web_page_preview": True},
            timeout=20,
        )
    except Exception as exc:
        print(f"[WARN] No se pudo enviar mensaje a Telegram: {exc}")


def tg_send_video(video_path: Path, caption: str, duration: float) -> None:
    if not BOT_TOKEN or not CHAT_ID:
        print(f"[INFO] Video listo en {video_path} (sin BOT_TOKEN/CHAT_ID).")
        return
    with video_path.open("rb") as fh:
        resp = requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendVideo",
            data={
                "chat_id": CHAT_ID,
                "caption": caption[:1000],
                "supports_streaming": "true",
                "duration": str(int(round(duration))),
                "width": str(WIDTH),
                "height": str(HEIGHT),
            },
            files={"video": (video_path.name, fh, "video/mp4")},
            timeout=240,
        )
    if not resp.ok:
        raise RuntimeError(f"Error enviando video a Telegram ({resp.status_code}): {resp.text[:500]}")


# ---------------------------------------------------------------------------
# Gemini REST + reparación automática de JSON
# ---------------------------------------------------------------------------
def _extract_gemini_text(payload: Dict[str, Any]) -> str:
    candidates = payload.get("candidates") or []
    if not candidates:
        feedback = payload.get("promptFeedback") or {}
        raise RuntimeError(f"Gemini no devolvió candidatos. feedback={feedback}")
    content = candidates[0].get("content") or {}
    parts = content.get("parts") or []
    texts = [str(p.get("text", "")) for p in parts if isinstance(p, dict) and p.get("text")]
    out = "".join(texts).strip()
    if not out:
        raise RuntimeError(f"Respuesta vacía de Gemini. finishReason={candidates[0].get('finishReason')}")
    return out


def call_gemini(
    prompt: str,
    system_instruction: str = "",
    json_mode: bool = False,
    schema: Optional[Dict[str, Any]] = None,
    temperature: float = 0.7,
    max_tokens: int = 8192,
    preferred_model: Optional[str] = None,
) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("Falta GEMINI_API_KEY en las variables de entorno.")

    models: List[str] = []
    for m in (preferred_model, GEMINI_MODEL, GEMINI_FALLBACK_MODEL):
        if m and m not in models:
            models.append(m)

    last_err: Optional[Exception] = None
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        local_schema = schema
        gen_cfg: Dict[str, Any] = {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        }
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"
            if local_schema:
                gen_cfg["responseSchema"] = local_schema

        body: Dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg,
        }
        if system_instruction:
            body["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        for attempt in range(1, 4):
            try:
                resp = requests.post(
                    url,
                    headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"},
                    json=body,
                    timeout=120,
                )
                if resp.status_code in (429, 500, 502, 503, 504):
                    wait_s = 2.5 * attempt
                    print(f"[WARN] Gemini {model} HTTP {resp.status_code}, reintentando en {wait_s:.1f}s...")
                    time.sleep(wait_s)
                    last_err = RuntimeError(f"HTTP {resp.status_code}: {resp.text[:350]}")
                    continue
                if resp.status_code == 400 and local_schema and attempt == 1:
                    print(f"[WARN] responseSchema rechazado por {model}, reintentando solo con JSON mode...")
                    gen_cfg.pop("responseSchema", None)
                    body["generationConfig"] = gen_cfg
                    local_schema = None
                    continue
                if resp.status_code == 404:
                    print(f"[WARN] Modelo {model} no disponible (HTTP 404), probando siguiente...")
                    last_err = RuntimeError(f"Gemini {model} HTTP 404: {resp.text[:350]}")
                    break
                if not resp.ok:
                    raise RuntimeError(f"Gemini {model} HTTP {resp.status_code}: {resp.text[:500]}")
                return _extract_gemini_text(resp.json())
            except Exception as exc:
                last_err = exc
                if attempt < 3:
                    time.sleep(2.0 * attempt)
        print(f"[WARN] Pasando al siguiente modelo tras fallos con {model}.")
    raise RuntimeError(f"Todas las llamadas a Gemini fallaron: {last_err}")


def _escape_control_chars_in_strings(raw: str) -> str:
    out: List[str] = []
    in_str = False
    escaped = False
    for ch in raw:
        if escaped:
            out.append(ch)
            escaped = False
            continue
        if ch == "\\" and in_str:
            out.append(ch)
            escaped = True
            continue
        if ch == '"':
            out.append(ch)
            in_str = not in_str
            continue
        if in_str:
            if ch == "\n":
                out.append("\\n")
                continue
            if ch == "\r":
                out.append("\\r")
                continue
            if ch == "\t":
                out.append("\\t")
                continue
        out.append(ch)
    return "".join(out)


def parse_json_with_repair(raw_text: str) -> Dict[str, Any]:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        cleaned = cleaned[start : end + 1]

    candidates = [
        cleaned,
        re.sub(r",\s*([}\]])", r"\1", _escape_control_chars_in_strings(cleaned)),
    ]
    last_err: Optional[Exception] = None
    for cand in candidates:
        try:
            data = json.loads(cand)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError as exc:
            last_err = exc

    repair_prompt = (
        f"Repara este JSON inválido (error: {last_err}). Devuelve SOLO el JSON válido sin explicaciones:\n\n"
        f"{cleaned[:14000]}"
    )
    repaired_raw = call_gemini(repair_prompt, json_mode=True, schema=None, temperature=0.1, max_tokens=8192)
    rep = re.sub(r"^```(?:json)?\s*|\s*```$", "", repaired_raw.strip(), flags=re.IGNORECASE)
    s, e = rep.find("{"), rep.rfind("}")
    if s != -1 and e > s:
        rep = rep[s : e + 1]
    rep = re.sub(r",\s*([}\]])", r"\1", _escape_control_chars_in_strings(rep))
    return json.loads(rep)


def sanitize_id(raw_id: str, fallback: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_]+", "_", str(raw_id or "")).strip("_").lower()
    return slug[:40] or fallback


def _normalize_plan_refs(plan: Dict[str, Any]) -> Dict[str, Any]:
    esc_map: Dict[str, Dict[str, Any]] = {}
    for i, e in enumerate(plan.get("escenarios") or []):
        eid = sanitize_id(e.get("id"), f"esc_{i+1}")
        e["id"] = eid
        esc_map[eid] = e
    plan["escenarios"] = list(esc_map.values())

    char_map: Dict[str, Dict[str, Any]] = {}
    for i, c in enumerate(plan.get("personajes") or []):
        cid = sanitize_id(c.get("id"), f"char_{i+1}")
        c["id"] = cid
        char_map[cid] = c
    plan["personajes"] = list(char_map.values())

    obj_map: Dict[str, Dict[str, Any]] = {}
    for i, o in enumerate(plan.get("objetos") or []):
        oid = sanitize_id(o.get("id"), f"obj_{i+1}")
        o["id"] = oid
        obj_map[oid] = o
    plan["objetos"] = list(obj_map.values())

    first_esc = next(iter(esc_map.keys()), "")
    for idx, sc in enumerate(plan.get("escenas") or []):
        sc["id"] = sanitize_id(sc.get("id"), f"escena_{idx+1}")
        eid = sanitize_id(sc.get("escenario_id"), first_esc)
        sc["escenario_id"] = eid if eid in esc_map else first_esc
        sc["personajes_en_escena"] = [
            {**p, "id": sanitize_id(p.get("id"), "")}
            for p in (sc.get("personajes_en_escena") or [])
            if sanitize_id(p.get("id"), "") in char_map
        ]
        sc["objetos_en_escena"] = [
            {**o, "id": sanitize_id(o.get("id"), "")}
            for o in (sc.get("objetos_en_escena") or [])
            if sanitize_id(o.get("id"), "") in obj_map
        ]
    return plan


# ---------------------------------------------------------------------------
# Fase 1: Guion documental (8-9 escenas = ~48-55s) + assets 100% dinámicos
# ---------------------------------------------------------------------------
def generate_plan(tema: str, estilo_desc: str) -> Dict[str, Any]:
    system_prompt = (
        "Eres director creativo y guionista de YouTube Shorts documentales en español impecable. "
        "ORTOGRAFÍA OBLIGATORIA: usa siempre TODAS las tildes y la letra 'ñ' en cada campo "
        "(titulo, titulo_corto, narracion, texto_clave, dato_valor, dato_etiqueta, etiqueta). "
        "Ejemplos: 'año' (NUNCA 'ano'), 'caída', 'corrupción', 'economía', 'colapsó', 'más', 'invasión', 'presión'. "
        "VARIEDAD DINÁMICA TOTAL: jamás uses plantillas fijas; inventa exactamente los escenarios, personajes y objetos "
        "reales que exige la historia (ej. Cristiano Ronaldo -> estadio, camiseta #7, balón, Champions, botas; "
        "Imperio Romano -> Foro, Senado, monedas de plata/denarios, mapa del imperio dividido, corona de laurel, espada gladius, muralla)."
    )
    prompt = f"""Crea el plan completo en JSON para un YouTube Short documental vertical (1080x1920) de **48 a 55 segundos**.

TEMA: {tema}
ESTILO VISUAL: {estilo_desc}

REGLAS OBLIGATORIAS:
1. **CANTIDAD Y DURACIÓN**: Genera EXACTAMENTE **8 o 9 escenas**. Cada escena lleva entre **17 y 23 palabras** en "narracion" (total ~155 a 185 palabras para llegar a 48–55 segundos reales de voz).
2. **ASSETS DINÁMICOS SIN LÍMITE ARTIFICIAL**: Crea los escenarios (3 a 6), personajes (1 a 4) y objetos (6 a 14) específicos de ESTA historia.
3. **COHERENCIA VISUAL ESTRICTA**: Cada elemento concreto mencionado en la narración de una escena debe verse en pantalla (ej. si dice "monedas", incluye el objeto moneda en esa escena; si dice "el imperio se dividió en dos", incluye mapa dividido o dos mitades; si dice "Cristiano chutó el balón", incluye el balón y CR7 con camiseta #7).
4. **COHERENCIA EMOCIONAL**: En escenas tristes, de crisis, caída, derrota o cierre solemne, PROHIBIDO usar "celebrar" o "saltar". Usa "solemne", "triste", "pensar", "tension", "hablar", "explicar" o "senalar".
5. **COMPOSICIÓN LIMPIA (SIN AMONTONAR)**:
   - Personajes: x entre 22 y 78, y entre 75 y 83 (pies apoyados en el suelo), escala 0.85 a 1.15.
   - Objetos: x entre 18 y 82, y entre 34 y 60 (en el área media/superior, NUNCA tapando la entrepierna/pies de un personaje), escala 0.80 a 1.35, rotación entre -12 y 12.
   - Si usas "animacion": "girar" o "lanzar_arco", deja "etiqueta": "".
   - Máximo 1 o 2 personajes y 1 a 3 objetos por escena para que se vea limpio y cinematográfico.
6. **HUD DOCUMENTAL**:
   - "titulo_corto": 2 a 4 palabras para la esquina superior izquierda.
   - "texto_clave": título breve de la etapa (2 a 4 palabras) para el banner superior amarillo.
   - "dato_valor" y "dato_etiqueta": incluye dato real/clave en al menos 5 de las 8-9 escenas (ej. "476 d.C." / "CAÍDA DE OCCIDENTE", "2 MITADES" / "IMPERIO DIVIDIDO", "500+" / "AÑOS DE IMPERIO"). En las demás deja "".
7. **PALETA**: Fondo oscuro/claro contrastado y colores ricos acordes al tema (el amarillo #FFD60A lo gestiona el HUD automáticamente).
8. Devuelve SOLO JSON válido."""

    raw = call_gemini(
        prompt=prompt,
        system_instruction=system_prompt,
        json_mode=True,
        schema=PLAN_SCHEMA,
        temperature=0.72,
        max_tokens=8192,
    )
    plan = _normalize_plan_refs(parse_json_with_repair(raw))

    escenas = plan.get("escenas") or []
    total_words = sum(len(str(sc.get("narracion") or "").split()) for sc in escenas)
    if len(escenas) < 8 or total_words < 130:
        print(f"[WARN] Plan corto ({len(escenas)} escenas, {total_words} palabras). Solicitando expansión a 8-9 escenas...")
        expand_prompt = (
            f"Este plan quedó demasiado corto ({len(escenas)} escenas, {total_words} palabras). "
            f"Expándelo para que tenga EXACTAMENTE **9 escenas** y **160 a 185 palabras** totales en narración "
            f"(17 a 22 palabras por escena) manteniendo todos los assets, añadiendo los objetos faltantes que mencione la narración, "
            f"respetando tildes y 'ñ' ('año', nunca 'ano'), y añadiendo dato_valor/dato_etiqueta donde sume valor documental.\n\n"
            f"PLAN ACTUAL:\n{json.dumps(plan, ensure_ascii=False)}"
        )
        raw2 = call_gemini(
            prompt=expand_prompt,
            system_instruction=system_prompt,
            json_mode=True,
            schema=PLAN_SCHEMA,
            temperature=0.65,
            max_tokens=8192,
        )
        plan2 = _normalize_plan_refs(parse_json_with_repair(raw2))
        if len(plan2.get("escenas") or []) >= len(escenas):
            plan = plan2

    if not plan.get("escenas"):
        raise RuntimeError("El plan generado no contiene escenas.")
    return plan


# ---------------------------------------------------------------------------
# Fase 2: Fábrica SVG con control de calidad, anatomía unida y data-pivot
# ---------------------------------------------------------------------------
def _extract_svg(raw: str) -> str:
    txt = re.sub(r"```(?:svg|xml|html)?", "", raw, flags=re.IGNORECASE).replace("```", "")
    start = txt.lower().find("<svg")
    end = txt.lower().rfind("</svg>")
    if start == -1 or end == -1 or end <= start:
        return ""
    return txt[start : end + 6].strip()


def _normalize_root_svg(svg: str, viewbox: str, preserve_aspect: str, allow_overflow: bool) -> str:
    def repl(match: re.Match[str]) -> str:
        attrs = match.group(1)
        attrs = re.sub(r'\s+(?:width|height|preserveAspectRatio|overflow)\s*=\s*(["\']).*?\1', "", attrs, flags=re.IGNORECASE)
        extra = f' width="100%" height="100%" preserveAspectRatio="{preserve_aspect}"'
        if allow_overflow:
            extra += ' overflow="visible"'
        if "xmlns=" not in attrs.lower():
            extra += ' xmlns="http://www.w3.org/2000/svg"'
        if "viewbox=" not in attrs.lower():
            extra += f' viewBox="{viewbox}"'
        return f"<svg{attrs}{extra}>"

    return re.sub(r"<svg\b([^>]*)>", repl, svg, count=1, flags=re.IGNORECASE)


def sanitize_and_scope_svg(
    raw: str,
    prefix: str,
    viewbox: str,
    preserve_aspect: str = "xMidYMid meet",
    allow_overflow: bool = False,
    kind: str = "objeto",
) -> Tuple[Optional[str], str]:
    svg = _extract_svg(raw)
    if not svg:
        return None, "No se encontró etiqueta <svg>...</svg>."

    svg = re.sub(r"<script\b[^>]*>.*?</script>", "", svg, flags=re.IGNORECASE | re.DOTALL)
    svg = re.sub(r"<foreignObject\b[^>]*>.*?</foreignObject>", "", svg, flags=re.IGNORECASE | re.DOTALL)
    svg = re.sub(r'\s+on[a-z]+\s*=\s*(["\']).*?\1', "", svg, flags=re.IGNORECASE)
    svg = re.sub(r'<image\b[^>]*href\s*=\s*["\']https?://[^>]*>', "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", svg)

    svg = _normalize_root_svg(svg, viewbox=viewbox, preserve_aspect=preserve_aspect, allow_overflow=allow_overflow)

    # Prefijar ids y referencias url(#...) / href="#..."
    raw_ids = sorted(set(re.findall(r'\bid\s*=\s*["\']([^"\']+)["\']', svg)), key=len, reverse=True)
    id_map = {old: f"{prefix}__{old}" for old in raw_ids if not old.startswith(f"{prefix}__")}

    if id_map:
        id_regex = re.compile(r'\bid\s*=\s*(["\'])([^"\']+)\1')
        svg = id_regex.sub(lambda m: f'id={m.group(1)}{id_map.get(m.group(2), m.group(2))}{m.group(1)}', svg)

        url_regex = re.compile(r'url\(\s*#\s*([^)\s"\']+)\s*\)')
        svg = url_regex.sub(lambda m: f'url(#{id_map.get(m.group(1), m.group(1))})', svg)

        href_regex = re.compile(r'((?:xlink:)?href\s*=\s*["\'])#([^"\']+)(["\'])', flags=re.IGNORECASE)
        svg = href_regex.sub(lambda m: f'{m.group(1)}#{id_map.get(m.group(2), m.group(2))}{m.group(3)}', svg)

    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        return None, f"XML inválido: {exc}"

    # Chequeo mínimo de riqueza visual (evita SVGs vacíos o pobres)
    shape_tags = {"path", "rect", "circle", "ellipse", "polygon", "polyline", "line"}
    shape_count = sum(1 for el in root.iter() if el.tag.split("}")[-1].lower() in shape_tags)
    min_shapes = 8 if kind in ("escenario", "personaje") else 5
    if shape_count < min_shapes:
        return None, f"SVG demasiado pobre ({shape_count} formas, mínimo {min_shapes})."

    return svg, ""


def _fallback_svg(kind: str, label: str, colors: List[str], paleta: Dict[str, str]) -> str:
    c1 = (colors[0] if len(colors) > 0 else paleta.get("primario")) or "#2563EB"
    c2 = (colors[1] if len(colors) > 1 else paleta.get("acento")) or "#FFD60A"
    bg_d = paleta.get("fondo_oscuro") or "#0E1629"
    bg_l = paleta.get("fondo_claro") or "#1F355E"
    txt = html.escape(label[:16])

    if kind == "escenario":
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920" width="100%" height="100%" preserveAspectRatio="xMidYMid slice">'
            f'<defs><linearGradient id="fb_sky" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{bg_d}"/><stop offset="100%" stop-color="{bg_l}"/></linearGradient></defs>'
            f'<g id="layer_sky"><rect width="1080" height="1920" fill="url(#fb_sky)"/></g>'
            f'<g id="layer_far"><path d="M0 1200 L220 1040 L480 1160 L780 990 L1080 1140 L1080 1920 L0 1920 Z" fill="{bg_d}" opacity="0.6"/></g>'
            f'<g id="layer_mid"><rect x="110" y="960" width="90" height="440" fill="{c1}" stroke="#111827" stroke-width="5"/><rect x="880" y="960" width="90" height="440" fill="{c1}" stroke="#111827" stroke-width="5"/></g>'
            f'<g id="layer_ground"><rect x="0" y="1380" width="1080" height="540" fill="#1E293B" stroke="#111827" stroke-width="4"/></g>'
            f'<g id="layer_fg"><rect x="0" y="1700" width="1080" height="220" fill="#0B1120" opacity="0.45"/></g>'
            f'</svg>'
        )
    if kind == "personaje":
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 560" width="100%" height="100%" overflow="visible">'
            f'<g id="left_leg" data-part="left_leg" data-pivot="152,360"><rect x="134" y="352" width="38" height="158" rx="18" fill="#1E293B" stroke="#111827" stroke-width="5"/><rect x="128" y="498" width="48" height="24" rx="10" fill="#451A03" stroke="#111827" stroke-width="5"/></g>'
            f'<g id="right_leg" data-part="right_leg" data-pivot="208,360"><rect x="188" y="352" width="38" height="158" rx="18" fill="#1E293B" stroke="#111827" stroke-width="5"/><rect x="184" y="498" width="48" height="24" rx="10" fill="#451A03" stroke="#111827" stroke-width="5"/></g>'
            f'<g id="left_arm" data-part="left_arm" data-pivot="118,214"><circle cx="118" cy="214" r="20" fill="{c1}" stroke="#111827" stroke-width="5"/><rect x="94" y="210" width="34" height="132" rx="16" fill="{c1}" stroke="#111827" stroke-width="5"/><circle cx="111" cy="346" r="16" fill="#E8BE9E" stroke="#111827" stroke-width="4"/></g>'
            f'<g id="right_arm" data-part="right_arm" data-pivot="242,214"><circle cx="242" cy="214" r="20" fill="{c1}" stroke="#111827" stroke-width="5"/><rect x="232" y="210" width="34" height="132" rx="16" fill="{c1}" stroke="#111827" stroke-width="5"/><circle cx="249" cy="346" r="16" fill="#E8BE9E" stroke="#111827" stroke-width="4"/></g>'
            f'<g id="torso" data-part="torso" data-pivot="180,358"><rect x="114" y="186" width="132" height="176" rx="34" fill="{c1}" stroke="#111827" stroke-width="6"/><rect x="114" y="314" width="132" height="22" fill="{c2}" stroke="#111827" stroke-width="4"/></g>'
            f'<g id="head" data-part="head" data-pivot="180,178"><circle cx="180" cy="116" r="60" fill="#E8BE9E" stroke="#111827" stroke-width="6"/>'
            f'<circle cx="158" cy="112" r="8" fill="#111827"/><circle cx="202" cy="112" r="8" fill="#111827"/>'
            f'<g id="mouth" data-part="mouth" data-pivot="180,142"><rect x="166" y="136" width="28" height="10" rx="5" fill="#7F1D1D"/></g></g>'
            f'</svg>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 260" width="100%" height="100%" overflow="visible">'
        f'<circle cx="130" cy="130" r="102" fill="{c1}" stroke="#111827" stroke-width="10"/>'
        f'<circle cx="130" cy="130" r="82" fill="none" stroke="{c2}" stroke-width="6"/>'
        f'<circle cx="98" cy="96" r="16" fill="#FFFFFF" opacity="0.22"/>'
        f'<path d="M90 165 L170 165" stroke="{c2}" stroke-width="8" stroke-linecap="round"/>'
        f'<text x="130" y="140" text-anchor="middle" font-size="26" font-weight="bold" fill="#FFFFFF">{txt}</text>'
        f'</svg>'
    )


def _generate_svg_with_retry(
    prompt: str,
    prefix: str,
    kind: str,
    label: str,
    colors: List[str],
    paleta: Dict[str, str],
    viewbox: str,
    preserve_aspect: str,
    allow_overflow: bool,
) -> str:
    sys_msg = (
        "Eres un ilustrador profesional de motion graphics 2D vectorial (estilo documental limpio, "
        "contornos oscuros definidos #111827, formas cerradas y bien proporcionadas). "
        "Devuelve ÚNICAMENTE código <svg>...</svg> válido y cerrado. "
        "PROHIBIDO Markdown, <script>, <foreignObject>, imágenes externas, piezas flotantes o escombros sueltos."
    )
    raw = call_gemini(
        prompt,
        system_instruction=sys_msg,
        temperature=0.45,
        max_tokens=8192,
        preferred_model=GEMINI_SVG_MODEL,
    )
    svg, err = sanitize_and_scope_svg(raw, prefix, viewbox, preserve_aspect, allow_overflow, kind=kind)
    if svg:
        return svg

    print(f"[WARN] SVG {prefix} rechazado ({err}), intentando reparación/mejora...")
    fix_prompt = (
        f"Este SVG falló validación ({err}). Rehaz o corrige el código devolviendo SOLO un <svg>...</svg> "
        f"completo, rico en detalle, bien proporcionado y con anatomía/formas cerradas:\n\n"
        f"PETICIÓN ORIGINAL:\n{prompt}\n\nINTENTO PREVIO:\n{raw[:8000]}"
    )
    raw2 = call_gemini(
        fix_prompt,
        system_instruction=sys_msg,
        temperature=0.25,
        max_tokens=8192,
        preferred_model=GEMINI_SVG_MODEL,
    )
    svg2, err2 = sanitize_and_scope_svg(raw2, prefix, viewbox, preserve_aspect, allow_overflow, kind=kind)
    if svg2:
        return svg2

    print(f"[WARN] Usando fallback geométrico para {prefix} ({err2}).")
    return _fallback_svg(kind, label, colors, paleta)


def generate_all_assets_svg(plan: Dict[str, Any], estilo_desc: str) -> Dict[str, Dict[str, str]]:
    paleta = plan.get("paleta") or {}
    paleta_str = json.dumps(paleta, ensure_ascii=False)
    result: Dict[str, Dict[str, str]] = {"escenarios": {}, "personajes": {}, "objetos": {}}

    tasks: List[Tuple[str, str, str, str, List[str], str, str, bool]] = []

    for esc in plan.get("escenarios") or []:
        eid = esc["id"]
        prompt = (
            f"Dibuja un escenario 2D vectorial arquitectónico y limpio en SVG.\n"
            f"TEMA: {TEMA}\nESTILO: {estilo_desc}\nPALETA: {paleta_str}\n"
            f"ESCENARIO: {esc.get('nombre')} — {esc.get('descripcion_visual')}\n"
            f"ILUMINACIÓN: {esc.get('iluminacion')}\n\n"
            f"REGLAS ESTRICTAS:\n"
            f"- viewBox=\"0 0 1080 1920\" exacto.\n"
            f"- Capas en este orden: <g id=\"layer_sky\">, <g id=\"layer_far\">, <g id=\"layer_mid\">, <g id=\"layer_ground\">, <g id=\"layer_fg\">.\n"
            f"- Línea de suelo sólida y clara desde y=1380 hasta y=1920.\n"
            f"- Arquitectura fiel y ordenada (columnas simétricas, arcos, gradas, líneas de cancha, montañas en capas suaves). "
            f"PROHIBIDO rocas/bloques flotando en el cielo o basura suelta."
        )
        tasks.append(("escenarios", eid, prompt, esc.get("nombre", eid), [], "0 0 1080 1920", "xMidYMid slice", False))

    for ch in plan.get("personajes") or []:
        cid = ch["id"]
        es_humano = ch.get("tipo", "humanoide") == "humanoide"
        colores = [str(c) for c in (ch.get("colores_clave") or [])]
        if es_humano:
            rig_req = (
                "- PROPORCIONES EXACTAS dentro de viewBox=\"0 0 360 560\" (personaje centrado en x=180):\n"
                "  * Cabeza: centro (180, 120), radio ~56, rostro COMPLETO con ojos expresivos visibles, cejas y <g id=\"mouth\" data-part=\"mouth\">.\n"
                "  * Torso: x=118..242, y=184..358 (incluye ropa, armadura o camiseta con escudo/número si aplica).\n"
                "  * Brazo izquierdo (lado izq pantalla): empieza SOLDADO al hombro en (122, 206) con un círculo de hombro y baja hasta y~345 con mano.\n"
                "  * Brazo derecho (lado der pantalla): empieza SOLDADO al hombro en (238, 206) con un círculo de hombro y baja hasta y~345 con mano.\n"
                "  * Pierna izquierda: x=136..172, y=350..520 con zapato/bota apoyado en y=525.\n"
                "  * Pierna derecha: x=188..224, y=350..520 con zapato/bota apoyado en y=525.\n"
                "- Usa estos grupos EXACTOS con data-pivot en la articulación real:\n"
                "  <g id=\"left_leg\" data-part=\"left_leg\" data-pivot=\"154,358\">\n"
                "  <g id=\"right_leg\" data-part=\"right_leg\" data-pivot=\"206,358\">\n"
                "  <g id=\"left_arm\" data-part=\"left_arm\" data-pivot=\"122,206\">\n"
                "  <g id=\"right_arm\" data-part=\"right_arm\" data-pivot=\"238,206\">\n"
                "  <g id=\"torso\" data-part=\"torso\" data-pivot=\"180,358\">\n"
                "  <g id=\"head\" data-part=\"head\" data-pivot=\"180,178\"> (con <g id=\"mouth\" data-part=\"mouth\" data-pivot=\"180,142\"> dentro).\n"
                "- Todos los brazos/piernas deben ir VERTICALES junto al cuerpo y CONECTADOS al torso (sin huecos). Usa contorno #111827 stroke-width=\"5\"."
            )
        else:
            rig_req = (
                "- Agrupa el cuerpo principal en <g id=\"torso\" data-part=\"torso\" data-pivot=\"180,420\"> "
                "y si tiene cabeza/rostro en <g id=\"head\" data-part=\"head\" data-pivot=\"180,220\"> dentro de viewBox=\"0 0 360 560\"."
            )
        prompt = (
            f"Dibuja un personaje 2D vectorial de cuerpo completo, de frente, muy bien proporcionado.\n"
            f"TEMA: {TEMA}\nESTILO: {estilo_desc}\n"
            f"PERSONAJE: {ch.get('nombre')}\n"
            f"APARIENCIA: {ch.get('apariencia')}\n"
            f"VESTIMENTA: {ch.get('vestimenta')}\n"
            f"COLORES CLAVE: {', '.join(colores)}\n\n"
            f"REQUISITOS OBLIGATORIOS:\n"
            f"- Fondo 100% transparente (NO dibujes rectángulo de fondo).\n"
            f"{rig_req}\n"
            f"- Si lleva casco o gorra, NUNCA tapes los ojos ni las cejas."
        )
        tasks.append(("personajes", cid, prompt, ch.get("nombre", cid), colores, "0 0 360 560", "xMidYMid meet", True))

    for obj in plan.get("objetos") or []:
        oid = obj["id"]
        colores = [str(c) for c in (obj.get("colores_clave") or [])]
        prompt = (
            f"Dibuja un objeto/utilería 2D vectorial icónico, limpio, muy detallado y reconocible al instante.\n"
            f"TEMA: {TEMA}\nESTILO: {estilo_desc}\n"
            f"OBJETO: {obj.get('nombre')}\n"
            f"DESCRIPCIÓN: {obj.get('descripcion_visual')}\n"
            f"COLORES CLAVE: {', '.join(colores)}\n\n"
            f"REQUISITOS:\n"
            f"- viewBox=\"0 0 260 260\", centrado en (130, 130) ocupando ~76% del lienzo.\n"
            f"- Fondo 100% transparente (NO dibujes fondo cuadrado).\n"
            f"- Contornos limpios (#111827, stroke-width 5 a 7), sombreado y brillos. "
            f"Detalles reales y fieles (ej. moneda: canto dorado/plateado, perfil/grabado central, brillo; "
            f"balón: pentágonos negros bien trazados; camiseta #7: cuello, mangas y número '7' nítido; "
            f"corona de laurel: hojas ordenadas en arco simétrico)."
        )
        tasks.append(("objetos", oid, prompt, obj.get("nombre", oid), colores, "0 0 260 260", "xMidYMid meet", True))

    print(f"[INFO] Generando {len(tasks)} SVGs ({len(plan['escenarios'])} escenarios, {len(plan['personajes'])} personajes, {len(plan['objetos'])} objetos)...")

    def _run_task(task: Tuple[str, str, str, str, List[str], str, str, bool]) -> Tuple[str, str, str]:
        bucket, asset_id, prompt, label, colors, vb, par, ov = task
        kind = bucket[:-1] if bucket.endswith("s") else bucket
        prefix = f"{kind[:3]}_{asset_id}"
        svg = _generate_svg_with_retry(prompt, prefix, kind, label, colors, paleta, vb, par, ov)
        return bucket, asset_id, svg

    with ThreadPoolExecutor(max_workers=MAX_SVG_WORKERS) as pool:
        futures = [pool.submit(_run_task, t) for t in tasks]
        for fut in as_completed(futures):
            bucket, asset_id, svg = fut.result()
            result[bucket][asset_id] = svg
            (DEBUG_DIR / f"{bucket}_{asset_id}.svg").write_text(svg, encoding="utf-8")

    return result


# ---------------------------------------------------------------------------
# Fase 3: Voz edge-tts + alineación a palabras originales con tildes/ñ
# ---------------------------------------------------------------------------
def _probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return max(0.0, float(out))


async def _synth_edge_tts(text: str, out_mp3: Path, voice: str, rate: str) -> List[Dict[str, Any]]:
    try:
        comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, boundary="WordBoundary")
    except TypeError:
        comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)

    word_events: List[Dict[str, Any]] = []
    with out_mp3.open("wb") as audio_file:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_file.write(chunk["data"])
            elif ctype == "WordBoundary":
                start = float(chunk.get("offset", 0)) / 10_000_000.0
                dur = float(chunk.get("duration", 0)) / 10_000_000.0
                word_txt = str(chunk.get("text", "")).strip()
                if word_txt:
                    word_events.append({"word": word_txt, "start": round(start, 4), "end": round(start + max(0.05, dur), 4)})
    return word_events


def _distribute_words_fallback(text: str, speech_duration: float) -> List[Dict[str, Any]]:
    words = [w for w in text.split() if w.strip()]
    if not words:
        return []
    total_chars = max(1, sum(len(w) for w in words))
    cur = 0.0
    out: List[Dict[str, Any]] = []
    for w in words:
        wd = speech_duration * (len(w) / float(total_chars))
        out.append({"word": w, "start": round(cur, 4), "end": round(cur + max(0.06, wd), 4)})
        cur += wd
    return out


def _align_word_timings(orig_text: str, raw_events: List[Dict[str, Any]], speech_duration: float) -> List[Dict[str, Any]]:
    orig_words = [w.strip() for w in orig_text.split() if w.strip()]
    if not orig_words:
        return []
    if not raw_events:
        return _distribute_words_fallback(orig_text, speech_duration)
    # Si coincide en cantidad, conservamos ortografía/tildes exactas de orig_words
    if len(raw_events) == len(orig_words):
        return [
            {"word": orig_words[i], "start": raw_events[i]["start"], "end": raw_events[i]["end"]}
            for i in range(len(orig_words))
        ]
    return raw_events


def synthesize_scene_audio(text: str, idx: int) -> Tuple[Path, float, List[Dict[str, Any]]]:
    mp3_path = AUDIO_DIR / f"scene_{idx:02d}.mp3"
    wav_path = AUDIO_DIR / f"scene_{idx:02d}.wav"
    clean_text = text.strip()

    if not clean_text:
        exact_dur = 2.0
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                "-t", f"{exact_dur:.6f}", "-c:a", "pcm_s16le", str(wav_path),
            ],
            check=True,
        )
        return wav_path, exact_dur, []

    raw_events = asyncio.run(_synth_edge_tts(clean_text, mp3_path, TTS_VOICE, TTS_RATE))
    speech_dur = _probe_duration(mp3_path)
    word_events = _align_word_timings(clean_text, raw_events, speech_dur)

    raw_total = max(1.5, speech_dur + SCENE_TAIL_SEC)
    num_frames = max(1, int(round(raw_total * FPS)))
    exact_dur = num_frames / float(FPS)

    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(mp3_path),
            "-af", f"apad=whole_dur={exact_dur:.6f}",
            "-t", f"{exact_dur:.6f}",
            "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
            str(wav_path),
        ],
        check=True,
    )
    return wav_path, exact_dur, word_events


# ---------------------------------------------------------------------------
# Fase 4: Concatenación maestra (video copy + WAV -> un solo AAC + loudnorm)
# ---------------------------------------------------------------------------
def build_final_mp4(scene_mp4s: List[Path], scene_wavs: List[Path], out_mp4: Path) -> None:
    vid_list = OUT_DIR / "concat_video.txt"
    aud_list = OUT_DIR / "concat_audio.txt"
    merged_vid = OUT_DIR / "merged_video.mp4"
    merged_wav = OUT_DIR / "merged_audio.wav"

    vid_list.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in scene_mp4s), encoding="utf-8")
    aud_list.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in scene_wavs), encoding="utf-8")

    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(vid_list), "-c:v", "copy", str(merged_vid)],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(aud_list), "-c:a", "pcm_s16le", str(merged_wav)],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(merged_vid),
            "-i", str(merged_wav),
            "-af", "loudnorm=I=-15:TP=-1.5:LRA=11",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            "-shortest",
            "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )

    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    if size_mb > 47.0:
        print(f"[WARN] MP4 pesa {size_mb:.1f} MB; recomprimiendo para límite Telegram...")
        compact = OUT_DIR / "short_compact.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(out_mp4),
                "-c:v", "libx264", "-preset", "fast", "-crf", "26", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "96k",
                "-movflags", "+faststart",
                str(compact),
            ],
            check=True,
        )
        compact.replace(out_mp4)


# ---------------------------------------------------------------------------
# Subida opcional a YouTube vía OAuth2 refresh token
# ---------------------------------------------------------------------------
def upload_to_youtube(video_path: Path, plan: Dict[str, Any]) -> Optional[str]:
    if not (YT_CLIENT_ID and YT_CLIENT_SECRET and YT_REFRESH_TOKEN):
        print("[INFO] Sin credenciales de YouTube configuradas; omitiendo subida.")
        return None

    token_resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": YT_CLIENT_ID,
            "client_secret": YT_CLIENT_SECRET,
            "refresh_token": YT_REFRESH_TOKEN,
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    if not token_resp.ok:
        raise RuntimeError(f"No se pudo renovar token OAuth de YouTube: {token_resp.text[:300]}")
    access_token = token_resp.json()["access_token"]

    title = str(plan.get("titulo") or TEMA)[:95]
    if "#shorts" not in title.lower():
        title = f"{title} #Shorts"[:100]
    description = str(plan.get("descripcion") or TEMA)[:4500]
    tags = [str(t)[:30] for t in (plan.get("tags") or [])][:12]

    init_resp = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(video_path.stat().st_size),
            "X-Upload-Content-Type": "video/mp4",
        },
        json={
            "snippet": {
                "title": title,
                "description": description,
                "tags": tags,
                "categoryId": "24",
                "defaultLanguage": "es",
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
            },
        },
        timeout=30,
    )
    if not init_resp.ok:
        raise RuntimeError(f"Fallo inicio de subida a YouTube: {init_resp.text[:400]}")

    upload_url = init_resp.headers.get("Location")
    if not upload_url:
        raise RuntimeError("YouTube no devolvió Location para resumable upload.")

    with video_path.open("rb") as fh:
        put_resp = requests.put(
            upload_url,
            headers={"Content-Type": "video/mp4"},
            data=fh,
            timeout=300,
        )
    if not put_resp.ok:
        raise RuntimeError(f"Fallo subida de video a YouTube: {put_resp.text[:400]}")
    vid_id = put_resp.json().get("id")
    return f"https://youtube.com/shorts/{vid_id}" if vid_id else None


# ---------------------------------------------------------------------------
# Flujo principal
# ---------------------------------------------------------------------------
def main() -> None:
    if not TEMA:
        raise RuntimeError("La variable TEMA es obligatoria.")

    for d in (OUT_DIR, DEBUG_DIR, AUDIO_DIR, VIDEO_DIR):
        d.mkdir(parents=True, exist_ok=True)

    estilo_desc = enhance_style_prompt(ESTILO)
    tg_notify(
        f"🎬 Generando Short sobre:\n{TEMA}\nEstilo solicitado: {ESTILO}\n"
        f"Modelo plan: {GEMINI_MODEL} | SVG: {GEMINI_SVG_MODEL}\n\n"
        f"Fase 1/4: Guion (8-9 escenas) y assets dinámicos..."
    )
    plan = generate_plan(TEMA, estilo_desc)
    (DEBUG_DIR / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    n_esc = len(plan.get("escenarios") or [])
    n_chr = len(plan.get("personajes") or [])
    n_obj = len(plan.get("objetos") or [])
    n_scenes = len(plan.get("escenas") or [])
    tg_notify(f"🎨 Fase 2/4: Dibujando {n_esc} escenarios, {n_chr} personajes y {n_obj} objetos SVG ({n_scenes} escenas)...")
    assets_svg = generate_all_assets_svg(plan, estilo_desc)

    tg_notify("🔊 Fase 3/4: Sintetizando voz y subtítulos sincronizados...")
    escenas = plan["escenas"]
    scene_audio_info: List[Tuple[Path, float, List[Dict[str, Any]]]] = []
    total_duration = 0.0
    for i, sc in enumerate(escenas, start=1):
        wav_path, dur, words = synthesize_scene_audio(str(sc.get("narracion") or ""), i)
        scene_audio_info.append((wav_path, dur, words))
        total_duration += dur

    tg_notify(f"🖥️ Fase 4/4: Renderizando {len(escenas)} escenas ({total_duration:.1f}s @ {FPS} FPS)...")
    scene_mp4s: List[Path] = []
    scene_wavs: List[Path] = []
    elapsed = 0.0

    with sync_playwright() as p:
        browser = p.chromium.launch(
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu-sandbox",
            ]
        )
        context = browser.new_context(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        page = context.new_page()

        try:
            for i, (sc, (wav_path, dur, words)) in enumerate(zip(escenas, scene_audio_info), start=1):
                html_str = build_scene_html(
                    scene=sc,
                    plan=plan,
                    assets_svg=assets_svg,
                    word_timings=words,
                    scene_duration=dur,
                    total_duration=total_duration,
                    elapsed_before=elapsed,
                    scene_index=i,
                    scene_count=len(escenas),
                    width=WIDTH,
                    height=HEIGHT,
                )
                html_path = DEBUG_DIR / f"scene_{i:02d}.html"
                html_path.write_text(html_str, encoding="utf-8")

                out_mp4 = VIDEO_DIR / f"scene_{i:02d}.mp4"
                print(f"[INFO] Renderizando escena {i}/{len(escenas)} ({dur:.2f}s)...")
                render_scene_video(
                    page=page,
                    html_path=html_path,
                    out_mp4=out_mp4,
                    duration=dur,
                    fps=FPS,
                    width=WIDTH,
                    height=HEIGHT,
                    capture_format=CAPTURE_FORMAT,
                )
                scene_mp4s.append(out_mp4)
                scene_wavs.append(wav_path)
                elapsed += dur
        finally:
            context.close()
            browser.close()

    final_mp4 = OUT_DIR / "short_final.mp4"
    build_final_mp4(scene_mp4s, scene_wavs, final_mp4)

    caption = f"🔥 {plan.get('titulo', TEMA)}\n\n{plan.get('descripcion', '')}"
    yt_url: Optional[str] = None
    if SUBIR_YT:
        try:
            yt_url = upload_to_youtube(final_mp4, plan)
            if yt_url:
                caption += f"\n\n📺 YouTube: {yt_url}"
        except Exception as exc:
            caption += f"\n\n⚠️ No se pudo subir a YouTube: {str(exc)[:220]}"

    tg_send_video(final_mp4, caption, total_duration)
    print(f"[OK] Short completado: {final_mp4} ({final_mp4.stat().st_size / (1024*1024):.2f} MB, {total_duration:.2f}s)")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        err_txt = f"❌ Error generando el Short:\n{type(exc).__name__}: {str(exc)[:800]}"
        print(err_txt, file=sys.stderr)
        tg_notify(err_txt)
        sys.exit(1)
