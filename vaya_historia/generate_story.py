import json, os, re, subprocess, sys, urllib.request, urllib.error

TEMA = sys.argv[1]
APP_DIR = sys.argv[2]
API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
if not API_KEY:
    raise RuntimeError("Falta el secreto GEMINI_API_KEY en GitHub Actions")

def get_models():
    url = "https://generativelanguage.googleapis.com/v1beta/models?key=" + API_KEY
    with urllib.request.urlopen(url, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    blocked = ("image", "tts", "audio", "embedding", "imagen", "veo", "robotics", "computer-use")
    preferred = []
    others = []
    for m in data.get("models", []):
        name = m.get("name", "")
        methods = m.get("supportedGenerationMethods", [])
        if "generateContent" not in methods:
            continue
        if any(b in name for b in blocked):
            continue
        if "flash" in name:
            # Prioriza modelos estándar estables antes que variantes raras
            if any(k in name for k in ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-flash-latest")):
                preferred.append(name)
            else:
                others.append(name)
        else:
            others.append(name)
    candidates = preferred + others
    if not candidates:
        raise RuntimeError("No hay modelos compatibles con generateContent en esta API key.")
    print("Modelos candidatos:", candidates[:8])
    return candidates

SYSTEM_PROMPT = """Eres guionista y director de un short vertical para el proyecto Vaya Historia.
Devuelve SOLO JSON válido con estas claves: slug, narration, story_js.
No devuelvas sets_js ni cues_py.

NARRATION:
- Español natural, 230 a 270 palabras (1400 a 1750 caracteres), pensado para 85-110 segundos a velocidad +5%.
- Hook inmediato en la primera frase (ej. «Todos en este pueblo...»), misterio creciente, giros y final contundente.
- Historia concreta con personajes, lugares y acciones visualizables; no tono escolar.

STORY_JS: debe ser JavaScript ES module válido y COMPATIBLE con el motor que ya existe.
El archivo web/main.js importa EXACTAMENTE estos nombres desde story.js:
TOTAL, SHOTS, LIGHTS, shotAt, camAt, dofAt, worldAt, actorsAt, flashAt, lightKey.
No cambies esos nombres ni la interfaz.
El archivo web/main.js ya crea los escenarios con buildAll() desde sets.js. No generes ni importes sets.js.
Los escenarios disponibles son W.bd (habitación), W.sr (calle/pueblo, incluye W.sr.sg), W.fr (feria/sala), W.sd (estadio) y W.hp (hospital). Son grupos Three.js ya construidos.
Importaciones permitidas:
import { camFromKeys, idle, blinkAt, walk, easeOut, back, ramp, lerp, clamp01, noise1 } from "./motion.js";
import { person2, A2, SKINS, CHAR, textCard, burst2, exclam, bang, qmark2, zzz, clock } from "./cast5.js";
import { MOUTH, WO } from "./data.js";
No importes Char ni P ni funciones que no estén en esos módulos.

Usa como referencia de estructura el story.js existente del proyecto: define FPS=30, F(s), norm(), wf(word, after), TOTAL, LIGHTS, helpers de personaje pp(), fx()/hud(), una lista SHOTS y exporta todas las funciones requeridas. Calcula TOTAL dinámicamente a partir de la última palabra de WO (por ejemplo Math.max(30*80, Math.ceil((WO.at(-1)?.[1] || 90)*30)+180)); no uses una duración fija menor que la narración.
Cada SHOT debe tener a, b, light, cam (lista de claves K(frame,pos,look,fov)), y actors(f) que devuelva tarjetas/personajes.
IMPORTANTE: person2(config), textCard(txt, opts), burst2(), exclam(), bang(), qmark2(), zzz(), clock() devuelven una TUPLA [key, drawFn, width?].
Desestructura SIEMPRE const [key, draw] = person2(config) y devuelve { id, pos: [x,y,z], key, draw, cw: 600, ch: 1000, height: 2.25, s: 0.85, ground: 0.975 }.
NUNCA pongas draw: textCard(...) ni draw: person2(...) sin extraer [0] y [1], y NUNCA devuelvas draw undefined.
Los valores válidos de build son "normal", "big", "slim", "woman". TODOS los colores (skin, topCol, shirtCol, pants, shoes, hatCol, hair.col, beardCol) deben ser strings hexadecimales "#rrggbb" (o SKINS.light/tan/olive/brown/dark/pale), NUNCA números como 0xffccaa ni objetos. Usa expresiones compatibles con cast5.js: neutral, happy, smile, tired, worried, angry, wow, laugh, sad. Para gestos usa A2.wave, A2.point, A2.hold, A2.cheer, A2.up, A2.down, A2.explain, A2.head, A2.hip.
Para texto usa textCard(String(txt), opts) y objetos HUD en cámara, como el story.js original.
Camina/mueve a los personajes con walk()/idle() o animación matemática continua; cambia poses, expresiones, posiciones y cámaras durante cada plano. Crea 12-16 planos y cubre la narración completa.
LIGHTS debe incluir al menos night, room, fair, stadium y clinic con propiedades top,hor,sky,ground,hemiI,sunCol,sunI,az,el,fog,tint,shadowSize,exposure,sat.
shotAt(f) selecciona el plano activo; camAt(f) usa camFromKeys; lightKey(f) devuelve la luz del plano; dofAt(f) devuelve {cInf:0} si no hay desenfoque; flashAt(f) devuelve 0 salvo destellos; worldAt(f,W) muestra el grupo de escenario del plano y oculta los demás cuando sea posible; actorsAt(f) devuelve shotAt(f).actors(f).
No uses rutas externas, fetch, APIs, assets ni imports adicionales. No uses el motor Char/P de char3d.js: main.js no los consume.
El escenario debe reflejar la historia, especialmente usa la calle/pueblo para historias de pueblo. Código completo, sin markdown ni comentarios con bloques ```.
"""
MODELS = get_models()
ACTIVE_MODEL = MODELS[0]

def call_gemini(prompt):
    global ACTIVE_MODEL
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.6},
    }
    last_err = None
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/{model}:generateContent?key={API_KEY}"
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            print("Probando modelo:", model)
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
            pkg = json.loads(text)
            ACTIVE_MODEL = model
            print("Éxito con modelo:", model)
            return pkg
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", "ignore")
            print(f"Saltando {model} (HTTP {e.code})")
            last_err = f"{model} HTTP {e.code}: {err_body[:300]}"
            if e.code in (404, 429, 500, 503):
                continue
            raise RuntimeError(last_err) from e
        except Exception as e:
            print(f"Saltando {model} ({e})")
            last_err = f"{model}: {e}"
            continue
    raise RuntimeError(f"Ningún modelo respondió bien. Último error: {last_err}")

def as_text(value, field):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        # Modelos pueden devolver arrays de líneas; convertirlos sin pasar
        # una lista directamente a file.write() (el fallo anterior).
        return "\n".join(str(item) for item in value)
    if value is None:
        raise ValueError(f"La respuesta no incluye {field}")
    return str(value)

def write_files(pkg):
    required = ("slug", "narration", "story_js")
    missing = [k for k in required if k not in pkg]
    if missing:
        raise ValueError("Faltan campos en la respuesta Gemini: " + ", ".join(missing))
    web_dir = os.path.join(APP_DIR, "web")
    os.makedirs(web_dir, exist_ok=True)
    # sets.js es parte del motor original y no se regenera: así no se rompe
    # la interfaz de escenarios Three.js entre ejecuciones.
    story = as_text(pkg["story_js"], "story_js").strip()
    if not story:
        raise ValueError("Gemini devolvió story_js vacío")
    with open(os.path.join(web_dir, "story.js"), "w", encoding="utf-8") as f:
        f.write(story + "\n")
    # El modelo solía devolver cues_py como una lista o código incompatible.
    # Usamos una partitura segura basada en la duración real de la voz.
    safe_cues = "# Generado automáticamente; duración leída por audio.py\nSEC = [(0.0, DUR, 1, 0.55)]\nBRAAMS = []\ndef sfx_cues():\n    return []\n"
    with open(os.path.join(APP_DIR, "cues.py"), "w", encoding="utf-8") as f:
        f.write(safe_cues)
    narration = as_text(pkg["narration"], "narration").strip()
    if len(narration.split()) < 100:
        raise ValueError("La narración generada es demasiado corta (menos de 100 palabras)")
    with open(os.path.join(APP_DIR, "narration.txt"), "w", encoding="utf-8") as f:
        f.write(narration + "\n")
    slug = re.sub(r"[^a-zA-Z0-9_]", "_", pkg.get("slug", "short"))[:40]
    with open(os.path.join(APP_DIR, "slug.txt"), "w", encoding="utf-8") as f:
        f.write(slug or "historia")

def check_syntax():
    for fname in ["web/sets.js", "web/story.js"]:
        path = os.path.join(APP_DIR, fname)
        res = subprocess.run(["node", "--check", path], capture_output=True, text=True)
        if res.returncode != 0:
            return f"Error en {fname}: {res.stderr}"
    story_url = "file://" + os.path.abspath(os.path.join(APP_DIR, "web/story.js"))
    smoke = r"""
const url = process.argv[1];
const mod = await import(url);
const req = ["TOTAL","SHOTS","LIGHTS","shotAt","camAt","dofAt","worldAt","actorsAt","flashAt","lightKey"];
for (const k of req) {
  if (!(k in mod)) throw new Error("Falta export requerido en story.js: " + k);
}
if (!Array.isArray(mod.SHOTS) || mod.SHOTS.length === 0) throw new Error("SHOTS vacío o no es array");
if (!mod.LIGHTS || typeof mod.LIGHTS !== "object" || !Object.keys(mod.LIGHTS).length) throw new Error("LIGHTS vacío");
const noop = () => {};
const mockG = new Proxy({
  measureText: (s) => ({ width: String(s || "").length * 20 }),
  createLinearGradient: () => ({ addColorStop: noop }),
  createRadialGradient: () => ({ addColorStop: noop }),
}, { get: (t, p) => (p in t ? t[p] : noop), set: () => true });
const mockPen = new Proxy({ g: mockG, rot: null, clip: (_pts, fn) => { if (typeof fn === "function") fn(); } }, { get: (t, p) => (p in t ? t[p] : noop), set: () => true });
const mockW = {
  bd: { visible: true, mG: { rotation: { z: 0 } }, hG: { rotation: { z: 0 } } },
  sr: { visible: true, sg: { visible: true } },
  fr: { visible: true }, sd: { visible: true }, hp: { visible: true },
};
const frames = new Set([0, 1, Math.max(0, Math.floor((mod.TOTAL || 60) / 2))]);
for (const s of mod.SHOTS) {
  if (Number.isFinite(s?.a)) frames.add(Math.max(0, Math.floor(s.a)));
  if (Number.isFinite(s?.a) && Number.isFinite(s?.b)) frames.add(Math.max(0, Math.floor((s.a + s.b) / 2)));
}
for (const f of frames) {
  mod.shotAt(f);
  const lk = mod.lightKey(f);
  if (!mod.LIGHTS[lk]) throw new Error(`lightKey(${f}) = ${lk} no existe en LIGHTS`);
  const c = mod.camAt(f);
  if (!c || !Array.isArray(c.pos) || c.pos.length < 3 || !Array.isArray(c.look) || c.look.length < 3) {
    throw new Error(`camAt(${f}) inválido`);
  }
  mod.dofAt(f);
  mod.flashAt(f);
  mod.worldAt(f, mockW);
  const actors = mod.actorsAt(f);
  if (!Array.isArray(actors)) throw new Error(`actorsAt(${f}) no devolvió array`);
  for (const a of actors) {
    if (!a || typeof a !== "object") continue;
    const fn = typeof a.draw === "function" ? a.draw : (Array.isArray(a.draw) ? a.draw[1] : null);
    if (typeof fn !== "function") throw new Error(`Actor ${a.id} en frame ${f} no tiene draw función`);
    if (!Array.isArray(a.pos) || a.pos.length < 3) throw new Error(`Actor ${a.id} en frame ${f} sin pos válida`);
    fn(mockPen, mockG);
  }
}
console.log("STORY SMOKE OK", mod.SHOTS.length, "shots,", frames.size, "frames");
"""
    res = subprocess.run(["node", "--input-type=module", "-e", smoke, story_url], capture_output=True, text=True)
    if res.returncode != 0:
        return f"Error en validación runtime de story.js:\n{res.stderr or res.stdout}"
    print(res.stdout.strip())
    return None

prompt = f"{SYSTEM_PROMPT}\n\nTema del video: {TEMA}"
pkg = call_gemini(prompt)
write_files(pkg)

err = check_syntax()
if err:
    print("Corrigiendo error de sintaxis/runtime:", err)
    fix_prompt = f"{SYSTEM_PROMPT}\n\nEl código anterior dio este error:\n{err}\n\nCorrige y devuelve el JSON completo con story_js compatible.\nAnterior story.js:\n{pkg['story_js']}"
    pkg = call_gemini(fix_prompt)
    write_files(pkg)
    err2 = check_syntax()
    if err2:
        raise RuntimeError(f"Persiste error JS tras reintento: {err2}")

print("OK ->", pkg.get("slug"), "|", len(pkg.get("narration", "")), "chars")
