#!/usr/bin/env bash
set -Eeuo pipefail
N=${1:-short}
mkdir -p out audio
for f in voice.wav audio/music.wav audio/sfx.wav; do
  [[ -s "$f" ]] || { echo "Falta archivo requerido: $f" >&2; exit 1; }
done
[[ -s frames/f00000.jpg ]] || { echo "No existe frames/f00000.jpg; el render no produjo imágenes" >&2; exit 1; }
ffmpeg -hide_banner -v error -y -i audio/music.wav -af "highpass=f=110,equalizer=f=2500:t=q:w=1:g=4" audio/music_hp.wav
python3 scripts/mix.py voice.wav audio/music_hp.wav audio/sfx.wav
L=$(ffmpeg -i audio/mix.wav -af ebur128 -f null - 2>&1 | grep "I:" | tail -1 | awk '{print $2}')
[[ -n "$L" ]] || { echo "No se pudo medir loudness del audio" >&2; exit 1; }
GAIN=$(python3 -c "import math, sys
try:
    v = float(sys.argv[1])
    print(max(-30.0, min(24.0, -14.0 - v)) if math.isfinite(v) else 0.0)
except ValueError:
    print(0.0)" "$L")
ffmpeg -hide_banner -v error -y -i audio/mix.wav -af "volume=${GAIN}dB,alimiter=limit=0.891:level=false" -ar 48000 audio/master.wav
ffmpeg -hide_banner -v error -y -framerate 30 -start_number 0 -i frames/f%05d.jpg -i audio/master.wav -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest -movflags +faststart "out/$N.mp4"
ffprobe -v error -show_entries format=duration,size -of csv=p=0 "out/$N.mp4"
