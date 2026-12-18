import os
import re
import sys
import io
import json
import time
import math
import wave
import shutil
import struct
import random
import asyncio
import urllib.parse
import subprocess
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from motor_2d import obtener_ficha_personaje, dibujar_personaje_2d, svg_a_imagen

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
HF_TOKEN = os.environ.get("HF_TOKEN", "").strip()
MARCA_DE_AGUA = os.environ.get("WATERMARK_TEXT", "").strip()

CATEGORIAS_VIRALES = [
    "historias reales sorprendentes de países, eventos históricos y personajes únicos",
    "relatos épicos, fábulas filosóficas e historias antiguas con giros inesperados",
    "psicología práctica, comportamiento humano y experimentos sociales reales",
    "misterios científicos, escalas del universo y paradojas explicadas visualmente",
    "casos de dinero, negocios, inventos locos y decisiones que cambiaron el mundo",
    "supervivencia extrema, hazañas humanas y momentos límite de la historia"
]

ESQUEMA_HISTORIA_2D = {
    "type": "OBJECT",
    "properties": {
        "titulo": {"type": "STRING"},
        "descripcion": {"type": "STRING"},
        "reparto": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "id": {"type": "STRING"},
                    "nombre": {"type": "STRING"},
                    "rol_tipo": {"type": "STRING"},
                    "color_piel": {"type": "STRING"},
                    "color_pelo": {"type": "STRING"},
                    "color_ropa": {"type": "STRING"},
                    "color_pantalon": {"type": "STRING"},
                    "color_acento": {"type": "STRING"},
                    "gafas": {"type": "BOOLEAN"},
                    "bata": {"type": "BOOLEAN"},
                    "barba": {"type": "BOOLEAN"},
                    "sombrero": {"type": "STRING"}
                },
                "required": [
                    "id", "nombre", "rol_tipo", "color_ropa",
                    "color_pantalon", "color_acento", "sombrero"
                ]
            }
        },
        "escenas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "etiqueta_tiempo": {"type": "STRING"},
                    "texto": {"type": "STRING"},
                    "fondo_vacio_en": {"type": "STRING"},
                    "prop_svg": {"type": "STRING"},
                    "posicion_prop": {"type": "STRING"},
                    "actores": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "id_personaje": {"type": "STRING"},
                                "posicion": {"type": "STRING"},
                                "accion": {"type": "STRING"},
                                "expresion": {"type": "STRING"},
                                "habla": {"type": "BOOLEAN"}
                            },
                            "required": ["id_personaje", "posicion", "accion", "expresion", "habla"]
                        }
                    },
                    "movimiento_camara": {"type": "STRING"},
                    "sfx": {"type": "STRING"}
                },
                "required": [
                    "etiqueta_tiempo", "texto", "fondo_vacio_en",
                    "prop_svg", "actores", "movimiento_camara", "sfx"
                ]
            }
        }
    },
    "required": ["titulo", "descripcion", "reparto", "escenas"]
}


def enviar_mensaje(chat_id, texto):
    if not chat_id or not BOT_TOKEN:
        return
    try:
        requests.post(f"{TELEGRAM_API}/sendMessage", json={"chat_id": chat_id, "text": texto}, timeout=15)
    except Exception as e:
        print("Error Telegram msg:", e)


def enviar_video(chat_id, ruta_video, caption=""):
    if not chat_id or not BOT_TOKEN:
        return
    try:
        with open(ruta_video, "rb") as f:
            r = requests.post(
                f"{TELEGRAM_API}/sendVideo",
                data={"chat_id": chat_id, "caption": caption},
                files={"video": f},
                timeout=180
            )
            if r.status_code != 200:
                print("Respuesta error Telegram video:", r.text)
    except Exception as e:
        print("Error Telegram video:", e)


def llamar_gemini(prompt, schema=None, usar_busqueda=False, timeout=75):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY no configurada en GitHub Secrets.")

    modelos = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]
    ultimo_error = None

    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
        gen_cfg = {"temperature": 0.8, "maxOutputTokens": 12288}
        if schema:
            gen_cfg["responseMimeType"] = "application/json"
            gen_cfg["responseSchema"] = schema

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg
        }
        if usar_busqueda:
            payload["tools"] = [{"google_search": {}}]

        try:
            r = requests.post(url, json=payload, timeout=timeout)
            if r.status_code == 200:
                candidatos = r.json().get("candidates", [])
                if candidatos:
                    partes = candidatos[0].get("content", {}).get("parts", [])
                    texto = "".join(p.get("text", "") for p in partes).strip()
                    if texto:
                        return texto
            ultimo_error = f"HTTP {r.status_code} ({modelo}): {r.text[:180]}"
        except Exception as e:
            ultimo_error = f"{modelo}: {e}"

    raise RuntimeError(f"Fallo Gemini: {ultimo_error}")


def investigar_estetica_tema(tema):
    """Usa Google Search grounding en Gemini para guiar ropa, colores y escenarios 2D."""
    prompt = (
        f"Describe brevemente en un solo párrafo la estética visual real del tema: '{tema}'. "
        f"Incluye: 1) época o lugar exacto, 2) vestimenta y colores hexadecimales representativos "
        f"de los personajes (ej. gorra, boina, casco, traje), y 3) 4 escenarios icónicos que deben "
        f"aparecer de fondo en una animación 2D estilo The Infographics Show."
    )
    try:
        return llamar_gemini(prompt, schema=None, usar_busqueda=True, timeout=45)
    except Exception as e:
        print(f"Aviso investigación web (fallback sin búsqueda): {e}")
        return f"Mantén fidelidad total a la época, colores y escenarios propios de: {tema}"


def generar_tema_viral():
    cat = random.choice(CATEGORIAS_VIRALES)
    prompt = (
        f"Inventa UN solo tema narrativo viral y visual para un YouTube Short animado "
        f"en español dentro de la categoría: '{cat}'. "
        f"Responde únicamente con la frase del tema (máximo 14 palabras), sin comillas."
    )
    try:
        tema = llamar_gemini(prompt, schema=None, timeout=30).strip('"').strip("'")
        if 8 <= len(tema) <= 130:
            return tema
    except Exception:
        pass
    return f"La historia oculta detrás de {cat} que nadie te contó"


def generar_guion_2d(tema, guia_visual):
    roles_validos = ["cientifico", "doctor", "militar", "ejecutivo", "civil"]
    sombreros_validos = ["ninguno", "boina", "gorra", "casco"]
    acciones_validas = ["idle", "explicar", "senalar", "asustado", "caminar", "celebrar"]
    expresiones_validas = ["normal", "sorprendido", "enojado", "triste", "aterrado"]
    posiciones_validas = ["izq", "centro", "der"]
    movimientos_cam = ["zoom_punch", "zoom_in", "zoom_out", "pan_izq", "pan_der"]
    sfxs_validos = ["whoosh", "impact", "sparkle"]

    prompt = (
        f"Eres director de animación 2D estilo 'Un Minuto de Por Qué' / 'The Infographics Show'.\n"
        f"Crea un Short viral explicativo (~52 segundos, 140 a 160 palabras) sobre: '{tema}'.\n"
        f"GUÍA VISUAL INVESTIGADA EN INTERNET (Úsala obligatoriamente para colores, ropa y escenarios):\n"
        f"{guia_visual}\n\n"
        f"Divide la historia en exactamente 9 escenas secuenciales (15 a 18 palabras por escena en 'texto').\n\n"
        f"REGLAS ESTRICTAS:\n"
        f"1. 'texto': 100% EN ESPAÑOL. Prohibido colar palabras en inglés (ej. usa 'protección', no 'protection').\n"
        f"2. 'reparto': Crea de 2 a 3 personajes fijos con 'id' ('p1', 'p2', 'p3'), 'nombre', 'rol_tipo' de {roles_validos}, "
        f"colores HEX reales ('color_ropa', 'color_pantalon', 'color_acento', 'color_pelo', 'color_piel') acordes al tema, "
        f"y 'sombrero' de {sombreros_validos}.\n"
        f"3. 'fondo_vacio_en' (EN INGLÉS): Describe SOLAMENTE el escenario vacío SIN PERSONAS ni animales, "
        f"incluyendo siempre la época/atmósfera exacta y los colores dominantes de la guía visual.\n"
        f"4. 'actores': De 1 a 2 personajes del 'reparto'. Usa 'posicion' de {posiciones_validas}, 'accion' de {acciones_validas}, "
        f"'expresion' de {expresiones_validas}, y 'habla': true para quien narra/reacciona.\n"
        f"5. 'etiqueta_tiempo': Texto corto arriba en español (ej. 'EL INICIO', 'DÍA 15', 'LA CLAVE').\n"
        f"6. 'movimiento_camara': elige uno de {movimientos_cam}. La Escena 1 DEBE ser 'zoom_punch'.\n"
        f"7. 'sfx': elige uno de {sfxs_validos}.\n"
        f"8. 'prop_svg': Escribe el código XML completo de un '<svg viewBox=\"0 0 400 400\">...</svg>' "
        f"LIMPIO, estilo vector 2D plano con contornos negros (#12161E), que represente UN objeto "
        f"clave inventado específicamente para esta escena del tema (ej. bandera de Venezuela, espada, "
        f"cámara de gas, coche futurista, etc.). Si no aplica ningún objeto, deja string vacío."
    )

    data = None
    ultimo_err = None
    for intento in range(3):
        try:
            crudo = llamar_gemini(prompt, schema=ESQUEMA_HISTORIA_2D, timeout=75)
            data = json.loads(crudo)
            if len(data.get("escenas", [])) >= 5:
                break
        except Exception as e:
            ultimo_err = e
            print(f"Reintentando guion 2D ({intento + 1}/3): {e}")
            time.sleep(1.5)

    if not data or len(data.get("escenas", [])) < 5:
        raise RuntimeError(f"No se pudo generar el guion 2D tras 3 intentos: {ultimo_err}")

    escenas = data.get("escenas", [])[:9]
    for idx, esc in enumerate(escenas):
        if esc.get("movimiento_camara") not in movimientos_cam:
            esc["movimiento_camara"] = "zoom_punch" if idx == 0 else "zoom_in"
        if idx == 0:
            esc["movimiento_camara"] = "zoom_punch"
        if esc.get("sfx") not in sfxs_validos:
            esc["sfx"] = "whoosh"

    data["escenas"] = escenas
    return data


def imagen_es_valida(img):
    gris = img.convert("L").resize((64, 64))
    pixels = list(gris.getdata())
    brillo = sum(pixels) / len(pixels)
    varianza = sum((p - brillo) ** 2 for p in pixels) / len(pixels)
    return brillo > 16.0 and math.sqrt(varianza) > 10.0


def generar_fondo_vacio(desc_fondo_en, seed, ruta_salida, w=1080, h=1920):
    prompt = (
        f"2D flat vector background illustration like The Infographics Show, "
        f"empty scene, no people, no characters, no humans, no text, clean black outlines, "
        f"consistent atmospheric lighting, vertical 9:16. Scene: {desc_fondo_en}"
    )
    prompt_limpio = re.sub(r"\s+", " ", prompt).strip()[:650]
    prompt_url = urllib.parse.quote(prompt_limpio)

    time.sleep(7.0)
    for intento in range(4):
        try:
            url = (
                f"https://image.pollinations.ai/prompt/{prompt_url}"
                f"?width=768&height=1344&seed={seed + intento * 31}&model=flux&nologo=true&private=true"
            )
            r = requests.get(url, timeout=65)
            if r.status_code == 200 and len(r.content) > 15000:
                img = Image.open(io.BytesIO(r.content)).convert("RGB")
                if img.size[0] >= 400 and imagen_es_valida(img):
                    iw, ih = img.size
                    img = img.crop((0, 0, iw, int(ih * 0.96)))
                    img = img.resize((w, h), Image.Resampling.LANCZOS)
                    img.save(ruta_salida, quality=94)
                    return
        except Exception as e:
            print(f"Aviso fondo Pollinations (intento {intento + 1}): {e}")
        time.sleep(6.0 + intento * 2.5)

    if HF_TOKEN:
        headers = {"Authorization": f"Bearer {HF_TOKEN}"}
        try:
            hf_url = "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell"
            r = requests.post(hf_url, headers=headers, json={"inputs": prompt_limpio}, timeout=60)
            if r.status_code == 200 and len(r.content) > 15000:
                img = Image.open(io.BytesIO(r.content)).convert("RGB")
                if imagen_es_valida(img):
                    img = img.resize((w, h), Image.Resampling.LANCZOS)
                    img.save(ruta_salida, quality=94)
                    return
        except Exception as e:
            print(f"Aviso HF fondo: {e}")

    img = Image.new("RGB", (w, h), (26, 34, 52))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        c = int(26 + (y / h) * 42)
        draw.line([(0, y), (w, y)], fill=(c, c + 8, c + 24))
    draw.rectangle([0, int(h * 0.72), w, h], fill=(20, 26, 38))
    img.save(ruta_salida, quality=90)


def extraer_envolvente_boca(mp3_path, fps, total_frames):
    wav_tmp = mp3_path + ".env.wav"
    subprocess.run([
        "ffmpeg", "-y", "-i", mp3_path, "-ac", "1", "-ar", "8000", wav_tmp
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    envolvente = [0.0] * total_frames
    if os.path.exists(wav_tmp):
        try:
            with wave.open(wav_tmp, "rb") as wf:
                sr = wf.getframerate()
                datos = wf.readframes(wf.getnframes())
            muestras = struct.unpack("<" + "h" * (len(datos) // 2), datos)
            paso = max(1, int(sr / fps))
            max_rms = 1.0
            vals = []
            for i in range(total_frames):
                seg = muestras[i * paso:(i + 1) * paso]
                rms = math.sqrt(sum(m * m for m in seg) / len(seg)) if seg else 0.0
                vals.append(rms)
                if rms > max_rms:
                    max_rms = rms
            envolvente = [min(1.0, (v / max_rms) * 1.65) for v in vals]
        except Exception:
            pass
        try:
            os.remove(wav_tmp)
        except Exception:
            pass
    return envolvente


def aplicar_viñeta_suave(img):
    w, h = img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for i in range(380):
        alpha = int((1.0 - (i / 380.0)) * 150)
        draw.line([(0, h - 1 - i), (w, h - 1 - i)], fill=(6, 8, 12, alpha))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def renderizar_camara_fondo(img_base, movimiento, progreso, w=1080, h=1920):
    margen = 1.18
    bw, bh = int(w * margen), int(h * margen)
    lienzo = img_base.resize((bw, bh), Image.Resampling.BILINEAR)
    ease = progreso * progreso * (3.0 - 2.0 * progreso)
    zoom, ox = 1.0, 0.0

    if movimiento == "zoom_punch":
        if progreso < 0.16:
            p = progreso / 0.16
            zoom = 1.0 + 0.10 * (1.0 - (1.0 - p) ** 3)
        else:
            zoom = 1.10 + 0.03 * ease
    elif movimiento == "zoom_in":
        zoom = 1.0 + 0.12 * ease
    elif movimiento == "zoom_out":
        zoom = 1.12 - 0.11 * ease
    elif movimiento == "pan_izq":
        zoom = 1.07
        ox = (0.5 - ease) * (bw * 0.08)
    elif movimiento == "pan_der":
        zoom = 1.07
        ox = (ease - 0.5) * (bw * 0.08)

    cw = int(w / zoom * margen)
    ch = int(h / zoom * margen)
    x0 = int(max(0, min(bw - cw, bw / 2.0 + ox - cw / 2.0)))
    y0 = int(max(0, min(bh - ch, bh / 2.0 - ch / 2.0)))
    return lienzo.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.Resampling.BILINEAR)


def cargar_fuente(tam):
    for r in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    ):
        if os.path.exists(r):
            try:
                return ImageFont.truetype(r, tam)
            except Exception:
                pass
    return ImageFont.load_default()


def dibujar_etiqueta_etapa(draw, w, etiqueta):
    etq = (etiqueta or "").strip().upper()
    if not etq:
        return
    font = cargar_fuente(42)
    tw = draw.textlength(etq, font=font)
    pad_x, pad_y = 28, 14
    box_w, box_h = tw + pad_x * 2, 54 + pad_y
    x0, y0 = (w - box_w) / 2, 215
    draw.rounded_rectangle([x0, y0, x0 + box_w, y0 + box_h], radius=16, fill=(255, 204, 0), outline=(15, 18, 25), width=5)
    draw.text((x0 + pad_x, y0 + 10), etq, font=font, fill=(15, 18, 25))


def dibujar_subtitulo_hd(draw, w, texto_sub, progreso_tiempo):
    palabras = [p for p in texto_sub.split() if p.strip()]
    if not palabras:
        return
    idx = min(len(palabras) - 1, int(progreso_tiempo * len(palabras)))
    palabra = palabras[idx]
    font = cargar_fuente(90)
    tw = draw.textlength(palabra, font=font)
    tx, ty = (w - tw) / 2, 1545
    for dx in range(-8, 9):
        for dy in range(-8, 9):
            if dx * dx + dy * dy <= 64:
                draw.text((tx + dx, ty + dy), palabra, font=font, fill=(8, 10, 14))
    palabra_limpia = re.sub(r"[^\wáéíóúÁÉÍÓÚñÑ]", "", palabra)
    es_clave = (len(palabra_limpia) >= 6) or (idx == len(palabras) - 1)
    color_txt = (255, 210, 42) if es_clave else (255, 255, 255)
    draw.text((tx, ty), palabra, font=font, fill=color_txt)


def dibujar_marca_agua_hd(draw, w, t_anim):
    if not MARCA_DE_AGUA:
        return
    font = cargar_fuente(32)
    tw = draw.textlength(MARCA_DE_AGUA, font=font)
    x = int((w - tw) / 2 + math.sin(t_anim * 1.4) * 18)
    y = 135
    draw.text((x + 3, y + 3), MARCA_DE_AGUA, font=font, fill=(10, 12, 18))
    draw.text((x, y), MARCA_DE_AGUA, font=font, fill=(240, 245, 255))


async def sintetizar_tts(texto, salida_mp3):
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+8%")
    await communicate.save(salida_mp3)


def generar_sfx_escena(ruta_wav, duracion_seg, tipo_sfx="whoosh"):
    sample_rate = 44100
    total_samples = int(sample_rate * duracion_seg)
    rng = random.Random(42)
    with wave.open(ruta_wav, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total_samples):
            t = i / sample_rate
            val = 0.0
            if t < 0.30:
                env = math.sin(math.pi * (t / 0.30))
                val += rng.uniform(-1.0, 1.0) * env * 1450
            if tipo_sfx == "impact" and t < 0.48:
                env_imp = math.exp(-t * 8.5)
                freq_imp = 96.0 * math.exp(-t * 4.2) + 34.0
                val += math.sin(2 * math.pi * freq_imp * t) * env_imp * 4000
            elif tipo_sfx == "sparkle" and t < 0.48:
                env_sp = math.exp(-t * 6.8)
                val += (math.sin(2 * math.pi * 880 * t) + 0.5 * math.sin(2 * math.pi * 1320 * t)) * env_sp * 1200
            frames.extend(struct.pack("<h", max(-32767, min(32767, int(val)))))
        wf.writeframes(frames)


def generar_ambiente_wav(ruta_wav, duracion_seg):
    sample_rate = 44100
    total_samples = int(sample_rate * duracion_seg)
    with wave.open(ruta_wav, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total_samples):
            t = i / sample_rate
            pulso = 0.5 + 0.5 * math.sin(2 * math.pi * 1.15 * t)
            onda = math.sin(2 * math.pi * 65.4 * t) * 0.55 + math.sin(2 * math.pi * 98.0 * t) * 0.45
            val = int(onda * pulso * 720)
            frames.extend(struct.pack("<h", max(-32767, min(32767, val))))
        wf.writeframes(frames)


def obtener_duracion(ruta_audio):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", ruta_audio
    ]
    res = subprocess.check_output(cmd).decode().strip()
    return max(1.2, float(res))


def renderizar_clip_2d(idx, esc, mapa_fichas, seed_base, trabajo, fps, w, h):
    mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
    asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
    dur_voz = obtener_duracion(mp3_path)
    dur = dur_voz + 0.28
    total_frames = int(math.ceil(dur * fps))

    envolvente_boca = extraer_envolvente_boca(mp3_path, fps, total_frames)

    sfx_wav = os.path.join(trabajo, f"sfx_{idx}.wav")
    generar_sfx_escena(sfx_wav, dur, tipo_sfx=esc.get("sfx", "whoosh"))

    escena_dir = os.path.join(trabajo, f"escena_2d_{idx}")
    os.makedirs(escena_dir, exist_ok=True)

    fondo_path = os.path.join(escena_dir, "fondo.jpg")
    generar_fondo_vacio(esc["fondo_vacio_en"], seed_base + idx * 17, fondo_path, w=w, h=h)
    img_fondo = Image.open(fondo_path).convert("RGB")
    img_fondo = ImageEnhance.Brightness(img_fondo).enhance(0.88)
    img_fondo = ImageEnhance.Contrast(img_fondo).enhance(1.06)

    # Renderiza el objeto/prop SVG dinámico inventado por Gemini para esta escena
    img_prop = svg_a_imagen(esc.get("prop_svg", ""), ancho=440, alto=440)

    movimiento = esc.get("movimiento_camara", "zoom_in")
    etiqueta = esc.get("etiqueta_tiempo", "")
    actores = esc.get("actores", [])[:2]

    frames_dir = os.path.join(escena_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    for f_i in range(total_frames):
        t_anim = f_i / fps
        progreso_clip = f_i / max(1, total_frames - 1)
        progreso_voz = min(1.0, f_i / max(1, int(dur_voz * fps)))

        frame = renderizar_camara_fondo(img_fondo, movimiento, progreso_clip, w=w, h=h)

        # Pega el objeto SVG dinámico con un flotado suave detrás de los personajes
        if img_prop is not None:
            desplaz_y = int(math.sin(t_anim * 2.8) * 14)
            prop_x = int(w * 0.50 - img_prop.width / 2)
            prop_y = int(h * 0.25 + desplaz_y)
            frame_rgba = frame.convert("RGBA")
            frame_rgba.alpha_composite(img_prop, (prop_x, prop_y))
            frame = frame_rgba.convert("RGB")

        for a_idx, act in enumerate(actores):
            pid = act.get("id_personaje", "p1")
            ficha = mapa_fichas.get(pid, obtener_ficha_personaje({"rol_tipo": "civil"}, a_idx))
            pos = act.get("posicion", "centro")
            if len(actores) == 1:
                cx, espejo, escala = w * 0.50, False, 1.32
            else:
                if pos == "izq" or (pos == "centro" and a_idx == 0):
                    cx, espejo, escala = w * 0.30, False, 1.15
                else:
                    cx, espejo, escala = w * 0.70, True, 1.15

            boca_val = envolvente_boca[f_i] if act.get("habla", True) else 0.0
            frame = dibujar_personaje_2d(
                frame,
                cx=cx,
                pies_y=1470,
                escala=escala,
                ficha=ficha,
                t_anim=t_anim,
                accion=act.get("accion", "explicar"),
                expresion=act.get("expresion", "normal"),
                boca_abierta=boca_val,
                espejo=espejo,
                seed_id=a_idx * 10 + idx
            )

        frame = aplicar_viñeta_suave(frame)
        draw = ImageDraw.Draw(frame)
        dibujar_marca_agua_hd(draw, w, t_anim)
        dibujar_etiqueta_etapa(draw, w, etiqueta)
        dibujar_subtitulo_hd(draw, w, esc["texto"], progreso_voz)
        frame.save(os.path.join(frames_dir, f"f_{f_i:05d}.jpg"), quality=89)

    clip_mp4 = os.path.join(trabajo, f"clip_{idx}.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-framerate", str(fps),
        "-i", os.path.join(frames_dir, "f_%05d.jpg"),
        "-i", mp3_path,
        "-i", sfx_wav,
        "-filter_complex", "[1:a]apad=pad_dur=0.28[v];[v][2:a]amix=inputs=2:duration=first:dropout_transition=1[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-t", f"{dur:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", clip_mp4
    ], check=True)
    shutil.rmtree(escena_dir, ignore_errors=True)
    return clip_mp4


def construir_video_hd(tema):
    trabajo = f"/tmp/short_2d_{int(time.time())}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        print(f"Investigando estética visual del tema: {tema}...")
        guia_visual = investigar_estetica_tema(tema)
        guion = generar_guion_2d(tema, guia_visual)
        escenas = guion["escenas"][:9]
        mapa_fichas = {}
        for r_i, p in enumerate(guion.get("reparto", [])):
            if "id" in p:
                mapa_fichas[p["id"]] = obtener_ficha_personaje(p, r_i)

        titulo_tema = guion.get("titulo", tema)
        seed_base = random.randint(1000, 95000)

        fps, w, h = 30, 1080, 1920
        clips_escena = []
        for i in range(len(escenas)):
            print(f"Renderizando escena 2D animada {i + 1}/{len(escenas)}...")
            clip = renderizar_clip_2d(i, escenas[i], mapa_fichas, seed_base, trabajo, fps, w, h)
            clips_escena.append(clip)

        lista_txt = os.path.join(trabajo, "lista.txt")
        with open(lista_txt, "w") as f:
            for c in clips_escena:
                f.write(f"file '{c}'\n")

        video_unido = os.path.join(trabajo, "video_unido.mp4")
        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista_txt,
            "-c", "copy", video_unido
        ], check=True)

        dur_total = obtener_duracion(video_unido)
        amb_wav = os.path.join(trabajo, "ambiente.wav")
        generar_ambiente_wav(amb_wav, max(dur_total, 60.0))

        video_final = f"/tmp/final_1080p_{int(time.time())}.mp4"
        if dur_total > 57.5:
            factor = min(1.25, dur_total / 55.5)
            v_pts = 1.0 / factor
            subprocess.run([
                "ffmpeg", "-y", "-i", video_unido, "-i", amb_wav,
                "-filter_complex",
                f"[0:v]setpts={v_pts:.4f}*PTS[vout];[0:a]atempo={factor:.4f}[va];[va][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", video_final
            ], check=True)
        else:
            subprocess.run([
                "ffmpeg", "-y", "-i", video_unido, "-i", amb_wav,
                "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", video_final
            ], check=True)

        return video_final, titulo_tema, guion.get("descripcion", tema)
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)


def subir_a_youtube(ruta_video, titulo, descripcion):
    creds = Credentials(
        token=None,
        refresh_token=os.environ.get("YT_REFRESH_TOKEN"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ.get("YT_CLIENT_ID"),
        client_secret=os.environ.get("YT_CLIENT_SECRET"),
        scopes=["https://www.googleapis.com/auth/youtube.upload"]
    )
    youtube = build("youtube", "v3", credentials=creds)
    cuerpo = {
        "snippet": {
            "title": (titulo[:90] + " #Shorts").strip(),
            "description": descripcion + "\n\n#Shorts #Animacion #Historias #Curiosidades",
            "tags": ["Shorts", "animacion", "historias", "curiosidades"],
            "categoryId": "22"
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False
        }
    }
    media = MediaFileUpload(ruta_video, chunksize=-1, resumable=True, mimetype="video/mp4")
    req = youtube.videos().insert(part="snippet,status", body=cuerpo, media_body=media)
    resp = req.execute()
    return f"https://youtube.com/shorts/{resp['id']}"


if __name__ == "__main__":
    print("Iniciando motor 2D Vectorial Animado con props SVG dinámicos...")
    chat_id = os.environ.get("INPUT_CHAT_ID", "").strip()
    tema_in = os.environ.get("INPUT_TEMA", "").strip()
    subir_yt = os.environ.get("INPUT_SUBIR_YT", "false").strip().lower() == "true"

    tema_final = tema_in if tema_in else generar_tema_viral()

    video_path = None
    try:
        enviar_mensaje(chat_id, f"🎬 Investigando estética y animando Short 2D:\n«{tema_final}»...")
        video_path, titulo, desc = construir_video_hd(tema_final)
        if subir_yt:
            link_yt = subir_a_youtube(video_path, titulo, desc)
            enviar_mensaje(chat_id, f"✅ Publicado en YouTube Shorts:\n{link_yt}")
        enviar_video(chat_id, video_path, caption=f"🎬 {titulo}")
        print("Proceso completado con éxito.")
    except Exception as e:
        print(f"ERROR CRÍTICO: {e}")
        enviar_mensaje(chat_id, f"❌ Error en GitHub Actions: {e}")
        sys.exit(1)
    finally:
        if video_path and os.path.exists(video_path):
            os.remove(video_path)
