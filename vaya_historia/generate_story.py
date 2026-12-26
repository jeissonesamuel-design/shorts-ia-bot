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

REGLAS DE HISTORIA Y RETENCIÓN (MUY IMPORTANTES):
- Escribe historias originales de misterio, secretos, suspenso, giros inesperados, leyendas ficticias, sucesos extraños o dramas humanos; evita explicaciones escolares y comienzos lentos.
- La PRIMERA frase debe ser un gancho inmediato que despierte una pregunta. Puedes usar estructuras como «Todos en este pueblo...», «En este pueblo había una regla...», «Nadie sabía que...», «Cada noche ocurría lo mismo...», adaptándolas al tema y sin repetir siempre la misma fórmula.
- En los primeros 5 segundos presenta el misterio o peligro principal; no empieces con saludos, contexto largo ni «hoy te voy a contar».
- Mantén una pregunta abierta durante la historia, añade una revelación o complicación cada pocas escenas y termina con un giro claro y satisfactorio. El final debe cerrar la historia, no cortar la narración a mitad.
- Usa español latino natural, frases fáciles de escuchar en voz alta, tensión creciente y detalles visuales que puedan representarse en escenas 3D.
- Si el usuario no indica tema, inventa una historia nueva con un pueblo, una regla extraña, un secreto colectivo o un personaje misterioso. No repitas el mismo argumento.
- La narración debe tener entre 190 y 230 palabras y corresponder exactamente a lo que muestran las escenas.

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

def _as_text(value, field, allow_list=True):
    """Normaliza respuestas JSON de Gemini antes de escribir archivos."""
    if isinstance(value, str):
        return value
    if isinstance(value, list) and allow_list:
        # Gemini a veces devuelve el código como una lista de líneas.
        if all(isinstance(item, str) for item in value):
            return "\n".join(value)
        if field == "narration":
            return " ".join(str(item) for item in value)
    raise TypeError(f'El campo "{field}" debe ser texto; llegó {type(value).__name__}.')

def write_files(pkg):
    if not isinstance(pkg, dict):
        raise TypeError("Gemini no devolvió un objeto JSON para la historia.")

    required = ("sets_js", "story_js", "narration")
    missing = [key for key in required if key not in pkg]
    if missing:
        raise ValueError("Faltan campos en la respuesta de Gemini: " + ", ".join(missing))

    web_dir = os.path.join(APP_DIR, "web")
    os.makedirs(web_dir, exist_ok=True)
    files = {
        os.path.join(web_dir, "sets.js"): _as_text(pkg["sets_js"], "sets_js"),
        os.path.join(web_dir, "story.js"): _as_text(pkg["story_js"], "story_js"),
        os.path.join(APP_DIR, "narration.txt"): _as_text(pkg["narration"], "narration"),
    }

    # cues.py es código Python ejecutado por scripts/audio.py. Si Gemini
    # devuelve una lista de objetos en vez de código, usamos una banda segura.
    cues = pkg.get("cues_py", "")
    if isinstance(cues, list) and all(isinstance(item, str) for item in cues):
        cues = "\n".join(cues)
    if not isinstance(cues, str) or not cues.strip():
        print("Aviso: cues_py no llegó como código; usando música base sin efectos.")
        cues = "SEC = [(0, DUR, 1, 0.7)]\nBRAAMS = []\ndef sfx_cues():\n    return []\n"
    files[os.path.join(APP_DIR, "cues.py")] = cues

    for path, content in files.items():
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    slug_value = pkg.get("slug", "short")
    if isinstance(slug_value, list):
        slug_value = "_".join(str(x) for x in slug_value)
    slug = re.sub(r"[^a-zA-Z0-9_]", "_", str(slug_value))[:40] or "short"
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
