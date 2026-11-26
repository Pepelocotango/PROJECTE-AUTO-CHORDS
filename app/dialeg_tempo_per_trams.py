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
        self.cb_motor.addItem("Queen Mary (qm-barbeattracker)", "qm")
        self.cb_motor.addItem("Nostre (tempo.py)", "nostre")
        self.cb_motor.setToolTip(
            "Motor que detecta els beats que després es divideixen en trams. "
            "Queen Mary és el motor de referència; el nostre és més ràpid.")
        form.addRow("Motor de beats:", self.cb_motor)

        self.sp_sens = QSpinBox()
        self.sp_sens.setRange(0, 100)
        self.sp_sens.setValue(50)
        self.sp_sens.setSuffix(" / 100")
        self.sp_sens.setToolTip(
            "Sensibilitat del detector: 0 = estable (menys canvis de tempo), "
            "100 = flexible (accepta més variació).")
        form.addRow("Sensibilitat:", self.sp_sens)

        self.sp_cada = QSpinBox()
        self.sp_cada.setRange(1, 64)
        self.sp_cada.setValue(max(1, int(cada)))
        self.sp_cada.setSuffix(" compassos")
        self.sp_cada.setToolTip(
            "Cada quants compassos es mesura un BPM nou. 4 és un bon equilibri "
            "entre precisió i nombre de trams.")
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
        """`"qm"` o `"nostre"`."""
        return self.cb_motor.currentData() or "qm"

    def sensibilitat(self):
        """Sensibilitat del detector (0–100)."""
        return float(self.sp_sens.value())
