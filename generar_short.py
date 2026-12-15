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
from concurrent.futures import ThreadPoolExecutor
import requests
import edge_tts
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

ESQUEMA_HISTORIA_ANIMADA = {
    "type": "OBJECT",
    "properties": {
        "titulo": {"type": "STRING"},
        "descripcion": {"type": "STRING"},
        "protagonista": {
            "type": "OBJECT",
            "properties": {
                "tipo": {"type": "STRING"},
                "color_piel": {"type": "STRING"},
                "color_ropa_superior": {"type": "STRING"},
                "color_ropa_inferior": {"type": "STRING"},
                "color_detalle": {"type": "STRING"},
                "accesorio_cabeza": {"type": "STRING"},
                "tiene_orejas_animal": {"type": "BOOLEAN"},
                "tiene_cola": {"type": "BOOLEAN"}
            },
            "required": [
                "tipo", "color_piel", "color_ropa_superior", "color_ropa_inferior",
                "color_detalle", "accesorio_cabeza", "tiene_orejas_animal", "tiene_cola"
            ]
        },
        "escenas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "texto": {"type": "STRING"},
                    "accion_personaje": {"type": "STRING"},
                    "expresion": {"type": "STRING"},
                    "posicion_x": {"type": "NUMBER"},
                    "escala_personaje": {"type": "NUMBER"},
                    "color_cielo_arriba": {"type": "STRING"},
                    "color_cielo_abajo": {"type": "STRING"},
                    "color_suelo": {"type": "STRING"},
                    "elementos_escenario": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "forma": {"type": "STRING"},
                                "x": {"type": "NUMBER"},
                                "y": {"type": "NUMBER"},
                                "ancho": {"type": "NUMBER"},
                                "alto": {"type": "NUMBER"},
                                "color": {"type": "STRING"},
                                "borde": {"type": "STRING"},
                                "animacion": {"type": "STRING"}
                            },
                            "required": ["forma", "x", "y", "ancho", "alto", "color", "borde", "animacion"]
                        }
                    },
                    "movimiento_camara": {"type": "STRING"},
                    "efecto_particulas": {"type": "STRING"},
                    "sfx": {"type": "STRING"}
                },
                "required": [
                    "texto", "accion_personaje", "expresion", "posicion_x", "escala_personaje",
                    "color_cielo_arriba", "color_cielo_abajo", "color_suelo",
                    "elementos_escenario", "movimiento_camara", "efecto_particulas", "sfx"
                ]
            }
        }
    },
    "required": ["titulo", "descripcion", "protagonista", "escenas"]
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


def llamar_gemini(prompt, schema=None, timeout=65):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY no configurada en GitHub Secrets.")

    modelos = ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-3.8-flash"]
    ultimo_error = None

    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
        gen_cfg = {"temperature": 0.85, "maxOutputTokens": 8192}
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


def generar_guion_animado(tema, estilo="low_poly"):
    acciones_validas = [
        "hablar_gesticulando", "caminar_adelante", "correr_rapido",
        "saltar_emocionado", "senalar_arriba", "senalar_lado",
        "asustado_temblando", "pensando_mano_menton", "celebrar_brazos_arriba"
    ]
    expresiones_validas = ["neutral", "feliz", "sorprendido", "asustado", "enojado", "decidido"]
    formas_validas = ["rectangulo", "circulo", "triangulo", "estrella", "poligono_irregular", "arco"]
    anim_elem_validas = ["ninguna", "flotar", "pulsar", "deslizar_izq", "deslizar_der", "girar"]
    movimientos_cam = ["zoom_punch", "zoom_in", "zoom_out", "pan_izq", "pan_der"]
    efectos_part = ["ninguno", "chispas_fuego", "nieve_ceniza", "burbujas_energia", "brillos_magia", "dinero_volando"]

    prompt = (
        f"Eres director de animación 2D y guionista de YouTube Shorts narrativos (estilo stickman articulado evolucionado con vestimenta y escenarios vectoriales).\n"
        f"Escribe una historia cinematográfica atrapante con inicio, conflicto, giro inesperado y desenlace en ~50 segundos "
        f"(135 a 155 palabras en total) sobre el tema: '{tema}'.\n"
        f"Divide la historia en exactamente 9 escenas secuenciales (15 a 17 palabras cada una).\n"
        f"DISEÑO DEL PROTAGONISTA:\n"
        f"- Define 'protagonista' adaptado 100% al tema (colores en formato HEX '#RRGGBB').\n"
        f"- 'accesorio_cabeza': uno de ['ninguno', 'casco_espacial', 'sombrero', 'corona', 'cabello_puntas', 'capucha', 'gafas'].\n"
        f"- 'tiene_orejas_animal' y 'tiene_cola': true solo si el protagonista es un animal.\n"
        f"DIRECCIÓN DE CADA ESCENA (9 escenas):\n"
        f"- Escena 1: Gancho inmediato. 'movimiento_camara': 'zoom_punch'.\n"
        f"- Escena 9: Frase final que conecta en bucle perfecto con la Escena 1.\n"
        f"- 'accion_personaje': elige de {acciones_validas} según lo que hace en esa escena.\n"
        f"- 'expresion': elige de {expresiones_validas}.\n"
        f"- 'posicion_x': número entre 0.25 y 0.75 (0.5 es el centro de pantalla).\n"
        f"- 'escala_personaje': número entre 0.85 y 1.25.\n"
        f"- 'color_cielo_arriba', 'color_cielo_abajo', 'color_suelo': colores HEX '#RRGGBB' acordes al ambiente de la escena.\n"
        f"- 'elementos_escenario': lista de 4 a 7 piezas geométricas en coordenadas normalizadas (x entre 0.0 y 1.0, y entre 0.10 y 0.85, ancho y alto entre 0.04 y 0.55) que construyan los objetos, edificios, montañas, astros o utilería propios del tema de esa escena.\n"
        f"  * 'forma': uno de {formas_validas}\n"
        f"  * 'color' y 'borde': HEX '#RRGGBB'\n"
        f"  * 'animacion': uno de {anim_elem_validas}\n"
        f"- 'movimiento_camara': uno de {movimientos_cam}\n"
        f"- 'efecto_particulas': uno de {efectos_part}\n"
        f"- 'sfx': 'impact', 'sparkle' o 'whoosh'."
    )

    data = None
    ultimo_err = None
    for intento in range(3):
        try:
            crudo = llamar_gemini(prompt, schema=ESQUEMA_HISTORIA_ANIMADA, timeout=65)
            data = json.loads(crudo)
            if len(data.get("escenas", [])) >= 5:
                break
        except Exception as e:
            ultimo_err = e
            print(f"Reintentando guion animado ({intento + 1}/3): {e}")
            time.sleep(1)

    if not data or len(data.get("escenas", [])) < 5:
        raise RuntimeError(f"No se pudo generar el guion animado tras 3 intentos: {ultimo_err}")

    escenas = data.get("escenas", [])[:9]
    for idx, esc in enumerate(escenas):
        if esc.get("accion_personaje") not in acciones_validas:
            esc["accion_personaje"] = "hablar_gesticulando"
        if esc.get("expresion") not in expresiones_validas:
            esc["expresion"] = "neutral"
        if esc.get("movimiento_camara") not in movimientos_cam:
            esc["movimiento_camara"] = "zoom_punch" if idx == 0 else "zoom_in"
        if idx == 0:
            esc["movimiento_camara"] = "zoom_punch"
        if esc.get("efecto_particulas") not in efectos_part:
            esc["efecto_particulas"] = "ninguno"
        esc["posicion_x"] = max(0.22, min(0.78, float(esc.get("posicion_x", 0.5))))
        esc["escala_personaje"] = max(0.80, min(1.30, float(esc.get("escala_personaje", 1.0))))

    data["escenas"] = escenas
    return data


def dibujar_fondo_degradado(w, h, col_top, col_bot, col_suelo, estilo="low_poly"):
    img = Image.new("RGB", (w, h), col_top)
    draw = ImageDraw.Draw(img)
    horizonte = int(h * 0.72)

    for y in range(0, horizonte, 4):
        f = y / max(1, horizonte)
        r = int(col_top[0] * (1 - f) + col_bot[0] * f)
        g = int(col_top[1] * (1 - f) + col_bot[1] * f)
        b = int(col_top[2] * (1 - f) + col_bot[2] * f)
        draw.rectangle([0, y, w, y + 4], fill=(r, g, b))

    # Franja de suelo con profundidad
    sombra_suelo = (max(0, col_suelo[0] - 28), max(0, col_suelo[1] - 28), max(0, col_suelo[2] - 28))
    luz_suelo = (min(255, col_suelo[0] + 22), min(255, col_suelo[1] + 22), min(255, col_suelo[2] + 22))
    draw.rectangle([0, horizonte, w, h], fill=col_suelo)
    draw.rectangle([0, horizonte, w, horizonte + 18], fill=luz_suelo)
    draw.rectangle([0, int(h * 0.85), w, h], fill=sombra_suelo)

    if estilo == "low_poly":
        # Facetas poligonales sutiles en el cielo y suelo
        paso = 180
        for gx in range(0, w + paso, paso):
            for gy in range(0, horizonte, paso):
                tinte = (
                    min(255, max(0, int((col_top[0] + col_bot[0]) / 2 + ((gx + gy) % 3 - 1) * 14))),
                    min(255, max(0, int((col_top[1] + col_bot[1]) / 2 + ((gx * 2 + gy) % 3 - 1) * 14))),
                    min(255, max(0, int((col_top[2] + col_bot[2]) / 2 + ((gx + gy * 2) % 3 - 1) * 14))),
                )
                draw.polygon([(gx, gy), (gx + paso, gy), (gx + paso // 2, gy + paso)], outline=tinte)
    return img


def dibujar_elementos_escenario(draw, w, h, elementos, t_anim, estilo="low_poly"):
    grosor_borde = 6 if estilo == "clay" else 4
    for idx, el in enumerate(elementos[:8]):
        forma = el.get("forma", "rectangulo")
        cx = float(el.get("x", 0.5)) * w
        cy = float(el.get("y", 0.5)) * h
        ew = max(24.0, float(el.get("ancho", 0.15)) * w)
        eh = max(24.0, float(el.get("alto", 0.15)) * h)
        anim = el.get("animacion", "ninguna")

        if anim == "flotar":
            cy += math.sin(t_anim * 3.0 + idx) * 18
        elif anim == "pulsar":
            factor = 1.0 + 0.08 * math.sin(t_anim * 4.5 + idx)
            ew *= factor
            eh *= factor
        elif anim == "deslizar_izq":
            cx = (cx - t_anim * 75) % (w + 120) - 60
        elif anim == "deslizar_der":
            cx = (cx + t_anim * 75) % (w + 120) - 60

        col = parsear_hex(el.get("color"), (180, 180, 200))
        borde = parsear_hex(el.get("borde"), (25, 28, 35))
        sombra = (max(0, col[0] - 40), max(0, col[1] - 40), max(0, col[2] - 40))

        x0, y0 = cx - ew / 2, cy - eh / 2
        x1, y1 = cx + ew / 2, cy + eh / 2

        if forma == "circulo":
            draw.ellipse([x0 + 8, y0 + 10, x1 + 8, y1 + 10], fill=sombra)
            draw.ellipse([x0, y0, x1, y1], fill=col, outline=borde, width=grosor_borde)
            # Brillo especular
            draw.ellipse([x0 + ew * 0.18, y0 + eh * 0.16, x0 + ew * 0.36, y0 + eh * 0.32], fill=(255, 255, 255))
        elif forma == "triangulo":
            pts = [(cx, y0), (x0, y1), (x1, y1)]
            pts_s = [(cx + 8, y0 + 10), (x0 + 8, y1 + 10), (x1 + 8, y1 + 10)]
            draw.polygon(pts_s, fill=sombra)
            draw.polygon(pts, fill=col, outline=borde)
        elif forma == "estrella":
            pts = []
            r_ext = min(ew, eh) / 2
            r_int = r_ext * 0.45
            rot = t_anim * 1.5 if anim == "girar" else 0.0
            for k in range(10):
                ang = rot + k * math.pi / 5 - math.pi / 2
                rad = r_ext if k % 2 == 0 else r_int
                pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
            draw.polygon(pts, fill=col, outline=borde)
        elif forma == "poligono_irregular":
            pts = [
                (x0 + ew * 0.2, y0),
                (x1 - ew * 0.15, y0 + eh * 0.12),
                (x1, y1 - eh * 0.2),
                (cx, y1),
                (x0, y1 - eh * 0.15)
            ]
            draw.polygon(pts, fill=col, outline=borde)
        elif forma == "arco":
            draw.pieslice([x0, y0, x1, y1], start=180, end=360, fill=col, outline=borde, width=grosor_borde)
        else:
            radio = 24 if estilo == "clay" else 8
            draw.rounded_rectangle([x0 + 8, y0 + 10, x1 + 8, y1 + 10], radius=radio, fill=sombra)
            draw.rounded_rectangle([x0, y0, x1, y1], radius=radio, fill=col, outline=borde, width=grosor_borde)


def dibujar_personaje_articulado(draw, w, h, prot, esc, t_anim, hablando=True, estilo="low_poly"):
    accion = esc.get("accion_personaje", "hablar_gesticulando")
    expresion = esc.get("expresion", "neutral")
    pos_x = float(esc.get("posicion_x", 0.5))
    escala = float(esc.get("escala_personaje", 1.0))

    col_piel = parsear_hex(prot.get("color_piel"), (245, 205, 175))
    col_top = parsear_hex(prot.get("color_ropa_superior"), (45, 115, 220))
    col_bot = parsear_hex(prot.get("color_ropa_inferior"), (35, 45, 65))
    col_det = parsear_hex(prot.get("color_detalle"), (255, 200, 45))
    accesorio = prot.get("accesorio_cabeza", "ninguno")
    orejas = bool(prot.get("tiene_orejas_animal", False))
    cola = bool(prot.get("tiene_cola", False))

    contorno = (18, 20, 26)
    grosor_linea = 10 if estilo == "clay" else 8

    # Movimiento base según acción
    desplaz_x = 0.0
    rebote_y = 0.0
    inclinacion = 0.0

    if accion == "caminar_adelante":
        desplaz_x = math.sin(t_anim * 2.2) * 55
        rebote_y = -abs(math.sin(t_anim * 7.0)) * 18
        inclinacion = 6
    elif accion == "correr_rapido":
        desplaz_x = math.sin(t_anim * 3.5) * 95
        rebote_y = -abs(math.sin(t_anim * 13.0)) * 34
        inclinacion = 18
    elif accion == "saltar_emocionado":
        rebote_y = -abs(math.sin(t_anim * 5.2)) * 85
    elif accion == "asustado_temblando":
        desplaz_x = math.sin(t_anim * 38.0) * 9
        rebote_y = abs(math.cos(t_anim * 24.0)) * 6
    else:
        rebote_y = math.sin(t_anim * 4.0) * 7

    cx = w * pos_x + desplaz_x
    suelo_y = h * 0.75
    cy_cadera = suelo_y - 165 * escala + rebote_y

    # Sombra en el suelo
    sombra_w = max(55, (115 + rebote_y * 0.45) * escala)
    draw.ellipse(
        [cx - sombra_w, suelo_y - 16, cx + sombra_w, suelo_y + 20],
        fill=(15, 18, 24, 150)
    )

    # Cola si es animal
    if cola:
        punta_cola_x = cx - 95 * escala + math.sin(t_anim * 6.0) * 22
        punta_cola_y = cy_cadera - 45 * escala + math.cos(t_anim * 5.0) * 18
        draw.line([(cx - 18 * escala, cy_cadera), (punta_cola_x, punta_cola_y)], fill=col_piel, width=int(18 * escala))

    # Piernas articuladas (muslo + pantorrilla + zapato)
    fase_pierna = 0.0
    if accion == "caminar_adelante":
        fase_pierna = math.sin(t_anim * 7.0) * 0.55
    elif accion == "correr_rapido":
        fase_pierna = math.sin(t_anim * 13.0) * 0.95
    elif accion == "saltar_emocionado":
        fase_pierna = 0.42

    for lado, mult in (("izq", -1), ("der", 1)):
        ang = fase_pierna * mult
        cad_x = cx + mult * 22 * escala
        rod_x = cad_x + math.sin(ang) * 75 * escala
        rod_y = cy_cadera + math.cos(ang) * 75 * escala
        pie_x = rod_x + math.sin(ang * 0.7) * 75 * escala
        pie_y = min(suelo_y, rod_y + math.cos(ang * 0.7) * 75 * escala)

        draw.line([(cad_x, cy_cadera), (rod_x, rod_y)], fill=contorno, width=int(26 * escala))
        draw.line([(cad_x, cy_cadera), (rod_x, rod_y)], fill=col_bot, width=int(18 * escala))
        draw.line([(rod_x, rod_y), (pie_x, pie_y)], fill=contorno, width=int(24 * escala))
        draw.line([(rod_x, rod_y), (pie_x, pie_y)], fill=col_bot, width=int(16 * escala))
        # Calzado
        draw.rounded_rectangle(
            [pie_x - 16 * escala, pie_y - 12 * escala, pie_x + 34 * escala, pie_y + 12 * escala],
            radius=10, fill=col_det, outline=contorno, width=4
        )

    # Torso con vestimenta
    hombro_x = cx + inclinacion * escala
    hombro_y = cy_cadera - 145 * escala
    torso_pts = [
        (hombro_x - 46 * escala, hombro_y),
        (hombro_x + 46 * escala, hombro_y),
        (cx + 36 * escala, cy_cadera + 10 * escala),
        (cx - 36 * escala, cy_cadera + 10 * escala),
    ]
    draw.polygon(torso_pts, fill=col_top, outline=contorno)
    # Detalle central de ropa (corbata / cremallera / emblema)
    draw.line([(hombro_x, hombro_y + 12 * escala), (cx, cy_cadera)], fill=col_det, width=int(8 * escala))

    # Brazos articulados según acción
    for lado, mult in (("izq", -1), ("der", 1)):
        hom_x = hombro_x + mult * 44 * escala
        hom_y = hombro_y + 14 * escala

        if accion == "celebrar_brazos_arriba":
            codo_x = hom_x + mult * 45 * escala
            codo_y = hom_y - 55 * escala + math.sin(t_anim * 9.0 + mult) * 12
            mano_x = codo_x + mult * 20 * escala
            mano_y = codo_y - 65 * escala
        elif accion == "senalar_arriba" and mult == 1:
            codo_x = hom_x + 55 * escala
            codo_y = hom_y - 45 * escala
            mano_x = codo_x + 45 * escala
            mano_y = codo_y - 60 * escala + math.sin(t_anim * 8.0) * 8
        elif accion == "senalar_lado" and mult == 1:
            codo_x = hom_x + 65 * escala
            codo_y = hom_y - 5 * escala
            mano_x = codo_x + 65 * escala + math.sin(t_anim * 8.0) * 10
            mano_y = codo_y - 10 * escala
        elif accion == "pensando_mano_menton" and mult == 1:
            codo_x = hom_x + 45 * escala
            codo_y = hom_y + 20 * escala
            mano_x = hombro_x + 15 * escala
            mano_y = hombro_y - 32 * escala
        elif accion == "asustado_temblando":
            codo_x = hom_x + mult * 32 * escala
            codo_y = hom_y - 25 * escala
            mano_x = hombro_x + mult * 28 * escala
            mano_y = hombro_y - 55 * escala
        elif accion in ("caminar_adelante", "correr_rapido"):
            swing = math.sin(t_anim * (13.0 if accion == "correr_rapido" else 7.0)) * (-mult) * 55 * escala
            codo_x = hom_x + swing * 0.6
            codo_y = hom_y + 52 * escala
            mano_x = codo_x + swing * 0.6
            mano_y = codo_y + 45 * escala
        else:
            # Gesticulando al narrar
            gesto = math.sin(t_anim * 6.5 + mult * 1.4) * 26 * escala
            codo_x = hom_x + mult * 36 * escala
            codo_y = hom_y + 38 * escala - abs(gesto) * 0.4
            mano_x = codo_x + mult * 28 * escala
            mano_y = codo_y - 18 * escala + gesto

        draw.line([(hom_x, hom_y), (codo_x, codo_y)], fill=contorno, width=int(22 * escala))
        draw.line([(hom_x, hom_y), (codo_x, codo_y)], fill=col_top, width=int(15 * escala))
        draw.line([(codo_x, codo_y), (mano_x, mano_y)], fill=contorno, width=int(20 * escala))
        draw.line([(codo_x, codo_y), (mano_x, mano_y)], fill=col_piel, width=int(13 * escala))
        draw.ellipse(
            [mano_x - 14 * escala, mano_y - 14 * escala, mano_x + 14 * escala, mano_y + 14 * escala],
            fill=col_piel, outline=contorno, width=4
        )

    # Cabeza expresiva
    cab_r = 68 * escala
    cab_x = hombro_x + 4 * escala
    cab_y = hombro_y - cab_r - 12 * escala

    if orejas:
        draw.polygon([
            (cab_x - 52 * escala, cab_y - 25 * escala),
            (cab_x - 36 * escala, cab_y - 95 * escala),
            (cab_x - 10 * escala, cab_y - 48 * escala)
        ], fill=col_piel, outline=contorno)
        draw.polygon([
            (cab_x + 52 * escala, cab_y - 25 * escala),
            (cab_x + 36 * escala, cab_y - 95 * escala),
            (cab_x + 10 * escala, cab_y - 48 * escala)
        ], fill=col_piel, outline=contorno)

    draw.ellipse(
        [cab_x - cab_r, cab_y - cab_r, cab_x + cab_r, cab_y + cab_r],
        fill=col_piel, outline=contorno, width=grosor_linea
    )

    # Ojos y cejas expresivas
    ojo_y = cab_y - 10 * escala
    for mult in (-1, 1):
        ox = cab_x + mult * 24 * escala
        radio_ojo = 13 * escala if expresion in ("sorprendido", "asustado") else 10 * escala
        draw.ellipse([ox - radio_ojo, ojo_y - radio_ojo, ox + radio_ojo, ojo_y + radio_ojo], fill=(255, 255, 255), outline=contorno, width=3)
        draw.ellipse([ox - 5 * escala, ojo_y - 5 * escala, ox + 7 * escala, ojo_y + 5 * escala], fill=contorno)

        # Cejas
        if expresion == "enojado":
            draw.line([(ox - 14 * escala, ojo_y - 18 * escala + mult * 6), (ox + 14 * escala, ojo_y - 18 * escala - mult * 6)], fill=contorno, width=5)
        elif expresion in ("sorprendido", "asustado"):
            draw.arc([ox - 14 * escala, ojo_y - 28 * escala, ox + 14 * escala, ojo_y - 12 * escala], 180, 360, fill=contorno, width=4)
        else:
            draw.line([(ox - 12 * escala, ojo_y - 18 * escala), (ox + 12 * escala, ojo_y - 18 * escala)], fill=contorno, width=4)

    # Boca animada (lip-sync al hablar)
    boca_y = cab_y + 26 * escala
    apertura = abs(math.sin(t_anim * 16.0)) * 16 * escala if hablando else 4 * escala
    if expresion in ("sorprendido", "asustado"):
        draw.ellipse([cab_x - 15 * escala, boca_y - 14 * escala, cab_x + 15 * escala, boca_y + 16 * escala], fill=(150, 35, 45), outline=contorno, width=4)
    elif apertura > 5 * escala:
        draw.ellipse([cab_x - 20 * escala, boca_y - apertura * 0.5, cab_x + 20 * escala, boca_y + apertura], fill=(175, 40, 50), outline=contorno, width=4)
    else:
        draw.arc([cab_x - 22 * escala, boca_y - 10 * escala, cab_x + 22 * escala, boca_y + 12 * escala], 10, 170, fill=contorno, width=5)

    # Accesorio de cabeza contextual
    if accesorio == "casco_espacial":
        draw.ellipse(
            [cab_x - cab_r * 1.24, cab_y - cab_r * 1.24, cab_x + cab_r * 1.24, cab_y + cab_r * 1.24],
            outline=(210, 240, 255), width=8
        )
        draw.arc(
            [cab_x - cab_r * 1.05, cab_y - cab_r * 1.05, cab_x + cab_r * 0.4, cab_y + cab_r * 0.4],
            195, 265, fill=(255, 255, 255), width=6
        )
    elif accesorio == "corona":
        pts_c = [
            (cab_x - 42 * escala, cab_y - cab_r + 6),
            (cab_x - 46 * escala, cab_y - cab_r - 36 * escala),
            (cab_x - 18 * escala, cab_y - cab_r - 14 * escala),
            (cab_x, cab_y - cab_r - 44 * escala),
            (cab_x + 18 * escala, cab_y - cab_r - 14 * escala),
            (cab_x + 46 * escala, cab_y - cab_r - 36 * escala),
            (cab_x + 42 * escala, cab_y - cab_r + 6),
        ]
        draw.polygon(pts_c, fill=(255, 210, 40), outline=contorno)
    elif accesorio == "sombrero":
        draw.ellipse([cab_x - 85 * escala, cab_y - cab_r - 8 * escala, cab_x + 85 * escala, cab_y - cab_r + 14 * escala], fill=col_det, outline=contorno, width=4)
        draw.rounded_rectangle([cab_x - 48 * escala, cab_y - cab_r - 52 * escala, cab_x + 48 * escala, cab_y - cab_r + 4 * escala], radius=12, fill=col_det, outline=contorno, width=4)
    elif accesorio == "gafas":
        draw.rectangle([cab_x - 44 * escala, ojo_y - 14 * escala, cab_x - 6 * escala, ojo_y + 14 * escala], fill=(20, 25, 35), outline=col_det, width=4)
        draw.rectangle([cab_x + 6 * escala, ojo_y - 14 * escala, cab_x + 44 * escala, ojo_y + 14 * escala], fill=(20, 25, 35), outline=col_det, width=4)
        draw.line([(cab_x - 6 * escala, ojo_y), (cab_x + 6 * escala, ojo_y)], fill=col_det, width=4)


def dibujar_particulas_hd(draw, w, h, efecto, t_anim):
    if not efecto or efecto == "ninguno":
        return

    if efecto == "chispas_fuego":
        for i in range(28):
            cx = int((i * 43 + math.sin(t_anim * 3.5 + i) * 45) % (w - 30)) + 15
            cy = h - 380 - int((t_anim * 310 + i * 72) % 1350)
            r = 5 + (i % 5)
            col = (255, 210, 60, 210) if i % 2 == 0 else (255, 110, 30, 200)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)

    elif efecto == "nieve_ceniza":
        for i in range(34):
            nx = int((i * 37 + math.sin(t_anim * 1.8 + i) * 40) % (w - 30)) + 15
            ny = int((t_anim * 150 + i * 68) % (h - 360)) + 60
            r = 4 + (i % 4)
            draw.ellipse([nx - r, ny - r, nx + r, ny + r], fill=(245, 248, 255, 190))

    elif efecto == "burbujas_energia":
        for i in range(20):
            bx = int((i * 59 + math.cos(t_anim * 2.2 + i) * 50) % (w - 40)) + 20
            by = h - 380 - int((t_anim * 190 + i * 95) % 1300)
            r = 10 + (i % 8)
            draw.ellipse([bx - r, by - r, bx + r, by + r], outline=(80, 200, 255, 190), width=3)

    elif efecto == "brillos_magia":
        for i in range(24):
            sx = int((i * 51 + 45) % (w - 50)) + 25
            sy = int((i * 89 + 140) % 1350) + 100
            tam = int(7 + 7 * math.sin(t_anim * 6.5 + i))
            if tam > 2:
                draw.ellipse([sx - tam, sy - tam, sx + tam, sy + tam], fill=(255, 250, 210, 215))

    elif efecto == "dinero_volando":
        for i in range(16):
            bx = int((i * 71 + math.sin(t_anim * 2.6 + i) * 60) % (w - 60)) + 30
            by = int((t_anim * 220 + i * 125) % (h - 360)) + 80
            draw.rounded_rectangle([bx - 22, by - 14, bx + 22, by + 14], radius=6, fill=(40, 200, 100, 210), outline=(15, 30, 20), width=3)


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
    ty = 1545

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
    idx, esc, prot, estilo, trabajo, fps, w, h = args
    mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
    asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
    dur_voz = obtener_duracion(mp3_path)
    dur = dur_voz + 0.30
    total_frames = int(math.ceil(dur * fps))

    sfx_wav = os.path.join(trabajo, f"sfx_{idx}.wav")
    generar_sfx_escena(sfx_wav, dur, tipo_sfx=esc.get("sfx", "whoosh"))

    col_top = parsear_hex(esc.get("color_cielo_arriba"), (22, 34, 62))
    col_bot = parsear_hex(esc.get("color_cielo_abajo"), (58, 92, 145))
    col_suelo = parsear_hex(esc.get("color_suelo"), (42, 52, 68))

    lienzo_w, lienzo_h = int(w * 1.16), int(h * 1.16)
    fondo_base = dibujar_fondo_degradado(lienzo_w, lienzo_h, col_top, col_bot, col_suelo, estilo=estilo)

    movimiento = esc.get("movimiento_camara", "zoom_in")
    efecto = esc.get("efecto_particulas", "ninguno")
    elementos = esc.get("elementos_escenario", [])

    frames_dir = os.path.join(trabajo, f"frames_{idx}")
    os.makedirs(frames_dir, exist_ok=True)

    for f_i in range(total_frames):
        t_anim = f_i / fps
        progreso = min(1.0, f_i / max(1, int(dur_voz * fps)))
        hablando = (t_anim <= dur_voz)

        escena_img = fondo_base.copy()
        draw_esc = ImageDraw.Draw(escena_img)
        dibujar_elementos_escenario(draw_esc, lienzo_w, lienzo_h, elementos, t_anim, estilo=estilo)
        dibujar_personaje_articulado(draw_esc, lienzo_w, lienzo_h, prot, esc, t_anim, hablando=hablando, estilo=estilo)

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

        capa_fx = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw_fx = ImageDraw.Draw(capa_fx)
        dibujar_particulas_hd(draw_fx, w, h, efecto, t_anim)
        frame = Image.alpha_composite(frame.convert("RGBA"), capa_fx).convert("RGB")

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
        guion = generar_guion_animado(tema, estilo=estilo)
        escenas = guion["escenas"][:9]
        prot = guion.get("protagonista", {})
        titulo_tema = guion.get("titulo", tema)

        fps = 30
        w, h = 1080, 1920
        tareas_render = [
            (i, escenas[i], prot, estilo, trabajo, fps, w, h)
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
