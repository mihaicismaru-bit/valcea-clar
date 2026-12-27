import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import cautare  # noqa: E402
import colectare  # noqa: E402
import redactie  # noqa: E402

ACUM = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
SURSE = [
    {'id': 'cj', 'name': 'CJ Vâlcea', 'url': 'https://www.cjvalcea.ro/la-zi', 'tier': 'T1'},
    {'id': 'ziar', 'name': 'Ziarul', 'url': 'https://ziar.ro/', 'tier': 'T2'},
]


def raspuns(urluri, text='gata', stop='end_turn', cautari=1):
    rez = [NS(type='web_search_result', url=u, title=t, page_age=v) for u, t, v in urluri]
    return NS(stop_reason=stop, usage=NS(input_tokens=1000, output_tokens=100, cache_read_input_tokens=0,
                                         cache_creation_input_tokens=0,
                                         server_tool_use=NS(web_search_requests=cautari)),
              content=[NS(type='web_search_tool_result', content=rez), NS(type='text', text=text)])


class Client:
    def __init__(self, *raspunsuri):
        self.coada, self.apeluri = list(raspunsuri), []
        self.messages = NS(create=self._create)

    def _create(self, **kw):
        self.apeluri.append(kw)
        return self.coada.pop(0)


class CautareTests(unittest.TestCase):
    def setUp(self):
        self.cost = redactie.Cost(None)

    def test_sursa_de_baza_accepta_doar_pagini_oficiale_vazute_la_cautare(self):
        bun = 'https://www.cjvalcea.ro/comunicat-pod'
        client = Client(raspuns([(bun, 'Pod', ''), ('https://ziar.ro/pod', 'Pod', ''),
                                 ('https://www.cjvalcea.ro/', 'CJ', '')],
                                f'SURSA: {bun}\nSURSA: https://ziar.ro/pod\nSURSA: https://www.cjvalcea.ro/\n'
                                'SURSA: https://inventat.gov.ro/x'))
        self.assertEqual(cautare.sursa_de_baza(client, self.cost, SURSE, 'Pod', '', '22.12.2026'), [bun])
        self.assertGreater(self.cost.rulare, cautare.USD_PE_CAUTARE)

    def test_sursa_de_baza_poate_fi_un_document_adunat_deja(self):
        hcl = 'https://dm.primariavl.ro/dm/2026/hotarari.nsf/A/$File/HCL%20481.pdf'
        coada = [{'url': hcl, 'text': 'HCL 481 privind acoperirea pierderilor CET', 'tier': 'T1', 'stare': 'respins'},
                 {'url': 'https://ziar.ro/x', 'text': 'Pistă', 'tier': 'T2'}]
        client = Client(raspuns([], f'SURSA: {hcl}\nSURSA: https://ziar.ro/x', cautari=0))
        documente = cautare.documente_oficiale(coada)
        self.assertEqual(cautare.sursa_de_baza(client, self.cost, SURSE, 'CET', '', '22.12.2026', documente), [hcl])
        self.assertIn('HCL 481', client.apeluri[0]['messages'][0]['content'])

    def test_oficial(self):
        t1, t2 = cautare.gazde_surse(SURSE)
        for url in ('https://vl.prefectura.mai.gov.ro/a', 'https://agerpres.ro/comunicate/2026/x',
                    'https://vl.politiaromana.ro/ro/stiri/x', 'https://primariabrezoi.ro/anunt'):
            self.assertTrue(cautare.e_oficial(url, t1, t2), url)
        for url in ('https://agerpres.ro/social/x', 'https://ziar.ro/x', 'https://falsgov.ro/x', 'https://gov.ro/'):
            self.assertFalse(cautare.e_oficial(url, t1, t2), url)

    def test_reia_dupa_pause_turn(self):
        client = Client(raspuns([], stop='pause_turn'), raspuns([('https://a.ro/1', 'A', '')]))
        rezultate, _ = cautare.cauta(client, self.cost, 'x', 3)
        self.assertEqual([r['url'] for r in rezultate], ['https://a.ro/1'])
        self.assertEqual(client.apeluri[1]['messages'][-1]['role'], 'assistant')

    def test_descoperirea_ia_doar_stiri_proaspete_si_necunoscute(self):
        client = Client(raspuns([
            ('https://www.cjvalcea.ro/nou', 'Drum nou', '3 hours ago'),
            ('https://altziar.ro/2026/12/21/stire', 'Știre', ''),
            ('https://altziar.ro/veche', 'Veche', 'October 3, 2026'),
            ('https://altziar.ro/fara-data', 'Fără dată', ''),
            ('https://altziar.ro/stiuta', 'Știută', '1 day ago'),
        ]))
        noi = cautare.descopera(client, self.cost, SURSE, {'https://altziar.ro/stiuta'}, ACUM, lambda u: u)
        self.assertEqual([(e['url'], e['tier']) for e in noi],
                         [('https://www.cjvalcea.ro/nou', 'T1'), ('https://altziar.ro/2026/12/21/stire', 'T2')])
        self.assertTrue(all(e['stare'] == 'nou' and not e['whitelist'] for e in noi))

    def _text(self, pagini, gasite):
        def descarca(url):
            if pagini.get(url) is None:
                raise redactie.SursaBlocata('robots')
            return pagini[url]
        e = {'url': 'https://ziar.ro/x', 'sursa': 'ziar', 'sursa_nume': 'Ziarul', 'tier': 'T2', 'text': 'Titlu'}
        with patch.object(redactie, 'descarca_sursa', descarca), \
                patch.object(cautare, 'sursa_de_baza', return_value=gasite):
            return redactie.text_de_lucru(redactie.Redactie(None, self.cost), SURSE, e, '22.12.2026'), e

    def test_articolul_se_scrie_din_sursa_de_baza(self):
        of = 'https://www.cjvalcea.ro/c'
        text, e = self._text({'https://ziar.ro/x': 'pista ' * 60, of: 'comunicat ' * 60}, [of])
        self.assertIn('SURSA DE BAZĂ', text)
        self.assertNotIn('pista pista', text)  # textul ziarului nu ajunge la redactor
        self.assertEqual(e['baza_citita'], [of])

    def test_ziar_blocat_dar_comunicat_citibil(self):
        of = 'https://www.cjvalcea.ro/c'
        text, _ = self._text({of: 'comunicat ' * 60}, [of])
        self.assertIn('comunicat', text)
        with self.assertRaises(redactie.SursaBlocata):
            self._text({}, [of])

    def test_robots_si_codarea_paginii(self):
        with patch.object(redactie, '_robots_permite', return_value=False), self.assertRaises(redactie.SursaInterzisa):
            redactie.descarca_sursa('https://a.ro/x')
        pagina = '<meta http-equiv=Content-Type content="text/html; charset=windows-1250">HOTĂRÂREA'.encode('cp1250')
        self.assertIn('HOTĂRÂREA', pagina.decode(redactie.charset_din_pagina(pagina)))
        self.assertEqual(redactie.charset_din_pagina(b'<p>x'), 'utf-8')

    def test_fara_sursa_de_baza_nu_se_scrie(self):
        with self.assertRaises(redactie.FaraSursaOficiala):
            self._text({'https://ziar.ro/x': 'pista ' * 60}, [])


class SurseTests(unittest.TestCase):
    def test_domino(self):
        corp = json.dumps({'viewentry': [
            {'entrydata': [{'@name': 'TitluText', 'text': {'0': 'HCL 481  privind CET'}},
                           {'@name': 'Btn', 'text': {'0': "<a onclick=\"window.open('/dm/2026/hotarari.nsf/ABC/$File/HCL 481.pdf')\">"}}]},
            {'entrydata': [{'@name': 'TitluText', 'text': {'0': 'Fără document'}}]},
        ]})
        self.assertEqual(colectare.linkuri_domino(corp, 'https://dm.primariavl.ro/dm/2026/x'), [
            {'url': 'https://dm.primariavl.ro/dm/2026/hotarari.nsf/ABC/$File/HCL%20481.pdf', 'text': 'HCL 481 privind CET'}])

    def test_filtrul_radio_oltenia_lasa_doar_valcea(self):
        surse = json.loads((ROOT / 'editorial' / 'surse.json').read_text(encoding='utf-8'))['sources']
        radio = next(s for s in surse if s['id'] == 'radio-oltenia')
        html = ('<a href="/2026/12/craiova-targ">Târgul de Crăciun din Craiova</a>'
                '<a href="/2026/12/accident-dn7">Accident în Vâlcea, pe DN7</a>')
        linkuri = colectare.extrage_linkuri(html, radio['url'], radio['include'])
        self.assertEqual([x['text'] for x in linkuri], ['Accident în Vâlcea, pe DN7'])

    def test_id_urile_surselor_sunt_unice(self):
        surse = json.loads((ROOT / 'editorial' / 'surse.json').read_text(encoding='utf-8'))['sources']
        self.assertEqual(len({s['id'] for s in surse}), len(surse))



class LegaturiTests(unittest.TestCase):
    def test_doar_paginile_oficiale_din_articol(self):
        surse = [{'id': 'isu', 'url': 'https://isuvl.igsu.ro/stiri', 'tier': 'T1'},
                 {'id': 'ziar', 'url': 'https://ziar.ro/', 'tier': 'T2'}]
        gasite = cautare.legaturi_oficiale([('https://isuvl.igsu.ro/comunicat/1#sus', 'comunicatul'), ('https://isuvl.igsu.ro/', 'ISU'),
                                            ('https://ziar.ro/alt', 'x'), ('mailto:a@b.ro', 'y')], surse)
        self.assertEqual(gasite, [{'url': 'https://isuvl.igsu.ro/comunicat/1', 'text': '[link din articol] comunicatul'}])


if __name__ == '__main__':
    unittest.main()
