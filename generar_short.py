"""
generar_short.py
Orquestador completo para GitHub Actions + Telegram:
1) Genera guion variable con bucle y biblia visual (Gemini REST API via requests)
   usando responseSchema estricto + reparacion JSON + reintentos automaticos.
2) Sintetiza TODO el guion en una sola llamada con edge-tts + WordBoundary.
3) Elimina aire muerto con silencedetect + concat + atempo + EQ + compresion + loudnorm
   remapeando cada timestamp de WordBoundary sin desfase.
4) Genera cada escena SVG sin cajas ni UI inventada.
5) Renderiza 1080x1920 con Playwright (render_html.py) y envia el MP4 a Telegram.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path
from typing import Any

import edge_tts
import requests

from render_html import BIOMAS_VALIDOS, grabar_escenas_batch

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
CHAT_ID = (os.environ.get("INPUT_CHAT_ID") or os.environ.get("CHAT_ID") or "").strip()

MODELOS_GEMINI = [
    m.strip()
    for m in os.environ.get("GEMINI_MODELS", "gemini-3.8-flash,gemini-3.5-flash-lite").split(",")
    if m.strip()
]
GEMINI_ENDPOINT_TMPL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

VOZ_TTS = os.environ.get("VOZ_TTS", "es-MX-JorgeNeural").strip()
RATE_TTS = os.environ.get("RATE_TTS", "+18%").strip()
PITCH_TTS = os.environ.get("PITCH_TTS", "+0Hz").strip()
ATEMPO_TTS = float(os.environ.get("ATEMPO_TTS", "1.06"))
FPS = int(os.environ.get("VIDEO_FPS", "30"))
MIN_SILENCIO_CORTE = float(os.environ.get("MIN_SILENCIO_CORTE", "0.22"))
UMBRAL_SILENCIO_DB = os.environ.get("UMBRAL_SILENCIO_DB", "-38dB").strip()

# Esquema OpenAPI 3.0 para structured output en Gemini (evita JSON roto).
# Todos los OBJECT tienen properties no vacias (mapa_digitos usa lista).
ESQUEMA_GUION_JSON: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "titulo_video": {"type": "STRING"},
        "descripcion_redes": {"type": "STRING"},
        "texto_tts": {"type": "STRING"},
        "mapa_digitos": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "escrito": {"type": "STRING"},
                    "digito": {"type": "STRING"},
                },
                "required": ["escrito", "digito"],
            },
        },
        "biblia_visual": {
            "type": "OBJECT",
            "properties": {
                "protagonista": {"type": "STRING"},
                "heridas_persistentes": {"type": "STRING"},
                "epoca": {"type": "STRING", "enum": ["antigua", "moderna"]},
            },
            "required": ["protagonista", "heridas_persistentes", "epoca"],
        },
        "escenas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "id": {"type": "INTEGER"},
                    "frase_ancla": {"type": "STRING"},
                    "hud_titulo": {"type": "STRING"},
                    "bioma": {
                        "type": "STRING",
                        "enum": sorted(BIOMAS_VALIDOS),
                    },
                    "alerta": {
                        "type": "OBJECT",
                        "nullable": True,
                        "properties": {
                            "tipo": {"type": "STRING", "enum": ["danger", "success", "info"]},
                            "texto": {"type": "STRING"},
                        },
                        "required": ["tipo", "texto"],
                    },
                    "toggle": {
                        "type": "OBJECT",
                        "nullable": True,
                        "properties": {
                            "label": {"type": "STRING"},
                            "state": {"type": "BOOLEAN"},
                        },
                        "required": ["label", "state"],
                    },
                    "barra": {
                        "type": "OBJECT",
                        "nullable": True,
                        "properties": {
                            "label": {"type": "STRING"},
                            "from_pct": {"type": "INTEGER"},
                            "to_pct": {"type": "INTEGER"},
                        },
                        "required": ["label", "from_pct", "to_pct"],
                    },
                    "chips": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "texto": {"type": "STRING"},
                                "ok": {"type": "BOOLEAN"},
                            },
                            "required": ["texto", "ok"],
                        },
                    },
                    "descripcion_svg": {"type": "STRING"},
                },
                "required": [
                    "id",
                    "frase_ancla",
                    "hud_titulo",
                    "bioma",
                    "alerta",
                    "toggle",
                    "barra",
                    "chips",
                    "descripcion_svg",
                ],
            },
        },
    },
    "required": [
        "titulo_video",
        "descripcion_redes",
        "texto_tts",
        "mapa_digitos",
        "biblia_visual",
        "escenas",
    ],
}

# Reglas sin duplicar el JSON dentro del prompt (cuando se usa responseSchema).
PROMPT_GUION_V2 = """Eres guionista experto en Shorts/Reels/TikTok de storytelling rapido (~215 palabras por minuto) en espanol latino neutro.
Tema: {tema}

REGLAS OBLIGATORIAS DE GUION:
1. PROHIBIDO escribir todas las frases del mismo largo (nada de frases fijas de 10 palabras). Alterna golpes secos de 4-6 palabras con frases medias o largas de 10-16 palabras.
2. Prohibido repetir el mismo nombre o sustantivo fuerte en dos oraciones seguidas.
3. Incluye datos concretos y numericos reales del tema (ej. "dos mil quince", "cinco minutos", "ciento ocho").
4. El cierre DEBE conectar en bucle con el gancho del principio.
5. En texto_tts escribe TODOS los numeros en letra (ej. "dos mil quince", "diez", "tres"). En mapa_digitos incluye cada par escrito -> digito para los subtitulos (ej. escrito="dos mil quince", digito="2015").
6. Incluye entre 10 y 14 escenas bien distribuidas a lo largo de texto_tts (aprox 140-165 palabras totales).
7. Nunca uses comillas dobles internas en los textos (si necesitas citar algo, usa comillas angulares «» o simples '').
8. Mantén cada descripcion_svg concisa (1 o 2 frases directas, sin inventar UI ni particulas).

CAMPOS:
- titulo_video: Titulo corto y llamativo para portada (max 60 caracteres).
- descripcion_redes: Descripcion breve + pregunta final para comentarios + 4 hashtags.
- biblia_visual.protagonista: Rasgos fijos, edad por etapa y colores exactos de ropa/vehiculo segun etapa.
- biblia_visual.heridas_persistentes: Cambios fisicos persistentes (o "ninguna").
- biblia_visual.epoca: "antigua" o "moderna".
- escenas[].frase_ancla: Primeras 4 palabras exactas de esa escena tal como aparecen en texto_tts.
- escenas[].hud_titulo: UNA sola capsula (max 3 palabras).
- escenas[].bioma: mar, tormenta, magia, hades, triunfo, traicion, ciudad_antigua, potrero o estadio.

REGLAS DE WIDGETS (usa SOLO si aporta a la escena, MAXIMO UNO por escena; los demas en null o []):
- alerta: tipo danger/success/info y texto max 3 palabras. NUNCA uses danger en victorias.
- toggle: label max 2 palabras y state booleano fiel al sentido (si algo se niega, false).
- barra: label max 2 palabras, from_pct y to_pct (0-100) reflejando la caida o subida real. PROHIBIDO from_pct == to_pct ni fijarlo en 60.
- chips: maximo 4 chips con texto corto y ok booleano.
"""

PLANTILLA_FALLBACK_SIN_SCHEMA = """
Devuelve UNICAMENTE un objeto JSON valido (sin markdown ni texto extra) con claves:
titulo_video, descripcion_redes, texto_tts, mapa_digitos (lista de {escrito, digito}),
biblia_visual ({protagonista, heridas_persistentes, epoca}),
escenas (lista de {id, frase_ancla, hud_titulo, bioma, alerta, toggle, barra, chips, descripcion_svg}).
"""

PROMPT_ESCENA_SVG_V2 = """Genera UNICAMENTE el elemento <svg viewBox="0 0 1080 1920" xmlns="http://www.w3.org/2000/svg">...</svg> en estilo caricatura plana limpia (trazos oscuros gruesos stroke="#0f172a" stroke-width="8", formas nitidas, alto contraste) para la escena indicada.

NO incluyas texto de interfaz, titulos, capsulas, alertas, toggles, barras, chips, subtitulos, particulas sueltas (lluvia/burbujas/confeti) ni fondo opaco que tape el bioma (el fondo y HUD ya se renderizan en capas separadas).

Biblia visual obligatoria:
{biblia_visual}

Resumen escena anterior (para continuidad):
{prev_resumen}

Escena actual:
{escena_json}

REGLAS ANTI-FALLOS VISUALES:
1. SIN CAJAS: prohibido encerrar personajes, vehiculos, caballos, monstruos, armas, jeringas o trofeos dentro de rectangulos, tarjetas o marcos con borde. Dibuja cada figura recortada con fondo transparente.
2. SIN UI NI ZzZ INVENTADOS: no dibujes botones, etiquetas ni iconos "ZzZ" salvo que la escena sea literalmente dormir.
3. COHERENCIA DE EPOCA: si epoca es "antigua", PROHIBIDO dibujar rascacielos o edificios modernos con ventanas iluminadas (usa columnas clasicas, olivos, templos o casitas mediterraneas).
4. CONTINUIDAD: respeta heridas previas (ej. ojo vendado o X), edad real (nino SIN barba) y disfraz activo (cambia atuendo/casco si hay disfraz).
5. UTILERIA EXACTA: dibuja el objeto que pide la frase (ej. hierbas brillantes y NO espada; servilleta doblada y NO diploma; remolino junto al monstruo; colores reales acordes al contexto).
6. ZONA SEGURA: deja el 22% superior (y < 420) despejado para el HUD y la franja inferior (y > 1340) limpia/oscura para los subtitulos. Centra la accion principal entre y=480 y y=1320.
7. Puedes usar animaciones CSS sutiles (<style> dentro del SVG con @keyframes para balanceo/respiracion), siempre limpias y sin scripts.
"""


def _normalizar_token(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto.lower())
    sin_tildes = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", sin_tildes)


def _sanitizar_json_strings(texto: str) -> str:
    """Escapa saltos de linea/tabs crudos dentro de strings y limpia escapes invalidos."""
    out: list[str] = []
    in_str = False
    esc = False
    escapes_validos = {'"', "\\", "/", "b", "f", "n", "r", "t", "u"}

    for ch in texto:
        if in_str:
            if esc:
                if ch in escapes_validos:
                    out.append("\\" + ch)
                else:
                    # Escape invalido (ej. \$ o \!) -> quitar barra invertida sobrante
                    out.append(ch)
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                out.append(ch)
                in_str = False
            elif ch == "\n":
                out.append("\\n")
            elif ch == "\r":
                continue
            elif ch == "\t":
                out.append("\\t")
            else:
                out.append(ch)
        else:
            if ch == '"':
                in_str = True
            out.append(ch)

    if esc:
        out.append("\\\\")
    return "".join(out)


def _arreglar_comas_json(texto: str) -> str:
    """Corrige comas finales sobrantes y comas omitidas entre lineas en JSON."""
    s = re.sub(r",\s*([}\]])", r"\1", texto)
    s = re.sub(r"([}\]])(\s*\n\s*)([{\"])", r"\1,\2\3", s)
    s = re.sub(
        r'("(?:\\.|[^"\\])*"|\btrue\b|\bfalse\b|\bnull\b|-?\d+(?:\.\d+)?)'
        r'(\s*\n\s*)"([a-zA-Z_][\w]*)"\s*:',
        r'\1,\2"\3":',
        s,
    )
    return s


def _extraer_json(texto: str) -> dict[str, Any]:
    s = (texto or "").lstrip("\ufeff").strip()
    s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s*```$", "", s)
    inicio = s.find("{")
    fin = s.rfind("}")
    if inicio != -1 and fin > inicio:
        s = s[inicio:fin + 1]

    ultimo_error: Exception | None = None
    candidatos = [
        ("directo", s),
        ("strict_false", s),
        ("sanitizado", _arreglar_comas_json(_sanitizar_json_strings(s))),
        ("solo_comas", _arreglar_comas_json(s)),
    ]
    for modo, cand in candidatos:
        try:
            data = json.loads(cand, strict=(modo != "strict_false"))
            if isinstance(data, dict):
                if modo != "directo":
                    print(f"[INFO] JSON reparado automaticamente en modo '{modo}'.")
                return data
        except json.JSONDecodeError as e:
            ultimo_error = e

    raise ultimo_error if ultimo_error else ValueError("No se pudo parsear JSON de Gemini.")


def _notificar_telegram(texto: str) -> None:
    if not BOT_TOKEN or not CHAT_ID:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            json={"chat_id": CHAT_ID, "text": texto},
            timeout=20,
        )
    except Exception as e:
        print(f"[AVISO] No se pudo enviar mensaje a Telegram: {e}")


def _enviar_video_telegram(video_path: Path, caption: str) -> None:
    if not BOT_TOKEN or not CHAT_ID:
        print("[INFO] BOT_TOKEN o CHAT_ID no definidos; se omite envio a Telegram.")
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendVideo"
    with open(video_path, "rb") as vf:
        resp = requests.post(
            url,
            data={
                "chat_id": CHAT_ID,
                "caption": caption[:1024],
                "supports_streaming": "true",
            },
            files={"video": (video_path.name, vf, "video/mp4")},
            timeout=180,
        )
    if not resp.ok:
        raise RuntimeError(f"Telegram sendVideo fallo ({resp.status_code}): {resp.text[:400]}")


def llamar_gemini(
    prompt: str,
    expect_json: bool = False,
    max_output_tokens: int = 8192,
    response_schema: dict[str, Any] | None = None,
    prompt_fallback_sin_schema: str | None = None,
) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("Falta la variable de entorno GEMINI_API_KEY.")

    ultimo_error: Exception | None = None
    for modelo in MODELOS_GEMINI:
        url = GEMINI_ENDPOINT_TMPL.format(model=modelo)
        usar_schema = bool(expect_json and response_schema)
        limite_tokens = max_output_tokens

        for intento in range(3):
            prompt_actual = prompt if (usar_schema or not prompt_fallback_sin_schema) else prompt_fallback_sin_schema
            gen_cfg: dict[str, Any] = {"maxOutputTokens": limite_tokens}
            if expect_json:
                gen_cfg["responseMimeType"] = "application/json"
                if usar_schema and response_schema:
                    gen_cfg["responseSchema"] = response_schema

            payload = {
                "contents": [{"role": "user", "parts": [{"text": prompt_actual}]}],
                "generationConfig": gen_cfg,
            }

            try:
                resp = requests.post(
                    url,
                    params={"key": GEMINI_API_KEY},
                    json=payload,
                    timeout=120,
                )
                if resp.status_code in (429, 500, 502, 503, 504):
                    espera = 2.5 * (intento + 1)
                    print(f"[AVISO] {modelo} respondio {resp.status_code}; reintentando en {espera:.1f}s...")
                    time.sleep(espera)
                    continue

                if resp.status_code == 400 and usar_schema:
                    print(f"[AVISO] {modelo} rechazo responseSchema (HTTP 400); reintentando sin schema...")
                    ultimo_error = RuntimeError(f"{modelo} HTTP 400 schema: {resp.text[:300]}")
                    usar_schema = False
                    continue

                if not resp.ok:
                    ultimo_error = RuntimeError(f"{modelo} HTTP {resp.status_code}: {resp.text[:300]}")
                    break

                data = resp.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    ultimo_error = RuntimeError(f"{modelo} sin candidates: {str(data)[:300]}")
                    break

                cand0 = candidates[0]
                finish_reason = cand0.get("finishReason", "")
                parts = (cand0.get("content") or {}).get("parts") or []
                # Omitir posibles bloques de pensamiento (thought=True) si la API los incluye
                texto = "".join(
                    p.get("text", "")
                    for p in parts
                    if isinstance(p, dict) and not p.get("thought")
                ).strip()

                if finish_reason == "MAX_TOKENS" and intento < 2:
                    limite_tokens = min(32768, limite_tokens * 2)
                    print(f"[AVISO] {modelo} alcanzo MAX_TOKENS; reintentando con {limite_tokens}...")
                    continue

                if finish_reason in ("SAFETY", "RECITATION", "PROHIBITED_CONTENT"):
                    ultimo_error = RuntimeError(f"{modelo} detuvo salida por {finish_reason}.")
                    break

                if texto:
                    return texto
                ultimo_error = RuntimeError(f"{modelo} devolvio texto vacio (finishReason={finish_reason}).")
            except Exception as e:
                ultimo_error = e
                time.sleep(2.0 * (intento + 1))

    raise RuntimeError(f"Todos los modelos Gemini fallaron ({MODELOS_GEMINI}): {ultimo_error}")


def validar_y_normalizar_guion(data: dict[str, Any]) -> dict[str, Any]:
    texto_tts = str(data.get("texto_tts", "")).strip()
    if not texto_tts:
        raise RuntimeError("El guion devuelto por Gemini no contiene texto_tts.")

    biblia = data.get("biblia_visual") if isinstance(data.get("biblia_visual"), dict) else {}
    epoca = str(biblia.get("epoca", "moderna")).strip().lower()
    bioma_defecto = "ciudad_antigua" if "antig" in epoca else "estadio"

    mapa_digitos_raw = data.get("mapa_digitos")
    mapa_digitos: dict[str, str] = {}
    if isinstance(mapa_digitos_raw, list):
        for item in mapa_digitos_raw:
            if isinstance(item, dict):
                k = str(item.get("escrito", "")).strip().lower()
                v = str(item.get("digito", "")).strip()
                if k and v:
                    mapa_digitos[k] = v
    elif isinstance(mapa_digitos_raw, dict):
        mapa_digitos = {
            str(k).strip().lower(): str(v).strip()
            for k, v in mapa_digitos_raw.items()
            if str(k).strip() and str(v).strip()
        }

    escenas_out: list[dict[str, Any]] = []
    for i, esc in enumerate(data.get("escenas") or [], start=1):
        if not isinstance(esc, dict):
            continue
        titulo_palabras = str(esc.get("hud_titulo", "")).strip().split()[:3]
        bioma = str(esc.get("bioma", bioma_defecto)).strip().lower()
        if bioma not in BIOMAS_VALIDOS:
            bioma = bioma_defecto

        barra = esc.get("barra") if isinstance(esc.get("barra"), dict) else None
        toggle = esc.get("toggle") if isinstance(esc.get("toggle"), dict) else None
        chips = esc.get("chips") if isinstance(esc.get("chips"), list) else []
        alerta = esc.get("alerta") if isinstance(esc.get("alerta"), dict) else None

        if barra and barra.get("label"):
            fp = max(0, min(100, int(barra.get("from_pct", 0))))
            tp = max(0, min(100, int(barra.get("to_pct", 100))))
            if fp == tp:
                tp = 100 if fp < 50 else 0
            barra = {"label": str(barra["label"])[:24], "from_pct": fp, "to_pct": tp}
            toggle, chips, alerta = None, [], None
        elif toggle and toggle.get("label"):
            toggle = {"label": str(toggle["label"])[:22], "state": bool(toggle.get("state", False))}
            barra, chips, alerta = None, [], None
        elif chips:
            chips = chips[:4]
            barra, toggle, alerta = None, [], None
        elif alerta and alerta.get("texto"):
            tipo = str(alerta.get("tipo", "danger")).lower()
            if tipo not in ("danger", "success", "info"):
                tipo = "danger"
            alerta = {"tipo": tipo, "texto": str(alerta["texto"])[:24]}
            barra, toggle, chips = None, None, []
        else:
            barra, toggle, chips, alerta = None, None, [], None

        escenas_out.append({
            "id": int(esc.get("id", i)),
            "frase_ancla": str(esc.get("frase_ancla", "")).strip(),
            "hud_titulo": " ".join(titulo_palabras).upper(),
            "bioma": bioma,
            "alerta": alerta,
            "toggle": toggle,
            "barra": barra,
            "chips": chips,
            "descripcion_svg": str(esc.get("descripcion_svg", "")).strip(),
        })

    if not escenas_out:
        raise RuntimeError("El guion no contiene escenas validas.")

    return {
        "titulo_video": str(data.get("titulo_video", "Short")).strip(),
        "descripcion_redes": str(data.get("descripcion_redes", "")).strip(),
        "texto_tts": texto_tts,
        "mapa_digitos": mapa_digitos,
        "biblia_visual": {
            "protagonista": str(biblia.get("protagonista", "")),
            "heridas_persistentes": str(biblia.get("heridas_persistentes", "")),
            "epoca": "antigua" if "antig" in epoca else "moderna",
        },
        "escenas": escenas_out,
    }


def generar_guion(tema: str, work_dir: Path | None = None) -> dict[str, Any]:
    prompt_base = PROMPT_GUION_V2.format(tema=tema)
    prompt_fallback_base = prompt_base + "\n" + PLANTILLA_FALLBACK_SIN_SCHEMA

    ultimo_error: Exception | None = None
    ultimo_raw = ""

    for intento in range(3):
        sufijo_correccion = ""
        if intento > 0 and ultimo_error is not None:
            sufijo_correccion = (
                f"\n\nATENCION (reintento {intento + 1}/3): tu respuesta anterior produjo JSON invalido ({ultimo_error}). "
                "Asegura comas entre todos los campos y objetos, cero comillas dobles sin escapar dentro de textos "
                "y descripciones breves."
            )

        raw = llamar_gemini(
            prompt_base + sufijo_correccion,
            expect_json=True,
            max_output_tokens=16384,
            response_schema=ESQUEMA_GUION_JSON,
            prompt_fallback_sin_schema=prompt_fallback_base + sufijo_correccion,
        )
        ultimo_raw = raw

        try:
            return validar_y_normalizar_guion(_extraer_json(raw))
        except Exception as e:
            ultimo_error = e
            print(f"[AVISO] Guion invalido en intento {intento + 1}/3: {e}")
            if intento < 2:
                time.sleep(1.5)

    if work_dir is not None and ultimo_raw:
        work_dir.mkdir(parents=True, exist_ok=True)
        err_file = work_dir / "guion_raw_error.txt"
        err_file.write_text(ultimo_raw, encoding="utf-8")
        print(f"[DEBUG] Respuesta cruda guardada en: {err_file.resolve()}")

    raise RuntimeError(f"JSON de guion invalido tras 3 intentos: {ultimo_error}")


def generar_svg_escena(
    escena: dict[str, Any],
    biblia_visual: dict[str, Any],
    prev_resumen: str,
) -> str:
    escena_limpia = {
        "id": escena["id"],
        "hud_titulo": escena["hud_titulo"],
        "bioma": escena["bioma"],
        "toggle_activo": escena["toggle"],
        "descripcion_svg": escena["descripcion_svg"],
    }
    prompt = PROMPT_ESCENA_SVG_V2.format(
        biblia_visual=json.dumps(biblia_visual, ensure_ascii=False),
        prev_resumen=prev_resumen or "Primera escena.",
        escena_json=json.dumps(escena_limpia, ensure_ascii=False),
    )
    try:
        return llamar_gemini(prompt, expect_json=False, max_output_tokens=8192)
    except Exception as e:
        print(f"[AVISO] Fallo SVG escena {escena['id']}: {e}; se usara respaldo minimalista.")
        return ""


def _duracion_audio(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    )
    return float(out.strip())


def _fallback_word_boundaries(texto_tts: str, total_dur: float) -> list[dict[str, Any]]:
    tokens = texto_tts.split()
    if not tokens:
        return []
    pesos = [max(2, len(t)) for t in tokens]
    suma = float(sum(pesos))
    cursor = 0.0
    res: list[dict[str, Any]] = []
    for tok, peso in zip(tokens, pesos):
        dur = total_dur * (peso / suma)
        res.append({"word": tok, "start": round(cursor, 4), "end": round(cursor + dur, 4)})
        cursor += dur
    return res


async def sintetizar_edge_tts(
    texto_tts: str,
    audio_raw: Path,
    voice: str = VOZ_TTS,
    rate: str = RATE_TTS,
    pitch: str = PITCH_TTS,
) -> list[dict[str, Any]]:
    try:
        comm = edge_tts.Communicate(
            texto_tts,
            voice=voice,
            rate=rate,
            pitch=pitch,
            boundary="WordBoundary",
        )
    except TypeError:
        comm = edge_tts.Communicate(
            texto_tts,
            voice=voice,
            rate=rate,
            pitch=pitch,
        )

    palabras: list[dict[str, Any]] = []
    with open(audio_raw, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                inicio = chunk["offset"] / 10_000_000.0
                dur = chunk["duration"] / 10_000_000.0
                palabras.append({
                    "word": chunk["text"],
                    "start": inicio,
                    "end": inicio + max(0.03, dur),
                })

    if not palabras:
        dur_raw = _duracion_audio(audio_raw)
        palabras = _fallback_word_boundaries(texto_tts, dur_raw)
    return palabras


def _mapear_tiempo(t_orig: float, keep: list[tuple[float, float]], atempo: float) -> float:
    acc = 0.0
    for k0, k1 in keep:
        if t_orig < k0:
            break
        if t_orig <= k1:
            acc += t_orig - k0
            break
        acc += k1 - k0
    return round(acc / atempo, 4)


def procesar_voz_estilo_rapido(
    audio_raw: Path,
    audio_out: Path,
    palabras: list[dict[str, Any]],
    umbral_db: str = UMBRAL_SILENCIO_DB,
    min_silencio: float = MIN_SILENCIO_CORTE,
    pad_post: float = 0.06,
    pad_pre: float = 0.06,
    atempo: float = ATEMPO_TTS,
) -> list[dict[str, Any]]:
    total_dur = _duracion_audio(audio_raw)
    det = subprocess.run(
        [
            "ffmpeg", "-i", str(audio_raw),
            "-af", f"silencedetect=noise={umbral_db}:d={min_silencio}",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    starts = [float(m.group(1)) for m in re.finditer(r"silence_start:\s*(-?[0-9]+(?:\.[0-9]+)?)", det.stderr)]
    ends = [float(m.group(1)) for m in re.finditer(r"silence_end:\s*(-?[0-9]+(?:\.[0-9]+)?)", det.stderr)]
    if len(ends) < len(starts):
        ends.append(total_dur)

    keep: list[tuple[float, float]] = []
    cursor = 0.0
    for s0, s1 in zip(starts, ends):
        s0 = max(0.0, min(total_dur, s0))
        s1 = max(s0, min(total_dur, s1))
        seg_end = min(total_dur, s0 + pad_post)
        if seg_end > cursor + 0.015:
            keep.append((cursor, seg_end))
        cursor = max(cursor, s1 - pad_pre)
    if cursor < total_dur - 0.015:
        keep.append((cursor, total_dur))
    if not keep:
        keep = [(0.0, total_dur)]

    partes: list[str] = []
    labels: list[str] = []
    for i, (k0, k1) in enumerate(keep):
        partes.append(f"[0:a]atrim=start={k0:.3f}:end={k1:.3f},asetpts=PTS-STARTPTS[a{i}]")
        labels.append(f"[a{i}]")

    atempo = max(0.5, min(2.0, atempo))
    filtro = (
        ";".join(partes)
        + f";{''.join(labels)}concat=n={len(keep)}:v=0:a=1[cat];"
        + f"[cat]atempo={atempo:.3f},"
        + "highpass=f=85,"
        + "equalizer=f=3200:t=q:w=1.2:g=2.5,"
        + "acompressor=threshold=-18dB:ratio=3:attack=5:release=60:makeup=1.5,"
        + "loudnorm=I=-14:TP=-1.5:LRA=11[out]"
    )

    with tempfile.NamedTemporaryFile("w", suffix=".ff", delete=False, encoding="utf-8") as tf:
        tf.write(filtro)
        script_path = Path(tf.name)

    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(audio_raw),
                "-filter_complex_script", str(script_path),
                "-map", "[out]",
                "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100",
                str(audio_out),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
    finally:
        script_path.unlink(missing_ok=True)

    return [
        {
            "word": p["word"],
            "start": _mapear_tiempo(p["start"], keep, atempo),
            "end": _mapear_tiempo(p["end"], keep, atempo),
        }
        for p in palabras
    ]


def aplicar_digitos_y_agrupar(
    palabras: list[dict[str, Any]],
    mapa_digitos: dict[str, str] | None = None,
    max_palabras: int = 3,
) -> list[dict[str, Any]]:
    items = [dict(p) for p in palabras]
    if mapa_digitos:
        reglas = []
        for frase, digito in mapa_digitos.items():
            toks = [_normalizar_token(t) for t in frase.split() if _normalizar_token(t)]
            if toks:
                reglas.append((toks, str(digito).strip()))
        reglas.sort(key=lambda r: len(r[0]), reverse=True)

        norm: list[dict[str, Any]] = []
        i = 0
        while i < len(items):
            matched = False
            for toks, digito in reglas:
                n = len(toks)
                if i + n > len(items):
                    continue
                tramo = [_normalizar_token(x["word"]) for x in items[i:i + n]]
                if tramo == toks:
                    m_punct = re.search(r"([.,;:!?]+)$", items[i + n - 1]["word"])
                    suf = m_punct.group(1) if m_punct else ""
                    norm.append({
                        "word": f"{digito}{suf}",
                        "start": items[i]["start"],
                        "end": items[i + n - 1]["end"],
                    })
                    i += n
                    matched = True
                    break
            if not matched:
                norm.append(items[i])
                i += 1
        items = norm

    segmentos: list[list[dict[str, Any]]] = []
    actual: list[dict[str, Any]] = []
    for p in items:
        actual.append(p)
        if re.search(r"[.!?]$", p["word"].strip()):
            segmentos.append(actual)
            actual = []
    if actual:
        segmentos.append(actual)

    bloques: list[dict[str, Any]] = []
    for seg in segmentos:
        k = 0
        n = len(seg)
        while k < n:
            restante = n - k
            if restante == max_palabras + 1 and max_palabras >= 3:
                size = 2
            else:
                size = min(max_palabras, restante)
            grupo = seg[k:k + size]
            bloques.append({
                "start": grupo[0]["start"],
                "end": grupo[-1]["end"],
                "words": grupo,
            })
            k += size
    return bloques


def asignar_tiempos_escenas(
    escenas: list[dict[str, Any]],
    palabras: list[dict[str, Any]],
    total_dur: float,
) -> list[dict[str, Any]]:
    tokens_audio = [_normalizar_token(p["word"]) for p in palabras]
    n_tok = len(tokens_audio)
    n_esc = len(escenas)
    if n_esc == 0:
        return []

    inicios_idx: list[int] = [0]
    cursor = 0
    for esc_i in range(1, n_esc):
        ancla_toks = [_normalizar_token(t) for t in escenas[esc_i].get("frase_ancla", "").split()]
        ancla_toks = [t for t in ancla_toks if t]
        encontrado: int | None = None

        for ancho in (4, 3, 2, 1):
            if len(ancla_toks) < ancho:
                continue
            patron = ancla_toks[:ancho]
            for pos in range(cursor + 1, n_tok - ancho + 1):
                if tokens_audio[pos:pos + ancho] == patron:
                    encontrado = pos
                    break
            if encontrado is not None:
                break

        if encontrado is None:
            encontrado = min(n_tok - 1, max(cursor + 1, int(round(esc_i * n_tok / n_esc))))
        inicios_idx.append(encontrado)
        cursor = encontrado

    resultado: list[dict[str, Any]] = []
    for i, esc in enumerate(escenas):
        t0 = 0.0 if i == 0 else float(palabras[inicios_idx[i]]["start"])
        t1 = total_dur if i == n_esc - 1 else float(palabras[inicios_idx[i + 1]]["start"])
        if t1 <= t0:
            t1 = min(total_dur, t0 + 0.5)
        copia = dict(esc)
        copia["start"] = round(t0, 4)
        copia["end"] = round(t1, 4)
        resultado.append(copia)
    return resultado


def mezclar_audio_video(video_mudo: Path, audio_path: Path, out_final: Path, total_dur: float) -> Path:
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_mudo),
        "-i", str(audio_path),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-t", f"{total_dur:.3f}",
        "-movflags", "+faststart",
        str(out_final),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return out_final


def main() -> None:
    tema = (
        os.environ.get("INPUT_TEMA")
        or os.environ.get("TEMA")
        or (" ".join(sys.argv[1:]) if len(sys.argv) > 1 else "")
    ).strip()
    if not tema:
        raise RuntimeError("Falta el tema (env INPUT_TEMA o argumento CLI).")

    work_dir = Path("salida_short")
    work_dir.mkdir(parents=True, exist_ok=True)

    print(f"[1/5] Generando guion para: {tema}")
    _notificar_telegram(f"🎬 Generando guion y plan visual para: {tema}")
    guion = generar_guion(tema, work_dir=work_dir)
    (work_dir / "guion.json").write_text(json.dumps(guion, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[2/5] Sintetizando voz ({VOZ_TTS} @ {RATE_TTS}) en una sola llamada...")
    raw_mp3 = work_dir / "voz_raw.mp3"
    final_mp3 = work_dir / "voz_final.mp3"
    palabras_raw = asyncio.run(sintetizar_edge_tts(guion["texto_tts"], raw_mp3))

    print(f"[3/5] Recortando aire muerto, aplicando EQ/compresion y atempo={ATEMPO_TTS}...")
    palabras_sync = procesar_voz_estilo_rapido(raw_mp3, final_mp3, palabras_raw)
    total_dur = _duracion_audio(final_mp3)
    bloques_sub = aplicar_digitos_y_agrupar(palabras_sync, guion["mapa_digitos"], max_palabras=3)
    escenas_con_tiempo = asignar_tiempos_escenas(guion["escenas"], palabras_sync, total_dur)

    ppm = round(len(palabras_sync) / max(0.01, total_dur / 60.0))
    print(f"      Duracion final: {total_dur:.2f}s | {len(palabras_sync)} palabras (~{ppm} ppm) | {len(escenas_con_tiempo)} escenas")

    print("[4/5] Generando escenas SVG...")
    prev_resumen = ""
    for esc in escenas_con_tiempo:
        esc["svg_raw"] = generar_svg_escena(esc, guion["biblia_visual"], prev_resumen)
        esc["biblia_visual"] = guion["biblia_visual"]
        prev_resumen = f"{esc['hud_titulo']} ({esc['bioma']}): {esc['descripcion_svg']}"
        print(f"      Escena {esc['id']:02d} [{esc['start']:.2f}-{esc['end']:.2f}s] {esc['hud_titulo']} ({esc['bioma']})")

    print("[5/5] Renderizando HTML/SVG con Playwright y mezclando audio...")
    video_mudo = work_dir / "video_sin_audio.mp4"
    video_final = work_dir / "short_final.mp4"
    grabar_escenas_batch(escenas_con_tiempo, bloques_sub, total_dur, out_video=video_mudo, fps=FPS)
    mezclar_audio_video(video_mudo, final_mp3, video_final, total_dur)

    caption = f"{guion['titulo_video']}\n\n{guion['descripcion_redes']}"
    _enviar_video_telegram(video_final, caption)
    print(f"[LISTO] Video generado en: {video_final.resolve()}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        _notificar_telegram(f"❌ Error generando Short: {str(exc)[:600]}")
        sys.exit(1)
