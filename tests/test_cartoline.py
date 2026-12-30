"""Cartolinele variate: culoarea pe zi, așezarea pe săptămână."""
import io
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import social_vizual as sv  # noqa: E402

STIRE = {'headline': 'Un titlu destul de lung despre o hotărâre a Consiliului Județean Vâlcea din decembrie',
         'dek': 'O explicație scurtă. ' * 12, 'section': 'UTIL'}
URGENTA = {**STIRE, 'section': 'URGENȚE'}
LUNI = sv.START_VARIAT


def contrast(a, b):
    def lum(c):
        v = [x / 255 for x in c]
        v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
        return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)


class Cartoline(unittest.TestCase):
    def test_pana_luni_nimic_nu_se_schimba(self):
        self.assertEqual(LUNI.weekday(), 0)
        for zi in (date(2026, 12, 30), LUNI - timedelta(days=1)):
            self.assertEqual((sv.culoare_zi(STIRE, zi), sv.asezare(STIRE, zi)), (sv.ACCENT, 'clasic'))

    def test_culoarea_pe_zi_si_asezarea_pe_saptamana(self):
        self.assertEqual(len({sv.culoare_zi(STIRE, LUNI + timedelta(days=i)) for i in range(7)}), 7)
        self.assertEqual([sv.asezare(STIRE, LUNI + timedelta(days=7 * i + 6)) for i in range(5)], [*sv.ASEZARI, 'clasic'])

    def test_urgentele_raman_rosii_si_fara_fundal_colorat(self):
        for i in range(28):
            zi = LUNI + timedelta(days=i)
            self.assertEqual(sv.culoare_zi(URGENTA, zi), sv.ACCENT)
            self.assertNotEqual(sv.asezare(URGENTA, zi), 'banda')

    def test_textul_se_citeste_pe_orice_culoare(self):
        for c in sv.CULORI_ZILE:
            self.assertGreaterEqual(contrast(c, sv.HARTIE), 4.5, c)
            self.assertGreaterEqual(contrast(c, (240, 238, 232)), 4.5, c)

    def test_toate_asezarile_cu_si_fara_foto(self):
        b = io.BytesIO()
        Image.effect_noise((1600, 1100), 80).convert('RGB').save(b, 'JPEG')
        for foto in ((b.getvalue(), {'credit': 'X / Wikimedia Commons, CC0', 'marcaj': 'FOTO DE CONTEXT · Brezoi, 2017'}), None):
            vazute = {sv.card_facebook(STIRE, foto, LUNI + timedelta(days=7 * i)).tobytes() for i in range(4)}
            self.assertEqual(len(vazute), 4)


if __name__ == '__main__':
    unittest.main()
