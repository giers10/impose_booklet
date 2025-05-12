#!/usr/bin/env python3
"""
impose_booklet.py

Reorders pages einer Eingabe-PDF mit A5-Einzelseiten zu Booklet-Signaturen
für den Duplexdruck auf A4 (Booklet-Faltung), schneidet optional
einen festen Rand ab und unterstützt einen Manga-Modus (Reihenfolge gespiegelt).

Beispiel:
  python impose_booklet.py input.pdf output.pdf --sheets 5 --trim 5 --skip-trim 1 --manga-mode
"""
import argparse
import os
import tempfile

import fitz    # PyMuPDF: pip install pymupdf
from pypdf import PdfReader, PdfWriter  # pip install pypdf

# Umrechnung Millimeter → Punkte (1 pt = 1/72 in, 1 in = 25.4 mm)
MM_TO_PT = 72.0 / 25.4

def trim_pdf(input_path: str, skip_pages: set, trim_mm: float) -> str:
    """
    Trimmt jede Seite am Rand um trim_mm mm (alle außer skip_pages, 1-basiert).
    Gibt Pfad zur neuen, zugeschnittenen PDF zurück.
    """
    doc = fitz.open(input_path)
    trim_pt = trim_mm * MM_TO_PT

    for idx, page in enumerate(doc, start=1):
        if idx in skip_pages:
            continue
        full = page.rect
        page.set_cropbox(fitz.Rect(
            full.x0 + trim_pt,
            full.y0 + trim_pt,
            full.x1 - trim_pt,
            full.y1 - trim_pt
        ))

    fd, tmp_path = tempfile.mkstemp(suffix="_trimmed.pdf")
    os.close(fd)
    doc.save(tmp_path)
    doc.close()
    return tmp_path

def impose_booklet(input_pdf: str, output_pdf: str,
                   sheets_per_sig: int = 5, manga_mode: bool = False):
    """
    Liest alle A5-Seiten, optional trimmt sie, und schreibt
    sie in der Reihenfolge für Booklet-Druck (linksbündig oder manga-spiegel).
    """
    # 1) PDF einlesen
    reader = PdfReader(input_pdf)
    pages = list(reader.pages)  # A5-Einzelseiten

    # 2) vorbereiten: wie viele Signaturen, Blank-Pages
    num_pages = len(pages)
    pages_per_sig = sheets_per_sig * 4
    num_sigs = (num_pages + pages_per_sig - 1) // pages_per_sig
    blanks = num_sigs * pages_per_sig - num_pages
    pages += [None] * blanks  # am Ende fehlende Seiten

    # 3) Maße für leere Seiten
    w = float(reader.pages[0].mediabox.width)
    h = float(reader.pages[0].mediabox.height)

    writer = PdfWriter()

    # 4) Imposition pro Signatur
    for sig in range(num_sigs):
        start = sig * pages_per_sig
        for j in range(sheets_per_sig):
            # Basis-Indizes in der Signatur
            i1 = start + 2*j
            i2 = start + 2*j + 1
            i3 = start + pages_per_sig - (2*j + 2)
            i4 = start + pages_per_sig - (2*j + 1)

            if not manga_mode:
                order = (i4, i1, i2, i3)      # FL, FR, BL, BR
            else:
                order = (i1, i4, i3, i2)      # gespiegelt: FL←i1, FR←i4, BL←i3, BR←i2

            for idx in order:
                pg = pages[idx]
                if pg is None:
                    writer.add_blank_page(width=w, height=h)
                else:
                    writer.add_page(pg)

    # 5) Ausgabe schreiben
    with open(output_pdf, "wb") as f:
        writer.write(f)

    mode_txt = " (Manga-Modus)" if manga_mode else ""
    print(f"Erstellt: '{output_pdf}' mit {num_sigs} Lagen à {sheets_per_sig} Blättern{mode_txt}.")

if __name__ == "__main__":
    p = argparse.ArgumentParser(
        description="A5-Booklet-Imposition auf A4 mit optionalem Border-Trim & Manga-Modus"
    )
    p.add_argument("input_pdf",  help="Eingabe-PDF mit A5-Einzelseiten")
    p.add_argument("output_pdf", help="Ausgabe-PDF (umsortiert)")
    p.add_argument(
        "-s","--sheets", type=int, default=5,
        help="Anzahl Blätter pro Signatur (Default: 5)"
    )
    p.add_argument(
        "--trim", type=float, default=0.0,
        help="Trimmt Rand um X mm (Default: 0 mm)"
    )
    p.add_argument(
        "--skip-trim", type=int, nargs="+", default=[1],
        help="Seiten-Nummern, die nicht getrimmt werden (Default: [1])"
    )
    p.add_argument(
        "--manga-mode", action="store_true",
        help="Spiegelt die Imposition horizontal für rechts-nach-links Lesung"
    )
    args = p.parse_args()

    work_in = args.input_pdf
    if args.trim > 0:
        work_in = trim_pdf(work_in, set(args.skip_trim), args.trim)

    impose_booklet(
        work_in,
        args.output_pdf,
        sheets_per_sig=args.sheets,
        manga_mode=args.manga_mode
    )

    if args.trim > 0:
        try:
            os.remove(work_in)
        except:
            pass