#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Panell integrat per construir el mapa de tempo.

Substitueix el vell diàleg modeless per un `QWidget` que viu dins d'un
`QDockWidget` de la finestra principal. L'usuari pot moure el cursor,
arrossegar beats o canviar paràmetres al timeline mentre el panell continua
visible.

El panell no reimplementa cap operació: els botons deleguen en les accions
existents de la finestra (F7, marcadors, Edita beats, Detecta el tempo per
trams, desar/exportar).
"""
from html import escape

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)


PASSOS = (
    ("1 · Àudio i BPM orientatiu",
     "Obre la cançó si encara no ho has fet. Indica el <b>compàs inicial</b> "
     "i, si el saps, un <b>BPM orientatiu</b> o prem <b>TAP</b>.<br><br>"
     "El BPM és només una pista: no es marca com a veritat. L'àudio original "
     "no es modifica mai."),
    ("2 · Delimita la música",
     "Mou el cursor al <b>primer temps fort</b> i prem <b>Marca inici</b>. "
     "Després mou-lo al final de la música i prem <b>Marca final</b>.<br><br>"
     "L'inici pot ser el compàs 1, el 2 o el 45: l'app el normalitzarà a "
     "frontera de compàs usant les referències."),
    ("3 · Carrega la graella de beats",
     "Prem <b>Detecta beats</b> (F7) dins del rang d'anàlisi. La graella es "
     "dibuixa sobre l'ona i serà la base del mapa.<br><br>Si la introducció "
     "o la cua embruten la detecció, pots ajustar el rang i usar "
     "<b>Beats A–B</b> per re-detectar només dins del loop."),
    ("4 · Canvis de compàs i unitat (opcional)",
     "Si la cançó canvia de compàs, mou el cursor al <b>primer temps fort "
     "del canvi</b> i prem <b>Marca canvi de compàs</b>.<br><br>Indica el "
     "<b>x/x</b> i la <b>unitat de pols</b> (negra, negra amb punt, corxera…). "
     "El marcador mana des d'eixe punt; si no hi ha marcador, mana el clip. "
     "Els beats no validen el compàs: només situen les línies dins de cada "
     "regió. Si no hi ha canvis, pots passar directament al mapa."),
    ("5 · Proposa el mapa",
     "Prem <b>Detecta el tempo per trams</b>; per defecte ja ve seleccionat "
     "<b>Auto + Classificador v2</b>.<br><br>L'app detecta per regions, "
     "respecta els marcadors de compàs, usa la graella de beats vigent i "
     "mostra una previsualització abans d'aplicar. Cancel·lar no toca res."),
    ("6 · Revisa i desa",
     "Escolta amb el <b>metrònom</b> i revisa el compàs inicial, els canvis "
     "de compàs, les línies de compàs i la deriva.<br><br>Si cal, torna a la "
     "graella o edita els marcadors. Quan el mapa quadre, desa el projecte i "
     "exporta."),
)


class PanellGuiaRapida(QWidget):
    """Guia de 6 passos dins d'un dock, amb el pas recomanat destacat."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.finestra = parent
        self._recomanat = 0
        self._botons = []
        self._targetes = []
        self.setObjectName("panell_guia")
        self.setMinimumWidth(300)

        v = QVBoxLayout(self)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)
        cap = QHBoxLayout()
        titol = QLabel("Mapa de tempo")
        titol.setObjectName("titol_guia")
        cap.addWidget(titol)
        cap.addStretch(1)
        v.addLayout(cap)

        self.lb_estat = QLabel("")
        self.lb_estat.setWordWrap(True)
        self.lb_estat.setTextFormat(Qt.RichText)
        self.lb_estat.setObjectName("secundari")
        v.addWidget(self.lb_estat)

        self._scroll = QScrollArea()
        self._scroll.setObjectName("scroll_guia")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        contingut = QWidget()
        contingut.setObjectName("contingut_guia")
        self._llista = QVBoxLayout(contingut)
        self._llista.setContentsMargins(0, 0, 0, 0)
        self._llista.setSpacing(7)
        for i, (titol_pas, text) in enumerate(PASSOS):
            self._llista.addWidget(self._crea_targeta(i, titol_pas, text))
        self._llista.addStretch(1)
        self._scroll.setWidget(contingut)
        v.addWidget(self._scroll, 1)

        self.refresca()

    def _crea_targeta(self, i, titol, text):
        card = QFrame()
        card.setObjectName("targeta_guia")
        card.setProperty("recomanat", "false")
        v = QVBoxLayout(card)
        v.setContentsMargins(9, 7, 9, 7)
        v.setSpacing(5)
        cap = QHBoxLayout()
        lb_titol = QLabel(titol)
        lb_titol.setObjectName("titol_targeta_guia")
        lb_titol.setWordWrap(True)
        cap.addWidget(lb_titol, 1)
        badge = QLabel("Ara")
        badge.setObjectName("badge_guia")
        badge.setVisible(False)
        cap.addWidget(badge)
        v.addLayout(cap)

        lb = QLabel(text)
        lb.setWordWrap(True)
        lb.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        lb.setTextFormat(Qt.RichText)
        v.addWidget(lb)

        accions = QGridLayout()
        accions.setContentsMargins(0, 0, 0, 0)
        accions.setHorizontalSpacing(5)
        accions.setVerticalSpacing(4)
        self._crea_accions(i, accions)
        accions.setColumnStretch(0, 1)
        accions.setColumnStretch(1, 1)
        v.addLayout(accions)

        self._targetes.append((card, badge))
        return card

    def _crea_accions(self, i, grid):
        if i == 0:
            self._afegeix_boto(grid, i, 0, "Obre àudio…", self._obre_audio,
                               "Obre una altra cançó", cal_audio=False)
            self._afegeix_boto(grid, i, 1, "TAP", self._tap,
                               "Tap tempo: BPM orientatiu, no definitiu")
        if i == 1:
            self._afegeix_boto(grid, i, 0, "Marca inici", self._marca_inici,
                               "Marca inici_analisi al cursor")
            self._afegeix_boto(grid, i, 1, "Marca final", self._marca_final,
                               "Marca final_analisi al cursor")
            self._afegeix_boto(grid, i, 2, "Proposa inici",
                               self._proposa_inici,
                               "Proposa l'onset més pròxim al cursor")
            self._afegeix_boto(grid, i, 3, "Proposa final",
                               self._proposa_final,
                               "Proposa el final més pròxim al cursor")
        if i == 2:
            self._afegeix_boto(grid, i, 0, "Detecta beats (F7)",
                               self._detecta_beats,
                               "Detecta beats, downbeats i BPM dins del rang")
            self._afegeix_boto(grid, i, 1, "Beats A–B", self._beats_loop,
                               "Re-analitza els beats només al loop A–B")
        if i == 3:
            self._afegeix_boto(grid, i, 0, "Marca canvi de compàs",
                               self._marca_compas,
                               "Marca x/x i unitat de pols al cursor")
            self._afegeix_boto(grid, i, 1, "Activa Edita beats", self._edita,
                               "Activa la graella editable")
            self._afegeix_boto(grid, i, 2, "Vista BPM/compàs", self._vista_bpm,
                               "Torna a la graella BPM/compàs")
        if i == 4:
            self._afegeix_boto(grid, i, 0, "Detecta el tempo",
                               self._detecta_mapa,
                               "Proposa el mapa amb Auto + v2")
        if i == 5:
            self._afegeix_boto(grid, i, 0, "Reprodueix/Atura", self._play,
                               "Escolta la cançó")
            self._afegeix_boto(grid, i, 1, "Desa", self._desa,
                               "Desa el projecte")
            self._afegeix_boto(grid, i, 2, "Exporta", self._exporta,
                               "Exporta el paquet complet")

    def _afegeix_boto(self, grid, pas, idx, text, slot, tip, cal_audio=True):
        b = QPushButton(text)
        b.setObjectName("secundari")
        b.setToolTip(tip)
        b.setProperty("cal_audio", bool(cal_audio))
        b.clicked.connect(slot)
        grid.addWidget(b, idx // 2, idx % 2)
        self._botons.append((pas, b))

    def _pare(self):
        if self.finestra is not None:
            return self.finestra
        return self.window()

    def _exec(self, fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            pare = self._pare()
            if pare is not None and hasattr(pare, "registra"):
                pare.registra(f"assistent: {e}")
        finally:
            self.refresca()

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

    def _marca_compas(self):
        pare = self._pare()
        if pare is not None and hasattr(pare, "_marca_canvi_compas_cursor"):
            self._exec(pare._marca_canvi_compas_cursor)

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

    def refresca(self):
        pare = self._pare()
        recomanat = self.pas_recomanat()
        self._actualitza_targetes(recomanat)
        if pare is None:
            self.lb_estat.setText("<b>Finestra:</b> no disponible")
            return
        wav = getattr(pare, "wav_edit", None)
        ruta = wav.text().strip() if wav is not None else ""
        vr = getattr(pare, "visor_ref", None)
        parts = []
        if ruta:
            parts.append(f"<b>Àudio:</b> {escape(ruta.rsplit('/', 1)[-1])}")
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
            getter = getattr(vr, "_registres_marcadors", None)
            if callable(getter):
                n_compas = sum(1 for m in getter() if m.tipus == "compas")
            else:
                tipus = getattr(vr, "marcador_tipus", {}) or {}
                n_compas = sum(1 for tp in tipus.values() if tp == "compas")
            parts.append(f"<b>Canvis de compàs:</b> {n_compas}")
        else:
            parts.append("<b>Visor:</b> sense àudio carregat")
        self.lb_estat.setText("<br>".join(parts))
        hi_audio = bool(ruta)
        for _pas, b in self._botons:
            b.setEnabled(hi_audio or not bool(b.property("cal_audio")))

    def pas_recomanat(self):
        pare = self._pare()
        if pare is None:
            return 0
        wav = getattr(pare, "wav_edit", None)
        ruta = wav.text().strip() if wav is not None else ""
        if not ruta:
            return 0
        vr = getattr(pare, "visor_ref", None)
        if vr is None:
            return 1
        try:
            rang = vr.rang_analisi()
        except Exception:  # noqa: BLE001
            rang = None
        if not rang:
            return 1
        beats = [float(t) for t in (getattr(vr, "qm_beats", None) or ())]
        if not beats:
            return 2
        if not getattr(vr, "tempo_trams", None):
            return 4
        return 5

    def _actualitza_targetes(self, recomanat):
        self._recomanat = recomanat
        for i, (card, badge) in enumerate(self._targetes):
            actiu = i == recomanat
            badge.setVisible(actiu)
            card.setProperty("recomanat", "true" if actiu else "false")
            card.style().unpolish(card)
            card.style().polish(card)
            card.update()

    def _scroll_a_recomanat(self):
        if 0 <= self._recomanat < len(self._targetes):
            self._scroll.ensureWidgetVisible(
                self._targetes[self._recomanat][0], 0, 16)

    def obre(self):
        self.refresca()
        self._scroll_a_recomanat()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresca()
        self._scroll_a_recomanat()
