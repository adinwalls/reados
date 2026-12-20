#!/usr/bin/env python3
"""readOS battery indicator for the GKD350H Ultra: Wi-Fi, battery and per cent in the top right corner.

The stock menu draws its own, but it stops reading the battery for good once a game has been started
(found 2026-12-20: it then shows the level from before that game until the menu is restarted, and never
the charging sign).  The menu program is closed, so readOS draws the same three things itself in a small
window that sits exactly over the menu's, reading the system's own values.

The window shows only while the menu is the program in front: a game, the reader, the options list and
the other readOS screens never have it on top.  It also goes away while the menu's screen saver has the
screen black: the menu runs the two small scripts in emulationstation/scripts/screensaver-start and -stop,
which leave a note in SAVER and wake this program.  It never takes the buttons away from the menu.  The menu
must not be full-screen underneath (a full-screen window hides every other one), so it is put back to an
ordinary window of the same size whenever it is found full-screen, which it is after every game.

  reados-battery.py                      run (reados-battery.service)
  reados-battery.py --shot FILE.bmp      draw once into a picture and exit, for testing on a PC:
        READOS_BATTERY_MOCK="87,Charging,1"   per cent, status, Wi-Fi 1/0
        READOS_BATTERY_THEME=Ink              palette     READOS_BATTERY_FONT=/path/to/FolioLowercase-Regular.ttf
"""
import ctypes, glob, json, os, re, select, signal, socket, struct, sys, time
from ctypes import c_char_p, c_int, c_uint8, c_uint32, c_void_p, Structure, POINTER

TITLE = "readOS battery"
W, H = 260, 84                       # the window; its right edge is the screen's
MID = 42                             # the row everything is centred on (where the menu draws its own)
FONT = os.environ.get("READOS_BATTERY_FONT",
                      "/storage/.config/emulationstation/themes/readOS-Paper/assets/FolioLowercase-Regular.ttf")
FONT_SIZE = 34
SETTINGS = "/storage/.config/emulationstation/es_settings.cfg"
PALETTES = {  # bg, fg   (same values as reados-recents.py)
    "Paper": ("ECE9E1", "111111"), "Ink": ("0B0B0C", "F5F5F2"), "Teal": ("0A3A3D", "F6F1DC"),
    "Midnight": ("0E1630", "EEF1FA"), "Plum": ("2A1230", "FFE9DC"), "Sage": ("E4EADF", "1F2A22"),
}
RUNTIME = os.environ.get("XDG_RUNTIME_DIR", "/run/0-runtime-dir")
MENU = "emulationstation"
PIDFILE = "/tmp/reados-battery.pid"
SAVER = "/tmp/reados-saver"          # exists while the menu's screen saver is on (see the scripts named above)


def saver_on():
    """The note counts only if it was left by the menu that is running now, not by one before a restart."""
    try:
        left = os.stat(SAVER).st_mtime
    except OSError:
        return False
    for p in glob.glob("/proc/[0-9]*/comm"):
        if read(p) == MENU[:15]:               # the kernel keeps only 15 letters of a program's name
            try:
                return left >= os.stat(os.path.dirname(p)).st_mtime
            except OSError:
                pass
    return False


def log(msg):
    try:
        with open("/storage/.config/reados/battery.log", "a") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


def palette():
    name = os.environ.get("READOS_BATTERY_THEME", "")
    if not name:
        name = "Paper"
        try:
            m = re.search(r'name="ThemeSet" value="readOS-([^"]*)"', open(SETTINGS).read())
            if m:
                name = m.group(1)
        except OSError:
            pass
    bg, fg = PALETTES.get(name, PALETTES["Paper"])
    return tuple(tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) for c in (bg, fg))


# ---- what to show ---------------------------------------------------------------------------------

def read(path):
    try:
        return open(path).read().strip()
    except OSError:
        return ""


def reading():
    """(per cent or None, charging, wifi)."""
    mock = os.environ.get("READOS_BATTERY_MOCK")
    if mock:
        p, status, wifi = mock.split(",")
        return int(p), status in ("Charging", "Full"), wifi == "1"
    level, status, plugged = None, "", False
    for d in sorted(glob.glob("/sys/class/power_supply/*")):
        kind = read(d + "/type")
        if kind == "Battery" and level is None:
            try:
                level = max(0, min(100, int(read(d + "/capacity"))))
            except ValueError:
                pass
            status = read(d + "/status")
        elif read(d + "/online") == "1":
            plugged = True
    charging = status == "Charging" or (plugged and status in ("Full", "Not charging"))
    wifi = any(read(n + "/operstate") == "up" for n in glob.glob("/sys/class/net/wl*"))
    return level, charging, wifi


# ---- drawing --------------------------------------------------------------------------------------

def rounded(x, y, x0, y0, x1, y1, r):
    if not (x0 <= x <= x1 and y0 <= y <= y1):
        return False
    cx = x0 + r if x < x0 + r else x1 - r if x > x1 - r else x
    cy = y0 + r if y < y0 + r else y1 - r if y > y1 - r else y
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def in_polygon(x, y, pts):
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]; xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


BODY_W, BODY_H, NUB = 46, 24, 4
WIFI_W = 44
BOLT = [(4, -10), (-8, 2), (-1, 2), (-4, 10), (8, -2), (1, -2)]


def icons(buf, bg, fg, level, charging, wifi, bx):
    """Paint the battery with its left edge at bx, and the Wi-Fi sign left of it, into the RGB buffer."""
    by = MID - BODY_H // 2
    x0, y0, x1, y1 = bx, by, bx + BODY_W, by + BODY_H
    fill_to = x0 + 6 + (BODY_W - 12) * (level or 0) / 100.0
    bolt = [(bx + BODY_W / 2 + px, MID + py) for px, py in BOLT]
    wx = bx - 14 - WIFI_W / 2            # centre of the Wi-Fi sign
    wy = MID + 12                         # its dot

    def battery(x, y):
        if rounded(x, y, x0, y0, x1, y1, 5) and not rounded(x, y, x0 + 3, y0 + 3, x1 - 3, y1 - 3, 2.5):
            return True
        if x1 <= x <= x1 + NUB and y0 + 7 <= y <= y1 - 7:
            return True
        if charging:
            return in_polygon(x, y, bolt)
        return x0 + 6 <= x <= fill_to and y0 + 6 <= y <= y1 - 6

    def wifi_sign(x, y):
        dx, dy = x - wx, y - wy
        d2 = dx * dx + dy * dy
        if d2 <= 4.2 * 4.2:
            return True
        if dy >= 0 or abs(dx) > -dy:
            return False
        return 9.5 * 9.5 <= d2 <= 13.5 * 13.5 or 18 * 18 <= d2 <= 22 * 22 or 26.5 * 26.5 <= d2 <= 30.5 * 30.5

    left = int(wx - WIFI_W / 2) - 1 if wifi else x0 - 1
    N = 4
    steps = [(i + 0.5) / N for i in range(N)]
    for py in range(max(0, y0 - 14), min(H, y1 + 14)):
        for px in range(max(0, left), min(W, x1 + NUB + 2)):
            hit = 0
            for sy in steps:
                for sx in steps:
                    x, y = px + sx, py + sy
                    if battery(x, y) or (wifi and x < x0 - 6 and wifi_sign(x, y)):
                        hit += 1
            if hit:
                a = hit / float(N * N)
                o = (py * W + px) * 3
                for k in range(3):
                    buf[o + k] = int(bg[k] + (fg[k] - bg[k]) * a + 0.5)


class Surface(Structure):
    _fields_ = [("flags", c_uint32), ("format", c_void_p), ("w", c_int), ("h", c_int), ("pitch", c_int), ("pixels", c_void_p)]


class Color(Structure):
    _fields_ = [("r", c_uint8), ("g", c_uint8), ("b", c_uint8), ("a", c_uint8)]


class Rect(Structure):
    _fields_ = [("x", c_int), ("y", c_int), ("w", c_int), ("h", c_int)]


class Painter:
    def __init__(self, window=True):
        self.sdl = s = ctypes.CDLL("libSDL2-2.0.so.0")
        self.ttf = t = ctypes.CDLL(os.environ.get("DARKWIFI_TTF", "libSDL2_ttf-2.0.so.0"))
        s.SDL_GetError.restype = c_char_p
        s.SDL_CreateWindow.restype = c_void_p
        s.SDL_CreateWindow.argtypes = [c_char_p, c_int, c_int, c_int, c_int, c_uint32]
        s.SDL_CreateRGBSurfaceWithFormat.restype = POINTER(Surface)
        s.SDL_CreateRGBSurfaceWithFormat.argtypes = [c_uint32, c_int, c_int, c_int, c_uint32]
        s.SDL_GetWindowSurface.restype = c_void_p
        s.SDL_GetWindowSurface.argtypes = [c_void_p]
        s.SDL_UpdateWindowSurface.argtypes = [c_void_p]
        s.SDL_UpperBlit.argtypes = [c_void_p, c_void_p, c_void_p, c_void_p]
        s.SDL_FreeSurface.argtypes = [c_void_p]
        s.SDL_ShowWindow.argtypes = [c_void_p]
        s.SDL_HideWindow.argtypes = [c_void_p]
        s.SDL_PollEvent.argtypes = [c_void_p]
        s.SDL_RWFromFile.restype = c_void_p
        s.SDL_RWFromFile.argtypes = [c_char_p, c_char_p]
        s.SDL_SaveBMP_RW.argtypes = [c_void_p, c_void_p, c_int]
        t.TTF_OpenFont.restype = c_void_p
        t.TTF_OpenFont.argtypes = [c_char_p, c_int]
        t.TTF_RenderUTF8_Blended.restype = POINTER(Surface)
        t.TTF_RenderUTF8_Blended.argtypes = [c_void_p, c_char_p, Color]
        if s.SDL_Init(0x20) != 0 or t.TTF_Init() != 0:
            raise RuntimeError("SDL: " + (s.SDL_GetError() or b"").decode())
        self.font = t.TTF_OpenFont(FONT.encode(), FONT_SIZE)
        if not self.font:
            raise RuntimeError("font: " + FONT)
        self.canvas = s.SDL_CreateRGBSurfaceWithFormat(0, W, H, 24, 0x17101803)          # RGB24
        self.win = None
        if window:
            # hidden, without a frame, never resizable: the compositor floats such a window
            self.win = s.SDL_CreateWindow(TITLE.encode(), 0x2FFF0000, 0x2FFF0000, W, H, 0x8 | 0x10)
            if not self.win:
                raise RuntimeError("window: " + (s.SDL_GetError() or b"").decode())
            s.SDL_ShowCursor(0)
        self.shown = False

    def paint(self, bg, fg, level, charging, wifi):
        text = self.ttf.TTF_RenderUTF8_Blended(self.font, ("%d%%" % level if level is not None else "").encode() or b" ",
                                               Color(fg[0], fg[1], fg[2], 255))
        tw, th = (text.contents.w, text.contents.h) if text else (0, 0)
        tx = W - 27 - tw
        buf = bytearray(bytes(bg) * (W * H))
        icons(buf, bg, fg, level, charging, wifi, tx - 12 - BODY_W - NUB)
        c = self.canvas.contents
        rows = (ctypes.c_char * (W * 3)).from_buffer
        for y in range(H):
            ctypes.memmove(c.pixels + y * c.pitch, rows(buf, y * W * 3), W * 3)
        if text:
            self.sdl.SDL_UpperBlit(text, None, self.canvas, ctypes.byref(Rect(tx, MID - th // 2 - 1, tw, th)))
            self.sdl.SDL_FreeSurface(text)

    def present(self):
        if self.win and self.shown:
            ws = self.sdl.SDL_GetWindowSurface(self.win)
            if ws:
                self.sdl.SDL_UpperBlit(self.canvas, None, ws, None)
                self.sdl.SDL_UpdateWindowSurface(self.win)

    def show(self):
        if not self.shown:
            self.sdl.SDL_ShowWindow(self.win)
            self.shown = True
        self.pump()
        self.present()

    def hide(self):
        if self.shown:
            self.sdl.SDL_HideWindow(self.win)
            self.shown = False
        self.pump()

    def pump(self):
        event = ctypes.create_string_buffer(64)
        again = False
        while self.sdl.SDL_PollEvent(event):
            kind = struct.unpack_from("I", event.raw)[0]
            if kind == 0x100:                    # SDL_QUIT: the display went away; systemd starts us again
                raise SystemExit(1)
            if kind == 0x200:                    # the window was shown, uncovered or changed
                again = True
        return again

    def save(self, path):
        self.sdl.SDL_SaveBMP_RW(self.canvas, self.sdl.SDL_RWFromFile(path.encode(), b"wb"), 1)


# ---- the compositor (sway) ------------------------------------------------------------------------

class Sway:
    MAGIC = b"i3-ipc"

    def __init__(self):
        socks = glob.glob(RUNTIME + "/sway-ipc.*.sock")
        if not socks:
            raise RuntimeError("no compositor yet")
        self.cmd = self.connect(socks[0])
        self.events = self.connect(socks[0])
        self.send(self.events, 2, '["window"]')
        self.receive(self.events)
        self.poke, poker = os.pipe()               # a signal (the screen saver scripts) ends the wait too
        os.set_blocking(poker, False)
        signal.set_wakeup_fd(poker)
        signal.signal(signal.SIGUSR1, lambda *a: None)

    @staticmethod
    def connect(path):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(path)
        return s

    def send(self, sock, kind, payload=""):
        data = payload.encode()
        sock.sendall(self.MAGIC + struct.pack("<II", len(data), kind) + data)

    def receive(self, sock):
        head = b""
        while len(head) < 14:
            more = sock.recv(14 - len(head))
            if not more:
                raise SystemExit(1)              # the compositor went away
            head += more
        size, kind = struct.unpack("<II", head[6:])
        body = b""
        while len(body) < size:
            more = sock.recv(size - len(body))
            if not more:
                raise SystemExit(1)
            body += more
        return kind, body

    def run(self, command):
        self.send(self.cmd, 0, command)
        return self.receive(self.cmd)[1]

    def look(self):
        """(program in front, is the menu full-screen, is our window in front)."""
        self.send(self.cmd, 4)
        tree = json.loads(self.receive(self.cmd)[1].decode("utf-8", "replace"))
        front, menu_full, ours = None, False, False
        stack = [tree]
        while stack:
            n = stack.pop()
            if n.get("app_id") == MENU and n.get("fullscreen_mode"):
                menu_full = True
            if n.get("focused"):
                front = n.get("app_id") or n.get("name")
                ours = n.get("name") == TITLE
            stack.extend(n.get("nodes", []))
            stack.extend(n.get("floating_nodes", []))
        return front, menu_full, ours

    def wait(self, seconds):
        """True if a window came, went or changed within that time."""
        ready = select.select([self.events, self.poke], [], [], seconds)[0]
        if not ready:
            return False
        if self.poke in ready:
            os.read(self.poke, 64)
            if self.events not in ready:
                return True
        self.receive(self.events)
        while select.select([self.events], [], [], 0.05)[0]:      # several arrive together
            self.receive(self.events)
        return True


def main():
    if sys.argv[1:2] == ["--shot"]:
        p = Painter(window=False)
        bg, fg = palette()
        p.paint(bg, fg, *reading())
        p.save(sys.argv[2])
        return
    sway = Sway()
    painter = Painter()
    x = 1600
    try:
        outputs = [n for n in json.loads((sway.send(sway.cmd, 3), sway.receive(sway.cmd))[1][1]) if n.get("active")]
        x = outputs[0]["rect"]["width"]
    except Exception:
        pass
    # our window: never the one the buttons go to, no frame, in the top right corner
    sway.run('no_focus [title="^%s$"]' % TITLE)
    place = '[title="^%s$"] border none, move absolute position %d 0' % (TITLE, x - W)
    sway.run('for_window [title="^%s$"] floating enable, border none, move absolute position %d 0' % (TITLE, x - W))
    with open(PIDFILE, "w") as f:
        f.write(str(os.getpid()))
    log("started")
    drawn = None
    while True:
        front, menu_full, ours = sway.look()
        if ours:                                  # it must never keep the buttons
            sway.run('[app_id="%s"] focus' % MENU)
            front = MENU
        if front == MENU and not saver_on():
            if menu_full:
                sway.run('[app_id="%s"] fullscreen disable' % MENU)
            now = (palette(), reading())
            if now != drawn:
                (bg, fg), (level, charging, wifi) = now
                painter.paint(bg, fg, level, charging, wifi)
                drawn = now
            fresh = not painter.shown
            painter.show()
            if fresh:
                time.sleep(0.15)
                sway.run(place)                   # the rule above is not always applied to a window shown again
                painter.pump()
                painter.present()
                continue                          # look again at once: showing it must not have taken the buttons
        else:
            painter.hide()
        changed = sway.wait(5)
        if painter.pump() or changed:
            painter.present()


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as err:
        log("stopped: %s" % err)
        sys.exit(1)
