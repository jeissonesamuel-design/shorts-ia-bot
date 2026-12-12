import os
import json
import math
import asyncio
import urllib.parse
import subprocess
import threading
import time
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont
from flask import Flask, request, jsonify

app = Flask(__name__)

BOT_TOKEN = "9103296553:AAH8ZMBJbT-3_EMSBLKle9vWFNaeo8TmMlE"
VOZ = "es-MX-JorgeNeural"

async def crear_audio(texto, ruta_mp3):
    communicate = edge_tts.Communicate(texto, VOZ, rate="+6%")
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
            bloques = [" ".join(palabras[i:i+3]) for i in range(0, len(palabras), 3)]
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
        f"Crea un guion estilo storytime explicativo de 60 segundos (unas 165 palabras) para TikTok sobre: '{tema}'. "
        "Responde SOLO en JSON valido sin texto extra: "
        '{"escenas": [{"narracion": "frase dinamica de unas 17 palabras", "emocion": "cansado", "etiqueta": "2 palabras clave"}]} '
        "Usa exactamente 10 escenas. En emocion usa solo: cansado, sorpresa, enojado, explicar, feliz. "
        "En etiqueta pon 1 o 2 palabras cortas que resuman la escena (ej: 'Paso 1', 'Error fatal', 'Truco clave')."
    )
    url_texto = "https://text.pollinations.ai/" + urllib.parse.quote(prompt_sistema)
    emociones_def = ["cansado", "explicar", "sorpresa", "enojado", "explicar", "sorpresa", "cansado", "feliz", "explicar", "feliz"]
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
                        etiq = item.get("etiqueta") or f"Dato #{idx+1}"
                        if narr:
                            escenas_limpias.append({
                                "narracion": str(narr),
                                "emocion": str(emo).lower(),
                                "etiqueta": str(etiq)[:18]
                            })
                if len(escenas_limpias) >= 8:
                    return escenas_limpias
        except Exception:
            time.sleep(1)

    return [
        {"narracion": f"Esto es lo que absolutamente nadie te explica sobre {tema}, y hoy vas a descubrir la verdad completa.", "emocion": "cansado", "etiqueta": "El problema"},
        {"narracion": "Al principio todo parece completamente normal y piensas que tienes cada detalle bajo control en tu rutina.", "emocion": "explicar", "etiqueta": "Todo normal"},
        {"narracion": "Sin embargo, cuando prestas atencion a las pequeñas señales ocultas, te das cuenta de que algo falla.", "emocion": "sorpresa", "etiqueta": "Alerta"},
        {"narracion": "De un segundo a otro la situacion se sale de control y empiezan a pasar cosas que nadie esperaba.", "emocion": "enojado", "etiqueta": "¡Error grave!"},
        {"narracion": "Los expertos llevan años analizando este fenomeno y descubrieron un patron que se repite una y otra vez.", "emocion": "explicar", "etiqueta": "El secreto"},
        {"narracion": "Lo mas impresionante es que nuestro cerebro reacciona de forma automatica sin que siquiera nos demos cuenta.", "emocion": "sorpresa", "etiqueta": "Sin darte cuenta"},
        {"narracion": "Por eso tantas personas caen en el mismo error todos los dias pensando que hacen lo correcto.", "emocion": "cansado", "etiqueta": "Error comun"},
        {"narracion": "Cuando entiendes como funciona este mecanismo por dentro, tu forma de resolverlo cambia para siempre.", "emocion": "feliz", "etiqueta": "¡Solucionado!"},
        {"narracion": "Ahora ya tienes la informacion clave que la mayoria ignora y puedes aplicarla a tu favor desde hoy.", "emocion": "explicar", "etiqueta": "Paso clave"},
        {"narracion": "Guarda este video antes de que se pierda y comenta abajo si alguna vez te paso algo parecido.", "emocion": "feliz", "etiqueta": "Comenta abajo"}
    ]

def cargar_fuente(tam):
    rutas = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    ]
    for r in rutas:
        if os.path.exists(r):
            return ImageFont.truetype(r, tam)
    return ImageFont.load_default()

def dibujar_escena_skillpedia(ruta_destino, idx, emocion, etiqueta, frame_num):
    w, h = 580, 1030
    # Paletas minimalistas suaves iguales al estilo @skillpedia.es
    fondos = [
        ((216, 222, 238), (195, 203, 224)),
        ((218, 232, 214), (194, 214, 189)),
        ((236, 226, 212), (218, 204, 186)),
        ((222, 228, 238), (198, 208, 224)),
    ]
    c_top, c_bot = fondos[idx % len(fondos)]
    img = Image.new("RGB", (w, h), c_top)
    d = ImageDraw.Draw(img)

    # Degradado vertical suave
    for y in range(0, h, 4):
        t = y / h
        r = int(c_top[0] * (1 - t) + c_bot[0] * t)
        g = int(c_top[1] * (1 - t) + c_bot[1] * t)
        b = int(c_top[2] * (1 - t) + c_bot[2] * t)
        d.rectangle([0, y, w, y + 4], fill=(r, g, b))

    f_titulo = cargar_fuente(20)
    f_badge = cargar_fuente(22)
    f_chat = cargar_fuente(19)

    # --- 1. VENTANA FLOTANTE SUPERIOR (estilo navegador/app) ---
    wx, wy, ww, wh = 55, 235, 325, 195
    d.rounded_rectangle([wx, wy, wx + ww, wy + wh], radius=14, fill=(252, 252, 250), outline=(45, 45, 45), width=4)
    d.line([wx, wy + 34, wx + ww, wy + 34], fill=(45, 45, 45), width=3)
    # 3 puntitos de ventana
    d.ellipse([wx + 14, wy + 12, wx + 24, wy + 22], fill=(235, 95, 85))
    d.ellipse([wx + 30, wy + 12, wx + 40, wy + 22], fill=(245, 190, 65))
    d.ellipse([wx + 46, wy + 12, wx + 56, wy + 22], fill=(95, 200, 105))
    d.text((wx + 70, wy + 7), "IA Assistant", fill=(60, 60, 60), font=f_titulo)

    # Burbuja de accion dentro de la ventana
    color_pill = (225, 75, 65) if "enojado" in emocion else (55, 125, 235)
    d.rounded_rectangle([wx + 125, wy + 52, wx + ww - 16, wy + 92], radius=14, fill=color_pill)
    d.text((wx + 138, wy + 61), etiqueta, fill=(255, 255, 255), font=f_chat)

    # Mascotita cuadrada naranja dentro de la ventana (estilo Claude)
    mx, my = wx + 55, wy + 125 + (-4 if frame_num == 1 else 0)
    d.rounded_rectangle([mx - 28, my - 24, mx + 28, my + 24], radius=8, fill=(224, 122, 95), outline=(40, 40, 40), width=3)
    # Patitas
    for px in [-18, -6, 6, 18]:
        d.line([mx + px, my + 24, mx + px, my + 34], fill=(40, 40, 40), width=3)
    # Brazos mascotita
    brazo_m = -14 if frame_num == 1 else 6
    d.line([mx - 28, my, mx - 42, my + brazo_m], fill=(40, 40, 40), width=3)
    d.line([mx + 28, my, mx + 42, my - brazo_m], fill=(40, 40, 40), width=3)
    # Ojos mascotita
    d.rectangle([mx - 14, my - 8, mx - 6, my + 2], fill=(35, 35, 35))
    d.rectangle([mx + 6, my - 8, mx + 14, my + 2], fill=(35, 35, 35))

    # --- 2. CONTADOR / BADGE NEGRO ARRIBA A LA DERECHA ---
    bx, by = 400, 235
    d.rounded_rectangle([bx, by, bx + 130, by + 48], radius=12, fill=(25, 25, 28))
    d.ellipse([bx + 14, by + 13, bx + 34, by + 33], fill=(245, 200, 75))
    d.text((bx + 44, by + 12), f"0{idx+1}:00", fill=(255, 255, 255), font=f_badge)

    # Icono carpeta amarilla
    fx, fy = 425, 315
    d.rounded_rectangle([fx, fy + 8, fx + 78, fy + 56], radius=6, fill=(242, 192, 65), outline=(45, 45, 45), width=3)
    d.rounded_rectangle([fx, fy, fx + 34, fy + 16], radius=4, fill=(242, 192, 65), outline=(45, 45, 45), width=3)
    d.text((fx + 14, fy + 22), "datos", fill=(35, 35, 35), font=f_chat)

    # --- 3. LINEA DE SUELO ONDULADA MINIMALISTA ---
    suelo_y = 655
    puntos_suelo = []
    for x in range(40, w - 40, 8):
        onda = math.sin(x * 0.08 + frame_num) * 3
        puntos_suelo.append((x, suelo_y + onda))
    d.line(puntos_suelo, fill=(145, 150, 160), width=4)

    # --- 4. PERSONAJE HUMANO EN ESCRITORIO (IZQUIERDA) ---
    px, py = 175, 535 + (-3 if frame_num == 1 else 0)
    # Silla respaldo
    d.rounded_rectangle([px - 44, py - 45, px + 44, py + 35], radius=12, fill=(85, 92, 105), outline=(35, 35, 35), width=4)
    # Torso sueter azul
    d.rounded_rectangle([px - 42, py - 5, px + 42, py + 45], radius=16, fill=(75, 110, 155), outline=(35, 35, 35), width=4)

    # Cabeza
    hx, hy = px, py - 42
    d.ellipse([hx - 34, hy - 34, hx + 34, hy + 34], fill=(242, 194, 155), outline=(35, 35, 35), width=4)
    # Cabello castaño
    d.pieslice([hx - 36, hy - 40, hx + 36, hy + 5], start=180, end=360, fill=(92, 56, 36), outline=(35, 35, 35), width=4)

    # Expresiones del personaje
    if "enojado" in emocion:
        d.line([hx - 20, hy - 12, hx - 6, hy - 6], fill=(35, 35, 35), width=4)
        d.line([hx + 20, hy - 12, hx + 6, hy - 6], fill=(35, 35, 35), width=4)
        d.ellipse([hx - 14, hy + 6, hx + 14, hy + 24], fill=(195, 65, 65), outline=(35, 35, 35), width=3)
        # Manos en la cabeza
        d.line([px - 42, py + 5, hx - 38, hy - 15], fill=(75, 110, 155), width=9)
        d.line([px + 42, py + 5, hx + 38, hy - 15], fill=(75, 110, 155), width=9)
    elif "sorpresa" in emocion:
        d.ellipse([hx - 16, hy - 10, hx - 8, hy - 2], fill=(35, 35, 35))
        d.ellipse([hx + 8, hy - 10, hx + 16, hy - 2], fill=(35, 35, 35))
        d.ellipse([hx - 10, hy + 8, hx + 10, hy + 24], fill=(195, 65, 65), outline=(35, 35, 35), width=3)
    elif "cansado" in emocion:
        d.line([hx - 18, hy - 6, hx - 6, hy - 6], fill=(35, 35, 35), width=4)
        d.line([hx + 6, hy - 6, hx + 18, hy - 6], fill=(35, 35, 35), width=4)
        d.line([hx - 10, hy + 14, hx + 10, hy + 14], fill=(35, 35, 35), width=4)
    else:
        d.arc([hx - 18, hy - 12, hx - 6, hy - 2], start=180, end=360, fill=(35, 35, 35), width=4)
        d.arc([hx + 6, hy - 12, hx + 18, hy - 2], start=180, end=360, fill=(35, 35, 35), width=4)
        if frame_num == 1:
            d.ellipse([hx - 10, hy + 8, hx + 10, hy + 22], fill=(195, 65, 65), outline=(35, 35, 35), width=3)
        else:
            d.arc([hx - 14, hy + 6, hx + 14, hy + 20], start=0, end=180, fill=(35, 35, 35), width=4)

    # Escritorio marron
    d.rectangle([75, 575, 285, 655], fill=(166, 112, 72), outline=(35, 35, 35), width=4)
    # Laptop plateada sobre el escritorio
    d.rounded_rectangle([125, 535, 225, 575], radius=6, fill=(215, 220, 228), outline=(35, 35, 35), width=4)
    # Taza de cafe
    d.rectangle([240, 550, 262, 575], fill=(250, 250, 250), outline=(35, 35, 35), width=3)

    # --- 5. PERRO COMPAÑERO CON LENTES OSCUROS (DERECHA) ---
    dx, dy = 415, 555 + (-6 if frame_num == 1 else 0)
    # Patitas
    d.line([dx - 12, dy + 45, dx - 12, 655], fill=(35, 35, 35), width=5)
    d.line([dx + 12, dy + 45, dx + 12, 655], fill=(35, 35, 35), width=5)
    # Cuerpo perro marron
    d.rounded_rectangle([dx - 22, dy - 10, dx + 22, dy + 50], radius=14, fill=(196, 128, 68), outline=(35, 35, 35), width=4)
    # Bolso cruzado
    d.line([dx - 18, dy - 5, dx + 18, dy + 35], fill=(40, 40, 40), width=5)
    # Brazo animado del perro
    gesto_perro = -32 if frame_num == 1 else 12
    d.line([dx - 22, dy + 5, dx - 52, dy + gesto_perro], fill=(196, 128, 68), width=8)
    # Cabeza y orejas
    d.polygon([(dx - 20, dy - 42), (dx - 12, dy - 75), (dx - 2, dy - 42)], fill=(196, 128, 68), outline=(35, 35, 35))
    d.polygon([(dx + 2, dy - 42), (dx + 12, dy - 75), (dx + 20, dy - 42)], fill=(196, 128, 68), outline=(35, 35, 35))
    d.rounded_rectangle([dx - 24, dy - 48, dx + 24, dy - 8], radius=14, fill=(196, 128, 68), outline=(35, 35, 35), width=4)
    # Lentes oscuros
    d.rectangle([dx - 20, dy - 36, dx - 3, dy - 22], fill=(25, 25, 28))
    d.rectangle([dx + 3, dy - 36, dx + 20, dy - 22], fill=(25, 25, 28))
    d.line([dx - 3, dy - 32, dx + 3, dy - 32], fill=(25, 25, 28), width=3)

    img.save(ruta_destino, "JPEG", quality=92)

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
            dibujar_escena_skillpedia(f0, i, esc["emocion"], esc["etiqueta"], 0)
            dibujar_escena_skillpedia(f1, i, esc["emocion"], esc["etiqueta"], 1)

            clip_path = f"{work_dir}/clip_{i}.mp4"
            filtro_anim = (
                "fps=16,crop=540:960:x='20+10*sin(t*1.5)':y='35+8*cos(t*1.2)'"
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
        # Subtitulos abajo limpios estilo @skillpedia.es (letra negra nitida debajo de la linea del suelo)
        estilo_subs = (
            "FontName=DejaVu Sans,FontSize=21,Bold=1,"
            "PrimaryColour=&H001E1E1E,OutlineColour=&H00FFFFFF,"
            "BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=235"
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
                data={"chat_id": chat_id, "caption": f"Short animado listo (1 min): {tema}"},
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
