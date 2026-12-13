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
    "historias reales increíbles y poco conocidas de personajes históricos",
    "psicología oscura y comportamiento humano explicado con ejemplos",
    "experimentos psicológicos famosos y perturbadores",
    "datos del cerebro humano, dopamina y hábitos diarios",
    "historias reales de decisiones absurdas que cambiaron la historia",
    "finanzas, mentalidad y errores silenciosos que comete la mayoría",
    "misterios reales resueltos que parecen sacados de una serie"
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
        f"Inventa UN solo tema viral, intrigante y fácil de contar en animación stickman en español "
        f"dentro de la categoría: '{cat}'. "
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

    respaldo = f"La historia real detrás de {cat} que casi nadie conoce"
    HISTORIAL_TEMAS.append(respaldo)
    return respaldo

def generar_guion_ia(tema):
    fondos_validos = ["campo", "habitacion", "oficina", "calle", "laboratorio", "escenario", "noche_misterio"]
    poses_validas = ["explicando", "senalando", "asustado_corriendo", "pensando", "brazos_cruzados", "celebrando"]
    emociones_validas = ["neutro", "sorprendido", "feliz", "enojado", "asustado", "pensando"]
    props_validos = ["multitud", "animales", "dinero", "corona", "reloj", "cerebro", "celular", "fuego", "trofeo", "libros", "ninguno"]

    prompt = (
        f"Crea un guion viral de 48 segundos (MÁXIMO 120 palabras en total entre todas las escenas) en español "
        f"estilo storytelling animado como @nacho.glowup siguiendo exactamente esta historia o instrucción: '{tema}'. "
        f"Divide la historia en exactamente 10 escenas secuenciales con gancho fuerte, desarrollo y cierre impactante. "
        f"Para CADA escena elige la actuación del stickman:\n"
        f"- 'texto': frase narrada en español (10 a 12 palabras máximo, sin emojis).\n"
        f"- 'fondo': uno de {fondos_validos}\n"
        f"- 'pose': uno de {poses_validas}\n"
        f"- 'emocion': uno de {emociones_validas}\n"
        f"- 'prop': uno de {props_validos} (el elemento que aparece junto al personaje)\n"
        f"Responde SOLO en JSON válido con esta estructura exacta:\n"
        f'{{"titulo": "Título viral max 60 chars", "descripcion": "Descripción corta 2 líneas", '
        f'"escenas": [{{"texto": "...", "fondo": "...", "pose": "...", "emocion": "...", "prop": "..."}}]}}'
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
                if esc.get("fondo") not in fondos_validos:
                    esc["fondo"] = "noche_misterio"
                if esc.get("pose") not in poses_validas:
                    esc["pose"] = "explicando"
                if esc.get("emocion") not in emociones_validas:
                    esc["emocion"] = "neutro"
                if esc.get("prop") not in props_validos:
                    esc["prop"] = "ninguno"
            return data
    except Exception as e:
        print("Fallback guion:", e)

    return {
        "titulo": tema[:60],
        "descripcion": f"Historia animada sobre {tema}.",
        "escenas": [
            {"texto": f"Lo que estás a punto de descubrir sobre {tema} parece mentira.", "fondo": "noche_misterio", "pose": "senalando", "emocion": "sorprendido", "prop": "ninguno"},
            {"texto": "Todo comenzó cuando nadie esperaba lo que estaba por suceder.", "fondo": "calle", "pose": "pensando", "emocion": "pensando", "prop": "reloj"},
            {"texto": "Al principio todo parecía bajo control y perfectamente planeado.", "fondo": "oficina", "pose": "brazos_cruzados", "emocion": "feliz", "prop": "corona"},
            {"texto": "Pero en cuestión de segundos la situación dio un giro inesperado.", "fondo": "campo", "pose": "senalando", "emocion": "sorprendido", "prop": "animales"},
            {"texto": "De pronto decenas aparecieron rodeando por completo el lugar.", "fondo": "campo", "pose": "asustado_corriendo", "emocion": "asustado", "prop": "multitud"},
            {"texto": "Intentaron frenar el caos pero ya era demasiado tarde.", "fondo": "calle", "pose": "asustado_corriendo", "emocion": "enojado", "prop": "fuego"},
            {"texto": "Nadie podía creer lo que estaba pasando frente a sus ojos.", "fondo": "escenario", "pose": "explicando", "emocion": "sorprendido", "prop": "multitud"},
            {"texto": "Lo que iba a ser una victoria terminó en una huida histórica.", "fondo": "campo", "pose": "asustado_corriendo", "emocion": "asustado", "prop": "animales"},
            {"texto": "Hoy este suceso demuestra que hasta los más poderosos cometen errores.", "fondo": "laboratorio", "pose": "explicando", "emocion": "pensando", "prop": "libros"},
            {"texto": "Guarda este video y compártelo con alguien que ame estas historias.", "fondo": "escenario", "pose": "celebrando", "emocion": "feliz", "prop": "trofeo"}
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
            pulso = 0.5 + 0.5 * math.sin(2 * math.pi * 1.4 * t)
            onda = math.sin(2 * math.pi * 65.4 * t) * 0.55 + math.sin(2 * math.pi * 98.0 * t) * 0.45
            val = int(onda * pulso * 850)
            frames.extend(struct.pack("<h", max(-32767, min(32767, val))))
        wf.writeframes(frames)

def obtener_duracion(ruta_audio):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", ruta_audio
    ]
    res = subprocess.check_output(cmd).decode().strip()
    return max(1.2, float(res))

def dibujar_fondo_2d(draw, w, h, fondo):
    # Suelo base tipo ilustración 2D limpia (estilo @nacho.glowup)
    suelo_y = 755

    if fondo == "campo":
        draw.rectangle([0, 0, w, suelo_y], fill=(168, 216, 248))
        # Nubes suaves
        for nx, ny in [(140, 170), (540, 220)]:
            draw.ellipse([nx - 60, ny - 25, nx + 60, ny + 25], fill=(255, 255, 255))
            draw.ellipse([nx - 30, ny - 40, nx + 40, ny + 20], fill=(255, 255, 255))
        # Colinas
        draw.ellipse([-120, 560, 480, 860], fill=(116, 194, 108))
        draw.ellipse([260, 580, 860, 880], fill=(96, 176, 92))
        draw.rectangle([0, suelo_y, w, h], fill=(78, 152, 76))
        draw.line([0, suelo_y, w, suelo_y], fill=(35, 45, 35), width=5)

    elif fondo == "habitacion":
        draw.rectangle([0, 0, w, suelo_y], fill=(238, 232, 220))
        # Ventana
        draw.rectangle([90, 200, 270, 420], fill=(185, 225, 252), outline=(45, 45, 50), width=6)
        draw.line([180, 200, 180, 420], fill=(45, 45, 50), width=5)
        draw.line([90, 310, 270, 310], fill=(45, 45, 50), width=5)
        # Póster en la pared
        draw.rectangle([470, 210, 620, 380], fill=(255, 215, 95), outline=(45, 45, 50), width=5)
        draw.rectangle([0, suelo_y, w, h], fill=(182, 142, 102))
        draw.line([0, suelo_y, w, suelo_y], fill=(35, 35, 40), width=5)

    elif fondo == "oficina":
        draw.rectangle([0, 0, w, suelo_y], fill=(224, 232, 240))
        # Ventanal moderno
        draw.rectangle([70, 160, 650, 460], fill=(195, 222, 245), outline=(50, 60, 75), width=6)
        for vx in (260, 455):
            draw.line([vx, 160, vx, 460], fill=(50, 60, 75), width=5)
        draw.rectangle([0, suelo_y, w, h], fill=(130, 140, 155))
        draw.line([0, suelo_y, w, suelo_y], fill=(35, 40, 48), width=5)

    elif fondo == "calle":
        draw.rectangle([0, 0, w, suelo_y], fill=(182, 212, 238))
        # Siluetas de edificios limpios
        edificios = [(40, 260, 190, (165, 178, 196)), (210, 190, 380, (145, 160, 182)), (480, 240, 670, (165, 178, 196))]
        for x1, y1, x2, col_e in edificios:
            draw.rectangle([x1, y1, x2, suelo_y], fill=col_e, outline=(45, 52, 65), width=4)
        draw.rectangle([0, suelo_y, w, h], fill=(95, 100, 112))
        draw.line([0, suelo_y, w, suelo_y], fill=(30, 32, 38), width=5)

    elif fondo == "laboratorio":
        draw.rectangle([0, 0, w, suelo_y], fill=(216, 236, 234))
        # Pizarra atrás
        draw.rectangle([100, 190, 620, 440], fill=(250, 252, 252), outline=(40, 55, 60), width=6)
        draw.line([140, 260, 380, 260], fill=(80, 165, 160), width=5)
        draw.line([140, 310, 520, 310], fill=(140, 160, 165), width=4)
        draw.rectangle([0, suelo_y, w, h], fill=(145, 168, 170))
        draw.line([0, suelo_y, w, suelo_y], fill=(30, 40, 42), width=5)

    elif fondo == "escenario":
        draw.rectangle([0, 0, w, suelo_y], fill=(36, 32, 54))
        # Haz de luz focal (spotlight)
        draw.polygon([(360, 80), (110, suelo_y), (610, suelo_y)], fill=(68, 62, 98))
        draw.rectangle([0, suelo_y, w, h], fill=(88, 56, 44))
        draw.line([0, suelo_y, w, suelo_y], fill=(25, 20, 25), width=5)

    else:  # noche_misterio
        draw.rectangle([0, 0, w, suelo_y], fill=(26, 32, 48))
        # Luna
        draw.ellipse([520, 140, 620, 240], fill=(248, 242, 205))
        draw.rectangle([0, suelo_y, w, h], fill=(42, 50, 68))
        draw.line([0, suelo_y, w, suelo_y], fill=(15, 18, 28), width=5)

def dibujar_prop_escena(draw, px, py, prop, t_anim):
    bob = int(math.sin(t_anim * 6) * 6)
    py += bob
    ink = (25, 28, 34)

    if prop == "animales":
        # Varios conejos / criaturitas saltando alrededor
        for idx, (ox, oy) in enumerate([(-40, 45), (35, 55), (105, 40)]):
            salto = abs(int(math.sin(t_anim * 9 + idx) * 14))
            cx, cy = px + ox, py + oy - salto
            # Orejas
            draw.ellipse([cx - 12, cy - 38, cx - 3, cy - 12], fill=(245, 245, 245), outline=ink, width=3)
            draw.ellipse([cx + 3, cy - 38, cx + 12, cy - 12], fill=(245, 245, 245), outline=ink, width=3)
            # Cuerpo/cabeza
            draw.ellipse([cx - 18, cy - 18, cx + 18, cy + 16], fill=(255, 255, 255), outline=ink, width=3)
            draw.ellipse([cx - 8, cy - 8, cx - 3, cy - 3], fill=(220, 45, 45))
            draw.ellipse([cx + 3, cy - 8, cx + 8, cy - 3], fill=(220, 45, 45))

    elif prop == "multitud":
        # Mini stickmen secundarios reaccionando
        for idx, ox in enumerate([-35, 35, 100]):
            mx, my = px + ox, py + 15 + int(math.sin(t_anim * 8 + idx) * 5)
            draw.ellipse([mx - 22, my - 70, mx + 22, my - 26], fill=(255, 255, 255), outline=ink, width=4)
            draw.line([mx, my - 26, mx, my + 30], fill=ink, width=5)
            draw.line([mx, my - 10, mx - 24, my - 32], fill=ink, width=5)
            draw.line([mx, my - 10, mx + 24, my - 32], fill=ink, width=5)
            draw.line([mx, my + 30, mx - 16, my + 68], fill=ink, width=5)
            draw.line([mx, my + 30, mx + 16, my + 68], fill=ink, width=5)

    elif prop == "corona":
        draw.polygon([
            (px - 45, py + 15), (px - 55, py - 35), (px - 20, py - 10),
            (px, py - 45), (px + 20, py - 10), (px + 55, py - 35), (px + 45, py + 15)
        ], fill=(255, 208, 48), outline=ink, width=4)

    elif prop == "dinero":
        for idx, (ox, oy) in enumerate([(-25, -15), (15, 5), (-10, 25)]):
            draw.rectangle([px + ox - 40, py + oy - 20, px + ox + 40, py + oy + 20], fill=(112, 206, 118), outline=ink, width=4)
            draw.ellipse([px + ox - 12, py + oy - 12, px + ox + 12, py + oy + 12], fill=(76, 168, 82))

    elif prop == "reloj":
        draw.ellipse([px - 48, py - 48, px + 48, py + 48], fill=(255, 255, 255), outline=ink, width=5)
        ang = t_anim * 6
        draw.line([px, py, px + int(math.cos(ang) * 32), py + int(math.sin(ang) * 32)], fill=(225, 55, 55), width=5)
        draw.line([px, py, px + 22, py - 10], fill=ink, width=5)

    elif prop == "cerebro":
        draw.ellipse([px - 50, py - 35, px + 10, py + 30], fill=(255, 165, 185), outline=ink, width=4)
        draw.ellipse([px - 10, py - 35, px + 50, py + 30], fill=(255, 145, 170), outline=ink, width=4)

    elif prop == "celular":
        draw.rounded_rectangle([px - 28, py - 52, px + 28, py + 52], radius=10, fill=(40, 46, 58), outline=ink, width=4)
        draw.rectangle([px - 21, py - 38, px + 21, py + 36], fill=(115, 200, 255))

    elif prop == "fuego":
        for ox, scale in [(-30, 0.8), (25, 0.9), (0, 1.1)]:
            fx, fy = px + ox, py + 35
            h_f = int(75 * scale + math.sin(t_anim * 14 + ox) * 8)
            draw.polygon([(fx - 24, fy), (fx, fy - h_f), (fx + 24, fy)], fill=(255, 110, 30), outline=ink, width=3)
            draw.polygon([(fx - 12, fy), (fx, fy - int(h_f * 0.6)), (fx + 12, fy)], fill=(255, 220, 60))

    elif prop == "trofeo":
        draw.polygon([(px - 36, py - 40), (px + 36, py - 40), (px + 20, py + 10), (px - 20, py + 10)], fill=(255, 206, 45), outline=ink, width=4)
        draw.rectangle([px - 8, py + 10, px + 8, py + 35], fill=(255, 206, 45), outline=ink, width=4)
        draw.rectangle([px - 28, py + 35, px + 28, py + 50], fill=(95, 65, 45), outline=ink, width=4)

    elif prop == "libros":
        colores_l = [(225, 75, 65), (65, 145, 225), (245, 195, 55)]
        for i, c in enumerate(colores_l):
            ly = py + 25 - i * 24
            draw.rectangle([px - 45, ly - 10, px + 45, ly + 10], fill=c, outline=ink, width=4)

def dibujar_stickman_nacho(draw, cx, suelo_y, pose, emocion, t_anim, mirando_der=True):
    ink = (22, 24, 30)
    blanco = (255, 255, 255)
    dir_x = 1 if mirando_der else -1

    # Rebote natural de respiración / carrera
    if pose == "asustado_corriendo":
        rebote_y = abs(int(math.sin(t_anim * 16) * 16))
        inclinacion = 18 * dir_x
    else:
        rebote_y = int(math.sin(t_anim * 5.5) * 5)
        inclinacion = 0

    cadera_x = cx
    cadera_y = suelo_y - 125 - rebote_y
    cuello_x = cx + inclinacion
    cuello_y = cadera_y - 135
    hombro_y = cuello_y + 22

    # 1. Piernas animadas
    if pose == "asustado_corriendo":
        paso = math.sin(t_anim * 16)
        rod_1 = (cadera_x + int(paso * 35), cadera_y + 60)
        pie_1 = (cadera_x + int(paso * 55) - 15, suelo_y - max(0, int(paso * 22)))
        rod_2 = (cadera_x - int(paso * 35), cadera_y + 60)
        pie_2 = (cadera_x - int(paso * 55) - 15, suelo_y - max(0, int(-paso * 22)))
        draw.line([cadera_x, cadera_y, rod_1[0], rod_1[1], pie_1[0], pie_1[1]], fill=ink, width=10)
        draw.line([cadera_x, cadera_y, rod_2[0], rod_2[1], pie_2[0], pie_2[1]], fill=ink, width=10)
    else:
        draw.line([cadera_x, cadera_y, cadera_x - 32, suelo_y], fill=ink, width=10)
        draw.line([cadera_x, cadera_y, cadera_x + 32, suelo_y], fill=ink, width=10)

    # 2. Torso
    draw.line([cadera_x, cadera_y, cuello_x, cuello_y], fill=ink, width=11)

    # 3. Brazos articulados según la pose
    gesto = int(math.sin(t_anim * 9) * 14)
    if pose == "senalando":
        # Brazo derecho apunta hacia el prop
        draw.line([cuello_x, hombro_y, cuello_x + 65 * dir_x, hombro_y - 15 + gesto // 2, cuello_x + 125 * dir_x, hombro_y - 25], fill=ink, width=9)
        draw.ellipse([cuello_x + 118 * dir_x, hombro_y - 33, cuello_x + 134 * dir_x, hombro_y - 17], fill=blanco, outline=ink, width=4)
        # Otro brazo en la cintura
        draw.line([cuello_x, hombro_y, cuello_x - 45 * dir_x, hombro_y + 45, cadera_x - 10 * dir_x, cadera_y - 15], fill=ink, width=9)

    elif pose == "asustado_corriendo" or pose == "celebrando":
        # Ambos brazos arriba moviéndose
        draw.line([cuello_x, hombro_y, cuello_x - 55, hombro_y - 50 + gesto, cuello_x - 75, hombro_y - 115 - gesto], fill=ink, width=9)
        draw.line([cuello_x, hombro_y, cuello_x + 55, hombro_y - 50 - gesto, cuello_x + 75, hombro_y - 115 + gesto], fill=ink, width=9)
        draw.ellipse([cuello_x - 84, hombro_y - 124 - gesto, cuello_x - 66, hombro_y - 106 - gesto], fill=blanco, outline=ink, width=4)
        draw.ellipse([cuello_x + 66, hombro_y - 124 + gesto, cuello_x + 84, hombro_y - 106 + gesto], fill=blanco, outline=ink, width=4)

    elif pose == "pensando":
        # Mano en el mentón
        draw.line([cuello_x, hombro_y, cuello_x + 48 * dir_x, hombro_y + 25, cuello_x + 22 * dir_x, cuello_y - 10], fill=ink, width=9)
        draw.ellipse([cuello_x + 13 * dir_x, cuello_y - 19, cuello_x + 31 * dir_x, cuello_y - 1], fill=blanco, outline=ink, width=4)
        draw.line([cuello_x, hombro_y, cuello_x - 35 * dir_x, hombro_y + 50, cuello_x + 15 * dir_x, hombro_y + 45], fill=ink, width=9)

    elif pose == "brazos_cruzados":
        draw.line([cuello_x, hombro_y, cuello_x - 42, hombro_y + 38, cuello_x + 36, hombro_y + 35], fill=ink, width=9)
        draw.line([cuello_x, hombro_y, cuello_x + 42, hombro_y + 38, cuello_x - 36, hombro_y + 35], fill=ink, width=9)

    else:  # explicando (gesticula al hablar como @nacho.glowup)
        draw.line([cuello_x, hombro_y, cuello_x - 55, hombro_y + 25, cuello_x - 85, hombro_y - 25 + gesto], fill=ink, width=9)
        draw.line([cuello_x, hombro_y, cuello_x + 55, hombro_y + 25, cuello_x + 85, hombro_y - 25 - gesto], fill=ink, width=9)
        draw.ellipse([cuello_x - 94, hombro_y - 34 + gesto, cuello_x - 76, hombro_y - 16 + gesto], fill=blanco, outline=ink, width=4)
        draw.ellipse([cuello_x + 76, hombro_y - 34 - gesto, cuello_x + 94, hombro_y - 16 - gesto], fill=blanco, outline=ink, width=4)

    # 4. Cabeza grande expresiva (estilo @nacho.glowup)
    r_cab = 64
    hx = cuello_x
    hy = cuello_y - r_cab + 6
    draw.ellipse([hx - r_cab, hy - r_cab, hx + r_cab, hy + r_cab], fill=blanco, outline=ink, width=7)

    # Ojos animados (con parpadeo cada ~2.5s)
    parpadeo = (int(t_anim * 10) % 28) == 0
    ox_izq = hx - 20 + (6 * dir_x)
    ox_der = hx + 20 + (6 * dir_x)
    oy = hy - 8

    if parpadeo:
        draw.line([ox_izq - 10, oy, ox_izq + 10, oy], fill=ink, width=5)
        draw.line([ox_der - 10, oy, ox_der + 10, oy], fill=ink, width=5)
    elif emocion in ("sorprendido", "asustado"):
        draw.ellipse([ox_izq - 12, oy - 12, ox_izq + 12, oy + 12], fill=blanco, outline=ink, width=4)
        draw.ellipse([ox_der - 12, oy - 12, ox_der + 12, oy + 12], fill=blanco, outline=ink, width=4)
        draw.ellipse([ox_izq - 4, oy - 4, ox_izq + 4, oy + 4], fill=ink)
        draw.ellipse([ox_der - 4, oy - 4, ox_der + 4, oy + 4], fill=ink)
    else:
        draw.ellipse([ox_izq - 7, oy - 9, ox_izq + 7, oy + 9], fill=ink)
        draw.ellipse([ox_der - 7, oy - 9, ox_der + 7, oy + 9], fill=ink)

    # Cejas expresivas
    if emocion == "enojado":
        draw.line([ox_izq - 12, oy - 22, ox_izq + 12, oy - 13], fill=ink, width=5)
        draw.line([ox_der - 12, oy - 13, ox_der + 12, oy - 22], fill=ink, width=5)
    elif emocion in ("sorprendido", "asustado"):
        draw.arc([ox_izq - 12, oy - 28, ox_izq + 12, oy - 14], 180, 360, fill=ink, width=4)
        draw.arc([ox_der - 12, oy - 28, ox_der + 12, oy - 14], 180, 360, fill=ink, width=4)
    elif emocion == "pensando":
        draw.line([ox_izq - 11, oy - 17, ox_izq + 11, oy - 17], fill=ink, width=4)
        draw.line([ox_der - 11, oy - 24, ox_der + 11, oy - 19], fill=ink, width=4)
    else:
        draw.line([ox_izq - 11, oy - 18, ox_izq + 11, oy - 20], fill=ink, width=4)
        draw.line([ox_der - 11, oy - 20, ox_der + 11, oy - 18], fill=ink, width=4)

    # Boca sincronizada al hablar (lip-sync dinámico)
    apertura = abs(math.sin(t_anim * 18))
    mx = hx + (5 * dir_x)
    my = hy + 26
    if emocion in ("sorprendido", "asustado"):
        rw, rh = 14, int(14 + apertura * 8)
        draw.ellipse([mx - rw, my - rh, mx + rw, my + rh], fill=(210, 65, 65), outline=ink, width=4)
    elif emocion == "feliz":
        alto_boca = int(8 + apertura * 14)
        draw.chord([mx - 22, my - 10, mx + 22, my + alto_boca], 0, 180, fill=(215, 70, 70), outline=ink, width=4)
    elif emocion == "enojado":
        alto_boca = int(6 + apertura * 12)
        draw.rectangle([mx - 18, my - 4, mx + 18, my + alto_boca], fill=(215, 70, 70), outline=ink, width=4)
    else:
        if apertura > 0.35:
            rh = int(5 + apertura * 10)
            draw.ellipse([mx - 16, my - rh, mx + 16, my + rh], fill=(215, 70, 70), outline=ink, width=4)
        else:
            draw.line([mx - 16, my, mx + 16, my], fill=ink, width=5)

    # Efectos expresivos tipo cómic alrededor de la cabeza
    if emocion == "asustado":
        # Gotas de sudor cayendo
        gota_y = hy - 35 + int((t_anim * 30) % 25)
        draw.polygon([(hx - r_cab - 18, gota_y), (hx - r_cab - 26, gota_y + 18), (hx - r_cab - 10, gota_y + 18)], fill=(95, 195, 255), outline=ink, width=2)
    elif emocion == "sorprendido":
        # Signos de exclamación rojos
        draw.rectangle([hx + r_cab + 14, hy - 55, hx + r_cab + 24, hy - 22], fill=(235, 55, 55), outline=ink, width=2)
        draw.ellipse([hx + r_cab + 14, hy - 15, hx + r_cab + 24, hy - 5], fill=(235, 55, 55), outline=ink, width=2)

def dibujar_subtitulos_nacho(draw, w, h, texto_sub):
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 42)
    except Exception:
        font = ImageFont.load_default()

    palabras = texto_sub.upper().split()
    lineas, actual = [], ""
    for p in palabras:
        prueba = (actual + " " + p).strip()
        if draw.textlength(prueba, font=font) <= w - 80:
            actual = prueba
        else:
            lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)

    base_y = 815
    for i, linea in enumerate(lineas):
        tw = draw.textlength(linea, font=font)
        tx = (w - tw) / 2
        ty = base_y + i * 54
        # Contorno negro grueso estilo YouTube Shorts viral
        for dx in (-4, -2, 0, 2, 4):
            for dy in (-4, -2, 0, 2, 4):
                if dx != 0 or dy != 0:
                    draw.text((tx + dx, ty + dy), linea, font=font, fill=(0, 0, 0))
        color_txt = (255, 226, 52) if i == len(lineas) - 1 else (255, 255, 255)
        draw.text((tx, ty), linea, font=font, fill=color_txt)

def renderizar_frame_animado(w, h, escena, t_anim):
    img = Image.new("RGB", (w, h), (240, 240, 240))
    draw = ImageDraw.Draw(img)

    fondo = escena.get("fondo", "campo")
    pose = escena.get("pose", "explicando")
    emocion = escena.get("emocion", "neutro")
    prop = escena.get("prop", "ninguno")

    dibujar_fondo_2d(draw, w, h, fondo)

    suelo_y = 755
    if prop == "ninguno":
        dibujar_stickman_nacho(draw, w // 2, suelo_y, pose, emocion, t_anim, mirando_der=True)
    else:
        dibujar_stickman_nacho(draw, 235, suelo_y, pose, emocion, t_anim, mirando_der=True)
        dibujar_prop_escena(draw, 515, suelo_y - 95, prop, t_anim)

    dibujar_subtitulos_nacho(draw, w, h, escena["texto"])
    return img

def construir_video(tema):
    trabajo = f"/tmp/short_{int(time.time())}_{random.randint(100,999)}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        guion = generar_guion_ia(tema)
        escenas = guion["escenas"][:10]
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
                t_anim = f_i / fps
                img = renderizar_frame_animado(w, h, esc, t_anim)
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
            "description": descripcion + "\n\n#Shorts #Animacion #Historias #Curiosidades",
            "tags": ["Shorts", "animacion", "stickman", "historias", "curiosidades"],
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
        enviar_mensaje(chat_id, f"Animando Short estilo stickman sobre: {tema}...")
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
            enviar_mensaje(chat_id, f"Short animado publicado en YouTube:\n{link_yt}")
    except Exception as e:
        print("Error auto-short:", e)
        if chat_id:
            enviar_mensaje(chat_id, f"Error en subida automática a YouTube: {e}")
    finally:
        if video_path and os.path.exists(video_path):
            os.remove(video_path)

@app.route("/", methods=["GET"])
def home():
    return "Bot de Shorts Stickman Animado activo.", 200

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
