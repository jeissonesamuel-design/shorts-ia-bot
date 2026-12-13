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
import urllib.parse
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
    "psicología oscura y trucos mentales comprobados",
    "experimentos científicos o psicológicos impactantes",
    "historias de supervivencia extrema y decisiones imposibles",
    "misterios históricos resueltos que parecen de película",
    "secretos del cerebro humano, dopamina y comportamiento",
    "casos reales de genios, inventores o empresarios que arriesgaron todo"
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
        f"Inventa UN solo tema viral, intrigante y muy visual para un YouTube Short narrado en español "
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

    respaldo = f"La historia real detrás de {cat} que parece inventada"
    HISTORIAL_TEMAS.append(respaldo)
    return respaldo

def generar_guion_ia(tema):
    prompt = (
        f"Crea un guion viral de 50 segundos (MÁXIMO 125 palabras en total entre todas las escenas) en español "
        f"estilo storytelling atrapante siguiendo exactamente esta instrucción o historia: '{tema}'. "
        f"Divide la historia en exactamente 10 escenas secuenciales con gancho fuerte, desarrollo visual y cierre impactante. "
        f"Para CADA escena escribe:\n"
        f"1. 'texto': frase narrada en español (10 a 13 palabras máximo, sin emojis ni hashtags).\n"
        f"2. 'prompt_imagen': descripción visual detallada EN INGLÉS de lo que ocurre exactamente en esa escena "
        f"(personajes, acción, entorno, iluminación dramática, sin texto dentro de la imagen).\n"
        f"Responde SOLO en JSON válido con esta estructura exacta:\n"
        f'{{"titulo": "Título viral max 60 chars", "descripcion": "Descripción corta 2 líneas", '
        f'"escenas": [{{"texto": "...", "prompt_imagen": "..."}}]}}'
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
            return data
    except Exception as e:
        print("Fallback guion:", e)

    return {
        "titulo": tema[:60],
        "descripcion": f"Historia completa sobre {tema}.",
        "escenas": [
            {"texto": f"Lo que estás a punto de ver sobre {tema} parece imposible.", "prompt_imagen": f"Dramatic mysterious scene representing {tema}, cinematic lighting, dark atmosphere"},
            {"texto": "Todo comenzó cuando nadie imaginaba lo que estaba por ocurrir.", "prompt_imagen": "Historical dramatic scene at dawn, fog, cinematic storytelling illustration"},
            {"texto": "Cada decisión tomada en ese momento cambió el rumbo por completo.", "prompt_imagen": "Close up of a determined person making a crucial decision, dramatic shadows"},
            {"texto": "Pronto la situación se salió de control frente a todos.", "prompt_imagen": "Chaotic unexpected event unfolding in front of shocked crowd, cinematic art"},
            {"texto": "Nadie podía creer lo que sus propios ojos estaban presenciando.", "prompt_imagen": "Wide shot of an unbelievable dramatic event, vivid colors, digital painting"},
            {"texto": "Los intentos por frenar lo que pasaba solo empeoraban las cosas.", "prompt_imagen": "Person trying to stop an overwhelming situation, dynamic action scene"},
            {"texto": "En cuestión de minutos la escena se volvió inolvidable para siempre.", "prompt_imagen": "Epic turning point moment with dramatic sky and intense lighting"},
            {"texto": "Lo que parecía un plan perfecto terminó siendo una lección histórica.", "prompt_imagen": "Aftermath of a historic event, moody cinematic lighting, detailed art"},
            {"texto": "Hoy pocos recuerdan este detalle que lo explica absolutamente todo.", "prompt_imagen": "Ancient book and glowing clues on a wooden table, dark moody style"},
            {"texto": "Guarda este video y compártelo con alguien que ame estas historias.", "prompt_imagen": "Iconic symbolic finale scene with golden light breaking through clouds"}
        ]
    }

def descargar_imagen_ia(prompt_en, ruta_salida, semilla):
    estilo = (
        ", dark cinematic digital illustration, semi-realistic graphic novel art style, "
        "dramatic rim lighting, rich colors, highly detailed, vertical composition, no text, no watermarks"
    )
    prompt_completo = urllib.parse.quote((prompt_en + estilo)[:450])
    urls = [
        f"https://image.pollinations.ai/prompt/{prompt_completo}?width=720&height=1280&seed={semilla}&nologo=true&model=flux",
        f"https://image.pollinations.ai/prompt/{prompt_completo}?width=720&height=1280&seed={semilla + 1}&nologo=true"
    ]
    for url in urls:
        try:
            resp = requests.get(url, timeout=45)
            if resp.status_code == 200 and len(resp.content) > 5000:
                with open(ruta_salida, "wb") as f:
                    f.write(resp.content)
                # Verificar que PIL pueda abrirla y redimensionar exacto a 720x1280
                with Image.open(ruta_salida) as im:
                    im = im.convert("RGB").resize((720, 1280), Image.LANCZOS)
                    im.save(ruta_salida, "JPEG", quality=90)
                return True
        except Exception as e:
            print("Reintentando imagen:", e)

    # Respaldo degradado elegante si la API de imagen tarda demasiado
    img = Image.new("RGB", (720, 1280), (18, 22, 34))
    draw = ImageDraw.Draw(img)
    for y in range(0, 1280, 8):
        t = y / 1280
        draw.rectangle([0, y, 720, y + 8], fill=(int(18 + 30 * t), int(22 + 25 * t), int(38 + 45 * t)))
    img.save(ruta_salida, "JPEG", quality=90)
    return False

def estampar_subtitulos_sobre_imagen(ruta_img, texto_sub):
    with Image.open(ruta_img) as im:
        img = im.convert("RGBA")

    w, h = img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Viñeta oscura sutil en la zona de subtítulos para que siempre se lean perfecto
    for y in range(int(h * 0.56), int(h * 0.82)):
        alpha = int(155 * math.sin(((y - h * 0.56) / (h * 0.26)) * math.pi))
        draw.line([0, y, w, y], fill=(0, 0, 0, max(0, alpha)))

    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 42)
    except Exception:
        font = ImageFont.load_default()

    palabras = texto_sub.upper().split()
    lineas, actual = [], ""
    for p in palabras:
        prueba = (actual + " " + p).strip()
        if draw.textlength(prueba, font=font) <= w - 90:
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
        ty = base_y + i * 52
        for dx in (-4, -2, 0, 2, 4):
            for dy in (-4, -2, 0, 2, 4):
                if dx != 0 or dy != 0:
                    draw.text((tx + dx, ty + dy), linea, font=font, fill=(0, 0, 0, 255))
        color_txt = (255, 225, 55, 255) if i == len(lineas) - 1 else (255, 255, 255, 255)
        draw.text((tx, ty), linea, font=font, fill=color_txt)

    final = Image.alpha_composite(img, overlay).convert("RGB")
    final.save(ruta_img, "JPEG", quality=92)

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
            pulso = 0.5 + 0.5 * math.sin(2 * math.pi * 1.3 * t)
            onda = math.sin(2 * math.pi * 55.0 * t) * 0.6 + math.sin(2 * math.pi * 82.4 * t) * 0.4
            val = int(onda * pulso * 900)
            frames.extend(struct.pack("<h", max(-32767, min(32767, val))))
        wf.writeframes(frames)

def obtener_duracion(ruta_audio):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", ruta_audio
    ]
    res = subprocess.check_output(cmd).decode().strip()
    return max(1.2, float(res))

def construir_video(tema):
    trabajo = f"/tmp/short_{int(time.time())}_{random.randint(100,999)}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        guion = generar_guion_ia(tema)
        escenas = guion["escenas"][:10]
        titulo_tema = guion.get("titulo", tema)

        fps = 24
        clips_escena = []
        semilla_base = random.randint(1000, 900000)

        for idx, esc in enumerate(escenas):
            mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
            asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
            dur = obtener_duracion(mp3_path)
            frames_totales = int(math.ceil(dur * fps))

            img_path = os.path.join(trabajo, f"esc_{idx}.jpg")
            descargar_imagen_ia(esc.get("prompt_imagen", tema), img_path, semilla_base + idx * 17)
            estampar_subtitulos_sobre_imagen(img_path, esc["texto"])

            clip_mp4 = os.path.join(trabajo, f"clip_{idx}.mp4")
            # Alternar zoom-in y zoom-out suave con FFmpeg (bajo consumo de RAM)
            if idx % 2 == 0:
                zp = f"zoompan=z='min(zoom+0.0012,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames_totales}:s=720x1280:fps={fps}"
            else:
                zp = f"zoompan=z='if(lte(zoom,1.0),1.12,max(1.001,zoom-0.0012))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames_totales}:s=720x1280:fps={fps}"

            subprocess.run([
                "ffmpeg", "-y", "-loop", "1", "-i", img_path, "-i", mp3_path,
                "-vf", zp,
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

        video_final = f"/tmp/final_{int(time.time())}.mp4"
        # Si pasa de 58s, acelera ligeramente (atempo) para garantizar < 58s en YouTube Shorts
        if dur_total > 58.0:
            factor = min(1.25, dur_total / 56.0)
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
            "description": descripcion + "\n\n#Shorts #Historias #Curiosidades #Datos",
            "tags": ["Shorts", "historias", "curiosidades", "historia", "datos"],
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
        enviar_mensaje(chat_id, f"Creando Short ilustrado sobre: {tema}...")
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
    return "Bot de Shorts IA Ilustrado activo.", 200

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
