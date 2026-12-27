import json
import shutil
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import ghid_fitness as ghid  # noqa: E402
import prospetime_sali  # noqa: E402
from ghid_restaurante import program_citibil  # noqa: E402

SALI = json.loads((ROOT / 'content' / 'sali.json').read_text(encoding='utf-8'))['sali']


def u(path):
    return path


def sala(**extra):
    fapt = {'sursa': {'nume': 'site-ul sălii', 'url': 'https://sala.ro/', 'texte': ['200 lei']}, 'verificat': '2026-12-27'}
    return {'id': 'sala', 'nume': 'Sala', 'tipuri': ['sala'], 'localitate': 'Horezu', 'adresa': 'Strada 1', 'verificat': '2026-12-27',
            'telefoane': [{'numar': '0740000000', 'sursa': 'site-ul sălii', 'url': 'https://sala.ro/', 'verificat': '2026-12-27'}],
            'program': {**fapt, 'ore': 'Mo-Fr 07:00-22:00; Sa 09:00-14:00; Su off'},
            'preturi': {**fapt, 'luna': 200, 'sedinta': 40, 'randuri': [['O lună', '200 de lei']]},
            'sarbatori': {**fapt, 'zile': {'2026-12-31': '07:00-12:00', '2027-01-01': 'off'}}, **extra}


class GhidFitness(unittest.TestCase):
    def test_fiecare_informatie_are_sursa_si_data(self):
        self.assertEqual(len(SALI), len({s['id'] for s in SALI}))
        for s in SALI:
            self.assertRegex(s['id'], r'^[a-z0-9-]{2,80}$')
            self.assertNotEqual(s['id'], 'preturi', 'adresa e a comparației')
            self.assertTrue(set(s['tipuri']) <= set(ghid.TIPURI), s['id'])
            self.assertTrue(s['adresa'] and s['localitate'], s['id'])
            self.assertTrue(s.get('telefoane') or s.get('sursa'), f'{s["id"]}: de unde știm că există?')
            for t in s.get('telefoane', []):
                self.assertRegex(t['numar'], r'^0[237]\d{8}$', s['id'])
                self.assertTrue(t['sursa'] and t['url'].startswith('https://'), s['id'])
            for fapt in (s[c] for c in ghid.FAPTE if c in s):
                self.assertTrue(fapt['sursa']['nume'] and (fapt['sursa'].get('texte') or fapt['sursa'].get('imagine')), s['id'])
                self.assertNotIn('', fapt['sursa'].get('texte', []))
                self.assertTrue(fapt['sursa']['url'].startswith('https://'), s['id'])
                date.fromisoformat(fapt['verificat'])
            if (s.get('program') or {}).get('ore'):
                self.assertTrue(program_citibil(s['program']['ore']), s['id'])

    def test_ce_nu_se_mai_regaseste_dispare(self):
        self.assertIn('preturi', ghid.curat(sala(), date(2027, 2, 10)))
        vechi = ghid.curat(sala(), date(2027, 2, 11))
        self.assertEqual(vechi['telefoane'], [])
        self.assertFalse(set(ghid.FAPTE) & set(vechi))
        pagina = ghid.pagina_sala(vechi, u, 'https://valceaclar.ro/x/')
        self.assertNotIn('200 de lei', pagina)
        self.assertNotIn('data-program', pagina)

    def test_zilele_de_sarbatoare_trecute_dispar(self):
        self.assertEqual(list(ghid.curat(sala(), date(2027, 1, 1))['sarbatori']['zile']), ['2027-01-01'])
        self.assertNotIn('sarbatori', ghid.curat(sala(), date(2027, 1, 2)))

    def test_tabelul_de_sarbatori_are_doar_zilele_comune(self):
        a = sala(id='a')
        a['sarbatori'] = {**a['sarbatori'], 'zile': {**a['sarbatori']['zile'], '2027-01-03': 'off'}}
        tabel = ghid.tabel_sarbatori([a, sala()], u)
        self.assertIn('31 decembrie', tabel)
        self.assertNotIn('3 ianuarie', tabel)

    def test_nota_cu_termen_dispare(self):
        s = sala()
        s['preturi'].update(nota='Ofertă', nota_pana='2026-12-31')
        self.assertIn('nota', ghid.curat(s, date(2026, 12, 31))['preturi'])
        self.assertNotIn('nota', ghid.curat(s, date(2027, 1, 1))['preturi'])

    def test_pretul_lipsa_se_spune(self):
        fara = sala()
        del fara['preturi']
        self.assertIn('Sala nu l-a publicat', ghid.pagina_sala(fara, u, 'https://valceaclar.ro/x/'))

    def test_lista_si_comparatia(self):
        alta = sala(id='alta', nume='Alta')
        alta['preturi'] = {**alta['preturi'], 'luna': 170, 'sedinta': 34}
        lista = ghid.pagina_lista([sala(), alta], u, '')
        self.assertEqual(lista.count('<article'), 2)
        self.assertIn('între 170 și 200 de lei', lista)
        self.assertIn('openstreetmap.org/copyright', lista)
        preturi = ghid.pagina_preturi([sala(), alta], u)
        self.assertLess(preturi.index('>Alta<'), preturi.index('>Sala<'), 'de la mic la mare')
        self.assertIn('mai ieftin de la 6 ședințe', preturi)  # la 5 costă la fel

    def test_reverificarea(self):
        s = sala()
        azi = date(2027, 1, 4)
        text = {'https://sala.ro/': 'Sună la 0740 000 000. Abonament 200 lei'}
        self.assertEqual(prospetime_sali.reverifica([s], azi, text), [])
        self.assertEqual(s['preturi']['verificat'], '2027-01-04')
        s = sala()
        lipsa = prospetime_sali.reverifica([s], azi, {'https://sala.ro/': 'Sună la 0740 000 000. Abonament 230 lei'})
        self.assertTrue(any('preturi' in rand for rand in lipsa))
        self.assertEqual(s['preturi']['verificat'], '2026-12-27', 'prețul schimbat la sursă nu primește dată nouă')

    def test_pagina_din_javascript_se_citeste_din_pachet(self):
        pagini = {'https://s.ro/preturi': '<div id="root"></div><script src="/assets/index-aB1.js"></script>',
                  'https://s.ro/assets/index-aB1.js': 'price:`170`'}
        self.assertIn('price:`170`', prospetime_sali.pagina('https://s.ro/preturi', pagini.__getitem__))

    @unittest.skipUnless(shutil.which('node'), 'are nevoie de node')
    def test_deschis_acum(self):
        cazuri = [  # ora României (iarna UTC+2)
            ('2026-12-28T10:00:00+02:00', 'Deschis acum, până la 22:00'),
            ('2026-12-28T06:30:00+02:00', 'Închis acum, deschide la 07:00'),
            ('2026-12-28T22:00:00+02:00', 'Închis acum, deschide mâine la 07:00'),
            ('2026-12-27T10:00:00+02:00', 'Închis azi, deschide mâine la 07:00'),
            ('2026-12-31T11:00:00+02:00', 'Deschis acum, până la 12:00'),
            ('2027-01-01T11:00:00+02:00', 'Închis azi'),
            ('2027-05-03T11:00:00+03:00', 'Azi e zi de sărbătoare, sala nu și-a publicat programul'),  # a doua zi de Paște
        ]
        s = sala()
        date_sala = {'program': s['program']['ore'], 'sarbatori': json.dumps(s['sarbatori']['zile'])}
        cod = f'''
const Real = Date; let acum;
globalThis.Date = class extends Real {{ constructor(...a) {{ super(...(a.length ? a : [acum])); }} }};
globalThis.setInterval = () => {{}};
const text = require('fs').readFileSync({json.dumps(str(ROOT / "content/sali.js"))}, 'utf8');
for (const m of {json.dumps([c[0] for c in cazuri])}) {{
  acum = m; const rand = {{}};
  const el = {{ dataset: {json.dumps(date_sala)}, querySelector: () => rand, toggleAttribute() {{}} }};
  globalThis.document = {{ querySelectorAll: (q) => (q === '[data-program]' ? [el] : []) }};
  (0, eval)(text); console.log(rand.textContent);
}}'''
        iesire = subprocess.run(['node', '-e', cod], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual(iesire, [c[1] for c in cazuri])


if __name__ == '__main__':
    unittest.main()
