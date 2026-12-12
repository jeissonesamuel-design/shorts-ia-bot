import os
import json
import asyncio
import urllib.parse
import subprocess
import threading
import requests
import edge_tts
from flask import Flask, request, jsonify

app = Flask(__name__)

BOT_TOKEN = "9103296553:AAH8ZMBJbT-3_EMSBLKle9vWFNaeo8TmMlE"
VOZ = "es-MX-JorgeNeural"

async def crear_audio_y_subtitulos(texto, ruta_mp3, ruta_srt):
    communicate = edge_tts.Communicate(texto, VOZ, rate="+8%")
    submaker = edge_tts.SubMaker()
    with open(ruta_mp3, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                submaker.feed(chunk)
    with open(ruta_srt, "w", encoding="utf-8") as f:
        f.write(submaker.get_srt())

def generar_short(chat_id, tema):
    work_dir = f"/tmp/job_{chat_id}_{os.getpid()}"
    os.makedirs(work_dir, exist_ok=True)
    try:
        prompt_sistema = (
            f"Crea un guion viral de 35 segundos para TikTok sobre: '{tema}'. "
            "Responde SOLO en JSON valido con este formato exacto sin texto extra: "
            '{"escenas": [{"narracion": "frase corta en espanol", "imagen": "cinematic prompt in english, vertical 9:16, moody lighting"}]} '
            "Usa exactamente 5 escenas con gancho fuerte al inicio."
        )
        url_texto = "https://text.pollinations.ai/" + urllib.parse.quote(prompt_sistema)
        resp_txt = requests.get(url_texto, timeout=45).text
        inicio = resp_txt.find("{")
        fin = resp_txt.rfind("}") + 1
        data = json.loads(resp_txt[inicio:fin])
        escenas = data["escenas"][:5]

        guion_completo = " ".join([e["narracion"] for e in escenas])
        ruta_mp3 = f"{work_dir}/voz.mp3"
        ruta_srt = f"{work_dir}/subs.srt"
        asyncio.run(crear_audio_y_subtitulos(guion_completo, ruta_mp3, ruta_srt))

        probe = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", ruta_mp3
        ]).decode().strip()
        duracion_total = float(probe)
        dur_escena = duracion_total / len(escenas)

        clips = []
        for i, esc in enumerate(escenas):
            img_prompt = urllib.parse.quote(esc["imagen"] + ", vertical, detailed, no text")
            img_url = f"https://image.pollinations.ai/prompt/{img_prompt}?width=720&height=1280&nologo=true&seed={i+10}"
            img_path = f"{work_dir}/img_{i}.jpg"
            with open(img_path, "wb") as f:
                f.write(requests.get(img_url, timeout=60).content)

            clip_path = f"{work_dir}/clip_{i}.mp4"
            frames = int(dur_escena * 25)
            filtro_zoom = (
                "scale=720:1280,"
                f"zoompan=z='min(zoom+0.0012,1.12)':d={frames}:"
                "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=720x1280"
            )
            subprocess.run([
                "ffmpeg", "-y", "-loop", "1", "-i", img_path,
                "-vf", filtro_zoom,
                "-t", str(dur_escena), "-r", "25", "-pix_fmt", "yuv420p", clip_path
            ], check=True)
            clips.append(clip_path)

        lista_txt = f"{work_dir}/lista.txt"
        with open(lista_txt, "w") as f:
            for c in clips:
                f.write(f"file '{c}'\n")

        video_sin_subs = f"{work_dir}/raw.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista_txt,
            "-i", ruta_mp3, "-c:v", "libx264", "-c:a", "aac", "-shortest", video_sin_subs
        ], check=True)

        video_final = f"{work_dir}/final.mp4"
        estilo_subs = "FontName=DejaVu Sans,FontSize=18,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Alignment=10"
        subprocess.run([
            "ffmpeg", "-y", "-i", video_sin_subs,
            "-vf", f"subtitles={ruta_srt}:force_style='{estilo_subs}'",
            "-c:a", "copy", video_final
        ], check=True)

        with open(video_final, "rb") as f:
            requests.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendVideo",
                data={"chat_id": chat_id, "caption": f"Short viral listo sobre: {tema}"},
                files={"video": f},
                timeout=120
            )
    except Exception as e:
        requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            data={"chat_id": chat_id, "text": f"Error generando el Short: {str(e)[:150]}"}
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
