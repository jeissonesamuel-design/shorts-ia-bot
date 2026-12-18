import io
import math
import re
from PIL import Image, ImageDraw
import cairosvg

OUTLINE = (18, 22, 30, 255)
W_LINE = 6

ROLES_DEFECTO = {
    "cientifico": {
        "piel": [245, 210, 182], "pelo": [55, 48, 44], "ropa": [235, 240, 248],
        "acento": [42, 130, 200], "pantalon": [48, 56, 72],
        "gafas": True, "bata": True, "barba": False, "sombrero": "ninguno"
    },
    "doctor": {
        "piel": [232, 192, 162], "pelo": [35, 30, 28], "ropa": [240, 245, 248],
        "acento": [32, 168, 138], "pantalon": [45, 62, 74],
        "gafas": True, "bata": True, "barba": False, "sombrero": "ninguno"
    },
    "militar": {
        "piel": [222, 180, 148], "pelo": [40, 35, 30], "ropa": [78, 96, 68],
        "acento": [180, 148, 52], "pantalon": [54, 66, 48],
        "gafas": False, "bata": False, "barba": True, "sombrero": "gorra"
    },
    "ejecutivo": {
        "piel": [238, 198, 168], "pelo": [32, 32, 38], "ropa": [38, 48, 68],
        "acento": [210, 62, 58], "pantalon": [30, 36, 50],
        "gafas": False, "bata": False, "barba": False, "sombrero": "ninguno"
    },
    "civil": {
        "piel": [235, 195, 165], "pelo": [85, 58, 38], "ropa": [58, 122, 195],
        "acento": [240, 200, 62], "pantalon": [45, 55, 78],
        "gafas": False, "bata": False, "barba": False, "sombrero": "ninguno"
    }
}


def _hex_a_rgb(hex_str, fallback):
    if not hex_str or not isinstance(hex_str, str):
        return tuple(fallback)
    h = hex_str.strip().lstrip("#")
    if len(h) == 6:
        try:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        except Exception:
            pass
    return tuple(fallback)


def obtener_ficha_personaje(datos_p, seed_idx=0):
    rol = (datos_p.get("rol_tipo") or "civil").strip().lower()
    base = dict(ROLES_DEFECTO.get(rol, ROLES_DEFECTO["civil"]))
    base["piel"] = _hex_a_rgb(datos_p.get("color_piel"), base["piel"])
    base["pelo"] = _hex_a_rgb(datos_p.get("color_pelo"), base["pelo"])
    base["ropa"] = _hex_a_rgb(datos_p.get("color_ropa"), base["ropa"])
    base["acento"] = _hex_a_rgb(datos_p.get("color_acento"), base["acento"])
    base["pantalon"] = _hex_a_rgb(datos_p.get("color_pantalon"), base["pantalon"])
    if "gafas" in datos_p:
        base["gafas"] = bool(datos_p["gafas"])
    if "bata" in datos_p:
        base["bata"] = bool(datos_p["bata"])
    if "barba" in datos_p:
        base["barba"] = bool(datos_p["barba"])
    base["sombrero"] = (datos_p.get("sombrero") or base.get("sombrero", "ninguno")).strip().lower()
    return base


def svg_a_imagen(svg_code, ancho=1080, alto=1920):
    """Convierte un string SVG generado por Gemini a una imagen PIL RGBA."""
    if not svg_code or "<svg" not in svg_code:
        return None
    codigo = svg_code.strip()
    # Limpia posibles bloques markdown ```svg ... ```
    codigo = re.sub(r"^```(?:svg|xml)?\s*", "", codigo, flags=re.IGNORECASE)
    codigo = re.sub(r"\s*```$", "", codigo)
    if "xmlns=" not in codigo:
        codigo = codigo.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    try:
        png_bytes = cairosvg.svg2png(
            bytestring=codigo.encode("utf-8"),
            output_width=int(ancho),
            output_height=int(alto)
        )
        return Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    except Exception as e:
        print(f"Aviso render SVG: {e}")
        return None


def _linea_gruesa(draw, p1, p2, color, grosor):
    draw.line([p1, p2], fill=OUTLINE, width=grosor + W_LINE * 2)
    draw.line([p1, p2], fill=color, width=grosor)
    r = (grosor + W_LINE * 2) / 2
    ri = grosor / 2
    for px, py in (p1, p2):
        draw.ellipse([px - r, py - r, px + r, py + r], fill=OUTLINE)
        draw.ellipse([px - ri, py - ri, px + ri, py + ri], fill=color)


def dibujar_personaje_2d(
    lienzo,
    cx,
    pies_y,
    escala,
    ficha,
    t_anim,
    accion="explicar",
    expresion="normal",
    boca_abierta=0.0,
    espejo=False,
    seed_id=0
):
    capa = Image.new("RGBA", lienzo.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(capa)

    s = float(escala)
    dir_x = -1.0 if espejo else 1.0

    resp = math.sin(t_anim * 3.0 + seed_id) * 4.5 * s
    caminar_fase = math.sin(t_anim * 7.5 + seed_id) if accion == "caminar" else 0.0
    temblor_x = math.sin(t_anim * 38.0 + seed_id) * 4.0 * s if accion == "asustado" else 0.0
    px = cx + temblor_x

    # Sombra de contacto
    sw, sh = int(96 * s), int(20 * s)
    draw.ellipse([px - sw, pies_y - sh, px + sw, pies_y + sh], fill=(10, 12, 18, 115))

    cadera_y = pies_y - 165 * s + abs(caminar_fase) * 8 * s
    hombro_y = cadera_y - 155 * s + resp
    cabeza_cy = hombro_y - 82 * s + resp * 0.4

    piel = tuple(ficha.get("piel", (235, 195, 165))) + (255,)
    pelo = tuple(ficha.get("pelo", (50, 42, 36))) + (255,)
    ropa = tuple(ficha.get("ropa", (58, 122, 195))) + (255,)
    acento = tuple(ficha.get("acento", (240, 200, 62))) + (255,)
    pantalon = tuple(ficha.get("pantalon", (45, 55, 78))) + (255,)

    # 1. Piernas y zapatos
    pierna_izq_x = px - 28 * s - caminar_fase * 26 * s
    pierna_der_x = px + 28 * s + caminar_fase * 26 * s
    _linea_gruesa(draw, (px - 22 * s, cadera_y), (pierna_izq_x, pies_y - 14 * s), pantalon, int(30 * s))
    _linea_gruesa(draw, (px + 22 * s, cadera_y), (pierna_der_x, pies_y - 14 * s), pantalon, int(30 * s))

    zap_color = (26, 30, 38, 255)
    for zx in (pierna_izq_x, pierna_der_x):
        draw.rounded_rectangle(
            [zx - 22 * s, pies_y - 22 * s, zx + 22 * s, pies_y + 2 * s],
            radius=int(10 * s), fill=zap_color, outline=OUTLINE, width=W_LINE
        )

    # 2. Torso
    torso_w = 56 * s
    draw.rounded_rectangle(
        [px - torso_w, hombro_y, px + torso_w, cadera_y + 18 * s],
        radius=int(26 * s), fill=ropa, outline=OUTLINE, width=W_LINE
    )

    if ficha.get("bata", False):
        draw.polygon(
            [(px - 16 * s, hombro_y + 4 * s), (px + 16 * s, hombro_y + 4 * s), (px, hombro_y + 68 * s)],
            fill=acento, outline=OUTLINE
        )
        draw.line([(px, hombro_y + 68 * s), (px, cadera_y + 16 * s)], fill=OUTLINE, width=W_LINE - 1)
    else:
        draw.polygon(
            [(px - 12 * s, hombro_y + 6 * s), (px + 12 * s, hombro_y + 6 * s),
             (px + 9 * s, hombro_y + 82 * s), (px, hombro_y + 98 * s), (px - 9 * s, hombro_y + 82 * s)],
            fill=acento, outline=OUTLINE
        )

    # 3. Brazos articulados (CORREGIDO: sin cruzarse en pose 'senalar')
    h_izq = (px - torso_w + 6 * s, hombro_y + 20 * s)
    h_der = (px + torso_w - 6 * s, hombro_y + 20 * s)
    gesto = math.sin(t_anim * 5.2 + seed_id) * 18 * s

    if accion == "explicar":
        c_izq = (px - 92 * s, hombro_y + 62 * s + gesto * 0.5)
        m_izq = (px - 118 * s, hombro_y + 22 * s - gesto)
        c_der = (px + 92 * s, hombro_y + 68 * s - gesto * 0.5)
        m_der = (px + 118 * s, hombro_y + 32 * s + gesto)
    elif accion == "senalar":
        if dir_x > 0:
            # Señala hacia la derecha con el brazo derecho
            c_izq = (px - 84 * s, hombro_y + 78 * s)
            m_izq = (px - 80 * s, hombro_y + 128 * s)
            c_der = (px + 102 * s, hombro_y + 28 * s)
            m_der = (px + 170 * s, hombro_y - 4 * s + math.sin(t_anim * 6.0) * 6 * s)
        else:
            # Señala hacia la izquierda con el brazo izquierdo
            c_izq = (px - 102 * s, hombro_y + 28 * s)
            m_izq = (px - 170 * s, hombro_y - 4 * s + math.sin(t_anim * 6.0) * 6 * s)
            c_der = (px + 84 * s, hombro_y + 78 * s)
            m_der = (px + 80 * s, hombro_y + 128 * s)
    elif accion == "asustado":
        c_izq = (px - 96 * s, hombro_y + 12 * s)
        m_izq = (px - 74 * s, cabeza_cy + 14 * s)
        c_der = (px + 96 * s, hombro_y + 12 * s)
        m_der = (px + 74 * s, cabeza_cy + 14 * s)
    elif accion == "celebrar":
        c_izq = (px - 92 * s, hombro_y - 26 * s + gesto * 0.5)
        m_izq = (px - 108 * s, hombro_y - 96 * s - gesto)
        c_der = (px + 92 * s, hombro_y - 26 * s - gesto * 0.5)
        m_der = (px + 108 * s, hombro_y - 96 * s + gesto)
    elif accion == "caminar":
        c_izq = (px - 80 * s, hombro_y + 72 * s - caminar_fase * 16 * s)
        m_izq = (px - 74 * s + caminar_fase * 22 * s, hombro_y + 132 * s)
        c_der = (px + 80 * s, hombro_y + 72 * s + caminar_fase * 16 * s)
        m_der = (px + 74 * s - caminar_fase * 22 * s, hombro_y + 132 * s)
    else:
        c_izq = (px - 82 * s, hombro_y + 76 * s)
        m_izq = (px - 78 * s, hombro_y + 132 * s + resp)
        c_der = (px + 82 * s, hombro_y + 76 * s)
        m_der = (px + 78 * s, hombro_y + 132 * s + resp)

    for h_pt, c_pt, m_pt in ((h_izq, c_izq, m_izq), (h_der, c_der, m_der)):
        g1 = int(22 * s) + W_LINE * 2
        g2 = int(20 * s) + W_LINE * 2
        draw.line([h_pt, c_pt], fill=OUTLINE, width=g1)
        draw.line([c_pt, m_pt], fill=OUTLINE, width=g2)
        for pt, g in ((h_pt, g1), (c_pt, g1), (m_pt, g2)):
            r = g / 2
            draw.ellipse([pt[0] - r, pt[1] - r, pt[0] + r, pt[1] + r], fill=OUTLINE)

    for h_pt, c_pt, m_pt in ((h_izq, c_izq, m_izq), (h_der, c_der, m_der)):
        g1 = int(22 * s)
        g2 = int(20 * s)
        draw.line([h_pt, c_pt], fill=ropa, width=g1)
        draw.line([c_pt, m_pt], fill=ropa, width=g2)
        for pt, g in ((h_pt, g1), (c_pt, g1), (m_pt, g2)):
            r = g / 2
            draw.ellipse([pt[0] - r, pt[1] - r, pt[0] + r, pt[1] + r], fill=ropa)
        rm = 16 * s
        draw.ellipse([m_pt[0] - rm, m_pt[1] - rm, m_pt[0] + rm, m_pt[1] + rm], fill=piel, outline=OUTLINE, width=W_LINE)

    # 4. Cuello y cabeza
    draw.rectangle([px - 16 * s, cabeza_cy + 34 * s, px + 16 * s, hombro_y + 10 * s], fill=piel, outline=OUTLINE, width=W_LINE)
    rc = 62 * s
    draw.ellipse([px - rc, cabeza_cy - rc, px + rc, cabeza_cy + rc], fill=piel, outline=OUTLINE, width=W_LINE)

    # Cabello base
    draw.pieslice([px - rc - 2 * s, cabeza_cy - rc - 6 * s, px + rc + 2 * s, cabeza_cy + 8 * s],
                  180, 360, fill=pelo, outline=OUTLINE, width=W_LINE)

    # Accesorios de cabeza (CORREGIDO: visera siempre sobre la frente)
    sombrero = ficha.get("sombrero", "ninguno")
    if sombrero in ("boina", "gorra"):
        top_y = cabeza_cy - rc - 18 * s
        borde_y = cabeza_cy - rc * 0.45
        draw.pieslice([px - rc - 4 * s, top_y, px + rc + 4 * s, borde_y + 12 * s],
                      180, 360, fill=pantalon, outline=OUTLINE, width=W_LINE)
        if dir_x > 0:
            draw.rounded_rectangle([px - 8 * s, borde_y - 6 * s, px + rc + 16 * s, borde_y + 8 * s],
                                   radius=int(7 * s), fill=acento, outline=OUTLINE, width=5)
        else:
            draw.rounded_rectangle([px - rc - 16 * s, borde_y - 6 * s, px + 8 * s, borde_y + 8 * s],
                                   radius=int(7 * s), fill=acento, outline=OUTLINE, width=5)
    elif sombrero == "casco":
        draw.pieslice([px - rc - 8 * s, cabeza_cy - rc - 16 * s, px + rc + 8 * s, cabeza_cy - 4 * s],
                      175, 365, fill=acento, outline=OUTLINE, width=W_LINE)

    # Barba opcional
    if ficha.get("barba", False):
        draw.pieslice([px - rc + 6 * s, cabeza_cy + 4 * s, px + rc - 6 * s, cabeza_cy + rc + 4 * s],
                      12, 168, fill=pelo, outline=OUTLINE, width=W_LINE - 1)

    # 5. Ojos y parpadeo
    parpadeo = ((t_anim + seed_id * 1.37) % 3.8) > 3.64
    ojo_y = cabeza_cy - 6 * s
    ojo_izq_x = px - 22 * s
    ojo_der_x = px + 22 * s

    if parpadeo:
        for ox in (ojo_izq_x, ojo_der_x):
            draw.line([(ox - 11 * s, ojo_y), (ox + 11 * s, ojo_y)], fill=OUTLINE, width=W_LINE)
    else:
        for ox in (ojo_izq_x, ojo_der_x):
            ro_x = 13 * s
            ro_y = 16 * s if expresion in ("sorprendido", "aterrado") else 12 * s
            draw.ellipse([ox - ro_x, ojo_y - ro_y, ox + ro_x, ojo_y + ro_y], fill=(255, 255, 255, 255), outline=OUTLINE, width=4)
            rp = 5.5 * s if expresion in ("sorprendido", "aterrado") else 6.5 * s
            draw.ellipse([ox - rp, ojo_y - rp, ox + rp, ojo_y + rp], fill=OUTLINE)

    if ficha.get("gafas", False):
        for ox in (ojo_izq_x, ojo_der_x):
            draw.ellipse([ox - 20 * s, ojo_y - 18 * s, ox + 20 * s, ojo_y + 18 * s], outline=OUTLINE, width=5)
        draw.line([(ojo_izq_x + 20 * s, ojo_y), (ojo_der_x - 20 * s, ojo_y)], fill=OUTLINE, width=5)

    # Cejas según expresión
    ceja_y = ojo_y - 24 * s
    if expresion == "enojado":
        draw.line([(ojo_izq_x - 14 * s, ceja_y - 6 * s), (ojo_izq_x + 14 * s, ceja_y + 6 * s)], fill=OUTLINE, width=6)
        draw.line([(ojo_der_x - 14 * s, ceja_y + 6 * s), (ojo_der_x + 14 * s, ceja_y - 6 * s)], fill=OUTLINE, width=6)
    elif expresion in ("sorprendido", "aterrado"):
        draw.line([(ojo_izq_x - 14 * s, ceja_y - 10 * s), (ojo_izq_x + 14 * s, ceja_y - 14 * s)], fill=OUTLINE, width=6)
        draw.line([(ojo_der_x - 14 * s, ceja_y - 14 * s), (ojo_der_x + 14 * s, ceja_y - 10 * s)], fill=OUTLINE, width=6)
    elif expresion == "triste":
        draw.line([(ojo_izq_x - 14 * s, ceja_y + 5 * s), (ojo_izq_x + 14 * s, ceja_y - 7 * s)], fill=OUTLINE, width=6)
        draw.line([(ojo_der_x - 14 * s, ceja_y - 7 * s), (ojo_der_x + 14 * s, ceja_y + 5 * s)], fill=OUTLINE, width=6)
    else:
        draw.line([(ojo_izq_x - 13 * s, ceja_y), (ojo_izq_x + 13 * s, ceja_y)], fill=OUTLINE, width=6)
        draw.line([(ojo_der_x - 13 * s, ceja_y), (ojo_der_x + 13 * s, ceja_y)], fill=OUTLINE, width=6)

    # 6. Boca sincronizada con la voz
    boca_y = cabeza_cy + 28 * s
    apertura = max(0.0, min(1.0, float(boca_abierta)))
    if apertura > 0.16:
        bw = (14 + 8 * apertura) * s
        bh = (6 + 18 * apertura) * s
        draw.ellipse([px - bw, boca_y - bh * 0.5, px + bw, boca_y + bh], fill=(95, 22, 28, 255), outline=OUTLINE, width=4)
    elif expresion in ("sorprendido", "aterrado"):
        draw.ellipse([px - 14 * s, boca_y - 8 * s, px + 14 * s, boca_y + 18 * s], fill=(95, 22, 28, 255), outline=OUTLINE, width=4)
    elif expresion in ("enojado", "triste"):
        draw.arc([px - 18 * s, boca_y - 2 * s, px + 18 * s, boca_y + 18 * s], 190, 350, fill=OUTLINE, width=6)
    else:
        draw.arc([px - 18 * s, boca_y - 12 * s, px + 18 * s, boca_y + 10 * s], 15, 165, fill=OUTLINE, width=6)

    return Image.alpha_composite(lienzo.convert("RGBA"), capa).convert("RGB")
