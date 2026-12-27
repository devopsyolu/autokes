# Arayüz

Solda videolar, ortada düzenleme, sağda sabit önizleme durur.

```mermaid
flowchart LR
    A[Analizi başlat] --> N[1 Notlar] --> M[2 Manuel kesim] --> U[Kaydet ve videoyu üret] --> S[3 Sonuç] --> B[4 Bölümler]
    S -. düzelt .-> N
```

**Kaydet ve videoyu üret** notları ve kesimi kaydeder, sonra videoyu üretir.
Kesim ve hız değişmediyse yalnızca notları yeniden basar, bu çok daha kısa sürer.
Sayfayı yenilersen süren işe geri dönersin; sunucu yeniden başlarsa iş kaybolur.

## Görünüm

- **Bölge başlığına tıkla:** Notlar, Manuel kesim, Sonuç, Bölümler ve Transkript
  açılıp kapanır. Her bölgenin kendi soluk rengi vardır.
- **Önizlemeyi gizle / göster** (sağ üst): video panelini kapatır, geri getirir.
- **☰** (sol üst): video listesini açıp kapatır.
- **Transkripti kopyala:** metnin tamamını panoya alır.

Tercihler tarayıcıda hatırlanır.

## Manuel kesim

Her satır videoda **kalan** bir parçadır.

- **İşareti kaldır:** parça atılır.
- **Başlangıç / bitiş:** saniyeyi elle kaydır.
- **▶ dinle:** parçayı orijinal videodan çalar.
- **Aralık kes:** istediğin iki an arasını atar. **Videoya geri ekle** kesileni
  geri getirir.
- **Sıfırla:** kaydedilmiş son kesime döner.
- **Süzgeçler:** kısa, sözsüz veya atılan parçaları gösterir; sözde arama yapar.

Süre tablosu elle kestiğini **kaydedilmiş son kesime** göre gösterir.

## Örnek: araya giren telefon sesini atmak

1. Sağdaki videoyu sesin başında durdur, "Baştan" yanındaki **⇤ şu an**'a bas.
2. Sesin sonunda durdur, "Sona" yanındaki **⇤ şu an**'a bas.
3. **▶ Kesimi dene** ile dinle, **✂ Bu aralığı kes** ile uygula, sonra üret.

## Hız

1.00x – 2.00x arası seçilir. Ses tizleşmez, not ve bölüm zamanları kendiliğinden
uyar. Konuşma için 1.10x – 1.25x çoğu zaman yeterlidir.

## Video listesi

OBS'in ürettiği aynı adlı MKV ve MP4 tek satır görünür (`+mkv` rozeti), MP4
kullanılır. Boyutları %5'ten fazla farklıysa ayrı listelenirler.
