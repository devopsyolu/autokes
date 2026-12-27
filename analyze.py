#!/usr/bin/env python3
"""ADIM 1 — Videoyu analiz eder, nerelerin kesilecegini bulur.

Ne yapar
--------
1. Videodan sesi ayirir (16 kHz mono wav).
2. Sesin enerji egrisini cikarir, konusma/sessizlik esigini kaydin KENDI
   dagilimindan hesaplar (Otsu). Sabit dB esigi kullanmaz, cunku her
   kaydin seviyesi farklidir.
3. Esigi gecen bolgeleri 'konusma adasi' olarak birlestirir.
   Adalar arasinda kalan bosluklar = kesilecek yerler.
4. Whisper ile konusmayi yaziya cevirir (kelime kelime).
5. Hepsini .cuts.json dosyasina yazar.

Neden Whisper'in zamanlarina guvenmiyoruz
-----------------------------------------
Whisper kelime zaman damgalarini bitisik uretir: bir kelimenin bitisi
bir sonrakinin baslangicidir, aradaki sessizlik kelimenin icine yutulur.
Olculen bir ornekte tek kelime 1.58 sn isaretlenmisti ama icinde 0.97 sn
sessizlik vardi. Bu yuzden NEREDE sessizlik oldugunu ses enerjisinden
buluyoruz; Whisper'i sadece NE soylendigi icin kullaniyoruz.

Cikti: <video>.cuts.json  (kesimler, korunacak araliklar, transkript)
"""
import argparse, json, subprocess, sys, wave
from pathlib import Path
import numpy as np

FILLER_TOKENS = {"ıı","ııı","ıhı","ee","eee","ee,","aa","aaa","ha","hı","mm","mmm","hmm",
                 "şey","yani","hani","işte","falan","filan"}

def extract_audio(video: Path, wav: Path):
    subprocess.run(["ffmpeg","-y","-v","error","-i",str(video),
                    "-ac","1","-ar","16000","-vn",str(wav)], check=True)

def rms_envelope(wav: Path, hop=0.01):
    with wave.open(str(wav),"rb") as w:
        sr = w.getframerate()
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)/32768.0
    n = max(1,int(sr*hop))
    frames = np.pad(pcm,(0,(-len(pcm))%n)).reshape(-1,n)
    db = 20*np.log10(np.sqrt((frames**2).mean(axis=1)+1e-12)+1e-12)
    return db, hop, len(pcm)/sr, pcm

def otsu_threshold(db, lo=-90.0, hi=-5.0, bins=170):
    """Konusma/sessizlik ayrimi icin iki-sinif esigi."""
    v = db[db>lo]
    if len(v)<10: return -45.0
    h,e = np.histogram(v,bins=bins,range=(lo,hi)); h=h.astype(float)
    if h.sum()==0: return -45.0
    h/=h.sum(); c=(e[:-1]+e[1:])/2
    w0=np.cumsum(h); w1=1-w0
    m0=np.cumsum(h*c)/np.maximum(w0,1e-9)
    m1=np.cumsum((h*c)[::-1])[::-1]/np.maximum(w1,1e-9)
    return float(c[np.nanargmax(w0*w1*(m0-m1)**2)])

def speech_islands(db, hop, thresh, merge_gap, min_island):
    loud = db>thresh
    isl=[]; s=None
    for i,v in enumerate(loud):
        if v and s is None: s=i
        elif not v and s is not None: isl.append([s*hop,i*hop]); s=None
    if s is not None: isl.append([s*hop,len(loud)*hop])
    m=[]
    for a,b in isl:
        if m and a-m[-1][1] < merge_gap: m[-1][1]=b
        else: m.append([a,b])
    return [x for x in m if x[1]-x[0] >= min_island]

def dolgu_bul(words, islands, max_dolgu):
    """Kesilecek dolgu seslerini ve sozsuz uzun sesleri ayirir.

    Kelime icermeyen kisa ses adasi "iii" gibi bir dolgudur, kesilir. Uzunu
    buyuk ihtimalle Whisper'in kacirdigi konusmadir: kesilmez, bildirilir.
    Doner: (dolgular, sozsuz_uzun_araliklar)
    """
    fillers=[]; sozsuz=[]
    for a0,b0 in islands:
        if any(min(b0,w["t1"])-max(a0,w["t0"])>0.03 for w in words): continue
        if b0-a0 > max_dolgu: sozsuz.append([round(a0,3),round(b0,3)])
        else: fillers.append({"t0":round(a0,3),"t1":round(b0,3),"why":"kelimesiz ses adasi"})
    for w in words:
        if w["w"].lower().strip(".,!?").replace("’","'") in FILLER_TOKENS:
            fillers.append({"t0":w["t0"],"t1":w["t1"],"why":f"dolgu kelimesi: {w['w']}"})
    return fillers, sozsuz

def kesimleri_kur(raw, dur, pad, max_gap, min_cut):
    """Ham kesim adaylarindan (kesimler, korunacak araliklar) uretir.

    Dolgu kelimesi ile sessizlik ust uste binebilir. Cakisan kisim bir kez
    sayilir; yoksa hem sure yanlis cikar hem kelimenin sonu videoda kalir.
    """
    cuts=[]; keeps=[]; cur=0.0
    for c in sorted(raw,key=lambda c:c["t0"]):
        c0,c1 = c["t0"],c["t1"]
        if c["kind"]=="silence":
            if c0>0: c0+=pad
            if c1<dur: c1-=pad
            c1-=max_gap
        if c1-c0 < min_cut or c1<=cur: continue
        c0=max(c0,cur)
        cuts.append({**c,"cut0":round(c0,3),"cut1":round(c1,3),"saved":round(c1-c0,3)})
        if c0>cur: keeps.append([round(cur,3),round(c0,3)])
        cur=c1
    if cur<dur: keeps.append([round(cur,3),round(dur,3)])
    return cuts, keeps

def cihaz_sec(istek, tip):
    """Whisper'in hangi islemciyi kullanacagini secer.

    'auto' istenirse: Apple Silicon Mac'te Metal GPU (mps) denenir, cunku
    olctugumuzde CPU'nun ~2 kati hizli. Docker/Linux'ta Metal yoktur,
    CPU'ya duser. Metal acilmazsa cagiran yer CPU'ya geri doner.
    """
    import platform
    if istek == "auto":
        if platform.system() == "Darwin" and platform.machine() == "arm64":
            istek = "mps"
        else:
            istek = "cpu"
    if tip == "auto":
        tip = "float16" if istek == "mps" else "int8"
    return istek, tip

def main():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("--model", default="small")
    p.add_argument("--lang", default="tr")
    p.add_argument("--device", default="auto",
                   help="auto | cpu | mps. auto: Apple Silicon'da Metal GPU (~2 kat "
                        "hizli), digerlerinde CPU. Metal Docker'da yoktur.")
    p.add_argument("--compute-type", default="auto")
    p.add_argument("--merge-gap", type=float, default=0.20, help="Bundan yakin adalari birlestir")
    p.add_argument("--min-island", type=float, default=0.10)
    p.add_argument("--min-cut", type=float, default=0.18, help="Bundan kisa bosluk kesilmez")
    p.add_argument("--max-gap", type=float, default=0.00,
                   help="Kesimden sonra bu kadar nefes payi birakilir")
    p.add_argument("--pad", type=float, default=0.07, help="Her kesimin iki yanindaki pay")
    p.add_argument("--max-dolgu", type=float, default=1.0,
                   help="Bundan uzun kelimesiz ses dolgu sayilmaz, videoda kalir (sn)")
    p.add_argument("--thresh", type=float, default=None, help="Elle dB esigi (varsayilan: otomatik)")
    p.add_argument("--lowconf", type=float, default=0.55)
    p.add_argument("-o","--out", default=None)
    a = p.parse_args()

    video=Path(a.video).resolve(); stem=video.stem
    outdir=Path(a.out).parent if a.out else video.parent
    wav=outdir/f"{stem}.16k.wav"

    print(f"[1/4] Ses cikariliyor", file=sys.stderr)
    extract_audio(video,wav)
    db,hop,dur,pcm = rms_envelope(wav)

    thresh = a.thresh if a.thresh is not None else otsu_threshold(db)
    lufs_p = subprocess.run(["ffmpeg","-hide_banner","-nostats","-i",str(wav),"-af",
        "loudnorm=print_format=summary","-f","null","-"],capture_output=True,text=True).stderr
    lufs=None
    for ln in lufs_p.splitlines():
        if "Input Integrated" in ln:
            try: lufs=float(ln.split(":")[1].replace("LUFS","").strip())
            except: pass
    print(f"[2/4] Esik {thresh:.1f} dB (otomatik), ses seviyesi {lufs} LUFS", file=sys.stderr)

    islands = speech_islands(db,hop,thresh,a.merge_gap,a.min_island)

    print(f"[3/4] Whisper ({a.model},{a.lang}) kelime zaman damgalari...", file=sys.stderr)
    from faster_whisper import WhisperModel
    cihaz, tip = cihaz_sec(a.device, a.compute_type)
    try:
        model = WhisperModel(a.model, device=cihaz, compute_type=tip)
    except Exception as e:
        # Metal deneysel; tutmazsa uyari basip CPU'ya don.
        if cihaz != "cpu":
            print(f"    ({cihaz} acilmadi: {e}; CPU'ya donuluyor)", file=sys.stderr)
            cihaz, tip = "cpu", "int8"
            model = WhisperModel(a.model, device=cihaz, compute_type=tip)
        else: raise
    print(f"    cihaz: {cihaz}/{tip}", file=sys.stderr)
    segs,_ = model.transcribe(pcm, language=a.lang, word_timestamps=True,
                              vad_filter=False, beam_size=5)
    words=[{"t0":round(w.start,3),"t1":round(w.end,3),"w":w.word.strip(),
            "p":round(w.probability,3)}
           for s in segs for w in (s.words or []) if w.word.strip()]

    print(f"[4/4] Kesim listesi ({len(words)} kelime, {len(islands)} ses adasi)", file=sys.stderr)

    fillers,sozsuz=dolgu_bul(words,islands,a.max_dolgu)

    # --- Kesimler: adalar arasi bosluklar + dolgu bolgeleri ---
    raw=[]
    prev=0.0
    for a0,b0 in islands:
        if a0-prev>0: raw.append({"t0":round(prev,3),"t1":round(a0,3),"kind":"silence"})
        prev=b0
    if dur-prev>0: raw.append({"t0":round(prev,3),"t1":round(dur,3),"kind":"silence"})
    for f in fillers: raw.append({**f,"kind":"filler"})
    cuts,keeps=kesimleri_kur(raw,dur,a.pad,a.max_gap,a.min_cut)

    saved=dur-sum(e-b for b,e in keeps)
    lowconf=[w for w in words if w["p"]<a.lowconf]
    res={"source":str(video),"duration":round(dur,3),"duration_after":round(dur-saved,3),
         "saved":round(saved,3),"threshold_db":round(thresh,1),"lufs":lufs,"model":a.model,
         "transcript":" ".join(w["w"] for w in words),
         "words":words,"islands":[[round(x,3) for x in i] for i in islands],
         "cuts":cuts,"keeps":keeps,"low_confidence":lowconf,"sozsuz":sozsuz}
    outp=Path(a.out) if a.out else outdir/f"{stem}.cuts.json"
    outp.write_text(json.dumps(res,ensure_ascii=False,indent=1))

    ns=sum(1 for c in cuts if c["kind"]=="silence"); nf=sum(1 for c in cuts if c["kind"]=="filler")
    print(f"\n  {dur:.1f}s -> {dur-saved:.1f}s   ({saved:.1f}s / %{100*saved/dur:.0f} kesildi)")
    print(f"  {len(cuts)} kesim: {ns} sessizlik, {nf} dolgu sesi")
    if lufs is not None and lufs < -26:
        print(f"  ! Ses cok kisik ({lufs} LUFS). Render'da loudnorm ile -16 LUFS'a cekilmeli.")
    if lowconf:
        print(f"  ! {len(lowconf)} dusuk guvenli kelime (gozden gecir): "
              + ", ".join("%s@%.1fs" % (w['w'], w['t0']) for w in lowconf[:6]))
    if sozsuz:
        print(f"  ! {len(sozsuz)} yerde ses var ama soz bulunamadi, videoda birakildi: "
              + ", ".join(f"{b:.1f}-{e:.1f}s" for b,e in sozsuz[:6]))
    print(f"  -> {outp}")

if __name__=="__main__": main()
