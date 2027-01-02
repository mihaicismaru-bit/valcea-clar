import json
import re
import ssl
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from scripts import colectare


PAGINA = '''<html><body>
<nav><a href="/">Acasă</a><a href="/contact">Contact</a><a href="https://facebook.com/x">FB</a></nav>
<a href="/stiri/incendiu-lapusata-817">Incendiu la o gospodărie din Lapușata</a>
<a href="/stiri/incendiu-lapusata-817#sus">duplicat cu fragment</a>
<a href="https://dm.primariavl.ro/dm/2026/hotarari.nsf/x/$FILE/383.pdf">Hotărârea 383</a>
<a href="https://alt-site.ro/stire">alt site</a>
<a href="mailto:a@b.ro">mail</a><a href="/poza.jpg">poză</a>
</body></html>'''


class CertificateTests(unittest.TestCase):
    def test_intermediarul_se_adauga_fara_sa_slabeasca_verificarea(self):
        self.assertEqual(colectare.TLS.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(colectare.TLS.check_hostname)
        nume = {v for c in colectare.TLS.get_ca_certs() for rdn in c['subject'] for _, v in rdn}
        self.assertIn('Sectigo Public Server Authentication CA DV R36', nume)


class ExtrageLinkuriTests(unittest.TestCase):
    def test_pastreaza_doar_linkurile_utile_de_pe_acelasi_site(self):
        linkuri = colectare.extrage_linkuri(PAGINA, 'https://www.primariavl.ro/')
        urls = {l['url'] for l in linkuri}
        self.assertIn('https://www.primariavl.ro/stiri/incendiu-lapusata-817', urls)
        self.assertIn('https://dm.primariavl.ro/dm/2026/hotarari.nsf/x/$FILE/383.pdf', urls)
        self.assertIn('https://www.primariavl.ro/contact', urls)
        self.assertNotIn('https://alt-site.ro/stire', urls)
        self.assertFalse(any('facebook' in u or u.endswith('.jpg') or u.startswith('mailto') for u in urls))
        self.assertNotIn('https://www.primariavl.ro/', urls)

    def test_fragmentul_nu_creeaza_duplicat_si_textul_cel_mai_lung_ramane(self):
        linkuri = colectare.extrage_linkuri(PAGINA, 'https://www.primariavl.ro/')
        stiri = [l for l in linkuri if l['url'].endswith('incendiu-lapusata-817')]
        self.assertEqual(len(stiri), 1)
        self.assertEqual(stiri[0]['text'], 'Incendiu la o gospodărie din Lapușata')

    def test_include_filtreaza_dupa_link_sau_text(self):
        linkuri = colectare.extrage_linkuri(PAGINA, 'https://www.primariavl.ro/', include=r'\$FILE/')
        self.assertEqual([l['text'] for l in linkuri], ['Hotărârea 383'])


class ProceseazaSursaTests(unittest.TestCase):
    SURSA = {'id': 'isu', 'name': 'ISU Vâlcea', 'tier': 'T1', 'whitelist': True, 'area': 'județ'}

    def test_prima_rulare_doar_memoreaza_a_doua_aduce_ce_e_nou(self):
        vazute = {}
        prima = colectare.proceseaza_sursa(self.SURSA, [{'url': 'https://a.ro/1', 'text': 'unu'}], vazute, 't0')
        self.assertEqual(prima, [])
        self.assertEqual(vazute['isu'], ['https://a.ro/1'])
        a_doua = colectare.proceseaza_sursa(
            self.SURSA, [{'url': 'https://a.ro/1', 'text': 'unu'}, {'url': 'https://a.ro/2', 'text': 'doi'}], vazute, 't1')
        self.assertEqual([e['url'] for e in a_doua], ['https://a.ro/2'])
        element = a_doua[0]
        self.assertEqual(element['stare'], 'nou')
        self.assertTrue(element['whitelist'])
        self.assertEqual(element['id'], colectare.id_element('https://a.ro/2'))


class RuleazaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.surse = self.root / 'surse.json'
        self.surse.write_text(json.dumps({'sources': [
            {'id': 'bun', 'name': 'Bun', 'url': 'https://bun.ro/', 'tier': 'T1', 'whitelist': True},
            {'id': 'cazut', 'name': 'Căzut', 'url': 'https://cazut.ro/', 'tier': 'T1', 'whitelist': True},
            {'id': 'oprit', 'name': 'Oprit', 'url': 'https://oprit.ro/', 'tier': 'T1', 'whitelist': True, 'activ': False},
        ]}), encoding='utf-8')
        self.pagini = {'https://bun.ro/': '<a href="/a">A</a>'}
        patches = [
            patch.object(colectare, 'SURSE', self.surse),
            patch.object(colectare, 'PAUZA', self.root / 'pauza'),
            patch.object(colectare, '_robots_permite', return_value=True),
            patch.object(colectare, 'descarca', side_effect=self._descarca),
            patch.object(colectare.time, 'sleep'),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def _descarca(self, url):
        if url not in self.pagini:
            raise OSError('conexiune refuzată')
        return 200, self.pagini[url]

    def test_o_sursa_cazuta_nu_opreste_restul_si_coada_creste(self):
        stare = self.root / 'stare'
        colectare.ruleaza(stare, proba=False)
        self.assertEqual(json.loads((stare / 'coada.json').read_text()), [])
        self.pagini['https://bun.ro/'] = '<a href="/a">A</a><a href="/b">Știre nouă</a>'
        colectare.ruleaza(stare, proba=False)
        coada = json.loads((stare / 'coada.json').read_text())
        self.assertEqual([e['url'] for e in coada], ['https://bun.ro/b'])
        raport = json.loads((stare / 'ultima_rulare.json').read_text())['raport']
        self.assertIn('conexiune refuzată', next(r for r in raport if r['sursa'] == 'cazut')['eroare'])
        self.assertNotIn('oprit', {r['sursa'] for r in raport})

    def test_pauza_opreste_rularea(self):
        (self.root / 'pauza').write_text('')
        stare = self.root / 'stare'
        colectare.ruleaza(stare, proba=False)
        self.assertFalse(stare.exists())

    def test_proba_nu_scrie_nimic(self):
        stare = self.root / 'stare'
        colectare.ruleaza(stare, proba=True)
        self.assertFalse(stare.exists())



class AnSiTaiereTests(unittest.TestCase):
    setUp = RuleazaTests.setUp
    _descarca = RuleazaTests._descarca

    AN = {'id': 'hcl', 'name': 'HCL', 'url': 'https://hcl.ro/{an}/', 'tier': 'T1'}

    def test_anul_din_adresa_se_schimba_singur(self):
        adrese = lambda *d: [s['url'] for s in colectare.pe_ani(self.AN, datetime(*d))]
        self.assertEqual(adrese(2026, 12, 31), ['https://hcl.ro/2026/'])
        self.assertEqual(adrese(2027, 1, 1), ['https://hcl.ro/2027/', 'https://hcl.ro/2026/'])
        self.assertEqual(adrese(2027, 3, 1), ['https://hcl.ro/2027/'])

    def test_in_ianuarie_registrul_nou_lipsa_nu_strica_sursa_iar_apoi_aduce_hotararea(self):
        self.surse.write_text(json.dumps({'sources': [self.AN]}), encoding='utf-8')
        self.pagini['https://hcl.ro/2026/'] = '<a href="/2026/h1">Hotărârea 1</a>'
        stare = self.root / 'stare'
        with patch.object(colectare, 'datetime', wraps=colectare.datetime) as ceas:
            ceas.now.return_value = datetime(2027, 1, 5, tzinfo=timezone.utc)
            colectare.ruleaza(stare, proba=False)
            raport = json.loads((stare / 'ultima_rulare.json').read_text())['raport']
            self.assertEqual([(r['sursa'], r['eroare']) for r in raport], [('hcl', '')])
            self.pagini['https://hcl.ro/2027/'] = '<a href="/2027/h1">Prima hotărâre din 2027</a>'
            colectare.ruleaza(stare, proba=False)
        coada = json.loads((stare / 'coada.json').read_text())
        self.assertEqual([e['url'] for e in coada], ['https://hcl.ro/2027/h1'])

    def test_pana_la_taie_recomandarile(self):
        html = '<h2>Oraș</h2><a href="/1">1</a><h2 class="x"> <span>Evenimente recomandate</span></h2><a href="/2">2</a>'
        self.assertNotIn('/2', colectare.taie_pagina(html, 'Evenimente recomandate'))
        self.assertEqual(colectare.taie_pagina(html, 'Altceva'), html)

    def test_butonul_primeste_titlul_din_rand(self):
        html = '''<table><tr><td>197</td><td>privind aprobarea bugetului</td><td><ul><li><a href="/h197">Vizualizare</a></li></ul></td></tr>
            <tr><td>198</td><td>privind drumul județean</td><td><a href="/h198">Descarcă PDF</a></td></tr></table>
            <article><h2><a href="/s">Știrea zilei</a></h2><p>Rezumat lung al știrii.</p><a href="/s">Citește mai mult</a></article>
            <a href="/liber">Vizualizare</a>'''
        texte = {l['url']: l['text'] for l in colectare.extrage_linkuri(html, 'https://cj.ro/')}
        self.assertEqual(texte, {'https://cj.ro/h197': '197 privind aprobarea bugetului',
                                 'https://cj.ro/h198': '198 privind drumul județean',
                                 'https://cj.ro/s': 'Știrea zilei', 'https://cj.ro/liber': 'Vizualizare'})

    def test_sursele_reale_nu_au_anul_scris_de_mana(self):
        surse = json.loads((Path(__file__).resolve().parents[1] / 'editorial' / 'surse.json').read_text(encoding='utf-8'))
        self.assertEqual([s['id'] for s in surse['sources']
                          if s.get('activ', True) and re.search(r'20[2-3]\d', s['url'])], [])


class AnuntCurentTests(unittest.TestCase):
    PAGINA = """<a href='pag_contact.php'>Contact</a><p><a class='link44' id='treizeci'> Anunt public </a></h3>
<font id='data_anunt'>18 Decembrie 2026</font><font id='vizit_anunt'> Nr vizite: 61 </td></table></p>
<p style='x'> Privind rezultatul campaniei de depunere a proiectelor</p>
<a href='read_nou.php?ID=314' class='link44' id='151'><font size='2'> mai mult...</font></a>
<a href='index.php?pag=2'>2</a>"""

    def test_titlul_de_deasupra_ajunge_la_link(self):
        self.assertEqual(colectare.anunt_curent(self.PAGINA, 'https://daesti.ro/'), [{
            'url': 'https://daesti.ro/read_nou.php?ID=314',
            'text': 'Anunt public · 18 Decembrie 2026 · Privind rezultatul campaniei de depunere a proiectelor'}])

    def test_fara_anunt_nu_inventeaza(self):
        self.assertEqual(colectare.anunt_curent("<a href='pag_contact.php'>Contact</a>", 'https://daesti.ro/'), [])


class TestAmorsare(unittest.TestCase):
    def test_alege_titluri_lungi_nedublate(self):

        sursa = {'id': 's', 'name': 'S', 'tier': 1, 'area': 'x'}
        linkuri = [{'url': 'https://a.ro/contact', 'text': 'Contact'},
                   {'url': 'https://a.ro/1', 'text': 'Întrerupere de apă marți în cartierul Ostroveni'},
                   {'url': 'https://a.ro/2', 'text': 'Hotărârea consiliului privind bugetul pe 2027'},
                   {'url': 'https://a.ro/3', 'text': 'Avertizare de ceață pentru județul Vâlcea'}]
        deja = {colectare.id_element('https://a.ro/2')}
        alese = colectare.amorseaza(sursa, linkuri, deja, 't', 2)
        self.assertEqual([e['url'] for e in alese], ['https://a.ro/1', 'https://a.ro/3'])
        self.assertTrue(all(e['amorsare'] and e['stare'] == 'nou' for e in alese))


if __name__ == '__main__':
    unittest.main()
