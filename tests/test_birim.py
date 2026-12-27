"""Daha once cikmis hatalarin geri gelmedigini dener (video ve model gerekmez)."""
import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
MEDYA = tempfile.TemporaryDirectory()
os.environ["MEDYA_DIZINI"] = MEDYA.name

import yaml
import analyze, bolum, notes, oner, render
from fastapi import HTTPException
from web import app as web


def kelimeler(metin):
    return [{"w": w, "t0": float(i), "t1": i + 1.0} for i, w in enumerate(metin.split())]


class Kesim(unittest.TestCase):
    def test_ic_ice_kesim_bir_kez_sayilir(self):
        raw = [{"t0": 1.0, "t1": 3.0, "kind": "filler"}, {"t0": 1.5, "t1": 2.5, "kind": "silence"}]
        cuts, keeps = analyze.kesimleri_kur(raw, 5.0, 0.07, 0.0, 0.18)
        self.assertEqual(keeps, [[0.0, 1.0], [3.0, 5.0]])
        self.assertAlmostEqual(sum(c["saved"] for c in cuts), 2.0)

    def test_kismen_cakisan_kesim(self):
        raw = [{"t0": 1.0, "t1": 2.0, "kind": "filler"}, {"t0": 1.5, "t1": 3.0, "kind": "filler"}]
        _, keeps = analyze.kesimleri_kur(raw, 5.0, 0.07, 0.0, 0.18)
        self.assertEqual(keeps, [[0.0, 1.0], [3.0, 5.0]])

    def test_yaziya_dokulmeyen_konusma_kesilmez(self):
        w = [{"w": "merhaba", "t0": 0.0, "t1": 1.0, "p": 1}]
        dolgu, sozsuz = analyze.dolgu_bul(w, [[0.0, 1.0], [2.0, 2.5], [4.0, 8.5]], 1.0)
        self.assertEqual([(f["t0"], f["t1"]) for f in dolgu], [(2.0, 2.5)])
        self.assertEqual(sozsuz, [[4.0, 8.5]])

    def test_filtre_dosyadan_okunur(self):
        with tempfile.TemporaryDirectory() as d:
            arg = render.filtre_argumani("x" * 200_000, Path(d) / "f.txt")
            self.assertLess(max(map(len, arg)), 1000)


class Capa(unittest.TestCase):
    def test_buyuk_noktali_i(self):
        self.assertEqual(notes.find_anchor(kelimeler("bir gün İstanbul güzel"), "İstanbul güzel"), (2, 3))

    def test_tekrar_eden_soz_uzatilir(self):
        w = kelimeler("bu konu çok önemli evet sonra bu konu çok önemli değil")
        soz = notes.capa_sozu(w, 6, 4)
        self.assertEqual(notes.find_anchor(w, soz)[0], 6)

    def test_tirnakli_capa_gecerli_yaml(self):
        w = kelimeler('dedi "evet 2026 yılında bence oldu. Sonra bitti.')
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "x.cuts.json"
            c.write_text(json.dumps({"words": w}))
            with mock.patch.object(sys, "argv", ["oner.py", str(c)]):
                oner.main()
            n = yaml.safe_load((Path(d) / "x.notlar.taslak.yaml").read_text())
        self.assertIn('"', n[0]["at"])

    def test_bolum_capasi_dogru_yeri_bulur(self):
        w = kelimeler("bu konu çok önemli evet sonra bu konu çok önemli değil")
        d = {"words": w, "keeps": [[0, 5], [6, 11]]}
        self.assertEqual(notes.find_anchor(w, bolum.adaylar(d, 1, 5)[1]["capa"])[0], 6)


class Taslak(unittest.TestCase):
    def test_doldurulan_taslak_saklanir(self):
        with tempfile.TemporaryDirectory() as d:
            t = Path(d) / "x.notlar.taslak.yaml"
            t.write_text('- text: ""\n')
            self.assertIsNone(notes.taslagi_yedekle(t, "text"))
            for n in (1, 2):
                t.write_text(f'- text: "emek {n}"\n')
                yedek = notes.taslagi_yedekle(t, "text")
                self.assertEqual(yedek.name, f"x.notlar.taslak.yedek{n}.yaml")
                self.assertIn(f"emek {n}", yedek.read_text())


class Puan(unittest.TestCase):
    def puan(self, metin):
        return oner.puanla({"metin": metin, "kelimeler": kelimeler(metin)}, 0, set())[0]

    def test_gorus_kaliplari(self):
        self.assertEqual(self.puan("buna gerçekten inanıyorum ben arkadaşlar"), 3)
        self.assertEqual(self.puan("buna kesinlikle katılmıyorum ben arkadaşlar"), 3)

    def test_terim_kelime_icinde_aranmaz(self):
        self.assertEqual(self.puan("bu yapı gerçekten güzel olmuş"), 0)
        self.assertEqual(self.puan("şimdi oraya gitmek istiyorum arkadaşlar"), 0)
        self.assertEqual(self.puan("bunu API'den almak lazım arkadaşlar"), 2)
        self.assertEqual(self.puan("hepsini Docker'da çalıştırdık biz arkadaşlar"), 2)


class Arayuz(unittest.TestCase):
    def setUp(self):
        self.v = Path(MEDYA.name) / "x.mp4"
        self.v.touch()
        self.addCleanup(web.isler.clear)

    def test_bos_oneri_ve_elle_zaman_korunur(self):
        r = web._notlari_yaz(self.v, [{"at": "bir söz", "text": ""}, {"t": 12.5, "text": "a", "onay": True}])
        self.assertEqual(r, {"kaydedildi": 1, "onayli": 1})
        n = web.notlari_oku(self.v)
        self.assertEqual((n[0]["at"], n[1]["t"]), ("bir söz", 12.5))

    def test_kesimden_eski_notlu_video_guncel_sayilmaz(self):
        k, n = web.yan_dosya(self.v, ".kesik.mp4"), web.yan_dosya(self.v, ".notlu.mp4")
        k.touch(); n.touch()
        os.utime(k, (200, 200)); os.utime(n, (100, 100))
        self.assertFalse(web.notlu_guncel(self.v))
        os.utime(n, (300, 300))
        self.assertTrue(web.notlu_guncel(self.v))

    def test_ayni_videoda_ikinci_is_reddedilir(self):
        web.isler["a"] = {"durum": "calisiyor", "video": "x.mp4"}
        with self.assertRaises(HTTPException) as e:
            web.analiz({"video": "x.mp4"})
        self.assertEqual(e.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
