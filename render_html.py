"""Pipeline completo para Shorts 3D Low-Poly Crepuscular (@pingucuriosso).

Fases:
1. Guion viral + biblia visual 3D consistente + icono_en por escena (Gemini REST).
2. Generación de imágenes 3D verticales con IA gratuita (Cloudflare FLUX / Pollinations / HF / AI Horde / respaldo procedural) + iconos vectoriales limpios gratis (Iconify).
3. Voz neuronal gratuita (edge-tts) + cama musical crepuscular y SFX procedurales (sin copyright).
4. Render 2.5D cinematográfico (Ken Burns + paralaje + partículas + icono flotante + subtítulos blancos minimalistas) y mezcla FFmpeg.
"""

from __future__ import annotations

import asyncio
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.parse
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import edge_tts
import requests
from playwright.sync_api import sync_playwright

from audio_fx import generate_ambient_and_sfx
from image_gen import generate_scene_images
from render_html import build_scene_html, render_scene_video


# ---------------------------------------------------------------------------
# Configuración por variables de entorno / GitHub Secrets
# ---------------------------------------------------------------------------
RAW_TEMA = os.getenv("TEMA", "").strip()
ESTILO = os.getenv("ESTILO", "3D low-poly crepuscular").strip()
CHAT_ID = os.getenv("CHAT_ID", "").strip()
SUBIR_YT = os.getenv("SUBIR_YT", "false").strip().lower() in ("1", "true", "yes", "si")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "").strip()

TTS_VOICE = os.getenv("TTS_VOICE", "es-MX-JorgeNeural").strip() or "es-MX-JorgeNeural"
TTS_RATE = os.getenv("TTS_RATE", "+3%").strip() or "+3%"
FPS = max(15, min(60, int(os.getenv("FPS", "30"))))
WIDTH = int(os.getenv("WIDTH", "1080"))
HEIGHT = int(os.getenv("HEIGHT", "1920"))
CAPTURE_FORMAT = os.getenv("CAPTURE_FORMAT", "jpeg").strip().lower()
SCENE_TAIL_SEC = float(os.getenv("SCENE_TAIL_SEC", "0.28"))
SUBTITLE_POSITION = os.getenv("SUBTITLE_POSITION", "top").strip().lower()
AMBIENT_VOLUME = float(os.getenv("AMBIENT_VOLUME", "0.62"))

YT_CLIENT_ID = os.getenv("YT_CLIENT_ID", "").strip()
YT_CLIENT_SECRET = os.getenv("YT_CLIENT_SECRET", "").strip()
YT_REFRESH_TOKEN = os.getenv("YT_REFRESH_TOKEN", "").strip()

OUT_DIR = Path("salida")
DEBUG_DIR = OUT_DIR / "debug"
IMG_DIR = DEBUG_DIR / "images"
AUDIO_DIR = OUT_DIR / "audio"
VIDEO_DIR = OUT_DIR / "video_scenes"

AUTO_TOPICS = [
    "Por qué los osos polares en realidad tienen la piel negra y no blanca",
    "El bosque sumergido que lleva mil años intacto bajo un lago helado",
    "El día en que el cielo se oscureció durante dieciocho meses en el año 536",
    "Por qué los lobos cambiaron el curso completo de los ríos en Yellowstone",
    "El misterioso cráter en Siberia que no deja de crecer cada verano",
    "Cómo los árboles se comunican y se ayudan bajo tierra en plena oscuridad",
    "La isla donde solo viven cientos de zorros y nadie puede quedarse a dormir",
    "El sonido inexplicable captado en el punto más profundo del océano",
]

AMBIENTES_VALIDOS = ("crepusculo", "noche", "atardecer", "misterio", "bosque", "oceano", "fuego", "nieve")
CAMARAS_VALIDAS = ("zoom_in", "zoom_out", "pan_izq", "pan_der", "drift_up", "dolly_tilt")
PARTICULAS_VALIDAS = ("estrellas", "luciernagas", "nieve", "brasas", "polvo", "burbujas", "ninguna")
TRANSICIONES_VALIDAS = ("crossfade", "zoom_blur", "fade_dark", "flash_soft")
SFX_VALIDOS = ("whoosh", "boom", "sparkle", "wind", "none")

PLAN_SCHEMA: Dict[str, Any] = {
    "type": "OBJECT",
    "required": [
        "titulo",
        "descripcion",
        "tags",
        "estilo_visual_en",
        "protagonista_en",
        "ambiente_principal",
        "escenas",
    ],
    "properties": {
        "titulo": {"type": "STRING"},
        "descripcion": {"type": "STRING"},
        "tags": {"type": "ARRAY", "items": {"type": "STRING"}},
        "estilo_visual_en": {
            "type": "STRING",
            "description": "Shared English visual style bible for ALL 8 3D low-poly twilight images.",
        },
        "protagonista_en": {
            "type": "STRING",
            "description": "Consistent English visual description of the main 3D subject/character (fur/material/colors/silhouette).",
        },
        "ambiente_principal": {"type": "STRING", "enum": list(AMBIENTES_VALIDOS)},
        "escenas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "required": [
                    "narracion",
                    "prompt_imagen_en",
                    "icono_en",
                    "ambiente",
                    "movimiento_camara",
                    "particulas",
                    "transicion",
                    "dato_superior",
                    "efecto_sonido",
                ],
                "properties": {
                    "narracion": {"type": "STRING"},
                    "prompt_imagen_en": {"type": "STRING"},
                    "icono_en": {
                        "type": "STRING",
                        "description": "1-2 simple English words for Iconify icon search (e.g. 'bear', 'tree', 'shield', 'gamepad', 'skull', 'mountain').",
                    },
                    "ambiente": {"type": "STRING", "enum": list(AMBIENTES_VALIDOS)},
                    "movimiento_camara": {"type": "STRING", "enum": list(CAMARAS_VALIDAS)},
                    "particulas": {"type": "STRING", "enum": list(PARTICULAS_VALIDAS)},
                    "transicion": {"type": "STRING", "enum": list(TRANSICIONES_VALIDAS)},
                    "dato_superior": {"type": "STRING"},
                    "efecto_sonido": {"type": "STRING", "enum": list(SFX_VALIDOS)},
                },
            },
        },
    },
}


# ---------------------------------------------------------------------------
# Iconos vectoriales gratis (Iconify, sin API key)
# ---------------------------------------------------------------------------
def fetch_iconify_svg(query: str, color: str = "#FFFFFF") -> str:
    """Busca y descarga un icono SVG limpio y gratuito desde Iconify."""
    q_clean = re.sub(r"[^a-zA-Z0-9\s-]", "", (query or "").strip()).strip()
    if not q_clean:
        return ""
    candidates = [q_clean]
    if " " in q_clean:
        candidates.append(q_clean.split()[0])
    for term in candidates:
        try:
            q = urllib.parse.quote(term)
            search_url = f"https://api.iconify.design/search?query={q}&limit=1"
            r = requests.get(search_url, timeout=8)
            if not r.ok:
                continue
            icons = r.json().get("icons") or []
            if not icons:
                continue
            icon_name = icons[0]
            if ":" not in icon_name:
                continue
            prefix, name = icon_name.split(":", 1)
            svg_color = urllib.parse.quote(color)
            svg_url = f"https://api.iconify.design/{prefix}/{name}.svg?color={svg_color}&width=220&height=220"
            s = requests.get(svg_url, timeout=8)
            if s.ok and "<svg" in s.text:
                return s.text.strip()
        except Exception as exc:
            print(f"[WARN] Iconify falló para '{term}': {exc}")
    return ""


def _sanitize_dato_superior(raw: str) -> str:
    val = str(raw or "").strip()[:26]
    low = val.lower()
    blocked = ("error 404", "404", "n/a", "none", "null", "undefined", "error:")
    if any(b in low for b in blocked):
        return ""
    return val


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
# Gemini REST + reparación de JSON
# ---------------------------------------------------------------------------
def _extract_gemini_text(payload: Dict[str, Any]) -> str:
    candidates = payload.get("candidates") or []
    if not candidates:
        raise RuntimeError(f"Gemini no devolvió candidatos. feedback={payload.get('promptFeedback')}")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    out = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict) and p.get("text")).strip()
    if not out:
        raise RuntimeError(f"Respuesta vacía de Gemini. finishReason={candidates[0].get('finishReason')}")
    return out


def call_gemini(
    prompt: str,
    system_instruction: str = "",
    json_mode: bool = False,
    schema: Optional[Dict[str, Any]] = None,
    temperature: float = 0.72,
    max_tokens: int = 8192,
) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("Falta GEMINI_API_KEY en las variables de entorno.")

    models: List[str] = []
    for m in (GEMINI_MODEL, GEMINI_FALLBACK_MODEL):
        if m and m not in models:
            models.append(m)

    last_err: Optional[Exception] = None
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        local_schema = schema
        gen_cfg: Dict[str, Any] = {"temperature": temperature, "maxOutputTokens": max_tokens}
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
                    print(f"[WARN] Gemini {model} HTTP {resp.status_code}, reintento en {wait_s:.1f}s...")
                    time.sleep(wait_s)
                    last_err = RuntimeError(f"HTTP {resp.status_code}: {resp.text[:300]}")
                    continue
                if resp.status_code == 400 and local_schema and attempt == 1:
                    print(f"[WARN] responseSchema rechazado por {model}, reintentando solo con JSON mode...")
                    gen_cfg.pop("responseSchema", None)
                    body["generationConfig"] = gen_cfg
                    local_schema = None
                    continue
                if resp.status_code == 404:
                    print(f"[WARN] Modelo {model} no disponible (404).")
                    last_err = RuntimeError(f"Gemini {model} HTTP 404: {resp.text[:300]}")
                    break
                if not resp.ok:
                    raise RuntimeError(f"Gemini {model} HTTP {resp.status_code}: {resp.text[:400]}")
                return _extract_gemini_text(resp.json())
            except Exception as exc:
                last_err = exc
                if attempt < 3:
                    time.sleep(2.0 * attempt)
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
        if in_str and ch in ("\n", "\r", "\t"):
            out.append({"\n": "\\n", "\r": "\\r", "\t": "\\t"}[ch])
            continue
        out.append(ch)
    return "".join(out)


def parse_json_with_repair(raw_text: str) -> Dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE)
    s, e = cleaned.find("{"), cleaned.rfind("}")
    if s != -1 and e > s:
        cleaned = cleaned[s : e + 1]
    for cand in (cleaned, re.sub(r",\s*([}\]])", r"\1", _escape_control_chars_in_strings(cleaned))):
        try:
            data = json.loads(cand)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    repaired = call_gemini(
        f"Repara este JSON y devuelve SOLO el JSON válido:\n\n{cleaned[:12000]}",
        json_mode=True,
        temperature=0.1,
        max_tokens=8192,
    )
    rep = re.sub(r"^```(?:json)?\s*|\s*```$", "", repaired.strip(), flags=re.IGNORECASE)
    s, e = rep.find("{"), rep.rfind("}")
    if s != -1 and e > s:
        rep = rep[s : e + 1]
    rep = re.sub(r",\s*([}\]])", r"\1", _escape_control_chars_in_strings(rep))
    return json.loads(rep)


# ---------------------------------------------------------------------------
# Fase 1: Guion narrativo + prompts 3D consistentes por escena
# ---------------------------------------------------------------------------
def _normalize_plan(plan: Dict[str, Any], tema: str) -> Dict[str, Any]:
    escenas_raw = plan.get("escenas") or []
    escenas: List[Dict[str, Any]] = []
    for idx, sc in enumerate(escenas_raw):
        if not isinstance(sc, dict):
            continue
        narr = str(sc.get("narracion") or "").strip()
        if not narr:
            continue
        amb = str(sc.get("ambiente") or plan.get("ambiente_principal") or "crepusculo").strip().lower()
        cam = str(sc.get("movimiento_camara") or CAMARAS_VALIDAS[idx % len(CAMARAS_VALIDAS)]).strip().lower()
        part = str(sc.get("particulas") or "estrellas").strip().lower()
        trans = str(sc.get("transicion") or "crossfade").strip().lower()
        sfx = str(sc.get("efecto_sonido") or ("boom" if idx == 0 else "whoosh")).strip().lower()
        escenas.append(
            {
                "narracion": narr,
                "prompt_imagen_en": str(sc.get("prompt_imagen_en") or narr).strip(),
                "icono_en": str(sc.get("icono_en") or "").strip()[:32],
                "ambiente": amb if amb in AMBIENTES_VALIDOS else "crepusculo",
                "movimiento_camara": cam if cam in CAMARAS_VALIDAS else CAMARAS_VALIDAS[idx % len(CAMARAS_VALIDAS)],
                "particulas": part if part in PARTICULAS_VALIDAS else "estrellas",
                "transicion": trans if trans in TRANSICIONES_VALIDAS else "crossfade",
                "dato_superior": _sanitize_dato_superior(sc.get("dato_superior") or ""),
                "efecto_sonido": sfx if sfx in SFX_VALIDOS else "whoosh",
            }
        )

    if not escenas:
        raise RuntimeError("Gemini no devolvió ninguna escena válida.")

    amb_main = str(plan.get("ambiente_principal") or escenas[0]["ambiente"]).strip().lower()
    return {
        "titulo": str(plan.get("titulo") or tema).strip(),
        "descripcion": str(plan.get("descripcion") or tema).strip(),
        "tags": [str(t).strip() for t in (plan.get("tags") or []) if str(t).strip()][:12],
        "estilo_visual_en": str(
            plan.get("estilo_visual_en")
            or "stylized 3D low-poly render, Blender Cycles aesthetic, faceted pine trees and layered mountain silhouettes, textured tactile 3D subject, soft volumetric twilight fog, cinematic depth of field"
        ).strip(),
        "protagonista_en": str(plan.get("protagonista_en") or "").strip(),
        "ambiente_principal": amb_main if amb_main in AMBIENTES_VALIDOS else "crepusculo",
        "escenas": escenas[:10],
    }


def generate_plan(tema: str) -> Dict[str, Any]:
    system_prompt = (
        "Eres director creativo de TikTok/YouTube Shorts virales estilo 'Inframundo 3D' (@pingucuriosso): "
        "historias inmersivas, misteriosas y visualmente fascinantes narradas con calma en español impecable. "
        "ORTOGRAFÍA OBLIGATORIA: usa siempre TODAS las tildes y la 'ñ' en cada texto en español "
        "(ej. 'TÁCTICA', 'PELIGRO', 'AÑO', 'CAÍDA', 'OCÉANO', 'MÁS', 'FRÍO'). "
        "Cada escena tiene un prompt en INGLÉS ultra visual para un generador de imágenes 3D estilizadas "
        "y un `icono_en` corto en inglés para buscar un icono vectorial limpio en Iconify."
    )
    prompt = f"""Crea el plan completo en JSON para un Short vertical (9:16) de **42 a 55 segundos** en estilo 3D low-poly crepuscular.

TEMA: {tema}
ESTILO ADICIONAL SOLICITADO: {ESTILO}

REGLAS OBLIGATORIAS:
1. **EXACTAMENTE 8 escenas** narrativas en español:
   - Escena 1: **GANCHO** magnético en los primeros 3 segundos (pregunta intrigante o dato impactante).
   - Escenas 2 a 7: desarrollo cinematográfico y progresivo con datos reales o detalles sorprendentes.
   - Escena 8: cierre memorable e inolvidable que invite a pensar o comentar.
   - Cada `narracion` debe tener **12 a 17 palabras** (natural, fluida, para leerse en voz baja y envolvente).
2. **CONTINUIDAD VISUAL 3D**:
   - `estilo_visual_en`: Biblia visual en inglés compartida por TODAS las imágenes (ej. "stylized 3D low-poly render, Blender Cycles aesthetic, textured tactile 3D character, faceted pine trees, layered distant mountain silhouettes, deep purple-to-warm-orange starry twilight sky, soft volumetric fog, rim lighting").
   - `protagonista_en`: Descripción física exacta en inglés del sujeto/personaje/criatura principal (color, pelaje/material, proporciones).
   - `prompt_imagen_en`: Prompt en **INGLÉS** para cada escena (varía ángulos: plano abierto, plano medio, primer plano, contrapicado, silueta épica). **PROHIBIDO** pedir texto, letras, carteles, números o logos dentro de la imagen.
   - `icono_en`: **1 o 2 palabras en INGLÉS** muy concretas que representen la acción u objeto clave de esa escena (ej. `"paw"`, `"tree"`, `"running"`, `"shield"`, `"skull"`, `"gamepad"`, `"battery"`, `"rocket"`, `"eye"`).
3. **DINÁMICA 2.5D**:
   - Alterna `movimiento_camara` entre `zoom_in`, `zoom_out`, `pan_izq`, `pan_der`, `drift_up`, `dolly_tilt` (nunca repitas el mismo dos escenas seguidas).
   - Elige `particulas` acorde a la escena: `estrellas`, `luciernagas`, `nieve`, `brasas`, `polvo`, `burbujas` o `ninguna`.
   - `efecto_sonido`: `boom` en el gancho/clímax, `sparkle` en revelaciones mágicas, `wind` en paisajes abiertos, `whoosh` en cortes suaves.
   - `dato_superior`: vacío `""` en la mayoría de escenas; úsalo solo en 2 o 3 escenas clave con una etiqueta real en español con tildes correctas (ej. `"AÑO 536"`, `"TÁCTICA"`, `"-40 °C"`, `"PELIGRO"`). **PROHIBIDO** escribir `"ERROR 404"` o códigos de error.
4. Devuelve SOLO JSON válido."""

    raw = call_gemini(
        prompt=prompt,
        system_instruction=system_prompt,
        json_mode=True,
        schema=PLAN_SCHEMA,
        temperature=0.76,
        max_tokens=8192,
    )
    plan = _normalize_plan(parse_json_with_repair(raw), tema)

    total_words = sum(len(sc["narracion"].split()) for sc in plan["escenas"])
    if len(plan["escenas"]) < 6 or total_words < 75:
        print(f"[WARN] Guion corto ({len(plan['escenas'])} escenas, {total_words} palabras). Expandiendo...")
        raw2 = call_gemini(
            prompt=(
                f"Expande este plan a EXACTAMENTE 8 escenas (12 a 17 palabras por narración, total ~115 palabras), "
                f"manteniendo tildes/'ñ', `icono_en`, continuidad visual 3D en inglés y sin texto en las imágenes:\n\n"
                f"{json.dumps(plan, ensure_ascii=False)}"
            ),
            system_instruction=system_prompt,
            json_mode=True,
            schema=PLAN_SCHEMA,
            temperature=0.65,
            max_tokens=8192,
        )
        plan2 = _normalize_plan(parse_json_with_repair(raw2), tema)
        if len(plan2["escenas"]) >= len(plan["escenas"]):
            plan = plan2
    return plan


# ---------------------------------------------------------------------------
# Fase 3: Voz edge-tts + alineación exacta a texto original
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

    raw_events = asyncio.run(_synth_edge_tts(clean_text, mp3_path, TTS_VOICE, TTS_RATE))
    speech_dur = _probe_duration(mp3_path)
    word_events = _align_word_timings(clean_text, raw_events, speech_dur)

    raw_total = max(2.2, speech_dur + SCENE_TAIL_SEC)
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
# Fase 4: Concatenación maestra + mezcla voz/música/SFX
# ---------------------------------------------------------------------------
def build_final_mp4(
    scene_mp4s: List[Path],
    scene_wavs: List[Path],
    ambient_wav: Path,
    out_mp4: Path,
) -> None:
    vid_list = OUT_DIR / "concat_video.txt"
    aud_list = OUT_DIR / "concat_audio.txt"
    merged_vid = OUT_DIR / "merged_video.mp4"
    merged_voice = OUT_DIR / "merged_voice.wav"

    vid_list.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in scene_mp4s), encoding="utf-8")
    aud_list.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in scene_wavs), encoding="utf-8")

    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(vid_list), "-c:v", "copy", str(merged_vid)],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(aud_list), "-c:a", "pcm_s16le", str(merged_voice)],
        check=True,
    )

    amb_vol = max(0.0, min(1.5, AMBIENT_VOLUME))
    filter_complex = (
        f"[1:a]volume=1.0[voice];"
        f"[2:a]volume={amb_vol:.3f}[amb];"
        f"[voice][amb]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,"
        f"loudnorm=I=-15:TP=-1.5:LRA=11[aout]"
    )

    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(merged_vid),
            "-i", str(merged_voice),
            "-i", str(ambient_wav),
            "-filter_complex", filter_complex,
            "-map", "0:v:0",
            "-map", "[aout]",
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
                "-c:v", "libx264", "-preset", "fast", "-crf", "25", "-pix_fmt", "yuv420p",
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
def upload_to_youtube(video_path: Path, plan: Dict[str, Any], tema: str) -> Optional[str]:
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

    title = str(plan.get("titulo") or tema)[:95]
    if "#shorts" not in title.lower():
        title = f"{title} #Shorts"[:100]
    description = str(plan.get("descripcion") or tema)[:4500]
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
        put_resp = requests.put(upload_url, headers={"Content-Type": "video/mp4"}, data=fh, timeout=300)
    if not put_resp.ok:
        raise RuntimeError(f"Fallo subida de video a YouTube: {put_resp.text[:400]}")
    vid_id = put_resp.json().get("id")
    return f"https://youtube.com/shorts/{vid_id}" if vid_id else None


# ---------------------------------------------------------------------------
# Flujo principal
# ---------------------------------------------------------------------------
def main() -> None:
    tema = RAW_TEMA or random.choice(AUTO_TOPICS)
    for d in (OUT_DIR, DEBUG_DIR, IMG_DIR, AUDIO_DIR, VIDEO_DIR):
        d.mkdir(parents=True, exist_ok=True)

    tg_notify(
        f"🌲 Creando Short 3D crepuscular sobre:\n{tema}\n\n"
        f"Fase 1/4: Guion viral y dirección de arte 3D..."
    )
    plan = generate_plan(tema)
    (DEBUG_DIR / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    escenas = plan["escenas"]

    tg_notify(f"🎨 Fase 2/4: Generando {len(escenas)} imágenes 3D + iconos vectoriales gratis...")
    image_paths, image_sources = generate_scene_images(
        escenas=escenas,
        style_bible=plan["estilo_visual_en"],
        protagonist=plan["protagonista_en"],
        out_dir=IMG_DIR,
    )
    icon_svgs: List[str] = [fetch_iconify_svg(sc.get("icono_en", ""), color="#FFFFFF") for sc in escenas]
    n_icons = sum(1 for s in icon_svgs if s)
    src_summary = ", ".join(f"{cnt}× {name}" for name, cnt in Counter(image_sources).items())
    print(f"[INFO] Fuentes de imagen: {src_summary} | Iconos Iconify: {n_icons}/{len(escenas)}")

    tg_notify(f"🔊 Fase 3/4: Voz + música crepuscular + SFX...\n(Imágenes: {src_summary} | Iconos: {n_icons}/{len(escenas)})")
    scene_audio_info: List[Tuple[Path, float, List[Dict[str, Any]]]] = []
    sfx_events: List[Tuple[float, str]] = []
    total_duration = 0.0
    for i, sc in enumerate(escenas, start=1):
        wav_path, dur, words = synthesize_scene_audio(sc["narracion"], i)
        sfx_events.append((total_duration, sc.get("efecto_sonido", "whoosh")))
        scene_audio_info.append((wav_path, dur, words))
        total_duration += dur

    ambient_wav = AUDIO_DIR / "ambient_sfx.wav"
    generate_ambient_and_sfx(
        out_wav=ambient_wav,
        total_duration=total_duration,
        sfx_events=sfx_events,
        mood=plan["ambiente_principal"],
    )

    tg_notify(f"✨ Fase 4/4: Animando cámara 2.5D, partículas, iconos y subtítulos ({total_duration:.1f}s @ {FPS} FPS)...")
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
            for i, (sc, img_path, icon_svg, (wav_path, dur, words)) in enumerate(
                zip(escenas, image_paths, icon_svgs, scene_audio_info), start=1
            ):
                html_str = build_scene_html(
                    scene=sc,
                    plan=plan,
                    image_path=img_path,
                    word_timings=words,
                    scene_duration=dur,
                    total_duration=total_duration,
                    elapsed_before=elapsed,
                    scene_index=i,
                    scene_count=len(escenas),
                    width=WIDTH,
                    height=HEIGHT,
                    subtitle_position=SUBTITLE_POSITION,
                    icon_svg=icon_svg,
                )
                html_path = DEBUG_DIR / f"scene_{i:02d}.html"
                html_path.write_text(html_str, encoding="utf-8")

                out_mp4 = VIDEO_DIR / f"scene_{i:02d}.mp4"
                print(f"[INFO] Renderizando escena {i}/{len(escenas)} ({dur:.2f}s, {image_sources[i-1]})...")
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
    build_final_mp4(scene_mp4s, scene_wavs, ambient_wav, final_mp4)

    caption = f"🌲 {plan['titulo']}\n\n{plan['descripcion']}\n\n🎨 Imágenes: {src_summary} | Iconos: {n_icons}/{len(escenas)}"
    if SUBIR_YT:
        try:
            yt_url = upload_to_youtube(final_mp4, plan, tema)
            if yt_url:
                caption += f"\n\n📺 YouTube: {yt_url}"
        except Exception as exc:
            caption += f"\n\n⚠️ No se pudo subir a YouTube: {str(exc)[:220]}"

    tg_send_video(final_mp4, caption, total_duration)
    size_mb = final_mp4.stat().st_size / (1024 * 1024)
    print(f"[OK] Short completado: {final_mp4} ({size_mb:.2f} MB, {total_duration:.2f}s)")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        err_txt = f"❌ Error generando el Short:\n{type(exc).__name__}: {str(exc)[:800]}"
        print(err_txt, file=sys.stderr)
        tg_notify(err_txt)
        sys.exit(1)
