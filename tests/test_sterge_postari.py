import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import sterge_postari as sp


class TestStergePostari(unittest.TestCase):
    def ruleaza(self, *argumente):
        with tempfile.TemporaryDirectory() as d:
            stare = Path(d)
            (stare / 'postate.json').write_text(json.dumps({
                'scoasa': {'facebook': 'f1', 'instagram': 'i1'}, 'pastrata': {'facebook': 'f2'}}), encoding='utf-8')
            (stare / 'reels.json').write_text(json.dumps({
                'scoasa': {'facebook': 'v1'}, 'rezumat-2026-12-11': {'facebook': 'v2', 'instagram': 'i2', 'stiri': ['scoasa', 'pastrata']},
                'rezumat-2026-12-12': {'facebook': 'v3', 'stiri': ['pastrata']}}), encoding='utf-8')
            with mock.patch.object(sp, 'pastrate', return_value={'pastrata'}), \
                    mock.patch.dict('os.environ', {'META_PAGE_TOKEN': 't'}), \
                    mock.patch.object(sp.social, 'deschide_pagina', return_value=({}, 'p')), \
                    mock.patch.object(sp.social, 'graph', return_value={}) as graph:
                cod = sp.main(['--stare', d, *argumente])
            return cod, [c.args[:2] for c in graph.call_args_list], json.loads((stare / 'postate.json').read_text())

    def test_proba_nu_sterge(self):
        cod, apeluri, _ = self.ruleaza()
        self.assertEqual((cod, {m for m, _ in apeluri}), (0, {'GET'}))

    def test_numar_gresit_opreste(self):
        self.assertEqual(self.ruleaza('--sterge', '4')[:2], (1, []))

    def test_sterge_doar_stirile_scoase(self):
        cod, apeluri, postate = self.ruleaza('--sterge', '3')
        self.assertEqual(apeluri, [('DELETE', 'f1'), ('DELETE', 'i1'), ('DELETE', 'v1')])
        self.assertNotIn('facebook', postate['scoasa'])
        self.assertEqual(postate['pastrata'], {'facebook': 'f2'})

    def test_rezumate_doar_facebook_cu_stiri_scoase(self):
        cod, apeluri, _ = self.ruleaza('--rezumate', '--sterge', '1')
        self.assertEqual((cod, apeluri), (0, [('DELETE', 'v2')]))


if __name__ == '__main__':
    unittest.main()
