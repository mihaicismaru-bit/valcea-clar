import json
import sys
import unittest
from pathlib import Path

RADACINA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RADACINA / 'scripts'))

import grafice  # noqa: E402

CLUB = {'titlu': 'De unde vin banii', 'total': 28911390, 'unitate': 'lei', 'parti': [
    ['Primăria', 25800000], ['Consiliul Județean', 600000], ['Proprii', 1790420], ['Sponsorizări', 720970]]}


def impartire(**schimbari):
    return {'exista': True, 'titlu': 'T', 'unitate': 'lei', 'total': 28911390,
            'parti': [{'nume': n, 'suma': v} for n, v in CLUB['parti']], **schimbari}


SURSA = 'Total 28,911,390; 25.800.000 lei; 600.000 lei; 1.790.420,00 lei; 720,970 lei'


class TestBare(unittest.TestCase):
    def test_fara_grafic_raman_doar_paragrafele(self):
        self.assertEqual(grafice.corp_articol({'paragraphs': ['a', 'b<']}), '<p>a</p><p>b&lt;</p>')

    def test_graficul_sta_dupa_paragraful_cerut_si_porneste_de_la_zero(self):
        html = grafice.corp_articol({'paragraphs': ['unu', 'doi'], 'grafic': {
            'titlu': 'T', 'dupa': 1, 'randuri': [['Mare', 200, '200'], ['Mic', 50, '50']]}})
        self.assertLess(html.index('unu'), html.index('<figure'))
        self.assertLess(html.index('</figure>'), html.index('doi'))
        self.assertIn('width:100.0%', html)
        self.assertIn('width:25.0%', html)

    def test_mai_multe_grafice_stau_fiecare_la_locul_lui(self):
        def g(titlu, dupa):
            return {'titlu': titlu, 'dupa': dupa, 'randuri': [['X', 1, '1']]}
        html = grafice.corp_articol({'paragraphs': ['unu', 'doi', 'trei'], 'grafic': g('G1', 1), 'grafice': [g('G2', 2), g('G3', 2)]})
        locuri = [html.index(x) for x in ('>unu<', '<h2>G1', '>doi<', '<h2>G2', '<h2>G3', '>trei<')]
        self.assertEqual(locuri, sorted(locuri))
        self.assertEqual(html.count('<script>'), 1)


class TestDinOSuta(unittest.TestCase):
    def test_monedele_sunt_exact_proportionale(self):
        monede = grafice.monede(CLUB)
        self.assertEqual(len(monede), 100)
        for i, procent in enumerate(grafice.din_o_suta(CLUB)):
            aria = sum(b - a for m in monede for p, a, b in m if p == i)
            self.assertAlmostEqual(aria, procent, places=6)
        for m in monede:
            self.assertAlmostEqual(sum(b - a for _, a, b in m), 1, places=6)

    def test_o_parte_foarte_mica_se_vede_si_nu_apare_zero(self):
        g = {**CLUB, 'total': 16028150, 'parti': [['Stat', 7899000], ['Local', 8100000], ['Donații', 29150]]}
        self.assertEqual(grafice.la_suta_text(grafice.din_o_suta(g)[2]), '0,18')
        self.assertTrue(any(p == 2 for m in grafice.monede(g) for p, _, _ in m))

    def test_build_ul_se_opreste_daca_partile_nu_dau_totalul(self):
        with self.assertRaises(ValueError):
            grafice.grafic_html({**CLUB, 'total': 28911391})

    def test_cifrele_se_scriu_romaneste(self):
        self.assertEqual(grafice.suma_text(25800000), '25.800.000 de lei')
        self.assertEqual(grafice.suma_text(19), '19 lei')
        self.assertEqual(grafice.suma_text(438.915, 'milioane de lei'), '438,915 milioane de lei')
        self.assertEqual(grafice.suma_text(1080070.16, 'mii de lei'), '1.080.070,16 mii de lei')
        self.assertEqual(grafice.suma_text(4141.1), '4.141,10 lei')

    def test_toate_graficele_publicate_sunt_corecte(self):
        for a in json.loads((RADACINA / 'content' / 'articles.json').read_text(encoding='utf-8'))['articles']:
            for g in [a.get('grafic') or {}, *(a.get('grafice') or [])]:
                if g.get('parti'):
                    probleme = grafice.probleme_etape if g.get('etape') else grafice.probleme_parti
                    self.assertEqual(probleme(g), [], a['id'])


class TestEtape(unittest.TestCase):
    PRET = {'titlu': 'Prețul', 'unitate': 'lei', 'parti': ['Cumpărătorul', 'Primăria'], 'culori': [1, 0],
            'etape': [['Ianuarie 2026', 100.5, [90.5, 10]], ['Iunie 2026', 201, [50.25, 150.75]]]}

    def test_barele_au_aceeasi_scara_si_culorile_alese(self):
        html = grafice.grafic_html(self.PRET)
        self.assertIn(f'width:75.00%;background:{grafice.CULORI[0]}', html)
        self.assertIn(f'width:45.02%;background:{grafice.CULORI[1]}', html)
        self.assertIn('100,50 lei', html)

    def test_o_etapa_gresita_opreste_build_ul(self):
        with self.assertRaises(ValueError):
            grafice.grafic_html({**self.PRET, 'etape': [['Ianuarie', 100, [90.5, 10]]]})

    def test_caldura_se_arata_in_procente_nu_in_lei(self):
        html = grafice.grafic_html({'titlu': 'T', 'unitate': 'MWh', 'total': 200, 'parti': [['Vândută', 150], ['Pierdută', 50]]})
        self.assertIn('25,0%', html)
        self.assertNotIn(' lei', html)


class TestPropunereAutomata(unittest.TestCase):
    def test_graficul_trece_si_sta_dupa_paragraful_cu_sumele(self):
        g, motiv = grafice.din_propunere(impartire(), ['Intro 2026', 'Din total, 25.800.000 și 600.000.', 'Final'], SURSA, 'HCL')
        self.assertEqual(motiv, '')
        self.assertEqual(g['dupa'], 2)
        self.assertEqual(g['nota'], 'Sursa: HCL.')

    def test_suma_care_nu_e_in_sursa_opreste_graficul(self):
        g, motiv = grafice.din_propunere(impartire(), ['x'], SURSA.replace('720,970', '720,790'), 'HCL')
        self.assertIsNone(g)
        self.assertIn('720.970', motiv)

    def test_totalul_gresit_opreste_graficul(self):
        self.assertIsNone(grafice.din_propunere(impartire(total=28900000), ['x'], SURSA + ' 28.900.000', 'HCL')[0])

    def test_fara_impartire_nu_exista_grafic_si_nici_motiv(self):
        self.assertEqual(grafice.din_propunere({'exista': False}, ['x'], SURSA, 'HCL'), (None, ''))
        self.assertEqual(grafice.din_propunere(None, ['x'], SURSA, 'HCL'), (None, ''))


class TestVideo(unittest.TestCase):
    def test_monedele_partilor_vin_pe_rand_si_acopera_toata_suta(self):
        try:
            import grafic_video
        except ImportError as err:
            self.skipTest(str(err))
        scene, gata = grafic_video.plan(CLUB)
        self.assertEqual((scene[0]['prima'], scene[-1]['ultima']), (0, 99))
        for a, b in zip(scene, scene[1:]):
            self.assertLess(a['pana'], b['de_la'])
            self.assertLessEqual(b['prima'] - a['ultima'], 1)
        self.assertLess(gata, 12)


if __name__ == '__main__':
    unittest.main()
