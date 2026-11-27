"""Motor de tempo per trams (app/tempo.py): candidats, beats i mapa.

Cobreix el que fa possible l'acció «Detecta el tempo per trams»:
  - alternatives amb fiabilitat (com Logic) i avís de rang estret,
  - beat tracking per DP sobre clics sintètics,
  - mapa de BPM cada N compassos que **compleix el contracte** de la graella
    (`tempo_map.valida_i_normalitza_compassos`) i que segueix canvis de tempo,
  - pistes de tempo dels metadades (chunk ACID / nom del fitxer).
"""
import os
import struct
import sys
import tempfile
import unittest
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _temporals  # noqa: E402
_ = _temporals     # higiene: esborra els temporals en plegar

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from app import (
    mapa_tempo, pipeline, tempo, tempo_map, tempo_recalc,
)  # noqa: E402

SR = 22050


def valida_n_enter(trams, durada):
    """Ajusta N/BPM (contracte §13.4) i valida estrictament el resultat."""
    trams, _ns, _avisos = tempo_map.ajusta_compassos_sencers(trams)
    return tempo_map.valida_i_normalitza_compassos(trams, durada)


def wav_clics(td, bpm, dur=20.0, silenci_ini=2.0, nom="clics.wav",
              canvi=None):
    """WAV de clics periòdics; `canvi=(t, bpm2)` canvia el tempo a mitges."""
    n = int(SR * dur)
    a = np.zeros(n, dtype=np.int16)
    llarg = int(SR * 0.02)
    base = np.exp(-8.0 * np.arange(llarg) / llarg).astype(np.float32)

    def _clic(t):
        i = int(t * SR)
        if i + llarg >= n:
            return
        to = np.sin(2 * np.pi * 1000 * np.arange(llarg) / SR) * base * 12000
        a[i:i + llarg] = np.clip(a[i:i + llarg] + to.astype(np.int16),
                                 -32768, 32767)

    t = silenci_ini
    while t < dur - 0.05:
        _clic(t)
        ara = bpm if (canvi is None or t < canvi[0]) else canvi[1]
        t += 60.0 / ara
    ruta = os.path.join(td, nom)
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(a.tobytes())
    return ruta


class CandidatsTests(unittest.TestCase):
    """Alternatives amb fiabilitat + detecció de tempo fora del rang."""

    def test_candidats_normalitzats(self):
        with tempfile.TemporaryDirectory() as td:
            ruta = wav_clics(td, 100.0, 24.0)
            cands = tempo.candidats_bpm(
                tempo._envolupant_onsets(ruta)[0], 60, 180, None, n=4)
            self.assertTrue(cands)
            self.assertLess(abs(cands[0][0] - 100.0), 2.0, cands)
            self.assertAlmostEqual(cands[0][1], 1.0, places=6)
            for _bpm, conf in cands:
                self.assertLessEqual(conf, 1.0 + 1e-9)
            # cap candidat pot ser el mateix tempo que un altre (< 2 %)
            for i, (b1, _c) in enumerate(cands):
                for b2, _c2 in cands[i + 1:]:
                    self.assertGreater(abs(b1 - b2) / b2, 0.02)

    def test_alternatives_avisen_del_rang_estret(self):
        """Un tema de 120 mesurat amb un rang 50–100 ha d'avisar del 120."""
        with tempfile.TemporaryDirectory() as td:
            ruta = wav_clics(td, 120.0, 20.0)
            res = tempo.detecta_bpm_candidats(
                ruta, None, bpm_min=50, bpm_max=100, preferit=None)
            # dins del rang guanya la meitat (60)…
            self.assertLess(abs(res["bpm"] - 60.0), 2.0, res)
            # …i el 120 apareix com a alternativa fora del rang
            alts = [b for b, _c in res["alternatives"]]
            self.assertTrue(any(abs(b - 120.0) < 2.0 for b in alts), alts)

    def test_silenci_retorna_diccionari_buit(self):
        with tempfile.TemporaryDirectory() as td:
            ruta = os.path.join(td, "silenci.wav")
            with wave.open(ruta, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SR)
                w.writeframes(b"\x00\x00" * SR)
            res = tempo.detecta_bpm_candidats(ruta, None)
            self.assertIsNone(res["bpm"])
            self.assertEqual(res["candidats"], [])


class SegueixBeatsTests(unittest.TestCase):
    """Beat tracking per DP: nombre, separació i offset."""

    def test_beats_en_clics(self):
        with tempfile.TemporaryDirectory() as td:
            ruta = wav_clics(td, 120.0, 20.0, silenci_ini=2.0)
            beats, base = tempo.segueix_beats(ruta, None)
            self.assertLess(abs(base - 120.0), 2.0, base)
            self.assertGreaterEqual(len(beats), 30)
            self.assertLessEqual(len(beats), 40)
            self.assertLess(abs(beats[0] - 2.0), 0.1, beats[:3])
            d = np.diff(beats)
            self.assertLess(d.min(), 0.55)
            self.assertGreater(d.max(), 0.45)
            self.assertAlmostEqual(float(np.median(d)), 0.5, delta=0.02)

    def test_silenci_no_dona_beats(self):
        with tempfile.TemporaryDirectory() as td:
            ruta = os.path.join(td, "silenci.wav")
            with wave.open(ruta, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SR)
                w.writeframes(b"\x00\x00" * SR)
            beats, base = tempo.segueix_beats(ruta, None)
            self.assertEqual(beats, [])
            self.assertIsNone(base)


class BeatsATramsTests(unittest.TestCase):
    """El mapa ha de complir el contracte de compassos enters SIEMPRE."""

    def _beats(self, bpm, dur, ini=0.0):
        return [round(ini + i * 60.0 / bpm, 6)
                for i in range(int((dur - ini) * bpm / 60.0) + 1)]

    def test_mapa_de_tempo_constant(self):
        beats = self._beats(120.0, 32.0, ini=1.0)
        trams, off = tempo.beats_a_trams(beats, 32.0)
        self.assertAlmostEqual(off, 1.0, places=6)
        self.assertTrue(trams)
        for t in trams:
            self.assertLess(abs(t[2] - 120.0), 2.0, t)
        # el contracte de la graella s'ha de complir (N enter a tots els clips)
        val = valida_n_enter(trams, 32.0)
        self.assertEqual(len(val), len(trams))

    def test_2_2_amb_un_compas_per_bloc_no_duplica_el_bpm(self):
        beats = self._beats(120.0, 16.0)
        trams, _off = tempo.beats_a_trams(
            beats, 16.0, num=2, den=2, cada_compassos=1,
            beat_unit="negra")
        self.assertTrue(trams)
        for t in trams:
            self.assertLess(abs(t[2] - 120.0), 1.0, t)
        valida_n_enter(trams, 16.0)

    def test_2_2_blanca_dos_beats_per_compas(self):
        beats = self._beats(60.0, 16.0)    # una blanca cada 1,0 s
        trams, _off = tempo.beats_a_trams(
            beats, 16.0, num=2, den=2, cada_compassos=1,
            beat_unit="blanca")
        self.assertTrue(trams)
        for t in trams:
            self.assertLess(abs(t[2] - 120.0), 1.0, t)
        valida_n_enter(trams, 16.0)

    def test_6_8_negra_punt_dos_beats_per_compas(self):
        beats = self._beats(80.0, 12.0)    # una negra amb punt cada 0,75 s
        trams, _off = tempo.beats_a_trams(
            beats, 12.0, num=6, den=8, cada_compassos=1,
            beat_unit="negra_punt")
        self.assertTrue(trams)
        for t in trams:
            self.assertLess(abs(t[2] - 120.0), 1.0, t)
        valida_n_enter(trams, 12.0)

    def test_3_8_corxera_tres_beats_per_compas(self):
        beats = self._beats(240.0, 12.0)   # una corxera cada 0,25 s
        trams, _off = tempo.beats_a_trams(
            beats, 12.0, num=3, den=8, cada_compassos=1,
            beat_unit="corxera")
        self.assertTrue(trams)
        for t in trams:
            self.assertLess(abs(t[2] - 120.0), 1.0, t)
        valida_n_enter(trams, 12.0)

    def test_3_8_negra_punt_un_beat_per_compas(self):
        beats = self._beats(80.0, 12.0)    # una negra amb punt cada 0,75 s
        trams, _off = tempo.beats_a_trams(
            beats, 12.0, num=3, den=8, cada_compassos=1,
            beat_unit="negra_punt")
        self.assertTrue(trams)
        for t in trams:
            self.assertLess(abs(t[2] - 120.0), 1.0, t)
        valida_n_enter(trams, 12.0)

    def test_fallback_de_pocs_beats_usa_el_bpm_dels_beats(self):
        trams, _off = tempo.beats_a_trams([0.0, 0.5, 1.0, 1.5], 10.0)
        self.assertTrue(trams)
        self.assertAlmostEqual(trams[0][2], 120.0, places=6)

    def test_mapa_segueix_un_canvi_de_tempo(self):
        """100 BPM mitja cançó i 130 la resta → dos trams distints."""
        beats = self._beats(100.0, 20.0, ini=0.0)
        ultim = beats[-1]
        beats += [round(ultim + i * 60.0 / 130.0, 6)
                  for i in range(1, int(20.0 * 130.0 / 60.0) + 1)]
        trams, off = tempo.beats_a_trams(beats, 40.0, cada_compassos=4,
                                        tolerancia=0.02)
        self.assertGreaterEqual(len(trams), 2)
        self.assertLess(abs(trams[0][2] - 100.0), 3.0, trams)
        self.assertLess(abs(trams[1][2] - 130.0), 4.0, trams)
        valida_n_enter(trams, 40.0)

    def test_massa_pocs_beats(self):
        trams, off = tempo.beats_a_trams([0.0, 0.5, 1.0], 10.0)
        self.assertEqual(trams, [])
        self.assertEqual(off, 0.0)

    def test_fusio_de_veins(self):
        """Amb jitter, sense tolerància ixen molts trams; amb 10 % se'n funden."""
        # clics amb ±10 ms de jitter (com un directe): cada bloc mesura un BPM
        # lleugerament diferent i, sense tolerància, no es fusionen
        beats = [round(1.0 + i * 0.5 + (0.01 if i % 2 else -0.01), 6)
                 for i in range(70)]
        molts, _o = tempo.beats_a_trams(beats, 36.0, tolerancia=0.0)
        pocs, _o = tempo.beats_a_trams(beats, 36.0, tolerancia=0.10)
        self.assertGreater(len(molts), 1, molts)
        self.assertLess(len(pocs), len(molts))
        self.assertEqual(len(pocs), 1, pocs)


class MapaAutomaticTests(unittest.TestCase):
    """De la WAV al mapa validat (motor complet)."""

    def test_mapa_sintetic(self):
        with tempfile.TemporaryDirectory() as td:
            ruta = wav_clics(td, 110.0, 30.0, silenci_ini=1.0)
            trams, off, base = tempo.mapa_tempo_automatic(
                ruta, None, durada=30.0, cada_compassos=4)
            self.assertTrue(trams)
            self.assertLess(abs(base - 110.0), 3.0, base)
            self.assertLess(abs(off - 1.0), 0.2, off)
            self.assertLess(abs(trams[0][2] - 110.0), 3.0, trams)
            valida_n_enter(trams, 30.0)

    def test_mapa_en_dos_tempos(self):
        with tempfile.TemporaryDirectory() as td:
            ruta = wav_clics(td, 100.0, 40.0, silenci_ini=0.5,
                             canvi=(20.0, 132.0))
            trams, off, _base = tempo.mapa_tempo_automatic(
                ruta, None, durada=40.0, cada_compassos=4)
            self.assertGreaterEqual(len(trams), 2)
            self.assertLess(abs(trams[0][2] - 100.0), 4.0, trams)
            self.assertLess(abs(trams[1][2] - 132.0), 6.0, trams)
            # N es compta sobre la duració del clip i no depén de l'offset:
            # validem des de 0 perquè el BPM derivat també deixe la frontera
            # en una línia de beat (amb offset 0,5 s no pot quadrar tot).
            valida_n_enter(trams, 40.0)


class PistesTempoTests(unittest.TestCase):
    """BPM declarat al nom del fitxer o al chunk ACID."""

    def test_nom_del_fitxer(self):
        self.assertEqual(tempo.llegeix_pistes_tempo("/x/01 tema 103bpm.wav"),
                         [(103.0, "nom")])
        self.assertEqual(tempo.llegeix_pistes_tempo("/x/101 BPM pep.wav"),
                         [(101.0, "nom")])
        self.assertEqual(tempo.llegeix_pistes_tempo("/x/96,5bpm.wav"),
                         [(96.5, "nom")])
        self.assertEqual(tempo.llegeix_pistes_tempo("/x/tema.wav"), [])

    def test_chunk_acid(self):
        with tempfile.TemporaryDirectory() as td:
            ruta = os.path.join(td, "acid.wav")
            dades = b"\x00\x00" * SR
            acid = struct.pack("<i", 1) + b"\x00" * 12 + struct.pack("<f", 118.0) \
                + b"\x00" * 4
            with wave.open(ruta, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SR)
                w.writeframes(dades)
            # afig el chunk ACID dins el RIFF (abans de tancar el fitxer)
            with open(ruta, "rb") as f:
                raw = f.read()
            cos = raw[12:] + b"acid" + struct.pack("<I", len(acid)) + acid
            with open(ruta, "wb") as f:
                f.write(b"RIFF" + struct.pack("<I", len(cos)) + b"WAVE" + cos)
            pistes = tempo.llegeix_pistes_tempo(ruta)
            self.assertIn((118.0, "acid"), pistes, pistes)


class RecalculaTramCTests(unittest.TestCase):
    """El veí dret de `recalcula_tram_c` seguix la referència esquerra."""

    def test_vei_dret_s_ancora_a_la_referencia(self):
        # El veí que es recalcula és interior; l'últim clip queda intacte.
        trams = [
            (0.0, 10.0, 100.0, 4, 4),
            (10.0, 20.0, 90.0, 3, 4),
            (20.0, 40.0, 120.0, 5, 4),
            (40.0, 48.0, 120.0, 4, 4),
        ]
        out = mapa_tempo.recalcula_tram_c(
            trams, 1, 48.0, n=4, bpm=90.0, num=3, den=4,
            camp="n", permet_ultim_fraccionari=True,
            ref_base=(100.0, 4, 4))
        dret = out[2]
        self.assertEqual((dret.num, dret.den), (4, 4))
        self.assertAlmostEqual(float(dret.bpm), 9 * 4 * 60.0 / 22.0,
                               places=6)

    def test_ultim_vei_enter_pot_quedar_fraccionari_sense_canviar_bpm(self):
        trams = [
            (0.0, 10.0, 100.0, 4, 4),
            (10.0, 20.0, 90.0, 3, 4),
            (20.0, 40.0, 120.0, 5, 4),
        ]
        out = mapa_tempo.recalcula_tram_c(
            trams, 1, 40.0, n=4, bpm=90.0, num=3, den=4,
            camp="n", permet_ultim_fraccionari=True,
            ref_base=(100.0, 4, 4))
        ultim = out[2]
        self.assertEqual((ultim.num, ultim.den), (5, 4))
        self.assertAlmostEqual(float(ultim.bpm), 120.0, places=6)
        self.assertAlmostEqual(float(ultim.n), 22.0 * 120.0 / (5 * 60.0),
                               places=6)

    def test_vei_interior_adapta_la_unitat_si_li_canvia_el_compas(self):
        trams = [
            mapa_tempo.TramMapa(0.0, 10.0, 100.0, "normal", "4/4"),
            mapa_tempo.TramMapa(10.0, 20.0, 90.0, "normal", "3/4"),
            mapa_tempo.TramMapa(20.0, 40.0, 120.0, "normal", "6/8", "",
                                8.0, "negra_punt"),
            mapa_tempo.TramMapa(40.0, 48.0, 120.0, "normal", "4/4"),
        ]
        out = mapa_tempo.recalcula_tram_c(
            trams, 1, 48.0, n=4, bpm=90.0, num=3, den=4,
            camp="n", permet_ultim_fraccionari=True,
            ref_base=(100.0, 4, 4))
        dret = out[2]
        self.assertEqual((dret.num, dret.den), (4, 4))
        self.assertEqual(dret.beat_unit, "negra")

    def test_ultim_vei_fraccionari_no_canvia_bpm(self):
        trams = [
            (0.0, 10.0, 100.0, 4, 4),
            (10.0, 20.0, 90.0, 3, 4),
            (20.0, 28.488, 120.0, 4, 4),
        ]
        out = mapa_tempo.recalcula_tram_c(
            trams, 1, 28.488, n=4, bpm=90.0, num=3, den=4,
            camp="n", permet_ultim_fraccionari=True,
            ref_base=(100.0, 4, 4))
        ultim = out[2]
        self.assertAlmostEqual(float(ultim.bpm), 120.0, places=6)
        self.assertEqual((ultim.num, ultim.den), (4, 4))
        self.assertAlmostEqual(float(ultim.n), 10.488 / 2.0, places=6)


class RetempoTests(unittest.TestCase):
    """Re-tempo pel ratolí (docs/REGLES_DE_LA_APP.md §13.5–13.6).

    Llei de fons del contracte nou: el **ratolí** fixa Δt i el **BPM es
    conserva**; si un clip queda massa curt es canvia el compàs (denominador)
    abans que tocar el BPM. Ja no s'exigixen compassos enters.
    """

    DU = 32.0

    def _trams(self, bpm_a=120.0, bpm_b=120.0):
        b = tempo_map.durada_compas(bpm_a, 4, 4)
        tall = b * 8                      # 8 compassos de 120 BPM = 16 s
        return [(0.0, tall, bpm_a, 4, 4), (tall, self.DU, bpm_b, 4, 4)]

    def test_retempo_mou_la_frontera_i_conserva_els_dos_bpm(self):
        out = tempo_map.mou_frontera_retempo(self._trams(), 1, 18.0, self.DU)
        self.assertAlmostEqual(out[0][1], 18.0, places=6)
        self.assertAlmostEqual(out[1][0], 18.0, places=6)
        self.assertEqual(out[0][2], 120.0)
        self.assertEqual(out[1][2], 120.0)
        # Cobertura exacta: de 0 a la fi de la WAV, sense forats.
        self.assertAlmostEqual(out[0][0], 0.0, places=9)
        self.assertAlmostEqual(out[1][1], self.DU, places=9)
        self.assertAlmostEqual(out[0][1], out[1][0], places=9)

    def test_la_frontera_cau_sempre_en_linia_de_compas(self):
        # El validador de compassos enters ha d'acceptar qualsevol drag.
        trams = self._trams()
        # Vàlids: N=8 a cada costat amb Δt dins la banda 30–350 BPM.
        for t in (9.123, 15.999, 16.001, 24.4):
            out = tempo_map.mou_frontera_retempo(trams, 1, t, self.DU)
            self.assertEqual(len(out), 2)
            self.assertAlmostEqual(out[0][1], t, places=6)

    def test_no_mou_cap_altre_tram(self):
        trams = [(0.0, 10.0, 120.0, 4, 4), (10.0, 20.0, 120.0, 4, 4),
                 (20.0, self.DU, 80.0, 4, 4)]
        out = tempo_map.mou_frontera_retempo(trams, 1, 12.0, self.DU)
        self.assertEqual(out[2], trams[2])      # el veí del fons, intacte
        self.assertAlmostEqual(out[0][1], 12.0, places=6)

    def test_arrossegar_dins_de_la_banda_es_lliure(self):
        # El ratolí fica Δt; el recalcul deriva el BPM perquè cada clip tinga
        # N enter, dins la banda 30–350. Els extrems no es poden travessar.
        trams = self._trams()
        for t in (16.0, 12.0, 20.0, 5.486, 26.514):
            out = tempo_map.mou_frontera_retempo(trams, 1, t, self.DU)
            self.assertAlmostEqual(out[0][1], t, places=6)
            for clip in out:
                n = tempo_map.compassos_del_clip(clip)
                self.assertAlmostEqual(n, round(n), places=6, msg=clip)
                self.assertGreaterEqual(clip[2], 30.0, clip)
                self.assertLessEqual(clip[2], 350.0, clip)
        with self.assertRaises(ValueError):
            tempo_map.mou_frontera_retempo(trams, 1, 0.0, self.DU)
        with self.assertRaises(ValueError):
            tempo_map.mou_frontera_retempo(trams, 1, self.DU, self.DU)
        with self.assertRaises(ValueError):
            tempo_map.mou_frontera_retempo(trams, 0, 1.0, self.DU)
        with self.assertRaises(ValueError):
            tempo_map.mou_frontera_retempo(trams, 2, 1.0, self.DU)

    def test_ref_base_per_defecte_es_el_vei_esquerre_del_seleccionat(self):
        trams = [(0.0, 10.0, 120.0, 4, 4), (10.0, 30.0, 90.0, 4, 4)]
        automatic = tempo_map.mou_frontera_retempo(trams, 1, 12.0, 30.0)
        explicit = tempo_map.mou_frontera_retempo(
            trams, 1, 12.0, 30.0, ref_base=(120.0, 4, 4))
        self.assertEqual(automatic, explicit)

    def test_candidat_incompatible_amb_la_unitat_prova_els_altres(self):
        from unittest.mock import patch
        out = [(0.0, 10.0, 120.0, 4, 4), (10.0, 20.0, 90.0, 4, 4)]
        refs = [(0, out[0]), (1, out[1])]
        invalid = {"bpm": 100.0, "num": 4, "den": 4, "n": 5}
        valid = {"bpm": 100.0, "num": 6, "den": 8, "n": 4}
        with patch.object(tempo_recalc, "recalculca_tram",
                          return_value=invalid), \
                patch.object(tempo_recalc,
                             "recalculca_tram_amb_candidats",
                             return_value={"millor": valid,
                                           "candidats": [valid]}):
            res = tempo_map._recalcula_costats(
                out, refs, 20.0, unitats={0: "negra", 1: "negra_punt"},
                ref_base=(120.0, 4, 4))
        self.assertEqual(res[1][3:], (6, 8))

    def test_clip_massa_curt_sense_qm_es_rebutja(self):
        # Un clip INTERIOR de 1 ms no cap ni amb el denominador més xic:
        # sense QM que el continga, el gest es rebutja.
        trams = [(0.0, 10.0, 120.0, 4, 4), (10.0, 20.0, 120.0, 4, 4),
                 (20.0, self.DU, 120.0, 4, 4)]
        with self.assertRaises(ValueError):
            tempo_map.mou_frontera_retempo(trams, 4, 20.001, self.DU)

    def test_clip_curt_ajusta_el_compas_abans_que_el_bpm(self):
        # 0,5 s a 120 BPM: 4/4 no conté cap compàs (2 s), però 4/16 sí
        # (0,5 s). Es conserva el BPM i canvia només el denominador.
        trams = [(0.0, 10.0, 120.0, 4, 4), (10.0, self.DU, 120.0, 4, 4)]
        out = tempo_map.mou_frontera_retempo(trams, 1, (self.DU - 0.5),
                                             self.DU)
        self.assertAlmostEqual(out[0][1], self.DU - 0.5, places=6)
        self.assertEqual(out[1], (31.5, 32.0, 120.0, 4, 16))

    def test_el_vei_metric_conserva_el_bpm(self):
        trams = [(0.0, 10.0, 100.0, 4, 4), (10.0, 30.0, 120.0, 4, 4)]
        out = tempo_map.mou_frontera_retempo(trams, 1, 12.0, 30.0)
        self.assertEqual(out[0][3:], (4, 4))
        self.assertEqual(out[0][2], 100.0)
        self.assertEqual(out[1][2], 120.0)            # BPM conservat
        self.assertAlmostEqual(out[1][1], 30.0, places=6)

    def test_el_vei_metric_pot_ser_curt(self):
        trams = [(0.0, 10.0, 100.0, 4, 4), (10.0, 30.0, 120.0, 4, 4)]
        out = tempo_map.mou_frontera_retempo(trams, 1, 29.5, 30.0)
        self.assertAlmostEqual(out[1][0], 29.5, places=6)
        self.assertEqual(out[1][2], 120.0)

    def test_dos_trams_metrics_no_tenen_excepcio(self):
        # El drag no té cap excepció especial, però N ha de ser enter: a 1,0 s
        # el clip cap en 1 compàs (BPM derivat).
        trams = [(0.0, 10.0, 100.0, 4, 4), (10.0, 30.0, 100.0, 4, 4)]
        out = tempo_map.mou_frontera_retempo(trams, 1, 1.0, 30.0)
        self.assertAlmostEqual(out[0][1], 1.0, places=6)
        self.assertEqual(out[0][3:], (4, 8))
        for clip in out:
            n = tempo_map.compassos_del_clip(clip)
            self.assertAlmostEqual(n, round(n), places=6, msg=clip)

    def test_mou_tram_sencer_conserva_el_seleccionat_i_recalcula_veins(self):
        # 0–10 (5 compassos 4/4 a 120), 10–22 (5 a 100), 22–30 (4 a 120).
        trams = [(0.0, 10.0, 120.0, 4, 4), (10.0, 22.0, 100.0, 4, 4),
                 (22.0, 30.0, 120.0, 4, 4)]
        out = tempo_map.mou_tram_sencer(trams, 1, 12.0, 30.0)
        self.assertAlmostEqual(out[1][0], 12.0, places=6)
        self.assertAlmostEqual(out[1][1], 24.0, places=6)
        self.assertAlmostEqual(out[1][2], 100.0, places=6)  # BPM intacte
        self.assertEqual(out[1][3:], (4, 4))                # compàs intacte
        self.assertAlmostEqual(out[0][1], 12.0, places=6)   # veí esquerre
        self.assertAlmostEqual(out[2][0], 24.0, places=6)   # veí dret
        for clip in out:
            n = tempo_map.compassos_del_clip(clip)
            self.assertAlmostEqual(n, round(n), places=6, msg=clip)

    def test_mou_tram_sencer_rebutja_si_un_vei_interior_no_es_pot_recalcular(self):
        """El bloc no s'aplica si un veí que no és l'últim no pot quedar vàlid."""
        from unittest.mock import patch
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 22.0, 100.0, 4, 4),
                 (22.0, 34.0, 100.0, 4, 4),
                 (34.0, 40.0, 120.0, 4, 4)]
        original = tempo_recalc.recalculca_tram
        crides = []

        def _fake(*args, **kwargs):
            crides.append(args)
            if len(crides) == 1:
                return original(*args, **kwargs)
            return None

        with patch.object(tempo_recalc, "recalculca_tram", _fake):
            with self.assertRaises(ValueError):
                tempo_map.mou_tram_sencer(trams, 1, 12.0, 40.0)
        self.assertEqual(len(crides), 2)

    def test_mou_tram_sencer_accepta_ultim_vei_fraccionari(self):
        """L'últim veí pot quedar amb N fraccionari encara que no hi haja enter."""
        from unittest.mock import patch
        trams = [(0.0, 10.0, 120.0, 4, 4),
                 (10.0, 22.0, 100.0, 4, 4),
                 (22.0, 30.0, 120.0, 4, 4)]
        original = tempo_recalc.recalculca_tram
        crides = []

        def _fake(*args, **kwargs):
            crides.append(args)
            if len(crides) == 1:
                return original(*args, **kwargs)
            return None

        with patch.object(tempo_recalc, "recalculca_tram", _fake):
            out = tempo_map.mou_tram_sencer(trams, 1, 11.0, 30.0)
        self.assertEqual(len(crides), 2)
        self.assertAlmostEqual(out[1][0], 11.0, places=6)
        self.assertAlmostEqual(out[2][0], 23.0, places=6)
        self.assertAlmostEqual(out[2][2], 120.0, places=6)
        n = tempo_map.compassos_del_clip(out[2])
        self.assertAlmostEqual(n, 3.5, places=6)

    def test_mou_tram_sencer_rebutja_extrems_i_dos_clips(self):
        dos = [(0.0, 10.0, 120.0, 4, 4), (10.0, 30.0, 120.0, 4, 4)]
        for idx in (0, 1):
            with self.assertRaises(ValueError):
                tempo_map.mou_tram_sencer(dos, idx, 5.0, 30.0)
        tres = [(0.0, 10.0, 120.0, 4, 4), (10.0, 20.0, 120.0, 4, 4),
                (20.0, 30.0, 120.0, 4, 4)]
        with self.assertRaises(ValueError):
            tempo_map.mou_tram_sencer(tres, 0, 5.0, 30.0)
        with self.assertRaises(ValueError):
            tempo_map.mou_tram_sencer(tres, 2, 15.0, 30.0)

    def test_mou_tram_sencer_s_atura_abans_de_deixar_un_vei_curt(self):
        tres = [(0.0, 10.0, 120.0, 4, 4), (10.0, 20.0, 120.0, 4, 4),
                (20.0, 30.0, 120.0, 4, 4)]
        out = tempo_map.mou_tram_sencer(tres, 1, -100.0, 30.0)
        self.assertAlmostEqual(out[1][0], 2.0, places=6)  # 1 compàs a 120
        self.assertAlmostEqual(out[0][1], 2.0, places=6)
        out = tempo_map.mou_tram_sencer(tres, 1, 100.0, 30.0)
        self.assertAlmostEqual(out[1][0], 18.0, places=6)
        self.assertAlmostEqual(out[2][0], 28.0, places=6)

    def test_compassos_mes_menys_i_doblar(self):
        un = [(0.0, 8.0, 120.0, 4, 4)]
        out = tempo_map.canvia_compassos_tram(un, 0, 1, 8.0)
        self.assertAlmostEqual(out[0][2], 150.0, places=4)  # +1 → 5 compassos en 8 s
        self.assertAlmostEqual(out[0][1], 8.0, places=6)  # durada en segons es manté
        out = tempo_map.canvia_compassos_tram(un, 0, -1, 8.0)
        self.assertAlmostEqual(out[0][2], 90.0, places=4)  # −1 → 3 compassos en 8 s
        self.assertAlmostEqual(out[0][1], 8.0, places=6)  # durada en segons es manté
        out = tempo_map.canvia_compassos_tram(un, 0, 0, 8.0, factor=2)
        self.assertAlmostEqual(out[0][2], 240.0, places=4)  # ×2 → 8 compassos en 8 s
        self.assertAlmostEqual(out[0][1], 8.0, places=6)  # durada en segons es manté
        out = tempo_map.canvia_compassos_tram(un, 0, 0, 8.0, factor=0.5)
        self.assertAlmostEqual(out[0][2], 60.0, places=4)  # ÷2 → 2 compassos en 8 s
        self.assertAlmostEqual(out[0][1], 8.0, places=6)  # durada en segons es manté

    def test_compassos_no_mouen_res_mes(self):
        # Tram central de 12 s amb 3/4 a 60 BPM = 4 compassos (12 s / 3 s).
        trams = [(0.0, 8.0, 120.0, 4, 4), (8.0, 20.0, 60.0, 3, 4),
                 (20.0, self.DU, 80.0, 4, 4)]
        out = tempo_map.canvia_compassos_tram(trams, 1, 2, self.DU)
        self.assertEqual(out[0], trams[0])          # el veí d'abans, intacte
        self.assertEqual(out[2], trams[2])          # el de darrere, intacte
        self.assertAlmostEqual(out[1][0], 8.0, places=6)   # ini immòbil
        self.assertAlmostEqual(out[1][1], 20.0, places=6)  # fi immòbil
        # 12 s amb 3/4: 4 compassos a 60 BPM → 6 compassos a 90 BPM.
        self.assertAlmostEqual(out[1][2], 90.0, places=4)

    def test_compassos_no_baixen_d_un(self):
        with self.assertRaises(ValueError):
            # 4 compassos − 4 = 0 compassos.
            tempo_map.canvia_compassos_tram([(0.0, 8.0, 120.0, 4, 4)], 0, -4,
                                            8.0)
        with self.assertRaises(ValueError):
            tempo_map.canvia_compassos_tram([(0.0, 8.0, 120.0, 4, 4)], 0, 0,
                                            8.0, factor=0)

    def test_compassos_fora_de_rang(self):
        # 10 compassos a 340 BPM + 1 → 374 BPM: fora de la banda raonable.
        b = tempo_map.durada_compas(340.0, 4, 4)
        with self.assertRaises(ValueError) as cm:
            tempo_map.canvia_compassos_tram([(0.0, b * 10, 340.0, 4, 4)], 0,
                                            1, b * 10)
        self.assertIn("BPM", str(cm.exception))

    def test_canviar_bpm_local_conserva_les_fronteres_i_els_veins(self):
        # El BPM és una propietat del clip: canviar-lo no mou fronteres ni
        # re-tempa els veïns.
        trams = [(0.0, 8.0, 120.0, 4, 4), (8.0, 20.0, 60.0, 3, 4),
                 (20.0, 32.0, 60.0, 3, 4), (32.0, 44.0, 120.0, 4, 4)]
        out = tempo_map.canvia_bpm_local(trams, 1, 90.0, 44.0)
        self.assertEqual(out[0], trams[0])
        self.assertEqual(out[2], trams[2])
        self.assertEqual(out[3], trams[3])
        self.assertEqual(out[1], (8.0, 20.0, 90.0, 3, 4))

    def test_canviar_bpm_local_no_mou_l_ultim_vei(self):
        trams = [(0.0, 8.0, 90.0, 4, 4), (8.0, 11.0, 120.0, 3, 4)]
        out = tempo_map.canvia_bpm_local(trams, 0, 110.0, 11.0)
        self.assertEqual(out[0][:2], (0.0, 8.0))
        self.assertEqual(out[0][3:], (4, 4))
        # El BPM es deriva de N enter (8 s = 4 compassos de 4/4).
        self.assertAlmostEqual(out[0][2], 120.0, places=6)
        self.assertEqual(out[1], (8.0, 11.0, 120.0, 3, 4))

    def test_canviar_bpm_local_rebutja_bpm_fora_de_rang(self):
        trams = [(0.0, 8.0, 120.0, 4, 4), (8.0, 16.0, 120.0, 4, 4)]
        with self.assertRaises(ValueError) as cm:
            tempo_map.canvia_bpm_local(trams, 0, 20.0, 16.0)
        self.assertIn("30", str(cm.exception))

    def test_canviar_bpm_local_canvia_el_compas_conservant_la_durada(self):
        trams = [(0.0, 10.0, 120.0, 4, 4), (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 42.0, 120.0, 4, 4)]
        out = tempo_map.canvia_bpm_local(trams, 0, 100.0, 42.0, num=3, den=4)
        self.assertAlmostEqual(out[0][2], 108.0, places=6)
        self.assertEqual(out[0][:2], (0.0, 10.0))
        self.assertEqual(out[0][3:], (3, 4))
        self.assertEqual(out[1], trams[1])
        self.assertEqual(out[2], trams[2])

    def test_canviar_signatura_no_mou_els_segons_del_tram(self):
        trams = [(0.0, 10.0, 120.0, 4, 4), (10.0, 30.0, 90.0, 3, 4),
                 (30.0, 60.0, 120.0, 4, 4)]
        esperat = {
            1: (10.0, 30.0, 84.0, 7, 4),
            2: (30.0, 60.0, 119.0, 7, 8),
        }
        for idx, valor in esperat.items():
            with self.subTest(idx=idx):
                out = tempo_map.canvia_bpm_local(
                    trams, idx, trams[idx][2], 60.0, num=7, den=8)
                self.assertEqual(out[idx][:2], trams[idx][:2])
                self.assertAlmostEqual(out[idx][2], valor[2], places=6)
                self.assertEqual(out[idx][3:], valor[3:])
                for neighbor in (j for j in range(len(trams)) if j != idx):
                    self.assertEqual(out[neighbor], trams[neighbor])

    def test_canviar_compas_1_4_a_4_4(self):
        # Cas real (Jamiroquai, 23:55): el clip del mig era 1/4 (551
        # compassos) i posar-lo a 4/4 conservava N → 4× més llarg i «no hi
        # cap». Ara conserva la durada: 138 compassos de 4/4.
        trams = [(0.0, 0.5, 120.0, 1, 8),
                 (0.5, 289.781330, 114.194, 1, 4),
                 (289.781330, 297.453333, 117.303262, 1, 4)]
        out = tempo_map.canvia_bpm_local(trams, 1, 114.194, 297.453333,
                                         num=4, den=4)
        self.assertAlmostEqual(out[1][0], 0.5, places=6)
        self.assertAlmostEqual(out[1][1], 289.781330, places=6)
        self.assertAlmostEqual(out[1][2], 114.49062405790238, places=6)
        self.assertEqual(out[1][3:], (4, 4))
        self.assertEqual(out[2], trams[2])

    def test_canviar_bpm_local_ultim_tram(self):
        out = tempo_map.canvia_bpm_local([(0.0, 12.0, 60.0, 3, 4)], 0,
                                         90.0, 12.0)
        self.assertEqual(out, [(0.0, 12.0, 90.0, 3, 4)])

    def test_canviar_bpm_local_primer_parcial_no_mou_la_frontera(self):
        # Un primer clip parcial de 1,99 s no cap en cap N enter dins la banda
        # de BPM: el gest es rebutja sense moure la frontera.
        trams = [(0.0, 1.99, 120.0, 4, 4), (1.99, 60.0, 120.0, 4, 4)]
        with self.assertRaises(ValueError):
            tempo_map.canvia_bpm_local(trams, 0, 100.0, 60.0)

    def test_canviar_bpm_local_premusica_pura_no_es_mou(self):
        # Tot el primer tram és pre-música: tampoc no s'eximeix de N enter i,
        # sense cap combinació vàlida, el canvi de BPM es rebutja.
        trams = [(0.0, 1.99, 120.0, 4, 4), (1.99, 60.0, 120.0, 4, 4)]
        with self.assertRaises(ValueError):
            tempo_map.canvia_bpm_local(trams, 0, 100.0, 60.0)

    def test_canviar_bpm_local_no_deixa_un_clip_interior_sense_temps(self):
        # Un clip interior de 1 ms no cap ni amb 4/8: es rebutja.
        trams = [(0.0, 1.0, 120.0, 4, 4), (1.0, 1.001, 120.0, 4, 4),
                 (1.001, 10.0, 120.0, 4, 4)]
        with self.assertRaises(ValueError):
            tempo_map.canvia_bpm_local(trams, 1, 120.0, 10.0)

    def test_canviar_bpm_local_no_el_bloqueja_una_frontera_fora_de_graella(self):
        # Frontera en línia de beat (2,0 s a 120 BPM): canviar el BPM de
        # l'últim tram no ha de tocar el primer.
        trams = [(0.0, 2.0, 120.0, 4, 4), (2.0, 60.0, 120.0, 4, 4)]
        out = tempo_map.canvia_bpm_local(trams, 1, 100.0, 60.0)
        self.assertAlmostEqual(out[0][0], 0.0, places=9)
        self.assertAlmostEqual(out[1][0], 2.0, places=9)
        self.assertAlmostEqual(out[1][1], 60.0, places=9)
        self.assertAlmostEqual(out[1][2], 99.3103448275862, places=6)


class MarcadorsTempoTests(unittest.TestCase):
    """`+` i «Detecta» per tram: cap gest es bloqueja per compassos fraccionaris.

    Regressió del flux de tempo variable: un marcador ha de nàixer damunt d'una
    línia de compàs (tram esquerre amb N enter) i «Detecta» no pot moure les
    fronteres (els marcadors delimitadors manen).
    """

    def test_parteix_el_tram_amb_compassos_enters(self):
        # El marcador obri dos clips: tots dos han de tindre N enter, així que
        # el BPM es deriva (8 compassos a cada meitat de 15 s).
        out = tempo_map.parteix_tram_marcador(
            [(0.0, 30.0, 120.0, 4, 4)], 15.0, 30.0)
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0], (0.0, 15.0, 128.0, 4, 4))
        self.assertEqual(out[1], (15.0, 30.0, 128.0, 4, 4))
        self.assertAlmostEqual(out[0][1], out[1][0], places=9)
        self.assertAlmostEqual(out[1][1], 30.0, places=9)

    def test_tall_fora_de_compas_pot_canviar_el_compas_de_cada_meitat(self):
        """Regla #11: un tall lliure no exigeix el mateix BPM/compàs."""
        out = tempo_map.parteix_tram_marcador(
            [(0.0, 10.0, 120.0, 4, 4), (10.0, 20.0, 120.0, 4, 4)],
            3.0, 20.0, recalculca=True, permissiu=True,
            permet_ultim_fraccionari=True)
        self.assertEqual(
            [tuple(t[:5]) for t in out],
            [(0.0, 3.0, 120.0, 3, 4),
             (3.0, 10.0, 120.0, 7, 4),
             (10.0, 20.0, 120.0, 4, 4)])

    def test_marcador_massa_a_prop_no_bloqueja(self):
        # `+` a 0,4 s (el cas del play): 1 compàs donaria 600 BPM, fora de
        # rang. El gest s'accepta conservant el BPM vigent i queda pendent
        # d'ajust; abans llançava ValueError i el marcador no es creava.
        out = tempo_map.parteix_tram_marcador(
            [(0.0, 60.0, 120.0, 4, 4)], 0.4, 60.0, bpm_ref=120.0)
        self.assertEqual(len(out), 2)
        self.assertAlmostEqual(out[0][1], 0.4, places=6)
        self.assertAlmostEqual(out[0][2], 150.0, places=6)

    def test_retempo_detectat_no_mou_les_fronteres(self):
        trams = [(0.0, 16.0, 120.0, 4, 4), (16.0, 32.0, 120.0, 4, 4)]
        out = tempo_map.retempo_tram_detectat(trams, 0, 130.0, 32.0)
        # Δt=16 s fixes: N=round(16·130/240)=9 → 135 BPM exactes.
        self.assertAlmostEqual(out[0][2], 135.0, places=6)
        self.assertAlmostEqual(out[0][0], 0.0, places=9)
        self.assertAlmostEqual(out[0][1], 16.0, places=9)
        self.assertAlmostEqual(out[1][0], 16.0, places=9)
        self.assertAlmostEqual(out[1][1], 32.0, places=9)
        self.assertAlmostEqual(out[1][2], 120.0, places=9)
        validat = tempo_map.valida_i_normalitza_compassos(out, 32.0)
        self.assertEqual(len(validat), 2)
        self.assertAlmostEqual(float(validat[0][2]), 135.0, places=6)

    def test_retempo_detectat_valida_index_i_bpm(self):
        trams = [(0.0, 16.0, 120.0, 4, 4), (16.0, 32.0, 120.0, 4, 4)]
        with self.assertRaises(ValueError):
            tempo_map.retempo_tram_detectat(trams, 9, 130.0, 32.0)
        with self.assertRaises(ValueError):
            tempo_map.retempo_tram_detectat(trams, 0, 0.0, 32.0)

    def test_una_frontera_heretada_no_bloqueja_el_re_tempo(self):
        # Tram 0 amb 10,3 s (5,15 compassos a 120): desviació vella. Moure la
        # frontera 2 (trams 1 i 2) no ha de quedar bloquejat pel tram 0.
        trams = [(0.0, 10.5, 120.0, 4, 4), (10.5, 20.0, 120.0, 4, 4),
                 (20.0, 32.0, 120.0, 4, 4)]
        out = tempo_map.mou_frontera_retempo(trams, 2, 21.0, 32.0)
        self.assertEqual(len(out), 3)
        esperat = [(0.0, 10.5, 114.28571428571429, 4, 4),
                   (10.5, 21.0, 114.28571428571429, 4, 4),
                   (21.0, 32.0, 130.9090909090909, 4, 4)]
        for obtingut, volgut in zip(out, esperat):
            self.assertAlmostEqual(obtingut[0], volgut[0], places=6)
            self.assertAlmostEqual(obtingut[1], volgut[1], places=6)
            self.assertAlmostEqual(obtingut[2], volgut[2], places=6)
            self.assertEqual(obtingut[3:], volgut[3:])


class TestEncaixaBeats(unittest.TestCase):
    """«Encaixa a beats»: BPM per minimax, no derivat dels extrems."""

    @staticmethod
    def _beats(bpm=120.0, durada=60.0, jitter=0.0):
        per = 60.0 / float(bpm)
        out = []
        t = 0.0
        k = 0
        while t < durada:
            out.append(round(t, 6))
            t += per + (jitter if k % 2 == 0 else -jitter)
            k += 1
        return out

    def test_bpm_minimax_tempo_constant(self):
        b = self._beats(120.0, 60.0)
        self.assertAlmostEqual(tempo.bpm_minimax(b), 120.0, places=4)

    def test_bpm_minimax_amb_jitter(self):
        b = self._beats(120.0, 60.0, jitter=0.008)
        bpm = tempo.bpm_minimax(b)
        self.assertIsNotNone(bpm)
        self.assertAlmostEqual(bpm, 120.0, delta=0.15)

    def test_refit_conserva_fronteres_i_canvia_bpm(self):
        b = self._beats(120.0, 60.0)
        out = tempo.refit_trams_minimax([(0.0, 60.0, 100.0, 4, 4)], b)
        self.assertEqual(out[0][:2], (0.0, 60.0))
        self.assertAlmostEqual(float(out[0][2]), 120.0, delta=0.05)

    def test_pipeline_encaix(self):
        b = self._beats(120.0, 60.0, jitter=0.008)
        tr, _avisos = pipeline.mapa_tempo_de_beats(
            b, 60.0, 4, 4, cada_compassos=16, tolerancia=0.0001,
            encaix=True, permet_ultim_fraccionari=True)
        self.assertTrue(tr)
        self.assertAlmostEqual(float(tr[-1][2]), 120.0, delta=0.2)

    def test_bpm_minimax_amb_forat_usa_el_tram_contigu(self):
        b = self._beats(120.0, 30.0)
        # Segon tram després d'un forat (no superposat: si no, els índexs
        # barrejarien dos grids i el resultat no seria cap BPM real).
        b = b + [round(b[-1] + 5.0 + x, 6)
                 for x in self._beats(120.0, 20.0)]
        bpm = tempo.bpm_minimax(b)
        self.assertIsNotNone(bpm)
        self.assertAlmostEqual(bpm, 120.0, delta=0.3)


class TestMapaTempoDeBeats(unittest.TestCase):
    """`pipeline.mapa_tempo_de_beats`: N enter i excepció de l'últim clip."""

    @staticmethod
    def _beats_dos_tempos(fi_extra):
        # 16 intervals a 120 BPM i 16 més a 123 BPM (sense fusió a 0,01 %).
        beats = [i * 0.5 for i in range(17)]          # 0.0 .. 8.0
        t = beats[-1]
        for _ in range(16):
            t += 60.0 / 123.0
            beats.append(t)
        return beats, beats[-1] + float(fi_extra)

    def test_n_enter_a_tots_menys_l_ultim_permés(self):
        beats, durada = self._beats_dos_tempos(0.7)
        trams, _avisos = pipeline.mapa_tempo_de_beats(
            beats, durada, 4, 4, 4, 0.0001,
            permet_ultim_fraccionari=True)
        self.assertGreaterEqual(len(trams), 2)
        # Tots els clips menys l'últim han de tindre N enter.
        for tr in trams[:-1]:
            n = tempo_map.compassos_del_clip(tr)
            self.assertAlmostEqual(n, round(n), places=6)
        n_last = tempo_map.compassos_del_clip(trams[-1])
        self.assertGreater(abs(n_last - round(n_last)), 0.1)

    def test_ultim_forçat_a_enter_en_un_clip_interior(self):
        beats, durada = self._beats_dos_tempos(0.7)
        trams, _avisos = pipeline.mapa_tempo_de_beats(
            beats, durada, 4, 4, 4, 0.0001,
            permet_ultim_fraccionari=False)
        self.assertGreaterEqual(len(trams), 2)
        for tr in trams:
            n = tempo_map.compassos_del_clip(tr)
            self.assertAlmostEqual(n, round(n), places=6)

    def test_sense_prou_beats_torna_buit(self):
        trams, _avisos = pipeline.mapa_tempo_de_beats(
            [0.0, 0.5], 20.0, 4, 4, 4, 0.0001)
        self.assertEqual(trams, [])

    @staticmethod
    def _downbeats_variats():
        dbs = [2.0]
        t = 2.0
        for s in (2.0, 2.0, 2.05, 2.0, 2.1, 1.95, 2.0, 2.0, 2.05):
            t += s
            dbs.append(round(t, 6))
        return dbs, t + 0.7

    def test_downbeats_ancoren_fronteres_mode_fix(self):
        dbs, durada = self._downbeats_variats()
        trams, _avisos = pipeline.mapa_tempo_de_beats(
            [], durada, 4, 4, cada_compassos=2, tolerancia=0.0001,
            downbeats=dbs, permet_ultim_fraccionari=True)
        self.assertTrue(trams)
        # El pickup inicial és un tram propi fins al primer downbeat.
        self.assertAlmostEqual(float(trams[0][0]), 0.0, places=6)
        self.assertAlmostEqual(float(trams[0][1]), dbs[0], places=6)
        downset = {round(x, 6) for x in dbs} | {0.0}
        for tr in trams[:-1]:
            self.assertIn(round(float(tr[0]), 6), downset)
            self.assertIn(round(float(tr[1]), 6), downset)
            n = tempo_map.compassos_del_clip(tr)
            self.assertAlmostEqual(n, round(n), places=6)
        self.assertAlmostEqual(float(trams[-1][1]), durada, places=6)

    def test_downbeats_ancoren_fronteres_mode_adaptatiu(self):
        dbs, durada = self._downbeats_variats()
        trams, _avisos = pipeline.mapa_tempo_de_beats(
            [], durada, 4, 4, adaptatiu=True, tolerancia_ms=25.0,
            min_compassos=2, max_compassos=8, downbeats=dbs,
            permet_ultim_fraccionari=True)
        self.assertTrue(trams)
        self.assertAlmostEqual(float(trams[0][0]), 0.0, places=6)
        self.assertAlmostEqual(float(trams[0][1]), dbs[0], places=6)
        downset = {round(x, 6) for x in dbs} | {0.0}
        for tr in trams[:-1]:
            self.assertIn(round(float(tr[0]), 6), downset)
            self.assertIn(round(float(tr[1]), 6), downset)


class TestMapaTempoAdaptatiu(unittest.TestCase):
    """Segmentació adaptativa: trams on cal, deriva ≤ ε, N enter."""

    @staticmethod
    def _beats_constant(bpm, durada):
        period = 60.0 / float(bpm)
        out = []
        t = 0.0
        while t < durada:
            out.append(round(t, 6))
            t += period
        return out

    @staticmethod
    def _beats_accelerando(bpm0, bpm1, durada):
        out = []
        t = 0.0
        k = 0
        while t < durada:
            out.append(round(t, 6))
            bpm = bpm0 + (bpm1 - bpm0) * min(1.0, t / durada)
            t += 60.0 / bpm
            k += 1
        return out

    def _mapa(self, beats, durada, eps=25.0):
        return pipeline.mapa_tempo_de_beats(
            beats, durada, 4, 4, cada_compassos=4, tolerancia=0.0001,
            adaptatiu=True, tolerancia_ms=eps, min_compassos=2,
            max_compassos=32, permet_ultim_fraccionari=True)

    def test_tempo_constant_fa_pocs_trams(self):
        beats = self._beats_constant(120.0, 80.0)
        trams, _avisos = self._mapa(beats, 80.0)
        self.assertTrue(trams)
        # Un tempo estable no ha de generar una graella de molts trams.
        self.assertLessEqual(len(trams), 3)
        for tr in trams[:-1]:
            n = tempo_map.compassos_del_clip(tr)
            self.assertAlmostEqual(n, round(n), places=6)

    def test_accelerando_segmenta_i_mante_n_enter(self):
        beats = self._beats_accelerando(100.0, 140.0, 120.0)
        trams, _avisos = self._mapa(beats, 120.0)
        self.assertGreaterEqual(len(trams), 3)
        for tr in trams[:-1]:
            n = tempo_map.compassos_del_clip(tr)
            self.assertAlmostEqual(n, round(n), places=6)
        # Orgànic: no tots els trams fan la mateixa llargada.
        lens = {round(float(t[1]) - float(t[0]), 3) for t in trams[:-1]}
        self.assertGreater(len(lens), 1)
        # Cobreix tota la durada.
        self.assertAlmostEqual(float(trams[0][0]), 0.0, places=6)
        self.assertAlmostEqual(float(trams[-1][1]), 120.0, places=6)

    def test_forat_de_beats_no_trenca_el_mapa(self):
        beats = self._beats_constant(120.0, 80.0)
        # Elimina 4 s de beats al mig (forat del tracker).
        beats = [b for b in beats if not (30.0 <= b < 34.0)]
        trams, _avisos = self._mapa(beats, 80.0)
        self.assertTrue(trams)
        self.assertAlmostEqual(float(trams[0][0]), 0.0, places=6)
        self.assertAlmostEqual(float(trams[-1][1]), 80.0, places=6)
        for a, b in zip(trams, trams[1:]):
            self.assertAlmostEqual(float(a[1]), float(b[0]), places=6)
        for tr in trams[:-1]:
            n = tempo_map.compassos_del_clip(tr)
            self.assertAlmostEqual(n, round(n), places=6)

    def test_deriva_objectiu(self):
        # Amb ε gran, cada tram pot ser més llarg que amb ε xicotet.
        beats = self._beats_accelerando(100.0, 140.0, 120.0)
        t_estricte, _ = self._mapa(beats, 120.0, eps=10.0)
        t_lax, _ = self._mapa(beats, 120.0, eps=60.0)
        self.assertLessEqual(len(t_lax), len(t_estricte))


if __name__ == "__main__":
    unittest.main()
