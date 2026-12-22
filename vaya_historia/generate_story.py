import json, os, re, subprocess, sys, urllib.request, urllib.error

TEMA = sys.argv[1]
APP_DIR = sys.argv[2]
API_KEY = os.environ["GEMINI_API_KEY"]

def pick_model():
    url = "https://generativelanguage.googleapis.com/v1beta/models?key=" + API_KEY
    with urllib.request.urlopen(url, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    candidates = []
    for m in data.get("models", []):
        name = m.get("name", "")
        methods = m.get("supportedGenerationMethods", [])
        if "generateContent" in methods and "flash" in name and "image" not in name and "tts" not in name and "audio" not in name:
            candidates.append(name)
    if not candidates:
        for m in data.get("models", []):
            if "generateContent" in m.get("supportedGenerationMethods", []):
                candidates.append(m.get("name"))
    if not candidates:
        raise RuntimeError("No hay modelos compatibles con generateContent en esta API key.")
    # Preferir versiones más recientes de flash
    candidates.sort(reverse=True)
    print("Usando modelo:", candidates[0])
    return candidates[0]

MODEL = pick_model()
URL = "https://generativelanguage.googleapis.com/v1beta/" + MODEL + ":generateContent?key=" + API_KEY

SYSTEM_PROMPT = """Eres un director técnico de videos cortos 3D para un motor Three.js llamado Vaya Historia.
Dado un tema, responde ÚNICAMENTE un JSON válido (sin markdown, sin ```) con estas 5 claves exactas:
- "slug": nombre corto sin espacios ni tildes (ej: "guerra_emu")
- "narration": guion viral en español de 30 a 40 segundos (80-110 palabras, tono dinámico, sin emojis)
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
- Mantén el código simple, colorido y 100% libre de errores de sintaxis o imports inexistentes.
- En sets.js exporta los grupos/escenarios y un helper para ocultarlos/mostrarlos.
- El diseño de los escenarios DEBE reflejar el tema pedido (no uses historias genéricas ni 1964).
"""

def call_gemini(prompt):
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.6},
    }
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Error HTTP {e.code}: {e.read().decode('utf-8', 'ignore')}")
    text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    return json.loads(text)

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
