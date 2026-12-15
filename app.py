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
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter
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
    "historias reales sorprendentes de países, eventos históricos y personajes únicos",
    "relatos épicos, fábulas filosóficas e historias antiguas con giros inesperados",
    "psicología práctica, comportamiento humano y experimentos sociales reales",
    "misterios científicos, escalas del universo y paradojas explicadas visualmente",
    "casos de dinero, negocios, inventos locos y decisiones que cambiaron el mundo",
    "supervivencia extrema, hazañas humanas y momentos límite de la historia"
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
                "temperature": 0.8,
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


def generar_guion_y_svgs_ia(tema, estilo="low_poly"):
    acciones_validas = [
        "caminar_grupo", "alzar_objeto", "abrir_brazos_poder", "señalar_debatir",
        "correr_huir", "caer_rodillas", "escribir_pergamino", "luchar_choque",
        "ejercicio_flexiones", "victoria_brazos", "investigar_observar", "celebrar_salto",
        "entregar_objeto", "pensar_duda", "senalar_cielo", "empujar_esfuerzo"
    ]
    objetos_mano_validos = [
        "ninguno", "baston", "espada", "antorcha", "pergamino", "pesas",
        "celular", "maletin_dinero", "pocion_frasco", "corona", "libro", "lupa",
        "microfono", "llave_dorada", "escudo", "mapa", "trofeo", "reloj_arena"
    ]
    efectos_validos = [
        "ninguno", "dinero_volando", "chispas_fuego", "nieve_ceniza",
        "burbujas_energia", "rayos_tormenta", "brillos_magia", "humo_vapor"
    ]
    arquetipos_validos = [
        "normal", "bata_cientifico", "traje_elegante", "encapuchado_misterio",
        "armadura_guerrero", "tunica_antigua", "astronauta_traje"
    ]
    accesorios_validos = ["ninguno", "gafas", "corona", "barba", "casco", "sombrero", "pelo_largo"]
    movimientos_validos = ["zoom_punch", "zoom_in", "zoom_out", "pan_izq", "pan_der", "fijo"]

    es_clay = (estilo == "clay")
    estilo_prompt = (
        "ESTILO VISUAL: Plastilina / Play-Doh Stop-Motion artesanal. Todo debe parecer hecho a mano "
        "con masa, plastilina modelada, texturas de dedos, formas redondeadas y suaves, colores de arcilla."
        if es_clay else
        "ESTILO VISUAL: Low-Poly Geométrico 3D / Facetado Origami. Todo debe estar compuesto de polígonos, "
        "triángulos facetados, planos angulares y aristas geométricas nítidas."
    )

    prompt_guion = (
        f"Eres director de animación y guionista de YouTube Shorts al estilo visual de 'unminutodeporques'.\n"
        f"Crea una historia narrativa atrapante de ~56 segundos (entre 165 y 185 palabras en total) sobre: '{tema}'.\n"
        f"Divide la historia en exactamente 9 escenas secuenciales (18 a 21 palabras cada una) manteniendo CONSISTENCIA TOTAL.\n"
        f"REGLAS DE RETENCIÓN VIRAL OBLIGATORIAS:\n"
        f"1. GANCHO (Escena 1): Empieza en las primeras 8 palabras con una contradicción impactante, pregunta directa o dato imposible. Usa movimiento 'zoom_punch'.\n"
        f"2. BUCLE INFINITO (Escena 9): La última frase debe conectar gramaticalmente con el inicio de la Escena 1 para formar un loop perfecto.\n"
        f"3. 'escenario_base': Lugar principal limpio donde ocurre esta historia (arquitectura, paisaje, colores).\n"
        f"4. 'protagonista' y 'antagonista': Vestuario, colores hex, arquetipo ({arquetipos_validos}) y accesorio ({accesorios_validos}) 100% acordes al tema.\n"
        f"5. {estilo_prompt}\n"
        f"En cada escena incluye:\n"
        f"   - 'texto': Frase narrada de 18 a 21 palabras exactas.\n"
        f"   - 'accion': Elige la acción exacta entre: {acciones_validas}.\n"
        f"   - 'objeto_mano': Objeto en mano entre: {objetos_mano_validos}.\n"
        f"   - 'efecto': Partículas ambientales en vivo entre: {efectos_validos}.\n"
        f"   - 'movimiento': 'zoom_punch' | 'zoom_in' | 'zoom_out' | 'pan_izq' | 'pan_der' | 'fijo'.\n"
        f"   - 'detalle_fondo': Qué se ve en el paisaje/pared de fondo en esta escena (sin flechas ni diagramas).\n"
        f"Devuelve SOLO JSON válido:\n"
        f'{{"titulo": "Título gancho max 58 chars", "descripcion": "Descripción corta", '
        f'"escenario_base": "...", '
        f'"protagonista": {{"ropa": "#2563EB", "detalle": "#FACC15", "pelo": "#5C3A21", "zapatos": "#1E293B", "arquetipo": "normal", "accesorio": "ninguno"}}, '
        f'"antagonista": {{"ropa": "#7F1D1D", "detalle": "#FACC15", "pelo": "#1E293B", "zapatos": "#1E293B", "arquetipo": "traje_elegante", "accesorio": "gafas"}}, '
        f'"escenas": [{{"texto": "...", "accion": "...", "objeto_mano": "...", "efecto": "...", "movimiento": "...", "detalle_fondo": "..."}}]}}'
    )

    respuesta = llamar_ia_texto(prompt_guion, json_mode=True, timeout=65)
    data = limpiar_json_ia(respuesta)
    escenas = data.get("escenas", [])[:9]
    if len(escenas) < 5:
        raise RuntimeError("La IA devolvió menos de 5 escenas en el guion.")

    for clave_p in ("protagonista", "antagonista"):
        p_obj = data.setdefault(clave_p, {})
        if p_obj.get("arquetipo") not in arquetipos_validos:
            p_obj["arquetipo"] = "normal"
        if p_obj.get("accesorio") not in accesorios_validos:
            p_obj["accesorio"] = "ninguno"

    for idx_e, esc in enumerate(escenas):
        if esc.get("accion") not in acciones_validas:
            esc["accion"] = "señalar_debatir"
        if esc.get("objeto_mano") not in objetos_mano_validos:
            esc["objeto_mano"] = "ninguno"
        if esc.get("efecto") not in efectos_validos:
            esc["efecto"] = "ninguno"
        if esc.get("movimiento") not in movimientos_validos:
            esc["movimiento"] = "zoom_punch" if idx_e == 0 else "zoom_in"
        if idx_e == 0:
            esc["movimiento"] = "zoom_punch"

    escenario_base = data.get("escenario_base", tema)

    def preparar_recursos_escena(esc_item):
        det = esc_item.get("detalle_fondo", "")
        accion = esc_item.get("accion", "")
        esc_item["svg_fondo"] = pedir_svg_fondo_ia(tema, escenario_base, det, accion, estilo=estilo)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(preparar_recursos_escena, escenas))

    data["escenas"] = escenas
    return data


def generar_svg_fondo_respaldo():
    return (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1280' width='720' height='1280'>"
        "<defs><linearGradient id='sky' x1='0' y1='0' x2='0' y2='1'>"
        "<stop offset='0%' stop-color='#1E293B'/><stop offset='100%' stop-color='#475569'/></linearGradient></defs>"
        "<rect x='0' y='0' width='720' height='930' fill='url(#sky)'/>"
        "<rect x='0' y='930' width='720' height='350' fill='#94A3B8'/>"
        "<line x1='0' y1='930' x2='720' y2='930' stroke='#181A20' stroke-width='5'/>"
        "</svg>"
    )


def pedir_svg_fondo_ia(tema, escenario_base, detalle_fondo, accion, estilo="low_poly"):
    es_closeup = accion in ("escribir_pergamino", "abrir_brazos_poder", "investigar_observar", "pensar_duda")
    encuadre = (
        "PRIMER PLANO DRAMÁTICO: fondo enfocado en el entorno de la escena."
        if es_closeup else
        "PLANO GENERAL LIMPIO: cielo/pared superior (y=0..930) y suelo/terreno abajo (y=930..1280) con horizonte exacto en y=930."
    )
    
    if estilo == "clay":
        estilo_directiva = (
            "ESTILO PLASTILINA PLAY-DOH: Dibuja formas suaves, modeladas, con textura de masa o arcilla, "
            "capas curvas, nubes de plastilina redondeadas, montañas suaves y colinas modeladas a mano."
        )
    else:
        estilo_directiva = (
            "ESTILO LOW-POLY GEOMÉTRICO 3D: Dibuja formas compuestas por facetas triangulares, "
            "polígonos angulares, montañas con planos triangulares geométricos y aristas rectas estilo origami 3D."
        )

    prompt = (
        f"Dibuja el ESCENARIO DE FONDO en SVG 2D vectorial limpio (720x1280) para '{tema}'.\n"
        f"Lugar: {escenario_base}. Escena: {detalle_fondo}.\n"
        f"{encuadre}\n"
        f"{estilo_directiva}\n"
        f"REGLAS ESTRICTAS:\n"
        f"1. Responde SOLO con XML válido <svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 720 1280' width='720' height='1280'>...</svg>.\n"
        f"2. Usa formas sólidas rellenas con degradados (<linearGradient>), colores hexadecimales (#RRGGBB) y contornos sutiles.\n"
        f"3. PROHIBIDO dibujar flechas, líneas de viento, diagramas, gráficos, pies/huellas flotantes, personas o texto."
    )
    for intento in range(2):
        try:
            resp = llamar_ia_texto(prompt, json_mode=False, timeout=45)
            svg_limpio = sanitizar_svg(resp, detalle_fondo)
            if TIENE_CAIROSVG:
                cairosvg.svg2png(bytestring=svg_limpio.encode("utf-8"), output_width=360, output_height=640)
            return svg_limpio
        except Exception as e:
            print(f"Reintento SVG fondo ({intento + 1}/2): {e}")
    return generar_svg_fondo_respaldo()


def sanitizar_svg(svg_raw, frase_contexto="", default_vb="0 0 720 1280"):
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
        svg = svg.replace("<svg", f"<svg viewBox='{default_vb}'", 1)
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


def oscurecer_rgb(rgb, factor=0.72):
    return tuple(max(0, int(c * factor)) for c in rgb)


# ==============================================================================
# MOTOR DUAL: LOW-POLY 3D VS PLASTILINA PLAY-DOH
# ==============================================================================

def dibujar_efectos_ambientales(draw, w, h, efecto, t_anim, estilo="low_poly"):
    if not efecto or efecto == "ninguno":
        return
    negro = (20, 22, 28)
    es_clay = (estilo == "clay")

    if efecto == "dinero_volando":
        for i in range(10):
            bx = int((i * 79 + math.sin(t_anim * 2.5 + i) * 45) % (w - 40)) + 20
            by = int((t_anim * 160 + i * 135) % (h - 280)) + 60
            if es_clay:
                draw.rounded_rectangle([bx - 16, by - 12, bx + 16, by + 12], radius=6, fill=(34, 197, 94), outline=negro, width=3)
                draw.ellipse([bx - 6, by - 6, bx + 6, by + 6], fill=(187, 247, 208))
            else:
                pts = [(bx, by - 14), (bx + 18, by), (bx, by + 14), (bx - 18, by)]
                draw.polygon(pts, fill=(34, 197, 94), outline=negro)

    elif efecto == "chispas_fuego":
        for i in range(16):
            cx = int((i * 53 + math.sin(t_anim * 4.0 + i) * 30) % (w - 20)) + 10
            cy = h - 320 - int((t_anim * 240 + i * 65) % 780)
            r = 5 + (i % 4)
            col = (250, 204, 21) if i % 2 == 0 else (249, 115, 22)
            if es_clay:
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col, outline=negro, width=2)
            else:
                pts = [(cx, cy - r - 4), (cx + r, cy), (cx, cy + r + 4), (cx - r, cy)]
                draw.polygon(pts, fill=col)

    elif efecto == "nieve_ceniza":
        for i in range(18):
            nx = int((i * 47 + math.sin(t_anim * 1.8 + i) * 28) % (w - 20)) + 10
            ny = int((t_anim * 110 + i * 75) % (h - 320)) + 50
            r = 4 + (i % 3)
            if es_clay:
                draw.ellipse([nx - r, ny - r, nx + r, ny + r], fill=(241, 245, 249), outline=negro, width=2)
            else:
                pts = [(nx, ny - r), (nx + r, ny), (nx, ny + r), (nx - r, ny)]
                draw.polygon(pts, fill=(241, 245, 249))

    elif efecto == "burbujas_energia":
        for i in range(12):
            bx = int((i * 63 + math.cos(t_anim * 2.2 + i) * 35) % (w - 30)) + 15
            by = h - 330 - int((t_anim * 140 + i * 85) % 750)
            r = 8 + (i % 6)
            draw.ellipse([bx - r, by - r, bx + r, by + r], outline=(56, 189, 248), width=3)

    elif efecto == "rayos_tormenta":
        if int(t_anim * 5) % 4 == 0:
            rx = 160 + (int(t_anim * 13) % 400)
            pts = [(rx, 40), (rx - 28, 190), (rx + 18, 210), (rx - 35, 380)]
            draw.line(pts, fill=(250, 204, 21), width=7)
            draw.line(pts, fill=(255, 255, 255), width=3)

    elif efecto == "brillos_magia":
        for i in range(12):
            sx = int((i * 67 + 40) % (w - 40)) + 20
            sy = int((i * 97 + 120) % 760) + 80
            tam = int(6 + 6 * math.sin(t_anim * 7.0 + i))
            if tam > 2:
                if es_clay:
                    draw.ellipse([sx - tam, sy - tam, sx + tam, sy + tam], fill=(255, 250, 205), outline=negro, width=2)
                else:
                    pts = [(sx, sy - tam), (sx + tam, sy), (sx, sy + tam), (sx - tam, sy)]
                    draw.polygon(pts, fill=(255, 250, 205))

    elif efecto == "humo_vapor":
        for i in range(8):
            hx = 220 + i * 40 + int(math.sin(t_anim * 2.0 + i) * 18)
            hy = 780 - int((t_anim * 90 + i * 50) % 340)
            r = 16 + (i % 3) * 6
            if es_clay:
                draw.ellipse([hx - r, hy - r, hx + r, hy + r], fill=(226, 232, 240, 160), outline=negro, width=2)
            else:
                pts = [(hx, hy - r), (hx + r, hy - r//2), (hx + r, hy + r//2), (hx, hy + r), (hx - r, hy + r//2), (hx - r, hy - r//2)]
                draw.polygon(pts, fill=(226, 232, 240, 120))


def dibujar_utileria(draw, hx, hy, objeto, t_anim, estilo="low_poly"):
    negro = (20, 22, 28)
    es_clay = (estilo == "clay")

    if objeto == "baston":
        draw.line([(hx - 12, hy + 115), (hx + 14, hy - 125)], fill=(120, 72, 32), width=10)
        draw.ellipse([hx + 4, hy - 138, hx + 24, hy - 118], fill=(250, 204, 21), outline=negro, width=3)
    elif objeto == "espada":
        if es_clay:
            draw.line([(hx, hy + 18), (hx, hy - 18)], fill=(120, 53, 15), width=10)
            draw.rounded_rectangle([hx - 18, hy - 20, hx + 18, hy - 14], radius=4, fill=(250, 204, 21), outline=negro, width=3)
            draw.rounded_rectangle([hx - 7, hy - 125, hx + 7, hy - 20], radius=5, fill=(226, 232, 240), outline=negro, width=4)
        else:
            pts_hoja = [(hx - 7, hy - 20), (hx + 7, hy - 20), (hx + 4, hy - 120), (hx, hy - 140), (hx - 4, hy - 120)]
            draw.polygon(pts_hoja, fill=(226, 232, 240), outline=negro)
    elif objeto == "antorcha":
        draw.line([(hx, hy + 25), (hx, hy - 55)], fill=(120, 72, 32), width=9)
        flama = int(math.sin(t_anim * 14.0) * 6)
        draw.ellipse([hx - 16, hy - 95 - flama, hx + 16, hy - 52], fill=(249, 115, 22), outline=negro, width=3)
        draw.ellipse([hx - 8, hy - 82 - flama, hx + 8, hy - 56], fill=(250, 204, 21))
    elif objeto == "pergamino":
        draw.rectangle([hx - 36, hy - 28, hx + 36, hy + 28], fill=(254, 243, 199), outline=negro, width=4)
        draw.rounded_rectangle([hx - 42, hy - 34, hx + 42, hy - 22], radius=5, fill=(217, 119, 6), outline=negro, width=3)
        draw.rounded_rectangle([hx - 42, hy + 22, hx + 42, hy + 34], radius=5, fill=(217, 119, 6), outline=negro, width=3)
    elif objeto == "celular":
        draw.rounded_rectangle([hx - 16, hy - 30, hx + 16, hy + 22], radius=6, fill=(30, 41, 59), outline=negro, width=3)
        draw.rectangle([hx - 12, hy - 24, hx + 12, hy + 14], fill=(56, 189, 248))
    elif objeto == "maletin_dinero":
        draw.rounded_rectangle([hx - 34, hy - 8, hx + 34, hy + 38], radius=6, fill=(120, 53, 15), outline=negro, width=4)
        draw.arc([hx - 14, hy - 20, hx + 14, hy - 2], start=180, end=360, fill=negro, width=4)
        draw.rectangle([hx - 8, hy + 10, hx + 8, hy + 22], fill=(250, 204, 21), outline=negro, width=2)
    elif objeto == "libro":
        draw.rectangle([hx - 26, hy - 22, hx + 26, hy + 24], fill=(185, 28, 28), outline=negro, width=4)
    elif objeto == "lupa":
        draw.line([(hx, hy + 10), (hx + 22, hy - 14)], fill=(120, 53, 15), width=7)
        draw.ellipse([hx + 12, hy - 46, hx + 48, hy - 10], fill=(186, 230, 253), outline=negro, width=4)
    elif objeto == "escudo":
        pts = [(hx - 32, hy - 34), (hx + 32, hy - 34), (hx + 28, hy + 14), (hx, hy + 42), (hx - 28, hy + 14)]
        draw.polygon(pts, fill=(37, 99, 235), outline=negro)
    elif objeto == "trofeo":
        draw.polygon([(hx - 22, hy - 32), (hx + 22, hy - 32), (hx + 12, hy + 4), (hx - 12, hy + 4)], fill=(250, 204, 21), outline=negro)
        draw.rectangle([hx - 16, hy + 14, hx + 16, hy + 24], fill=(120, 53, 15), outline=negro, width=3)


def dibujar_cabeza_25d(draw, cx, cy, radio, color_pelo, expresion="confiado", t_anim=0.0, accesorio="ninguno", arquetipo="normal", estilo="low_poly"):
    negro = (20, 22, 28)
    es_clay = (estilo == "clay")

    if arquetipo == "encapuchado_misterio":
        draw.ellipse([cx - radio - 4, cy - radio - 4, cx + radio + 4, cy + radio + 4], fill=(45, 20, 44), outline=negro, width=5)
        draw.ellipse([cx - radio + 18, cy - radio + 20, cx + radio - 18, cy + radio - 14], fill=(15, 15, 22), outline=(250, 204, 21), width=3)
        for ox in (cx - 18, cx + 18):
            draw.ellipse([ox - 10, cy - 6, ox + 10, cy + 6], fill=(255, 215, 64))
        return

    piel = (255, 226, 206) if expresion in ("esfuerzo", "poder", "lucha") else (252, 252, 255)
    sombra_piel = oscurecer_rgb(piel, 0.88)

    if es_clay:
        # Estilo Clay: Formas suaves, redondeadas, bordes gomosos
        draw.ellipse([cx - radio - 8, cy - 8, cx - radio + 10, cy + 14], fill=piel, outline=negro, width=4)
        draw.ellipse([cx + radio - 10, cy - 8, cx + radio + 8, cy + 14], fill=sombra_piel, outline=negro, width=4)
        draw.ellipse([cx - radio, cy - radio, cx + radio, cy + radio], fill=piel, outline=negro, width=5)
        if color_pelo:
            draw.pieslice([cx - radio - 2, cy - radio - 4, cx + radio + 2, cy + 12], start=180, end=360, fill=color_pelo, outline=negro, width=4)
            # Mechones redondeados de plastilina
            for i in range(4):
                mx = cx - 35 + i * 24
                draw.ellipse([mx - 10, cy - radio - 8, mx + 10, cy - radio + 12], fill=color_pelo, outline=negro, width=3)
    else:
        # Estilo Low-Poly: Facetado angular geométrico
        # Cabeza poligonal facetada (octágono o plano facetado)
        pts_cabeza = [
            (cx - radio, cy - radio + 20), (cx - radio + 20, cy - radio),
            (cx + radio - 20, cy - radio), (cx + radio, cy - radio + 20),
            (cx + radio, cy + radio - 20), (cx + radio - 20, cy + radio),
            (cx - radio + 20, cy + radio), (cx - radio, cy + radio - 20)
        ]
        draw.polygon(pts_cabeza, fill=piel, outline=negro)
        # Sombreado de facetas (triángulos de sombreado)
        draw.polygon([(cx, cy - radio), (cx + radio - 20, cy - radio), (cx + radio, cy - radio + 20), (cx, cy)], fill=sombra_piel)
        draw.polygon([(cx + radio, cy - radio + 20), (cx + radio, cy + radio - 20), (cx, cy)], fill=oscurecer_rgb(piel, 0.82))
        draw.polygon(pts_cabeza, outline=negro, width=4)
        if color_pelo:
            pts_pelo = [(cx - radio - 3, cy - radio + 12), (cx - radio + 18, cy - radio - 4), (cx, cy - radio - 10), (cx + radio - 18, cy - radio - 4), (cx + radio + 3, cy - radio + 12), (cx + radio - 10, cy - 4), (cx - radio + 10, cy - 4)]
            draw.polygon(pts_pelo, fill=color_pelo, outline=negro, width=4)

    if accesorio == "corona":
        pts = [(cx - 34, cy - radio + 4), (cx - 38, cy - radio - 30), (cx - 16, cy - radio - 10),
               (cx, cy - radio - 36), (cx + 16, cy - radio - 10), (cx + 38, cy - radio - 30), (cx + 34, cy - radio + 4)]
        draw.polygon(pts, fill=(250, 204, 21), outline=negro)
        draw.line(pts + [pts[0]], fill=negro, width=4)
    elif accesorio == "casco":
        draw.pieslice([cx - radio - 3, cy - radio - 6, cx + radio + 3, cy + 14], start=180, end=360, fill=(148, 163, 184), outline=negro, width=5)
    elif accesorio == "sombrero":
        draw.ellipse([cx - radio - 22, cy - radio + 2, cx + radio + 22, cy - radio + 20], fill=(75, 50, 30), outline=negro, width=4)
        draw.rounded_rectangle([cx - radio + 8, cy - radio - 28, cx + radio - 8, cy - radio + 10], radius=10, fill=(92, 62, 38), outline=negro, width=4)

    oj_y = cy - 4
    if expresion in ("poder", "esfuerzo"):
        dorado = (255, 204, 38)
        for ox in (cx - 25, cx + 25):
            draw.ellipse([ox - 18, oj_y - 18, ox + 18, oj_y + 18], fill=(255, 230, 125))
            draw.ellipse([ox - 12, oj_y - 12, ox + 12, oj_y + 12], fill=dorado, outline=negro, width=3)
    elif expresion == "colapsado":
        for ox, sgn in ((cx - 25, 1), (cx + 25, -1)):
            draw.line([(ox - 10 * sgn, oj_y - 9), (ox + 8 * sgn, oj_y), (ox - 10 * sgn, oj_y + 9)], fill=negro, width=4)
    elif expresion == "sorpresa":
        for ox in (cx - 25, cx + 25):
            draw.ellipse([ox - 15, oj_y - 15, ox + 15, oj_y + 15], fill=(255, 255, 255), outline=negro, width=3)
            draw.ellipse([ox - 5, oj_y - 5, ox + 5, oj_y + 5], fill=negro)
    else:
        for ox in (cx - 25, cx + 25):
            draw.ellipse([ox - 13, oj_y - 13, ox + 13, oj_y + 13], fill=(255, 255, 255), outline=negro, width=3)
            draw.ellipse([ox - 5, oj_y - 5, ox + 5, oj_y + 5], fill=negro)

    if accesorio == "gafas":
        draw.rectangle([cx - 43, oj_y - 17, cx - 7, oj_y + 15], outline=negro, width=4)
        draw.rectangle([cx + 7, oj_y - 17, cx + 43, oj_y + 15], outline=negro, width=4)
        draw.line([(cx - 7, oj_y - 2), (cx + 7, oj_y - 2)], fill=negro, width=4)

    if expresion in ("esfuerzo", "poder", "lucha", "victoria"):
        draw.line([(cx - 40, oj_y - 22), (cx - 12, oj_y - 13)], fill=negro, width=5)
        draw.line([(cx + 40, oj_y - 22), (cx + 12, oj_y - 13)], fill=negro, width=5)
    else:
        draw.line([(cx - 38, oj_y - 18), (cx - 12, oj_y - 18)], fill=negro, width=4)
        draw.line([(cx + 12, oj_y - 18), (cx + 38, oj_y - 18)], fill=negro, width=4)

    if accesorio == "barba" and color_pelo:
        draw.pieslice([cx - radio + 4, cy + 10, cx + radio - 4, cy + radio + 6], start=15, end=165, fill=color_pelo, outline=negro, width=3)

    by = cy + 32
    habla = abs(math.sin(t_anim * 11.5)) > 0.45
    if expresion in ("esfuerzo", "lucha"):
        draw.rounded_rectangle([cx - 20, by - 10, cx + 20, by + 10], radius=6, fill=(255, 255, 255), outline=negro, width=4)
    elif expresion in ("confiado", "victoria", "poder"):
        if habla:
            draw.chord([cx - 20, by - 11, cx + 20, by + 13], start=0, end=180, fill=(185, 38, 52), outline=negro, width=4)
        else:
            draw.arc([cx - 18, by - 9, cx + 18, by + 11], start=15, end=165, fill=negro, width=4)
    elif expresion == "sorpresa":
        draw.ellipse([cx - 12, by - 10, cx + 12, by + 12], fill=(165, 35, 50), outline=negro, width=4)
    else:
        draw.arc([cx - 16, by - 3, cx + 16, by + 13], start=195, end=345, fill=negro, width=4)


def dibujar_personaje_25d(draw, foot_x, foot_y, colores, t_anim, progreso=0.5, modo="debatir", objeto="ninguno", fase=0.0, mirar_izq=False, estilo="low_poly"):
    negro = (20, 22, 28)
    es_clay = (estilo == "clay")
    arquetipo = colores.get("arquetipo", "normal")
    accesorio = colores.get("accesorio", "ninguno")
    ropa = (248, 250, 252) if arquetipo in ("bata_cientifico", "astronauta_traje") else colores["ropa"]
    sombra_ropa = oscurecer_rgb(ropa, 0.78)
    detalle = colores["detalle"]
    zapatos = colores["zapatos"]
    pelo = colores["pelo"]
    dir_x = -1 if mirar_izq else 1

    draw.ellipse([foot_x - 52, foot_y - 10, foot_x + 52, foot_y + 10], fill=(25, 30, 40, 110))

    en_marcha = modo in ("caminar", "correr")
    freq_paso = 11.0 if modo == "correr" else 6.5
    paso = math.sin(t_anim * freq_paso + fase) if en_marcha else 0.0
    salto_y = abs(int(math.sin(t_anim * 8.0 + fase) * 26)) if modo == "saltar" else 0
    rebote_cuerpo = abs(int(paso * (12 if modo == "correr" else 6))) + salto_y

    hip_y = foot_y - 115 - rebote_cuerpo

    for idx_p, sgn in enumerate((-1, 1)):
        mult = 1 if idx_p == 0 else -1
        lx_base = foot_x + sgn * 18
        foot_px = lx_base + int(paso * mult * (26 if modo == "correr" else 14))
        foot_py = foot_y - 6 - max(0, int(paso * mult * 14)) - salto_y
        knee_x = (lx_base + foot_px) // 2 + dir_x * 6
        knee_y = (hip_y + foot_py) // 2
        draw.line([(lx_base, hip_y), (knee_x, knee_y), (foot_px, foot_py)], fill=negro, width=8)
        draw.rounded_rectangle([foot_px - 14, foot_py - 12, foot_px + 18, foot_py + 4], radius=7, fill=zapatos, outline=negro, width=3)

    torso_top = hip_y - 118

    if es_clay:
        # Torso gomoso de Play-Doh
        draw.rounded_rectangle([foot_x - 46, torso_top, foot_x + 46, hip_y + 8], radius=42, fill=ropa, outline=negro, width=5)
        draw.rounded_rectangle([foot_x + 10, torso_top + 4, foot_x + 44, hip_y + 4], radius=32, fill=sombra_ropa)
    else:
        # Torso poligonal Low-Poly
        pts_torso = [(foot_x - 46, torso_top + 20), (foot_x, torso_top), (foot_x + 46, torso_top + 20), (foot_x + 36, hip_y + 8), (foot_x - 36, hip_y + 8)]
        draw.polygon(pts_torso, fill=ropa, outline=negro, width=5)
        draw.polygon([(foot_x, torso_top), (foot_x + 46, torso_top + 20), (foot_x + 36, hip_y + 8), (foot_x, hip_y)], fill=sombra_ropa)

    if arquetipo == "traje_elegante":
        draw.polygon([(foot_x - 14, torso_top + 4), (foot_x + 14, torso_top + 4), (foot_x, torso_top + 26)], fill=(255, 255, 255), outline=negro)
    elif arquetipo == "bata_cientifico":
        draw.line([(foot_x, torso_top + 8), (foot_x, hip_y + 6)], fill=(148, 163, 184), width=4)

    draw.rectangle([foot_x - 45, hip_y - 26, foot_x + 45, hip_y - 12], fill=negro)
    draw.rectangle([foot_x - 10, hip_y - 28, foot_x + 10, hip_y - 10], fill=detalle, outline=negro, width=2)

    sh_y = torso_top + 32

    if modo in ("alzar_objeto", "saltar", "senalar_cielo"):
        alz = int(math.sin(t_anim * 4.5 + fase) * 14)
        sh_r = foot_x + 44
        hand_rx, hand_ry = sh_r + 22, sh_y - 54 + alz
        draw.line([(sh_r, sh_y), (sh_r + 26, sh_y - 18), (hand_rx, hand_ry)], fill=negro, width=8)
        if objeto != "ninguno":
            dibujar_utileria(draw, hand_rx, hand_ry, objeto, t_anim, estilo=estilo)
        draw.ellipse([hand_rx - 8, hand_ry - 8, hand_rx + 8, hand_ry + 8], fill=(252, 252, 255), outline=negro, width=3)

        sh_l = foot_x - 44
        hand_lx, hand_ly = sh_l - 22, (sh_y - 48 - alz) if modo == "saltar" else (sh_y + 42)
        draw.line([(sh_l, sh_y), (hand_lx, hand_ly)], fill=negro, width=8)
        draw.ellipse([hand_lx - 8, hand_ly - 8, hand_lx + 8, hand_ly + 8], fill=(252, 252, 255), outline=negro, width=3)

    elif modo == "abrir_brazos_poder":
        onda = int(math.sin(t_anim * 6.0) * 10)
        for sgn in (-1, 1):
            sh_x = foot_x + sgn * 44
            elb_x = sh_x + sgn * 42
            elb_y = sh_y - 14 + onda
            hand_x = elb_x + sgn * 36
            hand_y = elb_y - 22
            draw.line([(sh_x, sh_y), (elb_x, elb_y), (hand_x, hand_y)], fill=negro, width=8)
            draw.ellipse([hand_x - 9, hand_y - 9, hand_x + 9, hand_y + 9], fill=(255, 230, 120), outline=negro, width=3)
            r_onda = 18 + int((t_anim * 35) % 24)
            draw.arc([hand_x - r_onda, hand_y - r_onda, hand_x + r_onda, hand_y + r_onda], start=0, end=360, fill=(250, 204, 21), width=3)
        if objeto != "ninguno":
            dibujar_utileria(draw, foot_x + 115, sh_y - 36 + onda, objeto, t_anim, estilo=estilo)

    elif modo == "pensar_duda":
        sh_r = foot_x + 44
        draw.line([(sh_r, sh_y), (sh_r + 24, sh_y + 12), (foot_x + 16, torso_top - 18)], fill=negro, width=8)
        draw.ellipse([foot_x + 8, torso_top - 26, foot_x + 24, torso_top - 10], fill=(252, 252, 255), outline=negro, width=3)
        sh_l = foot_x - 44
        draw.line([(sh_l, sh_y), (sh_l - 18, sh_y + 42)], fill=negro, width=8)

    elif modo == "sorpresa":
        for sgn in (-1, 1):
            sh_x = foot_x + sgn * 44
            elb_x = sh_x + sgn * 36
            elb_y = sh_y - 28
            hand_x = foot_x + sgn * 60
            hand_y = torso_top - 62
            draw.line([(sh_x, sh_y), (elb_x, elb_y), (hand_x, hand_y)], fill=negro, width=8)
            draw.ellipse([hand_x - 8, hand_y - 8, hand_x + 8, hand_y + 8], fill=(252, 252, 255), outline=negro, width=3)

    elif modo == "victoria":
        for sgn in (-1, 1):
            sh_x = foot_x + sgn * 44
            elb_x = sh_x + sgn * 32
            elb_y = sh_y + 38
            hand_x = foot_x + sgn * 44
            hand_y = hip_y - 18
            draw.line([(sh_x, sh_y), (elb_x, elb_y), (hand_x, hand_y)], fill=negro, width=8)

    else:
        ang = math.sin(t_anim * 5.0 + fase) * 18
        for sgn in (-1, 1):
            sh_x = foot_x + sgn * 44
            hand_x = sh_x + sgn * (36 if sgn == dir_x else 20)
            hand_y = sh_y + (8 if sgn == dir_x else 42) + int(ang * sgn)
            draw.line([(sh_x, sh_y), (hand_x, hand_y)], fill=negro, width=8)
            if sgn == 1 and objeto != "ninguno":
                dibujar_utileria(draw, hand_x, hand_y, objeto, t_anim, estilo=estilo)
            draw.ellipse([hand_x - 8, hand_y - 8, hand_x + 8, hand_y + 8], fill=(252, 252, 255), outline=negro, width=3)

    head_y = torso_top - 60 + int(math.sin(t_anim * 4.5 + fase) * 3)
    exp_map = {
        "abrir_brazos_poder": "poder",
        "alzar_objeto": "esfuerzo",
        "sorpresa": "sorpresa",
        "correr": "sorpresa",
        "victoria": "victoria",
        "saltar": "victoria"
    }
    dibujar_cabeza_25d(
        draw, foot_x, head_y, 66, pelo,
        expresion=exp_map.get(modo, "confiado"),
        t_anim=t_anim, accesorio=accesorio, arquetipo=arquetipo, estilo=estilo
    )


def dibujar_personaje_suelo(draw, suelo_y, colores, t_anim, progreso, modo="flexiones", estilo="low_poly"):
    negro = (20, 22, 28)
    ropa = colores["ropa"]
    detalle = colores["detalle"]
    zapatos = colores["zapatos"]
    pelo = colores["pelo"]

    bajada = min(1.0, progreso * 1.4) if modo == "caer" else (0.5 - 0.5 * math.cos(t_anim * 6.5))

    pie_x, pie_y = 185, suelo_y - 8
    mano_x, mano_y = 455, suelo_y - 4

    hombro_y = (suelo_y - 112) + int(bajada * 60)
    cadera_y = (suelo_y - 70) + int(bajada * 34)
    hombro_x = 435
    cadera_x = 295

    draw.line([(pie_x, pie_y), (cadera_x, cadera_y)], fill=negro, width=8)
    draw.rounded_rectangle([pie_x - 14, pie_y - 24, pie_x + 8, pie_y + 6], radius=7, fill=zapatos, outline=negro, width=3)

    dx = hombro_x - cadera_x
    dy = hombro_y - cadera_y
    ang = math.atan2(dy, dx)
    perp_x = -math.sin(ang) * 40
    perp_y = math.cos(ang) * 40
    p1 = (cadera_x + perp_x, cadera_y + perp_y)
    p2 = (hombro_x + perp_x, hombro_y + perp_y)
    p3 = (hombro_x - perp_x, hombro_y - perp_y)
    p4 = (cadera_x - perp_x, cadera_y - perp_y)
    draw.polygon([p1, p2, p3, p4], fill=ropa)
    draw.line([p1, p2, p3, p4, p1], fill=negro, width=5)
    draw.line([(cadera_x, cadera_y), (hombro_x, hombro_y)], fill=detalle, width=6)

    codo_x = mano_x - 18 - int(bajada * 34)
    codo_y = (hombro_y + mano_y) // 2
    draw.line([(hombro_x - 8, hombro_y + 10), (codo_x, codo_y), (mano_x, mano_y)], fill=negro, width=8)
    draw.ellipse([mano_x - 8, mano_y - 7, mano_x + 8, mano_y + 7], fill=(252, 252, 255), outline=negro, width=3)

    dibujar_cabeza_25d(draw, hombro_x + 62, hombro_y - 14, 62, pelo, expresion="esfuerzo", t_anim=t_anim, estilo=estilo)


def renderizar_escena_articulada(img_fondo, esc, guion, t_anim, progreso, f_i=0, w=720, h=1280, estilo="low_poly"):
    accion = esc.get("accion", "señalar_debatir")
    objeto = esc.get("objeto_mano", "ninguno")
    efecto = esc.get("efecto", "ninguno")
    movimiento = esc.get("movimiento", "zoom_in")

    prot_raw = guion.get("protagonista", {})
    colores_prot = {
        "ropa": hex_a_rgb(prot_raw.get("ropa"), (37, 99, 235)),
        "detalle": hex_a_rgb(prot_raw.get("detalle"), (250, 204, 21)),
        "pelo": hex_a_rgb(prot_raw.get("pelo"), (92, 58, 33)),
        "zapatos": hex_a_rgb(prot_raw.get("zapatos"), (30, 41, 59)),
        "arquetipo": prot_raw.get("arquetipo", "normal"),
        "accesorio": prot_raw.get("accesorio", "ninguno")
    }
    ant_raw = guion.get("antagonista", {})
    colores_ant = {
        "ropa": hex_a_rgb(ant_raw.get("ropa"), (127, 29, 29)),
        "detalle": hex_a_rgb(ant_raw.get("detalle"), (250, 204, 21)),
        "pelo": hex_a_rgb(ant_raw.get("pelo"), (30, 30, 35)),
        "zapatos": hex_a_rgb(ant_raw.get("zapatos"), (20, 22, 28)),
        "arquetipo": ant_raw.get("arquetipo", "normal"),
        "accesorio": ant_raw.get("accesorio", "ninguno")
    }
    colores_sec1 = {"ropa": (217, 119, 6), "detalle": (146, 64, 14), "pelo": (55, 40, 30), "zapatos": (30, 41, 59), "arquetipo": "normal", "accesorio": "ninguno"}
    colores_sec2 = {"ropa": (21, 128, 61), "detalle": (20, 83, 45), "pelo": (75, 45, 30), "zapatos": (30, 41, 59), "arquetipo": "normal", "accesorio": "ninguno"}

    if movimiento == "zoom_punch":
        golpe = min(1.0, progreso * 4.5)
        escala = 1.0 + golpe * 0.14
        cx_off = 0
        cy_off = int(golpe * 28)
    elif movimiento == "zoom_in":
        escala = 1.0 + progreso * 0.09
        cx_off = 0
        cy_off = 0
    elif movimiento == "zoom_out":
        escala = 1.09 - progreso * 0.09
        cx_off = 0
        cy_off = 0
    elif movimiento == "pan_izq":
        escala = 1.06
        cx_off = int((0.5 - progreso) * 38)
        cy_off = 0
    elif movimiento == "pan_der":
        escala = 1.06
        cx_off = int((progreso - 0.5) * 38)
        cy_off = 0
    else:
        escala = 1.0
        cx_off = 0
        cy_off = 0

    lienzo = img_fondo.copy()
    draw = ImageDraw.Draw(lienzo, "RGBA")
    suelo_y = 930
    entrada = int((1.0 - min(1.0, progreso * 2.8)) * 95)

    if accion == "caminar_grupo":
        dx_walk = int((progreso - 0.5) * 60)
        dibujar_personaje_25d(draw, 175 + dx_walk, suelo_y, colores_sec1, t_anim, progreso, modo="caminar", fase=0.6, estilo=estilo)
        dibujar_personaje_25d(draw, 545 + dx_walk, suelo_y, colores_sec2, t_anim, progreso, modo="caminar", fase=1.4, estilo=estilo)
        dibujar_personaje_25d(draw, 360 + dx_walk, suelo_y, colores_prot, t_anim, progreso, modo="caminar", objeto=objeto, fase=0.0, estilo=estilo)

    elif accion in ("alzar_objeto", "senalar_cielo"):
        dibujar_personaje_25d(draw, 185 - entrada, suelo_y, colores_sec1, t_anim, progreso, modo="sorpresa", fase=0.4, estilo=estilo)
        dibujar_personaje_25d(draw, 545 + entrada, suelo_y, colores_ant, t_anim, progreso, modo="debatir", fase=1.1, mirar_izq=True, estilo=estilo)
        dibujar_personaje_25d(draw, 360, suelo_y, colores_prot, t_anim, progreso, modo="alzar_objeto", objeto=objeto, fase=0.0, estilo=estilo)

    elif accion == "abrir_brazos_poder":
        dibujar_personaje_25d(draw, 360, suelo_y, colores_prot, t_anim, progreso, modo="abrir_brazos_poder", objeto=objeto, fase=0.0, estilo=estilo)

    elif accion == "correr_huir":
        dx_run = int(progreso * 110)
        dibujar_personaje_25d(draw, 220 + dx_run, suelo_y, colores_sec1, t_anim, progreso, modo="correr", fase=0.2, estilo=estilo)
        dibujar_personaje_25d(draw, 430 + dx_run, suelo_y, colores_prot, t_anim, progreso, modo="correr", objeto=objeto, fase=0.9, estilo=estilo)

    elif accion == "caer_rodillas":
        dibujar_personaje_25d(draw, 190, suelo_y, colores_ant, t_anim, progreso, modo="alzar_objeto", objeto="espada", fase=0.3, estilo=estilo)
        dibujar_personaje_suelo(draw, suelo_y, colores_prot, t_anim, progreso, modo="caer", estilo=estilo)

    elif accion == "ejercicio_flexiones":
        dibujar_personaje_suelo(draw, suelo_y, colores_prot, t_anim, progreso, modo="flexiones", estilo=estilo)
        dibujar_personaje_25d(draw, 580, suelo_y, colores_ant, t_anim, progreso, modo="debatir", fase=0.7, mirar_izq=True, estilo=estilo)

    elif accion == "escribir_pergamino":
        dibujar_personaje_25d(draw, 360, suelo_y + 15, colores_prot, t_anim, progreso, modo="debatir", objeto="pergamino", fase=0.0, estilo=estilo)

    elif accion == "pensar_duda":
        dibujar_personaje_25d(draw, 360, suelo_y, colores_prot, t_anim, progreso, modo="pensar_duda", fase=0.0, estilo=estilo)

    elif accion == "investigar_observar":
        dibujar_personaje_25d(draw, 250, suelo_y, colores_prot, t_anim, progreso, modo="debatir", objeto=objeto if objeto != "ninguno" else "lupa", fase=0.0, estilo=estilo)
        dibujar_personaje_25d(draw, 490, suelo_y, colores_sec1, t_anim, progreso, modo="sorpresa", fase=0.8, mirar_izq=True, estilo=estilo)

    elif accion == "entregar_objeto":
        dibujar_personaje_25d(draw, 240, suelo_y, colores_prot, t_anim, progreso, modo="debatir", objeto=objeto if objeto != "ninguno" else "maletin_dinero", fase=0.0, estilo=estilo)
        dibujar_personaje_25d(draw, 480, suelo_y, colores_ant, t_anim, progreso, modo="sorpresa", fase=0.9, mirar_izq=True, estilo=estilo)

    elif accion == "luchar_choque":
        choque = int(math.sin(t_anim * 7.0) * 18)
        dibujar_personaje_25d(draw, 255 + choque, suelo_y, colores_prot, t_anim, progreso, modo="alzar_objeto", objeto=objeto if objeto != "ninguno" else "espada", fase=0.0, estilo=estilo)
        dibujar_personaje_25d(draw, 465 - choque, suelo_y, colores_ant, t_anim, progreso, modo="alzar_objeto", objeto="espada", fase=1.2, mirar_izq=True, estilo=estilo)

    elif accion == "celebrar_salto":
        dibujar_personaje_25d(draw, 185, suelo_y, colores_sec1, t_anim, progreso, modo="saltar", fase=0.3, estilo=estilo)
        dibujar_personaje_25d(draw, 545, suelo_y, colores_sec2, t_anim, progreso, modo="saltar", fase=1.1, mirar_izq=True, estilo=estilo)
        dibujar_personaje_25d(draw, 360, suelo_y, colores_prot, t_anim, progreso, modo="saltar", objeto=objeto, fase=0.0, estilo=estilo)

    elif accion == "victoria_brazos":
        dibujar_personaje_25d(draw, 185, suelo_y, colores_sec1, t_anim, progreso, modo="debatir", fase=0.5, estilo=estilo)
        dibujar_personaje_25d(draw, 545, suelo_y, colores_sec2, t_anim, progreso, modo="debatir", fase=1.2, mirar_izq=True, estilo=estilo)
        dibujar_personaje_25d(draw, 360, suelo_y, colores_prot, t_anim, progreso, modo="victoria", fase=0.0, estilo=estilo)

    else:
        dibujar_personaje_25d(draw, 225 - entrada, suelo_y, colores_prot, t_anim, progreso, modo="debatir", objeto=objeto, fase=0.0, estilo=estilo)
        dibujar_personaje_25d(draw, 505 + entrada, suelo_y, colores_ant, t_anim, progreso, modo="debatir", fase=1.0, mirar_izq=True, estilo=estilo)

    dibujar_efectos_ambientales(draw, w, h, efecto, t_anim, estilo=estilo)

    if escala != 1.0 or cx_off != 0 or cy_off != 0:
        nw, nh = int(w * escala), int(h * escala)
        escalado = lienzo.resize((nw, nh), Image.Resampling.BILINEAR)
        fx = -(nw - w) // 2 + cx_off
        fy = -(nh - h) // 2 + cy_off
        frame = Image.new("RGB", (w, h), (18, 22, 32))
        frame.paste(escalado, (fx, fy))
    else:
        frame = lienzo

    if estilo == "clay":
        # Aplica una sutil textura granulada y suavizado tipo stop-motion
        frame = frame.filter(ImageFilter.SMOOTH_MORE)

    if f_i < 3:
        brillo = 1.25 - (f_i * 0.08)
        frame = ImageEnhance.Brightness(frame).enhance(brillo)

    return frame


async def sintetizar_tts(texto, salida_mp3):
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+4%")
    await communicate.save(salida_mp3)


def generar_sfx_escena(ruta_wav, duracion_seg, tipo_sfx="whoosh"):
    sample_rate = 22050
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
            if t < 0.28:
                env = math.sin(math.pi * (t / 0.28))
                ruido = rng.uniform(-1.0, 1.0)
                val += ruido * env * 1350
            if tipo_sfx == "impact" and t < 0.42:
                env_imp = math.exp(-t * 9.5)
                freq_imp = 95.0 * math.exp(-t * 4.0) + 36.0
                val += math.sin(2 * math.pi * freq_imp * t) * env_imp * 3400
            elif tipo_sfx == "sparkle" and t < 0.45:
                env_sp = math.exp(-t * 7.0)
                val += (math.sin(2 * math.pi * 880 * t) + 0.5 * math.sin(2 * math.pi * 1320 * t)) * env_sp * 1100
            frames.extend(struct.pack("<h", max(-32767, min(32767, int(val)))))
        wf.writeframes(frames)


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
            pulso = 0.5 + 0.5 * math.sin(2 * math.pi * 1.15 * t)
            onda = math.sin(2 * math.pi * 65.4 * t) * 0.55 + math.sin(2 * math.pi * 98.0 * t) * 0.45
            val = int(onda * pulso * 680)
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

    font = cargar_fuente(62)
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


def construir_video(tema, estilo="low_poly"):
    evento_fin = threading.Event()
    hilo_ping = threading.Thread(target=mantener_render_despierto, args=(evento_fin,), daemon=True)
    hilo_ping.start()

    trabajo = f"/tmp/short_{int(time.time())}_{random.randint(100,999)}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        guion = generar_guion_y_svgs_ia(tema, estilo=estilo)
        escenas = guion["escenas"][:9]
        titulo_tema = guion.get("titulo", tema)

        fps = 24
        w, h = 720, 1280
        clips_escena = []

        for idx, esc in enumerate(escenas):
            mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
            asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
            dur = obtener_duracion(mp3_path) + 0.35
            total_frames = int(math.ceil(dur * fps))

            accion_actual = esc.get("accion", "")
            if idx == 0 or accion_actual in ("luchar_choque", "caer_rodillas", "abrir_brazos_poder"):
                tipo_sfx = "impact"
            elif accion_actual in ("celebrar_salto", "victoria_brazos", "alzar_objeto"):
                tipo_sfx = "sparkle"
            else:
                tipo_sfx = "whoosh"

            sfx_wav = os.path.join(trabajo, f"sfx_{idx}.wav")
            generar_sfx_escena(sfx_wav, dur, tipo_sfx=tipo_sfx)

            img_fondo = svg_a_imagen_pil(esc.get("svg_fondo", ""), w=w, h=h)

            frames_dir = os.path.join(trabajo, f"frames_{idx}")
            os.makedirs(frames_dir, exist_ok=True)

            for f_i in range(total_frames):
                t_anim = f_i / fps
                progreso = min(1.0, f_i / max(1, int((dur - 0.25) * fps)))

                frame = renderizar_escena_articulada(img_fondo, esc, guion, t_anim, progreso, f_i=f_i, w=w, h=h, estilo=estilo)
                draw = ImageDraw.Draw(frame)
                dibujar_marca_agua(draw, w, t_anim)
                dibujar_subtitulo_limpio(draw, w, h, esc["texto"], progreso)
                frame.save(os.path.join(frames_dir, f"f_{f_i:05d}.jpg"), quality=86)

            clip_mp4 = os.path.join(trabajo, f"clip_{idx}.mp4")
            subprocess.run([
                "ffmpeg", "-y", "-framerate", str(fps),
                "-i", os.path.join(frames_dir, "f_%05d.jpg"),
                "-i", mp3_path,
                "-i", sfx_wav,
                "-filter_complex", "[1:a]apad=pad_dur=0.35[v];[v][2:a]amix=inputs=2:duration=first:dropout_transition=1[aout]",
                "-map", "0:v", "-map", "[aout]",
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
        generar_ambiente_wav(amb_wav, max(dur_total, 60.0))

        video_final = f"/tmp/final_{int(time.time())}.mp4"
        if dur_total > 58.5:
            factor = min(1.22, dur_total / 56.5)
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


def proceso_manual_telegram(chat_id, tema, estilo="low_poly"):
    video_path = None
    try:
        motor = "Gemini API" if GEMINI_API_KEY else "respaldo IA"
        nombre_estilo = "Plastilina Play-Doh" if estilo == "clay" else "Low-Poly 3D"
        enviar_mensaje(chat_id, f"Generando Short (~56s) con {motor} [Estilo: {nombre_estilo}] sobre: {tema}...")
        video_path, titulo, _ = construir_video(tema, estilo=estilo)
        enviar_video(chat_id, video_path, caption=f"[{nombre_estilo}] {titulo}")
    except Exception as e:
        enviar_mensaje(chat_id, f"Error generando video: {e}")
    finally:
        if video_path and os.path.exists(video_path):
            os.remove(video_path)


def proceso_automatico_youtube(chat_id, tema, estilo="low_poly"):
    video_path = None
    try:
        if chat_id:
            enviar_mensaje(chat_id, f"Auto-Short iniciado ({estilo}): {tema}")
        video_path, titulo, desc = construir_video(tema, estilo=estilo)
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
        f"Bot Animación Multi-Estilo Activo (gemini_key={bool(GEMINI_API_KEY)}, cairosvg={TIENE_CAIROSVG}).",
        200
    )


@app.route("/auto-short", methods=["GET", "POST"])
def auto_short():
    tema = generar_tema_nuevo_ia()
    estilo = random.choice(["low_poly", "clay"])
    threading.Thread(target=proceso_automatico_youtube, args=(DEFAULT_CHAT_ID, tema, estilo)).start()
    return jsonify({"ok": True, "tema": tema, "estilo": estilo}), 200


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
            enviar_mensaje(chat_id, (
                "¡Bot Multi-Estilo Listo!\n\n"
                "Usa:\n"
                "• `/short [tema]` → Estilo Low-Poly 3D (Opción A)\n"
                "• `/clay [tema]` → Estilo Plastilina Play-Doh (Opción B)\n"
                "• `/subir [tema]` → Publicar directamente a YouTube"
            ))
        elif comando == "/short":
            tema = argumento or generar_tema_nuevo_ia()
            threading.Thread(target=proceso_manual_telegram, args=(chat_id, tema, "low_poly")).start()
        elif comando == "/clay":
            tema = argumento or generar_tema_nuevo_ia()
            threading.Thread(target=proceso_manual_telegram, args=(chat_id, tema, "clay")).start()
        elif comando == "/subir":
            tema = argumento or generar_tema_nuevo_ia()
            estilo = random.choice(["low_poly", "clay"])
            threading.Thread(target=proceso_automatico_youtube, args=(chat_id, tema, estilo)).start()

    return jsonify({"ok": True}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
