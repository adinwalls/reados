#!/usr/bin/env python3
"""Build the theme's lowercase-only fonts from Lora (SIL OFL 1.1).
Capital letters are remapped to the lowercase glyphs, so every string draws in lower case with no
code change in EmulationStation. The OFL reserves the name "Lora", so the result is renamed.
Usage: make_fonts.py <Lora-VariableFont_wght.ttf> <Lora-Italic-VariableFont_wght.ttf> <outdir>"""
import sys, os
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

FAMILY = "Folio Lowercase"

def lowercase_cmap(font):
    for table in font["cmap"].tables:
        if not table.isUnicode():
            continue
        cm = table.cmap
        for cp in list(cm):
            ch = chr(cp)
            low = ch.lower()
            if low != ch and len(low) == 1 and ord(low) in cm:
                cm[cp] = cm[ord(low)]

def rename(font, style):
    full = f"{FAMILY} {style}".replace(" Regular", "") if style != "Regular" else FAMILY
    ps = f"{FAMILY.replace(' ', '')}-{style}"
    for rec in list(font["name"].names):
        if rec.nameID in (1, 16): rec.string = FAMILY
        elif rec.nameID in (2, 17): rec.string = style
        elif rec.nameID == 4: rec.string = f"{FAMILY} {style}"
        elif rec.nameID == 6: rec.string = ps
        elif rec.nameID == 3: rec.string = f"{ps};derived from Lora"
        elif rec.nameID in (7, 8, 9, 10, 11, 12, 13, 14, 19, 20, 21, 22, 25) and False: pass
    font["name"].names = [r for r in font["name"].names if r.nameID not in (21, 22, 25)]
    font["name"].setName("Derived from Lora (c) 2011 The Lora Project Authors, under the SIL Open Font License 1.1. Capitals drawn as lowercase.", 10, 3, 1, 0x409)

def build(src, wght, style, out):
    f = TTFont(src)
    f = instancer.instantiateVariableFont(f, {"wght": wght})
    lowercase_cmap(f)
    rename(f, style)
    f.save(out)
    print("wrote", out)

if __name__ == "__main__":
    roman, italic, outdir = sys.argv[1:4]
    os.makedirs(outdir, exist_ok=True)
    build(roman,  500, "Regular",     os.path.join(outdir, "FolioLowercase-Regular.ttf"))
    build(roman,  700, "Bold",        os.path.join(outdir, "FolioLowercase-Bold.ttf"))
    build(italic, 500, "Italic",      os.path.join(outdir, "FolioLowercase-Italic.ttf"))
