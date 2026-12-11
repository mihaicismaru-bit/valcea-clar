"""Lista de persoane publice crește din articolele integrate (fără rețea)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import integreaza  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


class TestPoliticieni(unittest.TestCase):
    def test_lista_reala_e_valida(self):
        doc = json.loads((ROOT / 'editorial' / 'politicieni.json').read_text(encoding='utf-8'))
        for p in doc['persoane']:
            self.assertTrue(p['nume'] and p['functie'] and p['sursa'].startswith('https://'), p)

    def test_invata_doar_persoane_noi(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'p.json'
            f.write_text(json.dumps({'persoane': [{'nume': 'Mircia Gutău', 'functie': 'primar'}]}), encoding='utf-8')
            with mock.patch.object(integreaza, 'POLITICIENI', f):
                noi = integreaza.invata_persoane([
                    {'nume': 'Gutau Mircia', 'functie': 'primarul municipiului', 'partid': ''},
                    {'nume': 'Ion Popescu', 'functie': 'viceprimar', 'partid': 'PNL'},
                    {'nume': 'Ion', 'functie': 'consilier', 'partid': ''},
                ], 'https://valceaclar.ro/stiri/x/', '2026-12-11')
            self.assertEqual(noi, ['Ion Popescu'])
            persoane = json.loads(f.read_text(encoding='utf-8'))['persoane']
            self.assertEqual(persoane[-1]['sursa'], 'https://valceaclar.ro/stiri/x/')


if __name__ == '__main__':
    unittest.main()
