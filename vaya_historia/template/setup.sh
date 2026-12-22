#!/usr/bin/env bash
set -e
npm install --silent
npx playwright install chromium 2>/dev/null || npx playwright install --with-deps chromium
ln -sfn ../node_modules web/node_modules
pip install --quiet edge-tts numpy pillow 2>/dev/null || pip install --quiet --break-system-packages edge-tts numpy pillow
mkdir -p dlg work audio out frames
echo "setup ok"
