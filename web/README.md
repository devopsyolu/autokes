# web

Tarayıcı arayüzünün sunucusu (FastAPI). Kurguyu kendisi yapmaz: kök klasördeki
scriptleri arka planda çalıştırır ve durumlarını bildirir.

```mermaid
sequenceDiagram
    Tarayıcı->>app.py: POST /api/uret
    app.py->>render.py: kesim gerekiyorsa
    app.py->>notes.py: onaylı not varsa
    Tarayıcı->>app.py: GET /api/jobs/ID
    app.py-->>Tarayıcı: adım, günlük, durum
```

## Örnek

```bash
curl http://localhost:8080/api/videolar
```

Medya klasöründeki videoları JSON olarak döndürür. Bütün uçların listesi:
http://localhost:8080/docs

## Bilmen gerekenler

- İşler bellekte tutulur, sunucu yeniden başlarsa kaybolur.
- Aynı videoda ikinci bir iş 409 hatasıyla reddedilir.
- Şifre yoktur; sunucuyu ağa açma.

## Dosyalar

| dosya | iş |
|---|---|
| `app.py` | API |
| `requirements-web.txt` | sunucunun paketleri |
| [`static/`](static/README.md) | arayüz sayfası |
