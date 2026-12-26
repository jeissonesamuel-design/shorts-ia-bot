# python3 scripts/mix.py voice.wav audio/music_hp.wav audio/sfx.wav -> audio/mix.wav   (music ~ -20 dB under voice, SFX ~ -11 dB)
import sys, subprocess, numpy as np, wave
SR = 48000
def load(p):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"])
    return np.frombuffer(raw, np.float32).astype(np.float64)
def grms(x, blk=0.4):
    n = int(blk * SR); b = x[: len(x) // n * n].reshape(-1, n); r = np.sqrt((b ** 2).mean(1) + 1e-20)
    db = 20 * np.log10(r); keep = db > -50
    if keep.sum() == 0: return 1e-9
    m = 20 * np.log10(np.sqrt((r[keep] ** 2).mean())); keep &= db > m - 15
    return np.sqrt((r[keep] ** 2).mean())
v, mu, sf = (load(p) for p in sys.argv[1:4])
ref = load(sys.argv[4]) if len(sys.argv) > 4 else None  # optional: lock the music gain from a reference stem
L = len(v); mu = np.pad(mu, (0, max(0, L - len(mu))))[:L]; sf = np.pad(sf, (0, max(0, L - len(sf))))[:L]
rv, pv = grms(v), max(np.abs(v).max(), 1e-9)
gm = 0.075 * rv / grms(mu)   # music ~ -20 dB under the voice: audible but never covering it (user feedback)
gs = 0.28 * rv / grms(sf)
if np.abs(sf).max() * gs > 0.45 * pv: gs = 0.45 * pv / np.abs(sf).max()
m, s = mu * gm, sf * gs
db = lambda a, b: 20 * np.log10(max(a, 1e-12) / max(b, 1e-12))
print(f"voice gated RMS {20*np.log10(max(rv, 1e-12)):.1f} dBFS, peak {20*np.log10(pv):.1f} dBFS")
print(f"music vs voice: {db(grms(m), rv):+.1f} dB (target about -20)")
print(f"sfx   vs voice: {db(grms(s), rv):+.1f} dB (target about -11), sfx peak / voice peak = {np.abs(s).max()/pv:.2f}")
mix = v + m + s
w = wave.open("audio/mix.wav", "wb"); w.setnchannels(1); w.setsampwidth(4); w.setframerate(SR)
w.writeframes((np.clip(mix, -1, 1) * 2147483647).astype(np.int32).tobytes()); w.close()
print("audio/mix.wav", len(mix) / SR, "s, mix peak", f"{20*np.log10(np.abs(mix).max()):.1f} dBFS")
