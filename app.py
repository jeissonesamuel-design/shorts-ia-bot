import os
import re
import io
import json
import time
import math
import wave
import shutil
import struct
import random
import asyncio
import threading
import subprocess
from concurrent.futures import ThreadPoolExecutor
import requests
import edge_tts
from flask import Flask, request, jsonify
from PIL import Image, ImageDraw, ImageFont
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

try:
    import cairosvg
    TIENE_CAIROSVG = True
except Exception:
    TIENE_CAIROSVG = False

app = Flask(__name__)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "9103296553:AAH8ZMBJbT-3_EMSBLKle9vWFNaeo8TmMlE")
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
DEFAULT_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "5932108293")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MARCA_DE_AGUA = os.environ.get("WATERMARK_TEXT", "").strip()
RENDER_APP_URL = os.environ.get("RENDER_EXTERNAL_URL", "https://shorts-ia-bot.onrender.com").rstrip("/")

CATEGORIAS_VIRALES = [
    "retos extremos de resistencia física y mental en el gimnasio o entrenamiento",
    "historias reales sorprendentes de países, eventos históricos y personajes únicos",
    "relatos épicos, fábulas filosóficas e historias antiguas con giros inesperados",
    "psicología práctica, comportamiento humano y experimentos sociales reales",
    "misterios científicos, escalas del universo y paradojas explicadas visualmente"
]

HISTORIAL_TEMAS = []


def enviar_mensaje(chat_id, texto):
    if not chat_id:
        return
    try:
        requests.post(f"{TELEGRAM_API}/sendMessage", json={"chat_id": chat_id, "text": texto}, timeout=15)
    except Exception as e:
        print("Error Telegram msg:", e)


def enviar_video(chat_id, ruta_video, caption=""):
    if not chat_id:
        return
    try:
        with open(ruta_video, "rb") as f:
            requests.post(
                f"{TELEGRAM_API}/sendVideo",
                data={"chat_id": chat_id, "caption": caption},
                files={"video": f},
                timeout=120
            )
    except Exception as e:
        print("Error Telegram video:", e)


def mantener_render_despierto(evento_fin):
    while not evento_fin.wait(210):
        try:
            requests.get(f"{RENDER_APP_URL}/", timeout=10)
        except Exception:
            pass


def limpiar_json_ia(texto_crudo):
    texto_crudo = texto_crudo.strip()
    bloque = re.search(r"\{.*\}", texto_crudo, re.DOTALL)
    if bloque:
        return json.loads(bloque.group(0))
    return json.loads(texto_crudo)


def obtener_modelos_gemini_disponibles():
    modelos_base = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"]
    try:
        r = requests.get(
            f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}",
            timeout=15
        )
        if r.status_code == 200:
            detectados = []
            for m in r.json().get("models", []):
                nombre = m.get("name", "").replace("models/", "")
                metodos = m.get("supportedGenerationMethods", [])
                if "generateContent" in metodos and "flash" in nombre and "tts" not in nombre and "image" not in nombre:
                    detectados.append(nombre)
            for d in detectados:
                if d not in modelos_base:
                    modelos_base.append(d)
    except Exception:
        pass
    return modelos_base


def llamar_gemini(prompt, json_mode=False, timeout=95):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY no configurada en las variables de entorno de Render.")

    modelos = obtener_modelos_gemini_disponibles()
    ultimo_error = None

    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.75,
                "maxOutputTokens": 8192
            }
        }
        if json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"

        try:
            r = requests.post(url, json=payload, timeout=timeout)
            if r.status_code == 200:
                data = r.json()
                candidatos = data.get("candidates", [])
                if candidatos:
                    partes = candidatos[0].get("content", {}).get("parts", [])
                    texto = "".join(p.get("text", "") for p in partes).strip()
                    if texto:
                        return texto
            ultimo_error = f"HTTP {r.status_code} ({modelo}): {r.text[:220]}"
        except Exception as e:
            ultimo_error = f"{modelo}: {e}"

    raise RuntimeError(f"Fallo en Gemini API: {ultimo_error}")


def llamar_ia_texto(prompt, json_mode=False, timeout=95):
    if GEMINI_API_KEY:
        return llamar_gemini(prompt, json_mode=json_mode, timeout=timeout)

    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "model": "openai",
        "seed": random.randint(1, 999999)
    }
    if json_mode:
        payload["jsonMode"] = True
    r = requests.post("https://text.pollinations.ai/", json=payload, timeout=timeout)
    return r.text.strip()


def generar_tema_nuevo_ia():
    cat = random.choice(CATEGORIAS_VIRALES)
    evitar = ", ".join(HISTORIAL_TEMAS[-8:]) if HISTORIAL_TEMAS else "ninguno"
    prompt = (
        f"Inventa UN solo tema viral, visual e intrigante para un YouTube Short animado "
        f"en español dentro de la categoría: '{cat}'. "
        f"No repitas ninguno de estos temas anteriores: [{evitar}]. "
        f"Responde únicamente con la frase del tema (máximo 14 palabras), sin comillas ni explicaciones."
    )
    try:
        tema = llamar_ia_texto(prompt, json_mode=False, timeout=30).strip('"').strip("'")
        if 10 <= len(tema) <= 130:
            HISTORIAL_TEMAS.append(tema)
            return tema
    except Exception as e:
        print("Error tema IA:", e)

    respaldo = f"La historia real detrás de {cat} que casi nadie conoce"
    HISTORIAL_TEMAS.append(respaldo)
    return respaldo


def generar_guion_y_svgs_ia(tema):
    acciones_validas = [
        "presumir_pesas", "entrar_sorpresa", "alzar_mazo", "caer_plancha",
        "flexiones_esfuerzo", "intentar_levantar", "flexiones_aura",
        "escribir_libreta", "colapsar_suelo", "golpear_grietas", "victoria_final"
    ]
    movimientos_validos = ["zoom_in", "zoom_out", "pan_izq", "pan_der", "fijo"]

    prompt_guion = (
        f"Eres director de animación y guionista de YouTube Shorts al estilo exacto de 'unminutodeporques'.\n"
        f"Crea una historia narrativa atrapante de ~50 segundos (entre 135 y 150 palabras en total) sobre: '{tema}'.\n"
        f"Divide la historia en 8 escenas secuenciales (17-19 palabras cada una) manteniendo CONSISTENCIA TOTAL de escenario y personajes.\n"
        f"Define:\n"
        f"1. 'escenario_base': Descripción del lugar principal donde ocurre la historia (paredes, suelo con baldosas, iluminación, objetos de fondo).\n"
        f"2. 'protagonista': Nombre, color de ropa en hex (ej '#2563EB'), color de franja/detalle en hex ('#1E3A8A'), color de pelo ('#5C3A21') y color de zapatos ('#DC2626').\n"
        f"3. 'antagonista': Rol (ej 'encapuchado' o 'rival'), color de túnica/ropa en hex ('#7F1D1D') y color de detalle dorado ('#FACC15').\n"
        f"4. 'escenas': Lista de 8 objetos con:\n"
        f"   - 'texto': Frase narrada de 17-19 palabras con ritmo ágil.\n"
        f"   - 'accion': Elige la acción exacta que mejor encaja con la frase entre: {acciones_validas}.\n"
        f"   - 'movimiento': 'zoom_in' | 'zoom_out' | 'pan_izq' | 'pan_der' | 'fijo'.\n"
        f"   - 'detalle_fondo': Qué cambia en el fondo en esta escena (ej 'reloj en 00:00:01', 'reloj en 13:00:00', 'primer plano libreta PRUEBA SUPERADA').\n"
        f"Devuelve SOLO JSON válido:\n"
        f'{{"titulo": "Título max 60 chars", "descripcion": "Descripción corta", '
        f'"escenario_base": "...", '
        f'"protagonista": {{"nombre": "Mateo", "ropa": "#2563EB", "detalle": "#1E3A8A", "pelo": "#5C3A21", "zapatos": "#DC2626"}}, '
        f'"antagonista": {{"ropa": "#7F1D1D", "detalle": "#FACC15"}}, '
        f'"escenas": [{{"texto": "...", "accion": "...", "movimiento": "...", "detalle_fondo": "..."}}]}}'
    )

    respuesta = llamar_ia_texto(prompt_guion, json_mode=True, timeout=65)
    data = limpiar_json_ia(respuesta)
    escenas = data.get("escenas", [])[:8]
    if len(escenas) < 4:
        raise RuntimeError("La IA devolvió menos de 4 escenas en el guion.")

    for esc in escenas:
        if esc.get("accion") not in acciones_validas:
            esc["accion"] = "presumir_pesas"
        if esc.get("movimiento") not in movimientos_validos:
            esc["movimiento"] = "zoom_in"

    escenario_base = data.get("escenario_base", tema)

    # Generamos el escenario base + variaciones de plano en paralelo para máxima coherencia visual
    def preparar_fondo(esc_item):
        det = esc_item.get("detalle_fondo", "")
        accion = esc_item.get("accion", "")
        esc_item["svg_fondo"] = pedir_svg_fondo_ia(tema, escenario_base, det, accion)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(preparar_fondo, escenas))

    data["escenas"] = escenas
    return data


def generar_svg_fondo_respaldo():
    return (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1280' width='720' height='1280'>"
        "<defs><linearGradient id='wall' x1='0' y1='0' x2='0' y2='1'>"
        "<stop offset='0%' stop-color='#273043'/><stop offset='100%' stop-color='#4B5563'/></linearGradient></defs>"
        "<rect x='0' y='0' width='720' height='930' fill='url(#wall)'/>"
        "<rect x='0' y='930' width='720' height='350' fill='#9CA3AF'/>"
        "<line x1='0' y1='930' x2='720' y2='930' stroke='#181A20' stroke-width='5'/>"
        "</svg>"
    )


def pedir_svg_fondo_ia(tema, escenario_base, detalle_fondo, accion):
    es_closeup = accion in ("escribir_libreta", "flexiones_aura")
    encuadre = (
        "PRIMER PLANO (close-up): el fondo se ve ligeramente más grande y enfocado en el centro de acción."
        if es_closeup else
        "PLANO GENERAL LIMPIO: pared/paisaje superior (y=0..930) con iluminación atmosférica (<linearGradient>), "
        "y suelo de baldosas o terreno abajo (y=930..1280) con líneas de perspectiva y horizonte exacto en y=930."
    )
    prompt = (
        f"Dibuja el ESCENARIO DE FONDO en SVG 2D vectorial limpio (720x1280) estilo 'unminutodeporques' "
        f"para '{tema}'. Lugar: {escenario_base}. Detalle de esta escena: {detalle_fondo}.\n"
        f"{encuadre}\n"
        f"REGLAS ESTRICTAS:\n"
        f"1. Responde SOLO con XML válido <svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1280' width='720' height='1280'>...</svg>.\n"
        f"2. Usa degradados suaves (<linearGradient>), colores hexadecimales (#RRGGBB) y contornos limpios (#181A20, stroke-width='3').\n"
        f"3. NO dibujes personas ni texto largo."
    )
    for intento in range(2):
        try:
            resp = llamar_ia_texto(prompt, json_mode=False, timeout=50)
            svg_limpio = sanitizar_svg(resp, detalle_fondo)
            if TIENE_CAIROSVG:
                cairosvg.svg2png(bytestring=svg_limpio.encode("utf-8"), output_width=360, output_height=640)
            return svg_limpio
        except Exception as e:
            print(f"Reintento SVG fondo ({intento + 1}/2): {e}")
    return generar_svg_fondo_respaldo()


def sanitizar_svg(svg_raw, frase_contexto=""):
    match = re.search(r"<svg[\s\S]*?</svg>", svg_raw or "", re.IGNORECASE)
    if not match:
        raise RuntimeError(f"SVG inválido para: {frase_contexto[:40]}")
    svg = match.group(0)
    svg = re.sub(r"<script[\s\S]*?</script>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"<image[\s\S]*?/?>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"<text[\s\S]*?</text>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"<tspan[\s\S]*?</tspan>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", svg)
    if "xmlns=" not in svg:
        svg = svg.replace("<svg", "<svg xmlns='http://www.w3.org/2000/svg'", 1)
    if "viewBox=" not in svg:
        svg = svg.replace("<svg", "<svg viewBox='0 0 720 1280'", 1)
    return svg


def svg_a_imagen_pil(svg_codigo, w=720, h=1280):
    if not TIENE_CAIROSVG:
        raise RuntimeError("cairosvg no está instalado.")
    try:
        png_bytes = cairosvg.svg2png(bytestring=svg_codigo.encode("utf-8"), output_width=w, output_height=h)
    except Exception:
        respaldo = generar_svg_fondo_respaldo()
        png_bytes = cairosvg.svg2png(bytestring=respaldo.encode("utf-8"), output_width=w, output_height=h)
    return Image.open(io.BytesIO(png_bytes)).convert("RGB")


def hex_a_rgb(hx, defecto=(37, 99, 235)):
    if not hx or not isinstance(hx, str):
        return defecto
    hx = hx.strip().lstrip("#")
    if len(hx) == 6:
        try:
            return tuple(int(hx[i:i+2], 16) for i in (0, 2, 4))
        except Exception:
            pass
    return defecto


# ==============================================================================
# MOTOR DE ANIMACIÓN ARTICULADA ESTILO @unminutodeporques (CERO PIEZAS SUELTAS)
# ==============================================================================

def dibujar_cabeza_expresiva(draw, cx, cy, radio, color_pelo, expresion="confiado", t_anim=0.0):
    negro = (20, 22, 28)
    blanco = (252, 252, 255)
    # Piel ligeramente sonrojada si está en esfuerzo máximo
    piel = (255, 228, 210) if expresion in ("esfuerzo", "aura", "agrietar") else blanco

    # Orejas
    draw.ellipse([cx - radio - 9, cy - 8, cx - radio + 7, cy + 12], fill=piel, outline=negro, width=4)
    draw.ellipse([cx + radio - 7, cy - 8, cx + radio + 9, cy + 12], fill=piel, outline=negro, width=4)

    # Cabeza redonda
    draw.ellipse([cx - radio, cy - radio, cx + radio, cy + radio], fill=piel, outline=negro, width=5)

    # Cabello superior estilo @unminutodeporques
    if color_pelo:
        draw.pieslice([cx - radio, cy - radio - 2, cx + radio, cy + 8], start=185, end=355, fill=color_pelo, outline=negro, width=4)

    # Ojos y cejas según expresión
    oj_y = cy - 4
    if expresion in ("aura", "esfuerzo"):
        # Ojos brillantes dorados con halo
        dorado = (255, 204, 38)
        for ox in (cx - 22, cx + 22):
            draw.ellipse([ox - 16, oj_y - 16, ox + 16, oj_y + 16], fill=(255, 225, 110))
            draw.ellipse([ox - 11, oj_y - 11, ox + 11, oj_y + 11], fill=dorado, outline=negro, width=3)
            draw.ellipse([ox - 3, oj_y - 3, ox + 3, oj_y + 3], fill=(255, 250, 220))
    elif expresion == "colapsado":
        # Ojos cerrados en ><
        for ox, sgn in ((cx - 22, 1), (cx + 22, -1)):
            draw.line([(ox - 9 * sgn, oj_y - 8), (ox + 7 * sgn, oj_y), (ox - 9 * sgn, oj_y + 8)], fill=negro, width=4)
    elif expresion == "sorpresa":
        for ox in (cx - 22, cx + 22):
            draw.ellipse([ox - 13, oj_y - 13, ox + 13, oj_y + 13], fill=blanco, outline=negro, width=3)
            draw.ellipse([ox - 4, oj_y - 4, ox + 4, oj_y + 4], fill=negro)
    else:
        for ox in (cx - 22, cx + 22):
            draw.ellipse([ox - 11, oj_y - 11, ox + 11, oj_y + 11], fill=blanco, outline=negro, width=3)
            draw.ellipse([ox - 4, oj_y - 4, ox + 4, oj_y + 4], fill=negro)

    # Cejas expresivas
    if expresion in ("esfuerzo", "agrietar", "victoria"):
        draw.line([(cx - 34, oj_y - 18), (cx - 10, oj_y - 11)], fill=negro, width=5)
        draw.line([(cx + 34, oj_y - 18), (cx + 10, oj_y - 11)], fill=negro, width=5)
    elif expresion == "sorpresa":
        draw.arc([cx - 34, oj_y - 24, cx - 10, oj_y - 10], start=190, end=350, fill=negro, width=4)
        draw.arc([cx + 10, oj_y - 24, cx + 34, oj_y - 10], start=190, end=350, fill=negro, width=4)
    else:
        draw.line([(cx - 33, oj_y - 15), (cx - 11, oj_y - 15)], fill=negro, width=4)
        draw.line([(cx + 11, oj_y - 15), (cx + 33, oj_y - 15)], fill=negro, width=4)

    # Boca animada al hablar o apretando dientes
    by = cy + 28
    habla = abs(math.sin(t_anim * 11.0)) > 0.45
    if expresion in ("esfuerzo", "agrietar"):
        # Dientes apretados en cuadrícula (idéntico al video)
        draw.rounded_rectangle([cx - 18, by - 9, cx + 18, by + 9], radius=6, fill=blanco, outline=negro, width=4)
        draw.line([(cx - 16, by), (cx + 16, by)], fill=negro, width=3)
        draw.line([(cx - 6, by - 8), (cx - 6, by + 8)], fill=negro, width=3)
        draw.line([(cx + 6, by - 8), (cx + 6, by + 8)], fill=negro, width=3)
    elif expresion in ("confiado", "victoria"):
        if habla:
            draw.chord([cx - 18, by - 10, cx + 18, by + 12], start=0, end=180, fill=(180, 40, 55), outline=negro, width=4)
        else:
            draw.arc([cx - 16, by - 8, cx + 16, by + 10], start=15, end=165, fill=negro, width=4)
    elif expresion == "sorpresa":
        draw.ellipse([cx - 10, by - 9, cx + 10, by + 11], fill=(160, 35, 50), outline=negro, width=4)
    else:
        draw.arc([cx - 14, by - 2, cx + 14, by + 12], start=195, end=345, fill=negro, width=4)


def dibujar_personaje_de_pie(draw, foot_x, foot_y, colores, t_anim, modo="normal", fase=0.0):
    negro = (20, 22, 28)
    ropa = colores["ropa"]
    detalle = colores["detalle"]
    zapatos = colores["zapatos"]
    pelo = colores["pelo"]

    # Sombra en el piso
    draw.ellipse([foot_x - 48, foot_y - 10, foot_x + 48, foot_y + 10], fill=(35, 40, 50, 120))

    # Piernas sólidas conectadas a cadera y zapatos
    hip_y = foot_y - 125
    for sgn in (-1, 1):
        lx = foot_x + sgn * 18
        draw.line([(lx, hip_y), (lx, foot_y - 8)], fill=negro, width=7)
        draw.rounded_rectangle([lx - 14, foot_y - 14, lx + 18, foot_y + 2], radius=7, fill=zapatos, outline=negro, width=3)

    # Torso cápsula con franjas deportivas
    torso_top = hip_y - 125
    draw.rounded_rectangle([foot_x - 44, torso_top, foot_x + 44, hip_y + 8], radius=34, fill=ropa, outline=negro, width=5)
    draw.line([(foot_x - 16, torso_top + 6), (foot_x - 16, hip_y + 4)], fill=detalle, width=5)
    draw.line([(foot_x + 16, torso_top + 6), (foot_x + 16, hip_y + 4)], fill=detalle, width=5)
    # Cinturón
    draw.rectangle([foot_x - 43, hip_y - 26, foot_x + 43, hip_y - 12], fill=negro)

    # Brazos articulados según modo
    sh_y = torso_top + 32
    if modo == "pesas":
        # Levanta mancuernas alternando/subiendo
        lift = int(math.sin(t_anim * 5.0 + fase) * 18)
        for sgn in (-1, 1):
            sh_x = foot_x + sgn * 42
            elb_x = sh_x + sgn * 28
            elb_y = sh_y + 10
            hand_x = elb_x + sgn * 6
            hand_y = sh_y - 38 + lift
            draw.line([(sh_x, sh_y), (elb_x, elb_y), (hand_x, hand_y)], fill=negro, width=7)
            # Mancuerna
            draw.line([(hand_x - 22, hand_y), (hand_x + 22, hand_y)], fill=(75, 85, 99), width=6)
            draw.rectangle([hand_x - 26, hand_y - 14, hand_x - 16, hand_y + 14], fill=(220, 38, 38), outline=negro, width=2)
            draw.rectangle([hand_x + 16, hand_y - 14, hand_x + 26, hand_y + 14], fill=(220, 38, 38), outline=negro, width=2)
            draw.ellipse([hand_x - 8, hand_y - 8, hand_x + 8, hand_y + 8], fill=(252, 252, 255), outline=negro, width=3)
    elif modo == "sorpresa":
        # Manos a la cabeza asustado
        for sgn in (-1, 1):
            sh_x = foot_x + sgn * 42
            elb_x = sh_x + sgn * 32
            elb_y = sh_y - 25
            hand_x = foot_x + sgn * 52
            hand_y = torso_top - 55
            draw.line([(sh_x, sh_y), (elb_x, elb_y), (hand_x, hand_y)], fill=negro, width=7)
            draw.ellipse([hand_x - 8, hand_y - 8, hand_x + 8, hand_y + 8], fill=(252, 252, 255), outline=negro, width=3)
    elif modo == "cintura":
        # Brazos en jarra victorioso
        for sgn in (-1, 1):
            sh_x = foot_x + sgn * 42
            elb_x = sh_x + sgn * 30
            elb_y = sh_y + 38
            hand_x = foot_x + sgn * 42
            hand_y = hip_y - 18
            draw.line([(sh_x, sh_y), (elb_x, elb_y), (hand_x, hand_y)], fill=negro, width=7)
    else:
        # Gesticulación natural al hablar
        ang = math.sin(t_anim * 4.5 + fase) * 14
        for sgn in (-1, 1):
            sh_x = foot_x + sgn * 42
            hand_x = sh_x + sgn * 24
            hand_y = sh_y + 42 + int(ang * sgn)
            draw.line([(sh_x, sh_y), (hand_x, hand_y)], fill=negro, width=7)
            draw.ellipse([hand_x - 7, hand_y - 7, hand_x + 7, hand_y + 7], fill=(252, 252, 255), outline=negro, width=3)

    # Cabeza conectada al cuello
    head_y = torso_top - 52 + int(math.sin(t_anim * 4.0 + fase) * 3)
    exp = "victoria" if modo == "cintura" else ("sorpresa" if modo == "sorpresa" else "confiado")
    dibujar_cabeza_expresiva(draw, foot_x, head_y, 56, pelo, expresion=exp, t_anim=t_anim)


def dibujar_encapuchado(draw, foot_x, foot_y, colores_ant, t_anim, accion="alzar_mazo"):
    negro = (20, 22, 28)
    tunica = colores_ant["ropa"]
    dorado = colores_ant["detalle"]

    # Pies
    for sgn in (-1, 1):
        lx = foot_x + sgn * 22
        draw.line([(lx, foot_y - 40), (lx, foot_y - 4)], fill=negro, width=7)
        draw.ellipse([lx - 14, foot_y - 10, lx + 14, foot_y + 4], fill=negro)

    # Túnica larga con bordes dorados
    top_y = foot_y - 295
    poly = [(foot_x - 48, top_y + 30), (foot_x + 48, top_y + 30), (foot_x + 68, foot_y - 25), (foot_x - 68, foot_y - 25)]
    draw.polygon(poly, fill=tunica, outline=negro)
    draw.line(poly + [poly[0]], fill=negro, width=5)
    # Ribete dorado central
    draw.line([(foot_x, top_y + 45), (foot_x, foot_y - 28)], fill=dorado, width=4)

    # Capucha oscura con ojos brillantes amarillos
    draw.ellipse([foot_x - 62, top_y - 68, foot_x + 62, top_y + 52], fill=tunica, outline=negro, width=5)
    draw.ellipse([foot_x - 42, top_y - 44, foot_x + 42, top_y + 36], fill=(15, 15, 20), outline=dorado, width=3)
    for ox in (foot_x - 16, foot_x + 16):
        draw.ellipse([ox - 9, top_y - 8, ox + 9, top_y + 4], fill=(255, 215, 64))

    # Brazo alzando mazo dorado o sosteniendo libreta
    sh_x, sh_y = foot_x + 46, top_y + 75
    if accion == "alzar_mazo":
        alz = int((0.5 + 0.5 * math.sin(t_anim * 3.8)) * 65)
        hand_x = sh_x + 48
        hand_y = sh_y - 10 - alz
        draw.line([(sh_x, sh_y), (hand_x, hand_y)], fill=negro, width=7)
        # Mango y cabeza del mazo dorado con brillo
        draw.line([(hand_x, hand_y + 18), (hand_x, hand_y - 52)], fill=(180, 130, 40), width=6)
        draw.rounded_rectangle([hand_x - 24, hand_y - 68, hand_x + 24, hand_y - 40], radius=8, fill=dorado, outline=negro, width=4)
        # Destello blanco
        draw.line([(hand_x + 22, hand_y - 66), (hand_x + 34, hand_y - 66)], fill=(255, 255, 255), width=3)
        draw.line([(hand_x + 28, hand_y - 72), (hand_x + 28, hand_y - 60)], fill=(255, 255, 255), width=3)
    elif accion == "escribir_libreta":
        # Sostiene libreta abierta frente al pecho
        lx, ly = foot_x - 48, top_y + 65
        draw.rectangle([lx, ly, lx + 96, ly + 68], fill=(250, 250, 252), outline=negro, width=4)
        draw.line([(foot_x, ly), (foot_x, ly + 68)], fill=negro, width=3)
        draw.line([(lx + 10, ly + 18), (foot_x - 8, ly + 18)], fill=(120, 130, 145), width=3)
        draw.line([(foot_x + 8, ly + 22), (lx + 86, ly + 22)], fill=(22, 163, 74), width=4)
        draw.line([(foot_x + 8, ly + 38), (lx + 78, ly + 38)], fill=(22, 163, 74), width=4)


def dibujar_personaje_flexiones(draw, suelo_y, colores, t_anim, progreso, modo="esfuerzo"):
    """Dibuja al personaje haciendo flexiones reales (codos doblándose y pecho subiendo/bajando)."""
    negro = (20, 22, 28)
    ropa = colores["ropa"]
    detalle = colores["detalle"]
    zapatos = colores["zapatos"]
    pelo = colores["pelo"]

    # Ciclo real de flexión (0 = arriba brazos estirados, 1 = abajo pecho cerca del suelo)
    if modo == "caer":
        bajada = min(1.0, progreso * 1.4)
    elif modo == "colapsado":
        bajada = 1.0
    elif modo == "grietas":
        bajada = 0.25
    else:
        freq = 9.0 if modo == "aura" else 5.5
        bajada = 0.5 - 0.5 * math.cos(t_anim * freq)

    # Anclaje fijo: pies en x=180, manos en x=455 sobre suelo_y=930
    pie_x, pie_y = 185, suelo_y - 8
    mano_x, mano_y = 450, suelo_y - 4

    # Charco de sudor debajo del pecho
    draw.ellipse([390, suelo_y - 8, 495, suelo_y + 10], fill=(147, 197, 253))

    # Grietas en el cemento si golpeó el piso
    if modo == "grietas":
        for gx in (mano_x - 30, mano_x + 25):
            draw.line([(gx, suelo_y), (gx - 45, suelo_y + 18)], fill=negro, width=4)
            draw.line([(gx, suelo_y), (gx + 50, suelo_y + 22)], fill=negro, width=4)
            draw.line([(gx, suelo_y), (gx - 15, suelo_y + 32)], fill=negro, width=3)

    # Altura del hombro y cadera según la flexión
    hombro_y = (suelo_y - 108) + int(bajada * 58)
    cadera_y = (suelo_y - 68) + int(bajada * 34)
    hombro_x = 435
    cadera_x = 295

    # Piernas desde pies hasta cadera
    draw.line([(pie_x, pie_y), (cadera_x, cadera_y)], fill=negro, width=8)
    draw.rounded_rectangle([pie_x - 14, pie_y - 24, pie_x + 8, pie_y + 6], radius=7, fill=zapatos, outline=negro, width=3)

    # Torso inclinado
    dx = hombro_x - cadera_x
    dy = hombro_y - cadera_y
    ang = math.atan2(dy, dx)
    perp_x = -math.sin(ang) * 38
    perp_y = math.cos(ang) * 38
    p1 = (cadera_x + perp_x, cadera_y + perp_y)
    p2 = (hombro_x + perp_x, hombro_y + perp_y)
    p3 = (hombro_x - perp_x, hombro_y - perp_y)
    p4 = (cadera_x - perp_x, cadera_y - perp_y)
    draw.polygon([p1, p2, p3, p4], fill=ropa, outline=negro)
    draw.line([p1, p2, p3, p4, p1], fill=negro, width=5)
    # Franja deportiva en el costado
    draw.line([(cadera_x, cadera_y), (hombro_x, hombro_y)], fill=detalle, width=6)

    # Vapor subiendo del cuerpo caliente
    if modo in ("esfuerzo", "aura", "colapsado"):
        for vx in (330, 385):
            off_v = int((t_anim * 35) % 28)
            draw.arc([vx - 10, hombro_y - 75 - off_v, vx + 10, hombro_y - 35 - off_v], start=90, end=270, fill=(235, 240, 250), width=4)

    # Brazos articulados con codo real doblándose hacia atrás al bajar
    codo_x = mano_x - 18 - int(bajada * 34)
    codo_y = (hombro_y + mano_y) // 2
    draw.line([(hombro_x - 8, hombro_y + 10), (codo_x, codo_y), (mano_x, mano_y)], fill=negro, width=8)
    draw.ellipse([mano_x - 8, mano_y - 7, mano_x + 8, mano_y + 7], fill=(252, 252, 255), outline=negro, width=3)

    # Destellos de curación muscular en modo aura
    if modo == "aura" and int(t_anim * 8) % 2 == 0:
        sx, sy = hombro_x - 12, hombro_y - 12
        draw.line([(sx - 18, sy), (sx + 18, sy)], fill=(255, 255, 255), width=4)
        draw.line([(sx, sy - 18), (sx, sy + 18)], fill=(255, 255, 255), width=4)

    # Cabeza conectada al cuello
    head_x = hombro_x + 56
    head_y = hombro_y - 12
    exp_map = {
        "caer": "sorpresa",
        "esfuerzo": "esfuerzo",
        "aura": "aura",
        "colapsado": "colapsado",
        "grietas": "agrietar"
    }
    dibujar_cabeza_expresiva(draw, head_x, head_y, 54, pelo, expresion=exp_map.get(modo, "esfuerzo"), t_anim=t_anim)


def renderizar_escena_articulada(img_fondo, esc, guion, t_anim, progreso, w=720, h=1280):
    accion = esc.get("accion", "presumir_pesas")
    movimiento = esc.get("movimiento", "zoom_in")

    prot_raw = guion.get("protagonista", {})
    colores_prot = {
        "ropa": hex_a_rgb(prot_raw.get("ropa"), (37, 99, 235)),
        "detalle": hex_a_rgb(prot_raw.get("detalle"), (30, 58, 138)),
        "pelo": hex_a_rgb(prot_raw.get("pelo"), (92, 58, 33)),
        "zapatos": hex_a_rgb(prot_raw.get("zapatos"), (220, 38, 38))
    }
    ant_raw = guion.get("antagonista", {})
    colores_ant = {
        "ropa": hex_a_rgb(ant_raw.get("ropa"), (127, 29, 29)),
        "detalle": hex_a_rgb(ant_raw.get("detalle"), (250, 204, 21))
    }
    colores_comp1 = {"ropa": (217, 119, 6), "detalle": (146, 64, 14), "pelo": (55, 40, 30), "zapatos": (30, 41, 59)}
    colores_comp2 = {"ropa": (185, 28, 28), "detalle": (127, 29, 29), "pelo": (75, 45, 30), "zapatos": (30, 41, 59)}
    colores_coach = {"ropa": (21, 128, 61), "detalle": (20, 83, 45), "pelo": (107, 114, 128), "zapatos": (30, 41, 59)}

    # Cámara cinematográfica
    if movimiento == "zoom_in":
        escala = 1.0 + progreso * 0.08
        cx_off = 0
    elif movimiento == "zoom_out":
        escala = 1.08 - progreso * 0.08
        cx_off = 0
    elif movimiento == "pan_izq":
        escala = 1.05
        cx_off = int((0.5 - progreso) * 32)
    elif movimiento == "pan_der":
        escala = 1.05
        cx_off = int((progreso - 0.5) * 32)
    else:
        escala = 1.0
        cx_off = 0

    lienzo = img_fondo.copy()
    draw = ImageDraw.Draw(lienzo, "RGBA")
    suelo_y = 930

    if accion == "presumir_pesas":
        dibujar_personaje_de_pie(draw, 165, suelo_y, colores_comp1, t_anim, modo="normal", fase=0.5)
        dibujar_personaje_de_pie(draw, 555, suelo_y, colores_comp2, t_anim, modo="normal", fase=1.3)
        dibujar_personaje_de_pie(draw, 360, suelo_y, colores_prot, t_anim, modo="pesas", fase=0.0)

    elif accion == "entrar_sorpresa":
        dibujar_encapuchado(draw, 175, suelo_y, colores_ant, t_anim, accion="normal")
        dibujar_personaje_de_pie(draw, 360, suelo_y, colores_comp1, t_anim, modo="sorpresa", fase=0.4)
        dibujar_personaje_de_pie(draw, 545, suelo_y, colores_prot, t_anim, modo="normal", fase=1.0)

    elif accion == "alzar_mazo":
        dibujar_encapuchado(draw, 220, suelo_y, colores_ant, t_anim, accion="alzar_mazo")
        dibujar_personaje_de_pie(draw, 505, suelo_y, colores_prot, t_anim, modo="normal", fase=0.8)

    elif accion == "caer_plancha":
        dibujar_encapuchado(draw, 150, suelo_y, colores_ant, t_anim, accion="normal")
        dibujar_personaje_flexiones(draw, suelo_y, colores_prot, t_anim, progreso, modo="caer")

    elif accion == "flexiones_esfuerzo":
        dibujar_personaje_flexiones(draw, suelo_y, colores_prot, t_anim, progreso, modo="esfuerzo")
        dibujar_encapuchado(draw, 595, suelo_y, colores_ant, t_anim, accion="normal")

    elif accion == "intentar_levantar":
        dibujar_personaje_de_pie(draw, 235, suelo_y, colores_coach, t_anim, modo="sorpresa", fase=0.2)
        dibujar_personaje_de_pie(draw, 565, suelo_y, colores_comp2, t_anim, modo="sorpresa", fase=1.1)
        dibujar_personaje_flexiones(draw, suelo_y, colores_prot, t_anim, progreso, modo="esfuerzo")

    elif accion == "flexiones_aura":
        dibujar_personaje_flexiones(draw, suelo_y, colores_prot, t_anim, progreso, modo="aura")

    elif accion == "escribir_libreta":
        dibujar_encapuchado(draw, 360, suelo_y + 20, colores_ant, t_anim, accion="escribir_libreta")

    elif accion == "colapsar_suelo":
        dibujar_personaje_de_pie(draw, 165, suelo_y, colores_coach, t_anim, modo="sorpresa", fase=0.3)
        dibujar_personaje_de_pie(draw, 565, suelo_y, colores_comp2, t_anim, modo="sorpresa", fase=1.2)
        dibujar_personaje_flexiones(draw, suelo_y, colores_prot, t_anim, progreso, modo="colapsado")

    elif accion == "golpear_grietas":
        dibujar_personaje_de_pie(draw, 165, suelo_y, colores_coach, t_anim, modo="sorpresa", fase=0.3)
        dibujar_personaje_de_pie(draw, 565, suelo_y, colores_comp2, t_anim, modo="sorpresa", fase=1.2)
        dibujar_personaje_flexiones(draw, suelo_y, colores_prot, t_anim, progreso, modo="grietas")

    else:  # victoria_final
        dibujar_encapuchado(draw, 185, suelo_y, colores_ant, t_anim, accion="normal")
        dibujar_personaje_de_pie(draw, 440, suelo_y, colores_prot, t_anim, modo="cintura", fase=0.0)

    if escala != 1.0 or cx_off != 0:
        nw, nh = int(w * escala), int(h * escala)
        escalado = lienzo.resize((nw, nh), Image.Resampling.BILINEAR)
        fx = -(nw - w) // 2 + cx_off
        fy = -(nh - h) // 2
        frame = Image.new("RGB", (w, h), (18, 22, 32))
        frame.paste(escalado, (fx, fy))
        return frame

    return lienzo


async def sintetizar_tts(texto, salida_mp3):
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+6%")
    await communicate.save(salida_mp3)


def generar_ambiente_wav(ruta_wav, duracion_seg):
    sample_rate = 22050
    total_samples = int(sample_rate * duracion_seg)
    with wave.open(ruta_wav, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total_samples):
            t = i / sample_rate
            pulso = 0.5 + 0.5 * math.sin(2 * math.pi * 1.1 * t)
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


def dibujar_marca_agua(draw, w, t_anim):
    if not MARCA_DE_AGUA:
        return
    font = cargar_fuente(23)
    tw = draw.textlength(MARCA_DE_AGUA, font=font)
    x = int((w - tw) / 2 + math.sin(t_anim * 1.4) * 14)
    y = 95
    draw.text((x + 2, y + 2), MARCA_DE_AGUA, font=font, fill=(15, 18, 25))
    draw.text((x, y), MARCA_DE_AGUA, font=font, fill=(235, 240, 250))


def dibujar_subtitulo_limpio(draw, w, h, texto_sub, progreso_tiempo):
    palabras = [p for p in texto_sub.split() if p.strip()]
    if not palabras:
        return
    idx = min(len(palabras) - 1, int(progreso_tiempo * len(palabras)))
    palabra = palabras[idx]

    font = cargar_fuente(60)
    tw = draw.textlength(palabra, font=font)
    tx = (w - tw) / 2
    ty = 1015

    for dx in range(-5, 6):
        for dy in range(-5, 6):
            if dx * dx + dy * dy <= 28:
                draw.text((tx + dx, ty + dy), palabra, font=font, fill=(12, 14, 18))

    palabra_limpia = re.sub(r"[^\wáéíóúÁÉÍÓÚñÑ]", "", palabra)
    es_clave = (len(palabra_limpia) >= 6) or (idx == len(palabras) - 1)
    color_txt = (255, 204, 38) if es_clave else (255, 255, 255)
    draw.text((tx, ty), palabra, font=font, fill=color_txt)


def construir_video(tema):
    evento_fin = threading.Event()
    hilo_ping = threading.Thread(target=mantener_render_despierto, args=(evento_fin,), daemon=True)
    hilo_ping.start()

    trabajo = f"/tmp/short_{int(time.time())}_{random.randint(100,999)}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        guion = generar_guion_y_svgs_ia(tema)
        escenas = guion["escenas"][:8]
        titulo_tema = guion.get("titulo", tema)

        fps = 24
        w, h = 720, 1280
        clips_escena = []

        for idx, esc in enumerate(escenas):
            mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
            asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
            dur = obtener_duracion(mp3_path) + 0.25
            total_frames = int(math.ceil(dur * fps))

            img_fondo = svg_a_imagen_pil(esc.get("svg_fondo", ""), w=w, h=h)
            frames_dir = os.path.join(trabajo, f"frames_{idx}")
            os.makedirs(frames_dir, exist_ok=True)

            for f_i in range(total_frames):
                t_anim = f_i / fps
                progreso = min(1.0, f_i / max(1, int((dur - 0.20) * fps)))

                frame = renderizar_escena_articulada(img_fondo, esc, guion, t_anim, progreso, w=w, h=h)
                draw = ImageDraw.Draw(frame)
                dibujar_marca_agua(draw, w, t_anim)
                dibujar_subtitulo_limpio(draw, w, h, esc["texto"], progreso)
                frame.save(os.path.join(frames_dir, f"f_{f_i:05d}.jpg"), quality=86)

            clip_mp4 = os.path.join(trabajo, f"clip_{idx}.mp4")
            subprocess.run([
                "ffmpeg", "-y", "-framerate", str(fps),
                "-i", os.path.join(frames_dir, "f_%05d.jpg"),
                "-i", mp3_path,
                "-af", "apad=pad_dur=0.25",
                "-t", f"{dur:.3f}",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", clip_mp4
            ], check=True)
            clips_escena.append(clip_mp4)
            shutil.rmtree(frames_dir, ignore_errors=True)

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
        generar_ambiente_wav(amb_wav, max(dur_total, 58.0))

        video_final = f"/tmp/final_{int(time.time())}.mp4"
        if dur_total > 56.0:
            factor = min(1.25, dur_total / 53.5)
            v_pts = 1.0 / factor
            subprocess.run([
                "ffmpeg", "-y", "-i", video_unido, "-i", amb_wav,
                "-filter_complex",
                f"[0:v]setpts={v_pts:.4f}*PTS[vout];[0:a]atempo={factor:.4f}[va];[va][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", video_final
            ], check=True)
        else:
            subprocess.run([
                "ffmpeg", "-y", "-i", video_unido, "-i", amb_wav,
                "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", video_final
            ], check=True)

        return video_final, titulo_tema, guion.get("descripcion", tema)
    finally:
        evento_fin.set()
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


def proceso_manual_telegram(chat_id, tema):
    video_path = None
    try:
        motor = "Gemini API" if GEMINI_API_KEY else "respaldo IA"
        enviar_mensaje(chat_id, f"Generando Short (~50s) con {motor} sobre: {tema}...")
        video_path, titulo, _ = construir_video(tema)
        enviar_video(chat_id, video_path, caption=titulo)
    except Exception as e:
        enviar_mensaje(chat_id, f"Error generando video: {e}")
    finally:
        if video_path and os.path.exists(video_path):
            os.remove(video_path)


def proceso_automatico_youtube(chat_id, tema):
    video_path = None
    try:
        if chat_id:
            enviar_mensaje(chat_id, f"Auto-Short iniciado: {tema}")
        video_path, titulo, desc = construir_video(tema)
        link_yt = subir_a_youtube(video_path, titulo, desc)
        if chat_id:
            enviar_mensaje(chat_id, f"Short publicado en YouTube:\n{link_yt}")
    except Exception as e:
        print("Error auto-short:", e)
        if chat_id:
            enviar_mensaje(chat_id, f"Error en subida automática a YouTube: {e}")
    finally:
        if video_path and os.path.exists(video_path):
            os.remove(video_path)


@app.route("/", methods=["GET"])
def home():
    return (
        f"Bot Animación Articulada 24FPS activo (gemini_key={bool(GEMINI_API_KEY)}, cairosvg={TIENE_CAIROSVG}).",
        200
    )


@app.route("/auto-short", methods=["GET", "POST"])
def auto_short():
    tema = generar_tema_nuevo_ia()
    threading.Thread(target=proceso_automatico_youtube, args=(DEFAULT_CHAT_ID, tema)).start()
    return jsonify({"ok": True, "tema": tema}), 200


@app.route(f"/{BOT_TOKEN}", methods=["POST"])
@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(silent=True) or {}
    msg = data.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    texto = msg.get("text", "").strip()

    if chat_id and texto:
        partes = texto.split(None, 1)
        comando = partes[0].split("@")[0].lower()
        argumento = partes[1].strip() if len(partes) > 1 else ""

        if comando == "/start":
            enviar_mensaje(chat_id, f"Bot listo. Tu Chat ID es: {chat_id}\nUsa /short [prompt] o /subir [prompt].")
        elif comando == "/short":
            tema = argumento or generar_tema_nuevo_ia()
            threading.Thread(target=proceso_manual_telegram, args=(chat_id, tema)).start()
        elif comando == "/subir":
            tema = argumento or generar_tema_nuevo_ia()
            threading.Thread(target=proceso_automatico_youtube, args=(chat_id, tema)).start()

    return jsonify({"ok": True}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
