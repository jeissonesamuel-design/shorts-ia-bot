import os
import re
import io
import json
import time
import math
import wave
import shutil
import struct
import random
import asyncio
import threading
import subprocess
from concurrent.futures import ThreadPoolExecutor
import requests
import edge_tts
from flask import Flask, request, jsonify
from PIL import Image, ImageDraw, ImageFont
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

try:
    import cairosvg
    TIENE_CAIROSVG = True
except Exception:
    TIENE_CAIROSVG = False

app = Flask(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "9103296553:AAH8ZMBJbT-3_EMSBLKle9vWFNaeo8TmMlE")
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
DEFAULT_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "5932108293")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

CATEGORIAS_VIRALES = [
    "historias reales sorprendentes de países, eventos históricos y personajes únicos",
    "relatos épicos, mitología e historias antiguas con enseñanzas profundas",
    "psicología práctica, comportamiento humano y hábitos silenciosos",
    "experimentos científicos y misterios reales explicados de forma visual",
    "curiosidades del cuerpo humano, el cerebro y la mente"
]

HISTORIAL_TEMAS = []


def enviar_mensaje(chat_id, texto):
    if not chat_id:
        return
    try:
        requests.post(f"{TELEGRAM_API}/sendMessage", json={"chat_id": chat_id, "text": texto}, timeout=15)
    except Exception as e:
        print("Error Telegram msg:", e)


def enviar_video(chat_id, ruta_video, caption=""):
    if not chat_id:
        return
    try:
        with open(ruta_video, "rb") as f:
            requests.post(
                f"{TELEGRAM_API}/sendVideo",
                data={"chat_id": chat_id, "caption": caption},
                files={"video": f},
                timeout=120
            )
    except Exception as e:
        print("Error Telegram video:", e)


def limpiar_json_ia(texto_crudo):
    texto_crudo = texto_crudo.strip()
    bloque = re.search(r"\{.*\}", texto_crudo, re.DOTALL)
    if bloque:
        return json.loads(bloque.group(0))
    return json.loads(texto_crudo)


def obtener_modelos_gemini_disponibles():
    modelos_base = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"]
    try:
        r = requests.get(
            f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}",
            timeout=15
        )
        if r.status_code == 200:
            detectados = []
            for m in r.json().get("models", []):
                nombre = m.get("name", "").replace("models/", "")
                metodos = m.get("supportedGenerationMethods", [])
                if "generateContent" in metodos and "flash" in nombre and "tts" not in nombre and "image" not in nombre:
                    detectados.append(nombre)
            for d in detectados:
                if d not in modelos_base:
                    modelos_base.append(d)
    except Exception:
        pass
    return modelos_base


def llamar_gemini(prompt, json_mode=False, timeout=95):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY no configurada en las variables de entorno de Render.")

    modelos = obtener_modelos_gemini_disponibles()
    ultimo_error = None

    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.75,
                "maxOutputTokens": 8192
            }
        }
        if json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"

        try:
            r = requests.post(url, json=payload, timeout=timeout)
            if r.status_code == 200:
                data = r.json()
                candidatos = data.get("candidates", [])
                if candidatos:
                    partes = candidatos[0].get("content", {}).get("parts", [])
                    texto = "".join(p.get("text", "") for p in partes).strip()
                    if texto:
                        return texto
            ultimo_error = f"HTTP {r.status_code} ({modelo}): {r.text[:220]}"
        except Exception as e:
            ultimo_error = f"{modelo}: {e}"

    raise RuntimeError(f"Fallo en Gemini API: {ultimo_error}")


def llamar_ia_texto(prompt, json_mode=False, timeout=95):
    if GEMINI_API_KEY:
        return llamar_gemini(prompt, json_mode=json_mode, timeout=timeout)

    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "model": "openai",
        "seed": random.randint(1, 999999)
    }
    if json_mode:
        payload["jsonMode"] = True
    r = requests.post("https://text.pollinations.ai/", json=payload, timeout=timeout)
    return r.text.strip()


def generar_tema_nuevo_ia():
    cat = random.choice(CATEGORIAS_VIRALES)
    evitar = ", ".join(HISTORIAL_TEMAS[-8:]) if HISTORIAL_TEMAS else "ninguno"
    prompt = (
        f"Inventa UN solo tema viral, visual e intrigante para un YouTube Short animado "
        f"en español dentro de la categoría: '{cat}'. "
        f"No repitas ninguno de estos temas anteriores: [{evitar}]. "
        f"Responde únicamente con la frase del tema (máximo 14 palabras), sin comillas ni explicaciones."
    )
    try:
        tema = llamar_ia_texto(prompt, json_mode=False, timeout=30).strip('"').strip("'")
        if 10 <= len(tema) <= 130:
            HISTORIAL_TEMAS.append(tema)
            return tema
    except Exception as e:
        print("Error tema IA:", e)

    respaldo = f"La historia real detrás de {cat} que casi nadie conoce"
    HISTORIAL_TEMAS.append(respaldo)
    return respaldo


def generar_guion_y_svgs_ia(tema):
    colores_cinta = ["azul", "verde", "rojo", "gris"]
    movimientos_validos = ["caminar", "correr", "saltar", "hablar", "acercar"]

    prompt_guion = (
        f"Eres director artístico y guionista de YouTube Shorts animados al estilo exacto del canal @mrsiudi1 "
        f"(ilustraciones vectoriales 2D planas con personajes tipo stickman estilizados que llevan ropa, peinados y objetos "
        f"acordes a su época y contexto, ojos blancos expresivos con pupilas y contornos negros firmes).\n"
        f"Crea una historia atrapante de 50 segundos (entre 130 y 145 palabras en total) sobre: '{tema}'.\n"
        f"Divide la historia en 8 escenas secuenciales (16-18 palabras cada una).\n"
        f"Para cada escena describe por separado:\n"
        f"1) 'fondo': El escenario, arquitectura, época, clima y elementos grandes (ej: selva prehistórica con volcán y T-Rex; "
        f"o calle moderna de Nueva York en 2012 con rascacielos y autos; o templo griego).\n"
        f"2) 'personajes': Los personajes en primer/segundo plano con su VESTIMENTA DE ÉPOCA, peinado, expresión facial y "
        f"objetos en mano actuando la escena (ej: cavernícola con túnica de piel de leopardo y lanza corriendo asustado; "
        f"o ejecutivo con traje y corbata moderna señalando un gráfico).\n"
        f"3) 'movimiento': caminar|correr|saltar|hablar|acercar\n"
        f"Devuelve SOLO JSON válido:\n"
        f'{{"titulo": "Título max 60 chars", "descripcion": "Descripción corta", '
        f'"escenas": [{{"texto": "Frase narrada de 16 a 18 palabras", "cinta": "TITULO 2-3 PALABRAS", '
        f'"color_cinta": "azul|verde|rojo|gris", "movimiento": "caminar|correr|saltar|hablar|acercar", '
        f'"fondo": "Descripción detallada del escenario y época sin personajes humanos", '
        f'"personajes": "Descripción detallada de los personajes estilo @mrsiudi1 con su ropa de época, rostro y acción"}}]}}'
    )

    respuesta = llamar_ia_texto(prompt_guion, json_mode=True, timeout=65)
    data = limpiar_json_ia(respuesta)
    escenas = data.get("escenas", [])[:8]
    if len(escenas) < 4:
        raise RuntimeError("La IA devolvió menos de 4 escenas en el guion.")

    for esc in escenas:
        if esc.get("color_cinta") not in colores_cinta:
            esc["color_cinta"] = "azul"
        if esc.get("movimiento") not in movimientos_validos:
            esc["movimiento"] = "hablar"
        if not esc.get("cinta"):
            esc["cinta"] = "HISTORIA REAL"

    def construir_capas_escena(esc_item):
        desc_fondo = esc_item.get("fondo") or esc_item.get("texto", tema)
        desc_pers = esc_item.get("personajes") or esc_item.get("texto", tema)
        esc_item["svg_fondo"] = pedir_svg_fondo_ia(tema, desc_fondo)
        esc_item["svg_personajes"] = pedir_svg_personajes_ia(tema, desc_pers, desc_fondo)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(construir_capas_escena, escenas))

    data["escenas"] = escenas
    return data


def generar_svg_fondo_respaldo():
    return (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1080' width='720' height='1080'>"
        "<rect x='0' y='0' width='720' height='960' fill='#9ED2F6'/>"
        "<rect x='0' y='960' width='720' height='120' fill='#5FA85B'/>"
        "<line x1='0' y1='960' x2='720' y2='960' stroke='#181A20' stroke-width='5'/>"
        "<polygon points='450,960 560,640 670,960' fill='#7D8A99' stroke='#181A20' stroke-width='4'/>"
        "<circle cx='140' cy='290' r='52' fill='#FFD54F' stroke='#181A20' stroke-width='4'/>"
        "</svg>"
    )


def generar_svg_personaje_respaldo():
    return (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1080' width='720' height='1080'>"
        "<line x1='240' y1='860' x2='220' y2='960' stroke='#181A20' stroke-width='8' stroke-linecap='round'/>"
        "<line x1='280' y1='860' x2='300' y2='960' stroke='#181A20' stroke-width='8' stroke-linecap='round'/>"
        "<rect x='222' y='730' width='76' height='135' rx='14' fill='#3B82F6' stroke='#181A20' stroke-width='5'/>"
        "<line x1='222' y1='760' x2='180' y2='835' stroke='#181A20' stroke-width='8' stroke-linecap='round'/>"
        "<line x1='298' y1='760' x2='355' y2='720' stroke='#181A20' stroke-width='8' stroke-linecap='round'/>"
        "<circle cx='260' cy='670' r='56' fill='#FFFFFF' stroke='#181A20' stroke-width='5'/>"
        "<circle cx='246' cy='665' r='14' fill='#FFFFFF' stroke='#181A20' stroke-width='4'/>"
        "<circle cx='282' cy='665' r='14' fill='#FFFFFF' stroke='#181A20' stroke-width='4'/>"
        "<circle cx='250' cy='665' r='6' fill='#181A20'/>"
        "<circle cx='286' cy='665' r='6' fill='#181A20'/>"
        "<path d='M244,696 Q264,712 284,696' fill='none' stroke='#181A20' stroke-width='4'/>"
        "</svg>"
    )


def pedir_svg_fondo_ia(tema, descripcion_fondo):
    prompt = (
        f"Dibuja el ESCENARIO DE FONDO en SVG 2D plano estilo ilustración animada @mrsiudi1 "
        f"para una historia sobre '{tema}': {descripcion_fondo}.\n"
        f"REGLAS ESTRICTAS:\n"
        f"1. Responde SOLO con XML válido <svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1080' width='720' height='1080'>...</svg>.\n"
        f"2. Usa SOLO colores hexadecimales (#RRGGBB) y contornos negros (#181A20) de grosor 3 a 5. NUNCA hsl(), rgb() ni '&'.\n"
        f"3. Dibuja el cielo/pared desde y=0 hasta y=960, y el suelo/piso/mar desde y=960 hasta y=1080 con línea de horizonte clara en y=960.\n"
        f"4. Ambienta con detalles ricos de la época (edificios, árboles, volcanes, dinosaurios, naves, muebles o vehículos según corresponda), "
        f"pero NO dibujes personas ni texto/números."
    )
    for intento in range(2):
        try:
            resp = llamar_ia_texto(prompt, json_mode=False, timeout=55)
            svg_limpio = sanitizar_svg(resp, descripcion_fondo)
            if TIENE_CAIROSVG:
                cairosvg.svg2png(bytestring=svg_limpio.encode("utf-8"), output_width=360, output_height=540)
            return svg_limpio
        except Exception as e:
            print(f"Reintento SVG fondo ({intento + 1}/2): {e}")
    return generar_svg_fondo_respaldo()


def pedir_svg_personajes_ia(tema, descripcion_personajes, contexto_fondo):
    prompt = (
        f"Dibuja ÚNICAMENTE LOS PERSONAJES Y SUS OBJETOS EN MANO en SVG 2D con FONDO 100% TRANSPARENTE "
        f"al estilo exacto del canal @mrsiudi1 para '{tema}' (escenario: {contexto_fondo}): {descripcion_personajes}.\n"
        f"ESTILO VISUAL OBLIGATORIO DE LOS PERSONAJES (@mrsiudi1):\n"
        f"- Cabeza redonda blanca (#FFFFFF) con contorno negro (#181A20, stroke-width='5'), peinado característico de su época/rol, "
        f"dos ojos blancos grandes con pupilas negras mirando hacia la acción y cejas/boca muy expresivas.\n"
        f"- Extremidades tipo stickman gruesas (#181A20, stroke-width='8', stroke-linecap='round') articuladas en plena acción.\n"
        f"- VESTIMENTA COMPLETA ACORDE A LA ÉPOCA: túnicas de piel prehistóricas, armaduras, trajes modernos con corbata, "
        f"batas de laboratorio, ropa casual o uniformes según el contexto, más los objetos que sostienen.\n"
        f"- Los pies de los personajes deben apoyar exactamente sobre y=960 (zona horizontal x=110 a x=610, altura y=480 a y=960).\n"
        f"REGLAS TÉCNICAS:\n"
        f"1. Responde SOLO con XML válido <svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1080' width='720' height='1080'>...</svg>.\n"
        f"2. NO pongas rectángulo de fondo ni suelo (el lienzo debe ser transparente para superponerse sobre el escenario).\n"
        f"3. Usa SOLO colores hexadecimales (#RRGGBB). NUNCA hsl(), rgb(), '&' ni etiquetas <text>."
    )
    for intento in range(2):
        try:
            resp = llamar_ia_texto(prompt, json_mode=False, timeout=60)
            svg_limpio = sanitizar_svg(resp, descripcion_personajes)
            if TIENE_CAIROSVG:
                cairosvg.svg2png(bytestring=svg_limpio.encode("utf-8"), output_width=360, output_height=540)
            return svg_limpio
        except Exception as e:
            print(f"Reintento SVG personajes ({intento + 1}/2): {e}")
    return generar_svg_personaje_respaldo()


def sanitizar_svg(svg_raw, frase_contexto=""):
    match = re.search(r"<svg[\s\S]*?</svg>", svg_raw or "", re.IGNORECASE)
    if not match:
        raise RuntimeError(f"La IA no devolvió un SVG válido para: {frase_contexto[:40]}")
    svg = match.group(0)
    svg = re.sub(r"<script[\s\S]*?</script>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"<image[\s\S]*?/?>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"<text[\s\S]*?</text>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"<tspan[\s\S]*?</tspan>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", svg)
    if "xmlns=" not in svg:
        svg = svg.replace("<svg", "<svg xmlns='http://www.w3.org/2000/svg'", 1)
    if "viewBox=" not in svg:
        svg = svg.replace("<svg", "<svg viewBox='0 0 720 1080'", 1)
    return svg


def svg_a_imagen_pil(svg_codigo, w=720, h=1080, transparente=False):
    if not TIENE_CAIROSVG:
        raise RuntimeError("cairosvg no está instalado en Render.")
    try:
        png_bytes = cairosvg.svg2png(bytestring=svg_codigo.encode("utf-8"), output_width=w, output_height=h)
    except Exception:
        respaldo = generar_svg_personaje_respaldo() if transparente else generar_svg_fondo_respaldo()
        png_bytes = cairosvg.svg2png(bytestring=respaldo.encode("utf-8"), output_width=w, output_height=h)
    img = Image.open(io.BytesIO(png_bytes))
    return img.convert("RGBA") if transparente else img.convert("RGB")


async def sintetizar_tts(texto, salida_mp3):
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+4%")
    await communicate.save(salida_mp3)


def generar_ambiente_wav(ruta_wav, duracion_seg):
    sample_rate = 22050
    total_samples = int(sample_rate * duracion_seg)
    with wave.open(ruta_wav, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total_samples):
            t = i / sample_rate
            pulso = 0.5 + 0.5 * math.sin(2 * math.pi * 1.2 * t)
            onda = math.sin(2 * math.pi * 65.4 * t) * 0.55 + math.sin(2 * math.pi * 98.0 * t) * 0.45
            val = int(onda * pulso * 780)
            frames.extend(struct.pack("<h", max(-32767, min(32767, val))))
        wf.writeframes(frames)


def obtener_duracion(ruta_audio):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", ruta_audio
    ]
    res = subprocess.check_output(cmd).decode().strip()
    return max(1.2, float(res))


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


def dibujar_cinta_superior(draw, w, texto_cinta, color_cinta, progreso_pop):
    if progreso_pop <= 0.05:
        return
    paletas = {
        "azul": ((74, 108, 148), (54, 82, 118)),
        "verde": ((52, 142, 92), (38, 110, 70)),
        "rojo": ((196, 62, 62), (156, 44, 44)),
        "gris": ((88, 96, 108), (64, 70, 80))
    }
    bg, borde = paletas.get(color_cinta, paletas["azul"])
    font = cargar_fuente(34)

    palabras = texto_cinta.upper().split()
    lineas, actual = [], ""
    for p in palabras:
        prueba = (actual + " " + p).strip()
        if draw.textlength(prueba, font=font) <= w - 180:
            actual = prueba
        else:
            lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)

    for idx, linea in enumerate(lineas[:2]):
        tw = draw.textlength(linea, font=font)
        escala = min(1.0, progreso_pop * 1.6)
        bw = int((tw + 76) * escala)
        bh = 58
        cx = w // 2
        cy = 115 + idx * 66
        x1, y1 = cx - bw // 2, cy - bh // 2
        x2, y2 = cx + bw // 2, cy + bh // 2

        draw.polygon([
            (x1 - 8, y1 + 4), (x2 + 8, y1), (x2 + 2, y2), (x1 - 4, y2 - 3)
        ], fill=bg, outline=borde)
        draw.line([x1 + 10, y1 + 10, x2 - 10, y1 + 10], fill=(255, 255, 255), width=1)
        if escala > 0.75:
            tx = cx - tw / 2
            ty = cy - 18
            draw.text((tx + 2, ty + 2), linea, font=font, fill=(20, 25, 35))
            draw.text((tx, ty), linea, font=font, fill=(255, 255, 255))


def dibujar_subtitulo_palabra_por_palabra(draw, w, h, texto_sub, progreso_tiempo):
    palabras = [p.upper() for p in texto_sub.split() if p.strip()]
    if not palabras:
        return
    idx = min(len(palabras) - 1, int(progreso_tiempo * len(palabras)))
    palabra = palabras[idx]

    font = cargar_fuente(66)
    tw = draw.textlength(palabra, font=font)
    tx = (w - tw) / 2
    ty = 1125

    for dx in (-5, -3, 0, 3, 5):
        for dy in (-5, -3, 0, 3, 5):
            if dx != 0 or dy != 0:
                draw.text((tx + dx, ty + dy), palabra, font=font, fill=(0, 0, 0))

    color_txt = (255, 216, 48) if (idx == len(palabras) - 1 or len(palabra) >= 7) else (255, 255, 255)
    draw.text((tx, ty), palabra, font=font, fill=color_txt)


def construir_video(tema):
    trabajo = f"/tmp/short_{int(time.time())}_{random.randint(100,999)}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        guion = generar_guion_y_svgs_ia(tema)
        escenas = guion["escenas"][:8]
        titulo_tema = guion.get("titulo", tema)

        fps = 24
        w, h = 720, 1280
        clips_escena = []

        for idx, esc in enumerate(escenas):
            mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
            asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
            dur = obtener_duracion(mp3_path) + 0.25
            total_frames = int(math.ceil(dur * fps))

            img_fondo = svg_a_imagen_pil(esc.get("svg_fondo", ""), w=720, h=1080, transparente=False)
            img_pers = svg_a_imagen_pil(esc.get("svg_personajes", ""), w=720, h=1080, transparente=True)
            movimiento = esc.get("movimiento", "hablar")

            frames_dir = os.path.join(trabajo, f"frames_{idx}")
            os.makedirs(frames_dir, exist_ok=True)

            for f_i in range(total_frames):
                t_anim = f_i / fps
                progreso_tiempo = min(1.0, f_i / max(1, int((dur - 0.20) * fps)))

                frame = Image.new("RGB", (w, h), (22, 25, 32))

                # Movimiento suave del fondo (paralaje)
                bg_dx = int(-progreso_tiempo * 18)
                bg_dy = int(math.sin(t_anim * 1.8) * 3)
                frame.paste(img_fondo, (bg_dx, bg_dy))

                # Animación dinámica de los personajes de época según el tipo de acción
                if movimiento == "correr":
                    px = int(-35 + progreso_tiempo * 95)
                    py = -int(abs(math.sin(t_anim * 12.0)) * 16)
                elif movimiento == "caminar":
                    px = int(-25 + progreso_tiempo * 65)
                    py = -int(abs(math.sin(t_anim * 7.0)) * 9)
                elif movimiento == "saltar":
                    px = int(math.sin(t_anim * 3.0) * 14)
                    py = -int(abs(math.sin(t_anim * 5.5)) * 28)
                elif movimiento == "acercar":
                    escala = 1.0 + progreso_tiempo * 0.10
                    nw, nh = int(720 * escala), int(1080 * escala)
                    pers_frame = img_pers.resize((nw, nh), Image.Resampling.BILINEAR)
                    px = -(nw - 720) // 2
                    py = -(nh - 1080) - int(abs(math.sin(t_anim * 6.0)) * 6)
                    frame.paste(pers_frame, (px, py), pers_frame)
                else:
                    px = int(math.sin(t_anim * 3.2) * 8)
                    py = -int(abs(math.sin(t_anim * 6.5)) * 6)

                if movimiento != "acercar":
                    frame.paste(img_pers, (px, py), img_pers)

                draw = ImageDraw.Draw(frame)
                draw.rectangle([0, 1080, w, h], fill=(20, 23, 30))
                draw.line([0, 1080, w, 1080], fill=(15, 17, 22), width=5)

                dibujar_cinta_superior(
                    draw,
                    w,
                    esc.get("cinta", "HISTORIA"),
                    esc.get("color_cinta", "azul"),
                    min(1.0, progreso_tiempo * 3.0)
                )
                dibujar_subtitulo_palabra_por_palabra(draw, w, h, esc["texto"], progreso_tiempo)
                frame.save(os.path.join(frames_dir, f"f_{f_i:05d}.jpg"), quality=88)

            clip_mp4 = os.path.join(trabajo, f"clip_{idx}.mp4")
            subprocess.run([
                "ffmpeg", "-y", "-framerate", str(fps),
                "-i", os.path.join(frames_dir, "f_%05d.jpg"),
                "-i", mp3_path,
                "-af", "apad=pad_dur=0.25",
                "-t", f"{dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", clip_mp4
            ], check=True)
            clips_escena.append(clip_mp4)
            shutil.rmtree(frames_dir, ignore_errors=True)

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
        generar_ambiente_wav(amb_wav, max(dur_total, 58.0))

        video_final = f"/tmp/final_{int(time.time())}.mp4"
        if dur_total > 56.0:
            factor = min(1.25, dur_total / 53.5)
            v_pts = 1.0 / factor
            subprocess.run([
                "ffmpeg", "-y", "-i", video_unido, "-i", amb_wav,
                "-filter_complex",
                f"[0:v]setpts={v_pts:.4f}*PTS[vout];[0:a]atempo={factor:.4f}[va];[va][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", video_final
            ], check=True)
        else:
            subprocess.run([
                "ffmpeg", "-y", "-i", video_unido, "-i", amb_wav,
                "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", video_final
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


def proceso_manual_telegram(chat_id, tema):
    video_path = None
    try:
        motor = "Gemini API" if GEMINI_API_KEY else "respaldo IA"
        enviar_mensaje(chat_id, f"Generando Short estilo @mrsiudi1 (~50s) con {motor} sobre: {tema}...")
        video_path, titulo, _ = construir_video(tema)
        enviar_video(chat_id, video_path, caption=titulo)
    except Exception as e:
        enviar_mensaje(chat_id, f"Error generando video: {e}")
    finally:
        if video_path and os.path.exists(video_path):
            os.remove(video_path)


def proceso_automatico_youtube(chat_id, tema):
    video_path = None
    try:
        if chat_id:
            enviar_mensaje(chat_id, f"Auto-Short estilo @mrsiudi1 iniciado: {tema}")
        video_path, titulo, desc = construir_video(tema)
        link_yt = subir_a_youtube(video_path, titulo, desc)
        if chat_id:
            enviar_mensaje(chat_id, f"Short publicado en YouTube:\n{link_yt}")
    except Exception as e:
        print("Error auto-short:", e)
        if chat_id:
            enviar_mensaje(chat_id, f"Error en subida automática a YouTube: {e}")
    finally:
        if video_path and os.path.exists(video_path):
            os.remove(video_path)


@app.route("/", methods=["GET"])
def home():
    return (
        f"Bot SVG Estilo @mrsiudi1 activo (gemini_key={bool(GEMINI_API_KEY)}, cairosvg={TIENE_CAIROSVG}).",
        200
    )


@app.route("/auto-short", methods=["GET", "POST"])
def auto_short():
    tema = generar_tema_nuevo_ia()
    threading.Thread(target=proceso_automatico_youtube, args=(DEFAULT_CHAT_ID, tema)).start()
    return jsonify({"ok": True, "tema": tema}), 200


@app.route(f"/{BOT_TOKEN}", methods=["POST"])
@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(silent=True) or {}
    msg = data.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    texto = msg.get("text", "").strip()

    if chat_id and texto:
        partes = texto.split(None, 1)
        comando = partes[0].split("@")[0].lower()
        argumento = partes[1].strip() if len(partes) > 1 else ""

        if comando == "/start":
            enviar_mensaje(chat_id, f"Bot Estilo @mrsiudi1 listo. Tu Chat ID es: {chat_id}\nUsa /short [prompt] o /subir [prompt].")
        elif comando == "/short":
            tema = argumento or generar_tema_nuevo_ia()
            threading.Thread(target=proceso_manual_telegram, args=(chat_id, tema)).start()
        elif comando == "/subir":
            tema = argumento or generar_tema_nuevo_ia()
            threading.Thread(target=proceso_automatico_youtube, args=(chat_id, tema)).start()

    return jsonify({"ok": True}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
