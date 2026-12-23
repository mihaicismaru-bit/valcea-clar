import json
import re
import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import ghid_restaurante as ghid  # noqa: E402
import meniuri  # noqa: E402
import prospetime  # noqa: E402

DATE = json.loads((ROOT / 'content' / 'restaurante.json').read_text(encoding='utf-8'))
ACUM = datetime(2026, 12, 23, 11, 50, tzinfo=meniuri.ORA_ROMANIEI)
LOCAL = {'id': 'mezza', 'nume': 'Mezza', 'localitate': 'Râmnicu Vâlcea'}


def postare(moment, text):
    return {'timestamp': moment, 'caption': text, 'permalink': 'https://www.instagram.com/p/x/'}


class Meniuri(unittest.TestCase):
    def instagram(self, *postari):
        return meniuri.din_instagram(LOCAL, {'media': {'data': list(postari)}}, ACUM)

    def test_doar_postarile_de_azi(self):
        randuri = self.instagram(
            postare('2026-12-23T08:00:00+0000', 'Meniul zilei de astăzi: ciorbă și șnițel, 39 lei #valcea'),
            postare('2026-12-22T22:30:00+0000', 'Program de sărbători'),  # la noi e deja 23
            postare('2026-12-22T09:00:00+0000', 'Meniul zilei: lasagna'))
        self.assertEqual([r['la'][:10] for r in randuri], ['2026-12-23', '2026-12-23'])
        self.assertEqual([r['meniu'] for r in randuri], [True, False])
        self.assertEqual(randuri[0]['pret'], '39 lei')
        self.assertNotIn('#', randuri[0]['text'])

    def test_pretul_nu_se_ghiceste(self):
        self.assertEqual(meniuri.pret('Meniul zilei 39 lei sau 49 lei'), '')
        self.assertEqual(meniuri.pret('Meniul zilei, la doar 39 RON!'), '39 lei')
        self.assertEqual(meniuri.pret('Sunați la 0741 242 347'), '')

    def test_citatul_e_scurt(self):
        self.assertLessEqual(len(meniuri.citat('ciorbă ' * 80)), meniuri.CITAT + 1)

    def produs(self, data):
        return [{'permalink': 'https://x.ro/meniu/', 'images': [{'name': f'Meniul zilei {data}', 'src': ''}],
                 'prices': {'price': '2250', 'currency_minor_unit': 2, 'price_range': {'min_amount': '2250', 'max_amount': '4500'}}}]

    def test_magazinul_cu_meniul_de_ieri_nu_apare(self):
        self.assertEqual(meniuri.din_magazin(LOCAL, self.produs('2026-12-22'), ACUM), [])
        self.assertEqual(meniuri.din_magazin(LOCAL, self.produs('2026-12-23'), ACUM)[0]['pret'], '22,50–45 lei')

    def test_o_sursa_cazuta_nu_le_opreste_pe_celelalte(self):
        def cont(nume):
            if nume == 'rau':
                raise RuntimeError('pană')
            return {'media': {'data': [postare('2026-12-23T08:00:00+0000', 'Bună')]}}
        randuri, raspunsuri = meniuri.aduna([{**LOCAL, 'instagram': 'rau'}, {**LOCAL, 'instagram': 'bun'}], ACUM, cont, None)
        self.assertEqual((len(randuri), raspunsuri), (1, 1))

    def test_confirmarile_se_innoiesc_doar_cand_e_gasit(self):
        localuri = [{'id': 'a', 'meniul_zilei': {'papadream': 'Mezza Luna'}}, {'id': 'b', 'meniul_zilei': {'papadream': 'Queen'}}]
        dovezi = meniuri.confirmari(localuri, {'b': '2026-12-01'}, [{'local': 'c', 'meniu': True}, {'local': 'd', 'meniu': False}],
                                    '<b>mezza luna</b>', ACUM)
        self.assertEqual(dovezi, {'a': '2026-12-23', 'b': '2026-12-01', 'c': '2026-12-23'})

    def test_recomandarile_platformei_nu_confirma_meniul(self):
        lista = meniuri.lista_platformei('<a>Gallo</a><b>12</b> Rezultate gasite <i>Mezza Luna</i> Preparate Populare (Queen)')
        self.assertEqual(lista.strip(), 'Mezza Luna')
        self.assertEqual(meniuri.lista_platformei('<p>Pagina s-a schimbat: Queen</p>'), '')

    def test_datele_din_ghid(self):
        for local in DATE['localuri']:
            if 'instagram' in local:
                self.assertRegex(local['instagram'], r'^[A-Za-z0-9._]{1,30}$', local['id'])
            if 'facebook' in local:
                self.assertRegex(local['facebook'], r'^[A-Za-z0-9.-]+$', local['id'])
            if 'meniul_zilei' in local:
                self.assertNotIn('pret', local['meniul_zilei'], 'prețul apare doar în ziua publicării')
            if 'foto' in local:  # fără acordul localului nu copiem fotografii
                self.assertTrue(all(local['foto'].get(c) for c in ('url', 'descriere', 'credit', 'acord')), local['id'])

    def test_paginile_nu_incarca_nimic_de_la_meta(self):
        local = next(r for r in DATE['localuri'] if r.get('facebook') and r.get('meniul_zilei'))
        for pagina in (ghid.pagina_meniul_zilei(DATE, lambda p: p, ''), ghid.pagina_local(prospetime.curat(local, ACUM.date()), '', lambda p: p, 'https://x.ro/')):
            self.assertIn('data-fereastra="https://www.facebook.com/plugins/', pagina)
            self.assertNotRegex(pagina, r'<iframe|src="https://[^"]*(facebook|instagram)')
            self.assertEqual(len(re.findall(r'assets/meniuri\.js', pagina)), 1)


if __name__ == '__main__':
    unittest.main()
