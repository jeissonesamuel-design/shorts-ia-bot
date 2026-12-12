import os
import json
import math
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
VOZ = "es-MX-JorgeNeural"


async def crear_audio(texto, ruta_mp3):
    communicate = edge_tts.Communicate(texto, VOZ, rate="+8%", pitch="+3Hz")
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
            bloques = [" ".join(palabras[i:i + 3]) for i in range(0, len(palabras), 3)]
            if not bloques:
                continue
            dur_bloque = dur_escena / len(bloques)
            for b_idx, bloque in enumerate(bloques):
                t_ini = formato_tiempo_srt(inicio_esc + b_idx * dur_bloque)
                t_fin = formato_tiempo_srt(inicio_esc + (b_idx + 1) * dur_bloque)
                f.write(f"{contador}\n{t_ini} --> {t_fin}\n{bloque}\n\n")
                contador += 1


def obtener_escenas(tema):
    tema_lower = tema.lower()
    if "bolivar" in tema_lower or "bolívar" in tema_lower or "espada" in tema_lower:
        return [
            {"narracion": "¿Tú sabes la verdadera historia de la espada de Simón Bolívar?", "banner": "¡NO LO CREERÁS!", "escena": "palacio", "accion": "hablar"},
            {"narracion": "Todo ocurrió cuando Bolívar tenía apenas dieciséis años y vivía en Madrid.", "banner": "EN MADRID", "escena": "palacio", "accion": "caminar"},
            {"narracion": "Una tarde fue invitado al palacio real para jugar una partida de raqueta.", "banner": "EL PARTIDO", "escena": "palacio", "accion": "jugar"},
            {"narracion": "Su rival era nada menos que Fernando, el joven príncipe heredero de España.", "banner": "EL PRÍNCIPE", "escena": "palacio", "accion": "hablar"},
            {"narracion": "En medio del juego, Bolívar golpeó la pelota tan fuerte que le dio directo en la cabeza al príncipe.", "banner": "¡PUM! EN LA CABEZA", "escena": "palacio", "accion": "golpe"},
            {"narracion": "El impacto le tumbó el sombrero al futuro rey y todo el palacio quedó paralizado.", "banner": "¡SILENCIO TOTAL!", "escena": "rayos_rojos", "accion": "sorpresa"},
            {"narracion": "La madre del príncipe exigió que Bolívar pidiera perdón de inmediato.", "banner": "EXIGÍAN DISCULPAS", "escena": "palacio", "accion": "hablar"},
            {"narracion": "Pero el joven Bolívar se negó diciendo que había sido un accidente del juego.", "banner": "NO SE RINDIÓ", "escena": "rayos_amarillos", "accion": "negar"},
            {"narracion": "Nadie imaginaba en ese momento que aquel muchacho cruzaría el océano para cambiar la historia.", "banner": "AÑOS DESPUÉS", "escena": "barco", "accion": "navegar"},
            {"narracion": "Veinte años después regresó con su espada en alto para liberar a cinco naciones.", "banner": "LA LIBERTAD", "escena": "puente", "accion": "espada"},
            {"narracion": "Y aquel príncipe golpeado terminó siendo el rey que perdió su imperio frente a él.", "banner": "PERDIÓ EL IMPERIO", "escena": "rayos_rojos", "accion": "espada"},
            {"narracion": "El propio Bolívar se reía contando que aquel pelotazo fue su primera victoria.", "banner": "LO CONTABA ÉL", "escena": "rayos_amarillos", "accion": "celebrar"},
            {"narracion": "Desde entonces su espada quedó guardada como el mayor símbolo de América.", "banner": "EL SÍMBOLO", "escena": "vitrina", "accion": "vitrina"},
            {"narracion": "Doscientos años después, esta historia demuestra que el destino avisa desde antes.", "banner": "200 AÑOS DESPUÉS", "escena": "congreso", "accion": "congreso"},
            {"narracion": "Dime en los comentarios qué otra historia real quieres que contemos completa.", "banner": "COMENTA: QUIERO", "escena": "rayos_rojos", "accion": "celebrar"}
        ]

    prompt_sistema = (
        f"Escribe una historia real continua, lineal y bien cerrada de 60 segundos (unas 180 palabras) para TikTok sobre: '{tema}'. "
        "REGLA CRITICA: Cuenta UNA SOLA anécdota o suceso de principio a fin con hilo conductor. NO saltes de un dato a otro ni dejes ideas a medias. "
        "Responde SOLO en JSON valido sin texto extra: "
        '{"escenas": [{"narracion": "oracion conectada con la anterior (12-14 palabras)", "banner": "TITULO EN MAYUSCULAS DE 2 O 3 PALABRAS", "escena": "palacio", "accion": "hablar"}]} '
        "Usa exactamente 15 escenas. En escena usa solo: palacio, barco, congreso, puente, vitrina, lluvia, rayos_amarillos, rayos_rojos. "
        "En accion usa solo: hablar, caminar, espada, celebrar, negar, sorpresa."
    )
    url_texto = "https://text.pollinations.ai/" + urllib.parse.quote(prompt_sistema)
    escenas_def = [
        "palacio", "palacio", "congreso", "barco", "palacio",
        "rayos_rojos", "lluvia", "rayos_amarillos", "puente", "palacio",
        "rayos_rojos", "vitrina", "congreso", "rayos_amarillos", "rayos_rojos"
    ]
    for _ in range(2):
        try:
            resp_txt = requests.get(url_texto, timeout=30).text.strip()
            ini_obj = resp_txt.find("{")
            fin_obj = resp_txt.rfind("}") + 1
            if ini_obj != -1 and fin_obj > ini_obj:
                data = json.loads(resp_txt[ini_obj:fin_obj])
                lista = data.get("escenas") or next((v for v in data.values() if isinstance(v, list)), [])
                escenas_limpias = []
                for idx, item in enumerate(lista[:15]):
                    if isinstance(item, dict):
                        narr = item.get("narracion") or item.get("narration") or item.get("text")
                        ban = item.get("banner") or f"PARTE {idx + 1}"
                        esc_tipo = item.get("escena") or escenas_def[idx % 15]
                        acc_tipo = item.get("accion") or "hablar"
                        if narr:
                            escenas_limpias.append({
                                "narracion": str(narr),
                                "banner": str(ban).upper()[:24],
                                "escena": str(esc_tipo).lower(),
                                "accion": str(acc_tipo).lower()
                            })
                if len(escenas_limpias) >= 12:
                    return escenas_limpias
        except Exception:
            time.sleep(1)

    return [
        {"narracion": f"¿Tú sabes la verdadera historia detrás de {tema}?", "banner": "¡NO LO CREERÁS!", "escena": "palacio", "accion": "hablar"},
        {"narracion": "Todo empezó cuando nadie esperaba lo que estaba a punto de ocurrir.", "banner": "EL ORIGEN", "escena": "palacio", "accion": "caminar"},
        {"narracion": "En aquel momento todo parecía tranquilo y bajo control.", "banner": "TODO TRANQUILO", "escena": "congreso", "accion": "hablar"},
        {"narracion": "Sin embargo, una decisión inesperada desató una cadena de eventos.", "banner": "EL GIRO", "escena": "barco", "accion": "navegar"},
        {"narracion": "Al principio nadie le dio importancia a lo que estaba pasando.", "banner": "NADIE LO NOTÓ", "escena": "palacio", "accion": "hablar"},
        {"narracion": "Pero en cuestión de días la situación se volvió imposible de detener.", "banner": "¡SE SALIÓ DE CONTROL!", "escena": "rayos_rojos", "accion": "sorpresa"},
        {"narracion": "Los protagonistas tuvieron que enfrentar el momento más difícil de todos.", "banner": "MOMENTO CRÍTICO", "escena": "lluvia", "accion": "caminar"},
        {"narracion": "Cuando parecía que todo estaba perdido, ocurrió algo sorprendente.", "banner": "PERO ESPERA...", "escena": "rayos_amarillos", "accion": "celebrar"},
        {"narracion": "Un movimiento clave cambió por completo el resultado de aquella historia.", "banner": "EL MOVIMIENTO CLAVE", "escena": "puente", "accion": "espada"},
        {"narracion": "Todos los testigos quedaron sin palabras al ver lo que acababa de pasar.", "banner": "¡TODOS DE PIE!", "escena": "congreso", "accion": "hablar"},
        {"narracion": "Aquella prueba quedó guardada como el mayor recuerdo de ese día.", "banner": "LA PRUEBA", "escena": "vitrina", "accion": "vitrina"},
        {"narracion": "Con el paso del tiempo se confirmó que todo había sido real.", "banner": "CONFIRMADO", "escena": "rayos_amarillos", "accion": "celebrar"},
        {"narracion": "Así fue como este suceso terminó marcando la historia para siempre.", "banner": "EL DESENLACE", "escena": "palacio", "accion": "espada"},
        {"narracion": "Hoy sigue siendo uno de los relatos más impresionantes que existen.", "banner": "HISTORIA REAL", "escena": "rayos_amarillos", "accion": "celebrar"},
        {"narracion": "Dime en los comentarios qué otra historia completa quieres escuchar.", "banner": "COMENTA: QUIERO", "escena": "rayos_rojos", "accion": "celebrar"}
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


def dibujar_extremidad(d, x1, y1, ang1_deg, largo1, ang2_deg, largo2, grosor, color_piel, color_manga=None, color_puno=None):
    a1 = math.radians(ang1_deg)
    x2 = x1 + int(math.cos(a1) * largo1)
    y2 = y1 + int(math.sin(a1) * largo1)

    a2 = math.radians(ang1_deg + ang2_deg)
    x3 = x2 + int(math.cos(a2) * largo2)
    y3 = y2 + int(math.sin(a2) * largo2)

    c_seg1 = color_manga if color_manga else color_piel
    c_seg2 = color_puno if color_puno else c_seg1

    # Contorno negro + relleno para segmento superior (brazo / muslo)
    d.line([x1, y1, x2, y2], fill=(25, 25, 25), width=grosor + 6)
    d.line([x1, y1, x2, y2], fill=c_seg1, width=grosor)

    # Articulación (codo / rodilla)
    r_art = (grosor + 4) // 2
    d.ellipse([x2 - r_art, y2 - r_art, x2 + r_art, y2 + r_art], fill=c_seg1, outline=(25, 25, 25), width=3)

    # Contorno negro + relleno para segmento inferior (antebrazo / pantorrilla)
    d.line([x2, y2, x3, y3], fill=(25, 25, 25), width=grosor + 5)
    d.line([x2, y2, x3, y3], fill=c_seg2, width=grosor - 1)

    return (x2, y2), (x3, y3)


def dibujar_sunburst(d, w, h, c1, c2, angulo_offset):
    cx, cy = w // 2, h // 2
    radio = 950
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
def dibujar_personaje_articulado(d, px, py, f_idx, accion="hablar", con_capa=True, con_espada=False, color_chaqueta=(38, 68, 155), es_principe=False, golpeado=False):
    fase = (f_idx / 6.0) * 2 * math.pi
    paso = math.sin(fase)
    rebote = abs(int(math.cos(fase) * 7))

    if accion == "caminar":
        px = px + int((f_idx - 2.5) * 14)

    py = py - rebote

    # Capa ondulante
    if con_capa:
        onda_capa = int(math.sin(fase) * 14)
        d.polygon([
            (px - 28, py - 24),
            (px - 115 + onda_capa, py + 118),
            (px - 18, py + 118)
        ], fill=(205, 42, 42), outline=(25, 25, 25))

    # Piernas articuladas (cadera -> rodilla -> tobillo -> zapato)
    if accion == "caminar":
        ang_m1, ang_r1 = 90 + paso * 28, 18 + max(0, -paso * 25)
        ang_m2, ang_r2 = 90 - paso * 28, 18 + max(0, paso * 25)
    elif accion in ("jugar", "golpe"):
        ang_m1, ang_r1 = 108, -14
        ang_m2, ang_r2 = 72, 16
    else:
        ang_m1, ang_r1 = 95 + int(paso * 4), -5
        ang_m2, ang_r2 = 85 - int(paso * 4), 5

    _, pie1 = dibujar_extremidad(d, px - 16, py + 76, ang_m1, 44, ang_r1, 42, 16, (238, 235, 225))
    _, pie2 = dibujar_extremidad(d, px + 16, py + 76, ang_m2, 44, ang_r2, 42, 16, (238, 235, 225))

    # Botas articuladas al final de cada pierna
    d.pieslice([pie1[0] - 22, pie1[1] - 12, pie1[0] + 18, pie1[1] + 16], start=180, end=360, fill=(42, 30, 24), outline=(25, 25, 25), width=4)
    d.pieslice([pie2[0] - 14, pie2[1] - 12, pie2[0] + 26, pie2[1] + 16], start=180, end=360, fill=(42, 30, 24), outline=(25, 25, 25), width=4)

    # Torso inclinado ligeramente según acción
    inclinacion = int(paso * 4) if accion in ("hablar", "celebrar", "jugar") else 0
    d.rounded_rectangle([px - 36 + inclinacion, py - 26, px + 36 + inclinacion, py + 80], radius=14, fill=color_chaqueta, outline=(25, 25, 25), width=4)

    if not es_principe:
        for by in [py - 4, py + 19, py + 42, py + 63]:
            d.ellipse([px - 5 + inclinacion, by - 4, px + 5 + inclinacion, by + 4], fill=(245, 200, 55))
        d.ellipse([px - 48 + inclinacion, py - 30, px - 24 + inclinacion, py - 12], fill=(245, 200, 55), outline=(25, 25, 25), width=3)
        d.ellipse([px + 24 + inclinacion, py - 30, px + 48 + inclinacion, py - 12], fill=(245, 200, 55), outline=(25, 25, 25), width=3)

    # Brazos articulados (hombro -> codo -> muñeca -> mano)
    piel = (235, 185, 145)
    hombro_izq = (px - 34 + inclinacion, py - 10)
    hombro_der = (px + 34 + inclinacion, py - 10)

    if accion == "caminar":
        b1_a1, b1_a2 = 90 - paso * 32, -25
        b2_a1, b2_a2 = 90 + paso * 32, -25
    elif accion in ("jugar", "golpe"):
        swing = -65 + int(math.sin(fase) * 45)
        b1_a1, b1_a2 = 125, -35
        b2_a1, b2_a2 = swing, -30
    elif accion == "celebrar":
        b1_a1, b1_a2 = -135 + int(paso * 15), 25
        b2_a1, b2_a2 = -45 - int(paso * 15), -25
    elif accion == "espada" or con_espada:
        b1_a1, b1_a2 = 115 + int(paso * 14), -40
        b2_a1, b2_a2 = -52 + int(paso * 8), -32
    elif accion == "sorpresa":
        b1_a1, b1_a2 = -145, 45
        b2_a1, b2_a2 = -35, -45
    else:
        # Gesticulación natural de narrador doblando codos
        b1_a1, b1_a2 = 120 + int(paso * 18), -55 - int(paso * 20)
        b2_a1, b2_a2 = 55 - int(paso * 18), -65 + int(paso * 20)

    _, mano_izq = dibujar_extremidad(d, hombro_izq[0], hombro_izq[1], b1_a1, 42, b1_a2, 40, 13, piel, color_chaqueta, color_chaqueta)
    _, mano_der = dibujar_extremidad(d, hombro_der[0], hombro_der[1], b2_a1, 42, b2_a2, 40, 13, piel, color_chaqueta, color_chaqueta)

    d.ellipse([mano_izq[0] - 11, mano_izq[1] - 11, mano_izq[0] + 11, mano_izq[1] + 11], fill=piel, outline=(25, 25, 25), width=3)
    d.ellipse([mano_der[0] - 11, mano_der[1] - 11, mano_der[0] + 11, mano_der[1] + 11], fill=piel, outline=(25, 25, 25), width=3)

    # Accesorio en mano derecha (Espada o Raqueta)
    if con_espada or accion == "espada":
        sx, sy = mano_der[0], mano_der[1]
        d.polygon([(sx - 7, sy - 8), (sx + 7, sy - 8), (sx, sy - 225)], fill=(235, 240, 248), outline=(25, 25, 25))
        d.line([sx - 24, sy - 8, sx + 24, sy - 8], fill=(245, 195, 50), width=8)
        brillo_y = sy - 35 - ((f_idx % 6) * 32)
        d.ellipse([sx - 10, brillo_y - 10, sx + 10, brillo_y + 10], fill=(255, 255, 255))
    elif accion in ("jugar", "golpe"):
        rx_p, ry_p = mano_der[0] + 12, mano_der[1] - 25
        d.line([mano_der[0], mano_der[1], rx_p, ry_p], fill=(135, 85, 45), width=7)
        d.ellipse([rx_p - 18, ry_p - 38, rx_p + 18, ry_p + 4], fill=(235, 235, 235), outline=(185, 45, 45), width=4)

    # Cabeza articulada con ligero cabeceo expresivo
    hx = px + inclinacion + int(paso * 3)
    hy = py - 72 + int(abs(paso) * 3)

    if not es_principe:
        for rx_c, ry_c in [(-36, -24), (-22, -40), (0, -44), (22, -40), (36, -24), (-38, -4), (38, -4)]:
            d.ellipse([hx + rx_c - 16, hy + ry_c - 16, hx + rx_c + 16, hy + ry_c + 16], fill=(42, 28, 22), outline=(25, 25, 25), width=3)

    d.ellipse([hx - 35, hy - 35, hx + 35, hy + 35], fill=piel, outline=(25, 25, 25), width=4)

    # Ojos y boca expresivos
    d.ellipse([hx - 21, hy - 14, hx - 4, hy + 5], fill=(255, 255, 255), outline=(25, 25, 25), width=3)
    d.ellipse([hx + 4, hy - 14, hx + 21, hy + 5], fill=(255, 255, 255), outline=(25, 25, 25), width=3)
    d.ellipse([hx - 15, hy - 8, hx - 7, hy], fill=(25, 25, 25))
    d.ellipse([hx + 9, hy - 8, hx + 17, hy], fill=(25, 25, 25))

    if f_idx % 2 == 1:
        d.ellipse([hx - 10, hy + 11, hx + 10, hy + 25], fill=(185, 55, 55), outline=(25, 25, 25), width=3)
    else:
        d.arc([hx - 13, hy + 9, hx + 13, hy + 23], start=0, end=180, fill=(25, 25, 25), width=4)

    # Corona y estrellitas si es el príncipe
    if es_principe:
        cy_cor = hy - 34 - (18 if golpeado else 0)
        d.polygon([
            (hx - 22, cy_cor), (hx - 26, cy_cor - 26), (hx - 9, cy_cor - 11),
            (hx, cy_cor - 30), (hx + 9, cy_cor - 11), (hx + 26, cy_cor - 26), (hx + 22, cy_cor)
        ], fill=(248, 200, 50), outline=(25, 25, 25))
        if golpeado:
            for s_i in range(3):
                ang_s = f_idx * 1.1 + s_i * 2.1
                sx_e = hx + int(math.cos(ang_s) * 46)
                sy_e = hy - 48 + int(math.sin(ang_s) * 12)
                d.ellipse([sx_e - 7, sy_e - 7, sx_e + 7, sy_e + 7], fill=(250, 210, 55), outline=(25, 25, 25), width=2)


def dibujar_escena_identica(ruta_destino, idx, banner, tipo_escena, accion, f_idx):
    w, h = 540, 960
    img = Image.new("RGB", (w, h), (240, 180, 50))
    d = ImageDraw.Draw(img)

    if "palacio" in tipo_escena:
        d.rectangle([0, 0, w, h], fill=(125, 192, 245))
        d.ellipse([390 + f_idx * 4, 85, 485 + f_idx * 4, 150], fill=(255, 255, 255))
        d.polygon([(25, 395), (270, 255), (515, 395)], fill=(242, 224, 192), outline=(45, 45, 45))
        d.ellipse([248, 315, 292, 360], fill=(242, 192, 55), outline=(45, 45, 45), width=4)
        d.rectangle([25, 395, 515, 720], fill=(246, 232, 206), outline=(45, 45, 45), width=4)
        for col_x in range(55, 470, 72):
            d.rounded_rectangle([col_x, 430, col_x + 38, 515], radius=16, fill=(135, 185, 235), outline=(45, 45, 45), width=4)
            d.rounded_rectangle([col_x, 540, col_x + 38, 625], radius=16, fill=(135, 185, 235), outline=(45, 45, 45), width=4)
        for arb_x in range(30, 520, 80):
            d.pieslice([arb_x, 678, arb_x + 90, 762], start=180, end=360, fill=(75, 165, 75), outline=(45, 45, 45), width=4)
        d.rectangle([0, 720, w, h], fill=(216, 184, 132))
        d.line([0, 720, w, 720], fill=(45, 45, 45), width=4)

        es_golpe = accion == "golpe"
        dibujar_personaje_articulado(d, 155, 650, f_idx, accion="sorpresa" if es_golpe else "hablar", con_capa=False, color_chaqueta=(215, 48, 48), es_principe=True, golpeado=es_golpe)
        dibujar_personaje_articulado(d, 375, 650, f_idx, accion=accion, con_capa=False, con_espada=False)

        if accion in ("jugar", "golpe"):
            pel_x = 310 - f_idx * 28
            pel_y = 570 - int(math.sin((f_idx / 5.0) * math.pi) * 45)
            d.ellipse([pel_x - 10, pel_y - 10, pel_x + 10, pel_y + 10], fill=(255, 240, 65), outline=(25, 25, 25), width=3)

    elif "barco" in tipo_escena:
        for y in range(0, 560, 10):
            t = y / 560.0
            r = int(115 * (1 - t) + 245 * t)
            g = int(175 * (1 - t) + 205 * t)
            b = int(225 * (1 - t) + 145 * t)
            d.rectangle([0, y, w, y + 10], fill=(r, g, b))
        d.rectangle([0, 560, w, h], fill=(32, 118, 188))
        for wy in range(590, h, 52):
            for wx in range(25, w - 40, 100):
                ox = (wx + f_idx * 15) % (w - 40)
                d.line([ox, wy, ox + 30, wy], fill=(145, 215, 250), width=4)
        d.pieslice([-55, 495, 180, 620], start=180, end=360, fill=(85, 175, 75), outline=(35, 35, 35), width=4)
        d.line([70, 500, 55, 405], fill=(135, 85, 45), width=10)
        for ang_p in [-2.5, -1.8, -0.8, -0.2]:
            d.line([55, 405, 55 + int(math.cos(ang_p) * 50), 405 + int(math.sin(ang_p) * 32)], fill=(65, 155, 65), width=8)
        bx = 195 + f_idx * 14
        by = 540 + int(math.sin(f_idx * 1.2) * 5)
        d.rectangle([bx + 42, by - 125, bx + 50, by], fill=(95, 60, 35))
        d.rectangle([bx + 108, by - 145, bx + 116, by], fill=(95, 60, 35))
        d.polygon([(bx + 50, by - 120), (bx + 102, by - 88), (bx + 50, by - 32)], fill=(250, 250, 248), outline=(35, 35, 35))
        d.polygon([(bx + 116, by - 135), (bx + 175, by - 98), (bx + 116, by - 32)], fill=(250, 250, 248), outline=(35, 35, 35))
        d.polygon([(bx, by), (bx + 210, by), (bx + 182, by + 44), (bx + 28, by + 44)], fill=(155, 98, 52), outline=(35, 35, 35))

    elif "congreso" in tipo_escena:
        d.rectangle([0, 0, w, h], fill=(228, 224, 214))
        for col_x in range(15, w, 44):
            d.rectangle([col_x, 0, col_x + 22, 640], fill=(246, 244, 238), outline=(45, 45, 45), width=3)
        d.rectangle([0, 505, w, 655], fill=(175, 118, 68), outline=(35, 35, 35), width=4)
        d.rectangle([0, 655, w, h], fill=(216, 198, 168))
        colores_traje = [(45, 85, 165), (75, 75, 85), (215, 55, 115), (95, 75, 55)]
        for i_p in range(4):
            cx_p = 75 + i_p * 130
            cab = int(math.sin(f_idx + i_p) * 3)
            d.rounded_rectangle([cx_p - 44, 520, cx_p + 44, 642], radius=12, fill=(215, 155, 65), outline=(35, 35, 35), width=4)
            d.rounded_rectangle([cx_p - 32, 576, cx_p + 32, 642], radius=10, fill=colores_traje[i_p], outline=(35, 35, 35), width=3)
            d.ellipse([cx_p - 26, 526 + cab, cx_p + 26, 578 + cab], fill=(235, 188, 152), outline=(35, 35, 35), width=3)
            d.ellipse([cx_p - 13, 544 + cab, cx_p - 4, 553 + cab], fill=(25, 25, 25))
            d.ellipse([cx_p + 4, 544 + cab, cx_p + 13, 553 + cab], fill=(25, 25, 25))
        d.ellipse([150, 500, 265, 655], outline=(225, 42, 42), width=7)

    elif "puente" in tipo_escena:
        d.rectangle([0, 0, w, h], fill=(135, 198, 245))
        d.pieslice([-75, 410, 335, 655], start=180, end=360, fill=(85, 165, 72), outline=(35, 35, 35), width=4)
        d.pieslice([205, 390, 615, 655], start=180, end=360, fill=(72, 148, 62), outline=(35, 35, 35), width=4)
        d.rectangle([0, 600, w, 715], fill=(198, 168, 128), outline=(35, 35, 35), width=4)
        d.pieslice([160, 652, 380, 780], start=180, end=360, fill=(45, 125, 195), outline=(35, 35, 35), width=4)
        d.rectangle([0, 715, w, h], fill=(45, 125, 195))
        dibujar_personaje_articulado(d, 270, 460, f_idx, accion=accion, con_capa=True, con_espada=True)

    elif "vitrina" in tipo_escena:
        d.rectangle([0, 0, w, h], fill=(32, 34, 56))
        d.polygon([(195, 0), (345, 0), (460, h), (80, h)], fill=(65, 62, 95))
        d.rectangle([190, 420, 350, 700], fill=(95, 92, 125), outline=(220, 225, 235), width=4)
        d.rectangle([175, 700, 365, 810], fill=(135, 85, 45), outline=(25, 25, 25), width=4)
        sx, sy = 270, 668
        d.polygon([(sx - 8, sy - 38), (sx + 8, sy - 38), (sx, sy - 230)], fill=(235, 240, 248), outline=(25, 25, 25))
        d.line([sx - 26, sy - 38, sx + 26, sy - 38], fill=(245, 195, 50), width=9)
        brillo_y = sy - 60 - (f_idx * 28)
        d.ellipse([sx - 10, brillo_y - 10, sx + 10, brillo_y + 10], fill=(255, 255, 255))

    elif "lluvia" in tipo_escena:
        d.rectangle([0, 0, w, h], fill=(24, 38, 68))
        d.polygon([(205, 0), (335, 0), (450, h), (90, h)], fill=(42, 62, 102))
        for r_i in range(24):
            rx = (r_i * 73 + f_idx * 30) % w
            ry = (r_i * 119 + f_idx * 95) % h
            d.line([rx, ry, rx - 8, ry + 24], fill=(135, 175, 225), width=3)
        dibujar_personaje_articulado(d, 270, 640, f_idx, accion="caminar", con_capa=False, con_espada=False)

    elif "rayos_rojos" in tipo_escena:
        dibujar_sunburst(d, w, h, (218, 88, 62), (188, 62, 42), -f_idx * 0.04)
        dibujar_personaje_articulado(d, 270, 645, f_idx, accion=accion, con_capa=True, con_espada=True)

    else:
        dibujar_sunburst(d, w, h, (248, 192, 52), (235, 138, 38), f_idx * 0.04)
        dibujar_personaje_articulado(d, 270, 645, f_idx, accion=accion, con_capa=True, con_espada=True)

    # Banner posicionado más abajo (by1=255) para que NUNCA choque con los subtítulos superiores
    f_banner = cargar_fuente(28)
    bbox = d.textbbox((0, 0), banner, font=f_banner)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    pad_x, pad_y = 22, 13
    bx1 = (w - tw) // 2 - pad_x
    by1 = 255
    bx2 = (w + tw) // 2 + pad_x
    by2 = by1 + th + pad_y * 2

    es_rojo = idx % 2 == 1
    bg_ban = (212, 42, 42) if es_rojo else (255, 255, 255)
    txt_ban = (255, 255, 255) if es_rojo else (25, 25, 25)

    d.rounded_rectangle([bx1 + 5, by1 + 6, bx2 + 5, by2 + 6], radius=12, fill=(20, 20, 20))
    d.rounded_rectangle([bx1, by1, bx2, by2], radius=12, fill=bg_ban, outline=(20, 20, 20), width=5)
    d.text(((w - tw) // 2, by1 + pad_y - 3), banner, fill=txt_ban, font=f_banner)

    img.save(ruta_destino, "JPEG", quality=85)


def ejecutar_ffmpeg(cmd):
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        raise RuntimeError(res.stderr[-300:] if res.stderr else "Error desconocido en FFmpeg")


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
                dibujar_escena_identica(f_path, i, esc["banner"], esc["escena"], esc.get("accion", "hablar"), f_num)

            clip_path = f"{work_dir}/clip_{i}.mp4"
            # Cámara fija y limpia sin bamboleo que maree
            ejecutar_ffmpeg([
                "ffmpeg", "-y", "-stream_loop", "-1", "-framerate", "8",
                "-i", f"{work_dir}/img_{i}_%d.jpg",
                "-vf", "fps=16",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "27",
                "-threads", "1", "-t", f"{dur_escena:.3f}", "-pix_fmt", "yuv420p", clip_path
            ])
            clips.append(clip_path)

            for f_num in range(6):
                os.remove(f"{work_dir}/img_{i}_{f_num}.jpg")

        lista_txt = f"{work_dir}/lista.txt"
        with open(lista_txt, "w") as f:
            for c in clips:
                f.write(f"file '{c}'\n")

        video_sin_subs = f"{work_dir}/raw.mp4"
        ejecutar_ffmpeg([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista_txt,
            "-i", ruta_mp3, "-c:v", "copy", "-c:a", "aac", "-shortest", video_sin_subs
        ])

        video_final = f"{work_dir}/final.mp4"
        estilo_subs = (
            "FontName=DejaVu Sans,FontSize=18,Bold=1,"
            "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
            "BorderStyle=1,Outline=2,Shadow=1,Alignment=6,MarginV=14"
        )
        ejecutar_ffmpeg([
            "ffmpeg", "-y", "-i", video_sin_subs,
            "-vf", f"subtitles={ruta_srt}:force_style='{estilo_subs}'",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "27",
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
