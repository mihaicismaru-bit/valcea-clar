import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import eticheta_ai  # noqa: E402


class TestEtichetaAi(unittest.TestCase):
    def ruleaza(self, *argumente):
        etichete, scrise = {'P_1': False, 'P_2': True, 'P_9': False, 'ig1': False}, []

        def graph(metoda, cale, token, **p):
            if metoda == 'POST':
                scrise.append(cale)
                etichete[cale] = p['is_ai_generated'] == 'true'
                return {'success': True}
            return {'post_id': cale[1:]} if p['fields'] == 'post_id' else {'is_ai_generated': etichete[cale]}

        with tempfile.TemporaryDirectory() as d, mock.patch.dict('os.environ', {'META_PAGE_TOKEN': 't'}), \
                mock.patch.object(eticheta_ai.social, 'GRAPH', ''), \
                mock.patch.object(eticheta_ai.social, 'deschide_pagina', return_value=({'id': 'P'}, 'p')), \
                mock.patch.object(eticheta_ai.social, 'graph', side_effect=graph):
            (Path(d) / 'vocile.json').write_text(json.dumps(
                {'a': {'facebook': 'v1', 'instagram': 'ig1'}, 'b': {'facebook': 'v2'}}), encoding='utf-8')
            (Path(d) / 'postate.json').write_text(json.dumps(
                {'desen': {'facebook': 'P_9'}, 'foto': {'facebook': 'P_10'}}), encoding='utf-8')
            (Path(d) / 'carduri').mkdir()
            (Path(d) / 'carduri/desen.json').write_text('{"tip": "ilustratie"}', encoding='utf-8')
            (Path(d) / 'carduri/foto.json').write_text('{"tip": "context"}', encoding='utf-8')
            return eticheta_ai.main(['--stare', d, *argumente]), scrise

    def test_proba_nu_scrie(self):
        self.assertEqual(self.ruleaza(), (0, []))

    def test_aplica_doar_unde_lipseste(self):
        self.assertEqual(self.ruleaza('--aplica'), (0, ['P_1', 'P_9']))
        self.assertEqual(self.ruleaza('--aplica', '--doar', 'ilustratii'), (0, ['P_9']))


if __name__ == '__main__':
    unittest.main()
