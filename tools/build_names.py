#!/usr/bin/env python3
"""Turn No-Intro .dat files (from github.com/libretro/libretro-database, folder metadat/no-intro, CC-BY-SA 4.0)
into the small "crc<TAB>title" lists darknames.py reads.
Usage: build_names.py <folder of .dat files> <overlay/usr/local/share/darkos-minimal/names>"""
import os, re, sys
SRC, OUT = sys.argv[1], sys.argv[2]
FILES = {"gb": "Nintendo - Game Boy.dat", "gbc": "Nintendo - Game Boy Color.dat", "gba": "Nintendo - Game Boy Advance.dat",
         "nes": "Nintendo - Nintendo Entertainment System.dat", "snes": "Nintendo - Super Nintendo Entertainment System.dat",
         "megadrive": "Sega - Mega Drive - Genesis.dat", "mastersystem": "Sega - Master System - Mark III.dat",
         "gamegear": "Sega - Game Gear.dat", "pcengine": "NEC - PC Engine - TurboGrafx 16.dat"}
GAME = re.compile(r'^game \(\s*\n\s*name "(.*?)"\s*\n(.*?)^\)', re.S | re.M)
CRC = re.compile(r'\bcrc ([0-9A-Fa-f]{8})\b')
os.makedirs(OUT, exist_ok=True)
for key, fn in FILES.items():
    text = open(os.path.join(SRC, fn), encoding="utf-8", errors="replace").read()
    rows = {}
    for name, body in GAME.findall(text):
        for crc in CRC.findall(body):
            rows.setdefault(crc.lower(), name)
    with open(os.path.join(OUT, key + ".tsv"), "w", encoding="utf-8") as f:
        for crc in sorted(rows): f.write(f"{crc}\t{rows[crc]}\n")
    print(f"{key}: {len(rows)} titles")
