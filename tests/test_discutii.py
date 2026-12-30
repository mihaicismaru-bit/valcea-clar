import json
import sys
import tempfile
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import discutii  # noqa: E402

ART = {'handbal': {'id': 'handbal', 'section': 'SPORT', 'headline': 'SCM joacă acasă'},
       'accident': {'id': 'accident', 'section': 'MOBILITATE', 'headline': 'Accident pe DN 7'},
       'politie': {'id': 'politie', 'section': 'SIGURANȚĂ', 'headline': 'Un polițist'}}
POSTATE = {k: {'facebook': f'1_{i}'} for i, k in enumerate(ART, 10)}


def com(id_, text, raspuns=False):
    return {'id': id_, 'text': text, 'cand': '2026-12-28T10:00:00+0000', 'raspuns': raspuns}


class Client:
    """Dă nota cerută în text („nota2 …”); fără ea, 0."""
    def __init__(self, sensibil=False, eroare=None):
        self.cereri, self.sensibil, self.eroare = [], sensibil, eroare
        self.messages = self

    def create(self, **k):
        if self.eroare:
            raise self.eroare
        d = json.loads(k['messages'][0]['content'])
        self.cereri.append(d)
        r = {'articol_sensibil': self.sensibil, 'comentarii': [
            {'id': c['id'], 'nota': int(c['text'][4]) if c['text'].startswith('nota') else 0} for c in d['comentarii']]}
        return types.SimpleNamespace(stop_reason='end_turn', usage=None,
                                     content=[types.SimpleNamespace(type='text', text=json.dumps(r))])


def rezultat(comentarii, client, note=None):
    cost = discutii.redactie.Cost(None)
    note = discutii.alege(ART, comentarii, note or {}, client, cost)
    return discutii.construieste(ART, POSTATE, comentarii, note), note


class Discutii(unittest.TestCase):
    def test_apar_doar_comentariile_acceptate(self):
        lista = [com('a', 'nota1 felicitări'), com('b', 'nota0 insultă'), com('c', 'nota3 raspuns catre Ion', True),
                 com('d', 'nota3 vezi www.site.ro'), com('e', 'nota3 suna la 0722 123 456'), com('f', 'da')]
        rez, _ = rezultat({'handbal': lista}, Client())
        self.assertEqual([c['text'] for c in rez['handbal']['alese']], ['nota1 felicitări'])
        self.assertEqual(rez['handbal']['numar'], 6)

    def test_articolele_sensibile_nu_au_bloc(self):
        client = Client()
        rez, _ = rezultat({k: [com(k, 'nota3 un comentariu bun')] for k in ART}, client)
        self.assertEqual(list(rez), ['handbal'])
        self.assertEqual(len(client.cereri), 1)
        rez, _ = rezultat({'handbal': [com('a', 'nota3 un comentariu bun')]}, Client(sensibil=True))
        self.assertNotIn('handbal', rez)

    def test_fara_raspuns_de_la_model_nu_apare_nimic(self):
        for client in (None, Client(eroare=RuntimeError('x'))):
            with mock.patch('builtins.print'):
                rez, note = rezultat({'handbal': [com('a', 'nota3 un comentariu bun')]}, client)
            self.assertEqual((rez['handbal']['alese'], note), ([], {}))

    def test_nu_reciteste_iar_cel_sters_sau_editat_nu_ramane(self):
        client = Client()
        lista = [com('a', 'nota2 prima parere'), com('b', 'nota2 a doua parere')]
        _, note = rezultat({'handbal': lista}, client)
        rez, note2 = rezultat({'handbal': [lista[0]]}, client, note)
        self.assertEqual(len(client.cereri), 1)
        self.assertEqual(len(rez['handbal']['alese']), 1)
        self.assertNotIn(lista[1]['cheie'], note2)
        rezultat({'handbal': [com('a', 'text schimbat între timp')]}, client, note)
        self.assertEqual(len(client.cereri), 2)
        self.assertNotIn('parere', json.dumps(note))

    def test_citirea_sare_peste_noi_si_peste_ascunse(self):
        def graph(metoda, cale, token, **p):
            if cale == '1/posts':
                return {'data': [{'id': '1_10', 'comments': {'summary': {'total_count': 3}}},
                                 {'id': '1_99', 'permalink_url': '/reel/777/', 'comments': {'summary': {'total_count': 1}}},
                                 {'id': '1_50', 'comments': {'summary': {'total_count': 1}}}]}
            baza = {'message': 'Un  text', 'created_time': '2026-12-28T10:00:00+0000'}
            return {'data': {'1_10/comments': [{'id': 'a', 'from': {'id': '1'}, **baza}, {'id': 'b', 'is_hidden': True, **baza},
                                               {'id': 'c', **baza}],
                             '1_99/comments': [{'id': 'd', 'parent': {'id': 'x'}, **baza}]}[cale]}
        rez = discutii.citeste(graph, '1', 'T', {'10': 'handbal', '777': 'handbal'}, datetime(2026, 12, 1, tzinfo=timezone.utc))
        self.assertEqual([(c['id'], c['text'], c['raspuns']) for c in rez['handbal']],
                         [('c', 'Un text', False), ('d', 'Un text', True)])

    def test_cand_meta_nu_raspunde_raman_butoanele(self):
        art = json.loads((discutii.ROOT / 'content' / 'articles.json').read_text(encoding='utf-8'))['articles']
        id_ = next(a['id'] for a in art if not discutii.sensibil(a))
        with tempfile.TemporaryDirectory() as d, mock.patch('builtins.print'), \
                mock.patch.object(discutii.social, 'deschide_pagina', side_effect=RuntimeError('Graph 400')):
            stare = Path(d)
            (stare / 'postate.json').write_text(json.dumps({id_: {'facebook': '1_10'}}))
            (stare / 'discutii.json').write_text(json.dumps({'note': {'k': 2}, 'cost': {}}))
            self.assertEqual(discutii.ruleaza(stare, stare / 'd.json', False, 'T'), 0)
            self.assertEqual(json.loads((stare / 'd.json').read_text()),
                             {id_: {'link': 'https://www.facebook.com/1_10', 'numar': 0, 'alese': []}})
            self.assertEqual(json.loads((stare / 'discutii.json').read_text())['note'], {'k': 2})


if __name__ == '__main__':
    unittest.main()
