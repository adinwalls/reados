#!/usr/bin/env python3
"""readOS reader: reads an EPUB or plain-text book, one page at a time.

The list menu is the bookshelf: picking a book in the "books" list runs  reados-reader.py <file>.
The book opens where it was left.

Buttons
  right, a, r1   next page            left, l1   previous page
  down           next chapter         up         start of this chapter, then the one before
  b              close the book (the place is remembered)

One file for every readOS device. It draws with SDL2 + SDL2_ttf through ctypes and reads the buttons
straight from the kernel, so it needs no extra Python packages. The launcher script on each device
says where things are, through the environment:
  READER_FONTS     folder with the book typeface (Lora, real capitals)
  READER_UI_FONTS  folder with the theme's Folio Lowercase fonts (for the line at the bottom)
  READER_STATE     file that remembers the place in each book
  READER_COLOURS   "bg,fg,mute" as RRGGBB, from the theme in use
Test hooks (PC): READER_TTF=/path/libSDL2_ttf-2.0.so.0, READER_SIZE=640x480, READER_SCRIPT=right,right,down,...  READER_SHOT=prefix (a BMP per press)
"""
import ctypes, glob, html, json, os, posixpath, re, select, struct, sys, time, zipfile
from ctypes import c_int, c_uint8, c_uint32, c_void_p, c_char_p, byref, Structure
from html.parser import HTMLParser
from urllib.parse import unquote
from xml.etree import ElementTree

FONTS = os.environ.get("READER_FONTS", "/usr/local/share/darkos-minimal/fonts")
UI_FONTS = os.environ.get("READER_UI_FONTS", "")
STATE = os.environ.get("READER_STATE", os.path.expanduser("~/.reados-reader.json"))
COLOURS = (os.environ.get("READER_COLOURS") or "ECE9E1,111111,6E6E6E").split(",")

BODY = 0.052            # letter size, as a share of the screen height
LEADING = 1.40          # line height, in letter sizes
MARGIN_X = 0.085        # left and right margin, as a share of the width
TOP, BOTTOM = 0.065, 0.875      # the text sits between these, as shares of the height
FOOT = 0.918            # where the bottom line (title, how far) is drawn
TXT_CHAPTER = 300       # a text file has no chapters: it is cut into parts of this many paragraphs

# kernel button codes, the same on the A10 mini and the GKD350H
BUTTONS = {305: "next", 311: "next", 547: "next", 546: "prev", 310: "prev", 545: "down", 544: "up", 304: "quit"}
# keyboard (SDL key codes): arrows, Enter, space, Esc, and z, which readOS's Home button sends as "back"
KEYS = {0x4000004F: "next", 13: "next", 32: "next", 0x40000050: "prev", 0x40000051: "down", 0x40000052: "up",
        27: "quit", ord("z"): "quit", ord("b"): "quit"}
EVENT = struct.Struct("llHHi")


# ------------------------------------------------------------------------------------------- the book
BLOCKS = {"p", "div", "li", "blockquote", "section", "article", "tr", "dt", "dd", "pre", "figcaption", "td", "th",
          "ul", "ol", "table", "body", "header", "footer", "aside", "nav", "center", "address", "hr"}
HEADS = {"h1", "h2", "h3", "h4", "h5", "h6"}
SKIP = {"head", "script", "style", "title", "svg", "math", "rt", "rp"}


class Page(HTMLParser):
    """Turns one XHTML file of a book into paragraphs: [kind, [(style, word), ...]], kind "p" or "h".
    style: 0 plain, 1 italic, 2 bold, 3 both."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paras, self.words, self.kind = [], [], "p"
        self.italic = self.bold = self.skip = self.head = 0
        self.glue = False                      # the next piece of text continues the last word

    def flush(self):
        if self.words:
            self.paras.append([self.kind, self.words])
        self.words, self.glue = [], False

    def handle_starttag(self, tag, attrs):
        if tag in SKIP: self.skip += 1
        elif tag in HEADS: self.flush(); self.head += 1; self.kind = "h"
        elif tag in BLOCKS or tag == "br": self.flush()
        elif tag in ("i", "em", "cite", "dfn", "var"): self.italic += 1
        elif tag in ("b", "strong"): self.bold += 1

    def handle_startendtag(self, tag, attrs):
        if tag in BLOCKS or tag == "br": self.flush()

    def handle_endtag(self, tag):
        if tag in SKIP: self.skip = max(0, self.skip - 1)
        elif tag in HEADS:
            self.flush(); self.head = max(0, self.head - 1); self.kind = "h" if self.head else "p"
        elif tag in BLOCKS: self.flush()
        elif tag in ("i", "em", "cite", "dfn", "var"): self.italic = max(0, self.italic - 1)
        elif tag in ("b", "strong"): self.bold = max(0, self.bold - 1)

    def handle_data(self, data):
        if self.skip or not data:
            return
        data = data.replace("­", "").replace(" ", " ").replace("​", "")
        style = (1 if self.italic else 0) | (2 if self.bold else 0)
        parts = data.split()
        if not parts:
            self.glue = False
            return
        if self.glue and self.words and not data[0].isspace():       # "<i>wor</i>d": one word, two styles
            self.words.append((style | 4, parts.pop(0)))
        self.words.extend((style, w) for w in parts)
        self.glue = not data[-1].isspace()


def local(tag):
    return tag.rsplit("}", 1)[-1]


class Epub:
    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        names = {n.lower(): n for n in self.zip.namelist()}
        box = ElementTree.fromstring(self.zip.read(names["meta-inf/container.xml"]))
        opf_path = next(e.get("full-path") for e in box.iter() if local(e.tag) == "rootfile")
        opf = ElementTree.fromstring(self.zip.read(opf_path))
        base = posixpath.dirname(opf_path)
        items, self.title = {}, ""
        for e in opf.iter():
            tag = local(e.tag)
            if tag == "item":
                items[e.get("id")] = (posixpath.normpath(posixpath.join(base, unquote(e.get("href", "")))), e.get("media-type", ""))
            elif tag == "title" and not self.title and (e.text or "").strip():
                self.title = " ".join(e.text.split())
        self.files = []
        for e in opf.iter():
            if local(e.tag) == "itemref" and e.get("idref") in items:
                name, kind = items[e.get("idref")]
                name = names.get(name.lower())
                if name and ("html" in kind or name.lower().endswith((".xhtml", ".html", ".htm"))):
                    self.files.append(name)
        if not self.files:
            raise ValueError("this EPUB lists no chapters")
        self.sizes = [max(1, self.zip.getinfo(n).file_size) for n in self.files]

    def chapter(self, i):
        raw = self.zip.read(self.files[i])
        m = re.search(rb'encoding=["\']([\w-]+)', raw[:200])
        try:
            text = raw.decode(m.group(1).decode() if m else "utf-8", "replace")
        except LookupError:
            text = raw.decode("utf-8", "replace")
        p = Page()
        p.feed(text); p.close(); p.flush()
        return p.paras


class Text:
    def __init__(self, path):
        raw = open(path, "rb").read()
        for enc in ("utf-8-sig", "cp1252"):
            try:
                text = raw.decode(enc); break
            except UnicodeDecodeError:
                continue
        else:
            text = raw.decode("latin-1")
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        blocks = re.split(r"\n\s*\n", text) if re.search(r"\n\s*\n", text) else text.split("\n")
        paras = [["p", [(0, w) for w in b.split()]] for b in blocks if b.strip()]
        self.title = os.path.splitext(os.path.basename(path))[0].replace("_", " ")
        self.parts = [paras[i:i + TXT_CHAPTER] for i in range(0, len(paras), TXT_CHAPTER)] or [[]]
        self.sizes = [max(1, sum(len(w) + 1 for _, ws in part for _, w in ws)) for part in self.parts]

    def chapter(self, i):
        return self.parts[i]


def open_book(path):
    if zipfile.is_zipfile(path):
        return Epub(path)
    return Text(path)


# ------------------------------------------------------------------------------------------ the screen
class Rect(Structure):
    _fields_ = [("x", c_int), ("y", c_int), ("w", c_int), ("h", c_int)]


class Color(Structure):
    _fields_ = [("r", c_uint8), ("g", c_uint8), ("b", c_uint8), ("a", c_uint8)]


def load_lib(names):
    for n in names:
        try:
            return ctypes.CDLL(n)
        except OSError:
            continue
    raise OSError("cannot load " + names[0])


def first_file(*paths):
    for p in paths:
        if p and os.path.exists(p):
            return p
    raise RuntimeError("font missing: " + ", ".join(p for p in paths if p))


class Screen:
    def __init__(self):
        self.sdl = s = load_lib(["libSDL2-2.0.so.0", "libSDL2.so"])
        self.ttf = t = load_lib([os.environ.get("READER_TTF") or "libSDL2_ttf-2.0.so.0", "libSDL2_ttf-2.0.so.0", "libSDL2_ttf.so"])
        for fn in ("SDL_CreateWindow", "SDL_CreateRenderer", "SDL_CreateTextureFromSurface", "SDL_RWFromFile",
                   "SDL_CreateRGBSurfaceWithFormat"):
            getattr(s, fn).restype = c_void_p
        s.SDL_GetError.restype = c_char_p
        t.TTF_OpenFont.restype = c_void_p
        t.TTF_RenderUTF8_Blended.restype = c_void_p
        t.TTF_OpenFont.argtypes = [c_char_p, c_int]
        t.TTF_RenderUTF8_Blended.argtypes = [c_void_p, c_char_p, Color]
        t.TTF_SizeUTF8.argtypes = [c_void_p, c_char_p, c_void_p, c_void_p]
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
        s.SDL_RenderReadPixels.argtypes = [c_void_p, c_void_p, c_uint32, c_void_p, c_int]
        s.SDL_CreateRGBSurfaceWithFormat.argtypes = [c_uint32, c_int, c_int, c_int, c_uint32]
        s.SDL_RWFromFile.argtypes = [c_char_p, c_char_p]
        s.SDL_SaveBMP_RW.argtypes = [c_void_p, c_void_p, c_int]
        if s.SDL_Init(0x20) != 0:
            raise RuntimeError("SDL_Init: " + (s.SDL_GetError() or b"").decode())
        if t.TTF_Init() != 0:
            raise RuntimeError("TTF_Init failed")
        size = os.environ.get("READER_SIZE")
        if size:
            w, h = map(int, size.split("x")); flags = 0
        else:
            w, h, flags = 640, 480, 0x1001               # full screen at the screen's own size
        self.win = s.SDL_CreateWindow(b"readOS reader", 0x2FFF0000, 0x2FFF0000, w, h, flags)
        if not self.win:
            raise RuntimeError("SDL_CreateWindow: " + (s.SDL_GetError() or b"").decode())
        self.ren = s.SDL_CreateRenderer(self.win, -1, 0) or s.SDL_CreateRenderer(self.win, -1, 1)
        if not self.ren:
            raise RuntimeError("SDL_CreateRenderer: " + (s.SDL_GetError() or b"").decode())
        s.SDL_ShowCursor(0)
        self.measure()
        self.col = [tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) for c in COLOURS]      # bg, fg, mute
        self.files = {
            0: first_file(FONTS + "/Lora-VariableFont_wght.ttf", FONTS + "/Lora-Regular.ttf"),
            1: first_file(FONTS + "/Lora-Italic-VariableFont_wght.ttf", FONTS + "/Lora-Italic.ttf"),
            2: first_file(FONTS + "/Lora-SemiBold.ttf", FONTS + "/Lora-Bold.ttf"),
            "ui": first_file(UI_FONTS + "/FolioLowercase-Italic.ttf" if UI_FONTS else "", FONTS + "/Lora-Italic-VariableFont_wght.ttf",
                             FONTS + "/Lora-Italic.ttf"),
        }
        self.files[3] = self.files[2]                    # bold italic is drawn as bold
        self.fonts, self.widths, self.textures = {}, {}, []

    def measure(self):
        w, h = c_int(), c_int()
        self.sdl.SDL_GetRendererOutputSize(self.ren, byref(w), byref(h))
        changed = (w.value, h.value) != (getattr(self, "w", 0), getattr(self, "h", 0))
        self.w, self.h = w.value, h.value
        return changed

    def font(self, face, px):
        key = (face, px)
        if key not in self.fonts:
            f = self.ttf.TTF_OpenFont(self.files[face].encode(), px)
            if not f:
                raise RuntimeError("cannot open font " + self.files[face])
            self.fonts[key] = f
        return self.fonts[key]

    def width(self, face, px, text):
        key = (face, px, text)
        w = self.widths.get(key)
        if w is None:
            cw = c_int()
            self.ttf.TTF_SizeUTF8(self.font(face, px), text.encode("utf-8"), byref(cw), None)
            w = self.widths[key] = cw.value
        return w

    def text(self, text, x, y, face, px, colour=1, anchor="l", max_w=None):
        if not text:
            return 0
        surf = self.ttf.TTF_RenderUTF8_Blended(self.font(face, px), text.encode("utf-8"), Color(*self.col[colour], 255))
        if not surf:
            return 0
        tex = self.sdl.SDL_CreateTextureFromSurface(self.ren, surf)
        self.sdl.SDL_FreeSurface(surf)
        self.textures.append(tex)
        w, h = c_int(), c_int()
        self.sdl.SDL_QueryTexture(tex, None, None, byref(w), byref(h))
        dw = min(w.value, max_w) if max_w else w.value
        if anchor == "r": x -= dw
        elif anchor == "c": x -= dw // 2
        self.sdl.SDL_RenderCopy(self.ren, tex, byref(Rect(0, 0, dw, h.value)), byref(Rect(int(x), int(y), dw, h.value)))
        return dw

    def begin(self):
        for tex in self.textures:
            self.sdl.SDL_DestroyTexture(tex)
        self.textures = []
        self.sdl.SDL_SetRenderDrawColor(self.ren, *self.col[0], 255)
        self.sdl.SDL_RenderClear(self.ren)

    def end(self):
        self.sdl.SDL_RenderPresent(self.ren)

    def shot(self, path):
        surf = self.sdl.SDL_CreateRGBSurfaceWithFormat(0, self.w, self.h, 32, 0x16362004)
        pixels = ctypes.cast(surf + 32, ctypes.POINTER(c_void_p)).contents
        pitch = ctypes.cast(surf + 24, ctypes.POINTER(c_int)).contents.value
        self.sdl.SDL_RenderReadPixels(self.ren, None, 0x16362004, pixels, pitch)
        self.sdl.SDL_SaveBMP_RW(surf, self.sdl.SDL_RWFromFile(path.encode(), b"wb"), 1)
        self.sdl.SDL_FreeSurface(surf)

    def close(self):
        self.sdl.SDL_Quit()


# ------------------------------------------------------------------------------------------ the layout
def lay_out(screen, paras):
    """Break one chapter into pages. A page is a list of lines; a line is
    (y, [(x, face, px, text), ...], paragraph number, word number of its first word)."""
    body = max(10, int(screen.h * BODY))
    head = int(body * 1.22)
    left, right = int(screen.w * MARGIN_X), int(screen.w * (1 - MARGIN_X))
    top, bottom = int(screen.h * TOP), int(screen.h * BOTTOM)
    pages, page, y = [], [], top
    after_head = True                                   # no indent on the first paragraph after a heading

    def new_page():
        nonlocal page, y
        if page:
            pages.append(page)
        page, y = [], top

    for pi, (kind, words) in enumerate(paras):
        px = head if kind == "h" else body
        step = int(px * LEADING)
        if kind == "h":
            if page:
                y += int(body * 0.9)
            if y + step * 2 > bottom:                   # a heading is never the last thing on a page
                new_page()
        x = left + (0 if kind == "h" or after_head else int(body * 1.3))
        runs, line_start, run_x = [], 0, x              # runs of same-styled words on the line being built
        cur_face, cur_words = None, []

        def close_run():
            nonlocal cur_words
            if cur_words:
                runs.append((run_x, cur_face, px, " ".join(cur_words)))
            cur_words = []

        def close_line(next_word):
            nonlocal runs, y, x, line_start, run_x
            close_run()
            if y + step > bottom:
                new_page()
            page.append((y, runs, pi, line_start))
            y += step
            runs, x, line_start, run_x = [], left, next_word, left

        for wi, (style, word) in enumerate(words):
            glued = bool(style & 4)
            face = 2 if kind == "h" else (style & 3)
            space = 0 if (glued or not (runs or cur_words)) else screen.width(face, px, " ")
            w = screen.width(face, px, word)
            while w > right - left:                     # one word wider than the page: cut it
                cut = max(1, len(word) * (right - left) // w - 1)
                piece, word = word[:cut], word[cut:]
                if runs or cur_words:
                    close_line(wi)
                cur_face, run_x = face, x
                cur_words = [piece]
                close_line(wi)
                space, w = 0, screen.width(face, px, word)
            if x + space + w > right and (runs or cur_words):
                close_line(wi)
                space = 0
            if face != cur_face or glued:
                close_run()
                cur_face, run_x = face, x + space
            cur_words.append(word)
            x += space + w
        if runs or cur_words:
            close_line(len(words))
        after_head = kind == "h"
        if kind == "h":
            y += int(body * 0.45)
    new_page()
    return pages or [[]]


# ------------------------------------------------------------------------------------------- the place
def load_state():
    try:
        return json.load(open(STATE))
    except Exception:
        return {}


def save_place(path, chapter, para, word):
    state = load_state()
    state[os.path.abspath(path)] = [chapter, para, word, int(time.time())]
    try:
        os.makedirs(os.path.dirname(STATE) or ".", exist_ok=True)
        with open(STATE + ".new", "w") as f:
            json.dump(state, f)
            f.flush(); os.fsync(f.fileno())
        os.replace(STATE + ".new", STATE)
    except OSError as ex:
        print("could not remember the place:", ex, flush=True)


class Buttons:
    def __init__(self, screen):
        self.screen = screen
        self.script = [k for k in os.environ.get("READER_SCRIPT", "").split(",") if k]
        self.scripted = bool(self.script)
        self.shots = 0
        self.fds = []
        self.held, self.next_repeat = None, 0
        if not self.scripted:
            for path in sorted(glob.glob("/dev/input/event*")):
                try:
                    self.fds.append(os.open(path, os.O_RDONLY | os.O_NONBLOCK))
                except OSError:
                    pass

    def poll(self):
        """The next press ("next", "prev", "up", "down", "quit", or "redraw"), or None after a short wait."""
        if self.scripted:
            if os.environ.get("READER_SHOT"):
                self.screen.shot("%s-%02d.bmp" % (os.environ["READER_SHOT"], self.shots)); self.shots += 1
            return self.script.pop(0) if self.script else "quit"
        ev = (ctypes.c_uint8 * 64)()
        redraw = False
        while self.screen.sdl.SDL_PollEvent(ev):
            etype = int.from_bytes(bytes(ev[0:4]), "little")
            if etype == 0x100:
                return "quit"
            if etype == 0x200:
                redraw = True                            # the window was shown, resized or uncovered
            if etype == 0x300 and not self.fds:          # keyboard, only where there is no gamepad to read
                name = KEYS.get(int.from_bytes(bytes(ev[20:24]), "little"))
                if name:
                    return name
            elif etype == 0x300 and int.from_bytes(bytes(ev[20:24]), "little") in (27, ord("z")):
                return "quit"
        if redraw:
            return "redraw"
        if not self.fds:
            time.sleep(0.05)
            return None
        ready, _, _ = select.select(self.fds, [], [], 0.1)
        for fd in ready:
            try:
                data = os.read(fd, EVENT.size * 64)
            except OSError:
                continue
            for off in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, etype, code, value = EVENT.unpack_from(data, off)
                name = BUTTONS.get(code) if etype == 1 else None
                if not name:
                    continue
                if value == 1:
                    if name in ("next", "prev"):
                        self.held, self.next_repeat = name, time.monotonic() + 0.5
                    return name
                if value == 0 and name == self.held:
                    self.held = None
        if self.held and time.monotonic() >= self.next_repeat:          # hold to keep turning pages
            self.next_repeat = time.monotonic() + 0.22
            return self.held
        return None


def main():
    if len(sys.argv) < 2:
        print("usage: reados-reader.py <book.epub or book.txt>"); return 2
    path = sys.argv[1]
    screen = Screen()
    try:
        def notice(line):
            screen.begin()
            screen.text(line, screen.w * MARGIN_X, screen.h * 0.44, "ui", int(screen.h * 0.05), 2, max_w=int(screen.w * 0.83))
            screen.end()

        notice("opening")
        try:
            book = open_book(path)
        except Exception as ex:
            print("cannot open the book:", repr(ex), flush=True)
            notice("this book cannot be opened")
            time.sleep(0 if os.environ.get("READER_SCRIPT") else 2.5)
            return 1
        count = len(book.sizes)
        total = sum(book.sizes)
        title = book.title or os.path.splitext(os.path.basename(path))[0]
        place = load_state().get(os.path.abspath(path)) or [0, 0, 0]
        chapter = min(max(0, int(place[0])), count - 1)
        want = (int(place[1]), int(place[2]))            # paragraph and word to show
        buttons = Buttons(screen)
        pages, at, shown = None, 0, None

        def load(ch, step):
            """Lay out chapter ch; if it has no text, move on in direction step. Returns the chapter used."""
            nonlocal pages
            while True:
                pages = lay_out(screen, book.chapter(ch))
                if pages != [[]] or not 0 <= ch + step < count or step == 0:
                    return ch
                ch += step

        def find(para, word):
            """The page that holds this paragraph and word: the last page starting at or before it."""
            found = 0
            for n, lines in enumerate(pages):
                if lines and lines[0][2:] <= (para, word):
                    found = n
            return found

        chapter = load(chapter, 1)
        if pages == [[]]:
            chapter = load(chapter, -1)
        at = find(*want) if want != (0, 0) else 0
        while True:
            if shown != (chapter, at):
                lines = pages[at]
                ui_px = max(9, int(screen.h * 0.036))    # worked out here: the screen's size can arrive late
                screen.begin()
                for y, runs, _, _ in lines:
                    for x, face, px, text in runs:
                        screen.text(text, x, y, face, px)
                done = (sum(book.sizes[:chapter]) + book.sizes[chapter] * (at + 1) / len(pages)) / total
                right = screen.text("%d%%" % min(100, round(done * 100)), screen.w * (1 - MARGIN_X), screen.h * FOOT, "ui", ui_px, 2, "r")
                screen.text(title, screen.w * MARGIN_X, screen.h * FOOT, "ui", ui_px, 2,
                            max_w=int(screen.w * (1 - 2 * MARGIN_X) - right - screen.w * 0.04))
                screen.end()
                if shown is not None and lines:
                    save_place(path, chapter, lines[0][2], lines[0][3])
                shown = (chapter, at)
            k = buttons.poll()
            if k is None:
                continue
            if k == "quit":
                break
            if k == "redraw":
                if screen.measure():                     # the screen changed size: lay the chapter out again
                    first = pages[at][0][2:] if pages[at] else (0, 0)
                    load(chapter, 0); at = find(*first)
                shown = None
            elif k == "next":
                if at + 1 < len(pages):
                    at += 1
                elif chapter + 1 < count:
                    new = load(chapter + 1, 1)
                    if pages == [[]]:                    # nothing but empty chapters to the end
                        load(chapter, 0)
                    else:
                        chapter, at = new, 0
            elif k == "prev":
                if at > 0:
                    at -= 1
                elif chapter > 0:
                    old = chapter
                    new = load(chapter - 1, -1)
                    if pages == [[]]:
                        load(old, 0)
                    else:
                        chapter, at = new, len(pages) - 1
            elif k == "down" and chapter + 1 < count:
                old = chapter
                new = load(chapter + 1, 1)
                if pages == [[]]:
                    load(old, 0)
                else:
                    chapter, at = new, 0
            elif k == "up":
                if at > 0:
                    at = 0
                elif chapter > 0:
                    old = chapter
                    new = load(chapter - 1, -1)
                    if pages == [[]]:
                        load(old, 0)
                    else:
                        chapter, at = new, 0
        if pages[at]:
            save_place(path, chapter, pages[at][0][2], pages[at][0][3])
        return 0
    finally:
        screen.close()


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        import traceback
        traceback.print_exc()
        code = 3
    sys.exit(code)
