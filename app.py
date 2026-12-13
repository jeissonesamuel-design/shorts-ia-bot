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


def llamar_gemini(prompt, json_mode=False, timeout=90):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY no configurada en las variables de entorno de Render.")

    modelos = obtener_modelos_gemini_disponibles()
    ultimo_error = None

    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.8,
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


def llamar_ia_texto(prompt, json_mode=False, timeout=90):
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
    emociones_validas = ["feliz", "pensando", "enojado", "sorprendido", "triste", "tranquilo"]
    acciones_validas = [
        "navegando", "atacando", "atado_mastil", "disparando",
        "corriendo", "caminando", "antorcha", "pocion", "senalando"
    ]
    colores_cinta = ["azul", "verde", "rojo", "gris"]

    prompt_guion = (
        f"Eres director de cine y guionista viral de YouTube Shorts animados en español. "
        f"Crea una historia cinematográfica de 50 segundos (entre 130 y 145 palabras en total) sobre: '{tema}'. "
        f"El protagonista es un personaje animado que ACTÚA dentro de cada escena (navega en barco, ataca con lanza, "
        f"corre huyendo, dispara arco, sostiene antorcha/poción, queda atado al mástil o camina explorando). "
        f"Divide la historia en 8 escenas secuenciales (16-18 palabras cada una).\n"
        f"Devuelve SOLO JSON válido:\n"
        f'{{"titulo": "Título max 60 chars", "descripcion": "Descripción corta", '
        f'"escenas": [{{"texto": "Frase narrada de 16 a 18 palabras", "cinta": "TITULO 2-3 PALABRAS", '
        f'"color_cinta": "azul|verde|rojo|gris", "emocion": "feliz|pensando|enojado|sorprendido|triste|tranquilo", '
        f'"accion": "navegando|atacando|atado_mastil|disparando|corriendo|caminando|antorcha|pocion|senalando", '
        f'"dibujo": "Escenario y elementos del entorno/enemigo (SIN dibujar al protagonista ni objetos que ya lleva en mano)"}}]}}'
    )

    respuesta = llamar_ia_texto(prompt_guion, json_mode=True, timeout=60)
    data = limpiar_json_ia(respuesta)
    escenas = data.get("escenas", [])[:8]
    if len(escenas) < 4:
        raise RuntimeError("La IA devolvió menos de 4 escenas en el guion.")

    for esc in escenas:
        if esc.get("emocion") not in emociones_validas:
            esc["emocion"] = "pensando"
        if esc.get("accion") not in acciones_validas:
            esc["accion"] = "caminando"
        if esc.get("color_cinta") not in colores_cinta:
            esc["color_cinta"] = "azul"
        if not esc.get("cinta"):
            esc["cinta"] = "ACTO CLAVE"

    def crear_svg_escena(esc_item):
        desc_visual = esc_item.get("dibujo") or esc_item.get("texto", tema)
        accion = esc_item.get("accion", "caminando")
        esc_item["svg"] = pedir_svg_individual_ia(tema, desc_visual, accion)

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(crear_svg_escena, escenas))

    data["escenas"] = escenas
    return data


def generar_svg_respaldo_escena(accion="caminando"):
    if accion in ("navegando", "atado_mastil"):
        return (
            "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1080' width='720' height='1080'>"
            "<rect x='0' y='0' width='720' height='960' fill='#9AD0F5'/>"
            "<circle cx='560' cy='310' r='55' fill='#FFD54F' stroke='#181A20' stroke-width='4'/>"
            "<g id='objeto_animado'>"
            "<ellipse cx='520' cy='280' rx='65' ry='28' fill='#FFFFFF' stroke='#181A20' stroke-width='4'/>"
            "<path d='M0,960 Q180,930 360,960 T720,960 L720,1080 L0,1080 Z' fill='#2B7BB9' stroke='#181A20' stroke-width='5'/>"
            "</g></svg>"
        )
    return (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1080' width='720' height='1080'>"
        "<rect x='0' y='0' width='720' height='960' fill='#F6D79C'/>"
        "<rect x='0' y='960' width='720' height='120' fill='#5CA45E'/>"
        "<line x1='0' y1='960' x2='720' y2='960' stroke='#181A20' stroke-width='5'/>"
        "<g id='objeto_animado'>"
        "<polygon points='440,960 540,700 640,960' fill='#7E8A97' stroke='#181A20' stroke-width='4'/>"
        "<polygon points='540,700 510,775 570,775' fill='#FFFFFF' stroke='#181A20' stroke-width='3'/>"
        "</g></svg>"
    )


def pedir_svg_individual_ia(tema, descripcion_escena, accion):
    indicacion_zona = (
        "4. Si la acción es en el mar ('navegando' o 'atado_mastil'), dibuja el cielo (y=0..950) y olas de mar abajo (y=950..1080, color #2B7BB9), SIN dibujar el barco ni el mástil (ya los dibujamos integrados con el personaje). "
        "Para cualquier otra acción, dibuja el cielo/pared (y=0..960), el suelo (y=960..1080) con horizonte en y=960, "
        "y coloca los elementos del escenario o amenaza en la mitad derecha (x=370..690, y=260..950) dentro de <g id='objeto_animado'>...</g>."
    )
    prompt = (
        f"Genera una ilustración de escenario SVG 2D plana y compacta (máximo 18 elementos geométricos, contornos negros) "
        f"para una escena cinematográfica sobre '{tema}' (acción del héroe: {accion}): {descripcion_escena}.\n"
        f"REGLAS ESTRICTAS:\n"
        f"1. Responde SOLO con XML válido <svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1080' width='720' height='1080'>...</svg>.\n"
        f"2. Usa SOLO colores hexadecimales (#RRGGBB), NUNCA hsl(), rgb() ni caracteres '&'.\n"
        f"3. NO dibujes personas ni figuras humanas (el protagonista animado se renderiza encima).\n"
        f"{indicacion_zona}\n"
        f"5. CERO TEXTO: Prohibido dibujar letras, palabras o números."
    )
    for intento in range(2):
        try:
            resp = llamar_ia_texto(prompt, json_mode=False, timeout=55)
            svg_limpio = sanitizar_svg(resp, descripcion_escena)
            if TIENE_CAIROSVG:
                cairosvg.svg2png(bytestring=svg_limpio.encode("utf-8"), output_width=360, output_height=540)
            return svg_limpio
        except Exception as e:
            print(f"Reintento SVG ({intento + 1}/2) para '{descripcion_escena[:30]}': {e}")
    return generar_svg_respaldo_escena(accion)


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


def svg_a_imagen_pil(svg_codigo, w=720, h=1080):
    if not TIENE_CAIROSVG:
        raise RuntimeError("cairosvg no está instalado en Render. Verifica requirements.txt.")
    try:
        png_bytes = cairosvg.svg2png(bytestring=svg_codigo.encode("utf-8"), output_width=w, output_height=h)
    except Exception:
        respaldo = generar_svg_respaldo_escena()
        png_bytes = cairosvg.svg2png(bytestring=respaldo.encode("utf-8"), output_width=w, output_height=h)
    return Image.open(io.BytesIO(png_bytes)).convert("RGB")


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


def dibujar_barco_con_heroe(draw, bx, by, t_anim, emocion, atado=False):
    ink = (22, 24, 30)
    oleaje_y = int(math.sin(t_anim * 3.8) * 10)
    by_actual = by + oleaje_y

    # Mástil y vela detrás del héroe
    mast_x = bx + (0 if atado else -35)
    draw.rectangle([mast_x - 8, by_actual - 260, mast_x + 8, by_actual - 20], fill=(142, 92, 48), outline=ink, width=4)
    # Vela blanca ondeando
    viento = int(math.sin(t_anim * 5.0) * 12)
    draw.polygon([
        (mast_x + 8, by_actual - 245),
        (mast_x + 135 + viento, by_actual - 175),
        (mast_x + 8, by_actual - 105)
    ], fill=(250, 248, 240), outline=ink, width=4)
    # Banderín rojo arriba
    draw.polygon([
        (mast_x, by_actual - 260),
        (mast_x + 48 + viento // 2, by_actual - 248),
        (mast_x, by_actual - 236)
    ], fill=(214, 62, 62), outline=ink, width=3)

    # Personaje dentro del barco (o amarrado al mástil)
    hx = mast_x if atado else (bx + 45)
    dibujar_personaje_actor(
        draw,
        cx=hx,
        pies_y=by_actual - 8,
        emocion=emocion,
        t_anim=t_anim,
        accion="atado_mastil" if atado else "navegando",
        escala=1.02
    )

    # Casco del barco de madera delante de las piernas
    casco = [
        (bx - 145, by_actual - 42),
        (bx + 155, by_actual - 42),
        (bx + 115, by_actual + 22),
        (bx - 105, by_actual + 22)
    ]
    draw.polygon(casco, fill=(166, 104, 52), outline=ink, width=5)
    draw.line([bx - 130, by_actual - 18, bx + 140, by_actual - 18], fill=(116, 70, 32), width=4)

    # Olas del mar cubriendo la base del casco
    draw.rectangle([0, by + 12, 720, 1080], fill=(43, 123, 185))
    for wx in range(-40, 760, 90):
        off = int(math.sin(t_anim * 4.2 + wx * 0.03) * 7)
        draw.arc([wx, by + 4 + off, wx + 95, by + 28 + off], 180, 360, fill=(210, 240, 255), width=4)


def dibujar_personaje_actor(draw, cx, pies_y, emocion, t_anim, accion="caminando", escala=1.08):
    ink = (22, 24, 30)
    piel = (255, 255, 255)
    col_c = (58, 122, 214)
    col_sombra = (42, 92, 168)

    if accion not in ("navegando", "atado_mastil"):
        draw.ellipse([cx - int(46 * escala), pies_y - 6, cx + int(46 * escala), pies_y + 8], fill=(30, 34, 42))

    en_movimiento = accion in ("caminando", "corriendo")
    vel_paso = 11.0 if accion == "corriendo" else 6.5
    rebote = int(abs(math.sin(t_anim * vel_paso)) * (9 if en_movimiento else 4) * escala)
    cadera_y = pies_y - int(96 * escala) - rebote
    cuello_y = cadera_y - int(94 * escala)

    # Piernas animadas (caminando/corriendo vs quieto)
    sep_p = int(20 * escala)
    w_p = max(5, int(6 * escala))
    if en_movimiento:
        amplitud = 34 if accion == "corriendo" else 22
        paso = int(math.sin(t_anim * vel_paso) * amplitud * escala)
        levanta_izq = max(0, int(math.cos(t_anim * vel_paso) * 14 * escala))
        levanta_der = max(0, int(-math.cos(t_anim * vel_paso) * 14 * escala))
        p1x, p1y = cx + paso, pies_y - levanta_izq
        p2x, p2y = cx - paso, pies_y - levanta_der
        draw.line([cx - 6, cadera_y, p1x, p1y], fill=ink, width=w_p)
        draw.line([p1x, p1y, p1x + int(16 * escala), p1y], fill=ink, width=w_p + 1)
        draw.line([cx + 6, cadera_y, p2x, p2y], fill=ink, width=w_p)
        draw.line([p2x, p2y, p2x + int(16 * escala), p2y], fill=ink, width=w_p + 1)
    else:
        draw.line([cx - sep_p, cadera_y, cx - sep_p - int(4 * escala), pies_y], fill=ink, width=w_p)
        draw.line([cx + sep_p, cadera_y, cx + sep_p + int(4 * escala), pies_y], fill=ink, width=w_p)
        draw.line([cx - sep_p - int(14 * escala), pies_y, cx - sep_p + int(6 * escala), pies_y], fill=ink, width=w_p + 1)
        draw.line([cx + sep_p - int(4 * escala), pies_y, cx + sep_p + int(18 * escala), pies_y], fill=ink, width=w_p + 1)

    # Torso / Camisa
    tw = int(35 * escala)
    mw = int(22 * escala)
    torso_poly = [
        (cx - tw, cuello_y + int(12 * escala)),
        (cx - tw - mw, cuello_y + int(36 * escala)),
        (cx - tw - int(8 * escala), cuello_y + int(52 * escala)),
        (cx - tw, cuello_y + int(44 * escala)),
        (cx - tw, cadera_y),
        (cx + tw, cadera_y),
        (cx + tw, cuello_y + int(44 * escala)),
        (cx + tw + int(8 * escala), cuello_y + int(52 * escala)),
        (cx + tw + mw, cuello_y + int(36 * escala)),
        (cx + tw, cuello_y + int(12 * escala))
    ]
    draw.polygon(torso_poly, fill=col_c, outline=ink, width=max(4, int(5 * escala)))
    draw.rectangle([cx + tw - int(10 * escala), cuello_y + int(16 * escala), cx + tw - 2, cadera_y - 2], fill=col_sombra)
    draw.polygon([
        (cx - int(12 * escala), cuello_y + int(12 * escala)),
        (cx, cuello_y + int(26 * escala)),
        (cx + int(12 * escala), cuello_y + int(12 * escala))
    ], fill=piel, outline=ink, width=3)

    # Brazos + Objetos sostenidos en mano según acción
    hom_y = cuello_y + int(44 * escala)
    gesto = int(math.sin(t_anim * 8.0) * 10 * escala)

    if accion == "atado_mastil":
        # Brazos pegados y cuerdas doradas atándolo al mástil
        draw.line([cx - tw, hom_y, cx - tw - 6, cadera_y - 4], fill=ink, width=w_p)
        draw.line([cx + tw, hom_y, cx + tw + 6, cadera_y - 4], fill=ink, width=w_p)
        for ry in (cuello_y + 34, cuello_y + 54, cuello_y + 74):
            draw.line([cx - tw - 10, ry, cx + tw + 10, ry + 5], fill=(214, 168, 86), width=6)
            draw.line([cx - tw - 10, ry + 3, cx + tw + 10, ry + 8], fill=ink, width=2)
    elif accion == "atacando":
        # Lanza larga de madera con punta metálica empujando hacia adelante
        empuje = int(math.sin(t_anim * 7.0) * 18)
        mano_x = cx + tw + 38 + empuje
        mano_y = hom_y - 10
        draw.line([cx - tw, hom_y, cx + 10, hom_y + 12], fill=ink, width=w_p)
        draw.line([cx + tw, hom_y, mano_x, mano_y], fill=ink, width=w_p)
        lx1, ly1 = mano_x - 85, mano_y + 22
        lx2, ly2 = mano_x + 165, mano_y - 42
        draw.line([lx1, ly1, lx2, ly2], fill=(134, 84, 42), width=7)
        draw.polygon([(lx2, ly2), (lx2 - 24, ly2 - 6), (lx2 - 18, ly2 + 14)], fill=(210, 218, 228), outline=ink, width=3)
    elif accion == "disparando":
        # Arco tensado y flecha apuntando a la derecha
        mano_izq_x = cx + tw + 52
        mano_y = hom_y - 12
        draw.line([cx + tw, hom_y, mano_izq_x, mano_y], fill=ink, width=w_p)
        draw.line([cx - tw, hom_y, cx + 12, mano_y], fill=ink, width=w_p)
        draw.arc([mano_izq_x - 36, mano_y - 72, mano_izq_x + 24, mano_y + 72], 270, 90, fill=(138, 86, 42), width=6)
        tenso = int(abs(math.sin(t_anim * 3.5)) * 18)
        draw.line([mano_izq_x - 4, mano_y - 70, mano_izq_x - 4 - tenso, mano_y, mano_izq_x - 4, mano_y + 70], fill=(230, 230, 230), width=2)
        fx1 = mano_izq_x - 10 - tenso
        fx2 = mano_izq_x + 78 - tenso
        draw.line([fx1, mano_y, fx2, mano_y], fill=(90, 58, 30), width=4)
        draw.polygon([(fx2 + 14, mano_y), (fx2 - 4, mano_y - 8), (fx2 - 4, mano_y + 8)], fill=(200, 210, 220), outline=ink, width=2)
    elif accion == "antorcha":
        mx, my = cx + tw + 42, hom_y - 26 + gesto // 2
        draw.line([cx - tw, hom_y, cx - tw - 14, cadera_y + 14], fill=ink, width=w_p)
        draw.line([cx + tw, hom_y, mx, my], fill=ink, width=w_p)
        draw.line([mx, my + 24, mx + 6, my - 34], fill=(130, 82, 40), width=8)
        flama = int(math.sin(t_anim * 14) * 6)
        draw.polygon([(mx - 12, my - 34), (mx + 6 + flama, my - 78), (mx + 22, my - 34)], fill=(255, 132, 32), outline=ink, width=3)
        draw.polygon([(mx - 5, my - 34), (mx + 6 - flama // 2, my - 60), (mx + 14, my - 34)], fill=(255, 226, 68))
    elif accion == "pocion":
        mx, my = cx + tw + 40, hom_y - 18 + gesto // 2
        draw.line([cx - tw, hom_y, cx - tw - 14, cadera_y + 14], fill=ink, width=w_p)
        draw.line([cx + tw, hom_y, mx, my], fill=ink, width=w_p)
        draw.ellipse([mx - 18, my - 28, mx + 18, my + 8], fill=(176, 86, 235), outline=ink, width=3)
        draw.rectangle([mx - 6, my - 40, mx + 6, my - 26], fill=(220, 235, 245), outline=ink, width=3)
    elif accion == "corriendo":
        braceo = int(math.sin(t_anim * vel_paso) * 28 * escala)
        draw.line([cx - tw, hom_y, cx - tw - 22 - braceo, hom_y + 24], fill=ink, width=w_p)
        draw.line([cx + tw, hom_y, cx + tw + 26 + braceo, hom_y - 12], fill=ink, width=w_p)
    else:
        draw.line([cx - tw - 4, hom_y, cx - tw - 18, cadera_y + 16], fill=ink, width=w_p)
        draw.line([cx + tw + 4, hom_y, cx + tw + 54, hom_y - 22 + gesto], fill=ink, width=w_p)

    # Cabeza y cabello
    r_cab = int(54 * escala)
    hy = cuello_y - r_cab + int(8 * escala)
    draw.ellipse([cx - r_cab, hy - r_cab, cx + r_cab, hy + r_cab], fill=piel, outline=ink, width=max(4, int(5 * escala)))

    pelo_pts = [
        (cx - r_cab + 4, hy - int(12 * escala)),
        (cx - int(38 * escala), hy - r_cab - int(6 * escala)),
        (cx - int(14 * escala), hy - r_cab + int(10 * escala)),
        (cx, hy - r_cab - int(12 * escala)),
        (cx + int(16 * escala), hy - r_cab + int(8 * escala)),
        (cx + int(38 * escala), hy - r_cab - int(4 * escala)),
        (cx + r_cab - 4, hy - int(12 * escala)),
        (cx + int(28 * escala), hy - int(28 * escala)),
        (cx, hy - int(22 * escala)),
        (cx - int(28 * escala), hy - int(28 * escala))
    ]
    draw.polygon(pelo_pts, fill=(24, 24, 28))

    # Ojos mirando hacia la acción (derecha, desplazados +8px)
    r_ojo = int(15 * escala)
    ox1, ox2 = cx - int(10 * escala), cx + int(24 * escala)
    oy = hy - int(2 * escala)
    parpadeo = (int(t_anim * 10) % 32) == 0

    if parpadeo or emocion == "tranquilo":
        draw.arc([ox1 - r_ojo, oy - 6, ox1 + r_ojo, oy + 10], 180, 360, fill=ink, width=max(3, int(4 * escala)))
        draw.arc([ox2 - r_ojo, oy - 6, ox2 + r_ojo, oy + 10], 180, 360, fill=ink, width=max(3, int(4 * escala)))
    else:
        draw.ellipse([ox1 - r_ojo, oy - r_ojo, ox1 + r_ojo, oy + r_ojo], fill=(255, 255, 255), outline=ink, width=max(3, int(4 * escala)))
        draw.ellipse([ox2 - r_ojo, oy - r_ojo, ox2 + r_ojo, oy + r_ojo], fill=(255, 255, 255), outline=ink, width=max(3, int(4 * escala)))
        r_pup = max(4, int(6 * escala))
        draw.ellipse([ox1 - r_pup + 4, oy - r_pup, ox1 + r_pup + 4, oy + r_pup], fill=ink)
        draw.ellipse([ox2 - r_pup + 4, oy - r_pup, ox2 + r_pup + 4, oy + r_pup], fill=ink)
        draw.ellipse([ox1 + 2, oy - 4, ox1 + 6, oy], fill=(255, 255, 255))
        draw.ellipse([ox2 + 2, oy - 4, ox2 + 6, oy], fill=(255, 255, 255))

    # Cejas
    cw_b = max(3, int(4 * escala))
    if emocion == "enojado" or accion in ("atacando", "disparando"):
        draw.line([ox1 - 10, oy - r_ojo - 8, ox1 + 10, oy - r_ojo + 2], fill=ink, width=cw_b)
        draw.line([ox2 - 10, oy - r_ojo + 2, ox2 + 10, oy - r_ojo - 8], fill=ink, width=cw_b)
    elif emocion in ("sorprendido", "triste") or accion == "atado_mastil":
        draw.arc([ox1 - 10, oy - r_ojo - 12, ox1 + 10, oy - r_ojo], 180, 360, fill=ink, width=cw_b)
        draw.arc([ox2 - 10, oy - r_ojo - 12, ox2 + 10, oy - r_ojo], 180, 360, fill=ink, width=cw_b)
    else:
        draw.line([ox1 - 9, oy - r_ojo - 6, ox1 + 9, oy - r_ojo - 8], fill=ink, width=cw_b)
        draw.line([ox2 - 9, oy - r_ojo - 8, ox2 + 9, oy - r_ojo - 6], fill=ink, width=cw_b)

    # Boca animada
    apertura = abs(math.sin(t_anim * 16))
    my = hy + int(26 * escala)
    mx_boca = cx + int(6 * escala)
    if emocion in ("feliz", "tranquilo"):
        if apertura > 0.35:
            draw.chord([mx_boca - int(15 * escala), my - int(7 * escala), mx_boca + int(15 * escala), my + int((7 + apertura * 9) * escala)], 0, 180, fill=(215, 75, 75), outline=ink, width=3)
        else:
            draw.arc([mx_boca - int(15 * escala), my - int(9 * escala), mx_boca + int(15 * escala), my + int(9 * escala)], 15, 165, fill=ink, width=cw_b)
    elif emocion == "sorprendido" or accion == "atado_mastil":
        ro = int((6 + apertura * 4) * escala)
        draw.ellipse([mx_boca - ro, my - ro, mx_boca + ro, my + ro], fill=(215, 75, 75), outline=ink, width=3)
    else:
        if apertura > 0.45:
            draw.ellipse([mx_boca - int(10 * escala), my - int(4 * escala), mx_boca + int(10 * escala), my + int(7 * escala)], fill=(215, 75, 75), outline=ink, width=3)
        else:
            draw.arc([mx_boca - int(14 * escala), my - int(4 * escala), mx_boca + int(14 * escala), my + int(10 * escala)], 195, 345, fill=ink, width=cw_b)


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

            svg_base = esc.get("svg", "")
            img_fondo = svg_a_imagen_pil(svg_base, w=720, h=1080)
            accion = esc.get("accion", "caminando")

            frames_dir = os.path.join(trabajo, f"frames_{idx}")
            os.makedirs(frames_dir, exist_ok=True)

            for f_i in range(total_frames):
                t_anim = f_i / fps
                progreso_tiempo = min(1.0, f_i / max(1, int((dur - 0.20) * fps)))

                frame = Image.new("RGB", (w, h), (22, 25, 32))
                # Paneo/respiración suave de cámara cinematográfica
                dy_cam = int(math.sin(t_anim * 2.2) * 5)
                frame.paste(img_fondo, (0, dy_cam))

                draw = ImageDraw.Draw(frame)
                draw.rectangle([0, 1080, w, h], fill=(20, 23, 30))
                draw.line([0, 1080, w, 1080], fill=(15, 17, 22), width=5)

                if accion == "navegando":
                    bx = int(230 + progreso_tiempo * 140)
                    dibujar_barco_con_heroe(draw, bx=bx, by=945, t_anim=t_anim, emocion=esc.get("emocion", "feliz"), atado=False)
                elif accion == "atado_mastil":
                    dibujar_barco_con_heroe(draw, bx=340, by=945, t_anim=t_anim, emocion=esc.get("emocion", "sorprendido"), atado=True)
                else:
                    if accion in ("caminando", "corriendo"):
                        cx_actor = int(140 + progreso_tiempo * 155)
                    elif accion == "atacando":
                        cx_actor = int(210 + math.sin(t_anim * 4.0) * 28)
                    else:
                        cx_actor = 215

                    dibujar_personaje_actor(
                        draw,
                        cx=cx_actor,
                        pies_y=960,
                        emocion=esc.get("emocion", "pensando"),
                        t_anim=t_anim,
                        accion=accion,
                        escala=1.08
                    )

                dibujar_cinta_superior(
                    draw,
                    w,
                    esc.get("cinta", "ATENCIÓN"),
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
        enviar_mensaje(chat_id, f"Generando Short cinematográfico (~50s) con {motor} sobre: {tema}...")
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
            enviar_mensaje(chat_id, f"Auto-Short cinematográfico iniciado: {tema}")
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
        f"Bot SVG Cinematográfico activo (gemini_key={bool(GEMINI_API_KEY)}, cairosvg={TIENE_CAIROSVG}).",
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
            enviar_mensaje(chat_id, f"Bot Gemini Cinematográfico listo. Tu Chat ID es: {chat_id}\nUsa /short [prompt] o /subir [prompt].")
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
