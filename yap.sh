#!/bin/bash
# Kullanim: ./yap.sh <video.mp4>
#
# 1. videoyu analiz eder   -> <video>.cuts.json
# 2. bosluklari keser      -> <video>.kesik.mp4
# 3. not onerileri cikarir -> <video>.notlar.taslak.yaml
#
# Butun ciktilar videonun yaninda, video adiyla durur.
# Sonrasi sana kalmis: taslaktaki 'text:' alanlarini doldur,
# sonra ./onayla.sh <video.mp4> calistir.
set -e
D="$(cd "$(dirname "$0")" && pwd)"; PY="$D/.venv/bin/python"
[ -x "$PY" ] || { echo "Once ./kur.sh calistir."; exit 1; }
[ -n "$1" ] || { echo "Kullanim: ./yap.sh <video.mp4>"; exit 1; }
[ -f "$1" ] || { echo "Dosya yok: $1"; exit 1; }
V="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
C="${V%.*}.cuts.json"

echo "== 1/3 analiz =="      ; "$PY" "$D/analyze.py" "$V"
echo; echo "== 2/3 kesim ==" ; "$PY" "$D/render.py"  "$C"
echo; echo "== 3/3 oneriler ==" ; "$PY" "$D/oner.py" "$C"
echo
echo "----------------------------------------------------------"
echo "SIRA SENDE:"
echo "  1. Su dosyayi ac, 'text:' alanlarini doldur:"
echo "     ${V%.*}.notlar.taslak.yaml"
echo "  2. Sonra calistir:"
echo "     $D/onayla.sh \"$V\""
