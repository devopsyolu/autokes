#!/usr/bin/env python3
"""ADIM 5 — Onaylanmis notlari videonun uzerine bindirir.

Ne yapar
--------
1. notlar.yaml'daki her notu okur. 'onay: hayir' olanlari atlar
   ('onay' alani hic yoksa onayli sayilir).
2. Notun 'at' capasini transkriptte arar, o sozun gectigi ani bulur.
3. O ani kesilmis videonun zaman cizgisine tasir (kesimler zamani kaydirir).
4. Notu Pillow ile yuvarlak koseli bir PNG kart olarak cizer.
5. ffmpeg 'overlay' filtresiyle karti videoya bindirir, mp4 yazar.

Neden PNG kart: Homebrew'un ffmpeg'i libass/freetype olmadan derleniyor,
yani 'subtitles' ve 'drawtext' filtreleri yok (Docker'daki Debian'da var). PNG + overlay her
ffmpeg derlemesinde calisir ve yuvarlak kose / saydamlik serbest olur.
"""
import argparse, json, re, subprocess, sys, unicodedata
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# Font yollari: macOS'ta Helvetica, Linux/Docker'da DejaVu kullanilir.
# Ilk bulunan secilir, boylece ayni kod iki ortamda da calisir.
FONT_ADAYLARI = [
    "/System/Library/Fonts/HelveticaNeue.ttc",              # macOS
    "/System/Library/Fonts/Supplemental/Arial.ttf",         # macOS
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",      # Debian/Ubuntu
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]
def _ilk_font():
    from os.path import exists
    for f in FONT_ADAYLARI:
        if exists(f): return f
    return FONT_ADAYLARI[0]
FONTS = {"regular":_ilk_font(), "fallback":_ilk_font()}
# kose -> (yatay hiza, dikey hiza)
CORNERS = {"sagust":("r","t"),"sagalt":("r","b"),"solust":("l","t"),
           "solalt":("l","b"),"altorta":("c","b"),"ustorta":("c","t")}

def norm(s):
    # 'İ' once cevrilir: lower() onu iki karaktere boler ve capa bulunamaz.
    s=unicodedata.normalize("NFKC",s).replace("İ","i").lower().replace("ı","i").replace("’","'")
    return re.sub(r"[^\w\s']"," ",s,flags=re.UNICODE)

def find_anchor(words, phrase):
    toks=[t for t in norm(phrase).split() if t]
    if not toks: return None
    wn=[norm(w["w"]).strip() for w in words]
    n=len(toks)
    for i in range(len(wn)-n+1):
        if all(wn[i+j] and (toks[j] in wn[i+j] or wn[i+j] in toks[j]) for j in range(n)):
            return i,i+n-1
    for i,x in enumerate(wn):
        if x and (toks[0] in x or x in toks[0]): return i,i
    return None

def taslagi_yedekle(yol, alan):
    """Elle doldurulmus taslagin uzerine yazilmasin diye onu yeniden adlandirir.

    Bos taslak yedeklenmez. Doner: yedegin yolu ya da None.
    """
    import yaml
    yol=Path(yol)
    if not yol.exists(): return None
    try:
        dolu=any(str(x.get(alan) or "").strip() not in ("","Giriş")
                 for x in yaml.safe_load(yol.read_text()) or [])
    except Exception: dolu=True          # okunamiyorsa elle degismistir
    if not dolu: return None
    n=1
    while (yedek:=yol.with_name(f"{yol.stem}.yedek{n}.yaml")).exists(): n+=1
    return yol.rename(yedek)

def remap(t, keeps):
    acc=0.0
    for s,e in keeps:
        if t < s: return acc
        if t <= e: return acc+(t-s)
        acc += e-s
    return acc

def not_ani(d, nt, lead=0.2):
    """Notun FINAL videoda ekrana ciktigi an (sn). Capa bulunamazsa None.

    Capa (soz) ani bulunur, kesim ve hiza gore tasinir. 'kay' alani varsa
    final videoda o kadar saniye kaydirilir (+ gec, - erken).
    """
    if "t" in nt: t0=float(nt["t"])
    else:
        m=find_anchor(d["words"],str(nt.get("at","")))
        if not m: return None
        t0=d["words"][m[0]]["t0"]
    hiz=float(d.get("hiz",1.0)) or 1.0
    return max(0.0, remap(t0,d["keeps"])/hiz-lead+float(nt.get("kay") or 0))

def capa_sozu(words, i, en_az=2, en_cok=12):
    """i. kelimeden baslayan ve ilk eslesmesi yine i olan en kisa soz.

    Ayni soz daha once de gectiyse uzatir; yoksa not ilk gectigi yere gider.
    """
    for n in range(en_az,en_cok+1):
        if i+n>len(words): break
        soz=" ".join(w["w"] for w in words[i:i+n]).strip(" .,!?")
        m=find_anchor(words,soz)
        if m and m[0]==i: return soz
    return None

def capa_uret(d, an, lead=0.2):
    """Final videodaki 'an' icin capa sozu + kaydirma onerir.

    O ana en yakin kelimeyi secer ve transkriptte TEK oldugu garanti olana
    kadar sozu uzatir. Aradaki kucuk farki 'kay' kapatir.
    """
    words=d["words"]; keeps=d["keeps"]; hiz=float(d.get("hiz",1.0)) or 1.0
    adaylar=[(abs(remap(w["t0"],keeps)/hiz-(an+lead)),i) for i,w in enumerate(words)
             if any(s-0.05<=w["t0"]<=e for s,e in keeps)]
    for _,i in sorted(adaylar)[:12]:
        soz=capa_sozu(words,i)
        if soz:
            kay=round(an+lead-remap(words[i]["t0"],keeps)/hiz,1)
            return {"at":soz,"kay":0.0 if abs(kay)<0.15 else kay}
    return None

def load_font(path,size):
    for p in (path,FONTS["regular"],FONTS["fallback"]):
        try: return ImageFont.truetype(p,size)
        except Exception: continue
    return ImageFont.load_default()

def sar(text, font, maxw, cizici):
    """Metni kart genisligine gore satirlara boler."""
    out=[]
    for para in text.split("\n"):
        line=""
        for word in para.split():
            t=(line+" "+word).strip()
            if cizici.textlength(t,font=font)<=maxw or not line: line=t
            else: out.append(line); line=word
        out.append(line)
    return out

def metni_sigdir(text, font_path, size, maxw, max_lines, cizici):
    """Metni en fazla 'max_lines' satira sigdirir.

    Once istenen puntoyla dener. Sigmazsa puntoyu kademe kademe kucultur
    (2'ser, 34 -> 22'ye kadar). Yine sigmazsa son satiri '...' ile kirpar ve bunu
    bildirir — boylece sozlerin sessizce yok olmaz, uyari alirsin.
    """
    taban = max(14, int(size*0.70))
    punto = size
    while True:
        f = load_font(font_path, punto)
        satirlar = sar(text, f, maxw, cizici)
        if len(satirlar) <= max_lines or punto <= taban:
            break
        punto -= 2
    kirpildi = len(satirlar) > max_lines
    if kirpildi:
        satirlar = satirlar[:max_lines]
        satirlar[-1] = satirlar[-1].rstrip() + "..."
    return satirlar, load_font(font_path, punto), punto, kirpildi

def draw_card(text, title, font_path, size, title_size, pad, radius, maxw,
              bg, fg, accent, accent_w, max_lines=5):
    """Notu yuvarlak koseli saydam karta cizer.

    Doner: (RGBA Image, bilgi). bilgi = kac satir oldugu, kirpilip
    kirpilmadigi ve gercekte kullanilan punto.
    """
    tmp=ImageDraw.Draw(Image.new("RGBA",(10,10)))
    lines, font, punto, kirpildi = metni_sigdir(
        text, font_path, size, maxw, max_lines, tmp)
    tfont = load_font(font_path, title_size)
    tlines = sar(title, tfont, maxw, tmp) if title else []
    asc,desc=font.getmetrics(); lh=asc+desc+8
    tasc,tdesc=tfont.getmetrics(); tlh=tasc+tdesc+6
    tw=max([tmp.textlength(l,font=font) for l in lines]+
           [tmp.textlength(l,font=tfont) for l in tlines]+[1])
    W=int(tw+2*pad+accent_w); H=int(len(lines)*lh+len(tlines)*tlh+2*pad+(10 if tlines else 0))
    img=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(img)
    d.rounded_rectangle([0,0,W-1,H-1],radius=radius,fill=bg)
    if accent_w>0:
        d.rounded_rectangle([0,0,accent_w+radius,H-1],radius=radius,fill=accent)
        d.rectangle([accent_w,0,accent_w+radius,H-1],fill=bg)
    y=pad; x=pad+accent_w
    for l in tlines:
        d.text((x,y),l,font=tfont,fill=accent); y+=tlh
    if tlines: y+=10
    for l in lines:
        d.text((x,y),l,font=font,fill=fg); y+=lh
    return img, {"satir":len(lines),"kirpildi":kirpildi,"punto":punto}

def place(corner,W,H,w,h,mx,my):
    hx,vy=CORNERS[corner]
    x = mx if hx=="l" else (W-w-mx if hx=="r" else (W-w)//2)
    y = my if vy=="t" else H-h-my
    return int(x),int(y)

def video_bul(cuts_yolu, kayitli):
    """Videoyu bulur.

    cuts.json icinde videonun mutlak yolu yazilidir, ama o yol baska bir
    makinede (ya da Docker konteynerinde) gecerli olmayabilir. Once
    cuts.json'un yaninda ayni isimli dosyaya bakariz, bulamazsak kayitli
    yolu deneriz. Boylece klasoru tasisan da, Docker'a girsen de calisir.
    """
    from pathlib import Path
    yan = Path(cuts_yolu).parent / Path(kayitli).name
    if yan.exists(): return yan
    k = Path(kayitli)
    if k.exists(): return k
    raise SystemExit(f"video bulunamadi: ne {yan} ne {k}")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("cuts"); p.add_argument("notes")
    p.add_argument("-i","--video",default=None,help="Bindirilecek video (vars: kesik mp4)")
    p.add_argument("-o","--out",default=None)
    p.add_argument("--font",default=FONTS["regular"]); p.add_argument("--size",type=int,default=34)
    p.add_argument("--title-size",type=int,default=23)
    p.add_argument("--dur",type=float,default=4.0); p.add_argument("--lead",type=float,default=0.2)
    p.add_argument("--fade",type=float,default=0.3)
    p.add_argument("--maxw",type=int,default=460,help="Kart ici metin genisligi (px)")
    p.add_argument("--satir",type=int,default=5,
                   help="Kartta en fazla kac satir gosterilsin (vars: 5)")
    p.add_argument("--pad",type=int,default=26); p.add_argument("--radius",type=int,default=16)
    p.add_argument("--margin-x",type=int,default=64); p.add_argument("--margin-y",type=int,default=64)
    p.add_argument("--opacity",type=float,default=0.82)
    p.add_argument("--accent",default="#4FC3F7"); p.add_argument("--accent-w",type=int,default=6)
    p.add_argument("--raw-timeline",action="store_true")
    p.add_argument("--crf",type=int,default=18)
    p.add_argument("--dry-run",action="store_true",help="Sadece yerlesimi goster, render etme")
    a=p.parse_args()

    d=json.loads(Path(a.cuts).read_text()); words=d["words"]; keeps=d["keeps"]
    # render.py videoyu hizlandirdiysa cuts.json'a 'hiz' yazmistir.
    # Hizlandirilmis videoda her sey daha erken olur, zamani hiza boleriz.
    hiz=float(d.get("hiz",1.0)) or 1.0
    src=video_bul(a.cuts, d["source"])
    video=Path(a.video) if a.video else src.with_name(src.stem+".kesik.mp4")
    if not a.dry_run and not video.exists(): sys.exit(f"video yok: {video}")
    out=Path(a.out) if a.out else src.with_name(src.stem+".notlu.mp4")

    import yaml
    notes=yaml.safe_load(Path(a.notes).read_text())
    if not notes: sys.exit("not dosyasi bos")

    probe=subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries",
        "stream=width,height","-of","csv=p=0",str(video)],capture_output=True,text=True)
    W,H=(int(x) for x in probe.stdout.strip().split(",")[:2]) if probe.stdout.strip() else (1920,1080)

    acc=tuple(int(a.accent.lstrip("#")[i:i+2],16) for i in (0,2,4))+(255,)
    bg=(16,18,22,int(255*a.opacity)); fg=(255,255,255,255)
    cards=Path(a.cuts).parent/".notecards"; cards.mkdir(exist_ok=True)

    placed=[];report=[];uyari=[]
    atlanan=0
    for i,nt in enumerate(notes,1):
        text=str(nt.get("text","")).strip()
        if not text: continue
        # GUVENLIK: sadece onaylanmis notlar ekrana cikar.
        # 'onay' alani hic yoksa eski dosyalarla uyum icin onayli sayilir.
        onay=str(nt.get("onay","evet")).strip().lower()
        if onay not in ("evet","yes","true","e"):
            atlanan+=1; continue
        corner=nt.get("pos","sagalt")
        if corner not in CORNERS: sys.exit(f"bilinmeyen konum '{corner}' ({', '.join(CORNERS)})")
        dur=float(nt.get("dur",a.dur))
        if "t" in nt: t0=float(nt["t"]); how="elle zaman"
        else:
            m=find_anchor(words,str(nt.get("at","")))
            if not m: report.append(f"  ! BULUNAMADI '{nt.get('at')}' -> not {i} atlandi"); continue
            t0=words[m[0]]["t0"]; how="capa: "+" ".join(w["w"] for w in words[m[0]:m[1]+1])
            if m[1]-m[0]+1 < len(norm(str(nt.get("at",""))).split()):
                uyari.append(f"  ! not {i}: capanin tamami bulunamadi, ilk kelimesinin "
                             f"gectigi yer kullanildi ({t0:.1f}s) -- yerini kontrol et")
        kay=float(nt.get("kay") or 0)
        if kay: how+=f"  (kaydirma {kay:+.1f}s)"
        st=max(0.0,t0-a.lead+kay) if a.raw_timeline else not_ani(d,nt,a.lead)
        img,bilgi=draw_card(text,str(nt.get("title","")).strip(),a.font,a.size,
                            a.title_size,a.pad,a.radius,a.maxw,bg,fg,acc,
                            a.accent_w,a.satir)
        if bilgi["kirpildi"]:
            uyari.append(f"  ! not {i} {a.satir} satira sigmadi, sonu kirpildi "
                         f"-- metni kisalt ya da --satir artir")
        f=cards/f"note{i:02d}.png"; img.save(f)
        x,y=place(corner,W,H,img.width,img.height,a.margin_x,a.margin_y)
        placed.append({"png":f,"st":st,"dur":dur,"x":x,"y":y})
        report.append(f"  {i}. {st:6.2f}s +{dur:.1f}s  [{corner} @ {x},{y}]  "
                      f"{bilgi['satir']}/{a.satir} satir  {how}\n"
                      f"       \"{text[:58]}\"")

    hiz_not=f", hiz x{hiz:g}" if hiz!=1.0 else ""
    print(f"{len(placed)} not yerlestirildi  (video {W}x{H}{hiz_not})")
    if atlanan:
        print(f"  ({atlanan} not 'onay: evet' olmadigi icin ekrana ALINMADI)")
    print("\n".join(report))
    if uyari: print("\n".join(uyari))
    if a.dry_run or not placed:
        print(f"  kartlar -> {cards}"); return

    cmd=["ffmpeg","-y","-hide_banner","-i",str(video)]
    for pl in placed: cmd+=["-loop","1","-t",str(pl["dur"]),"-i",str(pl["png"])]
    fc=[];cur="[0:v]"
    for n,pl in enumerate(placed,start=1):
        fd=min(a.fade,pl["dur"]/2)
        fc.append(f"[{n}:v]format=rgba,"
                  f"fade=t=in:st=0:d={fd}:alpha=1,"
                  f"fade=t=out:st={pl['dur']-fd:.3f}:d={fd}:alpha=1,"
                  f"setpts=PTS-STARTPTS+{pl['st']:.3f}/TB[n{n}]")
        nxt=f"[v{n}]"
        fc.append(f"{cur}[n{n}]overlay=x={pl['x']}:y={pl['y']}:"
                  f"enable='between(t,{pl['st']:.3f},{pl['st']+pl['dur']:.3f})':"
                  f"eof_action=pass{nxt}")
        cur=nxt
    cmd+=["-filter_complex",";".join(fc),"-map",cur,"-map","0:a","-c:v","libx264",
          "-crf",str(a.crf),"-preset","medium","-pix_fmt","yuv420p","-c:a","copy",
          "-movflags","+faststart",str(out)]
    print(f"\nrender ediliyor -> {out.name}",file=sys.stderr)
    r=subprocess.run(cmd,capture_output=True,text=True)
    if r.returncode!=0: print(r.stderr[-3000:],file=sys.stderr); sys.exit(r.returncode)
    print(f"  -> {out}")

if __name__=="__main__": main()
