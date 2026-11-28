# -*- coding: utf-8 -*-
"""Tests del pont `pipeline.mapa_tempo_v2` (v2 pura → mapa de l'app)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import unittest

from app import bpm_unit, pipeline


def _genera(segments, num=4, den=4, beat_unit="negra"):
    bpb = int(round(
        (float(num) * 4.0 / float(den)) / bpm_unit.factor(beat_unit)))
    beats = []
    db = []
    t = 0.0
    for bpm, compassos in segments:
        p = 60.0 * bpm_unit.factor(beat_unit) / float(bpm)
        for _ in range(int(compassos)):
            db.append(round(t, 9))
            for _ in range(bpb):
                beats.append(round(t, 9))
                t += p
    db.append(round(t, 9))
    beats.append(round(t, 9))
    return beats, db


class TestMapaTempoV2(unittest.TestCase):
    def test_cobreix_amb_pickup_i_cua(self):
        beats, db = _genera([(120, 64)])
        trams, avisos = pipeline.mapa_tempo_v2(
            beats, 128.0, num=4, den=4, beat_unit="negra",
            downbeats=db, t0=2.0, t1=30.0,
            permet_ultim_fraccionari=True)
        self.assertEqual(trams[0][0], 0.0)
        self.assertAlmostEqual(trams[0][1], 2.0, places=6)
        self.assertAlmostEqual(trams[-1][0], 30.0, places=6)
        self.assertAlmostEqual(trams[-1][1], 128.0, places=6)
        self.assertAlmostEqual(
            sum(t[1] - t[0] for t in trams), 128.0, places=6)
        self.assertAlmostEqual(trams[1][2], 120.0, places=3)
        self.assertTrue(any("pickup" in a for a in avisos))
        self.assertTrue(any("cua" in a for a in avisos))

    def test_dos_temps_i_frontera(self):
        beats, db = _genera([(120, 16), (100, 16)])
        trams, avisos = pipeline.mapa_tempo_v2(
            beats, 70.4, num=4, den=4, beat_unit="negra",
            downbeats=db, t0=0.0, t1=70.4,
            permet_ultim_fraccionari=True)
        self.assertEqual(len(trams), 2)
        self.assertAlmostEqual(trams[0][2], 120.0, places=3)
        self.assertAlmostEqual(trams[1][2], 100.0, places=3)
        self.assertAlmostEqual(trams[0][1], 32.0, places=6)
        self.assertEqual(avisos, [])

    def test_rubato_no_crea_mapa(self):
        beats = []
        db = []
        t = 0.0
        for j in range(32):
            db.append(round(t, 9))
            p = 60.0 / (90.0 if j % 2 == 0 else 110.0)
            for _ in range(4):
                beats.append(round(t, 9))
                t += p
        db.append(round(t, 9))
        beats.append(round(t, 9))
        trams, avisos = pipeline.mapa_tempo_v2(
            beats, t, num=4, den=4, beat_unit="negra",
            downbeats=db, t0=0.0, t1=t,
            permet_ultim_fraccionari=True)
        self.assertEqual(trams, [])
        self.assertTrue(avisos)
        self.assertIn("no hi ha cap segmentació", avisos[0])


if __name__ == "__main__":
    unittest.main()
