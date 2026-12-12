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
VOZ = "es-CO-GonzaloNeural"

async def crear_audio(texto, ruta_mp3):
    communicate = edge_tts.Communicate(texto, VOZ, rate="+4%", pitch="-3Hz")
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
        f"Crea un guion estilo curiosidad historica o dato viral de 60 segundos (unas 170 palabras) para TikTok sobre: '{tema}'. "
        "Responde SOLO en JSON valido sin texto extra: "
        '{"escenas": [{"narracion": "frase corta y atrapante de unas 12 palabras", "banner": "TITULO EN MAYUSCULAS DE 2 O 3 PALABRAS", "emocion": "sorpresa"}]} '
        "Usa exactamente 15 escenas. En emocion usa solo: sorpresa, golpe, duelo, victoria, duda."
    )
    url_texto = "https://text.pollinations.ai/" + urllib.parse.quote(prompt_sistema)
    emociones_def = [
        "golpe", "sorpresa", "duda", "duelo", "sorpresa",
        "golpe", "victoria", "duelo", "victoria", "sorpresa",
        "golpe", "victoria", "duda", "sorpresa", "victoria"
    ]
    for _ in range(2):
        try:
            resp_txt = requests.get(url_texto, timeout=35).text.strip()
            ini_obj = resp_txt.find("{")
            fin_obj = resp_txt.rfind("}") + 1
            if ini_obj != -1 and fin_obj > ini_obj:
                data = json.loads(resp_txt[ini_obj:fin_obj])
                lista = data.get("escenas") or next((v for v in data.values() if isinstance(v, list)), [])
                escenas_limpias = []
                for idx, item in enumerate(lista[:15]):
                    if isinstance(item, dict):
                        narr = item.get("narracion") or item.get("narration") or item.get("text")
                        ban = item.get("banner") or f"DATO #{idx+1}"
                        emo = item.get("emocion") or emociones_def[idx % 15]
                        if narr:
                            escenas_limpias.append({
                                "narracion": str(narr),
                                "banner": str(ban).upper()[:24],
                                "emocion": str(emo).lower()
                            })
                if len(escenas_limpias) >= 12:
                    return escenas_limpias
        except Exception:
            time.sleep(1)

    return [
        {"narracion": f"¿Sabias lo que realmente ocurrio detras de {tema}?", "banner": "¡NO LO CREERÁS!", "emocion": "sorpresa"},
        {"narracion": "Todo comenzo cuando nadie esperaba un giro tan inesperado.", "banner": "EL INICIO", "emocion": "duda"},
        {"narracion": "En cuestion de segundos la situacion cambio por completo.", "banner": "¡GOLPE CLAVE!", "emocion": "golpe"},
        {"narracion": "Muchos pensaron que todo estaba perdido en ese momento.", "banner": "MOMENTO CRÍTICO", "emocion": "duelo"},
        {"narracion": "Sin embargo, un detalle oculto lo cambio absolutamente todo.", "banner": "EL SECRETO", "emocion": "sorpresa"},
        {"narracion": "Nadie en esa epoca podia creer lo que estaba pasando.", "banner": "¡IMPOSIBLE!", "emocion": "golpe"},
        {"narracion": "Pero espera, que aqui viene la parte mas sorprendente.", "banner": "PERO ESPERA...", "emocion": "duda"},
        {"narracion": "Años despues la historia volvio a repetirse frente a todos.", "banner": "AÑOS DESPUÉS", "emocion": "sorpresa"},
        {"narracion": "Un gesto silencioso dejo a todos completamente sin palabras.", "banner": "SE QUEDÓ QUIETO", "emocion": "duelo"},
        {"narracion": "El simbolo seguia intacto demostrando quien tenia la razon.", "banner": "LA PRUEBA", "emocion": "victoria"},
        {"narracion": "Por eso hoy en dia sigue siendo un recuerdo inolvidable.", "banner": "HISTORIA PURA", "emocion": "victoria"},
        {"narracion": "Cada detalle escondia un mensaje que pocos lograron notar.", "banner": "EL MENSAJE", "emocion": "sorpresa"},
        {"narracion": "Al final el destino puso cada pieza en su lugar.", "banner": "EL FINAL", "emocion": "victoria"},
        {"narracion": "Dime en los comentarios que otra curiosidad quieres ver.", "banner": "¿QUÉ OPINAS?", "emocion": "duda"},
        {"narracion": "Siguenos y comenta quiero para recibir mas historias asi.", "banner": "COMENTA: QUIERO", "emocion": "victoria"}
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

def dibujar_sunburst(d, w, h, c1, c2, angulo_offset):
    cx, cy = w // 2, h // 2
    radio = 900
    num_rayos = 24
    paso = (2 * math.pi) / num_rayos
    for i in range(num_rayos):
        a1 = i * paso + angulo_offset
        a2 = (i + 1) * paso + angulo_offset
        color = c1 if i % 2 == 0 else c2
        p1 = (cx, cy)
        p2 = (cx + int(math.cos(a1) * radio), cy + int(math.sin(a1) * radio))
        p3 = (cx + int(math.cos(a2) * radio), cy + int(math.sin(a2) * radio))
        d.polygon([p1, p2, p3], fill=color)

def dibujar_escena_quecurioso(ruta_destino, idx, banner, emocion, f_idx):
    w, h = 580, 1030
    img = Image.new("RGB", (w, h), (240, 180, 50))
    d = ImageDraw.Draw(img)

    tipo_fondo = idx % 4
    rotacion = f_idx * 0.04

    if tipo_fondo == 0:
        dibujar_sunburst(d, w, h, (248, 192, 52), (235, 138, 38), rotacion)
    elif tipo_fondo == 1:
        d.rectangle([0, 0, w, h], fill=(125, 192, 245))
        d.ellipse([430, 90, 520, 160], fill=(255, 255, 255))
        d.polygon([(30, 380), (290, 230), (550, 380)], fill=(242, 224, 192), outline=(45, 45, 45))
        d.ellipse([265, 295, 315, 345], fill=(242, 192, 55), outline=(45, 45, 45), width=4)
        d.rectangle([30, 380, 550, 740], fill=(246, 232, 206), outline=(45, 45, 45), width=4)
        for col_x in range(65, 500, 75):
            d.rounded_rectangle([col_x, 420, col_x + 42, 510], radius=18, fill=(135, 185, 235), outline=(45, 45, 45), width=4)
            d.rounded_rectangle([col_x, 540, col_x + 42, 630], radius=18, fill=(135, 185, 235), outline=(45, 45, 45), width=4)
        for arb_x in range(40, 560, 85):
            d.pieslice([arb_x, 695, arb_x + 95, 785], start=180, end=360, fill=(75, 165, 75), outline=(45, 45, 45), width=4)
        d.rectangle([0, 740, w, h], fill=(216, 184, 132))
        d.line([0, 740, w, 740], fill=(45, 45, 45), width=4)
    elif tipo_fondo == 2:
        dibujar_sunburst(d, w, h, (218, 88, 62), (188, 62, 42), -rotacion)
    else:
        d.rectangle([0, 0, w, h], fill=(24, 38, 68))
        d.polygon([(220, 0), (360, 0), (490, h), (90, h)], fill=(42, 62, 102))
        for r_i in range(28):
            rx = (r_i * 73 + f_idx * 25) % w
            ry = (r_i * 119 + f_idx * 95) % h
            d.line([rx, ry, rx - 8, ry + 26], fill=(135, 175, 225), width=3)

    rebote = int(math.sin(f_idx * 1.4) * 5)
    px = 365 if tipo_fondo == 1 else 290
    py = 655 + rebote

    if emocion in ("victoria", "sorpresa") and tipo_fondo != 1:
        d.polygon([(px - 30, py - 25), (px - 105, py + 115), (px - 20, py + 115)], fill=(205, 42, 42), outline=(25, 25, 25))

    d.rectangle([px - 28, py + 75, px - 4, py + 155], fill=(235, 232, 222), outline=(25, 25, 25), width=4)
    d.rectangle([px + 4, py + 75, px + 28, py + 155], fill=(235, 232, 222), outline=(25, 25, 25), width=4)
    d.pieslice([px - 38, py + 142, px - 2, py + 172], start=180, end=360, fill=(45, 32, 25), outline=(25, 25, 25), width=4)
    d.pieslice([px + 2, py + 142, px + 38, py + 172], start=180, end=360, fill=(45, 32, 25), outline=(25, 25, 25), width=4)

    d.rounded_rectangle([px - 36, py - 25, px + 36, py + 80], radius=12, fill=(38, 68, 155), outline=(25, 25, 25), width=4)
    for by in [py - 5, py + 18, py + 41, py + 62]:
        d.ellipse([px - 5, by - 4, px + 5, by + 4], fill=(245, 200, 55))
    d.ellipse([px - 48, py - 30, px - 24, py - 12], fill=(245, 200, 55), outline=(25, 25, 25), width=3)
    d.ellipse([px + 24, py - 30, px + 48, py - 12], fill=(245, 200, 55), outline=(25, 25, 25), width=3)

    gesto_izq = int(math.sin(f_idx * 1.6) * 14)
    d.line([px - 36, py - 10, px - 78, py + 35 + gesto_izq], fill=(38, 68, 155), width=14)
    d.ellipse([px - 88, py + 25 + gesto_izq, px - 68, py + 45 + gesto_izq], fill=(235, 185, 145), outline=(25, 25, 25), width=3)

    d.line([px + 36, py - 10, px + 62, py - 65], fill=(38, 68, 155), width=14)
    sx, sy = px + 62, py - 65
    d.polygon([(sx - 7, sy - 10), (sx + 7, sy - 10), (sx, sy - 235)], fill=(235, 240, 248), outline=(25, 25, 25))
    d.line([sx - 24, sy - 10, sx + 24, sy - 10], fill=(245, 195, 50), width=8)
    for est_y in [sy - 75, sy - 115, sy - 155]:
        d.ellipse([sx - 4, est_y - 4, sx + 4, est_y + 4], fill=(245, 195, 50))
    brillo_y = sy - 40 - (f_idx * 32)
    d.ellipse([sx - 12, brillo_y - 12, sx + 12, brillo_y + 12], fill=(255, 255, 255))

    hx, hy = px, py - 72
    for rx_p, ry_p in [(-36, -24), (-22, -40), (0, -44), (22, -40), (36, -24), (-38, -4), (38, -4)]:
        d.ellipse([hx + rx_p - 16, hy + ry_p - 16, hx + rx_p + 16, hy + ry_p + 16], fill=(42, 28, 22), outline=(25, 25, 25), width=3)
    d.ellipse([hx - 36, hy - 36, hx + 36, hy + 36], fill=(235, 185, 145), outline=(25, 25, 25), width=4)

    d.ellipse([hx - 22, hy - 14, hx - 4, hy + 6], fill=(255, 255, 255), outline=(25, 25, 25), width=3)
    d.ellipse([hx + 4, hy - 14, hx + 22, hy + 6], fill=(255, 255, 255), outline=(25, 25, 25), width=3)
    d.ellipse([hx - 16, hy - 8, hx - 8, hy], fill=(25, 25, 25))
    d.ellipse([hx + 10, hy - 8, hx + 18, hy], fill=(25, 25, 25))

    if f_idx % 2 == 1:
        d.ellipse([hx - 10, hy + 12, hx + 10, hy + 26], fill=(185, 55, 55), outline=(25, 25, 25), width=3)
    else:
        d.arc([hx - 14, hy + 10, hx + 14, hy + 24], start=0, end=180, fill=(25, 25, 25), width=4)

    if tipo_fondo == 1:
        rx, ry = 175, 655 - rebote
        d.rectangle([rx - 26, ry + 75, rx - 4, ry + 155], fill=(225, 222, 212), outline=(25, 25, 25), width=4)
        d.rectangle([rx + 4, ry + 75, rx + 26, ry + 155], fill=(225, 222, 212), outline=(25, 25, 25), width=4)
        d.rounded_rectangle([rx - 34, ry - 25, rx + 34, ry + 80], radius=12, fill=(215, 48, 48), outline=(25, 25, 25), width=4)
        d.ellipse([rx - 34, ry - 108, rx + 34, ry - 40], fill=(242, 196, 162), outline=(25, 25, 25), width=4)
        d.polygon([(rx - 20, ry - 105), (rx - 24, ry - 132), (rx - 8, ry - 116), (rx, ry - 136), (rx + 8, ry - 116), (rx + 24, ry - 132), (rx + 20, ry - 105)], fill=(248, 200, 50), outline=(25, 25, 25))
        for s_i in range(3):
            ang_s = f_idx * 0.9 + s_i * 2.1
            sx_e = rx + int(math.cos(ang_s) * 48)
            sy_e = ry - 135 + int(math.sin(ang_s) * 14)
            d.ellipse([sx_e - 8, sy_e - 8, sx_e + 8, sy_e + 8], fill=(250, 210, 55), outline=(25, 25, 25), width=2)

    f_banner = cargar_fuente(30)
    bbox = d.textbbox((0, 0), banner, font=f_banner)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    pad_x, pad_y = 24, 14
    bx1 = (w - tw) // 2 - pad_x
    by1 = 295
    bx2 = (w + tw) // 2 + pad_x
    by2 = by1 + th + pad_y * 2

    es_rojo = idx % 2 == 1
    bg_ban = (212, 42, 42) if es_rojo else (255, 255, 255)
    txt_ban = (255, 255, 255) if es_rojo else (25, 25, 25)

    d.rounded_rectangle([bx1 + 5, by1 + 6, bx2 + 5, by2 + 6], radius=12, fill=(20, 20, 20))
    d.rounded_rectangle([bx1, by1, bx2, by2], radius=12, fill=bg_ban, outline=(20, 20, 20), width=5)
    d.text(((w - tw) // 2, by1 + pad_y - 3), banner, fill=txt_ban, font=f_banner)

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
            for f_num in range(6):
                f_path = f"{work_dir}/img_{i}_{f_num}.jpg"
                dibujar_escena_quecurioso(f_path, i, esc["banner"], esc["emocion"], f_num)

            clip_path = f"{work_dir}/clip_{i}.mp4"
            if i % 2 == 1:
                filtro_cam = "fps=18,crop=510:906:x='35+12*sin(t*1.6)':y='55+10*cos(t*1.3)',scale=540:960"
            else:
                filtro_cam = "fps=18,crop=540:960:x='20+8*sin(t*1.4)':y='35+8*cos(t*1.2)'"

            subprocess.run([
                "ffmpeg", "-y", "-stream_loop", "-1", "-framerate", "5",
                "-i", f"{work_dir}/img_{i}_%d.jpg",
                "-vf", filtro_cam,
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
            "BorderStyle=1,Outline=3,Shadow=1,Alignment=6,MarginV=145"
        )
        subprocess.run([
            "ffmpeg", "-y", "-i", video_sin_subs,
            "-vf", f"subtitles={ruta_srt}:force_style='{estilo_subs}'",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
            "-threads", "1", "-c:a", "copy", video_final
        ], check=True)

        with open(video_final, "rb") as f:
            requests.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendVideo",
                data={"chat_id": chat_id, "caption": f"Short estilo Qué Curioso listo: {tema}"},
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
