#!/usr/bin/env python3
"""Web arayuzu — autokes'i tarayicidan yonetmek icin.

Ne yapar
--------
Komut satirindaki ayni scriptleri (analyze/render/oner/notes) arka planda
calistirir ve sonuclarini tarayiciya gosterir. Yani GUI ile CLI ayni
dosyalari kullanir: tarayicida onayladigin not, terminalde de gecerlidir.

Uc ana is
---------
1. /api/analiz    -> analyze.py + render.py + oner.py  (arka planda, loglu)
2. /api/onizleme  -> notun gercek video karesi uzerinde onizlemesi
3. /api/uret      -> kesimi (gerekiyorsa) uygular, onayli notlari basar

Islemler uzun surebildigi icin her biri bir 'is' (job) olarak arka planda
calisir; tarayici /api/jobs/<id> ile durumunu sorar.
"""
import io, json, os, re, subprocess, sys, threading, time, uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import yaml

KOK = Path(__file__).resolve().parent.parent      # autokes/
MEDYA = Path(os.environ.get("MEDYA_DIZINI", "/media"))
PY = sys.executable
sys.path.insert(0, str(KOK))                       # notes, render, bolum
VIDEO_UZANTI = {".mp4", ".mov", ".mkv", ".m4v", ".webm"}

app = FastAPI(title="autokes")
isler: dict[str, dict[str, Any]] = {}    # job id -> durum

@app.middleware("http")
async def arayuz_taze(istek, sonraki):
    """Tarayici arayuzu onbellekten acmasin: yoksa guncellemeden sonra
    eski dugmeler gorunmeye devam eder. (ETag sayesinde yine hizlidir.)"""
    y = await sonraki(istek)
    if istek.url.path in ("/", "/index.html"): y.headers["Cache-Control"] = "no-cache"
    return y


# ---------------------------------------------------------------- yardimcilar
def video_yolu(ad: str) -> Path:
    """Disaridan gelen dosya adini guvenli sekilde medya dizinine baglar."""
    p = (MEDYA / Path(ad).name).resolve()
    if p.parent != MEDYA.resolve() or not p.exists():
        raise HTTPException(404, f"video bulunamadi: {ad}")
    return p

def yan_dosya(v: Path, son: str) -> Path:
    return v.with_name(v.stem + son)

def notlu_guncel(v: Path) -> bool:
    """Notlu video var mi ve son kesimden sonra mi uretilmis?"""
    n, k = yan_dosya(v, ".notlu.mp4"), yan_dosya(v, ".kesik.mp4")
    return n.exists() and (not k.exists() or n.stat().st_mtime >= k.stat().st_mtime)

def sure_oku(p: Path) -> float:
    r = subprocess.run(["ffprobe","-v","error","-show_entries","format=duration",
                        "-of","csv=p=0",str(p)], capture_output=True, text=True)
    try: return round(float(r.stdout.strip()), 1)
    except: return 0.0


# ------------------------------------------------------------------- is motoru
def mesgulse_reddet(v: Path):
    """Ayni videoda iki is birden calisirsa birbirinin dosyasini bozar."""
    if any(x["durum"] == "calisiyor" and x["video"] == v.name for x in isler.values()):
        raise HTTPException(409, "bu videoda zaten calisan bir is var")


def is_baslat(ad: str, v: Path, adimlar: list[tuple[str, list[str]]]) -> str:
    """Adimlari sirayla arka planda calistirir, loglari biriktirir."""
    jid = uuid.uuid4().hex[:12]
    isler[jid] = {"ad": ad, "video": v.name, "durum": "calisiyor", "log": [], "adim": "",
                  "basladi": time.time(), "hata": None}

    def kos():
        try:
            for baslik, cmd in adimlar:
                isler[jid]["adim"] = baslik
                isler[jid]["log"].append(f"== {baslik} ==")
                pr = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True,
                                      bufsize=1, cwd=str(KOK))
                for satir in pr.stdout:
                    s = satir.rstrip()
                    if s and "ctranslate2" not in s and not s.startswith("Warning:"):
                        isler[jid]["log"].append(s)
                        del isler[jid]["log"][:-400]
                if pr.wait() != 0:
                    raise RuntimeError(f"'{baslik}' adimi hata verdi (kod {pr.returncode})")
            isler[jid]["durum"] = "bitti"
        except Exception as e:
            isler[jid]["durum"] = "hata"; isler[jid]["hata"] = str(e)
            isler[jid]["log"].append(f"HATA: {e}")
        finally:
            isler[jid]["sure"] = round(time.time() - isler[jid]["basladi"], 1)

    threading.Thread(target=kos, daemon=True).start()
    return jid


# ---------------------------------------------------------------------- API
# Ayni kaydin birden fazla kutusu varsa hangisi tercih edilir.
# OBS once MKV'ye kaydedip sonra MP4'e remux eder; ikisi ayni veridir,
# listede iki kez gorunmesi yanlislikla iki kez analiz etmeye yol acar.
KUTU_ONCELIGI = [".mp4", ".mov", ".m4v", ".mkv", ".webm"]

def _oncelik(p: Path) -> int:
    u = p.suffix.lower()
    return KUTU_ONCELIGI.index(u) if u in KUTU_ONCELIGI else len(KUTU_ONCELIGI)

@app.get("/api/videolar")
def videolar():
    """Medya dizinindeki videolari listeler.

    Ayni isimli MKV + MP4 ciftini TEK satir gosterir (MP4 tercih edilir),
    gizlenen kutu 'ikizler' alaninda bildirilir. Guvenlik icin: boyutlar
    %5'ten fazla farkliysa bunlar ayni kayit sayilmaz, ikisi de listelenir.
    """
    gruplar: dict[str, list[Path]] = {}
    for p in MEDYA.glob("*"):
        if p.suffix.lower() not in VIDEO_UZANTI: continue
        if p.stem.endswith((".kesik", ".notlu")): continue
        gruplar.setdefault(p.stem, []).append(p)

    out = []
    for stem, dosyalar in gruplar.items():
        dosyalar.sort(key=_oncelik)
        sec = dosyalar[0]
        boy = sec.stat().st_size
        ikizler, ayriklar = [], []
        for d in dosyalar[1:]:
            fark = abs(d.stat().st_size - boy) / max(boy, 1)
            (ikizler if fark <= 0.05 else ayriklar).append(d)
        for p in [sec] + ayriklar:
            out.append({
                "ad": p.name, "boyut_mb": round(p.stat().st_size/1e6, 1),
                "ikizler": [d.suffix.lstrip(".") for d in ikizler] if p is sec else [],
                "analiz": yan_dosya(p, ".cuts.json").exists(),
                "kesik":  yan_dosya(p, ".kesik.mp4").exists(),
                "notlu":  notlu_guncel(p),
            })
    out.sort(key=lambda x: x["ad"], reverse=True)
    return out


@app.post("/api/analiz")
def analiz(istek: dict):
    """Analiz + kesim + oneri uretimini tek is olarak baslatir."""
    v = video_yolu(istek["video"]); c = yan_dosya(v, ".cuts.json")
    mesgulse_reddet(v)
    model = istek.get("model", "small")
    pad = str(istek.get("pad", 0.07))
    return {"is": is_baslat(f"analiz: {v.name}", v, [
        # --device auto: yerelde Metal GPU, Docker'da CPU (analyze.py secer)
        ("1/3 analiz",   [PY, str(KOK/"analyze.py"), str(v), "--model", model,
                          "--pad", pad, "--device", istek.get("cihaz", "auto")]),
        ("2/3 kesim",    [PY, str(KOK/"render.py"),  str(c),
                          "--hiz", str(istek.get("hiz", 1.0))]),
        ("3/3 oneriler", [PY, str(KOK/"oner.py"),    str(c),
                          "-n", str(istek.get("sayi", 8)),
                          "--min-puan", str(istek.get("min_puan", 2))]),
    ])}


@app.post("/api/bas")
def bas(istek: dict):
    """Onayli notlari videoya basar."""
    v = video_yolu(istek["video"]); mesgulse_reddet(v)
    c, n = yan_dosya(v, ".cuts.json"), yan_dosya(v, ".notlar.yaml")
    if not c.exists(): raise HTTPException(400, "once analiz calistir")
    if not n.exists(): raise HTTPException(400, "onayli not yok")
    return {"is": is_baslat(f"notlar: {v.name}", v,
            [("notlar basiliyor", [PY, str(KOK/"notes.py"), str(c), str(n)])])}


@app.get("/api/jobs/{jid}")
def job(jid: str):
    if jid not in isler: raise HTTPException(404, "is bulunamadi")
    return isler[jid]


@app.get("/api/proje")
def proje(video: str):
    """Bir videonun tum durumunu tek seferde dondurur."""
    v = video_yolu(video); c = yan_dosya(v, ".cuts.json")
    d: dict[str, Any] = {"ad": v.name, "analiz": c.exists(),
                         "kesik": yan_dosya(v, ".kesik.mp4").exists(),
                         "notlu": notlu_guncel(v),
                         "sure": sure_oku(v)}
    if c.exists():
        j = json.loads(c.read_text())
        d |= {"sure": j["duration"], "sure_sonra": j["duration_after"],
              "kesilen": j["saved"], "kesim_sayisi": len(j["cuts"]),
              "lufs": j.get("lufs"), "esik": j.get("threshold_db"),
              "transkript": j.get("transcript",""),
              "sozsuz": j.get("sozsuz", []),
              "dusuk_guvenli": j.get("low_confidence", []),
              "hiz": float(j.get("hiz", 1.0)),
              # Kesik/notlu video diskteki kesim listesiyle ayni mi? Degilse
              # oynaticidaki an orijinal zamana cevrilemez.
              "kesim_guncel": j.get("render_imza") == _moduller()[1].imza(
                  j["keeps"], float(j.get("hiz", 1.0))),
              "kesimler": j["cuts"]}
    d["notlar"] = notlari_oku(v)
    if c.exists():
        N = _moduller()[0]
        for n in d["notlar"]:
            n["an"] = N.not_ani(j, n)
            # Baglam sira numarasiyla degil capayla bulunur: not silinince
            # ya da tasininca yanlis cumle gorunmesin.
            m = N.find_anchor(j["words"], n["at"])
            n["baglam"] = " ".join(w["w"] for w in j["words"][m[0]:m[0]+16]) if m else ""
    return d


def _moduller():
    """notes.py ve render.py: CLI ile ayni hesabi kullanmak icin."""
    import notes, render
    return notes, render


def _kesim_oku(video: str) -> dict:
    c = yan_dosya(video_yolu(video), ".cuts.json")
    if not c.exists(): raise HTTPException(400, "once analiz calistir")
    return json.loads(c.read_text())


@app.get("/api/not_ani")
def not_ani(video: str, at: str = "", kay: float = 0.0, t: float | None = None):
    """Not final videoda hangi saniyede cikar? (capa yoksa an=null)"""
    return {"an": _moduller()[0].not_ani(_kesim_oku(video), {"at": at, "kay": kay, **({} if t is None else {"t": t})})}


@app.get("/api/capa")
def capa(video: str, t: float, orijinal: bool = False):
    """Oynaticidaki an icin capa + kaydirma uretir ('bu ana tasi' dugmesi)."""
    N = _moduller()[0]; d = _kesim_oku(video)
    if orijinal: t = N.remap(t, d["keeps"]) / (float(d.get("hiz", 1.0)) or 1.0)
    r = N.capa_uret(d, t)
    if not r: raise HTTPException(400, "bu ana yakin bir soz bulunamadi")
    m = N.find_anchor(d["words"], r["at"])
    return r | {"an": N.not_ani(d, r),
                "baglam": " ".join(w["w"] for w in d["words"][m[0]:m[0]+16])}


def notlari_oku(v: Path) -> list[dict]:
    """Onayli notlar varsa onu, yoksa taslagi okur."""
    n, t = yan_dosya(v, ".notlar.yaml"), yan_dosya(v, ".notlar.taslak.yaml")
    kaynak = n if n.exists() else t
    if not kaynak.exists(): return []
    ham = yaml.safe_load(kaynak.read_text()) or []
    # taslaktaki '# soyledigin:' aciklamalarini da cikarip notlara ekle
    baglamlar = re.findall(r'#\s+soyledigin:\s+"(.*)"', t.read_text()) if t.exists() else []
    notlar = []
    for i, x in enumerate(ham):
        notlar.append({
            "at": str(x.get("at","")), "text": str(x.get("text","")),
            "pos": x.get("pos","sagalt"), "dur": float(x.get("dur",4.0)),
            "kay": float(x.get("kay") or 0),
            "title": str(x.get("title","")),
            **({"t": float(x["t"])} if x.get("t") is not None else {}),   # elle zaman
            "onay": str(x.get("onay","hayir")).lower() in ("evet","yes","true","e"),
            "baglam": baglamlar[i] if i < len(baglamlar) else "",
        })
    return notlar


class NotlarIstek(BaseModel):
    video: str
    notlar: list[dict]

def _notlari_yaz(v: Path, notlar: list[dict]) -> dict:
    """Notlari <video>.notlar.yaml dosyasina yazar (CLI ile ayni format).

    Metni bos oneriler de yazilir: yoksa sadece kesim yapan biri, daha
    doldurmadigi onerileri kaybederdi. notes.py bos metni zaten atlar.
    """
    cikti = [{"onay": "evet" if n.get("onay") else "hayir",
              "at": n.get("at",""), "text": n.get("text",""),
              "pos": n.get("pos","sagalt"), "dur": float(n.get("dur",4.0)),
              **({"kay": round(float(n["kay"]), 1)} if n.get("kay") else {}),
              **({"t": float(n["t"])} if n.get("t") is not None else {}),
              **({"title": n["title"]} if n.get("title") else {})}
             for n in notlar if str(n.get("text","")).strip() or str(n.get("at","")).strip()]
    dolu = [x for x in cikti if str(x["text"]).strip()]
    yan_dosya(v, ".notlar.yaml").write_text(
        "# Web arayuzunden kaydedildi. Elle de duzenleyebilirsin.\n\n"
        + yaml.safe_dump(cikti, allow_unicode=True, sort_keys=False))
    return {"kaydedildi": len(dolu),
            "onayli": sum(1 for x in dolu if x["onay"] == "evet")}


@app.post("/api/notlar")
def notlar_kaydet(istek: NotlarIstek):
    """Tarayicidaki notlari diske yazar."""
    return _notlari_yaz(video_yolu(istek.video), istek.notlar)


@app.get("/api/onizleme")
def onizleme(video: str, i: int, metin: str = "", pos: str = "sagalt",
             baslik: str = "", satir: int = 5, at: str | None = None, kay: float = 0.0,
             t: float | None = None):
    """Notun gercek video karesi uzerinde nasil duracagini JPEG olarak dondurur."""
    import notes as N
    from PIL import Image

    v = video_yolu(video); c = yan_dosya(v, ".cuts.json")
    if not c.exists(): raise HTTPException(400, "once analiz calistir")
    d = json.loads(c.read_text())

    # capanin hangi ana denk geldigini bul
    # (tarayici henuz kaydedilmemis capayi 'at' ile gonderir)
    notlar = notlari_oku(v)
    capa = at if at is not None else (notlar[i]["at"] if 0 <= i < len(notlar) else "")
    m = N.find_anchor(d["words"], capa)
    t0 = t if t is not None else (d["words"][m[0]]["t0"] if m else 0.0)

    kesik = yan_dosya(v, ".kesik.mp4")
    if kesik.exists():
        # kesik video hizlandirilmis olabilir; o ani hiza bolerek buluruz
        hiz = float(d.get("hiz", 1.0)) or 1.0
        kaynak, t = kesik, N.remap(t0, d["keeps"]) / hiz + kay
    else:
        kaynak, t = v, t0

    r = subprocess.run(["ffmpeg","-v","error","-ss",f"{max(0,t+0.3):.3f}","-i",str(kaynak),
                        "-frames:v","1","-f","image2pipe","-vcodec","png","-"],
                       capture_output=True)
    if not r.stdout: raise HTTPException(500, "kare alinamadi")
    kare = Image.open(io.BytesIO(r.stdout)).convert("RGBA")

    if metin.strip():
        acc = (0x4F, 0xC3, 0xF7, 255)
        kart, _ = N.draw_card(metin, baslik, N.FONTS["regular"], 34, 23, 26, 16, 460,
                              (16,18,22,209), (255,255,255,255), acc, 6, satir)
        x, y = N.place(pos if pos in N.CORNERS else "sagalt",
                       kare.width, kare.height, kart.width, kart.height, 64, 64)
        kare.alpha_composite(kart, (x, y))

    kare = kare.convert("RGB"); kare.thumbnail((960, 540))
    buf = io.BytesIO(); kare.save(buf, "JPEG", quality=82)
    return Response(buf.getvalue(), media_type="image/jpeg")




@app.get("/api/olc")
def olc(metin: str = "", baslik: str = "", satir: int = 5):
    """Not metni kac satir tutuyor? Tarayici bunu yazarken canli gosterir.

    ffmpeg calistirmaz, sadece Pillow ile olcer; bu yuzden her tusa
    basista cagrilacak kadar ucuzdur.
    """
    import notes as N
    from PIL import Image, ImageDraw
    if not metin.strip():
        return {"satir": 0, "kirpildi": False, "punto": 34}
    cizici = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    # Karti gercekte nasil cizeceksek oyle olcer: punto kuculmesi dahil.
    satirlar, _, punto, kirpildi = N.metni_sigdir(
        metin, N.FONTS["regular"], 34, 460, satir, cizici)
    return {"satir": len(satirlar), "kirpildi": kirpildi, "punto": punto}


def _parcalarin_metni(bas: float, son: float, words: list) -> str:
    """Bir parcanin icine dusen kelimeleri birlestirir."""
    return " ".join(w["w"] for w in words if bas - 0.05 <= w["t0"] < son + 0.05)


@app.get("/api/parcalar")
def parcalar(video: str):
    """Manuel kesim ekrani icin: korunan parcalar + her birinin sozleri."""
    v = video_yolu(video); c = yan_dosya(v, ".cuts.json")
    if not c.exists(): raise HTTPException(400, "once analiz calistir")
    d = json.loads(c.read_text())
    ps = [{"bas": round(b, 3), "son": round(e, 3), "sure": round(e - b, 2),
           "metin": _parcalarin_metni(b, e, d["words"]), "acik": True}
          for b, e in d["keeps"]]
    return {"parcalar": ps, "sure": d["duration"],
            "hiz": float(d.get("hiz", 1.0)), "kaynak": v.name,
            "kelimeler": [[w["t0"], w["w"]] for w in d["words"]]}


class ParcaIstek(BaseModel):
    video: str
    parcalar: list[dict]
    hiz: float = 1.0


def _parcalari_yaz(v: Path, gelen: list[dict]) -> tuple[list, float]:
    """Elle duzenlenen parcalari dogrular ve cuts.json'a yazar.

    Doner: (parcalar, kalan_sure). Cakisanlar birlestirilir, video
    suresinin disina tasanlar kirpilir, cok kisa parcalar atilir.
    """
    c = yan_dosya(v, ".cuts.json")
    if not c.exists(): raise HTTPException(400, "once analiz calistir")
    d = json.loads(c.read_text())
    dur = float(d["duration"])

    yeni = []
    for x in gelen:
        if not x.get("acik", True): continue
        b, e = float(x["bas"]), float(x["son"])
        b, e = max(0.0, min(b, dur)), max(0.0, min(e, dur))
        if e - b < 0.05: continue
        yeni.append([round(b, 3), round(e, 3)])
    yeni.sort()
    if not yeni: raise HTTPException(400, "en az bir parca acik kalmali")

    birlesik = [yeni[0]]
    for b, e in yeni[1:]:
        if b <= birlesik[-1][1]: birlesik[-1][1] = max(birlesik[-1][1], e)
        else: birlesik.append([b, e])

    eski = d.get("cuts", [])
    def _tur(c0, c1):
        for o in eski:
            if abs(o.get("cut0", -9) - c0) < 0.12 and abs(o.get("cut1", -9) - c1) < 0.12:
                return o.get("kind", "silence")
        return "manuel"
    kesimler, onceki = [], 0.0
    for b, e in birlesik:
        if b - onceki > 0.001:
            kesimler.append({"t0": round(onceki,3), "t1": round(b,3), "kind": _tur(onceki,b),
                             "cut0": round(onceki,3), "cut1": round(b,3),
                             "saved": round(b-onceki,3)})
        onceki = e
    if dur - onceki > 0.001:
        kesimler.append({"t0": round(onceki,3), "t1": round(dur,3), "kind": _tur(onceki,dur),
                         "cut0": round(onceki,3), "cut1": round(dur,3),
                         "saved": round(dur-onceki,3)})

    kalan = sum(e - b for b, e in birlesik)
    d["keeps"] = birlesik; d["cuts"] = kesimler
    d["duration_after"] = round(kalan, 3)
    d["saved"] = round(dur - kalan, 3)
    c.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    return birlesik, kalan


def _onayli_notlar(v: Path) -> list:
    """Diskteki notlar.yaml icinden onayli ve metni dolu olanlar."""
    n = yan_dosya(v, ".notlar.yaml")
    if not n.exists(): return []
    try: ham = yaml.safe_load(n.read_text()) or []
    except Exception: return []
    return [x for x in ham
            if str(x.get("onay","")).lower() in ("evet","yes","true","e")
            and str(x.get("text","")).strip()]


class UretIstek(BaseModel):
    video: str
    parcalar: list[dict] | None = None
    notlar: list[dict] | None = None
    hiz: float = 1.0


@app.post("/api/uret")
def uret(istek: UretIstek):
    """Notlari ve kesimi kaydeder, videoyu TEK isde uretir.

    Iki adimi birlestirir: once kesim (gerekiyorsa), sonra notlar.
    Kesim ve hiz bir onceki render'dan beri degismediyse kesim adimi
    ATLANIR -- uzun kayitlarda dakikalar kazandirir. Boylece 'notlari
    bas' ve 'kesimi uygula' diye iki ayri render yapmak gerekmez.
    """
    v = video_yolu(istek.video); c = yan_dosya(v, ".cuts.json")
    if not c.exists(): raise HTTPException(400, "once analiz calistir")
    mesgulse_reddet(v)

    if istek.notlar is not None:
        _notlari_yaz(v, istek.notlar)

    hiz = max(0.5, min(3.0, float(istek.hiz)))
    if istek.parcalar is not None:
        keeps, kalan = _parcalari_yaz(v, istek.parcalar)
    else:
        d = json.loads(c.read_text())
        keeps = d["keeps"]; kalan = float(d["duration_after"])

    import render as R
    d = json.loads(c.read_text())
    yeni_imza = R.imza(keeps, hiz)
    kesik = yan_dosya(v, ".kesik.mp4")
    kesim_gerek = (not kesik.exists()) or d.get("render_imza") != yeni_imza

    onayli = _onayli_notlar(v)
    adimlar = []
    if kesim_gerek:
        adimlar.append(("kesim uygulaniyor",
                        [PY, str(KOK/"render.py"), str(c), "--hiz", str(hiz)]))
    if onayli:
        adimlar.append(("notlar basiliyor",
                        [PY, str(KOK/"notes.py"), str(c), str(yan_dosya(v, ".notlar.yaml"))]))
    if not adimlar:
        raise HTTPException(400, "yapacak is yok: kesim guncel ve onayli not yok")
    if len(adimlar) == 2:
        adimlar = [(f"{i}/2 {b}", k) for i, (b, k) in enumerate(adimlar, 1)]

    return {"is": is_baslat(f"uretim: {v.name}", v, adimlar),
            "kesim_atlandi": not kesim_gerek, "onayli_not": len(onayli),
            "parca": len(keeps), "kalan": round(kalan, 1)}


@app.post("/api/parcalar")
def parcalar_kaydet(istek: ParcaIstek):
    """Eski uc: notlari kaydetmeden kesimi kaydedip uretir. /api/uret'e yonlendirir."""
    return uret(UretIstek(video=istek.video, parcalar=istek.parcalar, hiz=istek.hiz))


# ------------------------------------------------------------- bolumler
class BolumIstek(BaseModel):
    video: str
    bolumler: list[dict]


def _bolum_modulu():
    import bolum as B
    return B


@app.get("/api/bolumler")
def bolumler(video: str, oner: bool = False, sayi: int = 9, en_az_ara: float = 45.0):
    """Kayitli bolumleri, onerileri ve uretilen listeyi dondurur."""
    v = video_yolu(video); c = yan_dosya(v, ".cuts.json")
    if not c.exists(): raise HTTPException(400, "once analiz calistir")
    B = _bolum_modulu()
    d = json.loads(c.read_text())

    yol = yan_dosya(v, ".bolumler.yaml")
    kayitli = []
    if yol.exists():
        try: kayitli = yaml.safe_load(yol.read_text()) or []
        except Exception: kayitli = []

    if oner or not kayitli:
        kayitli = [{"at": "" if i == 0 else a["capa"],
                    "baslik": "Giriş" if i == 0 else "",
                    "soz": a["soz"], "bosluk": round(a["bosluk"], 1)}
                   for i, a in enumerate(B.adaylar(d, en_az_ara, sayi))]

    metin, uyari, kac = B.liste_uret(d, kayitli, "⏱️ Bölümler")
    # her bolumun final zamanini da gonder ki arayuzde gorunur olsun
    for i, b in enumerate(kayitli):
        b["zaman"] = _bolum_zamani(B, d, b, i == 0)
    return {"bolumler": kayitli, "metin": metin, "uyari": uyari, "sayi": kac,
            "hiz": float(d.get("hiz", 1.0))}


def _bolum_zamani(B, d, b, ilk):
    """Tek bir bolumun final videodaki zamani ('--:--' bulunamazsa)."""
    hiz = float(d.get("hiz", 1.0)) or 1.0
    if ilk and not str(b.get("at", "")).strip(): return "00:00"
    if "t" in b:
        return B.zaman_yaz(B.final_zaman(float(b["t"]), d["keeps"], hiz))
    m = B.find_anchor(d["words"], str(b.get("at", "")))
    if not m: return "--:--"
    return B.zaman_yaz(B.final_zaman(d["words"][m[0]]["t0"], d["keeps"], hiz))


@app.post("/api/bolumler")
def bolumler_kaydet(istek: BolumIstek):
    """Bolumleri <video>.bolumler.yaml'a yazar ve listeyi yeniden uretir."""
    v = video_yolu(istek.video); c = yan_dosya(v, ".cuts.json")
    if not c.exists(): raise HTTPException(400, "once analiz calistir")
    B = _bolum_modulu()
    temiz = [{"at": str(b.get("at", "")), "baslik": str(b.get("baslik", "")).strip(),
              **({"t": float(b["t"])} if b.get("t") is not None else {})}
             for b in istek.bolumler]
    yan_dosya(v, ".bolumler.yaml").write_text(
        "# Web arayuzunden kaydedildi. Elle de duzenleyebilirsin.\n\n"
        + yaml.safe_dump(temiz, allow_unicode=True, sort_keys=False))
    d = json.loads(c.read_text())
    metin, uyari, kac = B.liste_uret(d, temiz, "⏱️ Bölümler")
    (yan_dosya(v, ".bolumler.txt")).write_text(metin + "\n")
    return {"kaydedildi": len(temiz), "metin": metin, "uyari": uyari, "sayi": kac}


@app.get("/api/jobs")
def jobs():
    """Calisan ve yakin zamanda biten isler.

    Tarayici sayfa yenilendiginde buradan devam eden isi bulup
    takibe geri doner; yoksa ilerlemeyi gormeden kalirdin.
    """
    return [{"id": jid, **{k: x[k] for k in ("ad","durum","adim","basladi")},
             "sure": x.get("sure")}
            for jid, x in sorted(isler.items(), key=lambda kv: -kv[1]["basladi"])][:20]


@app.get("/api/dosya")
def dosya(ad: str):
    """Videolari tarayicida oynatmak icin servis eder."""
    p = (MEDYA / Path(ad).name).resolve()
    if p.parent != MEDYA.resolve() or not p.exists():
        raise HTTPException(404, "dosya yok")
    return FileResponse(p)


app.mount("/", StaticFiles(directory=str(Path(__file__).parent/"static"), html=True))
