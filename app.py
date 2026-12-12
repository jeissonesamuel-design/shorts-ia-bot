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


async def crear_audio(texto, ruta_mp3):
    communicate = edge_tts.Communicate(texto, VOZ_PRINCIPAL, rate="+11%", pitch="+2Hz")
    await communicate.save(ruta_mp3)


def generar_sfx_y_mezcla(ruta_voz_mp3, num_escenas, duracion_total, work_dir, ruta_audio_final):
    sr = 22050
    total_samples = int(duracion_total * sr)
    dur_esc = duracion_total / max(1, num_escenas)
    sfx_buf = [0.0] * total_samples

    for i in range(num_escenas):
        t0 = int(i * dur_esc * sr)
        tipo = i % 3

        if tipo == 0:
            for n in range(int(0.24 * sr)):
                if t0 + n >= total_samples:
                    break
                t = n / sr
                env = math.exp(-t * 15.0)
                freq = 880.0 if t < 0.08 else 1318.5
                sfx_buf[t0 + n] += 0.18 * env * math.sin(2 * math.pi * freq * t)
        elif tipo == 1:
            for n in range(int(0.22 * sr)):
                if t0 + n >= total_samples:
                    break
                t = n / sr
                env = math.sin(math.pi * (t / 0.22))
                ruido = random.uniform(-1.0, 1.0)
                tono = math.sin(2 * math.pi * (200 + 380 * (t / 0.22)) * t)
                sfx_buf[t0 + n] += 0.11 * env * (0.5 * ruido + 0.5 * tono)
        else:
            for n in range(int(0.26 * sr)):
                if t0 + n >= total_samples:
                    break
                t = n / sr
                env = math.exp(-t * 12.0)
                f1 = 1046.5 if t < 0.10 else 1567.98
                sfx_buf[t0 + n] += 0.16 * env * math.sin(2 * math.pi * f1 * t)

    for n in range(total_samples):
        t = n / sr
        pulso = math.exp(-((t % 0.5) * 14.0))
        bajo = 0.03 * pulso * math.sin(2 * math.pi * 65.4 * t)
        sfx_buf[n] = max(-0.95, min(0.95, sfx_buf[n] + bajo))

    ruta_sfx_wav = f"{work_dir}/sfx.wav"
    with wave.open(ruta_sfx_wav, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        raw_bytes = bytearray()
        for s in sfx_buf:
            val = int(s * 32767)
            raw_bytes.extend(struct.pack("<h", val))
        wf.writeframes(raw_bytes)

    subprocess.run([
        "ffmpeg", "-y", "-i", ruta_voz_mp3, "-i", ruta_sfx_wav,
        "-filter_complex", "[0:a]volume=1.18[v];[1:a]volume=0.80[s];[v][s]amix=inputs=2:duration=first:dropout_transition=2[out]",
        "-map", "[out]", "-c:a", "aac", "-b:a", "128k", ruta_audio_final
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)


def formato_tiempo_srt(segundos):
    horas = int(segundos // 3600)
    minutos = int((segundos % 3600) // 60)
    segs = int(segundos % 60)
    milis = int((segundos - int(segundos)) * 1000)
    return f"{horas:02d}:{minutos:02d}:{segs:02d},{milis:03d}"


def generar_srt_tiktok(escenas, dur_escena, ruta_srt):
    with open(ruta_srt, "w", encoding="utf-8") as f:
        contador = 1
        for idx, esc in enumerate(escenas):
            inicio_esc = idx * dur_escena
            palabras = esc["narracion"].upper().split()
            bloques = [" ".join(palabras[i:i + 2]) for i in range(0, len(palabras), 2)]
            if not bloques:
                continue
            dur_bloque = dur_escena / len(bloques)
            for b_idx, bloque in enumerate(bloques):
                t_ini = formato_tiempo_srt(inicio_esc + b_idx * dur_bloque)
                t_fin = formato_tiempo_srt(inicio_esc + (b_idx + 1) * dur_bloque)
                partes = bloque.split()
                if len(partes) >= 2:
                    texto_coloreado = f"{partes[0]} {{\\c&H0033DDFF&}}{partes[1]}{{\\c&H00FFFFFF&}}"
                else:
                    texto_coloreado = bloque
                f.write(f"{contador}\n{t_ini} --> {t_fin}\n{texto_coloreado}\n\n")
                contador += 1


def obtener_escenas(tema):
    prompt = (
        f"Eres guionista viral de TikTok estilo @nacho.glowup. Escribe una historia COMPLETA, DETALLADA y CONCRETA de exactamente 16 escenas (unas 220 palabras en total para que dure 60 segundos) sobre: '{tema}'. "
        "REGLAS OBLIGATORIAS:\n"
        "1. Cuenta la historia entera con principio, desarrollo paso a paso (dias, datos reales, acciones concretas, obstaculos y resultados) y final claro. NO dejes ideas a medias.\n"
        "2. Devuelve UNICAMENTE JSON valido con esta estructura:\n"
        '{"escenas": [{"narracion": "frase completa de 13 a 16 palabras explicando un hecho concreto", "etiqueta_sup": "DIA 1", "tarjeta_titulo": "TITULO CORTO", "tarjeta_sub": "Detalle concreto", "tipo_ui": "ficha", "escena": "estudio", "accion": "hablar"}]}\n'
        "En tipo_ui usa solo: ficha, notificacion, vs, polaroid.\n"
        "En escena usa solo: estudio, dia, noche, escritorio, calle.\n"
        "En accion usa solo: hablar, mirar_arriba, sorpresa, investigar, celebrar.\n"
        "Si tipo_ui es vs, pon en tarjeta_sub: Opcion1 vs Opcion2."
    )

    escenas_def = ["estudio", "escritorio", "noche", "dia", "calle"]
    ui_def = ["ficha", "notificacion", "polaroid", "vs"]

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
                for idx, item in enumerate(lista[:16]):
                    if isinstance(item, dict):
                        narr = item.get("narracion") or item.get("text")
                        if narr and len(str(narr).split()) >= 6:
                            esc = str(item.get("escena") or escenas_def[idx % len(escenas_def)]).lower()
                            if esc not in escenas_def:
                                esc = escenas_def[idx % len(escenas_def)]
                            escenas.append({
                                "narracion": str(narr).strip(),
                                "etiqueta_sup": str(item.get("etiqueta_sup") or f"PASO {idx + 1}").upper()[:14],
                                "tarjeta_titulo": str(item.get("tarjeta_titulo") or "DATO CLAVE").upper()[:18],
                                "tarjeta_sub": str(item.get("tarjeta_sub") or "Historia real")[:24],
                                "tipo_ui": str(item.get("tipo_ui") or ui_def[idx % len(ui_def)]).lower(),
                                "escena": esc,
                                "accion": str(item.get("accion") or "hablar").lower()
                            })
                if len(escenas) >= 12:
                    return escenas
        except Exception:
            time.sleep(1.5)

    # Respaldo largo de 16 escenas (~225 palabras = ~60 segundos) si la API externa tarda
    t_low = tema.lower()
    if "videojuego" in t_low or "30" in t_low or "joven" in t_low:
        return [
            {"narracion": "Este es Nacho y pasaba catorce horas al dia frente a la pantalla jugando videojuegos sin parar.", "etiqueta_sup": "DIA 0", "tarjeta_titulo": "14 HORAS AL DIA", "tarjeta_sub": "Cero vida fuera de casa", "tipo_ui": "ficha", "escena": "estudio", "accion": "hablar"},
            {"narracion": "Dormia a las cinco de la manana, comia frente al teclado y habia dejado sus estudios.", "etiqueta_sup": "EL PROBLEMA", "tarjeta_titulo": "RUTINA DESTRUIDA", "tarjeta_sub": "Sin sueno ni energia", "tipo_ui": "notificacion", "escena": "noche", "accion": "mirar_arriba"},
            {"narracion": "Todo cambio una noche cuando miro su cuenta bancaria y vio que tenia cero ahorros reales.", "etiqueta_sup": "EL GOLPE", "tarjeta_titulo": "SALDO: $0.00", "tarjeta_sub": "Alerta de realidad", "tipo_ui": "notificacion", "escena": "escritorio", "accion": "sorpresa"},
            {"narracion": "Ese mismo dia tomo una decision radical: desconectar la consola y guardarla en una caja por treinta dias.", "etiqueta_sup": "DIA 1", "tarjeta_titulo": "RETO 30 DIAS", "tarjeta_sub": "CONSOLA vs DISCIPLINA", "tipo_ui": "vs", "escena": "estudio", "accion": "hablar"},
            {"narracion": "Los primeros tres dias fueron un infierno porque su cerebro le pedia dopamina rapida cada cinco minutos.", "etiqueta_sup": "DIA 3", "tarjeta_titulo": "ABSTINENCIA", "tarjeta_sub": "Ansiedad por jugar", "tipo_ui": "ficha", "escena": "noche", "accion": "sorpresa"},
            {"narracion": "Para no recaer reemplazo las horas de pantalla por caminar una hora todas las mananas al salir el sol.", "etiqueta_sup": "DIA 5", "tarjeta_titulo": "NUEVO HABITO", "tarjeta_sub": "1 hora de caminata", "tipo_ui": "polaroid", "escena": "dia", "accion": "hablar"},
            {"narracion": "Al llegar al dia diez su mente estaba mucho mas despejada y por fin podia concentrarse sin distraerse.", "etiqueta_sup": "DIA 10", "tarjeta_titulo": "MENTE CLARA", "tarjeta_sub": "Enfoque recuperado", "tipo_ui": "ficha", "escena": "escritorio", "accion": "investigar"},
            {"narracion": "En la segunda semana empezo a estudiar habilidades digitales dos horas cada tarde con total disciplina.", "etiqueta_sup": "DIA 14", "tarjeta_titulo": "2 HORAS DIARIAS", "tarjeta_sub": "Aprendiendo habilidades", "tipo_ui": "notificacion", "escena": "escritorio", "accion": "hablar"},
            {"narracion": "Por primera vez en dos anos volvio a salir con sus amigos reales en lugar de hablar por microfono.", "etiqueta_sup": "DIA 18", "tarjeta_titulo": "VIDA SOCIAL", "tarjeta_sub": "PANTALLA vs AMIGOS", "tipo_ui": "vs", "escena": "calle", "accion": "celebrar"},
            {"narracion": "Al llegar al dia veinte noto que dormia ocho horas seguidas y se levantaba con energia real.", "etiqueta_sup": "DIA 20", "tarjeta_titulo": "ENERGIA AL 100%", "tarjeta_sub": "Sueno reparador", "tipo_ui": "ficha", "escena": "dia", "accion": "hablar"},
            {"narracion": "En el dia veinticuatro consiguio su primer cliente aplicando lo que habia practicado durante esas tres semanas.", "etiqueta_sup": "DIA 24", "tarjeta_titulo": "PRIMER INGRESO", "tarjeta_sub": "Trabajo real conseguido", "tipo_ui": "notificacion", "escena": "escritorio", "accion": "mirar_arriba"},
            {"narracion": "Cuando cumplio los treinta dias abrio la caja donde habia guardado los controles y ya no sintio ganas.", "etiqueta_sup": "DIA 30", "tarjeta_titulo": "PRUEBA SUPERADA", "tarjeta_sub": "Habito eliminado", "tipo_ui": "polaroid", "escena": "estudio", "accion": "investigar"},
            {"narracion": "No es que jugar sea malo, sino que usar los videojuegos para escapar te roba tu propio futuro.", "etiqueta_sup": "LA CLAVE", "tarjeta_titulo": "CONTROLA TU TIEMPO", "tarjeta_sub": "JUEGO vs PROGRESO", "tipo_ui": "vs", "escena": "dia", "accion": "hablar"},
            {"narracion": "En solo un mes paso de estar encerrado sin rumbo a tener salud, proyectos y ingresos propios.", "etiqueta_sup": "RESULTADO", "tarjeta_titulo": "CAMBIO EN 30 DIAS", "tarjeta_sub": "100% comprobado", "tipo_ui": "ficha", "escena": "calle", "accion": "celebrar"},
            {"narracion": "A veces solo necesitas apagar la pantalla treinta dias para darte cuenta de todo lo que puedes lograr.", "etiqueta_sup": "REFLEXION", "tarjeta_titulo": "TU TURNO AHORA", "tarjeta_sub": "Empieza hoy mismo", "tipo_ui": "notificacion", "escena": "dia", "accion": "hablar"},
            {"narracion": "Comenta si te atreverias a hacer este reto de treinta dias y sigueme para mas historias reales.", "etiqueta_sup": "FINAL", "tarjeta_titulo": "¿TE ATREVES?", "tarjeta_sub": "SI vs NO", "tipo_ui": "vs", "escena": "estudio", "accion": "celebrar"}
        ]

    return [
        {"narracion": f"Hoy vas a conocer toda la verdad detras de {tema} contada paso a paso y sin filtros.", "etiqueta_sup": "INICIO", "tarjeta_titulo": "CASO COMPLETO", "tarjeta_sub": tema[:22], "tipo_ui": "ficha", "escena": "estudio", "accion": "hablar"},
        {"narracion": "Para entender como empezo todo tenemos que revisar los primeros registros oficiales que salieron a la luz.", "etiqueta_sup": "ORIGEN", "tarjeta_titulo": "PRIMEROS DATOS", "tarjeta_sub": "Archivos verificados", "tipo_ui": "notificacion", "escena": "escritorio", "accion": "mirar_arriba"},
        {"narracion": "En un principio los expertos pensaban que se trataba de una simple coincidencia sin mayor importancia.", "etiqueta_sup": "FASE 1", "tarjeta_titulo": "PRIMERA TEORIA", "tarjeta_sub": "Lo que se creia", "tipo_ui": "polaroid", "escena": "dia", "accion": "hablar"},
        {"narracion": "Sin embargo cuando analizaron las pruebas con calma descubrieron detalles que nadie podia explicar.", "etiqueta_sup": "HALLAZGO", "tarjeta_titulo": "DATO OCULTO", "tarjeta_sub": "TEORIA vs PRUEBAS", "tipo_ui": "vs", "escena": "escritorio", "accion": "investigar"},
        {"narracion": "Cada testigo coincidia exactamente en el mismo punto clave aunque estaban a kilometros de distancia.", "etiqueta_sup": "TESTIGOS", "tarjeta_titulo": "COINCIDENCIA EXACTA", "tarjeta_sub": "100% documentado", "tipo_ui": "ficha", "escena": "calle", "accion": "sorpresa"},
        {"narracion": "Los documentos muestran que hubo un momento critico donde todo cambio en cuestion de pocas horas.", "etiqueta_sup": "PUNTO CLAVE", "tarjeta_titulo": "CAMBIO BRUSCO", "tarjeta_sub": "Momento decisivo", "tipo_ui": "notificacion", "escena": "noche", "accion": "mirar_arriba"},
        {"narracion": "A partir de ese instante surgieron dos versiones completamente opuestas sobre lo que realmente sucedio.", "etiqueta_sup": "EL DEBATE", "tarjeta_titulo": "DOS VERSIONES", "tarjeta_sub": "OFICIAL vs REAL", "tipo_ui": "vs", "escena": "estudio", "accion": "hablar"},
        {"narracion": "La version oficial intentaba cerrar el caso rapido pero dejaba demasiadas preguntas sin respuesta.", "etiqueta_sup": "VERSION 1", "tarjeta_titulo": "EXPLICACION OFICIAL", "tarjeta_sub": "Dudas sin resolver", "tipo_ui": "ficha", "escena": "escritorio", "accion": "investigar"},
        {"narracion": "Mientras tanto los investigadores independientes encontraron patrones que se repetian una y otra vez.", "etiqueta_sup": "VERSION 2", "tarjeta_titulo": "NUEVAS PISTAS", "tarjeta_sub": "Patron repetido", "tipo_ui": "polaroid", "escena": "noche", "accion": "investigar"},
        {"narracion": "Cuando compararon los resultados anteriores con los nuevos datos el panorama completo cobro sentido.", "etiqueta_sup": "CONEXION", "tarjeta_titulo": "TODO ENCAJA", "tarjeta_sub": "Piezas unidas", "tipo_ui": "notificacion", "escena": "escritorio", "accion": "sorpresa"},
        {"narracion": "Lo mas sorprendente es que este fenomeno sigue teniendo impacto directo hoy en dia.", "etiqueta_sup": "ACTUALIDAD", "tarjeta_titulo": "SIGUE VIGENTE", "tarjeta_sub": "Impacto actual", "tipo_ui": "ficha", "escena": "dia", "accion": "hablar"},
        {"narracion": "Pocas personas se detienen a analizar los hechos completos antes de sacar conclusiones rapidas.", "etiqueta_sup": "ANALISIS", "tarjeta_titulo": "MIRA LOS DATOS", "tarjeta_sub": "MITO vs REALIDAD", "tipo_ui": "vs", "escena": "estudio", "accion": "hablar"},
        {"narracion": "Al revisar toda la cronologia queda claro cual fue el verdadero motivo detras de este suceso.", "etiqueta_sup": "VERDAD", "tarjeta_titulo": "MOTIVO REAL", "tarjeta_sub": "Confirmado", "tipo_ui": "polaroid", "escena": "calle", "accion": "celebrar"},
        {"narracion": "Este caso demuestra lo importante que es cuestionar lo que nos cuentan a primera vista.", "etiqueta_sup": "LECCION", "tarjeta_titulo": "NADA ES CASUAL", "tarjeta_sub": "Siempre investiga", "tipo_ui": "ficha", "escena": "dia", "accion": "hablar"},
        {"narracion": "Ahora que conoces la historia completa de principio a fin tienes todos los datos sobre la mesa.", "etiqueta_sup": "RESUMEN", "tarjeta_titulo": "HISTORIA COMPLETA", "tarjeta_sub": "De principio a fin", "tipo_ui": "notificacion", "escena": "estudio", "accion": "celebrar"},
        {"narracion": "Comenta cual fue la parte que mas te sorprendio y sigueme para ver el proximo video.", "etiqueta_sup": "FINAL", "tarjeta_titulo": "COMENTA ABAJO", "tarjeta_sub": "COMENTA vs SIGUE", "tipo_ui": "vs", "escena": "estudio", "accion": "celebrar"}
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


def dibujar_personaje_nacho_style(d, px, py, t_norm, accion="hablar"):
    fase = t_norm * 2 * math.pi
    respiracion = math.sin(fase) * 4.0
    balanceo = math.sin(fase * 0.5) * 4.0
    py_c = int(py - abs(respiracion))
    px_c = int(px + balanceo)

    piel = (236, 186, 148)
    sudadera = (74, 128, 68)
    pantalon = (158, 164, 174)

    _, pie1 = dibujar_extremidad(d, px_c - 22, py_c + 82, 92 + math.sin(fase) * 3, 46, -2, 46, 18, pantalon)
    _, pie2 = dibujar_extremidad(d, px_c + 22, py_c + 82, 88 - math.sin(fase) * 3, 46, 2, 46, 18, pantalon)
    d.pieslice([pie1[0] - 24, pie1[1] - 10, pie1[0] + 18, pie1[1] + 16], start=180, end=360, fill=(42, 42, 46), outline=(22, 22, 22), width=4)
    d.pieslice([pie2[0] - 18, pie2[1] - 10, pie2[0] + 24, pie2[1] + 16], start=180, end=360, fill=(42, 42, 46), outline=(22, 22, 22), width=4)

    d.rounded_rectangle([px_c - 48, py_c - 28, px_c + 48, py_c + 88], radius=22, fill=sudadera, outline=(22, 22, 22), width=4)
    d.rounded_rectangle([px_c - 30, py_c + 34, px_c + 30, py_c + 78], radius=10, fill=(64, 114, 58), outline=(22, 22, 22), width=3)
    d.line([px_c - 12, py_c - 24, px_c - 12, py_c + 12], fill=(22, 22, 22), width=3)
    d.line([px_c + 12, py_c - 24, px_c + 12, py_c + 12], fill=(22, 22, 22), width=3)

    h_izq = (px_c - 44, py_c - 10)
    h_der = (px_c + 44, py_c - 10)

    if accion == "mirar_arriba":
        b1_a1, b1_a2 = 105 + math.sin(fase) * 6, -45
        b2_a1, b2_a2 = 25 + math.sin(fase) * 4, -85
    elif accion == "investigar":
        b1_a1, b1_a2 = 115, -55
        b2_a1, b2_a2 = -15 + math.sin(fase) * 12, -55
    elif accion == "sorpresa":
        b1_a1, b1_a2 = -135 + math.sin(fase) * 8, 50
        b2_a1, b2_a2 = -45 - math.sin(fase) * 8, -50
    elif accion == "celebrar":
        b1_a1, b1_a2 = -140 + math.sin(fase) * 14, 25
        b2_a1, b2_a2 = -40 - math.sin(fase) * 14, -25
    else:
        b1_a1, b1_a2 = 112 + math.sin(fase) * 16, -65 - math.cos(fase) * 14
        b2_a1, b2_a2 = 42 - math.sin(fase) * 18, -72 + math.cos(fase) * 14

    _, m_izq = dibujar_extremidad(d, h_izq[0], h_izq[1], b1_a1, 44, b1_a2, 42, 15, sudadera)
    _, m_der = dibujar_extremidad(d, h_der[0], h_der[1], b2_a1, 44, b2_a2, 42, 15, sudadera)

    d.ellipse([m_izq[0] - 12, m_izq[1] - 12, m_izq[0] + 12, m_izq[1] + 12], fill=piel, outline=(22, 22, 22), width=3)
    d.ellipse([m_der[0] - 12, m_der[1] - 12, m_der[0] + 12, m_der[1] + 12], fill=piel, outline=(22, 22, 22), width=3)

    if accion == "mirar_arriba":
        mx, my = m_der[0], m_der[1] - 18
        d.rounded_rectangle([mx - 14, my - 24, mx + 14, my + 20], radius=5, fill=(220, 245, 255), outline=(22, 22, 22), width=3)
    elif accion == "investigar":
        lx, ly = m_der[0] + 18, m_der[1] - 24
        d.line([m_der[0], m_der[1], lx, ly], fill=(70, 48, 36), width=7)
        d.ellipse([lx - 20, ly - 34, lx + 20, ly + 6], fill=(185, 235, 255), outline=(35, 35, 35), width=5)

    hx = px_c + int(math.sin(fase * 0.5) * 3)
    hy = py_c - 78 + int(math.cos(fase) * 2.5)

    d.arc([hx - 48, hy - 50, hx + 48, hy + 10], start=180, end=360, fill=(215, 75, 115), width=9)
    d.ellipse([hx - 44, hy - 44, hx + 44, hy + 44], fill=piel, outline=(22, 22, 22), width=4)
    d.pieslice([hx - 43, hy - 46, hx + 43, hy + 2], start=180, end=360, fill=(92, 66, 48), outline=(22, 22, 22), width=3)
    d.rounded_rectangle([hx - 54, hy - 18, hx - 38, hy + 16], radius=8, fill=(55, 165, 185), outline=(22, 22, 22), width=3)
    d.rounded_rectangle([hx + 38, hy - 18, hx + 54, hy + 16], radius=8, fill=(55, 165, 185), outline=(22, 22, 22), width=3)

    ceja_y = -6 if accion in ("sorpresa", "mirar_arriba") else 0
    d.line([hx - 26, hy - 18 + ceja_y, hx - 8, hy - 20 + ceja_y], fill=(55, 38, 28), width=4)
    d.line([hx + 8, hy - 20 + ceja_y, hx + 26, hy - 18 + ceja_y], fill=(55, 38, 28), width=4)

    parpado = (0.88 < t_norm < 0.94)
    if parpado:
        d.line([hx - 25, hy - 6, hx - 7, hy - 6], fill=(22, 22, 22), width=4)
        d.line([hx + 7, hy - 6, hx + 25, hy - 6], fill=(22, 22, 22), width=4)
    else:
        d.ellipse([hx - 26, hy - 15, hx - 6, hy + 5], fill=(255, 255, 255), outline=(22, 22, 22), width=3)
        d.ellipse([hx + 6, hy - 15, hx + 26, hy + 5], fill=(255, 255, 255), outline=(22, 22, 22), width=3)
        dy_pup = -4 if accion == "mirar_arriba" else int(math.sin(fase) * 2)
        d.ellipse([hx - 19, hy - 9 + dy_pup, hx - 11, hy - 1 + dy_pup], fill=(22, 22, 22))
        d.ellipse([hx + 13, hy - 9 + dy_pup, hx + 21, hy - 1 + dy_pup], fill=(22, 22, 22))

    d.ellipse([hx - 10, hy - 1, hx + 10, hy + 14], fill=(215, 145, 118), outline=(22, 22, 22), width=3)

    ciclo_boca = int(t_norm * 16) % 4
    if ciclo_boca == 0:
        d.arc([hx - 12, hy + 15, hx + 12, hy + 25], start=10, end=170, fill=(22, 22, 22), width=3)
    elif ciclo_boca == 1:
        d.ellipse([hx - 7, hy + 16, hx + 7, hy + 24], fill=(175, 65, 65), outline=(22, 22, 22), width=2)
    elif ciclo_boca == 2:
        d.line([hx - 10, hy + 19, hx + 10, hy + 19], fill=(22, 22, 22), width=3)
    else:
        d.ellipse([hx - 9, hy + 15, hx + 9, hy + 24], fill=(175, 65, 65), outline=(22, 22, 22), width=2)


def dibujar_ui_superpuesta(d, w, h, esc, t_norm):
    ease = min(1.0, t_norm * 6.0)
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
        d.text((px1 + 105, py1 + 58), "?", fill=(250, 208, 52), font=cargar_fuente(58))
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
    tipo_escena = esc.get("escena", "estudio")

    img = Image.new("RGB", (w, h), (56, 64, 78))
    d = ImageDraw.Draw(img)

    if tipo_escena == "dia":
        # Escenario exterior diurno limpio con cielo azul, sol y parque
        d.rectangle([0, 0, w, h], fill=(135, 198, 245))
        d.ellipse([405, 85, 485, 165], fill=(252, 216, 68), outline=(22, 22, 22), width=3)
        d.pieslice([-60, 560, 310, 770], start=180, end=360, fill=(92, 178, 86), outline=(22, 22, 22), width=4)
        d.pieslice([230, 540, 600, 770], start=180, end=360, fill=(76, 158, 72), outline=(22, 22, 22), width=4)
        d.rectangle([0, 710, w, h], fill=(214, 188, 146))
        d.line([0, 710, w, 710], fill=(22, 22, 22), width=4)

    elif tipo_escena == "noche":
        # Escenario nocturno limpio con luna y colinas
        d.rectangle([0, 0, w, h], fill=(24, 30, 52))
        d.ellipse([415, 85, 475, 145], fill=(248, 242, 198))
        for st in range(16):
            sx = (st * 83) % w
            sy = (st * 59) % 440
            d.ellipse([sx - 2, sy - 2, sx + 2, sy + 2], fill=(250, 245, 200))
        d.pieslice([-60, 540, 320, 780], start=180, end=360, fill=(38, 48, 82), outline=(22, 22, 22), width=4)
        d.pieslice([220, 510, 600, 780], start=180, end=360, fill=(30, 38, 68), outline=(22, 22, 22), width=4)
        d.rectangle([0, 710, w, h], fill=(44, 54, 80))
        d.line([0, 710, w, 710], fill=(22, 22, 22), width=4)

    elif tipo_escena == "escritorio":
        # Oficina / escritorio de trabajo limpio con reloj y monitor
        d.rectangle([0, 0, w, h], fill=(74, 84, 102))
        d.ellipse([65, 250, 165, 350], fill=(248, 248, 248), outline=(22, 22, 22), width=4)
        d.line([115, 300, 115, 268], fill=(22, 22, 22), width=4)
        d.line([115, 300, 142, 300], fill=(215, 45, 45), width=4)
        d.rectangle([340, 490, 510, 620], fill=(26, 32, 44), outline=(22, 22, 22), width=4)
        d.rectangle([356, 506, 494, 604], fill=(52, 148, 215))
        d.rectangle([0, 710, w, h], fill=(118, 86, 62))
        d.line([0, 710, w, 710], fill=(22, 22, 22), width=4)

    elif tipo_escena == "calle":
        # Escenario urbano limpio
        d.rectangle([0, 0, w, h], fill=(155, 205, 238))
        d.rectangle([35, 340, 175, 710], fill=(185, 192, 204), outline=(22, 22, 22), width=4)
        d.rectangle([365, 380, 505, 710], fill=(168, 176, 190), outline=(22, 22, 22), width=4)
        d.rectangle([0, 710, w, h], fill=(86, 92, 102))
        d.line([0, 710, w, 710], fill=(22, 22, 22), width=4)

    else:
        # Habitación / estudio principal estilo @nacho.glowup
        d.rectangle([0, 0, w, h], fill=(56, 64, 78))
        d.rectangle([42, 240, 210, 455], fill=(24, 32, 52), outline=(22, 22, 22), width=4)
        d.ellipse([145, 275, 175, 305], fill=(245, 240, 195))
        d.rectangle([345, 495, 515, 625], fill=(22, 26, 36), outline=(22, 22, 22), width=4)
        for bi in range(6):
            bh = 25 + int(abs(math.sin(t_norm * 10 + bi * 1.1)) * 75)
            col_b = (65, 215, 185) if bi % 2 == 0 else (235, 85, 115)
            d.rectangle([362 + bi * 23, 608 - bh, 378 + bi * 23, 608], fill=col_b)
        d.rectangle([0, 710, w, h], fill=(92, 68, 52))
        d.line([0, 710, w, 710], fill=(22, 22, 22), width=4)

    dibujar_personaje_nacho_style(d, 270, 615, t_norm, accion=esc.get("accion", "hablar"))
    dibujar_ui_superpuesta(d, w, h, esc, t_norm)

    img.save(ruta_destino, "JPEG", quality=86)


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
        asyncio.run(crear_audio(guion_completo, ruta_voz))

        probe = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", ruta_voz
        ]).decode().strip()
        duracion_total = float(probe)
        dur_escena = duracion_total / len(escenas)

        ruta_audio_mix = f"{work_dir}/audio_mix.m4a"
        generar_sfx_y_mezcla(ruta_voz, len(escenas), duracion_total, work_dir, ruta_audio_mix)

        ruta_srt = f"{work_dir}/subs.srt"
        generar_srt_tiktok(escenas, dur_escena, ruta_srt)

        clips = []
        frames_por_escena = 14
        for i, esc in enumerate(escenas):
            for f_num in range(frames_por_escena):
                f_path = f"{work_dir}/img_{i}_{f_num}.jpg"
                renderizar_fotograma_completo(f_path, esc, f_num, frames_por_escena)

            clip_path = f"{work_dir}/clip_{i}.mp4"
            fps_in = max(8, int(round(frames_por_escena / dur_escena)))
            ejecutar_ffmpeg([
                "ffmpeg", "-y", "-stream_loop", "-1", "-framerate", str(fps_in),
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
