"""The look of the GUI: the keyboard drawing with its light, the controls, the colors and the font."""
import colorsys, math, os, time

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QImage, QLinearGradient, QPainter, QPainterPath, QPalette,
                           QPen, QPixmap)
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QSizePolicy, QWidget

import ak820

# the colors of the keyboard itself: keycaps, case, and the gray desk under it
DESK, INK, SOFT, HAIR, FAINT = "#d3d4d2", "#232427", "#55575a", "#b4b6b4", "#8a8c8b"
PUTTY, SLATE, YELLOW, CASE = "#b9b5a8", "#626266", "#f8c91e", "#28282b"
FONT = "Ubuntu Sans"
QSS = f"""
QWidget {{ background: {DESK}; color: {INK}; font-family: '{FONT}'; font-size: 14px; }}
QLabel {{ background: transparent; }}
QLabel#name {{ font-size: 19px; font-weight: 800; font-style: italic; }}
QLabel#soft {{ color: {SOFT}; }}
QLabel#group {{ color: {SOFT}; font-size: 13px; padding-left: 7px; }}
QLabel#preview {{ background: #08080a; border-radius: 6px; }}
QLabel:disabled {{ color: {FAINT}; }}
QPushButton {{ border: 1px solid #8f9190; border-radius: 6px; padding: 6px 12px; }}
QPushButton:hover, QPushButton:focus {{ border-color: {INK}; background: #c7c9c6; }}
QPushButton:disabled {{ color: {FAINT}; border-color: {HAIR}; }}
QPushButton#tab {{ border: none; border-bottom: 3px solid transparent; border-radius: 0; padding: 6px 2px 7px;
                   font-size: 16px; font-weight: 600; color: {SOFT}; background: transparent; }}
QPushButton#tab:hover {{ color: {INK}; }}
QPushButton#tab:checked {{ color: {INK}; border-bottom-color: {YELLOW}; }}
QPushButton#tab:focus {{ border-bottom-color: {INK}; }}
QPushButton#pick {{ border: none; border-radius: 5px; padding: 5px 10px; text-align: left; font-size: 15px; }}
QPushButton#pick:hover, QPushButton#pick:focus {{ background: #c1c3c0; }}
QPushButton#pick:checked {{ background: {INK}; color: {DESK}; }}
QPushButton#pick:checked:focus {{ background: #45474c; }}
QPushButton#pick:disabled {{ color: {FAINT}; background: transparent; }}
QPushButton#thumb {{ padding: 2px; border: 2px solid transparent; }}
QPushButton#thumb:hover, QPushButton#thumb:focus {{ border-color: {INK}; background: transparent; }}
QPushButton#menu {{ padding-right: 26px; }}
QPushButton#menu::menu-indicator {{ image: none; }}
QMenu {{ border: 1px solid #8f9190; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 4px; }}
QMenu::item:selected {{ background: {INK}; color: {DESK}; }}
QMenu::item:disabled {{ color: {FAINT}; }}
QMenu::separator {{ height: 1px; background: {HAIR}; margin: 4px 8px; }}
QLineEdit {{ background: #e6e7e5; border: 1px solid #8f9190; border-radius: 6px; padding: 5px 8px;
             selection-background-color: {INK}; selection-color: {DESK}; }}
QProgressBar {{ background: {HAIR}; border: none; border-radius: 3px; max-height: 6px; }}
QProgressBar::chunk {{ background: {INK}; border-radius: 3px; }}
QToolTip {{ background: {INK}; color: {DESK}; border: none; padding: 4px; }}
"""


def style(app):
    """Same look on every desktop: own font and colors, whatever the system theme is."""
    here = os.path.dirname(os.path.realpath(__file__))
    if FONT not in QFontDatabase.families():
        for f in ("UbuntuSans.ttf", "UbuntuSans-Italic.ttf"):
            QFontDatabase.addApplicationFont(os.path.join(here, "fonts", f))
    app.setStyle("Fusion")
    app.setPalette(QPalette(QColor(DESK)))  # Qt derives the other colors; the system's may be dark
    app.setStyleSheet(QSS)


# --- keyboard geometry, in key units, from photos of the AK820 Pro ---
WIDTH = dict(backspace=2, tab=1.5, backslash=1.5, capslock=1.75, enter=2.25, lshift=2.25, rshift=1.75, lctrl=1.25,
             win=1.25, lalt=1.25, space=6.25)
START = dict(f1=1.25, f5=5.5, f9=9.75, delete=14, home=15.5, pgup=15.5, pgdn=15.5, up=14.3, left=13.3)
ARROWS = ("up", "left", "down", "right")
LEGEND = dict(esc="Esc", delete="Delete", grave="`", minus="-", equal="=", lbracket="[", rbracket="]", backslash="\\",
              semicolon=";", quote="'", comma=",", period=".", slash="/", backspace="Backspace", tab="Tab",
              capslock="Caps Lock", enter="Enter", lshift="Shift", rshift="Shift", lctrl="Ctrl", rctrl="Ctrl",
              lalt="Alt", ralt="Alt", win="Win", fn="Fn", space="", home="Home", pgup="PgUp", pgdn="PgDn")
YELLOWS = ("esc", "enter", "space")
DARKS = ("f5", "f6", "f7", "f8", "delete", "backspace", "home", "tab", "pgup", "capslock", "pgdn", "lshift", "rshift",
         "lctrl", "win", "lalt", "ralt", "fn", "rctrl", *ARROWS)
COLS, ROWS = 16.55, 6.5
SCREEN, KNOB = QRectF(15.45, 4.3, 1.1, 1.0), QPointF(15.98, 0.45)
WELLS = (QRectF(0, 0, 15, 1), QRectF(0, 1.25, 15, 3), QRectF(0, 4.25, 14, 1), QRectF(0, 5.25, 13, 1),
         QRectF(15.5, 1.25, 1, 3), QRectF(14.3, 4.45, 1, 1), QRectF(13.3, 5.45, 3, 1))


def geometry():
    out, x, row = {}, 0.0, 0
    for name in ak820.KEYS:
        x = START.get(name, x)
        y = row + (0.25 if row else 0) + (0.2 if name in ARROWS else 0)
        out[name] = QRectF(x, y, WIDTH.get(name, 1), 1)
        x += WIDTH.get(name, 1)
        if name in ak820.ROW_ENDS:
            x, row = 0.0, row + 1
    return out


KEYS = geometry()

# --- effects: groups for the page, and an approximation of what the firmware draws ---
GROUPS = (("Steady", ("static", "breath", "spectrum", "colourful", "off")),
          ("Moving", ("rolling", "scrolling", "rotating", "outward", "flowing", "tilt", "pulsating", "falling",
                      "glittering", "shuttle")),
          ("When you type", ("singleon", "singleoff", "ripples", "explode", "launch")))
NICE = dict(singleon="Key on", singleoff="Key off", colourful="Colorful")
TYPED = GROUPS[2][1]
HIT_LIFE = 2.0  # seconds a key press can still be seen


def hue(h, k=1.0):
    return tuple(int(255 * max(0.0, min(1.0, k)) * c) for c in colorsys.hsv_to_rgb(h % 1, 1, 1))


def seed(s):
    return (sum(ord(ch) * (i * 31 + 17) for i, ch in enumerate(s)) * 0.61803) % 1


def effect_color(mode, name, t, rgb, hits=(), sign=1):
    """Preview color (0..255) of a key at time t. rgb None = rainbow; hits: (key, time, number) of key presses."""
    r = KEYS[name]
    c = r.center()
    x, y = c.x() / COLS, c.y() / ROWS
    dx, dy = c.x() - COLS / 2, c.y() - ROWS / 2
    turn = 2 * math.pi

    def out(k, h):
        k = max(0.0, min(1.0, k))
        return hue(h, k) if rgb is None else tuple(int(v * k) for v in rgb)

    def off(at):  # how far the key is from a horizontal position; wide keys reach further
        return max(0.0, r.left() + 0.5 - at, at - r.right() + 0.5)

    def wave(p):  # a single color needs dark parts to be seen moving
        return out(1 if rgb is None else 0.12 + 0.88 * (0.5 + 0.5 * math.sin(turn * p)) ** 1.6, p)

    if mode == "off":
        return (0, 0, 0)
    if mode == "static":
        return out(1, x)
    if mode == "breath":
        return out(0.05 + 0.95 * (0.5 - 0.5 * math.cos(t * 2)), t / 9)
    if mode == "spectrum":
        return hue(t / 6)
    if mode == "colourful":
        return hue(seed(name) + t / 5)
    if mode == "rolling":
        return wave(x - sign * t / 2.5)
    if mode == "scrolling":
        return wave(y * 0.8 - sign * t / 2.5)
    if mode == "rotating":
        return wave(math.atan2(dy * 1.4, dx) / turn - sign * t / 3)
    if mode == "outward":
        return wave(math.hypot(dx, dy) / 9 - t / 2.5)
    if mode == "flowing":
        return wave(x * 0.8 + math.floor(c.y()) * 0.35 - sign * t / 2)
    if mode == "tilt":
        # one bar leaning like a "\\" that crosses the keyboard sideways
        at = sign * t / 2.5 % 1 * (COLS + 3.8) - 4.4  # its position on the top row
        return out(1.5 - off(at + c.y() * 0.8) / 1.1, t / 7)
    if mode == "pulsating":
        # a sine curve that runs from the O key to both sides
        far = [abs(p - KEYS["o"].center().x()) for p in (r.left() + 0.4, c.x(), r.right() - 0.4)]
        return out(1.5 - min(abs(c.y() - 3.1 - 2.5 * math.sin(d * 0.8 - t * 4)) for d in far) / 0.8, far[1] / 12 - t / 7)
    if mode == "falling":
        col = seed(str(math.floor(c.x())))
        return out(1 - ((t * 0.7 + col) % 1 * 9 - c.y()) % 9 / 3.2, col)
    if mode == "glittering":
        return out(max(0.0, math.sin(t * 2.2 + seed(name) * 40)) ** 5, seed(name))
    if mode == "shuttle":
        # one dot per row, bouncing between the edges; every other row goes the opposite way
        line = math.floor(c.y())
        go = 1 - abs(t / 2 % 2 - 1)
        return out(1.5 - off((go if line % 2 == 0 else 1 - go) * COLS) / 1.0, line / 6 + t / 9)
    best, h = (1.0 if mode == "singleoff" else 0.0), x
    for key, when, n in hits:
        age, p = t - when, KEYS[key].center()
        d = math.hypot(c.x() - p.x(), c.y() - p.y())
        if mode == "singleoff":
            best = min(best, age / 1.2) if key == name else best
            continue
        if mode == "singleon":
            k = (1 - age / 1.2) * (key == name)
        elif mode == "ripples":
            k = (1 - abs(d - age * 9) / 1.3) * max(0, 1 - age / 1.6)
        elif mode == "explode":
            k = (1 - age / 0.9) * (d < age * 14)
        else:  # launch
            k = (1 - abs(abs(c.x() - p.x()) - age * 12) / 1.8) * (abs(c.y() - p.y()) < 0.5)
        if k > best:
            best, h = k, x if mode == "singleon" else n * 0.37
    return out(best, h)


# --- painting helpers ---
def rounded(r, rad):
    p = QPainterPath()
    p.addRoundedRect(r, rad, rad)
    return p


def fade(top, bottom, r):
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, QColor(top))
    g.setColorAt(1, QColor(bottom))
    return g


def text_font(px, italic=True):
    f = QFont(FONT)
    f.setBold(True)
    f.setItalic(italic)
    f.setPixelSize(max(6, int(px)))
    return f


def arrow(p, kind, x, y, s, color):
    """Line arrows of size s with the top left at x, y: the font has none. kind: up/down/left/right/enter/menu."""
    p.save()
    p.setPen(QPen(QColor(color), max(1.2, s * 0.13), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.translate(x + s / 2, y + s / 2)
    if kind == "enter":
        p.drawPolyline([QPointF(s * .45, -s * .35), QPointF(s * .45, s * .1), QPointF(-s * .45, s * .1)])
        p.drawPolyline([QPointF(-s * .18, -s * .17), QPointF(-s * .45, s * .1), QPointF(-s * .18, s * .37)])
    elif kind == "menu":
        p.drawPolyline([QPointF(-s * .35, -s * .15), QPointF(0, s * .2), QPointF(s * .35, -s * .15)])
    else:
        p.rotate({"right": 0, "down": 90, "left": 180, "up": 270}[kind])
        p.drawLine(QPointF(-s * .45, 0), QPointF(s * .45, 0))
        p.drawPolyline([QPointF(s * .15, -s * .28), QPointF(s * .45, 0), QPointF(s * .15, s * .28)])
    p.restore()


class Board(QWidget):
    """The keyboard, drawn like the real one: the light shines between the keycaps, not through them."""
    pressed = Signal(str)  # key name, or "screen"

    def __init__(self):
        super().__init__(accessibleName="Keyboard", focusPolicy=Qt.StrongFocus)
        self.setMinimumSize(720, 300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)
        self.colors, self.clock, self.caps, self.hover, self.picture = {}, "", None, None, None

    def show_light(self, colors):
        """colors: {key name: (r, g, b)}. Repaints only when something changed."""
        clock = time.strftime("%H:%M:%S")
        if colors != self.colors or (clock != self.clock and self.picture is None):
            self.colors, self.clock = colors, clock
            self.update()

    def show_picture(self, pixmap):
        self.picture = pixmap
        self.update()

    def place(self):
        """(pixels per key unit, the case, where the keys start)."""
        m = 0.55
        u = min((self.width() - 24) / (COLS + 2 * m), (self.height() - 34) / (ROWS + 2 * m))
        w, h = u * (COLS + 2 * m), u * (ROWS + 2 * m)
        case = QRectF((self.width() - w) / 2, (self.height() - h) / 2 - 5, w, h)
        return u, case, QPointF(case.x() + u * m, case.y() + u * m)

    def rect_of(self, r, gap=0.0):
        u, _, o = self.place()
        return QRectF(o.x() + r.x() * u, o.y() + r.y() * u, r.width() * u, r.height() * u).adjusted(gap, gap, -gap, -gap)

    def resizeEvent(self, e):
        self.caps = None

    def draw_caps(self, u, o):
        dpr = self.devicePixelRatioF()
        pm = QPixmap(self.size() * dpr)
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        for name, r in KEYS.items():
            base = QColor(YELLOW if name in YELLOWS else SLATE if name in DARKS else PUTTY)
            skirt = self.rect_of(r, u * 0.055)
            p.setPen(Qt.NoPen)
            p.setBrush(fade(base.darker(118), base.darker(165), skirt))
            p.drawPath(rounded(skirt, u * 0.11))
            top = skirt.adjusted(u * 0.09, u * 0.04, -u * 0.09, -u * 0.17)
            p.setBrush(fade(base.lighter(104), base.lighter(112), top))
            p.drawPath(rounded(top, u * 0.10))
            at = top.adjusted(u * 0.09, u * 0.04, 0, 0)
            if name in ARROWS:
                arrow(p, name, at.x(), at.y() + u * 0.05, u * 0.24, "#161618")
                continue
            if name == "enter":
                arrow(p, "enter", at.x(), at.y() + u * 0.02, u * 0.19, "#161618")
                at.adjust(u * 0.28, 0, 0, 0)
            txt = LEGEND.get(name, name.upper())
            p.setFont(text_font(u * (0.29 if len(txt) == 1 else 0.185)))
            p.setPen(QColor("#161618"))
            p.drawText(at, Qt.AlignLeft | Qt.AlignTop, txt)
        p.setPen(Qt.NoPen)
        k = QPointF(o.x() + KNOB.x() * u, o.y() + KNOB.y() * u)
        for rad, a, b in ((0.60, "#17171a", "#101012"), (0.54, "#4b4b50", "#1c1c1f"), (0.45, "#2c2c30", "#3a3a3f")):
            p.setBrush(fade(a, b, QRectF(k.x() - u * rad, k.y() - u * rad, u * rad * 2, u * rad * 2)))
            p.drawEllipse(k, u * rad, u * rad)
        p.setBrush(QColor("#55555a"))  # the C / W / battery lights
        for i in range(3):
            p.drawEllipse(QPointF(o.x() + 15.25 * u, o.y() + (1.75 + i) * u), u * 0.045, u * 0.045)
        p.end()
        return pm

    def glow(self):
        """The light under the keys: a tiny picture that blurs by itself when drawn big."""
        img = QImage(int((COLS + 2) * 8), int((ROWS + 2) * 8), QImage.Format_RGB32)
        img.fill(Qt.black)
        p = QPainter(img)
        p.setPen(Qt.NoPen)
        for name, r in KEYS.items():
            p.setBrush(QColor(*self.colors.get(name, (0, 0, 0))))
            p.drawRect(QRectF((r.x() + 1) * 8, (r.y() + 1) * 8, r.width() * 8, r.height() * 8))
        p.end()
        return img.scaled(img.size() / 2, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)

    def paintEvent(self, e):
        u, case, o = self.place()
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 9))
        for i in range(9):  # soft shadow on the desk
            p.drawPath(rounded(case.adjusted(-i, 3, i, 5 + i * 1.6), u * 0.3 + i))
        g = fade("#38383c", "#1f1f22", case)
        g.setColorAt(0.06, QColor(CASE))
        p.setBrush(g)
        p.drawPath(rounded(case, u * 0.3))
        wells = QPainterPath()
        for r in WELLS:
            wells.addPath(rounded(self.rect_of(r, -u * 0.07), u * 0.1))
        wells.setFillRule(Qt.WindingFill)
        p.setBrush(QColor("#0c0c0e"))
        p.drawPath(wells)
        glow, area = self.glow(), self.rect_of(QRectF(-1, -1, COLS + 2, ROWS + 2))
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        for path, k in ((rounded(case, u * 0.3), 0.22), (wells, 1.0)):  # a little spills on the case
            p.setOpacity(k)
            p.setClipPath(path)
            p.drawImage(area, glow)
        p.setOpacity(1)
        p.setClipping(False)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        if self.caps is None or self.caps.devicePixelRatioF() != self.devicePixelRatioF():
            self.caps = self.draw_caps(u, o)
        p.drawPixmap(0, 0, self.caps)
        if self.hover in KEYS:
            p.setBrush(QColor(255, 255, 255, 60))
            p.drawPath(rounded(self.rect_of(KEYS[self.hover], u * 0.055), u * 0.11))
        # the little screen
        r = self.rect_of(SCREEN)
        p.setBrush(QColor("#08080a"))
        p.setPen(QPen(QColor("#f2f2ee" if self.hover == "screen" else "#3a3a3e"), 1))
        p.drawPath(rounded(r, u * 0.08))
        side = r.height() - u * 0.1
        inner = QRectF(r.center().x() - side / 2, r.center().y() - side / 2, side, side)
        if self.picture is not None:
            p.drawPixmap(inner, self.picture, QRectF(self.picture.rect()))
            return
        p.setFont(text_font(u * 0.2, False))
        p.setPen(QColor("#f2f2ee"))
        p.drawText(r, Qt.AlignCenter, self.clock)
        p.setFont(text_font(u * 0.13, False))
        p.setPen(QColor("#4fd8c4"))
        p.drawText(inner, Qt.AlignTop | Qt.AlignLeft, time.strftime("%m/%d"))

    # --- mouse: click or drag over keys; keyboard: arrows move, Space presses ---
    def at(self, pos):
        u, _, o = self.place()
        q = QPointF((pos.x() - o.x()) / u, (pos.y() - o.y()) / u)
        return next((n for n, r in KEYS.items() if r.contains(q)), "screen" if SCREEN.contains(q) else None)

    def set_hover(self, name):
        if name != self.hover:
            self.hover = name
            self.setCursor(Qt.PointingHandCursor if name else Qt.ArrowCursor)
            self.update()

    def mouseMoveEvent(self, e):
        n = self.at(e.position())
        if n != self.hover and n in KEYS and e.buttons() & Qt.LeftButton:
            self.pressed.emit(n)
        self.set_hover(n)

    def mousePressEvent(self, e):
        n = self.at(e.position())
        if n and e.button() == Qt.LeftButton:
            self.pressed.emit(n)

    def leaveEvent(self, e):
        self.set_hover(None)

    def keyPressEvent(self, e):
        step = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}.get(e.key())
        if e.key() == Qt.Key_Space and self.hover:
            self.pressed.emit(self.hover)
        elif step and self.hover not in KEYS:
            self.set_hover("esc")
        elif step:
            c, best = KEYS[self.hover].center(), None
            for n, r in KEYS.items():
                d = r.center() - c
                ahead, aside = d.x() * step[0] + d.y() * step[1], abs(d.x() * step[1]) + abs(d.y() * step[0])
                if ahead > 0.4 and (best is None or ahead + 3 * aside < best[0]):
                    best = ahead + 3 * aside, n
            if best:
                self.set_hover(best[1])
        else:
            super().keyPressEvent(e)


class Level(QWidget):
    """0..5 drawn as the steps the keyboard really has."""
    valueChanged = Signal(int)

    def __init__(self, value, name):
        super().__init__(accessibleName=name, focusPolicy=Qt.StrongFocus, cursor=Qt.PointingHandCursor)
        self.level = value
        self.setFixedSize(172, 28)

    def value(self):
        return self.level

    def setValue(self, v):
        v = max(0, min(5, int(v)))
        if v != self.level:
            self.level = v
            self.update()
            self.valueChanged.emit(v)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        for i in range(5):
            h = 8 + i * 3.4
            p.setBrush(QColor(INK if i < self.level and self.isEnabled() else HAIR))
            p.drawPath(rounded(QRectF(i * 28, 24 - h, 24, h), 2.5))
        if self.hasFocus():
            p.setBrush(QColor(INK))
            p.drawRect(QRectF(0, 26, 136, 1.5))
        p.setPen(QColor(INK if self.isEnabled() else FAINT))
        p.setFont(text_font(14, False))
        p.drawText(QRectF(146, 0, 26, 26), Qt.AlignVCenter | Qt.AlignLeft, str(self.level))

    def mousePressEvent(self, e):
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        x = e.position().x()
        self.setValue(int(x // 28) + 1 if x > 6 else 0)  # the left edge is 0

    def wheelEvent(self, e):
        e.ignore()  # scrolling past must not change it

    def keyPressEvent(self, e):
        d = {Qt.Key_Right: 1, Qt.Key_Up: 1, Qt.Key_Left: -1, Qt.Key_Down: -1}.get(e.key())
        if d:
            self.setValue(self.level + d)
        else:
            super().keyPressEvent(e)


class Swatch(QPushButton):
    """A color to pick. rgb: (r, g, b), None = rainbow, "+" = none chosen yet."""
    def __init__(self, rgb, name, checkable=True):
        super().__init__(checkable=checkable, toolTip=name, accessibleName=name, cursor=Qt.PointingHandCursor)
        self.rgb = rgb
        self.setFixedSize(34, 34)

    def set_rgb(self, rgb):
        self.rgb = rgb
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        box = QRectF(self.rect())
        r = box.adjusted(4, 4, -4, -4)
        p.setOpacity(1 if self.isEnabled() else 0.3)
        if self.isChecked() or self.hasFocus() or self.underMouse():
            p.setPen(QPen(QColor(INK if self.isChecked() or self.hasFocus() else FAINT), 2 if self.isChecked() else 1))
            p.drawPath(rounded(box.adjusted(1, 1, -1, -1), 8))
        p.setPen(Qt.NoPen)
        if self.rgb is None:
            g = QLinearGradient(r.topLeft(), r.topRight())
            for i in range(7):
                g.setColorAt(i / 6, QColor.fromHsvF(i / 6 % 1, 0.8, 0.95))
            p.setBrush(g)
        else:
            p.setBrush(QColor(HAIR) if self.rgb == "+" else QColor(*self.rgb))
        p.drawPath(rounded(r, 5))
        if self.rgb == "+":
            p.setPen(QPen(QColor(INK), 2))
            c = r.center()
            p.drawLine(c - QPointF(5, 0), c + QPointF(5, 0))
            p.drawLine(c - QPointF(0, 5), c + QPointF(0, 5))


PRESETS = (((255, 0, 0), "Red"), ((255, 90, 0), "Orange"), ((255, 200, 0), "Yellow"), ((0, 255, 0), "Green"),
           ((0, 200, 255), "Sky"), ((0, 40, 255), "Blue"), ((170, 0, 255), "Purple"), ((255, 255, 255), "White"))


class ColorRow(QWidget):
    """Preset colors, any other color, and optionally the rainbow (value None)."""
    changed = Signal()

    def __init__(self, pick, rainbow=False):
        """pick(current rgb) -> rgb or None asks the user for any other color."""
        super().__init__()
        self.pick, self.color = pick, (255, 0, 0)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(3)
        self.group = QButtonGroup(self)
        self.rainbow = Swatch(None, "Rainbow") if rainbow else None
        self.presets = [Swatch(c, n) for c, n in PRESETS]
        self.other = Swatch("+", "Another color…")
        for b in ([self.rainbow] if rainbow else []) + self.presets + [self.other]:
            self.group.addButton(b)
            row.addWidget(b)
        row.addStretch()
        self.group.buttonClicked.connect(self.clicked)
        self.set(self.color)

    def value(self):
        """The chosen color, or None for the rainbow. `color` stays the last real color."""
        return None if self.rainbow and self.rainbow.isChecked() else self.color

    def set(self, rgb, rainbow=False):
        self.color = tuple(rgb)
        b = next((b for b in self.presets if b.rgb == self.color), self.other)
        if b is self.other:
            b.set_rgb(self.color)
        self.chosen = self.rainbow if rainbow and self.rainbow else b
        self.chosen.setChecked(True)

    def clicked(self, b):
        if b is self.other:
            c = self.pick(self.color)
            if c is None:
                return self.chosen.setChecked(True)  # cancelled
            self.color = tuple(c)
            b.set_rgb(self.color)
        elif b is not self.rainbow:
            self.color = b.rgb
        self.chosen = b
        self.changed.emit()


class EnterKey(QPushButton):
    """The button that acts on the keyboard, drawn as its yellow Enter key."""
    def __init__(self, text=""):
        super().__init__(text, cursor=Qt.PointingHandCursor)
        self.setFixedSize(188, 62)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        on, r = self.isEnabled(), QRectF(self.rect())
        base = QColor(YELLOW if on else HAIR)
        p.setBrush(fade(base.darker(112), base.darker(160 if on else 125), r))
        p.drawPath(rounded(r, 8))
        top = r.adjusted(6, 2, -6, -11).translated(0, 4 if self.isDown() else 0)
        p.setBrush(base.lighter(110 if self.underMouse() and on else 102))
        p.drawPath(rounded(top, 7))
        if self.hasFocus():
            p.setPen(QPen(QColor(INK), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawPath(rounded(top.adjusted(3, 3, -3, -3), 5))
        ink = "#161618" if on else "#6d6f6e"
        arrow(p, "enter", top.x() + 14, top.center().y() - 8, 16, ink)
        p.setFont(text_font(17))
        p.setPen(QColor(ink))
        p.drawText(top.adjusted(42, 0, -6, 0), Qt.AlignVCenter | Qt.AlignLeft, self.text())


class MenuButton(QPushButton):
    def __init__(self, text):
        super().__init__(text, objectName="menu")

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        arrow(p, "menu", self.width() - 21, self.height() / 2 - 5.5, 11, INK)
