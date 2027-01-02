# Synthesized music bed + SFX stems. usage (project root): python3 scripts/audio.py cues.py   -> audio/music.wav, audio/sfx.wav
# The cues file defines SEC (music sections), optional PROG/BPM, BRAAMS (hit times) and sfx_cues() -> [(t, signal, gain)].
import numpy as np, wave, subprocess, json, sys, os
os.makedirs("audio", exist_ok=True)
CUES = sys.argv[1] if len(sys.argv) > 1 else "cues.py"
SR = 48000
DUR = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", "voice.wav"]).decode())
N = int(round(DUR * SR))
rng = np.random.default_rng(7)
F = lambda fr: fr / 30.0  # frames -> seconds

def env(n, a=0.005, d=0.2, s=0.0, r=0.05, hold=0.0):
    t = np.arange(n) / SR
    e = np.where(t < a, t / max(a, 1e-6), 1.0)
    e = np.where(t >= a, s + (1 - s) * np.exp(-(t - a) / max(d, 1e-6)), e)
    if hold:
        rel = t > hold
        e[rel] *= np.exp(-(t[rel] - hold) / max(r, 1e-6))
    return e
def lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR); y = np.zeros_like(x); s = 0.0
    for i in range(len(x)): s = (1 - a) * x[i] + a * s; y[i] = s
    return y
def lpf(x, fc, passes=2):  # fast one-pole via cumulative filter (scipy-free) using lfilter-like vectorization in chunks
    from numpy.lib.stride_tricks import sliding_window_view  # noqa
    a = np.exp(-2 * np.pi * fc / SR)
    for _ in range(passes):
        # vectorized by blocks with exponential kernel convolution
        k = int(min(len(x), max(64, 6 * SR / (2 * np.pi * fc))))
        ker = (1 - a) * a ** np.arange(k)
        y = np.convolve(x, ker)[: len(x)]
        x = y
    return x
def hpf(x, fc): return x - lpf(x, fc, 1)
def noise(n): return rng.standard_normal(n)
def put(buf, t, sig, g=1.0):
    i = int(round(t * SR))
    if i >= len(buf): return
    j = min(len(buf), i + len(sig)); buf[i:j] += g * sig[: j - i]
def tone(freq, dur, wave_="sine", ph=0):
    t = np.arange(int(dur * SR)) / SR
    f = np.broadcast_to(freq, t.shape) if np.ndim(freq) else np.full(t.shape, freq)
    p = 2 * np.pi * np.cumsum(f) / SR + ph
    if wave_ == "sine": return np.sin(p)
    if wave_ == "saw": return 2 * ((p / (2 * np.pi)) % 1) - 1
    if wave_ == "sq": return np.sign(np.sin(p))
    if wave_ == "tri": return 2 * np.abs(2 * ((p / (2 * np.pi)) % 1) - 1) - 1

# ---------------- instruments ----------------
def kick(): n = int(0.35 * SR); t = np.arange(n) / SR; return np.sin(2 * np.pi * (45 + 90 * np.exp(-t * 30)) * t) * np.exp(-t * 9)
def snare(): n = int(0.22 * SR); t = np.arange(n) / SR; return (0.7 * hpf(noise(n), 1500) + 0.4 * np.sin(2 * np.pi * 190 * t)) * np.exp(-t * 18)
def hat(): n = int(0.06 * SR); return hpf(noise(n), 6000) * np.exp(-np.arange(n) / SR * 70)
def pluck(f, dur=0.4, bright=0.5):
    n = int(dur * SR); L = max(2, int(SR / f)); buf = rng.uniform(-1, 1, L); out = np.empty(n)
    for i in range(n): out[i] = buf[i % L]; buf[i % L] = 0.5 * (buf[i % L] + buf[(i + 1) % L]) * (0.994 + 0.005 * bright)
    return out * np.exp(-np.arange(n) / SR * 3)
_pl = {}
def plk(f, dur=0.4):
    k = (round(f, 1), dur)
    if k not in _pl: _pl[k] = pluck(f, dur)
    return _pl[k]
def brass(fs, dur):
    x = sum(tone(f * (1 + 0.002 * k), dur, "saw") for k, f in enumerate(fs)) / len(fs)
    x = lpf(x, 1400, 2)
    n = len(x); a = int(0.06 * SR); e = np.ones(n); e[:a] = np.linspace(0, 1, a); e[-int(0.1 * SR):] *= np.linspace(1, 0, int(0.1 * SR))
    return x * e
def bell(f, dur=1.2):
    t = np.arange(int(dur * SR)) / SR
    return sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-t * d) for a, m, d in [(1, 1, 3), (0.5, 2.76, 5), (0.3, 5.4, 8), (0.2, 8.9, 12)])

NOTE = lambda n: 440 * 2 ** ((n - 69) / 12)
import os


music = np.zeros(N)
BPM = 128; beat = 60 / BPM; bar = 4 * beat
PROG = [(45, [57, 60, 64]), (41, [57, 60, 65]), (43, [55, 59, 62]), (40, [55, 59, 64])]  # Am F G Em
def bassn(f, d): x = lpf(tone(f, d, "saw") * 0.7 + tone(f / 2, d, "sq") * 0.3, 500, 1); n = len(x); e = np.exp(-np.arange(n) / SR * 5); return x * e
def stab(fs, d=0.22):
    x = sum(tone(f * (1 + 0.003 * k), d, "saw") for k, f in enumerate(fs)) / len(fs); x = lpf(x, 2400, 1); n = len(x); return x * np.exp(-np.arange(n) / SR * 9)
def braam(root, d=2.2):
    t = np.arange(int(d * SR)) / SR; x = sum(tone(NOTE(root + o), d, "saw") for o in (-12, 0, 7, 12)) / 4
    return lpf(x, 900, 2) * np.minimum(1, t * 8) * np.exp(-t * 1.2)
def tom(f=95): n = int(0.4 * SR); t = np.arange(n) / SR; return np.sin(2 * np.pi * (f + 60 * np.exp(-t * 15)) * t) * np.exp(-t * 8)
_bc = {}
def B(n, d):
    k = (n, round(d, 3))
    if k not in _bc: _bc[k] = bassn(NOTE(n), d)
    return _bc[k]
def section(t0, t1, lvl, g=1.0):
    t = t0; b = 0
    while t < t1 - 0.1:
        root, ch = PROG[b % 4]
        for k in range(8):
            tt = t + k * beat / 2
            if tt >= t1: break
            if lvl == 0 and k % 2: continue
            n = root + (12 if k in (2, 6) and lvl > 0 else 0)
            put(music, tt, B(n, beat / 2 * 0.95), (0.35 if lvl == 0 else 0.55) * g)
        if lvl >= 1:
            for k in range(16 if lvl == 2 else 8):
                tt = t + k * beat / (4 if lvl == 2 else 2)
                if tt < t1: put(music, tt, hat(), (0.16 if k % 2 else 0.24) * g)
            for kb in ((0, 2) if lvl == 1 else (0, 1.5, 2)):
                tt = t + kb * beat
                if tt < t1: put(music, tt, kick(), 0.8 * g)
            if lvl == 1 and t + 3.5 * beat < t1: put(music, t + 3.5 * beat, tom(), 0.5 * g)
        if lvl == 2:
            for kb in (1, 3):
                tt = t + kb * beat
                if tt < t1: put(music, tt, snare(), 0.55 * g)
            for kb in (0, 0.75, 2.5):
                tt = t + kb * beat
                if tt < t1: put(music, tt, stab([NOTE(n) for n in ch]), 0.22 * g)
            if b % 4 == 3 and t + 3 * beat < t1:
                for q in range(4): put(music, t + 3 * beat + q * beat / 4, tom(140 - q * 15), 0.45 * g)
        if lvl == 1 and b % 2 == 0: put(music, t, stab([NOTE(n) for n in ch], 0.5), 0.12 * g)
        t += bar; b += 1

def gtr(fs, d):  # distorted power chord
    t = np.arange(int(d * SR)) / SR; x = sum(tone(f * (1 + 0.004 * q), d, "saw") for q, f in enumerate(fs))
    x = np.tanh(x * 3.0) * 0.5; return lpf(x, 3000, 1) * np.minimum(1, t * 200) * np.exp(-t * 1.6)
BRAAMS = []
import unicodedata, re as _re
_nm = lambda s: _re.sub(r"[^a-z0-9]", "", "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn"))
words_path = "work/words_out.json"
W = json.load(open(words_path, encoding="utf-8")) if os.path.exists(words_path) else []
def ws(w, after=0):
    for x in W:
        if x["s"] >= after - 0.01 and _nm(x["w"]).startswith(w): return x["s"]
    print("MISS", w, after); return after
# Load optional generated cues defensively. A bad/missing cues file must not
# prevent the soundtrack from being produced.
MOOD = "mystery"
try:
    exec(compile(open(CUES, encoding="utf-8").read(), CUES, "exec"), globals())
except Exception as exc:
    print("WARNING: cues.py inválido; usando música base:", exc)

MOOD = str(globals().get("MOOD") or "mystery").lower()
if "MOOD_APPLIED" not in globals():
    if MOOD == "mystery":
        BPM = int(globals().get("BPM", 92))
        PROG = [(50, [57, 62, 65]), (46, [58, 62, 65]), (43, [55, 58, 62]), (45, [57, 61, 64])]  # Dm Bb Gm A
    elif MOOD == "suspense":
        BPM = int(globals().get("BPM", 84))
        PROG = [(48, [55, 60, 63]), (44, [56, 60, 63]), (41, [53, 56, 60]), (43, [55, 59, 62])]  # Cm Ab Fm G
    elif MOOD == "epic":
        BPM = int(globals().get("BPM", 112))
        PROG = [(45, [57, 60, 64]), (43, [55, 59, 62]), (41, [53, 57, 60]), (40, [52, 56, 59])]  # Am G F E
    beat = 60 / BPM
    bar = 4 * beat

def pad_drone(fs, d):
    t = np.arange(int(d * SR)) / SR
    x = sum(tone(f * (1 + 0.004 * k), d, "tri") for k, f in enumerate(fs)) / max(1, len(fs))
    x = lpf(x, 650, 2)
    e = np.minimum(1, t / 0.35) * np.minimum(1, (d - t) / 0.45)
    return x * e

# Safe defaults also cover older generated files that omit these variables.
SEC = globals().get("SEC") or [(0.0, DUR, 1, 0.55)]
BRAAMS = globals().get("BRAAMS") or []
for a_, b_, l, g in SEC:
    a_ = max(0.0, min(float(a_), DUR))
    b_ = max(a_, min(float(b_), DUR))
    if b_ > a_:
        section(a_, b_, int(max(0, min(2, l))), float(g))
        if MOOD in ("mystery", "suspense"):
            t = a_
            b_idx = 0
            while t < b_ - 0.5:
                _, ch = PROG[b_idx % len(PROG)]
                d = min(bar, b_ - t)
                put(music, t, pad_drone([NOTE(n - 12) for n in ch], d), (0.18 if l == 0 else 0.28) * float(g))
                t += bar
                b_idx += 1
for t_ in BRAAMS:
    if 0 <= float(t_) < DUR:
        put(music, float(t_), braam(PROG[0][0] - 12, 2.0), 0.38)
music[-int(1.2 * SR):] *= np.linspace(1, 0, int(1.2 * SR))
def whoosh(d=0.45, up=True):
    n = int(d * SR); x = noise(n); t = np.arange(n) / n
    lo = lpf(x, 600 + 3000 * (t if up else 1 - t).mean(), 1)
    e = np.sin(np.pi * t) ** 1.5
    return hpf(lo, 200) * e
def thunk(f=80): n = int(0.3 * SR); t = np.arange(n) / SR; return (np.sin(2 * np.pi * f * t) * 0.9 + lpf(noise(n), 900, 1) * 0.6) * np.exp(-t * 16)
def ting(f=1760): return bell(f, 1.0) * 0.6
def pop(): n = int(0.08 * SR); t = np.arange(n) / SR; return np.sin(2 * np.pi * (900 - 6000 * t) * t) * np.exp(-t * 50)
def plop(): n = int(0.2 * SR); t = np.arange(n) / SR; return np.sin(2 * np.pi * (300 + 700 * np.exp(-t * 25)) * t) * np.exp(-t * 18)
def creak(d=0.6):
    t = np.arange(int(d * SR)) / SR; f = 220 + 60 * np.sin(2 * np.pi * 3 * t)
    x = tone(f, d, "saw") * (0.5 + 0.5 * (np.sin(2 * np.pi * 37 * t) > 0)); return lpf(x, 1800, 1) * np.sin(np.pi * t / d)
def cheer(d=2.5):
    n = int(d * SR); x = lpf(hpf(noise(n), 400), 2500, 1); t = np.arange(n) / n
    am = 1 + 0.4 * np.sin(2 * np.pi * 7 * t * d) * np.sin(2 * np.pi * 2.3 * t * d)
    return x * am * np.minimum(1, t * 6) * np.minimum(1, (1 - t) * 3)
def applause(d=2.5):
    n = int(d * SR); x = np.zeros(n)
    for _ in range(int(d * 260)):
        i = rng.integers(0, n - 600); x[i:i + 600] += hpf(noise(600), 1200) * np.exp(-np.arange(600) / 90)
    t = np.arange(n) / n; return x * np.minimum(1, t * 5) * np.minimum(1, (1 - t) * 3) * 0.5
def crickets(d):
    n = int(d * SR); t = np.arange(n) / SR; x = np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 30 * t) > 0.3) * (np.sin(2 * np.pi * 0.9 * t) > 0)
    return x * 0.15
def magic(d=1.8):
    t = np.arange(int(d * SR)) / SR; f = 900 + 500 * np.sin(2 * np.pi * 1.2 * t)
    return tone(f, d) * 0.5 * np.sin(np.pi * t / d) + tone(f * 2.01, d) * 0.15 * np.sin(np.pi * t / d)
def bubbles(d=1.3):
    x = np.zeros(int(d * SR))
    for k in range(int(d * 14)):
        p = plop()[: int(0.12 * SR)] * (0.4 + 0.6 * rng.random()); i = int(rng.random() * (len(x) - len(p))); x[i:i + len(p)] += p
    return x
def grow(d=1.3):
    t = np.arange(int(d * SR)) / SR; return tone(120 + 500 * (t / d) ** 2, d, "tri") * np.minimum(1, t * 4) * (1 - t / d) * 0.6 + bubbles(d) * 0.6
def wahwah():
    out = []
    for f0, d in [(392, 0.35), (370, 0.35), (349, 0.35), (330, 0.9)]:
        t = np.arange(int(d * SR)) / SR; f = f0 * (1 - 0.03 * np.sin(2 * np.pi * 5 * t) * (t > 0.3))
        x = lpf(tone(f / 2, d, "saw"), 900, 1) * (0.5 + 0.5 * np.sin(2 * np.pi * 2 * t / d * 0.5)) * env(len(t), 0.02, 0.6, 0.6)
        out.append(x)
    return np.concatenate(out)
def fizz(d=0.7): n = int(d * SR); t = np.arange(n) / n; return hpf(noise(n), 3000) * (1 - t) ** 2 * (0.6 + 0.4 * (rng.random(n) > 0.7))
def flutter(d=0.4): n = int(d * SR); t = np.arange(n) / n; return lpf(noise(n), 2500, 1) * (np.sin(2 * np.pi * 18 * t * d) > 0) * np.sin(np.pi * t)
def tick(): n = int(0.03 * SR); return hpf(noise(n), 3000) * np.exp(-np.arange(n) / SR * 200)
def clank():
    n = int(0.5 * SR); t = np.arange(n) / SR
    x = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, d in [(523, 8), (1187, 12), (1960, 16)]) * 0.5
    th = thunk(60); x[: len(th)] += th * 0.5; return x
def hum(d): t = np.arange(int(d * SR)) / SR; return (np.sin(2 * np.pi * 60 * t) * 0.4 + lpf(noise(len(t)), 300, 1) * 0.5) * np.minimum(1, t * 2)
def sting():
    n = int(2.6 * SR); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 55 * t) * 0.9 + np.sin(2 * np.pi * 82.4 * t) * 0.5 + lpf(noise(n), 400, 1) * 0.6 * np.exp(-t * 6)) * np.exp(-t * 1.4)
def swoosh_throw(): return whoosh(0.35, True)


def ring(d=0.9):
    t = np.arange(int(d * SR)) / SR
    return (np.sin(2 * np.pi * 1100 * t) + np.sin(2 * np.pi * 1350 * t)) * 0.5 * (np.sin(2 * np.pi * 20 * t) > 0) * np.minimum(1, t * 30) * np.minimum(1, (d - t) * 30)
def cluck():
    out = []
    for f0, d in [(700, 0.07), (900, 0.06), (650, 0.12)]:
        t = np.arange(int(d * SR)) / SR; out.append(lpf(tone(f0 * (1 - 0.3 * t / d), d, "saw"), 2200, 1) * np.sin(np.pi * t / d)); out.append(np.zeros(int(0.03 * SR)))
    return np.concatenate(out)
def coin(): return bell(2637, 0.5) * 0.5 + np.pad(bell(3520, 0.4), (0, int(0.1 * SR))) * 0.3
def bigbang():
    n = int(1.4 * SR); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * (50 + 80 * np.exp(-t * 20)) * t) * 1.0 + lpf(noise(n), 1800, 1) * 0.8 * np.exp(-t * 8)) * np.exp(-t * 3)
def engine(d): t = np.arange(int(d * SR)) / SR; return lpf(tone(45 + 3 * np.sin(2 * np.pi * 0.5 * t), d, "saw"), 300, 1) * np.minimum(1, t * 2) * np.minimum(1, (d - t) * 2)
def steps(d, rate=2.2, g=1.0):
    x = np.zeros(int(d * SR)); k = 0
    while k / rate < d - 0.1:
        th = thunk(110 + 30 * (k % 2))[: int(0.1 * SR)] * 0.5; i = int(k / rate * SR); x[i:i + len(th)] += th[: len(x) - i] * g; k += 1
    return x

def kaching(): x = coin(); n = int(0.05 * SR); c = hpf(noise(n), 2500) * np.exp(-np.arange(n) / SR * 60); x[:n] += c * 0.6; return x
sfx = np.zeros(N)
def crack():
    n = int(1.2 * SR); t = np.arange(n) / SR; x = noise(n) * np.exp(-t * 6) * (0.5 + 0.5 * (rng.random(n) > 0.85)); x = lpf(x, 3500, 1)
    return x + np.sin(2 * np.pi * (40 + 30 * np.exp(-t * 4)) * t) * np.exp(-t * 2.5) * 0.9
def rumble(d): t = np.arange(int(d * SR)) / SR; return lpf(noise(len(t)), 150, 2) * 4 * np.minimum(1, t * 3) * np.minimum(1, (d - t) * 3)
def candy(): n = int(0.06 * SR); t = np.arange(n) / SR; return (np.sin(2 * np.pi * 2400 * t) * 0.6 + hpf(noise(n), 3000) * 0.4) * np.exp(-t * 80)
def papers(d): n = int(d * SR); t = np.arange(n) / n; return hpf(noise(n), 1500) * (0.4 + 0.6 * np.abs(np.sin(2 * np.pi * 6 * t * d)))
fr = lambda f: f / 30
try:
    C = sfx_cues() if callable(globals().get("sfx_cues")) else []
except Exception as exc:
    print("WARNING: cues SFX inválidos; sin efectos:", exc)
    C = []
for s_, sig, g in C:
    if sig is not None and 0 <= float(s_) < DUR:
        put(sfx, float(s_), sig, float(g))
sfx[-int(0.25 * SR):] *= np.linspace(1, 0, int(0.25 * SR))
music /= max(1e-9, np.abs(music).max()) / 0.8; sfx /= max(1e-9, np.abs(sfx).max()) / 0.8
def wr(path, x):
    x = np.clip(x, -1, 1); w = wave.open(path, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype(np.int16).tobytes()); w.close()
wr("audio/music.wav", music); wr("audio/sfx.wav", sfx); print("ok", DUR, len(C))
