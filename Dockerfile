# autokes — video kurgu araci + web arayuzu
# 3.15 icin onnxruntime (faster-whisper bagimliligi) paketi henuz yok.
FROM python:3.15-slim

# ffmpeg: video kesme/birlestirme.  fonts-dejavu: not kartlarindaki yazi tipi
# (Turkce karakterleri destekler).  Ikisi de zorunlu.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /uygulama

# Once sadece bagimlilik listesi kopyalanir: kod degisince
# pip adimi yeniden calismasin diye (Docker katman onbellegi).
COPY requirements.txt web/requirements-web.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt -r requirements-web.txt

COPY analyze.py render.py oner.py onayla.py notes.py bolum.py ./
COPY web/ ./web/

# Whisper modeli buraya iner; docker-compose'da kalici birim olarak baglanir,
# boylece konteyner her yeniden kurulusunda 500 MB tekrar inmez.
ENV HF_HOME=/model-onbellek \
    MEDYA_DIZINI=/media \
    PYTHONUNBUFFERED=1

EXPOSE 8000
CMD ["uvicorn", "web.app:app", "--host", "0.0.0.0", "--port", "8000"]
