#!/bin/bash
# Ayni web arayuzunu Docker'siz, dogrudan macOS'ta calistirir.
#
# Neden: Whisper, Apple Silicon'da Metal GPU (MPS) ile CPU'nun ~2 kati
# hizli calisir. Metal Docker konteynerine gecmez, o yuzden uzun
# videolarda bu mod daha hizlidir. Ayni dosyalari kullanir; Docker ile
# bu mod arasinda serbestce gidip gelebilirsin.
#
# Kullanim: ./arayuz.sh [port]   (varsayilan 8080)
set -e
D="$(cd "$(dirname "$0")" && pwd)"
PORT="${1:-8080}"
[ -x "$D/.venv/bin/python" ] || { echo "Once ./kur.sh calistir."; exit 1; }
"$D/.venv/bin/python" -c "import fastapi" 2>/dev/null \
  || uv pip install -q --python "$D/.venv/bin/python" -r "$D/web/requirements-web.txt"

# Videolarin durdugu klasor: once MEDYA degiskeni, sonra .env dosyasi
# (Docker ile ayni), ikisi de yoksa autokes'in bir ustu.
if [ -z "$MEDYA" ] && [ -f "$D/.env" ]; then
  MEDYA="$(sed -n 's/^MEDYA=//p' "$D/.env" | tail -1)"
fi
export MEDYA_DIZINI="${MEDYA:-$(dirname "$D")}"
echo "medya klasoru : $MEDYA_DIZINI"
echo "arayuz        : http://localhost:$PORT"
echo "(Metal GPU otomatik secilir; durdurmak icin Ctrl+C)"
echo
cd "$D"
exec .venv/bin/uvicorn web.app:app --host 127.0.0.1 --port "$PORT"
