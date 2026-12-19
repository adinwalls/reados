#!/usr/bin/env python3
"""Build the other readOS themes for the GKD350H Ultra from readOS-Paper.

Paper is the one that is edited by hand (theme.xml) and drawn (logos, by make_logos.py). The rest are the
same theme in another palette: the five colours are swapped in theme.xml and the name pictures are
recoloured. Run after changing anything in themes/readOS-Paper.      Needs ffmpeg.

Usage: make_themes.py        (from anywhere; writes themes/readOS-<Name> next to readOS-Paper)"""
import os, shutil, subprocess, sys

PALETTES = {  # bg, fg, mute, selection band, hairline   (same values as tools/build_theme.py and darkwifi.py)
    "Paper":    ("ECE9E1", "111111", "6E6E6E", "DEDAD0", "C5C1B7"),
    "Ink":      ("0B0B0C", "F5F5F2", "8C8C88", "1D1D1F", "3A3A3C"),
    "Teal":     ("0A3A3D", "F6F1DC", "7FB7B1", "0F4B4F", "1D6065"),
    "Midnight": ("0E1630", "EEF1FA", "8D97B8", "18234A", "2A3868"),
    "Plum":     ("2A1230", "FFE9DC", "B792B0", "3A1D42", "553060"),
    "Sage":     ("E4EADF", "1F2A22", "6B7A6E", "D3DCCC", "BFC9B8"),
}
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "themes")
SRC = os.path.join(HERE, "readOS-Paper")
paper = PALETTES["Paper"]
xml = open(os.path.join(SRC, "theme.xml"), encoding="utf-8").read()
logos = sorted(f for f in os.listdir(os.path.join(SRC, "logos")) if f.endswith(".png"))

for name, pal in PALETTES.items():
    if name == "Paper":
        continue
    out = os.path.join(HERE, "readOS-" + name)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(os.path.join(out, "logos"))
    shutil.copytree(os.path.join(SRC, "assets"), os.path.join(out, "assets"))
    text = xml.replace("readOS Paper for", "readOS %s for" % name).replace("Palette: paper.", "Palette: %s." % name.lower())
    assert text != xml, "the heading comment of readOS-Paper/theme.xml has changed"
    # swap through placeholders, so a colour that one palette shares with another is not swapped twice
    for i, old in enumerate(paper):
        assert old in text, old
        text = text.replace(old, "@%d@" % i)
    for i, new in enumerate(pal):
        text = text.replace("@%d@" % i, new)
    open(os.path.join(out, "theme.xml"), "w", encoding="utf-8").write(text)
    r, g, b = (int(pal[1][i:i + 2], 16) for i in (0, 2, 4))
    for f in logos:                                  # same letters, same transparency, the theme's ink
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(SRC, "logos", f),
                        "-vf", "format=rgba,lutrgb=r=%d:g=%d:b=%d" % (r, g, b), os.path.join(out, "logos", f)], check=True)
    print("readOS-%s: %d pictures" % (name, len(logos)))
