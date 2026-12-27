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
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

# Allow importing ai_router when invoked from any working directory.
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ai_router import FreeAIRouter  # noqa: E402

TEMA = sys.argv[1].strip() if len(sys.argv) > 1 else ""
APP_DIR = sys.argv[2] if len(sys.argv) > 2 else str(SCRIPT_DIR / "template")
ESTILO = sys.argv[3].strip() if len(sys.argv) > 3 else "En este pueblo 3D articulado"

ALLOWED_SFX = {"whoosh", "pop", "sting", "thunk", "ting", "tick", "rumble", "magic", "crickets", "cheer", "plop", "creak", "clank", "bigbang", "kaching", "wahwah"}
ALLOWED_MOODS = {"mystery", "suspense", "epic", "upbeat"}

WRITER_SYSTEM = """Eres guionista viral especializado en shorts verticales de TikTok/Reels/Shorts estilo «En este pueblo…» (In This Town).
Devuelve SOLO un objeto JSON válido con estas claves exactas:
- slug: string corto en snake_case ASCII (ej. "pueblo_autobus_medianoche")
- title: título viral en español (<80 chars, una palabra en MAYÚSCULAS, un emoji, termina en #shorts)
- description: 2-3 frases con intriga sin revelar el giro + pregunta para comentarios
- hashtags: lista de 5 hashtags simples en ASCII sin tildes ni espacios
- mood: uno de "mystery", "suspense", "epic", "upbeat" (para «En este pueblo…» usa "mystery" o "suspense")
- narration: guion hablado en español natural, 165 a 225 palabras (objetivo 65-95 segundos a velocidad +6%).
  REGLAS DEL GUION:
  1. Gancho brutal en la PRIMERA frase (primeros 2 segundos): empieza con «En este pueblo…» o la premisa del tema con una regla surrealista/misteriosa.
  2. Estructura de retención: Regla del pueblo → prueba/consecuencia → escalada → giro inesperado («Pero aquí viene lo raro…» o «Excepto yo…») → cierre redondo o bucle.
  3. Escribe números en letras para TTS («tres de la mañana», «mil novecientos noventa»). Usa «…» para pausas dramáticas.
  4. Acciones muy visuales (caminar por la plaza, mirar el reloj de la torre, llegar el autobús, abrirse una puerta misteriosa, vecinos mirando).
- sfx_beats: lista de 8 a 14 objetos {"word": "palabra_clave_sin_tildes", "after": 0, "sfx": "sting|whoosh|pop|thunk|ting|tick|rumble|magic|crickets|cheer|plop|creak|clank|bigbang", "gain": 0.5}
- braam_words: lista de 2 a 4 palabras clave (minúsculas, sin tildes) para golpes dramáticos (hook y giro).
- dialogue: opcional, lista de 0 o 1 frase muy corta {"speaker": "vecino", "voice": "joven|mujer|grave", "text": "..."} si un personaje reacciona. Si no hace falta, [].
No incluyas markdown ni texto fuera del JSON."""

DIRECTOR_SYSTEM = """Eres director de animación 3D para un Short vertical en Three.js (motor vaya_historia).
Devuelve SOLO un objeto JSON válido con la clave exacta: {"story_js": "<código ES module completo>"}.

Usa OBLIGATORIAMENTE personajes 3D ARTICULADOS reales de ./char3d.js (NO uses person2 de cast5.js para personajes).
Importaciones permitidas en story.js:
import { camFromKeys, idle, walk, easeOut, back, ramp, lerp, clamp01, noise1 } from "./motion.js";
import { textCard, burst2, qmark2, zzz } from "./cast5.js";
import { Char, P } from "./char3d.js";
import { MOUTH, WO } from "./data.js";

Exports OBLIGATORIOS (exactamente estos nombres):
TOTAL, SHOTS, LIGHTS, shotAt, camAt, dofAt, worldAt, actorsAt, flashAt, lightKey.

Escenarios disponibles ya construidos por sets.js (NO importes ni generes sets.js):
- W.tw (PUEBLO principal, X=1000): plaza, casas coloridas, torre del reloj (W.tw.hG, W.tw.mG), fuente, cartel PUEBLO, farolas, árboles, parada de bus, autobús misterioso (W.tw.bus, oculto por defecto, muévelo con bus.position.x y bus.visible=true!), portal/puerta brillante (W.tw.door, oculto por defecto).
  Coordenas seguras en W.tw: suelo y=0, calle z=-0.5, acera/plaza z=-4 a -12, fuente en [1000,0,-8.5], torre en [1000,0,-16], personajes cerca de x=1000 (entre 994 y 1006) y z entre -7 y 2.
- W.bd (habitación, X=0, W.bd.hG, W.bd.mG): personajes en x entre -2 y 2, z entre -2 y 0.
- W.sr (calle nocturna, X=100, W.sr.sg): personajes cerca de x=100, z=-1.2.
- W.fr (feria/sala, X=200): personajes cerca de x=200, z=-1.5.
- W.sd (estadio, X=300): personajes cerca de x=300, z=-1.2.
- W.hp (hospital, X=400): personajes cerca de x=400, z=-1.5.

REGLAS CRÍTICAS DE char3d.js:
- Crea personajes con lazy init dentro de worldAt (nunca al nivel top-level ni antes de que engine.js cargue):
  let CAST = null;
  const getCast = () => {
    if (CAST) return CAST;
    CAST = {
      hero: new Char({ skin:"#f0c8a0", top:"hoodie", topCol:"#3b82f6", pants:"#1e293b", shoes:"#f8fafc", hair:{style:"short", col:"#2b1b12"} }),
      vecino: new Char({ skin:"#e6b48a", top:"pyjama", topCol:"#b91c1c", pants:"#262626", shoes:"#d6d3d1", hat:"beanie", hatCol:"#1f2937" }),
      chica: new Char({ skin:"#f3cfb3", top:"hoodie", topCol:"#9333ea", pants:"#1f2937", shoes:"#f4f4f5", hair:{style:"bob", col:"#1c1917"} }),
    };
    return CAST;
  };
- En cada shot.world(f, W):
  - Oculta los sets que no usas y muestra el del plano (ej. W.tw.g.visible = true; W.bd.g.visible = false; ...).
  - Usa C = getCast(); y llama C.hero.set(f, { pos:[x,y,z], rot: yawRad, pose: P.walk(f), expr:"shock", look:[0,0], talk: 0 });
  - Poses válidas de P: P.idle(f), P.walk(f), P.run(f), P.sit(), P.lie(), P.point("R"), P.up(), P.cheer(), P.wave(f), P.hold(), P.holdUp(), P.headScratch(), P.handsHead(), P.shrug(), P.kick(), P.hammer(f), P.mix(a,b,t).
  - Expresiones válidas: neutral, smile, happy, grin, laugh, shock, wow, worried, sad, angry, scream, sly, sleep, tired, cold.
  - rot = 0 mira hacia +z (a la cámara en +z), rot = Math.PI muestra la espalda, ±Math.PI/2 perfil. ¡Usa ángulos frontales, 3/4, perfil y espalda!
  - NUNCA pongas personajes flotando ni dentro de paredes. Mantén pos[1] = 0 salvo si están sentados/en cama.
- En actorsAt(f) / shot.actors(f): devuelve SOLO tarjetas HUD/fx cortas de impacto (máximo 1 o 2 tarjetas breves de 2–4 palabras en los momentos clave; el video ya tiene subtítulos automáticos karaoke abajo, así que coloca tarjetas HUD ARRIBA con dy ≈ +0.36!).
- textCard(txt, opts) devuelve [key, drawFn, width]. Usa el helper hud(id, f, textCard(String(txt), opts), 0.36, wfrac, pop(f, a)). NUNCA uses dy negativo salvo en el clímax final para no tapar los subtítulos.
- Calcula TOTAL dinámicamente desde WO:
  const lastSec = WO.length ? WO[WO.length - 1][1] : 75;
  export const TOTAL = Math.max(30 * 48, Math.ceil((lastSec + 1.2) * 30));
- Construye 12 a 15 SHOTS continuos de a=0 hasta b=TOTAL (cada shot debe cubrir un rango sin huecos!). Divide los tiempos proporcionalmente a TOTAL (ej. S(i) = Math.round(TOTAL * i / N)) o usando wf("palabra", after) asegurado con orden creciente.
- LIGHTS debe incluir: townNight, townSunset, townDay, night, room, fair, stadium, clinic con top, hor, sky, ground, hemiI, sunCol, sunI, az, el, fog, tint, shadowSize, exposure, sat.
- Cada plano debe tener movimiento de cámara (2 keys mínimo en cam), opcional kicks y flashAt en hook y giro.
- Código JS puro, limpio, sin markdown ni backticks."""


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
        for item in sfx_raw[:18]:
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
    for i in range(1, 10):
        t = DUR * i / 10.0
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


def build_fallback_story_js(title: str, mood: str) -> str:
    """Guaranteed-working 3D articulated Pueblo story synced dynamically to WO."""
    safe_hook = re.sub(r"[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9¿?¡!.,… ]", "", title or "EN ESTE PUEBLO…").upper().strip()
    if len(safe_hook) > 28:
        safe_hook = " ".join(safe_hook.split()[:4])
    if not safe_hook:
        safe_hook = "EN ESTE PUEBLO…"
    is_dark = mood in ("mystery", "suspense")
    primary_light = "townNight" if is_dark else "townSunset"
    return f"""// Fallback 3D articulado en el pueblo (W.tw) generado de forma segura
import {{ camFromKeys, back, ramp }} from "./motion.js";
import {{ textCard }} from "./cast5.js";
import {{ Char, P }} from "./char3d.js";
import {{ WO }} from "./data.js";

const lastSec = WO.length ? WO[WO.length - 1][1] : 75;
export const TOTAL = Math.max(30 * 48, Math.ceil((lastSec + 1.2) * 30));
const T = 1000;
const K = (f, pos, look, fov = 42, o = {{}}) => ({{ f, pos, look, fov, ...o }});
const pop = (f, a, d = 10) => back(ramp(f, a, a + d), 2.0);
const tx = (id, pos, kd, h, o = {{}}) => ({{ id, pos, key: kd[0], draw: kd[1], cw: kd[2] || 600, ch: 300, height: 1, s: Math.max(0.001, h), ground: 0.5, shadow: false, blob: false, face: true, res: 2.2, ...o }});
const hud = (id, f, kd, dy, wfrac = 0.84, t = 1, o = {{}}) => {{
  const c = camAt(f), d = [c.look[0] - c.pos[0], c.look[1] - c.pos[1], c.look[2] - c.pos[2]], n = Math.hypot(...d) || 1, Dd = 1.2;
  const fh = 2 * Dd * Math.tan(((c.fov || 40) * Math.PI) / 360), fw = fh * 0.5625, Wd = kd[2] || 600, h = (wfrac * fw * 300) / Wd;
  const dn = [d[0] / n, d[1] / n, d[2] / n], u0 = [-dn[1] * dn[0], 1 - dn[1] * dn[1], -dn[1] * dn[2]], un = Math.hypot(...u0) || 1, up = u0.map((v) => v / un);
  return tx(id, [c.pos[0] + dn[0] * Dd + up[0] * dy * fh, c.pos[1] + dn[1] * Dd + up[1] * dy * fh, c.pos[2] + dn[2] * Dd + up[2] * dy * fh], kd, h * t, o);
}};
const TC = (s, bg = "#151221", col = "#f6c84c") => textCard(String(s), {{ size: 88, col, bg }});

export const LIGHTS = {{
  townNight:  {{ top: "#101633", hor: "#283358", sky: "#9eb4ff", ground: "#2a2638", hemiI: 1.05, sunCol: "#b7c8ff", sunI: 1.55, az: 32, el: 44, fog: [18, 70], tint: "#e6ecff", shadowSize: 16, exposure: 1.05, sat: 1.12 }},
  townSunset: {{ top: "#42275a", hor: "#f08a5d", sky: "#ffd3b6", ground: "#4a3240", hemiI: 1.25, sunCol: "#ffbe76", sunI: 2.0,  az: -38, el: 28, fog: [22, 85], tint: "#fff2e6", shadowSize: 16, exposure: 1.04, sat: 1.18 }},
  townDay:    {{ top: "#4b9be6", hor: "#d2e8fa", sky: "#fff7e8", ground: "#6f7a88", hemiI: 1.4,  sunCol: "#fff4dc", sunI: 2.25, az: -26, el: 52, fog: [32, 110], tint: "#fffbf5", shadowSize: 18, exposure: 1.02, sat: 1.15 }},
  night:      {{ top: "#141a38", hor: "#2c345a", sky: "#b8c4ff", ground: "#2c2838", hemiI: 1.1,  sunCol: "#c8d4ff", sunI: 1.5,  az: 28, el: 48, fog: [18, 65], tint: "#e8ecff", shadowSize: 12, exposure: 1.02, sat: 1.08 }},
  room:       {{ top: "#e8d8b8", hor: "#e8d8b8", sky: "#fff4e4", ground: "#9a6a40", hemiI: 1.45, sunCol: "#fff0d8", sunI: 2.1,  az: -30, el: 58, fog: [30, 90], tint: "#fff9f2", shadowSize: 8,  exposure: 1.0,  sat: 1.12 }},
  fair:       {{ top: "#dfe6ee", hor: "#dfe6ee", sky: "#ffffff", ground: "#c9c3b8", hemiI: 1.5,  sunCol: "#fff4e0", sunI: 2.2,  az: -20, el: 60, fog: [30, 90], tint: "#fffaf4", shadowSize: 10, exposure: 1.02, sat: 1.12 }},
  stadium:    {{ top: "#5aa6e8", hor: "#cfe6f8", sky: "#fff6e0", ground: "#3f8a3a", hemiI: 1.35, sunCol: "#fff0d0", sunI: 2.4,  az: -30, el: 50, fog: [50, 160], tint: "#fffaf2", shadowSize: 14, exposure: 1.02, sat: 1.18 }},
  clinic:     {{ top: "#eef4f2", hor: "#eef4f2", sky: "#ffffff", ground: "#c9d4d2", hemiI: 1.5,  sunCol: "#f4fbff", sunI: 2.0,  az: -25, el: 60, fog: [30, 90], tint: "#f8fcff", shadowSize: 8,  exposure: 1.0,  sat: 1.05 }},
}};

let CAST = null;
const getCast = () => {{
  if (CAST) return CAST;
  CAST = {{
    hero: new Char({{ skin: "#f0c8a0", top: "hoodie", topCol: "#2563eb", pants: "#1e293b", shoes: "#f8fafc", hair: {{ style: "short", col: "#2b1b12" }} }}),
    vecino: new Char({{ skin: "#e0b08a", top: "hoodie", topCol: "#b91c1c", pants: "#27272a", shoes: "#e5e7eb", hat: "beanie", hatCol: "#1f2937" }}),
    chica: new Char({{ skin: "#f4d1b6", top: "hoodie", topCol: "#7c3aed", pants: "#1f2937", shoes: "#f4f4f5", hair: {{ style: "bob", col: "#1c1917" }} }}),
  }};
  return CAST;
}};

const showTown = (W) => {{
  W.tw.g.visible = true; W.bd.g.visible = false; W.sr.g.visible = false; W.fr.g.visible = false; W.sd.g.visible = false; W.hp.g.visible = false;
  if (W.tw.bus) W.tw.bus.visible = false;
  if (W.tw.door) W.tw.door.visible = false;
}};

const S = (i, n = 10) => Math.round((TOTAL * i) / n);
export const SHOTS = [
  {{ a: S(0), b: S(1), light: "{primary_light}", cam: [K(S(0), [T - 1.2, 2.5, 4.8], [T, 2.1, -9.5], 44), K(S(1), [T - 0.3, 1.9, 2.2], [T, 1.5, -6.5], 40)],
    kicks: [{{ f: 8, a: 0.9 }}],
    world(f, W) {{ showTown(W); W.tw.mG.rotation.z = -f * 0.04; W.tw.hG.rotation.z = -f * 0.004; const C = getCast(); C.hero.set(f, {{ pos: [T, 0, -2.5], rot: 0, pose: P.idle(f), expr: "worried" }}); }},
    actors(f) {{ return [hud("h0", f, TC({safe_hook!r}), 0.36, 0.88, pop(f, 2, 8))]; }} }},
  {{ a: S(1), b: S(2), light: "{primary_light}", cam: [K(S(1), [T - 3.6, 1.7, 1.4], [T - 0.4, 1.2, -3.5], 40), K(S(2), [T - 2.0, 1.6, 0.4], [T, 1.2, -4.0], 38)],
    world(f, W) {{ showTown(W); W.tw.mG.rotation.z = -f * 0.03; const C = getCast(); const t = ramp(f, S(1), S(2)); C.hero.set(f, {{ pos: [T - 2.2 + 2.4 * t, 0, -3.4], rot: Math.PI / 2, pose: P.walk(f), expr: "neutral" }}); }},
    actors() {{ return []; }} }},
  {{ a: S(2), b: S(3), light: "townSunset", cam: [K(S(2), [T + 2.6, 1.7, -0.8], [T, 1.3, -4.5], 40), K(S(3), [T + 1.5, 1.5, -1.6], [T, 1.3, -4.5], 36)],
    world(f, W) {{ showTown(W); const C = getCast(); C.hero.set(f, {{ pos: [T - 0.65, 0, -4.2], rot: 0.7, pose: P.point("R"), expr: "wow" }}); C.vecino.set(f, {{ pos: [T + 0.7, 0, -4.2], rot: -0.7, pose: P.shrug(), expr: "sly" }}); }},
    actors(f) {{ return [hud("h1", f, TC("LA REGLA DEL PUEBLO"), 0.36, 0.82, pop(f, S(2) + 4))]; }} }},
  {{ a: S(3), b: S(4), light: "{primary_light}", cam: [K(S(3), [T - 1.8, 2.2, 5.2], [T + 0.5, 1.6, -2.5], 44), K(S(4), [T + 0.8, 1.8, 4.4], [T, 1.4, -2.5], 40)],
    world(f, W) {{ showTown(W); const t = ramp(f, S(3), S(4)); W.tw.bus.visible = true; W.tw.bus.position.x = -16 + 18 * t; const C = getCast(); C.hero.set(f, {{ pos: [T - 0.4, 0, -3.5], rot: 0, pose: P.handsHead(), expr: "shock" }}); C.chica.set(f, {{ pos: [T + 1.6, 0, -3.6], rot: -0.4, pose: P.point("L"), expr: "worried" }}); }},
    actors() {{ return []; }} }},
  {{ a: S(4), b: S(5), light: "townNight", cam: [K(S(4), [T - 0.2, 1.5, -1.6], [T, 1.35, -6.2], 36), K(S(5), [T - 0.1, 1.45, -2.9], [T, 1.3, -6.2], 32)],
    kicks: [{{ f: S(4) + 12, a: 1.0 }}],
    world(f, W) {{ showTown(W); W.tw.door.visible = true; const C = getCast(); C.hero.set(f, {{ pos: [T - 1.1, 0, -5.0], rot: 0.9, pose: P.idle(f), expr: "shock" }}); }},
    actors(f) {{ return [hud("h2", f, TC("PERO ALGO FALLÓ…", "#7f1d1d", "#fef08a"), 0.36, 0.8, pop(f, S(4) + 4))]; }} }},
  {{ a: S(5), b: S(6), light: "townNight", cam: [K(S(5), [T + 2.8, 1.9, -1.2], [T, 1.2, -5.2], 42), K(S(6), [T + 1.4, 1.7, -2.4], [T, 1.2, -5.5], 38)],
    world(f, W) {{ showTown(W); W.tw.door.visible = true; const C = getCast(); const t = ramp(f, S(5), S(6)); C.hero.set(f, {{ pos: [T - 1.6 + 1.6 * t, 0, -3.2 - 1.6 * t], rot: 0.4, pose: P.run(f), expr: "scream" }}); C.vecino.set(f, {{ pos: [T + 1.4, 0, -4.6], rot: -0.9, pose: P.up(), expr: "angry" }}); }},
    actors() {{ return []; }} }},
  {{ a: S(6), b: S(7), light: "townNight", cam: [K(S(6), [T, 1.6, 0.2], [T, 6.8, -16], 46), K(S(7), [T, 1.8, -1.4], [T, 7.6, -16], 42)],
    world(f, W) {{ showTown(W); W.tw.mG.rotation.z = -f * 0.25; W.tw.hG.rotation.z = -f * 0.03; const C = getCast(); C.hero.set(f, {{ pos: [T, 0, -4.5], rot: Math.PI, pose: P.handsHead(), expr: "shock" }}); }},
    actors(f) {{ return [hud("h3", f, TC("EL GIRO FINAL", "#1d1420", "#f6c84c"), 0.36, 0.72, pop(f, S(6) + 4))]; }} }},
  {{ a: S(7), b: S(8), light: "townSunset", cam: [K(S(7), [T - 1.4, 1.5, -1.2], [T, 1.35, -4.4], 34), K(S(8), [T - 0.8, 1.48, -2.0], [T, 1.35, -4.4], 30)],
    world(f, W) {{ showTown(W); const C = getCast(); C.hero.set(f, {{ pos: [T - 0.5, 0, -4.4], rot: 0.45, pose: P.idle(f), expr: "sad" }}); C.chica.set(f, {{ pos: [T + 0.65, 0, -4.4], rot: -0.45, pose: P.wave(f), expr: "sly" }}); }},
    actors() {{ return []; }} }},
  {{ a: S(8), b: S(9), light: "townNight", cam: [K(S(8), [T + 1.8, 1.8, 1.8], [T, 1.4, -5.0], 40), K(S(9), [T + 0.2, 1.55, 0.4], [T, 1.35, -4.6], 36)],
    world(f, W) {{ showTown(W); const C = getCast(); C.hero.set(f, {{ pos: [T, 0, -4.2], rot: 0, pose: P.point("R"), expr: "wow" }}); }},
    actors() {{ return []; }} }},
  {{ a: S(9), b: TOTAL, light: "{primary_light}", cam: [K(S(9), [T, 1.8, 0.8], [T, 1.5, -4.8], 40), K(TOTAL, [T, 2.5, 5.2], [T, 2.2, -9.5], 44)],
    world(f, W) {{ showTown(W); const C = getCast(); C.hero.set(f, {{ pos: [T, 0, -4.2], rot: 0, pose: P.shrug(), expr: "sly" }}); }},
    actors(f) {{ return [hud("end", f, TC("¿Y TÚ QUÉ HARÍAS?", "#1d1420", "#f6c84c"), 0.36, 0.82, pop(f, S(9) + 6))]; }} }},
];

export const shotAt = (f) => SHOTS.filter((s) => f >= s.a && f < s.b).pop() || SHOTS[SHOTS.length - 1];
export const camAt = (f) => camFromKeys(shotAt(f).cam, f, {{ kicks: shotAt(f).kicks || [] }});
export const lightKey = (f) => shotAt(f).light || "{primary_light}";
export const dofAt = () => ({{ cInf: 0 }});
export const flashAt = (f) => {{
  for (const fl of [0, S(4), S(6)]) {{
    const d = f - fl;
    if (d >= 0 && d < 5) return [0.42, 0.28, 0.16, 0.08, 0.02][d];
  }}
  return 0;
}};
export const worldAt = (f, W) => {{ const s = shotAt(f); if (s.world) s.world(f, W); }};
export const actorsAt = (f) => (shotAt(f).actors ? shotAt(f).actors(f) : []);
"""


def smoke_test_story(story_path: Path) -> str | None:
    """Syntax-check sets.js & story.js and execute story.js against lightweight mocks."""
    sets_path = Path(APP_DIR) / "web" / "sets.js"
    for p in (sets_path, story_path):
        res = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
        if res.returncode != 0:
            return f"Error de sintaxis en {p.name}: {res.stderr}"

    code = story_path.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="story_smoke_") as tmp:
        td = Path(tmp)
        (td / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")
        # Copy real motion.js if present so easing/camera helpers match runtime exactly.
        motion_src = Path(APP_DIR) / "web" / "motion.js"
        if motion_src.exists():
            shutil.copyfile(motion_src, td / "motion.js")
        else:
            (td / "motion.js").write_text(
                "export const camFromKeys=(k,f)=>k&&k[0]?{pos:k[0].pos,look:k[0].look,fov:k[0].fov||40,roll:0}:{pos:[0,1.5,2],look:[0,1,-1],fov:40,roll:0};"
                "export const idle=()=>({tilt:0,bob:0,look:0});export const blinkAt=()=>0;export const walk=()=>({pos:[0,0,0],phase:0,moving:false});"
                "export const easeOut=x=>x;export const back=x=>x;export const ramp=(f,a,b)=>b===a?1:Math.max(0,Math.min(1,(f-a)/(b-a)));"
                "export const lerp=(a,b,t)=>a+(b-a)*t;export const clamp01=x=>Math.max(0,Math.min(1,x));export const noise1=()=>0;\n",
                encoding="utf-8",
            )
        (td / "data.js").write_text(
            "export const MOUTH={};\nexport const WO=[['en',0.1],['este',0.4],['pueblo',0.8],['final',72.0]];\n",
            encoding="utf-8",
        )
        (td / "cast5.js").write_text(
            "const noop=()=>{}; const mk=(k,w=600)=>[k,noop,w];"
            "export const textCard=(t)=>mk('tc:'+t,600);export const burst2=()=>mk('b',300);"
            "export const exclam=()=>mk('e',300);export const bang=()=>mk('bg',300);export const qmark2=()=>mk('q',300);"
            "export const zzz=()=>mk('z',300);export const clock=()=>mk('c',300);"
            "export const person2=()=>mk('p',600);export const SKINS={light:'#ffe6d2',tan:'#d8a078',olive:'#c9a070',brown:'#8a5a3c',dark:'#5a3826',pale:'#f4e4d8'};"
            "export const CHAR={};export const A2=new Proxy({},{get:()=>()=>0});\n",
            encoding="utf-8",
        )
        (td / "char3d.js").write_text(
            "const vec=()=>({x:0,y:0,z:0});"
            "export const P=new Proxy({mix:(a)=>a,with:(o)=>o},{get:(t,p)=>p in t?t[p]:(()=>({}))});"
            "export class Char { constructor(){ this.root={visible:false}; } static hideAll(){} set(){ return this; } hand(){ return vec(); } hold(_k,o){ return o; } headPos(){ return vec(); } }\n",
            encoding="utf-8",
        )
        (td / "story.js").write_text(code, encoding="utf-8")

        runner = """
import * as mod from "./story.js";
const req = ["TOTAL","SHOTS","LIGHTS","shotAt","camAt","dofAt","worldAt","actorsAt","flashAt","lightKey"];
for (const k of req) if (!(k in mod)) throw new Error("Falta export requerido en story.js: " + k);
if (!Array.isArray(mod.SHOTS) || mod.SHOTS.length === 0) throw new Error("SHOTS vacío o no es array");
if (!mod.LIGHTS || typeof mod.LIGHTS !== "object" || !Object.keys(mod.LIGHTS).length) throw new Error("LIGHTS vacío");
const mkGroup = () => ({ visible: true, position: { x: 0, y: 0, z: 0, set(x,y,z){this.x=x;this.y=y;this.z=z;} }, rotation: { x: 0, y: 0, z: 0 } });
const mkSet = () => ({ g: mkGroup(), hG: mkGroup(), mG: mkGroup(), sg: mkGroup(), bus: mkGroup(), door: mkGroup(), fountain: mkGroup(), signGrp: mkGroup() });
const mockW = { bd: mkSet(), sr: mkSet(), fr: mkSet(), sd: mkSet(), hp: mkSet(), tw: mkSet() };
const frames = new Set([0, 1, Math.max(0, Math.floor((mod.TOTAL || 60) / 2)), Math.max(0, (mod.TOTAL || 60) - 1)]);
for (const s of mod.SHOTS) {
  if (Number.isFinite(s?.a)) frames.add(Math.max(0, Math.floor(s.a)));
  if (Number.isFinite(s?.a) && Number.isFinite(s?.b)) frames.add(Math.max(0, Math.floor((s.a + s.b) / 2)));
}
for (const f of frames) {
  const s = mod.shotAt(f);
  if (!s) throw new Error("shotAt(" + f + ") devolvió null");
  const lk = mod.lightKey(f);
  if (!mod.LIGHTS[lk]) throw new Error("lightKey(" + f + ") = " + lk + " no existe en LIGHTS");
  const c = mod.camAt(f);
  if (!c || !Array.isArray(c.pos) || c.pos.length < 3 || !c.pos.every(Number.isFinite)) throw new Error("camAt(" + f + ").pos inválido");
  if (!Array.isArray(c.look) || c.look.length < 3 || !c.look.every(Number.isFinite)) throw new Error("camAt(" + f + ").look inválido");
  mod.dofAt(f);
  mod.flashAt(f);
  mod.worldAt(f, mockW);
  const actors = mod.actorsAt(f);
  if (!Array.isArray(actors)) throw new Error("actorsAt(" + f + ") no devolvió array");
  for (const a of actors) {
    if (!a || typeof a !== "object") continue;
    const fn = typeof a.draw === "function" ? a.draw : (Array.isArray(a.draw) ? a.draw[1] : null);
    if (typeof fn !== "function") throw new Error("Actor " + a.id + " en frame " + f + " sin draw función");
    if (!Array.isArray(a.pos) || a.pos.length < 3) throw new Error("Actor " + a.id + " en frame " + f + " sin pos válida");
  }
}
console.log("STORY SMOKE OK", mod.SHOTS.length, "shots,", frames.size, "frames");
"""
        (td / "smoke.mjs").write_text(runner, encoding="utf-8")
        res = subprocess.run(["node", "smoke.mjs"], cwd=str(td), capture_output=True, text=True)
        if res.returncode != 0:
            return f"Error en validación runtime de story.js:\n{res.stderr or res.stdout}"
        print(res.stdout.strip())
        return None


def main() -> None:
    router = FreeAIRouter()
    print("Proveedores IA gratuitos detectados:", router.available_providers())

    topic_prompt = (
        f"Tema pedido por el usuario: {TEMA}"
        if TEMA
        else "Inventa una historia viral y original del formato «En este pueblo…» con una regla misteriosa o surrealista que enganche en los primeros 2 segundos (ej. autobús de medianoche, reloj de la plaza que se detiene, puertas prohibidas, sombras que desaparecen, etc.)."
    )
    user_writer = f"{topic_prompt}\nEstilo visual objetivo: {ESTILO}"

    # Stage 1: Script, viral metadata, music mood & SFX beats
    script_pkg, writer_used = router.call_json(WRITER_SYSTEM, user_writer, role="writer", temperature=0.8)
    narration = as_text(script_pkg.get("narration"), "narration").strip()
    if len(narration.split()) < 90:
        print("Narración corta; reintentando guionista...")
        script_pkg, writer_used = router.call_json(
            WRITER_SYSTEM,
            user_writer + "\nIMPORTANTE: la narración debe tener entre 165 y 225 palabras.",
            role="writer",
            temperature=0.8,
        )
        narration = as_text(script_pkg.get("narration"), "narration").strip()
    if len(narration.split()) < 60:
        raise ValueError("La narración generada es demasiado corta (<60 palabras).")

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

    # Stage 2: 3D Director generates web/story.js with real articulated Char/P characters
    director_prompt = (
        f"Título: {title}\n"
        f"Mood: {mood}\n"
        f"Narración completa:\n{narration}\n\n"
        "Genera el archivo web/story.js completo usando personajes 3D articulados (Char, P de ./char3d.js) "
        "y el escenario de pueblo W.tw (y otros sets W.bd/W.sr/W.hp solo si encajan). "
        "Recuerda devolver SOLO JSON con clave story_js."
    )
    story_path = web_dir / "story.js"
    director_used = "fallback"
    try:
        dir_pkg, director_used = router.call_json(DIRECTOR_SYSTEM, director_prompt, role="director", temperature=0.5)
        story_js = as_text(dir_pkg.get("story_js"), "story_js").strip()
        story_path.write_text(story_js + "\n", encoding="utf-8")
        err = smoke_test_story(story_path)
        if err:
            print("Smoke test falló en intento 1; reparando con otra IA si hay disponible:", err)
            writer_prov = director_used.split(":")[0]
            fix_prompt = (
                f"{director_prompt}\n\n"
                f"El código anterior dio este error:\n{err}\n\n"
                f"Corrige y devuelve SOLO JSON con story_js válido.\nCódigo anterior:\n{story_js}"
            )
            fix_pkg, director_used = router.call_json(
                DIRECTOR_SYSTEM, fix_prompt, role="fixer", temperature=0.35, exclude_provider=writer_prov
            )
            story_js = as_text(fix_pkg.get("story_js"), "story_js").strip()
            story_path.write_text(story_js + "\n", encoding="utf-8")
            err2 = smoke_test_story(story_path)
            if err2:
                raise RuntimeError(err2)
    except Exception as exc:
        print(f"WARNING: director 3D dinámico falló ({exc}); usando director 3D de respaldo en W.tw.")
        story_path.write_text(build_fallback_story_js(title, mood), encoding="utf-8")
        fb_err = smoke_test_story(story_path)
        if fb_err:
            raise RuntimeError(f"Incluso el fallback 3D falló: {fb_err}") from exc
        director_used = "fallback_3d_town"

    metadata["director_model"] = director_used
    (app_path / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK -> {slug} | {len(narration.split())} palabras | writer={writer_used} | director={director_used}")


if __name__ == "__main__":
    main()
