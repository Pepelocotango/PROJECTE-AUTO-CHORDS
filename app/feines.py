"""Workers de fils de la finestra (F3).

Extret de `app/main.py`: exportació, exportació d'àudio, detecció de tempo per
trams, anàlisi i els lectors del cru. No depén de la GUI.
"""
import csv
import os
import tempfile
import time

from PyQt5.QtCore import QThread, pyqtSignal

from . import (exporta_audio as exporta_audio_mod, beats as beats_mod,
               bpm_unit, pipeline, postproc, tempo)

class FeinaExporta(QThread):
    """Exporta el paquet de WAV's en un FIL (A5).

    L'export pot trigar (una WAV per acord/secció): fet al fil de la UI,
    congelava la finestra. Aquí el progrés arriba per senyal (segur entre
    fils) i la UI no es queda encallada.
    """
    missatge = pyqtSignal(str)
    progres = pyqtSignal(int)
    feta = pyqtSignal(bool, str)

    def __init__(self, kwargs):
        super().__init__()
        self._kwargs = kwargs

    def log(self, t):
        self.missatge.emit(t)

    def run(self):
        try:
            self.progres.emit(10)
            pipeline.exporta_total(log=self.log, **self._kwargs)
            self.progres.emit(100)
            self.feta.emit(True, "")
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR a l'exportar: {e}")
            self.feta.emit(False, str(e))


class FeinaExportaAudio(QThread):
    """Exporta la còpia WAV de treball a un altre format (Fase 6).

    Igual que `FeinaExporta`, el log s'emet per senyal: cridar la GUI des del
    fil seria UB. El resultat arriba amb `feta(ok, error, desti)`.
    """
    missatge = pyqtSignal(str)
    feta = pyqtSignal(bool, str, str)

    def __init__(self, origen, desti, perfil):
        super().__init__()
        self._origen = origen
        self._desti = desti
        self._perfil = perfil

    def log(self, t):
        self.missatge.emit(t)

    def run(self):
        try:
            exporta_audio_mod.exporta(self._origen, self._desti,
                                      self._perfil, log=self.log)
            self.feta.emit(True, "", self._desti)
        except Exception as e:  # noqa: BLE001
            self.log(f"ERROR a l'exportar àudio: {e}")
            self.feta.emit(False, str(e), "")


class FilTempoTrams(QThread):
    """«Detecta el tempo per trams» en un fil (no bloqueja la GUI).

    Detecta els beats amb el motor triat (`beats.detecta`) i en fa un mapa de
    BPM cada N compassos (`pipeline.mapa_tempo_de_beats`). Pot treballar sobre
    tota la cançó o només sobre un rang (clip de tempo seleccionat).

    Emet un diccionari amb `trams`, `bpm_base`, `beats`, `downbeats`, `abast`
    i, en mode clip, `rang` i `idx`.
    """
    feta = pyqtSignal(object)
    missatge = pyqtSignal(str)
    cancelat = pyqtSignal()

    def __init__(self, wav, durada, num, den, cada, tol, bpm_min=None,
                 bpm_max=None, preferit=None, beat_unit=None, parent=None,
                 motor=None, sensibilitat=50.0, abast="tot", rang=None,
                 idx=None, es_ultim=False, bpm_hint=None, mode="fixa",
                 tolerancia_ms=25.0, min_compassos=2, max_compassos=24,
                 rang_marcadors=None, pickup_meter=None, tail_meter=None,
                 meter_regions=None, lead_in=None, beats=None,
                 downbeats=None, preview=False, beats_unit=None,
                 prefix_trams=None):
        super().__init__(parent)
        self._wav = wav
        self._durada = float(durada)
        self._num = int(num)
        self._den = int(den)
        self._cada = int(cada)
        self._tol = float(tol)
        self._min = bpm_min
        self._max = bpm_max
        self._pref = preferit
        self._beat_unit = beat_unit
        self._motor = motor
        self._sens = float(sensibilitat)
        self._abast = str(abast or "tot")
        self._rang = tuple(rang) if rang else None
        self._idx = idx
        self._es_ultim = bool(es_ultim)
        self._bpm_hint = bpm_hint
        self._mode = str(mode or "fixa")
        self._tol_ms = float(tolerancia_ms)
        self._min_comp = int(min_compassos)
        self._max_comp = int(max_compassos)
        self._rang_marcadors = (tuple(float(x) for x in rang_marcadors)
                                if rang_marcadors else None)
        self._pickup_meter = (tuple(int(x) for x in pickup_meter)
                              if pickup_meter else None)
        self._tail_meter = (tuple(int(x) for x in tail_meter)
                            if tail_meter else None)
        self._meter_regions = tempo.normalitza_regions_compas(
            meter_regions, self._durada, num=self._num, den=self._den,
            beat_unit=self._beat_unit) if meter_regions else []
        self._lead_in = tuple(lead_in) if lead_in else None
        # Beats editats/vigents: si arriben, el constructor del mapa NO torna
        # a detectar àudio; treballa sobre la graella que veu l'usuari.
        self._preview = bool(preview)
        self._beats_unit = (bpm_unit.normalitza(beats_unit)
                            if beats_unit else None)
        self._beats_fixos = (sorted(float(t) for t in beats)
                             if beats is not None else None)
        self._prefix_trams = list(prefix_trams or ())
        if self._beats_fixos is not None and self._beats_unit:
            # La graella i el mapa han de parlar la mateixa unitat de pols.
            self._beat_unit = self._beats_unit
        self._downbeats_fixos = (sorted(float(t) for t in downbeats)
                                 if downbeats is not None else None)
        self._cancelat = False

    def cancel_la(self):
        """Demana aturar la detecció (cooperatiu: acaba el pas actual)."""
        self._cancelat = True

    def log(self, t):
        self.missatge.emit(str(t))

    def _motor_beats(self):
        """`(motor, nomes_beats)` segons l'opció triada al diàleg.

        `qm_beats` = només beats (qm-tempotracker; per defecte); `qm` =
        Queen Mary amb beats + compassos (ancoratge a downbeats); `nostre` =
        motor intern (només beats).
        """
        motor = str(self._motor or "qm_beats")
        if motor == "qm_beats":
            return "qm", True
        if motor == "nostre":
            return "nostre", True
        return "qm", False

    def _detecta_beats_motor(self, motor, unit, rang=None, num=None,
                             den=None, bpm_hint=None):
        """Detecta beats amb un motor/unitat concrets (per a l'auto).

        Si el cridador ha passat una graella de beats vigent i la unitat
        coincidix, no es detecta res: es retorna eixa graella (retallada al
        rang si cal). Si la unitat no coincidix, es detecta per a la regió.
        """
        saved_unit = self._beats_unit or self._beat_unit
        if self._beats_fixos is not None and unit == saved_unit:
            bts = list(self._beats_fixos)
            dbs = list(self._downbeats_fixos or ())
            if rang is not None:
                ini, fi = float(rang[0]), float(rang[1])
            elif self._rang is not None:
                ini, fi = float(self._rang[0]), float(self._rang[1])
            elif self._rang_marcadors is not None:
                ini, fi = self._rang_marcadors
            else:
                ini = fi = None
            rang_ef = None
            if ini is not None:
                _ctx, tol = beats_mod.parametres_vora(
                    self._bpm_hint if bpm_hint is None else bpm_hint, unit)
                ini, fi = beats_mod.ajusta_rang_a_beats(bts, ini, fi, tol)
                bts = [t for t in bts if ini - 1e-9 <= t <= fi + 1e-9]
                dbs = [t for t in dbs if ini - 1e-9 <= t <= fi + 1e-9]
                rang_ef = (ini, fi)
            return {
                "motor": "manual" if self._motor == "auto" else motor,
                "beats": bts,
                "downbeats": dbs,
                "bpm": self._bpm_hint,
                "rang": rang_ef,
            }
        if motor == "qm_beats":
            motor_real, nomes = "qm", True
        elif motor == "nostre":
            motor_real, nomes = "nostre", True
        else:
            motor_real, nomes = "qm", False
        kw = dict(
            motor=motor_real, sensibilitat=self._sens,
            bpb=self._num if num is None else int(num),
            den=self._den if den is None else int(den),
            bpm_hint=self._bpm_hint if bpm_hint is None else bpm_hint,
            bpm_min=self._min, bpm_max=self._max, preferit=self._pref,
            beat_unit=unit, log=self.log, nomes_beats=nomes,
        )
        if rang is not None:
            ini, fi = float(rang[0]), float(rang[1])
            return beats_mod.detecta_rang(self._wav, ini, fi, **kw)
        if self._rang is not None:
            ini, fi = float(self._rang[0]), float(self._rang[1])
            return beats_mod.detecta_rang(self._wav, ini, fi, **kw)
        if self._rang_marcadors is not None:
            ini, fi = self._rang_marcadors
            self.log(f"beats: detectant només dins dels marcadors "
                     f"({ini:.3f}–{fi:.3f}s)")
            return beats_mod.detecta_rang(self._wav, ini, fi, **kw)
        return beats_mod.detecta(self._wav, **kw)

    def _detecta_beats(self):
        motor, _nomes = self._motor_beats()
        return self._detecta_beats_motor(motor, self._beat_unit)

    def _units_auto(self):
        """Unitats que prova l'auto: les del compàs i les que hi caben."""
        base = bpm_unit.normalitza(self._beat_unit)
        default = bpm_unit.unitat_per_defecte(self._num, self._den)
        if self._meter_regions:
            candidates = [base, "negra", "corxera", "semicorxera",
                          "negra_punt", "blanca"]
            for reg in self._meter_regions:
                candidates.append(reg[4])
        else:
            candidates = [base, default, "negra"]
        out = []
        for unit in candidates:
            unit = bpm_unit.normalitza(unit)
            if unit in out:
                continue
            if self._meter_regions:
                if not tempo.unitat_compatible_regions(
                        self._meter_regions, unit):
                    continue
            elif not bpm_unit.encaixa_en_compas(unit, self._num, self._den):
                continue
            out.append(unit)
        return out

    def _mapa_v2_info(self, bts, dbs, unit, rang=None):
        """Retorna `(trams, avisos, resultat_classificacio)` per a l'auto."""
        if self._rang is not None:
            ini, fi = (rang if rang is not None
                       else (float(self._rang[0]), float(self._rang[1])))
            bts_loc = [t for t in bts if ini - 1e-6 <= t <= fi + 1e-6]
            dbs_loc = [t for t in dbs if ini - 1e-6 <= t <= fi + 1e-6]
            loc_b = [t - ini for t in bts_loc]
            loc_d = [t - ini for t in dbs_loc]
            trams_loc, avisos = pipeline.mapa_tempo_v2(
                loc_b, fi - ini, num=self._num, den=self._den,
                beat_unit=unit, downbeats=loc_d, t0=0.0, t1=fi - ini,
                tolerancia_ms=self._tol_ms,
                min_compassos=self._min_comp,
                max_compassos=self._max_comp,
                pickup_meter=self._pickup_meter,
                tail_meter=self._tail_meter,
                permet_ultim_fraccionari=self._es_ultim)
            trams = [(float(a) + ini, float(b) + ini, bpm, n, d)
                     for (a, b, bpm, n, d) in trams_loc]
            rr = tempo.classifica_i_segmenta(
                loc_b, downbeats=loc_d, num=self._num, den=self._den,
                beat_unit=unit, t0=0.0, t1=fi - ini,
                tolerancia_ms=self._tol_ms,
                tolerancia_bpm=1.0, tolerancia_fusio_bpm=0.3,
                min_beats_deriva=16, min_cobertura=0.95,
                min_compassos=self._min_comp,
                max_compassos=self._max_comp)
            for _a in (rr.get("avisos") or ()):
                if _a not in avisos:
                    avisos.append(_a)
            return trams, avisos, rr
        t0, t1 = (rang if rang is not None else
                  (self._rang_marcadors if self._rang_marcadors
                   else (0.0, self._durada)))
        cuts = dbs
        avisos_c = []
        if self._meter_regions:
            cuts, avisos_c = tempo.talls_de_compas_usuari(
                bts, self._meter_regions, t0, t1, unit, self._durada)
            if cuts is None:
                rr = {
                    "estat": "SENSE_DADES", "k_tempo": 0, "trams": [],
                    "diagnostic": {"motiu": "; ".join(avisos_c)},
                    "motiu": "; ".join(avisos_c),
                }
                return [], avisos_c, rr
        trams, avisos = pipeline.mapa_tempo_v2(
            bts, self._durada, num=self._num, den=self._den,
            beat_unit=unit, downbeats=dbs, t0=t0, t1=t1,
            tolerancia_ms=self._tol_ms,
            min_compassos=self._min_comp,
            max_compassos=self._max_comp,
            pickup_meter=self._pickup_meter,
            tail_meter=self._tail_meter,
            permet_ultim_fraccionari=True,
            meter_regions=self._meter_regions,
            lead_in=self._lead_in)
        rr = tempo.classifica_i_segmenta(
            bts, downbeats=cuts, num=self._num, den=self._den,
            beat_unit=unit, t0=t0, t1=t1,
            tolerancia_ms=self._tol_ms,
            tolerancia_bpm=1.0, tolerancia_fusio_bpm=0.3,
            min_beats_deriva=16, min_cobertura=0.95,
            min_compassos=self._min_comp,
            max_compassos=self._max_comp)
        for _a in (rr.get("avisos") or ()):
            if _a not in avisos:
                avisos.append(_a)
        if avisos_c:
            avisos = list(avisos_c) + list(avisos)
        return trams, avisos, rr

    def _cal_per_regio(self):
        """Cal detectar per regió? Quan canvia la unitat de pols o la graella
        desada no és compatible amb tots els compassos de l'usuari."""
        if not self._meter_regions:
            return False
        unitats = {reg[4] for reg in self._meter_regions}
        if len(unitats) > 1:
            return True
        if self._beats_fixos is not None and self._beats_unit:
            return not tempo.unitat_compatible_regions(
                self._meter_regions, self._beats_unit)
        return False

    def _mapa_v2_regio(self, bts, dbs, unit, ini, fi, num, den, es_ultim):
        """Mapa v2 d'una regió, amb temps locals i retorn absoluts."""
        ini = float(ini)
        fi = float(fi)
        loc_b = [float(t) - ini for t in bts
                 if ini - 1e-6 <= float(t) <= fi + 1e-6]
        loc_d = [float(t) - ini for t in dbs
                 if ini - 1e-6 <= float(t) <= fi + 1e-6]
        trams_loc, avisos = pipeline.mapa_tempo_v2(
            loc_b, fi - ini, num=int(num), den=int(den),
            beat_unit=unit, downbeats=loc_d, t0=0.0, t1=fi - ini,
            tolerancia_ms=self._tol_ms,
            min_compassos=self._min_comp,
            max_compassos=self._max_comp,
            permet_ultim_fraccionari=bool(es_ultim))
        trams = [(float(a) + ini, float(b) + ini, bpm, n, d)
                 for (a, b, bpm, n, d) in trams_loc]
        return trams, avisos

    def _fallback_regio(self, bts, dbs, unit, ini, fi, num, den, es_ultim):
        """Fallback encaixat a beats per a una regió que v2 no ha resolt."""
        ini = float(ini)
        fi = float(fi)
        loc_b = [float(t) - ini for t in bts
                 if ini - 1e-6 <= float(t) <= fi + 1e-6]
        loc_d = [float(t) - ini for t in dbs
                 if ini - 1e-6 <= float(t) <= fi + 1e-6]
        trams_loc, avisos = pipeline.mapa_tempo_de_beats(
            loc_b, fi - ini, num=int(num), den=int(den),
            cada_compassos=4, tolerancia=0.005, beat_unit=unit,
            permet_ultim_fraccionari=bool(es_ultim), encaix=True,
            tolerancia_ms=self._tol_ms,
            min_compassos=self._min_comp,
            max_compassos=self._max_comp, downbeats=loc_d)
        trams = [(float(a) + ini, float(b) + ini, bpm, n, d)
                 for (a, b, bpm, n, d) in trams_loc]
        return trams, avisos

    def _mapa_regio(self, bts, dbs, unit, ini, fi, num, den, es_ultim):
        """Mapa d'una regió amb el mode triat (v2, encaix, fixa o adaptatiu)."""
        if self._mode == "v2":
            return self._mapa_v2_regio(
                bts, dbs, unit, ini, fi, num, den, es_ultim)
        ini = float(ini)
        fi = float(fi)
        loc_b = [float(t) - ini for t in bts
                 if ini - 1e-6 <= float(t) <= fi + 1e-6]
        loc_d = [float(t) - ini for t in dbs
                 if ini - 1e-6 <= float(t) <= fi + 1e-6]
        trams_loc, avisos = pipeline.mapa_tempo_de_beats(
            loc_b, fi - ini, num=int(num), den=int(den),
            cada_compassos=self._cada, tolerancia=self._tol,
            beat_unit=unit, permet_ultim_fraccionari=bool(es_ultim),
            adaptatiu=(self._mode == "adaptatiu"),
            encaix=(self._mode == "encaix"),
            tolerancia_ms=self._tol_ms,
            min_compassos=self._min_comp,
            max_compassos=self._max_comp, downbeats=loc_d)
        trams = [(float(a) + ini, float(b) + ini, bpm, n, d)
                 for (a, b, bpm, n, d) in trams_loc]
        return trams, avisos

    def _regions_dins_rang(self):
        """Regions de detecció retallades al rang dels marcadors."""
        if self._rang_marcadors is None:
            return list(self._meter_regions)
        t0, t1 = self._rang_marcadors
        out = []
        for reg in self._meter_regions:
            ini = max(float(t0), float(reg[0]))
            fi = min(float(t1), float(reg[1]))
            if fi - ini > 1e-6:
                out.append((ini, fi, int(reg[2]), int(reg[3]),
                            reg[4], reg[5] if len(reg) > 5 else ""))
        return out

    def _mapa_per_regio(self, motor, regions=None):
        """Detecta cada regió de compàs amb la seua unitat i la seua graella."""
        trams = []
        beats = []
        downbeats = []
        avisos = []
        regions = list(self._regions_dins_rang()
                       if regions is None else regions)
        for i, reg in enumerate(regions):
            if self._cancelat:
                return None
            ini, fi, num, den, unit, _agr = reg
            if float(fi) - float(ini) <= 1e-6:
                continue
            det = self._detecta_beats_motor(
                motor, unit, rang=(float(ini), float(fi)),
                num=int(num), den=int(den))
            bts = [float(t) for t in (det.get("beats") or ())]
            dbs = [float(t) for t in (det.get("downbeats") or ())]
            es_ultim = bool(self._es_ultim and i == len(regions) - 1)
            tr, av = self._mapa_regio(
                bts, dbs, unit, ini, fi, num, den, es_ultim)
            if not tr:
                self.log(f"regió {ini:.3f}–{fi:.3f}: fallback encaix")
                tr, av = self._fallback_regio(
                    bts, dbs, unit, ini, fi, num, den, es_ultim)
            if not tr:
                self.log(f"regió {ini:.3f}–{fi:.3f}: sense mapa")
                return None
            trams.extend(tr)
            beats.extend(bts)
            downbeats.extend(dbs)
            avisos.extend(av)
        if not trams:
            return None
        return {
            "trams": trams,
            "beats": sorted(set(round(t, 9) for t in beats)),
            "downbeats": sorted(set(round(t, 9) for t in downbeats)),
            "bpm_base": (trams[0][2] if trams else None),
            "motor": motor,
            "beat_unit": self._beat_unit,
            "mode": self._mode,
            "sensibilitat": self._sens,
            "avisos": avisos,
            "rang_detectat": self._rang_marcadors,
        }

    def _auto_v2_per_regio(self):
        """Prova motors per a mapes amb canvi d'unitat de compàs."""
        for motor in ("qm", "qm_beats", "nostre"):
            res = self._mapa_per_regio(motor)
            if res is not None:
                return res
        return None

    def _fallback_global(self, bts, dbs):
        """Últim recurs: encaix global a beats si v2 no ha generat mapa."""
        if self._rang is not None:
            t0, t1 = float(self._rang[0]), float(self._rang[1])
        elif self._rang_marcadors is not None:
            t0, t1 = self._rang_marcadors
        else:
            t0, t1 = 0.0, self._durada
        loc_b = [float(t) - t0 for t in bts if t0 - 1e-6 <= t <= t1 + 1e-6]
        loc_d = [float(t) - t0 for t in dbs if t0 - 1e-6 <= t <= t1 + 1e-6]
        if len(loc_b) < 3:
            return None
        trams_loc, avisos = pipeline.mapa_tempo_de_beats(
            loc_b, t1 - t0, num=self._num, den=self._den,
            cada_compassos=4, tolerancia=0.005,
            beat_unit=self._beat_unit,
            permet_ultim_fraccionari=True, encaix=True,
            tolerancia_ms=self._tol_ms,
            min_compassos=self._min_comp,
            max_compassos=self._max_comp, downbeats=loc_d)
        trams = [(float(a) + t0, float(b) + t0, bpm, n, d)
                 for (a, b, bpm, n, d) in trams_loc]
        if not trams:
            return None
        return {
            "trams": trams,
            "beats": list(bts),
            "downbeats": list(dbs),
            "bpm_base": trams[0][2],
            "motor": self._motor,
            "beat_unit": self._beat_unit,
            "mode": "encaix",
            "sensibilitat": self._sens,
            "avisos": list(avisos),
            "rang_detectat": self._rang_marcadors,
        }

    def _auto_v2(self):
        """Prova motors/unitats i torna la millor combinació v2."""
        if self._cal_per_regio():
            self.log("auto: canvi d'unitat de compàs; detecte per regió")
            return self._auto_v2_per_regio()
        best_score = None
        best_res = None
        unitats = ([self._beats_unit]
                   if self._beats_fixos is not None and self._beats_unit
                   else self._units_auto())
        for motor in ("qm", "qm_beats", "nostre"):
            for unit in unitats:
                if self._cancelat:
                    return None
                self.log(f"auto: provant {motor}/{unit}…")
                det = self._detecta_beats_motor(motor, unit)
                if self._cancelat:
                    return None
                bts = [float(t) for t in (det.get("beats") or ())]
                dbs = [float(t) for t in (det.get("downbeats") or ())]
                trams, avisos, rr = self._mapa_v2_info(
                    bts, dbs, unit, det.get("rang"))
                diag = rr.get("diagnostic") or {}
                p95 = diag.get("e_p95_s")
                cob = diag.get("cobertura")
                tol = max(0.0, float(self._tol_ms)) / 1000.0
                valid = (
                    rr.get("estat") in ("ESTABLE", "VARIABLE")
                    and bool(trams)
                    and p95 is not None and float(p95) <= tol
                    and cob is not None and float(cob) >= 0.95
                )
                bpm = (rr.get("trams") or [(None, None, None)])[0][2]
                hint = self._bpm_hint
                if bpm and hint:
                    hint_dist = abs(float(bpm) - float(hint)) / abs(float(hint))
                else:
                    hint_dist = 9.0
                score = (
                    0 if valid else 1,
                    0 if hint_dist <= 0.1 else 1,
                    float(p95) if p95 is not None else 9.0,
                    -float(cob) if cob is not None else 0.0,
                    hint_dist,
                    int(rr.get("k_tempo") or 0),
                )
                self.log(
                    f"auto: {motor}/{unit} → {rr.get('estat')} "
                    f"K={rr.get('k_tempo')} p95={p95} hint={hint_dist:.3f}")
                if not valid:
                    continue
                if best_score is None or score < best_score:
                    best_score = score
                    best_res = {
                        "trams": trams, "beats": bts, "downbeats": dbs,
                        "bpm_base": ((rr.get("trams") or [(None, None, None)])[0][2]
                                     if rr.get("trams") else det.get("bpm")),
                        "motor": ("manual" if self._beats_fixos is not None
                                  else motor),
                        "beat_unit": unit, "mode": "v2",
                        "sensibilitat": self._sens,
                    }
                for aviso in avisos:
                    self.log(f"auto: {aviso}")
        if best_res is None:
            return None
        self.log(
            f"auto: escollit {best_res['motor']}/{best_res['beat_unit']} "
            f"({len(best_res['trams'])} trams)")
        return best_res

    def run(self):
        res = {"trams": [], "bpm_base": None, "beats": [], "downbeats": [],
               "abast": self._abast, "rang": self._rang, "idx": self._idx,
               "motor": self._motor, "sensibilitat": self._sens,
               "beat_unit": self._beat_unit,
               "meter_regions": list(self._meter_regions),
               "lead_in": self._lead_in, "preview": self._preview,
               "prefix_trams": list(self._prefix_trams),
               "mode": self._mode, "pickup_meter": self._pickup_meter,
               "tail_meter": self._tail_meter,
               "t0": (self._rang_marcadors[0]
                      if self._rang_marcadors else None),
               "t1": (self._rang_marcadors[1]
                      if self._rang_marcadors else None),
               "rang_detectat": (self._rang_marcadors
                                 if self._mode != "v2" else None)}
        if self._cancelat:
            self.cancelat.emit()
            return
        try:
            if self._mode == "v2" and self._motor == "auto":
                auto = self._auto_v2()
                if self._cancelat:
                    self.cancelat.emit()
                    return
                if auto is not None:
                    res.update(auto)
                    for aviso in auto.get("avisos") or ():
                        self.log(f"auto: {aviso}")
                else:
                    self.log("auto: cap combinació v2 vàlida; proves encaix")
                    det = self._detecta_beats()
                    bts = [float(t) for t in (det.get("beats") or ())]
                    dbs = [float(t) for t in (det.get("downbeats") or ())]
                    fb = self._fallback_global(bts, dbs)
                    if fb is not None:
                        res.update(fb)
                        self.log("auto: fallback encaix aplicat")
                    else:
                        self.log("auto: tampoc hi ha fallback encaix")
                self.feta.emit(res)
                return
            if self._motor:
                if (self._mode != "v2" and self._meter_regions
                        and len(self._regions_dins_rang()) > 1):
                    per_regio = self._mapa_per_regio(self._motor)
                    if per_regio is not None:
                        res.update(per_regio)
                        for aviso in per_regio.get("avisos") or ():
                            self.log(f"mapa: {aviso}")
                        self.feta.emit(res)
                        return
                    self.log("mapa: la detecció per regió no ha donat "
                             "cap resultat; prove la graella global")
                if self._mode == "v2" and self._cal_per_regio():
                    per_regio = self._mapa_per_regio(self._motor)
                    if per_regio is not None:
                        res.update(per_regio)
                        for aviso in per_regio.get("avisos") or ():
                            self.log(f"mapa: {aviso}")
                        self.feta.emit(res)
                        return
                    self.log("v2: el mapa per regió no ha donat cap resultat")
                det = self._detecta_beats()
                if self._cancelat:
                    self.cancelat.emit()
                    return
                bts = [float(t) for t in (det.get("beats") or ())]
                dbs = [float(t) for t in (det.get("downbeats") or ())]
                if self._mode == "v2":
                    rang_det = det.get("rang")
                    if self._rang is not None:
                        ini, fi = (rang_det if rang_det is not None
                                   else (float(self._rang[0]),
                                         float(self._rang[1])))
                        bts = [t for t in bts if ini - 1e-6 <= t <= fi + 1e-6]
                        dbs = [t for t in dbs if ini - 1e-6 <= t <= fi + 1e-6]
                        loc_b = [t - ini for t in bts]
                        loc_d = [t - ini for t in dbs]
                        trams_loc, avisos = pipeline.mapa_tempo_v2(
                            loc_b, fi - ini, num=self._num, den=self._den,
                            beat_unit=self._beat_unit,
                            downbeats=loc_d, t0=0.0, t1=fi - ini,
                            tolerancia_ms=self._tol_ms,
                            min_compassos=self._min_comp,
                            max_compassos=self._max_comp,
                            permet_ultim_fraccionari=self._es_ultim)
                        trams = [(float(a) + ini, float(b) + ini, bpm, n, d)
                                 for (a, b, bpm, n, d) in trams_loc]
                    else:
                        t0, t1 = (rang_det if rang_det is not None else
                                  (self._rang_marcadors
                                   if self._rang_marcadors else
                                   (0.0, self._durada)))
                        trams, avisos = pipeline.mapa_tempo_v2(
                            bts, self._durada, num=self._num, den=self._den,
                            beat_unit=self._beat_unit, downbeats=dbs,
                            t0=t0, t1=t1,
                            tolerancia_ms=self._tol_ms,
                            min_compassos=self._min_comp,
                            max_compassos=self._max_comp,
                            pickup_meter=self._pickup_meter,
                            tail_meter=self._tail_meter,
                            permet_ultim_fraccionari=True,
                            meter_regions=self._meter_regions,
                            lead_in=self._lead_in)
                    if not trams:
                        self.log("v2: sense mapa; proves fallback encaix")
                        fb = self._fallback_global(bts, dbs)
                        if fb is not None:
                            res.update(fb)
                            for aviso in fb.get("avisos") or ():
                                self.log(f"mapa: {aviso}")
                            self.log("v2: fallback encaix aplicat")
                            self.feta.emit(res)
                            return
                elif self._rang is not None or self._rang_marcadors is not None:
                    if self._rang is not None:
                        ini, fi = float(self._rang[0]), float(self._rang[1])
                    else:
                        ini, fi = self._rang_marcadors
                    bts = [t for t in bts if ini - 1e-6 <= t <= fi + 1e-6]
                    dbs = [t for t in dbs if ini - 1e-6 <= t <= fi + 1e-6]
                    locals_b = [t - ini for t in bts]
                    trams_loc, avisos = pipeline.mapa_tempo_de_beats(
                        locals_b, fi - ini, num=self._num, den=self._den,
                        cada_compassos=self._cada, tolerancia=self._tol,
                        beat_unit=self._beat_unit,
                        permet_ultim_fraccionari=self._es_ultim,
                        adaptatiu=(self._mode == "adaptatiu"),
                        encaix=(self._mode == "encaix"),
                        tolerancia_ms=self._tol_ms,
                        min_compassos=self._min_comp,
                        max_compassos=self._max_comp,
                        downbeats=[t - ini for t in dbs])
                    trams = [(float(a) + ini, float(b) + ini, bpm, n, d)
                             for (a, b, bpm, n, d) in trams_loc]
                else:
                    trams, avisos = pipeline.mapa_tempo_de_beats(
                        bts, self._durada, num=self._num, den=self._den,
                        cada_compassos=self._cada, tolerancia=self._tol,
                        beat_unit=self._beat_unit,
                        permet_ultim_fraccionari=True,
                        adaptatiu=(self._mode == "adaptatiu"),
                        encaix=(self._mode == "encaix"),
                        tolerancia_ms=self._tol_ms,
                        min_compassos=self._min_comp,
                        max_compassos=self._max_comp, downbeats=dbs)
                for aviso in avisos:
                    self.log(f"mapa: {aviso}")
                res.update({"trams": trams, "beats": bts, "downbeats": dbs,
                            "bpm_base": det.get("bpm")})
            else:
                trams, base = pipeline.detecta_tempo_per_trams(
                    self._wav, self.log, self._durada, num=self._num,
                    den=self._den, cada_compassos=self._cada,
                    tolerancia=self._tol, bpm_min=self._min,
                    bpm_max=self._max, preferit=self._pref,
                    beat_unit=self._beat_unit)
                res.update({"trams": trams, "bpm_base": base})
        except Exception as e:  # noqa: BLE001
            self.log(f"tempo per trams: ERROR ({e})")
        if self._cancelat:
            self.cancelat.emit()
            return
        self.feta.emit(res)


class Feina(QThread):
    missatge = pyqtSignal(str)
    progres = pyqtSignal(int)
    feta = pyqtSignal(bool, str)

    def __init__(self, wav, sortida, bpm, bpb, amb_estructura,
                 tempo_fix=True, opcions=None, amb_bpm=True, amb_acords=True,
                 mapa=None, rang=None, acords=None):
        super().__init__()
        # CRU de l'anàlisi EN MEMÒRIA: es desa dins el `.acproj` en acabar
        # (decisió 2026-10-19: ni `analisi/` ni `segments.csv` al disc).
        self.raw_chords = []       # [(t, acord), …] tal com l'ha donat Chordino
        self.raw_segments = []     # [(ini, durada, idx, etiqueta), …]
        self.analisi = None
        self.wav = wav
        self.sortida = sortida
        self.bpm = bpm
        self.bpb = bpb
        self.amb_estructura = amb_estructura
        self.tempo_fix = tempo_fix
        self.opcions = opcions or {}
        self.mapa = mapa
        self.rang = (tuple(float(x) for x in rang) if rang else None)
        self.acords = list(acords or ())
        # QUÈ S'ANALITZA (3 etapes independents, decisió 21-10-2026): el que
        # està desactivat NO es toca — es conserva el model que ja hi ha.
        self.amb_bpm = bool(amb_bpm)
        self.amb_acords = bool(amb_acords)
        if self.rang is not None:
            # L'acció de rang NOMÉS re-analitza acords: la resta del model no
            # es toca (ni BPM ni estructura).
            self.amb_bpm = False
            self.amb_estructura = False
            self.amb_acords = True
        #: BPM detectat en esta passada (None = no s'ha detectat o no tocava)
        self.bpm_detectat = None

    def log(self, t):
        self.missatge.emit(t)

    def _neteja_rang(self, items, a, b, durada):
        """Neteja i quantitza els onsets absoluts d'un rang A–B."""
        cl = self.opcions.get("clean") or {}
        if not cl:
            return items
        beat = (60.0 / float(self.bpm)) if self.bpm else 0.0
        items = postproc.processa_acords(
            items,
            durada_min=float(cl.get("durada_min", 0.0)) * beat,
            fusiona_iguals=bool(cl.get("fusiona_iguals", True)),
            sense_baix=bool(cl.get("sense_baix", False)),
            reduir=bool(cl.get("reduir", False)))
        if bool(cl.get("snap", False)):
            g = postproc.grid_de_opcions(cl)
            items = postproc._snap_a_graella(
                items, durada, g, self.bpm, self.bpb,
                self.mapa, self.log, inici=a, fi=b, capcalera=False)
        return items

    def _analitza_acords_rang(self, csv_ac, durada_wav):
        """Re-analitza NOMÉS el rang A–B i fusiona amb el model actual."""
        if not durada_wav:
            raise ValueError("no es pot llegir la durada de la WAV")
        a, b = self.rang
        a, b = max(0.0, float(a)), min(float(b), float(durada_wav))
        if b <= a:
            raise ValueError("el rang A–B és buit")
        tmpd = tempfile.mkdtemp(prefix="ac_rang_")
        try:
            # 2 s de context abans i 1 s després: Chordino necessita context
            # per encertar el primer/últim acord; després es descarta.
            t0 = max(0.0, a - 2.0)
            t1 = min(float(durada_wav), b + 1.0)
            wav_rang = os.path.join(tmpd, "rang.wav")
            csv_rang = os.path.join(tmpd, "rang.csv")
            pipeline.retalla_wav(self.wav, wav_rang, t0, t1)
            pipeline.extract_chords(
                wav_rang, csv_rang, self.log,
                params=(self.opcions.get("chords") or None))
            raw = _llegeix_cru_acords(csv_rang)
            items = [(t0 + float(t), nom) for t, nom in raw
                     if a - 1e-9 <= t0 + float(t) < b - 1e-9]
            items = self._neteja_rang(items, a, b, durada_wav)
            existents = self.acords
            if not existents and os.path.isfile(csv_ac):
                from .visor_io import llegeix_acords
                existents = llegeix_acords(csv_ac)
            if not existents:
                existents = [pipeline.Clip(0.0, float(durada_wav),
                                           pipeline.FORAT_ACORD)]
            clips = postproc.fusiona_acords_rang(
                existents, items, a, b, durada_wav, log=self.log)
            pipeline.desa_acords_csv(csv_ac, clips, durada_wav)
            self.acords_result = clips
            self.raw_chords = []
            self.analisi = None
            self.log(f"rang A–B: {len(items)} acords detectats "
                     f"({a:.3f}–{b:.3f}s); fora del rang no s'ha tocat res")
        finally:
            pipeline.esborra_tmp([tmpd])

    def _detecta_bpm(self, durada_wav=None):
        """BPM del tema **sencer** amb les opcions del diàleg (motor + rang).

        Retorna el número o `None`. No toca res: qui l'aplica és la Finestra
        (camp del transport) en acabar el fil.
        """
        b = self.opcions.get("bpm") or {}
        try:
            return pipeline.detecta_bpm(
                self.wav, self.log,
                bpm_min=b.get("min"), bpm_max=b.get("max"),
                preferit=(b.get("pref_min"), b.get("pref_max")),
                motor=b.get("motor", "nostre"))
        except Exception as e:  # noqa: BLE001
            self.log(f"BPM: ERROR a la detecció ({e})")
            return None

    def run(self):
        """ANALITZA: les **3 etapes** (BPM · acords · estructura), cadascuna
        activable/desactivable a les Opcions. Les wavs es generen a l'EXPORTAR.

        Disseny (decisio de l'operador): les `wavs_acords/`/`wavs_estructura/`
        no tenen cap paper en la visualitzacio ni l'edicio; son l'ULTIM pas.
        Ací només s'escriuen els CSV del MODEL (`acords.csv`,
        `estructura_ABC.csv`); el CRU es queda en memòria i es desa dins el
        `.acproj`. La guia i les wavs les fa `pipeline.exporta_total`.

        El que està **desactivat no es toca**: es conserva el model actual (el
        BPM del transport, els acords o les seccions que ja hi ha).
        """
        passos = []
        if self.amb_bpm:
            passos.append("bpm")
        if self.amb_acords:
            passos.append("acords")
        if self.amb_estructura:
            passos.append("estructura")
        n = len(passos) or 1
        comptador = {"i": 0}

        def _pas(text):
            comptador["i"] += 1
            return f"{comptador['i']}/{n} {text}"

        try:
            os.makedirs(self.sortida, exist_ok=True)
            csv_ac = os.path.join(self.sortida, "acords.csv")
            # Durada de la WAV → invariant de cobertura dels clips (0 → durada).
            try:
                durada_wav = float(pipeline.wav_info(self.wav)["durada"])
            except Exception:  # noqa: BLE001
                durada_wav = None

            # ── 1) BPM (nou: «Analitza» també el detecta) ─────────────────
            if self.amb_bpm:
                self.log(_pas("detecta el BPM..."))
                self.bpm_detectat = self._detecta_bpm(durada_wav)
                if self.bpm_detectat:
                    self.bpm = float(self.bpm_detectat)
                    self.log(f"BPM detectat: {self.bpm:.3f} "
                             "(s'aplicarà al transport)")
                else:
                    self.log("BPM: la detecció no ha donat cap número; es "
                             "conserva el del transport")
            else:
                self.log("BPM: OMÈS (es conserva el del transport)")
            self.progres.emit(20)

            # ── 2) acords ─────────────────────────────────────────────────
            beat = (60.0 / float(self.bpm)) if self.bpm else 0.0
            if self.rang is not None:
                self.log(_pas("extreu acords (rang A–B)..."))
                self._analitza_acords_rang(csv_ac, durada_wav)
                self.progres.emit(100)
                self.log("Analisi del rang feta. Les wavs es generaran "
                         "en 'Exporta'.")
                self.feta.emit(True, self.sortida)
                return
            if self.amb_acords:
                self.log(_pas("extreu acords (Chordino)..."))
                pipeline.extract_chords(
                    self.wav, csv_ac, self.log,
                    params=(self.opcions.get("chords") or None))
                # CRU en memòria: el resultat de Chordino ABANS de netejar-lo
                # (es desa al `.acproj` com a caché; l'edició no el toca).
                self.raw_chords = _llegeix_cru_acords(csv_ac)
                # Neteja posterior dels acords (opcions del dialeg).
                cl = self.opcions.get("clean") or {}
                if cl:
                    self.log("neteja dels acords...")
                    postproc.processa_acords_csv(
                        csv_ac,
                        # `durada_min` s'expressa en TEMPS → a segons amb el BPM
                        durada_min=float(cl.get("durada_min", 0.0)) * beat,
                        fusiona_iguals=bool(cl.get("fusiona_iguals", True)),
                        sense_baix=bool(cl.get("sense_baix", False)),
                        reduir=bool(cl.get("reduir", False)),
                        snap=bool(cl.get("snap", False)),
                        bpm=self.bpm, bpb=self.bpb,
                        divisio=int(cl.get("divisio", 1)),
                        grid=cl.get("grid"), mapa=self.mapa,
                        log=self.log, durada=durada_wav)
                else:
                    # Encara que no hi haja neteja, el MODEL ha de quedar en
                    # notació canònica. El CRU ja s'ha guardat abans.
                    postproc.processa_acords_csv(
                        csv_ac, fusiona_iguals=False,
                        log=self.log, durada=durada_wav)
            else:
                self.log("acords: OMESOS (es conserva el model actual)")
            self.progres.emit(55)

            # ── 3) estructura ─────────────────────────────────────────────
            if self.amb_estructura:
                self.log(_pas("extreu estructura (qm-segmenter)..."))
                tmpd = tempfile.mkdtemp(prefix="ac_qm_")
                try:
                    seg = os.path.join(tmpd, "seg.csv")
                    pipeline.extract_segments(
                        self.wav, seg, self.log,
                        motor=(self.opcions.get("structure") or {}).get(
                            "motor", "qm"))
                    self.raw_segments = _llegeix_cru_segments(seg)
                finally:
                    pipeline.esborra_tmp([tmpd])
                self.progres.emit(80)
                self.log(_pas("ABC (estructura)..."))
                abc = os.path.join(self.sortida, "estructura_ABC.csv")
                _est = self.opcions.get("structure") or {}
                compas = beat * max(1, int(self.bpb or 4))
                pipeline.fer_abc(self.raw_segments, abc, self.bpm, self.log,
                                 lliure=not self.tempo_fix, bpb=self.bpb,
                                 # `durada_min` s'expressa en COMPASSOS → a segons
                                 durada_min=float(_est.get("durada_min", 0.0)) * compas,
                                 fusiona_iguals=bool(_est.get("fusiona_iguals", True)),
                                 durada=durada_wav)
            else:
                self.log("estructura: OMESA (es conserva la que hi ha)")
            self.analisi = {
                "data": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "durada": durada_wav,
                "bpm": self.bpm, "bpb": self.bpb,
                "tempo_fix": self.tempo_fix,
                "opcions": self.opcions,
                "chords": self.raw_chords,
                "segments": self.raw_segments,
            }
            self.log("Analisi feta. Les wavs es generaran en 'Exporta'.")
            self.progres.emit(100)
            self.feta.emit(True, self.sortida)
        except Exception as e:  # noqa: BLE001
            # Mateixa traça que `FeinaExporta`: un error d'analisi tambe ha de
            # quedar AL REGISTRE (abans s'avisava per `feta` i prou, i al log no
            # n'hi havia constancia — auditoria 18-10-2026).
            self.log(f"ERROR a l'analisi: {e}")
            self.feta.emit(False, str(e))


def _llegeix_cru_acords(ruta):
    """CSV del host -> `[(t, acord), …]` (el CRU que es guarda al projecte)."""
    out = []
    try:
        with open(ruta, encoding="utf-8") as f:
            for fila in csv.reader(f):
                if len(fila) < 2 or not fila[0] or fila[0].startswith("posici"):
                    continue
                try:
                    out.append([float(fila[0]), fila[1].strip()])
                except ValueError:
                    continue
    except OSError:
        return []
    return out


def _llegeix_cru_segments(ruta):
    """CSV del qm-segmenter -> `[(ini, durada, idx, etiqueta), …]`."""
    out = []
    try:
        with open(ruta, encoding="utf-8") as f:
            for fila in csv.reader(f):
                if len(fila) < 4:
                    continue
                try:
                    out.append([float(fila[0]), float(fila[1]),
                                int(float(fila[2])), fila[3].strip()])
                except (ValueError, IndexError):
                    continue
    except OSError:
        return []
    return out
