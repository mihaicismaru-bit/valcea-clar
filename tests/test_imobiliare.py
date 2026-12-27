import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import imobiliare  # noqa: E402

DATE = json.loads((ROOT / 'content' / 'imobiliare.json').read_text(encoding='utf-8'))
AZI = date.fromisoformat(DATE['tranzactii']['publicat'])


def u(path):
    return path


class Imobiliare(unittest.TestCase):
    def test_fiecare_set_are_sursa_si_cifrele_se_leaga(self):
        for cheie in ('tranzactii', 'preturi_cerute', 'extras'):
            self.assertTrue(DATE[cheie]['sursa']['url'].startswith('https://'), cheie)
        t, p = DATE['tranzactii'], DATE['preturi_cerute']
        self.assertEqual(t['total'], t['unitati_individuale'] + t['terenuri_si_altele'])
        self.assertEqual(p['serie'][-1], [p['luna'], p['judet']['mediana']])
        self.assertTrue(p['judet']['p25'] < p['judet']['mediana'] < p['judet']['p75'])

    def test_pagina_arata_cifrele_si_atribuirea(self):
        pagina = imobiliare.pagina(DATE, [], u, AZI)
        for text in (str(DATE['tranzactii']['total']), 'minside.ro', 'castela.ro', 'nu cele din contracte'):
            self.assertIn(text, pagina)

    def test_ce_e_vechi_dispare(self):
        pagina = imobiliare.pagina(DATE, [], u, date(2028, 1, 1))
        self.assertIn('Nu arătăm date vechi', pagina)
        self.assertNotIn('€/m²', pagina)
        self.assertNotIn('MyEterra', pagina)

    def test_formulari(self):
        self.assertEqual(imobiliare.sens(-7.4), 'cu 7,4% mai puține decât')
        self.assertEqual(imobiliare.sens(9.0), 'cu 9% mai multe decât')
        self.assertEqual(imobiliare.cifra(1414), '1.414')


if __name__ == '__main__':
    unittest.main()
