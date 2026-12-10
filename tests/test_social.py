"""Teste pentru scripts/social.py (fără rețea)."""
import json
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

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def scrie(self, art):
        (self.social_dir / f'{art["id"]}.json').write_text(json.dumps(art), encoding='utf-8')

    @unittest.skipUnless(ARE_PIL, 'Pillow lipsește')
    def test_card_1080x1350(self):
        from PIL import Image
        cale = social.deseneaza_card(articol('a1'), self.stare / 'carduri' / 'a1.jpg')
        with Image.open(cale) as img:
            self.assertEqual(img.size, (1080, 1350))
            self.assertEqual(img.format, 'JPEG')

    def test_de_postat_filtreaza(self):
        self.scrie(articol('nou'))
        self.scrie(articol('vechi', ore_in_urma=100))
        self.scrie(articol('gata'))
        self.scrie(articol('epuizat'))
        postate = {'gata': {'facebook': 'x', 'instagram': 'y'}, 'epuizat': {'incercari': 3}}
        ids = [a['id'] for a in social.de_postat(postate, datetime.now(timezone.utc))]
        self.assertEqual(ids, ['nou'])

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
        self.assertEqual(feed['link'], 'https://valceaclar.ro/stiri/a1/')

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
