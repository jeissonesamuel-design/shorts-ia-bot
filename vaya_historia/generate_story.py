import json, os, re, subprocess, sys, urllib.request, urllib.error

TEMA = sys.argv[1]
APP_DIR = sys.argv[2]
API_KEY = os.environ["GEMINI_API_KEY"]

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

SYSTEM_PROMPT = """Eres un director técnico de videos cortos 3D para un motor Three.js llamado Vaya Historia.
Dado un tema, responde ÚNICAMENTE un JSON válido (sin markdown, sin ```) con estas 5 claves exactas:
- "slug": nombre corto sin espacios ni tildes (ej: "guerra_emu")
- "narration": guion viral en español de 90 a 120 segundos (190-230 palabras, tono dinámico, sin emojis)
- "sets_js": código completo para web/sets.js
- "story_js": código completo para web/story.js
- "cues_py": código completo para cues.py (solo listas/efectos de sonido básicos compatibles con scripts/audio.py)

Reglas técnicas estrictas para sets.js y story.js:
- Importa Three.js con: import * as THREE from "three";
- Importa el motor con: import { scene, toon, basic, cam } from "./engine.js";
- Importa personajes con: import { Char, P } from "./char3d.js";
- Importa tiempos de palabras con: import { WO } from "./data.js";
- En story.js exporta una función `export function draw(f)` que reciba el frame `f` (30 fps), llame a `Char.hideAll()` al inicio de cada frame, muestre el escenario correspondiente según el segundo `t = f / 30`, posicione personajes con `c.set(f, { pos, rot, pose, expr })` y mueva `cam.position` + `cam.lookAt(...)`.
- Las poses disponibles en `P` son: `P.idle()`, `P.handsHead()`, `P.shrug()`, `P.point("R")`, `P.point("L")`, `P.hold()`, `P.cheer()`.
- Las expresiones válidas en `expr` son: `"neutral"`, `"shock"`, `"worried"`, `"sad"`, `"grin"`, `"laugh"`, `"sly"`.
- Mantén el código simple, colorido y 100% libre de errores de sintaxis o imports inexistentes. Diseña entre 14 y 20 planos distintos, con personajes 3D articulados en pantalla en cada escena relevante. Usa caminar, correr, giros, cambios de pose, gestos de brazos y expresiones faciales; evita personajes planos o imágenes estáticas. El movimiento debe continuar durante todo el plano y la cámara debe variar entre planos.
- En sets.js exporta los grupos/escenarios y un helper para ocultarlos/mostrarlos.
- El diseño de los escenarios DEBE reflejar el tema pedido (no uses historias genéricas ni 1964).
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
            raise RuntimeError(last_err)
        except Exception as e:
            print(f"Saltando {model} ({e})")
            last_err = f"{model}: {e}"
            continue
    raise RuntimeError(f"Ningún modelo respondió bien. Último error: {last_err}")

def write_files(pkg):
    web_dir = os.path.join(APP_DIR, "web")
    os.makedirs(web_dir, exist_ok=True)
    with open(os.path.join(web_dir, "sets.js"), "w", encoding="utf-8") as f:
        f.write(pkg["sets_js"])
    with open(os.path.join(web_dir, "story.js"), "w", encoding="utf-8") as f:
        f.write(pkg["story_js"])
    with open(os.path.join(APP_DIR, "cues.py"), "w", encoding="utf-8") as f:
        f.write(pkg["cues_py"])
    with open(os.path.join(APP_DIR, "narration.txt"), "w", encoding="utf-8") as f:
        f.write(pkg["narration"])
    slug = re.sub(r"[^a-zA-Z0-9_]", "_", pkg.get("slug", "short"))[:40]
    with open(os.path.join(APP_DIR, "slug.txt"), "w", encoding="utf-8") as f:
        f.write(slug)

def check_syntax():
    for fname in ["web/sets.js", "web/story.js"]:
        path = os.path.join(APP_DIR, fname)
        res = subprocess.run(["node", "--check", path], capture_output=True, text=True)
        if res.returncode != 0:
            return f"Error en {fname}: {res.stderr}"
    return None

prompt = f"{SYSTEM_PROMPT}\n\nTema del video: {TEMA}"
pkg = call_gemini(prompt)
write_files(pkg)

err = check_syntax()
if err:
    print("Corrigiendo error de sintaxis:", err)
    fix_prompt = f"{SYSTEM_PROMPT}\n\nEl código anterior dio este error:\n{err}\n\nCorrígelo y devuelve el JSON completo.\nAnterior story.js:\n{pkg['story_js']}\nAnterior sets.js:\n{pkg['sets_js']}"
    pkg = call_gemini(fix_prompt)
    write_files(pkg)
    err2 = check_syntax()
    if err2:
        raise RuntimeError(f"Persiste error JS tras reintento: {err2}")

print("OK ->", pkg.get("slug"), "|", len(pkg.get("narration", "")), "chars")
