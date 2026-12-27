# autokes

Türkçe konuşma videolarını yarı otomatik kurgular: sessizlikleri keser, sesi
düzeltir, onayladığın notları ekrana basar ve YouTube bölüm listesi üretir.
Altyazı üretmez.

```mermaid
flowchart LR
    V[video.mp4] --> A[Analiz] --> K[Kesim ve ses] --> N[Onaylı notlar] --> S[video.notlu.mp4]
    A --> B[Bölüm listesi]
```

## Çalıştırma

Gereken tek şey [Docker](https://docs.docker.com/get-started/get-docker/).

```bash
cp .env.ornek .env             # içine videolarının tam yolunu yaz
docker compose up -d --build
```

Tarayıcıda **http://localhost:8080** adresini aç. Arayüzde şifre olmadığı için
yalnızca bu bilgisayardan açılır. İlk analizde konuşma tanıma modeli (~500 MB)
bir kez indirilir.

```bash
docker compose logs -f         # günlükler
docker compose down            # durdur
```

## Örnek

1. Soldan `kayit.mp4` dosyasını seç, **Analizi başlat**'a bas.
2. Önerilen notlara metnini yaz, beğendiklerini **Onayla**.
3. **Kaydet ve videoyu üret**'e bas.

Sonuç videonun yanına `kayit.notlu.mp4` olarak yazılır. Orijinal video değişmez.

## Belgeler

| sayfa | konu |
|---|---|
| [Arayüz](docs/arayuz.md) | adımlar, manuel kesim, hız |
| [Notlar](docs/notlar.md) | not dosyası, çapa, kart sınırları |
| [Bölümler](docs/bolumler.md) | YouTube bölüm listesi |
| [Komut satırı](docs/komut-satiri.md) | scriptler ve ayarlar |
| [Yerel çalıştırma](docs/yerel.md) | Docker'sız, Mac'te Metal GPU ile |
| [Nasıl çalışır](docs/nasil-calisir.md) | tasarım kararları, bilinen sınırlar |

## Katkı

`main`e doğrudan push kapalıdır: dal aç, PR gönder. CI her PR'da uygulamayı
kısa bir videoyla dener ([ayrıntı](.github/workflows/README.md)); testler
geçmeden merge edilemez.
