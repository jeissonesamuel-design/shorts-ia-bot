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
MARCA_DE_AGUA = os.environ.get("WATERMARK_TEXT", "@unminutodeporques")

CATEGORIAS_VIRALES = [
    "historias reales sorprendentes de países, eventos históricos y personajes únicos",
    "relatos épicos, fábulas filosóficas e historias antiguas con giros inesperados",
    "psicología práctica, comportamiento humano y experimentos sociales reales",
    "misterios científicos, escalas del universo y paradojas explicadas visualmente",
    "historias de distintas épocas: desde la prehistoria hasta eventos modernos"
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
    planos_validos = ["plano_medio", "plano_general", "primer_plano", "corte_subterraneo"]
    movimientos_validos = ["zoom_in", "zoom_out", "pan_izq", "pan_der", "rebote"]

    prompt_guion = (
        f"Eres director de animación y guionista de YouTube Shorts con la estética exacta de 'unminutodeporques' "
        f"(ilustraciones vectoriales 2D limpias a pantalla completa 9:16 con cielos degradados, arquitectura detallada, "
        f"personajes tipo stickman estilizados con cabeza blanca redonda, vestimenta completa de época, cabellos/barbas detallados, "
        f"ojos blancos expresivos y cortes cinematográficos variados: planos generales, primeros planos de objetos/rostros y cortes subterráneos).\n"
        f"Crea una historia narrativa atrapante de 50 segundos (entre 130 y 145 palabras en total) sobre: '{tema}'.\n"
        f"Divide la historia en 8 escenas secuenciales (16-18 palabras cada una), variando los planos cinematográficos.\n"
        f"Para cada escena define:\n"
        f"- 'plano': 'plano_medio' | 'plano_general' | 'primer_plano' | 'corte_subterraneo'\n"
        f"- 'movimiento': 'zoom_in' | 'zoom_out' | 'pan_izq' | 'pan_der' | 'rebote'\n"
        f"- 'fondo': Escenario completo de la época (ej: selva prehistórica con volcanes y dinosaurios; o ciudad moderna de 2012 con edificios; "
        f"o interior con vitrina brillante; o terreno con corte subterráneo).\n"
        f"- 'personajes': Personajes con su VESTIMENTA DE ÉPOCA exacta, peinados, expresiones faciales y objetos en mano "
        f"(si es primer_plano de un objeto sin personas, deja 'ninguno').\n"
        f"Devuelve SOLO JSON válido:\n"
        f'{{"titulo": "Título max 60 chars", "descripcion": "Descripción corta", '
        f'"escenas": [{{"texto": "Frase narrada de 16 a 18 palabras", "plano": "plano_medio|plano_general|primer_plano|corte_subterraneo", '
        f'"movimiento": "zoom_in|zoom_out|pan_izq|pan_der|rebote", '
        f'"fondo": "Descripción detallada del escenario y época sin personajes", '
        f'"personajes": "Descripción detallada de los personajes con ropa de época, rostro y objetos, o ninguno"}}]}}'
    )

    respuesta = llamar_ia_texto(prompt_guion, json_mode=True, timeout=65)
    data = limpiar_json_ia(respuesta)
    escenas = data.get("escenas", [])[:8]
    if len(escenas) < 4:
        raise RuntimeError("La IA devolvió menos de 4 escenas en el guion.")

    for esc in escenas:
        if esc.get("plano") not in planos_validos:
            esc["plano"] = "plano_medio"
        if esc.get("movimiento") not in movimientos_validos:
            esc["movimiento"] = "zoom_in"

    def construir_capas_escena(esc_item):
        desc_fondo = esc_item.get("fondo") or esc_item.get("texto", tema)
        desc_pers = esc_item.get("personajes", "ninguno")
        plano = esc_item.get("plano", "plano_medio")
        esc_item["svg_fondo"] = pedir_svg_fondo_ia(tema, desc_fondo, plano)
        if desc_pers and desc_pers.strip().lower() not in ("ninguno", "none", "ninguna", ""):
            esc_item["svg_personajes"] = pedir_svg_personajes_ia(tema, desc_pers, desc_fondo, plano)
        else:
            esc_item["svg_personajes"] = None

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(construir_capas_escena, escenas))

    data["escenas"] = escenas
    return data


def generar_svg_fondo_respaldo():
    return (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1280' width='720' height='1280'>"
        "<defs><linearGradient id='sky' x1='0' y1='0' x2='0' y2='1'>"
        "<stop offset='0%' stop-color='#1B1F3B'/><stop offset='100%' stop-color='#4A6FA5'/></linearGradient></defs>"
        "<rect x='0' y='0' width='720' height='920' fill='url(#sky)'/>"
        "<rect x='0' y='920' width='720' height='360' fill='#B5653B'/>"
        "<line x1='0' y1='920' x2='720' y2='920' stroke='#181A20' stroke-width='5'/>"
        "<circle cx='560' cy='240' r='45' fill='#FFF3B0' opacity='0.85'/>"
        "</svg>"
    )


def pedir_svg_fondo_ia(tema, descripcion_fondo, plano):
    guia_plano = {
        "plano_general": "Encuadre abierto panorámico: muestra arquitectura completa, horizonte en y=920, cielo degradado arriba y terreno/suelo abajo.",
        "primer_plano": "Encuadre cerrado (close-up) de un objeto, vitrina, documento o interior con fondo desenfocado/simple y brillos decorativos.",
        "corte_subterraneo": "Encuadre dividido: superficie arriba (y=0..480) y subsuelo de tierra/roca debajo (y=480..1280) con una cámara, túnel o pergamino subterráneo.",
        "plano_medio": "Encuadre cinematográfico a altura de los personajes con horizonte limpio en y=920, cielo con degradado suave (<linearGradient>) y elementos detallados de la época."
    }.get(plano, "Encuadre limpio con horizonte en y=920.")

    prompt = (
        f"Dibuja el ESCENARIO DE FONDO a pantalla completa vertical (720x1280) en SVG 2D vectorial limpio, "
        f"con la estética visual exacta de 'unminutodeporques' para '{tema}': {descripcion_fondo}.\n"
        f"TIPO DE PLANO: {guia_plano}\n"
        f"ESTILO Y REGLAS:\n"
        f"1. Responde SOLO con XML válido <svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1280' width='720' height='1280'>...</svg>.\n"
        f"2. Usa degradados suaves (<linearGradient>) en cielos/luces y colores hexadecimales (#RRGGBB) con contornos limpios (#181A20, stroke-width='3' o '4').\n"
        f"3. Ambienta fielmente la época y lugar (dinosaurios y volcanes si es prehistoria; edificios y autos si es moderno; arquitectura antigua si es histórico).\n"
        f"4. NO dibujes figuras humanas ni texto largo (solo se permiten rótulos muy cortos si son parte de un cartel del escenario)."
    )
    for intento in range(2):
        try:
            resp = llamar_ia_texto(prompt, json_mode=False, timeout=55)
            svg_limpio = sanitizar_svg(resp, descripcion_fondo, permitir_texto=(plano == "primer_plano"))
            if TIENE_CAIROSVG:
                cairosvg.svg2png(bytestring=svg_limpio.encode("utf-8"), output_width=360, output_height=640)
            return svg_limpio
        except Exception as e:
            print(f"Reintento SVG fondo ({intento + 1}/2): {e}")
    return generar_svg_fondo_respaldo()


def pedir_svg_personajes_ia(tema, descripcion_personajes, contexto_fondo, plano):
    zona_y = "y=580 a y=840 (dentro de la cámara subterránea)" if plano == "corte_subterraneo" else "pies apoyados en y=920 (altura y=460 a y=920)"
    prompt = (
        f"Dibuja ÚNICAMENTE LOS PERSONAJES Y SUS OBJETOS EN MANO en SVG 2D con FONDO 100% TRANSPARENTE (720x1280), "
        f"imitando exactamente el diseño de personajes de 'unminutodeporques' para '{tema}' (escenario: {contexto_fondo}): {descripcion_personajes}.\n"
        f"DISEÑO EXACTO DE LOS PERSONAJES:\n"
        f"- Cabeza redonda grande blanca (#FFFFFF) con contorno negro (#181A20, stroke-width='4'), orejas redondeadas a los lados, "
        f"peinado/barba/sombrero detallado de su época y ojos blancos expresivos con pupilas negras y cejas marcadas.\n"
        f"- Cuerpo estilizado vestido con ROPA COMPLETA DE ÉPOCA (ej: pieles prehistóricas con manchas, pijamas a rayas, suéter con bufanda, "
        f"trajes con corbata, batas, armaduras o túnicas), más brazos y piernas delgadas negras (#181A20, stroke-width='6', stroke-linecap='round') con zapatos ovalados.\n"
        f"- Ubícalos en {zona_y}, zona horizontal x=120 a x=600.\n"
        f"REGLAS TÉCNICAS:\n"
        f"1. Responde SOLO con XML válido <svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1280' width='720' height='1280'>...</svg>.\n"
        f"2. FONDO TRANSPARENTE: No dibujes cielo, suelo ni rectángulos de fondo.\n"
        f"3. Usa SOLO colores hexadecimales (#RRGGBB). NUNCA hsl(), rgb(), '&' ni etiquetas <text>."
    )
    for intento in range(2):
        try:
            resp = llamar_ia_texto(prompt, json_mode=False, timeout=60)
            svg_limpio = sanitizar_svg(resp, descripcion_personajes, permitir_texto=False)
            if TIENE_CAIROSVG:
                cairosvg.svg2png(bytestring=svg_limpio.encode("utf-8"), output_width=360, output_height=640)
            return svg_limpio
        except Exception as e:
            print(f"Reintento SVG personajes ({intento + 1}/2): {e}")
    return None


def sanitizar_svg(svg_raw, frase_contexto="", permitir_texto=False):
    match = re.search(r"<svg[\s\S]*?</svg>", svg_raw or "", re.IGNORECASE)
    if not match:
        raise RuntimeError(f"La IA no devolvió un SVG válido para: {frase_contexto[:40]}")
    svg = match.group(0)
    svg = re.sub(r"<script[\s\S]*?</script>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"<image[\s\S]*?/?>", "", svg, flags=re.IGNORECASE)
    if not permitir_texto:
        svg = re.sub(r"<text[\s\S]*?</text>", "", svg, flags=re.IGNORECASE)
        svg = re.sub(r"<tspan[\s\S]*?</tspan>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", svg)
    if "xmlns=" not in svg:
        svg = svg.replace("<svg", "<svg xmlns='http://www.w3.org/2000/svg'", 1)
    if "viewBox=" not in svg:
        svg = svg.replace("<svg", "<svg viewBox='0 0 720 1280'", 1)
    return svg


def svg_a_imagen_pil(svg_codigo, w=720, h=1280, transparente=False):
    if not TIENE_CAIROSVG:
        raise RuntimeError("cairosvg no está instalado en Render.")
    try:
        png_bytes = cairosvg.svg2png(bytestring=svg_codigo.encode("utf-8"), output_width=w, output_height=h)
    except Exception:
        if transparente:
            return None
        respaldo = generar_svg_fondo_respaldo()
        png_bytes = cairosvg.svg2png(bytestring=respaldo.encode("utf-8"), output_width=w, output_height=h)
    img = Image.open(io.BytesIO(png_bytes))
    return img.convert("RGBA") if transparente else img.convert("RGB")


async def sintetizar_tts(texto, salida_mp3):
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+5%")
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
            pulso = 0.5 + 0.5 * math.sin(2 * math.pi * 1.1 * t)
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


def dibujar_marca_agua(draw, w, t_anim):
    if not MARCA_DE_AGUA:
        return
    font = cargar_fuente(23)
    tw = draw.textlength(MARCA_DE_AGUA, font=font)
    x = int((w - tw) / 2 + math.sin(t_anim * 1.4) * 14)
    y = 95
    draw.text((x + 2, y + 2), MARCA_DE_AGUA, font=font, fill=(15, 18, 25))
    draw.text((x, y), MARCA_DE_AGUA, font=font, fill=(235, 240, 250))


def dibujar_subtitulo_estilo_referencia(draw, w, h, texto_sub, progreso_tiempo):
    palabras = [p for p in texto_sub.split() if p.strip()]
    if not palabras:
        return
    idx = min(len(palabras) - 1, int(progreso_tiempo * len(palabras)))
    palabra = palabras[idx]

    font = cargar_fuente(60)
    tw = draw.textlength(palabra, font=font)
    tx = (w - tw) / 2
    ty = 1015

    # Contorno negro grueso estilo @unminutodeporques
    for dx in range(-5, 6):
        for dy in range(-5, 6):
            if dx * dx + dy * dy <= 28:
                draw.text((tx + dx, ty + dy), palabra, font=font, fill=(12, 14, 18))

    # Resaltado amarillo dorado en palabras clave/largas o finales
    palabra_limpia = re.sub(r"[^\wáéíóúÁÉÍÓÚñÑ]", "", palabra)
    es_clave = (len(palabra_limpia) >= 6) or (idx == len(palabras) - 1)
    color_txt = (255, 204, 38) if es_clave else (255, 255, 255)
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

            # Renderizamos en alta resolución para hacer zooms/paneos nítidos sin pixelar
            img_fondo = svg_a_imagen_pil(esc.get("svg_fondo", ""), w=800, h=1422, transparente=False)
            svg_pers = esc.get("svg_personajes")
            img_pers = svg_a_imagen_pil(svg_pers, w=800, h=1422, transparente=True) if svg_pers else None
            movimiento = esc.get("movimiento", "zoom_in")

            frames_dir = os.path.join(trabajo, f"frames_{idx}")
            os.makedirs(frames_dir, exist_ok=True)

            for f_i in range(total_frames):
                t_anim = f_i / fps
                progreso = min(1.0, f_i / max(1, int((dur - 0.20) * fps)))

                # Cámara cinematográfica suave (zoom_in, zoom_out, pan_izq, pan_der)
                if movimiento == "zoom_in":
                    escala_cam = 1.0 + progreso * 0.09
                    cx_off, cy_off = 0, 0
                elif movimiento == "zoom_out":
                    escala_cam = 1.09 - progreso * 0.09
                    cx_off, cy_off = 0, 0
                elif movimiento == "pan_izq":
                    escala_cam = 1.06
                    cx_off = int((0.5 - progreso) * 44)
                    cy_off = 0
                elif movimiento == "pan_der":
                    escala_cam = 1.06
                    cx_off = int((progreso - 0.5) * 44)
                    cy_off = 0
                else:
                    escala_cam = 1.03
                    cx_off = 0
                    cy_off = int(math.sin(t_anim * 4.0) * 6)

                nw, nh = int(w * escala_cam), int(h * escala_cam)
                fondo_frame = img_fondo.resize((nw, nh), Image.Resampling.BILINEAR)
                fx = -(nw - w) // 2 + cx_off
                fy = -(nh - h) // 2 + cy_off

                frame = Image.new("RGB", (w, h), (18, 22, 32))
                frame.paste(fondo_frame, (fx, fy))

                if img_pers is not None:
                    pers_frame = img_pers.resize((nw, nh), Image.Resampling.BILINEAR)
                    rebote_y = -int(abs(math.sin(t_anim * 7.5)) * (10 if movimiento == "rebote" else 4))
                    frame.paste(pers_frame, (fx, fy + rebote_y), pers_frame)

                draw = ImageDraw.Draw(frame)
                dibujar_marca_agua(draw, w, t_anim)
                dibujar_subtitulo_estilo_referencia(draw, w, h, esc["texto"], progreso)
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
        enviar_mensaje(chat_id, f"Generando Short (~50s) con {motor} sobre: {tema}...")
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
            enviar_mensaje(chat_id, f"Auto-Short iniciado: {tema}")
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
        f"Bot Animación 2D Cinematográfica activo (gemini_key={bool(GEMINI_API_KEY)}, cairosvg={TIENE_CAIROSVG}).",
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
            enviar_mensaje(chat_id, f"Bot listo. Tu Chat ID es: {chat_id}\nUsa /short [prompt] o /subir [prompt].")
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
