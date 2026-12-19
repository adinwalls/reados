#!/usr/bin/env python3
"""readOS recents for the GKD350H Ultra: the last five games, one picture at a time.

Opened by the Home button on the main list (see reados-power.py).  Left and right move, A continues the
game, B or Home closes.

It runs all the time with its window hidden, so that Home can show it at once: starting Python and the
drawing library each time took over a second.  reados-power.py sends it SIGUSR1 to open.  The text is
drawn first and the picture a moment later.  The picture is the one RetroArch saves with each automatic save, so it shows
exactly where the game was left.  The list comes from recent.tsv, written by readOS's game launcher.
"""
import ctypes, glob, os, re, select, signal, struct, subprocess, sys, time, urllib.request
from ctypes import c_char_p, c_int, c_uint8, c_uint32, c_void_p, byref, Structure

HERE = "/storage/.config/reados"
RECENT = HERE + "/recent.tsv"
STATES = "/storage/roms/savestates"
SHOTS = HERE + "/shots"
THEME = "/storage/.config/emulationstation/themes/readOS-Paper/assets"
PIDFILE = "/tmp/reados-recents.pid"          # this program, waiting
OPENFILE = "/tmp/reados-recents.open"        # exists while the screen is showing
DEAF_SECONDS = 0.8                           # a second Home press while it appears must not close it again
PALETTES = {  # bg, fg, mute   (same values as music/darkwifi.py)
    "Paper": ("ECE9E1", "111111", "6E6E6E"), "Ink": ("0B0B0C", "F5F5F2", "8C8C88"), "Teal": ("0A3A3D", "F6F1DC", "7FB7B1"),
    "Midnight": ("0E1630", "EEF1FA", "8D97B8"), "Plum": ("2A1230", "FFE9DC", "B792B0"), "Sage": ("E4EADF", "1F2A22", "6B7A6E"),
}

def palette():
    """The colours of the theme in use.  Read once at start: changing the theme restarts this program."""
    name = "Paper"
    try:
        m = re.search(r'name="ThemeSet" value="readOS-([^"]*)"', open("/storage/.config/emulationstation/es_settings.cfg").read())
        if m and m.group(1) in PALETTES:
            name = m.group(1)
    except OSError:
        pass
    return tuple(tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) for c in PALETTES[name])

BG, FG, MUTE = palette()
EVENT = struct.Struct("llHHi")
EV_KEY, BTN_B, BTN_A, BTN_L1, BTN_R1, LEFT, RIGHT, HOME = 1, 304, 305, 310, 311, 546, 547, 704

class Rect(Structure):
    _fields_ = [("x", c_int), ("y", c_int), ("w", c_int), ("h", c_int)]

class Color(Structure):
    _fields_ = [("r", c_uint8), ("g", c_uint8), ("b", c_uint8), ("a", c_uint8)]

def system_names():
    """Short name -> the name the list shows, e.g. gba -> Game Boy Advance.  Empty if the list cannot be read."""
    names = {}
    for path in ("/storage/.config/emulationstation/es_systems.cfg", "/etc/emulationstation/es_systems.cfg"):
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for block in re.findall(r"<system>(.*?)</system>", text, re.S):
            name = re.search(r"<name>(.*?)</name>", block, re.S)
            full = re.search(r"<fullname>(.*?)</fullname>", block, re.S)
            if name and full and name.group(1).strip() not in names:
                names[name.group(1).strip()] = full.group(1).strip().replace("&amp;", "&")
    return names

def recent_games(limit=5):
    """Newest first, each game once, only games that still exist."""
    games, seen = [], set()
    names = system_names()
    try:
        lines = open(RECENT, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return games
    for line in reversed(lines):
        parts = line.split("\t")
        if len(parts) != 3 or parts[2] in seen or not os.path.exists(parts[2]):
            continue
        seen.add(parts[2])
        stem = os.path.splitext(os.path.basename(parts[2]))[0]
        title = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", stem).strip() or stem
        title = re.sub(r"^(.*), (The|A|An)$", r"\2 \1", title)        # "Legend of Zelda, The" reads the right way round
        picture = None
        for candidate in (os.path.join(SHOTS, parts[1], stem + ".jpg"),              # readOS's own, off the screen
                          os.path.join(STATES, parts[1], stem + ".state.auto.png")):  # RetroArch's, if it made one
            if os.path.exists(candidate):
                picture = candidate
                break
        games.append({"system": parts[1], "rom": parts[2], "title": title, "picture": picture,
                      "system_name": names.get(parts[1], parts[1])})
        if len(games) == limit:
            break
    return games

def pad_device():
    for name in sorted(os.listdir("/sys/class/input")):
        if name.startswith("event"):
            try:
                caps = open("/sys/class/input/%s/device/capabilities/key" % name).read().split()
                if int("".join(c.rjust(16, "0") for c in caps), 16) >> HOME & 1:
                    return "/dev/input/" + name
            except (OSError, ValueError):
                pass
    return None

class Screen:
    def __init__(self):
        self.sdl = s = ctypes.CDLL("libSDL2-2.0.so.0")
        self.ttf = t = ctypes.CDLL("libSDL2_ttf-2.0.so.0")
        self.img = i = ctypes.CDLL("libSDL2_image-2.0.so.0")
        for fn in ("SDL_CreateWindow", "SDL_CreateRenderer", "SDL_CreateTextureFromSurface"):
            getattr(s, fn).restype = c_void_p
        s.SDL_GetError.restype = c_char_p
        t.TTF_OpenFont.restype = c_void_p
        t.TTF_OpenFont.argtypes = [c_char_p, c_int]
        t.TTF_RenderUTF8_Blended.restype = c_void_p
        t.TTF_RenderUTF8_Blended.argtypes = [c_void_p, c_char_p, Color]
        i.IMG_LoadTexture.restype = c_void_p
        i.IMG_LoadTexture.argtypes = [c_void_p, c_char_p]
        s.SDL_CreateWindow.argtypes = [c_char_p, c_int, c_int, c_int, c_int, c_uint32]
        s.SDL_CreateRenderer.argtypes = [c_void_p, c_int, c_uint32]
        s.SDL_CreateTextureFromSurface.argtypes = [c_void_p, c_void_p]
        s.SDL_FreeSurface.argtypes = [c_void_p]
        s.SDL_DestroyTexture.argtypes = [c_void_p]
        s.SDL_QueryTexture.argtypes = [c_void_p, c_void_p, c_void_p, c_void_p, c_void_p]
        s.SDL_RenderCopy.argtypes = [c_void_p, c_void_p, c_void_p, c_void_p]
        s.SDL_SetRenderDrawColor.argtypes = [c_void_p, c_uint8, c_uint8, c_uint8, c_uint8]
        s.SDL_RenderClear.argtypes = [c_void_p]
        s.SDL_RenderPresent.argtypes = [c_void_p]
        s.SDL_GetRendererOutputSize.argtypes = [c_void_p, c_void_p, c_void_p]
        s.SDL_PollEvent.argtypes = [c_void_p]
        s.SDL_DestroyWindow.argtypes = [c_void_p]
        s.SDL_SetHint.argtypes = [c_char_p, c_char_p]
        if s.SDL_Init(0x20) != 0 or t.TTF_Init() != 0:
            raise RuntimeError("SDL: " + (s.SDL_GetError() or b"").decode())
        s.SDL_ShowWindow.argtypes = [c_void_p]
        s.SDL_HideWindow.argtypes = [c_void_p]
        s.SDL_RaiseWindow.argtypes = [c_void_p]
        # A hidden window of exactly the screen's size, which the compositor floats over the menu.  A
        # full-screen one makes the menu's window change size as it comes and goes, and on closing its
        # last picture was seen stretched for a moment.
        box = (c_int * 4)()
        ww, wh = (box[2], box[3]) if s.SDL_GetDisplayBounds(0, box) == 0 and box[2] > 0 and box[3] > 0 else (1600, 1440)
        self.win = s.SDL_CreateWindow(b"readOS recents", 0x2FFF0000, 0x2FFF0000, ww, wh, 0x8)   # hidden
        self.ruled = False
        if not self.win:
            raise RuntimeError("window: " + (s.SDL_GetError() or b"").decode())
        self.ren = s.SDL_CreateRenderer(self.win, -1, 0) or s.SDL_CreateRenderer(self.win, -1, 1)
        if not self.ren:
            raise RuntimeError("renderer: " + (s.SDL_GetError() or b"").decode())
        s.SDL_ShowCursor(0)
        w, h = c_int(), c_int()
        s.SDL_GetRendererOutputSize(self.ren, byref(w), byref(h))
        self.w, self.h = w.value, h.value
        self.fonts, self.pictures = {}, {}

    def pump(self):
        """Handle window events.  Returns True if the window changed (shown, resized, uncovered)."""
        event = ctypes.create_string_buffer(64)
        changed = False
        while self.sdl.SDL_PollEvent(event):
            kind = struct.unpack_from("I", event.raw)[0]
            if kind == 0x100:                                       # SDL_QUIT: the display went away
                raise SystemExit(1)                                 # systemd starts us again
            if kind == 0x200:                                       # SDL_WINDOWEVENT
                changed = True
        return changed

    def show(self):
        # After a game the list menu comes back as a full-screen window (before any game it is not).
        # While it is, the display keeps showing the menu's last picture instead of ours, although it
        # reports our window as the one in front.  Put the menu back to how it is before a game.
        try:
            socks = glob.glob(os.environ.get("XDG_RUNTIME_DIR", "/run/0-runtime-dir") + "/sway-ipc.*.sock")
            if socks:
                subprocess.run(["swaymsg", "-s", socks[0], '[app_id="emulationstation"] fullscreen disable'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
                if not self.ruled:      # once: our window gets no frame and sits in the screen's corner, each time it shows
                    done = subprocess.run(["swaymsg", "-s", socks[0], 'for_window [title="^readOS recents$"] '
                                           'border none, move absolute position 0 0'],
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
                    self.ruled = done.returncode == 0
        except (OSError, subprocess.SubprocessError):
            pass
        self.sdl.SDL_ShowWindow(self.win)
        self.sdl.SDL_RaiseWindow(self.win)
        self.pump()
        w, h = c_int(), c_int()
        self.sdl.SDL_GetRendererOutputSize(self.ren, byref(w), byref(h))
        self.w, self.h = w.value, h.value

    def hide(self):
        self.sdl.SDL_HideWindow(self.win)
        for tex in self.pictures.values():
            if tex:
                self.sdl.SDL_DestroyTexture(tex)
        self.pictures = {}
        self.pump()

    def text(self, string, x, y, face, frac, colour, right=False, max_w=None):
        if not string:
            return
        size = max(8, int(self.h * frac))
        if (face, size) not in self.fonts:
            self.fonts[(face, size)] = self.ttf.TTF_OpenFont(("%s/FolioLowercase-%s.ttf" % (THEME, face)).encode(), size)
        surf = self.ttf.TTF_RenderUTF8_Blended(self.fonts[(face, size)], string.encode("utf-8"), Color(*colour, 255))
        if not surf:
            return
        tex = self.sdl.SDL_CreateTextureFromSurface(self.ren, surf)
        self.sdl.SDL_FreeSurface(surf)
        w, h = c_int(), c_int()
        self.sdl.SDL_QueryTexture(tex, None, None, byref(w), byref(h))
        dw = min(w.value, max_w) if max_w else w.value
        if right:
            x -= dw
        self.sdl.SDL_RenderCopy(self.ren, tex, byref(Rect(0, 0, dw, h.value)), byref(Rect(int(x), int(y), dw, h.value)))
        self.sdl.SDL_DestroyTexture(tex)

    def picture(self, path, x, y, box_w, box_h):
        """Draw the picture as large as fits the box, left-aligned, in whole pixel steps so it stays sharp."""
        if path not in self.pictures:
            # photos of the screen are shrunk smoothly; small pixel pictures are enlarged in sharp steps
            self.sdl.SDL_SetHint(b"SDL_RENDER_SCALE_QUALITY", b"1" if path.endswith(".jpg") else b"0")
            self.pictures[path] = self.img.IMG_LoadTexture(self.ren, path.encode())
        tex = self.pictures[path]
        if not tex:
            return False
        w, h = c_int(), c_int()
        self.sdl.SDL_QueryTexture(tex, None, None, byref(w), byref(h))
        scale = min(box_w / w.value, box_h / h.value)
        if scale >= 1 and not path.endswith(".jpg"):
            scale = int(scale)
        dw, dh = int(w.value * scale), int(h.value * scale)
        self.sdl.SDL_RenderCopy(self.ren, tex, None, byref(Rect(int(x), int(y + (box_h - dh) / 2), dw, dh)))
        return True

    def draw(self, games, at, pictures=True):
        s = self.sdl
        s.SDL_SetRenderDrawColor(self.ren, *BG, 255)
        s.SDL_RenderClear(self.ren)
        left, width = int(self.w * 0.08), int(self.w * 0.84)
        self.text("recent", left, self.h * 0.07, "Italic", 0.048, MUTE)
        if not games:
            self.text("nothing played yet", left, self.h * 0.42, "Bold", 0.066, MUTE)
            self.text("b  back", left, self.h * 0.915, "Italic", 0.042, MUTE)
        else:
            game = games[at]
            self.text("%d / %d" % (at + 1, len(games)), left + width, self.h * 0.07, "Italic", 0.048, MUTE, right=True)
            if not pictures:
                pass                                            # first frame: words only, at once
            elif not (game["picture"] and self.picture(game["picture"], left, self.h * 0.16, width, self.h * 0.58)):
                self.text("no picture yet", left, self.h * 0.42, "Italic", 0.048, MUTE)
            self.text(game["title"], left, self.h * 0.762, "Bold", 0.066, FG, max_w=width)
            self.text(game.get("system_name") or game["system"], left, self.h * 0.845, "Italic", 0.042, MUTE, max_w=width)
            self.text("a  play   ·   b  back", left, self.h * 0.915, "Italic", 0.042, MUTE)
        s.SDL_RenderPresent(self.ren)

    def close(self):
        self.sdl.SDL_DestroyWindow(self.win)
        self.sdl.SDL_Quit()

def launch(rom):
    """Ask the menu to start the game, so it runs exactly as if picked from its list."""
    req = urllib.request.Request("http://localhost:1234/launch", data=rom.encode("utf-8"), method="POST")
    try:
        urllib.request.urlopen(req, timeout=5).read()
        return True
    except Exception as err:
        sys.stderr.write("launch failed: %s\n" % err)
        return False

def browse(screen):
    """Show the screen until a game is picked or it is closed.  Returns the game's file, or None."""
    games = recent_games()
    open(OPENFILE, "w").close()
    pad = pad_device()
    fd = os.open(pad, os.O_RDONLY | os.O_NONBLOCK) if pad else None
    at, chosen, opened = 0, None, time.monotonic()
    try:
        screen.show()
        screen.draw(games, at, pictures=False)
        screen.draw(games, at)
        drawn = time.monotonic()
        while chosen is None:
            # Draw again whenever the window changes, often in the first two seconds and then once a second.
            # After a game the list menu is full screen, and the display then throws away what we drew
            # before it had made room for us: without this the old menu picture stayed on screen.
            now = time.monotonic()
            starting = now - opened < 2.0
            if screen.pump() or now - drawn >= (0.1 if starting else 1.0):
                screen.draw(games, at)
                drawn = now
            if fd is None or now - opened > 120:                 # no buttons, or forgotten: get out of the way
                break
            ready, _, _ = select.select([fd], [], [], 0.1 if starting else 0.25)
            if not ready:
                continue
            try:
                data = os.read(fd, EVENT.size * 64)
            except BlockingIOError:
                continue
            redraw = False
            for off in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, etype, code, value = EVENT.unpack_from(data, off)
                if etype != EV_KEY or value != 1 or time.monotonic() - opened < DEAF_SECONDS:
                    continue
                if code in (BTN_B, HOME):
                    chosen = False
                elif code == BTN_A and games:
                    chosen = games[at]["rom"]
                elif code in (LEFT, BTN_L1) and games:
                    at, redraw = (at - 1) % len(games), True
                elif code in (RIGHT, BTN_R1) and games:
                    at, redraw = (at + 1) % len(games), True
            if redraw and chosen is None:
                screen.draw(games, at)
    finally:
        if fd is not None:
            os.close(fd)
        screen.hide()
        try:
            os.unlink(OPENFILE)
        except OSError:
            pass
    return chosen or None

def main():
    for stale in (OPENFILE,):
        try:
            os.unlink(stale)
        except OSError:
            pass
    screen = Screen()
    wake_r, wake_w = os.pipe()
    os.set_blocking(wake_w, False)
    signal.set_wakeup_fd(wake_w)
    signal.signal(signal.SIGUSR1, lambda *a: None)
    open(PIDFILE, "w").write(str(os.getpid()))
    while True:
        ready, _, _ = select.select([wake_r], [], [], 2.0)
        screen.pump()
        if not ready:
            continue
        os.read(wake_r, 64)
        chosen = browse(screen)
        try:
            os.set_blocking(wake_r, False)
            os.read(wake_r, 64)                                  # presses made meanwhile do not reopen it
        except BlockingIOError:
            pass
        finally:
            os.set_blocking(wake_r, True)
        if chosen:
            launch(chosen)

if __name__ == "__main__":
    main()
