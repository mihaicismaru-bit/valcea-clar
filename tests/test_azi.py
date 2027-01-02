"""Articolul zilnic „Vâlcea azi”: textul, alegerea desenului și datele din editorial/azi/zile.json."""
import json
import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import azi  # noqa: E402
import integreaza  # noqa: E402
import schi  # noqa: E402

ZILE = json.loads(azi.ZILE.read_text(encoding='utf-8'))
CAL = azi.Calendar(ZILE)


def doc(*zile):
    return {'tara': {'localitate': [{'@attributes': {'nume': 'Rm. Valcea'}, 'prognoza': [
        {'@attributes': {'data': d}, 'temp_min': str(a), 'temp_max': str(b), 'fenomen_descriere': t} for d, a, b, t in zile]}]}}


METEO = azi.prognoza(doc(('2027-01-04', 6, 10, 'Noros cu ploaie moderata'), ('2027-01-05', 1, 5, 'Noros'),
                         ('2027-01-06', -1, 8, 'Noros cu ninsoare'), ('2027-01-07', -3, 1, 'Variabil / temporar noros'), ('2027-01-08', -3, 1, 'Noros')))
STATII = {n: {'la': '2027-01-04T06:00:00+02:00', 'temperatura': t} for n, t in (('RAMNICU VALCEA', 6.0), ('DRAGASANI', 7.1), ('VOINEASA', -1.0))}
COD = [{'fel': 'avertizare', 'culoare': 'galben', 'judete': ['VL'], 'text': 'Intensificări ale vântului', 'interval': '4 ianuarie, 10–18', 'pana': ''}]


def mesaj(interval, munte='1', judet='0', pana='2027-01-05T10:00'):
    """Forma avertizării ANM din 2 ianuarie 2027: județul fără cod, munții cu cod, fenomenele doar în mesaj."""
    return {'avertizare': [{'@attributes': {'fenomeneVizate': 'conform textelor;', 'intervalul': interval, 'dataExpirarii': pana, 'mesaj':
            '<p><strong>Fenomene vizate și zone afectate: ploi însemnate cantitativ în Arad și estul Munteniei</strong></p>'
            '<p><strong>Fenomene vizate și zone afectate: intensificări ale v&acirc;ntului în zona montană</strong></p>'},
        'judet': [{'@attributes': {'cod': 'VL', 'culoare': judet}}], 'zona': [{'@attributes': {'cod': 'AB_munte_1', 'culoare': '3'}}, {'@attributes': {'cod': 'VL_munte', 'culoare': munte}}]}]}


def articol(zi='2027-01-04', avertizari=(), agenda=()):
    return azi.compune(date.fromisoformat(zi), datetime(2027, 1, 4, 6, 30), ZILE, METEO, STATII, list(avertizari), list(agenda))


class Text(unittest.TestCase):
    def test_grade(self):
        self.assertEqual([azi.grade(n) for n in (1, -1, 0, 11, 19, 20, 35, -2.7, 6.0)],
                         ['1 grad', '-1 grad', '0 grade', '11 grade', '19 grade', '20 de grade', '35 de grade', '-2,7 grade', '6 grade'])

    def test_luni(self):
        p = articol()
        text = ' '.join(p['articol']['paragraphs'])
        self.assertEqual(p['articol']['headline'], 'Vâlcea azi, luni, 4 ianuarie: zi de lucru, ploaie, cel mult 10 grade')
        self.assertIn('cer noros, cu ploaie moderată. Minima este de 6 grade, iar maxima, de 10 grade.', text)
        self.assertIn('La ora 6:00 erau 6 grade la Râmnicu Vâlcea, 7,1 la Drăgășani și -1 la Voineasa.', text)
        self.assertIn('miercuri, 6 ianuarie (Boboteaza) și joi, 7 ianuarie (Sfântul Ioan)', text)
        self.assertIn('Vineri, 8 ianuarie, este zi liberă doar la stat', text)
        self.assertEqual(integreaza.valideaza(p, 'x', set()), [])

    def test_avertizarea_apare_peste_tot(self):
        p = articol(avertizari=COD)
        self.assertIn('Avertizare cod galben pentru județul Vâlcea: Intensificări ale vântului', p['articol']['paragraphs'][0])
        self.assertIn('cod galben', p['articol']['headline'])
        self.assertIn('cod galben', p['social']['facebook'])
        self.assertEqual(p['azi']['om'][0]['eticheta'], 'COD GALBEN')

    def test_codul_doar_pentru_munte(self):
        p = articol(avertizari=schi.avertizari(mesaj('4 ianuarie, ora 10 – 5 ianuarie, ora 10;'), 'Nu exista date', None))
        self.assertIn('Avertizare cod galben doar pentru zona de munte a județului Vâlcea: intensificări ale vântului în zona montană (4 ianuarie, ora 10 – 5 ianuarie, ora 10).', p['articol']['paragraphs'][0])
        self.assertNotIn('nicio avertizare', p['articol']['paragraphs'][0])
        self.assertNotIn('Arad', p['articol']['paragraphs'][0])
        self.assertIn('cod galben la munte', p['articol']['headline'])
        self.assertIn('cod galben la munte', p['social']['facebook'])
        self.assertEqual((p['azi']['fel'], p['azi']['titluri'][0][0]), ('fila', 'Azi: cod galben la munte'))
        self.assertIn('galben la munte', p['azi']['bara'])

    def test_avertizarea_de_maine_sta_doar_in_text(self):
        p = articol(avertizari=schi.avertizari(mesaj('5 ianuarie, ora 2 – 5 ianuarie, ora 10;', judet='2'), 'Nu exista date', None))
        self.assertIn('cod portocaliu pentru județul Vâlcea (5 ianuarie', p['articol']['paragraphs'][0])
        self.assertNotIn('cod', p['articol']['headline'])

    def test_expirata_sau_in_alta_parte(self):
        for m in (mesaj('3 ianuarie', pana='2027-01-04T06:00'), mesaj('4 ianuarie', munte='0')):
            self.assertIn('nicio avertizare', articol(avertizari=schi.avertizari(m, 'Nu exista date', None))['articol']['paragraphs'][0])

    def test_avertizarea_imediata_din_sudul_judetului(self):
        def n(culoare):
            return {'avertizare': {'@attributes': {'zona': 'Județul Vâlcea: Drăgășani, Bălcești;<br>', 'semnalare': 'Ceață densă', 'numeCuloare': culoare, 'dataSfarsit': '2027-01-04T09:00'}}}
        p = articol(avertizari=schi.avertizari('Nu exista date', n('galben'), None))
        self.assertIn('Atenționare imediată cod galben pentru județul Vâlcea: Ceață densă', p['articol']['paragraphs'][0])
        self.assertNotIn('cod', p['articol']['headline'])
        self.assertIn('cod portocaliu', articol(avertizari=schi.avertizari('Nu exista date', n('portocaliu'), None))['articol']['headline'])

    def test_fara_vreme_sau_calendar_nu_iese_nimic(self):
        with self.assertRaises(ValueError):
            articol('2027-01-08')  # prognoza nu ajunge până pe 9
        with self.assertRaises(ValueError):
            azi.compune(date(2027, 3, 1), datetime(2027, 3, 1), ZILE, METEO, {}, [], [])
        with self.assertRaises(ValueError):
            azi.vremea('Ceva nemaivăzut')

    def test_evenimentele_duble_apar_o_data(self):
        agenda = azi.evenimente({'events': [{'status': 'scheduled', 'event_start': '2027-01-05', 'event_end': '2027-01-05', 'start_time': '18:00', 'title': 'Meci', 'venue': 'Sala Traian',
                                             'locality': 'Râmnicu Vâlcea', 'category': 'Sport', 'source_url': 'https://a.ro/', 'organiser': 'SCM'}]},
                                {'evenimente': [{'start': '2027-01-05T18:00', 'titlu': 'Meci', 'fel': 'sport', 'loc_nume': 'x', 'sursa': {'nume': 'B', 'url': 'https://b.ro/'}}]})
        p = articol(agenda=agenda)
        self.assertIn('marți, 5 ianuarie, la 18:00, meciul „Meci”, la Sala Traian', p['articol']['paragraphs'][-1])
        self.assertEqual(sum(s['url'] in ('https://a.ro/', 'https://b.ro/') for s in p['articol']['sources']), 1)


class Desen(unittest.TestCase):
    def test_omul_zilei_doar_la_ocazii(self):
        omul = [d for d in (date(2027, 1, 4) + timedelta(days=i) for i in range(28)) if azi.e_ocazie(CAL, d, [])]
        self.assertEqual(omul, [date(2027, 1, 6), date(2027, 1, 24)])
        self.assertTrue(azi.e_ocazie(CAL, date(2027, 4, 29), []))  # înainte de Vinerea Mare
        self.assertTrue(azi.e_ocazie(CAL, date(2027, 1, 12), azi.pentru_valcea(COD, datetime(2027, 1, 12))))

    def test_filele_se_opresc_la_ziua_asteptata(self):
        for zi, t in (('2027-01-04', '2027-01-06'), ('2027-01-08', '2027-01-09'), ('2027-01-09', '2027-01-10'), ('2027-01-10', '2027-01-16')):
            self.assertEqual(azi.tinta(CAL, date.fromisoformat(zi))[0].isoformat(), t)
        for i in range(7):
            z = date(2027, 1, 8) + timedelta(days=i)
            d = azi.desen(CAL, z, METEO, [])
            self.assertEqual(len(d['titluri']), d['tinta'])
            self.assertGreater(len(d['zile']), d['tinta'])
            self.assertTrue(d['zile'][d['tinta']]['liber'])

    def test_desenul_ajunge_in_evidenta_retelelor(self):
        self.assertIn("'azi'", Path(integreaza.__file__).read_text(encoding='utf-8'))


class Calendar(unittest.TestCase):
    def test_probele_sunt_acoperite(self):
        z = date.fromisoformat(ZILE['de_la']) - timedelta(days=1)
        while z <= date.fromisoformat(ZILE['pana_la']) + timedelta(days=7):  # Reel-ul arată până la șase zile înainte
            self.assertIn(z.isoformat(), ZILE['ortodox'])
            self.assertLessEqual(len(ZILE['ortodox'][z.isoformat()]['sfinti']), 2)
            z += timedelta(days=1)

    def test_saptesprezece_zile_libere(self):
        self.assertEqual(len(ZILE['libere']), 17)


if __name__ == '__main__':
    unittest.main()
