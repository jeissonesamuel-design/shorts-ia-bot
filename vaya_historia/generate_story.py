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
ESTILO = sys.argv[3].strip() if len(sys.argv) > 3 else "En este pueblo Roblox R6 3D"

ALLOWED_SFX = {"whoosh", "pop", "sting", "thunk", "ting", "tick", "rumble", "magic", "crickets", "cheer", "plop", "creak", "clank", "bigbang", "kaching", "wahwah"}
ALLOWED_MOODS = {"mystery", "suspense", "epic", "upbeat"}

WRITER_SYSTEM = """Eres guionista viral especializado en shorts verticales de TikTok/Reels/Shorts estilo «En este pueblo…» (In This Town).
Devuelve SOLO un objeto JSON válido con estas claves exactas:
- slug: string corto en snake_case ASCII (ej. "pueblo_autobus_medianoche")
- title: título viral en español (<80 chars, una palabra en MAYÚSCULAS, un emoji, termina en #shorts)
- description: 2-3 frases con intriga sin revelar el giro + pregunta para comentarios
- hashtags: lista de 5 hashtags simples en ASCII sin tildes ni espacios
- mood: uno de "mystery", "suspense", "epic", "upbeat" (para «En este pueblo…» usa "mystery" o "suspense")
- narration: guion hablado en español natural, 95 a 125 palabras (objetivo 35-45 segundos a velocidad +6%).
  REGLAS DEL GUION:
  0. Frases cortas (máximo 10 palabras). Sin saludos ni introducción. Algo nuevo pasa en cada frase. La última frase conecta con la primera para que se vea en bucle.
  1. Gancho brutal en la PRIMERA frase (primeros 2 segundos): empieza con «En este pueblo…» o la premisa del tema con una regla surrealista/misteriosa.
  2. Estructura de retención: Regla del pueblo → prueba/consecuencia → escalada → giro inesperado («Pero aquí viene lo raro…» o «Excepto yo…») → cierre redondo o bucle.
  3. Escribe números en letras para TTS («tres de la mañana», «mil novecientos noventa»). Usa «…» para pausas dramáticas.
  4. Acciones muy visuales (caminar por la plaza, mirar el reloj de la torre, llegar el autobús, abrirse una puerta misteriosa, vecinos mirando).
- sfx_beats: lista de 8 a 14 objetos {"word": "palabra_clave_sin_tildes", "after": 0, "sfx": "sting|whoosh|pop|thunk|ting|tick|rumble|magic|crickets|cheer|plop|creak|clank|bigbang", "gain": 0.5}
- braam_words: lista de 2 a 4 palabras clave (minúsculas, sin tildes) para golpes dramáticos (hook y giro).
- dialogue: opcional, lista de 0 o 1 frase muy corta {"speaker": "vecino", "voice": "joven|mujer|grave", "text": "..."} si un personaje reacciona. Si no hace falta, [].
No incluyas markdown ni texto fuera del JSON."""

DIRECTOR_SYSTEM = """Eres director de animación 3D para un Short vertical estilo viral TikTok «En este pueblo…» (Roblox R6 pastel 3D, Three.js).
Devuelve SOLO un objeto JSON válido con la clave exacta: {"story_js": "<código ES module completo>"}.

Usa OBLIGATORIAMENTE personajes 3D BLOQUEADOS estilo Roblox R6 de ./char3d.js (NO uses person2 de cast5.js para personajes).
Importaciones permitidas en story.js:
import { camFromKeys, idle, walk, easeOut, back, ramp, lerp, clamp01, noise1 } from "./motion.js";
import { textCard, burst2, qmark2, zzz } from "./cast5.js";
import { Char, P, makePhoneProp } from "./char3d.js";
import { MOUTH, WO } from "./data.js";

Exports OBLIGATORIOS (exactamente estos nombres):
TOTAL, SHOTS, LIGHTS, shotAt, camAt, dofAt, worldAt, actorsAt, flashAt, lightKey.

Escenario principal W.tw (AVENIDA PASTEL ROBLOX, X=1000):
- Avenida recta de asfalto gris a lo largo del eje Z (x de 996.3 a 1003.7, y=0), con líneas amarillas discontinuas y pasos de cebra blancos en z=-6 y z=-24.5.
- Aceras elevadas (y=0.14) a izquierda (x=992.5 a 996.0) y derecha (x=1004.0 a 1007.5). ¡Si pones un personaje en la acera usa pos[1]=0.14!
- Casas coloridas pastel con techos a dos aguas a ambos lados, farolas negras con globos blancos, árboles low-poly verdes.
- Rascacielos pastel al fondo (lila, blanco, azul cielo, rosa coral, menta, amarillo) en z=-50..-54, nubes blancas y montañas nevadas detrás.
- Autos low-poly animados: W.tw.cars (array de 3 autos; muévelos con car.position.z).
- Props opcionales (ocultos por defecto): W.tw.bus (autobús), W.tw.door (portal brillante), W.tw.fountain (fuente), W.tw.signGrp (cartel PUEBLO), W.tw.hG / W.tw.mG (manecillas del reloj en torre lateral).
Otros sets secundarios: W.bd (habitación, X=0), W.sr (calle, X=100), W.fr (feria, X=200), W.sd (estadio, X=300), W.hp (hospital, X=400).

REGLAS CRÍTICAS DE char3d.js (Roblox R6):
- Crea un elenco variado (héroe + 5 a 9 vecinos de pueblo en camisas pastel amarillo/azul/rosa/verde/lila/naranja) con lazy init dentro de worldAt:
  let CAST = null;
  const getCast = () => {
    if (CAST) return CAST;
    CAST = {
      hero: new Char({ skin:"#ecc29b", topCol:"#f4cb42", pants:"#3a4575", hair:{style:"short", col:"#b88a44"} }),
      vec1: new Char({ skin:"#ecc29b", topCol:"#4da6e8", pants:"#2d3654", hair:{style:"short", col:"#4c3020"} }),
      vec2: new Char({ skin:"#f0c8a4", topCol:"#f28da2", pants:"#3e4270", hair:{style:"fringe", col:"#c89a50"} }),
      vec3: new Char({ skin:"#e6b892", topCol:"#88d45c", pants:"#2e3240", hair:{style:"short", col:"#2c2420"} }),
      vec4: new Char({ skin:"#ecc29b", topCol:"#4da6e8", pants:"#2a2d3a", hair:{style:"side", col:"#282830"} }),
      vec5: new Char({ skin:"#f2cba6", topCol:"#f6d458", pants:"#384266", hair:{style:"bob", col:"#b88c48"} }),
    };
    return CAST;
  };
- Puedes darles un teléfono con pantalla de la ciudad: c.holdChest(makePhoneProp()) (solo una vez en lazy init) y usar pose P.holdFront(f, 0.8).
- Poses válidas de P: P.idle(f), P.walk(f), P.run(f), P.holdFront(f, walkSpeed), P.sit(), P.lie(), P.point("R"), P.up(), P.cheer(), P.wave(f), P.hold(), P.holdUp(), P.headScratch(), P.handsHead(), P.shrug(), P.kick(), P.hammer(f), P.mix(a,b,t).
- Expresiones válidas: neutral, smile, happy, grin, laugh, shock, wow, worried, sad, angry, scream, sly, sleep, tired, cold.
- rot = 0 mira hacia +z (a la cámara en +z), rot = Math.PI muestra la espalda, ±Math.PI/2 perfil.

ESTILO VISUAL & ILUMINACIÓN (OBLIGATORIO):
- Para el look viral pastel Roblox brillante usa light: "townDay" (con ink: false, vig: 0.04, sat: 1.08, exposure: 0.96).
- En el plano 0 (hook) haz un plano general elevado desde [1000, 3.6, 5.8] mirando hacia [1000, 2.2, -16] (fov 50) mostrando toda la avenida pastel, rascacielos, montañas nevadas, autos y varios vecinos caminando hacia la cámara!
- Reserva "townSunset" y "townNight" solo para tensión o giro dramático (siempre con ink: false para mantener el acabado 3D suave Roblox).
- LIGHTS debe incluir: townDay, townSunset, townNight, night, room, fair, stadium, clinic con top, hor, sky, ground, hemiI, sunCol, sunI, az, el, fog, tint, shadowSize, exposure, sat, vig, ink.
- El video YA tiene subtítulos grandes centrados palabra por palabra (ej. "en", "este", "pueblo"): devuelve [] en actors(f) la mayoría de los planos y solo pon 0 o 1 badge muy breve ARRIBA (dy ≈ +0.38) en momentos clave si hace falta.
- Calcula TOTAL dinámicamente desde WO:
  const lastSec = WO.length ? WO[WO.length - 1][1] : 75;
  export const TOTAL = Math.max(30 * 28, Math.ceil((lastSec + 1.2) * 30));
- Cambia de plano cada 2 a 3 segundos, alternando planos generales y primeros planos.
- Construye 14 a 18 SHOTS continuos desde 0 hasta TOTAL sin huecos. Cada shot con movimiento de cámara (2 keys mínimo en cam).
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
    """Guaranteed-working bright pastel Roblox R6 avenue story matching the reference style."""
    safe_hook = re.sub(r"[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9¿?¡!.,… ]", "", title or "EN ESTE PUEBLO…").upper().strip()
    if len(safe_hook) > 26:
        safe_hook = " ".join(safe_hook.split()[:4])
    if not safe_hook:
        safe_hook = "EN ESTE PUEBLO…"
    twist_light = "townSunset" if mood in ("mystery", "suspense") else "townDay"
    return f"""// Fallback 3D Roblox R6 pastel avenue ("En este pueblo...") synced dynamically to WO
import {{ camFromKeys, back, ramp }} from "./motion.js";
import {{ textCard }} from "./cast5.js";
import {{ Char, P, makePhoneProp }} from "./char3d.js";
import {{ WO }} from "./data.js";

const lastSec = WO.length ? WO[WO.length - 1][1] : 75;
export const TOTAL = Math.max(30 * 28, Math.ceil((lastSec + 1.2) * 30));
const T = 1000;
const K = (f, pos, look, fov = 48, o = {{}}) => ({{ f, pos, look, fov, ...o }});
const pop = (f, a, d = 10) => back(ramp(f, a, a + d), 2.0);
const tx = (id, pos, kd, h, o = {{}}) => ({{ id, pos, key: kd[0], draw: kd[1], cw: kd[2] || 600, ch: 300, height: 1, s: Math.max(0.001, h), ground: 0.5, shadow: false, blob: false, face: true, res: 2.2, ...o }});
const hud = (id, f, kd, dy, wfrac = 0.80, t = 1, o = {{}}) => {{
  const c = camAt(f), d = [c.look[0] - c.pos[0], c.look[1] - c.pos[1], c.look[2] - c.pos[2]], n = Math.hypot(...d) || 1, Dd = 1.2;
  const fh = 2 * Dd * Math.tan(((c.fov || 46) * Math.PI) / 360), fw = fh * 0.5625, Wd = kd[2] || 600, h = (wfrac * fw * 300) / Wd;
  const dn = [d[0] / n, d[1] / n, d[2] / n], u0 = [-dn[1] * dn[0], 1 - dn[1] * dn[1], -dn[1] * dn[2]], un = Math.hypot(...u0) || 1, up = u0.map((v) => v / un);
  return tx(id, [c.pos[0] + dn[0] * Dd + up[0] * dy * fh, c.pos[1] + dn[1] * Dd + up[1] * dy * fh, c.pos[2] + dn[2] * Dd + up[2] * dy * fh], kd, h * t, o);
}};
const TC = (s, bg = "#1c2234", col = "#ffffff") => textCard(String(s), {{ size: 80, col, bg }});

export const LIGHTS = {{
  townDay:    {{ top: "#69b9ff", hor: "#c8e8ff", sky: "#f4f9ff", ground: "#b2bbc6", hemiI: 1.48, sunCol: "#fffaf0", sunI: 1.80, az: -22, el: 56, fog: [78, 190], tint: "#ffffff", shadowSize: 24, exposure: 0.93, sat: 1.14, vig: 0.02, ink: false }},
  townSunset: {{ top: "#6f86d6", hor: "#ffbe9a", sky: "#ffe6d4", ground: "#9aa0b4", hemiI: 1.30, sunCol: "#ffd2a2", sunI: 1.65, az: -36, el: 30, fog: [65, 160], tint: "#fff4eb", shadowSize: 24, exposure: 0.94, sat: 1.15, vig: 0.05, ink: false }},
  townNight:  {{ top: "#203060", hor: "#4a649c", sky: "#9cb4e8", ground: "#464a64", hemiI: 1.15, sunCol: "#b8d0ff", sunI: 1.35, az: 30,  el: 44, fog: [50, 130], tint: "#e8f0ff", shadowSize: 22, exposure: 0.95, sat: 1.10, vig: 0.08, ink: false }},
  night:      {{ top: "#1e284e", hor: "#3a4a78", sky: "#b8c8ff", ground: "#38384c", hemiI: 1.15, sunCol: "#c8d8ff", sunI: 1.4,  az: 28,  el: 48, fog: [24, 80],  tint: "#e8ecff", shadowSize: 12, exposure: 0.98, sat: 1.06, vig: 0.12, ink: false }},
  room:       {{ top: "#e8d8b8", hor: "#e8d8b8", sky: "#fff4e4", ground: "#9a6a40", hemiI: 1.45, sunCol: "#fff0d8", sunI: 2.0,  az: -30, el: 58, fog: [30, 90],  tint: "#fff9f2", shadowSize: 8,  exposure: 0.96, sat: 1.10, vig: 0.08, ink: false }},
  fair:       {{ top: "#dfe6ee", hor: "#dfe6ee", sky: "#ffffff", ground: "#c9c3b8", hemiI: 1.5,  sunCol: "#fff4e0", sunI: 2.1,  az: -20, el: 60, fog: [30, 90],  tint: "#fffaf4", shadowSize: 10, exposure: 0.98, sat: 1.10, vig: 0.06, ink: false }},
  stadium:    {{ top: "#5aa6e8", hor: "#cfe6f8", sky: "#fff6e0", ground: "#3f8a3a", hemiI: 1.35, sunCol: "#fff0d0", sunI: 2.2,  az: -30, el: 50, fog: [50, 160], tint: "#fffaf2", shadowSize: 14, exposure: 0.98, sat: 1.14, vig: 0.04, ink: false }},
  clinic:     {{ top: "#eef4f2", hor: "#eef4f2", sky: "#ffffff", ground: "#c9d4d2", hemiI: 1.5,  sunCol: "#f4fbff", sunI: 1.9,  az: -25, el: 60, fog: [30, 90],  tint: "#f8fcff", shadowSize: 8,  exposure: 0.98, sat: 1.04, vig: 0.05, ink: false }},
}};

const CROWD_DEFS = [
  {{ x: -2.0,  y: 0.0,  z: -2.2,  top: "#f6d24e", pants: "#3f4678", hair: "#c29448", st: "short",  skin: "#e8bb92", phone: true }},
  {{ x:  1.8,  y: 0.0,  z: -3.4,  top: "#f28ea4", pants: "#3e4272", hair: "#ca9c50", st: "fringe", skin: "#f0c8a4", phone: true }},
  {{ x: -0.75, y: 0.0,  z: -6.2,  top: "#50ace8", pants: "#2e3c5c", hair: "#4a3020", st: "short",  skin: "#ecc29b", phone: true }},
  {{ x:  4.25, y: 0.14, z: -1.8,  top: "#86d85e", pants: "#2a2e3a", hair: "#2b2420", st: "short",  skin: "#e8be96", phone: true }},
  {{ x: -4.25, y: 0.14, z: -4.2,  top: "#56a6e6", pants: "#282c38", hair: "#262630", st: "side",   skin: "#ecc29b", phone: true }},
  {{ x:  0.85, y: 0.0,  z: -9.8,  top: "#f6d45a", pants: "#3c446a", hair: "#c09248", st: "bob",    skin: "#f2cba6", phone: true }},
  {{ x:  4.25, y: 0.14, z: -8.2,  top: "#82d462", pants: "#2f3444", hair: "#4f3220", st: "short",  skin: "#e6b892", phone: true }},
  {{ x: -4.25, y: 0.14, z: -9.5,  top: "#4da2e2", pants: "#2f3a5c", hair: "#2e2824", st: "short",  skin: "#ecc29b", phone: true }},
  {{ x: -1.45, y: 0.0,  z: -13.2, top: "#8ad464", pants: "#383c54", hair: "#5a3a22", st: "fringe", skin: "#ecc29b", phone: true }},
  {{ x:  2.75, y: 0.0,  z: -15.6, top: "#c494e8", pants: "#2f3246", hair: "#32241c", st: "short",  skin: "#f0c8a4", phone: true }},
];

let CAST = null;
const getCast = () => {{
  if (CAST) return CAST;
  const crowd = CROWD_DEFS.map((d) => {{
    const ch = new Char({{ skin: d.skin, topCol: d.top, pants: d.pants, hair: {{ style: d.st, col: d.hair }} }});
    if (d.phone && typeof makePhoneProp === "function") ch.holdChest(makePhoneProp(), [0, 0.25, 0.34], [0, 0, 0]);
    return ch;
  }});
  CAST = {{ crowd, hero: crowd[0], chica: crowd[1], vecino: crowd[2] }};
  return CAST;
}};

const showTown = (W) => {{
  W.tw.g.visible = true; W.bd.g.visible = false; W.sr.g.visible = false; W.fr.g.visible = false; W.sd.g.visible = false; W.hp.g.visible = false;
  if (W.tw.bus) W.tw.bus.visible = false;
  if (W.tw.door) W.tw.door.visible = false;
  if (W.tw.fountain) W.tw.fountain.visible = false;
  if (W.tw.signGrp) W.tw.signGrp.visible = false;
}};

const animateCars = (W, f) => {{
  if (!Array.isArray(W.tw.cars)) return;
  const speeds = [0.06, -0.05, 0.045];
  const bases = [-24, -34, -44];
  W.tw.cars.forEach((car, i) => {{
    if (!car) return;
    const z = bases[i % bases.length] + ((f * speeds[i % speeds.length]) % 18);
    car.position.z = z;
  }});
}};

const placeCrowd = (C, f, walkAmp = 0.7, drift = 0, expr = "smile") => {{
  C.crowd.forEach((ch, i) => {{
    const d = CROWD_DEFS[i];
    const dz = drift * ((i % 2 === 0 ? 1 : 0.75));
    const phase = f + i * 11;
    ch.set(phase, {{
      pos: [T + d.x, d.y, d.z + dz],
      rot: i % 3 === 0 ? 0.05 : i % 3 === 1 ? -0.05 : 0,
      pose: d.phone ? P.holdFront(phase, walkAmp) : P.walk(phase, walkAmp),
      expr: i === 0 ? expr : (i % 4 === 0 ? "happy" : "smile"),
    }});
  }});
}};

const S = (i, n = 10) => Math.round((TOTAL * i) / n);
export const SHOTS = [
  // 0: Iconic high establishing avenue shot (dead-ringer framing for viral reference!)
  {{ a: S(0), b: S(1), light: "townDay",
    cam: [K(S(0), [T, 4.1, 7.6], [T, 3.0, -24], 50), K(S(1), [T, 3.4, 5.6], [T, 2.5, -20], 48)],
    world(f, W) {{ showTown(W); animateCars(W, f); const C = getCast(); placeCrowd(C, f, 0.65, ramp(f, S(0), S(1)) * 0.9, "smile"); }},
    actors() {{ return []; }} }},
  // 1: Push in closer to the yellow-shirt hero & townsfolk crossing
  {{ a: S(1), b: S(2), light: "townDay",
    cam: [K(S(1), [T - 2.3, 2.1, 3.4], [T - 1.6, 1.35, -3.5], 44), K(S(2), [T - 1.2, 1.85, 2.0], [T - 0.9, 1.35, -4.8], 42)],
    world(f, W) {{ showTown(W); animateCars(W, f); const C = getCast(); placeCrowd(C, f, 0.85, ramp(f, S(1), S(2)) * 1.2, "wow"); }},
    actors() {{ return []; }} }},
  // 2: Side angle across the colorful gabled houses
  {{ a: S(2), b: S(3), light: "townDay",
    cam: [K(S(2), [T + 3.2, 2.2, 2.4], [T - 1.2, 1.4, -5.0], 46), K(S(3), [T + 1.8, 1.9, 1.2], [T - 0.6, 1.4, -6.0], 42)],
    world(f, W) {{ showTown(W); animateCars(W, f); const C = getCast(); placeCrowd(C, f, 0.5, 0.4, "smile"); }},
    actors() {{ return []; }} }},
  // 3: Mystery bus rolls into the pastel avenue
  {{ a: S(3), b: S(4), light: "{twist_light}",
    cam: [K(S(3), [T - 1.6, 2.6, 4.8], [T + 0.4, 1.7, -8.0], 48), K(S(4), [T + 0.8, 2.1, 3.6], [T, 1.6, -7.5], 44)],
    world(f, W) {{
      showTown(W); animateCars(W, f);
      const t = ramp(f, S(3), S(4));
      if (W.tw.bus) {{ W.tw.bus.visible = true; W.tw.bus.position.x = -18 + 20 * t; }}
      const C = getCast(); placeCrowd(C, f, 0, 0, "shock");
    }},
    actors() {{ return []; }} }},
  // 4: Glowing portal appears in the center of the avenue
  {{ a: S(4), b: S(5), light: "{twist_light}",
    cam: [K(S(4), [T + 1.0, 2.6, 3.4], [T, 1.6, -14.5], 46), K(S(5), [T + 0.4, 2.1, -0.8], [T, 1.5, -14.5], 42)],
    kicks: [{{ f: S(4) + 10, a: 0.7 }}],
    world(f, W) {{
      showTown(W); animateCars(W, f);
      if (W.tw.door) W.tw.door.visible = true;
      const C = getCast(); placeCrowd(C, f, 0.2, 0, "shock");
      C.hero.set(f, {{ pos: [T - 1.6, 0, -5.8], rot: Math.PI - 0.35, pose: P.handsHead(), expr: "shock" }});
    }},
    actors() {{ return []; }} }},
  // 5: Dynamic low-angle reaction of the hero
  {{ a: S(5), b: S(6), light: "townDay",
    cam: [K(S(5), [T - 2.6, 1.5, -1.2], [T - 1.0, 1.35, -5.5], 40), K(S(6), [T - 1.8, 1.45, -2.0], [T - 1.0, 1.35, -5.5], 36)],
    world(f, W) {{
      showTown(W); animateCars(W, f);
      const C = getCast(); placeCrowd(C, f, 0.6, 0, "worried");
      C.hero.set(f, {{ pos: [T - 1.0, 0, -5.5], rot: 0.2, pose: P.point("R"), expr: "wow" }});
    }},
    actors() {{ return []; }} }},
  // 6: Wide avenue view looking straight up at the pastel skyscrapers & snowy peaks
  {{ a: S(6), b: S(7), light: "townDay",
    cam: [K(S(6), [T, 2.2, 5.2], [T, 7.5, -48], 52), K(S(7), [T, 2.8, 3.0], [T, 9.0, -52], 50)],
    world(f, W) {{ showTown(W); animateCars(W, f); W.tw.mG.rotation.z = -f * 0.14; const C = getCast(); placeCrowd(C, f, 0.8, 0.3, "wow"); }},
    actors() {{ return []; }} }},
  // 7: Sunset dramatic beat along the crosswalk
  {{ a: S(7), b: S(8), light: "townSunset",
    cam: [K(S(7), [T + 2.8, 1.9, 1.8], [T, 1.35, -5.2], 42), K(S(8), [T + 1.2, 1.75, 0.8], [T, 1.35, -5.0], 38)],
    world(f, W) {{ showTown(W); animateCars(W, f); const C = getCast(); placeCrowd(C, f, 0.3, 0, "sly"); }},
    actors() {{ return []; }} }},
  // 8: Hero walks toward camera smiling/waving
  {{ a: S(8), b: S(9), light: "townDay",
    cam: [K(S(8), [T - 1.0, 1.9, 3.8], [T, 1.35, -4.0], 42), K(S(9), [T + 0.6, 1.85, 2.8], [T, 1.35, -3.6], 38)],
    world(f, W) {{
      showTown(W); animateCars(W, f);
      const C = getCast(); placeCrowd(C, f, 0.75, 0.4, "grin");
      C.hero.set(f, {{ pos: [T, 0, -2.5 + ramp(f, S(8), S(9)) * 1.4], rot: 0, pose: P.wave(f), expr: "grin" }});
    }},
    actors() {{ return []; }} }},
  // 9: Clean loop back to the iconic establishing avenue shot
  {{ a: S(9), b: TOTAL, light: "townDay",
    cam: [K(S(9), [T, 3.1, 4.6], [T, 2.0, -16], 48), K(TOTAL, [T, 3.8, 6.2], [T, 2.3, -18], 50)],
    world(f, W) {{ showTown(W); animateCars(W, f); const C = getCast(); placeCrowd(C, f, 0.65, 0, "smile"); }},
    actors(f) {{ return [hud("end", f, TC({safe_hook!r}), 0.38, 0.76, pop(f, S(9) + 6))]; }} }},
];

export const shotAt = (f) => SHOTS.filter((s) => f >= s.a && f < s.b).pop() || SHOTS[SHOTS.length - 1];
export const camAt = (f) => camFromKeys(shotAt(f).cam, f, {{ kicks: shotAt(f).kicks || [] }});
export const lightKey = (f) => shotAt(f).light || "townDay";
export const dofAt = () => ({{ cInf: 0 }});
export const flashAt = (f) => {{
  for (const fl of [S(4)]) {{
    const d = f - fl;
    if (d >= 0 && d < 5) return [0.35, 0.22, 0.12, 0.06, 0.02][d];
  }}
  return 0;
}};
export const worldAt = (f, W) => {{ const s = shotAt(f); if (s.world) s.world(f, W); }};
export const actorsAt = (f) => (shotAt(f).actors ? shotAt(f).actors(f) : []);
"""


def env_sin_claves() -> dict[str, str]:
    return {k: os.environ[k] for k in ("PATH", "HOME") if k in os.environ}


def smoke_test_story(story_path: Path) -> str | None:
    """Syntax-check sets.js & story.js and execute story.js against lightweight mocks."""
    sets_path = Path(APP_DIR) / "web" / "sets.js"
    for p in (sets_path, story_path):
        res = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True, env=env_sin_claves())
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
            "export const makePhoneProp=()=>({visible:true,position:{x:0,y:0,z:0,set(){}},rotation:{x:0,y:0,z:0,set(){}}});"
            "export class Char { constructor(){ this.root={visible:false}; } static hideAll(){} set(){ return this; } hand(){ return vec(); } hold(_k,o){ return o; } holdChest(o){ return o; } headPos(){ return vec(); } }\n",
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
const mkSet = () => ({ g: mkGroup(), hG: mkGroup(), mG: mkGroup(), sg: mkGroup(), bus: mkGroup(), door: mkGroup(), fountain: mkGroup(), signGrp: mkGroup(), tower: mkGroup(), cars: [mkGroup(), mkGroup(), mkGroup()] });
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
        res = subprocess.run(["node", "smoke.mjs"], cwd=str(td), capture_output=True, text=True, env=env_sin_claves())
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
    if len(narration.split()) < 80:
        print("Narración corta; reintentando guionista...")
        script_pkg, writer_used = router.call_json(
            WRITER_SYSTEM,
            user_writer + "\nIMPORTANTE: la narración debe tener entre 95 y 125 palabras.",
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
