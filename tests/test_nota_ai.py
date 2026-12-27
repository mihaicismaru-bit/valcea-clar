import re
import sys
import unittest
from pathlib import Path

RADACINA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RADACINA / 'scripts'))

import redactie


def nume_public(model: str) -> str:
    familie, major, minor = re.fullmatch(r'claude-(\w+)-(\d+)-(\d+)', model).groups()
    return f'Claude {familie.capitalize()} {major}.{minor}'


class TestNotaAI(unittest.TestCase):
    def test_pagina_despre_numeste_modelele_folosite(self):
        """Când se schimbă modelul în redactie.py, textul public trebuie schimbat și el."""
        build = (RADACINA / 'scripts' / 'build.py').read_text(encoding='utf-8')
        for model in (redactie.MODEL_TRIERE, redactie.MODEL_SCRIERE):
            self.assertIn(nume_public(model), build)


if __name__ == '__main__':
    unittest.main()
