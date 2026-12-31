"""Two-stage 100% free AI story + 3D director for 'En este pueblo...' Shorts.

Stage 1 (writer)  -> Viral Spanish script, metadata, music mood, SFX beats.
Stage 2 (director)-> Real 3D articulated web/story.js using char3d.js (Char, P)
                     and the stylized 3D Pueblo town set (W.tw) + legacy sets.
Includes automated Node syntax + runtime smoke tests and a safe 3D fallback.
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

# Allow importing ai_router when invoked from any working directory.
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ai_router import FreeAIRouter  # noqa: E402
from director import DIRECTOR_SYSTEM, construir_story_js, limpiar_plan, plan_automatico  # noqa: E402
from temas import idea_al_azar  # noqa: E402

TEMA = sys.argv[1].strip() if len(sys.argv) > 1 else ""
APP_DIR = sys.argv[2] if len(sys.argv) > 2 else str(SCRIPT_DIR / "template")
ESTILO = sys.argv[3].strip() if len(sys.argv) > 3 else "En este pueblo Roblox R6 3D"

ALLOWED_SFX = {"whoosh", "pop", "sting", "thunk", "ting", "tick", "rumble", "magic", "crickets", "cheer", "plop", "creak", "clank", "bigbang", "kaching", "wahwah"}
ALLOWED_MOODS = {"mystery", "suspense", "epic", "upbeat"}

WRITER_SYSTEM = """Eres guionista viral especializado en shorts verticales de TikTok/Reels/Shorts estilo «En este pueblo…» (In This Town).
Devuelve SOLO un objeto JSON válido con estas claves exactas:
- slug: string corto en snake_case ASCII (ej. "pueblo_autobus_medianoche")
- title: título viral en español (<80 chars, una palabra en MAYÚSCULAS, un emoji, termina en #shorts)
- description: 2-3 frases con intriga sin revelar el giro + pregunta para comentarios
- hashtags: lista de 5 hashtags simples en ASCII sin tildes ni espacios
- mood: uno de "mystery", "suspense", "epic", "upbeat" (elige el que vaya con el genero; no todo es misterio)
- narration: guion hablado en español natural, 260 a 300 palabras OBLIGATORIO (video de 1:30 a 2 minutos).
  REGLAS DEL GUION:
  0. Frases cortas (máximo 10 palabras). Sin saludos ni introducción. Algo nuevo pasa en cada frase. Divide la historia en 4 partes: regla, primer problema, complicacion mayor y desenlace con giro. Cada parte ocurre en un lugar distinto y aparece alguien nuevo. La última frase conecta con la primera para que se vea en bucle.
  1. Gancho brutal en la PRIMERA frase (primeros 2 segundos): empieza con «En este pueblo…» o la premisa del tema con una regla surrealista y clara. No todo es terror: respeta el genero pedido.
  2. Estructura de retención: Regla del pueblo → prueba/consecuencia → escalada → giro inesperado (dicho de una forma distinta cada vez) → cierre redondo o bucle.
  3. Escribe números en letras para TTS («tres de la mañana», «mil novecientos noventa»). Usa «…» para pausas dramáticas.
  4. Acciones muy visuales (correr, abrir regalos, celebrar, discutir, usar objetos) en varios lugares distintos.
- sfx_beats: lista de 20 a 30 objetos {"word": "palabra_clave_sin_tildes", "after": 0, "sfx": "sting|whoosh|pop|thunk|ting|tick|rumble|magic|crickets|cheer|plop|creak|clank|bigbang", "gain": 0.5}
- braam_words: lista de 2 a 4 palabras clave (minúsculas, sin tildes) para golpes dramáticos (hook y giro).
- dialogue: opcional, lista de 0 o 1 frase muy corta {"speaker": "vecino", "voice": "joven|mujer|grave", "text": "..."} si un personaje reacciona. Si no hace falta, [].
No incluyas markdown ni texto fuera del JSON."""

def norm_word(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(text).lower())
    no_acc = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", no_acc)


def as_text(value: Any, field: str) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(str(x) for x in value)
    if value is None:
        raise ValueError(f"Falta el campo {field}")
    return str(value)


def build_safe_cues(script_pkg: dict[str, Any]) -> str:
    mood = str(script_pkg.get("mood") or "mystery").lower().strip()
    if mood not in ALLOWED_MOODS:
        mood = "mystery"

    sfx_raw = script_pkg.get("sfx_beats") or []
    clean_beats: list[tuple[str, float, str, float]] = []
    if isinstance(sfx_raw, list):
        for item in sfx_raw[:40]:
            if not isinstance(item, dict):
                continue
            w = norm_word(item.get("word", ""))
            sfx = str(item.get("sfx", "pop")).lower().strip()
            if sfx not in ALLOWED_SFX:
                sfx = "pop"
            try:
                after = max(0.0, float(item.get("after", 0.0)))
            except (TypeError, ValueError):
                after = 0.0
            try:
                gain = max(0.15, min(0.85, float(item.get("gain", 0.5))))
            except (TypeError, ValueError):
                gain = 0.5
            if w:
                clean_beats.append((w, after, sfx, gain))

    braam_words_raw = script_pkg.get("braam_words") or []
    clean_braams = [norm_word(w) for w in braam_words_raw if isinstance(w, str) and norm_word(w)][:5]

    return f"""# Generado de forma determinista por generate_story.py (100% seguro)
MOOD = {mood!r}

# Dinámica de tensión: gancho fuerte -> desarrollo -> giro intenso -> cierre
SEC = [
    (0.0, min(6.0, DUR * 0.14), 2, 0.75),
    (min(6.0, DUR * 0.14), DUR * 0.55, 1, 0.58),
    (DUR * 0.55, DUR * 0.86, 2, 0.72),
    (DUR * 0.86, DUR, 1, 0.50),
]

BRAAM_WORDS = {clean_braams!r}
BRAAMS = [0.05]
for _bw in BRAAM_WORDS:
    _t = ws(_bw, 2.0)
    if 2.0 < _t < DUR - 1.0:
        BRAAMS.append(_t)

SFX_BEATS = {clean_beats!r}

def sfx_cues():
    out = [(0.02, sting(), 0.55)]
    # Whoosh suave en cambios de escena distribuidos
    n = max(10, int(DUR / 5))
    for i in range(1, n):
        t = DUR * i / n
        if 1.0 < t < DUR - 1.0:
            out.append((t - 0.18, whoosh(0.35, i % 2 == 0), 0.28))
    fns = {{
        "whoosh": lambda: whoosh(0.4, True),
        "pop": lambda: pop(),
        "sting": lambda: sting(),
        "thunk": lambda: thunk(85),
        "ting": lambda: ting(1760),
        "tick": lambda: tick(),
        "rumble": lambda: rumble(1.4),
        "magic": lambda: magic(1.4),
        "crickets": lambda: crickets(1.6),
        "cheer": lambda: cheer(1.8),
        "plop": lambda: plop(),
        "creak": lambda: creak(0.6),
        "clank": lambda: clank(),
        "bigbang": lambda: bigbang(),
        "kaching": lambda: kaching(),
        "wahwah": lambda: wahwah(),
    }}
    for w, after, sfx_name, gain in SFX_BEATS:
        t = ws(w, after)
        if 0.1 < t < DUR - 0.3 and sfx_name in fns:
            out.append((t, fns[sfx_name](), gain))
    return out
"""


def main() -> None:
    router = FreeAIRouter()
    print("Proveedores IA gratuitos detectados:", router.available_providers())

    topic_prompt = (
        f"Tema pedido por el usuario: {TEMA}"
        if TEMA
        else idea_al_azar()
    )
    user_writer = f"{topic_prompt}\nEstilo visual objetivo: {ESTILO}"

    # Stage 1: Script, viral metadata, music mood & SFX beats
    script_pkg, writer_used = router.call_json(WRITER_SYSTEM, user_writer, role="writer", temperature=0.8)
    narration = as_text(script_pkg.get("narration"), "narration").strip()
    # Las IA gratis suelen quedarse cortas: se les pide alargar hasta llegar a 1:30-2:00
    for intento in range(2):
        n = len(narration.split())
        if n >= 230:
            break
        print(f"Narracion de {n} palabras; pidiendo alargarla (intento {intento + 1})...")
        try:
            nuevo, quien = router.call_json(
                WRITER_SYSTEM,
                f"{user_writer}\nEsta historia quedo corta ({n} palabras). Reescribela completa con 260 a 300 palabras, "
                f"agregando mas situaciones, un segundo problema y un giro extra:\n{narration}",
                role="writer",
                temperature=0.8,
            )
            texto = as_text(nuevo.get("narration"), "narration").strip()
            if len(texto.split()) > n:
                script_pkg, writer_used, narration = nuevo, quien, texto
        except Exception as exc:
            print(f"WARNING: no se pudo alargar ({exc})")
    if len(narration.split()) < 150:
        raise ValueError("La narracion generada es demasiado corta (<150 palabras).")

    slug = re.sub(r"[^a-zA-Z0-9_]", "_", str(script_pkg.get("slug") or "en_este_pueblo")).strip("_")[:40] or "en_este_pueblo"
    title = str(script_pkg.get("title") or TEMA or "En este pueblo… #shorts").strip()
    description = str(script_pkg.get("description") or "").strip()
    hashtags = [re.sub(r"[^a-zA-Z0-9_]", "", str(h).lstrip("#")) for h in (script_pkg.get("hashtags") or [])]
    hashtags = [h for h in hashtags if h][:6] or ["enestepueblo", "misterio", "historias", "animacion3d", "shorts"]
    mood = str(script_pkg.get("mood") or "mystery").lower().strip()
    if mood not in ALLOWED_MOODS:
        mood = "mystery"

    app_path = Path(APP_DIR)
    web_dir = app_path / "web"
    web_dir.mkdir(parents=True, exist_ok=True)
    (app_path / "narration.txt").write_text(narration + "\n", encoding="utf-8")
    (app_path / "slug.txt").write_text(slug, encoding="utf-8")
    (app_path / "cues.py").write_text(build_safe_cues(script_pkg), encoding="utf-8")

    # Optional character dialogue for multi-voice lip-sync
    raw_dlg = script_pkg.get("dialogue") or []
    clean_dlg = []
    if isinstance(raw_dlg, list):
        for d in raw_dlg[:1]:
            if isinstance(d, dict) and str(d.get("text", "")).strip():
                v = str(d.get("voice") or "joven").lower().strip()
                if v not in ("joven", "mujer", "grave"):
                    v = "joven"
                clean_dlg.append({"speaker": "vecino", "voice": v, "text": str(d["text"]).strip()})
    (app_path / "dialogue.json").write_text(json.dumps(clean_dlg, ensure_ascii=False, indent=2), encoding="utf-8")

    metadata = {
        "slug": slug,
        "title": title,
        "description": description,
        "hashtags": hashtags,
        "mood": mood,
        "writer_model": writer_used,
    }
    (app_path / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    # Etapa 2: la IA elige escenas; el codigo 3D es fijo (director.py)
    story_path = web_dir / "story.js"
    try:
        resp, director_used = router.call_json(
            DIRECTOR_SYSTEM, f"Titulo: {title}\nNarracion:\n{narration}", role="director", temperature=0.5
        )
        plan = limpiar_plan(resp)
    except Exception as exc:
        print(f"WARNING: la IA directora fallo ({exc}); escenas elegidas por palabras clave.")
        plan, director_used = plan_automatico(narration), "automatico"
    story_path.write_text(construir_story_js(plan), encoding="utf-8")
    print("Escenas:", [e["lugar"] + "/" + e["toma"] for e in plan])
    metadata["director_model"] = director_used
    (app_path / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK -> {slug} | {len(narration.split())} palabras | writer={writer_used} | director={director_used}")


if __name__ == "__main__":
    main()
