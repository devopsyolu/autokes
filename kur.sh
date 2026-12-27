#!/bin/bash
# Yeni bir bilgisayarda kurulum. Bir kere calistirilir.
set -e
cd "$(dirname "$0")"

echo "== 1/3 sistem araclari =="
command -v brew   >/dev/null || { echo "Homebrew yok. https://brew.sh adresinden kur."; exit 1; }
command -v ffmpeg >/dev/null || brew install ffmpeg
command -v uv     >/dev/null || brew install uv
echo "   ffmpeg: $(ffmpeg -version | head -1 | cut -d' ' -f3)"

echo "== 2/3 python ortami =="
[ -d .venv ] || uv venv --python 3.12 .venv

echo "== 3/3 python paketleri =="
uv pip install -r requirements.txt -r web/requirements-web.txt

echo
echo "Kurulum bitti."
echo "Ilk calistirmada Whisper modeli (~500 MB) indirilir, bir kereye mahsus."
echo "Dene:"
echo "  ./yap.sh video.mp4    (komut satiri)"
echo "  ./arayuz.sh           (tarayici arayuzu, http://localhost:8080)"
