# -*- coding: utf-8 -*-
# Copyright (C) 2026 Kürşat Hasözdemir
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Akademik Teşvik Kanıt Hazırlayıcı — çekirdek işlemler (arayüzden bağımsız).

  * ORCID → OpenAlex (+ Crossref) ile yayın ve atıf kayıtları
  * Dergi indeksi önerisi: TÜBİTAK UBYT listesi (ISSN ile); son söz kullanıcıda
  * Usul ve İlkeler'e göre her kayıt için gereken belgeler ve eksikler
  * Yüklenen PDF'leri doğru kayda bağlama, işaretleme ve klasörleme
  * Excel kanıt listesi
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import time
import urllib.parse
from pathlib import Path

import isaret as I

UYG = Path(__file__).resolve().parent


# --------------------------------------------------------------------------- #
#  Sabitler
# --------------------------------------------------------------------------- #
# Makale düzeyinde sınıflandırma: önce WoS Core Collection (edisyon), yoksa Scopus, yoksa TR Dizin.
INDEKSLER = ["Bilinmiyor", "WoS SCIE", "WoS SSCI", "WoS AHCI", "WoS ESCI", "Scopus", "TR Dizin", "Diğer", "Kapsam dışı"]
SCI_INDEKSLER = ("WoS SCIE", "WoS SSCI", "WoS AHCI")

# Belge türleri: kod -> açıklama
BELGE_TURLERI = {
    "TAM_METIN": "Makalenin PDF'i (cilt-sayı-sayfa görünür)",
    "WOS_MAKALE": "WoS makale kaydı",
    "WOS_DERGI": "Derginin WoS kaydı (MJL)",
    "WOS_QUARTILE": "Derginin çeyreklik dilimi (JCR)",
    "DERGI_ARSIV": "Dergi arşivi (son 5 yıl)",
    "DERGI_KURUL": "Derginin uluslararası yayın kurulu",
    "DERGI_HAKEM": "Derginin hakem süreci",
    "TRD_MAKALE": "Makalenin TR Dizin kaydı",
    "TRD_DERGI": "Derginin TR Dizin kaydı",
    "SCOPUS_MAKALE": "Makalenin Scopus kaydı",
    "SCOPUS_DERGI": "Derginin Scopus kaydı",
    "WOS_ATIF_LISTE": "Filtrelenmiş WoS atıf listesi",
    "WOS_ESCI_LISTE": "WoS atıf listesi (yalnız ESCI)",
    "ATIF_EKRAN": "Atıfın görüldüğü ekran",
    "ATIF_TAM_METIN": "Atıf yapan makale (işaretli PDF)",
    "ATIF_DERGI_INDEKS": "Atıf yapan derginin indeks kaydı",
    "BILDIRI_KITAP": "Bildiri kitabındaki tam metin",
    "BILDIRI_SERTIFIKA": "Katılım / sözlü sunum belgesi",
    "BILDIRI_KURUL": "Bilim kurulu sayfası",
    "BILDIRI_PROGRAM": "Etkinlik programı",
    "BILDIRI_ULUSLARARASI": "Uluslararası nitelik belgesi",
    "BILDIRI_FORM": "Tebliğ beyan formu (imzalı)",
    "DIGER": "Diğer",
}

# Kaynaklar: Akademik Teşvik Ödeneği 2026 Uygulama Usul ve İlkeleri (10.12.2026) +
# İTÜ komisyon yardım dokümanı (Aralık 2026). Link gerektiren belgeler LINKLI kümesinde.
LINKLI = {"WOS_MAKALE", "WOS_DERGI", "WOS_QUARTILE", "DERGI_ARSIV", "DERGI_KURUL", "DERGI_HAKEM",
          "TRD_MAKALE", "TRD_DERGI", "SCOPUS_MAKALE", "SCOPUS_DERGI", "WOS_ATIF_LISTE",
          "WOS_ESCI_LISTE", "ATIF_EKRAN", "ATIF_DERGI_INDEKS", "BILDIRI_KURUL", "BILDIRI_PROGRAM",
          "BILDIRI_ULUSLARARASI"}

# Belgesi eserin WoS atıf listesi olan atıflarda, o liste yüklenene kadar görünen eksik
WOS_BEKLIYOR = "Eserinizin WoS atıf listesi"

# Mühendislikte alan indeksi yok: SCIE/SSCI/AHCI ve TR Dizin dışındaki her dergi (ESCI, Scopus…)
# Usul ve İlkeler'e göre "Diğer uluslararası hakemli dergi" koşullarını belgelemek zorunda.
DIGER_ULUSLARARASI = ["DERGI_ARSIV", "DERGI_KURUL", "DERGI_HAKEM"]


def ind_norm(ind: str) -> str:
    return ind or "Bilinmiyor"


def sci_mi(ind: str) -> bool:
    return ind_norm(ind) in SCI_INDEKSLER


def esci_mi(ind: str) -> bool:
    return ind_norm(ind) == "WoS ESCI"


def diger_uluslararasi_mi(ind: str) -> bool:
    return ind_norm(ind) in ("WoS ESCI", "Scopus", "Diğer")


def _wos_ta_mi(ind: str) -> bool:
    return sci_mi(ind) or esci_mi(ind)


# Aynı dergi için bir kez yüklenmesi yeten belgeler
DERGI_BELGELERI = {"WOS_DERGI", "WOS_QUARTILE", "DERGI_ARSIV", "DERGI_KURUL", "DERGI_HAKEM", "TRD_DERGI", "SCOPUS_DERGI",
                   "ATIF_DERGI_INDEKS"}


def yoksis_secimi(kalem: dict) -> str:
    ind = ind_norm(kalem.get("indeks"))
    if kalem.get("kategori") not in ("Yayın", "Atıf"):
        return ""
    if sci_mi(ind):
        return "SCI / SCI-Expanded / SSCI / AHCI"
    if ind == "TR Dizin":
        return "TR Dizin (ULAKBİM)"
    if ind == "Bilinmiyor":
        return "? (indeks belirlenemedi)"
    if ind == "Kapsam dışı":
        return "Beyan etmeyin (kapsam dışı)"
    return f"Diğer İndeks ({ind}) → diğer uluslararası hakemli"


# --------------------------------------------------------------------------- #
#  Proje (kayitlar.json)
# --------------------------------------------------------------------------- #
def kisa_ad(metin: str, n: int = 40) -> str:
    tr = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    s = re.sub(r"[^A-Za-z0-9]+", "_", (metin or "").translate(tr)).strip("_")
    return s[:n].rstrip("_") or "kalem"


def issnler(k: dict) -> set[str]:
    return {x.upper() for x in re.findall(r"\d{4}-\d{3}[\dXx]", k.get("issn") or "")}


def ayni_dergi(a: dict, b: dict) -> bool:
    x, y = issnler(a), issnler(b)
    return bool(x & y) if x and y else bool(I.oz(a.get("kaynak", ""))) and I.oz(a["kaynak"]) == I.oz(b.get("kaynak", ""))


class Proje:
    """Bir araştırmacının bir yılı. Her ORCID + yıl ayrı klasörde durur; kayıtlar karışmaz."""

    def __init__(self, klasor: Path):
        self.klasor = Path(klasor)
        self.dosya = self.klasor / "kayitlar.json"
        self.veri = {"kalemler": [], "belgeler": [], "silinen": []}
        if self.dosya.exists():
            self.veri.update(json.loads(self.dosya.read_text(encoding="utf-8")))

    @property
    def kalemler(self):
        return self.veri["kalemler"]

    @property
    def belgeler(self):
        return self.veri["belgeler"]

    def kaydet(self):
        self.klasor.mkdir(parents=True, exist_ok=True)
        gecici = self.dosya.with_suffix(".gecici")
        gecici.write_text(json.dumps(self.veri, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(gecici, self.dosya)

    def kalem(self, kid):
        return next((k for k in self.kalemler if k["id"] == kid), None)

    def yeni_id(self, onek):
        nums = [int(k["id"][1:]) for k in self.kalemler if k["id"].startswith(onek) and k["id"][1:].isdigit()]
        return f"{onek}{(max(nums) + 1 if nums else 1):02d}"

    def kalem_klasoru(self, kalem):
        alt = {"Yayın": "01_Yayinlar", "Atıf alan eser": "02_WoS_atif_listeleri",
               "Atıf": "03_Atiflar", "Bildiri": "04_Bildiriler"}.get(kalem["kategori"], "05_Diger")
        p = self.klasor / alt / f"{kalem['id']}_{kisa_ad(kalem.get('baslik', ''))}"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def kalem_ekle(self, kalem: dict, anahtar: str | None = None):
        """Aynı kayıt (DOI/OpenAlex id) ikinci kez eklenmez; güncellenir, kullanıcının seçimleri korunur."""
        if anahtar:
            for k in self.kalemler:
                if k.get("anahtar") == anahtar and k["kategori"] == kalem["kategori"]:
                    for alan, deger in kalem.items():
                        if alan not in ("id", "indeks", "indeks_kaynak", "q", "kapsam_notu") and deger not in (None, ""):
                            k[alan] = deger
                    return k
        onek = {"Yayın": "Y", "Atıf alan eser": "C", "Atıf": "A", "Bildiri": "B"}.get(kalem["kategori"], "D")
        kalem = {"indeks": "Bilinmiyor", **kalem, "id": self.yeni_id(onek), "anahtar": anahtar}
        self.kalemler.append(kalem)
        return kalem

    def kalem_sil(self, kid):
        """Listeden çıkarır (dosyalar durur); kayıtlar yenilenince geri gelmez."""
        k = self.kalem(kid)
        if k:
            if k.get("anahtar"):
                self.veri["silinen"].append([k["kategori"], k["anahtar"]])
            self.veri["kalemler"] = [x for x in self.kalemler if x["id"] != kid]
            self.kaydet()

    # -- indeks --
    def indeks_ata(self, k: dict, ind: str) -> int:
        """Kullanıcının seçimi, aynı dergideki bütün kayıtlara uygulanır. Etkilenen kayıt sayısını döndürür."""
        hedef = [k] if "Kapsam dışı" in (ind, k.get("indeks")) else [
            x for x in self.kalemler if x is k or (x.get("indeks") != "Kapsam dışı" and x["kategori"] != "Bildiri" and ayni_dergi(x, k))]
        for x in hedef:
            x["indeks"], x["indeks_kaynak"] = ind, "elle"
        self.kaydet()
        return len(hedef)

    # -- belgeler --
    def gerekli(self, k: dict) -> list[str]:
        kat, ind = k.get("kategori"), ind_norm(k.get("indeks"))
        if ind == "Kapsam dışı":
            return []
        if kat == "Yayın":
            if sci_mi(ind):  # Usul 5.(3).4.a i–iv
                return ["TAM_METIN", "WOS_MAKALE", "WOS_DERGI", "WOS_QUARTILE"]
            if esci_mi(ind):  # SCIE değil → diğer uluslararası hakemli (Usul 5.(3).4.c)
                return ["TAM_METIN", "WOS_MAKALE", "WOS_DERGI"] + DIGER_ULUSLARARASI
            if ind == "Scopus":
                return ["TAM_METIN", "SCOPUS_MAKALE", "SCOPUS_DERGI"] + DIGER_ULUSLARARASI
            if ind == "TR Dizin":  # Usul 5.(3).4.d
                return ["TAM_METIN", "TRD_MAKALE", "TRD_DERGI"]
            return ["TAM_METIN"] + (DIGER_ULUSLARARASI if ind == "Diğer" else [])
        if kat == "Atıf alan eser":
            if ind not in ("Bilinmiyor",) and not _wos_ta_mi(ind):
                return []  # eser WoS'ta değil: WoS atıf listesi alınamaz, atıflar tek tek belgelenir
            yapan = [ind_norm(x.get("indeks")) for x in self.kalemler if x["kategori"] == "Atıf" and x.get("atif_alan") == k["id"]]
            return (["WOS_ATIF_LISTE"] if any(sci_mi(i) or i == "Bilinmiyor" for i in yapan) else []) + (
                ["WOS_ESCI_LISTE"] if any(esci_mi(i) for i in yapan) else [])
        if kat == "Atıf":
            if sci_mi(ind):
                alan = self.kalem(k.get("atif_alan")) or {}
                if ind_norm(alan.get("indeks")) == "Bilinmiyor" or _wos_ta_mi(alan.get("indeks", "")):
                    return []  # eserin filtreli WoS atıf listesiyle belgelenir (Usul 5.(7).2)
                return ["ATIF_TAM_METIN", "ATIF_DERGI_INDEKS"]  # eser WoS'ta değil, atıf yapan SCI dergide (yardım dok. s. 11–12)
            if ind == "TR Dizin":  # Usul 5.(7).4
                return ["ATIF_TAM_METIN", "ATIF_EKRAN", "TRD_DERGI"]
            return ["ATIF_TAM_METIN", "ATIF_EKRAN", "ATIF_DERGI_INDEKS"] + (DIGER_ULUSLARARASI if diger_uluslararasi_mi(ind) else [])
        if kat == "Bildiri":  # Usul 5.(8) + 6.(8)
            return ["BILDIRI_KITAP", "BILDIRI_SERTIFIKA", "BILDIRI_KURUL", "BILDIRI_PROGRAM", "BILDIRI_ULUSLARARASI", "BILDIRI_FORM"]
        return []

    def wos_listesiyle(self, k: dict) -> bool:
        """Bu atıf ayrı belgeyle değil, eserin filtrelenmiş WoS atıf listesiyle mi kanıtlanıyor?"""
        return k["kategori"] == "Atıf" and sci_mi(k.get("indeks")) and not self.gerekli(k) and self.kalem(k.get("atif_alan")) is not None

    def belgeleri(self, k: dict, tur: str) -> list[dict]:
        """Kaydın bu türdeki belgeleri; dergi belgeleri aynı derginin başka kaydından da sayılır."""
        out = [b for b in self.belgeler if b["kalem"] == k["id"] and b["tur"] == tur]
        if not out and tur in DERGI_BELGELERI:
            for b in self.belgeler:
                if b["tur"] == tur and (x := self.kalem(b["kalem"])) and ayni_dergi(x, k):
                    out.append(b)
        return out

    def eksikler(self, k: dict) -> list[str]:
        out = []
        if k["kategori"] in ("Yayın", "Atıf") and ind_norm(k.get("indeks")) == "Bilinmiyor":
            out.append("Derginin indeksi seçilmedi")
        if self.wos_listesiyle(k) and WOS_BEKLIYOR not in out and any(
                e.startswith(BELGE_TURLERI["WOS_ATIF_LISTE"]) for e in self.eksikler(self.kalem(k["atif_alan"]))):
            out.append(WOS_BEKLIYOR)
        for tur in self.gerekli(k):
            bs = self.belgeleri(k, tur)
            if not any(b.get("dosya") for b in bs):
                out.append(BELGE_TURLERI[tur])
            elif tur in LINKLI and not any(b.get("link") for b in bs):
                out.append(BELGE_TURLERI[tur] + " — bağlantısı eksik")
            elif tur == "ATIF_TAM_METIN" and bs[-1].get("durum") not in ("tam", "onaylandi"):
                out.append(BELGE_TURLERI[tur] + " — işaretler kontrol edilmeli")
        return out

    def _hedef(self, k, tur, uzanti):
        kok = self.kalem_klasoru(k)
        for n in range(1, 1000):
            y = kok / f"{k['id']}_{tur}{'' if n == 1 else f'_{n}'}{uzanti}"
            if not y.exists():
                return y

    def belge_yaz(self, k, tur, dosya: Path, link="", **ek) -> dict:
        b = {"kalem": k["id"], "tur": tur, "dosya": str(Path(dosya).relative_to(self.klasor)), "link": link or "",
             "tarih": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), **ek}
        self.belgeler.append(b)
        self.kaydet()
        return b

    def dosya_ekle(self, k, tur, kaynak: Path, link="") -> dict:
        hedef = self._hedef(k, tur, Path(kaynak).suffix.lower())
        shutil.copy2(kaynak, hedef)
        return self.belge_yaz(k, tur, hedef, link)

    def belge_sil(self, b: dict):
        """Belgeyi kayıttan çıkarır; dosya klasörde kalır."""
        self.veri["belgeler"] = [x for x in self.belgeler if x is not b]
        self.kaydet()

    def atif_pdf_ekle(self, k: dict, pdf: Path, terimler: list[str]) -> dict:
        """Atıf yapan makaleyi işaretleyip kaydın kanıtı olarak saklar; eskisinin yerine geçer. Sonuç belge["rapor"]da."""
        eser = self.kalem(k.get("atif_alan")) or {"baslik": k.get("atif_alan_baslik", "")}
        hedef = self._hedef(k, "ATIF_TAM_METIN", ".pdf")
        r = I.isaretle(pdf, hedef, eser, terimler)
        if not hedef.exists():
            shutil.copy2(pdf, hedef)
        self.veri["belgeler"] = [b for b in self.belgeler if not (b["kalem"] == k["id"] and b["tur"] == "ATIF_TAM_METIN")]
        return self.belge_yaz(k, "ATIF_TAM_METIN", hedef, f"https://doi.org/{k['doi']}" if k.get("doi") else "",
                              durum=r.durum, rapor=r.sozluk())


# --------------------------------------------------------------------------- #
#  Dergi indeksi önerisi (ISSN → TÜBİTAK UBYT listesi)
# --------------------------------------------------------------------------- #
DERGI_LISTESI = UYG / "veri" / "dergi_listesi.csv"
_dergiler: dict[str, str] | None = None


def indeks_oner(k: dict) -> str:
    """Listede yoksa 'Bilinmiyor' döner: listede olmamak, WoS'ta taranmadığı anlamına GELMEZ."""
    global _dergiler
    if _dergiler is None:
        _dergiler = {}
        if DERGI_LISTESI.exists():
            for satir in DERGI_LISTESI.read_text(encoding="utf-8").splitlines():
                if satir and not satir.startswith("#"):
                    i, e = satir.split(",", 1)
                    _dergiler[i] = e
    eds = {e for i in issnler(k) for e in _dergiler.get(i, "").split("+") if e}
    for e, ad in (("SCIE", "WoS SCIE"), ("SSCI", "WoS SSCI"), ("AHCI", "WoS AHCI"), ("SCOPUS", "Scopus")):
        if e in eds:
            return ad
    return "Bilinmiyor"


# --------------------------------------------------------------------------- #
#  Kayıt çekme: OpenAlex + Crossref
# --------------------------------------------------------------------------- #
OPENALEX = "https://api.openalex.org"
CROSSREF = "https://api.crossref.org"


class CekmeHatasi(Exception):
    pass


class SinirHatasi(CekmeHatasi):
    """OpenAlex anahtarsız sorguları ağ (IP) başına günlük sınırlar; kampüste bu sınır ortak kullanılır."""


OPENALEX_ANAHTAR = ""  # isteğe bağlı; arayüz ayarlardan doldurur


def orcid_temiz(metin: str) -> str:
    """ORCID'i ayıklar ve denetim basamağını doğrular; geçersizse CekmeHatasi."""
    m = re.search(r"(\d{4})-?(\d{4})-?(\d{4})-?(\d{3}[\dXx])", metin or "")
    if m:
        n = "".join(m.groups()).upper()
        t = 0
        for c in n[:15]:
            t = (t + int(c)) * 2
        if "0123456789X"[(12 - t % 11) % 11] == n[15]:
            return "-".join(n[i:i + 4] for i in range(0, 16, 4))
    raise CekmeHatasi("ORCID geçersiz. Örnek biçim: 0000-0002-1825-0097")


def _get(url, params=None):
    import requests
    if OPENALEX_ANAHTAR and url.startswith(OPENALEX):
        params = {**(params or {}), "api_key": OPENALEX_ANAHTAR}
    for deneme in range(4):
        try:
            r = requests.get(url, params=params, headers={"User-Agent": "tesvik-kanit/2.0"}, timeout=40)
        except requests.RequestException as e:
            raise CekmeHatasi("İnternet bağlantısı kurulamadı ya da sunucu yanıt vermedi. Biraz sonra yeniden deneyin.") from e
        if r.status_code != 429 or url.startswith(OPENALEX) or deneme == 3:
            break
        bekle = r.headers.get("Retry-After", "")
        time.sleep(min(int(bekle), 10) if bekle.isdigit() else 2 * (deneme + 1))  # Crossref: art arda istek sınırı
    if r.status_code == 404:
        raise CekmeHatasi("Kayıt bulunamadı.")
    if r.status_code in (401, 403, 429) and url.startswith(OPENALEX):
        raise SinirHatasi("OpenAlex bu ağın günlük ücretsiz sorgu sınırına ulaştığını bildirdi. Yarın ya da başka bir ağdan "
                          "(ör. telefon bağlantısı) yeniden deneyin ya da ücretsiz bir OpenAlex anahtarı girin.")
    if r.status_code != 200:
        raise CekmeHatasi(f"Sunucu hatası ({r.status_code}). Biraz sonra yeniden deneyin.")
    return r.json()


def _openalex_hepsi(filtre, select=None):
    out = []
    for sayfa in range(1, 51):  # OpenAlex sayfa numarasıyla en çok 10.000 kayıt verir
        j = _get(f"{OPENALEX}/works", {"filter": filtre, "per-page": 200, "page": sayfa, **({"select": select} if select else {})})
        out += j.get("results", [])
        if len(out) >= j.get("meta", {}).get("count", 0) or not j.get("results"):
            break
    return out


def atif_yapanlar(idler: list[str], yil: int, select: str) -> dict[str, list[dict]]:
    """{eser id: [atıf yapan ham kayıt]} — sorgu sınırını korumak için 50 eser tek istekte sorulur."""
    out = {}
    for i in range(0, len(idler), 50):
        grup = idler[i:i + 50]
        for w in _openalex_hepsi(f"cites:{'|'.join(grup)},publication_year:{yil}", select + ",referenced_works"):
            for ref in {x.rsplit("/", 1)[-1] for x in w.get("referenced_works") or []} & set(grup):
                out.setdefault(ref, []).append(w)
    return out


def arastirmaci(orcid: str) -> dict:
    """{'ad', 'kurum'} — ORCID'in OpenAlex'teki kaydı."""
    try:
        j = _get(f"{OPENALEX}/authors/orcid:{orcid}")
    except CekmeHatasi as e:
        if "bulunamadı" in str(e):
            raise CekmeHatasi("Bu ORCID OpenAlex'te bulunamadı. ORCID profilinizde yayınlarınızın herkese açık olduğunu kontrol edin.") from e
        raise
    return {"ad": j.get("display_name") or "", "kurum": ((j.get("last_known_institutions") or [{}])[0] or {}).get("display_name") or ""}


def doi_temiz(doi):
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", (doi or "").strip(), flags=re.I).lower()


def openalex_normalize(w: dict, orcid: str = "") -> dict:
    loc = w.get("primary_location") or {}
    src = loc.get("source") or {}
    b = w.get("biblio") or {}
    yazarlar, orcidler, kurumlar, kimlik = [], [], [], []
    for a in w.get("authorships", []) or []:
        au = a.get("author") or {}
        yazarlar.append(au.get("display_name") or "")
        kimlik.append((yazarlar[-1], (au.get("orcid") or "").rsplit("/", 1)[-1]))
        if au.get("orcid"):
            orcidler.append(au["orcid"].rsplit("/", 1)[-1])
            if orcid and au["orcid"].endswith(orcid):
                kurumlar = [i.get("display_name", "") for i in a.get("institutions") or []]
    return {
        "openalex": (w.get("id") or "").rsplit("/", 1)[-1],
        "doi": doi_temiz(w.get("doi")),
        "baslik": w.get("display_name") or w.get("title") or "",
        "yil": w.get("publication_year"),
        "tarih": w.get("publication_date") or "",
        "kaynak": src.get("display_name") or "",
        "issn": ", ".join(src.get("issn") or ([src["issn_l"]] if src.get("issn_l") else [])),
        "kaynak_turu": src.get("type") or "",
        "tur": w.get("type") or "",
        "tur_ham": loc.get("raw_type") or "",
        "cilt": b.get("volume") or "",
        "sayi": b.get("issue") or "",
        "sayfa": "-".join(x for x in [b.get("first_page"), b.get("last_page")] if x),
        "yazarlar": "; ".join(yazarlar),
        "yazar_sayisi": len(yazarlar),
        "kendi_eseri": bool(orcid and orcid in orcidler),
        "kurumlarim": "; ".join(kurumlar),
        "_kimlik": kimlik,
        "atif_sayisi": w.get("cited_by_count", 0),
        "oa_pdf": ((w.get("best_oa_location") or {}).get("pdf_url") or ""),
        "oa_url": ((w.get("open_access") or {}).get("oa_url") or ""),
    }


def crossref_tamamla(eserler: list[dict]):
    """Cilt/sayı/sayfa ve sayı yılını Crossref'ten tamamlar (40 DOI tek istekte). Crossref yanıt vermezse OpenAlex künyesi kalır."""
    doili = {e["doi"]: e for e in eserler if e.get("doi") and "," not in e["doi"]}
    dler = list(doili)
    for i in range(0, len(dler), 40):
        try:
            j = _get(f"{CROSSREF}/works", {"filter": ",".join(f"doi:{d}" for d in dler[i:i + 40]), "rows": 40})
        except CekmeHatasi:
            for d in dler[i:i + 40]:
                doili[d]["kunye_dogrulanamadi"] = True
            continue
        for m in j["message"]["items"]:
            k = doili.get(m.get("DOI", "").lower())
            if not k:
                continue
            k["kunye_dogrulanamadi"] = False
            ji = (m.get("journal-issue") or {}).get("published-print") or (m.get("journal-issue") or {}).get("published-online") or {}
            yil = ((m.get("published-print") or ji).get("date-parts") or [[None]])[0][0]
            kunye_guncelle(k, "Crossref", m.get("volume", ""), m.get("issue", ""), m.get("page", "") or m.get("article-number", ""), yil)
            if not k.get("issn") and m.get("ISSN"):
                k["issn"] = ", ".join(m["ISSN"])


KUNYE_ONCELIK = {"Crossref": 1, "OpenAlex": 0}


def kunye_guncelle(k: dict, kaynak: str, cilt="", sayi="", sayfa="", yil=None) -> bool:
    """Cilt/sayı/sayfa/yılı öncelik sırasına göre günceller: Crossref > OpenAlex.
    Daha düşük öncelikli kaynak yalnız boş alanları doldurur."""
    if not (cilt or sayi or sayfa or yil):
        return False
    ustun = KUNYE_ONCELIK.get(kaynak, 0) >= KUNYE_ONCELIK.get(k.get("kunye_kaynagi") or "OpenAlex", 0)
    degisti = False
    for alan, v in (("cilt", cilt), ("sayi", sayi), ("sayfa", sayfa)):
        v = str(v or "").strip()
        if v and (ustun or not k.get(alan)) and k.get(alan) != v:
            k[alan], degisti = v, True
    if yil and (ustun or not k.get("sayi_yili")):
        k["sayi_yili"] = int(yil)
    if ustun:
        k["kunye_kaynagi"] = kaynak
    k.setdefault("kunye_kaynaklari", {})[kaynak] = {"cilt": cilt, "sayi": sayi, "sayfa": sayfa, "yil": yil}
    return degisti


def uygunluk(k: dict, yil: int) -> str:
    """Usul ve İlkeler 6.(3).3: 'Cilt, sayı atanmamış makaleler için başvuru kabul edilmez.'
    5.(3).4.a.i: early-access makaleler desteklenmez. Künye kaynağı belirtilir."""
    if k.get("kunye_dogrulanamadi") and not (k.get("cilt") and k.get("sayfa")):
        return "Cilt ve sayı bilgisi alınamadı (Crossref yanıt vermedi). Kayıtları yenileyin ya da makalenin sayfasından kontrol edin."
    notlar = []
    if not k.get("cilt"):
        notlar.append("Cilt numarası görünmüyor. Makale erken görünümdeyse bu yıl kabul edilmez (Usul 6.(3).3)")
    elif not k.get("sayi"):
        notlar.append("Sayı numarası görünmüyor. Derginin sayısız yayımlandığını kontrol edin")
    if not k.get("sayfa"):
        notlar.append("Sayfa ya da makale numarası görünmüyor")
    elif re.fullmatch(r"1-\d{1,2}", k["sayfa"]) and not k.get("sayi"):
        notlar.append("Sayfa aralığı 1'den başlıyor; bu, erken görünüm belirtisi olabilir")
    if k.get("sayi_yili") and int(k["sayi_yili"]) != int(yil):
        notlar.append(f"Sayının yılı {k['sayi_yili']}, başvuru yılı {yil}")
    return ". ".join(notlar) + "." if notlar else "Uygun görünüyor: cilt, sayı ve sayfa bilgisi tam."


def kayitlari_cek(orcid: str, yil: int, log=print) -> dict:
    """{'yayinlar': [...], 'atiflar': [(atıf alan eser, [atıf yapan, ...]), ...]}"""
    sec = ("id,doi,display_name,publication_year,publication_date,primary_location,biblio,type,authorships,"
           "cited_by_count,best_oa_location,open_access")
    log("Yayınlarınız getiriliyor…")
    eserler = [openalex_normalize(w, orcid) for w in _openalex_hepsi(f"author.orcid:{orcid}", sec)]
    if not eserler:
        raise CekmeHatasi("Bu ORCID'e bağlı yayın bulunamadı.")
    aday = [e for e in eserler if e["yil"] in (yil, yil - 1, yil + 1) and e["tur"] in ("article", "review", "letter", "book-chapter")]
    log(f"{len(aday)} yayının cilt, sayı ve sayfa bilgisi kontrol ediliyor…")
    crossref_tamamla(aday)
    yayinlar = [e for e in aday if yil in (int(e.get("sayi_yili") or 0), e["yil"])]
    for e in yayinlar:
        e["uygunluk"] = uygunluk(e, yil)
    alan = [e for e in eserler if e["atif_sayisi"]]
    log(f"{len(alan)} eserinize {yil} yılında yapılan atıflar aranıyor…")
    yapan = atif_yapanlar([e["openalex"] for e in alan], yil, sec) if alan else {}
    atiflar = [(e, [openalex_normalize(w, orcid) for w in yapan[e["openalex"]]]) for e in alan if e["openalex"] in yapan]
    return {"yayinlar": yayinlar, "atiflar": atiflar}


KAPSAM_DISI_TURLER = {"dissertation": "tez", "preprint": "ön baskı", "posted-content": "ön baskı",
                      "dataset": "veri seti", "paratext": "dergi ek içeriği", "other": "diğer tür",
                      "proceedings-article": "bildiri kitabı (yayın kategorisinde değerlendirilmez)"}


def kendine_atif(x: dict, ad: str) -> str:
    """'' ya da gerekçe. Yalnız soyadı benzerliği yetmez (Kaya, Yılmaz…): ad baş harfi de tutmalı, ORCID farklı olmamalı."""
    if x.get("kendi_eseri"):
        return "kendine atıf (Usul 6.(7).2)"
    ben = [p for p in re.split(r"[\s.,]+", I.katla(ad)) if p]
    if len(ben) < 2:
        return ""
    for isim, orcid in x.get("_kimlik") or []:
        p = [q for q in re.split(r"[\s.,]+", I.katla(isim)) if q]
        if not orcid and ben[-1] in p and any(q[0] == ben[0][0] for q in p if q != ben[-1]):
            return f"olası kendine atıf: yazarlardan biri “{isim}”. Siz değilseniz indeksi seçerek listeye geri alın"
    return ""


def kayitlari_projeye_isle(p: Proje, sonuc: dict, ad: str = ""):
    silinen = {tuple(x) for x in p.veri["silinen"]}

    def ekle(kalem, anahtar):
        if (kalem["kategori"], anahtar) in silinen:
            return None
        k = p.kalem_ekle({x: v for x, v in kalem.items() if not x.startswith("_")}, anahtar)
        if k.get("indeks_kaynak") not in ("elle", "tür"):
            oneri = indeks_oner(k)
            k["indeks"], k["indeks_kaynak"] = oneri, "UBYT listesi" if oneri != "Bilinmiyor" else ""
        return k

    for y in sonuc["yayinlar"]:
        ekle({"kategori": "Yayın", **y}, y["doi"] or y["openalex"])
    for alan, yapanlar in sonuc["atiflar"]:
        c = ekle({"kategori": "Atıf alan eser", **alan}, alan["doi"] or alan["openalex"])
        if not c:
            continue
        for x in yapanlar:
            tur = "proceedings-article" if "conference" in (x.get("kaynak_turu"),) or "proceedings" in x.get("tur_ham", "") else x.get("tur")
            neden = kendine_atif(x, ad) or KAPSAM_DISI_TURLER.get(tur, "")
            ek = {"indeks": "Kapsam dışı", "indeks_kaynak": "tür", "kapsam_notu": neden} if neden else {}
            ekle({"kategori": "Atıf", **x, **ek, "atif_alan": c["id"], "atif_alan_baslik": alan["baslik"]},
                 f"{c['anahtar']}<-{x['doi'] or x['openalex']}")
    p.kaydet()


# --------------------------------------------------------------------------- #
#  Bağlantılar: her belge için açılacak sayfalar
# --------------------------------------------------------------------------- #
def ilk_issn(k):
    m = re.search(r"\d{4}-\d{3}[\dXx]", k.get("issn") or "")
    return m.group(0) if m else ""


def wos_sorgusu(k: dict) -> str:
    return f'DO=("{k["doi"]}")' if k.get("doi") else f'TI=("{k.get("baslik", "")}")'


def makale_linki(k: dict) -> str:
    return f"https://doi.org/{k['doi']}" if k.get("doi") else (k.get("oa_pdf") or k.get("oa_url") or
                                                               _google_akademik(k.get("baslik", "")))


def _google_akademik(q):
    return "https://scholar.google.com/scholar?q=" + urllib.parse.quote(f'"{q}"')


def belge_linkleri(k: dict, tur: str) -> list[tuple[str, str]]:
    doi, issn, q = k.get("doi"), ilk_issn(k), urllib.parse.quote
    dergi = k.get("kaynak", "")
    mjl = ("Dergiyi WoS listesinde aç", f"https://mjl.clarivate.com/search-results?issn={issn}&hide_exact_match_fl=true" if issn
           else "https://mjl.clarivate.com/home")
    wos = ("WoS'ta aç", "https://www.webofscience.com/wos/woscc/advanced-search")
    scopus = ("Scopus'ta aç", f"https://www.scopus.com/results/results.uri?src=s&sot=a&s={q(f'DOI({doi})')}" if doi else "https://www.scopus.com/")
    scopus_dergi = ("Scopus dergi araması", "https://www.scopus.com/sources")
    trd = ("TR Dizin'de ara", f"https://search.trdizin.gov.tr/tr/yayin/ara?q={q(doi or k.get('baslik', ''))}")
    google = lambda ne: [("Dergi sayfasını bul", "https://www.google.com/search?q=" + q(f'"{dergi}" {ne}'))]
    if tur in ("TAM_METIN", "ATIF_TAM_METIN", "BILDIRI_KITAP"):
        L = [("Makaleyi aç", makale_linki(k))]
        return L + ([("Açık erişim PDF", k["oa_pdf"])] if k.get("oa_pdf") else [])
    if tur == "ATIF_DERGI_INDEKS":
        return [scopus_dergi] if ind_norm(k.get("indeks")) == "Scopus" else [trd] if k.get("indeks") == "TR Dizin" else [mjl, scopus_dergi]
    return {"WOS_MAKALE": [wos], "WOS_ATIF_LISTE": [wos], "WOS_ESCI_LISTE": [wos], "WOS_DERGI": [mjl],
            "WOS_QUARTILE": [("JCR'yi aç", "https://jcr.clarivate.com/jcr/home")],
            "SCOPUS_MAKALE": [scopus], "SCOPUS_DERGI": [scopus_dergi], "TRD_MAKALE": [trd], "TRD_DERGI": [trd],
            "ATIF_EKRAN": [("Google Akademik'te aç", _google_akademik(k.get("atif_alan_baslik", ""))), scopus],
            "DERGI_ARSIV": google("archive all issues"), "DERGI_KURUL": google("editorial board"),
            "DERGI_HAKEM": google("peer review process")}.get(tur, [])


# --------------------------------------------------------------------------- #
#  Excel
# --------------------------------------------------------------------------- #
def excel_yaz(p: Proje, yol: Path | None = None) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    yol = Path(yol or p.klasor / "Kanit_listesi.xlsx")
    wb = Workbook()
    bas = Font(bold=True, color="FFFFFF")
    dolgu = PatternFill("solid", fgColor="1F4E78")
    kirmizi = PatternFill("solid", fgColor="F8D7DA")
    yesil = PatternFill("solid", fgColor="D4EDDA")
    link_f = Font(color="0563C1", underline="single")

    def baslik_yaz(ws, kolonlar, genislik):
        ws.append(kolonlar)
        for i, c in enumerate(ws[1], 1):
            c.font, c.fill = bas, dolgu
            c.alignment = Alignment(wrap_text=True, vertical="center")
            ws.column_dimensions[get_column_letter(i)].width = genislik[i - 1]
        ws.freeze_panes = "A2"

    ws = wb.active
    ws.title = "Belgeler"
    baslik_yaz(ws, ["Kayıt", "Başlık", "Belge", "Dosya", "Kanıt bağlantısı", "Tarih", "Metin içi atıf sayfaları", "Kaynakça sayfası"],
               [8, 50, 44, 45, 60, 16, 14, 12])
    for b in sorted(p.belgeler, key=lambda x: (x["kalem"], x["tur"])):
        k, rap = p.kalem(b["kalem"]) or {}, b.get("rapor") or {}
        sayfalar = lambda ad: ", ".join(str(n) for n in sorted({x["sayfa"] for x in rap.get(ad, [])}))
        ws.append([b["kalem"], k.get("baslik", ""), BELGE_TURLERI.get(b["tur"], b["tur"]), b["dosya"], b["link"], b["tarih"],
                   sayfalar("metin_ici"), sayfalar("kaynakca")])
        r = ws.max_row
        ws.cell(r, 4).hyperlink, ws.cell(r, 4).font = b["dosya"].replace("\\", "/"), link_f
        if b["link"]:
            ws.cell(r, 5).hyperlink, ws.cell(r, 5).font = b["link"], link_f

    ws = wb.create_sheet("Kayıtlar")
    baslik_yaz(ws, ["Kayıt", "Kategori", "Başlık", "Dergi", "ISSN", "Cilt(Sayı):Sayfa", "Yıl", "DOI", "İndeks", "İndeks kaynağı", "Q",
                    "YÖKSİS seçimi", "Not", "Atıf alan eseriniz", "Eksikler", "Durum"],
               [8, 14, 50, 28, 12, 16, 6, 30, 14, 14, 6, 28, 40, 40, 45, 10])
    for k in p.kalemler:
        eks = p.eksikler(k)
        cs = f"{k.get('cilt', '')}({k.get('sayi', '')}):{k.get('sayfa', '')}".replace("():", ":").strip(":")
        disi = k.get("indeks") == "Kapsam dışı"
        ws.append([k["id"], k["kategori"], k.get("baslik", ""), k.get("kaynak", ""), k.get("issn", ""), cs, k.get("yil", ""),
                   k.get("doi", ""), ind_norm(k.get("indeks")), k.get("indeks_kaynak", ""), k.get("q", ""), yoksis_secimi(k),
                   (k.get("kapsam_notu", "") if disi else "") or k.get("uygunluk", ""), k.get("atif_alan_baslik", ""), "\n".join(eks),
                   "KAPSAM DIŞI" if disi else "EKSİK" if eks else "TAMAM"])
        r = ws.max_row
        if k.get("doi"):
            ws.cell(r, 8).hyperlink, ws.cell(r, 8).font = f"https://doi.org/{k['doi']}", link_f
        if not disi:
            ws.cell(r, 16).fill = kirmizi if eks else yesil
        for c in ws[r]:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    for ws in wb.worksheets:
        ws.auto_filter.ref = ws.dimensions
    p.klasor.mkdir(parents=True, exist_ok=True)
    wb.save(yol)
    return yol
