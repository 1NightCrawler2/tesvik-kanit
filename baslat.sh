#!/usr/bin/env bash
cd "$(dirname "$0")" || exit 1
if ! .venv/bin/python -c "import tkinter, requests, openpyxl, pymupdf" 2>/dev/null; then
  if ! python3 -c "import sys, tkinter; sys.exit(sys.version_info < (3, 10))" 2>/dev/null; then
    echo "Python 3.10+ ve tkinter gerekli (python.org kurulumu ya da python3-tk paketi)."
    exit 1
  fi
  echo "İlk kurulum yapılıyor…"
  python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt || exit 1
fi
.venv/bin/python tesvik_kanit.py
