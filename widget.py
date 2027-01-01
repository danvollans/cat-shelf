#!/usr/bin/env python3
"""The cat as a desktop widget: it lives on one or two shelves on top of your windows, with nothing behind it.

For Windows and Mac. Clicks go through it to whatever is underneath. All settings are in the menu of the
cat's head next to the clock (Windows) or in the menu bar (Mac), and are kept in widget.json.

    widget.bat              Windows: installs what it needs the first time, then starts it
    ./widget.command        the same on a Mac

That also makes an app, "Cat Shelf", in Applications or the Start menu. Opening it while the cat is there shows the menu.

The animals themselves come from cat_shelf.py, and voice control from voice.py.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("CAT_SHELF_DATA") or HERE)       # as in cat_shelf.py
LOG = DATA / "widget.log"
if sys.stdout is None:                      # started without a window for messages, as widget.bat does
    sys.stdout = sys.stderr = open(LOG, "w", encoding="utf-8", buffering=1)
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ["SDL_VIDEODRIVER"] = "dummy"     # pygame only paints here; Qt shows the result

import pygame
from PySide6.QtCore import QEvent, QLockFile, QPoint, QPointF, QRect, QRectF, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QColor, QFont, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QMessageBox, QPushButton, QSystemTrayIcon, QWidget

import cat_shelf
import characters
import get_pictures
import voice
import widget_app

CONFIG = DATA / "widget.json"
MAC, WINDOWS = sys.platform == "darwin", sys.platform == "win32"
CHARACTERS = {"normal": "Black cat", "cartoon": "Cartoon cat", "goblin": "Goblin"}
SIZES = {"Small": 0.11, "Medium": 0.16, "Large": 0.23}      # nose to rump, in heights of the screen
LEAST, MOST = 0.06, 0.40
SHORTEST = 2 * cat_shelf.PAWS       # a shelf must hold all four paws
DEFAULTS = {
    "character": "normal", "inverted": False, "shelves": 2, "voice": False, "yarn": False,
    "size": SIZES["Medium"], "in_front": True, "screen": "",
    # Each shelf: its middle, in parts of the screen with y pointing down, and its length in cat lengths.
    "one": [[0.80, 0.90, 2.4]],
    "two": [[0.67, 0.90, 1.7], [0.86, 0.66, 1.7]],
}


# ---- settings ---------------------------------------------------------------
def load(path=CONFIG):
    """The saved settings. Anything odd in the file is left out, so that the widget always starts."""
    out = json.loads(json.dumps(DEFAULTS))
    try:
        mine = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return out
    except (OSError, ValueError) as e:
        print(f"{path.name} can't be read, so the usual settings are used: {e}")
        return out
    number = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    shelf = lambda v: isinstance(v, list) and len(v) == 3 and all(map(number, v)) and v[2] >= SHORTEST
    good = {"character": lambda v: v in tuple(everyone()), "shelves": lambda v: v in (1, 2) and number(v),
            "size": lambda v: number(v) and LEAST <= v <= MOST, "screen": lambda v: isinstance(v, str),
            "one": lambda v: isinstance(v, list) and len(v) == 1 and all(map(shelf, v)),
            "two": lambda v: isinstance(v, list) and len(v) == 2 and all(map(shelf, v))}
    for key, value in mine.items() if isinstance(mine, dict) else ():
        if key in DEFAULTS:
            if good.get(key, lambda v: isinstance(v, bool))(value):
                out[key] = value
            else:
                print(f"{path.name}: {key} makes no sense, so the usual one is used")
    return out


def everyone():
    """Who can be shown, with their names for the menu: the program's own, and the modules in characters/."""
    return {**CHARACTERS, **{mode: characters.title(folder) for mode, folder in characters.find().items()}}


def places(settings, area):
    """Where the shelves in use are on a screen: [left, y, right] in its own points, all of it in sight."""
    size, out = settings["size"] * area.height(), []
    for x, y, long in settings["one" if settings["shelves"] == 1 else "two"]:
        half = min(long * size, 0.98 * area.width()) / 2
        x = area.x() + cat_shelf.clamp(x * area.width(), half, area.width() - half)
        y = area.y() + cat_shelf.clamp(y * area.height(), min(1.4 * size, 0.7 * area.height()), area.height() - 0.45 * size)
        out.append([x - half, y, x + half])
    return out


# ---- the picture ------------------------------------------------------------
class Glass(cat_shelf.App):
    """cat_shelf's picture, painted on glass: only the shelves and who lives on them, no wall."""

    def __init__(self, size, shelves, cat, frames, seconds, yarn, tick):
        """size: of the picture, in pixels; shelves: [left, y, right] in the same; cat: its length."""
        w, h = size
        self.pixels = bytearray(4 * w * h)              # shared by pygame, which paints, and Qt, which shows
        self.image = QImage(self.pixels, w, h, 4 * w, QImage.Format.Format_ARGB32_Premultiplied)
        self.tick, self.changed, self.shown, self.geared = tick, [], None, False
        self.wall = {"shelves": [[[a / w, y / h], [b / w, y / h]] for a, y, b in shelves], "cat_size": cat / w}
        super().__init__(pygame.image.frombuffer(self.pixels, size, "BGRA"), config=self, frames=frames,
                         project=True, yarn=yarn, seconds=seconds)

    # In place of a setup file on disk: where the shelves are, and yarn near the end of the last one.
    def exists(self):
        return True

    def read_text(self):
        (ax, ay), (bx, _) = self.wall["shelves"][-1]
        return json.dumps({**self.wall, "ball": {"pos": [cat_shelf.lerp(ax, bx, 0.92), ay], "size": 0.19}})

    def make_light(self):
        self.light = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        self.light.set_alpha(None)                      # copied as it is: empty places wipe out what was there

    def loading(self, part):
        self.tick(part)

    def paint_shelves(self):
        back = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        for img, _, scale, lean, x, y, _ in self.shelf_parts():
            cat_shelf.put(back, img, scale, lean, x, y)
        if self.cat.ball:
            back.blit(*cat_shelf.yarn_picture(self.ball_ring()))
        back = back.premul_alpha()
        back.set_alpha(None)
        return back

    def set_mode(self, mode):
        super().set_mode(mode)
        self.changed, self.shown = [self.screen.get_rect()], None

    def stamp(self, img, at):
        see_through = img.get_alpha()
        img = img.premul_alpha()
        if see_through is not None and see_through < 255:
            img.set_alpha(None)
            img.fill((see_through,) * 4, special_flags=pygame.BLEND_RGBA_MULT)
        self.screen.blit(img, at, special_flags=pygame.BLEND_PREMULTIPLIED)

    def draw_play(self):
        """Paint only when something moved: this runs all day next to other work."""
        c = self.cat
        now = (c.frame, c.right, c.x, c.y, c.tilt, getattr(c, "seen", True), getattr(c, "cut", None),
               [(g["x"], g["clip"], g["i"]) for g in getattr(c, "portals", ())])
        if now != self.shown or c.called or c.mood or self.sign or self.gear() or self.geared:
            self.geared = bool(self.gear())
            before = self.dirty
            super().draw_play()
            self.changed += before + self.dirty
            self.shown = now

    def picture_on(self):
        super().picture_on()
        self.changed, self.shown = [self.screen.get_rect()], None

    def picture_off(self):
        super().picture_off()
        self.changed, self.shown = [self.screen.get_rect()], None

    def sleep(self, dt):
        """After "shut down": fade away, and stay away until "start up"."""
        if self.fade:
            left, picture = self.fade
            left = max(0.0, left - dt)
            picture.set_alpha(None)
            self.screen.blit(picture, (0, 0))
            self.screen.fill((round(255 * left),) * 4, special_flags=pygame.BLEND_RGBA_MULT)
            self.fade = (left, picture) if left else None
            self.changed = [self.screen.get_rect()]


# ---- windows ----------------------------------------------------------------
def float_on_mac(window, in_front):
    """Show it on every desktop of a Mac, in front of the other windows or behind them. Qt alone keeps it in front."""
    if not MAC or QApplication.platformName() != "cocoa":
        return
    import ctypes
    objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
    objc.sel_registerName.restype, objc.sel_registerName.argtypes = ctypes.c_void_p, [ctypes.c_char_p]

    def send(to, what, *args, back=ctypes.c_void_p):
        kinds = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_long] * len(args)
        return ctypes.CFUNCTYPE(back, *kinds)(("objc_msgSend", objc))(to, objc.sel_registerName(what), *args)
    ours = send(int(window.winId()), b"window")
    send(ours, b"setLevel:", 3 if in_front else -1, back=None)      # other windows are at 0, the desktop is far below
    # canJoinAllSpaces, stationary, ignoresCycle, fullScreenAuxiliary
    send(ours, b"setCollectionBehavior:", 1 | 16 | 64 | (256 if in_front else 0), back=None)


def leave_the_dock():
    """A widget needs no icon in the Dock of a Mac. Returns what makes it the active app, which a menu needs."""
    if not MAC or QApplication.platformName() != "cocoa":
        return
    import ctypes
    objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
    objc.objc_getClass.restype, objc.objc_getClass.argtypes = ctypes.c_void_p, [ctypes.c_char_p]
    objc.sel_registerName.restype, objc.sel_registerName.argtypes = ctypes.c_void_p, [ctypes.c_char_p]
    call = lambda back, *kinds: ctypes.CFUNCTYPE(back, ctypes.c_void_p, ctypes.c_void_p, *kinds)(("objc_msgSend", objc))
    app = call(ctypes.c_void_p)(objc.objc_getClass(b"NSApplication"), objc.sel_registerName(b"sharedApplication"))
    call(ctypes.c_bool, ctypes.c_long)(app, objc.sel_registerName(b"setActivationPolicy:"), 1)
    return lambda: call(None, ctypes.c_bool)(app, objc.sel_registerName(b"activateIgnoringOtherApps:"), True)


def answer_the_mac(opened, close):
    """For the finished Mac app: opened() when it is opened again, because macOS then tells the one that runs instead
    of starting a second one, and close() when it must quit. Qt alone answers "not now" to that, which stops a log-out."""
    if not (MAC and voice.PACKED) or QApplication.platformName() != "cocoa":
        return
    import ctypes
    objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
    for name in ("objc_getClass", "sel_registerName"):
        getattr(objc, name).restype, getattr(objc, name).argtypes = ctypes.c_void_p, [ctypes.c_char_p]
    objc.object_getClass.restype, objc.object_getClass.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
    ask = lambda to, what: ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(("objc_msgSend", objc))(
        to, objc.sel_registerName(what))
    delegate = ask(ask(objc.objc_getClass(b"NSApplication"), b"sharedApplication"), b"delegate")

    def reopen(*_):
        QTimer.singleShot(0, opened)
        return False

    def terminate(*_):
        try:
            close()
        finally:
            sys.stdout.flush()
            os._exit(0)                                 # the settings are saved at every change, so nothing is lost
    answer_the_mac.keep = []                            # Python must not throw these away
    for name, do, back, more, signature in (
            (b"applicationShouldHandleReopen:hasVisibleWindows:", reopen, ctypes.c_bool, [ctypes.c_bool], b"B@:@B"),
            (b"applicationShouldTerminate:", terminate, ctypes.c_ulong, [], b"Q@:@")):
        method = ctypes.CFUNCTYPE(back, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, *more)(do)
        answer_the_mac.keep.append(method)
        objc.class_replaceMethod.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p]
        objc.class_replaceMethod(objc.object_getClass(delegate), objc.sel_registerName(name),
                                 ctypes.cast(method, ctypes.c_void_p), signature)


class Overlay(QWidget):
    """The window the cat is seen in. It has no frame, no background, and lets every click through."""

    def __init__(self, in_front):
        layer = Qt.WindowType.WindowStaysOnTopHint if in_front else Qt.WindowType.WindowStaysOnBottomHint
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | layer |
                         Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus |
                         Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setWindowTitle("Cat widget")
        self.glass, self.part = None, 0.0           # part: how much of the pictures has been read

    def paintEvent(self, event):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        if self.glass:
            p.drawImage(QRectF(self.rect()), self.glass.image)
            return
        p.fillRect(self.rect(), Qt.GlobalColor.transparent)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bar = QRectF(self.width() / 2 - 60, self.height() / 2, 120, 8)      # it takes a few seconds
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 110))
        p.drawRoundedRect(bar, 4, 4)
        p.setBrush(QColor(255, 255, 255, 230))
        p.drawRoundedRect(QRectF(bar.x(), bar.y(), max(8, bar.width() * self.part), 8), 4, 4)

    def refresh(self):
        """Show the parts of the picture that changed."""
        k = self.glass.w / self.width()
        for r in self.glass.changed:
            self.update(QRect(QPoint(math.floor(r.x / k) - 1, math.floor(r.y / k) - 1),
                              QPoint(math.ceil(r.right / k) + 1, math.ceil(r.bottom / k) + 1)))
        self.glass.changed = []


class Arranger(QWidget):
    """Covers the screen for a moment, to drag the shelves where you want them."""
    HELP = ("Drag a shelf to move it, or one of its ends to make it longer or shorter.\n"
            "Turn the mouse wheel to change the size of the cat.")

    def __init__(self, settings, screen, done):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Move the shelves")
        self.setMouseTracking(True)
        self.setGeometry(screen.availableGeometry())
        self.settings, self.done, self.held = settings, done, None
        self.wood = QPixmap(str(cat_shelf.SHELF / "board.png"))
        self.button = QPushButton("Done", self)
        self.button.setStyleSheet("QPushButton { font-size: 16px; padding: 8px 28px; border-radius: 8px;"
                                  " background: #ffffff; color: #30283a; } QPushButton:hover { background: #e8dcff; }")
        self.button.clicked.connect(self.close)
        self.button.adjustSize()

    def shelves(self):
        return self.settings["one" if self.settings["shelves"] == 1 else "two"]

    def cat(self):
        return self.settings["size"] * self.height()

    def showEvent(self, event):
        self.activateWindow()
        self.button.move((self.width() - self.button.width()) // 2, round(0.07 * self.height()) + 64)

    def closeEvent(self, event):
        # Keep what is really on the screen, also when a shelf was dragged past the edge.
        area = QRect(0, 0, self.width(), self.height())
        for shelf, (a, y, b) in zip(self.shelves(), places(self.settings, area)):
            shelf[:] = [round((a + b) / 2 / self.width(), 4), round(y / self.height(), 4), round((b - a) / self.cat(), 3)]
        super().closeEvent(event)
        self.done()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.close()

    def find(self, spot):
        """What is under the mouse: (shelf number, "left", "right" or "all")."""
        for i, (a, y, b) in reversed(list(enumerate(places(self.settings, self.rect())))):
            if math.dist((spot.x(), spot.y()), (a, y)) < 16:
                return i, "left"
            if math.dist((spot.x(), spot.y()), (b, y)) < 16:
                return i, "right"
            if a <= spot.x() <= b and y - self.cat() <= spot.y() <= y + 0.4 * self.cat():
                return i, "all"

    def mousePressEvent(self, event):
        found = self.find(event.position())
        if found and event.button() == Qt.MouseButton.LeftButton:
            a, y, b = places(self.settings, self.rect())[found[0]]
            self.held = *found, a, y, b, event.position()

    def mouseReleaseEvent(self, event):
        self.held = None

    def mouseMoveEvent(self, event):
        if not self.held:
            found = self.find(event.position())
            self.setCursor(Qt.CursorShape.ArrowCursor if not found else Qt.CursorShape.SizeAllCursor
                           if found[1] == "all" else Qt.CursorShape.SizeHorCursor)
            return
        i, what, a, y, b, start = self.held
        move, least = event.position() - start, SHORTEST * self.cat()
        if what == "left":
            a = max(0, min(a + move.x(), b - least))
        elif what == "right":
            b = min(self.width(), max(b + move.x(), a + least))
        else:
            a, y, b = a + move.x(), y + move.y(), b + move.x()
        self.shelves()[i][:] = [(a + b) / 2 / self.width(), y / self.height(), (b - a) / self.cat()]
        self.update()

    def wheelEvent(self, event):
        turn = event.angleDelta().y() or event.angleDelta().x()
        self.settings["size"] = round(cat_shelf.clamp(self.settings["size"] * 1.0006 ** turn, LEAST, MOST), 4)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(24, 18, 34, 150))
        font = QFont(self.font())
        font.setPixelSize(18)
        p.setFont(font)
        p.setPen(QColor("white"))
        p.drawText(QRectF(0, 0.07 * self.height(), self.width(), 56), Qt.AlignmentFlag.AlignHCenter, self.HELP)
        cat = self.cat()
        for a, y, b in places(self.settings, self.rect()):
            thick = max(6, 0.06 * cat)
            p.drawPixmap(QRectF(a, y, b - a, thick), self.wood, QRectF(0, 0, min(self.wood.width(), (b - a) / thick * self.wood.height()), self.wood.height()))
            p.setPen(QPen(QColor(255, 255, 255, 170), 2, Qt.PenStyle.DashLine))     # as large as a sitting cat
            p.setBrush(QColor(255, 255, 255, 30))
            p.drawRoundedRect(QRectF((a + b) / 2 - 0.3 * cat, y - cat, 0.6 * cat, cat), 8, 8)
            p.setPen(QPen(QColor("#dc005a"), 3))
            p.setBrush(QColor("white"))
            for x in (a, b):
                p.drawEllipse(QPointF(x, y), 9, 9)


def head():
    """The outline of the cat's head, on a sheet of 64 by 64."""
    shape = QPainterPath()
    shape.addEllipse(QRectF(8, 18, 48, 40))
    for flip in (lambda x: x, lambda x: 64 - x):
        ear = QPainterPath(QPointF(flip(9), 36))
        ear.lineTo(flip(11), 5)
        ear.lineTo(flip(33), 22)
        ear.closeSubpath()
        shape = shape.united(ear)
    for x in (18, 36):
        eye = QPainterPath()
        eye.addEllipse(QRectF(x, 32, 10, 12))
        shape = shape.subtracted(eye)
    return shape


def tray_icon():
    """The head for the menu bar or the corner next to the clock."""
    img = QPixmap(64, 64)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if not MAC:                                         # a rim shows it on a taskbar of any colour
        p.setPen(QPen(QColor("white"), 5))
        p.drawPath(head())
    p.setPen(Qt.PenStyle.NoPen)
    p.fillPath(head(), QColor("#1c1822"))
    p.end()
    icon = QIcon(img)
    icon.setIsMask(MAC)                                 # a Mac colours it to go with its menu bar
    return icon


def app_icon(path):
    """The app's own picture, as a file: the head on a lilac tile."""
    size = 256 if path.suffix == ".ico" else 1024
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 100, size / 100)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#cdbce2"))
    p.drawRoundedRect(QRectF(10, 10, 80, 80), 18, 18)
    p.translate(21, 19)
    p.scale(0.9, 0.9)
    p.setBrush(QColor("#bfe05a"))                       # shows through the eyes
    p.drawRect(QRectF(17, 31, 30, 14))
    p.fillPath(head(), QColor("#1c1822"))
    p.end()
    if not img.save(str(path)):
        raise OSError(f"{path} could not be written")


# ---- all of it together -----------------------------------------------------
class App(QApplication):
    def event(self, e):
        """On a Mac, Qt may refuse to quit while it thinks a window is open. This would also hold up logging out."""
        if e.type() == QEvent.Type.Quit:
            e.accept()
            self.exit(0)
            return True
        return super().event(e)


class Widget:
    def __init__(self, app, settings, save=True):
        self.app, self.settings, self.save_them = app, settings, save
        self.overlay = self.arranger = self.ears = self.ears_for = self.installing = self.fetching = None
        self.frames, self.frames_from, self.busy, self.again = None, None, False, False
        self.tray = QSystemTrayIcon(tray_icon())
        self.tray.setToolTip("Cat widget")
        self.menu = QMenu()
        self.menu.aboutToShow.connect(self.fill_menu)
        self.fill_menu()
        self.tray.setContextMenu(self.menu)
        self.tray.show()
        self.timer = QTimer()
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.step)
        self.later = QTimer()                           # screens change in bursts: wait until it is over
        self.later.setSingleShot(True)
        self.later.timeout.connect(self.rebuild)
        app.primaryScreenChanged.connect(self.screens_changed)
        app.screenAdded.connect(self.screens_changed)
        app.screenRemoved.connect(self.screens_changed)
        app.aboutToQuit.connect(self.close)
        self.watched, self.come_forward, self.warned = [], None, False

    # -- settings --
    def save(self):
        if self.save_them:
            try:
                CONFIG.write_text(json.dumps(self.settings, indent=2), encoding="utf-8")
            except OSError as e:
                print(f"The settings could not be saved: {e}")

    def change(self, **new):
        self.settings.update(new)
        self.save()
        self.rebuild()

    def fill_menu(self):
        """Made anew each time it opens, so that it always shows how things are."""
        s, menu = self.settings, self.menu
        menu.clear()

        def choice(where, text, on, do, enabled=True, group=None):
            action = QAction(text, where)
            action.setCheckable(True)
            action.setChecked(on)
            action.setEnabled(enabled)
            if group:
                group.addAction(action)
            action.triggered.connect(lambda checked: do(checked))
            where.addAction(action)

        def submenu(title, items):
            sub = menu.addMenu(title)
            group = QActionGroup(sub)
            for text, on, do in items:
                choice(sub, text, on, lambda _, do=do: do(), group=group)
            return sub
        who = submenu("Character", [(name, s["character"] == key, lambda key=key: self.change(character=key))
                              for key, name in everyone().items()])
        who.addSeparator()
        who.addAction("Load a module...").triggered.connect(self.choose_module)
        submenu("Shelves", [("One", s["shelves"] == 1, lambda: self.change(shelves=1)),
                            ("Two", s["shelves"] == 2, lambda: self.change(shelves=2))])
        submenu("Size", [(name, abs(s["size"] - size) < 0.005, lambda size=size: self.change(size=size))
                         for name, size in SIZES.items()])
        if len(self.app.screens()) > 1:
            submenu("Screen", [(x.name(), x is self.screen(), lambda x=x: self.change(screen=x.name())) for x in self.app.screens()])
        menu.addAction("Move the shelves...").triggered.connect(self.arrange)
        menu.addSeparator()
        cat = s["character"] in cat_shelf.WHITE
        choice(menu, "Dark mode (white cat)", s["inverted"], lambda on: self.change(inverted=on), cat)
        choice(menu, "Yarn", s["yarn"], lambda on: self.change(yarn=on), cat)
        text = "Voice control (installing...)" if self.installing else "Voice control"
        if s["voice"] and not self.installing:
            try:
                text += f' (say "hey {voice.plain(voice.settings()[s["character"]])}")'
            except ValueError:
                pass
        choice(menu, text, s["voice"], self.set_voice, not self.installing)
        if voice.PACKED:                                # its files are out of sight, so offer the one with the names
            menu.addAction("Change their names...").triggered.connect(self.edit_names)
        menu.addSeparator()
        if widget_app.possible():
            choice(menu, "Start when I log in", widget_app.at_login(), self.set_at_login)
        choice(menu, "In front of other windows", s["in_front"], lambda on: self.change(in_front=on))
        menu.addAction("Quit").triggered.connect(self.app.quit)

    def choose_module(self):
        """Ask for a .character file."""
        if self.come_forward:
            self.come_forward()
        downloads = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        file, _ = QFileDialog.getOpenFileName(None, "Load a module (only from people you trust)", downloads, "Characters (*.character)")
        if file:
            self.load_module(file)

    def load_module(self, file):
        """Keep a copy of a .character file in characters/, and show who is in it, now and after a restart."""
        if self.busy:                                   # the pictures of the one before are still being read
            return QTimer.singleShot(300, lambda: self.load_module(file))
        try:
            mode = characters.about(characters.take(file))["mode"]
        except (OSError, ValueError, KeyError, TypeError) as e:
            return self.tell(f"{Path(file).name} could not be loaded: {e}")
        self.frames_from = self.ears_for = None         # it may be a new version of the one that is there
        self.change(character=mode)

    def set_at_login(self, on):
        try:
            widget_app.set_at_login(on, app_icon)
        except (OSError, subprocess.CalledProcessError) as e:
            self.tell(f"That did not work: {e}")

    def make_app(self):
        """The first time, make an app of it, so that nobody needs a terminal again."""
        try:
            new = widget_app.install(app_icon)
        except (OSError, subprocess.CalledProcessError) as e:
            return print(f"The app could not be made: {e}")
        if new:
            self.tray.showMessage("Cat Shelf", "From now on you can start the cat like any app: open Cat Shelf from "
                                  + ("the Start menu." if WINDOWS else "Applications or Spotlight."))

    def asked(self, new):
        """It was started a second time: do what the options say, or else show the menu."""
        if new:
            return self.change(**new)
        if self.arranger:
            return self.arranger.raise_()
        if self.come_forward:
            self.come_forward()
        QTimer.singleShot(400 if MAC else 0, self.show_menu)    # a Mac closes menus while programs change places

    def show_menu(self):
        area = self.screen().availableGeometry()
        self.menu.popup(QPoint(area.center().x() - 100, area.y() + area.height() // 4))
        QTimer.singleShot(1000, lambda: print("The menu is on the screen:", self.menu.isVisible(), flush=True))

    # -- the cat --
    def screen(self):
        return next((x for x in self.app.screens() if x.name() == self.settings["screen"]), self.app.primaryScreen())

    def screens_changed(self, *_):
        self.later.start(1000)

    def watch(self, screen):
        """A taskbar that moves, or another resolution: the shelves go along."""
        if screen not in self.watched:
            self.watched.append(screen)
            screen.availableGeometryChanged.connect(self.screens_changed)
            screen.logicalDotsPerInchChanged.connect(self.screens_changed)

    def rebuild(self):
        """Make the window and the picture that go with the settings."""
        if self.busy:                                   # still reading the pictures for the settings before these
            self.again = True
            return
        if self.arranger or self.fetching:
            return
        if self.settings["character"] in cat_shelf.MODES and get_pictures.missing():
            return self.fetch()
        self.busy = True
        try:
            self.put_away()
            self.make()
        except Exception as e:
            mode = self.settings["character"]
            if mode in CHARACTERS:
                raise
            print(f"The module {mode} does not work: {type(e).__name__}: {e}")      # pictures that are gone, for example
            self.put_away()
            self.frames_from = None
            self.change(character="normal")             # comes right after this, because it is still busy
            QTimer.singleShot(0, lambda: self.tell(f'The module "{mode}" does not work, so the black cat is here instead. '
                                                   "Load its file again to repair it."))
        finally:
            self.busy = False
        if self.again:
            self.again = False
            self.rebuild()

    def fetch(self):
        """After an update there may be new pictures to download. The cat comes when they are here."""
        self.put_away()
        self.fetching = get_pictures.InBackground()
        self.tray.showMessage("Cat Shelf", f"Getting the pictures of the cat, once: {get_pictures.wanted()['bytes'] / 1e6:.0f} MB. "
                              "It comes when they are here.")
        self.waiting = QTimer()
        self.waiting.timeout.connect(self.fetched)
        self.waiting.start(500)

    def fetched(self):
        if not self.fetching.done:
            return self.tray.setToolTip(f"Cat widget: getting the pictures, {self.fetching.part:.0%}")
        self.waiting.stop()
        problem, self.fetching = self.fetching.problem, None
        self.tray.setToolTip("Cat widget")
        if problem:
            print(problem)
            return self.tell(f"{problem}\n\nCheck the internet connection, then quit the cat in its menu and start it again.")
        self.rebuild()

    def put_away(self):
        self.timer.stop()
        if self.overlay:
            self.overlay.hide()
            self.overlay.deleteLater()
            self.overlay = None

    def make(self):
        s, screen = self.settings, self.screen()
        if not screen:
            return
        self.watch(screen)
        modules = characters.find()
        if s["character"] not in cat_shelf.MODES and s["character"] not in modules:        # taken away since
            return self.change(character="normal")
        folder = {**cat_shelf.MODES, **modules}[s["character"]]
        if s["inverted"]:                               # only the cat: never what is behind it, and never the goblin
            folder = cat_shelf.WHITE.get(s["character"], folder)
        area = screen.availableGeometry()
        size, shelves = s["size"] * area.height(), places(s, area)
        # Room for a jump and for reaching up the wall, but no more: a small window is easy on the computer.
        box = QRectF(QPointF(min(a for a, _, _ in shelves) - size, min(y for _, y, _ in shelves) - 1.8 * size),
                     QPointF(max(b for _, _, b in shelves) + size, max(y for _, y, _ in shelves) + 0.45 * size))
        box = box.toAlignedRect().intersected(area)
        self.overlay = over = Overlay(s["in_front"])
        over.setScreen(screen)
        over.setGeometry(box)
        over.show()
        float_on_mac(over, s["in_front"])
        told = [0.0]

        def tick(part):
            if time.monotonic() - told[0] > 0.05:
                told[0], over.part = time.monotonic(), part
                over.update()
                self.app.processEvents()
        k = over.devicePixelRatioF()
        if self.frames_from != folder:
            self.frames, self.frames_from = cat_shelf.Frames(folder), folder
        glass = Glass((round(box.width() * k), round(box.height() * k)),
                      [[(a - box.x()) * k, (y - box.y()) * k, (b - box.x()) * k] for a, y, b in shelves],
                      size * k, self.frames, self.seconds(), s["yarn"], tick)
        over.glass = glass
        glass.switch = self.switch
        self.listen()
        over.update()
        self.last = self.placed = time.perf_counter()
        self.timer.start(round(1000 / cat_shelf.FPS))

    def step(self):
        now = time.perf_counter()
        dt, self.last = min(now - self.last, 0.1), now
        glass = self.overlay.glass
        if now - self.placed > 0.5:                     # Qt moves it when another program becomes the active one
            self.placed = now
            float_on_mac(self.overlay, self.settings["in_front"])
        glass.step(dt)
        if glass.changed:
            self.overlay.refresh()
        if self.ears and self.ears.silent and not self.warned:
            self.warned = True
            self.tray.showMessage("The cat can't hear anything", "Is the microphone switched off?" + voice.ALLOW)

    def switch(self, mode, dark):
        """Told by voice: "hey projector, switch to the goblin". The same as choosing it in the menu."""
        s, all_of_them = self.settings, list(everyone())
        if mode == "next":
            mode = all_of_them[(all_of_them.index(s["character"]) + 1) % len(all_of_them)]
        new = {"character": mode} if mode else {"inverted": dark}
        if all(s[k] == v for k, v in new.items()):
            return self.overlay.glass.picture_on()
        QTimer.singleShot(0, lambda: self.change(**new))        # not in the middle of a step: it makes a new picture

    def arrange(self):
        if self.arranger or self.busy:
            return
        self.put_away()

        def done():
            self.arranger.deleteLater()
            self.arranger = None
            self.save()
            self.rebuild()
        self.arranger = Arranger(self.settings, self.screen(), done)
        self.arranger.show()
        self.arranger.raise_()

    # -- voice control --
    def seconds(self):
        try:
            return voice.settings()["seconds"]
        except ValueError as e:
            print(e)
            return voice.DEFAULTS["seconds"]

    def listen(self):
        """Start or stop listening, as the settings say, and hand what is heard to the cat."""
        want = self.settings["character"] if self.settings["voice"] and not self.installing and not voice.missing() else None
        if want != self.ears_for:
            if self.ears and want:
                self.ears.change(want)
            else:
                if self.ears:
                    self.ears.close()
                self.ears = voice.Ears(want) if want else None
            self.ears_for = want
        self.overlay.glass.ears = self.ears

    def set_voice(self, on):
        if on:
            try:
                voice.settings()
            except ValueError as e:                     # a typing mistake in voice.json
                return self.tell(str(e))
            if voice.missing():
                return self.install_voice()
        self.settings["voice"] = on
        self.save()
        if self.overlay and self.overlay.glass:
            self.listen()

    def edit_names(self):
        if not voice.CONFIG.exists():
            voice.CONFIG.write_text((HERE / "voice_example.json").read_text())
        subprocess.Popen(["open", "-t", str(voice.CONFIG)] if MAC else ["notepad.exe", str(voice.CONFIG)])
        self.tray.showMessage("Cat Shelf", "Change the names, save the file, and switch voice control off and on again.")

    def tell(self, text):
        QMessageBox.information(None, "Cat widget", text)

    def install_voice(self):
        ask = QMessageBox.question(None, "Cat widget", "Voice control needs a download of about 100 MB, once. "
                                   "After that, everything you say stays on this computer.\n\nDownload it now?")
        if ask != QMessageBox.StandardButton.Yes:
            return
        python = Path(sys.executable)
        if WINDOWS:
            python = python.with_name("python.exe")     # not the one without output
        self.installing = subprocess.Popen([str(python), str(HERE / "voice.py"), "--install"], stdin=subprocess.DEVNULL,
                                           stdout=open(HERE / "voice-install.log", "w"), stderr=subprocess.STDOUT,
                                           creationflags=subprocess.CREATE_NO_WINDOW if WINDOWS else 0)
        self.tray.setToolTip("Cat widget: installing voice control")
        self.wait = QTimer()
        self.wait.timeout.connect(self.installed)
        self.wait.start(1000)

    def installed(self):
        if self.installing.poll() is None:
            return
        self.wait.stop()
        self.installing = None
        self.tray.setToolTip("Cat widget")
        import importlib
        importlib.invalidate_caches()
        if problem := voice.missing():
            print(problem)
            return self.tell(f"Voice control could not be installed. The reason is at the end of {HERE / 'voice-install.log'}.")
        self.set_voice(True)
        self.tray.showMessage("Cat widget", f'Voice control is on. Say "hey {voice.plain(voice.settings()[self.settings["character"]])}".')

    def close(self):
        self.timer.stop()
        if self.fetching:
            self.waiting.stop()
            self.fetching.stop()
        if self.ears:
            self.ears.close()
        if self.installing:
            self.installing.terminate()
        self.tray.hide()


def main():
    ap = argparse.ArgumentParser(description="The cat as a desktop widget. What you choose here is kept, as in its menu.")
    ap.add_argument("--mode", choices=everyone(), help="who to show")
    ap.add_argument("--shelves", type=int, choices=(1, 2), help="how many shelves")
    ap.add_argument("--look", choices=("normal", "inverted"), help=argparse.SUPPRESS)       # the old name of --dark-mode
    ap.add_argument("--dark-mode", choices=("on", "off"), help="on: a white cat")
    ap.add_argument("--voice", choices=("on", "off"), help='listen for "hey cat" and a command')
    ap.add_argument("--yarn", choices=("on", "off"), help="the cat also plays with a ball of yarn")
    ap.add_argument("--test", metavar="PICTURE", help=argparse.SUPPRESS)       # run for a few seconds, save a picture, stop
    args = ap.parse_args()
    new = {}
    for key, value in {"character": args.mode, "shelves": args.shelves, "inverted": args.dark_mode == "on" if args.dark_mode else args.look and args.look == "inverted",
                       "voice": args.voice and args.voice == "on", "yarn": args.yarn and args.yarn == "on"}.items():
        if value is not None:
            new[key] = value
    app = App(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Cat widget")
    lock = QLockFile(str(Path(tempfile.gettempdir()) / "cat-shelf-widget.lock"))
    lock.setStaleLockTime(0)
    door = "cat-shelf-widget-" + "".join(filter(str.isalnum, Path.home().name))
    if not lock.tryLock(500):                   # one is running: tell that one
        call = QLocalSocket()
        call.connectToServer(door)
        if not call.waitForConnected(3000):
            raise SystemExit("The cat widget is already running, but does not answer. Quit it in its menu and try again.")
        call.write(json.dumps(new).encode())
        call.waitForBytesWritten(3000)
        call.disconnectFromServer()
        print("The cat was already there. Its menu is on the screen now." if not new else "The cat was already there, and has changed.")
        return 0
    settings = {**load(), **new}
    come_forward = leave_the_dock()
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((16, 16))           # pygame wants a screen, but nobody sees this one
    widget = Widget(app, settings, save=not args.test)
    widget.save()
    widget.come_forward = come_forward
    answer_the_mac(lambda: widget.asked({}), widget.close)
    QLocalServer.removeServer(door)             # left behind by a crash
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)

    def answer():
        call = server.nextPendingConnection()

        def done():
            try:
                asked = json.loads(bytes(call.readAll()))
            except ValueError:
                return
            QTimer.singleShot(0, lambda: widget.asked({k: v for k, v in asked.items() if k in DEFAULTS}))
        if call.state() == QLocalSocket.LocalSocketState.UnconnectedState:
            done()
        else:
            call.disconnected.connect(done)
    server.newConnection.connect(answer)
    server.listen(door)
    beat = QTimer()                             # lets Ctrl+C in a terminal through
    beat.timeout.connect(lambda: None)
    beat.start(500)
    import signal
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    QTimer.singleShot(0, widget.rebuild)
    if args.test:
        def finish():
            if not (widget.overlay and widget.overlay.glass):
                return QTimer.singleShot(1000, finish)
            widget.overlay.grab().save(args.test)
            print("test:", app.platformName(), widget.overlay.geometry(), widget.overlay.devicePixelRatioF())
            QTimer.singleShot(8000, app.quit)   # time for a picture of the whole desktop
        QTimer.singleShot(6000, finish)
    else:
        QTimer.singleShot(3000, widget.make_app)
        if settings["voice"] and voice.missing():
            QTimer.singleShot(0, widget.install_voice)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
