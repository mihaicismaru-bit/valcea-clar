import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import colectare  # noqa: E402
import redactie  # noqa: E402
import restrictii  # noqa: E402

ACUM = datetime(2027, 1, 2, 7, tzinfo=timezone.utc)
SURSA = {'id': 'cnair-restrictii', 'name': 'CNAIR', 'url': 'https://dispecerat.andnet.ro/index.php', 'tier': 'T1', 'canal': 'restrictii'}


def rand(nr='5.41', drum='DN67B', intre='DRAGASANI (VL) - POGANU (OT)', cauza='Podul nu prezintă siguranță', pana='2027-01-31 23:59:00'):
    celule = {'NR. CRT.': nr, 'INDICATIV DRUM': drum, 'DE LA KM': '119+236', 'PÂNĂ LA KM': '', 'ÎNTRE LOCALITĂȚILE': intre,
              'CAUZA': cauza, 'PÂNĂ LA DATA': pana}
    return '<tr>' + ''.join(f'<td placeholder="{k}">{v}</td>' for k, v in celule.items()) + '</tr>'


class Restrictii(unittest.TestCase):
    def citeste(self, *randuri):
        return restrictii.elemente(''.join(randuri), SURSA, ACUM)

    def test_doar_restrictiile_in_vigoare_din_valcea(self):
        gasite = self.citeste(rand(), rand(intre='SIBIU (SB)'), rand(nr='7.2.2'), rand(pana='2027-01-01 10:00:00'))
        self.assertEqual(len(gasite), 1)
        self.assertIn('Podul nu prezintă siguranță', gasite[0]['text_sursa'])
        self.assertEqual(gasite[0]['expira'], '2027-01-31T23:59:00+02:00')

    def test_prelungirea_nu_e_noua_dar_alta_cauza_da(self):
        url = lambda **k: self.citeste(rand(**k))[0]['url']  # noqa: E731
        self.assertEqual(url(), url(pana='2027-02-28 23:59:00'))
        self.assertNotEqual(url(), url(cauza='Alunecare de teren'))

    def test_tabel_schimbat_e_eroare(self):
        with self.assertRaises(RuntimeError):
            self.citeste('<html></html>')

    def test_prima_rulare_memoreaza_apoi_ce_e_nou_trece_prin_triere(self):
        vazute = {}
        self.assertEqual(colectare.proceseaza_sursa(SURSA, self.citeste(rand()), vazute, 'azi'), [])
        noi = colectare.proceseaza_sursa(SURSA, self.citeste(rand(), rand(drum='DN7A')), vazute, 'azi')
        self.assertEqual([(e['stare'], e['url'], e.get('alerta')) for e in noi], [('nou', SURSA['url'], None)])


class Atasament(unittest.TestCase):
    def test_documentul_atasat_sta_inaintea_paginii(self):
        pagina, pdf = 'https://p.ro/proiecte/1-x.html', 'https://p.ro/inline/a.pdf'
        redactie.LEGATURI[pagina] = [('https://p.ro/formular.pdf', ''), (pdf, 'PDF')]
        self.addCleanup(redactie.LEGATURI.pop, pagina)
        fals = SimpleNamespace(citeste=lambda url: {pagina: 'doar titlul', pdf: 'suma din proiect'}[url])
        e = {'url': pagina, 'tier': 'T1', 'sursa': 'p', 'text': 'x'}
        text = redactie.text_de_lucru(fals, [{'id': 'p', 'atasament': r'/inline/.*\.pdf'}], e, 'azi')
        self.assertLess(text.index('suma din proiect'), text.index('doar titlul'))
        self.assertEqual(redactie.text_de_lucru(fals, [{'id': 'p'}], e, 'azi'), 'doar titlul')


if __name__ == '__main__':
    unittest.main()
