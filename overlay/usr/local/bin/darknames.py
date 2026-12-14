#!/usr/bin/env python3
"""Tidy the game names EmulationStation shows, without touching the files themselves.
"Super Mario Land (World) (Rev 1) [!].gb" is listed as "Super Mario Land".

Cartridge games are also recognised by fingerprint (CRC32 checksum) against the No-Intro name lists in
NAMES_DIR, so a badly named file such as "smland.gb" still shows its real title. No network is used.
Fingerprints are remembered in CACHE; each boot spends at most BUDGET seconds on new files and does the rest next time.

Runs just before EmulationStation starts (it rewrites gamelist.xml when it exits, so this must not run beside it).
Only fills in names that are missing or still look like raw file names; scraped or hand-edited names are left alone.
Usage: darknames.py [es_systems.cfg]        DARKNAMES_DRY=1 prints what it would do."""
import json, os, re, sys, time, zipfile, zlib
import xml.etree.ElementTree as ET

ES_SYSTEMS = sys.argv[1] if len(sys.argv) > 1 else "/etc/emulationstation/es_systems.cfg"
DRY = bool(os.environ.get("DARKNAMES_DRY"))
# arcade sets are short codes (mslug.zip); EmulationStation already translates those itself
SKIP = {"arcade", "neogeo", "cps1", "cps2", "cps3", "mame2003", "mame2010", "fbneo", "naomi", "atomiswave",
        "daphne", "alg", "ports", "options", "retroarch", "scummvm", "videos", "pico-8", "music"}
NAMES_DIR = os.environ.get("DARKNAMES_DB", "/usr/local/share/darkos-minimal/names")
CACHE = os.environ.get("DARKNAMES_CACHE", "/home/ark/.config/darknames.cache.json")
BUDGET = float(os.environ.get("DARKNAMES_BUDGET", "20"))
MAX_BYTES = 64 << 20
DB_FOR = {"gb": "gb", "gbc": "gbc", "gba": "gba", "nes": "nes", "famicom": "nes", "snes": "snes", "sfc": "snes",
          "megadrive": "megadrive", "genesis": "megadrive", "mastersystem": "mastersystem", "gamegear": "gamegear",
          "pcengine": "pcengine", "turbografx": "pcengine", "tg16": "pcengine"}
START = time.monotonic()
cache, cache_dirty = {}, False
HIDDEN = os.environ.get("DARKNAMES_HIDDEN", "/home/ark/.config/darknames.hidden.json")
hidden_by_us = set()            # full paths of duplicate copies this script hid, so it only ever un-hides its own


def crc_of(data, db):
    if db == "nes" and data[:4] == b"NES\x1a": data = data[16:]            # No-Intro lists ignore the iNES header
    elif db == "snes" and len(data) % 1024 == 512: data = data[512:]       # old copier header
    return "%08x" % (zlib.crc32(data) & 0xFFFFFFFF)


def fingerprint(full, db):
    """CRC32 of the game inside the file, or None if it cannot be read cheaply."""
    try:
        if full.lower().endswith(".zip"):
            with zipfile.ZipFile(full) as z:
                infos = [i for i in z.infolist() if not i.is_dir()]
                if len(infos) != 1 or infos[0].file_size > MAX_BYTES: return None
                if db in ("nes", "snes"): return crc_of(z.read(infos[0]), db)
                return "%08x" % infos[0].CRC                               # stored in the zip: no reading needed
        if os.path.splitext(full)[1].lower() in (".7z", ".chd", ".cue", ".iso", ".m3u") or os.path.getsize(full) > MAX_BYTES:
            return None
        with open(full, "rb") as f:
            return crc_of(f.read(), db)
    except Exception:
        return None


def load_db(db):
    names = {}
    try:
        with open(os.path.join(NAMES_DIR, db + ".tsv"), encoding="utf-8") as f:
            for line in f:
                crc, _, name = line.rstrip("\n").partition("\t")
                names[crc] = name
    except Exception:
        pass
    return names


def real_names(folder, files, db):
    """{relative path: No-Intro title} for the files we can recognise. Uses and fills the cache."""
    global cache_dirty
    out, names = {}, None
    for p in files:
        full = os.path.join(folder, p[2:])
        try: st = os.stat(full)
        except OSError: continue
        key = f"{full}|{st.st_size}|{int(st.st_mtime)}"
        if key not in cache:
            if time.monotonic() - START > BUDGET: continue                 # out of time: file name for now
            if names is None: names = load_db(db)
            if not names: return out
            crc = fingerprint(full, db)
            cache[key] = names.get(crc, "") if crc else ""
            cache_dirty = True
        if cache[key]: out[p] = cache[key]
    return out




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


REGION_ORDER = ["europe", "world", "usa", "australia", "japan"]      # European copies first: they run at the lower frame rate
BAD = re.compile(r"\((beta|proto|demo|sample|pirate|unl|hack|kiosk|debug|aftermarket)[^)]*\)|\[[bhpto][0-9a-f]*\]", re.I)


def rank(src, recognised, favourite):
    """Lower is better: which copy of a game is most likely to work well."""
    low = src.lower()
    tags = " ".join(re.findall(r"\(([^)]*)\)", low))
    region = next((i for i, r in enumerate(REGION_ORDER) if r in tags), len(REGION_ORDER))
    rev = re.search(r"\(rev ([0-9a-z]+)\)", low)
    return (not favourite, bool(BAD.search(src)), not recognised, region, -(int(rev.group(1), 36) if rev else 0), low)


def process(folder, exts, db=None):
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
    known = real_names(folder, files, db) if db else {}
    wanted, file_stem = {}, {}
    for p in files:
        file_stem[p] = os.path.splitext(os.path.basename(p))[0]
        stem = known.get(p) or file_stem[p]                    # the recognised title wins over the file name
        wanted[p] = (stem, clean(stem))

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
    # duplicates: of several copies of one game, show the one most likely to work and hide the rest
    groups = {}
    for p, (src, c) in wanted.items():
        groups.setdefault(c.lower(), []).append(p)
    losers = set()
    for same in groups.values():
        if len(same) > 1:
            fav = lambda p: by_path.get(p) is not None and by_path[p].findtext("favorite") == "true"
            same.sort(key=lambda p: rank(wanted[p][0], p in known, fav(p)))
            losers.update(same[1:])
    for p in wanted:
        full, g = os.path.join(folder, p[2:]), by_path.get(p)
        if p in losers:
            if g is None:
                g = ET.SubElement(root, "game"); ET.SubElement(g, "path").text = p
                ET.SubElement(g, "name").text = wanted[p][1]; by_path[p] = g
            if g.findtext("hidden") != "true":
                h = g.find("hidden")
                if h is None: h = ET.SubElement(g, "hidden")
                h.text = "true"; changed += 1
            hidden_by_us.add(full)
        elif full in hidden_by_us:                             # we hid it earlier and it is the best copy now
            hidden_by_us.discard(full)
            if g is not None and g.find("hidden") is not None:
                g.remove(g.find("hidden")); changed += 1
    for p, (src, c) in wanted.items():
        stem = file_stem[p]
        g = by_path.get(p)
        if g is None:
            if c == stem: continue                             # nothing to tidy, no entry needed
            g = ET.SubElement(root, "game"); ET.SubElement(g, "path").text = p
            ET.SubElement(g, "name").text = c; changed += 1
        else:
            n = g.find("name")
            if n is None:
                if c != stem: ET.SubElement(g, "name").text = c; changed += 1
            elif (looks_raw((n.text or "").strip(), stem) or (n.text or "").strip() == clean(stem)
                  or re.sub(r" \([^)]*\)$", "", (n.text or "").strip()) in (clean(stem), c)) and (n.text or "").strip() != c:
                n.text = c; changed += 1
    if changed and not DRY:
        ET.indent(tree, space="\t")
        tmp = gl + ".tmp"
        tree.write(tmp, encoding="utf-8", xml_declaration=True)
        os.replace(tmp, gl)
    return changed


def main():
    global cache
    try:
        systems = ET.parse(ES_SYSTEMS).getroot().findall("system")
    except Exception as ex:
        print("cannot read", ES_SYSTEMS, ex); return
    try: cache = json.load(open(CACHE))
    except Exception: cache = {}
    try: hidden_by_us.update(json.load(open(HIDDEN)))
    except Exception: pass
    before = set(hidden_by_us)
    done = set()
    for s in systems:
        name, path = s.findtext("name") or "", (s.findtext("path") or "").rstrip("/")
        if name in SKIP or not path or path in done or not os.path.isdir(path):
            continue
        done.add(path)
        exts = {e.lower() for e in (s.findtext("extension") or "").split()}
        try:
            n = process(path, exts, DB_FOR.get(name))
            if n: print(f"{name}: {n} names tidied")
        except Exception as ex:
            print(f"{name}: skipped ({ex})")
    if hidden_by_us != before and not DRY:
        try:
            with open(HIDDEN + ".tmp", "w") as f: json.dump(sorted(x for x in hidden_by_us if os.path.exists(x)), f)
            os.replace(HIDDEN + ".tmp", HIDDEN)
        except Exception as ex:
            print("hidden list not saved:", ex)
    if cache_dirty and not DRY:
        live = {k: v for k, v in cache.items() if os.path.exists(k.rsplit("|", 2)[0])}     # forget deleted games
        try:
            with open(CACHE + ".tmp", "w") as f: json.dump(live, f)
            os.replace(CACHE + ".tmp", CACHE)
        except Exception as ex:
            print("cache not saved:", ex)


if __name__ == "__main__":
    main()
