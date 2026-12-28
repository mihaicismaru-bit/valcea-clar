import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import corecteaza_postari as cp


class TestCorecteazaPostari(unittest.TestCase):
    def ruleaza(self, *argumente, vechi=', scrie X'):
        texte = {'1_2': 'Știre, scrie X.', '9': 'Reel, scrie X.'}

        def graph(metoda, cale, token, **p):
            if metoda == 'POST':
                texte[cale] = p.get('message') or p.get('description')
                return {}
            return {p['fields']: texte[cale]}

        corecturi = json.dumps({k: [[vechi, '']] for k in texte})
        with mock.patch.dict('os.environ', {'META_PAGE_TOKEN': 't', 'CORECTURI': corecturi}), \
                mock.patch.object(cp.social, 'deschide_pagina', return_value=({}, 'p')), \
                mock.patch.object(cp.social, 'graph', side_effect=graph):
            return cp.main(list(argumente)), texte

    def test_proba_nu_schimba(self):
        self.assertEqual(self.ruleaza()[1]['1_2'], 'Știre, scrie X.')

    def test_aplica(self):
        self.assertEqual(self.ruleaza('--aplica'), (0, {'1_2': 'Știre.', '9': 'Reel.'}))

    def test_text_negasit_nu_schimba(self):
        cod, texte = self.ruleaza('--aplica', vechi='altceva')
        self.assertEqual((cod, texte['9']), (1, 'Reel, scrie X.'))


if __name__ == '__main__':
    unittest.main()
