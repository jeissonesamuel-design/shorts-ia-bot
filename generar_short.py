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
from PIL import Image, ImageDraw, ImageFont
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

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

ESQUEMA_PELICULA_25D = {
    "type": "OBJECT",
    "properties": {
        "titulo": {"type": "STRING"},
        "descripcion": {"type": "STRING"},
        "reparto": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "id": {"type": "STRING"},
                    "nombre_rol": {"type": "STRING"},
                    "color_piel": {"type": "STRING"},
                    "color_cabello": {"type": "STRING"},
                    "estilo_cabello": {"type": "STRING"},
                    "tipo_vestimenta": {"type": "STRING"},
                    "color_ropa_principal": {"type": "STRING"},
                    "color_ropa_secundaria": {"type": "STRING"},
                    "color_calzado": {"type": "STRING"},
                    "accesorio_cabeza": {"type": "STRING"}
                },
                "required": [
                    "id", "nombre_rol", "color_piel", "color_cabello", "estilo_cabello",
                    "tipo_vestimenta", "color_ropa_principal", "color_ropa_secundaria",
                    "color_calzado", "accesorio_cabeza"
                ]
            }
        },
        "escenas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "texto": {"type": "STRING"},
                    "entorno": {"type": "STRING"},
                    "momento_dia": {"type": "STRING"},
                    "actores": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "id_personaje": {"type": "STRING"},
                                "x": {"type": "NUMBER"},
                                "y_suelo": {"type": "NUMBER"},
                                "escala": {"type": "NUMBER"},
                                "mirando": {"type": "STRING"},
                                "accion": {"type": "STRING"},
                                "expresion": {"type": "STRING"},
                                "objeto_mano": {"type": "STRING"},
                                "hablando": {"type": "BOOLEAN"}
                            },
                            "required": [
                                "id_personaje", "x", "y_suelo", "escala",
                                "mirando", "accion", "expresion", "objeto_mano", "hablando"
                            ]
                        }
                    },
                    "movimiento_camara": {"type": "STRING"},
                    "sfx": {"type": "STRING"}
                },
                "required": ["texto", "entorno", "momento_dia", "actores", "movimiento_camara", "sfx"]
            }
        }
    },
    "required": ["titulo", "descripcion", "reparto", "escenas"]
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


def llamar_gemini(prompt, schema=None, timeout=75):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY no configurada en GitHub Secrets.")

    modelos = ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-3.8-flash"]
    ultimo_error = None

    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
        gen_cfg = {"temperature": 0.85, "maxOutputTokens": 12288}
        if schema:
            gen_cfg["responseMimeType"] = "application/json"
            gen_cfg["responseSchema"] = schema

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg
        }

        try:
            r = requests.post(url, json=payload, timeout=timeout)
            if r.status_code == 200:
                candidatos = r.json().get("candidates", [])
                if candidatos:
                    partes = candidatos[0].get("content", {}).get("parts", [])
                    texto = "".join(p.get("text", "") for p in partes).strip()
                    if texto:
                        return texto
            ultimo_error = f"HTTP {r.status_code} ({modelo}): {r.text[:180]}"
        except Exception as e:
            ultimo_error = f"{modelo}: {e}"

    raise RuntimeError(f"Fallo Gemini: {ultimo_error}")


def generar_tema_viral():
    cat = random.choice(CATEGORIAS_VIRALES)
    prompt = (
        f"Inventa UN solo tema narrativo viral y visual para un YouTube Short animado "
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


def parsear_hex(color_str, fallback=(70, 90, 130)):
    if not isinstance(color_str, str):
        return fallback
    s = color_str.strip().lstrip("#")
    if len(s) == 6:
        try:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), 255)
        except ValueError:
            return (*fallback, 255)
    return (*fallback, 255)


def generar_guion_pelicula(tema):
    entornos_validos = [
        "ciudad_avenida", "mansion_lujo", "mar_dividido", "desierto_antiguo",
        "bosque_misterioso", "oficina_moderna", "laboratorio_ciencia", "espacio_planeta", "templo_columnas"
    ]
    momentos_validos = ["dia", "atardecer", "noche"]
    acciones_validas = [
        "hablar_explicando", "caminar", "correr", "saltar",
        "senalar_adelante", "senalar_arriba", "sostener_objeto",
        "asustado", "pensando", "celebrar", "mirar_celular", "rendirse"
    ]
    expresiones_validas = ["neutral", "indiferente", "feliz", "sorprendido", "asustado", "enojado", "triste", "decidido"]
    estilos_cabello = ["corto", "largo", "despeinado", "barba_y_pelo", "calvo"]
    vestimentas = ["tunica_larga", "traje_formal", "chaqueta_aventurero", "armadura", "camisa_y_pantalon"]
    accesorios_cab = ["ninguno", "casco_espacial", "sombrero", "corona", "capucha", "gafas"]
    objetos_mano = ["ninguno", "celular", "linterna", "baston", "espada", "maletin", "pergamino", "antorcha", "lupa"]
    movimientos_cam = ["zoom_punch", "zoom_in", "zoom_out", "pan_izq", "pan_der"]

    prompt = (
        f"Eres director de animación híbrida 2.5D (escenarios 3D en Blender + personajes 2D expresivos).\n"
        f"Crea una historia cinematográfica con principio, desarrollo, clímax y cierre en bucle (~50 segundos, 135 a 155 palabras en total) sobre: '{tema}'.\n"
        f"Divide la historia en exactamente 9 escenas secuenciales (15 a 17 palabras por escena).\n\n"
        f"REGLAS OBLIGATORIAS DE REPARTO:\n"
        f"- Crea entre 2 y 3 personajes en 'reparto' con colores HEX realistas.\n"
        f"- 'estilo_cabello': uno de {estilos_cabello}.\n"
        f"- 'tipo_vestimenta': uno de {vestimentas}.\n"
        f"- 'accesorio_cabeza': uno de {accesorios_cab}.\n\n"
        f"REGLAS DE ESCENOGRAFÍA 3D:\n"
        f"- 'entorno': elige el escenario 3D más exacto de {entornos_validos}.\n"
        f"- 'momento_dia': elige entre {momentos_validos}.\n\n"
        f"REGLAS DE ACTORES Y ACTUACIÓN COHERENTE:\n"
        f"- Pon entre 1 y 3 actores en cada escena según lo que narra el texto.\n"
        f"- La 'expresion' y 'accion' DEBEN coincidir con la emoción real del texto (si ignoran a alguien, usa 'indiferente' y 'mirar_celular' o 'caminar', NUNCA 'feliz').\n"
        f"- 'x': entre 0.24 y 0.76. 'y_suelo': entre 0.74 y 0.80. 'escala': entre 0.90 y 1.15.\n"
        f"- 'mirando': 'derecha' o 'izquierda'.\n"
        f"- 'accion': uno de {acciones_validas}.\n"
        f"- 'expresion': uno de {expresiones_validas}.\n"
        f"- 'objeto_mano': uno de {objetos_mano}.\n"
        f"- Escena 1: 'movimiento_camara' = 'zoom_punch'. Escena 9: frase final en bucle con Escena 1."
    )

    data = None
    ultimo_err = None
    for intento in range(3):
        try:
            crudo = llamar_gemini(prompt, schema=ESQUEMA_PELICULA_25D, timeout=75)
            data = json.loads(crudo)
            if len(data.get("escenas", [])) >= 5 and len(data.get("reparto", [])) >= 1:
                break
        except Exception as e:
            ultimo_err = e
            print(f"Reintentando guion 2.5D ({intento + 1}/3): {e}")
            time.sleep(1.5)

    if not data or len(data.get("escenas", [])) < 5:
        raise RuntimeError(f"No se pudo generar el guion animado tras 3 intentos: {ultimo_err}")

    reparto_map = {}
    for idx_p, p in enumerate(data.get("reparto", [])):
        pid = p.get("id") or f"p{idx_p}"
        p["id"] = pid
        reparto_map[pid] = p

    escenas = data.get("escenas", [])[:9]
    for idx, esc in enumerate(escenas):
        if esc.get("movimiento_camara") not in movimientos_cam:
            esc["movimiento_camara"] = "zoom_punch" if idx == 0 else "zoom_in"
        if idx == 0:
            esc["movimiento_camara"] = "zoom_punch"
        if esc.get("entorno") not in entornos_validos:
            esc["entorno"] = "ciudad_avenida"
        if esc.get("momento_dia") not in momentos_validos:
            esc["momento_dia"] = "dia"
        if not esc.get("actores"):
            primer_id = next(iter(reparto_map.keys()))
            esc["actores"] = [{
                "id_personaje": primer_id, "x": 0.5, "y_suelo": 0.77, "escala": 1.0,
                "mirando": "derecha", "accion": "hablar_explicando", "expresion": "decidido",
                "objeto_mano": "ninguno", "hablando": True
            }]

    data["escenas"] = escenas
    data["reparto_map"] = reparto_map
    return data


def dibujar_objeto_en_mano(draw, mano_x, mano_y, dir_sign, objeto, t_anim):
    if not objeto or objeto == "ninguno":
        return
    contorno = (18, 20, 26, 255)
    if objeto == "celular":
        cx0 = mano_x - 14
        cy0 = mano_y - 32
        draw.rounded_rectangle([cx0, cy0, cx0 + 30, cy0 + 50], radius=6, fill=(30, 35, 45, 255), outline=contorno, width=4)
        draw.rectangle([cx0 + 5, cy0 + 6, cx0 + 25, cy0 + 42], fill=(140, 210, 255, 255))
    elif objeto == "linterna":
        lx1 = mano_x + dir_sign * 52
        draw.line([(mano_x, mano_y), (lx1, mano_y - 8)], fill=(55, 65, 80, 255), width=20)
        haz = [
            (lx1, mano_y - 16),
            (lx1 + dir_sign * 260, mano_y - 110),
            (lx1 + dir_sign * 260, mano_y + 95),
            (lx1, mano_y + 4)
        ]
        draw.polygon(haz, fill=(255, 245, 170, 140))
    elif objeto == "baston":
        top_x = mano_x + dir_sign * 16
        top_y = mano_y - 150
        bot_x = mano_x + dir_sign * 26
        bot_y = mano_y + 170
        draw.line([(top_x, top_y), (bot_x, bot_y)], fill=(110, 72, 38, 255), width=16)
        draw.arc([top_x - 26, top_y - 28, top_x + 26, top_y + 24], 180, 360, fill=(110, 72, 38, 255), width=14)
    elif objeto == "espada":
        emp_x = mano_x + dir_sign * 20
        emp_y = mano_y - 20
        punta_x = mano_x + dir_sign * 150
        punta_y = mano_y - 150
        draw.line([(mano_x, mano_y), (punta_x, punta_y)], fill=(215, 225, 238, 255), width=16)
        draw.line([(emp_x - dir_sign * 20, emp_y - 20), (emp_x + dir_sign * 20, emp_y + 20)], fill=(215, 175, 55, 255), width=14)
    elif objeto == "antorcha":
        top_x = mano_x + dir_sign * 18
        top_y = mano_y - 85
        draw.line([(mano_x, mano_y + 28), (top_x, top_y)], fill=(105, 68, 34, 255), width=16)
        llama_r = 25 + math.sin(t_anim * 18.0) * 6
        draw.ellipse([top_x - llama_r, top_y - llama_r * 1.4, top_x + llama_r, top_y + llama_r * 0.4], fill=(255, 130, 25, 255))
        draw.ellipse([top_x - llama_r * 0.55, top_y - llama_r * 0.9, top_x + llama_r * 0.55, top_y + llama_r * 0.2], fill=(255, 225, 75, 255))
    elif objeto == "maletin":
        mx0 = mano_x - 42
        my0 = mano_y + 12
        draw.rounded_rectangle([mx0, my0, mx0 + 84, my0 + 60], radius=10, fill=(88, 56, 36, 255), outline=contorno, width=5)
        draw.line([(mx0 + 24, my0), (mx0 + 60, my0)], fill=contorno, width=6)
    elif objeto == "pergamino":
        draw.rounded_rectangle([mano_x - 16, mano_y - 48, mano_x + 26, mano_y + 48], radius=10, fill=(242, 226, 188, 255), outline=contorno, width=4)
    elif objeto == "lupa":
        lx = mano_x + dir_sign * 48
        ly = mano_y - 42
        draw.line([(mano_x, mano_y), (lx, ly)], fill=(70, 50, 35, 255), width=12)
        draw.ellipse([lx - 28, ly - 28, lx + 28, ly + 28], fill=(205, 238, 255, 210), outline=(45, 52, 65, 255), width=7)


def renderizar_card_personaje_rgba(info_p, actor, t_anim, voz_activa=True):
    # Lienzo RGBA limpio para montar sobre tarjeta 3D en Blender
    cw, ch = 900, 1100
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    mirando = actor.get("mirando", "derecha")
    dir_sign = 1 if mirando == "derecha" else -1
    accion = actor.get("accion", "hablar_explicando")
    expresion = actor.get("expresion", "neutral")
    objeto_mano = actor.get("objeto_mano", "ninguno")
    hablando = bool(actor.get("hablando", True)) and voz_activa

    col_piel = parsear_hex(info_p.get("color_piel"), (240, 198, 168))
    col_pelo = parsear_hex(info_p.get("color_cabello"), (45, 34, 28))
    estilo_pelo = info_p.get("estilo_cabello", "corto")
    vestimenta = info_p.get("tipo_vestimenta", "chaqueta_aventurero")
    col_ropa1 = parsear_hex(info_p.get("color_ropa_principal"), (52, 92, 155))
    col_ropa2 = parsear_hex(info_p.get("color_ropa_secundaria"), (36, 44, 58))
    col_zapato = parsear_hex(info_p.get("color_calzado"), (42, 34, 30))
    accesorio = info_p.get("accesorio_cabeza", "ninguno")

    contorno = (18, 20, 26, 255)
    suelo_y = ch - 35
    desplaz_x = 0.0
    rebote_y = 0.0
    inclinacion = dir_sign * 7.0
    inclinacion_cabeza_y = 0.0

    if accion == "caminar":
        desplaz_x = dir_sign * math.sin(t_anim * 2.0) * 55
        rebote_y = -abs(math.sin(t_anim * 6.5)) * 16
        inclinacion = dir_sign * 14.0
    elif accion == "correr":
        desplaz_x = dir_sign * math.sin(t_anim * 3.2) * 95
        rebote_y = -abs(math.sin(t_anim * 12.0)) * 32
        inclinacion = dir_sign * 26.0
    elif accion == "saltar":
        rebote_y = -abs(math.sin(t_anim * 5.0)) * 85
    elif accion == "asustado":
        desplaz_x = math.sin(t_anim * 32.0) * 9
    elif accion == "rendirse" or expresion == "triste":
        inclinacion = dir_sign * 18.0
        inclinacion_cabeza_y = 18.0
    else:
        rebote_y = math.sin(t_anim * 3.5) * 6

    cx = cw * 0.5 + desplaz_x
    cy_cadera = suelo_y - 245 + rebote_y

    # Piernas
    ciclo = 0.0
    if accion == "caminar":
        ciclo = math.sin(t_anim * 6.5) * 0.45
    elif accion == "correr":
        ciclo = math.sin(t_anim * 12.0) * 0.80

    for mult in (-1, 1):
        ang = ciclo * mult
        cad_x = cx + mult * 24
        rod_x = cad_x + math.sin(ang) * 112
        rod_y = cy_cadera + math.cos(ang) * 112
        pie_x = rod_x + (math.sin(ang) - dir_sign * 0.12) * 110
        pie_y = min(suelo_y, rod_y + math.cos(ang) * 112)

        if vestimenta != "tunica_larga":
            draw.line([(cad_x, cy_cadera), (rod_x, rod_y)], fill=contorno, width=42)
            draw.line([(cad_x, cy_cadera), (rod_x, rod_y)], fill=col_ropa2, width=30)
            draw.line([(rod_x, rod_y), (pie_x, pie_y)], fill=contorno, width=38)
            draw.line([(rod_x, rod_y), (pie_x, pie_y)], fill=col_ropa2, width=26)

        z_x0 = pie_x - (20 if dir_sign == 1 else 54)
        z_x1 = pie_x + (54 if dir_sign == 1 else 20)
        draw.rounded_rectangle([z_x0, pie_y - 18, z_x1, pie_y + 18], radius=14, fill=col_zapato, outline=contorno, width=6)

    # Torso y vestimenta
    hombro_x = cx + inclinacion
    hombro_y = cy_cadera - 220

    if vestimenta == "tunica_larga":
        tunica_pts = [
            (hombro_x - 66, hombro_y),
            (hombro_x + 66, hombro_y),
            (cx + 98, suelo_y - 18),
            (cx - 98, suelo_y - 18),
        ]
        draw.polygon(tunica_pts, fill=col_ropa1, outline=contorno)
        draw.rectangle([cx - 68, cy_cadera - 18, cx + 68, cy_cadera + 18], fill=col_ropa2, outline=contorno, width=5)
    else:
        torso_pts = [
            (hombro_x - 68, hombro_y),
            (hombro_x + 68, hombro_y),
            (cx + 54, cy_cadera + 18),
            (cx - 54, cy_cadera + 18),
        ]
        draw.polygon(torso_pts, fill=col_ropa1, outline=contorno)
        draw.polygon([
            (hombro_x - 22, hombro_y),
            (hombro_x + 22, hombro_y),
            (hombro_x, hombro_y + 48)
        ], fill=(242, 245, 250, 255), outline=contorno)
        draw.rectangle([cx - 54, cy_cadera - 10, cx + 54, cy_cadera + 18], fill=(32, 28, 26, 255), outline=contorno, width=5)

    # Brazos articulados
    for mult in (-1, 1):
        es_brazo_principal = (mult == dir_sign)
        hom_x = hombro_x + mult * 60
        hom_y = hombro_y + 24

        if es_brazo_principal and (accion == "mirar_celular" or objeto_mano == "celular"):
            codo_x = hom_x + dir_sign * 38
            codo_y = hom_y + 54
            mano_x = codo_x + dir_sign * 50
            mano_y = codo_y - 24
        elif es_brazo_principal and objeto_mano != "ninguno":
            codo_x = hom_x + dir_sign * 62
            codo_y = hom_y + 42
            mano_x = codo_x + dir_sign * 65
            mano_y = codo_y - 20 + math.sin(t_anim * 5.0) * 7
        elif accion == "celebrar":
            codo_x = hom_x + mult * 60
            codo_y = hom_y - 74 + math.sin(t_anim * 8.0) * 14
            mano_x = codo_x + mult * 26
            mano_y = codo_y - 88
        elif accion == "senalar_adelante" and es_brazo_principal:
            codo_x = hom_x + dir_sign * 88
            codo_y = hom_y - 6
            mano_x = codo_x + dir_sign * 92
            mano_y = codo_y - 12
        elif accion == "senalar_arriba" and es_brazo_principal:
            codo_x = hom_x + dir_sign * 74
            codo_y = hom_y - 62
            mano_x = codo_x + dir_sign * 60
            mano_y = codo_y - 82
        elif accion == "pensando" and es_brazo_principal:
            codo_x = hom_x + dir_sign * 60
            codo_y = hom_y + 26
            mano_x = hombro_x + dir_sign * 20
            mano_y = hombro_y - 36
        elif accion == "asustado":
            codo_x = hom_x + mult * 42
            codo_y = hom_y - 32
            mano_x = hombro_x + mult * 38
            mano_y = hombro_y - 72
        elif accion in ("caminar", "correr"):
            osc = math.sin(t_anim * (12.0 if accion == "correr" else 6.5)) * (-mult) * 65
            codo_x = hom_x + osc * 0.55
            codo_y = hom_y + 72
            mano_x = codo_x + osc * 0.55
            mano_y = codo_y + 62
        else:
            gesto = math.sin(t_anim * 5.5 + mult * 1.5) * 24
            codo_x = hom_x + mult * 38
            codo_y = hom_y + 62
            mano_x = codo_x + mult * 30
            mano_y = codo_y - 12 + gesto

        draw.line([(hom_x, hom_y), (codo_x, codo_y)], fill=contorno, width=36)
        draw.line([(hom_x, hom_y), (codo_x, codo_y)], fill=col_ropa1, width=25)
        draw.line([(codo_x, codo_y), (mano_x, mano_y)], fill=contorno, width=30)
        draw.line([(codo_x, codo_y), (mano_x, mano_y)], fill=col_piel, width=21)
        draw.ellipse([mano_x - 18, mano_y - 18, mano_x + 18, mano_y + 18], fill=col_piel, outline=contorno, width=5)

        if es_brazo_principal and objeto_mano != "ninguno":
            dibujar_objeto_en_mano(draw, mano_x, mano_y, dir_sign, objeto_mano, t_anim)

    # Cuello y cabeza
    cab_r = 92
    cab_x = hombro_x + dir_sign * 8
    cab_y = hombro_y - cab_r - 18 + inclinacion_cabeza_y
    draw.rectangle([hombro_x - 20, hombro_y - 32, hombro_x + 20, hombro_y + 10], fill=col_piel, outline=contorno, width=5)

    if estilo_pelo == "largo":
        draw.rounded_rectangle([cab_x - cab_r * 1.12, cab_y - cab_r * 0.4, cab_x + cab_r * 1.12, cab_y + cab_r * 1.25], radius=38, fill=col_pelo, outline=contorno, width=6)

    draw.ellipse([cab_x - cab_r, cab_y - cab_r, cab_x + cab_r, cab_y + cab_r], fill=col_piel, outline=contorno, width=8)

    if estilo_pelo in ("corto", "largo", "despeinado", "barba_y_pelo"):
        draw.pieslice([cab_x - cab_r * 1.03, cab_y - cab_r * 1.08, cab_x + cab_r * 1.03, cab_y + cab_r * 0.25], start=185, end=355, fill=col_pelo, outline=contorno, width=6)
    if estilo_pelo == "barba_y_pelo":
        draw.pieslice([cab_x - cab_r * 0.92, cab_y + cab_r * 0.05, cab_x + cab_r * 0.92, cab_y + cab_r * 1.08], start=10, end=170, fill=col_pelo, outline=contorno, width=6)

    # Ojos y expresión
    desp_mirada = dir_sign * 15
    ojo_y = cab_y - 10 + (10 if accion == "mirar_celular" else 0)
    for mult in (-1, 1):
        ox = cab_x + mult * 31 + desp_mirada
        r_ojo = 16 if expresion in ("sorprendido", "asustado") else 13
        draw.ellipse([ox - r_ojo, ojo_y - r_ojo, ox + r_ojo, ojo_y + r_ojo], fill=(255, 255, 255, 255), outline=contorno, width=4)
        draw.ellipse([ox + dir_sign * 3 - 6, ojo_y - 6, ox + dir_sign * 3 + 7, ojo_y + 6], fill=contorno)

        if expresion == "enojado":
            draw.line([(ox - 18, ojo_y - 24 + mult * 7), (ox + 18, ojo_y - 24 - mult * 7)], fill=contorno, width=7)
        elif expresion in ("triste", "asustado"):
            draw.line([(ox - 18, ojo_y - 20 - mult * 6), (ox + 18, ojo_y - 20 + mult * 6)], fill=contorno, width=6)
        else:
            draw.line([(ox - 16, ojo_y - 22), (ox + 16, ojo_y - 22)], fill=contorno, width=6)

    # Boca
    boca_x = cab_x + desp_mirada
    boca_y = cab_y + 38
    apertura = abs(math.sin(t_anim * 16.0)) * 18 if hablando else 4
    if expresion in ("sorprendido", "asustado"):
        draw.ellipse([boca_x - 18, boca_y - 16, boca_x + 18, boca_y + 18], fill=(155, 38, 48, 255), outline=contorno, width=6)
    elif apertura > 6:
        draw.ellipse([boca_x - 24, boca_y - apertura * 0.5, boca_x + 24, boca_y + apertura], fill=(175, 42, 52, 255), outline=contorno, width=6)
    elif expresion == "feliz":
        draw.arc([boca_x - 26, boca_y - 12, boca_x + 26, boca_y + 16], 10, 170, fill=contorno, width=7)
    elif expresion in ("triste", "enojado"):
        draw.arc([boca_x - 26, boca_y + 4, boca_x + 26, boca_y + 26], 190, 350, fill=contorno, width=7)
    else:
        draw.line([(boca_x - 22, boca_y + 4), (boca_x + 22, boca_y + 4)], fill=contorno, width=7)

    # Accesorio cabeza
    if accesorio == "casco_espacial":
        draw.ellipse([cab_x - cab_r * 1.25, cab_y - cab_r * 1.25, cab_x + cab_r * 1.25, cab_y + cab_r * 1.25], outline=(210, 240, 255, 255), width=10)
    elif accesorio == "corona":
        pts_c = [
            (cab_x - 58, cab_y - cab_r + 10),
            (cab_x - 64, cab_y - cab_r - 48),
            (cab_x - 24, cab_y - cab_r - 18),
            (cab_x, cab_y - cab_r - 60),
            (cab_x + 24, cab_y - cab_r - 18),
            (cab_x + 64, cab_y - cab_r - 48),
            (cab_x + 58, cab_y - cab_r + 10),
        ]
        draw.polygon(pts_c, fill=(255, 210, 40, 255), outline=contorno)
    elif accesorio == "sombrero":
        draw.ellipse([cab_x - 118, cab_y - cab_r - 10, cab_x + 118, cab_y - cab_r + 20], fill=(72, 52, 36, 255), outline=contorno, width=6)
        draw.rounded_rectangle([cab_x - 68, cab_y - cab_r - 70, cab_x + 68, cab_y - cab_r + 6], radius=16, fill=(72, 52, 36, 255), outline=contorno, width=6)
    elif accesorio == "gafas":
        draw.rectangle([boca_x - 58, ojo_y - 18, boca_x - 8, ojo_y + 18], fill=(20, 25, 35, 255), outline=(215, 185, 65, 255), width=6)
        draw.rectangle([boca_x + 8, ojo_y - 18, boca_x + 58, ojo_y + 18], fill=(20, 25, 35, 255), outline=(215, 185, 65, 255), width=6)

    return img


def cargar_fuente(tam):
    for r in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    ):
        if os.path.exists(r):
            try:
                return ImageFont.truetype(r, tam)
            except Exception:
                pass
    return ImageFont.load_default()


def dibujar_subtitulo_hd(draw, w, h, texto_sub, progreso_tiempo):
    palabras = [p for p in texto_sub.split() if p.strip()]
    if not palabras:
        return
    idx = min(len(palabras) - 1, int(progreso_tiempo * len(palabras)))
    palabra = palabras[idx]

    font = cargar_fuente(88)
    tw = draw.textlength(palabra, font=font)
    tx = (w - tw) / 2
    ty = 1555

    for dx in range(-7, 8):
        for dy in range(-7, 8):
            if dx * dx + dy * dy <= 52:
                draw.text((tx + dx, ty + dy), palabra, font=font, fill=(10, 12, 16))

    palabra_limpia = re.sub(r"[^\wáéíóúÁÉÍÓÚñÑ]", "", palabra)
    es_clave = (len(palabra_limpia) >= 6) or (idx == len(palabras) - 1)
    color_txt = (255, 208, 40) if es_clave else (255, 255, 255)
    draw.text((tx, ty), palabra, font=font, fill=color_txt)


def dibujar_marca_agua_hd(draw, w, t_anim):
    if not MARCA_DE_AGUA:
        return
    font = cargar_fuente(32)
    tw = draw.textlength(MARCA_DE_AGUA, font=font)
    x = int((w - tw) / 2 + math.sin(t_anim * 1.4) * 18)
    y = 135
    draw.text((x + 3, y + 3), MARCA_DE_AGUA, font=font, fill=(10, 12, 18))
    draw.text((x, y), MARCA_DE_AGUA, font=font, fill=(240, 245, 255))


async def sintetizar_tts(texto, salida_mp3):
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+6%")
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
            if t < 0.30:
                env = math.sin(math.pi * (t / 0.30))
                val += rng.uniform(-1.0, 1.0) * env * 1400
            if tipo_sfx == "impact" and t < 0.45:
                env_imp = math.exp(-t * 9.0)
                freq_imp = 98.0 * math.exp(-t * 4.2) + 35.0
                val += math.sin(2 * math.pi * freq_imp * t) * env_imp * 3800
            elif tipo_sfx == "sparkle" and t < 0.48:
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
            val = int(onda * pulso * 720)
            frames.extend(struct.pack("<h", max(-32767, min(32767, val))))
        wf.writeframes(frames)


def obtener_duracion(ruta_audio):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", ruta_audio
    ]
    res = subprocess.check_output(cmd).decode().strip()
    return max(1.2, float(res))


def renderizar_clip_escena_25d(idx, esc, reparto_map, trabajo, fps, w, h):
    mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
    asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
    dur_voz = obtener_duracion(mp3_path)
    dur = dur_voz + 0.30
    total_frames = int(math.ceil(dur * fps))

    sfx_wav = os.path.join(trabajo, f"sfx_{idx}.wav")
    generar_sfx_escena(sfx_wav, dur, tipo_sfx=esc.get("sfx", "whoosh"))

    escena_dir = os.path.join(trabajo, f"escena3d_{idx}")
    os.makedirs(escena_dir, exist_ok=True)

    actores = esc.get("actores", [])[:3]
    primer_personaje = next(iter(reparto_map.values()), {})
    actores_cards = []

    # 1. Generamos secuencias PNG transparentes de cada personaje 2D
    for a_idx, actor in enumerate(actores):
        actor_dir = os.path.join(escena_dir, f"actor_{a_idx}")
        os.makedirs(actor_dir, exist_ok=True)
        pid = actor.get("id_personaje", "")
        info_p = reparto_map.get(pid, primer_personaje)

        for f_i in range(total_frames):
            t_anim = f_i / fps
            voz_activa = (t_anim <= dur_voz)
            card_img = renderizar_card_personaje_rgba(info_p, actor, t_anim, voz_activa=voz_activa)
            card_img.save(os.path.join(actor_dir, f"c_{f_i + 1:04d}.png"))

        actores_cards.append({
            "seq_first_png": os.path.join(actor_dir, "c_0001.png"),
            "x": float(actor.get("x", 0.5)),
            "y_suelo": float(actor.get("y_suelo", 0.77)),
            "escala": float(actor.get("escala", 1.0))
        })

    # 2. Ejecutamos Blender headless para renderizar el entorno 3D + tarjetas 2D con sombras y cámara 3D
    blender_out_dir = os.path.join(escena_dir, "render_3d")
    os.makedirs(blender_out_dir, exist_ok=True)
    cfg_path = os.path.join(escena_dir, "blender_cfg.json")
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump({
            "w": w,
            "h": h,
            "fps": fps,
            "total_frames": total_frames,
            "entorno": esc.get("entorno", "ciudad_avenida"),
            "momento_dia": esc.get("momento_dia", "dia"),
            "movimiento_camara": esc.get("movimiento_camara", "zoom_in"),
            "actores_cards": actores_cards,
            "out_dir": blender_out_dir
        }, f)

    script_blender = os.path.abspath("render_blender.py")
    subprocess.run([
        "blender", "--background", "--python", script_blender, "--", cfg_path
    ], check=True)

    # 3. Estampamos subtítulos dinámicos y marca de agua sobre los frames 3D renderizados por Blender
    frames_finales_dir = os.path.join(escena_dir, "final_frames")
    os.makedirs(frames_finales_dir, exist_ok=True)

    for f_i in range(total_frames):
        t_anim = f_i / fps
        progreso = min(1.0, f_i / max(1, int(dur_voz * fps)))
        b_png = os.path.join(blender_out_dir, f"b_{f_i + 1:04d}.png")
        frame = Image.open(b_png).convert("RGB")
        draw = ImageDraw.Draw(frame)
        dibujar_marca_agua_hd(draw, w, t_anim)
        dibujar_subtitulo_hd(draw, w, h, esc["texto"], progreso)
        frame.save(os.path.join(frames_finales_dir, f"f_{f_i:05d}.jpg"), quality=88)

    clip_mp4 = os.path.join(trabajo, f"clip_{idx}.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-framerate", str(fps),
        "-i", os.path.join(frames_finales_dir, "f_%05d.jpg"),
        "-i", mp3_path,
        "-i", sfx_wav,
        "-filter_complex", "[1:a]apad=pad_dur=0.30[v];[v][2:a]amix=inputs=2:duration=first:dropout_transition=1[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-t", f"{dur:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", clip_mp4
    ], check=True)
    shutil.rmtree(escena_dir, ignore_errors=True)
    return clip_mp4


def construir_video_hd(tema):
    trabajo = f"/tmp/short_25d_{int(time.time())}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        guion = generar_guion_pelicula(tema)
        escenas = guion["escenas"][:9]
        reparto_map = guion.get("reparto_map", {})
        titulo_tema = guion.get("titulo", tema)

        fps = 30
        w, h = 1080, 1920
        clips_escena = []
        for i in range(len(escenas)):
            print(f"Renderizando escena 3D {i + 1}/{len(escenas)}...")
            clip = renderizar_clip_escena_25d(i, escenas[i], reparto_map, trabajo, fps, w, h)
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

        video_final = f"/tmp/final_1080p_{int(time.time())}.mp4"
        if dur_total > 57.5:
            factor = min(1.25, dur_total / 55.5)
            v_pts = 1.0 / factor
            subprocess.run([
                "ffmpeg", "-y", "-i", video_unido, "-i", amb_wav,
                "-filter_complex",
                f"[0:v]setpts={v_pts:.4f}*PTS[vout];[0:a]atempo={factor:.4f}[va];[va][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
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
    print("Iniciando motor híbrido 2.5D (Blender + Personajes 2D)...")
    chat_id = os.environ.get("INPUT_CHAT_ID", "").strip()
    tema_in = os.environ.get("INPUT_TEMA", "").strip()
    subir_yt = os.environ.get("INPUT_SUBIR_YT", "false").strip().lower() == "true"

    tema_final = tema_in if tema_in else generar_tema_viral()

    video_path = None
    try:
        print(f"Enviando aviso a Telegram (chat_id={chat_id})...")
        enviar_mensaje(chat_id, f"🎬 Renderizando mundo 3D en Blender + Personajes 2D (1080p):\n«{tema_final}»...")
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
