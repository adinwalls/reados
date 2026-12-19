#!/usr/bin/env python3
"""readOS: dims the picture itself, for brightness steps below the backlight's floor.

This handheld's backlight cannot go under about 16% (see FLOOR in reados-power.py).  Below that, readOS
asks the compositor (sway) to darken every colour instead, through its "gamma control" interface: the
same thing night-light programs use.  The darkening lasts only while a program holds that interface, so
this one stays running (reados-dim.service).  It reads the wanted level from LEVEL_FILE (per cent of
full, 100 = untouched) at start and again on SIGUSR1, which reados-power.py sends; SIGTERM ends it and the
picture returns to normal.

Spoken straight over the Wayland socket: the firmware has no Wayland library for Python.

  reados-dim.py            run and follow LEVEL_FILE
  reados-dim.py --probe    say whether the screen driver can do this, change nothing
"""
import array, os, signal, socket, struct, sys, time

LEVEL_FILE = "/storage/.config/reados/dim.level"      # kept, so the handheld starts as dim as it was left
PID_FILE = "/tmp/reados-dim.pid"
RUNTIME = os.environ.get("XDG_RUNTIME_DIR", "/run/0-runtime-dir")
DISPLAY = os.environ.get("WAYLAND_DISPLAY", "wayland-1")


class Wayland:
    def __init__(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect(os.path.join(RUNTIME, DISPLAY))
        self.next_id = 2                     # 1 is the display itself
        self.buf = b""

    def new_id(self):
        self.next_id += 1
        return self.next_id - 1

    def send(self, obj, opcode, payload=b"", fds=()):
        msg = struct.pack("<IHH", obj, opcode, 8 + len(payload)) + payload
        anc = [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", fds))] if fds else []
        self.sock.sendmsg([msg], anc)

    def events(self, timeout):
        """Yield (object, opcode, payload) until nothing arrives for `timeout` seconds."""
        self.sock.settimeout(timeout)
        while True:
            while len(self.buf) >= 8:
                obj, opcode, size = struct.unpack_from("<IHH", self.buf)
                if len(self.buf) < size:
                    break
                payload, self.buf = self.buf[8:size], self.buf[size:]
                yield obj, opcode, payload
            try:
                data = self.sock.recv(65536)
            except socket.timeout:
                return
            if not data:
                raise ConnectionError("the compositor closed the connection")
            self.buf += data

    def roundtrip(self, handler):
        """Ask the compositor to answer everything sent so far; pass each event to handler."""
        cb = self.new_id()
        self.send(1, 0, struct.pack("<I", cb))                       # wl_display.sync
        for obj, opcode, payload in self.events(5):
            if obj == 1 and opcode == 0:                             # wl_display.error
                raise RuntimeError("compositor error: " + payload[12:].split(b"\0")[0].decode("utf-8", "replace"))
            if obj == cb:
                return
            handler(obj, opcode, payload)
        raise TimeoutError("no answer from the compositor")


def string(s):
    b = s.encode() + b"\0"
    return struct.pack("<I", len(b)) + b + b"\0" * (-len(b) % 4)


class Dimmer:
    """Holds gamma control of every screen.  size is the ramp length, 0 if the driver has none."""
    def __init__(self):
        self.w = w = Wayland()
        registry = w.new_id()
        w.send(1, 1, struct.pack("<I", registry))                    # wl_display.get_registry
        found = {}

        def on_global(obj, opcode, payload):
            if obj == registry and opcode == 0:
                name, n = struct.unpack_from("<II", payload)
                iface = payload[8:8 + n - 1].decode()
                version = struct.unpack_from("<I", payload, 8 + n + (-n % 4))[0]
                found.setdefault(iface, []).append((name, version))
        w.roundtrip(on_global)
        if "zwlr_gamma_control_manager_v1" not in found or "wl_output" not in found:
            raise RuntimeError("the compositor has no gamma control")
        name, _ = found["zwlr_gamma_control_manager_v1"][0]
        manager = w.new_id()
        w.send(registry, 0, struct.pack("<I", name) + string("zwlr_gamma_control_manager_v1") + struct.pack("<II", 1, manager))
        self.controls = {}                                           # control object -> ramp size
        for name, version in found["wl_output"]:
            out = w.new_id()
            w.send(registry, 0, struct.pack("<I", name) + string("wl_output") + struct.pack("<II", min(version, 2), out))
            ctl = w.new_id()
            w.send(manager, 0, struct.pack("<II", ctl, out))         # get_gamma_control
            self.controls[ctl] = 0
        self.failed = set()
        w.roundtrip(self.on_event)
        self.size = max(self.controls.values(), default=0)

    def on_event(self, obj, opcode, payload):
        if obj in self.controls:
            if opcode == 0:
                self.controls[obj] = struct.unpack("<I", payload)[0]         # gamma_size
            elif opcode == 1:
                self.failed.add(obj)                                         # failed: someone else has it, or unsupported

    def set(self, percent):
        """Scale every colour to `percent` of itself.  True if every screen took it."""
        for ctl, size in self.controls.items():
            if not size or ctl in self.failed:
                continue
            ramp = array.array("H", [min(65535, int(i * 65535 / max(1, size - 1) * percent / 100)) for i in range(size)])
            fd = os.memfd_create("reados-dim")
            os.write(fd, ramp.tobytes() * 3)                                 # red, green, blue
            os.lseek(fd, 0, os.SEEK_SET)
            self.w.send(ctl, 0, fds=[fd])                                    # set_gamma
            os.close(fd)
        self.w.roundtrip(self.on_event)
        return bool(self.controls) and not self.failed and self.size > 0


def wanted():
    try:
        return max(10, min(100, int(open(LEVEL_FILE).read().strip())))
    except (OSError, ValueError):
        return 100


def main():
    if "--probe" in sys.argv:
        d = Dimmer()
        print("screens: %d   ramp size: %d   refused: %d" % (len(d.controls), d.size, len(d.failed)))
        return 0 if d.size and not d.failed else 1
    d = Dimmer()
    if not d.size or d.failed:
        print("this screen cannot be dimmed this way")
        return 1
    with open(PID_FILE, "w") as f:
        f.write(str(os.getpid()))
    changed = [True]
    signal.signal(signal.SIGUSR1, lambda *a: changed.__setitem__(0, True))
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    try:
        while True:
            if changed[0]:
                changed[0] = False
                if not d.set(wanted()):
                    return 1
            for ev in d.w.events(0.2):                               # keeps the connection read, and notices a refusal
                d.on_event(*ev)
            if d.failed:
                return 1
    finally:
        try: os.unlink(PID_FILE)
        except OSError: pass


if __name__ == "__main__":
    sys.exit(main())
