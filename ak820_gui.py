#!/usr/bin/env python3
"""Qt GUI for ak820.py: effects, per-key colors, screen image, clock and music, around a drawing of the keyboard."""
import json, math, os, random, sys, threading, time

from PySide6.QtCore import QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QColorDialog, QFileDialog, QGridLayout, QHBoxLayout,
                               QInputDialog, QLabel, QMainWindow, QMenu, QMessageBox, QProgressBar, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

import ak820
import ak820_widgets as ui

FITS = ("crop", "pad")
CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "ak820", "config.json")
PICTURES = os.path.join(os.path.dirname(os.path.realpath(__file__)), "pictures")
INCLUDED = (("logo.gif", "Logo"), ("dunes.gif", "Dunes"), ("stars.gif", "Stars"), ("terminal.gif", "Terminal"),
            ("test-card.png", "Test card"))
KEY_NAME = {i: n for n, i in ak820.KEYS.items()}
LIGHT, PAINT, MUSIC, SCREEN = range(4)  # tabs


def hexs(rgb):
    return "#%02x%02x%02x" % rgb


def load_config(path):
    try:
        with open(path) as f:
            cfg = json.load(f)
    except OSError:
        return {}
    except ValueError:
        cfg = None
    if isinstance(cfg, dict):
        return cfg
    os.replace(path, path + ".bad")  # keep a broken file aside instead of overwriting the user's profiles
    return {}


def save_config(cfg, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        json.dump(cfg, f, indent=1)
    os.replace(path + ".tmp", path)  # never leave a half-written config


def row(*widgets, spacing=8):
    h = QHBoxLayout()
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(spacing)
    for w in widgets:
        h.addWidget(w)
    h.addStretch()
    return h


def form(*rows):
    """A page of labelled rows: (label text, layout or widget). Returns (page, labels)."""
    w = QWidget()
    g = QGridLayout(w)
    g.setContentsMargins(0, 0, 0, 0)
    g.setHorizontalSpacing(16)
    g.setVerticalSpacing(8)
    labels = []
    for i, (text, item) in enumerate(rows):
        labels.append(QLabel(text))
        g.addWidget(labels[-1], i, 0)
        if isinstance(item, QWidget):
            g.addWidget(item, i, 1)
        else:
            g.addLayout(item, i, 1)
        g.setRowMinimumHeight(i, 34)
    g.setRowStretch(len(rows), 1)
    g.setColumnStretch(1, 1)
    return w, labels


def to_saved(path):
    """Included pictures are saved by name: their folder changes every time the AppImage runs."""
    return "included:" + os.path.basename(path) if path and os.path.dirname(path) == PICTURES else path


def from_saved(path):
    if path and path.startswith("included:"):
        path = os.path.join(PICTURES, os.path.basename(path[9:]))
    return path if path and os.path.exists(path) else None


def soft(text, **kw):
    return QLabel(text, objectName="soft", **kw)


class App(QMainWindow):
    done, progress, denied = Signal(str), Signal(int), Signal(str)  # worker thread -> UI
    preview_ready = Signal(int, object, str)

    def __init__(self, cfg_path=CONFIG):
        super().__init__()
        app = QApplication.instance()
        app.setApplicationName("ak820")  # X11 WM_CLASS; must match StartupWMClass in ak820.desktop
        app.setDesktopFileName("ak820")  # Wayland app_id, same purpose
        ui.style(app)
        self.busy, self.lighting, self.music_stop = False, "effect", None
        self.cfg_path, self.cfg = cfg_path, load_config(cfg_path)
        if not isinstance(self.cfg.get("profiles"), dict):
            self.cfg["profiles"] = {}
        self.setWindowTitle(f"AJAZZ AK820 Pro {ak820.__version__}")
        self.link_name, self.missing, self.frames = None, (), []
        self.hits, self.hit_count, self.phase, self.last_tick, self.live = [], 0, 0.0, time.monotonic(), None
        self.grid = ak820.key_grid()

        body = QWidget()
        v = QVBoxLayout(body)
        v.setContentsMargins(28, 18, 28, 20)
        v.setSpacing(10)
        self.setCentralWidget(body)

        self.link = soft("")
        self.clock_btn = QPushButton("Set clock", toolTip="Sets the keyboard's clock to this computer's time")
        self.clock_btn.clicked.connect(self.sync_clock)
        self.profile_btn, self.profile = ui.MenuButton("Profiles"), ""
        self.profile_menu = QMenu(self.profile_btn)
        self.profile_menu.aboutToShow.connect(self.fill_profiles)
        self.profile_btn.setMenu(self.profile_menu)
        head = row(QLabel("AK820 Pro", objectName="name"), self.link, spacing=12)
        head.addWidget(self.clock_btn)
        head.addWidget(self.profile_btn)
        v.addLayout(head)

        self.board = ui.Board()
        self.board.pressed.connect(self.key_pressed)
        v.addWidget(self.board, 1)

        self.tabs, self.stack = QButtonGroup(self), QStackedWidget()
        for i, name in enumerate(("Light", "Paint keys", "Music", "Screen")):
            self.tabs.addButton(QPushButton(name, objectName="tab", checkable=True, cursor=Qt.PointingHandCursor), i)
        self.tabs.idToggled.connect(lambda i, on: on and self.stack.setCurrentIndex(i))
        bar = row(*self.tabs.buttons(), spacing=26)
        self.msg = soft("", textFormat=Qt.PlainText, wordWrap=True, alignment=Qt.AlignRight | Qt.AlignVCenter)
        bar.addWidget(self.msg, 20)
        v.addLayout(bar)

        self.go = ui.EnterKey()
        self.go.clicked.connect(self.act)
        for key in (Qt.Key_Return, Qt.Key_Enter):
            QShortcut(QKeySequence(key), self, self.go.click)
        self.why = soft("", wordWrap=True)  # why the button is off
        self.why.setFixedWidth(self.go.width())
        self.bar = QProgressBar(textVisible=False)
        self.bar.setFixedWidth(self.go.width())
        self.bar.hide()
        act = QVBoxLayout()
        act.addStretch()
        for w in (self.why, self.bar, self.go):
            act.addWidget(w)
        low = QHBoxLayout()
        low.setSpacing(16)
        low.addWidget(self.stack, 1)
        low.addLayout(act)
        v.addLayout(low)
        for page in (self.light_page(), self.paint_page(), self.music_page(), self.screen_page()):
            self.stack.addWidget(page)
        self.stack.setFixedHeight(196)
        self.stack.currentChanged.connect(self.tab_changed)
        self.tabs.button(LIGHT).setChecked(True)

        self.done.connect(self.finish)
        self.denied.connect(self.offer_setup)
        self.progress.connect(self.show_progress)
        self.show_preview()
        self.update_link()
        self.link_timer = QTimer(self, interval=2000)  # follows the cable being plugged in or out
        self.link_timer.timeout.connect(self.update_link)
        self.link_timer.start()
        if "last" in self.cfg:
            try:
                self.set_state(self.cfg["last"])
            except Exception as e:  # a bad hand-edited value must not stop the app from opening
                self.say(f"Ignored saved settings: {e}")
        self.anim = QTimer(self, interval=40)
        self.anim.timeout.connect(self.tick)
        self.anim.start()
        self.go.setFocus()

    def picks(self, names, checked=0):
        """A group of exclusive text buttons; ids follow the order of names."""
        group = QButtonGroup(self)
        for i, name in enumerate(names):
            group.addButton(QPushButton(name, objectName="pick", checkable=True, cursor=Qt.PointingHandCursor), i)
        group.button(checked).setChecked(True)
        return group

    def say(self, msg):
        self.msg.setText(msg)

    # --- what the connection can do, and the button that acts ---
    def update_link(self):
        link = ak820.connection()
        self.link_name = link
        self.link.setText({"cable": "USB cable", "web": "USB cable", "dongle": "2.4 GHz dongle"}.get(link, "Not connected"))
        self.missing = {"web": ak820.WebKbd, "dongle": ak820.Dongle}.get(link, ak820.Kbd).MISSING
        self.update_action()

    def update_action(self):
        tab = self.stack.currentIndex()
        cmd = {PAINT: "keys", MUSIC: "music", SCREEN: "screen"}.get(tab)
        stop = tab == MUSIC and self.music_stop is not None  # Stop must stay clickable
        why = ""
        if self.music_stop and not stop:
            why = "Stop the music first."
        elif cmd in self.missing and not stop:
            why = "Needs the USB cable." if self.link_name == "dongle" else "This keyboard's firmware can't do this yet."
        ready = tab != SCREEN or bool(self.frames)  # nothing to send until the preview has loaded
        self.go.setText("Stop" if stop else {MUSIC: "Start", SCREEN: "Send"}.get(tab, "Apply"))
        self.go.setEnabled(stop or not why and ready and not self.busy)
        self.clock_btn.setEnabled(not self.busy)
        self.why.setText(why)
        self.why.setVisible(bool(why))

    def tab_changed(self, _):
        self.update_action()
        self.next_frame()

    def act(self):
        (self.apply_effect, self.apply_keys, self.toggle_music, self.apply_screen)[self.stack.currentIndex()]()

    # --- the drawing ---
    def tick(self):
        now = time.monotonic()
        self.phase += min(now - self.last_tick, 0.2) * (0.35 + self.speed.value() * 0.25)
        self.last_tick = now
        self.anim.setInterval(40 if self.isActiveWindow() or self.music_stop else 120)  # less work in the background
        if self.isVisible() and not self.isMinimized():
            self.board.show_light(self.light_now())

    def light_now(self):
        """{key name: rgb} the drawing shows: what the open tab would do, or the music that is playing."""
        tab = self.stack.currentIndex()
        if self.music_stop and self.live:
            return {KEY_NAME[i]: tuple(c) for i, c in self.live.items()}
        if tab == MUSIC:
            return self.music_preview()
        if tab == PAINT or tab == SCREEN and self.lighting == "keys":
            k = self.key_bright.value() / 5
            return {n: tuple(int(v * k) for v in c) for n, c in self.key_colors.items()}
        mode, flags = ak820.MODES[self.mode_id()]
        k = self.bright.value() / 5 if flags & 0x01 else 1
        t, rgb = self.phase, self.color.value() if flags & 0x10 else None
        self.hits = [h for h in self.hits if t - h[1] < ui.HIT_LIFE]
        if mode in ui.TYPED and random.random() < 0.06:  # someone typing, so there is something to see
            self.hit(random.choice(list(ui.KEYS)))
        sign = -1 if self.dir_group.checkedId() == 1 else 1
        return {n: tuple(int(v * k) for v in ui.effect_color(mode, n, t, rgb, self.hits, sign)) for n in ui.KEYS}

    def music_preview(self):
        t = time.monotonic()
        beat = max(0.0, 1 - (t * 2 % 1) * 1.6)
        bands = [max(0.0, (0.55 + 0.5 * math.sin(t * 5 + i * 1.7) * math.sin(t * 2.3 + i * 0.6)) * (1.1 - i / 30))
                 for i in range(ak820.BANDS)]
        o = self.music_opts
        lit = ak820.render(o["style"], self.grid, o["colors"], 0.2 + 0.7 * beat, bands, (beat, int(t * 2) * 0.37 % 1))
        return {KEY_NAME[i]: tuple(c) for i, c in lit.items()}

    def hit(self, name):
        self.hit_count += 1
        self.hits.append((name, self.phase, self.hit_count))

    def key_pressed(self, name):
        if name == "screen":
            self.tabs.button(SCREEN).setChecked(True)
        elif self.stack.currentIndex() == PAINT:
            self.paint_key(name)
        elif self.stack.currentIndex() == LIGHT:
            self.hit(name)

    # --- settings: "last" is restored on start, profiles are named snapshots of the same state ---
    def get_state(self):
        return dict(mode=self.mode_id(), rainbow=self.color.value() is None, color=hexs(self.color.color),
                    brightness=self.bright.value(), speed=self.speed.value(), direction=self.dir_group.checkedId(),
                    keys={n: hexs(c) for n, c in self.key_colors.items()}, key_brightness=self.key_bright.value(),
                    lighting=self.lighting, image=to_saved(self.image_path), fit=self.fit(), webm_bg=hexs(self.webm_bg),
                    music=dict(style=self.music_style.checkedId(), palette=self.music_pal.checkedId(),
                               colors=[hexs(c) for c in self.music_colors], sensitivity=self.music_sens.value()))

    def set_state(self, st):
        (self.modes.button(st.get("mode", 11)) or self.modes.button(11)).setChecked(True)
        self.color.set(ak820.hexrgb(st.get("color", "#ff0000")), st.get("rainbow", True))
        self.bright.setValue(st.get("brightness", 5))
        self.speed.setValue(st.get("speed", 3))
        self.dir_group.button(1 if st.get("direction") == 1 else 0).setChecked(True)
        self.key_bright.setValue(st.get("key_brightness", 5))
        for n, c in st.get("keys", {}).items():
            if n in self.key_colors:
                self.paint_key(n, ak820.hexrgb(c))
        self.lighting = st.get("lighting", "effect")
        self.fit_group.button(FITS.index(st["fit"]) if st.get("fit") in FITS else 0).setChecked(True)
        self.webm_bg = ak820.hexrgb(st.get("webm_bg", "#000000"))
        self.image_path = from_saved(st.get("image"))
        self.show_preview()
        self.update_effect_controls()
        m = st.get("music", {})
        (self.music_style.button(m.get("style", 0)) or self.music_style.button(0)).setChecked(True)
        (self.music_pal.button(m.get("palette", 0)) or self.music_pal.button(0)).setChecked(True)
        if len(m.get("colors", ())) == 2:
            self.music_colors = [ak820.hexrgb(c) for c in m["colors"]]
        self.music_sens.setValue(m.get("sensitivity", 2))
        self.update_music_opts()

    def persist(self):
        self.cfg["last"] = self.get_state()
        save_config(self.cfg, self.cfg_path)

    def closeEvent(self, e):
        if self.music_stop:
            self.music_stop.set()
        self.persist()
        super().closeEvent(e)

    def fill_profiles(self):
        m = self.profile_menu
        m.clear()
        for name in sorted(self.cfg["profiles"]):
            m.addAction(name, lambda n=name: self.load_profile(n))
        if self.cfg["profiles"]:
            m.addSeparator()
        if self.profile in self.cfg["profiles"]:
            m.addAction(f"Save changes to {self.profile}", lambda: self.save_profile(self.profile))
            m.addAction(f"Delete {self.profile}…", self.delete_profile)
        m.addAction("Save as new profile…", self.save_profile_as)

    def set_profile(self, name):
        self.profile = name
        self.profile_btn.setText((name if len(name) <= 24 else name[:23] + "…").replace("&", "&&") or "Profiles")

    def save_profile_as(self):
        name, ok = QInputDialog.getText(self, "Save profile", "Name of the new profile:")
        name = name.strip()
        if not ok or not name:
            return
        if name in self.cfg["profiles"] and QMessageBox.question(
                self, "Save profile", f"Replace the profile '{name}'?") != QMessageBox.Yes:
            return
        self.save_profile(name)

    def save_profile(self, name):
        self.cfg["profiles"][name] = self.get_state()
        self.persist()
        self.set_profile(name)
        self.say(f"Profile '{name}' saved.")

    def load_profile(self, name):
        self.set_state(self.cfg["profiles"][name])
        self.set_profile(name)
        (self.apply_keys if self.lighting == "keys" else self.apply_effect)()  # screen is not re-sent (slow)

    def delete_profile(self):
        name = self.profile
        if QMessageBox.question(self, "Delete profile", f"Delete profile '{name}'?") == QMessageBox.Yes:
            del self.cfg["profiles"][name]
            self.persist()
            self.set_profile("")
            self.say(f"Profile '{name}' deleted.")

    def pick_color(self, rgb, title):
        c = QColorDialog.getColor(QColor(*rgb), self, title)
        return c.getRgb()[:3] if c.isValid() else None

    # --- device work runs in a thread; results come back through the done/progress signals ---
    def run(self, label, fn):
        if self.busy:
            return self.say("Stop the music first." if self.music_stop else "Still working on the last thing, try again soon.")
        self.busy = True
        self.say(label + "…")
        self.update_action()

        def work():
            try:
                kb = ak820.connect()
                try:
                    fn(kb)
                finally:
                    kb.close()
                msg = label + ": done."
            except ak820.NoPermission as e:
                return self.denied.emit(str(e))
            except (SystemExit, Exception) as e:  # connect exits with a message when the keyboard is missing
                msg = f"Error: {e}"
            self.done.emit(msg)

        threading.Thread(target=work, daemon=True).start()

    def offer_setup(self, msg):
        self.finish(f"Error: {msg}")
        if QMessageBox.question(self, "Keyboard access",
                                "Your user is not allowed to open the keyboard yet.\n\nInstall the udev rule that "
                                "allows it? You will be asked for your password.") != QMessageBox.Yes:
            return
        self.busy = True
        self.say("Setting up keyboard access…")
        self.update_action()

        def work():
            try:
                ak820.setup()
                msg = "Keyboard access set up. Try again (unplug and replug the keyboard if it still fails)."
            except (SystemExit, Exception) as e:
                msg = f"Error: {e}"
            self.done.emit(msg)

        threading.Thread(target=work, daemon=True).start()

    def finish(self, msg):
        self.music_stop = self.live = None
        self.busy = False
        self.bar.hide()
        self.say(msg)
        self.update_action()

    # --- Light ---
    def light_page(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 4, 0, 0)
        h.setSpacing(22)
        self.modes = QButtonGroup(self)
        for title, names in ui.GROUPS:
            g = QGridLayout()
            g.setSpacing(2)
            g.addWidget(QLabel(title, objectName="group"), 0, 0, 1, 2)
            for i, name in enumerate(names):
                b = QPushButton(ui.NICE.get(name, name.title()), objectName="pick", checkable=True,
                                cursor=Qt.PointingHandCursor)
                self.modes.addButton(b, ak820.MODE_BY_NAME[name])
                g.addWidget(b, 1 + i % 5, i // 5)
            g.setRowStretch(6, 1)
            h.addLayout(g)
        self.modes.button(11).setChecked(True)  # vendor default_mode="11"
        self.modes.idToggled.connect(lambda _, on: on and self.update_effect_controls())
        self.color = ui.ColorRow(lambda c: self.pick_color(c, "Effect color"), rainbow=True)
        self.color.set((255, 0, 0), rainbow=True)
        self.bright, self.speed = ui.Level(5, "Brightness"), ui.Level(3, "Speed")
        self.dir_group = self.picks(("Forward", "Backward"))
        page, self.effect_labels = form(("Color", self.color), ("Brightness", self.bright), ("Speed", self.speed),
                                        ("Direction", row(*self.dir_group.buttons(), spacing=2)))
        h.addWidget(page, 1)
        self.update_effect_controls()
        return w

    def mode_id(self):
        return self.modes.checkedId()

    def update_effect_controls(self):
        flags = ak820.MODES[self.mode_id()][1]
        uses = (flags & 0x10, flags & 0x01, flags & 0x02, flags & 0x0C)  # 0x04 horizontal, 0x08 vertical (Scrolling)
        for label, on in zip(self.effect_labels, uses):
            label.setEnabled(bool(on))
        for w, on in ((self.color, uses[0]), (self.bright, uses[1]), (self.speed, uses[2]),
                      *((b, uses[3]) for b in self.dir_group.buttons())):
            w.setEnabled(bool(on))
        names = ("Down", "Up") if flags & 0x08 else ("Right", "Left") if flags & 0x04 else ("Forward", "Backward")
        for b, name in zip(self.dir_group.buttons(), names):
            b.setText(name)
        self.hits = []

    def apply_effect(self):
        mode, flags = self.mode_id(), ak820.MODES[self.mode_id()][1]
        args = (mode, self.color.value() if flags & 0x10 else None, self.bright.value(), self.speed.value(),
                self.dir_group.checkedId())
        self.lighting = "effect"
        name = ak820.MODES[mode][0]
        self.run("Effect " + ui.NICE.get(name, name.title()), lambda kb: kb.set_mode(*args))

    # --- Paint keys ---
    def paint_page(self):
        self.key_colors = {n: (0, 0, 0) for n in ui.KEYS}
        self.brush = ui.ColorRow(lambda c: self.pick_color(c, "Brush color"))
        self.key_bright = ui.Level(5, "Brightness")
        fill, clear = QPushButton("Fill all keys"), QPushButton("Turn all off")
        fill.clicked.connect(lambda: self.paint_all(self.brush.value()))
        clear.clicked.connect(lambda: self.paint_all((0, 0, 0)))
        return form(("Brush", self.brush), ("Brightness", self.key_bright),
                    ("", row(fill, clear, soft("or click and drag over the keys above"))))[0]

    def paint_key(self, name, color=None):
        self.key_colors[name] = tuple(color or self.brush.value())

    def paint_all(self, color):
        for name in self.key_colors:
            self.paint_key(name, color)

    def apply_keys(self):
        colors = {ak820.KEYS[n]: c for n, c in self.key_colors.items()}
        b = self.key_bright.value()
        self.lighting = "keys"
        self.run("Per-key colors", lambda kb: kb.set_keys(colors, b))

    # --- Screen ---
    def screen_page(self):
        self.image_path = None
        self.frames, self.preview_id = [], 0
        self.loader = QThreadPool(self, maxThreadCount=1)
        self.preview_ready.connect(self.set_preview)
        self.preview_timer = QTimer(self, singleShot=True)
        self.preview_timer.timeout.connect(self.next_frame)
        pick = QPushButton("Choose image, GIF or WebM…")
        pick.clicked.connect(self.pick_image)
        self.image_lbl = soft("", textFormat=Qt.PlainText, wordWrap=True)
        self.included = []
        for file, name in INCLUDED:
            path = os.path.join(PICTURES, file)
            b = QPushButton(objectName="thumb", icon=QIcon(QPixmap(path)), iconSize=QSize(44, 44), toolTip=name,
                            accessibleName=name, cursor=Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, path=path: self.use_image(path))
            self.included.append(b)
        self.preview = QLabel(objectName="preview", alignment=Qt.AlignCenter)
        self.preview.setFixedSize(184, 184)
        self.fit_group = self.picks(("Crop to fill", "Fit with borders"))
        self.fit_group.buttonClicked.connect(lambda _: self.show_preview())
        self.webm_bg = (0, 0, 0)
        self.bg_btn = ui.Swatch(self.webm_bg, "WebM background", checkable=False)
        self.bg_btn.clicked.connect(self.pick_background)
        self.bg_label = QLabel("Background")
        pick_row = row(pick, spacing=12)
        pick_row.insertWidget(1, self.image_lbl, 10)
        page, _ = form(("Picture", pick_row), ("Included", row(*self.included, spacing=4)),
                       ("Fit", row(*self.fit_group.buttons(), self.bg_label, self.bg_btn, spacing=2)))
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 4, 0, 0)
        h.setSpacing(22)
        h.addWidget(self.preview, 0, Qt.AlignTop)
        h.addWidget(page, 1)
        return w

    def fit(self):
        return FITS[self.fit_group.checkedId()]

    def pick_image(self):
        p, _ = QFileDialog.getOpenFileName(
            self, "Choose image, GIF or WebM", "" if to_saved(self.image_path) != self.image_path
            else os.path.dirname(self.image_path or ""),
            "Screen files (*.gif *.png *.jpg *.jpeg *.bmp *.webp *.webm);;All files (*)")
        if p:
            self.use_image(p)

    def use_image(self, path):
        self.image_path = path
        self.show_preview()

    def pick_background(self):
        color = self.pick_color(self.webm_bg, "WebM background")
        if color:
            self.webm_bg = color
            self.show_preview()

    def show_preview(self):
        self.preview_id += 1
        self.loader.clear()
        self.preview_timer.stop()
        self.frames = []
        self.update_action()
        self.preview.clear()
        self.board.show_picture(None)
        webm = (self.image_path or "").lower().endswith(".webm")
        self.bg_label.setVisible(webm)
        self.bg_btn.setVisible(webm)
        self.bg_btn.set_rgb(self.webm_bg)
        if not self.image_path:
            return self.image_lbl.setText("")
        if not self.busy:
            self.say("")
        self.image_lbl.setText("Loading…")
        seq, path, fit = self.preview_id, self.image_path, self.fit()
        bg = self.webm_bg if webm else (0, 0, 0)

        def load():
            try:
                frames = ak820.load_frames(path, fit, bg)
            except Exception as e:
                return self.preview_ready.emit(seq, [], str(e))
            self.preview_ready.emit(seq, frames, "")

        self.loader.start(load)

    def set_preview(self, seq, frames, error):
        if seq != self.preview_id:  # the user picked another file or changed the fit while decoding
            return
        if not frames:
            self.image_path = None
            self.say(f"Can't open image: {error}")
            return self.show_preview()
        self.frames = frames[:ak820.MAX_FRAMES]
        self.frame_index = 0
        info = "1 frame" if len(frames) == 1 else f"{len(frames)} frames"
        if len(frames) > ak820.MAX_FRAMES:
            info = f"Only the first {ak820.MAX_FRAMES} frames will be sent"
        self.image_lbl.setText(f"{os.path.basename(self.image_path)}, {info}")
        self.update_action()
        self.next_frame()

    def next_frame(self):
        self.preview_timer.stop()
        if not self.frames or not self.preview.isVisibleTo(self.stack):
            return
        data, ms = self.frames[self.frame_index]
        img = QImage(data, ak820.W, ak820.H, ak820.W * 2, QImage.Format_RGB16)
        pixmap = QPixmap.fromImage(img.copy())
        self.preview.setPixmap(pixmap.scaled(self.preview.size()))
        self.board.show_picture(pixmap)
        if len(self.frames) > 1:
            self.frame_index = (self.frame_index + 1) % len(self.frames)
            self.preview_timer.start(max(2, min(ms, 510)))

    def apply_screen(self):
        frames = self.frames
        if not frames:
            return

        def job(kb):
            blob = ak820.screen_blob(frames)
            kb.upload_screen(blob, lambda i, n: self.progress.emit(int(100 * i / n)))
        self.run("Screen upload", job)

    def show_progress(self, percent):
        self.bar.setValue(percent)
        self.bar.setVisible(self.busy)

    # --- Clock ---
    def sync_clock(self):
        self.run("Clock", lambda kb: kb.sync_time())

    # --- Music ---
    def music_page(self):
        self.music_style = self.picks([s.title() for s in ak820.STYLES])
        self.music_pal = self.picks(("Classic", "Rainbow", "Two colors"))
        self.music_colors = [(0, 255, 255), (255, 0, 255)]
        self.music_swatches = [ui.Swatch(c, n, checkable=False) for c, n in zip(self.music_colors, ("From", "To"))]
        for i, b in enumerate(self.music_swatches):
            b.clicked.connect(lambda _=False, i=i: self.pick_music_color(i))
        self.music_sens = ui.Level(2, "Sensitivity")
        page, _ = form(("Style", row(*self.music_style.buttons(), spacing=2)),
                       ("Colors", row(*self.music_pal.buttons(), *self.music_swatches, spacing=2)),
                       ("Sensitivity", self.music_sens),
                       ("", soft("The keys follow whatever this computer is playing. Your light comes back when you stop.",
                                 wordWrap=True)))
        self.music_style.idToggled.connect(self.update_music_opts)
        self.music_pal.idToggled.connect(self.update_music_opts)
        self.music_sens.valueChanged.connect(self.update_music_opts)
        self.update_music_opts()
        return page

    def update_music_opts(self, *_):
        pal = self.music_pal.checkedId()
        for b, c in zip(self.music_swatches, self.music_colors):
            b.set_rgb(c)
            b.setVisible(pal == 2)
        # replaced whole, so the music thread always reads a consistent dict
        self.music_opts = dict(style=ak820.STYLES[self.music_style.checkedId()],
                               gain=(self.music_sens.value() + 1) / 3,  # level 0..5 -> 0.33..2
                               colors=(None, "rainbow", tuple(self.music_colors))[pal])

    def pick_music_color(self, i):
        c = self.pick_color(self.music_colors[i], "Music color")
        if c:
            self.music_colors[i] = c
            self.update_music_opts()

    def toggle_music(self):
        if self.music_stop:
            return self.music_stop.set()
        if self.busy:
            return
        stop = self.music_stop = threading.Event()
        self.live = None

        def job(kb):
            send = kb.live

            def live(colors):  # the drawing shows the same frames the keyboard gets
                self.live = colors
                send(colors)
            kb.live = live
            ak820.music(kb, lambda: self.music_opts, stop.is_set)
        self.run("Music", job)


def selftest():
    """Settings survive close + reopen, bad inputs don't crash (temp config, no keyboard, no window)."""
    import tempfile
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication.instance() or QApplication([])
    broken, sys.excepthook = [], lambda *e: broken.append(e) or sys.__excepthook__(*e)  # Qt swallows errors in slots
    ak820.connection = lambda: "cable"  # not whatever is plugged in while testing
    d = tempfile.mkdtemp()
    path = os.path.join(d, "config.json")
    a = App(path)
    a.modes.button(10).setChecked(True); a.color.set((1, 2, 3))
    a.dir_group.button(1).setChecked(True)
    a.brush.set((9, 8, 7)); a.tabs.button(PAINT).setChecked(True); a.key_pressed("w"); a.lighting = "keys"
    a.webm_bg = (32, 48, 64)
    a.music_style.button(2).setChecked(True); a.music_pal.button(2).setChecked(True)
    a.music_colors = [(1, 1, 1), (2, 2, 2)]; a.music_sens.setValue(4); a.update_music_opts()
    assert a.key_colors["w"] == (9, 8, 7) and a.color.value() == (1, 2, 3)
    assert a.music_opts == dict(style="spectrum", gain=5 / 3, colors=((1, 1, 1), (2, 2, 2)))
    a.save_profile("night")
    st = a.get_state()
    a.close()
    b = App(path)
    assert b.get_state() == st and b.cfg["profiles"]["night"] == st, (b.get_state(), st)
    # stale or hand-edited state: unknown mode, key and fit, image file gone
    b.set_state(dict(mode=99, keys={"bogus": "#ffffff"}, fit="zoom", image=os.path.join(d, "gone.gif")))
    assert (b.mode_id(), b.fit(), b.image_path) == (11, "crop", None)
    # a file that is not an image
    b.image_path = path
    b.show_preview()
    b.tabs.button(SCREEN).setChecked(True)
    send = b.go
    b.update_link()  # what the timer does every 2 s: must not enable Send while the preview loads
    assert not send.isEnabled()
    assert b.loader.waitForDone(5000)
    app.processEvents()
    assert b.image_path is None and b.msg.text().startswith("Can't open image")
    # the included pictures open, fit the screen as they are, and are saved without this run's folder
    for button, (file, _) in zip(b.included, INCLUDED):
        button.click()
        assert b.loader.waitForDone(5000)
        app.processEvents()
        assert b.frames and b.get_state()["image"] == "included:" + file, file
        b.set_state(b.get_state())
        assert b.image_path == os.path.join(PICTURES, file)
    assert from_saved("included:../ak820.py") is None
    # A stale decode must not replace the new selection. Upload the exact preview, even if the file changes.
    from PIL import Image
    b.image_path = os.path.join(d, "test.gif")
    Image.new("RGB", (4, 4), "red").save(b.image_path, save_all=True, duration=100,
                                        append_images=[Image.new("RGB", (4, 4), "blue")])
    b.show_preview()
    assert b.loader.waitForDone(5000)
    app.processEvents()
    b.set_preview(b.preview_id - 1, [], "stale")
    assert len(b.frames) == 2 and b.preview_timer.isActive() and not b.preview.pixmap().isNull()
    os.remove(b.image_path)
    from types import SimpleNamespace
    sent = []
    b.run = lambda label, job: job(SimpleNamespace(upload_screen=lambda data, cb: sent.append(data)))
    send.click()
    del b.run
    assert sent == [ak820.screen_blob(b.frames)]
    b.tabs.button(LIGHT).setChecked(True)
    assert not b.preview_timer.isActive()
    # keyboard missing: the error is shown and the app is not stuck busy
    real, ak820.connect = ak820.connect, lambda: sys.exit("AK820 not found")
    try:
        b.run("Clock", lambda kb: None)
        while b.busy:
            app.processEvents()
    finally:
        ak820.connect = real
    assert b.msg.text() == "Error: AK820 not found", b.msg.text()
    # no permission: setup is offered; declining leaves the error shown, accepting runs ak820.setup
    def denied():
        raise ak820.NoPermission("no permission to open /dev/hidraw7")
    asked, ran = [], []
    real_q, real_setup = QMessageBox.question, ak820.setup
    ak820.connect, ak820.setup = denied, lambda: ran.append(1)
    try:
        for n, answer in enumerate((QMessageBox.No, QMessageBox.Yes), 1):
            QMessageBox.question = lambda *a, answer=answer: asked.append(1) or answer
            b.run("Clock", lambda kb: None)
            while len(asked) < n or b.busy:
                app.processEvents()
    finally:
        ak820.connect, ak820.setup, QMessageBox.question = real, real_setup, real_q
    assert asked == [1, 1] and ran == [1], (asked, ran)
    assert b.msg.text().startswith("Keyboard access set up"), b.msg.text()
    # music: Start runs until Stop, then the button and busy flag reset
    def fake_music(kb, opts, stop):
        assert opts()["style"] in ak820.STYLES
        kb.live({1: (7, 7, 7)})
        while not stop():
            threading.Event().wait(0.01)
    real_music = ak820.music
    ak820.connect = lambda: type("Kbd", (), dict(close=lambda self: None, live=lambda self, c: sent.append(c)))()
    ak820.music = fake_music
    try:
        btn = b.go
        b.tabs.button(MUSIC).setChecked(True)
        btn.click()
        assert btn.text() == "Stop" and b.busy
        while not b.live:
            app.processEvents()
        assert b.light_now() == {"esc": (7, 7, 7)} and sent[-1] == {1: (7, 7, 7)}  # drawn and sent alike
        b.tabs.button(LIGHT).setChecked(True)  # nothing else can be applied meanwhile
        assert not btn.isEnabled() and b.why.text()
        b.tabs.button(MUSIC).setChecked(True)
        ak820.connection = lambda: "dongle"  # cable pulled while music runs: Stop still works
        b.update_link()
        assert btn.isEnabled()
        btn.click()
        while b.busy:
            app.processEvents()
        assert btn.text() == "Start" and b.msg.text() == "Music: done."
    finally:
        ak820.connect, ak820.music = real, real_music
    b.frames, b.frame_index = [(bytes(ak820.W * ak820.H * 2), 100)], 0  # a loaded preview
    # through the dongle only effects and the clock can be sent; the cable brings the rest back
    # (keys, screen, music)
    for link, text, on in (("dongle", "2.4 GHz dongle", (False, False, False)), ("web", "USB cable", (False, True, True)),
                           (None, "Not connected", (True, True, True)), ("cable", "USB cable", (True, True, True))):
        ak820.connection = lambda link=link: link
        b.update_link()
        assert b.link.text() == text
        enabled = []
        for tab in (LIGHT, PAINT, SCREEN, MUSIC):
            b.tabs.button(tab).setChecked(True)
            enabled.append(b.go.isEnabled())
            assert b.go.isEnabled() or b.why.text()
        assert enabled == [True, *on], (link, enabled)
    # every effect is on the page and can be drawn; so can every music style
    assert sorted(b.modes.id(x) for x in b.modes.buttons()) == sorted(ak820.MODES)
    b.tabs.button(LIGHT).setChecked(True)
    for x in b.modes.buttons():
        x.click()
        b.hit("g")
        b.phase += 0.1
        lit = b.light_now()
        assert set(lit) == set(ak820.KEYS) and all(0 <= v <= 255 for c in lit.values() for v in c), x.text()
        assert (max(map(max, lit.values())) > 0) == (x.text() != "Off"), x.text()
    b.tabs.button(MUSIC).setChecked(True)
    for x in b.music_style.buttons():
        x.click()
        assert set(b.light_now()) == set(ak820.KEYS)
    # the drawing: each key is where the mouse finds it
    b.resize(b.minimumSizeHint())
    b.show()
    b.board.grab()
    for n, r in ui.KEYS.items():
        assert b.board.at(b.board.rect_of(r).center()) == n
    # another color: cancelling keeps what was chosen
    b.color.set((255, 0, 0), rainbow=True)
    for answer, want in ((None, None), ((1, 2, 3), (1, 2, 3))):
        b.color.pick = lambda c, answer=answer: answer
        b.color.other.click()
        assert b.color.value() == want, (b.color.value(), want)
    # profile menu: load, save changes, delete
    b.set_profile("night")
    b.fill_profiles()
    assert len([x for x in b.profile_menu.actions() if not x.isSeparator()]) == 4
    b.close()
    # a corrupted config is kept aside and the app starts with defaults
    with open(path, "w") as f:
        f.write("{not json")
    c = App(path)
    assert os.path.exists(path + ".bad") and c.cfg["profiles"] == {}
    c.close()
    # bad values in the saved state are skipped instead of stopping the app from opening
    save_config(dict(profiles={}, last=dict(color="red", mode=None)), path)
    c = App(path)
    assert c.msg.text().startswith("Ignored saved settings"), c.msg.text()
    c.close()
    # valid JSON of the wrong shape is kept aside like a broken file
    with open(path, "w") as f:
        f.write("[]")
    c = App(path)
    assert c.cfg["profiles"] == {}
    c.close()
    save_config(dict(profiles=None), path)
    App(path).close()
    # X11 WM_CLASS comes from the application name; must match StartupWMClass in ak820.desktop
    assert app.applicationName() == "ak820", app.applicationName()
    assert not broken
    print("gui selftest ok")


def main():
    if sys.argv[1:] == ["selftest"]:
        sys.exit(selftest())
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(os.path.join(os.path.dirname(os.path.realpath(__file__)), "ak820.png")))
    w = App()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
