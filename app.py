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
VOZ = "es-US-AlonsoNeural"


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
            {"narracion": "¿Tú sabes la verdadera historia de la espada de Simón Bolívar?", "banner": "¡NO LO CREERÁS!", "escena": "palacio"},
            {"narracion": "Todo ocurrió cuando Bolívar tenía apenas dieciséis años y vivía en Madrid.", "banner": "EN MADRID", "escena": "palacio"},
            {"narracion": "Una tarde fue invitado al palacio real para jugar una partida de raqueta.", "banner": "EL PARTIDO", "escena": "palacio"},
            {"narracion": "Su rival era nada menos que Fernando, el joven príncipe heredero de España.", "banner": "EL PRÍNCIPE", "escena": "palacio"},
            {"narracion": "En medio del juego, Bolívar golpeó la pelota tan fuerte que le dio directo en la cabeza al príncipe.", "banner": "¡PUM! EN LA CABEZA", "escena": "palacio"},
            {"narracion": "El impacto le tumbó el sombrero al futuro rey y todo el palacio quedó paralizado.", "banner": "¡SILENCIO TOTAL!", "escena": "rayos_rojos"},
            {"narracion": "La madre del príncipe exigió que Bolívar pidiera perdón de inmediato.", "banner": "EXIGÍAN DISCULPAS", "escena": "palacio"},
            {"narracion": "Pero el joven Bolívar se negó diciendo que había sido un accidente del juego.", "banner": "NO SE RINDIÓ", "escena": "rayos_amarillos"},
            {"narracion": "Nadie imaginaba en ese momento que aquel muchacho cruzaría el océano para cambiar la historia.", "banner": "AÑOS DESPUÉS", "escena": "barco"},
            {"narracion": "Veinte años después regresó con su espada en alto para liberar a cinco naciones.", "banner": "LA LIBERTAD", "escena": "puente"},
            {"narracion": "Y aquel príncipe golpeado terminó siendo el rey que perdió su imperio frente a él.", "banner": "PERDIÓ EL IMPERIO", "escena": "rayos_rojos"},
            {"narracion": "El propio Bolívar se reía contando que aquel pelotazo fue su primera victoria.", "banner": "LO CONTABA ÉL", "escena": "rayos_amarillos"},
            {"narracion": "Desde entonces su espada quedó guardada como el mayor símbolo de América.", "banner": "EL SÍMBOLO", "escena": "vitrina"},
            {"narracion": "Doscientos años después, esta historia demuestra que el destino avisa desde antes.", "banner": "200 AÑOS DESPUÉS", "escena": "congreso"},
            {"narracion": "Dime en los comentarios qué otra historia real quieres que contemos completa.", "banner": "COMENTA: QUIERO", "escena": "rayos_rojos"}
        ]

    prompt_sistema = (
        f"Escribe una historia real continua, lineal y bien cerrada de 60 segundos (unas 180 palabras) para TikTok sobre: '{tema}'. "
        "REGLA CRITICA: Cuenta UNA SOLA anécdota o suceso de principio a fin con hilo conductor. NO saltes de un dato a otro ni dejes ideas a medias. "
        "Responde SOLO en JSON valido sin texto extra: "
        '{"escenas": [{"narracion": "oracion conectada con la anterior (12-14 palabras)", "banner": "TITULO EN MAYUSCULAS DE 2 O 3 PALABRAS", "escena": "palacio"}]} '
        "Usa exactamente 15 escenas. En escena usa solo: palacio, barco, congreso, puente, vitrina, lluvia, rayos_amarillos, rayos_rojos."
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
                        if narr:
                            escenas_limpias.append({
                                "narracion": str(narr),
                                "banner": str(ban).upper()[:24],
                                "escena": str(esc_tipo).lower()
                            })
                if len(escenas_limpias) >= 12:
                    return escenas_limpias
        except Exception:
            time.sleep(1)

    return [
        {"narracion": f"¿Tú sabes la verdadera historia detrás de {tema}?", "banner": "¡NO LO CREERÁS!", "escena": "palacio"},
        {"narracion": "Todo empezó cuando nadie esperaba lo que estaba a punto de ocurrir.", "banner": "EL ORIGEN", "escena": "palacio"},
        {"narracion": "En aquel momento todo parecía tranquilo y bajo control.", "banner": "TODO TRANQUILO", "escena": "congreso"},
        {"narracion": "Sin embargo, una decisión inesperada desató una cadena de eventos.", "banner": "EL GIRO", "escena": "barco"},
        {"narracion": "Al principio nadie le dio importancia a lo que estaba pasando.", "banner": "NADIE LO NOTÓ", "escena": "palacio"},
        {"narracion": "Pero en cuestión de días la situación se volvió imposible de detener.", "banner": "¡SE SALIÓ DE CONTROL!", "escena": "rayos_rojos"},
        {"narracion": "Los protagonistas tuvieron que enfrentar el momento más difícil de todos.", "banner": "MOMENTO CRÍTICO", "escena": "lluvia"},
        {"narracion": "Cuando parecía que todo estaba perdido, ocurrió algo sorprendente.", "banner": "PERO ESPERA...", "escena": "rayos_amarillos"},
        {"narracion": "Un movimiento clave cambió por completo el resultado de aquella historia.", "banner": "EL MOVIMIENTO CLAVE", "escena": "puente"},
        {"narracion": "Todos los testigos quedaron sin palabras al ver lo que acababa de pasar.", "banner": "¡TODOS DE PIE!", "escena": "congreso"},
        {"narracion": "Aquella prueba quedó guardada como el mayor recuerdo de ese día.", "banner": "LA PRUEBA", "escena": "vitrina"},
        {"narracion": "Con el paso del tiempo se confirmó que todo había sido real.", "banner": "CONFIRMADO", "escena": "rayos_amarillos"},
        {"narracion": "Así fue como este suceso terminó marcando la historia para siempre.", "banner": "EL DESENLACE", "escena": "palacio"},
        {"narracion": "Hoy sigue siendo uno de los relatos más impresionantes que existen.", "banner": "HISTORIA REAL", "escena": "rayos_amarillos"},
        {"narracion": "Dime en los comentarios qué otra historia completa quieres escuchar.", "banner": "COMENTA: QUIERO", "escena": "rayos_rojos"}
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
def dibujar_personaje_principal(d, px, py, f_idx, con_capa=True, con_espada=True):
    rebote = int(math.sin(f_idx * 1.5) * 5)
    py = py + rebote

    if con_capa:
        d.polygon([(px - 30, py - 25), (px - 108, py + 120), (px - 20, py + 120)], fill=(205, 42, 42), outline=(25, 25, 25))

    d.rectangle([px - 28, py + 75, px - 4, py + 155], fill=(238, 235, 225), outline=(25, 25, 25), width=4)
    d.rectangle([px + 4, py + 75, px + 28, py + 155], fill=(238, 235, 225), outline=(25, 25, 25), width=4)
    d.pieslice([px - 38, py + 142, px - 2, py + 172], start=180, end=360, fill=(45, 32, 25), outline=(25, 25, 25), width=4)
    d.pieslice([px + 2, py + 142, px + 38, py + 172], start=180, end=360, fill=(45, 32, 25), outline=(25, 25, 25), width=4)

    d.rounded_rectangle([px - 36, py - 25, px + 36, py + 80], radius=12, fill=(38, 68, 155), outline=(25, 25, 25), width=4)
    for by in [py - 5, py + 18, py + 41, py + 62]:
        d.ellipse([px - 5, by - 4, px + 5, by + 4], fill=(245, 200, 55))
    d.ellipse([px - 48, py - 30, px - 24, py - 12], fill=(245, 200, 55), outline=(25, 25, 25), width=3)
    d.ellipse([px + 24, py - 30, px + 48, py - 12], fill=(245, 200, 55), outline=(25, 25, 25), width=3)

    gesto_izq = int(math.sin(f_idx * 1.8) * 16)
    d.line([px - 36, py - 10, px - 78, py + 35 + gesto_izq], fill=(38, 68, 155), width=14)
    d.ellipse([px - 88, py + 25 + gesto_izq, px - 68, py + 45 + gesto_izq], fill=(235, 185, 145), outline=(25, 25, 25), width=3)

    if con_espada:
        d.line([px + 36, py - 10, px + 62, py - 65], fill=(38, 68, 155), width=14)
        sx, sy = px + 62, py - 65
        d.polygon([(sx - 7, sy - 10), (sx + 7, sy - 10), (sx, sy - 230)], fill=(235, 240, 248), outline=(25, 25, 25))
        d.line([sx - 24, sy - 10, sx + 24, sy - 10], fill=(245, 195, 50), width=8)
        for est_y in [sy - 75, sy - 115, sy - 155]:
            d.ellipse([sx - 4, est_y - 4, sx + 4, est_y + 4], fill=(245, 195, 50))
        brillo_y = sy - 35 - ((f_idx % 4) * 48)
        d.ellipse([sx - 11, brillo_y - 11, sx + 11, brillo_y + 11], fill=(255, 255, 255))
    else:
        d.line([px + 36, py - 10, px + 76, py + 35 - gesto_izq], fill=(38, 68, 155), width=14)
        d.ellipse([px + 66, py + 25 - gesto_izq, px + 86, py + 45 - gesto_izq], fill=(235, 185, 145), outline=(25, 25, 25), width=3)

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


def dibujar_escena_identica(ruta_destino, idx, banner, tipo_escena, f_idx):
    w, h = 580, 1030
    img = Image.new("RGB", (w, h), (240, 180, 50))
    d = ImageDraw.Draw(img)

    if "palacio" in tipo_escena:
        d.rectangle([0, 0, w, h], fill=(125, 192, 245))
        d.ellipse([420 + f_idx * 5, 75, 520 + f_idx * 5, 145], fill=(255, 255, 255))
        d.polygon([(30, 390), (290, 240), (550, 390)], fill=(242, 224, 192), outline=(45, 45, 45))
        d.ellipse([265, 305, 315, 355], fill=(242, 192, 55), outline=(45, 45, 45), width=4)
        d.rectangle([30, 390, 550, 750], fill=(246, 232, 206), outline=(45, 45, 45), width=4)
        for col_x in range(65, 500, 75):
            d.rounded_rectangle([col_x, 430, col_x + 42, 520], radius=18, fill=(135, 185, 235), outline=(45, 45, 45), width=4)
            d.rounded_rectangle([col_x, 550, col_x + 42, 640], radius=18, fill=(135, 185, 235), outline=(45, 45, 45), width=4)
        for arb_x in range(40, 560, 85):
            d.pieslice([arb_x, 705, arb_x + 95, 795], start=180, end=360, fill=(75, 165, 75), outline=(45, 45, 45), width=4)
        d.rectangle([0, 750, w, h], fill=(216, 184, 132))
        d.line([0, 750, w, 750], fill=(45, 45, 45), width=4)

        dibujar_personaje_principal(d, 385, 665, f_idx, con_capa=False, con_espada=False)
        rx, ry = 175, 665
        d.rectangle([rx - 26, ry + 75, rx - 4, ry + 155], fill=(225, 222, 212), outline=(25, 25, 25), width=4)
        d.rectangle([rx + 4, ry + 75, rx + 26, ry + 155], fill=(225, 222, 212), outline=(25, 25, 25), width=4)
        d.rounded_rectangle([rx - 34, ry - 25, rx + 34, ry + 80], radius=12, fill=(215, 48, 48), outline=(25, 25, 25), width=4)
        d.ellipse([rx - 34, ry - 108, rx + 34, ry - 40], fill=(242, 196, 162), outline=(25, 25, 25), width=4)
        d.polygon([(rx - 20, ry - 105), (rx - 24, ry - 132), (rx - 8, ry - 116), (rx, ry - 136), (rx + 8, ry - 116), (rx + 24, ry - 132), (rx + 20, ry - 105)], fill=(248, 200, 50), outline=(25, 25, 25))
        for s_i in range(3):
            ang_s = f_idx * 1.2 + s_i * 2.1
            sx_e = rx + int(math.cos(ang_s) * 48)
            sy_e = ry - 135 + int(math.sin(ang_s) * 14)
            d.ellipse([sx_e - 8, sy_e - 8, sx_e + 8, sy_e + 8], fill=(250, 210, 55), outline=(25, 25, 25), width=2)

    elif "barco" in tipo_escena:
        for y in range(0, 580, 10):
            t = y / 580.0
            r = int(115 * (1 - t) + 245 * t)
            g = int(175 * (1 - t) + 205 * t)
            b = int(225 * (1 - t) + 145 * t)
            d.rectangle([0, y, w, y + 10], fill=(r, g, b))
        d.rectangle([0, 580, w, h], fill=(32, 118, 188))
        for wy in range(610, h, 55):
            for wx in range(30, w - 40, 105):
                ox = (wx + f_idx * 18) % (w - 40)
                d.line([ox, wy, ox + 32, wy], fill=(145, 215, 250), width=4)
        d.pieslice([-60, 515, 190, 645], start=180, end=360, fill=(85, 175, 75), outline=(35, 35, 35), width=4)
        d.line([75, 520, 60, 415], fill=(135, 85, 45), width=10)
        for ang_p in [-2.5, -1.8, -0.8, -0.2]:
            d.line([60, 415, 60 + int(math.cos(ang_p) * 55), 415 + int(math.sin(ang_p) * 35)], fill=(65, 155, 65), width=8)
        bx = 210 + f_idx * 16
        by = 560 + int(math.sin(f_idx * 1.5) * 5)
        d.rectangle([bx + 45, by - 135, bx + 53, by], fill=(95, 60, 35))
        d.rectangle([bx + 115, by - 155, bx + 123, by], fill=(95, 60, 35))
        d.polygon([(bx + 53, by - 130), (bx + 108, by - 95), (bx + 53, by - 35)], fill=(250, 250, 248), outline=(35, 35, 35))
        d.polygon([(bx + 123, by - 145), (bx + 185, by - 105), (bx + 123, by - 35)], fill=(250, 250, 248), outline=(35, 35, 35))
        d.polygon([(bx, by), (bx + 225, by), (bx + 195, by + 48), (bx + 30, by + 48)], fill=(155, 98, 52), outline=(35, 35, 35))

    elif "congreso" in tipo_escena:
        d.rectangle([0, 0, w, h], fill=(228, 224, 214))
        for col_x in range(15, w, 46):
            d.rectangle([col_x, 0, col_x + 24, 660], fill=(246, 244, 238), outline=(45, 45, 45), width=3)
        d.rectangle([0, 520, w, 680], fill=(175, 118, 68), outline=(35, 35, 35), width=4)
        d.rectangle([0, 680, w, h], fill=(216, 198, 168))
        colores_traje = [(45, 85, 165), (75, 75, 85), (215, 55, 115), (95, 75, 55)]
        for i_p in range(4):
            cx_p = 80 + i_p * 140
            d.rounded_rectangle([cx_p - 48, 535, cx_p + 48, 665], radius=12, fill=(215, 155, 65), outline=(35, 35, 35), width=4)
            d.rounded_rectangle([cx_p - 34, 595, cx_p + 34, 665], radius=10, fill=colores_traje[i_p], outline=(35, 35, 35), width=3)
            d.ellipse([cx_p - 28, 542, cx_p + 28, 598], fill=(235, 188, 152), outline=(35, 35, 35), width=3)
            d.ellipse([cx_p - 14, 560, cx_p - 4, 570], fill=(25, 25, 25))
            d.ellipse([cx_p + 4, 560, cx_p + 14, 570], fill=(25, 25, 25))
        d.ellipse([160, 515, 285, 680], outline=(225, 42, 42), width=7)

    elif "puente" in tipo_escena:
        d.rectangle([0, 0, w, h], fill=(135, 198, 245))
        d.pieslice([-80, 420, 360, 680], start=180, end=360, fill=(85, 165, 72), outline=(35, 35, 35), width=4)
        d.pieslice([220, 400, 660, 680], start=180, end=360, fill=(72, 148, 62), outline=(35, 35, 35), width=4)
        d.rectangle([0, 620, w, 740], fill=(198, 168, 128), outline=(35, 35, 35), width=4)
        d.pieslice([170, 675, 410, 810], start=180, end=360, fill=(45, 125, 195), outline=(35, 35, 35), width=4)
        d.rectangle([0, 740, w, h], fill=(45, 125, 195))
        dibujar_personaje_principal(d, 290, 470, f_idx, con_capa=True, con_espada=True)

    elif "vitrina" in tipo_escena:
        d.rectangle([0, 0, w, h], fill=(32, 34, 56))
        d.polygon([(210, 0), (370, 0), (490, h), (90, h)], fill=(65, 62, 95))
        d.rectangle([205, 430, 375, 730], fill=(95, 92, 125), outline=(220, 225, 235), width=4)
        d.rectangle([190, 730, 390, 845], fill=(135, 85, 45), outline=(25, 25, 25), width=4)
        sx, sy = 290, 695
        d.polygon([(sx - 8, sy - 40), (sx + 8, sy - 40), (sx, sy - 245)], fill=(235, 240, 248), outline=(25, 25, 25))
        d.line([sx - 28, sy - 40, sx + 28, sy - 40], fill=(245, 195, 50), width=9)

    elif "lluvia" in tipo_escena:
        d.rectangle([0, 0, w, h], fill=(24, 38, 68))
        d.polygon([(220, 0), (360, 0), (480, h), (100, h)], fill=(42, 62, 102))
        for r_i in range(25):
            rx = (r_i * 73 + f_idx * 35) % w
            ry = (r_i * 119 + f_idx * 120) % h
            d.line([rx, ry, rx - 8, ry + 26], fill=(135, 175, 225), width=3)
        dibujar_personaje_principal(d, 290, 650, f_idx, con_capa=False, con_espada=False)

    elif "rayos_rojos" in tipo_escena:
        dibujar_sunburst(d, w, h, (218, 88, 62), (188, 62, 42), -f_idx * 0.05)
        dibujar_personaje_principal(d, 290, 660, f_idx, con_capa=True, con_espada=True)

    else:
        dibujar_sunburst(d, w, h, (248, 192, 52), (235, 138, 38), f_idx * 0.05)
        dibujar_personaje_principal(d, 290, 660, f_idx, con_capa=True, con_espada=True)

    f_banner = cargar_fuente(30)
    bbox = d.textbbox((0, 0), banner, font=f_banner)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    pad_x, pad_y = 24, 14
    bx1 = (w - tw) // 2 - pad_x
    by1 = 215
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
            for f_num in range(4):
                f_path = f"{work_dir}/img_{i}_{f_num}.jpg"
                dibujar_escena_identica(f_path, i, esc["banner"], esc["escena"], f_num)

            clip_path = f"{work_dir}/clip_{i}.mp4"
            if i % 2 == 1:
                filtro_cam = "fps=12,crop=510:906:x='35+10*sin(t*1.5)':y='55+8*cos(t*1.2)',scale=540:960"
            else:
                filtro_cam = "fps=12,crop=540:960:x='20+8*sin(t*1.4)':y='35+8*cos(t*1.2)'"

            ejecutar_ffmpeg([
                "ffmpeg", "-y", "-stream_loop", "-1", "-framerate", "4",
                "-i", f"{work_dir}/img_{i}_%d.jpg",
                "-vf", filtro_cam,
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
                "-threads", "1", "-t", f"{dur_escena:.3f}", "-pix_fmt", "yuv420p", clip_path
            ])
            clips.append(clip_path)

            for f_num in range(4):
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
            "FontName=DejaVu Sans,FontSize=20,Bold=1,"
            "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
            "BorderStyle=1,Outline=2,Shadow=1,Alignment=6,MarginV=26"
        )
        ejecutar_ffmpeg([
            "ffmpeg", "-y", "-i", video_sin_subs,
            "-vf", f"subtitles={ruta_srt}:force_style='{estilo_subs}'",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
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

