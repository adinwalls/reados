#!/usr/bin/env python3
"""Give the boot logo an off-white paper background. The text stays black.
Reads a black-on-white 24-bit logo.bmp and scales each colour channel so white becomes PAPER.
Usage: paper_logo.py <white-background logo.bmp> <out.bmp> [preview.png [RRGGBB for the preview]]

The boot logo is drawn by the bootloader with the backlight at full power, before the system applies its own
brightness (which starts at 80 of 255). The same colour therefore looks far brighter here than in the menus,
so the file is much darker than the menu's paper colour (ECE9E1) to look about the same on the console.
The preview picture uses the menu colour, because that is how it is meant to look."""
import struct, sys, zlib

PAPER = (0x8E, 0x8A, 0x80)          # red, green, blue: see the note above
LOOKS_LIKE = (0xEC, 0xE9, 0xE1)     # the menu's paper colour, used for the preview

src, out = sys.argv[1], sys.argv[2]
d = bytearray(open(src, "rb").read())
off = struct.unpack("<I", d[10:14])[0]
w, h, planes, bpp = struct.unpack("<iiHH", d[18:30])
assert bpp == 24 and (w * 3) % 4 == 0, "expects a 24-bit bitmap with no row padding"
tables = [bytes(round(v * c / 255) for v in range(256)) for c in PAPER]
px = d[off:off + w * h * 3]
src_px = bytes(px)
px[0::3] = px[0::3].translate(tables[2])   # bitmap pixels are stored blue, green, red
px[1::3] = px[1::3].translate(tables[1])
px[2::3] = px[2::3].translate(tables[0])
d[off:off + w * h * 3] = px
open(out, "wb").write(d)

if len(sys.argv) > 3:               # small PNG copy for the preview folder
    look = tuple(bytes.fromhex(sys.argv[4])) if len(sys.argv) > 4 else LOOKS_LIKE
    rows = b""
    for y in range(h):              # the logo is stored upside down for the console's rotated screen: turn the preview upright
        row = bytearray(src_px[y * w * 3:(y + 1) * w * 3])
        for ch, c in enumerate(reversed(look)): row[ch::3] = row[ch::3].translate(bytes(round(v * c / 255) for v in range(256)))
        rows += b"\0" + bytes(row[::-1])   # reversing a blue-green-red row gives red-green-blue, mirrored
    def chunk(t, b): return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")
    open(sys.argv[3], "wb").write(png)
