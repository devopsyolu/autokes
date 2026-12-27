# Komut satırı

Arayüzün kullandığı scriptleri doğrudan çalıştırabilirsin. İkisi aynı dosyaları
kullanır, istediğin an birinden diğerine geçebilirsin.

```mermaid
flowchart LR
    A[analyze.py] --> C[(.cuts.json)]
    C --> R[render.py] --> K[.kesik.mp4]
    C --> O[oner.py] --> T[.notlar.taslak.yaml] --> Y[onayla.py] --> N[.notlar.yaml]
    K --> P[notes.py] --> S[.notlu.mp4]
    N --> P
    C --> B[bolum.py] --> L[.bolumler.txt]
```

## Örnek

Konteyner çalışırken; videoların konteyner içinde `/media` altındadır:

```bash
docker compose exec autokes python analyze.py /media/kayit.mp4
docker compose exec autokes python render.py  /media/kayit.cuts.json --hiz 1.15
docker compose exec autokes python oner.py    /media/kayit.cuts.json
# kayit.notlar.taslak.yaml içindeki 'text:' alanlarını doldur, sonra:
docker compose exec autokes python onayla.py  /media/kayit.notlar.taslak.yaml
docker compose exec autokes python notes.py   /media/kayit.cuts.json /media/kayit.notlar.yaml
```

Sonuç: `kayit.notlu.mp4`. `oner.py` yeniden çalışınca doldurduğun taslağı
`.yedek1.yaml` adıyla saklar.

## Sık kullanılan ayarlar

| script | ayar | ne yapar |
|---|---|---|
| `analyze.py` | `--model medium` | daha doğru, daha yavaş transkript |
| | `--pad 0.12` | kesim kenarlarında daha çok pay |
| | `--max-gap 0.15` | her kesimden sonra nefes payı |
| | `--max-dolgu 1.5` | bu süreye kadar kelimesiz sesleri keser (varsayılan 1 sn) |
| | `--thresh -45` | sessizlik eşiğini elle verir (dB) |
| `render.py` | `--hiz 1.15` | videoyu hızlandırır (0.5 – 3.0) |
| | `--target-lufs -14` | ses hedefi (varsayılan -16) |
| `oner.py` | `-n 10 --min-puan 1` | daha çok öneri |
| `notes.py` | `--dry-run` | video üretmeden yerleşimi gösterir |
| | `--satir 3 --maxw 520` | kart satır sınırı ve genişliği |
| | `--accent "#FF8A65" --size 38` | kart rengi ve punto |
| `bolum.py` | `--oner -n 14 --en-az-ara 25` | daha sık bölüm önerisi |
| | `--yaz` | listeyi dosyaya da kaydeder |

Tüm ayarlar: `docker compose exec autokes python notes.py --help`
