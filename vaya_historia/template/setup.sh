#!/usr/bin/env bash
set -Eeuo pipefail
npm install --no-audit --no-fund
npx playwright install --with-deps chromium
ln -sfn ../node_modules web/node_modules
python3 -m pip install --quiet --break-system-packages edge-tts numpy pillow
mkdir -p dlg work audio out frames
printf 'setup ok\n'
