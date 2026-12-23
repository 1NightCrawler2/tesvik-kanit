# -*- coding: utf-8 -*-
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cekirdek as C  # noqa: E402
import puan as PU  # noqa: E402
from test_isaret import ESER, girdiler, pdf_yap  # noqa: E402


def eser(no, **ek):
    return {"openalex": f"W{no}", "doi": f"10.1234/abc{no}", "baslik": f"Title of the work number {no}", "yil": 2026, "kaynak": "", "issn": "",
            "yazarlar": "A B", "atif_sayisi": 1, "tur": "article", "_kimlik": [], **ek}


class Cekirdek(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.p = C.Proje(Path(self._t.name) / "2026_x")
        self.sonuc = {"yayinlar": [], "atiflar": [(eser(1, **{k: str(v) if k != "yil" else v for k, v in ESER.items()}, issn="0723-2632"), [
            eser(2, issn="1424-8220"),                                        # Sensors: SCIE
            eser(3, issn="2655-7215"),                                        # listede yok
            eser(4, issn="2655-7215"),
            eser(5, tur="preprint"),
            eser(6, _kimlik=[("K. Hasozdemir", "")]),                         # isim benzer
            eser(7, _kimlik=[("Mehmet Hasözdemir", "")], issn="1424-8220"),   # yalnız soyadı aynı
            eser(8, kendi_eseri=True)])]}
        C.kayitlari_projeye_isle(self.p, self.sonuc, "Kürşat Hasözdemir")
        self.a = {k["openalex"]: k for k in self.p.kalemler}

    def tearDown(self):
        self._t.cleanup()

    def test_orcid(self):
        self.assertEqual(C.orcid_temiz("https://orcid.org/0000-0002-1825-0097"), "0000-0002-1825-0097")
        for kotu in ("0000-0002-1825-0098", "", "abc"):
            with self.assertRaises(C.CekmeHatasi):
                C.orcid_temiz(kotu)

    def test_indeks_onerisi_ve_kapsam(self):
        self.assertEqual([self.a[f"W{i}"]["indeks"] for i in range(2, 9)],
                         ["WoS SCIE", "Bilinmiyor", "Bilinmiyor", "Kapsam dışı", "Kapsam dışı", "WoS SCIE", "Kapsam dışı"])
        self.assertNotIn("_kimlik", self.a["W2"])

    def test_indeks_dergiye_uygulanir_ve_yenilemede_korunur(self):
        self.assertEqual(self.p.indeks_ata(self.a["W3"], "WoS ESCI"), 2)
        self.p.kalem_sil(self.a["W2"]["id"])
        C.kayitlari_projeye_isle(self.p, self.sonuc, "Kürşat Hasözdemir")
        self.assertEqual(self.a["W4"]["indeks"], "WoS ESCI")
        self.assertFalse(any(k["openalex"] == "W2" for k in self.p.kalemler), "silinen kayıt geri gelmemeli")
        self.assertEqual(len({k["id"] for k in self.p.kalemler}), len(self.p.kalemler))

    def test_sci_atif_belgesi_eserin_indeksine_bagli(self):
        c, a = self.a["W1"], self.a["W2"]
        self.assertEqual((self.p.gerekli(c), self.p.gerekli(a)), (["WOS_ATIF_LISTE"], []))
        self.p.indeks_ata(c, "TR Dizin")
        self.assertEqual((self.p.gerekli(c), self.p.gerekli(a)), ([], ["ATIF_TAM_METIN", "ATIF_DERGI_INDEKS"]))

    def test_dergi_belgesi_ortak(self):
        x, y = self.a["W3"], self.a["W4"]
        f = Path(self._t.name) / "kurul.pdf"
        pdf_yap(f, [["Editorial Board"]])
        self.p.indeks_ata(x, "Scopus")
        self.p.dosya_ekle(x, "DERGI_KURUL", f, "https://dergi/kurul")
        self.assertNotIn(C.BELGE_TURLERI["DERGI_KURUL"], self.p.eksikler(y))
        self.p.dosya_ekle(x, "DERGI_ARSIV", f)
        self.assertTrue(any("bağlantısı eksik" in e for e in self.p.eksikler(y)))

    def test_pdf_yukle_isaretle_excel(self):
        x, f = self.a["W3"], Path(self._t.name) / "indirilen.pdf"
        pdf_yap(f, [["10.1234/abc3", "Some text [7] and [1] and [2]."], ["References"] + girdiler("[{}]")])
        self.assertEqual([k["openalex"] for k in C.I.eslesenler(f, self.p.kalemler)], ["W3"])
        b = self.p.atif_pdf_ekle(x, f, ["Hasözdemir"])
        self.assertEqual((b["durum"], b["rapor"]["numara"]), ("tam", 7))
        self.assertTrue((self.p.klasor / b["dosya"]).exists())
        self.p.atif_pdf_ekle(x, f, [])
        self.assertEqual(len([b for b in self.p.belgeler if b["tur"] == "ATIF_TAM_METIN"]), 1)
        yeniden = C.Proje(self.p.klasor)
        self.assertEqual(yeniden.belgeler, self.p.belgeler)
        import openpyxl
        ws = openpyxl.load_workbook(C.excel_yaz(self.p))["Belgeler"]
        self.assertEqual([ws.cell(2, 7).value, ws.cell(2, 8).value], ["1", "2"])

    def test_bulunamayan_atif_tamam_sayilmaz(self):
        x, f = self.a["W3"], Path(self._t.name) / "yanlis.pdf"
        pdf_yap(f, [["Bambaşka bir metin " * 8]] * 2)
        self.assertEqual(self.p.atif_pdf_ekle(x, f, [])["durum"], "yok")
        self.assertTrue(any("kontrol edilmeli" in e for e in self.p.eksikler(x)))

    def test_puan(self):
        r = PU.hesapla(self.p.kalemler)
        self.assertEqual(r["senaryo"]["Yalnız uygun görünenler"]["puan"], {"Atıf": 2.4})  # 2 SCI atıfı × 1,2


if __name__ == "__main__":
    unittest.main()
