"""Teste pentru scripts/social.py (fără rețea)."""
import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import social  # noqa: E402

try:
    import PIL  # noqa: F401
    ARE_PIL = True
except ImportError:  # workflow-urile de publicare nu instalează Pillow; quality și PR validation da
    ARE_PIL = False


def articol(id_, ore_in_urma=1):
    pub = (datetime.now(timezone.utc) - timedelta(hours=ore_in_urma)).replace(microsecond=0)
    return {
        'id': id_, 'headline': 'Apa se oprește marți în cartierul Ostroveni pentru lucrări la rețea',
        'dek': 'Apavil anunță întreruperea furnizării între orele 9 și 15 pe patru străzi.',
        'section': 'Utilități', 'url': f'https://valceaclar.ro/stiri/{id_}/',
        'published': pub.isoformat(), 'facebook': 'Text Facebook', 'instagram': 'Text Instagram',
    }


class TestSocial(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        baza = Path(self.tmp.name)
        self.social_dir = baza / 'social'
        self.social_dir.mkdir()
        self.stare = baza / 'stare'
        self.stare.mkdir()
        self.patch = mock.patch.object(social, 'SOCIAL', self.social_dir)
        self.patch.start()
        self.retele = baza / 'retele.json'
        p = mock.patch.object(social, 'RETELE', self.retele)
        p.start()
        self.addCleanup(p.stop)

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def scrie(self, art):
        (self.social_dir / f'{art["id"]}.json').write_text(json.dumps(art), encoding='utf-8')

    @unittest.skipUnless(ARE_PIL, 'Pillow lipsește')
    def test_carduri_canon_cu_si_fara_foto(self):
        import io
        from PIL import Image
        import social_vizual as sv
        buf = io.BytesIO()
        Image.effect_noise((1600, 1100), 80).convert('RGB').save(buf, 'JPEG')
        foto = (buf.getvalue(), {'tip': 'context', 'credit': 'X / Wikimedia Commons, CC0', 'marcaj': 'FOTO DE CONTEXT · Brezoi, 2017'})
        for f, marime in ((sv.card_facebook, (1200, 1500)), (sv.card_instagram, (1080, 1350))):
            for x in (foto, None):
                cale = sv.salveaza(f(articol('a1'), x), self.stare / 'c.jpg')
                with Image.open(cale) as img:
                    self.assertEqual(img.size, marime)

    @unittest.skipUnless(ARE_PIL, 'Pillow lipsește')
    def test_alege_foto_ordinea_si_ilustratia_doar_unde_e_voie(self):
        import social_vizual as sv
        art = dict(articol('a1'), whitelist=True, sursa_url='https://isu.ro/x', surse=[{'name': 'ISU Vâlcea — știrea', 'url': 'https://isu.ro/x'}])
        html = '<meta property="og:image" content="/img/foto.jpg">'
        self.assertEqual(sv.og_image(html, 'https://isu.ro/x'), 'https://isu.ro/img/foto.jpg')
        self.assertIsNone(sv.og_image('<meta property="og:image" content="/logo.png">', 'https://isu.ro/'))
        self.assertIsNone(sv.og_image('<meta property="og:image" content="/storage/cjvalcea-noimg.jpg">', 'https://cjvalcea.ro/'))
        with mock.patch.object(sv, '_imagine_buna', return_value=True):
            foto = sv.alege_foto(art, descarca=lambda u, *a: html.encode() if u.endswith('/x') else b'jpg',
                                 genereaza=lambda a: self.fail('nu trebuia ilustrație'))
        self.assertEqual(foto[1]['tip'], 'oficiala')
        self.assertEqual(foto[1]['credit'], 'Foto: ISU Vâlcea')
        urgenta = dict(articol('a2'), section='URGENȚE')
        self.assertIsNone(sv.ilustratie(urgenta, cheie='k', trimite=lambda u, c: self.fail('nu trebuia apel')))
        import base64
        util = dict(articol('a3'), section='UTIL')
        r = sv.ilustratie(util, cheie='k', trimite=lambda u, c: {'candidates': [{'content': {'parts': [
            {'inlineData': {'data': base64.b64encode(b'img').decode()}}]}}]})
        self.assertEqual(r[0], b'img')
        self.assertEqual(r[1]['marcaj'], 'ILUSTRAȚIE')
        self.assertIn('no people', sv.prompt_ilustratie(util))

    def test_facebook_postare_cu_foto_si_link(self):
        apeluri = []
        def fals(metoda, cale, token, **p):
            apeluri.append((cale, p))
            return {'id': 'F1', 'post_id': 'P_F1'}
        art = dict(articol('a1'), credit_foto='Foto: ISU Vâlcea')
        with mock.patch.object(social, 'graph', fals):
            self.assertEqual(social.posteaza_facebook('P1', 't', art, 'https://raw/x-fb.jpg'), 'P_F1')
        cale, p = apeluri[0]
        self.assertEqual(cale, 'P1/photos')
        self.assertNotIn('https://', p['caption'])  # linkul nu stă în text
        self.assertIn('Foto: ISU Vâlcea', p['caption'])
        self.assertIn(art['dek'], p['caption'])
        cale, p = apeluri[1]
        self.assertEqual(cale, 'P_F1/comments')
        self.assertIn('https://valceaclar.ro/stiri/a1/', p['message'])

    def test_facebook_chemare_si_fara_repetitie(self):
        art = dict(articol('a1'), facebook='Drumul din Brezoi se închide luni, 5 ianuarie.',
                   paragraphs=['Drumul din Brezoi se închide luni, 5 ianuarie.', 'Se redeschide pe 9 ianuarie.'])
        text = social.text_facebook(art)
        self.assertEqual(text.count('Drumul din Brezoi'), 1)
        self.assertIn('Se redeschide', text)
        self.assertTrue(text.endswith(social.CHEMARE_FB))
        self.assertLess(text.index(social.NOTA_AI), text.index('Se redeschide'))  # înaintea articolului, nu la final
        art['paragraphs'][0] = 'Drumul din Brezoi se închide luni, 5 ianuarie, la ora 10.'  # o cifră în plus: rămâne
        self.assertIn('la ora 10', social.text_facebook(art))

    def test_ghid_in_comentariu_doar_unde_se_potriveste(self):
        self.assertIn('/unde-iesim/', social.comentariu_facebook(dict(articol('a1'), section='SPORT')))
        for sectiune in ('SIGURANȚĂ', 'URGENȚE', 'SĂNĂTATE'):
            self.assertNotIn('/unde-iesim/', social.comentariu_facebook(dict(articol('a1'), section=sectiune)))

    def test_de_postat_filtreaza(self):
        self.scrie(articol('nou'))
        self.scrie(articol('vechi', ore_in_urma=100))
        self.scrie(articol('gata'))
        self.scrie(articol('epuizat'))
        postate = {'gata': {'facebook': 'x', 'instagram': 'y'}, 'epuizat': {'incercari': 3}}
        ids = [a['id'] for a in social.de_postat(postate, datetime.now(timezone.utc))]
        self.assertEqual(ids, ['nou'])

    def test_instagram_foto_oprit(self):
        self.retele.write_text('{"instagram_foto": false}', encoding='utf-8')
        self.scrie(articol('a1'))
        self.scrie(articol('a2'))
        postate = {'a1': {'facebook': 'x'}}
        self.assertEqual([a['id'] for a in social.de_postat(postate, datetime.now(timezone.utc))], ['a2'])

        def fals(metoda, cale, token, **p):
            if cale == 'me/accounts':
                raise RuntimeError('Graph 400: cod 100/None OAuthException')
            if cale == 'me':
                return {'id': 'P1', 'name': 'Vâlcea Clar', 'instagram_business_account': {'id': 'IG1'}}
            if cale == 'P1/feed':
                return {'id': 'P1_99'}
            if cale == 'P1_99/comments':
                return {'id': 'C99'}
            raise AssertionError(cale)

        with mock.patch.object(social, 'graph', fals), mock.patch.object(social, 'pagina_live', return_value=True):
            social.posteaza(self.stare, 'tok', 'o/r')
        postate = json.loads((self.stare / 'postate.json').read_text())
        self.assertEqual(postate['a2']['facebook'], 'P1_99')
        self.assertNotIn('instagram', postate['a2'])

    def test_ilustratia_primeste_eticheta_ai_iar_fotografia_nu(self):
        for reusita in (True, False):
            for tip in ('ilustratie', 'context'):
                shutil.rmtree(self.stare / 'carduri', ignore_errors=True)
                (self.stare / 'postate.json').unlink(missing_ok=True)
                self.scrie(articol('a1'))
                (self.stare / 'carduri').mkdir(parents=True)
                (self.stare / 'carduri/a1.json').write_text(json.dumps({'tip': tip, 'credit': 'c'}), encoding='utf-8')
                etichete = []

                def fals(metoda, cale, token, **p):
                    if cale == 'me/accounts':
                        raise RuntimeError('token de pagină')
                    if cale == 'me':
                        return {'id': 'P1', 'name': 'Vâlcea Clar'}
                    if cale == 'P1/photos':
                        return {'id': '9', 'post_id': 'P1_9'}
                    if cale == 'P1_9' and metoda == 'POST':
                        etichete.append((p['is_ai_generated'], p['_baza']))
                        if not reusita:
                            raise RuntimeError('Graph 400')
                        return {'success': True}
                    return {'id': 'x'}

                with mock.patch.object(social, 'graph', fals), mock.patch.object(social, 'pagina_live', return_value=True):
                    social.posteaza(self.stare, 'tok', 'o/r')
                e = json.loads((self.stare / 'postate.json').read_text())['a1']
                self.assertEqual(e['facebook'], 'P1_9')  # o etichetă nereușită nu repetă postarea
                self.assertNotIn('eroare', e)
                self.assertEqual(etichete, [('true', social.GRAPH_ETICHETA)] if tip == 'ilustratie' else [])

    def test_posteaza_fb_si_ig(self):
        self.scrie(articol('a1'))
        apeluri = []

        def fals(metoda, cale, token, **p):
            apeluri.append((metoda, cale, p))
            if cale == 'me/accounts':
                raise RuntimeError('Graph 400: cod 100/None OAuthException')  # token de pagină
            if cale == 'me':
                return {'id': 'P1', 'name': 'Vâlcea Clar', 'instagram_business_account': {'id': 'IG1'}}
            if cale == 'P1/feed':
                return {'id': 'P1_99'}
            if cale == 'P1_99/comments':
                return {'id': 'C99'}
            if cale == 'IG1/media':
                return {'id': 'C1'}
            if cale == 'C1':
                return {'status_code': 'FINISHED'}
            if cale == 'IG1/media_publish':
                return {'id': 'M1'}
            raise AssertionError(cale)

        with mock.patch.object(social, 'graph', fals), mock.patch.object(social, 'pagina_live', return_value=True):
            social.posteaza(self.stare, 'tok', 'o/r')
        postate = json.loads((self.stare / 'postate.json').read_text())
        self.assertEqual(postate['a1']['facebook'], 'P1_99')
        self.assertEqual(postate['a1']['instagram'], 'M1')
        media = [p for m, c, p in apeluri if c == 'IG1/media'][0]
        self.assertEqual(media['image_url'], 'https://raw.githubusercontent.com/o/r/redactie-stare/carduri/a1.jpg')
        feed = [p for m, c, p in apeluri if c == 'P1/feed'][0]
        self.assertNotIn('link', feed)
        comentariu = [p for m, c, p in apeluri if c == 'P1_99/comments'][0]
        self.assertIn('https://valceaclar.ro/stiri/a1/', comentariu['message'])

    def test_inlocuieste_sterge_si_permite_repostarea(self):
        self.scrie(articol('a1'))
        (self.stare / 'postate.json').write_text(json.dumps(
            {'a1': {'incercari': 1, 'facebook': 'P1_99', 'instagram': 'M1'}}), encoding='utf-8')
        sterse = []

        def fals(metoda, cale, token, **p):
            if cale == 'me/accounts':
                raise RuntimeError('Graph 400: cod 100/None OAuthException')
            if cale == 'me':
                return {'id': 'P1', 'name': 'Vâlcea Clar'}
            if metoda == 'DELETE' and cale == 'P1_99':
                sterse.append(cale)
                return {'success': True}
            if metoda == 'DELETE' and cale == 'M1':
                raise RuntimeError('Graph 400: cod 100/33 OAuthException')
            raise AssertionError(cale)

        with mock.patch.object(social, 'graph', fals):
            social.inlocuieste(self.stare, 'tok', 'a1')
        postate = json.loads((self.stare / 'postate.json').read_text())
        self.assertEqual(sterse, ['P1_99'])
        self.assertNotIn('facebook', postate['a1'])
        self.assertEqual(postate['a1']['instagram'], 'M1')  # nu s-a putut șterge: nu dublăm
        self.assertEqual([a['id'] for a in social.de_postat(postate, datetime.now(timezone.utc))], ['a1'])

    def test_asteapta_pagina_pe_site(self):
        self.scrie(articol('a1'))
        fals = mock.Mock(return_value={'id': 'P1', 'name': 'X'})
        with mock.patch.object(social, 'graph', fals), mock.patch.object(social, 'pagina_live', return_value=False):
            social.posteaza(self.stare, 'tok', 'o/r')
        self.assertEqual(fals.call_count, 2)  # doar me/accounts și me
        postate = json.loads((self.stare / 'postate.json').read_text())
        self.assertNotIn('incercari', postate['a1'])

    def test_eroare_fara_token_in_mesaj(self):
        self.scrie(articol('a1'))

        def fals(metoda, cale, token, **p):
            if cale == 'me/accounts':
                return {'data': []}
            if cale == 'me':
                return {'id': 'P1', 'name': 'X'}
            raise RuntimeError('Graph 400: cod 200/None OAuthException')

        with mock.patch.object(social, 'graph', fals), mock.patch.object(social, 'pagina_live', return_value=True):
            social.posteaza(self.stare, 'secret-tok', 'o/r')
        postate = json.loads((self.stare / 'postate.json').read_text())
        self.assertEqual(postate['a1']['incercari'], 1)
        self.assertNotIn('secret-tok', postate['a1']['eroare'])

    def test_fara_token_nu_face_nimic(self):
        self.scrie(articol('a1'))
        with mock.patch.dict('os.environ', {}, clear=True), mock.patch.object(social, 'graph') as g:
            self.assertEqual(social.main(['posteaza', '--stare', str(self.stare)]), 0)
            g.assert_not_called()


    def test_verifica_nu_posteaza(self):
        fals = mock.Mock(return_value={'id': 'P1', 'name': 'Vâlcea Clar',
                                       'instagram_business_account': {'id': 'IG1', 'username': 'valceaclar'}})
        with mock.patch.dict('os.environ', {'META_PAGE_TOKEN': 't'}), mock.patch.object(social, 'graph', fals):
            self.assertEqual(social.main(['verifica']), 0)
        self.assertTrue(all(c.args[0] == 'GET' for c in fals.call_args_list))

    def test_token_de_utilizator_alege_pagina(self):
        self.scrie(articol('a1'))
        folosite = []

        def fals(metoda, cale, token, **p):
            folosite.append((cale, token))
            if cale == 'me/accounts':
                return {'data': [{'id': 'P0', 'name': 'Altă pagină', 'access_token': 'tok-p0'},
                                 {'id': 'P1', 'name': 'Vâlcea Clar', 'access_token': 'tok-p1'}]}
            if cale == 'P1/feed':
                return {'id': 'P1_5'}
            if cale == 'P1_5/comments':
                return {'id': 'C5'}
            raise AssertionError(cale)

        with mock.patch.object(social, 'graph', fals), mock.patch.object(social, 'pagina_live', return_value=True):
            social.posteaza(self.stare, 'tok-user', 'o/r')
        self.assertIn(('P1/feed', 'tok-p1'), folosite)
        postate = json.loads((self.stare / 'postate.json').read_text())
        self.assertEqual(postate['a1']['facebook'], 'P1_5')
        self.assertNotIn('tok', json.dumps(postate))


    def test_asteapta_pagina_reincearca(self):
        raspunsuri = iter([False, False, True])
        dormit = []
        with mock.patch.dict('os.environ', {'SOCIAL_ASTEAPTA_MIN': '5'}), \
                mock.patch.object(social, 'pagina_live', lambda u: next(raspunsuri)):
            self.assertTrue(social.asteapta_pagina('u', dormi=dormit.append))
        self.assertEqual(dormit, [30, 30])

    def test_fara_asteptare_o_singura_proba(self):
        with mock.patch.dict('os.environ', {}, clear=True), mock.patch.object(social, 'pagina_live', return_value=False):
            self.assertFalse(social.asteapta_pagina('u', dormi=lambda s: self.fail('a dormit')))


if __name__ == '__main__':
    unittest.main()
