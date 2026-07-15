"""Render output PDFs to PNGs for QA and proposal screenshots.
Run with plain Python (not FreeCAD):  python pdf2png.py
"""
import os
import sys
import fitz

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output_drawings")
PNG = os.path.join(ROOT, "proposal_assets")
os.makedirs(PNG, exist_ok=True)

for f in sorted(os.listdir(OUT)):
    if not f.lower().endswith(".pdf"):
        continue
    src = os.path.join(OUT, f)
    doc = fitz.open(src)
    page = doc[0]
    pix = page.get_pixmap(dpi=150)
    dst = os.path.join(PNG, f.replace(".pdf", ".png"))
    pix.save(dst)
    print("rendered", dst, f"({pix.width}x{pix.height})")
