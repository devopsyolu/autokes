# tests

İki tür test var: **birim testleri** daha önce çıkmış hataların geri
gelmediğini saniyeler içinde dener, **duman testi** uygulamayı gerçek bir
videoyla baştan sona çalıştırır. İkisi de CI'da çalışır.

```mermaid
flowchart LR
    V[deneme.mp4] --> A[analiz] --> K[kesim] --> N[not basma] --> S[süre ve önizleme kontrolü]
```

## Örnek

Birim testleri (video gerekmez, sonunda `OK` yazar):

```bash
.venv/bin/python -m unittest discover -s tests
```

Duman testi. Arayüz çalışırken, medya klasöründeki kısa bir konuşma videosuyla:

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
| `test_birim.py` | birim testleri |
| `duman.py` | duman testi, ek paket istemez |
