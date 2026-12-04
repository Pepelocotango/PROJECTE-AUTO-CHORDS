#!/usr/bin/env python3
# visor.py — Visor navegable (ona + acords + estructura + escolta + edició).
# Tot en català. Dependències aïllades: PyQt5 + numpy<2 (Q9400).
# Ús: .venv/bin/python -m app.visor tema.wav [--acords acords.csv] [--abc estructura_ABC.csv] [--bpm 138] [--bpb 4]
import argparse
import copy
from dataclasses import replace
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from PyQt5.QtCore import QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (
    QAbstractItemView, QApplication, QFileDialog, QHBoxLayout,
    QInputDialog, QLabel, QListWidget, QMainWindow, QMenu, QMessageBox,
    QPushButton, QShortcut, QSlider, QSplitter, QTableWidget,
    QTextEdit, QVBoxLayout, QWidget,
    QHeaderView,
)

import numpy as np

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)
import metronom  # noqa: E402
# UN SOL objecte per mòdul: els imports crus (`import pipeline`) creaven un
# objecte DIFERENT del que veuen main.py i els tests → estat divergent i
# monkey-patching que no funciona (ho va caçar `test_imports_unificats`).
# Forma d'execució suportada: `python -m app.visor` (el directe ja demana
# l'arrel al sys.path per altres imports relatius d'aquest fitxer).
from app.camp_text import CampText
from . import bpm_unit as bpm_unit_mod  # noqa: E402
from . import graella, icones, pipeline, theme  # noqa: F401
from . import acord_audio  # noqa: E402
from . import mapa_tempo  # noqa: E402
from . import tempo_map  # noqa: E402
from .temps_ui import cb_a_secs as _cb_a_secs_ui  # noqa: E402
from .temps_ui import secs_a_cb as _secs_a_cb_ui  # noqa: E402
from .timeline import TimelineView  # noqa: E402
from .grafic_bpm import GraficBpm  # noqa: E402

# Configuració centralitzada per al directori temporal (configurable)
from .config import TEMP_DIR as OPENCODE_DIR
from . import ffmpeg  # noqa: E402
from . import plataforma  # noqa: E402
from . import audio_out  # noqa: E402
from . import audio_edit  # noqa: E402
from .visor_io import llegeix_wav, nom_acord, llegeix_acords, llegeix_abc  # noqa: E402
from .visor_llistes import LlistesMixin  # noqa: E402
from .visor_editor import EditorMixin  # noqa: E402
from .visor_tempo import TempoMixin  # noqa: E402
from .visor_marcadors import MarcadorsMixin  # noqa: E402
from .visor_beats import BeatsMixin  # noqa: E402
from .visor_transport import TransportMixin  # noqa: E402

VISOR_STYLESHEET = theme.visor_stylesheet()


# A partir de quant avisem que el fitxer és MOLT llarg: el visor carrega el PCM
# sencer a memòria (`raw` + la còpia `mono`) → ~3× la mida del fitxer (prova
# real: 1 h ≈ 2 GB de pic; als 8 GB va, però 2 h+ potser no).
LLARG_MIN_S = 45 * 60
MAX_OPERACIONS_DESFER = 10






class Visor(QMainWindow, LlistesMixin, EditorMixin,
            TempoMixin, MarcadorsMixin, BeatsMixin, TransportMixin):
    # Els `except Exception` d'aquesta classe protegeixen accions de l'usuari:
    # sempre registren l'error i/o mostren un diàleg, mai l'amaguen.
    # avisa la barra de fora (icona play/pause) quan canvia l'estat de so
    playStateChanged = pyqtSignal(bool)
    # avisa la barra de fora (botó 🔁) quan canvia l'estat del loop A-B: el loop
    # es pot activar SENSE tocar el botó (arrossegant el regle) → sense això el
    # botó quedava desactivat mentre el play ja feia loop.
    loopStateChanged = pyqtSignal(bool)
    # missatge per a la caixa d'informacio (desfer/refer, etc.)
    infoMissatge = pyqtSignal(str)
    canvis = pyqtSignal()      # el model (acords/seccions) ha canviat per edició
    # Els marcadors actius o les seues metadades han canviat: la guia i
    # qualsevol panell que en depenga s'han de refrescar.
    marcadorsCanviats = pyqtSignal()
    # El mapa de tempo/compàs ha canviat (diàleg, drag, undo…): la finestra
    # principal ha de refrescar els camps BPM/compàs del clip objectiu.
    tempoCanviat = pyqtSignal()
    # El mapa ha quedat amb clips que no donen compassos sencers. La finestra
    # principal mostra una finestra emergent; el visor només emet l'estat.
    mapaInconsistent = pyqtSignal(str)
    # Velocitat de reproducció canviada (0,5–3×): la barra de la finestra
    # principal té el seu propi selector i ha d'anar sincronitzada.
    velocitatCanviada = pyqtSignal(float)
    # Els beats/downbeats QM són anotacions de l'àudio: si s'edita la WAV,
    # la finestra n'ha d'actualitzar la còpia del projecte.
    beatsChanged = pyqtSignal(list, list)
    def __init__(self, wav, acords, abc, bpm, bpb, tempo_fix=True, sortida=None,
                 beat_type=4, bpm_unit="negra",
                 latencia_cursor_ms=0.0, beat_unit="negra"):
        super().__init__()
        self.logger = logging.getLogger("auto_chords")
        self._embedded = False
        # Lock curt per protegir self.proc entre fils (timer + alimentacio + UI)
        self._proc_lock = threading.Lock()
        self.setWindowTitle("Auto Chords — visor")
        self.resize(900, 600)
        self.wav_path = wav
        self._audio_snapshot_current = None
        self._audio_snapshot_files = set()
        self._audio_state_meta = {}
        # Carpeta de sortida (projecte autocontingut) DES DEL PRINCIPI: el
        # constructor pot desar CSV normalitzats (vegeu més avall) i, sense
        # això, anaven a la carpeta derivada del WAV
        # (`<projecte>/audio/AUTOCHORDS_…/`) → còpia estranya dins `audio/`.
        self.sortida = sortida or pipeline.carpeta_sortida(wav)
        self.bpm, self.bpb = bpm, bpb
        self.beat_type = int(beat_type or 4)
        self.set_latencia_cursor_ms(latencia_cursor_ms)
        self.beat_unit = bpm_unit_mod.normalitza(beat_unit)
        self.tempo_fix = bool(tempo_fix)
        self.csv_acords = os.path.abspath(acords) if acords else None
        self.logger.info("Inicialitzant visor per %s | bpm=%s bpb=%s tempo_fix=%s", wav, bpm, bpb, tempo_fix)
        if not self.csv_acords:
            cand = os.path.join(self._carpeta_acords(), "acords.csv")
            if os.path.isfile(cand):
                self.csv_acords = cand
        try:
            self.audio = llegeix_wav(wav)
        except Exception as e:  # noqa: BLE001
            self.logger.exception("No s'ha pogut carregar la WAV %s", wav)
            raise RuntimeError(f"No puc obrir la wav: {e}") from e
        if not acords and self.csv_acords:
            acords = self.csv_acords
        self.acords = llegeix_acords(acords) if acords else []
        self.seccions = llegeix_abc(abc) if abc else []
        # Roadmap §14.1 — «treballar SENSE analitzar»: si el model ve BUIT (cap
        # anàlisi encara), es crea el punt de partida editable: **1 clip
        # d'acords i 1 d'estructura** que cobreixen tota la cançó. L'anàlisi
        # (Chordino/qm) passa a ser OPCIONAL, mai un requisit previ.
        nou_model = False
        if not self.acords and not self.seccions:
            self.acords, self.seccions = pipeline.model_inicial(
                self._durada_wav(), log=self.log)
            nou_model = True
        # Regla #4 a TOTES les pistes: un projecte pot arribar amb una pista
        # buida (p. ex. sense estructura). El visor sempre n'ha de mostrar una
        # que cobrisca 0 → durada, com fa el model inicial.
        _dur = self._durada_wav()
        if not self.acords:
            self.acords = [pipeline.Clip(0.0, _dur, pipeline.FORAT_ACORD)]
            nou_model = True
        if not self.seccions:
            self.seccions = [(0.0, _dur, pipeline.SENSE_SECCIO,
                              pipeline.SENSE_SECCIO)]
            nou_model = True
        # INVARIANT de COBERTURA (regla d'or): els clips cobreixen TOTA la WAV
        # (0 → durada): 1r a 0 (capçalera «N» si cal) i últim a la durada.
        # Els ACORDS ara són **clips** (S4): es normalitzen amb `normalitza_clips`.
        _a0, _s0 = list(self.acords), list(self.seccions)
        self.acords = pipeline.normalitza_clips(
            self.acords, self._durada_wav(), pipeline.FORAT_ACORD,
            arrodoneix=True, deriva_fi=True, log=self.log)
        _, self.seccions = pipeline.normalitza_cobertura(
            [], self.seccions, self._durada_wav(), log=self.log)
        if self.acords != _a0 or self.seccions != _s0:
            # La finestra encara no ha connectat `infoMissatge`: emetem-ho en
            # el següent cicle perquè l'avís sí que arribe a la UI.
            QTimer.singleShot(0, lambda: self.infoMissatge.emit(
                "Model normalitzat en carregar: cobertura i marques "
                "canòniques ajustades."))
        # Mapa de TEMPO i COMPÀS: dels CSVs del projecte o, si no n'hi
        # ha, un **sol tros** amb el BPM·compàs actual (zero canvi visible).
        self._avisos_csv_tempo = []
        self.tempo_trams = pipeline.llegeix_tempo_map(
            self._carpeta_acords(), self.bpm, self.bpb, 4,
            self._durada_wav(), log=self._avisos_csv_tempo.append)
        for avís in self._avisos_csv_tempo:
            self.log(f"tempo CSV: {avís}")
        self.tempo_map = None
        # Durant una sessió de TAP no s'ha d'emetre l'avís modal: el mapa
        # s'ajusta a N enter a cada tap, però bloquejar-lo faria perdre el pols.
        self._tap_en_curs = False
        self._refresca_tempo_map()
        # Marcadors humans: model amb ID (i camps antics derivats per
        # compatibilitat mentre es completa la migració de la UI).
        self.marcadors_id = pipeline.llegeix_registres_marcadors(
            self._carpeta_acords(), self._durada_wav())
        self.marcadors = []
        self.marcador_tipus = {}
        self.marcador_text = {}
        self._sincronitza_marcadors_antics()
        self.qm_beats = []
        self.qm_downbeats = []
        self.qm_onsets = []
        self._beats_manual = False
        self._beats_unit = self.beat_unit
        self._beat_edit = False
        # Avís de factor 1,5×/2/3 silenciat per a este tram en esta sessió.
        # Mode de snap que decidix quina graella valida els clips: amb
        # «qm_beats» mana QM; en qualsevol altre mode mana BPM/compàs.
        self.snap_on = True
        self.snap_mode = ""
        # Candaus de protecció del mapa de tempo (estat de sessió).
        self.bloquejos_tempo = {"bpm": False, "n": False, "compas": False}
        # Els projectes vells poden portar fronteres de tempo fora de compàs.
        # No es rebutgen en carregar, però l'usuari ha de saber que eixe mapa
        # no complirà la regla de beats sencers fins que l'edite.
        try:
            tempo_map.valida_i_normalitza_compassos(
                self.tempo_trams, self._durada_wav())
        except ValueError as e:
            self.log(f"AVÍS: el mapa de tempo/compàs no complix els compassos "
                     f"enters: {e}")
        # Si la normalització ha canviat el model (forats interns, capçalera
        # «N», últim fi acotat…), el CSV DEL DISC s'ha de normalitzar JA: abans
        # hi quedava el defecte fins a la 1a edició o export. I si el model és
        # NOU (sense anàlisi), s'ha de desar igualment.
        if nou_model or self.acords != _a0 or self.seccions != _s0:
            self._desa_csvs_base()
        self.pos = 0.0  # segons

        arrel = QWidget()
        self.setCentralWidget(arrel)
        self.setStyleSheet(VISOR_STYLESHEET)
        capa = QVBoxLayout(arrel)

        # Editor tipus DAW (ona + ruler + 2 carrils: acords + estructura)
        self.timeline = TimelineView(self.audio, self.acords, self.seccions,
                                    self.bpm, self.bpb, self.tempo_fix)
        self._pinta_marcadors()      # els del projecte, si n'hi havia
        self.timeline.positionChanged.connect(self.ves_a)
        self.timeline.clipSelected.connect(self._on_clip_selected)
        self.timeline.playRequested.connect(self.play_stop)
        self.timeline.editStarted.connect(self._on_edit_started)
        self.timeline.editFinished.connect(self._on_edit_finished)
        self.timeline.editCancelled.connect(self._on_edit_cancelled)
        self.timeline.audioEditRequested.connect(
            self._on_audio_edit_requested)
        self.timeline.loopChanged.connect(self._on_loop_changed)
        self.timeline.escapePressed.connect(self._on_escape_pressed)
        self.timeline.chordTimeMoved.connect(self._on_chord_time_moved)
        self.timeline.chordEndMoved.connect(self._on_chord_end_moved)
        self.timeline.chordRenamed.connect(self._on_chord_renamed)
        self.timeline.chordDeleteRequested.connect(self._elimina_acord_index)
        self.timeline.chordEditRequested.connect(self._on_chord_edit_requested)
        self.timeline.sectionMoved.connect(self._on_section_moved)
        self.timeline.sectionRenamed.connect(self._on_section_renamed)
        self.timeline.markerMoved.connect(self._on_marker_moved)
        self.timeline.sectionDeleteRequested.connect(self._elimina_seccio_index)
        self.timeline.multiDeleteRequested.connect(self._elimina_seleccio)
        self.timeline.pasteRequested.connect(self._enganxa_seleccio)
        self.timeline.clipContextMenuRequested.connect(
            self._on_clip_context_menu)
        # Despatx ÚNIC de les ordres d'edició que arriben del teclat del
        # timeline (Del, Ctrl+C/X/V/D, fletxes): el timeline només envia la
        # intenció i el Visor resol el carril i la selecció.
        self.timeline.editCommandRequested.connect(self._on_edit_command)
        # Pista de BPM/compàs (editable)
        self.timeline.tempoEditRequested.connect(self._on_tempo_edit)
        self.timeline.tempoChangeMoved.connect(self._on_tempo_mogut)
        self.timeline.tempoMenuRequested.connect(self._on_tempo_menu)
        self.timeline.beatMoved.connect(self._on_beat_mogut)
        self.timeline.beatDeleteRequested.connect(self.elimina_beat)
        self.timeline.beatAddRequested.connect(self.afegeix_beat)
        self.timeline.beatContextMenuRequested.connect(
            self._on_beat_context_menu)
        self.timeline.loopContextMenuRequested.connect(
            self._on_loop_context_menu)
        self.timeline.loopDoubleClicked.connect(self.selecciona_bloc_del_loop)
        self.timeline.sectionEditRequested.connect(self._on_section_edit_requested)
        # Dreceres de teclat: espai = play/pausa
        self._sc_play = QShortcut(QKeySequence(Qt.Key_Space), self)
        self._sc_play.activated.connect(self.play_stop)
        # NOTA: les dreceres de desfer/refer viuen a la FINESTRA PRINCIPAL
        # (menu Edita). Un QShortcut dins el visor incrustat no s'activa.

        capa.addWidget(self.timeline, stretch=4)

        # Gràfic compacte de canvis de BPM: viu davall del timeline i
        # comparteix el rang visible (zoom/pan) amb ell.
        self.grafic_bpm = GraficBpm()
        self.grafic_bpm.set_view(*self.timeline.rang_visible())
        self.timeline.viewRangeChanged.connect(self.grafic_bpm.set_view)
        self.timeline.positionChanged.connect(self.grafic_bpm.set_position)
        self.grafic_bpm.tempsTriat.connect(self._salta_des_grafic_bpm)
        capa.addWidget(self.grafic_bpm)

        # ---- FRANJA EDITOR: mostra en gran l'element seleccionat i permet
        #      editar-lo directament (Sense finestres emergents) ----
        self.editor = QWidget()
        self.editor.setObjectName("editor")
        _eh = QHBoxLayout(self.editor)
        _eh.setContentsMargins(8, 4, 8, 4)
        _eh.setSpacing(8)
        self.ed_gran = QLabel("Selecciona un acord o una secció")
        self.ed_gran.setObjectName("ed_gran")
        _eh.addWidget(self.ed_gran)
        _eh.addSpacing(12)
        self.ed_nom_lbl = QLabel("Nom:")
        _eh.addWidget(self.ed_nom_lbl)
        self.ed_nom = CampText()
        self.ed_nom.setMaximumWidth(90)
        self.ed_nom.setToolTip("Nom de l'acord o lletra de la secció")
        _eh.addWidget(self.ed_nom)
        self.ed_bpm_fix = QPushButton("🔒 Fix")
        self.ed_bpm_fix.setObjectName("secundari")
        self.ed_bpm_fix.setMaximumWidth(70)
        self.ed_bpm_fix.setToolTip(
            "Aplica el BPM amb recalc fix: conserva les fronteres i "
            "recalcula N.")
        self.ed_bpm_fix.clicked.connect(
            lambda: self._aplica_editor_var_fix("bpm"))
        self.ed_bpm_fix.setVisible(False)
        _eh.addWidget(self.ed_bpm_fix)
        self.ed_bpm_aplica = QPushButton("↔ Mòbil")
        self.ed_bpm_aplica.setObjectName("secundari")
        self.ed_bpm_aplica.setMaximumWidth(72)
        self.ed_bpm_aplica.setToolTip(
            "Aplica el BPM amb recalc mòbil: mou la frontera amb el veí.")
        self.ed_bpm_aplica.clicked.connect(
            lambda: self._aplica_editor_var("bpm"))
        self.ed_bpm_aplica.setVisible(False)
        _eh.addWidget(self.ed_bpm_aplica)
        self.ed_bpm_x2 = QPushButton("×2")
        self.ed_bpm_x2.setObjectName("secundari")
        self.ed_bpm_x2.setMaximumWidth(56)
        self.ed_bpm_x2.setToolTip(
            "Dobla el BPM amb recalc fix: conserva les fronteres i recalcula N.")
        self.ed_bpm_x2.clicked.connect(
            lambda: self._aplica_bpm_factor(2.0))
        self.ed_bpm_x2.setVisible(False)
        _eh.addWidget(self.ed_bpm_x2)
        self.ed_bpm_div2 = QPushButton("÷2")
        self.ed_bpm_div2.setObjectName("secundari")
        self.ed_bpm_div2.setMaximumWidth(56)
        self.ed_bpm_div2.setToolTip(
            "Divideix el BPM entre 2 amb recalc fix: conserva les fronteres "
            "i recalcula N.")
        self.ed_bpm_div2.clicked.connect(
            lambda: self._aplica_bpm_factor(0.5))
        self.ed_bpm_div2.setVisible(False)
        _eh.addWidget(self.ed_bpm_div2)
        self.ed_fam_lbl = QLabel("Família:")
        self.ed_fam = CampText()
        self.ed_fam.setMaximumWidth(50)
        self.ed_fam.setToolTip("Família de la secció (p. ex. N, A, B)")
        _eh.addWidget(self.ed_fam_lbl)
        _eh.addWidget(self.ed_fam)
        self.ed_compas_fix = QPushButton("🔒 Fix")
        self.ed_compas_fix.setObjectName("secundari")
        self.ed_compas_fix.setMaximumWidth(70)
        self.ed_compas_fix.setToolTip(
            "Aplica el Compàs amb recalc fix: conserva les fronteres i "
            "recalcula el BPM.")
        self.ed_compas_fix.clicked.connect(
            lambda: self._aplica_editor_var_fix("compas"))
        self.ed_compas_fix.setVisible(False)
        _eh.addWidget(self.ed_compas_fix)
        self.ed_compas_aplica = QPushButton("↔ Mòbil")
        self.ed_compas_aplica.setObjectName("secundari")
        self.ed_compas_aplica.setMaximumWidth(72)
        self.ed_compas_aplica.setToolTip(
            "Aplica el Compàs amb recalc mòbil: mou la frontera amb el veí.")
        self.ed_compas_aplica.clicked.connect(
            lambda: self._aplica_editor_var("compas"))
        self.ed_compas_aplica.setVisible(False)
        _eh.addWidget(self.ed_compas_aplica)
        self.ed_agr_lbl = QLabel("Agrupació:")
        self.ed_agr = CampText()
        self.ed_agr.setMaximumWidth(64)
        self.ed_agr.setPlaceholderText("Auto")
        self.ed_agr.setToolTip(
            "Grups de temps del compàs (p. ex. 3+3, 2+2+3). Buit = automàtic.")
        _eh.addWidget(self.ed_agr_lbl)
        _eh.addWidget(self.ed_agr)
        self.ed_agr_aplica = QPushButton("✔ Aplica")
        self.ed_agr_aplica.setObjectName("secundari")
        self.ed_agr_aplica.setMaximumWidth(60)
        self.ed_agr_aplica.setToolTip(
            "Aplica només l'Agrupació del clip seleccionat (ignora BPM, "
            "Compàs, N i la resta de camps).")
        self.ed_agr_aplica.clicked.connect(
            lambda: self._aplica_editor_var("agr"))
        self.ed_agr_aplica.setVisible(False)
        _eh.addWidget(self.ed_agr_aplica)
        self.ed_agr_lbl.setVisible(False)
        self.ed_agr.setVisible(False)
        self.ed_n_lbl = QLabel("N:")
        self.ed_n = CampText()
        self.ed_n.setMaximumWidth(54)
        self.ed_n.setToolTip(
            "Nombre de compassos: sempre un enter (tots els clips, primer i "
            "últim inclosos).")
        _eh.addWidget(self.ed_n_lbl)
        _eh.addWidget(self.ed_n)
        self.ed_n_fix = QPushButton("🔒 Fix")
        self.ed_n_fix.setObjectName("secundari")
        self.ed_n_fix.setMaximumWidth(70)
        self.ed_n_fix.setToolTip(
            "Aplica N amb recalc fix: conserva les fronteres; el BPM es "
            "recalcula.")
        self.ed_n_fix.clicked.connect(
            lambda: self._aplica_editor_var_fix("n"))
        self.ed_n_fix.setVisible(False)
        _eh.addWidget(self.ed_n_fix)
        self.ed_n_aplica = QPushButton("↔ Mòbil")
        self.ed_n_aplica.setObjectName("secundari")
        self.ed_n_aplica.setMaximumWidth(72)
        self.ed_n_aplica.setToolTip(
            "Aplica N amb recalc mòbil: mou la frontera amb el veí.")
        self.ed_n_aplica.clicked.connect(
            lambda: self._aplica_editor_var("n"))
        self.ed_n_aplica.setVisible(False)
        _eh.addWidget(self.ed_n_aplica)
        self.ed_n_lbl.setVisible(False)
        self.ed_n.setVisible(False)
        self.ed_rol_lbl = QLabel("")
        self.ed_rol_lbl.setObjectName("desti_accions")
        _eh.addWidget(self.ed_rol_lbl)
        self.ed_rol_lbl.setVisible(False)
        self.ed_ini_lbl = QLabel("Inici (s):")
        _eh.addWidget(self.ed_ini_lbl)
        self.ed_ini = CampText()
        self.ed_ini.setMaximumWidth(70)
        self.ed_ini.setToolTip("Inici en segons")
        _eh.addWidget(self.ed_ini)
        self.ed_cb_lbl = QLabel("≈")
        _eh.addWidget(self.ed_cb_lbl)
        self.ed_cb = CampText()
        self.ed_cb.setMaximumWidth(50)
        self.ed_cb.setToolTip("Inici en compàs.beat (graella original)")
        _eh.addWidget(self.ed_cb)
        self.ed_cb_fi_lbl = QLabel("Fi (c):")
        _eh.addWidget(self.ed_cb_fi_lbl)
        self.ed_cb_fi = CampText()
        self.ed_cb_fi.setMaximumWidth(50)
        self.ed_cb_fi.setToolTip("Fi en compàs.beat (graella original)")
        _eh.addWidget(self.ed_cb_fi)
        self.ed_cb_fi_lbl.setVisible(False)
        self.ed_cb_fi.setVisible(False)
        self.ed_aplica = QPushButton("✔ Aplica")
        self.ed_aplica.setObjectName("principal")
        self.ed_aplica.setToolTip("Recalc mòbil: aplica els canvis (Enter)")
        self.ed_aplica.clicked.connect(self._aplica_editor)
        _eh.addWidget(self.ed_aplica)
        # Acció explícita: conserva fronteres i compàs, i recalcula el BPM
        # perquè el clip tinga compassos sencers. Només en clips de tempo
        # normals; no canvia el comportament automàtic de la resta d'edició.
        self.ed_bpm_compas = QPushButton("⚙ Ajusta")
        self.ed_bpm_compas.setObjectName("secundari")
        self.ed_bpm_compas.setToolTip(
            "Obre el diàleg de BPM, compàs i compassos del clip seleccionat "
            "(el mateix que el doble clic sobre el tram).")
        self.ed_bpm_compas.clicked.connect(self._ajusta_bpm_compas)
        self.ed_bpm_compas.setVisible(False)
        _eh.addWidget(self.ed_bpm_compas)
        _eh.addStretch(1)
        for w in (self.ed_nom, self.ed_fam, self.ed_agr, self.ed_n,
                  self.ed_ini, self.ed_cb, self.ed_cb_fi):
            w.returnPressed.connect(self._aplica_editor)
        capa.addWidget(self.editor)
        self._ed_kind = None
        self._ed_idx = -1
        self._actualitza_editor()

        # llistes + controls
        div = QSplitter(Qt.Horizontal)
        self.llista_ac = QListWidget()
        self.llista_ac.setContextMenuPolicy(Qt.CustomContextMenu)
        self.llista_ac.setToolTip("Clic: salta. Doble-clic: corregeix l'acord.")
        self._omple_llista_ac()
        self.llista_ac.itemClicked.connect(self._salt_acord)
        self.llista_ac.itemDoubleClicked.connect(
            lambda it: self._focus_editor("chord", self.llista_ac.row(it)))
        self.llista_ac.customContextMenuRequested.connect(self._menu_acord)
        div.addWidget(self.llista_ac)
        self.llista_ab = QListWidget()
        self.llista_ab.setContextMenuPolicy(Qt.CustomContextMenu)
        self._actualitza_llista_abc()
        self.llista_ab.itemClicked.connect(self._salt_seccio)
        self.llista_ab.itemDoubleClicked.connect(
            lambda it: self._focus_editor("section", self.llista_ab.row(it)))
        self.llista_ab.customContextMenuRequested.connect(self._menu_seccio)
        div.addWidget(self.llista_ab)
        # Tercera llista: clips de tempo/compàs (una fila per tram). Taula per
        # veure inici/fi/BPM/compàs de colp d'ull; l'edició va a la franja
        # Editor, igual que a les llistes d'acords i seccions.
        self.llista_tempo = QTableWidget(0, 4)
        self.llista_tempo.setHorizontalHeaderLabels(
            ["Inici (s)", "Fi (s)", "BPM", "Compàs"])
        self.llista_tempo.verticalHeader().setVisible(False)
        self.llista_tempo.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.llista_tempo.setSelectionMode(QAbstractItemView.SingleSelection)
        self.llista_tempo.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.llista_tempo.setShowGrid(False)
        self.llista_tempo.setContextMenuPolicy(Qt.CustomContextMenu)
        self.llista_tempo.setToolTip(
            "Clic: salta. Doble-clic: edita a la franja Editor.")
        # Files: les xifres a la seua amplada i el BPM s'emporta el que sobra
        # (així «100.000» no es talla quan el tauler és estret).
        for _c in (0, 1, 3):
            self.llista_tempo.horizontalHeader().setSectionResizeMode(
                _c, QHeaderView.ResizeToContents)
        self.llista_tempo.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.Stretch)
        self._omple_llista_tempo()
        self.llista_tempo.itemClicked.connect(self._salt_tempo)
        self.llista_tempo.itemDoubleClicked.connect(
            lambda it: self._focus_editor("tempo", self.llista_tempo.row(it)))
        self.llista_tempo.customContextMenuRequested.connect(self._menu_tempo)
        div.addWidget(self.llista_tempo)
        # Llista de marcadors: els normals són anotacions independents; els
        # d'anàlisi i els de compàs són actius per a la detecció. Doble-clic
        # edita temps/tipus; el menú contextual permet eliminar o editar.
        self.llista_marcadors = QTableWidget(0, 3)
        self.llista_marcadors.setHorizontalHeaderLabels(
            ["Temps (s)", "Tipus", "Text"])
        self.llista_marcadors.verticalHeader().setVisible(False)
        self.llista_marcadors.setSelectionBehavior(
            QAbstractItemView.SelectRows)
        self.llista_marcadors.setSelectionMode(
            QAbstractItemView.SingleSelection)
        self.llista_marcadors.setEditTriggers(
            QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        self.llista_marcadors.setShowGrid(False)
        self.llista_marcadors.setContextMenuPolicy(Qt.CustomContextMenu)
        self.llista_marcadors.setToolTip(
            "Marcadors independents: doble-clic edita el temps, el tipus o el "
            "text; botó dret elimina.")
        self.llista_marcadors.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeToContents)
        self.llista_marcadors.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeToContents)
        self.llista_marcadors.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.Stretch)
        self._omple_llista_marcadors()
        self.llista_marcadors.itemClicked.connect(self._salt_marcador)
        self.llista_marcadors.itemChanged.connect(
            self._canvia_marcador_llista)
        self.llista_marcadors.customContextMenuRequested.connect(
            self._menu_marcador_llista)
        self._sc_del_marcador = QShortcut(
            QKeySequence(Qt.Key_Delete), self.llista_marcadors)
        self._sc_del_marcador.setContext(Qt.WidgetWithChildrenShortcut)
        self._sc_del_marcador.activated.connect(
            self._elimina_marcador_llista)
        div.addWidget(self.llista_marcadors)
        # Les quatre llistes comparteixen una sola fila.
        div.setStretchFactor(0, 3)
        div.setStretchFactor(1, 3)
        div.setStretchFactor(2, 4)
        div.setStretchFactor(3, 3)
        # Les llistes viuen en un contenidor propi perque la finestra les
        # pugui posar en un tauler lateral («Inspector»). Si el visor va sol,
        # queden al mateix lloc de sempre.
        self.inspector = QWidget()
        _lay_insp = QVBoxLayout(self.inspector)
        _lay_insp.setContentsMargins(0, 0, 0, 0)
        _lay_insp.addWidget(div, stretch=3)
        capa.addWidget(self.inspector, stretch=2)

        fila = QHBoxLayout()
        self.b_play = QPushButton()
        self.b_play.setIcon(icones.ico("play"))
        self.b_play.setToolTip("Reprodueix / atura (Espai)")
        self.b_play.clicked.connect(self.play_stop)
        self.b_stop = QPushButton()
        self.b_stop.setIcon(icones.ico("square"))
        self.b_stop.setToolTip("Atura i torna a l'inici")
        self.b_stop.clicked.connect(self.stop_inici)
        self.b_menys = QPushButton("−10s")
        self.b_menys.setToolTip("Salta 10 s enrere")
        self.b_menys.clicked.connect(lambda: self.ves_a(self.pos - 10))
        self.b_mes = QPushButton("+10s")
        self.b_mes.setToolTip("Salta 10 s endavant")
        self.b_mes.clicked.connect(lambda: self.ves_a(self.pos + 10))
        self.b_A = QPushButton()
        self.b_A.setIcon(icones.ico("arrow-left-to-line"))
        self.b_A.setToolTip("Marca inici de loop")
        self.b_A.clicked.connect(self.marca_A)
        self.b_B = QPushButton()
        self.b_B.setIcon(icones.ico("arrow-right-to-line"))
        self.b_B.setToolTip("Marca fi de loop")
        self.b_B.clicked.connect(self.marca_B)
        self.b_loop = QPushButton()
        self.b_loop.setIcon(icones.ico("repeat-2"))
        self.b_loop.setCheckable(True)
        self.b_loop.setToolTip("Activa loop A-B")
        self.b_loop.clicked.connect(self.commuta_loop)
        self.b_zm = QPushButton()
        self.b_zm.setIcon(icones.ico("zoom-out"))
        self.b_zm.setToolTip("Allunya (zoom out)")
        self.b_zm.clicked.connect(lambda: self.zoom(2.0))
        self.b_zp = QPushButton()
        self.b_zp.setIcon(icones.ico("zoom-in"))
        self.b_zp.setToolTip("Apropa (zoom in)")
        self.b_zp.clicked.connect(lambda: self.zoom(0.5))
        self.b_zt = QPushButton()
        self.b_zt.setIcon(icones.ico("maximize"))
        self.b_zt.setToolTip("Zoom: veure tot el tema")
        self.b_zt.clicked.connect(self.zoom_tot)
        self.b_zs = QPushButton()
        self.b_zs.setIcon(icones.ico("focus"))
        self.b_zs.setToolTip("Zoom a la SELECCIÓ (ajusta la vista als clips seleccionats)")
        self.b_zs.clicked.connect(self.zoom_seleccio)
        for b in (self.b_play, self.b_stop, self.b_menys, self.b_mes,
                  self.b_A, self.b_B, self.b_loop,
                  self.b_zm, self.b_zp, self.b_zt, self.b_zs):
            fila.addWidget(b)
        # Encaixem la fila en un contenidor per poder-la AMAGAR quan el visor
        # va incrustat (aleshores el transport viu a la barra de la finestra).
        self.cont_transport = QWidget()
        self.cont_transport.setLayout(fila)
        capa.addWidget(self.cont_transport)

        fila2 = QHBoxLayout()
        self.lliscador = QSlider(Qt.Horizontal)
        self.lliscador.setToolTip("Posicio de reproduccio (arrossega per saltar)")
        self.lliscador.setRange(0, int(self.audio["durada"] * 100))
        self.lliscador.sliderMoved.connect(self._salt_lliscador)
        fila2.addWidget(self.lliscador, stretch=1)
        self.temps = QLabel("00:00 / 00:00")
        fila2.addWidget(self.temps)
        self.b_mut = QPushButton()
        self.b_mut.setIcon(icones.ico("volume-x"))
        self.b_mut.setObjectName("mute")
        self.b_mut.setToolTip("Silencia / activa el so")
        self.b_mut.setCheckable(True)
        self.b_mut.clicked.connect(self.commuta_mut)
        fila2.addWidget(self.b_mut)
        self.volum = QSlider(Qt.Horizontal)
        self.volum.setRange(0, 150)
        self.volum.setValue(100)
        self.volum.setMaximumWidth(110)
        self.volum.setToolTip("Volum (programari)")
        self.volum.valueChanged.connect(self._canvia_volum)
        fila2.addWidget(self.volum)
        # Velocitat de reproducció (0,5–3×, to mantingut amb `ffmpeg atempo`).
        fila2.addWidget(self._crea_selector_velocitat())
        self.etiqueta = QLabel(f"{self.audio['durada']:.1f} s · "
                               f"{len(self.acords)} acords · "
                               f"{len(self.seccions)} seccions")
        fila2.addWidget(self.etiqueta)
        capa.addLayout(fila2)
        self._actualitza_temps()

        # estat de transports
        self.vol = 1.0
        self.mut = False
        # Velocitat de reproducció (1,0× = normal). El buffer estirat es
        # renderitza UNA vegada per factor i es queda a `_vel_cache`; els
        # temporals de `ffmpeg` es netegen en tancar (paperera).
        self.velocitat = 1.0
        self._vel_cache = {}
        self._vel_temporals = []
        # metrònom: clic mesclat al buffer (no afectat pel mute/volum cançó)
        self.metro_on = False
        self.metro_vol = 0.6
        # Patró del clic: auto (temps + accents de compàs/grup), compas,
        # temps o grup. El fil d'àudio el llig a cada tros.
        self.metro_mode = "auto"
        # Metrònom FORÇAT (None = normal): `(bpm, bpb, offset, den, mode)`
        # fa sonar el clic sobre una graella pròpia, alineada a `offset`,
        # sense passar pel mapa de tempo. És el que permet escoltar un tram
        # del guiat **encara no aplicat** (i moure'n el BPM en viu).
        self.metro_forcat = None
        self._escolta_estat = None
        self.loop_a = None
        self.loop_b = None
        self.loop_on = False

        # registre visible (i a consola amb flush: el que cal per depurar)
        self.registre = QTextEdit()
        self.registre.setReadOnly(True)
        self.registre.setMaximumHeight(110)
        self.registre.setStyleSheet("font-family: monospace; font-size: 11px;")
        capa.addWidget(self.registre)
        # AVÍS (no bloquejant, al panell) si el fitxer és MOLT llarg: el PCM
        # sencer viu a memòria (`raw` + `mono`) ≈ 3× la mida del fitxer
        # (prova real: 1 h ≈ 2 GB de pic).
        _dur = float(self.audio.get("durada", 0.0) or 0.0)
        if _dur > LLARG_MIN_S:
            self.log(f"⚠️ fitxer MOLT LLARG ({_dur/60:.0f} min): l'app carrega "
                     f"tot el PCM a memòria (~{_dur * 44100 * 2 * 2 * 3 / 1e9:.1f} "
                     "GB) i pot anar lenta")

        # escolta amb reproductor extern (QtMultimedia petava: Violació de
        # segment — les rodes PyQt5 no porten el plugin d'àudio del sistema).
        # paplay = PipeWire/Pulse natiu; aplay = ALSA. Sense cap dels dos no es
        # pot escoltar: l'app ho avisa i la resta funciona igual.
        self.proc = None
        self._sess = 0  # generació d'alimentació: invalida fils vells
        self.t0_mono = 0.0
        self.t0_pos = 0.0
        self.rellotge = QTimer()
        # 16 ms (~60 fps): cursor, llistes, ressaltat, temps i lliscador.
        # `_tiquet` no repobla el model: només llig l'estat viu i pinta.
        self.rellotge.setInterval(16)
        self.rellotge.timeout.connect(self._tiquet)
        self.sona = False
        self.player, self.player_args = self._tria_player()
        a = self.audio
        self.log(f"wav: {os.path.basename(wav)} | {a['durada']:.1f}s "
                 f"{a['sr']}Hz {a['canals']}ch | pics max={a['pics'].max():.2f} "
                 f"mitjà={a['pics'].mean():.3f}")
        self.log(f"ona: {len(a['pics'])} punts dibuixats | acords={len(self.acords)} "
                 f"seccions={len(self.seccions)}")
        self.log(f"player: {self.player or 'cap'} {' '.join(self.player_args)}")
        self._undo_init()   # estat inicial = base per a la primera operacio

    def _carpeta_acords(self):
        # El PROJECTE mana: si sabem la carpeta de sortida (projecte
        # autocontingut), és allà on van els CSV/export. Si no, es deriva del
        # WAV (comportament de llegat / visor standalone).
        return getattr(self, "sortida", "") or pipeline.carpeta_sortida(self.wav_path)

    def set_bloquejos_tempo(self, bpm=False, n=False, compas=False):
        """Activa/desactiva els candaus globals del mapa (màxim dos)."""
        estat = {"bpm": bool(bpm), "n": bool(n), "compas": bool(compas)}
        if sum(estat.values()) > 2:
            raise ValueError("Com a màxim hi pot haver dos candaus actius")
        self.bloquejos_tempo = estat

    def _bloquejos_tempo_errors(self, nous, antics=None, bloquejos=None,
                                idx=None, detall=False):
        """Camps bloquejats que canviarien en aplicar `nous` (llista buida = OK).

        `antics` permet excloure clips eliminats. `bloquejos`/`idx` són per als
        candaus del diàleg; sense `idx` es comprova tot el mapa. Amb `detall`
        cada error indica també el clip afectat.
        """
        from app import mapa_tempo
        actius = (getattr(self, "bloquejos_tempo", {}) or {}
                  if bloquejos is None else dict(bloquejos))
        if not any(actius.values()):
            return []
        origen = self.tempo_trams if antics is None else antics
        vell = [mapa_tempo.des_de_tupla(t) for t in (origen or ())]
        nou = [mapa_tempo.des_de_tupla(t) for t in (nous or ())]
        if not vell:
            return []
        tol = 1e-6
        tol_bpm = 1e-3

        def _n(tr):
            return float(tempo_map.compassos_del_clip(tr))

        def _etiqueta(camp, i):
            return f"{camp} (clip {int(i) + 1})" if detall else camp

        def _afegeix(errors, camp, i):
            text = _etiqueta(camp, i)
            if text not in errors:
                errors.append(text)

        if idx is not None:
            i = int(idx)
            if i < 0 or i >= len(vell) or i >= len(nou):
                return []
            v, x = vell[i], nou[i]
            errors = []
            if (actius.get("bpm")
                    and abs(float(x.bpm) - float(v.bpm)) > tol_bpm):
                _afegeix(errors, "BPM", i)
            if (actius.get("compas")
                    and (int(x.num), int(x.den)) !=
                    (int(v.num), int(v.den))):
                _afegeix(errors, "compàs", i)
            if actius.get("n") and abs(_n(x) - _n(v)) > tol:
                _afegeix(errors, "N", i)
            return errors

        errors = []
        for i, v in enumerate(vell):
            solapats = [x for x in nou
                        if float(x.fi) > float(v.ini) + tol
                        and float(x.ini) < float(v.fi) - tol]
            if not solapats:
                if actius.get("n"):
                    _afegeix(errors, "N", i)
                continue
            if actius.get("bpm") and any(
                    abs(float(x.bpm) - float(v.bpm)) > tol_bpm
                    for x in solapats):
                _afegeix(errors, "BPM", i)
            if actius.get("compas") and any(
                    (int(x.num), int(x.den)) != (int(v.num), int(v.den))
                    for x in solapats):
                _afegeix(errors, "compàs", i)
            if actius.get("n") and any(
                    abs(_n(x) - _n(v)) > tol for x in solapats):
                _afegeix(errors, "N", i)
        return errors

    def set_snap(self, on=None, divisio=None):
        """Snap de la graella: interruptor (`on`) i divisió (`divisio`, nom)."""
        if on is not None:
            self.snap_on = bool(on)
        if divisio is not None:
            self.snap_mode = str(divisio)
        if hasattr(self, "timeline"):
            self.timeline.set_snap(on=on, divisio=divisio)

    def _beats_per_validacio(self):
        """Beats QM per als **Talls QM** (None = graella del mapa).

        Només s'activa amb Snap = Beats QM, snap encès i beats detectats.
        L'Editor, els drags, els recalcs, les eliminacions i els diàlegs no
        l'han de consultar.
        """
        if (getattr(self, "snap_on", True)
                and getattr(self, "snap_mode", "") == "qm_beats"):
            return list(getattr(self, "qm_beats", None) or ()) or None
        return None

    def set_snap_beats(self, beats=None, downbeats=None, manual=None,
                       beat_unit=None):
        """Beats de QM per al snap manual i per al contracte de clips.

        `manual=True` marca la graella com editada per l'usuari; una detecció
        posterior la substituirà només si el cridador ho demana explícitament.
        `beat_unit` és la unitat amb què es va detectar la graella; sense ella
        els Temps 1 no es poden comptar bé en compassos com 6/8.
        """
        if beats is None:
            beats = list(getattr(self, "qm_beats", None) or ())
        self.qm_beats = [float(b) for b in (beats or ())]
        if downbeats is not None:
            self.qm_downbeats = [float(b) for b in (downbeats or ())]
        elif not self.qm_beats:
            # No deixar downbeats vells si la graella s'ha buidat.
            self.qm_downbeats = []
        if beat_unit:
            self._beats_unit = bpm_unit_mod.normalitza(beat_unit)
        if manual is not None:
            self._beats_manual = bool(manual)
        elif not self.qm_beats:
            self._beats_manual = False
        if hasattr(self, "timeline"):
            self.timeline.set_beats(self.qm_beats, self.qm_downbeats)
            self.timeline.set_snap_beats(self.qm_beats)

    def set_onsets(self, onsets=None):
        """Onsets detectats: capa independent dels beats."""
        self.qm_onsets = [float(b) for b in (onsets or ())]
        if hasattr(self, "timeline"):
            self.timeline.set_onsets(self.qm_onsets)

    def _fmt_compas(self, s):
        if not self.tempo_fix:
            return f"{s:07.3f}s"
        # El MAPA mana: amb diversos trams de tempo/compàs, cada instant pot
        # tindre una durada de compàs distinta. La via constant de davall
        # queda només com a fallback si encara no hi ha mapa.
        mapa = getattr(self, "tempo_map", None)
        if mapa is not None:
            c, b, sub = mapa.pos(float(s))
            return f"{c}.{b}" if sub == 1 else f"{c}.{b}.{sub}"
        # Fallback constant (offset inclòs i compassos negatius/count-in).
        return _secs_a_cb_ui(s, self.bpm, self.bpb,
                             getattr(self, "beat_type", 4))




    def _parse_pos_label(self, text):
        if "s" in text:
            m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*s", text)
            if m:
                return float(m.group(1))
        m = re.search(r"(-?\d+)\.(\d+)(?:\.(\d+))?", text)
        if m:
            compas = int(m.group(1))
            beat = int(m.group(2))
            sub = int(m.group(3)) if m.group(3) else 1
            sub = max(1, min(8, sub))
            mapa = getattr(self, "tempo_map", None)
            if mapa is not None:
                t = mapa.t_de_pos(compas, beat)
                if sub > 1:
                    _bar_s, beat_s, _sub_s = mapa.durations(t)
                    t += (sub - 1) / 8.0 * beat_s
                return max(0.0, float(t))
            return (((compas - 1) * self.bpb + (beat - 1)
                     + (sub - 1) / 8.0) * (60.0 / self.bpm))
        return float(text.split()[0])


    def _valida_canvis_acords(self, items):
        """Delega la validació i derivació de `fi` d'acords a `pipeline`."""
        return pipeline.valida_canvis_acords(items, self._durada_wav())

    def _normalitza_acords(self, items=None):
        items = self.acords if items is None else items
        ordenats = self._valida_canvis_acords(items)
        if isinstance(items, list):
            self.acords = ordenats
        return ordenats

    def _afegeix_acord(self, t, nom):
        if nom is None:
            nom = "N"
        # Sanejat canònic (el mateix que l'export i el rename): separadors i
        # reservats de Windows passen a "-"; els noms habituals no canvien.
        nom = pipeline.saneja_nom_acord(nom)
        if not nom:
            return False
        item = pipeline.Clip(float(t), float(t), (nom, f"{float(t):.9f}"))
        nova = self._normalitza_acords(self.acords + [item])
        self.acords = nova
        # Regla #4 per a TOT el carril: si el clip nou deixa un forat al
        # davant o al darrere, s'hi posa la «N» canònica. Així l'alta deixa
        # el model vàlid a l'instant (no només quan es desa).
        self._normalitza_cobertura()
        if hasattr(self, "llista_ac"):
            self._omple_llista_ac()
        # ⚠️ TOTA mutació del model refresca la VISTA (regla «el visor reflectix
        # el model»). Ho fa la pròpia primitiva perquè cap camí —present o
        # FUTUR— no puga oblidar-se'n i deixar un clip sense pintar (bug real
        # 19-10-2026, caçat amb el fuzzer de `test_vista_segueix_model`).
        self._sincronitza_vista()
        return True

    def _elimina_acord(self, idx):
        if idx is None:
            idx = getattr(self, "llista_ac", None).currentRow() if hasattr(self, "llista_ac") else -1
        if idx < 0 or idx >= len(self.acords):
            return False
        # Nucli únic `pipeline.elimina_acords` (§6.4): l'anterior s'estira; sense
        # anterior, hi va la «N»; si queda buit, la «N» canònica a 0.
        self.acords = pipeline.elimina_clips(
            self.acords, idx, self._durada_wav(), pipeline.FORAT_ACORD)
        if hasattr(self, "llista_ac"):
            self._omple_llista_ac()
        return True

    def _menu_acord(self, pos):
        """Botó dret a la LLISTA d'acords (mateixa definició que el timeline)."""
        self._menu_de_llista("chord", getattr(self, "llista_ac", None), pos)

    def _durada_wav(self):
        """Durada de la WAV en segons (0.0 si no se sap).

        Va per `self.__dict__` A POSTA: hi ha tests que construeixen el Visor
        amb `__new__` sense `__init__`, i PyQt peta (`super-class __init__()…
        was never called`) en consultar-hi atributs que no existeixen.
        """
        return float((self.__dict__.get("audio") or {}).get("durada", 0.0) or 0.0)

    def _normalitza_cobertura(self):
        """Aplica l'INVARIANT de COBERTURA (regla d'or #4) al model VIU.

        Els clips (acords I estructura) han de cobrir **tota** la WAV
        (0 → durada): si el 1r element no arrenca a 0 s'hi afegeix una «N» a 0,
        i l'últim s'acota a la durada. Els acords ara són **clips** (S4), així
        que es normalitzen amb `normalitza_clips` (fi re-derivat de la cadena).

        Retorna `True` si el model ha canviat (perquè qui cridi refresqui).
        """
        a0 = list(self.acords)
        s0 = list(self.seccions)
        d = self._durada_wav()
        self.acords = pipeline.normalitza_clips(
            pipeline.clips_d_acords(self.acords, d), d, pipeline.FORAT_ACORD,
            arrodoneix=True, deriva_fi=True, log=self.log)
        _, self.seccions = pipeline.normalitza_cobertura(
            [], self.seccions, d, log=self.log)
        canviat = self.acords != a0 or self.seccions != s0
        if canviat:
            self.infoMissatge.emit(
                "Model normalitzat: cobertura i marques canòniques ajustades.")
        return canviat

    def _index_valid(self, kind, idx):
        """L'índex `idx` encara existeix al carril `kind`? (per re-seleccionar)."""
        if kind == "chord":
            return 0 <= idx < len(self.acords)
        if kind == "section":
            return 0 <= idx < len(self.seccions)
        if kind == "tempo":
            return 0 <= idx < len(self.tempo_trams or [])
        return False

    def clips_seleccionats(self):
        """Conjunt `{(kind, idx)}` vàlid de la selecció del timeline (3 carrils)."""
        if getattr(self, "timeline", None) is None:
            return set()
        keys = self.timeline.selected_keys()
        return {(k, int(i)) for (k, i) in keys if self._index_valid(k, int(i))}

    def seleccio_activa(self):
        """`(kind, idx)` de l'element ACTIU, incloent-hi els trams de tempo.

        És l'equivalent únic de l'antic `main._clip_seleccionat()` (que només
        mirava acords i seccions). Si l'element actiu del timeline encara és
        vàlid, mana eixe; si no, es tria el primer vàlid de la selecció.
        """
        if getattr(self, "timeline", None) is None:
            return None, -1
        keys = self.clips_seleccionats()
        if not keys:
            return None, -1
        k, i = getattr(self.timeline, "_sel", ("", -1))
        if (k, i) in keys:
            return k, i
        return next(iter(sorted(keys)))

    def _restaura_seleccio(self, claus, activa):
        """Re-selecciona els clips que segueixen existint després d'un restore.

        `timeline.set_data()` buida la selecció perquè els índexs poden
        canviar. En desfer/refer volem conservar el clip de tempo (i la resta)
        si encara és vàlid; si l'índex ha desaparegut, no seleccionem res.
        """
        tim = getattr(self, "timeline", None)
        if tim is None:
            return
        valides = {(k, int(i)) for (k, i) in (claus or ())
                   if self._index_valid(k, int(i))}
        if valides:
            if len(valides) > 1:
                tim.select_multi(valides)
            else:
                k, i = next(iter(valides))
                tim.select_clip(k, int(i))
            return
        k, i = activa if activa else (None, -1)
        if k and self._index_valid(k, int(i)):
            tim.select_clip(k, int(i))


    def _sincronitza_vista(self, preserva=False, difereix=False):
        """Punt ÚNIC de sincronització **MODEL → VISTA**.

        Regla del preàmbul de les regles d'or: «el que es veu a la pantalla
        reflecteix el model vàlid». Després de qualsevol mutació, els items del
        timeline i les llistes han de quadrar amb `self.acords`/`self.seccions`.

        Per què existeix: abans això estava repartit per desenes de camins i qui
        s'oblidava de refrescar deixava la vista **mentint** (p. ex. un acord
        acabat d'afegir sense pintar, o un clip arrossegat que es quedava a la
        posició de PREVISUALITZACIÓ mentre el model n'havia adoptat una altra).
        Bug real trobat el 19-10-2026 amb el fuzzer de `test_vista_segueix_model`.

        `preserva` → re-aplica la selecció prèvia (només els índexs que encara
        són vàlids, perquè `set_data` sempre buida la selecció).
        `difereix` → ho programa al cicle següent de l'esdeveniment. És
        OBLIGATORI quan s'edita des de DINS l'esdeveniment d'un item (el release
        d'un arrossegament): esborrar i reconstruir eixe mateix item allà no és
        segur (mateix motiu pel qual `timeline._tanca_bloc` difereix).
        """
        # Hi ha camins (i tests) que fan servir el Visor sense timeline.
        if getattr(self, "timeline", None) is None:
            return
        seleccio = sorted(self.timeline.selected_keys()) if preserva else []

        def _fer():
            try:
                self.timeline.set_data(self.acords, self.seccions)
            except RuntimeError:
                return          # l'escena ja s'ha destruït (visor tancat)
            if seleccio:
                viu = {(k, i) for (k, i) in seleccio if self._index_valid(k, i)}
                if viu:
                    self.timeline.select_multi(viu)
            if hasattr(self, "llista_ac"):
                self._omple_llista_ac()
            if hasattr(self, "llista_ab"):
                self._actualitza_llista_abc()

        if difereix:
            QTimer.singleShot(0, _fer)
        else:
            _fer()

    def _desa_i_regenera(self):
        """Desa NOMÉS els CSV (l'edició és sobre text).

        Les wavs són l'ÚLTIM pas: es generen explícitament amb `exporta()`
        quan tot està revisat i editat. Mai a cada edició.

        ⚠️ Abans de desar aplica l'**INVARIANT de COBERTURA** (regla d'or #4):
        així el CSV del disc mai no queda amb forats ni sense la «N» de
        capçalera, passi el que passi amb l'edició en viu. Si el model ha
        canviat, refresca el timeline i les llistes perquè el visor hi quadri.
        """
        if self._normalitza_cobertura():
            self.timeline.set_data(self.acords, self.seccions)
            self._omple_llista_ac()
            self._actualitza_llista_abc()
        self._desa_csvs_base()
        self.canvis.emit()   # edició del model → el projecte queda «brut»
        return 0


    def _desa_csvs_base(self):
        """Desa els CSV d'acords i d'estructura (SENSE tocar la UI).

        Es pot cridar ABANS que existeixi el timeline (normalització en
        carregar) i és el que fa servir `_desa_i_regenera`.
        """
        sortida = self._carpeta_acords()
        os.makedirs(sortida, exist_ok=True)
        self.csv_acords = os.path.join(sortida, "acords.csv")
        pipeline.desa_acords_csv(self.csv_acords, self.acords,
                                 self._durada_wav())
        # L'estructura també (així el CSV de seccions del disc queda normalitzat).
        try:
            pipeline.desa_abc_csv(os.path.join(sortida, "estructura_ABC.csv"),
                                  self.seccions, self.bpm, self.log,
                                  lliure=not self.tempo_fix, bpb=self.bpb,
                                  mapa=getattr(self, "tempo_map", None))
        except Exception as e:  # noqa: BLE001
            self.log(f"desat ABC ERROR: {e}")
        # Mapa de tempo/compàs: un sol tros → el valor és el del transport
        # (zero canvi visible); amb més trossos, es respecta. La sincronització
        # la fa el PUNT ÚNIC (`_refresca_tempo_map`), que rederiva **model i
        # mapa alhora**: abans es muntava el tram ací a mà i el mapa derivat es
        # quedava enrere (regla #5: la UI no fabrica model).
        if len(self.tempo_trams or []) <= 1:
            self._refresca_tempo_map()
        try:
            pipeline.desa_tempo_map(sortida, self.tempo_trams)
        except Exception as e:  # noqa: BLE001
            self.log(f"desat tempo/compàs ERROR: {e}")
        self.log(f"desat CSV {self.csv_acords}")

    # ---------- Undo/Redo: el MODEL d'edició + la GRAELLA i el LOOP ----------
    # Mai toca les wavs generades (aquestes són l'últim pas, via exporta()).
    def _estat_edicio(self):
        """(acords, seccions) — el MODEL (font de veritat del backend)."""
        return (copy.deepcopy(list(self.acords)),
                copy.deepcopy(list(self.seccions)))

    def _estat_temps(self):
        """Estat de la GRAELLA (BPM/compàs) i del LOOP A-B.

        A1: desfer/refer també ha de tornar enrere aquests canvis (abans només
        el model, i canviar el BPM era irreversible).
        """
        return {
            "bpm": float(getattr(self, "bpm", 120.0)),
            "bpb": int(getattr(self, "bpb", 4)),
            "beat_type": int(getattr(self, "beat_type", 4)),
            "tempo_fix": bool(getattr(self, "tempo_fix", True)),
            "loop_a": getattr(self, "loop_a", None),
            "loop_b": getattr(self, "loop_b", None),
            "loop_on": bool(getattr(self, "loop_on", False)),
            # El MAPA de tempo/compas tambe es desfeu (abans no: editar
            # els trams era irreversible i el Ctrl+Z no els tornava).
            "tempo_trams": copy.deepcopy(list(self.tempo_trams or [])),
            # Els marcadors humans també es desfan (es creen amb `+` en viu).
            "marcadors": list(getattr(self, "marcadors", []) or []),
            "marcadors_id": copy.deepcopy(self._registres_marcadors()),
            "marcador_tipus": dict(getattr(self, "marcador_tipus", {}) or {}),
            "marcador_text": dict(getattr(self, "marcador_text", {}) or {}),
            "qm_beats": list(getattr(self, "qm_beats", []) or []),
            "qm_downbeats": list(getattr(self, "qm_downbeats", []) or []),
            "qm_onsets": list(getattr(self, "qm_onsets", []) or []),
            "beats_manual": bool(getattr(self, "_beats_manual", False)),
            "beats_unit": getattr(self, "_beats_unit", self.beat_unit),
        }

    def _estat_complet(self):
        """Estat apilable pel desfer/refer: `(acords, seccions, temps)`."""
        return self._estat_edicio() + (self._estat_temps(),)

    def _aplica_temps(self, temps):
        """Restaura la graella/loop desats (i refresca la UI si ja existeix)."""
        for k in ("bpm", "bpb", "beat_type", "tempo_fix"):
            if temps.get(k) is not None:
                setattr(self, k, temps[k])
        if "marcadors_id" in temps:
            self.marcadors_id = copy.deepcopy(
                list(temps.get("marcadors_id") or []))
            self._sincronitza_marcadors_antics()
            self._pinta_marcadors()
        elif "marcadors" in temps and temps.get("marcadors") is not None:
            self.marcadors_id = []
            self.marcadors = list(temps["marcadors"])
            self.marcador_tipus = dict(temps.get("marcador_tipus") or {})
            self.marcador_text = dict(temps.get("marcador_text") or {})
            self._pinta_marcadors()
        if "qm_beats" in temps:
            self.qm_beats = list(temps.get("qm_beats") or [])
            self.qm_downbeats = list(temps.get("qm_downbeats") or [])
            self.qm_onsets = list(temps.get("qm_onsets") or [])
            self._beats_manual = bool(temps.get("beats_manual", False))
            self._beats_unit = temps.get("beats_unit", self.beat_unit)
            if hasattr(self, "timeline"):
                self.timeline.set_beats(self.qm_beats, self.qm_downbeats)
                self.timeline.set_onsets(self.qm_onsets)
                self.timeline.set_snap_beats(self.qm_beats)
            self.beatsChanged.emit(self.qm_beats, self.qm_downbeats)
        tt = temps.get("tempo_trams")
        if tt is not None:
            self.tempo_trams = copy.deepcopy(list(tt))
            try:
                self._refresca_tempo_map()
                if self.tempo_trams:
                    pipeline.desa_tempo_map(self._carpeta_acords(),
                                            self.tempo_trams)
            except Exception as e:  # noqa: BLE001
                self.log(f"tempo/compas: no s'ha pogut restaurar el mapa: {e}")
        self.loop_a, self.loop_b = temps.get("loop_a"), temps.get("loop_b")
        self.loop_on = bool(temps.get("loop_on", False))
        if hasattr(self, "timeline"):
            try:
                self._actualitza_temps()
            except Exception as e:  # noqa: BLE001
                self.log(f"desfer: no s'ha pogut refrescar la graella: {e}")
            try:
                self.timeline.set_loop(self.loop_a, self.loop_b)
            except Exception as e:  # noqa: BLE001
                self.log(f"desfer: no s'ha pogut refrescar el loop: {e}")
        # El botó 🔁 de la finestra ha de reflectir-ho.
        self.loopStateChanged.emit(self.loop_on)
        if hasattr(self, "_pinta_loop"):
            self._pinta_loop()

    def _undo_init(self):
        if not hasattr(self, "_undo_stack"):
            self._undo_stack = []
            self._redo_stack = []
            self._undo_base = self._estat_complet()
            self._undo_pending = None
            self._undo_pending_audio_meta = None

    def _undo_touch_base(self):
        """La base = el darrer estat CONSOLIDAT (fora d'una operacio).

        S'actualitza cada cop que se sincronitza el model sense operacio
        pendent, aixi mai queda obsoleta (analisi, carrega, edicions fetes
        per camins que no passen per _undo_marca)."""
        if getattr(self, "_undo_pending", None) is None:
            self._undo_base = self._estat_complet()

    def _undo_marca(self):
        """Inici d'una operació d'edició: captura l'estat 'abans'."""
        self._undo_init()
        if self._undo_pending is None:
            self._undo_pending = self._undo_base
            self._undo_pending_audio_meta = (
                self._audio_snapshot_current, None, False)

    def _undo_commit(self):
        """Tanca l'operació d'edició i l'apila si hi ha hagut canvi."""
        self._undo_init()
        ara = self._estat_complet()
        canvi = self._undo_pending is not None and ara != self._undo_pending
        if canvi:
            self._undo_stack.append(self._undo_pending)
            self._audio_state_meta[id(self._undo_pending)] = (
                self._undo_pending_audio_meta
                or (self._audio_snapshot_current, None, False))
            if len(self._undo_stack) > MAX_OPERACIONS_DESFER:
                del self._undo_stack[:-MAX_OPERACIONS_DESFER]
                self.infoMissatge.emit(
                    "L'historial conserva les 10 últimes accions; "
                    "la més antiga ja no es pot desfer.")
            self._redo_stack.clear()
            self.log(f"undo: apilada (desfer={len(self._undo_stack)} "
                     f"refer={len(self._redo_stack)})")
        self._undo_base = ara
        self._undo_pending = None
        self._undo_pending_audio_meta = None
        self._neteja_snapshots_audio()

    def _crea_snapshot_audio(self, origen):
        os.makedirs(OPENCODE_DIR, exist_ok=True)
        fd, ruta = tempfile.mkstemp(
            prefix="auto-chords-audio-", suffix=".wav", dir=OPENCODE_DIR)
        os.close(fd)
        try:
            shutil.copy2(origen, ruta)
        except OSError:
            try:
                os.unlink(ruta)
            except OSError:
                pass
            raise
        self._audio_snapshot_files.add(ruta)
        return ruta

    def _neteja_snapshots_audio(self):
        estats = self._undo_stack + self._redo_stack
        actius = {id(estat) for estat in estats}
        if self._undo_pending is not None:
            actius.add(id(self._undo_pending))
        for clau in list(self._audio_state_meta):
            if clau not in actius:
                self._audio_state_meta.pop(clau, None)
        referenciats = {self._audio_snapshot_current}
        referenciats.update(
            meta[0] for meta in self._audio_state_meta.values()
            if meta and meta[0])
        if self._undo_pending_audio_meta:
            ruta = self._undo_pending_audio_meta[0]
            if ruta:
                referenciats.add(ruta)
        for ruta in list(self._audio_snapshot_files - referenciats):
            try:
                os.unlink(ruta)
            except FileNotFoundError:
                pass
            except OSError as e:
                self.log(f"snapshot d'àudio: no s'ha pogut netejar "
                         f"{ruta}: {e}")
            else:
                self._audio_snapshot_files.discard(ruta)

    def _neteja_tots_snapshots_audio(self):
        for ruta in list(self._audio_snapshot_files):
            try:
                os.unlink(ruta)
            except FileNotFoundError:
                pass
            except OSError as e:
                self.log(f"snapshot d'àudio: no s'ha pogut netejar "
                         f"{ruta}: {e}")
            else:
                self._audio_snapshot_files.discard(ruta)
        self._audio_state_meta.clear()
        self._audio_snapshot_current = None

    def _restaura_snapshot_audio(self, ruta):
        if not ruta:
            return False
        if ruta == self._audio_snapshot_current:
            return False
        nou_audio = llegeix_wav(ruta)
        carpeta = os.path.dirname(os.path.abspath(self.wav_path))
        fd, temporal = tempfile.mkstemp(
            prefix=".audio-undo-", suffix=".wav", dir=carpeta)
        os.close(fd)
        try:
            shutil.copy2(ruta, temporal)
            os.replace(temporal, self.wav_path)
        finally:
            if os.path.exists(temporal):
                os.unlink(temporal)
        self.audio = nou_audio
        self._invalida_cache_audio()
        self._audio_snapshot_current = ruta
        return True

    def _invalida_cache_audio(self):
        """El PCM de reproducció ha de reconstruir-se si canvia la WAV."""
        self._mono_cache = None
        self._vel_cache = {}

    def _refresca_ui_audio(self):
        self._invalida_cache_audio()
        self.timeline.set_audio(self.audio)
        self.timeline.set_data(self.acords, self.seccions)
        self._pinta_marcadors()
        self.timeline.set_beats(self.qm_beats, self.qm_downbeats)
        self.timeline.set_onsets(self.qm_onsets)
        self.timeline.set_snap_beats(self.qm_beats)
        self._actualitza_temps()
        self.timeline.set_loop(self.loop_a, self.loop_b)
        self.timeline.set_position(self.pos, emit=False, snap=False)
        self.lliscador.setRange(0, int(self.audio["durada"] * 100))
        self.lliscador.setValue(int(self.pos * 100))
        self.etiqueta.setText(f"{self.audio['durada']:.1f} s · "
                              f"{len(self.acords)} acords · "
                              f"{len(self.seccions)} seccions")
        if hasattr(self, "b_loop"):
            self.b_loop.setChecked(bool(self.loop_on))

    def _desa_model_audio_temporal(self, carpeta, model):
        os.makedirs(carpeta, exist_ok=True)
        pipeline.desa_acords_csv(
            os.path.join(carpeta, "acords.csv"),
            model["acords"], model["durada"])
        mapa = tempo_map.TempoMap(model["trams"])
        pipeline.desa_abc_csv(
            os.path.join(carpeta, "estructura_ABC.csv"),
            model["seccions"], model["bpm"], self.log,
            lliure=not self.tempo_fix, bpb=model["bpb"], mapa=mapa)
        pipeline.desa_tempo_map(carpeta, model["trams"])
        rid = model.get("marcadors_id")
        if rid is not None:
            if pipeline.desa_registres_marcadors(carpeta, rid) is None:
                raise OSError("no s'han pogut desar els marcadors")
        else:
            tipus = dict(model.get("marcador_tipus") or {})
            textos = dict(model.get("marcador_text") or {})
            marques = [
                (m, tipus.get(round(float(m), 6), "seccio"),
                 textos.get(round(float(m), 6), ""))
                for m in (model["marcadors"] or ())]
            if pipeline.desa_marcadors(carpeta, marques) is None:
                raise OSError("no s'han pogut desar els marcadors")
        return ("acords.csv", "estructura_ABC.csv",
                pipeline.NOM_MAPA_TEMPO, pipeline.NOM_MARCADORS)

    def _publica_model_audio(self, temporal, noms, wav_temporal):
        carpeta = self._carpeta_acords()
        originals = {}
        publicats = []
        for nom in noms:
            desti = os.path.join(carpeta, nom)
            if os.path.isfile(desti):
                copia = os.path.join(temporal, ".anterior-" + nom)
                shutil.copy2(desti, copia)
                originals[nom] = copia
            else:
                originals[nom] = None
        try:
            for nom in noms:
                origen = os.path.join(temporal, nom)
                if not os.path.isfile(origen):
                    raise OSError(f"no s'ha preparat {nom}")
                os.replace(origen, os.path.join(carpeta, nom))
                publicats.append(nom)
            os.replace(wav_temporal, self.wav_path)
        except OSError as error:
            errors_restauracio = []
            for nom in reversed(publicats):
                desti = os.path.join(carpeta, nom)
                copia = originals[nom]
                try:
                    if copia:
                        os.replace(copia, desti)
                    elif os.path.exists(desti):
                        os.unlink(desti)
                except OSError as e:
                    errors_restauracio.append(f"{nom}: {e}")
            if errors_restauracio:
                raise OSError(
                    f"{error}; també ha fallat la restauració de "
                    f"{', '.join(errors_restauracio)}") from error
            raise

    def _marca_extrems_quadratura(self, tr, pla):
        """Afig «Inici anàlisi»/«Final anàlisi» i conserva la resta."""
        from . import marcadors as M
        durada = float(tr["durada"])
        delta = float(pla.get("delta_ini", 0.0)) if pla.get("aplica_inici") else 0.0
        tipus = {}
        for t, tip in (self.marcador_tipus or {}).items():
            nt = float(t) + delta
            if 0.0 <= nt <= durada:
                tipus[round(nt, 6)] = tip
        textos = {}
        for t, txt in (getattr(self, "marcador_text", {}) or {}).items():
            nt = float(t) + delta
            if 0.0 <= nt <= durada and txt:
                textos[round(nt, 6)] = txt
        tr["marcadors"] = M.normalitza_marcadors(tr.get("marcadors"), durada)
        for t in tr["marcadors"]:
            tipus.setdefault(round(float(t), 6),
                             self.marcador_tipus.get(round(float(t), 6),
                                                     "seccio"))
        extrems = []
        if pla.get("aplica_inici"):
            extrems.append((float(pla.get("target_ini", 0.0)),
                            "inici_analisi"))
        if pla.get("aplica_final"):
            extrems.append((float(pla.get("target_final_point",
                                          pla.get("target_fi", durada))),
                            "final_analisi"))
        for pos, tip in extrems:
            pos = round(max(0.0, min(pos, durada)), 6)
            abans = list(tr["marcadors"])
            tr["marcadors"] = M.afegeix(abans, pos, durada)
            if tr["marcadors"]:
                mes = min(tr["marcadors"], key=lambda x: abs(float(x) - pos))
                if abs(float(mes) - pos) <= M.SEPARACIO_MIN:
                    tipus[round(float(mes), 6)] = tip
        tr["marcador_tipus"] = tipus
        tr["marcador_text"] = textos

    def _beats_desplacats(self, delta, durada):
        """Beats/downbeats QM desplaçats amb l'àudio (i retallats si cal)."""
        durada = float(durada)

        def mou(llista):
            return [round(float(t) + float(delta), 6)
                    for t in (llista or ())
                    if 0.0 <= float(t) + float(delta) <= durada]
        return (mou(getattr(self, "qm_beats", [])),
                mou(getattr(self, "qm_downbeats", [])),
                mou(getattr(self, "qm_onsets", [])))

    def _executa_audio_model(self, tr, escriu_audio, etiqueta):
        """Publica WAV + model com una sola operació atòmica i un sol undo."""
        errors = self._bloquejos_tempo_errors(tr.get("trams") or [])
        if errors:
            raise ValueError(
                "Bloquejat: canvi de " + ", ".join(errors)
                + ". No s'ha tocat l'àudio ni el model.")
        sr = int(self.audio["sr"])
        audio_dir = os.path.dirname(os.path.abspath(self.wav_path))
        with tempfile.TemporaryDirectory(
                prefix=".audio-edit-", dir=audio_dir) as audio_tmp:
            wav_temporal = os.path.join(audio_tmp, "editada.wav")
            durada_nova = escriu_audio(wav_temporal)
            if abs(durada_nova - tr["durada"]) > 1.0 / sr:
                raise ValueError(
                    "la durada de l'àudio i del model no coincideixen")
            audio_nou = llegeix_wav(wav_temporal)
            with tempfile.TemporaryDirectory(
                    prefix=".audio-model-", dir=self._carpeta_acords()
                    ) as model_tmp:
                noms = self._desa_model_audio_temporal(model_tmp, tr)
                snapshot_antic = self._audio_snapshot_current
                if snapshot_antic is None:
                    snapshot_antic = self._crea_snapshot_audio(self.wav_path)
                snapshot_nou = self._crea_snapshot_audio(wav_temporal)
                abans = self._estat_complet()
                self._undo_base = abans
                self._audio_snapshot_current = snapshot_antic
                self._undo_marca()
                self._undo_pending_audio_meta = (
                    snapshot_antic, self.pos, True)
                audio_antic = self.audio
                pos_antic = self.pos
                try:
                    self.audio = audio_nou
                    self.acords = tr["acords"]
                    self.seccions = tr["seccions"]
                    self.tempo_trams = tr["trams"]
                    self.pos = tr["pos"]
                    self.loop_a, self.loop_b = tr["loop_a"], tr["loop_b"]
                    self.loop_on = tr["loop_on"]
                    self.bpm = tr["bpm"]
                    self.bpb = tr["bpb"]
                    self.beat_type = tr["beat_type"]
                    self.marcadors = tr["marcadors"]
                    if "marcador_tipus" in tr:
                        self.marcador_tipus = dict(
                            tr.get("marcador_tipus") or {})
                    else:
                        self.marcador_tipus = {
                            round(float(m), 6): "seccio"
                            for m in self.marcadors}
                    if "marcador_text" in tr:
                        self.marcador_text = dict(
                            tr.get("marcador_text") or {})
                    else:
                        self.marcador_text = dict(
                            getattr(self, "marcador_text", {}) or {})
                    if "qm_beats" in tr:
                        self.qm_beats = list(tr.get("qm_beats") or [])
                        self.qm_downbeats = list(
                            tr.get("qm_downbeats") or [])
                        self.qm_onsets = list(tr.get("qm_onsets") or [])
                    rid = tr.get("marcadors_id")
                    if rid is not None:
                        self.marcadors_id = copy.deepcopy(list(rid))
                        self._sincronitza_marcadors_antics()
                    else:
                        # Camí antic: reconstruïm IDs des dels camps.
                        self.marcadors_id = []
                        self._registres_marcadors()
                    self._refresca_ui_audio()
                    self._publica_model_audio(model_tmp, noms, wav_temporal)
                except Exception:
                    self.audio = audio_antic
                    self.pos = pos_antic
                    (self.acords, self.seccions, temps_antic) = abans
                    self.tempo_trams = copy.deepcopy(
                        temps_antic["tempo_trams"])
                    self.marcadors = list(temps_antic["marcadors"])
                    self.marcador_tipus = dict(
                        temps_antic.get("marcador_tipus") or {})
                    self.marcador_text = dict(
                        temps_antic.get("marcador_text") or {})
                    self.qm_beats = list(temps_antic.get("qm_beats") or [])
                    self.qm_downbeats = list(
                        temps_antic.get("qm_downbeats") or [])
                    self.qm_onsets = list(
                        temps_antic.get("qm_onsets") or [])
                    for k in ("bpm", "bpb", "beat_type",
                              "tempo_fix", "loop_a", "loop_b", "loop_on"):
                        setattr(self, k, temps_antic[k])
                    try:
                        self._refresca_ui_audio()
                    except Exception as e:
                        self.log(f"restauració de la vista d'àudio: {e}")
                    self._undo_commit()
                    raise
                self._audio_snapshot_current = snapshot_nou
                self._undo_commit()
        self._neteja_snapshots_audio()
        self.beatsChanged.emit(self.qm_beats, self.qm_downbeats)
        self.canvis.emit()
        self.log(f"àudio editat: {etiqueta}")
        self.infoMissatge.emit("Edició d'àudio aplicada")

    def _posa_transport_del_tram0(self, tr):
        tr["bpm"] = float(self.bpm)
        tr["bpb"] = int(self.bpb)
        tr["beat_type"] = int(self.beat_type)
        if tr["trams"] and int(tr["trams"][0][3]) > 0:
            tr["bpm"] = float(tr["trams"][0][2])
            tr["bpb"] = int(tr["trams"][0][3])
            tr["beat_type"] = int(tr["trams"][0][4])

    def _transforma_registres_audio(self, operacio, delta, durada_nova):
        """Desplaça els registres amb ID per a una edició d'extrem simple."""
        from . import marcadors as M
        durada_nova = float(durada_nova)
        out = []
        for m in self._registres_marcadors():
            t = float(m.t)
            if operacio == "silenci_inici":
                t += float(delta)
            elif operacio == "retalla_inici":
                if t < float(delta) - 1e-9:
                    continue
                t -= float(delta)
            elif operacio == "retalla_final":
                if t > durada_nova + 1e-9:
                    continue
            out.append(replace(m, t=t))
        return M.normalitza_registres(out)

    def _on_audio_edit_requested(self, operacio, frames):
        """Aplica una edició d'extrem com una sola acció d'àudio + model."""
        try:
            sr = int(self.audio["sr"])
            delta = float(frames) / sr
            durada = float(self.audio["durada"])
            tr = audio_edit.transforma_model(
                self.acords, self.seccions, self.tempo_trams, self.marcadors,
                durada, operacio, delta, pos=self.pos,
                loop_a=self.loop_a, loop_b=self.loop_b,
                loop_on=self.loop_on,
                marcador_tipus=self.marcador_tipus,
                marcador_text=self.marcador_text)
            if operacio == audio_edit.RETALLA_FINAL:
                tr["durada"] = delta
            tr["marcadors_id"] = self._transforma_registres_audio(
                {audio_edit.SILENCI_INICI: "silenci_inici",
                 audio_edit.RETALLA_INICI: "retalla_inici",
                 audio_edit.RETALLA_FINAL: "retalla_final"}.get(operacio, ""),
                delta, tr["durada"])
            if operacio == audio_edit.RETALLA_INICI:
                delta_beats = -delta
            elif operacio == audio_edit.SILENCI_INICI:
                delta_beats = delta
            else:
                delta_beats = 0.0
            (tr["qm_beats"], tr["qm_downbeats"],
             tr["qm_onsets"]) = self._beats_desplacats(
                delta_beats, tr["durada"])
            self._posa_transport_del_tram0(tr)
            self._executa_audio_model(
                tr,
                lambda tmp: audio_edit.escriu_wav_editada(
                    self.wav_path, tmp, operacio, int(frames)),
                f"{operacio}, {frames} fotogrames")
        except Exception as e:  # noqa: BLE001
            self._neteja_snapshots_audio()
            self.log(f"edició d'àudio ERROR: {e}")
            self.infoMissatge.emit(f"No s'ha pogut editar l'àudio: {e}")

    def _transforma_registres_extrems(self, pla, durada_nova):
        """Desplaça IDs segons el pla d'extrems i reafig inici/final."""
        from . import marcadors as M
        durada_nova = float(durada_nova)
        delta = (float(pla.get("delta_ini", 0.0))
                 if pla.get("aplica_inici") else 0.0)
        out = []
        for m in self._registres_marcadors():
            t = float(m.t) + delta
            if t < -1e-9 or t > durada_nova + 1e-9:
                continue
            out.append(replace(m, t=max(0.0, t)))
        extrems = []
        if pla.get("aplica_inici"):
            extrems.append((float(pla.get("target_ini", 0.0)),
                            "inici_analisi"))
        if pla.get("aplica_final"):
            extrems.append((float(pla.get("target_final_point",
                                          pla.get("target_fi", durada_nova))),
                            "final_analisi"))
        for pos, tipus in extrems:
            pos = round(max(0.0, min(pos, durada_nova)), 6)
            if pos < 0.0 or pos > durada_nova + 1e-9:
                continue
            # La quadratura marca l'extrem: substituïx el que hi haguera
            # exactament en eixe punt (com el comportament històric).
            out = [m for m in out if abs(m.t - pos) > 1e-6]
            out = M.afegeix_registre(out, pos, tipus, reemplaca=True)
        return M.normalitza_registres(out)

    def aplica_quadratura_extrems(self, pla):
        """Aplica un pla d'inici/final; llança si alguna validació falla."""
        if not (pla.get("aplica_inici") or pla.get("aplica_final")):
            raise ValueError("Cal triar l'inici, el final o tots dos")
        try:
            durada = float(self.audio["durada"])
            tr = audio_edit.transforma_model_extrems(
                self.acords, self.seccions, self.tempo_trams, self.marcadors,
                durada, pla, pos=self.pos, loop_a=self.loop_a,
                loop_b=self.loop_b, loop_on=self.loop_on,
                marcador_tipus=self.marcador_tipus,
                marcador_text=self.marcador_text)
            self._marca_extrems_quadratura(tr, pla)
            tr["marcadors_id"] = self._transforma_registres_extrems(
                pla, tr["durada"])
            delta_beats = (float(pla.get("delta_ini", 0.0))
                           if pla.get("aplica_inici") else 0.0)
            (tr["qm_beats"], tr["qm_downbeats"],
             tr["qm_onsets"]) = self._beats_desplacats(
                delta_beats, tr["durada"])
            self._posa_transport_del_tram0(tr)
            self._executa_audio_model(
                tr,
                lambda tmp: audio_edit.escriu_wav_extrems(
                    self.wav_path, tmp, pla["retalla_ini"],
                    pla["silenci_ini"], pla["retalla_fi"],
                    pla["silenci_fi"]),
                "quadratura d'extrems")
            return True
        except Exception:  # noqa: BLE001
            self._neteja_snapshots_audio()
            raise

    def _aplica_estat(self, estat, audio_meta=None):
        audio_restaurat = False
        if audio_meta:
            ruta, pos_audio, restaura_pos = audio_meta
            if ruta:
                audio_restaurat = self._restaura_snapshot_audio(ruta)
            if restaura_pos and pos_audio is not None:
                self.pos = max(
                    0.0, min(float(pos_audio), self.audio["durada"]))
            if audio_restaurat:
                self.timeline.set_audio(self.audio)
        acords, seccions, temps = estat
        sel = self.seleccio_activa()
        claus = set(self.clips_seleccionats())
        self.acords = copy.deepcopy(acords)
        self.seccions = copy.deepcopy(seccions)
        self.timeline.set_data(self.acords, self.seccions)
        self._aplica_temps(temps)
        # Els marcadors també es desfan/refan: el CSV ha de seguir el model.
        if self._desa_marcadors_nous() is None:
            self.log("undo/refer: no s'han pogut desar els marcadors")
        if audio_meta and audio_meta[2]:
            self.timeline.set_position(self.pos, emit=False, snap=False)
            self.lliscador.setRange(0, int(self.audio["durada"] * 100))
            self.lliscador.setValue(int(self.pos * 100))
            self.etiqueta.setText(f"{self.audio['durada']:.1f} s · "
                                  f"{len(self.acords)} acords · "
                                  f"{len(self.seccions)} seccions")
        self._omple_llista_ac()
        self._actualitza_llista_abc()
        try:
            self._desa_i_regenera()
        except Exception as e:  # noqa: BLE001
            self.log(f"undo: no s'ha pogut desar el CSV: {e}")
        self._restaura_seleccio(claus, sel)

    def _descriu_canvi(self, abans, ara):
        """Descripcio curta del canvi entre dos estats (per a desfer/refer)."""
        # Ull: els bucles de sota fan servir t0/t1 per als temps dels clips, així
        # que els temps globals van amb un altre nom (tp0/tp1).
        ac0, se0, tp0 = abans
        ac1, se1, tp1 = ara
        if len(ac1) > len(ac0):
            return f"afegir un acord (ara {len(ac1)})"
        if len(ac1) < len(ac0):
            return "eliminar un acord"
        if len(se1) > len(se0):
            return f"afegir una secció (ara {len(se1)})"
        if len(se1) < len(se0):
            return "eliminar una secció"
        for a0, a1 in zip(ac0, ac1):
            if nom_acord(a0) != nom_acord(a1):
                return (f"reanomenar l'acord «{nom_acord(a0)}» → "
                        f"«{nom_acord(a1)}»")
            if abs(float(a0[0]) - float(a1[0])) > 1e-6:
                return (f"moure l'acord «{nom_acord(a1)}» "
                        f"({float(a0[0]):.3f}s → {float(a1[0]):.3f}s)")
        for (i0, f0, l0, fa0), (i1, f1, l1, fa1) in zip(se0, se1):
            if l0 != l1 or fa0 != fa1:
                return f"reanomenar la secció «{l0}» → «{l1}»"
            if abs(float(i0) - float(i1)) > 1e-6 or abs(float(f0) - float(f1)) > 1e-6:
                return (f"moure la secció «{l1}» "
                        f"({float(i0):.3f}s → {float(i1):.3f}s)")
        # A1: canvis de GRAELLA o de LOOP (que no toquen el model).
        if tp0.get("bpm") != tp1.get("bpm"):
            return f"canviar el BPM ({tp0['bpm']:g} → {tp1['bpm']:g})"
        if (tp0.get("bpb") != tp1.get("bpb")
                or tp0.get("beat_type") != tp1.get("beat_type")):
            return "canviar el compàs"
        if tp0.get("tempo_fix") != tp1.get("tempo_fix"):
            return "canviar el mode de temps (BPM·compàs / Lliure)"
        if ((tp0.get("loop_on"), tp0.get("loop_a"), tp0.get("loop_b"))
                != (tp1.get("loop_on"), tp1.get("loop_a"), tp1.get("loop_b"))):
            return "canviar el loop A-B"
        return "una edició"

    def undo(self):
        self._undo_init()
        self._undo_commit()  # tanca qualsevol operacio oberta
        if not self._undo_stack:
            self.log("DESFER: res a desfer")
            self.infoMissatge.emit("Desfer: no hi ha res a desfer")
            return
        abans = self._estat_complet()
        desti = self._undo_stack.pop()
        meta = self._audio_state_meta.get(
            id(desti), (None, None, False))
        desc = self._descriu_canvi(abans, desti)   # el que fa el desfer
        self._redo_stack.append(abans)
        self._audio_state_meta[id(abans)] = (
            self._audio_snapshot_current, self.pos, bool(meta[2]))
        try:
            self._aplica_estat(desti, meta)
        except Exception as e:  # noqa: BLE001
            self._redo_stack.pop()
            self._undo_stack.append(desti)
            self.log(f"DESFER ERROR: {e}")
            self.infoMissatge.emit(f"No s'ha pogut desfer: {e}")
            return
        self.infoMissatge.emit(f"⟲ DESFER: {desc}")
        self._undo_base = self._estat_complet()
        self._undo_pending = None
        self._neteja_snapshots_audio()
        self.log(f"DESFER fet (desfer={len(self._undo_stack)} "
                 f"refer={len(self._redo_stack)})")

    def redo(self):
        self._undo_init()
        self._undo_commit()
        if not self._redo_stack:
            self.log("REFER: res a refer")
            self.infoMissatge.emit("Refer: no hi ha res a refer")
            return
        abans = self._estat_complet()
        desti = self._redo_stack.pop()
        meta = self._audio_state_meta.get(
            id(desti), (None, None, False))
        desc = self._descriu_canvi(abans, desti)
        self._undo_stack.append(abans)
        self._audio_state_meta[id(abans)] = (
            self._audio_snapshot_current, self.pos, bool(meta[2]))
        try:
            self._aplica_estat(desti, meta)
        except Exception as e:  # noqa: BLE001
            self._undo_stack.pop()
            self._redo_stack.append(desti)
            self.log(f"REFER ERROR: {e}")
            self.infoMissatge.emit(f"No s'ha pogut refer: {e}")
            return
        self._undo_base = self._estat_complet()
        self._undo_pending = None
        self._neteja_snapshots_audio()
        self.log(f"REFER fet (desfer={len(self._undo_stack)} "
                 f"refer={len(self._redo_stack)})")
        self.infoMissatge.emit(f"⟳ REFER: {desc}")

    def log(self, msg):
        # La consola pot ser cp1252 (Windows) o no existir (app empaquetada
        # --windowed): un emoji no ha de fer caure mai res.
        try:
            print(f"[visor] {msg}", flush=True)
        except (UnicodeEncodeError, OSError, ValueError, AttributeError):
            pass
        if hasattr(self, "registre"):     # pot cridar-se abans de crear-lo
            self.registre.append(msg)
        try:
            import logging as _lg
            _lg.getLogger("auto_chords").info("VISOR: %s", msg)
        except Exception:  # noqa: BLE001
            # el logging no ha de fer caure mai el visor (no logem aquí: seria recursiu)
            pass

    def _tria_player(self):
        """Tria el motor de reproducció segons el SO (vegeu `app/plataforma.py`).

        macOS i Windows: **motor natiu** (`sounddevice`/PortAudio → CoreAudio a
        macOS, MME a Windows) **dins el procés** → no cal cap binari extern.
        Linux: reproductor extern `paplay` (PipeWire/Pulse) o `aplay` (ALSA) —
        els de qualsevol escriptori. Si no n'hi ha cap, retorna `(None, [])` i el
        visor ho avisa (missatge segons el SO); la resta de l'app funciona igual.
        """
        if plataforma.usa_audio_natiu():
            return (audio_out.NOM_NATIU, [])
        sr = self.audio["sr"]
        for nom in plataforma.candidats_reproductor():
            if not shutil.which(nom):
                continue
            if nom == "paplay":
                # --latency-msec=100 baixa el buffer del servidor (per defecte en
                # demana molt mes) -> el so arrenca abans i el cursor de paret
                # quadra millor amb el que se sent.
                return ("paplay", ["--raw", "--format=s16le",
                                   f"--rate={sr}", "--channels=1",
                                   "--latency-msec=100"])
            if nom == "aplay":
                return ("aplay", ["--format=S16_LE", f"--rate={sr}",
                                  "--channels=1", "-"])
        return (None, [])

    def toca_notes(self, notes, sr=None, preset=None):
        """Toca una llista de notes MIDI (audició d'un tipus d'acord).

        `preset` tria el timbre (vegeu `acord_audio.PRESETS`; per defecte, el
        piano elèctric Rhodes).

        Genera un **piano elèctric** sintetitzat (`acord_audio`: arpegi + bloc)
        i el reprodueix amb el MATEIX motor de sempre, en un **motor efímer**
        d'un sol ús → no toca el reproductor de la cançó. Retorna True si s'ha
        pogut engegar (mai aixeca: qualsevol error va al log).
        """
        notes = list(notes or [])
        if not notes:
            return False
        sr = int(sr or (self.audio or {}).get("sr") or 44100)
        # La síntesi (piano: parcials × cordes) pot trigar unes dècimes i
        # congelaria la interfície: es fa en un FIL, i el clic respon de
        # seguida. L'àudio el toca el mateix motor de sempre.
        if not hasattr(self, "_escoltes_fils"):
            self._escoltes_fils = []
        th = threading.Thread(target=self._escolta_al_fil,
                              args=(notes, sr, preset), daemon=True)
        th.start()
        self._escoltes_fils.append(th)
        self.log(f"escolta: {len(notes)} notes ({sr} Hz, {preset or acord_audio.PRESET_DEFECTE})")
        return True

    def _escolta_al_fil(self, notes, sr, preset):
        """Síntesi + reproducció de l'escolta (s'executa en un fil)."""
        try:
            pcm = acord_audio.pcm_escolta(notes, sr, preset=preset)
        except Exception as e:  # noqa: BLE001
            self.log(f"escolta ERROR (síntesi): {e}")
            return
        player, args = self._tria_player()
        if player is None:
            self.log("escolta: no hi ha cap reproductor d'àudio disponible")
            return
        self._neteja_escoltes()
        try:
            proc = audio_out.crea_motor(player, args, sr, subprocess.DEVNULL)
            proc.stdin.write(pcm)
            proc.stdin.close()          # el motor acaba la cua i surt sol
            self._escoltes.append(proc)
        except Exception as e:  # noqa: BLE001
            self.log(f"escolta ERROR: {e}")

    def _neteja_escoltes(self):
        """Treu els motors d'escolta ja acabats (evita processos zombis)."""
        vius = []
        for p in getattr(self, "_escoltes", []):
            try:
                if p.poll() is None:
                    vius.append(p)
                else:
                    p.atura()
            except Exception:  # noqa: BLE001
                pass
        self._escoltes = vius

    def _mono_bytes(self):
        """Mono 16 bits SENSE guany, cacat (es calcula un sol cop per fitxer).

        Convertir l'estereo a mono + copiar triga ~450 ms en temes llargs i
        es cridava a cada play/seek/reinici (congelava la GUI). Ara es guarda.
        El **volum/mute NO s'apliquen aquí**: els aplica en directe el fil
        d'alimentació (`_alimenta`), així es poden canviar SENSE reiniciar.
        """
        if getattr(self, "_mono_cache", None) is not None:
            return self._mono_cache
        # `llegeix_wav` ja ha calculat la mescla mono (i la fa servir la
        # forma d'ona). Reutilitzar-la evita repetir la conversió estereo→mono
        # en el primer play: eixa feina retardava l'àudio respecte del cursor.
        mono = self.audio.get("mono")
        if mono is None:
            mono = np.frombuffer(self.audio["raw"], dtype=np.int16)
            ch = self.audio["canals"]
            if ch > 1:
                mono = mono.reshape(-1, ch).mean(axis=1).astype(np.int16)
        self._mono_cache = np.asarray(mono, dtype=np.int16).tobytes()
        return self._mono_cache

    # transports
    def stop_inici(self):
        era = self.sona
        if era:
            self.play_stop()
        self.ves_a(0.0)
        self.log("stop → inici")

    def marca_A(self):
        self._undo_marca()
        self.loop_a = self.timeline.snap(self.pos)
        self.log(f"loop A = {self.loop_a:.3f}s")
        if self.loop_b is not None:
            self.timeline.set_loop(self.loop_a, self.loop_b)
        if self.loop_on and getattr(self, "sona", False):
            self._alinea_cursor_loop(self.pos)   # moure A sonant: re-alinea
        self._undo_commit()

    def marca_B(self):
        self._undo_marca()
        self.loop_b = self.timeline.snap(self.pos)
        self.log(f"loop B = {self.loop_b:.3f}s")
        if self.loop_a is not None:
            self.timeline.set_loop(self.loop_a, self.loop_b)
        if self.loop_on and getattr(self, "sona", False):
            self._alinea_cursor_loop(self.pos)   # moure B sonant: re-alinea
        self._undo_commit()

    def _on_escape_pressed(self):
        """Esc al timeline, per ordre: (1) anul·la el **RANG en curs**, (2)
        **desactiva el loop**, (3) **buida la selecció**. Si no es compleix cap
        de les tres coses, NO fa res (ni ho diu)."""
        tl = self.timeline
        if getattr(tl, "_marquee", None) is not None:      # 1) rang en curs
            tl._marquee = None
            tl._marquee_ctrl = False
            tl.viewport().update()
            self.log("Esc: rang anul·lat")
            return
        if (getattr(tl, "_loop_drag", False)
                or getattr(tl, "_loop_mode", None)):       # 2) loop a mig fer
            # S'estava marcant/editant el loop amb el regle: es descarta i
            # es torna a com era abans de començar el gest.
            tl._loop_drag = False
            tl._loop_mode = None
            tl._loop_a, tl._loop_b = tl._loop_a0, tl._loop_b0
            tl._loop_a0 = tl._loop_b0 = tl._loop_t0 = None
            tl._update_loop_item()
            self.log("Esc: loop anul·lat (no s'ha acabat de marcar)")
            return
        if (getattr(self, "loop_on", False)
                or tl._loop_a is not None or tl._loop_b is not None):
            # 3) LOOP: es desactiva I s'ESBORRA — la caixa groga del timeline
            # ha de desaparèixer (si només aturéssim el playback, quedaria
            # pintada i semblaria que el loop encara hi és).
            self.set_loop(False)
            tl._loop_a = tl._loop_b = None
            tl._update_loop_item()
            self.loop_a = self.loop_b = None
            self.log("Esc: loop fora (desactivat i esborrat)")
            return
        if tl.selected_keys() or tl._sel[0]:               # 3) selecció
            tl.clear_selection()
            self.log("Esc: selecció buidada")
            return


    # -- velocitat de reproducció (0,5–3×, to mantingut) -------------------
    VELOCITATS = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0)


    def _mono_a(self, factor):
        """PCM mono 16 bits per reproduir a `factor`× (to mantingut).

        A 1,0× és el buffer de sempre (cost zero). La resta es renderitza amb
        `ffmpeg atempo` **una vegada per factor** (`ffmpeg.prepara_escolta`,
        que ja cacheja per mtime+mida+factor) i es queda a `_vel_cache`
        mentre el visor viu.
        """
        f = round(float(factor), 4)
        if abs(f - 1.0) < 1e-9:
            return self._mono_bytes()
        if f in self._vel_cache:
            return self._vel_cache[f]
        if not ffmpeg.disponible():
            raise RuntimeError("cal ffmpeg per canviar la velocitat")
        dest = ffmpeg.prepara_escolta(self.wav_path, f, log=self.log)
        try:
            mono = llegeix_wav(dest)["mono"]
        finally:
            # El temporal només es toca en tancar (paperera), mai `rm`.
            if dest != self.wav_path and dest not in self._vel_temporals:
                self._vel_temporals.append(dest)
        self._vel_cache[f] = mono.astype(np.int16).tobytes()
        # Memòria: com a molt 2 factors en caché (en un tema llarg, cadascun
        # pot ser de desenes de MB). Es descarta el més antic.
        while len(self._vel_cache) > 2:
            self._vel_cache.pop(next(iter(self._vel_cache)))
        return self._vel_cache[f]




    def unitat_objectiu(self):
        """Unitat de pols del clip objectiu (o del tram 0 si no n'hi ha)."""
        kind, idx = self.seleccio_activa()
        trams = list(self.tempo_trams or [])
        if kind == "tempo" and 0 <= int(idx) < len(trams):
            return self.unitat_de_tram(trams[int(idx)])
        if trams:
            return self.unitat_de_tram(trams[0])
        return bpm_unit_mod.DEFECTE

    def unitat_tram0(self):
        """Unitat de pols del primer tram, independent de la selecció."""
        trams = list(self.tempo_trams or [])
        if trams:
            return self.unitat_de_tram(trams[0])
        return bpm_unit_mod.DEFECTE

    def bpm_mostra(self, bpm=None, decimals=3, unit=None):
        """BPM intern (negres/min) → text en la unitat activa."""
        b = self.bpm if bpm is None else bpm
        u = self.unitat_objectiu() if unit is None else unit
        return bpm_unit_mod.formata(b, u, decimals)

    def bpm_entrada(self, text, unit=None):
        """Text de BPM en la unitat activa → BPM intern (negres/min)."""
        u = self.unitat_objectiu() if unit is None else unit
        return bpm_unit_mod.a_quarter(
            float(str(text).replace(",", ".").strip()), u)

    @property
    def bpm_unit(self):
        """Compatibilitat:unitat activa (ja no és estat global)."""
        return self.unitat_objectiu()

    def set_bpm_unit(self, unit=None):
        """Compatibilitat: refresca les vistes que mostren la unitat."""
        if hasattr(self, "timeline"):
            try:
                self.timeline.set_bpm_unit(self.unitat_objectiu())
            except (AttributeError, RuntimeError):
                pass
        if hasattr(self, "grafic_bpm"):
            self.grafic_bpm.set_mapa(self.tempo_trams, self.unitat_objectiu())
        self._actualitza_editor()
        self._omple_llista_tempo()


    @staticmethod
    def _fmt(s):
        m, r = divmod(int(s), 60)
        return f"{m:02d}:{r:02d}"

    def _fmt_timeline(self, s):
        if not self.tempo_fix:
            return f"{self._fmt(s)} / {self._fmt(self.audio['durada'])}"

        mapa = self.__dict__.get("tempo_map")

        def _compas_beat(val):
            if val <= 0:
                return 1, 1
            if mapa is not None:
                c, b, _sub = mapa.pos(val)
                return c, b
            beats = val * self.bpm / 60.0
            rem = beats % self.bpb
            if rem == 0:
                return int(beats // self.bpb), self.bpb
            return int(beats // self.bpb) + 1, int(rem) + 1

        compas, beat_idx = _compas_beat(s)
        total_compas, total_beat_idx = _compas_beat(self.audio["durada"])
        return f"{compas}.{beat_idx} / {total_compas}.{total_beat_idx}"

    def _actualitza_temps(self):
        self._refresca_tempo_map()
        self.timeline.set_tempo_mode(
            self.tempo_fix, self.bpm, self.bpb,
            beat_type=getattr(self, "beat_type", 4),
            mapa=self.tempo_map, bpm_unit=self.bpm_unit,
            tempo_trams=self.tempo_trams)
        if hasattr(self, "grafic_bpm"):
            self.grafic_bpm.set_mapa(self.tempo_trams, self.bpm_unit)
            self.grafic_bpm.set_position(self.pos)
        # En mode Lliure el metrònom no té sentit: l'apaguem (i si sona,
        # reengega sense clic des de la posició actual).
        if not self.tempo_fix and getattr(self, "metro_on", False):
            self.set_metro(False)
        # Les llistes mostren la posicio en compassos -> cal repoblar-les
        # quan canvia la graella (offset/BPM/compas).
        self._omple_llista_ac()
        self._actualitza_llista_abc()
        self._omple_llista_tempo()
        self.temps.setText(self._fmt_timeline(self.pos))

    # Handlers dels senyals del TimelineView (QGraphicsView DAW-like)
    def _sync_timeline_acords(self):
        """Recopiem els acords del timeline al model del Visor."""
        self.acords = list(self.timeline._acords)
        self._omple_llista_ac()
        self._undo_touch_base()

    def _sync_timeline_seccions(self):
        """Recopiem les seccions del timeline al model del Visor."""
        self.seccions = list(self.timeline._seccions)
        self._actualitza_llista_abc()
        self._undo_touch_base()

    def _on_chord_time_moved(self, idx, new_t):
        # Només sincronitzem el model/llista; el desat va al release
        self._undo_marca()
        self._sync_timeline_acords()
        self.log(f"acord {idx} → {new_t:.3f}s")

    def _on_chord_end_moved(self, idx, new_t):
        self._undo_marca()
        self._sync_timeline_acords()
        self.log(f"final acord {idx} → {new_t:.3f}s")

    def _on_edit_started(self):
        """Inici del gest (mouse press sobre un clip): captura l'estat 'abans'.

        Model Audacity: PushState() explicit al punt de l'accio, en comptes
        de dependre de senyals de canvi (que poden no arribar)."""
        self._undo_marca()

    def _on_edit_command(self, operacio, kw):
        """Ordre d'edició vinguda del teclat del timeline → despatx únic."""
        return self.executa_edicio(operacio, **(kw or {}))

    def _on_edit_cancelled(self):
        """Fi d'un gest SENSE moviment (clic o micro-moviment).

        `dragStarted` ja havia obert una marca d'undo; ací es tanca sense
        apilar res (l'estat no ha canviat). Sense això la marca quedava penjada
        i la propera operació arrossegava un estat «abans» vell.
        """
        self._undo_commit()

    def _on_edit_finished(self):
        """Fi d'un drag/resize → tanca l'operació i desa el CSV.

        ⚠️ I **re-renderitza DES DEL MODEL** (diferit, i preservant la selecció):
        durant l'arrossegament els items es mouen només de manera
        **previsual**, i el resultat final pot no coincidir amb eixa previsió
        (acotament del destí, snap, normalització del veí). Sense aquest
        re-render la vista es quedava mentint: cas verificat pel fuzzer de
        `test_vista_segueix_model` (seed 9) — l'item 0 pintat a `(0.000, 0.000)`
        mentre el model ja deia `(0.000, 2.000)`.
        """
        self._sync_timeline_acords()
        self._sync_timeline_seccions()
        self._undo_commit()
        try:
            # `_desa_i_regenera` ja escriu els 3 CSV (acords, ABC i mapa de
            # tempo): no cal tornar a regenerar l'ABC ací (eren dos desats).
            self._desa_i_regenera()
            self._sincronitza_vista(preserva=True, difereix=True)
        except Exception as e:  # noqa: BLE001
            self.log(f"desat ERROR: {e}")


    def _on_chord_renamed(self, idx, new_name):
        self._undo_marca()
        self._sync_timeline_acords()
        # El renom INLINE del timeline arriba amb el text cru: s'ha de sanejar
        # amb el mateix criteri que l'alta i l'export (si canvia, es corregeix
        # al model I al timeline perquè no divergeixin).
        net = pipeline.saneja_nom_acord(new_name)
        if net and 0 <= idx < len(self.acords) and nom_acord(self.acords[idx]) != net:
            nova = list(self.acords)
            _a = nova[idx]
            nova[idx] = pipeline.Clip(
                float(_a[0]), float(_a[1]), (net,) + tuple(_a[2][1:]))
            self.acords = nova
            self.timeline.set_data(self.acords, self.seccions)
        self._undo_commit()
        try:
            self._desa_i_regenera()
            self.log(f"acord {idx} reanomenat: {new_name}")
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
            QMessageBox.warning(self, "Visor", f"No s'ha pogut regenerar:\n{e}")
        self._refresca_post_edicio("chord", idx)

    def _on_chord_edit_requested(self, idx):
        # Doble-clic al ChordItem -> selecciona i enfoca la franja EDITOR
        # (sense cap finestra emergent).
        if idx < 0 or idx >= len(self.acords):
            return
        self._focus_editor("chord", idx)

    # ── Menú contextual d'un carril: DEFINICIÓ ÚNICA (regla d'or #11) ────────
    #
    # Les DUES superfícies (timeline i llistes) i les TRES pistes comparteixen
    # aquesta definició: mateix joc d'accions, mateix ordre i mateixa redacció.
    # Abans cada superfície tenia el seu menú escrit a mà i divergien (la llista
    # tenia «Fusionar…» i el timeline no; ③ anava pel seu compte). Afegir una
    # operació ACÍ la fa aparéixer a tot arreu, i `test_regla11_paritat` ho
    # comprova superfície per superfície.
    _ETQ_AFEGEIX = {"chord": "Afegeix acord aquí",
                    "section": "Afegeix secció aquí",
                    "tempo": "Afegeix un canvi aquí"}
    _ETQ_PARTEIX = {"chord": "Parteix l'acord…",
                    "section": "Parteix la secció…",
                    "tempo": "Parteix aquest tros aquí"}
    _ETQ_REANOMENA = {"chord": "Reanomena acord…",
                      "section": "Reanomena secció…",
                      "tempo": "Reanomena (BPM/compàs)…"}
    _PLURAL = {"chord": "acords", "section": "seccions", "tempo": "trams"}

    def _n_clips(self, kind):
        if kind == "chord":
            return len(self.acords)
        if kind == "section":
            return len(self.seccions)
        return len(self.tempo_trams or [])

    # ── DESPATX ÚNIC D'EDICIÓ ────────────────────────────────────────────────
    # Totes les superfícies (menú contextual, llistes, menú principal, teclat)
    # envien ACÍ la seua intenció. Cap superfície decideix per si mateixa com
    # s'edita un carril: així el carril ③ no pot quedar-se fora d'una operació
    # (regla d'or #11) i no hi ha dos camins que divergisquen.
    OPERACIONS_EDICIO = (
        "afegeix", "parteix", "parteix_meitat", "parteix_loop", "fusiona",
        "elimina",
        "reanomena", "duplica", "nudge", "copia", "retalla", "enganxa",
        "selecciona", "loop_seleccio", "quantitza", "compassos",
    )
    _KINDS_EDICIO = ("chord", "section", "tempo")

    def _elimina_un(self, kind, idx):
        """Elimina UN clip del carril indicat (nucli del despatx)."""
        if not self._index_valid(kind, idx):
            return False
        if kind == "chord":
            self._elimina_acord_index(idx)
        elif kind == "section":
            self._elimina_seccio_index(idx)
        else:
            return bool(self._elimina_tram(idx))
        return True

    def _hi_ha_lloc_duplicat(self, kind, keys):
        """True si la còpia SENCERA del clip/bloc cap després (sense créixer).

        Decisió 2026-10-19: si no cap, no es duplica res (abans el destí
        s'acotava i la còpia podia caure damunt de l'original o del veí).
        """
        idxs = sorted({int(i) for (k, i) in (keys or ()) if k == kind})
        idxs = [i for i in idxs if self._index_valid(kind, i)]
        if not idxs:
            return True
        if kind == "chord":
            a = float(self.acords[idxs[0]].ini)
            b = float(self.acords[idxs[-1]].fi)
        elif kind == "section":
            a = float(self.seccions[idxs[0]][0])
            b = float(self.seccions[idxs[-1]][1])
        elif kind == "tempo":
            tr = self.tempo_trams or []
            a = float(tr[idxs[0]][0])
            b = float(tr[idxs[-1]][1])
        else:
            return True
        return b + (b - a) <= self._durada_wav() + 1e-9

    def _avis_sense_lloc_duplicat(self):
        self.avis_editor(
            "Duplicar: no hi ha lloc després del clip o bloc seleccionat. "
            "La cançó no pot créixer; mou-lo o escurça'l abans de duplicar.")

    def _duplica_un(self, kind, idx):
        """Duplica UN clip del carril indicat (nucli del despatx)."""
        if not self._index_valid(kind, idx):
            return False
        if not self._hi_ha_lloc_duplicat(kind, [(kind, idx)]):
            self._avis_sense_lloc_duplicat()
            return False
        if kind == "chord":
            return bool(self._duplica_acord_index(idx))
        if kind == "section":
            return bool(self._duplica_seccio_index(idx))
        self.timeline.select_clip("tempo", idx)
        return bool(self._duplica_seleccio([("tempo", idx)]))

    def executa_edicio(self, operacio, kind=None, idx=None, **kw):
        """**Punt ÚNIC** de despatx de les edicions dels tres carrils.

        `operacio`: una de `OPERACIONS_EDICIO`.
        `kind`/`idx`: objectiu explícit (menú contextual); si no arriben, es
        resol la selecció del timeline (`seleccio_activa`).
        `kw`: paràmetres de l'operació (`t`, `amb`, `mode`, `direccio`…).

        Les superfícies NO han de duplicar el despatx per carril: criden ací i
        aquest mètode tria el nucli canònic (`_afegeix_a_la_posicio`,
        `parteix_*`, `fusiona_*`, `_elimina_*`, `_duplica_*`, `renomena_*`).
        """
        op = str(operacio or "").strip().lower()
        if op not in self.OPERACIONS_EDICIO:
            self.log(f"despatx: operació desconeguda «{operacio}»")
            return False

        kind = None if kind in (None, "", "active") else str(kind)
        if kind is not None and kind not in self._KINDS_EDICIO:
            self.log(f"despatx: carril desconegut «{kind}»")
            return False
        idx = -1 if idx is None else int(idx)

        # -- selecció (no necessita cap clip prèviament seleccionat) ----------
        if op == "selecciona":
            if kind is None or idx < 0:
                return False
            return bool(self.timeline.selecciona(
                kind, idx, kw.get("mode", "set")))

        if op == "loop_seleccio":
            return self.loop_a_la_seleccio(kind, idx)

        # -- nudge: la implementació viu al timeline (necessita el gest) ------
        if op == "nudge":
            if not hasattr(self, "timeline"):
                return False
            self.timeline.nudge(kw.get("direccio", 1),
                                bool(kw.get("estira", False)),
                                kw.get("pas"))
            return True

        # -- quantitza: abast + graelles (operació de model, no de clip) -----
        if op == "quantitza":
            return bool(self.quantitza(
                kw.get("abast", "tot"),
                kw.get("grid_acords", "compas1"),
                kw.get("grid_estructura", "compas4")))

        # -- porta-retalls: si l'objectiu explícit no és seleccionat, se
        #    selecciona ABANS de copiar/retallar (una sola regla per als 3) --
        if op in ("copia", "retalla"):
            if kind is not None and idx >= 0:
                if not self._index_valid(kind, idx):
                    return False
                if (kind, idx) not in self.timeline.selected_keys():
                    self.timeline.select_clip(kind, idx)
            if not self.timeline.selected_keys():
                return False
            if op == "copia":
                self.timeline.copy_selection()
            else:
                self.timeline.cut_selection()
            return True
        if op == "enganxa":
            if not self.timeline.has_clipboard():
                return False
            self.timeline.paste_at_cursor()
            return True

        # -- operacions amb objectiu explícit (menú contextual / menú) ------
        if kind is not None and idx < 0 and op in (
                "elimina", "duplica", "reanomena", "parteix_meitat", "fusiona"):
            ak, ai = self.seleccio_activa()
            if ak == kind:
                idx = ai

        # -- compassos: correcció métrica discreta del carril ③ (un sol desfer) --
        if op == "compassos":
            if kind not in (None, "tempo"):
                return False
            if idx < 0:
                ak, ai = self.seleccio_activa()
                if ak != "tempo":
                    return False
                idx = ai
            return bool(self.canvia_compassos_tram(
                idx, kw.get("delta_compassos", 0), kw.get("factor")))

        if op == "afegeix":
            if kind is None:
                return False
            t = float(kw.get("t", getattr(self, "pos", 0.0)))
            if kind == "tempo":
                # «Afegir» i «partir» a ③ són el mateix gest: tots dos amb snap.
                t = self._snap_ui(t)
            return bool(self._afegeix_a_la_posicio(kind, t))

        if op == "parteix":
            if kind is None:
                return False
            t = self._snap_ui(float(kw.get("t", getattr(self, "pos", 0.0))))
            if kind == "tempo":
                return bool(self._afegeix_tall(t))
            if idx < 0:
                i = self._idx_a_t(kind, t)
                if i is None:
                    return False
                idx = i
            if not self._index_valid(kind, idx):
                return False
            if kind == "chord":
                return bool(self._parteix_acord_dialog(idx, t=t))
            return bool(self._parteix_seccio_dialog(idx, t=t))

        if op == "parteix_meitat":
            if kind is None:
                kind, idx = self.seleccio_activa()
            if kind is None or idx < 0:
                return False
            return bool(self.parteix_per_la_meitat(kind, idx))

        if op == "parteix_loop":
            if kind is None or idx is None or idx < 0:
                kind, idx = self.seleccio_activa()
            if kind is None or idx < 0:
                return False
            return bool(self.parteix_a_loop(kind, idx))

        if op == "fusiona":
            if kind is None:
                kind, idx = self.seleccio_activa()
            if kind is None or idx < 0:
                return False
            amb = str(kw.get("amb", "seguent"))
            if kind == "tempo":
                return bool(self._fusiona_tram(idx, amb))
            if kind == "chord":
                return bool(self.fusiona_acord(idx, amb))
            return bool(self.fusiona_seccio(idx, amb))

        if op == "elimina":
            if kind is not None:
                return self._elimina_un(kind, idx) if idx >= 0 else False
            keys = self.clips_seleccionats()
            if not keys:
                return False
            if len(keys) > 1:
                self._elimina_seleccio(sorted(keys))
                return True
            k, i = next(iter(keys))
            return self._elimina_un(k, i)

        if op == "duplica":
            if kind is not None:
                return self._duplica_un(kind, idx) if idx >= 0 else False
            keys = self.clips_seleccionats()
            if not keys:
                return False
            if len(keys) > 1:
                return bool(self._duplica_seleccio(sorted(keys)))
            k, i = next(iter(keys))
            return self._duplica_un(k, i)

        if op == "reanomena":
            if kind is None:
                kind, idx = self.seleccio_activa()
            if kind is None:
                return False
            # ③ no té renom en bloc: sempre s'edita el tram actiu (mai les
            # seccions per error d'índex — bug reproduït el 19-10-2026).
            if kind == "tempo":
                if idx < 0:
                    return False
                return bool(self._on_tempo_edit(idx))
            n_sel = len({i for (k, i) in self.clips_seleccionats()
                         if k == kind})
            if n_sel >= 2:
                return bool(self.renomena_seleccio(kind=kind))
            if idx < 0:
                return False
            self._focus_editor(kind, idx)
            return True

        return False

    def _menu_contextual(self, kind, idx, t):
        """Construeix el menú contextual d'un carril (definició ÚNICA)."""
        n = self._n_clips(kind)
        te = 0 <= idx < n
        menu = QMenu(self)

        def act(clau, text, actiu=True):
            a = menu.addAction(text)
            a.setData(clau)
            a.setEnabled(actiu)
            return a

        act("afegeix", self._ETQ_AFEGEIX[kind])
        menu.addSeparator()
        # Duplicar un tram de tempo necessita lloc DESPRÉS (el mapa sempre acaba
        # a la WAV); eliminar-lo, que n'hi haja més d'un.
        act("duplica", "Duplica", te and (kind != "tempo" or idx + 1 < n))
        act("elimina", "Elimina", te and (kind != "tempo" or n > 1))
        menu.addSeparator()
        n_sel = len({i for (k, i) in self.timeline.selected_keys()
                     if k == kind})
        # ③ no té renom en bloc (el contingut és numèric i s'edita amb el
        # diàleg): amb diversos trams seleccionats, l'acció es desactiva en
        # comptes d'acabar renombrant les seccions (bug 19-10-2026).
        ren_bloc = (n_sel >= 2 and kind != "tempo")
        act("reanomena",
            (f"Reanomena {n_sel} {self._PLURAL[kind]}…" if ren_bloc
             else self._ETQ_REANOMENA[kind]),
            te or (n_sel >= 1 and kind != "tempo"))
        menu.addSeparator()
        act("parteix", self._ETQ_PARTEIX[kind], te)
        act("meitat", "Partir per la meitat", te)
        # Partir a la selecció A–B (2026-10-20): «parteix aquí» als DOS
        # llocs alhora — cada frontera del loop que caiga dins del clip hi
        # deixa un tall (2 o 3 trossos amb el mateix nom).
        loop = self._loop_vals()
        act("parteix_loop",
            ("Parteix a la selecció A–B" if loop is None else
             f"Parteix a la selecció A–B ({loop[0]:.2f}–{loop[1]:.2f}s)"),
            te and loop is not None)
        menu.addSeparator()
        # «Fusionar» = traure una frontera (a ③, fondre el tram amb el veí).
        # Era l'única operació que només existia a les llistes.
        act("fusiona_anterior", "Fusionar amb anterior", te and idx > 0)
        act("fusiona_seguent", "Fusionar amb següent", te and idx + 1 < n)
        if kind == "tempo":
            # Correcció MÈTRICA discreta (§4.C del flux de tempo variable):
            # els segons queden quiets, el N canvia i el BPM s'adapta.
            menu.addSeparator()
            act("compas_mes1", "Afegir 1 compàs (+1)", te)
            act("compas_menys1", "Restar 1 compàs (−1)", te)
            act("compas_x2", "Doblar compassos (×2)", te)
            act("compas_div2", "Dividir compassos (÷2)", te)
            act("unitat", "Canvia unitat de pols…", te)
            # Rubato: conversions explícites (fase 3.2).
            es_rub = te and getattr(self.tempo_trams[idx], "tipus", None) == "rubato"
            menu.addSeparator()
            act("rubato", "Converteix a rubato", te and not es_rub)
            act("normal", "Converteix a normal", te and es_rub)
        menu.addSeparator()
        act("retalla", "Retalla", te)
        act("copia", "Copia", te)
        act("enganxa", "Enganxa", self.timeline.has_clipboard())
        menu.addSeparator()
        act("loop_seleccio", "Loop a la selecció",
            bool(self.clips_seleccionats()) or te)
        # Marcador a prop: permet convertir-lo de compàs a secció i viceversa.
        if kind == "tempo":
            mi = self._marcador_a(t)
            if mi is not None:
                menu.addSeparator()
                act("converteix_marcador_compas",
                    "Marcador → compàs", True)
                act("converteix_marcador_seccio",
                    "Marcador → secció", True)
        return menu

    def _executa_contextual(self, kind, idx, t, clau, superficie="timeline"):
        """Executa una acció del menú contextual (definició única).

        La superfície NO decideix res per carril: tradueix la clau del menú a
        una operació del despatx únic i li passa l'objectiu. `superficie`
        ("timeline" o "llista") es conserva per compatibilitat; el despatx ja
        no necessita saber d'on ve l'ordre.
        """
        if clau is None:
            return False
        if clau in ("converteix_marcador_compas", "converteix_marcador_seccio"):
            tipus = "compas" if clau.endswith("compas") else "seccio"
            return self.converteix_marcador(float(t), tipus)
        if clau == "unitat":
            return self.canvia_unitat_ui(idx)
        if clau == "rubato":
            return self.converteix_rubato(idx)
        if clau == "normal":
            return self.converteix_normal(idx)
        mapa = {
            "afegeix": ("afegeix", {"t": float(t)}),
            "duplica": ("duplica", {}),
            "elimina": ("elimina", {}),
            "reanomena": ("reanomena", {}),
            "parteix": ("parteix", {"t": float(t)}),
            "meitat": ("parteix_meitat", {}),
            "parteix_loop": ("parteix_loop", {}),
            "fusiona_anterior": ("fusiona", {"amb": "anterior"}),
            "fusiona_seguent": ("fusiona", {"amb": "seguent"}),
            "compas_mes1": ("compassos", {"delta_compassos": 1}),
            "compas_menys1": ("compassos", {"delta_compassos": -1}),
            "compas_x2": ("compassos", {"factor": 2.0}),
            "compas_div2": ("compassos", {"factor": 0.5}),
            "retalla": ("retalla", {}),
            "copia": ("copia", {}),
            "enganxa": ("enganxa", {}),
            "loop_seleccio": ("loop_seleccio", {}),
        }
        desti = mapa.get(clau)
        if desti is None:
            self.log(f"menú contextual: acció desconeguda «{clau}»")
            return False
        operacio, kw = desti
        return self.executa_edicio(operacio, kind, idx, **kw)

    def _afegeix_tall(self, t, commit=True):
        """Obre una frontera nova al mapa de tempo (l'«afegeix» de ③).

        El tall es fa al punt indicat; els dos clips resultants han de complir
        el contracte de beats sencers (`REGLES_DE_LA_APP.md` §13.4).
        Retorna `True` NOMÉS si el mapa ha guanyat un tram.
        """
        trams = list(self.tempo_trams or [])
        if any(abs(float(s[0]) - float(t)) <= 1e-6 for s in trams):
            self.avis_editor("Afegeix tempo: ja hi ha una frontera en eixe punt")
            return False
        idx = None
        for i, s in enumerate(trams):
            if float(s[0]) - 1e-9 <= float(t) <= float(s[1]) + 1e-9:
                idx = i
                break
        if idx is None:
            self.avis_editor("Afegeix tempo: el punt no cau dins cap tram")
            return False
        abans = len(trams)
        # MATEIX motor que Fin i «+»: `_parteix_tempo_nou` fa el primer
        # intent (conserva BPM/compàs) i, si cal, el recalcul guiat. Així
        # «Afegeix/Parteix aquí» i les dreceres no poden divergir.
        nous = self._parteix_tempo_nou(float(t))
        if nous is None:
            if getattr(self, "_tall_qm_cancelat", False):
                return False
            self.avis_editor(
                "Afegeix tempo: el tall no pot quedar amb compassos sencers")
            return False
        if commit:
            self._undo_marca()
        ok = bool(self.aplica_tempo_trams(nous))
        if commit:
            self._undo_commit()
        if ok:
            self._reprén_tall_qm()
        else:
            self._cancel·la_tall_qm()
        return ok and len(self.tempo_trams or []) > abans

    # ---------------- MARCADORS (inici de compàs, en viu) ----------------

    def quantitza_bpm(self, decimals=1):
        """Quantitza el BPM dels clips normals i re-encaixa les fronteres.

        Els rubatos es quantitzen igual que els trams normals; només es
        conserva el flag de notació. La seua finestra es pot desplaçar per
        mantindre el mapa contigu. Una sola operació de desfer.
        """
        abans = [tuple(t) for t in (self.tempo_trams or [])]
        if not abans:
            self.avis_editor("Quantitza BPM: el mapa és buit.")
            return False
        try:
            nous = mapa_tempo.quantitza_bpm(
                self.tempo_trams, self._durada_wav(), decimals=decimals)
        except ValueError as e:
            self.avis_editor(f"Quantitza BPM: {e}")
            return False
        if [tuple(t) for t in nous] == abans:
            self.log("Quantitza BPM: sense canvis")
            return False
        self._undo_marca()
        ok = self.aplica_tempo_trams(nous, forcat=True)
        self._undo_commit()
        if ok:
            self.log(f"Quantitza BPM: {len(nous)} tram(s) · "
                     f"{int(decimals)} decimal(s)")
        return bool(ok)

    def retempo_tram_detectat(self, idx, bpm_detectat,
                              ignora_bloquejos=False):
        """«Detecta» sobre un tram seleccionat: BPM nou **sense ripple**.

        Les fronteres del clip (i les dels veïns) **no es mouen**: el BPM
        detectat només decidix el nombre enter de compassos que hi caben i
        s'aplica el BPM exacte que els clava a la durada existent
        (`tempo_map.retempo_tram_detectat`). Així el següent marcador no es
        desquadra. Un sol desfer. Retorna `True` si el mapa ha canviat.
        """
        trams = list(self.tempo_trams or [])
        idx = int(idx)
        if not (0 <= idx < len(trams)):
            return False
        try:
            nous = tempo_map.retempo_tram_detectat(
                trams, idx, float(bpm_detectat), self._durada_wav(),
                unitat_actual=self.unitat_de_tram(trams[idx]))
        except ValueError as e:
            self.avis_editor(f"Detecta BPM: {e}")
            return False
        nous = mapa_tempo.reenganxa_metadades(trams, nous)
        if [tuple(x) for x in nous] == [tuple(x) for x in trams]:
            return False
        self._undo_marca()
        ok = self.aplica_tempo_trams(
            nous, ignora_bloquejos=ignora_bloquejos)
        self._undo_commit()
        if ok:
            self.log(f"BPM del tram {idx} detectat: {float(bpm_detectat):.3f} "
                     f"→ {float(self.tempo_trams[idx][2]):.3f} BPM "
                     f"({self._compassos_de(idx):g} compassos, sense moure "
                     "les fronteres)")
        return bool(ok)


    def _aplica_mapa_reparat(self, nous, msg, preserva_rubato=True,
                             recalcul_idx=None, antics=None):
        """Aplica un mapa i, si les fronteres hereten mil·lèsimes fora de
        graella, les imanta abans de rebutjar (bug 21-10: eliminar/fusionar/
        duplicar un tram fallava després de l'Anàlisi guiat).

        `antics` permet reenganxar les metadades dels trams que sobreviuen; per
        defecte s'usa el mapa viu.
        """
        durada = self._durada_wav()
        # El recalcul va ABANS de validar/reparar fronteres, però DESPRÉS de
        # normalitzar: una eliminació deixa un forat i el clip afectat només
        # és el fusionat quan `normalitza_trams` l'ha estés. Així pot ajustar
        # el BPM (40 beats → 4/4 N=10) en compte de moure la frontera.
        nous = tempo_map.normalitza_trams(nous, durada)
        if recalcul_idx is not None:
            nous = self._recalcula_clip_tempo(nous, recalcul_idx, msg)
        try:
            fi = tempo_map.valida_i_normalitza_compassos(
                nous, durada, beats_qm=None,
                permet_ultim_fraccionari=True)
        except ValueError as e:
            try:
                fi = tempo_map.repara_fronteres(
                    nous, durada, permet_ultim_fraccionari=True)
            except ValueError:
                # El mapa heretat pot tindre una frontera antiga invàlida en
                # un tram que esta operació no toca. No bloquegem eliminar/
                # fusionar per això: el
                # gest de l'usuari s'aplica, però queda un avís visible i la
                # frontera heretada continua pendent de reparar.
                if not str(msg).lower().startswith(("elimina", "fusiona")):
                    self.avis_editor(f"{msg}: {e}")
                    return False
                self.log(f"{msg}: mapa heretat amb una frontera invàlida "
                         f"({e}); s'aplica el canvi i queda pendent de reparar")
                fi = tempo_map.normalitza_trams(nous, durada)
            else:
                self.log(f"{msg}: fronteres imantades a la línia de compàs")
        if preserva_rubato:
            origen = (self.tempo_trams or []) if antics is None else antics
            fi = mapa_tempo.reenganxa_metadades(origen, fi)
        # Si l'operació conserva el nombre de trams (eliminació), adapta la
        # unitat dels que hagen canviat de compàs. Sense això, reenganxar les
        # metadades podia deixar, p. ex., un 4/4 amb negra_punt.
        if antics is not None and len(antics) == len(fi):
            try:
                fi = self._reseteja_compas_canviat(antics, fi)
            except ValueError as e:
                self.avis_editor(f"{msg}: {e}")
                return False
        # Estes operacions (elimina/fusiona) poden canviar el nombre de trams
        # encara que el mapa tinga rubatos; la preservació de dalt manté el
        # tipus i el guard genèric no ha de bloquejar el gest de l'usuari.
        return bool(self.aplica_tempo_trams(
            fi, forcat=True, antics=antics))

    def _recalcula_clip_tempo(self, trams, idx, msg):
        """Recalcula un clip afectat per una fusió/eliminació.

        Usa la **referència base manual** i els beats detectats; si el clip no
        pot quedar en compassos sencers, avisa i el deixa com està. L'últim
        clip no es recalcula: conserva BPM/compàs/unitat i pot quedar amb `N`
        fraccionari.
        """
        trams = [tuple(t) for t in (trams or [])]
        i = int(idx)
        if not (0 <= i < len(trams)):
            return trams
        if i == len(trams) - 1:
            self.log(
                f"{msg}: el clip {i + 1} és l'últim; conserva BPM, compàs "
                "i N fraccionari")
            return trams
        tram = trams[i]
        if int(tram[3]) <= 0 or int(tram[4]) <= 0:
            return trams              # rubato: sense recalcul
        try:
            out = tempo_map._recalcula_costats(
                trams, [(i, tram)], self._durada_wav(),
                beats_qm=None,
                ref_base=self.referencia_tempo_base(i),
                beat_factor=self.beat_factor())
        except Exception as e:  # noqa: BLE001
            self.log(f"{msg}: recalcul del clip {i + 1} no aplicat ({e})")
            return trams
        try:
            n = tempo_map.compassos_del_clip(out[i])
        except (TypeError, ValueError):
            n = None
        if n is not None and abs(n - round(n)) > 1e-3:
            self.avis_editor(
                f"{msg}: el clip {i + 1} no ha pogut quedar en compassos "
                f"sencers ({n:.3f}); revisa'l.")
        else:
            self.log(f"{msg}: recalcul clip {i + 1} → "
                     f"{float(out[i][2]):.3f} BPM · "
                     f"{int(out[i][3])}/{int(out[i][4])}")
        return out

    def _elimina_tram(self, idx):
        """Elimina un tram: el buit l'absorbeix el tram de la dreta.

        Si s'elimina l'últim, no hi ha dreta i l'anterior s'estira. El veí
        absorbit es recalcula; si no pot quedar vàlid, no s'aplica res.
        """
        trams = list(self.tempo_trams or [])
        if not (0 <= idx < len(trams)) or len(trams) <= 1:
            return False
        idx = int(idx)
        antics = [t for j, t in enumerate(trams) if j != idx]
        recalcul_idx = idx if idx < len(trams) - 1 else max(0, idx - 1)
        self._undo_marca()
        ok = self._aplica_mapa_reparat(
            tempo_map.elimina_tall(trams, idx), "Elimina tempo",
            preserva_rubato=True, recalcul_idx=recalcul_idx, antics=antics)
        self._undo_commit()
        return ok

    def _fusiona_tram(self, idx, amb="seguent"):
        """Fusiona el tram `idx` amb el veí (mirall de `fusiona_acord`, #11)."""
        trams = list(self.tempo_trams or [])
        nou = tempo_map.fusiona_trams(trams, idx, amb)
        if len(nou) == len(trams):
            return False
        self._undo_marca()
        ok = self._aplica_mapa_reparat(
            nou, "Fusiona tempo",
            recalcul_idx=(int(idx) if str(amb) == "seguent"
                          else max(0, int(idx) - 1)))
        self._undo_commit()
        return ok

    def _on_clip_context_menu(self, kind, idx, pos, t=None):
        """Botó dret sobre un clip del TIMELINE (definició única del menú).

        `t` = instant on s'ha clicat (per al «Afegeix … aquí»). Si no arriba
        (crides directes), s'usa el cursor, com fan els menús de les llistes.
        """
        if t is None:
            t = float(self.pos)
        idx = -1 if idx is None else int(idx)
        menu = self._menu_contextual(kind, idx, t)
        accio = menu.exec_(pos)
        self._executa_contextual(kind, idx, t,
                                 accio.data() if accio else None, "timeline")

    def _menu_de_llista(self, kind, llista, pos):
        """Botó dret a la LLISTA d'un carril: EL MATEIX menú que el timeline.

        L'«aquí» és el cursor (`self.pos`), com feien aquests menús abans.
        """
        if llista is None:
            return
        idx = llista.indexAt(pos).row()
        menu = self._menu_contextual(kind, idx, float(self.pos))
        accio = menu.exec_(llista.mapToGlobal(pos))
        self._executa_contextual(kind, idx, float(self.pos),
                                 accio.data() if accio else None, "llista")

    def _afegeix_a_la_posicio(self, kind, t):
        """«Afegeix acord/secció aquí» — **un sol camí** per a la LLISTA i el TIMELINE.

        En un model **saturat** (els clips cobreixen tota la WAV, regla d'or #4)
        «afegir» no pot ser inserir un tros nou: vol dir **obrir un clip nou**
        en aquell instant.
          - **acord**: una MARCA nova a `t` (el clip anterior s'hi acaba).
          - **secció**: **partir** la secció que conté `t`; la meitat dreta rep
            la lletra/família triades (`parteix_seccio` ja ho fa així).

        ⚠️ Bug arreglat (19-10-2026): la versió anterior deia «secció nova de
        2 s» i `_valida_canvis_seccions` la rebutjava SEMPRE per solapament →
        «Afegeix secció aquí» petava sempre (llista i timeline).

        Una sola operació de desfer (per al chord; `parteix_seccio` ja la fa).
        """
        t = float(t)
        if kind == "tempo":
            # A ③ «afegir» és OBRIR UN TALL (regla #11: a la pista de tempo
            # «afegir» i «partir» són el mateix gest).
            return self._afegeix_tall(t)
        if kind == "chord":
            nou, ok = QInputDialog.getText(
                self, "Afegeix acord", f"Acord a {t:.3f} s", text="N")
            if not ok:
                return False
            self._undo_marca()
            fet = False
            try:
                # (`_afegeix_acord` ja refresca la vista: la sincronització viu
                # a la primitiva perquè cap camí se n'oblide.)
                fet = bool(self._afegeix_acord(t, nou))
                if fet:
                    self._desa_i_regenera()
                    self.log(f"afegit acord a {t:.3f}s: {nou}")
                else:
                    self.log(f"afegir acord a {t:.3f}s: nom no vàlid")
            except Exception as e:  # noqa: BLE001
                self.log(f"ERROR: {e}")
                QMessageBox.warning(self, "Visor",
                                    f"No s'ha pogut afegir l'acord:\n{e}")
            self._undo_commit()
            return fet
        lletra, ok1 = QInputDialog.getText(
            self, "Afegeix secció", "Etiqueta de la secció", text="A")
        if not ok1:
            return False
        fam, ok2 = QInputDialog.getText(
            self, "Afegeix secció", "Família", text=lletra.strip() or "A")
        if not ok2:
            return False
        idx = self._seccio_a_t(t)
        if idx < 0:
            # Model NO saturat (p. ex. estructura buida): no hi ha cap secció
            # per partir. Es crea un tros de 2 s, com feia el menú principal.
            # (El despatx únic ha d'unificar els DOS camins, no triar-ne un.)
            self._undo_marca()
            try:
                self._afegeix_seccio(t, t + 2.0, lletra, fam)
                self._regenera_abc_des_de_totes_les_seccions(
                    f"secció nova a {t:.3f}s")
                self.log(f"afegida secció a {t:.3f}s")
                return True
            except Exception as e:  # noqa: BLE001
                self.log(f"afegir secció a {t:.3f}s: {e}")
                QMessageBox.warning(
                    self, "Visor", f"No s'ha pogut afegir la secció:\n{e}")
                return False
            finally:
                self._undo_commit()
        if not self.parteix_seccio(idx, t, lletra, fam):
            self.log(f"afegir secció a {t:.3f}s: punt no vàlid "
                     f"(fora de cap secció o massa a prop d'una vora)")
            QMessageBox.warning(
                self, "Visor",
                "No s'ha pogut afegir la secció: el punt ha de caure DINS "
                "d'una secció i no pot quedar a tocar d'una vora.")
            return False
        self._regenera_abc_des_de_totes_les_seccions(
            f"secció afegida a {t:.3f}s")
        return True

    def _idx_a_t(self, kind, t):
        """Índex del clip de `kind` que conté (o arrenca abans de) `t`.

        Punt únic per als tres carrils; el fan servir el despatx i els menús
        (abans `main.py` tenia tres còpies amb criteris lleugerament distints).
        Retorna `None` si no n'hi ha cap.
        """
        t = float(t)
        if kind == "chord":
            idx = -1
            for i, a in enumerate(self.acords):
                if float(a[0]) <= t:
                    idx = i
                else:
                    break
            return idx if idx >= 0 else None
        if kind == "section":
            for i, s in enumerate(self.seccions):
                if float(s[0]) - 1e-9 <= t < float(s[1]) - 1e-9:
                    return i
            return None
        if kind == "tempo":
            idx = -1
            for i, tr in enumerate(self.tempo_trams or []):
                if float(tr[0]) <= t:
                    idx = i
                else:
                    break
            return idx if idx >= 0 else None
        return None

    def _snap_ui(self, t):
        """Aplica el snap vigent a un temps que ve d'un clic o del cursor.

        Si el snap està apagat, `TimelineView._snap()` retorna el mateix temps.
        És el punt únic perquè els talls i els canvis de tempo des de la GUI
        respecten la graella sense duplicar la lògica.
        """
        if hasattr(self, "timeline") and hasattr(self.timeline, "_snap"):
            return float(self.timeline._snap(float(t)))
        return float(t)

    def _punt_de_tall(self, t, ini, fi, minim, nom):
        """Tria on tallar: primer `t` (clic), després el cursor; tots amb snap.

        Retorna el punt vàlid o `None`. Un punt és vàlid si deixa marge a les
        dues vores (les dues meitats han de tindre sentit).
        """
        def _valid(x):
            return ini + minim <= x <= fi - minim

        candidats = []
        if t is not None:
            candidats.append(float(t))
        candidats.append(float(getattr(self, "pos", 0.0)))
        vist = set()
        for c in candidats:
            cs = self._snap_ui(c)
            clau = round(cs, 9)
            if clau in vist:
                continue
            vist.add(clau)
            if _valid(cs):
                return cs
        self.log(f"partir: ni el clic ni el cursor no cauen dins «{nom}» "
                 f"({ini:.3f}s–{fi:.3f}s) amb marge suficient")
        return None

    def _seccio_a_t(self, t):
        """Índex de la secció que conté l'instant `t` (-1 si no n'hi ha cap)."""
        t = float(t)
        for i, (ini, fi, _L, _F) in enumerate(self.seccions or []):
            if float(ini) - 1e-9 <= t <= float(fi) + 1e-9:
                return i
        return -1

    def selecciona_bloc_del_loop(self):
        """Selecciona TOT el que hi ha dins el loop A/B i posa el cursor al final.

        Retorna quants clips s'han seleccionat (0 si no hi ha loop o és buit).
        És el pas previ de «Copia/Retalla el loop» i deixa el cursor al final
        perquè l'Enganxa següent hi caigui just després.
        """
        a, b = self.loop_a, self.loop_b
        if a is None or b is None or float(b) - float(a) <= 1e-9:
            self.log("loop: no hi ha cap loop definit (marca A i B al regle)")
            return 0
        keys = self.timeline.keys_dins_rang(float(a), float(b),
                                            inclou_fi=False, tempo=True)
        if not keys:
            self.log("loop: no hi ha cap clip dins del loop")
            return 0
        self.timeline.select_multi(keys)
        self.ves_a(float(b))          # cursor al FINAL del loop
        self.log(f"loop {float(a):.3f}–{float(b):.3f}s: {len(keys)} clip(s) "
                 f"seleccionats; cursor al final → ja pots enganxar")
        return len(keys)

    def _on_loop_context_menu(self, pos):
        """Botó dret dins de la banda del loop → copiar/retallar/enganxar el bloc."""
        if (self.loop_a is None or self.loop_b is None
                or float(self.loop_b) - float(self.loop_a) <= 1e-9):
            return
        menu = QMenu(self)
        a_cop = menu.addAction("Copia tot el que hi ha dins el loop")
        a_ret = menu.addAction("Retalla tot el que hi ha dins el loop")
        menu.addSeparator()
        a_eng = menu.addAction("Enganxa al cursor")
        a_eng.setEnabled(self.timeline.has_clipboard())
        accio = menu.exec_(pos)
        if accio is None:
            return
        if accio in (a_cop, a_ret):
            if not self.selecciona_bloc_del_loop():
                return
            self.executa_edicio("copia" if accio == a_cop else "retalla")
            # copy/cut mouen el cursor al final del BLOC; el volem al final del
            # LOOP, perquè «Enganxa» hi caigui just després.
            self.ves_a(float(self.loop_b))
        elif accio == a_eng:
            self.executa_edicio("enganxa")

    # --- nucli comú dels canvis d'un CARRIL (acords / estructura) -----------
    def _aplica_carril(self, kind, mut, missatge="", avisa=None):
        """Nucli ÚNIC dels canvis d'un carril (acords «chord» / estructura «section»).

        `mut(llista)` rep una còpia de la llista del carril i en retorna la nova
        (o `None` si no s'ha de fer res). Valida amb el validador del carril, fa
        UNA sola marca d'undo, assigna, refresca el timeline i la llista del
        carril, i desa (acords → CSV + wavs_acords; estructura → ABC). Un sol
        lloc per als despatxos que abans duplicaven acords i estructura (regla
        d'or #11). Retorna True si el canvi s'ha aplicat.
        """
        actual = self.acords if kind == "chord" else self.seccions
        nou = mut(list(actual))
        if nou is None:
            return False
        valida = (self._valida_canvis_acords if kind == "chord"
                  else self._valida_canvis_seccions)
        try:
            ordenat = valida(nou)
        except ValueError as e:
            self.log(f"{missatge or 'canvi'}: rebutjat ({e})")
            return False
        self._undo_marca()
        if kind == "chord":
            self.acords = ordenat
            if hasattr(self, "llista_ac"):
                self._omple_llista_ac()
        else:
            self.seccions = ordenat
            if hasattr(self, "llista_ab"):
                self._actualitza_llista_abc()
        self._undo_commit()
        self._sincronitza_vista()      # punt únic MODEL -> VISTA
        try:
            if kind == "chord":
                self._desa_i_regenera()
            else:
                self._regenera_abc_des_de_totes_les_seccions(
                    missatge or "canvi d'estructura")
            if missatge:
                self.log(missatge)
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
            if avisa:
                QMessageBox.warning(self, "Visor", f"{avisa}\n{e}")
            return False
        return True

    def _duplica_acord_index(self, idx):
        """Duplica l'acord `idx` DESPRÉS d'ell, conservant-ne la durada.

        La còpia **sobreescriu** el tram que ocupa (§6.3/#11). Si no hi ha lloc
        per a la còpia sencera després del clip, no es fa res i s'avisa (la
        cançó no pot créixer).
        """
        if idx < 0 or idx >= len(self.acords):
            return False
        if not self._hi_ha_lloc_duplicat("chord", [("chord", idx)]):
            self._avis_sense_lloc_duplicat()
            return False
        cand = pipeline.duplica_bloc_clips(
            self.acords, idx, idx, float(self.acords[idx].fi),
            self._durada_wav(), pipeline.FORAT_ACORD)
        if cand == list(self.acords):
            self.log(f"no es pot duplicar l'acord {idx}: no hi ha lloc")
            return False
        return bool(self._aplica_carril(
            "chord", lambda _L: cand,
            f"duplicat acord {idx} (després, sobreescrivint)"))

    def _duplica_seccio_index(self, idx):
        """Duplica la secció `idx` DESPRÉS d'ella, conservant-ne la durada.

        Mateixa regla que els acords (#11): si no cap sencera després, no es fa
        res i s'avisa.
        """
        if idx < 0 or idx >= len(self.seccions):
            return False
        if not self._hi_ha_lloc_duplicat("section", [("section", idx)]):
            self._avis_sense_lloc_duplicat()
            return False
        cand = pipeline.duplica_bloc_seccions(
            self.seccions, idx, idx, float(self.seccions[idx][1]),
            self._durada_wav())
        if cand == list(self.seccions):
            self.log(f"no es pot duplicar la secció {idx}: no hi ha lloc")
            return False
        return bool(self._aplica_carril(
            "section", lambda _L: cand,
            f"secció {idx} duplicada (després, sobreescrivint)"))

    def _duplica_seleccio(self, keys):
        """Duplica tots els clips de la multi-selecció en una sola operació.

        La còpia del bloc va DESPRÉS i **sobreescriu** el tram que ocupa (§2,
        §6.3/#11). Es calcula sobre còpies candidates i es valida ABANS de tocar
        el model."""
        keys = list(keys or [])
        idx_ac = sorted({int(i) for k, i in keys if k == "chord"}, reverse=True)
        idx_sec = sorted({int(i) for k, i in keys if k == "section"}, reverse=True)
        tr_tot = self.timeline._trams_tempo()
        idx_tp = sorted({int(i) for k, i in keys if k == "tempo"})
        idx_ac = [i for i in idx_ac if 0 <= i < len(self.acords)]
        idx_sec = [i for i in idx_sec if 0 <= i < len(self.seccions)]
        idx_tp = [i for i in idx_tp if 0 <= i < len(tr_tot)]
        if not idx_ac and not idx_sec and not idx_tp:
            return False
        # Decisió 2026-10-19: la còpia sencera ha de cabre DESPRÉS del bloc.
        # Si un dels carrils no hi cap, no es duplica res (una sola operació).
        for kind in ("chord", "section", "tempo"):
            if not self._hi_ha_lloc_duplicat(kind, keys):
                self._avis_sense_lloc_duplicat()
                return False
        durada = self._durada_wav()
        cand_ac = list(self.acords)
        if idx_ac:
            cand_ac = pipeline.duplica_bloc_clips(
                cand_ac, min(idx_ac), max(idx_ac),
                float(cand_ac[max(idx_ac)].fi), durada, pipeline.FORAT_ACORD)
        cand_sec = list(self.seccions)
        if idx_sec:
            cand_sec = pipeline.duplica_bloc_seccions(
                cand_sec, min(idx_sec), max(idx_sec),
                float(cand_sec[max(idx_sec)][1]), durada)
        cand_tp = None
        if idx_tp:
            first, last = min(idx_tp), max(idx_tp)
            ini0, fi0 = float(tr_tot[first][0]), float(tr_tot[last][1])
            bloc = [(float(t[0]) - ini0, float(t[1]) - ini0,
                     t[2], t[3], t[4]) for t in tr_tot[first:last + 1]]
            # §2: la còpia va DESPRÉS del bloc i n'hereta el BPM/compàs.
            cand_tp = tempo_map.normalitza_trams(
                self._bloc_sobre_trams(self.tempo_trams, bloc, fi0 - ini0,
                                       fi0, durada), durada)
        try:
            cand_ac = self._valida_canvis_acords(cand_ac)
            if idx_sec:
                cand_sec = self._valida_canvis_seccions(cand_sec)
            if cand_tp is not None:
                # Les fronteres heretades poden quedar a unes mil·lèsimes de
                # la línia de compàs: s'imanten abans de rebutjar (21-10).
                cand_tp = tempo_map.repara_fronteres(
                    cand_tp, durada, permet_ultim_fraccionari=True)
                # `repara_fronteres` retorna 5 tuples. La còpia ha d'heretar
                # les metadades del bloc d'origen desplaçades a la seua
                # posició; la resta del mapa conserva les metadades actuals.
                origen = [mapa_tempo.des_de_tupla(t)
                          for t in (self.tempo_trams or [])[first:last + 1]]
                font = [mapa_tempo.TramMapa(
                    float(t.ini) - ini0 + fi0, float(t.fi) - ini0 + fi0,
                    float(t.bpm), t.tipus, t.compassos, t.agrupacio,
                    getattr(t, "n", None), t.beat_unit) for t in origen]
                cand_tp = mapa_tempo.reenganxa_metadades(
                    font + list(self.tempo_trams or []), cand_tp)
        except ValueError as e:
            self.log(f"duplica selecció: canvi invalid, no s'ha fet res ({e})")
            self.avis_editor(f"Duplica: {e}")
            return False
        if cand_tp:
            errors = self._bloquejos_tempo_errors(cand_tp)
            if errors:
                self.avis_editor(
                    "Duplica: bloquejat el canvi de " + ", ".join(errors)
                    + ". No s'ha duplicat res.")
                return False
        self._undo_marca()
        if cand_tp and not self.aplica_tempo_trams(cand_tp):
            self._undo_commit()
            return False
        self.acords = cand_ac
        if idx_sec:
            self.seccions = cand_sec
        self._undo_commit()
        self.timeline.set_data(self.acords, self.seccions)
        try:
            if idx_ac:
                self._desa_i_regenera()
            if idx_sec:
                self._regenera_abc_des_de_totes_les_seccions(
                    "selecció duplicada")
            self.log(f"duplicada la selecció "
                     f"({len(idx_ac)} acords, {len(idx_sec)} seccions)")
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
            QMessageBox.warning(self, "Visor", f"No s'ha pogut duplicar:\n{e}")
            return False
        return True

    def _elimina_acord_index(self, idx):
        if idx < 0 or idx >= len(self.acords):
            return
        self._aplica_carril(
            "chord",
            lambda L: pipeline.elimina_clips(L, idx, self._durada_wav(),
                                             pipeline.FORAT_ACORD),
            f"eliminat acord {idx}", "No s'ha pogut eliminar:")

    def _elimina_seccio_index(self, idx):
        if idx < 0 or idx >= len(self.seccions):
            return
        self._aplica_carril(
            "section",
            lambda L: pipeline.elimina_seccio(L, idx, self._durada_wav()),
            f"eliminada secció {idx}", "No s'ha pogut eliminar:")

    def _elimina_seleccio(self, keys):
        """Elimina tots els clips de la multi-selecció en una sola operació.

        Rep la llista [(kind, idx), ...] del TimelineView i resol l'esborrat
        d'una vegada: una única marca d'undo, esborrats en ordre descendent
        (perquè els índexs no es desplacin) i un sol `set_data` + regen."""
        keys = list(keys or [])
        idx_ac = sorted({int(i) for k, i in keys if k == "chord"}, reverse=True)
        idx_sec = sorted({int(i) for k, i in keys if k == "section"}, reverse=True)
        idx_tp = sorted({int(i) for k, i in keys if k == "tempo"}, reverse=True)
        idx_ac = [i for i in idx_ac if 0 <= i < len(self.acords)]
        idx_sec = [i for i in idx_sec if 0 <= i < len(self.seccions)]
        idx_tp = [i for i in idx_tp if 0 <= i < len(self.tempo_trams or [])]
        if not idx_ac and not idx_sec and not idx_tp:
            return
        durada = self._durada_wav()
        antics_ac = list(self.acords)
        antics_sec = list(self.seccions)
        cand_ac = list(antics_ac)
        for i in idx_ac:
            cand_ac = pipeline.elimina_clips(
                cand_ac, i, durada, pipeline.FORAT_ACORD)
        cand_sec = list(antics_sec)
        for i in idx_sec:
            cand_sec = pipeline.elimina_seccio(cand_sec, i, durada)
        cand_tp = None
        if idx_tp:
            if len(idx_tp) >= len(self.tempo_trams or []):
                self.avis_editor(
                    "Elimina tempo: no es pot eliminar l'únic clip de tempo.")
                return
            trams = list(self.tempo_trams or [])
            for i in idx_tp:
                trams = tempo_map.elimina_tall(trams, i)
            idx_tp_set = set(idx_tp)
            antics_tp = [t for j, t in enumerate(self.tempo_trams or [])
                         if j not in idx_tp_set]
            try:
                # Les fronteres heretades poden quedar a mil·lèsimes de la
                # graella: s'imanten abans de rebutjar (21-10).
                cand_tp = tempo_map.repara_fronteres(
                    trams, durada, permet_ultim_fraccionari=True)
                cand_tp = mapa_tempo.reenganxa_metadades(
                    antics_tp, cand_tp)
            except ValueError as e:
                self.avis_editor(f"Elimina tempo: {e}")
                return
            errors = self._bloquejos_tempo_errors(
                cand_tp, antics=antics_tp)
            if errors:
                self.avis_editor(
                    "Bloquejat: canvi de " + ", ".join(errors)
                    + ". No s'ha eliminat res.")
                return
        self._undo_marca()
        self.acords = cand_ac
        self.seccions = cand_sec
        if cand_tp:
            if not self.aplica_tempo_trams(cand_tp):
                self.acords = antics_ac
                self.seccions = antics_sec
                self._undo_commit()
                self.avis_editor(
                    "Elimina: el mapa de tempo no s'ha pogut aplicar; "
                    "no s'ha eliminat res.")
                return
        self._undo_commit()
        # INVARIANT #4 INSTANTANI: si l'esborrat ha deixat el model sense acords
        # (o sense estructura), s'hi torna a posar la marca canònica a 0 («N» /
        # «A»). Abans això només passava quan l'autosave desava, i mentrestant el
        # model quedava invàlid (0 clips): report de l'operador, 17-10-2026.
        self._normalitza_cobertura()
        self.timeline.set_data(self.acords, self.seccions)
        try:
            if idx_ac:
                self._desa_i_regenera()
            if idx_sec:
                self._regenera_abc_des_de_totes_les_seccions(
                    "selecció eliminada")
            self.log(f"eliminada la selecció "
                     f"({len(idx_ac)} acords, {len(idx_sec)} seccions)")
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
            QMessageBox.warning(self, "Visor",
                                f"No s'ha pogut eliminar:\n{e}")

    def _enganxa_seleccio(self, buf, at):
        """Enganxa el porta-retalls INTERN **sobreescrivint** una regió (Ctrl+V).

        Regla d'or #4: els clips cobreixen SEMPRE tota la WAV i la cançó no pot
        créixer → l'enganxat NO insereix: el bloc copiat **substitueix** el tram
        `[T, T+L]` de cada carril present (les vores es tallen i s'acoblen). Si
        el bloc sobrepassa el final, es **retalla**.

        Àncora `T`: el cursor; si el cursor NO s'ha mogut des de la còpia, el
        **final del bloc copiat** (enganxar just després). Tot en una sola
        operació de desfer, i després es deixa seleccionat el bloc enganxat.

        Snap de l'àncora, amb la prioritat dels DAWs professionals (Cubase
        `Snap Type`: Events · Grid · Cursor):
          1. **Events**: si el cursor cau a prop d'una marca del model (vora de
             clip), s'usa el SEU instant exacte. Imprescindible aquí perquè les
             marques vénen de l'anàlisi i NO són a la graella musical: arrodonir
             la vora que s'ha de substituir la deixava a 2 ms i la validació
             (≥ 10 ms) rebuixava l'operació sencera.
          2. **Graella** (BPM/offset) si no hi ha cap marca a prop.
        El bloc viatja **rígid** (com `Grid Relative` del Cubase): no s'arrodoneix
        cada element, per no deformar l'espaiat intern de la còpia.
        """
        if not isinstance(buf, dict):
            return
        chords = list(buf.get("chords") or [])
        sections = list(buf.get("sections") or [])
        trams_buf = list(buf.get("tempo") or [])
        if not chords and not sections and not trams_buf:
            return
        durada = float(self.audio["durada"])
        rel = 1e-6
        # -- àncora (prioritat dels DAWs: EVENTS → graella) --
        T = float(at)
        cc, bf = buf.get("cursor_copy"), buf.get("bloc_fi")
        if cc is not None and bf is not None and abs(T - float(cc)) <= 1e-6:
            T = float(bf)
        if hasattr(self, "timeline") and self.timeline._snap_on:
            # 1r) EVENTS: marca del model a prop → el seu instant EXACTE
            marca = self.timeline.snap_a_marca(T)
            if marca is not None:
                T = float(marca)
            else:
                # 2n) graella musical (BPM/offset)
                T = self.timeline.snap(T)
        T = max(0.0, min(T, durada))
        # El bloc viatja RÍGID: les posicions relatives copiades NO s'arrodoneixen
        # (equivalent al `Grid Relative` del Cubase o al «snap relative to grid»
        # del Reaper per als ítems que ja porten offset). Arrodonir cada element
        # deformava l'espaiat intern del bloc sense que ningú ho hagués demanat.

        # -- reconstrucció per carril (sobreescriptura) --
        nous_acords = (self._bloc_sobre_acords(
            self.acords, chords, float(buf.get("chord_len") or 0.0), T,
            durada, rel) if chords else None)
        noves_seccions = (self._bloc_sobre_seccions(
            self.seccions, sections, float(buf.get("section_len") or 0.0), T,
            durada, rel) if sections else None)
        noves_trams = (self._bloc_sobre_trams(
            self.tempo_trams, trams_buf,
            float(buf.get("tempo_len") or 0.0), T, durada)
            if trams_buf else None)
        # -- validació sense efectes (no assigna res) --
        try:
            cand_ac = (self._valida_canvis_acords(nous_acords)
                       if nous_acords is not None else list(self.acords))
            cand_sec = (self._valida_canvis_seccions(noves_seccions)
                        if noves_seccions is not None else list(self.seccions))
            if noves_trams is not None:
                # Les fronteres de l'enganxat són lliures (§13.4): no exigim
                # línia de beat. Normalitzem només N/cobertura i tornem a
                # enganxar les metadades del bloc (rubato, agrupació, unitat).
                cand_tp, avisos_tp = mapa_tempo.normalitza_trams_map(
                    noves_trams, durada, permet_ultim_fraccionari=True)
                for avis in avisos_tp:
                    self.log(f"enganxa tempo: {avis}")
                font = [mapa_tempo.TramMapa(
                    T + float(t[0]), T + float(t[1]), float(t[2]),
                    getattr(t, "tipus", "normal"),
                    f"{int(t[3])}/{int(t[4])}",
                    getattr(t, "agrupacio", ""), getattr(t, "n", None),
                    getattr(t, "beat_unit", None))
                    for t in trams_buf]
                cand_tp = mapa_tempo.reenganxa_metadades(
                    font + list(self.tempo_trams or []), cand_tp)
            else:
                cand_tp = list(self.tempo_trams or [])
        except ValueError as e:
            self.log(f"enganxa: canvi invalid, no s'ha fet res ({e})")
            self.avis_editor(f"Enganxat no fet: {e}")
            return
        if (cand_ac == self.acords and cand_sec == self.seccions
                and cand_tp == list(self.tempo_trams or [])):
            self.log("enganxa: res a fer")
            self.avis_editor("Enganxat: res a canviar (el bloc coincideix "
                             "amb el model actual).")
            return
        if noves_trams is not None:
            errors = self._bloquejos_tempo_errors(cand_tp)
            if errors:
                self.avis_editor(
                    "Enganxa: bloquejat el canvi de " + ", ".join(errors)
                    + ". No s'ha enganxat res.")
                return
        self._undo_marca()
        if noves_trams is not None and cand_tp:
            if not self.aplica_tempo_trams(cand_tp):
                self._undo_commit()
                return
        self.acords = cand_ac
        if noves_seccions is not None:
            self.seccions = cand_sec
        self._normalitza_cobertura()
        self._undo_commit()
        self.timeline.set_data(self.acords, self.seccions)
        try:
            self._desa_i_regenera()
            if sections:
                self._regenera_abc_des_de_totes_les_seccions("enganxat")
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
            QMessageBox.warning(self, "Visor", f"No s'ha pogut enganxar:\n{e}")
        self._selecciona_bloc_enganxat(T, chords, sections, trams=trams_buf,
                                       tol=pipeline.MIN_GAP_TEMPS)
        self.log(f"enganxat a {T:.3f}s (sobreescrivint): {len(chords)} "
                 f"acord(s), {len(sections)} secció(ns), "
                 f"{len(trams_buf)} tram(s) de tempo/compàs")

    def _bloc_sobre_acords(self, acords, bloc, llargada, T, durada, rel):
        """Delega la sobreescriptura del bloc d'acords a `pipeline`."""
        return pipeline.bloc_sobre_acords(acords, bloc, llargada, T, durada, rel)

    def _bloc_sobre_trams(self, trams, bloc, llargada, T, durada):
        """Delega la sobreescriptura del bloc de trams a `tempo_map`."""
        return tempo_map.bloc_sobre_trams(trams, bloc, llargada, T, durada)

    def _bloc_sobre_seccions(self, seccions, bloc, llargada, T, durada, rel):
        """Delega la sobreescriptura del bloc de seccions a `pipeline`."""
        return pipeline.bloc_sobre_seccions(seccions, bloc, llargada, T, durada, rel)

    def _selecciona_bloc_enganxat(self, T, chords, sections, trams=None,
                                  tol=pipeline.MIN_GAP_TEMPS):
        """Deixa seleccionat el bloc acabat d'enganxar (acords, seccions i trams)."""
        keys = set()
        for (r, _n) in chords:
            t = T + float(r)
            for i, a in enumerate(self.acords):
                if abs(float(a[0]) - t) <= tol:
                    keys.add(("chord", i))
                    break
        for (ri, _rf, _l, _f) in sections:
            ini = T + float(ri)
            for i, s in enumerate(self.seccions):
                if abs(float(s[0]) - ini) <= tol:
                    keys.add(("section", i))
                    break
        for (r, _rfi, _b, _n, _d) in (trams or []):
            t = T + float(r)
            for i, tr in enumerate(self.tempo_trams or []):
                if abs(float(tr[0]) - t) <= tol:
                    keys.add(("tempo", i))
                    break
        if keys and hasattr(self, "timeline"):
            self.timeline.select_multi(keys)

    def _on_section_moved(self, idx, ini, fi):
        # Només sincronitzem el model/llista; el desat va al release
        # (`_on_edit_finished`), igual que als acords. Abans es reescrivia
        # l'ABC a cada `mouseMove` (disc i log per píxel).
        self._undo_marca()
        self._sync_timeline_seccions()
        self.log(f"secció {idx} moguda ({ini:.3f}-{fi:.3f})")

    def _on_section_renamed(self, idx, lletra, familia):
        self._undo_marca()
        self._sync_timeline_seccions()
        self._undo_commit()
        try:
            self._regenera_abc_des_de_totes_les_seccions(
                f"secció {idx} reanomenada: {lletra}")
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
            QMessageBox.warning(self, "Visor", f"No s'ha pogut regenerar:\n{e}")
        self._refresca_post_edicio("section", idx)

    def _clips_per_renombrar(self, kind=None):
        """(kind, índexs) del TIPUS indicat (o ACTIU) dins la selecció.

        Amb selecció **mixta** (acords + seccions) es renombren NOMÉS els del
        tipus indicat/actiu (opció acordada): dins un full de càlcul tampoc no
        es barreja en una sola acció el contingut de files de tipus diferent.
        Els **trams de BPM/compàs** no tenen renom en bloc (el contingut és
        numèric): es retorna `(None, [])` i el despatx obre el diàleg del tram.
        """
        keys = self.timeline.selected_keys()
        if not keys:
            return None, []
        akind = kind or getattr(self.timeline, "_sel", ("", -1))[0]
        if akind not in ("chord", "section"):
            return None, []
        kinds = {k for (k, _i) in keys}
        if akind not in kinds:
            if len(kinds) != 1:
                return None, []
            akind = next(iter(kinds))
            if akind not in ("chord", "section"):
                return None, []
        n = len(self.acords if akind == "chord" else self.seccions)
        idxs = sorted({i for (k, i) in keys if k == akind and 0 <= i < n})
        return akind, idxs

    def renomena_seleccio(self, kind=None):
        """Reanomena EN BLOC la selecció del **tipus actiu** (acords O seccions).

        Amb selecció mixta es renombren només els del tipus actiu (opció A).
        Tot en una sola operació de desfer; al final queda seleccionat el bloc.
        `kind` permet al despatx únic forçar el carril (i impedeix que un índex
        de tempo acabe renombrant seccions).
        """
        kind, idxs = self._clips_per_renombrar(kind)
        if not idxs:
            self.log("reanomena en bloc: no hi ha res seleccionat")
            return False
        if kind == "chord":
            text, ok = QInputDialog.getText(
                self, "Reanomena acords",
                f"Nom nou per a {len(idxs)} acord(s):",
                text=nom_acord(self.acords[idxs[0]]))
            if not ok:
                return False
            return self._renomena_acords(idxs, text)
        text, ok = QInputDialog.getText(
            self, "Reanomena seccions",
            f"Lletra nova per a {len(idxs)} secció(ns):",
            text=self.seccions[idxs[0]][2])
        if not ok:
            return False
        return self._renomena_seccions(idxs, text)

    def _renomena_acords(self, idxs, nom):
        """Reanomena els acords `idxs` a `nom` delegant a `pipeline`."""
        try:
            cand, nom_net = pipeline.renomena_acords_model(
                self.acords, idxs, nom, self._durada_wav())
        except ValueError as e:
            self.log(f"reanomena acords: {e}")
            return False
        if cand is None:
            self.log("reanomena acords: res a fer (nom o selecció buits)")
            return False
        idxs = sorted({i for i in idxs if 0 <= i < len(self.acords)})
        self._undo_marca()
        self.acords = cand
        self._undo_commit()
        self._sincronitza_vista()
        try:
            self._desa_i_regenera()
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
        self.timeline.select_multi({("chord", i) for i in idxs})
        self.log(f"reanomenats {len(idxs)} acord(s) → {nom_net}")
        return True

    def _renomena_seccions(self, idxs, lletra):
        """Reanomena les seccions `idxs` delegant a `pipeline`."""
        try:
            cand, lletra_net = pipeline.renomena_seccions_model(
                self.seccions, idxs, lletra, self._durada_wav())
        except ValueError as e:
            self.log(f"reanomena seccions: {e}")
            return False
        if cand is None:
            self.log("reanomena seccions: res a fer")
            return False
        idxs = sorted({i for i in idxs if 0 <= i < len(self.seccions)})
        self._undo_marca()
        self.seccions = cand
        self._undo_commit()
        self._sincronitza_vista()
        try:
            self._regenera_abc_des_de_totes_les_seccions("bloc reanomenat")
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
        self.timeline.select_multi({("section", i) for i in idxs})
        self.log(f"reanomenades {len(idxs)} secció(ns) → {lletra_net}")
        return True

    def troba_i_reemplaca(self, camp, troba, reemplaca):
        """Substitueix TOTES les aparicions EXACTES delegant a `pipeline`."""
        troba = str(troba or "").strip()
        reemplaca = str(reemplaca or "").strip()
        if not troba or not reemplaca:
            return 0
        if camp == "estructura":
            cand, n, etq = pipeline.substitueix_en_model(
                self.seccions, "estructura", troba, reemplaca,
                self._durada_wav())
            if not n:
                return 0
            self._undo_marca()
            self.seccions = cand
            self._undo_commit()
            self._sincronitza_vista()
            try:
                self._regenera_abc_des_de_totes_les_seccions(
                    f"substitució estructura: {troba}→{etq}")
            except Exception as e:  # noqa: BLE001
                self.log(f"ERROR: {e}")
            self.log(f"substitució estructura: «{troba}» → «{etq}» ({n})")
            return n
        cand, n, nou = pipeline.substitueix_en_model(
            self.acords, "acords", troba, reemplaca, self._durada_wav())
        if not n:
            return 0
        self._undo_marca()
        self.acords = cand
        self._undo_commit()
        self._sincronitza_vista()
        try:
            self._desa_i_regenera()
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
        self.log(f"substitució acords: «{troba}» → «{nou}» ({n})")
        return n

    def _grid_target(self, t, grid, durada):
        """Instant de graella més proper per a un inici (mapa o BPM constant)."""
        t = float(t)
        d = graella.DIVISIONS.get(grid)
        if d is None:
            return t
        mapa = getattr(self, "tempo_map", None)
        if mapa is not None:
            if d[0] == "bars":
                return mapa.snap(t, ("bars", int(d[1])))
            _num, den = mapa.signatura(t)
            frac = float(d[1]) * (float(den) / 4.0)
            return mapa.snap(t, ("beat", frac))
        step = graella.divisio_segons(grid, self.bpm, self.tempo_fix,
                                      self.bpb, getattr(self, "beat_type", 4))
        if step <= 0:
            return t
        off = float(0.0)
        return max(0.0, off + round((t - off) / step) * step)

    def quantitza(self, abast="tot", grid_acords="compas1",
                  grid_estructura="compas4"):
        """Quantitza els INICIS dels clips del model (no el cru).

        `abast`: `"tot"` · `"seleccio"` · `"acords"` · `"estructura"`.
        Cada tipus usa la seua graella. Els clips no seleccionats no es mouen.
        Una sola operació de desfer; no toca BPM, compàs, offset ni el cru.
        Retorna quants clips (acords + seccions) ha canviat.
        """
        if not self.tempo_fix:
            self.log("quantitza: cal el mode BPM · compàs (graella musical)")
            return 0
        durada = float(self.audio["durada"])
        sel = set(self.timeline.selected_keys())
        if abast == "seleccio":
            ac_sel = {i for (k, i) in sel if k == "chord"}
            es_sel = {i for (k, i) in sel if k == "section"}
            if not ac_sel and not es_sel:
                self.log("quantitza: no hi ha cap clip seleccionat")
                return 0
        elif abast == "acords":
            ac_sel, es_sel = set(range(len(self.acords))), set()
        elif abast == "estructura":
            ac_sel, es_sel = set(), set(range(len(self.seccions)))
        else:
            ac_sel = set(range(len(self.acords)))
            es_sel = set(range(len(self.seccions)))

        canvi_ac = False
        canvi_sec = False
        nous_ac = list(self.acords)
        noves_sec = list(self.seccions)

        if ac_sel and self.acords:
            starts = [
                self._grid_target(c.ini, grid_acords, durada)
                if i in ac_sel else float(c.ini)
                for i, c in enumerate(self.acords)
            ]
            base = [(float(c.ini), float(c.fi), tuple(c.payload))
                    for c in self.acords]
            res = graella.quantitza_boundaries(
                base, starts, ac_sel, durada, log=self.log)
            nous_ac = pipeline.normalitza_clips(
                [pipeline.Clip(*c) for c in res], durada,
                pipeline.FORAT_ACORD, arrodoneix=True, deriva_fi=True,
                log=self.log)
            if not nous_ac:
                nous_ac = list(self.acords)
            try:
                nous_ac = self._valida_canvis_acords(nous_ac)
            except ValueError as e:
                self.log(f"quantitza: acords no vàlids ({e})")
                return 0
            canvi_ac = nous_ac != self.acords

        if es_sel and self.seccions:
            starts = [
                self._grid_target(float(s[0]), grid_estructura, durada)
                if i in es_sel else float(s[0])
                for i, s in enumerate(self.seccions)
            ]
            base = [(float(s[0]), float(s[1]),
                     (str(s[2]), str(s[3]))) for s in self.seccions]
            res = graella.quantitza_boundaries(
                base, starts, es_sel, durada, log=self.log)
            clips = pipeline.normalitza_clips(
                [pipeline.Clip(*c) for c in res], durada,
                pipeline.FORAT_SECCIO, log=self.log)
            noves_sec = pipeline.seccions_de_clips(clips)
            try:
                noves_sec = self._valida_canvis_seccions(noves_sec)
            except ValueError as e:
                self.log(f"quantitza: estructura no vàlida ({e})")
                return 0
            canvi_sec = noves_sec != self.seccions

        if not canvi_ac and not canvi_sec:
            self.log("quantitza: sense canvis (ja estava a la graella)")
            return 0

        self._undo_marca()
        if canvi_ac:
            self.acords = nous_ac
        if canvi_sec:
            self.seccions = noves_sec
        self._undo_commit()
        # Després de reconstruir el model, el `set_data` buida la selecció i
        # l'editor. Es recupera el clip que s'estava editant (si encara hi és)
        # perquè l'editor mostre el temps NOU, no el vell.
        ed = (getattr(self, "_ed_kind", None), getattr(self, "_ed_idx", -1))
        self.timeline.set_data(self.acords, self.seccions)
        try:
            if canvi_ac:
                self._desa_i_regenera()
            if canvi_sec:
                self._regenera_abc_des_de_totes_les_seccions("quantitza")
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
        self._omple_llista_ac()
        self._actualitza_llista_abc()
        if ed[0] in ("chord", "section") and self._index_valid(ed[0], ed[1]):
            self.timeline.select_clip(ed[0], ed[1])
        n = (len(self.acords) if canvi_ac else 0) + (
            len(self.seccions) if canvi_sec else 0)
        self.log(f"quantitza: {n} clip(s) (abast «{abast}», "
                 f"acords {grid_acords}, estructura {grid_estructura})")
        return n

    def _on_section_edit_requested(self, idx):
        # Doble-clic al SectionItem -> franja EDITOR (sense finestra emergent).
        if idx < 0 or idx >= len(self.seccions):
            return
        self._focus_editor("section", idx)

    # navegació
    def _salta_des_grafic_bpm(self, t):
        """Clic/arrossegament al gràfic de BPM: salta al temps exacte."""
        self.ves_a(t)
        self.grafic_bpm.set_position(self.pos)

    def ves_a(self, t):
        # Cerca PROGRAMÀTICA (barra lliscant, llistes): posició EXACTA.
        # El snap del cursor s'aplica als clics DIRECTES al timeline.
        self.pos = max(0.0, min(float(t), self.audio["durada"]))
        self.timeline.set_position(self.pos, emit=False, snap=False)
        self.lliscador.setValue(int(self.pos * 100))
        self._actualitza_temps()
        if self.sona:
            self._atura_proc()
            self._engega_des_de(self.pos)

    def _on_clip_selected(self, kind, index):
        """Click a un clip del timeline -> sincronitza la llista + l'editor."""
        if not kind:
            # El timeline ha perdut la selecció (re-render, quantitza, undo…):
            # l'editor no pot quedar-se mostrant un clip vell.
            if hasattr(self, "llista_ac"):
                self.llista_ac.setCurrentRow(-1)
            if hasattr(self, "llista_ab"):
                self.llista_ab.setCurrentRow(-1)
            if hasattr(self, "llista_tempo"):
                self.llista_tempo.setCurrentCell(-1, -1)
            self._ed_kind, self._ed_idx = None, -1
            self._actualitza_editor()
            return
        if kind == "chord" and 0 <= index < self.llista_ac.count():
            self.llista_ac.setCurrentRow(index)
            self._centra_fila_llista(self.llista_ac, index)
        elif kind == "section" and 0 <= index < self.llista_ab.count():
            self.llista_ab.setCurrentRow(index)
            self._centra_fila_llista(self.llista_ab, index)
        elif kind == "tempo":
            # El clip de tempo/compàs també s'edita a la franja Editor (BPM +
            # compàs). Es buiden les altres llistes perquè no quede un
            # acord/secció ressaltat mentre la franja mostra el tempo.
            self.llista_ac.setCurrentRow(-1)
            self.llista_ab.setCurrentRow(-1)
            if hasattr(self, "llista_tempo"):
                self.llista_tempo.setCurrentCell(int(index), 0)
                self._centra_fila_llista(self.llista_tempo, int(index))
            self._ed_kind, self._ed_idx = "tempo", int(index)
            self._actualitza_editor()
            return
        self._ed_kind, self._ed_idx = kind, index
        self._actualitza_editor()

    def _refresca_post_edicio(self, kind, idx):
        """Manté el clip editat SELECCIONAT i refresca les llistes a l'instant.

        Com un DAW: editar/renombrar no ha de perdre la selecció ni deixar la
        llista vella fins a tocar una altra cosa. Regla d'or #11: mateix tracte
        per a acords i seccions."""
        self._omple_llista_ac()
        self._actualitza_llista_abc()
        if hasattr(self, "timeline") and 0 <= idx:
            self.timeline.select_multi({(kind, idx)})


    def _secs_a_cb(self, t):
        """Segons → compàs.temps[.fusa] segons el MAPA de tempo vigent."""
        mapa = getattr(self, "tempo_map", None)
        if mapa is not None:
            c, b, sub = mapa.pos(float(t))
            return f"{c}.{b}" if sub == 1 else f"{c}.{b}.{sub}"
        return _secs_a_cb_ui(t, self.bpm, self.bpb,
                             getattr(self, "beat_type", 4))

    def _cb_a_secs(self, text):
        """compàs.temps[.fusa] → segons segons el MAPA de tempo vigent."""
        m = re.match(r"\s*(-?\d+)\s*[.,]\s*(\d+)"
                     r"(?:\s*[.,]\s*(\d+))?\s*$", str(text))
        if not m:
            return None
        c, b = int(m.group(1)), int(m.group(2))
        sub = int(m.group(3)) if m.group(3) else 1
        sub = max(1, min(8, sub))
        mapa = getattr(self, "tempo_map", None)
        if mapa is not None:
            t = mapa.t_de_pos(c, b)
            if sub > 1:
                _bar_s, beat_s, _sub_s = mapa.durations(t)
                t += (sub - 1) / 8.0 * beat_s
            return max(0.0, float(t))
        return _cb_a_secs_ui(text, self.bpm, self.bpb,
                             getattr(self, "beat_type", 4))


    def _ajusta_bpm_compas(self):
        """Obre el diàleg de tram de tempo del clip seleccionat."""
        kind, idx = getattr(self, "_ed_kind", None), getattr(self, "_ed_idx", -1)
        if kind != "tempo" or not (0 <= idx < len(self.tempo_trams or [])):
            idx = self.tempo_objectiu()
        trams = list(self.tempo_trams or [])
        if not (0 <= idx < len(trams)):
            self.avis_editor("Ajusta: selecciona un clip de tempo.")
            return False
        return bool(self._on_tempo_edit(idx))


    def _mou_frontera_ui(self, trams, idx_frontera, t, durada,
                         ref_idx=None):
        """Mou una frontera des de la franja Editor (re-tempo §13.6).

        `idx_frontera` és el tram de la DRETA. `ref_idx` és el clip seleccionat
        que servix de referència: si no es passa, s'usa el clip de la dreta.
        Retorna el mapa nou o `None` si no es pot (amb avís). Si el punter
        demanava un instant impossible, s'aplica el més a prop i s'avisa.
        """
        avisos = []
        ref_base = self.referencia_tempo_base(
            idx_frontera if ref_idx is None else ref_idx)
        try:
            nous = tempo_map.mou_frontera_retempo(
                trams, int(idx_frontera), float(t), durada,
                beats_qm=None, permissiu=True,
                ref_base=ref_base,
                avisos=avisos,
                beat_factor=self.beat_factor(),
                permet_ultim_fraccionari=True)
        except ValueError as e:
            self.avis_editor(f"Frontera: {e}")
            return None
        for avis in avisos:
            self.avis_editor(f"Frontera: {avis}")
        real = float(nous[int(idx_frontera)][0])
        if abs(real - float(t)) > 1e-3:
            self.avis_editor(
                f"La frontera s'ha ajustat a {real:.3f} s "
                "(no pot passar del veí).")
        return nous




    def _valida_canvis_seccions(self, items):
        """Delega la validació d'estructura a `pipeline`."""
        return pipeline.valida_canvis_seccions(items, self._durada_wav())

    # Durada mínima d'una secció en moure'n una vora (evita seccions nul·les).
    MIN_SECCIO_S = 0.001

    # Durada mínima d'un acord en partir-lo (regla d'or #11; mirall de la secció).
    MIN_ACORD_S = 0.001

    def _contiguitat_seccions(self, items, idx):
        """Delega el manteniment de la contigüitat (#2) a `pipeline`."""
        return pipeline.contiguitat_seccions(items, idx, self.MIN_SECCIO_S)

    def mou_seccio(self, idx, ini, fi):
        """Mou/redimensiona la secció `idx` a (`ini`,`fi`) mantenint la contigüitat.

        Camí CANÒNIC del moviment de seccions (editor): el veí anterior
        estén/arronsa el seu `fi` fins al nou inici, i el següent fa el mateix
        amb el seu `ini`. Sense això quedava un forat intern que l'app acceptava
        (la suma de durades ja no quadrava amb la WAV).

        NO fa undo ni desa: els qui criden (bridge/editor) ja ho fan, com la
        resta de mutacions del model. Retorna `False` si l'índex no existeix.
        """
        if not (0 <= idx < len(self.seccions)):
            return False
        ini, fi = float(ini), float(fi)
        # Un «moviment» a les MATEIXES coordenades és un no-op LEGÍTIM (ubicar la
        # secció on ja és no és cap error) i es resol abans del guard de la
        # secció única: si no, una crida d'identitat rebria un error que no toca
        # (trobat per OC-13, 18-10-2026).
        actual = self.seccions[idx]
        if (abs(ini - float(actual[0])) <= 1e-6
                and abs(fi - float(actual[1])) <= 1e-6):
            return True
        # Amb una sola secció no hi ha res a moure: ha de cobrir tota la WAV
        # (regla d'or #4). Abans s'aplicava el canvi i el normalitzador de
        # cobertura el desfeia en silenci — l'usuari/agent veia "OK" i res no
        # canviava.
        if len(self.seccions) <= 1:
            raise ValueError(
                "És l'única secció: ha de cobrir tota la WAV (regla #4) i no "
                "es pot moure. Parteix-la primer si vols editar-ne un tros.")
        nova = list(self.seccions)
        _i, _f, L, F = nova[idx]
        nova[idx] = (ini, fi, L, F)
        nova = self._contiguitat_seccions(nova, idx)
        self.seccions = self._normalitza_seccions(nova)
        self._normalitza_cobertura()
        if hasattr(self, "timeline"):
            self.timeline.set_data(self.acords, self.seccions)
        if hasattr(self, "llista_ab"):
            self._actualitza_llista_abc()
        return True

    def _normalitza_seccions(self, items=None):
        items = self.seccions if items is None else items
        ordenats = self._valida_canvis_seccions(items)
        if isinstance(items, list):
            self.seccions = ordenats
        return ordenats


    def _afegeix_seccio(self, ini, fi, lletra=None, fam=None):
        ini = float(ini)
        fi = float(fi)
        if fi <= ini:
            fi = ini + 1.0
        if fam is None:
            fam = str(lletra or "A").strip() or "A"
        if lletra is None:
            lletra = fam
        item = (ini, fi, str(lletra).strip() or "A", str(fam).strip() or "A")
        self.seccions = self._normalitza_seccions(self.seccions + [item])
        # Regla #4: la secció nova no pot deixar la resta de la cançó sense
        # etiqueta. Els forats es tapen amb «-» (el forat explícit), també si
        # el carril venia buit (llavors queden «-» | secció | «-»).
        self._normalitza_cobertura()
        if hasattr(self, "llista_ab"):
            self._actualitza_llista_abc()
        # Paritat #11 amb `_afegeix_acord`: la primitiva també refresca la vista.
        self._sincronitza_vista()
        return True

    def parteix_acord(self, idx, t, nom=None):
        """Parteix l'acord `idx` pel temps `t` (regla d'or #11).

        Mirall de `parteix_seccio`: l'acord de l'esquerra conserva el nom i acaba
        a `t`; el clip NOU (a la dreta) comença a `t` amb el nom triat (per
        defecte, el MATEIX). Retorna l'índex del clip nou, o `False` si `t` no
        cau a dins. L'ÚLTIM acord també es pot partir (acaba a la WAV).
        """
        if not (0 <= idx < len(self.acords)):
            return False
        t = float(t)
        t0 = float(self.acords[idx][0])
        # L'últim clip acaba a la WAV (regla d'or #4) i TAMBÉ es pot partir:
        # la meitat dreta queda fins al final (paritat #11 amb estructura).
        fi = float(self.acords[idx].fi)
        if not (t0 + self.MIN_ACORD_S <= t <= fi - self.MIN_ACORD_S):
            self.log(f"partir: {t:.3f}s no cau dins l'acord "
                     f"{nom_acord(self.acords[idx])} ({t0:.3f}s–{fi:.3f}s)")
            return False
        self._undo_marca()
        if nom is None:
            nom = nom_acord(self.acords[idx])
        try:
            nova = pipeline.parteix_clips(
                self.acords, idx, t, nou_payload=(nom, f"{t:.9f}"))
            self.acords = self._normalitza_acords(nova)
        except ValueError as e:
            self.log(f"partir: canvi invalid ({e})")
            return False
        finally:
            self._undo_commit()
        if hasattr(self, "timeline"):
            self.timeline.set_data(self.acords, self.seccions)
        self._omple_llista_ac()
        return idx + 1

    def parteix_per_la_meitat(self, kind, idx):
        """Parteix el clip `idx` just pel MIG (dues meitats iguals).

        `kind`: "chord", "section" o "tempo" (regla d'or #11: la mateixa eina
        per a les TRES pistes). El punt de tall és el centre exacte del clip /
        tram, de manera que totes dues meitats queden amb la mateixa durada.
        Retorna l'índex del clip NOU, o `False` si no es pot (clip inexistent o
        meitat massa curta).
        """
        if kind == "tempo":
            return self._parteix_tram_per_la_meitat(idx)
        if kind == "chord":
            if not (0 <= idx < len(self.acords)):
                return False
            c = self.acords[idx]
            t = (float(c.ini) + float(c.fi)) / 2.0
        else:
            if not (0 <= idx < len(self.seccions)):
                return False
            ini, fi = self.seccions[idx][0], self.seccions[idx][1]
            t = (float(ini) + float(fi)) / 2.0
        nou = (self.parteix_acord(idx, t) if kind == "chord"
               else self.parteix_seccio(idx, t))
        if not nou:
            self.log(f"partir per la meitat: {t:.3f}s no serveix pel clip "
                     f"{idx} ({kind})")
            return False
        nom = "acord" if kind == "chord" else "secció"
        try:
            if kind == "chord":
                self._desa_i_regenera()
            else:
                self._regenera_abc_des_de_totes_les_seccions(
                    f"secció partida per la meitat a {t:.3f}s")
            self.log(f"partit per la meitat el {nom} {idx} a {t:.3f}s")
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
            QMessageBox.warning(self, "Visor", f"No s'ha pogut desar:\n{e}")
        return nou

    # --- Partir a la selecció A–B (2026-10-20) -----------------------------
    def _loop_vals(self):
        """Rang A–B del loop si és vàlid (A<B i dins la WAV), o `None`."""
        a = getattr(self, "loop_a", None)
        b = getattr(self, "loop_b", None)
        if a is None or b is None:
            return None
        a, b = sorted((float(a), float(b)))
        durada = self._durada_wav()
        if b - a <= 1e-6 or a >= durada - 1e-6:
            return None
        return (max(0.0, a), min(b, durada))

    def _talls_del_loop(self, ini, fi, minim):
        """Punts de tall del loop que cauen DINS `[ini, fi]`, amb marge.

        A i B només parteixen si són **estrictament interiors** al clip (amb
        `minim` de marge a cada vora): una frontera que ja coincideix amb la
        vora no és cap tall.
        """
        loop = self._loop_vals()
        if loop is None:
            return None
        talls = [t for t in loop
                 if float(ini) + minim < t < float(fi) - minim]
        return sorted(set(round(t, 9) for t in talls))

    def _sel_despres_dels_talls(self, idx, talls):
        """Tros a seleccionar: el que comença a A, o el que acaba a B."""
        loop = self._loop_vals()
        if loop is not None and talls and abs(talls[0] - loop[0]) < 1e-6:
            return idx + 1
        return idx

    def parteix_a_loop(self, kind, idx):
        """**Parteix** el clip `idx` pels punts A i B del loop (un sol desfer).

        És el «parteix aquí» fet **als dos llocs alhora**: cada frontera del
        loop (A i B) que caiga **dins** del clip seleccionat hi deixa un tall
        nou, de manera que el clip queda en dos o tres trossos amb el MATEIX
        nom (④ acords · ⑤ estructura · ③ BPM/compàs). El tros que va d'A a B
        queda **seleccionat**. Si A i B cauen fora del clip, no es parteix res
        i s'avisa. Tot va en una sola operació de desfer.

        Retorna `True` si s'ha aplicat cap tall.
        """
        loop = self._loop_vals()
        if loop is None:
            self.avis_editor("Parteix a A–B: no hi ha cap loop A–B marcat.")
            return False
        if kind == "chord":
            return self._parteix_chord_a_loop(idx)
        if kind == "section":
            return self._parteix_seccio_a_loop(idx)
        if kind == "tempo":
            return self._parteix_tram_a_loop(idx)
        return False

    def _parteix_chord_a_loop(self, idx):
        items = list(self.acords)
        if not (0 <= idx < len(items)):
            return False
        ini, fi = float(items[idx].ini), float(items[idx].fi)
        talls = self._talls_del_loop(ini, fi, self.MIN_ACORD_S)
        if not talls:
            self.avis_editor(
                f"Parteix a A–B: ni A ni B cauen dins de l'acord {idx + 1} "
                f"({ini:.2f}–{fi:.2f}s); no hi ha res a partir.")
            return False
        nom = nom_acord(items[idx])
        i = idx
        try:
            for t in talls:
                items = pipeline.parteix_clips(
                    items, i, t, nou_payload=(nom, f"{t:.9f}"))
                i += 1
            items = self._normalitza_acords(items)
        except ValueError as e:
            self.avis_editor(f"Parteix a A–B: {e}")
            return False
        self._undo_marca()
        self.acords = items
        self._undo_commit()
        self._desa_i_regenera()
        sel = min(self._sel_despres_dels_talls(idx, talls),
                  len(self.acords) - 1)
        self._refresca_post_edicio("chord", sel)
        self.log(f"partit a A–B: acord {idx + 1} ({nom}) pels talls "
                 f"{', '.join(f'{t:.3f}s' for t in talls)}")
        return True

    def _parteix_seccio_a_loop(self, idx):
        items = list(self.seccions)
        if not (0 <= idx < len(items)):
            return False
        ini, fi = float(items[idx][0]), float(items[idx][1])
        talls = self._talls_del_loop(ini, fi, self.MIN_SECCIO_S)
        if not talls:
            self.avis_editor(
                f"Parteix a A–B: ni A ni B cauen dins de la secció "
                f"{items[idx][2]} ({ini:.2f}–{fi:.2f}s); no hi ha res a "
                "partir.")
            return False
        L, F = items[idx][2], items[idx][3]
        i = idx
        try:
            clips = pipeline.clips_de_seccions(self.seccions)
            for t in talls:
                clips = pipeline.parteix_clips(
                    clips, i, t, nou_payload=(L, F),
                    marge=self.MIN_SECCIO_S, etiqueta="secció")
                i += 1
            items = self._normalitza_seccions(
                pipeline.seccions_de_clips(clips))
        except ValueError as e:
            self.avis_editor(f"Parteix a A–B: {e}")
            return False
        self._undo_marca()
        self.seccions = items
        self._undo_commit()
        try:
            self._regenera_abc_des_de_totes_les_seccions("partit a A–B")
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
            self.avis_editor(f"Parteix a A–B: no s'ha pogut desar ({e})")
        sel = min(self._sel_despres_dels_talls(idx, talls),
                  len(self.seccions) - 1)
        self._refresca_post_edicio("section", sel)
        self.log(f"partida a A–B: secció {L} pels talls "
                 f"{', '.join(f'{t:.3f}s' for t in talls)}")
        return True

    def _parteix_tram_a_loop(self, idx):
        trams = list(self.tempo_trams or [])
        if not (0 <= idx < len(trams)):
            return False
        ini, fi = float(trams[idx][0]), float(trams[idx][1])
        loop = self._loop_vals() or (None, None)
        # ③: només es pot tallar en una **línia de compàs**; `parteix_a_compas`
        # imanta-hi el punt (el gest d'arrossegar ja ho fa igual).
        cands = [t for t in loop if t is not None and ini < t < fi]
        if not cands:
            self.avis_editor(
                f"Parteix a A–B: ni A ni B cauen dins del tram {idx + 1} "
                f"({ini:.2f}–{fi:.2f}s); no hi ha res a partir.")
            return False
        orig_trams = list(trams)
        qm = bool(self._beats_per_validacio())
        talls = []
        err = None
        for t in sorted(cands):
            if qm:
                nous = self._parteix_tempo_nou(t, trams=trams)
                if nous is None:
                    if getattr(self, "_tall_qm_cancelat", False):
                        return False
                    err = err or ValueError(
                        "el tall QM no ha pogut crear una frontera")
                    continue
                if len(nous) <= len(trams):
                    err = err or ValueError(
                        "el tall QM no ha pogut crear una frontera")
                    continue
                trams = nous
                tall = t
            else:
                try:
                    trams = tempo_map.parteix_tram_marcador(
                        trams, t, self._durada_wav(), beats_qm=None,
                        permet_ultim_fraccionari=True)
                    tall = t
                except ValueError as e:
                    # Normalment vol dir que A i B s'imanten al MATEIX
                    # compàs (el segon tall ja és una frontera): es descarta.
                    err = e
                    continue
            if talls and abs(tall - talls[-1]) <= 1e-6:
                continue
            talls.append(tall)
        if not talls:
            self.avis_editor(f"Parteix a A–B (compàs): {err}")
            return False
        if not qm:
            trams = mapa_tempo.reenganxa_metadades(orig_trams, trams)
        self._undo_marca()
        ok = bool(self.aplica_tempo_trams(trams))
        self._undo_commit()
        if ok:
            self._reprén_tall_qm()
        else:
            self._cancel·la_tall_qm()
        if not ok:
            return False
        sel = min(self._sel_despres_dels_talls(idx, talls),
                  len(self.tempo_trams) - 1)
        if hasattr(self, "timeline"):
            self.timeline.select_multi({("tempo", sel)})
        nota = ""
        if any(abs(t - c) > 1e-6 for t, c in zip(talls, sorted(cands))):
            nota = " (imantat a la línia de compàs)"
        self.log(f"partit a A–B: tram {idx + 1} pels talls "
                 f"{', '.join(f'{t:.3f}s' for t in talls)}{nota}")
        return True

    def _parteix_tram_per_la_meitat(self, idx):
        """«Partir per la meitat» d'un tram de BPM/compàs (③).

        El tall es fa al centre del clip; els dos clips resultants han de
        complir el contracte de beats sencers. Una sola operació de desfer.
        """
        trams = list(self.tempo_trams or [])
        if not (0 <= idx < len(trams)):
            return False
        ini, fi = float(trams[idx][0]), float(trams[idx][1])
        t = (ini + fi) / 2.0
        if self._beats_per_validacio():
            nous = self._parteix_tempo_nou(t, trams=trams)
            if nous is None:
                if getattr(self, "_tall_qm_cancelat", False):
                    return False
                self.avis_editor(
                    "Partir tempo: no hi ha cap combinació QM aplicable.")
                return False
        else:
            try:
                nous = tempo_map.parteix_tram_marcador(
                    trams, t, self._durada_wav(), beats_qm=None,
                    permet_ultim_fraccionari=True)
            except ValueError as e:
                self.log(f"partir per la meitat: {e}")
                self.avis_editor(f"Partir tempo: {e}")
                return False
            nous = mapa_tempo.reenganxa_metadades(trams, nous)
        self._undo_marca()
        ok = bool(self.aplica_tempo_trams(nous))
        self._undo_commit()
        if ok:
            self._reprén_tall_qm()
            self.log(f"partit per la meitat el tram de BPM/compàs {idx} a "
                     f"{t:.3f}s")
            return idx + 1
        self._cancel·la_tall_qm()
        return False

    def _parteix_acord_dialog(self, idx, t=None):
        """Parteix l'acord `idx` pel punt del clic (o el cursor), preguntant el nom.

        Decisió 2026-10-19: des del menú contextual mana el **punt del clic**
        (amb snap si està actiu); si no és vàlid, es fa servir el cursor. El
        menú principal hi passa el cursor. Regla #11: mateix criteri que les
        seccions i el tempo.
        """
        if not (0 <= idx < len(self.acords)):
            return False
        t0 = float(self.acords[idx][0])
        nom = nom_acord(self.acords[idx])
        fi = float(self.acords[idx].fi)
        tall = self._punt_de_tall(t, t0, fi, self.MIN_ACORD_S, nom)
        if tall is None:
            QMessageBox.information(
                self, "Parteix l'acord",
                f"Cal un punt DINS l'acord «{nom}» ({t0:.3f}–{fi:.3f} s), "
                "amb marge a les vores. Amb el snap actiu, pot caure a la vora.")
            return False
        nou, ok = QInputDialog.getText(
            self, "Parteix l'acord",
            f"Parteix «{nom}» a {tall:.3f} s.\nNom de la part nova:",
            text=nom)
        if not ok:
            return False
        if not self.parteix_acord(idx, tall, nou):
            return False
        try:
            self._desa_i_regenera()
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
            QMessageBox.warning(self, "Visor", f"No s'ha pogut desar:\n{e}")
        return True

    def parteix_seccio(self, idx, t, lletra=None, fam=None):
        """Parteix la secció `idx` pel temps `t` (A2).

        En un model SATURAT —les seccions cobreixen tota la WAV, regla d'or #4—
        no hi ha cap forat on afegir-ne una de nova: «afegir» una secció vol dir
        **partir** la que hi ha. La meitat esquerra conserva lletra i família; la
        dreta rep la lletra nova (per defecte la MATEIXA: és la mateixa part
        musical, i el model admet lletres repetides).

        Retorna l'índex de la secció NOVA, o `False` si `t` no cau a dins (o si
        alguna de les dues meitats quedaria més curta que `MIN_SECCIO_S`).
        """
        if not (0 <= idx < len(self.seccions)):
            return False
        t = float(t)
        ini, fi, L, F = self.seccions[idx]
        ini, fi = float(ini), float(fi)
        if not (ini + self.MIN_SECCIO_S <= t <= fi - self.MIN_SECCIO_S):
            self.log(f"partir: {t:.3f}s no cau dins la secció {L} "
                     f"({ini:.3f}s–{fi:.3f}s)")
            return False
        L2 = (str(lletra).strip() if lletra else L) or L
        F2 = (str(fam).strip() if fam else (F or L2)) or L2
        self._undo_marca()
        try:
            nova = pipeline.seccions_de_clips(
                pipeline.parteix_clips(
                    pipeline.clips_de_seccions(self.seccions), idx, t,
                    nou_payload=(L2, F2), marge=self.MIN_SECCIO_S,
                    etiqueta="secció"))
            self.seccions = self._normalitza_seccions(nova)
        except ValueError as e:
            self.log(f"partir: canvi invalid ({e})")
            return False
        finally:
            self._undo_commit()
        self._sincronitza_vista()
        if hasattr(self, "llista_ab"):
            self._actualitza_llista_abc()
        return idx + 1

    def _parteix_seccio_dialog(self, idx, t=None):
        """Parteix la secció `idx` pel punt del clic (o el cursor), amb snap.

        Mateix criteri que els acords (#11 i decisió 2026-10-19): mana el punt
        del clic; si no és vàlid, el cursor.
        """
        if not (0 <= idx < len(self.seccions)):
            return False
        ini, fi, L, _F = self.seccions[idx]
        ini, fi = float(ini), float(fi)
        tall = self._punt_de_tall(t, ini, fi, self.MIN_SECCIO_S, L)
        if tall is None:
            QMessageBox.information(
                self, "Parteix la secció",
                f"Cal un punt DINS la secció «{L}» ({ini:.3f}–{fi:.3f} s), "
                "amb marge a les vores. Amb el snap actiu, pot caure a la vora.")
            return False
        nova, ok = QInputDialog.getText(
            self, "Parteix la secció",
            f"Parteix «{L}» a {tall:.3f} s.\nLletra de la part nova:",
            text=L)
        if not ok:
            return False
        if not self.parteix_seccio(idx, tall, nova):
            return False
        try:
            self._regenera_abc_des_de_totes_les_seccions(
                f"secció {L} partida a {tall:.3f}s")
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
            QMessageBox.warning(self, "Visor", f"No s'ha pogut regenerar:\n{e}")
        return True

    def fusiona_acord(self, idx, amb="seguent"):
        """Fusiona l'acord `idx` amb el veí (regla d'or #11).

        Mirall de `fusiona_seccio`: el clip que queda a l'esquerra conserva la
        seva harmonia. Retorna `True` si s'ha fet el canvi.
        """
        if not (0 <= idx < len(self.acords)):
            return False
        self._undo_marca()
        try:
            self.acords = self._normalitza_acords(
                pipeline.fusiona_clips(self.acords, idx, amb))
        except ValueError as e:
            self.log(f"fusiona acord: {e}")
            return False
        finally:
            self._undo_commit()
        if hasattr(self, "timeline"):
            self.timeline.set_data(self.acords, self.seccions)
        self._omple_llista_ac()
        try:
            self._desa_i_regenera()
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
        return True

    def fusiona_seccio(self, idx, amb="seguent"):
        """Fusiona la secció `idx` amb el veí (regla d'or #11).

        Mirall de `fusiona_acord`: el clip que queda a l'esquerra conserva lletra
        i família. Retorna `True` si s'ha fet el canvi.
        """
        if not (0 <= idx < len(self.seccions)):
            return False
        self._undo_marca()
        try:
            self.seccions = self._normalitza_seccions(
                pipeline.fusiona_seccions(self.seccions, idx, amb=amb))
        except ValueError as e:
            self.log(f"fusiona secció: {e}")
            return False
        finally:
            self._undo_commit()
        if hasattr(self, "timeline"):
            self.timeline.set_data(self.acords, self.seccions)
        self._actualitza_llista_abc()
        try:
            self._regenera_abc_des_de_totes_les_seccions(
                f"secció {idx} fusionada amb {amb}")
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR: {e}")
        return True

    def _elimina_seccio(self, idx):
        if idx < 0 or idx >= len(self.seccions):
            return False
        # Nucli únic `pipeline.elimina_seccio` (§6.4): mateix tracte que els
        # acords (#11); l'anterior s'estira i, sense anterior, hi va el «-».
        self.seccions = pipeline.elimina_seccio(
            self.seccions, idx, self._durada_wav())
        if hasattr(self, "llista_ab"):
            self._actualitza_llista_abc()
        return True


    def _menu_seccio(self, pos):
        """Botó dret a la LLISTA d'estructura (mateixa definició que el timeline)."""
        self._menu_de_llista("section", getattr(self, "llista_ab", None), pos)

    # ---- Llista de clips de tempo/compàs -------------------------------

    def _menu_tempo(self, pos):
        """Botó dret a la LLISTA de tempo (mateixa definició que el timeline)."""
        self._menu_de_llista("tempo", getattr(self, "llista_tempo", None), pos)

    def _regenera_posicions_musicals(self, msg):
        """Reescriu les **posicions musicals** derivades (compàs) de l'ABC.

        Decisió 2026-10-19: els segons són la font de veritat; canviar el BPM
        no mou cap acord ni secció. Però les columnes `compas_ini`/`compas_fi`
        de `estructura_ABC.csv` (i les etiquetes de la UI) sí que depenen del
        mapa de tempo i s'han de recalcular.
        """
        if not self.seccions:
            return False
        try:
            self._regenera_abc_des_de_totes_les_seccions(msg)
            return True
        except Exception as e:  # noqa: BLE001
            self.log(f"posicions musicals: ERROR ({e})")
            return False

    def _regenera_abc_des_de_totes_les_seccions(self, msg):
        sortida = self._carpeta_acords()
        os.makedirs(sortida, exist_ok=True)
        abc = os.path.join(sortida, "estructura_ABC.csv")
        pipeline.desa_abc_csv(abc, self.seccions, self.bpm, self.log,
                              lliure=not self.tempo_fix, bpb=self.bpb,
                              mapa=getattr(self, "tempo_map", None))
        self.canvis.emit()   # l'estructura ha canviat → el projecte queda «brut»
        self.log(f"ABC recalculat (només CSV): {msg}")

    def _salt_lliscador(self, v):
        self.ves_a(v / 100.0)

    # escolta
    def _engega_des_de(self, t):
        self._avis_audio_fet = False       # nou play → tornar a poder avisar
        self._atura_proc()
        # Clamp per seguretat (validació prèvia pot ser absent en alguns
        # camins; evitem índex negatiu o inici més enllà de les dades).
        t = max(0.0, min(float(t), float(self.audio["durada"])))
        # El PCM NO es pre-construieix aquí: el fil d'alimentació el genera
        # tros a tros (i, si hi ha loop, en fa la volta TOT SOL sense reiniciar
        # el reproductor → sense el tall a cada volta). El metrònom també es
        # mescla per tros, dins el feeder.
        if self.player is None:
            QMessageBox.information(self, "Reproducció",
                                    plataforma.missatge_sense_audio())
            return
        # AMB LOOP A/B ACTIU, el só arrenca SEMPRE a `loop_a` si el punt demanat
        # queda FORA del bucle: `_alimenta` hi salta tot sol. El cursor ha de
        # fer el MATEIX (vegeu `_alinea_cursor_loop`), o queden desalineats.
        t = self._alinea_cursor_loop(t)
        self.log(f"play des de {t:.3f}s amb {self.player}...")
        self.fitxer_err = os.path.join(OPENCODE_DIR, "visor_player.log")
        try:
            # Assegura que el directori temporal del projecte existeix
            try:
                os.makedirs(OPENCODE_DIR, exist_ok=True)
            except OSError as e:
                logging.getLogger("auto_chords").warning(
                    "no s'ha pogut crear el directori temporal %s: %s",
                    OPENCODE_DIR, e)
            with open(self.fitxer_err, "wb") as ferr:
                # Motor de reproducció: extern (Linux: paplay/aplay) o natiu
                # (mac/win: sounddevice/CoreAudio-MME). Vegeu app/audio_out.py.
                self.proc = audio_out.crea_motor(
                    self.player, self.player_args, self.audio["sr"], ferr)
                # L'escriptura va en fil propi: tant el pipe com el stream només
                # empassen al ritme del so i un write() sencer congelaria la GUI.
                sess = self._sess
                fil = threading.Thread(target=self._alimenta,
                                       args=(self.proc, t, sess),
                                       daemon=True)
                fil.start()
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR engegar {self.player}: {e}")
            QMessageBox.warning(self, "Visor",
                                f"No puc engegar el reproductor: {e}")
            self.proc = None
            return
        self.t0_mono = time.monotonic()
        self.t0_pos = t
        self.log(f"{self.player} pid={self.proc.pid} en marxa")

    # Durada del micro-fade anti-clic als extrems del loop (segons).
    FADE_LOOP_S = 0.004

    def _alimenta(self, proc, t_inici, sess):
        """Genera el PCM tros a tros i l'envia al reproductor.

        - **Sense reiniciar el reproductor**: si hi ha loop A/B actiu, en fa la
          VOLTA aquí mateix (dins el flux continu) → **no hi ha tall a cada
          volta** (abans es matava el reproductor i se n'engegava un altre).
        - El **guany** (volum/mute) i el **metrònom** s'apliquen per tros,
          llegint l'estat viu → es poden canviar sense reiniciar.
        - Als extrems del loop s'aplica un **micro-fade** (~4 ms) perquè la
          costura B→A no faci clic.
        """
        try:
            # VELOCITAT: si no és 1×, el buffer ja ve estirat (`atempo`, to
            # mantingut) → dura `1/factor` (a 2×, la meitat). `pos` va SEMPRE
            # en mostres de CANÇÓ (les mateixes que el model, el cursor, el
            # loop i el metrònom); al buffer li toca `pos/factor`.
            factor = max(0.5, min(3.0, float(getattr(self, "velocitat", 1.0))))
            if abs(factor - 1.0) < 1e-9:
                # 1×: el camí de sempre (cap còpia, cap dependència de ffmpeg)
                mono = memoryview(self._mono_bytes())
            else:
                try:
                    mono = memoryview(self._mono_a(factor))
                except (RuntimeError, OSError, ValueError) as e:
                    # Sense ffmpeg (o si el render falla) el so NO s'ha
                    # d'aturar: es torna a 1× i s'avisa al registre.
                    self.log(f"velocitat {factor:g}× no disponible ({e}); "
                             "es reprodueix a 1×")
                    factor = 1.0
                    mono = memoryview(self._mono_bytes())
            sr = int(self.audio["sr"])
            n_canco = (len(mono) // 2) * factor     # mostres de cançó
            pas = 32768  # mostres de SORTIDA per tros (a ritme real)
            fade = max(1, int(self.FADE_LOOP_S * sr))
            pos = float(max(0.0, min(float(t_inici),
                                     float(self.audio["durada"]))) * sr)
            while True:
                if sess != self._sess or proc.poll() is not None:
                    break
                bucle = (self.loop_on and self.loop_a is not None
                         and self.loop_b is not None)
                a = b = 0.0
                if bucle:
                    a = float(self.loop_a) * sr
                    b = float(self.loop_b) * sr
                    if b - a < 2:
                        bucle = False
                    elif pos < a or pos >= b:
                        pos = a
                # `pas` mostres de SORTIDA = `pas*factor` mostres de cançó
                fi = min(b if bucle else n_canco, pos + pas * factor)
                if fi <= pos:
                    break
                i_ini = int(round(pos / factor))
                i_fi = int(round(fi / factor))
                tros = bytes(mono[i_ini * 2:i_fi * 2])
                g = 0.0 if self.mut else self.vol
                if bucle or g != 1.0:
                    x = np.frombuffer(tros, dtype=np.int16).astype(np.float32)
                    if bucle:
                        a_buf = int(round(a / factor))
                        b_buf = int(round(b / factor))
                        idx = np.arange(i_ini - a_buf, i_fi - a_buf,
                                        dtype=np.float32)
                        env = np.minimum(np.minimum(1.0, idx / fade),
                                         np.minimum(1.0,
                                                    (b_buf - a_buf - 1 - idx)
                                                    / fade))
                        x = x * (g * env)
                    else:
                        x = x * g
                    tros = np.clip(x, -32768, 32767).astype(np.int16).tobytes()
                if self.metro_on and self.metro_vol > 0:
                    forc = getattr(self, "metro_forcat", None)
                    if forc is not None:
                        # graella pròpia (guiat): el clic s'alinea a `offset`
                        # encara que el mapa diga una altra cosa
                        mbpm, mbpb, moff, mden, mmode = forc[:5]
                        mclick = forc[5] if len(forc) > 5 else "auto"
                        tros = metronom.mescla_metronom(
                            tros, sr, pos / float(sr), mbpm, mbpb,
                            volum=self.metro_vol, offset=moff, mapa=None,
                            factor=factor, den=mden, mode=mmode,
                            click_unit=mclick,
                            beats=getattr(self, "qm_beats", None))
                    else:
                        tros = metronom.mescla_metronom(
                            tros, sr, pos / float(sr), self.bpm, self.bpb,
                            volum=self.metro_vol,
                            offset=0.0,
                            mapa=getattr(self, "tempo_map", None),
                            factor=factor,
                            den=getattr(self, "beat_type", 4),
                            mode=getattr(self, "metro_mode", "auto"),
                            click_unit="pols",
                            beats=getattr(self, "qm_beats", None))
                try:
                    proc.stdin.write(tros)
                except (BrokenPipeError, ValueError):
                    break
                pos = fi
                if bucle and pos >= b:
                    pos = a
                elif not bucle and pos >= n_canco:
                    break
            try:
                proc.stdin.close()
            except (BrokenPipeError, ValueError):
                pass
        except Exception as e:  # noqa: BLE001
            # Fil d'àudio: l'error NO ha de quedar en silenci (AUDITORIA 1.6).
            # `logging` és thread-safe → es pot cridar des d'aquí sense tocar Qt.
            logging.getLogger("auto_chords").warning(
                "visor: el fil d'alimentació d'àudio ha fallat: %s", e)

    def _mostra_err_player(self):
        try:
            with open(self.fitxer_err, "rb") as f:
                txt = f.read()[-2000:].decode("utf-8", "replace").strip()
            if txt:
                self.log(f"stderr {self.player}:\n{txt}")
            else:
                self.log(f"stderr {self.player}: (buit)")
        except Exception as e:  # noqa: BLE001
            self.log(f"no puc llegir stderr: {e}")

    def _atura_proc(self):
        # invalida el fil d'alimentació i atura el motor: res no queda sonant.
        self._sess += 1
        with self._proc_lock:
            proc = self.proc
            self.proc = None
            if proc is None:
                return
        proc.atura()

    def set_latencia_cursor_ms(self, ms):
        """Retard global de la UI per compensar el buffer d'àudio (ms)."""
        try:
            v = float(ms)
        except (TypeError, ValueError):
            v = 0.0
        self.latencia_cursor = max(0.0, min(1000.0, v)) / 1000.0

    def _temps_cursor(self, t_audio):
        """Temps de cançó que ha de mostrar el cursor (amb latència)."""
        # No retrocedim per davall de l'àncora de reproducció/seek/loop.
        return max(float(self.t0_pos),
                   float(t_audio) - float(getattr(self, "latencia_cursor", 0.0)))

    def play_stop(self):
        if self.sona:
            self.log(f"stop a {self.pos:.3f}s")
            self._atura_proc()
            self.rellotge.stop()
            self.sona = False
            self.timeline.set_follow(False)
            self.b_play.setIcon(icones.ico("play"))
            self.playStateChanged.emit(False)
        else:
            # Comencem SEMPRE des del cursor visible (no d'un estat antic)
            self.pos = float(self.timeline.get_position())
            self._engega_des_de(self.pos)
            if self.proc is None:
                return
            self.rellotge.start()
            self.sona = True
            self.timeline.set_follow(True)   # la vista segueix el cursor
            self.b_play.setIcon(icones.ico("pause"))
            self.playStateChanged.emit(True)
            self.log("escoltant...")

    def _tiquet(self):
        # el cursor avança amb rellotge de paret des de l'inici real
        if self.proc and self.proc.poll() is not None:
            codi = self.proc.returncode
            self._mostra_err_player()
            if codi not in (0, None):
                # El reproductor ha mort per error (glitch del servidor...).
                # Avís VISIBLE a més del log, un sol cop per reproducció
                # (`_avis_audio_fet` es reinicia a `_engega_des_de`).
                msg = (f"El motor d'àudio s'ha aturat per un error (codi {codi}); "
                       "el so s'ha tallat.")
                self.log(f"⚠️ {msg}")
                if not getattr(self, "_avis_audio_fet", False):
                    self._avis_audio_fet = True
                    self.infoMissatge.emit(f"⚠️ {msg} — detalls al registre")
            else:
                self.log("final de la cançó")
            self.play_stop()
            return
        # El cursor avança en TEMPS DE CANÇÓ: a 2× passa el doble de cançó per
        # segon real (el só ja va estirat, el rellotge ha d'anar al mateix pas).
        t = self.t0_pos + ((time.monotonic() - self.t0_mono)
                           * float(getattr(self, "velocitat", 1.0)))
        if self.loop_on and self.loop_a is not None and self.loop_b is not None:
            dur = self.loop_b - self.loop_a
            if dur > 0.05 and t >= self.loop_b:
                # L'ÀUDIO ja ha fet la volta TOT SOL (el feeder, en continu,
                # sense reiniciar el reproductor → sense tall). Aquí només
                # movem el cursor VISUAL i re-ancorem el rellotge perquè no
                # derivi respecte a cada volta.
                t = self.loop_a + ((t - self.loop_a) % dur)
                self.t0_pos = t
                self.t0_mono = time.monotonic()
        fi = float(self.audio["durada"])
        if t >= fi:
            # NO aturem pel rellotge de paret: el reproductor te latencia i el
            # so va per darrere, aixi que aturar aquí tallava la cua. Esperem
            # que acabi ell (l'EOF de dalt). Nomes parem si el rellotge se'n
            # va massa lluny -> el reproductor s'ha encallat (xarxa de seguretat).
            if t >= fi + 15.0:
                self.log("⚠️ el rellotge va molt mes enlla del final: aturo")
                self.play_stop()
                return
            t = fi
        # El cursor visual pot anar uns ms per darrere del rellotge d'àudio
        # per compensar el buffer; la resta d'actualitzacions (tempo,
        # ressaltat) usen el temps d'àudio real.
        self.pos = self._temps_cursor(t)
        self.timeline.set_position(self.pos, emit=False, snap=False)
        self.lliscador.setValue(int(self.pos * 100))
        self.temps.setText(self._fmt_timeline(self.pos))
        self._ressalta(self.pos)

    def _ressalta(self, t):
        # il·lumina l'acord i la secció que sonen (cerca lineal: prou ràpid)
        if self.acords:
            k = 0
            for i, (ta, _c, *_r) in enumerate(self.acords):
                if ta <= t:
                    k = i
                else:
                    break
            if self.llista_ac.currentRow() != k:
                self.llista_ac.setCurrentRow(k)
                # En play, la fila que sona ha de quedar centrada: així es
                # veuen 2-3 acords anteriors i posteriors, no només el que
                # acaba d'arribar a la vora inferior.
                self._centra_fila_llista(self.llista_ac, k)
        if self.seccions:
            k = 0
            for i, (ini, fi, _L, _f) in enumerate(self.seccions):
                if ini <= t:
                    k = i
                else:
                    break
            if self.llista_ab.currentRow() != k:
                self.llista_ab.setCurrentRow(k)
                self._centra_fila_llista(self.llista_ab, k)
        if getattr(self, "tempo_trams", None) and hasattr(self, "llista_tempo"):
            k = 0
            for i, tram in enumerate(self.tempo_trams):
                if float(tram[0]) <= t:
                    k = i
                else:
                    break
            if self.llista_tempo.currentRow() != k:
                self.llista_tempo.setCurrentCell(k, 0)
                self._centra_fila_llista(self.llista_tempo, k)

    def exporta(self):
        if not self.acords:
            QMessageBox.warning(self, "Visor",
                                "Primer cal tenir acords carregats o analitzats.")
            return
        # La unitat de referència de l'export és la del tram 0, no la del
        # clip seleccionat (igual que l'export de la Finestra).
        unit0 = self.unitat_tram0()
        sortida = self._carpeta_acords()
        os.makedirs(sortida, exist_ok=True)
        self.csv_acords = os.path.join(sortida, "acords.csv")
        pipeline.desa_acords_csv(self.csv_acords, self.acords,
                                 self._durada_wav())
        self.log(f"exporta → {sortida}")
        try:
            if self.seccions:
                abc = os.path.join(sortida, "estructura_ABC.csv")
                pipeline.desa_abc_csv(abc, self.seccions, self.bpm,
                                      self.log, lliure=not self.tempo_fix,
                                      bpb=self.bpb,
                                      mapa=getattr(self, "tempo_map", None),
                                      den=getattr(self, "beat_type", 4))
                manifest = []
                pipeline.regenera_wavs_acords(self.csv_acords, sortida,
                                              self.bpm, self.bpb,
                                              self.audio["durada"],
                                              44100, self.log,
                                              self.tempo_fix,
                                              manifest=manifest,
                                              den=getattr(self, "beat_type", 4),
                                              mapa=getattr(self, "tempo_map",
                                                           None),
                                              beat_unit=unit0,
                                              bpm_unit=unit0)
                pipeline.regenera_wavs_estructura(abc, sortida, 44100,
                                                  self.log,
                                                  manifest=manifest)
                if manifest:
                    manifest = pipeline.enriqueix_manifest(
                        manifest, getattr(self, "tempo_map", None),
                        bpm=self.bpm, beat_unit=unit0)
                    pipeline.escriu_manifest(
                        os.path.join(sortida, "manifest.csv"), manifest)
            else:
                pipeline.exporta_total(self.csv_acords, None,
                                       sortida, self.bpm, self.bpb,
                                       44100, self.log, tempo_fix=self.tempo_fix,
                                       amb_estructura=False,
                                       mapa_tempo=list(self.tempo_trams or []),
                                       den=getattr(self, "beat_type", 4),
                                       beat_unit=unit0, bpm_unit=unit0)
            self.log(f"exporta FET: {sortida}")
            QMessageBox.information(self, "Visor",
                                    f"Exportació feta a:\n{sortida}")
        except Exception as e:  # noqa: BLE001
            self.log(f"exporta ERROR: {e}")
            QMessageBox.warning(self, "Visor",
                                f"No s'ha pogut exportar:\n{e}")

    def _neteja_velocitat(self):
        """Els WAV estirats que ha creat `ffmpeg` → **paperera** (mai `rm`)."""
        for ruta in getattr(self, "_vel_temporals", []):
            try:
                plataforma.a_la_paperera(ruta)
            except OSError:
                pass
        self._vel_temporals = []
        self._vel_cache = {}

    def closeEvent(self, ev):
        self.log("tanco: mato l'àudio...")
        self.rellotge.stop()
        self._atura_proc()
        self._neteja_velocitat()
        if not getattr(self, "_embedded", False):
            self._neteja_tots_snapshots_audio()
        # Disconnect dels signals del TimelineView per evitar memory leaks.
        # NOMÉS si és una finestra autònoma: en incrustar-se el visor dins
        # Finestra es fa `_embedded = True` + `close()` per amagar-lo, i
        # desconnectar-lo allà deixaria el visor SORD (no rebria cap senyal).
        if hasattr(self, "timeline") and not getattr(self, "_embedded", False):
            for sig, slot in [
                ("positionChanged", self.ves_a),
                ("clipSelected", self._on_clip_selected),
                ("playRequested", self.play_stop),
                ("editStarted", self._on_edit_started),
                ("editFinished", self._on_edit_finished),
                ("editCancelled", self._on_edit_cancelled),
                ("loopChanged", self._on_loop_changed),
                ("chordTimeMoved", self._on_chord_time_moved),
                ("chordEndMoved", self._on_chord_end_moved),
                ("chordRenamed", self._on_chord_renamed),
                ("chordDeleteRequested", self._elimina_acord_index),
                ("chordEditRequested", self._on_chord_edit_requested),
                ("sectionMoved", self._on_section_moved),
                ("sectionRenamed", self._on_section_renamed),
                ("sectionDeleteRequested", self._elimina_seccio_index),
                ("sectionEditRequested", self._on_section_edit_requested),
                ("editCommandRequested", self._on_edit_command),
            ]:
                try:
                    getattr(self.timeline, sig).disconnect(slot)
                except (TypeError, RuntimeError):
                    pass  # ja estava disconnectat o signal inexistent
        super().closeEvent(ev)
        if getattr(self, "_embedded", False):
            return
        QApplication.instance().quit()


def main():
    ap = argparse.ArgumentParser(
        description="Visor: ona + acords + escolta + correcció.")
    ap.add_argument("wav", nargs="?", help="fitxer .wav")
    ap.add_argument("--acords", default="", help="csv d'acords (inici,fi,acord)")
    ap.add_argument("--abc", default="", help="estructura_ABC.csv")
    ap.add_argument("--bpm", type=float, default=138.0)
    ap.add_argument("--bpb", type=int, default=4)
    a = ap.parse_args()
    app = QApplication(sys.argv)
    app.setWindowIcon(icones.icona_app())
    if not a.wav:
        wav, _ = QFileDialog.getOpenFileName(None, "Tria la wav", "",
                                             "Àudio WAV (*.wav)")
        if not wav:
            sys.exit(0)
        a.wav = wav
    app.setStyle("Fusion")
    v = Visor(os.path.abspath(a.wav), a.acords or None, a.abc or None,
              a.bpm, a.bpb)
    v.show()
    codi = app.exec_()
    v._atura_proc()  # xarxa de seguretat: mai deixar àudio sonant
    sys.exit(codi)


if __name__ == "__main__":
    main()
