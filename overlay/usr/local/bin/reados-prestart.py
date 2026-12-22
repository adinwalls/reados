#!/usr/bin/env python3
"""readOS: runs just before the list menu (EmulationStation) starts.

Pressing B on the main list opened a "go to letter" list. That list belongs to the menu's own
alphabetical sorting of systems (and has cousins for sorting by maker, hardware and decade), and it
cannot be switched off by itself. So readOS keeps the systems in alphabetical order in the file the
menu reads, tells the menu not to sort, and removes the maker, hardware and year notes the other
lists are built from. With nothing to jump by, B does nothing on the main list.

It also keeps the PICO-8 list in shape: a "Splore" entry and a set-up guide, and no sample games (see pico8 below).

Safe to run again and again: a file is rewritten only if something in it has to change.
Paths can be given for testing: reados-prestart.py <es_systems.cfg> <es_settings.cfg>
"""
import hashlib, os, re, sys

SYSTEMS = sys.argv[1] if len(sys.argv) > 2 else "/etc/emulationstation/es_systems.cfg"
SETTINGS = sys.argv[2] if len(sys.argv) > 2 else "/home/ark/.emulationstation/es_settings.cfg"


def write(path, text):
    st = os.stat(path)
    with open(path + ".reados-new", "w", encoding="utf-8") as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.chmod(path + ".reados-new", st.st_mode & 0o777)
    try:
        os.chown(path + ".reados-new", st.st_uid, st.st_gid)
    except OSError:
        pass
    os.replace(path + ".reados-new", path)


def systems():
    text = open(SYSTEMS, encoding="utf-8").read()
    blocks = list(re.finditer(r"[ \t]*<system>.*?</system>[ \t]*\n?", text, re.S))
    if not blocks:
        return
    head, tail = text[:blocks[0].start()], text[blocks[-1].end():]
    between = "".join(text[a.end():b.start()] for a, b in zip(blocks, blocks[1:]))
    if between.strip():                       # something unexpected between systems (a comment): leave the file alone
        return

    def clean(block):
        block = re.sub(r"\n[ \t]*<(manufacturer|hardware|release)>[^\n]*", "", block)
        return block if block.endswith("\n") else block + "\n"

    def name(block):                          # the name shown in the list; the menu sorted by this too
        m = re.search(r"<fullname>([^<]*)</fullname>", block) or re.search(r"<name>([^<]*)</name>", block)
        return (m.group(1).strip().lower() if m else ""), block
    ordered = sorted((clean(b.group(0)) for b in blocks), key=name)
    new = head + "".join(ordered) + tail
    if new != text and new.count("<system>") == text.count("<system>") and "</systemList>" in new:
        write(SYSTEMS, new)
        print("systems put in order")


def settings():
    text = open(SETTINGS, encoding="utf-8").read()
    line = '<string name="SortSystems" value="none" />'
    m = re.search(r'<string name="SortSystems" value="[^"]*" />', text)
    if m and m.group(0) == line:
        return
    new = text.replace(m.group(0), line) if m else text.rstrip("\n") + "\n" + line + "\n"
    write(SETTINGS, new)
    print("menu sorting switched off")


GUIDE = "/usr/local/share/darkos-minimal/pico8-guide.txt"
SAMPLES_DONE = "/home/ark/.config/.reados-pico8-samples-removed"
SAMPLES = {
    "celeste.p8.png": "b8c78f53bc18cd9c8830c794093a3b724d6208de9eae290f0b84403225740188",
    "cherrybomb-0.p8.png": "e6b223cc8d91fded83605444cf9ef68366e88a987713e5c6bbbf4260163e51e3",
    "dinkykong-0.p8.png": "3cc4a5e4a55e6ea7b3e5803b2cf6af82518b1b0cb57b91737577c06da2907406",
    "poom_0-9.p8.png": "60024978027960b2233b452516da292d0a7acf1a18407b0d0a05628c42d03567",
    "scrap_boy-6.p8.png": "609ccd135cc24aaba5727fea42b57e886d34c2a37ebb023a129a54a10c42d063",
}
SPLORE = "pico-8 cartridge // http://www.pico-8.com\nversion 41\n__lua__\n-- readOS: choosing this in the PICO-8 list starts Splore\n"


def pico8():
    """The PICO-8 list: a "Splore" entry and a set-up guide, both opened through reados-pico8.sh."""
    text = open(SYSTEMS, encoding="utf-8").read()
    m = re.search(r"<system>(?:(?!</system>).)*?<name>pico-8</name>.*?</system>", text, re.S)
    if not m:
        return
    block = new = m.group(0)
    new = new.replace("/usr/local/bin/pico8.sh %EMULATOR%", "/usr/local/bin/reados-pico8.sh %EMULATOR%")
    ext = re.search(r"<extension>([^<]*)</extension>", new)
    if ext and ".txt" not in ext.group(1).split():
        new = new.replace(ext.group(0), "<extension>%s .txt .TXT</extension>" % ext.group(1).strip())
    if new != block:
        write(SYSTEMS, text.replace(block, new))
        print("pico-8 entry updated")
    path = re.search(r"<path>([^<]*)</path>", new)
    carts = path.group(1).rstrip("/") if path else ""
    card = "/" + carts.strip("/").split("/")[0] if carts else ""
    if not carts or not (os.path.isdir(carts) or os.path.ismount(card)):
        return                                # the games card is not there: write nothing
    os.makedirs(carts, exist_ok=True)
    st = os.stat(carts)
    wanted = {"Splore.p8": SPLORE}
    if os.path.isfile(GUIDE):
        wanted["How to set up PICO-8.txt"] = open(GUIDE, encoding="utf-8").read()
    for name, body in wanted.items():
        f = os.path.join(carts, name)
        try:
            if open(f, encoding="utf-8").read() == body:
                continue
        except (OSError, UnicodeDecodeError):
            pass
        open(f, "w", encoding="utf-8").write(body)
        try:
            os.chown(f, st.st_uid, st.st_gid)
        except OSError:
            pass
        print("pico-8: wrote", name)
    # The sample games that come with dArkOS go, once: the list is Splore, the guide and the owner's own carts.
    # A file is removed only if it is exactly the sample (same name and same contents).
    removed = 0
    for name, sha in SAMPLES.items():
        f = os.path.join(carts, name)
        try:
            if not os.path.exists(SAMPLES_DONE) and hashlib.sha256(open(f, "rb").read()).hexdigest() == sha:
                os.unlink(f); removed += 1
                print("pico-8: removed the sample", name)
        except OSError:
            pass
    if removed:
        open(SAMPLES_DONE, "w").close()


def emulators():
    """Games run in RetroArch only, so that Home, saving and the readOS menu work the same everywhere.
    Every other choice of emulator (stand-alone programs with their own menus) is taken out of the lists;
    the first RetroArch choice left is what a system then uses. PICO-8 is the exception: it has no
    RetroArch-only way to run Splore. A system that would be left with nothing is not touched."""
    text = open(SYSTEMS, encoding="utf-8").read()
    changed = []

    def one(m):
        block = m.group(0)
        if "<name>pico-8</name>" in block:
            return block
        ems = list(re.finditer(r'[ \t]*<emulator name="([^"]*)">.*?</emulator>[ \t]*\n?', block, re.S))
        drop = [e for e in ems if e.group(1) not in ("retroarch", "retroarch32")]
        if not drop or len(drop) == len(ems):
            return block
        for e in reversed(drop):
            block = block[:e.start()] + block[e.end():]
        changed.append(re.search(r"<name>([^<]*)</name>", block).group(1))
        return block
    new = re.sub(r"<system>.*?</system>", one, text, flags=re.S)
    if changed and new.count("<system>") == text.count("<system>"):
        write(SYSTEMS, new)
        print("RetroArch only: " + ", ".join(changed))


for step in (systems, settings, pico8, emulators):
    try:
        step()
    except Exception as ex:
        print("reados-prestart: %s: %r" % (step.__name__, ex))
