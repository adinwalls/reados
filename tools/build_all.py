#!/usr/bin/env python3
"""Build the six readOS themes, one folder per palette.
Usage: build_all.py <themes_dir> <assets_dir>     e.g. build_all.py overlay/themes overlay/theme-assets"""
import os, shutil, subprocess, sys
out, assets = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
NAMES = ["Paper", "Ink", "Teal", "Midnight", "Plum", "Sage"]
LABELS = {"auto-lastplayed": "recent"}                 # EmulationStation theme folder name -> label to show
PALETTE_FG = {"paper": (0x11,0x11,0x11), "ink": (0xF5,0xF5,0xF2), "teal": (0xF6,0xF1,0xDC), "midnight": (0xEE,0xF1,0xFA), "plum": (0xFF,0xE9,0xDC), "sage": (0x1F,0x2A,0x22)}
for n in NAMES:
    d = os.path.join(out, n)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    subprocess.run([sys.executable, os.path.join(here, "build_theme.py"), d, n.lower()], check=True, stdout=subprocess.DEVNULL)
    shutil.copytree(assets, os.path.join(d, "assets"))
    # picture labels that replace a system's built-in name in the main menu; same size and place as the text
    from PIL import Image, ImageDraw, ImageFont          # run with a Python that has Pillow
    sys.path.insert(0, here)
    fg = PALETTE_FG[n.lower()]
    os.makedirs(os.path.join(d, "logos"))
    for theme_name, label in LABELS.items():
        # The carousel's logo box (0.84 x 0.13 of the screen) at 2x would be 1210 x 140, but on the console the picture
        # came out about a quarter smaller than the text names. A smaller canvas makes EmulationStation enlarge it.
        GROW = 1.33
        W, H = int(1210 / GROW), int(140 / GROW)
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
        font = ImageFont.truetype(os.path.join(assets, "FolioLowercase-Bold.ttf"), 86)   # 0.08 of 540 px, at 2x
        asc, desc = font.getmetrics()
        dr.text((0, (H - (asc + desc)) // 2), label, font=font, fill=fg + (255,))
        im.save(os.path.join(d, "logos", theme_name + ".png"))
print("built", ", ".join(NAMES))
