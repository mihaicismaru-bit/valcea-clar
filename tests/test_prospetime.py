import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import prospetime  # noqa: E402

AZI = date(2027, 3, 1)
SITE = 'https://local.test/'
FISA = 'https://www.openstreetmap.org/node/1'


def local(**schimbari):
    return {'id': 'a', 'nume': 'A', 'confirmat': True, 'osm': 'node/1', 'program': 'Mo-Fr 10:00-22:00',
            'program_verificat': '2027-02-20',
            'program_sursa': {'url': SITE, 'text': 'Luni-vineri 10-22'}, 'telefoane': [{'numar': '0350111222', 'url': SITE, 'verificat': '2027-02-20'}],
            **schimbari}


class Prospetime(unittest.TestCase):
    def test_ce_a_expirat_nu_ajunge_pe_site(self):
        bun = prospetime.curat(local(), AZI)
        self.assertTrue(bun['telefoane'] and bun['program'] and bun['confirmat'])
        vechi = prospetime.curat(local(program_verificat='2027-01-01',
                                       telefoane=[{'numar': '0350111222', 'url': SITE, 'verificat': '2027-01-01'}]), AZI)
        self.assertEqual((vechi['telefoane'], 'program' in vechi, vechi['confirmat']), ([], False, False))
        self.assertNotIn('program', prospetime.curat(local(program_sursa=None), AZI), 'programul din OpenStreetMap nu se arată')
        self.assertEqual(prospetime.curat(local(telefoane=[{'numar': '0350111222', 'url': SITE}]), AZI)['telefoane'], [])

    def test_ultima_reverificare(self):
        self.assertEqual(prospetime.ultima([local(), local(telefoane=[{'numar': '1', 'url': SITE}])]), '2027-02-20')

    def reverifica(self, pagina, editat, tags):
        def citeste(url):
            if 'api.openstreetmap.org' in url:
                return json.dumps({'elements': [{'id': 1, 'timestamp': f'{editat}T00:00:00Z', 'tags': tags}]})
            if isinstance(pagina, Exception):
                raise pagina
            return pagina
        randuri = [local(), local(telefoane=[{'numar': '0741000111', 'url': FISA}])]
        prospetime.reverifica(randuri, AZI, citeste)
        return randuri

    def test_regasit_la_sursa(self):
        a, b = self.reverifica('Tel: 0350 111 222. Luni-vineri 10-22', '2026-12-01', {'phone': '+40 741 000 111'})
        self.assertEqual({a['telefoane'][0]['verificat'], b['telefoane'][0]['verificat'], a['program_verificat']}, {'2027-03-01'})

    def test_schimbat_sau_vechi_la_sursa(self):
        a, b = self.reverifica('Tel: 0350 999 999', '2024-01-01', {'phone': '0741000111'})
        self.assertEqual((a['telefoane'][0]['verificat'], a['program_verificat']), ('2027-02-20', '2027-02-20'))
        self.assertNotIn('verificat', b['telefoane'][0], 'fișa OSM needitată de peste un an nu confirmă nimic')

    def test_sursa_cazuta_nu_confirma(self):
        a, _ = self.reverifica(OSError('pană'), '2026-12-01', {})
        self.assertEqual(a['telefoane'][0]['verificat'], '2027-02-20')


if __name__ == '__main__':
    unittest.main()
