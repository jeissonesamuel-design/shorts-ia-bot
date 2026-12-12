import os
import json
import math
import wave
import struct
import random
import shutil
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
VOZ_PRINCIPAL = "es-ES-AlvaroNeural"


def formato_tiempo_srt(segundos):
    segundos = max(0.0, segundos)
    horas = int(segundos // 3600)
    minutos = int((segundos % 3600) // 60)
    segs = int(segundos % 60)
    milis = int((segundos - int(segundos)) * 1000)
    return f"{horas:02d}:{minutos:02d}:{segs:02d},{milis:03d}"


async def crear_audio_y_tiempos(texto, ruta_mp3):
    communicate = edge_tts.Communicate(texto, VOZ_PRINCIPAL, rate="+15%", pitch="+2Hz")
    palabras_tiempo = []
    with open(ruta_mp3, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                ini = chunk["offset"] / 10_000_000.0
                dur = chunk["duration"] / 10_000_000.0
                palabras_tiempo.append((chunk["text"], ini, ini + dur))
    return palabras_tiempo


def generar_srt_sincronizado(palabras_tiempo, guion_completo, duracion_total, ruta_srt):
    with open(ruta_srt, "w", encoding="utf-8") as f:
        contador = 1
        if palabras_tiempo and len(palabras_tiempo) >= 5:
            for i in range(0, len(palabras_tiempo), 2):
                grupo = palabras_tiempo[i:i + 2]
                t_ini = grupo[0][1]
                t_fin = grupo[-1][2]
                if i + 2 < len(palabras_tiempo):
                    t_fin = min(palabras_tiempo[i + 2][1], t_fin + 0.12)
                if t_fin <= t_ini:
                    t_fin = t_ini + 0.25
                p1 = grupo[0][0].upper()
                if len(grupo) == 2:
                    p2 = grupo[1][0].upper()
                    linea = f"{p1} {{\\c&H0033DDFF&}}{p2}{{\\c&H00FFFFFF&}}"
                else:
                    linea = p1
                f.write(f"{contador}\n{formato_tiempo_srt(t_ini)} --> {formato_tiempo_srt(t_fin)}\n{linea}\n\n")
                contador += 1
        else:
            palabras = guion_completo.upper().split()
            bloques = [" ".join(palabras[i:i + 2]) for i in range(0, len(palabras), 2)]
            dur_b = duracion_total / max(1, len(bloques))
            for idx, b in enumerate(bloques):
                partes = b.split()
                linea = f"{partes[0]} {{\\c&H0033DDFF&}}{partes[1]}{{\\c&H00FFFFFF&}}" if len(partes) == 2 else b
                f.write(f"{contador}\n{formato_tiempo_srt(idx * dur_b)} --> {formato_tiempo_srt((idx + 1) * dur_b)}\n{linea}\n\n")
                contador += 1


def generar_sfx_y_mezcla(ruta_voz_mp3, num_escenas, duracion_total, work_dir, ruta_audio_final):
    sr = 22050
    total_samples = int(duracion_total * sr)
    dur_esc = duracion_total / max(1, num_escenas)
    sfx_buf = [0.0] * total_samples

    for i in range(num_escenas):
        t0 = int(i * dur_esc * sr)
        tipo = i % 3
        if tipo == 0:
            for n in range(int(0.20 * sr)):
                if t0 + n >= total_samples:
                    break
                t = n / sr
                env = math.exp(-t * 16.0)
                freq = 920.0 if t < 0.07 else 1380.0
                sfx_buf[t0 + n] += 0.17 * env * math.sin(2 * math.pi * freq * t)
        elif tipo == 1:
            for n in range(int(0.18 * sr)):
                if t0 + n >= total_samples:
                    break
                t = n / sr
                env = math.sin(math.pi * (t / 0.18))
                ruido = random.uniform(-1.0, 1.0)
                tono = math.sin(2 * math.pi * (240 + 420 * (t / 0.18)) * t)
                sfx_buf[t0 + n] += 0.11 * env * (0.5 * ruido + 0.5 * tono)
        else:
            for n in range(int(0.22 * sr)):
                if t0 + n >= total_samples:
                    break
                t = n / sr
                env = math.exp(-t * 14.0)
                f1 = 1046.5 if t < 0.09 else 1567.98
                sfx_buf[t0 + n] += 0.15 * env * math.sin(2 * math.pi * f1 * t)

    for n in range(total_samples):
        t = n / sr
        pulso = math.exp(-((t % 0.45) * 15.0))
        bajo = 0.028 * pulso * math.sin(2 * math.pi * 65.4 * t)
        sfx_buf[n] = max(-0.95, min(0.95, sfx_buf[n] + bajo))

    ruta_sfx_wav = f"{work_dir}/sfx.wav"
    with wave.open(ruta_sfx_wav, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        raw_bytes = bytearray()
        for s in sfx_buf:
            raw_bytes.extend(struct.pack("<h", int(s * 32767)))
        wf.writeframes(raw_bytes)

    subprocess.run([
        "ffmpeg", "-y", "-i", ruta_voz_mp3, "-i", ruta_sfx_wav,
        "-filter_complex", "[0:a]volume=1.20[v];[1:a]volume=0.78[s];[v][s]amix=inputs=2:duration=first:dropout_transition=2[out]",
        "-map", "[out]", "-c:a", "aac", "-b:a", "128k", ruta_audio_final
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)


def obtener_escenas(tema):
    prompt = (
        f"Eres guionista viral de TikTok estilo @nacho.glowup. Escribe una historia COMPLETA, CONCRETA y BIEN EXPLICADA de exactamente 12 escenas (unas 175 palabras en total para que dure exactamente 58 segundos) sobre: '{tema}'. "
        "REGLAS OBLIGATORIAS:\n"
        "1. Desarrolla la historia entera con principio, hechos concretos paso a paso y final claro. Lo que se dice debe coincidir con el escenario y objeto visual.\n"
        "2. Devuelve UNICAMENTE JSON valido con esta estructura:\n"
        '{"escenas": [{"narracion": "frase directa de 13 a 15 palabras", "etiqueta_sup": "DIA 1", "tarjeta_titulo": "TITULO CORTO", "tarjeta_sub": "Detalle concreto", "tipo_ui": "ficha", "escena": "sala_gamer", "objeto": "consola", "accion": "jugar"}]}\n'
        "En tipo_ui usa solo: ficha, notificacion, vs, polaroid.\n"
        "En escena usa solo: sala_gamer, dormitorio, escritorio, parque, calle, misterio.\n"
        "En objeto usa solo: consola, caja_consola, mando, reloj, laptop, libros, amigos, dinero, ninguno.\n"
        "En accion usa solo: hablar, jugar, guardar, mirar_arriba, sorpresa, caminar, celebrar.\n"
        "Si tipo_ui es vs, pon en tarjeta_sub: Opcion1 vs Opcion2."
    )

    escenas_validas = ["sala_gamer", "dormitorio", "escritorio", "parque", "calle", "misterio"]
    objetos_validos = ["consola", "caja_consola", "mando", "reloj", "laptop", "libros", "amigos", "dinero", "ninguno"]

    for intento in range(4):
        try:
            if intento % 2 == 0:
                resp = requests.post(
                    "https://text.pollinations.ai/openai",
                    json={
                        "messages": [
                            {"role": "system", "content": "Responde unicamente con JSON valido sin markdown."},
                            {"role": "user", "content": prompt}
                        ],
                        "model": "openai",
                        "seed": random.randint(1, 99999)
                    },
                    timeout=35
                )
                txt = resp.text.strip()
            else:
                url = "https://text.pollinations.ai/" + urllib.parse.quote(prompt) + f"?model=openai&json=true&seed={random.randint(1, 99999)}"
                txt = requests.get(url, timeout=35).text.strip()

            ini = txt.find("{")
            fin = txt.rfind("}") + 1
            if ini != -1 and fin > ini:
                data = json.loads(txt[ini:fin])
                lista = data.get("escenas") or next((v for v in data.values() if isinstance(v, list)), [])
                escenas = []
                for idx, item in enumerate(lista[:12]):
                    if isinstance(item, dict):
                        narr = item.get("narracion") or item.get("text")
                        if narr and len(str(narr).split()) >= 6:
                            esc = str(item.get("escena") or "sala_gamer").lower()
                            obj = str(item.get("objeto") or "ninguno").lower()
                            escenas.append({
                                "narracion": str(narr).strip(),
                                "etiqueta_sup": str(item.get("etiqueta_sup") or f"PASO {idx + 1}").upper()[:14],
                                "tarjeta_titulo": str(item.get("tarjeta_titulo") or "DATO CLAVE").upper()[:18],
                                "tarjeta_sub": str(item.get("tarjeta_sub") or "Historia real")[:24],
                                "tipo_ui": str(item.get("tipo_ui") or "ficha").lower(),
                                "escena": esc if esc in escenas_validas else "sala_gamer",
                                "objeto": obj if obj in objetos_validos else "ninguno",
                                "accion": str(item.get("accion") or "hablar").lower()
                            })
                if len(escenas) >= 10:
                    return escenas[:12]
        except Exception:
            time.sleep(1.5)

    # Respaldo de 12 escenas (~175 palabras = ~58 segundos) con objetos sincronizados
    t_low = tema.lower()
    if any(k in t_low for k in ["videojuego", "consola", "30", "joven", "gamer"]):
        return [
            {"narracion": "Este es Nacho y pasaba catorce horas al dia pegado a su consola jugando sin parar.", "etiqueta_sup": "DIA 0", "tarjeta_titulo": "14 HORAS JUGANDO", "tarjeta_sub": "Cero vida fuera de casa", "tipo_ui": "ficha", "escena": "sala_gamer", "objeto": "consola", "accion": "jugar"},
            {"narracion": "Se dormia a las cinco de la manana con el mando en la mano y sin energia.", "etiqueta_sup": "RUTINA ROTA", "tarjeta_titulo": "5:00 AM DESPIERTO", "tarjeta_sub": "Sin sueno ni descanso", "tipo_ui": "notificacion", "escena": "dormitorio", "objeto": "mando", "accion": "sorpresa"},
            {"narracion": "Una noche reviso su cuenta bancaria y vio que tenia cero ahorros y ningun proyecto.", "etiqueta_sup": "EL GOLPE", "tarjeta_titulo": "SALDO: $0.00", "tarjeta_sub": "Alerta de realidad", "tipo_ui": "notificacion", "escena": "escritorio", "objeto": "dinero", "accion": "mirar_arriba"},
            {"narracion": "Ese mismo dia desconecto la consola de la television y la guardo en una caja cerrada.", "etiqueta_sup": "DIA 1", "tarjeta_titulo": "CONSOLA GUARDADA", "tarjeta_sub": "CONSOLA vs DISCIPLINA", "tipo_ui": "vs", "escena": "sala_gamer", "objeto": "caja_consola", "accion": "guardar"},
            {"narracion": "Los primeros tres dias sintio una ansiedad brutal porque su cerebro pedia jugar cada cinco minutos.", "etiqueta_sup": "DIA 3", "tarjeta_titulo": "ABSTINENCIA", "tarjeta_sub": "Ganas de volver a jugar", "tipo_ui": "ficha", "escena": "dormitorio", "objeto": "reloj", "accion": "sorpresa"},
            {"narracion": "Para no recaer cambio las horas de pantalla por caminar una hora todas las mananas.", "etiqueta_sup": "DIA 5", "tarjeta_titulo": "NUEVO HABITO", "tarjeta_sub": "1 hora al aire libre", "tipo_ui": "polaroid", "escena": "parque", "objeto": "ninguno", "accion": "caminar"},
            {"narracion": "En la segunda semana empezo a estudiar en su computadora dos horas cada tarde con disciplina.", "etiqueta_sup": "DIA 12", "tarjeta_titulo": "2 HORAS DE ESTUDIO", "tarjeta_sub": "Aprendiendo habilidades", "tipo_ui": "notificacion", "escena": "escritorio", "objeto": "laptop", "accion": "hablar"},
            {"narracion": "Por primera vez en dos anos salio a conversar con sus amigos reales en la calle.", "etiqueta_sup": "DIA 18", "tarjeta_titulo": "AMIGOS REALES", "tarjeta_sub": "PANTALLA vs AMIGOS", "tipo_ui": "vs", "escena": "calle", "objeto": "amigos", "accion": "celebrar"},
            {"narracion": "En el dia veinticuatro consiguio su primer ingreso aplicando todo lo que habia estudiado.", "etiqueta_sup": "DIA 24", "tarjeta_titulo": "PRIMER INGRESO", "tarjeta_sub": "Trabajo real logrado", "tipo_ui": "notificacion", "escena": "escritorio", "objeto": "dinero", "accion": "mirar_arriba"},
            {"narracion": "Al cumplir treinta dias abrio la caja de la consola y descubrio que ya no la necesitaba.", "etiqueta_sup": "DIA 30", "tarjeta_titulo": "RETO CUMPLIDO", "tarjeta_sub": "Control total logrado", "tipo_ui": "polaroid", "escena": "sala_gamer", "objeto": "caja_consola", "accion": "celebrar"},
            {"narracion": "Jugar no es malo pero usar la consola para escapar te roba tu propio futuro.", "etiqueta_sup": "LA CLAVE", "tarjeta_titulo": "DOMINA TU TIEMPO", "tarjeta_sub": "JUEGO vs PROGRESO", "tipo_ui": "vs", "escena": "parque", "objeto": "ninguno", "accion": "hablar"},
            {"narracion": "Comenta si te atreverias a guardar tu consola treinta dias y sigueme para mas historias.", "etiqueta_sup": "FINAL", "tarjeta_titulo": "¿TE ATREVES?", "tarjeta_sub": "SI vs NO", "tipo_ui": "vs", "escena": "sala_gamer", "objeto": "consola", "accion": "celebrar"}
        ]

    return [
        {"narracion": f"Hoy vas a conocer toda la verdad sobre {tema} explicada paso a paso y sin rodeos.", "etiqueta_sup": "INICIO", "tarjeta_titulo": "CASO COMPLETO", "tarjeta_sub": tema[:22], "tipo_ui": "ficha", "escena": "misterio", "objeto": "libros", "accion": "hablar"},
        {"narracion": "Todo comenzo cuando salieron a la luz los primeros datos que nadie habia querido revisar.", "etiqueta_sup": "ORIGEN", "tarjeta_titulo": "PRIMEROS DATOS", "tarjeta_sub": "Archivos verificados", "tipo_ui": "notificacion", "escena": "escritorio", "objeto": "laptop", "accion": "mirar_arriba"},
        {"narracion": "Al principio todos creian que era algo normal pero las pruebas decian lo contrario.", "etiqueta_sup": "HALLAZGO", "tarjeta_titulo": "PISTA CLAVE", "tarjeta_sub": "TEORIA vs PRUEBAS", "tipo_ui": "vs", "escena": "misterio", "objeto": "libros", "accion": "sorpresa"},
        {"narracion": "Cada testigo confirmaba exactamente el mismo detalle aunque estaban en lugares distintos.", "etiqueta_sup": "TESTIGOS", "tarjeta_titulo": "MISMO PATRON", "tarjeta_sub": "100% documentado", "tipo_ui": "polaroid", "escena": "calle", "objeto": "amigos", "accion": "hablar"},
        {"narracion": "Hubo un momento critico en el reloj donde toda la historia dio un giro inesperado.", "etiqueta_sup": "EL GIRO", "tarjeta_titulo": "CAMBIO BRUSCO", "tarjeta_sub": "Momento decisivo", "tipo_ui": "notificacion", "escena": "dormitorio", "objeto": "reloj", "accion": "sorpresa"},
        {"narracion": "Desde ese instante aparecieron dos versiones opuestas sobre lo que realmente habia pasado.", "etiqueta_sup": "EL DEBATE", "tarjeta_titulo": "DOS VERSIONES", "tarjeta_sub": "OFICIAL vs REAL", "tipo_ui": "vs", "escena": "escritorio", "objeto": "laptop", "accion": "hablar"},
        {"narracion": "Mientras la version oficial cerraba el tema surgieron nuevas pistas imposibles de ignorar.", "etiqueta_sup": "NUEVAS PISTAS", "tarjeta_titulo": "DATO OCULTO", "tarjeta_sub": "Investigacion abierta", "tipo_ui": "ficha", "escena": "misterio", "objeto": "libros", "accion": "hablar"},
        {"narracion": "Al unir todas las piezas en orden cronologico el verdadero motivo quedo al descubierto.", "etiqueta_sup": "CONEXION", "tarjeta_titulo": "TODO ENCAJA", "tarjeta_sub": "Verdad confirmada", "tipo_ui": "polaroid", "escena": "parque", "objeto": "ninguno", "accion": "celebrar"},
        {"narracion": "Lo mas impactante es que este caso sigue teniendo consecuencias directas hoy en dia.", "etiqueta_sup": "ACTUALIDAD", "tarjeta_titulo": "SIGUE VIGENTE", "tarjeta_sub": "Impacto real hoy", "tipo_ui": "notificacion", "escena": "calle", "objeto": "ninguno", "accion": "hablar"},
        {"narracion": "Pocas personas se toman el tiempo de revisar los hechos completos antes de opinar.", "etiqueta_sup": "ANALISIS", "tarjeta_titulo": "MIRA LOS HECHOS", "tarjeta_sub": "MITO vs REALIDAD", "tipo_ui": "vs", "escena": "escritorio", "objeto": "laptop", "accion": "hablar"},
        {"narracion": "Ahora conoces la historia completa de principio a fin con todos los datos sobre la mesa.", "etiqueta_sup": "RESUMEN", "tarjeta_titulo": "HISTORIA COMPLETA", "tarjeta_sub": "100% explicada", "tipo_ui": "ficha", "escena": "parque", "objeto": "ninguno", "accion": "celebrar"},
        {"narracion": "Comenta que parte te sorprendio mas y sigueme para ver la siguiente historia real.", "etiqueta_sup": "FINAL", "tarjeta_titulo": "TU OPINION", "tarjeta_sub": "COMENTA vs SIGUE", "tipo_ui": "vs", "escena": "calle", "objeto": "amigos", "accion": "celebrar"}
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


def dibujar_extremidad(d, x1, y1, ang1_deg, largo1, ang2_deg, largo2, grosor, color_seg):
    a1 = math.radians(ang1_deg)
    x2 = x1 + int(math.cos(a1) * largo1)
    y2 = y1 + int(math.sin(a1) * largo1)
    a2 = math.radians(ang1_deg + ang2_deg)
    x3 = x2 + int(math.cos(a2) * largo2)
    y3 = y2 + int(math.sin(a2) * largo2)

    d.line([x1, y1, x2, y2], fill=(22, 22, 22), width=grosor + 6)
    d.line([x1, y1, x2, y2], fill=color_seg, width=grosor)
    r_art = (grosor + 4) // 2
    d.ellipse([x2 - r_art, y2 - r_art, x2 + r_art, y2 + r_art], fill=color_seg, outline=(22, 22, 22), width=3)
    d.line([x2, y2, x3, y3], fill=(22, 22, 22), width=grosor + 5)
    d.line([x2, y2, x3, y3], fill=color_seg, width=grosor - 1)
    return (x2, y2), (x3, y3)


def dibujar_objetos_escena(d, w, h, escena, objeto, fase):
    # Escenarios limpios y temáticos (sin gráficas de barras genéricas)
    if escena == "sala_gamer":
        # Pared cálida de sala, repisa y televisor gamer a la derecha
        d.rectangle([0, 0, w, h], fill=(66, 74, 92))
        d.rectangle([0, 710, w, h], fill=(108, 78, 56))
        d.line([0, 710, w, 710], fill=(22, 22, 22), width=4)
        # Mueble de TV a la derecha
        d.rectangle([335, 610, 520, 710], fill=(82, 58, 42), outline=(22, 22, 22), width=4)
        # Televisor
        d.rectangle([345, 455, 510, 585], fill=(20, 24, 32), outline=(22, 22, 22), width=4)
        d.rectangle([418, 585, 438, 610], fill=(35, 35, 40), outline=(22, 22, 22), width=3)
        if objeto == "consola":
            # Pantalla encendida con escena de juego animado y consola en el mueble
            d.rectangle([356, 466, 499, 574], fill=(42, 145, 225))
            bx = 385 + int(math.sin(fase * 2) * 35)
            d.ellipse([bx - 12, 505, bx + 12, 529], fill=(250, 210, 45), outline=(22, 22, 22), width=2)
            # Consola blanca/negra sobre el mueble
            d.rounded_rectangle([365, 592, 465, 610], radius=5, fill=(242, 244, 248), outline=(22, 22, 22), width=3)
            d.line([375, 598, 455, 598], fill=(45, 165, 245), width=3)
        else:
            # Pantalla apagada
            d.rectangle([356, 466, 499, 574], fill=(34, 38, 48))

        if objeto == "caja_consola":
            # Caja de cartón en el suelo a la izquierda con la consola dentro
            d.rectangle([34, 615, 168, 710], fill=(198, 152, 98), outline=(22, 22, 22), width=4)
            d.polygon([(34, 615), (14, 592), (88, 592), (100, 615)], fill=(214, 168, 112), outline=(22, 22, 22))
            d.polygon([(100, 615), (114, 592), (186, 592), (168, 615)], fill=(214, 168, 112), outline=(22, 22, 22))
            d.rounded_rectangle([62, 596, 138, 614], radius=4, fill=(242, 244, 248), outline=(22, 22, 22), width=3)

    elif escena == "dormitorio":
        d.rectangle([0, 0, w, h], fill=(44, 52, 72))
        d.rectangle([0, 710, w, h], fill=(88, 66, 50))
        d.line([0, 710, w, 710], fill=(22, 22, 22), width=4)
        # Cama a la izquierda
        d.rectangle([24, 595, 205, 710], fill=(120, 78, 52), outline=(22, 22, 22), width=4)
        d.rectangle([24, 540, 44, 710], fill=(98, 62, 42), outline=(22, 22, 22), width=4)
        d.rectangle([44, 608, 205, 658], fill=(75, 132, 205), outline=(22, 22, 22), width=3)
        d.rounded_rectangle([48, 586, 102, 612], radius=8, fill=(245, 245, 248), outline=(22, 22, 22), width=3)
        # Reloj despertador o de pared
        d.ellipse([385, 280, 475, 370], fill=(248, 248, 248), outline=(22, 22, 22), width=4)
        d.line([430, 325, 430, 294], fill=(22, 22, 22), width=4)
        d.line([430, 325, 456, 325], fill=(215, 45, 45), width=4)

    elif escena == "escritorio":
        d.rectangle([0, 0, w, h], fill=(72, 82, 100))
        d.rectangle([0, 710, w, h], fill=(112, 82, 58))
        d.line([0, 710, w, 710], fill=(22, 22, 22), width=4)
        # Escritorio con laptop y libros a la derecha
        d.rectangle([335, 625, 520, 710], fill=(138, 98, 66), outline=(22, 22, 22), width=4)
        # Laptop abierta
        d.polygon([(370, 625), (385, 555), (475, 555), (460, 625)], fill=(45, 52, 65), outline=(22, 22, 22))
        d.rectangle([355, 620, 480, 628], fill=(195, 202, 212), outline=(22, 22, 22), width=2)
        # Pila de libros
        d.rectangle([472, 606, 515, 625], fill=(215, 58, 58), outline=(22, 22, 22), width=3)
        d.rectangle([475, 588, 512, 606], fill=(58, 155, 95), outline=(22, 22, 22), width=3)

    elif escena == "parque":
        d.rectangle([0, 0, w, h], fill=(135, 198, 245))
        d.ellipse([410, 82, 485, 157], fill=(252, 216, 68), outline=(22, 22, 22), width=3)
        d.pieslice([-60, 560, 310, 770], start=180, end=360, fill=(92, 178, 86), outline=(22, 22, 22), width=4)
        d.pieslice([230, 540, 600, 770], start=180, end=360, fill=(76, 158, 72), outline=(22, 22, 22), width=4)
        # Árbol a la izquierda
        d.rectangle([72, 535, 96, 710], fill=(118, 78, 48), outline=(22, 22, 22), width=3)
        d.ellipse([36, 445, 132, 545], fill=(64, 152, 68), outline=(22, 22, 22), width=4)
        d.rectangle([0, 710, w, h], fill=(214, 188, 146))
        d.line([0, 710, w, 710], fill=(22, 22, 22), width=4)

    elif escena == "calle":
        d.rectangle([0, 0, w, h], fill=(155, 205, 238))
        d.rectangle([30, 340, 165, 710], fill=(185, 192, 204), outline=(22, 22, 22), width=4)
        d.rectangle([375, 380, 510, 710], fill=(168, 176, 190), outline=(22, 22, 22), width=4)
        d.rectangle([0, 710, w, h], fill=(86, 92, 102))
        d.line([0, 710, w, 710], fill=(22, 22, 22), width=4)
        if objeto == "amigos":
            # Dos amigos acompañando en la calle
            for ax, col_a in [(115, (52, 132, 215)), (435, (218, 88, 68))]:
                reb = int(abs(math.sin(fase * 2)) * 4)
                d.rounded_rectangle([ax - 32, 595 - reb, ax + 32, 710], radius=14, fill=col_a, outline=(22, 22, 22), width=4)
                d.ellipse([ax - 28, 535 - reb, ax + 28, 591 - reb], fill=(232, 182, 144), outline=(22, 22, 22), width=4)
                d.ellipse([ax - 15, 554 - reb, ax - 6, 563 - reb], fill=(22, 22, 22))
                d.ellipse([ax + 6, 554 - reb, ax + 15, 563 - reb], fill=(22, 22, 22))

    else:
        # Escenario misterio / archivo
        d.rectangle([0, 0, w, h], fill=(32, 38, 58))
        d.rectangle([0, 710, w, h], fill=(54, 62, 84))
        d.line([0, 710, w, 710], fill=(22, 22, 22), width=4)
        d.rectangle([350, 590, 505, 710], fill=(95, 72, 54), outline=(22, 22, 22), width=4)
        d.rectangle([375, 568, 475, 590], fill=(235, 222, 175), outline=(22, 22, 22), width=3)


def dibujar_personaje_nacho_style(d, px, py, t_norm, accion="hablar", objeto="ninguno"):
    # Movimiento fluido y ágil (3 ciclos completos por escena para cero lentitud)
    fase = t_norm * 6 * math.pi
    respiracion = math.sin(fase) * 5.0
    balanceo = math.sin(fase * 0.5) * 6.0
    py_c = int(py - abs(respiracion))
    px_c = int(px + balanceo)

    piel = (236, 186, 148)
    sudadera = (74, 128, 68)
    pantalon = (158, 164, 174)

    # Piernas
    paso_p = math.sin(fase) * 18 if accion == "caminar" else math.sin(fase) * 4
    _, pie1 = dibujar_extremidad(d, px_c - 22, py_c + 82, 92 + paso_p, 46, -2, 46, 18, pantalon)
    _, pie2 = dibujar_extremidad(d, px_c + 22, py_c + 82, 88 - paso_p, 46, 2, 46, 18, pantalon)
    d.pieslice([pie1[0] - 24, pie1[1] - 10, pie1[0] + 18, pie1[1] + 16], start=180, end=360, fill=(42, 42, 46), outline=(22, 22, 22), width=4)
    d.pieslice([pie2[0] - 18, pie2[1] - 10, pie2[0] + 24, pie2[1] + 16], start=180, end=360, fill=(42, 42, 46), outline=(22, 22, 22), width=4)

    # Torso
    d.rounded_rectangle([px_c - 48, py_c - 28, px_c + 48, py_c + 88], radius=22, fill=sudadera, outline=(22, 22, 22), width=4)
    d.rounded_rectangle([px_c - 30, py_c + 34, px_c + 30, py_c + 78], radius=10, fill=(64, 114, 58), outline=(22, 22, 22), width=3)
    d.line([px_c - 12, py_c - 24, px_c - 12, py_c + 12], fill=(22, 22, 22), width=3)
    d.line([px_c + 12, py_c - 24, px_c + 12, py_c + 12], fill=(22, 22, 22), width=3)

    h_izq = (px_c - 44, py_c - 10)
    h_der = (px_c + 44, py_c - 10)

    if accion == "jugar" or objeto in ("consola", "mando"):
        # Ambos brazos al frente sosteniendo el control de consola
        b1_a1, b1_a2 = 65 + math.sin(fase) * 6, -55
        b2_a1, b2_a2 = 115 - math.sin(fase) * 6, 55
    elif accion == "guardar":
        b1_a1, b1_a2 = 135 + math.sin(fase) * 10, -25
        b2_a1, b2_a2 = 115, -35
    elif accion == "mirar_arriba":
        b1_a1, b1_a2 = 105 + math.sin(fase) * 6, -45
        b2_a1, b2_a2 = 25 + math.sin(fase) * 4, -85
    elif accion == "sorpresa":
        b1_a1, b1_a2 = -135 + math.sin(fase) * 10, 50
        b2_a1, b2_a2 = -45 - math.sin(fase) * 10, -50
    elif accion == "celebrar":
        b1_a1, b1_a2 = -140 + math.sin(fase) * 16, 25
        b2_a1, b2_a2 = -40 - math.sin(fase) * 16, -25
    else:
        b1_a1, b1_a2 = 112 + math.sin(fase) * 20, -65 - math.cos(fase) * 16
        b2_a1, b2_a2 = 42 - math.sin(fase) * 22, -72 + math.cos(fase) * 16

    _, m_izq = dibujar_extremidad(d, h_izq[0], h_izq[1], b1_a1, 44, b1_a2, 42, 15, sudadera)
    _, m_der = dibujar_extremidad(d, h_der[0], h_der[1], b2_a1, 44, b2_a2, 42, 15, sudadera)

    d.ellipse([m_izq[0] - 12, m_izq[1] - 12, m_izq[0] + 12, m_izq[1] + 12], fill=piel, outline=(22, 22, 22), width=3)
    d.ellipse([m_der[0] - 12, m_der[1] - 12, m_der[0] + 12, m_der[1] + 12], fill=piel, outline=(22, 22, 22), width=3)

    # Objeto en manos según lo que ocurre en la escena
    if accion == "jugar" or objeto in ("consola", "mando"):
        cx_m = (m_izq[0] + m_der[0]) // 2
        cy_m = (m_izq[1] + m_der[1]) // 2
        d.rounded_rectangle([cx_m - 26, cy_m - 12, cx_m + 26, cy_m + 12], radius=8, fill=(35, 38, 46), outline=(22, 22, 22), width=3)
        d.ellipse([cx_m - 16, cy_m - 5, cx_m - 8, cy_m + 3], fill=(65, 195, 245))
        d.ellipse([cx_m + 8, cy_m - 5, cx_m + 16, cy_m + 3], fill=(235, 75, 95))
    elif objeto == "dinero":
        mx, my = m_der[0], m_der[1] - 18
        d.rounded_rectangle([mx - 14, my - 24, mx + 14, my + 20], radius=5, fill=(220, 245, 255), outline=(22, 22, 22), width=3)
        d.text((mx - 6, my - 10), "$", fill=(215, 45, 45), font=cargar_fuente(18))

    # Cabeza con movimiento fluido
    hx = px_c + int(math.sin(fase * 0.5) * 4)
    hy = py_c - 78 + int(math.cos(fase) * 3.5)

    d.arc([hx - 48, hy - 50, hx + 48, hy + 10], start=180, end=360, fill=(215, 75, 115), width=9)
    d.ellipse([hx - 44, hy - 44, hx + 44, hy + 44], fill=piel, outline=(22, 22, 22), width=4)
    d.pieslice([hx - 43, hy - 46, hx + 43, hy + 2], start=180, end=360, fill=(92, 66, 48), outline=(22, 22, 22), width=3)
    d.rounded_rectangle([hx - 54, hy - 18, hx - 38, hy + 16], radius=8, fill=(55, 165, 185), outline=(22, 22, 22), width=3)
    d.rounded_rectangle([hx + 38, hy - 18, hx + 54, hy + 16], radius=8, fill=(55, 165, 185), outline=(22, 22, 22), width=3)

    ceja_y = -6 if accion in ("sorpresa", "mirar_arriba") else 0
    d.line([hx - 26, hy - 18 + ceja_y, hx - 8, hy - 20 + ceja_y], fill=(55, 38, 28), width=4)
    d.line([hx + 8, hy - 20 + ceja_y, hx + 26, hy - 18 + ceja_y], fill=(55, 38, 28), width=4)

    parpado = (0.45 < t_norm < 0.49) or (0.90 < t_norm < 0.94)
    if parpado:
        d.line([hx - 25, hy - 6, hx - 7, hy - 6], fill=(22, 22, 22), width=4)
        d.line([hx + 7, hy - 6, hx + 25, hy - 6], fill=(22, 22, 22), width=4)
    else:
        d.ellipse([hx - 26, hy - 15, hx - 6, hy + 5], fill=(255, 255, 255), outline=(22, 22, 22), width=3)
        d.ellipse([hx + 6, hy - 15, hx + 26, hy + 5], fill=(255, 255, 255), outline=(22, 22, 22), width=3)
        dy_pup = -4 if accion == "mirar_arriba" else int(math.sin(fase) * 2)
        dx_pup = 4 if objeto in ("consola", "caja_consola") else 0
        d.ellipse([hx - 19 + dx_pup, hy - 9 + dy_pup, hx - 11 + dx_pup, hy - 1 + dy_pup], fill=(22, 22, 22))
        d.ellipse([hx + 13 + dx_pup, hy - 9 + dy_pup, hx + 21 + dx_pup, hy - 1 + dy_pup], fill=(22, 22, 22))

    d.ellipse([hx - 10, hy - 1, hx + 10, hy + 14], fill=(215, 145, 118), outline=(22, 22, 22), width=3)

    # Boca rápida y fluida sincronizada con el habla
    ciclo_boca = int(t_norm * 28) % 4
    if ciclo_boca == 0:
        d.arc([hx - 12, hy + 15, hx + 12, hy + 25], start=10, end=170, fill=(22, 22, 22), width=3)
    elif ciclo_boca == 1:
        d.ellipse([hx - 7, hy + 16, hx + 7, hy + 24], fill=(175, 65, 65), outline=(22, 22, 22), width=2)
    elif ciclo_boca == 2:
        d.line([hx - 10, hy + 19, hx + 10, hy + 19], fill=(22, 22, 22), width=3)
    else:
        d.ellipse([hx - 9, hy + 15, hx + 9, hy + 24], fill=(175, 65, 65), outline=(22, 22, 22), width=2)


def dibujar_ui_superpuesta(d, w, h, esc, t_norm):
    ease = min(1.0, t_norm * 8.0)
    ease_out = 1.0 - (1.0 - ease) ** 3

    f_tag = cargar_fuente(18)
    f_tit = cargar_fuente(22)
    f_sub = cargar_fuente(17)

    etiq = esc.get("etiqueta_sup", "DATO")[:14]
    d.rounded_rectangle([24, 28, 195, 66], radius=10, fill=(248, 202, 48), outline=(22, 22, 22), width=4)
    d.text((36, 37), etiq, fill=(22, 22, 22), font=f_tag)

    tipo_ui = esc.get("tipo_ui", "ficha")
    titulo = esc.get("tarjeta_titulo", "DATO CLAVE")[:18]
    sub = esc.get("tarjeta_sub", "")[:24]

    if tipo_ui == "notificacion":
        y_off = int(-130 * (1.0 - ease_out))
        bx1, by1, bx2, by2 = 26, 86 + y_off, w - 26, 204 + y_off
        d.rounded_rectangle([bx1 + 4, by1 + 5, bx2 + 4, by2 + 5], radius=16, fill=(18, 18, 18))
        d.rounded_rectangle([bx1, by1, bx2, by2], radius=16, fill=(245, 247, 250), outline=(22, 22, 22), width=4)
        d.rounded_rectangle([bx1 + 14, by1 + 20, bx1 + 70, by1 + 76], radius=14, fill=(45, 195, 105), outline=(22, 22, 22), width=3)
        d.text((bx1 + 33, by1 + 32), "!", fill=(255, 255, 255), font=f_tit)
        d.text((bx1 + 84, by1 + 20), titulo, fill=(22, 22, 22), font=f_tit)
        d.text((bx1 + 84, by1 + 56), sub, fill=(75, 85, 98), font=f_sub)

    elif tipo_ui == "vs":
        x_l = int(-240 * (1.0 - ease_out))
        x_r = int(240 * (1.0 - ease_out))
        partes_vs = sub.upper().split("VS") if "VS" in sub.upper() else [titulo[:10], "AHORA"]
        izq_txt = partes_vs[0].strip()[:11] or "ANTES"
        der_txt = (partes_vs[1].strip()[:11] if len(partes_vs) > 1 else "DESPUES") or "DESPUES"
        d.rounded_rectangle([28 + x_l, 130, 228 + x_l, 290], radius=16, fill=(42, 112, 215), outline=(22, 22, 22), width=4)
        d.text((44 + x_l, 195), izq_txt, fill=(255, 255, 255), font=f_tit)
        d.rounded_rectangle([w - 228 + x_r, 130, w - 28 + x_r, 290], radius=16, fill=(52, 168, 88), outline=(22, 22, 22), width=4)
        d.text((w - 212 + x_r, 195), der_txt, fill=(255, 255, 255), font=f_tit)
        d.text((w // 2 - 20, 192), "VS", fill=(250, 205, 45), font=cargar_fuente(30))

    elif tipo_ui == "polaroid":
        y_off = int(-180 * (1.0 - ease_out))
        px1, py1, px2, py2 = 120, 86 + y_off, w - 120, 325 + y_off
        d.rounded_rectangle([px1 + 5, py1 + 6, px2 + 5, py2 + 6], radius=10, fill=(20, 20, 20))
        d.rectangle([px1, py1, px2, py2], fill=(252, 252, 250), outline=(22, 22, 22), width=4)
        d.rectangle([px1 + 16, py1 + 16, px2 - 16, py2 - 70], fill=(48, 72, 118), outline=(22, 22, 22), width=3)
        d.text((px1 + 105, py1 + 58), "!", fill=(250, 208, 52), font=cargar_fuente(58))
        d.text((px1 + 18, py2 - 58), titulo[:17], fill=(22, 22, 22), font=f_tag)
        d.text((px1 + 18, py2 - 32), sub[:22], fill=(95, 95, 105), font=cargar_fuente(15))

    else:
        x_off = int(280 * (1.0 - ease_out))
        fx1, fy1, fx2, fy2 = w - 295 + x_off, 105, w - 22 + x_off, 235
        d.rounded_rectangle([fx1 + 4, fy1 + 5, fx2 + 4, fy2 + 5], radius=14, fill=(20, 20, 20))
        d.rounded_rectangle([fx1, fy1, fx2, fy2], radius=14, fill=(255, 255, 255), outline=(22, 22, 22), width=4)
        d.rounded_rectangle([fx1, fy1, fx2, fy1 + 42], radius=12, fill=(215, 45, 45), outline=(22, 22, 22), width=4)
        d.text((fx1 + 12, fy1 + 11), titulo[:18], fill=(255, 255, 255), font=cargar_fuente(17))
        d.text((fx1 + 12, fy1 + 64), sub[:23], fill=(22, 22, 22), font=cargar_fuente(17))


def renderizar_fotograma_completo(ruta_destino, esc, f_num, total_frames):
    w, h = 540, 960
    t_norm = f_num / float(max(1, total_frames))
    fase = t_norm * 6 * math.pi

    img = Image.new("RGB", (w, h), (56, 64, 78))
    d = ImageDraw.Draw(img)

    dibujar_objetos_escena(
        d, w, h,
        esc.get("escena", "sala_gamer"),
        esc.get("objeto", "ninguno"),
        fase
    )
    dibujar_personaje_nacho_style(
        d, 270, 615, t_norm,
        accion=esc.get("accion", "hablar"),
        objeto=esc.get("objeto", "ninguno")
    )
    dibujar_ui_superpuesta(d, w, h, esc, t_norm)

    img.save(ruta_destino, "JPEG", quality=85)


def ejecutar_ffmpeg(cmd):
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        raise RuntimeError(res.stderr[-300:] if res.stderr else "Error FFmpeg")


def generar_short(chat_id, tema):
    work_dir = f"/tmp/job_{chat_id}_{int(time.time())}"
    os.makedirs(work_dir, exist_ok=True)
    try:
        escenas = obtener_escenas(tema)
        guion_completo = " ".join([e["narracion"] for e in escenas])
        ruta_voz = f"{work_dir}/voz.mp3"
        palabras_tiempo = asyncio.run(crear_audio_y_tiempos(guion_completo, ruta_voz))

        probe = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", ruta_voz
        ]).decode().strip()
        duracion_total = float(probe)
        dur_escena = duracion_total / len(escenas)

        ruta_audio_mix = f"{work_dir}/audio_mix.m4a"
        generar_sfx_y_mezcla(ruta_voz, len(escenas), duracion_total, work_dir, ruta_audio_mix)

        ruta_srt = f"{work_dir}/subs.srt"
        generar_srt_sincronizado(palabras_tiempo, guion_completo, duracion_total, ruta_srt)

        clips = []
        # 20 FPS reales por escena para movimiento ágil y fluido
        frames_por_escena = max(24, int(round(dur_escena * 20)))
        for i, esc in enumerate(escenas):
            for f_num in range(frames_por_escena):
                f_path = f"{work_dir}/img_{i}_{f_num}.jpg"
                renderizar_fotograma_completo(f_path, esc, f_num, frames_por_escena)

            clip_path = f"{work_dir}/clip_{i}.mp4"
            ejecutar_ffmpeg([
                "ffmpeg", "-y", "-framerate", "20",
                "-i", f"{work_dir}/img_{i}_%d.jpg",
                "-vf", "fps=24",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
                "-threads", "1", "-t", f"{dur_escena:.3f}", "-pix_fmt", "yuv420p", clip_path
            ])
            clips.append(clip_path)

            for f_num in range(frames_por_escena):
                os.remove(f"{work_dir}/img_{i}_{f_num}.jpg")

        lista_txt = f"{work_dir}/lista.txt"
        with open(lista_txt, "w") as f:
            for c in clips:
                f.write(f"file '{c}'\n")

        video_sin_subs = f"{work_dir}/raw.mp4"
        ejecutar_ffmpeg([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista_txt,
            "-i", ruta_audio_mix, "-c:v", "copy", "-c:a", "copy", "-shortest", video_sin_subs
        ])

        video_final = f"{work_dir}/final.mp4"
        estilo_subs = (
            "FontName=DejaVu Sans,FontSize=15,Bold=1,"
            "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
            "BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=65"
        )
        ejecutar_ffmpeg([
            "ffmpeg", "-y", "-i", video_sin_subs,
            "-vf", f"subtitles={ruta_srt}:force_style='{estilo_subs}'",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
            "-threads", "1", "-c:a", "copy", video_final
        ])

        with open(video_final, "rb") as f:
            requests.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendVideo",
                data={"chat_id": chat_id, "caption": f"Short listo: {tema}"},
                files={"video": f},
                timeout=120
            )
    except Exception as e:
        requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            data={"chat_id": chat_id, "text": f"Detalle del error:\n{str(e)[:350]}"}
        )
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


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
