# -*- coding: utf-8 -*-
# Copyright (C) 2026 Kürşat Hasözdemir
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Görünüm: renkler, yazı tipleri ve küçük arayüz parçaları."""
from __future__ import annotations

import sys
import tkinter as tk
import tkinter.font  # noqa: F401
from tkinter import ttk

ZEMIN, KART, CIZGI = "#F4F6F8", "#FFFFFF", "#D8DEE6"
MUREKKEP, SOLUK = "#1C2733", "#5F6C7B"
ANA, ANA_KOYU, ANA_ACIK = "#1D5B79", "#164760", "#E3EEF3"
TAMAM, EKSIK, HATA = "#1E7B4D", "#A65A00", "#B3261E"
YAZI = "Segoe UI" if sys.platform.startswith("win") else "Helvetica"


def olcek_ayarla():
    """Windows'ta yüksek çözünürlüklü ekranlarda bulanık yazıyı önler (pencere açılmadan çağrılır)."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


def tema(kok: tk.Tk):
    s = ttk.Style(kok)
    s.theme_use("clam")
    kok.configure(bg=ZEMIN)
    for ad in ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkMenuFont", "TkCaptionFont"):
        tk.font.nametofont(ad, root=kok).configure(family=YAZI, size=10, weight="normal")
    kok.option_add("*Listbox.font", "TkDefaultFont")
    o = kok.winfo_fpixels("1i") / 96
    s.configure(".", background=ZEMIN, foreground=MUREKKEP, font=(YAZI, 10), bordercolor=CIZGI, lightcolor=CIZGI,
                darkcolor=CIZGI, troughcolor=ZEMIN, focuscolor=ANA)
    s.configure("Kart.TFrame", background=KART)
    s.configure("Ust.TFrame", background=KART)
    for ad, ayar in {"TLabel": {}, "Soluk.TLabel": {"foreground": SOLUK}, "Baslik.TLabel": {"font": (YAZI, 15, "bold")},
                     "Alt.TLabel": {"font": (YAZI, 11, "bold")}, "Tamam.TLabel": {"foreground": TAMAM},
                     "Eksik.TLabel": {"foreground": EKSIK}, "Hata.TLabel": {"foreground": HATA},
                     "Sayi.TLabel": {"font": (YAZI, 20, "bold")}}.items():
        s.configure(ad, **ayar)
        s.configure("Kart." + ad, background=KART, **ayar)
    duz = dict(padding=(int(10 * o), int(4 * o)), relief="solid", borderwidth=1, width=0, anchor="center")
    kucuk = {**duz, "padding": (int(6 * o), int(1 * o))}
    s.configure("TButton", background=KART, foreground=MUREKKEP, **duz)
    s.map("TButton", background=[("disabled", ZEMIN), ("pressed", CIZGI), ("active", ANA_ACIK)], foreground=[("disabled", "#9AA5B1")])
    s.configure("Ana.TButton", background=ANA, foreground="white", bordercolor=ANA, font=(YAZI, 10, "bold"), **duz)
    s.map("Ana.TButton", background=[("disabled", "#A9BBC6"), ("pressed", ANA_KOYU), ("active", ANA_KOYU)], foreground=[("disabled", "white")])
    s.configure("Kucuk.TButton", background=KART, foreground=ANA, **kucuk)
    s.map("Kucuk.TButton", background=[("active", ANA_ACIK)])
    s.configure("Metin.TButton", background=KART, foreground=SOLUK, **{**kucuk, "relief": "flat", "borderwidth": 0})
    s.map("Metin.TButton", background=[("active", ANA_ACIK)])
    for ad, zemin in (("Adim.TRadiobutton", KART), ("Dilim.TRadiobutton", ZEMIN)):
        s.layout(ad, [("Radiobutton.padding", {"children": [("Radiobutton.label", {"sticky": "nswe"})], "sticky": "nswe"})])
        s.configure(ad, background=zemin, foreground=SOLUK, padding=(int(10 * o), int(5 * o)))
        s.map(ad, background=[("selected", ANA_ACIK), ("active", ANA_ACIK)], foreground=[("selected", ANA_KOYU), ("active", ANA_KOYU)])
    s.configure("TEntry", fieldbackground="white", padding=6)
    s.configure("TCombobox", fieldbackground="white", padding=5, arrowsize=14)
    s.map("TCombobox", fieldbackground=[("readonly", "white")], selectbackground=[("readonly", "white")],
          selectforeground=[("readonly", MUREKKEP)])
    s.configure("TCheckbutton", background=ZEMIN, indicatorsize=int(12 * o), indicatormargin=(0, 0, int(6 * o), 0))
    s.map("TCheckbutton", background=[("active", ZEMIN)])
    satir = tk.font.Font(root=kok, family=YAZI, size=10).metrics("linespace") + 12
    s.configure("Treeview", background=KART, fieldbackground=KART, rowheight=satir, borderwidth=0)
    s.configure("Treeview.Heading", background=ZEMIN, foreground=SOLUK, relief="flat", padding=(6, 6), font=(YAZI, 9))
    s.map("Treeview", background=[("selected", ANA_ACIK)], foreground=[("selected", MUREKKEP)])
    s.configure("Horizontal.TProgressbar", background=ANA, troughcolor=CIZGI, borderwidth=0, thickness=6)
    s.configure("Vertical.TScrollbar", background=CIZGI, arrowcolor=SOLUK, borderwidth=0, relief="flat")


def kart(ust, **p) -> tk.Frame:
    """Beyaz, ince çerçeveli bölüm; içerik döndürülen çerçeveye konur."""
    dis = tk.Frame(ust, bg=KART, highlightbackground=CIZGI, highlightthickness=1)
    ic = ttk.Frame(dis, style="Kart.TFrame", padding=p.pop("padding", 16))
    ic.pack(fill="both", expand=True)
    ic.dis = dis
    return ic


class Kaydirilan(ttk.Frame):
    """Dikey kaydırılabilen beyaz bölüm. İçerik .ic çerçevesine konur; etiketler genişliğe göre satır kırar."""

    def __init__(self, ust):
        super().__init__(ust, style="Kart.TFrame")
        self.tuval = tk.Canvas(self, bg=KART, highlightthickness=0, borderwidth=0)
        cubuk = ttk.Scrollbar(self, orient="vertical", command=self.tuval.yview)
        self.tuval.configure(yscrollcommand=cubuk.set)
        cubuk.pack(side="right", fill="y")
        self.tuval.pack(side="left", fill="both", expand=True)
        self.ic = ttk.Frame(self.tuval, style="Kart.TFrame", padding=16)
        self._p = self.tuval.create_window((0, 0), window=self.ic, anchor="nw")
        self.ic.bind("<Configure>", lambda e: self.tuval.configure(scrollregion=self.tuval.bbox("all")))
        self.tuval.bind("<Configure>", self._genislik)
        self.bind("<Enter>", lambda e: self.bind_all("<MouseWheel>", self._teker))
        self.bind("<Leave>", lambda e: self.unbind_all("<MouseWheel>"))
        self.kirilan = []

    def _teker(self, e):
        if self.ic.winfo_height() > self.tuval.winfo_height():
            self.tuval.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")

    def _genislik(self, e):
        self.tuval.itemconfigure(self._p, width=e.width)
        for et, pay in self.kirilan:
            et.configure(wraplength=max(120, e.width - 40 - pay))

    def temizle(self):
        for w in self.ic.winfo_children():
            w.destroy()
        self.kirilan = []
        self.tuval.yview_moveto(0)

    def yazi(self, ust, metin, stil="Kart.TLabel", girinti=0, **p):
        et = ttk.Label(ust, text=metin, style=stil, justify="left", wraplength=max(120, self.tuval.winfo_width() - 40 - girinti))
        et.pack(anchor="w", **p)
        self.kirilan.append((et, girinti))
        return et
