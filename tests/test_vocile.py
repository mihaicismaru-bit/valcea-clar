"""Teste pentru scripts/vocile.py (fără rețea)."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import buffer  # noqa: E402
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

    def tiktok(self, creeaza, **campuri):
        self.clip()
        cale = self.dir / 'x.json'
        clip = json.loads(cale.read_text(encoding='utf-8'))
        cale.write_text(json.dumps({**clip, 'tiktok': 'Text. Personaj AI', **campuri}), encoding='utf-8')
        with mock.patch.multiple(buffer, canal=mock.Mock(return_value=('O', 'C')), incarca=mock.Mock(return_value='V'),
                                 creeaza=creeaza):
            cod = vocile.publica_tiktok('x', self.stare, 'k', datetime(2027, 1, 5, 10, tzinfo=timezone.utc))
        return cod, json.loads((self.stare / 'vocile.json').read_text(encoding='utf-8'))['x']

    def test_tiktok_programat_cu_eticheta_ai_si_o_singura_data(self):
        creeaza = mock.Mock(return_value='b1')
        for _ in range(2):
            cod, ev = self.tiktok(creeaza, tiktok_la='2027-01-05T19:00:00+02:00')
            self.assertEqual((cod, ev['tiktok']), (0, 'b1'))
        creeaza.assert_called_once()
        date = creeaza.call_args.args[1]
        self.assertEqual((date['mode'], date['dueAt']), ('customScheduled', '2027-01-05T17:00:00.000Z'))
        self.assertTrue(date['metadata']['tiktok']['isAiGenerated'])

    def test_tiktok_refuzat_se_reia_neclar_nu(self):
        cod, ev = self.tiktok(mock.Mock(side_effect=buffer.Refuzat('coadă plină')))
        self.assertEqual((cod, ev.get('tiktok')), (1, None))
        self.tiktok(mock.Mock(side_effect=buffer.Neclar('fără răspuns')))
        din_nou = mock.Mock()
        cod, ev = self.tiktok(din_nou)
        din_nou.assert_not_called()
        self.assertIn('neclar', ev['tiktok'])

    def test_tiktok_doar_contul_nostru(self):
        canale = [{'id': '1', 'name': 'altcont', 'service': 'tiktok', 'isDisconnected': False},
                  {'id': '2', 'name': 'valceaclar', 'service': 'facebook', 'isDisconnected': False}]
        cere = lambda _k, q, _v=None: ({'account': {'organizations': [{'id': 'O'}]}} if 'account' in q else {'channels': canale})
        with self.assertRaises(buffer.Refuzat):
            buffer.canal('k', cere)
        canale.append({'id': '3', 'name': '@valceaclar', 'service': 'tiktok', 'isDisconnected': False})
        self.assertEqual(buffer.canal('k', cere), ('O', '3'))

    def test_fara_text_tiktok_nu_cere_cheia(self):
        self.clip()
        self.assertEqual(vocile.publica_tiktok('x', self.stare, ''), 0)

    def test_publica_o_singura_data(self):
        self.clip()
        pagina = {'id': 'P', 'instagram_business_account': {'id': 'IG'}}
        with mock.patch.object(social, 'deschide_pagina', return_value=(pagina, 't')), \
                mock.patch.object(reels, 'publica_facebook', return_value='fb1') as fb, \
                mock.patch.object(reels, 'publica_instagram', return_value='ig1') as ig:
            self.assertEqual(vocile.publica('x', self.stare, 't'), 0)
            self.assertEqual(vocile.publica('x', self.stare, 't'), 0)
        fb.assert_called_once_with('P', 't', b'video', 'Text. Personaj AI.', '', ai=True)
        ig.assert_called_once()
        self.assertTrue(ig.call_args.kwargs['ai'])
        ev = json.loads((self.stare / 'vocile.json').read_text(encoding='utf-8'))
        self.assertEqual(ev['x']['facebook'], 'fb1')
        self.assertEqual(ev['x']['instagram'], 'ig1')

    def test_pe_facebook_cel_mult_un_clip_pe_saptamana(self):
        self.clip()
        acum = datetime(2027, 1, 5, 10, tzinfo=timezone.utc)
        pagina = {'id': 'P', 'instagram_business_account': {'id': 'IG'}}
        for zile, asteptat in ((5, 0), (8, 1)):
            vechi = {'alt': {'facebook': 'f0', 'publicat': (acum - timedelta(days=zile)).isoformat()}}
            (self.stare / 'vocile.json').write_text(json.dumps(vechi), encoding='utf-8')
            with mock.patch.object(social, 'deschide_pagina', return_value=(pagina, 't')), \
                    mock.patch.object(reels, 'publica_facebook', return_value='fb1') as fb, \
                    mock.patch.object(reels, 'publica_instagram', return_value='ig1') as ig:
                for _ in range(2):
                    self.assertEqual(vocile.publica('x', self.stare, 't', acum), 0)
            self.assertEqual((fb.call_count, ig.call_count), (asteptat, 1))

    def test_eticheta_ai_oficiala_doar_la_cerere(self):
        def trimise(ai):
            apeluri = []

            def graph(metoda, cale, token, **kw):
                apeluri.append((cale, kw))
                return {'video_id': 'v', 'upload_url': 'u', 'id': 'c', 'uri': 'u', 'status_code': 'FINISHED',
                        'status': {'video_status': 'ready'}}
            with mock.patch.object(social, 'graph', side_effect=graph), mock.patch.object(reels, '_rupload'):
                reels.publica_facebook('P', 't', b'v', 'd', '', dormi=lambda s: None, ai=ai)
                reels.publica_instagram('IG', 't', b'v', 'd', dormi=lambda s: None, ai=ai)
            return [c for c, kw in apeluri if kw.get('is_ai_generated') == 'true']
        self.assertEqual(trimise(True), ['P/video_reels', 'IG/media'])
        self.assertEqual(trimise(False), [])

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

    def test_incarcare_refuzata_ia_videoclipul_de_pe_site(self):
        apeluri = []

        def graph(metoda, cale, token, **k):
            apeluri.append((cale, k))
            return {'id': 'X', 'uri': 'u', 'status_code': 'FINISHED'}
        refuz = RuntimeError('HTTP 400')
        with mock.patch.object(social, 'graph', side_effect=graph), \
                mock.patch.object(social, 'pagina_live', return_value=True), \
                mock.patch.object(reels, '_rupload', side_effect=refuz):
            reels.publica_instagram('IG', 't', b'v', 'd', dormi=lambda s: None, adresa='https://x/v.mp4')
            self.assertEqual(apeluri[1][1]['video_url'], 'https://x/v.mp4')
            with self.assertRaises(RuntimeError):
                reels.publica_instagram('IG', 't', b'v', 'd', dormi=lambda s: None)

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
        self.assertTrue(ig.call_args.kwargs['adresa'].startswith('https://') and ig.call_args.kwargs['adresa'].endswith('.mp4'))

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
