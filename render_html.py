import os
import re
import subprocess
from playwright.sync_api import sync_playwright


def limpiar_html(html_crudo):
    if not html_crudo:
        return ""
    h = html_crudo.strip()
    h = re.sub(r"^```(?:html)?\s*", "", h, flags=re.IGNORECASE)
    h = re.sub(r"\s*```$", "", h)
    return h.strip()


def envolver_html_escena(html_fragmento, etiqueta, texto_sub, duracion_seg, marca_agua=""):
    """Envuelve el diseño HTML/CSS/SVG inventado por Gemini en un lienzo 1080x1920
    con subtítulos sincronizados por tiempo y etiqueta superior."""
    palabras = [p for p in texto_sub.split() if p.strip()]
    num_palabras = max(1, len(palabras))
    ms_por_palabra = int((duracion_seg * 1000) / num_palabras)

    palabras_js = "[" + ", ".join(
        '"' + p.replace("\\", "\\\\").replace('"', '\\"') + '"' for p in palabras
    ) + "]"

    etiqueta_html = ""
    if etiqueta and etiqueta.strip():
        etiqueta_html = f'<div class="etiqueta-etapa">{etiqueta.strip().upper()}</div>'

    wm_html = ""
    if marca_agua and marca_agua.strip():
        wm_html = f'<div class="marca-agua">{marca_agua.strip()}</div>'

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<style>
  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}
  html, body {{
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    background: #0b0f19;
    font-family: 'Segoe UI', Roboto, 'Liberation Sans', 'DejaVu Sans', sans-serif;
    position: relative;
  }}
  .escena-raiz {{
    position: absolute;
    inset: 0;
    width: 1080px;
    height: 1920px;
    overflow: hidden;
  }}
  .marca-agua {{
    position: fixed;
    top: 72px;
    left: 0;
    width: 100%;
    text-align: center;
    font-size: 30px;
    font-weight: 800;
    color: rgba(240, 245, 255, 0.72);
    text-shadow: 0 3px 10px rgba(0, 0, 0, 0.7);
    z-index: 90;
    letter-spacing: 1px;
  }}
  .etiqueta-etapa {{
    position: fixed;
    top: 145px;
    left: 50%;
    transform: translateX(-50%);
    background: #ffcc00;
    color: #0f1219;
    font-size: 40px;
    font-weight: 900;
    padding: 14px 36px;
    border-radius: 18px;
    border: 5px solid #0f1219;
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.45);
    z-index: 95;
    white-space: nowrap;
    animation: popIn 0.45s cubic-bezier(0.22, 1, 0.36, 1) forwards;
  }}
  .subtitulo-box {{
    position: fixed;
    bottom: 240px;
    left: 50%;
    transform: translateX(-50%);
    width: 960px;
    text-align: center;
    z-index: 100;
  }}
  .subtitulo-palabra {{
    display: inline-block;
    font-size: 86px;
    font-weight: 900;
    color: #ffffff;
    text-transform: none;
    -webkit-text-stroke: 6px #080a0e;
    paint-order: stroke fill;
    text-shadow: 0 10px 28px rgba(0, 0, 0, 0.85);
    transition: transform 0.08s ease;
  }}
  .subtitulo-palabra.clave {{
    color: #ffd22a;
  }}
  @keyframes popIn {{
    0% {{ transform: translateX(-50%) scale(0.7); opacity: 0; }}
    100% {{ transform: translateX(-50%) scale(1); opacity: 1; }}
  }}
</style>
</head>
<body>
  <div class="escena-raiz">
    {limpiar_html(html_fragmento)}
  </div>
  {wm_html}
  {etiqueta_html}
  <div class="subtitulo-box">
    <span id="sub-word" class="subtitulo-palabra"></span>
  </div>
  <script>
    const palabras = {palabras_js};
    const msPorPalabra = Math.max(120, {ms_por_palabra});
    const el = document.getElementById("sub-word");
    let idx = 0;

    function mostrar(i) {{
      if (!palabras.length) return;
      const p = palabras[Math.min(i, palabras.length - 1)];
      const limpia = p.replace(/[^\\wáéíóúÁÉÍÓÚñÑ]/g, "");
      const esClave = limpia.length >= 6 || i === palabras.length - 1;
      el.textContent = p;
      el.className = esClave ? "subtitulo-palabra clave" : "subtitulo-palabra";
    }}

    mostrar(0);
    const timer = setInterval(() => {{
      idx++;
      if (idx >= palabras.length) {{
        clearInterval(timer);
        return;
      }}
      mostrar(idx);
    }}, msPorPalabra);
  </script>
</body>
</html>"""


def grabar_escena_html(html_completo, duracion_seg, ruta_mp4_salida, trabajo_dir, idx):
    """Renderiza el HTML en Chromium 1080x1920 y lo convierte a MP4 H.264 30fps."""
    html_path = os.path.join(trabajo_dir, f"escena_{idx}.html")
    video_dir = os.path.join(trabajo_dir, f"rec_{idx}")
    os.makedirs(video_dir, exist_ok=True)

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_completo)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        context = browser.new_context(
            viewport={"width": 1080, "height": 1920},
            record_video_dir=video_dir,
            record_video_size={"width": 1080, "height": 1920}
        )
        page = context.new_page()
        page.goto(f"file://{html_path}", wait_until="load")
        page.wait_for_timeout(int(duracion_seg * 1000))
        video_obj = page.video
        context.close()
        browser.close()
        webm_path = video_obj.path()

    subprocess.run([
        "ffmpeg", "-y",
        "-i", webm_path,
        "-t", f"{duracion_seg:.3f}",
        "-r", "30",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-an",
        ruta_mp4_salida
    ], check=True)
    return ruta_mp4_salida
