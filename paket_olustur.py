# -*- coding: utf-8 -*-
# Copyright (C) 2026 Kürşat Hasözdemir
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Dağıtım zip'ini oluşturur:  .venv\\Scripts\\python paket_olustur.py
Yalnız aşağıdaki listedeki dosyalar girer; ayarlar.json, tarayici_profili ve .venv gibi kişisel dosyalar giremez."""
import json
import re
import sys
import zipfile
from pathlib import Path

UYG = Path(__file__).resolve().parent
DOSYALAR = ["baslat.bat", "baslat.sh", "tesvik_kanit.py", "arayuz.py", "cekirdek.py", "isaret.py", "puan.py",
            "requirements.txt", "destek.json", "README.md", "LICENSE",
            "paket_olustur.py", "exe_olustur.py", "testler/test_isaret.py", "testler/test_cekirdek.py", "veri/dergi_listesi.csv"]
KISISEL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|[A-Za-z]:[\\/]+Users[\\/]")


def main():
    for ad in DOSYALAR:
        metin = (UYG / ad).read_text(encoding="utf-8")
        if m := KISISEL.search(metin):
            sys.exit(f"{ad} kişisel bilgi içeriyor olabilir: {m.group(0)}")
    hedef = UYG.parent / "Tesvik_Kanit_dagitim.zip"
    with zipfile.ZipFile(hedef, "w", zipfile.ZIP_DEFLATED) as z:
        for ad in DOSYALAR:
            bilgi = zipfile.ZipInfo.from_file(UYG / ad, f"Tesvik_Kanit/{ad}")
            bilgi.compress_type = zipfile.ZIP_DEFLATED
            bilgi.create_system = 3
            bilgi.external_attr = (0o755 if ad.endswith(".sh") else 0o644) << 16
            z.writestr(bilgi, (UYG / ad).read_bytes())
    print(f"Hazır: {hedef}  ({hedef.stat().st_size // 1024} KB, {len(DOSYALAR)} dosya)")
    if not json.loads((UYG / "destek.json").read_text(encoding="utf-8"))["adres"]:
        print("Not: destek.json içinde bağış adresi boş; programda destek düğmesi görünmeyecek.")


if __name__ == "__main__":
    main()
