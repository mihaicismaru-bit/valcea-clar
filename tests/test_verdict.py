import json
import sys
import unittest
from pathlib import Path

RADACINA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RADACINA / 'scripts'))

import verdict  # noqa: E402


def articol(**schimbari):
    return {'id': 'x', 'sources': [{'name': 'HCL <1>', 'url': 'https://a.ro/1'}], 'verdict': {
        'cine': 'Primarul', 'afirmatie': 'cel mai mic', 'rezultat': 'nu-se-confirma', 'motiv': 'La X e mai mic.',
        'surse': ['https://a.ro/1'], 'data': '2 ianuarie 2027', **schimbari}}


class TestVerdict(unittest.TestCase):
    def test_fara_verdict_nu_apare_nimic(self):
        self.assertEqual(verdict.verdict_html({'id': 'x'}, '/despre/'), '')

    def test_eticheta_are_text_si_sursa(self):
        pagina = verdict.verdict_html(articol(), '/despre/#verificari')
        self.assertIn('Nu se confirmă', pagina)
        self.assertIn('HCL &lt;1&gt;', pagina)

    def test_opreste_scara_gresita_sursa_straina_si_campul_lipsa(self):
        for gresit in ({'rezultat': 'fals'}, {'surse': ['https://b.ro']}, {'surse': []}, {'motiv': ''}):
            with self.subTest(gresit), self.assertRaises(ValueError):
                verdict.verdict_html(articol(**gresit), '')

    def test_verdictele_publicate_sunt_corecte(self):
        for a in json.loads((RADACINA / 'content/articles.json').read_text(encoding='utf-8'))['articles']:
            self.assertEqual(verdict.probleme(a), [], a['id'])


if __name__ == '__main__':
    unittest.main()
