# autokes

Konuşma videolarını yarı otomatik kurgulayan küçük bir araç seti.

Üç iş yapar:

1. **Boşlukları keser** — konuşma aralarındaki sessizlikleri atar.
2. **Sesi düzeltir** — kısık kaydı standart seviyeye çeker.
3. **Not önerir** — videoda yorum yazmaya değer anları bulur, sana sorar,
   onayladıklarını ekrana basar.

Altyazı üretmez. Amaç videoyu baştan sona yazıyla doldurmak değil,
sadece önemli yerlere senin yorumunu düşmek.

---

## Kurulum (yeni bir bilgisayarda)

### Gereken araçlar

| araç | ne işe yarar | nasıl kurulur |
|---|---|---|
| **Homebrew** | paket yöneticisi | https://brew.sh |
| **ffmpeg** | video/ses kesme ve birleştirme | `brew install ffmpeg` |
| **uv** | Python ortamı kurar | `brew install uv` |
| **Python 3.12+** | scriptleri çalıştırır | uv kendi indirir |

Grafik arayüzü kullanacaksan yukarıdakilerin hiçbiri gerekmez, sadece:

| araç | nasıl kurulur |
|---|---|
| **Docker Desktop** | https://docker.com — sonra `docker compose up -d --build` |

### Python paketleri

`requirements.txt` içinde: `faster-whisper`, `numpy`, `pillow`, `pyyaml`.

### Tek komutla

```bash
cd autokes
./kur.sh
```

`kur.sh` eksik olanı kurar, Python ortamını hazırlar.

Web arayüzünü Docker'sız (`./arayuz.sh`) kullanacaksan bir kez de şunu çalıştır:

```bash
uv pip install -r web/requirements-web.txt
```

**İlk çalıştırmada** Whisper konuşma tanıma modeli indirilir (~500 MB,
`small` modeli için). Bir kereye mahsustur, `~/.cache/huggingface` altına
kaydedilir. İnternet gerekir; sonraki çalıştırmalar çevrimdışı çalışır.

---

## Kullanım

### 1. Videoyu işle

```bash
./yap.sh ~/Movies/kayit.mp4
```

Bu üç şey üretir:

- `kayit.cuts.json` — kesim listesi ve transkript
- `kayit.kesik.mp4` — boşlukları atılmış, sesi düzeltilmiş video
- `kayit.notlar.taslak.yaml` — not önerileri

Bütün çıktılar **videonun yanında, video adıyla** durur. Böylece birden
çok videoyla çalışırken dosyalar birbirini ezmez.

### 2. Notları yaz

`kayit.notlar.taslak.yaml` dosyasını aç. Her öneri böyle görünür:

```yaml
# --- oneri 4 | 23.7s | puan 7 | tarih/yil; kisisel gorus
#     soyledigin: "Şu anda da aralık 2026'da aslında çalıştığım yer veya..."
- onay: hayir
  at: "Şu anda da aralık"
  text: ""          # <-- BURAYI DOLDUR
  pos: sagalt
  dur: 4.0
```

Yorum satırları sana o anda ne söylediğini hatırlatır. Sen sadece
`text:` alanını doldurursun. Beğenmediğin öneriyi silebilirsin.

### 3. Onayla ve bas

```bash
./onayla.sh ~/Movies/kayit.mp4
```

Her notu tek tek gösterir ve sorar:

```
[1/4]  capa: "Şu anda da aralık"   konum: sagalt   sure: 4.0s
    metin: "Kayıt tarihi: Aralık 2026"
    [e]vet / [h]ayir / [d]uzenle / [k]onum / [q]cik >
```

- `e` — onayla, ekrana çıksın
- `h` — bu notu atla
- `d` — metni şimdi değiştir
- `k` — konumu değiştir
- `q` — çık

Onayladıkların `kayit.notlar.yaml` dosyasına yazılır ve videoya basılır:
`kayit.notlu.mp4`

**Hiçbir not sen onaylamadan ekrana çıkmaz.** `notes.py` `onay: hayir`
yazan notları atlar. Dikkat: elle yazdığın bir notta `onay` satırı **hiç
yoksa** `notes.py` onu eski dosyalarla uyum için onaylı sayar.

---

## Not dosyası

```yaml
- onay: evet                    # 'evet' olmayan not ekrana çıkmaz
  at: "sektörle ilgili"         # transkriptten bir söz — ZAMAN DEĞİL
  title: "NOT"                  # isteğe bağlı üst satır
  text: "Bu kişisel gözlem."    # ekranda görünecek yazı
  pos: sagalt                   # sagust sagalt solust solalt altorta ustorta
  dur: 4.5                      # kaç saniye kalsın
  kay: 1.5                      # isteğe bağlı: son videoda 1,5 sn geç (- ise erken)
```

**`at` neden zaman değil söz?** Çünkü zaman yazarsan, kesim ayarlarını bir
kez değiştirdiğinde bütün notlar kayar. Söze bağlarsan program o sözü
transkriptte bulur, yeni zamana kendi hesaplar. Videoyu istediğin kadar
yeniden kes, notlar yerinde kalır.

Sözün tamamı bulunamazsa program **ilk kelimesinin** geçtiği ilk yeri kullanır;
bu yanlış bir an olabilir, `--dry-run` çıktısındaki `capa:` alanından kontrol
et. İlk kelime de yoksa not atlanır ve uyarı basılır — sessizce kaybolmaz.

Zorunlu durumda `at:` yerine `t: 12.5` yazıp elle zaman verebilirsin,
ama önerilmez.

---

### Notun zamanını arayüzden kaydırma

Her not kartında notun son videoda hangi saniyeler arasında göründüğü yazar.
Üç şekilde kaydırabilirsin:

- **Oynatıcıdaki ana taşı** — videoyu istediğin yerde durdur, düğmeye bas.
  Program o anda söylenen sözü çapa yapar (transkriptte tek olana kadar
  uzatır), kalan küçük farkı `kay` ile kapatır.
- **−0,5s / +0,5s** ya da kutuya saniye yazmak — çapayı değiştirmeden kaydırır.
- **▶ Göster** — kesilmiş videoda notun 1 saniye öncesine gider.

Not yine söze bağlı kalır, yani kesimi değiştirirsen de yerini korur.
Kesim değişmediyse üretim sadece notları yeniden basar.

---

## Videoyu hızlandırma (1.15x gibi)

Konuşma videolarında en ucuz iyileştirme budur: boşlukları kestikten
sonra kalanı biraz hızlandırmak. %10-25 arası izleyicinin fark etmediği,
ama videoyu belirgin şekilde toparlayan bir aralıktır.

```bash
.venv/bin/python render.py video.cuts.json --hiz 1.15
```

Arayüzde hem **Analizi başlat** kartında hem de **Manuel kesim**
bölümünde bir "Hız" kutusu var (1.00x – 2.00x).

### Nasıl yapıyor

İki filtre birlikte çalışıyor:

- `setpts=PTS/1.15` — görüntü kareleri birbirine yaklaşır, görüntü hızlanır.
- `atempo=1.15` — ses aynı oranda hızlanır **ama perdesi bozulmaz**.
  Sesin tizleşmesi (Alvin ve Sincaplar etkisi) olmaz.

Ardından `fps` filtresiyle kare hızı kaynağın değerine geri sabitlenir.
Bu olmazsa çıktı 30 yerine 34,5 fps olur ve bazı oynatıcılar ile YouTube
tuhaf davranır.

`loudnorm` en sona bırakılmıştır, böylece hızlandırılmış sesin gerçek
seviyesini ölçer.

### Notlar kendiliğinden uyar

`render.py` kullanılan hızı `.cuts.json` içine `hiz` anahtarıyla geri
yazar. `notes.py` ve arayüzün önizlemesi bunu okuyup not zamanlarını hıza
böler. Yani hızı değiştirince notları elle kaydırman gerekmez.

Ölçülen örnek: 36,0s kayıt → kesimle 30,0s → 1.25x ile 24,1s. Aynı not
1,91. saniyeden 1,49. saniyeye kendiliğinden kaydı.

Sınır: `--hiz` 0.5 ile 3.0 arasında. 2.0 üstünde `atempo` sesi bozmaya
başlar, konuşma için 1.0–1.5 arası önerilir.

---

## Manuel kesim adımı

Otomatik kesim iyidir ama mükemmel değildir. Arayüzde **Sonuç**
bölümünden hemen önce bir **2 · Manuel kesim** bölümü var.

Orada videoda *kalan* her parça bir satır olarak listelenir:

| Kalsın | Başlangıç | Bitiş | Süre | Söylediğin |
|---|---|---|---|---|
| ☑ | 1.73 | 4.39 | 2.66s | arkadaşlar kanala hoşgeldiniz |
| ☑ | 5.41 | 5.87 | 0.46s | çok |
| ☐ | 8.16 | 8.23 | 0.07s | *(boş)* |

Yapabileceklerin:

- **İşareti kaldır** → o parça tamamen atılır. Yukarıdaki örnekteki
  0,07 saniyelik boş parça gibi, otomatik kesimin bıraktığı artıkları
  böyle temizlersin.
- **Başlangıç / bitiş saniyesini elle kaydır** → bir kelimenin başı
  kesildiyse 0,05'lik adımlarla düzeltirsin.
- **▶ dinle** → o parçayı orijinal videodan çalar, karar vermeden önce
  dinlersin.
- **Aralık kes** → parça sınırlarından bağımsız, istediğin iki an arasını atar.
  Videoyu durdurup "⇤ şu an" ile başı ve sonu işaretle (Orijinal, Kesilmiş ya da
  Notlu sekmesinde; saniye orijinale çevrilir), "▶ Kesimi dene" ile dinle,
  "✂ Bu aralığı kes" ile uygula. Bir parçanın ortasını kesersen parça ikiye bölünür.
- **Videoya geri ekle** → kesilmiş bir aralığı geri getirir.
- **Sıfırla** → kaydedilmiş son kesime döner.

Altta kaç parçanın açık olduğunu, kalan süreyi ve hızla birlikte son
süreyi canlı görürsün.

Uzun kayıtlarda parça sayısı yüzlerle ifade edilir (29 dakikalık kayıtta
470 parça çıktı). Liste bu yüzden kendi içinde kaydırılır ve süzgeçleri
vardır: **kısa (<0.5s)** artık parçaları, **sözsüz** hiç kelime
içermeyenleri, **atılanlar** kapattıklarını gösterir. Söz içinde arama
da yapabilirsin.

**Kaydet ve videoyu üret** düğmesi kesimi `.cuts.json`'a yazar,
videoyu yeniden keser ve **onaylı notların varsa onları da yeniden
basar** — yoksa Sonuç bölümünde yeni kesime uymayan eski video kalırdı.

Notları elle düzeltmen gerekmez: notlar zamana değil söze bağlı olduğu
için yeni kesim listesine kendiliğinden uyarlar.

Birkaç küçük güvenlik önlemi var: çakışan parçalar birleştirilir,
video süresinin dışına taşan değerler kırpılır, 0,05 saniyeden kısa
parçalar atılır ve hepsini birden kapatmana izin verilmez.

---

## YouTube bölümleri (chapters)

Final video hazır olduktan sonra, açıklamaya yapıştıracağın bölüm
listesini program üretir:

```
⏱️ Bölümler
00:00 Giriş
03:46 Kod yazma işi bitti mi?
06:06 Yazılımcılığa talep ve maaşlar
08:38 Siber güvenlik: AI'ın en büyük riski
12:18 Sunum: ABD vs Çin, açık kaynak modeller
19:20 MCP, Skill'ler ve güvenlik
20:26 2027'de bizi neler bekliyor?
```

**Başlıkları sen yazarsın, zamanları program hesaplar.** Bölüm de not
gibi zamana değil **söze** bağlanır, yani kesimi ya da hızı
değiştirirsen zamanlar kendiliğinden kayar.

### Konu geçişlerini nasıl buluyor

İnsan konu değiştirirken durur. O duraklamalar orijinal kayıtta durur —
kesim sonrası videoda yoklar ama `.cuts.json` içinde kayıtlıdır. Program
kesilen boşlukları uzunluğa göre sıralar ve en uzun olanları bölüm
başlangıcı adayı sayar.

29 dakikalık gerçek bir kayıtta ölçtüm: en uzun boşluk 74 saniyeydi ve
tam olarak "2027'den ne bekliyoruz?" cümlesinden önce geliyordu. İkinci
sırada 7,3 saniyelik bir duraklama vardı, o da yeni bir konunun başıydı.

Birbirine çok yakın adaylar elenir (varsayılan: iki bölüm arası en az
45 saniye), çünkü 20 saniyelik bölüm işe yaramaz.

### Kullanım

```bash
# 1) Önerileri üret (taslak dosya yazar)
.venv/bin/python bolum.py video.cuts.json --oner -n 9

# 2) <video>.bolumler.taslak.yaml dosyasını aç, başlıkları yaz,
#    <video>.bolumler.yaml olarak kaydet

# 3) Listeyi bas
.venv/bin/python bolum.py video.cuts.json
.venv/bin/python bolum.py video.cuts.json --yaz   # .bolumler.txt olarak da kaydet
```

Arayüzde **4 · Bölümler** bölümü aynı işi yapar: zaman sütunu canlı
hesaplanır, "Panoya kopyala" ile listeyi alırsın.

### YouTube kurallarını kontrol eder

YouTube bölümleri göstermek için üç şart arar; program hepsini denetler:

- İlk bölüm **00:00** olmalı — program ilk bölümü zorla sıfıra çeker.
- En az **3 bölüm** olmalı — azsa uyarı basar.
- Her bölüm en az **10 saniye** sürmeli — öncekine 10 saniyeden yakın bölümü
  eler; son bölüm kısaysa sadece uyarır.

Çapası (ilk kelimesi bile) transkriptte bulunamayan ya da başlığı boş olan bölüm de
atlanır ve uyarı basılır — sessizce kaybolmaz.

Zaman biçimi bir saatin altında `04:21`, üstünde `1:02:03` olur.

---

## Dosyalar ne yapıyor

| dosya | adım | iş |
|---|---|---|
| `analyze.py` | 1 | sessizlikleri bulur, konuşmayı yazıya çevirir → `.cuts.json` |
| `render.py` | 2 | kesimleri uygular, **hızlandırır**, sesi normalize eder → `.kesik.mp4` |
| `oner.py` | 3 | not yazmaya değer anları bulur → `<video>.notlar.taslak.yaml` |
| `onayla.py` | 4 | notları tek tek sorar → `<video>.notlar.yaml` |
| `notes.py` | 5 | onaylı notları videoya basar → `.notlu.mp4` |
| `bolum.py` | 6 | YouTube bölüm listesi üretir → `.bolumler.txt` |
| `yap.sh` | — | 1-2-3'ü arka arkaya çalıştırır |
| `onayla.sh` | — | 4-5'i arka arkaya çalıştırır |
| `kur.sh` | — | yeni bilgisayarda kurulum |
| `temizle.sh` | — | ara dosyaları siler (`.16k.wav`, `.cuts.json`) |
| `arayuz.sh` | — | web arayüzünü yerel çalıştırır (Metal GPU'lu) |

İşlem sırasında videonun yanında `.16k.wav` (çıkarılmış ses) ve
`.cuts.json` kalır. İşin bitince `./temizle.sh video.mp4` ile silebilirsin,
ama `.cuts.json`'ı silersen notları yeniden basmak için `yap.sh`'ı
baştan çalıştırman gerekir.

### analyze.py nasıl çalışıyor

Sessizlik eşiğini **sabit bir dB değeri olarak almaz**, kaydın kendi ses
dağılımından hesaplar (Otsu yöntemi). Bu önemli: her kaydın seviyesi
farklı. Test videosunda ses -31.9 LUFS'tu (çok kısık) ve sabit -34 dB
eşiği konuşmanın tam ortasına düşüp kelimeleri parçalıyordu.

Konuşma sınırları **ses enerjisinden** bulunur. Whisper sadece *ne
söylendiğini* öğrenmek için kullanılır, *ne zaman* söylendiği için değil —
çünkü Whisper kelime zaman damgalarını bitişik üretir, boşlukları
kelimelerin içine yutar. Bir kelime 1.58 saniye işaretlenmişti ama
içinde 0.97 saniye sessizlik vardı.

### oner.py nasıl puanlıyor

Transkripti cümlelere böler, her cümleye bakar:

| sinyal | puan |
|---|---|
| yıl geçiyor (1900–2099) | +3 |
| kişisel görüş kalıbı ("bence", "hissiyatım", "düşünüyorum") | +3 |
| yıl dışında bir sayı geçiyor (yıl varsa ayrıca eklenmez) | +2 |
| teknik terim geçiyor | +2 |
| uzun duraksamadan sonra geliyor (konu geçişi) | +2 |
| Whisper'ın emin olmadığı kelime var | +1 |
| cümle çok kısa (4 kelimeden az) | −2 |
| cümle çok uzun (30 kelimeden fazla) | −1 |

Eşiği geçenleri puana göre sıralar, en iyi 6 tanesini önerir (arayüzden
başlatılan analizde 8).

Terim listesi `oner.py` içinde `TERIM` değişkeninde — kendi alanından
kelime ekleyebilirsin.

**oner.py notun metnini yazmaz.** Sadece nereye not düşmen gerektiğini
söyler. Metin editöryel karar, onu sen yazarsın (ya da transkripti
Claude'a verip taslak yazdırırsın).

### notes.py neden PNG çiziyor

Homebrew'un `ffmpeg` paketi `libass`/`freetype` olmadan derleniyor, yani
`subtitles` ve `drawtext` filtreleri yok. Docker imajındaki Debian
ffmpeg'inde ikisi de var, ama aynı kodun iki ortamda da çalışması için not
kartları Pillow ile PNG olarak çizilip `overlay` filtresiyle bindiriliyor.

`overlay` her ffmpeg derlemesinde bulunur, yani bu yöntem ffmpeg'i yeniden
derlemeni gerektirmez. Bonus olarak yuvarlak köşe, saydamlık ve kenar
vurgu çubuğu birkaç satır Pillow koduyla çiziliyor.

### Not kartı en fazla 5 satır

Uzun bir not yazarsan kart büyüyüp kadrajı kaplardı. Ölçtüm: 9 satırlık
bir metin 493 piksel yüksekliğe çıkıyor, yani 1080p karenin neredeyse
yarısı. Bu yüzden kartta varsayılan olarak **en fazla 5 satır** gösterilir.

Program sırayla şunları dener:

1. İstediğin puntoyla (varsayılan 34px) metni satırlara böler.
2. 5 satıra sığmazsa puntoyu 2'şer düşürerek küçültür — yaklaşık
   üçte bire kadar (34px → 22px).
3. O da yetmezse son satırı `...` ile kırpar **ve uyarı basar**.
   Sözlerin sessizce kaybolmaz.

Arayüzde not metnini yazarken altında canlı bir sayaç var:

- `3/5 satır` — rahat sığıyor
- `5/5 satır · yazı 22px'e küçültüldü` — sarı, sınırdasın
- `5 satır — 5 satıra sığmıyor, sonu kırpılacak. Kısalt.` — kırmızı

Sınırı değiştirmek istersen `--satir 3` ya da `--satir 8` verebilirsin.
Kartın genişliği ayrı bir ayar: `--maxw 520`.

**Dikkat — yerel ve Docker aynı satır sayısını vermeyebilir.** macOS'ta
Helvetica, Docker'da DejaVu kullanılır ve DejaVu biraz daha geniştir.
Ölçtüğüm örnek: aynı metin yerelde 4 satır, Docker'da 5 satır.

Pratikte sorun çıkarmaz, çünkü sınırı aşan metin önce küçültülür,
ancak o da yetmezse kırpılır. Yine de sınırda bir not yazıyorsan
(sayaç sarıysa) **hangi ortamda basacaksan orada kontrol et** — ya da
birkaç kelime kısaltıp payı bırak.

---

## Docker ile grafik arayüz

Terminal yerine tarayıcıdan yönetmek istersen.

### Çalıştır

```bash
cd autokes
docker compose up -d --build
```

Sonra tarayıcıda: **http://localhost:8080**

İlk kurulum birkaç dakika sürer (imaj + Whisper modeli). Model kalıcı bir
Docker biriminde (`autokes_model-onbellek`) saklanır, bir daha inmez.
Ölçtüğüm fark: ilk analiz 340 saniye, ikincisi 5 saniye.

### OBS'in MKV + MP4 ikizleri

OBS önce MKV'ye kaydedip sonra MP4'e remux eder. İkisi **aynı veridir** —
akış özetlerini karşılaştırdım, birebir aynı çıktı. Kalite farkı yoktur.

Arayüz bu çifti **tek satır** gösterir ve MP4'ü tercih eder; gizlenen
kutu `+mkv` rozetiyle belirtilir. Böylece aynı kaydı yanlışlıkla iki kez
analiz etmezsin.

Güvenlik valfi: boyutlar %5'ten fazla farklıysa bunlar ayrı kayıt sayılır
ve ikisi de listelenir.

Düzenleme ve yükleme için **MP4** kullan. MKV'nin tek avantajı, mikrofon
ve sistem sesini ayrı kanallar olarak kaydedersen ortaya çıkar.

### Videoların nerede?

Varsayılan olarak `autokes/` klasörünün **bir üstü** bağlanır. Yani
`~/Movies/autokes/` içindeysen videolar `~/Movies/` içinden okunur.

Depo başka bir yerdeyse (örneğin `~/repos/autokes/`) videoların klasörünü
`.env` dosyasında göster:

```
MEDYA=/tam/yol/videolar
```

Docker Compose `~` işaretini çözmez, tam yol yazmalısın.

### Arayüzde ne var

Ekran üç sütuna bölünür, böylece videoyu izlerken düzenleme yapabilirsin:

```
┌──────────┬───────────────────────────┬──────────────┐
│ Videolar │  Düzenleme (ortada)       │  Önizleme    │
│ (katlanır)│  1 Notlar                │  (sağda,     │
│          │  2 Manuel kesim           │   sabit)     │
│          │  3 Sonuç                  │  + Süre      │
│          │  4 Bölümler               │              │
└──────────┴───────────────────────────┴──────────────┘
```

- **Sol sütun — Videolar.** Soldaki ☰ düğmesiyle katlanır; kapalıyken
  ortadaki düzenleme alanı genişler. Tercih hatırlanır.
- **Orta sütun — düzenleme.** Notlar, manuel kesim, ayarlar.
- **Sağ sütun — önizleme.** Video burada **sabit durur**, sayfayı
  kaydırsan da kaybolmaz. Üstündeki sekmelerle **Orijinal / Kesilmiş /
  Notlu** arasında geçersin. Altında canlı süre dökümü vardır.
  "gizle" dersen kapanır ve orta sütun genişler.

Adımlar:

1. **Analizi başlat** — sessizlikleri bulur, keser, not önerir. İlerleme
   logu canlı akar.
2. **Not kartları** — her öneri için: o anda ne söylediğin, çapa, not
   metni, konum, süre. Yanında **gerçek video karesinin üzerinde canlı
   önizleme**, altında **satır sayacı** (`3/5 satır`).
3. **Onayla / Onayı kaldır** — onaysız not videoya girmez.
4. **Manuel kesim** — parçaları at, saniyeleri kaydır, ▶ dinle ile
   sağdaki oynatıcıda o anı dinle.
5. **Kaydet ve videoyu üret** — tek düğme, tek iş.
6. **Bölümler** — YouTube açıklamasına yapıştırılacak liste.

### Tek düğme, tek üretim

Önceden notları basmak ve kesimi uygulamak iki ayrı render'dı — aynı
video iki kez kodlanıyordu. Artık **tek düğme** var:
**Kaydet ve videoyu üret**. Bu düğme sırayla:

1. notları `<video>.notlar.yaml`'a yazar,
2. kesim listesini `.cuts.json`'a yazar,
3. gerekiyorsa videoyu keser,
4. onaylı notları basar.

**Gerekmiyorsa kesmez.** `render.py` her başarılı render sonunda
kesim+hız bileşiminin parmak izini (`render_imza`) `.cuts.json`'a yazar.
Sadece not metnini değiştirdiysen kesim adımı atlanır ve yalnızca notlar
yeniden basılır — uzun kayıtlarda bu dakikalar demektir. Arayüz bunu
"Kesim değişmemiş, atlandı" diye bildirir.

### Süre dökümü — ne kadar kısalttın?

Manuel kesim bölümünün altında ve sağ panelde canlı bir döküm var:

| | | |
|---|---:|---:|
| Orijinal | 36.0s | |
| Otomatik kesim | −5.9s | %17 |
| Senin kestiğin | −1.7s | %5 |
| **Kalan** | **28.3s** | %79 |
| Hızla (1.15x) | 24.6s | %68 |

Otomatik kesimin çıkardığı ile **senin elle çıkardığın ayrı gösterilir**.
Karşılaştırma **kaydedilmiş son kesime** göredir: videoyu ürettikten sonra
elle kestiklerin de "Otomatik kesim" satırına geçer.
Bir parçanın işaretini kaldırdığında ya da saniyesini kaydırdığında
"Senin kestiğin" satırı anında güncellenir — üretmeden önce videoyu ne
kadar kısalttığını görürsün. Atılan parçanın süresi satırda kırmızı ve
üstü çizili görünür.

### İş sayfa yenilemeye dayanır

Uzun bir render sırasında sekmeyi kapatıp açsan ya da sayfayı
yenilesen bile ilerlemeyi kaybetmezsin:

- Çalışan işin kimliği tarayıcı hafızasına (`localStorage`) yazılır.
- Sayfa açılışında arayüz o işi sunucuya sorar; hâlâ çalışıyorsa
  **canlı log ekranına geri döner**.
- Başka bir videoya geçsen bile üstte bir **band** durur: "⟳ uretim:
  video.mp4 — 2/2 notlar basılıyor · görmek için tıkla".
- İş bittikten sonra günlüğü sayfanın altında **"Son iş günlüğü"**
  başlığı altında katlanmış halde durur.
- En son baktığın video da hatırlanır, yenileyince aynı yerden devam
  edersin.

Tek sınır: sunucuyu (ya da konteyneri) yeniden başlatırsan işler bellekte
tutulduğu için kaybolur. Arayüz bunu fark edip "İş kaydı bulunamadı"
der ve projeye geri döner.

### GUI ve terminal aynı dosyaları kullanır

Arayüz `<video>.notlar.yaml` dosyasına yazar — komut satırının kullandığı
formatın aynısı. Tarayıcıda onayladığın notu terminalden basabilirsin,
ya da tersi. İkisi birbirinin yerine geçer.

### Komutlar

```bash
docker compose up -d        # başlat
docker compose logs -f      # logları izle
docker compose down         # durdur
docker compose up -d --build  # kodu değiştirdiysen yeniden kur
```

### İşlem hızı: Docker mı, yerel mi?

(Bu bölüm videonun oynatma hızını değil, programın ne kadar sürede
çalıştığını anlatır — oynatma hızı için yukarıdaki "Videoyu
hızlandırma" bölümüne bak.)

Ölçtüm. 60 saniyelik gerçek kayıt üzerinde, bu makinede (M-serisi, 10 çekirdek):

| iş | host CPU | host Metal (MPS) | Docker |
|---|---|---|---|
| Whisper (konuşma tanıma) | ~11,4 sn | **~5,5 sn** | ~10,3 sn |
| ffmpeg kodlama | 9,9 sn | — | 11,5 sn |

Çıkan sonuç:

- **Docker'ın Whisper'da cezası yok** — host CPU ile aynı hızda.
- **ffmpeg Docker'da %16 yavaş** — sanal makine yükünden, önemsiz.
- **Asıl kazanç Metal GPU'da: 2 kat.** Metal (MPS) Linux konteynerine
  geçmez, sadece macOS'ta doğrudan çalışırken kullanılabilir.

29 dakikalık bir kayıtta toplam fark kabaca 17 dakika yerine 13 dakika.

Bu yüzden iki çalıştırma modu var, **ikisi de aynı arayüz ve aynı dosyalar**:

```bash
./arayuz.sh                      # yerel — Metal GPU, hızlı
docker compose up -d --build     # Docker — taşınabilir, kurulum yok
```

İstediğin zaman birinden diğerine geçebilirsin; aynı `.cuts.json` ve
`.notlar.yaml` dosyalarını kullanırlar.

`analyze.py --device auto` (varsayılan) Apple Silicon'da Metal'i seçer,
Docker/Linux'ta CPU'ya düşer. Metal açılmazsa bunu yazıp CPU'ya döner.
Metal desteği ctranslate2'de deneysel olarak işaretli; sorun görürsen
`--device cpu` ile kapatabilirsin.

### VideoToolbox neden kullanılmıyor

macOS'un donanım kodlayıcısını (`h264_videotoolbox`) de ölçtüm: hız
aynı (9,7 sn), ama aynı kalite ayarında **5 kat büyük dosya** üretti
(60 MB / 12 MB). Konuşma videosu için kötü takas, o yüzden her iki
modda da `libx264` kullanılıyor.

### Docker dosyaları

| dosya | iş |
|---|---|
| `Dockerfile` | imaj: python 3.14-slim + ffmpeg + DejaVu fontu + paketler |
| `docker-compose.yml` | port, klasör bağlama, model önbelleği |
| `.env.ornek` | kendi medya klasörün için şablon |
| `web/app.py` | API — aynı scriptleri arka planda çalıştırır |
| `web/static/index.html` | arayüz (tek sayfa, çerçeve yok) |
| `arayuz.sh` | aynı arayüzü Docker'sız, yerel çalıştırır |


---

## Faydalı ayarlar

```bash
# Transkript kalitesi (Türkçe için medium belirgin daha iyi, ~2x yavaş)
.venv/bin/python analyze.py video.mp4 --model medium

# İşlemci seçimi: auto (varsayılan) | cpu | mps
.venv/bin/python analyze.py video.mp4 --device cpu

# Kesimler çok sert geldiyse kenarlara pay bırak
.venv/bin/python analyze.py video.mp4 --pad 0.12

# Her kesimden sonra nefes payı bırak
.venv/bin/python analyze.py video.mp4 --max-gap 0.15

# Sessizlik eşiğini elle ver (otomatik yanlış bulduysa)
.venv/bin/python analyze.py video.mp4 --thresh -45

# Ses hedefi (YouTube için -14, genel için -16)
.venv/bin/python render.py video.cuts.json --target-lufs -14

# Videoyu %15 hızlandır (notlar kendiliğinden uyar)
.venv/bin/python render.py video.cuts.json --hiz 1.15

# Daha çok / daha az öneri
.venv/bin/python oner.py video.cuts.json -n 10 --min-puan 1

# Render etmeden sadece yerleşimi gör
.venv/bin/python notes.py video.cuts.json video.notlar.yaml --dry-run

# Kart görünümü
.venv/bin/python notes.py video.cuts.json video.notlar.yaml \
    --accent "#FF8A65" --size 38 --opacity 0.9 --maxw 520

# Kartta en fazla kaç satır olsun (varsayılan 5)
.venv/bin/python notes.py video.cuts.json video.notlar.yaml --satir 3

# Daha çok bölüm önerisi, daha sık bölüm
.venv/bin/python bolum.py video.cuts.json --oner -n 14 --en-az-ara 25

# Bölüm listesini başlıksız bas (sadece zaman + ad)
.venv/bin/python bolum.py video.cuts.json --baslik ""

# Notları kesilmemiş orijinal videoya bas
.venv/bin/python notes.py video.cuts.json video.notlar.yaml \
    -i orijinal.mp4 --raw-timeline
```

---

## Bilinen sınırlar

- **Kelime zaman damgaları kaba.** Notlar cümle başına oturur, kelime
  hassasiyetinde değil. Pratikte sorun değil çünkü not zaten birkaç saniye
  ekranda kalıyor.
- **Dolgu kelimeleri de kesilir.** Transkriptte tek başına "yani", "şey",
  "hani", "işte", "falan", "filan", "ha" gibi kelimeler görürse
  `analyze.py` onları da atar. İstemiyorsan `FILLER_TOKENS` listesinden çıkar.
- **Dolgu sesi ("ııı", "eee") tespiti zayıf.** Kelime içermeyen ses adası
  arayarak bulmaya çalışır ama Whisper bu sesleri bazen bir kelimeye
  yapıştırır. Test videosunda hiç bulamadı.
- **Kadraj çakışması kontrol edilmiyor.** Ekranda zaten bir slayt varsa
  notu nereye koyacağını program bilmez. `--dry-run` ile yerleşimi gör,
  `pos` ile ayarla.
- **Transkript hataları çapayı bozar.** Whisper bir kelimeyi yanlış
  anladıysa o kelimeyi çapa yapma. `analyze.py` düşük güvenli kelimeleri
  uyarı olarak listeler.

---

## Katkı

`main` dalına doğrudan push ve force push kapalıdır. Değişiklik için dal aç,
pull request gönder:

```bash
git switch -c degisiklik-adi
git push -u origin degisiklik-adi
```

Her PR'da CI uygulamayı kurup kısa bir videoyla dener
([ayrıntı](.github/workflows/README.md)). Kırmızı PR'ı merge etme.
