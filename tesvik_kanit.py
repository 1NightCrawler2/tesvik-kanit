# -*- coding: utf-8 -*-
# Copyright (C) 2026 Kürşat Hasözdemir
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Akademik Teşvik Kanıt Hazırlayıcı
Çalıştırma:  Windows'ta baslat.bat   ·   macOS/Linux'ta ./baslat.sh
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import tkinter.font  # noqa: F401  (arayuz.tema kullanır)
import traceback
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

import arayuz as G
import cekirdek as C
import puan as PU

UYG = Path(__file__).resolve().parent
# Kurulu .exe sürümünde program klasörü yazılabilir olmayabilir; ayarlar kullanıcı klasöründe durur.
AYAR = (Path(os.environ.get("APPDATA") or Path.home()) / "TesvikKanit" if getattr(sys, "frozen", False) else UYG) / "ayarlar.json"
BELGELERIM = Path.home() / "Documents"
VARSAYILAN = {"orcid": "", "yil": "2026", "klasor": str((BELGELERIM if BELGELERIM.is_dir() else Path.home()) / "Akademik_Tesvik"),
              "openalex_anahtar": "", "puan": {}}

KATEGORILER = [("Atıf", "Atıflar"), ("Yayın", "Yayınlarım"), ("Atıf alan eser", "WoS atıf listeleri"), ("Bildiri", "Bildiriler")]

# Her belge için tek cümlelik yol gösterme (Usul ve İlkeler 2026 + komisyon yardım dokümanı)
REHBER = {
    "ATIF_TAM_METIN": "Makaleyi açıp PDF'ini indirin, sonra buraya yükleyin. Adınız ve atıf, metinde ve kaynakçada otomatik işaretlenir.",
    "TAM_METIN": "Yayımlanmış son hali olmalı; cilt, sayı ve sayfa numarası görünsün.",
    "ATIF_EKRAN": "Atıfı gördüğünüz sayfayı (Google Akademik, Scopus, yayıncı) Ctrl+P → “PDF olarak kaydet” ile kaydedip yükleyin.",
    "ATIF_DERGI_INDEKS": "Derginin indeks kaydını açıp Ctrl+P ile PDF kaydedin.",
    "WOS_ATIF_LISTE": "Arama sorgusu panoya kopyalanır; WoS'ta yapıştırın. Eserin atıf listesinde sırayla: Document Type → Early Access ve "
                      "Proceeding Paper'ı çıkarın · Final Publication Year → sonraki yılı çıkarın · Researcher Profiles → kendinizi çıkarın · "
                      "Web of Science Index → ESCI'yi çıkarın. Sayfayı sonuna kadar kaydırıp Ctrl+P ile kaydedin. Bağlantı için “Copy Query Link”i "
                      "kullanın. YÖKSİS'e filtre sonrası kalan sayıyı yazın.",
    "WOS_ESCI_LISTE": "Aynı filtreleri uygulayın, ama bu kez yalnız ESCI kalsın.",
    "WOS_MAKALE": "Arama sorgusu panoya kopyalanır; WoS'ta yapıştırıp makalenin tam kaydını açın. Cilt ve sayı görünmeli.",
    "WOS_DERGI": "SCIE / SSCI / AHCI / ESCI ibaresi, dergi adının altındaki “Web of Science Core Collection” satırında yazar.",
    "WOS_QUARTILE": "Üniversitenizin erişimiyle JCR'de dergiyi açın; Q dilimi görünsün. SCImago kabul edilmez.",
    "DERGI_ARSIV": "Son 5 yılın her birinde en az bir sayı ve makale künyeleri görünsün.",
    "DERGI_KURUL": "Farklı ülkelerden kurul üyeleri görünsün.",
    "DERGI_HAKEM": "“Peer review process” ya da yazar rehberindeki hakemlik bölümü.",
    "TRD_DERGI": "Derginin başvuru yılında tarandığı görünsün.",
    "SCOPUS_DERGI": "Kapsam yılları görünsün.",
    "BILDIRI_KITAP": "Bildirinizin tam metni.",
    "BILDIRI_SERTIFIKA": "Sözlü sunum belgesi. Türkçe veya İngilizce değilse onaylı çevirisini de ekleyin.",
    "BILDIRI_ULUSLARARASI": "En az 5 yabancı ülkeden sözlü sunum yapıldığı ve bildirilerin yarısından fazlasının yurt dışından olduğu görünsün.",
    "BILDIRI_FORM": "Türkiye dışından katılan araştırmacı sayısını tam sayı olarak yazın ve imzalayın.",
}

YARDIM = """1 · Bilgilerim
ORCID'inizi yazıp “Kayıtlarımı getir”e basın. Yayınlarınız ve o yıl aldığınız atıflar açık veri tabanlarından (OpenAlex, Crossref) gelir. Kendi kendinize yaptığınız atıflar, tezler ve ön baskılar kapsam dışı işaretlenir.

2 · Belgeler
Listeden bir kayıt seçin; sağda hangi belgelerin gerektiği yazar.
•  Önce derginin indeksini kontrol edin. Listeden gelen öneri yanlışsa değiştirin; seçiminiz aynı dergideki bütün kayıtlara uygulanır.
•  “Makaleyi aç” ile PDF'i indirin.
•  “PDF yükle” ile indirdiklerinizi topluca seçin. Program her PDF'in hangi makale olduğunu kendisi bulur.

İşaret renkleri
Sarı: kaynakçadaki eseriniz   ·   Yeşil: metin içindeki atıf   ·   Mavi: adınız ve anahtar kelimeler

Web sayfaları
WoS, Scopus gibi sayfalar kendi tarayıcınızda açılır. Ctrl+P → “PDF olarak kaydet” ile kaydedip yükleyin.

3 · Başvuru dosyası
Eksikleri, tahmini puanı ve Excel kanıt listesini burada bulursunuz.

Gizlilik
PDF'leriniz ve kayıtlarınız bilgisayarınızda kalır. İnternete yalnız ORCID'iniz ve DOI'ler (OpenAlex ve Crossref sorgusu için) gönderilir.

Sorumluluk
Program yardımcıdır; işaretleri, indeksleri ve puanı başvurudan önce kendiniz kontrol edin. Kurallar İTÜ'nün 2026 Usul ve İlkeleri esas alınarak hazırlandı; üniversitenizin ek koşulları olabilir. Resmî bir program değildir; hiçbir üniversite, YÖK ya da TÜBİTAK adına yayımlanmamıştır.

Lisans
Copyright (C) 2026 Kürşat Hasözdemir. GNU AGPL-3.0 ya da sonraki sürümüyle dağıtılan özgür yazılımdır; hiçbir garanti verilmez. Koşullar ve kaynak kodu programla birlikte gelir."""


def json_oku(yol, varsayilan):
    try:
        return {**varsayilan, **json.loads(Path(yol).read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(varsayilan)


def dosya_ac(yol):
    if sys.platform.startswith("win"):
        os.startfile(str(yol))  # noqa
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(yol)])


def sayfalar(liste):
    return ", ".join(str(n) for n in sorted({x["sayfa"] for x in liste}))


class Uygulama(tk.Tk):
    def __init__(self):
        G.olcek_ayarla()
        super().__init__()
        self.title("Akademik Teşvik Kanıt Hazırlayıcı")
        o = self.winfo_fpixels("1i") / 96
        g, y = min(int(1240 * o), self.winfo_screenwidth() - 40), min(int(780 * o), self.winfo_screenheight() - 90)
        self.geometry(f"{g}x{y}+{(self.winfo_screenwidth() - g) // 2}+10")
        self.minsize(int(980 * o), int(600 * o))
        self.o = o
        G.tema(self)
        self.ayar = {k: v for k, v in json_oku(AYAR, VARSAYILAN).items() if k in VARSAYILAN}
        C.OPENALEX_ANAHTAR = self.ayar["openalex_anahtar"]
        self.proje = self._proje_ac()
        self.kuyruk, self.mesgul = queue.Queue(), False
        self.secili_id = None
        self.son_link = {}

        self._ust_cubuk()
        self.govde = ttk.Frame(self)
        self.govde.pack(fill="both", expand=True)
        self.durum = tk.StringVar()
        ttk.Label(self, textvariable=self.durum, style="Soluk.TLabel", padding=(16, 6)).pack(fill="x", side="bottom")
        self.sayfa = {1: self._sayfa_bilgi(), 2: self._sayfa_belge(), 3: self._sayfa_dosya()}
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.git(2 if self.proje and self.proje.kalemler else 1)
        self.after(80, self._kuyruk_isle)

    # ------------------------------------------------------------------ genel
    def _proje_ac(self):
        try:
            orcid = C.orcid_temiz(self.ayar["orcid"])
            return C.Proje(Path(self.ayar["klasor"]) / f"{int(self.ayar['yil'])}_{orcid}")
        except (C.CekmeHatasi, ValueError):
            return None

    def ayar_yaz(self):
        AYAR.parent.mkdir(parents=True, exist_ok=True)
        AYAR.write_text(json.dumps(self.ayar, ensure_ascii=False, indent=2), encoding="utf-8")

    def _ust_cubuk(self):
        ust = ttk.Frame(self, style="Ust.TFrame", padding=(16, 8))
        ust.pack(fill="x")
        ttk.Label(ust, text="Teşvik Kanıt", style="Kart.Alt.TLabel").pack(side="left", padx=(0, 24))
        self.v_adim = tk.IntVar(value=1)
        for n, ad in ((1, "1  Bilgilerim"), (2, "2  Belgeler"), (3, "3  Başvuru dosyası")):
            ttk.Radiobutton(ust, text=ad, value=n, variable=self.v_adim, style="Adim.TRadiobutton",
                            command=lambda n=n: self.git(n)).pack(side="left", padx=2)
        destek = json_oku(UYG / "destek.json", {"adres": "", "dugme": "Destek ol"})
        if str(destek["adres"]).startswith("https://"):
            ttk.Button(ust, text=destek["dugme"], command=lambda: webbrowser.open(destek["adres"])).pack(side="right")
        ttk.Button(ust, text="Yardım", style="Metin.TButton", command=self.yardim).pack(side="right", padx=8)
        tk.Frame(self, bg=G.CIZGI, height=1).pack(fill="x")

    def git(self, n):
        if n > 1 and not (self.proje and self.proje.kalemler):
            n = 1
            self.durum.set("Önce kayıtlarınızı getirin.")
        self.v_adim.set(n)
        for s in self.sayfa.values():
            s.pack_forget()
        self.sayfa[n].pack(fill="both", expand=True)
        if n == 2:
            self.liste_yenile()
        elif n == 3:
            self.ozet_yenile()

    def yardim(self):
        p = tk.Toplevel(self, bg=G.KART)
        p.title("Yardım")
        p.geometry(f"{int(640 * self.o)}x{int(620 * self.o)}")
        t = tk.Text(p, wrap="word", bg=G.KART, relief="flat", padx=24, pady=20, spacing1=2, spacing3=4)
        t.insert("1.0", YARDIM)
        for i, satir in enumerate(YARDIM.split("\n"), 1):
            if satir and len(satir) < 24:
                t.tag_add("b", f"{i}.0", f"{i}.end")
        t.tag_configure("b", font=(G.YAZI, 11, "bold"))
        t.configure(state="disabled")
        t.pack(fill="both", expand=True)

    def arka_planda(self, is_, bitince):
        """is_(bildir) ayrı iş parçacığında çalışır; arayüz donmaz. bitince(sonuç, hata) arayüzde çağrılır."""
        self.mesgul = True

        def calis():
            try:
                s, h = is_(lambda m: self.kuyruk.put(("durum", m))), None
            except Exception as e:  # noqa: BLE001 — kullanıcıya gösterilir
                s, h = None, e
                if not isinstance(e, (C.CekmeHatasi, C.I.PdfHatasi, OSError)):
                    traceback.print_exc()
            self.kuyruk.put(("bitti", lambda: bitince(s, h)))

        threading.Thread(target=calis, daemon=True).start()

    def _kuyruk_isle(self):
        try:
            while True:
                tur, x = self.kuyruk.get_nowait()
                if tur == "durum":
                    self.durum.set(x)
                else:
                    self.mesgul = False
                    x()
        except queue.Empty:
            pass
        self.after(80, self._kuyruk_isle)

    def report_callback_exception(self, tur, hata, iz):
        traceback.print_exception(tur, hata, iz)
        if isinstance(hata, PermissionError):
            messagebox.showerror("Dosya açık", "Dosya başka bir programda açık. Kapatıp yeniden deneyin.")
        else:
            messagebox.showerror("Beklenmeyen hata", f"{hata}\n\nKayıtlarınız korunuyor. Sorun sürerse programı yeniden açın.")

    # ------------------------------------------------------------------ 1 · Bilgilerim
    def _sayfa_bilgi(self):
        s = ttk.Frame(self.govde)
        k = G.kart(s, padding=28)
        k.dis.place(relx=0.5, rely=0.06, anchor="n", width=int(620 * self.o))
        ttk.Label(k, text="Kayıtlarınızı getirelim", style="Kart.Baslik.TLabel").pack(anchor="w")
        ttk.Label(k, text="Yayınlarınız ve bu yıl aldığınız atıflar ORCID'inizden bulunur.", style="Kart.Soluk.TLabel").pack(anchor="w", pady=(2, 18))
        self.v_orcid, self.v_yil = tk.StringVar(value=self.ayar["orcid"]), tk.StringVar(value=str(self.ayar["yil"]))
        self.v_klasor, self.v_terim = tk.StringVar(value=self.ayar["klasor"]), tk.StringVar()
        self.v_anahtar = tk.StringVar(value=self.ayar["openalex_anahtar"])
        g = ttk.Frame(k, style="Kart.TFrame")
        g.pack(fill="x")
        g.columnconfigure(0, weight=1)
        ttk.Label(g, text="ORCID", style="Kart.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(g, text="Teşvik yılı", style="Kart.TLabel").grid(row=0, column=1, sticky="w", padx=(12, 0))
        e = ttk.Entry(g, textvariable=self.v_orcid)
        e.grid(row=1, column=0, sticky="we", pady=(4, 14))
        e.bind("<Return>", lambda _: self.kayitlari_getir())
        ttk.Entry(g, textvariable=self.v_yil, width=10).grid(row=1, column=1, sticky="we", padx=(12, 0), pady=(4, 14))
        ttk.Label(g, text="PDF'lerde aranacak kelimeler", style="Kart.TLabel").grid(row=2, column=0, sticky="w")
        ttk.Entry(g, textvariable=self.v_terim).grid(row=3, column=0, columnspan=2, sticky="we", pady=(4, 2))
        ttk.Label(g, text="Virgülle ayırın. Boş bırakırsanız soyadınız kullanılır; ş/s, ı/i gibi farklar önemli değildir.",
                  style="Kart.Soluk.TLabel").grid(row=4, column=0, columnspan=2, sticky="w", pady=(0, 14))
        ttk.Label(g, text="Belgelerin kaydedileceği klasör", style="Kart.TLabel").grid(row=5, column=0, sticky="w")
        ttk.Entry(g, textvariable=self.v_klasor, state="readonly").grid(row=6, column=0, sticky="we", pady=(4, 14))
        ttk.Button(g, text="Değiştir", command=self._klasor_sec).grid(row=6, column=1, sticky="nswe", padx=(12, 0), pady=(4, 14))
        self.f_anahtar = ttk.Frame(g, style="Kart.TFrame")
        ttk.Label(self.f_anahtar, text="OpenAlex anahtarı (isteğe bağlı, openalex.org'dan ücretsiz)", style="Kart.TLabel").pack(anchor="w")
        ttk.Entry(self.f_anahtar, textvariable=self.v_anahtar).pack(fill="x", pady=(4, 14))
        if self.ayar["openalex_anahtar"]:
            self.f_anahtar.grid(row=7, column=0, columnspan=2, sticky="we")
        self.b_getir = ttk.Button(k, text="Kayıtlarımı getir", style="Ana.TButton", command=self.kayitlari_getir)
        self.b_getir.pack(anchor="w", pady=(4, 0))
        self.ilerleme = ttk.Progressbar(k, mode="indeterminate")
        self.l_hata = ttk.Label(k, style="Kart.Hata.TLabel", wraplength=int(550 * self.o), justify="left")
        self.l_hata.pack(anchor="w", pady=(10, 0))
        if self.proje:
            self.v_terim.set(", ".join(self.proje.veri.get("terimler", [])))
        return s

    def _klasor_sec(self):
        if d := filedialog.askdirectory(initialdir=self.v_klasor.get(), title="Belgelerin kaydedileceği klasör"):
            self.v_klasor.set(str(Path(d)))

    def kayitlari_getir(self):
        if self.mesgul:
            return
        self.l_hata.config(text="")
        try:
            orcid = C.orcid_temiz(self.v_orcid.get())
        except C.CekmeHatasi as e:
            return self.l_hata.config(text=str(e))
        yil = self.v_yil.get().strip()
        if not (yil.isdigit() and 2015 <= int(yil) <= 2100):
            return self.l_hata.config(text="Teşvik yılını dört haneli yazın, örneğin 2026.")
        onceki = self.proje.klasor if self.proje else None
        self.v_orcid.set(orcid)
        self.ayar.update(orcid=orcid, yil=yil, klasor=self.v_klasor.get(), openalex_anahtar=self.v_anahtar.get().strip())
        C.OPENALEX_ANAHTAR = self.ayar["openalex_anahtar"]
        self.ayar_yaz()
        self.proje = self._proje_ac()
        terimler = [t.strip() for t in self.v_terim.get().split(",") if t.strip()]
        if self.proje.klasor != onceki and onceki is not None:
            terimler = self.proje.veri.get("terimler", [])  # başka araştırmacı: önceki kişinin soyadı aranmasın
        self.b_getir.state(["disabled"])
        self.ilerleme.pack(fill="x", pady=(14, 0), before=self.l_hata)
        self.ilerleme.start(12)

        def is_(bildir):
            kisi = C.arastirmaci(orcid)
            return kisi, C.kayitlari_cek(orcid, int(yil), log=bildir)

        def bitti(sonuc, hata):
            self.ilerleme.stop()
            self.ilerleme.pack_forget()
            self.b_getir.state(["!disabled"])
            if hata:
                self.durum.set("")
                if isinstance(hata, C.SinirHatasi):
                    self.f_anahtar.grid(row=7, column=0, columnspan=2, sticky="we")
                return self.l_hata.config(text=str(hata))
            kisi, veri = sonuc
            self.proje.veri.update(ad=kisi["ad"], terimler=terimler or [kisi["ad"].split()[-1]] if kisi["ad"] else terimler)
            C.kayitlari_projeye_isle(self.proje, veri, kisi["ad"])
            self.v_terim.set(", ".join(self.proje.veri["terimler"]))
            self.secili_id = None
            self.git(2)
            if self.proje.kalemler:
                self.durum.set(f"{kisi['ad']} için kayıtlar güncellendi.")
            else:
                self.git(1)
                self.l_hata.config(text=f"{kisi['ad']} için {yil} yılında yayın ya da atıf bulunamadı.")

        self.arka_planda(is_, bitti)

    # ------------------------------------------------------------------ 2 · Belgeler
    def _sayfa_belge(self):
        s = ttk.Frame(self.govde, padding=(16, 12, 16, 4))
        ust = ttk.Frame(s)
        ust.pack(fill="x", pady=(0, 10))
        self.v_kat = tk.StringVar(value="Atıf")
        self.b_kat = {}
        for kat, _ in KATEGORILER:
            self.b_kat[kat] = ttk.Radiobutton(ust, value=kat, variable=self.v_kat, style="Dilim.TRadiobutton", command=self._kategori_degisti)
            self.b_kat[kat].pack(side="left", padx=(0, 2))
        ttk.Button(ust, text="PDF yükle", style="Ana.TButton", command=self.toplu_yukle).pack(side="right")
        ttk.Button(ust, text="Kayıt ekle", command=self.kayit_ekle).pack(side="right", padx=8)
        ara = ttk.Frame(s)
        ara.pack(fill="x", pady=(0, 8))
        ttk.Label(ara, text="Ara", style="Soluk.TLabel").pack(side="left")
        self.v_ara, self.v_eksik = tk.StringVar(), tk.BooleanVar(value=False)
        ttk.Entry(ara, textvariable=self.v_ara, width=34).pack(side="left", padx=8)
        self.v_ara.trace_add("write", lambda *_: self.liste_yenile())
        ttk.Checkbutton(ara, text="Yalnız eksikler", variable=self.v_eksik, command=self.liste_yenile).pack(side="left", padx=8)

        bol = ttk.PanedWindow(s, orient="horizontal")
        bol.pack(fill="both", expand=True)
        sol = tk.Frame(bol, bg=G.KART, highlightbackground=G.CIZGI, highlightthickness=1)
        self.agac = ttk.Treeview(sol, columns=("indeks", "durum"), selectmode="browse")
        for c, et, w, esne in (("#0", "Başlık", 430, True), ("indeks", "İndeks", 110, False), ("durum", "Durum", 100, False)):
            self.agac.heading(c, text=et, anchor="w")
            self.agac.column(c, width=int(w * self.o), minwidth=int(80 * self.o), stretch=esne, anchor="w")
        for ad, renk in (("tamam", G.TAMAM), ("eksik", G.MUREKKEP), ("disi", "#98A2AE"), ("grup", G.ANA_KOYU)):
            self.agac.tag_configure(ad, foreground=renk)
        self.agac.tag_configure("grup", background=G.ZEMIN, font=(G.YAZI, 9, "bold"))
        cubuk = ttk.Scrollbar(sol, orient="vertical", command=self.agac.yview)
        self.agac.configure(yscrollcommand=cubuk.set)
        cubuk.pack(side="right", fill="y")
        self.agac.pack(side="left", fill="both", expand=True)
        self.agac.bind("<<TreeviewSelect>>", self._secildi)
        sag = tk.Frame(bol, bg=G.KART, highlightbackground=G.CIZGI, highlightthickness=1, width=int(500 * self.o))
        self.ayr = G.Kaydirilan(sag)
        self.ayr.pack(fill="both", expand=True)
        sag.pack_propagate(False)
        bol.add(sol, weight=3)
        bol.add(sag, weight=2)
        return s

    def _kategori_degisti(self):
        self.secili_id = None
        self.liste_yenile()

    def liste_yenile(self):
        P, kat, ara = self.proje, self.v_kat.get(), C.I.oz(self.v_ara.get())
        for k, ad in KATEGORILER:
            self.b_kat[k].config(text=f"{ad}  {sum(1 for x in P.kalemler if x['kategori'] == k)}")
        self.agac.delete(*self.agac.get_children())
        gruplar, ilk = {}, None
        for k in sorted((x for x in P.kalemler if x["kategori"] == kat), key=lambda x: x.get("indeks") == "Kapsam dışı"):
            eks, disi = P.eksikler(k), k.get("indeks") == "Kapsam dışı"
            if (self.v_eksik.get() and not eks) or (ara and ara not in C.I.oz(f"{k['id']}{k.get('baslik', '')}{k.get('kaynak', '')}{k.get('doi', '')}")):
                continue
            ust = ""
            if kat == "Atıf":
                ust = gruplar.get(k.get("atif_alan"))
                if ust is None:
                    ust = gruplar[k.get("atif_alan")] = self.agac.insert("", "end", iid=f"g:{k.get('atif_alan')}", open=True, tags=("grup",),
                                                                        text=k.get("atif_alan_baslik") or "Eser belirtilmemiş")
            self.agac.insert(ust, "end", iid=k["id"], text=k.get("baslik") or "(başlıksız)", tags=("disi" if disi else "eksik" if eks else "tamam",),
                             values=("  " + ("Seçilmedi" if k.get("indeks") == "Bilinmiyor" else "" if disi or kat == "Bildiri" else k.get("indeks", "")),
                                     "Kapsam dışı" if disi else "WoS listesi" if eks == [C.WOS_BEKLIYOR] else f"{len(eks)} eksik" if eks else "Tamam"))
            ilk = ilk or k["id"]
        if not (self.secili_id and self.agac.exists(self.secili_id)):
            self.secili_id = ilk
        if self.secili_id:
            self.agac.selection_set(self.secili_id)
            self.agac.see(self.secili_id)
        else:
            self.ayrinti()
        t = sum(1 for k in P.kalemler if k.get("indeks") != "Kapsam dışı" and not P.eksikler(k))
        n = sum(1 for k in P.kalemler if k.get("indeks") != "Kapsam dışı")
        self.durum.set(f"{P.veri.get('ad', '')}  ·  {n} kaydın {t} tanesi tamam")

    def _secildi(self, _=None):
        s = self.agac.selection()
        if s and not s[0].startswith("g:"):
            self.secili_id = s[0]
            self.ayrinti()

    def ayrinti(self):
        """Seçili kaydın ayrıntısı: indeks + gereken belgeler."""
        A, P = self.ayr, self.proje
        k = P.kalem(self.secili_id) if self.secili_id else None
        A.temizle()
        if not k:
            A.yazi(A.ic, {"Bildiri": "Henüz bildiri yok. “Kayıt ekle” ile ekleyin."}.get(self.v_kat.get(), "Gösterilecek kayıt yok."),
                   "Kart.Soluk.TLabel")
            return
        A.yazi(A.ic, k.get("baslik") or "(başlıksız)", "Kart.Alt.TLabel")
        cs = f"{k.get('cilt') or ''}({k.get('sayi') or ''}):{k.get('sayfa') or ''}".replace("()", "").strip(":")
        A.yazi(A.ic, "  ·  ".join(str(x) for x in (k.get("kaynak"), k.get("yil"), cs) if x), "Kart.Soluk.TLabel", pady=(4, 0))
        if k["kategori"] == "Atıf" and k.get("atif_alan_baslik"):
            A.yazi(A.ic, f"Atıf yaptığı eseriniz: {k['atif_alan_baslik']}", "Kart.Soluk.TLabel", pady=(2, 0))
        if k["kategori"] == "Yayın" and k.get("uygunluk"):
            A.yazi(A.ic, k["uygunluk"], "Kart.Tamam.TLabel" if k["uygunluk"].startswith("Uygun") else "Kart.Eksik.TLabel", pady=(6, 0))
            if k.get("kurumlarim"):
                A.yazi(A.ic, f"Yayındaki kurumunuz: {k['kurumlarim']}", "Kart.Soluk.TLabel", pady=(2, 0))
        if k["kategori"] != "Bildiri":
            self._indeks_bolumu(k)
        gerek = P.gerekli(k)
        if k.get("indeks") == "Kapsam dışı":
            A.yazi(A.ic, f"Kapsam dışı: {k.get('kapsam_notu') or 'siz işaretlediniz'}.", "Kart.Soluk.TLabel", pady=(14, 0))
        elif k["kategori"] == "Atıf" and not gerek:
            bekliyor = bool(P.eksikler(k))
            A.yazi(A.ic, "Bu atıf için ayrı belge gerekmez; eserinizin filtrelenmiş WoS atıf listesiyle kanıtlanır. "
                   + ("O liste henüz yüklenmedi." if bekliyor else "Liste yüklendi; bu atıfın listede göründüğünü kontrol edin."),
                   "Kart.Eksik.TLabel" if bekliyor else "Kart.Tamam.TLabel", pady=(14, 0))
            ttk.Button(A.ic, text="Eserin atıf listesine git", style="Kucuk.TButton",
                       command=lambda: self.kayda_git(k["atif_alan"])).pack(anchor="w", pady=(6, 0))
            self._belge_satiri(k, "ATIF_TAM_METIN", istege_bagli=True)
        elif k["kategori"] == "Atıf alan eser" and not gerek:
            A.yazi(A.ic, "WoS atıf listesi gerekmez. Bu esere yapılan atıflar tek tek belgelenir.", "Kart.Soluk.TLabel", pady=(14, 0))
        for tur in gerek:
            self._belge_satiri(k, tur)
        alt = ttk.Frame(A.ic, style="Kart.TFrame")
        alt.pack(fill="x", pady=(22, 0))
        ttk.Button(alt, text="Listeden çıkar", style="Metin.TButton", command=lambda: self._sil(k)).pack(side="right")
        if any(b["kalem"] == k["id"] for b in P.belgeler):
            ttk.Button(alt, text="Klasörünü aç", style="Metin.TButton", command=lambda: dosya_ac(P.kalem_klasoru(k))).pack(side="right")

    def _indeks_bolumu(self, k):
        A = self.ayr
        f = ttk.Frame(A.ic, style="Kart.TFrame")
        f.pack(fill="x", pady=(14, 0))
        ttk.Label(f, text="Dergi indeksi", style="Kart.TLabel").pack(side="left")
        v = tk.StringVar(value="Seçin…" if k.get("indeks") == "Bilinmiyor" else k.get("indeks"))
        cb = ttk.Combobox(f, textvariable=v, values=C.INDEKSLER[1:], state="readonly", width=14)
        cb.pack(side="left", padx=8)
        cb.bind("<<ComboboxSelected>>", lambda _: self._indeks_sec(k, v.get()))
        cb.bind("<MouseWheel>", lambda _: "break")  # kaydırırken yanlışlıkla değişmesin
        if k["kategori"] == "Yayın" and C.sci_mi(k.get("indeks")):
            q = tk.StringVar(value=k.get("q") or "Q?")
            cq = ttk.Combobox(f, textvariable=q, values=list(PU.Q_KATSAYI), state="readonly", width=4)
            cq.pack(side="left")
            cq.bind("<MouseWheel>", lambda _: "break")
            cq.bind("<<ComboboxSelected>>", lambda _: (k.update(q=q.get()), self.proje.kaydet()))
        ad, url = C.belge_linkleri(k, "WOS_DERGI")[0]
        ttk.Button(f, text="Kontrol et", style="Kucuk.TButton", command=lambda: self._link_ac(k, "WOS_DERGI", url)).pack(side="left", padx=4)
        if k.get("indeks_kaynak") == "UBYT listesi":
            A.yazi(A.ic, "Öneri, TÜBİTAK UBYT 2026 dergi listesinden." + (" Dergi WoS'ta ESCI kapsamında olabilir; kontrol edin."
                                                                         if k["indeks"] == "Scopus" else ""), "Kart.Soluk.TLabel", pady=(4, 0))
        elif k.get("indeks") == "Bilinmiyor":
            A.yazi(A.ic, "Dergi hazır listede yok. “Kontrol et” ile WoS dergi listesine bakıp seçin; orada yoksa Scopus ve TR Dizin'e bakın.",
                   "Kart.Eksik.TLabel", pady=(4, 0))

    def _indeks_sec(self, k, ind):
        n = self.proje.indeks_ata(k, ind)
        self.liste_yenile()
        if n > 1:
            self.durum.set(f"“{ind}” aynı dergideki {n} kayda uygulandı.")

    def _belge_satiri(self, k, tur, istege_bagli=False):
        A, P = self.ayr, self.proje
        bs = P.belgeleri(k, tur)
        b = bs[-1] if bs else None
        eksik = any(e.startswith(C.BELGE_TURLERI[tur]) for e in P.eksikler(k))
        tk.Frame(A.ic, bg=G.CIZGI, height=1).pack(fill="x", pady=(14, 10))
        f = ttk.Frame(A.ic, style="Kart.TFrame")
        f.pack(fill="x")
        isaret, stil = ("✓", "Kart.Tamam.TLabel") if b and not eksik else ("!", "Kart.Eksik.TLabel") if b else ("○", "Kart.Soluk.TLabel")
        ttk.Label(f, text=isaret, style=stil, width=2).pack(side="left")
        ttk.Label(f, text=C.BELGE_TURLERI[tur] + ("  (isteğe bağlı)" if istege_bagli else ""), style="Kart.TLabel").pack(side="left")
        ic = ttk.Frame(A.ic, style="Kart.TFrame", padding=(int(20 * self.o), 4, 0, 0))
        ic.pack(fill="x")
        gir = int(24 * self.o)
        if tur == "ATIF_TAM_METIN" and b:
            self._rapor(ic, k, b, gir)
        elif b:
            baska = "" if b["kalem"] == k["id"] else f"  (aynı dergi, {b['kalem']} kaydından)"
            A.yazi(ic, Path(b["dosya"]).name + baska, "Kart.Soluk.TLabel", gir)
            if tur in C.LINKLI:
                A.yazi(ic, b["link"] or "Bağlantı eksik: belgenin alındığı sayfanın adresi de istenir.",
                       "Kart.Soluk.TLabel" if b["link"] else "Kart.Eksik.TLabel", gir)
        elif tur in REHBER:
            A.yazi(ic, REHBER[tur], "Kart.Soluk.TLabel", gir)
        d = ttk.Frame(ic, style="Kart.TFrame")
        d.pack(anchor="w", pady=(6, 0))
        if b:
            ttk.Button(d, text="PDF'i aç" if b["dosya"].endswith(".pdf") else "Aç", style="Kucuk.TButton",
                       command=lambda: dosya_ac(P.klasor / b["dosya"])).pack(side="left", padx=(0, 6))
            if tur in C.LINKLI and not b["link"]:
                ttk.Button(d, text="Bağlantı ekle", style="Kucuk.TButton", command=lambda: self._link_yaz(k, tur, b)).pack(side="left", padx=(0, 6))
        else:
            for ad, url in C.belge_linkleri(k, tur):
                ttk.Button(d, text=ad, style="Kucuk.TButton", command=lambda u=url: self._link_ac(k, tur, u)).pack(side="left", padx=(0, 6))
        ttk.Button(d, text="Değiştir" if b else "Yükle", style="Kucuk.TButton",
                   command=lambda: self._yukle(k, tur, b)).pack(side="left")

    def _rapor(self, ic, k, b, gir):
        A, r, durum = self.ayr, b.get("rapor") or {}, b.get("durum")
        if durum == "tam":
            A.yazi(ic, f"Atıf bulundu ve işaretlendi. Metinde: sayfa {sayfalar(r['metin_ici'])} · Kaynakçada: sayfa {sayfalar(r['kaynakca'])}"
                   + (f" · Kaynak no: {r['numara']}" if r.get("numara") else ""), "Kart.Tamam.TLabel", gir)
        elif durum == "onaylandi":
            A.yazi(ic, "Siz kontrol edip onayladınız.", "Kart.Tamam.TLabel", gir)
        for u in r.get("uyarilar", []) if durum != "onaylandi" else []:
            A.yazi(ic, u, "Kart.Eksik.TLabel", gir, pady=(2, 0))
        for ad, liste in (("Metin", r.get("metin_ici", [])), ("Kaynakça", r.get("kaynakca", []))):
            for x in liste[:3]:
                m = x["metin"]
                A.yazi(ic, f"{ad}, s. {x['sayfa']}: “{m[:220]}{'…' if len(m) > 220 else ''}”", "Kart.Soluk.TLabel", gir, pady=(4, 0))
            if len(liste) > 3:
                A.yazi(ic, f"ve {len(liste) - 3} yerde daha.", "Kart.Soluk.TLabel", gir)
        for t, y in (r.get("anahtar") or {}).items():
            yer = [f"{ad} s. {', '.join(map(str, y[a]))}" for a, ad in (("metin", "metinde"), ("kaynakca", "kaynakçada")) if y.get(a)]
            A.yazi(ic, f"“{t}”: " + (" · ".join(yer) if yer else "geçmiyor"), "Kart.Soluk.TLabel", gir, pady=(4, 0))
        if durum in ("kismi", "yok", "taranmis"):
            ttk.Button(ic, text="PDF'i kontrol ettim, onayla", style="Kucuk.TButton",
                       command=lambda: (b.update(durum="onaylandi"), self.proje.kaydet(), self.liste_yenile())).pack(anchor="w", pady=(6, 0))

    # -- bağlantı ve yükleme
    def _link_ac(self, k, tur, url):
        if "webofscience" in url:
            self.clipboard_clear()
            self.clipboard_append(C.wos_sorgusu(k))
            self.durum.set(f"WoS sorgusu panoda: {C.wos_sorgusu(k)}. Arama kutusuna Ctrl+V ile yapıştırın.")
        else:
            self.son_link[(k["id"], tur)] = url
        webbrowser.open(url)

    def _link_sor(self, k, tur):
        try:
            pano = self.clipboard_get().strip()
        except tk.TclError:
            pano = ""
        oneri = pano if pano.startswith("http") and len(pano) < 2000 else self.son_link.get((k["id"], tur), "")
        ek = " WoS'ta “Copy Query Link” ile alınır." if tur.startswith("WOS_") and "LISTE" in tur else ""
        while True:
            link = simpledialog.askstring("Kanıt bağlantısı", f"{C.BELGE_TURLERI[tur]}: bu belgenin alındığı sayfanın adresi.{ek}",
                                          initialvalue=oneri, parent=self)
            if not link or link.strip().lower().startswith(("http://", "https://")):
                return (link or "").strip()
            oneri = link
            messagebox.showinfo("Bağlantı", "Adres http:// ya da https:// ile başlamalı.", parent=self)

    def _link_yaz(self, k, tur, b):
        if link := self._link_sor(k, tur):
            b["link"] = link
            self.proje.kaydet()
            self.liste_yenile()

    def _yukle(self, k, tur, eski):
        pdf_mi = tur in ("ATIF_TAM_METIN", "TAM_METIN")
        yol = filedialog.askopenfilename(title=C.BELGE_TURLERI[tur], filetypes=[("PDF", "*.pdf")] + ([] if pdf_mi else [
            ("Görüntü ve belge", "*.png *.jpg *.jpeg *.docx"), ("Tümü", "*.*")]))
        if not yol:
            return
        if tur == "ATIF_TAM_METIN":
            return self.pdf_isle([Path(yol)], hedef=k)
        link = self._link_sor(k, tur) if tur in C.LINKLI else C.makale_linki(k) if tur == "TAM_METIN" else ""
        if eski and eski["kalem"] == k["id"]:
            self.proje.belge_sil(eski)
        self.proje.dosya_ekle(k, tur, Path(yol), link)
        self.liste_yenile()

    def toplu_yukle(self):
        if self.mesgul:
            return
        yollar = filedialog.askopenfilenames(title="İndirdiğiniz makale PDF'lerini seçin (birden çok seçebilirsiniz)", filetypes=[("PDF", "*.pdf")])
        if yollar:
            self.pdf_isle([Path(y) for y in yollar])

    def pdf_isle(self, yollar: list[Path], hedef: dict | None = None):
        """Her PDF'i ait olduğu kayıtlara bağlar ve işaretler. hedef: kullanıcı belirli bir kaydın 'Yükle' düğmesine bastıysa."""
        P = self.proje
        terimler = P.veri.get("terimler", [])
        aday = [k for k in P.kalemler if k["kategori"] in ("Atıf", "Yayın") and k.get("indeks") != "Kapsam dışı"]
        pen = self._bekleme("PDF'ler işleniyor…")

        def tanimla(bildir):
            out = []
            for n, y in enumerate(yollar, 1):
                bildir(f"PDF tanınıyor ({n}/{len(yollar)}): {y.name}")
                try:
                    out.append((y, C.I.eslesenler(y, aday), None))
                except (C.I.PdfHatasi, OSError) as e:
                    out.append((y, [], str(e)))
            return out

        def tanindi(liste, hata):
            pen.destroy()
            if hata:
                raise hata
            isler, sonuc = [], []
            for y, ks, h in liste:
                if h:
                    sonuc.append((y, None, "hata", h))
                    continue
                if hedef is not None and hedef not in ks:
                    if ks and not messagebox.askyesno("Başka bir makale olabilir", f"{y.name}\n\nBu PDF şu makaleye benziyor:\n“{ks[0]['baslik']}”\n\n"
                                                      f"Yine de seçili kayda eklensin mi?\n“{hedef['baslik']}”", parent=self):
                        continue
                    ks = [hedef]
                if not ks:
                    ks = self._elle_esle(y)
                    if not ks:
                        sonuc.append((y, None, "atlandi", "Listenizdeki bir makaleyle eşleşmedi."))
                        continue
                isler.append((y, ks))
            self._pdf_isaretle(isler, sonuc, terimler)

        self.arka_planda(tanimla, tanindi)

    def _pdf_isaretle(self, isler, sonuc, terimler):
        P = self.proje
        if not isler:
            return self._sonuc_goster(sonuc) if sonuc else None
        pen = self._bekleme("Atıflar aranıyor ve işaretleniyor…")

        def is_(bildir):
            for y, ks in isler:
                for k in ks:
                    bildir(f"İşaretleniyor: {k['id']}  {k.get('baslik', '')[:70]}")
                    try:
                        if k["kategori"] == "Atıf":
                            b = P.atif_pdf_ekle(k, y, terimler)
                            sonuc.append((y, k, b["durum"], b["rapor"]))
                        else:
                            for b in P.belgeleri(k, "TAM_METIN"):
                                P.belge_sil(b)
                            P.dosya_ekle(k, "TAM_METIN", y, C.makale_linki(k))
                            sonuc.append((y, k, "yayin", "Yayınınızın PDF'i olarak eklendi."))
                    except (C.I.PdfHatasi, OSError) as e:
                        sonuc.append((y, k, "hata", str(e)))

        def bitti(_, hata):
            pen.destroy()
            if hata:
                raise hata
            ilk = next((k for _, k, _, _ in sonuc if k), None)
            if ilk:
                self.kayda_git(ilk["id"])
            if len(sonuc) > 1 or not ilk or sonuc[0][2] == "hata":
                self._sonuc_goster(sonuc)

        self.arka_planda(is_, bitti)

    def _bekleme(self, metin):
        p = tk.Toplevel(self, bg=G.KART)
        p.title("")
        p.transient(self)
        p.resizable(False, False)
        p.protocol("WM_DELETE_WINDOW", lambda: None)
        ic = ttk.Frame(p, style="Kart.TFrame", padding=28)
        ic.pack()
        ttk.Label(ic, text=metin, style="Kart.Alt.TLabel").pack(anchor="w")
        ttk.Label(ic, textvariable=self.durum, style="Kart.Soluk.TLabel", width=70).pack(anchor="w", pady=(6, 12))
        c = ttk.Progressbar(ic, mode="indeterminate")
        c.pack(fill="x")
        c.start(12)
        self._ortala(p)
        p.grab_set()
        return p

    def _ortala(self, p):
        p.update_idletasks()
        p.geometry(f"+{self.winfo_rootx() + (self.winfo_width() - p.winfo_reqwidth()) // 2}+"
                   f"{self.winfo_rooty() + max(20, (self.winfo_height() - p.winfo_reqheight()) // 3)}")

    def _elle_esle(self, yol):
        """Tanınamayan PDF için kaydı kullanıcı seçer."""
        aday = [k for k in self.proje.kalemler if k["kategori"] in ("Atıf", "Yayın") and k.get("indeks") != "Kapsam dışı"]
        adlar = [f"{k['id']}  {k.get('baslik', '')[:110]}" for k in aday]
        p = tk.Toplevel(self, bg=G.KART)
        p.title("Bu PDF hangi makale?")
        p.transient(self)
        ic = ttk.Frame(p, style="Kart.TFrame", padding=20)
        ic.pack(fill="both", expand=True)
        ttk.Label(ic, text=yol.name, style="Kart.Alt.TLabel").pack(anchor="w")
        ttk.Label(ic, text="İçinde listenizdeki bir DOI ya da başlık bulunamadı. Makaleyi seçin ya da atlayın.", style="Kart.Soluk.TLabel").pack(anchor="w", pady=(2, 10))
        v, sec = tk.StringVar(), []
        ttk.Entry(ic, textvariable=v).pack(fill="x")
        lb = tk.Listbox(ic, width=100, height=14, relief="flat", highlightthickness=1, highlightbackground=G.CIZGI, activestyle="none",
                        selectbackground=G.ANA_ACIK, selectforeground=G.MUREKKEP)
        lb.pack(fill="both", expand=True, pady=8)

        def doldur(*_):
            lb.delete(0, "end")
            for a in adlar:
                if C.I.oz(v.get()) in C.I.oz(a):
                    lb.insert("end", a)

        def tamam(*_):
            if lb.curselection():
                k = self.proje.kalem(lb.get(lb.curselection()[0]).split(" ", 1)[0])
                sec.extend(x for x in aday if x is k or (k.get("doi") and x.get("doi") == k["doi"]))
                p.destroy()

        v.trace_add("write", doldur)
        doldur()
        lb.bind("<Double-1>", tamam)
        d = ttk.Frame(ic, style="Kart.TFrame")
        d.pack(anchor="e")
        ttk.Button(d, text="Atla", command=p.destroy).pack(side="left", padx=8)
        ttk.Button(d, text="Bu makale", style="Ana.TButton", command=tamam).pack(side="left")
        self._ortala(p)
        p.grab_set()
        self.wait_window(p)
        return sec

    def _sonuc_goster(self, sonuc):
        p = tk.Toplevel(self, bg=G.KART)
        p.title("Yükleme sonucu")
        p.transient(self)
        p.geometry(f"{int(760 * self.o)}x{int(460 * self.o)}")
        iyi = sum(1 for x in sonuc if x[2] in ("tam", "yayin"))
        alt = ttk.Frame(p, style="Kart.TFrame", padding=(20, 10))
        alt.pack(side="bottom", fill="x")
        ttk.Button(alt, text="Tamam", style="Ana.TButton", command=p.destroy).pack(side="right")
        kay = G.Kaydirilan(p)
        kay.pack(fill="both", expand=True)
        p.update_idletasks()
        kay.yazi(kay.ic, f"{iyi} tamam" + (f", {len(sonuc) - iyi} kontrol edilmeli" if len(sonuc) > iyi else ""), "Kart.Baslik.TLabel")
        for y, k, durum, r in sorted(sonuc, key=lambda x: x[2] in ("tam", "yayin")):
            kay.yazi(kay.ic, f"{k['id']}  {k.get('baslik', '')}" if k else y.name, pady=(14, 0))
            if durum == "tam":
                m = f"Atıf işaretlendi. Metinde: sayfa {sayfalar(r['metin_ici'])} · Kaynakçada: sayfa {sayfalar(r['kaynakca'])}"
            else:
                m = r if isinstance(r, str) else " ".join(r["uyarilar"])
            kay.yazi(kay.ic, m, "Kart.Tamam.TLabel" if durum in ("tam", "yayin") else "Kart.Eksik.TLabel")
            if k:
                ttk.Button(kay.ic, text="Kayda git", style="Kucuk.TButton", command=lambda i=k["id"]: (p.destroy(), self.kayda_git(i))).pack(anchor="w", pady=(4, 0))
        self._ortala(p)

    def kayda_git(self, kid):
        k = self.proje.kalem(kid)
        if k:
            self.v_kat.set(k["kategori"])
            self.v_ara.set("")
            self.v_eksik.set(False)
            self.secili_id = kid
            self.git(2)

    def _sil(self, k):
        if messagebox.askyesno("Listeden çıkar", f"“{k.get('baslik', '')[:120]}”\n\nKayıt listeden çıkarılsın mı? Yüklediğiniz dosyalar klasörde kalır.", parent=self):
            self.proje.kalem_sil(k["id"])
            self.secili_id = None
            self.liste_yenile()

    def kayit_ekle(self):
        kat = self.v_kat.get()
        ad = {"Atıf": "atıf", "Yayın": "yayın", "Bildiri": "bildiri", "Atıf alan eser": "atıf alan eser"}[kat]
        p = tk.Toplevel(self, bg=G.KART)
        p.title(f"Yeni {ad}")
        p.transient(self)
        ic = ttk.Frame(p, style="Kart.TFrame", padding=20)
        ic.pack()
        alan = {}
        for i, (a, et) in enumerate([("baslik", "Başlık"), ("kaynak", "Etkinlik" if kat == "Bildiri" else "Dergi"), ("doi", "DOI")]
                                    + ([] if kat == "Bildiri" else [("issn", "ISSN")])
                                    + [("cilt", "Cilt"), ("sayi", "Sayı"), ("sayfa", "Sayfa"), ("yil", "Yıl"), ("yazarlar", "Yazarlar (; ile ayırın)")]):
            alan[a] = tk.StringVar(value=self.ayar["yil"] if a == "yil" else "")
            ttk.Label(ic, text=et, style="Kart.TLabel").grid(row=i, column=0, sticky="w", pady=3, padx=(0, 12))
            ttk.Entry(ic, textvariable=alan[a], width=60).grid(row=i, column=1, pady=3)
        eserler = {f"{k['id']}  {k.get('baslik', '')[:80]}": k for k in self.proje.kalemler if k["kategori"] == "Atıf alan eser"}
        v_eser = tk.StringVar(value=next(iter(eserler), ""))
        if kat == "Atıf":
            ttk.Label(ic, text="Atıf yaptığı eseriniz", style="Kart.TLabel").grid(row=20, column=0, sticky="w", pady=3)
            ttk.Combobox(ic, textvariable=v_eser, values=list(eserler), state="readonly", width=58).grid(row=20, column=1, pady=3)
        hata = ttk.Label(ic, style="Kart.Hata.TLabel")
        hata.grid(row=21, column=1, sticky="w")

        def ekle():
            d = {a: v.get().strip() for a, v in alan.items()}
            d["doi"] = C.doi_temiz(d["doi"])
            if not d["baslik"]:
                return hata.config(text="Başlık gerekli.")
            if kat == "Atıf":
                if v_eser.get() not in eserler:
                    return hata.config(text="Önce atıf alan eserinizi ekleyin.")
                e = eserler[v_eser.get()]
                d.update(atif_alan=e["id"], atif_alan_baslik=e.get("baslik", ""))
            if kat in ("Yayın", "Bildiri"):
                d["yazar_sayisi"] = len([y for y in d["yazarlar"].split(";") if y.strip()]) or 1
            if kat == "Yayın":
                d["uygunluk"] = C.uygunluk(d, int(self.ayar["yil"]))
            if kat != "Bildiri":
                d["indeks"] = C.indeks_oner(d)
                d["indeks_kaynak"] = "UBYT listesi" if d["indeks"] != "Bilinmiyor" else ""
            k = self.proje.kalem_ekle({"kategori": kat, **d}, anahtar=(f"{d['atif_alan']}<-{d['doi']}" if kat == "Atıf" else d["doi"]) if d["doi"] else None)
            self.proje.kaydet()
            p.destroy()
            self.kayda_git(k["id"])

        ttk.Button(ic, text="Ekle", style="Ana.TButton", command=ekle).grid(row=22, column=1, sticky="e", pady=(12, 0))
        self._ortala(p)
        p.grab_set()

    # ------------------------------------------------------------------ 3 · Başvuru dosyası
    def _sayfa_dosya(self):
        s = ttk.Frame(self.govde, padding=(16, 16, 16, 4))
        ust = ttk.Frame(s)
        ust.pack(fill="x")
        self.k_ozet = G.kart(ust)
        self.k_ozet.dis.pack(side="left", fill="both", expand=True, padx=(0, 12))
        self.k_puan = G.kart(ust)
        self.k_puan.dis.pack(side="left", fill="both", expand=True)
        d = ttk.Frame(s)
        d.pack(fill="x", pady=14)
        ttk.Button(d, text="Excel kanıt listesini oluştur", style="Ana.TButton", command=self.excel).pack(side="left")
        ttk.Button(d, text="Belge klasörünü aç", command=lambda: dosya_ac(self.proje.klasor)).pack(side="left", padx=8)
        ttk.Label(s, text="Eksikler", style="Alt.TLabel").pack(anchor="w", pady=(4, 0))
        ttk.Label(s, text="Tamamlamak için satıra çift tıklayın.", style="Soluk.TLabel").pack(anchor="w", pady=(0, 6))
        f = tk.Frame(s, bg=G.KART, highlightbackground=G.CIZGI, highlightthickness=1)
        f.pack(fill="both", expand=True)
        self.eksik = ttk.Treeview(f, columns=("baslik", "eksik"), show="headings")
        for c, et, w in (("baslik", "Kayıt", 520), ("eksik", "Eksik olan", 520)):
            self.eksik.heading(c, text=et, anchor="w")
            self.eksik.column(c, width=int(w * self.o), anchor="w")
        cubuk = ttk.Scrollbar(f, orient="vertical", command=self.eksik.yview)
        self.eksik.configure(yscrollcommand=cubuk.set)
        cubuk.pack(side="right", fill="y")
        self.eksik.pack(fill="both", expand=True)
        self.eksik.bind("<Double-1>", lambda _: self.eksik.selection() and self.kayda_git(self.eksik.selection()[0]))
        return s

    def ozet_yenile(self):
        P = self.proje
        icinde = [k for k in P.kalemler if k.get("indeks") != "Kapsam dışı"]
        eks = [(k, e) for k in icinde if (e := P.eksikler(k))]
        for w in (*self.k_ozet.winfo_children(), *self.k_puan.winfo_children()):
            w.destroy()
        yaz = lambda ust, m, stil="Kart.TLabel", **p: ttk.Label(ust, text=m, style=stil, justify="left", wraplength=int(520 * self.o)).pack(anchor="w", **p)
        yaz(self.k_ozet, "Belgeler", "Kart.Soluk.TLabel")
        yaz(self.k_ozet, f"{len(icinde) - len(eks)} / {len(icinde)} tamam", "Kart.Sayi.TLabel")
        for kat, ad in KATEGORILER:
            n = sum(1 for k in icinde if k["kategori"] == kat)
            if n:
                yaz(self.k_ozet, f"{ad}: {n - sum(1 for k, _ in eks if k['kategori'] == kat)} / {n}", "Kart.Soluk.TLabel")
        r = PU.hesapla(P.kalemler, self.ayar.get("puan") or {})
        v = r["senaryo"]["Yalnız uygun görünenler"]
        bilinmeyen = sum(1 for k in icinde if k["kategori"] in ("Yayın", "Atıf") and k.get("indeks") == "Bilinmiyor")
        yaz(self.k_puan, "Tahmini puan", "Kart.Soluk.TLabel")
        sayi = lambda x: f"{x:.1f}".replace(".", ",")
        yaz(self.k_puan, sayi(v["toplam"]), "Kart.Sayi.TLabel")
        yaz(self.k_puan, f"{r['ayar']['esik']} puan eşiği geçildi." if v["esik_gecti"] else f"{r['ayar']['esik']} puan eşiğine {sayi(v['eksik'])} puan var.",
            "Kart.Tamam.TLabel" if v["esik_gecti"] else "Kart.Eksik.TLabel")
        yaz(self.k_puan, " · ".join(f"{t} {sayi(p)}" for t, p in v["puan"].items()) or "Henüz puanlanan kayıt yok.", "Kart.Soluk.TLabel")
        if bilinmeyen:
            yaz(self.k_puan, f"İndeksi seçilmemiş {bilinmeyen} kayıt puana katılmadı.", "Kart.Eksik.TLabel")
        qsuz = sum(1 for k in icinde if k["kategori"] == "Yayın" and C.sci_mi(k.get("indeks")) and not k.get("q"))
        if qsuz:
            yaz(self.k_puan, f"Q dilimi seçilmemiş {qsuz} SCI yayını Q4 sayıldı.", "Kart.Eksik.TLabel")
        yaz(self.k_puan, "Fen, mühendislik ve sağlık alanlarının katsayılarıyla hesaplanır; kesin puanı YÖKSİS belirler.", "Kart.Soluk.TLabel")
        self.eksik.delete(*self.eksik.get_children())
        for k, e in eks:
            if e != [C.WOS_BEKLIYOR]:  # eserin kendi satırında zaten görünüyor
                self.eksik.insert("", "end", iid=k["id"], values=(f"{k['id']}  {k.get('baslik', '')}",
                                                                  "  " + e[0] + (f" ve {len(e) - 1} eksik daha" if len(e) > 1 else "")))
        self.durum.set("Belgeler: " + str(P.klasor))

    def excel(self):
        dosya_ac(C.excel_yaz(self.proje))


if __name__ == "__main__":
    Uygulama().mainloop()
