import asyncio
import inspect
import json
import re
import sys
import unicodedata
from pathlib import Path
import edge_tts

VOICES = {
    "narr": "es-MX-JorgeNeural",
    "joven": "es-ES-AlvaroNeural",
    "mujer": "es-MX-DaliaNeural",
    "grave": "es-AR-TomasNeural",
}

def strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))

def clean_word(text: str) -> str:
    w = strip_accents(text).lower()
    return re.sub(r"[^a-z0-9]", "", w)

async def synth(name: str, text: str, voice: str = "es-MX-JorgeNeural", rate: str = "+10%"):
    Path("dlg").mkdir(exist_ok=True)
    Path("web").mkdir(exist_ok=True)

    mp3_path = f"dlg/{name}.mp3"
    json_path = f"dlg/{name}.json"

    kwargs = {"text": text, "voice": voice, "rate": rate}
    if "boundary" in inspect.signature(edge_tts.Communicate.__init__).parameters:
        kwargs["boundary"] = "WordBoundary"
    communicate = edge_tts.Communicate(**kwargs)
    words = []
    sentences = []

    with open(mp3_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start_s = chunk["offset"] / 10_000_000.0
                dur_s = chunk["duration"] / 10_000_000.0
                words.append({
                    "raw": chunk["text"],
                    "word": clean_word(chunk["text"]),
                    "start": round(start_s, 3),
                    "end": round(start_s + dur_s, 3),
                    "conf": 1.0,
                })
            elif chunk["type"] == "SentenceBoundary":
                start_s = chunk["offset"] / 10_000_000.0
                dur_s = chunk["duration"] / 10_000_000.0
                sentences.append((chunk["text"], start_s, max(dur_s, 0.1)))

    if not words and sentences:
        for sent_text, start_s, dur_s in sentences:
            toks = sent_text.split()
            if not toks:
                continue
            weights = [max(len(clean_word(t)), 1) for t in toks]
            total_w = sum(weights)
            cursor = start_s
            for tok, wt in zip(toks, weights, strict=False):
                w_dur = dur_s * (wt / total_w)
                words.append({
                    "raw": tok,
                    "word": clean_word(tok),
                    "start": round(cursor, 3),
                    "end": round(cursor + w_dur, 3),
                    "conf": 0.5,
                })
                cursor += w_dur

    for i in range(len(words) - 1):
        words[i]["end"] = round(min(words[i]["end"], words[i + 1]["start"] - 0.02), 3)

    dlg_json = [
        {"word": w["word"], "start": w["start"], "end": max(w["start"] + 0.05, w["end"]), "conf": 1}
        for w in words if w["word"]
    ]
    Path(json_path).write_text(json.dumps(dlg_json, ensure_ascii=False, indent=2), encoding="utf-8")

    if name == "narr":
        raw_list = [{"w": w["raw"], "s": w["start"], "e": w["end"]} for w in words]
        chunks = []
        buf = []
        for i, w in enumerate(words):
            buf.append(w)
            pause = (words[i + 1]["start"] - w["end"]) if i + 1 < len(words) else 1.0
            has_punct = bool(re.search(r"[.,;:!?…]$", w["raw"]))
            if len(buf) >= 4 or (len(buf) >= 2 and (has_punct or pause > 0.25)) or i == len(words) - 1:
                chunks.append({
                    "text": " ".join(x["raw"] for x in buf),
                    "start": buf[0]["start"],
                    "end": buf[-1]["end"],
                })
                buf = []

        js_content = (
            f"export const RAW = {json.dumps(raw_list, ensure_ascii=False)};\n"
            f"export const CHUNKS = {json.dumps(chunks, ensure_ascii=False)};\n"
        )
        Path("web/words_raw.js").write_text(js_content, encoding="utf-8")

    print(f"OK {name}: {len(dlg_json)} palabras -> {mp3_path}")

if __name__ == "__main__":
    name = sys.argv[1]
    text = sys.argv[2]
    voice_key = sys.argv[3] if len(sys.argv) > 3 else "narr"
    rate = sys.argv[4] if len(sys.argv) > 4 else "+10%"
    voice = VOICES.get(voice_key, voice_key)
    asyncio.run(synth(name, text, voice, rate))
