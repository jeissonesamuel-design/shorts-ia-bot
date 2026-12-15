import os
import re
import io
import sys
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
from concurrent.futures import ThreadPoolExecutor
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter, ImageOps
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MARCA_DE_AGUA = os.environ.get("WATERMARK_TEXT", "").strip()

CATEGORIAS_VIRALES = [
    "historias reales sorprendentes de países, eventos históricos y personajes únicos",
    "relatos épicos, fábulas filosóficas e historias antiguas con giros inesperados",
    "psicología práctica, comportamiento humano y experimentos sociales reales",
    "misterios científicos, escalas del universo y paradojas explicadas visualmente",
    "casos de dinero, negocios, inventos locos y decisiones que cambiaron el mundo",
    "supervivencia extrema, hazañas humanas y momentos límite de la historia"
]

ESQUEMA_GUION = {
    "type": "OBJECT",
    "properties": {
        "titulo": {"type": "STRING"},
        "descripcion": {"type": "STRING"},
        "personaje_fijo": {"type": "STRING"},
        "escenas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "texto": {"type": "STRING"},
                    "prompt_imagen": {"type": "STRING"},
                    "movimiento": {"type": "STRING"},
                    "efecto": {"type": "STRING"},
                    "sfx": {"type": "STRING"}
                },
                "required": ["texto", "prompt_imagen", "movimiento", "efecto", "sfx"]
            }
        }
    },
    "required": ["titulo", "descripcion", "personaje_fijo", "escenas"]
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


def llamar_gemini(prompt, schema=None, timeout=60):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY no configurada en GitHub Secrets.")

    modelos = ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-3.8-flash"]
    ultimo_error = None

    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
        gen_cfg = {"temperature": 0.85, "maxOutputTokens": 8192}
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


def generar_guion_y_prompts(tema, estilo="low_poly"):
    movimientos_validos = ["zoom_punch", "zoom_in", "zoom_out", "pan_izq", "pan_der"]
    efectos_validos = ["ninguno", "chispas_fuego", "nieve_ceniza", "burbujas_energia", "brillos_magia", "dinero_volando"]

    es_clay = (estilo == "clay")
    guia_visual = (
        "3D claymation stop-motion style, handcrafted Play-Doh plasticine texture, warm studio lighting"
        if es_clay else
        "3D low-poly geometric art style, crisp polygons, dramatic lighting"
    )

    prompt = (
        f"Eres guionista de YouTube Shorts narrativos (storytelling cinematográfico).\n"
        f"Escribe una historia atrapante con inicio, nudo, giro inesperado y desenlace en ~50 segundos "
        f"(entre 135 y 155 palabras en total) sobre: '{tema}'.\n"
        f"Divide la historia en exactamente 9 escenas secuenciales (15 a 17 palabras cada una).\n"
        f"REGLAS DE HISTORIA:\n"
        f"- Escena 1: Gancho inmediato en medio de la acción o descubrimiento imposible. Movimiento: 'zoom_punch'.\n"
        f"- Escenas 2 a 4: Exploración del mundo y aparición de un problema o peligro real.\n"
        f"- Escenas 5 a 7: Tensión máxima y giro inesperado.\n"
        f"- Escenas 8 y 9: Resolución y frase final que conecta en bucle con el inicio de la Escena 1.\n"
        f"- personaje_fijo: Describe al protagonista en máximo 10 palabras en inglés (ej: 'cute orange cat astronaut in white spacesuit').\n"
        f"- prompt_imagen: Describe en inglés (máximo 14 palabras) la acción y escenario de esa escena concreta, sin texto.\n"
        f"- movimiento: Uno de {movimientos_validos}.\n"
        f"- efecto: Uno de {efectos_validos}.\n"
        f"- sfx: 'impact', 'sparkle' o 'whoosh'."
    )

    data = None
    ultimo_err = None
    for intento in range(3):
        try:
            crudo = llamar_gemini(prompt, schema=ESQUEMA_GUION, timeout=60)
            data = json.loads(crudo)
            if len(data.get("escenas", [])) >= 5:
                break
        except Exception as e:
            ultimo_err = e
            print(f"Reintentando guion ({intento + 1}/3): {e}")
            time.sleep(1)

    if not data or len(data.get("escenas", [])) < 5:
        raise RuntimeError(f"No se pudo generar el guion tras 3 intentos: {ultimo_err}")

    escenas = data.get("escenas", [])[:9]
    personaje_fijo = data.get("personaje_fijo", "stylized character")
    for idx, esc in enumerate(escenas):
        if esc.get("movimiento") not in movimientos_validos:
            esc["movimiento"] = "zoom_punch" if idx == 0 else "zoom_in"
        if idx == 0:
            esc["movimiento"] = "zoom_punch"
        if esc.get("efecto") not in efectos_validos:
            esc["efecto"] = "ninguno"
        esc["prompt_final"] = (
            f"{personaje_fijo}, {esc.get('prompt_imagen', '')}, {guia_visual}, vertical 9:16, no text"
        )

    data["escenas"] = escenas
    return data


def descargar_imagen_ia(idx, prompt_final, ruta_salida, seed_base):
    prompt_cod = urllib.parse.quote(prompt_final)
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_7) AppleWebKit/605.1.15 Version/18.0 Safari/605.1.15",
        "Mozilla/5.0 (X11; Linux x86_64; rv:132.0) Gecko/20100101 Firefox/132.0"
    ]
    modelos_img = ["flux", "turbo", "flux-realism", "turbo"]

    for intento in range(4):
        seed = seed_base + idx + (intento * 137)
        modelo = modelos_img[intento]
        headers = {"User-Agent": user_agents[intento % len(user_agents)]}
        url = (
            f"https://image.pollinations.ai/prompt/{prompt_cod}"
            f"?width=576&height=1024&seed={seed}&model={modelo}&nologo=true"
        )
        try:
            print(f"Descargando imagen escena {idx + 1}/9 (intento {intento + 1}, modelo {modelo})...")
            r = requests.get(url, headers=headers, timeout=55)
            ctype = r.headers.get("Content-Type", "")
            if r.status_code == 200 and "image" in ctype and len(r.content) > 12000:
                img = Image.open(io.BytesIO(r.content)).convert("RGB")
                img = img.resize((1080, 1920), Image.Resampling.LANCZOS)
                img.save(ruta_salida, quality=94)
                print(f"Imagen escena {idx + 1} guardada OK ({len(r.content)} bytes).")
                return True
            else:
                print(f"Respuesta no válida escena {idx + 1}: HTTP {r.status_code}, tipo={ctype}, bytes={len(r.content)}")
        except Exception as e:
            print(f"Error red imagen escena {idx + 1} ({intento + 1}/4): {e}")
        time.sleep(5.0 + intento * 2.0)

    return False


def dibujar_particulas_hd(draw, w, h, efecto, t_anim):
    if not efecto or efecto == "ninguno":
        return

    if efecto == "chispas_fuego":
        for i in range(28):
            cx = int((i * 43 + math.sin(t_anim * 3.5 + i) * 45) % (w - 30)) + 15
            cy = h - 380 - int((t_anim * 310 + i * 72) % 1350)
            r = 5 + (i % 5)
            col = (255, 210, 60, 210) if i % 2 == 0 else (255, 110, 30, 200)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)

    elif efecto == "nieve_ceniza":
        for i in range(34):
            nx = int((i * 37 + math.sin(t_anim * 1.8 + i) * 40) % (w - 30)) + 15
            ny = int((t_anim * 150 + i * 68) % (h - 360)) + 60
            r = 4 + (i % 4)
            draw.ellipse([nx - r, ny - r, nx + r, ny + r], fill=(245, 248, 255, 190))

    elif efecto == "burbujas_energia":
        for i in range(20):
            bx = int((i * 59 + math.cos(t_anim * 2.2 + i) * 50) % (w - 40)) + 20
            by = h - 380 - int((t_anim * 190 + i * 95) % 1300)
            r = 10 + (i % 8)
            draw.ellipse([bx - r, by - r, bx + r, by + r], outline=(80, 200, 255, 190), width=3)

    elif efecto == "brillos_magia":
        for i in range(24):
            sx = int((i * 51 + 45) % (w - 50)) + 25
            sy = int((i * 89 + 140) % 1350) + 100
            tam = int(7 + 7 * math.sin(t_anim * 6.5 + i))
            if tam > 2:
                draw.ellipse([sx - tam, sy - tam, sx + tam, sy + tam], fill=(255, 250, 210, 215))

    elif efecto == "dinero_volando":
        for i in range(16):
            bx = int((i * 71 + math.sin(t_anim * 2.6 + i) * 60) % (w - 60)) + 30
            by = int((t_anim * 220 + i * 125) % (h - 360)) + 80
            draw.rounded_rectangle([bx - 22, by - 14, bx + 22, by + 14], radius=6, fill=(40, 200, 100, 210), outline=(15, 30, 20), width=3)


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

    font = cargar_fuente(88)
    tw = draw.textlength(palabra, font=font)
    tx = (w - tw) / 2
    ty = 1520

    for dx in range(-7, 8):
        for dy in range(-7, 8):
            if dx * dx + dy * dy <= 52:
                draw.text((tx + dx, ty + dy), palabra, font=font, fill=(10, 12, 16))

    palabra_limpia = re.sub(r"[^\wáéíóúÁÉÍÓÚñÑ]", "", palabra)
    es_clave = (len(palabra_limpia) >= 6) or (idx == len(palabras) - 1)
    color_txt = (255, 208, 40) if es_clave else (255, 255, 255)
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
                val += rng.uniform(-1.0, 1.0) * env * 1400
            if tipo_sfx == "impact" and t < 0.45:
                env_imp = math.exp(-t * 9.0)
                freq_imp = 98.0 * math.exp(-t * 4.2) + 35.0
                val += math.sin(2 * math.pi * freq_imp * t) * env_imp * 3800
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


def renderizar_clip_escena(args):
    idx, esc, img_path, trabajo, fps, w, h = args
    mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
    asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
    dur = obtener_duracion(mp3_path) + 0.30
    total_frames = int(math.ceil(dur * fps))

    sfx_wav = os.path.join(trabajo, f"sfx_{idx}.wav")
    generar_sfx_escena(sfx_wav, dur, tipo_sfx=esc.get("sfx", "whoosh"))

    img_base = Image.open(img_path).convert("RGB")
    max_w, max_h = int(w * 1.16), int(h * 1.16)
    img_grande = img_base.resize((max_w, max_h), Image.Resampling.LANCZOS)

    movimiento = esc.get("movimiento", "zoom_in")
    efecto = esc.get("efecto", "ninguno")

    frames_dir = os.path.join(trabajo, f"frames_{idx}")
    os.makedirs(frames_dir, exist_ok=True)

    for f_i in range(total_frames):
        t_anim = f_i / fps
        progreso = min(1.0, f_i / max(1, int((dur - 0.25) * fps)))

        if movimiento == "zoom_punch":
            golpe = 1.0 - math.pow(1.0 - min(1.0, progreso * 3.8), 3)
            escala = 1.02 + golpe * 0.13
            cx_off = 0
            cy_off = int(golpe * 24)
        elif movimiento == "zoom_in":
            escala = 1.02 + progreso * 0.11
            cx_off = 0
            cy_off = 0
        elif movimiento == "zoom_out":
            escala = 1.13 - progreso * 0.11
            cx_off = 0
            cy_off = 0
        elif movimiento == "pan_izq":
            escala = 1.10
            cx_off = int((0.5 - progreso) * 75)
            cy_off = 0
        else:
            escala = 1.10
            cx_off = int((progreso - 0.5) * 75)
            cy_off = 0

        nw, nh = int(w * escala), int(h * escala)
        recorte_base = img_grande.resize((nw, nh), Image.Resampling.BILINEAR)
        x0 = max(0, min(nw - w, (nw - w) // 2 - cx_off))
        y0 = max(0, min(nh - h, (nh - h) // 2 - cy_off))
        frame = recorte_base.crop((x0, y0, x0 + w, y0 + h))

        if f_i < 3 and movimiento == "zoom_punch":
            frame = frame.filter(ImageFilter.GaussianBlur(radius=(3 - f_i) * 1.4))
            frame = ImageEnhance.Brightness(frame).enhance(1.18 - f_i * 0.05)

        capa_fx = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw_fx = ImageDraw.Draw(capa_fx)
        dibujar_particulas_hd(draw_fx, w, h, efecto, t_anim)
        frame = Image.alpha_composite(frame.convert("RGBA"), capa_fx).convert("RGB")

        draw = ImageDraw.Draw(frame)
        dibujar_marca_agua_hd(draw, w, t_anim)
        dibujar_subtitulo_hd(draw, w, h, esc["texto"], progreso)
        frame.save(os.path.join(frames_dir, f"f_{f_i:05d}.jpg"), quality=88)

    clip_mp4 = os.path.join(trabajo, f"clip_{idx}.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-framerate", str(fps),
        "-i", os.path.join(frames_dir, "f_%05d.jpg"),
        "-i", mp3_path,
        "-i", sfx_wav,
        "-filter_complex", "[1:a]apad=pad_dur=0.30[v];[v][2:a]amix=inputs=2:duration=first:dropout_transition=1[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-t", f"{dur:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", clip_mp4
    ], check=True)
    shutil.rmtree(frames_dir, ignore_errors=True)
    return clip_mp4


def construir_video_hd(tema, estilo="low_poly"):
    trabajo = f"/tmp/short_hd_{int(time.time())}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        guion = generar_guion_y_prompts(tema, estilo=estilo)
        escenas = guion["escenas"][:9]
        titulo_tema = guion.get("titulo", tema)

        seed_base = random.randint(1000, 99999)
        rutas_img = []
        validas = []
        for i, esc in enumerate(escenas):
            ruta_i = os.path.join(trabajo, f"escena_{i}.jpg")
            ok = descargar_imagen_ia(i, esc["prompt_final"], ruta_i, seed_base)
            rutas_img.append(ruta_i if ok else None)
            if ok:
                validas.append(ruta_i)
            time.sleep(5.0)

        if len(validas) < 2:
            raise RuntimeError(f"Pollinations.ai solo entregó {len(validas)}/9 imágenes; intenta de nuevo en 1 minuto.")

        for i in range(len(rutas_img)):
            if rutas_img[i] is None:
                base_src = validas[i % len(validas)]
                ruta_var = os.path.join(trabajo, f"escena_var_{i}.jpg")
                img_v = Image.open(base_src).convert("RGB")
                if i % 2 == 1:
                    img_v = ImageOps.mirror(img_v)
                img_v = ImageEnhance.Color(img_v).enhance(1.12 if i % 3 == 0 else 0.92)
                img_v.save(ruta_var, quality=94)
                rutas_img[i] = ruta_var

        fps = 30
        w, h = 1080, 1920
        tareas_render = [
            (i, escenas[i], rutas_img[i], trabajo, fps, w, h)
            for i in range(len(escenas))
        ]
        with ThreadPoolExecutor(max_workers=2) as pool:
            clips_escena = list(pool.map(renderizar_clip_escena, tareas_render))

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
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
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
    print("Iniciando motor generar_short.py...")
    chat_id = os.environ.get("INPUT_CHAT_ID", "").strip()
    tema_in = os.environ.get("INPUT_TEMA", "").strip()
    estilo_in = os.environ.get("INPUT_ESTILO", "auto").strip().lower()
    subir_yt = os.environ.get("INPUT_SUBIR_YT", "false").strip().lower() == "true"

    if estilo_in not in ("low_poly", "clay"):
        estilo_in = random.choice(["low_poly", "clay"])

    tema_final = tema_in if tema_in else generar_tema_viral()
    etiqueta_estilo = "Plastilina Play-Doh" if estilo_in == "clay" else "Low-Poly 3D"

    video_path = None
    try:
        print(f"Enviando aviso a Telegram (chat_id={chat_id})...")
        enviar_mensaje(chat_id, f"⚙️ Renderizando en 1080p / 30 FPS [{etiqueta_estilo}]:\n«{tema_final}»...")
        video_path, titulo, desc = construir_video_hd(tema_final, estilo=estilo_in)
        if subir_yt:
            link_yt = subir_a_youtube(video_path, titulo, desc)
            enviar_mensaje(chat_id, f"✅ Publicado en YouTube Shorts:\n{link_yt}")
        enviar_video(chat_id, video_path, caption=f"🎬 [{etiqueta_estilo}] {titulo}")
        print("Proceso completado con éxito.")
    except Exception as e:
        print(f"ERROR CRÍTICO: {e}")
        enviar_mensaje(chat_id, f"❌ Error en GitHub Actions: {e}")
        sys.exit(1)
    finally:
        if video_path and os.path.exists(video_path):
            os.remove(video_path)
