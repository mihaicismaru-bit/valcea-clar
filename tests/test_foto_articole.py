"""Teste pentru scripts/foto_articole.py (fără rețea)."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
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
        self.assertEqual(isu['image_credit'], 'Foto: ISU Vâlcea')
        self.assertEqual(isu['image_provenance_status'], 'VERIFIED')
        self.assertFalse(isu['image_synthetic'])
        self.assertNotIn('image', {k for k, v in rez['fil-y'].items() if v})
        self.assertEqual(rez['fil-y']['image_cautat'], '2026-12-10')
        self.assertNotIn('image_cautat', rez['vechi'])


if __name__ == '__main__':
    unittest.main()
