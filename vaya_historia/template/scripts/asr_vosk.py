import sys, json, wave
from vosk import Model, KaldiRecognizer, SetLogLevel
SetLogLevel(-1)
m = Model(sys.argv[1]); wf = wave.open(sys.argv[2])
r = KaldiRecognizer(m, wf.getframerate()); r.SetWords(True)
words=[]
while True:
    d = wf.readframes(4000)
    if not d: break
    if r.AcceptWaveform(d): words += json.loads(r.Result()).get("result", [])
words += json.loads(r.FinalResult()).get("result", [])
json.dump(words, open(sys.argv[3], "w"))
print(" ".join(w["word"] for w in words))
