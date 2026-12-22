#!/usr/bin/env bash
# Music EQ -> mix -> loudness (-14 LUFS, limiter -1 dBTP) -> encode out/<name>.mp4.   usage: ./finish.sh <name>
set -e; N=${1:-short}; mkdir -p out
ffmpeg -v error -y -i audio/music.wav -af "highpass=f=110,equalizer=f=2500:t=q:w=1:g=4" audio/music_hp.wav   # audible on phone speakers
python3 scripts/mix.py voice.wav audio/music_hp.wav audio/sfx.wav
L=$(ffmpeg -i audio/mix.wav -af ebur128 -f null - 2>&1 | grep "I:" | tail -1 | awk '{print $2}')
ffmpeg -v error -y -i audio/mix.wav -af "volume=$(python3 -c "print(-14-($L))")dB,alimiter=limit=0.891:level=false" -ar 48000 audio/master.wav
ffmpeg -v error -y -framerate 30 -i frames/f%05d.jpg -i audio/master.wav -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest -movflags +faststart out/$N.mp4
ffprobe -v error -show_entries format=duration,size -of csv=p=0 out/$N.mp4
