# -*- coding: utf-8 -*-
"""Çalıştırma (uygulama klasöründe):  .venv\\Scripts\\python -m unittest discover testler"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pymupdf  # noqa: E402

import isaret as I  # noqa: E402

ESER = {"baslik": "Enhancing the performance of integer models for long-term production planning",
        "doi": "10.17073/2500-0632-2023-09-156", "yazarlar": "Kürşat Hasözdemir; Selamet G. Erçelebi", "yil": 2024,
        "cilt": "9", "sayfa": "74-84"}
DOLGU = ("Open pit planning has been studied for decades and many authors proposed models for this problem. "
         "The present study extends those models and evaluates them on several case studies of different size. ") * 3
FONT = next((f for f in (r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf") if Path(f).exists()), None)


def pdf_yap(yol, sayfalar):
    """sayfalar: her sayfa, satır listesi; satır = metin ya da [(metin, üst simge mi), ...]"""
    d = pymupdf.open()
    for satirlar in sayfalar:
        s, y = d.new_page(), 60
        for satir in satirlar:
            x = 50
            for metin, ust in ([(satir, False)] if isinstance(satir, str) else satir):
                boy = 6 if ust else 10
                s.insert_text((x, y - (4 if ust else 0)), metin, fontsize=boy, fontname="f", fontfile=FONT)
                x += pymupdf.Font(fontfile=FONT).text_length(metin, boy)
            y += 14
    d.save(yol)
    d.close()


def sar(metin, n=90):
    out, s = [], ""
    for k in metin.split():
        if len(s) + len(k) > n:
            out.append(s)
            s = ""
        s += k + " "
    return out + [s]


def girdiler(bicim):
    L = []
    for i in range(1, 13):
        if i == 7:
            L += [bicim.format(i) + " Hasozdemir K., Erçelebi S.G. Enhancing the perfor-", "mance of integer models for long-term production planning.",
                  "Min. Sci. Technol. 2024, 9, 74–84."]
        else:
            L += [bicim.format(i) + f" Smith{'abcdefghijkl'[i - 1]} J., Doe A. Another unrelated study number {i} on haulage. Min. J. 20{i + 5:02d}, {i}, 1–9."]
    return L


class Isaretleme(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.k = Path(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def dene(self, sayfalar, eser=ESER, terim=("Hasözdemir",)):
        g, c = self.k / "g.pdf", self.k / "c.pdf"
        pdf_yap(g, sayfalar)
        once = g.read_bytes()
        r = I.isaretle(g, c, eser, list(terim))
        self.assertEqual(once, g.read_bytes(), "kaynak PDF değişmemeli")
        self.boyali = []
        if c.exists():
            with pymupdf.open(c) as d:
                self.boyali = [(p.number + 1, tuple(round(x, 2) for x in a.colors["stroke"]),
                                " ".join(p.get_text("text", clip=a.rect).split())) for p in d for a in p.annots()]
        return r

    def yesil(self):
        return [t for _, renk, t in self.boyali if renk == I.YESIL]

    def test_koseli_tekil_liste_aralik(self):
        r = self.dene([sar(DOLGU) + ["Earlier work [7] and [2, 7] and [5–9] matter, not [6] or [8–10], [17] or [3]."],
                       ["References"] + girdiler("[{}]")])
        self.assertEqual((r.durum, r.numara, r.stil, len(r.metin_ici)), ("tam", 7, "köşeli", 3))
        self.assertEqual(len(self.yesil()), 3)
        self.assertEqual([x["sayfa"] for x in r.kaynakca], [2])
        self.assertIn("mance of integer", r.kaynakca[0]["metin"])
        self.assertNotIn("unrelated", r.kaynakca[0]["metin"])

    def test_ieee_aralik(self):
        r = self.dene([["Several studies [5]–[9] and [1], [2] and [3] did so."], ["REFERENCES"] + girdiler("[{}]")])
        self.assertEqual(len(r.metin_ici), 1)

    def test_ust_simge(self):
        s = [[("Kürşat Smith", False), ("7", True), (" and Ali Doe", False), ("2", True)], "Abstract"] + sar(DOLGU) + [
            [("Planning was improved", False), ("7", True), (" while others", False), ("1,2", True), (" disagree", False), ("5–8", True)],
            [("The area is 40 m", False), ("7", True), (" and prior results", False), ("3", True), (" hold", False), ("4", True)]]
        r = self.dene([s, ["References"] + girdiler("{}.")])
        self.assertEqual((r.numara, r.stil, len(r.metin_ici)), (7, "üst simge", 2))

    def test_parantezli_numara_uyari_verir(self):
        r = self.dene([["As shown (7), and (1), and (2, 7), others (3) agree."], ["References"] + girdiler("{}.")])
        self.assertEqual((r.stil, len(r.metin_ici)), ("parantez", 2))
        self.assertTrue(any("denklem" in u for u in r.uyarilar))

    def test_yazar_yil(self):
        ref = ["Kaynaklar", "Hasanov A (2024) A totally different paper on blasting. Min J 3:1–9",
               "Hasozdemir K, Erçelebi SG (2024) Enhancing the performance of integer", "    models for long-term production planning. Min Sci 9:74–84",
               "Smith J (2020) Another paper. Min J 1:1–5"]
        r = self.dene([["Bu konu incelenmiştir (Hasozdemir ve Erçelebi, 2024).", "Hasozdemir & Ercelebi (2024) model önerdi.",
                        "Diğerleri (Smith 2020; Hasozdemir vd., 2024; Hasanov 2024).", "Hasozdemir (2019) ve Smith (2024) farklıdır.",
                        "Hasozdemir yöntemi, Smith 2024 tarafından eleştirildi."], ref])
        self.assertEqual((r.durum, r.stil, r.numara, len(r.metin_ici)), ("tam", "yazar-yıl", None, 3))
        self.assertNotIn("Hasanov", r.kaynakca[0]["metin"])

    def test_ilk_yazar_siz_degilseniz(self):
        e = {**ESER, "yazarlar": "Selamet G. Erçelebi; Kürşat Hasözdemir"}
        r = self.dene([["This was shown (Erçelebi and Hasözdemir 2024)."],
                       ["References", "Ercelebi SG, Hasozdemir K (2024) Enhancing the performance of integer models",
                        "for long-term production planning. Min Sci 9:74–84"]], e)
        self.assertEqual((r.durum, len(r.metin_ici)), ("tam", 1))

    def test_yil_harfi(self):
        ref = ["References", "Hasozdemir K, Erçelebi SG (2024a) Something else entirely about crushers. Min J 1:1–2",
               "Hasozdemir K, Erçelebi SG (2024b) Enhancing the performance of integer models for", "long-term production planning. Min Sci 9:74–84"]
        r = self.dene([["First (Hasozdemir and Erçelebi 2024a). Second (Hasozdemir and Erçelebi 2024b).",
                        "Both (Hasozdemir and Erçelebi 2024a, b)."], ref])
        self.assertEqual(len(r.metin_ici), 2)

    def test_iki_eseriniz_karismaz(self):
        L = girdiler("[{}]")
        L[1] = "[2] Hasozdemir K. A different paper by the same author on haul trucks. Min. J. 2021, 2, 1–9."
        r = self.dene([["One [2] and other [7] and third [1]."], ["References"] + L])
        self.assertEqual((r.numara, len(r.metin_ici)), (7, 1))
        self.assertIn("[7]", self.yesil()[0])

    def test_basliksiz_kunye(self):
        L = ["References"] + [f"[{i}] J. Smith, A. Doe, Min. J. {i} (20{i + 5:02d}) 1–9." for i in range(1, 7)] + [
            "[7] K. Hasozdemir, S.G. Erçelebi, Min. Sci. Technol. 9 (2024) 74–84."]
        r = self.dene([["Text [1], [2], [3–7]."], L])
        self.assertEqual((r.numara, len(r.metin_ici)), (7, 1))
        self.assertTrue(r.uyarilar)

    def test_bozuk_aksanlar_ve_kelime_siniri(self):
        r = self.dene([["Bas¸çetin and BAŞÇETİN and Bascetin, but Bascetinoglu is another."], ["References"] + girdiler("[{}]")],
                      terim=["Başçetin"])
        a = I.Akis(pymupdf.open(self.k / "g.pdf"))
        self.assertEqual(len(a.kelime_bul("Başçetin")), 3)
        self.assertEqual(r.anahtar["Başçetin"]["metin"], [1])

    def test_kaynakcada_yok(self):
        r = self.dene([["Text [1]."], ["References"] + girdiler("[{}]")],
                      {"baslik": "Completely different title about magnetic resonance of proteins", "doi": "10.1/xyz.123456"}, terim=[])
        self.assertEqual(r.durum, "yok")
        self.assertFalse((self.k / "c.pdf").exists())

    def test_kaynakcada_var_metinde_yok(self):
        r = self.dene([["Text [1], [2], [3]."], ["References"] + girdiler("[{}]")])
        self.assertEqual((r.durum, len(r.kaynakca)), ("kismi", 1))

    def test_taranmis_pdf(self):
        d = pymupdf.open()
        d.new_page().draw_rect((50, 50, 300, 300), fill=(0, 0, 0))
        d.save(self.k / "t.pdf")
        d.close()
        self.assertEqual(I.isaretle(self.k / "t.pdf", self.k / "c.pdf", ESER).durum, "taranmis")

    def test_pdf_olmayan_dosya(self):
        (self.k / "x.pdf").write_text("<html>login</html>")
        with self.assertRaises(I.PdfHatasi):
            I.isaretle(self.k / "x.pdf", self.k / "c.pdf", ESER)

    def test_donuk_sayfa(self):
        pdf_yap(self.k / "g.pdf", [["Text [7], [1], [2]."], ["References"] + girdiler("[{}]")])
        with pymupdf.open(self.k / "g.pdf") as d:
            d[0].set_rotation(90)
            d.save(self.k / "r.pdf")
        I.isaretle(self.k / "r.pdf", self.k / "c.pdf", ESER, [])
        with pymupdf.open(self.k / "c.pdf") as d:
            s = d[0]
            s.set_rotation(0)
            self.assertIn("[7]", s.get_text("text", clip=[a.rect for a in s.annots()][0]))

    def test_eslestirme(self):
        pdf_yap(self.k / "g.pdf", [["Digital twin dispatch for ore grade control in open pits", "https://doi.org/10.3390/mining6030051"]])
        K = [{"id": "A01", "doi": "10.3390/mining603005", "baslik": "x"}, {"id": "A02", "doi": "10.3390/mining6030051", "baslik": "y"},
             {"id": "A03", "doi": "10.3390/mining6030051", "baslik": "y"}]
        self.assertEqual([k["id"] for k in I.eslesenler(self.k / "g.pdf", K)], ["A02", "A03"])
        K = [{"id": "A04", "doi": "", "baslik": "Digital Twin Dispatch for Ore-Grade Control in Open Pits"}]
        self.assertEqual([k["id"] for k in I.eslesenler(self.k / "g.pdf", K)], ["A04"])

    def test_sayi_acma(self):
        self.assertEqual(I.sayilari_ac("3, 12-14"), {3, 12, 13, 14})
        self.assertEqual(I.sayilari_ac("12, p. 5"), {12})
        self.assertEqual(I.sayilari_ac("6978"), set(range(69, 79)))
        self.assertEqual(I.sayilari_ac("2023"), set())


if __name__ == "__main__":
    unittest.main()
