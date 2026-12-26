"""Diseño de sonido procedural 100% gratuito (sin copyright, sin descargas).

Genera:
- Cama musical atmosférica crepuscular (pad ambiental suave acorde al tono del video).
- Efectos de sonido de transición por escena (whoosh, boom, sparkle, wind).
"""

from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path
from typing import List, Tuple

SAMPLE_RATE = 44100


def _clamp16(x: float) -> int:
    if x > 1.0:
        return 32767
    if x < -1.0:
        return -32768
    return int(x * 32767.0)


def _write_stereo_wav(path: Path, left: List[float], right: List[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray(len(left) * 4)
    pack = struct.pack_into
    for i, (lv, rv) in enumerate(zip(left, right, strict=False)):
        pack("<hh", frames, i * 4, _clamp16(lv), _clamp16(rv))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(frames))


def _mix_sfx_into(
    left: List[float],
    right: List[float],
    start_sec: float,
    kind: str,
    rng: random.Random,
) -> None:
    k = (kind or "none").strip().lower()
    if k == "none" or k == "ninguno":
        return

    total_n = len(left)
    s0 = max(0, int(start_sec * SAMPLE_RATE))

    if k == "whoosh":
        dur = 0.46
        n = min(int(dur * SAMPLE_RATE), total_n - s0)
        lp_l = 0.0
        lp_r = 0.0
        for i in range(max(0, n)):
            u = i / max(1, n - 1)
            env = math.sin(u * math.pi) ** 1.7
            # Filtro suave que sube y baja imitando un barrido de aire
            alpha = 0.03 + 0.16 * math.sin(u * math.pi)
            noise_l = rng.uniform(-1.0, 1.0)
            noise_r = rng.uniform(-1.0, 1.0)
            lp_l += alpha * (noise_l - lp_l)
            lp_r += alpha * (noise_r - lp_r)
            pan = 0.65 + 0.35 * math.sin((u - 0.5) * math.pi)
            left[s0 + i] += lp_l * env * 0.24 * (1.2 - pan * 0.5)
            right[s0 + i] += lp_r * env * 0.24 * pan

    elif k == "boom":
        dur = 0.72
        n = min(int(dur * SAMPLE_RATE), total_n - s0)
        phase = 0.0
        for i in range(max(0, n)):
            t = i / float(SAMPLE_RATE)
            freq = 108.0 * math.exp(-t * 4.2) + 34.0
            phase += 2.0 * math.pi * freq / SAMPLE_RATE
            env = math.exp(-t * 4.8) * min(1.0, t / 0.012)
            val = math.tanh(math.sin(phase) * 1.6) * env * 0.26
            left[s0 + i] += val
            right[s0 + i] += val

    elif k == "sparkle":
        dur = 0.62
        n = min(int(dur * SAMPLE_RATE), total_n - s0)
        freqs = (880.0, 1174.66, 1318.51, 1760.0)
        for i in range(max(0, n)):
            t = i / float(SAMPLE_RATE)
            val_l = 0.0
            val_r = 0.0
            for j, f in enumerate(freqs):
                td = t - j * 0.045
                if td <= 0:
                    continue
                env = math.exp(-td * 6.5) * min(1.0, td / 0.008)
                tone = math.sin(2.0 * math.pi * f * td) * env * 0.045
                if j % 2 == 0:
                    val_l += tone
                    val_r += tone * 0.7
                else:
                    val_l += tone * 0.7
                    val_r += tone
            left[s0 + i] += val_l
            right[s0 + i] += val_r

    elif k == "wind":
        dur = 0.85
        n = min(int(dur * SAMPLE_RATE), total_n - s0)
        lp = 0.0
        for i in range(max(0, n)):
            u = i / max(1, n - 1)
            env = math.sin(u * math.pi) ** 1.2
            noise = rng.uniform(-1.0, 1.0)
            lp += 0.025 * (noise - lp)
            left[s0 + i] += lp * env * 0.16
            right[s0 + i] += lp * env * 0.16


def generate_ambient_and_sfx(
    out_wav: Path,
    total_duration: float,
    sfx_events: List[Tuple[float, str]],
    mood: str = "crepusculo",
) -> Path:
    """Genera pista estéreo de ambiente + SFX sincronizados para mezclar bajo la voz."""
    dur = max(1.0, float(total_duration))
    n = int(round(dur * SAMPLE_RATE))
    left = [0.0] * n
    right = [0.0] * n
    rng = random.Random(2026)

    # Acordes suaves según el ambiente (frecuencias graves cálidas en Hz)
    chord_map = {
        "crepusculo": (110.0, 164.81, 196.0, 261.63),   # Am7
        "noche": (98.0, 146.83, 196.0, 233.08),         # Gm
        "misterio": (92.5, 138.59, 185.0, 220.0),       # F#m
        "atardecer": (130.81, 164.81, 196.0, 246.94),   # Cmaj7
        "bosque": (110.0, 146.83, 164.81, 220.0),       # Asus4
        "oceano": (87.31, 130.81, 174.61, 207.65),      # Fm
        "fuego": (82.41, 123.47, 164.81, 196.0),        # Em
        "nieve": (130.81, 196.0, 233.08, 293.66),       # Cm9 feel
    }
    freqs = chord_map.get((mood or "crepusculo").strip().lower(), chord_map["crepusculo"])

    # Dos fases ligeramente desafinadas por voz para amplitud estéreo cálida
    two_pi_sr = 2.0 * math.pi / SAMPLE_RATE
    lp_wind = 0.0
    fade_in = int(0.8 * SAMPLE_RATE)
    fade_out = int(1.6 * SAMPLE_RATE)

    for i in range(n):
        t = i / float(SAMPLE_RATE)
        # Envolvente general entrada/salida
        env = 1.0
        if i < fade_in:
            env = i / float(max(1, fade_in))
        elif i > n - fade_out:
            env = (n - i) / float(max(1, fade_out))

        # Respiración lenta del pad
        lfo = 0.72 + 0.28 * math.sin(2.0 * math.pi * 0.14 * t)
        pad_l = 0.0
        pad_r = 0.0
        for j, f in enumerate(freqs):
            w_amp = 0.032 if j == 0 else (0.020 if j == 1 else 0.013)
            det = 0.35 + j * 0.12
            pad_l += math.sin(two_pi_sr * (f - det) * i + j * 0.7) * w_amp
            pad_r += math.sin(two_pi_sr * (f + det) * i + j * 1.1) * w_amp

        # Brisa ultra sutil de fondo
        lp_wind += 0.008 * (rng.uniform(-1.0, 1.0) - lp_wind)
        wind = lp_wind * 0.035

        left[i] = (pad_l * lfo + wind) * env
        right[i] = (pad_r * lfo + wind) * env

    # Mezclar SFX de transición en los timestamps exactos de cada escena
    for ts, kind in sfx_events:
        _mix_sfx_into(left, right, ts, kind, rng)

    _write_stereo_wav(out_wav, left, right)
    return out_wav
