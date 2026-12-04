#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timeline.py — Editor visual de la pista tipus DAW (QGraphicsView).

L'objectiu és oferir una interfície amable per navegar, corregir i editar
acords i estructura sobre una WAV, substituint el pintat monolític de
PartituraView (visor.py) per un editor basat en QGraphicsView on:

- L'ona es pinta un sol cop com a QPixmap (WaveformLayer).
- Sobre l'ona hi ha el grid de temps (RulerLayer) amb snap a beat/compàs.
- Sota el grid hi ha 2 carrils (Lane): un d'acords i un d'estructura.
- Cada acord i cada secció és un QGraphicsItem propi (ChordItem/SectionItem)
  amb nanses d'arrossegament als extrems i cos central per moure'l sencer.
- Quan s'arrossega un element, el final de l'anterior i l'inici del següent
  es propaguen automàticament (constraint live, línia guia visible).
- Snap a beat/compàs (tempo_fix) o a segons (lliure), configurable.
- Doble-clic → edició inline del nom (QLineEdit overlay).
- Zoom amb roda + Ctrl, pan amb roda, click al fons per moure cursor.

El model de dades continua sent el del projecte:
    acords   = [(t, nom, tsrc), ...]            # durada implícita (next.t - t)
    seccions = [(ini, fi, lletra, família), ...] # durada explícita
    invarianta: prev.fi == curr.t per a acords; ordre estricte per a tothom.

Tot en català. Sense dependències noves (PyQt5.QtWidgets + numpy).
"""
from typing import List, Optional, Sequence

import numpy as np
from PyQt5.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QPainter, QPen
from PyQt5.QtWidgets import (
    QApplication, QGraphicsItem, QGraphicsLineItem, QGraphicsRectItem,
    QGraphicsScene, QGraphicsView, QWidget,
)

from app import theme      # noqa: E402  (paleta centralitzada)


# -----------------------------------------------------------------------------
# Base compartida (constants i utilitats de temps/snap)
# -----------------------------------------------------------------------------
# Extret a app/timeline_base.py per alleugerir aquest fitxer. Es re-exporten
# tots els noms per mantenir la compatibilitat (from app.timeline import ...).
from app.timeline_base import (   # noqa: E402,F401
    CHORD_ACTIVE_FILL, CURSOR_COLOR, GUIDE_COLOR, LANE_ACC_TOP, LANE_BG_A,
    LANE_BG_B, LANE_H, LANE_SEC_TOP, LANE_TEMPO_H, LANE_TEMPO_TOP,
    LEFT_PAD, MARCADOR_GRAB_BOT, MARCADOR_GRAB_PX, MARCADOR_GRAB_TOP,
    MIN_GAP_S,
    MIN_SEC_LEN_S, PIXELS_PER_SECOND_DEFAULT, RIGHT_PAD, RULER_H,
    SELECTION_COLOR, SNAP_MARCA_PX, TIME_RULER_H, TIME_RULER_TOP, TOTAL_H,
    WAVEFORM_H, fmt_pos, grid_levels, loop_after_drag, snap_step, snap_time,
)
from app import audio_edit  # noqa: E402
from app import graella  # noqa: E402
from app import marcadors as M  # noqa: E402  (tipus/separació dels marcadors)
from app import pipeline  # noqa: E402  (DESTÍ del moviment d'un bloc, §6.3)
from app import tempo_map  # noqa: E402  (pas de nudge = compàs sencer)
from app import mapa_tempo  # noqa: E402  (metadades del bloc de tempo)
from app import dreceres  # noqa: E402
from app import timeline_geometry as geo  # noqa: E402


# -----------------------------------------------------------------------------
# Capes de fons (extretes a app/timeline_layers.py)
# -----------------------------------------------------------------------------
# Es re-exporten per mantenir la compatibilitat (from app.timeline import ...).
from app.timeline_layers import (   # noqa: E402,F401
    BeatLayer, CursorLine, GridLayer, LaneBackground, RulerLayer, TempoLayer,
    TimeRulerLayer, WaveformLayer,
    MarcadorsLayer,
)

# API pública del mòdul (inclou els re-exports per compatibilitat amb codi i
# tests que fan `from app.timeline import ...`). Amb __all__ explícit, els
# re-exports no es marquen com a imports no usats.
__all__ = [
    "TimelineView", "ChordItem", "SectionItem", "RenameEditor",
    "WaveformLayer", "GridLayer", "BeatLayer", "RulerLayer", "TimeRulerLayer",
    "LaneBackground", "CursorLine", "TempoLayer", "MarcadorsLayer",
    "fmt_pos", "snap_time", "grid_levels", "CURSOR_COLOR",
    "CHORD_ACTIVE_FILL", "SELECTION_COLOR",
]


# -----------------------------------------------------------------------------
# Elements editables (extrets a app/timeline_items.py)
# -----------------------------------------------------------------------------
# Es re-exporten per mantenir la compatibilitat (from app.timeline import ...).
from app.timeline_items import (   # noqa: E402,F401
    ChordItem, RenameEditor, SectionItem,
)


# -----------------------------------------------------------------------------
# TimelineView — la vista QGraphicsView principal
# -----------------------------------------------------------------------------
class TimelineView(QGraphicsView):
    """Vista amb ona + ruler + 2 carrils (acords + estructura).

    Senyals:
      positionChanged(t)     — quan el cursor canvia (click al fons o bé|
                              externament via set_position).|
      chordTimeMoved(i, t)   — l'inici de l'acord i ha canviat a t.|
      chordEndMoved(i, t)    — el final de l'acord i (= inici del següent)|
                              ha canviat a t. També propaga al següent.|
      chordRenamed(i, name)  — l'acord i ha estat reanomenat.|
      chordDeleteRequested(i) — l'acord i vol ser eliminat.|
      chordEditRequested(i)   — l'acord i vol ser editat (doble-clic).|
      sectionMoved(i, ini, fi) — la secció i ha canviat.||
      sectionRenamed(i, lletra, familia) — la secció i ha estat reanomenada.|
      sectionDeleteRequested(i) — la secció i vol ser eliminada.|
      sectionEditRequested(i)   — la secció i vol ser editada.|
    """

    positionChanged = pyqtSignal(float)
    # Rang visible (esquerra, dreta) en segons: el fan servir widgets
    # sincronitzats amb el timeline (p. ex. el gràfic de BPM).
    viewRangeChanged = pyqtSignal(float, float)
    clipSelected = pyqtSignal(str, int)   # ('chord'|'section', index)
    editStarted = pyqtSignal()            # inici d'un gest d'edicio (undo)
    editFinished = pyqtSignal()           # fi d'un drag (cal persistir)
    editCancelled = pyqtSignal()          # press sense moviment (tanca l'undo)
    audioEditRequested = pyqtSignal(str, int)
    loopChanged = pyqtSignal(float, float)  # nou loop A/B (segons)
    markerMoved = pyqtSignal(float, float)  # (t_vell, t_nou) drag d'un marcador
    beatMoved = pyqtSignal(int, float, bool)  # (idx, t_nou, ripple)
    beatDeleteRequested = pyqtSignal(int)
    beatAddRequested = pyqtSignal(float)
    beatContextMenuRequested = pyqtSignal(int, QPoint, float)
    playRequested = pyqtSignal()          # espai premut
    escapePressed = pyqtSignal()          # Esc (el resol el visor, per ordre)
    chordTimeMoved = pyqtSignal(int, float)
    chordEndMoved = pyqtSignal(int, float)
    chordRenamed = pyqtSignal(int, str)
    chordDeleteRequested = pyqtSignal(int)
    chordEditRequested = pyqtSignal(int)
    sectionMoved = pyqtSignal(int, float, float)
    sectionRenamed = pyqtSignal(int, str, str)
    sectionDeleteRequested = pyqtSignal(int)
    # Pista de BPM/compàs (editable): clic a un bloc, vora arrossegada
    # i botó dret (índex del bloc; -1 = fora).
    tempoEditRequested = pyqtSignal(int)
    tempoChangeMoved = pyqtSignal(int, str, float)
    tempoMenuRequested = pyqtSignal(int, float)
    # (kind, idx, pos_global, t_clic): `t_clic` és l'instant del botó dret, per
    # poder oferir «Afegeix … aquí» a la posició on s'ha clicat (paritat amb la
    # pista de BPM/compàs, que ja rep el temps).
    clipContextMenuRequested = pyqtSignal(str, int, QPoint, float)
    loopContextMenuRequested = pyqtSignal(QPoint)  # botó dret dins del loop
    loopDoubleClicked = pyqtSignal()   # doble-clic dins del loop (a dalt)
    sectionEditRequested = pyqtSignal(int)
    multiDeleteRequested = pyqtSignal(list)  # [(kind, idx), ...] multi-selecció
    pasteRequested = pyqtSignal(dict, float)  # (buffer intern, temps d'enganxar)
    # ORDRE d'edició (despatx ÚNIC): el timeline NO decideix l'operació, només
    # envia `(operacio, kwargs)` al Visor (`Visor.executa_edicio`). Així el
    # teclat, el menú contextual i el menú principal comparteixen el mateix camí
    # i cap carril (acords/estructura/BPM-compàs) no queda fora.
    editCommandRequested = pyqtSignal(str, object)

    def info_zona(self, pos_vista) -> str:
        """Text d'ajuda per a la caixa d'informacio, segons on es el ratoli.

        Es el costat "visible" del ratoli intel·ligent: la info box explica
        quina accio fa el ratoli en aquesta zona (moure, redimensionar,
        loop, pan, zoom...).
        """
        p = self.mapToScene(pos_vista)
        if p.y() < RULER_H:
            return ("Regle: arrossega per crear un LOOP A/B · clic per saltar-hi")
        if self._beat_edit and self._beat_idx_at(p) is not None:
            return ("Beat seleccionat: arrossega per moure la cua · "
                    "botó dret: menú del beat")
        edge = self._audio_edge_en(p)
        if edge == "start":
            return ("↔ Arrossega l'inici de l'àudio: retalla'l; cap a "
                    "l'esquerra: afegeix silenci")
        if edge == "end":
            return ("↔ Arrossega el final de l'àudio: retalla'l; cap a "
                    "la dreta: afegeix silenci")
        it = self.itemAt(pos_vista)
        if isinstance(it, ChordItem):
            nom = getattr(it, "name", "?")
            z = it._zone_at(it.mapFromScene(p).x())
            if z == ChordItem.ZONE_LEFT:
                return f"↔ Mou l'INICI de l'acord «{nom}»"
            if z == ChordItem.ZONE_RIGHT:
                return (f"↔ Mou el FINAL de «{nom}» (mou també l'inici del "
                        "següent)")
            return (f"✋ Mou l'acord «{nom}» · doble-clic: editar · "
                    "botó dret: menú")
        if isinstance(it, SectionItem):
            L = getattr(it, "lletra", "?")
            fam = getattr(it, "familia", "")
            et = f"{L} · {fam}" if fam and fam != L else L
            z = it._zone_at(it.mapFromScene(p).x())
            if z == SectionItem.ZONE_LEFT:
                return f"↔ Mou l'INICI de la secció «{et}»"
            if z == SectionItem.ZONE_RIGHT:
                return f"↔ Mou el FINAL de la secció «{et}»"
            return (f"✋ Mou la secció «{et}» · doble-clic: editar · "
                    "botó dret: menú")
        if self._marcador_grabat(p) is not None:
            return ("↔ Arrossega el marcador (aplica el snap actiu) · "
                    "no toca acords, seccions ni el mapa de tempo")
        # zona buida (ona)
        if self._cursor is not None and abs(p.x() - self._cursor.scenePos().x()) < 5:
            return "CURSOR: clic per moure'l · arrossega el regle per fer un loop"
        return ("Ona: clic = posar el cursor · botó dret = moure la vista · "
                "roda = zoom · Shift+roda = desplaçar")

    def __init__(self, audio: dict, acords: Sequence, seccions: Sequence,
                 bpm: float, bpb: int, tempo_fix: bool,
                 parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._audio = audio
        self._durada = float(audio.get("durada", 1.0))
        self._pps = PIXELS_PER_SECOND_DEFAULT
        self._x_offset = LEFT_PAD
        self._view_left = 0.0
        self._view_right = self._durada
        self._tempo_fix = bool(tempo_fix)
        self._bpm = float(bpm)
        self._bpm_unit = "negra"
        self._bpb = int(bpb)
        self._mapa = None      # mapa de tempo/compàs (None = uniforme)
        self._acords = pipeline.clips_d_acords(acords, self._durada)
        self._seccions = list(seccions) or []
        self._chord_items: List[ChordItem] = []
        self._section_items: List[SectionItem] = []
        self._chord_by_idx: dict = {}
        self._section_by_idx: dict = {}
        self._guide_line: Optional[QGraphicsLineItem] = None
        self._pos_t = 0.0          # temps del cursor (font de veritat)
        self._snap_on = True       # interruptor de snap
        self._snap_div_nom = ""    # "" = automàtic (zoom); o "corxera"…
        self._snap_qm_beats = []   # beats de QM per al snap «qm_beats»
        self._beat_beats = []      # graella de beats vigent (edició)
        self._beat_downbeats = []  # downbeats vigents (per al preview)
        self._beat_edit = False    # eina d'edició de beats
        self._beat_sel = -1
        self._beat_gest = None
        self._snap_marcadors = []  # marcadors humans per al snap «marcadors»
        self._snap_onsets = []     # onsets detectats per al snap «onsets»
        self._follow = False       # seguir el cursor durant el play
        self._sel = ("", -1)      # clip seleccionat (kind, index)
        self._multi: set = set()   # multi-selecció: {(kind, index), ...}
        self._clipboard: dict = {}  # buffer intern copiar/retallar (D.2)
        # Eina del timeline: «intel·ligent» (per defecte; la fletxa s'adapta al
        # que hi ha sota: mou, redimensiona, loop…) o «marc» (arrossegar dibuixa
        # un rectangle de selecció i NO mou clips, com el marquee dels DAWs).
        self._tool = "intel·ligent"
        self._tool_abans = None   # eina a restaurar després de Ctrl+Shift
        # (El rang de Shift+clic és SEMPRE del carril del clip clicat: per agafar
        # clips de les dues pistes es fa servir el marquee, Ctrl+arrossegant.)
        self._marquee = None       # rectangle en curs: [x0,y0,x1,y1] de la vista
        # El rectangle ve d'un Ctrl+arrossegament TEMPORAL (no de l'eina «marc»):
        # si és minúscul (un clic) es resol com a toggle, i en deixar anar tot
        # torna a l'eina intel·ligent.
        self._marquee_ctrl = False
        # Moviment d'un BLOC d'acords en curs (PLA_EDICIO_LLIURE §6.3): dict
        # {first, last, idx, t0, dt, acords0}. El DESTÍ (tallar/eliminar) es
        # resol sencer al final del gest (`_tanca_bloc`), perquè pot esborrar
        # marques i cal reconstruir el timeline.
        self._bloc_gest = None
        # Gest del carril de BPM/compàs: `_tempo_gest` = hi ha un press actiu;
        # `_tempo_mogut` = el layer ha emès `tramMoved` (moviment real). Sense
        # això, un simple clic hi obria/desava una operació buida.
        self._tempo_gest = False
        self._dreceres = {}
        self._tempo_mogut = False
        self._loop_item = None     # banda de loop A/B
        self._loop_a = None
        self._loop_b = None
        self._loop_drag = False    # creant un loop nou (arrossegant el regle)
        # Manipulació del loop DES DEL REGLE: 'a'/'b' = moure una vora, 'move'
        # = desplaçar-lo sencer. (La banda del canvas no és interactiva.)
        self._loop_mode = None
        self._loop_a0 = None       # A/B de partida de l'arrossegada
        self._loop_b0 = None
        self._loop_t0 = None       # temps on va començar (per a 'move')
        # Drag d'un marcador humà des de la franja de davall dels carrils:
        # {"old": t_original, "cur": t_actual}. Només previsualitza; el model
        # (i el desat) els resol el Visor en deixar anar (`markerMoved`).
        self._marcador_gest = None

        # escena
        self._scene = QGraphicsScene(self)
        self._scene.setBackgroundBrush(QBrush(QColor(theme.TL_SCENE_BG)))
        self.setScene(self._scene)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        # FullViewportUpdate: evita imatges fantasma amb els carrils
        # semitransparents sobreposats (l'escena és petita: cost negligible).
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setContextMenuPolicy(Qt.NoContextMenu)  # botó dret = pan

        # fons subtils dels 2 carrils (sobreposats a l'ona)
        self._bg_chord = LaneBackground(0, LANE_ACC_TOP, 1, LANE_H,
                                        LANE_BG_A, parent=None)
        self._bg_chord.setOpacity(0.18)
        self._bg_section = LaneBackground(0, LANE_SEC_TOP, 1, LANE_H,
                                          LANE_BG_B, parent=None)
        self._bg_section.setOpacity(0.18)
        for bg in (self._bg_chord, self._bg_section):
            self._scene.addItem(bg)

        # ona (envolupant plena) — a sota de tot
        samples = audio.get("mono")
        if samples is None or len(samples) == 0:
            samples = np.zeros(1024, dtype=np.int16)
        sr = int(audio.get("sr", 44100))
        self._waveform = WaveformLayer(samples, sr, WAVEFORM_H, self._pps,
                                       self._x_offset, RULER_H)
        self._scene.addItem(self._waveform)
        self._audio_handles = {}
        for edge, tooltip in (
                ("start", "Arrossega: retalla l'inici; cap a l'esquerra: "
                          "afegeix silenci"),
                ("end", "Arrossega: retalla el final; cap a la dreta: "
                        "afegeix silenci")):
            handle = QGraphicsRectItem()
            handle.setBrush(QBrush(QColor("#42b99a")))
            handle.setPen(QPen(QColor("#102b27"), 1))
            handle.setToolTip(tooltip)
            handle.setZValue(16)
            self._scene.addItem(handle)
            self._audio_handles[edge] = handle
        self._audio_preview = QGraphicsRectItem()
        self._audio_preview.setBrush(QBrush(QColor(230, 150, 45, 80)))
        self._audio_preview.setPen(QPen(Qt.NoPen))
        self._audio_preview.setZValue(15)
        self._audio_preview.setVisible(False)
        self._scene.addItem(self._audio_preview)
        self._audio_gesture = None

        # graella (línies verticals sobre l'ona)
        self._grid = GridLayer(WAVEFORM_H, self._pps, self._x_offset,
                               self._view_left, self._view_right,
                               self._tempo_fix, self._bpm, self._bpb, RULER_H)
        self._scene.addItem(self._grid)

        # capa de diagnòstic: beats/downbeats detectats (no és model)
        self._beat_layer = BeatLayer(
            WAVEFORM_H, self._pps, self._x_offset, self._view_left,
            self._view_right, RULER_H)
        self._scene.addItem(self._beat_layer)

        # regle de temps (a dalt)
        self._ruler = RulerLayer(1, RULER_H, self._pps, self._x_offset,
                                 self._view_left, self._view_right,
                                 self._tempo_fix, self._bpm, self._bpb, top=0)
        self._scene.addItem(self._ruler)
        # Segona graella: TEMPS ABSOLUT hh:mm:ss, SOTA l'ona. No depén del
        # tempo ni de l'offset; només canvia la resolució amb el zoom.
        self._time_ruler = TimeRulerLayer(
            TIME_RULER_H, self._pps, self._x_offset, self._view_left,
            self._view_right, top=TIME_RULER_TOP)
        self._scene.addItem(self._time_ruler)

        # pista de TEMPO i COMPÀS (blocs; només amb mapa variable)
        self._tempo_lane = TempoLayer(LANE_TEMPO_H, self._pps,
                                      self._x_offset, self._view_left,
                                      self._view_right, LANE_TEMPO_TOP)
        self._scene.addItem(self._tempo_lane)
        self._tempo_lane.tramSelected.connect(self._on_tempo_selected)
        self._tempo_lane.tramCursorRequested.connect(self._on_tempo_cursor)
        self._tempo_lane.tramClicked.connect(self.tempoEditRequested.emit)
        self._tempo_lane.tramMoved.connect(self._on_tempo_moved)
        self._tempo_lane.menuRequested.connect(self.tempoMenuRequested.emit)

        # cursor
        self._cursor = CursorLine(0, TOTAL_H - 2)
        self._scene.addItem(self._cursor)
        # marcadors humans (inici de compàs marcat en viu): només es pinten
        self._marcadors = MarcadorsLayer(self._total_h if hasattr(self, "_total_h")
                                         else TOTAL_H, self._pps,
                                         self._x_offset, 0.0)
        self._marcadors.set_marcadors([])
        self._scene.addItem(self._marcadors)

        # items inicials
        self._rebuild_chord_items()
        self._rebuild_section_items()

        # mida inicial de l'escena (es força des de resizeEvent)
        self._total_h = TOTAL_H
        self._scene.setSceneRect(0, 0, 1, self._total_h)
        self.setMinimumHeight(self._total_h + 4)

        self._zoom_full()

    # -- API pública ----------------------------------------------------------
    def set_data(self, acords: Sequence, seccions: Sequence) -> None:
        self._acords = pipeline.clips_d_acords(acords, self._durada)
        self._seccions = list(seccions) or []
        # Els índexs canvien amb les dades noves: la multi-selecció antiga
        # queda òrfena, per tant la buidem (els items es reconstrueixen).
        self._multi = set()
        self._sel = ("", -1)
        self._bloc_gest = None      # el gest de moviment no sobreviu a un re-render
        self._rebuild_chord_items()
        self._rebuild_section_items()
        # Avisem que la selecció s'ha perdut: el Visor ha de buidar/refrescar
        # la franja editor i les llistes. Sense això, després de quantitzar o
        # reconstruir el model, l'editor podia mostrar el temps VELL del clip
        # seleccionat (bug reproduït 2026-10-20).
        self.clipSelected.emit("", -1)

    def set_audio(self, audio: dict) -> None:
        """Substitueix la forma d'ona i actualitza la durada visible."""
        self._audio = audio
        self._durada = float(audio.get("durada", 0.0))
        samples = audio.get("mono")
        if samples is None or len(samples) == 0:
            samples = np.zeros(1, dtype=np.int16)
        self._scene.removeItem(self._waveform)
        self._waveform = WaveformLayer(
            samples, int(audio.get("sr", 44100)), WAVEFORM_H, self._pps,
            self._x_offset, RULER_H)
        self._scene.addItem(self._waveform)
        self._pos_t = min(self._pos_t, self._durada)
        self._zoom_full()

    def set_marcadors(self, marques):
        """Pinta els marcadors humans (llista de temps en segons)."""
        self._marcadors.set_marcadors(marques)
        self._snap_marcadors = sorted(
            float(m[0] if isinstance(m, (tuple, list)) else m)
            for m in (marques or ()))

    def set_beats(self, beats=None, downbeats=None):
        """Pinta/actualitza les línies de beats i downbeats detectats."""
        sel_t = (self._beat_beats[self._beat_sel]
                 if 0 <= self._beat_sel < len(self._beat_beats) else None)
        self._beat_beats = sorted(float(t) for t in (beats or ())
                                  if float(t) >= 0.0)
        self._beat_downbeats = sorted(float(t) for t in (downbeats or ())
                                      if float(t) >= 0.0)
        if sel_t is not None:
            self._beat_sel = next(
                (i for i, t in enumerate(self._beat_beats)
                 if abs(t - sel_t) <= 1e-3), -1)
        else:
            self._beat_sel = -1
        self._beat_layer.set_beats(self._beat_beats, self._beat_downbeats)
        self._beat_layer.set_selected(
            self._beat_beats[self._beat_sel]
            if 0 <= self._beat_sel < len(self._beat_beats) else None)

    def set_grid_visible(self, visible):
        """Mostra o amaga la graella de compassos/subdivisions.

        El mode «Beats» l'amaga perquè només es vegen les línies de beats.
        """
        self._grid.setVisible(bool(visible))

    def set_beat_edit(self, on):
        """Activa/desactiva l'eina d'edició de beats."""
        self._beat_edit = bool(on)
        if not self._beat_edit:
            self._beat_sel = -1
            self._beat_layer.set_selected(None)
        self.viewport().setCursor(
            Qt.SizeHorCursor if self._beat_edit else Qt.ArrowCursor)
        self.update()

    def _beat_idx_at(self, sp):
        """Índex del beat més pròxim al punt d'escena, si està a prop."""
        if not self._beat_edit or not self._beat_beats:
            return None
        if sp.y() < RULER_H - 2 or sp.y() > RULER_H + WAVEFORM_H + 8:
            return None
        t = self._x_to_time(sp.x())
        idx = min(range(len(self._beat_beats)),
                  key=lambda i: abs(self._beat_beats[i] - t))
        tol = max(3.0 / max(self._pps, 1e-9), 0.002)
        return idx if abs(self._beat_beats[idx] - t) <= tol else None

    def _beat_downbeats_preview(self, old, delta, dbs):
        if abs(delta) <= 1e-12:
            return list(dbs or ())
        return [float(t) + delta if float(t) >= float(old) - 1e-9 else float(t)
                for t in (dbs or ())]

    def set_onsets(self, onsets=None):
        """Pinta/actualitza les línies d'onsets detectats."""
        self._beat_layer.set_onsets(onsets)
        self._snap_onsets = sorted(
            float(t) for t in (onsets or ()) if float(t) >= 0.0)

    def set_tempo_mode(self, tempo_fix: bool, bpm: float, bpb: int,
                       beat_type: int = 4, mapa=None,
                       bpm_unit: str = "negra", tempo_trams=None) -> None:
        self._tempo_fix = bool(tempo_fix)
        self._bpm = float(bpm)
        self._bpb = int(bpb)
        self._beat_type = int(beat_type or 4)
        self._mapa = mapa
        self._tempo_model = list(tempo_trams or ())
        self._bpm_unit = bpm_unit
        self._ruler.update_mode(self._tempo_fix, self._bpm, self._bpb,
                                self._beat_type, mapa, bpm_unit=bpm_unit)
        self._grid.update_mode(self._tempo_fix, self._bpm, self._bpb,
                               self._beat_type, mapa)
        self._tempo_lane.set_mapa(mapa, self._tempo_fix, bpm_unit=bpm_unit)
        self.update()

    def set_bpm_unit(self, bpm_unit: str) -> None:
        """Canvia només la unitat mostrada pel BPM (no toca el model)."""
        self._bpm_unit = bpm_unit
        self._ruler.set_bpm_unit(bpm_unit)
        self._tempo_lane.set_bpm_unit(bpm_unit)
        self.update()

    def set_follow(self, enabled: bool) -> None:
        """Activa/desactiva el seguiment del cursor durant la reproducció."""
        self._follow = bool(enabled)

    def _follow_cursor(self, t: float) -> None:
        """Si el cursor surt de la zona còmoda (o va endavant), desplaça la
        vista perquè quedi a ~15% de l'esquerra (estil DAW)."""
        span = self._view_right - self._view_left
        if span <= 0:
            return
        frac = (t - self._view_left) / span
        if 0.0 <= frac <= 0.85:
            return
        new_l = max(0.0, t - span * 0.15)
        new_r = min(self._durada, new_l + span)
        if new_r - new_l < span:
            new_l = max(0.0, new_r - span)
            new_r = new_l + span
        self._set_view_range(new_l, new_r)

    def set_position(self, t: float, emit: bool = True, snap=None) -> None:
        t = float(t)
        # Amb el snap actiu, el cursor SEGUEIX la graella (com un DAW). Els
        # camins de reproducció/alineació del loop hi passen `snap=False`.
        if snap is None:
            snap = self._snap_on
        if snap:
            t = self._snap(t)
        t = max(0.0, min(t, self._durada))
        self._pos_t = t
        self._cursor.set_time(t, self._pps, self._x_offset, self._view_left)
        self._highlight_active(t)
        if self._follow:
            self._follow_cursor(t)
        if emit:
            self.positionChanged.emit(t)

    def zoom_in(self) -> None:
        self._zoom_at(0.5)

    def zoom_out(self) -> None:
        self._zoom_at(2.0)

    def zoom_full(self) -> None:
        self._zoom_full()

    def zoom_to(self, left: float, right: float) -> None:
        self._set_view_range(max(0.0, left), min(self._durada, right))

    def rang_visible(self):
        """Rang de temps visible `(esquerra, dreta)` en segons."""
        return self._view_left, self._view_right

    # -- mètodes interns ------------------------------------------------------
    def _zoom_at(self, factor: float) -> None:
        l, r = self._view_left, self._view_right
        ampl = max((r - l) * factor, 0.3)
        centre = self.selected_center()
        if centre is None:
            centre = self._pos_t
        self._center_on(centre, ampl)

    def _zoom_al_punt(self, x: float, ampl: float) -> None:
        """Zoom mantenint a la mateixa columna el temps que hi ha davall `x`.

        És el comportament de la **roda**: el punt que estàs mirant no se'n va
        (el playhead i la selecció no hi tenen res a veure).
        """
        ampl = max(float(ampl), 0.3)
        pps = max(float(self._pps), 1e-9)
        t = self._view_left + (float(x) - self._x_offset) / pps
        w = max(1, self.viewport().width() - LEFT_PAD - RIGHT_PAD)
        frac = min(1.0, max(0.0, (float(x) - LEFT_PAD) / w))
        left = t - frac * ampl
        top = max(0.0, float(self._durada) - ampl)
        left = min(max(0.0, left), top)
        self._set_view_range(left, left + ampl)

    def _zoom_full(self) -> None:
        self._set_view_range(0.0, max(self._durada, 0.5))

    def _set_view_range(self, left: float, right: float) -> None:
        if right <= left:
            right = left + 0.5
        self._view_left = max(0.0, left)
        self._view_right = min(self._durada, right)
        # pps = ample de la viewport en pixels / (right - left)
        w = max(1, self.viewport().width() - LEFT_PAD - RIGHT_PAD)
        self._pps = max(1.0, w / (self._view_right - self._view_left))
        # actualitza items
        self._ruler.update_geometry(self._pps, self._x_offset,
                                    self._view_left, self._view_right)
        self._time_ruler.update_geometry(self._pps, self._x_offset,
                                         self._view_left, self._view_right)
        self._grid.update_geometry(self._pps, self._x_offset,
                                   self._view_left, self._view_right)
        self._beat_layer.update_geometry(self._pps, self._x_offset,
                                         self._view_left, self._view_right)
        self._waveform.update_geometry(self._pps, self._x_offset,
                                       self._view_left, self._view_right)
        self._tempo_lane.update_geometry(self._pps, self._x_offset,
                                         self._view_left, self._view_right)
        self._marcadors.update_geometry(self._pps, self._x_offset,
                                        self._view_left, self._view_right)
        for it in self._chord_items:
            it.set_pps(self._pps, self._x_offset, self._view_left)
        for it in self._section_items:
            it.set_pps(self._pps, self._x_offset, self._view_left)
        # El cursor manté el TEMPS (no la x) en fer zoom/pan
        self._cursor.set_time(self._pos_t, self._pps, self._x_offset,
                              self._view_left)
        self._update_loop_item()
        # L'escena = mida de la viewport (no hi ha scroll del QGraphicsView:
        # tot es dibuixa en coords relatives a la vista)
        wv = max(200, self.viewport().width())
        self._scene.setSceneRect(0, 0, wv, self._total_h)
        self._update_guide_line()
        self._actualitza_nanses_audio()
        self.viewRangeChanged.emit(self._view_left, self._view_right)

    def _temps_a_x(self, t):
        return geo.time_to_x(t, self._view_left, self._x_offset, self._pps)

    def _actualitza_nanses_audio(self, moviment=None):
        posicions = {"start": 0.0, "end": self._durada}
        if moviment is not None and self._audio_gesture:
            posicions[self._audio_gesture["edge"]] = moviment
        for edge, t in posicions.items():
            x = self._temps_a_x(t)
            self._audio_handles[edge].setRect(
                x - 5, RULER_H + 3, 10, 25)

    def _audio_edge_en(self, punt):
        if not (RULER_H <= punt.y() <= RULER_H + 32):
            return None
        posicions = {
            "start": self._temps_a_x(0.0),
            "end": self._temps_a_x(self._durada),
        }
        propers = [(abs(punt.x() - x), edge)
                   for edge, x in posicions.items()]
        dist, edge = min(propers)
        return edge if dist <= 9 else None

    def _previsualitza_edicio_audio(self, t):
        edge = self._audio_gesture["edge"]
        if edge == "start":
            a, b = (t, 0.0) if t < 0 else (0.0, t)
        else:
            a, b = ((self._durada, t) if t > self._durada
                    else (t, self._durada))
        x0, x1 = sorted((self._temps_a_x(a), self._temps_a_x(b)))
        ample = max(200, self.viewport().width())
        x0 = max(0.0, min(float(ample), x0))
        x1 = max(0.0, min(float(ample), x1))
        if x1 <= x0:
            x0 = max(0.0, min(float(ample - 1), x0))
            x1 = x0 + 1.0
        self._audio_preview.setRect(
            x0, RULER_H, x1 - x0, WAVEFORM_H)
        self._audio_preview.setVisible(True)
        self._actualitza_nanses_audio(moviment=t)

    def _temps_arrossegament_audio(self, event):
        punt = self.mapToScene(event.pos())
        t = self._x_to_time(punt.x())
        return self._snap(t) if self._snap_on else t

    def _update_guide_line(self) -> None:
        if self._guide_line is None:
            self._guide_line = QGraphicsLineItem()
            pen = QPen(QColor(GUIDE_COLOR), 1, Qt.DashLine)
            self._guide_line.setPen(pen)
            self._guide_line.setZValue(40)
            self._scene.addItem(self._guide_line)
        # amaga'l per defecte
        line = self._guide_line.line()
        line.setP1(QPointF(-10000, 0))
        line.setP2(QPointF(-10000, 0))
        self._guide_line.setLine(line)
        self._guide_line.setVisible(False)

    def _show_guide_at(self, t: float) -> None:
        if self._guide_line is None:
            self._update_guide_line()
        x = self._x_offset + (t - self._view_left) * self._pps
        line = self._guide_line.line()
        line.setP1(QPointF(x, 0))
        line.setP2(QPointF(x, self._total_h))
        self._guide_line.setLine(line)
        self._guide_line.setVisible(True)

    def _hide_guide(self) -> None:
        if self._guide_line is not None:
            self._guide_line.setVisible(False)

    def _rebuild_chord_items(self) -> None:
        for it in self._chord_items:
            self._scene.removeItem(it)
        self._chord_items.clear()
        self._chord_by_idx.clear()
        n = len(self._acords)
        for i in range(n):
            _c = self._acords[i]
            item = ChordItem(i, float(_c.ini), str(_c.nom), float(_c.fi),
                             self._pps, self._x_offset,
                             LANE_ACC_TOP, LANE_H)
            item.timeChanged.connect(
                lambda nt, idx=i: self._on_chord_time_changed(idx, nt))
            item.endTimeChanged.connect(
                lambda nt, idx=i: self._on_chord_end_changed(idx, nt))
            item.clicked.connect(
                lambda it=item: self._seek_to(
                    float(it.t), "chord", getattr(it, "idx", -1)))
            item.dragStarted.connect(self.editStarted.emit)
            item.dragFinished.connect(self._emit_edit_finished)
            item.dragCancelled.connect(self.editCancelled.emit)
            item.editRequested.connect(
                lambda idx=i: self._on_chord_edit(idx))
            item.deleteRequested.connect(
                lambda idx=i: self.chordDeleteRequested.emit(idx))
            # FIX: el constructor fixa `view_left=0` → cal aplicar-hi la VISTA
            # ACTUAL, si no els items reconstruïts (undo/editar/renombrar/paste)
            # es pinten com si no hi hagués zoom i el clip «salta» fora de vista.
            item.set_pps(self._pps, self._x_offset, self._view_left)
            self._scene.addItem(item)
            self._chord_items.append(item)
            self._chord_by_idx[i] = item

    def _rebuild_section_items(self) -> None:
        for it in self._section_items:
            self._scene.removeItem(it)
        self._section_items.clear()
        self._section_by_idx.clear()
        for i, (ini, fi, lletra, familia) in enumerate(self._seccions):
            item = SectionItem(i, float(ini), float(fi), str(lletra),
                               str(familia), self._pps, self._x_offset,
                               LANE_SEC_TOP, LANE_H)
            item.timeChanged.connect(
                lambda ni, nf, idx=i: self._on_section_changed(idx, ni, nf))
            item.clicked.connect(
                lambda it=item: self._seek_to(
                    float(it.ini), "section", getattr(it, "idx", -1)))
            item.dragStarted.connect(self.editStarted.emit)
            item.dragFinished.connect(self._emit_edit_finished)
            item.dragCancelled.connect(self.editCancelled.emit)
            item.editRequested.connect(
                lambda idx=i: self._on_section_edit(idx))
            item.deleteRequested.connect(
                lambda idx=i: self.sectionDeleteRequested.emit(idx))
            # (mateix FIX que als acords: la vista ACTUAL, no view_left=0)
            item.set_pps(self._pps, self._x_offset, self._view_left)
            self._scene.addItem(item)
            self._section_items.append(item)
            self._section_by_idx[i] = item

    def set_loop(self, a, b) -> None:
        """Fixa/neteja la banda de loop. a=b=None la treu."""
        if a is None or b is None:
            self._loop_a = self._loop_b = None
            self._update_loop_item()
            return
        """Defineix la regió de loop A/B (segons) i la dibuixa."""
        self._loop_a = float(a)
        self._loop_b = float(b)
        self._update_loop_item()

    def _update_loop_item(self) -> None:
        if (self._loop_a is None or self._loop_b is None
                or self._loop_b - self._loop_a <= 1e-9):
            if self._loop_item is not None:
                self._loop_item.setVisible(False)
            return
        if self._loop_item is None:
            self._loop_item = QGraphicsRectItem()
            # Taronja suau (abans groc #ffd166): mateix to que `theme.TL_GUIDE`.
            self._loop_item.setBrush(QBrush(QColor(255, 178, 107, 40)))
            self._loop_item.setPen(QPen(QColor(255, 178, 107, 200), 1))
            self._loop_item.setZValue(-3)
            self._scene.addItem(self._loop_item)
        x0 = self._x_offset + (self._loop_a - self._view_left) * self._pps
        x1 = self._x_offset + (self._loop_b - self._view_left) * self._pps
        self._loop_item.setRect(0, 0, max(1.0, x1 - x0), self._total_h)
        self._loop_item.setPos(x0, 0)
        self._loop_item.setVisible(True)

    def _loop_px(self, t: float) -> float:
        """Coordinada x d'escena per a un temps (per a la hit-test del loop)."""
        return geo.loop_px(t, self._view_left, self._x_offset, self._pps)

    def _tempo_zona(self, x_vista: float):
        """`(índex, zona)` del carril de BPM/compàs a partir d'una x de la VISTA.

        `TempoLayer._zona()` treballa en coordenades LOCALS de l'item (que està
        desplaçat `x_offset`); passar-hi la x de la vista directament deixava un
        error de 12 px a les vores. Aquest mètode és l'únic punt de conversió.
        """
        return self._tempo_lane._zona(float(x_vista) - self._x_offset)

    def _snap_tempo_guia(self, i: int, z: str, t: float) -> float:
        """Posició de la GUIA d'un drag de frontera de tempo (re-tempo).

        Des del 21-10-2026 (`docs/REGLES_DE_LA_APP.md` §13.6) la nansa
        **no** busca la línia de compàs del tram anterior: la jerarquia està
        invertida i el punter mana sobre Δt (el BPM s'adapta en deixar anar).
        Per tant la guia és exactament el que s'aplicarà: el punter amb el
        **snap normal del timeline** (que l'operador pot apagar per a anar-hi
        lliurement damunt del pic de l'ona).

        Es conserva la signatura (índex, zona, t) perquè `TempoLayer` la crida
        per a qualsevol zona; l'índex ja no cal.
        """
        _ = (i, z)
        t_final = float(self._snap(float(t)))
        # La guia vertical acompanya el ratolí per TOT el timeline (ona
        # inclosa), no només dins del carril estret de BPM/compàs: l'operador
        # ha de vore on caurà la frontera damunt del pic de l'ona.
        self._show_guide_at(t_final)
        return t_final

    def _loop_mode_at(self, x: float):
        """Què farà un clic al regle segons l'x (o None = crear loop nou)."""
        return geo.loop_mode_at(x, self._loop_a, self._loop_b,
                                self._view_left, self._x_offset, self._pps)

    def _cursor_regle(self, x: float):
        """Cursor de feedback sobre el regle (vores = ↔, cos = ✥)."""
        m = self._loop_mode_at(x)
        if m in ("a", "b"):
            return Qt.SizeHorCursor
        if m == "move":
            return Qt.SizeAllCursor
        return Qt.ArrowCursor

    def _cursor_a_posicio(self, pos_vista):
        """Cursor del ratolí per a una posició de la vista (sense gest actiu)."""
        sp = self.mapToScene(pos_vista)
        if self._marcador_grabat(sp) is not None:
            return Qt.SizeHorCursor
        if self._audio_edge_en(sp):
            return Qt.SizeHorCursor
        if sp.y() < RULER_H:
            return self._cursor_regle(sp.x())
        if self._beat_edit and self._beat_idx_at(sp) is not None:
            return Qt.SizeHorCursor
        return Qt.ArrowCursor

    def _marcador_grabat(self, punt):
        """Temps del marcador humà davall `punt` (scene), o `None`.

        Només s'agafa a la **franja de davall dels carrils**
        (`MARCADOR_GRAB_TOP..MARCADOR_GRAB_BOT`): la resta del timeline queda
        per als clips, el cursor i el loop.
        """
        if not self._snap_marcadors:
            return None
        if not (MARCADOR_GRAB_TOP <= float(punt.y()) <= MARCADOR_GRAB_BOT):
            return None
        millor = min(self._snap_marcadors,
                     key=lambda m: abs(self._temps_a_x(m) - float(punt.x())))
        if abs(self._temps_a_x(millor) - float(punt.x())) <= MARCADOR_GRAB_PX:
            return float(millor)
        return None

    def _snap_marcador(self, t: float, exclou: float) -> float:
        """Snap per al drag d'un marcador, sense enganxar-se a si mateix.

        Amb el snap «marcadors» s'elimina de la llista el marcador que
        s'arrossega; la resta de modes deleguen en el snap normal del timeline.
        """
        if not self._snap_on:
            return float(t)
        if self._snap_div_nom == "marcadors":
            valors = [v for v in self._snap_marcadors
                      if abs(float(v) - float(exclou)) > 1e-6]
            return self._snap_a_llista(t, valors)
        return self._snap(t)

    def _marcador_temps_segur(self, t: float, exclou: float,
                              actual: float) -> float:
        """Clampa `t` dins la WAV i evita perdre marcadors per separació mínima.

        Si el destí cau massa prop d'un altre marcador, s'aproxima a la vora
        lliure (`SEPARACIO_MIN`); si no hi ha cap vora vàlida, es conserva
        `actual` (el moviment no avança cap a una posició que fusionaria dos
        marcadors).
        """
        t = max(0.0, min(self._durada, float(t)))
        sep = float(M.SEPARACIO_MIN)
        altres = [float(v) for v in self._snap_marcadors
                  if abs(float(v) - float(exclou)) > 1e-6]
        if not any(abs(t - v) < sep for v in altres):
            return t
        proper = min(altres, key=lambda v: abs(v - t))
        # Un microsegon de marge: `SEPARACIO_MIN` és el llindar EXACTE que
        # aplica `normalitza_marcadors`, i la coma flotant pot quedar-hi just
        # per davall (i aleshores es perdria un marcador).
        marge = sep + 1e-6
        candidats = [proper - marge, proper + marge]
        candidats = [c for c in candidats
                     if 0.0 <= c <= self._durada
                     and all(abs(c - v) > sep for v in altres)]
        if not candidats:
            return float(actual)
        return min(candidats, key=lambda c: abs(c - t))

    def _emit_edit_finished(self) -> None:
        """Fi de drag -> amaga la guia i reporta al visor."""
        self._hide_guide()
        self._tanca_bloc()          # DESTÍ del moviment del bloc (§6.3)
        self.editFinished.emit()

    def _x_to_time(self, x: float) -> float:
        """De x de la vista a temps (coords relatives a la vista)."""
        return geo.x_to_time(x, self._view_left, self._x_offset, self._pps)

    def snap(self, t: float) -> float:
        """Arrodoneix `t` a la graella de snap actual (BPM/offset o segons)."""
        return self._snap(t)

    def marques_temps(self) -> List[float]:
        """Instants de les MARQUES del model (= vores de clip).

        Un acord és una marca d'inici; una secció té inici I final. Són els
        «events» o «edit points» de la terminologia dels DAWs.
        """
        marks = [float(a[0]) for a in self._acords]
        for s in self._seccions:
            marks.append(float(s[0]))
            marks.append(float(s[1]))
        return marks

    def snap_a_marca(self, t: float) -> Optional[float]:
        """Àncora d'edició: si `t` cau a prop d'una MARCA del model, torna
        l'instant EXACTE d'aquella marca; si no, `None`.

        És el snap als *events* dels DAWs professionals (Cubase `Snap Type:
        Events`, Reaper «snap media items/markers»). Cal perquè les marques del
        model VÉNEN DE L'ANÀLISI i no cauen a la graella musical: arrodonir-les
        a la graella les mou uns mil·lisegons i, en una edició que substitueix
        una regió, deixa la vora que s'havia de substituir a 2 ms de la nova i
        la validació (≥ 10 ms) rebutja l'operació sencera.

        La tolerància és en PÍXELS (depèn del zoom), com el «snap distance» del
        Reaper: a dins es veu clar, i a fora no s'hi enganxa res.
        """
        if not self._acords and not self._seccions:
            return None
        tol = SNAP_MARCA_PX / max(1.0, float(self._pps))
        millor, dist = None, None
        for m in self.marques_temps():
            d = abs(m - float(t))
            if d <= tol and (dist is None or d < dist):
                millor, dist = m, d
        return millor

    def _loop_x_to_time(self, x: float) -> float:
        """Temps del regle per a un x d'escena, amb SNAP a la graella.

        S'usa per a la selecció de loop A/B: el loop **sí** que fa snap (com
        els clips). El cursor/playhead continua sent lliure."""
        t = self._x_to_time(x)
        return max(0.0, min(self._durada, self.snap(t)))

    def selected_center(self) -> Optional[float]:
        """Centre temporal del clip seleccionat (o None)."""
        return geo.selected_center(getattr(self, "_sel", ("", -1)),
                                   self._chord_items, self._section_items)

    def rang_seleccio(self):
        """Rang temporal `(inici, fi)` de TOTS els clips seleccionats, o `None`.

        Serveix per al **«zoom a la selecció»**. Els acords usen `t`/`_next_t`;
        les seccions, `ini`/`fi`.
        """
        t0s, t1s = [], []
        for kind, idx in getattr(self, "_multi", set()):
            if kind == "chord" and 0 <= idx < len(self._chord_items):
                it = self._chord_items[idx]
                t0s.append(it.t)
                t1s.append(it._next_t)
            elif kind == "section" and 0 <= idx < len(self._section_items):
                it = self._section_items[idx]
                t0s.append(it.ini)
                t1s.append(it.fi)
            elif kind == "tempo":
                tr = self._trams_tempo()
                if 0 <= idx < len(tr):
                    t0s.append(float(tr[idx][0]))
                    t1s.append(float(tr[idx][1]))
        if not t0s:
            return None
        return (min(t0s), max(t1s))

    def zoom_selection(self) -> None:
        """Ajusta la vista perquè es vegi TOTA la selecció (amb un petit marge)."""
        r = self.rang_seleccio()
        if r is None:
            return
        lo, hi = r
        marge = max(0.5, (hi - lo) * 0.05)
        self._set_view_range(max(0.0, lo - marge), min(self._durada, hi + marge))

    def ensure_cursor_visible(self, landing: float = 0.15) -> None:
        """Desplaça la vista (pan) perquè el cursor vermell quedi visible,
        MANTENINT el ZOOM actual (no el canvia).

        Si el cursor ja és dins de la zona còmoda no fa res. Si se surt (com el
        seek des de les llistes: un salt lluny), desplaça la vista perquè hi
        entri pel ~`landing` des de l'esquerra (mateixa idea que el seguiment
        de la reproducció, `_follow_cursor`).
        """
        span = self._view_right - self._view_left
        if span <= 0:
            return
        frac = (self._pos_t - self._view_left) / span
        if 0.0 <= frac <= 0.85:
            return
        new_l = max(0.0, min(self._pos_t - span * landing,
                             max(0.0, self._durada - span)))
        self._set_view_range(new_l, new_l + span)

    def _center_on(self, centre: float, ampl: float) -> None:
        """Situa la vista centrada a `centre` amb amplada `ampl` (segons)."""
        ampl = max(ampl, 0.3)
        new_l = max(0.0, float(centre) - ampl / 2.0)
        new_r = min(self._durada, new_l + ampl)
        if new_r - new_l < ampl:
            new_l = max(0.0, new_r - ampl)
        self._set_view_range(new_l, new_r)

    def get_position(self) -> float:
        """Retorna el temps del cursor (marca vermella)."""
        return float(self._pos_t)

    def _seek_to(self, t: float, kind: str = "", index: int = -1) -> None:
        """Click a un clip → situa el cursor al seu inici i reporta selecció."""
        self.set_position(float(t), emit=True)
        if kind:
            self.select_clip(kind, index)
            self.clipSelected.emit(kind, index)

    def select_clip(self, kind: str, index: int) -> None:
        """Marca visualment el clip seleccionat (i desmarca la resta)."""
        self._sel = (kind, index) if kind else ("", -1)
        self._multi = {(kind, index)} if kind else set()
        self._sync_selection_visual()
        # Avisem els qui escolten (llistes, franja Editor...) tambe quan la
        # seleccio ve de fora (clic a la llista, menu, etc.), no nomes del
        # propi timeline.
        self.clipSelected.emit(kind, index)

    def selecciona(self, kind: str, index: int, mode: str = "set") -> bool:
        """Punt ÚNIC de selecció per als TRES carrils (regla d'or #11).

        `mode`: `"set"` (substitueix), `"toggle"` (Ctrl+clic) o `"extend"`
        (Shift+clic / rang). Valida el tipus i l'índex ABANS de tocar res, de
        manera que totes les superfícies (ratolí, teclat, menús) poden cridar-lo
        sense duplicar la lògica de cada carril.
        """
        kind = str(kind or "")
        if kind == "chord":
            n = len(self._acords)
        elif kind == "section":
            n = len(self._seccions)
        elif kind == "tempo":
            n = len(self._trams_tempo())
        else:
            return False
        idx = int(index)
        if not (0 <= idx < n):
            return False
        m = str(mode or "set").strip().lower()
        if m == "toggle":
            self.toggle_selection(kind, idx)
        elif m in ("extend", "rang", "range"):
            self.extend_selection(kind, idx)
        else:
            self.select_clip(kind, idx)
        return True

    def _despatxa(self, operacio: str, **kw) -> bool:
        """Envia una ordre al despatx únic del Visor (si n'hi ha).

        El timeline no muta el model per a les ordres de menú/teclat: només
        n'envia la intenció. Les mutacions de gest (arrossegar/redimensionar)
        continuen resolent-se ací perquè necessiten l'estat del ratolí.
        """
        sig = getattr(self, "editCommandRequested", None)
        if sig is None:
            return False
        sig.emit(str(operacio), dict(kw))
        return True

    def nudge(self, direccio: int, estira: bool = False,
              pas=None) -> None:
        """Nudge públic (una sola implementació per al teclat i el despatx)."""
        self._nudge(int(direccio), bool(estira),
                    float(pas) if pas is not None else self._pas_nudge())

    def _on_tempo_selected(self, idx: int) -> None:
        """Clic a la pista de BPM/compàs: selecciona (amb `Ctrl`, toggle)."""
        if idx is None or idx < 0:
            return
        mode = ("toggle" if QApplication.keyboardModifiers() & Qt.ControlModifier
                else "set")
        self.selecciona("tempo", idx, mode)

    def _on_tempo_cursor(self, t: float) -> None:
        """Clic a un bloc de BPM/compàs → cursor al SEU INICI (paritat #11).

        Sense snap: les fronteres del mapa poden ser **lliures** (tall al
        cursor) i el cursor ha de caure exactament a l'inici del clip, no a
        la línia de graella més pròxima.
        """
        self.set_position(float(t), emit=True, snap=False)

    def _on_tempo_moved(self, idx: int, vora: str, t: float) -> None:
        """El layer ha mogut una frontera: marca el gest i propaga el canvi."""
        self._tempo_mogut = True
        self.tempoChangeMoved.emit(idx, vora, t)

    def _sync_selection_visual(self) -> None:
        """Pinta la vora de selecció a tots els items de `self._multi`."""
        for it in self._chord_items:
            it.set_selected(("chord", getattr(it, "idx", -1)) in self._multi)
        for it in self._section_items:
            it.set_selected(("section", getattr(it, "idx", -1)) in self._multi)
        self._tempo_lane.select_multi(
            {i for (k, i) in self._multi if k == "tempo"})

    def selected_keys(self) -> set:
        """Conjunt de (kind, idx) actualment seleccionats (multi-selecció)."""
        return set(self._multi)

    def clear_selection(self) -> None:
        """Buida la selecció (i ho notifica amb un clip buit)."""
        self._sel = ("", -1)
        self._multi = set()
        self._sync_selection_visual()
        self.clipSelected.emit("", -1)

    def select_multi(self, keys) -> None:
        """Fixa la multi-selecció a `keys` (conjunt de (kind, idx)).

        El fa servir el visor després d'enganxar, per deixar seleccionat el bloc
        enganxat."""
        self._multi = {(k, int(i)) for (k, i) in keys}
        self._sel = next(iter(sorted(self._multi)), ("", -1))
        self._sync_selection_visual()
        k, i = self._sel
        self.clipSelected.emit(k, i)

    def toggle_selection(self, kind: str, index: int) -> None:
        """Ctrl+clic: afegeix o treu el clip de la selecció múltiple."""
        key = (kind, index)
        if key in self._multi:
            self._multi.discard(key)
            self._sel = next(iter(self._multi), ("", -1))
        else:
            self._multi.add(key)
            self._sel = key
        self._sync_selection_visual()
        # Emetem sempre el nou `_sel` (no el clip clicat): si l'hem tret, la
        # franja Editor ha de mostrar el clip actiu que queda (o buidar-se).
        nkind, nidx = self._sel
        self.clipSelected.emit(nkind, nidx)

    def _temps_item(self, kind: str, idx: int):
        """Temps d'inici del clip (kind, idx), o `None` si no existeix."""
        return geo.temps_item(kind, idx, self._acords, self._seccions,
                              self._trams_tempo())

    def extend_selection(self, kind: str, index: int) -> None:
        """Shift+clic: selecciona el RANG de clips entre l'àncora i el clicat.

        El rang es calcula per TEMPS (no per índex) i es queda SEMPRE al
        **carril del clip clicat**. Per agafar clips de les dues pistes de cop
        es fa servir el **marquee** (Ctrl+arrossegant, o l'eina «marc»).
        Sense àncora vàlida equival a una selecció simple.
        """
        akind, aidx = self._sel
        t_anc = self._temps_item(akind, aidx)
        t_clic = self._temps_item(kind, index)
        if t_anc is None or t_clic is None:
            self.select_clip(kind, index)
            return
        keys = self.keys_dins_rang(t_anc, t_clic, tempo=(kind == "tempo"))
        keys = {k for k in keys if k[0] == kind}
        if not keys:
            keys = {(kind, index)}
        self._multi = keys
        self._sel = (kind, index)
        self._sync_selection_visual()
        self.clipSelected.emit(kind, index)

    def _trams_tempo(self) -> list:
        """Trossos del mapa de BPM/compàs com a tuples `(ini, fi, bpm, num, den)`."""
        return geo.trams_tempo(getattr(self, "_mapa", None))

    def keys_dins_rang(self, lo: float, hi: float, inclou_fi: bool = True,
                       tempo: bool = False) -> set:
        """Clips l'inici dels quals cau dins `[lo, hi]` (vegeu `timeline_geometry`)."""
        return geo.keys_dins_rang(self._acords, self._seccions,
                                  self._trams_tempo(), lo, hi,
                                  inclou_fi=inclou_fi, tempo=tempo)

    def keys_dins_marc(self, t0: float, t1: float, chords: bool = True,
                       sections: bool = True, tempo: bool = True) -> set:
        """Clips que SONEN dins `[t0, t1]` (marquee; vegeu `timeline_geometry`)."""
        return geo.keys_dins_marc(self._acords, self._seccions,
                                  self._trams_tempo(), self._durada, t0, t1,
                                  chords=chords, sections=sections,
                                  tempo=tempo)

    # -- eina del timeline (fletxa intel·ligent / marc de selecció) -----------
    def set_tool(self, nom: str) -> None:
        """Eina del timeline: «intel·ligent» (per defecte) o «marc»."""
        n = str(nom or "").strip().lower()
        self._tool_abans = None
        self._tool = "marc" if n.startswith("marc") else "intel·ligent"
        self._marquee = None
        self.viewport().setCursor(
            Qt.CrossCursor if self._tool == "marc" else Qt.ArrowCursor)
        self.viewport().update()

    def tool(self) -> str:
        """Eina vigent: «intel·ligent» o «marc»."""
        return self._tool

    def _activa_eina_temporal(self):
        """Mentres Ctrl+Shift estan premuts, passa a l'eina «marc»."""
        if self._tool_abans is None:
            self._tool_abans = self._tool
            self._tool = "marc"
            self.viewport().setCursor(Qt.CrossCursor)
            self.update()

    def _restaura_eina_temporal(self):
        """En deixar anar Ctrl o Shift, torna a l'eina que hi havia."""
        if self._tool_abans is not None:
            self._tool = self._tool_abans
            self._tool_abans = None
            self.viewport().setCursor(
                Qt.CrossCursor if self._tool == "marc" else Qt.ArrowCursor)
            self.update()

    def _inicia_marc(self, event, temporal: bool = False) -> None:
        """Comença el rectangle de selecció (eina «marc» o Ctrl+arrossegament)."""
        p = (event.position() if hasattr(event, "position") else event.pos())
        self._marquee = [float(p.x()), float(p.y()), float(p.x()), float(p.y())]
        self._marquee_ctrl = bool(
            temporal and (event.modifiers() & Qt.ControlModifier))
        self.viewport().update()

    def _marc_o_clic(self, x0, y0, x1, y1, ctrl: bool = False) -> None:
        """Tanca el rectangle: selecciona el que HI SONA a dins.

        Un arrossegament minúscul es tracta com un clic (mou el cursor i buida
        la selecció) perquè l'usuari no es quedi amb una selecció fantasma.
        """
        if abs(x1 - x0) < 3.0 and abs(y1 - y0) < 3.0:
            if ctrl:
                # Ctrl+CLIC (sense arrossegar) = afegir/treure de la selecció:
                # la via temporal no ha de trencar el toggle de sempre.
                it = self.itemAt(QPoint(int(x0), int(y0)))
                if isinstance(it, (ChordItem, SectionItem)):
                    kind = ("chord" if isinstance(it, ChordItem)
                            else "section")
                    self.selecciona(kind, getattr(it, "idx", -1), "toggle")
                    return
                if isinstance(it, TempoLayer):
                    # El carril ③ també fa toggle (abans el marquee el deixava
                    # fora i el Ctrl+clic ESBORRAVA la selecció).
                    ti, _z = self._tempo_zona(x0)
                    if ti >= 0:
                        self.selecciona("tempo", ti, "toggle")
                        return
            sp = self.mapToScene(QPoint(int(x0), int(y0)))
            t = max(0.0, min(self._durada, self._x_to_time(sp.x())))
            self.set_position(t)
            if self._multi:
                self.clear_selection()
            return
        p0 = self.mapToScene(QPoint(int(min(x0, x1)), int(min(y0, y1))))
        p1 = self.mapToScene(QPoint(int(max(x0, x1)), int(max(y0, y1))))
        t0, t1 = sorted((self._x_to_time(p0.x()), self._x_to_time(p1.x())))
        y0s, y1s = sorted((p0.y(), p1.y()))
        cobra_acc = (y1s > LANE_ACC_TOP) and (y0s < LANE_ACC_TOP + LANE_H)
        cobra_sec = (y1s > LANE_SEC_TOP) and (y0s < LANE_SEC_TOP + LANE_H)
        cobra_tmp = ((y1s > LANE_TEMPO_TOP)
                     and (y0s < LANE_TEMPO_TOP + LANE_TEMPO_H))
        keys = self.keys_dins_marc(t0, t1, chords=cobra_acc,
                                   sections=cobra_sec, tempo=cobra_tmp)
        if not keys:
            self.clear_selection()
            return
        self._multi = set(keys)
        self._sel = next(iter(sorted(self._multi)), ("", -1))
        self._sync_selection_visual()
        k, i = self._sel
        self.clipSelected.emit(k, i)

    def drawForeground(self, painter, rect) -> None:
        """Rectangle del marquee: es veu NOMÉS mentre s'arrossega.

        En deixar anar el botó desapareix: el rectangle era una guia visual, la
        selecció queda feta als clips.
        """
        if self._marquee is None:
            return
        x0, y0, x1, y1 = self._marquee
        p0 = self.mapToScene(QPoint(int(min(x0, x1)), int(min(y0, y1))))
        p1 = self.mapToScene(QPoint(int(max(x0, x1)), int(max(y0, y1))))
        r = QRectF(p0, p1).normalized()
        pen = QPen(QColor(theme.TL_CURSOR))
        pen.setStyle(Qt.DashLine)
        painter.setPen(pen)
        farc = QColor(theme.TL_CURSOR)
        farc.setAlpha(48)
        painter.setBrush(QBrush(farc))
        painter.drawRect(r)

    # -- buffer intern copiar/retallar/enganxar (D.2.b) -----------------------
    def has_clipboard(self) -> bool:
        """Hi ha alguna cosa al buffer intern de copiar/enganxar?"""
        return bool(self._clipboard)

    def copy_selection(self) -> None:
        """Copia la selecció al buffer intern, relativa al clip més antic.

        Guarda, per carril, les llistes relatives **i la llargada del bloc**
        (`chord_len`/`section_len`), més `bloc_fi` (final de la selecció = inici
        del primer clip NO seleccionat, que és l'àncora per defecte si el cursor
        no s'ha mogut) i `cursor_copy`. Així l'enganxat pot **sobreescriure** una
        regió (regla d'or #4: la suma de clips ha de ser sempre la durada de la
        WAV; la cançó no pot créixer)."""
        keys = self.selected_keys()
        if not keys:
            return
        chords, chord_fis, sections, tempo_bloc = [], [], [], []
        for kind, idx in sorted(keys, key=lambda k: (k[0], k[1])):
            if kind == "chord" and 0 <= idx < len(self._acords):
                c = self._acords[idx]
                chords.append((float(c.ini), str(c.nom)))
                chord_fis.append(float(c.fi))
            elif kind == "section" and 0 <= idx < len(self._seccions):
                ini, fi, lletra, fam = self._seccions[idx]
                sections.append((float(ini), float(fi), str(lletra), str(fam)))
            elif kind == "tempo":
                model = list(getattr(self, "_tempo_model", ()) or ())
                if not model:
                    mapa = getattr(self, "_mapa", None)
                    model = list(getattr(mapa, "trams", ()) or ())
                if 0 <= idx < len(model):
                    tempo_bloc.append(model[idx])
        if not chords and not sections and not tempo_bloc:
            return
        chords.sort(key=lambda x: x[0])
        sections.sort(key=lambda x: x[0])
        tempo_bloc.sort(key=lambda x: float(x[0]))
        # Cada carril es normalitza al SEU propi inici: així, en una selecció
        # mixta, els dos blocs s'enganxen a partir del cursor sense deixar forats.
        inici_ac = chords[0][0] if chords else 0.0
        inici_sec = sections[0][0] if sections else 0.0
        inici_tp = float(tempo_bloc[0][0]) if tempo_bloc else 0.0
        inici = min([c[0] for c in chords] + [s[0] for s in sections]
                    + [float(t[0]) for t in tempo_bloc])
        bloc_fi = max(chord_fis + [s[1] for s in sections]
                      + [float(t[1]) for t in tempo_bloc])
        self._clipboard = {
            "offset": inici,
            "chords": [(t - inici_ac, name) for (t, name) in chords],
            "chord_len": (max(chord_fis) - inici_ac) if chord_fis else 0.0,
            "sections": [(ini - inici_sec, fi - inici_sec, ll, fam)
                         for (ini, fi, ll, fam) in sections],
            "section_len": ((max(s[1] for s in sections) - inici_sec)
                            if sections else 0.0),
            # Trams de BPM/compàs: relatius al SEU propi inici (com els
            # altres carrils) + la llargada del bloc.
            "tempo": [mapa_tempo.TramMapa(
                float(t[0]) - inici_tp, float(t[1]) - inici_tp,
                float(t[2]), getattr(t, "tipus", "normal"),
                f"{int(t[3])}/{int(t[4])}",
                getattr(t, "agrupacio", ""), getattr(t, "n", None),
                getattr(t, "beat_unit", None)) for t in tempo_bloc],
            "tempo_len": ((max(float(t[1]) for t in tempo_bloc) - inici_tp)
                          if tempo_bloc else 0.0),
            "bloc_fi": bloc_fi,
            "cursor_copy": float(self._pos_t),
        }
        # El cursor va al FINAL del bloc copiat (= inici del 1r clip NO
        # seleccionat) perquè «Enganxa» hi pega just a continuació.
        self.set_position(float(bloc_fi), snap=False)

    def _delete_selection(self) -> None:
        """Esborra la selecció (1 clip -> senyal individual; >1 -> batch)."""
        multi = self.selected_keys()
        # Els trams de BPM/compàs no tenen item propi amb senyal d'esborrar:
        # van SEMPRE pel camí de grup, tambe quan n'hi ha un de sol.
        if multi and next(iter(multi))[0] == "tempo":
            self.multiDeleteRequested.emit(sorted(multi))
            return
        if len(multi) > 1:
            self.multiDeleteRequested.emit(sorted(multi))
            return
        for items, sig in ((self._chord_items, self.chordDeleteRequested),
                           (self._section_items, self.sectionDeleteRequested)):
            for it in items:
                if getattr(it, "_selected", False):
                    sig.emit(getattr(it, "idx", -1))
                    return

    def cut_selection(self) -> None:
        """Retalla: copia al buffer intern i esborra la selecció."""
        self.copy_selection()
        self._delete_selection()

    def paste_at_cursor(self) -> None:
        """Enganxa el buffer intern al cursor (la inserció la fa el visor)."""
        if not self._clipboard:
            return
        self.pasteRequested.emit(dict(self._clipboard), float(self._pos_t))

    # -- gestió d'events dels items (constraint + propagació) -----------------
    def _bloc_del_gest(self, idx: int, kind: str = "chord"):
        """Bloc **consecutiu** de clips del tipus `kind` que arrossega el gest."""
        return geo.bloc_del_gest(self._multi, idx, kind)

    def _on_chord_body_drag(self, idx: int, new_t: float) -> None:
        """Arrossegar el COS d'un clip d'acord = moure el BLOC (§6.3).

        El destí pot **tallar/eliminar** marques de sota i, per tant, l'operació
        es resol SENCERA al final del gest (`_tanca_bloc`). Mentre dura el gest
        només es mostra un **avançament visual**: NO es toca el MODEL (`_acords`),
        perquè reconstruir els items des de dins de l'event de l'item que
        s'arrossega és invàlid (i perquè el bloc pot canviar de nombre de
        marques)."""
        item = self._chord_items[idx]
        g = self._bloc_gest
        if g is None or g.get("idx") != idx:
            first, last = self._bloc_del_gest(idx)
            g = {
                "first": first, "last": last, "idx": idx,
                "t0": float(self._acords[idx][0]),
                "dt": 0.0,
                "acords0": list(self._acords),
            }
            self._bloc_gest = g
        t0 = float(getattr(item, "_drag_t0", g["t0"]))
        a0 = float(g["acords0"][g["first"]][0])
        b0 = (float(g["acords0"][g["last"] + 1][0])
              if g["last"] + 1 < len(g["acords0"]) else self._durada)
        dt = self._snap(new_t) - t0
        dt = max(-a0, min(self._durada - b0, dt))
        g["dt"] = dt
        a2, b2 = a0 + dt, b0 + dt
        for i in range(g["first"], g["last"] + 1):
            self._chord_items[i].set_time(float(g["acords0"][i][0]) + dt)
        if g["last"] + 1 < len(self._chord_items):
            self._chord_items[g["last"]].set_next_t(b2)
        if g["first"] - 1 >= 0:
            self._chord_items[g["first"] - 1].set_next_t(a2)
        self._show_guide_at(a2)

    def _on_section_body_drag(self, idx: int, new_ini: float,
                              new_fi: float) -> None:
        """Arrossegar el COS d'una secció = moure el BLOC (§6.3, paritat #11).

        Mirall de `_on_chord_body_drag`: el DESTÍ es resol al final del gest
        (`_tanca_bloc`), que pot tallar/eliminar seccions i fer forats («-»)."""
        g = self._bloc_gest
        if (g is None or g.get("kind") != "section"
                or g.get("idx") != idx):
            first, last = self._bloc_del_gest(idx, "section")
            g = {"kind": "section", "first": first, "last": last, "idx": idx,
                 "t0": float(self._seccions[idx][0]), "dt": 0.0,
                 "items0": [tuple(s) for s in self._seccions]}
            self._bloc_gest = g
        a0 = float(g["items0"][g["first"]][0])
        b0 = float(g["items0"][g["last"]][1])
        dt = self._snap(new_ini) - float(g["items0"][idx][0])
        dt = max(-a0, min(self._durada - b0, dt))
        g["dt"] = dt
        for i in range(g["first"], g["last"] + 1):
            s = g["items0"][i]
            self._section_items[i].set_ini(float(s[0]) + dt)
            self._section_items[i].set_fi(float(s[1]) + dt)
        self._show_guide_at(a0 + dt)

    def _tanca_bloc(self) -> None:
        """Resol el DESTÍ del moviment del bloc en acabar el gest (§6.3).

        Val per a **acords** i **seccions** (paritat d'edició #11). Fixa el
        model (`mou_bloc_acords` / `mou_bloc_seccions`) sense tocar els items: el
        re-render es fa després, fora de l'event de l'item que s'acaba de deixar
        anar. El Visor llegirà el model ja resolt a `editFinished`."""
        g = self._bloc_gest
        self._bloc_gest = None
        if not g:
            return
        if abs(float(g.get("dt", 0.0))) < 1e-9:
            return
        canviat = False
        if g.get("kind") == "section":
            nou = pipeline.mou_bloc_seccions(
                g["items0"], g["first"], g["last"], g["dt"], self._durada)
            if nou != [tuple(s) for s in self._seccions]:
                self._seccions = [tuple(s) for s in nou]
                canviat = True
        else:
            nou = pipeline.mou_bloc_clips(g["acords0"], g["first"], g["last"],
                                          g["dt"], self._durada,
                                          pipeline.FORAT_ACORD)
            if nou != list(self._acords):
                self._acords = list(nou)
                canviat = True
        if canviat:
            # El re-render (set_data reconstrueix items) es fa al següent cicle
            # de l'esdeveniment: estem dins del release de l'item que s'ha
            # deixat anar i esborrar-lo aquí mateix no és segur.
            QTimer.singleShot(0, self._refresca_items)

    def _refresca_items(self) -> None:
        """Re-render del timeline amb el MODEL actual (items reconstruïts)."""
        dades_a = list(self._acords)
        dades_s = list(self._seccions)
        try:
            self.set_data(dades_a, dades_s)
        except RuntimeError:
            # L'escena ja s'ha destruït (el visor s'ha tancat entre el gest i el
            # `QTimer.singleShot`): no hi ha res a repintar.
            return

    def _on_chord_time_changed(self, idx: int, new_t: float) -> None:
        """Mou l'inici de l'acord idx a new_t (amb snap + constraint)."""
        if idx < 0 or idx >= len(self._acords):
            return
        # Arrossegar el COS = moure el BLOC (§6.3). El duplicat és Ctrl+D.
        if (getattr(self._chord_items[idx], "_drag_mode", None)
                == ChordItem.ZONE_BODY):
            self._on_chord_body_drag(idx, new_t)
            return
        old_t = float(self._acords[idx][0])
        # Vores LLIURES (§6.6): el tall/eliminació del veí el resol
        # `redimensiona_clips` (§6.3); només cal que el clip no quede buit.
        new_t_s = max(0.0, min(float(self._acords[idx].fi) - MIN_GAP_S,
                               self._durada, self._snap(new_t)))
        if abs(new_t_s - old_t) < 1e-9:
            return
        self._show_guide_at(new_t_s)
        n_abans = len(self._acords)
        self._acords = list(pipeline.redimensiona_clips(
            self._acords, idx, "ini", new_t_s, self._durada,
            pipeline.FORAT_ACORD))
        if len(self._acords) != n_abans:      # ha tallat/eliminat un veí
            QTimer.singleShot(0, self._refresca_items)
        else:
            self._chord_items[idx].set_time(new_t_s)
            if idx - 1 >= 0:
                self._chord_items[idx - 1].set_next_t(new_t_s)
        self.chordTimeMoved.emit(idx, new_t_s)

    def _on_chord_end_changed(self, idx: int, new_next_t: float) -> None:
        """Mou el final de l'acord idx (= inici del següent) a new_next_t."""
        if idx < 0 or idx >= len(self._acords):
            return
        # En un moviment de BLOC (cos) ho resol `_on_chord_body_drag` +
        # `_tanca_bloc`; aquí no s'ha de moure res.
        if (getattr(self._chord_items[idx], "_drag_mode", None)
                == ChordItem.ZONE_BODY):
            return
        old_t = float(self._acords[idx][0])
        # Vores LLIURES (§6.6): només cal no invertir ni sortir de la WAV; el
        # tall/eliminació del que hi ha a sota el resol `redimensiona_clips`.
        new_t_s = max(old_t + MIN_GAP_S,
                      min(self._durada, self._snap(new_next_t)))
        self._show_guide_at(new_t_s)
        if idx + 1 < len(self._acords):
            n_old_t = float(self._acords[idx + 1][0])
            if abs(new_t_s - n_old_t) < 1e-9:
                return
            n_abans = len(self._acords)
            self._acords = list(pipeline.redimensiona_clips(
                self._acords, idx, "fi", new_t_s, self._durada,
                pipeline.FORAT_ACORD))
            if len(self._acords) != n_abans:  # ha tallat/eliminat un veí
                QTimer.singleShot(0, self._refresca_items)
            else:
                self._chord_items[idx].set_next_t(new_t_s)
                self._chord_items[idx + 1].set_time(new_t_s)
            self.chordEndMoved.emit(idx, new_t_s)
        else:
            # Últim clip: el final ÉS la WAV (regla d'or #4), però ENCONGIR-LO
            # sí que s'edita: es crea el clip de CUA (`forat`) i l'edició queda
            # lliure (§6.3). Paritat #11: l'estructura ja ho permetia.
            new_t_s = max(old_t + MIN_GAP_S,
                          min(self._durada, self._snap(new_next_t)))
            if abs(new_t_s - float(self._durada)) < 1e-9:
                return                    # estirar més enllà de la WAV: res a fer
            self._show_guide_at(new_t_s)
            self._acords = list(pipeline.redimensiona_clips(
                self._acords, idx, "fi", new_t_s, self._durada,
                pipeline.FORAT_ACORD))
            QTimer.singleShot(0, self._refresca_items)
            self.chordEndMoved.emit(idx, new_t_s)

    def _on_chord_edit(self, idx: int) -> None:
        """Doble-clic: obre el RenameEditor inline."""
        item = self._chord_by_idx.get(idx)
        if item is None:
            return
        self._open_rename(item, item.name, idx, "chord")

    def _on_section_changed(self, idx: int, new_ini: float,
                            new_fi: float) -> None:
        """Redimensiona/mou una secció amb la MATEIXA lògica que els acords.

        Regla d'or: el fi d'una secció és l'inici de la següent.
          - vora esquerra: mou l'inici (i el fi de l'anterior)
          - vora dreta:    mou el fi (= inici de la següent)
          - cos:           desplaça la secció sencera
        """
        if idx < 0 or idx >= len(self._seccions):
            return
        # Moviment de BLOC de seccions: l'arrossega `_on_section_body_drag`
        # (paritat #11 amb els acords; abans ho feia `_move_section_group`).
        ini_o, fi_o, lletra, familia = self._seccions[idx]
        zone = self._section_items[idx]._drag_mode
        n = len(self._seccions)

        if zone == SectionItem.ZONE_RIGHT:
            # Mou el FI -> és l'inici de la següent (vora LLIURE, §6.6)
            nt = max(ini_o + MIN_SEC_LEN_S,
                     min(self._durada, self._snap(new_fi)))
            n_abans = len(self._seccions)
            self._seccions = [tuple(s) for s in pipeline.redimensiona_seccio(
                self._seccions, idx, "fi", nt, self._durada)]
            if len(self._seccions) != n_abans:
                QTimer.singleShot(0, self._refresca_items)
            else:
                self._section_items[idx].set_fi(nt)
                if idx + 1 < n:
                    self._section_items[idx + 1].set_ini(nt)
            self._show_guide_at(nt)
            self.sectionMoved.emit(idx, ini_o, nt)
            return

        if zone == SectionItem.ZONE_BODY:
            # Arrossegar el COS = moure el BLOC (paritat d'edició #11 amb els
            # acords): el gest es resol sencer al `release` (`_tanca_bloc`).
            self._on_section_body_drag(idx, new_ini, new_fi)
            return

        # LEFT / NONE: mou l'INICI (i el fi de l'anterior)

        # Vora LLIURE (§6.6): només límit [0, fi-MIN]; el veí el resol el nucli.
        nt = max(0.0, min(fi_o - MIN_SEC_LEN_S, self._snap(new_ini)))
        n_abans = len(self._seccions)
        self._seccions = [tuple(s) for s in pipeline.redimensiona_seccio(
            self._seccions, idx, "ini", nt, self._durada)]
        if len(self._seccions) != n_abans:
            QTimer.singleShot(0, self._refresca_items)
        else:
            self._section_items[idx].set_ini(nt)
            if idx - 1 >= 0:
                self._section_items[idx - 1].set_fi(nt)
        self._show_guide_at(nt)
        self.sectionMoved.emit(idx, nt, fi_o)

    def _on_section_edit(self, idx: int) -> None:
        item = self._section_by_idx.get(idx)
        if item is None:
            return
        self._open_rename(item, item.lletra, idx, "section")

    def _open_rename(self, item: QGraphicsItem, initial: str, idx: int,
                    kind: str) -> None:
        # Calculem el centre de l'item en coordenades de viewport → finestra
        rect = item.boundingRect()
        scene_center = QPointF(rect.center().x(), rect.center().y())
        viewport_pt = self.mapFromScene(scene_center)
        global_pt = self.viewport().mapToGlobal(
            QPoint(viewport_pt.x(), viewport_pt.y()))
        editor = RenameEditor(
            self, initial,
            on_commit=lambda text: self._commit_rename(kind, idx, item, text),
            on_cancel=lambda: None,
            width=int(max(120, rect.width())),
        )
        # centra el QLineEdit a sobre de l'item
        editor.move(global_pt.x() - editor.width() // 2,
                    global_pt.y() - editor.height() // 2)
        editor.show()
        editor.raise_()
        editor.setFocus()

    def _commit_rename(self, kind: str, idx: int, item: QGraphicsItem,
                       text: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        if kind == "chord":
            _c = self._acords[idx]
            self._acords[idx] = pipeline.Clip(
                float(_c[0]), float(_c[1]), (text,) + tuple(_c[2][1:]))
            item.name = text
            item.update()
            self.chordRenamed.emit(idx, text)
        else:
            ini, fi, _ll, fam = self._seccions[idx]
            self._seccions[idx] = (ini, fi, text, fam or text)
            item.lletra = text
            item.update()
            self.sectionRenamed.emit(idx, text, fam or text)

    # -- highlight de l'acord/secció activa -----------------------------------
    def _highlight_active(self, t: float) -> None:
        # acords: l'últim amb t <= t
        for it in self._chord_items:
            it.set_active(False)
        if self._chord_items:
            k = 0
            for i, (ta, *_r) in enumerate(self._acords):
                if ta <= t:
                    k = i
                else:
                    break
            if 0 <= k < len(self._chord_items):
                self._chord_items[k].set_active(True)
        # seccions
        for it in self._section_items:
            it.set_active(False)
        if self._section_items:
            for i, (ini, fi, *_r) in enumerate(self._seccions):
                if ini <= t < fi:
                    if 0 <= i < len(self._section_items):
                        self._section_items[i].set_active(True)
                    break

    # -- events de la vista ---------------------------------------------------
    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._set_view_range(self._view_left, self._view_right)

    def wheelEvent(self, event) -> None:
        """Roda = zoom al punt del ratolí (el temps davall el punter no es mou).
        Shift+roda = desplaçament horitzontal (pan)."""
        delta = event.angleDelta().y()
        if delta == 0:
            return
        if event.modifiers() & Qt.ShiftModifier:
            span = self._view_right - self._view_left
            dt = -delta / 120.0 * span * 0.1
            new_l = max(0.0, self._view_left + dt)
            new_r = min(self._durada, new_l + span)
            if new_r - new_l < span:
                new_l = max(0.0, new_r - span)
            self._set_view_range(new_l, new_r)
            event.accept()
            return
        # La roda seguix el RATOLÍ (no el playhead ni la selecció): el temps
        # que hi ha davall el punter es queda a la mateixa columna.
        ampl = max((self._view_right - self._view_left) *
                   (0.85 if delta > 0 else (1.0 / 0.85)), 0.3)
        self._zoom_al_punt(event.pos().x(), ampl)
        event.accept()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.RightButton:
            # Si el botó dret cau SOBRE un beat (mode edició) -> menú del beat.
            sp_beat = self.mapToScene(event.pos())
            idx_beat = self._beat_idx_at(sp_beat)
            if idx_beat is not None:
                self._beat_sel = idx_beat
                self._beat_layer.set_selected(self._beat_beats[idx_beat])
                gp = event.globalPos() if hasattr(event, "globalPos") \
                    else self.mapToGlobal(event.pos())
                self.beatContextMenuRequested.emit(
                    idx_beat, gp, self._beat_beats[idx_beat])
                event.accept()
                return
            # Si el botó dret no cau sobre un beat, la selecció de beat deixa
            # de ser la selecció activa (Del/Insert no han d'actuar-hi).
            if self._beat_edit:
                self._beat_sel = -1
                self._beat_layer.set_selected(None)
            # Si el botó dret cau SOBRE un clip -> menu contextual (i el
            # seleccionem). Si cau al buit -> pan, com sempre.
            it = self.itemAt(event.pos())
            if isinstance(it, TempoLayer):
                # Pista de BPM/compas: l'escena mostra el SEU menu.
                self.setFocus()
                super().mousePressEvent(event)
                event.accept()
                return
            if isinstance(it, (ChordItem, SectionItem)):
                kind = "chord" if isinstance(it, ChordItem) else "section"
                idx = getattr(it, "idx", -1)
                self.setFocus()
                self.select_clip(kind, idx)
                gp = event.globalPos() if hasattr(event, "globalPos") \
                    else self.mapToGlobal(event.pos())
                sp = self.mapToScene(event.pos())
                self.clipContextMenuRequested.emit(
                    kind, idx, gp, self._x_to_time(sp.x()))
                event.accept()
                return
            # Botó dret DINS la banda del loop (i sense cap clip a sota) → menú
            # del loop (copiar/retallar/enganxar tot el que hi ha a dins).
            sp = self.mapToScene(event.pos())
            t = self._x_to_time(sp.x())
            if (self._loop_a is not None and self._loop_b is not None
                    and self._loop_a - 1e-9 <= t <= self._loop_b + 1e-9):
                gp = event.globalPos() if hasattr(event, "globalPos") \
                    else self.mapToGlobal(event.pos())
                self.loopContextMenuRequested.emit(gp)
                event.accept()
                return
            # Botó dret arrossegat = scroll horitzontal (pan)
            self._pan_drag = True
            self._pan_x0 = event.pos().x()
            self._pan_left0 = self._view_left
            self._pan_span0 = self._view_right - self._view_left
            self.viewport().setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        if event.button() == Qt.LeftButton:
            # Si hi ha un clip sota el cursor -> l'escena se n'encarrega
            # (drag / resize / selecció). Sense això, el drag mai arriba!
            self.setFocus()  # perquè Space arribi al timeline
            # Click al regle (a dalt) -> comença una selecció de loop A/B
            sp = self.mapToScene(event.pos())
            edge = self._audio_edge_en(sp)
            if edge:
                self._audio_gesture = {
                    "edge": edge,
                    "start_x": float(sp.x()),
                    "target": 0.0 if edge == "start" else self._durada,
                }
                self.viewport().setCursor(Qt.SizeHorCursor)
                event.accept()
                return
            if sp.y() < RULER_H:
                # Al regle: vora del loop → redimensionar (A/B); dins → moure'l;
                # fora → crear-ne un de nou (com sempre).
                mode = self._loop_mode_at(sp.x())
                if mode is None:
                    t = self._loop_x_to_time(sp.x())
                    self._loop_drag = True
                    self._loop_a = t
                    self._loop_b = t
                    self._update_loop_item()
                else:
                    self._loop_mode = mode
                    self._loop_a0, self._loop_b0 = self._loop_a, self._loop_b
                    self._loop_t0 = self._loop_x_to_time(sp.x())
                event.accept()
                return
            # Eina d'edició de beats: si el clic cau sobre un beat de l'ona,
            # comença un drag de cua. Va abans dels clips perquè la graella
            # de beats és la capa de treball activa.
            if self._beat_edit:
                self._beat_sel = -1
                self._beat_layer.set_selected(None)
            if self._beat_edit and self._beat_idx_at(sp) is not None:
                idx_b = self._beat_idx_at(sp)
                old_b = float(self._beat_beats[idx_b])
                self._beat_sel = idx_b
                self._beat_layer.set_selected(old_b)
                self._beat_gest = {
                    "idx": idx_b,
                    "old": old_b,
                    "cur": old_b,
                    "dx": float(sp.x() - self._temps_a_x(old_b)),
                    "beats0": list(self._beat_beats),
                    "dbs0": list(getattr(self, "_beat_downbeats", [])),
                }
                self.viewport().setCursor(Qt.SizeHorCursor)
                event.accept()
                return
            # Ctrl+arrossegar = MARC temporal (torna a l'eina anterior en
            # deixar anar). Ctrl+Shift mantingut = eina «marc» mentre dura.
            mods_ara = event.modifiers()
            if (mods_ara & Qt.ControlModifier
                    and (mods_ara & Qt.ShiftModifier)):
                self._activa_eina_temporal()
            if (mods_ara & Qt.ControlModifier
                    and not (mods_ara & Qt.ShiftModifier)):
                self.setFocus()
                self._inicia_marc(event, temporal=True)
                event.accept()
                return
            # Eina «marc»: el drag NO mou clips → dibuixa el rectangle de
            # selecció (rubber-band). Pot arrencar a qualsevol punt de les
            # pistes, també damunt d'un clip (com el marquee dels DAWs).
            if self._tool == "marc":
                p = (event.position() if hasattr(event, "position")
                     else event.pos())
                self._marquee = [float(p.x()), float(p.y()),
                                 float(p.x()), float(p.y())]
                self.viewport().update()
                self.setFocus()
                event.accept()
                return
            # Drag d'un marcador humà (només a la franja de davall els carrils).
            marcador = self._marcador_grabat(sp)
            if marcador is not None:
                self.setFocus()
                self._marcador_gest = {
                    "old": marcador, "cur": marcador,
                    "dx": float(sp.x() - self._temps_a_x(marcador)),
                }
                self.viewport().setCursor(Qt.SizeHorCursor)
                event.accept()
                return
            it = self.itemAt(event.pos())
            if isinstance(it, TempoLayer):
                # Pista de BPM/compas (eina intel·ligent): l'escena la gestiona.
                # Si el gest mourà una frontera del mapa, l'emboliquem com UNA
                # sola operacio de desfer (editStarted/editFinished).
                self.setFocus()
                ti, _tz = self._tempo_zona(event.pos().x())
                # Shift+clic = RANG, igual que als altres dos carrils (#11).
                # Sense això el TempoLayer només sabia fer una selecció simple.
                if ti >= 0 and (event.modifiers() & Qt.ShiftModifier):
                    self.selecciona("tempo", ti, "extend")
                    event.accept()
                    return
                if ti >= 0:
                    self._tempo_mogut = False
                    self._tempo_gest = True
                    self.editStarted.emit()
                super().mousePressEvent(event)
                return
            if isinstance(it, (ChordItem, SectionItem)):
                kind = "chord" if isinstance(it, ChordItem) else "section"
                idx = getattr(it, "idx", -1)
                mods = event.modifiers()
                # Ctrl+Shift ja s'ha resolt abans com a eina «marc»; ací només
                # queda Shift+clic (rang).
                if mods & Qt.ShiftModifier:
                    self.setFocus()
                    self.extend_selection(kind, idx)
                    event.accept()
                    return
                super().mousePressEvent(event)
                return
            # Click al fons -> mou el cursor i buida la selecció múltiple
            try:
                pos = event.position() if hasattr(event, "position") else event.pos()
                scene_pt = self.mapToScene(pos)
                t = max(0.0, min(self._durada, self._x_to_time(scene_pt.x())))
                self.set_position(t)
                if self._multi:
                    self.clear_selection()
                self._tempo_lane.deselecciona()
                self._hide_guide()
                event.accept()
            except (TypeError, ValueError):
                super().mousePressEvent(event)
        else:
            super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        """Doble-clic DINS la banda del loop (i sense cap clip a sota) →
        selecciona TOT el que hi ha a dins (acords I seccions)."""
        if event.button() == Qt.LeftButton:
            it = self.itemAt(event.pos())
            if isinstance(it, TempoLayer):
                super().mouseDoubleClickEvent(event)
                return
            sp = self.mapToScene(event.pos())
            t = self._x_to_time(sp.x())
            dins = (self._loop_a is not None and self._loop_b is not None
                    and self._loop_a - 1e-9 <= t <= self._loop_b + 1e-9)
            if dins and not isinstance(it, (ChordItem, SectionItem)):
                self.setFocus()
                self.loopDoubleClicked.emit()
                event.accept()
                return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._beat_gest is not None:
            gest = self._beat_gest
            sp = self.mapToScene(event.pos())
            x = float(sp.x()) - float(gest["dx"])
            t = max(0.0, min(self._durada, self._x_to_time(x)))
            idx = int(gest["idx"])
            beats0 = gest["beats0"]
            prev = beats0[idx - 1] if idx > 0 else None
            if prev is not None:
                t = max(t, float(prev) + 0.005)
            delta = t - float(gest["old"])
            if beats0 and beats0[-1] + delta > self._durada:
                delta = self._durada - beats0[-1]
                t = float(gest["old"]) + delta
            if abs(delta) > 1e-12:
                noves = [float(b) + delta if j >= idx else float(b)
                         for j, b in enumerate(beats0)]
            else:
                noves = [float(b) for b in beats0]
            dbs = self._beat_downbeats_preview(
                float(gest["old"]), delta, gest.get("dbs0"))
            self._beat_layer.set_beats(noves, dbs)
            self._beat_layer.set_selected(t)
            gest["cur"] = t
            event.accept()
            return
        if self._marcador_gest is not None:
            sp = self.mapToScene(event.pos())
            old = float(self._marcador_gest["old"])
            x = float(sp.x()) - float(self._marcador_gest["dx"])
            t = self._snap_marcador(self._x_to_time(x), old)
            t = self._marcador_temps_segur(
                t, old, self._marcador_gest["cur"])
            if abs(t - self._marcador_gest["cur"]) > 1e-9:
                self._marcadors.mou_preview(self._marcador_gest["cur"], t)
                self._marcador_gest["cur"] = t
            event.accept()
            return
        if self._audio_gesture is not None:
            t = self._temps_arrossegament_audio(event)
            self._audio_gesture["target"] = t
            self._previsualitza_edicio_audio(t)
            event.accept()
            return
        if getattr(self, "_pan_drag", False):
            dx = event.pos().x() - self._pan_x0
            dt = -dx / max(self._pps, 1e-9)
            span = self._pan_span0
            max_l = max(0.0, self._durada - span)
            new_l = max(0.0, min(max_l, self._pan_left0 + dt))
            self._set_view_range(new_l, new_l + span)
            event.accept()
            return
        if self._marquee is not None:
            p = (event.position() if hasattr(event, "position")
                 else event.pos())
            self._marquee[2], self._marquee[3] = float(p.x()), float(p.y())
            self.viewport().update()
            event.accept()
            return
        if getattr(self, "_loop_drag", False):
            sp = self.mapToScene(event.pos())
            t = self._loop_x_to_time(sp.x())
            self._loop_a, self._loop_b = min(self._loop_a, t), max(self._loop_a, t)
            self._update_loop_item()
            event.accept()
            return
        if getattr(self, "_loop_mode", None):
            # Moure una vora ('a'/'b') o el loop sencer ('move'), amb snap.
            sp = self.mapToScene(event.pos())
            t = self._loop_x_to_time(sp.x())
            self._loop_a, self._loop_b = loop_after_drag(
                self._loop_mode, t, self._loop_t0, self._loop_a0,
                self._loop_b0, self._durada)
            self._update_loop_item()
            event.accept()
            return
        # Feedback de cursor sobre el regle i la franja de marcadors (només si
        # no arrosseguem res).
        if not (getattr(self, "_loop_drag", False)
                or getattr(self, "_pan_drag", False)):
            self.viewport().setCursor(self._cursor_a_posicio(event.pos()))
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._tool_abans is not None:
            m = QApplication.keyboardModifiers()
            if not ((m & Qt.ControlModifier) and (m & Qt.ShiftModifier)):
                self._restaura_eina_temporal()
        if event.button() == Qt.LeftButton and self._beat_gest is not None:
            gest = self._beat_gest
            self._beat_gest = None
            old = float(gest["old"])
            t = float(gest.get("cur", old))
            self._beat_layer.set_beats(gest["beats0"], gest.get("dbs0"))
            self._beat_sel = int(gest["idx"])
            self._beat_layer.set_selected(old)
            self.viewport().setCursor(Qt.SizeHorCursor)
            if abs(t - old) > 1e-9:
                self.beatMoved.emit(
                    int(gest["idx"]), float(t), True)
            event.accept()
            return
        if event.button() == Qt.LeftButton and self._marcador_gest is not None:
            gest = self._marcador_gest
            self._marcador_gest = None
            old = float(gest["old"])
            sp = self.mapToScene(event.pos())
            x = float(sp.x()) - float(gest["dx"])
            t = self._snap_marcador(self._x_to_time(x), old)
            t = self._marcador_temps_segur(t, old, gest["cur"])
            if abs(t - float(gest["cur"])) > 1e-9:
                self._marcadors.mou_preview(gest["cur"], t)
            self.viewport().setCursor(self._cursor_a_posicio(event.pos()))
            if abs(t - old) > 1e-9:
                self.markerMoved.emit(old, t)
            event.accept()
            return
        if event.button() == Qt.LeftButton and self._audio_gesture is not None:
            gest = self._audio_gesture
            t = self._temps_arrossegament_audio(event)
            edge = gest["edge"]
            frames = 0
            operacio = ""
            sr = int(self._audio.get("sr", 44100))
            total = int(round(self._durada * sr))
            if edge == "start":
                if t < 0:
                    operacio = audio_edit.SILENCI_INICI
                    frames = int(-t * sr + 0.5)
                else:
                    operacio = audio_edit.RETALLA_INICI
                    frames = int(t * sr + 0.5)
                    if frames >= total:
                        frames = 0
            elif t > self._durada:
                operacio = audio_edit.SILENCI_FINAL
                frames = int((t - self._durada) * sr + 0.5)
            else:
                operacio = audio_edit.RETALLA_FINAL
                frames = int(t * sr + 0.5)
                if frames >= total:
                    frames = 0
            mogut = abs(float(event.pos().x()) - gest["start_x"]) >= 3
            self._audio_gesture = None
            self._audio_preview.setVisible(False)
            self._actualitza_nanses_audio()
            self.viewport().setCursor(Qt.ArrowCursor)
            if mogut and frames > 0:
                self.audioEditRequested.emit(operacio, frames)
            event.accept()
            return
        if event.button() == Qt.LeftButton and self._marquee is not None:
            x0, y0, x1, y1 = self._marquee
            ctrl = self._marquee_ctrl
            self._marquee = None          # el rectangle desapareix en deixar anar
            self._marquee_ctrl = False    # ...i tot torna a l'eina intel·ligent
            self.viewport().update()
            self._marc_o_clic(x0, y0, x1, y1, ctrl=ctrl)
            event.accept()
            return
        if event.button() == Qt.RightButton and getattr(self, "_pan_drag", False):
            self._pan_drag = False
            self.viewport().setCursor(Qt.ArrowCursor)
            event.accept()
            return
        if getattr(self, "_loop_mode", None):
            self._loop_mode = None
            self._loop_a0 = self._loop_b0 = self._loop_t0 = None
            if (self._loop_a is not None and self._loop_b is not None
                    and self._loop_b - self._loop_a > 1e-9):
                self.loopChanged.emit(self._loop_a, self._loop_b)
            event.accept()
            return
        if getattr(self, "_loop_drag", False):
            self._loop_drag = False
            if (self._loop_b is not None and self._loop_a is not None
                    and self._loop_b - self._loop_a > 0.1):
                self.loopChanged.emit(self._loop_a, self._loop_b)
            else:
                self._loop_a = self._loop_b = None
                self._update_loop_item()
            event.accept()
            return
        # PRIMER deixem que el layer resolga el release (pot emetre `tramMoved`;
        # així el canvi de tempo ja és al model) i DESPRÉS tanquem el gest. A
        # l'inrevés, `editFinished` s'executava abans d'aplicar el canvi i
        # l'operació quedava fora de l'undo.
        super().mouseReleaseEvent(event)
        if getattr(self, "_tempo_gest", False):
            self._tempo_gest = False
            self._hide_guide()
            if self._tempo_mogut:
                self.editFinished.emit()
            else:
                self.editCancelled.emit()
            self._tempo_mogut = False

    def set_snap(self, on=None, divisio=None) -> None:
        """Configura el snap: `on` (interruptor) i `divisio` (nom de la graella)."""
        if on is not None:
            self._snap_on = bool(on)
        if divisio is not None:
            self._snap_div_nom = str(divisio)
            if hasattr(self, "_grid"):
                self._grid.set_divisio(self._snap_div_nom)
            if hasattr(self, "_ruler"):
                self._ruler.set_divisio(self._snap_div_nom)
        self.update()

    def set_snap_beats(self, beats=None):
        """Beats de QM per al mode de snap «qm_beats»."""
        self._snap_qm_beats = sorted(
            float(t) for t in (beats or ()) if float(t) >= 0.0)
        self.update()

    def _snap_step(self) -> float:
        """Pas de snap: la divisió triada (BPM·compàs) o la de zoom (auto)."""
        if self._snap_div_nom:
            d = graella.DIVISIONS.get(self._snap_div_nom)
            mapa = getattr(self, "_mapa", None)
            if d and mapa is not None:
                # El mapa mana també quan és constant: pot ser 6/8 o 5/16.
                bar_s, beat_s, _sub_s = mapa.durations(self._pos_t)
                if d[0] == "bars":
                    return bar_s * int(d[1])
                _num, den = mapa.signatura(self._pos_t)
                quarter_s = beat_s * (float(den) / 4.0)
                return quarter_s * float(d[1])
            s = graella.divisio_segons(self._snap_div_nom, self._bpm,
                                       self._tempo_fix, self._bpb,
                                       getattr(self, "_beat_type", 4))
            if s > 0:
                return s
        return snap_step(self._tempo_fix, self._bpm, self._bpb, self._pps,
                         mapa=getattr(self, "_mapa", None))

    @staticmethod
    def _snap_a_llista(t: float, valors) -> float:
        """Encaixa a l'element més pròxim de `valors`; si no n'hi ha, deixa `t`."""
        candidats = [float(v) for v in (valors or ()) if float(v) >= 0.0]
        if not candidats:
            return float(t)
        return min(candidats, key=lambda v: (abs(v - float(t)), v))

    def _snap(self, t: float) -> float:
        """Encaixa `t` a la graella (o el deixa tal qual si el snap és OFF)."""
        if not self._snap_on:
            return float(t)
        if self._snap_div_nom == "marcadors":
            return self._snap_a_llista(t, self._snap_marcadors)
        if self._snap_div_nom == "onsets":
            return self._snap_a_llista(t, self._snap_onsets)
        if self._snap_div_nom == "qm_beats" and self._snap_qm_beats:
            # Snap a la línia de QM més pròxima. És una eina manual: no
            # canvia el model ni agrupa en compassos.
            return min(self._snap_qm_beats,
                       key=lambda b: (abs(float(b) - float(t)), b))
        mapa = getattr(self, "_mapa", None)
        if mapa is not None:
            if self._snap_div_nom:
                d = graella.DIVISIONS.get(self._snap_div_nom)
                if d:
                    if d[0] == "bars":
                        return mapa.snap(float(t), ("bars", int(d[1])))
                    _num, den = mapa.signatura(float(t))
                    frac = float(d[1]) * (float(den) / 4.0)
                    return mapa.snap(float(t), ("beat", frac))
            return snap_time(float(t), self._tempo_fix, self._bpm, self._bpb,
                             self._pps, mapa=mapa)
        step = self._snap_step()
        if step <= 0:
            return float(t)
        return round(float(t) / step) * step

    def _pas_nudge(self) -> float:
        """Pas del nudge = la DIVISIÓ de graella vigent (la mateixa que el snap)."""
        step = self._snap_step()
        return step if step and step > 0 else 0.1

    def _nudge(self, direccio: int, estira: bool, pas: float) -> None:
        """Mou la frontera del clip seleccionat `pas` (nudge amb ←/→).

        - Per defecte: la **vora esquerra** (l'inici del clip). Per als acords és
          l'inici propi; per a les seccions, la frontera amb l'anterior (o sigui,
          el fi de la secció prèvia).
        - `estira=True` (Alt): la **vora dreta** (el fi = inici del següent).
        Una sola operació de desfer (editStarted/editFinished). Respecta les
        regles d'or (només mou una frontera → ordre i contigüitat intactes).
        """
        kind, idx = self._sel
        # Decideix si hi ha acció ABANS de marcar l'undo: si no, NO s'emet
        # editStarted (evitem deixar una marca d'undo penjada).
        if kind == "chord":
            if not (0 <= idx < len(self._acords)):
                return
            if estira and idx + 1 >= len(self._acords):
                return
        elif kind == "section":
            if not (0 <= idx < len(self._seccions)):
                return
            if not estira and idx <= 0:
                return
        elif kind == "tempo":
            tr = self._trams_tempo()
            if not (0 <= idx < len(tr)):
                return
            # El 1r tram comença a la WAV i l'últim hi acaba: només es pot
            # moure la frontera INTERIOR (la de la vora triada).
            if not estira and idx <= 0:
                return
            if estira and idx + 1 >= len(tr):
                return
        else:
            return
        self.editStarted.emit()
        if kind == "chord":
            if estira:
                self._on_chord_end_changed(
                    idx, float(self._acords[idx + 1][0]) + direccio * pas)
            else:
                self._on_chord_time_changed(
                    idx, float(self._acords[idx][0]) + direccio * pas)
        elif kind == "tempo":
            # Les fronteres de tempo/compàs es mouen en COMPASSOS sencers
            # (REGLES_DE_LA_APP.md §13.4), no en la subdivisió genèrica del snap.
            p = tr[idx] if estira else tr[idx - 1]
            bar = tempo_map.durada_compas(p[2], p[3], p[4])
            if bar <= 0:
                bar = pas
            if estira:      # vora dreta = frontera amb el tram següent
                self.tempoChangeMoved.emit(
                    idx, "fi", float(tr[idx][1]) + direccio * bar)
            else:           # vora esquerra = frontera amb l'anterior
                self.tempoChangeMoved.emit(
                    idx, "ini", float(tr[idx][0]) + direccio * bar)
        elif estira:
            self._nudge_vora_seccio(
                idx, float(self._seccions[idx][1]) + direccio * pas)
        else:
            self._nudge_vora_seccio(
                idx - 1, float(self._seccions[idx - 1][1]) + direccio * pas)
        self._emit_edit_finished()

    def _nudge_vora_seccio(self, j: int, nou_fi: float) -> None:
        """Mou el FI de la secció `j` (= inici de la següent) amb la lògica de vora."""
        it = self._section_items[j]
        previ = getattr(it, "_drag_mode", SectionItem.ZONE_NONE)
        it._drag_mode = SectionItem.ZONE_RIGHT
        try:
            self._on_section_changed(j, float(self._seccions[j][0]), nou_fi)
        finally:
            it._drag_mode = previ

    def set_dreceres(self, bindings):
        """Actualitza les dreceres configurables del timeline."""
        self._dreceres = dict(bindings or {})

    def _tecla(self, clau, event, ignora_mods=0):
        meta = dreceres.DEFECTES.get(clau) or {}
        seq = self._dreceres.get(clau, meta.get("defecte", ""))
        return dreceres.coincideix(seq, event, ignora_mods=ignora_mods)

    def keyPressEvent(self, event) -> None:
        mods = event.modifiers()
        # Qt no inclou en `modifiers()` la tecla que s'acaba de prémer: si és
        # Ctrl o Shift, cal afegir-la per detectar la combinació.
        mods_tots = mods
        if event.key() == Qt.Key_Control:
            mods_tots |= Qt.ControlModifier
        elif event.key() == Qt.Key_Shift:
            mods_tots |= Qt.ShiftModifier
        if ((mods_tots & Qt.ControlModifier)
                and (mods_tots & Qt.ShiftModifier)):
            self._activa_eina_temporal()
        if self._tecla("timeline.esc", event):
            # Esc: el resol el VISOR, per ordre — (1) el RANG en curs, (2) el
            # LOOP, (3) la SELECCIÓ. Si no es compleix cap, no fa res.
            self.escapePressed.emit()
            event.accept()
            return
        if self._tecla("global.play", event):
            self.playRequested.emit()
            event.accept()
            return
        if self._beat_edit and 0 <= self._beat_sel < len(self._beat_beats):
            if event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
                self.beatDeleteRequested.emit(int(self._beat_sel))
                event.accept()
                return
            if event.key() == Qt.Key_Insert:
                self.beatAddRequested.emit(float(self._pos_t))
                event.accept()
                return
        direccio = 0
        if not (mods & Qt.ControlModifier):
            if self._tecla("timeline.nudge_esq", event,
                           ignora_mods=Qt.AltModifier):
                direccio = -1
            elif self._tecla("timeline.nudge_dret", event,
                             ignora_mods=Qt.AltModifier):
                direccio = 1
        if direccio and self._sel[0]:
            self._despatxa("nudge", direccio=direccio,
                           estira=bool(mods & Qt.AltModifier),
                           pas=self._pas_nudge())
            event.accept()
            return
        if self._tecla("edita.elimina", event):
            # Esborra la selecció. Els items no reben tecles (no son
            # focusables), per tant ho gestionem aquí, que si tenim el focus.
            if self.selected_keys():
                self._despatxa("elimina")
                event.accept()
                return
        # Dreceres estàndard de DAW: totes passen pel despatx ÚNIC del
        # Visor (que resol els tres carrils i la multi-selecció).
        if self._tecla("edita.copia", event):
            self._despatxa("copia")
            event.accept()
            return
        if self._tecla("edita.retalla", event):
            self._despatxa("retalla")
            event.accept()
            return
        if self._tecla("edita.enganxa", event):
            self._despatxa("enganxa")
            event.accept()
            return
        if self._tecla("edita.duplica", event):
            self._despatxa("duplica")
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:
        if event.key() in (Qt.Key_Control, Qt.Key_Shift):
            mods = event.modifiers()
            # Alguns backends inclouen la tecla que s'acaba de deixar anar;
            # la traiem per saber quines queden realment premudes.
            if event.key() == Qt.Key_Control:
                mods &= ~Qt.ControlModifier
            else:
                mods &= ~Qt.ShiftModifier
            if not ((mods & Qt.ControlModifier) and (mods & Qt.ShiftModifier)):
                self._restaura_eina_temporal()
        super().keyReleaseEvent(event)

    def focusOutEvent(self, event) -> None:
        if self._beat_gest is not None:
            gest = self._beat_gest
            self._beat_gest = None
            self._beat_layer.set_beats(
                gest.get("beats0", []), gest.get("dbs0", []))
            self._beat_layer.set_selected(gest.get("old"))
        self._restaura_eina_temporal()
        super().focusOutEvent(event)

    def leaveEvent(self, event) -> None:
        self._hide_guide()
        super().leaveEvent(event)