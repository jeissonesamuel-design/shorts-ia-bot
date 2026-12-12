import os
import json
import time
import math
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
DEFAULT_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

TEMAS_VIRALES = [
    "la historia real de como un joven dejo los videojuegos y cambio su vida en 30 dias",
    "que pasa exactamente en tu cerebro cuando dejas el celular una semana completa",
    "la regla de los 5 minutos que usan las personas exitosas para vencer la pereza",
    "por que dormir menos de 6 horas destruye tu memoria sin que lo notes",
    "el experimento psicologico del malvavisco que predice quien tendra exito",
    "como ahorrar tus primeros mil dolares ganando poco dinero paso a paso",
    "la historia del hombre que paso un ano sin gastar dinero innecesario",
    "3 habitos nocturnos que te hacen despertar con el doble de energia",
    "por que tu cerebro prefiere distraerse antes que empezar un proyecto importante",
    "el secreto de la disciplina silenciosa que nadie te cuenta cuando empiezas"
]

def enviar_mensaje(chat_id, texto):
    if not chat_id:
        return
    try:
        requests.post(f"{TELEGRAM_API}/sendMessage", json={"chat_id": chat_id, "text": texto}, timeout=15)
    except Exception as e:
        print("Error enviando mensaje:", e)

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
        print("Error enviando video:", e)

def generar_guion_ia(tema):
    prompt = (
        f"Escribe un guion viral de 55 segundos (aproximadamente 165 palabras en total) "
        f"en español estilo storytelling educativo como @nacho.glowup sobre: {tema}. "
        f"Divídelo en exactamente 12 escenas cortas. "
        f"Responde SOLO en formato JSON válido con una lista llamada 'escenas', donde cada objeto tenga: "
        f"'texto' (12 a 15 palabras naturales sin emojis ni hashtags), "
        f"'fondo' (elige uno entre: sala_gamer, dormitorio, escritorio, parque, calle, misterio), "
        f"'objeto' (elige uno entre: consola, caja_consola, mando, reloj, laptop, libros, amigos, dinero, ninguno), "
        f"'emocion' (elige uno entre: neutro, sorprendido, feliz, serio). "
        f"También incluye 'titulo' (máximo 70 caracteres llamativos) y 'descripcion' (2 líneas)."
    )
    try:
        url = f"https://text.pollinations.ai/{requests.utils.quote(prompt)}?json=true"
        r = requests.get(url, timeout=45)
        data = json.loads(r.text)
        if "escenas" in data and len(data["escenas"]) >= 6:
            return data
    except Exception as e:
        print("Fallback guion:", e)

    return {
        "titulo": f"La verdad sobre {tema[:45]}",
        "descripcion": f"Descubre {tema}. Historia completa en menos de 1 minuto.",
        "escenas": [
            {"texto": f"Nadie te cuenta la verdad detrás de {tema}.", "fondo": "misterio", "objeto": "reloj", "emocion": "serio"},
            {"texto": "Todo empieza con una decisión pequeña que parece no importar hoy.", "fondo": "dormitorio", "objeto": "reloj", "emocion": "neutro"},
            {"texto": "La mayoría cae en la trampa de buscar recompensas rápidas cada día.", "fondo": "sala_gamer", "objeto": "mando", "emocion": "serio"},
            {"texto": "Tu cerebro se acostumbra al estímulo fácil y pierde el enfoque.", "fondo": "sala_gamer", "objeto": "consola", "emocion": "sorprendido"},
            {"texto": "Pero cuando decides cambiar tu entorno todo empieza a transformarse.", "fondo": "escritorio", "objeto": "laptop", "emocion": "neutro"},
            {"texto": "Al principio sientes incomodidad porque estás rompiendo viejos hábitos.", "fondo": "dormitorio", "objeto": "libros", "emocion": "serio"},
            {"texto": "Después de la primera semana tu mente recupera claridad y energía.", "fondo": "parque", "objeto": "amigos", "emocion": "feliz"},
            {"texto": "Empiezas a notar oportunidades que antes pasaban frente a ti.", "fondo": "calle", "objeto": "dinero", "emocion": "sorprendido"},
            {"texto": "Cada hora invertida en ti mismo se multiplica con el tiempo.", "fondo": "escritorio", "objeto": "laptop", "emocion": "feliz"},
            {"texto": "No se trata de suerte ni de talento sino de constancia diaria.", "fondo": "escritorio", "objeto": "libros", "emocion": "serio"},
            {"texto": "Quienes entienden esto hoy estarán muy lejos en seis meses.", "fondo": "calle", "objeto": "reloj", "emocion": "feliz"},
            {"texto": "Guarda este video y empieza hoy mismo con tu primer paso.", "fondo": "misterio", "objeto": "ninguno", "emocion": "feliz"}
        ]
    }

async def sintetizar_tts(texto, salida_mp3):
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+6%")
    await communicate.save(salida_mp3)

def obtener_duracion(ruta_audio):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", ruta_audio
    ]
    res = subprocess.check_output(cmd).decode().strip()
    return max(1.2, float(res))

def dibujar_escena(w, h, fondo, objeto, emocion, frame_idx, fps, texto_sub):
    paletas = {
        "sala_gamer": ((18, 22, 42), (38, 46, 84)),
        "dormitorio": ((28, 24, 38), (58, 50, 76)),
        "escritorio": ((22, 34, 46), (44, 68, 90)),
        "parque": ((24, 52, 38), (52, 102, 74)),
        "calle": ((32, 34, 40), (68, 72, 82)),
        "misterio": ((14, 14, 22), (34, 26, 48))
    }
    c1, c2 = paletas.get(fondo, ((20, 25, 40), (45, 55, 85)))
    img = Image.new("RGB", (w, h), c1)
    draw = ImageDraw.Draw(img)

    for y in range(0, h, 8):
        t = y / h
        r = int(c1[0] * (1 - t) + c2[0] * t)
        g = int(c1[1] * (1 - t) + c2[1] * t)
        b = int(c1[2] * (1 - t) + c2[2] * t)
        draw.rectangle([0, y, w, y + 8], fill=(r, g, b))

    # Piso y elementos ambientales
    draw.rectangle([0, int(h * 0.72), w, h], fill=(16, 18, 26))
    draw.line([0, int(h * 0.72), w, int(h * 0.72)], fill=(90, 110, 150), width=4)

    # Objeto temático flotante a la derecha
    flotacion = int(math.sin(frame_idx / (fps * 0.35)) * 10)
    ox, oy = int(w * 0.72), int(h * 0.44) + flotacion
    if objeto != "ninguno":
        draw.rounded_rectangle([ox - 95, oy - 75, ox + 95, oy + 75], radius=24, fill=(255, 255, 255, 30), outline=(140, 190, 255), width=4)
        etiquetas_obj = {
            "consola": "CONSOLA", "caja_consola": "CAJA", "mando": "MANDO",
            "reloj": "TIEMPO", "laptop": "LAPTOP", "libros": "LIBROS",
            "amigos": "EQUIPO", "dinero": "$$$"
        }
        lbl = etiquetas_obj.get(objeto, objeto.upper())
        draw.text((ox - 55, oy - 14), lbl, fill=(240, 248, 255))

    # Personaje minimalista animado (respiración + boca moderada)
    resp = int(math.sin(frame_idx / (fps * 0.4)) * 5)
    cx, cy = int(w * 0.34), int(h * 0.56) + resp

    # Torso
    draw.rounded_rectangle([cx - 85, cy + 75, cx + 85, cy + 260], radius=40, fill=(45, 110, 220), outline=(20, 30, 50), width=5)
    # Cabeza
    draw.ellipse([cx - 75, cy - 85, cx + 75, cy + 65], fill=(245, 210, 180), outline=(30, 25, 25), width=5)
    # Cabello
    draw.pieslice([cx - 78, cy - 92, cx + 78, cy + 10], start=180, end=360, fill=(30, 32, 42))

    # Ojos
    parpadeo = (frame_idx % (fps * 3)) < 3
    if parpadeo:
        draw.line([cx - 42, cy - 18, cx - 16, cy - 18], fill=(20, 20, 20), width=4)
        draw.line([cx + 16, cy - 18, cx + 42, cy - 18], fill=(20, 20, 20), width=4)
    else:
        draw.ellipse([cx - 38, cy - 28, cx - 20, cy - 10], fill=(20, 20, 20))
        draw.ellipse([cx + 20, cy - 28, cx + 38, cy - 10], fill=(20, 20, 20))

    # Cejas según emoción
    if emocion == "serio":
        draw.line([cx - 44, cy - 38, cx - 14, cy - 32], fill=(25, 25, 30), width=5)
        draw.line([cx + 14, cy - 32, cx + 44, cy - 38], fill=(25, 25, 30), width=5)
    elif emocion == "sorprendido":
        draw.arc([cx - 44, cy - 48, cx - 14, cy - 30], 180, 360, fill=(25, 25, 30), width=4)
        draw.arc([cx + 14, cy - 48, cx + 44, cy - 30], 180, 360, fill=(25, 25, 30), width=4)

    # Boca moderada (sin vibración excesiva)
    apertura = abs(math.sin(frame_idx / (fps * 0.14))) * 11
    if apertura > 3:
        draw.ellipse([cx - 18, cy + 20 - int(apertura / 2), cx + 18, cy + 22 + int(apertura)], fill=(150, 45, 55), outline=(30, 20, 20), width=3)
    else:
        draw.line([cx - 18, cy + 24, cx + 18, cy + 24], fill=(30, 20, 20), width=4)

    # Subtítulos limpios en bloque inferior
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
    except Exception:
        font = ImageFont.load_default()

    palabras = texto_sub.split()
    lineas, linea_actual = [], ""
    for p in palabras:
        prueba = (linea_actual + " " + p).strip()
        if len(prueba) <= 26:
            linea_actual = prueba
        else:
            lineas.append(linea_actual)
            linea_actual = p
    if linea_actual:
        lineas.append(linea_actual)

    box_h = max(90, len(lineas) * 44 + 34)
    by1 = int(h * 0.76)
    draw.rounded_rectangle([40, by1, w - 40, by1 + box_h], radius=22, fill=(10, 12, 18), outline=(255, 215, 0), width=4)
    for i, l in enumerate(lineas):
        tw = draw.textlength(l, font=font)
        draw.text(((w - tw) / 2, by1 + 18 + i * 42), l, font=font, fill=(255, 255, 255))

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
            img = dibujar_escena(w, h, esc.get("fondo", "misterio"), esc.get("objeto", "ninguno"), esc.get("emocion", "neutro"), f_i, fps, esc["texto"])
            img.save(os.path.join(frames_dir, f"f_{f_i:05d}.jpg"), quality=85)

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

    video_final = os.path.join(trabajo, "short_final.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista_txt,
        "-c", "copy", video_final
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
            "description": descripcion + "\n\n#Shorts #Historias #Superacion #Curiosidades",
            "tags": ["Shorts", "historias", "motivacion", "curiosidades"],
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
    return "Bot de Shorts activo y funcionando.", 200

@app.route("/auto-short", methods=["GET", "POST"])
def auto_short():
    tema = random.choice(TEMAS_VIRALES)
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
            enviar_mensaje(chat_id, f"Bot listo. Tu Chat ID es: {chat_id}\nUsa /short [tema] para crear un video.")
        elif texto.startswith("/short"):
            tema = texto.replace("/short", "", 1).strip() or random.choice(TEMAS_VIRALES)
            threading.Thread(target=proceso_manual_telegram, args=(chat_id, tema)).start()
        elif texto.startswith("/subir"):
            tema = texto.replace("/subir", "", 1).strip() or random.choice(TEMAS_VIRALES)
            threading.Thread(target=proceso_automatico_youtube, args=(chat_id, tema)).start()

    return jsonify({"ok": True}), 200

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
