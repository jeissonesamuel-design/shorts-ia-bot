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
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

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

ESQUEMA_HISTORIA_VISUAL = {
    "type": "OBJECT",
    "properties": {
        "titulo": {"type": "STRING"},
        "descripcion": {"type": "STRING"},
        "biblia_visual_personajes": {"type": "STRING"},
        "estilo_artistico_global": {"type": "STRING"},
        "escenas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "texto": {"type": "STRING"},
                    "prompt_imagen_en": {"type": "STRING"},
                    "movimiento_camara": {"type": "STRING"},
                    "sfx": {"type": "STRING"}
                },
                "required": ["texto", "prompt_imagen_en", "movimiento_camara", "sfx"]
            }
        }
    },
    "required": ["titulo", "descripcion", "biblia_visual_personajes", "estilo_artistico_global", "escenas"]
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


def llamar_gemini(prompt, schema=None, timeout=75):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY no configurada en GitHub Secrets.")

    modelos = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]
    ultimo_error = None

    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
        gen_cfg = {"temperature": 0.85, "maxOutputTokens": 12288}
        if schema:
            gen_cfg["responseMimeType"] = "application/json"
            gen_cfg["responseSchema"] = schema

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg
        }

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


def generar_guion_visual(tema):
    movimientos_cam = ["zoom_punch", "zoom_in", "zoom_out", "pan_izq", "pan_der", "shake_suspense"]
    sfxs_validos = ["whoosh", "impact", "sparkle"]

    prompt = (
        f"Eres director de cine y arte conceptual para YouTube Shorts virales narrativos.\n"
        f"Crea una historia atrapante con gancho inicial, desarrollo visual intenso, clímax y cierre en bucle (~50 segundos, 135 a 155 palabras en español) sobre: '{tema}'.\n"
        f"Divide la historia en exactamente 9 escenas secuenciales (15 a 17 palabras por escena en 'texto').\n\n"
        f"REGLAS ESTRICTAS PARA CONSISTENCIA VISUAL Y ARTE:\n"
        f"1. 'biblia_visual_personajes' (EN INGLÉS): Describe con precisión el aspecto físico exacto de los protagonistas, criaturas o personajes principales (edad, rasgos faciales, ropa detallada, colores, heridas, accesorios en mano) para mantener coherencia visual absoluta en las 9 escenas.\n"
        f"2. 'estilo_artistico_global' (EN INGLÉS): Define un estilo de ilustración cinematográfica coherente con la atmósfera del tema (por ejemplo: 'dark atmospheric digital concept art illustration, dramatic chiaroscuro lighting, rich textures, highly detailed facial expressions, vertical 9:16 composition, no text, no watermarks').\n"
        f"3. 'prompt_imagen_en' (EN INGLÉS para cada escena): Escribe una descripción visual hiperespecífica de lo que ocurre EN ESA ESCENA EXACTA: entorno detallado, iluminación, ángulo de cámara, postura, objetos en mano y expresiones faciales reales de los personajes (si son pacientes demacrados o monstruosos, descríbelos explícitamente; si son científicos asustados mirando tras un cristal, descríbelos tal cual). NUNCA incluyas texto ni letras dentro de la imagen.\n"
        f"4. 'movimiento_camara': elige uno de {movimientos_cam}. La Escena 1 DEBE ser 'zoom_punch'.\n"
        f"5. 'sfx': elige uno de {sfxs_validos}.\n"
        f"6. La Escena 9 debe conectar narrativamente con el inicio de la Escena 1 para formar un bucle perfecto."
    )

    data = None
    ultimo_err = None
    for intento in range(3):
        try:
            crudo = llamar_gemini(prompt, schema=ESQUEMA_HISTORIA_VISUAL, timeout=75)
            data = json.loads(crudo)
            if len(data.get("escenas", [])) >= 5:
                break
        except Exception as e:
            ultimo_err = e
            print(f"Reintentando guion visual ({intento + 1}/3): {e}")
            time.sleep(1.5)

    if not data or len(data.get("escenas", [])) < 5:
        raise RuntimeError(f"No se pudo generar el guion visual tras 3 intentos: {ultimo_err}")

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


def generar_imagen_escena(prompt_completo, seed, ruta_salida, w=1080, h=1920):
    prompt_limpio = re.sub(r"\s+", " ", prompt_completo).strip()[:900]
    prompt_url = urllib.parse.quote(prompt_limpio)

    # 1. Pollinations.ai (modelos flux / turbo, vertical 768x1344 escalado limpio a 1080x1920)
    modelos_poll = ["flux", "turbo"]
    for modelo in modelos_poll:
        for intento in range(2):
            try:
                url = (
                    f"https://image.pollinations.ai/prompt/{prompt_url}"
                    f"?width=768&height=1344&seed={seed + intento}&model={modelo}&nologo=true&enhance=false"
                )
                r = requests.get(url, timeout=55)
                if r.status_code == 200 and len(r.content) > 12000:
                    img = Image.open(io.BytesIO(r.content)).convert("RGB")
                    if img.size[0] >= 400 and img.size[1] >= 600:
                        img = img.resize((w, h), Image.Resampling.LANCZOS)
                        img.save(ruta_salida, quality=94)
                        return
            except Exception as e:
                print(f"Aviso Pollinations ({modelo}, intento {intento + 1}): {e}")
                time.sleep(1.5)

    # 2. Respaldo Hugging Face Inference API si HF_TOKEN está configurado
    if HF_TOKEN:
        hf_modelos = [
            "black-forest-labs/FLUX.1-schnell",
            "stabilityai/stable-diffusion-xl-base-1.0"
        ]
        headers = {"Authorization": f"Bearer {HF_TOKEN}"}
        for hf_mod in hf_modelos:
            try:
                hf_url = f"https://api-inference.huggingface.co/models/{hf_mod}"
                r = requests.post(hf_url, headers=headers, json={"inputs": prompt_limpio}, timeout=60)
                if r.status_code == 200 and len(r.content) > 12000:
                    img = Image.open(io.BytesIO(r.content)).convert("RGB")
                    img = img.resize((w, h), Image.Resampling.LANCZOS)
                    img.save(ruta_salida, quality=94)
                    return
            except Exception as e:
                print(f"Aviso HuggingFace ({hf_mod}): {e}")

    # 3. Fallback atmosférico degradado de emergencia para nunca abortar el video
    img = Image.new("RGB", (w, h), (16, 20, 30))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        c = int(16 + (y / h) * 32)
        draw.line([(0, y), (w, y)], fill=(c, c + 4, c + 14))
    img.save(ruta_salida, quality=90)


def aplicar_viñeta_cinematografica(img):
    w, h = img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    # Gradiente oscuro sutil abajo para máxima legibilidad de subtítulos y arriba para atmósfera
    for i in range(420):
        alpha = int((1.0 - (i / 420.0)) * 155)
        draw.line([(0, h - 1 - i), (w, h - 1 - i)], fill=(6, 8, 12, alpha))
    for i in range(220):
        alpha = int((1.0 - (i / 220.0)) * 95)
        draw.line([(0, i), (w, i)], fill=(6, 8, 12, alpha))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def renderizar_fotograma_camara(img_base, movimiento, progreso, t_anim, w=1080, h=1920):
    # Preparamos un lienzo con margen extra (1.22x) para mover la cámara sin bordes negros
    margen_base = 1.22
    bw = int(w * margen_base)
    bh = int(h * margen_base)
    lienzo = img_base.resize((bw, bh), Image.Resampling.BILINEAR)

    zoom = 1.0
    offset_x = 0.0
    offset_y = 0.0

    # Curva suave ease-in-out
    ease = progreso * progreso * (3.0 - 2.0 * progreso)

    if movimiento == "zoom_punch":
        if progreso < 0.18:
            p_imp = progreso / 0.18
            zoom = 1.0 + 0.13 * (1.0 - (1.0 - p_imp) ** 3)
        else:
            p_rest = (progreso - 0.18) / 0.82
            zoom = 1.13 + 0.04 * p_rest
    elif movimiento == "zoom_in":
        zoom = 1.0 + 0.15 * ease
    elif movimiento == "zoom_out":
        zoom = 1.16 - 0.15 * ease
    elif movimiento == "pan_izq":
        zoom = 1.08
        offset_x = (0.5 - ease) * (bw * 0.11)
    elif movimiento == "pan_der":
        zoom = 1.08
        offset_x = (ease - 0.5) * (bw * 0.11)
    elif movimiento == "shake_suspense":
        zoom = 1.09 + 0.05 * ease
        offset_x = math.sin(t_anim * 26.0) * 14.0
        offset_y = math.cos(t_anim * 21.0) * 10.0

    crop_w = int(w / zoom * margen_base)
    crop_h = int(h / zoom * margen_base)

    cx = (bw / 2.0) + offset_x
    cy = (bh / 2.0) + offset_y

    x0 = int(max(0, min(bw - crop_w, cx - crop_w / 2.0)))
    y0 = int(max(0, min(bh - crop_h, cy - crop_h / 2.0)))
    x1 = x0 + crop_w
    y1 = y0 + crop_h

    recorte = lienzo.crop((x0, y0, x1, y1)).resize((w, h), Image.Resampling.BILINEAR)
    return recorte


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


def dibujar_subtitulo_hd(draw, w, h, texto_sub, progreso_tiempo):
    palabras = [p for p in texto_sub.split() if p.strip()]
    if not palabras:
        return
    idx = min(len(palabras) - 1, int(progreso_tiempo * len(palabras)))
    palabra = palabras[idx]

    font = cargar_fuente(90)
    tw = draw.textlength(palabra, font=font)
    tx = (w - tw) / 2
    ty = 1545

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
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+6%")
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


def renderizar_clip_escena_visual(idx, esc, biblia_personajes, estilo_global, seed_base, trabajo, fps, w, h):
    mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
    asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
    dur_voz = obtener_duracion(mp3_path)
    dur = dur_voz + 0.28
    total_frames = int(math.ceil(dur * fps))

    sfx_wav = os.path.join(trabajo, f"sfx_{idx}.wav")
    generar_sfx_escena(sfx_wav, dur, tipo_sfx=esc.get("sfx", "whoosh"))

    escena_dir = os.path.join(trabajo, f"escena_vis_{idx}")
    os.makedirs(escena_dir, exist_ok=True)

    img_escena_path = os.path.join(escena_dir, "arte_base.jpg")
    prompt_completo = (
        f"{esc['prompt_imagen_en']}. "
        f"Character consistency guide: {biblia_personajes}. "
        f"Art style: {estilo_global}"
    )
    generar_imagen_escena(prompt_completo, seed_base + idx * 17, img_escena_path, w=w, h=h)

    img_base = Image.open(img_escena_path).convert("RGB")
    img_base = ImageEnhance.Contrast(img_base).enhance(1.08)
    img_base = ImageEnhance.Color(img_base).enhance(1.12)
    img_base = aplicar_viñeta_cinematografica(img_base)

    movimiento = esc.get("movimiento_camara", "zoom_in")
    frames_dir = os.path.join(escena_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    for f_i in range(total_frames):
        t_anim = f_i / fps
        progreso_clip = f_i / max(1, total_frames - 1)
        progreso_voz = min(1.0, f_i / max(1, int(dur_voz * fps)))

        frame = renderizar_fotograma_camara(img_base, movimiento, progreso_clip, t_anim, w=w, h=h)
        draw = ImageDraw.Draw(frame)
        dibujar_marca_agua_hd(draw, w, t_anim)
        dibujar_subtitulo_hd(draw, w, h, esc["texto"], progreso_voz)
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
    trabajo = f"/tmp/short_vis_{int(time.time())}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        guion = generar_guion_visual(tema)
        escenas = guion["escenas"][:9]
        biblia_personajes = guion.get("biblia_visual_personajes", "")
        estilo_global = guion.get(
            "estilo_artistico_global",
            "cinematic dark digital illustration, dramatic lighting, expressive characters, 9:16 vertical, no text"
        )
        titulo_tema = guion.get("titulo", tema)
        seed_base = random.randint(1000, 95000)

        fps = 30
        w, h = 1080, 1920
        clips_escena = []
        for i in range(len(escenas)):
            print(f"Generando y animando escena {i + 1}/{len(escenas)}...")
            clip = renderizar_clip_escena_visual(
                i, escenas[i], biblia_personajes, estilo_global, seed_base, trabajo, fps, w, h
            )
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
    print("Iniciando motor AI Storytelling Cinematográfico Full HD...")
    chat_id = os.environ.get("INPUT_CHAT_ID", "").strip()
    tema_in = os.environ.get("INPUT_TEMA", "").strip()
    subir_yt = os.environ.get("INPUT_SUBIR_YT", "false").strip().lower() == "true"

    tema_final = tema_in if tema_in else generar_tema_viral()

    video_path = None
    try:
        enviar_mensaje(chat_id, f"🎬 Generando ilustraciones cinematográficas por escena (1080p):\n«{tema_final}»...")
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
