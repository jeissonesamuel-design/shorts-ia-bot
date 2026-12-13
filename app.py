import os
import re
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
import requests
import edge_tts
from flask import Flask, request, jsonify
from PIL import Image, ImageDraw, ImageFont
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

app = Flask(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "9103296553:AAH8ZMBJbT-3_EMSBLKle9vWFNaeo8TmMlE")
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
DEFAULT_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "5932108293")

CATEGORIAS_VIRALES = [
    "psicología práctica, estoicismo y control emocional en la vida diaria",
    "historias reales sorprendentes de países, ciudades y eventos históricos",
    "cómo funciona tu mente, hábitos silenciosos y dopamina",
    "dilemas humanos, relaciones sociales y comportamiento en grupo",
    "experimentos psicológicos reales que revelan cómo pensamos",
    "decisiones financieras y errores cotidianos explicados con ejemplos simples"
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

def generar_tema_nuevo_ia():
    cat = random.choice(CATEGORIAS_VIRALES)
    evitar = ", ".join(HISTORIAL_TEMAS[-8:]) if HISTORIAL_TEMAS else "ninguno"
    prompt = (
        f"Inventa UN solo tema viral, interesante y cotidiano para un YouTube Short animado estilo @mrsiudi1 "
        f"en español dentro de la categoría: '{cat}'. "
        f"No repitas ninguno de estos temas anteriores: [{evitar}]. "
        f"Responde únicamente con la frase del tema (máximo 14 palabras), sin comillas ni explicaciones."
    )
    try:
        r = requests.post(
            "https://text.pollinations.ai/",
            json={
                "messages": [{"role": "user", "content": prompt}],
                "model": "openai",
                "seed": random.randint(1, 999999)
            },
            timeout=30
        )
        tema = r.text.strip().strip('"').strip("'")
        if 10 <= len(tema) <= 130:
            HISTORIAL_TEMAS.append(tema)
            return tema
    except Exception as e:
        print("Error tema IA:", e)

    respaldo = f"La verdad sobre {cat} que cambia tu forma de ver el mundo"
    HISTORIAL_TEMAS.append(respaldo)
    return respaldo

def generar_guion_ia(tema):
    escenarios_validos = [
        "pizarra_tarjeta", "dormitorio_noche", "sala_conversacion",
        "calle_trafico", "parque_banco", "comparacion_arriba_abajo", "circulo_control"
    ]
    emociones_validas = ["feliz", "pensando", "enojado", "sorprendido", "triste", "tranquilo"]
    iconos_validos = [
        "pregunta", "reloj", "nube_tormenta", "sol", "corazon", "dinero", "cerebro",
        "celular", "bandera_venezuela", "autobus", "fuego", "trofeo", "libros", "candado", "estrella", "foco"
    ]
    colores_cinta = ["azul", "verde", "rojo", "gris"]

    prompt = (
        f"Eres guionista del canal animado estilo @mrsiudi1 (stickman con ropa, escenas cotidianas, cintas de título arriba y tarjetas explicativas). "
        f"Crea un guion de 48 segundos (MÁXIMO 120 palabras en total entre todas las escenas) en español "
        f"exclusivamente sobre este tema o historia del usuario: '{tema}'. "
        f"NO inventes datos de otros temas; adapta cada escena 100% al contexto exacto de '{tema}'. "
        f"Divide el guion en exactamente 9 escenas visuales variadas (no repitas el mismo escenario seguido). "
        f"Para CADA escena devuelve:\n"
        f"- 'texto': narración natural en español (11 a 14 palabras máximo, sin emojis).\n"
        f"- 'cinta': frase corta de impacto en MAYÚSCULAS para la cinta superior (2 a 4 palabras, ej: 'EN VENEZUELA PASÓ ESTO').\n"
        f"- 'color_cinta': uno de {colores_cinta}\n"
        f"- 'escenario': uno de {escenarios_validos}\n"
        f"- 'emocion': uno de {emociones_validas}\n"
        f"- 'icono': el objeto/símbolo principal de esa escena dentro de {iconos_validos}\n"
        f"- 'titulo_tarjeta': título corto de 1 a 3 palabras para la tarjeta o diagrama si aplica.\n"
        f"Responde SOLO en JSON válido:\n"
        f'{{"titulo": "Título viral max 60 chars", "descripcion": "Descripción corta 2 líneas", '
        f'"escenas": [{{"texto": "...", "cinta": "...", "color_cinta": "...", "escenario": "...", "emocion": "...", "icono": "...", "titulo_tarjeta": "..."}}]}}'
    )
    try:
        r = requests.post(
            "https://text.pollinations.ai/",
            json={
                "messages": [{"role": "user", "content": prompt}],
                "model": "openai",
                "seed": random.randint(1, 999999),
                "jsonMode": True
            },
            timeout=60
        )
        data = limpiar_json_ia(r.text)
        if "escenas" in data and len(data["escenas"]) >= 5:
            for esc in data["escenas"]:
                if esc.get("escenario") not in escenarios_validos:
                    esc["escenario"] = "pizarra_tarjeta"
                if esc.get("emocion") not in emociones_validas:
                    esc["emocion"] = "pensando"
                if esc.get("icono") not in iconos_validos:
                    esc["icono"] = "foco"
                if esc.get("color_cinta") not in colores_cinta:
                    esc["color_cinta"] = "azul"
                if not esc.get("cinta"):
                    esc["cinta"] = "PRESTA ATENCIÓN"
                if not esc.get("titulo_tarjeta"):
                    esc["titulo_tarjeta"] = esc["cinta"]
            return data
    except Exception as e:
        print("Fallback guion:", e)

    return {
        "titulo": tema[:60],
        "descripcion": f"Historia animada sobre {tema}.",
        "escenas": [
            {"texto": f"Si alguna vez te preguntaste qué pasó realmente con {tema}, mira esto.", "cinta": "ESTA HISTORIA", "color_cinta": "azul", "escenario": "pizarra_tarjeta", "emocion": "sorprendido", "icono": "pregunta", "titulo_tarjeta": tema[:20].upper()},
            {"texto": "Todo comenzó en un momento en el que nadie imaginaba lo que venía.", "cinta": "TODO COMENZÓ ASÍ", "color_cinta": "gris", "escenario": "dormitorio_noche", "emocion": "pensando", "icono": "reloj", "titulo_tarjeta": "EL INICIO"},
            {"texto": "En la calle la gente comentaba el suceso sin entender la causa real.", "cinta": "LO QUE SE DECÍA", "color_cinta": "azul", "escenario": "sala_conversacion", "emocion": "sorprendido", "icono": "pregunta", "titulo_tarjeta": "RUMORES"},
            {"texto": "Mientras unos entraban en pánico y perdían la calma por completo.", "cinta": "UNOS REACCIONAN MAL", "color_cinta": "rojo", "escenario": "calle_trafico", "emocion": "enojado", "icono": "nube_tormenta", "titulo_tarjeta": "CAOS"},
            {"texto": "Otros decidieron observar con cabeza fría lo que estaba ocurriendo.", "cinta": "OTROS PIENSAN FRÍO", "color_cinta": "verde", "escenario": "parque_banco", "emocion": "tranquilo", "icono": "sol", "titulo_tarjeta": "CALMA"},
            {"texto": "La diferencia nunca estuvo en el problema sino en cómo lo enfrentaron.", "cinta": "LA GRAN DIFERENCIA", "color_cinta": "azul", "escenario": "comparacion_arriba_abajo", "emocion": "feliz", "icono": "foco", "titulo_tarjeta": "PERSPECTIVA"},
            {"texto": "Hay factores que escapan de tus manos y otros que sí controlas.", "cinta": "LO QUE DEPENDE DE TI", "color_cinta": "verde", "escenario": "circulo_control", "emocion": "feliz", "icono": "cerebro", "titulo_tarjeta": "CONTROL"},
            {"texto": "Cuando entiendes esa regla tu forma de ver la historia cambia.", "cinta": "EL APRENDIZAJE", "color_cinta": "azul", "escenario": "pizarra_tarjeta", "emocion": "feliz", "icono": "estrella", "titulo_tarjeta": "CLAVE FINAL"},
            {"texto": "Guarda este video y compártelo con alguien que deba conocer esta historia.", "cinta": "COMPARTE ESTO", "color_cinta": "verde", "escenario": "sala_conversacion", "emocion": "feliz", "icono": "corazon", "titulo_tarjeta": "FIN"}
        ]
    }

async def sintetizar_tts(texto, salida_mp3):
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+9%")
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

def dibujar_fondo_pizarra_radial(draw, w, h):
    # Fondo gris claro suave estilo @mrsiudi1 con degradado sutil hacia los bordes
    draw.rectangle([0, 0, w, h], fill=(242, 243, 245))
    for i in range(14):
        borde = i * 10
        gris = 224 + int((i / 14) * 18)
        draw.rectangle([borde, borde, w - borde, h - borde], outline=(gris, gris + 1, gris + 3), width=10)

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
        cy = 128 + idx * 68
        x1, y1 = cx - bw // 2, cy - bh // 2
        x2, y2 = cx + bw // 2, cy + bh // 2

        # Cinta con bordes dentados sutiles estilo tape banner
        draw.polygon([
            (x1 - 8, y1 + 4), (x2 + 8, y1), (x2 + 2, y2), (x1 - 4, y2 - 3)
        ], fill=bg, outline=borde)
        # Líneas de textura de cinta
        draw.line([x1 + 10, y1 + 10, x2 - 10, y1 + 10], fill=(255, 255, 255), width=1)
        if escala > 0.75:
            tx = cx - tw / 2
            ty = cy - 18
            draw.text((tx + 2, ty + 2), linea, font=font, fill=(20, 25, 35))
            draw.text((tx, ty), linea, font=font, fill=(255, 255, 255))

def dibujar_icono_vectorial(draw, cx, cy, icono, t_anim, radio=55):
    ink = (25, 28, 35)
    pulso = int(math.sin(t_anim * 6) * 4)

    if icono == "bandera_venezuela":
        w_b, h_b = int(radio * 1.7), int(radio * 1.15)
        x1, y1 = cx - w_b // 2, cy - h_b // 2
        tercio = h_b // 3
        draw.rectangle([x1, y1, x1 + w_b, y1 + tercio], fill=(252, 209, 22))
        draw.rectangle([x1, y1 + tercio, x1 + w_b, y1 + tercio * 2], fill=(0, 56, 147))
        draw.rectangle([x1, y1 + tercio * 2, x1 + w_b, y1 + h_b], fill=(207, 20, 43))
        draw.rectangle([x1, y1, x1 + w_b, y1 + h_b], outline=ink, width=4)
        # Arco de 8 estrellas blancas
        for i in range(8):
            ang = math.radians(205 + i * 18.5)
            sx = cx + int(math.cos(ang) * (w_b * 0.25))
            sy = cy + int(math.sin(ang) * (h_b * 0.22)) + 6
            draw.ellipse([sx - 3, sy - 3, sx + 3, sy + 3], fill=(255, 255, 255))

    elif icono == "autobus":
        bx1, by1, bx2, by2 = cx - 68, cy - 34, cx + 68, cy + 28
        draw.rounded_rectangle([bx1, by1, bx2, by2], radius=12, fill=(245, 195, 48), outline=ink, width=4)
        for wx in (-42, -10, 22):
            draw.rectangle([cx + wx, by1 + 10, cx + wx + 24, by1 + 32], fill=(175, 225, 250), outline=ink, width=3)
        draw.ellipse([cx - 48, by2 - 12, cx - 22, by2 + 14], fill=(40, 45, 52), outline=ink, width=4)
        draw.ellipse([cx + 22, by2 - 12, cx + 48, by2 + 14], fill=(40, 45, 52), outline=ink, width=4)

    elif icono == "reloj":
        draw.ellipse([cx - radio, cy - radio, cx + radio, cy + radio], fill=(255, 255, 255), outline=ink, width=5)
        draw.ellipse([cx - radio + 8, cy - radio + 8, cx + radio - 8, cy + radio - 8], outline=(210, 215, 222), width=3)
        ang = t_anim * 5
        draw.line([cx, cy, cx + int(math.cos(ang) * (radio - 16)), cy + int(math.sin(ang) * (radio - 16))], fill=(215, 55, 55), width=5)
        draw.line([cx, cy, cx + 22, cy - 12], fill=ink, width=5)
        draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=ink)

    elif icono == "nube_tormenta":
        draw.ellipse([cx - 52, cy - 22, cx - 4, cy + 22], fill=(125, 135, 150), outline=ink, width=4)
        draw.ellipse([cx - 26, cy - 42, cx + 30, cy + 16], fill=(135, 145, 160), outline=ink, width=4)
        draw.ellipse([cx + 6, cy - 22, cx + 54, cy + 22], fill=(125, 135, 150), outline=ink, width=4)
        draw.rectangle([cx - 34, cy - 4, cx + 34, cy + 22], fill=(130, 140, 155))
        draw.line([cx - 36, cy + 22, cx + 36, cy + 22], fill=ink, width=4)
        # Rayo amarillo
        draw.polygon([(cx + 4, cy + 16), (cx - 12, cy + 40), (cx + 2, cy + 40), (cx - 8, cy + 62), (cx + 18, cy + 32), (cx + 4, cy + 32)], fill=(255, 215, 45), outline=ink, width=2)

    elif icono == "sol":
        r_s = 34 + pulso // 2
        for deg in range(0, 360, 30):
            rad = math.radians(deg + t_anim * 25)
            draw.line([
                cx + int(math.cos(rad) * (r_s + 8)), cy + int(math.sin(rad) * (r_s + 8)),
                cx + int(math.cos(rad) * (r_s + 22)), cy + int(math.sin(rad) * (r_s + 22))
            ], fill=(245, 175, 35), width=5)
        draw.ellipse([cx - r_s, cy - r_s, cx + r_s, cy + r_s], fill=(255, 215, 50), outline=ink, width=4)

    elif icono == "corazon":
        r = 22 + pulso // 2
        draw.ellipse([cx - r * 2 + 4, cy - r, cx + 4, cy + r], fill=(232, 62, 78))
        draw.ellipse([cx - 4, cy - r, cx + r * 2 - 4, cy + r], fill=(232, 62, 78))
        draw.polygon([(cx - r * 2 + 6, cy + 6), (cx + r * 2 - 6, cy + 6), (cx, cy + r * 2 + 12)], fill=(232, 62, 78))

    elif icono == "dinero":
        for ox, oy in [(-14, -10), (12, 8)]:
            draw.rectangle([cx + ox - 45, cy + oy - 22, cx + ox + 45, cy + oy + 22], fill=(116, 204, 122), outline=ink, width=4)
            draw.ellipse([cx + ox - 14, cy + oy - 14, cx + ox + 14, cy + oy + 14], fill=(74, 165, 82))

    elif icono == "cerebro":
        draw.ellipse([cx - 48, cy - 32, cx + 8, cy + 30], fill=(252, 168, 188), outline=ink, width=4)
        draw.ellipse([cx - 8, cy - 32, cx + 48, cy + 30], fill=(246, 145, 170), outline=ink, width=4)
        draw.line([cx, cy - 30, cx, cy + 28], fill=ink, width=3)

    elif icono == "celular":
        draw.rounded_rectangle([cx - 28, cy - 48, cx + 28, cy + 48], radius=10, fill=(45, 52, 64), outline=ink, width=4)
        draw.rectangle([cx - 21, cy - 34, cx + 21, cy + 32], fill=(135, 208, 252))
        draw.ellipse([cx - 4, cy + 37, cx + 4, cy + 43], fill=(220, 225, 232))

    elif icono == "fuego":
        h_f = 68 + pulso * 2
        draw.polygon([(cx - 32, cy + 35), (cx, cy + 35 - h_f), (cx + 32, cy + 35)], fill=(248, 102, 34), outline=ink, width=4)
        draw.polygon([(cx - 16, cy + 35), (cx, cy + 35 - int(h_f * 0.6)), (cx + 16, cy + 35)], fill=(255, 218, 58))

    elif icono == "trofeo":
        draw.polygon([(cx - 36, cy - 38), (cx + 36, cy - 38), (cx + 20, cy + 12), (cx - 20, cy + 12)], fill=(255, 208, 48), outline=ink, width=4)
        draw.rectangle([cx - 8, cy + 12, cx + 8, cy + 34], fill=(255, 208, 48), outline=ink, width=4)
        draw.rectangle([cx - 28, cy + 34, cx + 28, cy + 48], fill=(96, 68, 48), outline=ink, width=4)

    elif icono == "libros":
        for i, c in enumerate([(224, 74, 68), (68, 146, 224), (246, 196, 56)]):
            ly = cy + 24 - i * 22
            draw.rectangle([cx - 44, ly - 9, cx + 44, ly + 9], fill=c, outline=ink, width=4)

    elif icono == "candado":
        draw.arc([cx - 24, cy - 48, cx + 24, cy + 4], 180, 360, fill=(130, 140, 155), width=8)
        draw.rounded_rectangle([cx - 34, cy - 16, cx + 34, cy + 42], radius=8, fill=(246, 194, 48), outline=ink, width=4)
        draw.ellipse([cx - 7, cy + 4, cx + 7, cy + 18], fill=ink)

    elif icono == "foco":
        draw.ellipse([cx - 32, cy - 46, cx + 32, cy + 16], fill=(255, 224, 64), outline=ink, width=4)
        draw.rectangle([cx - 16, cy + 14, cx + 16, cy + 34], fill=(165, 175, 188), outline=ink, width=4)

    elif icono == "estrella":
        pts = []
        for i in range(10):
            r_curr = (48 + pulso) if i % 2 == 0 else 21
            ang = math.radians(-90 + i * 36)
            pts.append((cx + int(math.cos(ang) * r_curr), cy + int(math.sin(ang) * r_curr)))
        draw.polygon(pts, fill=(255, 214, 48), outline=ink, width=4)

    else:  # pregunta
        font_q = cargar_fuente(76)
        qw = draw.textlength("?", font=font_q)
        draw.text((cx - qw / 2 + 3, cy - 42 + 3), "?", font=font_q, fill=(180, 188, 200))
        draw.text((cx - qw / 2, cy - 42), "?", font=font_q, fill=(58, 92, 138))

def dibujar_personaje_mrsiudi(draw, cx, pies_y, emocion, t_anim, color_camisa="azul", genero="hombre", escala=1.0, pose="normal"):
    ink = (22, 24, 30)
    piel = (255, 255, 255)
    camisas = {
        "azul": ((64, 126, 214), (44, 98, 178)),
        "naranja": ((236, 142, 62), (196, 108, 42)),
        "rosa": ((228, 96, 138), (186, 68, 106)),
        "verde": ((68, 168, 106), (46, 132, 78))
    }
    col_c, col_raya = camisas.get(color_camisa, camisas["azul"])

    rebote = int(math.sin(t_anim * 5.5) * 4 * escala)
    cadera_y = pies_y - int(95 * escala) - rebote
    cuello_y = cadera_y - int(92 * escala)

    # Piernas delgadas estilo @mrsiudi1 con pies pequeños
    sep_p = int(20 * escala)
    w_p = max(3, int(5 * escala))
    draw.line([cx - sep_p, cadera_y, cx - sep_p - int(4 * escala), pies_y], fill=ink, width=w_p)
    draw.line([cx + sep_p, cadera_y, cx + sep_p + int(4 * escala), pies_y], fill=ink, width=w_p)
    draw.line([cx - sep_p - int(14 * escala), pies_y, cx - sep_p + int(2 * escala), pies_y], fill=ink, width=w_p)
    draw.line([cx + sep_p - int(2 * escala), pies_y, cx + sep_p + int(14 * escala), pies_y], fill=ink, width=w_p)

    # Camisa / torso con mangas y textura rayada tipo lápiz de color
    tw = int(34 * escala)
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
    draw.polygon(torso_poly, fill=col_c, outline=ink, width=max(3, int(4 * escala)))
    # Textura diagonal sutil en la camisa
    for ry in range(cuello_y + int(22 * escala), cadera_y - int(8 * escala), max(8, int(12 * escala))):
        draw.line([cx - tw + 6, ry, cx + tw - 6, ry - int(8 * escala)], fill=col_raya, width=2)

    # Brazos delgados articulados
    gesto = int(math.sin(t_anim * 8) * 10 * escala)
    hom_y = cuello_y + int(44 * escala)
    if pose == "senalando":
        draw.line([cx - tw - int(4 * escala), hom_y, cx - tw - int(18 * escala), cadera_y + int(16 * escala)], fill=ink, width=w_p)
        draw.line([cx + tw + int(4 * escala), hom_y, cx + tw + int(52 * escala), hom_y - int(18 * escala) + gesto], fill=ink, width=w_p)
    elif pose == "pensando":
        draw.line([cx - tw - int(4 * escala), hom_y, cx - tw - int(14 * escala), cadera_y + int(18 * escala)], fill=ink, width=w_p)
        draw.line([cx + tw + int(4 * escala), hom_y, cx + tw + int(28 * escala), hom_y + int(14 * escala), cx + int(24 * escala), cuello_y - int(6 * escala)], fill=ink, width=w_p)
    elif pose == "celebrando":
        draw.line([cx - tw - int(4 * escala), hom_y, cx - tw - int(34 * escala), hom_y - int(55 * escala) + gesto], fill=ink, width=w_p)
        draw.line([cx + tw + int(4 * escala), hom_y, cx + tw + int(34 * escala), hom_y - int(55 * escala) - gesto], fill=ink, width=w_p)
    else:
        draw.line([cx - tw - int(4 * escala), hom_y, cx - tw - int(18 * escala), cadera_y + int(22 * escala) + gesto // 2], fill=ink, width=w_p)
        draw.line([cx + tw + int(4 * escala), hom_y, cx + tw + int(18 * escala), cadera_y + int(22 * escala) - gesto // 2], fill=ink, width=w_p)

    # Cabeza grande redonda estilo @mrsiudi1
    r_cab = int(52 * escala)
    hy = cuello_y - r_cab + int(8 * escala)

    if genero == "mujer":
        # Melena oscura detrás de la cabeza
        draw.chord([cx - r_cab - int(8 * escala), hy - r_cab - int(6 * escala), cx + r_cab + int(8 * escala), hy + r_cab + int(18 * escala)], 160, 20, fill=(24, 24, 28), outline=ink, width=4)

    draw.ellipse([cx - r_cab, hy - r_cab, cx + r_cab, hy + r_cab], fill=piel, outline=ink, width=max(4, int(5 * escala)))

    # Cabello con mechones estilo @mrsiudi1
    if genero == "hombre":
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
    else:
        draw.chord([cx - r_cab, hy - r_cab, cx + r_cab, hy - int(8 * escala)], 180, 360, fill=(24, 24, 28))

    # Ojos grandes blancos con contorno negro y pupila (seña de identidad del Video 2)
    r_ojo = int(15 * escala)
    ox1, ox2 = cx - int(18 * escala), cx + int(18 * escala)
    oy = hy - int(2 * escala)
    parpadeo = (int(t_anim * 10) % 30) == 0

    if parpadeo or emocion == "tranquilo":
        draw.arc([ox1 - r_ojo, oy - 6, ox1 + r_ojo, oy + 10], 180, 360, fill=ink, width=max(3, int(4 * escala)))
        draw.arc([ox2 - r_ojo, oy - 6, ox2 + r_ojo, oy + 10], 180, 360, fill=ink, width=max(3, int(4 * escala)))
    else:
        draw.ellipse([ox1 - r_ojo, oy - r_ojo, ox1 + r_ojo, oy + r_ojo], fill=(255, 255, 255), outline=ink, width=max(3, int(4 * escala)))
        draw.ellipse([ox2 - r_ojo, oy - r_ojo, ox2 + r_ojo, oy + r_ojo], fill=(255, 255, 255), outline=ink, width=max(3, int(4 * escala)))
        r_pup = max(3, int(6 * escala))
        draw.ellipse([ox1 - r_pup, oy - r_pup, ox1 + r_pup, oy + r_pup], fill=ink)
        draw.ellipse([ox2 - r_pup, oy - r_pup, ox2 + r_pup, oy + r_pup], fill=ink)

    # Cejas expresivas
    cw_b = max(3, int(4 * escala))
    if emocion == "enojado":
        draw.line([ox1 - 10, oy - r_ojo - 8, ox1 + 10, oy - r_ojo + 2], fill=ink, width=cw_b)
        draw.line([ox2 - 10, oy - r_ojo + 2, ox2 + 10, oy - r_ojo - 8], fill=ink, width=cw_b)
    elif emocion in ("sorprendido", "triste"):
        draw.arc([ox1 - 10, oy - r_ojo - 12, ox1 + 10, oy - r_ojo], 180, 360, fill=ink, width=cw_b)
        draw.arc([ox2 - 10, oy - r_ojo - 12, ox2 + 10, oy - r_ojo], 180, 360, fill=ink, width=cw_b)
    else:
        draw.line([ox1 - 9, oy - r_ojo - 6, ox1 + 9, oy - r_ojo - 8], fill=ink, width=cw_b)
        draw.line([ox2 - 9, oy - r_ojo - 8, ox2 + 9, oy - r_ojo - 6], fill=ink, width=cw_b)

    # Boca animada sincronizada
    apertura = abs(math.sin(t_anim * 17))
    my = hy + int(26 * escala)
    if emocion in ("feliz", "tranquilo"):
        if apertura > 0.35:
            draw.chord([cx - int(18 * escala), my - int(8 * escala), cx + int(18 * escala), my + int((8 + apertura * 10) * escala)], 0, 180, fill=(215, 75, 75), outline=ink, width=3)
        else:
            draw.arc([cx - int(18 * escala), my - int(10 * escala), cx + int(18 * escala), my + int(10 * escala)], 15, 165, fill=ink, width=cw_b)
    elif emocion == "sorprendido":
        ro = int((8 + apertura * 5) * escala)
        draw.ellipse([cx - ro, my - ro, cx + ro, my + ro], fill=(215, 75, 75), outline=ink, width=3)
    else:
        draw.arc([cx - int(16 * escala), my - int(4 * escala), cx + int(16 * escala), my + int(12 * escala)], 195, 345, fill=ink, width=cw_b)

def dibujar_escenario_completo(draw, w, h, escena, t_anim, dur_esc):
    escenario = escena.get("escenario", "pizarra_tarjeta")
    emocion = escena.get("emocion", "pensando")
    icono = escena.get("icono", "foco")
    titulo_tarjeta = escena.get("titulo_tarjeta", "CLAVE").upper()
    ink = (25, 28, 35)
    progreso = min(1.0, t_anim / max(0.4, dur_esc * 0.45))

    if escenario == "dormitorio_noche":
        # Habitación nocturna azul oscuro con ventana, reloj y cama (igual al seg 0:04 del Video 2)
        draw.rectangle([0, 0, w, 780], fill=(34, 42, 64))
        draw.rectangle([0, 780, w, h], fill=(78, 56, 44))
        draw.line([0, 780, w, 780], fill=ink, width=5)
        # Ventana noche
        draw.rectangle([60, 210, 220, 380], fill=(22, 28, 44), outline=ink, width=5)
        draw.line([140, 210, 140, 380], fill=ink, width=4)
        draw.ellipse([85, 235, 115, 265], fill=(248, 240, 185))
        # Reloj en pared
        dibujar_icono_vectorial(draw, 575, 350, "reloj", t_anim, radio=48)
        # Cama de madera
        draw.rectangle([75, 580, 105, 810], fill=(156, 104, 58), outline=ink, width=4)
        draw.rectangle([420, 660, 445, 810], fill=(156, 104, 58), outline=ink, width=4)
        draw.rectangle([105, 715, 425, 765], fill=(182, 126, 72), outline=ink, width=4)
        draw.rectangle([105, 685, 420, 718], fill=(235, 238, 245), outline=ink, width=4)
        # Almohada y protagonista acostado mirando al techo
        draw.ellipse([112, 650, 175, 690], fill=(255, 255, 255), outline=ink, width=4)
        draw.ellipse([145, 622, 225, 702], fill=(255, 255, 255), outline=ink, width=4)
        draw.chord([145, 622, 225, 702], 120, 250, fill=(24, 24, 28))
        draw.ellipse([172, 642, 198, 668], fill=(255, 255, 255), outline=ink, width=3)
        draw.ellipse([182, 652, 190, 660], fill=ink)
        draw.rectangle([225, 642, 315, 696], fill=(64, 126, 214), outline=ink, width=4)
        draw.line([315, 668, 395, 668], fill=ink, width=5)
        # Nube de pensamiento con ícono del tema
        if progreso > 0.25:
            draw.ellipse([300, 565, 318, 583], fill=(255, 255, 255), outline=ink, width=3)
            draw.ellipse([325, 535, 352, 562], fill=(255, 255, 255), outline=ink, width=3)
            draw.rounded_rectangle([290, 370, 550, 520], radius=55, fill=(255, 255, 255), outline=ink, width=4)
            dibujar_icono_vectorial(draw, 420, 445, icono, t_anim, radio=42)

    elif escenario == "sala_conversacion":
        # Sala interior cálida con ventana, estante, alfombra y 3 personajes (igual al seg 0:50 del Video 2)
        draw.rectangle([0, 0, w, 745], fill=(238, 226, 206))
        draw.rectangle([0, 745, w, h], fill=(182, 134, 88))
        draw.line([0, 745, w, 745], fill=ink, width=5)
        # Ventana
        draw.rectangle([210, 260, 380, 470], fill=(175, 222, 248), outline=ink, width=5)
        draw.line([295, 260, 295, 470], fill=ink, width=4)
        draw.line([210, 365, 380, 365], fill=ink, width=4)
        # Estante con libros
        draw.line([485, 395, 680, 395], fill=(142, 92, 52), width=10)
        for idx_b, cb in enumerate([(225, 75, 68), (68, 146, 224), (245, 196, 56), (76, 178, 112)]):
            bx = 505 + idx_b * 34
            draw.rectangle([bx, 330, bx + 26, 390], fill=cb, outline=ink, width=3)
        # Alfombra ovalada
        draw.ellipse([110, 785, 610, 885], fill=(156, 86, 112), outline=ink, width=4)
        # 3 personajes interactuando
        dibujar_personaje_mrsiudi(draw, 165, 835, emocion, t_anim, "azul", "hombre", escala=0.92, pose="normal")
        dibujar_personaje_mrsiudi(draw, 445, 835, "feliz", t_anim + 0.4, "naranja", "hombre", escala=0.92, pose="senalando")
        dibujar_personaje_mrsiudi(draw, 585, 835, "sorprendido", t_anim + 0.8, "rosa", "mujer", escala=0.92, pose="normal")
        # Burbuja con ícono del tema sobre ellos
        draw.rounded_rectangle([395, 455, 575, 575], radius=35, fill=(255, 255, 255), outline=ink, width=4)
        dibujar_icono_vectorial(draw, 485, 515, icono, t_anim, radio=36)

    elif escenario == "calle_trafico":
        # Ciudad con edificios pastel, farolas y carros animados (igual al seg 0:16 del Video 2)
        draw.rectangle([0, 0, w, 650], fill=(176, 208, 236))
        edificios = [
            (20, 290, 160, (242, 224, 178)),
            (170, 230, 320, (172, 212, 184)),
            (330, 270, 480, (238, 188, 182)),
            (490, 220, 690, (186, 204, 232))
        ]
        for x1, y1, x2, col_e in edificios:
            draw.rectangle([x1, y1, x2, 650], fill=col_e, outline=ink, width=4)
            for wy in range(y1 + 25, 610, 45):
                for wx in range(x1 + 20, x2 - 25, 42):
                    draw.rectangle([wx, wy, wx + 22, wy + 26], fill=(248, 245, 225), outline=ink, width=2)
        # Asfalto
        draw.rectangle([0, 650, w, h], fill=(74, 78, 88))
        for lx in range(20, w, 110):
            draw.rectangle([lx, 765, lx + 65, 777], fill=(248, 212, 68))
        # Carro rojo con personaje dentro
        shift = int(math.sin(t_anim * 3) * 18)
        cx_c = 250 + shift
        draw.rounded_rectangle([cx_c - 125, 675, cx_c + 125, 745], radius=24, fill=(214, 58, 58), outline=ink, width=4)
        draw.polygon([(cx_c - 75, 675), (cx_c - 45, 625), (cx_c + 45, 625), (cx_c + 75, 675)], fill=(214, 58, 58), outline=ink, width=4)
        draw.rectangle([cx_c - 42, 635, cx_c + 38, 672], fill=(195, 228, 248), outline=ink, width=3)
        draw.ellipse([cx_c - 90, 725, cx_c - 40, 775], fill=(35, 38, 44), outline=ink, width=4)
        draw.ellipse([cx_c + 40, 725, cx_c + 90, 775], fill=(35, 38, 44), outline=ink, width=4)
        # Ícono flotante arriba
        draw.rounded_rectangle([475, 445, 655, 585], radius=30, fill=(255, 255, 255), outline=ink, width=4)
        dibujar_icono_vectorial(draw, 565, 515, icono, t_anim, radio=40)

    elif escenario == "parque_banco":
        # Parque con colinas, árboles y personaje sentado en banco (igual al seg 0:38 del Video 2)
        draw.rectangle([0, 0, w, 580], fill=(176, 214, 244))
        draw.ellipse([-100, 480, 480, 760], fill=(122, 192, 108), outline=ink, width=3)
        draw.ellipse([260, 470, 840, 760], fill=(104, 176, 94), outline=ink, width=3)
        draw.rectangle([0, 620, w, h], fill=(96, 168, 86))
        # Árboles
        for tx in (115, 605):
            draw.rectangle([tx - 14, 490, tx + 14, 640], fill=(134, 88, 52), outline=ink, width=4)
            draw.ellipse([tx - 65, 385, tx + 65, 515], fill=(74, 152, 72), outline=ink, width=4)
        # Banco de madera
        draw.rectangle([215, 615, 505, 685], fill=(176, 124, 68), outline=ink, width=4)
        draw.rectangle([215, 705, 505, 728], fill=(156, 104, 52), outline=ink, width=4)
        draw.rectangle([235, 728, 255, 795], fill=(60, 64, 70))
        draw.rectangle([465, 728, 485, 795], fill=(60, 64, 70))
        # Personaje sentado en el banco
        dibujar_personaje_mrsiudi(draw, 360, 765, emocion, t_anim, "azul", "hombre", escala=0.95, pose="pensando")
        draw.rounded_rectangle([475, 310, 655, 450], radius=30, fill=(255, 255, 255), outline=ink, width=4)
        dibujar_icono_vectorial(draw, 565, 380, icono, t_anim, radio=40)

    elif escenario == "comparacion_arriba_abajo":
        # Dos recuadros comparativos con símbolo '=' en el centro (igual al seg 0:28 del Video 2)
        dibujar_fondo_pizarra_radial(draw, w, h)
        # Tarjeta superior (reacción negativa / problema)
        draw.rounded_rectangle([85, 265, 635, 505], radius=26, fill=(255, 238, 238), outline=ink, width=5)
        dibujar_personaje_mrsiudi(draw, 225, 490, "enojado", t_anim, "naranja", "hombre", escala=0.72, pose="normal")
        dibujar_icono_vectorial(draw, 465, 385, "nube_tormenta", t_anim, radio=44)
        # Círculo central con '='
        draw.ellipse([325, 515, 395, 585], fill=(255, 255, 255), outline=ink, width=4)
        draw.line([345, 543, 375, 543], fill=ink, width=5)
        draw.line([345, 557, 375, 557], fill=ink, width=5)
        # Tarjeta inferior (reacción positiva / solución)
        draw.rounded_rectangle([85, 595, 635, 835], radius=26, fill=(236, 248, 240), outline=ink, width=5)
        dibujar_personaje_mrsiudi(draw, 225, 820, "feliz", t_anim, "azul", "hombre", escala=0.72, pose="celebrando")
        dibujar_icono_vectorial(draw, 465, 715, icono, t_anim, radio=44)

    elif escenario == "circulo_control":
        # Diagrama de dos círculos concéntricos estilo @mrsiudi1 (seg 0:49 del Video 2)
        dibujar_fondo_pizarra_radial(draw, w, h)
        cx, cy = w // 2, 565
        draw.ellipse([cx - 265, cy - 265, cx + 265, cy + 265], fill=(224, 228, 234), outline=(185, 56, 56), width=6)
        draw.ellipse([cx - 145, cy - 145, cx + 145, cy + 145], fill=(198, 236, 208), outline=(48, 138, 78), width=6)
        dibujar_personaje_mrsiudi(draw, cx, cy + 108, emocion, t_anim, "azul", "hombre", escala=0.68, pose="normal")
        # 2 íconos satélite en el aro exterior
        draw.ellipse([cx - 255, cy - 155, cx - 165, cy - 65], fill=(255, 255, 255), outline=ink, width=4)
        dibujar_icono_vectorial(draw, cx - 210, cy - 110, icono, t_anim, radio=26)
        draw.ellipse([cx + 165, cy - 155, cx + 255, cy - 65], fill=(255, 255, 255), outline=ink, width=4)
        dibujar_icono_vectorial(draw, cx + 210, cy - 110, "reloj", t_anim, radio=26)

    else:  # pizarra_tarjeta (protagonista a la izquierda + tarjeta ilustrada a la derecha, seg 0:10 Video 2)
        dibujar_fondo_pizarra_radial(draw, w, h)
        dibujar_personaje_mrsiudi(draw, 195, 815, emocion, t_anim, "azul", "hombre", escala=1.08, pose="senalando")
        # Tarjeta ilustrada con cabecera azul oscura
        tx1, ty1, tx2, ty2 = 345, 415, 675, 695
        draw.rounded_rectangle([tx1 + 8, ty1 + 8, tx2 + 8, ty2 + 8], radius=22, fill=(205, 210, 218))
        draw.rounded_rectangle([tx1, ty1, tx2, ty2], radius=22, fill=(255, 255, 255), outline=ink, width=5)
        draw.rounded_rectangle([tx1, ty2 - 58, tx2, ty2], radius=18, fill=(64, 96, 136), outline=ink, width=4)
        dibujar_icono_vectorial(draw, (tx1 + tx2) // 2, (ty1 + ty2 - 58) // 2, icono, t_anim, radio=54)
        font_card = cargar_fuente(24)
        txt_c = titulo_tarjeta[:18]
        cw = draw.textlength(txt_c, font=font_card)
        draw.text(((tx1 + tx2 - cw) / 2, ty2 - 42), txt_c, font=font_card, fill=(255, 255, 255))

def dibujar_subtitulo_palabra_por_palabra(draw, w, h, texto_sub, progreso_tiempo):
    palabras = [p.upper() for p in texto_sub.split() if p.strip()]
    if not palabras:
        return
    idx = min(len(palabras) - 1, int(progreso_tiempo * len(palabras)))
    palabra = palabras[idx]

    font = cargar_fuente(66)
    tw = draw.textlength(palabra, font=font)
    tx = (w - tw) / 2
    ty = 915

    # Contorno negro grueso estilo @mrsiudi1 / TikTok / Shorts
    for dx in (-5, -3, 0, 3, 5):
        for dy in (-5, -3, 0, 3, 5):
            if dx != 0 or dy != 0:
                draw.text((tx + dx, ty + dy), palabra, font=font, fill=(0, 0, 0))

    color_txt = (255, 216, 48) if (idx == len(palabras) - 1 or len(palabra) >= 7) else (255, 255, 255)
    draw.text((tx, ty), palabra, font=font, fill=color_txt)

def renderizar_frame(w, h, escena, f_idx, total_frames, fps):
    img = Image.new("RGB", (w, h), (242, 243, 245))
    draw = ImageDraw.Draw(img)

    t_anim = f_idx / fps
    dur_esc = total_frames / fps
    progreso_tiempo = f_idx / max(1, total_frames)

    dibujar_escenario_completo(draw, w, h, escena, t_anim, dur_esc)
    dibujar_cinta_superior(draw, w, escena.get("cinta", "ATENCIÓN"), escena.get("color_cinta", "azul"), min(1.0, progreso_tiempo * 3.0))
    dibujar_subtitulo_palabra_por_palabra(draw, w, h, escena["texto"], progreso_tiempo)
    return img

def construir_video(tema):
    trabajo = f"/tmp/short_{int(time.time())}_{random.randint(100,999)}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        guion = generar_guion_ia(tema)
        escenas = guion["escenas"][:9]
        titulo_tema = guion.get("titulo", tema)

        fps = 24
        w, h = 720, 1280
        clips_escena = []

        for idx, esc in enumerate(escenas):
            mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
            asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
            dur = obtener_duracion(mp3_path)
            total_frames = int(math.ceil(dur * fps))

            frames_dir = os.path.join(trabajo, f"frames_{idx}")
            os.makedirs(frames_dir, exist_ok=True)

            for f_i in range(total_frames):
                img = renderizar_frame(w, h, esc, f_i, total_frames, fps)
                img.save(os.path.join(frames_dir, f"f_{f_i:05d}.jpg"), quality=88)

            clip_mp4 = os.path.join(trabajo, f"clip_{idx}.mp4")
            subprocess.run([
                "ffmpeg", "-y", "-framerate", str(fps),
                "-i", os.path.join(frames_dir, "f_%05d.jpg"),
                "-i", mp3_path,
                "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-shortest", clip_mp4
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
        generar_ambiente_wav(amb_wav, dur_total)

        video_final = f"/tmp/final_{int(time.time())}.mp4"
        if dur_total > 58.0:
            factor = min(1.25, dur_total / 55.0)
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
            "description": descripcion + "\n\n#Shorts #Animacion #Psicologia #Historias",
            "tags": ["Shorts", "animacion", "psicologia", "historias", "curiosidades"],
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
        enviar_mensaje(chat_id, f"Creando Short animado estilo @mrsiudi1 sobre: {tema}...")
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
            enviar_mensaje(chat_id, f"Auto-Short animado iniciado: {tema}")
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
    return "Bot de Shorts Animado Estilo MrSiudi1 activo.", 200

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
