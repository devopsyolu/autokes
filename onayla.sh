#!/bin/bash
# Kullanim: ./onayla.sh <video.mp4>
# Taslak notlari tek tek sorar, onayladiklarini videoya basar.
set -e
D="$(cd "$(dirname "$0")" && pwd)"; PY="$D/.venv/bin/python"
[ -n "$1" ] || { echo "Kullanim: ./onayla.sh <video.mp4>"; exit 1; }
V="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
C="${V%.*}.cuts.json"; T="${V%.*}.notlar.taslak.yaml"; N="${V%.*}.notlar.yaml"
[ -f "$T" ] || { echo "Taslak yok: $T"; echo "Once ./yap.sh calistir."; exit 1; }

"$PY" "$D/onayla.py" "$T"
[ -f "$N" ] || { echo "Onayli not yok, video degismedi."; exit 0; }
echo; echo "== notlar videoya basiliyor =="
"$PY" "$D/notes.py" "$C" "$N"
