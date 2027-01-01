import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import indexnow

ACUM = datetime(2027, 1, 2, 12, tzinfo=timezone.utc)


class TestIndexNow(unittest.TestCase):
    def test_trimite_doar_stirile_noi_sau_actualizate(self):
        articole = [
            {'id': 'noua', 'published': '2027-01-02T10:00:00+02:00'},
            {'id': 'veche', 'published': '2026-12-20T10:00:00+02:00'},
            {'id': 'actualizata', 'published': '2026-12-20T10:00:00+02:00', 'updated': '2027-01-02T09:00:00+02:00'},
        ]
        adrese = indexnow.adrese_recente(articole, ACUM)
        self.assertIn('https://valceaclar.ro/stiri/noua/', adrese)
        self.assertIn('https://valceaclar.ro/stiri/actualizata/', adrese)
        self.assertNotIn('https://valceaclar.ro/stiri/veche/', adrese)

    def test_fara_stiri_noi_nu_trimite_nimic(self):
        self.assertEqual(indexnow.adrese_recente([{'id': 'x', 'published': '2026-12-20T10:00:00+02:00'}], ACUM), [])

    def test_citeste_adresele_din_sitemap(self):
        xml = '<urlset><url><loc>https://valceaclar.ro/stiri/</loc></url><url><loc>https://alt.ro/</loc></url></urlset>'
        self.assertEqual(indexnow.adrese_sitemap(xml), ['https://valceaclar.ro/stiri/'])


if __name__ == '__main__':
    unittest.main()
