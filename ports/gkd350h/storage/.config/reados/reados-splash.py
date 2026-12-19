#!/usr/bin/env python3
"""readOS: a full-screen card with one or two lines, in the theme's letters, like the A10 mini's
power-down screen.   reados-splash.py SECONDS "first line" ["second line"]
Started by reados-power.py when the power key is held; it stays up until the handheld is off."""
import os, signal, sys, time
sys.path.insert(0, "/storage/.config/reados/music")
os.environ.setdefault("DARKWIFI_THEMES", "/storage/.config/reados/themes")
os.environ.setdefault("DARKWIFI_SHARE", "/storage/.config/reados")
import darkwifi as ui


def main():
    seconds = float(sys.argv[1])
    lines = [a for a in sys.argv[2:4] if a]
    ui.load_conf()
    theme = ui.theme_name()
    ui.find_fonts(theme)
    s = ui.Screen(ui.PALETTES[theme])
    # The drawing library takes over "please stop" and this card never looked at it, so shutting down
    # waited for the card.  Give the signal back: when the system says stop, this ends at once.
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    end = time.time() + seconds
    shot = os.environ.get("SPLASH_SHOT")
    while time.time() < end:                     # drawn again and again: the screen's real size arrives late
        s.sdl.SDL_PumpEvents()                   # or the window never hears that it is full-screen
        s.begin()
        y = s.h * (0.5 - 0.055 * len(lines))
        for line in lines:
            s.text(line, s.w * 0.08, y, face="bold", frac=0.085)
            y += s.h * 0.11
        s.end()
        if shot:
            s.shot(shot); shot = None
        time.sleep(0.1)
    s.close()


if __name__ == "__main__":
    main()
