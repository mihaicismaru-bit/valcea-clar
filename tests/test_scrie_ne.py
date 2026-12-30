import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import scrie_ne  # noqa: E402

NUMAR = '40700000000'
# construirea reală, fără descărcarea pozelor
CONSTRUIESTE = ("import runpy, sys; sys.path.insert(0, 'scripts'); import media_assets; "
                "media_assets.materialize_media = lambda *a, **k: set(); runpy.run_path('scripts/build.py', run_name='__main__')")


def construieste(numar):
    d = tempfile.TemporaryDirectory()
    for nume in ('scripts', 'content', 'media_source', 'recenzii', 'editorial'):
        shutil.copytree(ROOT / nume, Path(d.name) / nume)
    subprocess.run([sys.executable, '-c', CONSTRUIESTE], cwd=d.name, check=True, capture_output=True,
                   env={**os.environ, 'VALCEA_CLAR_WHATSAPP': numar})
    return d


class ScrieNe(unittest.TestCase):
    def test_numarul_gresit_opreste_construirea(self):
        for gresit in ('0700000000', '+40700000000', '4070000000', '40 700 000 000'):
            with mock.patch.dict(os.environ, VALCEA_CLAR_WHATSAPP=gresit), self.assertRaises(ValueError):
                scrie_ne.numar()

    def test_mesajul_din_articol_numeste_stirea(self):
        with mock.patch.dict(os.environ, VALCEA_CLAR_WHATSAPP=NUMAR):
            bloc = scrie_ne.invitatie_articol('Preț & „taxe” #1', 'https://valceaclar.ro/stiri/x/')
        self.assertIn(f'https://wa.me/{NUMAR}?text=', bloc)
        self.assertIn('Despre știrea „Preț & „taxe” #1”\nhttps://valceaclar.ro/stiri/x/', unquote(bloc))
        self.assertNotIn('poz', bloc)

    def test_oprit_nu_lasa_nicio_urma(self):
        with construieste('') as d:
            site = Path(d) / '_site'
            self.assertFalse((site / 'scrie-ne').exists())
            for pagina in site.rglob('*.html'):
                text = pagina.read_text(encoding='utf-8')
                self.assertNotIn('Scrie-ne pe WhatsApp', text)
                self.assertNotRegex(text, r'wa\.me/\d')

    def test_pornit_apare_unde_trebuie(self):
        with construieste(NUMAR) as d:
            site = Path(d) / '_site'

            def citeste(cale):
                return (site / cale / 'index.html').read_text(encoding='utf-8')
            self.assertIn('class="tip-link" href="/scrie-ne/"', citeste('.'))
            self.assertEqual(citeste('.').count('class="scrie-ne"'), 1)
            self.assertIn('0700 000 000', citeste('scrie-ne'))
            self.assertIn('Mesaje primite pe WhatsApp', citeste('confidentialitate'))
            self.assertIn('<loc>https://valceaclar.ro/scrie-ne/</loc>', (site / 'sitemap.xml').read_text(encoding='utf-8'))
            articole = [p.read_text(encoding='utf-8') for p in (site / 'stiri').glob('*/index.html')]
            self.assertTrue(articole)
            for text in articole:
                self.assertEqual(text.count('class="scrie-ne"'), 1)
                self.assertLess(text.index('class="sources"'), text.index('class="scrie-ne"'))


if __name__ == '__main__':
    unittest.main()
