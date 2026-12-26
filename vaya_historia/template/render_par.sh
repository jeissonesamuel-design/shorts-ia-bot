#!/usr/bin/env bash
# Renderiza todos los fotogramas sin dejar huecos. Uso: render_par.sh TOTAL [procesos] [ancho] [alto]
set -Eeuo pipefail
T=${1:?Falta TOTAL de fotogramas}
P=${2:-2}; W=${3:-720}; H=${4:-1280}
[[ "$T" =~ ^[0-9]+$ ]] && (( T > 0 )) || { echo "TOTAL inválido: $T" >&2; exit 2; }
(( P > 0 )) || { echo "Número de procesos inválido" >&2; exit 2; }
mkdir -p frames
# Elimina restos de ejecuciones anteriores para que FFmpeg no mezcle fotogramas.
rm -f frames/f*.jpg render_*.log
pids=()
for p in $(seq 0 $((P-1))); do
  spec=""
  for ((start=p; start<T; start+=P)); do
    spec+="${spec:+,}${start}"
  done
  if [[ -n "$spec" ]]; then
    W="$W" H="$H" node render.mjs frames "$spec" "$W" >"render_${p}.log" 2>&1 &
    pids+=("$!")
  fi
done
status=0
for pid in "${pids[@]}"; do
  if ! wait "$pid"; then status=1; fi
done
if (( status != 0 )); then
  echo "Uno o más procesos de render fallaron:" >&2
  for f in render_*.log; do echo "--- $f ---"; tail -80 "$f"; done
  exit 1
fi
count=$(find frames -maxdepth 1 -type f -name 'f*.jpg' | wc -l)
if (( count != T )); then
  echo "Render incompleto: se esperaban $T fotogramas y hay $count" >&2
  for f in render_*.log; do echo "--- $f ---"; tail -40 "$f"; done
  exit 1
fi
echo "Render completo: $count/$T fotogramas"
