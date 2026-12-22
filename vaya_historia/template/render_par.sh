#!/usr/bin/env bash
# Full render in N parallel headless browsers (interleaved 150-frame blocks). usage: ./render_par.sh <TOTAL_FRAMES> [procs=2] [width=1080] [height=1920]
set -e
T=$1; P=${2:-2}; W=${3:-1080}; H=${4:-1920}; mkdir -p frames
for p in $(seq 0 $((P-1))); do
  R=""; for s in $(seq 0 150 $((T-1))); do e=$((s+149)); [ $e -ge $T ] && e=$((T-1)); [ $(( (s/150) % P )) -eq $p ] && R="$R,$s-$e"; done
  W=$W H=$H RESUME=1 nohup node render.mjs frames "${R#,}" $W > render_$p.log 2>&1 &
done
wait; ls frames | wc -l; tail -qn1 render_*.log
