"""Teste pentru scripts/foto_articole.py (fără rețea)."""
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
try:
    import PIL  # noqa: F401
    ARE_PIL = True
except ImportError:
    ARE_PIL = False


@unittest.skipUnless(ARE_PIL, 'Pillow lipsește')
class TestFotoArticole(unittest.TestCase):
    def test_pune_foto_oficiala_si_marcheaza_cautarea(self):
        import foto_articole as fa
        import social_vizual as sv
        acum = datetime(2026, 12, 10, 18, tzinfo=timezone.utc)
        doc = {'articles': [
            {'id': 'isu-x', 'headline': 'Incendiu', 'dek': 'd', 'section': 'URGENȚE', 'canonical_source': 'VÂLCEA CLAR',
             'published': '2026-12-10T19:00:00+02:00', 'image': None,
             'sources': [{'name': 'ISU Vâlcea — știrea', 'url': 'https://isuvl.igsu.ro/stiri-locale/x', 'tier': 'T1'}]},
            {'id': 'fil-y', 'headline': 'Concert', 'dek': 'd', 'section': 'EVENIMENTE', 'canonical_source': 'VÂLCEA CLAR',
             'published': '2026-12-10T19:00:00+02:00', 'image': None,
             'sources': [{'name': 'Filarmonica', 'url': 'https://filarmonica-valcea.ro/e', 'tier': 'T1'}]},
            {'id': 'vechi', 'headline': 'Vechi', 'canonical_source': 'CIVORA', 'published': '2026-09-01T10:00:00+03:00'},
        ]}
        html = b'<meta property="og:image" content="https://isuvl.igsu.ro/resources/f.jpeg">'
        def descarca(url, *a):
            if url.endswith('/stiri-locale/x'):
                return html
            if url.endswith('f.jpeg'):
                return b'\xff\xd8\xff' + b'0' * 100
            return b'<html></html>'
        with tempfile.TemporaryDirectory() as d:
            cale = Path(d) / 'articles.json'
            cale.write_text(json.dumps(doc), encoding='utf-8')
            with mock.patch.object(fa, 'ARTICOLE', cale), mock.patch.object(sv, '_imagine_buna', return_value=True):
                fa.ruleaza(acum, descarca)
            rez = {a['id']: a for a in json.loads(cale.read_text(encoding='utf-8'))['articles']}
        isu = rez['isu-x']
        self.assertEqual(isu['image'], 'vc-isu-x.jpg')
        self.assertEqual(isu['image_fetch_url'], 'https://isuvl.igsu.ro/resources/f.jpeg')
        self.assertEqual(isu['image_credit'], 'ISU Vâlcea')
        self.assertEqual(isu['image_provenance_status'], 'VERIFIED')
        self.assertFalse(isu['image_synthetic'])
        self.assertNotIn('image', {k for k, v in rez['fil-y'].items() if v})
        self.assertEqual(rez['fil-y']['image_cautat'], '2026-12-10')
        self.assertNotIn('image_cautat', rez['vechi'])

    def test_foto_atasata_de_club_are_prioritate(self):
        import foto_articole as fa
        import social_vizual as sv
        acum = datetime(2026, 12, 13, 20, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'editorial' / 'foto').mkdir(parents=True)
            (root / 'editorial' / 'foto' / 'meci.jpg').write_bytes(b'\xff\xd8\xff' + b'0' * 100)
            doc = {'articles': [
                {'id': 'baschet-x', 'headline': 'CS Vâlcea 1924 câștigă derby-ul Olteniei', 'dek': 'd', 'section': 'SPORT',
                 'canonical_source': 'VÂLCEA CLAR', 'published': '2026-12-13T21:00:00+02:00', 'image': None,
                 'sources': [{'name': 'CS Vâlcea 1924 — Facebook', 'url': 'https://www.facebook.com/csvalcea1924', 'tier': 'T1'}],
                 'foto': {'fisier': 'editorial/foto/meci.jpg', 'credit': 'CS Vâlcea 1924',
                          'sursa': 'https://www.facebook.com/csvalcea1924/posts/1'}},
            ]}
            cale = root / 'articles.json'
            cale.write_text(json.dumps(doc), encoding='utf-8')
            def descarca(url, *a):
                raise AssertionError('nu trebuie descărcat nimic')
            with mock.patch.object(fa, 'ARTICOLE', cale), mock.patch.object(sv, 'ROOT', root), \
                    mock.patch.object(sv, '_imagine_buna', return_value=True):
                fa.ruleaza(acum, descarca)
            art = json.loads(cale.read_text(encoding='utf-8'))['articles'][0]
        self.assertEqual(art['image_credit'], 'CS Vâlcea 1924')
        self.assertEqual(art['image_fetch_url'],
                         'editorial/foto/meci.jpg')
        self.assertEqual(art['image_source_url'], 'https://www.facebook.com/csvalcea1924/posts/1')
        self.assertEqual(art['image_caption'], 'Fotografie pusă la dispoziție de CS Vâlcea 1924.')
        self.assertFalse(art['image_contextual_archive'])

    def test_poza_proprie_de_context_se_serveste_din_repo(self):
        import social_vizual as sv
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'editorial' / 'foto').mkdir(parents=True)
            (root / 'editorial' / 'foto' / 'tribunal.jpg').write_bytes(b'\xff\xd8\xff' + b'0' * 100)
            bib = root / 'foto_context.json'
            bib.write_text(json.dumps({'fotografii': [
                {'id': 'oras', 'url': 'https://commons.example/oras.jpg', 'credit': 'X', 'an': '2021',
                 'loc': 'Râmnicu Vâlcea', 'cuvinte': ['râmnicu vâlcea'], 'general': True},
                {'id': 'tribunal', 'fisier': 'editorial/foto/tribunal.jpg', 'sursa': '', 'credit': 'Foto: Vâlcea Clar',
                 'an': '2026', 'loc': 'Tribunalul Vâlcea', 'cuvinte': ['tribunalul vâlcea']},
            ]}), encoding='utf-8')
            art = {'headline': 'Tribunalul Vâlcea a amânat procesul', 'dek': 'Dosarul din Râmnicu Vâlcea'}
            def descarca(url, *a):
                raise AssertionError('nu trebuie descărcat nimic')
            with mock.patch.object(sv, 'ROOT', root), mock.patch.object(sv, '_imagine_buna', return_value=True):
                _, meta = sv.foto_context(art, descarca, bib, istoric=[])
        url = 'editorial/foto/tribunal.jpg'
        self.assertEqual(meta['url_imagine'], url)
        self.assertEqual(meta['sursa'], '')
        self.assertEqual(meta['marcaj'], 'FOTO DE CONTEXT · Tribunalul Vâlcea, 2026')

    def test_stirile_generale_din_oras_primesc_poze_diferite_dupa_sezon(self):
        import social_vizual as sv
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'editorial' / 'foto').mkdir(parents=True)
            fotos = [{'id': 'oras', 'fisier': 'editorial/foto/oras.jpg', 'credit': 'X', 'an': '2021',
                      'loc': 'Lacul', 'cuvinte': ['râmnicu vâlcea'], 'general': True}]
            for nume, luni in [('craciun1', [12, 1]), ('craciun2', [12, 1]), ('vara', [6, 7])]:
                fotos.append({'id': nume, 'fisier': f'editorial/foto/{nume}.jpg', 'credit': 'Foto: Vâlcea Clar',
                              'an': '2026', 'loc': nume, 'cuvinte': [], 'oras': True, 'luni': luni})
            fotos.append({'id': 'tribunal', 'fisier': 'editorial/foto/tribunal.jpg', 'credit': 'Foto: Vâlcea Clar',
                          'an': '2026', 'loc': 'tribunal', 'cuvinte': ['tribunalul vâlcea']})
            for f in fotos:
                (root / f['fisier']).write_bytes(b'\xff\xd8\xff' + b'0' * 100)
            bib = root / 'foto_context.json'
            bib.write_text(json.dumps({'fotografii': fotos}), encoding='utf-8')
            with mock.patch.object(sv, 'ROOT', root), mock.patch.object(sv, '_imagine_buna', return_value=True):
                def loc(id_, luna, titlu='Anunț pentru cei din Râmnicu Vâlcea'):
                    art = {'id': id_, 'headline': titlu, 'dek': ''}
                    return sv.foto_context(art, None, bib, azi=date(2026, luna, 15), istoric=[])[1]['marcaj'].split(' · ')[1].split(',')[0]
                decembrie = {loc(f'stire-{i}', 12) for i in range(30)}
                iulie = {loc(f'stire-{i}', 7) for i in range(30)}
                self.assertEqual(decembrie, {'Lacul', 'craciun1', 'craciun2'})
                self.assertEqual(iulie, {'Lacul', 'vara'})
                self.assertEqual(loc('stire-3', 12), loc('stire-3', 12))  # aceeași știre, aceeași poză
                self.assertEqual(loc('x', 12, 'Tribunalul Vâlcea, Râmnicu Vâlcea'), 'tribunal')
                with self.assertRaises(TypeError):  # fără Râmnicu Vâlcea în text, nicio poză de oraș
                    loc('y', 12, 'Anunț în Brezoi')

    def test_poza_potrivita_cu_subiectul(self):
        import social_vizual as sv
        def poza(sectiune, titlu, **extra):
            art = {'id': 'x', 'section': sectiune, 'headline': titlu, 'dek': '', **extra}
            foto = sv.foto_context(art, lambda url, *a: b'x', azi=date(2026, 12, 15), istoric=[])
            return foto and foto[1]['marcaj']
        with mock.patch.object(sv, '_imagine_buna', return_value=True):
            # sportul nu primește poze generale de oraș, dar un loc anume da
            self.assertIsNone(poza('SPORT', 'Handbal: SCM Râmnicu Vâlcea a câștigat'))
            self.assertIn('Stadionul', poza('SPORT', 'Fotbal: meci pe Stadionul Municipal din Râmnicu Vâlcea'))
            self.assertIsNotNone(poza('ADMINISTRAȚIE', 'Anunț pentru cei din Râmnicu Vâlcea'))
            # mănăstirea apare doar la știri despre biserică
            self.assertIsNone(poza('EVENIMENTE', 'Călimănești: Pădurea-Parc s-a deschis'))
            self.assertIn('Călimănești', poza('CULTURĂ', 'Călimănești: hramul Mănăstirii Cozia'))
            # propunerea poate cere explicit fără poză de context
            self.assertIsNone(poza('UTIL', 'Anunț din Râmnicu Vâlcea', fara_foto_context=True))

    def test_luminile_de_sarbatori_dispar_dupa_ziua_stabilita(self):
        import social_vizual as sv
        biblioteca = json.loads(sv.FOTO_CONTEXT.read_text(encoding='utf-8'))['fotografii']
        sarbatori = {f['fisier'] for f in biblioteca if f.get('pana_la')}
        def poze(titlu, azi):
            with mock.patch.object(sv, '_imagine_buna', return_value=True):
                return {sv.foto_context({'id': f's{i}', 'headline': titlu, 'dek': ''}, lambda *a: b'x', azi=azi, istoric=[])[1]['url_imagine']
                        for i in range(60)}
        oras, brad = 'Anunț pentru Râmnicu Vâlcea', 'Bradul de Crăciun din Râmnicu Vâlcea a fost strâns'
        self.assertTrue(poze(oras, date(2027, 1, 8)) & sarbatori)
        self.assertEqual(poze(brad, date(2026, 12, 28)), {'editorial/foto/brad-centru-2026-12-27.jpg'})
        for azi in (date(2027, 1, 9), date(2027, 2, 10), date(2027, 7, 1)):
            self.assertFalse(poze(oras, azi) & sarbatori)
            self.assertFalse(poze(brad, azi) & sarbatori)

    def test_acelasi_loc_primeste_poza_de_sezon(self):
        import social_vizual as sv
        art = {'id': 'x', 'headline': 'Program nou la Piața Centrală din Râmnicu Vâlcea', 'dek': ''}
        with mock.patch.object(sv, '_imagine_buna', return_value=True):
            decembrie = sv.foto_context(art, None, azi=date(2026, 12, 15), istoric=[])[1]['url_imagine']
            iulie = sv.foto_context(art, None, azi=date(2026, 7, 15), istoric=[])[1]['url_imagine']
        self.assertTrue(decembrie.endswith('piata-centrala-interior-craciun-2026-12.jpg'))
        self.assertTrue(iulie.endswith('piata-centrala-legume-2026-12.jpg'))

    def test_poza_nu_se_repeta_cat_timp_exista_alta(self):
        import social_vizual as sv
        azi = date(2027, 1, 20)
        def stiri(titlu, n, istoric=(), sectiune='ADMINISTRAȚIE'):
            istoric, poze = list(istoric), []
            with mock.patch.object(sv, '_imagine_buna', return_value=True):
                for i in range(n):
                    art = {'id': f's{i}', 'section': sectiune, 'headline': titlu, 'dek': ''}
                    poza = sv.foto_context(art, lambda *a: b'x', azi=azi, istoric=istoric)[1]['url_imagine']
                    # cardul și reel-ul, făcute după site, primesc aceeași poză
                    istoric.append((f's{i}', azi, poza))
                    self.assertEqual(sv.foto_context(art, lambda *a: b'x', azi=azi, istoric=istoric)[1]['url_imagine'], poza)
                    poze.append(poza)
            return poze
        cj = stiri('Consiliul Județean Vâlcea a votat bugetul', 8)
        self.assertEqual(len(set(cj)), 8)
        self.assertTrue(all('consiliul-judetean' in p for p in cj[:3]))
        self.assertEqual(len(set(stiri('Anunț pentru Râmnicu Vâlcea', 6))), 6)
        # alt loc: nu primește o poză din Râmnicu Vâlcea, chiar dacă a lui se repetă
        self.assertEqual(len(set(stiri('Bărbătești: anunț pentru Râmnicu Vâlcea', 3))), 1)
        # după o săptămână poza poate reveni
        veche = [('x', date(2027, 1, 13), cj[0]), ('y', azi, cj[1]), ('z', azi, cj[2])]
        self.assertEqual(stiri('Consiliul Județean Vâlcea a votat bugetul', 1, veche), cj[:1])

    def test_poza_de_subiect_cand_nu_exista_locul_exact(self):
        import social_vizual as sv
        def loc(titlu, sectiune='URGENȚE'):
            art = {'id': 'x', 'section': sectiune, 'headline': titlu, 'dek': ''}
            with mock.patch.object(sv, '_imagine_buna', return_value=True):
                foto = sv.foto_context(art, lambda *a: b'x', azi=date(2027, 1, 20), istoric=[])
            return foto and foto[1]['marcaj']
        self.assertIn('pompieri', loc('Râmnicu Vâlcea: incendiu la un autoturism'))
        self.assertIn('Poliției', loc('Vâlcea: cinci șoferi depistați pozitiv la etilotest'))
        self.assertIn('Brezoi', loc('Brezoi: incendiu la o casă'))
        self.assertIsNone(loc('Handbal: pompierii au câștigat meciul', 'SPORT'))

    def test_sursele_facebook_nu_se_colecteaza(self):
        surse = json.loads((Path(__file__).resolve().parents[1] / 'editorial' / 'surse.json').read_text(encoding='utf-8'))
        club = [s for s in surse['sources'] if s['id'].startswith('cs-valcea-1924')]
        self.assertTrue(club)
        for s in club:
            self.assertEqual(s['canal'], 'facebook')
            self.assertEqual(s['foto']['credit'], 'CS Vâlcea 1924')


if __name__ == '__main__':
    unittest.main()
