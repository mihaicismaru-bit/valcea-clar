"""Teste pentru scripts/youtube.py și youtube_rezumat.py (fără rețea)."""
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import reels  # noqa: E402
import social  # noqa: E402
import youtube  # noqa: E402
import youtube_rezumat  # noqa: E402


def ora(text):
    return datetime.fromisoformat(text).replace(tzinfo=reels.ORA_RO).astimezone(timezone.utc)


class TestYoutube(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_lista_de_clipuri_e_buna(self):
        cfg = youtube.config()
        self.assertEqual(len({c['id'] for c in cfg['clipuri']}), len(cfg['clipuri']))
        for c in cfg['clipuri']:
            self.assertTrue((social.ROOT / c['fisier']).is_file(), c['id'])
            self.assertLessEqual(len(c['titlu']), 100)
            if 'vocile' in c['fisier'] or 'personaj AI' in c['descriere']:
                self.assertTrue(c['ai'] and 'personaj AI' in c['descriere'], c['id'])

    def test_un_clip_pe_zi_programat_la_pranz(self):
        cfg = {'clipuri': [{'id': 'vechi', 'pana_la': '2027-01-02'}, {'id': 'a'}, {'id': 'b'}]}
        c, la = youtube.clip_de_azi(cfg, {}, ora('2027-01-03T09:00'))
        self.assertEqual((c['id'], la.hour), ('a', 12))
        self.assertIsNone(youtube.clip_de_azi(cfg, {}, ora('2027-01-03T13:00'))[1])
        facut = {'a': {'clip': '2027-01-03', 'youtube': 'x'}}
        self.assertIsNone(youtube.clip_de_azi(cfg, facut, ora('2027-01-03T20:00')))
        self.assertEqual(youtube.clip_de_azi(cfg, facut, ora('2027-01-04T13:00'))[0]['id'], 'b')
        self.assertIsNone(youtube.clip_de_azi(cfg, {}, ora('2027-01-03T03:00')))

    def test_clipul_cerut_nu_apare_de_doua_ori(self):
        cfg = {'clipuri': [{'id': 'a'}, {'id': 'b'}, {'id': 'c'}]}
        ev = {'a': {'clip': '2027-01-03', 'youtube': 'x'}}
        self.assertEqual(youtube.clip_cerut(cfg, ev, 'b'), ({'id': 'b'}, None))
        ev['b'] = {'clip': '2027-01-03', 'youtube': 'y'}
        for clip_id in ('b', 'lipsa'):
            with self.assertRaises(youtube.Refuzat):
                youtube.clip_cerut(cfg, ev, clip_id)
        self.assertEqual(youtube.clip_de_azi(cfg, ev, ora('2027-01-04T13:00'))[0]['id'], 'c')

    def test_rezumatul_seara_sau_dimineata(self):
        self.assertIsNone(youtube.rezumat_de_acum({}, ora('2027-01-03T15:00')))
        self.assertEqual(youtube.rezumat_de_acum({}, ora('2027-01-03T20:30')), (date(2027, 1, 3), None))
        for moment in ('2027-01-03T23:30', '2027-01-04T02:00'):
            zi, la = youtube.rezumat_de_acum({}, ora(moment))
            self.assertEqual((zi, la.date(), la.hour), (date(2027, 1, 3), date(2027, 1, 4), 7))
        self.assertIsNone(youtube.rezumat_de_acum({'rezumat-2027-01-03': {'youtube': 'x'}}, ora('2027-01-03T20:30')))

    def test_stirile_nu_se_repeta_si_sunt_din_sectiuni_diferite(self):
        acum = ora('2027-01-03T20:30')
        for i, s in enumerate(['BANI PUBLICI'] * 4 + ['UTIL', 'SPORT', 'CULTURĂ']):
            (self.dir / f'{i}.json').write_text(json.dumps({
                'id': str(i), 'section': s, 'headline': 'Titlu', 'url': 'https://valceaclar.ro/stiri/x/',
                'published': (acum - timedelta(hours=i + 1)).isoformat()}), encoding='utf-8')
        with mock.patch.object(social, 'SOCIAL', self.dir):
            arts = youtube.stiri({'rezumat-2027-01-02': {'youtube': 'x', 'stiri': ['5']}}, acum)
        self.assertEqual([a['id'] for a in arts], ['0', '1', '4', '6', '2'])

    def test_resursa(self):
        la = ora('2027-01-03T12:00')
        r = youtube.resursa('T <b> ' + 'cuvânt ' * 30, 'ă' * 6000, [], True, '24', la)
        self.assertLessEqual(len(r['snippet']['title']), 100)
        self.assertNotIn('<', r['snippet']['title'])
        self.assertLess(len(r['snippet']['description'].encode()), 5000)
        self.assertEqual(r['status']['publishAt'], '2027-01-03T10:00:00Z')
        self.assertEqual(r['status']['privacyStatus'], 'private')
        self.assertTrue(r['status']['containsSyntheticMedia'])
        self.assertEqual(youtube.resursa('T', '', [], False, '25', None)['status']['privacyStatus'], 'public')

    def test_raspunsul_neclar_nu_se_retrimite(self):
        corp = youtube.resursa('T', '', [], False, '25', None)
        for eroare, deschis in ((youtube.Neclar('x'), False), (youtube.Refuzat('x'), True)):
            e = {}
            with mock.patch.object(youtube, 'incarca', side_effect=eroare):
                self.assertFalse(youtube.publica('t', Path('x'), corp, e, lambda: None, datetime.now(timezone.utc)))
            self.assertEqual(youtube.deschis(e), deschis)

    def test_cheia_se_salveaza_criptat_doar_pentru_canalul_bun(self):
        cfg = {'client_id': 'c', 'canal_id': 'BUN'}
        raspunsuri = [youtube.Refuzat('HTTP 428 authorization_pending'), {'access_token': 'a', 'refresh_token': 'r-secret'}]
        for canal, bun in (('ALTUL', False), ('BUN', True)):
            with mock.patch.object(youtube, '_formular', side_effect=list(raspunsuri)), \
                    mock.patch.object(youtube, '_api', return_value={'items': [{'id': canal, 'snippet': {'title': 'N'}}]}):
                if not bun:
                    with self.assertRaises(youtube.Refuzat):
                        youtube.asteapta_cod('d', 5, self.dir, cfg, 's', lambda _: None)
                    self.assertFalse((self.dir / youtube.ACCES).exists())
                    continue
                youtube.asteapta_cod('d', 5, self.dir, cfg, 's', lambda _: None)
        salvat = (self.dir / youtube.ACCES).read_text(encoding='utf-8')
        self.assertNotIn('r-secret', salvat)
        self.assertEqual(youtube.decripteaza(salvat, 's'), 'r-secret')
        with self.assertRaises(youtube.Refuzat):
            youtube.decripteaza(salvat, 'alt-secret')

    def test_infatisarile_nu_se_repeta_intr_o_luna(self):
        vazute = [tuple(youtube_rezumat.infatisare(date(2027, 1, z)).values()) for z in range(1, 32)]
        self.assertEqual(len(set(vazute)), 31)
        for a, b in zip(vazute, vazute[1:]):
            self.assertTrue(a[0] != b[0] and a[3] != b[3] and a[4] != b[4])
        self.assertEqual(youtube_rezumat.infatisare(date(2027, 2, 5)), youtube_rezumat.infatisare(date(2027, 1, 5)))


if __name__ == '__main__':
    unittest.main()
