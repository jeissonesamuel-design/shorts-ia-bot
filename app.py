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

async def crear_audio(texto, ruta_mp3):
    communicate = edge_tts.Communicate(texto, VOZ, rate="+8%")
    await communicate.save(ruta_mp3)

def formato_tiempo_srt(segundos):
    horas = int(segundos // 3600)
    minutos = int((segundos % 3600) // 60)
    segs = int(segundos % 60)
    milis = int((segundos - int(segundos)) * 1000)
    return f"{horas:02d}:{minutos:02d}:{segs:02d},{milis:03d}"

def obtener_escenas(tema):
    prompt_sistema = (
        f"Crea un guion viral de 30 segundos para TikTok sobre: '{tema}'. "
        "Responde SOLO en JSON valido sin texto extra con este formato: "
        '{"escenas": [{"narracion": "frase corta en espanol", "imagen": "cinematic visual prompt in english"}]} '
        "Exactamente 5 escenas."
    )
    url_texto = "https://text.pollinations.ai/" + urllib.parse.quote(prompt_sistema)
    for _ in range(2):
        try:
            resp_txt = requests.get(url_texto, timeout=45).text.strip()
            ini_obj = resp_txt.find("{")
            fin_obj = resp_txt.rfind("}") + 1
            ini_arr = resp_txt.find("[")
            fin_arr = resp_txt.rfind("]") + 1

            lista = []
            if ini_obj != -1 and fin_obj > ini_obj:
                data = json.loads(resp_txt[ini_obj:fin_obj])
                for clave in ["escenas", "scenes", "guion", "script", "items"]:
                    if clave in data and isinstance(data[clave], list):
                        lista = data[clave]
                        break
                if not lista:
                    for v in data.values():
                        if isinstance(v, list):
                            lista = v
                            break
            elif ini_arr != -1 and fin_arr > ini_arr:
                lista = json.loads(resp_txt[ini_arr:fin_arr])

            escenas_limpias = []
            for item in lista[:5]:
                if isinstance(item, dict):
                    narr = item.get("narracion") or item.get("narration") or item.get("texto") or item.get("text")
                    img = item.get("imagen") or item.get("image") or item.get("prompt") or f"cinematic dark scene about {tema}"
                    if narr:
                        escenas_limpias.append({"narracion": str(narr), "imagen": str(img)})
            if len(escenas_limpias) >= 3:
                return escenas_limpias
        except Exception:
            time.sleep(1)

    return [
        {"narracion": f"Lo que nadie te cuenta sobre {tema}.", "imagen": f"cinematic mysterious dark background about {tema}"},
        {"narracion": "El primer dato te dejara pensando toda la noche.", "imagen": "dramatic cosmic glowing nebula ultra detailed"},
        {"narracion": "Los expertos descubrieron algo que cambia todo lo que sabias.", "imagen": "futuristic scientific discovery dark aesthetic"},
        {"narracion": "Y lo mas impactante ocurre cuando miras los detalles ocultos.", "imagen": "mysterious close up dramatic shadows cinematic"},
        {"narracion": "Guarda este video y comenta si ya lo sabias.", "imagen": "epic cinematic finale glowing light dark background"}
    ]

def descargar_imagen_segura(prompt_eng, ruta_destino, semilla):
    prompt_cod = urllib.parse.quote(prompt_eng + ", vertical 9:16, cinematic lighting, no text")
    url = f"https://image.pollinations.ai/prompt/{prompt_cod}?width=720&height=1280&nologo=true&seed={semilla}&model=flux"
    headers = {"User-Agent": "Mozilla/5.0"}
    for _ in range(3):
        try:
            r = requests.get(url, headers=headers, timeout=45)
            ctype = r.headers.get("Content-Type", "")
            if r.status_code == 200 and "image" in ctype and len(r.content) > 5000:
                with open(ruta_destino, "wb") as f:
                    f.write(r.content)
                return True
        except Exception:
            pass
        time.sleep(2)
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x10141f:s=720x1280:d=1",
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
        with open(ruta_srt, "w", encoding="utf-8") as f:
            for idx, esc in enumerate(escenas):
                t_ini = formato_tiempo_srt(idx * dur_escena)
                t_fin = formato_tiempo_srt((idx + 1) * dur_escena)
                f.write(f"{idx+1}\n{t_ini} --> {t_fin}\n{esc['narracion']}\n\n")

        clips = []
        for i, esc in enumerate(escenas):
            img_path = f"{work_dir}/img_{i}.jpg"
            descargar_imagen_segura(esc["imagen"], img_path, i + 40)

            clip_path = f"{work_dir}/clip_{i}.mp4"
            frames = max(int(dur_escena * 25), 25)
            filtro_zoom = (
                "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,"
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
            "-i", ruta_mp3, "-c:v", "libx264", "-preset", "ultrafast",
            "-c:a", "aac", "-shortest", video_sin_subs
        ], check=True)

        video_final = f"{work_dir}/final.mp4"
        estilo_subs = "FontName=DejaVu Sans,FontSize=16,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Alignment=2,MarginV=60"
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
