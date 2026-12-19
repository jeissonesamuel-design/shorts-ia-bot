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

ESQUEMA_GUION_BASE = {
    "type": "OBJECT",
    "properties": {
        "titulo": {"type": "STRING"},
        "descripcion": {"type": "STRING"},
        "personaje_guia": {"type": "STRING"},
        "escenas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "etiqueta_tiempo": {"type": "STRING"},
                    "texto": {"type": "STRING"},
                    "descripcion_visual": {"type": "STRING"},
                    "sfx": {"type": "STRING"}
                },
                "required": ["etiqueta_tiempo", "texto", "descripcion_visual", "sfx"]
            }
        }
    },
    "required": ["titulo", "descripcion", "personaje_guia", "escenas"]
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
        gen_cfg = {"temperature": 0.72, "maxOutputTokens": 16384}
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
        f"exactos, atmósfera, y qué elementos gráficos, escenarios y objetos vectoriales "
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


def generar_guion_base(tema, guia_visual):
    sfxs_validos = ["whoosh", "impact", "sparkle"]

    prompt = (
        f"Eres un guionista y director de arte para videos virales de motion graphics 2D "
        f"(estilo The Infographics Show / TikTok de divulgación con personaje protagonista).\n"
        f"Crea un Short viral de ~52 segundos (140 a 160 palabras en total) sobre: '{tema}'.\n"
        f"GUÍA VISUAL:\n{guia_visual}\n\n"
        f"Divide la historia en exactamente 9 escenas secuenciales.\n\n"
        f"REGLAS ESTRICTAS:\n"
        f"1. 'personaje_guia': Define brevemente la apariencia fija del protagonista para que "
        f"sea idéntico en las 9 escenas (ej. cabello castaño corto, piel clara, camiseta azul #3B82F6, "
        f"pantalón oscuro #1E293B).\n"
        f"2. 'texto': 15 a 18 palabras por escena, 100% EN ESPAÑOL (sin anglicismos innecesarios).\n"
        f"3. 'etiqueta_tiempo': 1 a 3 palabras en español (ej. 'EL INICIO', 'DATO CLAVE', 'PASO UNO').\n"
        f"4. 'sfx': elige uno de {sfxs_validos}.\n"
        f"5. 'descripcion_visual': Describe en 2 frases concretas la acción física del protagonista "
        f"y los elementos del fondo/UI que deben dibujarse en esa escena (ej. el protagonista acostado "
        f"en la cama mirando un celular brillante, con un reloj digital marcando 02:30 AM en la pared y "
        f"una tarjeta lateral con barra de melatonina bajando)."
    )

    data = None
    ultimo_err = None
    for intento in range(3):
        try:
            crudo = llamar_gemini(prompt, schema=ESQUEMA_GUION_BASE, timeout=90)
            data = json.loads(crudo)
            if len(data.get("escenas", [])) >= 5:
                break
        except Exception as e:
            ultimo_err = e
            print(f"Reintentando guion base ({intento + 1}/3): {e}")
            time.sleep(2.0)

    if not data or len(data.get("escenas", [])) < 5:
        raise RuntimeError(f"No se pudo generar el guion base: {ultimo_err}")

    escenas = data.get("escenas", [])[:9]
    for esc in escenas:
        if esc.get("sfx") not in sfxs_validos:
            esc["sfx"] = "whoosh"
    data["escenas"] = escenas
    return data


def generar_html_escena_individual(tema, guia_visual, personaje_guia, esc, idx, total):
    prompt = (
        f"Eres un ilustrador y desarrollador senior de motion graphics en HTML + CSS + SVG.\n"
        f"Diseña el fragmento HTML + <style> + <svg width=\"1080\" height=\"1920\" viewBox=\"0 0 1080 1920\"> "
        f"ÚNICAMENTE para la escena {idx + 1} de {total} de un Short viral sobre: '{tema}'.\n\n"
        f"DATOS DE LA ESCENA:\n"
        f"- Narración: {esc.get('texto', '')}\n"
        f"- Acción visual obligatoria: {esc.get('descripcion_visual', '')}\n"
        f"- Protagonista fijo (mantenlo consistente): {personaje_guia}\n"
        f"- Paleta y estética: {guia_visual}\n\n"
        f"REGLAS DE DISEÑO ESTRICTAS (OBLIGATORIAS):\n"
        f"1. Responde ÚNICAMENTE con el código HTML/CSS/SVG limpio (sin explicaciones ni markdown).\n"
        f"2. El contenedor raíz y el <svg> principal DEBEN ocupar el 100% del lienzo sin márgenes ni recuadros pequeños: "
        f"width=\"1080\" height=\"1920\" viewBox=\"0 0 1080 1920\" style=\"position:absolute;top:0;left:0;width:1080px;height:1920px;display:block;\".\n"
        f"3. PROHIBIDO dibujar la etiqueta de etapa, títulos principales arriba, pastillas amarillas o encabezados en la parte superior. "
        f"El sistema YA superpone automáticamente la etiqueta de etapa arriba.\n"
        f"4. ZONAS SEGURAS OBLIGATORIAS:\n"
        f"   - De 0px a 280px arriba: déjalo COMPLETAMENTE LIBRE de texto, tarjetas o cabeza del personaje.\n"
        f"   - De 1500px a 1920px abajo: déjalo libre para los subtítulos.\n"
        f"   - Todo el contenido principal (personaje, escenario, tarjetas UI de datos) debe estar entre y=300 y y=1450, y x=60 a x=1020.\n"
        f"5. PERSONAJE ANATÓMICAMENTE UNIDO:\n"
        f"   - Agrupa SIEMPRE al protagonista completo dentro de un ÚNICO <g id=\"personaje\">.\n"
        f"   - Cabeza, cuello, torso, hombros, brazos, manos, piernas y zapatos DEBEN estar conectados y solaparse ligeramente en las articulaciones para que jamás queden piezas flotando.\n"
        f"   - Aplica las animaciones CSS de movimiento (como float o bounce) ÚNICAMENTE al <g id=\"personaje\"> completo, NUNCA a la cabeza, brazo o zapato por separado.\n"
        f"6. PROHIBIDO usar figuras minimalistas vacías: dibuja un escenario vector 2D rico (pared, ventana, muebles, objetos temáticos, luces, sombras) y tarjetas UI limpias de apoyo si aplica.\n"
        f"7. Agrega animaciones CSS suaves (@keyframes float, pulse, glow, slideIn) sin cortar ningún elemento por los bordes.\n"
        f"8. NO uses <img> externos ni @import ni JavaScript."
    )

    for intento in range(3):
        try:
            html = llamar_gemini(prompt, schema=None, timeout=90)
            html = html.strip()
            html = re.sub(r"^```(?:html)?\s*", "", html, flags=re.IGNORECASE)
            html = re.sub(r"\s*```$", "", html)
            if "<svg" in html.lower() or "<div" in html.lower():
                return html.strip()
        except Exception as e:
            print(f"Reintentando HTML escena {idx + 1} ({intento + 1}/3): {e}")
            time.sleep(2.0)

    return (
        "<div style='width:1080px;height:1920px;background:linear-gradient(180deg,#0f172a,#1e293b);"
        "display:flex;align-items:center;justify-content:center;color:#fff;font-size:48px;font-weight:800;'>"
        f"{esc.get('etiqueta_tiempo', 'ESCENA')}</div>"
    )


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


def renderizar_clip_motion(idx, esc, html_escena, trabajo):
    mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
    asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
    dur_voz = obtener_duracion(mp3_path)
    dur = dur_voz + 0.28

    sfx_wav = os.path.join(trabajo, f"sfx_{idx}.wav")
    generar_sfx_escena(sfx_wav, dur, tipo_sfx=esc.get("sfx", "whoosh"))

    html_completo = envolver_html_escena(
        html_fragmento=html_escena,
        etiqueta=esc.get("etiqueta_tiempo", ""),
        texto_sub=esc.get("texto", ""),
        dur_voz_seg=dur_voz,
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
        guion = generar_guion_base(tema, guia_visual)
        escenas = guion["escenas"][:9]
        titulo_tema = guion.get("titulo", tema)
        personaje_guia = guion.get("personaje_guia", "Joven estilo vector 2D plano con camiseta azul y pantalón oscuro")

        clips_escena = []
        total = len(escenas)
        for i in range(total):
            print(f"Diseñando SVG detallado para escena {i + 1}/{total}...")
            html_escena = generar_html_escena_individual(
                tema, guia_visual, personaje_guia, escenas[i], i, total
            )
            print(f"Grabando escena HTML/CSS/SVG {i + 1}/{total}...")
            clip = renderizar_clip_motion(i, escenas[i], html_escena, trabajo)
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
    print("Iniciando motor Motion Graphics HTML/CSS/SVG en 2 fases...")
    chat_id = os.environ.get("INPUT_CHAT_ID", "").strip()
    tema_in = os.environ.get("INPUT_TEMA", "").strip()
    subir_yt = os.environ.get("INPUT_SUBIR_YT", "false").strip().lower() == "true"

    tema_final = tema_in if tema_in else generar_tema_viral()

    video_path = None
    try:
        enviar_mensaje(chat_id, f"🎬 Diseñando guion y escenas SVG detalladas para:\n«{tema_final}»...")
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
