import os
import re
import json
import html as html_lib
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

ANCHO = 1080
ALTO = 1920
FPS = 30

PALETAS_FONDO = {
    "azul":     {"c1": "#1D4ED8", "c2": "#0EA5E9", "ray": "rgba(255,255,255,0.11)", "floor": "#0F172A"},
    "morado":   {"c1": "#6D28D9", "c2": "#A855F7", "ray": "rgba(255,255,255,0.11)", "floor": "#1E1B4B"},
    "rojo":     {"c1": "#B91C1C", "c2": "#EF4444", "ray": "rgba(255,240,200,0.12)", "floor": "#2A0A0A"},
    "turquesa": {"c1": "#0F766E", "c2": "#14B8A6", "ray": "rgba(255,255,255,0.13)", "floor": "#062C2B"},
    "verde":    {"c1": "#15803D", "c2": "#22C55E", "ray": "rgba(255,255,255,0.12)", "floor": "#092616"},
    "dorado":   {"c1": "#B45309", "c2": "#F59E0B", "ray": "rgba(255,255,255,0.14)", "floor": "#2B1805"},
    "oscuro":   {"c1": "#0F172A", "c2": "#1E293B", "ray": "rgba(148,163,184,0.09)", "floor": "#020617"},
    "naranja":  {"c1": "#C2410C", "c2": "#FB923C", "ray": "rgba(255,255,255,0.13)", "floor": "#2B1105"},
}

STROKE = "#111827"


def _hex(val, defecto="#3B82F6"):
    if isinstance(val, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", val.strip()):
        return val.strip()
    return defecto


def _darken(hex_color, factor=0.78):
    c = _hex(hex_color, "#888888").lstrip("#")
    r = max(0, min(255, int(int(c[0:2], 16) * factor)))
    g = max(0, min(255, int(int(c[2:4], 16) * factor)))
    b = max(0, min(255, int(int(c[4:6], 16) * factor)))
    return f"#{r:02X}{g:02X}{b:02X}"


def _esc(texto):
    return html_lib.escape(str(texto or ""), quote=True)


def limpiar_svg_fondo_extra(svg_crudo):
    if not svg_crudo or not isinstance(svg_crudo, str):
        return ""
    s = svg_crudo.strip()
    s = re.sub(r"^```(?:svg|xml|html)?\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s*```$", "", s)
    m = re.search(r"<svg\b[^>]*>.*?</svg>", s, flags=re.IGNORECASE | re.DOTALL)
    if not m:
        return ""
    s = m.group(0)
    for tag in ("script", "style", "foreignObject", "text", "tspan", "filter", "animate", "animateTransform", "animateMotion", "image"):
        s = re.sub(rf"<{tag}\b[^>]*>.*?</{tag}>", "", s, flags=re.IGNORECASE | re.DOTALL)
        s = re.sub(rf"<{tag}\b[^>]*/?>", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\b(?:on\w+|style|filter|href|xlink:href)\s*=\s*(['\"]).*?\1", "", s, flags=re.IGNORECASE | re.DOTALL)
    tag_open = re.match(r"^<svg\b[^>]*>", s, flags=re.IGNORECASE)
    vb_m = re.search(r"viewBox\s*=\s*['\"]([0-9.\-+\s,]+)['\"]", tag_open.group(0), flags=re.IGNORECASE) if tag_open else None
    vb = vb_m.group(1).strip() if vb_m and len(vb_m.group(1).replace(",", " ").split()) == 4 else "0 0 800 520"
    s = re.sub(
        r"^<svg\b[^>]*>",
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="800" height="520" preserveAspectRatio="xMidYMid meet">',
        s,
        count=1,
        flags=re.IGNORECASE,
    )
    if len(s) < 60 or len(s) > 16000:
        return ""
    return s


def _wrap_prop(tx, ty, prop_svg):
    if not prop_svg:
        return ""
    return f'<g transform="translate({tx},{ty})">{prop_svg}</g>'


def _svg_prop_mano(prop):
    p = (prop or "ninguno").lower().strip()
    if p == "espada":
        return (
            '<g>'
            f'<polygon points="0,-16 -10,-120 0,-152 10,-120" fill="#E2E8F0" stroke="{STROKE}" stroke-width="6" stroke-linejoin="round"/>'
            '<line x1="0" y1="-20" x2="0" y2="-135" stroke="#FFFFFF" stroke-width="4" stroke-linecap="round"/>'
            f'<rect x="-26" y="-20" width="52" height="13" rx="6" fill="#F59E0B" stroke="{STROKE}" stroke-width="6"/>'
            f'<rect x="-7" y="-7" width="14" height="36" rx="5" fill="#78350F" stroke="{STROKE}" stroke-width="6"/>'
            f'<circle cx="0" cy="31" r="10" fill="#F59E0B" stroke="{STROKE}" stroke-width="5"/>'
            '</g>'
        )
    if p == "arco":
        return (
            '<g>'
            f'<path d="M -8 -98 Q 48 -45 48 0 Q 48 45 -8 98" fill="none" stroke="{STROKE}" stroke-width="18" stroke-linecap="round"/>'
            '<path d="M -8 -98 Q 48 -45 48 0 Q 48 45 -8 98" fill="none" stroke="#92400E" stroke-width="10" stroke-linecap="round"/>'
            '<line x1="-8" y1="-96" x2="-8" y2="96" stroke="#F8FAFC" stroke-width="3.5"/>'
            '<line x1="-22" y1="0" x2="72" y2="0" stroke="#78350F" stroke-width="6" stroke-linecap="round"/>'
            f'<polygon points="88,0 64,-12 64,12" fill="#CBD5E1" stroke="{STROKE}" stroke-width="4" stroke-linejoin="round"/>'
            f'<polygon points="-22,0 -34,-10 -24,-10 -12,0 -24,10 -34,10" fill="#EF4444" stroke="{STROKE}" stroke-width="3"/>'
            '</g>'
        )
    if p == "tridente":
        return (
            '<g>'
            f'<line x1="0" y1="78" x2="0" y2="-135" stroke="{STROKE}" stroke-width="19" stroke-linecap="round"/>'
            '<line x1="0" y1="78" x2="0" y2="-135" stroke="#F59E0B" stroke-width="10" stroke-linecap="round"/>'
            f'<path d="M -38 -128 L -38 -84 Q -38 -56 0 -56 Q 38 -56 38 -84 L 38 -128" fill="none" stroke="{STROKE}" stroke-width="19" stroke-linecap="round" stroke-linejoin="round"/>'
            '<path d="M -38 -128 L -38 -84 Q -38 -56 0 -56 Q 38 -56 38 -84 L 38 -128" fill="none" stroke="#FBBF24" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<polygon points="0,-168 -13,-132 13,-132" fill="#FDE047" stroke="{STROKE}" stroke-width="5" stroke-linejoin="round"/>'
            f'<polygon points="-38,-158 -48,-126 -28,-126" fill="#FDE047" stroke="{STROKE}" stroke-width="5" stroke-linejoin="round"/>'
            f'<polygon points="38,-158 28,-126 48,-126" fill="#FDE047" stroke="{STROKE}" stroke-width="5" stroke-linejoin="round"/>'
            '</g>'
        )
    if p == "varita":
        return (
            '<g>'
            '<line x1="0" y1="32" x2="0" y2="-92" stroke="#581C87" stroke-width="10" stroke-linecap="round"/>'
            '<line x1="0" y1="32" x2="0" y2="-92" stroke="#C084FC" stroke-width="4" stroke-linecap="round"/>'
            f'<polygon points="0,-130 9,-106 34,-106 14,-90 22,-66 0,-80 -22,-66 -14,-90 -34,-106 -9,-106" fill="#FDE047" stroke="{STROKE}" stroke-width="5" stroke-linejoin="round"/>'
            '</g>'
        )
    if p == "antorcha":
        return (
            '<g>'
            f'<polygon points="-9,-40 9,-40 6,42 -6,42" fill="#78350F" stroke="{STROKE}" stroke-width="6" stroke-linejoin="round"/>'
            f'<rect x="-13" y="-48" width="26" height="12" rx="4" fill="#B45309" stroke="{STROKE}" stroke-width="5"/>'
            f'<path d="M 0 -118 Q 28 -88 22 -58 Q 16 -42 0 -44 Q -16 -42 -22 -58 Q -28 -88 0 -118 Z" fill="#F97316" stroke="{STROKE}" stroke-width="5"/>'
            '<path d="M 0 -92 Q 14 -72 10 -54 Q 6 -46 0 -46 Q -6 -46 -10 -54 Q -14 -72 0 -92 Z" fill="#FDE047"/>'
            '</g>'
        )
    if p == "rayo":
        return f'<polygon points="10,-125 -28,-38 -2,-38 -18,38 30,-56 2,-56" fill="#FDE047" stroke="{STROKE}" stroke-width="6" stroke-linejoin="round"/>'
    if p == "pocion":
        return (
            '<g>'
            f'<rect x="-10" y="-66" width="20" height="24" rx="4" fill="#E2E8F0" stroke="{STROKE}" stroke-width="5"/>'
            f'<rect x="-14" y="-73" width="28" height="10" rx="4" fill="#92400E" stroke="{STROKE}" stroke-width="5"/>'
            f'<circle cx="0" cy="-16" r="32" fill="#A855F7" stroke="{STROKE}" stroke-width="6"/>'
            '<path d="M -27 -6 A 28 28 0 0 0 27 -6 Z" fill="#D8B4FE" opacity="0.65"/>'
            '<circle cx="-11" cy="-26" r="7" fill="#FFFFFF" opacity="0.6"/>'
            f'<circle cx="14" cy="-54" r="6" fill="#C084FC" stroke="{STROKE}" stroke-width="3"/>'
            f'<circle cx="-6" cy="-86" r="5" fill="#E879F9" stroke="{STROKE}" stroke-width="3"/>'
            '</g>'
        )
    if p == "baston":
        return (
            '<g>'
            '<line x1="0" y1="92" x2="0" y2="-112" stroke="#78350F" stroke-width="11" stroke-linecap="round"/>'
            f'<circle cx="0" cy="-120" r="18" fill="#38BDF8" stroke="{STROKE}" stroke-width="6"/>'
            '<circle cx="-5" cy="-125" r="5" fill="#E0F2FE"/>'
            '</g>'
        )
    if p == "escudo":
        return (
            '<g>'
            f'<circle cx="0" cy="0" r="50" fill="#D97706" stroke="{STROKE}" stroke-width="7"/>'
            f'<circle cx="0" cy="0" r="36" fill="#92400E" stroke="{STROKE}" stroke-width="5"/>'
            f'<polygon points="0,-24 18,16 0,6 -18,16" fill="#FDE047" stroke="{STROKE}" stroke-width="4" stroke-linejoin="round"/>'
            '</g>'
        )
    if p == "dinero":
        return (
            '<g>'
            f'<rect x="-38" y="-22" width="76" height="44" rx="6" fill="#22C55E" stroke="{STROKE}" stroke-width="6" transform="rotate(-10)"/>'
            f'<rect x="-34" y="-18" width="68" height="36" rx="5" fill="#4ADE80" stroke="{STROKE}" stroke-width="5"/>'
            '<circle cx="0" cy="0" r="12" fill="#15803D"/>'
            f'<rect x="-12" y="-18" width="24" height="36" fill="#FEF08A" stroke="{STROKE}" stroke-width="4"/>'
            '</g>'
        )
    if p == "celular":
        return (
            '<g>'
            f'<rect x="-24" y="-42" width="48" height="84" rx="10" fill="#1E293B" stroke="{STROKE}" stroke-width="6"/>'
            '<rect x="-18" y="-32" width="36" height="58" rx="4" fill="#38BDF8"/>'
            '<circle cx="0" cy="34" r="4" fill="#94A3B8"/>'
            '</g>'
        )
    if p == "libro":
        return (
            '<g>'
            f'<rect x="-34" y="-40" width="68" height="78" rx="7" fill="#DC2626" stroke="{STROKE}" stroke-width="6"/>'
            f'<rect x="-22" y="-40" width="10" height="78" fill="#991B1B" stroke="{STROKE}" stroke-width="4"/>'
            '<rect x="-6" y="-22" width="28" height="10" rx="3" fill="#FDE047"/>'
            '<rect x="-6" y="-6" width="22" height="7" rx="3" fill="#FECACA"/>'
            '</g>'
        )
    if p == "lupa":
        return (
            '<g>'
            '<line x1="16" y1="16" x2="48" y2="52" stroke="#78350F" stroke-width="14" stroke-linecap="round"/>'
            f'<circle cx="-4" cy="-8" r="30" fill="#BAE6FD" stroke="{STROKE}" stroke-width="7"/>'
            '<path d="M -18 -18 A 18 18 0 0 1 6 -24" fill="none" stroke="#FFFFFF" stroke-width="5" stroke-linecap="round"/>'
            '</g>'
        )
    if p == "trofeo":
        return (
            '<g>'
            f'<path d="M -28 -52 L 28 -52 L 20 -4 Q 0 14 -20 -4 Z" fill="#FBBF24" stroke="{STROKE}" stroke-width="6" stroke-linejoin="round"/>'
            '<path d="M -28 -44 Q -46 -42 -42 -24 Q -36 -14 -22 -18" fill="none" stroke="#F59E0B" stroke-width="7"/>'
            '<path d="M 28 -44 Q 46 -42 42 -24 Q 36 -14 22 -18" fill="none" stroke="#F59E0B" stroke-width="7"/>'
            f'<rect x="-8" y="4" width="16" height="20" fill="#D97706" stroke="{STROKE}" stroke-width="5"/>'
            f'<rect x="-24" y="22" width="48" height="14" rx="4" fill="#92400E" stroke="{STROKE}" stroke-width="5"/>'
            '</g>'
        )
    if p == "corazon":
        return f'<path d="M 0 28 C -46 -4 -44 -48 -14 -48 C -2 -48 0 -34 0 -28 C 0 -34 2 -48 14 -48 C 44 -48 46 -4 0 28 Z" fill="#EF4444" stroke="{STROKE}" stroke-width="6" stroke-linejoin="round"/>'
    if p == "bandera":
        return (
            '<g>'
            '<line x1="-18" y1="68" x2="-18" y2="-102" stroke="#475569" stroke-width="9" stroke-linecap="round"/>'
            f'<path d="M -16 -96 L 46 -80 L -16 -48 Z" fill="#EF4444" stroke="{STROKE}" stroke-width="6" stroke-linejoin="round"/>'
            '</g>'
        )
    if p == "cerdo":
        return (
            '<g>'
            f'<ellipse cx="0" cy="0" rx="38" ry="28" fill="#F9A8D4" stroke="{STROKE}" stroke-width="6"/>'
            f'<circle cx="24" cy="-6" r="20" fill="#FBCFE8" stroke="{STROKE}" stroke-width="6"/>'
            f'<ellipse cx="38" cy="-2" rx="10" ry="7" fill="#F472B6" stroke="{STROKE}" stroke-width="4"/>'
            f'<circle cx="35" cy="-2" r="2" fill="{STROKE}"/>'
            f'<circle cx="41" cy="-2" r="2" fill="{STROKE}"/>'
            f'<circle cx="22" cy="-12" r="3.5" fill="{STROKE}"/>'
            f'<polygon points="10,-22 18,-36 24,-22" fill="#F472B6" stroke="{STROKE}" stroke-width="4"/>'
            f'<rect x="-22" y="20" width="11" height="16" rx="4" fill="#F472B6" stroke="{STROKE}" stroke-width="4"/>'
            f'<rect x="10" y="20" width="11" height="16" rx="4" fill="#F472B6" stroke="{STROKE}" stroke-width="4"/>'
            '</g>'
        )
    if p == "llave":
        return (
            '<g>'
            f'<circle cx="0" cy="-34" r="20" fill="#FBBF24" stroke="{STROKE}" stroke-width="6"/>'
            '<circle cx="0" cy="-34" r="7" fill="#78350F"/>'
            f'<rect x="-6" y="-16" width="12" height="58" rx="4" fill="#FBBF24" stroke="{STROKE}" stroke-width="6"/>'
            f'<rect x="4" y="18" width="18" height="10" rx="3" fill="#FBBF24" stroke="{STROKE}" stroke-width="5"/>'
            f'<rect x="4" y="32" width="14" height="9" rx="3" fill="#FBBF24" stroke="{STROKE}" stroke-width="5"/>'
            '</g>'
        )
    if p == "reloj":
        return (
            '<g>'
            f'<circle cx="0" cy="0" r="34" fill="#FEF3C7" stroke="{STROKE}" stroke-width="6"/>'
            '<circle cx="0" cy="0" r="27" fill="#FFFFFF" stroke="#F59E0B" stroke-width="4"/>'
            f'<line x1="0" y1="0" x2="0" y2="-18" stroke="{STROKE}" stroke-width="5" stroke-linecap="round"/>'
            '<line x1="0" y1="0" x2="14" y2="6" stroke="#EF4444" stroke-width="4" stroke-linecap="round"/>'
            f'<circle cx="0" cy="0" r="4" fill="{STROKE}"/>'
            '</g>'
        )
    if p == "corona_mano":
        return f'<polygon points="-32,12 -36,-22 -14,-4 0,-28 14,-4 36,-22 32,12" fill="#FBBF24" stroke="{STROKE}" stroke-width="6" stroke-linejoin="round"/>'
    if p == "fuego":
        return (
            '<g>'
            f'<path d="M 0 -64 Q 34 -24 26 12 Q 20 34 0 34 Q -20 34 -26 12 Q -34 -24 0 -64 Z" fill="#F97316" stroke="{STROKE}" stroke-width="6"/>'
            '<path d="M 0 -34 Q 16 -8 12 14 Q 8 24 0 24 Q -8 24 -12 14 Q -16 -8 0 -34 Z" fill="#FDE047"/>'
            '</g>'
        )
    return ""


def _svg_pelo_atras(estilo, color):
    if estilo in ("largo", "melena"):
        w = 88 if estilo == "melena" else 78
        return f'<path d="M {-w} -140 Q {-w-18} -40 {-w-6} 26 Q 0 50 {w+6} 26 Q {w+18} -40 {w} -140 Z" fill="{color}" stroke="{STROKE}" stroke-width="9" stroke-linejoin="round"/>'
    if estilo == "mono":
        return f'<circle cx="0" cy="-214" r="32" fill="{color}" stroke="{STROKE}" stroke-width="9"/>'
    if estilo == "capucha":
        return f'<path d="M -86 -140 Q -92 -232 0 -238 Q 92 -232 86 -140 L 94 28 L -94 28 Z" fill="{color}" stroke="{STROKE}" stroke-width="9" stroke-linejoin="round"/>'
    return ""


def _svg_pelo_frente(estilo, color):
    if estilo == "calvo":
        return '<ellipse cx="-24" cy="-188" rx="18" ry="7" fill="#FFFFFF" opacity="0.35" transform="rotate(-18 -24 -188)"/>'
    if estilo == "rizado":
        return (
            f'<g fill="{color}" stroke="{STROKE}" stroke-width="8">'
            '<circle cx="-54" cy="-176" r="24"/>'
            '<circle cx="-26" cy="-198" r="26"/>'
            '<circle cx="8" cy="-204" r="28"/>'
            '<circle cx="40" cy="-192" r="25"/>'
            '<circle cx="58" cy="-168" r="20"/>'
            '<circle cx="-64" cy="-152" r="18"/>'
            '</g>'
        )
    if estilo == "despeinado":
        return (
            '<path d="M -72 -148 L -80 -196 L -46 -184 L -36 -222 L -6 -196 L 18 -226 L 34 -192 L 72 -208 L 66 -166 L 78 -144 Q 44 -176 0 -174 Q -42 -176 -72 -148 Z" '
            f'fill="{color}" stroke="{STROKE}" stroke-width="8" stroke-linejoin="round"/>'
        )
    if estilo == "melena":
        return (
            '<path d="M -78 -142 Q -84 -218 0 -224 Q 84 -218 78 -142 Q 46 -178 12 -174 Q -10 -158 -22 -178 Q -50 -174 -78 -142 Z" '
            f'fill="{color}" stroke="{STROKE}" stroke-width="8" stroke-linejoin="round"/>'
        )
    if estilo == "largo":
        return (
            '<path d="M -72 -142 Q -78 -216 0 -218 Q 78 -216 72 -142 Q 36 -178 -6 -170 Q -42 -166 -72 -142 Z" '
            f'fill="{color}" stroke="{STROKE}" stroke-width="8" stroke-linejoin="round"/>'
        )
    if estilo == "mono":
        return (
            '<path d="M -70 -144 Q -74 -208 0 -210 Q 74 -208 70 -144 Q 32 -178 0 -174 Q -32 -178 -70 -144 Z" '
            f'fill="{color}" stroke="{STROKE}" stroke-width="8" stroke-linejoin="round"/>'
        )
    if estilo == "capucha":
        return (
            '<path d="M -74 -150 Q -50 -198 0 -202 Q 50 -198 74 -150 L 82 -176 Q 58 -232 0 -236 Q -58 -232 -82 -176 Z" '
            f'fill="{color}" stroke="{STROKE}" stroke-width="8" stroke-linejoin="round"/>'
        )
    return (
        '<path d="M -72 -146 Q -78 -214 -4 -218 Q 74 -214 72 -146 Q 48 -176 14 -172 Q -10 -176 -36 -166 Q -56 -164 -72 -146 Z" '
        f'fill="{color}" stroke="{STROKE}" stroke-width="8" stroke-linejoin="round"/>'
    )


def _svg_barba(barba, color_pelo):
    b = (barba or "ninguna").lower().strip()
    if b == "corta":
        return (
            '<path d="M -60 -116 Q -62 -66 0 -60 Q 62 -66 60 -116 Q 40 -90 0 -88 Q -40 -90 -60 -116 Z" '
            f'fill="{color_pelo}" stroke="{STROKE}" stroke-width="7" stroke-linejoin="round"/>'
        )
    if b in ("larga", "barba_blanca"):
        col = "#F1F5F9" if b == "barba_blanca" else color_pelo
        return (
            '<path d="M -64 -120 Q -68 -42 0 -14 Q 68 -42 64 -120 Q 38 -88 0 -86 Q -38 -88 -64 -120 Z" '
            f'fill="{col}" stroke="{STROKE}" stroke-width="8" stroke-linejoin="round"/>'
        )
    if b == "bigote":
        return (
            '<path d="M -42 -100 Q -20 -118 0 -106 Q 20 -118 42 -100 Q 24 -90 0 -100 Q -24 -90 -42 -100 Z" '
            f'fill="{color_pelo}" stroke="{STROKE}" stroke-width="6" stroke-linejoin="round"/>'
        )
    return ""


def _svg_accesorio_cabeza(acc):
    a = (acc or "ninguno").lower().strip()
    if a == "corona":
        return (
            '<g>'
            f'<polygon points="-46,-198 -52,-248 -20,-220 0,-260 20,-220 52,-248 46,-198" fill="#FBBF24" stroke="{STROKE}" stroke-width="7" stroke-linejoin="round"/>'
            f'<circle cx="0" cy="-214" r="7" fill="#EF4444" stroke="{STROKE}" stroke-width="3"/>'
            '<circle cx="-26" cy="-210" r="5" fill="#3B82F6"/>'
            '<circle cx="26" cy="-210" r="5" fill="#3B82F6"/>'
            '</g>'
        )
    if a == "casco_griego":
        return (
            '<g>'
            f'<path d="M -12 -224 Q 0 -292 64 -266 Q 94 -240 82 -192 L 32 -208 Z" fill="#DC2626" stroke="{STROKE}" stroke-width="7" stroke-linejoin="round"/>'
            f'<path d="M -72 -156 Q -74 -226 0 -230 Q 74 -226 72 -156 Q 36 -178 0 -178 Q -36 -178 -72 -156 Z" fill="#D97706" stroke="{STROKE}" stroke-width="8" stroke-linejoin="round"/>'
            f'<path d="M -72 -164 L -70 -116 L -48 -122 L -46 -156 Z" fill="#B45309" stroke="{STROKE}" stroke-width="6"/>'
            f'<path d="M 72 -164 L 70 -116 L 48 -122 L 46 -156 Z" fill="#B45309" stroke="{STROKE}" stroke-width="6"/>'
            f'<rect x="-9" y="-182" width="18" height="44" rx="5" fill="#F59E0B" stroke="{STROKE}" stroke-width="6"/>'
            '</g>'
        )
    if a == "sombrero_bruja":
        return (
            '<g>'
            f'<polygon points="-58,-186 -4,-282 54,-186" fill="#4C1D95" stroke="{STROKE}" stroke-width="8" stroke-linejoin="round"/>'
            f'<path d="M -98 -184 Q 0 -164 98 -184 Q 0 -210 -98 -184 Z" fill="#5B21B6" stroke="{STROKE}" stroke-width="8" stroke-linejoin="round"/>'
            f'<rect x="-46" y="-200" width="92" height="14" rx="4" fill="#F59E0B" stroke="{STROKE}" stroke-width="5"/>'
            '</g>'
        )
    if a == "laurel":
        return (
            f'<g fill="#FBBF24" stroke="{STROKE}" stroke-width="4">'
            '<ellipse cx="-52" cy="-188" rx="16" ry="8" transform="rotate(-38 -52 -188)"/>'
            '<ellipse cx="-30" cy="-204" rx="16" ry="8" transform="rotate(-20 -30 -204)"/>'
            '<ellipse cx="30" cy="-204" rx="16" ry="8" transform="rotate(20 30 -204)"/>'
            '<ellipse cx="52" cy="-188" rx="16" ry="8" transform="rotate(38 52 -188)"/>'
            '</g>'
        )
    if a == "tiara":
        return (
            '<g>'
            f'<path d="M -52 -192 Q 0 -220 52 -192 L 46 -182 Q 0 -198 -46 -182 Z" fill="#FDE047" stroke="{STROKE}" stroke-width="6" stroke-linejoin="round"/>'
            f'<circle cx="0" cy="-204" r="8" fill="#38BDF8" stroke="{STROKE}" stroke-width="4"/>'
            '</g>'
        )
    if a == "gorra":
        return (
            '<g>'
            f'<path d="M -70 -168 Q -66 -226 0 -226 Q 66 -226 70 -168 Z" fill="#EF4444" stroke="{STROKE}" stroke-width="8"/>'
            f'<path d="M -14 -172 L 96 -160 Q 74 -146 -14 -156 Z" fill="#DC2626" stroke="{STROKE}" stroke-width="7"/>'
            '</g>'
        )
    if a == "boina":
        return f'<ellipse cx="-6" cy="-206" rx="74" ry="26" fill="#1E293B" stroke="{STROKE}" stroke-width="8" transform="rotate(-8 -6 -206)"/>'
    if a == "auriculares":
        return (
            '<g>'
            '<path d="M -72 -136 Q -78 -228 0 -228 Q 78 -228 72 -136" fill="none" stroke="#1E293B" stroke-width="14"/>'
            f'<rect x="-86" y="-154" width="24" height="52" rx="10" fill="#EF4444" stroke="{STROKE}" stroke-width="6"/>'
            f'<rect x="62" y="-154" width="24" height="52" rx="10" fill="#EF4444" stroke="{STROKE}" stroke-width="6"/>'
            '</g>'
        )
    if a == "aureola":
        return '<ellipse cx="0" cy="-248" rx="54" ry="13" fill="none" stroke="#FDE047" stroke-width="10"/>'
    if a == "cuernos":
        return (
            f'<g fill="#FEF3C7" stroke="{STROKE}" stroke-width="7" stroke-linejoin="round">'
            '<path d="M -46 -196 Q -88 -216 -78 -264 Q -58 -226 -24 -212 Z"/>'
            '<path d="M 46 -196 Q 88 -216 78 -264 Q 58 -226 24 -212 Z"/>'
            '</g>'
        )
    return ""


def _svg_ropa_detalles(ropa_tipo, secundario, primario):
    r = (ropa_tipo or "tunica").lower().strip()
    if r == "tunica":
        return (
            f'<path d="M -56 -56 L 46 84 L 74 84 L 74 36 L -12 -60 Z" fill="{secundario}" stroke="{STROKE}" stroke-width="7" stroke-linejoin="round"/>'
            f'<rect x="-74" y="64" width="148" height="22" rx="6" fill="#92400E" stroke="{STROKE}" stroke-width="7"/>'
            f'<rect x="-18" y="60" width="36" height="30" rx="6" fill="#FBBF24" stroke="{STROKE}" stroke-width="6"/>'
        )
    if r == "armadura":
        return (
            f'<ellipse cx="-68" cy="-32" rx="30" ry="22" fill="{secundario}" stroke="{STROKE}" stroke-width="7"/>'
            f'<ellipse cx="68" cy="-32" rx="30" ry="22" fill="{secundario}" stroke="{STROKE}" stroke-width="7"/>'
            f'<path d="M -54 -44 L 54 -44 L 46 66 L -46 66 Z" fill="{_darken(primario, 1.12)}" stroke="{STROKE}" stroke-width="6"/>'
            f'<line x1="0" y1="-44" x2="0" y2="66" stroke="{STROKE}" stroke-width="5"/>'
            f'<rect x="-74" y="64" width="148" height="20" rx="6" fill="{secundario}" stroke="{STROKE}" stroke-width="6"/>'
        )
    if r == "vestido":
        return (
            f'<path d="M -38 -56 Q 0 -10 38 -56 L 56 -56 L 54 -14 Q 0 18 -54 -14 L -56 -56 Z" fill="{secundario}" stroke="{STROKE}" stroke-width="6"/>'
            f'<rect x="-72" y="52" width="144" height="18" rx="6" fill="{secundario}" stroke="{STROKE}" stroke-width="6"/>'
        )
    if r == "capa_mago":
        return (
            f'<rect x="-18" y="-56" width="36" height="186" fill="{secundario}" stroke="{STROKE}" stroke-width="6"/>'
            '<circle cx="0" cy="-6" r="8" fill="#FDE047"/>'
            '<circle cx="0" cy="36" r="8" fill="#FDE047"/>'
            '<circle cx="0" cy="78" r="8" fill="#FDE047"/>'
        )
    if r == "traje":
        return (
            f'<polygon points="-28,-60 28,-60 0,34" fill="#FFFFFF" stroke="{STROKE}" stroke-width="6"/>'
            f'<polygon points="-8,-42 8,-42 12,18 0,36 -12,18" fill="{secundario}" stroke="{STROKE}" stroke-width="5" stroke-linejoin="round"/>'
        )
    if r == "harapos":
        return (
            f'<rect x="-46" y="18" width="34" height="32" rx="4" fill="{secundario}" stroke="{STROKE}" stroke-width="5"/>'
            f'<line x1="-38" y1="12" x2="-38" y2="24" stroke="{STROKE}" stroke-width="4"/>'
            f'<line x1="18" y1="4" x2="48" y2="34" stroke="{STROKE}" stroke-width="5"/>'
            f'<rect x="-74" y="68" width="148" height="14" rx="7" fill="#D97706" stroke="{STROKE}" stroke-width="6"/>'
        )
    if r == "traje_espacial":
        return (
            f'<rect x="-44" y="-60" width="88" height="22" rx="10" fill="{secundario}" stroke="{STROKE}" stroke-width="6"/>'
            f'<rect x="-32" y="2" width="64" height="44" rx="8" fill="#E2E8F0" stroke="{STROKE}" stroke-width="6"/>'
            '<circle cx="-12" cy="24" r="7" fill="#EF4444"/>'
            '<circle cx="10" cy="24" r="7" fill="#22C55E"/>'
        )
    if r == "bata":
        return (
            f'<polygon points="-24,-60 24,-60 0,48" fill="{secundario}" stroke="{STROKE}" stroke-width="6"/>'
            f'<line x1="0" y1="48" x2="0" y2="130" stroke="{STROKE}" stroke-width="6"/>'
            f'<rect x="20" y="22" width="32" height="32" rx="4" fill="#E2E8F0" stroke="{STROKE}" stroke-width="5"/>'
            '<line x1="30" y1="8" x2="30" y2="24" stroke="#2563EB" stroke-width="6" stroke-linecap="round"/>'
        )
    return (
        f'<path d="M -28 -60 Q 0 -30 28 -60" fill="none" stroke="{secundario}" stroke-width="10" stroke-linecap="round"/>'
        f'<rect x="-73" y="42" width="146" height="20" fill="{secundario}" stroke="{STROKE}" stroke-width="6"/>'
    )


def _svg_ojos(ojos_tipo, emocion, mirar):
    dx = 5 if mirar == "derecha" else (-5 if mirar == "izquierda" else 0)
    ot = (ojos_tipo or "normal").lower().strip()
    em = (emocion or "neutral").lower().strip()

    if ot == "vendado":
        return f'<rect x="-69" y="-156" width="138" height="28" rx="8" fill="#E2E8F0" stroke="{STROKE}" stroke-width="7"/>'

    if em == "dormido":
        return (
            f'<path d="M -40 -138 Q -24 -124 -8 -138" fill="none" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/>'
            f'<path d="M 8 -138 Q 24 -124 40 -138" fill="none" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/>'
        )

    if ot == "ciclope":
        brow = f'<path d="M -38 -180 Q 0 -194 38 -180" fill="none" stroke="{STROKE}" stroke-width="9" stroke-linecap="round"/>'
        if em in ("enojado", "malvado"):
            brow = f'<path d="M -40 -184 L 0 -168 L 40 -184" fill="none" stroke="{STROKE}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>'
        elif em in ("sorprendido", "asustado"):
            brow = f'<path d="M -36 -188 Q 0 -204 36 -188" fill="none" stroke="{STROKE}" stroke-width="9" stroke-linecap="round"/>'
        pr = 7 if em == "asustado" else 11
        return (
            '<g class="eye-open">'
            f'<ellipse cx="0" cy="-142" rx="30" ry="25" fill="#FFFFFF" stroke="{STROKE}" stroke-width="7"/>'
            f'<circle cx="{dx}" cy="-142" r="{pr+5}" fill="#7C2D12"/>'
            f'<circle cx="{dx}" cy="-142" r="{pr}" fill="{STROKE}"/>'
            f'<circle cx="{dx-5}" cy="-148" r="4.5" fill="#FFFFFF"/>'
            f'{brow}</g>'
            '<g class="eye-blink" style="display:none;">'
            f'<line x1="-26" y1="-142" x2="26" y2="-142" stroke="{STROKE}" stroke-width="8" stroke-linecap="round"/>'
            f'{brow}</g>'
        )

    if em in ("enojado", "malvado"):
        cejas = f'<line x1="-42" y1="-166" x2="-10" y2="-154" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/><line x1="42" y1="-166" x2="10" y2="-154" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/>'
    elif em in ("triste", "asustado"):
        cejas = f'<line x1="-42" y1="-156" x2="-12" y2="-168" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/><line x1="42" y1="-156" x2="12" y2="-168" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/>'
    elif em == "sorprendido":
        cejas = f'<path d="M -40 -170 Q -25 -182 -10 -170" fill="none" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/><path d="M 10 -170 Q 25 -182 40 -170" fill="none" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/>'
    elif em == "pensativo":
        cejas = f'<line x1="-40" y1="-162" x2="-10" y2="-162" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/><path d="M 10 -164 Q 25 -180 42 -166" fill="none" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/>'
    elif em == "feliz":
        cejas = f'<path d="M -40 -164 Q -25 -174 -10 -164" fill="none" stroke="{STROKE}" stroke-width="6" stroke-linecap="round"/><path d="M 10 -164 Q 25 -174 40 -164" fill="none" stroke="{STROKE}" stroke-width="6" stroke-linecap="round"/>'
    else:
        cejas = f'<line x1="-40" y1="-160" x2="-12" y2="-160" stroke="{STROKE}" stroke-width="6.5" stroke-linecap="round"/><line x1="12" y1="-160" x2="40" y2="-160" stroke="{STROKE}" stroke-width="6.5" stroke-linecap="round"/>'

    if ot == "brillante":
        return (
            '<g class="eye-open">'
            '<ellipse cx="-24" cy="-140" rx="14" ry="11" fill="#E0F2FE" stroke="#38BDF8" stroke-width="4"/>'
            '<ellipse cx="24" cy="-140" rx="14" ry="11" fill="#E0F2FE" stroke="#38BDF8" stroke-width="4"/>'
            f'{cejas}</g>'
            '<g class="eye-blink" style="display:none;">'
            '<line x1="-38" y1="-140" x2="-10" y2="-140" stroke="#E0F2FE" stroke-width="7" stroke-linecap="round"/>'
            '<line x1="10" y1="-140" x2="38" y2="-140" stroke="#E0F2FE" stroke-width="7" stroke-linecap="round"/>'
            f'{cejas}</g>'
        )

    if em == "feliz":
        eyes_open = (
            f'<path d="M -38 -136 Q -24 -152 -10 -136" fill="none" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/>'
            f'<path d="M 10 -136 Q 24 -152 38 -136" fill="none" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/>'
        )
    else:
        ry = 16 if em in ("sorprendido", "asustado") else 13
        pr = 4.5 if em == "asustado" else 7
        eyes_open = (
            f'<ellipse cx="-24" cy="-140" rx="14" ry="{ry}" fill="#FFFFFF" stroke="{STROKE}" stroke-width="6"/>'
            f'<ellipse cx="24" cy="-140" rx="14" ry="{ry}" fill="#FFFFFF" stroke="{STROKE}" stroke-width="6"/>'
            f'<circle cx="{-24+dx}" cy="-139" r="{pr}" fill="{STROKE}"/>'
            f'<circle cx="{24+dx}" cy="-139" r="{pr}" fill="{STROKE}"/>'
            f'<circle cx="{-27+dx}" cy="-143" r="2.6" fill="#FFFFFF"/>'
            f'<circle cx="{21+dx}" cy="-143" r="2.6" fill="#FFFFFF"/>'
        )

    gafas = ""
    if ot == "gafas":
        gafas = (
            f'<g fill="none" stroke="{STROKE}" stroke-width="5">'
            '<circle cx="-24" cy="-140" r="20"/>'
            '<circle cx="24" cy="-140" r="20"/>'
            '<line x1="-4" y1="-140" x2="4" y2="-140"/>'
            '</g>'
        )

    return (
        f'<g class="eye-open">{eyes_open}{cejas}{gafas}</g>'
        '<g class="eye-blink" style="display:none;">'
        f'<line x1="-38" y1="-140" x2="-10" y2="-140" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/>'
        f'<line x1="10" y1="-140" x2="38" y2="-140" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/>'
        f'{cejas}{gafas}</g>'
    )


def _svg_boca(emocion, hablando):
    em = (emocion or "neutral").lower().strip()
    if em in ("feliz", "seguro"):
        base = f'<path d="M -22 -102 Q 0 -76 22 -102 Z" fill="#FFFFFF" stroke="{STROKE}" stroke-width="6" stroke-linejoin="round"/>'
    elif em == "sorprendido":
        base = f'<ellipse cx="0" cy="-96" rx="13" ry="17" fill="#7F1D1D" stroke="{STROKE}" stroke-width="6"/>'
    elif em in ("enojado", "triste"):
        base = f'<path d="M -20 -86 Q 0 -106 20 -86" fill="none" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/>'
    elif em == "asustado":
        base = f'<path d="M -20 -92 Q -10 -102 0 -92 Q 10 -82 20 -92" fill="none" stroke="{STROKE}" stroke-width="6.5" stroke-linecap="round"/>'
    elif em == "malvado":
        base = f'<path d="M -20 -92 Q 6 -82 24 -104" fill="none" stroke="{STROKE}" stroke-width="7" stroke-linecap="round"/>'
    elif em == "pensativo":
        base = f'<line x1="-14" y1="-94" x2="14" y2="-98" stroke="{STROKE}" stroke-width="6.5" stroke-linecap="round"/>'
    elif em == "dormido":
        base = f'<circle cx="0" cy="-96" r="6" fill="#7F1D1D" stroke="{STROKE}" stroke-width="4"/>'
    else:
        base = f'<path d="M -16 -96 Q 0 -86 16 -96" fill="none" stroke="{STROKE}" stroke-width="6.5" stroke-linecap="round"/>'

    if not hablando:
        return f'<g class="mouth-base">{base}</g>'
    talk = (
        f'<ellipse cx="0" cy="-95" rx="18" ry="14" fill="#7F1D1D" stroke="{STROKE}" stroke-width="6"/>'
        '<path d="M -10 -86 Q 0 -94 10 -86" fill="#F87171"/>'
        '<rect x="-11" y="-105" width="22" height="6" rx="2" fill="#FFFFFF"/>'
    )
    return (
        f'<g class="mouth-base">{base}</g>'
        f'<g class="mouth-talk" style="display:none;">{talk}</g>'
    )


def _svg_brazos(pose, ropa_color, piel, prop_mano):
    p = (pose or "quieto").lower().strip()
    prop_svg = _svg_prop_mano(prop_mano)
    if p == "brazos_arriba":
        return (
            '<g>'
            f'<path d="M -68 -24 Q -108 -72 -96 -128" fill="none" stroke="{STROKE}" stroke-width="34" stroke-linecap="round"/>'
            f'<path d="M -68 -24 Q -108 -72 -96 -128" fill="none" stroke="{ropa_color}" stroke-width="20" stroke-linecap="round"/>'
            f'<circle cx="-96" cy="-136" r="19" fill="{piel}" stroke="{STROKE}" stroke-width="7"/>'
            f'<path d="M 68 -24 Q 108 -72 96 -128" fill="none" stroke="{STROKE}" stroke-width="34" stroke-linecap="round"/>'
            f'<path d="M 68 -24 Q 108 -72 96 -128" fill="none" stroke="{ropa_color}" stroke-width="20" stroke-linecap="round"/>'
            f'{_wrap_prop(106, -142, prop_svg)}'
            f'<circle cx="96" cy="-136" r="19" fill="{piel}" stroke="{STROKE}" stroke-width="7"/>'
            '</g>'
        )
    if p == "saludando":
        return (
            '<g>'
            f'<path d="M -68 -20 Q -98 30 -82 78" fill="none" stroke="{STROKE}" stroke-width="34" stroke-linecap="round"/>'
            f'<path d="M -68 -20 Q -98 30 -82 78" fill="none" stroke="{ropa_color}" stroke-width="20" stroke-linecap="round"/>'
            f'<circle cx="-82" cy="84" r="18" fill="{piel}" stroke="{STROKE}" stroke-width="7"/>'
            f'<path d="M 68 -22 Q 112 -52 106 -112" fill="none" stroke="{STROKE}" stroke-width="34" stroke-linecap="round"/>'
            f'<path d="M 68 -22 Q 112 -52 106 -112" fill="none" stroke="{ropa_color}" stroke-width="20" stroke-linecap="round"/>'
            f'{_wrap_prop(114, -128, prop_svg)}'
            f'<circle cx="106" cy="-120" r="19" fill="{piel}" stroke="{STROKE}" stroke-width="7"/>'
            '</g>'
        )
    if p == "senalando":
        return (
            '<g>'
            f'<path d="M -68 -20 Q -98 30 -82 76" fill="none" stroke="{STROKE}" stroke-width="34" stroke-linecap="round"/>'
            f'<path d="M -68 -20 Q -98 30 -82 76" fill="none" stroke="{ropa_color}" stroke-width="20" stroke-linecap="round"/>'
            f'<circle cx="-82" cy="82" r="18" fill="{piel}" stroke="{STROKE}" stroke-width="7"/>'
            f'<path d="M 68 -20 L 128 -26" fill="none" stroke="{STROKE}" stroke-width="34" stroke-linecap="round"/>'
            f'<path d="M 68 -20 L 128 -26" fill="none" stroke="{ropa_color}" stroke-width="20" stroke-linecap="round"/>'
            f'{_wrap_prop(140, -26, prop_svg)}'
            f'<circle cx="132" cy="-26" r="18" fill="{piel}" stroke="{STROKE}" stroke-width="7"/>'
            '</g>'
        )
    if p == "encogiendose":
        return (
            '<g>'
            f'<path d="M -68 -20 L -102 18 L -116 -24" fill="none" stroke="{STROKE}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="M -68 -20 L -102 18 L -116 -24" fill="none" stroke="{ropa_color}" stroke-width="18" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="-118" cy="-32" r="18" fill="{piel}" stroke="{STROKE}" stroke-width="7"/>'
            f'<path d="M 68 -20 L 102 18 L 116 -24" fill="none" stroke="{STROKE}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="M 68 -20 L 102 18 L 116 -24" fill="none" stroke="{ropa_color}" stroke-width="18" stroke-linecap="round" stroke-linejoin="round"/>'
            f'{_wrap_prop(122, -36, prop_svg)}'
            f'<circle cx="118" cy="-32" r="18" fill="{piel}" stroke="{STROKE}" stroke-width="7"/>'
            '</g>'
        )
    if p == "cruzados":
        return (
            '<g>'
            f'<path d="M -68 -14 Q -10 38 58 14" fill="none" stroke="{STROKE}" stroke-width="34" stroke-linecap="round"/>'
            f'<path d="M -68 -14 Q -10 38 58 14" fill="none" stroke="{ropa_color}" stroke-width="20" stroke-linecap="round"/>'
            f'<path d="M 68 -14 Q 10 38 -58 14" fill="none" stroke="{STROKE}" stroke-width="34" stroke-linecap="round"/>'
            f'<path d="M 68 -14 Q 10 38 -58 14" fill="none" stroke="{ropa_color}" stroke-width="20" stroke-linecap="round"/>'
            f'<circle cx="-62" cy="14" r="16" fill="{piel}" stroke="{STROKE}" stroke-width="6"/>'
            f'{_wrap_prop(92, -16, prop_svg)}'
            '</g>'
        )
    if prop_svg or p == "sujetando":
        return (
            '<g>'
            f'<path d="M -68 -20 Q -96 28 -80 78" fill="none" stroke="{STROKE}" stroke-width="34" stroke-linecap="round"/>'
            f'<path d="M -68 -20 Q -96 28 -80 78" fill="none" stroke="{ropa_color}" stroke-width="20" stroke-linecap="round"/>'
            f'<circle cx="-80" cy="84" r="18" fill="{piel}" stroke="{STROKE}" stroke-width="7"/>'
            f'<path d="M 68 -20 Q 104 2 108 -34" fill="none" stroke="{STROKE}" stroke-width="34" stroke-linecap="round"/>'
            f'<path d="M 68 -20 Q 104 2 108 -34" fill="none" stroke="{ropa_color}" stroke-width="20" stroke-linecap="round"/>'
            f'{_wrap_prop(114, -44, prop_svg)}'
            f'<circle cx="108" cy="-38" r="18" fill="{piel}" stroke="{STROKE}" stroke-width="7"/>'
            '</g>'
        )
    return (
        '<g>'
        f'<path d="M -68 -20 Q -96 28 -80 78" fill="none" stroke="{STROKE}" stroke-width="34" stroke-linecap="round"/>'
        f'<path d="M -68 -20 Q -96 28 -80 78" fill="none" stroke="{ropa_color}" stroke-width="20" stroke-linecap="round"/>'
        f'<circle cx="-80" cy="84" r="18" fill="{piel}" stroke="{STROKE}" stroke-width="7"/>'
        f'<path d="M 68 -20 Q 96 28 80 78" fill="none" stroke="{STROKE}" stroke-width="34" stroke-linecap="round"/>'
        f'<path d="M 68 -20 Q 96 28 80 78" fill="none" stroke="{ropa_color}" stroke-width="20" stroke-linecap="round"/>'
        f'<circle cx="80" cy="84" r="18" fill="{piel}" stroke="{STROKE}" stroke-width="7"/>'
        '</g>'
    )


def _svg_efecto_actor(efecto):
    ef = (efecto or "ninguno").lower().strip()
    if ef == "interrogacion":
        return f'<text x="92" y="-220" font-size="86" font-weight="900" fill="#FDE047" stroke="{STROKE}" stroke-width="10" paint-order="stroke" text-anchor="middle">?</text>'
    if ef == "exclamacion":
        return f'<text x="92" y="-220" font-size="90" font-weight="900" fill="#EF4444" stroke="{STROKE}" stroke-width="10" paint-order="stroke" text-anchor="middle">!</text>'
    if ef == "zzz":
        return f'<text x="94" y="-215" font-size="52" font-weight="900" fill="#E0F2FE" stroke="{STROKE}" stroke-width="8" paint-order="stroke" text-anchor="middle">ZzZ</text>'
    if ef == "sudor":
        return f'<path d="M 76 -196 Q 92 -166 76 -156 Q 60 -166 76 -196 Z" fill="#38BDF8" stroke="{STROKE}" stroke-width="5"/>'
    if ef == "corazones":
        return (
            f'<path d="M -98 -216 C -114 -228 -114 -244 -102 -244 C -98 -244 -98 -238 -98 -238 C -98 -238 -98 -244 -94 -244 C -82 -244 -82 -228 -98 -216 Z" fill="#EF4444" stroke="{STROKE}" stroke-width="4"/>'
            f'<path d="M 96 -230 C 80 -242 80 -258 92 -258 C 96 -258 96 -252 96 -252 C 96 -252 96 -258 100 -258 C 112 -258 112 -242 96 -230 Z" fill="#EC4899" stroke="{STROKE}" stroke-width="4"/>'
        )
    if ef == "furia":
        return '<path d="M 48 -204 Q 60 -192 72 -204 M 48 -182 Q 60 -194 72 -182" fill="none" stroke="#EF4444" stroke-width="8" stroke-linecap="round"/>'
    if ef == "rayos":
        return (
            f'<polygon points="-98,-238 -118,-192 -102,-192 -112,-154 -82,-206 -100,-206" fill="#FDE047" stroke="{STROKE}" stroke-width="5"/>'
            f'<polygon points="98,-248 78,-202 94,-202 84,-164 114,-216 96,-216" fill="#FDE047" stroke="{STROKE}" stroke-width="5"/>'
        )
    if ef == "brillos":
        return (
            f'<polygon points="-98,-212 -92,-196 -76,-190 -92,-184 -98,-168 -104,-184 -120,-190 -104,-196" fill="#FDE047" stroke="{STROKE}" stroke-width="4"/>'
            f'<polygon points="98,-236 104,-220 120,-214 104,-208 98,-192 92,-208 76,-214 92,-220" fill="#FFFFFF" stroke="{STROKE}" stroke-width="4"/>'
        )
    if ef == "x_roja":
        return (
            '<g>'
            f'<line x1="-110" y1="-220" x2="110" y2="85" stroke="{STROKE}" stroke-width="44" stroke-linecap="round" opacity="0.28"/>'
            f'<line x1="110" y1="-220" x2="-110" y2="85" stroke="{STROKE}" stroke-width="44" stroke-linecap="round" opacity="0.28"/>'
            '<line x1="-110" y1="-220" x2="110" y2="85" stroke="#EF4444" stroke-width="30" stroke-linecap="round"/>'
            '<line x1="110" y1="-220" x2="-110" y2="85" stroke="#EF4444" stroke-width="30" stroke-linecap="round"/>'
            '</g>'
        )
    return ""


def render_actor_svg(perfil, estado, idx=0):
    piel = _hex(perfil.get("piel"), "#F1C27D")
    piel_osc = _darken(piel, 0.85)
    pelo_color = _hex(perfil.get("pelo_color"), "#292524")
    pelo_estilo = (perfil.get("pelo_estilo") or "corto").lower().strip()
    barba = (perfil.get("barba") or "ninguna").lower().strip()
    ojos_tipo = (perfil.get("ojos_tipo") or "normal").lower().strip()
    ropa_tipo = (perfil.get("ropa_tipo") or "tunica").lower().strip()
    ropa_color = _hex(perfil.get("ropa_color"), "#2563EB")
    ropa_sec = _hex(perfil.get("ropa_secundario"), "#F59E0B")
    capa = bool(perfil.get("capa", False))
    acc_cabeza = (perfil.get("accesorio_cabeza") or "ninguno").lower().strip()
    estilo_cuerpo = (perfil.get("estilo_cuerpo") or "normal").lower().strip()
    femenino = (perfil.get("genero_silueta") or "masculino").lower().strip() == "femenino"

    emocion = estado.get("emocion", "neutral")
    mirar = estado.get("mirar", "frente")
    hablando = bool(estado.get("hablando", False))
    pose = estado.get("pose", "quieto")
    prop_mano = estado.get("prop_mano", "ninguno")
    efecto = estado.get("efecto", "ninguno")

    rx_head = 63 if femenino else 68
    ry_head = 70 if femenino else 73

    aura_svg = ""
    if efecto == "aura" or estilo_cuerpo == "fantasma":
        col_aura = "#A7F3D0" if estilo_cuerpo == "fantasma" else "#FDE047"
        aura_svg = f'<ellipse cx="0" cy="-65" rx="135" ry="185" fill="{col_aura}" opacity="0.22"/>'

    capa_svg = ""
    if capa:
        capa_svg = f'<path d="M -78 -36 Q -122 38 -114 134 L 114 134 Q 122 38 78 -36 Z" fill="{ropa_sec}" stroke="{STROKE}" stroke-width="9" stroke-linejoin="round"/>'

    if estilo_cuerpo == "sombra":
        piel = "#1E293B"
        piel_osc = "#0F172A"
        ropa_color = "#0F172A"
        ropa_sec = "#334155"
        pelo_color = "#020617"

    opacity_attr = 'opacity="0.80"' if estilo_cuerpo == "fantasma" else ""
    flip = -1 if mirar == "izquierda" and prop_mano in ("arco", "espada", "tridente", "varita", "antorcha", "lupa") else 1
    mirar_ojos = "frente" if flip == -1 else mirar
    efecto_svg = _svg_efecto_actor(efecto)

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-160 -290 320 430" '
        f'style="overflow:visible;width:100%;height:100%;display:block;" {opacity_attr}>'
        f'{aura_svg}'
        f'<g transform="scale({flip}, 1)">'
        f'{capa_svg}'
        f'{_svg_pelo_atras(pelo_estilo, pelo_color)}'
        f'<path d="M -74 128 L -72 -6 Q -70 -58 0 -62 Q 70 -58 72 -6 L 74 128 Q 74 134 62 134 L -62 134 Q -74 134 -74 128 Z" fill="{ropa_color}" stroke="{STROKE}" stroke-width="9" stroke-linejoin="round"/>'
        f'{_svg_ropa_detalles(ropa_tipo, ropa_sec, ropa_color)}'
        f'<rect x="-23" y="-92" width="46" height="54" rx="16" fill="{piel_osc}" stroke="{STROKE}" stroke-width="8"/>'
        f'<circle cx="{-rx_head}" cy="-128" r="16" fill="{piel}" stroke="{STROKE}" stroke-width="8"/>'
        f'<circle cx="{rx_head}" cy="-128" r="16" fill="{piel}" stroke="{STROKE}" stroke-width="8"/>'
        f'<ellipse cx="0" cy="-136" rx="{rx_head}" ry="{ry_head}" fill="{piel}" stroke="{STROKE}" stroke-width="9"/>'
        '<ellipse cx="-38" cy="-118" rx="11" ry="6" fill="#F43F5E" opacity="0.22"/>'
        '<ellipse cx="38" cy="-118" rx="11" ry="6" fill="#F43F5E" opacity="0.22"/>'
        f'<path d="M -2 -128 Q 6 -116 -2 -112" fill="none" stroke="{_darken(piel,0.72)}" stroke-width="5" stroke-linecap="round"/>'
        f'{_svg_barba(barba, pelo_color)}'
        f'{_svg_ojos(ojos_tipo, emocion, mirar_ojos)}'
        f'{_svg_boca(emocion, hablando)}'
        f'{_svg_pelo_frente(pelo_estilo, pelo_color)}'
        f'{_svg_accesorio_cabeza(acc_cabeza)}'
        f'{_svg_brazos(pose, ropa_color, piel, prop_mano)}'
        '</g>'
        f'{efecto_svg}'
        '</svg>'
    )


def _render_escenario_svg(escenario, c_floor):
    e = (escenario or "sunburst").lower().strip()
    if e == "mar":
        return (
            '<svg class="scenery" viewBox="0 0 1080 1920" preserveAspectRatio="none">'
            '<circle cx="540" cy="700" r="185" fill="#FEF08A" opacity="0.32"/>'
            '<circle cx="540" cy="700" r="135" fill="#FDE047" opacity="0.55"/>'
            '<g class="wave-slow">'
            f'<path d="M -120 1240 Q 120 1190 360 1240 T 840 1240 T 1320 1240 L 1320 1920 L -120 1920 Z" fill="#0284C7" stroke="{STROKE}" stroke-width="8"/>'
            '</g>'
            '<g class="wave-fast">'
            f'<path d="M -120 1350 Q 140 1298 380 1350 T 880 1350 T 1320 1350 L 1320 1920 L -120 1920 Z" fill="#0369A1" stroke="{STROKE}" stroke-width="8"/>'
            '</g>'
            '<rect x="0" y="1450" width="1080" height="470" fill="#075985"/>'
            '</svg>'
        )
    if e == "tormenta":
        return (
            '<svg class="scenery" viewBox="0 0 1080 1920" preserveAspectRatio="none">'
            f'<g fill="#1E293B" stroke="{STROKE}" stroke-width="8">'
            '<circle cx="220" cy="390" r="110"/><circle cx="380" cy="350" r="130"/>'
            '<circle cx="620" cy="360" r="120"/><circle cx="840" cy="380" r="125"/>'
            '</g>'
            f'<polygon class="lightning-flash" points="560,360 470,680 545,680 460,1040 650,620 555,620" fill="#FDE047" stroke="{STROKE}" stroke-width="7"/>'
            '<g class="wave-fast">'
            f'<path d="M -120 1310 Q 120 1240 360 1310 T 840 1310 T 1320 1310 L 1320 1920 L -120 1920 Z" fill="#0F172A" stroke="{STROKE}" stroke-width="8"/>'
            '</g>'
            '<rect x="0" y="1445" width="1080" height="475" fill="#020617"/>'
            '</svg>'
        )
    if e == "cueva":
        return (
            '<svg class="scenery" viewBox="0 0 1080 1920" preserveAspectRatio="none">'
            f'<path d="M 0 0 L 1080 0 L 1080 1920 L 0 1920 Z M 540 360 C 200 360 95 660 125 1440 L 955 1440 C 985 660 880 360 540 360 Z" fill="#1C1917" fill-rule="evenodd" stroke="{STROKE}" stroke-width="8"/>'
            f'<rect x="0" y="1420" width="1080" height="500" fill="#292524" stroke="{STROKE}" stroke-width="8"/>'
            '</svg>'
        )
    if e == "bosque_isla":
        return (
            '<svg class="scenery" viewBox="0 0 1080 1920" preserveAspectRatio="none">'
            f'<path d="M -60 1380 Q 260 1080 560 1240 Q 860 1050 1160 1380 L 1160 1920 L -60 1920 Z" fill="#16A34A" stroke="{STROKE}" stroke-width="8"/>'
            '<g class="sway-slow" style="transform-origin:140px 1260px;">'
            '<path d="M 140 1260 Q 115 920 180 650" fill="none" stroke="#78350F" stroke-width="34" stroke-linecap="round"/>'
            f'<path d="M 180 650 Q 60 610 10 710 Q 110 660 180 650 Z" fill="#15803D" stroke="{STROKE}" stroke-width="6"/>'
            f'<path d="M 180 650 Q 260 570 360 650 Q 250 650 180 650 Z" fill="#22C55E" stroke="{STROKE}" stroke-width="6"/>'
            f'<path d="M 180 650 Q 120 530 220 500 Q 200 590 180 650 Z" fill="#16A34A" stroke="{STROKE}" stroke-width="6"/>'
            '</g>'
            f'<rect x="0" y="1425" width="1080" height="495" fill="#EAB308" stroke="{STROKE}" stroke-width="8"/>'
            '</svg>'
        )
    if e == "palacio":
        return (
            '<svg class="scenery" viewBox="0 0 1080 1920" preserveAspectRatio="none">'
            f'<rect x="70" y="290" width="96" height="1140" fill="#E7E5E4" stroke="{STROKE}" stroke-width="8"/>'
            f'<rect x="52" y="270" width="132" height="36" rx="8" fill="#D6D3D1" stroke="{STROKE}" stroke-width="7"/>'
            f'<rect x="914" y="290" width="96" height="1140" fill="#E7E5E4" stroke="{STROKE}" stroke-width="8"/>'
            f'<rect x="896" y="270" width="132" height="36" rx="8" fill="#D6D3D1" stroke="{STROKE}" stroke-width="7"/>'
            f'<rect x="0" y="1425" width="1080" height="495" fill="#78350F" stroke="{STROKE}" stroke-width="8"/>'
            '<line x1="0" y1="1495" x2="1080" y2="1495" stroke="#92400E" stroke-width="6"/>'
            '</svg>'
        )
    if e == "inframundo":
        return (
            '<svg class="scenery" viewBox="0 0 1080 1920" preserveAspectRatio="none">'
            f'<polygon points="0,1420 120,620 260,940 340,720 420,1420" fill="#1E1B4B" stroke="{STROKE}" stroke-width="8"/>'
            f'<polygon points="1080,1420 960,590 830,900 720,760 660,1420" fill="#1E1B4B" stroke="{STROKE}" stroke-width="8"/>'
            f'<rect x="0" y="1385" width="1080" height="535" fill="#0F172A" stroke="{STROKE}" stroke-width="8"/>'
            '<path class="wave-slow" d="M -80 1420 Q 180 1380 420 1420 T 940 1420 T 1260 1420 L 1260 1475 L -80 1475 Z" fill="#10B981" opacity="0.45"/>'
            '</svg>'
        )
    if e == "ciudad":
        return (
            '<svg class="scenery" viewBox="0 0 1080 1920" preserveAspectRatio="none">'
            f'<g fill="#1E293B" stroke="{STROKE}" stroke-width="7">'
            '<rect x="30" y="880" width="150" height="580"/>'
            '<rect x="200" y="700" width="170" height="760"/>'
            '<rect x="400" y="960" width="150" height="500"/>'
            '<rect x="590" y="740" width="190" height="720"/>'
            '<rect x="820" y="850" width="220" height="610"/>'
            '</g>'
            '<g fill="#FDE047" opacity="0.72">'
            '<rect x="230" y="750" width="28" height="36" rx="4"/><rect x="285" y="750" width="28" height="36" rx="4"/>'
            '<rect x="230" y="820" width="28" height="36" rx="4"/><rect x="630" y="800" width="32" height="40" rx="4"/>'
            '<rect x="700" y="800" width="32" height="40" rx="4"/><rect x="870" y="900" width="32" height="40" rx="4"/>'
            '</g>'
            f'<rect x="0" y="1430" width="1080" height="490" fill="#0F172A" stroke="{STROKE}" stroke-width="8"/>'
            '</svg>'
        )
    if e == "espacio":
        return (
            '<svg class="scenery" viewBox="0 0 1080 1920" preserveAspectRatio="none">'
            f'<circle cx="840" cy="520" r="95" fill="#F97316" stroke="{STROKE}" stroke-width="7"/>'
            '<ellipse cx="840" cy="520" rx="165" ry="30" fill="none" stroke="#FDE047" stroke-width="14" transform="rotate(-14 840 520)"/>'
            f'<ellipse cx="540" cy="1460" rx="680" ry="120" fill="#1E293B" stroke="{STROKE}" stroke-width="8"/>'
            '</svg>'
        )
    if e == "caldero":
        return (
            '<svg class="scenery" viewBox="0 0 1080 1920" preserveAspectRatio="none">'
            f'<rect x="0" y="1425" width="1080" height="495" fill="#2E1065" stroke="{STROKE}" stroke-width="8"/>'
            '<g class="bubble-float">'
            f'<circle cx="510" cy="1120" r="22" fill="#A855F7" opacity="0.55" stroke="{STROKE}" stroke-width="5"/>'
            f'<circle cx="568" cy="1050" r="15" fill="#4ADE80" opacity="0.65" stroke="{STROKE}" stroke-width="4"/>'
            '<circle cx="536" cy="990" r="11" fill="#E879F9" opacity="0.6"/>'
            '</g>'
            f'<ellipse cx="540" cy="1405" rx="165" ry="95" fill="#1E293B" stroke="{STROKE}" stroke-width="9"/>'
            f'<ellipse cx="540" cy="1330" rx="135" ry="30" fill="#4ADE80" stroke="{STROKE}" stroke-width="8"/>'
            '</svg>'
        )
    return (
        '<svg class="scenery" viewBox="0 0 1080 1920" preserveAspectRatio="none">'
        f'<rect x="0" y="1445" width="1080" height="475" fill="{c_floor}" opacity="0.88" stroke="{STROKE}" stroke-width="8"/>'
        '</svg>'
    )


def _render_widget_html(widget):
    if not isinstance(widget, dict):
        return ""
    tipo = (widget.get("tipo") or "ninguno").lower().strip()
    if tipo == "ninguno":
        return ""

    titulo = _esc(widget.get("titulo", ""))
    sub = _esc(widget.get("subtitulo", ""))
    valor = _esc(widget.get("valor", ""))
    try:
        pct = max(0, min(100, int(widget.get("porcentaje") or 60)))
    except Exception:
        pct = 60
    items = [str(x).strip() for x in (widget.get("items") or []) if str(x).strip()][:4]
    estado = (widget.get("estado") or "x").lower().strip()
    activo = bool(widget.get("activo", True))

    sub_red_html = (
        f'<div style="font-size:26px;font-weight:800;color:#DC2626;margin-top:8px;text-transform:uppercase;">{sub}</div>'
        if sub else ""
    )
    sub_slate_html = (
        f'<div style="font-size:24px;font-weight:800;color:#334155;margin-top:4px;">{sub}</div>'
        if sub else ""
    )
    sub_light_html = (
        f'<div style="font-size:22px;font-weight:800;color:#E2E8F0;margin-top:4px;">{sub}</div>'
        if sub else ""
    )

    if tipo == "contador":
        return (
            '<div class="ui-zone"><div class="nb-card nb-pop" style="background:#FFFFFF;min-width:420px;padding:20px 38px;text-align:center;">'
            f'<div style="font-size:66px;font-weight:900;color:#111827;line-height:1;letter-spacing:-1px;">{valor or titulo}</div>'
            f'{sub_red_html}'
            '</div></div>'
        )
    if tipo == "progreso":
        return (
            '<div class="ui-zone"><div class="nb-card nb-pop" style="background:#FFFFFF;width:780px;padding:20px 30px;">'
            '<div style="display:flex;justify-content:space-between;font-size:26px;font-weight:900;color:#111827;margin-bottom:12px;">'
            f'<span>{titulo or "PROGRESO"}</span><span>{pct}%</span></div>'
            f'<div style="height:34px;background:#E2E8F0;border:5px solid {STROKE};border-radius:16px;overflow:hidden;">'
            f'<div class="prog-fill" data-target="{pct}" style="height:100%;width:0%;background:#22C55E;"></div>'
            '</div></div></div>'
        )
    if tipo == "alerta":
        return (
            '<div class="ui-zone"><div class="nb-card nb-pop" style="background:#FEF08A;width:780px;padding:18px 28px;display:flex;align-items:center;gap:20px;">'
            f'<div style="width:66px;height:66px;border-radius:18px;background:#EF4444;border:5px solid {STROKE};display:flex;align-items:center;justify-content:center;font-size:34px;color:#FFF;font-weight:900;flex-shrink:0;">!</div>'
            '<div style="text-align:left;">'
            f'<div style="font-size:30px;font-weight:900;color:#111827;text-transform:uppercase;line-height:1.1;">{titulo}</div>'
            f'{sub_slate_html}'
            '</div></div></div>'
        )
    if tipo == "burbujas" and items:
        chips = []
        for i, txt in enumerate(items[:3]):
            rot = (-4, 3, -2)[i % 3]
            bg = ("#FFFFFF", "#FEF08A", "#BFDBFE")[i % 3]
            chips.append(
                f'<div class="nb-card nb-seq" data-delay="{i * 0.22:.2f}" data-rot="{rot}" '
                f'style="background:{bg};padding:12px 24px;font-size:26px;font-weight:900;color:#111827;">'
                f'{_esc(txt)}</div>'
            )
        return f'<div class="ui-zone" style="flex-wrap:wrap;gap:18px;padding:0 60px;">{"".join(chips)}</div>'
    if tipo == "lista_x" and items:
        cards = []
        for i, txt in enumerate(items[:4]):
            mark = "&#10006;" if estado == "x" else "&#10004;"
            mark_col = "#EF4444" if estado == "x" else "#16A34A"
            cards.append(
                f'<div class="nb-card nb-seq" data-delay="{i * 0.2:.2f}" data-rot="0" style="background:#FFFFFF;padding:14px 22px;position:relative;min-width:170px;text-align:center;">'
                f'<div style="font-size:24px;font-weight:900;color:#111827;">{_esc(txt)}</div>'
                f'<div style="position:absolute;top:-16px;right:-14px;width:42px;height:42px;border-radius:50%;background:{mark_col};border:4px solid {STROKE};color:#FFF;font-size:24px;font-weight:900;display:flex;align-items:center;justify-content:center;">{mark}</div>'
                '</div>'
            )
        return f'<div class="ui-zone" style="flex-wrap:wrap;gap:22px;padding:0 45px;">{"".join(cards)}</div>'
    if tipo == "comparacion":
        return (
            '<div class="ui-zone" style="gap:20px;">'
            '<div class="nb-card nb-pop" style="background:#FECACA;padding:18px 28px;min-width:290px;text-align:center;">'
            f'<div style="font-size:32px;font-weight:900;color:#7F1D1D;">{titulo or "ANTES"}</div></div>'
            f'<div style="font-size:34px;font-weight:900;color:#FDE047;-webkit-text-stroke:3px {STROKE};">VS</div>'
            '<div class="nb-card nb-pop" style="background:#BBF7D0;padding:18px 28px;min-width:290px;text-align:center;">'
            f'<div style="font-size:32px;font-weight:900;color:#14532D;">{sub or "DESPUÉS"}</div></div>'
            '</div>'
        )
    if tipo == "switch":
        knob_pos = "right:8px;" if activo else "left:8px;"
        track_bg = "#22C55E" if activo else "#94A3B8"
        return (
            '<div class="ui-zone"><div class="nb-card nb-pop" style="background:#FFFFFF;padding:16px 28px;display:flex;align-items:center;gap:24px;">'
            f'<span style="font-size:30px;font-weight:900;color:#111827;text-transform:uppercase;">{titulo or "MODO"}</span>'
            f'<div style="width:112px;height:56px;border-radius:30px;background:{track_bg};border:5px solid {STROKE};position:relative;">'
            f'<div style="width:38px;height:38px;border-radius:50%;background:#FFFFFF;border:4px solid {STROKE};position:absolute;top:4px;{knob_pos}"></div>'
            '</div></div></div>'
        )
    if tipo == "poster":
        return (
            '<div class="ui-zone"><div class="nb-card nb-pop" style="background:#111827;color:#FFFFFF;padding:18px 34px;text-align:center;border-color:#FDE047;">'
            f'<div style="font-size:40px;font-weight:900;color:#FDE047;letter-spacing:1px;">{titulo}</div>'
            f'{sub_light_html}'
            '</div></div>'
        )
    return ""


def _posicionar_actores(actores_cfg, elenco_map):
    if not actores_cfg:
        return ""
    lista = actores_cfg[:3]
    n = len(lista)
    escala_map = {"pequeno": 1.15, "normal": 1.48, "grande": 1.78, "gigante": 2.18}
    slot_html = []

    for i, item in enumerate(lista):
        aid = item.get("id", "")
        perfil = elenco_map.get(aid)
        if not perfil:
            continue
        pos = (item.get("posicion") or "").lower().strip()
        esc_nom = (item.get("escala") or "normal").lower().strip()
        escala = escala_map.get(esc_nom, 1.48)

        if pos == "izquierda":
            cx, bot_y, z = 285, 1458, 12
        elif pos == "derecha":
            cx, bot_y, z = 795, 1458, 12
        elif pos == "fondo_izq":
            cx, bot_y, z = 310, 1385, 6
        elif pos == "fondo_der":
            cx, bot_y, z = 740, 1385, 6
        elif pos == "fondo_centro":
            cx, bot_y, z = 540, 1390, 5
        elif pos == "centro":
            cx, bot_y, z = 540, 1458, 14
        else:
            if n == 1:
                cx, bot_y, z = 540, 1458, 14
                if esc_nom == "normal":
                    escala = 1.66
            elif n == 2:
                cx, bot_y, z = (285, 1458, 12) if i == 0 else (795, 1458, 12)
                if esc_nom == "normal":
                    escala = 1.40
            else:
                cx, bot_y, z = ((210, 1448, 10), (540, 1458, 14), (870, 1448, 10))[i]
                if esc_nom == "normal":
                    escala = 1.15 if i != 1 else 1.28

        w = int(320 * escala)
        h = int(430 * escala)
        left = int(cx - w / 2)
        top = int(bot_y - h)
        svg = render_actor_svg(perfil, item, i)
        phase = f"{i * 1.35:.2f}"
        talking = "1" if item.get("hablando") else "0"
        slot_html.append(
            f'<div class="actor-slot" data-phase="{phase}" data-talking="{talking}" '
            f'style="left:{left}px;top:{top}px;width:{w}px;height:{h}px;z-index:{z};">'
            f'{svg}</div>'
        )
    return "".join(slot_html)


def _construir_chunks_subtitulos(texto, dur_voz_seg, palabras_tiempo=None, palabras_clave=None):
    palabras = [p for p in (texto or "").strip().split() if p]
    if not palabras:
        return []

    tiempos = []
    if palabras_tiempo and len(palabras_tiempo) >= max(1, int(len(palabras) * 0.7)):
        for i, p in enumerate(palabras):
            if i < len(palabras_tiempo):
                tiempos.append((p, float(palabras_tiempo[i]["start"]), float(palabras_tiempo[i]["end"])))
            else:
                prev_end = tiempos[-1][2] if tiempos else 0.0
                tiempos.append((p, prev_end, prev_end + 0.22))
    else:
        pesos = [max(2, len(re.sub(r"\W", "", p))) for p in palabras]
        total_peso = float(sum(pesos)) or 1.0
        cur = 0.0
        for p, w in zip(palabras, pesos):
            d = (w / total_peso) * max(0.8, dur_voz_seg)
            tiempos.append((p, cur, cur + d))
            cur += d

    claves_norm = {
        re.sub(r"[^a-záéíóúñ0-9]", "", str(k).lower())
        for k in (palabras_clave or [])
        if str(k).strip()
    }

    grupos = []
    chunk_size = 4
    for i in range(0, len(tiempos), chunk_size):
        sub = tiempos[i : i + chunk_size]
        grupos.append({
            "start": round(sub[0][1], 3),
            "end": round(sub[-1][2], 3),
            "words": [
                {
                    "text": w[0],
                    "start": round(w[1], 3),
                    "end": round(w[2], 3),
                    "key": re.sub(r"[^a-záéíóúñ0-9]", "", w[0].lower()) in claves_norm,
                }
                for w in sub
            ],
        })
    return grupos


def generar_html_plano(
    plano,
    elenco_map,
    dur_voz_seg,
    dur_total_seg,
    palabras_tiempo=None,
    svg_fondo_extra="",
    marca_agua="",
):
    tema_color = (plano.get("tema_color") or "azul").lower().strip()
    pal = PALETAS_FONDO.get(tema_color, PALETAS_FONDO["azul"])
    escenario = plano.get("escenario", "sunburst")
    particulas = (plano.get("particulas") or "estrellas").lower().strip()
    etiqueta = _esc(plano.get("etiqueta_tiempo", "").upper())
    widget_html = _render_widget_html(plano.get("widget"))
    actores_html = _posicionar_actores(plano.get("actores") or [], elenco_map)
    escenario_svg = _render_escenario_svg(escenario, pal["floor"])

    extra_clean = limpiar_svg_fondo_extra(svg_fondo_extra)
    extra_html = ""
    if extra_clean:
        extra_top = 425 if widget_html else 330
        extra_html = f'<div class="hybrid-extra" style="top:{extra_top}px;">{extra_clean}</div>'

    sub_grupos = _construir_chunks_subtitulos(
        plano.get("texto", ""),
        dur_voz_seg,
        palabras_tiempo=palabras_tiempo,
        palabras_clave=plano.get("palabras_clave"),
    )

    title_html = (
        f'<div class="title-wrap"><div class="title-pill" id="titlePill">{etiqueta}</div></div>'
        if etiqueta else ""
    )
    wm_html = f'<div class="watermark">{_esc(marca_agua)}</div>' if marca_agua else ""

    datos_js = json.dumps({
        "dur": round(dur_total_seg, 3),
        "durVoz": round(dur_voz_seg, 3),
        "particulas": particulas,
        "subs": sub_grupos,
    }, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    background: {pal["c1"]};
    font-family: 'Montserrat', 'Rubik', 'Arial Black', 'Liberation Sans', 'DejaVu Sans', sans-serif;
  }}
  .stage {{
    position: relative;
    width: 1080px;
    height: 1920px;
    overflow: hidden;
    background: radial-gradient(circle at 50% 44%, {pal["c2"]} 0%, {pal["c1"]} 68%, {pal["floor"]} 100%);
  }}
  .sunburst {{
    position: absolute;
    left: -560px;
    top: -140px;
    width: 2200px;
    height: 2200px;
    background: repeating-conic-gradient(
      from 0deg,
      {pal["ray"]} 0deg 15deg,
      transparent 15deg 30deg
    );
    transform-origin: center center;
    pointer-events: none;
  }}
  .dots-overlay {{
    position: absolute;
    inset: 0;
    background-image: radial-gradient(rgba(255,255,255,0.08) 3px, transparent 3px);
    background-size: 46px 46px;
    pointer-events: none;
  }}
  .scenery {{
    position: absolute;
    left: 0;
    top: 0;
    width: 1080px;
    height: 1920px;
    pointer-events: none;
    z-index: 2;
  }}
  .particles {{
    position: absolute;
    inset: 0;
    width: 1080px;
    height: 1920px;
    pointer-events: none;
    z-index: 3;
    overflow: hidden;
  }}
  .hybrid-extra {{
    position: absolute;
    left: 140px;
    width: 800px;
    height: 520px;
    z-index: 4;
    display: flex;
    align-items: center;
    justify-content: center;
    transform-origin: center center;
    pointer-events: none;
  }}
  .actor-slot {{
    position: absolute;
    transform-origin: center bottom;
    will-change: transform;
  }}
  .title-wrap {{
    position: absolute;
    top: 96px;
    left: 0;
    width: 1080px;
    display: flex;
    justify-content: center;
    z-index: 30;
  }}
  .title-pill {{
    background: #FFD22A;
    color: #111827;
    font-size: 44px;
    font-weight: 900;
    letter-spacing: 1px;
    text-transform: uppercase;
    padding: 14px 40px;
    border-radius: 22px;
    border: 6px solid {STROKE};
    box-shadow: 0 9px 0 {STROKE};
    transform-origin: center center;
  }}
  .ui-zone {{
    position: absolute;
    top: 232px;
    left: 0;
    width: 1080px;
    min-height: 140px;
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 28;
  }}
  .nb-card {{
    border: 6px solid {STROKE};
    border-radius: 22px;
    box-shadow: 0 9px 0 {STROKE};
    transform-origin: center center;
  }}
  .subtitle-zone {{
    position: absolute;
    top: 1495px;
    left: 55px;
    width: 970px;
    min-height: 215px;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    z-index: 40;
  }}
  .subtitle-line {{
    font-size: 62px;
    font-weight: 900;
    line-height: 1.18;
    text-transform: uppercase;
    color: #FFFFFF;
    letter-spacing: 0.5px;
    text-shadow:
      -5px -5px 0 {STROKE},
       5px -5px 0 {STROKE},
      -5px  5px 0 {STROKE},
       5px  5px 0 {STROKE},
       0px  8px 0 {STROKE};
  }}
  .subtitle-word {{
    display: inline-block;
    margin: 0 9px;
    transform-origin: center center;
  }}
  .subtitle-word.active, .subtitle-word.key {{
    color: #FFD22A;
  }}
  .watermark {{
    position: absolute;
    bottom: 48px;
    left: 0;
    width: 1080px;
    text-align: center;
    font-size: 26px;
    font-weight: 800;
    color: rgba(255,255,255,0.62);
    letter-spacing: 2px;
    z-index: 45;
  }}
  .p-dot {{
    position: absolute;
    will-change: transform;
  }}
</style>
</head>
<body>
<div class="stage">
  <div class="sunburst" id="sunburst"></div>
  <div class="dots-overlay"></div>
  {escenario_svg}
  <div class="particles" id="particles"></div>
  {extra_html}
  {actores_html}
  {title_html}
  {widget_html}
  <div class="subtitle-zone"><div class="subtitle-line" id="subLine"></div></div>
  {wm_html}
</div>
<script>
const DATA = {datos_js};
const particlesEl = document.getElementById('particles');
const sunburstEl = document.getElementById('sunburst');
const titleEl = document.getElementById('titlePill');
const subLineEl = document.getElementById('subLine');
const hybridEl = document.querySelector('.hybrid-extra');
const actors = Array.from(document.querySelectorAll('.actor-slot'));
const popCards = Array.from(document.querySelectorAll('.nb-pop'));
const seqCards = Array.from(document.querySelectorAll('.nb-seq'));
const progFills = Array.from(document.querySelectorAll('.prog-fill'));

let seed = 1337;
function rand() {{
  seed = (seed * 16807) % 2147483647;
  return (seed - 1) / 2147483646;
}}

const pNodes = [];
const pType = DATA.particulas;
if (pType && pType !== 'ninguna') {{
  const count = pType === 'lluvia' ? 30 : 20;
  const confColors = ['#FFD22A', '#EF4444', '#22C55E', '#38BDF8', '#EC4899', '#FFFFFF'];
  for (let i = 0; i < count; i++) {{
    const el = document.createElement('div');
    el.className = 'p-dot';
    const x0 = rand() * 1080;
    const y0 = rand() * 1700;
    const speed = 75 + rand() * 140;
    const size = 14 + rand() * 20;
    const rot0 = rand() * 360;
    if (pType === 'confeti') {{
      el.style.width = size + 'px';
      el.style.height = (size * 0.48) + 'px';
      el.style.background = confColors[i % confColors.length];
      el.style.border = '3px solid #111827';
      el.style.borderRadius = '3px';
    }} else if (pType === 'billetes') {{
      el.style.width = '54px';
      el.style.height = '28px';
      el.style.background = '#4ADE80';
      el.style.border = '3px solid #111827';
      el.style.borderRadius = '4px';
    }} else if (pType === 'lluvia') {{
      el.style.width = '4px';
      el.style.height = '44px';
      el.style.background = 'rgba(224,242,254,0.55)';
      el.style.borderRadius = '4px';
    }} else if (pType === 'burbujas' || pType === 'almas') {{
      el.style.width = size + 'px';
      el.style.height = size + 'px';
      el.style.borderRadius = '50%';
      el.style.background = pType === 'almas' ? 'rgba(110,231,183,0.45)' : 'rgba(255,255,255,0.28)';
      el.style.border = '3px solid rgba(255,255,255,0.65)';
    }} else if (pType === 'chispas') {{
      el.style.width = (size * 0.65) + 'px';
      el.style.height = (size * 0.65) + 'px';
      el.style.borderRadius = '50%';
      el.style.background = i % 2 ? '#FDE047' : '#FB923C';
    }} else if (pType === 'corazones') {{
      el.textContent = '❤';
      el.style.fontSize = (size + 12) + 'px';
      el.style.color = i % 2 ? '#EF4444' : '#EC4899';
    }} else if (pType === 'hojas') {{
      el.style.width = (size + 8) + 'px';
      el.style.height = (size * 0.55) + 'px';
      el.style.borderRadius = '50% 0 50% 0';
      el.style.background = i % 2 ? '#4ADE80' : '#F59E0B';
      el.style.border = '2px solid #111827';
    }} else if (pType === 'nieve') {{
      el.style.width = (size * 0.6) + 'px';
      el.style.height = (size * 0.6) + 'px';
      el.style.borderRadius = '50%';
      el.style.background = '#FFFFFF';
      el.style.opacity = '0.82';
    }} else {{
      el.textContent = '✦';
      el.style.fontSize = (size + 10) + 'px';
      el.style.color = i % 3 === 0 ? '#FFD22A' : 'rgba(255,255,255,0.85)';
    }}
    particlesEl.appendChild(el);
    pNodes.push({{ el, x0, y0, speed, rot0, drift: (rand() - 0.5) * 45 }});
  }}
}}

function easeOutBack(x) {{
  const t = Math.max(0, Math.min(1, x));
  const c1 = 1.70158;
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}}

let lastSubKey = '';

window.__renderAt = function(t) {{
  if (sunburstEl) {{
    sunburstEl.style.transform = `rotate(${{(t * 14).toFixed(2)}}deg)`;
  }}

  const rises = (pType === 'burbujas' || pType === 'chispas' || pType === 'almas' || pType === 'corazones');
  for (let i = 0; i < pNodes.length; i++) {{
    const p = pNodes[i];
    if (pType === 'estrellas') {{
      const s = 0.65 + 0.45 * Math.sin(t * 3.5 + i);
      p.el.style.transform = `translate(${{p.x0.toFixed(1)}}px, ${{p.y0.toFixed(1)}}px) scale(${{s.toFixed(2)}})`;
      p.el.style.opacity = (0.45 + 0.5 * Math.abs(Math.sin(t * 2.2 + i))).toFixed(2);
    }} else if (rises) {{
      const y = ((p.y0 - t * p.speed) % 1920 + 1920) % 1920 - 80;
      const x = p.x0 + Math.sin(t * 2.1 + i) * 28;
      p.el.style.transform = `translate(${{x.toFixed(1)}}px, ${{y.toFixed(1)}}px)`;
    }} else if (pType === 'lluvia') {{
      const y = ((p.y0 + t * p.speed * 5.2) % 1920) - 60;
      const x = ((p.x0 - t * 90) % 1080 + 1080) % 1080;
      p.el.style.transform = `translate(${{x.toFixed(1)}}px, ${{y.toFixed(1)}}px) rotate(12deg)`;
    }} else {{
      const y = ((p.y0 + t * p.speed * 1.65) % 1920) - 60;
      const x = p.x0 + Math.sin(t * 1.8 + i) * p.drift;
      const r = p.rot0 + t * 95 * (i % 2 ? 1 : -1);
      p.el.style.transform = `translate(${{x.toFixed(1)}}px, ${{y.toFixed(1)}}px) rotate(${{r.toFixed(1)}}deg)`;
    }}
  }}

  document.querySelectorAll('.wave-slow').forEach(el => {{
    el.style.transform = `translate(${{(Math.sin(t * 1.6) * 26).toFixed(1)}}px, 0px)`;
  }});
  document.querySelectorAll('.wave-fast').forEach(el => {{
    el.style.transform = `translate(${{(Math.cos(t * 2.4) * 34).toFixed(1)}}px, ${{(Math.sin(t * 3.1) * 10).toFixed(1)}}px)`;
  }});
  document.querySelectorAll('.sway-slow').forEach(el => {{
    el.style.transform = `rotate(${{(Math.sin(t * 1.5) * 3.2).toFixed(2)}}deg)`;
  }});
  document.querySelectorAll('.lightning-flash').forEach(el => {{
    const flash = (t % 1.45) < 0.16 ? 1 : ((t % 1.45) < 0.28 ? 0.3 : 0.08);
    el.style.opacity = flash.toFixed(2);
  }});
  document.querySelectorAll('.bubble-float').forEach(el => {{
    el.style.transform = `translate(0px, ${{(Math.sin(t * 2.8) * 14).toFixed(1)}}px)`;
  }});

  if (hybridEl) {{
    const sc = easeOutBack(t / 0.36);
    const dy = Math.sin(t * 2.4) * 10;
    hybridEl.style.transform = `translate(0px, ${{dy.toFixed(1)}}px) scale(${{sc.toFixed(3)}})`;
  }}

  if (titleEl) {{
    const sc = easeOutBack(t / 0.28);
    titleEl.style.transform = `scale(${{sc.toFixed(3)}})`;
  }}

  popCards.forEach(card => {{
    const sc = easeOutBack(Math.max(0, t - 0.08) / 0.30);
    card.style.transform = `scale(${{sc.toFixed(3)}})`;
  }});
  seqCards.forEach(card => {{
    const d = parseFloat(card.getAttribute('data-delay') || '0');
    const rot = parseFloat(card.getAttribute('data-rot') || '0');
    const sc = easeOutBack(Math.max(0, t - d) / 0.28);
    card.style.opacity = sc > 0.05 ? '1' : '0';
    card.style.transform = `rotate(${{rot}}deg) scale(${{sc.toFixed(3)}})`;
  }});
  progFills.forEach(bar => {{
    const target = parseFloat(bar.getAttribute('data-target') || '50');
    const pct = target * Math.min(1, t / Math.max(0.6, DATA.durVoz * 0.72));
    bar.style.width = `${{pct.toFixed(1)}}%`;
  }});

  actors.forEach((slot, idx) => {{
    const phase = parseFloat(slot.getAttribute('data-phase') || '0');
    const talking = slot.getAttribute('data-talking') === '1';
    const enter = easeOutBack(Math.max(0, t - idx * 0.07) / 0.32);
    const bob = Math.sin(t * 3.1 + phase) * 8;
    const tilt = Math.sin(t * 1.9 + phase) * 1.6;
    slot.style.transform = `translate(0px, ${{bob.toFixed(1)}}px) rotate(${{tilt.toFixed(2)}}deg) scale(${{enter.toFixed(3)}})`;

    const cycle = (t + phase) % 3.1;
    const isBlink = cycle > 2.94;
    const openEl = slot.querySelector('.eye-open');
    const blinkEl = slot.querySelector('.eye-blink');
    if (openEl && blinkEl) {{
      openEl.style.display = isBlink ? 'none' : 'inline';
      blinkEl.style.display = isBlink ? 'inline' : 'none';
    }}

    if (talking) {{
      const mouthOpen = t < DATA.durVoz && Math.sin(t * 15.0 + phase) > 0.05;
      const mBase = slot.querySelector('.mouth-base');
      const mTalk = slot.querySelector('.mouth-talk');
      if (mBase && mTalk) {{
        mBase.style.display = mouthOpen ? 'none' : 'inline';
        mTalk.style.display = mouthOpen ? 'inline' : 'none';
      }}
    }}
  }});

  let grp = DATA.subs.find(g => t >= g.start && t <= g.end + 0.14);
  if (!grp && DATA.subs.length) {{
    grp = t < DATA.subs[0].start ? DATA.subs[0] : DATA.subs[DATA.subs.length - 1];
  }}
  if (grp) {{
    let activeIdx = grp.words.findIndex(w => t >= w.start && t <= w.end + 0.05);
    if (activeIdx === -1 && t >= grp.end) activeIdx = grp.words.length - 1;
    const key = grp.start + '_' + activeIdx;
    if (key !== lastSubKey) {{
      lastSubKey = key;
      subLineEl.innerHTML = grp.words.map((w, wi) => {{
        const cls = ['subtitle-word'];
        if (wi === activeIdx) cls.push('active');
        else if (w.key) cls.push('key');
        const sc = wi === activeIdx ? 'transform:scale(1.1);' : '';
        return `<span class="${{cls.join(' ')}}" style="${{sc}}">${{w.text.replace(/&/g,'&amp;').replace(/</g,'&lt;')}}</span>`;
      }}).join(' ');
    }}
  }}
}};

window.__renderAt(0.0);
</script>
</body>
</html>
"""


def _grabar_html_en_pagina(page, html_completo, dur_seg, salida_mp4, trabajo, idx):
    html_path = os.path.join(trabajo, f"escena_{idx}.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_completo)

    page.goto(Path(html_path).as_uri(), wait_until="load", timeout=20000)
    page.evaluate("() => window.__renderAt && window.__renderAt(0.0)")

    total_frames = max(1, int(round(dur_seg * FPS)))
    cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-framerate", str(FPS),
        "-i", "-",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        salida_mp4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for frame_i in range(total_frames):
            t = frame_i / float(FPS)
            page.evaluate("(ts) => window.__renderAt(ts)", t)
            jpg = page.screenshot(type="jpeg", quality=88, timeout=15000)
            proc.stdin.write(jpg)
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="ignore")
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg falló en escena {idx}: {stderr[-400:]}")
    finally:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
        if proc.poll() is None:
            proc.kill()


def grabar_escenas_batch(items_render, trabajo):
    """items_render: lista de dicts {idx, html, dur, salida_mp4}."""
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
        )
        try:
            ctx = browser.new_context(viewport={"width": ANCHO, "height": ALTO}, device_scale_factor=1)
            page = ctx.new_page()
            for item in items_render:
                _grabar_html_en_pagina(
                    page,
                    item["html"],
                    item["dur"],
                    item["salida_mp4"],
                    trabajo,
                    item["idx"],
                )
        finally:
            browser.close()


# Compatibilidad con llamadas anteriores
def envolver_html_escena(html_fragmento, etiqueta, texto_sub, dur_voz_seg, marca_agua=""):
    plano_dummy = {
        "etiqueta_tiempo": etiqueta,
        "texto": texto_sub,
        "tema_color": "azul",
        "escenario": "sunburst",
        "particulas": "estrellas",
        "actores": [],
        "widget": {"tipo": "ninguno"},
    }
    return generar_html_plano(
        plano=plano_dummy,
        elenco_map={},
        dur_voz_seg=dur_voz_seg,
        dur_total_seg=dur_voz_seg + 0.25,
        svg_fondo_extra=html_fragmento,
        marca_agua=marca_agua,
    )


def grabar_escena_html(html_completo, dur_seg, salida_mp4, trabajo, idx):
    grabar_escenas_batch([{"idx": idx, "html": html_completo, "dur": dur_seg, "salida_mp4": salida_mp4}], trabajo)
