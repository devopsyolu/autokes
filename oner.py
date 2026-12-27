#!/usr/bin/env python3
"""ADIM 3 — Videoda not yazmaya deger anlari bulur ve taslak olarak onerir.

Ne yapar
--------
1. analyze.py'nin cikardigi transkripti cumlelere boler.
2. Her cumleyi puanlar: icinde sayi/tarih var mi, teknik terim var mi,
   kisisel gorus bildiriyor mu, uzun bir duraksamadan sonra mi geliyor.
3. En yuksek puanlilari 'notlar.taslak.yaml' dosyasina yazar.

Onemli: bu script notun METNINI yazmaz, sadece NEREYE not dusulmesi
gerektigini soyler. Metni sen yazarsin (ya da Claude'a yazdirirsin).
Hicbir not sen onaylamadan ekrana cikmaz -> bkz. onayla.py
"""
import argparse, json, re, unicodedata
from pathlib import Path

from notes import capa_sozu, taslagi_yedekle

# Kisisel gorus bildiren kaliplar
GORUS = ["bence","bana göre","düşünüyorum","inanıyorum","hissiyat","görüş",
         "kanaatim","tahminim","beklentim","gözlemim","naçizane","şahsen",
         "tecrübeme göre","iddia","savunuyorum","katılmıyorum"]
# Sik gecen teknik terimler (listeye kendi alanindan ekleyebilirsin)
TERIM = ["devops","kubernetes","docker","aws","azure","gcp","terraform","ci/cd",
         "pipeline","agent","agentic","llm","yapay zeka","cloud","sre","git","github","gitlab",
         "ansible","jenkins","prometheus","linux","api","mikroservis"]

def norm(s):
    s=unicodedata.normalize("NFKC",s).replace("İ","i").lower()
    return s.replace("ı","i").replace("’","'")

def terim_var(terim, metin):
    """Terim kelime basinda geciyor mu? (metin norm() ile cevrilmis olmali)

    Uc harfe kadar olanlar tam kelime olmali: yoksa 'yapi' icinde 'api',
    'gitmek' icinde 'git' bulunur. Uzunlar ek alabilir ('dockerda').
    """
    son = r"\b" if len(terim)<=3 else ""
    return re.search(r"\b"+re.escape(norm(terim))+son, metin) is not None

def cumlelere_bol(words):
    """Kelime listesini noktalama isaretlerinden cumlelere boler."""
    cumleler=[]; bas=0
    for i,w in enumerate(words):
        if re.search(r"[.!?]$", w["w"]) or i==len(words)-1:
            parca=words[bas:i+1]
            if parca:
                cumleler.append({"t0":parca[0]["t0"],"t1":parca[-1]["t1"],
                                 "metin":" ".join(x["w"] for x in parca),
                                 "kelimeler":parca,"bas":bas})
            bas=i+1
    return cumleler

def puanla(c, onceki_bosluk, dusuk_guvenli):
    """Cumleye not dusmeye deger mi diye puan verir. Yuksek = daha degerli."""
    m=norm(c["metin"]); puan=0; nedenler=[]
    if re.search(r"\b(19|20)\d{2}\b", c["metin"]):
        puan+=3; nedenler.append("tarih/yil")
    elif re.search(r"\b\d+([.,]\d+)?\s*(%|kat|yil|ay|gun|saat|kez|bin|milyon)?\b", c["metin"]):
        puan+=2; nedenler.append("sayi")
    bulunan=[t for t in TERIM if terim_var(t,m)]
    if bulunan: puan+=2; nedenler.append("terim: "+", ".join(bulunan[:3]))
    if any(norm(g) in m for g in GORUS): puan+=3; nedenler.append("kisisel gorus")
    if onceki_bosluk>=0.60: puan+=2; nedenler.append(f"konu gecisi ({onceki_bosluk:.1f}s duraksama)")
    dg=[w["w"] for w in c["kelimeler"] if w["t0"] in dusuk_guvenli]
    if dg: puan+=1; nedenler.append("belirsiz terim: "+", ".join(dg[:2]))
    if len(c["kelimeler"])<4: puan-=2       # cok kisa cumle
    if len(c["kelimeler"])>30: puan-=1      # cok uzun, capa zor tutar
    return puan, nedenler

def main():
    p=argparse.ArgumentParser()
    p.add_argument("cuts", help="analyze.py'nin urettigi .cuts.json")
    p.add_argument("-o","--out", default=None,
                   help="varsayilan: <video>.notlar.taslak.yaml (videonun yaninda)")
    p.add_argument("-n","--sayi", type=int, default=6, help="kac oneri cikarsin")
    p.add_argument("--min-puan", type=int, default=2)
    p.add_argument("--pos", default="sagalt", help="varsayilan kart konumu")
    p.add_argument("--dur", type=float, default=4.0)
    a=p.parse_args()

    d=json.loads(Path(a.cuts).read_text())
    words=d["words"]; adalar=d.get("islands",[])
    dusuk={w["t0"] for w in d.get("low_confidence",[])}
    cumleler=cumlelere_bol(words)

    # her cumlenin oncesindeki duraksamayi bul (ada sinirlarindan)
    adaylar=[]
    for i,c in enumerate(cumleler):
        onceki = c["t0"]-cumleler[i-1]["t1"] if i>0 else 0.0
        for s,e in adalar:
            if abs(s-c["t0"])<0.35: onceki=max(onceki, s-max([x[1] for x in adalar if x[1]<=s]+[0.0]))
        puan,nedenler = puanla(c,onceki,dusuk)
        if puan>=a.min_puan:
            adaylar.append({"puan":puan,"nedenler":nedenler,"c":c})
    adaylar.sort(key=lambda x:(-x["puan"], x["c"]["t0"]))
    secilen=sorted(adaylar[:a.sayi], key=lambda x:x["c"]["t0"])

    satirlar=["# TASLAK NOTLAR — oner.py tarafindan uretildi",
              "#",
              "# Bu dosyadaki hicbir not, 'onay: evet' olmadan ekrana cikmaz.",
              "# Once 'text:' alanlarini doldur, sonra: python onayla.py notlar.taslak.yaml",
              "#",
              "# at:  transkriptten capa sozu (zaman degil) — video yeniden kesilince kaymaz",
              "# pos: sagust | sagalt | solust | solalt | altorta | ustorta",
              ""]
    for i,x in enumerate(secilen,1):
        c=x["c"]; kelimeler=c["kelimeler"]
        capa=(capa_sozu(words,c["bas"],4)
              or " ".join(w["w"] for w in kelimeler[:4]).rstrip(".,!?"))
        satirlar += [
            f"# --- oneri {i} | {c['t0']:.1f}s | puan {x['puan']} | "
            f"{'; '.join(x['nedenler'])}",
            f"#     soyledigin: \"{c['metin'][:110]}\"",
            f"- onay: hayir",
            f"  at: {json.dumps(capa,ensure_ascii=False)}",
            f"  text: \"\"          # <-- BURAYI DOLDUR",
            f"  pos: {a.pos}",
            f"  dur: {a.dur}",
            ""]

    cutsp=Path(a.cuts)
    stem=cutsp.name[:-len(".cuts.json")] if cutsp.name.endswith(".cuts.json") else cutsp.stem
    out=Path(a.out) if a.out else cutsp.parent/f"{stem}.notlar.taslak.yaml"
    yedek=taslagi_yedekle(out,"text")
    if yedek: print(f"  ! doldurdugun eski taslak saklandi -> {yedek.name}")
    out.write_text("\n".join(satirlar))
    print(f"{len(cumleler)} cumle tarandi, {len(adaylar)} aday bulundu, "
          f"{len(secilen)} oneri yazildi.\n")
    for i,x in enumerate(secilen,1):
        print(f"  {i}. {x['c']['t0']:6.1f}s  puan {x['puan']}  ({'; '.join(x['nedenler'])})")
        print(f"       \"{x['c']['metin'][:90]}\"")
    print(f"\n  -> {out}")
    print("  Simdi 'text:' alanlarini doldur, sonra onayla.py calistir.")

if __name__=="__main__": main()
