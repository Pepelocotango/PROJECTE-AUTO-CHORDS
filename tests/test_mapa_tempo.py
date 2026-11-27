"""Tests de la capa de dades `mapa_tempo.csv` (subplà de rubato, fase 2)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _temporals  # noqa: E402
_ = _temporals

from app import bpm_unit  # noqa: E402
from app import mapa_tempo as M  # noqa: E402


class TestTramMapa(unittest.TestCase):
    def test_compatible_amb_cinc_tuples(self):
        tm = M.TramMapa(1.0, 2.0, 120.0, "normal", "3/4")
        self.assertEqual(len(tm), 5)
        self.assertEqual(tuple(tm), (1.0, 2.0, 120.0, 3, 4))
        self.assertEqual(tm[2], 120.0)
        ini, fi, bpm, num, den = tm
        self.assertEqual((ini, fi, bpm, num, den), (1.0, 2.0, 120.0, 3, 4))
        self.assertEqual(tm.payload, (120.0, 3, 4))

    def test_beat_unit_per_defecte_l6(self):
        self.assertEqual(bpm_unit.unitat_per_defecte(6, 8), "negra_punt")
        self.assertEqual(bpm_unit.unitat_per_defecte(9, 8), "negra_punt")
        self.assertEqual(bpm_unit.unitat_per_defecte(3, 8), "negra_punt")
        self.assertEqual(bpm_unit.unitat_per_defecte(3, 8, "3"),
                         "negra_punt")
        self.assertEqual(bpm_unit.unitat_per_defecte(3, 8, "1+1+1"),
                         "negra_punt")
        self.assertEqual(bpm_unit.unitat_per_defecte(5, 8), "corxera")
        self.assertEqual(bpm_unit.unitat_per_defecte(7, 8, "2+2+3"),
                         "corxera")
        self.assertEqual(bpm_unit.unitat_per_defecte(4, 4), "negra")
        self.assertEqual(bpm_unit.unitat_per_defecte(2, 2), "blanca")
        self.assertEqual(bpm_unit.unitat_per_defecte(1, 16),
                         "semicorxera")


    def test_beat_unit_del_denominador_per_al_detector(self):
        # El detector QM seguix el pols simple del denominador; en 6/8, la
        # corxera (no la negra amb punt del compàs compost).
        self.assertEqual(bpm_unit.unitat_del_denominador(8), "corxera")
        self.assertEqual(bpm_unit.unitat_del_denominador(4), "negra")
        self.assertEqual(bpm_unit.unitat_del_denominador(2), "blanca")
        self.assertEqual(bpm_unit.unitat_del_denominador(16), "semicorxera")
        self.assertEqual(bpm_unit.unitat_del_denominador(0), "negra")

    def test_normal_no_admet_sequencia(self):
        with self.assertRaises(ValueError):
            M.TramMapa(0.0, 4.0, 120.0, "normal", "4/4+3/4")


    def test_normal_no_admet_repeticions(self):
        with self.assertRaises(ValueError):
            M.TramMapa(0.0, 8.0, 120.0, "normal", "4/4*2")

    def test_rubato_admet_un_sol_compas(self):
        tm = M.TramMapa(0.0, 4.0, 120.0, "rubato", "6/8")
        self.assertEqual(tm.tipus, "rubato")
        self.assertEqual(tm.compassos, "6/8")

    def test_rubato_rebutja_sequencies_i_zero(self):
        with self.assertRaises(ValueError):
            M.TramMapa(0.0, 4.0, 120.0, "rubato", "4/4+6/8")
        with self.assertRaises(ValueError):
            M.TramMapa(0.0, 4.0, 120.0, "rubato", "0/0")

    def test_tipus_invalid(self):
        with self.assertRaises(ValueError):
            M.TramMapa(0.0, 4.0, 120.0, "lliure", "4/4")

    def test_bpm_fora_de_banda_es_rebutja(self):
        for bpm in (0.0, 29.999, 350.001, 999.0):
            with self.subTest(bpm=bpm):
                with self.assertRaisesRegex(ValueError, "BPM"):
                    M.TramMapa(0.0, 4.0, bpm, "normal", "4/4")

    def test_agrupacio_invalida(self):
        with self.assertRaises(ValueError):
            M.TramMapa(0.0, 4.0, 120.0, "normal", "7/8", "3+3")

    def test_des_de_tupla(self):
        tm = M.des_de_tupla((0.0, 4.0, 120.0, 3, 8))
        self.assertEqual(tm.tipus, "normal")
        self.assertEqual(tm.compassos, "3/8")

    def test_des_de_tupla_rebutja_formats_antics(self):
        for tram in ((0.0, 4.0, 120.0, 4, 4, "2+2"),
                     (0.0, 4.0, 120.0, 4, 4, "2+2", "negra"),
                     (0.0, 4.0, 120.0, "normal", "4/4", "", None,
                      "negra")):
            with self.subTest(tram=tram):
                with self.assertRaisesRegex(ValueError, "5 camps"):
                    M.des_de_tupla(tram)


class TestReglaCBA(unittest.TestCase):
    def test_interior_c_i_vei_a(self):
        trams = [
            M.TramMapa(0.0, 10.0, 120.0, "normal", "4/4"),
            M.TramMapa(10.0, 30.0, 90.0, "normal", "3/4"),
            M.TramMapa(30.0, 60.0, 120.0, "normal", "4/4"),
        ]
        out = M.recalcula_tram_c(
            trams, 1, 60.0, bpm=100.0, num=3, den=4, camp="bpm")
        self.assertAlmostEqual(out[1].fi, 28.0, places=6)
        self.assertAlmostEqual(out[1].bpm, 100.0, places=6)
        self.assertAlmostEqual(out[2].ini, 28.0, places=6)
        self.assertAlmostEqual(out[2].bpm, 112.5, places=6)

    def test_ultim_bpm_arrodoneix_n_i_recalcula_bpm(self):
        # Contracte nou: l'últim clip mai queda amb N fraccionari. Amb
        # 2 s a 3/4, el BPM demanat (100) donaria N=10/9; s'arredoneix a
        # N=1 i es deriva el BPM que clava eixa durada: 90 BPM.
        trams = [
            M.TramMapa(0.0, 8.0, 120.0, "normal", "4/4"),
            M.TramMapa(8.0, 10.0, 120.0, "normal", "3/4"),
        ]
        out = M.recalcula_tram_c(
            trams, 1, 10.0, bpm=100.0, num=3, den=4, camp="bpm")
        self.assertAlmostEqual(out[1].bpm, 90.0, places=6)
        self.assertAlmostEqual(out[1].fi, 10.0, places=6)
        self.assertEqual(out[1].n, 1.0)

    def test_ultim_n_fixa_i_recalcula_bpm(self):
        trams = [
            M.TramMapa(0.0, 8.0, 120.0, "normal", "4/4"),
            M.TramMapa(8.0, 10.0, 120.0, "normal", "3/4"),
        ]
        out = M.recalcula_tram_c(
            trams, 1, 10.0, n=2, bpm=120.0, num=3, den=4, camp="n")
        self.assertEqual(out[1].n, 2.0)
        self.assertAlmostEqual(out[1].bpm, 180.0, places=6)


class TestNormalitzacio(unittest.TestCase):
    def test_no_deixa_n_fraccionari_si_no_cap_a_la_banda(self):
        tram = M.TramMapa(0.0, 0.01, 120.0, "normal", "4/4")
        with self.assertRaises(ValueError):
            M.normalitza_trams_map([tram], 0.01)

    def test_normal_sense_rubato_delega_en_el_model_antic(self):
        trams = [(0.0, 2.0, 120.0, 4, 4), (2.0, 4.0, 120.0, 4, 4)]
        out, avisos = M.normalitza_trams_map(trams, 4.0, fusiona=True)
        self.assertEqual(out, [(0.0, 4.0, 120.0, 4, 4)])
        self.assertEqual(avisos, [])




    def test_agrupacio_es_preserva_en_normalitzar(self):
        trams = [M.TramMapa(0.0, 4.0, 120.0, "normal", "7/8", "3+2+2")]
        out, _avisos = M.normalitza_trams_map(trams, 4.0, fusiona=True)
        self.assertEqual(out[0].agrupacio, "3+2+2")

    def test_agrupacio_no_impedix_fusionar_iguals(self):
        trams = [M.TramMapa(0.0, 2.0, 120.0, "normal", "6/8", "3+3"),
                 M.TramMapa(2.0, 4.0, 120.0, "normal", "6/8", "3+3")]
        out, _avisos = M.normalitza_trams_map(trams, 4.0, fusiona=True)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0].agrupacio, "3+3")

    def test_agrupacions_diferents_no_es_fusionen(self):
        trams = [M.TramMapa(0.0, 2.0, 120.0, "normal", "7/8", "2+2+3"),
                 M.TramMapa(2.0, 4.0, 120.0, "normal", "7/8", "3+2+2")]
        out, _avisos = M.normalitza_trams_map(trams, 4.0, fusiona=True)
        self.assertEqual(len(out), 2)
        self.assertEqual([t.agrupacio for t in out], ["2+2+3", "3+2+2"])


class TestFitxer(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.ruta = os.path.join(self.td, M.NOM_MAPA_TEMPO)

    def test_roundtrip_normal(self):
        trams = [M.TramMapa(0.0, 4.0, 120.0, "normal", "4/4"),
                 M.TramMapa(4.0, 8.0, 90.0, "normal", "3/4")]
        M.desa_mapa_tempo(self.ruta, trams)
        self.assertEqual(M.llegeix_mapa_tempo(self.ruta), trams)


    def test_roundtrip_agrupacio(self):
        trams = [M.TramMapa(0.0, 4.0, 120.0, "normal", "7/8", "3+2+2")]
        M.desa_mapa_tempo(self.ruta, trams)
        self.assertEqual(M.llegeix_mapa_tempo(self.ruta), trams)

    def test_roundtrip_beat_unit(self):
        trams = [M.TramMapa(0.0, 4.0, 120.0, "normal", "6/8", "3+3",
                            None, "corxera")]
        M.desa_mapa_tempo(self.ruta, trams)
        self.assertEqual(M.llegeix_mapa_tempo(self.ruta), trams)

    def test_llegeix_tuples_antigues(self):
        M.desa_mapa_tempo(self.ruta, [(0.0, 4.0, 120.0, 4, 4)])
        llegits = M.llegeix_mapa_tempo(self.ruta)
        self.assertEqual(len(llegits), 1)
        self.assertEqual(llegits[0].tipus, "normal")
        self.assertEqual(llegits[0].compassos, "4/4")

    def test_la_capcalera_es_ignora(self):
        with open(self.ruta, "w", encoding="utf-8", newline="") as f:
            f.write("inici,fi,bpm,tipus,compassos,agrupacio,n,beat_unit\n")
            f.write("0.000000,4.000000,120.000000,normal,4/4,,,negra\n")
        self.assertEqual(len(M.llegeix_mapa_tempo(self.ruta)), 1)

    def test_csv_sense_beat_unit_es_rebutja(self):
        with open(self.ruta, "w", encoding="utf-8", newline="") as f:
            f.write("inici,fi,bpm,tipus,compassos,agrupacio,n\n")
            f.write("0,4,120,normal,4/4,,\n")
        with self.assertRaises(ValueError):
            M.llegeix_mapa_tempo(self.ruta)

    def test_csv_beat_unit_buit_deriva_i_avisa(self):
        avisos = []
        with open(self.ruta, "w", encoding="utf-8", newline="") as f:
            f.write("inici,fi,bpm,tipus,compassos,agrupacio,n,beat_unit\n")
            f.write("0,4,120,normal,6/8,3+3,,\n")
        trams = M.llegeix_mapa_tempo(self.ruta, log=avisos.append)
        self.assertEqual(trams[0].beat_unit, "negra_punt")
        self.assertTrue(avisos)

    def test_csv_beat_unit_desconegut_es_rebutja(self):
        with open(self.ruta, "w", encoding="utf-8", newline="") as f:
            f.write("inici,fi,bpm,tipus,compassos,agrupacio,n,beat_unit\n")
            f.write("0,4,120,normal,4/4,,,foo\n")
        with self.assertRaises(ValueError):
            M.llegeix_mapa_tempo(self.ruta)

    def test_rubato_antic_es_rebutja(self):
        with open(self.ruta, "w", encoding="utf-8", newline="") as f:
            f.write("0,4,120,rubato,4/4*2\n")
        with self.assertRaises(ValueError):
            M.llegeix_mapa_tempo(self.ruta)

    def test_fitxer_absent(self):
        self.assertEqual(M.llegeix_mapa_tempo(self.ruta), [])

    def test_te_format_antic(self):
        self.assertFalse(M.te_format_antic(self.td))
        open(os.path.join(self.td, "tempo.csv"), "w").close()
        self.assertTrue(M.te_format_antic(self.td))

    def test_a_tuples(self):
        trams = [M.TramMapa(0.0, 4.0, 120.0, "normal", "4/4"),
                 M.TramMapa(4.0, 8.0, 120.0, "rubato", "4/4")]
        self.assertEqual(M.a_tuples(trams),
                         [(0.0, 4.0, 120.0, 4, 4),
                          (4.0, 8.0, 120.0, 4, 4)])


if __name__ == "__main__":      # pragma: no cover
    unittest.main()


class TestProposaMapaRang(unittest.TestCase):
    def test_sense_mapa_proposa_un_clip_de_tota_la_wav(self):
        out, avisos = M.proposa_mapa_rang([], 4.0, 12.0, 120.0, 4, 4, 12.0)
        self.assertEqual(len(out), 1)
        self.assertEqual((out[0].ini, out[0].fi), (0.0, 12.0))
        self.assertAlmostEqual(out[0].bpm, 120.0, places=6)
        self.assertEqual(avisos, [])

    def test_conserva_els_clips_de_fora_i_substituix_el_rang(self):
        trams = [
            M.TramMapa(0.0, 4.0, 120.0, "normal", "4/4"),
            M.TramMapa(4.0, 8.0, 100.0, "normal", "4/4"),
            M.TramMapa(8.0, 12.0, 90.0, "normal", "4/4"),
        ]
        out, _avisos = M.proposa_mapa_rang(
            trams, 4.0, 8.0, 180.0, 4, 4, 12.0)
        self.assertEqual(len(out), 3)
        self.assertAlmostEqual(out[0].bpm, 120.0, places=6)
        self.assertAlmostEqual(out[1].bpm, 180.0, places=6)
        self.assertAlmostEqual(out[2].bpm, 90.0, places=6)
        self.assertEqual([(t.ini, t.fi) for t in out],
                         [(0.0, 4.0), (4.0, 8.0), (8.0, 12.0)])

    def test_rang_que_no_encaixa_amb_frontera_es_rebutja(self):
        trams = [M.TramMapa(0.0, 4.0, 120.0, "normal", "4/4"),
                 M.TramMapa(4.0, 8.0, 100.0, "normal", "4/4")]
        with self.assertRaisesRegex(ValueError, "frontera"):
            M.proposa_mapa_rang(trams, 3.5, 8.0, 120.0, 4, 4, 8.0)

    def test_el_rang_pot_ser_lultim_i_quedar_fraccionari(self):
        trams = [M.TramMapa(0.0, 4.0, 120.0, "normal", "4/4")]
        out, _avisos = M.proposa_mapa_rang(
            trams, 4.0, 9.0, 100.0, 4, 4, 9.0)
        self.assertEqual(len(out), 2)
        self.assertAlmostEqual(out[-1].fi, 9.0, places=9)
        n = (out[-1].fi - out[-1].ini) * out[-1].bpm / (4 * 60.0)
        self.assertGreater(n, 0.0)


class TestQuantitzaBpm(unittest.TestCase):
    def test_quantitza_tres_normals_a_un_decimal(self):
        bq = 4.0
        bpms = (145.023, 143.984, 144.348)
        trams = []
        ini = 0.0
        for bpm in bpms:
            fi = ini + 4 * bq * 60.0 / bpm
            trams.append(M.TramMapa(ini, fi, bpm, "normal", "4/4"))
            ini = fi
        durada = ini
        out = M.quantitza_bpm(trams, durada, decimals=1)
        self.assertEqual([round(t.bpm, 1) for t in out],
                         [145.0, 144.0, 144.3])
        self.assertAlmostEqual(out[-1].fi, durada, places=9)
        # L'últim conserva el BPM quantitzat i pot quedar amb N fraccionari;
        # només els interiors han de tancar en compassos sencers.
        for t in out[:-1]:
            n = (t.fi - t.ini) * t.bpm / (4 * 60.0)
            self.assertAlmostEqual(n, round(n), places=6)

    def test_quantitza_arrodoneix_mig_cap_amunt(self):
        def trams(bpms):
            ini = 0.0
            out = []
            for bpm in bpms:
                fi = ini + 4 * 4 * 60.0 / bpm
                out.append(M.TramMapa(ini, fi, bpm, "normal", "4/4"))
                ini = fi
            return out, ini

        # El primer i l'últim conserven el valor quantitzat (half-up); l'últim
        # pot quedar amb N fraccionari perquè el final de la WAV és fix.
        ts, d = trams((145.5, 144.5))
        out = M.quantitza_bpm(ts, d, decimals=0)
        self.assertEqual(out[0].bpm, 146.0)
        self.assertEqual(out[1].bpm, 145.0)
        self.assertAlmostEqual(out[1].fi, d, places=9)
        self.assertNotAlmostEqual(out[1].n, round(out[1].n), places=6)

        ts, d = trams((145.25, 144.25))
        out = M.quantitza_bpm(ts, d, decimals=1)
        self.assertEqual(out[0].bpm, 145.3)
        self.assertEqual(out[1].bpm, 144.3)
        self.assertAlmostEqual(out[1].fi, d, places=9)

    def test_quantitza_zero_i_dos_decimals(self):
        bq = 4.0
        trams = []
        ini = 0.0
        for bpm in (145.023, 143.984, 144.348):
            fi = ini + 4 * bq * 60.0 / bpm
            trams.append(M.TramMapa(ini, fi, bpm, "normal", "4/4"))
            ini = fi
        out0 = M.quantitza_bpm(trams, ini, decimals=0)
        self.assertEqual([round(t.bpm, 6) for t in out0],
                         [145.0, 144.0, 144.0])
        out2 = M.quantitza_bpm(trams, ini, decimals=2)
        self.assertEqual([round(t.bpm, 2) for t in out2],
                         [145.02, 143.98, 144.35])
        for t in out0[:-1] + out2[:-1]:
            n = (t.fi - t.ini) * t.bpm / (4 * 60.0)
            self.assertAlmostEqual(n, round(n), places=6)
