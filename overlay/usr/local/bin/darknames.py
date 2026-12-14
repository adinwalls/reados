#!/usr/bin/env python3
"""Tidy the game names EmulationStation shows, without touching the files themselves.
"Super Mario Land (World) (Rev 1) [!].gb" is listed as "Super Mario Land".

Runs just before EmulationStation starts (it rewrites gamelist.xml when it exits, so this must not run beside it).
Only fills in names that are missing or still look like raw file names; scraped or hand-edited names are left alone.
Usage: darknames.py [es_systems.cfg]        DARKNAMES_DRY=1 prints what it would do."""
import os, re, sys
import xml.etree.ElementTree as ET

ES_SYSTEMS = sys.argv[1] if len(sys.argv) > 1 else "/etc/emulationstation/es_systems.cfg"
DRY = bool(os.environ.get("DARKNAMES_DRY"))
# arcade sets are short codes (mslug.zip); EmulationStation already translates those itself
SKIP = {"arcade", "neogeo", "cps1", "cps2", "cps3", "mame2003", "mame2010", "fbneo", "naomi", "atomiswave",
        "daphne", "alg", "ports", "options", "retroarch", "scummvm", "videos", "pico-8"}
REGIONS = re.compile(r"\((USA|Europe|Japan|World|Asia|Korea|Brazil|Australia|France|Germany|Spain|Italy|UK|China)[^)]*\)", re.I)


def clean(stem):
    disc = re.search(r"\((Dis[ck]|CD)\s*([0-9A-Za-z]+)[^)]*\)", stem, re.I)
    s = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", stem)          # drop every (...) and [...]
    s = s.replace("_", " ")
    s = re.sub(r"^(.*?), (The|A|An|Le|La|Les|Die|Der|Das)( -|:|$)", r"\2 \1\3", s)   # "Legend of Zelda, The - X"
    s = re.sub(r"\s+", " ", s).strip(" -")
    if disc:
        s += f" (Disc {disc.group(2)})"
    return s or stem


def looks_raw(name, stem):
    return (not name) or name == stem or "(" in name.replace("(Disc", "") or "[" in name or "_" in name


def process(folder, exts):
    files = []
    for root, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("images", "videos", "media", "downloaded_images")]
        for n in names:
            if not n.startswith(".") and os.path.splitext(n)[1].lower() in exts:
                files.append("./" + os.path.relpath(os.path.join(root, n), folder).replace(os.sep, "/"))
        if root.count(os.sep) - folder.count(os.sep) >= 2:
            dirs[:] = []
    if not files:
        return 0
    wanted = {}
    for p in files:
        stem = os.path.splitext(os.path.basename(p))[0]
        wanted[p] = (stem, clean(stem))
    seen = {}
    for p, (stem, c) in wanted.items():
        seen.setdefault(c.lower(), []).append(p)
    for same in seen.values():                                 # two regions of one game: keep them apart
        if len(same) > 1:
            for p in same:
                stem, c = wanted[p]
                m = REGIONS.search(stem)
                if m: wanted[p] = (stem, f"{c} ({m.group(1)})")

    gl = os.path.join(folder, "gamelist.xml")
    try:
        tree = ET.parse(gl); root = tree.getroot()
        if root.tag != "gameList": raise ValueError("unexpected root")
    except FileNotFoundError:
        root = ET.Element("gameList"); tree = ET.ElementTree(root)
    except Exception as ex:
        print(f"{gl}: unreadable ({ex}); left alone"); return 0
    by_path = {g.findtext("path"): g for g in root.findall("game")}
    changed = 0
    for p, (stem, c) in wanted.items():
        g = by_path.get(p)
        if g is None:
            if c == stem: continue                             # nothing to tidy, no entry needed
            g = ET.SubElement(root, "game"); ET.SubElement(g, "path").text = p
            ET.SubElement(g, "name").text = c; changed += 1
        else:
            n = g.find("name")
            if n is None:
                if c != stem: ET.SubElement(g, "name").text = c; changed += 1
            elif looks_raw((n.text or "").strip(), stem) and (n.text or "").strip() != c:
                n.text = c; changed += 1
    if changed and not DRY:
        ET.indent(tree, space="\t")
        tmp = gl + ".tmp"
        tree.write(tmp, encoding="utf-8", xml_declaration=True)
        os.replace(tmp, gl)
    return changed


def main():
    try:
        systems = ET.parse(ES_SYSTEMS).getroot().findall("system")
    except Exception as ex:
        print("cannot read", ES_SYSTEMS, ex); return
    done = set()
    for s in systems:
        name, path = s.findtext("name") or "", (s.findtext("path") or "").rstrip("/")
        if name in SKIP or not path or path in done or not os.path.isdir(path):
            continue
        done.add(path)
        exts = {e.lower() for e in (s.findtext("extension") or "").split()}
        try:
            n = process(path, exts)
            if n: print(f"{name}: {n} names tidied")
        except Exception as ex:
            print(f"{name}: skipped ({ex})")


if __name__ == "__main__":
    main()
