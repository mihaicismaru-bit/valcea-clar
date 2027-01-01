"""Teste pentru scripts/reels.py (fără rețea, fără randare video)."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import reels  # noqa: E402
import social  # noqa: E402


def articol(id_, sectiune='UTIL', ore_in_urma=1):
    pub = (datetime.now(timezone.utc) - timedelta(hours=ore_in_urma)).replace(microsecond=0)
    return {'id': id_, 'headline': f'Titlu {id_}', 'dek': 'Prima propoziție din dek, destul de lungă. A doua.',
            'section': sectiune, 'url': f'https://valceaclar.ro/stiri/{id_}/', 'published': pub.isoformat(),
            'facebook': 'Text Facebook', 'instagram': 'Text pentru Instagram, cu o propoziție bună. Și încă una, la fel de clară.'}


class TestReels(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        baza = Path(self.tmp.name)
        self.social_dir = baza / 'social'
        self.social_dir.mkdir()
        self.stare = baza / 'stare'
        self.stare.mkdir()
        self.cfg = baza / 'reels.json'
        for p in (mock.patch.object(social, 'SOCIAL', self.social_dir), mock.patch.object(reels, 'CONFIG', self.cfg),
                  mock.patch.object(reels, 'e_noapte', return_value=False)):
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def scrie(self, art):
        (self.social_dir / f'{art["id"]}.json').write_text(json.dumps(art, ensure_ascii=False), encoding='utf-8')

    def test_ordine_urgente_intai_apoi_noi(self):
        self.scrie(articol('a-util', 'UTIL', 6))
        self.scrie(articol('b-urgente', 'URGENȚE', 5))
        self.scrie(articol('c-vechi', 'URGENȚE', 50))
        self.scrie(articol('d-facut', 'URGENȚE', 1))
        ids = [a['id'] for a in reels.candidati({'d-facut': {'publicat': '2026-12-11T10:00:00+00:00'}},
                                                 datetime.now(timezone.utc))]
        self.assertEqual(ids, ['b-urgente', 'a-util'])

    def test_evenimentele_concrete_intai(self):
        self.assertEqual(reels.interes({'headline': 'Incendiu la o casă din Voicești'}), 0)
        self.assertEqual(reels.interes({'headline': 'ISU Vâlcea: 92 de misiuni în 48 de ore'}), 2)
        self.assertEqual(reels.interes({'headline': 'Cadastrul din Bujoreni, finalizat'}), 1)

    def test_limita_pe_zi(self):
        acum = datetime(2026, 12, 11, 20, 0, tzinfo=timezone.utc)
        ev = {'x': {'publicat': '2026-12-11T08:00:00+00:00'}, 'y': {'publicat': '2026-12-10T22:30:00+00:00'},
              'z': {'publicat': '2026-12-10T12:00:00+00:00'}}
        self.assertEqual(reels.facute_azi(ev, acum), 2)  # 22:30 UTC = 00:30 pe 11 în România

    def test_aceeasi_fotografie_trece_la_stirea_urmatoare(self):
        self.cfg.write_text('{"activ": true, "max_pe_zi": 4}', encoding='utf-8')
        self.scrie(articol('a-repetata', 'URGENȚE'))
        self.scrie(articol('b-noua'))
        acum = datetime.now(timezone.utc)
        poze = {'a-repetata': (b'poza1', {}), 'b-noua': (b'poza2', {})}
        ev = {'vechi': {'publicat': (acum - timedelta(hours=5)).isoformat(),
                        'foto': reels.hashlib.sha1(b'poza1').hexdigest()}}
        (self.stare / 'reels.json').write_text(json.dumps(ev), encoding='utf-8')

        def randeaza(art, foto, cale):
            cale.write_bytes(b'video')
            return {'durata': 10}
        with mock.patch.dict(sys.modules, {'reels_video': mock.Mock(randeaza=randeaza)}), \
                mock.patch.object(reels, 'foto_reala', side_effect=lambda art: poze[art['id']]), \
                mock.patch.object(reels, 'locuri', return_value=4), \
                mock.patch.object(social, 'pagina_live', return_value=True), \
                mock.patch.object(social, 'deschide_pagina', return_value=({'id': 'P'}, 't')), \
                mock.patch.object(reels, 'reel_facebook', return_value='fb1') as fb:
            reels.posteaza(self.stare, 'tok', self.stare / 'v')
        self.assertEqual(fb.call_args.args[3]['id'], 'b-noua')
        dupa = json.loads((self.stare / 'reels.json').read_text(encoding='utf-8'))
        self.assertTrue(dupa['a-repetata']['foto_repetata'])
        self.assertIn('foto', dupa['b-noua'])
        self.assertEqual(reels.candidati(dupa, acum), [])  # nu mai pornește degeaba pauza de 40 de minute

    def test_fotografia_veche_se_poate_refolosi(self):
        acum = datetime.now(timezone.utc)
        ev = {'v': {'publicat': (acum - timedelta(hours=49)).isoformat(), 'foto': 'x'}}
        self.assertEqual(reels.foto_recente(ev, acum), set())

    def test_noaptea_nu_publica(self):
        self.cfg.write_text('{"activ": true}', encoding='utf-8')
        self.scrie(articol('a'))
        with mock.patch.object(reels, 'e_noapte', return_value=True), mock.patch.object(reels, 'fa_video') as fa:
            reels.posteaza(self.stare, 'tok', self.stare / 'v')
            self.assertFalse(reels.mai_sunt(self.stare, datetime.now(timezone.utc)))
        fa.assert_not_called()

    def test_pauza_intre_doua_reels(self):
        self.cfg.write_text('{"activ": true, "max_pe_zi": 4}', encoding='utf-8')
        self.scrie(articol('a'))
        acum = datetime.now(timezone.utc)
        for minute, chemat in ((10, False), (41, True)):
            (self.stare / 'reels.json').write_text(
                json.dumps({'z': {'publicat': (acum - timedelta(minutes=minute)).isoformat()}}), encoding='utf-8')
            with mock.patch.object(social, 'pagina_live', return_value=True), \
                    mock.patch.object(reels, 'locuri', return_value=4), \
                    mock.patch.object(reels, 'fa_video', return_value=None) as fa:
                reels.posteaza(self.stare, 'tok', self.stare / 'v')
            self.assertEqual(fa.called, chemat)

    def test_locurile_se_deschid_pe_ture(self):
        la = lambda ora, maxim=4: reels.locuri(datetime(2026, 12, 24, ora - 2, 5, tzinfo=timezone.utc), maxim)
        self.assertEqual([la(8), la(10), la(12), la(16), la(20)], [1, 1, 2, 3, 4])
        self.assertEqual([la(8, 1), la(8, 2), la(12, 2), la(20, 2)], [1, 1, 1, 2])
        self.assertEqual([la(8, 6), la(12, 6), la(16, 6), la(20, 6)], [2, 3, 5, 6])

    def test_proaspata_intai_iar_evenimentul_nu_asteapta_tura(self):
        self.scrie({**articol('incendiu-vechi', 'URGENȚE', 10), 'headline': 'Incendiu la Voicești'})
        self.scrie(articol('taxa-noua', 'UTIL', 1))
        acum = datetime.now(timezone.utc)
        self.assertEqual([a['id'] for a in reels.candidati({}, acum)], ['taxa-noua', 'incendiu-vechi'])
        with mock.patch.object(reels, 'locuri', return_value=1), mock.patch.object(reels, 'facute_azi', return_value=1):
            self.assertEqual(reels.de_publicat({}, acum, 4), [])
            self.scrie({**articol('incendiu-nou', 'URGENȚE', 1), 'headline': 'Incendiu la Horezu'})
            self.assertEqual([a['id'] for a in reels.de_publicat({}, acum, 4)], ['incendiu-nou'])

    def test_mai_sunt_pana_la_limita_zilei(self):
        self.cfg.write_text('{"activ": true, "max_pe_zi": 1}', encoding='utf-8')
        acum = datetime.now(timezone.utc)
        self.assertFalse(reels.mai_sunt(self.stare, acum))
        self.scrie(articol('a'))
        self.assertTrue(reels.mai_sunt(self.stare, acum))
        (self.stare / 'reels.json').write_text(json.dumps({'z': {'publicat': acum.isoformat()}}), encoding='utf-8')
        self.assertFalse(reels.mai_sunt(self.stare, acum))

    def test_oprit_nu_face_nimic(self):
        self.cfg.write_text('{"activ": false}', encoding='utf-8')
        self.scrie(articol('a'))
        with mock.patch.object(reels, 'fa_video') as fa:
            reels.posteaza(self.stare, 'tok', self.stare / 'v')
        fa.assert_not_called()

    def test_fara_foto_reala_sare(self):
        self.cfg.write_text('{"activ": true}', encoding='utf-8')
        self.scrie(articol('a'))
        with mock.patch.object(social, 'pagina_live', return_value=True), \
                mock.patch.object(reels, 'fa_video', return_value=None), \
                mock.patch.object(social, 'deschide_pagina') as pagina:
            reels.posteaza(self.stare, 'tok', self.stare / 'v')
        pagina.assert_not_called()
        self.assertTrue(json.loads((self.stare / 'reels.json').read_text())['a']['fara_foto'])

    def test_tiktok_doar_cand_e_pornit_si_desparte_erorile(self):
        self.scrie(articol('a'))
        video = self.stare / 'a.mp4'
        video.write_bytes(b'mp4')
        for pornit in (False, True):
            self.cfg.write_text(json.dumps({'activ': True, 'tiktok': pornit}), encoding='utf-8')
            (self.stare / 'reels.json').unlink(missing_ok=True)
            with mock.patch.object(social, 'pagina_live', return_value=True), \
                    mock.patch.object(reels, 'fa_video', return_value=(video, {'credit': 'Foto: X'})), \
                    mock.patch.object(social, 'deschide_pagina', return_value=({'id': 'P'}, 't')), \
                    mock.patch.object(reels, 'reel_facebook', side_effect=RuntimeError('Graph 500')), \
                    mock.patch.dict('os.environ', BUFFER_API_KEY='k'), \
                    mock.patch.multiple(reels.buffer, canal=mock.Mock(return_value=('O', 'C')),
                                        incarca=mock.Mock(return_value='V'), creeaza=mock.Mock(return_value='b1')):
                reels.posteaza(self.stare, 'tok', self.stare / 'v', fortat='a')
                chemat = reels.buffer.creeaza
                self.assertEqual(chemat.called, pornit)
            e = json.loads((self.stare / 'reels.json').read_text(encoding='utf-8'))['a']
            self.assertEqual((e['eroare'], e.get('tiktok')), ('Graph 500', 'b1' if pornit else None))
        self.assertFalse(chemat.call_args.args[1]['metadata']['tiktok']['isAiGenerated'])

    def test_legenda_tiktok(self):
        art = {**articol('a'), 'instagram': 'Text. Lista completă: link în bio. #a #b #c #d #e #f'}
        self.assertEqual(reels.legenda_tiktok(art, 'Foto: X'), f'Text. Lista completă: valceaclar.ro.\n\n{social.NOTA_AI}\n\nFoto: X.\n\n#a #b #c #d #e')
        for text in ('Text. #a', 'Text. Link în bio. #a'):
            art['instagram'] = text
            self.assertEqual(reels.legenda_tiktok(art, ''), f'Text.\n\nArticolul complet: valceaclar.ro\n\n{social.NOTA_AI}\n\n#a')

    def test_eticheta_tiktok(self):
        art = articol('a')
        with mock.patch.object(reels, 'PREGATITE', self.stare):
            self.assertFalse(reels.eticheta_tiktok({**art, 'instagram': 'Știre despre AI.'}))  # fotografie reală
            (self.stare / 'a.mp4').write_bytes(b'mp4')
            self.assertTrue(reels.eticheta_tiktok(art))  # videoclip pregătit care nu spune ce este
            self.assertFalse(reels.eticheta_tiktok({**art, 'video_ai': False}))

    def test_nota_ai_doar_la_stiri(self):
        art = {**articol('a'), 'reel': 'Reel.', 'instagram': 'Insta.'}
        for legenda in (reels.legenda_facebook, reels.legenda_instagram, reels.legenda_tiktok):
            self.assertIn(social.NOTA_AI, legenda(art, ''))
            self.assertNotIn(social.NOTA_AI, legenda({**art, 'url': ''}, ''))

    def test_publica_pe_ambele_retele(self):
        self.cfg.write_text('{"activ": true}', encoding='utf-8')
        self.scrie(articol('a'))
        video = self.stare / 'a.mp4'
        video.write_bytes(b'mp4')
        apeluri = []

        def graph(metoda, cale, token, **p):
            apeluri.append((metoda, cale, p.get('upload_phase') or p.get('media_type') or p.get('fields')))
            if cale.endswith('video_reels') and p.get('upload_phase') == 'start':
                return {'video_id': 'v1', 'upload_url': 'https://rupload.facebook.com/video-upload/v26.0/v1'}
            if cale == 'v1':
                return {'status': {'video_status': 'ready'}}
            if cale == 'ig/media':
                return {'id': 'c1', 'uri': 'https://rupload.facebook.com/ig-api-upload/v26.0/c1'}
            if cale == 'c1':
                return {'status_code': 'FINISHED'}
            if cale == 'ig/media_publish':
                return {'id': 'm1'}
            return {'success': True, 'id': 'x'}

        with mock.patch.object(social, 'pagina_live', return_value=True), \
                mock.patch.object(reels, 'fa_video', return_value=(video, {'credit': 'Foto: ISU Vâlcea'})), \
                mock.patch.object(social, 'deschide_pagina', return_value=({'id': 'pg', 'instagram_business_account': {'id': 'ig'}}, 'ptok')), \
                mock.patch.object(social, 'graph', side_effect=graph), \
                mock.patch.object(reels, '_rupload', return_value={'success': True}) as up:
            reels.posteaza(self.stare, 'tok', self.stare / 'v')
        e = json.loads((self.stare / 'reels.json').read_text())['a']
        self.assertEqual((e['facebook'], e['instagram']), ('v1', 'm1'))
        self.assertIn('publicat', e)
        self.assertEqual(up.call_count, 2)
        self.assertIn(('POST', 'v1/comments', None), apeluri)

    def ruleaza_refuz(self, ig, minute=0):
        """O rulare la `minute` după refuz; întoarce evidența și apelurile (Facebook, Instagram, TikTok)."""
        cale = self.stare / 'reels.json'
        if minute:
            ev = json.loads(cale.read_text(encoding='utf-8'))
            ev['a']['instagram_refuz'] = (datetime.now(timezone.utc) - timedelta(minutes=minute)).isoformat()
            cale.write_text(json.dumps(ev), encoding='utf-8')
        video = self.stare / 'a.mp4'
        video.write_bytes(b'mp4')
        pagina = {'id': 'P', 'instagram_business_account': {'id': 'IG'}}
        with mock.patch.object(social, 'pagina_live', return_value=True), \
                mock.patch.object(reels, 'fa_video', return_value=(video, {'credit': 'Foto: X'})), \
                mock.patch.object(social, 'deschide_pagina', return_value=(pagina, 't')), \
                mock.patch.object(reels, 'reel_facebook', return_value='fb1') as fb, \
                mock.patch.object(reels, 'reel_instagram', side_effect=ig) as insta, \
                mock.patch.object(reels.buffer, 'publica') as tiktok:
            reels.posteaza(self.stare, 'tok', self.stare / 'v')
        return json.loads(cale.read_text(encoding='utf-8'))['a'], (fb.call_count, insta.call_count, tiktok.call_count)

    def test_instagram_refuzat_se_reia_doar_acolo(self):
        self.cfg.write_text('{"activ": true, "max_pe_zi": 1, "tiktok": true}', encoding='utf-8')
        self.scrie(articol('a'))
        refuz = reels.IncarcareRefuzata('HTTP 400')
        e, apeluri = self.ruleaza_refuz(refuz)
        self.assertEqual((e['facebook'], 'publicat' in e, 'instagram' in e, apeluri), ('fb1', True, False, (1, 1, 1)))
        self.assertTrue(reels.mai_sunt(self.stare, datetime.now(timezone.utc)))
        self.assertEqual(self.ruleaza_refuz(refuz)[1], (0, 0, 0))  # prea devreme
        publicat = e['publicat']
        e, apeluri = self.ruleaza_refuz(refuz, 41)
        self.assertEqual((e['reluari_ig'], apeluri), (1, (0, 1, 0)))
        e, apeluri = self.ruleaza_refuz(['ig1'], 41)
        self.assertEqual((e['instagram'], e['publicat'], apeluri), ('ig1', publicat, (0, 1, 0)))
        self.assertNotIn('instagram_refuz', e)
        self.assertFalse(reels.mai_sunt(self.stare, datetime.now(timezone.utc)))

    def test_reluarile_pe_instagram_au_limite(self):
        self.scrie(articol('a'))
        self.scrie(articol('veche', ore_in_urma=30))
        acum = datetime.now(timezone.utc)
        refuz = {'facebook': 'f', 'instagram_refuz': (acum - timedelta(hours=1)).isoformat()}
        ids = lambda ev: [a['id'] for a in reels.de_reluat_ig(ev, acum)]
        self.assertEqual(ids({'a': refuz, 'veche': refuz, 'stearsa': refuz}), ['a'])
        self.assertEqual(ids({'a': {**refuz, 'reluari_ig': reels.MAX_RELUARI_IG}}), [])
        # refuzurile de dinaintea reluării automate nu au `instagram_refuz` și rămân nepublicate
        self.assertEqual(ids({'a': {'facebook': 'f', 'incercari': 2, 'eroare': 'Încărcarea video a eșuat: HTTP 400'}}), [])

    def test_eroare_neclara_la_reluare_nu_se_repeta(self):
        self.cfg.write_text('{"activ": true}', encoding='utf-8')
        self.scrie(articol('a'))
        self.ruleaza_refuz(reels.IncarcareRefuzata('HTTP 400'))
        e, _ = self.ruleaza_refuz(RuntimeError('Graph 500'), 41)
        self.assertNotIn('instagram_refuz', e)
        self.assertEqual(e['eroare'], 'Graph 500')

    def test_legende_cu_credit_fara_link_in_text_fb(self):
        art = articol('a')
        self.assertEqual(reels.legenda_facebook(art, 'Foto: ISU Vâlcea'),
                         f'Text Facebook\n\n{social.NOTA_AI}\n\nFoto: ISU Vâlcea.\n\n{social.CHEMARE_FB}')
        self.assertIn('@valceaclar', reels.legenda_instagram(art, ''))
        self.assertIn('link în bio', reels.legenda_instagram(art, ''))

    def test_videoclip_pregatit_cu_textul_lui(self):
        art = {**articol('urare'), 'reel': 'Crăciun fericit!'}
        with mock.patch.object(reels, 'PREGATITE', self.stare):
            (self.stare / 'urare.mp4').write_bytes(b'video')
            cale, meta = reels.fa_video(art, self.stare / 'v')
        self.assertEqual(cale.read_bytes(), b'video')
        self.assertEqual(reels.legenda_facebook(art, meta['credit']), f'Crăciun fericit!\n\n{social.NOTA_AI}\n\nFoto: Vâlcea Clar.')
        self.assertNotIn(reels.PREFIX_SERIE, reels.legenda_instagram(art, ''))

    def test_rezumat_oprit_si_devreme(self):
        self.cfg.write_text('{"rezumat_activ": false}', encoding='utf-8')
        with mock.patch.object(reels, 'fa_rezumat') as fa:
            reels.rezumat(self.stare, 'tok', self.stare / 'v')
        fa.assert_not_called()
        self.cfg.write_text('{"rezumat_activ": true}', encoding='utf-8')
        dimineata = datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc)
        with mock.patch.object(reels, 'datetime', wraps=datetime) as dt, \
                mock.patch.object(reels, 'fa_rezumat') as fa:
            dt.now.return_value = dimineata
            reels.rezumat(self.stare, 'tok', self.stare / 'v')
        fa.assert_not_called()

    def test_stiri_rezumat_ultimele_24_ore(self):
        self.scrie(articol('a-util', 'UTIL', 2))
        self.scrie(articol('b-urg', 'URGENȚE', 20))
        self.scrie(articol('c-vechi', 'URGENȚE', 30))
        ids = [a['id'] for a in reels.stiri_rezumat(datetime.now(timezone.utc))]
        self.assertEqual(ids, ['b-urg', 'a-util'])

    def test_legende_rezumat(self):
        from datetime import date
        fb, ig = reels.legende_rezumat([{'titlu': 'Parcul Capela intră în lucru', 'loc': 'Râmnicu Vâlcea'}],
                                       date(2026, 12, 11))
        self.assertTrue(fb.startswith('Vâlcea, pe scurt · 11 decembrie'))
        self.assertIn('• Parcul Capela intră în lucru (Râmnicu Vâlcea)', fb)
        self.assertIn('link în bio', ig)


try:
    import PIL  # noqa: F401
    import reels_video
    ARE_PIL = True
except ImportError:
    ARE_PIL = False


@unittest.skipUnless(ARE_PIL, 'fără Pillow')
class TestNoapte(unittest.TestCase):
    def test_ora_romaniei(self):
        la = lambda ora: reels.e_noapte(datetime(2026, 12, 23, ora, 30, tzinfo=timezone.utc))
        self.assertEqual([la(4), la(5), la(20), la(21)], [True, False, False, True])


class TestText(unittest.TestCase):
    def test_propozitii(self):
        art = articol('a')
        art['headline'] = 'Text pentru Instagram, cu o propoziție bună.'
        p = reels_video.propozitii(art)
        self.assertEqual(p[0], 'Și încă una, la fel de clară.')
        self.assertLessEqual(len(p), 3)

    def test_fara_ai_fara_trunchieri(self):
        import reels_rezumat
        s = reels_rezumat.fara_ai(articol('a'))
        self.assertTrue(s['puncte'])
        self.assertFalse(any(p.endswith('…') for p in s['puncte']))

    def test_condenseaza_cade_pe_varianta_fara_ai(self):
        import reels_rezumat
        client = mock.Mock()
        client.messages.create.side_effect = RuntimeError('fără credit')
        s = reels_rezumat.condenseaza([articol('a')], client)
        self.assertEqual(s[0]['titlu'], 'Titlu a')

    def test_plan_durata(self):
        total = sum(s['durata'] for s in reels_video.plan(articol('a')))
        self.assertTrue(7 <= total <= 12, total)


if __name__ == '__main__':
    unittest.main()
