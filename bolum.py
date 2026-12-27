#!/usr/bin/env python3
"""ADIM 6 — YouTube bolum listesi (chapters) uretir.

Ne yapar
--------
1. .cuts.json icindeki kelimeleri, kesim listesini ve hizi okur.
2. --oner ile: konu gecisi olabilecek anlari bulur ve taslak yazar.
   Konu gecisi ipucu = kesilen uzun sessizlikler. Insan konu
   degistirirken durur; o duraklar orijinal kayitta durur.
3. Taslagi duzenleyip basliklari sen yazarsin (notlar gibi).
4. Taslak olmadan calistirinca: onaylanmis bolumleri okur ve
   FINAL videonun zaman cizgisinde bolum listesini basar.

Zamanlar neden kendiliginden dogru: bolum de notlar gibi ZAMANA degil
SOZE baglanir. Kesimi degistirsen de hizi degistirsen de program sozu
transkriptte bulup yeni zamani hesaplar.

Cikti: ekrana yapistirilabilir bolum listesi (ve --yaz ile .bolumler.txt)
"""
import argparse, json, re, sys
from pathlib import Path

# notes.py'deki capa bulma ve zaman tasima islerini tekrar yazmiyoruz.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes import capa_sozu, find_anchor, remap, taslagi_yedekle, video_bul

# YouTube kurallari (2026): ilk bolum 00:00 olmali, en az 3 bolum
# gerekir ve her bolum en az 10 saniye surmeli. Bunlari kontrol ediyoruz.
YT_MIN_BOLUM = 3
YT_MIN_SURE  = 10.0


def zaman_yaz(sn):
    """Saniyeyi YouTube'un bekledigi bicime cevirir: 04:21 ya da 1:02:03."""
    sn = max(0, int(round(sn)))
    s, d, sa = sn % 60, (sn // 60) % 60, sn // 3600
    return f"{sa}:{d:02d}:{s:02d}" if sa else f"{d:02d}:{s:02d}"


def final_zaman(t0, keeps, hiz):
    """Orijinal andaki t0'i, kesilmis+hizlandirilmis videodaki ana tasir."""
    return remap(t0, keeps) / (hiz or 1.0)


def adaylar(d, en_az_ara, kac):
    """Konu gecisi adaylarini bulur.

    Kesilen bosluklar ne kadar uzunsa konu gecisi olma ihtimali o kadar
    yuksek. Adaylari bosluga gore siralar, ama birbirine cok yakin
    olanlari eler: 20 saniyelik bolum ise yaramaz.
    """
    keeps, words = d["keeps"], d["words"]
    hiz = float(d.get("hiz", 1.0)) or 1.0

    ham = []
    for i in range(len(keeps) - 1):
        bosluk = keeps[i + 1][0] - keeps[i][1]
        bas = keeps[i + 1][0]
        ham.append((bosluk, bas))
    ham.sort(reverse=True)

    secilen = [0.0]                      # videonun basi her zaman bolumdur
    bilgi = {0.0: 0.0}
    for bosluk, bas in ham:
        f = final_zaman(bas, keeps, hiz)
        if any(abs(f - final_zaman(s, keeps, hiz)) < en_az_ara for s in secilen):
            continue
        secilen.append(bas); bilgi[bas] = bosluk
        if len(secilen) >= kac: break
    secilen.sort()

    out = []
    for t in secilen:
        ilk = next((i for i, w in enumerate(words) if w["t0"] >= t - 0.01), len(words))
        sonraki = words[ilk:ilk + 9]
        soz = " ".join(w["w"] for w in sonraki)
        capa = capa_sozu(words, ilk, 4) or " ".join(w["w"] for w in sonraki[:4])
        out.append({"t": t, "final": final_zaman(t, keeps, hiz),
                    "bosluk": bilgi[t], "capa": capa, "soz": soz})
    return out


def taslak_yaz(d, yol, en_az_ara, kac):
    ad = adaylar(d, en_az_ara, kac)
    satir = ["# Bolum taslagi. Basliklari SEN yaz, sonra kaydet.",
             "#",
             "# at:     transkriptten bir soz (zaman degil). Bos birakirsan video basi.",
             "# baslik: YouTube'da gorunecek bolum adi.",
             "#",
             "# Zamanlar otomatik hesaplanir; kesimi/hizi degistirsen de dogru kalir.",
             ""]
    for i, a in enumerate(ad):
        satir.append(f"# {zaman_yaz(a['final'])} (final) · burada diyorsun ki:")
        satir.append(f"#   \"{a['soz']}\"")
        if i and a["bosluk"]:
            satir.append(f"#   (oncesinde {a['bosluk']:.1f}s duraklama vardi)")
        capa = "" if i == 0 else a["capa"]
        satir.append(f"- at: {json.dumps(capa, ensure_ascii=False)}")
        satir.append(f'  baslik: "{"Giriş" if i == 0 else ""}"')
        satir.append("")
    yedek = taslagi_yedekle(yol, "baslik")
    if yedek: print(f"  ! doldurdugun eski taslak saklandi -> {yedek.name}")
    Path(yol).write_text("\n".join(satir))
    print(f"{len(ad)} bolum onerisi -> {yol}")
    for a in ad:
        print(f"  {zaman_yaz(a['final']):>8}  \"{a['soz'][:62]}\"")
    print("\nSIRA SENDE: dosyayi ac, her bolume baslik yaz, sonra:")
    print(f"  python3 bolum.py <cuts.json>")


def liste_uret(d, notlar, baslik_satiri):
    """Onaylanmis bolumleri final zaman cizgisine tasiyip listeyi kurar."""
    keeps, words = d["keeps"], d["words"]
    hiz = float(d.get("hiz", 1.0)) or 1.0
    son = float(d.get("duration_final") or (d["duration_after"] / hiz))

    satirlar, uyari = [], []
    for i, b in enumerate(notlar):
        ad = str(b.get("baslik", "")).strip()
        if not ad:
            uyari.append(f"  ! {i+1}. bolumun basligi bos, atlandi"); continue
        if i == 0 and not str(b.get("at", "")).strip():
            t = 0.0
        elif "t" in b:
            t = final_zaman(float(b["t"]), keeps, hiz)
        else:
            m = find_anchor(words, str(b.get("at", "")))
            if not m:
                uyari.append(f"  ! '{b.get('at')}' transkriptte bulunamadi, "
                             f"'{ad}' atlandi"); continue
            t = final_zaman(words[m[0]]["t0"], keeps, hiz)
        satirlar.append([t, ad])

    satirlar.sort(key=lambda x: x[0])
    if satirlar: satirlar[0][0] = 0.0      # YouTube: ilk bolum 00:00 olmali

    # cok kisa bolumleri birlestir (YouTube 10 saniyeden kisasini saymaz)
    temiz = []
    for t, ad in satirlar:
        if temiz and t - temiz[-1][0] < YT_MIN_SURE:
            uyari.append(f"  ! '{ad}' bir oncekinden {t - temiz[-1][0]:.1f}s sonra "
                         f"geliyor; YouTube {YT_MIN_SURE:.0f}s'den kisa bolumu "
                         f"saymaz, atlandi")
            continue
        temiz.append([t, ad])

    if temiz and son - temiz[-1][0] < YT_MIN_SURE:
        uyari.append(f"  ! son bolum videonun bitimine {son - temiz[-1][0]:.1f}s kala "
                     f"basliyor, cok kisa")
    if len(temiz) < YT_MIN_BOLUM:
        uyari.append(f"  ! YouTube bolumleri gostermek icin en az {YT_MIN_BOLUM} "
                     f"bolum ister (su an {len(temiz)})")

    govde = [baslik_satiri] if baslik_satiri else []
    govde += [f"{zaman_yaz(t)} {ad}" for t, ad in temiz]
    return "\n".join(govde), uyari, len(temiz)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cuts")
    p.add_argument("-b", "--bolumler", default=None, help="bolumler.yaml yolu")
    p.add_argument("--oner", action="store_true", help="taslak uret")
    p.add_argument("-n", "--sayi", type=int, default=9, help="kac bolum onerilsin")
    p.add_argument("--en-az-ara", type=float, default=45.0,
                   help="iki bolum arasi en az kac saniye (final videoda)")
    p.add_argument("--baslik", default="⏱️ Bölümler",
                   help="listenin ustune yazilacak satir ('' ile kapat)")
    p.add_argument("--yaz", action="store_true", help="<video>.bolumler.txt olarak da kaydet")
    a = p.parse_args()

    d = json.loads(Path(a.cuts).read_text())
    src = video_bul(a.cuts, d["source"])
    taslak = Path(a.bolumler) if a.bolumler else src.with_name(src.stem + ".bolumler.yaml")

    if a.oner:
        hedef = taslak if a.bolumler else src.with_name(src.stem + ".bolumler.taslak.yaml")
        return taslak_yaz(d, hedef, a.en_az_ara, a.sayi)

    if not taslak.exists():
        sys.exit(f"bolum dosyasi yok: {taslak}\n"
                 f"once oneri uret:  python3 bolum.py {a.cuts} --oner")

    import yaml
    bolumler = yaml.safe_load(taslak.read_text()) or []
    if not bolumler: sys.exit("bolum dosyasi bos")

    metin, uyari, kac = liste_uret(d, bolumler, a.baslik)
    print(metin)
    if uyari:
        print("\n".join(uyari), file=sys.stderr)
    if a.yaz:
        out = src.with_name(src.stem + ".bolumler.txt")
        out.write_text(metin + "\n")
        print(f"\n-> {out}", file=sys.stderr)


if __name__ == "__main__": main()
