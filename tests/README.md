# tests

Uygulamayı gerçek bir videoyla baştan sona deneyen duman testi. Paket
güncellemeleri bir şeyi bozduysa CI'da burada ortaya çıkar.

```mermaid
flowchart LR
    V[deneme.mp4] --> A[analiz] --> K[kesim] --> N[not basma] --> S[süre ve önizleme kontrolü]
```

## Örnek

Arayüz çalışırken, medya klasöründeki kısa bir konuşma videosuyla:

```bash
python3 tests/duman.py http://localhost:8080 deneme.mp4
```

Her adım için `ok` satırı, sonunda `Hepsi gecti.` yazar. Bir adım bozuksa
`HATA` yazıp durur.

**Dikkat:** Videonun yanındaki `.cuts.json`, `.notlar.yaml`, `.kesik.mp4` ve
`.notlu.mp4` dosyalarının üzerine yazar. Gerçek kaydınla değil, kopyayla dene.

## Dosyalar

| dosya | iş |
|---|---|
| `duman.py` | testin kendisi, ek paket istemez |
