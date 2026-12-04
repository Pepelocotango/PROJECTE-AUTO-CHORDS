"""GraficBpm — resum visual dels canvis de BPM del mapa de tempo.

És un widget compacte que viu davall del `TimelineView` i comparteix el seu
rang visible. Dibuixa un esglaó per cada tram de `tempo_trams` en BPM intern
(negres/minut) i etiqueta eixe BPM amb la unitat de pols del tram perquè
l'usuari veja d'un colp d'ull on canvien el tempo i el compàs.

No és model: només llig el mapa ja aplicat. No toca CSV, clips ni exports.
"""
from __future__ import annotations

from PyQt5.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PyQt5.QtWidgets import QSizePolicy, QWidget

from . import bpm_unit, theme
from .timeline_base import LEFT_PAD, RIGHT_PAD


class GraficBpm(QWidget):
    """Gràfica d'esglaó del BPM per trams, alineada amb el timeline."""

    tempsTriat = pyqtSignal(float)

    ALTURA = 82

    def __init__(self, parent=None):
        super().__init__(parent)
        self._trams = []
        self._unit = "negra"
        self._left = 0.0
        self._right = 1.0
        self._pos = None
        self._arrossegant = False
        self.setObjectName("grafic_bpm")
        self.setMinimumHeight(self.ALTURA)
        self.setMaximumHeight(self.ALTURA)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMouseTracking(True)
        self.setToolTip(
            "Canvis de BPM del mapa de tempo. Clic o arrossegament: salta "
            "a eixe punt. L'escala és el BPM intern (negres/min); "
            "l'etiqueta indica també la unitat de pols del tram.")

    # -- API -----------------------------------------------------------------
    def set_mapa(self, trams, unit="negra"):
        """Actualitza els trams mostrats (llista de `TramMapa` o tuples)."""
        self._trams = list(trams or ())
        self._unit = bpm_unit.normalitza(unit)
        self.update()

    def set_view(self, left, right):
        """Rang de temps visible, compartit amb el `TimelineView`."""
        self._left = float(left)
        self._right = max(float(right), self._left + 1e-9)
        self.update()

    def set_position(self, t):
        """Cursor de reproducció (opcional): ratlla vertical al gràfic."""
        self._pos = None if t is None else float(t)
        self.update()

    def rang_visible(self):
        return self._left, self._right

    # -- dades ---------------------------------------------------------------
    @staticmethod
    def _bpm_de(tr):
        try:
            return float(tr.bpm)
        except AttributeError:
            return float(tr[2])

    @staticmethod
    def _ini_de(tr):
        try:
            return float(tr.ini)
        except AttributeError:
            return float(tr[0])

    @staticmethod
    def _fi_de(tr):
        try:
            return float(tr.fi)
        except AttributeError:
            return float(tr[1])

    @staticmethod
    def _unitat_de(tr, defecte):
        u = getattr(tr, "beat_unit", None)
        if not u and isinstance(tr, (tuple, list)) and len(tr) >= 8:
            u = tr[7]
        return bpm_unit.normalitza(u or defecte)

    @staticmethod
    def _num(v):
        v = round(float(v), 2)
        if abs(v - round(v)) < 1e-9:
            return str(int(round(v)))
        return f"{v:.2f}".rstrip("0").rstrip(".")

    def _etiqueta(self, tr):
        u = self._unitat_de(tr, self._unit)
        val = self._bpm_de(tr)
        return f"{self._num(val)} BPM · {bpm_unit.etiqueta(u)}"

    def _segments(self):
        """[(ini, fi, bpm intern)] amb trams vàlids i en ordre."""
        out = []
        for tr in self._trams:
            try:
                ini = self._ini_de(tr)
                fi = self._fi_de(tr)
                bpm = self._bpm_de(tr)
            except (AttributeError, IndexError, TypeError, ValueError):
                continue
            if fi <= ini:
                continue
            out.append((ini, fi, bpm))
        return out

    # -- geometria -----------------------------------------------------------
    def _x_de(self, t):
        ample = max(1.0, self.width() - LEFT_PAD - RIGHT_PAD)
        return LEFT_PAD + (float(t) - self._left) / (
            self._right - self._left) * ample

    def _temps_de_x(self, x):
        ample = max(1.0, self.width() - LEFT_PAD - RIGHT_PAD)
        t = self._left + (float(x) - LEFT_PAD) / ample * (
            self._right - self._left)
        return max(self._left, min(t, self._right))

    def _y_de(self, valor, lo, hi, top, bottom):
        if abs(hi - lo) <= 1e-9:
            return (top + bottom) / 2.0
        return bottom - (valor - lo) / (hi - lo) * (bottom - top)

    # -- esdeveniments -------------------------------------------------------
    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self._arrossegant = True
            self.tempsTriat.emit(self._temps_de_x(ev.pos().x()))
            ev.accept()
            return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        if self._arrossegant and (ev.buttons() & Qt.LeftButton):
            self.tempsTriat.emit(self._temps_de_x(ev.pos().x()))
            ev.accept()
            return
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self._arrossegant = False
            ev.accept()
            return
        super().mouseReleaseEvent(ev)

    # -- pintura -------------------------------------------------------------
    def paintEvent(self, _ev):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QColor(theme.TL_LANE_BG_A))
        p.setPen(QPen(QColor(theme.TL_LANE_DIVIDER), 1))
        p.drawLine(0, 0, self.width(), 0)

        segs = self._segments()
        plot = QRectF(LEFT_PAD, 13,
                      max(1.0, self.width() - LEFT_PAD - RIGHT_PAD),
                      max(1.0, self.height() - 22))
        if not segs:
            p.setPen(QPen(QColor(theme.TL_RULER_TEXT)))
            p.setFont(QFont("Sans Serif", 9))
            p.drawText(self.rect(), Qt.AlignCenter, "Sense mapa de BPM")
            return

        vals = [s[2] for s in segs]
        lo, hi = min(vals), max(vals)
        if abs(hi - lo) <= 1e-9:
            pad = max(1.0, abs(hi) * 0.05)
        else:
            pad = max(1.0, (hi - lo) * 0.15)
        y_lo, y_hi = lo - pad, hi + pad

        font = QFont("Sans Serif", 8, QFont.Bold)
        fm = QFontMetricsF(font)
        p.setFont(font)

        # Línies d'esglaó (retallades a la zona de dibuix).
        p.save()
        p.setClipRect(plot)
        p.setPen(QPen(QColor(theme.TL_WAVEFORM), 2))
        previ_y = None
        for ini, fi, valor in segs:
            x0, x1 = self._x_de(ini), self._x_de(fi)
            y = self._y_de(valor, y_lo, y_hi, plot.top(), plot.bottom())
            p.drawLine(int(max(plot.left(), x0)), int(y),
                       int(min(plot.right(), x1)), int(y))
            if previ_y is not None and abs(previ_y - y) > 0.5:
                xb = max(plot.left(), min(plot.right(), x0))
                p.drawLine(int(xb), int(previ_y), int(xb), int(y))
            previ_y = y
        p.restore()

        # Cursor (si hi és dins del rang visible).
        if self._pos is not None and self._left <= self._pos <= self._right:
            xc = self._x_de(self._pos)
            p.setPen(QPen(QColor(theme.TL_CURSOR), 1))
            p.drawLine(int(xc), int(plot.top()), int(xc), int(plot.bottom()))

        # Etiquetes: centred on each segment; skip if they do not fit.
        p.setFont(font)
        ultima = None
        for ini, fi, valor in segs:
            x0, x1 = self._x_de(ini), self._x_de(fi)
            if x1 < plot.left() or x0 > plot.right():
                continue
            # Etiqueta directa del tram: evita buscar-lo per valors repetits.
            tr = None
            for cand in self._trams:
                try:
                    if abs(self._ini_de(cand) - ini) < 1e-9:
                        tr = cand
                        break
                except (AttributeError, IndexError, TypeError, ValueError):
                    continue
            if tr is None:
                continue
            text = self._etiqueta(tr)
            w = fm.width(text)
            if w <= 0:
                continue
            mid = (max(x0, plot.left()) + min(x1, plot.right())) / 2.0
            x = mid - w / 2.0
            x = max(plot.left() + 2.0, min(x, plot.right() - w - 2.0))
            y = self._y_de(valor, y_lo, y_hi, plot.top(), plot.bottom())
            alt = fm.height()
            y_text = y - alt - 3.0
            if y_text < 1.0:
                y_text = y + 3.0
            r = QRectF(x, y_text, w + 6.0, alt + 2.0)
            if ultima is not None and r.intersects(ultima.adjusted(-2, -1, 2, 1)):
                continue
            bg = QColor(theme.TL_BG)
            bg.setAlpha(210)
            p.setPen(Qt.NoPen)
            p.setBrush(bg)
            p.drawRoundedRect(r, 3, 3)
            p.setPen(QPen(QColor(theme.TL_RULER_TEXT)))
            p.setBrush(Qt.NoBrush)
            p.drawText(r.adjusted(3, 1, -3, -1), Qt.AlignCenter, text)
            ultima = r

    def sizeHint(self):  # noqa: N802
        return QSize(320, self.ALTURA)
