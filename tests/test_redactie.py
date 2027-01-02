import io
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import integreaza, redactie


def _raspuns(data, stop='end_turn', intrare=1000, iesire=200):
    return SimpleNamespace(
        stop_reason=stop,
        content=[SimpleNamespace(type='thinking', thinking=''), SimpleNamespace(type='text', text=json.dumps(data))],
        usage=SimpleNamespace(input_tokens=intrare, output_tokens=iesire,
                              cache_creation_input_tokens=0, cache_read_input_tokens=0),
    )


ARTICOL = {
    'publica': True, 'motiv_nepublicare': '', 'slug': 'Horezu: apă oprită luni',
    'section': 'UTIL', 'editorial_product': 'PE SCURT',
    'headline': 'Horezu: apa se oprește luni între 9:00 și 14:00',
    'dek': 'Apavil anunță lucrări la rețea.', 'paragraphs': ['Paragraf unu.', ' ', 'Paragraf doi.'],
    'sources': [{'name': 'Apavil — anunțul din 10 decembrie', 'url': 'https://apavil.ro/?p=1', 'tier': 'T1'}],
    'risc': 'serviciu', 'facebook': 'Apa se oprește luni la Horezu.', 'instagram': 'Apa se oprește. #horezu',
}
VERIFICARE = {'ok': True, 'probleme': [], 'recomandare': 'publica', 'motiv': 'Totul corespunde sursei.'}


class ClientFals:
    """Imită clientul Anthropic: Haiku pentru triere, Sonnet (beta) pentru scriere și verificare."""

    def __init__(self, triere, scriere, verificare):
        self.apeluri = []
        fals = self

        class _Messages:
            def create(self_inner, **kw):
                fals.apeluri.append(kw)
                return _raspuns(triere(kw))

        class _Beta:
            class messages:  # noqa: N801
                @staticmethod
                def create(**kw):
                    fals.apeluri.append(kw)
                    rol = kw['system'][1]['text']
                    return _raspuns(scriere if rol.startswith('Ești redactor') else verificare)

        self.messages = _Messages()
        self.beta = _Beta()


class RedactieTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.stare = self.root / 'stare'
        self.stare.mkdir()
        coada = [
            {'id': 'a1', 'sursa': 'apavil', 'sursa_nume': 'Apavil', 'url': 'https://apavil.ro/?p=1',
             'text': 'Întrerupere apă Horezu', 'tier': 'T1', 'whitelist': True, 'zona': 'județ',
             'gasit': '2026-12-10T10:00:00+00:00', 'stare': 'nou'},
            {'id': 'b2', 'sursa': 'apavil', 'sursa_nume': 'Apavil', 'url': 'https://apavil.ro/contact',
             'text': 'Contact', 'tier': 'T1', 'whitelist': True, 'zona': 'județ',
             'gasit': '2026-12-10T10:00:00+00:00', 'stare': 'nou'},
        ]
        (self.stare / 'coada.json').write_text(json.dumps(coada), encoding='utf-8')
        self.propuneri = self.root / 'propuneri'
        for p in (patch.object(redactie, 'PROPUNERI', self.propuneri),
                  patch.object(redactie, 'PAUZA', self.root / 'pauza'),
                  patch.object(redactie, 'descarca_sursa', return_value='Apavil anunță oprirea apei. ' * 20)):
            p.start()
            self.addCleanup(p.stop)

    @staticmethod
    def _triere(kw):
        return {'elemente': [
            {'id': 'a1', 'e_stire': True, 'din_valcea': True, 'risc': 'serviciu', 'prioritate': '1', 'motiv': 'apă'},
            {'id': 'b2', 'e_stire': False, 'din_valcea': True, 'risc': 'altul', 'prioritate': '3', 'motiv': 'meniu'},
        ]}

    def test_flux_complet_produce_o_propunere_si_respinge_meniul(self):
        client = ClientFals(self._triere, ARTICOL, VERIFICARE)
        redactie.ruleaza(self.stare, fara_pr=True, client=client)
        coada = {e['id']: e for e in json.loads((self.stare / 'coada.json').read_text())}
        self.assertEqual(coada['a1']['stare'], 'propus')
        self.assertEqual(coada['b2']['stare'], 'respins')
        fisiere = list(self.propuneri.glob('*.json'))
        self.assertEqual(len(fisiere), 1)
        p = json.loads(fisiere[0].read_text())
        self.assertTrue(p['articol']['id'].startswith('horezu-apa-oprita-luni'))
        self.assertEqual(p['articol']['paragraphs'], ['Paragraf unu.', 'Paragraf doi.'])
        self.assertEqual(p['redactie']['verificare']['recomandare'], 'publica')
        cost = json.loads((self.stare / 'cost.json').read_text())
        self.assertGreater(sum(cost.values()), 0)
        # ghidul de stil e primul bloc de sistem și e marcat pentru cache
        apeluri = [a for a in client.apeluri if 'system' in a]
        self.assertIn('cache_control', apeluri[0]['system'][0])
        self.assertEqual(apeluri[1]['model'], redactie.MODEL_SCRIERE)
        self.assertEqual(apeluri[1]['fallbacks'], 'default')

    def test_angajarile_dintr_o_comuna_limitata_ies_cel_mult_o_data_la_30_de_zile(self):
        root = self.root / 'repo'
        (root / 'content').mkdir(parents=True)
        (root / 'content' / 'articles.json').write_text(json.dumps({'articles': [
            {'section': 'LOCURI DE MUNCĂ', 'headline': 'Bărbătești: concurs pentru un șofer',
             'published': '2026-12-29T11:59:50+02:00'}]}), encoding='utf-8')
        surse = [{'id': 'comuna-barbatesti', 'area': 'Bărbătești', 'angajari_la_zile': 30}]
        post = {'section': 'LOCURI DE MUNCĂ', 'headline': 'Bărbătești: post de contabil'}
        element = {'sursa': 'comuna-barbatesti', 'triere': {'prioritate': '2'}}
        ianuarie = datetime(2027, 1, 15, tzinfo=timezone.utc)
        with patch.object(redactie, 'ROOT', root):
            prea_des = lambda a=post, e=element, cand=ianuarie, p=(): redactie.angajare_prea_deasa(a, e, surse, cand, p)
            self.assertIn('2026-12-29', prea_des())
            # același post, găsit pe alt site
            self.assertTrue(prea_des(e={'sursa': 'posturi', 'triere': {'prioritate': '3'}}))
            # trec: ce e urgent, alt subiect, lista pe județ, altă comună, după 30 de zile
            self.assertIsNone(prea_des(e={**element, 'triere': {'prioritate': '1'}}))
            self.assertIsNone(prea_des(a={**post, 'section': 'UTIL'}))
            for titlu in ('15 locuri de muncă la stat, în Vâlcea', 'Runcu: trei posturi'):
                self.assertIsNone(prea_des(a={**post, 'headline': titlu}, e={'sursa': 'posturi'}))
            februarie = datetime(2027, 2, 1, tzinfo=timezone.utc)
            self.assertIsNone(prea_des(cand=februarie))
            # al doilea din aceeași rulare
            self.assertTrue(prea_des(cand=februarie, p=['Bărbătești: post de paznic']))

    def test_limita_angajarilor_se_aplica_in_flux(self):
        articol = dict(ARTICOL, section='LOCURI DE MUNCĂ', headline='Horezu: post de contabil')
        surse = self.root / 'surse.json'
        surse.write_text(json.dumps({'sources': [
            {'id': 'apavil', 'name': 'Apavil', 'url': 'https://apavil.ro/', 'tier': 'T1', 'area': 'Horezu',
             'angajari_la_zile': 30}]}), encoding='utf-8')

        def triere(kw):
            return {'elemente': [{'id': i, 'e_stire': True, 'din_valcea': True, 'risc': 'serviciu',
                                  'prioritate': '2', 'motiv': ''} for i in ('a1', 'b2')]}
        with patch.object(redactie, 'SURSE', surse):
            redactie.ruleaza(self.stare, fara_pr=True, client=ClientFals(triere, articol, VERIFICARE))
        coada = {e['id']: e for e in json.loads((self.stare / 'coada.json').read_text())}
        self.assertEqual([coada['a1']['stare'], coada['b2']['stare']], ['propus', 'respins'])
        self.assertIn('deja propus', coada['b2']['motiv'])

    def test_subiectul_din_scanare_nu_ia_locul_stirii_locale(self):
        coada = json.loads((self.stare / 'coada.json').read_text())
        triere = {'e_stire': True, 'din_valcea': True, 'risc': 'altul', 'fapt_divers': False, 'imagine_politica': False,
                  'prioritate': '1', 'motiv': ''}
        for i in '12':
            coada.append({**coada[0], 'id': f'v{i}', 'url': f'https://gov.ro/{i}', 'sursa': 'viral', 'stare': 'de_scris',
                          'viral': {'scor': 80, 'unghi': 'unghi', 'sursa_oficiala': 'x'}, 'triere': triere})
        (self.stare / 'coada.json').write_text(json.dumps(coada))
        slug = iter('abc')
        client = ClientFals(self._triere, ARTICOL, VERIFICARE)
        with patch.object(redactie, 'MAX_ARTICOLE_PE_RULARE', 1), \
                patch.object(redactie, 'slugifica', side_effect=lambda *a: f'articol-{next(slug)}'):
            redactie.ruleaza(self.stare, fara_pr=True, client=client)
        stari = {e['id']: e['stare'] for e in json.loads((self.stare / 'coada.json').read_text())}
        self.assertEqual(stari, {'a1': 'propus', 'b2': 'respins', 'v1': 'propus', 'v2': 'de_scris'})

    def test_verificarea_care_respinge_nu_creeaza_propunere(self):
        client = ClientFals(self._triere, ARTICOL, dict(VERIFICARE, ok=False, recomandare='respinge', motiv='ora greșită'))
        redactie.ruleaza(self.stare, fara_pr=True, client=client)
        coada = {e['id']: e for e in json.loads((self.stare / 'coada.json').read_text())}
        self.assertEqual(coada['a1']['stare'], 'respins')
        self.assertEqual(coada['a1']['motiv'], 'ora greșită')
        self.assertFalse(self.propuneri.exists())

    def test_plafonul_atins_opreste_apelurile(self):
        luna = datetime.now(timezone.utc).strftime('%Y-%m')
        (self.stare / 'cost.json').write_text(json.dumps({luna: 99.0}))
        client = ClientFals(self._triere, ARTICOL, VERIFICARE)
        redactie.ruleaza(self.stare, fara_pr=True, client=client)
        self.assertEqual(client.apeluri, [])

    def test_refuzul_modelului_devine_eroare_nu_cadere(self):
        client = ClientFals(self._triere, ARTICOL, VERIFICARE)
        original = client.beta.messages.create
        client.beta.messages.create = lambda **kw: _raspuns({}, stop='refusal')
        redactie.ruleaza(self.stare, fara_pr=True, client=client)
        coada = {e['id']: e for e in json.loads((self.stare / 'coada.json').read_text())}
        self.assertEqual(coada['a1']['stare'], 'eroare')
        self.assertIn('refuzat', coada['a1']['motiv'])
        client.beta.messages.create = original

    def test_verificarea_antirobot_amana_articolul_nu_il_pierde(self):
        blocat = 'Un moment, vă rog…\nLoader\nVă rugăm să așteptați până când cererea dvs. este verificată'
        triere = {'elemente': [{'id': 'a1', 'e_stire': True, 'din_valcea': True, 'risc': 'serviciu',
                                'prioritate': '1', 'motiv': ''}]}
        client = ClientFals(lambda kw: triere, ARTICOL, VERIFICARE)
        with patch.object(redactie, 'descarca_sursa', return_value=blocat):
            redactie.ruleaza(self.stare, True, client)
            coada = json.loads((self.stare / 'coada.json').read_text(encoding='utf-8'))
            self.assertEqual((coada[0]['stare'], coada[0]['incercari_blocate']), ('de_scris', 1))
            for _ in range(redactie.MAX_INCERCARI_BLOCATE):
                redactie.ruleaza(self.stare, True, client)
        coada = json.loads((self.stare / 'coada.json').read_text(encoding='utf-8'))
        self.assertEqual(coada[0]['stare'], 'eroare')

    def test_primele_pagini_dintr_un_pdf_scanat(self):
        try:
            from pypdf import PdfReader, PdfWriter
        except ImportError:
            self.skipTest('pypdf nu e instalat')
        w = PdfWriter()
        for _ in range(15):
            w.add_blank_page(200, 200)
        b = io.BytesIO()
        w.write(b)
        self.assertTrue(redactie.e_scanat(redactie.pdf_in_text(b.getvalue())))
        mic, total = redactie.primele_pagini(b.getvalue(), 12)
        self.assertEqual((len(PdfReader(io.BytesIO(mic)).pages), total), (12, 15))

    def test_hotararea_scanata_e_citita_din_imagine_si_reluata_o_data(self):
        self.assertFalse(redactie.e_scanat('[pagina 1]\n' + 'text ' * 100))
        self.assertFalse(redactie.e_scanat('pagină html scurtă'))
        gol = '\n\n'.join(f'[pagina {i}]\n' for i in range(1, 16))
        self.assertTrue(redactie.e_scanat(gol))
        coada = [{'id': f'h{i}', 'sursa': 'cj', 'sursa_nume': 'CJ', 'url': f'https://cj.ro/hot{i}.pdf',
                  'text': f'Hotărârea {i}', 'tier': 'T1', 'whitelist': True, 'zona': 'județ',
                  'gasit': datetime.now(timezone.utc).isoformat(), 'stare': 'eroare',
                  'motiv': 'RuntimeError: sursa are prea puțin text (37 caractere)',
                  'triere': {'prioritate': '2', 'fapt_divers': False, 'imagine_politica': False}} for i in range(4)]
        (self.stare / 'coada.json').write_text(json.dumps(coada), encoding='utf-8')
        client = ClientFals(self._triere, None, None)
        transcrieri = []

        def create(**kw):
            if isinstance(kw['messages'][0]['content'], list):
                transcrieri.append(kw)
                return SimpleNamespace(stop_reason='end_turn', usage=_raspuns({}).usage,
                                       content=[SimpleNamespace(type='text', text='Taxa este 50 de lei. ' * 30)])
            self.assertIn('Taxa este 50 de lei', kw['messages'][0]['content'])
            self.assertIn('transcris doar parțial', kw['messages'][0]['content'])
            return _raspuns(dict(ARTICOL, publica=False, motiv_nepublicare='nu e știre'))
        client.beta.messages.create = create
        scanate = {e['url']: b'%PDF-' for e in coada}
        with patch.object(redactie, 'descarca_sursa', return_value=gol), patch.object(redactie, 'SCANATE', scanate), \
                patch.object(redactie, 'primele_pagini', return_value=(b'%PDF-', 15)):
            redactie.ruleaza(self.stare, fara_pr=True, client=client)
        dupa = json.loads((self.stare / 'coada.json').read_text())
        self.assertEqual(len(transcrieri), redactie.MAX_SCANATE_PE_RULARE)
        self.assertEqual([e['stare'] for e in dupa], ['respins'] * 3 + ['de_scris'])
        self.assertTrue(all(e['reluat_scanat'] for e in dupa))

    def test_subiect_deja_publicat_e_respins_ca_dublura(self):
        client = ClientFals(self._triere, ARTICOL, VERIFICARE)
        with patch.object(redactie, 'iduri_ocupate', return_value={f'horezu-apa-oprita-luni-{redactie.acum_utc().year}'}):
            redactie.ruleaza(self.stare, fara_pr=True, client=client)
        coada = {e['id']: e for e in json.loads((self.stare / 'coada.json').read_text())}
        self.assertEqual(coada['a1']['stare'], 'respins')
        self.assertIn('dublură', coada['a1']['motiv'])
        self.assertFalse(self.propuneri.exists())

    def _secvential(self, triere, raspunsuri, titlu=None):
        """Client care dă răspunsurile Sonnet în ordine; titlu = răspunsul la verificarea titlului."""
        client = ClientFals(triere, None, None)
        coada = iter(raspunsuri)

        def create(**kw):
            client.apeluri.append(kw)
            if kw['system'][1]['text'] == redactie.ROL_TITLU:
                return _raspuns(titlu or {'ok': True, 'problema': '', 'titlu': ''})
            return _raspuns(next(coada))
        client.beta.messages.create = create
        return client

    def _propunere(self):
        return json.loads(next(self.propuneri.glob('*.json')).read_text())

    def test_problemele_gasite_se_corecteaza_o_data(self):
        cu_probleme = dict(VERIFICARE, ok=False, recomandare='redactor',
                           probleme=[{'fragment': 'x', 'problema': 'fără autor', 'fel': 'atribuire'}])
        corectat = dict(ARTICOL, headline='Horezu: apa se oprește luni, spune Apavil', slug='alt-slug')
        client = self._secvential(self._triere, [ARTICOL, cu_probleme, corectat, VERIFICARE])
        redactie.ruleaza(self.stare, fara_pr=True, client=client)
        p = self._propunere()
        self.assertEqual(p['articol']['headline'], corectat['headline'])
        self.assertTrue(p['articol']['id'].startswith('horezu-apa-oprita-luni'))
        self.assertEqual((p['redactie']['verificare']['ok'], p['redactie']['probleme_prima_ciorna']), (True, 1))

    def test_observatia_fara_schimbare_nu_cere_corectura(self):
        verificare = dict(VERIFICARE, probleme=[
            {'fragment': 'x', 'problema': 'fidel, nu e o problemă', 'fel': 'stil', 'cere_schimbare': False}])
        client = self._secvential(self._triere, [ARTICOL, verificare])
        redactie.ruleaza(self.stare, fara_pr=True, client=client)
        self.assertEqual(self._propunere()['redactie']['verificare']['probleme'], [])

    def test_corectura_mai_slaba_nu_inlocuieste_ciorna(self):
        o_problema = {'fragment': 'x', 'problema': 'y', 'fel': 'stil'}
        prima = dict(VERIFICARE, ok=False, recomandare='redactor', probleme=[o_problema])
        a_doua = dict(prima, probleme=[dict(o_problema, fel='fapt')])
        client = self._secvential(self._triere, [ARTICOL, prima, dict(ARTICOL, headline='Altceva'), a_doua])
        redactie.ruleaza(self.stare, fara_pr=True, client=client)
        self.assertEqual(self._propunere()['articol']['headline'], ARTICOL['headline'])

    def test_titlul_gresit_e_corectat_separat(self):
        nou = 'Horezu: apa se oprește luni, între 9:00 și 14:00, pe unele străzi'
        client = self._secvential(self._triere, [ARTICOL, VERIFICARE],
                                  {'ok': False, 'problema': 'nu e tot orașul', 'titlu': nou})
        redactie.ruleaza(self.stare, fara_pr=True, client=client)
        p = self._propunere()
        self.assertEqual(p['articol']['headline'], nou)
        self.assertEqual(p['redactie']['titlu'],
                         {'initial': ARTICOL['headline'], 'propus': nou, 'problema': 'nu e tot orașul', 'schimbat': True})
        corp = redactie.corp_pr(p)
        self.assertIn('Titlu corectat automat', corp)
        self.assertIn(ARTICOL['headline'], corp)

    def test_titlul_cu_cifre_straine_sau_prea_lung_nu_intra(self):
        for nou in ('Horezu: apa se oprește luni între 9:00 și 18:00', 'Horezu: apa se oprește luni ' + 'x' * 80,
                    'Horezu rămâne fără apă luni?', ''):
            articol = dict(ARTICOL)
            client = self._secvential(self._triere, [], {'ok': False, 'problema': 'p', 'titlu': nou})
            r = redactie.Redactie(client, redactie.Cost(None)).verifica_titlul(articol)
            self.assertEqual((articol['headline'], r['schimbat']), (ARTICOL['headline'], False), nou)

    def test_titlul_bun_ramane_si_eroarea_nu_opreste_articolul(self):
        client = self._secvential(self._triere, [ARTICOL, VERIFICARE])
        redactie.ruleaza(self.stare, fara_pr=True, client=client)
        self.assertIsNone(self._propunere()['redactie']['titlu'])
        r = redactie.Redactie(client, redactie.Cost(None))
        with patch.object(r, '_sonnet', side_effect=RuntimeError('refuz')):
            self.assertIsNone(r.verifica_titlul(dict(ARTICOL)))

    def test_imaginea_politica_nu_se_scrie(self):
        d = {'e_stire': True, 'din_valcea': True, 'risc': 'politica', 'fapt_divers': False, 'motiv': '', 'prioritate': '2'}
        triere = {'elemente': [{**d, 'id': 'a1', 'imagine_politica': True}, {**d, 'id': 'b2', 'imagine_politica': False}]}
        with patch.object(redactie, 'MAX_ARTICOLE_PE_RULARE', 0):
            redactie.ruleaza(self.stare, True, ClientFals(lambda kw: triere, ARTICOL, VERIFICARE))
        stari = {e['id']: e['stare'] for e in json.loads((self.stare / 'coada.json').read_text())}
        self.assertEqual((stari['a1'], stari['b2']), ('respins', 'de_scris'))

    def test_accidentul_din_presa_asteapta_comunicatul_fara_sa_fie_scris(self):
        coada = json.loads((self.stare / 'coada.json').read_text())
        coada = [dict(coada[0], tier='T2'), dict(coada[1], tier='T2'), dict(coada[0], id='c3', url='https://apavil.ro/?p=3'),
                 # triat înainte de fapt_divers: se triază din nou
                 dict(coada[0], id='d4', url='https://ziar.ro/4', tier='T2', stare='de_scris',
                      triere={'risc': 'persoane', 'prioritate': '3'})]
        (self.stare / 'coada.json').write_text(json.dumps(coada))
        d = {'e_stire': True, 'din_valcea': True, 'risc': 'persoane', 'fapt_divers': True, 'motiv': ''}
        triere = {'elemente': [{**d, 'id': 'a1', 'prioritate': '2'}, {**d, 'id': 'b2', 'prioritate': '1'},
                               {**d, 'id': 'c3', 'prioritate': '2'}, {**d, 'id': 'd4', 'prioritate': '3'}]}
        with patch.object(redactie, 'MAX_ARTICOLE_PE_RULARE', 0):
            redactie.ruleaza(self.stare, True, ClientFals(lambda kw: triere, ARTICOL, VERIFICARE))
        stari = {e['id']: e['stare'] for e in json.loads((self.stare / 'coada.json').read_text())}
        self.assertEqual(stari, {'a1': 'asteapta_oficial', 'b2': 'de_scris', 'c3': 'de_scris', 'd4': 'asteapta_oficial'})

    def test_stirea_politiei_cu_titlu_generic_se_triaza_dupa_text(self):
        baza = json.loads((self.stare / 'coada.json').read_text())[0]
        acum = redactie.acum_utc().isoformat()
        coada = [dict(baza, id='a1', url='https://vl.politiaromana.ro/ro/stire1', text='ȘTIRE DE PRESĂ', gasit=acum),
                 # respinsă înainte, doar după titlu: se reia o singură dată
                 dict(baza, id='b2', url='https://vl.politiaromana.ro/ro/stire2', text='ȘTIRE DE PRESĂ', gasit=acum,
                      stare='respins', triere={'e_stire': False}),
                 dict(baza, id='c3', url='https://vl.politiaromana.ro/ro/stire3', text='Stire de presa', gasit=acum)]
        (self.stare / 'coada.json').write_text(json.dumps(coada))
        cereri = []

        def triere(kw):
            if 'Linkuri noi' in kw['messages'][0]['content']:
                cereri.append(kw['messages'][0]['content'])
            d = {'e_stire': True, 'din_valcea': True, 'risc': 'persoane', 'fapt_divers': True, 'imagine_politica': False,
                 'motiv': '', 'prioritate': '2'}
            return {'elemente': [{**d, 'id': i} for i in ('a1', 'b2', 'c3')]}

        def pagina(url, *a, **k):
            if url.endswith('3'):
                raise OSError('timeout')
            return f'Știre de presă Meniu Contact ȘTIRE DE PRESĂ Accident pe DN 7, numărul {url[-1]}'
        with patch.object(redactie, 'MAX_ARTICOLE_PE_RULARE', 0), patch.object(redactie, 'descarca_sursa', side_effect=pagina):
            redactie.ruleaza(self.stare, True, ClientFals(triere, ARTICOL, VERIFICARE))
        self.assertIn('începutul paginii="ȘTIRE DE PRESĂ Accident pe DN 7, numărul 1"', cereri[0])
        self.assertIn('numărul 2', cereri[0])
        stari = {e['id']: e['stare'] for e in json.loads((self.stare / 'coada.json').read_text())}
        self.assertEqual(stari, {'a1': 'de_scris', 'b2': 'de_scris', 'c3': 'de_scris'})

    def test_programul_de_pe_afisul_clubului_ajunge_la_triere_si_la_redactor(self):
        baza = json.loads((self.stare / 'coada.json').read_text())[0]
        (self.stare / 'vedete').mkdir()
        for n in ('a1', 'b2', 'c3'):
            (self.stare / 'vedete' / f'{n}.jpg').write_bytes(b'\xff\xd8\xff' + n.encode())
        coada = [dict(baza, id=n, sursa='instagram', tier='T2', url=f'https://www.instagram.com/p/{n}/', text='Ianuarie aduce meciuri',
                      text_sursa='Ianuarie aduce meciuri importante. ' * 8, foto={
                          'fisier_stare': f'vedete/{n}.jpg', 'credit': 'Club', 'sursa': 'x', 'legenda': 'y'},
                      **({'club': True} if n != 'c3' else {})) for n in ('a1', 'b2', 'c3')]
        (self.stare / 'coada.json').write_text(json.dumps(coada))
        citite = []

        def citeste(_self, date):
            citite.append(date[-2:])
            return '16 IANUARIE: CS VÂLCEA 1924 – CSM PLOIEȘTI, ACASĂ' if date.endswith(b'a1') else ''

        d = {'din_valcea': True, 'risc': 'serviciu', 'fapt_divers': False, 'imagine_politica': False, 'motiv': '', 'prioritate': '2'}
        client = ClientFals(lambda kw: {'elemente': [{**d, 'id': n, 'e_stire': n == 'a1'} for n in ('a1', 'b2', 'c3')]},
                            ARTICOL, VERIFICARE)
        with patch.object(redactie.Redactie, 'citeste_afis', citeste):
            redactie.ruleaza(self.stare, True, client)
        self.assertEqual(citite, [b'a1', b'b2'])  # contul care nu e club nu se citește
        cereri = [json.dumps(kw['messages'], ensure_ascii=False) for kw in client.apeluri]
        self.assertTrue(any('Linkuri noi' in c and '16 IANUARIE' in c for c in cereri))
        self.assertTrue(any('<sursa>' in c and '16 IANUARIE' in c for c in cereri))
        propunere = json.loads(next(self.propuneri.glob('*.json')).read_text())
        self.assertNotIn('foto', propunere['articol'])  # afișul nu ține loc de fotografie
        coada = {e['id']: e for e in json.loads((self.stare / 'coada.json').read_text())}
        self.assertEqual([coada[n]['foto'].get('afis') for n in ('a1', 'b2', 'c3')], [True, False, None])

    def test_imaginea_necitita_nu_opreste_redactia(self):
        (self.stare / 'x.jpg').write_bytes(b'x')
        e = {'url': 'u', 'club': True, 'text_sursa': 'text', 'foto': {'fisier_stare': 'x.jpg'}}

        class Cazut:
            def citeste_afis(self, date):
                raise RuntimeError('refuz')
        redactie.citeste_afisele(Cazut(), [e], self.stare)
        self.assertEqual(e['text_sursa'], 'text')

    def test_titluri_generice(self):
        for text, asteptat in (('ȘTIRE DE PRESĂ', True), ('Comunicat de presă - Primăria Municipiului Râmnicu Vâlcea', True),
                               ('Știre de presă 28.12.2026', True), ('Anunț privind oprirea apei', False),
                               ('Incendiu la o casă', False)):
            self.assertEqual(redactie.e_titlu_generic({'tier': 'T1', 'text': text}), asteptat, text)
        self.assertFalse(redactie.e_titlu_generic({'tier': 'T2', 'text': 'Știre de presă'}))

    def _ruleaza_pista_din_presa(self, surse_de_baza):
        coada = json.loads((self.stare / 'coada.json').read_text())
        e = dict(coada[0], tier='T2', url='https://ziar.ro/1', sursa_nume='Ziar', stare='de_scris',
                 surse_de_baza=surse_de_baza,
                 triere={'prioritate': '1', 'risc': 'serviciu', 'fapt_divers': False, 'imagine_politica': False})
        (self.stare / 'coada.json').write_text(json.dumps([e]))
        texte = {'https://ziar.ro/1': 'Formularea ziarului. ' * 20, 'https://apavil.ro/?p=1': 'Anunțul Apavil. ' * 20}
        client = ClientFals(lambda kw: {'elemente': []}, ARTICOL, VERIFICARE)
        with patch.object(redactie, 'descarca_sursa', side_effect=lambda url, *a, **k: texte[url]):
            redactie.ruleaza(self.stare, True, client)
        return json.loads((self.stare / 'coada.json').read_text())[0], client

    def test_stirea_doar_din_presa_nu_se_scrie(self):
        e, client = self._ruleaza_pista_din_presa([])
        self.assertEqual(e['stare'], 'asteapta_oficial')
        self.assertFalse(self.propuneri.exists() and list(self.propuneri.iterdir()))

    def test_textul_ziarului_nu_ajunge_la_redactor(self):
        e, client = self._ruleaza_pista_din_presa(['https://apavil.ro/?p=1'])
        self.assertEqual(e['stare'], 'propus')
        scrieri = [json.dumps(kw['messages'], ensure_ascii=False) for kw in client.apeluri if 'system' in kw
                   and kw['system'][-1]['text'].startswith('Ești redactor')]
        self.assertTrue(scrieri)
        for mesaj in scrieri:
            self.assertIn('Anunțul Apavil', mesaj)
            self.assertNotIn('Formularea ziarului', mesaj)

    def test_html_in_text_ignora_meniul_si_scripturile(self):
        text = redactie.html_in_text('<nav>Meniu</nav><script>x=1</script><h1>Titlu</h1><p>Corp  text</p>')
        self.assertEqual(text, 'Titlu\nCorp text')


class OrdineTests(unittest.TestCase):
    def test_restul_judetului_inaintea_ramnicului_la_aceeasi_prioritate(self):
        def e(zona, prioritate, gasit):
            return {'zona': zona, 'tier': 'T1', 'gasit': gasit, 'triere': {'prioritate': prioritate}}
        coada = [e('Râmnicu Vâlcea', '2', '1'), e('Brezoi', '2', '2'), e('Râmnicu Vâlcea', '1', '3')]
        self.assertEqual([(x['zona'], x['triere']['prioritate']) for x in sorted(coada, key=redactie.ordine_scriere)],
                         [('Râmnicu Vâlcea', '1'), ('Brezoi', '2'), ('Râmnicu Vâlcea', '2')])


class IntegreazaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.articole = self.root / 'articles.json'
        curente = [f'c{i}' for i in range(12)]
        self.articole.write_text(json.dumps({
            'updated_local': 'x',
            'articles': [{'id': i, 'priority': 2000000 + 12 - n, 'archive_status': 'active'} for n, i in enumerate(curente)],
            'current_story_ids': curente, 'archive_story_ids': ['vechi'],
        }), encoding='utf-8')
        self.propuneri = self.root / 'propuneri'
        self.propuneri.mkdir()
        for p in (patch.object(integreaza, 'ARTICOLE', self.articole),
                  patch.object(integreaza, 'PROPUNERI', self.propuneri),
                  patch.object(integreaza, 'SOCIAL', self.root / 'social'),
                  patch.object(integreaza, 'EVENIMENTE', self.root / 'events.json')):
            p.start()
            self.addCleanup(p.stop)

    def _propunere(self, art_id):
        p = redactie.construieste_propunere(
            {'id': 'e', 'sursa': 's', 'url': 'https://apavil.ro/?p=1', 'tier': 'T1', 'whitelist': True},
            dict(ARTICOL, slug=art_id), VERIFICARE, datetime(2026, 12, 10, tzinfo=timezone.utc))
        (self.propuneri / f'{p["articol"]["id"]}.json').write_text(json.dumps(p), encoding='utf-8')
        return p['articol']['id']

    def test_propunerea_cu_surse_doar_din_presa_e_refuzata(self):
        p = {'articol': dict(ARTICOL, id='x', sources=[{'name': 'Z', 'url': 'https://seintamplainvalcea.ro/a/', 'tier': 'T2'}])}
        self.assertTrue(any('doar surse din presă' in e for e in integreaza.valideaza(p, 'x', set())))
        p['articol']['sources'].append({'name': 'ISU', 'url': 'https://isuvl.igsu.ro/a', 'tier': 'T1'})
        self.assertFalse(any('doar surse din presă' in e for e in integreaza.valideaza(p, 'x', set())))

    def test_propunerea_devine_primul_articol_si_cel_mai_vechi_trece_in_arhiva(self):
        art_id = self._propunere('apa horezu')
        integreaza.integreaza(cand=datetime(2026, 12, 10, 12, tzinfo=timezone.utc))
        doc = json.loads(self.articole.read_text())
        self.assertEqual(doc['articles'][0]['id'], art_id)
        self.assertEqual(doc['articles'][0]['priority'], 2000013)
        self.assertEqual(doc['articles'][0]['published'], '2026-12-10T14:00:00+02:00')
        self.assertEqual(doc['current_story_ids'][0], art_id)
        self.assertEqual(len(doc['current_story_ids']), 12)
        self.assertEqual(doc['archive_story_ids'][:2], ['c11', 'vechi'])
        c11 = next(a for a in doc['articles'] if a['id'] == 'c11')
        self.assertEqual(c11['archive_status'], 'archived')
        self.assertEqual(list(self.propuneri.glob('*.json')), [])
        social = json.loads((self.root / 'social' / f'{art_id}.json').read_text())
        self.assertEqual(social['url'], f'https://valceaclar.ro/stiri/{art_id}/')
        self.assertEqual(social['facebook'], 'Apa se oprește luni la Horezu.')

    def test_evenimentul_anuntat_intra_in_agenda_iar_cele_trecute_ies(self):
        (self.root / 'events.json').write_text(json.dumps({'events': [
            {'id': 'vechi', 'title': 'Concert trecut', 'start': '2026-10-19T19:00:00+03:00',
             'event_start': '2026-10-19', 'event_end': '2026-10-19'}]}), encoding='utf-8')
        ev = {'exista': True, 'titlu': 'Fantezie de Crăciun', 'categorie': 'Spectacol', 'data': '2026-12-21',
              'data_sfarsit': '', 'ora': '19:00', 'loc': 'Casa de Cultură', 'localitate': 'Râmnicu Vâlcea',
              'pret': '50 de lei', 'bilete_url': '', 'organizator': 'Filarmonica'}
        p = redactie.construieste_propunere(
            {'id': 'e', 'sursa': 's', 'url': 'https://filarmonica-valcea.ro/x', 'tier': 'T1', 'whitelist': True},
            dict(ARTICOL, slug='fantezie', eveniment=ev), VERIFICARE, datetime(2026, 12, 10, tzinfo=timezone.utc))
        self.assertNotIn('exista', p['eveniment'])
        self.assertIn('Intră în „Unde ieșim”', redactie.corp_pr(p))
        (self.propuneri / f'{p["articol"]["id"]}.json').write_text(json.dumps(p), encoding='utf-8')
        integreaza.integreaza(cand=datetime(2026, 12, 10, 12, tzinfo=timezone.utc))
        evenimente = json.loads((self.root / 'events.json').read_text())['events']
        self.assertEqual([e['title'] for e in evenimente], ['Fantezie de Crăciun'])
        e = evenimente[0]
        self.assertEqual(e['start'], '2026-12-21T19:00:00+02:00')
        self.assertEqual(e['event_end'], '2026-12-21')
        self.assertEqual(e['story_id'], p['articol']['id'])
        self.assertEqual(e['price_status'], 'paid')
        self.assertEqual(e['source_url'], 'https://filarmonica-valcea.ro/x')

    def test_articolul_fara_eveniment_nu_atinge_agenda_decat_pentru_curatenie(self):
        self.assertIsNone(redactie.eveniment_din_articol({'exista': False}))
        self.assertIsNone(redactie.eveniment_din_articol({'exista': True, 'titlu': 'X', 'data': '21 decembrie'}))

    def test_propunerea_fara_sursa_e_refuzata_si_nimic_nu_se_schimba(self):
        art_id = self._propunere('fara sursa')
        f = self.propuneri / f'{art_id}.json'
        p = json.loads(f.read_text())
        p['articol']['sources'] = []
        f.write_text(json.dumps(p))
        inainte = self.articole.read_text()
        with self.assertRaises(SystemExit):
            integreaza.integreaza()
        self.assertEqual(self.articole.read_text(), inainte)
        self.assertTrue(f.exists())

    def test_propunerea_dubla_e_stearsa_si_nu_blocheaza_restul(self):
        art_id = self._propunere('apa horezu')
        integreaza.integreaza(cand=datetime(2026, 12, 10, 12, tzinfo=timezone.utc))
        dubla = self.propuneri / f'{art_id}.json'
        p = redactie.construieste_propunere(
            {'id': 'e', 'sursa': 's', 'url': 'https://apavil.ro/?p=1', 'tier': 'T1', 'whitelist': True},
            dict(ARTICOL, slug='apa horezu'), VERIFICARE, datetime(2026, 12, 10, tzinfo=timezone.utc))
        p['articol']['id'] = art_id
        dubla.write_text(json.dumps(p), encoding='utf-8')
        alt_id = self._propunere('alta stire')
        integreaza.integreaza(cand=datetime(2026, 12, 10, 13, tzinfo=timezone.utc))
        ids = [a['id'] for a in json.loads(self.articole.read_text())['articles']]
        self.assertEqual(ids.count(art_id), 1)
        self.assertIn(alt_id, ids)
        self.assertFalse(dubla.exists())

    def test_ora_romaniei_vara_si_iarna(self):
        self.assertEqual(integreaza.ora_romaniei(datetime(2026, 7, 1, 12, tzinfo=timezone.utc)).hour, 15)
        self.assertEqual(integreaza.ora_romaniei(datetime(2026, 12, 1, 12, tzinfo=timezone.utc)).hour, 14)


if __name__ == '__main__':
    unittest.main()


class DejaPublicatTest(unittest.TestCase):
    def test_url_din_articolele_publicate_e_recunoscut(self):
        publicate = redactie.urluri_publicate()
        self.assertIn(redactie._norm_url(
            'https://www.isuvl.igsu.ro/stiri-locale/incendiu-la-o-casa-din-localitatea-ionesti.-o-victima-carbonizata-880/'),
            publicate)
