import os
import json
import asyncio
import urllib.parse
import subprocess
import threading
import time
import requests
import edge_tts
from flask import Flask, request, jsonify

app = Flask(__name__)

BOT_TOKEN = "9103296553:AAH8ZMBJbT-3_EMSBLKle9vWFNaeo8TmMlE"
VOZ = "es-MX-JorgeNeural"

ESTILO_VISUAL = (
    "2d animated storytime youtube style, simple cute white round-head stickman character "
    "with black stick arms and legs, expressive cartoon face, standing in a detailed 2d hand-painted "
    "cartoon background, vibrant colors, clean digital illustration, no text, no watermark"
)

async def crear_audio(texto, ruta_mp3):
    communicate = edge_tts.Communicate(texto, VOZ, rate="+12%")
    await communicate.save(ruta_mp3)

def formato_tiempo_srt(segundos):
    horas = int(segundos // 3600)
    minutos = int((segundos % 3600) // 60)
    segs = int(segundos % 60)
    milis = int((segundos - int(segundos)) * 1000)
    return f"{horas:02d}:{minutos:02d}:{segs:02d},{milis:03d}"

def generar_srt_dinamico(escenas, dur_escena, ruta_srt):
    with open(ruta_srt, "w", encoding="utf-8") as f:
        contador = 1
        for idx, esc in enumerate(escenas):
            inicio_esc = idx * dur_escena
            palabras = esc["narracion"].split()
            bloques = [" ".join(palabras[i:i+2]) for i in range(0, len(palabras), 2)]
            if not bloques:
                continue
            dur_bloque = dur_escena / len(bloques)
            for b_idx, bloque in enumerate(bloques):
                t_ini = formato_tiempo_srt(inicio_esc + b_idx * dur_bloque)
                t_fin = formato_tiempo_srt(inicio_esc + (b_idx + 1) * dur_bloque)
                f.write(f"{contador}\n{t_ini} --> {t_fin}\n{bloque}\n\n")
                contador += 1

def obtener_escenas(tema):
    prompt_sistema = (
        f"Crea un guion estilo storytime viral y gracioso de 25 segundos para TikTok sobre: '{tema}'. "
        "Responde SOLO en JSON valido sin texto extra: "
        '{"escenas": [{"narracion": "frase corta dinamica en espanol", "imagen": "stickman character action and cartoon background description in english"}]} '
        "Exactamente 5 escenas."
    )
    url_texto = "https://text.pollinations.ai/" + urllib.parse.quote(prompt_sistema)
    for _ in range(2):
        try:
            resp_txt = requests.get(url_texto, timeout=30).text.strip()
            ini_obj = resp_txt.find("{")
            fin_obj = resp_txt.rfind("}") + 1
            if ini_obj != -1 and fin_obj > ini_obj:
                data = json.loads(resp_txt[ini_obj:fin_obj])
                lista = data.get("escenas") or next((v for v in data.values() if isinstance(v, list)), [])
                escenas_limpias = []
                for item in lista[:5]:
                    if isinstance(item, dict):
                        narr = item.get("narracion") or item.get("narration") or item.get("text")
                        img = item.get("imagen") or item.get("image") or f"stickman character explaining {tema}"
                        if narr:
                            escenas_limpias.append({"narracion": str(narr), "imagen": str(img)})
                if len(escenas_limpias) >= 3:
                    return escenas_limpias
        except Exception:
            time.sleep(1)

    return [
        {"narracion": f"Esto es lo que nadie te explica sobre {tema}.", "imagen": "stickman character looking shocked in a cozy room"},
        {"narracion": "Todo empieza cuando crees que tienes el control.", "imagen": "stickman character holding a mug smiling happily"},
        {"narracion": "Pero de repente pasa algo completamente inesperado.", "imagen": "stickman character panicking with wide eyes dramatic scene"},
        {"narracion": "Y ahi es cuando entiendes toda la verdad.", "imagen": "stickman character pointing at a glowing board"},
        {"narracion": "Comenta si alguna vez te paso algo asi.", "imagen": "stickman character waving goodbye smiling"}
    ]

def descargar_imagen_segura(prompt_eng, ruta_destino, semilla):
    prompt_completo = urllib.parse.quote(f"{prompt_eng}, {ESTILO_VISUAL}")
    url = f"https://image.pollinations.ai/prompt/{prompt_completo}?width=540&height=960&nologo=true&seed={semilla}&model=flux"
    headers = {"User-Agent": "Mozilla/5.0"}
    for _ in range(2):
        try:
            r = requests.get(url, headers=headers, timeout=30)
            ctype = r.headers.get("Content-Type", "")
            if r.status_code == 200 and "image" in ctype and len(r.content) > 4000:
                with open(ruta_destino, "wb") as f:
                    f.write(r.content)
                return True
        except Exception:
            pass
        time.sleep(1)
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x1e2433:s=540x960:d=1",
        "-frames:v", "1", ruta_destino
    ], check=True)
    return False

def generar_short(chat_id, tema):
    work_dir = f"/tmp/job_{chat_id}_{int(time.time())}"
    os.makedirs(work_dir, exist_ok=True)
    try:
        escenas = obtener_escenas(tema)

        guion_completo = " ".join([e["narracion"] for e in escenas])
        ruta_mp3 = f"{work_dir}/voz.mp3"
        asyncio.run(crear_audio(guion_completo, ruta_mp3))

        probe = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", ruta_mp3
        ]).decode().strip()
        duracion_total = float(probe)
        dur_escena = duracion_total / len(escenas)

        ruta_srt = f"{work_dir}/subs.srt"
        generar_srt_dinamico(escenas, dur_escena, ruta_srt)

        clips = []
        for i, esc in enumerate(escenas):
            img_path = f"{work_dir}/img_{i}.jpg"
            descargar_imagen_segura(esc["imagen"], img_path, i + 100)

            clip_path = f"{work_dir}/clip_{i}.mp4"
            # Paneo rapido sin zoompan para mantener el render en pocos segundos
            filtro_paneo = (
                "scale=580:1030:force_original_aspect_ratio=increase,"
                "crop=540:960:x='20+18*sin(t*1.5)':y='35+15*cos(t*1.2)'"
            )
            subprocess.run([
                "ffmpeg", "-y", "-loop", "1", "-framerate", "15", "-i", img_path,
                "-vf", filtro_paneo,
                "-c:v", "libx264", "-preset", "ultrafast",
                "-threads", "1", "-t", str(dur_escena), "-pix_fmt", "yuv420p", clip_path
            ], check=True)
            clips.append(clip_path)

        lista_txt = f"{work_dir}/lista.txt"
        with open(lista_txt, "w") as f:
            for c in clips:
                f.write(f"file '{c}'\n")

        video_sin_subs = f"{work_dir}/raw.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista_txt,
            "-i", ruta_mp3, "-c:v", "copy", "-c:a", "aac", "-shortest", video_sin_subs
        ], check=True)

        video_final = f"{work_dir}/final.mp4"
        estilo_subs = (
            "FontName=DejaVu Sans,FontSize=23,Bold=1,"
            "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
            "BorderStyle=1,Outline=3,Shadow=1,Alignment=10"
        )
        subprocess.run([
            "ffmpeg", "-y", "-i", video_sin_subs,
            "-vf", f"subtitles={ruta_srt}:force_style='{estilo_subs}'",
            "-c:v", "libx264", "-preset", "ultrafast", "-threads", "1",
            "-c:a", "copy", video_final
        ], check=True)

        with open(video_final, "rb") as f:
            requests.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendVideo",
                data={"chat_id": chat_id, "caption": f"Storytime animado listo: {tema}"},
                files={"video": f},
                timeout=120
            )
    except Exception as e:
        requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            data={"chat_id": chat_id, "text": f"Error generando el Short: {str(e)[:200]}"}
        )

@app.route("/", methods=["GET"])
def home():
    return "Generador de Shorts Virales activo", 200

@app.route("/short", methods=["POST"])
def short():
    data = request.json or {}
    chat_id = data.get("chat_id")
    tema = data.get("tema")
    if not chat_id or not tema:
        return jsonify({"ok": False}), 400
    threading.Thread(target=generar_short, args=(chat_id, tema)).start()
    return jsonify({"ok": True}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=7860)
