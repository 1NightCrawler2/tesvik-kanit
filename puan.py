# -*- coding: utf-8 -*-
# Copyright (C) 2026 Kürşat Hasözdemir
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Akademik teşvik puan tahmini — A1 alanları (Eğitim, Fen ve Matematik, Mühendislik, Sağlık, Ziraat…).

Yönetmelik Tablo 4'teki değerler PUAN DEĞİL, ORANDIR (%):
    faaliyet türü puanı = min(Σ oranlar, %100) × türün ağırlığı / 100
    ağırlıklar: Yayın 30, Atıf 30, Tebliğ 20 (Proje 20, Patent 30, Ödül 20 …)
    akademik teşvik puanı = Σ tür puanları (en çok 100), ödeme için en az 30.

A1 oranları (Tablo 4):
    SCI/SCI-E/SSCI/AHCI araştırma makalesi   k × p × %60
    Alan endeksi dergisinde makale            k × %20   (mühendislikte alan endeksi yok)
    Diğer uluslararası hakemli dergi (ESCI, Scopus…)  k × %15
    ULAKBİM TR Dizin                          k × %15
    Atıf: SCI/SSCI/AHCI dergide %4 · alan endeksi %1,5 · diğer uluslararası %1 · ULAKBİM %1  (k uygulanmaz)
    Tebliğ (uluslararası, tam metin, sözlü)   k × %15
Değerler ayarlar.json → "puan" → "oran" / "agirlik" altından değiştirilebilir.
"""
from __future__ import annotations

VARSAYILAN_PUAN = {
    "oran": {
        "makale_sci": 60, "makale_alan": 20, "makale_diger": 15, "makale_ulakbim": 15,
        "atif_sci": 4, "atif_alan": 1.5, "atif_diger": 1, "atif_ulakbim": 1,
        "teblig": 15,
    },
    "agirlik": {"Yayın": 30, "Atıf": 30, "Tebliğ": 20},
    "esik": 30,
    "toplam_tavan": 100,
}

Q_KATSAYI = {"Q1": 1.0, "Q2": 0.8, "Q3": 0.5, "Q4": 0.25}


def ayar_birlestir(P: dict | None) -> dict:
    P = P or {}
    out = {"oran": dict(VARSAYILAN_PUAN["oran"]), "agirlik": dict(VARSAYILAN_PUAN["agirlik"]),
           "esik": P.get("esik", VARSAYILAN_PUAN["esik"]), "toplam_tavan": P.get("toplam_tavan", VARSAYILAN_PUAN["toplam_tavan"])}
    out["oran"].update({k: v for k, v in (P.get("oran") or {}).items() if k in out["oran"]})
    out["agirlik"].update(P.get("agirlik") or {})
    return out


def k_katsayi(n: int) -> float:
    n = int(n or 1)
    return {1: 1.0, 2: 0.8, 3: 0.6, 4: 0.45}.get(n, 1.0 / n)


def kalem_orani(k: dict, P: dict) -> tuple[str, float, str]:
    """(faaliyet türü, oran %, açıklama). Puanlanmayan kalemler için ("", 0, neden)."""
    from cekirdek import ind_norm, sci_mi
    O = P["oran"]
    kat, ind = k.get("kategori"), ind_norm(k.get("indeks"))
    if ind == "Kapsam dışı":
        return "", 0, "kapsam dışı (" + (k.get("kapsam_notu") or "") + ")"
    kk = k_katsayi(k.get("yazar_sayisi") or 1)
    if kat == "Yayın":
        if sci_mi(ind):
            q = k.get("q") or "Q4"
            p = Q_KATSAYI.get(q, 0.25)
            return "Yayın", kk * p * O["makale_sci"], f"k={kk:.2f} × p={p} ({q}{'' if k.get('q') else ', varsayıldı'}) × %{O['makale_sci']}"
        if ind == "TR Dizin":
            return "Yayın", kk * O["makale_ulakbim"], f"k={kk:.2f} × %{O['makale_ulakbim']} (ULAKBİM)"
        if ind in ("WoS ESCI", "Scopus", "Diğer"):
            return "Yayın", kk * O["makale_diger"], f"k={kk:.2f} × %{O['makale_diger']} (diğer uluslararası: {ind})"
        return "", 0, "indeks bilinmiyor"
    if kat == "Atıf":
        if sci_mi(ind):
            return "Atıf", O["atif_sci"], f"{ind} dergide atıf: %{O['atif_sci']}"
        if ind == "TR Dizin":
            return "Atıf", O["atif_ulakbim"], f"ULAKBİM dergide atıf: %{O['atif_ulakbim']}"
        if ind in ("WoS ESCI", "Scopus", "Diğer"):
            return "Atıf", O["atif_diger"], f"diğer uluslararası ({ind}) atıf: %{O['atif_diger']}"
        return "", 0, "atıf yapan yayının indeksi bilinmiyor"
    if kat == "Bildiri":
        return "Tebliğ", kk * O["teblig"], f"k={kk:.2f} × %{O['teblig']}"
    return "", 0, ""


def kesin_mi(k: dict) -> bool:
    u = (k.get("uygunluk") or "")
    return "kabul edilmez" not in u


def hesapla(kalemler: list[dict], P: dict | None = None) -> dict:
    P = ayar_birlestir(P)
    sonuc = {"satirlar": [], "senaryo": {}, "ayar": P}
    for k in kalemler:
        tur, oran, acik = kalem_orani(k, P)
        puan = oran * P["agirlik"].get(tur, 0) / 100 if tur else 0
        sonuc["satirlar"].append({"id": k["id"], "tur": tur, "oran": round(oran, 2), "puan": round(puan, 2),
                                  "aciklama": acik, "kesin": kesin_mi(k), "baslik": k.get("baslik", "")})
    for ad, filtre in (("Yalnız uygun görünenler", lambda s: s["kesin"]), ("Şüpheliler de dahil", lambda s: True)):
        oranlar = {}
        for s in sonuc["satirlar"]:
            if s["tur"] and filtre(s):
                oranlar[s["tur"]] = oranlar.get(s["tur"], 0) + s["oran"]
        puanlar = {t: min(o, 100) * P["agirlik"].get(t, 0) / 100 for t, o in oranlar.items()}
        toplam = min(sum(puanlar.values()), P["toplam_tavan"])
        sonuc["senaryo"][ad] = {"oran": {t: round(o, 2) for t, o in oranlar.items()},
                                "puan": {t: round(v, 2) for t, v in puanlar.items()},
                                "toplam": round(toplam, 2), "esik_gecti": toplam >= P["esik"],
                                "eksik": round(max(0, P["esik"] - toplam), 2)}
    # eşiğe ne kadar kaldı: kaç SCI atıfı / kaç Q-dilimli makale eşdeğeri
    s = sonuc["senaryo"]["Yalnız uygun görünenler"]
    atif_basi = P["oran"]["atif_sci"] * P["agirlik"]["Atıf"] / 100
    atif_bosluk = max(0, P["agirlik"]["Atıf"] - s["puan"].get("Atıf", 0))
    sonuc["esik_icin"] = {"sci_atif_puani": atif_basi,
                          "gereken_sci_atif": (int(-(-min(s["eksik"], atif_bosluk) // atif_basi)) if s["eksik"] else 0)}
    return sonuc
