import html
import json
import sys
from pathlib import Path
from urllib.parse import quote


# ============================================================
# PROMPT / SKILL INTEGRADO (úsalos directo desde tu generar_short.py)
# ============================================================
SKILL_SYSTEM_PROMPT = """
Eres un director de arte para videos verticales 9:16 (1080x1920) de estilo vector limpio, alto contraste e interfaz moderna tipo HUD de videojuego/tech.

REGLAS ESTRICTAS:
1. Devuelve ÚNICAMENTE un JSON válido. Sin texto antes ni después, sin bloques ```json.
2. NUNCA inventes código HTML, CSS, coordenadas ni SVG a mano.
3. Para cada visual usa nombres de íconos reales de Iconify (colecciones: "mdi", "lucide", "ph", "tabler", "fa6-solid").
   Ejemplos válidos: "mdi:rocket-launch", "mdi:trophy", "mdi:server", "mdi:sword-cross", "mdi:cash-multiple", "mdi:controller", "lucide:flame", "lucide:shield", "lucide:skull", "lucide:zap", "ph:crown-bold".
4. Usa frases cortas y directas en los HUD (máximo 3-4 palabras por etiqueta).
5. Varía las plantillas entre escenas consecutivas para que el video se sienta dinámico.
6. En "subtitulo", escribe la frase normal con espacios reales entre palabras.

PLANTILLAS PERMITIDAS (campo "tipo"):
- "hero": Ícono gigante centrado + subtítulo corto + etiqueta opcional.
  Campos: "icono", "titulo_central", "etiqueta" (opcional).
- "toggles": Lista de 2 a 4 interruptores ON/OFF.
  Campos: "items": [{"texto": "...", "activo": true/false, "icono": "..."}].
- "bars": De 2 a 4 barras de progreso o estadísticas.
  Campos: "items": [{"texto": "...", "valor": 0-100, "etiqueta": "85%"}].
- "counter": Número o dato gigante centrado + ícono arriba + descripción corta abajo.
  Campos: "icono", "numero", "etiqueta".
- "vs": Dos tarjetas enfrentadas (antes/después, A vs B).
  Campos: "izq": {"icono": "...", "titulo": "...", "dato": "..."}, "der": {"icono": "...", "titulo": "...", "dato": "..."}.
- "timeline": 3 o 4 hitos cortos en vertical.
  Campos: "items": [{"paso": "2015", "texto": "...", "icono": "..."}].

FORMATO EXACTO DE SALIDA:
{
  "titulo_video": "Título corto",
  "paleta": {
    "fondo_1": "#0f172a",
    "fondo_2": "#1e293b",
    "acento": "#38bdf8",
    "acento_2": "#f43f5e",
    "texto": "#f8fafc",
    "tarjeta": "rgba(15, 23, 42, 0.85)"
  },
  "escenas": [
    {
      "badge": "01 • GANCHO",
      "tipo": "hero",
      "icono": "mdi:rocket-launch",
      "titulo_central": "DE CASI QUEBRAR",
      "etiqueta": "HISTORIA REAL",
      "subtitulo": "En 2015 casi se van a la bancarrota total.",
      "duracion": 3.5
    }
  ]
}
"""


# ============================================================
# RENDERIZADOR HTML 1080x1920 (ZONA SEGURA + SUBTÍTULOS ARREGLADOS)
# ============================================================
def _iconify_img(icon_name: str, color: str = "#ffffff", size: int = 180) -> str:
    if not icon_name or ":" not in icon_name:
        icon_name = "mdi:star-four-points"
    prefix, name = icon_name.split(":", 1)
    color_q = quote(color.lstrip("#"))
    url = f"[https://api.iconify.design/](https://api.iconify.design/){prefix}/{name}.svg?color=%23{color_q}&height={size}"
    return (
        f'<img class="icon-svg" src="{html.escape(url)}" '
        f'width="{size}" height="{size}" alt="" '
        f'onerror="this.style.display=\'none\'" />'
    )


def _render_subtitulo(texto: str, palabra_activa: int = -1) -> str:
    palabras = [p for p in texto.strip().split() if p]
    spans = []
    for i, palabra in enumerate(palabras):
        clase = "sub-word active" if i == palabra_activa else "sub-word"
        spans.append(f'<span class="{clase}">{html.escape(palabra)}</span>')
    return " ".join(spans)


def _render_escena_body(escena: dict, paleta: dict) -> str:
    tipo = escena.get("tipo", "hero")
    acento = paleta.get("acento", "#38bdf8")
    acento_2 = paleta.get("acento_2", "#f43f5e")

    if tipo == "hero":
        icono = _iconify_img(escena.get("icono", "mdi:rocket-launch"), acento, 280)
        titulo = html.escape(escena.get("titulo_central", ""))
        etiqueta = html.escape(escena.get("etiqueta", ""))
        etiqueta_html = f'<div class="hero-tag">{etiqueta}</div>' if etiqueta else ""
        return f"""
        <div class="tpl-hero">
          <div class="hero-glow"></div>
          <div class="hero-icon-wrap">{icono}</div>
          <div class="hero-title">{titulo}</div>
          {etiqueta_html}
        </div>
        """

    if tipo == "toggles":
        filas = []
        for item in escena.get("items", [])[:4]:
            activo = bool(item.get("activo", False))
            estado_cls = "on" if activo else "off"
            estado_txt = "ON" if activo else "OFF"
            ico = _iconify_img(item.get("icono", "mdi:check-circle"), acento if activo else "#94a3b8", 54)
            txt = html.escape(item.get("texto", ""))
            filas.append(f"""
            <div class="toggle-card {estado_cls}">
              <div class="toggle-left">
                {ico}
                <span class="toggle-label">{txt}</span>
              </div>
              <div class="toggle-switch">
                <div class="toggle-knob"></div>
                <span class="toggle-state">{estado_txt}</span>
              </div>
            </div>
            """)
        return f'<div class="tpl-toggles">{"".join(filas)}</div>'

    if tipo == "bars":
        barras = []
        for item in escena.get("items", [])[:4]:
            val = max(0, min(100, int(item.get("valor", 50))))
            etq = html.escape(item.get("etiqueta", f"{val}%"))
            txt = html.escape(item.get("texto", ""))
            barras.append(f"""
            <div class="bar-card">
              <div class="bar-head">
                <span class="bar-label">{txt}</span>
                <span class="bar-val">{etq}</span>
              </div>
              <div class="bar-track">
                <div class="bar-fill" style="width: {val}%"></div>
              </div>
            </div>
            """)
        return f'<div class="tpl-bars">{"".join(barras)}</div>'

    if tipo == "counter":
        ico = _iconify_img(escena.get("icono", "mdi:trending-up"), acento, 160)
        num = html.escape(str(escena.get("numero", "0")))
        etq = html.escape(escena.get("etiqueta", ""))
        return f"""
        <div class="tpl-counter">
          <div class="counter-icon">{ico}</div>
          <div class="counter-num">{num}</div>
          <div class="counter-label">{etq}</div>
        </div>
        """

    if tipo == "vs":
        izq = escena.get("izq", {})
        der = escena.get("der", {})
        ico_izq = _iconify_img(izq.get("icono", "mdi:account"), acento, 120)
        ico_der = _iconify_img(der.get("icono", "mdi:account-outline"), acento_2, 120)
        return f"""
        <div class="tpl-vs">
          <div class="vs-card vs-left">
            {ico_izq}
            <div class="vs-title">{html.escape(izq.get("titulo", "A"))}</div>
            <div class="vs-data">{html.escape(izq.get("dato", ""))}</div>
          </div>
          <div class="vs-badge">VS</div>
          <div class="vs-card vs-right">
            {ico_der}
            <div class="vs-title">{html.escape(der.get("titulo", "B"))}</div>
            <div class="vs-data">{html.escape(der.get("dato", ""))}</div>
          </div>
        </div>
        """

    if tipo == "timeline":
        pasos = []
        for item in escena.get("items", [])[:4]:
            ico = _iconify_img(item.get("icono", "mdi:circle"), acento, 44)
            paso = html.escape(str(item.get("paso", "")))
            txt = html.escape(item.get("texto", ""))
            pasos.append(f"""
            <div class="tl-row">
              <div class="tl-dot">{ico}</div>
              <div class="tl-content">
                <div class="tl-step">{paso}</div>
                <div class="tl-text">{txt}</div>
              </div>
            </div>
            """)
        return f'<div class="tpl-timeline">{"".join(pasos)}</div>'

    return _render_escena_body({**escena, "tipo": "hero"}, paleta)


def generar_html_escena(escena: dict, paleta: dict, palabra_activa: int = -1) -> str:
    f1 = paleta.get("fondo_1", "#0f172a")
    f2 = paleta.get("fondo_2", "#1e293b")
    acento = paleta.get("acento", "#38bdf8")
    acento_2 = paleta.get("acento_2", "#f43f5e")
    texto = paleta.get("texto", "#f8fafc")
    tarjeta = paleta.get("tarjeta", "rgba(15, 23, 42, 0.85)")

    badge = html.escape(escena.get("badge", ""))
    badge_html = f'<div class="hud-badge">{badge}</div>' if badge else ""
    body_html = _render_escena_body(escena, paleta)
    sub_html = _render_subtitulo(escena.get("subtitulo", ""), palabra_activa)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1080, initial-scale=1.0" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
    background: radial-gradient(circle at 50% 30%, {f2} 0%, {f1} 75%);
    color: {texto};
  }}
  .bg-grid {{
    position: absolute;
    inset: 0;
    background-image:
      linear-gradient(rgba(255,255,255,0.04) 2px, transparent 2px),
      linear-gradient(90deg, rgba(255,255,255,0.04) 2px, transparent 2px);
    background-size: 72px 72px;
    pointer-events: none;
  }}
  .top-hud {{
    position: absolute;
    top: 84px;
    left: 60px;
    right: 60px;
    display: flex;
    justify-content: center;
    align-items: center;
    z-index: 20;
  }}
  .hud-badge {{
    padding: 18px 38px;
    border-radius: 999px;
    background: {tarjeta};
    border: 4px solid {acento};
    box-shadow: 0 10px 0 rgba(0,0,0,0.35);
    font-size: 36px;
    font-weight: 900;
    letter-spacing: 2px;
    text-transform: uppercase;
    color: {texto};
  }}
  .safe-stage {{
    position: absolute;
    top: 210px;
    bottom: 370px;
    left: 68px;
    right: 68px;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    z-index: 10;
  }}
  .icon-svg {{ display: block; object-fit: contain; }}
  .tpl-hero {{
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 36px;
    text-align: center;
    width: 100%;
  }}
  .hero-glow {{
    position: absolute;
    width: 520px;
    height: 520px;
    border-radius: 50%;
    background: {acento};
    opacity: 0.16;
    filter: blur(70px);
    z-index: -1;
  }}
  .hero-icon-wrap {{
    width: 390px;
    height: 390px;
    border-radius: 64px;
    background: {tarjeta};
    border: 6px solid {acento};
    box-shadow: 0 18px 0 rgba(0,0,0,0.35);
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .hero-title {{
    font-size: 86px;
    font-weight: 900;
    line-height: 1.04;
    text-transform: uppercase;
    text-shadow: 0 8px 0 rgba(0,0,0,0.45);
    max-width: 900px;
  }}
  .hero-tag {{
    padding: 16px 34px;
    border-radius: 18px;
    background: {acento_2};
    color: #ffffff;
    font-size: 34px;
    font-weight: 900;
    letter-spacing: 2px;
    text-transform: uppercase;
    box-shadow: 0 8px 0 rgba(0,0,0,0.35);
  }}
  .tpl-toggles {{
    width: 100%;
    display: flex;
    flex-direction: column;
    gap: 32px;
  }}
  .toggle-card {{
    background: {tarjeta};
    border: 5px solid rgba(255,255,255,0.16);
    border-radius: 34px;
    padding: 34px 40px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 24px;
    box-shadow: 0 12px 0 rgba(0,0,0,0.35);
  }}
  .toggle-card.on {{ border-color: {acento}; }}
  .toggle-card.off {{ opacity: 0.72; border-color: {acento_2}; }}
  .toggle-left {{
    display: flex;
    align-items: center;
    gap: 26px;
    min-width: 0;
  }}
  .toggle-label {{
    font-size: 44px;
    font-weight: 900;
    text-transform: uppercase;
  }}
  .toggle-switch {{
    flex-shrink: 0;
    padding: 16px 30px;
    border-radius: 999px;
    font-size: 32px;
    font-weight: 900;
    letter-spacing: 1px;
    display: flex;
    align-items: center;
    gap: 14px;
  }}
  .toggle-card.on .toggle-switch {{ background: {acento}; color: #0b1120; }}
  .toggle-card.off .toggle-switch {{ background: {acento_2}; color: #ffffff; }}
  .toggle-knob {{
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: currentColor;
  }}
  .tpl-bars {{
    width: 100%;
    display: flex;
    flex-direction: column;
    gap: 36px;
  }}
  .bar-card {{
    background: {tarjeta};
    border: 5px solid rgba(255,255,255,0.15);
    border-radius: 30px;
    padding: 34px 40px;
    box-shadow: 0 12px 0 rgba(0,0,0,0.35);
  }}
  .bar-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin-bottom: 22px;
    gap: 20px;
  }}
  .bar-label {{
    font-size: 40px;
    font-weight: 900;
    text-transform: uppercase;
  }}
  .bar-val {{
    font-size: 48px;
    font-weight: 900;
    color: {acento};
  }}
  .bar-track {{
    width: 100%;
    height: 44px;
    border-radius: 999px;
    background: rgba(255,255,255,0.1);
    overflow: hidden;
    border: 3px solid rgba(255,255,255,0.15);
  }}
  .bar-fill {{
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, {acento} 0%, {acento_2} 100%);
  }}
  .tpl-counter {{
    width: 100%;
    background: {tarjeta};
    border: 6px solid {acento};
    border-radius: 48px;
    padding: 76px 50px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 28px;
    text-align: center;
    box-shadow: 0 20px 0 rgba(0,0,0,0.4);
  }}
  .counter-num {{
    font-size: 132px;
    font-weight: 900;
    line-height: 1;
    color: {acento};
    text-shadow: 0 10px 0 rgba(0,0,0,0.4);
  }}
  .counter-label {{
    font-size: 48px;
    font-weight: 900;
    text-transform: uppercase;
    letter-spacing: 2px;
    max-width: 780px;
  }}
  .tpl-vs {{
    width: 100%;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 24px;
  }}
  .vs-card {{
    flex: 1;
    min-height: 540px;
    background: {tarjeta};
    border-radius: 40px;
    padding: 48px 28px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 26px;
    text-align: center;
    box-shadow: 0 16px 0 rgba(0,0,0,0.35);
  }}
  .vs-left {{ border: 6px solid {acento}; }}
  .vs-right {{ border: 6px solid {acento_2}; }}
  .vs-title {{ font-size: 42px; font-weight: 900; text-transform: uppercase; }}
  .vs-data {{ font-size: 36px; font-weight: 700; opacity: 0.9; }}
  .vs-badge {{
    flex-shrink: 0;
    width: 104px;
    height: 104px;
    border-radius: 50%;
    background: #ffffff;
    color: #0b1120;
    font-size: 44px;
    font-weight: 900;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 10px 0 rgba(0,0,0,0.4);
  }}
  .tpl-timeline {{
    width: 100%;
    display: flex;
    flex-direction: column;
    gap: 30px;
  }}
  .tl-row {{
    display: flex;
    align-items: center;
    gap: 28px;
    background: {tarjeta};
    border-left: 12px solid {acento};
    border-radius: 26px;
    padding: 28px 34px;
    box-shadow: 0 10px 0 rgba(0,0,0,0.35);
  }}
  .tl-dot {{
    width: 84px;
    height: 84px;
    flex-shrink: 0;
    border-radius: 22px;
    background: rgba(255,255,255,0.08);
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .tl-step {{
    font-size: 32px;
    font-weight: 900;
    color: {acento};
    text-transform: uppercase;
  }}
  .tl-text {{
    font-size: 40px;
    font-weight: 800;
    line-height: 1.15;
  }}
  .subtitle-zone {{
    position: absolute;
    bottom: 120px;
    left: 60px;
    right: 60px;
    text-align: center;
    z-index: 30;
    line-height: 1.35;
  }}
  .sub-word {{
    display: inline-block;
    margin: 0 8px 6px 8px;
    font-size: 56px;
    font-weight: 900;
    text-transform: uppercase;
    color: #ffffff;
    -webkit-text-stroke: 3px #000000;
    paint-order: stroke fill;
    text-shadow: 0 6px 0 rgba(0,0,0,0.85);
    word-spacing: normal;
  }}
  .sub-word.active {{
    color: {acento};
    transform: scale(1.06);
  }}
</style>
</head>
<body>
  <div class="bg-grid"></div>
  <div class="top-hud">{badge_html}</div>
  <div class="safe-stage">{body_html}</div>
  <div class="subtitle-zone">{sub_html}</div>
</body>
</html>"""


def exportar_preview_html(data: dict, salida: str = "preview_escenas.html") -> str:
    paleta = data.get("paleta", {})
    tarjetas = []
    for i, escena in enumerate(data.get("escenas", [])):
        iframe_html = html.escape(generar_html_escena(escena, paleta, palabra_activa=2))
        tarjetas.append(
            f'<div style="display:flex;flex-direction:column;gap:8px;align-items:center;">'
            f'<span style="color:#fff;font-family:sans-serif;font-weight:bold;">Escena {i+1} ({escena.get("tipo")})</span>'
            f'<div style="width:270px;height:480px;overflow:hidden;border:2px solid #334155;border-radius:12px;">'
            f'<iframe srcdoc="{iframe_html}" style="width:1080px;height:1920px;border:0;transform:scale(0.25);transform-origin:0 0;"></iframe>'
            f'</div></div>'
        )
    doc = (
        '<!DOCTYPE html><html><body style="background:#020617;padding:30px;'
        'display:flex;flex-wrap:wrap;gap:24px;justify-content:center;">'
        + "".join(tarjetas)
        + "</body></html>"
    )
    Path(salida).write_text(doc, encoding="utf-8")
    return salida


if __name__ == "__main__":
    ejemplo = {
        "titulo_video": "Rocket League",
        "paleta": {
            "fondo_1": "#0b1930",
            "fondo_2": "#1d3b66",
            "acento": "#38bdf8",
            "acento_2": "#f97316",
            "texto": "#f8fafc",
            "tarjeta": "rgba(11, 25, 48, 0.9)",
        },
        "escenas": [
            {
                "badge": "01 • MECÁNICAS",
                "tipo": "toggles",
                "items": [
                    {"texto": "Vuelo aéreo", "activo": True, "icono": "mdi:rocket-launch"},
                    {"texto": "Armas extras", "activo": False, "icono": "mdi:pistol"},
                    {"texto": "Balón flotando", "activo": True, "icono": "mdi:soccer"},
                ],
                "subtitulo": "Al principio nadie creía que esta idea funcionaría.",
            },
            {
                "badge": "02 • DESPEGUE",
                "tipo": "bars",
                "items": [
                    {"texto": "Descargas globales", "valor": 95, "etiqueta": "95%"},
                    {"texto": "Servidores vivos", "valor": 28, "etiqueta": "28%"},
                ],
                "subtitulo": "En 2015 regalaron el juego y colapsaron los servidores.",
            },
            {
                "badge": "03 • RÉCORD",
                "tipo": "counter",
                "icono": "mdi:trophy",
                "numero": "21M",
                "etiqueta": "DE JUGADORES",
                "subtitulo": "Pasaron de la bancarrota a veintiún millones de personas.",
            },
        ],
    }
    if "--solo-html" in sys.argv:
        ruta = exportar_preview_html(ejemplo)
        print(f"Vista previa generada: {ruta}")
