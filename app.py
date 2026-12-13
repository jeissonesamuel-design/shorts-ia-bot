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
        f"Inventa UN solo tema viral, intrigante y específico para un YouTube Short tipo documental en español "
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

    respaldo = f"El secreto detrás de {cat} que casi nadie conoce"
    HISTORIAL_TEMAS.append(respaldo)
    return respaldo

def generar_guion_ia(tema):
    diagramas_validos = ["grafica", "balanza", "cerebro", "reloj", "diana", "ruta", "bombilla"]
    paletas_validas = ["pizarra_crema", "documental_oscuro", "editorial_azul"]

    prompt = (
        f"Crea un guion viral de 55 segundos (~165 palabras en total) en español estilo mini-documental explicativo "
        f"siguiendo exactamente esta instrucción o historia del usuario: '{tema}'. "
        f"Divide la historia en exactamente 12 escenas secuenciales con inicio, desarrollo y giro final. "
        f"Para CADA escena elige el diagrama visual que mejor ilustre la idea de esa frase y una palabra clave en mayúsculas de 1 a 2 palabras (dato o concepto central). "
        f"Responde SOLO en JSON válido con esta estructura exacta:\n"
        f'{{"titulo": "Título llamativo max 65 chars", "descripcion": "Descripción corta 2 líneas", '
        f'"paleta": "una de {paletas_validas}", '
        f'"escenas": [{{"texto": "12 a 15 palabras naturales sin emojis ni hashtags", '
        f'"etiqueta": "1 o 2 PALABRAS CLAVE EN MAYUSCULAS", '
        f'"diagrama": "uno de {diagramas_validos}"}}]}}'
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
        if "escenas" in data and len(data["escenas"]) >= 6:
            if data.get("paleta") not in paletas_validas:
                data["paleta"] = "pizarra_crema"
            for esc in data["escenas"]:
                if esc.get("diagrama") not in diagramas_validos:
                    esc["diagrama"] = "bombilla"
                if not esc.get("etiqueta"):
                    esc["etiqueta"] = "CLAVE"
            return data
    except Exception as e:
        print("Fallback guion:", e)

    return {
        "titulo": tema[:65],
        "descripcion": f"Mini documental sobre {tema}.",
        "paleta": "pizarra_crema",
        "escenas": [
            {"texto": f"Lo que estás a punto de descubrir sobre {tema} lo cambia todo.", "etiqueta": "EL ORIGEN", "diagrama": "bombilla"},
            {"texto": "Todo comienza en silencio mientras la mayoría pasa por alto los detalles.", "etiqueta": "EL INICIO", "diagrama": "reloj"},
            {"texto": "Al analizar los hechos aparece un patrón que pocos logran ver.", "etiqueta": "EL PATRÓN", "diagrama": "cerebro"},
            {"texto": "Dos fuerzas opuestas chocan constantemente en cada decisión importante.", "etiqueta": "EL CONFLICTO", "diagrama": "balanza"},
            {"texto": "Cuando entiendes el mecanismo real tu perspectiva cambia por completo.", "etiqueta": "EL GIRO", "diagrama": "diana"},
            {"texto": "Cada paso sigue una secuencia lógica que explica lo sucedido.", "etiqueta": "EL PROCESO", "diagrama": "ruta"},
            {"texto": "Los datos demuestran cómo pequeños cambios producen efectos enormes.", "etiqueta": "EL IMPACTO", "diagrama": "grafica"},
            {"texto": "La diferencia está en observar con calma donde otros solo reaccionan.", "etiqueta": "ENFOQUE", "diagrama": "diana"},
            {"texto": "Con el tiempo esa ventaja silenciosa se vuelve imposible de ignorar.", "etiqueta": "VENTAJA", "diagrama": "grafica"},
            {"texto": "La historia demuestra que los detalles definen el resultado final.", "etiqueta": "EVIDENCIA", "diagrama": "ruta"},
            {"texto": "Ahora ya conoces la verdad completa detrás de este fenómeno.", "etiqueta": "VERDAD", "diagrama": "bombilla"},
            {"texto": "Guarda este video y compártelo con alguien que deba saberlo.", "etiqueta": "COMPARTE", "diagrama": "cerebro"}
        ]
    }

async def sintetizar_tts(texto, salida_mp3):
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+6%")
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
            onda = math.sin(2 * math.pi * 65.4 * t) * 0.6 + math.sin(2 * math.pi * 98.0 * t) * 0.4
            val = int(onda * pulso * 950)
            frames.extend(struct.pack("<h", max(-32767, min(32767, val))))
        wf.writeframes(frames)

def obtener_duracion(ruta_audio):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", ruta_audio
    ]
    res = subprocess.check_output(cmd).decode().strip()
    return max(1.2, float(res))

def cargar_fuente(tam, negrita=True):
    rutas = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if negrita else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    ]
    for r in rutas:
        if os.path.exists(r):
            try:
                return ImageFont.truetype(r, tam)
            except Exception:
                pass
    return ImageFont.load_default()

def obtener_colores_estilo(paleta):
    if paleta == "documental_oscuro":
        return {
            "fondo": (18, 20, 26),
            "grid": (30, 34, 44),
            "tarjeta": (28, 32, 42),
            "sombra": (10, 11, 15),
            "tinta": (242, 244, 248),
            "tinta_suave": (160, 170, 190),
            "acento": (245, 196, 48),
            "acento_2": (68, 175, 245),
            "sub_bg": (12, 14, 18)
        }
    elif paleta == "editorial_azul":
        return {
            "fondo": (236, 242, 248),
            "grid": (214, 224, 236),
            "tarjeta": (255, 255, 255),
            "sombra": (190, 204, 220),
            "tinta": (22, 34, 54),
            "tinta_suave": (95, 112, 138),
            "acento": (225, 78, 56),
            "acento_2": (36, 120, 215),
            "sub_bg": (22, 34, 54)
        }
    # Por defecto: pizarra_crema (estilo papel minimalista / Opuscar)
    return {
        "fondo": (247, 243, 234),
        "grid": (230, 224, 212),
        "tarjeta": (255, 253, 249),
        "sombra": (208, 200, 186),
        "tinta": (28, 30, 36),
        "tinta_suave": (110, 108, 102),
        "acento": (218, 68, 55),
        "acento_2": (38, 118, 188),
        "sub_bg": (28, 30, 36)
    }

def dibujar_polilinea_progresiva(draw, puntos, progreso, color, ancho):
    if len(puntos) < 2 or progreso <= 0:
        return
    total_seg = len(puntos) - 1
    seg_activos = progreso * total_seg
    completos = int(seg_activos)
    frac = seg_activos - completos

    for i in range(min(completos, total_seg)):
        draw.line([puntos[i][0], puntos[i][1], puntos[i + 1][0], puntos[i + 1][1]], fill=color, width=ancho)

    if completos < total_seg and frac > 0:
        x1, y1 = puntos[completos]
        x2, y2 = puntos[completos + 1]
        xm = int(x1 + (x2 - x1) * frac)
        ym = int(y1 + (y2 - y1) * frac)
        draw.line([x1, y1, xm, ym], fill=color, width=ancho)

def dibujar_diagrama_pizarra(draw, cx, cy, diagrama, progreso, col):
    tinta = col["tinta"]
    acento = col["acento"]
    acento_2 = col["acento_2"]
    suave = col["tinta_suave"]

    if diagrama == "grafica":
        # Ejes de pizarra
        draw.line([cx - 170, cy + 110, cx + 170, cy + 110], fill=tinta, width=5)
        draw.line([cx - 150, cy + 130, cx - 150, cy - 110], fill=tinta, width=5)
        # Líneas guía horizontales
        for gy in (-60, -10, 40):
            draw.line([cx - 140, cy + gy, cx + 160, cy + gy], fill=suave, width=2)
        puntos = [
            (cx - 140, cy + 90),
            (cx - 75, cy + 55),
            (cx - 10, cy + 65),
            (cx + 60, cy - 5),
            (cx + 145, cy - 85)
        ]
        dibujar_polilinea_progresiva(draw, puntos, progreso, acento, 8)
        n_vis = int(progreso * len(puntos))
        for px, py in puntos[:max(1, n_vis)]:
            draw.ellipse([px - 10, py - 10, px + 10, py + 10], fill=acento, outline=tinta, width=3)

    elif diagrama == "balanza":
        # Base y mástil
        draw.line([cx - 90, cy + 115, cx + 90, cy + 115], fill=tinta, width=7)
        draw.line([cx, cy + 115, cx, cy - 75], fill=tinta, width=6)
        inclinacion = int(math.sin(progreso * math.pi * 1.5) * 24)
        x_izq, y_izq = cx - 140, cy - 55 - inclinacion
        x_der, y_der = cx + 140, cy - 55 + inclinacion
        draw.line([x_izq, y_izq, x_der, y_der], fill=tinta, width=6)
        draw.ellipse([cx - 12, cy - 87, cx + 12, cy - 63], fill=acento, outline=tinta, width=3)
        # Platillos
        draw.line([x_izq, y_izq, x_izq - 35, y_izq + 65], fill=suave, width=3)
        draw.line([x_izq, y_izq, x_izq + 35, y_izq + 65], fill=suave, width=3)
        draw.rectangle([x_izq - 45, y_izq + 65, x_izq + 45, y_izq + 82], fill=acento_2, outline=tinta, width=3)

        draw.line([x_der, y_der, x_der - 35, y_der + 65], fill=suave, width=3)
        draw.line([x_der, y_der, x_der + 35, y_der + 65], fill=suave, width=3)
        draw.rectangle([x_der - 45, y_der + 65, x_der + 45, y_der + 82], fill=acento, outline=tinta, width=3)

    elif diagrama == "cerebro":
        nodos = [
            (cx, cy - 75), (cx - 95, cy - 30), (cx + 95, cy - 30),
            (cx - 75, cy + 60), (cx + 75, cy + 60), (cx, cy + 10)
        ]
        conexiones = [(0, 1), (0, 2), (1, 3), (2, 4), (1, 5), (2, 5), (3, 5), (4, 5), (3, 4)]
        visibles = max(1, int(progreso * len(conexiones)))
        for idx_c in range(visibles):
            a, b = conexiones[idx_c]
            draw.line([nodos[a][0], nodos[a][1], nodos[b][0], nodos[b][1]], fill=suave, width=4)
        for i, (nx, ny) in enumerate(nodos):
            r = 22 if i == 5 else 16
            fill_c = acento if i in (0, 5) else acento_2
            draw.ellipse([nx - r, ny - r, nx + r, ny + r], fill=fill_c, outline=tinta, width=4)

    elif diagrama == "reloj":
        draw.ellipse([cx - 105, cy - 105, cx + 105, cy + 105], fill=col["tarjeta"], outline=tinta, width=7)
        for ang_deg in range(0, 360, 30):
            rad = math.radians(ang_deg)
            x1 = cx + int(math.cos(rad) * 82)
            y1 = cy + int(math.sin(rad) * 82)
            x2 = cx + int(math.cos(rad) * 94)
            y2 = cy + int(math.sin(rad) * 94)
            draw.line([x1, y1, x2, y2], fill=tinta, width=4)
        ang_min = -math.pi / 2 + progreso * math.pi * 2
        mx = cx + int(math.cos(ang_min) * 74)
        my = cy + int(math.sin(ang_min) * 74)
        draw.line([cx, cy, mx, my], fill=acento, width=6)
        draw.line([cx, cy, cx + 45, cy - 15], fill=tinta, width=7)
        draw.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=tinta)

    elif diagrama == "diana":
        radios = [(105, col["tarjeta"]), (75, acento_2), (45, col["tarjeta"]), (20, acento)]
        for r, fill_c in radios:
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill_c, outline=tinta, width=4)
        # Flecha entrando al centro
        offset = int((1.0 - min(1.0, progreso * 1.4)) * 130)
        fx, fy = cx + offset, cy - offset
        draw.line([fx, fy, fx + 95, fy - 95], fill=tinta, width=6)
        draw.polygon([(fx, fy), (fx + 22, fy - 6), (fx + 6, fy - 22)], fill=acento)

    elif diagrama == "ruta":
        hitos = [(cx - 140, cy + 65), (cx - 45, cy - 25), (cx + 45, cy + 25), (cx + 140, cy - 65)]
        dibujar_polilinea_progresiva(draw, hitos, progreso, tinta, 6)
        for i, (hx, hy) in enumerate(hitos):
            activo = (i / (len(hitos) - 1)) <= progreso + 0.05
            fill_c = acento if activo else col["tarjeta"]
            draw.ellipse([hx - 20, hy - 20, hx + 20, hy + 20], fill=fill_c, outline=tinta, width=4)

    else:  # bombilla
        draw.ellipse([cx - 68, cy - 95, cx + 68, cy + 35], fill=acento if progreso > 0.35 else col["tarjeta"], outline=tinta, width=6)
        draw.rectangle([cx - 32, cy + 32, cx + 32, cy + 68], fill=suave, outline=tinta, width=5)
        draw.rectangle([cx - 24, cy + 68, cx + 24, cy + 86], fill=tinta)
        if progreso > 0.35:
            for ang_deg in (-140, -90, -40, 0, 180):
                rad = math.radians(ang_deg)
                x1 = cx + int(math.cos(rad) * 85)
                y1 = (cy - 30) + int(math.sin(rad) * 85)
                x2 = cx + int(math.cos(rad) * 112)
                y2 = (cy - 30) + int(math.sin(rad) * 112)
                draw.line([x1, y1, x2, y2], fill=acento, width=6)

def dibujar_subtitulos_documental(draw, w, h, texto_sub, col):
    font = cargar_fuente(38, negrita=True)
    palabras = texto_sub.split()
    lineas, actual = [], ""
    for p in palabras:
        prueba = (actual + " " + p).strip()
        if draw.textlength(prueba, font=font) <= w - 120:
            actual = prueba
        else:
            lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)

    base_y = int(h * 0.63)
    for i, linea in enumerate(lineas):
        tw = draw.textlength(linea, font=font)
        tx = (w - tw) / 2
        ty = base_y + i * 56
        # Caja limpia estilo documental (tipo Vox / Opuscar)
        pad_x, pad_y = 18, 8
        draw.rectangle(
            [tx - pad_x, ty - pad_y, tx + tw + pad_x, ty + 42 + pad_y],
            fill=col["sub_bg"]
        )
        color_txt = (255, 224, 66) if i == len(lineas) - 1 else (255, 255, 255)
        draw.text((tx, ty), linea, font=font, fill=color_txt)

def dibujar_escena_pizarra(w, h, idx_esc, total_esc, titulo_tema, escena, frame_idx, total_frames, paleta):
    col = obtener_colores_estilo(paleta)
    img = Image.new("RGB", (w, h), col["fondo"])
    draw = ImageDraw.Draw(img)

    # Cuadrícula sutil de pizarra técnica
    for gx in range(0, w, 45):
        draw.line([gx, 0, gx, h], fill=col["grid"], width=1)
    for gy in range(0, h, 45):
        draw.line([0, gy, w, gy], fill=col["grid"], width=1)

    # Encabezado minimalista tipo capítulo de documental
    font_small = cargar_fuente(22, negrita=True)
    font_tag = cargar_fuente(30, negrita=True)

    cabecera = f"CAPÍTULO {idx_esc + 1:02d} / {total_esc:02d}"
    draw.text((64, 95), cabecera, font=font_small, fill=col["acento"])
    titulo_corto = (titulo_tema[:34] + "...") if len(titulo_tema) > 34 else titulo_tema
    draw.text((64, 126), titulo_corto.upper(), font=font_small, fill=col["tinta_suave"])

    # Barra de progreso superior del capítulo
    progreso_esc = min(1.0, frame_idx / max(1, total_frames * 0.72))
    draw.rectangle([64, 162, w - 64, 168], fill=col["grid"])
    draw.rectangle([64, 162, 64 + int((w - 128) * min(1.0, frame_idx / max(1, total_frames))), 168], fill=col["acento"])

    # Tarjeta central de pizarra con sombra dura editorial
    card_x1, card_y1, card_x2, card_y2 = 64, 210, w - 64, 710
    draw.rectangle([card_x1 + 12, card_y1 + 12, card_x2 + 12, card_y2 + 12], fill=col["sombra"])
    draw.rectangle([card_x1, card_y1, card_x2, card_y2], fill=col["tarjeta"], outline=col["tinta"], width=5)

    # Etiqueta clave arriba dentro de la tarjeta
    etiqueta = escena.get("etiqueta", "CLAVE").upper()
    et_w = draw.textlength(etiqueta, font=font_tag)
    et_x = (w - et_w) / 2
    draw.rectangle([et_x - 20, card_y1 + 26, et_x + et_w + 20, card_y1 + 74], fill=col["acento"])
    draw.text((et_x, card_y1 + 33), etiqueta, font=font_tag, fill=(255, 255, 255))

    # Diagrama dibujado progresivamente en el centro de la tarjeta
    dibujar_diagrama_pizarra(
        draw,
        w // 2,
        (card_y1 + card_y2) // 2 + 30,
        escena.get("diagrama", "bombilla"),
        progreso_esc,
        col
    )

    # Subtítulos en la zona segura inferior
    dibujar_subtitulos_documental(draw, w, h, escena["texto"], col)
    return img

def construir_video(tema):
    trabajo = f"/tmp/short_{int(time.time())}_{random.randint(100,999)}"
    os.makedirs(trabajo, exist_ok=True)
    guion = generar_guion_ia(tema)
    escenas = guion["escenas"]
    paleta = guion.get("paleta", "pizarra_crema")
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
            img = dibujar_escena_pizarra(
                w, h, idx, len(escenas), titulo_tema, esc, f_i, total_frames, paleta
            )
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

    return video_final, titulo_tema, guion.get("descripcion", tema)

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
            "description": descripcion + "\n\n#Shorts #Documental #Curiosidades #Historia",
            "tags": ["Shorts", "documental", "curiosidades", "historia", "psicologia"],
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
        enviar_mensaje(chat_id, f"Generando documental corto sobre: {tema}...")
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
    return "Bot de Shorts Documental IA activo.", 200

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
