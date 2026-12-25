import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import ghid_restaurante as ghid  # noqa: E402
import localuri_verifica  # noqa: E402

DATE = json.loads((ROOT / 'content' / 'restaurante.json').read_text(encoding='utf-8'))
API = 'https://api.test'


def u(path):
    return path


class GhidRestaurante(unittest.TestCase):
    def test_datele_au_sursa_si_id_unic(self):
        iduri = [r['id'] for r in DATE['localuri']]
        self.assertEqual(len(iduri), len(set(iduri)))
        for r in DATE['localuri']:
            self.assertRegex(r['id'], r'^[a-z0-9-]{2,80}$')
            self.assertTrue(r['localitate'], r['id'])
            self.assertTrue(set(r['tipuri']) <= set(ghid.TIPURI), r['id'])
            self.assertTrue('lat' in r or r.get('adresa'), r['id'])
            self.assertRegex(r['verificat'], r'^\d{4}-\d\d-\d\d$')
            for t in r.get('telefoane', []):
                self.assertRegex(t['numar'], r'^0[237]\d{8}$', r['id'])
                self.assertTrue(t['sursa'] and t['url'].startswith('https://'), r['id'])

    def test_program_citibil(self):
        self.assertEqual(ghid.program_citibil('Mo-Fr 08:00-22:00; Sa,Su 09:00-23:00'),
                         [('luni–vineri', '08:00–22:00'), ('sâmbătă, duminică', '09:00–23:00')])
        self.assertEqual(ghid.program_citibil('10:00-22:00'), [('zilnic', '10:00–22:00')])
        self.assertEqual(ghid.program_citibil('Mo-Sa 11:00-22:00; Su off')[1], ('duminică', 'închis'))
        self.assertEqual(ghid.program_citibil('09:00-22:00+'), [], 'ce nu se înțelege nu se ghicește')

    def test_fara_serviciu_nu_se_promit_stele(self):
        local = DATE['localuri'][0]
        fara = ghid.pagina_local(local, '', u, 'https://valceaclar.ro/x/')
        self.assertNotIn('Nota ta', fara)
        self.assertNotIn('<script src', fara)
        self.assertIn('Nota ta', ghid.pagina_local(local, API, u, 'https://valceaclar.ro/x/'))

    def test_lista_are_toate_localurile_si_atribuirea(self):
        pagina = ghid.pagina_lista(DATE, '', u, '')
        self.assertEqual(pagina.count('class="ghid-card"'), len(DATE['localuri']))
        self.assertIn('openstreetmap.org/copyright', pagina)

    def test_pagina_unui_oras_are_doar_localurile_lui(self):
        horezu = [x for x in DATE['localuri'] if x['localitate'] == 'Horezu']
        pagina = ghid.pagina_lista(DATE, '', u, '', 'Horezu')
        self.assertEqual(pagina.count('<article'), len(horezu))
        self.assertNotIn('data-filtru="loc"', pagina)
        lista = json.loads(re.search(r'ld\+json">(.*?)</script>', pagina)[1])
        self.assertEqual(lista['numberOfItems'], len(horezu))
        self.assertEqual(ghid.ruta_localitate('Călimănești-Căciulata'), ghid.RUTA + 'localitate/calimanesti-caciulata/')

    def test_vecinii_sunt_in_ordinea_distantei_si_aproape(self):
        a = {'id': 'a', 'lat': 45.1, 'lon': 24.37}
        localuri = [a, {'id': 'departe', 'lat': 45.9, 'lon': 24.37}, {'id': 'c', 'lat': 45.12, 'lon': 24.37},
                    {'id': 'b', 'lat': 45.101, 'lon': 24.37}, {'id': 'faralocatie'}]
        vecini = ghid.in_apropiere(a, localuri)
        self.assertEqual([x['id'] for _, x in vecini], ['b', 'c'])
        self.assertAlmostEqual(vecini[0][0], 0.111, places=2)
        self.assertEqual(ghid.in_apropiere({'id': 'x'}, localuri), [])

    def test_textul_din_date_nu_devine_html(self):
        local = {'id': 'x', 'nume': '</script><b>X', 'tipuri': ['restaurant'], 'localitate': 'Horezu',
                 'adresa': 'Strada A', 'confirmat': False, 'verificat': '2026-12-23'}
        pagina = ghid.pagina_local(local, API, u, 'https://valceaclar.ro/x/')
        self.assertNotIn('<b>X', pagina)
        self.assertEqual(len(re.findall('</script>', pagina)), 2)

    def test_telefoanele_se_recunosc_in_orice_format(self):
        self.assertEqual(localuri_verifica.telefoane('Sună: 0741.242.347, +40 250 717 956 sau 0040 741 242 347'),
                         ['0250717956', '0741242347'])


if __name__ == '__main__':
    unittest.main()
