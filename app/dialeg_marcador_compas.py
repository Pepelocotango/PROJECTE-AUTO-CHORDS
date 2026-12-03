#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Diàleg per marcar un canvi de compàs i la unitat de pols."""
from PyQt5.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QSpinBox,
    QVBoxLayout,
)

from app import bpm_unit
from app.finestres import GeometriaMixin
from app.info_box import InfoDialogMixin


class DialegMarcadorCompas(InfoDialogMixin, GeometriaMixin, QDialog):
    """Editor d'un marcador actiu de compàs (x/x + unitat)."""

    def __init__(self, parent=None, num=4, den=4, unit=None):
        super().__init__(parent)
        self.setWindowTitle("Canvi de compàs")
        self.setMinimumWidth(360)
        lay = QVBoxLayout(self)
        info = QLabel(
            "El marcador definix el compàs i la unitat de pols des d'este "
            "punt. El BPM el detecta l'app; este marcador no fixa cap BPM.")
        info.setWordWrap(True)
        lay.addWidget(info)
        form = QFormLayout()
        self.sp_num = QSpinBox()
        self.sp_num.setRange(1, 12)
        self.sp_num.setValue(max(1, int(num or 4)))
        form.addRow("Numerador:", self.sp_num)
        self.cb_den = QComboBox()
        for d in (2, 4, 8, 16):
            self.cb_den.addItem(str(d), d)
        idx = self.cb_den.findData(int(den or 4))
        if idx >= 0:
            self.cb_den.setCurrentIndex(idx)
        form.addRow("Denominador:", self.cb_den)
        self.cb_unit = QComboBox()
        form.addRow("Unitat de pols:", self.cb_unit)
        lay.addLayout(form)
        self.sp_num.valueChanged.connect(self._actualitza_unitats)
        self.cb_den.currentIndexChanged.connect(self._actualitza_unitats)
        self._unit_inicial = bpm_unit.normalitza(
            unit or bpm_unit.unitat_per_defecte(
                int(num or 4), int(den or 4)))
        self._actualitza_unitats()
        botons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botons.button(QDialogButtonBox.Ok).setText("Marca")
        botons.button(QDialogButtonBox.Ok).setToolTip(
            "Crea o actualitza el marcador de compàs.")
        botons.button(QDialogButtonBox.Cancel).setText("Cancel·la")
        botons.accepted.connect(self.accept)
        botons.rejected.connect(self.reject)
        lay.addWidget(botons)

    def _actualitza_unitats(self):
        num, den = self.num_den()
        triada = self.cb_unit.currentData() or self._unit_inicial
        self.cb_unit.blockSignals(True)
        self.cb_unit.clear()
        for clau, etiqueta in bpm_unit.opcions():
            if bpm_unit.encaixa_en_compas(clau, num, den):
                self.cb_unit.addItem(etiqueta, clau)
        idx = self.cb_unit.findData(triada)
        if idx < 0:
            idx = self.cb_unit.findData(
                bpm_unit.unitat_per_defecte(num, den))
        if idx < 0 and self.cb_unit.count():
            idx = 0
        if idx >= 0:
            self.cb_unit.setCurrentIndex(idx)
        self.cb_unit.blockSignals(False)

    def num_den(self):
        return int(self.sp_num.value()), int(self.cb_den.currentData() or 4)

    def unitat(self):
        return bpm_unit.normalitza(
            self.cb_unit.currentData() or self._unit_inicial)

    def resultat(self):
        num, den = self.num_den()
        return num, den, self.unitat()
