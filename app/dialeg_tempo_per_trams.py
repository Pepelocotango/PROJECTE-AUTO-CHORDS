"""Diàlegs de detecció de tempo per trams."""
import time

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QProgressBar, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from app import bpm_unit
from app.finestres import GeometriaMixin
from app.info_box import InfoDialogMixin

DEFECTES_DETECCIO = {
    "cada": 62,
    "tolerancia": 0.5,
    "motor": "qm_beats",
    "mode": "v2",
    "sensibilitat": 50,
    "tolerancia_ms": 80.0,
    "min_compassos": 2,
    "max_compassos": 32,
}


class DialegTempoPerTrams(InfoDialogMixin, GeometriaMixin, QDialog):
    """«Detecta el tempo per trams»: mapa de BPM cada N compassos.

    És l'acció automàtica per a cançons amb **tempo variable**: es detecta un
    BPM cada `cada` compassos i les fronteres cauen sempre en una línia de
    compàs. Per defecte usa **Auto + Classificador v2**, que prova motors i
    unitats i només parteix el mapa si la deriva ho exigeix.

    L'usuari tria l'**abast** (tota la cançó o només el clip de tempo
    seleccionat) i el **motor** de beats (Queen Mary amb compassos, només
    beats, o l'intern), amb la sensibilitat del detector.
    """

    def __init__(self, parent, durada=0.0, num=4, den=4, cada=None,
                 tolerancia=None, unit=None, te_clip=False, clip_info=None,
                 un_sol_tram=False):
        super().__init__(parent)
        if cada is None:
            cada = DEFECTES_DETECCIO["cada"]
        if tolerancia is None:
            tolerancia = DEFECTES_DETECCIO["tolerancia"]
        self.setWindowTitle("Detecta el tempo per trams")
        self.setMinimumWidth(520)
        self.setSizeGripEnabled(False)
        lay = QVBoxLayout(self)
        exp = QLabel(
            "Analitza els temps de la cançó i crea un tram de BPM cada pocs "
            "compassos. Pensat per a temes amb tempo variable (directes, "
            "ritardandos, canvis de secció).")
        exp.setWordWrap(True)
        lay.addWidget(exp)
        form = QFormLayout()

        self.cb_abast = QComboBox()
        self.cb_abast.addItem("Tota la cançó", "tot")
        if te_clip:
            self.cb_abast.addItem("Només el clip de tempo seleccionat", "clip")
        self.cb_abast.setToolTip(
            "Tota la cançó reconstrueix el mapa sencer; el clip seleccionat "
            "només re-segmenta eixe tram i deixa intactes els veïns.")
        form.addRow("Abast:", self.cb_abast)

        self.cb_motor = QComboBox()
        self.cb_motor.addItem("Queen Mary (beats + compassos)", "qm")
        self.cb_motor.addItem("Queen Mary (només beats)", "qm_beats")
        self.cb_motor.addItem("Nostre (tempo.py)", "nostre")
        self.cb_motor.addItem("Auto (prova motors/unitats; v2)", "auto")
        self.cb_motor.setCurrentIndex(
            self.cb_motor.findData(DEFECTES_DETECCIO["motor"]))
        self.cb_motor.setToolTip(
            "Motor que detecta els beats que després es divideixen en trams. "
            "Per defecte «només beats» (qm-tempotracker), que és el que "
            "millor alinea els inicis al corpus. «Auto» prova QM/nostre i "
            "les unitats que encaixen, i tria el millor p95/cobertura; "
            "només s'usa amb el mode v2. «Beats + compassos» genera "
            "downbeats; «nostre» és el motor intern.")
        form.addRow("Motor de beats:", self.cb_motor)

        self.sp_sens = QSlider(Qt.Horizontal)
        self.sp_sens.setRange(0, 100)
        self.sp_sens.setValue(DEFECTES_DETECCIO["sensibilitat"])
        self.sp_sens.setToolTip(
            "Sensibilitat del detector: 0 = estable (menys canvis de tempo), "
            "100 = flexible (accepta més variació).")
        self.lb_sens = QLabel("50 / 100")
        self.sp_sens.valueChanged.connect(
            lambda v: self.lb_sens.setText(f"{v} / 100"))
        form.addRow("Sensibilitat:", self._fila(self.sp_sens, self.lb_sens))

        self.cb_mode = QComboBox()
        self.cb_mode.addItem("Adaptativa (segons la deriva)", "adaptatiu")
        self.cb_mode.addItem("Graella fixa (cada N compassos)", "fixa")
        self.cb_mode.addItem("Encaixa a beats (minimax)", "encaix")
        self.cb_mode.addItem("Classificador v2 (mínim trams)", "v2")
        self.cb_mode.setCurrentIndex(
            self.cb_mode.findData(DEFECTES_DETECCIO["mode"]))
        self.cb_mode.setToolTip(
            "Adaptativa tria trams de durada variable amb deriva màxima. La "
            "graella fixa mesura un BPM cada N compassos. «Encaixa a beats» "
            "fa la mateixa graella però ajusta el BPM de cada tram per "
            "minimax als beats detectats. «Classificador v2» (per defecte) "
            "prova un sol BPM i només parteix si el p95 dels residus ho "
            "exigeix; usa els marcadors d'inici/final i fins a 80 ms.")
        form.addRow("Mode:", self.cb_mode)

        self.sp_eps = QSlider(Qt.Horizontal)
        self.sp_eps.setRange(5, 200)
        self.sp_eps.setValue(int(DEFECTES_DETECCIO["tolerancia_ms"]))
        self.sp_eps.setToolTip(
            "Deriva màxima permesa dins d'un tram (adaptatiu) o marge del "
            "classificador v2. Per defecte 80 ms en v2.")
        self.lb_eps = QLabel(
            f"{int(DEFECTES_DETECCIO['tolerancia_ms'])} ms")
        self.sp_eps.valueChanged.connect(
            lambda v: self.lb_eps.setText(f"{v} ms"))
        self.fila_eps = self._fila(self.sp_eps, self.lb_eps)
        form.addRow("Deriva màxima per tram:", self.fila_eps)

        self.sp_min = QSlider(Qt.Horizontal)
        self.sp_min.setRange(1, 32)
        self.sp_min.setValue(DEFECTES_DETECCIO["min_compassos"])
        self.sp_min.setToolTip(
            "Cap tram no serà més curt que estos compassos (adaptatiu i v2; "
            "evita micro-trams per jitter del detector).")
        self.lb_min = QLabel("2 compassos")
        self.sp_min.valueChanged.connect(self._min_canviat)
        self.sp_min.valueChanged.connect(
            lambda v: self.lb_min.setText(f"{v} compassos"))
        self.fila_min = self._fila(self.sp_min, self.lb_min)
        form.addRow("Mínim de compassos per tram:", self.fila_min)

        self.sp_max = QSlider(Qt.Horizontal)
        self.sp_max.setRange(1, 64)
        self.sp_max.setValue(DEFECTES_DETECCIO["max_compassos"])
        self.sp_max.setToolTip(
            "Cap tram no serà més llarg que estos compassos, encara que la "
            "deriva permeta allargar-lo més (adaptatiu i v2).")
        self.lb_max = QLabel("32 compassos")
        self.sp_max.valueChanged.connect(self._max_canviat)
        self.sp_max.valueChanged.connect(
            lambda v: self.lb_max.setText(f"{v} compassos"))
        self.fila_max = self._fila(self.sp_max, self.lb_max)
        form.addRow("Màxim de compassos per tram:", self.fila_max)

        self.sp_cada = QSlider(Qt.Horizontal)
        self.sp_cada.setRange(1, 64)
        self.sp_cada.setValue(max(1, int(cada)))
        self.sp_cada.setToolTip(
            "Cada quants compassos es mesura un BPM nou (graella fixa i "
            "encaixa). Un valor alt fa menys trams (més constant); un de "
            "baix dona més precisió però més trams.")
        self.lb_cada = QLabel(f"{max(1, int(cada))} compassos")
        self.sp_cada.valueChanged.connect(
            lambda v: self.lb_cada.setText(f"{v} compassos"))
        self.fila_cada = self._fila(self.sp_cada, self.lb_cada)
        form.addRow("Nova mesura cada:", self.fila_cada)

        # Fusió: 0–1000 (xifra en mil·lèsimes de %, màxim 1,000 %).
        self.sp_tol = QSlider(Qt.Horizontal)
        self.sp_tol.setRange(0, 1000)
        _tol_v = self._tol_slider(tolerancia)
        self.sp_tol.setValue(_tol_v)
        self.sp_tol.setToolTip(
            "Els trams veïns amb menys diferència de BPM es fusionen en un de "
            "sol (graella fixa i encaixa). Per defecte 0,500 %; es pot "
            "apujar fins a 1,000 % o baixar per conservar canvis petits.")
        self.lb_tol = QLabel(f"{_tol_v / 1000.0:.3f} %")
        self.sp_tol.valueChanged.connect(
            lambda v: self.lb_tol.setText(f"{v / 1000.0:.3f} %"))
        self.fila_tol = self._fila(self.sp_tol, self.lb_tol)
        form.addRow("Fusiona si el BPM difereix menys de:", self.fila_tol)

        self.cb_unitat = QComboBox()
        self.cb_unitat.setToolTip(
            "Figura que segueix el detector de beats. En 2/2 pot ser blanca "
            "o negra; en 3/8, corxera o negra amb punt. Si no ho tens clar, "
            "deixa la unitat per defecte del compàs.")
        for _clau, _et in bpm_unit.opcions():
            if bpm_unit.encaixa_en_compas(_clau, int(num), int(den)):
                self.cb_unitat.addItem(_et, _clau)
        _unit = bpm_unit.normalitza(
            unit or bpm_unit.unitat_per_defecte(int(num), int(den), ""))
        _idx = self.cb_unitat.findData(_unit)
        if _idx < 0:
            _idx = 0
        if _idx >= 0:
            self.cb_unitat.setCurrentIndex(_idx)
        form.addRow("Pols que segueix el detector:", self.cb_unitat)
        lay.addLayout(form)

        self.lb_mode_ajuda = QLabel()
        self.lb_mode_ajuda.setObjectName("secundari")
        self.lb_mode_ajuda.setWordWrap(True)
        self.lb_mode_ajuda.setFixedHeight(36)
        self.lb_mode_ajuda.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        lay.addWidget(self.lb_mode_ajuda)
        self.cb_mode.currentIndexChanged.connect(self._actualitza)
        self._actualitza()

        botons = QDialogButtonBox(QDialogButtonBox.Ok
                                  | QDialogButtonBox.Cancel)
        botons.button(QDialogButtonBox.Ok).setText("Detecta")
        botons.button(QDialogButtonBox.Ok).setToolTip("Detecta el mapa de tempo per trams amb els parametres triats.")
        botons.button(QDialogButtonBox.Ok).setDefault(True)
        botons.button(QDialogButtonBox.Cancel).setText("Cancel·la")
        botons.button(QDialogButtonBox.Cancel).setToolTip("Cancel.la i tanca sense detectar.")
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        lay.addWidget(botons)

        # Espai d'informació FIX sota els botons: evita que la finestra es
        # redimensione en obrir-se amb/sense clip o en canviar el text.
        self.lb_info = QLabel()
        self.lb_info.setObjectName("secundari")
        self.lb_info.setWordWrap(True)
        self.lb_info.setFixedHeight(48)
        self.lb_info.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.lb_info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.lb_info)
        _txt = (f"Durada del tema: {float(durada):.2f}s · compàs "
                f"{int(num)}/{int(den)}")
        if te_clip and clip_info and "ini" in clip_info and "fi" in clip_info:
            _txt += (f"\nClip seleccionat: {float(clip_info['ini']):.2f}–"
                     f"{float(clip_info['fi']):.2f}s")
        self.lb_info.setText(_txt)
        if te_clip:
            self.cb_abast.setCurrentIndex(self.cb_abast.findData("clip"))
        self.adjustSize()

    @staticmethod
    def _fila(slider, etiqueta):
        cont = QWidget()
        h = QHBoxLayout(cont)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(slider, 1)
        h.addWidget(etiqueta)
        return cont

    def _actualitza(self):
        """Activa només els paràmetres que usa el mode triat."""
        mode = self.mode()
        adapt = mode == "adaptatiu"
        v2 = mode == "v2"
        self.fila_eps.setEnabled(adapt or v2)
        self.fila_min.setEnabled(adapt or v2)
        self.fila_max.setEnabled(adapt or v2)
        self.fila_cada.setEnabled(not adapt and not v2)
        self.fila_tol.setEnabled(not adapt and not v2)
        if v2 and self.sp_eps.value() == 25:
            self.sp_eps.setValue(80)
        if adapt:
            self.lb_mode_ajuda.setText(
                "S'usen: deriva màxima i mínim/màxim de compassos. "
                "«Nova mesura cada» i «Fusió» no s'apliquen en adaptatiu.")
        elif v2:
            self.lb_mode_ajuda.setText(
                "Classificador v2: p95 de residus i cobertura; parteix només "
                "si cal. Usa inici/final d'anàlisi. 80 ms; «Nova mesura» "
                "i «Fusió» no s'apliquen.")
        elif mode == "encaix":
            self.lb_mode_ajuda.setText(
                "S'usen: «Nova mesura cada» i «Fusió»; el BPM de cada tram "
                "s'ajusta per minimax als beats. Deriva/mín/màx no s'apliquen.")
        else:
            self.lb_mode_ajuda.setText(
                "S'usen: «Nova mesura cada» i «Fusió». Deriva/mín/màx no "
                "s'apliquen.")

    def _min_canviat(self, v):
        if v > self.sp_max.value():
            self.sp_max.setValue(v)

    def _max_canviat(self, v):
        if v < self.sp_min.value():
            self.sp_min.setValue(v)

    @staticmethod
    def _tol_slider(valor):
        """Percent (ja en %) → valor del slider (0–1000 = 0–1,000 %)."""
        try:
            v = float(valor)
        except (TypeError, ValueError):
            v = 0.5
        return max(0, min(1000, int(round(max(0.0, min(1.0, v)) * 1000))))

    def valors(self):
        """`(cada_compassos, tolerancia_fraccio)`."""
        return (int(self.sp_cada.value()),
                float(self.sp_tol.value()) / 100000.0)

    def unitat(self):
        """Unitat del beat que segueix el detector."""
        return self.cb_unitat.currentData() or bpm_unit.DEFECTE

    def abast(self):
        """`"tot"` o `"clip"`."""
        return self.cb_abast.currentData() or "tot"

    def motor(self):
        """`"qm"`, `"qm_beats"`, `"nostre"` o `"auto"` (només mode v2)."""
        return self.cb_motor.currentData() or "qm_beats"

    def sensibilitat(self):
        """Sensibilitat del detector (0–100)."""
        return float(self.sp_sens.value())

    def mode(self):
        """`"adaptatiu"`, `"fixa"`, `"encaix"` o `"v2"`."""
        return self.cb_mode.currentData() or "adaptatiu"

    def tolerancia_ms(self):
        """Deriva màxima per tram en mil·lisegons."""
        return float(self.sp_eps.value())

    def min_compassos(self):
        """Mínim de compassos per tram."""
        return int(self.sp_min.value())

    def max_compassos(self):
        """Màxim de compassos per tram (mai menor que el mínim)."""
        return max(self.min_compassos(), int(self.sp_max.value()))


class DialegProgresTempo(QDialog):
    """Finestra de progrés mentre corre «Detecta el tempo per trams».

    És **window-modal** (bloqueja la finestra principal, no l'app) i mostra
    una barra indeterminada, el temps transcorregut i l'últim missatge del
    motor. Es tanca sola en acabar o en cancel·lar; el botó de cancel·lar és
    cooperatiu: el fil acaba el pas actual (el Vamp no es pot interrompre) i
    després s'atura.
    """
    cancelat = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Detecta el tempo per trams")
        self.setWindowModality(Qt.WindowModal)
        self.setModal(True)
        self.setMinimumWidth(460)
        self.setSizeGripEnabled(False)
        lay = QVBoxLayout(self)
        self.lb_estat = QLabel("Preparant la detecció…")
        self.lb_estat.setWordWrap(True)
        self.lb_estat.setFixedHeight(48)
        self.lb_estat.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        lay.addWidget(self.lb_estat)
        self.barra = QProgressBar()
        self.barra.setRange(0, 0)
        self.barra.setTextVisible(False)
        lay.addWidget(self.barra)
        self.lb_temps = QLabel("0 s")
        self.lb_temps.setObjectName("secundari")
        lay.addWidget(self.lb_temps)
        nota = QLabel(
            "La finestra es tancarà sola quan acabe. El botó «Cancel·la» "
            "atura la detecció en acabar el pas actual.")
        nota.setObjectName("secundari")
        nota.setWordWrap(True)
        lay.addWidget(nota)
        fila = QHBoxLayout()
        fila.addStretch(1)
        self.bt_cancel = QPushButton("Cancel·la")
        self.bt_cancel.setToolTip(
            "Atura la detecció en acabar el pas actual i tanca la finestra.")
        self.bt_cancel.clicked.connect(self._cancel)
        fila.addWidget(self.bt_cancel)
        lay.addLayout(fila)
        self._t0 = time.monotonic()
        self._base = "Preparant la detecció…"
        self._acabat = False
        self._cancelat = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._actualitza)
        self._timer.start(1000)
        self._actualitza()

    def set_missatge(self, text):
        """Actualitza el missatge sense allargar la finestra."""
        if self._acabat or self._cancelat:
            return
        t = str(text or "").strip()
        if t:
            self._base = t
            self.lb_estat.setText(t)

    def _actualitza(self):
        self.lb_temps.setText(f"{int(time.monotonic() - self._t0)} s")

    def _cancel(self):
        if self._acabat or self._cancelat:
            return
        self._cancelat = True
        self._base = "Aturant… (s'acabarà el pas actual)"
        self.lb_estat.setText(self._base)
        self.bt_cancel.setEnabled(False)
        self.cancelat.emit()

    def marca_acabat(self):
        """El fil ha acabat: deixa tancar la finestra."""
        self._acabat = True
        self._timer.stop()
        self.bt_cancel.setEnabled(False)

    def closeEvent(self, ev):
        # La X no ha de deixar el fil orfe: equival a cancel·lar.
        if not self._acabat:
            ev.ignore()
            self._cancel()
        else:
            super().closeEvent(ev)
