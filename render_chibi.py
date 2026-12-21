#!/usr/bin/env python3
"""
Motor completo estilo chibi/vector 2D (1080x1920):
- Pastilla superior inclinada (simple o doble) + tarjeta lateral opcional
- 10 arquetipos de escena (trigo, mar_barcos, niebla_dialogo, silueta_flechas,
  batalla_fuego, lluvia, pesadilla, amanecer_x, mapa_ruta, cta_cartas)
- Rig SVG chibi parametrizable (pelo, ropa, expresion, prop, cicatriz, sudor)
- Subtitulos estilo karaoke (2 palabras, palabra activa en amarillo)
- Barra de progreso inferior sincronizada
- Voz con edge-tts + SFX sinteticos (whoosh, pop, stamp) + Playwright + FFmpeg

Uso:
  python render_chibi.py --solo-html      # Solo genera preview_chibi.html
  python render_chibi.py                  # Renderiza demo a salida_chibi.mp4
  python render_chibi.py --json mi_guion.json --salida mi_short.mp4 --fps 24
"""

import argparse
import asyncio
import html as html_lib
import json
import math
import random
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

W, H = 1080, 1920
VOICE_DEFAULT = "es-MX-JorgeNeural"

# ---------------- GUION DEMO (edita aqui o pasa --json archivo.json) ----------------
GUION_DEMO = {
    "escenas": [
        {
            "tipo": "trigo",
            "pill": "EL NIÑO QUE MÁS ODIABA",
            "pill_color": "dorado",
            "personajes": [
                {"pelo": "coleta", "pelo_color": "#F2C96B", "ropa_color": "#DFD7C8",
                 "expresion": "sereno", "cicatriz": True, "barba": "chivo", "x": 50}
            ],
            "narracion": "¿Cómo el niño que más odiaba en el mundo terminó viviendo en paz?",
            "sfx": "whoosh",
        },
        {
            "tipo": "mar_barcos",
            "pill": "SU PADRE: EL GUERRERO",
            "pill_color": "azul",
            "personajes": [
                {"pelo": "barba_thors", "pelo_color": "#1E1916", "ropa_color": "#8E9396",
                 "expresion": "sereno", "prop": "espada", "x": 50}
            ],
            "narracion": "Su padre era un guerrero legendario que un día lo dejó todo atrás.",
            "sfx": "whoosh",
        },
        {
            "tipo": "niebla_dialogo",
            "pill": None,
            "globo_lineas": [
                {"texto": "NO TIENES ENEMIGOS.", "rojo": False},
                {"texto": "NADIE TIENE ENEMIGOS.", "rojo": False},
                {"texto": "NO HAY NADIE A QUIEN", "rojo": True},
                {"texto": "DEBAS LASTIMAR.", "rojo": True},
            ],
            "narracion": "Y antes de partir le dejó una lección: no tienes enemigos, nadie tiene enemigos.",
            "sfx": "pop",
        },
        {
            "tipo": "silueta_flechas",
            "pill": "LLUVIA DE FLECHAS",
            "pill_color": "rojo",
            "narracion": "Pero lo emboscaron sin piedad delante de los ojos de su hijo.",
            "sfx": "stamp",
        },
        {
            "tipo": "batalla_fuego",
            "pill": "¡VENGANZA!",
            "pill_color": "rojo",
            "badge_lateral": "11 AÑOS\nPELEANDO POR ÉL",
            "personajes": [
                {"pelo": "picos", "pelo_color": "#F2C96B", "ropa_color": "#A68463",
                 "cuello_piel": True, "expresion": "rabia", "prop": "dagas", "x": 50}
            ],
            "narracion": "El niño hizo lo contrario: juró venganza y peleó once largos años.",
            "sfx": "whoosh",
        },
        {
            "tipo": "lluvia",
            "pill": "SIN PROPÓSITO",
            "pill_color": "oscuro",
            "personajes": [
                {"pelo": "picos", "pelo_color": "#F2C96B", "ropa_color": "#A68463",
                 "cuello_piel": True, "expresion": "triste", "x": 50}
            ],
            "narracion": "Hasta que perdió su objetivo y se quedó completamente vacío.",
            "sfx": "whoosh",
        },
        {
            "tipo": "pesadilla",
            "pill": "PESADILLAS CADA NOCHE",
            "pill_color": "oscuro",
            "personajes": [
                {"pelo": "largo_esclavo", "pelo_color": "#9B9876", "ropa_color": "#CFC8B8",
                 "expresion": "cerrados", "sudor": True, "x": 50}
            ],
            "narracion": "Soñaba cada noche con todos los que había derribado.",
            "sfx": "whoosh",
        },
        {
            "tipo": "amanecer_x",
            "pill": "NUNCA MÁS PELEAR",
            "pill_color": "azul",
            "personajes": [
                {"pelo": "coleta", "pelo_color": "#F2C96B", "ropa_color": "#DFD7C8",
                 "expresion": "sereno", "cicatriz": True, "barba": "chivo", "x": 38}
            ],
            "narracion": "Por fin entendió a su padre y juró no volver a pelear jamás.",
            "sfx": "pop",
        },
        {
            "tipo": "mapa_ruta",
            "pill": "CASI 500 AÑOS ANTES",
            "pill_sub": "QUE COLÓN",
            "pill_color": "dorado",
            "mapa": {
                "origen": "ISLANDIA",
                "anio": "1010",
                "nombre": "THORFINN",
            },
            "narracion": "¿Y lo más loco? Existió de verdad y llegó a América casi quinientos años antes que Colón.",
            "sfx": "pop",
        },
        {
            "tipo": "cta_cartas",
            "pill": "¿QUÉ PERSONAJE SIGUE?",
            "pill_color": "azul",
            "personajes": [
                {"pelo": "coleta", "pelo_color": "#F2C96B", "ropa_color": "#DFD7C8",
                 "expresion": "guiño", "cicatriz": True, "barba": "chivo", "saludo": True, "x": 50}
            ],
            "narracion": "¿Qué personaje sigue? Escríbelo en los comentarios para el próximo video.",
            "sfx": "pop",
        },
    ]
}

PILL_GRADIENTS = {
    "rojo":   "linear-gradient(180deg, #F04F47, #B92424)",
    "azul":   "linear-gradient(180deg, #3B82F6, #1E40AF)",
    "dorado": "linear-gradient(180deg, #F8BC4C, #C8791E)",
    "oscuro": "linear-gradient(180deg, #4B5563, #1F2937)",
    "verde":  "linear-gradient(180deg, #4ADE80, #15803D)",
}


# ---------------- PERSONAJE CHIBI SVG ----------------
def render_chibi(cfg: dict, idx: int = 0) -> str:
    pelo = cfg.get("pelo", "coleta")
    pc = cfg.get("pelo_color", "#F2C96B")
    rc = cfg.get("ropa_color", "#DFD7C8")
    exp = cfg.get("expresion", "sereno")
    prop = cfg.get("prop")
    cicatriz = cfg.get("cicatriz", False)
    sudor = cfg.get("sudor", False)
    barba = cfg.get("barba")
    saludo = cfg.get("saludo", False)
    cuello_piel = cfg.get("cuello_piel", False)
    x = cfg.get("x", 50)
    scale = cfg.get("scale", 1.0)
    bottom_px = cfg.get("bottom", 460)

    pelo_back = ""
    pelo_front = ""
    if pelo == "coleta":
        pelo_back = f'<path d="M255 118 Q318 118 308 212 Q298 258 278 270 Q282 215 262 178 Z" fill="{pc}"/>'
        pelo_front = (
            f'<path d="M74 166 C66 56, 294 56, 286 166 L262 126 L236 156 '
            f'L208 114 L180 156 L150 116 L124 156 L96 126 Z" fill="{pc}"/>'
        )
    elif pelo == "picos":
        pelo_front = (
            f'<path d="M68 176 L58 134 L88 122 L80 82 L120 92 L134 52 L166 82 '
            f'L182 42 L206 82 L238 56 L246 96 L284 86 L276 128 L304 140 L288 178 '
            f'L264 140 L236 162 L210 130 L180 162 L150 130 L124 162 L94 140 Z" fill="{pc}"/>'
        )
    elif pelo == "barba_thors":
        pelo_back = f'<path d="M262 110 Q320 110 310 218 Q304 252 284 268 Q284 205 264 170 Z" fill="{pc}"/>'
        pelo_front = (
            f'<path d="M72 162 C62 46, 298 46, 288 162 L262 124 Q220 100 180 112 '
            f'Q140 100 98 124 Z" fill="{pc}"/>'
            f'<circle cx="150" cy="84" r="10" fill="#4B5563" stroke="#18120D" stroke-width="5"/>'
            f'<circle cx="210" cy="84" r="10" fill="#4B5563" stroke="#18120D" stroke-width="5"/>'
        )
        barba = "completa"
    elif pelo == "largo_esclavo":
        pelo_back = (
            f'<path d="M76 150 Q56 260 88 292 L116 280 L102 180 Z" fill="{pc}"/>'
            f'<path d="M284 150 Q304 260 272 292 L244 280 L258 180 Z" fill="{pc}"/>'
        )
        pelo_front = (
            f'<path d="M72 168 C68 58, 292 58, 288 168 L256 124 L218 168 '
            f'L182 108 L142 168 L104 124 Z" fill="{pc}"/>'
        )

    barba_svg = ""
    if barba == "chivo":
        barba_svg = f'<path d="M148 256 L212 256 L202 294 L180 302 L158 294 Z" fill="{pc}"/>'
    elif barba == "completa":
        barba_svg = (
            f'<path d="M84 202 Q74 288 180 300 Q286 288 276 202 '
            f'L248 214 Q236 250 180 250 Q124 250 112 214 Z" fill="{pc}"/>'
            f'<path d="M140 218 Q180 198 220 218 Q210 236 180 232 Q150 236 140 218 Z" fill="{pc}"/>'
        )

    if exp == "rabia":
        ojos = (
            '<ellipse cx="142" cy="184" rx="18" ry="18" fill="#FFFFFF"/>'
            '<ellipse cx="218" cy="184" rx="18" ry="18" fill="#FFFFFF"/>'
            '<circle cx="142" cy="185" r="8" fill="#4A321F" stroke="none"/>'
            '<circle cx="218" cy="185" r="8" fill="#4A321F" stroke="none"/>'
            '<circle cx="138" cy="180" r="3" fill="#FFF" stroke="none"/>'
            '<circle cx="214" cy="180" r="3" fill="#FFF" stroke="none"/>'
        )
        cejas = '<path d="M116 154 L166 174 M244 154 L194 174" stroke-width="9" fill="none"/>'
        boca = '<rect x="150" y="218" width="60" height="22" rx="8" fill="#FFFFFF"/>'
    elif exp == "triste":
        ojos = (
            '<ellipse cx="142" cy="186" rx="18" ry="17" fill="#FFFFFF"/>'
            '<ellipse cx="218" cy="186" rx="18" ry="17" fill="#FFFFFF"/>'
            '<circle cx="142" cy="190" r="9" fill="#3B2A1E" stroke="none"/>'
            '<circle cx="218" cy="190" r="9" fill="#3B2A1E" stroke="none"/>'
            '<path d="M123 176 L161 182 M199 182 L237 176" stroke="#18120D" stroke-width="8"/>'
        )
        cejas = '<path d="M122 158 L162 148 M238 158 L198 148" stroke-width="7" fill="none"/>'
        boca = '<path d="M158 236 Q180 220 202 236" stroke-width="7" fill="none"/>'
    elif exp == "cerrados":
        ojos = '<path d="M122 184 Q142 198 162 184 M198 184 Q218 198 238 184" stroke-width="8" fill="none"/>'
        cejas = '<path d="M124 158 Q144 148 162 158 M198 158 Q216 148 236 158" stroke-width="7" fill="none"/>'
        boca = '<path d="M164 228 Q180 236 196 228" stroke-width="7" fill="none"/>'
    elif exp == "guiño":
        ojos = (
            '<ellipse cx="142" cy="184" rx="18" ry="20" fill="#FFFFFF"/>'
            '<circle cx="142" cy="186" r="10" fill="#3B2A1E" stroke="none"/>'
            '<circle cx="137" cy="180" r="4" fill="#FFF" stroke="none"/>'
            '<path d="M198 186 Q218 168 238 186" stroke-width="9" fill="none"/>'
        )
        cejas = '<path d="M122 152 Q142 140 162 152 M198 152 Q218 140 238 152" stroke-width="7" fill="none"/>'
        boca = (
            '<path d="M140 212 Q180 264 220 212 Z" fill="#5A1E24"/>'
            '<path d="M158 242 Q180 228 202 242 Q180 254 158 242 Z" fill="#EE7674" stroke="none"/>'
        )
    elif exp == "feliz":
        ojos = '<path d="M122 186 Q142 164 162 186 M198 186 Q218 164 238 186" stroke-width="9" fill="none"/>'
        cejas = '<path d="M122 150 Q142 140 162 150 M198 150 Q218 140 238 150" stroke-width="7" fill="none"/>'
        boca = (
            '<path d="M140 212 Q180 264 220 212 Z" fill="#5A1E24"/>'
            '<path d="M158 242 Q180 228 202 242 Q180 254 158 242 Z" fill="#EE7674" stroke="none"/>'
        )
    else:
        ojos = (
            '<ellipse cx="142" cy="184" rx="18" ry="20" fill="#FFFFFF"/>'
            '<ellipse cx="218" cy="184" rx="18" ry="20" fill="#FFFFFF"/>'
            '<circle cx="142" cy="186" r="10" fill="#3B2A1E" stroke="none"/>'
            '<circle cx="218" cy="186" r="10" fill="#3B2A1E" stroke="none"/>'
            '<circle cx="137" cy="180" r="3.5" fill="#FFF" stroke="none"/>'
            '<circle cx="213" cy="180" r="3.5" fill="#FFF" stroke="none"/>'
        )
        cejas = '<path d="M122 156 L164 162 M196 162 L238 156" stroke-width="8" fill="none"/>'
        boca = '<path d="M160 226 Q180 236 200 226" stroke-width="7" fill="none"/>'

    extras = ""
    if cicatriz:
        extras += '<path d="M226 166 L246 218" stroke="#C96A5B" stroke-width="6" fill="none"/>'
    if sudor:
        extras += '<path d="M258 142 Q272 168 258 182 Q244 168 258 142 Z" fill="#7DD3FC" stroke="#18120D" stroke-width="5"/>'

    brazo_der = (
        f'<g transform="rotate(-118 252 272)">'
        f'<rect x="236" y="266" width="38" height="82" rx="19" fill="{rc}"/>'
        f'<circle cx="255" cy="346" r="19" fill="#F2CAA4"/></g>'
        if saludo else
        f'<rect x="236" y="266" width="38" height="84" rx="19" fill="{rc}"/>'
        f'<circle cx="255" cy="348" r="19" fill="#F2CAA4"/>'
    )

    prop_svg = ""
    if prop == "dagas":
        prop_svg = (
            '<polygon points="94,358 106,358 100,430" fill="#E5E7EB"/>'
            '<rect x="86" y="346" width="28" height="12" rx="4" fill="#5C402C"/>'
            '<polygon points="254,358 266,358 260,430" fill="#E5E7EB"/>'
            '<rect x="246" y="346" width="28" height="12" rx="4" fill="#5C402C"/>'
        )
    elif prop == "espada":
        prop_svg = (
            '<polygon points="246,348 262,348 254,220" fill="#E5E7EB"/>'
            '<rect x="236" y="340" width="36" height="12" rx="4" fill="#5C402C"/>'
        )

    cuello = (
        '<path d="M118 262 Q145 292 180 278 Q215 292 242 262 L246 286 Q180 306 114 286 Z" fill="#6E523A"/>'
        if cuello_piel else ""
    )

    return (
        f'<div class="chibi-slot" style="left:{x}%; bottom:{bottom_px}px; '
        f'transform:translateX(-50%) scale({scale});">'
        f'<svg class="chibi-svg" data-idx="{idx}" viewBox="0 0 360 460" width="460" height="588" '
        f'stroke="#18120D" stroke-width="8" stroke-linejoin="round" stroke-linecap="round">'
        '<ellipse cx="180" cy="436" rx="92" ry="18" fill="rgba(0,0,0,0.28)" stroke="none"/>'
        '<rect x="128" y="362" width="42" height="58" rx="18" fill="#5C402C"/>'
        '<rect x="190" y="362" width="42" height="58" rx="18" fill="#5C402C"/>'
        f'<rect x="86" y="266" width="38" height="84" rx="19" fill="{rc}"/>'
        '<circle cx="105" cy="348" r="19" fill="#F2CAA4"/>'
        f'{brazo_der}'
        f'<rect x="118" y="256" width="124" height="118" rx="28" fill="{rc}"/>'
        '<rect x="118" y="320" width="124" height="18" fill="#5C402C"/>'
        '<rect x="164" y="315" width="32" height="28" rx="4" fill="#F2C14E"/>'
        f'{cuello}{prop_svg}{pelo_back}'
        '<rect x="78" y="74" width="204" height="190" rx="84" fill="#F2CAA4"/>'
        f'{barba_svg}{pelo_front}'
        f'<g class="chibi-eyes">{ojos}</g>{cejas}{boca}{extras}'
        '</svg></div>'
    )


# ---------------- ESCENAS (10 ARQUETIPOS) ----------------
def render_escena(esc: dict, idx: int) -> str:
    tipo = esc.get("tipo", "trigo")
    pill = esc.get("pill")
    pill_sub = esc.get("pill_sub")
    pcolor = PILL_GRADIENTS.get(esc.get("pill_color", "dorado"), PILL_GRADIENTS["dorado"])
    tilt = "-1.8deg" if idx % 2 == 0 else "1.8deg"
    bg_extra = ""

    if tipo == "trigo":
        rng = random.Random(42 + idx)
        tallos = "".join(
            f'<line x1="{x}" y1="1920" x2="{x + rng.randint(-38, 38)}" '
            f'y2="{rng.randint(1230, 1520)}" stroke="{rng.choice(["#C88A28","#A66F1E","#EAB853"])}" '
            f'stroke-width="{rng.randint(7,14)}" stroke-linecap="round"/>'
            for x in range(-20, 1110, 26)
        )
        bg_extra = f'<div class="sun" style="top:960px; left:680px;"></div><svg class="layer" viewBox="0 0 1080 1920">{tallos}</svg>'

    elif tipo == "mar_barcos":
        def barco(bx, by, sc=1.0):
            return (
                f'<g transform="translate({bx},{by}) scale({sc})" stroke="#18120D" stroke-width="6">'
                '<path d="M0 70 Q90 120 180 70 L160 110 Q90 140 20 110 Z" fill="#6E4428"/>'
                '<line x1="90" y1="90" x2="90" y2="-40" stroke="#472B19" stroke-width="8"/>'
                '<rect x="42" y="-22" width="96" height="82" rx="6" fill="#FFFFFF"/>'
                '<rect x="66" y="-22" width="22" height="82" fill="#C9332B" stroke="none"/>'
                '<rect x="108" y="-22" width="22" height="82" fill="#C9332B" stroke="none"/>'
                '</g>'
            )
        bg_extra = (
            '<div class="horizon-sea"></div><div class="horizon-sand"></div>'
            '<svg class="layer" viewBox="0 0 1080 1920">'
            '<ellipse cx="220" cy="480" rx="180" ry="38" fill="rgba(255,255,255,0.22)"/>'
            '<ellipse cx="860" cy="560" rx="220" ry="42" fill="rgba(255,255,255,0.18)"/>'
            f'{barco(30, 1080, 1.35)}{barco(760, 1080, 1.1)}</svg>'
        )

    elif tipo == "niebla_dialogo":
        lineas = esc.get("globo_lineas", [])
        html_lineas = "".join(
            f'<div class="{"g-red" if l.get("rojo") else ""}">{html_lib.escape(l["texto"])}</div>'
            for l in lineas
        )
        bg_extra = (
            '<svg class="layer" viewBox="0 0 1080 1920" opacity="0.32">'
            '<path d="M120 1200 L280 1200 L260 1260 L140 1260 Z" fill="#6B7280"/>'
            '<rect x="170" y="1040" width="66" height="140" fill="#6B7280"/>'
            '<path d="M440 1160 L660 1160 L630 1240 L470 1240 Z" fill="#4B5563"/>'
            '<rect x="510" y="960" width="84" height="175" fill="#4B5563"/>'
            '<path d="M800 1200 L960 1200 L940 1260 L820 1260 Z" fill="#6B7280"/>'
            '<rect x="850" y="1040" width="66" height="140" fill="#6B7280"/>'
            '</svg><div class="fog-band"></div>'
            f'<div class="speech-bubble">{html_lineas}</div>'
        )

    elif tipo == "silueta_flechas":
        rng = random.Random(99)
        flechas = "".join(
            f'<g transform="translate({rng.randint(80,980)},{rng.randint(430,1260)}) rotate({rng.randint(32,145)})">'
            '<line x1="0" y1="0" x2="0" y2="115" stroke="#5C3B28" stroke-width="9"/>'
            '<polygon points="-11,0 11,0 0,-28" fill="#E5E7EB" stroke="#18120D" stroke-width="3"/>'
            '<polygon points="-12,102 0,90 12,102 12,126 0,114 -12,126" fill="#FDE68A"/></g>'
            for _ in range(16)
        )
        bg_extra = (
            '<svg class="layer" viewBox="0 0 1080 1920">'
            '<g fill="#1F0D0D" stroke="#3D1717" stroke-width="6">'
            '<rect x="415" y="1030" width="90" height="290" rx="28"/>'
            '<rect x="575" y="1030" width="90" height="290" rx="28"/>'
            '<rect x="370" y="790" width="340" height="310" rx="70"/>'
            '<circle cx="540" cy="675" r="185"/></g>'
            f'{flechas}</svg>'
        )

    elif tipo == "batalla_fuego":
        lanzas = "".join(
            f'<g transform="translate({x}, 1180)">'
            '<line x1="0" y1="0" x2="0" y2="-230" stroke="#18120D" stroke-width="9"/>'
            '<polygon points="-12,-230 12,-230 0,-278" fill="#D1D5DB" stroke="#18120D" stroke-width="4"/></g>'
            for x in range(40, 1080, 74)
        )
        bg_extra = (
            '<svg class="layer" viewBox="0 0 1080 1920">'
            '<path d="M0 1300 Q300 1040 580 1230 Q840 1080 1080 1260 L1080 1920 L0 1920 Z" fill="#6D3316"/>'
            f'{lanzas}<rect x="0" y="1320" width="1080" height="600" fill="#46200D"/></svg>'
        )

    elif tipo == "lluvia":
        rng = random.Random(7)
        gotas = "".join(
            f'<line x1="{x}" y1="{y}" x2="{x-24}" y2="{y+78}" stroke="rgba(220,235,250,0.45)" stroke-width="5"/>'
            for x, y in [(rng.randint(0, 1100), rng.randint(0, 1850)) for _ in range(55)]
        )
        bg_extra = (
            f'<div class="ground-dark"></div><svg class="layer" viewBox="0 0 1080 1920">{gotas}'
            '<g transform="translate(540,1475)" stroke="#18120D" stroke-width="6">'
            '<polygon points="-135,-8 -25,-8 -140,8" fill="#E5E7EB"/>'
            '<rect x="-25" y="-22" width="14" height="28" rx="4" fill="#5C402C"/>'
            '<polygon points="135,-8 25,-8 140,8" fill="#E5E7EB"/>'
            '<rect x="11" y="-22" width="14" height="28" rx="4" fill="#5C402C"/>'
            '</g></svg>'
        )

    elif tipo == "pesadilla":
        bg_extra = (
            '<div class="vortex"></div><svg class="layer" viewBox="0 0 1080 1920">'
            '<g fill="rgba(0,0,0,0.55)">'
            '<circle cx="200" cy="880" r="95"/><circle cx="875" cy="840" r="105"/>'
            '<circle cx="230" cy="1130" r="90"/><circle cx="848" cy="1120" r="100"/></g>'
            '<g fill="#DC2626">'
            '<circle cx="170" cy="870" r="10"/><circle cx="230" cy="870" r="10"/>'
            '<circle cx="840" cy="830" r="11"/><circle cx="910" cy="830" r="11"/>'
            '<circle cx="810" cy="1110" r="10"/><circle cx="885" cy="1110" r="10"/>'
            '<circle cx="195" cy="1120" r="10"/><circle cx="265" cy="1120" r="10"/></g></svg>'
        )

    elif tipo == "amanecer_x":
        bg_extra = (
            '<div class="sunburst" style="opacity:0.45;"></div><div class="meadow"></div>'
            '<svg class="layer" viewBox="0 0 1080 1920">'
            '<g transform="translate(690,720)" stroke="#18120D" stroke-width="10" stroke-linecap="round">'
            '<line x1="0" y1="0" x2="210" y2="210" stroke="#E5E7EB" stroke-width="24"/>'
            '<line x1="210" y1="0" x2="0" y2="210" stroke="#E5E7EB" stroke-width="24"/>'
            '<line x1="0" y1="0" x2="210" y2="210" stroke="#DC2626" stroke-width="12"/>'
            '<line x1="210" y1="0" x2="0" y2="210" stroke="#DC2626" stroke-width="12"/></g></svg>'
        )

    elif tipo == "mapa_ruta":
        mp = esc.get("mapa", {})
        origen = html_lib.escape(mp.get("origen", "ISLANDIA"))
        anio = html_lib.escape(mp.get("anio", "1010"))
        nombre = html_lib.escape(mp.get("nombre", "THORFINN"))
        bg_extra = (
            '<svg class="layer" viewBox="0 0 1080 1920" stroke="#18120D" stroke-width="7">'
            '<path d="M160 120 Q120 660 280 790 Q460 720 420 120 Z" fill="#DDE3E9"/>'
            '<ellipse cx="640" cy="790" rx="190" ry="100" fill="#77B95D"/>'
            '<path d="M980 560 Q810 860 940 1560 L1080 1560 L1080 560 Z" fill="#77B95D"/>'
            '<path d="M-20 1120 Q280 1220 390 1620 L-20 1920 Z" fill="#77B95D"/>'
            '<path d="M620 790 Q480 960 290 1120" fill="none" stroke="#FFD43B" stroke-width="14" stroke-dasharray="28 22" stroke-linecap="round"/>'
            '<circle cx="620" cy="790" r="24" fill="#3B82F6"/>'
            '<circle cx="620" cy="790" r="9" fill="#FFFFFF" stroke="none"/></svg>'
            f'<div class="map-label" style="top:640px; left:515px;">{origen}</div>'
            f'<div class="map-card"><div class="mc-year">{anio}</div><div class="mc-name">{nombre}</div></div>'
        )

    elif tipo == "cta_cartas":
        bg_extra = (
            '<div class="sunburst"></div>'
            '<div class="cta-cards">'
            '<div class="cta-card"><span>?</span></div>'
            '<div class="cta-card hot"><span>?</span></div>'
            '<div class="cta-card"><span>?</span></div></div>'
            '<div class="cta-follow-wrap"><div class="cta-follow">SIGUIENDO</div>'
            '<svg class="cta-hand" viewBox="0 0 90 100" width="96" height="106" '
            'stroke="#18120D" stroke-width="5" stroke-linejoin="round" stroke-linecap="round">'
            '<path d="M26 52 L26 16 Q26 6 35 6 Q44 6 44 16 L44 40 Q52 34 57 42 Q64 38 68 46 '
            'Q76 44 76 54 L76 74 Q76 94 52 94 L34 94 Q18 94 14 78 L8 58 Q8 48 18 48 L26 52 Z" '
            'fill="#F2CAA4"/></svg></div>'
        )

    personajes_html = "".join(
        render_chibi(p, idx * 10 + pi) for pi, p in enumerate(esc.get("personajes", []))
    )
    pill_html = ""
    if pill:
        pill_html = f'<div class="top-pill" style="--pill-bg:{pcolor}; --tilt:{tilt};">{html_lib.escape(pill)}</div>'
    if pill_sub:
        pill_html += f'<div class="top-pill sub" style="--pill-bg:{PILL_GRADIENTS["dorado"]}; --tilt:{tilt};">{html_lib.escape(pill_sub)}</div>'

    badge_html = ""
    if esc.get("badge_lateral"):
        partes = html_lib.escape(esc["badge_lateral"]).split("\n")
        badge_html = (
            f'<div class="side-badge"><b>{partes[0]}</b>'
            + (f'<span>{partes[1]}</span>' if len(partes) > 1 else "")
            + '</div>'
        )

    return f'<section class="scene bg-{tipo}" data-scene="{idx}">{bg_extra}{personajes_html}{pill_html}{badge_html}</section>'


# ---------------- PLANTILLA HTML COMPLETA ----------------
def build_html(guion: dict, timeline: list, total_dur: float) -> str:
    escenas_html = "".join(render_escena(e, i) for i, e in enumerate(guion["escenas"]))
    data_json = json.dumps({"timeline": timeline, "total": total_dur}, ensure_ascii=False)

    return f'''<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Preview Estilo Chibi 2D</title>
<style>
  :root {{ --ink: #18120D; --accent: #FFD43B; --font-ui: 'Montserrat', 'Arial Black', Impact, sans-serif; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: #111; display: grid; place-items: center; min-height: 100vh; font-family: var(--font-ui); }}
  .stage {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background: #111; }}
  .scene {{ position: absolute; inset: 0; display: none; overflow: hidden; }}
  .scene.active {{ display: block; }}
  .layer {{ position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }}
  .bg-trigo {{ background: linear-gradient(180deg, #C7893A 0%, #F4CE79 62%, #D39B38 100%); }}
  .sun {{ position: absolute; width: 220px; height: 220px; border-radius: 50%; background: rgba(255,244,196,0.72); }}
  .bg-mar_barcos {{ background: linear-gradient(180deg, #5A9BC2 0%, #A9D4E6 60%); }}
  .horizon-sea {{ position: absolute; left:0; right:0; top:1120px; height:210px; background:#2E6EA3; border-top:6px solid #18120D; }}
  .horizon-sand {{ position: absolute; left:0; right:0; top:1330px; bottom:0; background:linear-gradient(180deg,#A37A4B,#7D5C34); border-top:6px solid #18120D; }}
  .bg-niebla_dialogo {{ background: linear-gradient(180deg, #748494 0%, #CBD5E1 65%, #F8FAFC 100%); }}
  .fog-band {{ position: absolute; left:0; right:0; top:1120px; bottom:0; background:linear-gradient(180deg,rgba(241,245,249,0.2),#E2E8F0 60%); }}
  .bg-silueta_flechas {{ background: linear-gradient(180deg, #B93F39 0%, #7F2120 65%, #4A1414 100%); }}
  .bg-batalla_fuego {{ background: linear-gradient(180deg, #A33519 0%, #7A210F 65%, #4A170D 100%); }}
  .bg-lluvia {{ background: linear-gradient(180deg, #334147 0%, #4C5858 68%); }}
  .ground-dark {{ position: absolute; left:0; right:0; top:1340px; bottom:0; background:#5A4B3D; border-top:6px solid #18120D; }}
  .bg-pesadilla {{ background: radial-gradient(circle at 50% 48%, #3B1259 0%, #170826 70%, #09030F 100%); }}
  .vortex {{ position: absolute; inset: -30%; background: repeating-radial-gradient(circle at 50% 48%, transparent 0 42px, rgba(168,85,247,0.16) 42px 58px); }}
  .bg-amanecer_x {{ background: linear-gradient(180deg, #F4A97E 0%, #FDE2BD 66%); }}
  .meadow {{ position: absolute; left:0; right:0; top:1290px; bottom:0; background:#7BC15C; border-top:6px solid #18120D; }}
  .bg-mapa_ruta {{
    background-color: #2B6CB0;
    background-image: linear-gradient(rgba(255,255,255,0.12) 2px, transparent 2px), linear-gradient(90deg, rgba(255,255,255,0.12) 2px, transparent 2px);
    background-size: 96px 96px;
  }}
  .bg-cta_cartas {{ background: radial-gradient(circle at 50% 45%, #2563EB 0%, #1E3A8A 85%); }}
  .sunburst {{ position: absolute; inset: -40%; background: repeating-conic-gradient(from 0deg, rgba(255,255,255,0.13) 0deg 14deg, transparent 14deg 28deg); }}
  .chibi-slot {{ position: absolute; transform-origin: bottom center; }}
  .top-pill {{
    position: absolute; top: 195px; left: 50%; transform: translateX(-50%) rotate(var(--tilt, -1.5deg));
    padding: 18px 44px; border: 7px solid var(--ink); border-radius: 18px;
    box-shadow: 0 9px 0 rgba(24,18,13,0.85); background: var(--pill-bg); color: #FFF;
    font-size: 46px; font-weight: 900; text-transform: uppercase; white-space: nowrap;
    -webkit-text-stroke: 8px var(--ink); paint-order: stroke fill;
  }}
  .top-pill.sub {{ top: 288px; font-size: 38px; padding: 12px 34px; }}
  .side-badge {{
    position: absolute; top: 615px; right: 56px; transform: rotate(3deg);
    background: #FFF; border: 7px solid var(--ink); border-radius: 16px;
    padding: 16px 26px; text-align: center; box-shadow: 0 8px 0 rgba(0,0,0,0.45);
    display: flex; flex-direction: column; line-height: 1.05;
  }}
  .side-badge b {{ font-size: 52px; color: var(--ink); font-weight: 900; }}
  .side-badge span {{ font-size: 28px; color: #C92A2A; font-weight: 900; }}
  .speech-bubble {{
    position: absolute; top: 530px; left: 50%; transform: translateX(-50%);
    width: 780px; padding: 38px 40px; background: #FFF;
    border: 8px solid var(--ink); border-radius: 36px; box-shadow: 0 12px 0 rgba(0,0,0,0.28);
    text-align: center; font-size: 44px; font-weight: 900; line-height: 1.15;
    color: var(--ink); text-transform: uppercase;
  }}
  .speech-bubble::after {{
    content: ""; position: absolute; bottom: -28px; left: 50%; transform: translateX(-50%) rotate(45deg);
    width: 44px; height: 44px; background: #FFF; border-right: 8px solid var(--ink); border-bottom: 8px solid var(--ink);
  }}
  .g-red {{ color: #C92A2A; }}
  .map-label {{ position: absolute; font-size: 36px; font-weight: 900; color: var(--ink); -webkit-text-stroke: 8px #FFF; paint-order: stroke fill; }}
  .map-card {{
    position: absolute; top: 1090px; left: 78px; transform: rotate(-4deg);
    background: #FFF; border: 7px solid var(--ink); border-radius: 18px;
    padding: 18px 34px; box-shadow: 0 10px 0 rgba(0,0,0,0.35); text-align: center;
  }}
  .mc-year {{ font-size: 64px; font-weight: 900; color: var(--ink); line-height: 1; }}
  .mc-name {{ font-size: 32px; font-weight: 900; color: #C92A2A; }}
  .cta-cards {{ position: absolute; top: 380px; left: 50%; transform: translateX(-50%); display: flex; gap: 36px; }}
  .cta-card {{
    width: 245px; height: 320px; border-radius: 26px; background: #2C3A47; border: 9px solid #18120D;
    box-shadow: inset 0 0 0 12px #785A3D, 0 12px 0 rgba(0,0,0,0.35);
    display: grid; place-items: center; font-size: 165px; font-weight: 900; color: #38BDF8;
    -webkit-text-stroke: 8px #18120D; paint-order: stroke fill;
  }}
  .cta-card.hot {{ color: #EF4444; transform: scale(1.06); }}
  .cta-follow-wrap {{ position: absolute; bottom: 520px; left: 50%; transform: translateX(-50%); display: flex; align-items: center; }}
  .cta-follow {{
    background: #1F2937; color: #FFF; font-size: 46px; font-weight: 900;
    padding: 20px 58px; border-radius: 999px; border: 7px solid #0B0F17; box-shadow: 0 10px 0 rgba(0,0,0,0.4);
  }}
  .cta-hand {{ margin-left: -26px; margin-top: 28px; flex-shrink: 0; }}
  .subtitle-bar {{
    position: absolute; bottom: 300px; left: 5%; width: 90%; text-align: center;
    font-size: 72px; font-weight: 900; line-height: 1.05; text-transform: uppercase; color: #FFF;
    -webkit-text-stroke: 14px var(--ink); paint-order: stroke fill; text-shadow: 0 8px 0 var(--ink);
  }}
  .subtitle-bar .hl {{ color: var(--accent); }}
  .progress-wrap {{ position: absolute; left: 0; bottom: 0; width: 100%; height: 18px; background: rgba(24,18,13,0.75); }}
  .progress-fill {{ height: 100%; width: 0%; background: var(--accent); }}
  .preview-ui {{ position: fixed; top: 12px; left: 12px; z-index: 99; display: flex; gap: 8px; }}
  .preview-ui button {{ padding: 8px 14px; font-weight: 800; cursor: pointer; border-radius: 8px; border: 2px solid #000; background: #FFD43B; }}
  body.render-mode .preview-ui {{ display: none; }}
</style>
</head>
<body>
<div class="preview-ui">
  <button onclick="prevScene()">◀ Escena</button>
  <button onclick="nextScene()">Escena ▶</button>
  <button onclick="togglePlay()" id="btnPlay">▶ Reproducir</button>
</div>
<div class="stage" id="stage">
  {escenas_html}
  <div class="subtitle-bar" id="sub"></div>
  <div class="progress-wrap"><div class="progress-fill" id="prog"></div></div>
</div>
<script>
const DATA = {data_json};
const scenes = [...document.querySelectorAll('.scene')];
const subEl = document.getElementById('sub');
const progEl = document.getElementById('prog');
let playing = false, curTime = 0, lastTs = 0;

window.__setTime = function(t) {{
  curTime = Math.max(0, Math.min(t, DATA.total));
  progEl.style.width = ((curTime / Math.max(DATA.total, 0.01)) * 100).toFixed(2) + '%';
  let sc = DATA.timeline[0];
  for (const item of DATA.timeline) {{
    if (curTime >= item.start && curTime < item.end) {{ sc = item; break; }}
  }}
  scenes.forEach((el, i) => el.classList.toggle('active', i === sc.idx));

  const bob = Math.sin(curTime * 4.2) * 8;
  document.querySelectorAll('.scene.active .chibi-svg').forEach(svg => {{ svg.style.transform = `translateY(${{bob.toFixed(1)}}px)`; }});
  document.querySelectorAll('.scene.active .sunburst').forEach(sb => {{ sb.style.transform = `rotate(${{(curTime * 18).toFixed(1)}}deg)`; }});
  document.querySelectorAll('.scene.active .vortex').forEach(vx => {{ vx.style.transform = `rotate(${{(-curTime * 12).toFixed(1)}}deg)`; }});
  document.querySelectorAll('.scene.active .top-pill').forEach(pl => {{
    const localT = Math.max(0, curTime - sc.start);
    const pop = localT < 0.22 ? 0.72 + (localT / 0.22) * 0.28 : 1;
    pl.style.transform = `translateX(-50%) rotate(var(--tilt, -1.5deg)) scale(${{pop.toFixed(3)}})`;
  }});

  let activeWordIdx = -1;
  for (let i = 0; i < sc.words.length; i++) {{
    if (curTime >= sc.words[i].start) activeWordIdx = i;
  }}
  if (activeWordIdx >= 0 && sc.words.length > 0) {{
    const chunkStart = Math.floor(activeWordIdx / 2) * 2;
    const slice = sc.words.slice(chunkStart, chunkStart + 2);
    subEl.innerHTML = slice.map((w, k) => {{
      const isActive = (chunkStart + k) === activeWordIdx;
      const escTxt = w.word.replace(/</g, '&lt;').replace(/>/g, '&gt;');
      return isActive ? `<span class="hl">${{escTxt}}</span>` : escTxt;
    }}).join(' ');
  }} else {{
    subEl.textContent = '';
  }}
}};

function prevScene() {{
  const cur = DATA.timeline.find(s => curTime >= s.start && curTime < s.end) || DATA.timeline[0];
  window.__setTime(DATA.timeline[Math.max(0, cur.idx - 1)].start + 0.05);
}}
function nextScene() {{
  const cur = DATA.timeline.find(s => curTime >= s.start && curTime < s.end) || DATA.timeline[0];
  window.__setTime(DATA.timeline[Math.min(DATA.timeline.length - 1, cur.idx + 1)].start + 0.05);
}}
function togglePlay() {{
  playing = !playing;
  document.getElementById('btnPlay').textContent = playing ? '⏸ Pausar' : '▶ Reproducir';
  lastTs = performance.now();
  if (playing) requestAnimationFrame(tick);
}}
function tick(ts) {{
  if (!playing) return;
  curTime += (ts - lastTs) / 1000;
  lastTs = ts;
  if (curTime >= DATA.total) curTime = 0;
  window.__setTime(curTime);
  requestAnimationFrame(tick);
}}
if (!document.body.classList.contains('render-mode')) {{
  const s = Math.min((window.innerWidth - 40) / {W}, (window.innerHeight - 80) / {H}, 1);
  document.getElementById('stage').style.transform = `scale(${{s}})`;
}}
window.__setTime(0.05);
</script>
</body>
</html>'''


# ---------------- AUDIO: EDGE-TTS + SFX SINTETICOS ----------------
def probe_duration(path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path)
    ], text=True).strip()
    return float(out)


def proportional_words(text: str, start: float, dur: float) -> list:
    toks = [t for t in text.strip().split() if t]
    if not toks:
        return []
    weights = [max(2, len(t)) for t in toks]
    total_w = sum(weights)
    cur = start
    res = []
    for t, w in zip(toks, weights):
        wd = dur * (w / total_w)
        res.append({"word": t.strip(".,;:¡!¿?\"'"), "start": cur, "end": cur + wd})
        cur += wd
    return res


async def synth_scene_tts(text: str, voice: str, out_mp3: Path) -> list:
    import edge_tts
    try:
        comm = edge_tts.Communicate(text, voice, boundary="WordBoundary")
    except TypeError:
        comm = edge_tts.Communicate(text, voice)

    words = []
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                st = chunk["offset"] / 10_000_000.0
                du = chunk["duration"] / 10_000_000.0
                words.append({"word": chunk["text"], "start": st, "end": st + du})
    return words


def make_sfx_wav(kind: str, out_wav: Path, sr: int = 24000):
    samples = []
    if kind == "whoosh":
        n = int(sr * 0.22)
        rng = random.Random(1)
        for i in range(n):
            p = i / n
            env = math.sin(p * math.pi) * 0.35
            samples.append(env * (rng.uniform(-1, 1) * 0.5 + math.sin(2 * math.pi * (180 + 420 * p) * i / sr) * 0.5))
    elif kind == "pop":
        n = int(sr * 0.10)
        for i in range(n):
            p = i / n
            samples.append((1 - p) ** 2 * 0.45 * math.sin(2 * math.pi * (680 - 380 * p) * i / sr))
    elif kind == "stamp":
        n = int(sr * 0.20)
        for i in range(n):
            p = i / n
            samples.append((1 - p) ** 1.7 * 0.70 * math.sin(2 * math.pi * (140 - 95 * p) * i / sr))
    else:
        samples = [0.0] * int(sr * 0.05)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, s)) * 32767)) for s in samples))


def build_demo_timeline(guion: dict) -> tuple:
    timeline, cursor = [], 0.0
    for i, esc in enumerate(guion["escenas"]):
        text = esc.get("narracion", "")
        dur = max(2.6, max(1, len(text.split())) / 2.8)
        timeline.append({"idx": i, "start": cursor, "end": cursor + dur,
                         "words": proportional_words(text, cursor, dur), "sfx": esc.get("sfx")})
        cursor += dur
    return timeline, cursor


def render_video(guion: dict, salida: Path, fps: int, voice: str):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("Falta ffmpeg/ffprobe en el PATH.")
    from playwright.sync_api import sync_playwright

    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        audio_parts, timeline, cursor, pausa_s = [], [], 0.0, 0.18

        for i, esc in enumerate(guion["escenas"]):
            mp3 = td / f"s_{i:02d}.mp3"
            raw_words = asyncio.run(synth_scene_tts(esc["narracion"], voice, mp3))
            dur = probe_duration(mp3) + pausa_s
            words = (
                [{"word": w["word"], "start": cursor + w["start"], "end": cursor + w["end"]} for w in raw_words]
                if raw_words else proportional_words(esc["narracion"], cursor, dur - pausa_s)
            )
            audio_parts.append(mp3)
            timeline.append({"idx": i, "start": cursor, "end": cursor + dur, "words": words, "sfx": esc.get("sfx")})
            cursor += dur

        total_dur = cursor
        sil_wav = td / "sil.wav"
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(pausa_s), str(sil_wav)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        norm_parts = []
        for i, mp3 in enumerate(audio_parts):
            nw = td / f"n_{i:02d}.wav"
            subprocess.run(["ffmpeg", "-y", "-i", str(mp3), "-ar", "24000", "-ac", "1", str(nw)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            norm_parts += [nw, sil_wav]

        concat_txt = td / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in norm_parts), encoding="utf-8")
        voz_wav = td / "voz_full.wav"
        subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:a", "pcm_s16le", str(voz_wav)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        sfx_cache, inputs, filter_parts, mix_labels, in_idx = {}, ["-i", str(voz_wav)], [], ["[0:a]"], 1
        for item in timeline:
            sk = item.get("sfx")
            if not sk:
                continue
            if sk not in sfx_cache:
                wp = td / f"sfx_{sk}.wav"
                make_sfx_wav(sk, wp)
                sfx_cache[sk] = wp
            inputs += ["-i", str(sfx_cache[sk])]
            ms = int(item["start"] * 1000)
            filter_parts.append(f"[{in_idx}:a]adelay={ms}|{ms},volume=0.55[s{in_idx}]")
            mix_labels.append(f"[s{in_idx}]")
            in_idx += 1

        audio_final = td / "audio_mix.m4a"
        if len(mix_labels) > 1:
            fc = ";".join(filter_parts) + f";{''.join(mix_labels)}amix=inputs={len(mix_labels)}:normalize=0[out]"
            subprocess.run(["ffmpeg", "-y", *inputs, "-filter_complex", fc, "-map", "[out]", "-c:a", "aac", "-b:a", "192k", str(audio_final)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.run(["ffmpeg", "-y", "-i", str(voz_wav), "-c:a", "aac", "-b:a", "192k", str(audio_final)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        html_path = td / "render.html"
        html_path.write_text(build_html(guion, timeline, total_dur).replace("<body>", '<body class="render-mode">'), encoding="utf-8")

        frames_dir = td / "frames"
        frames_dir.mkdir()
        n_frames = int(math.ceil(total_dur * fps))
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": W, "height": H})
            page.goto(html_path.as_uri())
            for fi in range(n_frames):
                page.evaluate(f"window.__setTime({fi / fps:.4f})")
                page.screenshot(path=str(frames_dir / f"f_{fi:05d}.jpg"), type="jpeg", quality=92)
            browser.close()

        subprocess.run([
            "ffmpeg", "-y", "-framerate", str(fps), "-i", str(frames_dir / "f_%05d.jpg"),
            "-i", str(audio_final), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
            "-crf", "20", "-c:a", "copy", "-shortest", str(salida)
        ], check=True)
        print(f"Listo: {salida} ({total_dur:.1f}s, {n_frames} frames)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="Archivo JSON con {'escenas': [...]}")
    ap.add_argument("--salida", default="salida_chibi.mp4")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--voice", default=VOICE_DEFAULT)
    ap.add_argument("--solo-html", action="store_true", help="Solo genera preview_chibi.html")
    args = ap.parse_args()

    guion = json.loads(Path(args.json).read_text(encoding="utf-8")) if args.json else GUION_DEMO
    if args.solo_html:
        tl, tot = build_demo_timeline(guion)
        Path("preview_chibi.html").write_text(build_html(guion, tl, tot), encoding="utf-8")
        print(f"Preview generado: preview_chibi.html ({tot:.1f}s)")
    else:
        render_video(guion, Path(args.salida), args.fps, args.voice)


if __name__ == "__main__":
    main()
