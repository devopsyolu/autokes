# static

Arayüzün tamamı tek dosyadır: `index.html`. Çerçeve ve derleme adımı yoktur.

```mermaid
flowchart LR
    API[/api/proje/] --> P[proje nesnesi] --> C["ciz()"] --> E[ekran]
    E -->|kullanıcı değiştirir| P
```

## Örnek

`index.html` içinde bir düğmenin yazısını değiştir, sonra:

```bash
docker compose up -d --build
```

Sayfayı yenileyince yeni yazı görünür.

## Bilmen gerekenler

- Dosya adı, not ve transkript gibi metinleri HTML'e her zaman `esc()` ile koy.
- Bu klasördeki her dosya tarayıcıdan erişilebilir, gizli bilgi koyma.
