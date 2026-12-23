# -*- coding: utf-8 -*-
# Copyright (C) 2026 Kürşat Hasözdemir
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Python gerektirmeyen Windows paketini oluşturur:  .venv\\Scripts\\python exe_olustur.py
Çıktı: üst klasörde Tesvik_Kanit_Windows.zip ve SHA-256 özeti. Gerekli: pip install pyinstaller"""
import hashlib
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import PyInstaller.__main__

import paket_olustur as P

UYG = Path(__file__).resolve().parent
SURUM = "2.0.0"
# PyMuPDF'in isteğe bağlı ekleri ve eski sürümden kalanlar; program kullanmıyor.
HARIC = ["numpy", "onnxruntime", "pymupdf_layout", "pymupdf4llm", "playwright", "networkx", "PIL", "pandas", "psutil",
         "setuptools", "pip", "greenlet", "google", "yaml", "tabulate"]


def derle(giris: Path, ad: str, cikti: Path, pencere: bool = True) -> Path:
    gecici = Path(tempfile.mkdtemp(prefix="tesvik_"))
    n = ", ".join(SURUM.split(".") + ["0"])
    alan = "".join(f"StringStruct({a!r}, {d!r}), " for a, d in {
        "FileDescription": "Akademik Teşvik Kanıt Hazırlayıcı", "ProductName": "Akademik Teşvik Kanıt Hazırlayıcı",
        "FileVersion": SURUM, "ProductVersion": SURUM, "OriginalFilename": f"{ad}.exe"}.items())
    (gecici / "surum.txt").write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers=({n}), prodvers=({n})), kids=[StringFileInfo([StringTable('041F04B0', [{alan}])]), "
        "VarFileInfo([VarStruct('Translation', [1055, 1200])])])", encoding="utf-8")
    ayir = ";" if sys.platform.startswith("win") else ":"
    try:
        PyInstaller.__main__.run([
            str(giris), "--name", ad, "--onedir", "--noconfirm", "--log-level", "WARN", "--noupx",
            "--windowed" if pencere else "--console", "--paths", str(UYG), "--version-file", str(gecici / "surum.txt"),
            "--add-data", f"{UYG / 'veri' / 'dergi_listesi.csv'}{ayir}veri", "--add-data", f"{UYG / 'destek.json'}{ayir}.",
            "--distpath", str(cikti), "--workpath", str(gecici / "is"), "--specpath", str(gecici),
            *(x for h in HARIC for x in ("--exclude-module", h))])
    finally:
        shutil.rmtree(gecici, ignore_errors=True)
    return cikti / ad


def main():
    P.main()  # kişisel bilgi denetimi + kaynak zip'i
    with tempfile.TemporaryDirectory(prefix="tesvik_") as g:
        k = derle(UYG / "tesvik_kanit.py", "TesvikKanit", Path(g))
        (k / "OKUBENI.txt").write_text(
            "Akademik Teşvik Kanıt Hazırlayıcı " + SURUM + "\n\n1. Zip dosyasının tamamını bir klasöre çıkarın.\n"
            "2. TesvikKanit.exe dosyasını açın. Python gerekmez. _internal klasörünü silmeyin.\n\n"
            "Resmî bir program değildir; hiçbir üniversite, YÖK ya da TÜBİTAK adına yayımlanmamıştır.\n"
            "İşaretleri, indeksleri ve puanı başvurudan önce kendiniz kontrol edin.\n\n"
            "Copyright (C) 2026 Kürşat Hasözdemir. GNU AGPL-3.0 ya da sonraki sürümüyle dağıtılır (LICENSE); garanti verilmez.\n"
            "Kaynak kodu kaynak klasöründe, kullanılan kütüphanelerin lisansları lisanslar klasöründedir.\n", encoding="utf-8-sig")
        with zipfile.ZipFile(UYG.parent / "Tesvik_Kanit_dagitim.zip") as z:
            z.extractall(k / "kaynak")
        shutil.copy(UYG / "LICENSE", k / "LICENSE.txt")
        (k / "lisanslar").mkdir()
        shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", k / "lisanslar" / "Python_LICENSE.txt")
        for y in Path(sys.prefix).glob("Lib/site-packages/*.dist-info"):
            if y.name.lower().split("-")[0] in ("pymupdf", "requests", "openpyxl", "et_xmlfile", "certifi", "idna", "urllib3", "charset_normalizer"):
                for d in y.rglob("*"):
                    if d.is_file() and d.name.upper().startswith(("COPYING", "LICEN", "NOTICE")):
                        hedef = k / "lisanslar" / y.name.split("-")[0] / d.name
                        hedef.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy(d, hedef)
        iz = str(Path.home().name).encode()
        for d in k.rglob("*"):
            if d.is_file() and iz in d.read_bytes():
                sys.exit(f"{d.relative_to(k)} içinde kullanıcı adınız geçiyor; paket oluşturulmadı.")
        zip_ = Path(shutil.make_archive(str(UYG.parent / "Tesvik_Kanit_Windows"), "zip", g))
    ozet = hashlib.sha256(zip_.read_bytes()).hexdigest()
    zip_.with_suffix(".zip.sha256.txt").write_text(f"{ozet}  {zip_.name}\n", encoding="ascii")
    print(f"Hazır: {zip_}  ({zip_.stat().st_size / 1e6:.0f} MB)\nSHA-256: {ozet}")


if __name__ == "__main__":
    main()
