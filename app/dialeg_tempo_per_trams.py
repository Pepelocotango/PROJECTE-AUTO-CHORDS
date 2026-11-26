"""Diàleg de detecció de tempo per trams."""
from PyQt5.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
    QLabel, QSpinBox, QVBoxLayout,
)

from app import bpm_unit
from app.finestres import GeometriaMixin
from app.info_box import InfoDialogMixin

class DialegTempoPerTrams(InfoDialogMixin, GeometriaMixin, QDialog):
    """«Detecta el tempo per trams»: mapa de BPM cada N compassos.

    És l'acció automàtica per a cançons amb **tempo variable**: es detecta un
    BPM cada `cada` compassos (per defecte 4) i les fronteres cauen sempre en
    una línia de compàs. Els veïns amb un BPM quasi igual es fusionen.

    L'usuari tria l'**abast** (tota la cançó o només el clip de tempo
    seleccionat) i el **motor** de beats (Queen Mary o l'intern), amb la
    sensibilitat del detector.
    """

    def __init__(self, parent, durada=0.0, num=4, den=4, cada=4,
                 tolerancia=0.01, unit=None, te_clip=False, clip_info=None):
        super().__init__(parent)
        self.setWindowTitle("Detecta el tempo per trams")
        self.setMinimumWidth(460)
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
        self.cb_motor.setToolTip(
            "Motor que detecta els beats que després es divideixen en trams. "
            "«Beats + compassos» (recomanat) ancora les fronteres als "
            "downbeats de QM i evita trams espuris; «només beats» infereix "
            "els compassos comptant; «nostre» és el motor intern, més ràpid.")
        form.addRow("Motor de beats:", self.cb_motor)

        self.sp_sens = QSpinBox()
        self.sp_sens.setRange(0, 100)
        self.sp_sens.setValue(50)
        self.sp_sens.setSuffix(" / 100")
        self.sp_sens.setToolTip(
            "Sensibilitat del detector: 0 = estable (menys canvis de tempo), "
            "100 = flexible (accepta més variació).")
        form.addRow("Sensibilitat:", self.sp_sens)

        self.cb_mode = QComboBox()
        self.cb_mode.addItem("Adaptativa (segons la deriva)", "adaptatiu")
        self.cb_mode.addItem("Graella fixa (cada N compassos)", "fixa")
        self.cb_mode.setToolTip(
            "Adaptativa tria trams de durada variable: llargs on el tempo és "
            "estable i curts on doblega, amb una deriva màxima per tram. La "
            "graella fixa mesura un BPM cada N compassos.")
        form.addRow("Mode:", self.cb_mode)

        self.sp_eps = QSpinBox()
        self.sp_eps.setRange(5, 200)
        self.sp_eps.setValue(25)
        self.sp_eps.setSuffix(" ms")
        self.sp_eps.setToolTip(
            "Deriva màxima permesa dins d'un tram (desviació dels beats "
            "respecte del BPM constant del tram). 25 ms és un bon equilibri.")
        form.addRow("Deriva màxima per tram:", self.sp_eps)

        self.sp_min = QSpinBox()
        self.sp_min.setRange(1, 32)
        self.sp_min.setValue(2)
        self.sp_min.setSuffix(" compassos")
        self.sp_min.setToolTip(
            "Cap tram no serà més curt que estos compassos (evita "
            "micro-trams per jitter del detector).")
        form.addRow("Mínim de compassos per tram:", self.sp_min)

        self.sp_max = QSpinBox()
        self.sp_max.setRange(1, 64)
        self.sp_max.setValue(32)
        self.sp_max.setSuffix(" compassos")
        self.sp_max.setToolTip(
            "Cap tram no serà més llarg que estos compassos, encara que la "
            "deriva permeta allargar-lo més.")
        form.addRow("Màxim de compassos per tram:", self.sp_max)

        self.sp_cada = QSpinBox()
        self.sp_cada.setRange(1, 64)
        self.sp_cada.setValue(max(1, int(cada)))
        self.sp_cada.setSuffix(" compassos")
        self.sp_cada.setToolTip(
            "Cada quants compassos es mesura un BPM nou (només en graella "
            "fixa). 4 és un bon equilibri entre precisió i nombre de trams.")
        form.addRow("Nova mesura cada:", self.sp_cada)

        self.sp_tol = QDoubleSpinBox()
        self.sp_tol.setRange(0.0, 0.01)
        self.sp_tol.setDecimals(3)
        self.sp_tol.setSingleStep(0.001)
        self.sp_tol.setValue(self._pct(float(tolerancia)))
        self.sp_tol.setSuffix(" %")
        self.sp_tol.setToolTip(
            "Els trams veïns amb menys diferència de BPM es fusionen en un de "
            "sol. Per defecte 0,01 %: pràcticament només fusiona el que és "
            "idèntic i evita col·lapsar el mapa (2 % fusionava gairebé tot).")
        form.addRow("Fusiona si el BPM difereix menys de:", self.sp_tol)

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
        self.cb_mode.currentIndexChanged.connect(self._actualitza)
        self._actualitza()

        self.lb_info = QLabel(
            f"Durada del tema: {float(durada):.2f}s · compàs {int(num)}/"
            f"{int(den)}")
        self.lb_info.setObjectName("secundari")
        lay.addWidget(self.lb_info)
        if te_clip:
            info = clip_info or {}
            if "ini" in info and "fi" in info:
                self.lb_clip = QLabel(
                    f"Clip seleccionat: {float(info['ini']):.2f}–"
                    f"{float(info['fi']):.2f}s")
                self.lb_clip.setObjectName("secundari")
                lay.addWidget(self.lb_clip)
            if self.cb_abast.currentData() == "tot":
                self.cb_abast.setCurrentIndex(
                    self.cb_abast.findData("clip"))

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

    def _actualitza(self):
        """Activa els camps que corresponen al mode triat."""
        adapt = self.mode() == "adaptatiu"
        self.sp_eps.setEnabled(adapt)
        self.sp_min.setEnabled(adapt)
        self.sp_max.setEnabled(adapt)
        self.sp_cada.setEnabled(not adapt)
        self.sp_tol.setEnabled(not adapt)

    @staticmethod
    def _pct(valor):
        """Percent (ja en %) acotat a 0,01 % (màxim de fusió)."""
        try:
            v = float(valor)
        except (TypeError, ValueError):
            v = 0.01
        return max(0.0, min(0.01, v))

    def valors(self):
        """`(cada_compassos, tolerancia_fraccio)`."""
        return (int(self.sp_cada.value()),
                float(self.sp_tol.value()) / 100.0)

    def unitat(self):
        """Unitat del beat que segueix el detector."""
        return self.cb_unitat.currentData() or bpm_unit.DEFECTE

    def abast(self):
        """`"tot"` o `"clip"`."""
        return self.cb_abast.currentData() or "tot"

    def motor(self):
        """`"qm"` (beats + compassos), `"qm_beats"` o `"nostre"`."""
        return self.cb_motor.currentData() or "qm"

    def sensibilitat(self):
        """Sensibilitat del detector (0–100)."""
        return float(self.sp_sens.value())

    def mode(self):
        """`"adaptatiu"` o `"fixa"`."""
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
