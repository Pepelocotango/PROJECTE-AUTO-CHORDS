"""Edició de la graella de beats: ripple, alta, baixa i undo."""
import os
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _temporals  # noqa: E402,F401
_ = _temporals

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import patch  # noqa: E402

from PyQt5.QtWidgets import QApplication  # noqa: E402

from app import visor as visor_mod  # noqa: E402
from app import visor_beats  # noqa: E402


def _wav(ruta, dur=20.0):
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00" * int(44100 * dur))


class TestBeatsEdit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="beats_")
        wav = os.path.join(self.td, "tema.wav")
        _wav(wav)
        self.v = visor_mod.Visor(wav, None, None, 120.0, 4, True)
        self.v.set_snap_beats([1.0, 2.0, 3.0, 4.0, 5.0],
                              [1.0, 5.0], manual=True)
        self.v._undo_touch_base()

    def tearDown(self):
        try:
            self.v.close()
            self.v.deleteLater()
        except RuntimeError:
            pass

    def test_ripple_conserva_intervals_de_la_cua(self):
        self.assertTrue(self.v.mou_beat(2, 3.5, ripple=True))
        self.assertEqual([round(x, 3) for x in self.v.qm_beats],
                         [1.0, 2.0, 3.5, 4.5, 5.5])
        self.assertEqual([round(x, 3) for x in self.v.qm_downbeats],
                         [1.0, 5.5])

    def test_ripple_no_travessa_el_beat_anterior(self):
        self.assertFalse(self.v.mou_beat(2, 1.5, ripple=True))
        self.assertEqual([round(x, 3) for x in self.v.qm_beats],
                         [1.0, 2.0, 3.0, 4.0, 5.0])

    def test_moviment_individual_nomes_mou_el_beat(self):
        self.assertTrue(self.v.mou_beat(2, 3.25, ripple=False))
        self.assertEqual([round(x, 3) for x in self.v.qm_beats],
                         [1.0, 2.0, 3.25, 4.0, 5.0])

    def test_afegir_i_eliminar(self):
        self.assertTrue(self.v.afegeix_beat(2.5))
        self.assertEqual([round(x, 3) for x in self.v.qm_beats],
                         [1.0, 2.0, 2.5, 3.0, 4.0, 5.0])
        self.assertTrue(self.v.elimina_beat(2))
        self.assertEqual([round(x, 3) for x in self.v.qm_beats],
                         [1.0, 2.0, 3.0, 4.0, 5.0])

    def test_canvi_compas_des_del_beat_es_una_sola_operacio(self):
        self.v.set_snap(on=False)
        self.v._undo_touch_base()
        abans = len(self.v.tempo_trams)
        with patch.object(visor_beats.QInputDialog, "getText",
                          return_value=("3/4", True)):
            self.assertTrue(self.v._canvia_compas_beat(2.0))
        self.assertGreater(len(self.v.tempo_trams), abans)
        self.v.undo()
        self.assertEqual(len(self.v.tempo_trams), abans)

    def test_temps_1_des_de_inici_analisi(self):
        self.v.marcadors = [1.0, 9.0]
        self.v.marcador_tipus = {1.0: "inici_analisi",
                                 9.0: "final_analisi"}
        self.v.qm_beats = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
        self.assertEqual(
            [round(x, 3) for x in self.v._downbeats_derivats()],
            [1.0, 5.0])

    def test_temps_1_en_6_8_amb_negra_amb_punt(self):
        self.assertTrue(self.v.aplica_tempo_trams([
            (0.0, 20.0, 120.0, 6, 8)]))
        self.v._beats_unit = "negra_punt"
        self.v.qm_beats = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
        self.assertEqual(
            [round(x, 3) for x in self.v._downbeats_derivats()],
            [1.0, 3.0, 5.0, 7.0])

    def test_temps_1_amb_regions_d_unitats_diferents(self):
        from app import mapa_tempo
        trams = [
            mapa_tempo.TramMapa(
                0.0, 12.0, 120.0, "normal", "6/8", "", 8, "negra_punt"),
            mapa_tempo.TramMapa(
                12.0, 20.0, 120.0, "normal", "4/4", "", 4, "negra"),
        ]
        self.assertTrue(self.v.aplica_tempo_trams(trams))
        # La unitat global és negra, però la regió 6/8 ha de comptar amb
        # negra amb punt (2 polsos per compàs) i la 4/4 amb negra (4).
        self.v._beats_unit = "negra"
        self.v.qm_beats = (
            [round(0.75 * k, 3) for k in range(1, 16)]
            + [round(12.0 + 0.5 * k, 3) for k in range(0, 16)])
        self.assertEqual(
            [round(x, 3) for x in self.v._downbeats_derivats()],
            [0.75, 2.25, 3.75, 5.25, 6.75, 8.25, 9.75, 11.25,
             12.0, 14.0, 16.0, 18.0])

    def test_undo_restaura_la_graella(self):
        self.assertTrue(self.v.mou_beat(2, 3.5, ripple=True))
        self.v.undo()
        self.assertEqual([round(x, 3) for x in self.v.qm_beats],
                         [1.0, 2.0, 3.0, 4.0, 5.0])

    def test_moviment_fora_de_la_wav_es_limita(self):
        self.assertTrue(self.v.mou_beat(4, 30.0, ripple=True))
        self.assertLessEqual(max(self.v.qm_beats), 20.0 + 1e-6)


def tearDownModule():
    import _qt_neteja
    _qt_neteja.processa_esborrats()
