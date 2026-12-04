# -*- coding: utf-8 -*-
"""Tests de `tempo.classifica_i_segmenta`: funció pura de tempo.

No detecta àudio ni toca la GUI: construeix beats sintètics i comprova la
classificació constant/variable, el mínim de trams, els canvis de compàs i el
soroll.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import unittest

from app import bpm_unit, tempo


def _genera(segments, num=4, den=4, beat_unit="negra", jitter=0.0):
    """Beats i downbeats sintètics; `segments` = [(bpm, compassos), …]."""
    bpb = int(round(
        (float(num) * 4.0 / float(den)) / bpm_unit.factor(beat_unit)))
    beats = []
    downbeats = []
    t = 0.0
    idx = 0
    for bpm, compassos in segments:
        p = 60.0 * bpm_unit.factor(beat_unit) / float(bpm)
        for _ in range(int(compassos)):
            downbeats.append(round(t, 9))
            for _ in range(bpb):
                desv = 0.0
                if jitter:
                    desv = ((idx % 5) - 2) * float(jitter)
                beats.append(round(t + desv, 9))
                t += p
                idx += 1
    downbeats.append(round(t, 9))
    beats.append(round(t, 9))
    return beats, downbeats


def _genera_metre():
    """BPM constant amb compàs 4/4 → 3/4 → 5/4."""
    beats = []
    downbeats = []
    t = 0.0
    for bpb, compassos in ((4, 4), (3, 2), (5, 2)):
        for _ in range(compassos):
            downbeats.append(round(t, 9))
            for _ in range(bpb):
                beats.append(round(t, 9))
                t += 0.5
    downbeats.append(round(t, 9))
    beats.append(round(t, 9))
    return beats, downbeats


def _genera_deriva():
    """Rampa de 100 a 105 BPM durant 32 compassos de 4/4."""
    beats = []
    downbeats = []
    t = 0.0
    n = 32 * 4
    for i in range(n + 1):
        if i and i % 4 == 0:
            downbeats.append(round(t, 9))
        bpm = 100.0 + 5.0 * i / n
        beats.append(round(t, 9))
        t += 60.0 / bpm
    downbeats.append(round(t, 9))
    return beats, downbeats


def _genera_rubato():
    """Tempo altern 90/110 a cada compàs: no ha de generar micro-trams."""
    beats = []
    downbeats = []
    t = 0.0
    for j in range(32):
        downbeats.append(round(t, 9))
        p = 60.0 / (90.0 if j % 2 == 0 else 110.0)
        for _ in range(4):
            beats.append(round(t, 9))
            t += p
    downbeats.append(round(t, 9))
    beats.append(round(t, 9))
    return beats, downbeats


class TestClassificaTempo(unittest.TestCase):
    def test_constant_no_te_topall(self):
        beats, db = _genera([(120, 64)])
        r = tempo.classifica_i_segmenta(
            beats, downbeats=db, max_compassos=4)
        self.assertEqual(r["estat"], "ESTABLE")
        self.assertEqual(r["k_tempo"], 1)
        self.assertEqual(len(r["trams"]), 1)
        self.assertAlmostEqual(r["trams"][0][2], 120.0, places=6)
        self.assertEqual(r["diagnostic"]["n_compassos"], 64)

    def test_canvi_de_tempo_dos_segments(self):
        beats, db = _genera([(120, 16), (100, 16)])
        r = tempo.classifica_i_segmenta(beats, downbeats=db)
        self.assertEqual(r["estat"], "VARIABLE")
        self.assertEqual(r["k_tempo"], 2)
        self.assertEqual(len(r["trams"]), 2)
        self.assertAlmostEqual(r["trams"][0][2], 120.0, places=6)
        self.assertAlmostEqual(r["trams"][1][2], 100.0, places=6)
        self.assertAlmostEqual(r["trams"][0][1], 32.0, places=6)
        self.assertAlmostEqual(r["trams"][1][0], r["trams"][0][1], places=9)
        self.assertAlmostEqual(r["trams"][1][1],
                               r["diagnostic"]["t1"], places=9)

    def test_canvi_de_metre_no_incrementa_k_tempo(self):
        beats, db = _genera_metre()
        r = tempo.classifica_i_segmenta(beats, downbeats=db)
        self.assertEqual(r["estat"], "ESTABLE")
        self.assertEqual(r["k_tempo"], 1)
        self.assertEqual(r["diagnostic"]["n_compassos"], 8)
        self.assertAlmostEqual(r["trams"][0][2], 120.0, places=6)

    def test_outlier_aillat_no_tomba_k1(self):
        beats, db = _genera([(120, 64)])
        beats[100] = round(beats[100] + 0.030, 9)
        r = tempo.classifica_i_segmenta(beats, downbeats=db)
        self.assertEqual(r["estat"], "ESTABLE")
        self.assertGreater(r["diagnostic"]["e_max_s"], 0.025)
        self.assertLessEqual(r["diagnostic"]["e_p95_s"], 0.040)
        self.assertGreaterEqual(r["diagnostic"]["cobertura"], 0.95)

    def test_e_bpm_no_decidix_en_tram_curt(self):
        beats, db = _genera([(120, 2)])
        r = tempo.classifica_i_segmenta(beats, downbeats=db)
        self.assertEqual(r["estat"], "ESTABLE")
        self.assertIsNone(r["diagnostic"]["e_bpm"])

    def test_constant_amb_fase_local_no_es_rubato(self):
        beats, db = _genera([(120, 64)])
        # Un tram de 16 beats queda desplaçat 0,28 s, però el període
        # interior continua sent 120 BPM: és un phase slip del tracker.
        for i in range(120, 136):
            beats[i] = round(beats[i] + 0.28, 9)
        r = tempo.classifica_i_segmenta(beats, downbeats=db)
        self.assertEqual(r["estat"], "ESTABLE")
        self.assertEqual(r["k_tempo"], 1)
        self.assertAlmostEqual(r["trams"][0][2], 120.0, places=3)
        self.assertTrue(r["diagnostic"]["fase_local"])
        self.assertLess(r["diagnostic"]["e_p95_s"], 0.06)
        self.assertGreater(r["diagnostic"]["e_p95_original_s"], 0.06)

    def test_fase_local_rebutja_un_refit_que_no_valida(self):
        beats, db = _genera([(120, 64)], jitter=0.005)
        for i in range(120, 136):
            beats[i] = round(beats[i] + 0.28, 9)
        # El model original pot semblar constant amb fase local, però després
        # de llevar el tram desplaçat el refit supera esta tolerància d'e_bpm.
        r = tempo.classifica_i_segmenta(
            beats, downbeats=db, tolerancia_ms=40.0,
            tolerancia_bpm=0.01)
        self.assertNotEqual(r["estat"], "ESTABLE")

    def test_fase_local_no_accepta_canvi_de_periodicitat(self):
        beats, db = _genera([(120, 64)])
        # El tram no està només desplaçat: el seus intervals són un 20%
        # més llargs. Això pot ser un canvi de tempo, no un phase slip.
        for i in range(120, 136):
            beats[i] = round(beats[i] + 0.28 + 0.1 * (i - 120), 9)
        r = tempo.classifica_i_segmenta(beats, downbeats=db)
        self.assertNotEqual(r["estat"], "ESTABLE")

    def test_deriva_no_es_estable(self):
        beats, db = _genera_deriva()
        r = tempo.classifica_i_segmenta(beats, downbeats=db)
        self.assertNotEqual(r["estat"], "ESTABLE")
        self.assertNotEqual(r["k_tempo"], 1)

    def test_rubato_no_fabrica_micro_trams(self):
        beats, db = _genera_rubato()
        r = tempo.classifica_i_segmenta(beats, downbeats=db)
        self.assertEqual(r["estat"], "RUBATO")
        self.assertEqual(r["trams"], [])
        self.assertEqual(r["k_tempo"], 0)

    def test_soroll_de_jitter_es_constant(self):
        beats, db = _genera([(120, 64)], jitter=0.006)
        r = tempo.classifica_i_segmenta(beats, downbeats=db)
        self.assertEqual(r["estat"], "ESTABLE")
        self.assertEqual(r["k_tempo"], 1)
        self.assertLess(r["diagnostic"]["e_max_s"], 0.025)
        self.assertAlmostEqual(r["trams"][0][2], 120.0, places=1)

    def test_pocs_beats(self):
        r = tempo.classifica_i_segmenta([0.0, 0.5])
        self.assertEqual(r["estat"], "SENSE_DADES")
        self.assertEqual(r["k_tempo"], 0)

    def test_t0_i_t1_retallen_el_rang(self):
        beats, db = _genera([(120, 16)])
        r = tempo.classifica_i_segmenta(
            beats, downbeats=db, t0=2.0, t1=30.0)
        self.assertEqual(r["estat"], "ESTABLE")
        self.assertEqual(r["k_tempo"], 1)
        self.assertAlmostEqual(r["trams"][0][0], 2.0, places=6)
        self.assertAlmostEqual(r["trams"][0][1], 30.0, places=6)

    def test_6_8_amb_negra_punt(self):
        beats, db = _genera(
            [(120, 32)], num=6, den=8, beat_unit="negra_punt")
        r = tempo.classifica_i_segmenta(
            beats, downbeats=db, num=6, den=8, beat_unit="negra_punt")
        self.assertEqual(r["estat"], "ESTABLE")
        self.assertEqual(r["k_tempo"], 1)
        self.assertAlmostEqual(r["trams"][0][2], 120.0, places=6)
        self.assertEqual(r["diagnostic"]["n_compassos"], 32)

    def test_sense_downbeats_assumeix_compas_constant(self):
        beats, _db = _genera([(120, 64)])
        r = tempo.classifica_i_segmenta(beats)
        self.assertEqual(r["estat"], "ESTABLE")
        self.assertEqual(r["k_tempo"], 1)
        self.assertEqual(r["diagnostic"]["n_compassos"], 64)

    def test_sense_downbeats_troba_el_canvi(self):
        beats, _db = _genera([(120, 8), (100, 8)])
        r = tempo.classifica_i_segmenta(beats)
        self.assertEqual(r["estat"], "VARIABLE")
        self.assertEqual(r["k_tempo"], 2)
        self.assertAlmostEqual(r["trams"][0][2], 120.0, places=6)
        self.assertAlmostEqual(r["trams"][1][2], 100.0, places=6)


if __name__ == "__main__":
    unittest.main()
