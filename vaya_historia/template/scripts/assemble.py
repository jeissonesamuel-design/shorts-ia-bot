# Build the voice track from plan.json: narration cut into pieces + dialogue clips in between.
# Writes voice.wav, work/edl.json, work/words_out.json, work/mouth.json and web/data.js (MOUTH per speaker, WO word timings).
# Run from the project root:  python3 scripts/assemble.py [plan.json]
import json, subprocess, sys, os, numpy as np

SR, FPS = 48000, 30
P = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "plan.json"))
os.makedirs("work", exist_ok=True)
def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()
def rms(x):
    a = np.abs(x); g = x[a > 0.02]
    return float(np.sqrt(np.mean(g ** 2))) if len(g) else 1e-3
def fade(x, n=int(0.012 * SR)):
    x = x.copy(); n = min(n, len(x) // 2)
    x[:n] *= np.linspace(0, 1, n); x[-n:] *= np.linspace(1, 0, n); return x

SRC = {k: load(v) for k, v in P["sources"].items()}          # {"narr": "dlg/narr.mp3", "r1": "dlg/r1.mp3", ...}
ASR = {k: json.load(open(os.path.splitext(v)[0] + ".json")) for k, v in P["sources"].items()}  # Vosk word JSON next to each mp3
CL = P["clips"]                                                # {"n1": ["narr", 0.0, 25.22], "x1": ["r1", 0, 99], ...}
narr = P.get("narrator", "narr"); nr = rms(SRC[narr])
out, edl, t = [], [], 0.0
for item in P["plan"]:                                         # [0.1, "n1", 0.25, "x1", ...]  numbers = silence (s)
    if isinstance(item, (int, float)):
        out.append(np.zeros(int(item * SR), np.float32)); t += item; continue
    spk, a, b = CL[item]; src = SRC[spk]; seg = src[int(a * SR): int(min(b * SR, len(src)))]
    if spk != narr: seg = seg * (nr / rms(seg))                # dialogue level-matched to the narrator
    seg = fade(seg.astype(np.float32))
    edl.append({"spk": spk, "clip": item, "t0": round(t, 3), "t1": round(t + len(seg) / SR, 3), "src0": a})
    out.append(seg); t += len(seg) / SR
V = np.concatenate(out); V = V / max(np.max(np.abs(V)), 1e-6) * 0.89
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "pcm_s16le", "voice.wav"], input=V.astype(np.float32).tobytes())
json.dump(edl, open("work/edl.json", "w"), indent=1)

WO = []
for e in edl:
    for w in ASR[e["spk"]]:
        if e["src0"] <= w["start"] < e["src0"] + (e["t1"] - e["t0"]):
            d = e["t0"] - e["src0"]; WO.append({"w": w["word"], "s": round(w["start"] + d, 3), "e": round(w["end"] + d, 3), "spk": e["spk"], "clip": e["clip"]})
json.dump(WO, open("work/words_out.json", "w"), ensure_ascii=False)

# mouth level 0..3 per frame for every non-narrator source, grouped into on-screen speakers
nf = int(np.ceil(len(V) / SR * FPS)); hop = SR // FPS
env = np.array([np.sqrt(np.mean(V[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(V) else 0 for i in range(nf)])
loud = env[env > 0.01]
ref = float(np.percentile(loud, 85)) if len(loud) else 1.0
M = {}
for e in edl:
    if e["spk"] == narr: continue
    for f in range(int(e["t0"] * FPS), min(nf, int(e["t1"] * FPS) + 1)):
        v = env[f] / ref; M.setdefault(e["spk"], {})[f] = 0 if v < 0.12 else 1 if v < 0.45 else 2 if v < 0.8 else 3
json.dump(M, open("work/mouth.json", "w"))
groups = P.get("mouth_groups") or {k: [k] for k in M}       # {"randy": ["r1", "r2"], "amigo": ["am"]}
MO = {}
for g, srcs in groups.items():
    arr = [0] * (nf + 30)
    for s in srcs:
        for f, v in M.get(s, {}).items(): arr[int(f)] = v
    MO[g] = arr
os.makedirs("web", exist_ok=True)
open("web/data.js", "w").write("export const MOUTH = " + json.dumps(MO, separators=(",", ":")) + ";\nexport const WO = "
                                + json.dumps([[w["w"], w["s"]] for w in WO], ensure_ascii=False, separators=(",", ":")) + ";\n")
print("total", round(len(V) / SR, 2), "s ->  TOTAL =", nf, "frames")
for e in edl: print(f'{e["clip"]:>4} {e["spk"]:>6}  {e["t0"]:7.2f} -> {e["t1"]:7.2f}')
print("\nWORDS (output timeline):")
print(" ".join(f'{w["w"]}@{w["s"]:.2f}' for w in WO))
