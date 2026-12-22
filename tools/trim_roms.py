#!/usr/bin/env python3
"""Leave only the game folders readOS can play in /roms.tar, the archive dArkOS unpacks onto EASYROMS at first boot.
Usage: trim_roms.py <rootfs> <keep-systems.txt>
Used by build.sh for release images only. Run it after trim_cores.py."""
import os, re, sys, tarfile

root, systems_file = sys.argv[1:3]
# folders that are not game systems and that dArkOS or readOS itself uses
ALWAYS = {"backup", "bgmusic", "bios", "launchimages", "shutdownimages", "themes", "tools", "music", "books"}

shown = {l.strip() for l in open(systems_file) if l.strip() and not l.startswith("#")}
text = open(os.path.join(root, "etc/emulationstation/es_systems.cfg")).read()
keep = set(ALWAYS)
for s in re.findall(r"<system>.*?</system>", text, flags=re.S):
    name = re.search(r"<name>([^<]+)</name>", s).group(1)
    path = re.search(r"<path>([^<]+)</path>", s).group(1).strip()
    if name in shown and path.startswith("/roms/"):
        keep.add(path[len("/roms/"):].strip("/").split("/")[0])

src = os.path.join(root, "roms.tar")
if not os.path.isfile(src):
    print("   no roms.tar here (already unpacked): nothing to do"); sys.exit(0)
tmp = src + ".new"
kept, dropped = set(), set()
with tarfile.open(src) as tin, tarfile.open(tmp, "w", format=tin.format or tarfile.GNU_FORMAT) as tout:
    for m in tin:
        parts = m.name.strip("/").split("/")          # roms/<folder>/...
        if len(parts) >= 2 and parts[0] == "roms" and parts[1] not in keep:
            dropped.add(parts[1]); continue
        if len(parts) >= 2: kept.add(parts[1])
        tout.addfile(m, tin.extractfile(m) if m.isfile() else None)
st = os.stat(src)
os.replace(tmp, src)
os.chmod(src, st.st_mode)
try: os.chown(src, st.st_uid, st.st_gid)
except PermissionError: pass
print(f"   game folders: kept {len(kept)}, removed {len(dropped)}")
print("   kept: " + " ".join(sorted(kept)))
missing = sorted(keep - kept - {"music", "books"})
if missing:
    print("   !! expected but not in roms.tar: " + " ".join(missing)); sys.exit(1)
