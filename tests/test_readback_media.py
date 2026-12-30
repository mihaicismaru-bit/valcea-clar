import sys
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import readback_media as rb  # noqa: E402


def http(cod):
    return HTTPError('https://valceaclar.ro/media/x.jpg', cod, 'x', {}, None)


class Reincercare(unittest.TestCase):
    def setUp(self):
        rb._waited = 0
        self.sleep = mock.patch.object(rb.time, 'sleep').start()
        mock.patch('builtins.print').start()
        self.addCleanup(mock.patch.stopall)

    def cere(self, *raspunsuri):
        self.once = mock.patch.object(rb, '_get_once', side_effect=raspunsuri).start()
        return rb._get('u')

    def test_eroarea_trecatoare_se_reincearca(self):
        self.assertEqual(self.cere(http(503), URLError('x'), (b'ok', 'image/jpeg')), (b'ok', 'image/jpeg'))
        self.assertEqual(self.once.call_count, 3)

    def test_poza_lipsa_da_eroare_din_prima(self):
        with self.assertRaises(HTTPError):
            self.cere(http(404))
        self.assertEqual(self.once.call_count, 1)
        self.sleep.assert_not_called()

    def test_503_permanent_ramane_eroare(self):
        with self.assertRaises(HTTPError):
            self.cere(*[http(503)] * 9)
        self.assertEqual(self.once.call_count, 1 + len(rb.RETRY_WAITS))

    def test_asteptarea_totala_e_limitata(self):
        rb._waited = rb.MAX_TOTAL_WAIT
        with self.assertRaises(HTTPError):
            self.cere(http(503))
        self.sleep.assert_not_called()


if __name__ == '__main__':
    unittest.main()
