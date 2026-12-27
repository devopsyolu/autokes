#!/usr/bin/env python3
"""ADIM 2 — Kesim listesini uygular, hizi ayarlar ve sesi duzeltir.

Ne yapar
--------
1. .cuts.json icindeki 'keeps' (korunacak araliklar) listesini okur.
2. Her araligi ffmpeg ile ayri ayri kesip (trim) arka arkaya ekler (concat).
3. Istenirse videoyu hizlandirir (--hiz 1.15 gibi). Goruntu setpts ile,
   ses atempo ile hizlanir; ses tizlesmez, sadece tempo artar.
4. Sesi loudnorm ile hedef seviyeye ceker (varsayilan -16 LUFS).
   Konusma kayitlari genelde cok kisik olur; bu adim onu duzeltir.
5. Sonucu <video>.kesik.mp4 olarak yazar.
6. Kullanilan hizi cuts.json'a geri yazar; boylece notes.py notlari
   dogru ana koyar (hizlandirilmis videoda her sey daha erken olur).

Cikti: <video>.kesik.mp4
"""
import argparse, hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path

HIZ_MIN, HIZ_MAX = 0.5, 3.0

def imza(keeps, hiz):
    """Bu kesim+hiz bilesimini tanimlayan kisa bir parmak izi.

    Render bitince cuts.json'a yazilir. Web arayuzu videoyu uretirken
    bunu karsilastirir: kesim ve hiz degismediyse videoyu bastan
    kesmeye gerek yok, sadece notlar yeniden basilir. Uzun kayitlarda
    bu dakikalar kazandirir.
    """
    ham = json.dumps([[round(float(a),3), round(float(b),3)] for a,b in keeps]
                     + [round(float(hiz),4)], sort_keys=True)
    return hashlib.sha1(ham.encode()).hexdigest()[:16]

def video_bul(cuts_yolu, kayitli):
    """Videoyu bulur.

    cuts.json icinde videonun mutlak yolu yazilidir, ama o yol baska bir
    makinede (ya da Docker konteynerinde) gecerli olmayabilir. Once
    cuts.json'un yaninda ayni isimli dosyaya bakariz, bulamazsak kayitli
    yolu deneriz. Boylece klasoru tasisan da, Docker'a girsen de calisir.
    """
    yan = Path(cuts_yolu).parent / Path(kayitli).name
    if yan.exists(): return yan
    k = Path(kayitli)
    if k.exists(): return k
    raise SystemExit(f"video bulunamadi: ne {yan} ne {k}")

def kaynak_fps(src):
    """Videonun kare hizini okur (ornek: '30/1' -> 30.0).

    Hizlandirmada buna ihtiyac var: setpts kareleri sikistirinca cikti
    fps'i yukselir (30 -> 34.5 gibi). fps filtresiyle tekrar sabitleriz,
    yoksa bazi oynaticilar ve YouTube tuhaf davranir.
    """
    r = subprocess.run(["ffprobe","-v","error","-select_streams","v:0",
        "-show_entries","stream=r_frame_rate","-of","csv=p=0",str(src)],
        capture_output=True,text=True)
    try:
        pay,bol = r.stdout.strip().split("/")
        return round(float(pay)/float(bol), 3)
    except Exception:
        return 30.0

def filtre_argumani(chain, dosya):
    """Filtreyi dosyadan okutan ffmpeg argumanlari.

    Linux tek bir argumani 128 KB ile sinirlar; bir saatlik kayitta yuzlerce
    parca bunu asar. Dosyadan okuma secenegi ffmpeg 7'de degisti.
    """
    Path(dosya).write_text(chain)
    r=subprocess.run(["ffmpeg","-hide_banner","-h","full"],capture_output=True,text=True)
    eski = "-filter_complex_script" in r.stdout
    return ["-filter_complex_script" if eski else "-/filter_complex", str(dosya)]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("cuts"); p.add_argument("-o","--out",default=None)
    p.add_argument("--target-lufs",type=float,default=-16.0)
    p.add_argument("--no-loudnorm",action="store_true")
    p.add_argument("--hiz",type=float,default=1.0,
                   help=f"Oynatma hizi ({HIZ_MIN}-{HIZ_MAX}). 1.15 = %%15 hizli")
    p.add_argument("--xfade",type=float,default=0.0,help="Kesimlerde ses capraz gecisi (sn)")
    p.add_argument("--crf",type=int,default=18)
    a=p.parse_args()

    if not (HIZ_MIN <= a.hiz <= HIZ_MAX):
        sys.exit(f"--hiz {HIZ_MIN} ile {HIZ_MAX} arasinda olmali (verilen: {a.hiz})")

    d=json.loads(Path(a.cuts).read_text())
    src=video_bul(a.cuts, d["source"]); keeps=d["keeps"]
    out=Path(a.out) if a.out else src.with_name(src.stem+".kesik.mp4")
    if not keeps: sys.exit("kesim listesi bos")

    # her keep araligi icin trim+setpts / atrim+asetpts, sonra concat
    vf=[];af=[]
    for i,(s,e) in enumerate(keeps):
        vf.append(f"[0:v]trim=start={s}:end={e},setpts=PTS-STARTPTS[v{i}]")
        af.append(f"[0:a]atrim=start={s}:end={e},asetpts=PTS-STARTPTS[a{i}]")
    n=len(keeps)
    streams="".join(f"[v{i}][a{i}]" for i in range(n))
    chain=";".join(vf+af)+f";{streams}concat=n={n}:v=1:a=1[vo][ao]"
    vlast="[vo]"; alast="[ao]"

    # --- hizlandirma ---
    # setpts=PTS/1.15 kareleri birbirine yaklastirir (goruntu hizlanir),
    # atempo=1.15 sesi ayni oranda hizlandirir ama perdeyi bozmaz.
    if a.hiz != 1.0:
        fps=kaynak_fps(src)
        chain+=f";[vo]setpts=PTS/{a.hiz},fps={fps}[vh]"; vlast="[vh]"
        chain+=f";[ao]atempo={a.hiz}[ah]";               alast="[ah]"

    if not a.no_loudnorm:
        # loudnorm en sona: hizlandirilmis sesin gercek seviyesini olcsun.
        # Ciktisi 192 kHz'dir; aresample videonun olagan 48 kHz'ine dondurur.
        chain+=f";{alast}loudnorm=I={a.target_lufs}:TP=-1.5:LRA=11,aresample=48000[aon]"; alast="[aon]"

    # Render yarida kalirsa bozuk .kesik.mp4 'guncel' sanilmasin.
    if d.pop("render_imza",None):
        Path(a.cuts).write_text(json.dumps(d,ensure_ascii=False,indent=1))

    fd,filtre=tempfile.mkstemp(suffix=".txt"); os.close(fd)
    cmd=["ffmpeg","-y","-hide_banner","-i",str(src),*filtre_argumani(chain,filtre),
         "-map",vlast,"-map",alast,"-c:v","libx264","-crf",str(a.crf),
         "-preset","medium","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k",
         "-movflags","+faststart",str(out)]
    hiz_not = f", hiz x{a.hiz:g}" if a.hiz != 1.0 else ""
    print(f"{n} parca birlestiriliyor{hiz_not} -> {out.name}",file=sys.stderr)
    r=subprocess.run(cmd,capture_output=True,text=True)
    os.unlink(filtre)
    if r.returncode!=0:
        print(r.stderr[-3000:],file=sys.stderr); sys.exit(r.returncode)

    # Hizi cuts.json'a geri yaz: notes.py ve web onizlemesi bunu okuyup
    # not zamanlarini hiza boler. Yoksa notlar gec cikar.
    son = d["duration_after"]/a.hiz
    d["hiz"]=a.hiz; d["duration_final"]=round(son,3)
    d["render_imza"]=imza(keeps, a.hiz)
    Path(a.cuts).write_text(json.dumps(d,ensure_ascii=False,indent=1))

    print(f"  {d['duration']:.1f}s -> {d['duration_after']:.1f}s" +
          (f" -> {son:.1f}s (x{a.hiz:g})" if a.hiz!=1.0 else ""))
    print(f"  -> {out}")

if __name__=="__main__": main()
