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
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from render_html import (
    generar_html_plano,
    grabar_escenas_batch,
    limpiar_svg_fondo_extra,
)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MARCA_DE_AGUA = os.environ.get("WATERMARK_TEXT", "").strip()

CATEGORIAS_VIRALES = [
    "historias reales sorprendentes de países, eventos históricos y personajes únicos",
    "relatos épicos, mitología, fábulas filosóficas e historias antiguas con giros inesperados",
    "psicología práctica, comportamiento humano y experimentos sociales reales",
    "misterios científicos, escalas del universo y paradojas explicadas visualmente",
    "casos de dinero, negocios, inventos locos y decisiones que cambiaron el mundo",
    "supervivencia extrema, hazañas humanas y momentos límite de la historia"
]

TEMAS_COLOR = ["azul", "morado", "rojo", "turquesa", "verde", "dorado", "oscuro", "naranja"]
ESCENARIOS = ["sunburst", "mar", "tormenta", "cueva", "bosque_isla", "palacio", "inframundo", "ciudad", "espacio", "caldero"]
PARTICULAS = ["ninguna", "estrellas", "confeti", "burbujas", "chispas", "billetes", "nieve", "lluvia", "hojas", "almas", "corazones"]
SFXS = ["whoosh", "impact", "sparkle", "pop", "error", "cash"]
PELOS = ["corto", "largo", "rizado", "mono", "despeinado", "calvo", "melena", "capucha"]
BARBAS = ["ninguna", "corta", "larga", "bigote", "barba_blanca"]
OJOS_TIPOS = ["normal", "ciclope", "brillante", "gafas", "vendado"]
ROPAS = ["tunica", "armadura", "vestido", "capa_mago", "traje", "camiseta", "harapos", "traje_espacial", "bata"]
ACC_CABEZA = ["ninguno", "corona", "casco_griego", "sombrero_bruja", "laurel", "tiara", "gorra", "boina", "auriculares", "aureola", "cuernos"]
POSICIONES = ["centro", "izquierda", "derecha", "fondo_izq", "fondo_der", "fondo_centro"]
ESCALAS = ["pequeno", "normal", "grande", "gigante"]
MIRARES = ["frente", "derecha", "izquierda"]
EMOCIONES = ["neutral", "feliz", "sorprendido", "enojado", "asustado", "malvado", "triste", "seguro", "pensativo", "dormido"]
POSES = ["quieto", "saludando", "senalando", "brazos_arriba", "encogiendose", "sujetando", "cruzados"]
PROPS_MANO = [
    "ninguno", "espada", "arco", "tridente", "varita", "antorcha", "rayo", "pocion",
    "baston", "escudo", "dinero", "celular", "libro", "lupa", "trofeo", "corazon",
    "bandera", "cerdo", "llave", "reloj", "corona_mano", "fuego"
]
EFECTOS = ["ninguno", "interrogacion", "exclamacion", "zzz", "sudor", "corazones", "rayos", "furia", "brillos", "aura", "x_roja"]
WIDGET_TIPOS = ["ninguno", "contador", "progreso", "alerta", "burbujas", "lista_x", "comparacion", "switch", "poster"]

ESQUEMA_GUION_MODULAR = {
    "type": "OBJECT",
    "properties": {
        "titulo": {"type": "STRING"},
        "descripcion": {"type": "STRING"},
        "elenco": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "id": {"type": "STRING"},
                    "nombre": {"type": "STRING"},
                    "piel": {"type": "STRING"},
                    "estilo_cuerpo": {"type": "STRING", "enum": ["normal", "fantasma", "sombra"]},
                    "genero_silueta": {"type": "STRING", "enum": ["masculino", "femenino"]},
                    "pelo_estilo": {"type": "STRING", "enum": PELOS},
                    "pelo_color": {"type": "STRING"},
                    "barba": {"type": "STRING", "enum": BARBAS},
                    "ojos_tipo": {"type": "STRING", "enum": OJOS_TIPOS},
                    "ropa_tipo": {"type": "STRING", "enum": ROPAS},
                    "ropa_color": {"type": "STRING"},
                    "ropa_secundario": {"type": "STRING"},
                    "capa": {"type": "BOOLEAN"},
                    "accesorio_cabeza": {"type": "STRING", "enum": ACC_CABEZA},
                },
                "required": [
                    "id", "nombre", "piel", "estilo_cuerpo", "genero_silueta",
                    "pelo_estilo", "pelo_color", "barba", "ojos_tipo",
                    "ropa_tipo", "ropa_color", "ropa_secundario", "capa", "accesorio_cabeza"
                ],
            },
        },
        "planos": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "etiqueta_tiempo": {"type": "STRING"},
                    "texto": {"type": "STRING"},
                    "palabras_clave": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "tema_color": {"type": "STRING", "enum": TEMAS_COLOR},
                    "escenario": {"type": "STRING", "enum": ESCENARIOS},
                    "particulas": {"type": "STRING", "enum": PARTICULAS},
                    "sfx": {"type": "STRING", "enum": SFXS},
                    "actores": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "id": {"type": "STRING"},
                                "posicion": {"type": "STRING", "enum": POSICIONES},
                                "escala": {"type": "STRING", "enum": ESCALAS},
                                "mirar": {"type": "STRING", "enum": MIRARES},
                                "emocion": {"type": "STRING", "enum": EMOCIONES},
                                "hablando": {"type": "BOOLEAN"},
                                "pose": {"type": "STRING", "enum": POSES},
                                "prop_mano": {"type": "STRING", "enum": PROPS_MANO},
                                "efecto": {"type": "STRING", "enum": EFECTOS},
                            },
                            "required": ["id", "posicion", "escala", "mirar", "emocion", "hablando", "pose", "prop_mano", "efecto"],
                        },
                    },
                    "widget": {
                        "type": "OBJECT",
                        "properties": {
                            "tipo": {"type": "STRING", "enum": WIDGET_TIPOS},
                            "titulo": {"type": "STRING"},
                            "subtitulo": {"type": "STRING"},
                            "valor": {"type": "STRING"},
                            "porcentaje": {"type": "INTEGER"},
                            "items": {"type": "ARRAY", "items": {"type": "STRING"}},
                            "estado": {"type": "STRING", "enum": ["x", "check"]},
                            "activo": {"type": "BOOLEAN"},
                        },
                        "required": ["tipo"],
                    },
                    "necesita_svg_extra": {"type": "BOOLEAN"},
                    "objeto_extra": {"type": "STRING"},
                },
                "required": [
                    "etiqueta_tiempo", "texto", "palabras_clave",
                    "tema_color", "escenario", "particulas", "sfx",
                    "actores", "widget", "necesita_svg_extra", "objeto_extra"
                ],
            },
        },
    },
    "required": ["titulo", "descripcion", "elenco", "planos"],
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


def llamar_gemini(prompt, schema=None, usar_busqueda=False, timeout=90):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY no configurada en GitHub Secrets.")

    modelos = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]
    ultimo_error = None

    for modelo in modelos:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent?key={GEMINI_API_KEY}"
        gen_cfg = {"temperature": 0.72, "maxOutputTokens": 16384}
        if schema:
            gen_cfg["responseMimeType"] = "application/json"
            gen_cfg["responseSchema"] = schema

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg
        }
        if usar_busqueda:
            payload["tools"] = [{"google_search": {}}]

        try:
            r = requests.post(url, json=payload, timeout=timeout)
            if r.status_code == 200:
                candidatos = r.json().get("candidates", [])
                if candidatos:
                    partes = candidatos[0].get("content", {}).get("parts", [])
                    texto = "".join(p.get("text", "") for p in partes).strip()
                    if texto:
                        return texto
            ultimo_error = f"HTTP {r.status_code} ({modelo}): {r.text[:220]}"
        except Exception as e:
            ultimo_error = f"{modelo}: {e}"

    raise RuntimeError(f"Fallo Gemini: {ultimo_error}")


def investigar_tema(tema):
    prompt = (
        f"Resume en 4 frases los hechos clave, personajes principales y paleta de colores "
        f"característica de '{tema}' para un Short animado viral en español."
    )
    try:
        return llamar_gemini(prompt, schema=None, usar_busqueda=True, timeout=45)
    except Exception as e:
        print(f"Aviso investigación web: {e}")
        return f"Historia dinámica y fiel sobre: {tema}"


def generar_tema_viral():
    cat = random.choice(CATEGORIAS_VIRALES)
    prompt = (
        f"Inventa UN solo tema narrativo viral y visual para un YouTube Short "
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


def generar_guion_modular(tema, contexto_web):
    prompt = (
        f"Eres director creativo y guionista de Shorts virales estilo motion graphics neo-brutalista "
        f"(ritmo rápido, planos de 2.5 a 3.5 segundos, tarjetas limpias, varios personajes expresivos interactuando).\n"
        f"Crea un Short de ~50-54 segundos (135 a 165 palabras en total) sobre: '{tema}'.\n"
        f"CONTEXTO:\n{contexto_web}\n\n"
        f"REGLAS ESTRICTAS:\n"
        f"1. 'elenco': Define entre 2 y 6 personajes distintos y fieles a la historia (ej. en La Odisea: "
        f"ulises, poseidon, ciclope, circe, calipso, penelope; en temas modernos: protagonista + rival/jefe/científico). "
        f"Usa IDs en minúsculas sin espacios ni tildes, y colores HEX exactos '#RRGGBB'. "
        f"NO pongas gafas salvo que el personaje realmente las use. Usa 'ojos_tipo':'ciclope' solo si es cíclope, "
        f"'brillante' para dioses/magos, 'estilo_cuerpo':'fantasma' para espíritus/almas.\n"
        f"2. 'planos': Crea exactamente 15 o 16 micro-planos rápidos (~9 a 11 palabras por plano, 100% EN ESPAÑOL) "
        f"con gancho fuerte en el plano 1 y un cierre que conecte en loop con el inicio.\n"
        f"3. En cada plano haz que aparezcan los personajes QUE REALMENTE corresponden a esa frase "
        f"(1, 2 o hasta 3 actores por plano; ej. si habla de Poseidón y Ulises, pon a ambos: Ulises 'izquierda' normal y "
        f"Poseidón 'fondo_der' 'gigante' con prop 'tridente'). Cambia 'tema_color', 'escenario', 'emocion', 'pose', "
        f"'prop_mano' y 'widget' entre planos para que el video se sienta vivo.\n"
        f"4. 'etiqueta_tiempo': 1 a 3 palabras en español (ej. 'LA ODISEA', 'AÑO 1', 'LA FURIA', 'PELIGRO').\n"
        f"5. 'palabras_clave': 1 a 2 palabras impactantes del 'texto' para resaltar en amarillo.\n"
        f"6. 'widget': Varía entre 'contador', 'progreso', 'alerta', 'burbujas', 'lista_x', 'comparacion', 'switch', 'poster' "
        f"o 'ninguno' (deja 'ninguno' en 4-5 planos para no recargar). Textos cortos (máx 3 palabras por item/título).\n"
        f"7. HÍBRIDO ('necesita_svg_extra' + 'objeto_extra'): Activa true en MÁXIMO 4 planos donde la frase mencione "
        f"un objeto o criatura muy icónica que NO exista como escenario ni prop (ej. 'barco griego antiguo con velas', "
        f"'caballo de Troya de madera', 'monstruo marino de seis cabezas', 'pirámide egipcia', 'cohete'). "
        f"En el resto pon false y ''."
    )

    ultimo_err = None
    for intento in range(3):
        try:
            crudo = llamar_gemini(prompt, schema=ESQUEMA_GUION_MODULAR, timeout=110)
            data = json.loads(crudo)
            if data.get("elenco") and len(data.get("planos", [])) >= 10:
                data["planos"] = data["planos"][:17]
                return data
        except Exception as e:
            ultimo_err = e
            print(f"Reintentando guion modular ({intento + 1}/3): {e}")
            time.sleep(2.0)

    raise RuntimeError(f"No se pudo generar el guion modular: {ultimo_err}")


def generar_svg_objeto_extra(objeto_desc, tema_color):
    prompt = (
        f"Dibuja UNA sola silueta/ilustración icónica en SVG plano estilo neo-brutalista "
        f"(contornos gruesos #111827, stroke-width='7' a '9', colores planos sólidos) para: '{objeto_desc}'.\n"
        f"REGLAS OBLIGATORIAS:\n"
        f"1. Responde ÚNICAMENTE con un bloque <svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 800 520\">...</svg>.\n"
        f"2. Centra el objeto en el lienzo (aprox. x=120..680, y=50..470).\n"
        f"3. PROHIBIDO incluir humanos, caras humanas, texto, letras, números, <style>, <script>, <filter>, <image>, "
        f"animaciones ni transform CSS.\n"
        f"4. Que contraste bien sobre un fondo {tema_color}."
    )
    for intento in range(2):
        try:
            resp = llamar_gemini(prompt, schema=None, timeout=60)
            limpio = limpiar_svg_fondo_extra(resp)
            if limpio:
                return limpio
        except Exception as e:
            print(f"Aviso SVG extra ({objeto_desc}, intento {intento + 1}): {e}")
            time.sleep(1.0)
    return ""


async def _sintetizar_tts_async(texto, salida_mp3):
    palabras = []
    kwargs = {"rate": "+10%"}
    try:
        comm = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", boundary="WordBoundary", **kwargs)
    except TypeError:
        comm = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", **kwargs)

    with open(salida_mp3, "wb") as f:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                f.write(chunk["data"])
            elif ctype == "WordBoundary":
                start_s = float(chunk.get("offset", 0)) / 10_000_000.0
                dur_s = float(chunk.get("duration", 0)) / 10_000_000.0
                txt = str(chunk.get("text", "")).strip()
                if txt:
                    palabras.append({"text": txt, "start": start_s, "end": start_s + max(0.06, dur_s)})
    return palabras


def sintetizar_tts_con_tiempos(texto, salida_mp3):
    return asyncio.run(_sintetizar_tts_async(texto, salida_mp3))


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
            if t < 0.22 and tipo_sfx == "whoosh":
                env = math.sin(math.pi * (t / 0.22))
                val += rng.uniform(-1.0, 1.0) * env * 1450
            elif tipo_sfx == "impact" and t < 0.42:
                env_imp = math.exp(-t * 9.0)
                freq_imp = 110.0 * math.exp(-t * 4.5) + 36.0
                val += math.sin(2 * math.pi * freq_imp * t) * env_imp * 4200
            elif tipo_sfx == "sparkle" and t < 0.40:
                env_sp = math.exp(-t * 7.0)
                val += (math.sin(2 * math.pi * 880 * t) + 0.5 * math.sin(2 * math.pi * 1320 * t)) * env_sp * 1500
            elif tipo_sfx == "pop" and t < 0.14:
                env_p = math.exp(-t * 28.0)
                freq_p = 260.0 + t * 2400.0
                val += math.sin(2 * math.pi * freq_p * t) * env_p * 3200
            elif tipo_sfx == "error" and t < 0.30:
                env_e = math.exp(-t * 6.0)
                freq_e = 185.0 if t < 0.14 else 142.0
                val += (1.0 if math.sin(2 * math.pi * freq_e * t) > 0 else -1.0) * env_e * 1350
            elif tipo_sfx == "cash" and t < 0.42:
                env_c = math.exp(-t * 7.5)
                freq_c = 1046.5 if t < 0.10 else 1568.0
                val += math.sin(2 * math.pi * freq_c * t) * env_c * 2100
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
            pulso = 0.55 + 0.45 * math.sin(2 * math.pi * 1.35 * t)
            onda = math.sin(2 * math.pi * 65.4 * t) * 0.52 + math.sin(2 * math.pi * 98.0 * t) * 0.48
            val = int(onda * pulso * 540)
            frames.extend(struct.pack("<h", max(-32767, min(32767, val))))
        wf.writeframes(frames)


def obtener_duracion(ruta_audio):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", ruta_audio
    ]
    res = subprocess.check_output(cmd).decode().strip()
    return max(1.0, float(res))


def construir_video_hd(tema):
    trabajo = f"/tmp/short_motion_{int(time.time())}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        print(f"Investigando tema: {tema}...")
        contexto_web = investigar_tema(tema)
        guion = generar_guion_modular(tema, contexto_web)
        titulo_tema = guion.get("titulo", tema)

        elenco_lista = guion.get("elenco") or []
        elenco_map = {str(c.get("id", "")).strip(): c for c in elenco_lista if c.get("id")}
        planos = guion.get("planos") or []
        total = len(planos)
        print(f"Elenco ({len(elenco_map)} personajes): {', '.join(elenco_map.keys())}")
        print(f"Planos generados: {total}")

        extras_generados = 0
        svgs_extra = {}
        for i, pl in enumerate(planos):
            obj_desc = (pl.get("objeto_extra") or "").strip()
            if pl.get("necesita_svg_extra") and obj_desc and extras_generados < 4:
                print(f"Generando silueta SVG híbrida ({extras_generados + 1}/4) para plano {i + 1}: {obj_desc}...")
                svg_ok = generar_svg_objeto_extra(obj_desc, pl.get("tema_color", "azul"))
                if svg_ok:
                    svgs_extra[i] = svg_ok
                    extras_generados += 1

        items_render = []
        meta_planos = []
        for i, pl in enumerate(planos):
            print(f"Sintetizando voz y armando HTML plano {i + 1}/{total}...")
            mp3_path = os.path.join(trabajo, f"voz_{i}.mp3")
            palabras_t = sintetizar_tts_con_tiempos(pl["texto"], mp3_path)
            dur_voz = obtener_duracion(mp3_path)
            dur_total = dur_voz + 0.16

            sfx_wav = os.path.join(trabajo, f"sfx_{i}.wav")
            generar_sfx_escena(sfx_wav, dur_total, tipo_sfx=pl.get("sfx", "pop"))

            actores_validos = [a for a in (pl.get("actores") or []) if a.get("id") in elenco_map]
            if not actores_validos and elenco_map:
                primer_id = next(iter(elenco_map.keys()))
                actores_validos = [{
                    "id": primer_id, "posicion": "centro", "escala": "normal",
                    "mirar": "frente", "emocion": "neutral", "hablando": True,
                    "pose": "quieto", "prop_mano": "ninguno", "efecto": "ninguno",
                }]
            pl_safe = {**pl, "actores": actores_validos}

            html_plano = generar_html_plano(
                plano=pl_safe,
                elenco_map=elenco_map,
                dur_voz_seg=dur_voz,
                dur_total_seg=dur_total,
                palabras_tiempo=palabras_t,
                svg_fondo_extra=svgs_extra.get(i, ""),
                marca_agua=MARCA_DE_AGUA,
            )

            video_mudo = os.path.join(trabajo, f"mudo_{i}.mp4")
            items_render.append({
                "idx": i,
                "html": html_plano,
                "dur": dur_total,
                "salida_mp4": video_mudo,
            })
            meta_planos.append({
                "idx": i,
                "mudo": video_mudo,
                "mp3": mp3_path,
                "sfx": sfx_wav,
                "dur": dur_total,
            })

        print(f"Renderizando {total} micro-planos en Chromium (1080x1920 @ 30 FPS)...")
        grabar_escenas_batch(items_render, trabajo)

        clips_escena = []
        for m in meta_planos:
            clip_mp4 = os.path.join(trabajo, f"clip_{m['idx']}.mp4")
            subprocess.run([
                "ffmpeg", "-y",
                "-i", m["mudo"],
                "-i", m["mp3"],
                "-i", m["sfx"],
                "-filter_complex",
                "[1:a]aresample=44100,aformat=channel_layouts=stereo,apad=pad_dur=0.16[v];"
                "[2:a]aresample=44100,aformat=channel_layouts=stereo[s];"
                "[v][s]amix=inputs=2:duration=first:dropout_transition=0.2[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-t", f"{m['dur']:.3f}",
                "-c:v", "copy",
                "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k",
                clip_mp4
            ], check=True)
            clips_escena.append(clip_mp4)

        lista_txt = os.path.join(trabajo, "lista.txt")
        with open(lista_txt, "w", encoding="utf-8") as f:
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

        video_final = f"/tmp/final_motion_1080p_{int(time.time())}.mp4"
        if dur_total > 57.5:
            factor = min(1.25, dur_total / 55.5)
            v_pts = 1.0 / factor
            subprocess.run([
                "ffmpeg", "-y", "-i", video_unido, "-i", amb_wav,
                "-filter_complex",
                f"[0:v]setpts={v_pts:.4f}*PTS[vout];"
                f"[0:a]atempo={factor:.4f}[va];"
                f"[1:a]aresample=44100,aformat=channel_layouts=stereo[amb];"
                f"[va][amb]amix=inputs=2:duration=first:dropout_transition=1.5[aout]",
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k",
                "-movflags", "+faststart",
                video_final
            ], check=True)
        else:
            subprocess.run([
                "ffmpeg", "-y", "-i", video_unido, "-i", amb_wav,
                "-filter_complex",
                "[1:a]aresample=44100,aformat=channel_layouts=stereo[amb];"
                "[0:a][amb]amix=inputs=2:duration=first:dropout_transition=1.5[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy",
                "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k",
                "-movflags", "+faststart",
                video_final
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
    print("Iniciando motor híbrido (Elenco modular + UI neo-brutalista + siluetas SVG)...")
    chat_id = os.environ.get("INPUT_CHAT_ID", "").strip()
    tema_in = os.environ.get("INPUT_TEMA", "").strip()
    subir_yt = os.environ.get("INPUT_SUBIR_YT", "false").strip().lower() == "true"

    tema_final = tema_in if tema_in else generar_tema_viral()

    video_path = None
    try:
        enviar_mensaje(chat_id, f"🎬 Creando elenco modular y micro-planos animados para:\n«{tema_final}»...")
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
