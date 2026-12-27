# YouTube bölümleri

Açıklamaya yapıştıracağın bölüm listesini üretir. Başlıkları sen yazarsın,
zamanları program son videoya göre hesaplar.

```mermaid
flowchart LR
    D[Uzun duraklamalar] --> O[Bölüm önerisi] --> B[Başlığı yaz] --> K[Kaydet ve listeyi üret] --> P[Panoya kopyala]
```

Konu değiştiren kişi durur. Program en uzun duraklamaları bölüm başlangıcı
olarak önerir; iki öneri arasında en az 45 saniye bırakır.

## Örnek

Arayüzde **4 · Bölümler** kısmında başlıkları yaz, **Kaydet ve listeyi üret**'e bas:

```
⏱️ Bölümler
00:00 Giriş
03:46 Kurulum
08:38 Sık yapılan hatalar
```

Liste `<video>.bolumler.txt` olarak da kaydedilir. Bölümler de notlar gibi söze
bağlıdır: kesimi ya da hızı değiştirirsen listeyi yeniden üretmen yeter.

## YouTube'un şartları

| şart | program ne yapar |
|---|---|
| İlk bölüm 00:00 olmalı | ilk bölümü sıfıra çeker |
| En az 3 bölüm olmalı | azsa uyarır |
| Her bölüm en az 10 sn olmalı | öncekine çok yakın olanı eler, son bölüm kısaysa uyarır |

Başlığı boş olan veya çapası bulunamayan bölüm atlanır ve uyarı gösterilir.
