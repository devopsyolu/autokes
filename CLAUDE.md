# CLAUDE.md

Bu depoda çalışan AI asistanları için kurallar.

## Proje

autokes, Türkçe konuşma videolarını yarı otomatik kurgular: sessizlikleri
keser, sesi düzeltir, onaylanan notları videoya basar, YouTube bölüm listesi
üretir. Komut satırından ve web arayüzünden (FastAPI + tek sayfa HTML) çalışır;
ikisi de aynı scriptleri ve dosyaları kullanır.

```mermaid
flowchart LR
    V[video.mp4] --> A[analyze.py]
    A --> C[(.cuts.json)]
    C --> R[render.py] --> K[.kesik.mp4]
    C --> O[oner.py] --> T[taslak notlar]
    T --> ON[onayla.py ya da web arayüzü] --> N[notes.py]
    C --> N
    K --> N --> S[.notlu.mp4]
    C --> B[bolum.py] --> L[bölüm listesi]
```

- Python 3.12+, faster-whisper, Pillow, ffmpeg.
- Uygulamayı çalıştırmanın **asıl yöntemi** `docker compose up -d --build`. Belgelerde
  ve örneklerde önce bunu kullan; scriptler için `docker compose exec autokes python ...`.
- `./arayuz.sh` yalnızca isteğe bağlı yerel moddur (Mac'te Metal GPU).
- Notlar ve bölümler zamana değil **söze** bağlanır; bu tasarımı bozma.
- Kod, yorum ve belgeler Türkçedir. Kod yorumlarında ASCII harf kullanılır (`degisti`).

## Sürümler

- Framework, container imajı, plugin ve GitHub Action eklerken ya da
  güncellerken her zaman **en güncel kararlı sürümü** kullan.
- Sürümü hafızandan yazma; PyPI, Docker Hub veya resmi sürüm sayfasından bak.
- Bir bağımlılık en güncel sürümü henüz desteklemiyorsa desteklenen en yenisini
  kullan ve nedenini kullanıcıya söyle.
- Güncellemeden sonra imajı derle, uygulamanın açıldığını gör.
- Yeni bir paket ekosistemi eklersen `.github/dependabot.yml`'a da ekle.

## README kuralları

- Yeni klasör oluşturduğunda içine **mutlaka `README.md`** koy (üretilen ve
  git'in yok saydığı klasörler hariç).
- README **en fazla 1-2 dakikada** okunmalı (yaklaşık 200-400 kelime): kısa özet.
- Sade yaz, sadece güncel bilgi koy. Eski davranışı ve değişiklik geçmişini anlatma.
- Akışı veya yapıyı **her zaman Mermaid diyagramıyla** görselleştir.
- Ayrıntıyı ana README'ye ekleme; `docs/` altındaki ilgili sayfaya yaz.
- En az bir çalışan örnek ver: komut ve beklenen sonuç.

Şablon:

````markdown
# Klasör adı

Ne işe yarar, 1-2 cümle.

```mermaid
flowchart LR
    Girdi --> Islem --> Cikti
```

## Örnek

`./komut.sh video.mp4` → `video.kesik.mp4` üretir.

## Dosyalar

| dosya | iş |
|---|---|
````

## Commit ve PR adları

[Conventional Commits](https://www.conventionalcommits.org) kullan. Commit
başlığı **ve** PR başlığı aynı biçimdedir: `tip(kapsam): açıklama`

| tip | ne zaman |
|---|---|
| `feat` | yeni özellik |
| `fix` | hata düzeltme |
| `docs` | yalnızca belge veya yorum |
| `refactor` | davranışı değiştirmeyen kod düzenlemesi |
| `perf` | hızlandırma |
| `test` | yalnızca test |
| `build` | bağımlılık, Dockerfile, compose |
| `ci` | GitHub Actions |
| `chore` | hiçbirine uymayan bakım işi |

- Tip İngilizce, açıklama Türkçe; küçük harfle başlar, sonunda nokta olmaz.
- Başlık en fazla 72 karakter. Neden gerektiğini gövdede anlat.
- Kapsam isteğe bağlıdır: `web`, `analiz`, `notlar`, `bolum`, `docker`, `deps`.
- Eski kullanımı bozan değişiklikte tipten sonra `!` koy ve gövdeye
  `BREAKING CHANGE: ...` satırı ekle.
- Bir commit ve bir PR tek iş yapar. Dal adı da tiple başlar: `fix/capa-bulma`

Örnek: `fix(notlar): tekrar eden sözde çapayı doğru yere bağla`

## Commit öncesi (zorunlu)

Commit oluşturmadan önce her seferinde:

1. Değişiklikten etkilenen README'leri, yorumları ve docstring'leri bul.
2. İçlerindeki her komut, dosya yolu, varsayılan değer ve iddiayı **kodla
   karşılaştır**; mümkünse çalıştırarak doğrula.
3. Yanlış veya eskimiş olanı **aynı commit'te** düzelt.
4. Doğrulayamadığını doğru varsayma, kullanıcıya bildir.
5. `.env`, video, transkript veya kişisel bilgi eklenmediğini kontrol et.

`main`e doğrudan push kapalıdır: dal aç, imzalı commit at, PR gönder.
