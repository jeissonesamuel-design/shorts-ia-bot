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
from render_html import envolver_html_escena, grabar_escena_html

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

ESQUEMA_GUION_BASE = {
    "type": "OBJECT",
    "properties": {
        "titulo": {"type": "STRING"},
        "descripcion": {"type": "STRING"},
        "personaje_guia": {"type": "STRING"},
        "escenas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "etiqueta_tiempo": {"type": "STRING"},
                    "texto": {"type": "STRING"},
                    "descripcion_visual": {"type": "STRING"},
                    "sfx": {"type": "STRING"}
                },
                "required": ["etiqueta_tiempo", "texto", "descripcion_visual", "sfx"]
            }
        }
    },
    "required": ["titulo", "descripcion", "personaje_guia", "escenas"]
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


def investigar_estetica_tema(tema):
    prompt = (
        f"Describe brevemente la identidad visual real de '{tema}': paleta de 4 colores HEX "
        f"exactos, atmósfera, época histórica si aplica, y qué elementos gráficos, escenarios y "
        f"objetos vectoriales deben aparecer en un video estilo motion graphics profesional."
    )
    try:
        return llamar_gemini(prompt, schema=None, usar_busqueda=True, timeout=45)
    except Exception as e:
        print(f"Aviso investigación web: {e}")
        return f"Usa colores modernos, contraste alto y gráficos vectoriales fieles a: {tema}"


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


def generar_guion_base(tema, guia_visual):
    sfxs_validos = ["whoosh", "impact", "sparkle"]

    prompt = (
        f"Eres un guionista y director de arte para videos virales de motion graphics 2D "
        f"(estilo The Infographics Show / TikTok de divulgación con personaje protagonista).\n"
        f"Crea un Short viral de ~52 segundos (140 a 160 palabras en total) sobre: '{tema}'.\n"
        f"GUÍA VISUAL:\n{guia_visual}\n\n"
        f"Divide la historia en exactamente 9 escenas secuenciales.\n\n"
        f"REGLAS ESTRICTAS:\n"
        f"1. 'personaje_guia': Define con precisión la apariencia fija del protagonista para que sea "
        f"idéntico en las 9 escenas (tanto de frente, de perfil como de espalda): estilo vector 2D plano, "
        f"color HEX exacto de piel, cabello/barba, vestimenta fiel a la época del tema (color HEX exacto de "
        f"camisa/túnica, mangas, pantalón, capa y calzado), estilo de rostro fijo (ojos redondos simples con "
        f"pupila oscura y cejas definidas, sin antifaces ni manchas oscuras en los ojos, sin gafas salvo que "
        f"la historia realmente las requiera).\n"
        f"2. 'texto': 15 a 18 palabras por escena, 100% EN ESPAÑOL (sin anglicismos innecesarios).\n"
        f"3. 'etiqueta_tiempo': 1 a 3 palabras en español (ej. 'EL INICIO', 'DATO CLAVE', 'PASO UNO').\n"
        f"4. 'sfx': elige uno de {sfxs_validos}.\n"
        f"5. 'descripcion_visual': Describe en 2 a 3 frases concretas:\n"
        f"   - La pose, emoción facial acorde a la frase (ej. tensión o miedo ante peligros, alegría solo en victorias) "
        f"y ubicación firme del protagonista (pies apoyados en el suelo/cubierta/isla, manos sujetando sus armas u objetos).\n"
        f"   - TODOS los objetos, animales, criaturas, cantidades exactas (ej. si dice 'seis cabezas', indicar seis) "
        f"y personajes secundarios nombrados en 'texto', sin sustituirlos por símbolos abstractos.\n"
        f"   - Si hay armas o proyectiles (ej. arco y flecha), especifica hacia dónde apunta el arma y que el proyectil "
        f"sale desde ella hacia el objetivo, nunca entrando desde el borde opuesto."
    )

    data = None
    ultimo_err = None
    for intento in range(3):
        try:
            crudo = llamar_gemini(prompt, schema=ESQUEMA_GUION_BASE, timeout=90)
            data = json.loads(crudo)
            if len(data.get("escenas", [])) >= 5:
                break
        except Exception as e:
            ultimo_err = e
            print(f"Reintentando guion base ({intento + 1}/3): {e}")
            time.sleep(2.0)

    if not data or len(data.get("escenas", [])) < 5:
        raise RuntimeError(f"No se pudo generar el guion base: {ultimo_err}")

    escenas = data.get("escenas", [])[:9]
    for esc in escenas:
        if esc.get("sfx") not in sfxs_validos:
            esc["sfx"] = "whoosh"
    data["escenas"] = escenas
    return data


def detectar_conflicto_transform(html):
    """Detecta elementos SVG que combinan atributo transform='...' con transform/animation CSS."""
    estilos = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", html, flags=re.IGNORECASE | re.DOTALL))
    estilos = re.sub(r"/\*.*?\*/", "", estilos, flags=re.DOTALL)

    patron_kf = r"@(?:-webkit-)?keyframes\s+([\w-]+)\s*\{((?:[^{}]|\{[^{}]*\})*)\}"
    keyframes_con_transform = set()
    for nombre, cuerpo in re.findall(patron_kf, estilos, flags=re.IGNORECASE | re.DOTALL):
        if re.search(r"(?<![a-zA-Z-])transform\s*:", cuerpo, flags=re.IGNORECASE):
            keyframes_con_transform.add(nombre)

    estilos_sin_kf = re.sub(patron_kf, "", estilos, flags=re.IGNORECASE | re.DOTALL)
    selectores_con_transform = set()

    for sel_grupo, decls in re.findall(r"([^{}]+)\{([^{}]+)\}", estilos_sin_kf):
        usa_transform_css = bool(re.search(r"(?<![a-zA-Z-])transform\s*:", decls, flags=re.IGNORECASE))
        usa_anim_transform = any(
            re.search(rf"\banimation(?:-name)?\s*:[^;]*\b{re.escape(kf)}\b", decls, flags=re.IGNORECASE)
            for kf in keyframes_con_transform
        )
        if not (usa_transform_css or usa_anim_transform):
            continue
        for sel in sel_grupo.split(","):
            partes = re.split(r"[\s>+~]+", sel.strip())
            if not partes:
                continue
            objetivo = re.sub(r":[a-zA-Z-]+(\([^)]*\))?", "", partes[-1])
            for m in re.findall(r"([#.][\w-]+)", objetivo):
                selectores_con_transform.add(m)

    conflictos = []
    patron_tag = r"<(?:g|path|circle|ellipse|rect|polygon|polyline|line|text|use)\b[^>]*>"
    for tag in re.findall(patron_tag, html, flags=re.IGNORECASE):
        if not re.search(r'(?<![a-zA-Z-])transform\s*=\s*["\']', tag, flags=re.IGNORECASE):
            continue
        style_m = re.search(r'\bstyle\s*=\s*["\']([^"\']*)["\']', tag, flags=re.IGNORECASE)
        if style_m:
            st = style_m.group(1)
            if re.search(r"(?<![a-zA-Z-])transform\s*:", st, flags=re.IGNORECASE):
                conflictos.append(tag[:70])
                continue
            if any(re.search(rf"\banimation(?:-name)?\s*:[^;]*\b{re.escape(kf)}\b", st, flags=re.IGNORECASE) for kf in keyframes_con_transform):
                conflictos.append(tag[:70])
                continue
        id_m = re.search(r'\bid\s*=\s*["\']([\w-]+)["\']', tag, flags=re.IGNORECASE)
        if id_m and f"#{id_m.group(1)}" in selectores_con_transform:
            conflictos.append(f"#{id_m.group(1)}")
            continue
        cls_m = re.search(r'\bclass\s*=\s*["\']([^"\']+)["\']', tag, flags=re.IGNORECASE)
        if cls_m:
            for c in cls_m.group(1).split():
                if f".{c}" in selectores_con_transform:
                    conflictos.append(f".{c}")
                    break
    return conflictos


def generar_html_escena_individual(tema, guia_visual, personaje_guia, esc, idx, total):
    reglas_svg_fijas = (
        "REGLAS DE DISEÑO ESTRICTAS (OBLIGATORIAS):\n"
        "1. Responde ÚNICAMENTE con el fragmento HTML limpio (<style> + <div>/<svg>), "
        "sin <!DOCTYPE>, <html>, <head>, <body>, explicaciones, <script> ni markdown.\n"
        "2. El contenedor raíz y el <svg> principal DEBEN ocupar el 100% del lienzo sin márgenes ni recuadros pequeños: "
        'width="1080" height="1920" viewBox="0 0 1080 1920" '
        'style="position:absolute;top:0;left:0;width:1080px;height:1920px;display:block;". '
        "El fondo ilustrado debe cubrir de y=0 a y=1920 sin franjas planas vacías abajo.\n"
        "3. PROHIBIDO dibujar la etiqueta de etapa, pastillas amarillas, títulos grandes o tarjetas/HUD "
        "en la parte superior (y < 290, especialmente la esquina superior izquierda). "
        "El sistema YA superpone la etiqueta amarilla arriba automáticamente.\n"
        "4. ZONAS SEGURAS OBLIGATORIAS:\n"
        "   - De y=0 a y=290: COMPLETAMENTE LIBRE de texto, tarjetas, personajes, animales o props (solo fondo).\n"
        "   - De y=1480 a y=1920: libre de elementos clave y texto para los subtítulos.\n"
        "   - Todo el contenido principal (protagonista, personajes secundarios, animales, criaturas y tarjetas de apoyo) "
        "debe estar entre x=140..940 y y=340..1380.\n"
        "5. REGLA UNIVERSAL DE CHROMIUM (PROHIBIDO SALTO A 0,0 EN CUALQUIER ELEMENTO):\n"
        "   - Aplica a TODOS los elementos sin excepción: protagonista, personajes secundarios, animales (ej. cerdos), "
        "monstruos, barcos, manos, antorchas, armas, flechas, nubes y tarjetas.\n"
        "   - PROHIBIDO poner una animación CSS (class, id o style) con 'transform' o asignar 'transform:' por CSS "
        'en CUALQUIER etiqueta SVG que YA tenga el atributo transform="...". Chromium borra el transform SVG y '
        "lanza el objeto a la esquina superior izquierda (0,0).\n"
        "   - SIEMPRE separa posición y animación en DOS grupos <g> anidados exactamente así:\n"
        '     <g id="obj-pos" transform="translate(X, Y)">\n'
        '       <g id="obj-anim">\n'
        "         <!-- Geometría dibujada alrededor de (0,0), SIN atributo transform en este grupo interno -->\n"
        "       </g>\n"
        "     </g>\n"
        "   - Aplica @keyframes con transform ÚNICAMENTE al grupo interno (#obj-anim), NUNCA al grupo padre (#obj-pos) "
        "ni a piezas sueltas (cabeza, brazo, pierna, zapato).\n"
        "6. CONSISTENCIA VISUAL, ANATOMÍA Y EMOCIONES:\n"
        "   - Mantén EXACTAMENTE el mismo estilo de rostro, ojos, cabello y colores de ropa de 'Protagonista fijo' en "
        "todos los ángulos (incluido de espalda: NO quites la camisa/túnica ni cambies el color de mangas o capa). "
        "Usa ojos limpios y proporcionados (sin óvalos negros gigantes tipo antifaz ni gafas no solicitadas).\n"
        "   - En personajes secundarios y criaturas: cuida boca, barbilla, ojos y proporciones (nada de barras amarillas "
        "planas en la cara ni círculos sueltos flotando sobre la cabeza). Respeta las cantidades mencionadas en la narración.\n"
        "   - La expresión facial debe encajar con la acción (preocupación o tensión ante peligros, nunca sonrisas alegres "
        "en escenas de amenaza).\n"
        "7. CONTACTO CON EL SUELO, SOMBRAS Y OBJETOS EN MANO:\n"
        "   - Apoya los pies del personaje sobre el suelo, cubierta, roca o cama (no lo dejes flotando en el aire).\n"
        "   - Si sujeta un arma, bastón, estaca, antorcha o arco, la mano debe envolver y tocar físicamente el objeto.\n"
        "   - Sombras de apoyo: usa SOLO una elipse suave translúcida (fill=\"#000000\" opacity=\"0.22\") pegada justo "
        "bajo las suelas si pisa suelo firme. PROHIBIDO dibujar círculos negros opacos que parezcan agujeros o sombras "
        "flotando en el aire/agua.\n"
        "8. ARMAS, PROYECTILES, BRILLOS Y RELLENOS PROHIBIDOS:\n"
        "   - Todo proyectil (flecha, lanza, rayo) debe salir DIRECTAMENTE desde el arma/mano y apuntar hacia el objetivo "
        "(nunca entrar al revés desde el borde opuesto ni atravesar a un aliado).\n"
        "   - PROHIBIDO usar filtros de brillo blanco saturado (feGaussianBlur/drop-shadow blanco fuerte o gradientes blancos "
        "que quemen la ropa o silueta de un personaje); mantén bordes y pliegues nítidos.\n"
        "   - PROHIBIDO usar miras, retículas, dianas, círculos con cruz (+), escudos con cruz (+), trozos de madera flotando "
        "o adornos geométricos sueltos sin función.\n"
        "9. Añade animaciones CSS suaves (@keyframes float, pulse, sway) manteniendo todo dentro de los bordes seguros."
    )

    base_prompt = (
        f"Eres un ilustrador y desarrollador senior de motion graphics en HTML + CSS + SVG.\n"
        f"Diseña el fragmento HTML + <style> + <svg> ÚNICAMENTE para la escena {idx + 1} de {total} "
        f"de un Short viral sobre: '{tema}'.\n\n"
        f"DATOS DE LA ESCENA:\n"
        f"- Narración: {esc.get('texto', '')}\n"
        f"- Acción visual obligatoria: {esc.get('descripcion_visual', '')}\n"
        f"- Protagonista fijo (mantenlo idéntico): {personaje_guia}\n"
        f"- Paleta y estética: {guia_visual}\n\n"
        f"{reglas_svg_fijas}"
    )

    nota_correccion = ""
    ultimo_html = ""
    for intento in range(3):
        try:
            html = llamar_gemini(base_prompt + nota_correccion, schema=None, timeout=90)
            html = html.strip()
            html = re.sub(r"^```(?:html)?\s*", "", html, flags=re.IGNORECASE)
            html = re.sub(r"\s*```$", "", html)
            html = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.IGNORECASE | re.DOTALL).strip()

            if "<svg" in html.lower() or "<div" in html.lower():
                ultimo_html = html
                conflictos = detectar_conflicto_transform(html)
                if not conflictos:
                    return html
                print(f"Conflicto transform SVG/CSS detectado en escena {idx + 1} ({conflictos}); reintentando ({intento + 1}/3)...")
                nota_correccion = (
                    f"\n\nCORRECCIÓN OBLIGATORIA DEL INTENTO ANTERIOR:\n"
                    f"Se detectaron elementos que mezclan atributo SVG transform='...' con transform/animation CSS: "
                    f"{', '.join(conflictos[:5])}. En Chromium eso los manda a la esquina (0,0). "
                    f"Sepáralos en <g transform=\"translate(X, Y)\"><g class=\"anim\">...</g></g>."
                )
        except Exception as e:
            print(f"Reintentando HTML escena {idx + 1} ({intento + 1}/3): {e}")
            time.sleep(2.0)

    if ultimo_html:
        return ultimo_html

    return (
        "<div style='width:1080px;height:1920px;background:linear-gradient(180deg,#0f172a,#1e293b);"
        "display:flex;align-items:center;justify-content:center;color:#fff;font-size:48px;font-weight:800;'>"
        f"{esc.get('etiqueta_tiempo', 'ESCENA')}</div>"
    )


async def sintetizar_tts(texto, salida_mp3):
    communicate = edge_tts.Communicate(texto, "es-ES-AlvaroNeural", rate="+8%")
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
            if t < 0.28:
                env = math.sin(math.pi * (t / 0.28))
                val += rng.uniform(-1.0, 1.0) * env * 1450
            if tipo_sfx == "impact" and t < 0.45:
                env_imp = math.exp(-t * 8.5)
                freq_imp = 96.0 * math.exp(-t * 4.2) + 34.0
                val += math.sin(2 * math.pi * freq_imp * t) * env_imp * 3800
            elif tipo_sfx == "sparkle" and t < 0.45:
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
            val = int(onda * pulso * 700)
            frames.extend(struct.pack("<h", max(-32767, min(32767, val))))
        wf.writeframes(frames)


def obtener_duracion(ruta_audio):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", ruta_audio
    ]
    res = subprocess.check_output(cmd).decode().strip()
    return max(1.2, float(res))


def renderizar_clip_motion(idx, esc, html_escena, trabajo):
    mp3_path = os.path.join(trabajo, f"voz_{idx}.mp3")
    asyncio.run(sintetizar_tts(esc["texto"], mp3_path))
    dur_voz = obtener_duracion(mp3_path)
    dur = dur_voz + 0.28

    sfx_wav = os.path.join(trabajo, f"sfx_{idx}.wav")
    generar_sfx_escena(sfx_wav, dur, tipo_sfx=esc.get("sfx", "whoosh"))

    html_completo = envolver_html_escena(
        html_fragmento=html_escena,
        etiqueta=esc.get("etiqueta_tiempo", ""),
        texto_sub=esc.get("texto", ""),
        dur_voz_seg=dur_voz,
        marca_agua=MARCA_DE_AGUA
    )

    video_mudo = os.path.join(trabajo, f"mudo_{idx}.mp4")
    grabar_escena_html(html_completo, dur, video_mudo, trabajo, idx)

    clip_mp4 = os.path.join(trabajo, f"clip_{idx}.mp4")
    subprocess.run([
        "ffmpeg", "-y",
        "-i", video_mudo,
        "-i", mp3_path,
        "-i", sfx_wav,
        "-filter_complex", "[1:a]apad=pad_dur=0.28[v];[v][2:a]amix=inputs=2:duration=first:dropout_transition=1[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-t", f"{dur:.3f}",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "160k",
        clip_mp4
    ], check=True)
    return clip_mp4


def construir_video_hd(tema):
    trabajo = f"/tmp/short_motion_{int(time.time())}"
    os.makedirs(trabajo, exist_ok=True)
    try:
        print(f"Investigando identidad visual del tema: {tema}...")
        guia_visual = investigar_estetica_tema(tema)
        guion = generar_guion_base(tema, guia_visual)
        escenas = guion["escenas"][:9]
        titulo_tema = guion.get("titulo", tema)
        personaje_guia = guion.get(
            "personaje_guia",
            "Joven estilo vector 2D plano, sin gafas, ojos redondos simples con pupila oscura, cabello castaño corto, piel clara #F2C9A0, camiseta azul #3B82F6 y pantalón oscuro #1E293B"
        )

        clips_escena = []
        total = len(escenas)
        for i in range(total):
            print(f"Diseñando SVG detallado para escena {i + 1}/{total}...")
            html_escena = generar_html_escena_individual(
                tema, guia_visual, personaje_guia, escenas[i], i, total
            )
            print(f"Grabando escena HTML/CSS/SVG {i + 1}/{total}...")
            clip = renderizar_clip_motion(i, escenas[i], html_escena, trabajo)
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

        video_final = f"/tmp/final_motion_1080p_{int(time.time())}.mp4"
        if dur_total > 57.5:
            factor = min(1.25, dur_total / 55.5)
            v_pts = 1.0 / factor
            subprocess.run([
                "ffmpeg", "-y", "-i", video_unido, "-i", amb_wav,
                "-filter_complex",
                f"[0:v]setpts={v_pts:.4f}*PTS[vout];[0:a]atempo={factor:.4f}[va];[va][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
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
    print("Iniciando motor Motion Graphics HTML/CSS/SVG en 2 fases...")
    chat_id = os.environ.get("INPUT_CHAT_ID", "").strip()
    tema_in = os.environ.get("INPUT_TEMA", "").strip()
    subir_yt = os.environ.get("INPUT_SUBIR_YT", "false").strip().lower() == "true"

    tema_final = tema_in if tema_in else generar_tema_viral()

    video_path = None
    try:
        enviar_mensaje(chat_id, f"🎬 Diseñando guion y escenas SVG detalladas para:\n«{tema_final}»...")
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
