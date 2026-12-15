#!/usr/bin/env python3
"""Delete RetroArch cores that are not in keep-cores.txt and tidy es_systems.cfg to match.
Usage: trim_cores.py <rootfs> <keep-cores.txt> <keep-systems.txt>
Used by build.sh for release images only."""
import os, re, sys

root, keep_file, systems_file = sys.argv[1:4]
DIRS = {"retroarch": "retroarch", "retroarch32": "retroarch32", "retrorun": "retroarch", "retrorun32": "retroarch32"}

def core_dir(emu):
    return os.path.join(root, "home/ark/.config", DIRS[emu], "cores")

keep = {"retroarch": set(), "retroarch32": set()}
for line in open(keep_file):
    line = line.split("#")[0].split()
    if len(line) == 2:
        keep[line[0]].add(line[1])

problems = []
freed = 0
for emu, names in keep.items():
    d = core_dir(emu)
    have = {f[:-len("_libretro.so")] for f in os.listdir(d) if f.endswith("_libretro.so")}
    for n in sorted(names - have):
        problems.append(f"{emu}: core '{n}' is in keep-cores.txt but not in the image")
    for n in sorted(have - names):
        p = os.path.join(d, n + "_libretro.so")
        freed += os.path.getsize(p)
        os.remove(p)
    print(f"   {emu}: kept {len(have & names)}, removed {len(have - names)}")
print(f"   freed {freed // (1024 * 1024)} MB")

def exists(emu, core):
    return os.path.isfile(os.path.join(core_dir(emu), core + "_libretro.so"))

cfg = os.path.join(root, "etc/emulationstation/es_systems.cfg")
text = open(cfg).read()

def fix_emulator(m):
    emu, body = m.group(1), m.group(2)
    if emu not in DIRS or "<core>" not in body:
        return m.group(0)                      # standalone emulators and core-less entries stay as they are
    lines = [l for l in body.splitlines(True)
             if not (c := re.search(r"<core>([^<]+)</core>", l)) or exists(emu, c.group(1).strip())]
    body = "".join(lines)
    if "<core>" not in body:
        return ""                              # nothing left to offer under this emulator
    return f'<emulator name="{emu}">{body}</emulator>'

def fix_system(m):
    s = re.sub(r'<emulator name="([^"]+)">(.*?)</emulator>', fix_emulator, m.group(0), flags=re.S)
    if "<name>pico-8</name>" in s:             # the free player first, so it is the default
        f = re.search(r'[ \t]*<emulator name="fake08">.*?</emulator>\n', s, flags=re.S)
        if f:
            s = s.replace(f.group(0), "")
            s = s.replace("<emulators>\n", "<emulators>\n" + f.group(0), 1)
    return s

text = re.sub(r"<system>.*?</system>", fix_system, text, flags=re.S)
text = re.sub(r"\n[ \t]*\n(?=[ \t]*<emulator|[ \t]*</emulators>)", "\n", text)
open(cfg, "w").write(text)

# every system shown in the menu must still be able to start a game
shown = {l.strip() for l in open(systems_file) if l.strip() and not l.startswith("#")}
for s in re.findall(r"<system>.*?</system>", text, flags=re.S):
    name = re.search(r"<name>([^<]+)</name>", s).group(1)
    if name not in shown:
        continue
    cmd = re.search(r"<command>(.*?)</command>", s, flags=re.S).group(1)
    for emu, core in re.findall(r"/\.config/(retroarch(?:32)?)/cores/([A-Za-z0-9_+-]+)_libretro\.so", cmd):
        if not exists(emu, core):
            problems.append(f"system '{name}' starts core '{core}' ({emu}), which was removed")
    if "%EMULATOR%" in cmd:
        first = re.search(r'<emulator name="([^"]+)">(.*?)</emulator>', s, flags=re.S)
        if not first:
            problems.append(f"system '{name}' has no emulator left")
        else:
            c = re.search(r"<core>([^<]+)</core>", first.group(2))
            print(f"   {name}: default {first.group(1)}" + (f" / {c.group(1)}" if c else ""))

if problems:
    print("\n".join("   !! " + p for p in problems))
    sys.exit(1)
