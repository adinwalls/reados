#!/usr/bin/env python3
"""(GKD350H copy: used only for its screen and button code, by the music player. One change from the
A10 mini's file: Screen.begin() picks up the screen's real size when it arrives late.)

readOS Wi-Fi screen: pick a network, type the password, forget a network, turn Wi-Fi on or off.

Draws with SDL2 + SDL2_ttf through ctypes (both ship with dArkOS; no extra Python packages).
Network work is done by nmcli, the same tool dArkOS's own Wifi.sh uses.
Buttons are read straight from the gamepad with evdev; a keyboard works too (arrows, Enter, Esc, x, y).

Exit code 0 = closed normally. Anything else lets the launcher fall back to the dArkOS tool.

Test hooks (PC only):  DARKWIFI_MOCK=1  fake networks      DARKWIFI_SCRIPT=down,a,...  scripted presses
                       DARKWIFI_SHOT=prefix  save a BMP after every scripted press   DARKWIFI_SIZE=640x480
"""
import ctypes, os, re, subprocess, sys, time
from ctypes import c_int, c_uint8, c_uint32, c_void_p, c_char_p, byref, Structure

MOCK = bool(os.environ.get("DARKWIFI_MOCK"))
CONF = "/home/ark/.config/.darkwifi.conf"
SHARE = os.environ.get("DARKWIFI_SHARE", "/usr/local/share/darkos-minimal")
THEMES = os.environ.get("DARKWIFI_THEMES", "/etc/emulationstation/themes")
ES_SETTINGS = "/storage/.config/emulationstation/es_settings.cfg"      # GKD

PALETTES = {  # bg, fg, mute, selection band, hairline   (same values as tools/build_theme.py)
    "Paper":    ("ECE9E1", "111111", "6E6E6E", "DEDAD0", "C5C1B7"),
    "Ink":      ("0B0B0C", "F5F5F2", "8C8C88", "1D1D1F", "3A3A3C"),
    "Teal":     ("0A3A3D", "F6F1DC", "7FB7B1", "0F4B4F", "1D6065"),
    "Midnight": ("0E1630", "EEF1FA", "8D97B8", "18234A", "2A3868"),
    "Plum":     ("2A1230", "FFE9DC", "B792B0", "3A1D42", "553060"),
    "Sage":     ("E4EADF", "1F2A22", "6B7A6E", "D3DCCC", "BFC9B8"),
}

# gamepad codes on the A10 mini ("GO-Super Gamepad"); override in ~/.config/.darkwifi.conf, e.g. BTN_A=304
BTN = {"up": 544, "down": 545, "left": 546, "right": 547, "a": 305, "b": 304, "x": 307, "y": 308, "start": 705}
ROTATE = 0          # set ROTATE=180 in the conf file if the picture comes out upside down


def load_conf():
    global ROTATE
    try:
        for line in open(CONF):
            k, _, v = line.strip().partition("=")
            if k == "ROTATE": ROTATE = int(v)
            elif k.startswith("BTN_") and v.isdigit(): BTN[k[4:].lower()] = int(v)
    except Exception:
        pass


def theme_name():
    try:
        m = re.search(r'name="ThemeSet" value="(?:readOS-)?([^"]*)"', open(ES_SETTINGS).read())
        if m and m.group(1) in PALETTES:           # GKD: its themes are called readOS-Paper, readOS-Ink, ...
            return m.group(1)
    except Exception:
        pass
    return "Paper"


# ---------------------------------------------------------------------------------------------- network
def sh(args, timeout=45):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as ex:
        return 1, str(ex)


def nm(*args, timeout=45):
    return sh(["sudo", "-n", "nmcli"] + list(args), timeout)


def split_terse(line):
    """nmcli -t separates fields with ':' and escapes real colons as '\\:'."""
    out, cur, i = [], "", 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line):
            cur += line[i + 1]; i += 2; continue
        if ch == ":":
            out.append(cur); cur = ""
        else:
            cur += ch
        i += 1
    out.append(cur)
    return out


class Net:
    _mock_on, _mock_saved, _mock_active = True, ["Home Network"], "Home Network"

    @staticmethod
    def is_on():
        if MOCK: return Net._mock_on
        return sh(["systemctl", "is-active", "--quiet", "NetworkManager"])[0] == 0 and "enabled" in nm("radio", "wifi")[1]

    @staticmethod
    def set_on(on):                      # same steps as dArkOS's Wifi.sh
        if MOCK: Net._mock_on = on; return
        if on:
            sh(["sudo", "-n", "rfkill", "unblock", "wlan"])
            sh(["sudo", "-n", "systemctl", "enable", "NetworkManager"])
            sh(["sudo", "-n", "systemctl", "start", "NetworkManager"])
            nm("radio", "wifi", "on")
            time.sleep(4)
        else:
            sh(["sudo", "-n", "systemctl", "stop", "NetworkManager"])
            sh(["sudo", "-n", "systemctl", "disable", "NetworkManager"])
            sh(["sudo", "-n", "rfkill", "block", "wlan"])

    @staticmethod
    def saved():
        if MOCK: return list(Net._mock_saved)
        rc, out = nm("-t", "-f", "NAME,TYPE", "connection", "show")
        return [f[0] for f in map(split_terse, out.splitlines()) if len(f) >= 2 and "wireless" in f[1]]

    @staticmethod
    def scan():
        """[(ssid, signal 0-100, secured, in_use)] strongest first, one row per network name."""
        if MOCK:
            rows = [("Home Network", 82, True), ("Cafe Guest", 64, False), ("Neighbour 5G", 41, True),
                    ("A Very Long Network Name That Keeps Going", 30, True), ("printer", 12, True)]
            return [(s, q, sec, s == Net._mock_active) for s, q, sec in rows]
        rc, out = nm("-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan", "yes", timeout=30)
        best = {}
        for f in map(split_terse, out.splitlines()):
            if len(f) < 4 or not f[1]:
                continue
            try: sig = int(f[2])
            except ValueError: sig = 0
            row = (f[1], sig, f[3] not in ("", "--"), f[0].strip() == "*")
            if f[1] not in best or row[3] or sig > best[f[1]][1]:
                if not (f[1] in best and best[f[1]][3]):
                    best[f[1]] = row
        return sorted(best.values(), key=lambda r: (not r[3], -r[1]))

    @staticmethod
    def connect(ssid, password=None, saved=False):
        """Returns (ok, message)."""
        if MOCK:
            time.sleep(0.2)
            if password == "wrong": return False, "could not connect. check the password."
            Net._mock_active = ssid
            if ssid not in Net._mock_saved: Net._mock_saved.append(ssid)
            return True, "connected"
        if saved and password is None:
            rc, out = nm("connection", "up", "id", ssid, timeout=60)
        else:
            nm("connection", "delete", "id", ssid)          # a half-made profile would block a retry
            args = ["device", "wifi", "connect", ssid] + (["password", password] if password else [])
            rc, out = nm(*args, timeout=60)
        if rc == 0:
            return True, "connected"
        if not saved:
            nm("connection", "delete", "id", ssid)
        low = out.lower()
        if "secrets" in low or "password" in low or "802-11-wireless-security" in low:
            return False, "could not connect. check the password."
        if "no network with ssid" in low:
            return False, "that network is out of range."
        return False, "could not connect."

    @staticmethod
    def forget(ssid):
        if MOCK:
            if ssid in Net._mock_saved: Net._mock_saved.remove(ssid)
            if Net._mock_active == ssid: Net._mock_active = None
            return
        nm("connection", "delete", "id", ssid)


# ------------------------------------------------------------------------------------------------- SDL
class Rect(Structure):
    _fields_ = [("x", c_int), ("y", c_int), ("w", c_int), ("h", c_int)]


class Color(Structure):
    _fields_ = [("r", c_uint8), ("g", c_uint8), ("b", c_uint8), ("a", c_uint8)]


def load_lib(env, names):
    for n in ([os.environ[env]] if os.environ.get(env) else []) + names:
        try:
            return ctypes.CDLL(n)
        except OSError:
            continue
    raise OSError("cannot load " + names[0])


class Screen:
    def __init__(self, pal):
        self.sdl = s = load_lib("DARKWIFI_SDL", ["libSDL2-2.0.so.0", "libSDL2.so"])
        self.ttf = t = load_lib("DARKWIFI_TTF", ["libSDL2_ttf-2.0.so.0", "libSDL2_ttf.so"])
        for fn in ("SDL_CreateWindow", "SDL_CreateRenderer", "SDL_CreateTextureFromSurface", "SDL_CreateTexture",
                   "SDL_GetError", "SDL_RWFromFile", "SDL_CreateRGBSurfaceWithFormat"):
            getattr(s, fn).restype = c_void_p
        s.SDL_GetError.restype = c_char_p
        t.TTF_OpenFont.restype = c_void_p
        t.TTF_RenderUTF8_Blended.restype = c_void_p
        t.TTF_OpenFont.argtypes = [c_char_p, c_int]
        t.TTF_RenderUTF8_Blended.argtypes = [c_void_p, c_char_p, Color]
        s.SDL_CreateWindow.argtypes = [c_char_p, c_int, c_int, c_int, c_int, c_uint32]
        s.SDL_CreateRenderer.argtypes = [c_void_p, c_int, c_uint32]
        s.SDL_CreateTextureFromSurface.argtypes = [c_void_p, c_void_p]
        s.SDL_CreateTexture.argtypes = [c_void_p, c_uint32, c_int, c_int, c_int]
        s.SDL_FreeSurface.argtypes = [c_void_p]
        s.SDL_DestroyTexture.argtypes = [c_void_p]
        s.SDL_QueryTexture.argtypes = [c_void_p, c_void_p, c_void_p, c_void_p, c_void_p]
        s.SDL_RenderCopy.argtypes = [c_void_p, c_void_p, c_void_p, c_void_p]
        s.SDL_RenderCopyEx.argtypes = [c_void_p, c_void_p, c_void_p, c_void_p, ctypes.c_double, c_void_p, c_int]
        s.SDL_RenderFillRect.argtypes = [c_void_p, c_void_p]
        s.SDL_SetRenderDrawColor.argtypes = [c_void_p, c_uint8, c_uint8, c_uint8, c_uint8]
        s.SDL_RenderClear.argtypes = [c_void_p]
        s.SDL_RenderPresent.argtypes = [c_void_p]
        s.SDL_SetRenderTarget.argtypes = [c_void_p, c_void_p]
        s.SDL_GetRendererOutputSize.argtypes = [c_void_p, c_void_p, c_void_p]
        s.SDL_PollEvent.argtypes = [c_void_p]
        s.SDL_RenderReadPixels.argtypes = [c_void_p, c_void_p, c_uint32, c_void_p, c_int]
        s.SDL_CreateRGBSurfaceWithFormat.argtypes = [c_uint32, c_int, c_int, c_int, c_uint32]
        s.SDL_RWFromFile.argtypes = [c_char_p, c_char_p]
        s.SDL_SaveBMP_RW.argtypes = [c_void_p, c_void_p, c_int]

        if s.SDL_Init(0x20) != 0:                      # SDL_INIT_VIDEO
            raise RuntimeError("SDL_Init: " + (s.SDL_GetError() or b"").decode())
        if t.TTF_Init() != 0:
            raise RuntimeError("TTF_Init failed")
        size = os.environ.get("DARKWIFI_SIZE")
        if size:
            w, h = map(int, size.split("x")); flags = 0
        else:
            w, h, flags = 640, 480, 0x1001               # FULLSCREEN_DESKTOP
            # GKD: a window of exactly the screen's size instead, which the compositor floats over the menu.
            # A full-screen one makes the menu's window change size as it comes and goes, and on closing
            # its last picture was seen stretched for a moment.
            box = (c_int * 4)()
            if os.environ.get("DARKWIFI_FLOAT") != "0" and s.SDL_GetDisplayBounds(0, box) == 0 and box[2] > 0 and box[3] > 0:
                w, h, flags = box[2], box[3], 0
        self.win = s.SDL_CreateWindow(b"wi-fi", 0x2FFF0000, 0x2FFF0000, w, h, flags)
        if not self.win:
            raise RuntimeError("SDL_CreateWindow: " + (s.SDL_GetError() or b"").decode())
        self.ren = s.SDL_CreateRenderer(self.win, -1, 0) or s.SDL_CreateRenderer(self.win, -1, 1)
        if not self.ren:
            raise RuntimeError("SDL_CreateRenderer: " + (s.SDL_GetError() or b"").decode())
        s.SDL_ShowCursor(0)
        cw, ch = c_int(), c_int()
        s.SDL_GetRendererOutputSize(self.ren, byref(cw), byref(ch))
        self.w, self.h = cw.value, ch.value
        self.target = None
        if ROTATE == 180:
            self.target = s.SDL_CreateTexture(self.ren, 0x16362004, 2, self.w, self.h)   # ARGB8888, TARGET
        self.pal = {k: tuple(int(v[i:i + 2], 16) for i in (0, 2, 4)) for k, v in zip(("bg", "fg", "mute", "sel", "line"), pal)}
        self.fonts, self.cache = {}, {}
        if not size and not flags:                       # the floating window: no frame, in the screen's corner
            try:
                import glob
                socks = glob.glob(os.environ.get("XDG_RUNTIME_DIR", "/run/0-runtime-dir") + "/sway-ipc.*.sock")
                ev = (ctypes.c_uint8 * 64)()
                for _ in range(8 if socks else 0):       # the compositor knows the window once a picture is shown
                    while s.SDL_PollEvent(ev):
                        pass
                    s.SDL_SetRenderDrawColor(self.ren, *self.pal["bg"], 255)
                    s.SDL_RenderClear(self.ren)
                    s.SDL_RenderPresent(self.ren)
                    time.sleep(0.03)
                    if subprocess.run(["swaymsg", "-s", socks[0],
                                       "[pid=%d] border none, move absolute position 0 0" % os.getpid()],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2).returncode == 0:
                        break
            except (OSError, subprocess.SubprocessError):
                pass
        try:        # stopped from outside (Menu or Home closes the options list): still leave by close()
            import signal
            signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
        except ValueError:
            pass
        if flags and not os.environ.get("DARKWIFI_NOWAIT"):   # GKD: wait for the window to be made full screen,
            ev = (ctypes.c_uint8 * 64)()                 # or the first screen is drawn small in a corner
            end = time.monotonic() + 1.5
            while (self.w, self.h) == (640, 480) and time.monotonic() < end:
                while s.SDL_PollEvent(ev):
                    pass
                s.SDL_SetRenderDrawColor(self.ren, *self.pal["bg"], 255)
                s.SDL_RenderClear(self.ren)
                s.SDL_RenderPresent(self.ren)
                time.sleep(0.03)
                s.SDL_GetRendererOutputSize(self.ren, byref(cw), byref(ch))
                if cw.value and ch.value:
                    self.w, self.h = cw.value, ch.value

    def font(self, face, frac):
        px = max(8, int(self.h * frac))
        key = (face, px)
        if key not in self.fonts:
            f = self.ttf.TTF_OpenFont(FONT_FILES[face].encode(), px)
            if not f:
                raise RuntimeError("cannot open font " + FONT_FILES[face])
            self.fonts[key] = f
        return self.fonts[key]

    def text(self, s, x, y, face="regular", frac=0.06, color="fg", anchor="l", max_w=None):
        """Draw s with its top-left (or centre / right, by anchor) at x, y. Returns the drawn width."""
        if not s:
            return 0
        key = (face, frac, s, color)
        if key not in self.cache:
            col = Color(*self.pal[color], 255)
            surf = self.ttf.TTF_RenderUTF8_Blended(self.font(face, frac), s.encode("utf-8"), col)
            if not surf:
                return 0
            tex = self.sdl.SDL_CreateTextureFromSurface(self.ren, surf)
            self.sdl.SDL_FreeSurface(surf)
            w, h = c_int(), c_int()
            self.sdl.SDL_QueryTexture(tex, None, None, byref(w), byref(h))
            if len(self.cache) > 400:
                for v in self.cache.values(): self.sdl.SDL_DestroyTexture(v[0])
                self.cache.clear()
            self.cache[key] = (tex, w.value, h.value)
        tex, w, h = self.cache[key]
        dw = min(w, max_w) if max_w else w
        if anchor == "c": x -= dw // 2
        elif anchor == "r": x -= dw
        src = Rect(0, 0, dw, h)                                  # clip, never squash
        self.sdl.SDL_RenderCopy(self.ren, tex, byref(src), byref(Rect(int(x), int(y), dw, h)))
        return dw

    def rect(self, x, y, w, h, color):
        self.sdl.SDL_SetRenderDrawColor(self.ren, *self.pal[color], 255)
        self.sdl.SDL_RenderFillRect(self.ren, byref(Rect(int(x), int(y), int(w), int(h))))

    def begin(self):
        cw, ch = c_int(), c_int()                        # GKD: the screen's real size arrives after the window opens
        self.sdl.SDL_GetRendererOutputSize(self.ren, byref(cw), byref(ch))
        if (cw.value, ch.value) != (self.w, self.h) and cw.value and ch.value:
            self.w, self.h = cw.value, ch.value
            for v in self.cache.values(): self.sdl.SDL_DestroyTexture(v[0])
            self.cache.clear()
        if self.target:
            self.sdl.SDL_SetRenderTarget(self.ren, self.target)
        self.sdl.SDL_SetRenderDrawColor(self.ren, *self.pal["bg"], 255)
        self.sdl.SDL_RenderClear(self.ren)

    def end(self):
        if self.target:
            self.sdl.SDL_SetRenderTarget(self.ren, None)
            self.sdl.SDL_RenderCopyEx(self.ren, self.target, None, None, 180.0, None, 0)
        self.sdl.SDL_RenderPresent(self.ren)

    def shot(self, path):
        surf = self.sdl.SDL_CreateRGBSurfaceWithFormat(0, self.w, self.h, 32, 0x16362004)
        pixels = ctypes.cast(surf + 32, ctypes.POINTER(c_void_p)).contents     # SDL_Surface.pixels (64-bit layout)
        pitch = ctypes.cast(surf + 24, ctypes.POINTER(c_int)).contents.value
        self.sdl.SDL_RenderReadPixels(self.ren, None, 0x16362004, pixels, pitch)
        self.sdl.SDL_SaveBMP_RW(surf, self.sdl.SDL_RWFromFile(path.encode(), b"wb"), 1)
        self.sdl.SDL_FreeSurface(surf)

    def close(self):
        # Closing takes the window out of full screen while it still shows, and its last picture is seen
        # stretched for a moment.  So the last picture is made a blank one, in the menu's own background.
        try:
            for _ in range(3):
                self.begin(); self.end()
                self.sdl.SDL_PumpEvents()
                time.sleep(0.03)
        except Exception:
            pass
        self.sdl.SDL_Quit()


FONT_FILES = {}


def find_fonts(theme):
    a = os.path.join(THEMES, theme, "assets")
    if not os.path.isdir(a):                       # every readOS theme has the same letters
        a = os.path.join(THEMES, "Paper", "assets")
    FONT_FILES.update(regular=os.path.join(a, "FolioLowercase-Regular.ttf"), bold=os.path.join(a, "FolioLowercase-Bold.ttf"),
                      italic=os.path.join(a, "FolioLowercase-Italic.ttf"),
                      keys=os.path.join(SHARE, "fonts", "Lora-SemiBold.ttf"))     # real capitals, for passwords
    for k, p in FONT_FILES.items():
        if not os.path.exists(p):
            raise RuntimeError(f"font missing: {p}")


# ----------------------------------------------------------------------------------------------- input
class Input:
    KEYS = {0x40000052: "up", 0x40000051: "down", 0x40000050: "left", 0x4000004F: "right", 13: "a", 27: "b",
            ord("x"): "x", ord("y"): "y", ord("s"): "start", 8: "y"}

    def __init__(self, screen):
        self.screen = screen
        self.script = [k for k in os.environ.get("DARKWIFI_SCRIPT", "").split(",") if k]
        self.scripted = bool(self.script)
        self.shots = 0
        self.devs = []
        self.rev = {v: k for k, v in BTN.items()}
        self.held, self.next_repeat = None, 0
        if not self.scripted:
            try:
                import evdev
                for path in evdev.list_devices():
                    d = evdev.InputDevice(path)
                    keys = d.capabilities().get(evdev.ecodes.EV_KEY, [])
                    if BTN["a"] in keys and BTN["up"] in keys:
                        self.devs.append(d)
            except Exception as ex:
                print("evdev unavailable:", ex, flush=True)

    def poll(self):
        """Next button name, or None. Never blocks for more than ~30 ms."""
        if self.scripted:
            if os.environ.get("DARKWIFI_SHOT"):
                self.screen.shot(f"{os.environ['DARKWIFI_SHOT']}-{self.shots:02d}.bmp"); self.shots += 1
            return self.script.pop(0) if self.script else "quit"
        ev = (ctypes.c_uint8 * 64)()
        while self.screen.sdl.SDL_PollEvent(ev):
            etype = int.from_bytes(bytes(ev[0:4]), "little")
            if etype == 0x100: return "quit"
            if etype == 0x300:
                sym = int.from_bytes(bytes(ev[20:24]), "little")
                if sym in self.KEYS: return self.KEYS[sym]
        import select
        if self.devs:
            r, _, _ = select.select(self.devs, [], [], 0.03)
            for d in r:
                try:
                    for e in d.read():
                        if e.type == 1 and e.code in self.rev:
                            name = self.rev[e.code]
                            if e.value == 1:
                                if name in ("up", "down", "left", "right"):
                                    self.held, self.next_repeat = name, time.monotonic() + 0.35
                                return name
                            if e.value == 0 and name == self.held:
                                self.held = None
                except Exception:
                    pass
            if self.held and time.monotonic() >= self.next_repeat:      # hold the D-pad to keep moving
                self.next_repeat = time.monotonic() + 0.09
                return self.held
        else:
            time.sleep(0.03)
        return None


# ------------------------------------------------------------------------------------------------- UI
class App:
    def __init__(self):
        load_conf()
        theme = theme_name()
        find_fonts(theme)
        self.s = Screen(PALETTES[theme])
        self.inp = Input(self.s)
        self.on, self.nets, self.saved, self.sel, self.top = False, [], [], 0, 0
        self.note = ""

    # -- shared pieces
    def header(self, sub):
        s = self.s
        s.text("wi-fi", s.w * 0.08, s.h * 0.07, "italic", 0.048, "mute")
        s.text(sub, s.w * 0.92, s.h * 0.07, "italic", 0.048, "mute", "r", int(s.w * 0.62))

    def hints(self, items):
        s = self.s
        x = s.w * 0.08
        for key, label in items:
            x += s.text(key, x, s.h * 0.925, "bold", 0.034, "fg") + s.w * 0.012
            x += s.text(label, x, s.h * 0.925, "italic", 0.034, "mute") + s.w * 0.04

    def message(self, line1, line2=""):
        s = self.s
        s.begin()
        s.text(line1, s.w * 0.08, s.h * 0.42, "bold", 0.066, "fg", max_w=int(s.w * 0.84))
        s.text(line2, s.w * 0.08, s.h * 0.53, "italic", 0.048, "mute", max_w=int(s.w * 0.84))
        s.end()

    def wait_any(self, line1, line2=""):
        while True:
            self.message(line1, line2)
            k = self.inp.poll()
            if k in ("a", "b", "start", "quit"):
                return k

    def bars(self, x, y, h, signal, color):
        s = self.s
        bw = max(2, int(s.h * 0.008))
        for i in range(4):
            bh = int(h * (i + 1) / 4)
            s.rect(x + i * (bw * 2), y + h - bh, bw, bh, color if signal >= (12, 35, 55, 75)[i] else "line")

    # -- data
    def refresh(self, scan=True):
        self.message("looking for networks")
        self.on = Net.is_on()
        self.saved = Net.saved() if self.on else []
        self.nets = Net.scan() if (self.on and scan) else []
        self.sel = min(self.sel, len(self.rows()) - 1)

    def rows(self):
        rows = [("toggle", None)]
        rows += [("net", n) for n in self.nets]
        return rows

    # -- main list
    def draw_list(self):
        s = self.s
        s.begin()
        active = next((n[0] for n in self.nets if n[3]), None)
        self.header(("connected to " + active) if active else ("not connected" if self.on else "wi-fi is off"))
        rows = self.rows()
        row_h, y0, visible = s.h * 0.118, s.h * 0.17, 6
        if self.sel < self.top: self.top = self.sel
        if self.sel >= self.top + visible: self.top = self.sel - visible + 1
        for i in range(self.top, min(len(rows), self.top + visible)):
            kind, n = rows[i]
            y = y0 + (i - self.top) * row_h
            col = "fg" if i == self.sel else "mute"
            if kind == "toggle":
                s.text("turn wi-fi off" if self.on else "turn wi-fi on", s.w * 0.08, y, "bold", 0.066, col)
            else:
                ssid, sig, secured, in_use = n
                tag = "connected" if in_use else ("saved" if ssid in self.saved else ("" if secured else "open"))
                tw = s.text(tag, s.w * 0.82, y + s.h * 0.022, "italic", 0.04, "mute", "r") if tag else 0
                s.text(ssid, s.w * 0.08, y, "keys" if i == self.sel else "keys", 0.062, col,
                       max_w=int(s.w * 0.72 - tw))
                self.bars(s.w * 0.855, y + s.h * 0.02, s.h * 0.05, sig, col)
        if self.on and not self.nets:
            s.text("no networks found", s.w * 0.08, y0 + row_h, "italic", 0.048, "mute")
        kind, n = rows[self.sel]
        hints = [("a", "select"), ("b", "back")]
        if kind == "net" and n[0] in self.saved: hints.append(("x", "forget"))
        if self.on: hints.append(("y", "rescan"))
        self.hints(hints)
        s.end()

    def run(self):
        self.refresh()
        while True:
            self.draw_list()
            k = self.inp.poll()
            rows = self.rows()
            if k is None: continue
            if k in ("b", "quit"): return
            if k == "up": self.sel = (self.sel - 1) % len(rows)
            elif k == "down": self.sel = (self.sel + 1) % len(rows)
            elif k == "y" and self.on: self.refresh()
            elif k == "x" and rows[self.sel][0] == "net" and rows[self.sel][1][0] in self.saved:
                ssid = rows[self.sel][1][0]
                if self.wait_any("forget this network?", ssid + "  ·  a yes   b no") == "a":
                    self.message("forgetting"); Net.forget(ssid); self.refresh()
            elif k == "a":
                kind, n = rows[self.sel]
                if kind == "toggle":
                    self.message("turning wi-fi " + ("off" if self.on else "on"))
                    Net.set_on(not self.on); self.sel = 0; self.refresh()
                else:
                    self.join(n)
                    if getattr(self, "done", False): return

    def join(self, n):
        ssid, sig, secured, in_use = n
        if in_use:
            self.wait_any("already connected", ssid); return
        if ssid in self.saved:
            self.message("connecting", ssid)
            ok, msg = Net.connect(ssid, saved=True)
            if ok:
                self.message("connected", ssid); time.sleep(1.5); self.done = True; return
            if not secured:
                self.wait_any(msg, ssid); return
        pw = None
        while True:
            if secured:
                pw = self.keyboard(ssid, pw or "")
                if pw is None: return
            self.message("connecting", ssid)
            ok, msg = Net.connect(ssid, pw if secured else None)
            if ok:
                self.message("connected", ssid); time.sleep(1.5); self.done = True; return
            if self.wait_any(msg, "a try again   b cancel") != "a" or not secured:
                self.refresh(scan=False) if False else None
                return

    # -- on-screen keyboard
    PAGES = {
        "abc": ["1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm"],
        "ABC": ["1234567890", "QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"],
        "#+=": ["!@#$%^&*()", "-_=+[]{};:", "'\",.<>/?\\|", "`~"],
    }
    ACTIONS = ["shift", "symbols", "space", "delete", "connect"]

    def keyboard(self, ssid, text):
        s = self.s
        page, r, c, show = "abc", 1, 0, True
        while True:
            rows = [list(x) for x in self.PAGES[page]] + [self.ACTIONS]
            r = min(r, len(rows) - 1); c = min(c, len(rows[r]) - 1)
            s.begin()
            self.header(ssid)
            s.text("password", s.w * 0.08, s.h * 0.16, "italic", 0.04, "mute")
            fy = s.h * 0.215
            shown = text if show else "•" * len(text)
            tw = s.text(shown[-26:], s.w * 0.08, fy, "keys", 0.07, "fg", max_w=int(s.w * 0.84))
            s.rect(s.w * 0.08 + tw + s.w * 0.006, fy + s.h * 0.012, max(2, s.w * 0.004), s.h * 0.07, "fg")   # caret
            s.rect(s.w * 0.08, fy + s.h * 0.1, s.w * 0.84, max(1, s.h * 0.003), "line")
            ky, kh, cell = s.h * 0.36, s.h * 0.105, s.w * 0.084
            for ri, row in enumerate(rows[:-1]):
                for ci, ch in enumerate(row):
                    x, y = s.w * 0.08 + ci * cell, ky + ri * kh
                    if (ri, ci) == (r, c):
                        s.rect(x, y, cell * 0.92, kh * 0.9, "sel")
                    s.text(ch, x + cell * 0.46, y + kh * 0.06, "keys", 0.066, "fg" if (ri, ci) == (r, c) else "mute", "c")
            ay, ax = ky + 4 * kh + s.h * 0.012, s.w * 0.08
            labels = {"shift": "ABC" if page != "ABC" else "abc", "symbols": "#+=" if page != "#+=" else "abc",
                      "space": "space", "delete": "delete", "connect": "connect"}
            for ci, act in enumerate(self.ACTIONS):
                selected = (r, c) == (len(rows) - 1, ci)
                face = "keys" if act in ("shift", "symbols") else "bold"
                wtxt = s.text(labels[act], ax, ay, face, 0.05, "fg" if selected else "mute")
                if selected:
                    s.rect(ax, ay + s.h * 0.068, wtxt, max(2, s.h * 0.005), "fg")
                ax += wtxt + s.w * 0.05
            self.hints([("a", "type"), ("y", "delete"), ("start", "connect"), ("b", "cancel")])
            s.end()

            k = self.inp.poll()
            if k is None: continue
            if k in ("b", "quit"): return None
            if k == "up": r = (r - 1) % len(rows)
            elif k == "down": r = (r + 1) % len(rows)
            elif k == "left": c = (c - 1) % len(rows[r])
            elif k == "right": c = (c + 1) % len(rows[r])
            elif k == "y": text = text[:-1]
            elif k == "x": show = not show
            elif k == "start":
                if text: return text
            elif k == "a":
                key = rows[r][c]
                if r < len(rows) - 1: text += key
                elif key == "shift": page = "abc" if page == "ABC" else "ABC"
                elif key == "symbols": page = "abc" if page == "#+=" else "#+="
                elif key == "space": text += " "
                elif key == "delete": text = text[:-1]
                elif key == "connect" and text: return text


if __name__ == "__main__":
    app = None
    try:
        app = App()
        app.run()
        code = 0
    except Exception:
        import traceback
        traceback.print_exc()
        code = 3
    finally:
        if app:
            try: app.s.close()
            except Exception: pass
    sys.exit(code)
