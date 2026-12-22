#!/usr/bin/env bash
# One-time setup of a project folder (copy of template/). Needs node 18+, python3, ffmpeg.
set -e
npm install --silent
npx playwright install chromium 2>/dev/null || npx playwright install --with-deps chromium
ln -sfn ../node_modules web/node_modules            # index.html imports ./node_modules/three
pip install --quiet vosk numpy pillow 2>/dev/null || pip install --quiet --break-system-packages vosk numpy pillow
mkdir -p models dlg work audio out frames
# speech-recognition models for word timings: Spanish (es) and English (en)
for m in vosk-model-small-es-0.3 vosk-model-small-en-us-0.15; do
  if [ ! -d models/$m ]; then
    curl -sL -o /tmp/$m.zip https://alphacephei.com/vosk/models/$m.zip && unzip -q /tmp/$m.zip -d models || echo "!! could not download $m: ask the user to attach $m.zip"
  fi
done
echo "setup ok"
