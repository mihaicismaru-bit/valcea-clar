import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import comentarii  # noqa: E402

PAGINA = ({'id': '1', 'instagram_business_account': {'id': '2', 'username': 'valceaclar'}}, 'T')


def com(id_, ora, al_nostru=False, fir=None):
    return {'id': id_, 'cand': f'2026-12-28T{ora}:00+0000', 'al_nostru': al_nostru, 'fir': fir or id_}


class Comentarii(unittest.TestCase):
    def test_ramane_doar_ce_nu_are_raspuns(self):
        lista = [com('a', '10:00'), com('b', '10:05', True, 'a'), com('c', '10:10', fir='a'),
                 com('d', '11:00'), com('e', '12:00', True), com('f', '09:00'), com('g', '09:30', True, 'f')]
        self.assertEqual([c['id'] for c in comentarii.fara_raspuns(lista)], ['c', 'd'])

    def test_lista_gresita_nu_trece(self):
        bun = '{"retea":"facebook","id":"1_2","text":"Mulțumim!"}'
        self.assertEqual(len(comentarii.valideaza(f'[{bun}]')), 1)
        for rau in ('', '[]', '{}', f'[{bun},{bun}]', '[{"retea":"facebook","id":"me/feed","text":"x"}]',
                    '[{"retea":"tiktok","id":"1","text":"x"}]', '[{"retea":"facebook","id":"1","text":" "}]'):
            with self.assertRaises(SystemExit, msg=rau):
                comentarii.valideaza(rau)

    def test_instagram_necitit_nu_trece_drept_zero(self):
        def graph(metoda, cale, token, **p):
            return {'data': [{'id': '5', 'timestamp': '2026-12-28T10:00:00+0000', 'comments_count': 2}]
                    if cale == '2/media' else []}
        with self.assertRaises(RuntimeError):
            comentarii.instagram(graph, '2', 'valceaclar', 'T', comentarii.moment('2026-12-27T00:00:00+0000'))

    def ruleaza(self, graph):
        lista = [{'retea': 'facebook', 'id': '10', 'text': 'A'}, {'retea': 'instagram', 'id': '20', 'text': 'B'}]
        with mock.patch.object(comentarii.social, 'deschide_pagina', return_value=PAGINA), mock.patch('builtins.print'):
            return comentarii.raspunde(lista, 'T', graph, dormi=lambda s: None)

    def test_nu_raspunde_de_doua_ori(self):
        trimise = []

        def graph(metoda, cale, token, **p):
            if metoda == 'POST':
                trimise.append((cale, p['message']))
                return {'id': '99'}
            return {'data': [{'from': {'id': '1'}}] if cale == '10/comments' else []}
        self.assertEqual(self.ruleaza(graph), 0)
        self.assertEqual(trimise, [('20/replies', f'B\n\n{comentarii.SEMNATURA_AI}')])

    def test_raspunsul_aprobat_pleaca_fara_semnatura(self):
        lista = comentarii.valideaza('[{"retea":"facebook","id":"10","text":"A","aprobat":true}]')
        graph = mock.Mock(side_effect=lambda metoda, *a, **p: {'id': '9'} if metoda == 'POST' else {'data': []})
        with mock.patch.object(comentarii.social, 'deschide_pagina', return_value=PAGINA), mock.patch('builtins.print'):
            self.assertEqual(comentarii.raspunde(lista, 'T', graph), 0)
        self.assertEqual(graph.call_args.kwargs['message'], 'A')

    def test_se_opreste_la_prima_eroare(self):
        trimise = []

        def graph(metoda, cale, token, **p):
            if metoda == 'POST':
                trimise.append(cale)
                raise RuntimeError('Graph 400')
            return {'data': []}
        self.assertEqual(self.ruleaza(graph), 1)
        self.assertEqual(trimise, ['10/comments'])


if __name__ == '__main__':
    unittest.main()
