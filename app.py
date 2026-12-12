import os
import json
import asyncio
import urllib.parse
import subprocess
import threading
import time
import requests
import edge_tts
from PIL import Image, ImageDraw
from flask import Flask, request, jsonify

app = Flask(__name__)

BOT_TOKEN = "9103296553:AAH8ZMBJbT-3_EMSBLKle9vWFNaeo8TmMlE"
VOZ = "es-MX-JorgeNeural"

async def crear_audio(texto, ruta_mp3):
    communicate = edge_tts.Communicate(texto, VOZ, rate="+5%")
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
        f"Crea un guion estilo storytime viral y atrapante de 65 segundos (al menos 170 palabras) para TikTok sobre: '{tema}'. "
        "Responde SOLO en JSON valido sin texto extra: "
        '{"escenas": [{"narracion": "oracion larga y atrapante en espanol de unas 18 palabras", "emocion": "sorpresa"}]} '
        "Usa exactamente 10 escenas. En emocion usa solo: sorpresa, feliz, panico, explicar, saludo."
    )
    url_texto = "https://text.pollinations.ai/" + urllib.parse.quote(prompt_sistema)
    emociones_def = ["sorpresa", "feliz", "explicar", "panico", "explicar", "sorpresa", "feliz", "panico", "explicar", "saludo"]
    for _ in range(2):
        try:
            resp_txt = requests.get(url_texto, timeout=35).text.strip()
            ini_obj = resp_txt.find("{")
            fin_obj = resp_txt.rfind("}") + 1
            if ini_obj != -1 and fin_obj > ini_obj:
                data = json.loads(resp_txt[ini_obj:fin_obj])
                lista = data.get("escenas") or next((v for v in data.values() if isinstance(v, list)), [])
                escenas_limpias = []
                for idx, item in enumerate(lista[:10]):
                    if isinstance(item, dict):
                        narr = item.get("narracion") or item.get("narration") or item.get("text")
                        emo = item.get("emocion") or emociones_def[idx % 10]
                        if narr:
                            escenas_limpias.append({"narracion": str(narr), "emocion": str(emo).lower()})
                if len(escenas_limpias) >= 8:
                    return escenas_limpias
        except Exception:
            time.sleep(1)

    return [
        {"narracion": f"Esto es lo que absolutamente nadie te explica sobre {tema}, y hoy vas a descubrir la verdad completa.", "emocion": "sorpresa"},
        {"narracion": "Al principio todo parece completamente normal y piensas que tienes cada detalle bajo control en tu vida diaria.", "emocion": "feliz"},
        {"narracion": "Sin embargo, cuando prestas atencion a las pequeñas señales ocultas, te das cuenta de que algo no cuadra.", "emocion": "explicar"},
        {"narracion": "De un segundo a otro la situacion cambia por completo y empiezas a notar consecuencias que nadie esperaba.", "emocion": "panico"},
        {"narracion": "Los expertos llevan años analizando este fenomeno y descubrieron un patron que se repite una y otra vez.", "emocion": "explicar"},
        {"narracion": "Lo mas impresionante es que nuestro cerebro reacciona de forma automatica sin que siquiera nos demos cuenta.", "emocion": "sorpresa"},
        {"narracion": "Por eso tantas personas caen en el mismo error todos los dias pensando que estan haciendo lo correcto.", "emocion": "feliz"},
        {"narracion": "Cuando entiendes como funciona este mecanismo por dentro, tu forma de ver las cosas cambia para siempre.", "emocion": "panico"},
        {"narracion": "Ahora ya tienes la informacion clave que la mayoria ignora y puedes aplicarla a tu favor desde hoy.", "emocion": "explicar"},
        {"narracion": "Guarda este video antes de que se pierda y comenta abajo si alguna vez te paso algo parecido.", "emocion": "saludo"}
    ]

def dibujar_frame_stickman(ruta_destino, idx, emocion, frame_num):
    w, h = 580, 1030
    paletas = [
        ((232, 241, 245), (168, 198, 214), (110, 145, 165)),
        ((255, 243, 224), (235, 200, 155), (185, 140, 95)),
        ((235, 232, 248), (175, 165, 215), (115, 105, 160)),
        ((228, 245, 236), (155, 205, 180), (95, 150, 125)),
        ((245, 236, 232), (210, 175, 165), (155, 115, 105)),
    ]
    c_pared, c_suelo, c_detalle = paletas[idx % len(paletas)]
    img = Image.new("RGB", (w, h), c_pared)
    d = ImageDraw.Draw(img)

    # Fondo 2D tipo habitacion ilustrada
    d.rectangle([0, 690, w, h], fill=c_suelo)
    d.line([0, 690, w, 690], fill=(40, 40, 40), width=5)

    # Ventana en la pared
    d.rectangle([60, 180, 230, 390], fill=(180, 225, 250), outline=(45, 45, 45), width=6)
    d.line([145, 180, 145, 390], fill=(45, 45, 45), width=5)
    d.line([60, 285, 230, 285], fill=(45, 45, 45), width=5)

    # Mueble lateral
    d.rectangle([360, 560, 530, 690], fill=c_detalle, outline=(40, 40, 40), width=5)
    d.rectangle([385, 485, 445, 560], fill=(245, 245, 245), outline=(40, 40, 40), width=4)

    # Rebote vertical del personaje entre frame 0 y frame 1
    rebote = -10 if frame_num == 1 else 0
    cx, cy = 285, 520 + rebote

    # Sombra bajo el personaje
    sombra_pad = 68 if frame_num == 1 else 78
    d.ellipse([cx - sombra_pad, 765, cx + sombra_pad, 795], fill=(120, 120, 120))

    # Piernas del Stickman
    d.line([cx - 20, cy + 120, cx - 35, 775], fill=(20, 20, 20), width=9)
    d.line([cx + 20, cy + 120, cx + 35, 775], fill=(20, 20, 20), width=9)
    d.line([cx - 35, 775, cx - 60, 775], fill=(20, 20, 20), width=9)
    d.line([cx + 35, 775, cx + 60, 775], fill=(20, 20, 20), width=9)

    # Torso con camiseta rayada
    d.rounded_rectangle([cx - 38, cy - 10, cx + 38, cy + 125], radius=22, fill=(255, 255, 255), outline=(20, 20, 20), width=7)
    for y_raya in [cy + 25, cy + 60, cy + 95]:
        d.line([cx - 34, y_raya, cx + 34, y_raya], fill=(220, 60, 60), width=10)

    # Brazos animados segun emocion y frame
    delta_brazo = -28 if frame_num == 1 else 15
    if "panico" in emocion or "sorpresa" in emocion:
        d.line([cx - 38, cy + 20, cx - 105, cy - 55 + delta_brazo], fill=(20, 20, 20), width=9)
        d.line([cx + 38, cy + 20, cx + 105, cy - 55 - delta_brazo], fill=(20, 20, 20), width=9)
    elif "explicar" in emocion:
        d.line([cx - 38, cy + 25, cx - 75, cy + 85], fill=(20, 20, 20), width=9)
        d.line([cx + 38, cy + 20, cx + 130, cy - 30 + delta_brazo], fill=(20, 20, 20), width=9)
    elif "saludo" in emocion:
        d.line([cx - 38, cy + 25, cx - 70, cy + 90], fill=(20, 20, 20), width=9)
        d.line([cx + 38, cy + 15, cx + 115 + delta_brazo, cy - 85], fill=(20, 20, 20), width=9)
    else:
        d.line([cx - 38, cy + 25, cx - 88, cy + 75 + delta_brazo], fill=(20, 20, 20), width=9)
        d.line([cx + 38, cy + 25, cx + 88, cy + 75 - delta_brazo], fill=(20, 20, 20), width=9)

    # Cabeza redonda blanca grande
    r_cab = 78
    hx, hy = cx, cy - 92
    d.ellipse([hx - r_cab, hy - r_cab, hx + r_cab, hy + r_cab], fill=(255, 255, 255), outline=(20, 20, 20), width=8)

    # Gorra roja
    d.pieslice([hx - r_cab + 2, hy - r_cab - 2, hx + r_cab - 2, hy + 10], start=185, end=355, fill=(220, 55, 55), outline=(20, 20, 20), width=6)

    # Ojos y boca hablando (alterna boca abierta/cerrada entre frames)
    if "panico" in emocion:
        d.ellipse([hx - 35, hy - 18, hx - 11, hy + 8], fill=(255, 255, 255), outline=(20, 20, 20), width=4)
        d.ellipse([hx + 11, hy - 18, hx + 35, hy + 8], fill=(255, 255, 255), outline=(20, 20, 20), width=4)
        d.ellipse([hx - 25, hy - 8, hx - 19, hy - 2], fill=(20, 20, 20))
        d.ellipse([hx + 21, hy - 8, hx + 27, hy - 2], fill=(20, 20, 20))
    elif "sorpresa" in emocion:
        d.ellipse([hx - 30, hy - 14, hx - 14, hy + 2], fill=(20, 20, 20))
        d.ellipse([hx + 14, hy - 14, hx + 30, hy + 2], fill=(20, 20, 20))
    else:
        d.arc([hx - 34, hy - 16, hx - 10, hy + 4], start=180, end=360, fill=(20, 20, 20), width=5)
        d.arc([hx + 10, hy - 16, hx + 34, hy + 4], start=180, end=360, fill=(20, 20, 20), width=5)

    # Boca animada hablando
    if frame_num == 1:
        d.ellipse([hx - 18, hy + 18, hx + 18, hy + 48], fill=(210, 70, 70), outline=(20, 20, 20), width=5)
    else:
        d.arc([hx - 24, hy + 14, hx + 24, hy + 42], start=0, end=180, fill=(20, 20, 20), width=5)

    img.save(ruta_destino, "JPEG", quality=90)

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
            f0 = f"{work_dir}/img_{i}_0.jpg"
            f1 = f"{work_dir}/img_{i}_1.jpg"
            dibujar_frame_stickman(f0, i, esc["emocion"], 0)
            dibujar_frame_stickman(f1, i, esc["emocion"], 1)

            clip_path = f"{work_dir}/clip_{i}.mp4"
            # Alterna los 2 frames a 4 fps para animar boca, brazos y rebote con paneo
            filtro_anim = (
                "fps=16,crop=540:960:x='20+18*sin(t*1.8)':y='35+15*cos(t*1.4)'"
            )
            subprocess.run([
                "ffmpeg", "-y", "-stream_loop", "-1", "-framerate", "4",
                "-i", f"{work_dir}/img_{i}_%d.jpg",
                "-vf", filtro_anim,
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
                data={"chat_id": chat_id, "caption": f"Storytime animado listo (1 min): {tema}"},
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
