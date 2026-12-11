import email
import email.policy
import json
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path

from scripts import comunicate


def _mesaj(corp='Primăria anunță lucrări de asfaltare pe strada Calea lui Traian. ' * 5):
    m = EmailMessage()
    m['From'] = 'Primăria Exemplu <presa@exemplu.ro>'
    m['To'] = 'redactie+comunicate@gmail.com'
    m['Subject'] = 'Comunicat: asfaltare'
    m['Date'] = 'Fri, 11 Dec 2026 10:00:00 +0200'
    m['Message-ID'] = '<abc@exemplu.ro>'
    m.set_content(corp)
    return email.message_from_bytes(m.as_bytes(), policy=email.policy.default)


class ComunicateTest(unittest.TestCase):
    def test_mesajul_intra_in_coada_fara_adresa_expeditorului(self):
        with tempfile.TemporaryDirectory() as d:
            stare = Path(d)
            self.assertEqual(comunicate.adauga_in_coada(stare, [_mesaj()], 'o/r'), 1)
            coada = json.loads((stare / 'coada.json').read_text(encoding='utf-8'))
            el = coada[0]
            self.assertEqual(el['stare'], 'nou')
            self.assertIn('Primăria Exemplu', el['sursa_nume'])
            self.assertTrue(el['url'].startswith('https://github.com/o/r/blob/redactie-stare/comunicate/'))
            fisier = (stare / 'comunicate' / f'{el["id"]}.txt').read_text(encoding='utf-8')
            self.assertIn('asfaltare', fisier)
            self.assertNotIn('presa@exemplu.ro', fisier + json.dumps(coada))
            # a doua rulare nu-l mai adaugă
            self.assertEqual(comunicate.adauga_in_coada(stare, [_mesaj()], 'o/r'), 0)

    def test_mesaj_prea_scurt_e_ignorat(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(comunicate.adauga_in_coada(Path(d), [_mesaj('Salut')], 'o/r'), 0)
