"""Suite de test — Gui

> Suite CONSOLIDADA (Fase 4, 2026-10-19): fusiona 29 mòduls de test que abans
> vivien separats a `tests/`. Cada bloc conserva el seu codi original íntegre
> (només s'han renombrat els símbols de nivell superior que xocaven i s'han
> unificat els imports). Cobertura intacta: cap test eliminat.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _temporals  # noqa: E402
_ = _temporals  # higiene: esborra els temporals en plegar

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["AUTO_CHORDS_TEST"] = "1"      # no llegir recents reals

# HIGIENE: la suite no ha d'escriure la llista de recents ni el marcador de
# sessió de l'usuari. Abans hi quedaven desenes de `/tmp/tmpXXXX/P1/P1.acproj`.
# Es redirigixen els FITXERS a un directori temporal (no es desactiva la
# funcionalitat: els tests que la comproven continuen veient el fitxer).
import tempfile as _tempfile  # noqa: E402
from unittest.mock import patch as _patch  # noqa: E402
from app.main import Finestra as _Finestra  # noqa: E402
_DIR_SUITE = _tempfile.mkdtemp(prefix="ac_suite_")
_patch.object(_Finestra, "_recents_path",
              lambda self: os.path.join(_DIR_SUITE, "recents.json")).start()
_patch.object(_Finestra, "_sessio_path",
              lambda self: os.path.join(_DIR_SUITE, "sessio.json")).start()

import unittest
import uuid
import json
import shutil
import tempfile
import wave
from app import pipeline
from app import projecte
from app import ffmpeg
from unittest.mock import patch
from PyQt5.QtWidgets import QFileDialog
from app import config
from app import main as app_main
from PyQt5.QtWidgets import QMessageBox
import threading
import time
import PyQt5.QtWidgets as QW
from app import audio_out
from app import visor as app_visor
from app import visor
import types
from app.main import Finestra
from PyQt5.QtWidgets import QApplication
from app import dialegs
from app import graella
import copy
from PyQt5.QtWidgets import QLabel, QMenu, QPushButton, QToolBar
from app import visor as visor_mod
import numpy as np
from app.visor import Visor
from PyQt5.QtCore import QEvent, QPointF, Qt
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtGui import QKeyEvent
from PyQt5.QtWidgets import QDockWidget
from app import xifrat
import re
from app import theme
from app import timeline_items
from app import tempo_map as tm
from app.visor_tempo import TempoMixin
from app import timeline_layers as L
from app.grafic_bpm import GraficBpm
from app.timeline_base import LOOP_GRAB_PX, loop_after_drag
import random
from PyQt5.QtWidgets import QInputDialog


def tearDownModule():
    _projecte_backups_tearDownModule()
    _projectes_gui_tearDownModule()
    _tancament_tearDownModule()
    _tancar_sonant_tearDownModule()
    _canvi_wav_tearDownModule()
    _avis_audio_tearDownModule()
    _avis_reanalisi_tearDownModule()
    _autocomprovacio_ffmpeg_tearDownModule()
    _cursor_loop_tearDownModule()
    _esquema_ui_doc_tearDownModule()
    _fitxer_llarg_tearDownModule()
    _loop_boto_tearDownModule()
    _model_gran_tearDownModule()
    _panell_xifrat_tearDownModule()
    _vista_segueix_model_tearDownModule()


# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_projecte.py
# ══════════════════════════════════════════════════════════════════════════
"""Projectes — carpeta AUTOCONTINGUDA (regla de producte «com un DAW»).

Comprova que `app/projecte.py` crea una carpeta que ho conté tot (l'àudio
copiat a `audio/`, els CSVs i el document `.acproj`) i que **no depèn de fora**:
si s'esborra l'original o es mou la carpeta sencera, el projecte s'obre igual.
"""


def _wav(ruta, dur=5.0):
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * int(44100 * dur))


class BaseProjecte(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)


class TestCrea(BaseProjecte):
    def test_crea_converteix_directament_dins_del_projecte(self):
        origen = os.path.join(self.td, "tema.mp3")
        with open(origen, "wb") as f:
            f.write(b"original")
        desti = os.path.join(self.td, "Projecte")
        destinacions = []

        def converteix(_origen, log=None, dest=None):
            destinacions.append(dest)
            _wav(dest, dur=1.0)
            return dest

        with patch.object(ffmpeg, "converteix_a_wav",
                          side_effect=converteix):
            p = projecte.Projecte.crea(desti, origen)

        self.assertEqual(len(destinacions), 1)
        self.assertEqual(os.path.commonpath(
            [p.carpeta, destinacions[0]]), p.carpeta)
        self.assertEqual(os.listdir(os.path.join(p.carpeta, "audio")),
                         ["tema.wav"])
        self.assertFalse(os.path.exists(
            os.path.join(self.td, "tema_convertit.wav")))
        with open(origen, "rb") as f:
            self.assertEqual(f.read(), b"original")

    def test_fallada_de_conversio_no_deixa_audio_parcial(self):
        origen = os.path.join(self.td, "tema.mp3")
        with open(origen, "wb") as f:
            f.write(b"original")
        desti = os.path.join(self.td, "Projecte")
        with patch.object(ffmpeg, "converteix_a_wav",
                          side_effect=RuntimeError("ffmpeg falla")):
            with self.assertRaises(projecte.ProjecteError):
                projecte.Projecte.crea(desti, origen)
        self.assertFalse(os.path.exists(os.path.join(desti, "audio")))

    def test_carpeta_autocontinguda(self):
        wav = os.path.join(self.td, "tema.wav")
        _wav(wav)
        carp = os.path.join(self.td, "La meva cançó")
        p = projecte.Projecte.crea(carp, wav, bpm=138.0, bpb=4)
        self.assertTrue(os.path.isfile(p.ruta_acproj))
        self.assertTrue(os.path.isfile(p.ruta_audio()),
                        "l'àudio s'ha de copiar dins el projecte")
        self.assertTrue(os.path.isdir(os.path.join(carp, "audio")))
        # ruta d'àudio RELATIVA, dins el projecte
        self.assertEqual(p.dades["audio"], os.path.join("audio", "tema.wav"))
        self.assertEqual(p.dades["format"], projecte.FORMAT)

    def test_no_trepitja_carpeta_amb_contingut(self):
        wav = os.path.join(self.td, "tema.wav")
        _wav(wav)
        carp = os.path.join(self.td, "no-buida")
        os.makedirs(carp)
        with open(os.path.join(carp, "cosa.txt"), "w") as f:
            f.write("x")
        with self.assertRaises(projecte.ProjecteError):
            projecte.Projecte.crea(carp, wav)

    def test_audio_inexistent_peta(self):
        with self.assertRaises(projecte.ProjecteError):
            projecte.Projecte.crea(os.path.join(self.td, "P"),
                                   os.path.join(self.td, "no.wav"))


    def test_crea_ja_deixa_tot_el_model(self):
        """Un projecte nou neix COMPLET: es pot treballar i exportar sense analitzar."""
        wav = os.path.join(self.td, "tema.wav")
        _wav(wav, 2.0)
        carp = os.path.join(self.td, "P")
        p = projecte.Projecte.crea(carp, wav, bpm=138.0, bpb=4)
        for nom in ("acords.csv", "estructura_ABC.csv", "mapa_tempo.csv"):
            self.assertTrue(os.path.isfile(os.path.join(carp, nom)),
                            f"falta {nom} en crear el projecte")
        with open(os.path.join(carp, "acords.csv"), encoding="utf-8") as fh:
            self.assertEqual(fh.read().strip(), "0.000000,2.000000,N")
        with open(os.path.join(carp, "mapa_tempo.csv"),
                  encoding="utf-8") as fh:
            files = fh.read().strip().splitlines()
        self.assertEqual(files[0], "inici,fi,bpm,tipus,compassos,agrupacio,n,beat_unit")
        self.assertIn("138.000000,normal,4/4", files[1])
        self.assertTrue(os.path.isfile(p.ruta_acproj))


class TestAutocontencio(BaseProjecte):
    def test_esborra_original_i_mou_la_carpeta(self):
        wav = os.path.join(self.td, "tema.wav")
        _wav(wav)
        carp = os.path.join(self.td, "P1")
        p = projecte.Projecte.crea(carp, wav, bpm=99.0)
        self.assertEqual(p.dades["tempo"]["bpm"], 99.0)

        os.remove(wav)                       # l'original desapareix
        munt = os.path.join(self.td, "TOTALMENT_ALTRA_UBICACIO")
        shutil.move(carp, munt)              # movem la carpeta SENcera

        p2 = projecte.Projecte.obre(munt)
        self.assertTrue(p2.audio_present(), "el projecte ha de ser autocontingut")
        self.assertEqual(p2.nom, "P1")
        self.assertEqual(p2.dades["tempo"]["bpm"], 99.0)


class TestObreDesa(BaseProjecte):
    def _projecte(self, nom="P"):
        wav = os.path.join(self.td, nom + ".wav")
        _wav(wav)
        return projecte.Projecte.crea(os.path.join(self.td, nom), wav,
                                      bpm=120.0, bpb=3, fix=True,
                                      opcions={"chords": {"foo": 1}})

    def test_obre_per_carpeta_i_per_fitxer(self):
        p = self._projecte()
        per_carpeta = projecte.Projecte.obre(p.carpeta)
        per_fitxer = projecte.Projecte.obre(p.ruta_acproj)
        self.assertEqual(per_carpeta.dades["tempo"]["bpb"], 3)
        self.assertEqual(per_fitxer.dades["tempo"]["bpb"], 3)

    def test_roundtrip_tempo_opcions(self):
        p = self._projecte("RT")
        p.dades["tempo"]["bpm"] = 144.5
        p.desa()
        p2 = projecte.Projecte.obre(p.carpeta)
        self.assertEqual(p2.dades["tempo"]["bpm"], 144.5)
        self.assertEqual(p2.dades["opcions"], {"chords": {"foo": 1}})
        self.assertNotIn("vista", p2.dades)

    def test_projecte_antic_amb_vista_el_descarta(self):
        p = self._projecte("V")
        with open(p.ruta_acproj, encoding="utf-8") as f:
            dades = json.load(f)
        dades["vista"] = {"zoom": 7}
        with open(p.ruta_acproj, "w", encoding="utf-8") as f:
            json.dump(dades, f)
        p2 = projecte.Projecte.obre(p.carpeta)
        self.assertNotIn("vista", p2.dades)
        p2.desa()
        with open(p2.ruta_acproj, encoding="utf-8") as f:
            self.assertNotIn("vista", json.load(f))

    def test_desa_es_valid_i_no_deixa_temporals(self):
        p = self._projecte("AT")
        p.desa()
        with open(p.ruta_acproj, encoding="utf-8") as f:
            json.load(f)                     # ha de ser JSON vàlid
        sobres = [f for f in os.listdir(p.carpeta) if f.endswith(".tmp")]
        self.assertEqual(sobres, [], f"no han de quedar temporals: {sobres}")

    def test_format_antic_es_rebutja(self):
        """Un projecte sense `format` (versió 0) no es migra."""
        td = tempfile.mkdtemp()
        ap = os.path.join(td, "vell.acproj")
        with open(ap, "w", encoding="utf-8") as f:
            json.dump({"nom": "VELL", "tempo": {"bpm": 120, "bpb": 4}}, f)
        with self.assertRaises(projecte.ProjecteError):
            projecte.Projecte.obre(ap)

    def test_format_mes_nou_peta(self):
        p = self._projecte("FUT")
        with open(p.ruta_acproj, "w", encoding="utf-8") as f:
            f.write(json.dumps({"format": 99, "nom": "FUT"}))
        with self.assertRaises(projecte.ProjecteError):
            projecte.Projecte.obre(p.carpeta)

    # ── Casos límit (validació) ──────────────────────────────────────────────
    def test_obre_amb_dos_acproj_peta(self):
        p = self._projecte("DOS")
        with open(os.path.join(p.carpeta, "altre.acproj"), "w",
                  encoding="utf-8") as f:
            f.write("{}")
        with self.assertRaises(projecte.ProjecteError):
            projecte.Projecte.obre(p.carpeta)

    def test_no_sobreescriu_projecte_existent(self):
        wav = os.path.join(self.td, "tema.wav")
        _wav(wav)
        carp = os.path.join(self.td, "P")
        projecte.Projecte.crea(carp, wav)
        with self.assertRaises(projecte.ProjecteError):
            projecte.Projecte.crea(carp, wav)

    def test_no_es_projecte(self):
        self.assertFalse(projecte.es_projecte(os.path.join(self.td, "res")))
        wav = os.path.join(self.td, "sol.wav")
        _wav(wav)
        self.assertFalse(projecte.es_projecte(wav))


class TestDuplica(BaseProjecte):
    def test_desa_com_canvia_de_carpeta_i_nom(self):
        wav = os.path.join(self.td, "tema.wav")
        _wav(wav)
        p = projecte.Projecte.crea(os.path.join(self.td, "Original"), wav)
        desti = os.path.join(self.td, "Còpia")
        q = p.duplica(desti)
        self.assertTrue(os.path.isfile(q.ruta_acproj))
        self.assertTrue(os.path.isfile(q.ruta_audio()))
        self.assertEqual(os.path.basename(q.ruta_acproj), "Còpia" + projecte.EXT)
        self.assertEqual(q.nom, "Còpia")
        # el projecte original no s'ha tocat
        self.assertTrue(os.path.isfile(p.ruta_acproj))

    def test_desti_existent_peta(self):
        wav = os.path.join(self.td, "tema.wav")
        _wav(wav)
        p = projecte.Projecte.crea(os.path.join(self.td, "A"), wav)
        os.makedirs(os.path.join(self.td, "B"))
        with self.assertRaises(projecte.ProjecteError):
            p.duplica(os.path.join(self.td, "B"))

    def test_no_es_pot_copiar_dins_d_ell_mateix(self):
        wav = os.path.join(self.td, "tema.wav")
        _wav(wav)
        p = projecte.Projecte.crea(os.path.join(self.td, "A"), wav)
        with self.assertRaises(projecte.ProjecteError):
            p.duplica(os.path.join(p.carpeta, "sub"))


class TestCarpetaAntiga(BaseProjecte):
    def test_crea_rebutja_carpeta_antiga_sense_tocar_el_mapa(self):
        wav = os.path.join(self.td, "tema.wav")
        _wav(wav)
        carp = pipeline.carpeta_sortida(wav)
        os.makedirs(carp, exist_ok=True)
        mapa = os.path.join(carp, "mapa_tempo.csv")
        antic = "inici,fi,bpm,tipus,compassos,agrupacio,n,beat_unit\n"
        with open(mapa, "w", encoding="utf-8") as f:
            f.write(antic)
        with self.assertRaises(projecte.ProjecteError):
            projecte.Projecte.crea(carp, wav)
        with open(mapa, encoding="utf-8") as f:
            self.assertEqual(f.read(), antic)

    def test_carpeta_antiga_no_es_un_projecte(self):
        wav = os.path.join(self.td, "tema.wav")
        _wav(wav)
        carp = pipeline.carpeta_sortida(wav)
        os.makedirs(carp, exist_ok=True)
        with open(os.path.join(carp, "acords.csv"), "w",
                  encoding="utf-8") as f:
            f.write("0.0,1.0,C\n")
        self.assertFalse(projecte.es_projecte(wav))

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_projecte_backups.py
# ══════════════════════════════════════════════════════════════════════════
"""Projectes — backups versionats + sessió/recuperació (fase 3).

- `Projecte.fes_backup()`: còpia dins `backup/<data-hora>/` (document + model +
  àudio) i rotació perquè no creixin sense control.
- Sessió: marcador `sessio.json` (s'escriu amb un projecte obert i es neteja al
  tancament net); a l'arrencada, `_sessio_pendent()` retorna el projecte a
  oferir si l'app va caure.
"""


_VIVES = []


def _projecte_backups___wav(dur=2.0):
    d = tempfile.mkdtemp()
    ruta = os.path.join(d, "tema.wav")
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * int(44100 * dur))
    return ruta


def _finestra():
    f = app_main.Finestra()
    _VIVES.append(f)
    return f


def _obre_wav(f, wav, nom="Projecte1"):
    acproj = os.path.join(os.path.dirname(wav), nom + ".acproj")
    with patch.object(QFileDialog, "getOpenFileName", return_value=(wav, "")), \
            patch.object(QFileDialog, "getSaveFileName",
                         return_value=(acproj, "")):
        f.tria_wav()
    return f.projecte


# ── Backups (model) ──────────────────────────────────────────────────────────
class TestBackups(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()

    def _projecte(self):
        wav = _projecte_backups___wav()
        return projecte.Projecte.crea(os.path.join(self.td, "P"), wav, bpm=120.0)

    def test_fes_backup_guarda_document_model_i_crua(self):
        p = self._projecte()
        with open(p.ruta_csv_acords(), "w", encoding="utf-8") as f:
            f.write("0.0,1.0,C\n1.0,5.0,Am\n")
        with open(p.ruta_csv_estructura(), "w", encoding="utf-8") as f:
            f.write("inici_s,fi_s,durada_s,lletra,família,compas_ini,compas_fi\n")
            f.write("0.0,5.0,5.0,A,A,1.1,1.5\n")
        with open(os.path.join(p.carpeta, pipeline.NOM_MARCADORS), "w",
                  encoding="utf-8") as f:
            f.write("t_s\n1.0\n")
        # El CRU viu DINS el document: ha d'anar a la còpia amb el `.acproj`.
        p.dades["analisi"] = {"chords": [[0.0, "C"], [1.0, "Am"]],
                              "segments": [[0.0, 5.0, 0, "A"]]}
        dest = p.fes_backup()
        for nom in (os.path.basename(p.ruta_acproj), "acords.csv",
                    "estructura_ABC.csv", pipeline.NOM_MARCADORS):
            self.assertTrue(os.path.isfile(os.path.join(dest, nom)), nom)
        copia_audio = os.path.join(dest, projecte.NOM_AUDIO_DIR,
                                   os.path.basename(p.ruta_audio()))
        self.assertTrue(os.path.isfile(copia_audio))
        with open(copia_audio, "rb") as f:
            bytes_backup = f.read()
        with open(p.ruta_audio(), "rb") as f:
            self.assertEqual(bytes_backup, f.read())
        with open(os.path.join(dest, os.path.basename(p.ruta_acproj)),
                  encoding="utf-8") as f:
            copia = json.load(f)
        self.assertIn("analisi", copia)
        self.assertEqual(copia["analisi"]["chords"], [[0.0, "C"], [1.0, "Am"]])
        self.assertEqual(len(p.backups()), 1)

    def test_backup_detecta_canvis_al_wav(self):
        p = self._projecte()
        self.assertIsNotNone(p.fes_backup())
        self.assertIsNone(p.fes_backup())
        # L'app publica l'àudio amb os.replace; imitem eixa escriptura atòmica
        # perquè un hardlink de backup no es modifique en lloc.
        temporal = p.ruta_audio() + ".nou"
        _wav(temporal, dur=3.0)
        os.replace(temporal, p.ruta_audio())
        self.assertIsNotNone(p.fes_backup())
        self.assertEqual(len(p.backups()), 2)

    def test_backup_audio_comparteix_inode_si_no_ha_canviat(self):
        p = self._projecte()
        primer = p.fes_backup()
        audio_primer = os.path.join(
            primer, projecte.NOM_AUDIO_DIR,
            os.path.basename(p.ruta_audio()))
        try:
            mateix = os.path.samefile(p.ruta_audio(), audio_primer)
        except OSError:
            self.skipTest("el sistema de fitxers no suporta hardlinks")
        if not mateix:
            self.skipTest("hardlinks no disponibles en este entorn")
        p.dades["tempo"]["bpm"] = 130.0
        segon = p.fes_backup()
        audio_segon = os.path.join(
            segon, projecte.NOM_AUDIO_DIR,
            os.path.basename(p.ruta_audio()))
        self.assertTrue(os.path.samefile(p.ruta_audio(), audio_primer))
        self.assertTrue(os.path.samefile(p.ruta_audio(), audio_segon))

    def test_backup_audio_antic_sobreviu_a_edicio_atomica(self):
        p = self._projecte()
        primer = p.fes_backup()
        audio_primer = os.path.join(
            primer, projecte.NOM_AUDIO_DIR,
            os.path.basename(p.ruta_audio()))
        with open(audio_primer, "rb") as f:
            abans = f.read()
        temporal = p.ruta_audio() + ".nou"
        _wav(temporal, dur=3.0)
        os.replace(temporal, p.ruta_audio())
        p.fes_backup()
        with open(audio_primer, "rb") as f:
            self.assertEqual(f.read(), abans)
        with open(p.ruta_audio(), "rb") as f:
            self.assertNotEqual(f.read(), abans)

    def test_backup_funciona_si_no_hi_ha_hardlinks(self):
        p = self._projecte()
        with patch.object(projecte.os, "link", side_effect=OSError("no")):
            dest = p.fes_backup()
        self.assertIsNotNone(dest)
        copia = os.path.join(dest, projecte.NOM_AUDIO_DIR,
                             os.path.basename(p.ruta_audio()))
        self.assertTrue(os.path.isfile(copia))

    def test_no_duplica_si_no_canvia(self):
        p = self._projecte()
        self.assertIsNotNone(p.fes_backup())
        self.assertIsNone(p.fes_backup(), "sense canvis no ha de duplicar")
        self.assertEqual(len(p.backups()), 1)
        p.dades["tempo"]["bpm"] = 140.0
        self.assertIsNotNone(p.fes_backup(), "amb canvi sí que en fa una altra")
        self.assertEqual(len(p.backups()), 2)

    def test_backup_captura_l_estat_viu(self):
        p = self._projecte()
        p.dades["tempo"]["bpm"] = 173.0
        dest = p.fes_backup()
        with open(os.path.join(dest, os.path.basename(p.ruta_acproj)),
                  encoding="utf-8") as f:
            b = json.load(f)
        self.assertEqual(b["tempo"]["bpm"], 173.0)

    def test_rota_backups(self):
        p = self._projecte()
        for k in range(5):
            p.dades["tempo"]["bpm"] = 120.0 + k
            p.fes_backup(max_backups=3)
        self.assertEqual(len(p.backups()), 3)

    def test_rota_backups_zero_no_rota(self):
        p = self._projecte()
        for k in range(3):
            p.dades["tempo"]["bpm"] = 120.0 + k
            p.fes_backup(max_backups=0)          # 0 = no esborrar res
        self.assertEqual(len(p.backups()), 3)

    def test_backups_sense_carpeta(self):
        p = self._projecte()
        self.assertEqual(p.backups(), [])        # encara no s'ha fet cap backup

    def test_molts_backups_dins_el_mateix_segon(self):
        """La rotació ha de quedar-se els MÉS NOUS, ni que comparteixin segon."""
        p = self._projecte()
        creats = []
        for k in range(15):
            p.dades["tempo"]["bpm"] = 100.0 + k      # distints → cada un compta
            creats.append(p.fes_backup(max_backups=10))
        queden = p.backups()
        self.assertEqual(len(queden), 10)
        # noms ÚNICS (no es reutilitza cap nom esborrat)
        noms = [os.path.basename(b) for b in queden]
        self.assertEqual(len(set(noms)), len(noms))
        # els 10 més NOUS (els 10 darrers creats) són els que queden
        esperats = {os.path.abspath(c) for c in creats[-10:]}
        self.assertEqual({os.path.abspath(b) for b in queden}, esperats)

    def test_restaura_backup_recupera_model_i_crea_xarxa(self):
        p = self._projecte()
        with open(p.ruta_csv_acords(), "w", encoding="utf-8") as f:
            f.write("0.0,1.0,C\n")
        primer = p.fes_backup()
        with open(p.ruta_csv_acords(), "w", encoding="utf-8") as f:
            f.write("0.0,1.0,G\n")
        p2 = p.restaura_backup(primer)
        with open(p2.ruta_csv_acords(), encoding="utf-8") as f:
            self.assertEqual(f.read(), "0.0,1.0,C\n")
        self.assertGreaterEqual(len(p2.backups()), 2)
        # La còpia de seguretat conté l'estat que hi havia ABANS de restaurar.
        with open(os.path.join(p2.backups()[-1], "acords.csv"),
                  encoding="utf-8") as f:
            self.assertEqual(f.read(), "0.0,1.0,G\n")

    def test_restaura_backup_fora_de_backup_es_rebutja(self):
        p = self._projecte()
        with self.assertRaises(projecte.ProjecteError):
            p.restaura_backup(self.td)


# ── Sessió + autosave (GUI) ──────────────────────────────────────────────────
class _BaseGUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = app_main.QApplication.instance() or app_main.QApplication([])

    def setUp(self):
        self.td = tempfile.mkdtemp()
        self._p = patch.object(config, "DADES_DIR", self.td)
        self._p.start()

    def tearDown(self):
        self._p.stop()
        try:
            import _qt_neteja
        except ImportError:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import _qt_neteja
        ws, _VIVES[:] = _VIVES[:], []
        for w in ws:
            w.dirty = False
        _qt_neteja.tanca_i_destrueix(*ws)


class TestRestauraBackupGUI(_BaseGUI):
    def test_restaura_des_de_la_gui(self):
        f = _finestra()
        p = _obre_wav(f, _projecte_backups___wav())
        with open(p.ruta_csv_acords(), "w", encoding="utf-8") as fh:
            fh.write("0.0,2.0,C\n")
        b = p.fes_backup()
        with open(p.ruta_csv_acords(), "w", encoding="utf-8") as fh:
            fh.write("0.0,2.0,G\n")
        with patch.object(QInputDialog, "getItem",
                          return_value=(os.path.basename(b), True)):
            f._restaura_backup_ui()
        with open(f.projecte.ruta_csv_acords(), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "0.0,2.0,C\n")
        self.assertGreaterEqual(len(f.projecte.backups()), 2)


class TestSessio(_BaseGUI):
    def test_marca_i_sessio_pendent(self):
        f = _finestra()
        p = _obre_wav(f, _projecte_backups___wav())
        self.assertTrue(os.path.isfile(f._sessio_path()),
                        "en obrir un projecte s'ha de marcar la sessió")
        self.assertEqual(f._sessio_pendent(), os.path.abspath(p.ruta_acproj))
        self.assertFalse(os.path.isfile(f._sessio_path()),
                         "el marcador s'ha de netejar en llegir-lo")

    def test_sessio_pendent_sense_marcador(self):
        f = _finestra()
        self.assertIsNone(f._sessio_pendent())

    def test_sessio_pendent_amb_acproj_inexistent(self):
        f = _finestra()
        with open(f._sessio_path(), "w", encoding="utf-8") as fh:
            json.dump({"acproj": os.path.join(self.td, "no-existeix.acproj")}, fh)
        self.assertIsNone(f._sessio_pendent())
        self.assertFalse(os.path.isfile(f._sessio_path()))

    def test_close_net_neteja_la_sessio(self):
        f = _finestra()
        _obre_wav(f, _projecte_backups___wav())
        self.assertTrue(os.path.isfile(f._sessio_path()))
        f.dirty = False
        f.close()
        self.assertFalse(os.path.isfile(f._sessio_path()))


class TestAutosave(_BaseGUI):
    def test_autosave_nomes_amb_canvis(self):
        f = _finestra()
        p = _obre_wav(f, _projecte_backups___wav())
        f._fes_autosave()                 # net -> no ha de fer res
        self.assertEqual(p.backups(), [])
        f._marca_dirty()
        f._fes_autosave()
        self.assertEqual(len(p.backups()), 1)

    def test_autosave_captura_el_tempo_dels_widgets(self):
        f = _finestra()
        p = _obre_wav(f, _projecte_backups___wav())
        f.bpm.setText("155.0")
        f._marca_dirty()
        f._fes_autosave()
        dest = p.backups()[0]
        with open(os.path.join(dest, os.path.basename(p.ruta_acproj)),
                  encoding="utf-8") as fh:
            b = json.load(fh)
        self.assertEqual(b["tempo"]["bpm"], 155.0)


def _projecte_backups_tearDownModule():
    try:
        import _qt_neteja
    except ImportError:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_projectes_gui.py
# ══════════════════════════════════════════════════════════════════════════
"""Projectes — cicle de vida a la GUI (fase 2): obrir WAV → projecte
autocontingut, desar / desar com / desar una còpia / reverteix, recents,
«brut» i títol.
"""


_projectes_gui___VIVES = []


def _projectes_gui___wav(dur=2.0):
    d = tempfile.mkdtemp()          # dir únic per a cada WAV (evita xocs)
    ruta = os.path.join(d, "tema.wav")
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * int(44100 * dur))
    return ruta


def _projectes_gui___finestra():
    f = app_main.Finestra()
    _projectes_gui___VIVES.append(f)
    return f


def _projectes_gui___obre_wav(f, wav, nom="Projecte1"):
    """Simula «Obre WAV» triant WAV + ubicació del projecte."""
    acproj = os.path.join(os.path.dirname(wav), nom + ".acproj")
    with patch.object(QFileDialog, "getOpenFileName", return_value=(wav, "")), \
            patch.object(QFileDialog, "getSaveFileName",
                         return_value=(acproj, "")):
        f.tria_wav()
    return f.projecte


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = app_main.QApplication.instance() or app_main.QApplication([])

    def setUp(self):
        # Aïlla els recents (no escriure al DADES_DIR real).
        self.td = tempfile.mkdtemp()
        self._patches = [patch.object(config, "DADES_DIR", self.td)]
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in self._patches:
            p.stop()
        try:
            import _qt_neteja
        except ImportError:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import _qt_neteja
        ws, _projectes_gui___VIVES[:] = _projectes_gui___VIVES[:], []
        for w in ws:
            w.dirty = False          # no volem el prompt de tancament als tests
        _qt_neteja.tanca_i_destrueix(*ws)


class TestObreWavCreaProjecte(_Base):
    def test_projecte_autocontingut(self):
        f = _projectes_gui___finestra()
        wav = _projectes_gui___wav()
        p = _projectes_gui___obre_wav(f, wav)
        self.assertIsNotNone(p, "s'hauria d'haver creat un projecte")
        # carpeta = <dir del wav>/Projecte1
        self.assertEqual(p.carpeta, os.path.join(os.path.dirname(wav), "Projecte1"))
        self.assertTrue(os.path.isfile(p.ruta_audio()), "àudio copiat a dins")
        self.assertEqual(f.sortida, p.carpeta)
        self.assertEqual(f.visor_ref._carpeta_acords(), p.carpeta,
                         "el visor ha de desar els CSV al PROJECTE, no dins audio/")
        self.assertIsNotNone(f.visor_ref, "s'hauria d'haver carregat el visor")
        self.assertIn("Projecte1", f.windowTitle())
        self.assertFalse(f.dirty)

    def test_carpeta_antiga_no_es_migra_sense_confirmacio(self):
        f = _projectes_gui___finestra()
        wav = _projectes_gui___wav()
        carp = pipeline.carpeta_sortida(wav)
        os.makedirs(carp, exist_ok=True)
        mapa = os.path.join(carp, "mapa_tempo.csv")
        with open(mapa, "w", encoding="utf-8") as fh:
            fh.write("antic\n")
        f._obri_des_de_wav(wav)
        self.assertIsNone(f.projecte)
        self.assertTrue(os.path.isdir(carp))
        with open(mapa, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "antic\n")

    def test_recarrega_del_visor_no_acumula_widgets(self):
        f = _projectes_gui___finestra()
        wav = _projectes_gui___wav()
        _projectes_gui___obre_wav(f, wav)
        vell = f.visor_widget
        abans = f._stack.count()
        f._carrega_visor(wav)
        self.assertEqual(f._stack.count(), abans)
        self.assertLess(f._stack.indexOf(vell), 0)
        self.assertIsNot(f.visor_widget, vell)
        self.assertIsNotNone(f.visor_ref)
        self.assertIsNotNone(f._placeholder_visor)
        f._mostra_placeholder_visor()
        self.assertEqual(f._stack.count(), 1)

    def test_esborra_original_i_el_projecte_obre(self):
        f = _projectes_gui___finestra()
        wav = _projectes_gui___wav()
        p = _projectes_gui___obre_wav(f, wav)
        os.remove(wav)                        # l'original ja no hi és
        f2 = _projectes_gui___finestra()
        f2._obre_ruta_projecte(p.ruta_acproj)
        self.assertIsNotNone(f2.projecte)
        self.assertTrue(f2.projecte.audio_present())


class TestDesa(_Base):
    def test_desa_escriu_el_document(self):
        f = _projectes_gui___finestra()
        p = _projectes_gui___obre_wav(f, _projectes_gui___wav())
        f.bpm.setText("133.0")
        f._marca_dirty()
        self.assertTrue(f.dirty)
        f._desa_projecte()
        self.assertFalse(f.dirty)
        p2 = projecte.Projecte.obre(p.ruta_acproj)
        self.assertEqual(p2.dades["tempo"]["bpm"], 133.0)

    def test_desa_una_copia_no_canvia_el_projecte(self):
        f = _projectes_gui___finestra()
        p = _projectes_gui___obre_wav(f, _projectes_gui___wav())
        desti = os.path.join(self.td, "COPIA.acproj")
        with patch.object(QFileDialog, "getSaveFileName",
                          return_value=(desti, "")):
            f._desa_copia()
        self.assertEqual(f.projecte.carpeta, p.carpeta,
                         "una còpia no ha de canviar el projecte actiu")
        self.assertTrue(os.path.isfile(
            os.path.join(self.td, "COPIA", "COPIA.acproj")))

    def test_desa_com_canvia_el_projecte(self):
        f = _projectes_gui___finestra()
        p = _projectes_gui___obre_wav(f, _projectes_gui___wav())
        desti = os.path.join(self.td, "NOU_NOM.acproj")
        with patch.object(QFileDialog, "getSaveFileName",
                          return_value=(desti, "")):
            f._desa_projecte_com()
        self.assertEqual(f.projecte.carpeta, os.path.join(self.td, "NOU_NOM"))
        self.assertNotEqual(f.projecte.carpeta, p.carpeta)
        self.assertTrue(os.path.isfile(f.projecte.ruta_audio()),
                        "la còpia també ha de ser autocontinguda")

        # El projecte nou s'ha d'ACTIVAR del tot: no n'hi prou de canviar
        # `f.projecte` (regla #5).
        self.assertEqual(f.wav_edit.text(), f.projecte.ruta_audio())
        self.assertEqual(os.path.abspath(f.visor_ref.wav_path),
                         os.path.abspath(f.projecte.ruta_audio()))
        self.assertEqual(os.path.abspath(f.visor_ref.sortida),
                         f.projecte.carpeta)

    def test_obre_projecte_invalid_avisa_i_restura_l_anterior(self):
        f = _projectes_gui___finestra()
        wav = _projectes_gui___wav()
        p = _projectes_gui___obre_wav(f, wav)
        with open(os.path.join(p.carpeta, "mapa_tempo.csv"), "w",
                  encoding="utf-8") as fh:
            fh.write("inici,fi,bpm,tipus,compassos,agrupacio,n,beat_unit\n"
                     "0.000000,2.000000,120.000000,normal,4/4,,1,unitat_bogus\n")
        with patch.object(f, "avisa") as avis:
            f._obre_ruta_projecte(p.ruta_acproj)
        self.assertTrue(avis.called, "un CSV invalid s'ha d'avisar")
        self.assertEqual(f.projecte.carpeta, p.carpeta)

    def test_desa_com_al_mateix_lloc_es_desa_normal(self):
        f = _projectes_gui___finestra()
        p = _projectes_gui___obre_wav(f, _projectes_gui___wav())
        f.bpm.setText("111.0")
        f._marca_dirty()
        with patch.object(QFileDialog, "getSaveFileName",
                          return_value=(os.path.join(
                              os.path.dirname(p.carpeta),
                              p.nom + projecte.EXT), "")):
            f._desa_projecte_com()
        self.assertEqual(f.projecte.carpeta, p.carpeta)
        self.assertEqual(projecte.Projecte.obre(p.ruta_acproj)
                         .dades["tempo"]["bpm"], 111.0)
        self.assertFalse(f.dirty)

    def test_reverteix(self):
        f = _projectes_gui___finestra()
        _projectes_gui___obre_wav(f, _projectes_gui___wav())
        # 2 s = 1 compàs 4/4 a 120 BPM (N enter).
        f.bpm.setText("120.0")
        f._aplica_parametres_temps()
        f._desa_projecte()
        f.bpm.setText("150.0")
        f._marca_dirty()
        with patch.object(f, "_confirma_descartar", return_value=True):
            f._reverteix()
        self.assertEqual(f.bpm.text(), "120.000")
        self.assertFalse(f.dirty)


class TestDirtyITitol(_Base):
    def test_titol_amb_estrella(self):
        f = _projectes_gui___finestra()
        _projectes_gui___obre_wav(f, _projectes_gui___wav())
        self.assertNotIn("*", f.windowTitle())
        f._marca_dirty()
        self.assertTrue(f.windowTitle().endswith("*"))

    def test_pot_descartar(self):
        f = _projectes_gui___finestra()
        f.dirty = False
        self.assertTrue(f._pot_descartar())
        f.dirty = True
        with patch.object(f, "_confirma_descartar", return_value=False):
            self.assertFalse(f._pot_descartar())

    def test_close_amb_canvis_ignora(self):
        f = _projectes_gui___finestra()
        f.dirty = True

        class _Ev:
            def __init__(self):
                self._ignorat = False
            def ignore(self):
                self._ignorat = True
            def accept(self):
                pass
        ev = _Ev()
        with patch.object(f, "_pot_descartar", return_value=False):
            f.closeEvent(ev)
        self.assertTrue(ev._ignorat, "amb canvis sense desar no s'ha de tancar")


class TestRecents(_Base):
    def test_recents_guarda_i_llista(self):
        f = _projectes_gui___finestra()
        p = _projectes_gui___obre_wav(f, _projectes_gui___wav())
        self.assertIn(os.path.abspath(p.ruta_acproj), f.recents)
        self.assertTrue(os.path.isfile(f._recents_path()),
                        "els recents s'han de persistir")


class TestObrirProjecteHabilitaExport(_Base):
    def test_obrir_projecte_amb_model_activa_les_exportacions(self):
        """Obrir un projecte amb model ha de deixar disponibles les exportacions.

        Bug: «Exporta WAV's»/«Exporta partitura» només s'activaven al final
        d'una ANÀLISI → obrir un projecte els deixava apagats i no es podia
        exportar sense tornar a analitzar (cosa que descarta les edicions).
        """
        wav = _projectes_gui___wav()
        p = projecte.Projecte.crea(os.path.join(os.path.dirname(wav), "P"),
                                   wav, bpm=120.0)
        with open(p.ruta_csv_acords(), "w", encoding="utf-8") as fh:
            fh.write("0.0,2.0,C\n2.0,4.0,G\n")
        f = _projectes_gui___finestra()
        f.avisa = lambda *a, **k: None
        self.assertFalse(f.a_exporta.isEnabled(), "abans d'obrir, apagat")
        self.assertFalse(f.a_exporta_audio.isEnabled(),
                         "sense àudio, exporta àudio apagat")
        f._activa_projecte(projecte.Projecte.obre(p.ruta_acproj))
        self.assertTrue(f.a_exporta.isEnabled(),
                        "amb projecte obert l'export ha d'estar activa")
        self.assertTrue(f.a_exporta_part.isEnabled())
        self.assertTrue(f.a_exporta_audio.isEnabled(),
                        "amb àudio, exporta àudio ha d'estar actiu")

    def test_obrir_projecte_no_deixa_copia_dins_audio(self):
        """El visor desa a la carpeta del PROJECTE, mai dins `<projecte>/audio/`.

        Bug: el constructor del visor no sabia la carpeta de sortida i, quan la
        normalització (regla d'or #4) canviava el model, desava una còpia a la
        carpeta derivada del WAV (`audio/AUTOCHORDS_…/`).
        """
        wav = _projectes_gui___wav()
        p = projecte.Projecte.crea(os.path.join(os.path.dirname(wav), "P"),
                                   wav, bpm=120.0)
        with open(p.ruta_csv_acords(), "w", encoding="utf-8") as fh:
            fh.write("1.0,5.0,C\n")          # 1r acord NO a 0 → força normalització
        f = _projectes_gui___finestra()
        f.avisa = lambda *a, **k: None
        f._activa_projecte(projecte.Projecte.obre(p.ruta_acproj))
        audio = os.path.join(p.carpeta, "audio")
        self.assertEqual(sorted(os.listdir(audio)),
                         [os.path.basename(p.ruta_audio())],
                         "audio/ només ha de contenir l'àudio")
        with open(p.ruta_csv_acords(), encoding="utf-8") as fh:
            self.assertIn("N", fh.read(), "el CSV del projecte s'ha normalitzat")


def _projectes_gui_tearDownModule():
    try:
        import _qt_neteja
    except ImportError:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_tancament.py
# ══════════════════════════════════════════════════════════════════════════
"""Tancament intel·ligent: detectar canvis (ajustos del projecte I edicions de la
cançó), avisar NOMÉS si n'hi ha, oferir Desa/Descarta/Cancel·la, i MAI tancar si
el desat falla.
"""


_tancament___VIVES = []


def _tancament___wav(dur=4.0):
    d = tempfile.mkdtemp()
    ruta = os.path.join(d, "tema.wav")
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * int(44100 * dur))
    return ruta


def _finestra_amb_projecte():
    f = app_main.Finestra()
    _tancament___VIVES.append(f)
    # Silencia els avisos (alguns són modals i encallarien el test).
    f.avisa = lambda *a, **k: None
    f.avisa_info = lambda *a, **k: None
    f.avisa_crit = lambda *a, **k: None
    wav = _tancament___wav()
    acproj = os.path.join(os.path.dirname(wav), "P.acproj")
    with patch.object(QFileDialog, "getOpenFileName", return_value=(wav, "")), \
            patch.object(QFileDialog, "getSaveFileName", return_value=(acproj, "")):
        f.tria_wav()
    return f


def _tanca(f):
    """Tanca l'app netejant el «dirty» (evita el prompt real als tests)."""
    f.dirty = False
    f.close()


def _clic_prompt(f, etiqueta):
    """Simula clicar el botó `etiqueta` del prompt de tancament."""
    capt = {}
    o_add, o_exec, o_cb = (QMessageBox.addButton, QMessageBox.exec_,
                           QMessageBox.clickedButton)

    def fake_add(self, *a):
        b = o_add(self, *a)
        try:
            capt[b.text()] = b
        except Exception:  # noqa: BLE001
            pass
        return b
    QMessageBox.addButton = fake_add
    QMessageBox.exec_ = lambda self: 0
    QMessageBox.clickedButton = lambda self: capt.get(etiqueta)
    try:
        # Als tests la plataforma és `offscreen` i l'app HI SALTA els diàlegs a
        # posta (un modal fa «access violation» a Windows; vegeu `_interactiu`).
        # Aquí simulem un entorn interactiu per provar la lògica del prompt.
        with patch.object(f, "_interactiu", return_value=True):
            return f._confirma_descartar()
    finally:
        QMessageBox.addButton, QMessageBox.exec_, QMessageBox.clickedButton = (
            o_add, o_exec, o_cb)


class _tancament___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = app_main.QApplication.instance() or app_main.QApplication([])

    def setUp(self):
        self.td = tempfile.mkdtemp()
        self._p = patch.object(config, "DADES_DIR", self.td)
        self._p.start()

    def tearDown(self):
        self._p.stop()
        try:
            import _qt_neteja
        except ImportError:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import _qt_neteja
        ws, _tancament___VIVES[:] = _tancament___VIVES[:], []
        for w in ws:
            w.dirty = False
        _qt_neteja.tanca_i_destrueix(*ws)


class TestTancamentIntel·ligent(_tancament___Base):
    def test_acabat_d_obrir_esta_net(self):
        f = _finestra_amb_projecte()
        self.assertFalse(f._te_canvis(), "acabat d'obrir no hi ha canvis")
        _tanca(f)

    def test_editar_la_canco_marca_canvis(self):
        f = _finestra_amb_projecte()
        f.visor_ref._afegeix_acord(1.0, "G")
        f.visor_ref._desa_i_regenera()          # edició → senyal `canvis`
        self.assertTrue(f._te_canvis(),
                        "una edició de la cançó ha de marcar el projecte")
        self.assertTrue(f.windowTitle().endswith("*"))
        _tanca(f)

    def test_desa_retorna_ok_i_net(self):
        f = _finestra_amb_projecte()
        f.visor_ref._afegeix_acord(1.0, "G")
        f.visor_ref._desa_i_regenera()
        self.assertTrue(f._desa_projecte())
        self.assertFalse(f._te_canvis())
        _tanca(f)

    def test_desa_fallit_retorna_fals(self):
        f = _finestra_amb_projecte()
        f._marca_dirty()
        with patch.object(type(f.projecte), "desa",
                          side_effect=OSError("disc ple")):
            self.assertFalse(f._desa_projecte())
        _tanca(f)

    def test_prompt_desa_fallit_no_continua(self):
        f = _finestra_amb_projecte()
        f._marca_dirty()
        with patch.object(f, "_desa_projecte", return_value=False):
            self.assertFalse(_clic_prompt(f, "Desa"),
                             "si el desat falla, NO s'ha de continuar")
        _tanca(f)

    def test_prompt_descarta_i_cancela(self):
        f = _finestra_amb_projecte()
        f._marca_dirty()
        self.assertTrue(_clic_prompt(f, "Descarta"))
        f._marca_dirty()
        self.assertFalse(_clic_prompt(f, "Cancel·la"))
        _tanca(f)

    def test_close_net_tanca_sense_prompt(self):
        f = _finestra_amb_projecte()
        with patch.object(f, "_confirma_descartar") as p:
            _tanca(f)
        p.assert_not_called()                   # net → cap prompt
        self.assertFalse(f.isVisible())

    def test_offscreen_no_obre_cap_dialeg_modal(self):
        """A la plataforma `offscreen` (tests i CI) les confirmacions NO han
        d'obrir cap `QMessageBox` modal: a Windows fa «access violation» (el
        crash que va tombar el CI). Han de respondre amb el valor segur."""
        f = _finestra_amb_projecte()
        f._marca_dirty()
        with patch.object(QMessageBox, "exec_") as m:
            self.assertTrue(f._pot_descartar())     # continua sense preguntar
            m.assert_not_called()
        _tanca(f)


def _tancament_tearDownModule():
    try:
        import _qt_neteja
    except ImportError:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_tancar_sonant.py
# ══════════════════════════════════════════════════════════════════════════
"""Tancar l'app MENTRE sona → neteja ordenada (`closeEvent`), sense petar.

Cas real (Claude, checklist pre-publicació punt 2): l'usuari tanca la finestra
mentre el visor està reproduint. Sense `closeEvent`, Qt destrueixia la Finestra
amb el **fil d'alimentació viu** escrivint PCM al reproductor → destrucció en
ordre arbitrari = risc d'`access violation` (el crash intermitent que va costar
de trobar als tests).

Aquí es reprodueix el **pitjor cas** de manera determinista: s'injecta un motor
d'àudio FALS (mateixa interfície que `audio_out.crea_motor`: `stdin`/`poll`/
`returncode`/`pid`/`atura`) el `write` del qual **es bloqueja** fins que algú
l'atura — és a dir, el fil queda viu «sonant» fins que el `closeEvent` hi actua.
Així el test no depèn de maquinari d'àudio ni d'orelles.

Cobreix el `closeEvent` (que fins ara no tenia cap test): espera l'export, atura
el rellotge i el reproductor del visor, tanca el pont MCP i la caixa d'avís no
modal. El **motor natiu real** (PortAudio a mac/win, canvi d'auriculars en calent)
segueix sent prova manual.
"""


_tancar_sonant___VIVES = []     # finestres creades pel test: es tanquen al tearDown


def _tancar_sonant___finestra(segons=20):
    td = tempfile.mkdtemp()
    wav = os.path.join(td, "t.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100 * segons)
    f = app_main.Finestra()
    f.wav_edit.setText(wav)
    f._carrega_visor(wav)
    _tancar_sonant___VIVES.append(f)
    return f


def _fil_alimenta(v):
    """El fil d'alimentació de `v` encara viu (o `None`)."""
    for t in threading.enumerate():
        obj = getattr(t, "_target", None)
        if obj is None:
            continue
        if getattr(obj, "__self__", None) is v and \
                getattr(getattr(obj, "__func__", None), "__name__", "") == "_alimenta":
            return t
    return None


class _FakeMotor:
    """Motor d'àudio fals, amb la interfície d'`audio_out.crea_motor`."""

    def __init__(self):
        self.pid = 4242
        self.aturat = False
        self.escrit = 0
        self._allibera = threading.Event()
        self.stdin = self          # `proc.stdin.write(tros)` → write()

    def write(self, b):
        self.escrit += len(b)
        # Com un pipe PLE: el fil queda encallat aquí fins que `atura()` el
        # desbloqueja → és el que fa que «estigui sonant» de debò en tancar.
        self._allibera.wait(5.0)
        return len(b)

    def close(self):
        pass

    def flush(self):
        pass

    def poll(self):
        return 0 if self.aturat else None

    @property
    def returncode(self):
        return 0 if self.aturat else None

    def atura(self):
        self.aturat = True
        self._allibera.set()       # desbloqueja el fil d'alimentació


class _FakePont:
    def __init__(self):
        self.tancat = False

    def tanca(self):
        self.tancat = True


class _FakeFeina:
    def __init__(self):
        self.esperat = None

    def isRunning(self):
        return True

    def wait(self, ms):
        self.esperat = ms
        return True


class _tancar_sonant___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QW.QApplication.instance() or QW.QApplication([])

    def setUp(self):
        # Cap test no ha d'ensenyar un QMessageBox de veritat.
        p = patch.object(QW.QMessageBox, "show", lambda self: None)
        p.start()
        self.addCleanup(p.stop)

    def tearDown(self):
        try:
            import _qt_neteja
        except ImportError:      # 'python -m unittest tests.test_x' (tests/ no al path)
            import os as _os
            import sys as _sys
            _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
            import _qt_neteja
        ws = _tancar_sonant___VIVES[:]
        _tancar_sonant___VIVES.clear()
        _qt_neteja.tanca_i_destrueix(*ws)


class TestTancarSonant(_tancar_sonant___Base):

    def test_tancar_sense_sonar_tambe_es_net(self):
        """Camí normal: tancar amb el visor aturat no ha de petar ni fer res."""
        f = _tancar_sonant___finestra()
        v = f.visor_ref
        f.close()
        self.assertIsNone(v.proc)
        self.assertFalse(v.rellotge.isActive())


def _tancar_sonant_tearDownModule():
    # Neteja ORDENADA dels objectes Qt del mòdul (evita destrucció pel GC en un
    # test posterior -> access violation intermitent). Vegeu tests/_qt_neteja.py.
    try:
        import _qt_neteja
    except ImportError:      # 'python -m unittest tests.test_x' (tests/ no al path)
        import os
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_canvi_wav.py
# ══════════════════════════════════════════════════════════════════════════
"""Canviar de WAV ha de reiniciar el tempo (troballa OC-6/415).

El BPM és del TEMA: si obres un WAV nou i el camp es queda amb el valor del
tema anterior, el nou surt analitzat amb el tempo vell (i la graella de
compassos, malament). `tria_wav()` ara el torna al valor per defecte (120.0) i
ho registra; l'usuari el pot detectar o posar a mà.
"""


_canvi_wav___VIVES = []


def _canvi_wav___wav(segons=1):
    d = tempfile.mkdtemp()          # dir únic per a cada WAV (evita xocs)
    ruta = os.path.join(d, "tema.wav")
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100 * segons)
    return ruta


def _canvi_wav___finestra():
    f = app_main.Finestra()
    _canvi_wav___VIVES.append(f)
    return f


class _canvi_wav___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QW.QApplication.instance() or QW.QApplication([])

    def setUp(self):
        # Aïlla els «recents» (no escriure al DADES_DIR real del repo).
        self.td = tempfile.mkdtemp()
        self._p = patch.object(app_main.config, "DADES_DIR", self.td)
        self._p.start()

    def tearDown(self):
        self._p.stop()
        try:
            import _qt_neteja
        except ImportError:      # 'python -m unittest tests.test_x' (tests/ no al path)
            import os as _os
            _sys = sys
            _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
            import _qt_neteja
        ws, _canvi_wav___VIVES[:] = _canvi_wav___VIVES[:], []
        _qt_neteja.tanca_i_destrueix(*ws)


class TestCanviWavReiniciaTempo(_canvi_wav___Base):
    def _obre(self, f, ruta):
        # «Obre WAV» ara crea un projecte: cal patxegar TAMBÉ el diàleg de
        # destinació (per defecte, una carpeta al costat del WAV).
        desti = os.path.join(os.path.dirname(ruta), "AUTOCHORDS_prova.acproj")
        with patch.object(QFileDialog, "getOpenFileName",
                          return_value=(ruta, "")), \
                patch.object(QFileDialog, "getSaveFileName",
                             return_value=(desti, "")):
            f.tria_wav()

    def test_bpm_reiniciat_en_carregar_un_wav_nou(self):
        f = _canvi_wav___finestra()
        f.bpm.setText("140.0")
        # 2 s = 1 compàs 4/4 a 120 BPM (N enter); 1 s normalitzaria a 240.
        self._obre(f, _canvi_wav___wav(2))
        self.assertEqual(f.bpm.text(), "120.000",
                         "el WAV nou no ha d'heretar el BPM de l'anterior")
        self.assertIsNotNone(f.visor_ref, "s'hauria d'haver carregat el visor")

    def test_bpm_per_defecte_no_canvia(self):
        f = _canvi_wav___finestra()
        self.assertEqual(f.bpm.text(), "120.000")
        self._obre(f, _canvi_wav___wav(2))
        self.assertEqual(f.bpm.text(), "120.000")



def _canvi_wav_tearDownModule():
    try:
        import _qt_neteja
    except ImportError:      # 'python -m unittest tests.test_x' (tests/ no al path)
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_avis_audio.py
# ══════════════════════════════════════════════════════════════════════════
"""Tests: AVÍS VISIBLE quan el motor d'àudio mor.

Cobreix que un error del reproductor NO quedi només al log, sinó que l'usuari
en rebi un avís (senyal `infoMissatge` → caixa d'informació).
"""


def _wav_silenci(segons=1):
    fd, ruta = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100 * segons)
    return ruta


class _FakeProcError:
    returncode = 1

    def poll(self):
        return 1

    def atura(self):
        pass


class TestAvisAudio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = visor.QApplication.instance() or visor.QApplication([])

    def _visor(self):
        return visor.Visor(_wav_silenci(), None, None, 120.0, 4, True)

    def test_tiquet_avisa_si_el_motor_mor(self):
        v = self._visor()
        v.proc = _FakeProcError()
        v.sona = True
        v.t0_pos = 0.0
        v.t0_mono = 0.0
        missatges = []
        v.infoMissatge.connect(missatges.append)
        v._tiquet()
        self.assertTrue(any("motor d'àudio" in m for m in missatges),
                        f"no s'ha emès l'avís visible: {missatges}")
        self.assertFalse(v.sona, "l'error hauria d'haver aturat la reproducció")

    def test_avis_nomes_un_cop_per_reproduccio(self):
        v = self._visor()
        v.proc = _FakeProcError()
        v.sona = True
        v.t0_pos = 0.0
        v.t0_mono = 0.0
        n = []
        v.infoMissatge.connect(n.append)
        v._tiquet()                     # avisa i atura
        v.proc = _FakeProcError()       # "torna a sonar" sense passar per play
        v.sona = True
        v.t0_mono = 0.0
        v._tiquet()                     # NO ha de tornar a avisar
        self.assertEqual(len(n), 1)


class TestCentratLlistes(unittest.TestCase):
    """La selecció demana centrar la fila, amb context a dalt i a baix."""

    def test_play_centra_la_fila_que_sona(self):
        class _Llista:
            def __init__(self, row):
                self.row = row
                self.centrada = None

            def currentRow(self):
                return self.row

            def setCurrentRow(self, row):
                self.row = row

        ac = _Llista(0)
        ab = _Llista(0)
        centrats = []
        v = types.SimpleNamespace(
            acords=[(0.0, 1.0, ("C", "0")), (1.0, 2.0, ("G", "1")),
                    (2.0, 3.0, ("Am", "2"))],
            seccions=[(0.0, 1.0, "A", "A"), (1.0, 2.0, "B", "B")],
            llista_ac=ac, llista_ab=ab,
            _centra_fila_llista=lambda lista, row: centrats.append((lista, row)))
        Visor._ressalta(v, 2.5)
        self.assertEqual(ac.row, 2)
        self.assertIn((ac, 2), centrats)
        self.assertEqual(ab.row, 1)
        self.assertIn((ab, 1), centrats)

    def test_centra_la_fila_amb_position_at_center(self):
        class _LlistaFalsa:
            def __init__(self):
                self.item_demanat = None
                self.posicio = None

            def item(self, fila):
                self.item_demanat = fila
                return object()

            def scrollToItem(self, item, posicio):
                self.posicio = posicio

        llista = _LlistaFalsa()
        Visor._centra_fila_llista(llista, 20)
        self.assertEqual(llista.item_demanat, 20)
        self.assertEqual(llista.posicio, QW.QAbstractItemView.PositionAtCenter)


class TestAjustaGraellaBeats(unittest.TestCase):
    """La graella de snap ha de ser coherent amb les beats QM o el compàs."""

    @classmethod
    def setUpClass(cls):
        cls._app = visor.QApplication.instance() or visor.QApplication([])

    def test_snap_qm_o_bpm_decidix_la_graella(self):
        v = visor.Visor(_wav_silenci(2), None, None, 120.0, 4, True)
        try:
            v.set_snap_beats([1.0, 1.5])
            v.set_snap(on=True, divisio="qm_beats")
            self.assertEqual(v._beats_per_validacio(), [1.0, 1.5])
            v.set_snap(on=True, divisio="compas")
            self.assertIsNone(v._beats_per_validacio())
            v.set_snap(on=False, divisio="qm_beats")
            self.assertIsNone(v._beats_per_validacio())
        finally:
            v.close()




def _avis_audio_tearDownModule():
    # Neteja ORDENADA dels objectes Qt del mòdul (evita destrucció pel GC en un
    # test posterior -> access violation intermitent). Vegeu tests/_qt_neteja.py.
    try:
        import _qt_neteja
    except ImportError:      # 'python -m unittest tests.test_x' (tests/ no al path)
        import os, sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_avis_reanalisi.py
# ══════════════════════════════════════════════════════════════════════════
"""Tests de l'avís de re-anàlisi.

En tornar a prémer «Analitza» amb resultats ja presents, l'app ha d'avisar que
sobreviurà el resultat actual (i les edicions manuals) i que no es pot desfer.
Aquí comprovem la DECISIÓ de quan cal avisar (`_hi_ha_resultats` /
`_confirma_reanalisi`); el diàleg en si és de la GUI.
"""


def _win(visor):
    return types.SimpleNamespace(visor_ref=visor)


def _visor(acords=(), seccions=()):
    return types.SimpleNamespace(acords=list(acords), seccions=list(seccions))


class TestHiHaResultats(unittest.TestCase):
    def test_sense_visor(self):
        self.assertFalse(Finestra._hi_ha_resultats(_win(None)))

    def test_visor_buit(self):
        # primera anàlisi d'un WAV nou: no hi ha res a perdre
        self.assertFalse(Finestra._hi_ha_resultats(_win(_visor())))

    def test_amb_acords(self):
        self.assertTrue(Finestra._hi_ha_resultats(
            _win(_visor(acords=[(0.0, "N", "0.000000000")]))))

    def test_amb_seccions(self):
        self.assertTrue(Finestra._hi_ha_resultats(
            _win(_visor(seccions=[(0.0, 4.0, "A", "A")]))))

    def test_visor_sense_atributs(self):
        # no ha de petar si el visor no té els atributs
        self.assertFalse(Finestra._hi_ha_resultats(
            _win(types.SimpleNamespace())))


class TestConfirmaReanalisi(unittest.TestCase):
    def setUp(self):
        if not os.environ.get("DISPLAY") and not os.environ.get("QT_QPA_PLATFORM"):
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt5.QtWidgets import QApplication
        self._qapp = QApplication.instance() or QApplication([])

    def test_sense_resultats_continua_sense_dialeg(self):
        # sense resultats, ha de retornar True SENSE mostrar cap avís
        w = Finestra()
        w.visor_ref = None
        self.assertTrue(w._confirma_reanalisi())


def _avis_reanalisi_tearDownModule():
    # Neteja ORDENADA dels objectes Qt del mòdul (evita destrucció pel GC en un
    # test posterior -> access violation intermitent). Vegeu tests/_qt_neteja.py.
    try:
        import _qt_neteja
    except ImportError:      # 'python -m unittest tests.test_x' (tests/ no al path)
        import os, sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_autocomprovacio_ffmpeg.py
# ══════════════════════════════════════════════════════════════════════════
"""A9: l'autocomprovació d'arrencada ha d'incloure ffmpeg.

L'app s'autocomprova `ACORDS_PY` i els `VAMP_DIRS`, però **no** comprovava
`ffmpeg`: és imprescindible per obrir qualsevol format que no sigui WAV PCM
16 bits (mp3/flac/m4a/ogg…). Sense ell, l'obertura fallava tard i amb un error
críptic. Ara s'avisa a l'arrencada i, si no hi és, el diàleg d'obertura només
ofereix WAV (oferir la resta seria enganyós).
"""


class TestAutocomprovacioFfmpeg(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QW.QApplication.instance() or QW.QApplication([])

    def test_avisa_si_falta_ffmpeg(self):
        with patch.object(app_main.ffmpeg, "disponible", return_value=False):
            w = app_main.Finestra()
        self.assertIn("ffmpeg", w.log.toPlainText(),
                      "hauria d'avisar que falta ffmpeg")
        w.close()

    def test_no_avisa_si_hi_es(self):
        with patch.object(app_main.ffmpeg, "disponible", return_value=True):
            w = app_main.Finestra()
        self.assertNotIn("no trobo ffmpeg", w.log.toPlainText())
        w.close()

    def test_l_app_arrenca_igual_sense_ffmpeg(self):
        """No ha de petar: només s'avisa (l'app funciona amb WAV)."""
        with patch.object(app_main.ffmpeg, "disponible", return_value=False):
            w = app_main.Finestra()
        self.assertIsNotNone(w.menuBar())
        w.close()

    def test_filtre_amb_ffmpeg_ofereix_tots_els_formats(self):
        with patch.object(app_main.ffmpeg, "disponible", return_value=True):
            w = app_main.Finestra()
            f = w._filtre_audio()
        self.assertIn("mp3", f)
        w.close()

    def test_filtre_sense_ffmpeg_nomes_wav(self):
        with patch.object(app_main.ffmpeg, "disponible", return_value=False):
            w = app_main.Finestra()
            f = w._filtre_audio()
        self.assertIn("WAV", f)
        self.assertNotIn("mp3", f, "sense ffmpeg no pot oferir mp3")
        w.close()


def _autocomprovacio_ffmpeg_tearDownModule():
    # Neteja ORDENADA dels objectes Qt del mòdul (evita destrucció pel GC en un
    # test posterior -> access violation intermitent). Vegeu tests/_qt_neteja.py.
    try:
        import _qt_neteja
    except ImportError:      # 'python -m unittest tests.test_x' (tests/ no al path)
        import os, sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_cursor_loop.py
# ══════════════════════════════════════════════════════════════════════════
"""El cursor vermell ha d'anar ON sona el so quan hi ha un loop A/B.

Bug (operador, 14-10): amb el loop A/B actiu, `play` amb el cursor FORA del
bucle fa sonar el so des de `loop_a` (el feeder hi salta tot sol: `_alimenta`
fa `if pos < a or pos >= b: pos = a`), però el **cursor vermell es quedava on
era** → la visualització anava desalineada del so fins que la posició visual
atrapava `loop_b` (i encara llavors queia a mig bucle). També passava fent un
**seek** fora del bucle mentre sona (`ves_a` → `_engega_des_de`).

Fix: `visor._engega_des_de()` aplica el MATEIX salt que el feeder (si hi ha
loop i el punt demanat és fora de `[loop_a, loop_b)`, arrenca a `loop_a`) i
sincronitza el cursor (posició + timeline + lliscador + etiquetes) a l'instant.

Els tests no depenen de maquinari d'àudio: s'injecta un motor FALS (mateixa
interfície que `audio_out.crea_motor`) el `write()` del qual es bloqueja, així
el fil d'alimentació no acaba sol durant el test.
"""


_VISORS = []


def _cursor_loop___wav(segons=20):
    fd, ruta = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100 * segons)
    return ruta


def _cursor_loop___visor():
    v = app_visor.Visor(_cursor_loop___wav(), None, None, 120.0, 4, True)
    v.player, v.player_args = "paplay", []   # crea_motor queda substituït
    _VISORS.append(v)
    return v


class _cursor_loop___FakeMotor:
    """Motor d'àudio fals, amb la interfície d'`audio_out.crea_motor`."""

    def __init__(self):
        self.pid = 4242
        self.aturat = False
        self._allibera = threading.Event()
        self.stdin = self

    def write(self, b):
        self._allibera.wait(5.0)     # com un pipe ple: el fil queda encallat
        return len(b)

    def close(self):
        pass

    def flush(self):
        pass

    def poll(self):
        return 0 if self.aturat else None

    @property
    def returncode(self):
        return 0 if self.aturat else None

    def atura(self):
        self.aturat = True
        self._allibera.set()


class _cursor_loop___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QW.QApplication.instance() or QW.QApplication([])

    def setUp(self):
        p = patch.object(QW.QMessageBox, "information", lambda *a, **k: None)
        p.start()
        self.addCleanup(p.stop)

    def _arrenca(self, v):
        """Fa `play` (mateix motor fals que `_engega_des_de` farà servir)."""
        motor = _cursor_loop___FakeMotor()
        self._motor = motor
        with patch.object(audio_out, "crea_motor", lambda *a, **k: motor), \
                patch.object(app_visor, "OPENCODE_DIR", tempfile.mkdtemp()):
            v.play_stop()
        return motor

    def tearDown(self):
        for v in _VISORS:
            try:
                v.rellotge.stop()
                v._atura_proc()
            except (RuntimeError, AttributeError):
                pass
        try:
            import _qt_neteja
        except ImportError:      # 'python -m unittest tests.test_x' (tests/ no al path)
            import os as _os
            _sys = sys
            _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
            import _qt_neteja
        ws, _VISORS[:] = _VISORS[:], []
        _qt_neteja.tanca_i_destrueix(*ws)


class TestCursorAmbLoop(_cursor_loop___Base):
    def test_play_fora_del_loop_arrenca_a_loop_a(self):
        """EL BUG: cursor a 5 s, loop [2, 3] → el só va a 2 s; el cursor també."""
        v = _cursor_loop___visor()
        v.loop_a, v.loop_b = 2.0, 3.0
        v.set_loop(True)
        v.ves_a(5.0)                       # cursor FORA del bucle
        self._arrenca(v)
        self.assertAlmostEqual(v.t0_pos, 2.0, places=6,
                               msg="el cursor ha d'anar on sona el só (loop_a)")
        self.assertAlmostEqual(v.pos, 2.0, places=6)
        self.assertAlmostEqual(float(v.timeline.get_position()), 2.0, places=6)

    def test_play_dins_del_loop_respecta_el_cursor(self):
        """Dins el bucle el só arrenca on és el cursor: no s'ha de moure."""
        v = _cursor_loop___visor()
        v.loop_a, v.loop_b = 2.0, 3.0
        v.set_loop(True)
        v.ves_a(2.50)
        self._arrenca(v)
        self.assertAlmostEqual(v.t0_pos, 2.50, places=6)
        self.assertAlmostEqual(float(v.timeline.get_position()), 2.50, places=6)

    def test_play_sense_loop_respecta_el_cursor(self):
        v = _cursor_loop___visor()
        v.ves_a(5.0)
        self._arrenca(v)
        self.assertAlmostEqual(v.t0_pos, 5.0, places=6)

    def test_loop_invalid_no_hi_ha_salt(self):
        """Un bucle degenerat (B <= A) no compta com a loop actiu."""
        v = _cursor_loop___visor()
        v.loop_a, v.loop_b = 3.0, 3.0
        v.set_loop(True)
        self.assertFalse(v.loop_on, "un bucle B<=A no pot quedar actiu")
        v.ves_a(5.0)
        self._arrenca(v)
        self.assertAlmostEqual(v.t0_pos, 5.0, places=6)

    def test_seek_fora_del_loop_mentre_sona(self):
        """Sonant amb loop, un seek fora del bucle també ha d'alinear-se."""
        v = _cursor_loop___visor()
        self._arrenca(v)                   # sona des del principi, sense loop
        v.loop_a, v.loop_b = 2.0, 3.0
        v.set_loop(True)                   # s'activa el bucle mentres sona
        v.ves_a(5.0)                       # seek FORA del bucle
        self.assertAlmostEqual(v.t0_pos, 2.0, places=6,
                               msg="el seek fora del bucle ha de saltar a loop_a")
        self.assertAlmostEqual(float(v.timeline.get_position()), 2.0, places=6)


class TestLoopActivatSonant(_cursor_loop___Base):
    def test_activar_loop_sonant_alinea_cursor_i_so(self):
        """BUG (operador): donar `play` SENSE loop i ACTIVAR el loop mentre sona.

        El feeder llegeix `loop_on` en VIU i, si la posició de generació queda
        fora del bucle, hi salta (`pos = a`) → el só va a `loop_a`. Però
        `set_loop()` no tocava el cursor → el cursor seguia on era.
        """
        v = _cursor_loop___visor()
        self._arrenca(v)                      # play sense loop (des del principi)
        self.assertTrue(v.sona)
        v.loop_a, v.loop_b = 2.0, 3.0
        v.set_loop(True)                      # ← el cas de l'operador
        self.assertAlmostEqual(v.t0_pos, 2.0, places=6,
                               msg="el cursor ha d'anar on el só (loop_a)")
        self.assertAlmostEqual(v.pos, 2.0, places=6)
        self.assertAlmostEqual(float(v.timeline.get_position()), 2.0, places=6)

    def test_activar_loop_amb_cursor_dins_no_mou(self):
        """Si el cursor ja és dins el bucle, el só arrenca allà: no es mou res."""
        v = _cursor_loop___visor()
        # Estat «sonant» fixat a mà: així el test NO depèn del camí
        # seek-mentre-sona (que en un entorn ràpid pot no reengegar el motor).
        v.sona = True
        v.pos = v.t0_pos = 2.5
        v.loop_a, v.loop_b = 2.0, 3.0
        v.set_loop(True)
        self.assertAlmostEqual(v.t0_pos, 2.5, places=6,
                               msg="amb el cursor dins el bucle, no s'ha de moure")

    def test_activar_loop_parat_no_mou_el_cursor(self):
        """Amb el transport aturat, activar el loop no ha de moure el cursor."""
        v = _cursor_loop___visor()
        v.ves_a(5.0)
        v.loop_a, v.loop_b = 2.0, 3.0
        v.set_loop(True)
        self.assertAlmostEqual(v.pos, 5.0, places=6)


def _cursor_loop_tearDownModule():
    try:
        import _qt_neteja
    except ImportError:      # 'python -m unittest tests.test_x' (tests/ no al path)
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_dialegs.py
# ══════════════════════════════════════════════════════════════════════════
"""Lògica dels DIÀLEGS (`app/dialegs.py`) — sense obrir-los.

Els tests de la resta del projecte **sempre bypassen** els diàlegs (patch de
`QMessageBox`/`QInputDialog`, o cridant directament la lògica del visor), així
que les 600 línies de `app/dialegs.py` no tenien cap prova: ni el parsing del
compàs, ni `valors()`, ni l'add/delete de trams del mapa (auditoria
18-10-2026).

Ací es construeixen els diàlegs (sense `exec_()`, sense ensenyar-los) i es prova
la seua lògica, que és on viu el que pot fallar.
"""


class _dialegs___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])


class TestDialegAnalitzaBPM(_dialegs___Base):
    def test_motor_per_defecte_es_qm_beats(self):
        d = dialegs.DialegAnalitzaBPM(None, opcions={})
        self.assertEqual(d.cb_motor.currentData(), "qm_beats")
        self.assertEqual(d.valors()["motor"], "qm_beats")

    def test_pols_percebuda_suggerida_i_editable(self):
        d = dialegs.DialegAnalitzaBPM(None, opcions={}, num=6, den=8,
                                      bpm=120.0)
        self.assertEqual(d.cb_unitat.currentData(), "negra_punt")
        self.assertEqual(d.valors()["beat_unit"], "negra_punt")
        self.assertIn("80", d.lb_bpm_percebut.text())
        d.cb_unitat.setCurrentIndex(d.cb_unitat.findData("corxera"))
        self.assertEqual(d.valors()["beat_unit"], "corxera")
        self.assertIn("240", d.lb_bpm_percebut.text())

    def test_pols_percebuda_4_4(self):
        d = dialegs.DialegAnalitzaBPM(None, opcions={}, num=4, den=4)
        self.assertEqual(d.cb_unitat.currentData(), "negra")


class TestDialegTramTempo(_dialegs___Base):
    """Diàleg reduït: informació del clip + recalcul fix."""

    def _dlg(self, compas="4/4", bpm=120.0, **kw):
        d = dialegs.DialegTramTempo(None, inici=4.0, bpm=bpm, num=4, den=4,
                                    **kw)
        d.ed_compas.setText(compas)
        return d

    def test_compas_amb_barra(self):
        self.assertEqual(self._dlg("3/8").valors(), (120.0, 3, 8))

    def test_compas_amb_espais(self):
        self.assertEqual(self._dlg(" 6 / 4 ").valors(), (120.0, 6, 4))

    def test_compas_nomes_numerador(self):
        """«5» vol dir 5/4 (el denominador es conserva a 4)."""
        self.assertEqual(self._dlg("5").valors(), (120.0, 5, 4))

    def test_compas_invalid_es_rebutja(self):
        for compas in ("abc", "3/x", ""):
            with self.subTest(compas=compas), self.assertRaises(ValueError):
                self._dlg(compas).valors()

    def test_zero_parcial_es_rebutja(self):
        with self.assertRaisesRegex(ValueError, "0/0"):
            self._dlg("0/4").valors()

    def test_compas_no_admes_es_rebutja(self):
        with self.assertRaisesRegex(ValueError, "denominador"):
            self._dlg("4/32").valors()

    def test_compas_1_4_es_valid(self):
        self.assertEqual(self._dlg("1/4").valors(), (120.0, 1, 4))

    def test_el_bpm_surt_del_camp(self):
        self.assertEqual(self._dlg(bpm=97.5).valors()[0], 97.5)

    def test_unitat_negra_amb_punt(self):
        d = dialegs.DialegTramTempo(
            None, inici=0.0, bpm=82.5, num=12, den=8, unit="negra_punt")
        self.assertAlmostEqual(d.sp_bpm.value(), 55.0, places=3)
        self.assertEqual(d.valors(), (82.5, 12, 8))

    def test_mode_fix_per_defecte_i_mobil_disponible(self):
        d = dialegs.DialegTramTempo(
            None, inici=0.0, bpm=120.0, num=4, den=4,
            n_actual=8, durada=16.582354)
        self.assertEqual(d.mode(), "fix")
        self.assertTrue(d.rb_mobil.isEnabled())
        d.rb_mobil.setChecked(True)
        self.assertEqual(d.mode(), "mobil")

    def test_mobil_desactivat_a_l_ultim_clip(self):
        d = dialegs.DialegTramTempo(
            None, inici=0.0, bpm=120.0, num=4, den=4,
            n_actual=8, durada=16.582354, es_ultim=True)
        self.assertFalse(d.rb_mobil.isEnabled())
        self.assertEqual(d.mode(), "fix")

    def test_candaus_maxim_dos(self):
        d = dialegs.DialegTramTempo(
            None, inici=0.0, bpm=120.0, num=4, den=4,
            n_actual=8, durada=16.582354)
        self.assertEqual(d.locks(), {"bpm": False, "n": False,
                                     "compas": False})
        d.chk_lock_bpm.setChecked(True)
        d.chk_lock_compas.setChecked(True)
        self.assertEqual(d.locks(), {"bpm": True, "n": False,
                                     "compas": True})
        self.assertFalse(d.chk_lock_n.isEnabled())
        d.chk_lock_bpm.setChecked(False)
        self.assertTrue(d.chk_lock_n.isEnabled())

    def test_bpm_i_n_es_poden_bloquejar_alhora(self):
        d = dialegs.DialegTramTempo(
            None, inici=0.0, bpm=120.0, num=4, den=4,
            n_actual=8, durada=16.582354)
        d.chk_lock_bpm.setChecked(True)
        d.chk_lock_n.setChecked(True)
        self.assertTrue(d.chk_lock_bpm.isChecked())
        self.assertTrue(d.chk_lock_n.isChecked())
        self.assertFalse(d.chk_lock_compas.isEnabled())

    def test_camps_bloquejats_no_es_poden_aplicar(self):
        d = dialegs.DialegTramTempo(
            None, inici=0.0, bpm=120.0, num=4, den=4,
            n_actual=8, durada=16.582354)
        d.chk_lock_n.setChecked(True)
        self.assertFalse(d.sp_n.isEnabled())
        self.assertFalse(d.b_aplica_n.isEnabled())
        self.assertTrue(d.b_aplica_bpm.isEnabled())

    def test_emet_les_operacions_i_el_tipus(self):
        d = dialegs.DialegTramTempo(
            None, inici=0.0, bpm=120.0, num=4, den=4, durada=4.0,
            n_actual=2.0)
        camps, ops, rubato = [], [], []
        d.campRequested.connect(camps.append)
        d.operacioRequested.connect(ops.append)
        d.rubatoRequested.connect(rubato.append)
        d.b_aplica_bpm.click()
        d.b_mes1.click()
        d.b_x2.click()
        d.chk_rubato.click()
        self.assertEqual(camps, ["bpm"])
        self.assertEqual(ops, ["mes1", "x2"])
        self.assertEqual(rubato, [True])
    def test_info_clip_es_nomes_lectura_i_mostra_dades(self):
        info = {
            "idx": 2, "total": 5, "rol": "interior", "tipus": "normal",
            "ini": 12.345, "fi": 20.0, "durada": 7.655,
            "compassos": "4/4", "agrupacio": "3+2", "agrupacio_ef": "3+2",
            "n": 4.0, "n_real": 3.827, "n_enter": 4, "n_valid": False,
            "bpm": 120.0, "bpm_mostra": 120.0, "bpm_unit": "Negra",
            "vei_bpm": 118.0, "vei_compas": "4/4", "desviacio": 1.7,
            "beat_unit": "Negra", "snap": "actiu · Beats QM",
            "n_qm": 12, "negres_qm": 12.0,
            "bpm_ok": True, "durada_ok": True,
            "min_durada": 0.042857,
        }
        d = dialegs.DialegTramTempo(
            None, inici=12.345, bpm=120.0, num=4, den=4, durada=7.655,
            n_actual=3.827, info=info)
        txt = " ".join(lbl.text()
                       for lbl in d.info_clip.findChildren(QLabel))
        for frag in ("Clip 2 de 5", "interior", "12.345", "3.827",
                     "NO VÀLID", "Veí esquerre", "Beats QM", "VALIDACIÓ"):
            self.assertIn(frag, txt)

    def test_info_mostra_cua_fraccionaria_com_a_valida(self):
        info = {
            "idx": 2, "total": 2, "rol": "últim", "tipus": "normal",
            "ini": 10.0, "fi": 20.5, "durada": 10.5,
            "compassos": "4/4", "n": 5.25, "n_real": 5.25,
            "n_enter": 5, "n_valid": True, "n_fracc": True,
            "bpm": 120.0, "bpm_mostra": 120.0, "bpm_unit": "Negra",
            "vei_bpm": 120.0, "vei_compas": "4/4", "beats_frontera": [],
            "bpm_ok": True, "durada_ok": True, "min_durada": 0.042857,
        }
        d = dialegs.DialegTramTempo(
            None, inici=10.0, bpm=120.0, num=4, den=4, durada=10.5,
            n_actual=5.25, info=info, es_ultim=True)
        txt = " ".join(lbl.text()
                       for lbl in d.info_clip.findChildren(QLabel))
        self.assertIn("OK (cua)", txt)

    def test_actualitza_estat_refresca_camps_i_info(self):
        d = dialegs.DialegTramTempo(
            None, inici=0.0, bpm=120.0, num=4, den=4, durada=4.0,
            n_actual=2.0)
        d.actualitza_estat({
            "idx": 1, "total": 2, "rol": "primer", "tipus": "normal",
            "ini": 0.0, "fi": 10.0, "durada": 10.0,
            "compassos": "3/4", "n": 5.0, "n_real": 5.0, "n_enter": 5,
            "n_valid": True, "bpm": 90.0, "bpm_mostra": 90.0,
            "bpm_unit": "Negra", "vei_bpm": 90.0, "vei_compas": "3/4",
            "beat_unit": "Negra", "snap": "—", "n_qm": None,
            "bpm_ok": True, "durada_ok": True, "min_durada": 0.042857,
        })
        self.assertAlmostEqual(d.sp_bpm.value(), 90.0, places=3)
        self.assertEqual(d.ed_compas.text(), "3/4")
        self.assertEqual(d.sp_n.value(), 5)
        txt = " ".join(lbl.text()
                       for lbl in d.info_clip.findChildren(QLabel))
        self.assertIn("90.000", txt)
        self.assertIn("3/4", txt)

    def test_queden_els_blocs_de_la_feina(self):
        d = dialegs.DialegTramTempo(
            None, inici=0.0, bpm=120.0, num=4, den=4, durada=4.0,
            n_actual=2.0)
        titols = [g.title() for g in d.findChildren(QW.QGroupBox)]
        for titol in ("Mode de recalcul", "Mètrica i candaus",
                      "Operacions mètriques (segons fixos)",
                      "Unitat de pols", "Informació del clip (no editable)"):
            self.assertIn(titol, titols)

    def test_no_queden_contols_del_recalcul_mobil(self):
        d = dialegs.DialegTramTempo(
            None, inici=0.0, bpm=120.0, num=4, den=4, durada=4.0,
            n_actual=2.0)
        for attr in ("sp_n_mob", "ed_compas_mob", "sp_bpm_mob",
                     "b_recalc_mob", "chk_beats", "chk_segons"):
            self.assertFalse(hasattr(d, attr), attr)

    def test_escolta_tram_restaura_loop_metronom_i_reproduccio(self):
        class _Timeline:
            def set_position(self, t, *a, **k):
                self.pos = t

        class _Visor(TempoMixin):
            def __init__(self):
                self.player = object()
                self.proc = object()
                self.sona = True
                self.pos = 3.0
                self.loop_a, self.loop_b, self.loop_on = 1.0, 9.0, True
                self.metro_on = True
                self.metro_forcat = (100.0, 4, 0.0, 4, "auto", "auto")
                self.timeline = _Timeline()
                self.crides = []

            def log(self, *_a, **_k):
                pass

            def _fixa_loop(self, a, b, activa=True, alinea=True):
                self.loop_a, self.loop_b = a, b
                self.loop_on = bool(activa and a is not None
                                    and b is not None and b > a)
                self.crides.append(("loop", a, b, activa, alinea))

            def set_metro_forcat(self, bpm=None, bpb=4, offset=0.0, den=4,
                                 mode=None, click_unit="auto"):
                self.metro_forcat = (None if bpm is None else
                                     (bpm, bpb, offset, den, mode,
                                      click_unit))
                self.crides.append(("forcat", bpm, bpb, offset, den, mode,
                                    click_unit))

            def set_metro(self, on):
                self.metro_on = bool(on)
                self.crides.append(("metro", on))

            def ves_a(self, t):
                self.pos = float(t)
                self.crides.append(("ves", t))

            def play_stop(self):
                self.sona = not self.sona
                self.crides.append(("play", self.sona))

        v = _Visor()
        self.assertTrue(v.escolta_tram(2.0, 6.0, 120.0, 4, 4, "negra"))
        self.assertEqual(v.loop_a, 2.0)
        self.assertEqual(v.loop_b, 6.0)
        self.assertEqual(v.metro_forcat[:5], (120.0, 4, 2.0, 4, "auto"))
        self.assertEqual(v.metro_forcat[5], "auto")
        self.assertTrue(v.metro_on)
        self.assertEqual(v.pos, 2.0)
        self.assertTrue(v.atura_escolta_tram())
        self.assertEqual(v.loop_a, 1.0)
        self.assertEqual(v.loop_b, 9.0)
        self.assertTrue(v.loop_on)
        self.assertEqual(v.metro_forcat, (100.0, 4, 0.0, 4, "auto", "auto"))
        self.assertTrue(v.metro_on)
        self.assertEqual(v.pos, 3.0)
        self.assertTrue(v.sona)

    def test_unitat_incrustada_emet_el_canvi(self):
        d = dialegs.DialegTramTempo(
            None, bpm=120.0, num=6, den=8, unit="negra_punt",
            beat_unit="negra_punt")
        vist = []
        d.unitatRequested.connect(lambda u, m: vist.append((u, m)))
        self.assertFalse(d.b_aplica_unitat.isEnabled())
        i = d.panell_unitat.cb_unitat.findData("corxera")
        d.panell_unitat.cb_unitat.setCurrentIndex(i)
        self.assertTrue(d.b_aplica_unitat.isEnabled())
        d.b_aplica_unitat.click()
        self.assertEqual(vist, [("corxera", "mantenir_tempo")])

    def test_dialeg_canvi_unitat_retorna_la_unitat_triada(self):
        d = dialegs.DialegCanviUnitat(
            None, etiqueta="Tram 1", bpm=120.0,
            unit_vella="negra_punt", unit_nova="negra_punt")
        i = d.panell.cb_unitat.findData("corxera")
        d.panell.cb_unitat.setCurrentIndex(i)
        bpm, unit, mode = d.resultat()
        self.assertAlmostEqual(bpm, 120.0, places=6)
        self.assertEqual(unit, "corxera")
        self.assertEqual(mode, "mantenir_tempo")

    def test_show_centra_el_dialeg_a_la_pantalla(self):
        d = dialegs.DialegTramTempo(None, inici=4.0, bpm=120.0, num=4,
                                    den=4)
        try:
            d.show()
            QApplication.processEvents()
            pantalla = d.screen() or QApplication.primaryScreen()
            self.assertIsNotNone(pantalla)
            centre = pantalla.availableGeometry().center()
            self.assertLessEqual(
                abs(d.frameGeometry().center().x() - centre.x()), 2)
            self.assertLessEqual(
                abs(d.frameGeometry().center().y() - centre.y()), 2)
        finally:
            d.close()


class TestConversionsCompasSegons(unittest.TestCase):
    def test_4_4(self):
        from app.temps_ui import cb_a_secs, secs_a_cb
        self.assertAlmostEqual(cb_a_secs("2.1", 120.0, 4, 4), 2.0,
                               places=6)
        self.assertEqual(secs_a_cb(2.0, 120.0, 4, 4), "2.1")

    def test_6_8(self):
        from app.temps_ui import cb_a_secs, secs_a_cb
        self.assertAlmostEqual(cb_a_secs("2.1", 120.0, 6, 8), 1.5,
                               places=6)
        self.assertAlmostEqual(cb_a_secs("2.2", 120.0, 6, 8), 1.75,
                               places=6)
        self.assertEqual(secs_a_cb(1.5, 120.0, 6, 8), "2.1")

    def test_2_2(self):
        from app.temps_ui import cb_a_secs, secs_a_cb
        self.assertAlmostEqual(cb_a_secs("2.1", 120.0, 2, 2), 2.0,
                               places=6)
        self.assertEqual(secs_a_cb(2.0, 120.0, 2, 2), "2.1")

    def test_no_trunca_a_60_segons(self):
        from app.temps_ui import cb_a_secs
        self.assertAlmostEqual(cb_a_secs("121.1", 120.0, 4, 4), 240.0,
                               places=6)


class TestDialegOpcions(_dialegs___Base):
    """`opcions()` ha de tornar el que hi ha als controls (contracte de
    persistència: el que es desa és el que s'analitzarà)."""

    def test_el_round_trip_amb_els_defectes(self):
        """Posar els DEFECTES i tornar-los a llegir ha de donar el mateix.

        És el contracte que evita que un canvi de widget trenque l'anàlisi en
        silenci: si `opcions()` canvia un tipus o una clau, això hi peta.
        """
        d = dialegs.DialegOpcions(None, opcions=dialegs.DEFECTES)
        out = d.opcions()
        # el diàleg edita 4 seccions però ha de **conservar** les altres
        # (p. ex. «guiat»: abans es perdien en desar des d'Opcions)
        self.assertEqual(set(out), {"bpm", "chords", "structure", "clean",
                                    "guiat", "analisi"})
        self.assertEqual(out["guiat"], dialegs.DEFECTES["guiat"])
        for clau, val in dialegs.DEFECTES["bpm"].items():
            self.assertEqual(out["bpm"][clau], val, f"bpm.{clau}")
        for clau, val in dialegs.DEFECTES["chords"].items():
            self.assertEqual(out["chords"][clau], val, f"chords.{clau}")
        self.assertEqual(out["structure"]["motor"], "qm")
        for clau in ("durada_min", "fusiona_iguals"):
            self.assertEqual(out["structure"][clau],
                             dialegs.DEFECTES["structure"][clau],
                             f"structure.{clau}")
        self.assertEqual(out["clean"], dialegs.DEFECTES["clean"])
        # QUÈ S'ANALITZA: les 3 etapes (BPM · acords · estructura)
        self.assertEqual(out["analisi"], dialegs.DEFECTES["analisi"])

    def test_seccions_que_no_edita_es_conserven(self):
        """`guiat` (i qualsevol secció futura) no es perd en desar."""
        base = dict(dialegs.DEFECTES)
        base["guiat"] = {"compassos": 16, "confirma": False}
        out = dialegs.DialegOpcions(None, opcions=base).opcions()
        self.assertEqual(out["guiat"], {"compassos": 16, "confirma": False})

    def test_restaura_torna_als_defectes(self):
        d = dialegs.DialegOpcions(None, opcions=dialegs.DEFECTES)
        d._controls["bpm"]["min"].setValue(77)
        self.assertEqual(d.opcions()["bpm"]["min"], 77)
        d._restaura()
        self.assertEqual(d.opcions()["bpm"]["min"],
                         dialegs.DEFECTES["bpm"]["min"])

    def test_la_pestanya_inicial(self):
        d = dialegs.DialegOpcions(None, tab="structure",
                                  opcions=dialegs.DEFECTES)
        self.assertEqual(d.tabs.currentIndex(), 2)


class TestDialegQuantitza(_dialegs___Base):
    """El diàleg de quantització: abast + graelles lògiques."""

    def test_abast_i_graelles(self):
        d = dialegs.DialegQuantitza(None, abast="tot")
        self.assertEqual(d.abast(), "tot")
        self.assertGreater(d.cb_acords.count(), 0)
        self.assertGreater(d.cb_estructura.count(), 0)
        self.assertTrue(d.cb_acords.isEnabled())
        self.assertTrue(d.cb_estructura.isEnabled())
        self.assertIn(d.grid_acords(), [c for _e, c in graella.GRID_ACORDS])
        self.assertIn(d.grid_estructura(),
                      [c for _e, c in graella.GRID_ESTRUCTURA])

    def test_abast_apaga_la_graella_que_no_toca(self):
        d = dialegs.DialegQuantitza(None, abast="acords")
        self.assertTrue(d.cb_acords.isEnabled())
        self.assertFalse(d.cb_estructura.isEnabled())
        d.cb_abast.setCurrentIndex(d.cb_abast.findData("estructura"))
        self.assertFalse(d.cb_acords.isEnabled())
        self.assertTrue(d.cb_estructura.isEnabled())

    def test_seleccio_nomes_activa_els_tipus_presents(self):
        d = dialegs.DialegQuantitza(None, abast="seleccio",
                                    te_acords=True, te_seccions=False)
        self.assertTrue(d.cb_acords.isEnabled())
        self.assertFalse(d.cb_estructura.isEnabled())


class TestDialegTrobaReemplaca(_dialegs___Base):
    """Els camps s'entregan sense espais sobrers (es busquen noms EXACTES)."""

    def test_camp_i_textos(self):
        d = dialegs.DialegTrobaReemplaca(None, camp="estructura")
        self.assertEqual(d.camp(), "estructura")
        d.ed_troba.setText("  D  ")
        d.ed_reemplaca.setText(" Estribillo ")
        self.assertEqual(d.troba(), "D")
        self.assertEqual(d.reemplaca(), "Estribillo")

    def test_camp_per_defecte(self):
        self.assertEqual(dialegs.DialegTrobaReemplaca(None).camp(), "acords")

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_dialegs_defaults.py
# ══════════════════════════════════════════════════════════════════════════
"""Tests dels valors per defecte del diàleg d'autodetecció (`app/dialegs.py`).

Blinda la decisió de l'operador (2026-10-13; rang de BPM 40–200 des del
2026-11-21): els defectes de fàbrica que mostra el diàleg en obrir-lo i als
quals torna el botó «Restaura per defecte». Si algú els canvia sense voler,
el CI peta.
"""


# Els 19 controls revisats amb l'operador (font única d'aquest acord).
ESPERATS = {
    "bpm": {"motor": "consens", "min": 40, "max": 200,
            "pref_min": 85, "pref_max": 150},
    "chords": {"useNNLS": 1, "useHMM": 1, "rollon": 0.0, "tuningmode": 0,
               "whitening": 1.0, "s": 0.7},
    "structure": {"motor": "qm", "durada_min": 2.0, "fusiona_iguals": True},
    "clean": {"durada_min": 0.15, "fusiona_iguals": True, "sense_baix": False,
              "reduir": False, "snap": True, "grid": "corxera"},
    # anàlisi guiat: mida del tram i doble comprovació (21-10)
    "guiat": {"compassos": 4, "confirma": True},
    # QUÈ S'ANALITZA: les 3 etapes, activables per separat (21-10)
    "analisi": {"bpm": True, "acords": True, "estructura": True},
}


class TestDefectes(unittest.TestCase):
    def test_defectes_fixats(self):
        self.assertEqual(dialegs.DEFECTES, ESPERATS)

    def test_carrega_opcions_sense_fitxer(self):
        antic = dialegs.FITXER_OPCIONS
        dialegs.FITXER_OPCIONS = os.path.join(
            tempfile.gettempdir(), "opcions_que_no_existeix_mai.json")
        try:
            self.assertEqual(dialegs.carrega_opcions(), ESPERATS)
        finally:
            dialegs.FITXER_OPCIONS = antic

    def test_carrega_opcions_merge_parcial(self):
        antic = dialegs.FITXER_OPCIONS
        fd, tmp = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"bpm": {"motor": "qm"}}, f)
        dialegs.FITXER_OPCIONS = tmp
        try:
            op = dialegs.carrega_opcions()
            self.assertEqual(op["bpm"]["motor"], "qm")      # sobreescrit
            self.assertEqual(op["bpm"]["min"], 40)          # de defecte
            self.assertEqual(op["clean"], ESPERATS["clean"])
        finally:
            dialegs.FITXER_OPCIONS = antic
            os.unlink(tmp)


class TestDialogDefectes(unittest.TestCase):
    def setUp(self):
        # Offscreen si no hi ha pantalla (CI/headless); no força res si n'hi ha.
        if not os.environ.get("DISPLAY") and not os.environ.get("QT_QPA_PLATFORM"):
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt5.QtWidgets import QApplication
        self._app = QApplication.instance() or QApplication([])

    def test_el_dialeg_mostra_els_defectes(self):
        dlg = dialegs.DialegOpcions(opcions=copy.deepcopy(dialegs.DEFECTES))
        self.assertEqual(dlg.opcions(), ESPERATS)

    def test_restaura_torna_als_defectes(self):
        dlg = dialegs.DialegOpcions(opcions=copy.deepcopy(dialegs.DEFECTES))
        # embrutem uns quants controls...
        b = dlg._controls["bpm"]
        b["motor"].setCurrentIndex(b["motor"].findData("qm"))
        b["min"].setValue(80)
        c = dlg._controls["clean"]
        c["snap"].setChecked(False)
        c["grid"].setCurrentIndex(c["grid"].findData("negra"))
        c["durada_min"].setValue(0.0)
        cl_chord = dlg._controls["chords"]["useHMM"]
        cl_chord.setChecked(False)
        dlg._controls["structure"]["durada_min"].setValue(0.0)
        # ...i premem «Restaura per defecte» → tot torna a DEFECTES
        dlg._restaura()
        self.assertEqual(dlg.opcions(), ESPERATS)

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_esquema_ui_doc.py
# ══════════════════════════════════════════════════════════════════════════
"""Auditoria GUI ↔ documentació: `docs/ESQUEMA_UI.md` no ha de divergir de la
GUI real.

Extreu la GUI **de debò** (barres d'eines, menús, transport) i comprova que tot
hi sigui a la doc. Així, si algú afegeix/renombra un botó o una acció de menú i
no actualitza l'`ESQUEMA_UI`, el CI peta.

(Neix de bugs reals: la barra d'accions que Qt posava a la mateixa fila, i el
botó de «zoom a la selecció» que només era al transport del visor — que s'amaga
quan va incrustat.)
"""


ARREL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ARREL, "docs", "ESQUEMA_UI.md")


class EsquemaUiDocTests(unittest.TestCase):
    def setUp(self):
        # cal mantenir la referència a la QApplication (si no, el GC la mata)
        self._app = QApplication.instance() or QApplication([])
        self.w = app_main.Finestra()
        self.w.resize(1280, 900)
        self.w.show()                 # cal mostrar-la perquè Qt assigni geometries
        self._app.processEvents()
        with open(DOC, encoding="utf-8") as f:
            self.doc = f.read()

    def test_barres_documentades(self):
        """Cada barra d'eines ha de sortir pel seu nom a la doc."""
        for tb in self.w.findChildren(QToolBar):
            self.assertIn(tb.windowTitle(), self.doc,
                          f"la barra «{tb.windowTitle()}» no surt a la doc")

    def test_barra_temps_sense_bpm_ni_compas(self):
        """BPM i Compàs no es munten a la barra: s'editen a la franja Editor."""
        lay = self.w._params_temps.layout()
        for camp in (self.w.bpm, self.w.bpb):
            self.assertEqual(lay.indexOf(camp), -1,
                             f"{camp} encara és a la barra «Temps»")
        textos = [w.text() for w in
                  self.w._params_temps.findChildren(QLabel)]
        self.assertNotIn("BPM:", textos)
        self.assertNotIn("Compàs:", textos)
        botons = [b.text() for b in
                  self.w._params_temps.findChildren(QPushButton)]
        self.assertNotIn("×2", botons)
        self.assertNotIn("÷2", botons)

    def test_botons_quantitza_i_snap(self):
        """«Quantitza», «BPM…», «Snap», «Graella» i «Eina» al Transport."""
        texts = [b.text()
                 for b in self.w.barra_principal.findChildren(QPushButton)]
        self.assertNotIn("Obre àudio", texts)
        transport = [b.text()
                     for b in self.w.barra_transport.findChildren(QPushButton)]
        self.assertIn("Quantitza", transport)
        self.assertIn("BPM…", transport)
        self.assertIn("Snap", transport)
        self.assertIn("Eina: intel·ligent", transport)
        self.assertLess(transport.index("Quantitza"), transport.index("Snap"))
        self.assertLess(transport.index("BPM…"), transport.index("Snap"))
        self.assertIsNotNone(getattr(self.w, "b_quantitza", None))
        self.assertIsNotNone(getattr(self.w, "b_quantitza_bpm", None))
        self.assertIsNotNone(getattr(self.w, "b_eina", None))

    def test_boto_bpm_obre_selector_de_decimals(self):
        """«BPM…» ha de preguntar 0/1/2 decimals, no aplicar 0 en silenci."""
        vist = []

        class _V:
            tempo_fix = True

            def quantitza_bpm(self, decimals):
                vist.append(int(decimals))
                return False

        self.w.visor_ref = _V()
        with patch.object(app_main.QInputDialog, "getItem",
                          return_value=("1 decimal", True)) as get:
            self.w.b_quantitza_bpm.click()
        get.assert_called_once()
        self.assertEqual(vist, [1])

    def test_boto_guia_rapida_muntat(self):
        """«Guia ràpida» viu a Treball, abans del mode BPM."""
        texts = [b.text()
                 for b in self.w.barra_principal.findChildren(QPushButton)]
        self.assertIn("Guia ràpida", texts)
        self.assertIn("Ajusta inici WAV", texts)
        self.assertIn("Ajusta final WAV", texts)
        self.assertIn("BPM · compàs", texts)
        self.assertLess(texts.index("Guia ràpida"),
                        texts.index("Ajusta inici WAV"))
        self.assertLess(texts.index("Ajusta inici WAV"),
                        texts.index("Ajusta final WAV"))
        self.assertLess(texts.index("Ajusta final WAV"),
                        texts.index("BPM · compàs"))
        self.assertFalse(self.w.b_audio_ini.isEnabled())
        self.assertFalse(self.w.b_audio_fi.isEnabled())
        # El botó mostra la guia integrada; sense WAV està desactivat.
        self.assertIsNotNone(getattr(self.w, "b_guia", None))
        self.assertTrue(self.w.b_guia.isCheckable())
        self.assertFalse(self.w.b_guia.isEnabled())
        self.assertFalse(hasattr(self.w, "b_grafic_bpm"))
        a_grafic = getattr(self.w, "a_grafic_bpm", None)
        self.assertIsNotNone(a_grafic)
        self.assertTrue(a_grafic.isCheckable())
        self.assertTrue(a_grafic.isChecked())
        self.assertFalse(a_grafic.isEnabled())
        menu_vis = next(
            accio.menu() for accio in self.w.menuBar().actions()
            if accio.text().replace("&", "") == "Visualitza")
        self.assertIn(a_grafic, menu_vis.actions())
        self.assertNotIn("Gràfic BPM", texts)

        class _G:
            def __init__(self):
                self.vist = []

            def setVisible(self, actiu):
                self.vist.append(actiu)

        class _V:
            grafic_bpm = _G()

        v = _V()
        self.w.visor_ref = v
        a_grafic.triggered.emit(False)
        self.assertEqual(v.grafic_bpm.vist, [False])
        a_grafic.triggered.emit(True)
        self.assertEqual(v.grafic_bpm.vist, [False, True])
        # Els botons de tall i marcador ja no viuen a la barra: la
        # funcionalitat queda als menús i a les tecles + / M.
        self.assertNotIn("＋ Temps+Secció", texts)
        self.assertNotIn("＋ Marcador", texts)
        self.assertFalse(hasattr(self.w, "b_marker"))
        self.assertFalse(hasattr(self.w, "b_marker_compas"))
        self.assertIsNotNone(getattr(self.w, "dock_guia", None))
        self.assertIsNotNone(getattr(self.w, "panell_guia", None))
        self.w._obre_guia_rapida()
        self.assertTrue(self.w.dock_guia.isVisible())
        self.assertFalse(self.w.dock_guia.isFloating())

    def test_guia_rapida_es_panell_integrat_i_te_sis_passos(self):
        from app import panell_guia_tempo as mod
        panell = self.w.panell_guia
        self.assertIsInstance(panell, mod.PanellGuiaRapida)
        self.assertFalse(panell.isWindow())
        self.assertEqual(len(panell._targetes), len(mod.PASSOS))
        self.assertEqual(len(mod.PASSOS), 6)
        self.assertIn("(opcional)", mod.PASSOS[3][0])
        self.assertFalse(self.w.dock_guia.isFloating())
        self.assertFalse(
            self.w.dock_guia.features() & QW.QDockWidget.DockWidgetFloatable)

    def test_guia_recomana_el_pas_segons_el_flux(self):
        panell = self.w.panell_guia
        self.w.wav_edit.setText("/tmp/guia.wav")
        self.w.visor_ref = None
        self.assertEqual(panell.pas_recomanat(), 1)

        class _V:
            qm_beats = [1.0, 2.0]
            tempo_trams = []
            _beats_manual = False

            def rang_analisi(self):
                return None

        vr = _V()
        self.w.visor_ref = vr
        self.assertEqual(panell.pas_recomanat(), 1)
        vr.rang_analisi = lambda: (1.0, 2.0)
        self.assertEqual(panell.pas_recomanat(), 4)
        vr._beats_manual = True
        self.assertEqual(panell.pas_recomanat(), 4)
        vr.tempo_trams = [object()]
        self.assertEqual(panell.pas_recomanat(), 5)

    def test_botons_marcadors_analisi_a_la_barra(self):
        """Dos botons directes per als marcadors d'inici/final d'anàlisi."""
        ini = getattr(self.w, "b_analisi_ini", None)
        fi = getattr(self.w, "b_analisi_fi", None)
        self.assertIsNotNone(ini)
        self.assertIsNotNone(fi)
        botons = self.w.barra_principal.findChildren(QPushButton)
        self.assertIn(ini, botons)
        self.assertIn(fi, botons)
        self.assertIn("inici de l'anàlisi", ini.toolTip().lower())
        self.assertIn("final de l'anàlisi", fi.toolTip().lower())
        self.assertFalse(ini.icon().isNull())
        self.assertFalse(fi.icon().isNull())
        self.assertFalse(ini.isEnabled())
        self.assertFalse(fi.isEnabled())
        self.assertIn("self.b_analisi_ini", self.doc)
        self.assertIn("self.b_analisi_fi", self.doc)
        vist = []
        with patch.object(self.w, "_marca_analisi_cursor",
                          side_effect=lambda tip: vist.append(tip)):
            ini.setEnabled(True)
            fi.setEnabled(True)
            ini.click()
            fi.click()
        self.assertEqual(vist, ["inici_analisi", "final_analisi"])

    def test_accions_de_menu_documentades(self):
        """Cada acció real de menú ha d'aparèixer a la doc."""
        faltes = []
        for m in self.w.menuBar().findChildren(QMenu):
            for a in m.actions():
                t = a.text().replace("&", "").strip()
                if t and not a.isSeparator() and t not in self.doc:
                    faltes.append(t)
        self.assertEqual(faltes, [],
                         f"accions de menú NO documentades a l'ESQUEMA_UI: {faltes}")

    def test_menus_documentats(self):
        for m in self.w.menuBar().findChildren(QMenu):
            nom = m.title().replace("&", "").strip()
            if nom:
                self.assertIn(nom, self.doc,
                              f"el menú «{nom}» no surt a la doc")

    def test_transport_te_zoom_seleccio(self):
        """El transport de la finestra ha de tenir el botó de zoom a la selecció."""
        tips = [b.toolTip() for b in
                self.w.barra_transport.findChildren(QPushButton)]
        self.assertTrue(any("selecci" in t.lower() for t in tips),
                        "falta el botó de zoom a la selecció al transport")
        self.assertIn("Zoom a la selecció", self.doc)

    def test_barres_en_files_distintes(self):
        """Les 3 barres han d'ocupar files (y) diferents (cal `addToolBarBreak`)."""
        ys = {tb.windowTitle(): tb.geometry().y()
              for tb in self.w.findChildren(QToolBar)}
        self.assertEqual(len(ys), 3,
                         f"l'app ha de tindre 3 files de barres: {ys}")
        self.assertEqual(len(set(ys.values())), len(ys),
                         f"hi ha barres a la mateixa fila: {ys}")


def _esquema_ui_doc_tearDownModule():
    # Neteja ORDENADA dels objectes Qt del mòdul (evita destrucció pel GC en un
    # test posterior -> access violation intermitent). Vegeu tests/_qt_neteja.py.
    try:
        import _qt_neteja
    except ImportError:      # 'python -m unittest tests.test_x' (tests/ no al path)
        import os, sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_fil_analisi.py
# ══════════════════════════════════════════════════════════════════════════
"""El fil d'anàlisi (`main.Feina`) — propagació d'errors i èxit.

`Feina` és el fil que llança «Executa»: fa l'anàlisi i avisa per senyals
(`progres`, `missatge`, `feta`). Cap test el tocava (auditoria 18-10-2026), i és
justament el punt on un error del pipeline ha d'arribar a la UI **sense penjar
la barra de progrés** ni deixar l'app mig engegada.

Es crida `run()` directament (al fil principal): determinista, sense curses.
"""


class _fil_analisi___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = (app_main.QApplication.instance()
                    or app_main.QApplication([]))


def _fil_analisi___wav(ruta, segons=3):
    import numpy as np
    sr = 44100
    n = int(sr * segons)
    t = np.arange(n) / sr
    x = (np.sin(2 * np.pi * 261.6 * t) * 6000).astype(np.int16)
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(x.tobytes())


# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_fitxer_llarg.py
# ══════════════════════════════════════════════════════════════════════════
"""El visor avisa (no bloquejant) si el fitxer és MOLT llarg.

El visor carrega el PCM sencer a memòria (`raw` + la còpia `mono`) ≈ 3× la mida
del fitxer (prova real: 1 h ≈ 2 GB de pic). A partir de `visor.LLARG_MIN_S`
s'ha de registrar un avís al panell del log — sense bloquejar.
"""


def _fitxer_llarg___wav(segons=2):
    fd, ruta = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100 * segons)
    return ruta


class TestFitxerLlarg(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = visor.QApplication.instance() or visor.QApplication([])

    def test_avisa_si_supera_el_llindar(self):
        orig = visor.LLARG_MIN_S
        visor.LLARG_MIN_S = 1          # 2 s de WAV > 1 s -> ha d'avisar
        try:
            v = visor.Visor(_fitxer_llarg___wav(2), None, None, 120.0, 4, True)
        finally:
            visor.LLARG_MIN_S = orig
        # `registre` és el QTextEdit del panell del log (l'avís ha de ser-hi).
        txt = v.registre.toPlainText() if hasattr(v, "registre") else ""
        self.assertIn("MOLT LLARG", txt, f"no s'ha avisat: {txt!r}")
        v.close()

    def test_no_avisa_si_es_curt(self):
        v = visor.Visor(_fitxer_llarg___wav(2), None, None, 120.0, 4, True)   # llindar real (45 min)
        txt = v.registre.toPlainText() if hasattr(v, "registre") else ""
        self.assertNotIn("MOLT LLARG", txt, "no hauria d'avisar per un fitxer curt")
        v.close()


def _fitxer_llarg_tearDownModule():
    try:
        import _qt_neteja
    except ImportError:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_info_box_consells.py
# ══════════════════════════════════════════════════════════════════════════
"""Caixa d'informacio: quan el ratoli NO es sobre cap boto/area amb info, ha de
mostrar un **rotatori de consells i dreceres** (panells que giren cada
`_INFO_ROTACIO_S`), amb el 1r panell **adaptat a l'eina vigent** del timeline.

Tambe cobreix la interaccio: un **clic** a la caixa **para** el rotatori
(`_INFO_PAUSA_S`) i el clic següent **avanca** de «pantalla».

Es el complement del «ratoli intel·ligent»: si hi ha info concreta s'explica; si
no, la caixa no queda morta ni amb un text vell.
"""


def _info_box_consells___finestra():
    td = tempfile.mkdtemp()
    wav = os.path.join(td, "t.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100 * 5)
    w = app_main.Finestra()
    w.wav_edit.setText(wav)
    w._carrega_visor(wav)
    return w


class TestInfoBoxConsells(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = app_main.QApplication.instance() or app_main.QApplication([])

    def test_panells_son_curts_i_ben_agrupats(self):
        w = _info_box_consells___finestra()
        panells = w._info_panells()
        # 1r = eina del timeline; la resta = pantalles CURTES per tema
        # (16-10-2026: abans eren 2 pantalles llarguíssimes —dreceres de menú i
        # combinacions de ratolí— que en 8-14 s no es podien llegir).
        self.assertGreaterEqual(len(panells), 10)
        self.assertTrue(panells[0][0].startswith("Eina del timeline"))
        titols = [t for t, _p in panells]
        for esperat in ("Seleccionar clips", "Duplicar un clip", "Loop A-B",
                        "Copiar, retallar i enganxar",
                        "Ajustar l'inici de la WAV",
                        "Ajustar el final de la WAV"):
            self.assertIn(esperat, titols)
        for t, parells in panells:
            self.assertLessEqual(len(parells), 5, f"«{t}» massa llarga")
        w.close()

    def test_botons_quadratura_obren_el_mode_correcte(self):
        w = _info_box_consells___finestra()
        with patch.object(dialegs, "DialegQuadratura") as dlg:
            dlg.return_value.exec_.return_value = QW.QDialog.Rejected
            w.b_audio_ini.click()
            self.assertEqual(dlg.call_args.kwargs.get("mode"), "inici")
            dlg.reset_mock()
            w.b_audio_fi.click()
            self.assertEqual(dlg.call_args.kwargs.get("mode"), "final")
        w.close()

    def test_dreceres_configurables_es_reflecteixen_al_rotatori(self):
        w = _info_box_consells___finestra()
        w._bindings["global.play"] = "P"
        w._bindings["edita.duplica"] = "Ctrl+Alt+D"
        text = " ".join(
            f"{t} {v}" for _titol, parells in w._info_panells()
            for t, v in parells)
        self.assertIn("Play / aturar P", text)
        self.assertIn("Ctrl+Alt+D", text)
        self.assertNotIn("Play / aturar Espai", text)
        w.close()

    def test_panell_eina_segueix_l_eina_vigent(self):
        w = _info_box_consells___finestra()
        w.visor_ref.timeline.set_tool("marc")
        t_marc, _p = w._panell_eina()
        self.assertIn("SELECCIÓ", t_marc)
        w.visor_ref.timeline.set_tool("intel·ligent")
        t_int, _p = w._panell_eina()
        self.assertIn("intel·ligent", t_int)
        w.close()

    def test_html_per_defecte_apunta_a_les_dreceres_de_menus(self):
        w = _info_box_consells___finestra()
        n = len(w._info_panells())
        vist = ""
        for i in range(n):
            w._info_panell = i
            vist += w._info_defecte_html(1.0, rota=False) or ""
        self.assertIn("Dreceres i consells", vist)
        # Les dreceres de MENÚ ja no omplen el rotatori (eren una pantalla
        # llarguíssima): hi ha una pantalla que diu on són, i allà hi són
        # totes (una sola font: `_dreceres()` → diàleg Ajuda).
        self.assertIn("Ajuda ▸ Dreceres de teclat", vist)
        self.assertNotIn("Ctrl+O", vist)
        self.assertIn("Ctrl+O", w._text_dreceres())      # Fitxer ▸ Obre àudio
        self.assertIn("Ctrl+Z", w._text_dreceres())      # Edita ▸ Desfer
        self.assertIn("F5", w._text_dreceres())          # Analitza l'àudio
        w.close()

    def test_clic_a_la_caixa_para_i_avanca(self):
        """El clic HA d'arribar a la caixa (bug real, 16-10-2026).

        Un `QTextEdit` és una `QAbstractScrollArea`: els clics els rep el seu
        **viewport**, no el widget. Amb el filtre instal·lat només al QTextEdit,
        el clic no arribava mai i la caixa semblava morta.
        """
        from PyQt5.QtCore import QEvent, QPoint, Qt
        from PyQt5.QtGui import QMouseEvent
        w = _info_box_consells___finestra()
        ev = QMouseEvent(QEvent.MouseButtonPress, QPoint(5, 5),
                         Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        # 1) el clic de debò va al VIEWPORT → ha de quedar interceptat i pausar
        w._info_pausa_fins = 0.0
        self.assertTrue(w.eventFilter(w.info_box.viewport(), ev))
        self.assertGreater(w._info_pausa_fins, 0.0)
        # 2) segon clic → avança de pantalla
        w._info_panell = 0
        w.eventFilter(w.info_box.viewport(), ev)
        self.assertEqual(w._info_panell, 1)
        # 3) i el widget també hi és (per si algun tema canvia el mapeig)
        w._info_pausa_fins = 0.0
        self.assertTrue(w.eventFilter(w.info_box, ev))
        self.assertGreater(w._info_pausa_fins, 0.0)
        w.close()

    def test_rota_segons_el_interval_configurat(self):
        w = _info_box_consells___finestra()
        n = len(w._info_panells())
        w._info_panell = 0
        w._info_panell_t = 0.0
        w._info_pausa_fins = 0.0
        inc = app_main._INFO_ROTACIO_S
        h0 = w._info_defecte_html(100.0, rota=True)                 # fixa t0
        h1 = w._info_defecte_html(100.0 + inc - 1.0, rota=True)     # encara no
        self.assertEqual(h0, h1)
        h2 = w._info_defecte_html(100.0 + inc + 0.1, rota=True)     # ara sí
        self.assertNotEqual(h1, h2)
        self.assertEqual(w._info_panell, 1 % n)
        w.close()

    def test_no_rota_si_el_ratoli_es_a_la_caixa(self):
        w = _info_box_consells___finestra()
        w._info_panell = 0
        w._info_panell_t = 0.0
        w._info_pausa_fins = 0.0
        w._info_defecte_html(100.0, rota=True)
        w._info_defecte_html(200.0, rota=False)         # congelat
        self.assertEqual(w._info_panell, 0)
        w.close()

    def test_clic_pausa_i_el_seguent_avanca(self):
        """1r clic → PARA (i allarga la pausa); 2n clic → AVANÇA de pantalla."""
        w = _info_box_consells___finestra()
        w._info_timer.stop()          # aillament: que no dispari el rotatori
        w._info_panell = 0
        w._info_panell_t = time.monotonic() - 100.0   # vell (ja tocaria rotar)
        w._info_pausa_fins = 0.0
        w._clic_info_box()                            # 1r: pausa, no avança
        self.assertGreater(w._info_pausa_fins, time.monotonic())
        self.assertEqual(w._info_panell, 0)
        w._clic_info_box()                            # 2n: avança
        self.assertEqual(w._info_panell, 1)
        # Dins la pausa (encara que passi estona), el rotatori NO es mou sol.
        w._info_defecte_html(time.monotonic() + app_main._INFO_PAUSA_S - 5.0,
                             rota=True)
        self.assertEqual(w._info_panell, 1)
        w.close()

    def test_missatge_transitori_te_format_propi(self):
        w = _info_box_consells___finestra()
        w._missatge_info("PROVA")
        txt = w.info_box.toPlainText()
        self.assertIn("PROVA", txt)
        self.assertIn("Missatge", txt)      # banner distint del rotatori
        w.close()

    def test_posa_info_nomes_reescriu_si_canvia(self):
        w = _info_box_consells___finestra()
        w._info_html_actual = None
        w._posa_info("<b>hola</b>")
        self.assertEqual(w._info_html_actual, "<b>hola</b>")
        w.info_box.setPlainText("no m'has de tocar")
        w._posa_info("<b>hola</b>")                     # mateix → no reescriu
        self.assertEqual(w.info_box.toPlainText(), "no m'has de tocar")
        w._posa_info("<b>hola</b>2")                    # diferent → reescriu
        self.assertIn("hola", w.info_box.toPlainText())
        w.close()

    def test_hover_centralitzat_a_info_box_sense_tooltips_flotants(self):
        """Els tooltips flotants s'intercepten i el hover dels diàlegs va a info_box."""
        from PyQt5.QtCore import QEvent, QPoint
        from PyQt5.QtGui import QHelpEvent
        w = _info_box_consells___finestra()
        w._info_timer.stop()
        dlg = dialegs.DialegTramTempo(
            w, inici=0.0, bpm=120.0, num=4, den=4, durada=4.0, n_actual=2.0)
        try:
            dlg.show()
            QApplication.processEvents()
            # Cap línia de hover incrustada al diàleg.
            self.assertIsNone(dlg._info_dialog_label)
            self.assertFalse(dlg.ajuda.isVisible())
            # Els QEvent.ToolTip s'intercepten tant a la finestra com al diàleg.
            ev = QHelpEvent(QEvent.ToolTip, QPoint(2, 2), QPoint(10, 10))
            self.assertTrue(w.eventFilter(w.b_exec, ev))
            self.assertTrue(dlg.eventFilter(dlg.b_mes1, ev))
            # El hover sobre controls i etiquetes del diàleg es mostra a info_box.
            w._actualitza_info_widget(dlg.b_mes1)
            txt = w.info_box.toPlainText()
            self.assertIn("+1 compàs", txt)
            self.assertIn("Afegeix 1 compàs", txt)
            w._actualitza_info_widget(dlg._lbl_bpm)
            txt_lbl = w.info_box.toPlainText()
            self.assertIn("BPM (negra):", txt_lbl)
            self.assertIn("BPM del clip en la unitat activa", txt_lbl)
            w._actualitza_info_widget(dlg.sp_bpm)
            txt_spin = w.info_box.toPlainText()
            self.assertIn("BPM (negra):", txt_spin)
            self.assertNotIn("120", txt_spin)
        finally:
            dlg.close()
            w.close()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_loop_boto.py
# ══════════════════════════════════════════════════════════════════════════
"""Regressió: el botó 🔁 del transport s'ha de sincronitzar amb l'estat REAL del loop.

Bug (operador, 13-10-2026): en arrossegar el regle per crear un rang A-B, el
loop **s'activava** (el play ja feia loop) però el botó 🔁 de la barra quedava
**desactivat** → incoherent.
"""


def _loop_boto___wav(dur=2.0):
    td = tempfile.mkdtemp()
    wav = os.path.join(td, "tema.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * int(44100 * dur))
    return wav


class _loop_boto___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])


class TestSenyalLoopDelVisor(_loop_boto___Base):
    def test_on_loop_changed_emet_senyal(self):
        v = visor_mod.Visor(_loop_boto___wav(), None, None, 120.0, 4, True)
        estats = []
        v.loopStateChanged.connect(estats.append)
        v._on_loop_changed(0.5, 1.5)
        self.assertEqual(estats, [True])
        self.assertTrue(v.loop_on)

    def test_set_loop_emet_l_estat_real(self):
        v = visor_mod.Visor(_loop_boto___wav(), None, None, 120.0, 4, True)
        estats = []
        v.loopStateChanged.connect(estats.append)
        v.set_loop(True)          # sense A/B vàlids → s'ha de revertir a OFF
        self.assertEqual(estats, [False])
        self.assertFalse(v.loop_on)


class TestBotoTransportSincronitzat(_loop_boto___Base):
    def test_crear_rang_activa_el_boto_i_netejar_el_desactiva(self):
        w = app_main.Finestra()
        w._carrega_visor(_loop_boto___wav())
        self.assertIsNotNone(w.visor_ref)
        self.assertFalse(w.tb_loop.isChecked())        # d'entrada, apagat
        # Arrossegar el regle acaba cridant exactament això:
        w.visor_ref._on_loop_changed(0.5, 1.5)
        self.assertTrue(w.tb_loop.isChecked(),
                        "el botó 🔁 hauria d'activar-se amb el rang nou")
        # I netejar el loop l'ha de tornar a apagar:
        w._neteja_loop()
        self.assertFalse(w.tb_loop.isChecked())

    def test_control_sense_connexio_el_boto_no_se_sincronitza(self):
        """Control (meta-verificació): sense la connexió del senyal el botó NO
        canvia → prova que el test de dalt cassa REALMENT aquest bug."""
        w = app_main.Finestra()
        w._carrega_visor(_loop_boto___wav())
        w.visor_ref.loopStateChanged.disconnect(w._on_loop_state)
        w.visor_ref._on_loop_changed(0.5, 1.5)
        self.assertTrue(w.visor_ref.loop_on)      # el loop SÍ que està actiu
        self.assertFalse(w.tb_loop.isChecked())   # ... pero el boto no ho sap


def _loop_boto_tearDownModule():
    # Neteja ORDENADA dels objectes Qt del mòdul (evita destrucció pel GC en un
    # test posterior -> access violation intermitent). Vegeu tests/_qt_neteja.py.
    try:
        import _qt_neteja
    except ImportError:      # 'python -m unittest tests.test_x' (tests/ no al path)
        import os, sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_loop_continu.py
# ══════════════════════════════════════════════════════════════════════════
"""Tests del loop SENSE TALL (Opció A): el fil d'alimentació fa la volta del
loop ell mateix, en un flux continu, sense reiniciar el reproductor.

Provem `Visor._alimenta` amb un reproductor fals i àudio constant: si hi hagués
un «tall», apareixeria silenci (zeros) al punt de la volta.
"""


class _FakeStdin:
    def __init__(self, limit_bytes):
        self.buf = bytearray()
        self.limit = limit_bytes
        self.tancat = False

    def write(self, b):
        self.buf += b
        if len(self.buf) >= self.limit:
            raise BrokenPipeError("límit de prova")

    def close(self):
        self.tancat = True


class _FakeProc:
    def __init__(self, limit_bytes):
        self.stdin = _FakeStdin(limit_bytes)

    def poll(self):
        return None


class _Doble:
    """Doble del Visor amb només el que `_alimenta` necessita."""

    FADE_LOOP_S = 0.004

    def __init__(self, mono, sr, loop=None):
        self.audio = {"sr": sr, "durada": len(mono) / sr}
        self._mono = np.asarray(mono, dtype=np.int16).tobytes()
        self._sess = 0
        self.loop_on = loop is not None
        self.loop_a, self.loop_b = loop if loop else (None, None)
        self.mut = False
        self.vol = 1.0
        self.metro_on = False
        self.metro_vol = 0.6
        self.bpm, self.bpb = 120.0, 4
        self.velocitat = 1.0
        self._estirat = {}

    def _mono_bytes(self):
        return self._mono

    def _mono_a(self, factor):
        """Buffer ja estirat: `1/factor` mostres per mostra de cançó."""
        f = round(float(factor), 4)
        if f not in self._estirat:
            n = int(round(len(self._mono) / 2 / f))
            arr = np.full(n, 1000, dtype=np.int16)
            self._estirat[f] = arr.tobytes()
        return self._estirat[f]


def _max_run_zeros(data):
    run = mx = 0
    for v in (data == 0):
        run = run + 1 if v else 0
        if run > mx:
            mx = run
    return mx


class TestLoopContinu(unittest.TestCase):
    def test_alimenta_metronom_usa_la_unitat_de_pols(self):
        doble = _Doble(np.full(2000, 1000, dtype=np.int16), 1000)
        doble.metro_on = True
        proc = _FakeProc(10_000_000)
        with patch.object(visor_mod.metronom, "mescla_metronom",
                          side_effect=lambda mono, *a, **k: mono) as m:
            Visor._alimenta(doble, proc, 0.0, 0)
        self.assertTrue(m.called)
        for crida in m.call_args_list:
            self.assertEqual(crida.kwargs.get("click_unit"), "pols")

    def test_a_2x_el_fil_esgota_tota_la_canco(self):
        """A 2× el buffer dura la meitat: el fil ha de recórrer la cançó
        SENcera (abans es quedava a mig camí: índex de buffer mal calculat)."""
        doble = _Doble(np.full(2000, 1000, dtype=np.int16), 1000)
        doble.velocitat = 2.0
        proc = _FakeProc(10_000_000)
        Visor._alimenta(doble, proc, 0.0, 0)
        data = np.frombuffer(bytes(proc.stdin.buf), dtype=np.int16)
        # sortida = mostres del buffer estirat = 2000/2 = 1000 (1 s real)
        self.assertEqual(data.size, 1000)
        self.assertTrue(proc.stdin.tancat)

    def test_a_mig_x_el_fil_esgota_tota_la_canco(self):
        doble = _Doble(np.full(2000, 1000, dtype=np.int16), 1000)
        doble.velocitat = 0.5
        proc = _FakeProc(10_000_000)
        Visor._alimenta(doble, proc, 0.0, 0)
        data = np.frombuffer(bytes(proc.stdin.buf), dtype=np.int16)
        self.assertEqual(data.size, 4000)      # 2000/0,5 (4 s reals)

    def test_loop_a_2x_fa_voltes_sense_tall(self):
        doble = _Doble(np.full(2000, 1000, dtype=np.int16), 1000,
                       loop=(0.1, 0.2))
        doble.velocitat = 2.0
        proc = _FakeProc(3000)
        Visor._alimenta(doble, proc, 0.15, 0)
        data = np.frombuffer(bytes(proc.stdin.buf), dtype=np.int16)
        self.assertGreater(data.size, 1000, "ha de fer més d'una volta")

    def test_sense_loop_alimenta_fins_al_final(self):
        doble = _Doble(np.full(2000, 1000, dtype=np.int16), 1000)
        proc = _FakeProc(10_000_000)
        Visor._alimenta(doble, proc, 0.0, 0)
        data = np.frombuffer(bytes(proc.stdin.buf), dtype=np.int16)
        self.assertEqual(data.size, 2000)         # tot el tema, un sol cop
        self.assertTrue(proc.stdin.tancat)

    def test_loop_fa_voltes_sense_tall(self):
        sr = 1000
        doble = _Doble(np.full(2000, 1000, dtype=np.int16), sr,
                       loop=(0.1, 0.2))            # A=100, B=200 (100 mostres)
        proc = _FakeProc(5000)                     # ~25 voltes
        Visor._alimenta(doble, proc, 0.15, 0)      # comença a mig loop
        data = np.frombuffer(bytes(proc.stdin.buf), dtype=np.int16)

        # (1) Ha fet MOLTES voltes (més enllà de la primera passada)
        self.assertGreater(data.size, 2000)
        # (2) El cos del loop sona PLE (no hi ha buit): el valor màxim és ple
        self.assertEqual(int(data.max()), 1000)
        # (3) No hi ha CAP buit real: els zeros (micro-fade als extrems) estan
        #     aïllats, mai en ratxes → si hi hagués un tall, hi hauria un bloc
        #     llarg de zeros.
        self.assertLessEqual(_max_run_zeros(data), 2)

    def test_loop_degenerat_no_encalla(self):
        """Un loop de menys de 2 mostres es descarta i sona fins al final.

        És la xarxa del fil d'alimentació (`if b - a < 2: bucle = False`): sense
        ella, un loop marcat massa curt (o amb A i B al mateix instant) podria
        deixar la reproducció donant voltes infinitesimalment.
        """
        sr = 1000
        doble = _Doble(np.full(2000, 1000, dtype=np.int16), sr,
                       loop=(0.5, 0.5000))          # 0 mostres de loop
        proc = _FakeProc(50000)
        Visor._alimenta(doble, proc, 0.5, 0)
        data = np.frombuffer(bytes(proc.stdin.buf), dtype=np.int16)
        # Ha sonat DES de la posició fins al FINAL, sense cap volta: 0,5 s
        # (mostra 500) → 2,0 s (mostra 2000) = 1500 mostres exactes.
        self.assertEqual(data.size, 1500,
                         "ha de sonar fins al final, sense fer cap volta")

    def test_loop_que_acaba_a_la_durada(self):
        """Un loop amb B exactament a la durada fa voltes sense tall."""
        sr = 1000
        doble = _Doble(np.full(2000, 1000, dtype=np.int16), sr,
                       loop=(0.5, 2.0))             # B = final de l'àudio
        proc = _FakeProc(6000)
        Visor._alimenta(doble, proc, 0.5, 0)
        data = np.frombuffer(bytes(proc.stdin.buf), dtype=np.int16)
        self.assertGreater(data.size, 2000, "ha de fer més d'una volta")
        self.assertEqual(int(data.max()), 1000, "el cos del loop sona ple")
        self.assertLessEqual(_max_run_zeros(data), 2,
                             "sense blocs de silenci (no hi ha tall)")

    def test_loop_canvi_en_calell(self):
        # Si A/B canvien a mig flux, el feeder ho agafa a la volta següent.
        doble = _Doble(np.full(2000, 1000, dtype=np.int16), 1000,
                       loop=(0.1, 0.2))
        proc = _FakeProc(1200)
        doble.loop_a, doble.loop_b = 0.3, 0.4     # canvi (300..400) abans de res
        Visor._alimenta(doble, proc, 0.35, 0)
        data = np.frombuffer(bytes(proc.stdin.buf), dtype=np.int16)
        self.assertEqual(int(data.max()), 1000)   # segueix ple, sense tall

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_loop_copia.py
# ══════════════════════════════════════════════════════════════════════════
"""Loop A/B: doble-clic DINS la banda del loop (a dalt) → selecciona TOT el
que hi ha a dins (acords I seccions) i deixa el cursor al final del loop, a
punt per copiar (Ctrl+C) i enganxar (Ctrl+V).

També hi ha el menú de botó dret dins del loop (copiar/retallar/enganxar).
"""


ACORDS = "0.0,2.0,C\n2.0,4.5,Am\n4.5,7.0,F\n7.0,10.0,G\n10.0,20.0,C\n"
SECCIONS = ("inici_s,fi_s,durada_s,lletra,família,compas_ini,compas_fi\n"
            "0.0,5.0,5.0,A,A,1.1,5.1\n"
            "5.0,10.0,5.0,B,B,5.1,10.1\n"
            "10.0,20.0,10.0,C,C,10.1,20.1\n")


def _loop_copia___visor():
    td = tempfile.mkdtemp()
    wav = os.path.join(td, "tema.wav")
    out = os.path.join(td, "AUTOCHORDS_tema")
    os.makedirs(out)
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100 * 20)
    ca = os.path.join(out, "acords.csv")
    sa = os.path.join(out, "estructura_ABC.csv")
    with open(ca, "w", encoding="utf-8") as f:
        f.write(ACORDS)
    with open(sa, "w", encoding="utf-8") as f:
        f.write(SECCIONS)
    v = visor_mod.Visor(wav, ca, sa, bpm=120, bpb=4, tempo_fix=False)
    v.td, v.sortida = td, out
    return v


class _loop_copia___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = visor_mod.QApplication.instance() or visor_mod.QApplication([])

    def _x_de_temps(self, tl, t):
        return int(tl._x_offset + (float(t) - tl._view_left) * tl._pps)

    def _dobleclic(self, tl, t, y=2):
        ev = QMouseEvent(QEvent.MouseButtonDblClick,
                         QPointF(self._x_de_temps(tl, t), y),
                         Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        tl.mouseDoubleClickEvent(ev)
        return ev


class TestLoopDobleClic(_loop_copia___Base):
    def test_dobleclic_selecciona_tot_dins_el_loop(self):
        v = _loop_copia___visor()
        try:
            tl = v.timeline
            tl.resize(900, 300)
            v.loop_a, v.loop_b = 1.0, 9.0        # dins: A(0) NO · acords 2,4.5,7
            v._pinta_loop()
            self._dobleclic(tl, 5.0)             # a dalt, dins del loop
            self.assertEqual(tl.selected_keys(), {
                ("chord", 1), ("chord", 2), ("chord", 3), ("section", 1)})
            self.assertAlmostEqual(v.pos, 9.0, places=6)   # cursor al final
        finally:
            v.close()

    def test_dobleclic_fora_del_loop_no_selecciona(self):
        v = _loop_copia___visor()
        try:
            tl = v.timeline
            tl.resize(900, 300)
            v.loop_a, v.loop_b = 1.0, 4.0
            v._pinta_loop()
            tl.clear_selection()
            self._dobleclic(tl, 12.0)            # fora del loop
            self.assertEqual(tl.selected_keys(), set())
        finally:
            v.close()

    def test_dobleclic_sense_loop_no_fa_res(self):
        v = _loop_copia___visor()
        try:
            tl = v.timeline
            tl.resize(900, 300)
            v.loop_a = v.loop_b = None
            v._pinta_loop()
            tl.clear_selection()
            self._dobleclic(tl, 5.0)
            self.assertEqual(tl.selected_keys(), set())
        finally:
            v.close()

    def test_no_agafa_els_clips_de_la_frontera(self):
        """Un clip que comença EXACTAMENT a loop_b ja és FORA (semi-obert)."""
        v = _loop_copia___visor()
        try:
            v.loop_a, v.loop_b = 1.0, 10.0   # hi ha acord @10.0 i secció C @10.0
            self.assertEqual(v.selecciona_bloc_del_loop(), 4)
            keys = v.timeline.selected_keys()
            self.assertNotIn(("chord", 4), keys)      # acord @10.0 → fora
            self.assertNotIn(("section", 2), keys)    # secció C @10.0 → fora
            self.assertIn(("chord", 3), keys)         # acord @7.0 → dins
            self.assertIn(("section", 1), keys)       # secció B @5.0 → dins
        finally:
            v.close()

    def test_selecciona_bloc_del_loop_retorna_el_recompte(self):
        v = _loop_copia___visor()
        try:
            v.loop_a, v.loop_b = 1.0, 9.0
            self.assertEqual(v.selecciona_bloc_del_loop(), 4)
            self.assertEqual(v.loop_a, 1.0)      # el loop no es toca
        finally:
            v.close()


class TestLoopMenu(_loop_copia___Base):
    def test_menu_loop_te_les_accions(self):
        v = _loop_copia___visor()
        try:
            v.loop_a, v.loop_b = 1.0, 9.0
            v._pinta_loop()
            capt = {}
            orig = QMenu.exec_
            QMenu.exec_ = lambda self, pos, *a: capt.update(
                texts=[t.text() for t in self.actions() if not t.isSeparator()])
            try:
                v._on_loop_context_menu(None)
            finally:
                QMenu.exec_ = orig
            self.assertTrue(any("Copia" in t for t in capt["texts"]),
                            capt["texts"])
            self.assertTrue(any("Enganxa" in t for t in capt["texts"]),
                            capt["texts"])
        finally:
            v.close()

    def test_menu_copia_selecciona_i_deixa_cursor_al_final(self):
        v = _loop_copia___visor()
        try:
            v.loop_a, v.loop_b = 1.0, 9.0
            v._pinta_loop()
            textos = {}
            orig = QMenu.exec_

            def fake(self, pos, *a):
                textos["copia"] = next(
                    act for act in self.actions() if "Copia" in act.text())
                return textos["copia"]
            QMenu.exec_ = fake
            try:
                v._on_loop_context_menu(None)
            finally:
                QMenu.exec_ = orig
            self.assertTrue(v.timeline.has_clipboard())
            self.assertAlmostEqual(v.pos, 9.0, places=6)
        finally:
            v.close()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_model_gran.py
# ══════════════════════════════════════════════════════════════════════════
"""Validació — la VISTA amb models GRANS (robustesa, no rendiment exacte).

Un model amb centenars de clips s'ha de carregar, dibuixar i permetre-hi operar
(seek, ressalta de reproducció, zoom i nudge) sense petar ni degradar-se.
"""


DUR = 200.0


class _model_gran___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = visor_mod.QApplication.instance() or visor_mod.QApplication([])

    def _visor_gran(self, n_ac=200, n_sec=40, dur=DUR):
        td = tempfile.mkdtemp()
        wav = os.path.join(td, "tema.wav")
        out = os.path.join(td, "AUTOCHORDS_tema")
        os.makedirs(out)
        with wave.open(wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(b"\x00\x00" * int(44100 * dur))
        patrons = ["C", "G", "Am", "F"]
        ca = os.path.join(out, "acords.csv")
        with open(ca, "w", encoding="utf-8") as f:
            for k in range(n_ac):
                f.write(f"{k:.2f},{k + 1:.2f},{patrons[k % 4]}\n")
        sa = os.path.join(out, "estructura_ABC.csv")
        with open(sa, "w", encoding="utf-8") as f:
            f.write("inici_s,fi_s,durada_s,lletra,família,compas_ini,compas_fi\n")
            pas = dur / n_sec
            for k in range(n_sec):
                L = "ABCD"[k % 4]
                f.write(f"{k * pas:.2f},{(k + 1) * pas:.2f},{pas:.2f},{L},{L},1,1\n")
        v = visor_mod.Visor(wav, ca, sa, 120.0, 4, True)
        v.td, v.sortida = td, out
        return v


class TestModelGran(_model_gran___Base):
    def test_carrega_i_les_llistes_quadren(self):
        v = self._visor_gran(200, 40)
        self.assertEqual(len(v.acords), 200)
        self.assertEqual(len(v.timeline._chord_items), 200)
        self.assertEqual(len(v.seccions), 40)
        self.assertEqual(len(v.timeline._section_items), 40)
        self.assertEqual(v.llista_ac.count(), 200)
        self.assertEqual(v.llista_ab.count(), 40)
        v.close()

    def test_operacions_amb_model_gran(self):
        v = self._visor_gran(200, 40)
        # seek + ressalta de reproducció (recorre el model)
        v.timeline.set_position(123.0, emit=False)
        v._ressalta(123.0)
        # zoom i scroll
        v.timeline.zoom_to(0.0, 50.0)
        v.timeline.zoom_to(150.0, 200.0)
        # nudge d'un clip del mig
        v.timeline.select_clip("chord", 100)
        t0 = float(v.acords[100][0])
        v.timeline.keyPressEvent(
            QKeyEvent(QEvent.KeyPress, Qt.Key_Right, Qt.NoModifier))
        self.assertGreater(float(v.acords[100][0]), t0)
        # cobertura intacta
        self.assertAlmostEqual(float(v.acords[0][0]), 0.0, places=6)
        v.close()


def _model_gran_tearDownModule():
    try:
        import _qt_neteja
    except ImportError:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_panell_xifrat.py
# ══════════════════════════════════════════════════════════════════════════
"""Panell «Tipus d'acord» (`app/panell_xifrat.py`) — dock esquerra desacoplable.

Comportament acordat amb l'operador (mockup aprovat):
- `Arrel` i `Baix` = camps de **text lliure** (poden anar buits).
- La llista és **plana** (de menys a més complex) amb `tipus·alternatius` +
  els **graus** a sota (dades de `xifrat.TAULA_TIPUS`).
- **Clicar un tipus NOMÉS omple** la casella «Nom» de l'editor: mai aplica.
- **Sense arrel** → s'hi escriu només el tipus (`Maj7`) i l'usuari l'acaba.
- Botó **▶ Escoltar**: toca el tipus triat (piano elèctric sintetitzat:
  arpegi + bloc) via `escoltarDemandat` → `Visor.toca_notes`.
"""


_panell_xifrat___VIVES = []


def _panell_xifrat___wav(dur=5.0):
    td = tempfile.mkdtemp()
    ruta = os.path.join(td, "t.wav")
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * int(44100 * dur))
    return ruta


class _panell_xifrat___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = app_main.QApplication.instance() or app_main.QApplication([])

    def _finestra(self, amb_visor=True):
        w = app_main.Finestra()
        _panell_xifrat___VIVES.append(w)
        w.avisa_info = lambda *a, **k: None
        w.avisa = lambda *a, **k: None
        if amb_visor:
            wav = _panell_xifrat___wav()
            w.wav_edit.setText(wav)
            w._carrega_visor(wav)
        return w

    def tearDown(self):
        ws, _panell_xifrat___VIVES[:] = _panell_xifrat___VIVES[:], []
        for w in ws:
            w.dirty = False
        try:
            import _qt_neteja
        except ImportError:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import _qt_neteja
        _qt_neteja.tanca_i_destrueix(*ws)


class TestTaula(unittest.TestCase):
    def test_composa(self):
        for a, q, b, esperat in [("Ab", "Maj7", "Db", "AbMaj7/Db"),
                                 ("C", "-7b5", "", "C-7b5"),
                                 ("Ab", "6add9", "Db", "Ab6add9/Db"),
                                 ("", "Maj7", "", "Maj7"),
                                 ("", "m7b5", "", "-7b5"),
                                 ("C", "", "", "C"),
                                 ("F#", "7", "G", "F#7/G")]:
            self.assertEqual(xifrat.composa(a, q, b), esperat,
                             f"({a!r},{q!r},{b!r})")

    def test_la_taula_cobreix_tots_els_tipus(self):
        """Cada `kind` de `TIPUS` ha de sortir a la TAULA (com a qualitat o
        com a alternativa) → el panell no en pot deixar cap fora."""
        quals = {q for _e, q, _a, _g in xifrat.TAULA_TIPUS}
        alts = "·".join(a for _e, _q, a, _g in xifrat.TAULA_TIPUS)
        faltes = [t for t in xifrat.TIPUS if t not in quals and t not in alts]
        self.assertEqual(faltes, [], f"tipus sense fila al panell: {faltes}")

    def test_la_taula_te_ordena_i_dades_completes(self):
        self.assertGreaterEqual(len(xifrat.TAULA_TIPUS), 60)
        for etiqueta, qual, alts, graus in xifrat.TAULA_TIPUS:
            self.assertTrue(etiqueta, "etiqueta buida")
            self.assertTrue(graus, f"{etiqueta}: sense graus")
            # la qualitat canònica ha de ser coherent amb el tipus
            self.assertEqual(xifrat.normalitza_qualitat(qual), qual,
                             f"{etiqueta}: la qualitat no és canònica")


class TestPanell(_panell_xifrat___Base):
    def test_dock_a_l_esquerra_i_desacoplable(self):
        w = self._finestra(amb_visor=False)
        self.assertEqual(w.dock_xifrat.windowTitle(), "Tipus d'acord")
        self.assertIs(w.dock_xifrat.widget(), w.panell_xifrat)
        f = w.dock_xifrat.features()
        self.assertTrue(f & QDockWidget.DockWidgetFloatable, "desacoplable")
        self.assertTrue(f & QDockWidget.DockWidgetMovable, "moble")
        # menú Visualitza → acció de mostrar
        textos = [a.text() for m in w.menuBar().findChildren(QMenu)
                  for a in m.actions()]
        self.assertIn("Mostra els tipus d'acord", textos)
        self.assertTrue(w.dock_xifrat.isHidden(), "ha d'arrengar tancat")

    def test_llista_i_boto_escoltar(self):
        w = self._finestra(amb_visor=False)
        p = w.panell_xifrat
        self.assertEqual(p.llista.count(), len(xifrat.TAULA_TIPUS))
        self.assertTrue(p.b_escoltar.isEnabled(),
                        "el botó ▶ Escoltar ja ha de funcionar (e-piano)")

    def test_clicar_un_tipus_omple_la_casella_nom(self):
        w = self._finestra()
        p = w.panell_xifrat
        p.arrel.setText("Ab")
        p.baix.setText("Db")
        it = next(p.llista.item(i) for i in range(p.llista.count())
                  if p.llista.item(i).text() == "maj7")
        p._on_clic(it)
        self.assertEqual(p.previsio.text(), "AbMaj7/Db")
        self.assertEqual(w.visor_ref.ed_nom.text(), "AbMaj7/Db")
        # NO s'ha aplicat res al model (cal «Aplica»)
        self.assertNotIn("AbMaj7/Db",
                          [a[2][0] for a in w.visor_ref.acords])

    def test_sense_arrel_escriu_nomes_el_tipus(self):
        w = self._finestra()
        p = w.panell_xifrat
        it = next(p.llista.item(i) for i in range(p.llista.count())
                  if p.llista.item(i).text() == "maj7")
        p._on_clic(it)
        self.assertEqual(w.visor_ref.ed_nom.text(), "Maj7")

    def test_escoltar_emet_les_notes(self):
        """▶ Escoltar ha d'emetre les notes MIDI del tipus triat."""
        w = self._finestra(amb_visor=False)
        p = w.panell_xifrat
        p.arrel.setText("Ab")
        it = next(p.llista.item(i) for i in range(p.llista.count())
                  if p.llista.item(i).text() == "maj7")
        p._on_clic(it)
        caps = []
        p.escoltarDemandat.connect(lambda n, t: caps.append(n))
        p._escolta()
        self.assertEqual(caps, [[56, 60, 63, 67]])   # Ab3 C4 Eb4 G4

    def test_escoltar_sense_arrel_avisa(self):
        w = self._finestra(amb_visor=False)
        p = w.panell_xifrat
        avisos = []
        p.avis.connect(lambda t: avisos.append(t))
        p._escolta()
        self.assertTrue(avisos, "sense arrel ha d'avisar")

    def test_toca_notes_usa_el_motor(self):
        """`Visor.toca_notes` ha d'usar el motor d'àudio (aquí, simulat)."""
        w = self._finestra()
        vr = w.visor_ref
        escrits = []

        class _MotorFals:
            def __init__(self):
                self.stdin = self
                self.tancat = False
            def write(self, dades):
                escrits.append(dades)
                return len(dades)
            def close(self):
                self.tancat = True
            def poll(self):
                return 0
            def atura(self):
                pass

        motor = _MotorFals()
        # patregem tria_player (per SO) i el motor → no sona res, però es
        # verifica tot el camí: notes → PCM → motor → escriptura + tancament
        from unittest.mock import patch
        with patch.object(vr, "_tria_player", return_value=("paplay", [])), \
                patch.object(audio_out, "crea_motor", return_value=motor):
            self.assertTrue(vr.toca_notes([48, 52, 55, 59]))
            for th in list(getattr(vr, "_escoltes_fils", [])):
                th.join(10)                 # la síntesi va en un fil
        self.assertTrue(escrits, "ha d'escriure el PCM al motor")
        self.assertGreater(len(escrits[0]), 10000, "PCM massa curt")
        self.assertTrue(motor.tancat, "ha de tancar stdin (el motor acaba sol)")

    def test_toca_notes_sense_notes(self):
        w = self._finestra()
        self.assertFalse(w.visor_ref.toca_notes([]))

    def test_sense_visor_avisa_i_no_peta(self):
        w = self._finestra(amb_visor=False)
        p = w.panell_xifrat
        it = next(p.llista.item(i) for i in range(p.llista.count())
                  if p.llista.item(i).text() == "m7b5")
        p._on_clic(it)          # no ha de petar (avisa per la caixa d'info)


def _panell_xifrat_tearDownModule():
    try:
        import _qt_neteja
    except ImportError:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_theme.py
# ══════════════════════════════════════════════════════════════════════════
"""Coherència del tema (`app/theme.py`).

El tema és la font dels colors de la UI i de la distinció visual per carril
(regla d'or #11: cada família —acords, estructura i BPM/compàs— ha de ser
reconeixible pel seu color/carril). Un color mal escrit (#f3f4f6 amb 5 dígits,
una coma, un `None`…) no peta enlloc: simplement es pinta mal o cau a un valor
per defecte, i ningú no se n'adona. Aquest guard ho atura (auditoria
18-10-2026).
"""


_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _colors():
    return {k: v for k, v in vars(theme).items()
            if k.isupper() and isinstance(v, str) and v.startswith("#")}


class TestTema(unittest.TestCase):

    def test_tots_els_colors_son_hex_de_6_digits(self):
        colors = _colors()
        self.assertGreater(len(colors), 30, "el tema hauria de tindre colors")
        for nom, val in colors.items():
            self.assertRegex(val, _HEX, f"{nom} = {val!r}")

    def test_les_paletes_son_valides_i_sense_repetits(self):
        paletes = {k: v for k, v in vars(theme).items()
                   if k.isupper() and isinstance(v, (tuple, list))
                   and v and all(isinstance(x, str) and x.startswith("#")
                                 for x in v)}
        self.assertTrue(paletes, "hi hauria d'haver alguna paleta")
        for nom, pal in paletes.items():
            for c in pal:
                self.assertRegex(c, _HEX, f"{nom}: {c!r}")
            self.assertEqual(len(set(pal)), len(pal),
                             f"{nom}: colors repetits dins la paleta")

    def test_el_llegat_de_seccio_te_varios_nivells(self):
        """`SECTION_FILLS` distingeix les lletres de secció (A, B, C…)."""
        self.assertGreaterEqual(len(theme.SECTION_FILLS), 3)

    def test_els_colors_dels_tres_carrils_son_distints(self):
        """Cada família ha de tindre un color propi (regla #11)."""
        self.assertNotEqual(theme.TL_LANE_BG_A, theme.TL_LANE_BG_B)
        # Les paletes de secció no poden coincidir amb el fons del carril.
        self.assertNotIn(theme.TL_LANE_BG_A, theme.SECTION_FILLS)

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_timeline_items.py
# ══════════════════════════════════════════════════════════════════════════
"""Zones dels clips del timeline (`ChordItem` / `SectionItem`).

`_zone_at(x)` és el hit-test del gest: decideix si l'arrossegament mou una
**vora** o el **cos** del clip. Fins ara els tests posaven `_drag_mode` a mà i
la funció no s'exercitava mai directament (auditoria 18-10-2026).

A més es comprova la **paritat d'affordances** (regla #11): els dos tipus han de
tindre la mateixa amplada de nansa i els mateixos llindars.
"""


_timeline_items__ACORDS = "0.0,2.0,C\n2.0,5.0,Am\n5.0,10.0,G\n"
_timeline_items__SECCIONS = ("inici_s,fi_s,durada_s,lletra,família,compas_ini,compas_fi\n"
            "0.0,5.0,5.0,A,A,1.1,3.1\n"
            "5.0,10.0,5.0,B,B,3.1,5.1\n")


def _timeline_items___visor():
    td = tempfile.mkdtemp()
    wav = os.path.join(td, "t.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100 * 10)
    out = os.path.join(td, "AUTOCHORDS_t")
    os.makedirs(out)
    ca = os.path.join(out, "acords.csv")
    sa = os.path.join(out, "estructura_ABC.csv")
    with open(ca, "w", encoding="utf-8") as f:
        f.write("inici_s,fi_s,acord\n" + _timeline_items__ACORDS)
    with open(sa, "w", encoding="utf-8") as f:
        f.write(_timeline_items__SECCIONS)
    v = visor_mod.Visor(wav, ca, sa, bpm=120, bpb=4, tempo_fix=True)
    v.td, v.sortida = td, out
    return v


class _timeline_items___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = visor_mod.QApplication.instance() or visor_mod.QApplication([])


class TestZonesDelsClips(_timeline_items___Base):

    def _items(self):
        v = _timeline_items___visor()
        self.addCleanup(v.close)
        return v.timeline._chord_items[0], v.timeline._section_items[0]

    def test_les_zones_de_les_vores_i_del_cos(self):
        for it in self._items():
            lx, rx = it._x_left(), it._x_right()
            c = timeline_items.ChordItem
            self.assertEqual(it._zone_at(lx - 5), c.ZONE_NONE, "fora a l'esquerra")
            self.assertEqual(it._zone_at(rx + 5), c.ZONE_NONE, "fora a la dreta")
            self.assertEqual(it._zone_at(lx + 1), c.ZONE_LEFT)
            self.assertEqual(it._zone_at(rx - 1), c.ZONE_RIGHT)
            self.assertEqual(it._zone_at((lx + rx) / 2.0), c.ZONE_BODY)

    def test_paritat_d_affordances_entre_els_dos_tipus(self):
        """Regla #11: mateixa amplada de nansa i mateixos codis de zona."""
        ch, se = timeline_items.ChordItem, timeline_items.SectionItem
        self.assertEqual(ch.HANDLE_W, se.HANDLE_W,
                         "l'amplada de la nansa ha de ser la mateixa")
        self.assertEqual(ch.ZONE_NONE, se.ZONE_NONE)
        self.assertEqual(ch.ZONE_LEFT, se.ZONE_LEFT)
        self.assertEqual(ch.ZONE_BODY, se.ZONE_BODY)
        self.assertEqual(ch.ZONE_RIGHT, se.ZONE_RIGHT)

    def test_el_llindar_es_exactament_la_nansa(self):
        """La nansa ocupa NOMÉS `HANDLE_W` px (ni un més)."""
        ch, _se = self._items()
        lx = ch._x_left()
        self.assertEqual(ch._zone_at(lx + ch.HANDLE_W), ch.ZONE_LEFT)
        self.assertEqual(ch._zone_at(lx + ch.HANDLE_W + 0.5), ch.ZONE_BODY)

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_timeline_layers.py
# ══════════════════════════════════════════════════════════════════════════
"""Proves de les CAPES del timeline (`app/timeline_layers.py`).

La suite exercitava les capes sobretot pel **paint** («no peta») i a través del
`TimelineView`. Però `TempoLayer._zona()` és el **cor del gest** de la pista de
BPM/compàs: decideix si l'arrossegament mou una **vora** o el **punt de canvi**
(i, amb ell, què passa amb els veïns). No tenia cap prova pròpia (auditoria
18-10-2026).
"""


TRAMS = [(0.0, 5.0, 120.0, 4, 4), (5.0, 10.0, 90.0, 3, 4),
         (10.0, 20.0, 100.0, 4, 4)]


class _timeline_layers___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])


class TestGraficBpm(_timeline_layers___Base):
    """La gràfica és només vista: esglaons i etiquetes en la unitat del tram."""

    def _trams(self):
        from app.mapa_tempo import TramMapa
        return [
            TramMapa(0.0, 5.0, 120.0, "normal", "4/4",
                     beat_unit="negra"),
            TramMapa(5.0, 10.0, 135.0, "normal", "6/8",
                     beat_unit="negra_punt"),
        ]

    def test_esglaons_i_etiquetes_amb_unitat(self):
        g = GraficBpm()
        trams = self._trams()
        g.set_mapa(trams, "negra")
        self.assertEqual(g._segments(), [(0.0, 5.0, 120.0),
                                         (5.0, 10.0, 135.0)])
        self.assertEqual(g._etiqueta(trams[0]), "120 BPM · Negra")
        self.assertEqual(g._etiqueta(trams[1]), "135 BPM · Negra amb punt")

    def test_tuples_antics_tambe_funcionen(self):
        g = GraficBpm()
        g.set_mapa([(0.0, 2.0, 100.0, 4, 4, "", 1, "negra")])
        self.assertEqual(g._segments(), [(0.0, 2.0, 100.0)])
        self.assertEqual(g._etiqueta(g._trams[0]), "100 BPM · Negra")

    def test_clic_al_marge_esquerre_amb_zoom_va_a_left(self):
        g = GraficBpm()
        g.resize(200, GraficBpm.ALTURA)
        g.set_view(50.0, 60.0)
        self.assertAlmostEqual(g._temps_de_x(0.0), 50.0)
        self.assertAlmostEqual(g._temps_de_x(5.0), 50.0)
        self.assertAlmostEqual(g._temps_de_x(200.0), 60.0)

    def test_x_alineada_amb_el_rang_visible(self):
        g = GraficBpm()
        g.resize(200, GraficBpm.ALTURA)
        g.set_view(0.0, 10.0)
        self.assertAlmostEqual(g._x_de(0.0), 12.0)
        self.assertAlmostEqual(g._x_de(10.0), 188.0)
        self.assertAlmostEqual(g._temps_de_x(12.0), 0.0)
        self.assertAlmostEqual(g._temps_de_x(188.0), 10.0)


class TestTempoLayerZones(_timeline_layers___Base):
    """`_zona(x)` -> (índex, zona) amb zona ∈ {ini, fi, cos, None}."""

    def _capa(self, actiu=True):
        capa = L.TempoLayer(20, 60.0, 0.0, 0.0, 20.0)
        capa.set_mapa(tm.TempoMap(TRAMS), actiu)
        return capa

    def test_vores_i_cos_de_cada_bloc(self):
        capa = self._capa()
        # tram 0 [0,5) -> x 0..300 ; tram 1 [5,10) -> 300..600 ; 2 [10,20) -> 600..1200
        self.assertIn(capa._zona(301.0), [(0, "fi"), (1, "ini")])
        self.assertEqual(capa._zona(603.0), (2, "ini"))
        self.assertEqual(capa._zona(450.0), (1, "cos"))
        self.assertEqual(capa._zona(700.0), (2, "cos"))

    def test_la_nansa_te_8_px_de_marge(self):
        capa = self._capa()
        self.assertEqual(capa._zona(300.0 - 7.0), (0, "fi"))
        self.assertEqual(capa._zona(300.0 + 7.0)[1], "ini")
        self.assertEqual(capa._zona(300.0 - 9.0), (0, "cos"))
        self.assertEqual(capa._zona(300.0 + 9.0), (1, "cos"))

    def test_els_extrems_no_tenen_vora_draggable(self):
        capa = self._capa()
        self.assertEqual(capa._zona(1.0), (0, "cos"))
        self.assertEqual(capa._zona(1199.0), (2, "cos"))
        self.assertFalse(capa._pot_moure(0))
        self.assertTrue(capa._pot_moure(1))
        self.assertFalse(capa._pot_moure(2))

    def test_fora_del_mapa(self):
        capa = self._capa()
        self.assertEqual(capa._zona(-500.0), (-1, None))

    def test_sense_mapa_ni_activa_no_hi_ha_zones(self):
        capa = self._capa(actiu=False)
        self.assertEqual(capa._zona(450.0), (-1, None))
        buida = L.TempoLayer(20, 60.0, 0.0, 0.0, 20.0)   # sense mapa
        self.assertEqual(buida._zona(450.0), (-1, None))

    def test_cursor_de_zona_com_les_altres_pistes(self):
        """Paritat #11: ↔ a les vores, mà oberta al cos, fletxa al buit."""
        capa = self._capa()
        self.assertEqual(capa._cursor_de_zona("ini"), Qt.SizeHorCursor)
        self.assertEqual(capa._cursor_de_zona("fi"), Qt.SizeHorCursor)
        self.assertEqual(capa._cursor_de_zona("cos"), Qt.OpenHandCursor)
        self.assertEqual(capa._cursor_de_zona(None), Qt.ArrowCursor)
        self.assertEqual(capa._zona(450.0)[1], "cos")


class TestTempoLayerSeleccio(_timeline_layers___Base):

    def test_select_deselecciona(self):
        capa = L.TempoLayer(20, 60.0, 0.0, 0.0, 20.0)
        capa.set_mapa(tm.TempoMap(TRAMS), True)
        self.assertEqual(capa._sel, -1)
        capa.select(1)
        self.assertEqual(capa._sel, 1)
        capa.deselecciona()
        self.assertEqual(capa._sel, -1)


class _Ev:
    """Esdeveniment de ratolí mínim per a `mousePressEvent` (sense Qt real)."""

    def __init__(self, x, boto=Qt.LeftButton):
        self._x, self._boto, self.acceptat = x, boto, False

    def pos(self):
        return QPointF(self._x, 0.0)

    def button(self):
        return self._boto

    def accept(self):
        self.acceptat = True


class TestTempoLayerBotoDret(_timeline_layers___Base):
    """Paritat amb els clips (regla #11): botó dret = SELECCIONAR + menú.

    Sense això, el menú de ③ obria el mateix joc d'accions que ④/⑤ però
    Copia/Retalla no tindrien res seleccionat (report de l'operador, 19-10-2026).
    """

    def _capa(self):
        capa = L.TempoLayer(20, 60.0, 0.0, 0.0, 20.0)
        capa.set_mapa(tm.TempoMap(TRAMS), True)
        return capa

    def test_el_boto_dret_selecciona_el_tram(self):
        capa = self._capa()
        sel, menu = [], []
        capa.tramSelected.connect(sel.append)
        capa.menuRequested.connect(lambda i, t: menu.append((i, t)))
        ev = _Ev(450.0, Qt.RightButton)          # cos del tram 1
        capa.mousePressEvent(ev)
        self.assertEqual(sel, [1], "el botó dret ha de seleccionar el tram")
        self.assertEqual(menu[0][0], 1)
        self.assertTrue(ev.acceptat)

    def test_el_boto_dret_al_buit_emet_minus_1(self):
        """Fora de tot tram: -1 (el timeline l'ignora i no toca la selecció)."""
        capa = self._capa()
        sel = []
        capa.tramSelected.connect(sel.append)
        capa.mousePressEvent(_Ev(-500.0, Qt.RightButton))
        self.assertEqual(sel, [-1])

class TestParteixALoop(unittest.TestCase):
    """«Parteix a la selecció A–B» als TRES carrils (regla d'or #11).

    És el «parteix aquí» als DOS punts alhora: cada frontera del loop (A i B)
    que caiga dins del clip seleccionat hi deixa un tall nou (2 o 3 trossos amb
    el mateix nom) i el tros d'A a B queda seleccionat; un sol desfer.
    """

    def setUp(self):
        self._app = QApplication.instance() or QApplication([])
        self.td = tempfile.mkdtemp()
        # Nom ÚNIC: si es diu «tema.wav», `tria_wav` pot reutilitzar un
        # projecte recent amb eixe nom i contaminar el test.
        self.wav = os.path.join(self.td, f"tema_{uuid.uuid4().hex[:8]}.wav")
        with wave.open(self.wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(b"\x00\x00" * 44100 * 20)     # 20 s
        self.w = Finestra()
        acproj = os.path.join(self.td, "P1.acproj")
        with patch.object(QFileDialog, "getOpenFileName",
                          return_value=(self.wav, "")), \
                patch.object(QFileDialog, "getSaveFileName",
                             return_value=(acproj, "")):
            self.w.tria_wav()
        self.vr = self.w.visor_ref
        # model de prova: 3 clips per carril (0–4, 4–8, 8–20)
        C = pipeline.Clip
        self.vr.acords = [C(0.0, 4.0, ("C", "0")), C(4.0, 8.0, ("G", "4")),
                          C(8.0, 20.0, ("Am", "8"))]
        self.vr.seccions = [(0.0, 4.0, "A", "A"), (4.0, 8.0, "B", "B"),
                            (8.0, 20.0, "A", "A")]
        self.vr.tempo_trams = [(0.0, 4.0, 120.0, 4, 4),
                               (4.0, 8.0, 120.0, 4, 4),
                               (8.0, 20.0, 120.0, 4, 4)]
        self.vr._refresca_tempo_map()
        self.vr.timeline.set_data(self.vr.acords, self.vr.seccions)
        self.vr._undo_init()          # la base del desfer és el model de prova
        self.vr._undo_touch_base()
        self.avisos = []
        self.vr.avis_editor = lambda text: self.avisos.append(text)
        self.vr.loop_a, self.vr.loop_b = 5.0, 6.0

    def tearDown(self):
        self.w.close()
        shutil.rmtree(self.td, ignore_errors=True)

    def test_acord_es_parteix_a_A_i_B(self):
        vr = self.vr
        self.assertTrue(vr.parteix_a_loop("chord", 1))   # G 4–8 → 4–5|5–6|6–8
        self.assertEqual(len(vr.acords), 5)
        self.assertEqual([round(c.ini, 3) for c in vr.acords],
                         [0.0, 4.0, 5.0, 6.0, 8.0])
        self.assertEqual([c.nom for c in vr.acords[1:4]], ["G", "G", "G"])
        # el tros d'A a B queda seleccionat
        self.assertEqual(vr.clips_seleccionats(), {("chord", 2)})
        vr.undo()
        self.assertEqual(len(vr.acords), 3)
        self.assertEqual([round(c.ini, 3) for c in vr.acords], [0.0, 4.0, 8.0])

    def test_seccio_es_parteix_a_A_i_B(self):
        vr = self.vr
        vr.loop_a, vr.loop_b = 4.5, 7.25
        self.assertTrue(vr.parteix_a_loop("section", 1))
        self.assertEqual([(round(s[0], 3), round(s[1], 3)) for s in vr.seccions],
                         [(0.0, 4.0), (4.0, 4.5), (4.5, 7.25), (7.25, 8.0),
                          (8.0, 20.0)])
        self.assertEqual(vr.seccions[2][2], "B")
        vr.undo()
        self.assertEqual(len(vr.seccions), 3)

    def test_tram_de_tempo_es_parteix_a_A_i_B(self):
        vr = self.vr
        # 240 BPM 4/4 → un compàs cada segon: 5.0 i 6.0 SÍ que són línies.
        vr.tempo_trams = [(0.0, 4.0, 240.0, 4, 4), (4.0, 8.0, 240.0, 4, 4),
                          (8.0, 20.0, 240.0, 4, 4)]
        vr._refresca_tempo_map()
        vr.loop_a, vr.loop_b = 5.0, 6.0
        self.assertTrue(vr.parteix_a_loop("tempo", 1))
        self.assertEqual([round(t[0], 3) for t in vr.tempo_trams],
                         [0.0, 4.0, 5.0, 6.0, 8.0])
        vr.undo()
        self.assertEqual(len(vr.tempo_trams), 3)

    def test_tempo_A_i_B_dins_de_dos_beats_qm_deixen_tres_talls(self):
        """A i B dins d'un mateix beat QM: el clip curt és vàlid per QM."""
        vr = self.vr
        # Compàs 1/16 a 150 BPM (0,1 s): 4–4,9 (N=9), 4,9–5,1 (N=2) i
        # 5,1–8 (N=29) tenen N enter (contracte §13.4).
        vr.tempo_trams[1] = (4.0, 8.0, 150.0, 1, 16)
        vr._refresca_tempo_map()
        vr.loop_a, vr.loop_b = 4.9, 5.1
        vr.set_snap(divisio="qm_beats")
        # Polsos reals del tram 1/16 a 150 BPM (0,1 s), no només A/B.
        beats = [round(4.0 + i * 0.1, 6) for i in range(41)]
        vr.set_snap_beats([0.0] + beats + [12.0, 20.0])
        self.assertTrue(vr.parteix_a_loop("tempo", 1))
        self.assertEqual([round(t[0], 3) for t in vr.tempo_trams],
                         [0.0, 4.0, 4.9, 5.1, 8.0])

    def test_nomes_una_frontera_dins(self):
        """Si només A cau dins del clip, es parteix només allà."""
        vr = self.vr
        vr.loop_a, vr.loop_b = 5.0, 9.5         # B cau a l'Am (8–20)
        self.assertTrue(vr.parteix_a_loop("chord", 1))
        self.assertEqual(len(vr.acords), 4)
        self.assertEqual([round(c.ini, 3) for c in vr.acords],
                         [0.0, 4.0, 5.0, 8.0])

    def test_cap_frontera_dins_no_fa_res(self):
        vr = self.vr
        vr.loop_a, vr.loop_b = 1.0, 2.0         # tot dins del primer acord
        self.assertFalse(vr.parteix_a_loop("chord", 1))
        self.assertEqual(len(vr.acords), 3)
        self.assertIn("no hi ha res a partir", self.avisos[0])

    def test_sense_loop_no_fa_res(self):
        vr = self.vr
        vr.loop_a = vr.loop_b = None
        self.assertFalse(vr.parteix_a_loop("chord", 1))
        self.assertEqual(len(vr.acords), 3)
        self.assertEqual(len(self.avisos), 1)

    def test_vores_exactes_no_tallen(self):
        """A o B coincidents amb la vora del clip no són cap tall."""
        vr = self.vr
        vr.loop_a, vr.loop_b = 4.0, 8.0         # = vores del G
        self.assertFalse(vr.parteix_a_loop("chord", 1))
        self.assertEqual(len(vr.acords), 3)

    def test_el_despatx_unic_hi_arriba(self):
        vr = self.vr
        self.assertTrue(vr.executa_edicio("parteix_loop", "chord", 1))
        self.assertEqual(len(vr.acords), 5)

    def test_el_menu_ho_ofereix_als_tres_carrils(self):
        vr = self.vr
        for kind in ("chord", "section", "tempo"):
            menu = vr._menu_contextual(kind, 1, 0.0)
            acts = [a for a in menu.actions() if a.data() == "parteix_loop"]
            self.assertEqual(len(acts), 1, kind)
            self.assertTrue(acts[0].isEnabled(), kind)
            self.assertIn("5.00–6.00s", acts[0].text())

    def test_el_menu_el_desactiva_sense_loop(self):
        vr = self.vr
        vr.loop_a = vr.loop_b = None
        menu = vr._menu_contextual("chord", 1, 0.0)
        act = next(a for a in menu.actions() if a.data() == "parteix_loop")
        self.assertFalse(act.isEnabled())
        self.assertNotIn("s)", act.text())      # sense valors A–B


class TestTempoLayerCursorAlClic(_timeline_layers___Base):
    """Paritat amb els clips: clic a un bloc de ③ → cursor al SEU INICI.

    Abans, clicar un bloc de BPM/compàs només el seleccionava: el cursor es
    quedava on era i el bloc quedava «seleccionat sense cursor», a diferència
    dels clips d'acords/seccions (report de l'operador, 20-10-2026).
    """

    def _capa(self):
        capa = L.TempoLayer(20, 60.0, 0.0, 0.0, 20.0)
        capa.set_mapa(tm.TempoMap(TRAMS), True)
        return capa

    def _clic(self, capa, x):
        capa.mousePressEvent(_Ev(x, Qt.LeftButton))
        capa.mouseReleaseEvent(_Ev(x, Qt.LeftButton))

    def test_clic_emet_linici_del_bloc(self):
        capa = self._capa()
        destins = []
        capa.tramCursorRequested.connect(destins.append)
        self._clic(capa, 450.0)          # cos del tram 1 (5–10 s a 60 px/s)
        self.assertEqual(destins, [5.0])

    def test_clic_al_primer_bloc_dona_zero(self):
        capa = self._capa()
        destins = []
        capa.tramCursorRequested.connect(destins.append)
        self._clic(capa, 60.0)           # dins del tram 0 (0–5 s)
        self.assertEqual(destins, [0.0])

    def test_arrossegar_no_mou_el_cursor(self):
        """Si hi ha arrossegada (canvi de frontera), NO s'ha de moure el cursor."""
        capa = self._capa()
        destins = []
        capa.tramCursorRequested.connect(destins.append)
        capa.mousePressEvent(_Ev(450.0, Qt.LeftButton))   # cos del tram 1
        capa._t_guia = 4.6                                # simulació d'arrossegada
        capa.mouseReleaseEvent(_Ev(426.0, Qt.LeftButton))
        self.assertEqual(destins, [])

    def test_boto_dret_no_mou_el_cursor(self):
        capa = self._capa()
        destins = []
        capa.tramCursorRequested.connect(destins.append)
        capa.mousePressEvent(_Ev(450.0, Qt.RightButton))
        capa.mouseReleaseEvent(_Ev(450.0, Qt.RightButton))
        self.assertEqual(destins, [])

    def test_el_timeline_hi_posa_el_cursor(self):
        """El handler del timeline deixa el cursor exactament a l'inici."""
        w = self._w_amb_timeline()
        tl = w.visor_ref.timeline
        tl.set_position(0.0, emit=False, snap=False)
        tl._on_tempo_cursor(7.25)        # frontera LLIURE (no cau a la graella)
        self.assertAlmostEqual(tl.get_position(), 7.25, places=6)

    def _w_amb_timeline(self):
        if getattr(self, "_w_cache", None) is not None:
            return self._w_cache
        import tempfile, wave
        from app.main import Finestra
        td = tempfile.mkdtemp()
        wav = os.path.join(td, "tema.wav")
        with wave.open(wav, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(44100)
            f.writeframes(b"\x00\x00" * 44100 * 10)     # 10 s
        w = Finestra()
        with patch.object(QFileDialog, "getOpenFileName",
                          return_value=(wav, "")), \
                patch.object(QFileDialog, "getSaveFileName",
                             return_value=(os.path.join(td, "P1.acproj"), "")):
            w.tria_wav()
        self.addCleanup(w.close)
        self.addCleanup(shutil.rmtree, td, True)
        self._w_cache = w
        return w


# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_timeline_loop.py
# ══════════════════════════════════════════════════════════════════════════
"""Tests de la manipulació del loop A/B (lògica pura `loop_after_drag`).

Ara el loop es pot moure/canviar inici/fi des del regle; aquesta és la part de
càlcul (límits dins la cançó, A<B, i 'move' que manté la durada).
"""


class TestLoopAfterDrag(unittest.TestCase):
    A, B, DUR = 4.0, 10.0, 100.0

    def test_move_mante_durada_i_desplaca(self):
        # t0=5 (grab), t=8 → delta +3
        a, b = loop_after_drag("move", 8.0, 5.0, self.A, self.B, self.DUR)
        self.assertAlmostEqual(a, 7.0)
        self.assertAlmostEqual(b, 13.0)
        self.assertAlmostEqual(b - a, self.B - self.A)

    def test_move_limitat_a_l_inici(self):
        a, b = loop_after_drag("move", -50.0, 5.0, self.A, self.B, self.DUR)
        self.assertAlmostEqual(a, 0.0)
        self.assertAlmostEqual(b, self.B - self.A)

    def test_move_limitat_al_final(self):
        a, b = loop_after_drag("move", 999.0, 5.0, self.A, self.B, self.DUR)
        self.assertAlmostEqual(b, self.DUR)
        self.assertAlmostEqual(a, self.DUR - (self.B - self.A))

    def test_resize_a(self):
        a, b = loop_after_drag("a", 2.0, 0.0, self.A, self.B, self.DUR)
        self.assertAlmostEqual(a, 2.0)
        self.assertAlmostEqual(b, self.B)         # B no canvia

    def test_resize_a_no_passa_de_b(self):
        a, b = loop_after_drag("a", 50.0, 0.0, self.A, self.B, self.DUR)
        self.assertLess(a, b)
        self.assertAlmostEqual(b, self.B)
        self.assertAlmostEqual(b - a, 0.05, places=6)

    def test_resize_a_no_negatiu(self):
        a, _b = loop_after_drag("a", -5.0, 0.0, self.A, self.B, self.DUR)
        self.assertAlmostEqual(a, 0.0)

    def test_resize_b(self):
        a, b = loop_after_drag("b", 20.0, 0.0, self.A, self.B, self.DUR)
        self.assertAlmostEqual(a, self.A)         # A no canvia
        self.assertAlmostEqual(b, 20.0)

    def test_resize_b_no_passa_de_durada(self):
        _a, b = loop_after_drag("b", 999.0, 0.0, self.A, self.B, self.DUR)
        self.assertAlmostEqual(b, self.DUR)

    def test_resize_b_no_travessa_a(self):
        a, b = loop_after_drag("b", 0.0, 0.0, self.A, self.B, self.DUR)
        self.assertGreater(b, a)
        self.assertAlmostEqual(b - a, 0.05, places=6)

    def test_mode_desconegut_no_canvia(self):
        self.assertEqual(loop_after_drag("", 1.0, 0.0, self.A, self.B, self.DUR),
                         (self.A, self.B))

    def test_tolerancia_positiva(self):
        self.assertGreater(LOOP_GRAB_PX, 0)


class TestInteraccioRegle(unittest.TestCase):
    """Arrossegar de debò al regle (vores i cos) modifica el loop A/B."""

    def setUp(self):
        if not os.environ.get("DISPLAY") and not os.environ.get("QT_QPA_PLATFORM"):
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt5.QtWidgets import QApplication
        self._qapp = QApplication.instance() or QApplication([])
        import numpy as np
        from app.timeline import TimelineView
        audio = {"durada": 60.0, "sr": 44100, "canals": 2,
                 "mono": np.zeros(2000, dtype=np.int16)}
        self.tl = TimelineView(audio, [], [], 120.0, 4, True)
        self.tl.resize(800, 400)
        self.tl.set_loop(10.0, 20.0)

    def _pt(self, t, y=10.0):
        from PyQt5.QtCore import QPointF
        return QPointF(self.tl.mapFromScene(QPointF(self.tl._loop_px(t), y)))

    def _ev(self, tipus, t, boto=None, botons=None):
        from PyQt5.QtGui import QMouseEvent
        from PyQt5.QtCore import Qt
        boto = Qt.LeftButton if boto is None else boto
        botons = Qt.LeftButton if botons is None else botons
        return QMouseEvent(tipus, self._pt(t), boto, botons, Qt.NoModifier)

    def test_hit_test(self):
        tl = self.tl
        self.assertEqual(tl._loop_mode_at(tl._loop_px(10.0)), "a")
        self.assertEqual(tl._loop_mode_at(tl._loop_px(20.0)), "b")
        self.assertEqual(tl._loop_mode_at(tl._loop_px(15.0)), "move")
        self.assertIsNone(tl._loop_mode_at(tl._loop_px(40.0)))

    def test_arrossegar_el_cos_mou_el_loop(self):
        from PyQt5.QtCore import QEvent, Qt
        tl = self.tl
        a0, b0 = tl._loop_a, tl._loop_b
        tl.mousePressEvent(self._ev(QEvent.MouseButtonPress, 15.0))
        tl.mouseMoveEvent(self._ev(QEvent.MouseMove, 19.0, Qt.NoButton,
                                   Qt.LeftButton))
        tl.mouseReleaseEvent(self._ev(QEvent.MouseButtonRelease, 19.0,
                                      Qt.LeftButton, Qt.NoButton))
        self.assertGreater(tl._loop_a, a0)                       # s'ha mogut
        self.assertAlmostEqual(tl._loop_b - tl._loop_a, b0 - a0, places=6)

    def test_arrossegar_la_vora_b_redimensiona(self):
        from PyQt5.QtCore import QEvent, Qt
        tl = self.tl
        a0 = tl._loop_a
        tl.mousePressEvent(self._ev(QEvent.MouseButtonPress, 20.0))
        tl.mouseMoveEvent(self._ev(QEvent.MouseMove, 23.0, Qt.NoButton,
                                   Qt.LeftButton))
        tl.mouseReleaseEvent(self._ev(QEvent.MouseButtonRelease, 23.0,
                                      Qt.LeftButton, Qt.NoButton))
        self.assertAlmostEqual(tl._loop_a, a0, places=6)         # A no canvia
        self.assertGreater(tl._loop_b, 20.0)                     # B s'ha mogut


class TestArrossegaMarcadorsTimeline(unittest.TestCase):
    """Drag dels marcadors humans des de la franja de davall els carrils."""

    def setUp(self):
        if not os.environ.get("DISPLAY") and not os.environ.get("QT_QPA_PLATFORM"):
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
        self._qapp = QApplication.instance() or QApplication([])
        from app.timeline import TimelineView
        audio = {"durada": 60.0, "sr": 44100, "canals": 1,
                 "mono": np.zeros(2000, dtype=np.int16)}
        self.tl = TimelineView(audio, [], [], 120.0, 4, True)
        self.tl.resize(800, 400)
        self.tl.set_snap(False)
        self.tl.set_marcadors([(1.0, "seccio"), (6.0, "inici_analisi")])
        self.moguts = []
        self.tl.markerMoved.connect(
            lambda a, b: self.moguts.append((a, b)))

    def tearDown(self):
        self.tl.close()

    def _punt(self, t, y=None):
        from PyQt5.QtCore import QPointF
        from app.timeline_base import MARCADOR_GRAB_TOP
        y = MARCADOR_GRAB_TOP + 5 if y is None else y
        return self.tl.mapFromScene(
            QPointF(self.tl._temps_a_x(t), y))

    def _ev(self, tipus, t, y=None, boto=Qt.LeftButton,
            botons=Qt.LeftButton):
        from PyQt5.QtCore import QPointF
        from PyQt5.QtGui import QMouseEvent
        return QMouseEvent(tipus, QPointF(self._punt(t, y)), boto,
                           botons, Qt.NoModifier)

    def test_agafa_nomes_a_la_franja_inferior(self):
        from PyQt5.QtCore import QPointF
        from app.timeline_base import (LANE_ACC_TOP, MARCADOR_GRAB_TOP)
        self.assertEqual(
            self.tl._marcador_grabat(QPointF(
                self.tl._temps_a_x(1.0), MARCADOR_GRAB_TOP + 5)), 1.0)
        self.assertIsNone(
            self.tl._marcador_grabat(QPointF(
                self.tl._temps_a_x(1.0), LANE_ACC_TOP + 5)))

    def test_cursor_canvia_nomes_a_la_franja(self):
        from PyQt5.QtCore import Qt as QtCore
        from app.timeline_base import LANE_ACC_TOP
        self.assertEqual(self.tl._cursor_a_posicio(self._punt(1.0)),
                         QtCore.SizeHorCursor)
        self.assertEqual(
            self.tl._cursor_a_posicio(self._punt(1.0, LANE_ACC_TOP + 5)),
            QtCore.ArrowCursor)

    def test_arrossega_previsualitza_i_emet_en_deixar_anar(self):
        from PyQt5.QtCore import QEvent
        self.tl.mousePressEvent(
            self._ev(QEvent.MouseButtonPress, 1.0))
        self.assertIsNotNone(self.tl._marcador_gest)
        self.tl.mouseMoveEvent(
            self._ev(QEvent.MouseMove, 3.0, boto=Qt.NoButton,
                     botons=Qt.LeftButton))
        self.assertAlmostEqual(self.tl._marcadors._marques[0][0], 3.0,
                               delta=0.1)
        self.assertEqual(self.tl._marcadors._marques[0][1], "seccio")
        self.assertEqual(self.moguts, [])
        self.tl.mouseReleaseEvent(
            self._ev(QEvent.MouseButtonRelease, 3.0))
        self.assertEqual(len(self.moguts), 1)
        self.assertAlmostEqual(self.moguts[0][0], 1.0, places=6)
        self.assertAlmostEqual(self.moguts[0][1], 3.0, delta=0.1)

    def test_snap_de_graella_encaixa_el_marcador(self):
        from PyQt5.QtCore import QEvent
        self.tl.set_snap(True, "negra")
        self.tl.mousePressEvent(
            self._ev(QEvent.MouseButtonPress, 1.0))
        self.tl.mouseMoveEvent(
            self._ev(QEvent.MouseMove, 3.2, boto=Qt.NoButton,
                     botons=Qt.LeftButton))
        self.tl.mouseReleaseEvent(
            self._ev(QEvent.MouseButtonRelease, 3.2))
        self.assertEqual(len(self.moguts), 1)
        self.assertAlmostEqual(self.moguts[0][1], 3.0, places=6)

    def test_snap_marcadors_no_s_enganxa_a_si_mateix(self):
        self.tl.set_marcadors([(1.0, "seccio")])
        self.tl.set_snap(True, "marcadors")
        self.assertAlmostEqual(self.tl._snap_marcador(3.0, 1.0), 3.0,
                               places=6)

    def test_no_fusiona_dos_marcadors(self):
        from app import marcadors as M
        self.tl.set_marcadors([(1.0, "seccio"), (5.0, "inici_analisi")])
        nou = self.tl._marcador_temps_segur(5.001, 1.0, 3.0)
        self.assertGreater(nou, 5.0)
        self.assertEqual(
            len(M.normalitza_marcadors([1.0, 5.0, nou], 60.0)), 3)

    def test_release_sense_moviment_no_emet(self):
        from PyQt5.QtCore import QEvent
        self.tl.mousePressEvent(
            self._ev(QEvent.MouseButtonPress, 1.0))
        self.tl.mouseReleaseEvent(
            self._ev(QEvent.MouseButtonRelease, 1.0))
        self.assertEqual(self.moguts, [])


class TestArrossegaMarcadorsVisor(unittest.TestCase):
    """El drag del timeline mou el model i conserva el tipus (undo inclòs)."""

    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def setUp(self):
        from app.timeline_base import MARCADOR_GRAB_TOP
        self._grab = MARCADOR_GRAB_TOP
        self.td = tempfile.mkdtemp()
        self.wav = os.path.join(self.td, "tema.wav")
        with wave.open(self.wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(1000)
            w.writeframes(np.zeros(8000, dtype="<i2").tobytes())
        self.sortida = os.path.join(self.td, "projecte")
        os.makedirs(self.sortida)
        self.v = visor_mod.Visor(
            self.wav, None, None, 120, 4, sortida=self.sortida)
        self.v.marcadors = [1.0, 6.0]
        self.v.marcador_tipus = {1.0: "seccio", 6.0: "marcador"}
        self.v.marcador_text = {1.0: "Hola", 6.0: "Outro"}
        self.v._pinta_marcadors()
        self.v._undo_base = self.v._estat_complet()
        self.tl = self.v.timeline
        self.tl.resize(800, 400)
        self.tl.set_snap(False)

    def tearDown(self):
        self.v.close()

    def _punt(self, t, y=None):
        from PyQt5.QtCore import QPointF
        y = self._grab + 5 if y is None else y
        return self.tl.mapFromScene(
            QPointF(self.tl._temps_a_x(t), y))

    def _ev(self, tipus, t, y=None, boto=Qt.LeftButton,
            botons=Qt.LeftButton):
        from PyQt5.QtCore import QPointF
        from PyQt5.QtGui import QMouseEvent
        return QMouseEvent(tipus, QPointF(self._punt(t, y)), boto,
                           botons, Qt.NoModifier)

    def _arrossega(self, inici, final):
        from PyQt5.QtCore import QEvent
        self.tl.mousePressEvent(
            self._ev(QEvent.MouseButtonPress, inici))
        self.tl.mouseMoveEvent(
            self._ev(QEvent.MouseMove, final, boto=Qt.NoButton,
                     botons=Qt.LeftButton))
        self.tl.mouseReleaseEvent(
            self._ev(QEvent.MouseButtonRelease, final))

    def test_mou_conserva_tipus_undo_i_csv(self):
        self._arrossega(1.0, 3.0)
        self.assertEqual(len(self.v.marcadors), 2)
        nou = self.v.marcadors[0]
        self.assertAlmostEqual(nou, 3.0, delta=0.1)
        self.assertEqual(self.v.marcador_tipus[nou], "seccio")
        self.assertEqual(self.v.marcador_tipus[6.0], "marcador")
        self.assertEqual(self.v.marcador_text[nou], "Hola")
        self.assertNotIn(1.0, self.v.marcadors)
        tipus_csv = pipeline.llegeix_marcadors_tipus(self.sortida)
        self.assertEqual(tipus_csv[round(nou, 6)], "seccio")
        self.assertEqual(
            pipeline.llegeix_marcadors_text(self.sortida)[round(nou, 6)],
            "Hola")
        self.assertEqual(len(self.v._undo_stack), 1)
        self.v.undo()
        self.assertEqual(self.v.marcadors, [1.0, 6.0])
        self.assertEqual(self.v.marcador_tipus[1.0], "seccio")
        self.assertEqual(self.v.marcador_text[1.0], "Hola")
        self.assertEqual(
            pipeline.llegeix_marcadors_tipus(self.sortida)[1.0], "seccio")

    def test_esborra_pel_menu_contextual_neteja_tipus_i_text(self):
        self.v.marcador_tipus = {
            1.0: "inici_analisi",
            6.0: "final_analisi",
        }
        self.v._pinta_marcadors()
        self.v._undo_base = self.v._estat_complet()
        self.assertEqual(self.v.rang_analisi(), (1.0, 6.0))
        t = self.v.llista_marcadors
        item = t.item(0, 0)
        pos = t.visualItemRect(item).center()
        orig = QMenu.exec_

        def fake(menu, pos, *a):
            return next(
                act for act in menu.actions() if "Elimina" in act.text())
        QMenu.exec_ = fake
        try:
            self.v._menu_marcador_llista(pos)
        finally:
            QMenu.exec_ = orig
        self.assertEqual(self.v.marcadors, [6.0])
        self.assertNotIn(1.0, self.v.marcador_tipus)
        self.assertNotIn(1.0, self.v.marcador_text)
        self.assertIsNone(self.v.rang_analisi())
        self.assertEqual(
            pipeline.llegeix_marcadors_tipus(self.sortida),
            {6.0: "final_analisi"})
        self.assertEqual(
            pipeline.llegeix_marcadors_text(self.sortida), {6.0: "Outro"})
        self.v.undo()
        self.assertEqual(self.v.marcadors, [1.0, 6.0])
        self.assertEqual(self.v.marcador_tipus[1.0], "inici_analisi")
        self.assertEqual(self.v.marcador_text[1.0], "Hola")
        self.assertEqual(self.v.rang_analisi(), (1.0, 6.0))

    def test_marcador_emet_senyal_per_refrescar_la_guia(self):
        vist = []
        self.v.marcadorsCanviats.connect(lambda: vist.append(True))
        self.assertTrue(self.v.afegeix_marcador_lliure(3.0))
        self.assertTrue(vist)

    def test_converteix_marcador_a_compas_guarda_text(self):
        class _Dialeg:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return True

            def resultat(self):
                return 6, 8, "negra_punt"

        with patch("app.dialegs.DialegMarcadorCompas", _Dialeg):
            self.assertTrue(self.v.converteix_marcador(1.0, "compas"))
        self.assertEqual(self.v.marcador_tipus[1.0], "compas")
        self.assertEqual(self.v.marcador_text[1.0], "6/8|negra_punt")
        self.assertEqual(
            pipeline.llegeix_marcadors_tipus(self.sortida)[1.0], "compas")
        self.assertEqual(
            pipeline.llegeix_marcadors_text(self.sortida)[1.0],
            "6/8|negra_punt")

    def test_converteix_compas_a_seccio_elimina_text_de_compas(self):
        self.v.marcador_tipus[1.0] = "compas"
        self.v.marcador_text[1.0] = "6/8|negra_punt"
        self.assertTrue(self.v.converteix_marcador(1.0, "seccio"))
        self.assertEqual(self.v.marcador_tipus[1.0], "seccio")
        self.assertNotIn(1.0, self.v.marcador_text)

    def test_edita_text_des_de_la_taula(self):
        self.v._omple_llista_marcadors()
        it = self.v.llista_marcadors.item(0, 2)
        self.assertIsNotNone(it)
        it.setText("Anotació nova")
        self.assertEqual(self.v.marcador_text[1.0], "Anotació nova")
        self.assertEqual(
            pipeline.llegeix_marcadors_text(self.sortida)[1.0],
            "Anotació nova")
        # Buidar el text l'esborra.
        it.setText("")
        self.assertNotIn(1.0, self.v.marcador_text)

    def test_snap_graella_en_deixar_anar(self):
        self.tl.set_snap(True, "negra")
        self._arrossega(1.0, 3.2)
        self.assertIn(3.0, self.v.marcadors)
        self.assertEqual(self.v.marcador_tipus[3.0], "seccio")

    def test_fora_de_la_franja_no_mou_el_marcador(self):
        from PyQt5.QtCore import QEvent
        from app.timeline_base import LANE_ACC_TOP
        self.tl.mousePressEvent(
            self._ev(QEvent.MouseButtonPress, 1.0, LANE_ACC_TOP + 5))
        self.assertIsNone(self.tl._marcador_gest)
        self.tl.mouseReleaseEvent(
            self._ev(QEvent.MouseButtonRelease, 1.0, LANE_ACC_TOP + 5))
        self.assertEqual(self.v.marcadors, [1.0, 6.0])


class TestNansesAudioTimeline(unittest.TestCase):
    def setUp(self):
        if not os.environ.get("DISPLAY") and not os.environ.get("QT_QPA_PLATFORM"):
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt5.QtWidgets import QApplication
        import numpy as np
        from app.timeline import TimelineView
        self._qapp = QApplication.instance() or QApplication([])
        audio = {"durada": 60.0, "sr": 44100, "canals": 1,
                 "mono": np.zeros(2000, dtype=np.int16)}
        self.tl = TimelineView(audio, [], [], 120.0, 4, True)
        self.tl.resize(800, 360)
        self.tl.set_snap(False)
        self.edicions = []
        self.tl.audioEditRequested.connect(
            lambda operacio, frames: self.edicions.append((operacio, frames)))

    def tearDown(self):
        self.tl.close()

    def _event(self, event_type, t, button, buttons):
        from PyQt5.QtCore import QPointF, Qt
        from PyQt5.QtGui import QMouseEvent
        from app.timeline import RULER_H
        punt = self.tl.mapFromScene(QPointF(
            self.tl._temps_a_x(t), RULER_H + 12))
        return QMouseEvent(event_type, QPointF(punt), button, buttons,
                           Qt.NoModifier)

    def _arrossega(self, inici, final):
        from PyQt5.QtCore import QEvent, Qt
        self.tl.mousePressEvent(
            self._event(QEvent.MouseButtonPress, inici, Qt.LeftButton,
                        Qt.LeftButton))
        self.tl.mouseMoveEvent(
            self._event(QEvent.MouseMove, final, Qt.NoButton, Qt.LeftButton))
        self.tl.mouseReleaseEvent(
            self._event(QEvent.MouseButtonRelease, final, Qt.LeftButton,
                        Qt.NoButton))

    def test_inici_recula_per_afegir_silenci(self):
        from app.audio_edit import SILENCI_INICI
        self._arrossega(0.0, -1.0)
        self.assertEqual(len(self.edicions), 1)
        self.assertEqual(self.edicions[0][0], SILENCI_INICI)
        self.assertGreater(self.edicions[0][1], 0)

    def test_inici_avanca_per_retallar(self):
        from app.audio_edit import RETALLA_INICI
        self._arrossega(0.0, 1.0)
        self.assertEqual(len(self.edicions), 1)
        self.assertEqual(self.edicions[0][0], RETALLA_INICI)
        self.assertGreater(self.edicions[0][1], 0)

    def test_final_recula_per_retallar(self):
        from app.audio_edit import RETALLA_FINAL
        self._arrossega(60.0, 59.0)
        self.assertEqual(len(self.edicions), 1)
        self.assertEqual(self.edicions[0][0], RETALLA_FINAL)
        self.assertGreater(self.edicions[0][1], 0)

    def test_final_avanca_per_afegir_silenci(self):
        from app.audio_edit import SILENCI_FINAL
        self._arrossega(60.0, 61.0)
        self.assertEqual(len(self.edicions), 1)
        self.assertEqual(self.edicions[0][0], SILENCI_FINAL)
        self.assertGreater(self.edicions[0][1], 0)


class TestEdicioAudioVisor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.wav = os.path.join(self.td, "tema.wav")
        with wave.open(self.wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(1000)
            w.writeframes(np.arange(8000, dtype="<i2").tobytes())
        self.sortida = os.path.join(self.td, "projecte")
        os.makedirs(self.sortida)
        self.v = visor_mod.Visor(
            self.wav, None, None, 120, 4, sortida=self.sortida)
        self.v.marcadors = [1.0, 6.0]
        pipeline.desa_marcadors(self.sortida, self.v.marcadors)
        self.v.pos = 3.0
        self.v.loop_a, self.v.loop_b, self.v.loop_on = 1.0, 6.0, True
        self.v.timeline.set_loop(1.0, 6.0)
        self.v._undo_base = self.v._estat_complet()

    def tearDown(self):
        self.v.close()

    def test_edit_audio_model_undo_i_redo_junts(self):
        from app import audio_edit
        self.v.qm_beats = [1.0, 2.0]
        self.v.qm_downbeats = [1.0]
        self.v._undo_base = self.v._estat_complet()
        self.v.timeline.audioEditRequested.emit(
            audio_edit.SILENCI_INICI, 1000)
        self.assertAlmostEqual(self.v.audio["durada"], 9.0)
        self.assertEqual(self.v.qm_beats, [2.0, 3.0])
        self.assertEqual(self.v.qm_downbeats, [2.0])
        self.assertEqual(self.v.marcadors, [2.0, 7.0])
        self.assertEqual(self.v.pos, 4.0)
        self.assertEqual((self.v.loop_a, self.v.loop_b), (2.0, 7.0))
        self.assertEqual(len(self.v._undo_stack), 1)
        self.assertAlmostEqual(
            float(self.v.tempo_trams[0][1]), 9.0)
        self.assertEqual(
            pipeline.llegeix_marcadors(self.sortida, 9.0), [2.0, 7.0])
        acords = visor_mod.llegeix_acords(
            os.path.join(self.sortida, "acords.csv"))
        seccions = visor_mod.llegeix_abc(
            os.path.join(self.sortida, "estructura_ABC.csv"))
        trams = pipeline.llegeix_tempo_map(
            self.sortida, self.v.bpm, self.v.bpb, self.v.beat_type, 9.0)
        self.assertAlmostEqual(float(acords[-1].fi), 9.0)
        self.assertAlmostEqual(float(seccions[-1][1]), 9.0)
        self.assertAlmostEqual(float(trams[-1][1]), 9.0)

        self.v.undo()
        self.assertAlmostEqual(self.v.audio["durada"], 8.0)
        self.assertEqual(self.v.qm_beats, [1.0, 2.0])
        self.assertEqual(self.v.qm_downbeats, [1.0])
        self.assertEqual(self.v.marcadors, [1.0, 6.0])
        self.assertEqual(self.v.pos, 3.0)
        self.assertEqual((self.v.loop_a, self.v.loop_b), (1.0, 6.0))
        self.assertEqual(len(self.v._redo_stack), 1)
        self.v.redo()
        self.assertAlmostEqual(self.v.audio["durada"], 9.0)
        self.assertEqual(self.v.qm_beats, [2.0, 3.0])
        self.assertEqual(self.v.qm_downbeats, [2.0])
        self.assertEqual(self.v.marcadors, [2.0, 7.0])
        self.assertEqual(self.v.pos, 4.0)
        self.assertEqual((self.v.loop_a, self.v.loop_b), (2.0, 7.0))

    def test_edicio_audio_preserva_marcadors_actius(self):
        from app import audio_edit
        self.v.marcador_tipus = {
            1.0: "inici_analisi",
            6.0: "compas",
        }
        self.v.marcador_text = {6.0: "6/8|negra_punt"}
        self.v._undo_base = self.v._estat_complet()
        self.v._on_audio_edit_requested(audio_edit.SILENCI_INICI, 1000)
        self.assertEqual(self.v.marcadors, [2.0, 7.0])
        self.assertEqual(self.v.marcador_tipus, {
            2.0: "inici_analisi",
            7.0: "compas",
        })
        self.assertEqual(self.v.marcador_text, {7.0: "6/8|negra_punt"})
        self.assertEqual(
            pipeline.llegeix_marcadors_tipus(self.sortida),
            {2.0: "inici_analisi", 7.0: "compas"})
        self.assertEqual(
            pipeline.llegeix_marcadors_text(self.sortida),
            {7.0: "6/8|negra_punt"})
        self.v.undo()
        self.assertEqual(self.v.marcador_tipus, {
            1.0: "inici_analisi",
            6.0: "compas",
        })
        self.assertEqual(self.v.marcador_text, {6.0: "6/8|negra_punt"})

    def test_edicio_audio_amb_candau_n_no_toca_audio_ni_model(self):
        from app import audio_edit
        self.v.set_bloquejos_tempo(n=True)
        abans = [tuple(t) for t in self.v.tempo_trams]
        durada = float(self.v.audio["durada"])
        self.v._on_audio_edit_requested(audio_edit.RETALLA_INICI, 1000)
        self.assertAlmostEqual(float(self.v.audio["durada"]), durada)
        self.assertEqual([tuple(t) for t in self.v.tempo_trams], abans)

    def test_retalla_inici_desplaca_beats_cap_a_l_esquerra(self):
        from app import audio_edit
        self.v.qm_beats = [1.0, 2.0]
        self.v.qm_downbeats = [1.0]
        self.v.qm_onsets = [1.5]
        self.v._undo_base = self.v._estat_complet()
        self.v._on_audio_edit_requested(audio_edit.RETALLA_INICI, 1000)
        self.assertAlmostEqual(self.v.audio["durada"], 7.0)
        self.assertEqual(self.v.qm_beats, [0.0, 1.0])
        self.assertEqual(self.v.qm_downbeats, [0.0])
        self.assertEqual(self.v.qm_onsets, [0.5])

    def test_historial_mixt_mante_laudio_en_desar_i_refer(self):
        from app import audio_edit
        self.v._on_audio_edit_requested(audio_edit.SILENCI_FINAL, 1000)
        self.v._on_chord_renamed(0, "C")
        self.assertEqual(len(self.v._undo_stack), 2)
        self.v.undo()
        self.assertAlmostEqual(self.v.audio["durada"], 9.0)
        self.assertEqual(visor_mod.nom_acord(self.v.acords[0]), "N")
        self.v.undo()
        self.assertAlmostEqual(self.v.audio["durada"], 8.0)
        self.v.redo()
        self.assertAlmostEqual(self.v.audio["durada"], 9.0)
        self.v.redo()
        self.assertAlmostEqual(self.v.audio["durada"], 9.0)
        self.assertEqual(visor_mod.nom_acord(self.v.acords[0]), "C")

    def test_retalla_final_actualitza_la_cobertura(self):
        from app import audio_edit
        self.v.timeline.audioEditRequested.emit(
            audio_edit.RETALLA_FINAL, 7000)
        self.assertAlmostEqual(self.v.audio["durada"], 7.0)
        self.assertAlmostEqual(float(self.v.acords[-1].fi), 7.0)
        self.assertAlmostEqual(float(self.v.seccions[-1][1]), 7.0)
        self.assertAlmostEqual(float(self.v.tempo_trams[-1][1]), 7.0)

    def test_quadratura_extrems_undo_i_redo_bytes_i_model(self):
        from app import audio_edit, mapa_tempo
        trams = [mapa_tempo.TramMapa(0.0, 8.0, 120.0, "normal", "4/4")]
        self.v.acords = [pipeline.Clip(0.0, 4.0, ("C", "0")),
                         pipeline.Clip(4.0, 8.0, ("G", "0"))]
        self.v.seccions = [(0.0, 4.0, "A", "A"), (4.0, 8.0, "B", "B")]
        self.v.timeline.set_data(self.v.acords, self.v.seccions)
        self.v.qm_beats = [1.0, 2.0, 7.0]
        self.v.qm_downbeats = [1.0, 7.0]
        self.v._undo_base = self.v._estat_complet()
        pla = audio_edit.planifica_extrems(
            8.0, 1000, trams, t_temps1=1.0, n_ini=1, n_fi=3,
            aplica_inici=True, aplica_final=True)
        self.assertAlmostEqual(pla["delta_ini"], 1.0, 9)
        self.assertAlmostEqual(pla["delta_fi"], -1.0, 9)
        with open(self.wav, "rb") as f:
            bytes0 = f.read()
        self.v.aplica_quadratura_extrems(pla)
        self.assertAlmostEqual(self.v.audio["durada"], 8.0, 9)
        self.assertEqual(self.v.qm_beats, [2.0, 3.0, 8.0])
        self.assertEqual(self.v.qm_downbeats, [2.0, 8.0])
        self.assertEqual(self.v.marcadors, [2.0, 7.0, 8.0])
        self.assertEqual(self.v.marcador_tipus[2.0], "inici_analisi")
        self.assertEqual(self.v.marcador_tipus[8.0], "final_analisi")
        self.assertEqual(self.v.llista_marcadors.rowCount(), 3)
        self.assertEqual(
            [self.v.llista_marcadors.item(i, 1).text() for i in range(3)],
            ["inici_analisi", "seccio", "final_analisi"])
        self.assertEqual(self.v.pos, 4.0)
        self.assertEqual((self.v.loop_a, self.v.loop_b), (2.0, 7.0))
        self.assertEqual(len(self.v._undo_stack), 1)
        self.assertAlmostEqual(float(self.v.tempo_trams[0].fi), 2.0, 9)
        self.assertEqual(self.v.tempo_trams[0].n, 1)
        self.assertAlmostEqual(float(self.v.tempo_trams[-1].fi), 8.0, 9)
        self.assertEqual(self.v.tempo_trams[-1].n, 3)
        with open(self.wav, "rb") as f:
            bytes1 = f.read()
        self.assertNotEqual(bytes1, bytes0)
        self.v.undo()
        with open(self.wav, "rb") as f:
            self.assertEqual(f.read(), bytes0)
        self.assertEqual(self.v.qm_beats, [1.0, 2.0, 7.0])
        self.assertEqual(self.v.qm_downbeats, [1.0, 7.0])
        self.assertEqual(self.v.marcadors, [1.0, 6.0])
        self.assertEqual(self.v.llista_marcadors.rowCount(), 2)
        self.assertEqual(self.v.pos, 3.0)
        self.v.redo()
        with open(self.wav, "rb") as f:
            self.assertEqual(f.read(), bytes1)
        self.assertEqual(self.v.qm_beats, [2.0, 3.0, 8.0])
        self.assertEqual(self.v.qm_downbeats, [2.0, 8.0])
        self.assertEqual(self.v.marcadors, [2.0, 7.0, 8.0])
        tipus_csv = pipeline.llegeix_marcadors_tipus(self.sortida)
        self.assertEqual(tipus_csv[2.0], "inici_analisi")
        self.assertEqual(tipus_csv[8.0], "final_analisi")
        for ruta in ("acords.csv", "estructura_ABC.csv", "mapa_tempo.csv"):
            self.assertTrue(os.path.isfile(os.path.join(self.sortida, ruta)))
        desti = os.path.join(self.td, "export")
        res = pipeline.exporta_total(
            self.v.csv_acords, None, desti, self.v.bpm, self.v.bpb, 8000,
            self.v.log, tempo_fix=self.v.tempo_fix, total_s=8.0,
            acords=self.v.acords, seccions=self.v.seccions,
            mapa_tempo=self.v.tempo_trams, den=self.v.beat_type)
        self.assertTrue(os.path.isfile(res["acords_csv"]))
        self.assertTrue(os.path.isfile(res["abc_csv"]))
        self.assertTrue(os.path.isfile(os.path.join(
            res["mapa_tempo_dir"], "mapa_tempo.csv")))
        with open(res["mapa_tempo_dir"] + "/mapa_tempo.csv",
                  encoding="utf-8") as f:
            mapa = f.read()
        self.assertIn(",8.000000,", mapa)

    def test_quadratura_marcadors_inici_i_final_per_separat(self):
        from app import audio_edit, mapa_tempo
        self.v.marcadors = []
        self.v.marcador_tipus = {}
        self.v._pinta_marcadors()
        self.v.tempo_trams = [
            mapa_tempo.TramMapa(0.0, 8.0, 120.0, "normal", "4/4", n=4)]
        self.v._undo_base = self.v._estat_complet()
        p_ini = audio_edit.planifica_extrems(
            8.0, 1000, self.v.tempo_trams, t_temps1=1.0, n_ini=1,
            aplica_inici=True, aplica_final=False)
        self.v.aplica_quadratura_extrems(p_ini)
        self.assertEqual(self.v.marcadors, [2.0])
        self.assertEqual(self.v.marcador_tipus[2.0], "inici_analisi")
        self.assertEqual(self.v.llista_marcadors.rowCount(), 1)
        self.assertEqual(self.v.llista_marcadors.item(0, 1).text(), "inici_analisi")
        self.v.undo()
        self.assertEqual(self.v.marcadors, [])
        self.assertEqual(self.v.llista_marcadors.rowCount(), 0)
        p_fi = audio_edit.planifica_extrems(
            8.0, 1000, self.v.tempo_trams, aplica_inici=False,
            aplica_final=True, t_final=4.0, n_fi=1)
        self.v.aplica_quadratura_extrems(p_fi)
        self.assertEqual(self.v.marcadors, [4.0])
        self.assertEqual(self.v.marcador_tipus[4.0], "final_analisi")
        self.assertEqual(self.v.llista_marcadors.rowCount(), 1)
        self.assertEqual(self.v.llista_marcadors.item(0, 1).text(), "final_analisi")

    def test_quadratura_final_talla_tram_i_marca_linici_de_la_cua(self):
        from app import audio_edit, mapa_tempo
        self.v.marcadors = []
        self.v.marcador_tipus = {}
        self.v.timeline.set_marcadors(self.v.marcadors)
        self.v.tempo_trams = [
            mapa_tempo.TramMapa(0.0, 8.0, 120.0, "normal", "4/4", n=4)]
        self.v._undo_base = self.v._estat_complet()
        pla = audio_edit.planifica_extrems(
            8.0, 1000, self.v.tempo_trams, aplica_inici=False,
            aplica_final=True, t_final=4.0, n_fi=1)
        self.v.aplica_quadratura_extrems(pla)
        self.assertAlmostEqual(self.v.audio["durada"], 6.0, 9)
        self.assertEqual([(t.ini, t.fi, t.n) for t in self.v.tempo_trams],
                         [(0.0, 4.0, 2.0), (4.0, 6.0, 1.0)])
        self.assertEqual(self.v.marcadors, [4.0])
        self.assertEqual(self.v.marcador_tipus[4.0], "final_analisi")

    def test_quadratura_invalida_el_pcm_de_reproduccio(self):
        from app import audio_edit, mapa_tempo
        trams = [mapa_tempo.TramMapa(0.0, 8.0, 120.0, "normal", "4/4")]
        pla = audio_edit.planifica_extrems(
            8.0, 1000, trams, t_temps1=1.0, n_ini=1,
            aplica_inici=True, aplica_final=False)
        abans = self.v._mono_bytes()
        self.assertEqual(len(abans), 8 * 1000 * 2)
        self.v.aplica_quadratura_extrems(pla)
        nou = self.v._mono_bytes()
        self.assertEqual(len(nou), 9 * 1000 * 2)
        self.assertEqual(nou[:2 * 1000], bytes(2 * 1000))
        self.v.undo()
        restaurat = self.v._mono_bytes()
        self.assertEqual(len(restaurat), 8 * 1000 * 2)
        self.assertEqual(restaurat, abans)

    def test_quadratura_fallada_no_muta_ni_deixa_undo(self):
        from app import audio_edit, mapa_tempo
        trams = [mapa_tempo.TramMapa(0.0, 8.0, 120.0, "normal", "4/4")]
        pla = audio_edit.planifica_extrems(
            8.0, 1000, trams, t_temps1=1.0, n_ini=1, n_fi=3,
            aplica_inici=True, aplica_final=True)
        with open(self.wav, "rb") as f:
            bytes0 = f.read()
        reemplaca = os.replace

        def falla_audio(origen, desti):
            if os.path.abspath(desti) == os.path.abspath(self.wav):
                raise OSError("fallada simulada")
            return reemplaca(origen, desti)

        with patch("app.visor.os.replace", side_effect=falla_audio):
            with self.assertRaises(OSError):
                self.v.aplica_quadratura_extrems(pla)
        with open(self.wav, "rb") as f:
            self.assertEqual(f.read(), bytes0)
        self.assertAlmostEqual(self.v.audio["durada"], 8.0)
        self.assertEqual(len(self.v._undo_stack), 0)

    def test_dialeg_quadratura_previsualitza_i_valida(self):
        from PyQt5.QtWidgets import QDialogButtonBox
        from app import mapa_tempo
        from app.dialeg_quadratura import DialegQuadratura
        trams = [mapa_tempo.TramMapa(0.0, 8.0, 120.0, "normal", "4/4")]
        d = DialegQuadratura(
            None, durada=8.0, sr=1000, pos=1.0, trams=trams)
        try:
            self.assertEqual(d.sp_n_ini.value(), 1)
            self.assertEqual(d.plan()["n_ini"], 1)
            self.assertIn("Nova durada", d.previsualitzacio.text())
            d.g_ini.setChecked(False)
            d.g_fi.setChecked(True)
            d.sp_fort.setValue(4.0)
            d.sp_n_fi.setValue(1)
            self.assertTrue(
                d.botons.button(QDialogButtonBox.Ok).isEnabled())
            self.assertAlmostEqual(d.plan()["delta_fi"], -2.0, 9)
            d.g_ini.setChecked(False)
            d.g_fi.setChecked(False)
            self.assertFalse(
                d.botons.button(QDialogButtonBox.Ok).isEnabled())
        finally:
            d.close()
        d = DialegQuadratura(
            None, durada=8.0, sr=1000, pos=1.0, trams=trams, mode="final")
        try:
            self.assertFalse(d.g_ini.isChecked())
            self.assertTrue(d.g_fi.isChecked())
        finally:
            d.close()
        trams2 = [mapa_tempo.TramMapa(0.0, 3.529412, 68.0, "normal", "4/4"),
                  mapa_tempo.TramMapa(3.529412, 258.856471, 68.617874,
                                      "normal", "4/4")]
        d = DialegQuadratura(
            None, durada=258.856471, sr=44100, pos=258.856471 - 6.0,
            trams=trams2, mode="final")
        try:
            self.assertEqual(d.sp_n_fi.value(), 2)
            self.assertEqual(d.plan()["n_cua"], 2)
            self.assertAlmostEqual(
                d.plan()["target_fi"],
                258.856471 - 6.0 + 2 * (4 * 60.0 / 68.617874), 9)
        finally:
            d.close()

    def test_dialeg_quadratura_bpm_percebut_i_unitat(self):
        from app import mapa_tempo
        from app.dialeg_quadratura import DialegQuadratura
        trams = [mapa_tempo.TramMapa(
            0.0, 12.0, 120.0, "normal", "6/8", "", 4, "negra_punt")]
        d = DialegQuadratura(
            None, durada=12.0, sr=1000, pos=1.0, trams=trams)
        try:
            # 120 negres/min = 80 negres amb punt/min.
            self.assertEqual(d._unit_ini, "negra_punt")
            self.assertAlmostEqual(d.sp_bpm_ini.value(), 80.0, 6)
            self.assertEqual(d.plan()["bpm_ini"], 120.0)
            self.assertEqual(d.plan()["beat_unit_ini"], "negra_punt")
            # Canviar la unitat manté el tempo intern.
            d.cb_unitat_ini.setCurrentIndex(
                d.cb_unitat_ini.findData("negra"))
            self.assertEqual(d._unit_ini, "negra")
            self.assertAlmostEqual(d.sp_bpm_ini.value(), 120.0, 6)
            self.assertEqual(d.plan()["bpm_ini"], 120.0)
            self.assertEqual(d.plan()["beat_unit_ini"], "negra")
            # Editar el BPM percebut recalcula l'intern i el pla.
            d.sp_bpm_ini.setValue(90.0)
            pla = d.plan()
            self.assertAlmostEqual(pla["bpm_ini"], 90.0, 6)
            self.assertEqual(pla["beat_unit_ini"], "negra")
            self.assertAlmostEqual(pla["target_ini"], 2.0, 6)
            self.assertIn("negra/min", d.previsualitzacio.text())
        finally:
            d.close()

    def test_fallada_de_publicacio_no_deixa_estats_divergents(self):
        from app import audio_edit

        def llig_bytes(ruta):
            with open(ruta, "rb") as f:
                return f.read()

        abans_audio = llig_bytes(self.wav)
        ruta_acords = os.path.join(self.sortida, "acords.csv")
        abans_acords = llig_bytes(ruta_acords)
        reemplaça = os.replace

        def falla_audio(origen, desti):
            if os.path.abspath(desti) == os.path.abspath(self.wav):
                raise OSError("fallada simulada")
            return reemplaça(origen, desti)

        with patch("app.visor.os.replace", side_effect=falla_audio):
            self.v._on_audio_edit_requested(
                audio_edit.SILENCI_FINAL, 1000)
        self.assertEqual(llig_bytes(self.wav), abans_audio)
        self.assertEqual(llig_bytes(ruta_acords), abans_acords)
        self.assertAlmostEqual(self.v.audio["durada"], 8.0)
        self.assertEqual(len(self.v._undo_stack), 0)

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_timeline_tecles.py
# ══════════════════════════════════════════════════════════════════════════
"""Tecles del timeline (`TimelineView.keyPressEvent`).

Les dreceres del timeline són el que fa l'app «de DAW», però es proven totes
**indirectament** (el nudge pel seu efecte, el porta-retalls pel resultat) i les
que només emeten un senyal (`Space` → play, `Esc`) no les mirava ningú: si un
refactor se les menjava, la suite quedava verda i el teclat deixava de funcionar
(auditoria 18-10-2026).
"""


_timeline_tecles__ACORDS = "0.0,4.0,C\n4.0,10.0,G\n"


def _timeline_tecles___visor():
    td = tempfile.mkdtemp()
    wav = os.path.join(td, "t.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100 * 10)
    out = os.path.join(td, "AUTOCHORDS_t")
    os.makedirs(out)
    ca = os.path.join(out, "acords.csv")
    with open(ca, "w", encoding="utf-8") as f:
        f.write("inici_s,fi_s,acord\n" + _timeline_tecles__ACORDS)
    v = visor_mod.Visor(wav, ca, None, bpm=120, bpb=4, tempo_fix=True)
    v.td, v.sortida = td, out
    return v


def _tecla(key, mods=Qt.NoModifier):
    return QKeyEvent(QEvent.KeyPress, key, mods)


class _timeline_tecles___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = visor_mod.QApplication.instance() or visor_mod.QApplication([])


class TestTeclesTimeline(_timeline_tecles___Base):

    def test_space_emet_play(self):
        v = _timeline_tecles___visor()
        self.addCleanup(v.close)
        # El visor connecta `playRequested` al reproductor REAL: el desconnectem
        # perquè aquest test provinga NOMÉS el senyal (res d'àudio als tests).
        try:
            v.timeline.playRequested.disconnect(v.play_stop)
        except (TypeError, RuntimeError):
            pass
        hits = []
        v.timeline.playRequested.connect(lambda: hits.append(1))
        v.timeline.keyPressEvent(_tecla(Qt.Key_Space))
        self.assertEqual(len(hits), 1, "Space ha d'emetre playRequested")

    def test_escape_emet_escape_pressed(self):
        v = _timeline_tecles___visor()
        self.addCleanup(v.close)
        hits = []
        v.timeline.escapePressed.connect(lambda: hits.append(1))
        v.timeline.keyPressEvent(_tecla(Qt.Key_Escape))
        self.assertEqual(len(hits), 1, "Esc ha d'emetre escapePressed")

    def test_del_sense_seleccio_no_peta(self):
        v = _timeline_tecles___visor()
        self.addCleanup(v.close)
        v.timeline.clear_selection()
        v.timeline.keyPressEvent(_tecla(Qt.Key_Delete))   # sense selecció
        self.assertEqual([c.payload[0] for c in v.acords], ["C", "G"])

    def test_les_fletxes_sense_seleccio_no_mouen_res(self):
        v = _timeline_tecles___visor()
        self.addCleanup(v.close)
        v.timeline.clear_selection()
        abans = [float(c.ini) for c in v.acords]
        v.timeline.keyPressEvent(_tecla(Qt.Key_Left))
        v.timeline.keyPressEvent(_tecla(Qt.Key_Right))
        self.assertEqual([float(c.ini) for c in v.acords], abans)

    def test_les_tecles_amb_ctrl_no_es_menja_el_sistema(self):
        """Sense selecció, Ctrl+C/X/V no han de petar ni tocar el model."""
        v = _timeline_tecles___visor()
        self.addCleanup(v.close)
        v.timeline.clear_selection()
        abans = [(float(c.ini), c.payload[0]) for c in v.acords]
        for k in (Qt.Key_C, Qt.Key_X, Qt.Key_V):
            v.timeline.keyPressEvent(_tecla(k, Qt.ControlModifier))
        self.assertEqual([(float(c.ini), c.payload[0]) for c in v.acords],
                         abans)

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_vista_cursor.py
# ══════════════════════════════════════════════════════════════════════════
"""Selecció a les llistes → el cursor vermell ja hi va; ara la VISTA s'ha de
desplaçar (pan) perquè el cursor quedi visible, MANTENINT el ZOOM actual.

`TimelineView.ensure_cursor_visible()` fa el pan només si el cursor surt de la
zona còmoda (no canvia el zoom). El visor el crida en seleccionar una fila de
les llistes (acords o seccions).
"""


_vista_cursor__ACORDS = "0.0,2.0,C\n2.0,4.5,Am\n4.5,7.0,F\n7.0,10.0,G\n10.0,20.0,C\n"
_vista_cursor__SECCIONS = ("inici_s,fi_s,durada_s,lletra,família,compas_ini,compas_fi\n"
            "0.0,10.0,10.0,A,A,1.1,5.1\n"
            "10.0,20.0,10.0,B,B,5.1,10.1\n")


def _vista_cursor___visor():
    td = tempfile.mkdtemp()
    wav = os.path.join(td, "tema.wav")
    out = os.path.join(td, "AUTOCHORDS_tema")
    os.makedirs(out)
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100 * 20)
    ca = os.path.join(out, "acords.csv")
    sa = os.path.join(out, "estructura_ABC.csv")
    with open(ca, "w", encoding="utf-8") as f:
        f.write(_vista_cursor__ACORDS)
    with open(sa, "w", encoding="utf-8") as f:
        f.write(_vista_cursor__SECCIONS)
    v = visor_mod.Visor(wav, ca, sa, bpm=120, bpb=4, tempo_fix=True)
    v.td, v.sortida = td, out
    return v


def _span(tl):
    return tl._view_right - tl._view_left


class _vista_cursor___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = visor_mod.QApplication.instance() or visor_mod.QApplication([])


class TestVistaCursor(_vista_cursor___Base):
    def test_ensure_cursor_visible_desplaca_mantenint_zoom(self):
        v = _vista_cursor___visor()
        try:
            tl = v.timeline
            tl.zoom_to(0.0, 3.0)                 # vista estreta a l'inici
            abans = _span(tl)
            tl.set_position(10.0, emit=False, snap=False)
            tl.ensure_cursor_visible()
            self.assertLessEqual(tl._view_left, 10.0)
            self.assertGreaterEqual(tl._view_right, 10.0)
            self.assertAlmostEqual(_span(tl), abans, places=6)   # zoom intacte
        finally:
            v.close()

    def test_ensure_cursor_visible_no_desplaca_si_ja_es_veu(self):
        v = _vista_cursor___visor()
        try:
            tl = v.timeline
            tl.zoom_full()                        # vista sencera
            l0, r0 = tl._view_left, tl._view_right
            tl.set_position(10.0, emit=False, snap=False)
            tl.ensure_cursor_visible()
            self.assertAlmostEqual(tl._view_left, l0, places=9)
            self.assertAlmostEqual(tl._view_right, r0, places=9)
        finally:
            v.close()

    def test_roda_de_zoom_segueix_el_ratoli(self):
        """La roda ha de mantindre el temps davall el punter (no el playhead)."""
        v = _vista_cursor___visor()
        try:
            tl = v.timeline
            tl.zoom_to(0.0, 10.0)
            tl.set_position(8.5, emit=False, snap=False)   # playhead lluny
            x = 300
            t_abans = tl._view_left + (x - tl._x_offset) / tl._pps
            tl._zoom_al_punt(x, 5.0)
            t_despres = tl._view_left + (x - tl._x_offset) / tl._pps
            self.assertAlmostEqual(t_abans, t_despres, places=6)
            self.assertAlmostEqual(_span(tl), 5.0, places=6)
            # i el playhead NO ha de manar: el seu temps no és el del punter
            self.assertGreater(abs(t_abans - 8.5), 0.5)
        finally:
            v.close()

    def test_llista_desplaca_la_vista_al_cursor(self):
        """Seleccionar una fila llunyana ha de portar el visor al clip."""
        for llista, salt, idx in (("llista_ac", "_salt_acord", 4),
                                  ("llista_ab", "_salt_seccio", 1)):
            v = _vista_cursor___visor()
            try:
                tl = v.timeline
                tl.zoom_to(0.0, 3.0)
                abans = _span(tl)
                self.assertGreaterEqual(tl._view_right, 3.0)
                item = getattr(v, llista).item(idx)
                getattr(v, salt)(item)            # clic a la llista
                cur = tl.get_position()
                self.assertGreater(cur, 3.0)      # el cursor ha saltat fora
                self.assertLessEqual(tl._view_left, cur)
                self.assertGreaterEqual(tl._view_right, cur)
                self.assertAlmostEqual(_span(tl), abans, places=6)
            finally:
                v.close()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_vista_segueix_model.py
# ══════════════════════════════════════════════════════════════════════════
"""EL VISOR SEGUEIX EL MODEL — xarxa de regressió de les REGLES D'OR.

Regla del preàmbul de `docs/REGLES_DE_LA_APP.md`: «**el que es veu a la pantalla
reflecteix el model vàlid**». Aquest mòdul comprova, **després de cada operació**
d'una tongada pseudo-aleatòria *determinista* (seeds fixos), que:

- **R1** ordre estricte · **R2** contigüitat · **R4** cobertura (0 → durada) ·
  **R8** temps vàlids — a les TRES famílies (acords, estructura, BPM/compàs);
- i que els **items pintats al timeline** quadren amb el model
  (`ChordItem.t/_next_t` vs `acords`; `SectionItem.ini/fi` vs `seccions`;
  `timeline._mapa` vs `tempo_trams`).

⚠️ Per què existeix (19-10-2026): una tongada de 12 h va donar la paritat i les
regles per fetes, però l'operador va veure que **el visor no s'actualitzava bé**.
El fuzzer va trobar el forat real:

1. **Afegir un clip no el pintava**: `_desa_i_regenera()` només refresca el
   timeline si la **cobertura** ha canviat, i afegir una marca DINS de la cançó
   no la canvia → el clip nou no eixia fins que tocaves una altra cosa.
2. **Després d'un gest** la vista es quedava amb la posició **previsual** que
   havien adoptat els items, mentre el model n'havia adoptat una altra
   (acotament del destí, snap, normalització del veí). Cas verificat (seed 9):
   l'item 0 pintat a `(0.000, 0.000)` amb el model ja a `(0.000, 2.000)`.

Els dos s'han arreglat centralitzant la sincronització a
`visor._sincronitza_vista()` (i fent que la criden les **primitives** de mutació,
no cada camí d'usuari).
"""


_vista_segueix_model__DUR = 40.0


def _vista_segueix_model___wav():
    td = tempfile.mkdtemp()
    ruta = os.path.join(td, "tema.wav")
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * int(44100 * _vista_segueix_model__DUR))
    return ruta


def _vista_segueix_model___visor():
    wav = _vista_segueix_model___wav()
    sortida = pipeline.carpeta_sortida(wav)
    os.makedirs(sortida, exist_ok=True)
    ca = os.path.join(sortida, "acords.csv")
    with open(ca, "w", encoding="utf-8") as f:
        for t, nom in [(0, "C"), (10, "Am"), (20, "F"), (30, "G")]:
            f.write(f"{t},{t + 1},{nom}\n")
    sa = os.path.join(sortida, "estructura_ABC.csv")
    with open(sa, "w", encoding="utf-8") as f:
        f.write("inici_s,fi_s,durada_s,lletra,família,compas_ini,compas_fi\n")
        for ini, fi, Lletra in [(0, 10, "A"), (10, 20, "B"), (20, 30, "C"),
                                (30, _vista_segueix_model__DUR, "D")]:
            f.write(f"{ini},{fi},{fi - ini},{Lletra},{Lletra},1,1\n")
    v = visor_mod.Visor(wav, ca, sa, 120.0, 4, True)
    v.td, v.sortida, v.abc_csv = os.path.dirname(wav), sortida, sa
    v.aplica_tempo_trams([(0.0, 20.0, 120.0, 4, 4),
                          (20.0, _vista_segueix_model__DUR, 120.0, 4, 4)])
    return v


def _families(v):
    return [("acords", [(float(c.ini), float(c.fi)) for c in v.acords]),
            ("seccions", [(float(s[0]), float(s[1])) for s in v.seccions]),
            ("tempo", [(float(t[0]), float(t[1]))
                       for t in (v.tempo_trams or [])])]


def _viola_regles(v):
    fall = []
    for nom, clips in _families(v):
        if not clips:
            fall.append(f"[{nom}] R4: carril buit")
            continue
        if abs(clips[0][0]) > 1e-6:
            fall.append(f"[{nom}] R4: comença a {clips[0][0]} (no a 0)")
        if abs(clips[-1][1] - _vista_segueix_model__DUR) > 1e-3:
            fall.append(f"[{nom}] R4: acaba a {clips[-1][1]:.4f} (no a {_vista_segueix_model__DUR})")
        for i, (ini, fi) in enumerate(clips):
            if ini < -1e-6:
                fall.append(f"[{nom}] R8: inici negatiu {ini}")
            if fi - ini <= 1e-6:
                fall.append(f"[{nom}] R8: durada <= 0 al clip {i}")
            if i and abs(clips[i - 1][1] - ini) > 1e-3:
                fall.append(f"[{nom}] R2: forat/encavalcament entre {i-1} i {i}")
    return fall


def _viola_vista(v):
    """Els items PINTATS han d'encarnar el model (regla del preàmbul)."""
    tl = v.timeline
    fall = []
    if len(tl._chord_items) != len(v.acords):
        fall.append(f"[vista acords] pintats={len(tl._chord_items)} != "
                    f"model={len(v.acords)}")
    else:
        for i, (it, c) in enumerate(zip(tl._chord_items, v.acords)):
            if (abs(it.t - float(c.ini)) > 1e-3
                    or abs(it._next_t - float(c.fi)) > 1e-3):
                fall.append(f"[vista acords] item {i}=({it.t:.3f},"
                            f"{it._next_t:.3f}) != model=({float(c.ini):.3f},"
                            f"{float(c.fi):.3f})")
                break
    if len(tl._section_items) != len(v.seccions):
        fall.append(f"[vista seccions] pintats={len(tl._section_items)} != "
                    f"model={len(v.seccions)}")
    else:
        for i, (it, s) in enumerate(zip(tl._section_items, v.seccions)):
            if (abs(it.ini - float(s[0])) > 1e-3
                    or abs(it.fi - float(s[1])) > 1e-3):
                fall.append(f"[vista seccions] item {i}=({it.ini:.3f},"
                            f"{it.fi:.3f}) != model=({float(s[0]):.3f},"
                            f"{float(s[1]):.3f})")
                break
    trams = v.tempo_trams or []
    if trams and tl._mapa is None:
        fall.append("[vista tempo] el timeline no té mapa (pista no pintable)")
    elif tl._mapa is not None and len(tl._mapa.trams) != len(trams):
        fall.append(f"[vista tempo] _mapa={len(tl._mapa.trams)} != "
                    f"model={len(trams)}")
    return fall


# ── les operacions (les mateixes eines que l'usuari, inclosos els GESTOS) ────
def _ops(r):
    v_ops = [
        ("afegeix acord",
         lambda v: v._afegeix_a_la_posicio("chord", r.uniform(0, _vista_segueix_model__DUR))),
        ("afegeix seccio",
         lambda v: v._afegeix_a_la_posicio("section", r.uniform(0, _vista_segueix_model__DUR))),
        ("elimina acord",
         lambda v: (v._elimina_acord_index(r.randrange(len(v.acords)))
                    if len(v.acords) > 1 else None)),
        ("elimina seccio",
         lambda v: (v._elimina_seccio_index(r.randrange(len(v.seccions)))
                    if len(v.seccions) > 1 else None)),
        ("duplica acord",
         lambda v: v._duplica_acord_index(r.randrange(len(v.acords)))),
        ("duplica seccio",
         lambda v: v._duplica_seccio_index(r.randrange(len(v.seccions)))),
        ("partir acord meitat",
         lambda v: v.parteix_per_la_meitat("chord",
                                           r.randrange(len(v.acords)))),
        ("partir tram meitat",
         lambda v: v._parteix_tram_per_la_meitat(
             r.randrange(len(v.tempo_trams or [])))),
        ("afegeix tall tempo",
         lambda v: v.aplica_tempo_trams(tm.afegeix_tall(
             list(v.tempo_trams or []), r.uniform(0, _vista_segueix_model__DUR)))),
        ("elimina seleccio mixta",
         lambda v: v._elimina_seleccio(
             [("chord", r.randrange(len(v.acords))),
              ("tempo", r.randrange(len(v.tempo_trams or [])))])),
        ("duplica seleccio",
         lambda v: v._duplica_seleccio(
             [("section", r.randrange(len(v.seccions)))])),
        ("gest mou inici acord", lambda v: _gest(v, r, "mou_inici_acord")),
        ("gest estira fi acord", lambda v: _gest(v, r, "estira_fi_acord")),
        ("gest mou seccio", lambda v: _gest(v, r, "mou_seccio")),
        ("gest cos acord", lambda v: _gest(v, r, "cos_acord")),
        ("gest cos seccio", lambda v: _gest(v, r, "cos_seccio")),
        ("gest frontera tempo", lambda v: _gest(v, r, "frontera_tempo")),
         ("desfer/refer", lambda v: (v.undo(),
                                     v.redo() if r.random() < 0.5 else None)),
         ("quantitza tot", lambda v: v.quantitza("tot", "compas1", "compas1")),
     ]
    return r.choice(v_ops)


def _gest(v, r, tipus):
    """Gest del ratolí, pel MATEIX contracte que la GUI (`_emit_edit_finished`)."""
    tl = v.timeline
    if tipus == "mou_inici_acord":
        i = r.randrange(len(v.acords))
        tl._on_chord_time_changed(i, float(v.acords[i].ini) + r.uniform(-6, 6))
    elif tipus == "estira_fi_acord":
        i = r.randrange(len(v.acords))
        tl._on_chord_end_changed(i, float(v.acords[i].fi) + r.uniform(-6, 6))
    elif tipus == "mou_seccio":
        i = r.randrange(len(v.seccions))
        ini, fi = float(v.seccions[i][0]), float(v.seccions[i][1])
        d = r.uniform(-6, 6)
        tl._on_section_changed(i, ini + d, fi + d)
    elif tipus == "cos_acord":
        i = r.randrange(len(v.acords))
        tl._on_chord_body_drag(i, float(v.acords[i].ini) + r.uniform(-10, 10))
    elif tipus == "cos_seccio":
        i = r.randrange(len(v.seccions))
        ini, fi = float(v.seccions[i][0]), float(v.seccions[i][1])
        d = r.uniform(-10, 10)
        tl._on_section_body_drag(i, ini + d, fi + d)
    elif tipus == "frontera_tempo":
        trams = v.tempo_trams or []
        if len(trams) < 2:
            return
        i = r.randrange(len(trams))
        vora = r.choice(["ini", "fi"])
        base = float(trams[i][0]) if vora == "ini" else float(trams[i][1])
        v._on_tempo_mogut(i, vora, base + r.uniform(-8, 8))
        tl.editFinished.emit()
        return
    tl._emit_edit_finished()


class _vista_segueix_model___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def setUp(self):
        # Cap diàleg emergent pot penjar la suite (mateix patró que altres tests).
        self._p = [patch.object(QInputDialog, "getText",
                                return_value=("Z", True))]
        for m in ("warning", "information", "critical"):
            self._p.append(patch.object(QMessageBox, m,
                                        return_value=QMessageBox.Ok))
        for p in self._p:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in self._p])


class TestValidacioTempoVisor(_vista_segueix_model___Base):
    def test_editor_aplica_agrupacio_per_tram(self):
        v = _vista_segueix_model___visor()
        try:
            # Dos clips: Aplica no està disponible a l'últim/únic.
            self.assertTrue(v.aplica_tempo_trams([
                (0.0, 7.0, 120.0, 7, 8),
                (7.0, 20.0, 113.076923, 7, 8)]))
            v._focus_editor("tempo", 0)
            self.assertEqual(v.ed_agr.text(), "")
            v.ed_agr.setText("3+2+2")
            v._aplica_editor()
            self.assertEqual(v.tempo_trams[0].agrupacio, "3+2+2")
            self.assertEqual(v.ed_agr.text(), "3+2+2")
        finally:
            v.close()

    def test_editor_rebutja_agrupacio_que_no_suma(self):
        v = _vista_segueix_model___visor()
        try:
            self.assertTrue(v.aplica_tempo_trams([(0.0, 20.0, 120.0, 7, 8)]))
            v._focus_editor("tempo", 0)
            v.ed_agr.setText("3+3")
            v._aplica_editor()
            self.assertEqual(v.tempo_trams[0].agrupacio, "")
        finally:
            v.close()

    def test_editor_aplica_agrupacio_explicita(self):
        """El botó propi d'Agrupació aplica només eixa variable."""
        v = _vista_segueix_model___visor()
        try:
            self.assertTrue(v.aplica_tempo_trams([(0.0, 40.0, 120.0, 7, 8)]))
            v._focus_editor("tempo", 0)
            v.ed_agr.setText("3+2+2")
            v.ed_agr_aplica.click()
            self.assertEqual(v.tempo_trams[0].agrupacio, "3+2+2")
            self.assertEqual(v.tempo_trams[0].num, 7)
            self.assertEqual(v.tempo_trams[0].den, 8)
        finally:
            v.close()

    def test_editor_agrupacio_no_canvia_la_unitat_per_defecte(self):
        v = _vista_segueix_model___visor()
        try:
            self.assertTrue(v.aplica_tempo_trams([(0.0, 40.0, 120.0, 6, 8)]))
            v._focus_editor("tempo", 0)
            v.ed_agr.setText("2+2+2")
            v.ed_agr_aplica.click()
            self.assertEqual(v.tempo_trams[0].agrupacio, "2+2+2")
            self.assertEqual(v.tempo_trams[0].beat_unit, "negra_punt")
        finally:
            v.close()

    def test_editor_canvi_compas_actualitza_agrupacio_per_defecte(self):
        v = _vista_segueix_model___visor()
        try:
            v.aplica_tempo_trams([(0.0, 20.0, 120.0, 4, 4),
                                  (20.0, 40.0, 120.0, 4, 4)])
            v._focus_editor("tempo", 0)
            v.ed_fam.setText("7/8")
            v.ed_compas_aplica.click()
            self.assertEqual(v.tempo_trams[0].agrupacio, "7")
            self.assertEqual(v.tempo_trams[0].beat_unit, "corxera")
        finally:
            v.close()

    def test_editor_canvi_compas_conserva_unitat_explicita_compatible(self):
        from app import mapa_tempo
        v = _vista_segueix_model___visor()
        try:
            v.aplica_tempo_trams([
                mapa_tempo.TramMapa(0.0, 20.0, 180.0, "normal", "6/8",
                                    "2+2+2", 10, "corxera"),
                mapa_tempo.TramMapa(20.0, 40.0, 180.0, "normal", "6/8")])
            v._focus_editor("tempo", 0)
            v.ed_fam.setText("4/4")
            v.ed_compas_aplica.click()
            tr = v.tempo_trams[0]
            self.assertEqual(tr.compassos, "4/4")
            self.assertEqual(tr.agrupacio, "4")
            self.assertEqual(tr.beat_unit, "corxera")
        finally:
            v.close()

    def test_editor_canvi_compas_conserva_bpm_intern(self):
        """El botó Compàs conserva el BPM intern; canvia el visible."""
        v = _vista_segueix_model___visor()
        try:
            v._focus_editor("tempo", 0)
            v.ed_fam.setText("6/8")
            v.ed_compas_aplica.click()
            tr = v.tempo_trams[0]
            self.assertEqual(tr.beat_unit, "negra_punt")
            self.assertAlmostEqual(float(tr.bpm), 120.0, places=6)
            self.assertAlmostEqual(float(v.bpm_mostra()), 80.0, places=6)
        finally:
            v.close()

    def test_aplica_general_canvi_compas_conserva_bpm_intern(self):
        """Enter/Aplica general conserva el BPM intern, com el botó Compàs."""
        v = _vista_segueix_model___visor()
        try:
            self.assertTrue(v.aplica_tempo_trams([
                (0.0, 10.0, 120.0, 4, 4),
                (10.0, 30.0, 90.0, 4, 4)]))
            v._focus_editor("tempo", 0)
            v.ed_fam.setText("6/8")
            v._aplica_editor()
            tr = v.tempo_trams[0]
            self.assertEqual(tr.beat_unit, "negra_punt")
            self.assertAlmostEqual(float(tr.bpm), 120.0, places=6)
            self.assertAlmostEqual(float(v.bpm_mostra()), 80.0, places=6)
        finally:
            v.close()

    def test_aplica_general_canvi_compas_conserva_unitat_explicita(self):
        from app import mapa_tempo
        v = _vista_segueix_model___visor()
        try:
            self.assertTrue(v.aplica_tempo_trams([
                mapa_tempo.TramMapa(0.0, 10.0, 120.0, "normal", "4/4", "",
                                    None, "corxera"),
                mapa_tempo.TramMapa(10.0, 30.0, 90.0, "normal", "4/4")]))
            v._focus_editor("tempo", 0)
            v.ed_fam.setText("6/8")
            v._aplica_editor()
            self.assertEqual(v.tempo_trams[0].beat_unit, "corxera")
        finally:
            v.close()

    def test_botons_apliquen_nomes_la_seua_variable(self):
        v = _vista_segueix_model___visor()
        try:
            self.assertTrue(v.aplica_tempo_trams([
                (0.0, 10.0, 120.0, 4, 4),
                (10.0, 20.0, 120.0, 4, 4)]))
            v._focus_editor("tempo", 0)
            # Canviem els tres camps, però apliquem només el BPM.
            v.ed_nom.setText("140")
            v.ed_fam.setText("3/4")
            v.ed_n.setText("4")
            v.ed_bpm_aplica.click()
            self.assertAlmostEqual(float(v.tempo_trams[0].bpm), 140.0,
                                   places=6)
            self.assertEqual(tuple(v.tempo_trams[0][3:]), (4, 4))
            self.assertAlmostEqual(float(v.tempo_trams[0].n or 0), 5.0)
            # Ara només Compàs: BPM i N del model no s'agafen dels camps.
            v._focus_editor("tempo", 0)
            v.ed_nom.setText("200")
            v.ed_fam.setText("3/4")
            v.ed_n.setText("9")
            v.ed_compas_aplica.click()
            self.assertAlmostEqual(float(v.tempo_trams[0].bpm), 140.0,
                                   places=6)
            self.assertEqual(tuple(v.tempo_trams[0][3:]), (3, 4))
            # I només N: el compàs es conserva i el BPM es deriva.
            v._focus_editor("tempo", 0)
            v.ed_fam.setText("7/8")
            v.ed_n.setText("4")
            v.ed_n_aplica.click()
            self.assertEqual(tuple(v.tempo_trams[0][3:]), (3, 4))
            self.assertAlmostEqual(float(v.tempo_trams[0].n or 0), 4.0)
        finally:
            v.close()

    def test_botons_aplica_individuals_tenen_undo(self):
        def estat(t):
            return (tuple(t), t.tipus, t.agrupacio, t.n, t.beat_unit)

        casos = (
            ("bpm", "ed_nom", "140"),
            ("compas", "ed_fam", "6/8"),
            ("agr", "ed_agr", "2+2"),
            ("n", "ed_n", "3"),
        )
        for camp, widget, valor in casos:
            with self.subTest(camp=camp):
                v = _vista_segueix_model___visor()
                try:
                    self.assertTrue(v.aplica_tempo_trams([
                        (0.0, 10.0, 120.0, 4, 4),
                        (10.0, 20.0, 120.0, 4, 4)]))
                    v._focus_editor("tempo", 0)
                    getattr(v, widget).setText(valor)
                    abans = [estat(t) for t in v.tempo_trams]
                    n_abans = len(v._undo_stack)
                    getattr(v, f"ed_{camp}_aplica").click()
                    self.assertEqual(len(v._undo_stack), n_abans + 1)
                    self.assertIsNone(v._undo_pending)
                    self.assertNotEqual(
                        [estat(t) for t in v.tempo_trams], abans)
                    v.undo()
                    self.assertEqual(
                        [estat(t) for t in v.tempo_trams], abans)
                    self.assertIsNone(v._undo_pending)
                finally:
                    v.close()

    def test_botons_fix_i_mobil_conserven_o_mouen_fronteres(self):
        v = _vista_segueix_model___visor()
        try:
            v.aplica_tempo_trams([
                (0.0, 10.0, 120.0, 4, 4),
                (10.0, 20.0, 120.0, 4, 4)])
            v._focus_editor("tempo", 0)
            # Fix: la fi del clip i l'inici del veí no es mouen.
            v.ed_nom.setText("96")
            v.ed_bpm_fix.click()
            self.assertAlmostEqual(float(v.tempo_trams[0].bpm), 96.0, 6)
            self.assertAlmostEqual(float(v.tempo_trams[0].fi), 10.0, 6)
            self.assertAlmostEqual(float(v.tempo_trams[1].ini), 10.0, 6)
            # Mòbil: N fix, BPM/compàs actuals, la frontera es mou.
            v.aplica_tempo_trams([
                (0.0, 10.0, 120.0, 4, 4),
                (10.0, 20.0, 120.0, 4, 4)])
            v._focus_editor("tempo", 0)
            v.ed_n.setText("4")
            v.ed_n_aplica.click()
            self.assertAlmostEqual(float(v.tempo_trams[0].fi), 8.0, 6)
            self.assertAlmostEqual(float(v.tempo_trams[1].ini), 8.0, 6)
            self.assertEqual(v.tempo_trams[0].n, 4.0)
        finally:
            v.close()

    def test_fix_compas_7_4_conserva_bpm_i_recalcula_n(self):
        from app import mapa_tempo
        v = _vista_segueix_model___visor()
        try:
            dur = 23.219938
            v.tempo_trams = [
                mapa_tempo.TramMapa(0.0, dur, 144.703229, "normal", "4/4",
                                    "", 14.0, "negra"),
                mapa_tempo.TramMapa(dur, dur + 20.0, 144.703229, "normal",
                                    "4/4", "", 8.0, "negra")]
            v._focus_editor("tempo", 0)
            v.ed_fam.setText("7/4")
            v.ed_compas_fix.click()
            tr = v.tempo_trams[0]
            self.assertEqual(tr.compassos, "7/4")
            self.assertAlmostEqual(float(tr.bpm), 144.703229, 6)
            self.assertAlmostEqual(float(tr.n), 8.0, 6)
            self.assertAlmostEqual(float(tr.fi), dur, 6)
            self.assertAlmostEqual(float(v.tempo_trams[1].ini), dur, 6)
        finally:
            v.close()

    def test_fix_compas_4_4_en_clip_curt_deriva_bpm(self):
        """2/4 N=1 en 2,043 s → 4/4 imposa N=1 i BPM≈117,454."""
        from app import mapa_tempo
        v = _vista_segueix_model___visor()
        try:
            dur = 2.043356
            v.tempo_trams = [
                mapa_tempo.TramMapa(0.0, dur, 58.726918, "normal", "2/4",
                                    "", 1.0, "negra"),
                mapa_tempo.TramMapa(dur, dur + 20.0, 117.350372, "normal",
                                    "4/4", "", 9.0, "negra")]
            v._focus_editor("tempo", 0)
            v.ed_fam.setText("4/4")
            v.ed_compas_fix.click()
            tr = v.tempo_trams[0]
            self.assertEqual(tr.compassos, "4/4")
            self.assertAlmostEqual(float(tr.n), 1.0, 6)
            self.assertAlmostEqual(float(tr.bpm), 4.0 * 60.0 / dur, 6)
            self.assertAlmostEqual(float(tr.fi), dur, 6)
            self.assertAlmostEqual(float(v.tempo_trams[1].ini), dur, 6)
        finally:
            v.close()

    def test_fix_n_infereix_compas_sense_qm(self):
        """N fix busca compàs que conserve el BPM; no cal QM."""
        from app import mapa_tempo
        v = _vista_segueix_model___visor()
        try:
            dur = 23.219938
            v.tempo_trams = [
                mapa_tempo.TramMapa(0.0, dur, 144.703229, "normal", "4/4",
                                    "", 14.0, "negra"),
                mapa_tempo.TramMapa(dur, dur + 20.0, 144.703229, "normal",
                                    "4/4", "", 8.0, "negra")]
            v.set_snap(True, "qm_beats")
            v.qm_beats = [i * dur / 56.0 for i in range(57)]
            v._focus_editor("tempo", 0)
            v.ed_n.setText("8")
            v.ed_n_fix.click()
            tr = v.tempo_trams[0]
            self.assertEqual(tr.compassos, "7/4")
            self.assertAlmostEqual(float(tr.n), 8.0, 6)
            self.assertAlmostEqual(float(tr.bpm), 144.703229, 6)
            self.assertAlmostEqual(float(tr.fi), dur, 6)
        finally:
            v.close()

    def test_botons_x2_i_div2_recalculen_n_amb_fronteres_fixes(self):
        v = _vista_segueix_model___visor()
        try:
            v.aplica_tempo_trams([
                (0.0, 20.0, 120.0, 4, 4),
                (20.0, 40.0, 120.0, 4, 4)])
            v._focus_editor("tempo", 0)
            v.ed_bpm_x2.click()
            self.assertAlmostEqual(float(v.tempo_trams[0].bpm), 240.0, 6)
            self.assertAlmostEqual(float(v.tempo_trams[0].n), 20.0, 6)
            self.assertAlmostEqual(float(v.tempo_trams[0].fi), 20.0, 6)
            v._focus_editor("tempo", 0)
            v.ed_bpm_div2.click()
            self.assertAlmostEqual(float(v.tempo_trams[0].bpm), 120.0, 6)
            self.assertAlmostEqual(float(v.tempo_trams[0].n), 10.0, 6)
            self.assertAlmostEqual(float(v.tempo_trams[0].fi), 20.0, 6)
        finally:
            v.close()

    def test_fix_bpm_adapta_n_i_compas(self):
        from app import mapa_tempo
        v = _vista_segueix_model___visor()
        try:
            dur = 23.219938
            v.tempo_trams = [
                mapa_tempo.TramMapa(0.0, dur, 144.703229, "normal", "4/4",
                                    "", 14.0, "negra"),
                mapa_tempo.TramMapa(dur, dur + 20.0, 144.703229, "normal",
                                    "4/4", "", 8.0, "negra")]
            v._focus_editor("tempo", 0)
            # 126.615... amb 7/8 dona N=14; amb 4/4 no dona N enter.
            v.ed_nom.setText("126.615325")
            v.ed_bpm_fix.click()
            tr = v.tempo_trams[0]
            self.assertEqual(tr.compassos, "7/8")
            self.assertAlmostEqual(float(tr.n), 14.0, 6)
            self.assertAlmostEqual(float(tr.bpm), 126.615325, 6)
        finally:
            v.close()

    def test_fix_bpm_impossible_rebutja_sense_canvi(self):
        from app import mapa_tempo
        v = _vista_segueix_model___visor()
        try:
            dur = 23.219938
            v.tempo_trams = [
                mapa_tempo.TramMapa(0.0, dur, 144.703229, "normal", "4/4",
                                    "", 14.0, "negra"),
                mapa_tempo.TramMapa(dur, dur + 20.0, 144.703229, "normal",
                                    "4/4", "", 8.0, "negra")]
            abans = [(t.ini, t.fi, t.bpm, t.compassos, t.n)
                     for t in v.tempo_trams]
            v._focus_editor("tempo", 0)
            v.ed_nom.setText("150.000")
            v.ed_bpm_fix.click()
            self.assertEqual(
                [(t.ini, t.fi, t.bpm, t.compassos, t.n)
                 for t in v.tempo_trams], abans)
        finally:
            v.close()

    def test_mobil_desactivat_a_l_ultim_clip(self):
        v = _vista_segueix_model___visor()
        try:
            v._focus_editor("tempo", 1)
            self.assertFalse(v.ed_bpm_aplica.isEnabled())
            self.assertFalse(v.ed_compas_aplica.isEnabled())
            self.assertFalse(v.ed_n_aplica.isEnabled())
            self.assertTrue(v.ed_bpm_fix.isEnabled())
            self.assertTrue(v.ed_compas_fix.isEnabled())
            self.assertTrue(v.ed_n_fix.isEnabled())
        finally:
            v.close()

    def test_aplica_error_i_no_op_no_deixen_undo(self):
        def estat(t):
            return (tuple(t), t.tipus, t.agrupacio, t.n, t.beat_unit)

        v = _vista_segueix_model___visor()
        try:
            self.assertTrue(v.aplica_tempo_trams([
                (0.0, 10.0, 120.0, 4, 4),
                (10.0, 20.0, 120.0, 4, 4)]))
            v._focus_editor("tempo", 0)
            abans = [estat(t) for t in v.tempo_trams]
            n_abans = len(v._undo_stack)
            # Error de validació: ni canvi ni marca d'undo penjada.
            v.ed_n.setText("1.5")
            v.ed_n_aplica.click()
            self.assertEqual([estat(t) for t in v.tempo_trams], abans)
            self.assertEqual(len(v._undo_stack), n_abans)
            self.assertIsNone(v._undo_pending)
            # No-op: aplicar el mateix BPM tampoc no crea un pas d'undo.
            v.ed_nom.setText("120")
            v.ed_bpm_aplica.click()
            self.assertEqual([estat(t) for t in v.tempo_trams], abans)
            self.assertEqual(len(v._undo_stack), n_abans)
            self.assertIsNone(v._undo_pending)
        finally:
            v.close()

    def test_editor_rebutja_metre_invalid_sense_mutar_model(self):
        v = _vista_segueix_model___visor()
        abans = [tuple(t) for t in v.tempo_trams]
        v.ed_nom.setText("120")
        v.ed_fam.setText("4/16")
        v._aplica_editor_tempo(0)
        self.assertEqual([tuple(t) for t in v.tempo_trams], abans)
        v.close()

    def test_edita_tempo_rebutja_bpm_invalid_sense_mutar_model(self):
        v = _vista_segueix_model___visor()
        abans = [tuple(t) for t in v.tempo_trams]
        self.assertFalse(v.edita_tempo_objectiu(0, float("nan"), 4, 4))
        self.assertEqual([tuple(t) for t in v.tempo_trams], abans)
        v.close()

    def test_edita_tempo_amb_compas_nou_mou_la_fi(self):
        v = _vista_segueix_model___visor()
        try:
            trams = [(0.0, 10.0, 120.0, 4, 4), (10.0, 30.0, 90.0, 3, 4),
                     (30.0, 40.0, 120.0, 4, 4)]
            self.assertTrue(v.aplica_tempo_trams(trams))
            self.assertTrue(v.canvia_unitat_tram(1, "corxera"))
            self.assertTrue(v.edita_tempo_objectiu(1, 90.0, 7, 8))
            self.assertEqual(v.tempo_trams[1][3:], (7, 8))
            self.assertAlmostEqual(v.tempo_trams[1][2], 90.0, places=6)
            self.assertAlmostEqual(v.tempo_trams[1][1], 33.333333, places=5)
            self.assertAlmostEqual(v.tempo_trams[2][0], 33.333333, places=5)
        finally:
            v.close()



    def test_edita_tempo_repara_amb_bpm_enter(self):
        v = _vista_segueix_model___visor()
        capt = {}
        o_add, o_exec, o_cb = (QMessageBox.addButton, QMessageBox.exec_,
                               QMessageBox.clickedButton)

        def fake_add(self, *a):
            b = o_add(self, *a)
            try:
                capt[b.text()] = b
            except Exception:  # noqa: BLE001
                pass
            return b

        QMessageBox.addButton = fake_add
        QMessageBox.exec_ = lambda self: 0
        QMessageBox.clickedButton = lambda self: next(
            (b for txt, b in capt.items() if txt.startswith("Ajusta BPM")),
            None)
        try:
            trams = [(0.0, 10.0, 120.0, 4, 4), (10.0, 30.0, 90.0, 3, 4),
                     (30.0, 40.0, 120.0, 4, 4)]
            self.assertTrue(v.aplica_tempo_trams(trams))
            self.assertTrue(v.canvia_unitat_tram(1, "corxera"))
            self.assertTrue(v.edita_tempo_objectiu(1, 90.0, 7, 8))
            tram = v.tempo_trams[1]
            self.assertEqual(tram[3:], (7, 8))
            n = tm._compassos_del_tram(tram, 1)
            self.assertAlmostEqual(n, round(n), places=6)
        finally:
            QMessageBox.addButton, QMessageBox.exec_, QMessageBox.clickedButton = (
                o_add, o_exec, o_cb)
            v.close()


class TestFuzzerReglesIVista(_vista_segueix_model___Base):
    """Tongada pseudo-aleatòria, amb seeds FIXOS (reproduïble, no flaky)."""

    def _tongada(self, seed, n):
        r = random.Random(seed)
        v = _vista_segueix_model___visor()
        for pas in range(n):
            nom, op = _ops(r)
            try:
                op(v)
            except Exception as e:          # noqa: BLE001
                self.fail(f"seed {seed} pas {pas}: l'operacio ha petat: "
                          f"{type(e).__name__}: {e}")
            self._app.processEvents()       # com la GUI: buida els renders diferits
            fall = _viola_regles(v) + _viola_vista(v)
            self.assertFalse(
                fall, f"seed {seed} pas {pas} ({nom}): violacio de regla/vista: "
                      f"{fall}")
        return v

    def test_tongada_llarga(self):
        """Seeds 9 i 15: són els que **detecten** el bug del gest (la vista es
        quedava amb la posició previsual). Verificat per mutació — no els
        traguis ni rebaixis `n` per davall de 60 (el cas ix al pas 56 / 48)."""
        for seed in (9, 15):
            self._tongada(seed, 60)

    def test_tongada_general(self):
        for seed in (1, 2):
            self._tongada(seed, 40)

    def test_tongada_amplia(self):
        """Fase 2: ≥ 20 seeds deterministes, n=30 (no flaky)."""
        for seed in range(1, 21):
            self._tongada(seed, 30)


class TestElsDosBugsDeLaRonda12h(_vista_segueix_model___Base):
    """Els dos casos concrets que van fer dir «el visor no actualitza bé»."""

    def test_afegir_un_acord_es_pinta_a_l_instant(self):
        v = _vista_segueix_model___visor()
        n = len(v.acords)
        v._afegeix_a_la_posicio("chord", 25.0)
        self.assertEqual(len(v.acords), n + 1)
        # SENSE processEvents: l'alta ha de pintar-se ja (el bug era aquest)
        self.assertEqual(len(v.timeline._chord_items), n + 1,
                         "l'acord nou no s'ha pintat al timeline")
        self._app.processEvents()
        self.assertFalse(_viola_vista(v), _viola_vista(v))

    def test_afegir_una_seccio_es_pinta_a_l_instant(self):
        v = _vista_segueix_model___visor()
        n = len(v.seccions)
        v._afegeix_a_la_posicio("section", 22.0)
        self.assertEqual(len(v.seccions), n + 1)
        self.assertEqual(len(v.timeline._section_items), n + 1)
        self.assertFalse(_viola_vista(v), _viola_vista(v))

    def test_la_primitiva_d_afegir_tambe_refresca(self):
        """Cap camí (ni els futurs) no s'ha de poder oblidar de refrescar."""
        v = _vista_segueix_model___visor()
        n = len(v.acords)
        v._afegeix_acord(25.0, "G")
        self.assertEqual(len(v.timeline._chord_items), n + 1)

    def test_gest_arrossegament_acaba_quadrant_amb_el_model(self):
        v = _vista_segueix_model___visor()
        i = 1
        ini, fi = float(v.seccions[i][0]), float(v.seccions[i][1])
        v.timeline._on_section_body_drag(i, ini + 7, fi + 7)
        v.timeline._emit_edit_finished()     # el contracte del release de la GUI
        self._app.processEvents()
        self.assertFalse(_viola_vista(v), _viola_vista(v))
        self.assertFalse(_viola_regles(v), _viola_regles(v))

    def test_estirar_una_vora_acaba_quadrant(self):
        v = _vista_segueix_model___visor()
        v.timeline._on_chord_end_changed(0, 25.0)
        v.timeline._emit_edit_finished()
        self._app.processEvents()
        self.assertFalse(_viola_vista(v), _viola_vista(v))


def _vista_segueix_model_tearDownModule():
    import _qt_neteja
    _qt_neteja.processa_esborrats()

# ══════════════════════════════════════════════════════════════════════════
# ORIGEN: test_zoom_rebuild.py
# ══════════════════════════════════════════════════════════════════════════
"""Regressió: reconstruir els items del timeline NO ha de perdre el ZOOM.

`set_data` (undo, editar/renombrar des de l'editor, enganxar, edicions MCP…)
reconstrueix tots els items. Si els items nous no reben la VISTA ACTUAL
(`_view_left`), es pinten com si la vista comencés a 0 → amb zoom, el clip
«salta» fora de vista i sembla que es perd el focus. Aquest test fixa
l'invariant: tot item reconstruït ha de portar la `_view_left` del timeline.
"""


_zoom_rebuild__ACORDS = "0.0,2.0,C\n2.0,4.5,Am\n4.5,7.0,F\n7.0,10.0,G\n10.0,20.0,C\n"
_zoom_rebuild__SECCIONS = ("inici_s,fi_s,durada_s,lletra,família,compas_ini,compas_fi\n"
            "0.0,10.0,10.0,A,A,1.1,5.1\n"
            "10.0,20.0,10.0,B,B,5.1,10.1\n")


def _zoom_rebuild___visor():
    td = tempfile.mkdtemp()
    wav = os.path.join(td, "tema.wav")
    out = os.path.join(td, "AUTOCHORDS_tema")
    os.makedirs(out)
    with wave.open(wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * 44100 * 20)
    ca = os.path.join(out, "acords.csv")
    sa = os.path.join(out, "estructura_ABC.csv")
    with open(ca, "w", encoding="utf-8") as f:
        f.write(_zoom_rebuild__ACORDS)
    with open(sa, "w", encoding="utf-8") as f:
        f.write(_zoom_rebuild__SECCIONS)
    v = visor_mod.Visor(wav, ca, sa, bpm=120, bpb=4, tempo_fix=True)
    v.td, v.sortida = td, out
    return v


class _zoom_rebuild___Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = visor_mod.QApplication.instance() or visor_mod.QApplication([])


class TestZoomRebuild(_zoom_rebuild___Base):
    def _zoom(self, v, kind, idx):
        v.resize(1200, 700)
        v.timeline.select_clip(kind, idx)
        v.timeline.zoom_selection()
        self.assertNotAlmostEqual(v.timeline._view_left, 0.0,
                                  msg="cal que hi hagi zoom per provar-ho")

    def test_set_data_mante_la_vista_als_items(self):
        """Tots els items reconstruïts han de portar la `_view_left` del timeline."""
        for kind in ("chord", "section"):
            v = _zoom_rebuild___visor()
            try:
                self._zoom(v, kind, 1)
                vl = v.timeline._view_left
                v.timeline.set_data(v.acords, v.seccions)   # reconstrucció
                items = (v.timeline._chord_items if kind == "chord"
                         else v.timeline._section_items)
                self.assertTrue(items)
                for it in items:
                    self.assertAlmostEqual(it._view_left, vl, places=9,
                                           msg=f"{kind}: item sense la vista")
            finally:
                v.close()

    def test_renombrar_no_mou_el_clip(self):
        """El símptoma real: en reanomenar (Aplica) el clip NO ha de saltar."""
        for kind in ("chord", "section"):
            v = _zoom_rebuild___visor()
            try:
                self._zoom(v, kind, 1)
                arr = (v.timeline._chord_by_idx if kind == "chord"
                       else v.timeline._section_by_idx)
                abans = arr[1].boundingRect()
                v._ed_kind, v._ed_idx = kind, 1
                v.ed_nom.setText("Am7" if kind == "chord" else "A2")
                v._aplica_editor()
                arr2 = (v.timeline._chord_by_idx if kind == "chord"
                        else v.timeline._section_by_idx)
                despres = arr2[1].boundingRect()
                self.assertAlmostEqual(despres.x(), abans.x(), places=6,
                                       msg=f"{kind}: el clip s'ha mogut de lloc")
            finally:
                v.close()

    def test_zoom_in_out_mante_la_vista_als_items(self):
        """Zoom amb els botons +/− també ha de propagar la vista a tots els items."""
        v = _zoom_rebuild___visor()
        try:
            v.timeline.set_position(5.0)     # centra el zoom lluny de t=0
            v.timeline.zoom_in()
            v.timeline.zoom_in()
            vl = v.timeline._view_left
            self.assertNotAlmostEqual(vl, 0.0)
            for it in v.timeline._chord_items + v.timeline._section_items:
                self.assertAlmostEqual(it._view_left, vl, places=9)
        finally:
            v.close()


class TestProjecteAssociat(_Base):
    """Un àudio amb projecte propi: carregar-lo o sobreescriure'l (mai un error)."""

    def _crea(self, f, wav, nom="Projecte1"):
        return _projectes_gui___obre_wav(f, wav, nom)

    def test_detecta_la_carpeta_germana(self):
        f = _projectes_gui___finestra()
        wav = _projectes_gui___wav()
        p = self._crea(f, wav)
        trobat = f._projecte_associat(wav)
        self.assertIsNotNone(trobat)
        self.assertEqual(trobat.carpeta, p.carpeta)

    def test_detecta_pels_recents_si_es_en_un_altre_lloc(self):
        f = _projectes_gui___finestra()
        wav_dir = tempfile.mkdtemp()
        wav = os.path.join(wav_dir, "tema.wav")
        _wav(wav, 1.0)
        p = projecte.Projecte.crea(os.path.join(self.td, "Altra"), wav)
        f.recents = [p.ruta_acproj]
        trobat = f._projecte_associat(wav)
        self.assertIsNotNone(trobat, "s'ha de trobar pels recents")
        self.assertEqual(trobat.carpeta, p.carpeta)

    def test_carrega_per_defecte_offscreen_i_no_trenca_el_model(self):
        f = _projectes_gui___finestra()
        wav = _projectes_gui___wav()
        p = self._crea(f, wav)
        # Edició «manual» del projecte: un acord diferent.
        with open(os.path.join(p.carpeta, "acords.csv"), "w",
                  encoding="utf-8") as fh:
            fh.write("0.00,2.00,Z\n")
        # Tornem a obrir el mateix àudio: offscreen → carrega (no sobreescriu).
        with patch.object(QFileDialog, "getOpenFileName",
                          return_value=(wav, "")):
            f.tria_wav()
        self.assertEqual(f.projecte.carpeta, p.carpeta)
        self.assertEqual(f.visor_ref.acords[0].nom, "Z",
                         "ha de manar el projecte, no l'àudio")

    def test_no_sobrescriu_si_l_audio_es_la_copia_de_treball(self):
        f = _projectes_gui___finestra()
        wav = _projectes_gui___wav()
        p = self._crea(f, wav)
        intern = p.ruta_audio()
        self.assertTrue(f._audio_dins_projecte(intern, p.carpeta))
        with patch.object(f, "_projecte_associat", return_value=p), \
                patch.object(f, "_pregunta_projecte_existent",
                             return_value="sobrescriu"), \
                patch.object(app_main.plataforma, "a_la_paperera") as paperera, \
                patch.object(f, "avisa") as avis:
            with patch.object(QFileDialog, "getOpenFileName",
                              return_value=(intern, "")):
                f.tria_wav()
        paperera.assert_not_called()
        self.assertTrue(avis.called)
        self.assertTrue(os.path.isfile(intern), "l'original no s'ha de tocar")

    def test_audio_dins_projecte_resol_enllacos(self):
        f = _projectes_gui___finestra()
        p = self._crea(f, _projectes_gui___wav())
        enllac = os.path.join(self.td, "enllac_al_projecte.wav")
        try:
            os.symlink(p.ruta_audio(), enllac)
        except (OSError, NotImplementedError):
            self.skipTest("el sistema no permet enllaços simbòlics")
        self.assertTrue(f._audio_dins_projecte(enllac, p.carpeta))

    def test_sobreescriu_deixa_la_carpeta_neta(self):
        f = _projectes_gui___finestra()
        wav = _projectes_gui___wav()
        p = self._crea(f, wav)
        carp = p.carpeta
        # Restes d'una sessió anterior (derivats i anàlisi crua).
        os.makedirs(os.path.join(carp, "wavs_acords"), exist_ok=True)
        open(os.path.join(carp, "wavs_acords", "vell.wav"), "wb").close()
        os.makedirs(os.path.join(carp, "analisi"), exist_ok=True)
        with open(os.path.join(carp, "acords.csv"), "w", encoding="utf-8") as fh:
            fh.write("0.00,1.00,Z\n")
        # La barra encara mostra el tempo vell: no s'ha d'heretar al projecte
        # recreat (BPM, compàs ni offset).
        f.bpm.setText("117.0")
        f.bpb.setText("3/4")

        def _fake_paperera(ruta):
            shutil.rmtree(ruta, ignore_errors=True)
            return True

        with patch.object(f, "_pregunta_projecte_existent",
                          return_value="sobreescriu"), \
                patch.object(app_main.plataforma, "a_la_paperera", _fake_paperera):
            with patch.object(QFileDialog, "getOpenFileName",
                              return_value=(wav, "")):
                f.tria_wav()

        self.assertEqual(f.projecte.carpeta, carp)
        for nom in ("acords.csv", "estructura_ABC.csv", "mapa_tempo.csv"):
            self.assertTrue(os.path.isfile(os.path.join(carp, nom)), nom)
        self.assertFalse(os.path.exists(os.path.join(carp, "wavs_acords")),
                         "els derivats vells no poden quedar")
        self.assertFalse(os.path.exists(os.path.join(carp, "analisi")),
                         "l'anàlisi crua vella no pot quedar")
        with open(os.path.join(carp, "acords.csv"), encoding="utf-8") as fh:
            self.assertEqual(fh.read().strip(), "0.000000,2.000000,N",
                             "el model s'ha de reinicialitzar")
        with open(os.path.join(carp, "mapa_tempo.csv"), encoding="utf-8") as fh:
            self.assertEqual(
                fh.read().splitlines()[1],
                "0.000000,2.000000,120.000000,normal,4/4,,,negra",
                "el mapa nou no pot heretar el tempo vell")
        self.assertEqual(f.bpm.text(), "120.000")
        self.assertEqual(f._bpb_val(), 4)

    def test_projecte_nou_serveix_per_exportar_sense_analitzar(self):
        f = _projectes_gui___finestra()
        wav = _projectes_gui___wav()
        p = self._crea(f, wav)
        self.assertTrue(f.a_exporta.isEnabled(), "Exporta WAV's ha d'estar actiu")
        self.assertTrue(f.a_exporta_part.isEnabled(),
                        "Exporta partitura ha d'estar actiu")
        self.assertTrue(f.a_exporta_audio.isEnabled(),
                        "Exporta àudio ha d'estar actiu")
        # Flux MANUAL: l'usuari reanomena el clip «N» a «C» (sense analitzar).
        self.assertTrue(f.visor_ref._renomena_acords([0], "C"))
        res = pipeline.exporta_total(
            csv_ac=os.path.join(p.carpeta, "acords.csv"), csv_seg=None,
            sortida=p.carpeta, bpm=120.0, bpb=4, sr=44100,
            log=lambda *_: None, tempo_fix=True, amb_estructura=True,
            total_s=2.0,
            acords=f.visor_ref.acords, seccions=f.visor_ref.seccions,
            mapa_tempo=list(f.visor_ref.tempo_trams))
        self.assertEqual(res["n_acords_wavs"], 1)
        self.assertEqual(res["n_estructura_wavs"], 1)
        self.assertTrue(any("C" in n for n in
                            os.listdir(os.path.join(p.carpeta, "wavs_acords"))))

    def test_exportar_amb_nomes_N_dona_un_missatge_clar(self):
        f = _projectes_gui___finestra()
        p = _projectes_gui___obre_wav(f, _projectes_gui___wav())
        with self.assertRaises(RuntimeError) as ctx:
            pipeline.exporta_total(
                csv_ac=os.path.join(p.carpeta, "acords.csv"), csv_seg=None,
                sortida=p.carpeta, bpm=120.0, bpb=4, sr=44100,
                log=lambda *_: None, tempo_fix=True, amb_estructura=True,
                total_s=2.0,
                acords=f.visor_ref.acords, seccions=f.visor_ref.seccions)
        self.assertIn("cap acord per exportar", str(ctx.exception))
        self.assertNotIn("Chordino", str(ctx.exception))


class TestProteccionsDocument(unittest.TestCase):
    """El cru viatja dins el `.acproj`: lectura tolerant, límit i `.bak`."""

    def setUp(self):
        self.td = tempfile.mkdtemp()

    def _projecte(self):
        wav = os.path.join(self.td, "tema.wav")
        _wav(wav, 1.0)
        return projecte.Projecte.crea(os.path.join(self.td, "P"), wav)

    def test_cru_malmes_no_impedeix_obrir(self):
        p = self._projecte()
        p.dades["analisi"] = "això no és un diccionari"
        p.desa()
        p2 = projecte.Projecte.obre(p.ruta_acproj)
        self.assertNotIn("analisi", p2.dades)
        self.assertTrue(os.path.isfile(p2.ruta_csv_acords()))

    def test_cru_amb_entrades_dolentes_es_neteja(self):
        p = self._projecte()
        p.dades["analisi"] = {"data": "x",
                              "chords": [[0.0, "C"], ["no", "G"], [1.0]],
                              "segments": [[0.0, 1.0, 0, "A"], [1, 2]]}
        p.desa()
        p2 = projecte.Projecte.obre(p.ruta_acproj)
        ana = p2.dades["analisi"]
        self.assertEqual(ana["chords"], [[0.0, "C"]])
        self.assertEqual(ana["segments"], [[0.0, 1.0, 0, "A"]])

    def test_cru_massa_gran_es_descarta(self):
        p = self._projecte()
        gross = {"chords": [[i * 0.01, "C"] for i in range(60000)]}
        p.dades["analisi"] = gross
        p.desa()
        p2 = projecte.Projecte.obre(p.ruta_acproj)
        self.assertNotIn("analisi", p2.dades)

    def test_bpm_only_no_deixa_caché_i_el_tempo_es_conserva(self):
        p = self._projecte()
        p.dades["tempo"]["bpm"] = 144.5
        p.dades["analisi"] = {"bpm": 144.5, "bpb": 4,
                              "chords": [], "segments": []}
        p.desa()
        p2 = projecte.Projecte.obre(p.carpeta)
        self.assertNotIn("analisi", p2.dades)
        self.assertEqual(p2.dades["tempo"]["bpm"], 144.5)

    def test_saneja_analisi_detecta_el_limit(self):
        petit = {"chords": [[0.0, "C"]]}
        self.assertIsNotNone(projecte.saneja_analisi(petit))
        self.assertIsNone(projecte.saneja_analisi({}))
        self.assertIsNone(projecte.saneja_analisi({"bpm": 120, "bpb": 4}))
        self.assertIsNone(projecte.saneja_analisi({"chords": "x"}))

    def test_desa_deixa_la_copia_bak(self):
        p = self._projecte()
        p.dades["nom"] = "primer"
        p.desa()
        p.dades["nom"] = "segon"
        p.desa()
        bak = p.ruta_acproj + ".bak"
        self.assertTrue(os.path.isfile(bak), "ha de quedar la còpia anterior")
        with open(bak, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["nom"], "primer")
        with open(p.ruta_acproj, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["nom"], "segon")


# ── Anàlisi guiat: diàlegs + flux de l'assistent ──────────


class TestOpcionsRangBpm(unittest.TestCase):
    """Pestanya BPM: avís de rang estret + botó de valors recomanats."""

    def setUp(self):
        self._app = QApplication.instance() or QApplication([])

    def test_defectes_bpm_ampliats(self):
        from app import opcions
        b = opcions.DEFECTES["bpm"]
        self.assertEqual((b["min"], b["max"], b["pref_min"],
                          b["pref_max"]), (40, 200, 85, 150))

    def test_avisa_rang_estret(self):
        d = dialegs.DialegOpcions(None, tab="bpm", opcions={
            "bpm": {"motor": "consens", "min": 50, "max": 100,
                    "pref_min": 50, "pref_max": 100}})
        self.assertIn("50–100", d.lb_rang.text())
        d.deleteLater()

    def test_valors_recomanats(self):
        d = dialegs.DialegOpcions(None, tab="bpm", opcions={
            "bpm": {"motor": "consens", "min": 50, "max": 100,
                    "pref_min": 50, "pref_max": 100}})
        d._bpm_recomanat()
        c = d._controls["bpm"]
        self.assertEqual((c["min"].value(), c["max"].value(),
                          c["pref_min"].value(), c["pref_max"].value()),
                         (40, 200, 85, 150))
        self.assertEqual(d.lb_rang.text(), "")
        d.deleteLater()

    def test_preferit_fora_del_rang(self):
        d = dialegs.DialegOpcions(None, tab="bpm", opcions={
            "bpm": {"motor": "nostre", "min": 60, "max": 180,
                    "pref_min": 100, "pref_max": 260}})
        self.assertIn("preferit", d.lb_rang.text())
        d.deleteLater()


class TestDialegTempoPerTrams(unittest.TestCase):
    """Diàleg «Detecta el tempo per trams»: valors per defecte i extrems."""

    def setUp(self):
        self._app = QApplication.instance() or QApplication([])

    def test_valors_per_defecte(self):
        d = dialegs.DialegTempoPerTrams(None, durada=180.0)
        # Defecte robust per a tot el corpus: qm_beats + v2, marge 80 ms,
        # cada 62 i fusió 0,500 % (la resta de paràmetres no s'usa en v2).
        self.assertEqual(d.valors(), (62, 0.005))
        self.assertEqual(d.unitat(), "negra")
        self.assertEqual(d.motor(), "qm_beats")
        self.assertEqual(d.abast(), "tot")
        self.assertAlmostEqual(d.sensibilitat(), 50.0)
        self.assertEqual(d.mode(), "v2")
        self.assertEqual(d.sp_tol.value(), 500)
        self.assertAlmostEqual(d.tolerancia_ms(), 80.0)
        self.assertEqual(d.min_compassos(), 2)
        self.assertGreaterEqual(d.max_compassos(), d.min_compassos())
        self.assertIn("180.00", d.lb_info.text())
        d.deleteLater()

    def test_camps_actius_segons_mode(self):
        d = dialegs.DialegTempoPerTrams(None, durada=60.0)
        modes = [d.cb_mode.itemData(i) for i in range(d.cb_mode.count())]
        self.assertEqual(modes, ["adaptatiu", "fixa", "encaix", "v2"])
        # Per defecte: v2 → deriva/mín/màx actius; cada/fusió no.
        self.assertEqual(d.mode(), "v2")
        for w in (d.sp_cada, d.sp_tol):
            self.assertFalse(w.isEnabled())
        for w in (d.sp_eps, d.sp_min, d.sp_max):
            self.assertTrue(w.isEnabled())
        d.sp_sens.setValue(80)
        self.assertAlmostEqual(d.sensibilitat(), 80.0)
        d.sp_cada.setValue(8)
        self.assertEqual(d.valors()[0], 8)
        d.sp_tol.setValue(5)
        self.assertAlmostEqual(d.valors()[1], 0.00005, places=9)
        # Adaptativa → deriva/mín/màx actius; cada/fusió no.
        d.cb_mode.setCurrentIndex(d.cb_mode.findData("adaptatiu"))
        self.assertEqual(d.mode(), "adaptatiu")
        for w in (d.sp_eps, d.sp_min, d.sp_max):
            self.assertTrue(w.isEnabled())
        for w in (d.sp_cada, d.sp_tol):
            self.assertFalse(w.isEnabled())
        d.sp_eps.setValue(60)
        self.assertAlmostEqual(d.tolerancia_ms(), 60.0)
        d.sp_min.setValue(10)
        self.assertEqual(d.min_compassos(), 10)
        self.assertGreaterEqual(d.max_compassos(), 10)
        # Encaixa → com graella fixa.
        d.cb_mode.setCurrentIndex(d.cb_mode.findData("encaix"))
        self.assertEqual(d.mode(), "encaix")
        for w in (d.sp_cada, d.sp_tol):
            self.assertTrue(w.isEnabled())
        for w in (d.sp_eps, d.sp_min, d.sp_max):
            self.assertFalse(w.isEnabled())
        # Classificador v2 → deriva/mín/màx; cada/fusió no.
        d.cb_mode.setCurrentIndex(d.cb_mode.findData("v2"))
        self.assertEqual(d.mode(), "v2")
        for w in (d.sp_eps, d.sp_min, d.sp_max):
            self.assertTrue(w.isEnabled())
        for w in (d.sp_cada, d.sp_tol):
            self.assertFalse(w.isEnabled())
        self.assertIn("Classificador v2", d.lb_mode_ajuda.text())
        # Rang de fusió ampliat: 0–1,000 %.
        d.sp_tol.setValue(1000)
        self.assertAlmostEqual(d.valors()[1], 0.01, places=9)
        d.deleteLater()

    def test_valors_al_extrem_i_fusio_acotada(self):
        d = dialegs.DialegTempoPerTrams(None, durada=60.0, cada=1,
                                        tolerancia=5.5)
        cada, tol = d.valors()
        self.assertEqual(cada, 1)
        # La fusió s'acota a 1,0 % com a màxim (rang 0–1,000 %).
        self.assertAlmostEqual(tol, 0.01, places=9)
        d.deleteLater()

    def test_abast_clip_i_motor(self):
        d = dialegs.DialegTempoPerTrams(
            None, durada=60.0, te_clip=True,
            clip_info={"idx": 2, "ini": 10.0, "fi": 20.0})
        abasts = [d.cb_abast.itemData(i)
                  for i in range(d.cb_abast.count())]
        self.assertEqual(abasts, ["tot", "clip"])
        self.assertEqual(d.abast(), "clip")
        self.assertEqual(d.motor(), "qm_beats")
        d.cb_motor.setCurrentIndex(d.cb_motor.findData("qm_beats"))
        self.assertEqual(d.motor(), "qm_beats")
        d.sp_sens.setValue(80)
        self.assertAlmostEqual(d.sensibilitat(), 80.0)
        d.deleteLater()

    def test_abast_sense_clip_no_ofereix_clip(self):
        d = dialegs.DialegTempoPerTrams(None, durada=60.0, te_clip=False)
        abasts = [d.cb_abast.itemData(i)
                  for i in range(d.cb_abast.count())]
        self.assertEqual(abasts, ["tot"])
        self.assertEqual(d.abast(), "tot")
        d.deleteLater()

    def test_motors_disponibles_i_default(self):
        d = dialegs.DialegTempoPerTrams(None, durada=60.0)
        motors = [d.cb_motor.itemData(i)
                  for i in range(d.cb_motor.count())]
        self.assertEqual(motors, ["qm", "qm_beats", "nostre", "auto"])
        # Per defecte qm_beats: només beats, sense downbeats.
        self.assertEqual(d.motor(), "qm_beats")
        d.cb_motor.setCurrentIndex(d.cb_motor.findData("qm_beats"))
        self.assertEqual(d.motor(), "qm_beats")
        d.deleteLater()

    def test_unitat_del_detector_es_filtra_i_es_pot_triar(self):
        d = dialegs.DialegTempoPerTrams(
            None, durada=60.0, num=3, den=8,
            unit="negra_punt")
        self.assertEqual(d.unitat(), "negra_punt")
        opcions = [d.cb_unitat.itemData(i)
                   for i in range(d.cb_unitat.count())]
        self.assertIn("corxera", opcions)
        self.assertIn("negra_punt", opcions)
        d.cb_unitat.setCurrentIndex(d.cb_unitat.findData("corxera"))
        self.assertEqual(d.unitat(), "corxera")
        d.deleteLater()

    def test_fil_tempo_cancel_lat_atura_abans_de_detectar(self):
        from app import feines
        vist = []
        fil = feines.FilTempoTrams(
            "no-existeix.wav", 10.0, 4, 4, 4, 0.005, motor="qm",
            sensibilitat=50.0, beat_unit="negra")
        fil.cancelat.connect(lambda: vist.append(1))
        fil.cancel_la()
        fil.run()
        self.assertEqual(vist, [1])

    def test_progres_tempo_mostra_estat_i_cancel_lat(self):
        d = dialegs.DialegProgresTempo(None)
        self.assertEqual(d.lb_temps.text(), "0 s")
        d.set_missatge("beats: motor QM")
        self.assertIn("QM", d.lb_estat.text())
        vist = []
        d.cancelat.connect(lambda: vist.append(1))
        d.bt_cancel.click()
        self.assertEqual(vist, [1])
        self.assertFalse(d.bt_cancel.isEnabled())
        self.assertIn("Aturant", d.lb_estat.text())
        d.marca_acabat()
        d.close()
        d.deleteLater()

    def test_un_sol_tram_usa_qm_beats_v2_per_defecte(self):
        d = dialegs.DialegTempoPerTrams(
            None, durada=60.0, num=6, den=8, unit="negra_punt",
            un_sol_tram=True)
        self.assertEqual(d.motor(), "qm_beats")
        self.assertEqual(d.mode(), "v2")
        self.assertEqual(d.valors(), (62, 0.005))
        self.assertEqual(d.unitat(), "negra_punt")
        self.assertAlmostEqual(d.tolerancia_ms(), 80.0)
        self.assertEqual(d.sp_tol.value(), 500)
        d.deleteLater()

    def test_dialeg_marcador_te_tots_els_tipus_i_camps(self):
        d = dialegs.DialegMarcador(
            None, num=6, den=8, unit="negra_punt", pos=3.5)
        tipus = [d.cb_tipus.itemData(i) for i in range(d.cb_tipus.count())]
        self.assertEqual(tipus, [
            "marcador", "seccio", "inici_analisi", "final_analisi",
            "compas"])
        self.assertEqual(d.tipus(), "marcador")
        d.ed_text.setText("Anotació")
        self.assertEqual(d.resultat()["text"], "Anotació")
        d.cb_tipus.setCurrentIndex(d.cb_tipus.findData("seccio"))
        self.assertEqual(d.resultat()["tipus"], "seccio")
        d.cb_tipus.setCurrentIndex(d.cb_tipus.findData("inici_analisi"))
        self.assertNotIn("text", d.resultat())
        d.cb_tipus.setCurrentIndex(d.cb_tipus.findData("compas"))
        self.assertEqual(d.resultat(), {
            "tipus": "compas", "num": 6, "den": 8,
            "unit": "negra_punt"})
        d.deleteLater()

    def test_dialeg_marcador_compas_filtra_unitats(self):
        d = dialegs.DialegMarcadorCompas(
            None, num=6, den=8, unit="negra_punt")
        self.assertEqual(d.resultat(), (6, 8, "negra_punt"))
        d.sp_num.setValue(4)
        d.cb_den.setCurrentIndex(d.cb_den.findData(4))
        self.assertEqual(d.num_den(), (4, 4))
        self.assertIn("negra", [d.cb_unit.itemData(i)
                                for i in range(d.cb_unit.count())])
        d.deleteLater()

    def test_6_8_per_defecte_segueix_negra_amb_punt(self):
        d = dialegs.DialegTempoPerTrams(None, durada=60.0, num=6, den=8)
        self.assertEqual(d.unitat(), "negra_punt")
        d.deleteLater()


class _ProgresFals:
    """Substitut lleuger del popup de progrés per als tests de fil."""

    class _Senyal:
        def connect(self, *a, **k):
            pass

    def __init__(self, *a, **k):
        self.cancelat = self._Senyal()
        self.missatges = []
        self.tancat = False

    def show(self):
        pass

    def raise_(self):
        pass

    def activateWindow(self):
        pass

    def set_missatge(self, text):
        self.missatges.append(text)

    def marca_acabat(self):
        pass

    def accept(self):
        self.tancat = True

    def deleteLater(self):
        pass


class TestTempoPerTramsGui(unittest.TestCase):
    """Acció de menú → fil → aplicació del mapa amb UN sol desfer."""

    def setUp(self):
        self._app = QApplication.instance() or QApplication([])
        self.td = tempfile.mkdtemp()
        # Nom ÚNIC: si es diu «tema.wav», `tria_wav` pot reutilitzar un
        # projecte recent amb eixe nom i contaminar el test.
        self.wav = os.path.join(self.td, f"tema_{uuid.uuid4().hex[:8]}.wav")
        with wave.open(self.wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(b"\x00\x00" * 44100 * 20)     # 20 s
        self.w = Finestra()
        acproj = os.path.join(self.td, "P1.acproj")
        with patch.object(QFileDialog, "getOpenFileName",
                          return_value=(self.wav, "")), \
                patch.object(QFileDialog, "getSaveFileName",
                             return_value=(acproj, "")):
            self.w.tria_wav()

    def tearDown(self):
        self.w.dirty = False       # sense prompt de tancament als tests
        self.w.close()
        shutil.rmtree(self.td, ignore_errors=True)

    def test_transport_no_es_contamina_pel_clip_seleccionat(self):
        vr = self.w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            (0.0, 10.0, 120.0, 4, 4),
            (10.0, 20.0, 90.0, 3, 4)]))
        vr.timeline.select_clip("tempo", 1)
        self.w._sincronitza_temps_del_visor()
        self.assertEqual(self.w.bpm.text(), "90.000")
        self.assertEqual(self.w.bpb.text(), "3")
        self.assertAlmostEqual(self.w._transport_bpm(), 120.0, places=6)
        self.assertEqual(self.w._transport_bpb(), 4)
        self.assertEqual(self.w._transport_beat_type(), 4)
        self.assertEqual(self.w._dades_projecte()["tempo"],
                         {"bpm": 120.0, "bpb": 4, "fix": True,
                          "compas": "4/4"})

    def test_barra_rebutja_metre_invalid_sense_mutar_model(self):
        abans = [tuple(t) for t in self.w.visor_ref.tempo_trams]
        self.w.bpm.setText("120")
        self.w.bpb.setText("4/32")
        with patch.object(QMessageBox, "information",
                          return_value=QMessageBox.Ok) as avisa:
            self.w._aplica_parametres_temps()
        self.assertTrue(avisa.called)
        self.assertEqual([tuple(t) for t in self.w.visor_ref.tempo_trams],
                         abans)

    def test_llanca_el_fil_amb_els_parametres(self):
        w = self.w
        capturat = []

        class _FilFals(app_main.FilTempoTrams):
            def __init__(self, wav, durada, num, den, cada, tol, **kw):
                capturat.append((wav, durada, num, den, cada, tol, kw))
                super().__init__(wav, durada, num, den, cada, tol, **kw)

            def start(self, *a, **k):
                pass

        class _DlgOK:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return QW.QDialog.Accepted

            def valors(self):
                return (2, 0.03)

            def unitat(self):
                return "negra"

        with patch.object(app_main, "FilTempoTrams", _FilFals), \
                patch.object(dialegs, "DialegTempoPerTrams", _DlgOK), \
                patch.object(dialegs, "DialegProgresTempo", _ProgresFals):
            w._detecta_tempo_per_trams()
        try:
            self.assertEqual(len(capturat), 1)
            _wav, _dur, num, den, cada, tol, _kw = capturat[0]
            self.assertEqual(cada, 2)
            self.assertAlmostEqual(tol, 0.03)
            self.assertEqual(_kw.get("beat_unit"), "negra")
            self.assertEqual(_kw.get("motor"), "qm_beats")
            self.assertEqual(_kw.get("mode"), "fixa")
            self.assertIsNotNone(w._fil_trams)
        finally:
            # El fil no s'ha arrencat mai (start és no-op): n'hi ha prou de
            # deixar-lo anar. Un `deleteLater()` d'un QThread ací acaba en un
            # DeferredDelete dins del teardown d'un altre test → segfault.
            fil = w._fil_trams
            w._fil_trams = None
            if fil is not None:
                fil.wait(500)

    def test_tot_usa_el_compas_i_el_pols_del_tram_principal(self):
        w = self.w
        vr = w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            (0.0, 2.5, 120.0, 1, 4),
            (2.5, 20.0, 120.0, 6, 8)]))
        # El compàs global és el del primer tram (manual): 1/4.
        self.assertEqual(int(vr.bpb), 1)
        vist = {}

        class _DlgFals:
            def __init__(self, *a, **k):
                vist["num"] = k.get("num")
                vist["den"] = k.get("den")
                vist["unit"] = k.get("unit")

            def exec_(self):
                return QW.QDialog.Accepted

            def valors(self):
                return (62, 0.001)

            def unitat(self):
                return "corxera"

            def abast(self):
                return "tot"

            def motor(self):
                return "qm_beats"

            def sensibilitat(self):
                return 50.0

            def mode(self):
                return "fixa"

            def tolerancia_ms(self):
                return 25.0

            def min_compassos(self):
                return 2

            def max_compassos(self):
                return 32

        capturat = []

        class _FilFals(app_main.FilTempoTrams):
            def __init__(self, wav, durada, num, den, cada, tol, **kw):
                capturat.append((num, den, cada, tol, kw))
                super().__init__(wav, durada, num, den, cada, tol, **kw)

            def start(self, *a, **k):
                pass

        with patch.object(app_main, "FilTempoTrams", _FilFals), \
                patch.object(dialegs, "DialegTempoPerTrams", _DlgFals), \
                patch.object(dialegs, "DialegProgresTempo", _ProgresFals):
            w._detecta_tempo_per_trams()
        try:
            # «Tota la cançó» ignora el primer tram manual: compàs 6/8 i pols
            # de corxera (denominador), no el 1/4 global.
            self.assertEqual((vist["num"], vist["den"], vist["unit"]),
                             (6, 8, "negra_punt"))
            self.assertEqual(len(capturat), 1)
            num, den, cada, tol, kw = capturat[0]
            self.assertEqual((num, den, cada), (6, 8, 62))
            self.assertAlmostEqual(tol, 0.001)
            self.assertEqual(kw.get("beat_unit"), "corxera")
            self.assertAlmostEqual(kw.get("bpm_hint"), 120.0)
            self.assertTrue(kw.get("es_ultim"))
            self.assertEqual(kw.get("abast"), "tot")
        finally:
            fil = w._fil_trams
            w._fil_trams = None
            if fil is not None:
                fil.wait(500)

    def test_v2_usa_el_rang_dels_marcadors(self):
        w = self.w
        vr = w.visor_ref
        vr.marcadors = [2.0, 6.0]
        vr.marcador_tipus = {2.0: "inici_analisi", 6.0: "final_analisi"}
        vist = {}

        class _DlgFals:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return QW.QDialog.Accepted

            def valors(self):
                return (62, 0.005)

            def unitat(self):
                return "negra"

            def abast(self):
                return "tot"

            def motor(self):
                return "qm_beats"

            def sensibilitat(self):
                return 50.0

            def mode(self):
                return "v2"

            def tolerancia_ms(self):
                return 60.0

            def min_compassos(self):
                return 2

            def max_compassos(self):
                return 32

        class _FilFals(app_main.FilTempoTrams):
            def __init__(self, wav, durada, num, den, cada, tol, **kw):
                vist.update(kw)
                super().__init__(wav, durada, num, den, cada, tol, **kw)

            def start(self, *a, **k):
                pass

        with patch.object(app_main, "FilTempoTrams", _FilFals), \
                patch.object(dialegs, "DialegTempoPerTrams", _DlgFals), \
                patch.object(dialegs, "DialegProgresTempo", _ProgresFals):
            w._detecta_tempo_per_trams()
        try:
            self.assertEqual(vist.get("rang_marcadors"), (2.0, 6.0))
            self.assertEqual(vist.get("mode"), "v2")
            self.assertAlmostEqual(vist.get("tolerancia_ms"), 60.0)
            self.assertEqual(vist.get("max_compassos"), 32)
            self.assertTrue(vist.get("es_ultim"))
        finally:
            fil = w._fil_trams
            w._fil_trams = None
            if fil is not None:
                fil.wait(500)

    def test_v2_crea_el_lead_in_automaticament_si_no_esta_tallat(self):
        w = self.w
        vr = w.visor_ref
        vr.tempo_trams = [
            app_main.mapa_tempo.TramMapa(0.0, 20.0, 111.263902, "normal",
                                         "4/4"),
        ]
        vr.marcadors = [0.278639, 18.0]
        vr.marcador_tipus = {0.278639: "inici_analisi",
                             18.0: "final_analisi"}
        vist = {}

        class _DlgFals:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return QW.QDialog.Accepted

            def valors(self):
                return (62, 0.005)

            def unitat(self):
                return "negra"

            def abast(self):
                return "tot"

            def motor(self):
                return "auto"

            def sensibilitat(self):
                return 50.0

            def mode(self):
                return "v2"

            def tolerancia_ms(self):
                return 60.0

            def min_compassos(self):
                return 2

            def max_compassos(self):
                return 32

        class _FilFals(app_main.FilTempoTrams):
            def __init__(self, wav, durada, num, den, cada, tol, **kw):
                vist.update(kw)
                super().__init__(wav, durada, num, den, cada, tol, **kw)

            def start(self, *a, **k):
                pass

        with patch.object(app_main, "FilTempoTrams", _FilFals), \
                patch.object(dialegs, "DialegTempoPerTrams", _DlgFals), \
                patch.object(dialegs, "DialegProgresTempo", _ProgresFals):
            w._detecta_tempo_per_trams()
        try:
            lead = vist.get("lead_in")
            self.assertIsNotNone(lead)
            self.assertAlmostEqual(lead[1], 0.278639, places=6)
            self.assertEqual((int(lead[3]), int(lead[4])), (1, 8))
            regs = vist.get("meter_regions") or []
            self.assertEqual([(r[2], r[3]) for r in regs], [(4, 4)])
        finally:
            fil = w._fil_trams
            w._fil_trams = None
            if fil is not None:
                fil.wait(500)

    def test_v2_detecta_el_lead_in_i_el_separa_del_cos(self):
        w = self.w
        vr = w.visor_ref
        vr.tempo_trams = [
            app_main.mapa_tempo.TramMapa(0.0, 10.0, 111.0, "normal", "1/8"),
            app_main.mapa_tempo.TramMapa(10.0, 20.0, 100.0, "normal", "4/4"),
        ]
        vr.marcadors = [10.0, 18.0]
        vr.marcador_tipus = {10.0: "inici_analisi", 18.0: "final_analisi"}
        vist = {}

        class _DlgFals:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return QW.QDialog.Accepted

            def valors(self):
                return (62, 0.005)

            def unitat(self):
                return "negra"

            def abast(self):
                return "tot"

            def motor(self):
                return "auto"

            def sensibilitat(self):
                return 50.0

            def mode(self):
                return "v2"

            def tolerancia_ms(self):
                return 60.0

            def min_compassos(self):
                return 2

            def max_compassos(self):
                return 32

        class _FilFals(app_main.FilTempoTrams):
            def __init__(self, wav, durada, num, den, cada, tol, **kw):
                vist.update(kw)
                super().__init__(wav, durada, num, den, cada, tol, **kw)

            def start(self, *a, **k):
                pass

        with patch.object(app_main, "FilTempoTrams", _FilFals), \
                patch.object(dialegs, "DialegTempoPerTrams", _DlgFals), \
                patch.object(dialegs, "DialegProgresTempo", _ProgresFals):
            w._detecta_tempo_per_trams()
        try:
            lead = vist.get("lead_in")
            self.assertIsNotNone(lead)
            self.assertAlmostEqual(lead[1], 10.0)
            self.assertEqual((int(lead[3]), int(lead[4])), (1, 8))
            self.assertEqual(lead[5], "corxera")
            regs = vist.get("meter_regions") or []
            self.assertEqual([(r[2], r[3]) for r in regs], [(4, 4)])
        finally:
            fil = w._fil_trams
            w._fil_trams = None
            if fil is not None:
                fil.wait(500)

    def test_marcador_compas_sobreescriu_el_clip_a_la_deteccio(self):
        w = self.w
        vr = w.visor_ref
        vr.tempo_trams = [
            app_main.mapa_tempo.TramMapa(0.0, 20.0, 120.0, "normal", "4/4")]
        self.assertTrue(vr.afegeix_marcador_compas(10.0, 6, 8, "negra_punt"))
        vist = {}

        class _DlgFals:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return QW.QDialog.Accepted

            def valors(self):
                return (62, 0.005)

            def unitat(self):
                return "negra"

            def abast(self):
                return "tot"

            def motor(self):
                return "auto"

            def sensibilitat(self):
                return 50.0

            def mode(self):
                return "v2"

            def tolerancia_ms(self):
                return 80.0

            def min_compassos(self):
                return 2

            def max_compassos(self):
                return 32

        class _FilFals(app_main.FilTempoTrams):
            def __init__(self, wav, durada, num, den, cada, tol, **kw):
                vist.update(kw)
                super().__init__(wav, durada, num, den, cada, tol, **kw)

            def start(self, *a, **k):
                pass

        with patch.object(app_main, "FilTempoTrams", _FilFals),                 patch.object(dialegs, "DialegTempoPerTrams", _DlgFals),                 patch.object(dialegs, "DialegProgresTempo", _ProgresFals):
            w._detecta_tempo_per_trams()
        try:
            regs = vist.get("meter_regions") or []
            self.assertEqual([(round(r[0], 3), round(r[1], 3), r[2], r[3],
                               r[4]) for r in regs], [
                (0.0, 10.0, 4, 4, "negra"),
                (10.0, 20.0, 6, 8, "negra_punt"),
            ])
        finally:
            fil = w._fil_trams
            w._fil_trams = None
            if fil is not None:
                fil.wait(500)

    def test_v2_passa_el_compas_de_l_usuari_al_fil(self):
        w = self.w
        vr = w.visor_ref
        vr.tempo_trams = [
            app_main.mapa_tempo.TramMapa(0.0, 10.0, 120.0, "normal", "4/4"),
            app_main.mapa_tempo.TramMapa(10.0, 20.0, 120.0, "normal", "6/8"),
        ]
        vist = {}

        class _DlgFals:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return QW.QDialog.Accepted

            def valors(self):
                return (62, 0.005)

            def unitat(self):
                return "negra"

            def abast(self):
                return "tot"

            def motor(self):
                return "auto"

            def sensibilitat(self):
                return 50.0

            def mode(self):
                return "v2"

            def tolerancia_ms(self):
                return 60.0

            def min_compassos(self):
                return 2

            def max_compassos(self):
                return 32

        class _FilFals(app_main.FilTempoTrams):
            def __init__(self, wav, durada, num, den, cada, tol, **kw):
                vist.update(kw)
                super().__init__(wav, durada, num, den, cada, tol, **kw)

            def start(self, *a, **k):
                pass

        with patch.object(app_main, "FilTempoTrams", _FilFals), \
                patch.object(dialegs, "DialegTempoPerTrams", _DlgFals), \
                patch.object(dialegs, "DialegProgresTempo", _ProgresFals):
            w._detecta_tempo_per_trams()
        try:
            regs = vist.get("meter_regions") or []
            self.assertEqual([(r[2], r[3]) for r in regs],
                             [(4, 4), (6, 8)])
            self.assertAlmostEqual(regs[0][1], 10.0)
            self.assertAlmostEqual(regs[0][0], 0.0)
        finally:
            fil = w._fil_trams
            w._fil_trams = None
            if fil is not None:
                fil.wait(500)

    def test_fil_v2_usa_mapa_tempo_v2_i_marcadors(self):
        from app import feines
        vist = {}
        cridat = {}

        class _Det:
            def __init__(self):
                self._d = {"beats": [2.0, 2.5, 3.0, 3.5],
                           "downbeats": [2.0, 4.0], "bpm": 120.0}

            def get(self, k, default=None):
                return self._d.get(k, default)

        def _detecta_rang(wav, ini, fi, **kw):
            cridat["rang"] = (ini, fi)
            return _Det()

        def _mapa_v2(beats, durada, **kw):
            cridat["beats"] = list(beats)
            cridat["durada"] = durada
            cridat["kw"] = dict(kw)
            return ([(0.0, 2.0, 120.0, 4, 4),
                     (2.0, 10.0, 120.0, 4, 4),
                     (10.0, 20.0, 120.0, 4, 4)], [])

        fil = feines.FilTempoTrams(
            self.wav, 20.0, 4, 4, 62, 0.005, motor="qm_beats",
            mode="v2", rang_marcadors=(2.0, 10.0),
            tolerancia_ms=60.0, min_compassos=2, max_compassos=32)
        with patch.object(feines.beats_mod, "detecta_rang",
                          side_effect=_detecta_rang), \
                patch.object(feines.pipeline, "mapa_tempo_v2",
                             side_effect=_mapa_v2):
            fil.feta.connect(lambda r: vist.update(r))
            fil.run()
        try:
            self.assertEqual(cridat["rang"], (2.0, 10.0))
            self.assertEqual(cridat["beats"], [2.0, 2.5, 3.0, 3.5])
            self.assertEqual(cridat["kw"].get("t0"), 2.0)
            self.assertEqual(cridat["kw"].get("t1"), 10.0)
            self.assertAlmostEqual(cridat["kw"].get("tolerancia_ms"), 60.0)
            self.assertEqual(len(vist.get("trams", [])), 3)
            self.assertEqual(vist.get("bpm_base"), 120.0)
        finally:
            fil.wait(500)

    def test_fil_v2_auto_tria_la_millor_unitat(self):
        from app import feines
        vist = {}
        cridats = []

        class _Det:
            def __init__(self):
                self._d = {"beats": [2.0, 2.75, 3.5, 4.25],
                           "downbeats": [2.0, 4.25], "bpm": 152.5}

            def get(self, k, default=None):
                return self._d.get(k, default)

        def _detecta(wav, ini, fi, **kw):
            cridats.append((kw.get("motor"), kw.get("beat_unit")))
            return _Det()

        def _classifica(beats, **kw):
            unit = kw.get("beat_unit")
            if unit == "negra_punt":
                return {"estat": "VARIABLE", "k_tempo": 2,
                        "trams": [(2.0, 10.0, 151.5)],
                        "diagnostic": {"e_p95_s": 0.05,
                                       "cobertura": 0.96},
                        "motiu": ""}
            return {"estat": "ESTABLE", "k_tempo": 1,
                    "trams": [(2.0, 10.0, 152.5)],
                    "diagnostic": {"e_p95_s": 0.02,
                                   "cobertura": 1.0},
                    "motiu": ""}

        def _mapa(beats, durada, **kw):
            unit = kw.get("beat_unit")
            bpm = 151.5 if unit == "negra_punt" else 152.5
            return ([(0.0, 2.0, bpm, 6, 8),
                     (2.0, 10.0, bpm, 6, 8),
                     (10.0, 20.0, bpm, 6, 8)], [])

        fil = feines.FilTempoTrams(
            self.wav, 20.0, 6, 8, 62, 0.005, motor="auto",
            beat_unit="negra_punt", mode="v2", rang_marcadors=(2.0, 10.0),
            bpm_hint=152.5, tolerancia_ms=60.0,
            min_compassos=2, max_compassos=32)
        with patch.object(feines.beats_mod, "detecta_rang",
                          side_effect=_detecta), \
                patch.object(feines.tempo, "classifica_i_segmenta",
                             side_effect=_classifica), \
                patch.object(feines.pipeline, "mapa_tempo_v2",
                             side_effect=_mapa):
            fil.feta.connect(lambda r: vist.update(r))
            fil.run()
        try:
            self.assertEqual(len(cridats), 6)
            self.assertEqual(vist.get("motor"), "qm")
            self.assertEqual(vist.get("beat_unit"), "negra")
            self.assertEqual(len(vist.get("trams", [])), 3)
            self.assertEqual(vist.get("bpm_base"), 152.5)
        finally:
            fil.wait(500)

    def test_fil_v2_accepta_la_graella_de_beats_editada(self):
        from app import feines
        vist = {}
        cridats = []

        class _Det:
            def __init__(self):
                self._d = {"beats": [2.0, 2.5, 3.0, 3.5],
                           "downbeats": [2.0], "bpm": 120.0}

            def get(self, k, default=None):
                return self._d.get(k, default)

        def _no_detecta(*a, **kw):
            cridats.append((a, kw))
            raise AssertionError("no s'ha de detectar àudio")

        def _mapa(beats, durada, **kw):
            vist["beats"] = list(beats)
            return ([(0.0, 2.0, 120.0, 4, 4),
                     (2.0, 10.0, 120.0, 4, 4),
                     (10.0, 20.0, 120.0, 4, 4)], [])

        fil = feines.FilTempoTrams(
            self.wav, 20.0, 4, 4, 62, 0.005, motor="auto",
            beat_unit="negra", mode="v2", rang_marcadors=(2.0, 10.0),
            bpm_hint=120.0, tolerancia_ms=60.0,
            min_compassos=2, max_compassos=32,
            beats=[2.0, 2.5, 3.0, 3.5], downbeats=[2.0],
            beats_unit="negra")
        with patch.object(feines.beats_mod, "detecta",
                          side_effect=_no_detecta), \
                patch.object(feines.beats_mod, "detecta_rang",
                             side_effect=_no_detecta), \
                patch.object(feines.pipeline, "mapa_tempo_v2",
                             side_effect=_mapa):
            fil.feta.connect(lambda r: vist.update(r))
            fil.run()
        try:
            self.assertEqual(vist.get("beats"), [2.0, 2.5, 3.0, 3.5])
            self.assertFalse(cridats)
        finally:
            fil.wait(500)

    def test_visor_afegeix_marcador_compas_amb_metadata(self):
        from app import marcadors as M
        from app import pipeline
        vr = self.w.visor_ref
        self.assertTrue(vr.afegeix_marcador_compas(5.0, 4, 4, "negra"))
        k = round(5.0, 6)
        self.assertEqual(vr.marcador_tipus[k], M.TIPUS_COMPAS)
        self.assertEqual(vr.marcador_text[k], "4/4|negra")
        tipus = pipeline.llegeix_marcadors_tipus(
            vr._carpeta_acords())
        textos = pipeline.llegeix_marcadors_text(
            vr._carpeta_acords())
        self.assertEqual(tipus[k], "compas")
        self.assertEqual(textos[k], "4/4|negra")

    def test_fil_v2_per_regio_quan_canvia_la_unitat(self):
        from app import feines
        vist = {}
        cridats = []

        class _Det:
            def __init__(self, beats, downbeats, bpm):
                self._d = {"beats": beats, "downbeats": downbeats,
                           "bpm": bpm}

            def get(self, k, default=None):
                return self._d.get(k, default)

        def _detecta_rang(wav, ini, fi, **kw):
            cridats.append((float(ini), float(fi), kw.get("beat_unit")))
            if kw.get("beat_unit") == "negra_punt":
                return _Det([0.0, 0.5, 1.0, 1.5], [0.0, 3.0], 120.0)
            return _Det([10.0, 10.5, 11.0, 11.5], [10.0, 14.0], 120.0)

        def _mapa(beats, durada, **kw):
            return ([(0.0, float(durada), 120.0, int(kw["num"]),
                      int(kw["den"]))], [])

        fil = feines.FilTempoTrams(
            self.wav, 20.0, 4, 4, 62, 0.005, motor="auto",
            beat_unit="negra_punt", mode="v2",
            tolerancia_ms=80.0, min_compassos=2, max_compassos=32,
            meter_regions=[(0.0, 10.0, 6, 8, "negra_punt", ""),
                           (10.0, 20.0, 4, 4, "negra", "")])
        with patch.object(feines.beats_mod, "detecta_rang",
                          side_effect=_detecta_rang),                 patch.object(feines.pipeline, "mapa_tempo_v2",
                             side_effect=_mapa):
            fil.feta.connect(lambda r: vist.update(r))
            fil.run()
        try:
            self.assertEqual(cridats, [
                (0.0, 10.0, "negra_punt"), (10.0, 20.0, "negra")])
            self.assertEqual(
                [(round(float(t[0]), 3), round(float(t[1]), 3))
                 for t in vist.get("trams", [])],
                [(0.0, 10.0), (10.0, 20.0)])
            self.assertTrue(vist.get("beats"))
        finally:
            fil.wait(500)

    def test_fil_encaix_usa_el_rang_dels_marcadors(self):
        from app import feines
        vist = {}

        class _Det:
            def get(self, k, default=None):
                return {"beats": [2.0, 2.5, 3.0, 3.5],
                        "downbeats": [2.0, 4.0],
                        "bpm": 120.0}.get(k, default)

        def _mapa(beats, durada, **kw):
            vist["durada"] = durada
            vist["beats"] = list(beats)
            return ([(0.0, float(durada), 120.0, 4, 4)], [])

        fil = feines.FilTempoTrams(
            self.wav, 20.0, 4, 4, 4, 0.005, motor="qm",
            beat_unit="negra", mode="encaix", rang_marcadors=(2.0, 10.0))
        with patch.object(feines.beats_mod, "detecta_rang",
                          return_value=_Det()), \
                patch.object(feines.pipeline, "mapa_tempo_de_beats",
                             side_effect=_mapa):
            fil.feta.connect(lambda r: vist.update(r))
            fil.run()
        try:
            self.assertAlmostEqual(vist.get("durada"), 8.0)
            self.assertEqual(vist.get("beats"), [2.0, 2.5, 3.0, 3.5])
            self.assertEqual(
                [(round(float(t[0]), 3), round(float(t[1]), 3))
                 for t in vist.get("trams", [])],
                [(2.0, 10.0)])
        finally:
            fil.wait(500)

    def test_fil_encaix_amb_una_regio_respecta_el_rang_dels_marcadors(self):
        from app import feines
        vist = {}
        cridats = []

        class _Det:
            def get(self, k, default=None):
                return {"beats": [2.0, 2.5, 3.0, 3.5],
                        "downbeats": [2.0, 4.0],
                        "bpm": 120.0}.get(k, default)

        def _detecta_rang(wav, ini, fi, **kw):
            cridats.append((float(ini), float(fi)))
            return _Det()

        def _mapa(beats, durada, **kw):
            vist["durada"] = float(durada)
            vist["beats"] = list(beats)
            return ([(0.0, float(durada), 120.0, 4, 4)], [])

        fil = feines.FilTempoTrams(
            self.wav, 20.0, 4, 4, 4, 0.005, motor="qm",
            beat_unit="negra", mode="encaix",
            rang_marcadors=(2.0, 10.0),
            meter_regions=[(0.0, 20.0, 4, 4, "negra", "")])
        with patch.object(feines.beats_mod, "detecta_rang",
                          side_effect=_detecta_rang), \
                patch.object(feines.pipeline, "mapa_tempo_de_beats",
                             side_effect=_mapa):
            fil.feta.connect(lambda r: vist.update(r))
            fil.run()
        try:
            self.assertEqual(cridats, [(2.0, 10.0)])
            self.assertAlmostEqual(vist.get("durada"), 8.0)
            self.assertEqual(
                [(round(float(t[0]), 3), round(float(t[1]), 3))
                 for t in vist.get("trams", [])],
                [(2.0, 10.0)])
        finally:
            fil.wait(500)

    def test_fil_encaix_amb_dos_regions_retalla_al_rang(self):
        from app import feines
        vist = {}
        cridats = []

        class _Det:
            def get(self, k, default=None):
                return {"beats": [2.0, 2.5, 3.0, 3.5],
                        "downbeats": [2.0, 4.0],
                        "bpm": 120.0}.get(k, default)

        def _detecta_rang(wav, ini, fi, **kw):
            cridats.append((float(ini), float(fi), kw.get("beat_unit")))
            return _Det()

        def _mapa(beats, durada, **kw):
            return ([(0.0, float(durada), 120.0, int(kw["num"]),
                      int(kw["den"]))], [])

        fil = feines.FilTempoTrams(
            self.wav, 20.0, 4, 4, 4, 0.005, motor="qm",
            beat_unit="negra", mode="encaix",
            rang_marcadors=(2.0, 15.0),
            meter_regions=[(0.0, 10.0, 6, 8, "negra_punt", ""),
                           (10.0, 20.0, 4, 4, "negra", "")])
        with patch.object(feines.beats_mod, "detecta_rang",
                          side_effect=_detecta_rang), \
                patch.object(feines.pipeline, "mapa_tempo_de_beats",
                             side_effect=_mapa):
            fil.feta.connect(lambda r: vist.update(r))
            fil.run()
        try:
            self.assertEqual(cridats, [
                (2.0, 10.0, "negra_punt"), (10.0, 15.0, "negra")])
            self.assertEqual(
                [(round(float(t[0]), 3), round(float(t[1]), 3))
                 for t in vist.get("trams", [])],
                [(2.0, 10.0), (10.0, 15.0)])
        finally:
            fil.wait(500)

    def test_tempo_trams_fet_conserva_extrems_fora_del_rang(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        vr.tempo_trams = [mapa_tempo.TramMapa(
            0.0, 20.0, 120.0, "normal", "4/4", "", 10, "negra")]
        res = {
            "trams": [(2.0, 10.0, 100.0, 4, 4)],
            "beats": [], "downbeats": [], "abast": "tot",
            "preview": False,
            "meter_regions": [(0.0, 20.0, 4, 4, "negra", "")],
            "rang_detectat": (2.0, 10.0),
            "pickup_meter": (4, 4), "tail_meter": (4, 4),
            "mode": "encaix", "bpm_base": 100.0, "motor": "qm",
        }
        with patch.object(vr, "aplica_tempo_validat",
                          return_value=True) as aplica:
            self.w._tempo_trams_fet(res)
        nous = aplica.call_args.args[0]
        self.assertEqual(
            [(round(float(t.ini), 3), round(float(t.fi), 3),
              round(float(t.bpm), 3)) for t in nous],
            [(0.0, 2.0, 120.0), (2.0, 10.0, 100.0),
             (10.0, 20.0, 120.0)])

    def test_completa_mapa_conserva_els_trams_de_fora_del_rang(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        vr.tempo_trams = [
            mapa_tempo.TramMapa(0.0, 5.0, 120.0, "normal", "4/4", "", 5,
                                "negra"),
            mapa_tempo.TramMapa(5.0, 15.0, 90.0, "normal", "3/4", "", 5,
                                "negra"),
            mapa_tempo.TramMapa(15.0, 20.0, 80.0, "normal", "4/4", "", 5,
                                "negra"),
        ]
        cos = [mapa_tempo.TramMapa(
            5.0, 15.0, 100.0, "normal", "4/4", "", 5, "negra")]
        out = self.w._completa_mapa_extrems(vr, cos, 5.0, 15.0, {})
        self.assertEqual([(round(t.ini, 3), round(t.fi, 3), t.bpm)
                          for t in out],
                         [(0.0, 5.0, 120.0), (5.0, 15.0, 100.0),
                          (15.0, 20.0, 80.0)])

    def test_completa_mapa_crea_pickup_i_cua_si_no_hi_ha_trams(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        vr.tempo_trams = []
        cos = [mapa_tempo.TramMapa(
            2.0, 10.0, 120.0, "normal", "4/4", "", 4, "negra")]
        out = self.w._completa_mapa_extrems(
            vr, cos, 2.0, 10.0, {"pickup_meter": (4, 4),
                                 "tail_meter": (4, 4)})
        self.assertEqual([(round(t.ini, 3), round(t.fi, 3))
                          for t in out],
                         [(0.0, 2.0), (2.0, 10.0), (10.0, 20.0)])
        self.assertEqual(out[0].bpm, 120.0)
        self.assertEqual(out[-1].bpm, 120.0)

    def test_fil_encaix_detecta_per_regio(self):
        from app import feines
        vist = {}
        cridats = []

        class _Det:
            def get(self, k, default=None):
                return {"beats": [0.0, 0.5, 1.0, 1.5],
                        "downbeats": [0.0, 1.0],
                        "bpm": 120.0}.get(k, default)

        def _detecta_rang(wav, ini, fi, **kw):
            cridats.append((float(ini), float(fi), kw.get("beat_unit")))
            return _Det()

        def _mapa(beats, durada, **kw):
            return ([(0.0, float(durada), 120.0, int(kw["num"]),
                      int(kw["den"]))], [])

        fil = feines.FilTempoTrams(
            self.wav, 20.0, 4, 4, 4, 0.005, motor="qm",
            beat_unit="negra", mode="encaix",
            meter_regions=[(0.0, 10.0, 6, 8, "negra_punt", ""),
                           (10.0, 20.0, 4, 4, "negra", "")])
        with patch.object(feines.beats_mod, "detecta_rang",
                          side_effect=_detecta_rang), \
                patch.object(feines.pipeline, "mapa_tempo_de_beats",
                             side_effect=_mapa):
            fil.feta.connect(lambda r: vist.update(r))
            fil.run()
        try:
            self.assertEqual(cridats, [
                (0.0, 10.0, "negra_punt"), (10.0, 20.0, "negra")])
            self.assertEqual(vist.get("mode"), "encaix")
            self.assertEqual(
                [(round(float(t[0]), 3), round(float(t[1]), 3))
                 for t in vist.get("trams", [])],
                [(0.0, 10.0), (10.0, 20.0)])
        finally:
            fil.wait(500)

    def test_fil_v2_fallback_encaix_si_no_hi_ha_mapa(self):
        from app import feines
        vist = {}

        class _Det:
            def get(self, k, default=None):
                return {"beats": [0.0, 0.5, 1.0, 1.5],
                        "downbeats": [0.0, 1.0],
                        "bpm": 120.0}.get(k, default)

        def _encaix(beats, durada, **kw):
            return ([(0.0, float(durada), 120.0, 4, 4)], [])

        fil = feines.FilTempoTrams(
            self.wav, 20.0, 4, 4, 62, 0.005, motor="auto",
            beat_unit="negra", mode="v2", tolerancia_ms=80.0,
            min_compassos=2, max_compassos=32)
        with patch.object(feines.FilTempoTrams, "_auto_v2",
                          return_value=None),                 patch.object(feines.beats_mod, "detecta",
                             return_value=_Det()),                 patch.object(feines.pipeline, "mapa_tempo_de_beats",
                             side_effect=_encaix):
            fil.feta.connect(lambda r: vist.update(r))
            fil.run()
        try:
            self.assertEqual(vist.get("mode"), "encaix")
            self.assertEqual(len(vist.get("trams", [])), 1)
        finally:
            fil.wait(500)

    def test_fil_v2_auto_prioritza_el_bpm_del_hint(self):
        from app import feines
        vist = {}
        cridats = []

        class _Det:
            def __init__(self):
                self._d = {"beats": [2.0, 2.5, 3.0, 3.5],
                           "downbeats": [2.0, 4.0], "bpm": 98.15}

            def get(self, k, default=None):
                return self._d.get(k, default)

        def _detecta(wav, ini, fi, **kw):
            cridats.append((kw.get("motor"), kw.get("beat_unit")))
            return _Det()

        def _classifica(beats, **kw):
            unit = kw.get("beat_unit")
            p95 = 0.027 if unit == "semicorxera" else 0.030
            bpm = 49.075 if unit == "semicorxera" else 98.15
            return {"estat": "ESTABLE", "k_tempo": 1,
                    "trams": [(2.0, 10.0, bpm)],
                    "diagnostic": {"e_p95_s": p95, "cobertura": 1.0},
                    "motiu": ""}

        def _mapa(beats, durada, **kw):
            unit = kw.get("beat_unit")
            bpm = 49.075 if unit == "semicorxera" else 98.15
            return ([(0.0, 2.0, bpm, 4, 4),
                     (2.0, 10.0, bpm, 4, 4),
                     (10.0, 20.0, bpm, 4, 4)], [])

        fil = feines.FilTempoTrams(
            self.wav, 20.0, 4, 4, 62, 0.005, motor="auto",
            beat_unit="negra", mode="v2", rang_marcadors=(2.0, 10.0),
            bpm_hint=98.15, tolerancia_ms=60.0,
            min_compassos=2, max_compassos=32)
        with patch.object(feines.FilTempoTrams, "_units_auto",
                          return_value=["negra", "semicorxera"]), \
                patch.object(feines.beats_mod, "detecta_rang",
                             side_effect=_detecta), \
                patch.object(feines.tempo, "classifica_i_segmenta",
                             side_effect=_classifica), \
                patch.object(feines.pipeline, "mapa_tempo_v2",
                             side_effect=_mapa):
            fil.feta.connect(lambda r: vist.update(r))
            fil.run()
        try:
            self.assertEqual(vist.get("beat_unit"), "negra")
            self.assertAlmostEqual(vist.get("bpm_base"), 98.15)
            self.assertEqual(len(cridats), 6)
        finally:
            fil.wait(500)

    def test_llanca_el_fil_amb_motor_i_mode_adaptatiu(self):
        w = self.w
        capturat = []

        class _FilFals(app_main.FilTempoTrams):
            def __init__(self, wav, durada, num, den, cada, tol, **kw):
                capturat.append(kw)
                super().__init__(wav, durada, num, den, cada, tol, **kw)

            def start(self, *a, **k):
                pass

        class _DlgOK:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return QW.QDialog.Accepted

            def valors(self):
                return (4, 0.0001)

            def unitat(self):
                return "negra"

            def abast(self):
                return "tot"

            def motor(self):
                return "qm_beats"

            def sensibilitat(self):
                return 70.0

            def mode(self):
                return "adaptatiu"

            def tolerancia_ms(self):
                return 25.0

            def min_compassos(self):
                return 2

            def max_compassos(self):
                return 16

        with patch.object(app_main, "FilTempoTrams", _FilFals), \
                patch.object(dialegs, "DialegTempoPerTrams", _DlgOK), \
                patch.object(dialegs, "DialegProgresTempo", _ProgresFals):
            w._detecta_tempo_per_trams()
        try:
            self.assertEqual(len(capturat), 1)
            kw = capturat[0]
            self.assertEqual(kw.get("motor"), "qm_beats")
            self.assertEqual(kw.get("mode"), "adaptatiu")
            self.assertAlmostEqual(kw.get("tolerancia_ms"), 25.0)
            self.assertEqual(kw.get("min_compassos"), 2)
            self.assertEqual(kw.get("max_compassos"), 16)
            self.assertAlmostEqual(kw.get("sensibilitat"), 70.0)
        finally:
            fil = w._fil_trams
            w._fil_trams = None
            if fil is not None:
                fil.wait(500)

    def test_un_sol_tram_usa_el_model_i_el_motor_nostre(self):
        w = self.w
        vr = w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            (0.0, 20.0, 120.0, 6, 8)]))
        self.assertEqual(len(vr.tempo_trams), 1)
        self.assertEqual(int(vr.bpb), 6)
        vist = {}

        class _DlgFals:
            def __init__(self, *a, **k):
                vist["num"] = k.get("num")
                vist["den"] = k.get("den")
                vist["unit"] = k.get("unit")
                vist["cada"] = k.get("cada")
                vist["un_sol_tram"] = k.get("un_sol_tram")

            def exec_(self):
                return QW.QDialog.Accepted

            def valors(self):
                return (4, 0.005)

            def unitat(self):
                return "negra_punt"

            def abast(self):
                return "tot"

            def motor(self):
                return "nostre"

            def sensibilitat(self):
                return 50.0

            def mode(self):
                return "fixa"

            def tolerancia_ms(self):
                return 25.0

            def min_compassos(self):
                return 2

            def max_compassos(self):
                return 32

        capturat = []

        class _FilFals(app_main.FilTempoTrams):
            def __init__(self, wav, durada, num, den, cada, tol, **kw):
                capturat.append((num, den, cada, tol, kw))
                super().__init__(wav, durada, num, den, cada, tol, **kw)

            def start(self, *a, **k):
                pass

        with patch.object(app_main, "FilTempoTrams", _FilFals), \
                patch.object(dialegs, "DialegTempoPerTrams", _DlgFals), \
                patch.object(dialegs, "DialegProgresTempo", _ProgresFals):
            w._detecta_tempo_per_trams()
        try:
            # Amb un sol tram mana eixe tram i la unitat per defecte del
            # compàs (6/8 → negra amb punt), no el denominador (corxera).
            self.assertEqual((vist["num"], vist["den"], vist["unit"]),
                             (6, 8, "negra_punt"))
            self.assertIsNone(vist["cada"])
            self.assertTrue(vist["un_sol_tram"])
            self.assertEqual(len(capturat), 1)
            num, den, cada, tol, kw = capturat[0]
            self.assertEqual((num, den, cada), (6, 8, 4))
            self.assertAlmostEqual(tol, 0.005)
            self.assertEqual(kw.get("motor"), "nostre")
            self.assertEqual(kw.get("mode"), "fixa")
            self.assertEqual(kw.get("beat_unit"), "negra_punt")
            self.assertAlmostEqual(kw.get("bpm_hint"), 120.0)
            self.assertTrue(kw.get("es_ultim"))
            self.assertEqual(kw.get("abast"), "tot")
        finally:
            fil = w._fil_trams
            w._fil_trams = None
            if fil is not None:
                fil.wait(500)

    def test_mode_beats_activa_i_desactiva_l_edicio(self):
        w = self.w
        vr = w.visor_ref
        w.b_mode_beats.click()
        self.assertTrue(getattr(vr, "_beat_edit", False))
        self.assertTrue(w.b_edita_beats.isChecked())
        self.assertFalse(vr.timeline._grid.isVisible())
        w.b_mode_bpm.click()
        self.assertFalse(getattr(vr, "_beat_edit", False))
        self.assertFalse(w.b_edita_beats.isChecked())
        self.assertTrue(vr.timeline._grid.isVisible())
        w.b_mode_beats.click()
        w.b_mode_lliure.click()
        self.assertTrue(vr.timeline._grid.isVisible())

    def test_preview_cancel_la_no_aplica_el_mapa(self):
        w = self.w
        vr = w.visor_ref
        abans = [tuple(t) for t in vr.tempo_trams]
        res = {
            "trams": [(0.0, 20.0, 124.0, 4, 4)],
            "bpm_base": 124.0, "preview": True,
            "abast": "tot", "beats": [], "downbeats": [],
        }
        with patch.object(QMessageBox, "question",
                          return_value=QMessageBox.Cancel):
            w._tempo_trams_fet(res)
        self.assertEqual([tuple(t) for t in vr.tempo_trams], abans)

    def test_preview_accepta_aplica_el_mapa(self):
        w = self.w
        vr = w.visor_ref
        res = {
            "trams": [(0.0, 20.0, 124.0, 4, 4)],
            "bpm_base": 124.0, "preview": True,
            "abast": "tot", "beats": [], "downbeats": [],
        }
        with patch.object(QMessageBox, "question",
                          return_value=QMessageBox.Yes):
            w._tempo_trams_fet(res)
        self.assertEqual(len(vr.tempo_trams), 1)
        self.assertAlmostEqual(float(vr.tempo_trams[0].bpm), 124.0)

    def test_aplica_el_mapa_en_un_sol_desfer(self):
        w = self.w
        vr = w.visor_ref
        from app import tempo_map
        # el mapa pot començar en un temps distint de zero
        b1 = tempo_map.durada_compas(120.0, 4, 4)
        b2 = tempo_map.durada_compas(124.0, 4, 4)
        t1 = 0.5 + 4 * b1
        t2 = t1 + 4 * b2
        trams = [(0.0, t1, 120.0, 4, 4), (t1, t2, 124.0, 4, 4),
                 (t2, 20.0, 124.0, 4, 4)]
        abans = vr._undo_stack.__len__()
        w._tempo_trams_fet({"trams": trams, "bpm_base": 120.0})
        self.assertEqual(len(vr.tempo_trams), 3)
        self.assertEqual(len(vr._undo_stack), abans + 1)
        vr.undo()
        self.assertNotEqual(len(vr.tempo_trams), 3)

    def test_tot_preserva_prefix_de_diversos_trams(self):
        w = self.w
        vr = w.visor_ref
        res = {
            "trams": [(0.0, 10.0, 100.0, 4, 4),
                      (10.0, 20.0, 100.0, 6, 8)],
            "bpm_base": 100.0,
            "preview": False, "abast": "tot",
            "prefix_trams": [(0.0, 10.0, 120.0, 4, 4)],
            "t0": 10.0,
            "meter_regions": [(0.0, 20.0, 6, 8, "negra_punt", "")],
            "lead_in": None,
            "beats": [], "downbeats": [],
        }
        w._tempo_trams_fet(res)
        self.assertEqual(len(vr.tempo_trams), 2)
        self.assertAlmostEqual(float(vr.tempo_trams[0].bpm), 120.0)
        self.assertEqual((vr.tempo_trams[0].num, vr.tempo_trams[0].den),
                         (4, 4))
        self.assertAlmostEqual(float(vr.tempo_trams[1].bpm), 100.0)
        self.assertEqual((vr.tempo_trams[1].num, vr.tempo_trams[1].den),
                         (6, 8))

    def test_tot_preserva_el_lead_in_de_l_usuari(self):
        w = self.w
        vr = w.visor_ref
        res = {
            "trams": [(0.0, 10.0, 111.0, 1, 8),
                      (10.0, 20.0, 100.0, 4, 4)],
            "bpm_base": 100.0,
            "meter_regions": [(10.0, 20.0, 4, 4, "negra", "")],
            "lead_in": (0.0, 10.0, 111.0, 1, 8, "corxera", ""),
            "abast": "tot", "beats": [], "downbeats": [],
        }
        w._tempo_trams_fet(res)
        self.assertEqual(len(vr.tempo_trams), 2)
        self.assertEqual((vr.tempo_trams[0].num, vr.tempo_trams[0].den),
                         (1, 8))
        self.assertEqual(vr.tempo_trams[0].beat_unit, "corxera")
        self.assertEqual((vr.tempo_trams[1].num, vr.tempo_trams[1].den),
                         (4, 4))
        self.assertEqual(vr.tempo_trams[1].beat_unit, "negra")

    def test_tot_preserva_compas_i_unitat_de_l_usuari(self):
        w = self.w
        vr = w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            (0.0, 14.0, 120.0, 4, 4),
            (14.0, 20.0, 120.0, 6, 8)]))
        res = {
            "trams": [(0.0, 14.0, 120.0, 4, 4),
                      (14.0, 20.0, 120.0, 6, 8)],
            "bpm_base": 120.0,
            "meter_regions": [
                (0.0, 14.0, 4, 4, "negra", ""),
                (14.0, 20.0, 6, 8, "negra", "3+3")],
            "abast": "tot", "beats": [], "downbeats": [],
        }
        w._tempo_trams_fet(res)
        self.assertEqual(len(vr.tempo_trams), 2)
        self.assertEqual((vr.tempo_trams[0].num, vr.tempo_trams[0].den),
                         (4, 4))
        self.assertEqual((vr.tempo_trams[1].num, vr.tempo_trams[1].den),
                         (6, 8))
        self.assertEqual(vr.tempo_trams[0].beat_unit, "negra")
        self.assertEqual(vr.tempo_trams[1].beat_unit, "negra")
        self.assertEqual(vr.tempo_trams[1].agrupacio, "3+3")

    def test_sense_trams_avisa(self):
        w = self.w
        with patch.object(w, "avisa_info") as mock:
            w._tempo_trams_fet({"trams": [], "bpm_base": None})
        self.assertEqual(mock.call_count, 1)

    def test_clip_nomes_reemplaca_el_tram_i_un_sol_desfer(self):
        w = self.w
        vr = w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            (0.0, 6.0, 120.0, 4, 4),
            (6.0, 14.0, 120.0, 4, 4),
            (14.0, 20.0, 120.0, 4, 4)]))
        beats = [6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 12.5, 13.5]
        res = {
            "trams": [(6.0, 10.0, 121.0, 4, 4),
                      (10.0, 14.0, 119.0, 4, 4)],
            "bpm_base": 120.0, "abast": "clip", "rang": (6.0, 14.0),
            "idx": 1, "beats": beats, "downbeats": [],
        }
        vr.timeline.select_clip("tempo", 1)
        self.assertEqual(vr.seleccio_activa(), ("tempo", 1))
        abans = len(vr._undo_stack)
        w._tempo_trams_fet(res)
        self.assertEqual(len(vr._undo_stack), abans + 1)
        # El clip re-seleccionat sobreviu a l'aplicació (primer sub-tram).
        self.assertEqual(vr.seleccio_activa(), ("tempo", 1))
        self.assertEqual(len(vr.tempo_trams), 4)
        # Fronteres exteriors del clip intactes (veïns no es mouen).
        self.assertAlmostEqual(float(vr.tempo_trams[0][0]), 0.0, places=6)
        self.assertAlmostEqual(float(vr.tempo_trams[0][1]), 6.0, places=6)
        self.assertAlmostEqual(float(vr.tempo_trams[-1][0]), 14.0, places=6)
        self.assertAlmostEqual(float(vr.tempo_trams[-1][1]), 20.0, places=6)
        # Els beats detectats s'han mostrat al model i a la font del Snap/`+`.
        self.assertEqual(len(vr.qm_beats), len(beats))
        info = getattr(w, "_beats_actuals", None) or {}
        self.assertEqual([float(x) for x in info.get("beats", [])],
                         sorted(beats))
        dades = (w.projecte.dades.get("analisi_beats") or {})
        self.assertEqual(len(dades.get("beats") or []), len(beats))
        # Un sol desfer revertix mapa i beats alhora.
        vr.undo()
        self.assertEqual(len(vr.tempo_trams), 3)
        self.assertEqual(len(vr.qm_beats), 0)
        # I també sobreviu al desfer (l'índex 1 encara existeix).
        self.assertEqual(vr.seleccio_activa(), ("tempo", 1))

    def test_clip_ultim_permet_n_fraccionari(self):
        w = self.w
        vr = w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            (0.0, 8.0, 120.0, 4, 4),
            (8.0, 20.0, 120.0, 4, 4)]))
        # El clip seleccionat és l'últim del mapa: pot quedar fraccionari.
        res = {
            "trams": [(8.0, 13.0, 120.0, 4, 4),
                      (13.0, 17.0, 120.0, 4, 4),
                      (17.0, 20.0, 121.0, 4, 4)],
            "bpm_base": 120.0, "abast": "clip", "rang": (8.0, 20.0),
            "idx": 1, "beats": [], "downbeats": [],
        }
        w._tempo_trams_fet(res)
        self.assertEqual(len(vr.tempo_trams), 4)
        self.assertAlmostEqual(float(vr.tempo_trams[-1][1]), 20.0, places=6)


def _opcions_temporals(test, carpeta):
    """Redirigir `opcions_detecta.json` a un fitxer temporal del test.

    El guiat hi desa la mida de tram i la confirmació: una prova que trie 5
    compassos contaminaria la sessió real de l'usuari (vist 21-10).
    """
    p = os.path.join(carpeta, "opcions_test.json")
    pedac = patch.object(dialegs, "FITXER_OPCIONS", p)
    pedac.start()
    test.addCleanup(pedac.stop)
    # Els tests NO han de contaminar la llista de recents de l'usuari (abans
    # hi apareixien desenes de `/tmp/tmpXXXX/P1/P1.acproj`).
    pedac2 = patch.object(app_main.Finestra, "_guarda_recents",
                          lambda self: None)
    pedac2.start()
    test.addCleanup(pedac2.stop)
    return p


class TestSeleccioBpmICompas1(unittest.TestCase):
    """Selecció A–B per al BPM + «compàs 1 al cursor» complet (2026-10-20).

    - BPM: si hi ha loop A–B marcat, la detecció fa servir NOMÉS eixe rang
      (mana sobre el tram de tempo seleccionat i sobre el tema sencer).
    - Compàs 1 al cursor: offset + TALL del carril de tempo + inici del clip
      de tempo en eixa posició, tot en UN sol pas de desfer.
    """

    def setUp(self):
        self._app = QApplication.instance() or QApplication([])
        self.td = tempfile.mkdtemp()
        # Nom ÚNIC: si es diu «tema.wav», `tria_wav` pot reutilitzar un
        # projecte recent amb eixe nom i contaminar el test.
        self.wav = os.path.join(self.td, f"tema_{uuid.uuid4().hex[:8]}.wav")
        with wave.open(self.wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(b"\x00\x00" * 44100 * 20)     # 20 s
        self.w = Finestra()
        acproj = os.path.join(self.td, "P1.acproj")
        with patch.object(QFileDialog, "getOpenFileName",
                          return_value=(self.wav, "")), \
                patch.object(QFileDialog, "getSaveFileName",
                             return_value=(acproj, "")):
            self.w.tria_wav()

    def tearDown(self):
        self.w.close()
        shutil.rmtree(self.td, ignore_errors=True)

    # --- BPM només de la selecció -----------------------------------------
    def test_detecta_bpm_nomes_de_la_seleccio(self):
        w = self.w
        vr = w.visor_ref
        vr.loop_a, vr.loop_b = 1.0, 5.0
        crides = []

        def _tram(wav, ini, fi, *a, **k):
            crides.append((wav, ini, fi))
            return 120.0

        with patch.object(app_main.pipeline, "detecta_bpm_tram", _tram), \
                patch.object(app_main.pipeline, "detecta_bpm",
                             lambda *a, **k: self.fail(
                                 "amb loop no s'ha de detectar el tema sencer")):
            w._detecta_bpm(pregunta=False)
        self.assertEqual(len(crides), 1)
        self.assertEqual(crides[0][1:], (1.0, 5.0))
        self.assertEqual(w.bpm.text(), "120.000")
        self.assertIn("selecció A–B", w.log.toPlainText())

    def test_sense_loop_detecta_el_tema(self):
        w = self.w
        crides = []
        with patch.object(app_main.pipeline, "detecta_bpm",
                          lambda *a, **k: crides.append("tema") or 100.0), \
                patch.object(app_main.pipeline, "detecta_bpm_tram",
                             lambda *a, **k: self.fail(
                                 "sense loop ha de detectar el tema")):
            w._detecta_bpm(pregunta=False)
        self.assertEqual(crides, ["tema"])

    def test_loop_massa_curt_es_ignora(self):
        w = self.w
        vr = w.visor_ref
        vr.loop_a, vr.loop_b = 1.0, 1.2      # 0.2 s: no és una selecció útil
        crides = []
        with patch.object(app_main.pipeline, "detecta_bpm",
                          lambda *a, **k: crides.append("tema") or 100.0):
            w._detecta_bpm(pregunta=False)
        self.assertEqual(crides, ["tema"])

    # --- Compàs 1 al cursor: offset + tall + inici de clip -----------------
class _MotorMut:
    """Motor d'àudio fals: no sona res i no bloqueja el fil de farciment."""

    def __init__(self):
        self.pid = 4242
        self.stdin = self
        self.aturat = False

    def write(self, b):
        time.sleep(0.002)          # el fil avança a poc a poc, sense cremar CPU
        return len(b)

    def close(self):
        pass

    def flush(self):
        pass

    def poll(self):
        return None

    def atura(self):
        self.aturat = True


# ===========================================================================
# Marcadors en viu i mapa de tempo a la Finestra
# ===========================================================================


class TestAncoratgesFinestra(unittest.TestCase):
    """v3 a la Finestra: el mapa encaixat s'aplica com UN sol desfer."""

    @classmethod
    def setUpClass(cls):
        cls._app = QW.QApplication.instance() or QW.QApplication([])

    def setUp(self):
        self.td = tempfile.mkdtemp()
        # Nom ÚNIC: si es diu «tema.wav», `tria_wav` pot reutilitzar un
        # projecte recent amb eixe nom i contaminar el test.
        self.wav = os.path.join(self.td, f"tema_{uuid.uuid4().hex[:8]}.wav")
        with wave.open(self.wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(b"\x00\x00" * 44100 * 60)          # 60 s
        self.motors = []
        self._p_motor = patch.object(audio_out, "crea_motor",
                                     lambda *a, **k: self.motors.append(
                                         _MotorMut()) or self.motors[-1])
        self._p_motor.start()
        _opcions_temporals(self, self.td)
        self.w = Finestra()
        acproj = os.path.join(self.td, "P1.acproj")
        with patch.object(QFileDialog, "getOpenFileName",
                          return_value=(self.wav, "")), \
                patch.object(QFileDialog, "getSaveFileName",
                             return_value=(acproj, "")):
            self.w.tria_wav()
        # Estat de partida CONEGUT: si l'app ha recuperat una sessió o un
        # projecte d'una prova anterior, el test ha de començar igualment net.
        vr0 = self.w.visor_ref
        vr0.aplica_tempo_trams([(0.0, 60.0, 120.0, 4, 4)])
        vr0.seccions = [(0.0, 60.0, "A", "A")]
        vr0.marcadors = []
        vr0._pinta_marcadors()
        vr0.timeline.set_data(vr0.acords, vr0.seccions)
        vr0._undo_stack.clear()
        vr0._undo_base = vr0._estat_complet()

    def tearDown(self):
        for m in self.motors:
            m.atura()
        self.w.close()
        self._p_motor.stop()
        shutil.rmtree(self.td, ignore_errors=True)

    def test_candaus_tempo_max_dos_i_sincronitzats_amb_el_visor(self):
        w = self.w
        vr = w.visor_ref
        self.assertFalse(any(w._bloquejos_tempo.values()))
        self.assertFalse(any(vr.bloquejos_tempo.values()))
        w._lock_buttons["bpm"].click()
        self.assertTrue(w._bloquejos_tempo["bpm"])
        self.assertTrue(vr.bloquejos_tempo["bpm"])
        w._lock_buttons["n"].click()
        self.assertTrue(w._bloquejos_tempo["n"])
        self.assertTrue(vr.bloquejos_tempo["n"])
        self.assertFalse(w._lock_buttons["compas"].isEnabled())
        w._lock_buttons["compas"].click()
        self.assertFalse(w._bloquejos_tempo["compas"])
        self.assertEqual(sum(w._bloquejos_tempo.values()), 2)
        w._lock_buttons["bpm"].click()
        self.assertTrue(w._lock_buttons["compas"].isEnabled())
        self.assertFalse(w._bloquejos_tempo["bpm"])

    def test_drag_no_pasa_unitats_derivades_com_a_explicites(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        trams = [
            mapa_tempo.TramMapa(0.0, 10.0, 120.0, "normal", "4/4", "",
                                5.0, "negra"),
            mapa_tempo.TramMapa(10.0, 20.0, 120.0, "normal", "4/4", "",
                                5.0, "negra"),
            mapa_tempo.TramMapa(20.0, 30.0, 120.0, "normal", "6/8", "",
                                5.0, "negra_punt"),
            mapa_tempo.TramMapa(30.0, 60.0, 120.0, "normal", "4/4", "",
                                15.0, "negra"),
        ]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        vist = {}
        original = tm.mou_tram_sencer

        def _fake(*args, **kwargs):
            vist["unitats"] = kwargs.get("unitats")
            return original(*args, **kwargs)

        with patch.object(tm, "mou_tram_sencer", _fake):
            vr._on_tempo_mogut(1, "cos", 12.0)
        self.assertEqual(vist.get("unitats"), {})

    def test_eliminar_tram_adapta_unitat_del_vei(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        trams = [
            mapa_tempo.TramMapa(0.0, 10.0, 120.0, "normal", "4/4", "",
                                5.0, "negra"),
            mapa_tempo.TramMapa(10.0, 20.0, 120.0, "normal", "4/4", "",
                                5.0, "negra"),
            mapa_tempo.TramMapa(20.0, 30.0, 120.0, "normal", "6/8", "",
                                5.0, "negra_punt"),
            mapa_tempo.TramMapa(30.0, 60.0, 120.0, "normal", "4/4", "",
                                15.0, "negra"),
        ]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        self.assertTrue(vr._elimina_tram(1))
        vei = vr.tempo_trams[1]
        self.assertEqual(vei.compassos, "5/8")
        self.assertEqual(vei.beat_unit, "corxera")

    def test_el_marcador_es_independent_del_tempo_i_de_l_estructura(self):
        """Els marcadors són anotacions: no viatgen amb fronteres ni moren amb elles."""
        vr = self.w.visor_ref
        vr.tempo_trams = [(0.0, 12.0, 120.0, 4, 4),
                          (12.0, 60.0, 120.0, 4, 4)]
        vr.seccions = [(0.0, 12.0, "A", "A"), (12.0, 60.0, "B", "B")]
        vr.timeline.set_data(vr.acords, vr.seccions)
        vr.marcadors = []
        vr._undo_touch_base()          # estat de partida consolidat
        self.assertTrue(vr.afegeix_marcador_lliure(12.0))
        self.assertEqual(len(vr.marcadors), 1)
        self.assertAlmostEqual(vr.marcadors[0], 12.0, places=6)
        self.assertEqual(len(vr.tempo_trams), 2)
        self.assertEqual(len(vr.seccions), 2)
        # MOURE la frontera no arrossega el marcador
        vr._on_tempo_mogut(1, "ini", 13.0)
        self.assertAlmostEqual(vr.tempo_trams[1][0], 13.0, places=6)
        self.assertAlmostEqual(vr.marcadors[0], 12.0, places=6)
        vr.undo()
        self.assertAlmostEqual(vr.marcadors[0], 12.0, places=6)
        # ELIMINAR la frontera NO s'endú el marcador: és independent
        self.assertTrue(vr._elimina_tram(1))
        self.assertEqual(len(vr.tempo_trams), 1)
        self.assertEqual(len(vr.marcadors), 1)
        # es desfà el mapa, però el marcador no hi era lligat
        vr.undo()
        self.assertEqual(len(vr.marcadors), 1)
        self.assertEqual(len(vr.tempo_trams), 2)

    def test_fusionar_una_frontera_no_esborra_el_marcador(self):
        """La frontera desapareix, però el marcador independent es queda."""
        vr = self.w.visor_ref
        vr.tempo_trams = [(0.0, 30.0, 120.0, 4, 4),
                          (30.0, 60.0, 120.0, 4, 4)]
        vr.marcadors = [30.0]
        vr._undo_touch_base()          # estat de partida consolidat
        self.assertTrue(vr._fusiona_tram(0, "seguent"))
        self.assertEqual(len(vr.tempo_trams), 1)
        self.assertEqual(vr.marcadors, [30.0])
        vr.undo()
        self.assertEqual(len(vr.tempo_trams), 2)
        self.assertEqual(len(vr.marcadors), 1)
        self.assertAlmostEqual(vr.marcadors[0], 30.0, places=6)

    def test_tecla_mes_talla_tempo_i_estructura(self):
        """`+` talla tempo i estructura al cursor, sense crear cap marcador."""
        vr = self.w.visor_ref
        idx = self.w.cb_graella.findData("qm_beats")
        self.w.cb_graella.setCurrentIndex(idx)
        self.w._beats_actuals = {"beats": [10.0, 20.0], "downbeats": []}
        vr.pos = 10.0
        self.assertTrue(self.w._talla_tempo_i_estructura_cursor())
        self.assertEqual(len(vr.marcadors), 0)
        self.assertIn(10.0, [round(float(t[0]), 6) for t in vr.tempo_trams])
        self.assertFalse(self.w._talla_tempo_i_estructura_cursor())
        vr.pos = 20.0
        self.assertTrue(self.w._talla_tempo_i_estructura_cursor())
        self.assertIn(20.0, [round(float(t[0]), 6) for t in vr.tempo_trams])
        self.assertEqual(len(vr.marcadors), 0)

    def test_tecla_mes_sense_qm_usa_graella(self):
        vr = self.w.visor_ref
        idx = self.w.cb_graella.findData("qm_beats")
        self.w.cb_graella.setCurrentIndex(idx)
        self.w.tb_snap.setChecked(True)
        self.w._canvia_snap()
        self.w._beats_actuals = None
        vr.pos = 10.0
        abans = [tuple(t) for t in vr.tempo_trams]
        self.assertTrue(self.w._talla_tempo_i_estructura_cursor())
        self.assertGreater(len(vr.tempo_trams), len(abans))
        self.assertEqual(len(vr.marcadors), 0)

    def test_snap_off_usa_el_cursor_cru_sense_qm(self):
        """Amb Snap desactivat, M usa el cursor encara que la graella siga QM."""
        vr = self.w.visor_ref
        idx = self.w.cb_graella.findData("qm_beats")
        self.w.cb_graella.setCurrentIndex(idx)
        self.w.tb_snap.setChecked(False)
        self.w._canvia_snap()
        self.w._beats_actuals = None
        vr.pos = 1.202
        class _Dlg:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return True

            def resultat(self):
                return {"tipus": "marcador", "text": ""}

        with patch.object(self.w, "_missatge_info") as info, \
                patch("app.dialegs.DialegMarcador", _Dlg):
            self.assertTrue(self.w._marcador_cursor())
        self.assertAlmostEqual(vr.marcadors[0], 1.202, places=6)
        self.assertEqual(info.call_count, 0)

    def test_marcador_cursor_guarda_el_text_del_dialeg(self):
        vr = self.w.visor_ref
        self.w.tb_snap.setChecked(False)
        self.w._canvia_snap()
        vr.pos = 2.5

        class _Dlg:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return True

            def resultat(self):
                return {"tipus": "seccio", "text": "Tornada"}

        with patch("app.dialegs.DialegMarcador", _Dlg):
            self.assertTrue(self.w._marcador_cursor())
        self.assertEqual(vr.marcador_tipus[2.5], "seccio")
        self.assertEqual(vr.marcador_text[2.5], "Tornada")

    def test_marcador_cursor_crea_inici_analisi_i_compas(self):
        vr = self.w.visor_ref
        self.w.tb_snap.setChecked(False)
        self.w._canvia_snap()

        class _DlgInici:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return True

            def resultat(self):
                return {"tipus": "inici_analisi"}

        vr.pos = 2.0
        with patch("app.dialegs.DialegMarcador", _DlgInici):
            self.assertTrue(self.w._marcador_cursor())
        self.assertEqual(vr.marcador_tipus[2.0], "inici_analisi")

        class _DlgCompas:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return True

            def resultat(self):
                return {"tipus": "compas", "num": 6, "den": 8,
                        "unit": "negra_punt"}

        vr.pos = 3.0
        with patch("app.dialegs.DialegMarcador", _DlgCompas):
            self.assertTrue(self.w._marcador_cursor())
        self.assertEqual(vr.marcador_tipus[3.0], "compas")
        self.assertEqual(vr.marcador_text[3.0], "6/8|negra_punt")

    def test_diversos_marcadors_al_mateix_temps_a_la_ui(self):
        vr = self.w.visor_ref
        vr.marcadors_id = []
        vr.marcadors = []
        vr.marcador_tipus = {}
        vr.marcador_text = {}
        vr._pinta_marcadors()
        self.assertTrue(vr.afegeix_marcador_compas(
            3.45, 6, 8, "negra_punt"))
        self.assertTrue(vr.afegeix_marcador_lliure(
            3.45, "marcador", "Text lliure"))
        self.assertTrue(self.w._marca_analisi_temps("inici_analisi", 3.45))
        regs = vr._registres_marcadors()
        self.assertEqual(len(regs), 3)
        self.assertEqual([m.t for m in regs], [3.45, 3.45, 3.45])
        self.assertEqual([m.tipus for m in regs],
                         ["inici_analisi", "compas", "marcador"])
        self.assertEqual(vr.llista_marcadors.rowCount(), 3)
        ident = next(m.id for m in regs if m.tipus == "marcador")
        self.assertTrue(vr._mou_marcador(3.45, 4.0, ident))
        regs = vr._registres_marcadors()
        self.assertEqual([m.t for m in regs], [3.45, 3.45, 4.0])
        self.assertEqual(next(m for m in regs if m.id == ident).text,
                         "Text lliure")

    def test_beats_antics_no_es_hereten_en_carregar_projecte(self):
        self.w._beats_actuals = {"beats": [1.0, 2.0], "downbeats": []}
        self.w.projecte.dades.pop("analisi_beats", None)
        self.w._aplica_beats_guardats(self.w.visor_ref)
        self.assertIsNone(self.w._beats_actuals)

    def test_tecla_mes_amb_graella_bpm_usa_aquesta_graella(self):
        vr = self.w.visor_ref
        self.w._beats_actuals = {"beats": [20.3], "downbeats": []}
        idx = self.w.cb_graella.findData("negra")
        self.w.cb_graella.setCurrentIndex(idx)
        vr.pos = 20.24
        self.assertTrue(self.w._talla_tempo_i_estructura_cursor())
        self.assertIn(20.0, [round(float(t[0]), 6) for t in vr.tempo_trams])
        self.assertEqual(len(vr.marcadors), 0)

    def test_tecla_mes_sempre_usa_el_beat_qm_mes_proper(self):
        vr = self.w.visor_ref

        class _DialegQM:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return True

            def seleccions(self):
                return 0, 0

        idx = self.w.cb_graella.findData("qm_beats")
        self.w.cb_graella.setCurrentIndex(idx)
        self.w._beats_actuals = {"beats": [20.0, 20.6], "downbeats": []}
        vr.pos = 20.45             # el més pròxim és 20.6, no 20.0
        with patch("app.dialeg_tall_qm.DialegTallQM", _DialegQM):
            self.assertTrue(self.w._talla_tempo_i_estructura_cursor())
        self.assertIn(20.6, [round(float(t[0]), 6) for t in vr.tempo_trams])
        self.assertEqual(len(vr.marcadors), 0)

    def test_escriure_un_plus_en_un_camp_no_crea_marcador(self):
        """El filtre ignora «+» quan l'objectiu és un camp de text."""
        from PyQt5.QtGui import QKeyEvent
        vr = self.w.visor_ref
        vr.pos = 15.0
        n_t = len(vr.tempo_trams)
        ev = QKeyEvent(QEvent.KeyPress, Qt.Key_Plus, Qt.NoModifier, "+")
        self.assertFalse(self.w.eventFilter(vr.ed_nom, ev))
        self.assertEqual(len(vr.marcadors), 0)
        self.assertEqual(len(vr.tempo_trams), n_t)

    def test_edita_n_compassos_mou_la_fi_i_recalcula_el_vei(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        self.assertTrue(vr.edita_n_compassos(1, 12, 3, 4))
        self.assertEqual(vr.tempo_trams[0], trams[0])
        self.assertEqual(vr.tempo_trams[1][:2], (10.0, 34.0))
        self.assertEqual(vr.tempo_trams[1][3:], (3, 4))
        self.assertAlmostEqual(vr.tempo_trams[1][2], 90.0, places=6)
        self.assertAlmostEqual(vr.tempo_trams[2][0], 34.0, places=6)
        self.assertAlmostEqual(vr.tempo_trams[2][1], 60.0, places=6)
        self.assertAlmostEqual(vr.tempo_trams[2][2], 120.0, places=5)

    def test_edita_n_compassos_no_es_bloqueja_per_altres_clips(self):
        vr = self.w.visor_ref
        # El tercer clip és deliberadament fora de graella; editar l'N del
        # segon no s'ha de bloquejar per un clip aliè.
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 40.0, 130.0, 7, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        self.assertTrue(vr.edita_n_compassos(1, 12, 3, 4))
        self.assertEqual(vr.tempo_trams[1][3:], (3, 4))
        self.assertEqual(vr.tempo_trams[1][:2], (10.0, 34.0))
        self.assertEqual(vr.tempo_trams[2][3:], (7, 4))
        self.assertAlmostEqual(vr.tempo_trams[2][0], 34.0, places=6)

    def test_eliminar_abans_de_l_ultim_conserva_bpm_i_4_4(self):
        """El veí dret últim absorbeix el buit sense canviar BPM ni compàs."""
        from app import mapa_tempo
        vr = self.w.visor_ref
        trams = [
            mapa_tempo.TramMapa(0.0, 10.0, 120.0, "normal", "4/4", "", 5.0,
                                "negra"),
            mapa_tempo.TramMapa(10.0, 12.0, 100.0, "normal", "3/4", "", 1.0,
                                "negra"),
            mapa_tempo.TramMapa(12.0, 60.0, 130.0, "normal", "4/4", "", 26.0,
                                "negra"),
        ]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        vr.set_bloquejos_tempo(bpm=True)
        self.assertTrue(vr._elimina_tram(1))
        ultim = vr.tempo_trams[1]
        self.assertAlmostEqual(float(ultim[0]), 10.0, places=6)
        self.assertAlmostEqual(float(ultim[1]), 60.0, places=6)
        self.assertAlmostEqual(float(ultim[2]), 130.0, places=6)
        self.assertEqual(ultim[3:], (4, 4))
        self.assertAlmostEqual(float(ultim.n), 50.0 / (4 * 60.0 / 130.0),
                               places=6)

    def test_mou_frontera_penultim_allarga_un_compas(self):
        """Allargar el penúltim +1 compàs deixa l'últim amb N fraccionari."""
        from app import mapa_tempo
        vr = self.w.visor_ref
        bpm = 131.0
        bar = 4.0 * 60.0 / bpm
        b1, b2 = 5.0 * bar, 10.0 * bar
        trams = [
            mapa_tempo.TramMapa(0.0, b1, bpm, "normal", "4/4", "", 5.0,
                                "negra"),
            mapa_tempo.TramMapa(b1, b2, bpm, "normal", "4/4", "", 5.0,
                                "negra"),
            mapa_tempo.TramMapa(b2, 60.0, bpm, "normal", "4/4", "", None,
                                "negra"),
        ]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        vr.set_bloquejos_tempo(bpm=True)
        # Allarga el penúltim exactament un compàs: l'últim conserva BPM i N
        # fraccionari.
        nous = vr._mou_frontera_ui(
            vr.tempo_trams, 2, b2 + bar, 60.0, ref_idx=1)
        self.assertIsNotNone(nous)
        self.assertTrue(vr.aplica_tempo_trams(nous))
        _primer, penultim, ultim = vr.tempo_trams
        self.assertAlmostEqual(float(penultim[1]), b2 + bar, places=6)
        self.assertAlmostEqual(float(penultim[2]), bpm, places=6)
        self.assertAlmostEqual(float(penultim.n), 6.0, places=6)
        self.assertAlmostEqual(float(ultim[0]), b2 + bar, places=6)
        self.assertAlmostEqual(float(ultim[1]), 60.0, places=6)
        self.assertAlmostEqual(float(ultim[2]), bpm, places=6)
        self.assertAlmostEqual(float(ultim.n), (60.0 - (b2 + bar)) / bar,
                               places=6)

    def test_eliminar_frontera_el_vei_dret_ocupa_l_espai(self):
        vr = self.w.visor_ref
        b1, final = 3.330396, 16.582354
        beats = ([i * b1 / 8 for i in range(8)]
                 + [b1 + i * (final - b1) / 32 for i in range(32)])
        vr.snap_mode = "qm_beats"
        vr.qm_beats = beats
        trams = [(0.0, b1, 144.127, 4, 4),
                 (b1, final, 144.127, 4, 4),
                 (final, 60.0, 138.561, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        self.assertTrue(vr._elimina_tram(1))
        esq = vr.tempo_trams[0]
        dret = vr.tempo_trams[1]
        self.assertAlmostEqual(float(esq[1]), b1, places=6)
        self.assertAlmostEqual(float(dret[0]), b1, places=6)
        self.assertAlmostEqual(float(dret[1]), 60.0, places=6)
        self.assertEqual(dret[3:], (4, 4))

    def test_reparacio_amb_negra_amb_punt_9_8(self):
        """La reparació també ha d'aplicar la unitat del beat (4,5 negres)."""
        from app import visor_tempo as VT

        class _Boto:
            pass

        class _Caixa:
            AcceptRole = 0
            ActionRole = 1
            RejectRole = 2
            Warning = 3

            def __init__(self, *_a, **_k):
                self.botons = []

            def setIcon(self, *_a):
                pass

            def setWindowTitle(self, *_a):
                pass

            def setText(self, *_a):
                pass

            def setInformativeText(self, *_a):
                pass

            def addButton(self, text, _role):
                b = _Boto()
                b.text = text
                self.botons.append(b)
                return b

            def setDefaultButton(self, *_a):
                pass

            def exec_(self):
                pass

            def clickedButton(self):
                return next(b for b in self.botons
                            if b.text.startswith("Canvia a"))

        vr = self.w.visor_ref
        vr.beat_unit = "negra_punt"
        vr.snap_on = True
        vr.snap_mode = "qm_beats"
        vr.qm_beats = [0.0, 0.75, 1.5]
        trams = [(0.0, 2.25, 120.0, 9, 8)]
        vr.tempo_trams = list(trams)
        with patch.object(VT, "QMessageBox", _Caixa):
            self.assertTrue(vr._repara_compas_no_enter(
                0, 120.0, 4, 4, 1.5, trams, desa=False))
        self.assertEqual(tuple(vr.tempo_trams[0][3:]), (9, 8))
        # 60 s en 9/8 a 120 BPM = 26,667 compassos; l'últim pot ser
        # fraccionari perquè el final de la WAV és fix.
        self.assertAlmostEqual(vr.tempo_trams[0][2], 120.0, places=6)
        self.assertAlmostEqual(float(vr.tempo_trams[0].n), 26.666666, places=5)

    def test_edita_tempo_objectiu_mou_la_fi_i_recalcula_el_vei(self):
        """Regla C+A: el tram editat fixa fi; el veí conserva N/x i recalcula BPM."""
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4), (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        self.assertTrue(vr.edita_tempo_objectiu(1, 100.0, 3, 4))
        self.assertEqual(vr.tempo_trams[0], trams[0])       # intacte
        self.assertAlmostEqual(vr.tempo_trams[1][2], 100.0, places=6)
        self.assertAlmostEqual(vr.tempo_trams[1][1], 28.0, places=6)
        self.assertAlmostEqual(vr.tempo_trams[2][0], 28.0, places=6)
        self.assertAlmostEqual(vr.tempo_trams[2][1], 60.0, places=6)
        self.assertAlmostEqual(vr.tempo_trams[2][2], 120.0, places=6)

    def test_edita_tempo_objectiu_canviar_signatura_mou_la_fi(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4), (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        # S3/L3: 7/8 necessita una unitat que dividix el compàs (corxera).
        self.assertTrue(vr.canvia_unitat_tram(1, "corxera"))
        # N=10 es conserva; 7/8 a 84 BPM → 25 s, fi=35.
        self.assertTrue(vr.edita_tempo_objectiu(1, 84.0, 7, 8))
        self.assertEqual(vr.tempo_trams[0], trams[0])
        self.assertEqual(vr.tempo_trams[1][0], 10.0)
        self.assertEqual(vr.tempo_trams[1][3:], (7, 8))
        self.assertEqual(vr.tempo_trams[1][2], 84.0)
        self.assertAlmostEqual(vr.tempo_trams[1][1], 35.0, places=6)
        self.assertAlmostEqual(vr.tempo_trams[2][0], 35.0, places=6)
        # L'últim conserva BPM/compàs i queda amb N fraccionari.
        self.assertAlmostEqual(vr.tempo_trams[2][2], 120.0, places=6)
        self.assertEqual(vr.tempo_trams[2][3:], (4, 4))
        self.assertAlmostEqual(vr.tempo_trams[2].n, 25.0 / 2.0, places=6)

    def test_edicio_manual_mou_com_a_màxim_una_frontera(self):
        """Editar N mou només la frontera compartida seleccionat/veí dret."""
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        abans = ([float(t[0]) for t in vr.tempo_trams]
                 + [float(vr.tempo_trams[-1][1])])
        self.assertTrue(vr.edita_n_compassos(1, 12, 3, 4))
        despres = ([float(t[0]) for t in vr.tempo_trams]
                   + [float(vr.tempo_trams[-1][1])])
        canviades = [i for i, (a, b) in enumerate(zip(abans, despres))
                     if abs(a - b) > 1e-6]
        self.assertEqual(canviades, [2])

    def test_recalcul_de_durada_fixa_no_mou_cap_frontera(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        abans = ([float(t[0]) for t in vr.tempo_trams]
                 + [float(vr.tempo_trams[-1][1])])
        self.assertTrue(vr.canvia_compassos_tram(1, 1))
        despres = ([float(t[0]) for t in vr.tempo_trams]
                   + [float(vr.tempo_trams[-1][1])])
        self.assertEqual(despres, abans)

    def test_boto_recalcul_fix_des_del_dialeg_no_mou_fronteres(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        vistos = []

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                vistos.append(self)
                self.sp_n.setValue(12)
                self.ed_compas.setText("3/4")
                self.b_aplica_n.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg):
            vr._on_tempo_edit(1)
        self.assertEqual(vistos[0]._info["n_enter"], 12)
        self.assertEqual(vr.tempo_trams[1][:2], (10.0, 30.0))
        # Sense compàs canviat, Fix N busca un compàs que conserve el BPM:
        # 20 s amb N=12 a 90 BPM són 5/8, no 3/4 amb 108 BPM.
        self.assertEqual(vr.tempo_trams[1][3:], (5, 8))
        self.assertAlmostEqual(vr.tempo_trams[1][2], 90.0, places=6)
        self.assertEqual(vr.tempo_trams[1].beat_unit, "corxera")
        self.assertEqual(vr.tempo_trams[2], trams[2])
        vr.undo()
        self.assertEqual([tuple(t) for t in vr.tempo_trams], trams)

    def test_dialeg_n_fix_amb_compas_canviat_deriva_la_unitat(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 4, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.sp_n.setValue(12)
                self.ed_compas.setText("7/8")
                self.b_aplica_n.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg),                 patch.object(QW.QMessageBox, "warning"):
            vr._on_tempo_edit(1)
        tr = vr.tempo_trams[1]
        self.assertEqual(tr.compassos, "7/8")
        self.assertEqual(tr.n, 12)
        self.assertAlmostEqual(float(tr.bpm), 126.0, places=6)
        self.assertEqual(tr.beat_unit, "corxera")
        self.assertEqual(tr[:2], (10.0, 30.0))

    def test_dialeg_bpm_fix_sense_compas_canviat_adapta_el_compas(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 120.0, 4, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.sp_bpm.setValue(90.0)
                self.b_aplica_bpm.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg),                 patch.object(QW.QMessageBox, "warning"):
            vr._on_tempo_edit(1)
        tr = vr.tempo_trams[1]
        self.assertEqual(tr.compassos, "3/4")
        self.assertAlmostEqual(float(tr.bpm), 90.0, places=6)
        self.assertEqual(tr.n, 10)
        self.assertEqual(tr[:2], (10.0, 30.0))

    def test_resol_fix_bpm_filtra_la_unitat_explicita(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        tr = mapa_tempo.TramMapa(
            0.0, 16.8, 120.0, "normal", "6/8", "2+2+2", 9, "negra")
        vr.tempo_trams = [tr, tr]
        nou = vr._resol_fix_bpm(tr, 100.0, idx=0)
        # 7/8 seria el candidat més pròxim, però no encaixa amb la unitat
        # explícita negra; el filtre passa a 2/2 (bq 4) i conserva la unitat.
        self.assertEqual(nou.compassos, "2/2")
        self.assertAlmostEqual(float(nou.bpm), 100.0, places=6)
        self.assertEqual(nou.n, 7)
        self.assertEqual(nou.beat_unit, "negra")

    def test_dialeg_bpm_fix_usa_el_compas_del_camp(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.ed_compas.setText("4/4")
                self.sp_bpm.setValue(120.0)
                self.b_aplica_bpm.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg),                 patch.object(QW.QMessageBox, "warning"):
            vr._on_tempo_edit(1)
        tr = vr.tempo_trams[1]
        self.assertEqual(tr.compassos, "4/4")
        self.assertAlmostEqual(float(tr.bpm), 120.0, places=6)
        self.assertAlmostEqual(float(tr.n), 10.0, places=6)

    def test_dialeg_bpm_fix_rebutja_compas_incompatible(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.ed_compas.setText("3/4")
                self.sp_bpm.setValue(100.0)
                self.b_aplica_bpm.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg),                 patch.object(QW.QMessageBox, "warning"):
            vr._on_tempo_edit(1)
        self.assertEqual([tuple(t) for t in vr.tempo_trams], trams)

    def test_dialeg_bpm_amb_compas_bloquejat_incompatible_rebutja(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.chk_lock_compas.setChecked(True)
                self.sp_bpm.setValue(100.0)
                self.b_aplica_bpm.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg),                 patch.object(QW.QMessageBox, "warning"):
            vr._on_tempo_edit(1)
        self.assertEqual([tuple(t) for t in vr.tempo_trams], trams)

    def test_dialeg_bpm_mobil_usa_el_compas_del_camp(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.rb_mobil.setChecked(True)
                self.ed_compas.setText("4/4")
                self.sp_bpm.setValue(120.0)
                self.b_aplica_bpm.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg),                 patch.object(QW.QMessageBox, "warning"):
            vr._on_tempo_edit(1)
        tr = vr.tempo_trams[1]
        self.assertEqual(tr.compassos, "4/4")
        self.assertAlmostEqual(float(tr.bpm), 120.0, places=6)
        self.assertAlmostEqual(float(tr.n), 10.0, places=6)

    def test_duplicar_bloquejat_no_toca_altres_carrils(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        abans_ac = list(vr.acords)
        abans_sec = list(vr.seccions)
        with patch.object(vr, "aplica_tempo_trams", return_value=False):
            self.assertFalse(vr._duplica_seleccio([("tempo", 0)]))
        self.assertEqual(vr.acords, abans_ac)
        self.assertEqual(vr.seccions, abans_sec)

    def test_seccio_0_no_deixa_forat_inicial(self):
        vr = self.w.visor_ref
        vr.seccions = [(0.0, 30.0, "A", "A"), (30.0, 60.0, "B", "B")]
        vr.timeline.set_data(vr.acords, vr.seccions)
        vr._undo_touch_base()
        self.assertTrue(vr.mou_seccio(0, 5.0, 30.0))
        self.assertAlmostEqual(float(vr.seccions[0][0]), 0.0, places=6)
        self.assertAlmostEqual(float(vr.seccions[0][1]), 5.0, places=6)
        self.assertAlmostEqual(float(vr.seccions[-1][1]), 60.0, places=6)
        for a, b in zip(vr.seccions, vr.seccions[1:]):
            self.assertAlmostEqual(float(a[1]), float(b[0]), places=6)

    def test_normalitzacio_de_cobertura_emet_avis_visible(self):
        vr = self.w.visor_ref
        vr.seccions = [(5.0, 60.0, "A", "A")]
        vistos = []
        vr.infoMissatge.connect(vistos.append)
        self.assertTrue(vr._normalitza_cobertura())
        self.assertTrue(vistos)
        self.assertIn("normalitzat", vistos[-1].lower())

    def test_copy_de_tempo_conserva_metadades(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            mapa_tempo.TramMapa(0.0, 10.0, 120.0, "rubato", "7/8",
                                "2+2+3", 4.0, "negra_punt"),
            mapa_tempo.TramMapa(10.0, 60.0, 120.0, "normal", "4/4",
                                "", 20.0, "negra"),
        ]))
        vr.timeline.select_clip("tempo", 0)
        vr.timeline.copy_selection()
        tr = vr.timeline._clipboard["tempo"][0]
        self.assertEqual((tr.tipus, tr.agrupacio, tr.beat_unit),
                         ("rubato", "2+2+3", "negra_punt"))

    def test_enganxar_tempo_conserva_metadades(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            mapa_tempo.TramMapa(0.0, 10.0, 120.0, "normal", "4/4",
                                "", 5.0, "negra"),
            mapa_tempo.TramMapa(10.0, 20.0, 120.0, "rubato", "7/8",
                                "2+2+3", 5.0, "negra_punt"),
            mapa_tempo.TramMapa(20.0, 60.0, 120.0, "normal", "4/4",
                                "", 20.0, "negra"),
        ]))
        vr.timeline.select_clip("tempo", 1)
        vr.timeline._snap_on = False
        vr.timeline.copy_selection()
        buf = dict(vr.timeline._clipboard)
        vr._enganxa_seleccio(buf, 20.0)
        tr = next(t for t in vr.tempo_trams
                  if abs(float(t.ini) - 20.0) <= 1e-6)
        self.assertEqual((tr.tipus, tr.agrupacio, tr.beat_unit),
                         ("rubato", "2+2+3", "negra_punt"))

    def test_dialeg_candau_n_rebutja_un_bpm_que_canvia_n(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.chk_lock_n.setChecked(True)
                self.sp_bpm.setValue(100.0)
                self.b_aplica_bpm.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg),                 patch.object(QW.QMessageBox, "warning"):
            vr._on_tempo_edit(1)
        self.assertEqual([tuple(t) for t in vr.tempo_trams], trams)

    def test_dialeg_candau_n_protegeix_el_vei_mobil(self):
        """El candau N del diàleg també bloqueja el veí recalculat."""
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 96.0, 4, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.chk_lock_n.setChecked(True)
                self.rb_mobil.setChecked(True)
                self.ed_compas.setText("7/8")
                self.b_aplica_compas.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg),                 patch.object(QW.QMessageBox, "warning") as warning:
            vr._on_tempo_edit(1)
        self.assertEqual([tuple(t) for t in vr.tempo_trams], trams)
        self.assertTrue(warning.called)
        self.assertIn("clip 3", str(warning.call_args))

    def test_dialeg_candau_bpm_protegeix_el_canvi_d_unitat(self):
        """Mantenir número canvia el BPM intern; el candau BPM ho ha de vedar."""
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 120.0, 4, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.chk_lock_bpm.setChecked(True)
                i = self.panell_unitat.cb_unitat.findData("blanca")
                self.panell_unitat.cb_unitat.setCurrentIndex(i)
                self.panell_unitat.rb_numero.setChecked(True)
                self.b_aplica_unitat.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg),                 patch.object(QW.QMessageBox, "warning") as warning:
            vr._on_tempo_edit(1)
        self.assertEqual([tuple(t) for t in vr.tempo_trams], trams)
        self.assertTrue(warning.called)

    def test_dialeg_mobil_mou_la_fi_i_recalcula_el_vei(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.rb_mobil.setChecked(True)
                self.sp_bpm.setValue(100.0)
                self.b_aplica_bpm.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg),                 patch.object(QW.QMessageBox, "warning"):
            vr._on_tempo_edit(1)
        self.assertLess(float(vr.tempo_trams[1][1]), 30.0)
        self.assertAlmostEqual(float(vr.tempo_trams[2][0]),
                               float(vr.tempo_trams[1][1]), places=6)

    def test_x2_i_div2_no_canvien_el_compas_i_respecten_n_fraccionari(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 60.0, 130.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        abans = float(vr.tempo_trams[1].n)
        self.assertTrue(vr.canvia_compassos_tram(1, factor=2.0))
        self.assertEqual(vr.tempo_trams[1].compassos, "4/4")
        self.assertAlmostEqual(float(vr.tempo_trams[1].n), abans * 2.0,
                               places=6)
        self.assertAlmostEqual(float(vr.tempo_trams[1].bpm), 260.0,
                               places=6)

    def test_dialeg_aplica_n_sense_canvis_no_avisa(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.sp_n.setValue(10.0)
                self.b_aplica_n.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg),                 patch.object(QW.QMessageBox, "warning") as warning:
            vr._on_tempo_edit(1)
        warning.assert_not_called()
        self.assertEqual([tuple(t) for t in vr.tempo_trams], trams)

    def test_dialeg_n_fraccionari_interior_es_rebutja(self):
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.sp_n.setValue(5.5)
                self.b_aplica_n.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg),                 patch.object(QW.QMessageBox, "warning"):
            vr._on_tempo_edit(1)
        self.assertEqual([tuple(t) for t in vr.tempo_trams], trams)

    def test_dialeg_operacio_x2_es_un_sol_desfer(self):
        vr = self.w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams(
            [(0.0, 10.0, 120.0, 4, 4), (10.0, 60.0, 130.0, 4, 4)]))
        abans = float(vr.tempo_trams[1].bpm)

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.b_x2.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg):
            vr._on_tempo_edit(1)
        self.assertAlmostEqual(float(vr.tempo_trams[1].bpm),
                               abans * 2.0, places=6)
        vr.undo()
        self.assertAlmostEqual(float(vr.tempo_trams[1].bpm), abans,
                               places=6)

    def test_dialeg_rubato_converteix_el_clip(self):
        vr = self.w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams(
            [(0.0, 60.0, 120.0, 4, 4)]))

        class _Dlg(dialegs.DialegTramTempo):
            def exec_(self):
                self.chk_rubato.click()
                self.reject()
                return QW.QDialog.Rejected

        with patch.object(dialegs, "DialegTramTempo", _Dlg):
            vr._on_tempo_edit(0)
        self.assertEqual(vr.tempo_trams[0].tipus, "rubato")
        vr.undo()
        self.assertEqual(vr.tempo_trams[0].tipus, "normal")

    def test_el_marcador_no_arrossega_la_frontera_d_estructura(self):
        """Moure un marcador no canvia cap clip d'estructura."""
        vr = self.w.visor_ref
        vr.seccions = [(0.0, 10.0, "A", "A"), (10.0, 20.0, "B", "B"),
                       (20.0, 60.0, "A", "A")]
        vr.marcadors = [10.0]
        vr.timeline.set_data(vr.acords, vr.seccions)
        before = list(vr.seccions)
        self.assertTrue(vr._mou_marcador(10.0, 12.0))
        self.assertAlmostEqual(float(vr.marcadors[0]), 12.0, places=6)
        self.assertEqual(vr.seccions, before)

    def test_el_marcador_no_buida_una_seccio_que_no_hi_cap(self):
        """Si la secció no pot seguir el marcador, no es toca (no queda buida)."""
        vr = self.w.visor_ref
        vr.seccions = [(0.0, 10.0, "A", "A"), (10.0, 10.5, "B", "B"),
                       (10.5, 60.0, "C", "C")]
        vr.marcadors = [10.0]
        vr.timeline.set_data(vr.acords, vr.seccions)
        before = list(vr.seccions)
        self.assertTrue(vr._mou_marcador(10.0, 10.6))
        self.assertAlmostEqual(float(vr.marcadors[0]), 10.6, places=6)
        self.assertEqual(vr.seccions, before)

    def test_enter_talla_nomes_el_tempo(self):
        vr = self.w.visor_ref
        vr.tempo_trams = [(0.0, 60.0, 120.0, 4, 4)]
        vr.seccions = [(0.0, 60.0, "A", "A")]
        vr.marcadors = []
        vr.timeline.set_data(vr.acords, vr.seccions)
        vr._undo_touch_base()
        self.assertTrue(vr.talla_tempo(12.0))
        self.assertEqual(len(vr.tempo_trams), 2)
        self.assertEqual(len(vr.seccions), 1)
        self.assertEqual(vr.marcadors, [])
        vr.undo()
        self.assertEqual(len(vr.tempo_trams), 1)

    def test_avis_de_mapa_amb_compassos_fraccionaris(self):
        vr = self.w.visor_ref
        vist = []
        vr.mapaInconsistent.connect(vist.append)
        vr.tempo_trams = [(0.0, 12.5, 120.0, 4, 4),
                          (12.5, 60.0, 120.0, 4, 4)]
        vr.comprova_mapa_sencers(forca=True)
        self.assertTrue(vist)
        self.assertIn("6.250 compassos", vist[-1])

    def test_enter_recalcula_si_queden_compassos_fraccionaris(self):
        vr = self.w.visor_ref
        vr.snap_on = False
        vr.tempo_trams = [(0.0, 60.0, 120.0, 4, 4)]
        vr.seccions = [(0.0, 60.0, "A", "A")]
        vr.timeline.set_data(vr.acords, vr.seccions)
        vr._undo_touch_base()
        self.assertTrue(vr.talla_tempo(12.5))
        self.assertEqual(len(vr.tempo_trams), 2)
        for i, tr in enumerate(vr.tempo_trams):
            if i == len(vr.tempo_trams) - 1:
                continue
            nb = tm._compassos_del_tram(tr, i)
            self.assertAlmostEqual(nb, round(nb), places=5)
        # El recalcul ha pogut canviar la signatura (ací 4/4 → 5/4) o el BPM.
        self.assertTrue(
            tuple(vr.tempo_trams[0][3:]) != (4, 4)
            or round(float(vr.tempo_trams[0][2]), 3) != 120.0
            or round(float(vr.tempo_trams[1][2]), 3) != 120.0)

    def test_plus_i_fin_funcionen_des_de_qualsevol_focus(self):
        """«+» i Fin són dreceres de finestra; els camps de text manen."""
        from PyQt5.QtTest import QTest
        from PyQt5.QtCore import Qt
        # Graella Auto (sense dependre de beats QM) perquè el cursor tinga snap.
        self.w.cb_graella.setCurrentIndex(self.w.cb_graella.findData(""))
        vr = self.w.visor_ref
        vr.pos = 12.0
        n_t, n_s = len(vr.tempo_trams), len(vr.seccions)
        # Des d'una llista (no és un camp de text): «+» talla les dos pistes.
        vr.llista_ac.setFocus()
        QTest.keyClick(vr.llista_ac, Qt.Key_Plus)
        QTest.qWait(1)              # deixa córrer el singleShot del guard
        self.assertEqual(len(vr.tempo_trams), n_t + 1)
        self.assertEqual(len(vr.seccions), n_s + 1)
        vr.undo()
        QTest.qWait(1)
        # Enter ja NO talla el tempo; Fin sí.
        vr.pos = 12.0
        vr.llista_ac.setFocus()
        QTest.keyClick(vr.llista_ac, Qt.Key_Return)
        self.assertEqual(len(vr.tempo_trams), n_t)
        self.assertEqual(len(vr.seccions), n_s)
        QTest.keyClick(vr.llista_ac, Qt.Key_End)
        self.assertEqual(len(vr.tempo_trams), n_t + 1)
        self.assertEqual(len(vr.seccions), n_s)
        vr.undo()
        QTest.qWait(1)
        # I des del timeline continuen funcionant, amb pulsacions noves.
        vr.pos = 18.0
        vr.timeline.setFocus()
        QTest.keyClick(vr.timeline, Qt.Key_Plus)
        QTest.qWait(1)
        self.assertEqual(len(vr.tempo_trams), n_t + 1)
        self.assertEqual(len(vr.seccions), n_s + 1)
        vr.undo()
        QTest.qWait(1)
        vr.pos = 12.0
        vr.timeline.setFocus()
        QTest.keyClick(vr.timeline, Qt.Key_End)
        self.assertEqual(len(vr.tempo_trams), n_t + 1)
        self.assertEqual(len(vr.seccions), n_s)

    def test_tall_qm_motor_i_dialeg_conjunt(self):
        """El tall QM usa el motor i el diàleg conjunt sense aplicar encara."""
        from app import mapa_tempo

        class _DialegFals:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return True

            def seleccions(self):
                return 0, 0

        vr = self.w.visor_ref
        vr.tempo_trams = [mapa_tempo.TramMapa(
            0.0, 60.0, 120.0, "normal", "4/4", "", 30, "negra")]
        vr.snap_on = True
        vr.snap_mode = "qm_beats"
        vr.qm_beats = [i * 0.5 for i in range(120)]
        # 20 + 40 beats: els dos costats són purs; no cal diàleg.
        self.assertTrue(vr.talla_tempo(10.0))
        self.assertEqual(len(vr.tempo_trams), 2)
        self.assertAlmostEqual(float(vr.tempo_trams[0].fi), 10.0)
        vr.undo()
        # 21 + 39 beats: cap costat és pura; el motor ha de proposar opcions.
        vr.tempo_trams = [mapa_tempo.TramMapa(
            0.0, 60.0, 120.0, "normal", "4/4", "", 30, "negra")]
        # L'undo ha restaurat els beats antics (buits); reactiva'ls per al
        # segon tall, que és el que ha d'entrar al motor QM.
        vr.qm_beats = [i * 0.5 for i in range(120)]
        with patch("app.dialeg_tall_qm.DialegTallQM", _DialegFals):
            out = vr._parteix_tempo_nou(10.5)
        self.assertIsNotNone(out)
        self.assertGreaterEqual(len(out), 2)
        self.assertAlmostEqual(float(out[0].ini), 0.0)
        self.assertAlmostEqual(float(out[-1].fi), 60.0)

    def test_tall_qm_cancel_atomic_i_play(self):
        """Cancel·lar el diàleg no toca res i el play queda en pausa."""
        from app import mapa_tempo

        class _DialegFals:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return False

            def seleccions(self):
                return 0, 0

        vr = self.w.visor_ref
        vr.tempo_trams = [mapa_tempo.TramMapa(
            0.0, 60.0, 120.0, "normal", "4/4", "", 30, "negra")]
        vr.seccions = [(0.0, 60.0, "A", "A")]
        vr.snap_on = True
        vr.snap_mode = "qm_beats"
        vr.qm_beats = [i * 0.5 for i in range(120)]
        vr.sona = True
        crides = []

        def _play_stop():
            crides.append(vr.sona)
            vr.sona = not vr.sona

        with patch.object(vr, "play_stop", side_effect=_play_stop):
            with patch("app.dialeg_tall_qm.DialegTallQM", _DialegFals):
                self.assertFalse(vr.talla_tempo_i_estructura(10.5))
        self.assertEqual(len(vr.tempo_trams), 1)
        self.assertEqual(len(vr.seccions), 1)
        self.assertFalse(vr.sona)
        self.assertEqual(crides, [True])

    def test_tall_qm_aplicar_reprèn_play(self):
        """Si s'aplica, el play es reprén des de la pausa."""
        from app import mapa_tempo

        class _DialegFals:
            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return True

            def seleccions(self):
                return 0, 0

        vr = self.w.visor_ref
        vr.tempo_trams = [mapa_tempo.TramMapa(
            0.0, 60.0, 120.0, "normal", "4/4", "", 30, "negra")]
        vr.snap_on = True
        vr.snap_mode = "qm_beats"
        vr.qm_beats = [i * 0.5 for i in range(120)]
        vr.sona = True
        crides = []

        def _play_stop():
            crides.append(vr.sona)
            vr.sona = not vr.sona

        with patch.object(vr, "play_stop", side_effect=_play_stop):
            with patch("app.dialeg_tall_qm.DialegTallQM", _DialegFals):
                self.assertTrue(vr.talla_tempo(10.5))
        self.assertTrue(vr.sona)
        self.assertEqual(crides, [True, False])

    def test_tall_qm_ab_cancel·la_despres_del_primer(self):
        """Si es cancel·la el segon tall A–B, no s'aplica cap dels dos."""
        from app import mapa_tempo

        class _DialegFals:
            resposta = [True, False]

            def __init__(self, *a, **k):
                pass

            def exec_(self):
                return self.resposta.pop(0)

            def seleccions(self):
                return 0, 0

        vr = self.w.visor_ref
        vr.tempo_trams = [mapa_tempo.TramMapa(
            0.0, 60.0, 120.0, "normal", "4/4", "", 30, "negra")]
        vr.snap_on = True
        vr.snap_mode = "qm_beats"
        vr.qm_beats = [i * 0.5 for i in range(120)]
        # B no cau en un múltiple exacte de compàs: el segon tall és ambigu
        # i ha d'obrir diàleg per poder provar la cancel·lació atòmica.
        vr.loop_a, vr.loop_b = 10.5, 19.5
        with patch("app.dialeg_tall_qm.DialegTallQM", _DialegFals):
            self.assertFalse(vr._parteix_tram_a_loop(0))
        self.assertEqual(len(vr.tempo_trams), 1)

    def test_tall_sense_beats_no_usa_qm(self):
        """Snap QM sense beats: el tall usa la graella del mapa, no QM."""
        from app import mapa_tempo
        vr = self.w.visor_ref
        vr.tempo_trams = [mapa_tempo.TramMapa(
            0.0, 60.0, 120.0, "normal", "4/4", "", 30, "negra")]
        vr._refresca_tempo_map()
        vr.snap_on = True
        vr.snap_mode = "qm_beats"
        vr.qm_beats = []
        with patch("app.dialeg_tall_qm.DialegTallQM",
                   side_effect=AssertionError("no ha d'obrir diàleg QM")):
            self.assertTrue(vr.talla_tempo(10.0))
        self.assertEqual(len(vr.tempo_trams), 2)
        self.assertAlmostEqual(float(vr.tempo_trams[0].fi), 10.0)

    def test_plus_teclat_numeric_talla_tempo_i_estructura(self):
        """El «+» del teclat numèric ha de fer el mateix que el de dalt."""
        from PyQt5.QtTest import QTest
        from PyQt5.QtCore import Qt
        self.w.cb_graella.setCurrentIndex(self.w.cb_graella.findData(""))
        vr = self.w.visor_ref
        vr.pos = 12.0
        n_t, n_s = len(vr.tempo_trams), len(vr.seccions)
        vr.timeline.setFocus()
        QTest.keyClick(vr.timeline, Qt.Key_Plus, Qt.KeypadModifier)
        QTest.qWait(1)
        self.assertEqual(len(vr.tempo_trams), n_t + 1)
        self.assertEqual(len(vr.seccions), n_s + 1)
        self.assertEqual(len(vr.marcadors), 0)

    def test_zero_talla_nomes_l_estructura(self):
        vr = self.w.visor_ref
        vr.tempo_trams = [(0.0, 60.0, 120.0, 4, 4)]
        vr.seccions = [(0.0, 60.0, "A", "A")]
        vr.timeline.set_data(vr.acords, vr.seccions)
        vr._undo_touch_base()
        self.assertTrue(vr.talla_estructura(12.0))
        self.assertEqual(len(vr.tempo_trams), 1)
        self.assertEqual(len(vr.seccions), 2)
        vr.undo()
        self.assertEqual(len(vr.seccions), 1)

    def test_plus_talla_tempo_i_estructura_sense_marcador(self):
        vr = self.w.visor_ref
        vr.tempo_trams = [(0.0, 60.0, 120.0, 4, 4)]
        vr.seccions = [(0.0, 60.0, "A", "A")]
        vr.marcadors = []
        vr.timeline.set_data(vr.acords, vr.seccions)
        vr._undo_touch_base()
        self.assertTrue(vr.talla_tempo_i_estructura(12.0))
        self.assertEqual(len(vr.tempo_trams), 2)
        self.assertEqual(len(vr.seccions), 2)
        self.assertEqual(vr.marcadors, [])
        vr.undo()
        self.assertEqual(len(vr.tempo_trams), 1)
        self.assertEqual(len(vr.seccions), 1)

    def test_editor_recalcula_el_que_falta_sense_qm(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        trams = [mapa_tempo.TramMapa(
            0.0, 60.0, 120.0, "normal", "2/4", n=60)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        self.assertTrue(vr.edita_tempo_guiat(0, num=4, den=4))
        tr = vr.tempo_trams[0]
        self.assertEqual(tr.compassos, "4/4")
        self.assertEqual(tr.n, 30.0)
        self.assertAlmostEqual(tr.bpm, 120.0, 6)
        self.assertTrue(vr.aplica_tempo_trams(trams))
        vr.set_snap(on=True, divisio="qm_beats")
        vr.set_snap_beats([i * 0.5 for i in range(120)], [])
        # L'Editor no consulta QM: N s'arredoneix al nombre enter habitual.
        self.assertTrue(vr.edita_tempo_guiat(0, num=7, den=4))
        self.assertEqual(vr.tempo_trams[0].compassos, "7/4")
        self.assertAlmostEqual(vr.tempo_trams[0].n, 17.0, 6)
        self.assertTrue(vr.aplica_tempo_trams(trams))
        self.assertTrue(vr.edita_tempo_guiat(0, num=4, den=4))
        self.assertEqual(vr.tempo_trams[0].n, 30.0)
        self.assertTrue(vr.edita_tempo_guiat(0, bpm=100.0))

    def test_tap_mana_i_el_ultim_clip_pot_quedar_fraccionari(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        trams = [mapa_tempo.TramMapa(
            0.0, 50.0, 120.0, "normal", "4/4", n=25)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        vr.set_snap(on=True, divisio="qm_beats")
        self.assertTrue(vr.edita_tempo_objectiu(
            0, 110.0, 4, 4, desa=False))
        tr = vr.tempo_trams[0]
        self.assertAlmostEqual(tr.bpm, 110.0, 6)
        self.assertAlmostEqual(tr.n, 60.0 * 110.0 / (4 * 60.0), 6)
        self.assertAlmostEqual(float(tr.n), round(float(tr.n)), 0)
        self.assertNotAlmostEqual(float(tr.n), round(float(tr.n)), 2)

    def test_tap_mobil_conserva_la_cua_fraccionaria_del_vei(self):
        """El TAP mòbil no ha de convertir en enter el N de l'últim veí."""
        from app import mapa_tempo
        vr = self.w.visor_ref
        vr.tempo_trams = [
            mapa_tempo.TramMapa(0.0, 10.0, 120.0, "normal", "4/4", "", 5.0,
                                "negra"),
            mapa_tempo.TramMapa(10.0, 20.0, 120.0, "normal", "4/4", "", 5.0,
                                "negra"),
            mapa_tempo.TramMapa(20.0, 60.0, 130.0, "normal", "4/4", "",
                                40.0 / (4 * 60.0 / 130.0), "negra"),
        ]
        self.assertTrue(vr.edita_tempo_tap_mobil(1, 100.0))
        ultim = vr.tempo_trams[-1]
        self.assertAlmostEqual(float(ultim.bpm), 130.0, places=6)
        self.assertFalse(float(ultim.n).is_integer())

    def test_tall_simple_amb_qm_no_obre_dialeg_si_el_tall_es_de_compas(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        trams = [mapa_tempo.TramMapa(
            0.0, 16.0, 120.0, "normal", "4/4", n=8)]
        vr.tempo_trams = list(trams)
        vr.snap_on = True
        vr.snap_mode = "qm_beats"
        vr.qm_beats = [i * 0.5 for i in range(32)]
        out = vr._parteix_tempo_nou(8.0, trams)
        self.assertIsNotNone(out)
        self.assertEqual([(t.ini, t.fi, t.n) for t in out],
                         [(0.0, 8.0, 4.0), (8.0, 16.0, 4.0)])

    def test_tall_qm_fallback_recalc_lead_in(self):
        """El tall al primer beat cau al recalc normal si QM no té esquerra."""
        from app import mapa_tempo
        vr = self.w.visor_ref
        tr = mapa_tempo.TramMapa(
            0.0, 20.0, 111.263902, "normal", "4/4", "", None, "negra")
        vr.tempo_trams = [tr]
        vr.snap_on = True
        vr.snap_mode = "qm_beats"
        vr.qm_beats = [0.278639] + [0.278639 + i * 0.5
                                    for i in range(1, 40)]
        out = vr._parteix_tempo_nou(0.278639, [tr])
        self.assertIsNotNone(out)
        self.assertEqual(len(out), 2)
        self.assertEqual((int(out[0][3]), int(out[0][4])), (1, 8))
        self.assertAlmostEqual(out[0][1], 0.278639, places=6)
        self.assertAlmostEqual(out[0][2], 107.666192, places=3)
        self.assertEqual((int(out[1][3]), int(out[1][4])), (4, 4))
        self.assertAlmostEqual(out[1][0], 0.278639, places=6)

    def test_tall_simple_qm_valida_el_nombre_de_beats(self):
        """7 beats no poden convertir-se en 8 negres de 4/4 via via ràpida."""
        from app import mapa_tempo
        vr = self.w.visor_ref
        tr = mapa_tempo.TramMapa(
            0.0, 60.0, 120.0, "normal", "4/4", "", 30, "negra")
        beats7 = [i * 0.5 for i in range(7)]
        beats16 = [i * 0.5 for i in range(16)]
        self.assertIsNone(vr._tall_simple_si_enter(8.0, [tr], beats7))
        self.assertIsNone(vr._tall_qm_si_es_facil(8.0, [tr], beats7))
        out7 = vr._tall_simple_si_enter(8.0, [tr], beats16)
        outq = vr._tall_qm_si_es_facil(8.0, [tr], beats16)
        self.assertIsNotNone(out7)
        self.assertIsNotNone(outq)
        self.assertEqual(out7[0].n, 4.0)
        self.assertEqual(outq[0].n, 4.0)

    def test_tall_qm_simple_amb_beat_fora_de_graella_i_cua_fraccionaria(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        trams = [mapa_tempo.TramMapa(
            0.0, 60.0, 120.0, "normal", "4/4", n=30)]
        vr.tempo_trams = list(trams)
        vr.snap_on = True
        vr.snap_mode = "qm_beats"
        vr.qm_beats = [8.1]
        out = vr._parteix_tempo_nou(8.1, trams)
        self.assertIsNotNone(out)
        self.assertEqual(out[0].n, 4.0)
        self.assertAlmostEqual(
            out[1].n, (60.0 - 8.1) / (4 * 60.0 / out[0].bpm), 6)

    def test_partir_per_la_meitat_cancelat_no_avisa_falsament(self):
        """Cancel·lar el diàleg QM no ha de mostrar l'avís de «cap combinació»."""
        from app import mapa_tempo
        from unittest.mock import patch
        vr = self.w.visor_ref
        vr.tempo_trams = [mapa_tempo.TramMapa(
            0.0, 60.0, 120.0, "normal", "4/4", "", 30, "negra")]
        vr._tall_qm_cancelat = True
        with patch.object(vr, "_beats_per_validacio", return_value=[1.0]), \
                patch.object(vr, "_parteix_tempo_nou", return_value=None), \
                patch.object(vr, "avis_editor") as avis:
            self.assertFalse(vr._parteix_tram_per_la_meitat(0))
        avis.assert_not_called()

    def test_tall_qm_dreta_ultima_fraccionaria_encara_que_esquerra_no_enter(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        trams = [mapa_tempo.TramMapa(
                    0.0, 2.264, 105.512, "normal", "4/4", n=1),
                 mapa_tempo.TramMapa(
                    2.264, 60.0, 105.512, "normal", "4/4", n=26)]
        vr.tempo_trams = list(trams)
        vr.snap_on = True
        vr.snap_mode = "qm_beats"
        vr.qm_beats = [11.536]
        out = vr._parteix_tempo_nou(11.536, trams)
        self.assertIsNotNone(out)
        self.assertEqual(out[1].n, 4.0)
        self.assertAlmostEqual(out[2].n, (60.0 - 11.536) /
                               (4 * 60.0 / out[1].bpm), 6)
        self.assertFalse(float(out[2].n).is_integer())

    def test_tall_qm_ultima_fraccionaria_sense_dialeg(self):
        """Si l'esquerra és única, la cua de l'últim clip no pregunta."""
        from app import mapa_tempo
        vr = self.w.visor_ref
        trams = [mapa_tempo.TramMapa(
            0.0, 99.9, 130.0, "normal", "4/4", "", 50, "negra")]
        vr.tempo_trams = list(trams)
        vr.snap_on = True
        vr.snap_mode = "qm_beats"
        vr.qm_beats = [i * 0.5 for i in range(200)]
        with patch("app.dialeg_tall_qm.DialegTallQM",
                   side_effect=AssertionError("no ha d'obrir diàleg")):
            out = vr._parteix_tempo_nou(10.0, trams)
        self.assertIsNotNone(out)
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0].compassos, "4/4")
        self.assertAlmostEqual(out[0].n, 5.0)
        self.assertEqual(out[1].compassos, "4/4")
        self.assertAlmostEqual(out[1].bpm, 130.0)
        self.assertAlmostEqual(
            out[1].n, (99.9 - 10.0) / (4 * 60.0 / 130.0))
        self.assertFalse(float(out[1].n).is_integer())

    def test_beats_qm_actualitzen_projecte_en_editar_audio(self):
        vr = self.w.visor_ref
        self.w._beats_actuals = {"motor": "qm", "beats": [1.0],
                                 "downbeats": [1.0]}
        self.w.projecte.dades["analisi_beats"] = {
            "motor": "qm", "beats": [1.0], "downbeats": [1.0]}
        vr.beatsChanged.emit([2.0, 3.0], [2.0])
        self.assertEqual(self.w._beats_actuals["beats"], [2.0, 3.0])
        self.assertEqual(self.w._beats_actuals["downbeats"], [2.0])
        self.assertEqual(
            self.w.projecte.dades["analisi_beats"]["beats"], [2.0, 3.0])
        self.assertTrue(self.w.dirty)

    def test_m_crea_un_marcador_lliure(self):
        vr = self.w.visor_ref
        vr.tempo_trams = [(0.0, 60.0, 120.0, 4, 4)]
        vr.seccions = [(0.0, 60.0, "A", "A")]
        vr.marcadors = []
        vr._undo_touch_base()
        self.assertTrue(vr.afegeix_marcador_lliure(12.0))
        self.assertEqual(len(vr.marcadors), 1)
        self.assertEqual(len(vr.tempo_trams), 1)
        self.assertEqual(len(vr.seccions), 1)
        self.assertEqual(vr.marcador_tipus[12.0], "marcador")

    def test_les_quatre_llistes_comparteixen_una_fila(self):
        vr = self.w.visor_ref
        parent = vr.llista_ac.parentWidget()
        self.assertIs(vr.llista_ab.parentWidget(), parent)
        self.assertIs(vr.llista_tempo.parentWidget(), parent)
        self.assertIs(vr.llista_marcadors.parentWidget(), parent)

    def test_llista_de_marcadors_edita_i_elimina(self):
        vr = self.w.visor_ref
        vr.marcadors = [10.0, 20.0]
        vr.marcador_tipus = {10.0: "marcador", 20.0: "seccio"}
        vr._pinta_marcadors()
        self.assertEqual(self.w.visor_ref.llista_marcadors.rowCount(), 2)
        self.assertEqual(
            self.w.visor_ref.llista_marcadors.item(0, 1).text(), "marcador")
        self.w.visor_ref.llista_marcadors.item(0, 0).setText("12.000")
        self.assertEqual(vr.marcadors, [12.0, 20.0])
        vr.elimina_marcador(0)
        self.assertEqual(vr.marcadors, [20.0])
        self.assertEqual(vr.llista_marcadors.rowCount(), 1)

    def test_tall_amb_snap_auto_no_usa_els_beats_qm(self):
        """Amb Snap Auto mana BPM/compàs; els beats QM no s'han de passar."""
        vr = self.w.visor_ref
        vr.snap_on = True
        vr.snap_mode = ""
        vr.qm_beats = [1.0, 2.0, 3.0]
        vr.aplica_tempo_trams([(0.0, 10.0, 120.0, 4, 4),
                               (10.0, 60.0, 120.0, 4, 4)])
        vist = {}
        original = tm.mou_frontera_retempo

        def _fake(*args, **kwargs):
            vist["beats"] = kwargs.get("beats_qm")
            return original(*args, **kwargs)

        with patch.object(tm, "mou_frontera_retempo", _fake):
            vr._on_tempo_mogut(0, "fi", 10.5)
        self.assertIsNone(vist["beats"])

    def test_no_elimina_tots_els_clips_de_tempo(self):
        vr = self.w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            (0.0, 30.0, 120.0, 4, 4), (30.0, 60.0, 90.0, 4, 4)]))
        with patch.object(vr, "avis_editor") as avis:
            vr._elimina_seleccio([("tempo", 0), ("tempo", 1)])
        self.assertEqual(len(vr.tempo_trams), 2)
        self.assertGreater(avis.call_count, 0)

    def test_menu_contextual_tempo_te_canvi_unitat(self):
        vr = self.w.visor_ref
        menu = vr._menu_contextual("tempo", 0, 0.0)
        textos = [a.text() for a in menu.actions()]
        self.assertIn("Canvia unitat de pols…", textos)

    def test_frontera_fi_usa_la_referencia_del_clip_anterior(self):
        """En moure el fi del clip 1, la referència és el clip 0, no l'1."""
        vr = self.w.visor_ref
        trams = [(0.0, 10.0, 120.0, 4, 4), (10.0, 22.0, 100.0, 4, 4),
                 (22.0, 30.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        vist = {}
        original = tm.mou_frontera_retempo

        def _fake(*args, **kwargs):
            vist["ref_base"] = kwargs.get("ref_base")
            return original(*args, **kwargs)

        with patch.object(tm, "mou_frontera_retempo", _fake):
            vr._on_tempo_mogut(1, "fi", 20.0)
        self.assertEqual(vist["ref_base"], (120.0, 4, 4))

    def test_frontera_de_tempo_no_arrossega_marcador_ni_estructura(self):
        """Moure una frontera de tempo no toca marcadors ni seccions."""
        vr = self.w.visor_ref
        trams = [(0.0, 16.0, 120.0, 4, 4), (16.0, 32.0, 120.0, 4, 4),
                 (32.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        vr.seccions = [(0.0, 16.0, "A", "A"), (16.0, 32.0, "B", "B"),
                       (32.0, 60.0, "A", "A")]
        vr.marcadors = [16.0]
        vr.timeline.set_data(vr.acords, vr.seccions)
        before_sec = list(vr.seccions)
        vr._on_tempo_mogut(0, "fi", 18.0)
        self.assertAlmostEqual(float(vr.tempo_trams[1][0]), 18.0, places=6)
        # Només mou la frontera compartida: la resta no es desplaça.
        self.assertAlmostEqual(float(vr.tempo_trams[1][1]), 32.0, places=6)
        self.assertAlmostEqual(float(vr.tempo_trams[2][0]), 32.0, places=6)
        self.assertAlmostEqual(float(vr.marcadors[0]), 16.0, places=6)
        self.assertEqual(vr.seccions, before_sec)

    def test_bpm_manual_funciona_amb_el_primer_i_l_ultim_tram(self):
        """C+A al primer; regla B a l'últim (N pot ser fraccionari)."""
        vr = self.w.visor_ref
        trams = [(0.0, 2.0, 120.0, 4, 4), (2.0, 60.0, 120.0, 4, 4)]
        self.assertTrue(vr.aplica_tempo_trams(trams))
        # Primer tram: BPM exacte, fi derivada; el veí recalcula BPM.
        self.assertTrue(vr.edita_tempo_objectiu(0, 100.0, 4, 4))
        self.assertAlmostEqual(vr.tempo_trams[0][1], 2.4, places=6)
        self.assertAlmostEqual(vr.tempo_trams[1][0], 2.4, places=6)
        # L'últim conserva el BPM i el compàs; només canvia N.
        self.assertAlmostEqual(vr.tempo_trams[1][2], 120.0, places=5)
        self.assertEqual(vr.tempo_trams[1][3:], (4, 4))
        self.assertAlmostEqual(vr.tempo_trams[1].n, 57.6 / 2.0, places=6)
        # Últim tram: BPM exacte, N derivat amb final fix.
        vr.aplica_tempo_trams(trams)
        self.assertTrue(vr.edita_tempo_objectiu(1, 100.0, 4, 4))
        self.assertAlmostEqual(vr.tempo_trams[1][0], 2.0, places=9)
        self.assertAlmostEqual(vr.tempo_trams[1][1], 60.0, places=9)
        # 58 s en 4/4: el BPM manat es conserva i l'últim N pot ser
        # fraccionari (58 s a 100 BPM = 24,1667 compassos).
        self.assertAlmostEqual(vr.tempo_trams[1][2], 100.0, places=6)
        self.assertAlmostEqual(vr.tempo_trams[1].n, 58.0 * 100.0 / 240.0,
                               places=6)

    def test_marcador_durant_el_play_usa_el_cursor_del_so(self):
        """El cas real: prémer `M` mentre SONA (el cursor és el playhead)."""
        from PyQt5.QtTest import QTest
        vr = self.w.visor_ref
        idx = self.w.cb_graella.findData("qm_beats")
        self.w.cb_graella.setCurrentIndex(idx)
        # QM sintètic cada 50 ms: `M` sempre troba el beat més pròxim.
        self.w._beats_actuals = {
            "beats": [i * 0.05 for i in range(1, 1200)],
            "downbeats": [],
        }
        with patch.object(audio_out, "crea_motor", lambda *a, **k: _MotorMut()):
            vr.play_stop()
            QTest.qWait(400)
            pos = float(vr.pos)
            self.assertGreater(pos, 0.05)       # el cursor s'ha mogut

            class _Dlg:
                def __init__(self, *a, **k):
                    pass

                def exec_(self):
                    return True

                def resultat(self):
                    return {"tipus": "marcador", "text": ""}

            with patch("app.dialegs.DialegMarcador", _Dlg):
                self.assertTrue(self.w._marcador_cursor())
            vr.play_stop()
        self.assertAlmostEqual(vr.marcadors[0], pos, places=1)

    def test_marcador_lliure_no_duplica(self):
        vr = self.w.visor_ref
        self.assertTrue(vr.afegeix_marcador_lliure(10.0))
        self.assertFalse(vr.afegeix_marcador_lliure(10.0))  # mateix instant
        self.assertFalse(vr.afegeix_marcador_lliure(0.0))   # no es pot a l'inici

    def test_analitzar_nomes_acords_omet_l_estructura(self):
        """F6 / «Només els acords»: no passa el qm-segmenter ni toca l'ABC."""
        from app import main as app_main
        w = self.w
        w.amb_est.setChecked(True)
        w.opcions["analisi"] = {"estructura": True}
        vist = {}

        def _extreu_chords(wav, csv, log, params=None):
            open(csv, "w", encoding="utf-8").write("0.0,1.0,N\n")
            vist["chords"] = True

        def _extreu_segments(*a, **k):
            vist["segments"] = True

        with patch.object(app_main.pipeline, "extract_chords",
                          _extreu_chords), \
                patch.object(app_main.pipeline, "extract_segments",
                             _extreu_segments), \
                patch.object(app_main.pipeline, "wav_info",
                             lambda p: {"durada": 60.0}):
            fil = app_main.Feina(w.wav_edit.text().strip(), self.td, 120.0, 4,
                                 False, opcions={}, amb_bpm=False)
            fil.run()
        self.assertTrue(vist.get("chords"))
        self.assertNotIn("segments", vist)
        self.assertTrue(os.path.exists(os.path.join(self.td, "acords.csv")))
        self.assertFalse(os.path.exists(
            os.path.join(self.td, "estructura_ABC.csv")))

    # -- velocitat de reproducció (0,5–3×, to mantingut) ------------------
    def test_mono_bytes_reutilitza_el_mono_de_la_forma_d_ona(self):
        """El primer play no ha de repetir la conversió estereo→mono."""
        vr = self.w.visor_ref
        vr._mono_cache = None
        esperat = vr.audio["mono"].tobytes()
        raw = vr.audio["raw"]
        try:
            vr.audio["raw"] = b""       # si el tornara a llegir, fallaria
            self.assertEqual(vr._mono_bytes(), esperat)
        finally:
            vr.audio["raw"] = raw
            vr._mono_cache = None

    def test_velocitat_1x_es_el_buffer_de_sempre(self):
        """A 1× no es renderitza res: es fa servir el PCM del visor."""
        vr = self.w.visor_ref
        self.assertEqual(vr._mono_a(1.0), vr._mono_bytes())

    def test_selector_de_velocitat_sincronitzat(self):
        """`_sincronitza_selector_velocitat` no ha de disparar el canvi."""
        vr = self.w.visor_ref
        try:
            vr.velocitat = 1.5
            vr._sincronitza_selector_velocitat()
            self.assertEqual(vr.cmb_vel.currentData(), 1.5)
            self.assertEqual(self.w.cmb_vel_tb.currentData(), 1.0)
        finally:
            vr.velocitat = 1.0
            vr._sincronitza_selector_velocitat()

    def test_velocitat_canviada_sincronitza_la_barra(self):
        vr = self.w.visor_ref
        try:
            vr.velocitatCanviada.emit(2.0)
            self.assertEqual(self.w.cmb_vel_tb.currentData(), 2.0)
        finally:
            vr.velocitatCanviada.emit(1.0)
        self.assertEqual(self.w.cmb_vel_tb.currentData(), 1.0)

    def test_cursor_a_doble_velocitat_avanca_el_doble(self):
        """El rellotge del cursor va en temps de cançó (× velocitat)."""
        import time as _t
        vr = self.w.visor_ref
        try:
            vr.velocitat = 2.0
            vr.loop_on = False
            vr.t0_pos = 0.0
            vr.t0_mono = _t.monotonic() - 1.0
            vr._tiquet()
            self.assertAlmostEqual(vr.pos, 2.0, delta=0.15)
        finally:
            vr.velocitat = 1.0

    def test_bpm_barra_mostra_intern_i_clip_sense_editar(self):
        from app import mapa_tempo
        vr = self.w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            mapa_tempo.TramMapa(0.0, 60.0, 120.0, "normal", "6/8", "",
                                None, "negra_punt")]))
        vr.timeline.selecciona("tempo", 0)
        self.w._sincronitza_temps_del_visor()
        self.assertIn("BPM: 80.000", self.w.bpm_bar.text())
        self.assertIn("negra amb punt", self.w.bpm_bar.text())
        self.assertIn("Compàs: 6/8", self.w.compas_bar.text())
        # La unitat del clip canvia la vista, no l'intern.
        self.assertTrue(vr.canvia_unitat_tram(0, "corxera",
                                              mode="mantenir_tempo"))
        self.w._sincronitza_temps_del_visor()
        self.assertIn("BPM: 240.000", self.w.bpm_bar.text())
        self.assertIn("corxera", self.w.bpm_bar.text())


    def test_canvi_de_compas_conserva_bpm_intern_4_4_a_6_8(self):
        """4/4 120 → 6/8: l'intern continua a 120 i el visible passa a 80."""
        from app import mapa_tempo
        vr = self.w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            mapa_tempo.TramMapa(0.0, 60.0, 120.0, "normal", "4/4", "",
                                None, "negra")]))
        self.assertTrue(vr.edita_compas_objectiu(0, 6, 8))
        tr = vr.tempo_trams[0]
        self.assertEqual(tr.beat_unit, "negra_punt")
        self.assertAlmostEqual(float(tr.bpm), 120.0, places=6)
        self.assertAlmostEqual(float(vr.bpm_mostra()), 80.0, places=6)

    def test_canvi_de_compas_conserva_bpm_intern_6_8_a_4_4(self):
        """6/8 ♩.80 (intern 120) → 4/4: l'intern continua a 120 i el visible passa a 120."""
        from app import mapa_tempo
        vr = self.w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            mapa_tempo.TramMapa(0.0, 60.0, 120.0, "normal", "6/8", "",
                                None, "negra_punt")]))
        self.assertTrue(vr.edita_compas_objectiu(0, 4, 4))
        tr = vr.tempo_trams[0]
        self.assertEqual(tr.beat_unit, "negra")
        self.assertAlmostEqual(float(tr.bpm), 120.0, places=6)
        self.assertAlmostEqual(float(vr.bpm_mostra()), 120.0, places=6)

    def test_canvi_unitat_mantenir_numero(self):
        """Flux «Mantén el número»: 6/8 ♩.60 → negra 60, intern 60."""
        from app import mapa_tempo
        vr = self.w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            mapa_tempo.TramMapa(0.0, 60.0, 90.0, "normal", "6/8", "",
                                None, "negra_punt")]))
        self.assertTrue(vr.canvia_unitat_tram(
            0, "negra", mode="mantenir_numero"))
        tr = vr.tempo_trams[0]
        self.assertEqual(tr.beat_unit, "negra")
        self.assertAlmostEqual(float(tr.bpm), 60.0, places=6)
        self.assertAlmostEqual(float(vr.bpm_mostra()), 60.0, places=6)

    def test_analisi_de_beats_consolida_la_base_d_undo(self):
        """F7/Beats del clip no poden deixar l'undo base amb els beats vells."""
        vr = self.w.visor_ref
        vr.qm_beats = [1.0]
        vr._undo_touch_base()
        self.w._posa_beats_analisi(vr, [2.0, 4.0], [])
        self.assertEqual([float(b) for b in vr.qm_beats], [2.0, 4.0])
        self.assertEqual([float(b) for b in vr._undo_base[2]["qm_beats"]],
                         [2.0, 4.0])
        # Una edició posterior ha de desfer cap a l'estat POST-anàlisi, no
        # restaurar els beats d'abans de F7.
        vr.afegeix_marcador_lliure(12.0)
        vr.undo()
        self.assertEqual([float(b) for b in vr.qm_beats], [2.0, 4.0])

    def test_canvi_de_compas_deriva_la_unitat_de_pols(self):
        """4/4→6/8 en negra passa a negra amb punt (unitat recalculada)."""
        from app import mapa_tempo
        vr = self.w.visor_ref
        self.assertTrue(vr.aplica_tempo_trams([
            mapa_tempo.TramMapa(0.0, 12.0, 120.0, "normal", "4/4", "",
                                4, "negra")]))
        self.assertTrue(vr.edita_tempo_objectiu(0, 120.0, 6, 8))
        self.assertEqual(vr.tempo_trams[0].beat_unit, "negra_punt")
        self.assertEqual(vr.bpm_mostra(), "80.000")
        # Una unitat explícita compatible es conserva en el canvi següent.
        self.assertTrue(vr.canvia_unitat_tram(0, "corxera",
                                              mode="mantenir_tempo"))
        self.assertTrue(vr.edita_tempo_objectiu(0, 120.0, 12, 8))
        self.assertEqual(vr.tempo_trams[0].beat_unit, "corxera")

    def test_edicio_amb_tuples_antiques_no_peta(self):
        """Regressió: el model pot arribar amb tuples de 5 camps del motor."""
        vr = self.w.visor_ref
        vr.tempo_trams = [(0.0, 10.0, 120.0, 4, 4),
                          (10.0, 30.0, 100.0, 3, 4)]
        vr._actualitza_temps()
        self.assertTrue(vr.edita_tempo_objectiu(1, 110.0, 3, 4))
        self.assertAlmostEqual(float(vr.tempo_trams[1][2]), 110.0, places=6)
        # El recàlcul de unitat també ha de vore TramMapa, no tuples.
        vr._reseteja_compas_canviat(vr.tempo_trams, vr.tempo_trams)

    def test_undo_unitat_tram(self):
        vr = self.w.visor_ref
        vr.aplica_tempo_trams([(0.0, 10.0, 120.0, 6, 8)])
        vr._undo_stack.clear()
        self.assertTrue(vr.canvia_unitat_tram(0, "corxera",
                                              mode="mantenir_tempo"))
        self.assertEqual(vr.tempo_trams[0].beat_unit, "corxera")
        vr.undo()
        self.assertEqual(vr.tempo_trams[0].beat_unit, "negra_punt")

    def test_canvi_de_compas_rebutja_unitat_explicita_incompatible(self):
        """Una unitat explícita incompatible no es reseteja en silenci."""
        from app import mapa_tempo
        vr = self.w.visor_ref
        vr.aplica_tempo_trams([mapa_tempo.TramMapa(
            0.0, 10.0, 120.0, "normal", "4/4", "", None, "blanca")])
        with patch.object(vr, "avis_editor") as avis:
            self.assertFalse(vr.edita_tempo_objectiu(0, 120.0, 3, 4))
        self.assertEqual(vr.tempo_trams[0].beat_unit, "blanca")
        self.assertGreater(avis.call_count, 0)

    def test_latencia_del_cursor_compensa_el_retard(self):
        """El cursor pot anar 100 ms per darrere del rellotge d'àudio."""
        import time as _t
        vr = self.w.visor_ref
        try:
            vr.velocitat = 1.0
            vr.loop_on = False
            vr.proc = None
            vr.set_latencia_cursor_ms(100)
            vr.t0_pos = 0.0
            vr.t0_mono = _t.monotonic() - 1.0
            vr._tiquet()
            self.assertAlmostEqual(vr.pos, 0.9, delta=0.05)
            # En un seek, el cursor no ha de retrocedir per davall de l'àncora.
            vr.t0_pos = 10.0
            vr.t0_mono = _t.monotonic()
            vr._tiquet()
            self.assertAlmostEqual(vr.pos, 10.0, delta=0.02)
            self.assertEqual(vr.rellotge.interval(), 16)
        finally:
            vr.set_latencia_cursor_ms(0)
            vr.velocitat = 1.0

    @unittest.skipUnless(app_visor.ffmpeg.disponible(),
                         "cal ffmpeg per canviar la velocitat")
    def test_selector_de_la_barra_mou_el_visor(self):
        """El desplegable del transport (finestra) arriba al visor."""
        vr = self.w.visor_ref
        try:
            self.w.cmb_vel_tb.setCurrentIndex(3)          # 1,25×
            self.assertEqual(vr.velocitat, 1.25)
            self.assertEqual(vr.cmb_vel.currentData(), 1.25)
        finally:
            self.w.cmb_vel_tb.setCurrentIndex(2)          # torna a 1×
        self.assertEqual(vr.velocitat, 1.0)
        vr._neteja_velocitat()

    def test_velocitat_sense_ffmpeg_no_canvia_res(self):
        """Si no hi ha ffmpeg, s'avisa i la velocitat es queda com estava."""
        from app import visor as V
        vr = self.w.visor_ref
        with patch.object(V.ffmpeg, "disponible", lambda: False):
            vr.set_velocitat(2.0, avisar=False)
        self.assertEqual(vr.velocitat, 1.0)
        self.assertEqual(vr.cmb_vel.currentData(), 1.0)

    def test_neteja_velocitat_va_a_la_paperera(self):
        """Els temporals d'`atempo` s'esborren per la paperera (mai `rm`)."""
        from app import plataforma
        from app import visor as V
        vr = self.w.visor_ref
        tmp = os.path.join(self.td, "vel_prova.wav")
        open(tmp, "wb").close()
        cridats = []
        try:
            vr._vel_temporals = [tmp]
            vr._vel_cache = {2.0: b"x"}
            with patch.object(V.plataforma, "a_la_paperera",
                              lambda r: cridats.append(r) or True):
                vr._neteja_velocitat()
            self.assertEqual(cridats, [tmp])
            self.assertEqual(vr._vel_temporals, [])
            self.assertEqual(vr._vel_cache, {})
        finally:
            plataforma.a_la_paperera(tmp)

    def test_les_tres_etapes_al_dialeg(self):
        """BPM · acords · estructura: una casella independent per pestanya."""
        from app import dialegs as D
        d = D.DialegOpcions(None, "acords",
                            {"analisi": {"bpm": False, "acords": True,
                                         "estructura": False},
                             "guiat": {"compassos": 8}})
        self.assertFalse(d._cb_bpm.isChecked())
        self.assertTrue(d._cb_acords.isChecked())
        self.assertFalse(d._cb_estructura.isChecked())
        o = d.opcions()
        self.assertEqual(o["analisi"], {"bpm": False, "acords": True,
                                        "estructura": False})
        self.assertEqual(o["guiat"], {"compassos": 8})   # es conserva
        d._cb_bpm.setChecked(True)
        d._cb_estructura.setChecked(True)
        self.assertEqual(d.opcions()["analisi"],
                         {"bpm": True, "acords": True, "estructura": True})

    def test_analitza_tambe_detecta_el_bpm(self):
        """«Analitza» amb l'etapa BPM activa: detecta i aplica el tempo."""
        from app import main as app_main
        w = self.w
        vist = {}

        def _detecta(*a, **k):
            vist["bpm"] = True
            return 101.0

        def _extreu_chords(wav, csv, log, params=None):
            open(csv, "w", encoding="utf-8").write("0.0,1.0,N\n")

        def _abc(*a, **k):
            open(os.path.join(self.td, "estructura_ABC.csv"), "w",
                 encoding="utf-8").write("0.0,60.0,60.0,A,A,1,1\n")

        with patch.object(app_main.pipeline, "detecta_bpm", _detecta), \
                patch.object(app_main.pipeline, "extract_chords",
                             _extreu_chords), \
                patch.object(app_main.pipeline, "extract_segments",
                             lambda *a, **k: None), \
                patch.object(app_main.pipeline, "fer_abc", _abc), \
                patch.object(app_main.pipeline, "wav_info",
                             lambda p: {"durada": 60.0}):
            fil = app_main.Feina(w.wav_edit.text().strip(), self.td, 120.0, 4,
                                 True, opcions={})
            fil.run()
        self.assertTrue(vist.get("bpm"))
        self.assertEqual(fil.bpm_detectat, 101.0)
        self.assertEqual(fil.bpm, 101.0)     # el BPM detectat mana al pipeline

    def test_etapa_acords_desactivada_no_toca_el_csv(self):
        """Amb l'etapa d'acords OFF, el model d'acords es conserva intacte."""
        from app import main as app_main
        w = self.w
        csv_ac = os.path.join(self.td, "acords.csv")
        with open(csv_ac, "w", encoding="utf-8") as f:
            f.write("0.0,60.0,N\n")
        abans = open(csv_ac, encoding="utf-8").read()
        vist = {}

        with patch.object(app_main.pipeline, "detecta_bpm",
                          lambda *a, **k: 120.0), \
                patch.object(app_main.pipeline, "extract_chords",
                             lambda *a, **k: vist.setdefault("chords", True)), \
                patch.object(app_main.pipeline, "extract_segments",
                             lambda *a, **k: vist.setdefault("segments", True)), \
                patch.object(app_main.pipeline, "fer_abc",
                             lambda *a, **k: None), \
                patch.object(app_main.pipeline, "wav_info",
                             lambda p: {"durada": 60.0}):
            fil = app_main.Feina(w.wav_edit.text().strip(), self.td, 120.0, 4,
                                 True, opcions={}, amb_acords=False)
            fil.run()
        self.assertNotIn("chords", vist)
        self.assertIn("segments", vist)
        self.assertEqual(open(csv_ac, encoding="utf-8").read(), abans)

class TestDestiAccionsFase3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def setUp(self):
        self._p = []
        for m in ("warning", "information", "critical"):
            self._p.append(patch.object(QMessageBox, m,
                                       return_value=QMessageBox.Ok))
        for p in self._p:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in self._p])

    def test_desti_accions_text(self):
        f = _finestra_amb_projecte()
        try:
            f._actualitza_desti_accions()
            txt = f.lb_desti_accions.text()
            self.assertIn("TAP:", txt)
            self.assertIn("Edita a la franja: transport", txt)
            self.assertNotIn("Detecta:", txt)
            f.visor_ref.timeline.select_clip("tempo", 0)
            f._actualitza_desti_accions()
            self.assertIn("Edita a la franja: tram 0",
                          f.lb_desti_accions.text())
        finally:
            _tanca(f)


if __name__ == "__main__":   # pragma: no cover
    unittest.main()
