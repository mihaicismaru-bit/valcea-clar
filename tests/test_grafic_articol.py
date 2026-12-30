import re
import unittest
from html import escape
from pathlib import Path

RADACINA = Path(__file__).resolve().parents[1]


def functii():
    """grafic_articol și corp_articol, fără să ruleze tot build-ul."""
    text = (RADACINA / 'scripts' / 'build.py').read_text(encoding='utf-8')
    cod = re.search(r'^def grafic_articol.*?(?=^for article in articles:)', text, re.S | re.M).group(0)
    spatiu = {'h': lambda v: escape(str(v or ''), quote=True)}
    exec(cod, spatiu)
    return spatiu


class TestGraficArticol(unittest.TestCase):
    def setUp(self):
        self.f = functii()

    def test_fara_grafic_raman_doar_paragrafele(self):
        self.assertEqual(self.f['corp_articol']({'paragraphs': ['a', 'b<']}), '<p>a</p><p>b&lt;</p>')

    def test_graficul_sta_dupa_paragraful_cerut_si_porneste_de_la_zero(self):
        html = self.f['corp_articol']({'paragraphs': ['unu', 'doi'], 'grafic': {
            'titlu': 'T', 'dupa': 1, 'randuri': [['Mare', 200, '200'], ['Mic', 50, '50']]}})
        self.assertLess(html.index('unu'), html.index('<figure'))
        self.assertLess(html.index('</figure>'), html.index('doi'))
        self.assertIn('width:100.0%', html)
        self.assertIn('width:25.0%', html)


if __name__ == '__main__':
    unittest.main()
