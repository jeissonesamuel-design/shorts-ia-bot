#!/usr/bin/env python3
"""Generate viral TikTok/Shorts ASS karaoke subtitles from work/words_out.json.

Uses web/words_raw.js when available to preserve Spanish accents and punctuation.
Usage:
    python3 scripts/make_subtitles.py [width] [height] [out_path]
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path


def norm(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.lower())
    no_acc = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", no_acc)


def ass_time(sec: float) -> str:
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    cs = int(round((s - int(s)) * 100))
    if cs == 100:
        cs = 0
        s += 1
        if int(s) >= 60:
            s -= 60
            m += 1
            if m >= 60:
                m -= 60
                h += 1
    return f"{h}:{m:02d}:{int(s):02d}.{cs:02d}"


def esc_ass(text: str) -> str:
    return text.replace("{", "(").replace("}", ")").replace("\\", "")


def load_raw_words(path: Path) -> list[dict]:
    if not path.exists():
        return []
    txt = path.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"export const RAW\s*=\s*(\[.*?\]);", txt, re.S)
    if not m:
        return []
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return []


def align_display_words(words_out: list[dict], raw_words: list[dict]) -> list[dict]:
    """Attach properly accented display text onto output-timeline word entries."""
    out = []
    ri = 0
    for w in words_out:
        tok = str(w.get("w", "")).strip()
        if not tok:
            continue
        display = tok
        n_tok = norm(tok)
        if w.get("spk", "narr") == "narr" and ri < len(raw_words):
            # Look ahead slightly in case a token was skipped by ASR/TTS.
            for k in range(ri, min(ri + 4, len(raw_words))):
                cand = str(raw_words[k].get("w", "")).strip()
                if cand and norm(cand) == n_tok:
                    display = cand
                    ri = k + 1
                    break
        out.append({
            "disp": display,
            "s": float(w.get("s", 0.0)),
            "e": max(float(w.get("s", 0.0)) + 0.06, float(w.get("e", 0.0))),
        })
    return out


def chunk_words(words: list[dict], max_words: int = 4, max_chars: int = 24) -> list[list[dict]]:
    chunks: list[list[dict]] = []
    buf: list[dict] = []
    for i, w in enumerate(words):
        buf.append(w)
        chars = sum(len(x["disp"]) for x in buf) + max(0, len(buf) - 1)
        pause = (words[i + 1]["s"] - w["e"]) if i + 1 < len(words) else 1.0
        punct = bool(re.search(r"[.,;:!?…]$", w["disp"]))
        if (
            len(buf) >= max_words
            or chars >= max_chars
            or (len(buf) >= 2 and (punct or pause > 0.28))
            or i == len(words) - 1
        ):
            chunks.append(buf)
            buf = []
    return chunks


def build_ass(words: list[dict], width: int, height: int) -> str:
    import os
    style_mode = os.environ.get("SUBTITLE_STYLE", "chunk").strip().lower()
    scale = width / 720.0

    if style_mode == "chunk":
        # Optional legacy lower-third karaoke chunk mode
        font_size = max(32, int(round(68 * scale)))
        outline = max(3, int(round(5 * scale)))
        shadow = max(1, int(round(3 * scale)))
        margin_v = int(round(300 * (height / 1280.0)))
        margin_lr = int(round(48 * scale))
        header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,{font_size},&H00FFFFFF,&H004CC8F6,&H00120E18,&H80000000,-1,0,0,0,100,100,1,0,1,{outline},{shadow},2,{margin_lr},{margin_lr},{margin_v},1
Style: Titulo,DejaVu Sans,{int(font_size * 1.35)},&H00FFFFFF,&H00FFFFFF,&H00FF3C7A,&H00000000,-1,0,0,0,100,100,0,0,3,{outline * 3},0,8,{margin_lr},{margin_lr},{int(110 * scale)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        # titulos propios: entran con rebote al principio y al final
        rebote = r"{\frz4\fscx20\fscy20\t(0,160,\fscx112\fscy112)\t(160,260,\fscx100\fscy100)}"
        fin = words[-1]["e"] if words else 0
        colores = ["&H0000E0FF&", "&H00F0E020&", "&H008C4CFF&", "&H0050F060&"]
        lines = [f"Dialogue: 1,{ass_time(0.05)},{ass_time(2.6)},Titulo,,0,0,0,,{rebote}EN ESTE PUEBLO…"]
        if fin > 20:
            lines.append(f"Dialogue: 1,{ass_time(fin - 3)},{ass_time(fin + 1)},Titulo,,0,0,0,,{rebote}¿QUÉ HARÍAS TÚ?")
        for num, ch in enumerate(chunk_words(words)):
            chunk_end = ch[-1]["e"]
            for active_idx, active_w in enumerate(ch):
                start_t = active_w["s"]
                end_t = ch[active_idx + 1]["s"] if active_idx + 1 < len(ch) else chunk_end + 0.08
                if end_t <= start_t:
                    end_t = start_t + 0.08
                parts = []
                for j, w in enumerate(ch):
                    txt = esc_ass(w["disp"])
                    if j == active_idx:
                        parts.append(r"{\c" + colores[num % 4] + r"\fscx112\fscy112}" + txt + r"{\c&H00FFFFFF&\fscx100\fscy100}")
                    else:
                        parts.append(txt)
                lines.append(f"Dialogue: 0,{ass_time(start_t)},{ass_time(end_t)},Default,,0,0,0,,{' '.join(parts)}")
        return header + "\n".join(lines) + "\n"

    # Default: Viral TikTok "En este pueblo..." word-by-word centered captions
    # Bold white rounded sans text with thick black outline & soft drop shadow,
    # centered right in the middle of the frame (matching reference screenshot).
    font_size = max(48, int(round(82 * scale)))
    outline = max(5, int(round(7 * scale)))
    shadow = max(2, int(round(3 * scale)))
    margin_lr = int(round(40 * scale))

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,{font_size},&H00FFFFFF,&H00FFFFFF,&H0008080C,&H80000000,-1,0,0,0,100,100,0,0,1,{outline},{shadow},5,{margin_lr},{margin_lr},0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for i, w in enumerate(words):
        start_t = w["s"]
        next_s = words[i + 1]["s"] if i + 1 < len(words) else w["e"] + 0.14
        end_t = min(next_s, w["e"] + 0.18) if i + 1 < len(words) else w["e"] + 0.18
        if end_t <= start_t:
            end_t = start_t + 0.08
        # Keep clean natural lowercase word (strip trailing lone commas/semicolons for punchy look)
        raw_disp = w["disp"].strip().lower()
        txt = esc_ass(re.sub(r"[,;:]+$", "", raw_disp))
        if not txt:
            continue
        # Subtle snappy pop scale-in (112% -> 100% over 75ms)
        anim = r"{\fscx114\fscy114\t(0,75,\fscx100\fscy100)}"
        lines.append(f"Dialogue: 0,{ass_time(start_t)},{ass_time(end_t)},Default,,0,0,0,,{anim}{txt}")
    return header + "\n".join(lines) + "\n"


def main() -> int:
    width = int(sys.argv[1]) if len(sys.argv) > 1 else 720
    height = int(sys.argv[2]) if len(sys.argv) > 2 else 1280
    out_path = Path(sys.argv[3] if len(sys.argv) > 3 else "work/subs.ass")
    words_path = Path("work/words_out.json")
    if not words_path.exists():
        print("make_subtitles: no work/words_out.json; skipping")
        return 0
    words_out = json.loads(words_path.read_text(encoding="utf-8"))
    raw_words = load_raw_words(Path("web/words_raw.js"))
    aligned = align_display_words(words_out, raw_words)
    if not aligned:
        print("make_subtitles: no aligned words; skipping")
        return 0
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(build_ass(aligned, width, height), encoding="utf-8")
    print(f"make_subtitles: wrote {len(aligned)} words -> {out_path} ({width}x{height})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
