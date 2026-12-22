# Music + SFX cues for scripts/audio.py (this one = "¿Qué pasa si no duermes 11 días?").
# Times come from the OUTPUT timeline: ws("word", after_seconds) finds the first word starting with that prefix (accents removed).
# SEC: (start, end, level 0/1/2, gain). 0 = sparse bass only (dialogue / calm), 1 = groove, 2 = full (hook, reveals, climax).
PROG = [(45, [57, 60, 64]), (41, [57, 60, 65]), (40, [56, 59, 64]), (45, [57, 60, 64])]   # Am F E Am  (MIDI root, chord)
SEC = [(0, 2.6, 2, 0.9), (2.6, 11.0, 1, 0.75), (11.0, 16.6, 2, 0.85), (16.6, 25.4, 1, 0.8), (25.4, 30.3, 0, 0.6), (30.3, 35.6, 2, 0.9),
       (35.6, 53.4, 0, 0.6), (53.4, 58.4, 2, 0.95), (58.4, 62.8, 1, 0.75), (62.8, 71.0, 0, 0.65), (71.0, 75.0, 1, 0.8), (75.0, DUR, 0, 0.6)]
BRAAMS = [0.0, 53.5, 62.8]

def sfx_cues():
    C = [(0.1, whoosh(0.4), 0.3), (ws("once", 1), thunk(70), 0.5), (ws("once", 1), sting(), 0.35)]
    C += [(ws("mil", 2.5), pop(), 0.35), (ws("chico", 4.4), pop(), 0.35), (ws("feria", 7.5), ting(2093), 0.25), (ws("randy", 9.4), pop(), 0.35)]
    C += [(ws("cocacola", 13.6), fizz(0.7), 0.4), (ws("musica", 14.3), pop(), 0.35), (ws("duchas", 15.3), bubbles(1.0), 0.3)]
    d2 = ws("dia", 16.5); C += [(d2 - 0.1, whoosh(0.4), 0.35), (d2, thunk(90), 0.45), (ws("vista", 18.8), wahwah(), 0.2)]
    d4 = ws("dia", 19.5); C += [(d4 - 0.1, whoosh(0.4), 0.35), (d4, thunk(90), 0.45), (ws("alucinar", 21.2), magic(1.4), 0.3), (ws("persona", 24.6), sting(), 0.3)]
    C += [(ws("es", 28.9), wahwah(), 0.25), (ws("famoso", 31.6), cheer(2.5), 0.3), (ws("kilos", 34.8), wahwah(), 0.22)]
    d11 = ws("dia", 35.6); C += [(d11 - 0.1, whoosh(0.4), 0.35), (d11, thunk(70), 0.5)]
    for w, t in (("tres", 44.9), ("ochenta", 45.9), ("setenta", 47.5), ("setenta", 48.8), ("sesenta", 50.3)): C += [(ws(w, t), tick() * 2, 0.4), (ws(w, t), pop(), 0.25)]
    C += [(ws("que", 51.8), crickets(1.4), 0.25), (ws("record", 57.3), cheer(2.0), 0.35), (ws("record", 57.3), kaching(), 0.35)]
    C += [(ws("raro", 63.8) - 0.1, sting(), 0.35)] + [(ws("insomnio", 66.4) + k * 0.5, tick() * 1.5, 0.25) for k in range(10)]
    g = ws("guiness", 71.1); C += [(g + 0.6, thunk(70), 0.5), (g + 0.6, sting(), 0.3), (ws("duerme", 77.1), magic(1.2), 0.3)]
    return C
# SFX available: whoosh pop plop thunk(f) ting(f) sting magic bubbles grow wahwah fizz flutter tick clank hum creak cheer applause crickets
#   coin kaching ring cluck steps engine bigbang crack rumble candy papers   (all return numpy arrays; put any of them in C)
