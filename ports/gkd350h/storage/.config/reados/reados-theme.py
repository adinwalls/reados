#!/usr/bin/env python3
"""readOS theme chooser for the GKD350H Ultra: the "theme" item in the options list.

The six readOS themes, each shown in its own colours as it is highlighted.  A picks one: the choice is
written to /storage/.config/reados/theme and the list menu is started again, because it only reads its
theme as it starts (reados-guard.py puts the choice into the menu's settings on the way).

reados-theme.py --colours   prints "bg,fg,mute" of the theme in use and exits (for reader.sh).
Test on a PC: READOS_THEME_MOCK=1, with the DARKWIFI_* variables described in music/darkwifi.py."""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "music"))
os.environ.setdefault("DARKWIFI_THEMES", "/storage/.config/reados/themes")
os.environ.setdefault("DARKWIFI_SHARE", "/storage/.config/reados")
import darkwifi as ui

MOCK = os.environ.get("READOS_THEME_MOCK") == "1"
CHOICE = os.path.join(HERE, "theme")
LOG = os.path.join(HERE, "theme.log")
NAMES = ["Paper", "Sage", "Ink", "Teal", "Midnight", "Plum"]        # the two light ones first


def log(msg):
    try:
        with open(LOG, "a") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


class App(ui.App):
    def __init__(self):
        ui.load_conf()
        self.current = ui.theme_name()
        ui.find_fonts(self.current)
        self.s = ui.Screen(ui.PALETTES[self.current])
        self.inp = ui.Input(self.s)
        self.sel = NAMES.index(self.current) if self.current in NAMES else 0
        self.shown = self.current

    def show(self, name):
        """Redraw everything in this theme's colours."""
        if name == self.shown:
            return
        s = self.s
        s.pal = {k: tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))
                 for k, v in zip(("bg", "fg", "mute", "sel", "line"), ui.PALETTES[name])}
        for v in s.cache.values():
            s.sdl.SDL_DestroyTexture(v[0])
        s.cache.clear()
        self.shown = name

    def draw_list(self):
        s = self.s
        self.show(NAMES[self.sel])
        s.begin()
        s.text("theme", s.w * 0.08, s.h * 0.07, "italic", 0.048, "mute")
        row_h, y0 = s.h * 0.118, s.h * 0.17
        for i, name in enumerate(NAMES):
            y = y0 + i * row_h
            if name == self.current:
                s.text("in use", s.w * 0.92, y + s.h * 0.022, "italic", 0.04, "mute", "r")
            s.text(name.lower(), s.w * 0.08, y, "bold", 0.066, "fg" if i == self.sel else "mute")
        self.hints([("a", "use this theme"), ("b", "back")])
        s.end()

    def apply(self, name):
        log("theme: %s" % name)
        if MOCK:
            return
        with open(CHOICE + ".new", "w") as f:
            f.write(name + "\n"); f.flush(); os.fsync(f.fileno())
        os.replace(CHOICE + ".new", CHOICE)
        # The menu started this program, so restarting the menu ends it too: hand the restart to the
        # system, and keep this screen up meanwhile so the old colours are not seen again.
        unit = "reados-theme-%d-%d" % (os.getpid(), int(time.time()))
        subprocess.run(["systemd-run", "--unit=" + unit, "--collect", "sh", "-c",
                        "sleep 0.5; systemctl restart essway.service; systemctl restart reados-recents.service"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        # Opened from the list menu, this program ends with it.  Opened from the Menu button's options
        # list it lives on, so it waits here until the new menu answers, 15 seconds at most.
        import urllib.request
        start = time.monotonic(); checked = start + 4
        while time.monotonic() < start + 15:
            self.message("changing theme", "one moment")
            self.inp.poll()
            if time.monotonic() >= checked:
                checked = time.monotonic() + 1
                try:
                    urllib.request.urlopen("http://localhost:1234/caps", timeout=1).read()
                    time.sleep(1.5)
                    break
                except Exception:
                    pass

    def run(self):
        while True:
            self.draw_list()
            k = self.inp.poll()
            if k is None: continue
            if k in ("b", "quit"): return
            if k == "up": self.sel = (self.sel - 1) % len(NAMES)
            elif k == "down": self.sel = (self.sel + 1) % len(NAMES)
            elif k == "a":
                if NAMES[self.sel] != self.current:
                    self.apply(NAMES[self.sel])
                return


if __name__ == "__main__":
    if sys.argv[1:] == ["--colours"]:
        print(",".join(ui.PALETTES[ui.theme_name()][:3]))
        sys.exit(0)
    app = None
    try:
        app = App()
        app.run()
        code = 0
    except Exception:
        import traceback
        log(traceback.format_exc())
        code = 3
    finally:
        if app:
            try: app.s.close()
            except Exception: pass
    sys.exit(code)
