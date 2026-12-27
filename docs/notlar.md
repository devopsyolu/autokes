# Notlar

Program not yazmaya değer anları önerir; metni sen yazar, sen onaylarsın.

```mermaid
flowchart LR
    T[Transkript] --> O[Öneri] --> Y[Metni yaz] --> E{Onay?}
    E -->|evet| V[Ekrana çıkar]
    E -->|hayır| X[Atlanır]
```

## Örnek

Arayüz notları videonun yanındaki `<video>.notlar.yaml` dosyasına yazar. Elle de
düzenleyebilirsin:

```yaml
- onay: evet                # hayir ise atlanır
  at: "sektörle ilgili"     # transkriptten bir söz
  text: "Bu kişisel gözlem."
  pos: sagalt               # sagust sagalt solust solalt altorta ustorta
  dur: 4.5                  # kaç saniye kalsın
  kay: 1.5                  # isteğe bağlı: 1,5 sn geç (eksi ise erken)
  title: "NOT"              # isteğe bağlı üst satır
```

`onay` satırını hiç yazmazsan komut satırı notu onaylı, arayüz onaysız sayar;
her zaman yaz.

## Çapa neden zaman değil söz?

Zaman yazarsan kesimi değiştirdiğinde bütün notlar kayar. Söze bağlı not, yeni
zamanını kendisi bulur. Sözün tamamı bulunamazsa ilk kelimesinin geçtiği yer
kullanılır ve üretim günlüğüne uyarı yazılır; o da yoksa not atlanır.

Whisper'ın yanlış anladığı kelimeleri çapa yapma. Arayüz emin olunmayan
kelimeleri üstte listeler.

## Zamanı kaydırma

- **Oynatıcıdaki ana taşı:** notu, sağdaki videonun durduğu ana bağlar.
- **−0,5s / +0,5s:** çapayı değiştirmeden kaydırır.
- **▶ Göster:** üretilmiş videoda notun 1 saniye öncesine gider.

## Kart sınırları

Kart en fazla **5 satırdır**. Metin sığmazsa yazı 34px'ten 22px'e kadar
küçülür, yine sığmazsa sonu `...` ile kırpılır. Yazarken alttaki sayaç bunu
gösterir: sarı sınırda, kırmızı kırpılacak demektir.

Kart, ekrandaki slayt veya yazıyla çakışabilir; önizlemeye bakıp konumu değiştir.
