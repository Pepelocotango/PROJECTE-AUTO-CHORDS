#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Diàleg per crear un marcador de qualsevol tipus."""
from PyQt5.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit,
    QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from app import bpm_unit
from app import marcadors as M
from app.finestres import GeometriaMixin
from app.info_box import InfoDialogMixin


class DialegMarcador(InfoDialogMixin, GeometriaMixin, QDialog):
    """Tria el tipus de marcador i edita els camps que li pertoquen."""

    def __init__(self, parent=None, num=4, den=4, unit=None,
                 pos=0.0, tipus="marcador", text=""):
        super().__init__(parent)
        self.setWindowTitle("Afegeix un marcador")
        self.setMinimumWidth(420)
        self._num = int(num or 4)
        self._den = int(den or 4)
        self._unit_inicial = bpm_unit.normalitza(
            unit or bpm_unit.unitat_per_defecte(self._num, self._den))
        lay = QVBoxLayout(self)
        info = QLabel(
            f"El marcador es crearà a <b>{float(pos):.6f} s</b>. "
            "Tria'n el tipus i completa només els camps que calguen.")
        info.setWordWrap(True)
        lay.addWidget(info)

        form = QFormLayout()
        self.cb_tipus = QComboBox()
        for etiqueta, clau in (
                ("Marcador lliure", "marcador"),
                ("Secció", "seccio"),
                ("Inici de l'anàlisi", "inici_analisi"),
                ("Final de l'anàlisi", "final_analisi"),
                ("Canvi de compàs", "compas")):
            self.cb_tipus.addItem(etiqueta, clau)
        idx = self.cb_tipus.findData(
            tipus if tipus in M.TIPUS_VALIDS else "marcador")
        self.cb_tipus.setCurrentIndex(max(0, idx))
        form.addRow("Tipus:", self.cb_tipus)
        lay.addLayout(form)

        self.stack = QStackedWidget()
        self.page_text = QWidget()
        ft = QFormLayout(self.page_text)
        self.ed_text = QLineEdit(str(text or ""))
        self.ed_text.setPlaceholderText("Text del marcador (opcional)")
        ft.addRow("Text:", self.ed_text)
        self.stack.addWidget(self.page_text)

        self.page_analisi = QWidget()
        fa = QVBoxLayout(self.page_analisi)
        self.lb_analisi = QLabel("")
        self.lb_analisi.setWordWrap(True)
        fa.addWidget(self.lb_analisi)
        self.stack.addWidget(self.page_analisi)

        self.page_compas = QWidget()
        fc = QFormLayout(self.page_compas)
        self.sp_num = QSpinBox()
        self.sp_num.setRange(1, 12)
        self.sp_num.setValue(self._num)
        fc.addRow("Numerador:", self.sp_num)
        self.cb_den = QComboBox()
        for d in (2, 4, 8, 16):
            self.cb_den.addItem(str(d), d)
        i_den = self.cb_den.findData(self._den)
        if i_den >= 0:
            self.cb_den.setCurrentIndex(i_den)
        fc.addRow("Denominador:", self.cb_den)
        self.cb_unit = QComboBox()
        fc.addRow("Unitat de pols:", self.cb_unit)
        self.stack.addWidget(self.page_compas)
        lay.addWidget(self.stack)

        self.sp_num.valueChanged.connect(self._actualitza_unitats)
        self.cb_den.currentIndexChanged.connect(self._actualitza_unitats)
        self.cb_tipus.currentIndexChanged.connect(self._actualitza)
        self._actualitza_unitats()
        self._actualitza()

        botons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botons.button(QDialogButtonBox.Ok).setText("Crea el marcador")
        botons.button(QDialogButtonBox.Ok).setToolTip(
            "Crea el marcador del tipus triat a la posició del cursor.")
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

    def _actualitza(self, *_a):
        tipus = self.tipus()
        if tipus == "compas":
            self.stack.setCurrentWidget(self.page_compas)
        elif tipus in M.TIPUS_ANALISI:
            nom = ("inici" if tipus == "inici_analisi" else "final")
            self.lb_analisi.setText(
                f"S'actualitzarà el marcador únic de {nom} de l'anàlisi. "
                "No cal cap text addicional.")
            self.stack.setCurrentWidget(self.page_analisi)
        else:
            self.ed_text.setPlaceholderText(
                "Text de la secció" if tipus == "seccio"
                else "Text del marcador (opcional)")
            self.stack.setCurrentWidget(self.page_text)

    def tipus(self):
        return self.cb_tipus.currentData() or "marcador"

    def num_den(self):
        return int(self.sp_num.value()), int(self.cb_den.currentData() or 4)

    def unitat(self):
        return bpm_unit.normalitza(
            self.cb_unit.currentData() or self._unit_inicial)

    def text(self):
        return self.ed_text.text().strip()

    def resultat(self):
        tipus = self.tipus()
        if tipus == "compas":
            num, den = self.num_den()
            return {"tipus": tipus, "num": num, "den": den,
                    "unit": self.unitat()}
        if tipus in M.TIPUS_ANALISI:
            return {"tipus": tipus}
        return {"tipus": tipus, "text": self.text()}
