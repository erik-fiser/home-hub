"""
╔══════════════════════════════════════════════════════════╗
║          Domácí Hub  –  hub_qt.py  (Qt, Liquid Glass)    ║
╠══════════════════════════════════════════════════════════╣
║  Požadavky:  pip install -r requirements.txt              ║
║  Spuštění:   python hub.py  (spouštěč, viz hub.py)        ║
╚══════════════════════════════════════════════════════════╝
"""

import math
import os
import re
import sys
import threading
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer

from PySide6.QtCore import (QBuffer, QByteArray, QEasingCurve, QEvent, QIODevice, QObject, QPointF, QRectF, QSize, Qt, QTimer,
                            QVariantAnimation, Signal)
from PySide6.QtGui import (QAction, QColor, QFont, QFontDatabase, QIcon, QImage, QIntValidator,
                           QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF)
from PySide6.QtWidgets import (QAbstractButton, QApplication, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea,
                               QSizePolicy, QSlider, QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget)
from qframelesswindow import AcrylicWindow, TitleBar, TitleBarButton
from qframelesswindow.utils import toggleMaxState
import win32con
import win32gui
from PySide6.QtNetwork import QLocalServer, QLocalSocket

import autostart
import core
import hub_tls
import weather_service
from core import VERSION
from palette import COLORS_DARK as C, ICONS, MATERIAL_FONT_PATH
from web_ui import ICON_PATHS, render_page

# Barva a průhlednost acrylicu za okny (RGBA hex) – čím nižší alfa, tím víc prosvítá plocha.
ACRYLIC_TINT = "101218D2"
# Tmavý podklad skla – drží čitelnost i nad světlými okny.
GLASS_BASE = QColor(14, 16, 21, 110)
# Bílá výplň skla nahoře / dole – vyšší hodnoty = mléčnější sklo.
GLASS_FILL = (0.055, 0.02)
GLASS_FILL_HOVER = (0.085, 0.035)

# Teplotní stupnice: (°C, barva) – mezi body se barva plynule míchá.
TEMP_STOPS = [(-10, "#8E7CFF"), (0, "#5AA9FF"), (6, "#4FD1C5"), (12, "#8BE36B"),
              (18, "#F7D046"), (24, "#F2A541"), (30, "#FF6B5A")]

DAY_PARTS = {"07": "Ráno", "12": "Poledne", "17": "Odpoledne", "21": "Večer"}
NAP_SECONDS = 30 * 60
WEATHER_REFRESH_MS = 30 * 60 * 1000

MEDIUM = QFont.Weight.Medium
SEMIBOLD = QFont.Weight.DemiBold
ACCENT = QColor(C["accent"])


def temp_color(t: float) -> QColor:
    if t <= TEMP_STOPS[0][0]:
        return QColor(TEMP_STOPS[0][1])
    for (t0, c0), (t1, c1) in zip(TEMP_STOPS, TEMP_STOPS[1:]):
        if t <= t1:
            k = (t - t0) / (t1 - t0)
            a, b = QColor(c0), QColor(c1)
            return QColor(round(a.red() + (b.red() - a.red()) * k),
                          round(a.green() + (b.green() - a.green()) * k),
                          round(a.blue() + (b.blue() - a.blue()) * k))
    return QColor(TEMP_STOPS[-1][1])


def qfont(px, weight=QFont.Weight.Normal, display=False, spacing=0.0):
    f = QFont()
    f.setFamilies(["Segoe UI Variable Display" if display else "Segoe UI Variable Text", "Segoe UI"])
    f.setPixelSize(px)
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return f


def icon_font(px):
    f = QFont("Material Icons")
    f.setPixelSize(px)
    return f


def label(text, px, color, weight=QFont.Weight.Normal, display=False, spacing=0.0, wrap=False):
    lbl = QLabel(text)
    lbl.setFont(qfont(px, weight, display, spacing))
    lbl.setStyleSheet(f"color:{color};")
    lbl.setWordWrap(wrap)
    return lbl


def icon_label(key, px, color):
    lbl = QLabel(ICONS.get(key, ICONS["cloud"]))
    lbl.setFont(icon_font(px))
    lbl.setStyleSheet(f"color:{color};")
    return lbl


def with_alpha(color: QColor, alpha: float) -> QColor:
    c = QColor(color)
    c.setAlphaF(alpha)
    return c


def app_icon() -> QIcon:
    """Domek v zaobleném čtverci v barvě accentu (okno i tray)."""
    size = 128
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(ACCENT)
    p.drawRoundedRect(QRectF(4, 4, size - 8, size - 8), size * 0.28, size * 0.28)
    p.setBrush(QColor("#FFFFFF"))
    p.drawPolygon(QPolygonF([QPointF(size * 0.5, size * 0.2), QPointF(size * 0.78, size * 0.46),
                             QPointF(size * 0.22, size * 0.46)]))
    p.drawRect(QRectF(size * 0.33, size * 0.46, size * 0.34, size * 0.34))
    p.end()
    return QIcon(pm)


def web_icon_png(size: int) -> bytes:
    """Ikona pro plochu telefonu (PWA): domek na jantarovém čtverci přes celou plochu –
    rohy si zaoblí systém sám, domek je uvnitř bezpečné zóny pro maskované ikony."""
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    bg = QLinearGradient(QPointF(0, 0), QPointF(0, size))
    bg.setColorAt(0, QColor("#F7B45A"))
    bg.setColorAt(1, QColor("#E2952F"))
    p.fillRect(QRectF(0, 0, size, size), bg)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#FFFFFF"))
    p.drawPolygon(QPolygonF([QPointF(size * 0.5, size * 0.26), QPointF(size * 0.72, size * 0.47),
                             QPointF(size * 0.28, size * 0.47)]))
    p.drawRect(QRectF(size * 0.365, size * 0.47, size * 0.27, size * 0.25))
    p.end()
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(data)


# ────────────────────────────────────────────────────────────
#  SKLENĚNÉ PRVKY
# ────────────────────────────────────────────────────────────

def paint_glass(p: QPainter, r: QRectF, radius: float, tint: QColor = None, hover=False):
    """Liquid Glass: tmavý podklad, jemná bílá výplň, lesk nahoře a světelná hrana
    zesílená v levém horním a pravém dolním rohu."""
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)

    fill = QLinearGradient(r.topLeft(), r.bottomLeft())
    if tint is not None:
        fill.setColorAt(0, with_alpha(tint.lighter(110 if hover else 104), 0.95))
        fill.setColorAt(1, with_alpha(tint.darker(106), 0.92))
    else:
        p.fillPath(path, GLASS_BASE)
        a_top, a_bottom = GLASS_FILL_HOVER if hover else GLASS_FILL
        fill.setColorAt(0, QColor(255, 255, 255, round(255 * a_top)))
        fill.setColorAt(1, QColor(255, 255, 255, round(255 * a_bottom)))
    p.fillPath(path, fill)

    sheen = QLinearGradient(r.topLeft(), r.bottomLeft())
    sheen.setColorAt(0, QColor(255, 255, 255, 30 if tint is not None else 14))
    sheen.setColorAt(min(1.0, 24 / max(r.height(), 1)), QColor(255, 255, 255, 0))
    p.fillPath(path, sheen)

    rim = QLinearGradient(r.topLeft(), r.bottomRight())
    rim.setColorAt(0.0, QColor(255, 255, 255, 88))
    rim.setColorAt(0.2, QColor(255, 255, 255, 18))
    rim.setColorAt(0.5, QColor(255, 255, 255, 6))
    rim.setColorAt(0.8, QColor(255, 255, 255, 14))
    rim.setColorAt(1.0, QColor(255, 255, 255, 52))
    p.setPen(QPen(rim, 1.0))
    p.drawPath(path)


class GlassPanel(QFrame):
    def __init__(self, radius=26, hoverable=False, parent=None):
        super().__init__(parent)
        self._radius = radius
        self._hover = False
        self._hoverable = hoverable
        if hoverable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, e):
        if self._hoverable:
            self._hover = True
            self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        if self._hoverable:
            self._hover = False
            self.update()
        super().leaveEvent(e)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_glass(p, QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self._radius,
                    hover=self._hover)


class GlassButton(QPushButton):
    """Tlačítko ve tvaru kapsle s volitelnou ikonou; s tint barvou jako zabarvené sklo."""

    def __init__(self, text="", tint: QColor = None, height=40, px=13, weight=MEDIUM,
                 icon_key=None, parent=None):
        super().__init__(text, parent)
        self._tint = tint
        self._icon = ICONS[icon_key] if icon_key else ""
        self._px = px
        self.setFont(qfont(px, weight))
        self.setFixedHeight(height)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fit()

    def _fit(self):
        if not self.text():
            self.setFixedWidth(self.height())
            return
        icon_w = self._px + 12 if self._icon else 0
        self.setMinimumWidth(self.fontMetrics().horizontalAdvance(self.text()) + icon_w + 44)

    def set_content(self, text, tint: QColor = None):
        self.setText(text)
        self._tint = tint
        self._fit()
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        enabled = self.isEnabled()
        paint_glass(p, r, r.height() / 2, tint=self._tint if enabled else None,
                    hover=self.underMouse() and enabled)
        if self._tint is not None and enabled:
            color = QColor("#1A1A1A")
        else:
            color = QColor(C["text_main"] if enabled else C["text_mute"])
        p.setPen(color)

        text_w = p.fontMetrics().horizontalAdvance(self.text()) if self.text() else 0
        icon_px = self._px + 4
        gap = 8 if (self._icon and self.text()) else 0
        icon_w = icon_px if self._icon else 0
        x = r.center().x() - (icon_w + gap + text_w) / 2
        if self._icon:
            p.setFont(icon_font(icon_px))
            p.drawText(QRectF(x, r.top(), icon_w, r.height()), Qt.AlignmentFlag.AlignCenter, self._icon)
        if self.text():
            p.setFont(self.font())
            p.drawText(QRectF(x + icon_w + gap, r.top(), text_w + 2, r.height()),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())


class GlassSwitch(QAbstractButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        on = self.isChecked() and self.isEnabled()
        paint_glass(p, r, r.height() / 2, tint=ACCENT if on else None)
        d = r.height() - 6
        x = r.right() - 3 - d if self.isChecked() else r.left() + 3
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 255 if self.isEnabled() else 90))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))


class ControlButton(TitleBarButton):
    """Ovládání okna: tenká ikona, při najetí kulaté sklo (zavřít = červené)."""

    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self._kind = kind
        self._is_max = False
        self.setFixedSize(40, 36)

    def setMaxState(self, is_max):
        self._is_max = is_max
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QRectF(self.rect()).center()
        hover = self.underMouse()
        if hover:
            bg = QColor(255, 95, 87, 230) if self._kind == "close" else QColor(255, 255, 255, 26)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawEllipse(c, 13, 13)

        if hover and self._kind == "close":
            color = QColor("#FFFFFF")
        else:
            color = QColor(C["text_main"] if hover else C["text_sub"])
        pen = QPen(color, 1.3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        s = 4.5
        if self._kind == "min":
            p.drawLine(QPointF(c.x() - s, c.y()), QPointF(c.x() + s, c.y()))
        elif self._kind == "max":
            if self._is_max:
                p.drawRoundedRect(QRectF(c.x() - s, c.y() - s + 2, 2 * s - 2, 2 * s - 2), 1.8, 1.8)
                back = QPainterPath(QPointF(c.x() - s + 2, c.y() - s))
                back.lineTo(c.x() + s, c.y() - s)
                back.lineTo(c.x() + s, c.y() + s - 2)
                p.drawPath(back)
            else:
                p.drawRoundedRect(QRectF(c.x() - s, c.y() - s, 2 * s, 2 * s), 2.2, 2.2)
        else:
            p.drawLine(QPointF(c.x() - s, c.y() - s), QPointF(c.x() + s, c.y() + s))
            p.drawLine(QPointF(c.x() + s, c.y() - s), QPointF(c.x() - s, c.y() + s))


class GlassTitleBar(TitleBar):
    def __init__(self, parent):
        super().__init__(parent)
        for btn in (self.minBtn, self.maxBtn, self.closeBtn):
            self.hBoxLayout.removeWidget(btn)
            btn.hide()
            btn.deleteLater()
        self.minBtn = ControlButton("min", self)
        self.maxBtn = ControlButton("max", self)
        self.closeBtn = ControlButton("close", self)
        self.minBtn.clicked.connect(self.window().showMinimized)
        self.maxBtn.clicked.connect(lambda: toggleMaxState(self.window()))
        self.closeBtn.clicked.connect(self.window().close)
        self.setFixedHeight(44)
        self.hBoxLayout.setContentsMargins(0, 4, 10, 0)
        for btn in (self.minBtn, self.maxBtn, self.closeBtn):
            self.hBoxLayout.addWidget(btn, 0, Qt.AlignmentFlag.AlignRight)


class RailButton(QWidget):
    """Kulaté ikonové tlačítko kompaktního sidebaru, název v tooltipu."""

    def __init__(self, icon_key, tooltip, on_click, parent=None):
        super().__init__(parent)
        self._icon = ICONS[icon_key]
        self._active = False
        self._hover = False
        self._on_click = on_click
        self.setFixedSize(46, 46)
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_active(self, active):
        self._active = active
        self.update()

    def mousePressEvent(self, _e):
        self._on_click()

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self._active:
            paint_glass(p, r, r.height() / 2, hover=True)
        elif self._hover:
            path = QPainterPath()
            path.addEllipse(r)
            p.fillPath(path, QColor(255, 255, 255, 14))
        if self._active:
            color = ACCENT
        else:
            color = QColor(C["text_main"] if self._hover else C["text_mute"])
        p.setPen(color)
        p.setFont(icon_font(20))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self._icon)


class ActionTile(GlassPanel):
    """Dlaždice rychlé akce; aktivní stav jemně zabarví sklo accentem."""

    def __init__(self, icon_key, title, on_click, parent=None):
        super().__init__(radius=22, hoverable=True, parent=parent)
        self._active = False
        self._on_click = on_click
        self.setFixedHeight(72)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 0, 16, 0)
        lay.setSpacing(12)
        badge = QLabel(ICONS[icon_key])
        badge.setFont(icon_font(19))
        badge.setFixedSize(38, 38)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(f"color:{C['accent']}; background:rgba(242,165,65,0.13);"
                            "border:1px solid rgba(255,255,255,0.10); border-radius:19px;")
        lay.addWidget(badge)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        texts.addStretch()
        self._title = label(title, 13, C["text_main"], MEDIUM)
        self._sub = label("", 11, C["text_mute"])
        self._sub.hide()
        texts.addWidget(self._title)
        texts.addWidget(self._sub)
        texts.addStretch()
        lay.addLayout(texts)
        lay.addStretch()

    def set_text(self, title, sub=""):
        self._title.setText(title)
        self._sub.setText(sub)
        self._sub.setVisible(bool(sub))

    def set_active(self, active):
        self._active = active
        self.update()

    def mousePressEvent(self, _e):
        self._on_click()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self._active:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 22, 22)
            p.fillPath(path, with_alpha(ACCENT, 0.14))
            p.setPen(QPen(with_alpha(ACCENT, 0.45), 1))
            p.drawPath(path)


class OvernightChart(QWidget):
    """Hladká křivka teploty barevná podle teplotní stupnice, s vybledající výplní."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = []
        self.setMinimumHeight(170)

    def set_data(self, data):
        self._data = data or []
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if len(self._data) < 2:
            p.setPen(QColor(C["text_mute"]))
            p.setFont(qfont(13))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Data nejsou k dispozici.")
            return

        temps = [d["temp"] for d in self._data]
        n = len(temps)
        tmin, tmax = min(temps), max(temps)
        span = max(tmax - tmin, 2.0)
        lo, hi = tmin - span * 0.35, tmax + span * 0.15
        pad_x, top, bottom = 16, 30, 28
        base_y = h - bottom
        plot_h = base_y - top
        x0, x1 = pad_x, w - pad_x
        pts = [QPointF(x0 + i * (x1 - x0) / (n - 1), top + (1 - (t - lo) / (hi - lo)) * plot_h)
               for i, t in enumerate(temps)]

        curve = QPainterPath(pts[0])
        for i in range(n - 1):
            prev = pts[i - 1] if i > 0 else pts[i]
            nxt = pts[i + 2] if i + 2 < n else pts[i + 1]
            c1 = pts[i] + (pts[i + 1] - prev) / 6
            c2 = pts[i + 1] - (nxt - pts[i]) / 6
            curve.cubicTo(c1, c2, pts[i + 1])

        line_grad = QLinearGradient(QPointF(x0, 0), QPointF(x1, 0))
        fill_grad = QLinearGradient(QPointF(x0, 0), QPointF(x1, 0))
        for pt, t in zip(pts, temps):
            k = (pt.x() - x0) / (x1 - x0)
            line_grad.setColorAt(k, temp_color(t))
            fill_grad.setColorAt(k, with_alpha(temp_color(t), 0.30))

        area = QPainterPath(curve)
        area.lineTo(pts[-1].x(), base_y)
        area.lineTo(pts[0].x(), base_y)
        area.closeSubpath()
        dpr = self.devicePixelRatioF()
        img = QImage(round(w * dpr), round(h * dpr), QImage.Format.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(Qt.GlobalColor.transparent)
        ip = QPainter(img)
        ip.setRenderHint(QPainter.RenderHint.Antialiasing)
        ip.fillPath(area, fill_grad)
        ip.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        fade = QLinearGradient(QPointF(0, top), QPointF(0, base_y))
        fade.setColorAt(0, QColor(0, 0, 0, 255))
        fade.setColorAt(1, QColor(0, 0, 0, 0))
        ip.fillRect(QRectF(0, 0, w, h), fade)
        ip.end()
        p.drawImage(0, 0, img)

        p.setPen(QPen(QColor(255, 255, 255, 16), 1))
        p.drawLine(QPointF(x0, base_y), QPointF(x1, base_y))

        if lo < 0 < hi:
            zero_y = top + (1 - (0 - lo) / (hi - lo)) * plot_h
            dash = QPen(with_alpha(QColor(TEMP_STOPS[1][1]), 0.45), 1)
            dash.setDashPattern([3, 4])
            p.setPen(dash)
            p.drawLine(QPointF(x0, zero_y), QPointF(x1, zero_y))

        stroke = QPen(line_grad, 2.6)
        stroke.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(stroke)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(curve)

        labeled = set(range(0, n, 2)) | {n - 1, temps.index(tmin), temps.index(tmax)}
        for i in sorted(labeled):
            pt, t = pts[i], temps[i]
            color = temp_color(t)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(14, 16, 21, 230))
            p.drawEllipse(pt, 5.5, 5.5)
            p.setBrush(color)
            p.drawEllipse(pt, 3.5, 3.5)
            p.setPen(color.lighter(112))
            p.setFont(qfont(11, MEDIUM))
            p.drawText(QRectF(pt.x() - 20, pt.y() - 24, 40, 16),
                       Qt.AlignmentFlag.AlignCenter, f"{round(t)}°")

        p.setFont(qfont(10))
        p.setPen(QColor(C["text_mute"]))
        for i in range(0, n, 2):
            p.drawText(QRectF(pts[i].x() - 20, base_y + 8, 40, 16),
                       Qt.AlignmentFlag.AlignCenter, self._data[i]["hour"])


class DayTimeline(QWidget):
    """Náhled zítřka: časová osa dne, zatím bez událostí."""

    HOURS = ("08", "11", "14", "17", "20")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(118)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        step = h / len(self.HOURS)
        p.setFont(qfont(10))
        for i, hour in enumerate(self.HOURS):
            y = step * i + step / 2
            p.setPen(QColor(C["text_mute"]))
            p.drawText(QRectF(0, y - 8, 34, 16),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"{hour}:00")
            p.setPen(QPen(QColor(255, 255, 255, 14), 1))
            p.drawLine(QPointF(44, y), QPointF(w, y))

        text = "Žádné události"
        p.setFont(qfont(12, MEDIUM))
        tw = p.fontMetrics().horizontalAdvance(text) + 28
        pill = QRectF(44 + (w - 44 - tw) / 2, h / 2 - 14, tw, 28)
        path = QPainterPath()
        path.addRoundedRect(pill, 14, 14)
        p.fillPath(path, QColor(22, 24, 30, 235))
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        p.drawPath(path)
        p.setPen(QColor(C["text_sub"]))
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, text)


def parse_when(text):
    try:
        return datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def format_when(dt):
    return f"{dt.day}. {dt.month}. {dt.year} · {dt:%H:%M}"


def czech_plural(n, forms):
    if n == 1:
        return forms[0]
    return forms[1] if 2 <= n <= 4 else forms[2]


def load_cover(name):
    path = core.cover_path(name)
    if path and os.path.exists(path):
        pm = QPixmap(path)
        if not pm.isNull():
            return pm
    return None


def cover_overflow(src, w, h):
    """O kolik px obrázek po oříznutí na výplň přesahuje rámeček (x, y)."""
    if src is None or src.isNull():
        return 0.0, 0.0
    k = max(w / src.width(), h / src.height())
    return src.width() * k - w, src.height() * k - h


def draw_cover(p: QPainter, src, w, h, focus=(0.5, 0.5)):
    """Obrázek oříznutý na výplň (jako CSS cover); focus 0–1 určuje viditelný výřez."""
    if src is not None:
        dpr = p.device().devicePixelRatioF()
        scaled = src.scaled(QSize(max(1, round(w * dpr)), max(1, round(h * dpr))),
                            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                            Qt.TransformationMode.SmoothTransformation)
        scaled.setDevicePixelRatio(dpr)
        sw, sh = scaled.width() / dpr, scaled.height() / dpr
        p.drawPixmap(QPointF((w - sw) * focus[0], (h - sh) * focus[1]), scaled)
        return

    bg = QLinearGradient(QPointF(0, 0), QPointF(w, h))
    bg.setColorAt(0.0, QColor(16, 8, 24))
    bg.setColorAt(0.5, QColor(70, 12, 18))
    bg.setColorAt(1.0, QColor(20, 6, 10))
    p.fillRect(QRectF(0, 0, w, h), bg)
    p.setPen(QPen(QColor(255, 80, 80, 26), 1))
    r = 20
    step_x, step_y = r * 1.5, r * math.sqrt(3)
    for col in range(-1, int(w / step_x) + 2):
        for row in range(-1, int(h / step_y) + 2):
            cx = col * step_x
            cy = row * step_y + (step_y / 2 if col % 2 else 0)
            p.drawPolygon(QPolygonF([QPointF(cx + r * math.cos(math.radians(60 * a)),
                                             cy + r * math.sin(math.radians(60 * a)))
                                     for a in range(6)]))


def timer_focus(t):
    f = (t or {}).get("focus") or (0.5, 0.5)
    return (min(1.0, max(0.0, float(f[0]))), min(1.0, max(0.0, float(f[1]))))


def cover_thumb(name, w, h, radius=8, focus=(0.5, 0.5)):
    dpr = QApplication.instance().devicePixelRatio()
    pm = QPixmap(round(w * dpr), round(h * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, w, h), radius, radius)
    p.setClipPath(clip)
    draw_cover(p, load_cover(name), w, h, focus)
    p.end()
    return pm


class CoverView(QWidget):
    """Horní část karty odpočtu: cover přes celou šířku, dole ztmavený pod názvem.
    V klidu lehce ztlumený, při hoveru se plynule přiblíží a zesvětlí."""

    RADIUS = 22
    MAX_ZOOM = 1.06
    DIM = 0.32

    def __init__(self, parent=None):
        super().__init__(parent)
        self._src = None
        self._focus = (0.5, 0.5)
        self._cache = None
        self._title = ""
        self._meta = ""
        self._hover = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(260)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.setMinimumHeight(96)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_content(self, src, title, meta, focus=(0.5, 0.5)):
        self._src, self._title, self._meta, self._focus = src, title, meta, focus
        self._cache = None
        self.update()

    def set_hover(self, on):
        self._anim.stop()
        self._anim.setStartValue(self._hover)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def _on_anim(self, value):
        self._hover = float(value)
        self.update()

    def paintEvent(self, _e):
        w, h = self.width(), self.height()
        # Cover se kreslí ve větším rozlišení, aby byl i přiblížený ostrý.
        zw, zh = w * self.MAX_ZOOM, h * self.MAX_ZOOM
        if self._cache is None or self._cache[0] != (w, h):
            dpr = self.devicePixelRatioF()
            pm = QPixmap(round(zw * dpr), round(zh * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.GlobalColor.transparent)
            cp = QPainter(pm)
            draw_cover(cp, self._src, zw, zh, self._focus)
            cp.end()
            self._cache = ((w, h), pm)

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0.5, 0.5, w - 1, h + self.RADIUS), self.RADIUS, self.RADIUS)
        p.setClipPath(clip)

        zoom = 1.0 + (self.MAX_ZOOM - 1.0) * self._hover
        dw, dh = w * zoom, h * zoom
        fx, fy = self._focus
        p.drawPixmap(QRectF((w - dw) * fx, (h - dh) * fy, dw, dh), self._cache[1],
                     QRectF(self._cache[1].rect()))
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, round(255 * self.DIM * (1 - self._hover))))

        shade = QLinearGradient(QPointF(0, 0), QPointF(0, h))
        shade.setColorAt(0.0, QColor(10, 11, 15, 40))
        shade.setColorAt(0.45, QColor(10, 11, 15, 0))
        shade.setColorAt(1.0, QColor(10, 11, 15, 225))
        p.fillRect(QRectF(0, 0, w, h), shade)

        pad = 22
        p.setFont(qfont(12, MEDIUM))
        p.setPen(QColor(255, 255, 255, 170))
        p.drawText(QRectF(pad, h - pad - 16, w - 2 * pad, 16),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._meta)
        p.setFont(qfont(26 if w > 360 else 21, SEMIBOLD, display=True))
        p.setPen(QColor(255, 255, 255))
        title = p.fontMetrics().elidedText(self._title, Qt.TextElideMode.ElideRight, w - 2 * pad)
        p.drawText(QRectF(pad, h - pad - 16 - 40, w - 2 * pad, 38),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom, title)


class CoverPicker(QWidget):
    """Náhled coveru v editoru; tažením myší se posouvá viditelný výřez."""

    changed = Signal(object)

    def __init__(self, w, h, parent=None):
        super().__init__(parent)
        self.setFixedSize(w, h)
        self._src = None
        self._focus = (0.5, 0.5)
        self._drag = None

    def set_cover(self, src, focus):
        self._src, self._focus = src, focus
        movable = any(o > 0.5 for o in cover_overflow(src, self.width(), self.height()))
        self.setCursor(Qt.CursorShape.SizeAllCursor if movable else Qt.CursorShape.ArrowCursor)
        self.setToolTip("Táhni obrázkem pro posun výřezu, dvojklik vycentruje" if movable else "")
        self.update()

    def focus(self):
        return self._focus

    def mousePressEvent(self, e):
        self._drag = (e.position(), self._focus)

    def mouseMoveEvent(self, e):
        if self._drag is None:
            return
        start, (fx, fy) = self._drag
        ox, oy = cover_overflow(self._src, self.width(), self.height())
        d = e.position() - start
        if ox > 0.5:
            fx = min(1.0, max(0.0, fx - d.x() / ox))
        if oy > 0.5:
            fy = min(1.0, max(0.0, fy - d.y() / oy))
        self._focus = (fx, fy)
        self.update()

    def mouseReleaseEvent(self, _e):
        if self._drag is not None:
            self._drag = None
            self.changed.emit(self._focus)

    def mouseDoubleClickEvent(self, _e):
        self._focus = (0.5, 0.5)
        self.update()
        self.changed.emit(self._focus)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 12, 12)
        p.setClipPath(clip)
        draw_cover(p, self._src, self.width(), self.height(), self._focus)
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.drawPath(clip)


class CountdownWidget(GlassPanel):
    """Karta odpočtu na přehledu; při více odpočtech se přepíná šipkami."""

    UNITS = (("days", ("den", "dny", "dní")), ("hours", ("hodina", "hodiny", "hodin")),
             ("mins", ("minuta", "minuty", "minut")), ("secs", ("sekunda", "sekundy", "sekund")))

    def __init__(self, on_edit, parent=None):
        super().__init__(radius=22, parent=parent)
        self._timers = []
        self._idx = 0
        self._target = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self._cover = CoverView()
        outer.addWidget(self._cover, 1)

        body = QVBoxLayout()
        body.setContentsMargins(22, 12, 22, 14)
        body.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(icon_label("timer", 15, C["accent"]))
        head.addWidget(label("Odpočet", 13, C["text_sub"], MEDIUM))
        head.addStretch()
        self._btn_prev = GlassButton(icon_key="chevron_left", height=30, px=12)
        self._btn_prev.clicked.connect(lambda: self._step(-1))
        self._pos = label("", 11, C["text_mute"])
        self._btn_next = GlassButton(icon_key="chevron_right", height=30, px=12)
        self._btn_next.clicked.connect(lambda: self._step(1))
        edit = GlassButton(icon_key="edit", height=30, px=12)
        edit.setToolTip("Upravit odpočty")
        edit.clicked.connect(lambda: on_edit(self.current()))
        for wdg in (self._btn_prev, self._pos, self._btn_next, edit):
            head.addWidget(wdg)
        body.addLayout(head)

        nums = QHBoxLayout()
        nums.setSpacing(0)
        self._nums, self._units = {}, {}
        for i, (key, forms) in enumerate(self.UNITS):
            if i:
                sep = label(":", 30, C["text_mute"], display=True)
                nums.addWidget(sep, 0, Qt.AlignmentFlag.AlignTop)
            cell = QVBoxLayout()
            cell.setSpacing(0)
            num = label("--", 34, C["text_main"], SEMIBOLD, display=True)
            unit = label(forms[2], 11, C["text_mute"])
            for lbl in (num, unit):
                lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                cell.addWidget(lbl)
            self._nums[key], self._units[key] = num, unit
            nums.addLayout(cell, 1)
        body.addLayout(nums)
        outer.addLayout(body)

        timer = QTimer(self)
        timer.timeout.connect(self._tick)
        timer.start(1000)

    def enterEvent(self, e):
        self._cover.set_hover(True)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._cover.set_hover(False)
        super().leaveEvent(e)

    def current(self):
        return self._timers[self._idx] if self._timers else None

    def set_timers(self, timers):
        now = datetime.now()
        dated = [(parse_when(t.get("when")), t) for t in timers]
        dated = sorted((d for d in dated if d[0]), key=lambda d: d[0])
        self._timers = [t for _, t in dated]
        upcoming = [i for i, (dt, _) in enumerate(dated) if dt > now]
        self._idx = upcoming[0] if upcoming else max(0, len(self._timers) - 1)
        self._show()

    def _step(self, delta):
        if self._timers:
            self._idx = (self._idx + delta) % len(self._timers)
            self._show()

    def _show(self):
        many = len(self._timers) > 1
        for wdg in (self._btn_prev, self._pos, self._btn_next):
            wdg.setVisible(many)
        t = self.current()
        if t is None:
            self._target = None
            self._cover.set_content(None, "Žádný odpočet", "Přidej ho tužkou vpravo dole")
        else:
            self._target = parse_when(t["when"])
            meta = format_when(self._target)
            if t.get("venue"):
                meta += f" · {t['venue']}"
            self._cover.set_content(load_cover(t.get("cover", "")), t.get("title", ""), meta,
                                    timer_focus(t))
            self._pos.setText(f"{self._idx + 1} / {len(self._timers)}")
        self._tick()

    def _tick(self):
        if self._target is None:
            values = dict.fromkeys(self._nums, None)
        else:
            total = max(0, int((self._target - datetime.now()).total_seconds()))
            values = {"days": total // 86400, "hours": total % 86400 // 3600,
                      "mins": total % 3600 // 60, "secs": total % 60}
        for key, forms in self.UNITS:
            v = values[key]
            self._nums[key].setText("--" if v is None else (str(v) if key == "days" else f"{v:02d}"))
            self._units[key].setText(forms[2] if v is None else czech_plural(v, forms))


class _Bridge(QObject):
    """Přenos výsledků z vedlejších vláken (počasí, API, update) do UI vlákna."""
    call = Signal(object)
    weather = Signal(object)


# ────────────────────────────────────────────────────────────
#  HLAVNÍ OKNO
# ────────────────────────────────────────────────────────────

class HubWindow(AcrylicWindow):

    def __init__(self):
        super().__init__()
        self.setTitleBar(GlassTitleBar(self))
        self.setWindowTitle("Domácí Hub")
        self.setWindowIcon(app_icon())
        self.resize(1120, 780)
        self.setMinimumSize(940, 680)
        self.windowEffect.setAcrylicEffect(self.winId(), ACRYLIC_TINT)

        self._cfg = core.load_config()
        self._lat = float(self._cfg.get("weather_lat", 50.0755))
        self._lon = float(self._cfg.get("weather_lon", 14.4378))
        self._weather = weather_service.load_cache(core.WEATHER_CACHE_FILE)
        self._last_action = "Žádná akce ještě nebyla spuštěna"
        self._quitting = False
        # Časovač vypnutí přežije restart hubu (update, pád) – Windows ho drží dál.
        self._sleep_deadline = core.restore_sleep_deadline(self._cfg)
        self._sleep_active = self._sleep_deadline is not None
        self._muted = bool(core.get_mute())
        self._nap_remaining = None
        self._api_server = None
        self._https_server = None     # stejné API přes HTTPS na portu o 1 vyšším
        self._https_error = ""        # proč HTTPS neběží (ukáže se v Nastavení i na webu)
        self._api_running = False
        self._api_port = int(self._cfg.get("api_port", 8765))
        self._weather_refs = []
        self._charts = []
        self._chart_updated = []

        # Ikony pro web kreslíme předem tady v UI vlákně; server je pak jen posílá.
        self._web_icons = {size: web_icon_png(size) for size in set(ICON_PATHS.values())}

        self._bridge = _Bridge()
        self._bridge.call.connect(lambda fn: fn())
        self._bridge.weather.connect(self._on_weather)

        self._nap_timer = QTimer(self)
        self._nap_timer.timeout.connect(self._nap_tick)

        self._tray = self._build_tray()

        root = QHBoxLayout(self)
        root.setContentsMargins(14, 14, 0, 14)
        root.setSpacing(0)
        self._sidebar = self._build_sidebar()
        root.addWidget(self._sidebar)
        root.addWidget(self._build_main(), 1)
        self.titleBar.raise_()

        self._set_active("overview")
        self._sync_sleep_ui()
        self._sync_mute_tile()
        self._render_weather()
        self._tick()

        mute_timer = QTimer(self)
        mute_timer.timeout.connect(self._poll_mute)
        mute_timer.start(2000)

        clock = QTimer(self)
        clock.timeout.connect(self._tick)
        clock.start(1000)
        weather_timer = QTimer(self)
        weather_timer.timeout.connect(self._fetch_weather)
        weather_timer.start(WEATHER_REFRESH_MS)
        QTimer.singleShot(300, self._fetch_weather)
        if self._cfg.get("api_enabled", True):
            QTimer.singleShot(500, self._start_api_server)
        QTimer.singleShot(1000, lambda: self._check_updates(manual=False))

    @property
    def start_minimized(self) -> bool:
        return ("--minimized" in sys.argv[1:] and self._cfg.get("minimize_to_tray", True)
                and self._tray is not None)

    def showEvent(self, e):
        super().showEvent(e)
        # S Qt ≥ 6.10 okno není plně bezrámové a Windows by přes vlastní ovládání
        # kreslil i nativní tlačítka – bez WS_SYSMENU je nevykreslí.
        hwnd = int(self.winId())
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
        if style & win32con.WS_SYSMENU:
            win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE, style & ~win32con.WS_SYSMENU)
            win32gui.SetWindowPos(hwnd, None, 0, 0, 0, 0,
                                  win32con.SWP_NOMOVE | win32con.SWP_NOSIZE |
                                  win32con.SWP_NOZORDER | win32con.SWP_FRAMECHANGED)

    # ── Kostra: sidebar, hlavička, stránky, stavový řádek ────

    def _build_sidebar(self):
        bar = GlassPanel(radius=36)
        bar.setFixedWidth(72)
        lay = QVBoxLayout(bar)
        lay.setContentsMargins(13, 18, 13, 13)
        lay.setSpacing(8)

        chip = QLabel(ICONS["home"])
        chip.setFont(icon_font(19))
        chip.setFixedSize(46, 46)
        chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chip.setToolTip("Domácí Hub")
        chip.setStyleSheet(
            "color:#1A1A1A; border-radius:23px; border:1px solid rgba(255,255,255,0.35);"
            "background:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #FFC978, stop:1 #E8901F);")
        lay.addWidget(chip)
        lay.addSpacing(18)

        self._nav = {}
        for key, icon_key, text in core.NAV_ITEMS:
            item = RailButton(icon_key, text, lambda k=key: self._set_active(k))
            self._nav[key] = item
            lay.addWidget(item)
        lay.addStretch()
        lay.addWidget(RailButton("refresh", f"Zkontrolovat aktualizace · v{VERSION}",
                                 self._manual_check_updates))
        return bar

    def _build_main(self):
        main = QWidget()
        lay = QVBoxLayout(main)
        lay.setContentsMargins(26, 44, 20, 0)
        lay.setSpacing(22)
        lay.addLayout(self._build_header())

        self._stack = QStackedWidget()
        self._pages = {
            "overview":  self._build_page_overview(),
            "evening":   self._build_page_evening(),
            "weather":   self._build_page_weather(),
            "timers":    self._build_page_timers(),
            "rainmeter": self._build_page_rainmeter(),
            "settings":  self._build_page_settings(),
        }
        for page in self._pages.values():
            self._stack.addWidget(page)
        lay.addWidget(self._stack, 1)

        status = QHBoxLayout()
        status.setContentsMargins(4, 0, 0, 6)
        status.setSpacing(6)
        self._status_icon = icon_label("done", 13, C["text_mute"])
        self._status_lbl = label(f"Připraveno  (v{VERSION})", 11, C["text_mute"])
        status.addWidget(self._status_icon)
        status.addWidget(self._status_lbl)
        status.addStretch()
        lay.addLayout(status)
        return main

    def _build_header(self):
        row = QHBoxLayout()
        left = QVBoxLayout()
        left.setSpacing(2)
        self._lbl_date = label("", 12, C["text_mute"], MEDIUM, spacing=1.2)
        self._lbl_greeting = label("", 26, C["text_main"], SEMIBOLD, display=True)
        left.addStretch()
        left.addWidget(self._lbl_date)
        left.addWidget(self._lbl_greeting)
        row.addLayout(left, 1)

        right = QHBoxLayout()
        right.setSpacing(18)
        self._lbl_clock = label("--:--", 48, C["text_main"], QFont.Weight.Light, display=True)
        self._btn_cta = GlassButton("Spustit večerní rutinu", tint=ACCENT, height=42,
                                    weight=SEMIBOLD)
        self._btn_cta.clicked.connect(self._on_cta)
        right.addWidget(self._btn_cta, 0, Qt.AlignmentFlag.AlignBottom)
        right.addWidget(self._lbl_clock, 0, Qt.AlignmentFlag.AlignBottom)
        row.addLayout(right)
        return row

    def _set_active(self, key):
        for k, item in self._nav.items():
            item.set_active(k == key)
        # Překreslit celý panel – samotné tlačítko na průsvitném okně občas nechá staré zvýraznění.
        self._sidebar.update()
        self._stack.setCurrentWidget(self._pages[key])

    def _status(self, msg, color=None, icon_key="done"):
        color = color or C["text_mute"]
        self._status_icon.setText(ICONS[icon_key])
        self._status_icon.setStyleSheet(f"color:{color};")
        self._status_lbl.setText(msg)
        self._status_lbl.setStyleSheet(f"color:{color};")
        self._last_action = msg

    # ── Pomocné stavební bloky ───────────────────────────────

    def _page_container(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        content.setObjectName("page")
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 10, 16)
        lay.setSpacing(16)
        scroll.setWidget(content)
        return scroll, lay

    def _widget_header(self, icon_key, text, trailing=""):
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(icon_label(icon_key, 15, C["accent"]))
        row.addWidget(label(text, 13, C["text_sub"], MEDIUM))
        row.addStretch()
        if trailing:
            row.addWidget(label(trailing, 11, C["text_mute"]))
        return row

    def _card(self, icon_key, title, trailing=""):
        card = GlassPanel()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(22, 18, 22, 20)
        lay.setSpacing(12)
        head = self._widget_header(icon_key, title, trailing)
        lay.addLayout(head)
        return card, lay, head

    def _chip(self, icon_key):
        chip = QFrame()
        chip.setObjectName("chip")
        lay = QHBoxLayout(chip)
        lay.setContentsMargins(10, 5, 12, 5)
        lay.setSpacing(6)
        lay.addWidget(icon_label(icon_key, 14, C["text_mute"]))
        text = label("--", 12, C["text_sub"])
        lay.addWidget(text)
        return chip, text

    def _setting_row(self, title, sub, control):
        row = QHBoxLayout()
        row.setSpacing(16)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(label(title, 13, C["text_main"], MEDIUM))
        if sub:
            texts.addWidget(label(sub, 11, C["text_mute"], wrap=True))
        row.addLayout(texts, 1)
        row.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        return row

    def _line_edit(self, text="", placeholder=""):
        edit = QLineEdit(text)
        edit.setObjectName("glassInput")
        edit.setPlaceholderText(placeholder)
        edit.setFont(qfont(13))
        edit.setFixedHeight(40)
        return edit

    # ── Stránka: Přehled ─────────────────────────────────────

    def _build_page_overview(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        page = QWidget()
        page.setObjectName("page")
        grid = QGridLayout(page)
        grid.setContentsMargins(0, 0, 10, 16)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(16)
        grid.addWidget(self._build_weather_widget("Zítra"), 0, 0)
        grid.addWidget(self._build_calendar_widget(), 0, 1)
        grid.addWidget(self._build_chart_widget(), 1, 0)
        self._countdown = CountdownWidget(self._edit_countdown)
        self._countdown.set_timers(self._cfg.get("countdowns", []))
        core.publish_rainmeter_event(self._cfg.get("countdowns", []))
        grid.addWidget(self._countdown, 1, 1)
        grid.addLayout(self._build_quick_actions(), 2, 0, 1, 2)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        grid.setRowStretch(1, 1)
        scroll.setWidget(page)
        return scroll

    def _build_weather_widget(self, title, refreshable=False):
        card, lay, head = self._card("partly_cloudy", title)
        lay.setSpacing(14)
        if refreshable:
            btn = GlassButton(icon_key="refresh", height=30, px=12)
            btn.setToolTip("Aktualizovat počasí")
            btn.clicked.connect(self._refresh_weather_now)
            head.addWidget(btn)

        top = QHBoxLayout()
        top.setSpacing(16)
        icon = icon_label("cloud", 46, C["accent"])
        top.addWidget(icon)
        info = QVBoxLayout()
        info.setSpacing(0)
        temp = label("--° / --°", 30, C["text_main"], SEMIBOLD, display=True)
        desc = label("Načítám předpověď…", 13, C["text_sub"])
        info.addStretch()
        info.addWidget(temp)
        info.addWidget(desc)
        info.addStretch()
        top.addLayout(info)
        top.addStretch()

        inset = QFrame()
        inset.setObjectName("inset")
        il = QHBoxLayout(inset)
        il.setContentsMargins(8, 10, 8, 10)
        il.setSpacing(0)
        hours = []
        for hour, part in DAY_PARTS.items():
            col = QVBoxLayout()
            col.setSpacing(3)
            h_name = label(part, 11, C["text_mute"])
            h_icon = icon_label("cloud", 20, C["text_sub"])
            h_temp = label("--°", 14, C["text_main"], SEMIBOLD)
            h_precip = label("", 10, C["frost"])
            for wdg in (h_name, h_icon, h_temp, h_precip):
                wdg.setAlignment(Qt.AlignmentFlag.AlignCenter)
                col.addWidget(wdg)
            holder = QWidget()
            holder.setFixedWidth(76)
            holder.setLayout(col)
            il.addWidget(holder)
            hours.append((hour, h_icon, h_temp, h_precip))
        top.addWidget(inset)
        lay.addLayout(top)
        lay.addStretch()

        chips = QHBoxLayout()
        chips.setSpacing(8)
        precip_chip, precip = self._chip("rain")
        wind_chip, wind = self._chip("wind")
        sunrise_chip, sunrise = self._chip("sunrise")
        for chip in (precip_chip, wind_chip, sunrise_chip):
            chips.addWidget(chip)
        chips.addStretch()
        lay.addLayout(chips)

        self._weather_refs.append({"icon": icon, "temp": temp, "desc": desc, "precip": precip,
                                   "wind": wind, "sunrise": sunrise, "hours": hours})
        return card

    def _build_calendar_widget(self):
        card, lay, _ = self._card("calendar", "Kalendář", "nepřipojený")
        lay.setSpacing(10)
        lay.addWidget(label(core.czech_day_title(datetime.now() + timedelta(days=1)),
                            17, C["text_main"], SEMIBOLD, display=True))
        lay.addWidget(DayTimeline(), 1)
        cal = GlassButton("Připojit Google / Outlook", height=34, px=12, weight=QFont.Weight.Normal)
        cal.setEnabled(False)
        lay.addWidget(cal, 0, Qt.AlignmentFlag.AlignLeft)
        return card

    def _build_chart_widget(self):
        card, lay, head = self._card("schedule", "Teplota přes noc")
        lay.setSpacing(6)
        lay.setContentsMargins(22, 18, 22, 14)
        updated = label("", 11, C["text_mute"])
        head.addWidget(updated)
        chart = OvernightChart()
        lay.addWidget(chart, 1)
        self._charts.append(chart)
        self._chart_updated.append(updated)
        return card

    def _build_quick_actions(self):
        row = QHBoxLayout()
        row.setSpacing(16)
        self._tile_nap = ActionTile("moon", "Spánek za 30 min", self._on_nap_tile)
        self._tile_mute = ActionTile("volume_off", "Ztlumit zvuk", self._toggle_mute)
        row.addWidget(self._tile_nap, 1)
        row.addWidget(self._tile_mute, 1)

        add = QFrame()
        add.setObjectName("addTile")
        add.setFixedHeight(72)
        al = QHBoxLayout(add)
        al.addStretch()
        al.addWidget(icon_label("add", 18, C["text_mute"]))
        al.addWidget(label("Přidat akci", 13, C["text_mute"]))
        al.addStretch()
        row.addWidget(add, 1)
        return row

    # ── Stránka: Večerní rutina ──────────────────────────────

    def _build_page_evening(self):
        scroll, lay = self._page_container()

        card, cl, _ = self._card("moon", "Večerní rutina")
        row = QHBoxLayout()
        left = QVBoxLayout()
        left.setSpacing(0)
        left.addWidget(label("Vypnout PC za", 13, C["text_sub"]))
        self._lbl_minutes = label("", 40, C["text_main"], SEMIBOLD, display=True)
        left.addWidget(self._lbl_minutes)
        row.addLayout(left)
        row.addStretch()
        self._lbl_until = label("", 13, C["text_mute"])
        row.addWidget(self._lbl_until, 0, Qt.AlignmentFlag.AlignBottom)
        cl.addLayout(row)

        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(3, 36)
        self._slider.setPageStep(3)
        self._slider.setValue(max(3, min(36, round(int(self._cfg.get("sleep_minutes", 90)) / 5))))
        self._slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self._slider.valueChanged.connect(self._on_slider)
        cl.addWidget(self._slider)
        scale = QHBoxLayout()
        scale.addWidget(label("15 min", 11, C["text_mute"]))
        scale.addStretch()
        scale.addWidget(label("3 h", 11, C["text_mute"]))
        cl.addLayout(scale)
        cl.addSpacing(6)

        btns = QHBoxLayout()
        btns.setSpacing(10)
        self._btn_sleep = GlassButton("Spustit večerní režim", tint=ACCENT, height=46, px=14,
                                      weight=SEMIBOLD)
        self._btn_sleep.clicked.connect(self.start_sleep)
        self._btn_cancel = GlassButton("Zrušit", icon_key="block", height=46, px=14)
        self._btn_cancel.clicked.connect(self.cancel_sleep)
        btns.addWidget(self._btn_sleep, 1)
        btns.addWidget(self._btn_cancel)
        cl.addLayout(btns)
        lay.addWidget(card)

        card2, dl, _ = self._card("folder", "Dimmer")
        dl.addWidget(label("Při spuštění večerního režimu se spustí Dimmer, který ztmaví monitor. "
                           "Zrušení režimu ho zase ukončí.", 12, C["text_sub"], wrap=True))
        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        self._entry_dimmer = self._line_edit(self._cfg.get("dimmer_path", ""), "Cesta k Dimmer.exe")
        browse = GlassButton(icon_key="folder", height=40, px=14)
        browse.setToolTip("Vybrat Dimmer.exe")
        browse.clicked.connect(self._browse_dimmer)
        save = GlassButton("Uložit cestu", height=40)
        save.clicked.connect(self._save_dimmer_path)
        path_row.addWidget(self._entry_dimmer, 1)
        path_row.addWidget(browse)
        path_row.addWidget(save)
        dl.addLayout(path_row)
        lay.addWidget(card2)
        lay.addStretch()

        self._on_slider(self._slider.value())
        return scroll

    # ── Stránka: Počasí ──────────────────────────────────────

    def _build_page_weather(self):
        scroll, lay = self._page_container()
        city = self._cfg.get("weather_city", "Praha")
        lay.addWidget(self._build_weather_widget(f"Zítřejší předpověď · {city}", refreshable=True))
        lay.addWidget(self._build_chart_widget(), 1)
        return scroll

    # ── Stránka: Rainmeter ───────────────────────────────────

    def _build_page_rainmeter(self):
        scroll, lay = self._page_container()
        card, cl, _ = self._card("widgets", "Rainmeter widget")
        skin_dir = core.RAINMETER_SKIN_DIR
        if os.path.isdir(skin_dir):
            cl.addWidget(label("Widget je nainstalovaný.", 15, C["text_main"], SEMIBOLD))
            cl.addWidget(label(skin_dir, 12, C["text_sub"], wrap=True))
            btn = GlassButton("Otevřít složku se skinem", icon_key="folder")
            btn.clicked.connect(lambda: os.startfile(skin_dir))
            cl.addWidget(btn, 0, Qt.AlignmentFlag.AlignLeft)
        else:
            cl.addWidget(label("Widget zatím není nainstalovaný v této instalaci Rainmeteru.",
                               15, C["text_main"], SEMIBOLD, wrap=True))
            cl.addWidget(label("Instalace: zkopíruj DomacíHub.ini do složky "
                               "Dokumenty\\Rainmeter\\Skins\\DomacíHub\\ a v Rainmeteru dej "
                               "Manage → Skins → Load (podrobně v INSTALACE.md).",
                               12, C["text_sub"], wrap=True))
            if os.path.exists(core.RAINMETER_INI):
                btn = GlassButton("Otevřít DomacíHub.ini", icon_key="folder")
                btn.clicked.connect(lambda: os.startfile(core.RAINMETER_INI))
                cl.addWidget(btn, 0, Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(card)
        lay.addStretch()
        return scroll

    # ── Stránka: Nastavení ───────────────────────────────────

    def _build_page_settings(self):
        scroll, lay = self._page_container()

        api, al, _ = self._card("api", "API pro telefon")
        al.addWidget(label("Ovládej hub z telefonu přes lokální síť.", 12, C["text_sub"]))
        self._switch_api = GlassSwitch()
        self._switch_api.setChecked(self._cfg.get("api_enabled", True))
        self._switch_api.toggled.connect(self._toggle_api_setting)
        al.addLayout(self._setting_row("Povolit API na startu",
                                       "API se spustí automaticky s aplikací.", self._switch_api))
        port_row = QHBoxLayout()
        port_row.setSpacing(10)
        port_row.addWidget(label("Port", 13, C["text_main"], MEDIUM))
        self._entry_port = self._line_edit(str(self._cfg.get("api_port", 8765)))
        self._entry_port.setValidator(QIntValidator(1, 65535, self))
        self._entry_port.setFixedWidth(110)
        port_row.addWidget(self._entry_port)
        port_row.addStretch()
        self._lbl_api = label("API: vypnuto", 12, C["text_sub"])
        port_row.addWidget(self._lbl_api)
        self._btn_api = GlassButton("Spustit API", height=40)
        self._btn_api.clicked.connect(self._toggle_api_server)
        port_row.addWidget(self._btn_api)
        al.addLayout(port_row)
        lay.addWidget(api)

        weather, wl, _ = self._card("partly_cloudy", "Počasí")
        wl.addWidget(label("Město pro předpověď – napiš název a dej Najít.", 12, C["text_sub"]))
        city_row = QHBoxLayout()
        city_row.setSpacing(10)
        self._entry_city = self._line_edit(self._cfg.get("weather_city", ""), "Např. Brno")
        self._entry_city.returnPressed.connect(self._search_city)
        city_row.addWidget(self._entry_city, 1)
        btn_city = GlassButton("Najít", icon_key="search", height=40)
        btn_city.clicked.connect(self._search_city)
        city_row.addWidget(btn_city)
        wl.addLayout(city_row)
        self._lbl_city = label(self._city_text(), 12, C["text_sub"])
        wl.addWidget(self._lbl_city)
        lay.addWidget(weather)

        behavior, bl, _ = self._card("settings", "Chování aplikace")
        self._switch_autostart = GlassSwitch()
        self._switch_autostart.setChecked(autostart.is_enabled())
        self._switch_autostart.setEnabled(autostart.WINREG_AVAILABLE)
        self._switch_autostart.toggled.connect(self._toggle_autostart)
        bl.addLayout(self._setting_row("Spustit automaticky při startu Windows",
                                       "Po přihlášení se hub spustí rovnou do systémové lišty.",
                                       self._switch_autostart))
        self._switch_tray = GlassSwitch()
        self._switch_tray.setChecked(self._tray is not None and self._cfg.get("minimize_to_tray", True))
        self._switch_tray.setEnabled(self._tray is not None)
        self._switch_tray.toggled.connect(self._toggle_minimize_to_tray)
        bl.addLayout(self._setting_row("Zavřít okno = skrýt do lišty",
                                       "Křížek a minimalizace hub neukončí, jen ho schovají.",
                                       self._switch_tray))
        lay.addWidget(behavior)

        about, abl, _ = self._card("done", "O aplikaci")
        row = QHBoxLayout()
        row.addWidget(label(f"Domácí Hub v{VERSION}", 13, C["text_main"], MEDIUM))
        row.addStretch()
        upd = GlassButton("Zkontrolovat aktualizace", icon_key="refresh", height=38)
        upd.clicked.connect(self._manual_check_updates)
        row.addWidget(upd)
        abl.addLayout(row)
        lay.addWidget(about)

        save = GlassButton("Uložit nastavení", tint=ACCENT, height=42, weight=SEMIBOLD,
                           icon_key="save")
        save.clicked.connect(self._save_settings)
        lay.addWidget(save, 0, Qt.AlignmentFlag.AlignRight)
        lay.addStretch()
        return scroll

    # ── Stránka: Odpočty ─────────────────────────────────────

    def _build_page_timers(self):
        scroll, lay = self._page_container()

        lst, ll, _ = self._card("timer", "Odpočty")
        self._timer_rows = QVBoxLayout()
        self._timer_rows.setSpacing(8)
        ll.addLayout(self._timer_rows)
        lay.addWidget(lst)

        form, fl, head = self._card("edit", "Editor")
        self._form_mode = label("", 11, C["text_mute"])
        head.addWidget(self._form_mode)
        fields = QGridLayout()
        fields.setHorizontalSpacing(16)
        fields.setVerticalSpacing(10)
        self._in_title = self._line_edit(placeholder="Avengers: Doomsday")
        self._in_venue = self._line_edit(placeholder="Olympia")
        self._in_when = self._line_edit(placeholder="17.12.2026 21:00")
        for row, (name, edit) in enumerate((("Název", self._in_title), ("Místo", self._in_venue),
                                            ("Datum a čas", self._in_when))):
            fields.addWidget(label(name, 13, C["text_main"], MEDIUM), row, 0)
            fields.addWidget(edit, row, 1)
        fields.addWidget(label("Cover", 13, C["text_main"], MEDIUM), 3, 0,
                         Qt.AlignmentFlag.AlignTop)
        cover_row = QHBoxLayout()
        cover_row.setSpacing(10)
        self._cover_preview = CoverPicker(320, 150)
        self._cover_preview.changed.connect(self._on_focus_changed)
        cover_row.addWidget(self._cover_preview)
        cover_btns = QVBoxLayout()
        cover_btns.setSpacing(8)
        pick = GlassButton("Vybrat obrázek", icon_key="image", height=36, px=12)
        pick.clicked.connect(self._pick_cover)
        drop = GlassButton("Odebrat", icon_key="block", height=36, px=12)
        drop.clicked.connect(lambda: self._set_form_cover(""))
        cover_btns.addWidget(pick)
        cover_btns.addWidget(drop)
        cover_btns.addStretch()
        cover_btns.addWidget(label("Táhni obrázkem pro posun výřezu,\ndvojklik ho vycentruje.",
                                   11, C["text_mute"]))
        cover_row.addLayout(cover_btns)
        cover_row.addStretch()
        fields.addLayout(cover_row, 3, 1)
        url_row = QHBoxLayout()
        url_row.setSpacing(10)
        self._in_cover_url = self._line_edit(placeholder="nebo vlož odkaz na obrázek z webu…")
        self._in_cover_url.returnPressed.connect(self._download_cover)
        self._btn_cover_url = GlassButton("Stáhnout", icon_key="refresh", height=40, px=12)
        self._btn_cover_url.clicked.connect(self._download_cover)
        url_row.addWidget(self._in_cover_url, 1)
        url_row.addWidget(self._btn_cover_url)
        fields.addLayout(url_row, 4, 1)
        fields.setColumnStretch(1, 1)
        fl.addLayout(fields)

        btns = QHBoxLayout()
        new = GlassButton("Nový odpočet", icon_key="add", height=42)
        new.clicked.connect(lambda: self._load_form(None))
        save = GlassButton("Uložit odpočet", tint=ACCENT, height=42, weight=SEMIBOLD,
                           icon_key="save")
        save.clicked.connect(self._save_countdown)
        btns.addWidget(new)
        btns.addStretch()
        btns.addWidget(save)
        fl.addLayout(btns)
        lay.addWidget(form)
        lay.addStretch()

        self._load_form(None)
        self._rebuild_timer_rows()
        return scroll

    def _rebuild_timer_rows(self):
        while self._timer_rows.count():
            old = self._timer_rows.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        timers = self._cfg.get("countdowns", [])
        if not timers:
            self._timer_rows.addWidget(label("Zatím žádný odpočet.", 12, C["text_mute"]))
        for t in timers:
            row = QFrame()
            row.setObjectName("inset")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(10, 8, 10, 8)
            rl.setSpacing(12)
            thumb = QLabel()
            thumb.setPixmap(cover_thumb(t.get("cover", ""), 80, 45, focus=timer_focus(t)))
            rl.addWidget(thumb)
            texts = QVBoxLayout()
            texts.setSpacing(1)
            texts.addWidget(label(t.get("title", ""), 13, C["text_main"], MEDIUM))
            when = parse_when(t.get("when"))
            meta = format_when(when) if when else "neplatné datum"
            if t.get("venue"):
                meta += f" · {t['venue']}"
            texts.addWidget(label(meta, 11, C["text_mute"]))
            rl.addLayout(texts, 1)
            edit = GlassButton(icon_key="edit", height=32, px=12)
            edit.setToolTip("Upravit")
            edit.clicked.connect(lambda _=False, t=t: self._load_form(t))
            delete = GlassButton(icon_key="delete", height=32, px=12)
            delete.setToolTip("Smazat")
            delete.clicked.connect(lambda _=False, t=t: self._delete_countdown(t))
            rl.addWidget(edit)
            rl.addWidget(delete)
            self._timer_rows.addWidget(row)

    def _load_form(self, t):
        self._editing = t
        self._form_mode.setText("Úprava" if t else "Nový")
        when = parse_when(t.get("when")) if t else None
        self._in_title.setText(t.get("title", "") if t else "")
        self._in_venue.setText(t.get("venue", "") if t else "")
        self._in_when.setText(when.strftime("%d.%m.%Y %H:%M") if when else "")
        self._set_form_cover(t.get("cover", "") if t else "", timer_focus(t))
        self._in_cover_url.clear()

    def _set_form_cover(self, name, focus=(0.5, 0.5)):
        self._form_cover = name
        self._form_focus = focus
        self._cover_preview.set_cover(load_cover(name), focus)

    def _on_focus_changed(self, focus):
        self._form_focus = focus

    def _pick_cover(self):
        path, _ = QFileDialog.getOpenFileName(self, "Vyber cover", "",
                                              "Obrázky (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            return
        if QPixmap(path).isNull():
            self._status("Obrázek se nepodařilo načíst.", C["err"], "warning")
            return
        try:
            self._set_form_cover(core.import_cover(path))
        except OSError:
            self._status("Obrázek se nepodařilo zkopírovat.", C["err"], "warning")

    def _download_cover(self):
        url = self._in_cover_url.text().strip()
        if not url:
            return
        self._btn_cover_url.setEnabled(False)
        self._status("Stahuji obrázek…", C["text_mute"], "refresh")

        def work():
            try:
                name, err = core.download_cover(url), None
            except ValueError as e:
                name, err = None, str(e)
            except OSError as e:
                name, err = None, f"Stažení selhalo ({getattr(e, 'reason', e)})"
            self._bridge.call.emit(lambda: finish(name, err))

        def finish(name, err):
            self._btn_cover_url.setEnabled(True)
            if err or load_cover(name) is None:
                self._status(err or "Obrázek se nepodařilo načíst.", C["err"], "warning")
                return
            self._set_form_cover(name)
            self._in_cover_url.clear()
            self._status("Obrázek stažen – ulož odpočet.", C["ok"], "done")

        threading.Thread(target=work, daemon=True).start()

    def _save_countdown(self):
        title = self._in_title.text().strip()
        raw = re.sub(r"\s*\.\s*", ".", self._in_when.text().strip())
        try:
            when = datetime.strptime(raw, "%d.%m.%Y %H:%M")
        except ValueError:
            self._status("Datum zadej jako 17.12.2026 21:00.", C["err"], "warning")
            return
        if not title:
            self._status("Vyplň název odpočtu.", C["err"], "warning")
            return
        entry = {"title": title, "venue": self._in_venue.text().strip(),
                 "when": when.isoformat(timespec="minutes"), "cover": self._form_cover,
                 "focus": [round(v, 3) for v in self._form_focus]}
        timers = self._cfg.setdefault("countdowns", [])
        if any(t is self._editing for t in timers):
            self._editing.update(entry)
        else:
            timers.append(entry)
        self._persist_countdowns(f"Odpočet „{title}“ uložen.")
        self._load_form(None)

    def _delete_countdown(self, t):
        self._cfg["countdowns"].remove(t)
        if self._editing is t:
            self._load_form(None)
        self._persist_countdowns(f"Odpočet „{t.get('title', '')}“ smazán.")

    def _persist_countdowns(self, msg):
        if core.save_config(self._cfg):
            self._status(msg, C["ok"], "done")
        else:
            self._status("Nepodařilo se uložit.", C["err"], "warning")
        self._rebuild_timer_rows()
        self._countdown.set_timers(self._cfg["countdowns"])
        core.publish_rainmeter_event(self._cfg["countdowns"])

    def _edit_countdown(self, t):
        self._load_form(t)
        self._set_active("timers")

    # ── Hodiny ───────────────────────────────────────────────

    def _tick(self):
        now = datetime.now()
        self._lbl_clock.setText(now.strftime("%H:%M"))
        self._lbl_date.setText(core.czech_date_header(now))
        self._lbl_greeting.setText(core.greeting(now, self._cfg.get("user_name", "")))
        if not self._sleep_active:
            self._lbl_until.setText(f"Vypnutí v {core.shutdown_time_text(self._minutes(), now)}")

    # ── Večerní režim ────────────────────────────────────────

    def _minutes(self) -> int:
        return self._slider.value() * 5

    def _on_slider(self, value):
        mins = value * 5
        self._lbl_minutes.setText(f"{mins} min")
        if not self._sleep_active:
            self._lbl_until.setText(f"Vypnutí v {core.shutdown_time_text(mins)}")

    def _on_cta(self):
        if self._sleep_active:
            self.cancel_sleep()
        else:
            self.start_sleep()

    def start_sleep(self):
        mins = self._minutes()
        if not core.schedule_shutdown(mins):
            self._status("Nepodařilo se spustit časovač (spusť jako správce).", C["err"], "warning")
            return
        dimmer = core.start_dimmer(self._entry_dimmer.text().strip())
        self._sleep_active = True
        self._sleep_deadline = datetime.now() + timedelta(minutes=mins)
        self._cfg["sleep_minutes"] = mins
        self._cfg["sleep_deadline"] = self._sleep_deadline.isoformat(timespec="seconds")
        core.save_config(self._cfg)
        self._sync_sleep_ui()
        self._status(f"Spuštěno: {mins} min{dimmer}", C["ok"], "schedule")

    def cancel_sleep(self):
        core.cancel_shutdown()
        self._sleep_active = False
        self._sleep_deadline = None
        self._cfg.pop("sleep_deadline", None)
        core.save_config(self._cfg)
        self._sync_sleep_ui()
        self._status("Časovač zrušen – monitor probuzen.", C["warn"], "warning")

    def _sync_sleep_ui(self):
        if self._sleep_active:
            until = self._sleep_deadline.strftime("%H:%M")
            self._btn_cta.set_content("Zrušit večerní režim")
            self._btn_sleep.set_content(f"Aktivní · vypnutí v {until}", ACCENT)
            self._btn_sleep.setEnabled(False)
            self._btn_cancel.setEnabled(True)
            self._slider.setEnabled(False)
            self._lbl_until.setText(f"Vypnutí v {until}")
        else:
            self._btn_cta.set_content("Spustit večerní rutinu", ACCENT)
            self._btn_sleep.set_content("Spustit večerní režim", ACCENT)
            self._btn_sleep.setEnabled(True)
            self._btn_cancel.setEnabled(False)
            self._slider.setEnabled(True)
            self._on_slider(self._slider.value())

    def _browse_dimmer(self):
        path, _ = QFileDialog.getOpenFileName(self, "Vyber Dimmer.exe", "",
                                              "Spustitelné soubory (*.exe);;Vše (*.*)")
        if path:
            self._entry_dimmer.setText(os.path.normpath(path))

    def _save_dimmer_path(self):
        self._cfg["dimmer_path"] = self._entry_dimmer.text().strip()
        if core.save_config(self._cfg):
            self._status("Cesta uložena.", C["ok"], "done")
        else:
            self._status("Nepodařilo se uložit.", C["err"], "warning")

    # ── Rychlé akce ──────────────────────────────────────────

    def _on_nap_tile(self):
        if self._nap_remaining is None:
            self._nap_remaining = NAP_SECONDS
            self._tile_nap.set_active(True)
            self._update_nap_tile()
            self._nap_timer.start(1000)
        else:
            self._stop_nap()
            self._status("Uspání zrušeno.", C["warn"], "warning")

    def _nap_tick(self):
        self._nap_remaining -= 1
        if self._nap_remaining <= 0:
            self._stop_nap()
            core.suspend_pc()
            self._status("PC uspán.", C["ok"], "done")
        else:
            self._update_nap_tile()

    def _update_nap_tile(self):
        m, s = divmod(self._nap_remaining, 60)
        self._tile_nap.set_text(f"Uspání za {m:02d}:{s:02d}", "klikni pro zrušení")

    def _stop_nap(self):
        self._nap_timer.stop()
        self._nap_remaining = None
        self._tile_nap.set_active(False)
        self._tile_nap.set_text("Spánek za 30 min")

    def _toggle_mute(self):
        current = core.get_mute()
        if current is not None:
            self._muted = current           # skutečný stav – mohl se změnit mimo hub
        if not core.set_mute(not self._muted):
            self._status("Nepodařilo se přepnout zvuk.", C["err"], "warning")
            return
        self._muted = not self._muted
        self._sync_mute_tile()

    def _sync_mute_tile(self):
        self._tile_mute.set_text("Zvuk ztlumen" if self._muted else "Ztlumit zvuk")
        self._tile_mute.set_active(self._muted)

    def _poll_mute(self):
        """Ztlumení z klávesnice nebo Windows se promítne i do dlaždice."""
        current = core.get_mute()
        if current is not None and current != self._muted:
            self._muted = current
            self._sync_mute_tile()

    # Akce volané z API (telefon) – běží v UI vlákně přes queue()
    def toggle_nap(self):
        self._on_nap_tile()

    def toggle_mute(self):
        self._toggle_mute()

    def api_token(self):
        return self._cfg.get("api_token", "")

    # ── Počasí ───────────────────────────────────────────────

    def _fetch_weather(self):
        def work():
            try:
                data = weather_service.fetch_weather(self._lat, self._lon)
                weather_service.save_cache(core.WEATHER_CACHE_FILE, data)
            except Exception:
                data = None
            self._bridge.weather.emit(data)
        threading.Thread(target=work, daemon=True).start()

    def _city_text(self):
        return (f"Aktuálně: {self._cfg.get('weather_city', '')} "
                f"({self._lat:.4f}, {self._lon:.4f})")

    def _search_city(self):
        name = self._entry_city.text().strip()
        if not name:
            return
        self._status(f"Hledám „{name}“…", C["accent"], "search")

        def work():
            try:
                place = weather_service.geocode(name)
            except Exception:
                place = False
            self.queue(lambda: self._on_city_found(name, place))
        threading.Thread(target=work, daemon=True).start()

    def _on_city_found(self, name, place):
        if place is False:
            self._status("Hledání města selhalo (offline?).", C["err"], "warning")
            return
        if place is None:
            self._status(f"Město „{name}“ nenalezeno.", C["warn"], "warning")
            return
        self._lat, self._lon = place["lat"], place["lon"]
        self._cfg.update(weather_city=place["name"], weather_lat=self._lat, weather_lon=self._lon)
        core.save_config(self._cfg)
        self._entry_city.setText(place["name"])
        self._lbl_city.setText(self._city_text())
        self._status(f"Počasí pro {place['label']} – načítám…", C["ok"], "done")
        self._fetch_weather()

    def _refresh_weather_now(self):
        self._status("Aktualizuji počasí…", C["accent"], "schedule")
        self._fetch_weather()

    def _on_weather(self, data):
        if data is not None:
            self._weather = data
            self._status(f"Počasí aktualizováno ({data['updated']}).", None, "done")
        self._render_weather()

    def _render_weather(self):
        weather = self._weather or {}
        t = weather.get("tomorrow")
        hours = {h["hour"]: h for h in weather.get("tomorrow_hours", [])}
        for refs in self._weather_refs:
            if t:
                t_max, t_min = round(t["temp_max"]), round(t["temp_min"])
                refs["icon"].setText(ICONS.get(t["icon"], ICONS["cloud"]))
                refs["temp"].setText(
                    f'<span style="color:{temp_color(t_max).name()}">{t_max}°</span>'
                    f'<span style="color:{C["text_mute"]}"> / </span>'
                    f'<span style="color:{temp_color(t_min).name()}">{t_min}°</span>')
                refs["desc"].setText(t["description"])
                refs["precip"].setText(f"{round(t['precip_prob_max'])} %")
                refs["wind"].setText(f"{round(t['wind_max'])} km/h")
                refs["sunrise"].setText(t["sunrise"])
            else:
                refs["desc"].setText("Data nejsou k dispozici.")
            for hour, icon, temp, precip in refs["hours"]:
                h = hours.get(hour)
                if not h:
                    continue
                icon.setText(ICONS.get(h["icon"], ICONS["cloud"]))
                temp.setText(f"{round(h['temp'])}°")
                temp.setStyleSheet(f"color:{temp_color(h['temp']).name()};")
                precip.setText(f"{h['precip']} %" if h["precip"] >= 30 else "")

        for chart in self._charts:
            chart.set_data(weather.get("overnight"))
        updated = f"Open-Meteo · {weather['updated']}" if weather else "Open-Meteo · bez dat"
        for lbl in self._chart_updated:
            lbl.setText(updated)

    # ── API pro telefon (volá HubApiHandler z vlákna serveru) ─

    def queue(self, fn):
        self._bridge.call.emit(fn)

    def render_api_page(self):
        return render_page(core.local_api_url(self._api_port), VERSION, self.api_token())

    def status_payload(self):
        return {
            "status": "ok",
            "sleep_active": self._sleep_active,
            "muted": self._muted,
            "nap_remaining": self._nap_remaining,
            "api_running": self._api_running,
            "api_url": core.local_api_url(self._api_port),
            "https_url": self._https_url(),
            "https_error": self._https_error,
            "last_action": self._last_action,
            "version": VERSION,
            "countdowns": self.countdowns_payload(),
        }

    def _https_url(self):
        if self._https_server is None:
            return ""
        return core.local_api_url(self._https_server.server_address[1], "https")

    def ca_cert_pem(self):
        return hub_tls.ca_cert_pem() if self._https_server is not None else None

    def web_icon_png(self, size):
        return self._web_icons.get(size)

    def countdowns_payload(self):
        """Odpočty pro web: jen platné, seřazené podle data (stejně jako na přehledu)."""
        out = []
        for t in self._cfg.get("countdowns", []):
            when = parse_when(t.get("when"))
            if when is None:
                continue
            cover = os.path.basename(t.get("cover") or "")
            if cover and not os.path.exists(core.cover_path(cover)):
                cover = ""
            out.append({"title": t.get("title", ""), "venue": t.get("venue", ""),
                        "when": when.isoformat(timespec="seconds"),
                        "cover": cover, "focus": list(timer_focus(t))})
        return sorted(out, key=lambda t: t["when"])

    def system_command(self, command, ok_msg, fail_msg):
        if core.run_command(command):
            self._status(ok_msg, C["ok"], "done")
        else:
            self._status(fail_msg, C["err"], "warning")

    def _start_api_server(self):
        if self._api_server is not None:
            return
        try:
            port = int(self._entry_port.text().strip() or self._cfg.get("api_port", 8765))
        except ValueError:
            port = int(self._cfg.get("api_port", 8765))
        core.HubApiHandler.app = self
        try:
            self._api_server = ThreadingHTTPServer(("0.0.0.0", port), core.HubApiHandler)
        except OSError:
            self._status(f"Port {port} je obsazený – API neběží.", C["err"], "warning")
            return
        threading.Thread(target=self._api_server.serve_forever, daemon=True).start()
        self._api_port = port
        self._api_running = True
        self._cfg["api_port"] = port
        self._cfg["api_enabled"] = True
        url = core.local_api_url(port)
        self._https_error = self._start_https_server(port + 1) or ""
        self._btn_api.set_content("Zastavit API")
        if self._https_error:
            self._lbl_api.setText(f"API: {url} · HTTPS neběží: {self._https_error}")
            self._status(f"API spuštěno na {url} · HTTPS neběží: {self._https_error}",
                         C["warn"], "warning")
        else:
            self._lbl_api.setText(f"API: {url} · {self._https_url()}")
            self._status(f"API spuštěno na {url}", C["ok"], "done")

    def _start_https_server(self, port):
        """Spustí HTTPS vedle HTTP (kvůli instalaci webu jako aplikace v telefonu).
        Vrací text chyby, nebo None. HTTP běží dál i bez něj."""
        try:
            hub_tls.ensure_certs(hub_tls.local_hosts(core.local_ip()))
        except Exception as e:
            return f"certifikát se nepodařilo vytvořit ({type(e).__name__}: {e})"
        try:
            self._https_server = hub_tls.TLSServer(("0.0.0.0", port), core.HubApiHandler)
        except OSError as e:
            return f"port {port} nejde otevřít ({e})"
        except Exception as e:
            return f"{type(e).__name__}: {e}"
        threading.Thread(target=self._https_server.serve_forever, daemon=True).start()
        return None

    def _stop_api_server(self):
        if self._api_server is not None:
            try:
                self._api_server.shutdown()
                self._api_server.server_close()
            except Exception:
                pass
            self._api_server = None
            self._status("API zastaveno.", C["warn"], "warning")
        if self._https_server is not None:
            try:
                self._https_server.shutdown()
                self._https_server.server_close()
            except Exception:
                pass
            self._https_server = None
        self._https_error = ""
        self._api_running = False
        self._cfg["api_enabled"] = False
        self._btn_api.set_content("Spustit API")
        self._lbl_api.setText("API: vypnuto")

    def _toggle_api_server(self):
        if self._api_running:
            self._stop_api_server()
        else:
            self._start_api_server()
        core.save_config(self._cfg)
        self._switch_api.blockSignals(True)
        self._switch_api.setChecked(self._api_running)
        self._switch_api.blockSignals(False)

    # ── Nastavení ────────────────────────────────────────────

    def _toggle_api_setting(self, enabled):
        self._cfg["api_enabled"] = enabled
        core.save_config(self._cfg)
        if enabled and not self._api_running:
            self._start_api_server()
        elif not enabled and self._api_running:
            self._stop_api_server()

    def _toggle_autostart(self, enabled):
        if autostart.set_enabled(enabled):
            self._cfg["autostart"] = enabled
            core.save_config(self._cfg)
            self._status("Autostart zapnut." if enabled else "Autostart vypnut.", C["ok"], "done")
        else:
            self._switch_autostart.blockSignals(True)
            self._switch_autostart.setChecked(not enabled)
            self._switch_autostart.blockSignals(False)
            self._status("Nepodařilo se změnit autostart.", C["err"], "warning")

    def _toggle_minimize_to_tray(self, enabled):
        self._cfg["minimize_to_tray"] = enabled
        core.save_config(self._cfg)

    def _save_settings(self):
        self._cfg["api_enabled"] = self._switch_api.isChecked()
        try:
            self._cfg["api_port"] = int(self._entry_port.text().strip() or 8765)
        except ValueError:
            self._cfg["api_port"] = 8765
        ok = core.save_config(self._cfg)
        if ok and self._api_running and self._cfg["api_port"] != self._api_port:
            self._stop_api_server()        # nový port – server spustit znovu
            self._cfg["api_enabled"] = True
        if ok and self._cfg["api_enabled"] and not self._api_running:
            self._start_api_server()
        elif ok and not self._cfg["api_enabled"] and self._api_running:
            self._stop_api_server()
        if ok:
            self._status("Nastavení uloženo.", C["ok"], "done")
        else:
            self._status("Nepodařilo se uložit.", C["err"], "warning")

    # ── Aktualizace ──────────────────────────────────────────

    def _manual_check_updates(self):
        self._status("Kontroluji aktualizace…", C["accent"], "schedule")
        self._check_updates(manual=True)

    def _check_updates(self, manual):
        def work():
            try:
                remote = core.fetch_remote_version()
            except Exception:
                if manual:
                    self.queue(lambda: self._status(
                        "Nepodařilo se zkontrolovat aktualizace (offline?).", C["warn"], "warning"))
                return
            if core.is_newer(remote, VERSION):
                self.queue(lambda: self._do_update(remote))
            elif manual:
                self.queue(lambda: self._status("Máš nejnovější verzi.", C["ok"], "done"))
        threading.Thread(target=work, daemon=True).start()

    def _do_update(self, new_version):
        self._status(f"Aktualizuji na verzi {new_version}…", C["accent"], "schedule")
        self._btn_cta.setEnabled(False)

        def work():
            try:
                core.download_update_files()
            except Exception as e:
                msg = f"Update selhal: {e}"
                self.queue(lambda: self._status(msg, C["err"], "warning"))
                self.queue(lambda: self._btn_cta.setEnabled(True))
                return
            self.queue(self._restart_after_update)
        threading.Thread(target=work, daemon=True).start()

    def _restart_after_update(self):
        self._stop_api_server()
        if self._tray is not None:
            self._tray.hide()
        core.restart_process()

    # ── Systémová lišta a zavírání ───────────────────────────

    def _build_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return None
        tray = QSystemTrayIcon(app_icon(), self)
        tray.setToolTip("Domácí Hub")
        self._tray_menu = QMenu()
        for text, slot in (("Zobrazit Domácí Hub", self._restore_from_tray),
                           ("Spustit večerní režim", self.start_sleep),
                           ("Konec", self._quit_app)):
            action = QAction(text, self._tray_menu)
            action.triggered.connect(slot)
            self._tray_menu.addAction(action)
        tray.setContextMenu(self._tray_menu)
        tray.activated.connect(self._on_tray_activated)
        return tray

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self._restore_from_tray()

    def _tray_enabled(self) -> bool:
        return self._tray is not None and self._cfg.get("minimize_to_tray", True)

    def minimize_to_tray(self):
        self.hide()
        self._tray.show()
        self._status("Hub běží na pozadí – ikona v systémové liště.", None, "done")

    def _restore_from_tray(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _quit_app(self):
        self._quitting = True
        self._stop_api_server()
        if self._tray is not None:
            self._tray.hide()
        QApplication.quit()

    def changeEvent(self, e):
        super().changeEvent(e)
        if (e.type() == QEvent.Type.WindowStateChange and self.isMinimized()
                and self._tray_enabled() and not self._quitting):
            QTimer.singleShot(0, self.minimize_to_tray)

    def closeEvent(self, e):
        if not self._quitting and self._tray_enabled():
            e.ignore()
            self.minimize_to_tray()
            return
        e.accept()
        self._quit_app()


STYLESHEET = f"""
QLabel {{ background: transparent; }}
QScrollArea, QWidget#page, QStackedWidget {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QFrame#chip {{
    background: rgba(255,255,255,0.045);
    border: 1px solid rgba(255,255,255,0.06);
    border-radius: 13px;
}}
QFrame#inset {{
    background: rgba(255,255,255,0.035);
    border: 1px solid rgba(255,255,255,0.05);
    border-radius: 18px;
}}
QFrame#addTile {{
    background: transparent;
    border: 1px dashed rgba(255,255,255,0.16);
    border-radius: 22px;
}}
QLineEdit#glassInput {{
    background: rgba(14,16,21,0.45);
    border: 1px solid rgba(255,255,255,0.10);
    border-radius: 14px;
    padding: 0 14px;
    color: {C['text_main']};
    selection-background-color: {C['accent']};
    selection-color: #1A1A1A;
}}
QLineEdit#glassInput:focus {{ border: 1px solid rgba(242,165,65,0.55); }}
QSlider::groove:horizontal {{ height: 6px; border-radius: 3px; background: rgba(255,255,255,0.10); }}
QSlider::sub-page:horizontal {{ border-radius: 3px; background: {C['accent']}; }}
QSlider::sub-page:horizontal:disabled {{ background: rgba(242,165,65,0.35); }}
QSlider::handle:horizontal {{
    width: 22px; height: 22px; margin: -8px 0; border-radius: 11px;
    background: #FFFFFF; border: 1px solid rgba(0,0,0,0.25);
}}
QToolTip {{
    color: {C['text_main']}; background: #1C1E25;
    border: 1px solid rgba(255,255,255,0.12); border-radius: 8px; padding: 5px 9px;
}}
QMenu {{
    background: #1C1E25; color: {C['text_main']};
    border: 1px solid rgba(255,255,255,0.12); border-radius: 10px; padding: 6px;
}}
QMenu::item {{ padding: 7px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: rgba(255,255,255,0.08); }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 0; }}
QScrollBar::handle:vertical {{ background: rgba(255,255,255,0.14); border-radius: 4px; min-height: 40px; }}
QScrollBar::handle:vertical:hover {{ background: rgba(255,255,255,0.26); }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
"""


INSTANCE_KEY = "DomaciHub-single-instance"


def _activate_running_instance() -> bool:
    """Když už hub běží, požádá ho o zobrazení okna a vrátí True."""
    sock = QLocalSocket()
    sock.connectToServer(INSTANCE_KEY)
    if not sock.waitForConnected(300):
        return False
    sock.write(b"show")
    sock.waitForBytesWritten(300)
    sock.disconnectFromServer()
    return True


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    # Jen jedna instance – druhé spuštění (plocha, Rainmeter, autostart) jen ukáže okno.
    if _activate_running_instance():
        return
    QLocalServer.removeServer(INSTANCE_KEY)
    instance_server = QLocalServer(app)
    instance_server.listen(INSTANCE_KEY)
    QFontDatabase.addApplicationFont(MATERIAL_FONT_PATH)
    app.setStyleSheet(STYLESHEET)
    win = HubWindow()
    instance_server.newConnection.connect(
        lambda: (instance_server.nextPendingConnection(), win._restore_from_tray()))
    if win.start_minimized:
        win.minimize_to_tray()
    else:
        win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
