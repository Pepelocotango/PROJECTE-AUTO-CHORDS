#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Assistent interactiu per construir el mapa de tempo.

Substitueix la vella guia de només informació. És un diàleg **no modal**:
l'usuari pot moure el cursor, arrossegar beats o canviar paràmetres a la
finestra principal mentre l'assistent continua obert.

L'assistent no reimplementa cap operació: els botons deleguen en les accions
existents de la finestra (F7, marcadors, Edita beats, Detecta el tempo per
trams, desar/exportar).
"""
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout,
    QWidget,
)

from .finestres import GeometriaMixin
from .info_box import InfoDialogMixin


PASSOS = (
    ("1 · Àudio i referències",
     "Obre la cançó si encara no ho has fet. Indica el <b>compàs inicial</b> "
     "(per defecte <b>4/4</b>) i, si el saps, un <b>BPM orientatiu</b> o prem "
     "<b>TAP</b>.<br><br>El BPM no és obligatori, però ajuda a desempatar "
     "tempo doble/meitat. L'àudio original no es modifica mai."),
    ("2 · Carrega la graella de beats",
     "Prem <b>Detecta beats</b> (F7). La graella es dibuixa sobre l'ona i "
     "serà la base del mapa.<br><br>Si la introducció o la cua embruten la "
     "detecció, pots marcar abans l'inici/final i usar <b>Beats A–B</b> per "
     "re-detectar només dins del rang."),
    ("3 · Delimita la música",
     "Mou el cursor al <b>primer temps fort</b> i prem <b>Marca inici</b>. "
     "Després mou-lo al final de la música i prem <b>Marca final</b>.<br><br>"
     "L'inici pot ser el compàs 1, el 2 o el 45: l'app el normalitzarà a "
     "frontera de compàs usant les referències."),
    ("4 · Corregeix beats i compàs",
     "Activa <b>Edita beats</b>. Si un beat està desplaçat, arrossega'l: es "
     "mou tota la cua conservant les distàncies.<br><br>Per canviar de "
     "compàs, fes <b>botó dret sobre el beat exacte → Canvia el compàs "
     "ací</b>. Si el beat és dolent, corregeix-lo primer."),
    ("5 · Proposa el mapa",
     "Prem <b>Detecta el tempo per trams</b> i tria <b>Auto + Classificador "
     "v2</b>.<br><br>L'app usarà la graella de beats vigent, respectarà els "
     "canvis de compàs i mostrarà una previsualització abans d'aplicar. "
     "Cancel·lar no toca res."),
    ("6 · Revisa i desa",
     "Escolta amb el <b>metrònom</b> i revisa el compàs inicial, els canvis "
     "de compàs i la deriva.<br><br>Si cal, torna a la graella de beats o "
     "edita el carril de tempo. Quan el mapa quadre, desa el projecte i "
     "exporta."),
)


class DialegGuiaRapida(InfoDialogMixin, GeometriaMixin, QDialog):
    """Assistent modeless de 6 passos per al mapa de tempo."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Assistent de mapa de tempo")
        self.setModal(False)
        self.setWindowModality(Qt.NonModal)
        self.resize(680, 500)
        v = QVBoxLayout(self)

        self._pila = QStackedWidget()
        self._botons = []          # [(pas, QPushButton)]
        for i, (titol, text) in enumerate(PASSOS):
            self._pila.addWidget(self._crea_pagina(i, titol, text))
        v.addWidget(self._pila, 1)

        self._punts = QLabel("")
        self._punts.setAlignment(Qt.AlignCenter)
        self._punts.setStyleSheet("color: #777;")
        v.addWidget(self._punts)

        self.lb_estat = QLabel("")
        self.lb_estat.setWordWrap(True)
        self.lb_estat.setTextFormat(Qt.RichText)
        self.lb_estat.setObjectName("secundari")
        v.addWidget(self.lb_estat)

        f = QHBoxLayout()
        self.b_ant = QPushButton("◀ Anterior")
        self.b_ant.setToolTip("Pas anterior de l'assistent")
        self.b_ant.clicked.connect(self._anterior)
        f.addWidget(self.b_ant)
        f.addStretch(1)
        self.b_seg = QPushButton("Següent ▶")
        self.b_seg.setToolTip("Pas seguent de l'assistent")
        self.b_seg.clicked.connect(self._seguent)
        f.addWidget(self.b_seg)
        self.b_tanca = QPushButton("Tanca")
        self.b_tanca.setToolTip("Tanca l'assistent (no aplica res)")
        self.b_tanca.clicked.connect(self.close)
        f.addWidget(self.b_tanca)
        v.addLayout(f)

        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._refresca)
        self._timer.start()
        self._pila.currentChanged.connect(self._actualitza)
        self._actualitza()

    # -- construcció ------------------------------------------------------
    def _crea_pagina(self, i, titol, text):
        pag = QWidget()
        pv = QVBoxLayout(pag)
        lb_t = QLabel(titol)
        lb_t.setStyleSheet("font-size: 14pt; font-weight: bold;")
        pv.addWidget(lb_t)
        lb = QLabel(text)
        lb.setWordWrap(True)
        lb.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        lb.setTextFormat(Qt.RichText)
        pv.addWidget(lb, 1)

        accions = QHBoxLayout()
        if i == 0:
            self._afegeix_boto(accions, i, "Obre àudio…", self._obre_audio,
                               "Obre una altra cançó")
            self._afegeix_boto(accions, i, "TAP", self._tap,
                               "Tap tempo: polsa 4 vegades seguint el ritme")
        if i == 1:
            self._afegeix_boto(accions, i, "Detecta beats (F7)",
                               self._detecta_beats,
                               "Detecta beats, downbeats i BPM")
            self._afegeix_boto(accions, i, "Beats A–B", self._beats_loop,
                               "Re-analitza els beats només al loop A–B")
        if i == 2:
            self._afegeix_boto(accions, i, "Marca inici", self._marca_inici,
                               "Marca inici_analisi al cursor")
            self._afegeix_boto(accions, i, "Marca final", self._marca_final,
                               "Marca final_analisi al cursor")
            self._afegeix_boto(accions, i, "Proposa inici",
                               self._proposa_inici,
                               "Proposa l'onset més pròxim al cursor")
            self._afegeix_boto(accions, i, "Proposa final",
                               self._proposa_final,
                               "Proposa l'onset més pròxim al cursor")
        if i == 3:
            self._afegeix_boto(accions, i, "Activa Edita beats", self._edita,
                               "Activa la graella editable")
            self._afegeix_boto(accions, i, "Vista BPM/compàs", self._vista_bpm,
                               "Torna a la graella BPM/compàs")
        if i == 4:
            self._afegeix_boto(accions, i, "Detecta el tempo per trams",
                               self._detecta_mapa,
                               "Proposa el mapa amb Auto + v2")
        if i == 5:
            self._afegeix_boto(accions, i, "Reprodueix/Atura", self._play,
                               "Escolta la cançó")
            self._afegeix_boto(accions, i, "Desa", self._desa,
                               "Desa el projecte")
            self._afegeix_boto(accions, i, "Exporta", self._exporta,
                               "Exporta el paquet complet")
        accions.addStretch(1)
        pv.addLayout(accions)
        return pag

    def _afegeix_boto(self, lay, pas, text, slot, tip):
        b = QPushButton(text)
        b.setObjectName("secundari")
        b.setToolTip(tip)
        b.clicked.connect(slot)
        lay.addWidget(b)
        self._botons.append((pas, b))

    # -- accions (delegades a la finestra) --------------------------------
    def _pare(self):
        return self.parent()

    def _exec(self, fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            pare = self._pare()
            if pare is not None and hasattr(pare, "registra"):
                pare.registra(f"assistent: {e}")
        finally:
            self._refresca()

    def _obre_audio(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "tria_wav"):
            self._exec(pare.tria_wav)

    def _tap(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "_tap_tempo"):
            self._exec(lambda: pare._tap_tempo(False))

    def _detecta_beats(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "_analitza_bpm"):
            self._exec(pare._analitza_bpm)

    def _beats_loop(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "_analitza_bpm_loop"):
            self._exec(pare._analitza_bpm_loop)

    def _marca_inici(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "_marca_analisi_cursor"):
            self._exec(lambda: pare._marca_analisi_cursor("inici_analisi"))

    def _marca_final(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "_marca_analisi_cursor"):
            self._exec(lambda: pare._marca_analisi_cursor("final_analisi"))

    def _proposa_inici(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "_proposa_onsets_guia"):
            self._exec(lambda: pare._proposa_onsets_guia("inici_analisi"))

    def _proposa_final(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "_proposa_onsets_guia"):
            self._exec(lambda: pare._proposa_onsets_guia("final_analisi"))

    def _edita(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "_canvia_mode_graella"):
            self._exec(lambda: pare._canvia_mode_graella("beats"))
        elif pare is not None and hasattr(pare, "_toggle_edita_beats"):
            self._exec(lambda: pare._toggle_edita_beats(True))

    def _vista_bpm(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "_canvia_mode_graella"):
            self._exec(lambda: pare._canvia_mode_graella("bpm"))

    def _detecta_mapa(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "_detecta_tempo_per_trams"):
            self._exec(pare._detecta_tempo_per_trams)

    def _play(self):
        pare = self._pare()
        if pare is not None:
            if hasattr(pare, "_acc_visor"):
                self._exec(lambda: pare._acc_visor("play_stop"))
            elif hasattr(pare, "visor_ref") and pare.visor_ref is not None:
                self._exec(pare.visor_ref.play_stop)

    def _desa(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "_desa_projecte"):
            self._exec(pare._desa_projecte)

    def _exporta(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "exporta"):
            self._exec(pare.exporta)

    # -- estat ------------------------------------------------------------
    def _refresca(self):
        pare = self._pare()
        if pare is None:
            return
        wav = getattr(pare, "wav_edit", None)
        ruta = wav.text().strip() if wav is not None else ""
        vr = getattr(pare, "visor_ref", None)
        parts = []
        if ruta:
            parts.append(f"<b>Àudio:</b> {ruta.rsplit('/', 1)[-1]}")
        else:
            parts.append("<b>Àudio:</b> cap")
        if vr is not None:
            beats = [float(t) for t in (getattr(vr, "qm_beats", None) or ())]
            if beats:
                estat = "manual" if getattr(vr, "_beats_manual", False) else "detectada"
                parts.append(f"<b>Beats:</b> {len(beats)} ({estat}, "
                             f"{getattr(vr, '_beats_unit', 'negra')})")
            else:
                parts.append("<b>Beats:</b> cap")
            try:
                rang = vr.rang_analisi()
            except Exception:  # noqa: BLE001
                rang = None
            if rang:
                parts.append(f"<b>Anàlisi:</b> {rang[0]:.3f}–{rang[1]:.3f} s")
            else:
                parts.append("<b>Anàlisi:</b> inici/final pendents")
            trams = list(getattr(vr, "tempo_trams", None) or ())
            if trams:
                parts.append(f"<b>Mapa:</b> {len(trams)} tram(s)")
            else:
                parts.append("<b>Mapa:</b> sense mapa")
        else:
            parts.append("<b>Visor:</b> sense àudio carregat")
        self.lb_estat.setText("<br>".join(parts))
        hi_audio = bool(ruta)
        for _pas, b in self._botons:
            b.setEnabled(hi_audio or _pas == 0)

    def _actualitza(self):
        i, n = self._pila.currentIndex(), self._pila.count()
        self._punts.setText(" · ".join(
            "●" if j == i else "○" for j in range(n)))
        self.b_ant.setEnabled(i > 0)
        self.b_seg.setText("Tanca" if i == n - 1 else "Següent ▶")
        self._refresca()

    # -- navegació --------------------------------------------------------
    def _anterior(self):
        if self._pila.currentIndex() > 0:
            self._pila.setCurrentIndex(self._pila.currentIndex() - 1)

    def _seguent(self):
        if self._pila.currentIndex() < self._pila.count() - 1:
            self._pila.setCurrentIndex(self._pila.currentIndex() + 1)
        else:
            self.close()

    def closeEvent(self, event):
        try:
            self._timer.stop()
        except RuntimeError:
            pass
        pare = self._pare()
        if pare is not None and getattr(pare, "_dlg_guia", None) is self:
            pare._dlg_guia = None
        super().closeEvent(event)
