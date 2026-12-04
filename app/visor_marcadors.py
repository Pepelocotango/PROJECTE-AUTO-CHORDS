"""Marcadors humans del visor (F4).

Extret de `app/visor.py`: alta, moviment i esborrat. Els marcadors normals
(`marcador`, `seccio`) són anotacions independents; els actius
`inici_analisi`, `final_analisi` i `compas` participen en la detecció.
"""
from dataclasses import replace

from . import limits, mapa_tempo, pipeline, tempo_map

class MarcadorsMixin:
    """Marcadors humans (anotacions)."""

    def rang_analisi(self):
        """Retorna el rang dels marcadors d'anàlisi, o `None`."""
        from app import marcadors as M
        return M.rang_analisi_registres(
            self._registres_marcadors(), self._durada_wav())

    def _marcador_a(self, t, tol=0.05):
        """Índex del marcador humà que coincideix amb `t` (o `None`).

        0,05 s és prou per a emparellar-los sense confondre dos marcadors
        distints (entre ells sempre hi ha ≥ `SEPARACIO_MIN`).
        """
        t = float(t)
        for i, m in enumerate(self.marcadors or ()):
            if abs(float(m) - t) <= float(tol):
                return i
        return None

    def _registres_marcadors(self):
        """Registres amb ID; si encara no n'hi ha, migra els camps antics."""
        from app import marcadors as M
        regs = list(getattr(self, "marcadors_id", None) or ())
        # Compatibilitat amb codi/tests antics que escriuen directament
        # `marcadors`, `marcador_tipus` o `marcador_text`.
        tipus_old = dict(getattr(self, "marcador_tipus", {}) or {})
        textos_old = dict(getattr(self, "marcador_text", {}) or {})
        if regs:
            times = sorted({m.t for m in regs})
            tipus_der = {}
            textos_der = {}
            for m in regs:
                tipus_der.setdefault(m.t, m.tipus)
                if m.text:
                    textos_der.setdefault(m.t, m.text)
            if (list(self.marcadors or ()) != times
                    or tipus_old != tipus_der
                    or textos_old != textos_der):
                regs = []
        if not regs and (self.marcadors or tipus_old or textos_old):
            for i, t in enumerate(self.marcadors or (), 1):
                k = round(float(t), 6)
                regs.append(M.Marcador(
                    i, k, tipus_old.get(k, "seccio"), textos_old.get(k, "")))
            regs = M.normalitza_registres(regs)
            self.marcadors_id = list(regs)
            self._sincronitza_marcadors_antics()
        return list(regs)

    def _sincronitza_marcadors_antics(self):
        """Actualitza els camps antics (temps únic + mapes) des dels IDs."""
        from app import marcadors as M
        regs = M.normalitza_registres(getattr(self, "marcadors_id", None) or ())
        self.marcadors_id = list(regs)
        self.marcadors = sorted({m.t for m in regs})
        tipus = {}
        textos = {}
        for m in regs:
            tipus.setdefault(m.t, m.tipus)
            if m.text:
                textos.setdefault(m.t, m.text)
        self.marcador_tipus = tipus
        self.marcador_text = textos

    def _desa_marcadors_nous(self):
        """Desa el model amb ID (CSV `id,t_s,tipus,text`)."""
        carpeta = self._carpeta_acords()
        if not carpeta:
            return None
        return pipeline.desa_registres_marcadors(
            carpeta, self._registres_marcadors())

    def _marques_marcadors(self):
        """Marcadors com a `(t, tipus, text)` per a pintar."""
        regs = self._registres_marcadors()
        if regs:
            return [(m.t, m.tipus, m.text) for m in regs]
        tipus = dict(getattr(self, "marcador_tipus", {}) or {})
        textos = dict(getattr(self, "marcador_text", {}) or {})
        out = []
        for m in (self.marcadors or ()):
            k = round(float(m), 6)
            out.append((float(m), tipus.get(k, "seccio"), textos.get(k, "")))
        return out

    def _mou_marcador(self, t_vell, t_nou, marcador_id=None):
        """Mou un sol marcador, conservant id, tipus i text.

        Sense `marcador_id`, mou el primer registre que coincidix amb
        `t_vell` (compatibilitat amb l’arrossegament antic del timeline).
        """
        from app import marcadors as M
        regs = self._registres_marcadors()
        if marcador_id is None:
            propi = [m for m in regs if abs(m.t - float(t_vell)) <= 1e-6]
            if not propi:
                return False
            marcador_id = propi[0].id
        try:
            nous = M.mou_registre(regs, marcador_id, t_nou)
        except ValueError as e:
            self.log(f"marcador: no s'ha pogut moure: {e}")
            return False
        if nous == regs:
            return False
        self.marcadors_id = nous
        self._sincronitza_marcadors_antics()
        self._pinta_marcadors()
        if self._desa_marcadors_nous() is None:
            self.log("marcadors: no s'han pogut desar")
        self.log(f"marcador mogut: {t_vell:.3f} → {t_nou:.3f}s")
        return True

    def _on_marker_moved(self, old_t, new_t):
        """Drag d'un marcador al timeline: mou'l conservant el tipus.

        Una sola operació de desfer; la persistència (marcadors.csv) i el
        repintat els fa `_mou_marcador`.
        """
        self._undo_marca()
        ok = self._mou_marcador(float(old_t), float(new_t))
        self._undo_commit()
        return ok

    def _inicia_tall_qm(self):
        """Guarda l'estat de play abans de qualsevol diàleg del tall QM."""
        if getattr(self, "_tall_qm_actiu", False):
            return
        self._tall_qm_actiu = True
        self._tall_qm_sonava = bool(getattr(self, "sona", False))
        self._tall_qm_pos = float(getattr(self, "pos", 0.0))
        self._tall_qm_pausat = False

    def _pausa_tall_qm(self):
        """Pausa el play una sola vegada per operació de tall QM."""
        self._inicia_tall_qm()
        if getattr(self, "sona", False) and not getattr(
                self, "_tall_qm_pausat", False):
            self.play_stop()
            self._tall_qm_pausat = True

    def _cancel·la_tall_qm(self):
        """Cancel·la la intenció de reprendre; deixa el play en pausa."""
        self._tall_qm_actiu = False
        self._tall_qm_sonava = False
        self._tall_qm_pausat = False

    def _reprén_tall_qm(self):
        """Reprén des de la posició guardada, només si sonava abans."""
        if not getattr(self, "_tall_qm_actiu", False):
            return
        sonava = bool(getattr(self, "_tall_qm_sonava", False))
        pos = float(getattr(self, "_tall_qm_pos", 0.0))
        self._tall_qm_actiu = False
        self._tall_qm_pausat = False
        self._tall_qm_sonava = False
        if sonava and not getattr(self, "sona", False):
            self.ves_a(pos)
            self.play_stop()

    def _tall_rapid_te_beats(self, clips, beats):
        """True si el `bq` dels clips ràpids coincidix amb els beats QM.

        Amb Snap Beats QM, el nombre de beats per costat és una restricció
        forta (§13.5). Si un costat té beats, el seu `bq` ha de coincidir amb
        `n_beats * factor`; si no, la via ràpida no és vàlida.
        """
        beats = [float(b) for b in (beats or ())]
        if not beats:
            return True
        from . import tall_qm
        for tr in clips or ():
            ini, fi = float(tr.ini), float(tr.fi)
            n_beats = tall_qm._compta_beats(beats, ini, fi)
            # Un sol beat no definix la durada del costat; no es pot usar com
            # a restricció forta sense inventar un compàs d'un sol pols.
            if n_beats < 2:
                continue
            n = getattr(tr, "n", None)
            if n is None:
                n = tempo_map.compassos_del_clip(tr)
            bq = float(n) * float(tr.num) * 4.0 / float(tr.den)
            factor = float(self.beat_factor(self.unitat_de_tram(tr)))
            if abs(bq - float(n_beats) * factor) > 1e-6:
                return False
        return True

    def _tall_simple_si_enter(self, t, trams, beats=None):
        """Partició òbvia: el tall cau en línia de compàs del clip actual.

        Conserva BPM/compàs i deixa els dos costats amb `N` enter. Estalvia el
        diàleg QM quan no hi ha res a decidir (el cas normal de «+»). Amb
        beats QM només s'accepta si el nombre de beats de cada costat coincidix
        amb el `bq` resultant.
        """
        t = float(t)
        for i, tr in enumerate(trams):
            ini, fi = float(tr[0]), float(tr[1])
            if not (ini + 1e-9 < t < fi - 1e-9):
                continue
            bpm, num, den = (float(getattr(tr, "bpm", tr[2])),
                             int(getattr(tr, "num", tr[3])),
                             int(getattr(tr, "den", tr[4])))
            bar = tempo_map.durada_compas(bpm, num, den)
            if bar <= tempo_map.TOL:
                return None
            nl = (t - ini) / bar
            nr = (fi - t) / bar
            if (abs(nl - round(nl)) > 1e-3
                    or abs(nr - round(nr)) > 1e-3
                    or round(nl) < 1 or round(nr) < 1):
                return None
            esq = mapa_tempo.TramMapa(
                ini, t, bpm, getattr(tr, "tipus", "normal"),
                f"{num}/{den}", getattr(tr, "agrupacio", ""),
                int(round(nl)), getattr(tr, "beat_unit", None))
            dreta = mapa_tempo.TramMapa(
                t, fi, bpm, getattr(tr, "tipus", "normal"),
                f"{num}/{den}", getattr(tr, "agrupacio", ""),
                int(round(nr)), getattr(tr, "beat_unit", None))
            if not self._tall_rapid_te_beats([esq, dreta], beats):
                return None
            self.log(
                f"tall simple: {t:.3f}s · {num}/{den} · "
                f"{int(round(nl))}+{int(round(nr))} compassos")
            return trams[:i] + [esq, dreta] + trams[i + 1:]
        return None

    def _tall_qm_si_es_facil(self, t, trams, beats):
        """Tall QM amb decisió òbvia: esquerra a compàs + dreta de cua.

        Si el cursor cau sobre un beat QM i l'esquerra queda a prop d'un `N`
        enter, no cal obrir el diàleg: es conserva BPM/compàs del clip i, si
        el costat dret és l'últim, el seu `N` pot ser fraccionari.
        """
        t = float(t)
        for i, tr in enumerate(trams):
            ini, fi = float(tr[0]), float(tr[1])
            if not (ini + 1e-9 < t < fi - 1e-9):
                continue
            bpm, num, den = (float(getattr(tr, "bpm", tr[2])),
                             int(getattr(tr, "num", tr[3])),
                             int(getattr(tr, "den", tr[4])))
            bar = tempo_map.durada_compas(bpm, num, den)
            if bar <= tempo_map.TOL:
                return None
            nl = (t - ini) / bar
            nr = (fi - t) / bar
            # L'esquerra és un clip NO final: admet poca tolerància i
            # s'arredoneix a N enter; el normalitzador ajusta el BPM.
            if abs(nl - round(nl)) > 0.12 or round(nl) < 1:
                return None
            ultim = (i == len(trams) - 1)
            if not ultim and (abs(nr - round(nr)) > 0.12
                              or round(nr) < 1):
                return None
            bq = float(num) * 4.0 / float(den)
            bpm_esq = bq * int(round(nl)) * 60.0 / (t - ini)
            if not (limits.BPM_MIN <= bpm_esq <= limits.BPM_MAX):
                return None
            bar_esq = (t - ini) / int(round(nl))
            nr_esq = (fi - t) / bar_esq
            esq = mapa_tempo.TramMapa(
                ini, t, bpm_esq, getattr(tr, "tipus", "normal"),
                f"{num}/{den}", getattr(tr, "agrupacio", ""),
                int(round(nl)), getattr(tr, "beat_unit", None))
            dreta = mapa_tempo.TramMapa(
                t, fi, bpm_esq, getattr(tr, "tipus", "normal"),
                f"{num}/{den}", getattr(tr, "agrupacio", ""),
                (float(nr_esq) if ultim else float(round(nr_esq))),
                getattr(tr, "beat_unit", None))
            if not self._tall_rapid_te_beats([esq, dreta], beats):
                return None
            self.log(
                f"tall QM simple: {t:.3f}s · {num}/{den} · "
                f"{int(round(nl))}+{'cua ' + format(nr, '.3f') if ultim else int(round(nr))}")
            return trams[:i] + [esq, dreta] + trams[i + 1:]
        return None

    def _parteix_tempo_nou(self, t, trams=None):
        """Retorna el mapa partit a `t` o `None` si no cal/possible.

        Amb Snap Beats QM **i beats detectats** usa el motor de candidats de
        `tall_qm`: beats per costat, BPM/compàs/N i diàleg si hi ha més d'una
        opció. Sense beats QM conserva el camí de graella. `trams` permet
        encadenar talls sense aplicar-los.
        """
        base = self.tempo_trams if trams is None else trams
        trams = list(base or [])
        durada = self._durada_wav()
        beats = list(self._beats_per_validacio() or ())
        self._tall_qm_cancelat = False
        if beats:
            rapid = self._tall_simple_si_enter(t, trams, beats)
            if rapid is None:
                rapid = self._tall_qm_si_es_facil(t, trams, beats)
            if rapid is not None:
                return rapid
            from . import tall_qm
            self._inicia_tall_qm()
            try:
                idx = next(i for i, tr in enumerate(trams)
                           if float(tr[0]) + 1e-9 < float(t)
                           < float(tr[1]) - 1e-9)
            except StopIteration:
                return None
            tr = trams[idx]
            factor = self.beat_factor(self.unitat_de_tram(tr))
            costats = tall_qm.opcions_tall(
                trams, float(t), durada, beats,
                self.referencia_tempo_a(t), factor)
            if costats is None:
                out = self._tall_recalc_normal(t, trams, durada)
                if out is not None:
                    self._cancel·la_tall_qm()
                    self.log("tall QM: sense combinació; recalc normal")
                    return out
                self._cancel·la_tall_qm()
                self.avis_editor(
                    "Tall QM: no hi ha cap combinació exacta per a este punt.")
                return None
            return self._tria_opcions_tall_qm(trams, idx, costats)
        return self._tall_recalc_normal(t, trams, durada)

    def _tall_recalc_normal(self, t, trams, durada):
        """Tall sense QM: recalcula els dos costats amb la referència actual.

        És el camí que ja fa servir l'app quan no hi ha Snap Beats QM. També
        és el fallback quan el tall cau exactament al primer beat i el costat
        esquerre no té cap beat QM: el recalc pot triar un compàs menut
        (1/8, 1/4…) que cuadre el lead-in sense tocar la WAV.
        """
        try:
            out = tempo_map.parteix_tram_marcador(
                trams, float(t), durada, recalculca=True,
                beats_qm=None, permissiu=True,
                ref_base=None,
                beat_factor=self.beat_factor(),
                permet_ultim_fraccionari=True)
        except ValueError as e:
            self.log(f"tall normal: {e}")
            return None
        if len(out) == len(trams):
            return None
        self.log("tall normal: recalcul dels dos costats")
        return out

    def _tria_opcions_tall_qm(self, trams, idx, costats):
        """Filtra, pregunta si cal i retorna el mapa amb els clips triats."""
        from . import tall_qm
        costats = [tall_qm.selecciona_opcions(o) for o in costats]
        # Si l'esquerra és única i la dreta de l'últim clip té la cua
        # fraccionària, no cal preguntar: la cua preserva BPM/compàs i N obert.
        cua_unica = (len(costats[0]) == 1 and costats[1]
                     and costats[1][0].get("ultima_fraccionaria"))
        if any(len(o) > 1 for o in costats) and not cua_unica:
            self._pausa_tall_qm()
            from .dialeg_tall_qm import DialegTallQM
            dlg = DialegTallQM(self, costats[0], costats[1])
            if not dlg.exec_():
                self._tall_qm_cancelat = True
                self._cancel·la_tall_qm()
                return None
            sel_esq, sel_dreta = dlg.seleccions()
        else:
            sel_esq = sel_dreta = 0
        triades = (list(costats[0][sel_esq]["clips"])
                   + list(costats[1][sel_dreta]["clips"]))
        self.log(
            "Tall QM: " + " | ".join(
                costats[j][sel]["etiqueta"]
                for j, sel in ((0, sel_esq), (1, sel_dreta))))
        return trams[:idx] + triades + trams[idx + 1:]

    def _parteix_estructura_noves(self, t):
        """Retorna les seccions partides a `t` o `None` si no cal/possible."""
        t = float(t)
        for i, (ini, fi, _l, _f) in enumerate(self.seccions or ()):
            if float(ini) + self.MIN_SECCIO_S <= t <= float(fi) - self.MIN_SECCIO_S:
                try:
                    return self._normalitza_seccions(
                        pipeline.parteix_seccio(self.seccions, i, t))
                except ValueError:
                    return None
        return None

    def _talla(self, t, tempo=False, estructura=False):
        """Talla tempo i/o estructura en una sola operació d'undo."""
        t = float(t)
        nous_trams = self._parteix_tempo_nou(t) if tempo else None
        if tempo and nous_trams is None:
            # Atòmic: si el tempo no s'ha pogut tallar (o s'ha cancel·lat el
            # diàleg), no es parteix només l'estructura.
            return False
        noves_seccions = self._parteix_estructura_noves(t) if estructura else None
        if nous_trams is None and noves_seccions is None:
            return False
        self._undo_marca()
        try:
            if nous_trams is not None:
                if not self.aplica_tempo_trams(nous_trams):
                    self._cancel·la_tall_qm()
                    return False
            if noves_seccions is not None:
                self.seccions = noves_seccions
                self._sincronitza_vista()
                if hasattr(self, "llista_ab"):
                    self._actualitza_llista_abc()
            self._desa_i_regenera()
        except Exception:
            self._cancel·la_tall_qm()
            raise
        finally:
            self._undo_commit()
        self._reprén_tall_qm()
        return True

    def talla_tempo(self, t):
        """Fin: parteix només el clip de tempo (sense marcador/estructura)."""
        return self._talla(t, tempo=True)

    def talla_estructura(self, t):
        """0: parteix només el clip d'estructura (sense tempo/marcador)."""
        return self._talla(t, estructura=True)

    def talla_tempo_i_estructura(self, t):
        """+: parteix tempo i estructura, sense crear cap marcador."""
        return self._talla(t, tempo=True, estructura=True)

    def afegeix_marcador_lliure(self, t=None, tipus="marcador", text="",
                                reemplaca=False):
        """Afig un marcador amb ID; no toca tempo ni estructura."""
        from app import marcadors as M
        t = float(self.pos if t is None else t)
        if not (0.0 < t < self._durada_wav() - 1e-3):
            return False
        tipus = (tipus if tipus in M.TIPUS_VALIDS else "marcador")
        try:
            nous = M.afegeix_registre(
                self._registres_marcadors(), t, tipus, text,
                reemplaca=reemplaca)
        except ValueError as e:
            self.log(f"marcador: {e}")
            return False
        self._undo_marca()
        self.marcadors_id = nous
        self._sincronitza_marcadors_antics()
        self._undo_commit()
        self._pinta_marcadors()
        self._desa_marcadors_nous()
        return True

    def afegeix_marcador_compas(self, t, num, den, beat_unit):
        """Crea o actualitza el marcador de compàs en ``t``.

        No elimina altres tipus de marcador que coincidisquen en el temps.
        """
        from app import marcadors as M
        t = float(t)
        if not (0.0 < t < self._durada_wav() - 1e-3):
            return False
        text = M.formata_compas(num, den, beat_unit)
        try:
            nous = M.afegeix_registre(
                self._registres_marcadors(), t, M.TIPUS_COMPAS, text,
                reemplaca=True)
        except ValueError as e:
            self.log(f"marcador de compàs: {e}")
            return False
        self._undo_marca()
        self.marcadors_id = nous
        self._sincronitza_marcadors_antics()
        self._undo_commit()
        self._pinta_marcadors()
        self._desa_marcadors_nous()
        self.log(f"canvi de compàs a {t:.3f}s: {text}")
        return True

    def elimina_marcador(self, idx=None):
        """Esborra un marcador per fila/ID; els clips NO es toquen."""
        from app import marcadors as M
        regs = self._registres_marcadors()
        if not regs:
            return False
        idx = (len(regs) - 1) if idx is None else int(idx)
        if not (0 <= idx < len(regs)):
            return False
        ident = regs[idx].id
        nous = M.elimina_registre(regs, ident)
        if nous == regs:
            return False
        self._undo_marca()
        self.marcadors_id = nous
        self._sincronitza_marcadors_antics()
        self._undo_commit()
        self._pinta_marcadors()
        self._desa_marcadors_nous()
        self.log(f"marcador esborrat (en queden {len(nous)})")
        return True

    def converteix_marcador(self, t, tipus_nou):
        """Converteix el primer marcador de `t` al tipus indicat, conservant ID."""
        from app import dialegs
        from app import marcadors as M
        tipus_nou = (tipus_nou if tipus_nou in M.TIPUS_VALIDS else "seccio")
        regs = self._registres_marcadors()
        propi = [m for m in regs if abs(m.t - float(t)) <= 1e-6]
        if not propi:
            return False
        m = propi[0]
        if tipus_nou == M.TIPUS_COMPAS:
            num, den, unit = self._metre_a_temps(m.t)
            dlg = dialegs.DialegMarcadorCompas(
                self, num=num, den=den, unit=unit)
            if not dlg.exec_():
                return False
            num, den, unit = dlg.resultat()
            text = M.formata_compas(num, den, unit)
        else:
            text = ("" if tipus_nou in M.TIPUS_ANALISI
                    or m.tipus == M.TIPUS_COMPAS else m.text)
        nous = [replace(x, tipus=tipus_nou, text=text)
                if x.id == m.id else x for x in regs]
        try:
            nous = M.normalitza_registres(nous)
        except ValueError as e:
            self.log(f"marcador: {e}")
            return False
        self._undo_marca()
        self.marcadors_id = nous
        self._sincronitza_marcadors_antics()
        self._undo_commit()
        self._pinta_marcadors()
        self._desa_marcadors_nous()
        self.log(f"marcador convertit a {tipus_nou}")
        return True

    def _canvia_marcador_llista(self, item):
        """Edita el temps, el tipus o el text d’un marcador pel seu ID."""
        if getattr(self, "_omplint_marcadors", False):
            return
        from app import marcadors as M
        fila = int(item.row())
        regs = self._registres_marcadors()
        if not (0 <= fila < len(regs)):
            return
        vell = regs[fila]
        col = int(item.column())
        try:
            if col == 0:
                nou_t = float(str(item.text()).replace(",", "."))
                if not (0.0 < nou_t < self._durada_wav() - 1e-3):
                    raise ValueError("temps fora del tema")
                nous = M.mou_registre(regs, vell.id, nou_t)
            elif col == 1:
                nou_tipus = str(item.text()).strip()
                if not M.es_tipus_valid(nou_tipus):
                    raise ValueError("tipus no vàlid")
                if nou_tipus == M.TIPUS_COMPAS:
                    self._edita_marcador_compas_llista(fila)
                    return
                text = ("" if nou_tipus in M.TIPUS_ANALISI
                        else vell.text)
                nous = [replace(m, tipus=nou_tipus, text=text)
                        if m.id == vell.id else m for m in regs]
                nous = M.normalitza_registres(nous)
            else:
                nous = [replace(m, text=str(item.text()).strip())
                        if m.id == vell.id else m for m in regs]
                nous = M.normalitza_registres(nous)
        except ValueError as e:
            self.log(f"marcador: {e}")
            self._pinta_marcadors()
            return
        self._undo_marca()
        self.marcadors_id = nous
        self._sincronitza_marcadors_antics()
        self._undo_commit()
        self._pinta_marcadors()
        if self._desa_marcadors_nous() is None:
            self.log("marcadors: no s'han pogut desar")

    def _elimina_marcador_llista(self):
        """Elimina el marcador seleccionat a la llista (tecla Del)."""
        t = getattr(self, "llista_marcadors", None)
        if t is None:
            return False
        fila = t.currentRow()
        if fila < 0:
            return False
        return bool(self.elimina_marcador(fila))

    def _metre_a_temps(self, t):
        """Retorna ``(num, den, unitat)`` del clip que conté ``t``."""
        from app import bpm_unit
        try:
            for tr in self._trams_map():
                if float(tr[0]) - 1e-6 <= float(t) <= float(tr[1]) + 1e-6:
                    return int(tr.num), int(tr.den), self.unitat_de_tram(tr)
        except Exception:  # noqa: BLE001
            pass
        return (int(self.bpb), int(getattr(self, "beat_type", 4) or 4),
                bpm_unit.unitat_per_defecte(int(self.bpb),
                                             int(getattr(self, "beat_type", 4) or 4)))

    def _edita_marcador_compas_llista(self, fila):
        """Edita el compàs i la unitat d'un marcador des de la llista."""
        from app import dialegs
        from app import marcadors as M
        regs = self._registres_marcadors()
        if not (0 <= int(fila) < len(regs)):
            return False
        m = regs[int(fila)]
        comp = M.llegeix_compas(m.text) or self._metre_a_temps(m.t)
        dlg = dialegs.DialegMarcadorCompas(
            self, num=comp[0], den=comp[1], unit=comp[2])
        if not dlg.exec_():
            return False
        num, den, unit = dlg.resultat()
        return bool(self.afegeix_marcador_compas(m.t, num, den, unit))

    def _menu_marcador_llista(self, pos):
        """Menú contextual de la llista de marcadors."""
        from PyQt5.QtWidgets import QMenu
        from app import marcadors as M
        item = self.llista_marcadors.itemAt(pos)
        if item is None:
            return
        fila = int(item.row())
        regs = self._registres_marcadors()
        if not (0 <= fila < len(regs)):
            return
        tipus = regs[fila].tipus
        menu = QMenu(self)
        act_edit = None
        if tipus == M.TIPUS_COMPAS:
            act_edit = menu.addAction("Edita compàs i unitat…")
        act = menu.addAction("Elimina el marcador")
        triat = menu.exec_(self.llista_marcadors.viewport().mapToGlobal(pos))
        if triat is act_edit and act_edit is not None:
            if hasattr(self, "_edita_marcador_compas_llista"):
                self._edita_marcador_compas_llista(fila)
            return
        if triat is act:
            self.elimina_marcador(fila)

    def _pinta_marcadors(self):
        tl = getattr(self, "timeline", None)
        if tl is not None and hasattr(tl, "set_marcadors"):
            tl.set_marcadors(self._marques_marcadors())
        if hasattr(self, "_omple_llista_marcadors"):
            self._omple_llista_marcadors()
        if hasattr(self, "marcadorsCanviats"):
            self.marcadorsCanviats.emit()
