"""Teste pentru scripts/vocile.py (fără rețea)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import reels  # noqa: E402
import social  # noqa: E402
import vocile  # noqa: E402


class TestVocile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        baza = Path(self.tmp.name)
        self.dir = baza / 'vocile'
        self.dir.mkdir()
        self.stare = baza / 'stare'
        self.stare.mkdir()
        p = mock.patch.object(vocile, 'VOCILE', self.dir)
        p.start()
        self.addCleanup(p.stop)
        (self.dir / 'x.mp4').write_bytes(b'video')

    def tearDown(self):
        self.tmp.cleanup()

    def clip(self, fb='Text. Personaj AI.', ig='Text. 🤖 Personaj AI'):
        (self.dir / 'x.json').write_text(json.dumps({'id': 'x', 'video': 'x.mp4', 'facebook': fb, 'instagram': ig,
                                                       'control': dict.fromkeys(vocile.CONTROL, True)}),
                                         encoding='utf-8')

    def test_cere_eticheta_ai(self):
        self.clip(fb='Fără etichetă')
        with self.assertRaises(SystemExit):
            vocile.citeste_clip('x')

    def test_cere_lista_de_control_bifata(self):
        self.clip()
        cale = self.dir / 'x.json'
        clip = json.loads(cale.read_text(encoding='utf-8'))
        for control in (None, {**clip['control'], 'subtitrari': False}):
            cale.write_text(json.dumps({**clip, 'control': control}), encoding='utf-8')
            with self.assertRaisesRegex(SystemExit, 'subtitrari'):
                vocile.citeste_clip('x')

    def test_publica_o_singura_data(self):
        self.clip()
        pagina = {'id': 'P', 'instagram_business_account': {'id': 'IG'}}
        with mock.patch.object(social, 'deschide_pagina', return_value=(pagina, 't')), \
                mock.patch.object(reels, 'publica_facebook', return_value='fb1') as fb, \
                mock.patch.object(reels, 'publica_instagram', return_value='ig1') as ig:
            self.assertEqual(vocile.publica('x', self.stare, 't'), 0)
            self.assertEqual(vocile.publica('x', self.stare, 't'), 0)
        fb.assert_called_once_with('P', 't', b'video', 'Text. Personaj AI.', '')
        ig.assert_called_once()
        ev = json.loads((self.stare / 'vocile.json').read_text(encoding='utf-8'))
        self.assertEqual(ev['x']['facebook'], 'fb1')
        self.assertEqual(ev['x']['instagram'], 'ig1')

    def test_fara_link_fara_comentariu(self):
        apeluri = []

        def graph(metoda, cale, token, **kw):
            apeluri.append(cale)
            if kw.get('upload_phase') == 'start':
                return {'video_id': 'v', 'upload_url': 'u'}
            if metoda == 'GET':
                return {'status': {'video_status': 'ready'}}
            return {}
        with mock.patch.object(social, 'graph', side_effect=graph), mock.patch.object(reels, '_rupload'):
            reels.publica_facebook('P', 't', b'v', 'd', '', dormi=lambda s: None)
        self.assertNotIn('v/comments', apeluri)

    def test_postare_comuna_doar_la_cerere(self):
        for coautori, asteptat in ((['raeilinca'], '["raeilinca"]'), (None, None)):
            with mock.patch.object(social, 'graph', return_value={'id': 'c', 'uri': 'u', 'status_code': 'FINISHED'}) as g, \
                    mock.patch.object(reels, '_rupload'):
                reels.publica_instagram('IG', 't', b'v', 'd', dormi=lambda s: None, coautori=coautori)
            self.assertEqual(g.call_args_list[0].kwargs.get('collaborators'), asteptat)

    def test_coautorii_din_clip_ajung_la_instagram(self):
        self.clip()
        cale = self.dir / 'x.json'
        cale.write_text(json.dumps({**json.loads(cale.read_text(encoding='utf-8')),
                                    'instagram_coautori': ['raeilinca']}), encoding='utf-8')
        pagina = {'id': 'P', 'instagram_business_account': {'id': 'IG'}}
        with mock.patch.object(social, 'deschide_pagina', return_value=(pagina, 't')), \
                mock.patch.object(reels, 'publica_facebook', return_value='fb1'), \
                mock.patch.object(reels, 'publica_instagram', return_value='ig1') as ig:
            self.assertEqual(vocile.publica('x', self.stare, 't'), 0)
        self.assertEqual(ig.call_args.kwargs['coautori'], ['raeilinca'])

    def test_starea_necitibila_nu_pierde_reelul(self):
        citiri = []

        def graph(metoda, cale, token, **kw):
            if kw.get('upload_phase') == 'start':
                return {'video_id': 'v', 'upload_url': 'u'}
            if metoda == 'GET':
                citiri.append(cale)
                if len(citiri) == 1:
                    raise RuntimeError('Graph 400: cod 100/33 GraphMethodException')
                return {'status': {'video_status': 'ready'}}
            return {}
        with mock.patch.object(social, 'graph', side_effect=graph), mock.patch.object(reels, '_rupload'):
            self.assertEqual(reels.publica_facebook('P', 't', b'v', 'd', '', dormi=lambda s: None), 'v')
        self.assertEqual(len(citiri), 2)

    def test_id_cunoscut_nu_se_reposteaza(self):
        self.clip()
        cale = self.dir / 'x.json'
        cale.write_text(json.dumps({**json.loads(cale.read_text(encoding='utf-8')), 'facebook_id': 'fb0'}),
                        encoding='utf-8')
        pagina = {'id': 'P', 'instagram_business_account': {'id': 'IG'}}
        with mock.patch.object(social, 'deschide_pagina', return_value=(pagina, 't')), \
                mock.patch.object(reels, 'publica_facebook') as fb, \
                mock.patch.object(reels, 'publica_instagram', return_value='ig1'):
            self.assertEqual(vocile.publica('x', self.stare, 't'), 0)
        fb.assert_not_called()
        ev = json.loads((self.stare / 'vocile.json').read_text(encoding='utf-8'))
        self.assertEqual((ev['x']['facebook'], ev['x']['instagram']), ('fb0', 'ig1'))

    def test_clipul_real_e_etichetat(self):
        for f in (Path(__file__).resolve().parents[1] / 'editorial' / 'vocile').glob('*.json'):
            clip = json.loads(f.read_text(encoding='utf-8'))
            self.assertTrue((f.parent / clip['video']).exists())
            for camp in ('facebook', 'instagram'):
                self.assertIn('personaj ai', clip[camp].lower())


if __name__ == '__main__':
    unittest.main()
