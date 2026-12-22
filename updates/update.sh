#!/bin/bash
# The readOS update that the console's "Update" menu item downloads and runs.
#
# Runs as root on the console, with:  $1 = the version on the card   $2 = the version in updates/latest
# It must take a card from ANY older version to $2, so keep older steps and guard each one by version.
# End with exit 0 only when everything worked: the console then records $2 as its version and restarts.
# Any other exit code leaves the card's version alone, so the update is offered again next time.
# After editing this file, refresh the checksum on line 2 of updates/latest (see BUILDING.md).

# 0.1.0 is the first release: nothing to do for it.

# ---- 0.1.1: volume only on the volume buttons (Function + D-pad no longer changes it) ----
# Safe to run again: each part is written whole, and darkkeys.py is edited only if not yet edited.
set -e
install -d -m 755 /usr/local/lib/reados/ogage-bin /etc/systemd/system/ogage.service.d
cat > /usr/local/lib/reados/ogage-bin/amixer <<'READOS_EOF'
#!/bin/sh
# readOS: volume belongs to the volume buttons only.
# ogage (dArkOS's shortcut listener) changes volume through "amixer", also for its Function + D-pad
# shortcut. ogage finds this file first (see ogage.service.d/10-reados.conf). While Function is held,
# darkkeys keeps /run/reados-fn-held in place and the change is dropped; otherwise it goes through.
[ -e /run/reados-fn-held ] && exit 0
exec /usr/bin/amixer "$@"
READOS_EOF
chmod 755 /usr/local/lib/reados/ogage-bin/amixer
cat > /etc/systemd/system/ogage.service.d/10-reados.conf <<'READOS_EOF'
# readOS: ogage's volume changes go through a small filter, so Function + D-pad no longer changes volume.
[Service]
Environment=PATH=/usr/local/lib/reados/ogage-bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
READOS_EOF
cat > /tmp/reados-dk-patch.py <<'READOS_EOF'
# exact-text edits to darkkeys.py: keep /run/reados-fn-held in place while Function is held
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
if "FN_HELD_FLAG" in s:
    sys.exit(0)
edits = [
('''def main():
    load_conf()
''', '''FN_HELD_FLAG = "/run/reados-fn-held"    # while it exists, ogage's volume changes are dropped (ogage-bin/amixer)

def fn_held(down):
    try:
        if down:
            open(FN_HELD_FLAG, "w").close()
        elif os.path.exists(FN_HELD_FLAG):
            os.unlink(FN_HELD_FLAG)
    except OSError as ex:
        log(f"could not update {FN_HELD_FLAG}: {ex}")

def main():
    load_conf()
    fn_held(False)
'''),
('''                    if ev.value == 1:
                        fn_down, fn_dirty, fn_fired = time.monotonic(), False, False
                    elif ev.value == 0 and fn_down is not None:
''', '''                    if ev.value == 1:
                        fn_down, fn_dirty, fn_fired = time.monotonic(), False, False
                        fn_held(True)
                    elif ev.value == 0:
                        fn_held(False)
                    if ev.value == 0 and fn_down is not None:
'''),
]
for a, b in edits:
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open(p + ".new", "w", encoding="utf-8").write(s)
import os; os.chmod(p + ".new", 0o755); os.replace(p + ".new", p)
READOS_EOF
cp -p /usr/local/bin/darkkeys.py /tmp/reados-darkkeys-check.py
python3 /tmp/reados-dk-patch.py /tmp/reados-darkkeys-check.py      # try on a copy first
python3 -m py_compile /tmp/reados-darkkeys-check.py
install -m 755 /tmp/reados-darkkeys-check.py /usr/local/bin/darkkeys.py.new
mv /usr/local/bin/darkkeys.py.new /usr/local/bin/darkkeys.py
rm -f /tmp/reados-dk-patch.py /tmp/reados-darkkeys-check.py
sync
systemctl daemon-reload
systemctl restart darkkeys.service
systemctl restart ogage.service

# ---- 0.1.2: books. A "books" entry in the list, and a reader for EPUB and plain-text files ----
# The reader and its typeface are downloaded from the same place as this script, and checked.
channel=main
if [ -f /boot/reados-channel ]; then
  c="$(head -n1 /boot/reados-channel | tr -d '\r\n ')"
  [[ "$c" =~ ^[A-Za-z0-9._-]+$ ]] && channel="$c"
fi
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.2"
D="$(mktemp -d)"
cat > "$D/sums" <<'READOS_EOF'
eb8e36bbf4c957e4b562d13ac7f1529e8241c71f0bf6f9b941c15de7855f186c  darkreader.py
052dbd540b8123fd60974d584bfb2b294bbb655f39eb3cb407dc3c590fd2ce76  darkreader.sh
53c6817f76828af08d49cb77c9894cb698c929e17ff2c2d81aa34c86e2524c1f  Lora-VariableFont_wght.ttf
fe24ffb892efdf883f708bfc445ca76f00e1ee1c334479922b36109779792f39  Lora-Italic-VariableFont_wght.ttf
READOS_EOF
for f in darkreader.py darkreader.sh Lora-VariableFont_wght.ttf Lora-Italic-VariableFont_wght.ttf; do
  if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$FILES/$f" -O "$D/$f"
  else curl -fsSL --retry 1 --max-time 60 "$FILES/$f" -o "$D/$f"; fi
done
( cd "$D" && sha256sum -c sums >/dev/null )
install -m 755 "$D/darkreader.py" "$D/darkreader.sh" /usr/local/bin/
install -d -m 755 /usr/local/share/darkos-minimal/fonts
install -m 644 "$D"/Lora-*.ttf /usr/local/share/darkos-minimal/fonts/
cat > "$D/books_block.py" <<'READOS_EOF'
# adds the "books" entry to EmulationStation's list of systems, once
import sys
p = sys.argv[1]; s = open(p).read()
if "<name>books</name>" in s:
    sys.exit(0)
block = """	<system>
		<name>books</name>
		<fullname>Books</fullname>
		<path>/roms/books/</path>
		<extension>.epub .EPUB .txt .TXT</extension>
		<command>/usr/local/bin/darkreader.sh %ROM%</command>
		<platform>books</platform>
		<theme>books</theme>
	</system>
"""
i = s.rfind("</systemList>")
assert i >= 0, "no </systemList>"
open(p + ".new", "w").write(s[:i] + block + s[i:])
import os; os.replace(p + ".new", p)
READOS_EOF
python3 "$D/books_block.py" /etc/emulationstation/es_systems.cfg
if [ ! -d /roms/books ]; then
  mkdir -p /roms/books
  chown "$(stat -c '%u:%g' /roms)" /roms/books 2>/dev/null || true
fi
rm -rf "$D"

# ---- 0.1.2 also: B on the main list no longer opens a "go to letter" list ----
# A small program now runs before the menu starts; it keeps the systems in order itself (see its notes).
cat > /usr/local/bin/reados-prestart.py <<'READOS_EOF'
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
READOS_EOF
chmod 755 /usr/local/bin/reados-prestart.py
python3 -m py_compile /usr/local/bin/reados-prestart.py
install -d -m 755 /etc/systemd/system/emulationstation.service.d
cat > /etc/systemd/system/emulationstation.service.d/10-reados.conf <<'READOS_EOF'
# readOS: tidy the list of systems each time the menu starts (see reados-prestart.py).
# "+" runs it as root, "-" lets the menu start even if it fails.
[Service]
ExecStartPre=+-/usr/bin/python3 /usr/local/bin/reados-prestart.py
READOS_EOF
systemctl daemon-reload

# ---- 0.1.2 also: PICO-8 gets a "Splore" entry and a set-up guide ----
# reados-prestart.py (above) puts both in the PICO-8 list each time the menu starts.
cat > /usr/local/bin/reados-pico8.sh <<'READOS_EOF'
#!/bin/bash
# readOS: what the PICO-8 list starts. Usage: reados-pico8.sh <emulator> <file>
#   "How to set up PICO-8.txt"  opens in the reader
#   "Splore"                    starts Splore, PICO-8's own game browser; without the owner's copy of
#                               PICO-8 on the card it opens the guide instead of an error
#   anything else               goes to the stock launcher unchanged
emu="$1"; rom="$2"
base="$(basename -- "$rom")"; low="${base,,}"
carts="$(dirname -- "$rom")"; home="$(dirname -- "$carts")"
guide="$carts/How to set up PICO-8.txt"
[ -f "$guide" ] || guide=/usr/local/share/darkos-minimal/pico8-guide.txt
case "$low" in
  *.txt)
    exec /usr/local/bin/darkreader.sh "$rom" ;;
  splore.p8)
    have=""
    { [ -f "$home/pico8_64" ] || [ -f "$home/pico8_dyn" ]; } && [ -f "$home/pico8.dat" ] && have=1
    [ -n "$(find "$home" -maxdepth 1 -iname '*raspi.zip' 2>/dev/null | head -1)" ] && have=1   # the stock launcher unpacks it
    [ -n "$have" ] || exec /usr/local/bin/darkreader.sh "$guide"
    case "$emu" in float-scaled|pixel-perfect|full-screen) ;; *) emu=pixel-perfect ;; esac   # the stand-in player has no Splore
    exec /usr/local/bin/pico8.sh "$emu" "$carts/zzzsplore.p8" ;;    # the name the stock launcher knows Splore by
esac
exec /usr/local/bin/pico8.sh "$@"
READOS_EOF
chmod 755 /usr/local/bin/reados-pico8.sh
install -d -m 755 /usr/local/share/darkos-minimal
cat > /usr/local/share/darkos-minimal/pico8-guide.txt <<'READOS_EOF'
HOW TO SET UP PICO-8

PICO-8 is a small paid program from Lexaloffle. readOS cannot include it, but once you add your own copy you get Splore: a built-in browser for thousands of free PICO-8 games, played straight from the internet.

There is no licence key to type in. The files you download after buying are your licence.

Until you add it, PICO-8 games you copy to the card still play, in a free stand-in player. Only Splore needs the real thing.


WHAT YOU NEED

- A computer
- An SD card reader
- Wi-Fi on the handheld (Splore needs it)


STEP 1. BUY PICO-8

1. On your computer, go to www.lexaloffle.com
2. Open the PICO-8 page and buy it.
3. You get a Lexaloffle account. Stay signed in.


STEP 2. DOWNLOAD THE RIGHT VERSION

1. On lexaloffle.com, open your account's Downloads page.
2. Find PICO-8 and download the RASPBERRY PI version.
   It is a zip file. Not Windows, not Mac, not Linux.
3. Unzip it. Inside is a folder with several files.


STEP 3. COPY TWO FILES TO THE CARD

1. Switch the handheld off and take out the SD card.
2. Put the card in your computer.
3. On the card, open the folder named pico-8.
   (Inside it is a folder named carts. Do not go into that one.)
4. From the unzipped folder, copy these two files into pico-8:

      pico8_64
      pico8.dat

   Keep the names exactly as they are.
5. Eject the card safely and put it back in the handheld.


STEP 4. CONNECT TO WI-FI

Switch the handheld on and connect it to Wi-Fi.


STEP 5. OPEN SPLORE

1. Open PICO-8 in the main list.
2. Open Splore.
3. Left and right change the category. Pick a game and press A.

Games you open are kept on the card, so favourites also work without Wi-Fi.


IF SPLORE DOES NOT START

- If this guide opens when you choose Splore, the two files were not found.
- Check both files are in the pico-8 folder, not inside carts or another folder.
- Check the names: pico8_64 and pico8.dat, all lower case.
- Check you downloaded the Raspberry Pi version.


YOUR OWN CARTS

PICO-8 games you have downloaded (files ending in .p8 or .p8.png) go in the carts folder inside pico-8. They appear in the list next to Splore.
READOS_EOF

# ---- 0.1.2 also: "y favs" in the hints under a list of games ----
for t in /etc/emulationstation/themes/*/theme.xml; do
  [ -f "$t" ] || continue
  grep -q "y  favs" "$t" || sed -i 's|a  play   ·   b  back   ·   fn  menu|a  play   ·   b  back   ·   y  favs   ·   fn  menu|' "$t"
done

# ---- 0.1.2 also: wi-fi closes by itself once connected; resume waits for the game's file ----
# Wi-fi: after "connected" the screen went back to its list, and it took a few presses of B to leave.
# Resume: the game's file was looked for once, before the menu starts; if the card was not ready yet
# the console went to the menu instead of back into the game.
cat > /tmp/reados-a10-patch.py <<'READOS_EOF'
# exact-text edits: wi-fi closes by itself once connected; resume waits for the game's file.
# Usage: patch.py darkwifi.py darkboot.sh.  A file that is already edited, or not as expected, is left alone.
import os, sys
def patch(p, mark, edits):
    s = open(p, encoding="utf-8").read()
    if mark in s:
        return
    for old, new, n in edits:
        if s.count(old) != n:
            print("readOS: %s is not as expected, left as it was" % p)
            return
        s = s.replace(old, new)
    mode = os.stat(p).st_mode & 0o777
    open(p + ".new", "w", encoding="utf-8").write(s)
    os.chmod(p + ".new", mode); os.replace(p + ".new", p)
patch(sys.argv[1], "self.done = True", [
('''                self.wait_any("connected", ssid); self.refresh(); return
''', '''                self.message("connected", ssid); time.sleep(1.5); self.done = True; return    # run() then closes
''', 2),
('''                else:
                    self.join(n)
''', '''                else:
                    self.join(n)
                    if getattr(self, "done", False): return     # connected: nothing more to do here
''', 1),
])
patch(sys.argv[2], "may not be ready yet", [
('''  if [ -x "/usr/local/bin/${a[0]}" ] && [ -e "${a[1]}" ] && [ -e "${a[2]}" ]; then
''', '''  for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do    # the games' card may not be ready yet: up to 10 seconds
    [ -e "${a[2]}" ] && break
    sleep 0.5
  done
  if [ -x "/usr/local/bin/${a[0]}" ] && [ -e "${a[1]}" ] && [ -e "${a[2]}" ]; then
''', 1),
])
READOS_EOF
cp -p /usr/local/bin/darkwifi.py /tmp/reados-darkwifi-check.py
cp -p /usr/local/bin/darkboot.sh /tmp/reados-darkboot-check.sh
python3 /tmp/reados-a10-patch.py /tmp/reados-darkwifi-check.py /tmp/reados-darkboot-check.sh      # try on copies first
python3 -m py_compile /tmp/reados-darkwifi-check.py
bash -n /tmp/reados-darkboot-check.sh
python3 /tmp/reados-a10-patch.py /usr/local/bin/darkwifi.py /usr/local/bin/darkboot.sh
rm -f /tmp/reados-a10-patch.py /tmp/reados-darkwifi-check.py /tmp/reados-darkboot-check.sh

# ---- 0.1.3: "indie games" in options: the owner's own itch.io games for Game Boy, Game Boy Color and Advance ----
# Downloaded from the same place as this script, and checked. (0.1.3 also takes the sample games out of the
# PICO-8 list: reados-prestart.py, written above, does that the next time the menu starts.)
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.3"
D="$(mktemp -d)"
cat > "$D/sums" <<'READOS_EOF'
5f7bfc604d33379054073da5a1bf7f29aff73262e3ed1cbbbcd8a0fbfbb4688a  darkgames.py
1e1e6a8b4f4d32c42fbf3067b77c52a361e14b5cae0df7fa36a271b4b0681e1b  Indie Games.sh
READOS_EOF
for f in darkgames.py "Indie Games.sh"; do
  u="$FILES/${f// /%20}"
  if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$u" -O "$D/$f"
  else curl -fsSL --retry 1 --max-time 60 "$u" -o "$D/$f"; fi
done
( cd "$D" && sha256sum -c sums >/dev/null )
python3 -m py_compile "$D/darkgames.py"
install -m 755 "$D/darkgames.py" /usr/local/bin/darkgames.py
install -m 755 "$D/Indie Games.sh" "/opt/system/Indie Games.sh"
rm -rf "$D"
sync

# ---- 0.1.4: recents. Hold Function on the lists for your last five games, each with a picture of where you left it ----
# darkkeys.py notes each game started and keeps a picture when a game is left; darkrecents.py is the screen.
# Downloaded from the same place as this script, and checked.
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.4"
D="$(mktemp -d)"
cat > "$D/sums" <<'READOS_EOF'
2a2a925b2e4988d7b7ed6991087cc13a8cbdd9fa4df0eced1f3761e80d4ced06  darkkeys.py
72a3a23ebb5a7439b22fd953988f10c2fa1bcca25525e340d6eacb4e1d491a61  darkrecents.py
274a0f86eb5713642e3f88abc4df77a7b86c1b884299a9772bdd0595d1f6ffc7  darkrecents.sh
READOS_EOF
for f in darkkeys.py darkrecents.py darkrecents.sh; do
  if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$FILES/$f" -O "$D/$f"
  else curl -fsSL --retry 1 --max-time 60 "$FILES/$f" -o "$D/$f"; fi
done
( cd "$D" && sha256sum -c sums >/dev/null )
python3 -m py_compile "$D/darkkeys.py"
python3 -m py_compile "$D/darkrecents.py"
bash -n "$D/darkrecents.sh"
install -m 755 "$D/darkrecents.py" "$D/darkrecents.sh" /usr/local/bin/
install -m 755 "$D/darkkeys.py" /usr/local/bin/darkkeys.py.new
mv /usr/local/bin/darkkeys.py.new /usr/local/bin/darkkeys.py
for RA in retroarch retroarch32; do        # no notice or flash when darkkeys asks RetroArch for a picture
  cfg="/home/ark/.config/$RA/retroarch.cfg"
  [ -f "$cfg" ] || continue
  for kv in 'notification_show_screenshot "false"' 'notification_show_screenshot_flash "0"'; do
    k="${kv%% *}"; v="${kv#* }"
    if grep -qE "^$k = " "$cfg"; then sed -i -E "s|^$k = .*|$k = $v|" "$cfg"; else echo "$k = $v" >> "$cfg"; fi
  done
done
rm -rf "$D"
sync
systemctl restart darkkeys.service

# ---- 0.1.5: recents opens sooner; every game gets its picture; fast forward on Function + R2 ----
# - recents: Function held for 1 s (was 1.5 s); the screen gets ready while the menu closes, and the menu
#   comes back without tidying the game names again (darkboot.sh)
# - pictures: the screenshot is whichever new picture RetroArch made, whatever it named it
# - power-off with recents open: the recents screen closes first (darkoff.sh), so the screen does not flicker
# - RetroArch's controller shortcuts are switched off for good (ra_shortcuts_off.py): dArkOS's controller files
#   brought some back, such as Function + Right for fast forward. Fast forward is now Function + R2, by darkkeys.
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.5"
D="$(mktemp -d)"
cat > "$D/sums" <<'READOS_EOF'
63483517ee157abc47654d5bc3b308893a64876e2f05384dd37b7e988e23abb5  darkkeys.py
8526d94c84297f0b60879756a117f3b455b548858328cc908e13dd72fbc0b985  darkrecents.py
24991e6dc4c091d1b2c56b2749d4f30f42dbdc71695797d214f3ef307fdce211  darkrecents.sh
eb802a34537dc71b9178a5387c477e09867548e9bba1b3c75f1d8cfb06adbb4e  darkoff.sh
fcdfd5c8c855200f96f84be77d4342272048da60f73caa5d09cc01aaea2f10b5  darkboot.sh
4b3748c6b87330c49f7a6467d89709d0f6f6249c0b08f8015bac0df9aabdb5db  ra_shortcuts_off.py
READOS_EOF
for f in darkkeys.py darkrecents.py darkrecents.sh darkoff.sh darkboot.sh ra_shortcuts_off.py; do
  if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$FILES/$f" -O "$D/$f"
  else curl -fsSL --retry 1 --max-time 60 "$FILES/$f" -o "$D/$f"; fi
done
( cd "$D" && sha256sum -c sums >/dev/null )
for f in darkkeys.py darkrecents.py ra_shortcuts_off.py; do python3 -m py_compile "$D/$f"; done
for f in darkrecents.sh darkoff.sh darkboot.sh; do bash -n "$D/$f"; done
# screenshots that 0.1.4 could not match to their game were left in the games' folders: take them away
if [ -f /usr/local/bin/darkrecents.py ]; then
  find /roms -mindepth 2 -maxdepth 2 -type f -newer /usr/local/bin/darkrecents.py \
       -regextype posix-extended -regex '.*-[0-9]{6}-[0-9]{6}\.png' -delete 2>/dev/null || true
fi
for f in darkrecents.py darkrecents.sh darkoff.sh darkboot.sh; do
  install -m 755 "$D/$f" "/usr/local/bin/$f.new" && mv "/usr/local/bin/$f.new" "/usr/local/bin/$f"
done
install -m 755 "$D/darkkeys.py" /usr/local/bin/darkkeys.py.new
mv /usr/local/bin/darkkeys.py.new /usr/local/bin/darkkeys.py
for RA in retroarch retroarch32; do
  python3 "$D/ra_shortcuts_off.py" "/home/ark/.config/$RA/retroarch.cfg" "/home/ark/.config/$RA/retroarch.cfg.vert"
done
rm -rf "$D"
sync
systemctl restart darkkeys.service

# ---- 0.1.6: fast forward on Function + R2 is on with one press and off with the next, no holding ----
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.6"
D="$(mktemp -d)"
echo "21f4db2cc1d74376fbbd723f0dda104ecacf1489fe74bc54008ddbcbf346b873  darkkeys.py" > "$D/sums"
if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$FILES/darkkeys.py" -O "$D/darkkeys.py"
else curl -fsSL --retry 1 --max-time 60 "$FILES/darkkeys.py" -o "$D/darkkeys.py"; fi
( cd "$D" && sha256sum -c sums >/dev/null )
python3 -m py_compile "$D/darkkeys.py"
install -m 755 "$D/darkkeys.py" /usr/local/bin/darkkeys.py.new
mv /usr/local/bin/darkkeys.py.new /usr/local/bin/darkkeys.py
rm -rf "$D"
sync
systemctl restart darkkeys.service

# ---- 0.1.7: indie games: a key file on the BOOT drive links itch.io when the phone cannot reach the handheld ----
# Also: the link page notes each visit in the log, the address on screen starts with http://, and Wi-Fi
# power saving is off while that screen is open.
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.7"
D="$(mktemp -d)"
cat > "$D/sums" <<'READOS_EOF'
a1d74c8f734c5c76db6c759583a8596b4c6d039ec7e24eeba677d2b0ff9f9a10  darkgames.py
e123b0c661097ce8fac6c7387aa7c2509e112846fcda0e0f33068c7d83f66f1a  Indie Games.sh
READOS_EOF
for f in darkgames.py "Indie Games.sh"; do
  u="$FILES/${f// /%20}"
  if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$u" -O "$D/$f"
  else curl -fsSL --retry 1 --max-time 60 "$u" -o "$D/$f"; fi
done
( cd "$D" && sha256sum -c sums >/dev/null )
python3 -m py_compile "$D/darkgames.py"
bash -n "$D/Indie Games.sh"
install -m 755 "$D/darkgames.py" /usr/local/bin/darkgames.py
install -m 755 "$D/Indie Games.sh" "/opt/system/Indie Games.sh"
rm -rf "$D"
sync

# ---- 0.1.8: indie games: the phone page opens in Firefox too (a secure first try is closed at once, so the
# browser falls back to the plain page instead of waiting) ----
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.8"
D="$(mktemp -d)"
echo "3422b43742e0ae5d542bb99d0066251cc59f4de7442c47992c9eeb9b432622b9  darkgames.py" > "$D/sums"
if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$FILES/darkgames.py" -O "$D/darkgames.py"
else curl -fsSL --retry 1 --max-time 60 "$FILES/darkgames.py" -o "$D/darkgames.py"; fi
( cd "$D" && sha256sum -c sums >/dev/null )
python3 -m py_compile "$D/darkgames.py"
install -m 755 "$D/darkgames.py" /usr/local/bin/darkgames.py
rm -rf "$D"
sync

# ---- 0.1.9: indie games: the phone page also answers over https, with the handheld's own certificate, for
# browsers that only use https (Firefox's HTTPS-Only mode). They warn once; Advanced, then Accept, opens it. ----
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.9"
D="$(mktemp -d)"
echo "8a761863b65d949a17fb20c26946881fe86c2349438de8b61f9d76cf43f5fe99  darkgames.py" > "$D/sums"
if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$FILES/darkgames.py" -O "$D/darkgames.py"
else curl -fsSL --retry 1 --max-time 60 "$FILES/darkgames.py" -o "$D/darkgames.py"; fi
( cd "$D" && sha256sum -c sums >/dev/null )
python3 -m py_compile "$D/darkgames.py"
install -m 755 "$D/darkgames.py" /usr/local/bin/darkgames.py
rm -rf "$D"
sync

# ---- 0.1.10: indie games: the code on screen follows the handheld's address if it changes (a new address
# from the router while the screen is open), and the log notes which network the handheld uses ----
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.10"
D="$(mktemp -d)"
echo "78820413c9016b5af7ab5dd10842735b69148ccd642eec8318f04af52c48f570  darkgames.py" > "$D/sums"
if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$FILES/darkgames.py" -O "$D/darkgames.py"
else curl -fsSL --retry 1 --max-time 60 "$FILES/darkgames.py" -o "$D/darkgames.py"; fi
( cd "$D" && sha256sum -c sums >/dev/null )
python3 -m py_compile "$D/darkgames.py"
install -m 755 "$D/darkgames.py" /usr/local/bin/darkgames.py
rm -rf "$D"
sync

# ---- 0.1.11: indie games leaves the Wi-Fi as it is (0.1.7 switched its power saving while the screen was open;
# shows the handheld's address on screen, and logs the address, wlan0 and the address in the code ----
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.11"
D="$(mktemp -d)"
cat > "$D/sums" <<'READOS_EOF'
7f8723ecc3c9517a43bb04bbe7dbee38acbdb119698fb6b842a9ffa370f63a3b  darkgames.py
197a1e23c8e5e153857fad52e93e2c39ea776cc65e6f08ebb9006809d3893010  Indie Games.sh
READOS_EOF
for f in darkgames.py "Indie Games.sh"; do
  u="$FILES/${f// /%20}"
  if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$u" -O "$D/$f"
  else curl -fsSL --retry 1 --max-time 60 "$u" -o "$D/$f"; fi
done
( cd "$D" && sha256sum -c sums >/dev/null )
python3 -m py_compile "$D/darkgames.py"
bash -n "$D/Indie Games.sh"
install -m 755 "$D/darkgames.py" /usr/local/bin/darkgames.py
install -m 755 "$D/Indie Games.sh" "/opt/system/Indie Games.sh"
rm -rf "$D"
sync

# ---- 0.1.12: indie games keeps the Wi-Fi awake while the link screen is open (a tiny packet to the router ten
# times a second), so a phone asking for the handheld's address gets an answer; the log notes Wi-Fi power saving ----
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.12"
D="$(mktemp -d)"
cat > "$D/sums" <<'READOS_EOF'
04ecfaf447a7a4c9872430cc2818f8559e702ab019104ef53408552e010e2249  darkgames.py
90a8f4ec0f48dfeb4f5388a55e16148f3e8e3a19a03ca57117d5d456a94fe70d  Indie Games.sh
READOS_EOF
for f in darkgames.py "Indie Games.sh"; do
  u="$FILES/${f// /%20}"
  if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$u" -O "$D/$f"
  else curl -fsSL --retry 1 --max-time 60 "$u" -o "$D/$f"; fi
done
( cd "$D" && sha256sum -c sums >/dev/null )
python3 -m py_compile "$D/darkgames.py"
bash -n "$D/Indie Games.sh"
install -m 755 "$D/darkgames.py" /usr/local/bin/darkgames.py
install -m 755 "$D/Indie Games.sh" "/opt/system/Indie Games.sh"
rm -rf "$D"
sync

# ---- 0.1.13: indie games' link screen says a computer works too (some routers keep phones on Wi-Fi from
# reaching other Wi-Fi devices; a computer on a cable can still open the address) ----
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.13"
D="$(mktemp -d)"
echo "bf3d747e1464671c049b28e43f720861b6e5fd8cac26870f8b0d8d3a40922f1b  darkgames.py" > "$D/sums"
if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$FILES/darkgames.py" -O "$D/darkgames.py"
else curl -fsSL --retry 1 --max-time 60 "$FILES/darkgames.py" -o "$D/darkgames.py"; fi
( cd "$D" && sha256sum -c sums >/dev/null )
python3 -m py_compile "$D/darkgames.py"
install -m 755 "$D/darkgames.py" /usr/local/bin/darkgames.py
rm -rf "$D"
sync

# ---- 0.1.14: indie games: downloaded games show in the lists however the screen is left. The menu only looks
# for new games as it starts; it was restarted only when indie games was left with B, not when Function was held ----
FILES="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}/files/0.1.14"
D="$(mktemp -d)"
cat > "$D/sums" <<'READOS_EOF'
0c68d88bea0eec7b907e1c4f795e4f2070fe369fdba3d008031e698df039720e  darkgames.py
5e4d97900e2b71a29a1c85c204dd7c40c499b43bd6513693b1ff939ded894ad6  Indie Games.sh
READOS_EOF
for f in darkgames.py "Indie Games.sh"; do
  u="$FILES/${f// /%20}"
  if command -v wget >/dev/null; then wget -q -t 2 -T 30 "$u" -O "$D/$f"
  else curl -fsSL --retry 1 --max-time 60 "$u" -o "$D/$f"; fi
done
( cd "$D" && sha256sum -c sums >/dev/null )
python3 -m py_compile "$D/darkgames.py"
bash -n "$D/Indie Games.sh"
install -m 755 "$D/darkgames.py" /usr/local/bin/darkgames.py
install -m 755 "$D/Indie Games.sh" "/opt/system/Indie Games.sh"
rm -rf "$D"
sync

exit 0
