#!/usr/bin/env python3
"""ADIM 4 — Taslak notlari tek tek sorar, onayladiklarini kaydeder.

Ne yapar
--------
Taslak dosyadaki her notu ekrana basar ve sana sorar:
    e = evet, ekrana ciksin      h = hayir, bu notu atla
    d = metni simdi duzenle      k = konumunu degistir
    q = cik (kalanlar onaysiz kalir)

Onayladiklarini 'onay: evet' yaparak 'notlar.yaml' dosyasina yazar.
notes.py SADECE 'onay: evet' olan notlari ekrana basar — yani
sen onaylamadan hicbir yazi videoya girmez.
"""
import argparse, sys
from pathlib import Path
import yaml

KONUMLAR=["sagust","sagalt","solust","solalt","altorta","ustorta"]

def sor(mesaj, gecerli):
    """Kullaniciya sorar, gecerli bir cevap gelene kadar tekrarlar."""
    while True:
        try: c=input(mesaj).strip().lower()
        except EOFError: return "q"
        if c in gecerli: return c
        print(f"    gecerli cevaplar: {', '.join(gecerli)}")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("taslak", help="oner.py'nin urettigi notlar.taslak.yaml")
    p.add_argument("-o","--out", default=None,
                   help="varsayilan: taslakla ayni yerde <video>.notlar.yaml")
    p.add_argument("--hepsini-onayla", action="store_true",
                   help="Sormadan hepsini onayla (dikkatli kullan)")
    a=p.parse_args()

    notlar=yaml.safe_load(Path(a.taslak).read_text()) or []
    if not notlar: sys.exit("taslak dosyasi bos")

    onayli=[]
    print(f"\n{len(notlar)} not onayina sunuluyor.\n"+"-"*64)
    for i,n in enumerate(notlar,1):
        metin=str(n.get("text","")).strip()
        capa=str(n.get("at","")).strip()
        pos=n.get("pos","sagalt")
        print(f"\n[{i}/{len(notlar)}]  capa: \"{capa}\"   konum: {pos}   sure: {n.get('dur',4)}s")
        if not metin:
            print("    ! metin bos — bu notu once doldurman lazim, atlaniyor")
            continue
        print(f"    metin: \"{metin}\"")
        if a.hepsini_onayla:
            onayli.append({**n,"onay":"evet"}); print("    -> otomatik onaylandi"); continue
        while True:
            c=sor("    [e]vet / [h]ayir / [d]uzenle / [k]onum / [q]cik > ",
                  ["e","h","d","k","q"])
            if c=="e": onayli.append({**n,"onay":"evet"}); print("    -> onaylandi"); break
            if c=="h": print("    -> atlandi"); break
            if c=="q":
                print("\ncikiliyor."); notlar=None; break
            if c=="d":
                try: yeni=input("    yeni metin: ").strip()
                except EOFError: break
                if yeni: metin=yeni; n={**n,"text":yeni}; print(f"    metin: \"{metin}\"")
            if c=="k":
                print(f"    konumlar: {', '.join(KONUMLAR)}")
                try: yeni=input("    yeni konum: ").strip().lower()
                except EOFError: break
                if yeni in KONUMLAR: pos=yeni; n={**n,"pos":yeni}; print(f"    konum: {pos}")
                else: print("    gecersiz konum")
        if notlar is None: break

    tp=Path(a.taslak)
    out=Path(a.out) if a.out else tp.with_name(tp.name.replace(".taslak",""))
    if not onayli:
        print("\nHic not onaylanmadi, dosya yazilmadi."); return 3   # onayla.sh bunu bekler
    baslik=("# ONAYLANMIS NOTLAR — onayla.py tarafindan yazildi\n"
            "# Bu dosyayi dogrudan da elle duzenleyebilirsin.\n\n")
    out.write_text(baslik+yaml.safe_dump(onayli,allow_unicode=True,sort_keys=False))
    print("\n"+"-"*64)
    print(f"{len(onayli)} not onaylandi -> {out}")
    print(f"Simdi: python notes.py <video.cuts.json> {out.name}")

if __name__=="__main__": sys.exit(main())
