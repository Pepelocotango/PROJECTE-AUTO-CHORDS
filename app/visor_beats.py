#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Graella de beats editable (capa de treball).

Els beats detectats (`qm_beats`) són una anotació de l'àudio, però també són
la matèria primera del mapa de tempo. Ací viuen les operacions d'edició que
l'usuari pot fer sobre eixa graella:

- moure un beat amb **moviment de cua** (*ripple*): el beat seleccionat i tots
  els de la dreta es desplacen el mateix delta, conservant les distàncies que
  tenien entre ells;
- afegir un beat;
- eliminar un beat;
- desfer/refer (l'estat de `qm_beats` ja forma part de `_estat_temps`).

No es toca mai la WAV ni el mapa de tempo/compàs: estes operacions només
preparen la graella que després llegirà el constructor del mapa.
"""
from PyQt5.QtWidgets import QInputDialog, QMenu, QMessageBox

from . import bpm_unit


class BeatsMixin:
    """Edició de la graella de beats (ripple, alta i baixa)."""

    #: Separació mínima entre beats editats (segons).
    BEAT_MIN_GAP = 0.005

    def set_beat_edit(self, on):
        """Activa/desactiva l'eina d'edició de beats al timeline."""
        self._beat_edit = bool(on)
        if hasattr(self, "timeline"):
            self.timeline.set_beat_edit(self._beat_edit)
        self.log(f"graella de beats: edició {'activada' if on else 'apagada'}")

    def _downbeats_derivats(self, beats=None):
        """Temps 1 deterministes a partir d'`inici_analisi` i del compàs.

        La font de veritat és la graella de beats editada, no els downbeats de
        QM: comença a l'`inici_analisi` (o al primer beat) i compta els beats
        segons la signatura vigent del mapa. En un canvi de compàs, el primer
        beat de la signatura nova torna a ser Temps 1.
        """
        bts = sorted(float(t) for t in
                     (beats if beats is not None
                      else (getattr(self, "qm_beats", None) or ())))
        if not bts:
            return []
        try:
            rang = self.rang_analisi()
        except Exception:  # noqa: BLE001
            rang = None
        inici = float(rang[0]) if rang else bts[0]
        i0 = next((i for i, t in enumerate(bts)
                   if t >= inici - 1e-6), None)
        if i0 is None:
            return []
        unit_def = getattr(self, "_beats_unit",
                           getattr(self, "beat_unit", "negra"))
        mapa = getattr(self, "tempo_map", None)
        out = []
        sig_prev = None
        compte = 0
        for t in bts[i0:]:
            try:
                num, den = mapa.signatura(float(t))
            except (AttributeError, TypeError, ValueError):
                num, den = (int(getattr(self, "bpb", 4) or 4),
                            int(getattr(self, "beat_type", 4) or 4))
            # Cada regió pot tindre una unitat de pols diferent (6/8 →
            # negra amb punt, 4/4 → negra). El Temps 1 s'ha de comptar amb
            # la unitat del tram que conté el beat, no amb una de global.
            try:
                unit = mapa.unitat(float(t))
            except (AttributeError, TypeError, ValueError):
                unit = unit_def
            try:
                factor = bpm_unit.factor(unit)
            except (TypeError, ValueError):
                factor = 1.0
            sig = (int(num), int(den))
            if sig != sig_prev:
                compte = 0
                sig_prev = sig
            bpb = max(1, int(round((float(num) * 4.0 / float(den)) / factor)))
            if compte % bpb == 0:
                out.append(float(t))
            compte += 1
        return out

    def _beats_publica(self, beats=None, downbeats=None, desa=True):
        """Assigna la graella editada, refresca la vista i avisa la finestra."""
        durada = float(getattr(self, "_durada_wav", lambda: 0.0)())
        if beats is None:
            beats = list(getattr(self, "qm_beats", None) or ())
        if downbeats is None:
            downbeats = list(getattr(self, "qm_downbeats", None) or ())
        if getattr(self, "_beats_manual", False):
            downbeats = self._downbeats_derivats(beats)
        net = sorted({round(float(t), 6) for t in beats
                      if -1e-9 <= float(t) <= durada + 1e-9})
        dbs = sorted({round(float(t), 6) for t in downbeats
                      if -1e-9 <= float(t) <= durada + 1e-9})
        self.qm_beats = net
        self.qm_downbeats = dbs
        if hasattr(self, "timeline"):
            self.timeline.set_beats(net, dbs)
            self.timeline.set_snap_beats(net)
        self.beatsChanged.emit(net, dbs)

    def mou_beat(self, idx, nou_t, ripple=True):
        """Mou un beat; amb `ripple`, tota la cua es trasllada igual.

        El punt seleccionat no pot travessar el beat anterior. Si la cua eixiria
        de la WAV, el delta es limita al final disponible. És una sola operació
        de desfer.
        """
        beats = [float(t) for t in (getattr(self, "qm_beats", None) or ())]
        if not (0 <= int(idx) < len(beats)):
            return False
        idx = int(idx)
        durada = float(self._durada_wav())
        old = beats[idx]
        nou_t = max(0.0, min(durada, float(nou_t)))
        if abs(nou_t - old) <= 1e-9:
            return False
        prev = beats[idx - 1] if idx > 0 else None
        if prev is not None and nou_t <= prev + self.BEAT_MIN_GAP:
            return False
        delta = nou_t - old
        if ripple:
            if beats[-1] + delta > durada + 1e-9:
                delta = durada - beats[-1]
            if abs(delta) <= 1e-9:
                return False
            nou_t = old + delta
            if prev is not None and nou_t <= prev + self.BEAT_MIN_GAP:
                return False
            noves = [t + delta if j >= idx else t
                     for j, t in enumerate(beats)]
        else:
            if idx + 1 < len(beats) and nou_t >= beats[idx + 1] - self.BEAT_MIN_GAP:
                return False
            noves = list(beats)
            noves[idx] = nou_t
        dbs = list(getattr(self, "qm_downbeats", None) or ())
        if ripple:
            dbs = [t + delta if t >= old - 1e-9 else t for t in dbs]
        self._beats_manual = True
        self._undo_marca()
        try:
            self.qm_beats = noves
            self.qm_downbeats = dbs
            self._beats_publica(noves, dbs)
        finally:
            self._undo_commit()
        self.log(f"beat {idx + 1}: {old:.6f} → {nou_t:.6f}s "
                 f"({'cua' if ripple else 'individual'}, Δ={delta:+.6f}s)")
        return True

    def afegeix_beat(self, t):
        """Afig un beat nou en `t` (no toca els existents)."""
        durada = float(self._durada_wav())
        t = max(0.0, min(durada, float(t)))
        beats = [float(x) for x in (getattr(self, "qm_beats", None) or ())]
        if any(abs(t - x) <= self.BEAT_MIN_GAP for x in beats):
            return False
        self._beats_manual = True
        self._undo_marca()
        try:
            noves = sorted(beats + [t])
            self._beats_publica(noves, list(getattr(self, "qm_downbeats", []) or ()))
        finally:
            self._undo_commit()
        self.log(f"beat afegit a {t:.6f}s")
        return True

    def elimina_beat(self, idx):
        """Elimina el beat `idx` (els altres no es mouen)."""
        beats = [float(x) for x in (getattr(self, "qm_beats", None) or ())]
        if not (0 <= int(idx) < len(beats)):
            return False
        idx = int(idx)
        old = beats[idx]
        self._beats_manual = True
        self._undo_marca()
        try:
            noves = beats[:idx] + beats[idx + 1:]
            dbs = [x for x in (getattr(self, "qm_downbeats", None) or ())
                   if abs(float(x) - old) > 1e-6]
            self._beats_publica(noves, dbs)
        finally:
            self._undo_commit()
        self.log(f"beat eliminat: {old:.6f}s")
        return True

    def _on_beat_mogut(self, idx, nou_t, ripple=True):
        return self.mou_beat(int(idx), float(nou_t), bool(ripple))

    def _canvia_compas_beat(self, t):
        """Crea la frontera al beat i aplica-li el compàs x/x indicat."""
        trams = list(getattr(self, "tempo_trams", None) or ())
        if not trams:
            return False
        idx_t = self._idx_a_t("tempo", float(t))
        if idx_t is None:
            return False
        actual = trams[int(idx_t)]
        text, ok = QInputDialog.getText(
            self, "Canvia el compàs",
            f"Compàs que comença a {float(t):.3f}s (x/y):",
            text=f"{int(actual[3])}/{int(actual[4])}")
        if not ok:
            return False
        try:
            num, den = [int(x) for x in text.replace(" ", "").split("/")]
            if num <= 0 or den <= 0:
                raise ValueError
        except (TypeError, ValueError):
            QMessageBox.warning(self, "Canvia el compàs",
                                "Cal un compàs del tipus 4/4, 6/8 o 7/4.")
            return False
        # Una sola operació de desfer: si cal obrir la frontera, no deixem que
        # `_afegeix_tall` tanque la transacció abans de canviar el compàs.
        self._undo_marca()
        try:
            # Si encara no hi ha frontera exacta en el beat, obri-la primer.
            if not any(abs(float(tr[0]) - float(t)) <= 1e-6 for tr in trams):
                if not self._afegeix_tall(float(t), commit=False):
                    return False
                trams = list(getattr(self, "tempo_trams", None) or ())
                idx_t = self._idx_a_t("tempo", float(t))
                if idx_t is None:
                    return False
            ok = self.edita_compas_objectiu(int(idx_t), num, den)
            if ok:
                self._beats_manual = True
                self._beats_publica()
                self.infoMissatge.emit(
                    f"Compàs {num}/{den} aplicat al beat de {float(t):.3f}s.")
            return bool(ok)
        finally:
            self._undo_commit()

    def _on_beat_context_menu(self, idx, pos, t):
        """Menú del beat: editar, afegir, eliminar o obrir canvi de compàs."""
        idx = int(idx)
        beats = [float(x) for x in (getattr(self, "qm_beats", None) or ())]
        valid = 0 <= idx < len(beats)
        menu = QMenu(self)
        a_edit = menu.addAction("Mou este beat (a la graella)…")
        a_edit.setEnabled(valid)
        a_add = menu.addAction("Afegeix un beat ací")
        a_del = menu.addAction("Elimina este beat")
        a_del.setEnabled(valid)
        menu.addSeparator()
        a_comp = menu.addAction("Canvia el compàs ací…")
        a_comp.setEnabled(bool(getattr(self, "tempo_trams", None)))
        a_frontera = menu.addAction("Afig només una frontera de compàs ací…")
        a_frontera.setEnabled(bool(getattr(self, "tempo_trams", None)))
        accio = menu.exec_(pos)
        if accio is None:
            return
        if accio is a_edit:
            text, ok = QInputDialog.getText(
                self, "Mou beat",
                f"Nou temps del beat {idx + 1} (s):",
                text=f"{beats[idx]:.6f}")
            if not ok:
                return
            try:
                self.mou_beat(idx, float(text.replace(",", ".")), True)
            except ValueError:
                QMessageBox.warning(self, "Mou beat", "Temps no vàlid.")
        elif accio is a_add:
            self.afegeix_beat(float(t))
        elif accio is a_del:
            self.elimina_beat(idx)
        elif accio is a_comp:
            self._canvia_compas_beat(float(t))
        elif accio is a_frontera:
            if self._afegeix_tall(float(t)):
                # Deixa seleccionat el clip que comença en el beat perquè
                # l'usuari li assigne el compàs x/x a la franja Editor.
                try:
                    idx_t = self._idx_a_t("tempo", float(t))
                    if idx_t is not None:
                        self.timeline.select_clip("tempo", int(idx_t))
                except (AttributeError, RuntimeError):
                    pass
                self.infoMissatge.emit(
                    "Frontera de compàs creada al beat; ajusta el compàs "
                    "a la franja Editor.")
