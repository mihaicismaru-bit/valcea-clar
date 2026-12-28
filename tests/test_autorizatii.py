import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from scripts import autorizatii, colectare, imobiliare, integreaza, redactie

SURSA = {'id': 'autorizatii', 'name': 'Primăria', 'tier': 'T1', 'whitelist': True, 'canal': 'autorizatii',
         'url': 'https://dm.primariavl.ro/dm/urbanism.nsf/v?ReadViewEntries&OutputFormat=JSON&restricttocategory=2026',
         'pagina_publica': 'https://dm.primariavl.ro/dm/urbanism.nsf/v?OpenView&restricttocategory={an}'}
DECEMBRIE = datetime(2026, 12, 3, 8, tzinfo=timezone.utc)


def rand(numar, zi, lucrare, adresa='Strada Morilor Nr. 1 Bl. - Sc. - Et. - Ap. - '):
    return {'@unid': f'{numar:032X}', 'entrydata': [
        {'@name': '$24', 'text': {'0': str(numar)}}, {'@name': 'DataC', 'datetime': {'0': f'{zi}T101010,00+02'}},
        {'@name': '$29', 'text': {'0': lucrare}}, {'@name': '$23', 'text': {'0': adresa}},
        {'@name': '$31', 'text': {'0': '12 Luni'}}]}


REGISTRU = json.dumps({'viewentry': [
    rand(12, '20261201', 'Construire HALA productie'),
    rand(11, '20261130', 'Construire imobil locuinţe colective P+3E'),
    rand(10, '20261127', 'CONSTRUIRE LOCUIN&Icirc;Ă'),
    rand(9, '20261126', 'Branșament gaze naturale pentru imobil POPESCU Ion și POPESCU Ana'),
    rand(8, '20261125', 'Branșament electric trifazat pentru ”Atelier”- POPESCU Ion'),
    rand(7, '20261124', 'REMEDIERE AVARIE REȚEA GAZE NATURALE'),
    rand(6, '20261031', 'Construire garaj'),
]})


def fisa(cine, valoare):
    return f'<p>Ca urmare a cererii adresate de : {cine} cu sediul în judeţul Vâlcea -lucrări în valoare de {valoare} lei RON.</p>'


class RegistruTests(unittest.TestCase):
    def test_numele_persoanelor_fizice_ies_iar_firmele_raman(self):
        curat = autorizatii.fara_persoane
        self.assertEqual(curat('Branșament gaze naturale pentru imobil POPESCU Ion'), 'Branșament gaze naturale pentru un imobil')
        self.assertEqual(curat('Branșament electric pentru ”Atelier”- POPESCU Ion'), 'Branșament electric pentru ”Atelier”')
        self.assertIn('VICO SRL', curat('Branșament gaze naturale pentru imobil VICO SRL'))
        self.assertIn('VICO SRL', curat('Alimentare cu energie ”Hală” - VICO SRL'))

    def test_fisa(self):
        self.assertEqual(autorizatii.citeste_fisa(fisa('S.C. ELECTRO S.R.L.', '6895822,1')),
                         {'solicitant': 'S.C. ELECTRO S.R.L.', 'valoare': 6895822.1})
        self.assertEqual(autorizatii.citeste_fisa(fisa('POPESCU ION și POPESCU ANA', '1000'))['solicitant'], 'persoană fizică')
        self.assertEqual(autorizatii.citeste_fisa(fisa('APA SRL prin POPESCU ION', '1000'))['solicitant'], 'APA SRL')

    def test_lista_lunii_trecute_doar_la_inceput_de_luna(self):
        lista = [e for e in autorizatii.elemente(REGISTRU, SURSA, DECEMBRIE) if '#lista' in e['url']]
        self.assertEqual([e['text'] for e in lista], ['Râmnicu Vâlcea: 5 autorizații de construire în noiembrie 2026'])
        text = autorizatii.completeaza(lista[0], lambda url: fisa('IONESCU DAN', '1000'))['text_sursa']
        self.assertIn('Total: 5 autorizații, dintre care 2 construcții, 2 utilități, 1 avarii', text)
        self.assertNotRegex(text, '(?i)popescu|ionescu')
        tarziu = datetime(2026, 12, 15, tzinfo=timezone.utc)
        self.assertFalse([e for e in autorizatii.elemente(REGISTRU, SURSA, tarziu) if '#lista' in e['url']])

    def test_colectorul_pastreaza_doar_lucrarile_mari_si_reia_fisele_necitite(self):
        valori = {f'{12:032X}': '200000', f'{11:032X}': '7000000'}
        cazute = {f'{11:032X}'}

        def descarca(url):
            unid = url.split('/')[-1].split('?')[0]
            if unid in cazute:
                raise OSError('timeout')
            return fisa('BLOC SRL', valori.get(unid, '1000'))

        vazute = {'autorizatii': []}
        elemente = [e for e in autorizatii.elemente(REGISTRU, SURSA, DECEMBRIE) if '#ac' in e['url']]
        self.assertEqual(len(elemente), 2)
        self.assertEqual(colectare.proceseaza_sursa(SURSA, elemente, vazute, 't', descarca), [])
        cazute.clear()
        nou, = colectare.proceseaza_sursa(SURSA, elemente, vazute, 't', descarca)
        self.assertIn('7.000.000 lei', nou['text_sursa'])
        self.assertEqual((nou['stare'], nou.get('alerta')), ('de_scris', None))
        json.dumps(nou)
        self.assertEqual(colectare.proceseaza_sursa(SURSA, elemente, vazute, 't', descarca), [])


class RelevantaTests(unittest.TestCase):
    ART = {'slug': 'autorizatii-2026', 'section': 'ADMINISTRAȚIE', 'headline': 'T', 'dek': 'D', 'paragraphs': ['P'],
           'sources': [{'name': 'P', 'url': 'https://dm.primariavl.ro/x', 'tier': 'T1'}], 'editorial_product': 'PE SCURT',
           'facebook': 'f', 'instagram': 'i', 'risc': 'serviciu', 'imobiliare': True}

    def _publica(self, relevanta):
        p = redactie.construieste_propunere(
            {'id': 'e', 'sursa': 's', 'url': 'https://dm.primariavl.ro/x', 'tier': 'T1', 'whitelist': True},
            {**self.ART, 'relevanta': relevanta}, {}, DECEMBRIE)
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / 'p').mkdir()
            (r / 'p/a.json').write_text(json.dumps(p))
            (r / 'a.json').write_text(json.dumps({'articles': [], 'current_story_ids': [], 'archive_story_ids': []}))
            with patch.multiple(integreaza, ARTICOLE=r / 'a.json', PROPUNERI=r / 'p', SOCIAL=r / 's', EVENIMENTE=r / 'e.json'):
                integreaza.integreaza(cand=DECEMBRIE)
            return json.loads((r / 'a.json').read_text()), (r / 's').exists()

    def test_fara_relevanta_apare_doar_la_imobiliare(self):
        doc, social = self._publica('niciuna')
        self.assertEqual((doc['current_story_ids'], doc['archive_story_ids'], social), ([], ['autorizatii-2026'], False))
        self.assertEqual(doc['articles'][0]['section'], imobiliare.SECTIUNE)
        self.assertEqual(len(imobiliare.articole_legate(doc['articles'])), 1)

    def test_cu_relevanta_intra_si_in_fluxul_principal(self):
        doc, social = self._publica('bani_publici')
        self.assertEqual((doc['current_story_ids'], social), (['autorizatii-2026'], True))
        self.assertEqual(doc['articles'][0]['section'], 'ADMINISTRAȚIE')
        self.assertEqual(len(imobiliare.articole_legate(doc['articles'])), 1)


if __name__ == '__main__':
    unittest.main()
