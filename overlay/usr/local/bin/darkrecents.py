#!/usr/bin/env python3
"""readOS recents for the A10 mini: the last five games, one at a time, with a picture of where each was left.

Opened by holding Function on the lists (darkkeys.py runs darkrecents.sh, which stops the menu first so this
screen can have the display). Left and right move, A continues the game, B closes.

A continues a game the same way the console resumes after power-off: it writes the game to darkresume.cmd
and the menu's start-up script (darkboot.sh) starts it, before the menu. So this program only chooses.

Where things come from
  RECENT   one line per game started: time, emulator, core, game file. darkkeys.py writes it.
  SHOTS    SHOTS/<system folder>/<game file name>.bmp, a picture of the game taken by darkkeys.py when the
           game was left (Function held, Function tapped for the in-game menu, or power held).

Test on a PC: READOS_RECENTS_FILE, READOS_SHOTS, READOS_RESUME, READOS_SYSTEMS point at test files, with
darkwifi's DARKWIFI_* hooks (DARKWIFI_SCRIPT=right,right,a  DARKWIFI_SHOT=prefix  DARKWIFI_SIZE=640x480).
"""
import ctypes, os, re, sys, time
from ctypes import byref, c_int

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import darkwifi as ui                      # shared screen, fonts, colours and button reading

RECENT = os.environ.get("READOS_RECENTS_FILE", "/home/ark/.config/reados-recent.tsv")
SHOTS = os.environ.get("READOS_SHOTS", "/home/ark/.config/reados-shots")
RESUME = os.environ.get("READOS_RESUME", "/home/ark/.config/darkresume.cmd")
SYSTEMS = os.environ.get("READOS_SYSTEMS", "/etc/emulationstation/es_systems.cfg")
LIMIT = 5


def system_names():
    """Game folder -> the system's name as the menu shows it."""
    names = {}
    try:
        text = open(SYSTEMS, encoding="utf-8", errors="replace").read()
    except OSError:
        return names
    for block in re.findall(r"<system>(.*?)</system>", text, re.S):
        path = re.search(r"<path>(.*?)</path>", block)
        full = re.search(r"<fullname>(.*?)</fullname>", block)
        if path and full:
            names.setdefault(path.group(1).strip().rstrip("/"), full.group(1).strip().replace("&amp;", "&"))
    return names


def tidy(stem):
    title = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", stem).strip() or stem
    return re.sub(r"^(.*), (The|A|An)$", r"\2 \1", title)        # "Legend of Zelda, The" reads the right way round


def recent_games():
    """Newest first, each game once, only games that are still on the card."""
    games, seen = [], set()
    names = system_names()
    try:
        lines = open(RECENT, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return games
    for line in reversed(lines):
        parts = line.split("\t")
        if len(parts) != 4 or parts[3] in seen or not os.path.exists(parts[3]):
            continue
        _, emulator, core, rom = parts
        seen.add(rom)
        folder = os.path.dirname(rom)
        stem = os.path.splitext(os.path.basename(rom))[0]
        picture = os.path.join(SHOTS, os.path.basename(folder), stem + ".bmp")
        games.append({"emulator": emulator, "core": core, "rom": rom, "title": tidy(stem),
                      "system": names.get(folder, os.path.basename(folder)),
                      "picture": picture if os.path.exists(picture) else None})
        if len(games) == LIMIT:
            break
    return games


def menu_running():
    for pid in os.listdir("/proc"):
        if pid.isdigit():
            try:
                if os.path.basename(os.readlink("/proc/%s/exe" % pid)) == "emulationstation":
                    return True
            except OSError:
                pass
    return False


def wait_for_menu_to_close(limit=15.0):
    """darkrecents.sh starts this program and stops the menu at the same time; the window can only open
    once the menu has let go of the display."""
    end = time.monotonic() + limit
    while menu_running() and time.monotonic() < end:
        time.sleep(0.05)


class Recents:
    def __init__(self, after_menu=False):
        self.games = recent_games()                  # read while the menu is still closing
        ui.load_conf()
        theme = ui.theme_name()
        ui.find_fonts(theme)
        for g in self.games[:1]:                     # the first picture is the one seen first: read it into memory
            if g["picture"]:
                try: open(g["picture"], "rb").read()
                except OSError: pass
        if after_menu:
            wait_for_menu_to_close()
        self.s = ui.Screen(ui.PALETTES[theme])
        self.inp = ui.Input(self.s)
        s = self.s.sdl
        s.SDL_LoadBMP_RW.restype = ctypes.c_void_p
        s.SDL_LoadBMP_RW.argtypes = [ctypes.c_void_p, c_int]
        self.i = 0
        self.pictures = {}

    def picture(self, path):
        """The game's picture as a texture, and its size. None when there is none or it cannot be read."""
        if path in self.pictures:
            return self.pictures[path]
        found = None
        s = self.s
        surf = s.sdl.SDL_LoadBMP_RW(s.sdl.SDL_RWFromFile(path.encode(), b"rb"), 1) if path else None
        if surf:
            tex = s.sdl.SDL_CreateTextureFromSurface(s.ren, surf)
            s.sdl.SDL_FreeSurface(surf)
            w, h = c_int(), c_int()
            s.sdl.SDL_QueryTexture(tex, None, None, byref(w), byref(h))
            if tex and w.value and h.value:
                found = (tex, w.value, h.value)
        self.pictures[path] = found
        return found

    def draw(self):
        s = self.s
        s.begin()
        s.text("recent", s.w * 0.08, s.h * 0.07, "italic", 0.048, "mute")
        if not self.games:
            s.text("nothing played yet", s.w * 0.08, s.h * 0.42, "bold", 0.066, "fg", max_w=int(s.w * 0.84))
            s.text("your last five games show here", s.w * 0.08, s.h * 0.53, "italic", 0.048, "mute", max_w=int(s.w * 0.84))
            self.hints([("b", "back")])
            s.end()
            return
        g = self.games[self.i]
        s.text("%d of %d" % (self.i + 1, len(self.games)), s.w * 0.92, s.h * 0.07, "italic", 0.048, "mute", "r")
        # the picture: as large as fits the box, never stretched
        bx, by, bw, bh = s.w * 0.08, s.h * 0.16, s.w * 0.84, s.h * 0.50
        pic = self.picture(g["picture"])
        if pic:
            tex, pw, ph = pic
            k = min(bw / pw, bh / ph)
            dw, dh = int(pw * k), int(ph * k)
            dst = ui.Rect(int(bx + (bw - dw) / 2), int(by + (bh - dh) / 2), dw, dh)
            s.sdl.SDL_RenderCopy(s.ren, tex, None, byref(dst))
        else:
            s.rect(bx, by, bw, bh, "sel")
            s.text("no picture yet", s.w * 0.5, by + bh * 0.45, "italic", 0.04, "mute", "c")
        s.text(g["title"], s.w * 0.08, s.h * 0.70, "bold", 0.066, "fg", max_w=int(s.w * 0.84))
        s.text(g["system"], s.w * 0.08, s.h * 0.79, "italic", 0.048, "mute", max_w=int(s.w * 0.84))
        # one dot per game, the current one filled
        n = len(self.games)
        r, gap = max(3, int(s.h * 0.008)), s.h * 0.03
        x0 = s.w * 0.92 - (n - 1) * gap - r * 2
        for j in range(n):
            if j == self.i:
                s.rect(x0 + j * gap, s.h * 0.815, r * 2, r * 2, "fg")
            else:
                s.rect(x0 + j * gap + r // 2, s.h * 0.815 + r // 2, r, r, "mute")
        self.hints([("left right", "browse"), ("a", "continue"), ("b", "back")])
        s.end()

    def hints(self, items):
        s = self.s
        x = s.w * 0.08
        for key, label in items:
            x += s.text(key, x, s.h * 0.925, "bold", 0.034, "fg") + s.w * 0.012
            x += s.text(label, x, s.h * 0.925, "italic", 0.034, "mute") + s.w * 0.04

    def resume(self, g):
        """Hand the game to darkboot.sh, which starts it before the menu (as after power-off)."""
        with open(RESUME + ".new", "w") as f:
            f.write("%s\n%s\n%s\n" % (g["emulator"], g["core"], g["rom"]))
            f.flush(); os.fsync(f.fileno())
        os.chmod(RESUME + ".new", 0o666)
        os.replace(RESUME + ".new", RESUME)
        print("continue:", g["emulator"], os.path.basename(g["core"]), g["rom"], flush=True)

    def run(self):
        while True:
            self.draw()
            k = self.inp.poll()
            if k is None:
                continue
            if k in ("b", "quit"):
                return 0
            if not self.games:
                continue
            if k == "left":
                self.i = (self.i - 1) % len(self.games)
            elif k == "right":
                self.i = (self.i + 1) % len(self.games)
            elif k == "a":
                self.resume(self.games[self.i])
                return 0


if __name__ == "__main__":
    app = None
    try:
        app = Recents(after_menu="--after-menu" in sys.argv)
        code = app.run()
    except Exception:
        import traceback
        traceback.print_exc()
        code = 3
    finally:
        if app:
            app.s.close()
    sys.exit(code)
