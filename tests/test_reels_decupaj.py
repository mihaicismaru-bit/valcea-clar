"""Decuparea fotografiilor orizontale ca să umple tot Reelul."""
import io
import sys
import unittest
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import reels_video as v  # noqa: E402
from social_vizual import _adresa  # noqa: E402


def poza(w, h, x_subiect=None):
    img = Image.new('RGB', (w, h), (120, 130, 140))
    if x_subiect is not None:
        d = ImageDraw.Draw(img)
        for i in range(0, 200, 10):  # o „clădire” cu multe detalii
            d.rectangle((x_subiect + i, 200, x_subiect + i + 4, h // 2), fill=(250, 40, 40))
    b = io.BytesIO()
    img.save(b, 'PNG')
    return b.getvalue()


def are_subiect(f):
    r, g, _ = f.cadru(0).resize((108, 192)).split()
    return ImageChops.subtract(r, g).getextrema()[1] > 60


class Decupaj(unittest.TestCase):
    def test_orizontala_umple_ecranul_si_tine_subiectul_ales(self):
        f = v.Fotografie(poza(1600, 1200, 1300), 1, 0.87)
        self.assertTrue(f.plin)
        self.assertTrue(are_subiect(f))
        self.assertFalse(are_subiect(v.Fotografie(poza(1600, 1200, 1300), 1, 0.2)))

    def test_cerul_gol_se_taie_ca_subiectul_sa_nu_stea_sub_caseta(self):
        img = Image.new('RGB', (1600, 1200), (180, 190, 200))
        d = ImageDraw.Draw(img)
        for x in range(500, 1100, 12):  # clădirea începe la jumătatea pozei
            d.rectangle((x, 600, x + 5, 1000), fill=(30, 30, 30))
        self.assertGreater(v._cer_de_taiat(v._coloana(img, 0.5, 0)), 250)
        self.assertLessEqual(v._cer_de_taiat(v._coloana(img, 0.5, 0)), 360)

    def test_poza_mica_sau_fara_centru_ramane_intreaga(self):
        self.assertFalse(v.Fotografie(poza(980, 612), 1, 0.5).plin)
        self.assertFalse(v.Fotografie(poza(1600, 1200), 1).plin)

    def test_creditul_lung_incape_pe_ecran(self):
        c = v._credit('FOTO DE CONTEXT · Muzeul ceramicii din satul Olari, Horezu, 2019 · Foto: Un Autor Cu Nume Lung / '
                      'Wikimedia Commons, CC BY-SA 4.0')
        self.assertLessEqual(c.width, v.W - 2 * v.M)
        self.assertGreater(c.height, 60)

    def test_centrul_din_biblioteca(self):
        self.assertEqual(v.centru_din_biblioteca(_adresa({'fisier': 'editorial/foto/primaria-rmv-2026-08.jpg'})), 0.63)
        self.assertIsNone(v.centru_din_biblioteca('https://exemplu.ro/x.jpg'))


if __name__ == '__main__':
    unittest.main()
