"""Teste pentru scripts/vedete.py (fără rețea)."""
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from scripts import redactie, vedete

ACUM = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
JPG = b'\xff\xd8\xff' + b'0' * 50


def _postare(nr, zi='2026-12-22', text='Am semnat contractul pentru podul nou de peste Olt. ' * 5, **extra):
    return {'permalink': f'https://www.instagram.com/p/{nr}/', 'timestamp': f'{zi}T08:00:00+0000', 'caption': text,
            'media_type': 'IMAGE', 'media_url': f'https://cdn/{nr}.jpg', **extra}


def _cont(permis):
    return {'nume': 'Ion Exemplu', 'functie': 'primar', 'instagram': 'ion', 'foto': {'permis': permis, 'credit': 'Ion Exemplu / Instagram'}}


class VedeteTest(unittest.TestCase):
    def _ruleaza(self, stare, postari, permis=True):
        return vedete.ruleaza(stare, [_cont(permis)], lambda n: {'media': {'data': postari}}, lambda u: JPG, ACUM)

    def test_postarea_noua_intra_o_singura_data_cu_poza(self):
        with tempfile.TemporaryDirectory() as d:
            stare = Path(d)
            postari = [_postare('a'), _postare('vechi', '2026-12-01'), _postare('scurt', text='La mulți ani!')]
            self.assertEqual(self._ruleaza(stare, postari), 1)
            el = json.loads((stare / 'coada.json').read_text())[0]
            self.assertIn('Ion Exemplu, primar', el['text_sursa'])
            self.assertEqual(el['tier'], 'T2')
            self.assertTrue((stare / el['foto']['fisier_stare']).is_file())
            self.assertEqual(self._ruleaza(stare, postari), 0)

    def test_fara_acord_nu_se_ia_poza(self):
        with tempfile.TemporaryDirectory() as d:
            self._ruleaza(Path(d), [_postare('a')], permis=False)
            self.assertNotIn('foto', json.loads((Path(d) / 'coada.json').read_text())[0])
            self.assertFalse((Path(d) / 'vedete').exists())

    def test_un_cont_cazut_nu_opreste_restul(self):
        def citeste(nume):
            if nume == 'cazut':
                raise RuntimeError('Graph 400')
            return {'media': {'data': [_postare('b')]}}
        with tempfile.TemporaryDirectory() as d:
            conturi = [{**_cont(True), 'instagram': 'cazut'}, _cont(True)]
            self.assertEqual(vedete.ruleaza(Path(d), conturi, citeste, lambda u: JPG, ACUM), 1)

    def test_prima_foto_din_carusel_nu_clipul(self):
        p = {'media_type': 'CAROUSEL_ALBUM', 'media_url': 'x', 'children': {'data': [
            {'media_type': 'VIDEO', 'media_url': 'v'}, {'media_type': 'IMAGE', 'media_url': 'i'}]}}
        self.assertEqual(vedete.prima_foto(p), 'i')
        self.assertEqual(vedete.prima_foto({'media_type': 'VIDEO', 'media_url': 'v'}), '')

    def test_fotografia_ajunge_la_articol(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(redactie, 'ROOT', Path(d) / 'repo'):
            stare = Path(d) / 'stare'
            stare.mkdir()
            self._ruleaza(stare, [_postare('a')])
            el = json.loads((stare / 'coada.json').read_text())[0]
            propunere = {'articol': {'id': 'x'}}
            tinta = redactie.copiaza_foto(propunere, redactie.ataseaza_foto(propunere, el, stare))
            self.assertEqual(tinta.read_bytes(), JPG)
            self.assertEqual(propunere['articol']['foto']['sursa'], 'https://www.instagram.com/p/a/')

    def test_literele_bold_devin_normale(self):
        el = vedete.element(_cont(False), _postare('a', text='𝐏𝐔𝐆-𝐮𝐥 orașului'), 'acum')
        self.assertIn('PUG-ul orașului', el['text_sursa'])

    def test_lista_are_campurile_cerute(self):
        doc = json.loads(vedete.VEDETE.read_text(encoding='utf-8'))
        for c in doc['conturi']:
            self.assertTrue(c['nume'] and c['functie'] and c['instagram'])
            if (c.get('foto') or {}).get('permis'):
                self.assertTrue(c['foto']['credit'] and c['foto']['acord'])


if __name__ == '__main__':
    unittest.main()
