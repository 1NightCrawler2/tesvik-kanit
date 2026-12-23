# -*- coding: utf-8 -*-
# Copyright (C) 2026 Kürşat Hasözdemir
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Atıf yapan makalenin PDF'inde atıfı bulup işaretleme.

Sıra önemlidir; tahmin yerine kaynakçadan gidilir:
  1) Kaynakça bölümü bulunur.
  2) Eseriniz kaynakçada DOI ile, yoksa başlıkla (yazım/satır sonu farklarına dayanıklı) aranır.
  3) Girdinin numarası ([17]) ya da yazar-yıl biçimi (Yilmaz ve Demir 2024) o girdiden okunur.
  4) Metin içindeki TÜM atıflar buna göre bulunur: [17], [3, 17], [15–18], [15]–[18], üst simge 17, (Yazar vd., 2024) …
  5) Anahtar kelimeler (adınız ve eklediğiniz terimler) ayrıca hem metinde hem kaynakçada aranır.

Renkler:  SARI = kaynakça girdisi · YEŞİL = metin içi atıf · MAVİ = anahtar kelime
Taranmış (görüntü) PDF'lerde metin katmanı olmadığı için çalışmaz; bu durum açıkça bildirilir.
"""
from __future__ import annotations

import bisect
import os
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

SARI, YESIL, MAVI = (1, 0.90, 0.15), (0.45, 0.95, 0.45), (0.60, 0.82, 1)

BASLIKLAR = {
    "references", "referencelist", "referencesandnotes", "bibliography", "literaturecited", "workscited", "literature",
    "kaynaklar", "kaynakca", "kaynaklarreferences", "referanslar", "yararlanilankaynaklar", "kaynaklardizini",
    "referencias", "referenciasbibliograficas", "bibliografia", "bibliographie", "literatur", "literaturverzeichnis",
    "daftarpustaka", "referensi", "adabiyotlar", "foydalanilganadabiyotlar", "riferimenti", "referinte", "literatura",
    "литература", "списоклитературы", "списокиспользованнойлитературы", "література",
    "списоклітератури", "списоквикористаноілітератури", "参考文献",
}
EK_BASLIK = re.compile(r"^(appendix|appendices|supplementary|ekler\b|ek [a-z0-9]\b|publisher'?s note|disclaimer|about the authors)")
BOLUM_ADI = re.compile(r"^\W*(\d+\.?\s*)?(abstract|a b s t r a c t|ozet|oz|introduction|giris|summary)\b")

_OZEL = {"ı": "i", "İ": "i", "ø": "o", "Ø": "o", "ł": "l", "Ł": "l", "đ": "d", "Đ": "d", "ß": "ss", "æ": "ae", "œ": "oe",
         "’": "'", "‘": "'", "–": "-", "—": "-", "‐": "-", "‑": "-", "‒": "-", "−": "-"}
_SIL = set("\u00ad\u200b\u200c\u200d\u2060\ufeff¸˘˙¨´`ˆ˜¯˛˝")
_UST = set("⁰¹²³⁴⁵⁶⁷⁸⁹")


def _katla(c: str) -> str:
    """Tek karakteri küçük harfe ve aksansız biçime indirger (ş→s, İ→i, –→-)."""
    if c in _SIL:
        return ""
    if c in _OZEL:
        return _OZEL[c]
    if c.isspace():
        return " "
    s = "".join(x for x in unicodedata.normalize("NFKD", c) if not unicodedata.combining(x)).lower()
    return "".join(_OZEL.get(x, x) for x in s)


def katla(metin: str) -> str:
    return "".join(_katla(c) for c in metin or "")


def oz(metin: str) -> str:
    """Yalnız harf ve rakam (başlık / DOI / isim karşılaştırması için)."""
    return "".join(c for c in katla(metin) if c.isalnum())


class PdfHatasi(Exception):
    pass


def _fitz():
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    return fitz


def pdf_ac(yol):
    try:
        d = _fitz().open(yol)
    except Exception as e:
        raise PdfHatasi("Dosya PDF olarak açılamadı. Bozuk olabilir ya da indirilen dosya aslında bir web sayfasıdır.") from e
    if not d.is_pdf:
        d.close()
        raise PdfHatasi("Bu dosya PDF değil.")
    if d.needs_pass:
        d.close()
        raise PdfHatasi("PDF parola korumalı; önce parolasını kaldırın.")
    return d


# --------------------------------------------------------------------------- #
#  Metin akışı: her harfin sayfadaki yeri bilinir
# --------------------------------------------------------------------------- #
class Akis:
    """F: katlanmış metin (satırlar '\\n' ile ayrılır, satır sonu tirelemesi birleştirilir); N: yalnız harf/rakam."""

    def __init__(self, doc, son_sayfa: int | None = None):
        fitz = _fitz()
        bayrak = fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_MEDIABOX_CLIP
        self.harf = []       # (karakter, sayfa, bbox, satır no, üst simge mi)
        self.satirlar = []   # {"sayfa","x0","y0","y1","f0","f1","yukseklik"}
        F, Fm = [], []
        self.donus = {}  # sayfa → özgün dönüş; koordinatlar dönüşsüz sayfaya göredir, kaydederken geri konur
        for sayfa in doc:
            if son_sayfa is not None and sayfa.number >= son_sayfa:
                break
            if sayfa.rotation:
                self.donus[sayfa.number] = sayfa.rotation
                sayfa.set_rotation(0)
            h = sayfa.rect.height or 1
            for blok in sayfa.get_text("rawdict", flags=bayrak)["blocks"]:
                for satir in blok.get("lines", []):
                    f0, no = len(F), len(self.satirlar)
                    for span in satir["spans"]:
                        ust = bool(span["flags"] & 1)
                        for ch in span["chars"]:
                            i = len(self.harf)
                            self.harf.append((ch["c"], sayfa.number, ch["bbox"], no, ust or ch["c"] in _UST))
                            for k in _katla(ch["c"]):
                                F.append(k)
                                Fm.append(i)
                    if len(F) == f0:
                        continue
                    x0, y0, x1, y1 = satir["bbox"]
                    self.satirlar.append({"sayfa": sayfa.number, "x0": x0, "y0": y0, "y1": y1, "f0": f0, "f1": len(F),
                                          "kenar": y1 < h * 0.09 or y0 > h * 0.92})
                    F.append("\n")
                    Fm.append(-1)
        self.F, self.Fm = "".join(F), Fm
        self._tireleri_birlestir()
        self.N = "".join(c for c in self.F if c.isalnum())
        self.Nm = [i for i, c in enumerate(self.F) if c.isalnum()]
        self._sf0 = [s["f0"] for s in self.satirlar]

    def _tireleri_birlestir(self):
        """'meth-\\nodology' → 'methodology' (rakam aralıkları korunur). Harf konumları bozulmaz."""
        sil = set()
        for m in re.finditer(r"([^\W\d_])(-\s*\n\s*)(?=[^\W\d_])", self.F):
            sil.update(range(m.start(2), m.end(2)))
        if not sil:
            return
        yeni = [0] * (len(self.F) + 1)
        n = 0
        for i in range(len(self.F)):
            yeni[i] = n
            n += i not in sil
        yeni[len(self.F)] = n
        self.Fm = [m for i, m in enumerate(self.Fm) if i not in sil]
        self.F = "".join(c for i, c in enumerate(self.F) if i not in sil)
        for s in self.satirlar:
            s["f0"], s["f1"] = yeni[s["f0"]], yeni[s["f1"]]

    def satir_no(self, f: int) -> int:
        return max(0, bisect.bisect_right(self._sf0, f) - 1)

    def sayfa(self, f: int) -> int:
        return self.satirlar[self.satir_no(f)]["sayfa"]

    def n_den_f(self, a: int, b: int) -> tuple[int, int]:
        return self.Nm[a], self.Nm[b - 1] + 1

    def f_den_n(self, f: int) -> int:
        return bisect.bisect_left(self.Nm, f)

    def dikdortgenler(self, a: int, b: int) -> dict[int, list[tuple]]:
        """F aralığı → sayfa başına satır satır dikdörtgenler."""
        gr = {}
        for i in {self.Fm[j] for j in range(a, min(b, len(self.Fm))) if self.Fm[j] >= 0}:
            c, sayfa, bb, no, _ = self.harf[i]
            if not c.isspace():
                gr.setdefault((sayfa, no), []).append(bb)
        out = {}
        for (sayfa, _), bbs in sorted(gr.items()):
            out.setdefault(sayfa, []).append((min(b[0] for b in bbs), min(b[1] for b in bbs),
                                              max(b[2] for b in bbs), max(b[3] for b in bbs)))
        return out

    def ozgun(self, a: int, b: int) -> str:
        """F aralığının PDF'teki özgün yazımı (raporda gösterilir)."""
        out, son = [], None
        for j in range(max(a, 0), min(b, len(self.Fm))):
            i = self.Fm[j]
            if i < 0:
                out.append(" ")
            elif i != son:
                out.append(self.harf[i][0])
                son = i
        return re.sub(r"\s+", " ", "".join(out)).replace("\u00ad", "").replace("\u200b", "").strip()

    def kelime_bul(self, terim: str) -> list[tuple[int, int]]:
        """Terimi aksan, boşluk ve satır sonu farklarından bağımsız arar; 'Kaya' 'Kayabaşı' içinde sayılmaz."""
        t, out, i = oz(terim), [], 0
        if len(t) < 2:
            return out
        while (i := self.N.find(t, i)) >= 0:
            a, b = self.n_den_f(i, i + len(t))
            if not (a > 0 and self.F[a - 1].isalpha()) and not (b < len(self.F) and self.F[b].isalpha()):
                out.append((a, b))
            i += len(t)
        return out


def _benzer_bul(N: str, aranan: str, k: int = 9) -> tuple[int, int, float] | None:
    """Başlığı küçük yazım farklarıyla bulur: ortak k-harflik parçaların aynı köşegende toplanması."""
    if len(aranan) < 3 * k:
        return None
    yer = {}
    for i in range(len(N) - k + 1):
        yer.setdefault(N[i:i + k], []).append(i)
    parca = len(aranan) - k + 1
    oy = Counter()
    for j in range(parca):
        for i in yer.get(aranan[j:j + k], ())[:50]:
            oy[(i - j) // 12] += 1
    if not oy:
        return None
    kova = max(oy, key=lambda q: oy[q] + oy.get(q + 1, 0))
    oran = (oy[kova] + oy.get(kova + 1, 0)) / parca
    bas = max(0, kova * 12)
    return bas, min(len(N), bas + len(aranan) + 12), oran


# --------------------------------------------------------------------------- #
#  Kaynakça bölümü ve eserin girdisi
# --------------------------------------------------------------------------- #
def kaynakca_bolgesi(a: Akis) -> tuple[int, int, bool]:
    """(başlangıç, bitiş, başlık bulundu mu)"""
    adaylar = []
    for s in a.satirlar:
        t = a.F[s["f0"]:s["f1"]]
        if len(t) < 70:
            o = re.sub(r"^\d+", "", "".join(c for c in t if c.isalnum()))
            if o in _BASLIK_OZ:
                adaylar.append((s["f1"], o))
    if not adaylar:
        return int(len(a.F) * 0.65), len(a.F), False
    bas, ad = adaylar[-1]
    for f, o in reversed(adaylar[:-1]):  # iki dilli kaynakça (ör. 'Список литературы' + 'References')
        if o != ad and f > len(a.F) * 0.35:
            bas = f
    son = len(a.F)
    for s in a.satirlar[a.satir_no(bas) + 1:]:
        if s["f1"] - s["f0"] < 70 and EK_BASLIK.match(a.F[s["f0"]:s["f1"]].strip()):
            son = s["f0"]
            break
    return bas, son, True


_BASLIK_OZ = {oz(b) for b in BASLIKLAR}


@dataclass
class Girdi:
    f0: int
    f1: int
    numara: int | None = None
    en_buyuk_no: int = 0
    koseli: bool = False
    nasil: str = ""


def _numara_zinciri(a: Akis, bas: int, son: int) -> list[tuple[int, int, bool]]:
    """Kaynakçada satır başındaki 1, 2, 3 … zinciri: [(numara, f, köşeli mi)]"""
    zincir, beklenen = [], None
    for s in a.satirlar[a.satir_no(bas):]:
        if s["f0"] < bas:
            continue
        if s["f0"] >= son:
            break
        if s["kenar"] and s["f1"] - s["f0"] < 8:
            continue  # sayfa numarası
        m = re.match(r"\s*([\[(]?)\s*(\d{1,3})\s*([\])]?\.?)(?=\s|$|[^\W\d])", a.F[s["f0"]:s["f1"]])
        if not m:
            continue
        n = int(m.group(2))
        if (beklenen is None and n <= 2) or (beklenen is not None and beklenen <= n <= beklenen + 1):
            zincir.append((n, s["f0"], m.group(1) == "["))
            beklenen = n + 1
    return zincir if len(zincir) >= 3 or (zincir and beklenen and len(zincir) == beklenen - 1) else []


def _soyadlar(yazarlar: str) -> list[list[str]]:
    """'Ayşe Yılmaz; A.B. Demir' → her yazar için olası soyadı parçaları (sondaki öncelikli)."""
    out = []
    for y in (yazarlar or "").split(";"):
        p = [x for x in re.split(r"[\s,.]+", katla(y)) if len(x) > 2]
        if p:
            out.append([p[-1]] + p[:-1])
    return out


def girdi_bul(a: Akis, eser: dict, bas: int, son: int) -> Girdi | None:
    n0, n1 = a.f_den_n(bas), a.f_den_n(son)
    NB = a.N[n0:n1]
    yer, nasil = None, ""
    doi = oz(eser.get("doi", ""))
    if len(doi) > 8:
        i = NB.find(doi)
        while i >= 0 and NB[i + len(doi):i + len(doi) + 1].isdigit():
            i = NB.find(doi, i + 1)
        if i >= 0:
            yer, nasil = (i, i + len(doi)), "DOI"
    basliklar = [eser.get("baslik", "")]
    ana = re.split(r"[:–—?]", basliklar[0])[0]
    if len(oz(ana)) >= 28 and ana != basliklar[0]:
        basliklar.append(ana)
    for b in basliklar:  # başlık her zaman denenir: girdinin sınırını DOI'den daha iyi verir
        t = oz(b)
        if len(t) < 12:
            continue
        i = NB.find(t)
        if i >= 0:
            yer, nasil = (i, i + len(t)), "başlık"
            break
        if yer is None and (r := _benzer_bul(NB, t)) and r[2] >= 0.6:
            yer, nasil = (r[0], r[1]), "benzer başlık"
            break
    zincir = _numara_zinciri(a, bas, son)
    if yer is None:  # başlık yazmayan dergiler: ilk yazar + yıl + cilt + ilk sayfa birlikte aranır
        yer = _kunyeyle_bul(a, eser, bas, son, n0)
        nasil = "yazar + yıl + sayfa"
        if yer is None:
            return None
    f0, f1 = a.n_den_f(n0 + yer[0], n0 + yer[1])
    if zincir:
        return _numarali_girdi(a, zincir, f0, f1, son, nasil)
    return _numarasiz_girdi(a, eser, f0, f1, bas, son, nasil)


def _kunyeyle_bul(a, eser, bas, son, n0):
    sy, yil = _soyadlar(eser.get("yazarlar", "")), str(eser.get("yil") or "")
    cilt, sayfa = str(eser.get("cilt") or ""), re.split(r"[-–]", str(eser.get("sayfa") or ""))[0].strip()
    if not (sy and yil and cilt and sayfa):
        return None
    for m in re.finditer(rf"\b{re.escape(sy[0][0])}\b", a.F[bas:son]):
        pencere = a.F[bas + m.start():min(son, bas + m.start() + 350)]
        if all(re.search(rf"(?<!\d){re.escape(katla(x))}(?!\d)", pencere) for x in (yil, cilt, sayfa)):
            p = a.f_den_n(bas + m.start()) - n0
            return p, p + len(sy[0][0])
    return None


def _numarali_girdi(a, zincir, f0, f1, son, nasil):
    k = max((i for i, z in enumerate(zincir) if z[1] <= f0), default=0)
    s_eser, s_no = a.satirlar[a.satir_no(f0)], a.satirlar[a.satir_no(zincir[k][1])]
    if s_no["sayfa"] == s_eser["sayfa"] and s_no["y0"] > s_eser["y1"] + 2:
        # numaralar ayrı bir sütun olarak saklanmış: aynı hizadaki / hemen üstteki numarayı al
        ayni = [(i, a.satirlar[a.satir_no(z[1])]) for i, z in enumerate(zincir)]
        ust = [(s["y0"], i) for i, s in ayni if s["sayfa"] == s_eser["sayfa"] and s["y0"] <= s_eser["y0"] + 4 and s["x0"] < s_eser["x0"]]
        if ust:
            k = max(ust)[1]
        satir = a.satirlar[a.satir_no(f0)]
        return Girdi(satir["f0"], max(f1, satir["f1"]), zincir[k][0], zincir[-1][0], zincir[k][2], nasil)
    bit = zincir[k + 1][1] if k + 1 < len(zincir) else min(son, a.satirlar[a.satir_no(f1)]["f1"])
    if bit - zincir[k][1] > 1200:  # zincir kopmuşsa bütün sayfayı boyama
        bit = a.satirlar[a.satir_no(f1)]["f1"]
    return Girdi(zincir[k][1], max(bit, f1), zincir[k][0], zincir[-1][0], zincir[k][2], nasil)


def _numarasiz_girdi(a, eser, f0, f1, bas, son, nasil):
    soyadlar = {p for y in _soyadlar(eser.get("yazarlar", "")) for p in y}
    ilk = a.satir_no(f0)
    basla = ilk
    for i in range(ilk, max(ilk - 8, -1), -1):
        s = a.satirlar[i]
        if s["f0"] < bas:
            break
        ilk_kelime = re.match(r"\W*([^\W\d_]+)", a.F[s["f0"]:s["f1"]])
        if ilk_kelime and (ilk_kelime.group(1) in soyadlar):
            basla = i
            break
    son_s = a.satir_no(max(f0, f1 - 1))
    asili = any(a.satirlar[i]["x0"] > a.satirlar[basla]["x0"] + 4 for i in range(basla + 1, min(basla + 3, len(a.satirlar)))
                if a.satirlar[i]["sayfa"] == a.satirlar[basla]["sayfa"])
    for i in range(son_s + 1, min(son_s + 5, len(a.satirlar))):
        s, t = a.satirlar[i], a.F[a.satirlar[i - 1]["f0"]:a.satirlar[i - 1]["f1"]].rstrip()
        if s["f0"] >= son or s["kenar"] or s["sayfa"] != a.satirlar[son_s]["sayfa"]:
            break
        if (asili and s["x0"] <= a.satirlar[basla]["x0"] + 3) or (not asili and t.endswith(".")):
            break
        son_s = i
    return Girdi(a.satirlar[basla]["f0"], a.satirlar[son_s]["f1"], nasil=nasil)


# --------------------------------------------------------------------------- #
#  Metin içi atıflar
# --------------------------------------------------------------------------- #
def sayilari_ac(grup: str) -> set[int]:
    """'3, 12–14' → {3, 12, 13, 14}; sayı olmayan parçalar (p. 5, bkz.) atlanır."""
    s = set()
    for p in re.split(r"[,;]", grup):
        p = re.sub(r"^\s*(see|e\.g\.|bkz\.?|cf\.?)\s*", "", p.strip())
        if m := re.fullmatch(r"(\d{1,3})\s*-+\s*(\d{1,3})", p):
            x, y = int(m.group(1)), int(m.group(2))
            if 0 < y - x < 100:
                s.update(range(x, y + 1))
        elif re.fullmatch(r"\d{1,3}", p):
            s.add(int(p))
        elif (m := re.fullmatch(r"(?!19|20)(\d\d)(\d\d)", p)) and m.group(1) < m.group(2):
            s.update(range(int(m.group(1)), int(m.group(2)) + 1))  # bazı PDF'lerde tire kaybolur: 69–78 → '6978'
    return s


def _numarali_atiflar(a: Akis, g: Girdi, govde) -> tuple[list[tuple[int, int]], str]:
    ust_sinir = max(g.en_buyuk_no, g.numara)

    def gecerli(s):
        return bool(s) and max(s) <= ust_sinir and min(s) > 0

    def topla(desen):
        say, out = 0, []
        for m in re.finditer(desen, a.F):
            if govde(m.start()) and gecerli(s := sayilari_ac(m.group(1))):
                say += 1
                if g.numara in s:
                    out.append((m.start(), m.end()))
        return say, out

    n_k, koseli = topla(r"\[([^\[\]]{1,90})\]")
    for m in re.finditer(r"\[(\d{1,3})\]\s*-\s*\[(\d{1,3})\]", a.F):  # IEEE: [10]–[14]
        if govde(m.start()) and int(m.group(1)) <= g.numara <= int(m.group(2)):
            koseli.append((m.start(), m.end()))
    n_u, ust = _ust_simge_atiflar(a, g, govde, gecerli)
    n_p, paren = topla(r"\(([\d,;\s-]{1,60})\)")
    if g.koseli or n_k >= 3 or (n_k and n_k >= n_u):
        return koseli, "köşeli"
    if n_u >= 3:
        return ust, "üst simge"
    if n_p >= 3:
        return paren, "parantez"
    return koseli or ust, "köşeli" if koseli else "üst simge" if ust else ""


_BIRIM = re.compile(r"(?:^|[\s\d/(·.])(?:[mckdµn]?m|k?g|s|h|ft|in|kn|mpa|kpa|r|x|n)$")


def _ust_simge_atiflar(a, g, govde, gecerli):
    on = next((s["f1"] for s in a.satirlar if BOLUM_ADI.match(a.F[s["f0"]:s["f1"]])), 0)  # yazar/kurum numaralarını atla
    say, out, j, L = 0, [], on, len(a.F)
    ust = lambda q: q < L and a.Fm[q] >= 0 and a.harf[a.Fm[q]][4] and a.F[q] in "0123456789,;- "
    while j < L:
        if not ust(j):
            j += 1
            continue
        k = j
        while ust(k):
            k += 1
        s = sayilari_ac(a.F[j:k])
        once = a.F[max(0, j - 8):j]
        if gecerli(s) and govde(j) and not _BIRIM.search(once) and not once[-1:].isdigit():
            say += 1
            if g.numara in s:
                out.append((j, k))
        j = k
    return say, out


_BAG = {"et", "al", "and", "ve", "vd", "ark", "arkadaslari", "digerleri", "und", "y", "e", "dan", "dkk", "i", "и", "та", "др", "ін",
        "in", "the", "work", "of", "by", "see", "also", "as"}


def _yazar_yil_atiflar(a: Akis, g: Girdi, eser: dict, govde) -> tuple[list[tuple[int, int]], str, str]:
    girdi = a.F[g.f0:g.f1]
    m = re.search(r"(?<!\d)((?:19|20)\d{2})([a-z]?)(?![\d])", girdi)
    yillar = [(m.group(1), m.group(2))] if m else []
    yil = str(eser.get("yil") or "")
    if yil and yil not in [y for y, _ in yillar] and yil in girdi:
        yillar.insert(0, (yil, ""))
    if not yillar:
        yillar = [(yil, "")] if yil else []
    yz = _soyadlar(eser.get("yazarlar", ""))
    kelimeler = set(re.findall(r"[^\W\d_]{2,}", girdi[:girdi.find(yillar[0][0]) if yillar and yillar[0][0] in girdi[:400] else 200]))
    ilk = re.match(r"\W*([^\W\d_]{3,}(?:-[^\W\d_]+)?)", girdi)
    adaylar = [p for p in (yz[0] if yz else []) if p in kelimeler or p in girdi[:200]][:2]
    if ilk and (not yz or any(ilk.group(1) in y for y in yz)):
        adaylar.insert(0, ilk.group(1))
    izinli = _BAG | kelimeler | {p for y in yz for p in y}
    out = []
    for sy in dict.fromkeys(adaylar):
        for y, harf in yillar:
            for m in re.finditer(rf"(?<![^\W\d_]){re.escape(sy)}(?![^\W\d_])([^;)]{{0,110}}?)(?<!\d){y}(?!\d)((?:[a-z](?![a-z]))?(?:\s*,\s*[a-z](?![a-z]))*)", a.F):
                if not govde(m.start()):
                    continue
                ara = set(re.findall(r"[^\W\d_]{3,}", m.group(1)))
                harfler = set(re.findall(r"[a-z]", m.group(2)))
                if ara - izinli or (harf and harfler and harf not in harfler):
                    continue
                bit = m.end()
                if a.F[bit:bit + 1] == ")" and "(" in m.group(1):
                    bit += 1
                out.append((m.start(), bit))
    ad = f"{adaylar[0]} {yillar[0][0]}{yillar[0][1]}" if adaylar and yillar else ""
    uyari = ""
    if adaylar and yillar and not yillar[0][1]:
        bolge = a.F[g.f0 - 20000 if g.f0 > 20000 else 0:]
        ayni = len(re.findall(rf"\n\W*{re.escape(adaylar[0])}\b[^\n]{{0,120}}\n?[^\n]{{0,60}}(?<!\d){yillar[0][0]}(?!\d)", bolge))
        if ayni > 1:
            uyari = "Kaynakçada aynı yazar ve yılla başka eser de var; metin içi atıfın sizin esere ait olduğunu kontrol edin."
    return sorted(set(out)), ad, uyari


# --------------------------------------------------------------------------- #
#  Ana işlev
# --------------------------------------------------------------------------- #
@dataclass
class Rapor:
    durum: str = "yok"                 # tam | kismi | yok | taranmis
    stil: str = ""                     # köşeli | üst simge | parantez | yazar-yıl
    numara: int | None = None
    nasil: str = ""                    # kaynakçada neyle bulundu
    kaynakca: list = field(default_factory=list)   # [{"sayfa", "metin"}]
    metin_ici: list = field(default_factory=list)
    anahtar: dict = field(default_factory=dict)    # {terim: {"metin": [s..], "kaynakca": [s..]}}
    uyarilar: list = field(default_factory=list)
    sayfa_sayisi: int = 0

    def sozluk(self) -> dict:
        return dict(self.__dict__)


def isaretle(girdi, cikti, eser: dict, terimler: list[str] | None = None) -> Rapor:
    """eser: atıf yapılan eseriniz {"baslik","doi","yazarlar","yil","cilt","sayfa"}. cikti'ya işaretli PDF yazar
    (hiçbir şey bulunamadıysa yazmaz). Girdi dosyası değiştirilmez."""
    doc = pdf_ac(girdi)
    try:
        a, r = Akis(doc), Rapor(sayfa_sayisi=len(doc))
        if len(a.N) < 60 * min(len(doc), 10):
            r.durum = "taranmis"
            r.uyarilar.append("PDF taranmış görüntü: içinde aranabilir metin yok. Yayıncının sitesindeki asıl PDF'i indirin.")
            return r
        bas, son, baslikli = kaynakca_bolgesi(a)
        if not baslikli:
            r.uyarilar.append("Kaynakça başlığı bulunamadı; son sayfalar kaynakça kabul edildi.")
        g = girdi_bul(a, eser, bas, son)
        if g is None and baslikli:  # kaynakça bölümü yanlış saptandıysa metnin ikinci yarısının tamamına bak
            g = girdi_bul(a, eser, int(len(a.F) * 0.4), len(a.F))
            if g:
                bas, son = min(bas, g.f0), max(son, g.f1)
        govde = lambda f: not (bas <= f < son)

        boya = []  # (f0, f1, renk, not)
        if g:
            r.nasil, r.numara = g.nasil, g.numara
            boya.append((g.f0, g.f1, SARI, "Kaynakça girdisi" + (f" [{g.numara}]" if g.numara else "")))
            r.kaynakca.append({"sayfa": a.sayfa(g.f0) + 1, "metin": a.ozgun(g.f0, g.f1)[:400]})
            if g.nasil in ("benzer başlık", "yazar + yıl + sayfa"):
                r.uyarilar.append(f"Kaynakça girdisi {g.nasil} ile bulundu; doğru eser olduğunu kontrol edin.")
            atif = []
            if g.numara:
                atif, r.stil = _numarali_atiflar(a, g, govde)
                if r.stil == "parantez" and atif:
                    r.uyarilar.append("Atıflar (12) biçiminde; denklem numaralarıyla karışabilir, işaretleri kontrol edin.")
            if not atif:
                yy, ad, uy = _yazar_yil_atiflar(a, g, eser, govde)
                if yy:
                    atif, r.stil = yy, "yazar-yıl"
                    if uy:
                        r.uyarilar.append(uy)
            for x, y in atif:
                boya.append((x, y, YESIL, "Metin içi atıf"))
                r.metin_ici.append({"sayfa": a.sayfa(x) + 1, "metin": _alinti(a, x, y)})
            r.metin_ici.sort(key=lambda z: z["sayfa"])

        ustluk = Counter(re.sub(r"\d", "", a.F[s["f0"]:s["f1"]]).strip() for s in a.satirlar if s["kenar"])
        for t in dict.fromkeys(x.strip() for x in terimler or [] if x.strip()):
            kayit = {"metin": [], "kaynakca": []}
            for x, y in a.kelime_bul(t):
                s = a.satirlar[a.satir_no(x)]
                if s["kenar"] and ustluk[re.sub(r"\d", "", a.F[s["f0"]:s["f1"]]).strip()] >= 3:
                    continue  # her sayfada yinelenen üst/alt bilgi
                kayit["metin" if govde(x) else "kaynakca"].append(s["sayfa"] + 1)
                if not any(p <= x < q for p, q, _, _ in boya):
                    boya.append((x, y, MAVI, f"Anahtar kelime: {t}"))
            r.anahtar[t] = {k: sorted(set(v)) for k, v in kayit.items()}

        r.durum = "tam" if r.kaynakca and r.metin_ici else "kismi" if r.kaynakca else "yok"
        if r.durum == "kismi":
            r.uyarilar.append("Eseriniz kaynakçada var ama metin içindeki atıf bulunamadı. PDF'te kendiniz bakıp işaretleyin.")
        elif r.durum == "yok":
            r.uyarilar.append("Eseriniz bu PDF'in kaynakçasında bulunamadı. Doğru makaleyi indirdiğinizden emin olun; "
                              "OpenAlex bazen hatalı atıf kaydı tutar.")
        if boya and cikti:
            _boya(doc, a, boya)
            _kaydet(doc, Path(cikti))
        return r
    finally:
        if not doc.is_closed:
            doc.close()


def _alinti(a: Akis, x: int, y: int) -> str:
    """Atıfın çevresinden, kelime ortasında kesilmeyen kısa alıntı."""
    sol, sag = max(0, x - 100), min(len(a.F), y + 50)
    while sol > 0 and not a.F[sol - 1].isspace() and sol < x:
        sol += 1
    while sag < len(a.F) and not a.F[sag].isspace() and sag > y:
        sag -= 1
    return ("… " if sol else "") + a.ozgun(sol, sag) + " …"


def _boya(doc, a: Akis, boya):
    fitz = _fitz()
    for x, y, renk, aciklama in boya:
        for no, rects in a.dikdortgenler(x, y).items():
            sayfa = doc[no]
            an = sayfa.add_highlight_annot([fitz.Rect(q) for q in rects])
            an.set_colors(stroke=renk)
            an.set_info(title="Teşvik Kanıt", content=aciklama)
            an.update()
    for no, aci in a.donus.items():
        doc[no].set_rotation(aci)


def _kaydet(doc, hedef: Path):
    gecici = hedef.with_name(hedef.stem + ".gecici.pdf")
    doc.save(gecici, garbage=3, deflate=True, encryption=_fitz().PDF_ENCRYPT_NONE)
    doc.close()  # Windows: önce kapat, sonra yer değiştir
    os.replace(gecici, hedef)


# --------------------------------------------------------------------------- #
#  Yüklenen PDF hangi kaydın?
# --------------------------------------------------------------------------- #
def eslesenler(pdf, kalemler: list[dict]) -> list[dict]:
    """PDF'in ilk iki sayfasındaki DOI'ye, yoksa başlığa göre eşleşen kayıtlar (aynı makale birden çok eserinize atıf yapabilir)."""
    doc = pdf_ac(pdf)
    try:
        a = Akis(doc, son_sayfa=2)
        ust = oz((doc.metadata or {}).get("subject", "") + " " + (doc.metadata or {}).get("title", ""))
    finally:
        doc.close()

    def doi_var(d):
        i = a.N.find(d)
        return (i >= 0 and not a.N[i + len(d):i + len(d) + 1].isdigit()) or (d in ust)

    bul = [k for k in kalemler if len(d := oz(k.get("doi", ""))) > 8 and doi_var(d)]
    if bul:  # sayfada başka bir DOI (ör. önerilen makale) de geçebilir: başlığı da tutan varsa onu seç
        basliklilar = [k for k in bul if oz(k.get("baslik", "")) and oz(k["baslik"]) in a.N]
        return basliklilar or bul
    out = []
    for k in kalemler:
        t = oz(k.get("baslik", ""))
        if len(t) >= 20 and (t in a.N or t in ust or ((r := _benzer_bul(a.N, t)) and r[2] >= 0.85)):
            out.append(k)
    return out
