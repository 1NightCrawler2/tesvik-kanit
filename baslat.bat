@echo off
setlocal
cd /d "%~dp0"
if not exist tesvik_kanit.py (
  echo Once zip dosyasini bir klasore cikarin, sonra baslat.bat dosyasina cift tiklayin.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -c "import tkinter, requests, openpyxl, pymupdf" >nul 2>nul
if not errorlevel 1 goto ac

set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto kur
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto kur
echo Bilgisayarda Python 3.10 veya ustu bulunamadi.
echo https://www.python.org/downloads/ adresinden kurun.
echo Kurulumda "Add python.exe to PATH" kutusunu isaretleyin, sonra bu dosyayi yeniden acin.
pause
exit /b 1

:kur
echo Ilk kurulum yapiliyor, birkac dakika surebilir. Bu pencereyi kapatmayin.
%PY% -m venv .venv
if errorlevel 1 goto hata
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto hata

:ac
start "" .venv\Scripts\pythonw.exe tesvik_kanit.py
exit /b 0

:hata
echo Kurulum tamamlanamadi. Internet baglantinizi kontrol edip yeniden deneyin.
pause
exit /b 1
