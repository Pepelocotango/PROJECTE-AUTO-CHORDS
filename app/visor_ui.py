"""Càrrega del visor i estat d'exportació (F3).

Extret de `app/main.py`: placeholder, càrrega del `Visor`, senyals, export
disponible, WAV de treball, editor de nom, audició i conversió amb ffmpeg.
"""
import os
import traceback

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QApplication, QLabel, QMessageBox, QVBoxLayout, QWidget

from . import ffmpeg, pipeline, theme, visor as visor_mod

class VisorUIMixin:
    """Càrrega del visor i export disponible."""

    def _buida_visor_actual(self):
        """Tanca i elimina el visor anterior i qualsevol pàgina vella."""
        vell_v = getattr(self, "visor_ref", None)
        if vell_v is not None:
            try:
                vell_v.close()
            except Exception:  # noqa: BLE001
                pass
            try:
                vell_v.deleteLater()
            except Exception:  # noqa: BLE001
                pass
        placeholder = getattr(self, "_placeholder_visor", None)
        for i in reversed(range(self._stack.count())):
            w = self._stack.widget(i)
            if w is None or w is placeholder:
                continue
            self._stack.removeWidget(w)
            w.setParent(None)
            w.deleteLater()
        self.visor_ref = None
        self.visor_widget = None
        if hasattr(self, "a_grafic_bpm"):
            self.a_grafic_bpm.setEnabled(False)

    def _mostra_placeholder_visor(self):
        self._buida_visor_actual()
        cont = getattr(self, "_placeholder_visor", None)
        if cont is None:
            cont = QWidget()
            cont.setObjectName("placeholder_visor")
            cont.setStyleSheet(
                f"QWidget {{ background: {theme.BG}; color: {theme.TEXT}; }}")
            lay = QVBoxLayout(cont)
            lay.setContentsMargins(20, 20, 20, 20)
            label = QLabel("Sense WAV carregada\n\n"
                           "Selecciona una WAV per activar el visor.")
            label.setAlignment(Qt.AlignCenter)
            label.setWordWrap(True)
            lay.addWidget(label)
            self._placeholder_visor = cont
        if self._stack.indexOf(cont) < 0:
            self._stack.insertWidget(0, cont)   # pàgina 0 = placeholder
        self._stack.setCurrentWidget(cont)
        self.visor_widget = None

    def _detecta_sortida_wav(self, wav):
        if not wav or not os.path.isfile(wav):
            return ""
        sortida = pipeline.carpeta_sortida(wav)
        if os.path.isdir(sortida):
            return sortida
        return ""

    def _carrega_visor(self, wav):
        self._atura_si_sona("recarrega del visor")
        self._buida_visor_actual()
        if not wav or not os.path.isfile(wav):
            self.logger.warning("No s'ha pogut carregar la WAV: %s", wav)
            self.visor_ref = None
            self.b_exec.setEnabled(False)
            self.b_analitza_beats.setEnabled(False)
            self.b_analitza_beats_clip.setEnabled(False)
            self.b_analitza_beats_loop.setEnabled(False)
            self.b_analitza_onsets_loop.setEnabled(False)
            self.b_edita_beats.setEnabled(False)
            self.b_guia.setEnabled(False)
            if hasattr(self, "a_grafic_bpm"):
                self.a_grafic_bpm.setEnabled(False)
            self.b_audio_ini.setEnabled(False)
            self.b_audio_fi.setEnabled(False)
            self.b_analisi_ini.setEnabled(False)
            self.b_analisi_fi.setEnabled(False)
            self._mostra_placeholder_visor()
            return
        try:
            if not self.sortida:
                self.sortida = self._detecta_sortida_wav(wav)
            acords_csv = None
            abc_csv = None
            if self.sortida:
                acords_csv = os.path.join(self.sortida, "acords.csv")
                abc_csv = os.path.join(self.sortida, "estructura_ABC.csv")
                if not os.path.isfile(acords_csv):
                    acords_csv = None
                if not os.path.isfile(abc_csv):
                    abc_csv = None

            if acords_csv is None:
                self.logger.info("Sense resultat processat per %s; obro el visor amb pistes buides", wav)

            self.logger.info("Carregant visor per %s | sortida=%s", wav, self.sortida)
            visor = visor_mod.Visor(
                os.path.abspath(wav),
                acords_csv,
                abc_csv,
                self._transport_bpm(),
                self._transport_bpb(),
                tempo_fix=self.tempo_fix.isChecked(),
                # La carpeta de sortida del PROJECTE va al constructor: així
                # el visor no desa mai cap CSV a `audio/…` (carpeta derivada
                # del WAV).
                sortida=self.sortida or pipeline.carpeta_sortida(wav),
                beat_type=self._transport_beat_type(),
                latencia_cursor_ms=self._latencia_cursor_val(),
            )
            self.visor_ref = visor
            if (hasattr(self, "b_mode_beats")
                    and self.b_mode_beats.isChecked()
                    and hasattr(visor, "timeline")):
                visor.timeline.set_grid_visible(False)
            if hasattr(self, "a_grafic_bpm") and hasattr(visor, "grafic_bpm"):
                visor.grafic_bpm.setVisible(self.a_grafic_bpm.isChecked())
            if hasattr(self, "_aplica_bloquejos_tempo_visor"):
                self._aplica_bloquejos_tempo_visor()
            if hasattr(self, "_registra_drecera") \
                    and hasattr(visor, "_sc_del_marcador"):
                self._registra_drecera(
                    "visor.elimina_marcador",
                    "Esborra el marcador seleccionat", "Visor",
                    "Del", "shortcut", visor._sc_del_marcador,
                    conflicte=False)
            if hasattr(self, "_aplica_dreceres"):
                self._aplica_dreceres()
            self._aplica_beats_guardats(visor)
            # El visor ha de desar els CSV/export a la carpeta de sortida del
            # PROJECTE (no derivar-la del WAV, que viu a <projecte>/audio/).
            visor.sortida = self.sortida or pipeline.carpeta_sortida(wav)
            visor.canvis.connect(self._marca_dirty)   # edicions → projecte «brut»
            visor.beatsChanged.connect(self._on_beats_desplacats)
            for senyal in (visor.canvis, visor.marcadorsCanviats,
                           visor.beatsChanged, visor.tempoCanviat):
                try:
                    senyal.disconnect(self._refresca_guia)
                except (TypeError, AttributeError, RuntimeError):
                    pass
                senyal.connect(self._refresca_guia)
            self._refresca_guia()
            if hasattr(self, "tb_snap"):
                self._canvia_snap()   # reaplica snap/divisió escollits
            self._replica_eina()      # reaplica eina + abast del rang
            # connectem els senyals del visor (icona play/pause + missatges
            # de la caixa d'informacio: desfer/refer...)
            try:
                visor.playStateChanged.disconnect(self._on_play_state)
            except (TypeError, AttributeError):
                pass
            visor.playStateChanged.connect(self._on_play_state)
            try:
                visor.infoMissatge.disconnect(self._missatge_info)
            except (TypeError, AttributeError):
                pass
            visor.infoMissatge.connect(self._missatge_info)
            try:
                visor.loopStateChanged.disconnect(self._on_loop_state)
            except (TypeError, AttributeError):
                pass
            visor.loopStateChanged.connect(self._on_loop_state)
            try:
                visor.timeline.clipSelected.disconnect(self._on_visor_seleccio)
            except (TypeError, AttributeError, RuntimeError):
                pass
            visor.timeline.clipSelected.connect(self._on_visor_seleccio)
            try:
                visor.tempoCanviat.disconnect(self._sincronitza_temps_del_visor)
            except (TypeError, AttributeError, RuntimeError):
                pass
            visor.tempoCanviat.connect(self._sincronitza_temps_del_visor)
            try:
                visor.mapaInconsistent.disconnect(self._avis_mapa_inconsistent)
            except (TypeError, AttributeError, RuntimeError):
                pass
            visor.mapaInconsistent.connect(self._avis_mapa_inconsistent)
            visor.comprova_mapa_sencers(forca=True)
            avisos_tempo = getattr(visor, "_avisos_csv_tempo", ())
            if avisos_tempo:
                self._missatge_info(
                    "El mapa CSV de tempo s'ha reparat: "
                    + " ".join(avisos_tempo))
            try:
                visor.velocitatCanviada.disconnect(
                    self._sincronitza_velocitat)
            except (TypeError, AttributeError, RuntimeError):
                pass
            visor.velocitatCanviada.connect(self._sincronitza_velocitat)
            self._sincronitza_velocitat(
                getattr(visor, "velocitat", 1.0))
            self._on_loop_state(getattr(visor, "loop_on", False))
            self.visor_widget = visor.centralWidget()
            self.visor_widget.setParent(self._stack)
            if self._stack.indexOf(self.visor_widget) < 0:
                self._stack.addWidget(self.visor_widget)   # pagina 1 = visor
            self._stack.setCurrentWidget(self.visor_widget)
            self.visor_widget.show()
            self.b_exec.setEnabled(True)     # hi ha WAV -> es pot analitzar
            self.b_analitza_beats.setEnabled(True)
            self.b_analitza_beats_clip.setEnabled(True)
            self.b_analitza_beats_loop.setEnabled(True)
            self.b_analitza_onsets_loop.setEnabled(True)
            self.b_edita_beats.setEnabled(True)
            self.b_guia.setEnabled(True)
            if hasattr(self, "a_grafic_bpm"):
                self.a_grafic_bpm.setEnabled(True)
            self.b_audio_ini.setEnabled(True)
            self.b_audio_fi.setEnabled(True)
            self.b_analisi_ini.setEnabled(True)
            self.b_analisi_fi.setEnabled(True)
            # Si el visor ja porta MODEL (projecte obert, o anàlisi feta), les
            # exportacions també han d'estar disponibles. Abans només
            # s'activaven al final d'una ANÀLISI → OBRIR UN PROJECTE deixava
            # «Exporta WAV's»/«Exporta partitura» apagats i no feien res.
            self._habilita_export()
            self._actualitza_metro_ui()
            if hasattr(visor, "cont_transport"):
                # el transport viu a la barra de la finestra
                visor.cont_transport.setVisible(False)
            if hasattr(visor, "registre"):
                # el log viu al tauler plegable de la finestra (pas 3)
                visor.registre.setVisible(False)
            visor._embedded = True
            visor.setVisible(False)
            visor.close()
            # Els camps BPM/compàs han de mostrar el transport fins que es
            # seleccione un tram de tempo concret (2B).
            self._sincronitza_temps_del_visor()
            # El visor acaba de crear camps de text: que tampoc capturen drops.
            self._desactiva_drops_fills()
        except Exception as e:  # noqa: BLE001
            self.logger.exception("Crash en carregar el visor per %s", wav)
            self.registra(f"Visor ERROR: {traceback.format_exc()}")
            self.visor_ref = None
            self._mostra_placeholder_visor()
            # Un model invàlid (p. ex. un CSV amb una línia malmesa o un
            # `mapa_tempo.csv` amb un beat_unit desconegut) ha de rebutjar-se
            # amb un missatge VISIBLE i sense tocar cap fitxer (regla #1).
            if hasattr(self, "avisa"):
                self.avisa("Auto Chords",
                           "No s'ha pogut carregar el projecte: el seu model "
                           "no és vàlid.\n"
                           f"{type(e).__name__}: {str(e)[:300]}\n\n"
                           "El projecte no s'ha modificat.")

    def _habilita_export(self):
        """Activa «Exporta WAV's»/«Exporta partitura» si el visor té MODEL.

        El model pot venir d'una anàlisi d'aquesta sessió **o** d'un projecte
        obert (els CSV ja hi són) → en tots dos casos s'ha de poder exportar.
        """
        vr = getattr(self, "visor_ref", None)
        te_model = vr is not None and bool(getattr(vr, "acords", None)
                                           or getattr(vr, "seccions", None))
        self.a_exporta.setEnabled(te_model)
        self.a_exporta_part.setEnabled(te_model)
        accio = getattr(self, "a_exporta_audio", None)
        if accio is not None:
            accio.setEnabled(bool(self._wav_treball()))

    def _avis_mapa_inconsistent(self, text):
        """Avis emergent: el grid BPM/compàs té clips sense compassos sencers.

        Si l'avís ve d'una operació que encara es pot desfer, l'usuari pot
        conservar el canvi o descartar-lo (s'executa l'undo de tota l'operació).
        En carregar un projecte sense historial només es pot acceptar.
        """
        self.logger.warning("mapa de tempo inconsistent: %s", text)
        self.registra("Mapa de tempo: " + str(text).replace("\n", " "))
        if not self._interactiu():
            return
        vr = getattr(self, "visor_ref", None)
        pot_descartar = bool(vr is not None and (
            getattr(vr, "_undo_pending", None) is not None
            or getattr(vr, "_undo_stack", None)))
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Mapa de tempo/compàs")
        box.setText(str(text))
        box.setInformativeText(
            "El canvi deixa clips sense compassos sencers. Pots conservar-lo "
            "o descartar tota l'operació." if pot_descartar else
            "El projecte té clips sense compassos sencers. Ajusta el BPM, el "
            "compàs o les fronteres del clip.")
        b_aplica = box.addButton("Conserva el canvi", QMessageBox.AcceptRole)
        b_descarta = None
        if pot_descartar:
            b_descarta = box.addButton("Descarta el canvi",
                                       QMessageBox.RejectRole)
        box.setDefaultButton(b_aplica)
        box.exec_()
        if b_descarta is not None and box.clickedButton() is b_descarta:
            # El senyal s'emet dins l'operació; l'undo s'ha de fer quan
            # `_undo_commit` haja tancat la transacció.
            self.registra("Mapa de tempo: canvi descartat per l'usuari")
            QTimer.singleShot(0, self._undo_visor)

    def _wav_treball(self):
        """Ruta de la còpia WAV de treball del projecte (o del WAV obert)."""
        if self.projecte is not None:
            ruta = self.projecte.ruta_audio()
            if ruta and os.path.isfile(ruta):
                return ruta
        ruta = self.wav_edit.text().strip()
        return ruta if ruta and os.path.isfile(ruta) else ""

    def _posa_nom_editor(self, nom):
        """El panell «Tipus d'acord» vol escriure `nom` a la casella de l'editor.

        Només l'omple (el visor també hi posa el focus); **no aplica** res.
        """
        vr = getattr(self, "visor_ref", None)
        if vr is None:
            self.avisa_info("Auto Chords", "Obre un tema i tria un acord abans "
                                           "de fer servir el panell dels tipus.")
            return
        vr.posa_nom_editor(nom)

    def _escolta_notes(self, notes, preset=""):
        """Audició d'un tipus d'acord (e-piano) demanada pel panell.

        Ho toca el visor amb un motor efímer (`Visor.toca_notes`): no toca la
        reproducció de la cançó i mai aixeca (si l'àudio falla, s'avisa).
        """
        vr = getattr(self, "visor_ref", None)
        if vr is None:
            self.avisa_info("Tipus d'acord",
                            "Obre un tema abans d'escoltar l'acord.")
            return
        if not vr.toca_notes(notes, preset=preset or None):
            self.avisa("Tipus d'acord",
                       "No s'ha pogut reproduir l'àudio (mira el log).")

    def _atura_si_sona(self, motiu):
        """Atura el reproductor abans d'una operacio pesada (no te sentit
        continuar sonant mentre s'analitza o es redibuixa el visor)."""
        vr = getattr(self, "visor_ref", None)
        if vr is not None and getattr(vr, "sona", False):
            self.registra(f"⏸ aturo el reproductor ({motiu})")
            vr.play_stop()

    def _assegura_wav(self, ruta):
        """Si `ruta` no és un WAV PCM 16 bits, el converteix amb ffmpeg.

        Retorna la ruta del WAV de treball (o `ruta` si ja ho era).
        """
        if ffmpeg.es_wav_pcm16(ruta):
            return ruta
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.registra(f"Convertint «{os.path.basename(ruta)}» a WAV "
                          "(ffmpeg)…")
            wav = ffmpeg.converteix_a_wav(ruta, self.registra)
        finally:
            QApplication.restoreOverrideCursor()
        return wav
