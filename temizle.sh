#!/bin/bash
# Kullanim: ./temizle.sh <video.mp4>
# Ara dosyalari siler. Orijinal video, .kesik.mp4, .notlu.mp4 ve
# not dosyalarina DOKUNMAZ.
[ -n "$1" ] || { echo "Kullanim: ./temizle.sh <video.mp4>"; exit 1; }
V="${1%.*}"
rm -fv "$V.16k.wav" "$V.cuts.json"
rm -rfv "$(dirname "$1")/.notecards"
