import os
import re
import io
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
from concurrent.futures import ThreadPoolExecutor
import requests
import edge_tts
import cairosvg
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter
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

ESQUEMA_PELICULA_2D = {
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
                    "svg_fondo": {"type": "STRING"},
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
                "required": ["texto", "svg_fondo", "actores", "movimiento_camara", "sfx"]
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
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
        except ValueError:
            return fallback
    return fallback


def generar_guion_pelicula(tema, estilo="low_poly"):
    acciones_validas = [
        "hablar_explicando", "caminar", "correr", "saltar",
        "senalar_adelante", "senalar_arriba", "sostener_objeto",
        "asustado", "pensando", "celebrar"
    ]
    expresiones_validas = ["neutral", "feliz", "sorprendido", "asustado", "enojado", "decidido"]
    estilos_cabello = ["corto", "largo", "despeinado", "barba_y_pelo", "calvo"]
    vestimentas = ["tunica_larga", "traje_formal", "chaqueta_aventurero", "armadura", "camisa_y_pantalon"]
    accesorios_cab = ["ninguno", "casco_espacial", "sombrero", "corona", "capucha", "gafas"]
    objetos_mano = ["ninguno", "linterna", "baston", "espada", "maletin", "pergamino", "antorcha", "lupa"]
    movimientos_cam = ["zoom_punch", "zoom_in", "zoom_out", "pan_izq", "pan_der"]

    estetica_svg = (
        "Estilo ilustración vectorial limpia con bordes suaves, sombras redondeadas y profundidad cálida"
        if estilo == "clay" else
        "Estilo ilustración vectorial low-poly con facetas geométricas marcadas, degradados dramáticos y luces cinematográficas"
    )

    prompt = (
        f"Eres director de animación 2D y guionista de cortos narrativos estilo stickman evolucionado / caricatura vectorial.\n"
        f"Crea una historia cinematográfica con principio, desarrollo, clímax y cierre en bucle (~50 segundos, 135 a 155 palabras en total) sobre: '{tema}'.\n"
        f"Divide la historia en exactamente 9 escenas secuenciales (15 a 17 palabras por escena).\n\n"
        f"REGLAS OBLIGATORIAS DE REPARTO Y VESTIMENTA:\n"
        f"- Crea entre 2 y 3 personajes en 'reparto' (ej: 'protagonista', 'companero', 'antagonista' o 'multitud') con colores HEX realistas.\n"
        f"- 'estilo_cabello': uno de {estilos_cabello}.\n"
        f"- 'tipo_vestimenta': uno de {vestimentas}.\n"
        f"- 'accesorio_cabeza': uno de {accesorios_cab}.\n\n"
        f"REGLAS DE ESCENARIOS SVG ('svg_fondo'):\n"
        f"- Para CADA escena genera en 'svg_fondo' el contenido interno (sin etiqueta <svg>) de un dibujo vectorial detallado con viewBox='0 0 1080 1920' ({estetica_svg}).\n"
        f"- Dibuja escenarios REALES y reconocibles del tema: cielo degradado (<defs><linearGradient>...), horizonte, suelo (y=1380 a 1920), arquitectura (mansiones, columnas, muros de piedra, pasillos), naturaleza (árboles, montañas, mar abierto en dos muros de agua, nubes, luna/sol) y detalles ambientales con sombras. NO uses etiquetas <image> ni texto.\n\n"
        f"REGLAS DE ACTORES EN CADA ESCENA ('actores'):\n"
        f"- Pon entre 1 y 3 actores en cada escena según la narrativa.\n"
        f"- 'x': posición horizontal entre 0.18 y 0.82. 'y_suelo': entre 0.74 y 0.80. 'escala': entre 0.85 y 1.20.\n"
        f"- 'mirando': 'derecha' o 'izquierda'.\n"
        f"- 'accion': uno de {acciones_validas}.\n"
        f"- 'expresion': uno de {expresiones_validas}.\n"
        f"- 'objeto_mano': uno de {objetos_mano} (ej: 'linterna' si explora a oscuras, 'baston' si es un profeta/viajero, 'espada', 'maletin', 'antorcha', etc.).\n"
        f"- Escena 1: 'movimiento_camara' = 'zoom_punch'. Escena 9: frase final en bucle con Escena 1."
    )

    data = None
    ultimo_err = None
    for intento in range(3):
        try:
            crudo = llamar_gemini(prompt, schema=ESQUEMA_PELICULA_2D, timeout=75)
            data = json.loads(crudo)
            if len(data.get("escenas", [])) >= 5 and len(data.get("reparto", [])) >= 1:
                break
        except Exception as e:
            ultimo_err = e
            print(f"Reintentando guion SVG ({intento + 1}/3): {e}")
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
        if not esc.get("actores"):
            primer_id = next(iter(reparto_map.keys()))
            esc["actores"] = [{
                "id_personaje": primer_id, "x": 0.5, "y_suelo": 0.76, "escala": 1.0,
                "mirando": "derecha", "accion": "hablar_explicando", "expresion": "decidido",
                "objeto_mano": "ninguno", "hablando": True
            }]

    data["escenas"] = escenas
    data["reparto_map"] = reparto_map
    return data


def renderizar_svg_fondo(svg_interno, w, h):
    svg_limpio = re.sub(r"<image[^>]*>", "", svg_interno or "", flags=re.IGNORECASE)
    svg_limpio = re.sub(r"<script[^>]*>.*?</script>", "", svg_limpio, flags=re.IGNORECASE | re.DOTALL)
    documento_svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920" width="{w}" height="{h}">'
        f'<rect width="1080" height="1920" fill="#182234"/>'
        f'{svg_limpio}'
        f'</svg>'
    )
    try:
        png_bytes = cairosvg.svg2png(bytestring=documento_svg.encode("utf-8"), output_width=w, output_height=h)
        return Image.open(io.BytesIO(png_bytes)).convert("RGB")
    except Exception as e:
        print("Aviso fallback fondo SVG:", e)
        img = Image.new("RGB", (w, h), (26, 36, 56))
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, int(h * 0.72), w, h], fill=(42, 50, 62))
        return img


def dibujar_objeto_en_mano(draw, mano_x, mano_y, dir_sign, objeto, escala, t_anim):
    if not objeto or objeto == "ninguno":
        return
    contorno = (18, 20, 26)
    if objeto == "linterna":
        lx0 = mano_x
        lx1 = mano_x + dir_sign * 46 * escala
        draw.line([(lx0, mano_y), (lx1, mano_y - 6 * escala)], fill=(55, 65, 80), width=int(18 * escala))
        # Haz de luz translúcido
        haz = [
            (lx1, mano_y - 14 * escala),
            (lx1 + dir_sign * 340 * escala, mano_y - 140 * escala),
            (lx1 + dir_sign * 340 * escala, mano_y + 110 * escala),
            (lx1, mano_y + 2 * escala)
        ]
        draw.polygon(haz, fill=(255, 245, 170))
    elif objeto == "baston":
        top_x = mano_x + dir_sign * 14 * escala
        top_y = mano_y - 135 * escala
        bot_x = mano_x + dir_sign * 24 * escala
        bot_y = mano_y + 155 * escala
        draw.line([(top_x, top_y), (bot_x, bot_y)], fill=(110, 72, 38), width=int(14 * escala))
        draw.arc([top_x - 22 * escala, top_y - 24 * escala, top_x + 22 * escala, top_y + 20 * escala], 180, 360, fill=(110, 72, 38), width=int(12 * escala))
    elif objeto == "espada":
        emp_x = mano_x + dir_sign * 18 * escala
        emp_y = mano_y - 18 * escala
        punta_x = mano_x + dir_sign * 135 * escala
        punta_y = mano_y - 135 * escala
        draw.line([(mano_x, mano_y), (punta_x, punta_y)], fill=(215, 225, 238), width=int(14 * escala))
        draw.line([(emp_x - dir_sign * 18 * escala, emp_y - 18 * escala), (emp_x + dir_sign * 18 * escala, emp_y + 18 * escala)], fill=(215, 175, 55), width=int(12 * escala))
    elif objeto == "antorcha":
        top_x = mano_x + dir_sign * 16 * escala
        top_y = mano_y - 75 * escala
        draw.line([(mano_x, mano_y + 25 * escala), (top_x, top_y)], fill=(105, 68, 34), width=int(14 * escala))
        llama_r = (22 + math.sin(t_anim * 18.0) * 5) * escala
        draw.ellipse([top_x - llama_r, top_y - llama_r * 1.4, top_x + llama_r, top_y + llama_r * 0.4], fill=(255, 130, 25))
        draw.ellipse([top_x - llama_r * 0.55, top_y - llama_r * 0.9, top_x + llama_r * 0.55, top_y + llama_r * 0.2], fill=(255, 225, 75))
    elif objeto == "maletin":
        mx0 = mano_x - 36 * escala
        my0 = mano_y + 10 * escala
        draw.rounded_rectangle([mx0, my0, mx0 + 72 * escala, my0 + 52 * escala], radius=8, fill=(88, 56, 36), outline=contorno, width=4)
        draw.line([(mx0 + 22 * escala, my0), (mx0 + 50 * escala, my0)], fill=contorno, width=5)
    elif objeto == "pergamino":
        draw.rounded_rectangle([mano_x - 14 * escala, mano_y - 42 * escala, mano_x + 22 * escala, mano_y + 42 * escala], radius=8, fill=(242, 226, 188), outline=contorno, width=3)
    elif objeto == "lupa":
        lx = mano_x + dir_sign * 42 * escala
        ly = mano_y - 36 * escala
        draw.line([(mano_x, mano_y), (lx, ly)], fill=(70, 50, 35), width=int(10 * escala))
        draw.ellipse([lx - 24 * escala, ly - 24 * escala, lx + 24 * escala, ly + 24 * escala], fill=(205, 238, 255), outline=(45, 52, 65), width=6)


def dibujar_actor_2d(draw, w, h, info_p, actor, t_anim, voz_activa=True, estilo="low_poly"):
    pos_x = max(0.14, min(0.86, float(actor.get("x", 0.5))))
    suelo_y = max(0.70, min(0.84, float(actor.get("y_suelo", 0.76)))) * h
    escala = max(0.75, min(1.25, float(actor.get("escala", 1.0))))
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

    contorno = (20, 22, 28)
    grosor = 8 if estilo == "clay" else 6

    desplaz_x = 0.0
    rebote_y = 0.0
    inclinacion = dir_sign * 4.0

    if accion == "caminar":
        desplaz_x = dir_sign * math.sin(t_anim * 2.0) * 65
        rebote_y = -abs(math.sin(t_anim * 6.5)) * 14
        inclinacion = dir_sign * 10.0
    elif accion == "correr":
        desplaz_x = dir_sign * math.sin(t_anim * 3.2) * 110
        rebote_y = -abs(math.sin(t_anim * 12.0)) * 28
        inclinacion = dir_sign * 22.0
    elif accion == "saltar":
        rebote_y = -abs(math.sin(t_anim * 5.0)) * 75
    elif accion == "asustado":
        desplaz_x = math.sin(t_anim * 34.0) * 7
    else:
        rebote_y = math.sin(t_anim * 3.6) * 5

    cx = w * pos_x + desplaz_x
    cy_cadera = suelo_y - 165 * escala + rebote_y

    # Sombra realista en el piso
    sombra_rx = max(55, (105 + rebote_y * 0.4) * escala)
    draw.ellipse([cx - sombra_rx, suelo_y - 14, cx + sombra_rx, suelo_y + 18], fill=(16, 18, 24))

    # Piernas con paso natural (sin cruzarse en X)
    ciclo = 0.0
    if accion == "caminar":
        ciclo = math.sin(t_anim * 6.5) * 0.48
    elif accion == "correr":
        ciclo = math.sin(t_anim * 12.0) * 0.82

    for idx_p, mult in enumerate((-1, 1)):
        ang = ciclo * mult
        cad_x = cx + mult * 18 * escala
        rod_x = cad_x + math.sin(ang) * 74 * escala
        rod_y = cy_cadera + math.cos(ang) * 74 * escala
        pie_x = rod_x + (math.sin(ang) - dir_sign * 0.12) * 72 * escala
        pie_y = min(suelo_y, rod_y + math.cos(ang) * 74 * escala)

        if vestimenta != "tunica_larga":
            draw.line([(cad_x, cy_cadera), (rod_x, rod_y)], fill=contorno, width=int(28 * escala))
            draw.line([(cad_x, cy_cadera), (rod_x, rod_y)], fill=col_ropa2, width=int(20 * escala))
            draw.line([(rod_x, rod_y), (pie_x, pie_y)], fill=contorno, width=int(25 * escala))
            draw.line([(rod_x, rod_y), (pie_x, pie_y)], fill=col_ropa2, width=int(17 * escala))

        # Zapato orientado hacia donde mira el personaje
        z_x0 = pie_x - (14 if dir_sign == 1 else 36) * escala
        z_x1 = pie_x + (36 if dir_sign == 1 else 14) * escala
        draw.rounded_rectangle([z_x0, pie_y - 12 * escala, z_x1, pie_y + 12 * escala], radius=10, fill=col_zapato, outline=contorno, width=4)

    # Torso y vestimenta detallada
    hombro_x = cx + inclinacion * escala
    hombro_y = cy_cadera - 148 * escala

    if vestimenta == "tunica_larga":
        tunica_pts = [
            (hombro_x - 44 * escala, hombro_y),
            (hombro_x + 44 * escala, hombro_y),
            (cx + 68 * escala, suelo_y - 16 * escala),
            (cx - 68 * escala, suelo_y - 16 * escala),
        ]
        draw.polygon(tunica_pts, fill=col_ropa1, outline=contorno)
        # Fajín / cinturón
        draw.rectangle([cx - 46 * escala, cy_cadera - 12 * escala, cx + 46 * escala, cy_cadera + 12 * escala], fill=col_ropa2, outline=contorno, width=3)
    else:
        torso_pts = [
            (hombro_x - 48 * escala, hombro_y),
            (hombro_x + 48 * escala, hombro_y),
            (cx + 38 * escala, cy_cadera + 12 * escala),
            (cx - 38 * escala, cy_cadera + 12 * escala),
        ]
        draw.polygon(torso_pts, fill=col_ropa1, outline=contorno)
        # Cuello de camisa / solapas / cinturón
        draw.polygon([
            (hombro_x - 16 * escala, hombro_y),
            (hombro_x + 16 * escala, hombro_y),
            (hombro_x, hombro_y + 34 * escala)
        ], fill=(242, 245, 250), outline=contorno)
        draw.rectangle([cx - 38 * escala, cy_cadera - 6 * escala, cx + 38 * escala, cy_cadera + 12 * escala], fill=(32, 28, 26), outline=contorno, width=3)

    # Brazos articulados (trasero y delantero con objeto en mano)
    for mult in (-1, 1):
        es_brazo_principal = (mult == dir_sign)
        hom_x = hombro_x + mult * 42 * escala
        hom_y = hombro_y + 16 * escala

        if es_brazo_principal and objeto_mano != "ninguno":
            codo_x = hom_x + dir_sign * 42 * escala
            codo_y = hom_y + 28 * escala
            mano_x = codo_x + dir_sign * 44 * escala
            mano_y = codo_y - 14 * escala + math.sin(t_anim * 5.0) * 6
        elif accion == "celebrar":
            codo_x = hom_x + mult * 42 * escala
            codo_y = hom_y - 52 * escala + math.sin(t_anim * 8.0) * 10
            mano_x = codo_x + mult * 18 * escala
            mano_y = codo_y - 62 * escala
        elif accion == "senalar_adelante" and es_brazo_principal:
            codo_x = hom_x + dir_sign * 62 * escala
            codo_y = hom_y - 4 * escala
            mano_x = codo_x + dir_sign * 64 * escala
            mano_y = codo_y - 8 * escala
        elif accion == "senalar_arriba" and es_brazo_principal:
            codo_x = hom_x + dir_sign * 52 * escala
            codo_y = hom_y - 44 * escala
            mano_x = codo_x + dir_sign * 42 * escala
            mano_y = codo_y - 58 * escala
        elif accion == "pensando" and es_brazo_principal:
            codo_x = hom_x + dir_sign * 42 * escala
            codo_y = hom_y + 18 * escala
            mano_x = hombro_x + dir_sign * 14 * escala
            mano_y = hombro_y - 26 * escala
        elif accion == "asustado":
            codo_x = hom_x + mult * 30 * escala
            codo_y = hom_y - 24 * escala
            mano_x = hombro_x + mult * 28 * escala
            mano_y = hombro_y - 52 * escala
        elif accion in ("caminar", "correr"):
            osc = math.sin(t_anim * (12.0 if accion == "correr" else 6.5)) * (-mult) * 48 * escala
            codo_x = hom_x + osc * 0.55
            codo_y = hom_y + 50 * escala
            mano_x = codo_x + osc * 0.55
            mano_y = codo_y + 44 * escala
        else:
            gesto = math.sin(t_anim * 6.0 + mult * 1.5) * 22 * escala
            codo_x = hom_x + mult * 34 * escala
            codo_y = hom_y + 36 * escala
            mano_x = codo_x + mult * 28 * escala
            mano_y = codo_y - 16 * escala + gesto

        draw.line([(hom_x, hom_y), (codo_x, codo_y)], fill=contorno, width=int(24 * escala))
        draw.line([(hom_x, hom_y), (codo_x, codo_y)], fill=col_ropa1, width=int(17 * escala))
        draw.line([(codo_x, codo_y), (mano_x, mano_y)], fill=contorno, width=int(20 * escala))
        draw.line([(codo_x, codo_y), (mano_x, mano_y)], fill=col_piel, width=int(14 * escala))
        draw.ellipse([mano_x - 13 * escala, mano_y - 13 * escala, mano_x + 13 * escala, mano_y + 13 * escala], fill=col_piel, outline=contorno, width=4)

        if es_brazo_principal and objeto_mano != "ninguno":
            dibujar_objeto_en_mano(draw, mano_x, mano_y, dir_sign, objeto_mano, escala, t_anim)

    # Cuello y cabeza expresiva
    cab_r = 64 * escala
    cab_x = hombro_x + dir_sign * 4 * escala
    cab_y = hombro_y - cab_r - 14 * escala
    draw.rectangle([hombro_x - 14 * escala, hombro_y - 22 * escala, hombro_x + 14 * escala, hombro_y + 6 * escala], fill=col_piel, outline=contorno, width=3)

    # Cabello trasero si es largo
    if estilo_pelo == "largo":
        draw.rounded_rectangle([cab_x - cab_r * 1.12, cab_y - cab_r * 0.4, cab_x + cab_r * 1.12, cab_y + cab_r * 1.25], radius=28, fill=col_pelo, outline=contorno, width=4)

    draw.ellipse([cab_x - cab_r, cab_y - cab_r, cab_x + cab_r, cab_y + cab_r], fill=col_piel, outline=contorno, width=grosor)

    # Cabello frontal / barba
    if estilo_pelo in ("corto", "largo", "despeinado", "barba_y_pelo"):
        draw.pieslice([cab_x - cab_r * 1.03, cab_y - cab_r * 1.08, cab_x + cab_r * 1.03, cab_y + cab_r * 0.25], start=185, end=355, fill=col_pelo, outline=contorno, width=4)
    if estilo_pelo == "barba_y_pelo":
        draw.pieslice([cab_x - cab_r * 0.92, cab_y + cab_r * 0.05, cab_x + cab_r * 0.92, cab_y + cab_r * 1.08], start=10, end=170, fill=col_pelo, outline=contorno, width=4)

    # Ojos orientados hacia donde mira
    desp_mirada = dir_sign * 8 * escala
    ojo_y = cab_y - 8 * escala
    for mult in (-1, 1):
        ox = cab_x + mult * 22 * escala + desp_mirada
        r_ojo = 12 * escala if expresion in ("sorprendido", "asustado") else 9 * escala
        draw.ellipse([ox - r_ojo, ojo_y - r_ojo, ox + r_ojo, ojo_y + r_ojo], fill=(255, 255, 255), outline=contorno, width=3)
        draw.ellipse([ox + dir_sign * 2 * escala - 4 * escala, ojo_y - 4 * escala, ox + dir_sign * 2 * escala + 5 * escala, ojo_y + 4 * escala], fill=contorno)

        if expresion == "enojado":
            draw.line([(ox - 13 * escala, ojo_y - 17 * escala + mult * 5), (ox + 13 * escala, ojo_y - 17 * escala - mult * 5)], fill=contorno, width=5)
        else:
            draw.line([(ox - 11 * escala, ojo_y - 16 * escala), (ox + 11 * escala, ojo_y - 16 * escala)], fill=contorno, width=4)

    # Boca con lip-sync
    boca_x = cab_x + desp_mirada
    boca_y = cab_y + 26 * escala
    apertura = abs(math.sin(t_anim * 16.0)) * 14 * escala if hablando else 3 * escala
    if expresion in ("sorprendido", "asustado"):
        draw.ellipse([boca_x - 13 * escala, boca_y - 12 * escala, boca_x + 13 * escala, boca_y + 14 * escala], fill=(155, 38, 48), outline=contorno, width=4)
    elif apertura > 4 * escala:
        draw.ellipse([boca_x - 18 * escala, boca_y - apertura * 0.5, boca_x + 18 * escala, boca_y + apertura], fill=(175, 42, 52), outline=contorno, width=4)
    else:
        draw.arc([boca_x - 20 * escala, boca_y - 8 * escala, boca_x + 20 * escala, boca_y + 10 * escala], 10, 170, fill=contorno, width=5)

    # Accesorio de cabeza
    if accesorio == "casco_espacial":
        draw.ellipse([cab_x - cab_r * 1.25, cab_y - cab_r * 1.25, cab_x + cab_r * 1.25, cab_y + cab_r * 1.25], outline=(210, 240, 255), width=7)
    elif accesorio == "corona":
        pts_c = [
            (cab_x - 40 * escala, cab_y - cab_r + 6),
            (cab_x - 44 * escala, cab_y - cab_r - 34 * escala),
            (cab_x - 16 * escala, cab_y - cab_r - 12 * escala),
            (cab_x, cab_y - cab_r - 42 * escala),
            (cab_x + 16 * escala, cab_y - cab_r - 12 * escala),
            (cab_x + 44 * escala, cab_y - cab_r - 34 * escala),
            (cab_x + 40 * escala, cab_y - cab_r + 6),
        ]
        draw.polygon(pts_c, fill=(255, 210, 40), outline=contorno)
    elif accesorio == "sombrero":
        draw.ellipse([cab_x - 82 * escala, cab_y - cab_r - 6 * escala, cab_x + 82 * escala, cab_y - cab_r + 14 * escala], fill=(72, 52, 36), outline=contorno, width=4)
        draw.rounded_rectangle([cab_x - 46 * escala, cab_y - cab_r - 48 * escala, cab_x + 46 * escala, cab_y - cab_r + 4 * escala], radius=12, fill=(72, 52, 36), outline=contorno, width=4)
    elif accesorio == "gafas":
        draw.rectangle([boca_x - 42 * escala, ojo_y - 13 * escala, boca_x - 6 * escala, ojo_y + 13 * escala], fill=(20, 25, 35), outline=(215, 185, 65), width=4)
        draw.rectangle([boca_x + 6 * escala, ojo_y - 13 * escala, boca_x + 42 * escala, ojo_y + 13 * escala], fill=(20, 25, 35), outline=(215, 185, 65), width=4)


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


def renderizar_clip_escena(args):
    idx, esc, reparto_map, estilo, trabajo, fps, w, h = args
    mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
    asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
    dur_voz = obtener_duracion(mp3_path)
    dur = dur_voz + 0.30
    total_frames = int(math.ceil(dur * fps))

    sfx_wav = os.path.join(trabajo, f"sfx_{idx}.wav")
    generar_sfx_escena(sfx_wav, dur, tipo_sfx=esc.get("sfx", "whoosh"))

    lienzo_w, lienzo_h = int(w * 1.16), int(h * 1.16)
    fondo_base = renderizar_svg_fondo(esc.get("svg_fondo", ""), lienzo_w, lienzo_h)

    movimiento = esc.get("movimiento_camara", "zoom_in")
    actores = esc.get("actores", [])
    primer_personaje = next(iter(reparto_map.values()), {})

    frames_dir = os.path.join(trabajo, f"frames_{idx}")
    os.makedirs(frames_dir, exist_ok=True)

    for f_i in range(total_frames):
        t_anim = f_i / fps
        progreso = min(1.0, f_i / max(1, int(dur_voz * fps)))
        voz_activa = (t_anim <= dur_voz)

        escena_img = fondo_base.copy()
        draw_esc = ImageDraw.Draw(escena_img)
        for actor in actores[:3]:
            pid = actor.get("id_personaje", "")
            info_p = reparto_map.get(pid, primer_personaje)
            dibujar_actor_2d(draw_esc, lienzo_w, lienzo_h, info_p, actor, t_anim, voz_activa=voz_activa, estilo=estilo)

        if movimiento == "zoom_punch":
            golpe = 1.0 - math.pow(1.0 - min(1.0, progreso * 3.8), 3)
            escala = 1.02 + golpe * 0.13
            cx_off = 0
            cy_off = int(golpe * 24)
        elif movimiento == "zoom_in":
            escala = 1.02 + progreso * 0.11
            cx_off = 0
            cy_off = 0
        elif movimiento == "zoom_out":
            escala = 1.13 - progreso * 0.11
            cx_off = 0
            cy_off = 0
        elif movimiento == "pan_izq":
            escala = 1.10
            cx_off = int((0.5 - progreso) * 75)
            cy_off = 0
        else:
            escala = 1.10
            cx_off = int((progreso - 0.5) * 75)
            cy_off = 0

        nw, nh = int(w * escala), int(h * escala)
        recorte_base = escena_img.resize((nw, nh), Image.Resampling.BILINEAR)
        x0 = max(0, min(nw - w, (nw - w) // 2 - cx_off))
        y0 = max(0, min(nh - h, (nh - h) // 2 - cy_off))
        frame = recorte_base.crop((x0, y0, x0 + w, y0 + h))

        if f_i < 3 and movimiento == "zoom_punch":
            frame = frame.filter(ImageFilter.GaussianBlur(radius=(3 - f_i) * 1.4))
            frame = ImageEnhance.Brightness(frame).enhance(1.18 - f_i * 0.05)

        draw = ImageDraw.Draw(frame)
        dibujar_marca_agua_hd(draw, w, t_anim)
        dibujar_subtitulo_hd(draw, w, h, esc["texto"], progreso)
        frame.save(os.path.join(frames_dir, f"f_{f_i:05d}.jpg"), quality=88)

    clip_mp4 = os.path.join(trabajo, f"clip_{idx}.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-framerate", str(fps),
        "-i", os.path.join(frames_dir, "f_%05d.jpg"),
        "-i", mp3_path,
        "-i", sfx_wav,
        "-filter_complex", "[1:a]apad=pad_dur=0.30[v];[v][2:a]amix=inputs=2:duration=first:dropout_transition=1[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-t", f"{dur:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", clip_mp4
    ], check=True)
    shutil.rmtree(frames_dir, ignore_errors=True)
    return clip_mp4


def construir_video_hd(tema, estilo="low_poly"):
    trabajo = f"/tmp/short_hd_{int(time.time())}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        guion = generar_guion_pelicula(tema, estilo=estilo)
        escenas = guion["escenas"][:9]
        reparto_map = guion.get("reparto_map", {})
        titulo_tema = guion.get("titulo", tema)

        fps = 30
        w, h = 1080, 1920
        tareas_render = [
            (i, escenas[i], reparto_map, estilo, trabajo, fps, w, h)
            for i in range(len(escenas))
        ]
        with ThreadPoolExecutor(max_workers=2) as pool:
            clips_escena = list(pool.map(renderizar_clip_escena, tareas_render))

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
    print("Iniciando motor generar_short.py...")
    chat_id = os.environ.get("INPUT_CHAT_ID", "").strip()
    tema_in = os.environ.get("INPUT_TEMA", "").strip()
    estilo_in = os.environ.get("INPUT_ESTILO", "auto").strip().lower()
    subir_yt = os.environ.get("INPUT_SUBIR_YT", "false").strip().lower() == "true"

    if estilo_in not in ("low_poly", "clay"):
        estilo_in = random.choice(["low_poly", "clay"])

    tema_final = tema_in if tema_in else generar_tema_viral()
    etiqueta_estilo = "Plastilina Play-Doh" if estilo_in == "clay" else "Low-Poly 3D"

    video_path = None
    try:
        print(f"Enviando aviso a Telegram (chat_id={chat_id})...")
        enviar_mensaje(chat_id, f"⚙️ Animando en 1080p / 30 FPS [{etiqueta_estilo}]:\n«{tema_final}»...")
        video_path, titulo, desc = construir_video_hd(tema_final, estilo=estilo_in)
        if subir_yt:
            link_yt = subir_a_youtube(video_path, titulo, desc)
            enviar_mensaje(chat_id, f"✅ Publicado en YouTube Shorts:\n{link_yt}")
        enviar_video(chat_id, video_path, caption=f"🎬 [{etiqueta_estilo}] {titulo}")
        print("Proceso completado con éxito.")
    except Exception as e:
        print(f"ERROR CRÍTICO: {e}")
        enviar_mensaje(chat_id, f"❌ Error en GitHub Actions: {e}")
        sys.exit(1)
    finally:
        if video_path and os.path.exists(video_path):
            os.remove(video_path)
