# Nasıl çalışır

```mermaid
flowchart LR
    S[Ses enerjisi] -->|nerede sessizlik var| C[(.cuts.json)]
    W[Whisper] -->|ne söylendi| C
    C --> F[ffmpeg: kes, hızlandır, ses seviyesi] --> P[Pillow kartları + overlay]
```

## Tasarım kararları

- **Sessizlik ses enerjisinden bulunur.** Whisper aradaki sessizliği kelimenin
  içine kattığı için zamanları kesime uygun değildir; yalnızca ne söylendiği
  için kullanılır.
- **Eşik her kayıt için ayrı hesaplanır** (Otsu yöntemi). Sabit bir dB değeri
  kısık kayıtlarda kelimeleri böler.
- **Notlar PNG kart olarak çizilir.** Homebrew'un ffmpeg'inde yazı filtreleri
  yoktur, `overlay` ise her yerde çalışır.
- **Kesim gerekmiyorsa atlanır.** `.cuts.json` içindeki `render_imza`, videonun
  hangi kesim ve hızla üretildiğini tutar.

## Örnek: not önerisi nasıl puanlanır?

"2026 yılında bence Docker yeterli." → yıl +3, görüş +3, terim +2 = **8 puan**

| cümlede ne var | puan |
|---|---|
| yıl | +3 |
| kişisel görüş ("bence", "düşünüyorum") | +3 |
| yıl yoksa, başka bir sayı | +2 |
| teknik terim | +2 |
| öncesinde uzun duraklama | +2 |
| Whisper'ın emin olmadığı kelime | +1 |
| 4 kelimeden kısa / 30 kelimeden uzun | −2 / −1 |

En az 2 puan alanlardan en iyileri önerilir (arayüzde 8, komut satırında 6).
Kendi alanının terimlerini `oner.py` içindeki `TERIM` listesine ekleyebilirsin.

## Bilinen sınırlar

- **Dolgu kelimeleri de kesilir:** "yani", "şey", "hani", "işte", "falan" gibi.
  İstemiyorsan `analyze.py` içindeki `FILLER_TOKENS` listesinden çıkar.
- **Whisper bazen bir cümleyi hiç yazıya dökmez.** 1 saniyeden uzun kelimesiz
  sesler bu yüzden videoda bırakılır ve uyarı gösterilir. Daha kısa olanlar
  dolgu sayılıp kesilir.
- **"ııı", "eee" sesleri her zaman yakalanmaz.** Whisper bunları bazen yandaki
  kelimeye katar.
- **Transkript hatasız değildir.** Türkçede `medium` modeli daha doğrudur.
