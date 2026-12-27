# Yerel çalıştırma (isteğe bağlı)

Asıl yöntem `docker compose`. Apple Silicon Mac'te uzun videolar için aynı
arayüzü Docker'sız çalıştırabilirsin: konuşma tanıma Metal GPU'da yaklaşık 2 kat
hızlıdır ve Metal, Docker'da kullanılamaz.

```mermaid
flowchart TD
    S{Apple Silicon ve uzun video?}
    S -->|hayır| D[docker compose up -d]
    S -->|evet| Y[./arayuz.sh]
    D --> A[Aynı arayüz, aynı dosyalar]
    Y --> A
```

## Örnek

[Homebrew](https://brew.sh) kurulu olmalı.

```bash
docker compose down      # ikisi de 8080 portunu kullanır
./kur.sh                 # bir kez: ffmpeg, uv, Python paketleri
./arayuz.sh              # http://localhost:8080, durdurmak için Ctrl+C
```

Video klasörünü Docker gibi `.env` içindeki `MEDYA` satırından okur. Başka port
için: `./arayuz.sh 8090`

## Betikler

| betik | iş |
|---|---|
| `kur.sh` | gerekenleri kurar |
| `arayuz.sh` | arayüzü başlatır |
| `yap.sh video.mp4` | analiz, kesim ve önerileri arka arkaya yapar |
| `onayla.sh video.mp4` | notları tek tek sorar, onaylananları basar |
| `temizle.sh video.mp4` | ara dosyaları siler (`.16k.wav`, `.cuts.json`, `.notecards/`) |

`.cuts.json` silinirse notları yeniden basmak için analizi baştan yapman gerekir.

## Bilmen gerekenler

- Metal açılmazsa program bunu yazıp CPU'ya döner. Elle seçmek için:
  `.venv/bin/python analyze.py video.mp4 --device cpu`
- Mac'te Helvetica, Docker'da DejaVu yazı tipi kullanılır. DejaVu biraz daha
  geniştir, aynı not Docker'da bir satır fazla tutabilir.
