#!/usr/bin/env python3
"""readOS indie games: the owner's own itch.io games for Game Boy, Game Boy Color and Game Boy Advance.

What it does
  1. Links the handheld to an itch.io account. Nothing is typed on the handheld: it shows a QR code, the
     phone opens a small page served by the handheld itself, and the owner pastes an itch.io API key there.
  2. Reads the account's library through itch.io's own API: games bought or claimed (paid and free), and
     games put in a collection. A game is listed when one of its files is a .gb, .gbc or .gba file, or a
     zip that holds one.
  3. A downloads the chosen game into the matching game folder, where the main list finds it.

Only the owner's own account is read, with a key they made and can take back on itch.io at any time.
The key stays on the handheld (GAMES_STATE/key, readable by its user only). No games are shipped.

The same file runs on the A10 mini and the GKD350H; the launcher sets what differs:
  GAMES_ROMS    the folder holding gb/, gbc/ and gba/        (default /roms)
  GAMES_STATE   where the key and the library list are kept  (default ~/.config/reados-games)
  GAMES_DONE    a command to run on leaving, if games arrived (for example: reload the lists)
Screen, buttons and fonts are darkwifi's, so its DARKWIFI_* settings and test hooks apply.
Test hooks (PC): GAMES_API=http://127.0.0.1:PORT (a stand-in for api.itch.io), GAMES_PORT, GAMES_TOKEN,
DARKWIFI_SCRIPT may hold "wait" (half a second) between button names.
"""
import os, sys, json, re, time, threading, queue, socket, struct, shutil, zipfile, secrets, html, subprocess
import urllib.request, urllib.parse, urllib.error, http.server, ssl
from ctypes import c_int, c_void_p, byref

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import darkwifi as ui

API = os.environ.get("GAMES_API", "https://api.itch.io").rstrip("/")
ROMS = os.environ.get("GAMES_ROMS", "/roms")
STATE = os.environ.get("GAMES_STATE", os.path.expanduser("~/.config/reados-games"))
DONE = os.environ.get("GAMES_DONE", "")
KEY_FILE = os.path.join(STATE, "key")
PENDING_KEY = os.path.join(STATE, "pending-key")   # a key from itchio-key.txt on the BOOT drive (Indie Games.sh moves it here)
LIB_FILE = os.path.join(STATE, "library.json")
LOG = os.path.join(STATE, "games.log")
KEYS_PAGE = "https://itch.io/user/settings/api-keys"
SYSTEMS = {".gb": ("gb", "game boy"), ".gbc": ("gbc", "game boy color"), ".gba": ("gba", "game boy advance")}
ZIP_LIMIT = 400 * 1024 * 1024          # larger zips are not looked into
SKIP_KINDS = ("soundtrack", "book", "comic", "assets", "physical_game")
AGENT = "readOS-games/1"


def log(msg):
    try:
        os.makedirs(STATE, exist_ok=True)
        if os.path.exists(LOG) and os.path.getsize(LOG) > 200000:
            os.replace(LOG, LOG + ".old")
        with open(LOG, "a") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


# ------------------------------------------------------------------------------------------- QR code
# A small QR code maker: byte mode, error correction level M, versions 1 to 9 (up to 180 characters).
_QR_M = {1: (10, [(1, 16)]), 2: (16, [(1, 28)]), 3: (26, [(1, 44)]), 4: (18, [(2, 32)]), 5: (24, [(2, 43)]),
         6: (16, [(4, 27)]), 7: (18, [(4, 31)]), 8: (22, [(2, 38), (2, 39)]), 9: (22, [(3, 36), (2, 37)])}
_QR_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42],
             9: [6, 26, 46]}
_EXP, _LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i], _LOG[_x] = _x, _i
    _x <<= 1
    if _x & 0x100: _x ^= 0x11D
for _i in range(255, 512): _EXP[_i] = _EXP[_i - 255]


def _rs(data, n):
    """n Reed-Solomon error correction bytes for data."""
    gen = [1]
    for i in range(n):
        nxt = [0] * (len(gen) + 1)
        for j, g in enumerate(gen):
            nxt[j] ^= g
            if g: nxt[j + 1] ^= _EXP[_LOG[g] + i]
        gen = nxt
    rem = [0] * n
    for b in data:
        f = b ^ rem[0]
        rem = rem[1:] + [0]
        if f:
            for j in range(n):
                if gen[j + 1]: rem[j] ^= _EXP[_LOG[gen[j + 1]] + _LOG[f]]
    return rem


def _bch(value, bits, poly):
    v = value << bits
    top = poly.bit_length()
    while v.bit_length() >= top:
        v ^= poly << (v.bit_length() - top)
    return (value << bits) | v


def qr(text):
    """The QR code for text as a list of rows of 0/1 (1 = dark), without the quiet border."""
    raw = text.encode("utf-8")
    for ver in range(1, 10):
        ec, groups = _QR_M[ver]
        cap = sum(n * k for n, k in groups)
        if len(raw) + 2 <= cap: break
    else:
        raise ValueError("too long for a QR code")
    bits = [0, 1, 0, 0] + [(len(raw) >> i) & 1 for i in range(7, -1, -1)]
    for b in raw: bits += [(b >> i) & 1 for i in range(7, -1, -1)]
    bits += [0] * min(4, cap * 8 - len(bits))
    bits += [0] * (-len(bits) % 8)
    data = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = (0xEC, 0x11)
    data += [pad[i % 2] for i in range(cap - len(data))]
    blocks, pos = [], 0
    for n, k in groups:
        for _ in range(n):
            blocks.append(data[pos:pos + k]); pos += k
    eccs = [_rs(b, ec) for b in blocks]
    stream = []
    for i in range(max(len(b) for b in blocks)):
        stream += [b[i] for b in blocks if i < len(b)]
    for i in range(ec):
        stream += [e[i] for e in eccs]
    size = 17 + 4 * ver
    m = [[0] * size for _ in range(size)]
    fixed = [[False] * size for _ in range(size)]

    def put(r, c, v):
        if 0 <= r < size and 0 <= c < size:
            m[r][c], fixed[r][c] = v, True

    for r0, c0 in ((0, 0), (0, size - 7), (size - 7, 0)):              # the three corner squares
        for r in range(-1, 8):
            for c in range(-1, 8):
                inside = 0 <= r <= 6 and 0 <= c <= 6
                dark = inside and (r in (0, 6) or c in (0, 6) or (2 <= r <= 4 and 2 <= c <= 4))
                put(r0 + r, c0 + c, 1 if dark else 0)
    al = _QR_ALIGN[ver]
    for r0 in al:
        for c0 in al:
            if fixed[r0][c0]: continue
            for r in range(-2, 3):
                for c in range(-2, 3):
                    put(r0 + r, c0 + c, 1 if max(abs(r), abs(c)) != 1 else 0)
    for i in range(8, size - 8):                                         # timing lines
        if not fixed[6][i]: put(6, i, 1 - i % 2)
        if not fixed[i][6]: put(i, 6, 1 - i % 2)
    put(size - 8, 8, 1)                                                  # the lone dark square
    for i in range(9):                                                   # room for the format bits
        for r, c in ((8, i), (i, 8)):
            if not fixed[r][c]: put(r, c, 0)
    for i in range(8):
        for r, c in ((8, size - 1 - i), (size - 1 - i, 8)):
            if not fixed[r][c]: put(r, c, 0)
    if ver >= 7:
        info = _bch(ver, 12, 0x1F25)
        for i in range(18):
            b = (info >> i) & 1
            put(i // 3, size - 11 + i % 3, b)
            put(size - 11 + i % 3, i // 3, b)
    sbits = []
    for b in stream: sbits += [(b >> i) & 1 for i in range(7, -1, -1)]
    cells, col, up = [], size - 1, True
    while col > 0:                                                       # the zig-zag path, right to left
        if col == 6: col -= 1
        for r in (range(size - 1, -1, -1) if up else range(size)):
            for c in (col, col - 1):
                if not fixed[r][c]: cells.append((r, c))
        col -= 2; up = not up
    sbits += [0] * (len(cells) - len(sbits))
    masks = [lambda r, c: (r + c) % 2 == 0, lambda r, c: r % 2 == 0, lambda r, c: c % 3 == 0,
             lambda r, c: (r + c) % 3 == 0, lambda r, c: (r // 2 + c // 3) % 2 == 0,
             lambda r, c: (r * c) % 2 + (r * c) % 3 == 0, lambda r, c: ((r * c) % 2 + (r * c) % 3) % 2 == 0,
             lambda r, c: ((r + c) % 2 + (r * c) % 3) % 2 == 0]

    def build(k):
        g = [row[:] for row in m]
        for (r, c), b in zip(cells, sbits):
            g[r][c] = b ^ (1 if masks[k](r, c) else 0)
        fmt = _bch(k, 10, 0x537) ^ 0x5412                                # level M is 00, then the mask number
        f = [(fmt >> i) & 1 for i in range(14, -1, -1)]                  # most significant bit first
        a = [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8), (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]
        b2 = [(size - 1 - i, 8) for i in range(7)] + [(8, size - 8 + i) for i in range(8)]
        for i in range(15):
            g[a[i][0]][a[i][1]] = f[i]
            g[b2[i][0]][b2[i][1]] = f[i]
        return g

    def penalty(g):
        p = 0
        lines = g + [list(col) for col in zip(*g)]
        for line in lines:
            run = 1
            for i in range(1, size):
                if line[i] == line[i - 1]:
                    run += 1
                else:
                    if run >= 5: p += run - 2
                    run = 1
            if run >= 5: p += run - 2
            s = "".join(map(str, line))
            p += 40 * (s.count("10111010000") + s.count("00001011101"))
        for r in range(size - 1):
            for c in range(size - 1):
                if g[r][c] == g[r][c + 1] == g[r + 1][c] == g[r + 1][c + 1]: p += 3
        dark = sum(map(sum, g)) * 100 // (size * size)
        return p + 10 * (abs(dark - 50) // 5)

    return min((build(k) for k in range(8)), key=penalty)


# --------------------------------------------------------------------------------------------- itch.io
class ApiError(Exception):
    def __init__(self, status, msg):
        Exception.__init__(self, "%s %s" % (status, msg))
        self.status = status
        self.denied = status in (401, 403) or "key" in msg.lower() and "invalid" in msg.lower()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class Api:
    def __init__(self, key):
        self.key = key

    def _req(self, path, params):
        url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
        return urllib.request.Request(url, headers={"Authorization": "Bearer " + self.key, "User-Agent": AGENT})

    def get(self, path, **params):
        try:
            with urllib.request.urlopen(self._req(path, params), timeout=25) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as ex:
            try:
                msg = "; ".join(json.loads(ex.read().decode("utf-8", "replace")).get("errors") or [])
            except Exception:
                msg = ""
            raise ApiError(ex.code, msg)
        if isinstance(data, dict) and data.get("errors"):
            raise ApiError(200, "; ".join(map(str, data["errors"])))
        return data

    def file_url(self, upload, key_id):
        """Where the file itself is: itch.io answers with a short-lived address on its file store.
        That address is then fetched WITHOUT the key, which must never be sent to another host."""
        req = self._req("/uploads/%d/download" % upload, {"download_key_id": key_id} if key_id else {})
        try:
            with urllib.request.build_opener(_NoRedirect).open(req, timeout=25) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            if data.get("url"): return data["url"]
            raise ApiError(200, "; ".join(map(str, data.get("errors") or ["no file address"])))
        except urllib.error.HTTPError as ex:
            if ex.code in (301, 302, 303, 307, 308) and ex.headers.get("Location"):
                return urllib.parse.urljoin(API, ex.headers["Location"])
            raise ApiError(ex.code, "")


def fetch(url, first=None, last=None, timeout=30):
    """Open a file address (no key). With first/last, only that part of the file is asked for."""
    h = {"User-Agent": AGENT}
    if first is not None: h["Range"] = "bytes=%d-%d" % (first, last)
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout)


def zip_names(url, size):
    """[(name inside the zip, its size)] read from the zip's list of contents at its end: the zip is not downloaded."""
    tail_len = min(size, 66000)
    with fetch(url, size - tail_len, size - 1) as r:
        if r.status != 206: return []
        tail = r.read()
    i = tail.rfind(b"PK\x05\x06")
    if i < 0 or i + 22 > len(tail): return []
    cd_size, cd_off = struct.unpack("<II", tail[i + 12:i + 20])
    if cd_off == 0xFFFFFFFF or cd_size > 4 * 1024 * 1024: return []
    start = size - tail_len
    if cd_off >= start:
        cd = tail[cd_off - start:cd_off - start + cd_size]
    else:
        with fetch(url, cd_off, cd_off + cd_size - 1) as r:
            cd = r.read()
    out, p = [], 0
    while p + 46 <= len(cd) and cd[p:p + 4] == b"PK\x01\x02":
        flags, = struct.unpack("<H", cd[p + 8:p + 10])
        usize, = struct.unpack("<I", cd[p + 24:p + 28])
        n, e, c = struct.unpack("<HHH", cd[p + 28:p + 34])
        name = cd[p + 46:p + 46 + n].decode("utf-8" if flags & 0x800 else "cp437", "replace")
        out.append((name, usize))
        p += 46 + n + e + c
    return out


def rom_kind(name):
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    ext = os.path.splitext(base)[1].lower()
    if base.startswith("._") or "__MACOSX" in name or ext not in SYSTEMS:
        return None
    return SYSTEMS[ext][0]


def for_computers(up):
    """True for a file itch.io marks as a Windows, Mac, Linux or Android program: not looked into."""
    if any(up.get(k) for k in ("p_windows", "p_linux", "p_osx", "p_android")): return True
    traits = up.get("traits")
    if isinstance(traits, (list, dict)) and any(t in traits for t in ("p_windows", "p_linux", "p_osx", "p_android")): return True
    plats = up.get("platforms")
    return bool(isinstance(plats, dict) and any(plats.values()))


def find_roms(api, gid, key_id):
    """The Game Boy files one game offers: [{upload, member, name, size, sys, zsize}]."""
    ups = api.get("/games/%d/uploads" % gid, **({"download_key_id": key_id} if key_id else {})).get("uploads") or []
    if isinstance(ups, dict): ups = list(ups.values())
    out = []
    for u in ups:
        name, size = u.get("filename") or "", int(u.get("size") or 0)
        if u.get("storage") == "external" or not name or size <= 0: continue
        kind = rom_kind(name)
        if kind:
            out.append({"upload": u["id"], "member": "", "name": name, "size": size, "sys": kind, "zsize": 0})
        elif name.lower().endswith(".zip") and size <= ZIP_LIMIT and not for_computers(u):
            try:
                inside = zip_names(api.file_url(u["id"], key_id), size)
            except Exception as ex:
                log("zip not read: game %d %s: %r" % (gid, name, ex)); continue
            for member, usize in inside:
                kind = rom_kind(member)
                if kind and usize > 0:
                    out.append({"upload": u["id"], "member": member, "name": member.replace("\\", "/").rsplit("/", 1)[-1],
                                "size": usize, "sys": kind, "zsize": size})
    return out


class Library:
    """The list of games, kept on the card between visits so a second visit is quick."""

    def __init__(self):
        self.lock = threading.Lock()
        self.games, self.installed, self.user = {}, {}, ""
        try:
            d = json.load(open(LIB_FILE))
            self.games, self.installed, self.user = d.get("games", {}), d.get("installed", {}), d.get("user", "")
        except Exception:
            pass
        self.total = self.done = 0
        self.busy, self.error, self.denied = False, "", False
        self.stop = False

    def save(self):
        with self.lock:
            d = {"games": self.games, "installed": self.installed, "user": self.user}
        try:
            os.makedirs(STATE, exist_ok=True)
            with open(LIB_FILE + ".new", "w") as f:
                json.dump(d, f)
            os.replace(LIB_FILE + ".new", LIB_FILE)
        except OSError as ex:
            log("library not saved: %r" % ex)

    def rows(self):
        """Games with something to play, by name."""
        with self.lock:
            r = [dict(g, id=gid) for gid, g in self.games.items() if g.get("roms") and g.get("mine")]
        return sorted(r, key=lambda g: g["title"].lower())

    def here(self, rom):
        p = self.installed.get("%s:%s" % (rom["upload"], rom["member"]))
        return p if p and os.path.exists(p) else None

    def scan(self, api, fresh=False):
        """In the background: read the account's library, then look at each game not seen before."""
        self.busy, self.error, self.denied, self.stop = True, "", False, False
        self.total = self.done = 0
        threading.Thread(target=self._scan, args=(api, fresh), daemon=True).start()

    def _scan(self, api, fresh):
        try:
            mine = {}                                       # game id -> (game, download key id or 0)
            page = 1
            while not self.stop:
                keys = api.get("/profile/owned-keys", page=page).get("owned_keys") or []
                if isinstance(keys, dict): keys = list(keys.values())
                for k in keys:
                    g = k.get("game") or {}
                    if g.get("id"): mine[g["id"]] = (g, k.get("id") or 0)
                if not keys: break
                page += 1
            cols = api.get("/profile/collections").get("collections") or []
            if isinstance(cols, dict): cols = list(cols.values())
            for c in cols:
                page = 1
                while not self.stop:
                    cg = api.get("/collections/%d/collection-games" % c["id"], page=page).get("collection_games") or []
                    if isinstance(cg, dict): cg = list(cg.values())
                    for x in cg:
                        g = x.get("game") or {}
                        if g.get("id") and g["id"] not in mine: mine[g["id"]] = (g, 0)
                    if not cg: break
                    page += 1
            todo = queue.Queue()
            with self.lock:
                for gid in self.games: self.games[gid]["mine"] = False
                for gid, (g, key_id) in mine.items():
                    old = self.games.get(str(gid))
                    if g.get("classification") in SKIP_KINDS: continue
                    if old and not fresh and old.get("key") == key_id:
                        old["mine"] = True; old["title"] = g.get("title") or old["title"]
                    else:
                        todo.put((gid, g.get("title") or "untitled", key_id))
                self.total = todo.qsize()

            def worker():
                while not self.stop:
                    try:
                        gid, title, key_id = todo.get_nowait()
                    except queue.Empty:
                        return
                    try:
                        roms = find_roms(api, gid, key_id)
                        with self.lock:
                            self.games[str(gid)] = {"title": title, "key": key_id, "roms": roms, "mine": True}
                    except ApiError as ex:
                        if ex.status not in (400, 403, 404): self.error = "net"
                        log("game %d not read: %s" % (gid, ex))
                    except Exception as ex:
                        self.error = "net"
                        log("game %d not read: %r" % (gid, ex))
                    self.done += 1
            ts = [threading.Thread(target=worker, daemon=True) for _ in range(5)]
            for t in ts: t.start()
            for t in ts: t.join()
            log("library: %d games on the account, %d looked at, %d with game boy files"
                % (len(mine), self.total, len(self.rows())))
        except ApiError as ex:
            self.denied = ex.denied
            self.error = "denied" if ex.denied else "net"
            log("library not read: %s" % ex)
        except Exception as ex:
            self.error = "net"
            log("library not read: %r" % ex)
        self.save()
        self.busy = False


def safe_name(s):
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", s)
    return re.sub(r"\s+", " ", s).strip(" .")[:80] or "game"


class Download:
    """One game file on its way to the card, in the background."""

    def __init__(self, api, lib, game, rom):
        self.api, self.lib, self.game, self.rom = api, lib, game, rom
        self.got, self.size = 0, rom["zsize"] or rom["size"]
        self.state, self.cancel, self.path = "busy", False, ""          # busy, ok, failed, full, cancelled
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        rom = self.rom
        folder = os.path.join(ROMS, rom["sys"])
        ext = os.path.splitext(rom["name"])[1].lower()
        alone = len(self.game["roms"]) == 1
        name = safe_name(self.game["title"] if alone else os.path.splitext(rom["name"])[0]) + ext
        dest = os.path.join(folder, name)
        mine = set(self.lib.installed.values())
        if os.path.exists(dest) and dest not in mine:                    # never write over a file put there by hand
            dest = os.path.join(folder, os.path.splitext(name)[0] + " (itch.io)" + ext)
        part = dest + ".part"
        try:
            os.makedirs(folder, exist_ok=True)
            if shutil.disk_usage(folder).free < self.size + rom["size"] + 16 * 1024 * 1024:
                self.state = "full"; return
            url = self.api.file_url(rom["upload"], self.game.get("key") or 0)
            with fetch(url, timeout=40) as r, open(part, "wb") as f:
                while True:
                    if self.cancel:
                        raise InterruptedError()
                    chunk = r.read(65536)
                    if not chunk: break
                    f.write(chunk); self.got += len(chunk)
                f.flush(); os.fsync(f.fileno())
            if rom["member"]:
                with zipfile.ZipFile(part) as z, z.open(rom["member"]) as src, open(part + "2", "wb") as out:
                    shutil.copyfileobj(src, out)
                    out.flush(); os.fsync(out.fileno())
                os.replace(part + "2", part)
            elif os.path.getsize(part) != rom["size"]:
                raise IOError("the file arrived incomplete")
            os.replace(part, dest)
            try:
                st = os.stat(folder); os.chown(dest, st.st_uid, st.st_gid)
            except OSError:
                pass
            with self.lib.lock:
                self.lib.installed["%s:%s" % (rom["upload"], rom["member"])] = dest
            self.lib.save()
            self.path, self.state = dest, "ok"
            log("added %s" % dest)
        except InterruptedError:
            self.state = "cancelled"
        except Exception as ex:
            log("download failed: %s: %r" % (name, ex))
            self.state = "failed"
        finally:
            for p in (part, part + "2"):
                try: os.unlink(p)
                except OSError: pass


# ------------------------------------------------------------------------------- the page for the phone
PAGE = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>readOS · indie games</title><style>
body{margin:0;background:#ECE9E1;color:#111;font:17px/1.5 Georgia,serif;text-transform:lowercase}
main{max-width:30em;margin:0 auto;padding:2em 1.4em 3em}
h1{font-size:1.5em;margin:0 0 .2em}p.sub{color:#6E6E6E;font-style:italic;margin:0 0 2em}
ol{padding-left:1.2em}li{margin:0 0 1.3em}
a.btn,button{display:block;width:100%;box-sizing:border-box;margin-top:.6em;padding:.8em;border:1.5px solid #111;border-radius:.4em;
background:#111;color:#ECE9E1;font:inherit;text-align:center;text-decoration:none;text-transform:lowercase}
a.btn{background:transparent;color:#111}
input{display:block;width:100%;box-sizing:border-box;margin-top:.6em;padding:.8em;border:1.5px solid #C5C1B7;border-radius:.4em;
background:#fff;font:16px monospace;text-transform:none}
.note{color:#6E6E6E;font-size:.85em;font-style:italic}.bad{color:#9b2c2c}.big{font-size:1.3em;font-weight:bold;margin-top:2em}
</style></head><body><main><h1>indie games</h1><p class="sub">link your itch.io account to your handheld</p>{body}</main></body></html>"""
PAGE_FORM = """{note}<ol>
<li>open your itch.io keys page and sign in if asked.
<a class="btn" href="{keys}" target="_blank" rel="noopener">open itch.io</a></li>
<li>tap <b>generate new api key</b>, then copy the new key (the long line of letters and numbers).</li>
<li>come back to this page and paste it here.
<form method="post"><input name="key" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="paste the key here" required>
<button>link my handheld</button></form></li></ol>
<p class="note">the key goes from this page straight to your handheld and stays there. it is only used to list and download your own games. you can take it back at any time by deleting it on the same itch.io page.</p>""".replace("{keys}", KEYS_PAGE)
PAGE_OK = """<p class="big">linked{who}.</p><p>look at your handheld: your games are being listed. you can close this page.</p>"""


_TLS = []


def gateway():
    """The home router's address, from the kernel's routing table, or None."""
    try:
        for line in open("/proc/net/route").read().splitlines()[1:]:
            f = line.split()
            if len(f) > 2 and f[1] == "00000000" and f[2] != "00000000":
                return socket.inet_ntoa(struct.pack("<I", int(f[2], 16)))
    except (OSError, ValueError):
        pass
    return None


def keep_awake(stop):
    """While the link screen is open, send the router a tiny packet ten times a second. Many handheld Wi-Fi chips
    doze between packets and then do not answer when a phone asks the network for the handheld's address
    (the phone shows ERR_ADDRESS_UNREACHABLE); sending keeps the chip awake. The packet goes to the discard
    port and is ignored."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sent, gw = 0, None
    while not stop.is_set():
        if sent % 50 == 0:
            gw = gateway()
            if sent == 0: log("link page: keeping the wi-fi awake (router %s)" % gw)
        if gw:
            try: sock.sendto(b"\0", (gw, 9))
            except OSError: pass
        sent += 1
        stop.wait(0.1)
    sock.close()


def tls_context():
    """An https context with the handheld's own certificate, made once with openssl and kept with the key.
    None when openssl is missing or fails: the link page then stays http only."""
    if _TLS:
        return _TLS[0]
    ctx = None
    cert, key = os.path.join(STATE, "link-cert.pem"), os.path.join(STATE, "link-key.pem")
    try:
        if not (os.path.exists(cert) and os.path.exists(key)):
            os.makedirs(STATE, exist_ok=True)
            subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "3650",
                            "-subj", "/CN=readOS handheld", "-keyout", key, "-out", cert],
                           capture_output=True, timeout=60, check=True)
            os.chmod(key, 0o600)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
    except Exception as ex:
        log("link page: no https (%r)" % ex)
        ctx = None
    _TLS.append(ctx)
    return ctx


class Link:
    """The handheld as a tiny web site for the phone, for as long as the link screen is open."""

    def __init__(self):
        self.token = os.environ.get("GAMES_TOKEN") or secrets.token_hex(3)
        self.key, self.user = "", ""
        link = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            timeout = 15                                 # a visitor that sends nothing is let go

            def handle(self):
                # Firefox (HTTPS-First) and some other browsers try https:// before http://. This page is plain
                # http, and the server used to sit waiting for a line that a secure hello never sends, so the
                # browser waited too and never fell back. A secure hello now closes the connection at once,
                # and the browser goes on to the http:// page.
                try:
                    first = self.request.recv(1, socket.MSG_PEEK)
                except OSError:
                    return
                if first == b"":
                    return
                if first == b"\x16":
                    # A browser that will only use https (Firefox's HTTPS-Only mode, for one) gets the same page
                    # over https, with the handheld's own certificate: the browser warns once ("potential security
                    # risk"), and Advanced, then Accept and continue, opens the page. With no certificate, the
                    # connection is closed instead, so a browser that can fall back to http does so.
                    ctx = tls_context()
                    if not ctx:
                        log("link page: %s tried https first; closed so it falls back to http" % self.client_address[0])
                        return
                    try:
                        self.request = self.connection = ctx.wrap_socket(self.request, server_side=True)
                    except (OSError, ssl.SSLError) as ex:
                        log("link page: %s tried https, refused the handheld's certificate (%s)" % (self.client_address[0], ex.__class__.__name__))
                        return
                    self.rfile = self.connection.makefile("rb", self.rbufsize)
                    self.wfile = self.connection.makefile("wb", self.wbufsize)
                    log("link page: %s opened it over https" % self.client_address[0])
                http.server.BaseHTTPRequestHandler.handle(self)

            def log_request(self, code="-", size="-"):
                # one line per visit, so the log shows whether the phone reached the handheld at all
                log("link page: %s from %s (%s)" % (self.command, self.client_address[0], code))

            def page(self, body, code=200):
                data = PAGE.replace("{body}", body).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def ours(self):
                if self.path.split("?")[0].strip("/") == link.token: return True
                self.page("<p>this page has closed. open indie games on your handheld again and scan the new code.</p>", 404)
                return False

            def do_GET(self):
                if self.ours(): self.page(PAGE_FORM.replace("{note}", ""))

            def do_POST(self):
                if not self.ours(): return
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 4096)
                    key = (urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace")).get("key") or [""])[0]
                    key = re.sub(r"\s+", "", key)
                    if not re.fullmatch(r"[A-Za-z0-9_\-.]{16,200}", key):
                        raise ApiError(401, "invalid key")
                    u = Api(key).get("/profile").get("user") or {}
                    link.user = u.get("display_name") or u.get("username") or ""
                    link.key = key
                    log("linked")
                    self.page(PAGE_OK.replace("{who}", html.escape(" as " + link.user) if link.user else ""))
                except ApiError as ex:
                    why = "that key did not work. copy the whole key and try again." if ex.denied else \
                          "itch.io could not be reached from the handheld. check its wi-fi and try again."
                    self.page(PAGE_FORM.replace("{note}", '<p class="bad">%s</p>' % why))
                except Exception as ex:
                    log("link page: %r" % ex)
                    self.page(PAGE_FORM.replace("{note}", '<p class="bad">itch.io could not be reached from the handheld. check its wi-fi and try again.</p>'))

        self.httpd = None
        for port in (int(os.environ.get("GAMES_PORT") or 8377), 0):
            try:
                self.httpd = http.server.ThreadingHTTPServer(("0.0.0.0", port), H); break
            except OSError:
                continue
        if self.httpd:
            self.httpd.daemon_threads = True
            threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
            log("link page: listening on %s port %d" % self.httpd.server_address[:2])
            threading.Thread(target=tls_context, daemon=True).start()     # the certificate, ready before a phone asks
        else:
            log("link page: could not listen on any port")
        self.logged = ""
        self.stop_awake = threading.Event()
        threading.Thread(target=keep_awake, args=(self.stop_awake,), daemon=True).start()

    def address(self):
        """http://<this handheld on the home network>:port/token, or "" without a network."""
        if not self.httpd: return ""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("192.0.2.1", 9))                # sends nothing: only asks which address would be used
            ip = s.getsockname()[0]; s.close()
        except OSError:
            return ""
        if ip.startswith("127."): return ""
        if ip != self.logged:
            self.logged = ip
            try:
                route = subprocess.run(["ip", "-4", "route", "get", "192.0.2.1"], capture_output=True, text=True,
                                       timeout=3).stdout.strip().replace("\n", " ")
            except Exception:
                route = ""
            try:
                wlan = subprocess.run(["ip", "-4", "-o", "addr", "show", "wlan0"], capture_output=True, text=True,
                                      timeout=3).stdout.split()
                wlan = wlan[wlan.index("inet") + 1] if "inet" in wlan else "none"
            except Exception:
                wlan = "unknown"
            log("link page: the handheld is %s on the network (wlan0 has %s; route: %s)" % (ip, wlan, route))
            log("link page: the code on screen opens http://%s:%d/..." % (ip, self.httpd.server_address[1]))
        return "http://%s:%d/%s" % (ip, self.httpd.server_address[1], self.token)

    def close(self):
        self.stop_awake.set()
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()


# ------------------------------------------------------------------------------------------------- UI
class App(ui.App):
    def __init__(self):
        ui.load_conf()
        ui.find_fonts(ui.theme_name())
        self.s = ui.Screen(ui.PALETTES[ui.theme_name()])
        self.inp = ui.Input(self.s)
        self.lib = Library()
        self.api = None
        self.sel_id, self.top = None, 0
        self.arrived = False

    # -- pieces
    def poll(self):
        k = self.inp.poll()
        if k == "wait":
            time.sleep(0.5); return None
        return k

    def width(self, text, face, frac):
        w = c_int()
        self.s.ttf.TTF_SizeUTF8(c_void_p(self.s.font(face, frac)), text.encode("utf-8"), byref(w), None)
        return w.value

    def wrap(self, text, face, frac, max_w):
        lines, cur = [], ""
        for word in text.split():
            t = (cur + " " + word).strip()
            if cur and self.width(t, face, frac) > max_w:
                lines.append(cur); cur = word
            else:
                cur = t
        return lines + ([cur] if cur else [])

    def para(self, text, y, face="regular", frac=0.05, color="fg", gap=1.32):
        s = self.s
        for line in self.wrap(text, face, frac, s.w * 0.84):
            s.text(line, s.w * 0.08, y, face, frac, color)
            y += s.h * frac * gap
        return y

    def header(self, sub=""):
        s = self.s
        s.text("indie games", s.w * 0.08, s.h * 0.07, "italic", 0.048, "mute")
        s.text(sub, s.w * 0.92, s.h * 0.07, "italic", 0.048, "mute", "r", int(s.w * 0.5))

    def fill(self, x, y, w, h, rgb):
        self.s.sdl.SDL_SetRenderDrawColor(self.s.ren, rgb[0], rgb[1], rgb[2], 255)
        self.s.sdl.SDL_RenderFillRect(self.s.ren, byref(ui.Rect(int(x), int(y), int(w), int(h))))

    def card(self, title, text, hints):
        s = self.s
        s.begin()
        self.header()
        y = self.para(title, s.h * 0.34, "bold", 0.066)
        self.para(text, y + s.h * 0.03, "italic", 0.048, "mute")
        self.hints(hints)
        s.end()

    def ask(self, title, text, hints, keys):
        while True:
            self.card(title, text, hints)
            k = self.poll()
            if k == "quit": return "b"
            if k in keys: return k

    def tell(self, title, text="", seconds=2.2):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.card(title, text, [])
            if self.poll() in ("a", "b", "quit"): return

    # -- linking
    def link(self, note=""):
        """Show the QR code until the phone has handed over a key that works. False if the owner backs out."""
        link = Link()
        addr, code, checked = "", None, 0
        try:
            while True:
                if time.monotonic() - checked > 3:       # looked at again: the handheld's address can change
                    checked = time.monotonic()
                    now = link.address()
                    if now != addr:
                        addr = now
                        code = qr(addr) if addr else None
                s = self.s
                s.begin()
                self.header("itch.io")
                if not addr:
                    y = self.para("connect to wi-fi first", s.h * 0.34, "bold", 0.066)
                    self.para("open wi-fi in options, then come back here.", y + s.h * 0.03, "italic", 0.048, "mute")
                else:
                    y = self.para(note or "link your itch.io account", s.h * 0.15, "bold", 0.06)
                    y = self.para("scan this with your phone, on the same wi-fi as the handheld.", y + s.h * 0.008, "italic", 0.042, "mute")
                    n = len(code) + 8
                    room = min(s.h * 0.84 - y - s.h * 0.085, s.w * 0.6)
                    cell = max(2, int(room / n))
                    side = cell * n
                    x0, y0 = (s.w - side) // 2, int(y + s.h * 0.02)
                    self.fill(x0, y0, side, side, (255, 255, 255))
                    for r, row in enumerate(code):
                        c = 0
                        while c < len(row):
                            if row[c]:
                                e = c
                                while e < len(row) and row[e]: e += 1
                                self.fill(x0 + (c + 4) * cell, y0 + (r + 4) * cell, (e - c) * cell, cell, (0, 0, 0))
                                c = e
                            else:
                                c += 1
                    s.text("or type  " + addr, s.w / 2, y0 + side + s.h * 0.012, "italic", 0.036, "mute", "c")
                    s.text("this handheld: " + addr.split("/")[2].split(":")[0], s.w * 0.92, s.h * 0.07 + s.h * 0.06,
                           "italic", 0.03, "mute", "r")
                    s.text("phone can't open it? use a computer, or itchio-key.txt on the boot drive",
                           s.w / 2, y0 + side + s.h * 0.056, "italic", 0.03, "mute", "c", int(s.w * 0.9))
                self.hints([("b", "back")])
                s.end()
                if link.key:
                    self.save_key(link.key)
                    with self.lib.lock: self.lib.user = link.user
                    return True
                if self.poll() in ("b", "quit"): return False
        finally:
            link.close()

    def save_key(self, key):
        os.makedirs(STATE, exist_ok=True)
        fd = os.open(KEY_FILE + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(key + "\n")
        os.replace(KEY_FILE + ".new", KEY_FILE)
        self.api = Api(key)

    def load_key(self):
        try:
            key = open(KEY_FILE).read().strip()
        except OSError:
            key = ""
        self.api = Api(key) if key else None
        return bool(key)

    def unlink(self):
        try: os.unlink(KEY_FILE)
        except OSError: pass
        self.api = None
        with self.lib.lock:
            self.lib.games, self.lib.user = {}, ""
        self.lib.save()

    # -- the list
    def draw_rows(self, rows, sel, top, sub, empty, hints):
        """rows: [(text, text at the right, quiet)]"""
        s = self.s
        s.begin()
        self.header(sub)
        row_h, y0 = s.h * 0.098, s.h * 0.17
        if not rows:
            y = self.para(empty[0], s.h * 0.34, "bold", 0.06)
            self.para(empty[1], y + s.h * 0.03, "italic", 0.046, "mute")
        for i, (text, right, quiet) in enumerate(rows[top:top + self.visible()]):
            on = top + i == sel
            y = y0 + i * row_h
            rw = s.text(right, s.w * 0.92, y + s.h * 0.018, "italic", 0.036, "fg" if on else "mute", "r") if right else 0
            s.text(text, s.w * 0.08, y, "regular" if quiet else "bold", 0.056, "fg" if on else "mute",
                   max_w=int(s.w * 0.84 - rw - s.w * 0.03))
        self.hints(hints)
        s.end()

    def visible(self):
        return 7

    def move(self, k, sel, top, n):
        if n:
            if k == "up": sel = (sel - 1) % n
            elif k == "down": sel = (sel + 1) % n
            elif k == "left": sel = max(0, sel - self.visible())
            elif k == "right": sel = min(n - 1, sel + self.visible())
        top = min(max(top, sel - self.visible() + 1), sel)
        return sel, max(0, top)

    def rom_note(self, roms):
        here = [r for r in roms if self.lib.here(r)]
        if roms and len(here) == len(roms): return "downloaded"
        if len(roms) > 1: return "%d files" % len(roms)
        return SYSTEMS["." + roms[0]["sys"]][1]

    def browse(self):
        """The list of games. Returns "out" (leave) or "link" (the key stopped working or was removed)."""
        lib = self.lib
        lib.scan(self.api)
        sel = 0
        while True:
            games = lib.rows()
            ids = [g["id"] for g in games]
            if self.sel_id in ids: sel = ids.index(self.sel_id)
            rows = [(g["title"], self.rom_note(g["roms"]), False) for g in games]
            rows.append(("unlink itch.io" + (" (%s)" % lib.user if lib.user else ""), "", True))
            if not games: rows = [] if lib.busy else rows
            sel = min(sel, max(0, len(rows) - 1))
            sel, self.top = self.move(None, sel, self.top, len(rows))
            if lib.busy:
                sub = "looking… %d of %d" % (lib.done, lib.total) if lib.total else "looking…"
                empty = ("looking through your itch.io library", "this takes a moment the first time.")
            else:
                sub = "itch.io"
                empty = ("no game boy games yet", "")
            if not lib.busy and lib.error == "denied":
                self.unlink()
                return "link"
            if not lib.busy and lib.error == "net" and not games:
                k = self.ask("itch.io could not be reached", "check wi-fi in options, then try again.",
                             [("a", "try again"), ("b", "back")], ("a", "b"))
                if k == "b": return "out"
                lib.scan(self.api); continue
            hints = [("a", "get"), ("y", "look again"), ("b", "back")] if games else [("a", "open"), ("b", "back")]
            if not games and not lib.busy:
                rows_empty = ("no game boy games found",
                              "games you buy or claim on itch.io show up here when they have a game boy, game boy color or "
                              "game boy advance file. for free games, add them to a collection on itch.io.")
                self.draw_rows(rows, sel, self.top, sub, rows_empty, [("a", "unlink"), ("y", "look again"), ("b", "back")])
            else:
                self.draw_rows(rows, sel, self.top, sub, empty, hints if not lib.busy else [("a", "get"), ("b", "back")])
            k = self.poll()
            if k is None: continue
            if k in ("b", "quit"):
                lib.stop = True
                return "out"
            if k in ("up", "down", "left", "right"):
                sel, self.top = self.move(k, sel, self.top, len(rows))
                self.sel_id = ids[sel] if sel < len(ids) else None
            elif k == "y" and not lib.busy:
                lib.scan(self.api, fresh=True)
            elif k == "a" and rows:
                if sel >= len(ids):
                    if self.ask("unlink itch.io?", "games already downloaded stay on the handheld.",
                                [("a", "unlink"), ("b", "keep")], ("a", "b")) == "a":
                        lib.stop = True
                        self.unlink()
                        return "link"
                else:
                    self.sel_id = ids[sel]
                    self.open_game(games[sel])

    def open_game(self, game):
        roms = game["roms"]
        if len(roms) == 1:
            return self.get(game, roms[0])
        sel = top = 0
        while True:
            rows = [(os.path.splitext(r["name"])[0], "downloaded" if self.lib.here(r) else SYSTEMS["." + r["sys"]][1], False)
                    for r in roms]
            self.draw_rows(rows, sel, top, game["title"], ("", ""), [("a", "get"), ("b", "back")])
            k = self.poll()
            if k in ("b", "quit"): return
            if k in ("up", "down", "left", "right"): sel, top = self.move(k, sel, top, len(rows))
            elif k == "a": self.get(game, roms[sel])

    def get(self, game, rom):
        system = SYSTEMS["." + rom["sys"]][1]
        if self.lib.here(rom):
            return self.tell("already on this handheld", "it is in the %s list." % system)
        d = Download(self.api, self.lib, game, rom)
        s = self.s
        while d.state == "busy":
            s.begin()
            self.header("itch.io")
            y = self.para(game["title"], s.h * 0.34, "bold", 0.066)
            pct = min(100, d.got * 100 // max(1, d.size))
            self.para("downloading… %d%%" % pct, y + s.h * 0.03, "italic", 0.048, "mute")
            y += s.h * 0.14
            s.rect(s.w * 0.08, y, s.w * 0.84, max(2, s.h * 0.006), "line")
            s.rect(s.w * 0.08, y, s.w * 0.84 * pct / 100, max(2, s.h * 0.006), "fg")
            self.hints([("b", "stop")])
            s.end()
            if self.poll() in ("b", "quit"): d.cancel = True
        if d.state == "ok":
            self.arrived = True
            try:                                     # for the launcher: the lists need reloading, however this ends
                open(os.path.join(STATE, "arrived"), "w").close()
            except OSError:
                pass
            self.tell("added to %s" % system, "find it in the %s list." % system)
        elif d.state == "full":
            self.tell("not enough room on the card", "free some space, then try again.", 3.5)
        elif d.state == "failed":
            self.tell("could not download it", "check wi-fi, then try again.", 3.5)

    def take_pending_key(self):
        """A key the owner put in itchio-key.txt on the BOOT drive: the way in when the phone cannot reach the
        handheld (a guest network, for example). Used once and deleted, whether it works or not."""
        try:
            key = re.sub(r"\s+", "", open(PENDING_KEY).read())
        except OSError:
            return ""
        try: os.unlink(PENDING_KEY)
        except OSError: pass
        if not re.fullmatch(r"[A-Za-z0-9_\-.]{16,200}", key):
            log("key file: not a key")
            return "the key in itchio-key.txt did not look right. try again."
        s = self.s
        s.begin(); self.header("itch.io"); self.para("checking your key", s.h * 0.4, "bold", 0.066); s.end()
        try:
            u = Api(key).get("/profile").get("user") or {}
        except ApiError as ex:
            log("key file: %s" % ex)
            return "that key did not work. copy the whole key and try again." if ex.denied else \
                   "itch.io could not be reached. check wi-fi and try again."
        except Exception as ex:
            log("key file: %r" % ex)
            return "itch.io could not be reached. check wi-fi and try again."
        self.save_key(key)
        with self.lib.lock: self.lib.user = u.get("display_name") or u.get("username") or ""
        log("linked (key file)")
        return ""

    def run(self):
        note = self.take_pending_key() if os.path.exists(PENDING_KEY) else ""
        while True:
            if not self.load_key():
                if not self.link(note): return
            if self.browse() == "out": return
            note = "link your itch.io account again" if self.lib.denied else ""


def main():
    app = None
    try:
        app = App()
        app.run()
        code = 0
    except SystemExit:
        code = 0
    except Exception:
        import traceback
        log(traceback.format_exc())
        code = 3
    finally:
        if app:
            try: app.s.close()
            except Exception: pass
            if app.arrived and DONE:
                try: subprocess.run(DONE, shell=True, timeout=30)
                except Exception as ex: log("after: %r" % ex)
    return code


if __name__ == "__main__":
    sys.exit(main())
