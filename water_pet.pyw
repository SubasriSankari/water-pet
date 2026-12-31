"""
water_pet.pyw — Desktop Pet / Shimeji Water Reminder
=====================================================
A lightweight PyQt6 system-tray utility. Every N minutes a transparent,
frameless animated character (your own GIF, e.g. Luffy / Chopper walking)
strolls across the bottom of the screen to remind you to drink water,
then despawns and frees all resources.

Run:        pythonw water_pet.pyw      (silent, no console — Windows)
            python  water_pet.py       (with console, for debugging)
Requires:   pip install PyQt6
"""

import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta

if sys.platform == "win32":
    import winreg
    import winsound

__version__ = "1.3.1"

# Status/state file: shows last/next times to the controller script AND
# persists pause state + the running countdown across restarts and reboots.
STATUS_FILE = os.path.join(tempfile.gettempdir(), "water_pet_status.json")


def _app_dir() -> str:
    """Folder the app lives in: the exe's folder when frozen, else the
    script's folder. config.json lives here."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


# WATER_PET_CONFIG overrides the config path (used by tests so they can
# never touch the user's real settings file).
CONFIG_FILE = os.environ.get("WATER_PET_CONFIG") \
    or os.path.join(_app_dir(), "config.json")

# Name of the autostart entry in the Windows registry (current user only).
STARTUP_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_VALUE_NAME = "WaterPetReminder"
from PyQt6.QtCore import Qt, QTimer, QSize, QPoint, QLockFile, QDir
from PyQt6.QtGui import QAction, QIcon, QMovie, QPainter, QPixmap, QColor, QBrush, QPen, QFont
from PyQt6.QtWidgets import (QApplication, QCheckBox, QDialog, QFileDialog,
                             QFrame, QHBoxLayout, QLabel, QMenu, QMessageBox,
                             QPushButton, QSpinBox, QSystemTrayIcon,
                             QVBoxLayout, QWidget)


def _resolve_asset(path: str) -> str:
    """Resolve a relative asset path: first next to the script/exe (so a
    user can drop e.g. their own GIF beside the downloaded exe), then
    inside the bundled data directory of a frozen PyInstaller exe."""
    if not path or os.path.isabs(path):
        return path
    beside = os.path.join(_app_dir(), path)
    if os.path.exists(beside):
        return beside
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, path)


def _play_sound(path: str, volume_pct: int = 60):
    """Fire-and-forget WAV playback at the configured volume (0–100),
    via the classic Windows wave API (winsound) — the one playback path
    that is reliably audible on every device setup. Volume is applied
    with waveOutSetVolume, which scales this process's wave output.
    Never blocks, never raises: sound is a garnish, not something that
    may break a reminder."""
    if sys.platform != "win32" or not path:
        return
    full = _resolve_asset(path)
    if not os.path.exists(full):
        return
    try:
        vol = max(0, min(100, int(volume_pct)))
        if vol == 0:
            return                           # muted
        import ctypes
        level = int(0xFFFF * vol / 100)
        ctypes.windll.winmm.waveOutSetVolume(0, level | (level << 16))
        winsound.PlaySound(full, winsound.SND_FILENAME | winsound.SND_ASYNC
                           | winsound.SND_NODEFAULT)
    except (RuntimeError, ValueError, TypeError, OSError):
        pass


def _taskbar_bottom_insets() -> list[int] | None:
    """Physical-pixel height of the taskbar strip at the BOTTOM of each
    monitor, ordered left-to-right, queried LIVE from Windows. Qt caches
    work areas and a long-running process can go stale after sleep/dock
    cycles — this bypasses the cache. Returns None on any failure."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD),
                        ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT),
                        ("dwFlags", wintypes.DWORD)]

        monitors: list[tuple[int, int]] = []   # (left, bottom inset)
        PROC = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR,
                                  wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                                  wintypes.LPARAM)

        def cb(hmon, hdc, lprc, lparam):
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if ctypes.windll.user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                monitors.append((mi.rcMonitor.left,
                                 mi.rcMonitor.bottom - mi.rcWork.bottom))
            return 1

        if not ctypes.windll.user32.EnumDisplayMonitors(None, None, PROC(cb), 0):
            return None
        monitors.sort(key=lambda t: t[0])
        return [inset for _, inset in monitors]
    except Exception:
        return None


# ════════════════════════════════════════════════════════════════════
#  SPLASH WINDOW — one-shot water-splash effect where the pet is clicked
# ════════════════════════════════════════════════════════════════════
class SplashWindow(QWidget):
    """Plays splash.gif once at a given spot, ignores all input, and
    deletes itself when the animation ends."""

    _alive: set = set()   # keep refs: a parentless QWidget with no Python
                          # reference is garbage-collected before it shows

    def __init__(self, gif_path: str, center_x: int, bottom_y: int):
        super().__init__()
        SplashWindow._alive.add(self)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            # Clicks fall through to whatever is underneath.
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        label = QLabel(self)
        self._movie = QMovie(gif_path)
        if not self._movie.isValid():
            self.deleteLater()
            SplashWindow._alive.discard(self)
            return
        label.setMovie(self._movie)
        self._movie.jumpToFrame(0)
        size = self._movie.currentPixmap().size()
        label.resize(size)
        self.resize(size)
        # Anchor: splash origin sits where the pet's feet were.
        self.move(center_x - size.width() // 2, bottom_y - size.height())

        # Close when the one-shot animation finishes (plus a safety net).
        self._movie.finished.connect(self._done)
        total_ms = sum(self._movie.nextFrameDelay()
                       for _ in range(self._movie.frameCount())) or 600
        QTimer.singleShot(total_ms + 400, self._done)
        self._movie.start()
        self.show()

    def _done(self):
        self._movie.stop()
        self.hide()
        self.deleteLater()
        SplashWindow._alive.discard(self)


# ════════════════════════════════════════════════════════════════════
#  PET WINDOW — the transparent walker
# ════════════════════════════════════════════════════════════════════
class PetWindow(QWidget):
    """A frameless, transparent, always-on-top window that walks an
    animated character across the bottom of the primary screen and
    self-destructs once it leaves the right edge (or is clicked)."""

    def __init__(self, config: dict, on_dismissed=None):
        super().__init__()
        self._cfg = config
        self._on_dismissed = on_dismissed  # callback -> tray app (resets timer)

        # ── Window flags: frameless, topmost, no taskbar entry ──
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            # Never accept keyboard focus — typing always stays in your app.
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        # Fully transparent background — only the GIF pixels show.
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # Appear without stealing activation from the foreground window.
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        # ── Content: GIF via QMovie, or glassmorphism fallback badge ──
        self._label = QLabel(self)
        self._movie: QMovie | None = None

        # Try the configured GIF first, then the bundled fallback walker
        # (the configured one may be a personal GIF that isn't shipped in
        # the public repo), then the text badge below.
        # GIF_PATH "" is an explicit request for the text badge: no fallback.
        candidates = ((self._cfg["GIF_PATH"], "pirate_walker.gif")
                      if self._cfg["GIF_PATH"] else ())
        for cand in candidates:
            gif_path = _resolve_asset(cand)
            if gif_path and os.path.exists(gif_path):
                movie = QMovie(gif_path)
                if movie.isValid():
                    self._movie = movie
                    break

        if self._movie:
            # Scale the GIF by the configured factor.
            self._movie.jumpToFrame(0)
            native = self._movie.currentPixmap().size()
            scale = self._cfg["SCALE"]
            size = QSize(
                max(1, int(native.width() * scale)),
                max(1, int(native.height() * scale)),
            )
            self._movie.setScaledSize(size)
            self._label.setMovie(self._movie)
            self._label.resize(size)         # label must match the GIF size
            self._movie.start()
            self.resize(size)
        else:
            # Fallback: a soft glassmorphism pill with a reminder message.
            self._label.setText("💧  Time to drink water!")
            self._label.setFont(QFont("Segoe UI", 13, QFont.Weight.DemiBold))
            self._label.setStyleSheet(
                """
                QLabel {
                    color: white;
                    background: rgba(30, 110, 200, 160);     /* frosted blue */
                    border: 1px solid rgba(255, 255, 255, 90);
                    border-radius: 24px;
                    padding: 14px 26px;
                }
                """
            )
            self._label.adjustSize()
            self.resize(self._label.size())

        self._label.move(0, 0)

        # ── Speech bubble above the pet (set MESSAGE to "" to hide) ──
        msg = self._cfg.get("MESSAGE", "")
        if msg and self._movie:
            bubble = QLabel(msg, self)
            bubble.setFont(QFont("Segoe UI", 11, QFont.Weight.DemiBold))
            bubble.setStyleSheet(
                """
                QLabel {
                    color: #1b5e9e;
                    background: rgba(255, 255, 255, 235);
                    border: 2px solid #4aa3e0;
                    border-radius: 14px;
                    padding: 6px 14px;
                }
                """
            )
            bubble.adjustSize()
            # Window grows to fit bubble + gap + pet; both centered.
            gap = 6
            w = max(self.width(), bubble.width())
            pet_y = bubble.height() + gap
            self._label.move((w - self._label.width()) // 2, pet_y)
            bubble.move((w - bubble.width()) // 2, 0)
            self.resize(w, pet_y + self._label.height())

        # ── Position: start just off one edge, sitting on the taskbar line ──
        # DIRECTION "left": spawn off the RIGHT edge and run right -> left.
        # DIRECTION "right": spawn off the LEFT edge and run left -> right.
        # ALL_SCREENS: walk the full span of every monitor; the pet's feet
        # follow each monitor's own bottom edge as it crosses between them.
        if self._cfg.get("ALL_SCREENS", True):
            qscreens = list(QApplication.screens())
        else:
            qscreens = [QApplication.primaryScreen()]
        # Floor rects: full screen minus the LIVE bottom taskbar strip from
        # Windows (Qt's availableGeometry can be stale in a long-running
        # process after sleep/dock cycles). Fallback: availableGeometry.
        qscreens.sort(key=lambda s: s.geometry().left())
        insets = _taskbar_bottom_insets()
        self._screens = []
        for i, s in enumerate(qscreens):
            geo = s.geometry()
            if insets is not None and len(insets) == len(qscreens):
                inset_log = round(insets[i] / s.devicePixelRatio())
                geo = geo.adjusted(0, 0, 0, -inset_log)
            else:
                geo = s.availableGeometry()
            self._screens.append(geo)
        span_left = min(g.left() for g in self._screens)
        span_right = max(g.right() for g in self._screens)

        fps = 50
        step = self._cfg["SPEED_PX_PER_SEC"] / fps  # px per tick
        if self._cfg.get("DIRECTION", "left") == "left":
            self._x = float(span_right + 1)         # start off right edge
            self._end_x = span_left - self.width() - 10
            self._dx = -step                        # move leftward
        else:
            self._x = float(span_left - self.width())
            self._end_x = span_right + 10
            self._dx = step                         # move rightward
        self.move(int(self._x), self._y_for_x())

        # ── Movement: ~50 FPS timer ──
        self._walk_timer = QTimer(self)
        self._walk_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._walk_timer.timeout.connect(self._step)
        self._walk_timer.start(1000 // fps)  # 20 ms ≈ 50 FPS
        self._span = (span_left, span_right)
        self._announced = False              # spawn sound once, when visible

        self.show()

    def _y_for_x(self) -> int:
        """Feet-on-the-ground y for the current x: the bottom edge of the
        monitor under the pet's center. Selection is STICKY: we keep the
        current monitor until the center is genuinely inside another one.
        Without hysteresis, overlapping or stacked screen layouts make the
        per-frame 'nearest screen' flip back and forth -> flickering pet
        glued to the wrong monitor's floor."""
        center = self._x + self.width() / 2
        containing = [g for g in self._screens
                      if g.left() <= center <= g.right()]
        cur = getattr(self, "_ground", None)
        if containing:
            # Of the screens under the pet, always take the BOTTOM-most
            # one: the real floor when screens are stacked or overlap.
            # This is deterministic per position, so it cannot oscillate.
            cur = max(containing, key=lambda g: g.bottom())
        elif cur is None:
            # Off-screen start in a gap: nearest screen horizontally;
            # on ties (stacked screens) prefer the bottom-most floor.
            cur = min(self._screens,
                      key=lambda g: (min(abs(center - g.left()),
                                         abs(center - g.right())),
                                     -g.bottom()))
        # else: in a gap between monitors -> keep walking on the last floor.
        self._ground = cur
        return cur.bottom() - self.height() + 1

    # ── Per-frame movement ──
    def _step(self):
        self._x += self._dx
        self.move(int(self._x), self._y_for_x())
        # Play the spawn 'bloop' the moment the pet is FULLY on screen —
        # at spawn it is still off-screen, and a sound a second before
        # anything is visible feels disconnected.
        if (not self._announced
                and self._x >= self._span[0]
                and self._x + self.width() <= self._span[1]):
            self._announced = True
            if not self._cfg.get("MUTED", False):
                _play_sound(self._cfg.get("SPAWN_SOUND", ""),
                            self._cfg.get("VOLUME", 60))
        # Despawn once fully off-screen (past end threshold in either direction).
        if (self._dx > 0 and self._x > self._end_x) or \
           (self._dx < 0 and self._x < self._end_x):
            self._despawn()

    # ── Click anywhere on the pet dismisses it early ──
    def mousePressEvent(self, event):
        if not self._cfg.get("MUTED", False):
            _play_sound(self._cfg.get("CLICK_SOUND", ""),
                        self._cfg.get("VOLUME", 60))
        # One-shot splash where the pet stood (only on click, not walk-off).
        splash = _resolve_asset(self._cfg.get("SPLASH_GIF", ""))
        if splash and os.path.exists(splash):
            SplashWindow(splash,
                         self.x() + self.width() // 2,
                         self.y() + self.height())
        self._despawn()
        event.accept()

    # ── Teardown: stop timers/movie, free the window, notify owner ──
    def _despawn(self):
        self._walk_timer.stop()
        if self._movie:
            self._movie.stop()
        self.hide()
        self.deleteLater()                   # schedule C++ object deletion
        if self._on_dismissed:
            self._on_dismissed()


# ════════════════════════════════════════════════════════════════════
#  TRAY APPLICATION — timer + menu, sleeps between reminders
# ════════════════════════════════════════════════════════════════════
class WelcomeDialog(QDialog):
    """First-run setup: shown once, when no config.json exists yet.
    Explains where the app lives and lets the user pick the essentials.
    Everything can be changed later in config.json + tray Restart."""

    _QSS = """
        QDialog { background: #eef7fe; }
        QLabel { color: #16324a; font-size: 10.5pt; background: transparent; }
        QLabel#title { font-size: 17pt; font-weight: 700; color: #0c2d49; }
        QLabel#subtitle { color: #44708f; font-size: 10.5pt; }
        QLabel#charname { color: #44708f; font-size: 9.5pt; }
        QLabel#hint { color: #6288a1; font-size: 9pt; }
        QFrame#card { background: #ffffff; border: 1px solid #d3e7f5;
                      border-radius: 12px; }
        QSpinBox { background: transparent; color: #0c2d49; border: none;
                   font-size: 11.5pt; font-weight: 600; min-width: 74px; }
        QPushButton#step { background: #ffffff; color: #1878bd;
                           border: 1px solid #8fc3e6; border-radius: 15px;
                           min-width: 30px; max-width: 30px;
                           min-height: 30px; max-height: 30px;
                           font-size: 13pt; font-weight: 700; padding: 0; }
        QPushButton#step:hover { background: #e8f4fd; }
        QPushButton#step:pressed { background: #d2eafc; }
        QCheckBox::indicator { width: 20px; height: 20px;
                               border: 2px solid #7fb8de; border-radius: 6px;
                               background: #ffffff; }
        QCheckBox::indicator:hover { border-color: #1b8ae0;
                                     background: #f0f8ff; }
        QCheckBox::indicator:checked { background: #1b8ae0;
                                       border-color: #1b8ae0; }
        QPushButton#pick { background: #ffffff; color: #1878bd;
                           border: 1px solid #8fc3e6; border-radius: 6px;
                           padding: 6px 14px; font-size: 10pt; }
        QPushButton#pick:hover { background: #e8f4fd; }
        QCheckBox { color: #16324a; font-size: 10.5pt; spacing: 8px;
                    background: transparent; }
        QPushButton#go { background: #1b8ae0; color: #ffffff; border: none;
                         border-radius: 9px; padding: 12px;
                         font-size: 11.5pt; font-weight: 600; }
        QPushButton#go:hover { background: #1778c6; }
        QPushButton#go:pressed { background: #1469b0; }
    """

    @staticmethod
    def _checkmark_png() -> str:
        """QSS cannot draw a check glyph, only show an image file — so draw
        a white checkmark once into the temp dir and reference it."""
        path = os.path.join(tempfile.gettempdir(), "water_pet_check.png")
        pm = QPixmap(20, 20)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(255, 255, 255), 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(5, 10, 9, 14)
        p.drawLine(9, 14, 15, 6)
        p.end()
        pm.save(path, "PNG")
        return path

    def __init__(self, cfg: dict, icon: QIcon):
        super().__init__()
        self._cfg = cfg
        self._gif_path: str | None = None    # None = keep default walker
        self._movie: QMovie | None = None
        self.setWindowTitle("Welcome to Water Pet")
        self.setWindowIcon(icon)
        self.setFixedWidth(430)
        qss = self._QSS
        try:
            check = self._checkmark_png().replace("\\", "/")
            qss += ("QCheckBox::indicator:checked { image: url(%s); }"
                    % check)
        except OSError:
            pass                      # solid blue box without the glyph
        self.setStyleSheet(qss)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 24, 26, 22)
        lay.setSpacing(14)

        title = QLabel("💧 Welcome to Water Pet!")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(title)

        subtitle = QLabel("A tiny desktop buddy that walks across your "
                          "screen to remind you to drink water.")
        subtitle.setObjectName("subtitle")
        subtitle.setWordWrap(True)
        subtitle.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(subtitle)

        # ── Animated character preview ──
        self._preview = QLabel()
        self._preview.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self._preview.setMinimumHeight(118)
        lay.addWidget(self._preview)
        self._char_name = QLabel("Built-in walker — or pick any "
                                 "transparent GIF below")
        self._char_name.setObjectName("charname")
        self._char_name.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(self._char_name)

        # ── Settings card ──
        card = QFrame()
        card.setObjectName("card")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(18, 14, 18, 14)
        card_lay.setSpacing(12)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("⏰  Remind me every"))
        row1.addStretch()
        # Big, obvious −/+ steppers instead of the tiny native spinbox
        # arrows (which also render mis-themed on dark Windows).
        btn_less = QPushButton("−")
        btn_less.setObjectName("step")
        btn_less.setCursor(Qt.CursorShape.PointingHandCursor)
        self._spin = QSpinBox()
        self._spin.setRange(5, 240)
        self._spin.setSingleStep(5)
        self._spin.setValue(int(cfg.get("INTERVAL_MINUTES", 15)))
        self._spin.setSuffix(" min")
        self._spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self._spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_more = QPushButton("+")
        btn_more.setObjectName("step")
        btn_more.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_less.clicked.connect(self._spin.stepDown)
        btn_more.clicked.connect(self._spin.stepUp)
        row1.addWidget(btn_less)
        row1.addWidget(self._spin)
        row1.addWidget(btn_more)
        card_lay.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("🚶  Character"))
        row2.addStretch()
        btn_gif = QPushButton("Choose my own GIF…")
        btn_gif.setObjectName("pick")
        btn_gif.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_gif.clicked.connect(self._pick_gif)
        row2.addWidget(btn_gif)
        card_lay.addLayout(row2)

        self._chk_startup = QCheckBox("Start automatically with Windows")
        self._chk_startup.setChecked(True)
        self._chk_startup.setCursor(Qt.CursorShape.PointingHandCursor)
        card_lay.addWidget(self._chk_startup)
        lay.addWidget(card)

        btn_ok = QPushButton("Start Water Pet  💧")
        btn_ok.setObjectName("go")
        btn_ok.setDefault(True)
        btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ok.clicked.connect(self.accept)
        lay.addWidget(btn_ok)

        hint = QLabel("Portable app — nothing is installed; settings live in "
                      "config.json next to the app. It runs in the system "
                      "tray: find the blue droplet near the clock (maybe "
                      "under the ^ arrow) and right-click it for options.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(hint)

        self._show_preview(_resolve_asset(cfg.get("GIF_PATH", "")))

    def _show_preview(self, path: str):
        """Animate the current character in the dialog, scaled to fit."""
        if not path or not os.path.exists(path):
            path = _resolve_asset("pirate_walker.gif")
        movie = QMovie(path)
        if not movie.isValid():
            return
        movie.jumpToFrame(0)
        native = movie.currentPixmap().size()
        if native.height() > 0:
            h = 110
            movie.setScaledSize(QSize(round(native.width() * h
                                            / native.height()), h))
        if self._movie:
            self._movie.stop()
        self._movie = movie
        self._preview.setMovie(movie)
        movie.start()

    def _pick_gif(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a transparent animated GIF", "",
            "Animated GIF (*.gif)")
        if path:
            self._gif_path = path
            self._char_name.setText(os.path.basename(path))
            self._show_preview(path)

    def apply(self):
        """Write the choices into cfg + registry. Call after exec()."""
        self._cfg["INTERVAL_MINUTES"] = self._spin.value()
        if self._gif_path:
            self._cfg["GIF_PATH"] = self._gif_path
        save_config(self._cfg)
        if self._chk_startup.isChecked():
            set_startup_enabled(True)


class WaterReminderApp:
    def __init__(self, config: dict, first_run: bool = False):
        self._cfg = config
        self._pet: PetWindow | None = None
        self._paused = False
        self._last_reminder: datetime | None = None   # when the pet last spawned

        self.app = QApplication(sys.argv)
        # Keep the event loop alive even when no pet window exists.
        self.app.setQuitOnLastWindowClosed(False)

        # First launch on this machine (no config.json existed): quick setup
        # dialog, so double-clicking the exe visibly DOES something and the
        # user learns where the app lives. Cancelling just keeps defaults.
        if first_run:
            dlg = WelcomeDialog(self._cfg, self._make_water_drop_icon())
            if dlg.exec():
                dlg.apply()

        # ── Reminder scheduling: WALL-CLOCK based. A due time is stored as
        #    a datetime and a light heartbeat timer checks it. Unlike a
        #    plain countdown timer, this survives sleep: Modern Standby
        #    freezes timers, so a countdown finishes late by however long
        #    the machine slept. With a due time, an overdue reminder fires
        #    within ~30 s of waking up instead.
        self._interval = timedelta(minutes=self._cfg["INTERVAL_MINUTES"])
        self._next_due: datetime | None = datetime.now() + self._interval
        self._restore_state()                # pause + countdown survive restarts
        # ≤10 s tick: the pet arrives within 10 s of the displayed time.
        tick_s = max(1, min(10, int(self._interval.total_seconds()) // 10))
        self._timer = QTimer()
        self._timer.setTimerType(Qt.TimerType.CoarseTimer)
        self._timer.setInterval(tick_s * 1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        # ── Tray icon + menu ──
        self._tray = QSystemTrayIcon(self._make_water_drop_icon())
        self._menu = QMenu()

        # Info line (not clickable): last / next reminder times.
        self._act_info = QAction("", self._menu)
        self._act_info.setEnabled(False)
        self._menu.aboutToShow.connect(self._refresh_info)

        act_now = QAction("💧 Remind Now", self._menu)
        act_now.triggered.connect(self.spawn_pet)

        self._act_pause = QAction(
            "▶️ Resume" if self._paused else "⏸️ Pause", self._menu)
        self._act_pause.triggered.connect(self._toggle_pause)

        # Mute toggle: applies instantly to future sounds, persisted in
        # config.json so it survives restarts.
        self._act_mute = QAction("🔇 Mute sounds", self._menu)
        self._act_mute.setCheckable(True)
        self._act_mute.setChecked(bool(self._cfg.get("MUTED", False)))
        self._act_mute.triggered.connect(self._toggle_mute)

        # Checkable autostart toggle, reflects the real registry state.
        self._act_startup = QAction("🚀 Start with Windows", self._menu)
        self._act_startup.setCheckable(True)
        self._act_startup.setChecked(is_startup_enabled())
        self._act_startup.triggered.connect(self._toggle_startup)

        act_restart = QAction("🔄 Restart (reload config)", self._menu)
        act_restart.triggered.connect(self._restart)

        act_exit = QAction("❌ Exit App", self._menu)
        act_exit.triggered.connect(self._exit)

        self._menu.addAction(self._act_info)
        self._menu.addSeparator()
        self._menu.addAction(act_now)
        self._menu.addAction(self._act_pause)
        self._menu.addAction(self._act_mute)
        self._menu.addSeparator()
        self._menu.addAction(self._act_startup)
        self._menu.addSeparator()
        self._menu.addAction(act_restart)
        self._menu.addAction(act_exit)

        self._tray.setContextMenu(self._menu)
        self._update_tooltip()
        self._tray.show()
        self._write_status()                 # publish initial next-reminder time

        if first_run:
            # Visible proof of life: a balloon pointing at the tray icon,
            # and the pet walks across once as a hello.
            self._tray.showMessage(
                "Water Pet is running 💧",
                f"Find me in the system tray (under the ^ hidden-icons arrow)."
                f" Next reminder in {self._cfg['INTERVAL_MINUTES']} min —"
                f" right-click my droplet icon for options.",
                QSystemTrayIcon.MessageIcon.Information, 10000)
            QTimer.singleShot(1500, self.spawn_pet)

    # ── Programmatic tray icon: blue water drop, no image file needed ──
    @staticmethod
    def _make_water_drop_icon() -> QIcon:
        pm = QPixmap(64, 64)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Drop body: a circle with a triangular tip on top.
        body = QColor(40, 140, 230)
        p.setBrush(QBrush(body))
        p.setPen(QPen(QColor(25, 100, 180), 2))
        p.drawEllipse(12, 24, 40, 36)                      # round bottom
        tip = [QPoint(32, 4), QPoint(14, 36), QPoint(50, 36)]
        p.drawPolygon(*tip)                                # pointed top
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(14, 26, 36, 32)                      # hide seam

        # Small white highlight for depth.
        p.setBrush(QBrush(QColor(255, 255, 255, 180)))
        p.drawEllipse(22, 34, 9, 13)
        p.end()
        return QIcon(pm)

    # ── State restore: pause + countdown survive restart and reboot ──
    def _restore_state(self):
        """Pick up where the previous run left off, from the status file
        it kept writing. Missing/broken file -> fresh defaults."""
        try:
            with open(STATUS_FILE, encoding="utf-8") as f:
                st = json.load(f)
            self._paused = bool(st.get("paused", False))
            if st.get("last_reminder"):
                self._last_reminder = datetime.fromisoformat(st["last_reminder"])
            if st.get("next_reminder"):
                due = datetime.fromisoformat(st["next_reminder"])
                # An overdue reminder (e.g. after a reboot) fires soon, but
                # with a 60 s grace so login isn't greeted by an instant pet.
                self._next_due = max(due, datetime.now() + timedelta(seconds=60))
        except (OSError, ValueError, TypeError):
            pass

    # ── Heartbeat: spawn when the wall-clock due time has passed ──
    def _tick(self):
        if self._paused or self._pet is not None or self._next_due is None:
            return
        if datetime.now() >= self._next_due:
            self.spawn_pet()

    # ── Last / next reminder bookkeeping ──
    def _next_reminder(self) -> datetime | None:
        """When the next pet is due. None while paused or while a pet is
        currently on screen (the due time is reset after it despawns)."""
        if self._paused or self._pet is not None:
            return None
        return self._next_due

    def _refresh_info(self):
        # Give the menu focus on open: without this, Windows sometimes
        # leaves a focusless tray menu on screen after an outside click.
        self._menu.activateWindow()
        fmt = "%H:%M"
        last = self._last_reminder.strftime(fmt) if self._last_reminder else "—"
        nxt = self._next_reminder()
        nxt_s = nxt.strftime(fmt) if nxt else ("paused" if self._paused else "after current pet")
        self._act_info.setText(f"Last: {last}   Next: {nxt_s}")
        self._update_tooltip()

    def _write_status(self):
        """Mirror state to a temp JSON file for water_pet_ctl.py status,
        and keep the tray tooltip in step (it otherwise shows a stale
        next-reminder time until the menu is opened)."""
        if hasattr(self, "_tray"):
            self._update_tooltip()
        nxt = self._next_reminder()
        try:
            with open(STATUS_FILE, "w", encoding="utf-8") as f:
                json.dump({
                    "last_reminder": self._last_reminder.isoformat(timespec="seconds")
                                     if self._last_reminder else None,
                    "next_reminder": nxt.isoformat(timespec="seconds") if nxt else None,
                    "paused": self._paused,
                }, f)
        except OSError:
            pass                              # status file is best-effort

    # ── Spawn (one pet at a time) ──
    def spawn_pet(self):
        if self._pet is not None:            # already walking → ignore
            return
        self._last_reminder = datetime.now()
        self._pet = PetWindow(self._cfg, on_dismissed=self._pet_gone)
        self._write_status()

    def _pet_gone(self):
        """Pet despawned (walked off or clicked): drop the reference so it
        can be garbage-collected, and restart the countdown from zero."""
        self._pet = None
        self._next_due = datetime.now() + self._interval   # fresh countdown
        self._write_status()

    # ── Autostart toggle ──
    def _toggle_startup(self, checked: bool):
        if set_startup_enabled(checked):
            self._tray.showMessage(
                "Water Reminder",
                "Will start automatically at login." if checked
                else "Autostart disabled.",
                QSystemTrayIcon.MessageIcon.Information, 3000)
        else:
            # Write failed: revert the checkbox to the true state.
            self._act_startup.setChecked(is_startup_enabled())

    # ── Mute toggle ──
    def _toggle_mute(self, checked: bool):
        self._cfg["MUTED"] = bool(checked)   # same dict the pet reads: live
        save_config(self._cfg)               # survives restarts

    # ── Pause / resume ──
    def _toggle_pause(self):
        self._paused = not self._paused
        if self._paused:
            self._act_pause.setText("▶️ Resume")
        else:
            # Resume starts a fresh full interval from now.
            self._next_due = datetime.now() + self._interval
            self._act_pause.setText("⏸️ Pause")
        self._update_tooltip()
        self._write_status()

    def _update_tooltip(self):
        state = "paused" if self._paused else f"every {self._cfg['INTERVAL_MINUTES']} min"
        nxt = self._next_reminder()
        extra = f" — next at {nxt.strftime('%H:%M')}" if nxt else ""
        self._tray.setToolTip(f"Water Reminder — {state}{extra}")

    # ── Restart: relaunch a fresh process (picks up config edits) ──
    def _restart(self):
        if getattr(sys, "frozen", False):   # PyInstaller exe
            cmd = [sys.executable, "--restart"]
        else:
            exe_dir = os.path.dirname(sys.executable)
            pythonw = os.path.join(exe_dir, "pythonw.exe")
            if not os.path.exists(pythonw):
                pythonw = sys.executable
            cmd = [pythonw, os.path.abspath(__file__), "--restart"]
        # The child passes --restart so it WAITS for our single-instance
        # lock to free instead of exiting when it finds us still alive.
        subprocess.Popen(
            cmd,
            cwd=os.path.dirname(os.path.abspath(__file__)),
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
            close_fds=True,
        )
        self._exit()

    def _exit(self):
        if self._pet is not None:
            self._pet._despawn()
        self._tray.hide()
        # The status file is deliberately KEPT: the next run restores pause
        # state and the countdown from it. The controller only reads it
        # while the app is running, so it never shows stale times.
        self._write_status()
        self.app.quit()

    def run(self) -> int:
        return self.app.exec()


# ════════════════════════════════════════════════════════════════════
#  CONFIGURATION — defaults. The app reads config.json next to the
#  script/exe (created from these defaults on first run). Edit THAT file
#  to customize, then tray → Restart (reload config).
# ════════════════════════════════════════════════════════════════════
DEFAULT_CONFIG = {
    # Minutes between reminders.
    "INTERVAL_MINUTES": 15,

    # Path to a transparent animated GIF. Relative paths resolve next to
    # this script. Default: the bundled straw-hat pirate walker (regenerate
    # it with generate_pet_gif.py). Swap in your own, e.g. a Luffy GIF you
    # downloaded: r"C:\Users\you\Pictures\luffy_walk.gif".
    # Set to "" for the glassmorphism text badge instead.
    "GIF_PATH": "luffy_walker.gif",

    # Multiplier applied to the GIF's native size (1.0 = original).
    "SCALE": 0.6,

    # Walking speed in pixels per second.
    "SPEED_PX_PER_SEC": 120,

    # Run direction across the screen: "right" (left -> right, matches the
    # mirrored Luffy sprite) or "left" (right -> left).
    "DIRECTION": "right",

    # True: walk across ALL monitors (laptop + external), following each
    # monitor's own bottom edge. False: primary monitor only.
    "ALL_SCREENS": True,

    # Speech-bubble text shown above the pet. Set to "" for no bubble.
    "MESSAGE": "💧 Drink water!",

    # ── Sounds & effects (set any to "" to disable) ──────────────────
    # Playback volume, 0–100. 0 mutes both sounds.
    "VOLUME": 60,
    # Mute all sounds (also toggled live from the tray menu).
    "MUTED": False,
    # WAV played when the pet appears. Regenerate with generate_sounds.py.
    "SPAWN_SOUND": "sounds/drop.wav",
    # WAV played when the pet is clicked away.
    "CLICK_SOUND": "sounds/splash.wav",
    # One-shot water-splash GIF shown where the pet was clicked.
    # Regenerate or restyle with generate_splash_gif.py.
    "SPLASH_GIF": "splash.gif",
}


def save_config(cfg: dict):
    """Persist the known settings back to config.json (best-effort)."""
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({k: cfg.get(k, v) for k, v in DEFAULT_CONFIG.items()},
                      f, indent=2, ensure_ascii=False)
    except OSError:
        pass


def load_config() -> dict:
    """Merge config.json (next to the script/exe) over the defaults.
    First run: write the defaults out so there is a file to edit.
    A broken JSON file is left untouched and the defaults are used."""
    cfg = dict(DEFAULT_CONFIG)
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, encoding="utf-8") as f:
                user = json.load(f)
            if isinstance(user, dict):
                # Only known keys, so a typo never silently does nothing
                # while also never crashing the app.
                cfg.update({k: v for k, v in user.items()
                            if k in DEFAULT_CONFIG})
                # An older config.json may predate newly added settings:
                # write the merged result back so every key is visible
                # and editable. User values are preserved as-is.
                if set(DEFAULT_CONFIG) - set(user):
                    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                        json.dump(cfg, f, indent=2, ensure_ascii=False)
        else:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)
    except (OSError, ValueError):
        pass                                 # unreadable/broken -> defaults
    return cfg


# ════════════════════════════════════════════════════════════════════
#  WINDOWS AUTOSTART (per-user, no admin rights needed)
# ════════════════════════════════════════════════════════════════════
def _startup_command() -> str:
    """Command Windows runs at login. Frozen exe: the exe itself.
    Script: pythonw.exe (silent, no console) launching this script."""
    if getattr(sys, "frozen", False):       # PyInstaller build
        return f'"{sys.executable}"'
    exe_dir = os.path.dirname(sys.executable)
    pythonw = os.path.join(exe_dir, "pythonw.exe")
    if not os.path.exists(pythonw):
        pythonw = sys.executable            # fallback: whatever runs us now
    script = os.path.abspath(__file__)
    return f'"{pythonw}" "{script}"'


def _startup_target() -> str:
    """Path the registry entry must mention to count as 'ours'."""
    return sys.executable if getattr(sys, "frozen", False) \
        else os.path.abspath(__file__)


def is_startup_enabled() -> bool:
    """True if the autostart registry entry exists and points at this app."""
    if sys.platform != "win32":
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY) as key:
            value, _ = winreg.QueryValueEx(key, STARTUP_VALUE_NAME)
            return _startup_target().lower() in value.lower()
    except OSError:
        return False


def set_startup_enabled(enable: bool) -> bool:
    """Add/remove the per-user autostart entry. Returns True on success."""
    if sys.platform != "win32":
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0,
                            winreg.KEY_SET_VALUE) as key:
            if enable:
                winreg.SetValueEx(key, STARTUP_VALUE_NAME, 0,
                                  winreg.REG_SZ, _startup_command())
            else:
                try:
                    winreg.DeleteValue(key, STARTUP_VALUE_NAME)
                except FileNotFoundError:
                    pass                    # already absent
        return True
    except OSError:
        return False


def acquire_single_instance_lock() -> QLockFile | None:
    """Single-instance guard: hold a lock file in the system temp dir.
    Returns the lock (keep it alive for the app's lifetime), or None if
    another instance already holds it. QLockFile auto-detects stale locks
    left behind by a crashed process, so a crash never blocks relaunch."""
    lock = QLockFile(QDir.temp().absoluteFilePath("water_pet_reminder.lock"))
    lock.setStaleLockTime(0)        # 0 = only PID liveness decides staleness
    # Normal launch: give up almost immediately if another instance runs.
    # Relaunched by "Restart" in the tray: wait up to 15 s for the old
    # instance to exit and release the lock, then take over.
    wait_ms = 15000 if "--restart" in sys.argv else 100
    if not lock.tryLock(wait_ms):   # someone else is (still) running -> give up
        return None
    return lock


def _warn_already_running():
    """A second launch used to exit silently, which looks like the app is
    broken (especially right after download, when the first-run unpack
    delay invites a second double-click). Tell the user instead."""
    app = QApplication(sys.argv)
    box = QMessageBox()
    box.setWindowTitle("Water Pet")
    box.setWindowIcon(WaterReminderApp._make_water_drop_icon())
    box.setIcon(QMessageBox.Icon.Information)
    box.setText("Water Pet is <b>already running</b>.")
    box.setInformativeText(
        "Look for the blue droplet 💧 in the system tray, next to the clock "
        "(it may hide under the <b>^</b> arrow). Right-click it for options.")
    box.exec()


if __name__ == "__main__":
    _lock = acquire_single_instance_lock()
    if _lock is None:
        _warn_already_running()     # already running: say so, then leave
        sys.exit(0)
    # First run on this machine = no config.json yet (load_config creates it,
    # so check BEFORE loading). Triggers the welcome dialog + hello walk.
    _first_run = not os.path.exists(CONFIG_FILE)
    sys.exit(WaterReminderApp(load_config(), first_run=_first_run).run())
