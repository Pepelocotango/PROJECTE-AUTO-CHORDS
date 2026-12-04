#!/usr/bin/env python3
# main.py — Auto Chords (PyQt5/Qt5: l'únic Qt que corre al Q9400) —
#           wav -> acords + estructura -> carpetes. Tot en català.
import faulthandler
import logging
import os
import sys
import time  # patch("app.main.time.monotonic") als tests de TAP

from PyQt5.QtCore import QCoreApplication, QEvent, Qt, QTimer, QUrl
from PyQt5.QtGui import QDesktopServices, QKeySequence
from PyQt5.QtWidgets import (
    QAction, QApplication, QAbstractButton, QButtonGroup, QCheckBox,
    QDockWidget, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QComboBox,
    QMessageBox, QProgressBar, QPushButton, QShortcut,
    QDialog, QInputDialog,
    QAbstractSpinBox,
    QPlainTextEdit,
    QTextEdit, QToolTip,
    QStackedWidget, QToolBar,
    QVBoxLayout, QWidget,
)

APP_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(APP_DIR)
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)
# UN SOL objecte per mòdul (vegeu visor.py): els imports crus creaven objectes
# diferents dels que veuen la resta de mòduls i els tests.
from app.camp_text import CampText
from . import bpm_unit as bpm_unit_mod  # noqa: E402
from . import ffmpeg, partitura, pipeline, postproc, theme  # noqa: F401
from . import finestres  # noqa: E402
from . import config  # noqa: E402
from . import panell_guia_tempo  # noqa: E402
from . import dialegs  # noqa: E402
from . import icones  # noqa: E402
from . import panell_xifrat  # noqa: E402
from . import plataforma  # noqa: E402
from . import tempo_map  # noqa: E402
from . import tempo as tempo_mod  # noqa: E402
from . import mapa_tempo  # noqa: E402
from . import marcadors as marcadors_mod  # noqa: E402

# Sempre a un directori ESCRIPTIBLE: en una AppImage muntada la carpeta del
# projecte és de només lectura i escriure-hi el log petava a l'arrencada.
DEFAULT_LOG_PATH = config.LOG_PATH
from .info_box import (  # noqa: F401  (re-exportats per als tests)
    InfoBoxMixin, _INFO_ROTACIO_S, _INFO_PAUSA_S,
)
from .feines import Feina, FilTempoTrams
from .drag_drop_ui import DragDropMixin
from .menus import MenusMixin
from .edicio_ui import EdicioMixin
from .barres import BarresMixin
from .projecte_ui import ProjecteMixin
from .temps_ui import TempsMixin
from .marcadors_ui import MarcadorsMixin
from .tap_ui import TapMixin
from .visor_ui import VisorUIMixin
from .analisi_ui import AnalisiMixin
from .export_ui import ExportMixin
from .dreceres_ui import DreceresMixin

# Re-export de mòduls que els tests comproven com a objecte únic.
_MODULS_REEXPORTATS = (postproc, Feina, partitura, time)

# Re-export perquè els tests consulten `app_main._INFO_ROTACIO_S`.
_INFO_COMPAT = (_INFO_ROTACIO_S, _INFO_PAUSA_S)

# Sempre a un directori ESCRIPTIBLE: en una AppImage muntada la carpeta del
# projecte és de només lectura i escriure-hi el log petava a l'arrencada.


def _instal·la_captura_excepcions():
    """Registra al log qualsevol excepcio no gestionada (evita crashes muts)."""
    import traceback
    logger = logging.getLogger("auto_chords")

    def _hook(tipus, valor, tb):
        if issubclass(tipus, KeyboardInterrupt):
            sys.__excepthook__(tipus, valor, tb)
            return
        logger.error("EXCEPCIO NO GESTIONADA:\n%s",
                     "".join(traceback.format_exception(tipus, valor, tb)))
    sys.excepthook = _hook


def setup_logging(log_path=None):
    log_file = log_path or DEFAULT_LOG_PATH
    log_dir = os.path.dirname(log_file)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    logger = logging.getLogger("auto_chords")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.handlers.clear()

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler(sys.stderr)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)
    _instal·la_captura_excepcions()

    logger.info("Auto Chords startup | log=%s", log_file)
    return logger


FOSC = theme.app_stylesheet()

# El fitxer del faulthandler ha de viure TOT el procés (faulthandler no el tanca
# ni en guarda cap referència: si el GC el tanqués, el crash no deixaria res).
_FH_FITXER = None


def activa_faulthandler(log_path, logger=None):
    """Deixa la traça dels crashes NADIUS (SIGSEGV / access violation) a disc.

    Un segfault de Qt/PortAudio mata el procés sense passar per `excepthook` ni
    pel log: sense això, un informe de beta és «s'ha tancat sol». Escriu a
    `crash_nadiu.log` (al costat del log de l'app). Cal un FITXER propi: en un
    `.exe` sense consola `sys.stderr` és `None` i `faulthandler.enable()` pelat
    petaria. Si l'execució anterior va deixar una traça, es desa com a
    `crash_nadiu.log.anterior` i s'avisa al log (en sortida normal el fitxer
    queda buit, així que no hi ha falsos positius). Retorna la ruta o `None`.
    """
    global _FH_FITXER
    ruta = os.path.join(os.path.dirname(os.path.abspath(log_path)),
                        "crash_nadiu.log")
    try:
        if os.path.isfile(ruta) and os.path.getsize(ruta) > 0:
            anterior = ruta + ".anterior"
            os.replace(ruta, anterior)
            if logger is not None:
                logger.warning("L'execució anterior va acabar amb un crash "
                               "nadiu; traça desada a %s", anterior)
        nou = open(ruta, "w", encoding="utf-8")
        faulthandler.enable(file=nou, all_threads=True)
    except (OSError, RuntimeError, ValueError) as e:
        if logger is not None:
            logger.warning("faulthandler no activat: %s", e)
        return None
    vell, _FH_FITXER = _FH_FITXER, nou
    if vell is not None:
        try:
            vell.close()
        except OSError:
            pass
    return ruta




class Finestra(QMainWindow, InfoBoxMixin, DragDropMixin, MenusMixin,
                EdicioMixin, BarresMixin, ProjecteMixin, TempsMixin,
                MarcadorsMixin, TapMixin, VisorUIMixin, AnalisiMixin,
                ExportMixin, DreceresMixin):
    # Els `except Exception` d'aquesta classe protegeixen accions de l'usuari:
    # sempre registren l'error i/o mostren un diàleg, mai l'amaguen.
    def __init__(self):
        super().__init__()
        self.logger = logging.getLogger("auto_chords")
        self.opcions = dialegs.carrega_opcions()    # ultimes opcions d'autodeteccio
        # PROJECTE (carpeta autocontinguda): el document viu + «canvis sense desar».
        self.projecte = None
        self.dirty = False
        self._fil_trams = None                      # FilTempoTrams en curs
        self._dlg_progres_trams = None              # popup de progrés
        self._fil_exporta_audio = None              # FeinaExportaAudio en curs
        self.recents = self._carrega_recents()
        self._info_msg_fins = 0.0                  # missatge transitori info box
        # A5: export asíncron (progrés a la barra d'estat).
        self.exporta_error = ""
        self.exportant = False
        self.exporta_iniciat = 0.0
        self.feina_export = None
        self.setWindowTitle("Auto Chords")
        self.resize(1500, 900)
        # Amplada minima: per sota, les barres d\'eines es tallarien.
        self.setMinimumWidth(1240)
        self.feina = None
        self.logger.info("Finestra inicialitzada")

        # El VISOR és el widget central (abans era un QDockWidget a la dreta).
        # Fem servir un QStackedWidget: pàgina 0 = placeholder, pàgina 1 = visor.
        self.wav_edit = CampText()      # només com a magatzem de la ruta
        self.wav_edit.setVisible(False)
        self.wav_info = QLabel("")
        self.statusBar().addPermanentWidget(self.wav_info)

        arrel = QWidget()
        self.setCentralWidget(arrel)
        capa = QVBoxLayout(arrel)
        capa.setContentsMargins(0, 0, 0, 0)
        self._stack = QStackedWidget()
        capa.addWidget(self._stack, stretch=1)
        self.visor_widget = None
        self._mostra_placeholder_visor()
        # Arrossegar un àudio des de l'explorador de fitxers obre'l. Els
        # esdeveniments de drag es reben a la finestra i, si cauen sobre un
        # fill que accepta drops (camps de text, log…), l'eventFilter els
        # desvia igualment (vegeu `_drag_*`).
        self.setAcceptDrops(True)

        # Botó «Guia ràpida»: mostra o amaga el panell lateral de 6 passos.
        # El panell viu dins la finestra, no en una finestra emergent, i les
        # seues accions deleguen en les operacions existents.
        self.b_guia = QPushButton("Guia ràpida")
        self.b_guia.setObjectName("secundari")
        self.b_guia.setCheckable(True)
        self.b_guia.setToolTip(
            "Mostra o amaga la guia de mapa de tempo: àudio, beats, "
            "inici/final, correcció de beats, proposta de mapa i revisió. "
            "El panell no aplica res sense confirmació.")
        self.b_guia.setEnabled(False)          # fins que hi hagi WAV
        self.b_guia.toggled.connect(self._toggle_guia)
        # Botó «Gràfic BPM»: mostra o amaga el resum de canvis de BPM davall
        # del timeline. És només vista: no toca el model ni els CSV.
        self.b_grafic_bpm = QPushButton("Gràfic BPM")
        self.b_grafic_bpm.setObjectName("secundari")
        self.b_grafic_bpm.setCheckable(True)
        self.b_grafic_bpm.setChecked(True)
        self.b_grafic_bpm.setToolTip(
            "Mostra o amaga el gràfic de canvis de BPM davall del timeline.")
        self.b_grafic_bpm.setEnabled(False)    # fins que hi haja WAV
        self.b_grafic_bpm.toggled.connect(self._toggle_grafic_bpm)
        # Dos accessos directes a la quadratura d'extrems: obrin el diàleg
        # ja enfocat a l'inici o al final (no apliquen res sense confirmar).
        self.b_audio_ini = QPushButton("Ajusta inici WAV")
        self.b_audio_ini.setObjectName("secundari")
        self.b_audio_ini.setToolTip(
            "Obre «Quadra els extrems» per l'INICI: marca el temps 1 de la "
            "cançó i afig o retalla silenci fins a un nombre enter de "
            "compassos.")
        self.b_audio_ini.setEnabled(False)
        self.b_audio_ini.clicked.connect(
            lambda: self._quadra_extrems_ui("inici"))
        self.b_audio_fi = QPushButton("Ajusta final WAV")
        self.b_audio_fi.setObjectName("secundari")
        self.b_audio_fi.setToolTip(
            "Obre «Quadra els extrems» pel FINAL: protegeix l'últim temps "
            "fort i ajusta la cua o els aplaudiments a compassos sencers.")
        self.b_audio_fi.setEnabled(False)
        self.b_audio_fi.clicked.connect(
            lambda: self._quadra_extrems_ui("final"))
        # Dos accessos directes als marcadors d'anàlisi, al cursor. Són
        # botons d'ICONA (com Desfer/Refer) per no carregar més la barra.
        self.b_analisi_ini = QPushButton()
        self.b_analisi_ini.setObjectName("secundari")
        self.b_analisi_ini.setIcon(icones.ico("arrow-left-to-line", 16))
        self.b_analisi_ini.setIconSize(icones.pm_mida(16))
        self.b_analisi_ini.setAccessibleName("Marca l'inici de l'anàlisi")
        self.b_analisi_ini.setToolTip(
            "Marca l'inici de l'anàlisi al cursor (marcador únic; snap "
            "actual). Equival a «Analitza → Marca l'inici de l'anàlisi».")
        self.b_analisi_ini.clicked.connect(
            lambda: self._marca_analisi_cursor("inici_analisi"))
        self.b_analisi_ini.setEnabled(False)   # fins que hi haja WAV
        self.b_analisi_fi = QPushButton()
        self.b_analisi_fi.setObjectName("secundari")
        self.b_analisi_fi.setIcon(icones.ico("arrow-right-to-line", 16))
        self.b_analisi_fi.setIconSize(icones.pm_mida(16))
        self.b_analisi_fi.setAccessibleName("Marca el final de l'anàlisi")
        self.b_analisi_fi.setToolTip(
            "Marca el final de l'anàlisi al cursor (marcador únic; snap "
            "actual). Equival a «Analitza → Marca el final de l'anàlisi».")
        self.b_analisi_fi.clicked.connect(
            lambda: self._marca_analisi_cursor("final_analisi"))
        self.b_analisi_fi.setEnabled(False)    # fins que hi haja WAV
        # 2. temps i paràmetres — BARRA compacta d'una sola línia (estil DAW)
        #    (abans era un QGroupBox «2 · Temps i paràmetres»)
        self.b_mode_bpm = QPushButton("BPM · compàs")
        self.b_mode_bpm.setCheckable(True)
        self.b_mode_bpm.setChecked(True)
        self.b_mode_bpm.setToolTip("Treballar amb BPM i compassos.")
        self.b_mode_lliure = QPushButton("hh:mm:ss")
        self.b_mode_lliure.setCheckable(True)
        self.b_mode_lliure.setToolTip(
            "Treballar amb temps real (hh:mm:ss, sense compassos): per a "
            "material lliure o rubato, on la graella musical no encaixa.")
        self.b_mode_beats = QPushButton("Beats")
        self.b_mode_beats.setCheckable(True)
        self.b_mode_beats.setToolTip(
            "Graella de beats: mostra i edita els polsos detectats per a "
            "situar inici/final, canvis de compàs i corregir desfasaments.")
        grp_mode = QButtonGroup(self)
        grp_mode.setExclusive(True)
        grp_mode.addButton(self.b_mode_bpm)
        grp_mode.addButton(self.b_mode_lliure)
        grp_mode.addButton(self.b_mode_beats)
        self.b_mode_bpm.clicked.connect(lambda: self._canvia_mode_temps(True))
        self.b_mode_lliure.clicked.connect(lambda: self._canvia_mode_temps(False))
        self.b_mode_beats.clicked.connect(
            lambda: self._canvia_mode_graella("beats"))

        # Estat INTERN del transport (BPM/compàs de referència del tram 0).
        # No es munta a cap barra: l'edició visible es fa a la franja Editor
        # en seleccionar el clip de tempo (tram 0 inclòs). Estos camps
        # continuen existint com a magatzem perquè obrir un projecte o una
        # anàlisi encara en llig el tempo abans que el visor existisca.
        self.bpm = CampText("120.000")
        self.bpm.setFixedWidth(70)
        self.bpm.setPlaceholderText("120.000")
        self.bpm.setToolTip(
            "BPM intern del transport (no visible a la barra).")
        self.bpb = CampText("4/4")
        self.bpb.setFixedWidth(60)
        self.bpb.setPlaceholderText("4/4")
        self.bpb.setToolTip(
            "Compàs intern del transport (no visible a la barra).")

        # Barra «Temps»: TAP · BPM del clip · Compàs.
        # La unitat de pols es deriva del compàs; no hi ha selector Beat/TAP.
        self._params_temps = QWidget()
        for camp in (self.bpm, self.bpb):
            camp.setParent(self._params_temps)
            camp.hide()
        hp = QHBoxLayout(self._params_temps)
        hp.setContentsMargins(0, 0, 0, 0)
        hp.setSpacing(10)
        self.b_tap = QPushButton("TAP")
        self.b_tap.setObjectName("secundari")
        self.b_tap.setToolTip("Tap tempo: marca el pols amb clics (o la tecla T). "
                              "2 s sense tocar = reinicia.")
        self.b_tap.clicked.connect(self._tap_tempo)
        hp.addWidget(self.b_tap)
        self.b_tap_mobil = QPushButton("TAP→")
        self.b_tap_mobil.setObjectName("secundari")
        self.b_tap_mobil.setToolTip(
            "Tap tempo mòbil (TAP→, o `.` del teclat numèric): BPM exacte, "
            "conserva N i desplaça el fi del clip seleccionat. A l'últim clip "
            "deixa N fraccionari.")
        self.b_tap_mobil.clicked.connect(lambda: self._tap_tempo(True))
        hp.addWidget(self.b_tap_mobil)
        # Candaus de protecció del mapa: globals, independents i sense
        # persistència; màxim dos actius alhora.
        self._bloquejos_tempo = {"bpm": False, "n": False, "compas": False}
        self._lock_buttons = {}
        for clau, text, tip in (
                ("bpm", "BPM", "Bloqueja el BPM intern de tots els clips"),
                ("n", "N", "Bloqueja el nombre de compassos de tots els clips"),
                ("compas", "x/x", "Bloqueja el compàs de tots els clips")):
            b = self._crea_boto_bloqueig(clau, text, tip)
            self._lock_buttons[clau] = b
            setattr(self, f"b_lock_{clau}", b)
            hp.addWidget(b)
        self.bpm_intern_bar = QLabel("BPM intern: —")
        self.bpm_intern_bar.setObjectName("secundari")
        self.bpm_intern_bar.setMinimumWidth(128)
        self.bpm_intern_bar.setToolTip(
            "BPM intern del clip seleccionat, sempre en negres/minut "
            "(només lectura).")
        hp.addWidget(self.bpm_intern_bar)
        self.bpm_bar = QLabel("BPM: —")
        self.bpm_bar.setObjectName("secundari")
        self.bpm_bar.setMinimumWidth(190)
        self.bpm_bar.setToolTip(
            "BPM del clip seleccionat en la seua unitat de pols "
            "(només lectura).")
        hp.addWidget(self.bpm_bar)
        self.compas_bar = QLabel("Compàs: —")
        self.compas_bar.setObjectName("secundari")
        self.compas_bar.setMinimumWidth(92)
        self.compas_bar.setToolTip(
            "Compàs del clip de tempo seleccionat (només lectura).")
        hp.addWidget(self.compas_bar)
        self.lb_desti_accions = QLabel("")
        self.lb_desti_accions.setObjectName("desti_accions")
        self.lb_desti_accions.setMaximumWidth(260)
        hp.addWidget(self.lb_desti_accions)

        # "Inclou estructura": abans era un QCheckBox a la barra d'eines; ara
        # es una ACCIO commutable al menu Analitza (la funcio es la mateixa).
        self.amb_est = QAction("Inclou estructura", self)
        self.amb_est.setCheckable(True)
        # Es recorda entre sessions (Opcions → «Només els acords»).
        self.amb_est.setChecked(bool((self.opcions.get("analisi") or {})
                                     .get("estructura", True)))
        self.amb_est.setToolTip("Genera la jerarquia de seccions i l’ABC de l’estructura del tema.")

        # "Inclou la partitura": accio commutable al menu Fitxer. Per defecte NO
        # (el render amb MuseScore pot trigar); es tolerant si falta MuseScore.
        self.amb_part = QAction("Inclou la partitura (xifrat)", self)
        self.amb_part.setCheckable(True)
        self.amb_part.setChecked(False)
        self.amb_part.setToolTip(
            "En exportar, genera també un lead sheet de xifrats. El MusicXML "
            "es genera SEMPRE (sense dependències). El PDF i el MSCZ NOMÉS es "
            "poden fer si tens MuseScore instal·lat (l'app no l'inclou). "
            "Només en mode BPM · compàs.")

        # estat `tempo_fix` (ocult): el visor i la resta de codi el consulten
        self.tempo_fix = QCheckBox()
        self.tempo_fix.setChecked(True)
        self.tempo_fix.setVisible(False)
        self.tempo_fix.toggled.connect(self._canvia_tempo)
        self.tempo_fix.toggled.connect(self._marca_dirty)

        # 3. «Analitza», «Exporta WAV's» i «Exporta partitura» són ACCIONS.
        self.b_exec = QPushButton("Analitza")
        self.b_exec.setObjectName("principal")
        self.b_exec.setToolTip("Extreu acords i estructura de la WAV (F5)")
        self.b_exec.clicked.connect(lambda: self.executa())
        self.b_exec.setEnabled(False)          # fins que hi hagi WAV
        self.b_analitza_beats = QPushButton("Beats/BPM")
        self.b_analitza_beats.setObjectName("secundari")
        self.b_analitza_beats.setIcon(icones.ico("target", 16))
        self.b_analitza_beats.setIconSize(icones.pm_mida(16))
        self.b_analitza_beats.setToolTip(
            "Analitza beats, downbeats i BPM de la WAV (F7). No toca acords "
            "ni estructura.")
        self.b_analitza_beats.clicked.connect(self._analitza_bpm)
        self.b_analitza_beats.setEnabled(False)  # fins que hi haja WAV
        self.b_analitza_beats_clip = QPushButton("Beats del clip")
        self.b_analitza_beats_clip.setObjectName("secundari")
        self.b_analitza_beats_clip.setIcon(icones.ico("target", 16))
        self.b_analitza_beats_clip.setIconSize(icones.pm_mida(16))
        self.b_analitza_beats_clip.setToolTip(
            "Analitza només els beats amb Queen Mary dins del tram de tempo "
            "seleccionat i actualitza les línies d'eixe tram.")
        self.b_analitza_beats_clip.clicked.connect(
            self._analitza_bpm_clip)
        self.b_analitza_beats_clip.setEnabled(False)  # fins que hi haja WAV
        self.b_analitza_beats_loop = QPushButton("Beats A–B")
        self.b_analitza_beats_loop.setObjectName("secundari")
        self.b_analitza_beats_loop.setIcon(icones.ico("target", 16))
        self.b_analitza_beats_loop.setIconSize(icones.pm_mida(16))
        self.b_analitza_beats_loop.setToolTip(
            "Analitza només els beats del loop A–B, amb motor i "
            "sensibilitat com F7. Conserva els beats de fora del loop.")
        self.b_analitza_beats_loop.clicked.connect(self._analitza_bpm_loop)
        self.b_analitza_beats_loop.setEnabled(False)  # fins que hi haja WAV
        self.b_analitza_onsets_loop = QPushButton("Onsets A–B")
        self.b_analitza_onsets_loop.setObjectName("secundari")
        self.b_analitza_onsets_loop.setIcon(icones.ico("target", 16))
        self.b_analitza_onsets_loop.setIconSize(icones.pm_mida(16))
        self.b_analitza_onsets_loop.setToolTip(
            "Detecta onsets (sense BPM ni compassos) dins del loop A–B i "
            "els marca com a beats. Usa la sensibilitat de les opcions de beats.")
        self.b_analitza_onsets_loop.clicked.connect(
            self._analitza_onsets_loop)
        self.b_analitza_onsets_loop.setEnabled(False)  # fins que hi haja WAV
        self.b_edita_beats = QPushButton("Edita beats")
        self.b_edita_beats.setObjectName("secundari")
        self.b_edita_beats.setCheckable(True)
        self.b_edita_beats.setToolTip(
            "Eina d'edició de la graella de beats: arrossega un beat per moure "
            "tota la cua; botó dret per afegir/eliminar o obrir un canvi de "
            "compàs.")
        self.b_edita_beats.clicked.connect(self._toggle_edita_beats)
        self.b_edita_beats.setEnabled(False)  # fins que hi haja WAV

        # 1a BARRA: en ORDRE DE FLUX de treball →
        #   1) Obre  ·  2) opcions de temps  ·  3) Analitza i Exporta (al final)
        barra = QToolBar("Treball")
        barra.setObjectName("barra_principal")
        barra.setMovable(False)
        barra.addWidget(self.b_guia)
        barra.addWidget(self.b_grafic_bpm)
        barra.addWidget(self.b_audio_ini)
        barra.addWidget(self.b_audio_fi)
        barra.addWidget(self.b_analisi_ini)
        barra.addWidget(self.b_analisi_fi)
        barra.addSeparator()
        barra.addWidget(self.b_mode_bpm)
        barra.addWidget(self.b_mode_lliure)
        barra.addWidget(self.b_mode_beats)
        # Accions d'anàlisi/exportació a la mateixa fila: abans tenien una
        # fila pròpia amb molt d'espai buit.
        barra.addSeparator()
        barra.addWidget(self.b_exec)
        barra.addWidget(self.b_analitza_beats)
        barra.addWidget(self.b_analitza_beats_clip)
        barra.addWidget(self.b_analitza_beats_loop)
        barra.addWidget(self.b_analitza_onsets_loop)
        barra.addWidget(self.b_edita_beats)
        self.b_desfer = QPushButton()
        self.b_desfer.setObjectName("secundari")
        self.b_desfer.setIcon(icones.ico("undo-2", 16))
        self.b_desfer.setIconSize(icones.pm_mida(16))
        self.b_desfer.setToolTip("Desfer  (Ctrl+Z)")
        self.b_desfer.clicked.connect(self._undo_visor)
        barra.addWidget(self.b_desfer)
        self.b_refer = QPushButton()
        self.b_refer.setObjectName("secundari")
        self.b_refer.setIcon(icones.ico("redo-2", 16))
        self.b_refer.setIconSize(icones.pm_mida(16))
        self.b_refer.setToolTip("Refer  (Ctrl+Y)")
        self.b_refer.clicked.connect(self._redo_visor)
        barra.addWidget(self.b_refer)
        # El bloc de paràmetres de temps viu en la seua pròpia fila: dins la
        # barra principal superava l'amplada de la finestra i QToolBar el
        # movia a l'overflow, on els QWidgetAction no es pinten (BPM/Unitat/
        # Compàs/TAP desapareixien visualment).
        self._params_temps.setFixedHeight(36)
        self.addToolBar(Qt.TopToolBarArea, barra)
        self.barra_principal = barra
        self.addToolBarBreak(Qt.TopToolBarArea)
        barra_temps = QToolBar("Temps")
        barra_temps.setObjectName("barra_temps")
        barra_temps.setMovable(False)
        barra_temps.addWidget(self._params_temps)
        self.addToolBar(Qt.TopToolBarArea, barra_temps)
        self.barra_temps = barra_temps

        # 1b. No hi ha barra d'edició pròpia: Snap, Graella, Eina i BPM… viuen
        # a la barra de Transport (3a fila), perquè l'app tinga només 3 files.

        # progrés → barra d'estat (permanent)
        self.barra = QProgressBar()
        self.barra.setMaximumWidth(180)
        self.barra.setTextVisible(False)
        self.statusBar().addPermanentWidget(self.barra)

        # log → tauler plegable a baix (tancat per defecte)
        self.log = QTextEdit()
        self.log.setObjectName("log")
        self.log.setReadOnly(True)
        # Caixa d'informacio «live»: a la dreta del log (1/4 de l'amplada).
        self.info_box = QTextEdit()
        self.info_box.setObjectName("info")
        self.info_box.setReadOnly(True)
        self.info_box.setMinimumWidth(220)
        self.info_box.setHtml(
            "<i>Passa el ratolí per sobre d'un botó, camp o opció i aquí "
            "veuràs què fa.</i>")
        _cont_log = QWidget()
        _hl = QHBoxLayout(_cont_log)
        _hl.setContentsMargins(0, 0, 0, 0)
        _hl.setSpacing(4)
        _hl.addWidget(self.log, stretch=3)
        _hl.addWidget(self.info_box, stretch=1)
        self.log_dock = QDockWidget("Log  ·  Informació", self)
        self.log_dock.setObjectName("dock_log")
        self.log_dock.setWidget(_cont_log)
        # Vigilant: cada 250 ms mira el widget sota el ratolí i mostra el seu
        # tooltip a la caixa d'informacio (com una ajuda «live»).
        self._info_timer = QTimer(self)
        self._info_timer.setInterval(250)
        self._info_timer.timeout.connect(self._actualitza_info_widget)
        self._info_timer.start()
        # Estat del rotatori de la caixa d'informacio: quan el ratoli no es
        # sobre res amb informacio, s'hi mostren els panells de consells i
        # dreceres (`_info_panells`), rotant cada `_INFO_ROTACIO_S`. Un CLIC a
        # la caixa el PARA (`_INFO_PAUSA_S`) i el clic següent avança de
        # «pantalla» (vegeu `_clic_info_box`).
        self._info_html_actual = None
        self._info_panell = 0
        self._info_panell_t = 0.0
        self._info_pausa_fins = 0.0
        # El clic dins la caixa (QTextEdit de nomes lectura) el capturem amb un
        # filtre d'esdeveniments → pausar/avançar el rotatori.
        self.info_box.installEventFilter(self)
        # ⚠️ Un QTextEdit és una QAbstractScrollArea: els clics els rep el seu
        # **viewport**, no el widget → cal filtrar-los tots dos. Sense això, la
        # caixa semblava no respondre a cap clic (reportat per l'operador).
        self.info_box.viewport().installEventFilter(self)
        self.info_box.setCursor(Qt.PointingHandCursor)
        self.log_dock.setVisible(True)      # sortida de l'anàlisi, visible
        self.addDockWidget(Qt.BottomDockWidgetArea, self.log_dock)

        # 4a. GUIA DE TEMPO integrada: panell lateral, no una finestra. Es
        # pot deixar obert mentre es treballa al timeline; sense botó flotant.
        self.panell_guia = panell_guia_tempo.PanellGuiaRapida(self)
        self.dock_guia = QDockWidget("Guia de tempo", self)
        self.dock_guia.setObjectName("dock_guia")
        self.dock_guia.setWidget(self.panell_guia)
        self.dock_guia.setMinimumWidth(300)
        self.dock_guia.setFeatures(
            QDockWidget.DockWidgetClosable | QDockWidget.DockWidgetMovable)
        self.dock_guia.setAllowedAreas(
            Qt.RightDockWidgetArea | Qt.LeftDockWidgetArea)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock_guia)
        self.dock_guia.setVisible(False)
        self.dock_guia.visibilityChanged.connect(self._guia_visible)

        # 4b. PANELL «TIPUS D'ACORD» (esquerra, DESACOPLABLE): construeix un
        #     xifrat clicant (arrel + tipus + baix) i l'escriu a la casella
        #     «Nom» de l'editor. Clicar un tipus MAI aplica res: ho fa
        #     l'usuari amb «Aplica».
        self.panell_xifrat = panell_xifrat.PanellXifrat(self)
        self.dock_xifrat = QDockWidget("Tipus d'acord", self)
        self.dock_xifrat.setObjectName("dock_xifrat")
        self.dock_xifrat.setWidget(self.panell_xifrat)
        self.dock_xifrat.setMinimumWidth(250)
        self.panell_xifrat.tipusTriat.connect(self._posa_nom_editor)
        self.panell_xifrat.escoltarDemandat.connect(self._escolta_notes)
        self.panell_xifrat.avis.connect(
            lambda t: self.avisa_info("Tipus d'acord", t))
        self.addDockWidget(Qt.LeftDockWidgetArea, self.dock_xifrat)
        # El panell de tipus d'acord arrenca tancat; s'obri des de Visualitza.
        self.dock_xifrat.setVisible(False)

        # (L'inspector lateral s'ha retirat: les llistes tornen sota l'ona,
        #  dins el visor, que és on tenen l'espai natural.)

        # 5. BARRA DE TRANSPORT única (fora del visor). Reutilitza els
        #    mètodes del visor (play_stop, stop_inici, ves_a, marca_A/B,
        #    commuta_loop, zoom, zoom_tot, commuta_mut): no es reescriu res.
        barra_transport = QToolBar("Transport")
        barra_transport.setObjectName("barra_transport")
        barra_transport.setMovable(False)
        self._crea_transport(barra_transport)
        # Barra de TRANSPORT: una fila pròpia (fila 3).
        self.addToolBarBreak(Qt.TopToolBarArea)
        self.addToolBar(Qt.TopToolBarArea, barra_transport)
        self.barra_transport = barra_transport

        self.sortida = ""
        self._inicialitza_dreceres()
        # Drecera: espai = play/pausa (a la finestra principal, perquè el
        # visor està incrustat i el seu propi QShortcut no s'activaria).
        self._sc_play = QShortcut(QKeySequence(Qt.Key_Space), self)
        self._sc_play.activated.connect(self._toggle_play)
        self._vincula_drecera("global.play", self._sc_play)
        self._taps = []                       # instants dels taps (tap tempo)
        # Estat de la sessió de tap tempo: destí, undo obert i timer de
        # tancament (2 s sense tocar → una sola operació de desfer).
        self._tap_target = None
        self._tap_sessio_oberta = False
        self._tap_canviat = False
        self._tap_mobil = False
        self._actualitzant_temps = False
        self._tap_timer = QTimer(self)
        self._tap_timer.setSingleShot(True)
        self._tap_timer.setInterval(2000)
        self._tap_timer.timeout.connect(self._tanca_sessio_tap)
        self._sc_tap = QShortcut(QKeySequence(Qt.Key_T), self)
        self._vincula_drecera("global.tap", self._sc_tap)
        # `E`: commuta l'EINA del timeline (intel·ligent ⇄ marc). És un TOGGLE:
        # cada pulsació canvia d'estat; per defecte sempre s'arrenca en
        # intel·ligent (no hi ha estat «off»).
        self._sc_eina = QShortcut(QKeySequence(Qt.Key_E), self)
        self._sc_eina.activated.connect(self._toggle_eina_tecla)
        self._vincula_drecera("global.eina", self._sc_eina)
        self._sc_tap.activated.connect(self._tap_tempo)
        # `+` (de dalt i del teclat numèric) = **marcador** en viu, també
        # mentre sona. Va per un FILTRE d'esdeveniments (no un QShortcut):
        # així, si estas escrivint en un camp (nom d'acord, BPM…), el `+`
        # s'escriu normalment i NO afig cap marcador.
        QApplication.instance().installEventFilter(self)
        self._crea_menus()
        self._aplica_dreceres()
        self._canvia_mode_temps(True)
        # Autocomprovació dels fitxers que l'app NECESSITA per analitzar
        # (els plugins Vamp; l'host és `vamp_host_local`).
        for p in pipeline.VAMP_DIRS:
            if not os.path.exists(p):
                self.registra(f"AVÍS: no trobo {p}")
        # A9: ffmpeg és imprescindible per OBRIR qualsevol format que no sigui
        # WAV PCM 16 bits (mp3, flac, m4a, ogg…). Si no hi és, l'obertura
        # fallaria tard i amb un error críptic → millor saber-ho d'entrada.
        if not ffmpeg.disponible():
            self.registra("AVÍS: no trobo ffmpeg — només podré obrir WAV PCM "
                          "16 bits (mp3/flac/m4a/ogg… no)")
        # Els camps de text no han de capturar el drop d'àudio.
        self._desactiva_drops_fills()

    def showEvent(self, event):
        """Assegura que els paràmetres de temps es veuen en obrir la finestra.

        `QToolBar` pot deixar el QWidget intern ocult fins que la finestra ja
        és visible; si no es refresca ací, BPM/Unitat/Compàs/TAP desapareixen
        visualment fins que l'usuari canvia de mode.
        """
        super().showEvent(event)
        if not getattr(self, "_geometria_restaurada", False):
            finestres.restaura(self, "Finestra", centra_si_falta=False)
            self._geometria_restaurada = True
            if hasattr(self, "dock_guia"):
                self._guia_visible(self.dock_guia.isVisible())
        QTimer.singleShot(0, lambda: self._canvia_mode_temps(
            self.tempo_fix.isChecked()))

    def _filtre_audio(self):
        """Filtre del diàleg d'obertura (A9).

        Sense ffmpeg, oferir mp3/flac/m4a/ogg seria enganyós (fallarien en
        triar-los): en aquest cas el filtre només mostra WAV.
        """
        if ffmpeg.disponible():
            return ffmpeg.filtre()
        return "WAV PCM (*.wav);;Tots els fitxers (*)"


    def _on_play_state(self, on):
        """Icona del boto de transport: ▶ aturat / ⏸ sonant."""
        if hasattr(self, "b_play_tb"):
            self.b_play_tb.setIcon(icones.ico("pause" if on else "play", 16))
            self.b_play_tb.setToolTip("Atura  (Espai)" if on
                                      else "Reprodueix  (Espai)")
        if not on and hasattr(self, "_tanca_sessio_tap"):
            # En aturar, la sessió de tap es tanca (una sola operació d'undo).
            self._tanca_sessio_tap()

    def _on_visor_seleccio(self, kind, idx):
        """La selecció del timeline ha canviat → camps BPM/compàs al dia."""
        self._tanca_sessio_tap()
        self._sincronitza_temps_del_visor()

    def _on_loop_state(self, on):
        """Sincronitza el botó 🔁 del transport amb l'estat REAL del loop.

        El loop es pot activar SENSE tocar el botó (arrossegant el regle per
        crear un rang A-B) → sense això el botó quedava desactivat mentre el
        play ja feia loop (incoherent). Cobreix també la neteja i el revert
        (si faltaven A/B).
        """
        if hasattr(self, "tb_loop"):
            self.tb_loop.setChecked(bool(on))

    def _toggle_play(self):
        """Espai → play/pausa del visor, si n'hi ha."""
        vr = getattr(self, "visor_ref", None)
        if vr is not None:
            vr.play_stop()

    # ---------------- BARRA DE MENUS + PROXIES CAP AL VISOR ----------------


    def obre_carpeta_registre(self):
        """Obre la carpeta on viu el log de l'app (per reportar errors de beta)."""
        d = os.path.dirname(config.LOG_PATH) or "."
        if os.path.isdir(d):
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))
        else:
            self.avisa_info("Auto Chords", f"No trobo la carpeta del registre:\n{d}")

    def _latencia_cursor_val(self):
        """Retard visual del cursor (ms) desat a les opcions del projecte."""
        rep = self.opcions.get("reproduccio") or {}
        try:
            return max(0.0, min(1000.0, float(
                rep.get("latencia_cursor_ms", 0.0))))
        except (TypeError, ValueError):
            return 0.0

    def _ajusta_latencia_cursor(self):
        """Calibratge manual del cursor respecte al so (un sol valor)."""
        vr = getattr(self, "visor_ref", None)
        actual = self._latencia_cursor_val()
        val, ok = QInputDialog.getDouble(
            self, "Retard global de reproducció",
            "Mil·lisegons de retard global per a cursor, llistes, temps i "
            "ressaltat (0 = sense compensació; apuja'l si el que es veu va "
            "per davant del so):",
            actual, 0.0, 500.0, 1)
        if not ok:
            return
        self.opcions.setdefault("reproduccio", {})[
            "latencia_cursor_ms"] = float(val)
        dialegs.desa_opcions(self.opcions)
        if vr is not None:
            vr.set_latencia_cursor_ms(val)
        self._marca_dirty()
        self.registra(f"Reproducció: retard global de {float(val):.0f} ms")

    def _sincronitza_temps_del_visor(self):
        """Refresca els camps de temps/loop des del visor.

        El BPM i el compàs mostren el **clip de tempo seleccionat** (2B); si no
        n'hi ha cap, el transport (tram 0). Només reescriu el text si el valor
        difereix, per no reformatejar el que l'usuari hi ha escrit.
        """
        vr = getattr(self, "visor_ref", None)
        if vr is None:
            return
        try:
            _idx, bpm, num, den = vr.tempo_objectiu_vals()
        except Exception:  # noqa: BLE001
            bpm, num, den = getattr(vr, "bpm", None), getattr(vr, "bpb", None), \
                getattr(vr, "beat_type", None)
        compas = None
        if num is not None:
            compas = (str(int(num)) if (den is None or int(den) == 4)
                      else f"{int(num)}/{int(den)}")

        self._actualitzant_temps = True
        try:
            for camp, valor, text in (
                    (self.bpm, bpm,
                     None if bpm is None else f"{float(bpm):.3f}"),
                    (self.bpb, num, compas)):
                if valor is None or text is None:
                    continue
                if camp.text().strip() == text:
                    continue
                try:
                    if abs(float(camp.text().replace(",", "."))
                           - float(valor)) <= 1e-9:
                        continue
                except (TypeError, ValueError):
                    pass
                camp.setText(text)
        finally:
            self._actualitzant_temps = False
        self._on_loop_state(getattr(vr, "loop_on", False))
        self._actualitza_desti_accions()
        self._actualitza_metro_ui()
        try:
            unit = vr.unitat_objectiu()
            etiqueta = bpm_unit_mod.etiqueta(unit).lower()
            self.bpm_intern_bar.setText(f"BPM intern: {float(bpm):.3f}")
            self.bpm_bar.setText(
                f"BPM: {bpm_unit_mod.formata(float(bpm), unit)}"
                f" ({etiqueta})")
            self.bpm_bar.setToolTip(
                f"BPM del clip seleccionat en {etiqueta}; "
                f"intern {float(bpm):.3f} negres/min.")
            self.compas_bar.setText(
                f"Compàs: {int(num)}/{int(den)}"
                if num and den else "Compàs: —")
        except (AttributeError, TypeError, ValueError):
            pass
        # La franja Editor és l'única vista de BPM/compàs: si mostra un clip de
        # tempo, refresca-la amb el model després de qualsevol canvi extern
        # (TAP, ×2/÷2, anàlisi, undo…). Si no hi ha cap clip seleccionat, no
        # toquem res.
        if getattr(vr, "_ed_kind", None) == "tempo":
            vr._actualitza_editor()

    def _quantitza_bpm_ui(self, decimals=None):
        """Quantitza només els clips normals de BPM amb 0, 1 o 2 decimals."""
        vr = getattr(self, "visor_ref", None)
        if vr is None:
            self.avisa_info("Quantitza BPM", "Obre un projecte primer.")
            return False
        if not getattr(vr, "tempo_fix", False):
            self.avisa_info("Quantitza BPM",
                            "Cal el mode BPM · compàs.")
            return False
        if decimals is None:
            opcions = ("Sense decimals", "1 decimal", "2 decimals")
            triat, ok = QInputDialog.getItem(
                self, "Quantitza BPM",
                "Decimals del BPM:", opcions, 1, False)
            if not ok:
                return False
            decimals = {"Sense decimals": 0, "1 decimal": 1,
                        "2 decimals": 2}[triat]
        decimals = max(0, min(2, int(decimals)))
        ok = bool(vr.quantitza_bpm(decimals))
        if ok:
            self._sincronitza_temps_del_visor()
            txt = ("sense decimals" if decimals == 0
                   else f"{decimals} decimal" + ("" if decimals == 1 else "s"))
            self._missatge_info(
                f"BPM quantitzat {txt}; els rubatos no s'han quantitzat i "
                "les fronteres s'han reencaixat.")
        else:
            self._missatge_info("Quantitza BPM: sense canvis.")
        return ok


    def _undo_visor(self):
        self._tanca_sessio_tap()
        vr = getattr(self, "visor_ref", None)
        if vr is not None:
            vr.undo()
            self._sincronitza_temps_del_visor()
        else:
            self.registra("Edita: no hi ha visor carregat")

    def _redo_visor(self):
        self._tanca_sessio_tap()
        vr = getattr(self, "visor_ref", None)
        if vr is not None:
            vr.redo()
            self._sincronitza_temps_del_visor()
        else:
            self.registra("Edita: no hi ha visor carregat")

    def _zoom_visor(self, factor):
        vr = getattr(self, "visor_ref", None)
        if vr is not None:
            vr.zoom(factor)

    def _zoom_tot_visor(self):
        vr = getattr(self, "visor_ref", None)
        if vr is not None:
            vr.zoom_tot()

    def _marca_A_visor(self):
        vr = getattr(self, "visor_ref", None)
        if vr is not None:
            vr.marca_A()

    def _marca_B_visor(self):
        vr = getattr(self, "visor_ref", None)
        if vr is not None:
            vr.marca_B()

    def _loop_visor(self):
        vr = getattr(self, "visor_ref", None)
        if vr is not None:
            vr.commuta_loop()

    def _focus_parametres(self):
        """Porta el focus a l'edició de tempo visible.

        El camp BPM de la barra ja no existix: si hi ha un clip de tempo
        seleccionat, el focus va al BPM de la franja Editor; si no, no hi ha
        cap camp focable propi de la barra.
        """
        vr = getattr(self, "visor_ref", None)
        if (vr is not None and getattr(vr, "_ed_kind", None) == "tempo"
                and getattr(vr, "ed_nom", None) is not None):
            vr.ed_nom.setFocus()
            vr.ed_nom.selectAll()
            return


    # ---------- Avisos ---------------------------------------------------------
    def avisa(self, titol, text):
        """Avis d'advertència. Vegeu `_avis`."""
        return self._avis(titol, text, "warning")

    def avisa_info(self, titol, text):
        """Avis informatiu. Vegeu `_avis`."""
        return self._avis(titol, text, "information")

    def avisa_crit(self, titol, text):
        """Avis crític. Vegeu `_avis`."""
        return self._avis(titol, text, "critical")

    def _avis(self, titol, text, tipus):
        """Mostra un avís modal (no hi ha cap pont que puga quedar encallat)."""
        return getattr(QMessageBox, tipus)(self, titol, str(text))



    def registra(self, t):
        self.logger.info("UI: %s", t)
        self.log.append(t)

    # ---------------- MARCADORS EN VIU (compàs i secció) ----------------


    def _crea_boto_bloqueig(self, clau, text, tip):
        b = QPushButton(text)
        b.setObjectName("secundari")
        b.setCheckable(True)
        b.setMaximumWidth(72)
        b.setIcon(icones.ico("lock-open", 14))
        b.setIconSize(icones.pm_mida(14))
        b.setToolTip(f"{tip}. Màxim dos candaus actius alhora.")
        b.toggled.connect(
            lambda on, c=clau: self._canvia_bloqueig_tempo(c, on))
        return b

    def _actualitza_boto_bloqueig(self, clau=None):
        n_act = sum(bool(v) for v in self._bloquejos_tempo.values())
        for c, b in self._lock_buttons.items():
            actiu = bool(self._bloquejos_tempo.get(c))
            b.setIcon(icones.ico("lock" if actiu else "lock-open", 14))
            b.setIconSize(icones.pm_mida(14))
            # Amb dos candaus actius, el tercer queda deshabilitat.
            b.setEnabled(actiu or n_act < 2)

    def _canvia_bloqueig_tempo(self, clau, on):
        """Actualitza un candau; prohibix el tercer actiu."""
        if on and sum(bool(v) for v in self._bloquejos_tempo.values()) >= 2:
            b = self._lock_buttons.get(clau)
            if b is not None:
                b.blockSignals(True)
                b.setChecked(False)
                b.blockSignals(False)
            self._actualitza_boto_bloqueig(clau)
            self.registra("Bloquejos de tempo: màxim dos actius alhora.")
            return
        self._bloquejos_tempo[clau] = bool(on)
        self._actualitza_boto_bloqueig(clau)
        self._aplica_bloquejos_tempo_visor()

    def _aplica_bloquejos_tempo_visor(self):
        vr = getattr(self, "visor_ref", None)
        if vr is not None and hasattr(vr, "set_bloquejos_tempo"):
            vr.set_bloquejos_tempo(**self._bloquejos_tempo)

    def _obre_guia_rapida(self):
        """Mostra el panell integrat de la guia de tempo."""
        if hasattr(self, "b_guia"):
            self.b_guia.setChecked(True)
        if hasattr(self, "dock_guia"):
            self.dock_guia.setVisible(True)
            self.dock_guia.raise_()
        if hasattr(self, "panell_guia"):
            self.panell_guia.obre()

    def _toggle_guia(self, actiu):
        """Sincronitza el botó «Guia ràpida» amb la visibilitat del dock."""
        if not hasattr(self, "dock_guia"):
            return
        self.dock_guia.setVisible(bool(actiu))
        if actiu:
            self.dock_guia.raise_()
            if hasattr(self, "panell_guia"):
                self.panell_guia.obre()

    def _toggle_grafic_bpm(self, actiu):
        """Mostra/amaga el gràfic de BPM del visor (només vista)."""
        vr = getattr(self, "visor_ref", None)
        if vr is not None and hasattr(vr, "grafic_bpm"):
            vr.grafic_bpm.setVisible(bool(actiu))

    def _guia_visible(self, visible):
        """Manté el commutador del botó al dia si tanquen el dock amb la X."""
        if not hasattr(self, "b_guia"):
            return
        self.b_guia.blockSignals(True)
        self.b_guia.setChecked(bool(visible))
        self.b_guia.blockSignals(False)
        if visible and hasattr(self, "panell_guia"):
            self.panell_guia.obre()

    def _refresca_guia(self, *_):
        """Actualitza el panell quan canvia el visor o el projecte."""
        panell = getattr(self, "panell_guia", None)
        if panell is not None:
            panell.refresca()

    # --- estació d'audició (guiat v2) --------------------------------------

    def _detecta_bpm(self, pregunta=True):
        """Obre el dialeg d'opcions de BPM i detecta (l'usuari pot editar-lo)."""
        self._actualitza_desti_accions()
        wav = self.wav_edit.text().strip()
        if not wav or not os.path.isfile(wav):
            self.avisa("Detecta BPM",
                                "Primer tria una WAV.")
            return
        if pregunta:
            dlg = dialegs.DialegOpcions(self, tab="bpm", opcions=self.opcions)
            if dlg.exec_() != QDialog.Accepted:
                return
            self.opcions = dlg.opcions()
            dialegs.desa_opcions(self.opcions)
            self._marca_dirty()
            # La casella «Només els acords» i l'acció «Inclou estructura» són
            # el MATEIX estat: es sincronitzen (una sola font de veritat).
            self.amb_est.setChecked(
                bool((self.opcions.get("analisi") or {})
                     .get("estructura", True)))
        b = self.opcions.get("bpm", {})
        vr = getattr(self, "visor_ref", None)
        kind, idx = vr.seleccio_activa() if vr is not None else (None, -1)
        te_tempo = (kind == "tempo" and vr is not None
                    and 0 <= idx < len(vr.tempo_trams or []))
        tr = vr.tempo_trams[idx] if te_tempo else None
        context_s = None
        if vr is not None:
            try:
                context_s = vr._durada_wav()
            except Exception:  # noqa: BLE001
                context_s = None
        beat_unit = None
        if vr is not None:
            try:
                beat_unit = vr.unitat_objectiu()
            except Exception:  # noqa: BLE001
                beat_unit = None
        context_bpm = None
        try:
            context_bpm = float(self.bpm.text().strip().replace(",", "."))
        except (TypeError, ValueError):
            context_bpm = None
        # Selecció A–B: si hi ha loop marcat, el BPM surt NOMÉS d'eixe rang
        # (mana sobre el tram seleccionat i sobre el tema sencer).
        loop = self._loop_actiu()
        self._atura_si_sona("deteccio de BPM")
        if loop is not None:
            self.registra(f"Detectant el BPM de la selecció A–B "
                          f"({loop[0]:.3f}–{loop[1]:.3f}s)…")
        else:
            self.registra("Detectant el BPM…" if not te_tempo
                          else f"Detectant el BPM del tram {idx}…")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if loop is not None:
                bpm = pipeline.detecta_bpm_tram(
                    wav, loop[0], loop[1], self.registra,
                    bpm_min=b.get("min"), bpm_max=b.get("max"),
                    preferit=(b.get("pref_min"), b.get("pref_max")),
                    context_s=context_s, beat_unit=beat_unit,
                    context_bpm=context_bpm)
            elif te_tempo:
                bpm = pipeline.detecta_bpm_tram(
                    wav, float(tr[0]), float(tr[1]), self.registra,
                    bpm_min=b.get("min"), bpm_max=b.get("max"),
                    preferit=(b.get("pref_min"), b.get("pref_max")),
                    context_s=context_s, beat_unit=beat_unit,
                    context_bpm=context_bpm)
            else:
                bpm = pipeline.detecta_bpm(
                    wav, self.registra,
                    bpm_min=b.get("min"), bpm_max=b.get("max"),
                    preferit=(b.get("pref_min"), b.get("pref_max")),
                    motor=b.get("motor", "nostre"), beat_unit=beat_unit)
        finally:
            QApplication.restoreOverrideCursor()
        if te_tempo:
            if bpm:
                ok = vr.retempo_tram_detectat(
                    idx, bpm, ignora_bloquejos=True)
                if ok:
                    self._sincronitza_temps_del_visor()
                    aplicat = float(vr.tempo_trams[idx][2])
                    self.registra(
                        f"BPM del tram {idx}: {aplicat:.3f} "
                        f"(detectat {bpm:.3f}; fronteres intactes)")
                    self._missatge_info(
                        f"BPM del tram {idx}: {aplicat:.3f} "
                        "(ajustat sense moure les fronteres)")
                else:
                    self.avisa_info(
                        "Detecta BPM",
                        "El BPM detectat no canvia el tram o no es pot "
                        "aplicar dins del rang 30–350 BPM; no s'ha tocat "
                        "el mapa.")
            else:
                self.avisa_info(
                    "Detecta BPM",
                    "No s'ha pogut estimar el BPM del tram seleccionat.\n"
                    "Pot ser un tram massa curt o irregular: posa'l a mà.")
            return
        if bpm:
            self._posa_bpm_quarter(bpm)
            self.registra(f"BPM detectat: {bpm:.3f} (pots editar-lo)")
        else:
            self.avisa_info(
                "Detecta BPM",
                "No s'ha pogut estimar el BPM.\n"
                "Pot ser un tema en directe o molt irregular: escriu-lo a mà.")

    def _intro_te_funcio_propia(self, obj):
        """True si el giny sota el focus fa servir Enter per a ell mateix."""
        w = obj if isinstance(obj, QWidget) else QApplication.focusWidget()
        while w is not None and w is not self:
            if isinstance(w, (QAbstractButton, QComboBox, QDialog,
                              QAbstractSpinBox)):
                return True
            w = w.parentWidget()
        return False

    def eventFilter(self, obj, ev):
        """Filtre d'esdeveniments de la finestra.

        0. **Tooltips flotants** (`QEvent.ToolTip`): es bloquegen globalment
           perquè tota l'ajuda de hover es vegi només a `info_box`.
        1. Tecles de tall: **`+`** (tempo + estructura), **`Fin`** (només
           tempo), **`0`** (només estructura) i **`M`** (marcador lliure). Si
           s'està escrivint en un camp, la tecla s'hi escriu normalment.
        2. **Clic** dins la caixa d'informació (només lectura): pausa el
           rotatori i passa de pantalla sense esperar.
        3. **Drag & drop d'àudio** sobre qualsevol fill que accepti drops
           (camps de text, log…): el desviem a l'obertura d'àudio en lloc de
           deixar que s'hi enganxe la ruta com a text. La finestra principal
           (quan el destí és ella) va pels seus `drag*Event`.
        """
        if ev.type() == QEvent.ToolTip:
            QToolTip.hideText()
            ev.ignore()
            return True
        tipus_drag = (QEvent.DragEnter, QEvent.DragMove, QEvent.Drop,
                      QEvent.DragLeave)
        if (ev.type() in tipus_drag
                and isinstance(obj, QWidget)
                and obj is not self
                and obj.window() is self):
            try:
                if ev.type() == QEvent.DragEnter:
                    if self._drag_entra(ev):
                        return True
                elif ev.type() == QEvent.DragMove:
                    if self._drag_mou(ev):
                        return True
                elif ev.type() == QEvent.Drop:
                    if self._drag_deixa(ev):
                        return True
                else:
                    self.statusBar().clearMessage()
            except (RuntimeError, AttributeError):
                pass
        try:
            if (ev.type() == QEvent.KeyPress
                    and getattr(self, "visor_ref", None) is not None
                    and isinstance(obj, QWidget)
                    and obj.window() is self):
                w = obj if isinstance(obj, QWidget) \
                    else QApplication.focusWidget()
                escrivint = False
                while w is not None:
                    if isinstance(w, (QLineEdit, QAbstractSpinBox,
                                      QTextEdit, QPlainTextEdit)):
                        escrivint = True
                        break
                    w = w.parentWidget()
                if escrivint:
                    return False
                # «+»/Fin són dreceres de la FINESTRA, no només del
                # timeline: funcionen des de llistes, editor o qualsevol
                # racó, tret dels camps de text (ja filtrats) i dels ginys
                # que tenen una funció pròpia per a Enter (botons, combos,
                # diàlegs).
                if self._coincideix_drecera("talla.plus", ev):
                    # El MATEIX esdeveniment pot passar dos voltes pel filtre
                    # en el mateix despatx: la segona no compta. La marca es
                    # neteja al següent cicle perquè una pulsació nova de «+»
                    # torne a funcionar (abans quedava enganxada per sempre).
                    if getattr(self, "_plus_ev", None) is ev:
                        return True
                    self._plus_ev = ev
                    QTimer.singleShot(
                        0, lambda: setattr(self, "_plus_ev", None))
                    self._talla_tempo_i_estructura_cursor()
                    return True
                if self._coincideix_drecera("marcador", ev):
                    self._marcador_cursor()
                    return True
                if self._coincideix_drecera("talla.estructura", ev):
                    self._talla_estructura_cursor()
                    return True
                if self._coincideix_drecera("global.tap_numpad", ev):
                    self._tap_tempo(True)
                    return True
                if self._coincideix_drecera("talla.tempo", ev):
                    # La protecció d'Enter només té sentit si l'usuari ha
                    # reassignat esta acció a Enter; Fin ha de funcionar des
                    # de qualsevol focus que no siga un camp de text.
                    if ev.key() in (Qt.Key_Return, Qt.Key_Enter)                             and self._intro_te_funcio_propia(obj):
                        return False
                    self._talla_tempo_cursor()
                    return True
        except (RuntimeError, AttributeError):
            pass
        caixa = getattr(self, "info_box", None)
        if (caixa is not None
                and obj in (caixa, caixa.viewport())
                and ev.type() == QEvent.MouseButtonPress):
            self._clic_info_box()
            return True         # el clic no ha de moure el cursor de text
        return super().eventFilter(obj, ev)


    # ---- accions d'edició des del menú (reutilitzen la lògica existent) ----

    def _converteix_rubato_ui(self):
        """Converteix el tram de tempo seleccionat a rubato."""
        vr = getattr(self, "visor_ref", None)
        if vr is None:
            self._missatge_info("Obre un tema abans de convertir un tram.")
            return
        kind, idx = vr.seleccio_activa()
        if kind != "tempo" or not vr._index_valid("tempo", idx):
            self._missatge_info(
                "Selecciona un clip del carril de BPM/compàs.")
            return
        vr.converteix_rubato(idx)

    def _converteix_normal_ui(self):
        """Converteix el rubato seleccionat en clips normals."""
        vr = getattr(self, "visor_ref", None)
        if vr is None:
            self._missatge_info("Obre un tema abans de convertir un rubato.")
            return
        kind, idx = vr.seleccio_activa()
        if kind != "tempo" or not vr._index_valid("tempo", idx):
            self._missatge_info(
                "Selecciona un clip del carril de BPM/compàs.")
            return
        vr.converteix_normal(idx)

    def detecta_tempo_mapa(self, avis=True):
        """Inferir el mapa de tempo a partir dels temps (beats) detectats.

        NUCLI (sense diàlegs). Retorna el nombre de trams inferits (0 si el
        tempo és constant o si no s'ha pogut). Amb `avis=False` els problemes
        van per **excepció**: cap finestra emergent.
        """
        vr = self.visor_ref
        wav = self.wav_edit.text().strip()
        if vr is None or not wav:
            if not avis:
                raise RuntimeError("Cal obrir un tema primer.")
            self.avisa_info("Auto Chords", "Obre un tema primer.")
            return 0
        info = getattr(self, "_beats_actuals", None)
        temps = list(info.get("beats") or ()) if isinstance(info, dict) else []
        if temps:
            self.registra(
                f"detecta tempo: {len(temps)} beats del resultat d'Analitza "
                "BPM (sense tornar a detectar)")
        else:
            try:
                temps = pipeline.detecta_beats(wav, log=self.registra)
            except Exception as e:  # noqa: BLE001
                if not avis:
                    raise
                self.avisa_info("Auto Chords",
                                f"No s'han pogut detectar els temps: {e}")
                return 0
            self.registra(f"detecta tempo: {len(temps)} temps trobats")
        trams = tempo_map.infereix_trams_beat(
            temps, vr._durada_wav(), int(vr.bpb),
            int(getattr(vr, "beat_type", 4) or 4))
        if len(trams) <= 1:
            self.registra("detecta tempo: és constant (cap canvi)")
            return 0
        if vr.aplica_tempo_validat(
                trams, "Mapa de tempo detectat", ignora_bloquejos=True):
            self._sincronitza_temps_del_visor()
            self.registra(f"mapa de tempo inferit: {len(trams)} tros(s)")
            return len(trams)
        return 0

    def _detecta_tempo_per_trams(self):
        """Acció de menú: mapa de BPM cada N compassos (tempo variable)."""
        vr = getattr(self, "visor_ref", None)
        wav = self.wav_edit.text().strip()
        if vr is None or not wav or not os.path.isfile(wav):
            self.avisa_info("Auto Chords", "Primer obri un tema amb àudio.")
            return
        ft = getattr(self, "_fil_trams", None)
        if ft is not None and ft.isRunning():
            self.avisa_info("Auto Chords",
                            "Ja hi ha una detecció per trams en curs.")
            return
        durada = vr._durada_wav()
        kind, idx = vr.seleccio_activa()
        te_clip = (kind == "tempo" and vr is not None
                   and 0 <= idx < len(vr.tempo_trams or []))
        tr = vr.tempo_trams[idx] if te_clip else None
        # El primer tram és manual en mapes de 2+ trams. Si només n'hi ha un,
        # també es puntua i mana eixe tram. En 2+ trams el detector usa el
        # compàs/pols/BPM del tram principal (el compàs que ocupa més temps
        # després del 1r; dins seu, el tram més llarg).
        trams_tempo = list(vr.tempo_trams or ())
        un_sol_tram = len(trams_tempo) == 1
        main_tram = None
        if un_sol_tram:
            main_tram = trams_tempo[0]
        elif len(trams_tempo) >= 2:
            durada_per = {}
            for t in trams_tempo[1:]:
                clau = (int(t[3]), int(t[4]))
                durada_per[clau] = (durada_per.get(clau, 0.0)
                                    + float(t[1]) - float(t[0]))
            if durada_per:
                clau = max(durada_per, key=durada_per.get)
                candidats = [t for t in trams_tempo[1:]
                             if (int(t[3]), int(t[4])) == clau]
                main_tram = max(candidats,
                                key=lambda t: float(t[1]) - float(t[0]))
        if te_clip:
            num, den = int(tr[3]), int(tr[4])
            unit = vr.unitat_de_tram(tr)
        elif un_sol_tram:
            num, den = int(main_tram[3]), int(main_tram[4])
            unit = bpm_unit_mod.unitat_per_defecte(num, den)
        elif main_tram is not None:
            num, den = int(main_tram[3]), int(main_tram[4])
            unit = vr.unitat_de_tram(main_tram)
        else:
            num, den = int(vr.bpb), int(getattr(vr, "beat_type", 4) or 4)
            unit = bpm_unit_mod.unitat_per_defecte(num, den)
        clip_info = None
        if te_clip:
            clip_info = {"idx": int(idx),
                         "ini": float(tr[0]), "fi": float(tr[1])}
        dlg = dialegs.DialegTempoPerTrams(
            self, durada=durada, num=num, den=den, unit=unit,
            te_clip=te_clip, clip_info=clip_info,
            un_sol_tram=un_sol_tram)
        if dlg.exec_() != QDialog.Accepted:
            return
        cada, tol = dlg.valors()
        beat_unit = dlg.unitat()
        abast = getattr(dlg, "abast", lambda: "tot")()
        motor = getattr(dlg, "motor", lambda: "qm")()
        sens = getattr(dlg, "sensibilitat", lambda: 50.0)()
        mode = getattr(dlg, "mode", lambda: "fixa")()
        if motor == "auto" and mode != "v2":
            motor = "qm"
            self.registra("Auto només s'usa amb el mode v2; uso QM.")
        tol_ms = getattr(dlg, "tolerancia_ms", lambda: 25.0)()
        min_c = getattr(dlg, "min_compassos", lambda: 2)()
        max_c = getattr(dlg, "max_compassos", lambda: 24)()
        if abast == "clip" and not te_clip:
            abast = "tot"
        rang = (float(tr[0]), float(tr[1])) if abast == "clip" else None
        # En «tota la cançó» l'últim tram pot ser fraccionari (com als mapes
        # de referència); en un clip només si és l'últim del mapa.
        es_ultim = True if abast == "tot" else bool(
            idx == len(vr.tempo_trams or []) - 1)
        rang_marcadors = None
        if abast == "tot" and hasattr(vr, "rang_analisi"):
            rang_marcadors = vr.rang_analisi()
        pickup_meter = tail_meter = None
        if abast == "tot" and trams_tempo:
            pickup_meter = (int(trams_tempo[0][3]), int(trams_tempo[0][4]))
            tail_meter = (int(trams_tempo[-1][3]), int(trams_tempo[-1][4]))
        if abast == "clip":
            num, den = int(tr[3]), int(tr[4])
            bpm_hint = float(tr[2])
        elif main_tram is not None:
            num, den = int(main_tram[3]), int(main_tram[4])
            bpm_hint = float(main_tram[2])
        else:
            num, den = int(vr.bpb), int(getattr(vr, "beat_type", 4) or 4)
            bpm_hint = self._transport_bpm()
        # Si s'ha obert amb un clip però s'ha triat «tota la cançó», el pols
        # per defecte és el del tram principal (el del clip pot no encaixar-hi).
        # Amb un sol tram no es canvia: eixe tram és tot el mapa.
        if abast == "tot" and te_clip and not un_sol_tram:
            if main_tram is not None:
                beat_unit = vr.unitat_de_tram(main_tram)
            else:
                beat_unit = bpm_unit_mod.unitat_per_defecte(num, den)
        meter_regions = None
        lead_in = None
        body_trams = trams_tempo
        if abast == "tot" and mode == "v2" and rang_marcadors:
            t0_lead = float(rang_marcadors[0])
            if (len(trams_tempo) > 1
                    and abs(float(trams_tempo[0][0])) <= 1e-6
                    and abs(float(trams_tempo[0][1]) - t0_lead) <= 1e-3):
                first = trams_tempo[0]
                lead_in = (0.0, t0_lead, float(first[2]), int(first[3]),
                           int(first[4]), vr.unitat_de_tram(first),
                           getattr(first, "agrupacio", "") or "")
                body_trams = trams_tempo[1:]
            elif t0_lead > 1e-6 and trams_tempo:
                try:
                    parts = tempo_map.parteix_tram_marcador(
                        trams_tempo, t0_lead, durada, recalculca=True,
                        permissiu=True, permet_ultim_fraccionari=True)
                except ValueError:
                    parts = []
                if len(parts) > len(trams_tempo):
                    first = parts[0]
                    if (abs(float(first[0])) <= 1e-6
                            and abs(float(first[1]) - t0_lead) <= 1e-3):
                        lead_in = (
                            0.0, t0_lead, float(first[2]), int(first[3]),
                            int(first[4]), vr.unitat_de_tram(first),
                            getattr(first, "agrupacio", "") or "")
                        body_trams = parts[1:]
        prefix_trams = []
        if abast == "tot" and mode == "v2" and rang_marcadors:
            t0_lead = float(rang_marcadors[0])
            if t0_lead > 1e-6:
                try:
                    parts = tempo_map.parteix_tram_marcador(
                        trams_tempo, t0_lead, durada, recalculca=True,
                        permissiu=True, permet_ultim_fraccionari=True)
                except ValueError:
                    parts = []
                if parts:
                    prefix_trams = [
                        p for p in parts
                        if float(p[1]) <= t0_lead + 1e-3]
                    if (not prefix_trams
                            or abs(float(prefix_trams[-1][1]) - t0_lead)
                            > 1e-3):
                        prefix_trams = []
        if abast == "tot":
            t0_reg = float(rang_marcadors[0]) if rang_marcadors else 0.0
            t1_reg = float(rang_marcadors[1]) if rang_marcadors else durada
            clip_regions = [
                (float(t[0]), float(t[1]), int(t[3]), int(t[4]),
                 vr.unitat_de_tram(t), getattr(t, "agrupacio", "") or "")
                for t in body_trams]
            marques_regions = marcadors_mod.regions_compas(
                getattr(vr, "marcadors", ()),
                getattr(vr, "marcador_tipus", {}) or {},
                getattr(vr, "marcador_text", {}) or {},
                durada, t0=t0_reg, t1=t1_reg)
            raw_regions = marcadors_mod.combina_regions_compas(
                marques_regions, clip_regions, t0_reg, t1_reg)
            meter_regions = tempo_mod.normalitza_regions_compas(
                raw_regions, durada, num, den, beat_unit)
        self._atura_si_sona("detecció de tempo per trams")
        b = self.opcions.get("bpm", {})
        abast_txt = "clip seleccionat" if abast == "clip" else "tota la cançó"
        if mode == "adaptatiu":
            grid_txt = (f"adaptatiu · deriva ≤ {float(tol_ms):.0f} ms · "
                        f"{int(min_c)}–{int(max_c)} compassos")
        elif mode == "v2":
            grid_txt = (f"classificador v2 · {float(tol_ms):.0f} ms · "
                        f"{int(min_c)}–{int(max_c)} compassos · "
                        f"rang {'marcadors' if rang_marcadors else 'complet'}")
        elif mode == "encaix":
            grid_txt = f"encaixa a beats (minimax) · cada {cada} compassos"
        else:
            grid_txt = f"1 BPM cada {cada} compassos · fusió {tol * 100:.3f} %"
        self.registra(f"Detectant el tempo per trams ({abast_txt}; "
                      f"{grid_txt}, motor {motor} · "
                      f"sensibilitat {float(sens):.0f}/100, pols "
                      f"{beat_unit})…")
        # La graella de beats vigent (detectada i, si cal, editada) és la
        # font del mapa. Si no n'hi ha, el fil detectarà l'àudio com sempre.
        beats_vigents = [float(t) for t in
                         (getattr(vr, "qm_beats", None) or ())]
        down_vigents = [float(t) for t in
                        (getattr(vr, "qm_downbeats", None) or ())]
        fil = FilTempoTrams(
            wav, durada, num, den, cada, tol, bpm_min=b.get("min"),
            bpm_max=b.get("max"),
            preferit=(b.get("pref_min"), b.get("pref_max")),
            beat_unit=beat_unit, parent=self, motor=motor,
            sensibilitat=float(sens), abast=abast, rang=rang, idx=idx,
            es_ultim=es_ultim, bpm_hint=bpm_hint, mode=mode,
            tolerancia_ms=float(tol_ms), min_compassos=int(min_c),
            max_compassos=int(max_c), rang_marcadors=rang_marcadors,
            pickup_meter=pickup_meter, tail_meter=tail_meter,
            meter_regions=meter_regions, lead_in=lead_in,
            beats=beats_vigents or None,
            downbeats=down_vigents or None, preview=True,
            beats_unit=getattr(vr, "_beats_unit", None),
            prefix_trams=prefix_trams)
        fil.feta.connect(self._tempo_trams_fet)
        fil.missatge.connect(self._progres_trams_missatge)
        fil.cancelat.connect(self._tempo_trams_cancelat)
        fil.finished.connect(
            lambda f=fil: self._tanca_fil_trams(f))
        self._fil_trams = fil
        dlg = dialegs.DialegProgresTempo(self)
        dlg.cancelat.connect(fil.cancel_la)
        self._dlg_progres_trams = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()
        fil.start()

    def _progres_trams_missatge(self, text):
        """El log del fil també alimenta el popup de progrés."""
        self.registra(text)
        dlg = getattr(self, "_dlg_progres_trams", None)
        if dlg is not None:
            try:
                dlg.set_missatge(text)
            except RuntimeError:
                pass

    def _tempo_trams_cancelat(self):
        self.registra("Tempo per trams: detecció cancel·lada")
        self.statusBar().showMessage(
            "Detecció de tempo per trams cancel·lada", 6000)

    def _tanca_progres_trams(self):
        """Tanca el popup de progrés (idempotent)."""
        dlg = getattr(self, "_dlg_progres_trams", None)
        self._dlg_progres_trams = None
        if dlg is not None:
            try:
                dlg.marca_acabat()
                dlg.accept()
                dlg.deleteLater()
            except RuntimeError:
                pass

    def _tanca_fil_trams(self, fil):
        self._tanca_progres_trams()
        if getattr(self, "_fil_trams", None) is fil:
            self._fil_trams = None
        fil.deleteLater()

    def _confirma_previsio_tempo(self, trams, base, abast, visualitza=True,
                                  prefix=None, t0=None):
        """Previsualitza la proposta al timeline i demana confirmació.

        La graella i la pista de BPM/compàs es pinten temporalment amb el mapa
        proposat, sense tocar el model ni els CSV. En tancar el diàleg es
        restaura la vista real; si l'usuari accepta, després s'aplica el mapa.
        """
        from PyQt5.QtWidgets import QMessageBox
        if not trams:
            return True
        vis_trams = list(trams)
        if prefix and t0 is not None:
            vis_trams = (list(prefix)
                         + [t for t in trams
                            if float(t[0]) >= float(t0) - 1e-6])
        vr = getattr(self, "visor_ref", None)
        previsualitzat = False
        try:
            if vr is not None and visualitza:
                from app import tempo_map as tempo_map_mod
                mapa = tempo_map_mod.TempoMap(vis_trams)
                primer = vis_trams[0]
                try:
                    unit = vr.unitat_objectiu()
                except (AttributeError, TypeError, ValueError):
                    unit = getattr(vr, "beat_unit", "negra")
                previsualitzat = True
                vr.timeline.set_tempo_mode(
                    True, float(primer[2]), int(primer[3]),
                    int(primer[4]), mapa=mapa, bpm_unit=unit,
                    tempo_trams=list(trams))
        except Exception as e:  # noqa: BLE001
            self.registra(f"previsualització de tempo: {e}")
        bpms = [float(t[2]) for t in vis_trams]
        n = len(vis_trams)
        primer = float(vis_trams[0][0])
        ultim = float(vis_trams[-1][1])
        text = (
            f"Proposta de mapa de tempo ({abast}):\n\n"
            f"· {n} tram(s)\n"
            f"· BPM {min(bpms):.2f}–{max(bpms):.2f}"
            + (f" (base {float(base):.2f})" if base is not None else "")
            + f"\n· rang {primer:.3f}–{ultim:.3f} s\n\n"
            + ("La graella del darrere és la proposta (encara no desada).\n"
               if visualitza else "")
            + "Si acceptes, es desarà el mapa i es podrà desfer amb Ctrl+Z.")
        resp = QMessageBox.Cancel
        try:
            resp = QMessageBox.question(
                self, "Proposta de mapa de tempo", text,
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
        finally:
            if previsualitzat:
                try:
                    vr._actualitza_temps()
                except (AttributeError, RuntimeError):
                    pass
        return resp == QMessageBox.Yes

    def _completa_mapa_extrems(self, vr, trams, t0, t1, res):
        """Completa un mapa detectat dins del rang amb el que hi ha fora.

        Prioritat A: conservar els trams del model que ja ocupen les zones
        exteriors. Si no n'hi ha, es reconstrueixen amb la lògica de pickup i
        cua de v2, sense tornar a detectar l'àudio.
        """
        t0 = float(t0)
        t1 = float(t1)
        trams = [mapa_tempo.des_de_tupla(t) for t in (trams or ())]
        durada = float(vr.audio["durada"])
        actuals = [mapa_tempo.des_de_tupla(t)
                   for t in (getattr(vr, "tempo_trams", None) or ())]

        def _retalla(tr, ini, fi):
            return mapa_tempo.TramMapa(
                float(ini), float(fi), float(tr.bpm), tr.tipus,
                tr.compassos, tr.agrupacio, None, tr.beat_unit)

        cap = []
        cua = []
        for tr in actuals:
            ini, fi = float(tr.ini), float(tr.fi)
            if fi <= t0 + 1e-6:
                cap.append(tr)
            elif ini >= t1 - 1e-6:
                cua.append(tr)
            else:
                if ini < t0 - 1e-6:
                    cap.append(_retalla(tr, ini, t0))
                if fi > t1 + 1e-6:
                    cua.append(_retalla(tr, t1, fi))

        if not cap and t0 > 1e-6:
            lead = (res or {}).get("lead_in")
            if lead:
                cap = [mapa_tempo.TramMapa(
                    0.0, t0, float(lead[2]), "normal",
                    f"{int(lead[3])}/{int(lead[4])}",
                    lead[6] if len(lead) > 6 else "", None,
                    lead[5] if len(lead) > 5 else None)]
            elif trams:
                first = trams[0]
                pm = (res or {}).get("pickup_meter") or (
                    int(first.num), int(first.den))
                cap = [mapa_tempo.TramMapa(
                    0.0, t0, float(first.bpm), "normal",
                    f"{int(pm[0])}/{int(pm[1])}", first.agrupacio, None,
                    first.beat_unit)]

        if not cua and t1 < durada - 1e-6 and trams:
            last = trams[-1]
            tm = (res or {}).get("tail_meter") or (
                int(last.num), int(last.den))
            cua = [mapa_tempo.TramMapa(
                t1, durada, float(last.bpm), "normal",
                f"{int(tm[0])}/{int(tm[1])}", last.agrupacio, None,
                last.beat_unit)]

        return list(cap) + list(trams) + list(cua)

    def _tempo_trams_fet(self, res):
        """Arriba el mapa de tempo per trams.

        «Mostra els beats» i «aplica el mapa» comparteixen **un sol desfer**.
        En mode clip només es reemplaça el tram seleccionat (amb les seues
        fronteres fixes); la resta del mapa no es toca.
        """
        vr = getattr(self, "visor_ref", None)
        trams = (res or {}).get("trams") or []
        base = (res or {}).get("bpm_base")
        abast = (res or {}).get("abast") or "tot"
        if (res or {}).get("preview") and trams:
            if not self._confirma_previsio_tempo(
                    trams, base,
                    "clip seleccionat" if abast == "clip" else "tota la cançó",
                    visualitza=(abast == "tot"),
                    prefix=(res or {}).get("prefix_trams"),
                    t0=(res or {}).get("t0")):
                self.registra("proposta de mapa de tempo cancel·lada")
                return
        if vr is None or not trams:
            self.avisa_info("Tempo per trams",
                            "No s'ha pogut construir el mapa de tempo "
                            "(potser l'àudio no té pols clar).")
            return
        beats = [float(t) for t in ((res or {}).get("beats") or ())]
        downbeats = [float(t) for t in ((res or {}).get("downbeats") or ())]
        rang = (res or {}).get("rang")
        idx = (res or {}).get("idx")
        if abast == "clip" and rang is not None and idx is not None:
            actuals = list(vr.tempo_trams or [])
            idx = int(idx)
            if not (0 <= idx < len(actuals)):
                self.avisa_info(
                    "Tempo per trams",
                    "El clip seleccionat ja no existeix; no s'ha aplicat res.")
                return
            ini, fi = float(rang[0]), float(rang[1])
            parent = mapa_tempo.des_de_tupla(actuals[idx])
            sub = [mapa_tempo.TramMapa(
                float(t[0]), float(t[1]), float(t[2]), parent.tipus,
                f"{int(t[3])}/{int(t[4])}", parent.agrupacio, None,
                parent.beat_unit) for t in trams]
            nous = actuals[:idx] + sub + actuals[idx + 1:]
            beats_mostrar = self._fusiona_beats_rang(
                list(getattr(vr, "qm_beats", None) or ()), beats, ini, fi)
            down_mostrar = self._fusiona_beats_rang(
                list(getattr(vr, "qm_downbeats", None) or ()),
                downbeats, ini, fi)
        else:
            regs = (res or {}).get("meter_regions") or []
            lead = (res or {}).get("lead_in")
            rang_detectat = (res or {}).get("rang_detectat")
            prefix = ([] if rang_detectat
                      else list((res or {}).get("prefix_trams") or ()))
            t0_pref = (res or {}).get("t0")
            if t0_pref is None and prefix:
                t0_pref = float(prefix[-1][1])
            def _regio_de(t):
                if (lead and float(t[0]) <= 1e-6
                        and abs(float(t[1]) - float(lead[1])) <= 1e-3):
                    return (lead[0], lead[1], lead[3], lead[4],
                            lead[5], lead[6])
                for reg in regs:
                    if (float(reg[0]) - 1e-6 <= float(t[0])
                            < float(reg[1]) - 1e-6):
                        return reg
                if regs:
                    return regs[-1]
                return (float(t[0]), float(t[1]), int(t[3]),
                        int(t[4]), "", "")
            nous = list(prefix)
            for t in trams:
                if (prefix and t0_pref is not None
                        and float(t[0]) < float(t0_pref) - 1e-6):
                    # El prefix ja ve del mapa vigent i no es reconstrueix.
                    continue
                if (regs or lead) and trams:
                    reg = _regio_de(t)
                    nous.append(mapa_tempo.TramMapa(
                        float(t[0]), float(t[1]), float(t[2]), "normal",
                        f"{int(t[3])}/{int(t[4])}", reg[5], None, reg[4]))
                else:
                    nous.append(t)
            if rang_detectat:
                nous = self._completa_mapa_extrems(
                    vr, nous, float(rang_detectat[0]),
                    float(rang_detectat[1]), res)
            beats_mostrar = beats
            down_mostrar = downbeats
        beats_abans = list(getattr(vr, "qm_beats", None) or ())
        down_abans = list(getattr(vr, "qm_downbeats", None) or ())
        manual_abans = bool(getattr(vr, "_beats_manual", False))
        unit_abans = getattr(vr, "_beats_unit", None)
        mostra = bool(beats_mostrar or down_mostrar)
        vr._undo_marca()
        if mostra:
            self._posa_beats_analisi(
                vr, beats_mostrar, down_mostrar,
                beat_unit=(res or {}).get("beat_unit"), manual=None)
        ok = vr.aplica_tempo_validat(
            nous, "Mapa de tempo per trams", ignora_bloquejos=True)
        if not ok and mostra:
            # Revertim l'overlay perquè el desfer reflectisca «no ha canviat
            # res» (l'operació és atòmica).
            self._posa_beats_analisi(
                vr, beats_abans, down_abans,
                beat_unit=unit_abans, manual=manual_abans)
        vr._undo_commit()
        if not ok:
            self.avisa_info("Tempo per trams",
                            "El mapa detectat no ha passat la validació de "
                            "compassos: no s'ha aplicat.")
            return
        self._sincronitza_temps_del_visor()
        if abast == "clip":
            # Mantín el clip re-seleccionat perquè el pròxim «Detecta el
            # tempo per trams» torne a oferir l'abast «clip».
            try:
                vr.timeline.select_clip("tempo", int(idx))
            except (RuntimeError, AttributeError):
                pass
        if mostra:
            # Coherència amb F7: el Snap QM, el `+` i el snap de marcadors
            # lligen `_beats_actuals`/`projecte.dades`, no `vr.qm_beats`.
            info = dict(getattr(self, "_beats_actuals", None) or {})
            info.update({
                "motor": (res or {}).get("motor"),
                "sensibilitat": (res or {}).get("sensibilitat"),
                "mode": "trams",
                "bpm": base,
                "beat_unit": (res or {}).get("beat_unit"),
                "beats": [float(x) for x in beats_mostrar],
                "downbeats": [float(x) for x in down_mostrar],
                "manual": bool(getattr(vr, "_beats_manual", False)),
            })
            self._beats_actuals = info
            if self.projecte is not None:
                dades = dict(
                    self.projecte.dades.get("analisi_beats") or {})
                dades.update(info)
                self.projecte.dades["analisi_beats"] = dades
                self._marca_dirty()
        bpms = sorted({round(float(t[2]), 2) for t in nous})
        abast_txt = (f"clip {idx + 1}" if abast == "clip"
                     else "tota la cançó")
        self.registra(
            f"mapa de tempo per trams ({abast_txt}): {len(nous)} trams, "
            f"BPM base {base if base is None else round(base, 2)}"
            f" (rang {bpms[0]}–{bpms[-1]})")
        self.statusBar().showMessage(
            f"Tempo per trams: mapa aplicat ({len(nous)} trams)", 6000)

    def _detecta_tempo_mapa(self):
        """Acció de menú: infereix el mapa i avisa per pantalla si cal."""
        self.detecta_tempo_mapa(avis=True)

    def _quantitza_ui(self):
        """Quantitza el model: abast + graella d'acords/estructura."""
        vr = self.visor_ref
        if vr is None:
            self.avisa_info("Auto Chords", "Obre un àudio primer.")
            return
        if not getattr(vr, "tempo_fix", False):
            self.avisa_info("Auto Chords",
                            "La quantització necessita el mode BPM · compàs.")
            return
        sel = vr.timeline.selected_keys()
        te_ac = any(k == "chord" for k, _i in sel)
        te_es = any(k == "section" for k, _i in sel)
        abast = "seleccio" if (te_ac or te_es) else "tot"
        dlg = dialegs.DialegQuantitza(
            self, abast=abast, te_acords=te_ac, te_seccions=te_es)
        if dlg.exec_() != QDialog.Accepted:
            return
        n = vr.quantitza(dlg.abast(), dlg.grid_acords(),
                         dlg.grid_estructura())
        if n:
            self.registra(f"quantització: {n} clip(s) "
                          f"(abast: {dlg.abast()})")

    # -- eina del timeline + abast del rang ----------------------------------
    def _replica_eina(self):
        """Aplica al visor les opcions vigents d'eina i d'abast del rang."""
        vr = getattr(self, "visor_ref", None)
        if vr is None:
            return
        marc = bool(getattr(self, "b_eina", None) is not None
                    and self.b_eina.isChecked())
        vr.timeline.set_tool("marc" if marc else "intel·ligent")


    def _canvia_eina(self, activat):
        """Commutador d'eina del timeline: intel·ligent ⇄ marc."""
        marc = bool(activat)
        if (getattr(self, "a_eina_marc", None) is not None
                and self.a_eina_marc.isChecked() != marc):
            self.a_eina_marc.setChecked(marc)       # propaga via `triggered`
        self.b_eina.setText("Eina: selecció" if marc else "Eina: intel·ligent")
        self._replica_eina()
        self.registra("eina del timeline: "
                      + ("marc (rubber-band)" if marc else "intel·ligent"))

    def _toggle_eina_marc(self, activat):
        """El menú «Selecciona» i el botó de la barra comparteixen estat."""
        if self.b_eina.isChecked() != bool(activat):
            self.b_eina.setChecked(bool(activat))   # dispara `_canvia_eina`

    def _toggle_eina_tecla(self):
        """Drecera `E`: commuta l'eina del timeline (intel·ligent ⇄ marc).

        És un **toggle** (no un on/off): cada pulsació canvia d'estat, i per
        defecte sempre s'arrenca en «intel·ligent».
        """
        if hasattr(self, "b_eina"):
            self.b_eina.setChecked(not self.b_eina.isChecked())


    def _loop_actiu(self, minim=1.0):
        """Rang A–B del visor si serveix com a selecció, o `None`.

        Basta que A i B estiguen marcats: **no cal** que el loop estiga
        sonant (es pot detectar amb el transport parat). `minim` descarta
        rangs massa curts per a un BPM fiable.
        """
        vr = getattr(self, "visor_ref", None)
        if vr is None:
            return None
        a = getattr(vr, "loop_a", None)
        b = getattr(vr, "loop_b", None)
        if a is None or b is None:
            return None
        a, b = sorted((float(a), float(b)))
        if b - a < float(minim):
            return None
        return (max(0.0, a), b)

    # ---- Drag & drop d'àudio des de l'explorador de fitxers -----------------
    def dragEnterEvent(self, ev):
        if not self._drag_entra(ev):
            super().dragEnterEvent(ev)

    def dragMoveEvent(self, ev):
        if not self._drag_mou(ev):
            super().dragMoveEvent(ev)

    def dragLeaveEvent(self, ev):
        self.statusBar().clearMessage()
        super().dragLeaveEvent(ev)

    def dropEvent(self, ev):
        if not self._drag_deixa(ev):
            super().dropEvent(ev)





    @staticmethod
    def _buida_esdeveniments():
        """Entrega els esdeveniments JA postejats (p. ex. `finished` d'un fil).

        Per què: `QThread.wait()` espera que el fil acabe, però el senyal
        `finished` viatja **postejat** (connexió cua) i es pot entregar molt
        més tard, quan la finestra o el fil ja són destruïts → el slot corre
        sobre un objecte mort (segfault). Entregar-lo ací, amb tot viu, tanca
        el forat. Detectat al CI/teardown dels tests (2026-10-21).
        """
        try:
            QCoreApplication.sendPostedEvents(None, 0)
        except Exception:  # noqa: BLE001 — mai ha de fer fallar el tancament
            pass

    def closeEvent(self, ev):
        """Neteja ordenada abans que Qt destrueixi la finestra.

        Sense això, es destruïa la Finestra amb fils vius (`FeinaExporta`) i el
        reproductor del visor sonant: destrucció en ordre arbitrari = risc
        d'access violation.
        """
        if not self._pot_descartar():
            ev.ignore()
            return
        finestres.desa(self, "Finestra")
        self._tanca_sessio_tap()
        self._tanca_progres_trams()
        ft = getattr(self, "_fil_trams", None)
        try:
            if ft is not None and ft.isRunning():
                ft.cancel_la()
                ft.wait(20000)
        except RuntimeError:
            pass
        self._buida_esdeveniments()
        fa = getattr(self, "_fil_exporta_audio", None)
        try:
            if fa is not None and fa.isRunning():
                fa.wait(20000)
        except RuntimeError:
            pass
        self._buida_esdeveniments()
        fe = getattr(self, "feina_export", None)
        try:
            if fe is not None and fe.isRunning():
                fe.wait(10000)
        except RuntimeError:
            pass
        self._buida_esdeveniments()
        vr = getattr(self, "visor_ref", None)
        if vr is not None:
            try:
                vr.rellotge.stop()
                vr._atura_proc()
            except (RuntimeError, AttributeError):
                pass
        self._neteja_sessio()          # tancament NET: ja no cal recuperar
        super().closeEvent(ev)



def main():
    # A Windows la consola sol ser cp1252 i els missatges porten emojis i
    # fletxes: sense això un simple print() peta amb UnicodeEncodeError
    # (trobat al CI amb test_exporta_includes_both_acord_and_structure_wavs).
    for _flux in (sys.stdout, sys.stderr):
        try:
            _flux.reconfigure(errors="replace")
        except (AttributeError, ValueError, OSError):
            pass
    logger = setup_logging(DEFAULT_LOG_PATH)
    logger.info("Inici de l'aplicació | argv=%s cwd=%s", sys.argv, os.getcwd())
    activa_faulthandler(DEFAULT_LOG_PATH, logger)

    lock_file = plataforma.obre_fitxer_instancia()
    if lock_file is None:
        logger.warning("No s'ha pogut crear el fitxer de bloqueig d'instància "
                       "única; s'aborta.")
        print("[main] No s'ha pogut crear el bloqueig d'instància única; "
              "s'aborta.", file=sys.stderr)
        return 1
    if not plataforma.bloqueja_instancia_unica(lock_file):
        logger.warning("Ja hi ha una instància d'Auto Chords en execució; s'aborta la segona.")
        print("[main] Auto Chords ja està en execució; no es permet iniciar-ne una segona instància.", file=sys.stderr)
        lock_file.close()
        return 1

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(FOSC)
    app.setWindowIcon(icones.icona_app())
    w = Finestra()
    w.show()
    # Smoke test del CI (AUTO_CHORDS_SMOKE=1): la finestra s'ha creat i mostrat
    # → ho deixem al log i sortim sols. Permet validar que l'app EMPAQUETADA
    # arrenca de debò (dyld, plugins de Qt, dades…) sense necessitar GUI.
    if os.environ.get("AUTO_CHORDS_SMOKE") == "1":
        logger.info("SMOKE: finestra principal creada correctament")
        # Comprovació del MOTOR D'ÀUDIO dins l'app EMPAQUETADA (mac/win): que
        # `sounddevice`/PortAudio es pugui IMPORTAR i carregar de debò (no només
        # que el fitxer hi sigui). Si falla, ho diem ben clar al log.
        if plataforma.usa_audio_natiu():
            try:
                import sounddevice as sd      # carrega PortAudio (cffi)
                try:
                    pv = sd.get_portaudio_version()[1]
                except Exception:  # noqa: BLE001
                    pv = "?"
                try:
                    nd = len(sd.query_devices())   # pot ser 0 en headless: no és error
                except Exception:  # noqa: BLE001
                    nd = -1
                logger.info("SMOKE: audio OK — sounddevice %s · PortAudio %s · "
                            "%d dispositius", sd.__version__, pv, nd)
            except Exception as e:  # noqa: BLE001
                logger.error("SMOKE: AUDIO ERROR — no s'ha pogut carregar "
                             "sounddevice/PortAudio: %s", e)
        QTimer.singleShot(1500, app.quit)
    else:
        w._comprova_recuperacio()
    try:
        sys.exit(app.exec_())
    finally:
        logger.info("Sortida de l'aplicació")
        # Només alliberem el bloqueig: NO esborrem el fitxer (esborrar-lo
        # podria crear una carrera entre instàncies: una altra instància
        # podria obrir el fitxer nou mentre aquesta encara el té bloquejat).
        plataforma.desbloqueja(lock_file)
        lock_file.close()


if __name__ == "__main__":
    raise SystemExit(main())
