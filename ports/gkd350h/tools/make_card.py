#!/usr/bin/env python3
"""Builds the GKD 350H Ultra installer card:  dist/readOS-gkd350h-VERSION-card.img.xz  (and its .sha256).

Run ports/gkd350h/tools/make_update.sh first: the card carries the update it builds (updates/gkd350h).

The card holds readOS's own files only. It does not hold the handheld's firmware: the handheld's bootloader
runs the card's boot.scr, which starts the firmware from the built-in storage with a small add-on
(reados/initrd.uimg) that has it run reados/install.sh. See ports/gkd350h/card/.

  sectors 0..32767   empty apart from the partition table (the handheld keeps its bootloader in this range
                     of its built-in storage; the card stays clear of it)
  partition 1        FAT32 "READOS", from 16 MiB:
                       boot.scr  README.txt
                       reados/initrd.uimg  install.sh  latest  update.sh  firmware  files/readOS-gkd350h-VERSION.tar.gz

Needs mkfs.vfat (dosfstools), mcopy and mmd (mtools) and xz. --debug adds reados/debug, which makes the card
keep a log of the start and leave the handheld on (for testing; never for a release).
"""
import hashlib, lzma, os, shutil, struct, subprocess, sys, tempfile, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(PORT))
CARD = os.path.join(PORT, "card")
UPD = os.path.join(ROOT, "updates", "gkd350h")
SECTOR = 512
PART_START = 32768                     # 16 MiB
PART_SECTORS = 288 * 2048              # 288 MiB: room for FAT32 with 4 KiB clusters
STAMP = 1767225600                     # 2026-01-01, so the same files always give the same image


def uimage(data, kind, name):
    """A U-Boot legacy image: kind 6 = script, 3 = ramdisk (Linux, not compressed).
    The script is laid out as the handheld's own boot.scr is (ARM; its length, then ffffffff)."""
    arch = 22                                                           # arm64
    if kind == 6:
        data, arch = struct.pack(">II", len(data), 0xFFFFFFFF) + data, 2
    hdr = bytearray(struct.pack(">7I4B32s", 0x27051956, 0, STAMP, len(data), 0, 0, zlib.crc32(data),
                                5, arch, kind, 0, name.encode()))
    hdr[4:8] = struct.pack(">I", zlib.crc32(bytes(hdr)))
    return bytes(hdr) + data


def cpio(entries):
    """A "newc" cpio archive: entries are (path, mode, bytes), or (path, mode, b"", (major, minor)) for a device."""
    out = bytearray()
    for i, entry in enumerate(entries + [("TRAILER!!!", 0, b"")]):
        path, mode, data = entry[:3]
        major, minor = entry[3] if len(entry) > 3 else (0, 0)
        name = path.encode() + b"\0"
        f = (i + 1, mode, 0, 0, 1, STAMP if mode else 0, len(data), 0, 0, major, minor, len(name), 0)
        out += b"070701" + b"".join(b"%08X" % v for v in f) + name
        out += b"\0" * (-len(out) % 4) + data
        out += b"\0" * (-len(out) % 4)
    return bytes(out) + b"\0" * (-len(out) % 512)


def read(path):
    with open(path, "rb") as f:
        return f.read()


def main():
    debug = "--debug" in sys.argv
    remove = "--remove" in sys.argv        # the "remove readOS" card (card/remove.sh) instead of the installer
    reset = "--reset" in sys.argv          # a test card that factory-resets the handheld instead (tools/test/reset.sh)
    for tool in ("mkfs.vfat", "mcopy", "mmd", "xz"):
        if not shutil.which(tool):
            sys.exit("missing tool: " + tool)
    version = read(os.path.join(PORT, "VERSION")).decode().strip()
    latest = read(os.path.join(UPD, "latest")).decode().split()
    tar = os.path.join(UPD, "files", "readOS-gkd350h-%s.tar.gz" % version)
    if latest[0] != version or not os.path.exists(tar):
        sys.exit("updates/gkd350h is not at %s: run ports/gkd350h/tools/make_update.sh" % version)
    if hashlib.sha256(read(os.path.join(UPD, "update.sh"))).hexdigest() != latest[1]:
        sys.exit("updates/gkd350h/update.sh does not match updates/gkd350h/latest")

    initrd = cpio([("dev/null", 0o020666, b"", (1, 3)),
                   ("reados", 0o040755, b""),
                   ("reados/system", 0o040755, b""),
                   ("reados/system/reados-card.service", 0o100644, read(os.path.join(CARD, "reados-card.service"))),
                   ("reados/system/rocknix.target.d", 0o040755, b""),
                   ("reados/system/rocknix.target.d/reados-card.conf", 0o100644, read(os.path.join(CARD, "reados-card.conf"))),
                   ("reados/system/essway.service", 0o100644, b""),               # empty = switched off
                   ("reados/system/rocknix-automount.service", 0o100644, b""),
                   ("reados-init", 0o100755, read(os.path.join(CARD, "reados-init")))]
                  + ([("reados/debug", 0o100644, b"1\n")] if debug else []))
    script = b"\n".join(l for l in read(os.path.join(CARD, "boot.cmd")).split(b"\n"))

    if debug:                              # leave marks on the card as the script goes, and show the kernel's messages
        script = script.replace(b"#DEBUG ", b"").replace(b" quiet ", b" console=tty0 ")
    else:
        script = b"".join(l for l in script.splitlines(True) if not l.startswith(b"#DEBUG "))
    out_dir = os.path.join(ROOT, "dist")
    os.makedirs(out_dir, exist_ok=True)
    name = "readOS-gkd350h-%s%s%s.img" % ("remove-card" if remove else version + "-card",
                                           "-RESET-TEST-ONLY" if reset else "", "-debug" if debug else "")
    img = os.path.join(out_dir, name)
    with tempfile.TemporaryDirectory() as t:
        files = {"boot.scr": uimage(script, 6, "readOS card"),
                 "README.txt": read(os.path.join(CARD, "README-remove.txt" if remove else "README.txt")).replace(b"\n", b"\r\n"),
                 "reados/initrd.uimg": uimage(initrd, 3, "readOS card"),
                 "reados/install.sh": read(os.path.join(HERE, "test", "reset.sh") if reset else os.path.join(CARD, "remove.sh" if remove else "install.sh")),
                 "reados/latest": read(os.path.join(UPD, "latest")),
                 "reados/update.sh": read(os.path.join(UPD, "update.sh")),
                 "reados/firmware": read(os.path.join(UPD, "firmware")),
                 "reados/files/" + os.path.basename(tar): read(tar)}
        if remove:
            files["reados/unset.py"] = read(os.path.join(CARD, "unset.py"))
        if debug:
            files["reados/debug"] = b"stay\n"
        fat = os.path.join(t, "fat.img")
        with open(fat, "wb") as f:
            f.truncate(PART_SECTORS * SECTOR)
        env = dict(os.environ, SOURCE_DATE_EPOCH=str(STAMP), MTOOLS_SKIP_CHECK="1")
        subprocess.run(["mkfs.vfat", "-F", "32", "-s", "8", "-n", "READOS", "-i", "52454144", "--invariant", fat],
                       check=True, stdout=subprocess.DEVNULL, env=env)
        subprocess.run(["mmd", "-i", fat, "::reados", "::reados/files"], check=True, env=env)
        for path in sorted(files):
            src = os.path.join(t, "f")
            with open(src, "wb") as f:
                f.write(files[path])
            os.utime(src, (STAMP, STAMP))
            subprocess.run(["mcopy", "-m", "-i", fat, src, "::" + path], check=True, env=env)
        mbr = bytearray(SECTOR)
        mbr[440:444] = b"rdOS"                                          # disk id
        mbr[446:462] = struct.pack("<B3sB3sII", 0x80, b"\xfe\xff\xff", 0x0C, b"\xfe\xff\xff", PART_START, PART_SECTORS)
        mbr[510:512] = b"\x55\xaa"
        with open(img, "wb") as f:
            f.write(mbr)
            f.seek(PART_START * SECTOR)
            f.write(read(fat))
    xz = img + ".xz"
    with open(xz, "wb") as f:
        f.write(lzma.compress(read(img), preset=9))
    os.remove(img)
    digest = hashlib.sha256(read(xz)).hexdigest()
    with open(xz + ".sha256", "w") as f:
        f.write("%s  %s\n" % (digest, os.path.basename(xz)))
    print("%s  %d bytes  sha256 %s" % (xz, os.path.getsize(xz), digest))


if __name__ == "__main__":
    main()
