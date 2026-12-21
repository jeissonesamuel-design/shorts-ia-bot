"""Generador de imágenes 3D estilizadas gratuito con cascada multi-proveedor.

Prioridad automática:
1. Cloudflare Workers AI (FLUX.1 [schnell]) — si existen CF_ACCOUNT_ID y CF_API_TOKEN.
2. Pollinations (gen.pollinations.ai) — si existe POLLINATIONS_API_KEY.
3. Hugging Face Inference (FLUX.1 [schnell]) — si existe HF_TOKEN.
4. AI Horde (aihorde.net/api/v2) — 100% GRATIS sin API key (o más rápido con AI_HORDE_API_KEY).
5. Respaldo procedural crepuscular low-poly en Pillow — si todos los servicios fallan en una escena.
"""

from __future__ import annotations

import base64
import io
import math
import os
import random
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps, ImageStat

TARGET_W = int(os.getenv("WIDTH", "1080"))
TARGET_H = int(os.getenv("HEIGHT", "1920"))

CF_ACCOUNT_ID = os.getenv("CF_ACCOUNT_ID", "").strip()
CF_API_TOKEN = os.getenv("CF_API_TOKEN", "").strip()
CF_IMAGE_MODEL = os.getenv("CF_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell").strip() or "@cf/black-forest-labs/flux-1-schnell"
CF_IMAGE_STEPS = max(2, min(8, int(os.getenv("CF_IMAGE_STEPS", "6"))))

POLLINATIONS_API_KEY = os.getenv("POLLINATIONS_API_KEY", "").strip()
POLLINATIONS_MODEL = os.getenv("POLLINATIONS_MODEL", "flux").strip() or "flux"

HF_TOKEN = os.getenv("HF_TOKEN", "").strip()
HF_IMAGE_MODEL = os.getenv("HF_IMAGE_MODEL", "black-forest-labs/FLUX.1-schnell").strip() or "black-forest-labs/FLUX.1-schnell"

AI_HORDE_API = "https://aihorde.net/api/v2"
AI_HORDE_API_KEY = os.getenv("AI_HORDE_API_KEY", "").strip() or "0000000000"
AI_HORDE_CLIENT_AGENT = os.getenv("AI_HORDE_CLIENT_AGENT", "shorts-ia-bot:2.0:github.com/jeissonesamuel-design/shorts-ia-bot").strip()
AI_HORDE_MAX_WAIT = max(60, min(600, int(os.getenv("AI_HORDE_MAX_WAIT", "280"))))
AI_HORDE_MODELS_RAW = os.getenv("AI_HORDE_MODELS", "").strip()

DEFAULT_NEGATIVE_PROMPT = (
    "text, caption, subtitle, watermark, logo, signature, username, ui, frame, border, "
    "blurry, distorted, deformed, extra limbs, ugly, 2d flat cartoon outline, comic panel, "
    "nsfw, gore, low quality, cropped head"
)

# Paletas por ambiente para el respaldo procedural crepuscular
AMBIENT_PALETTES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "crepusculo": {
        "sky_top": (22, 16, 48),
        "sky_mid": (78, 42, 98),
        "sky_bot": (232, 128, 86),
        "far_mtn": (42, 34, 68),
        "mid_mtn": (28, 36, 56),
        "tree_dark": (16, 36, 32),
        "tree_lit": (34, 68, 52),
        "ground": (38, 62, 38),
        "accent": (255, 198, 130),
    },
    "noche": {
        "sky_top": (8, 12, 32),
        "sky_mid": (24, 34, 72),
        "sky_bot": (62, 74, 120),
        "far_mtn": (18, 26, 52),
        "mid_mtn": (14, 22, 42),
        "tree_dark": (10, 24, 34),
        "tree_lit": (24, 48, 62),
        "ground": (20, 38, 40),
        "accent": (186, 218, 255),
    },
    "atardecer": {
        "sky_top": (46, 20, 56),
        "sky_mid": (154, 58, 72),
        "sky_bot": (252, 168, 84),
        "far_mtn": (84, 38, 60),
        "mid_mtn": (52, 30, 46),
        "tree_dark": (30, 24, 28),
        "tree_lit": (64, 42, 34),
        "ground": (56, 48, 30),
        "accent": (255, 222, 146),
    },
    "misterio": {
        "sky_top": (14, 12, 36),
        "sky_mid": (46, 26, 78),
        "sky_bot": (118, 66, 132),
        "far_mtn": (34, 24, 56),
        "mid_mtn": (24, 22, 44),
        "tree_dark": (16, 26, 36),
        "tree_lit": (38, 52, 68),
        "ground": (28, 38, 36),
        "accent": (196, 162, 255),
    },
    "bosque": {
        "sky_top": (18, 28, 46),
        "sky_mid": (44, 72, 82),
        "sky_bot": (182, 142, 108),
        "far_mtn": (34, 54, 56),
        "mid_mtn": (24, 46, 40),
        "tree_dark": (14, 36, 28),
        "tree_lit": (38, 78, 54),
        "ground": (38, 68, 40),
        "accent": (248, 214, 148),
    },
    "oceano": {
        "sky_top": (10, 24, 54),
        "sky_mid": (20, 68, 108),
        "sky_bot": (78, 162, 188),
        "far_mtn": (16, 52, 82),
        "mid_mtn": (12, 40, 66),
        "tree_dark": (10, 32, 54),
        "tree_lit": (24, 74, 104),
        "ground": (14, 48, 70),
        "accent": (146, 232, 255),
    },
    "fuego": {
        "sky_top": (32, 10, 24),
        "sky_mid": (108, 28, 26),
        "sky_bot": (242, 108, 42),
        "far_mtn": (62, 22, 26),
        "mid_mtn": (38, 18, 20),
        "tree_dark": (24, 14, 14),
        "tree_lit": (64, 28, 18),
        "ground": (42, 24, 18),
        "accent": (255, 194, 88),
    },
    "nieve": {
        "sky_top": (20, 28, 60),
        "sky_mid": (62, 84, 128),
        "sky_bot": (212, 196, 218),
        "far_mtn": (78, 92, 126),
        "mid_mtn": (52, 68, 98),
        "tree_dark": (24, 44, 56),
        "tree_lit": (142, 168, 192),
        "ground": (196, 210, 226),
        "accent": (255, 246, 228),
    },
}


def build_3d_prompt(scene_prompt: str, style_bible: str, protagonist: str, ambiente: str) -> str:
    """Construye un prompt cohesivo en estilo 3D low-poly crepuscular (@pingucuriosso)."""
    amb_hints = {
        "crepusculo": "twilight starry purple-to-warm-orange sunset sky, soft dusk glow on the horizon",
        "noche": "deep starry midnight indigo sky, soft glowing moon, cool blue moonlight rim light",
        "atardecer": "golden warm sunset sky, dramatic orange and magenta clouds, warm rim lighting",
        "misterio": "misty violet twilight atmosphere, glowing ethereal particles, cinematic moody fog",
        "bosque": "enchanted low-poly pine forest, layered mountain silhouettes, soft sunbeams through mist",
        "oceano": "stylized deep twilight ocean, glowing bioluminescent teal water, moody volumetric light",
        "fuego": "dramatic volcanic ember twilight, warm glowing orange light, smoky dark sky",
        "nieve": "winter twilight snow forest, frosted low-poly pines, soft purple-pink aurora sky",
    }
    amb_txt = amb_hints.get((ambiente or "crepusculo").strip().lower(), amb_hints["crepusculo"])

    parts = [
        scene_prompt.strip(),
    ]
    if protagonist and protagonist.strip().lower() not in scene_prompt.strip().lower()[:60]:
        parts.append(f"featuring {protagonist.strip()}")
    parts.append(amb_txt)
    parts.append(
        style_bible.strip()
        or "stylized 3D low-poly render, Blender Cycles aesthetic, faceted pine trees and layered mountains, textured tactile 3D subject, soft volumetric fog, cinematic depth of field"
    )
    parts.append("vertical 9:16 portrait composition, subject framed in lower-center leaving clean sky space at top, ultra clean, no text, no watermark, no logos")
    return ", ".join(p for p in parts if p)


def _is_bad_image(img: Image.Image) -> bool:
    """Detecta imágenes negras (ej. filtro NSFW de AI Horde) o corruptas/sólidas."""
    try:
        rgb = img.convert("RGB").resize((128, 128))
        stat = ImageStat.Stat(rgb)
        mean_luma = sum(stat.mean) / 3.0
        std_luma = sum(stat.stddev) / 3.0
        if mean_luma < 10.0 and std_luma < 12.0:
            return True
        if std_luma < 5.0:
            return True
        return False
    except Exception:
        return True


def _postprocess_to_vertical(img: Image.Image, out_path: Path, width: int = TARGET_W, height: int = TARGET_H) -> Path:
    """Escala y recorta a 1080x1920 conservando nitidez y composición vertical."""
    rgb = img.convert("RGB")
    fitted = ImageOps.fit(
        rgb,
        (int(width), int(height)),
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.54),
    )
    # Realce sutil de nitidez y contraste tras el reescalado
    fitted = fitted.filter(ImageFilter.UnsharpMask(radius=1.4, percent=70, threshold=4))
    fitted = ImageEnhance.Contrast(fitted).enhance(1.05)
    fitted = ImageEnhance.Color(fitted).enhance(1.06)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fitted.save(out_path, format="PNG", optimize=False)
    return out_path


# ---------------------------------------------------------------------------
# Proveedor 1: Cloudflare Workers AI (FLUX.1 [schnell] — gratis ~170/día)
# ---------------------------------------------------------------------------
def _generate_cloudflare(prompt: str, out_path: Path) -> Tuple[bool, str]:
    if not (CF_ACCOUNT_ID and CF_API_TOKEN):
        return False, "sin credenciales CF"
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/{CF_IMAGE_MODEL}"
    headers = {
        "Authorization": f"Bearer {CF_API_TOKEN}",
        "Content-Type": "application/json",
    }
    payload: Dict[str, Any] = {"prompt": prompt[:2000]}
    if "flux-1-schnell" in CF_IMAGE_MODEL:
        payload["steps"] = CF_IMAGE_STEPS
    elif "stable-diffusion" in CF_IMAGE_MODEL:
        payload["width"] = 768
        payload["height"] = 1344
        payload["num_steps"] = 20

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=90)
        if not resp.ok:
            return False, f"CF HTTP {resp.status_code}: {resp.text[:180]}"

        ctype = (resp.headers.get("Content-Type") or "").lower()
        if ctype.startswith("image/"):
            img = Image.open(io.BytesIO(resp.content))
        else:
            data = resp.json()
            b64 = ((data.get("result") or {}).get("image")) or ""
            if not b64:
                return False, f"CF sin imagen: {str(data)[:160]}"
            raw = base64.b64decode(b64)
            img = Image.open(io.BytesIO(raw))

        if _is_bad_image(img):
            return False, "CF devolvió imagen negra o inválida"
        _postprocess_to_vertical(img, out_path)
        return True, f"Cloudflare ({CF_IMAGE_MODEL.split('/')[-1]})"
    except Exception as exc:
        return False, f"CF error: {exc}"


# ---------------------------------------------------------------------------
# Proveedor 2: Pollinations (gen.pollinations.ai — requiere API key)
# ---------------------------------------------------------------------------
def _generate_pollinations(prompt: str, out_path: Path, seed: int) -> Tuple[bool, str]:
    if not POLLINATIONS_API_KEY:
        return False, "sin POLLINATIONS_API_KEY"
    url = f"https://gen.pollinations.ai/image/{quote(prompt[:1500], safe='')}"
    headers = {"Authorization": f"Bearer {POLLINATIONS_API_KEY}"}
    params = {
        "model": POLLINATIONS_MODEL,
        "width": 768,
        "height": 1344,
        "nologo": "true",
        "safe": "true",
        "seed": seed,
    }
    try:
        resp = requests.get(url, headers=headers, params=params, timeout=120)
        if not resp.ok:
            return False, f"Pollinations HTTP {resp.status_code}: {resp.text[:160]}"
        img = Image.open(io.BytesIO(resp.content))
        if _is_bad_image(img):
            return False, "Pollinations devolvió imagen negra/inválida"
        _postprocess_to_vertical(img, out_path)
        return True, f"Pollinations ({POLLINATIONS_MODEL})"
    except Exception as exc:
        return False, f"Pollinations error: {exc}"


# ---------------------------------------------------------------------------
# Proveedor 3: Hugging Face Inference Providers (requiere HF_TOKEN)
# ---------------------------------------------------------------------------
def _generate_hf(prompt: str, out_path: Path) -> Tuple[bool, str]:
    if not HF_TOKEN:
        return False, "sin HF_TOKEN"
    url = f"https://router.huggingface.co/hf-inference/models/{HF_IMAGE_MODEL}"
    headers = {
        "Authorization": f"Bearer {HF_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "inputs": prompt[:1500],
        "parameters": {"width": 768, "height": 1344, "num_inference_steps": 4},
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=120)
        if not resp.ok:
            return False, f"HF HTTP {resp.status_code}: {resp.text[:160]}"
        img = Image.open(io.BytesIO(resp.content))
        if _is_bad_image(img):
            return False, "HF devolvió imagen negra/inválida"
        _postprocess_to_vertical(img, out_path)
        return True, f"HuggingFace ({HF_IMAGE_MODEL.split('/')[-1]})"
    except Exception as exc:
        return False, f"HF error: {exc}"


# ---------------------------------------------------------------------------
# Proveedor 4: AI Horde (100% gratis, sin API key requerida) — envío paralelo
# ---------------------------------------------------------------------------
def _horde_headers() -> Dict[str, str]:
    return {
        "apikey": AI_HORDE_API_KEY,
        "Client-Agent": AI_HORDE_CLIENT_AGENT,
        "Content-Type": "application/json",
    }


def _generate_batch_ai_horde(
    items: List[Tuple[int, str, Path]],
) -> Dict[int, str]:
    """Envía todos los prompts pendientes a AI Horde en paralelo y descarga resultados."""
    if not items:
        return {}

    is_anon = AI_HORDE_API_KEY == "0000000000"
    # Límite anónimo de AI Horde: max 580x580. 384x576 es 2:3 vertical (múltiplo de 64) y rápido.
    req_w, req_h = (384, 576) if is_anon else (576, 1024)
    steps = 20 if is_anon else 26
    models_cfg = [m.strip() for m in AI_HORDE_MODELS_RAW.split(",") if m.strip()]

    headers = _horde_headers()
    jobs: Dict[int, Tuple[str, Path]] = {}

    for idx, prompt, out_path in items:
        full_prompt = f"{prompt} ### {DEFAULT_NEGATIVE_PROMPT}"
        body: Dict[str, Any] = {
            "prompt": full_prompt[:1200],
            "params": {
                "width": req_w,
                "height": req_h,
                "steps": steps,
                "cfg_scale": 7.0,
                "sampler_name": "k_euler_a",
                "n": 1,
            },
            "nsfw": False,
            "censor_nsfw": True,
            "r2": True,
            "shared": False,
        }
        if models_cfg:
            body["models"] = models_cfg

        try:
            resp = requests.post(f"{AI_HORDE_API}/generate/async", headers=headers, json=body, timeout=30)
            if resp.ok:
                job_id = resp.json().get("id")
                if job_id:
                    jobs[idx] = (job_id, out_path)
                    print(f"[HORDE] Escena {idx:02d} en cola ({req_w}x{req_h}, id={job_id[:8]})")
                else:
                    print(f"[WARN] AI Horde escena {idx:02d} sin job id: {resp.text[:160]}")
            else:
                print(f"[WARN] AI Horde escena {idx:02d} HTTP {resp.status_code}: {resp.text[:180]}")
        except Exception as exc:
            print(f"[WARN] AI Horde error enviando escena {idx:02d}: {exc}")

    if not jobs:
        return {}

    done_sources: Dict[int, str] = {}
    pending = dict(jobs)
    deadline = time.time() + AI_HORDE_MAX_WAIT

    while pending and time.time() < deadline:
        time.sleep(8)
        finished_now: List[int] = []
        for idx, (job_id, out_path) in list(pending.items()):
            try:
                chk = requests.get(f"{AI_HORDE_API}/generate/check/{job_id}", headers=headers, timeout=20)
                if not chk.ok:
                    continue
                cdata = chk.json()
                if cdata.get("faulted"):
                    print(f"[WARN] AI Horde escena {idx:02d} faulted.")
                    finished_now.append(idx)
                    continue
                if cdata.get("done"):
                    st = requests.get(f"{AI_HORDE_API}/generate/status/{job_id}", headers=headers, timeout=25)
                    finished_now.append(idx)
                    if not st.ok:
                        continue
                    gens = st.json().get("generations") or []
                    if not gens:
                        continue
                    gen0 = gens[0]
                    if gen0.get("censored"):
                        print(f"[WARN] AI Horde escena {idx:02d} marcada como censored; se usará respaldo.")
                        continue
                    img_ref = str(gen0.get("img") or "")
                    if not img_ref:
                        continue
                    if img_ref.startswith("http"):
                        ir = requests.get(img_ref, timeout=45)
                        if not ir.ok:
                            continue
                        raw_bytes = ir.content
                    else:
                        raw_bytes = base64.b64decode(img_ref)

                    img = Image.open(io.BytesIO(raw_bytes))
                    if _is_bad_image(img):
                        print(f"[WARN] AI Horde escena {idx:02d} devolvió imagen negra/vacía; se usará respaldo.")
                        continue

                    _postprocess_to_vertical(img, out_path)
                    model_used = str(gen0.get("model") or "SD")
                    done_sources[idx] = f"AI Horde ({model_used[:22]})"
                    print(f"[HORDE] Escena {idx:02d} lista con {model_used}!")
            except Exception as exc:
                print(f"[WARN] AI Horde poll escena {idx:02d}: {exc}")

        for idx in finished_now:
            pending.pop(idx, None)

        if pending:
            remaining = max(0, int(deadline - time.time()))
            print(f"[HORDE] Esperando {len(pending)} escena(s)... ({remaining}s restantes)")

    if pending:
        print(f"[WARN] AI Horde expiró esperando {len(pending)} escena(s).")
    return done_sources


# ---------------------------------------------------------------------------
# Proveedor 5 (Respaldo): Escena low-poly crepuscular procedural en Pillow
# ---------------------------------------------------------------------------
def _lerp_color(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    u = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * u),
        int(c1[1] + (c2[1] - c1[1]) * u),
        int(c1[2] + (c2[2] - c1[2]) * u),
    )


def _draw_lowpoly_pine(
    draw: ImageDraw.ImageDraw,
    cx: float,
    base_y: float,
    height: float,
    width: float,
    dark_col: Tuple[int, int, int],
    lit_col: Tuple[int, int, int],
) -> None:
    trunk_w = max(6, width * 0.14)
    trunk_h = height * 0.20
    draw.rectangle(
        [cx - trunk_w / 2, base_y - trunk_h, cx + trunk_w / 2, base_y],
        fill=(max(0, dark_col[0] - 8), max(0, dark_col[1] - 10), max(0, dark_col[2] - 10)),
    )
    tiers = 3
    for t in range(tiers):
        frac = t / float(tiers)
        tier_y_bot = base_y - trunk_h * 0.7 - frac * height * 0.56
        tier_y_top = tier_y_bot - height * (0.44 - frac * 0.06)
        hw = width * (0.52 - frac * 0.12)
        # Cara izquierda en sombra, derecha iluminada por el horizonte
        draw.polygon([(cx, tier_y_top), (cx - hw, tier_y_bot), (cx, tier_y_bot + 10)], fill=dark_col)
        draw.polygon([(cx, tier_y_top), (cx + hw, tier_y_bot), (cx, tier_y_bot + 10)], fill=lit_col)


def render_procedural_twilight_png(
    out_path: Path,
    ambiente: str = "crepusculo",
    seed: int = 1,
    width: int = TARGET_W,
    height: int = TARGET_H,
) -> Path:
    """Genera un paisaje vertical crepuscular low-poly limpio y atmosférico si fallan las APIs."""
    rng = random.Random(seed)
    pal = AMBIENT_PALETTES.get((ambiente or "crepusculo").strip().lower(), AMBIENT_PALETTES["crepusculo"])
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img, "RGBA")

    # 1. Cielo degradado crepuscular en 3 tramos
    horizon_y = int(height * 0.60)
    for y in range(height):
        if y < horizon_y * 0.58:
            t = y / max(1, horizon_y * 0.58)
            col = _lerp_color(pal["sky_top"], pal["sky_mid"], t)
        elif y < horizon_y:
            t = (y - horizon_y * 0.58) / max(1, horizon_y * 0.42)
            col = _lerp_color(pal["sky_mid"], pal["sky_bot"], t)
        else:
            t = (y - horizon_y) / max(1, height - horizon_y)
            col = _lerp_color(pal["sky_bot"], pal["ground"], t * 0.65)
        draw.line([(0, y), (width, y)], fill=col)

    # 2. Estrellas suaves en la mitad superior
    for _ in range(95):
        sx = rng.randint(20, width - 20)
        sy = rng.randint(20, int(horizon_y * 0.72))
        sr = rng.choice([1.5, 2.0, 2.5, 3.2])
        alpha = rng.randint(90, 235)
        draw.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 248, 235, alpha))

    # 3. Astro brillante (luna / sol de atardecer) con halo difuminado suave
    orb_x = rng.randint(int(width * 0.28), int(width * 0.72))
    orb_y = rng.randint(int(height * 0.24), int(height * 0.44))
    orb_r = rng.randint(76, 118)
    glow_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow_layer)
    for mult, alpha in ((3.0, 42), (2.2, 68), (1.55, 96)):
        rr = orb_r * mult
        g_draw.ellipse([orb_x - rr, orb_y - rr, orb_x + rr, orb_y + rr], fill=(*pal["accent"], alpha))
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=62))
    img = Image.alpha_composite(img.convert("RGBA"), glow_layer)
    draw = ImageDraw.Draw(img, "RGBA")
    draw.ellipse([orb_x - orb_r, orb_y - orb_r, orb_x + orb_r, orb_y + orb_r], fill=(*pal["accent"], 242))

    # 4. Montañas lejanas low-poly con caras de luz/sombra
    def draw_mtn_layer(base_y: int, peak_min: int, peak_max: int, col_base: Tuple[int, int, int], step: int) -> None:
        pts_x = list(range(-80, width + 180, step))
        peaks = [(x, base_y - rng.randint(peak_min, peak_max)) for x in pts_x]
        poly = [(-80, height)] + peaks + [(width + 180, height)]
        draw.polygon(poly, fill=col_base)
        lit = (min(255, col_base[0] + 24), min(255, col_base[1] + 20), min(255, col_base[2] + 30))
        for i in range(len(peaks) - 1):
            x0, y0 = peaks[i]
            x1, y1 = peaks[i + 1]
            if y0 < y1:
                draw.polygon([(x0, y0), (x1, y1), (x0 + (x1 - x0) * 0.25, base_y + 220)], fill=(*lit, 90))

    draw_mtn_layer(int(height * 0.62), 140, 340, pal["far_mtn"], 165)
    # Capa de neblina atmosférica entre montañas
    fog = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fg_draw = ImageDraw.Draw(fog)
    for y in range(int(height * 0.48), int(height * 0.72)):
        t = abs(y - height * 0.60) / (height * 0.12)
        alpha = int(max(0, 1.0 - t) * 78)
        fg_draw.line([(0, y), (width, y)], fill=(*pal["sky_bot"], alpha))
    img = Image.alpha_composite(img.convert("RGBA"), fog)
    draw = ImageDraw.Draw(img, "RGBA")

    draw_mtn_layer(int(height * 0.70), 90, 220, pal["mid_mtn"], 140)

    # 5. Terreno y colina suave en primer plano
    ground_y = int(height * 0.73)
    draw.ellipse([-260, ground_y - 40, width + 260, height + 360], fill=pal["ground"])
    hill_lit = (min(255, pal["ground"][0] + 24), min(255, pal["ground"][1] + 28), min(255, pal["ground"][2] + 18))
    draw.ellipse([int(width * 0.12), ground_y - 18, width + 320, height + 260], fill=(*hill_lit, 110))

    # 6. Pinos low-poly en planos (fondo y laterales para dejar respirar el centro)
    for i in range(9):
        tx = rng.randint(10, width - 10)
        ty = int(height * 0.745) + rng.randint(-12, 26)
        th = rng.randint(210, 340)
        _draw_lowpoly_pine(draw, tx, ty, th, th * 0.46, pal["tree_dark"], pal["tree_lit"])

    for tx in (rng.randint(20, 190), rng.randint(width - 190, width - 20)):
        ty = int(height * 0.86) + rng.randint(-18, 28)
        th = rng.randint(360, 490)
        _draw_lowpoly_pine(
            draw,
            tx,
            ty,
            th,
            th * 0.48,
            (max(0, pal["tree_dark"][0] - 6), max(0, pal["tree_dark"][1] - 6), max(0, pal["tree_dark"][2] - 6)),
            pal["tree_dark"],
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_path, format="PNG")
    return out_path


# ---------------------------------------------------------------------------
# Orquestador principal de imágenes por escena
# ---------------------------------------------------------------------------
def generate_scene_images(
    escenas: List[Dict[str, Any]],
    style_bible: str,
    protagonist: str,
    out_dir: Path,
) -> Tuple[List[Path], List[str]]:
    """Genera 1 imagen vertical 1080x1920 por escena con cascada 100% gratuita."""
    out_dir.mkdir(parents=True, exist_ok=True)
    n = len(escenas)
    paths: List[Path] = [out_dir / f"scene_{i+1:02d}.png" for i in range(n)]
    prompts: List[str] = [
        build_3d_prompt(
            str(sc.get("prompt_imagen_en") or sc.get("narracion") or ""),
            style_bible=style_bible,
            protagonist=protagonist,
            ambiente=str(sc.get("ambiente") or "crepusculo"),
        )
        for sc in escenas
    ]
    sources: List[str] = [""] * n

    def _try_direct_apis(idx: int) -> Tuple[int, Optional[str]]:
        prompt = prompts[idx]
        out_p = paths[idx]
        seed = 1000 + idx * 73

        if CF_ACCOUNT_ID and CF_API_TOKEN:
            ok, msg = _generate_cloudflare(prompt, out_p)
            if ok:
                return idx, msg
            print(f"[WARN] Escena {idx+1:02d}: {msg}")

        if POLLINATIONS_API_KEY:
            ok, msg = _generate_pollinations(prompt, out_p, seed=seed)
            if ok:
                return idx, msg
            print(f"[WARN] Escena {idx+1:02d}: {msg}")

        if HF_TOKEN:
            ok, msg = _generate_hf(prompt, out_p)
            if ok:
                return idx, msg
            print(f"[WARN] Escena {idx+1:02d}: {msg}")

        return idx, None

    # Fase A: APIs directas rápidas (si están configuradas)
    if (CF_ACCOUNT_ID and CF_API_TOKEN) or POLLINATIONS_API_KEY or HF_TOKEN:
        with ThreadPoolExecutor(max_workers=3) as pool:
            futs = [pool.submit(_try_direct_apis, i) for i in range(n)]
            for fut in as_completed(futs):
                i, src = fut.result()
                if src:
                    sources[i] = src
                    print(f"[IMG] Escena {i+1:02d} lista via {src}")

    # Fase B: AI Horde en paralelo (100% gratis, sin necesidad de API key)
    horde_pending = [(i + 1, prompts[i], paths[i]) for i in range(n) if not sources[i]]
    if horde_pending:
        print(f"[INFO] Generando {len(horde_pending)} imagen(es) via AI Horde (gratis)...")
        horde_res = _generate_batch_ai_horde(horde_pending)
        for scene_num, src in horde_res.items():
            sources[scene_num - 1] = src

    # Fase C: Respaldo procedural crepuscular low-poly para cualquier escena faltante
    for i in range(n):
        if not sources[i] or not paths[i].exists():
            amb = str(escenas[i].get("ambiente") or "crepusculo")
            render_procedural_twilight_png(paths[i], ambiente=amb, seed=42 + i * 17)
            sources[i] = "Procedural 3D Low-Poly"
            print(f"[FALLBACK] Escena {i+1:02d} generada con paisaje crepuscular procedural.")

    return paths, sources
