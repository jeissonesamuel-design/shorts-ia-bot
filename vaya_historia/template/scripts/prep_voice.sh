#!/usr/bin/env bash
# Speed up + tighten pauses of the ElevenLabs takes, then run Vosk ASR (word timings).
# usage: scripts/prep_voice.sh <name> <tempo>     e.g.  scripts/prep_voice.sh narr 1.12   (reads dlg/<name>0.mp3)
set -e
n=$1; t=${2:-1.05}
# VIDEO_LANG=en for English videos (default es)
if [ "${VIDEO_LANG:-es}" = "en" ]; then M=${VOSK_MODEL:-models/vosk-model-small-en-us-0.15}; else M=${VOSK_MODEL:-models/vosk-model-small-es-0.3}; fi
SRF="silenceremove=stop_periods=-1:stop_duration=0.3:stop_threshold=-40dB:stop_silence=0.22"
ffmpeg -v error -y -i dlg/${n}0.mp3 -af "$SRF,atempo=$t" -ar 44100 dlg/$n.mp3
ffmpeg -v error -y -i dlg/$n.mp3 -ac 1 -ar 16000 dlg/$n.wav
python3 scripts/asr_vosk.py "$M" dlg/$n.wav dlg/$n.json > /dev/null
printf "%s  %ss\n" "$n" "$(ffprobe -v error -show_entries format=duration -of csv=p=0 dlg/$n.mp3)"
python3 -c "import json;print(' '.join(f\"{w['word']}@{w['start']:.2f}-{w['end']:.2f}\" for w in json.load(open('dlg/$n.json'))))"
