"""A very small stand-in for the python-evdev package, which this firmware does not have.
Only what readOS's shared button code (darkwifi.Input) uses: list the input devices, ask which keys
one has, and read its key events."""
import fcntl, glob, os, struct

_EVENT = struct.Struct("llHHi")


class ecodes:
    EV_KEY = 1


class _Event:
    __slots__ = ("type", "code", "value")

    def __init__(self, etype, code, value):
        self.type, self.code, self.value = etype, code, value


def list_devices():
    return sorted(glob.glob("/dev/input/event*"))


class InputDevice:
    def __init__(self, path):
        self.path = path
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)

    def fileno(self):
        return self.fd

    def capabilities(self):
        buf = bytearray(96)                                             # room for key codes 0..767
        fcntl.ioctl(self.fd, 0x80000000 | (len(buf) << 16) | (0x45 << 8) | (0x20 + ecodes.EV_KEY), buf)     # EVIOCGBIT(EV_KEY)
        return {ecodes.EV_KEY: [i for i in range(len(buf) * 8) if buf[i // 8] >> (i % 8) & 1]}

    def read(self):
        data = os.read(self.fd, _EVENT.size * 64)
        return [_Event(*_EVENT.unpack_from(data, off)[2:]) for off in range(0, len(data) - _EVENT.size + 1, _EVENT.size)]
