import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import ghid_schi  # noqa: E402
import schi  # noqa: E402

GHID = json.loads((ROOT / 'content' / 'schi.json').read_text(encoding='utf-8'))


def operator(**schimbari):
    return {
        'lastUpdated': '2026-12-19', 'season': 'Sezon 2026–2027',
        'coordinates': {'base': {'lat': 45.4171, 'lng': 23.7029}},
        'slopes': [{'name': 'Pârtia 1', 'status': 'open', 'lengthM': 2257, 'difficultyLabel': 'Mediu'}],
        'lifts': [{'name': 'Telegondola — Tronson 1', 'status': 'closed'}],
        'tariffs': {'timePasses': [{'label': '1 zi', 'adult': 210, 'student': None, 'child3_12': 140}], 'parkingPerDay': 25},
        'partners': [
            {'name': 'Departe', 'tags': ['Restaurant'], 'phone': '+40 746 012 982', 'website': 'javascript:alert(1)',
             'description': 'Hotel din Voineasa.', 'mapsUrl': 'https://www.google.com/maps/search/?api=1&query=45.41,23.96'},
            {'name': 'Aproape', 'tags': ['Restaurant Tradițional'], 'phone': None, 'website': 'http://x.ro/',
             'description': 'La 7 km de domeniul schiabil, în Obârșia Lotrului.',
             'mapsUrl': 'https://www.google.com/maps/search/?api=1&query=45.43,23.63'},
            {'name': 'Fără masă', 'tags': ['Pensiune']}],
        **schimbari}


class Operator(unittest.TestCase):
    def test_starea_si_preturile(self):
        d = schi.transalpina(operator())
        self.assertEqual((d['actualizat'], d['partii'][0]['deschisa'], d['instalatii'][0]['deschisa']), ('2026-12-19', True, False))
        self.assertEqual(d['abonamente'], [{'nume': '1 zi', 'adult': 210, 'elev': None, 'copil': 140}])

    def test_o_stare_necunoscuta_nu_se_ghiceste(self):
        rau = operator(slopes=[{'name': 'P', 'status': 'partial', 'lengthM': 1, 'difficultyLabel': ''}])
        with self.assertRaises(KeyError):
            schi.transalpina(rau)

    def test_restaurantele_dupa_distanta_si_fara_linkuri_ciudate(self):
        lista = schi.transalpina(operator())['restaurante']
        self.assertEqual([r['nume'] for r in lista], ['Aproape', 'Departe'])
        self.assertEqual(lista[0]['unde'], 'Obârșia Lotrului, la 7 km de pârtie')
        self.assertEqual((lista[1]['telefon'], lista[1]['site']), ('0746012982', ''))


class Preturi(unittest.TestCase):
    def test_robert_rent_in_ambele_limbi(self):
        ro = '<b>Echipament Ski </b>(Ski + Clapari + Bete ): 80 lei (SnowBoard + Boots): 85 lei Ochelari: 20 lei Casca: 25 lei Sanie: 50 lei'
        en = '(Skis + Boots + Poles): 80 lei (SnowBoard + Boots): 85 lei <b>Glasses: </b>20<b>&nbsp;</b>lei Helmet: 25 lei Sanie: 50 lei'
        for pagina in (ro, en):
            self.assertEqual([p['adult'] for p in schi.robert_rent(pagina)['preturi']], [80, 85, 25, 20, 50])

    def test_pagina_schimbata_nu_da_preturi_partiale(self):
        with self.assertRaises(ValueError):
            schi.ranca_tarife('SKIPASS, valabil 1 zi 160 Lei')


class Vreme(unittest.TestCase):
    def test_statie(self):
        doc = {'features': [{'properties': {'nume': 'PARANG', 'actualizat': '27-12-2026&nbsp;ora&nbsp;10:00', 'tempe': '-1.5',
                                            'vant': '5 m/s, directia : V', 'zapada': '12 cm'}}]}
        self.assertEqual(schi.statii(doc, {'PARANG'})['PARANG'],
                         {'la': '2026-12-27T10:00:00+02:00', 'temperatura': -1.5, 'vant': 18, 'zapada': '12 cm'})

    def test_precipitatiile_nu_se_numara_de_doua_ori(self):
        def punct(ora, **urmeaza):
            return {'time': ora, 'data': {'instant': {'details': {'air_temperature': -3, 'wind_speed': 5}}, **urmeaza}}

        def bloc(mm, cod='snow'):
            return {'summary': {'symbol_code': cod}, 'details': {'precipitation_amount': mm}}
        serie = [punct('2026-12-28T06:00:00Z', next_1_hours=bloc(1), next_6_hours=bloc(6)),
                 punct('2026-12-28T07:00:00Z', next_6_hours=bloc(4)), punct('2026-12-28T08:00:00Z', next_6_hours=bloc(4)),
                 punct('2026-12-29T07:00:00Z', next_6_hours=bloc(0, 'cloudy')), punct('2026-12-30T07:00:00Z', next_6_hours=bloc(0, 'fog'))]
        zile = schi.prognoza({'properties': {'timeseries': serie}})
        self.assertEqual((zile[0]['mm'], zile[0]['cad'], zile[0]['vant']), (5, ['ninsoare'], 18))
        self.assertEqual(zile[1]['cad'], [])

    def test_avertizari_doar_din_zona(self):
        general = {'avertizare': {'@attributes': {'fenomeneVizate': 'ninsori', 'intervalul': '28 dec', 'dataExpirarii': '2026-12-29T10:00'},
                                  'judet': [{'@attributes': {'cod': 'VL', 'culoare': '2'}}, {'@attributes': {'cod': 'CJ', 'culoare': '3'}}]}}
        imediate = {'avertizare': [{'@attributes': {'zona': 'Județul Vâlcea: Drăgășani;<br>', 'semnalare': 'ceață'}},
                                   {'@attributes': {'zona': 'Județul Gorj: Novaci, Rovinari;<br>', 'semnalare': 'viscol', 'numeCuloare': 'galben',
                                                    'dataSfarsit': '2026-12-28T12:00'}}]}
        rezultat = schi.avertizari(general, imediate)
        self.assertEqual([(a['culoare'], a['judete'], a['text']) for a in rezultat],
                         [('portocaliu', ['VL'], 'ninsori'), ('galben', ['GJ'], 'viscol')])
        self.assertEqual(schi.avertizari('Nu exista date', 'Nu exista date'), [])

    def test_codul_dat_doar_pentru_munte(self):
        general = {'avertizare': {'@attributes': {'fenomeneVizate': 'viscol'}, 'judet': [{'@attributes': {'cod': 'VL', 'culoare': '0'}}],
                                  'zona': [{'@attributes': {'cod': 'GJ_munte', 'culoare': '1'}}, {'@attributes': {'cod': 'VL_munte_2', 'culoare': '2'}}]}}
        a, = schi.avertizari(general, 'Nu exista date')
        self.assertEqual((a['culoare'], a['judete'], a['munte'], a['coduri']), ('portocaliu', ['GJ', 'VL'], True, {'GJ_munte': 'galben', 'VL_munte': 'portocaliu'}))

    def test_avalanse_pentru_parang(self):
        text = ('Valabilitate:\n24.12.2026 20:00 — 27.12.2026 20:00\nRAPORT REGIONAL #1 DIN 2\nBucegi\nRISC DE AVALANȘĂ\nRisc MARE - peste 1800m\n'
                'RAPORT REGIONAL #2 DIN 2\nParang, Sureanu\nRISC DE AVALANȘĂ\nRisc REDUS - peste 1800m\n')
        self.assertEqual(schi.avalanse(text), {'riscuri': [{'risc': 'redus', 'unde': 'peste 1800 m'}], 'pana': '2026-12-27T20:00:00+02:00'})


class Drumuri(unittest.TestCase):
    def test_doar_drumurile_spre_partii(self):
        def rand(nr, drum, intre):
            celule = {'NR. CRT.': nr, 'INDICATIV DRUM': drum, 'DE LA KM': '1+0', 'PÂNĂ LA KM': '2+0', 'ÎNTRE LOCALITĂȚILE': intre, 'CAUZA': 'zăpadă<br>mare'}
            return '<tr>' + ''.join(f'<td placeholder="{k}">{v}</td>' for k, v in celule.items()) + '</tr>'
        pagina = 'Dispecerat' + rand('2.1', 'DN67C', 'RANCA (GJ) - OBARSIA LOTRULUI (VL)') + rand('5.1', 'DN7', 'MILCOIU (VL) -') + rand('5.2', 'DN7', 'SIBIU (SB)')
        self.assertEqual([(d['drum'], d['stare'], d['intre'], d['cauza']) for d in schi.drumuri(pagina)],
                         [('DN67C', 'închis', 'RANCA (GJ) - OBARSIA LOTRULUI (VL)', 'zăpadă mare'), ('DN7', 'îngreunat', 'MILCOIU (VL)', 'zăpadă mare')])

    def test_pagina_fara_tabele_e_eroare_nu_drum_liber(self):
        with self.assertRaises(ValueError):
            schi.drumuri('Dispecerat CNAIR')


class Stare(unittest.TestCase):
    def test_sursa_cazuta_pastreaza_ora_veche(self):
        def cade():
            raise RuntimeError('x')
        vechi = {'a': {'la': 'ieri', 'date': 1}, 'telefoane': {'07': 'ieri'}}
        nou, cazute = schi.aduna(vechi, {'a': cade, 'b': lambda: 2}, {'07': False, '08': True}, 'azi')
        self.assertEqual((nou['a']['la'], nou['b'], nou['telefoane']), ('ieri', {'la': 'azi', 'date': 2}, {'07': 'ieri', '08': 'azi'}))
        self.assertEqual((nou['actualizat'], len(cazute)), ('azi', 2))
        self.assertNotIn('actualizat', schi.aduna({}, {'a': cade}, {'07': False}, 'azi')[0])


class Camere(unittest.TestCase):
    def test_imaginea_inghetata_nu_trece_drept_live(self):
        self.assertFalse(schi.transmite('<div class="wcr"><img src="latest.jpg"><a>webcamromania.ro · transmisiune întreruptă</a></div>'))
        self.assertTrue(schi.transmite('<div class="wcr"><script>window.WRPlayer.mount()</script></div>'))
        with self.assertRaises(ValueError):
            schi.transmite('<title>Un moment, vă rog…</title>')

    def test_starea_de_pe_camere_live(self):
        pagina = ('<a class="card" href="https://x/a/" data-i="0"><div><span class="badge live">LIVE</span></div></a>'
                  '<a class="card" href="https://x/b/" data-i="1"><div><span class="badge off">OFFLINE</span></div></a>')
        self.assertEqual(schi.camere_live(pagina, ['https://x/a/', 'https://x/b/', 'https://x/c/']), {'https://x/a/': True, 'https://x/b/': False, 'https://x/c/': False})
        with self.assertRaises(ValueError):
            schi.camere_live('<html></html>', ['https://x/a/'])


class Pagini(unittest.TestCase):
    def test_sezon(self):
        self.assertTrue(ghid_schi.in_sezon(date(2027, 1, 5)))
        self.assertFalse(ghid_schi.in_sezon(date(2027, 5, 1)))

    def test_telefoanele_sunt_ascunse_pana_la_confirmare_si_camerele_nu_se_incarca(self):
        for s in GHID['statiuni']:
            pagina = ghid_schi.pagina_statiune(s, GHID, lambda c: c, '', '')
            self.assertNotIn('<iframe', pagina)
            for f in s['inchirieri'] + s['mancare']:
                self.assertRegex(pagina, rf'data-telefon="{f["telefon"]}" hidden')

    def test_caseta_de_pe_prima_pagina_trimite_la_sectiuni_care_exista(self):
        caseta = ghid_schi.caseta_acasa(lambda c: c)
        pagina = ghid_schi.pagina_statiune(GHID['statiuni'][0], GHID, lambda c: c, '', '')
        for ancora in re.findall(r'transalpina/#(\w+)', caseta):
            self.assertIn(f'<section id="{ancora}">', pagina)


if __name__ == '__main__':
    unittest.main()
