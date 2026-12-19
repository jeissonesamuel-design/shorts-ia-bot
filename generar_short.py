import os
import re
import sys
import json
import time
import math
import wave
import shutil
import struct
import random
import asyncio
import subprocess
import requests
import edge_tts
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from render_html import envolver_html_escena, grabar_escena_html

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

ESQUEMA_MOTION_HTML = {
    "type": "OBJECT",
    "properties": {
        "titulo": {"type": "STRING"},
        "descripcion": {"type": "STRING"},
        "escenas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "etiqueta_tiempo": {"type": "STRING"},
                    "texto": {"type": "STRING"},
                    "html_escena": {"type": "STRING"},
                    "sfx": {"type": "STRING"}
                },
                "required": ["etiqueta_tiempo", "texto", "html_escena", "sfx"]
            }
        }
    },
    "required": ["titulo", "descripcion", "escenas"]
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


def llamar_gemini(prompt, schema=None, usar_busqueda=False, timeout=90):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY no configurada en GitHub Secrets.")

    modelos = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]
    ultimo_error = None

    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
        gen_cfg = {"temperature": 0.75, "maxOutputTokens": 24576}
        if schema:
            gen_cfg["responseMimeType"] = "application/json"
            gen_cfg["responseSchema"] = schema

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg
        }
        if usar_busqueda:
            payload["tools"] = [{"google_search": {}}]

        try:
            r = requests.post(url, json=payload, timeout=timeout)
            if r.status_code == 200:
                candidatos = r.json().get("candidates", [])
                if candidatos:
                    partes = candidatos[0].get("content", {}).get("parts", [])
                    texto = "".join(p.get("text", "") for p in partes).strip()
                    if texto:
                        return texto
            ultimo_error = f"HTTP {r.status_code} ({modelo}): {r.text[:220]}"
        except Exception as e:
            ultimo_error = f"{modelo}: {e}"

    raise RuntimeError(f"Fallo Gemini: {ultimo_error}")


def investigar_estetica_tema(tema):
    prompt = (
        f"Describe brevemente la identidad visual real de '{tema}': paleta de 4 colores HEX "
        f"exactos, atmósfera, y qué elementos gráficos, datos, íconos o escenarios vectoriales "
        f"deben aparecer en un video estilo motion graphics profesional."
    )
    try:
        return llamar_gemini(prompt, schema=None, usar_busqueda=True, timeout=45)
    except Exception as e:
        print(f"Aviso investigación web: {e}")
        return f"Usa colores modernos, contraste alto y gráficos vectoriales fieles a: {tema}"


def generar_tema_viral():
    cat = random.choice(CATEGORIAS_VIRALES)
    prompt = (
        f"Inventa UN solo tema narrativo viral y visual para un YouTube Short "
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


def generar_guion_motion(tema, guia_visual):
    sfxs_validos = ["whoosh", "impact", "sparkle"]

    prompt = (
        f"Eres un diseñador senior de motion graphics (estilo The Infographics Show / "
        f"videos virales de TikTok con UI animada, tarjetas, gráficos y vectores SVG limpios).\n"
        f"Crea un Short viral de ~52 segundos (140 a 160 palabras en total) sobre: '{tema}'.\n"
        f"GUÍA VISUAL:\n{guia_visual}\n\n"
        f"Divide la historia en exactamente 9 escenas secuenciales.\n\n"
        f"REGLAS ESTRICTAS PARA CADA ESCENA:\n"
        f"1. 'texto': 15 a 18 palabras, 100% EN ESPAÑOL (cero anglicismos innecesarios).\n"
        f"2. 'etiqueta_tiempo': 1 a 3 palabras en español (ej. 'EL INICIO', 'DATO CLAVE', 'DÍA 15').\n"
        f"3. 'sfx': elige uno de {sfxs_validos}.\n"
        f"4. 'html_escena': Código HTML + <style> + <svg> COMPLETO e independiente para llenar "
        f"un lienzo vertical de 1080x1920.\n"
        f"   - NO uses imágenes externas (<img src=...>) ni fuentes externas (@import).\n"
        f"   - Diseña SIEMPRE con fondos degradados ricos, tarjetas estilo glass/flat, gráficos "
        f"vectoriales <svg>, barras de progreso, íconos, contadores o escenas ilustradas en SVG "
        f"directamente relacionadas con la frase exacta de esa escena.\n"
        f"   - Deja libres la zona superior (0px a 250px) para la etiqueta y la inferior "
        f"(1500px a 1920px) para los subtítulos.\n"
        f"   - Incluye animaciones CSS suaves (@keyframes fadeUp, float, pulse, slideIn, draw) "
        f"con 'animation-fill-mode: forwards' para que la pantalla SIEMPRE tenga movimiento "
        f"desde el segundo 0 hasta el final.\n"
        f"   - NO repitas la misma estructura visual en todas las escenas: varía entre "
        f"tarjetas de datos, comparaciones, líneas de tiempo, escenas SVG ilustradas y diagramas."
    )

    data = None
    ultimo_err = None
    for intento in range(3):
        try:
            crudo = llamar_gemini(prompt, schema=ESQUEMA_MOTION_HTML, timeout=110)
            data = json.loads(crudo)
            if len(data.get("escenas", [])) >= 5:
                break
        except Exception as e:
            ultimo_err = e
            print(f"Reintentando guion motion HTML ({intento + 1}/3): {e}")
            time.sleep(2.0)

    if not data or len(data.get("escenas", [])) < 5:
        raise RuntimeError(f"No se pudo generar el guion motion HTML: {ultimo_err}")

    escenas = data.get("escenas", [])[:9]
    for esc in escenas:
        if esc.get("sfx") not in sfxs_validos:
            esc["sfx"] = "whoosh"
    data["escenas"] = escenas
    return data


async def sintetizar_tts(texto, salida_mp3):
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+8%")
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
            if t < 0.28:
                env = math.sin(math.pi * (t / 0.28))
                val += rng.uniform(-1.0, 1.0) * env * 1450
            if tipo_sfx == "impact" and t < 0.45:
                env_imp = math.exp(-t * 8.5)
                freq_imp = 96.0 * math.exp(-t * 4.2) + 34.0
                val += math.sin(2 * math.pi * freq_imp * t) * env_imp * 3800
            elif tipo_sfx == "sparkle" and t < 0.45:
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
            val = int(onda * pulso * 700)
            frames.extend(struct.pack("<h", max(-32767, min(32767, val))))
        wf.writeframes(frames)


def obtener_duracion(ruta_audio):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", ruta_audio
    ]
    res = subprocess.check_output(cmd).decode().strip()
    return max(1.2, float(res))


def renderizar_clip_motion(idx, esc, trabajo):
    mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
    asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
    dur_voz = obtener_duracion(mp3_path)
    dur = dur_voz + 0.28

    sfx_wav = os.path.join(trabajo, f"sfx_{idx}.wav")
    generar_sfx_escena(sfx_wav, dur, tipo_sfx=esc.get("sfx", "whoosh"))

    html_completo = envolver_html_escena(
        html_fragmento=esc.get("html_escena", ""),
        etiqueta=esc.get("etiqueta_tiempo", ""),
        texto_sub=esc.get("texto", ""),
        duracion_seg=dur,
        marca_agua=MARCA_DE_AGUA
    )

    video_mudo = os.path.join(trabajo, f"mudo_{idx}.mp4")
    grabar_escena_html(html_completo, dur, video_mudo, trabajo, idx)

    clip_mp4 = os.path.join(trabajo, f"clip_{idx}.mp4")
    subprocess.run([
        "ffmpeg", "-y",
        "-i", video_mudo,
        "-i", mp3_path,
        "-i", sfx_wav,
        "-filter_complex", "[1:a]apad=pad_dur=0.28[v];[v][2:a]amix=inputs=2:duration=first:dropout_transition=1[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-t", f"{dur:.3f}",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "160k",
        clip_mp4
    ], check=True)
    return clip_mp4


def construir_video_hd(tema):
    trabajo = f"/tmp/short_motion_{int(time.time())}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        print(f"Investigando identidad visual del tema: {tema}...")
        guia_visual = investigar_estetica_tema(tema)
        guion = generar_guion_motion(tema, guia_visual)
        escenas = guion["escenas"][:9]
        titulo_tema = guion.get("titulo", tema)

        clips_escena = []
        for i in range(len(escenas)):
            print(f"Grabando escena HTML/CSS/SVG {i + 1}/{len(escenas)}...")
            clip = renderizar_clip_motion(i, escenas[i], trabajo)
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

        video_final = f"/tmp/final_motion_1080p_{int(time.time())}.mp4"
        if dur_total > 57.5:
            factor = min(1.25, dur_total / 55.5)
            v_pts = 1.0 / factor
            subprocess.run([
                "ffmpeg", "-y", "-i", video_unido, "-i", amb_wav,
                "-filter_complex",
                f"[0:v]setpts={v_pts:.4f}*PTS[vout];[0:a]atempo={factor:.4f}[va];[va][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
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
    print("Iniciando motor Motion Graphics HTML/CSS/SVG con Playwright...")
    chat_id = os.environ.get("INPUT_CHAT_ID", "").strip()
    tema_in = os.environ.get("INPUT_TEMA", "").strip()
    subir_yt = os.environ.get("INPUT_SUBIR_YT", "false").strip().lower() == "true"

    tema_final = tema_in if tema_in else generar_tema_viral()

    video_path = None
    try:
        enviar_mensaje(chat_id, f"🎬 Diseñando escenas Motion Graphics HTML/SVG para:\n«{tema_final}»...")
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
