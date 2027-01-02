import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import cautare, redactie, viral

ACUM = datetime(2027, 1, 2, 8, 0, tzinfo=timezone.utc)
RSS = '''<?xml version="1.0"?><rss xmlns:ht="https://trends.google.com/trending/rss"><channel><title>Canal</title>
<item><title>Rovinieta &amp; taxele</title><link>https://ziar.ro/1</link><pubDate>Sat, 02 Jan 2027 06:00:00 +0000</pubDate><ht:approx_traffic>2000+</ht:approx_traffic></item>
<item><title>Veche</title><link>https://ziar.ro/2</link><pubDate>Thu, 31 Dec 2026 06:00:00 +0000</pubDate></item></channel></rss>'''


def titlu(sursa, fel='national', url=None):
    return {'titlu': 'x', 'url': url or f'https://{sursa}.ro/a', 'sursa': sursa, 'fel': fel, 'trafic': ''}


def nota(titluri, **schimbari):
    return {'subiect': 'Scumpire', 'titluri': titluri, 'folos': 5, 'apropiere': 5, 'emotie': 3, 'de_povestit': 4, 'unghi': 'plătim mai mult',
            'sursa_oficiala': 'ANRE', 'deja_acoperit': False, 'nepotrivit': False, 'motiv': 'bani', **schimbari}


class ViralTests(unittest.TestCase):
    def test_fluxul_pastreaza_doar_titlurile_proaspete(self):
        a, = viral.citeste_flux(RSS, {'id': 'z', 'fel': 'cautari'}, ACUM)
        self.assertEqual((a['titlu'], a['url'], a['trafic']), ('Rovinieta & taxele', 'https://ziar.ro/1', '2000+'))

    def test_atom_si_rdf(self):
        atom = '<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>A</title><link href="https://a.ro/1"/><updated>2027-01-02T07:00:00Z</updated></entry></feed>'
        self.assertEqual(viral.citeste_flux(atom, {'id': 'a', 'fel': 'national'}, ACUM)[0]['url'], 'https://a.ro/1')

    def test_maximul_e_100(self):
        toate = [titlu(str(i)) for i in range(9)] + [titlu('trends', 'cautari')]
        self.assertEqual(viral.scor({k: 5 for k in viral.PONDERI}, toate)[0], 100)

    def test_clasamentul_lasa_afara_nepotrivitele_si_cele_fara_presa(self):
        titluri = [titlu('bbc', 'mondial'), titlu('digi'), titlu('trends', 'cautari')]
        r = viral.claseaza({'subiecte': [nota([0, 1, 1, 99]), nota([2]), nota([1], nepotrivit=True), nota([1], deja_acoperit=True)]}, titluri)
        self.assertEqual([s['url'] for s in r], ['https://digi.ro/a'])

    def _ruleaza(self, activ):
        with tempfile.TemporaryDirectory() as d:
            stare = Path(d)
            (stare / 'config.json').write_text(json.dumps({'activ': activ, 'prag': 65, 'max_pe_zi': 1, 'surse': []}))
            raspuns = {'subiecte': [nota([0]), nota([1], subiect='Alta')]}
            client = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: SimpleNamespace(
                stop_reason='end_turn', usage=SimpleNamespace(input_tokens=1, output_tokens=1),
                content=[SimpleNamespace(type='text', text=json.dumps(raspuns))])))
            with patch.object(viral, 'CONFIG', stare / 'config.json'), patch.object(redactie, 'PAUZA', stare / 'pauza'), \
                    patch.object(viral, 'aduna', return_value=([titlu('a'), titlu('b')], [])):
                viral.ruleaza(stare, client)
                viral.ruleaza(stare, client)
            return json.loads((stare / 'coada.json').read_text())

    def test_oprit_nu_pune_nimic_in_coada(self):
        self.assertEqual(self._ruleaza(False), [])

    def test_pornit_respecta_limita_pe_zi_si_intra_ca_presa(self):
        e, = self._ruleaza(True)
        self.assertEqual((e['tier'], e['stare'], e['sursa']), ('T2', 'de_scris', 'viral'))

    def test_ziarul_care_nu_raspunde_nu_opreste_cautarea_sursei_oficiale(self):
        e = {'url': 'https://ziar.ro/1', 'text': 'Scumpire', 'tier': 'T2', 'sursa': 'viral', 'viral': {'sursa_oficiala': 'ANRE'}}
        oficial = 'Textul oficial al ordinului. ' * 20

        def citeste(url):
            if 'ziar.ro' in url:
                raise OSError('429')
            return oficial
        red = SimpleNamespace(citeste=citeste, client=None, cost=None)
        with patch.object(redactie.cautare, 'sursa_de_baza', return_value=['https://anre.ro/ordin']) as cauta:
            self.assertIn(oficial.strip(), redactie.text_de_lucru(red, [], e, 'azi'))
        self.assertEqual(cauta.call_args.args[-1], 'ANRE')
        with self.assertRaises(OSError):
            redactie.text_de_lucru(red, [], {**e, 'viral': None, 'sursa': 'ziar'}, 'azi')

    def test_articolul_din_scanare_iese_ca_ciorna(self):
        for viralul in ({'scor': 80}, None):
            p = {'articol': {'id': 'x', 'headline': 'T'}, 'redactie': {'viral': viralul}}
            with patch.object(redactie, '_git', return_value='main'), patch.object(redactie, 'scrie_json'), \
                    patch.object(redactie, 'corp_pr', return_value=''), patch.dict('os.environ', {'GITHUB_REPOSITORY': 'a/b'}), \
                    patch.object(redactie.subprocess, 'run', return_value=SimpleNamespace(stdout='https://x/1')) as run:
                redactie.deschide_pr(p)
            self.assertEqual('draft=true' in run.call_args_list[0].args[0], bool(viralul))

    def test_surse_oficiale_internationale(self):
        self.assertTrue(cautare.e_oficial('https://www.centcom.mil/MEDIA/PRESS-RELEASES/1', set(), set()))
        self.assertFalse(cautare.e_oficial('https://www.bbc.com/news/1', set(), set()))

    def test_configuratia_reala(self):
        c = json.loads(viral.CONFIG.read_text(encoding='utf-8'))
        self.assertEqual(len({s['id'] for s in c['surse']}), len(c['surse']))
        self.assertTrue(all(s['fel'] in ('national', 'mondial', 'cautari') for s in c['surse']))


if __name__ == '__main__':
    unittest.main()
