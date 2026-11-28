# -*- coding: utf-8 -*-
"""Tests del pont `pipeline.mapa_tempo_v2` (v2 pura → mapa de l'app)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import unittest

from app import bpm_unit, pipeline, tempo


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


def _genera_meter(segments):
    beats = []
    regions = []
    t = 0.0
    for bpm, compassos, num, den in segments:
        bpb = int(round((float(num) * 4.0 / float(den))
                        / bpm_unit.factor("negra")))
        ini = t
        for _ in range(int(compassos)):
            for _ in range(bpb):
                beats.append(round(t, 9))
                t += 60.0 / float(bpm)
        regions.append((round(ini, 9), round(t, 9), int(num), int(den),
                        "negra", ""))
    beats.append(round(t, 9))
    return beats, t, regions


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

    def test_pickup_amb_compas_1_4(self):
        beats, db = _genera([(120, 64)])
        trams, avisos = pipeline.mapa_tempo_v2(
            beats, 128.0, num=4, den=4, beat_unit="negra",
            downbeats=db, t0=0.5, t1=30.0,
            pickup_meter=(1, 4), permet_ultim_fraccionari=True)
        self.assertEqual(trams[0][0], 0.0)
        self.assertAlmostEqual(trams[0][1], 0.5, places=6)
        self.assertEqual((trams[0][3], trams[0][4]), (1, 4))
        self.assertAlmostEqual(trams[0][2], 120.0, places=6)
        self.assertAlmostEqual(
            sum(t[1] - t[0] for t in trams), 128.0, places=6)
        self.assertTrue(any("pickup" in a for a in avisos))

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

    def test_canvi_de_compas_de_l_usuari_parteix_el_clip(self):
        beats, durada, regs = _genera_meter([
            (120, 8, 4, 4), (120, 8, 6, 8)])
        trams, avisos = pipeline.mapa_tempo_v2(
            beats, durada, num=4, den=4, beat_unit="negra",
            downbeats=[], t0=0.0, t1=durada,
            meter_regions=regs, permet_ultim_fraccionari=True)
        self.assertEqual([(t[3], t[4]) for t in trams],
                         [(4, 4), (6, 8)])
        self.assertAlmostEqual(trams[0][1], 16.0, places=6)
        self.assertAlmostEqual(trams[0][2], 120.0, places=3)
        self.assertAlmostEqual(trams[1][2], 120.0, places=3)
        self.assertEqual(avisos, [])

    def test_canvi_de_compas_6_8_a_4_4(self):
        beats, durada, regs = _genera_meter([
            (120, 8, 6, 8), (120, 8, 4, 4)])
        trams, _avisos = pipeline.mapa_tempo_v2(
            beats, durada, num=6, den=8, beat_unit="negra",
            downbeats=[], t0=0.0, t1=durada,
            meter_regions=regs, permet_ultim_fraccionari=True)
        self.assertEqual([(t[3], t[4]) for t in trams],
                         [(6, 8), (4, 4)])
        self.assertAlmostEqual(trams[0][1], 12.0, places=6)
        self.assertAlmostEqual(trams[1][2], 120.0, places=3)

    def test_tempo_i_compas_canvien_alhora(self):
        beats, durada, regs = _genera_meter([
            (120, 8, 4, 4), (100, 8, 6, 8)])
        trams, _avisos = pipeline.mapa_tempo_v2(
            beats, durada, num=4, den=4, beat_unit="negra",
            downbeats=[], t0=0.0, t1=durada,
            meter_regions=regs, permet_ultim_fraccionari=True)
        self.assertEqual([(t[3], t[4]) for t in trams],
                         [(4, 4), (6, 8)])
        self.assertAlmostEqual(trams[0][2], 120.0, places=3)
        self.assertAlmostEqual(trams[1][2], 100.0, places=3)
        self.assertAlmostEqual(trams[0][1], 16.0, places=6)

    def test_compas_usuari_mana_sobre_els_downbeats_detectats(self):
        beats, durada, regs = _genera_meter([
            (120, 8, 4, 4), (120, 8, 6, 8)])
        falsos = [i * 0.5 for i in range(64)]
        trams, _avisos = pipeline.mapa_tempo_v2(
            beats, durada, num=4, den=4, beat_unit="negra",
            downbeats=falsos, t0=0.0, t1=durada,
            meter_regions=regs, permet_ultim_fraccionari=True)
        self.assertEqual([(t[3], t[4]) for t in trams],
                         [(4, 4), (6, 8)])
        self.assertAlmostEqual(trams[0][1], 16.0, places=6)

    def test_lead_in_de_l_usuari_es_preserva(self):
        t0 = 0.278639
        beats = []
        t = t0
        for _ in range(8):
            for _ in range(4):
                beats.append(round(t, 9))
                t += 0.5
        beats.append(round(t, 9))
        trams, avisos = pipeline.mapa_tempo_v2(
            beats, t, num=4, den=4, beat_unit="negra",
            downbeats=[], t0=t0, t1=t,
            meter_regions=[(t0, t, 4, 4, "negra", "")],
            lead_in=(0.0, t0, 107.666192, 1, 8),
            permet_ultim_fraccionari=True)
        self.assertEqual((trams[0][3], trams[0][4]), (1, 8))
        self.assertAlmostEqual(trams[0][1], t0, places=6)
        self.assertAlmostEqual(trams[0][2], 107.666192, places=3)
        self.assertEqual(trams[1][3:], (4, 4))
        self.assertAlmostEqual(trams[1][0], t0, places=6)
        self.assertTrue(any("lead-in" in a for a in avisos))
        self.assertFalse(any("pickup" in a for a in avisos))

    def test_unitat_incompatible_amb_el_compas_d_usuari(self):
        beats, durada, regs = _genera_meter([
            (120, 8, 4, 4), (120, 8, 6, 8)])
        trams, avisos = pipeline.mapa_tempo_v2(
            beats, durada, num=4, den=4, beat_unit="negra_punt",
            downbeats=[], t0=0.0, t1=durada,
            meter_regions=regs, permet_ultim_fraccionari=True)
        self.assertEqual(trams, [])
        self.assertTrue(any("no dividix" in a for a in avisos))

    def test_regions_compas_fusiona_iguals_i_ompli_forats(self):
        regs = [(0.0, 4.0, 4, 4, "negra", ""),
                (4.0, 8.0, 4, 4, "negra", ""),
                (8.0, 12.0, 6, 8, "negra", ""),
                (12.0, 16.0, 6, 8, "negra", "")]
        out = tempo.normalitza_regions_compas(regs, 20.0)
        self.assertEqual([(r[0], r[1], r[2], r[3]) for r in out],
                         [(0.0, 8.0, 4, 4), (8.0, 20.0, 6, 8)])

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
