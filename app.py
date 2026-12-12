import os
import re
import json
import time
import math
import wave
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
    "psicología oscura y comportamiento humano",
    "historias reales de personas que cambiaron su vida desde cero",
    "secretos del cerebro, dopamina y concentración",
    "finanzas personales, dinero y mentalidad de riqueza",
    "experimentos psicológicos famosos y sorprendentes",
    "hábitos silenciosos de disciplina y productividad",
    "curiosidades históricas y misterios resueltos",
    "impacto de la tecnología, redes sociales y videojuegos en la mente"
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
        f"Inventa UN solo tema viral, intrigante y específico para un YouTube Short narrado en español "
        f"dentro de la categoría: '{cat}'. "
        f"No repitas ninguno de estos temas anteriores: [{evitar}]. "
        f"Responde únicamente con la frase del tema (máximo 14 palabras), sin comillas ni explicaciones."
    )
    try:
        semilla = random.randint(1, 999999)
        url = f"https://text.pollinations.ai/{requests.utils.quote(prompt)}?seed={semilla}"
        r = requests.get(url, timeout=30)
        tema = r.text.strip().strip('"').strip("'")
        if 10 <= len(tema) <= 120:
            HISTORIAL_TEMAS.append(tema)
            return tema
    except Exception as e:
        print("Error tema IA:", e)

    respaldo = f"El secreto psicológico detrás de {cat} que casi nadie conoce ({random.randint(10,99)})"
    HISTORIAL_TEMAS.append(respaldo)
    return respaldo

def generar_guion_ia(tema):
    fondos_validos = [
        "sala_gamer", "dormitorio", "escritorio", "parque", "calle",
        "gimnasio", "banco", "laboratorio", "hospital", "oficina", "escenario", "misterio"
    ]
    objetos_validos = [
        "consola", "caja_consola", "mando", "reloj", "laptop", "libros",
        "amigos", "dinero", "celular", "pesas", "cerebro", "trofeo", "llave", "corazon", "ninguno"
    ]
    emociones_validas = ["neutro", "sorprendido", "feliz", "serio", "triste", "enojado"]

    prompt = (
        f"Crea un guion viral de 55 segundos (~165 palabras en total) en español estilo storytelling "
        f"como @nacho.glowup sobre el tema: '{tema}'. "
        f"Divide la historia en exactamente 12 escenas secuenciales que cuenten una historia con inicio, giro y conclusión. "
        f"Para CADA escena elige el fondo y el objeto que mejor representen lo que dice esa frase exacta. "
        f"Responde SOLO en JSON válido con esta estructura exacta:\n"
        f'{{"titulo": "Título llamativo max 65 chars", "descripcion": "Descripción corta 2 líneas", '
        f'"escenas": [{{"texto": "12 a 15 palabras naturales sin emojis ni hashtags", '
        f'"fondo": "uno de {fondos_validos}", '
        f'"objeto": "uno de {objetos_validos}", '
        f'"emocion": "uno de {emociones_validas}"}}]}}'
    )
    try:
        semilla = random.randint(1, 999999)
        url = f"https://text.pollinations.ai/{requests.utils.quote(prompt)}?json=true&seed={semilla}"
        r = requests.get(url, timeout=50)
        data = limpiar_json_ia(r.text)
        if "escenas" in data and len(data["escenas"]) >= 6:
            for esc in data["escenas"]:
                if esc.get("fondo") not in fondos_validos:
                    esc["fondo"] = "misterio"
                if esc.get("objeto") not in objetos_validos:
                    esc["objeto"] = "ninguno"
                if esc.get("emocion") not in emociones_validas:
                    esc["emocion"] = "neutro"
            return data
    except Exception as e:
        print("Fallback guion:", e)

    return {
        "titulo": tema[:65],
        "descripcion": f"Historia completa sobre {tema}.",
        "escenas": [
            {"texto": f"Lo que estás a punto de descubrir sobre {tema} lo cambia todo.", "fondo": "misterio", "objeto": "llave", "emocion": "sorprendido"},
            {"texto": "Todo comienza en silencio mientras la mayoría sigue distraída cada día.", "fondo": "dormitorio", "objeto": "celular", "emocion": "serio"},
            {"texto": "Tu mente busca recompensas rápidas y evita cualquier esfuerzo incómodo.", "fondo": "sala_gamer", "objeto": "mando", "emocion": "triste"},
            {"texto": "Pero dentro de tu cerebro ocurre una batalla química cada minuto.", "fondo": "laboratorio", "objeto": "cerebro", "emocion": "sorprendido"},
            {"texto": "Cuando entiendes cómo funciona ese mecanismo tomas el control total.", "fondo": "escritorio", "objeto": "laptop", "emocion": "serio"},
            {"texto": "Los primeros días cuestan porque estás rompiendo patrones viejos.", "fondo": "gimnasio", "objeto": "pesas", "emocion": "enojado"},
            {"texto": "Luego notas cómo tu enfoque se vuelve más agudo que nunca.", "fondo": "oficina", "objeto": "libros", "emocion": "neutro"},
            {"texto": "Empiezas a construir resultados reales donde antes solo había excusas.", "fondo": "banco", "objeto": "dinero", "emocion": "feliz"},
            {"texto": "Incluso las personas a tu alrededor notan el cambio en tu energía.", "fondo": "parque", "objeto": "amigos", "emocion": "feliz"},
            {"texto": "Cada hora que proteges hoy se convierte en ventaja mañana.", "fondo": "calle", "objeto": "reloj", "emocion": "serio"},
            {"texto": "Al final quienes persisten alcanzan lo que otros creían imposible.", "fondo": "escenario", "objeto": "trofeo", "emocion": "feliz"},
            {"texto": "Guarda este video y da hoy mismo tu primer paso real.", "fondo": "misterio", "objeto": "corazon", "emocion": "feliz"}
        ]
    }

async def sintetizar_tts(texto, salida_mp3):
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+7%")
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
            # Pulso grave atmosférico muy suave de fondo
            pulso = 0.5 + 0.5 * math.sin(2 * math.pi * 1.6 * t)
            onda = math.sin(2 * math.pi * 65.4 * t) * 0.6 + math.sin(2 * math.pi * 98.0 * t) * 0.4
            val = int(onda * pulso * 1100)
            frames.extend(struct.pack("<h", max(-32767, min(32767, val))))
        wf.writeframes(frames)

def obtener_duracion(ruta_audio):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", ruta_audio
    ]
    res = subprocess.check_output(cmd).decode().strip()
    return max(1.2, float(res))

def dibujar_fondo_detallado(draw, w, h, fondo, frame_idx, fps):
    paletas = {
        "sala_gamer": ((16, 18, 38), (36, 28, 72)),
        "dormitorio": ((28, 32, 52), (54, 62, 92)),
        "escritorio": ((24, 34, 48), (48, 66, 90)),
        "parque": ((55, 135, 210), (135, 195, 240)),
        "calle": ((34, 40, 52), (70, 82, 102)),
        "gimnasio": ((30, 30, 36), (62, 64, 74)),
        "banco": ((18, 42, 34), (36, 78, 62)),
        "laboratorio": ((20, 44, 58), (44, 88, 112)),
        "hospital": ((195, 215, 225), (225, 238, 244)),
        "oficina": ((28, 38, 54), (58, 78, 106)),
        "escenario": ((18, 12, 28), (48, 22, 68)),
        "misterio": ((12, 12, 20), (32, 24, 46))
    }
    c1, c2 = paletas.get(fondo, ((20, 25, 42), (45, 55, 85)))
    for y in range(0, h, 8):
        t = y / h
        r = int(c1[0] * (1 - t) + c2[0] * t)
        g = int(c1[1] * (1 - t) + c2[1] * t)
        b = int(c1[2] * (1 - t) + c2[2] * t)
        draw.rectangle([0, y, w, y + 8], fill=(r, g, b))

    suelo_y = int(h * 0.72)

    if fondo == "sala_gamer":
        # Tira LED superior neón
        draw.line([0, 90, w, 90], fill=(0, 230, 255), width=8)
        draw.line([0, 102, w, 102], fill=(180, 50, 255), width=5)
        # Televisor en pared
        draw.rectangle([420, 260, 685, 430], fill=(12, 14, 22), outline=(40, 45, 65), width=8)
        draw.rectangle([432, 272, 673, 418], fill=(30, 90, 170))
        draw.ellipse([520, 315, 585, 380], fill=(255, 210, 40))
        # Mueble y consola
        draw.rectangle([410, 465, 695, suelo_y], fill=(55, 42, 36), outline=(25, 20, 18), width=4)
        draw.rectangle([450, 442, 570, 465], fill=(240, 240, 245), outline=(30, 30, 35), width=3)
        draw.rectangle([0, suelo_y, w, h], fill=(42, 32, 28))

    elif fondo == "dormitorio":
        # Ventana con luna y estrellas
        draw.rectangle([455, 190, 665, 400], fill=(20, 28, 58), outline=(90, 70, 55), width=10)
        draw.ellipse([580, 220, 630, 270], fill=(250, 240, 170))
        draw.line([560, 190, 560, 400], fill=(90, 70, 55), width=8)
        draw.line([455, 295, 665, 295], fill=(90, 70, 55), width=8)
        # Cama al fondo
        draw.rectangle([420, 560, 710, suelo_y], fill=(50, 95, 165), outline=(25, 35, 55), width=4)
        draw.rectangle([620, 530, 700, 565], fill=(240, 240, 245), outline=(30, 30, 35), width=3)
        draw.rectangle([0, suelo_y, w, h], fill=(68, 52, 42))

    elif fondo == "escritorio":
        # Repisa con libros
        draw.rectangle([430, 230, 685, 248], fill=(95, 65, 45))
        colores_lib = [(200, 60, 60), (60, 150, 210), (70, 180, 95), (230, 175, 50)]
        for i, col in enumerate(colores_lib):
            draw.rectangle([445 + i * 26, 165, 468 + i * 26, 230], fill=col, outline=(20, 20, 25), width=2)
        # Mesa y monitor
        draw.rectangle([410, 510, 700, 535], fill=(110, 75, 50), outline=(30, 20, 15), width=3)
        draw.rectangle([435, 535, 455, suelo_y], fill=(40, 40, 45))
        draw.rectangle([655, 535, 675, suelo_y], fill=(40, 40, 45))
        draw.rectangle([475, 385, 645, 490], fill=(25, 30, 40), outline=(180, 190, 205), width=5)
        draw.rectangle([545, 490, 575, 510], fill=(160, 170, 185))
        draw.rectangle([0, suelo_y, w, h], fill=(52, 44, 38))

    elif fondo == "parque":
        # Sol y nubes
        draw.ellipse([550, 120, 650, 220], fill=(255, 225, 70))
        draw.ellipse([110, 150, 250, 210], fill=(255, 255, 255))
        draw.ellipse([160, 130, 290, 200], fill=(255, 255, 255))
        # Árbol
        draw.rectangle([545, 430, 585, suelo_y], fill=(105, 68, 42))
        draw.ellipse([465, 280, 665, 460], fill=(46, 145, 68))
        draw.ellipse([495, 240, 635, 390], fill=(62, 170, 82))
        # Césped
        draw.rectangle([0, suelo_y, w, h], fill=(48, 138, 62))

    elif fondo == "calle":
        # Edificios al fondo
        draw.rectangle([410, 220, 540, suelo_y], fill=(52, 60, 78), outline=(25, 30, 40), width=4)
        draw.rectangle([555, 160, 700, suelo_y], fill=(42, 48, 64), outline=(25, 30, 40), width=4)
        for wy in range(250, 620, 65):
            draw.rectangle([435, wy, 465, wy + 35], fill=(245, 215, 95))
            draw.rectangle([585, wy - 40, 620, wy - 5], fill=(245, 215, 95))
        # Asfalto
        draw.rectangle([0, suelo_y, w, h], fill=(38, 40, 46))
        for lx in range(40, w, 130):
            draw.rectangle([lx, suelo_y + 85, lx + 70, suelo_y + 100], fill=(235, 200, 60))

    elif fondo == "gimnasio":
        # Espejo grande y rack de pesas
        draw.rectangle([425, 200, 685, 520], fill=(140, 175, 205), outline=(50, 55, 65), width=8)
        draw.line([450, 230, 520, 340], fill=(210, 235, 250), width=6)
        draw.rectangle([430, 560, 680, suelo_y], fill=(45, 45, 52))
        draw.rectangle([0, suelo_y, w, h], fill=(28, 28, 34))

    elif fondo == "banco":
        # Pantalla de gráficas verdes ascendentes
        draw.rectangle([420, 220, 685, 430], fill=(14, 28, 24), outline=(215, 180, 65), width=6)
        pts = [(445, 390), (495, 360), (545, 370), (595, 310), (655, 255)]
        draw.line(pts, fill=(65, 235, 130), width=7)
        draw.rectangle([0, suelo_y, w, h], fill=(26, 38, 32))

    elif fondo == "laboratorio":
        # Pizarra científica y mesa
        draw.rectangle([420, 210, 685, 410], fill=(28, 62, 54), outline=(130, 95, 60), width=8)
        draw.text((445, 245), "E = mc²   DNA", fill=(230, 245, 240))
        draw.rectangle([420, 530, 690, suelo_y], fill=(210, 220, 230))
        draw.rectangle([0, suelo_y, w, h], fill=(34, 52, 64))

    elif fondo == "hospital":
        # Cruz médica y monitor
        draw.rectangle([525, 200, 565, 310], fill=(220, 55, 55))
        draw.rectangle([490, 235, 600, 275], fill=(220, 55, 55))
        draw.rectangle([430, 360, 665, 480], fill=(20, 32, 42), outline=(90, 110, 125), width=5)
        draw.line([(445, 425), (500, 425), (520, 385), (540, 460), (560, 425), (645, 425)], fill=(70, 240, 120), width=4)
        draw.rectangle([0, suelo_y, w, h], fill=(165, 185, 198))

    elif fondo == "oficina":
        # Ventanal panorámico de ciudad
        draw.rectangle([415, 170, 690, 470], fill=(75, 130, 185), outline=(40, 48, 60), width=8)
        draw.rectangle([450, 310, 510, 470], fill=(45, 65, 90))
        draw.rectangle([530, 260, 600, 470], fill=(35, 52, 75))
        draw.rectangle([0, suelo_y, w, h], fill=(48, 52, 62))

    elif fondo == "escenario":
        # Haz de luz desde arriba
        draw.polygon([(360, 0), (140, suelo_y), (580, suelo_y)], fill=(75, 62, 115))
        draw.rectangle([0, suelo_y, w, h], fill=(32, 18, 24))

    else:  # misterio
        # Signos de interrogación flotantes sutiles
        off = int(math.sin(frame_idx / (fps * 0.5)) * 12)
        draw.text((480, 220 + off), "?", fill=(95, 75, 145))
        draw.text((600, 310 - off), "?", fill=(75, 60, 120))
        draw.rectangle([0, suelo_y, w, h], fill=(18, 18, 28))

    draw.line([0, suelo_y, w, suelo_y], fill=(20, 22, 30), width=5)

def dibujar_objeto_ilustrado(draw, cx, cy, objeto):
    if objeto == "ninguno":
        return

    # Tarjeta circular translúcida de respaldo para que destaque siempre
    draw.ellipse([cx - 88, cy - 88, cx + 88, cy + 88], fill=(22, 28, 44), outline=(255, 210, 60), width=5)

    if objeto in ("consola", "caja_consola"):
        draw.rectangle([cx - 48, cy - 34, cx + 48, cy + 36], fill=(240, 244, 250), outline=(25, 30, 45), width=4)
        draw.rectangle([cx - 32, cy - 34, cx + 32, cy + 36], fill=(30, 35, 50))
        draw.line([cx - 28, cy - 26, cx - 28, cy + 28], fill=(0, 190, 255), width=4)
    elif objeto == "mando":
        draw.rounded_rectangle([cx - 52, cy - 24, cx + 52, cy + 26], radius=20, fill=(35, 40, 52), outline=(230, 235, 245), width=3)
        draw.ellipse([cx - 34, cy - 10, cx - 16, cy + 8], fill=(90, 100, 120))
        draw.ellipse([cx + 18, cy - 12, cx + 30, cy], fill=(60, 210, 110))
        draw.ellipse([cx + 28, cy - 2, cx + 40, cy + 10], fill=(230, 70, 70))
    elif objeto == "reloj":
        draw.ellipse([cx - 46, cy - 46, cx + 46, cy + 46], fill=(250, 248, 240), outline=(220, 65, 55), width=6)
        draw.line([cx, cy, cx, cy - 28], fill=(25, 25, 30), width=5)
        draw.line([cx, cy, cx + 22, cy + 10], fill=(25, 25, 30), width=4)
    elif objeto == "laptop":
        draw.rectangle([cx - 44, cy - 34, cx + 44, cy + 18], fill=(45, 125, 225), outline=(220, 225, 235), width=4)
        draw.polygon([(cx - 56, cy + 18), (cx + 56, cy + 18), (cx + 64, cy + 32), (cx - 64, cy + 32)], fill=(195, 205, 215))
    elif objeto == "libros":
        draw.rectangle([cx - 45, cy + 8, cx + 45, cy + 28], fill=(215, 65, 65), outline=(25, 25, 30), width=3)
        draw.rectangle([cx - 40, cy - 12, cx + 40, cy + 8], fill=(65, 165, 225), outline=(25, 25, 30), width=3)
        draw.rectangle([cx - 35, cy - 32, cx + 35, cy - 12], fill=(75, 190, 95), outline=(25, 25, 30), width=3)
    elif objeto == "dinero":
        draw.rectangle([cx - 52, cy - 28, cx + 52, cy + 28], fill=(58, 175, 85), outline=(220, 250, 225), width=4)
        draw.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=(42, 135, 65))
        draw.text((cx - 8, cy - 10), "$", fill=(255, 255, 255))
    elif objeto == "celular":
        draw.rounded_rectangle([cx - 26, cy - 46, cx + 26, cy + 46], radius=10, fill=(30, 35, 48), outline=(235, 240, 250), width=4)
        draw.rectangle([cx - 20, cy - 34, cx + 20, cy + 32], fill=(65, 165, 240))
    elif objeto == "pesas":
        draw.line([cx - 52, cy, cx + 52, cy], fill=(210, 215, 225), width=8)
        draw.rectangle([cx - 48, cy - 26, cx - 32, cy + 26], fill=(55, 60, 72), outline=(230, 235, 245), width=3)
        draw.rectangle([cx + 32, cy - 26, cx + 48, cy + 26], fill=(55, 60, 72), outline=(230, 235, 245), width=3)
    elif objeto == "cerebro":
        draw.ellipse([cx - 44, cy - 34, cx + 6, cy + 32], fill=(245, 145, 170), outline=(45, 25, 35), width=3)
        draw.ellipse([cx - 6, cy - 34, cx + 44, cy + 32], fill=(245, 145, 170), outline=(45, 25, 35), width=3)
    elif objeto == "trofeo":
        draw.pieslice([cx - 32, cy - 42, cx + 32, cy + 18], start=0, end=180, fill=(250, 200, 45), outline=(40, 30, 15), width=3)
        draw.rectangle([cx - 8, cy + 10, cx + 8, cy + 32], fill=(250, 200, 45))
        draw.rectangle([cx - 26, cy + 30, cx + 26, cy + 42], fill=(140, 95, 45))
    elif objeto == "llave":
        draw.ellipse([cx - 44, cy - 20, cx - 8, cy + 16], fill=(250, 205, 55), outline=(40, 30, 15), width=4)
        draw.rectangle([cx - 10, cy - 6, cx + 46, cy + 6], fill=(250, 205, 55))
        draw.rectangle([cx + 24, cy + 6, cx + 34, cy + 20], fill=(250, 205, 55))
        draw.rectangle([cx + 38, cy + 6, cx + 46, cy + 20], fill=(250, 205, 55))
    elif objeto == "corazon":
        draw.ellipse([cx - 40, cy - 30, cx + 2, cy + 12], fill=(235, 55, 75))
        draw.ellipse([cx - 2, cy - 30, cx + 40, cy + 12], fill=(235, 55, 75))
        draw.polygon([(cx - 38, cy - 2), (cx + 38, cy - 2), (cx, cy + 44)], fill=(235, 55, 75))
    elif objeto == "amigos":
        draw.ellipse([cx - 42, cy - 28, cx - 10, cy + 4], fill=(245, 205, 175), outline=(25, 25, 30), width=3)
        draw.ellipse([cx + 10, cy - 28, cx + 42, cy + 4], fill=(235, 190, 160), outline=(25, 25, 30), width=3)
        draw.rounded_rectangle([cx - 48, cy + 6, cx - 4, cy + 42], radius=12, fill=(65, 145, 235))
        draw.rounded_rectangle([cx + 4, cy + 6, cx + 48, cy + 42], radius=12, fill=(235, 115, 65))

def dibujar_personaje_completo(draw, cx, cy, fondo, emocion, frame_idx, fps):
    # Piernas
    draw.rectangle([cx - 42, cy + 225, cx - 10, cy + 315], fill=(35, 42, 62), outline=(18, 2028), width=4)
    draw.rectangle([cx + 10, cy + 225, cx + 42, cy + 315], fill=(35, 42, 62), outline=(18, 20, 28), width=4)
    # Zapatos
    draw.rounded_rectangle([cx - 48, cy + 305, cx - 6, cy + 328], radius=8, fill=(235, 238, 245), outline=(20, 20, 25), width=3)
    draw.rounded_rectangle([cx + 6, cy + 305, cx + 48, cy + 328], radius=8, fill=(235, 238, 245), outline=(20, 20, 25), width=3)

    # Brazos animados (gesticulan suave)
    gesto = int(math.sin(frame_idx / (fps * 0.28)) * 14)
    # Brazo izquierdo
    draw.line([cx - 72, cy + 95, cx - 110, cy + 165 + gesto], fill=(55, 135, 75), width=26)
    draw.ellipse([cx - 124, cy + 152 + gesto, cx - 96, cy + 180 + gesto], fill=(245, 208, 178), outline=(25, 20, 20), width=3)
    # Brazo derecho (apunta o se mueve)
    draw.line([cx + 72, cy + 95, cx + 115, cy + 150 - gesto], fill=(55, 135, 75), width=26)
    draw.ellipse([cx + 101, cy + 136 - gesto, cx + 129, cy + 164 - gesto], fill=(245, 208, 178), outline=(25, 20, 20), width=3)

    # Torso / Sudadera
    draw.rounded_rectangle([cx - 78, cy + 68, cx + 78, cy + 232], radius=34, fill=(62, 148, 82), outline=(20, 28, 24), width=5)
    draw.line([cx, cy + 82, cx, cy + 230], fill=(38, 95, 52), width=4)

    # Cabeza
    draw.ellipse([cx - 72, cy - 82, cx + 72, cy + 62], fill=(245, 208, 178), outline=(25, 20, 20), width=5)
    # Cabello
    draw.pieslice([cx - 76, cy - 90, cx + 76, cy + 6], start=180, end=360, fill=(28, 30, 38))

    # Audífonos en sala gamer o escritorio
    if fondo in ("sala_gamer", "escritorio"):
        draw.arc([cx - 84, cy - 94, cx + 84, cy + 20], 180, 360, fill=(45, 185, 235), width=8)
        draw.rounded_rectangle([cx - 92, cy - 32, cx - 68, cy + 16], radius=10, fill=(45, 185, 235), outline=(20, 25, 35), width=3)
        draw.rounded_rectangle([cx + 68, cy - 32, cx + 92, cy + 16], radius=10, fill=(45, 185, 235), outline=(20, 25, 35), width=3)

    # Ojos con parpadeo
    parpadeo = (frame_idx % (fps * 3)) < 3
    if parpadeo:
        draw.line([cx - 40, cy - 16, cx - 14, cy - 16], fill=(20, 20, 20), width=4)
        draw.line([cx + 14, cy - 16, cx + 40, cy - 16], fill=(20, 20, 20), width=4)
    else:
        draw.ellipse([cx - 36, cy - 26, cx - 18, cy - 8], fill=(20, 20, 20))
        draw.ellipse([cx + 18, cy - 26, cx + 36, cy - 8], fill=(20, 20, 20))
        draw.ellipse([cx - 32, cy - 23, cx - 26, cy - 17], fill=(255, 255, 255))
        draw.ellipse([cx + 22, cy - 23, cx + 28, cy - 17], fill=(255, 255, 255))

    # Cejas expresivas
    if emocion in ("serio", "enojado"):
        draw.line([cx - 42, cy - 36, cx - 12, cy - 28], fill=(25, 25, 30), width=5)
        draw.line([cx + 12, cy - 28, cx + 42, cy - 36], fill=(25, 25, 30), width=5)
    elif emocion == "sorprendido":
        draw.arc([cx - 42, cy - 48, cx - 12, cy - 30], 180, 360, fill=(25, 25, 30), width=4)
        draw.arc([cx + 12, cy - 48, cx + 42, cy - 30], 180, 360, fill=(25, 25, 30), width=4)
    else:
        draw.line([cx - 40, cy - 34, cx - 14, cy - 34], fill=(25, 25, 30), width=4)
        draw.line([cx + 14, cy - 34, cx + 40, cy - 34], fill=(25, 25, 30), width=4)

    # Boca natural moderada
    apertura = abs(math.sin(frame_idx / (fps * 0.15))) * 10
    if apertura > 3.2:
        draw.ellipse([cx - 16, cy + 18 - int(apertura / 2), cx + 16, cy + 20 + int(apertura)], fill=(155, 45, 55), outline=(30, 20, 20), width=3)
    else:
        if emocion == "feliz":
            draw.arc([cx - 18, cy + 12, cx + 18, cy + 30], 0, 180, fill=(30, 20, 20), width=4)
        else:
            draw.line([cx - 16, cy + 22, cx + 16, cy + 22], fill=(30, 20, 20), width=4)

def dibujar_subtitulos_seguros(draw, w, h, texto_sub):
    # Zona segura: centro-abajo (arriba de los botones y descripción de YouTube Shorts)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40)
    except Exception:
        font = ImageFont.load_default()

    palabras = texto_sub.upper().split()
    lineas, linea_actual = [], ""
    for p in palabras:
        prueba = (linea_actual + " " + p).strip()
        if len(prueba) <= 22:
            linea_actual = prueba
        else:
            lineas.append(linea_actual)
            linea_actual = p
    if linea_actual:
        lineas.append(linea_actual)

    base_y = int(h * 0.65)
    for i, l in enumerate(lineas):
        tw = draw.textlength(l, font=font)
        tx = (w - tw) / 2
        ty = base_y + i * 48
        # Contorno negro grueso estilo @nacho.glowup
        for dx in (-3, 0, 3):
            for dy in (-3, 0, 3):
                if dx != 0 or dy != 0:
                    draw.text((tx + dx, ty + dy), l, font=font, fill=(0, 0, 0))
        color_txt = (255, 230, 45) if i == len(lineas) - 1 else (255, 255, 255)
        draw.text((tx, ty), l, font=font, fill=color_txt)

def dibujar_escena(w, h, fondo, objeto, emocion, frame_idx, fps, texto_sub):
    img = Image.new("RGB", (w, h), (15, 18, 30))
    draw = ImageDraw.Draw(img)

    dibujar_fondo_detallado(draw, w, h, fondo, frame_idx, fps)

    flotacion = int(math.sin(frame_idx / (fps * 0.35)) * 10)
    dibujar_objeto_ilustrado(draw, int(w * 0.75), int(h * 0.25) + flotacion, objeto)

    resp = int(math.sin(frame_idx / (fps * 0.4)) * 4)
    dibujar_personaje_completo(draw, int(w * 0.28), int(h * 0.47) + resp, fondo, emocion, frame_idx, fps)

    dibujar_subtitulos_seguros(draw, w, h, texto_sub)
    return img

def construir_video(tema):
    trabajo = f"/tmp/short_{int(time.time())}_{random.randint(100,999)}"
    os.makedirs(trabajo, exist_ok=True)
    guion = generar_guion_ia(tema)
    escenas = guion["escenas"]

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
            img = dibujar_escena(
                w, h,
                esc.get("fondo", "misterio"),
                esc.get("objeto", "ninguno"),
                esc.get("emocion", "neutro"),
                f_i, fps, esc["texto"]
            )
            img.save(os.path.join(frames_dir, f"f_{f_i:05d}.jpg"), quality=86)

        clip_mp4 = os.path.join(trabajo, f"clip_{idx}.mp4")
        subprocess.run([
            "ffmpeg", "-y", "-framerate", str(fps),
            "-i", os.path.join(frames_dir, "f_%05d.jpg"),
            "-i", mp3_path,
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", clip_mp4
        ], check=True)
        clips_escena.append(clip_mp4)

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

    video_final = os.path.join(trabajo, "short_final.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-i", video_unido, "-i", amb_wav,
        "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", video_final
    ], check=True)

    return video_final, guion.get("titulo", tema), guion.get("descripcion", tema)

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
            "description": descripcion + "\n\n#Shorts #Historias #Curiosidades #Psicologia",
            "tags": ["Shorts", "historias", "curiosidades", "psicologia", "motivacion"],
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
    try:
        enviar_mensaje(chat_id, f"Generando tu Short sobre: {tema}...")
        video_path, titulo, _ = construir_video(tema)
        enviar_video(chat_id, video_path, caption=titulo)
    except Exception as e:
        enviar_mensaje(chat_id, f"Error generando video: {e}")

def proceso_automatico_youtube(chat_id, tema):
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

@app.route("/", methods=["GET"])
def home():
    return "Bot de Shorts IA activo.", 200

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
        if texto.startswith("/start"):
            enviar_mensaje(chat_id, f"Bot listo. Tu Chat ID es: {chat_id}\nUsa /short [tema] o /subir [tema].")
        elif texto.startswith("/short"):
            tema = texto.replace("/short", "", 1).strip() or generar_tema_nuevo_ia()
            threading.Thread(target=proceso_manual_telegram, args=(chat_id, tema)).start()
        elif texto.startswith("/subir"):
            tema = texto.replace("/subir", "", 1).strip() or generar_tema_nuevo_ia()
            threading.Thread(target=proceso_automatico_youtube, args=(chat_id, tema)).start()

    return jsonify({"ok": True}), 200

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
