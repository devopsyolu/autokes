#!/usr/bin/env python3
"""Duman testi: calisan arayuzde bir videoyu bastan sona isler.

Analiz, kesim, not basma, onizleme ve bolum uclarini gercek dosyayla dener.
Sadece standart kutuphane kullanir.

Kullanim: python3 tests/duman.py <adres> <medya dizinindeki video adi>
"""
import json, sys, time, urllib.error, urllib.parse, urllib.request

ADRES, VIDEO = sys.argv[1].rstrip("/"), sys.argv[2]
HIZ = 1.15


def ham(yol, govde=None, **sorgu):
    url = ADRES + yol + ("?" + urllib.parse.urlencode(sorgu) if sorgu else "")
    veri = None if govde is None else json.dumps(govde).encode()
    istek = urllib.request.Request(url, veri, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(istek, timeout=60) as y:
            return y.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"HATA {yol}: {e.code} {e.read().decode(errors='replace')}")


def api(yol, govde=None, **sorgu):
    return json.loads(ham(yol, govde, **sorgu))


def dogrula(kosul, mesaj):
    print(("ok    " if kosul else "HATA  ") + mesaj, flush=True)
    if not kosul:
        sys.exit(1)


def sunucuyu_bekle(sn=60):
    son = time.time() + sn
    while time.time() < son:
        try:
            urllib.request.urlopen(ADRES + "/api/videolar", timeout=5).close()
            return
        except OSError:
            time.sleep(1)
    sys.exit(f"HATA sunucu {sn} saniyede acilmadi: {ADRES}")


def isi_bekle(jid, sn=300):
    son = time.time() + sn
    while time.time() < son:
        j = api(f"/api/jobs/{jid}")
        if j["durum"] != "calisiyor":
            if j["durum"] != "bitti":
                print("\n".join(j["log"]))
            dogrula(j["durum"] == "bitti", f"is bitti: {j['ad']}")
            return
        time.sleep(1)
    sys.exit("HATA is zaman asimina ugradi")


sunucuyu_bekle()
dogrula(b"<title>autokes</title>" in ham("/"), "arayuz sayfasi aciliyor")
dogrula(VIDEO in [v["ad"] for v in api("/api/videolar")], "video listeleniyor")

isi_bekle(api("/api/analiz", {"video": VIDEO, "model": "tiny"})["is"])
p = api("/api/proje", video=VIDEO)
dogrula(p["kesik"], "kesilmis video uretildi")
dogrula(len(p["transkript"].split()) >= 3, f"transkript var: {p['transkript']!r}")
dogrula(0 < p["sure_sonra"] < p["sure"] - 1,
        f"sessizlik kesildi: {p['sure']}s -> {p['sure_sonra']}s")

capa = api("/api/capa", video=VIDEO, t=1.0)
nt = {"onay": True, "at": capa["at"], "kay": capa["kay"],
      "text": "Test notu: çğıöşü", "pos": "sagalt", "dur": 2.0}
r = api("/api/uret", {"video": VIDEO, "notlar": [nt], "hiz": HIZ})
dogrula(r["onayli_not"] == 1, "not kaydedildi")
isi_bekle(r["is"])
p = api("/api/proje", video=VIDEO)
dogrula(p["notlu"] and p["kesim_guncel"], "notlu video uretildi")

ad = VIDEO.rsplit(".", 1)[0] + ".notlu.mp4"
beklenen, sure = p["sure_sonra"] / HIZ, api("/api/proje", video=ad)["sure"]
dogrula(abs(sure - beklenen) < 0.5, f"son video {sure}s (beklenen {beklenen:.1f}s)")

kare = ham("/api/onizleme", video=VIDEO, i=0, metin="Test", at=capa["at"])
dogrula(kare[:2] == b"\xff\xd8", "onizleme JPEG donduruyor")
dogrula(len(api("/api/bolumler", video=VIDEO)["bolumler"]) >= 1, "bolum onerisi var")
print("\nHepsi gecti.")
