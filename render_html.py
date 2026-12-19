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


def envolver_html_escena(html_fragmento, etiqueta, texto_sub, dur_voz_seg, marca_agua=""):
    """Envuelve la escena HTML/SVG en 1080x1920 con subtítulos sincronizados
    con la duración real de la voz usando requestAnimationFrame (sin tirones)."""
    palabras = [p for p in texto_sub.split() if p.strip()]
    pesos = [max(2, len(re.sub(r"[^\w]", "", p))) for p in palabras]
    total_peso = max(1, sum(pesos))
    dur_ms = max(400.0, dur_voz_seg * 1000.0)

    tiempos = []
    acum = 0.0
    for p, w in zip(palabras, pesos):
        tiempos.append({"p": p, "t": int(acum)})
        acum += (w / total_peso) * dur_ms

    tiempos_js = "[" + ", ".join(
        '{p: "' + item["p"].replace("\\", "\\\\").replace('"', '\\"') + f'", t: {item["t"]}}}'
        for item in tiempos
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
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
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
    animation: popIn 0.4s cubic-bezier(0.22, 1, 0.36, 1) forwards;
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
    -webkit-text-stroke: 6px #080a0e;
    paint-order: stroke fill;
    text-shadow: 0 10px 28px rgba(0, 0, 0, 0.85);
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
    const timeline = {tiempos_js};
    const el = document.getElementById("sub-word");
    let inicio = null;
    let ultimoIdx = -1;

    function tick(ahora) {{
      if (inicio === null) inicio = ahora;
      const elapsed = ahora - inicio;
      let idx = 0;
      for (let i = 0; i < timeline.length; i++) {{
        if (elapsed >= timeline[i].t) idx = i;
        else break;
      }}
      if (idx !== ultimoIdx && timeline[idx]) {{
        ultimoIdx = idx;
        const p = timeline[idx].p;
        const limpia = p.replace(/[^\\wáéíóúÁÉÍÓÚñÑ]/g, "");
        const esClave = limpia.length >= 6 || idx === timeline.length - 1;
        el.textContent = p;
        el.className = esClave ? "subtitulo-palabra clave" : "subtitulo-palabra";
      }}
      requestAnimationFrame(tick);
    }}
    requestAnimationFrame(tick);
  </script>
</body>
</html>"""


def grabar_escena_html(html_completo, duracion_seg, ruta_mp4_salida, trabajo_dir, idx):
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
