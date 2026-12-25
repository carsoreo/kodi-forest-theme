"""The screen between Kodi and Batocera's games menu. Fades in over Kodi, stays while Kodi closes and the menu starts,
and slides up off the screen once the menu is there. An X window of its own, above all others, without focus.
No compositor runs on the box, so it cannot be see-through: the fade is painted over a picture of the screen, and the
way out is a move. It goes by itself after LIMIT whatever happens."""
import ctypes, json, math, os, re, sys, threading, time

FADE, SLIDE, SETTLE = 0.2, 0.28, 0.25          # seconds; SETTLE: the menu's window is there just before its first picture
LIMIT, STUCK, LATE = 30, 12, 2                 # all in all; Kodi has not closed; the menu shows no window
USUAL = 4.0                                    # how fast the line fills: two thirds of it by then
BACK, GREEN, LINE, TEXT = "#0F1110", "#187542", "#2A2D2B", "#F3F1EA"
ICON = "/userdata/system/.kodi/addons/skin.arctic.fuse.2/extras/icons/gamepad.png"
FONT = "/userdata/system/kodi-theme/fonts/ForestInter-Regular.ttf"
THEME = "/userdata/system/kodi-theme"
ACCENT = THEME + "/accent-used.json"


def accent(path=ACCENT):
    """the line's colour: the accent that is in the skin (night/accent.py), green when it was never another one"""
    try:
        with open(path, encoding="utf-8") as f: found = json.load(f)[0]["area"]
        if re.match("#[0-9A-F]{6}$", found): return found
    except (OSError, ValueError, LookupError, TypeError): pass
    return GREEN


def calm(theme=THEME):
    """with the setting motion at "less" the cover is there soon and goes at once"""
    try:
        sys.path.insert(0, theme); sys.dont_write_bytecode = True; import forest_settings
        return forest_settings.get("motion", theme) == "less"
    except Exception: return False


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def filled(seconds): return 0.95 * (1 - math.exp(-seconds / USUAL))


def beat(hertz):
    """milliseconds between two pictures: 16 at 60 a second, 8 at 120. A screen that does not say counts as 60"""
    return int(1000 / hertz) if 20 <= hertz <= 250 else 16


def busy(proc="/proc"):
    """is Kodi, or what started it, still running?"""
    for pid in os.listdir(proc):
        if not pid.isdigit(): continue
        try:
            with open(os.path.join(proc, pid, "cmdline"), "rb") as f: words = f.read().split(b"\0")
        except OSError: continue
        if any(os.path.basename(w) in (b"kodi.bin", b"emulatorlauncher") for w in words[:2]): return True
    return False


def say(word):
    """for default.py, which may have given up waiting by now"""
    try: print(word, flush=True)
    except OSError: sys.stdout = None


class Wait:
    """when to go: the menu's window is back and has had time to draw, or it is not going to come"""
    def __init__(self, now): self.start, self.free, self.seen = now, None, None

    def over(self, now, is_busy, is_back):
        if is_busy: self.free = self.seen = None; return now - self.start > STUCK
        if self.free is None: self.free = now
        if is_back and self.seen is None: self.seen = now
        return (self.seen is not None and now - self.seen >= SETTLE) or now - self.free > LATE


class Screen:
    """X itself, for one question: which programs' windows fill the screen?"""
    class Attributes(ctypes.Structure):
        _fields_ = [(n, ctypes.c_int) for n in ("x", "y", "width", "height", "border", "depth")] + [("visual", ctypes.c_void_p), ("root", ctypes.c_ulong)] + \
                   [(n, ctypes.c_int) for n in ("cls", "bit", "win", "store")] + [("planes", ctypes.c_ulong), ("pixel", ctypes.c_ulong), ("under", ctypes.c_int),
                    ("colormap", ctypes.c_ulong), ("installed", ctypes.c_int), ("state", ctypes.c_int), ("all", ctypes.c_long), ("your", ctypes.c_long),
                    ("not_", ctypes.c_long), ("override", ctypes.c_int), ("screen", ctypes.c_void_p)]

    def __init__(self):
        x = self.x = ctypes.CDLL("libX11.so.6"); ptr, win = ctypes.c_void_p, ctypes.c_ulong
        x.XOpenDisplay.restype, x.XDefaultRootWindow.restype = ptr, win
        x.XDefaultRootWindow.argtypes = [ptr]; x.XFree.argtypes = [ptr]
        x.XQueryTree.argtypes = [ptr, win] + [ctypes.POINTER(win)] * 2 + [ctypes.POINTER(ctypes.POINTER(win)), ctypes.POINTER(ctypes.c_uint)]
        x.XGetWindowAttributes.argtypes = [ptr, win, ctypes.POINTER(self.Attributes)]
        self.quiet = ctypes.CFUNCTYPE(ctypes.c_int, ptr, ptr)(lambda *_: 0); x.XSetErrorHandler(self.quiet)      # a window may close while it is asked
        self.display = x.XOpenDisplay(None)
        if not self.display: raise OSError("no display")
        self.root = x.XDefaultRootWindow(self.display)

    def windows(self, width, height):
        """the programs' windows that fill the screen; what puts itself above all others, as this one does, is not one"""
        one, two, kids, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint()
        if not self.x.XQueryTree(self.display, self.root, one, two, kids, n): return set()
        a, found = self.Attributes(), set()
        for i in range(n.value):
            if self.x.XGetWindowAttributes(self.display, kids[i], a) and a.state == 2 and not a.override and a.width >= width * .9 and a.height >= height * .9: found.add(kids[i])
        if n.value: self.x.XFree(kids)
        return found



def main():
    global FADE, SLIDE
    if calm(): FADE, SLIDE = 0.15, 0.001
    end = threading.Timer(LIMIT, lambda: os._exit(1)); end.daemon = True; end.start()
    os.environ.setdefault("DISPLAY", ":0"); os.environ.update(QT_QPA_PLATFORM="xcb", QT_XCB_GL_INTEGRATION="none")
    from PyQt5 import QtCore, QtGui, QtWidgets
    Qt = QtCore.Qt; app = QtWidgets.QApplication(sys.argv[:1]); size = app.primaryScreen().size(); w, h = size.width(), size.height(); unit = h / 1080
    family = (QtGui.QFontDatabase.applicationFontFamilies(QtGui.QFontDatabase.addApplicationFont(FONT)) or ["sans-serif"])[0]
    line = QtGui.QColor(accent())
    bar = QtCore.QRectF(w / 2 - 120 * unit, h / 2 + 104 * unit, 240 * unit, 4 * unit)

    moving = bar.toAlignedRect().adjusted(-8, -8, 8, 8)

    picture = QtGui.QPixmap(size); picture.fill(QtGui.QColor(BACK)); p = QtGui.QPainter(picture)
    p.setRenderHints(QtGui.QPainter.Antialiasing | QtGui.QPainter.SmoothPixmapTransform | QtGui.QPainter.TextAntialiasing)
    icon = QtGui.QPixmap(ICON)
    if not icon.isNull():
        icon = icon.scaled(int(120 * unit), int(120 * unit), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p.drawPixmap(int(w / 2 - icon.width() / 2), int(h / 2 - 62 * unit - icon.height() / 2), icon)
    font = QtGui.QFont(family); font.setPixelSize(int(44 * unit)); p.setFont(font); p.setPen(QtGui.QColor(TEXT))
    p.drawText(QtCore.QRectF(0, h / 2 + 14 * unit, w, 60 * unit), Qt.AlignCenter, "Games")
    p.end()

    class Cover(QtWidgets.QWidget):
        def __init__(self):
            super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus)
            self.setAttribute(Qt.WA_OpaquePaintEvent); self.setAttribute(Qt.WA_ShowWithoutActivating); self.setGeometry(0, 0, w, h)
            self.setCursor(Qt.BlankCursor)          # without Kodi or the menu there is a mouse arrow in the middle of the screen
            self.under = app.primaryScreen().grabWindow(0); self.x = Screen(); self.phase, self.at = "fade", None; self.wait = self.left = None; self.asked = 0
            self.is_busy = True; self.clock = QtCore.QTimer(self); self.clock.setTimerType(Qt.PreciseTimer); self.clock.timeout.connect(self.tick)

        def paintEvent(self, _):
            now = time.monotonic(); p = QtGui.QPainter(self); fading = self.phase == "fade"
            if fading: p.drawPixmap(0, 0, self.under); p.setOpacity(ease((now - self.at) / FADE) if self.at else 0)
            p.drawPixmap(0, 0, picture); p.setRenderHint(QtGui.QPainter.Antialiasing); p.setPen(Qt.NoPen); r = bar.height() / 2
            p.setBrush(QtGui.QColor(LINE)); p.drawRoundedRect(bar, r, r)
            part = 0 if fading else filled(now - self.wait.start)
            if self.left: part += (1 - part) * ease((now - self.left) / .15)
            if part > .02: p.setBrush(line); p.drawRoundedRect(QtCore.QRectF(bar.x(), bar.y(), bar.width() * part, bar.height()), r, r)

        def tick(self):
            now = time.monotonic(); self.raise_()
            if self.at is None: self.at = now
            if self.phase == "fade":
                self.update()
                if now - self.at < FADE: return
                self.phase, self.wait, self.under = "wait", Wait(now), None; self.repaint(); say("up")
            elif self.phase == "wait":
                self.update(moving)
                if self.left is None:
                    if now - self.asked < .05: return
                    # it changes when Kodi closes, if Kodi had its own
                    self.asked, self.is_busy = now, busy(); size = app.primaryScreen().size(); now_there = size.width(), size.height()
                    over = self.wait.over(now, self.is_busy, not self.is_busy and bool(self.x.windows(*now_there)))
                    if over: self.left = now
                # the menu can have another rate than Kodi had
                elif now - self.left > .17: self.phase, self.at = "slide", now; self.clock.setInterval(beat(app.primaryScreen().refreshRate()))
            else:
                self.move(0, -int(round(h * ease((now - self.at) / SLIDE))))
                if now - self.at >= SLIDE: self.clock.stop(); self.hide(); app.quit()

    window = Cover(); window.show(); window.raise_(); window.clock.start(beat(app.primaryScreen().refreshRate())); app.exec_()


if __name__ == "__main__":
    try: main()
    finally: os._exit(0)
