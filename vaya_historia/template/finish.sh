#!/usr/bin/env bash
set -Eeuo pipefail
N=${1:-short}
mkdir -p out audio work
for f in voice.wav audio/music.wav audio/sfx.wav; do
  [[ -s "$f" ]] || { echo "Falta archivo requerido: $f" >&2; exit 1; }
done
[[ -s frames/f00000.jpg ]] || { echo "No existe frames/f00000.jpg; el render no produjo imágenes" >&2; exit 1; }

# Detect frame dimensions so subtitles scale accurately for 720x1280 or 1080x1920.
DIM=$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0:s=x frames/f00000.jpg || echo "720x1280")
VW=${DIM%x*}
VH=${DIM#*x}

# Generate dynamic karaoke subtitles from word timestamps when available.
VF_ARGS=()
if [[ -f scripts/make_subtitles.py && -s work/words_out.json ]]; then
  python3 scripts/make_subtitles.py "$VW" "$VH" work/subs.ass || true
  # Sin tuberia: con pipefail, "grep -q" cortaba a ffmpeg y los subtitulos se omitian.
  FILTROS=$(ffmpeg -hide_banner -filters 2>/dev/null || true)
  if [[ -s work/subs.ass ]] && grep -qE ' (ass|subtitles) ' <<<"$FILTROS"; then
    VF_ARGS=(-vf "ass=work/subs.ass")
  else
    echo "WARNING: libass no disponible o subs.ass vacío; codificando sin subtítulos quemados."
  fi
fi

# Musica: solo la tuya. Sube un archivo vaya_historia/template/musica.mp3; si no existe, sale sin musica.
DV=$(ffprobe -v error -show_entries format=duration -of csv=p=0 voice.wav)
if [[ -s musica.mp3 ]]; then
  ffmpeg -hide_banner -v error -y -stream_loop -1 -i musica.mp3 -t "$DV" -ac 1 -ar 48000 audio/music_hp.wav
else
  ffmpeg -hide_banner -v error -y -f lavfi -i anullsrc=r=48000:cl=mono -t "$DV" audio/music_hp.wav
fi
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
ffmpeg -hide_banner -v error -y -framerate 30 -start_number 0 -i frames/f%05d.jpg -i audio/master.wav "${VF_ARGS[@]}" -c:v libx264 -preset veryfast -crf 21 -pix_fmt yuv420p -c:a aac -b:a 160k -shortest -movflags +faststart "out/$N.mp4"

# Telegram Bot API limit is 50 MB; re-encode if needed so sendVideo never fails.
SIZE=$(stat -c%s "out/$N.mp4")
MAX_BYTES=$((47 * 1024 * 1024))
if (( SIZE > MAX_BYTES )); then
  DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "out/$N.mp4")
  VKBPS=$(python3 -c "import sys; d=max(1.0, float(sys.argv[1])); print(max(450, int((44*8*1024)/d) - 140))" "$DUR")
  echo "Video supera 47 MB (${SIZE} bytes); re-codificando a ${VKBPS}k..."
  ffmpeg -hide_banner -v error -y -i "out/$N.mp4" -c:v libx264 -preset medium -b:v "${VKBPS}k" -maxrate "$((VKBPS * 12 / 10))k" -bufsize "$((VKBPS * 2))k" -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart "out/${N}_tg.mp4"
  mv -f "out/${N}_tg.mp4" "out/$N.mp4"
fi

ffprobe -v error -show_entries format=duration,size -of csv=p=0 "out/$N.mp4"
