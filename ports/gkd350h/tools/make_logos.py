#!/usr/bin/env python3
"""Draw one picture label per system for the GKD350H Ultra theme.

This console's EmulationStation shows each system's short name ("gb") in the main list and ignores a
name set by the theme, so the full name is drawn as a picture instead, in the theme's own typeface.

Usage: make_logos.py <es_systems.cfg> <font.ttf> <out_dir> <RRGGBB>
Needs ffmpeg."""
import os, re, subprocess, sys, tempfile
cfg, font, out, colour = sys.argv[1:5]
W, H, SIZE, BASE = 1280, 187, 127, 132          # logo box 0.8 x 0.13 of 1600x1440; text 0.08 x 1.1 of 1440; baseline

SHORT = {"nes": "NES", "snes": "SNES"}        # full names too long for one line at full size (same list as reados-guard.py)

def run(text, size, width, pixfmt, fontcolour):
    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as f:
        f.write(text); name = f.name
    try:
        vf = "drawtext=fontfile=%s:textfile=%s:fontsize=%d:fontcolor=%s:x=0:y=%d:y_align=baseline" % (font, name, size, fontcolour, BASE)
        return subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black@0.0:s=%dx%d,format=rgba" % (width, H),
                               "-vf", vf + ",format=" + pixfmt, "-frames:v", "1", "-f", "rawvideo", "-"],
                              check=True, capture_output=True).stdout
    finally:
        os.unlink(name)

def text_width(text, size):
    raw = run(text, size, 4000, "gray", "white")
    cols = [any(raw[y * 4000 + x] for y in range(0, H, 3)) for x in range(4000)]
    return max((x for x, on in enumerate(cols) if on), default=0) + 1

s = open(cfg, encoding="utf-8").read()
os.makedirs(out, exist_ok=True)
done = 0
for block in re.findall(r"<system>(.*?)</system>", s, re.S):
    name = re.search(r"<name>([^<]*)", block).group(1)
    full = re.search(r"<fullname>([^<]*)", block)
    theme = re.search(r"<theme>([^<]*)", block)
    label = (full.group(1) if full else name).replace("&amp;", "&").strip() or name
    label = re.sub(r"\s*\(.{25,}\)$", "", label)             # drop a very long bracketed list
    label = SHORT.get(name, label)
    key = theme.group(1) if theme and theme.group(1) else name
    size = SIZE
    w = text_width(label, size)
    if w > W:
        size = int(size * W / w)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as f:
        f.write(label); tf = f.name
    vf = "drawtext=fontfile=%s:textfile=%s:fontsize=%d:fontcolor=0x%s:x=0:y=%d:y_align=baseline" % (font, tf, size, colour, BASE)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black@0.0:s=%dx%d,format=rgba" % (W, H),
                    "-vf", vf, "-frames:v", "1", os.path.join(out, key + ".png")], check=True)
    os.unlink(tf); done += 1
print("drew", done, "labels")
