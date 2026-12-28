import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import raport  # noqa: E402

LUNI = datetime(2027, 1, 11, 6, 30, tzinfo=timezone.utc)


class RaportTests(unittest.TestCase):
    def test_luni_acopera_luni_duminica(self):
        acum, inainte = raport.ferestre(LUNI)
        self.assertEqual([t.strftime('%a %d.%m %H:%M') for t in acum], ['Mon 04.01 00:00', 'Mon 11.01 00:00'])
        self.assertEqual(inainte[1], acum[0])
        self.assertTrue(raport.in_fereastra('2027-01-10T21:59:00+0000', acum))
        self.assertFalse(raport.in_fereastra('2027-01-10T22:00:00+0000', acum))

    def test_canalul_necitit_are_motiv_iar_restul_apare(self):
        reel = {'id': '1', 'titlu': 'Bălcești', 'cand': '2027-01-05T10:00:00+0000', 'link': 'https://ig/1',
                'fel': 'REELS', 'views': 405, 'secunde_medii': 3.5}
        r = {'articole': 4, 'cu_sursa_oficiala': 1, 'pr_publicate': 4, 'fara_corecturi': 3, 'pr_inchise': 0}
        gol = {**r, 'articole': 0, 'pr_publicate': 0, 'fara_corecturi': 0}
        d = {'site': {'eroare': 'lipsește tokenul Cloudflare'}, 'facebook': {'eroare': 'Graph 400'},
             'instagram': {'urmaritori': 3, 'postari': [reel], 'cont': {'website_clicks': 2}, 'cont_inainte': {}},
             'redactie': {'acum': r, 'inainte': gol},
             'cost': {'acum': {'saptamana': 3.456}, 'inainte': {'saptamana': 0}}}
        md = raport.markdown(d, raport.ferestre(LUNI))
        self.assertIn('# Raport 04.01.2027–10.01.2027', md)
        self.assertIn('| Publicate fără corecturi | 3 din 4 (75%) | 0 |', md)
        self.assertIn('| Instagram: vizionări, total | 405 | – |', md)
        self.assertIn('- 405 vizionări: [Bălcești](https://ig/1)', md)
        self.assertIn('| Cost API | 3,46 $ | 0,00 $ |', md)
        self.assertIn('**Site:** lipsește tokenul Cloudflare', md)
        self.assertNotIn('| Site', md)

    def test_la_zi_se_termina_acum(self):
        acum, inainte = raport.ferestre(LUNI, True)
        self.assertTrue(raport.in_fereastra('2027-01-11T06:00:00+0000', acum))
        self.assertEqual((acum[1], inainte[1]), (LUNI, acum[0]))

    def test_facebook_aduna_pozele_si_cere_paginile_urmatoare(self):
        views = lambda n: {'data': [{'name': 'post_media_view', 'values': [{'value': n}]}]}
        poza = {'id': 'a', 'message': 'Poză', 'created_time': '2027-01-05T10:00:00+0000', 'permalink_url': 'https://fb/posts/a'}
        reel = {**poza, 'id': 'b', 'permalink_url': 'https://fb/reel/b/'}
        cu_drept = True

        def graph(_m, cale, _t, **p):
            if cale.endswith('/video_reels'):
                return {'data': [{'id': 'b', 'created_time': reel['created_time'], 'permalink_url': '/reel/b/', 'views': 50}]}
            if cale.endswith('/posts'):
                lot = [reel] if p.get('after') else [poza]
                return {'data': [{**x, 'insights': views(700)} if cu_drept else x for x in lot],
                        'paging': {} if p.get('after') else {'cursors': {'after': 'c'}}}
            return {'followers_count': 9}
        gol = {'eroare': '-'}
        rest = dict.fromkeys(('site', 'instagram', 'tiktok', 'redactie', 'cost'), gol)
        fs = raport.ferestre(LUNI)
        md = raport.markdown({**rest, 'facebook': raport.facebook(graph, 'P', 't', fs)}, fs)
        self.assertIn('| Facebook: vizionări pe Reels | 50 |', md)
        self.assertIn('| Facebook: vizionări pe poze | 700 |', md)
        cu_drept = False
        md = raport.markdown({**rest, 'facebook': raport.facebook(graph, 'P', 't', fs)}, fs)
        self.assertNotIn('vizionări pe poze |', md)
        self.assertIn('read_insights', md)

    def test_spune_cand_expira_tokenul_meta(self):
        v = raport.valabilitate(lambda *_a, **_p: {'data': {'expires_at': 0, 'data_access_expires_at': 1806307200}}, 't')
        self.assertIsNone(v['expira'])
        gol = dict.fromkeys(('site', 'instagram', 'facebook', 'tiktok', 'redactie', 'cost'), {'eroare': '-'})
        self.assertIn('**Tokenul Meta** trebuie reînnoit până pe 29.03.2027', raport.markdown({**gol, 'token_meta': v}, raport.ferestre(LUNI)))

    def test_tiktok_din_buffer(self):
        clip = {'text': 'Lili și varza', 'cand': '2027-01-05T14:00:00.000Z', 'link': 'https://tt/1', 'citit': None,
                'views': 978, 'averageTimeWatched': 3.8}
        gol = dict.fromkeys(('site', 'instagram', 'facebook', 'redactie', 'cost'), {'eroare': '-'})
        md = raport.markdown({**gol, 'tiktok': raport.tiktok('k', lambda _: [clip])}, raport.ferestre(LUNI))
        self.assertIn('| TikTok: vizionări, total | 978 | – |', md)
        self.assertIn('[Lili și varza](https://tt/1)', md)

    def test_titlul_sare_peste_eticheta_seriei(self):
        self.assertEqual(raport._titlu('CE S-A ÎNTÂMPLAT AZI ÎN VÂLCEA\n\nTitlul știrii\nrest'), 'Titlul știrii')


if __name__ == '__main__':
    unittest.main()
