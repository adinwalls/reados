#!/usr/bin/env python3
"""Draw the README pictures with the real fonts and theme colours. These are drawings, not photos of the console.
Usage: make_screens.py <theme-assets dir> <preview dir>     (needs Pillow)"""
import os, sys
from PIL import Image, ImageDraw, ImageFont

A, OUT = sys.argv[1], sys.argv[2]
W, H = 720, 540
PAL = {  # bg, fg, mute   (same values as build_theme.py)
    "Paper": ("D8D3C6", "111111", "6E6E6E"), "Ink": ("0B0B0C", "F5F5F2", "8C8C88"),
    "Teal": ("0A3A3D", "F6F1DC", "7FB7B1"), "Midnight": ("0E1630", "EEF1FA", "8D97B8"),
    "Plum": ("2A1230", "FFE9DC", "B792B0"), "Sage": ("E4EADF", "1F2A22", "6B7A6E"),
}
rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
font = lambda face, frac: ImageFont.truetype(os.path.join(A, f"FolioLowercase-{face}.ttf"), int(H * frac))
GAMES = ["deadeus", "dangan gb", "infinity", "libbet and the magic floor", "tobu tobu girl", "ucity"]   # homebrew titles
SYSTEMS = ["recent", "favorites", "game boy", "game boy advance", "super nintendo"]


def games(theme, sel=2):
    bg, fg, mute = map(rgb, PAL[theme])
    im = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(im)
    d.text((W * 0.08, H * 0.07), "game boy", font=font("Italic", 0.048), fill=mute)
    for i, g in enumerate(GAMES):
        d.text((W * 0.08, H * 0.18 + i * H * 0.066 * 1.5), g, font=font("Bold", 0.066), fill=fg if i == sel else mute)
    return im


def systems(theme, sel=2):
    bg, fg, mute = map(rgb, PAL[theme])
    im = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(im)
    for i, s in enumerate(SYSTEMS):
        d.text((W * 0.08, H * 0.16 + i * H * 0.132), s, font=font("Bold", 0.08), fill=fg if i == sel else mute)
    d.text((W * 0.08, H * 0.88), "6 games", font=font("Italic", 0.04), fill=mute)
    return im


def card(im, r=28):
    """Round the corners and add a thin edge so white screens show on a white page."""
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), r, fill=255)
    out = Image.new("RGBA", im.size, (0, 0, 0, 0)); out.paste(im, (0, 0), mask)
    ImageDraw.Draw(out).rounded_rectangle((1, 1, im.width - 2, im.height - 2), r, outline=(128, 128, 128, 120), width=2)
    return out


def sheet(cards, cols, gap=28, labels=None):
    rows = (len(cards) + cols - 1) // cols
    lab = 56 if labels else 0
    s = Image.new("RGBA", (cols * W + (cols + 1) * gap, rows * (H + lab) + (rows + 1) * gap), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    for i, c in enumerate(cards):
        x, y = gap + (i % cols) * (W + gap), gap + (i // cols) * (H + lab + gap)
        s.alpha_composite(c, (x, y))
        if labels:
            d.text((x + 8, y + H + 10), labels[i], font=ImageFont.truetype(os.path.join(A, "FolioLowercase-Italic.ttf"), 30), fill=(128, 128, 128, 255))
    return s


sheet([card(systems("Paper")), card(games("Paper"))], 2).save(os.path.join(OUT, "hero.png"))
names = list(PAL)
sheet([card(games(n)) for n in names], 3, labels=[n.lower() for n in names]).save(os.path.join(OUT, "colours.png"))
