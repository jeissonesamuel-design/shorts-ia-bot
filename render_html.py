"""
render_html.py
Motor determinista HTML/CSS/SVG + Playwright para Shorts 9:16 (1080x1920).
Correcciones v3:
- Capa SVG fisicamente encerrada en la franja central segura (imposible tapar HUD o subtitulos).
- Subtitulos con Flexbox + gap real (nunca se pegan palabras al escalar la activa).
- Asset reutilizable del protagonista inyectado en <defs> (<use href="#protagonista-base">).
- HUD estricto (1 capsula + maximo 1 widget; barras con unidad opcional y chips neutrales).
- Particulas deterministas por bioma y contraste oscuro fijo inferior.
"""

from __future__ import annotations

import html
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

WIDTH = 1080
HEIGHT = 1920

SVG_VIEWBOX_DEFAULT = "0 0 1000 880"

BIOMAS_VALIDOS = {
    "mar",
    "tormenta",
    "magia",
    "hades",
    "triunfo",
    "traicion",
    "ciudad_antigua",
    "potrero",
    "estadio",
}

BIOMA_FONDOS = {
    "mar": "radial-gradient(circle at 50% 38%, #0ea5e9 0%, #0369a1 52%, #082f49 100%)",
    "tormenta": "radial-gradient(circle at 50% 30%, #334155 0%, #0f172a 60%, #020617 100%)",
    "magia": "radial-gradient(circle at 50% 40%, #9333ea 0%, #581c87 55%, #1e1b4b 100%)",
    "hades": "radial-gradient(circle at 50% 35%, #312e81 0%, #0f172a 55%, #020617 100%)",
    "triunfo": "radial-gradient(circle at 50% 40%, #f59e0b 0%, #b45309 55%, #451a03 100%)",
    "traicion": "radial-gradient(circle at 50% 40%, #dc2626 0%, #7f1d1d 58%, #1f0a0a 100%)",
    "ciudad_antigua": "radial-gradient(circle at 50% 40%, #f97316 0%, #9a3412 58%, #29130a 100%)",
    "potrero": "radial-gradient(circle at 50% 35%, #38bdf8 0%, #0284c7 45%, #14532d 100%)",
    "estadio": "radial-gradient(circle at 50% 35%, #1d4ed8 0%, #1e3a8a 52%, #0b1120 100%)",
}

BIOMA_PARTICULAS = {
    "mar": ("pt-bubble", 14),
    "tormenta": ("pt-rain", 26),
    "magia": ("pt-magic", 16),
    "hades": ("pt-ember", 18),
    "triunfo": ("pt-spark", 14),
    "traicion": ("pt-ember", 10),
    "ciudad_antigua": ("pt-spark", 8),
    "potrero": ("pt-spark", 8),
    "estadio": ("pt-spark", 10),
}

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1080px;
  height: 1920px;
  overflow: hidden;
  font-family: 'Montserrat', 'DejaVu Sans', 'Liberation Sans', Arial, sans-serif;
  background: #0f172a;
}

.stage {
  position: relative;
  width: 1080px;
  height: 1920px;
  overflow: hidden;
}

/* ZONA CENTRAL BLINDADA: fisicamente imposible tapar HUD (0-22.5%) o subtitulos (68.5-100%) */
.scene-svg-layer {
  position: absolute;
  top: 22.5%;
  bottom: 31.5%;
  left: 4%;
  right: 4%;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  z-index: 10;
}
.scene-svg-zoom {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  transform-origin: 50% 50%;
  will-change: transform;
}
.scene-svg-zoom svg {
  display: block;
  width: 100%;
  height: 100%;
  max-width: 100%;
  max-height: 100%;
  background: transparent !important;
  overflow: visible;
}

/* Gradiente inferior fijo para contraste estable en todos los biomas */
.bottom-scrim {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 36%;
  background: linear-gradient(
    to top,
    rgba(9, 13, 24, 0.90) 0%,
    rgba(9, 13, 24, 0.50) 58%,
    rgba(9, 13, 24, 0.0) 100%
  );
  z-index: 20;
  pointer-events: none;
}

.particles-layer {
  position: absolute;
  inset: 0;
  z-index: 15;
  pointer-events: none;
  overflow: hidden;
}
.pt {
  position: absolute;
  will-change: transform, opacity;
}
.pt-bubble {
  border-radius: 999px;
  border: 3px solid rgba(255, 255, 255, 0.45);
  background: rgba(186, 230, 253, 0.16);
}
.pt-ember {
  border-radius: 999px;
  background: radial-gradient(circle, #fde047 0%, #f97316 55%, rgba(239, 68, 68, 0) 100%);
}
.pt-rain {
  width: 3px;
  height: 40px;
  border-radius: 2px;
  background: rgba(226, 232, 240, 0.52);
  transform: rotate(12deg);
}
.pt-spark {
  background: #fde047;
  clip-path: polygon(50% 0%, 62% 38%, 100% 50%, 62% 62%, 50% 100%, 38% 62%, 0% 50%, 38% 38%);
}
.pt-magic {
  background: #e879f9;
  clip-path: polygon(50% 0%, 62% 38%, 100% 50%, 62% 62%, 50% 100%, 38% 62%, 0% 50%, 38% 38%);
}

/* HUD superior: exactamente una capsula + maximo un widget */
.hud-top {
  position: absolute;
  top: 7.5%;
  left: 6%;
  right: 12%;
  max-height: 14.2%;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  z-index: 40;
  pointer-events: none;
}
.hud-title {
  background: #0f172a;
  color: #ffffff;
  border: 5px solid #ffffff;
  border-radius: 999px;
  padding: 13px 40px;
  font-size: 44px;
  font-weight: 900;
  letter-spacing: 1px;
  text-transform: uppercase;
  text-align: center;
  box-shadow: 0 10px 0 rgba(0, 0, 0, 0.28);
}

.hud-alert {
  display: inline-flex;
  align-items: center;
  gap: 14px;
  padding: 11px 28px;
  border-radius: 16px;
  font-size: 32px;
  font-weight: 900;
  color: #ffffff;
  border: 4px solid #ffffff;
  text-transform: uppercase;
  box-shadow: 0 8px 0 rgba(0, 0, 0, 0.28);
}
.hud-alert.danger { background: #dc2626; }
.hud-alert.success { background: #16a34a; }
.hud-alert.info { background: #2563eb; }
.alert-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.22);
}

.hud-toggle {
  display: inline-flex;
  align-items: center;
  gap: 18px;
  background: rgba(15, 23, 42, 0.92);
  border: 4px solid #ffffff;
  border-radius: 999px;
  padding: 9px 26px 9px 13px;
  color: #ffffff;
  font-size: 31px;
  font-weight: 900;
  text-transform: uppercase;
  box-shadow: 0 8px 0 rgba(0, 0, 0, 0.28);
}
.toggle-track {
  width: 92px;
  height: 46px;
  border-radius: 999px;
  padding: 5px;
  display: flex;
  align-items: center;
}
.toggle-track.on { background: #22c55e; justify-content: flex-end; }
.toggle-track.off { background: #ef4444; justify-content: flex-start; }
.toggle-knob {
  width: 36px;
  height: 36px;
  border-radius: 999px;
  background: #ffffff;
}

.hud-progress {
  width: 680px;
  max-width: 100%;
  background: #0f172a;
  border: 5px solid #ffffff;
  border-radius: 22px;
  padding: 13px 20px;
  color: #ffffff;
  box-shadow: 0 10px 0 rgba(0, 0, 0, 0.28);
}
.progress-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  font-size: 29px;
  font-weight: 900;
  text-transform: uppercase;
  margin-bottom: 9px;
}
.progress-track {
  width: 100%;
  height: 32px;
  background: rgba(255, 255, 255, 0.16);
  border-radius: 999px;
  overflow: hidden;
}
.progress-fill {
  height: 100%;
  width: 0%;
  border-radius: 999px;
  background: #22c55e;
}

.hud-chips {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 12px;
  max-width: 860px;
}
.chip {
  background: #0f172a;
  color: #ffffff;
  border: 4px solid #ef4444;
  border-radius: 16px;
  padding: 9px 20px;
  font-size: 28px;
  font-weight: 900;
  opacity: 0;
  transform: scale(0.75);
  box-shadow: 0 6px 0 rgba(0, 0, 0, 0.25);
}
.chip.ok { border-color: #22c55e; }
.chip.neutral { border-color: #38bdf8; }

/* Subtitulos en zona segura (TikTok / Reels / Shorts) con gap real sin palabras pegadas */
.subtitle-wrap {
  position: absolute;
  bottom: 21.5%;
  left: 5%;
  right: 14%;
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 50;
  pointer-events: none;
}
.subtitle-pill {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  align-items: center;
  gap: 6px 26px;
  background: rgba(15, 20, 36, 0.90);
  border: 3px solid rgba(255, 255, 255, 0.18);
  border-radius: 22px;
  padding: 16px 34px;
  text-align: center;
  max-width: 100%;
  line-height: 1.16;
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.38);
  opacity: 0;
}
.sub-word {
  display: inline-block;
  margin: 0;
  white-space: nowrap;
  font-size: 50px;
  font-weight: 900;
  color: #ffffff;
  text-transform: uppercase;
  text-shadow: 0 4px 0 rgba(0, 0, 0, 0.78);
  transform-origin: center center;
}
.sub-word.active {
  color: #ffd60a;
  transform: scale(1.04);
}
"""

FRAME_CONTROLLER_JS = """
window._escapeHtml = function(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
};

window.setSceneState = function(tRel, dur) {
  const safeDur = Math.max(0.2, Number(dur) || 1);

  // 1) Sincronizar animaciones CSS/WAAPI internas del SVG con el reloj del frame
  if (document.getAnimations) {
    document.getAnimations().forEach(anim => {
      try {
        anim.pause();
        anim.currentTime = Math.max(0, tRel * 1000);
      } catch (e) {}
    });
  }

  // 2) Micro zoom suave contenido dentro del marco recortado (1.00 -> 1.035)
  const zoomBox = document.querySelector('.scene-svg-zoom');
  if (zoomBox) {
    const pCam = Math.max(0, Math.min(1, tRel / safeDur));
    const scale = 1 + 0.035 * pCam;
    zoomBox.style.transform = `scale(${scale.toFixed(4)})`;
  }

  // 3) Barra de progreso: ancho y texto siempre sincronizados con unidad real
  document.querySelectorAll('.hud-progress').forEach(bar => {
    const f = Number(bar.dataset.from || 0);
    const to = Number(bar.dataset.to || 100);
    const unit = String(bar.dataset.unit || '%');
    const prog = Math.max(0, Math.min(1, (tRel - safeDur * 0.08) / (safeDur * 0.72)));
    const eased = 1 - Math.pow(1 - prog, 3);
    const val = Math.round(f + (to - f) * eased);
    const pct = Math.max(0, Math.min(100, val));
    const fill = bar.querySelector('.progress-fill');
    const txt = bar.querySelector('.progress-value');
    if (fill) {
      fill.style.width = pct + '%';
      fill.style.background = pct <= 35 ? '#ef4444' : (pct <= 65 ? '#f59e0b' : '#22c55e');
    }
    if (txt) {
      txt.textContent = unit === '%' ? `${val}%` : `${val} ${unit}`;
    }
  });

  // 4) Chips escalonados (0.16 s entre cada uno)
  document.querySelectorAll('.chip').forEach(chip => {
    const idx = Number(chip.dataset.chipIdx || 0);
    const p = Math.max(0, Math.min(1, (tRel - (0.04 + idx * 0.16)) / 0.22));
    chip.style.opacity = String(p.toFixed(3));
    chip.style.transform = `scale(${(0.75 + 0.25 * p).toFixed(3)})`;
  });

  // 5) Particulas deterministas segun bioma
  document.querySelectorAll('.pt').forEach(el => {
    const bioma = el.dataset.bioma;
    const i = Number(el.dataset.i || 0);
    const speed = 115 + (i % 5) * 35;
    if (bioma === 'tormenta') {
      const dy = (tRel * 980 + i * 130) % 1920;
      el.style.transform = `translate(${(-dy * 0.18).toFixed(1)}px, ${dy.toFixed(1)}px) rotate(12deg)`;
      el.style.opacity = '0.62';
    } else if (bioma === 'hades' || bioma === 'mar' || bioma === 'traicion') {
      const dy = (tRel * speed + i * 95) % 1920;
      const dx = Math.sin(tRel * 2.8 + i) * 18;
      el.style.transform = `translate(${dx.toFixed(1)}px, ${(-dy).toFixed(1)}px)`;
      el.style.opacity = String((0.28 + 0.5 * (0.5 + 0.5 * Math.sin(tRel * 4 + i))).toFixed(3));
    } else {
      const s = 0.65 + 0.45 * Math.abs(Math.sin(tRel * 3.4 + i));
      const rot = tRel * 36 + i * 25;
      el.style.transform = `scale(${s.toFixed(3)}) rotate(${rot.toFixed(1)}deg)`;
      el.style.opacity = String((0.35 + 0.52 * Math.abs(Math.sin(tRel * 2.7 + i))).toFixed(3));
    }
  });
};

window.setSubtitleBlock = function(words, activeIdx) {
  const pill = document.querySelector('.subtitle-pill');
  if (!pill) return;
  if (!words || !words.length) {
    pill.style.opacity = '0';
    pill.innerHTML = '';
    return;
  }
  pill.style.opacity = '1';
  pill.innerHTML = words.map((w, idx) =>
    `<span class="sub-word ${idx === activeIdx ? 'active' : ''}">${window._escapeHtml(w)}</span>`
  ).join('');
};
"""


def _limpiar_inseguro_svg(fragmento: str) -> str:
    """Elimina scripts, event handlers, imagenes externas y foreignObject de un fragmento SVG."""
    s = re.sub(r"<script\b[^>]*>.*?</script>", "", fragmento, flags=re.IGNORECASE | re.DOTALL)
    s = re.sub(r'\son[a-z]+\s*=\s*"[^"]*"', "", s, flags=re.IGNORECASE)
    s = re.sub(r"\son[a-z]+\s*=\s*'[^']*'", "", s, flags=re.IGNORECASE)
    s = re.sub(r"<image\b[^>]*>", "", s, flags=re.IGNORECASE)
    s = re.sub(r"<foreignObject\b[^>]*>.*?</foreignObject>", "", s, flags=re.IGNORECASE | re.DOTALL)
    return s


def limpiar_fragmento_protagonista(svg_o_g: str) -> str:
    """
    Extrae un grupo limpio <g id="protagonista-base">...</g> centrado en (0,0)
    para inyectarlo en <defs> y reutilizarlo sin redibujarlo en cada escena.
    """
    texto = (svg_o_g or "").strip()
    if not texto:
        return ""
    texto = re.sub(r"^```(?:svg|xml|html)?\s*", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\s*```$", "", texto)
    texto = _limpiar_inseguro_svg(texto)

    m_g = re.search(r"<g\b[^>]*id=[\"']protagonista-base[\"'][^>]*>.*</g>", texto, flags=re.IGNORECASE | re.DOTALL)
    if m_g:
        return m_g.group(0)

    m_svg = re.search(r"<svg\b[^>]*>(.*)</svg>", texto, flags=re.IGNORECASE | re.DOTALL)
    if m_svg:
        interior = m_svg.group(1).strip()
        if interior:
            return f'<g id="protagonista-base">{interior}</g>'

    m_any_g = re.search(r"<g\b[^>]*>.*</g>", texto, flags=re.IGNORECASE | re.DOTALL)
    if m_any_g:
        bloque = m_any_g.group(0)
        bloque = re.sub(r"\s+id=[\"'][^\"']*[\"']", "", bloque, count=1, flags=re.IGNORECASE)
        return re.sub(r"^<g\b", '<g id="protagonista-base"', bloque, count=1, flags=re.IGNORECASE)

    return ""


def sanitizar_svg(svg_raw: str, protagonista_def: str = "") -> str:
    """
    Extrae un <svg> limpio, fuerza preserveAspectRatio='xMidYMid meet',
    elimina scripts/imagenes externas e inyecta <defs><g id="protagonista-base"> si aplica.
    """
    texto = (svg_raw or "").strip()
    texto = re.sub(r"^```(?:svg|html|xml)?\s*", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\s*```$", "", texto)

    m = re.search(r"<svg\b[^>]*>.*?</svg>", texto, flags=re.IGNORECASE | re.DOTALL)
    if not m:
        return (
            f'<svg viewBox="{SVG_VIEWBOX_DEFAULT}" preserveAspectRatio="xMidYMid meet" '
            f'xmlns="http://www.w3.org/2000/svg">'
            '<circle cx="500" cy="440" r="220" fill="rgba(255,255,255,0.12)" stroke="#ffffff" stroke-width="10"/>'
            '<circle cx="500" cy="390" r="76" fill="#fde68a" stroke="#0f172a" stroke-width="8"/>'
            '<path d="M365 620 C395 495, 605 495, 635 620 Z" fill="#f8fafc" stroke="#0f172a" stroke-width="8"/>'
            '</svg>'
        )

    svg = _limpiar_inseguro_svg(m.group(0))

    open_tag_match = re.match(r"<svg\b[^>]*>", svg, flags=re.IGNORECASE)
    if open_tag_match:
        open_tag = open_tag_match.group(0)
        if not re.search(r'\bviewBox\s*=', open_tag, flags=re.IGNORECASE):
            open_tag = open_tag[:-1] + f' viewBox="{SVG_VIEWBOX_DEFAULT}">'
        if re.search(r'\bpreserveAspectRatio\s*=', open_tag, flags=re.IGNORECASE):
            open_tag = re.sub(
                r'\bpreserveAspectRatio\s*=\s*(?:"[^"]*"|\'[^\']*\')',
                'preserveAspectRatio="xMidYMid meet"',
                open_tag,
                flags=re.IGNORECASE,
            )
        else:
            open_tag = open_tag[:-1] + ' preserveAspectRatio="xMidYMid meet">'
        if not re.search(r'\bxmlns\s*=', open_tag, flags=re.IGNORECASE):
            open_tag = open_tag[:-1] + ' xmlns="http://www.w3.org/2000/svg">'

        cuerpo = svg[open_tag_match.end():]
        if protagonista_def and 'id="protagonista-base"' not in cuerpo and "id='protagonista-base'" not in cuerpo:
            cuerpo = f"<defs>{protagonista_def}</defs>{cuerpo}"

        svg = open_tag + cuerpo

    return svg


def render_particulas_bioma(bioma: str) -> str:
    cls, count = BIOMA_PARTICULAS.get(bioma, ("pt-spark", 0))
    if count <= 0:
        return ""
    nodos = []
    for i in range(count):
        x = (i * 197 + 43) % 960 + 60
        y0 = (i * 313 + 71) % 1680 + 100
        if cls == "pt-rain":
            style = f"left:{x}px;top:{y0}px;width:3px;height:40px;"
        else:
            size = 14 + (i * 7) % 24
            style = f"left:{x}px;top:{y0}px;width:{size}px;height:{size}px;"
        nodos.append(
            f'<div class="pt {cls}" data-bioma="{html.escape(bioma)}" '
            f'data-i="{i}" style="{style}"></div>'
        )
    return f'<div class="particles-layer">{"".join(nodos)}</div>'


def render_widgets_hud(escena: dict[str, Any]) -> str:
    titulo = html.escape(str(escena.get("hud_titulo", "")).strip())
    partes = [f'<div class="hud-title">{titulo}</div>'] if titulo else []

    barra = escena.get("barra")
    toggle = escena.get("toggle")
    chips = escena.get("chips") or []
    alerta = escena.get("alerta")

    if isinstance(barra, dict) and barra.get("label"):
        from_pct = max(0, min(100, int(barra.get("from_pct", 0))))
        to_pct = max(0, min(100, int(barra.get("to_pct", 100))))
        if from_pct == to_pct:
            to_pct = 100 if from_pct < 50 else 0
        unidad = str(barra.get("unidad", "%") or "%").strip()[:8]
        label = html.escape(str(barra["label"]))
        suf_ini = f"{from_pct}%" if unidad == "%" else f"{from_pct} {html.escape(unidad)}"
        partes.append(
            f'<div class="hud-progress" data-from="{from_pct}" data-to="{to_pct}" data-unit="{html.escape(unidad)}">'
            f'<div class="progress-header">'
            f'<span>{label}</span>'
            f'<span class="progress-value">{suf_ini}</span>'
            f'</div>'
            f'<div class="progress-track"><div class="progress-fill"></div></div>'
            f'</div>'
        )
    elif isinstance(toggle, dict) and toggle.get("label"):
        on = bool(toggle.get("state", False))
        cls = "on" if on else "off"
        sufijo = "ON" if on else "OFF"
        label = html.escape(str(toggle["label"]))
        partes.append(
            f'<div class="hud-toggle">'
            f'<div class="toggle-track {cls}"><div class="toggle-knob"></div></div>'
            f'<span>{label}: {sufijo}</span>'
            f'</div>'
        )
    elif isinstance(chips, list) and chips:
        chip_html = []
        for idx, ch in enumerate(chips[:4]):
            if isinstance(ch, dict):
                txt = html.escape(str(ch.get("texto", "")).strip())
                estado = str(ch.get("estado", "")).strip().lower()
                if estado not in ("ok", "fail", "neutral"):
                    estado = "ok" if ch.get("ok") else "fail"
            else:
                txt = html.escape(str(ch).strip())
                estado = "neutral"
            if not txt:
                continue
            cls = {"ok": "chip ok", "fail": "chip", "neutral": "chip neutral"}[estado]
            suf = {"ok": " ✓", "fail": " ✕", "neutral": ""}[estado]
            chip_html.append(f'<div class="{cls}" data-chip-idx="{idx}">{txt}{suf}</div>')
        if chip_html:
            partes.append(f'<div class="hud-chips">{"".join(chip_html)}</div>')
    elif isinstance(alerta, dict) and alerta.get("texto"):
        tipo = str(alerta.get("tipo", "danger")).lower()
        if tipo not in ("danger", "success", "info"):
            tipo = "danger"
        icono = {"danger": "!", "success": "✓", "info": "i"}[tipo]
        txt = html.escape(str(alerta["texto"]))
        partes.append(
            f'<div class="hud-alert {tipo}">'
            f'<span class="alert-badge">{icono}</span>'
            f'<span>{txt}</span>'
            f'</div>'
        )

    return f'<div class="hud-top">{"".join(partes)}</div>'


def generar_html_plano(
    escena: dict[str, Any],
    svg_raw: str,
    biblia_visual: dict[str, Any] | None = None,
    protagonista_def: str = "",
) -> str:
    """Construye el documento HTML completo de una escena 1080x1920."""
    _ = biblia_visual
    bioma = str(escena.get("bioma", "estadio")).strip().lower()
    if bioma not in BIOMAS_VALIDOS:
        bioma = "estadio"
    fondo = BIOMA_FONDOS[bioma]
    svg_limpio = sanitizar_svg(svg_raw, protagonista_def=protagonista_def)
    particulas_html = render_particulas_bioma(bioma)
    hud_html = render_widgets_hud(escena)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <style>{BASE_CSS}</style>
</head>
<body>
  <div class="stage" style="background: {fondo};">
    <div class="scene-svg-layer">
      <div class="scene-svg-zoom">{svg_limpio}</div>
    </div>
    {particulas_html}
    <div class="bottom-scrim"></div>
    {hud_html}
    <div class="subtitle-wrap">
      <div class="subtitle-pill"></div>
    </div>
  </div>
  <script>{FRAME_CONTROLLER_JS}</script>
</body>
</html>
"""


def _buscar_subtitulo_en_tiempo(
    bloques_sub: list[dict[str, Any]],
    t_abs: float,
) -> tuple[list[str], int]:
    for bloque in bloques_sub:
        if bloque["start"] - 0.04 <= t_abs <= bloque["end"] + 0.08:
            palabras = bloque["words"]
            words_txt = [p["word"] for p in palabras]
            active_idx = 0
            for idx, p in enumerate(palabras):
                if t_abs >= p["start"] - 0.02:
                    active_idx = idx
            return words_txt, active_idx
    return [], -1


def grabar_escenas_batch(
    escenas_render: list[dict[str, Any]],
    bloques_sub: list[dict[str, Any]],
    total_dur: float,
    out_video: str | Path = "video_sin_audio.mp4",
    fps: int = 30,
    jpeg_quality: int = 92,
) -> Path:
    out_path = Path(out_video)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    total_frames = max(1, int(round(total_dur * fps)))

    tmp_dir = Path(tempfile.mkdtemp(prefix="short_html_"))
    html_paths: list[Path] = []
    for i, esc in enumerate(escenas_render):
        hp = tmp_dir / f"escena_{i:02d}.html"
        hp.write_text(
            generar_html_plano(
                esc,
                esc.get("svg_raw", ""),
                esc.get("biblia_visual"),
                protagonista_def=esc.get("protagonista_def", ""),
            ),
            encoding="utf-8",
        )
        html_paths.append(hp)

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-framerate", str(fps),
        "-i", "-",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(out_path),
    ]
    proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu-sandbox",
                ],
            )
            page = browser.new_page(
                viewport={"width": WIDTH, "height": HEIGHT},
                device_scale_factor=1,
            )

            esc_actual_idx = -1
            n_esc = len(escenas_render)

            for frame_idx in range(total_frames):
                t_abs = frame_idx / fps
                idx = n_esc - 1
                for j, esc in enumerate(escenas_render):
                    if esc["start"] <= t_abs < esc["end"]:
                        idx = j
                        break
                esc = escenas_render[idx]

                if idx != esc_actual_idx:
                    page.goto(html_paths[idx].resolve().as_uri(), wait_until="load")
                    esc_actual_idx = idx

                t_rel = max(0.0, t_abs - float(esc["start"]))
                dur_esc = max(0.2, float(esc["end"]) - float(esc["start"]))
                words_txt, active_idx = _buscar_subtitulo_en_tiempo(bloques_sub, t_abs)

                page.evaluate(
                    "([tRel, dur, words, act]) => {"
                    "  window.setSceneState(tRel, dur);"
                    "  window.setSubtitleBlock(words, act);"
                    "}",
                    [t_rel, dur_esc, words_txt, active_idx],
                )
                jpg_bytes = page.screenshot(type="jpeg", quality=jpeg_quality)
                assert proc.stdin is not None
                proc.stdin.write(jpg_bytes)

            browser.close()

        assert proc.stdin is not None
        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg fallo al codificar video (codigo {ret}):\n{stderr_out[-1200:]}")
    except Exception:
        if proc.poll() is None:
            proc.kill()
        raise
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return out_path
