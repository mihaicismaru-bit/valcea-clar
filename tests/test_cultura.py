import copy
import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import cultura  # noqa: E402
import ghid_cultura as ghid_pagini  # noqa: E402

GHID = json.loads((ROOT / 'content' / 'cultura.json').read_text(encoding='utf-8'))
AZI = '2026-12-27'


def ld(**camp):
    baza = {'@context': 'https://schema.org', '@type': 'Event', 'name': 'RÂMNICU VÂLCEA: Test', 'startDate': '2027-01-15T20:00:00+02:00',
            'eventStatus': 'https://schema.org/EventScheduled', 'location': {'name': 'Aby Stage Bar', 'address': {'streetAddress': 'Calea lui Traian 158A, Rm'}}}
    return '<script type="application/ld+json">' + json.dumps({**baza, **camp}) + '</script>'


def rand(**camp):
    return {'titlu': 'Balkaniada', 'fel': 'concert', 'start': '2027-03-20T20:00', 'loc': 'Casa de Cultura a Sindicatelor', 'preturi': [['VIP', 200]],
            'url': 'https://m.iabilet.ro/balkaniada-1/', 'sursa': 'iabilet', **camp}


class Citire(unittest.TestCase):
    def test_titluri(self):
        self.assertEqual(cultura.curat_titlu('Râmnicu Vâlcea: Concert Bucovina'), 'Concert Bucovina')
        self.assertEqual(cultura.curat_titlu('Metoda - de Jordi Galceran - PREMIERĂ la Ramnicu Valcea'), 'Metoda - de Jordi Galceran')
        self.assertEqual(cultura.curat_titlu('FANTEZII DE IARNĂ'), 'Fantezii de iarnă')

    def test_iabilet_pretul_de_vanzare_nu_cel_taiat(self):
        pagina = ld(performer=[{'name': 'Ioana'}]) + (
            '<div data-tariff-name="Early ⚡" data-tariff-sell-price="68.54"></div><span class="old-price">84,36 lei</span>'
            '<div data-tariff-name="Persoane cu dizabilități" data-tariff-sell-price="0.00"></div> acces de la 19:00')
        e = cultura.iabilet_detalii(pagina)
        self.assertEqual(e['preturi'], [['Early', 68.54]])
        self.assertTrue(e['gratuit_dizabilitati'])
        self.assertEqual((e['start'], e['acces'], e['adresa']), ('2027-01-15T20:00', '19:00', 'Calea lui Traian 158A'))

    def test_ariel(self):
        pagina = ('<meta name="description" content="„Tartuffe” de Molière, regia Gelu Badea: vineri, 29 ianuarie 2027, ora 19:00, Cinema „Geo Saizescu”, Râmnicu Vâlcea." />'
                  '<title>Tartuffe | Evenimente</title><li>Tarif bilet: elev / student / pensionar – 20 lei / adult – 40 lei</li>'
                  '<li>Durata spectacolului: 1 h și 45 minute</li><a href="https://www.bilete.ro/bilete/X/tartuffe">Cumpără</a>')
        e = cultura.ariel_detalii(pagina, 'https://www.arieltheatre.ro/evenimente/tartuffe-29-ianuarie-2027')
        self.assertEqual(e['preturi'], [['Întreg', 40], ['Elevi, studenți și pensionari', 20]])
        self.assertEqual((e['titlu'], e['start'], e['fel'], e['durata'], e['interpreti']),
                         ('Tartuffe', '2027-01-29T19:00', 'teatru', '1 h și 45 de minute', ['Regia: Gelu Badea']))

    def test_filarmonica_ora_de_pe_afis(self):
        pagina = ld(name='FANTEZII DE IARNĂ', startDate='2027-01-18T19:00:00+00:00', description='&lt;p&gt;Dirijor: TIBERIU OPREA&lt;/p&gt;') + (
            'elementor-widget-theme-post-content"><p>Dirijor: <b>TIBERIU OPREA</b></p><p>Franz Doppler – Fantezia</p>'
            '<p>Preț bilet: 35 lei / 20 lei (elevi)</p>')
        e = cultura.filarmonica_detalii(pagina)
        self.assertEqual(e['start'], '2027-01-18T19:00')
        self.assertEqual(e['interpreti'], ['Dirijor: Tiberiu Oprea'])
        self.assertEqual(e['program'], ['Franz Doppler – Fantezia'])
        self.assertEqual([p for _, p in e['preturi']], [35, 20])

    def test_titlul_filmului_fara_dub(self):
        self.assertEqual([cultura.titlu_film(t) for t in ('Cotoi cu pălărioi dub', 'Misiunea lui Yoyo d', 'Dune:  Partea III')],
                         ['Cotoi cu pălărioi', 'Misiunea lui Yoyo', 'Dune: Partea III'])

    def test_cinema(self):
        film = {'id': 'a', 'name': 'Dune', 'length': 150, 'link': 'https://www.cinemacity.ro/films/a', 'attributeIds': ['2d', 'ap-12', 'sci-fi']}
        seansa = {'filmId': 'a', 'eventDateTime': '2026-12-27T20:30:00', 'attributeIds': ['3d', 'dubbed'], 'bookingLink': 'https://tickets.cinemacity.ro/1', 'soldOut': False}
        zile = {'2026-12-27': [seansa, {**seansa, 'eventDateTime': '2026-12-27T20:30:00'}], '2027-02-08': []}
        rezultat = cultura.cinema({'body': {'dates': list(zile)}}, lambda z: {'body': {
            'films': [film if zile[z] else {**film, 'id': 'b', 'name': 'Premieră'}], 'events': zile[z]}})
        self.assertEqual(rezultat['filme']['a'], {'titlu': 'Dune', 'durata': 150, 'link': film['link'], 'varsta': 'AP12', 'genuri': ['SF']})
        self.assertEqual(rezultat['zile'][0]['filme'][0]['seanse'][0]['format'], '3D')
        self.assertEqual(rezultat['zile'][0]['filme'][0]['seanse'][0]['limba'], 'dublat')
        self.assertEqual(rezultat['in_curand'], [{'film': 'b', 'zi': '2027-02-08'}])
        with self.assertRaises(ValueError):
            cultura.cinema({'body': {'dates': []}}, None)


class Unire(unittest.TestCase):
    def uneste(self, vechi=(), azi=AZI, **surse):
        return cultura.uneste({k: v if isinstance(v, tuple) else (v, True) for k, v in surse.items()}, GHID, list(vechi), azi)

    def test_acelasi_spectacol_la_doua_case_apare_o_data(self):
        evenimente = self.uneste(iabilet=[rand()], ticketstore=[rand(sursa='ticketstore', url='https://ticketstore.ro/14110/balkaniada', preturi=[['VIP', 210]])])
        self.assertEqual(len(evenimente), 1)
        self.assertEqual([b['vanzator'] for b in evenimente[0]['bilete']], ['iaBilet', 'Ticketstore'])
        self.assertEqual(evenimente[0]['titlu'], 'Balkaniada by Clejani')  # din completări

    def test_ce_dispare_de_la_sursa_iese_iar_o_sursa_cazuta_nu_sterge(self):
        vechi = self.uneste(iabilet=[rand()])
        self.assertEqual(self.uneste(vechi, iabilet=[]), [])
        self.assertEqual(self.uneste(vechi, iabilet=([], False)), vechi)
        self.assertEqual(self.uneste(vechi, azi='2027-03-21', iabilet=([], False)), [])
        self.assertEqual(self.uneste(vechi, iabilet=([rand(anulat=True)], False)), [])

    def test_adresa_paginii_nu_se_schimba_cand_se_schimba_titlul(self):
        vechi = self.uneste(iabilet=[rand(url='x', titlu='Titlu vechi')])
        nou = self.uneste(vechi, iabilet=[rand(url='x', titlu='Alt titlu')])
        self.assertEqual((nou[0]['id'], nou[0]['titlu']), ('titlu-vechi-2027-03-20', 'Alt titlu'))

    def test_o_pagina_cazuta_nu_pierde_restul_sursei(self):
        def sursa(_):
            yield 'https://a', lambda: rand()
            yield 'https://b', lambda: 1 / 0
        rezultate, probleme = cultura.citeste_surse({'iabilet': ('iaBilet', sursa)}, None, AZI)
        self.assertEqual(len(rezultate['iabilet'][0]), 1)
        self.assertFalse(rezultate['iabilet'][1])
        self.assertEqual(len(probleme), 1)


class Pagini(unittest.TestCase):
    def setUp(self):
        self.program = {'evenimente': cultura.uneste({'iabilet': ([rand()], True), 'ticketstore': ([rand(sursa='ticketstore', url='https://t', preturi=[['VIP', 210.5]])], True)}, GHID, [], AZI)}
        self.locuri = ghid_pagini.locuri_la_zi(GHID, self.program, date(2026, 12, 27))

    def agenda(self, azi=date(2026, 12, 27), stiri=()):
        return ghid_pagini.agenda(self.program, {**GHID, 'evenimente': []}, list(stiri), azi)

    def test_prospetime(self):
        self.assertTrue(self.agenda()[0]['bilete'][0]['preturi'])
        self.assertEqual(ghid_pagini.pret_scurt(self.agenda(date(2027, 1, 12))[0]), 'Preț nepublicat')
        self.assertEqual(self.agenda(date(2027, 2, 20)), [])
        vechi = ghid_pagini.locuri_la_zi(GHID, {}, date(2027, 3, 1))
        self.assertFalse(any(l.get('telefoane') or l.get('preturi') for l in vechi))

    def test_stirea_se_leaga_de_eveniment(self):
        stire = {'title': 'Clejanii', 'category': 'Concert', 'event_start': '2027-03-20', 'start_time': '20:00', 'venue': 'Casa de Cultură a Sindicatelor', 'story_id': 'x', 'checked_at': AZI}
        agenda = self.agenda(stiri=[stire])
        self.assertEqual((len(agenda), agenda[0]['stire']), (1, 'x'))
        agenda = self.agenda(stiri=[{**stire, 'venue': 'Sala Traian', 'category': 'Sport'}])
        self.assertEqual([e['fel'] for e in agenda], ['concert', 'sport'])

    def test_evenimentul_din_stiri_iese_dupa_ultima_zi(self):
        meci = {'title': 'Derby', 'category': 'Sport', 'event_start': '2026-12-28', 'event_end': '2026-12-28', 'start_time': '20:00', 'venue': 'Sala Traian', 'story_id': 'd', 'checked_at': AZI}
        festival = {**meci, 'title': 'Festival', 'event_end': '2026-12-30', 'story_id': 'f'}
        titluri = lambda zi: {e['titlu'] for e in self.agenda(date(2026, 12, zi), [meci, festival])} & {'Derby', 'Festival'}
        self.assertEqual([titluri(zi) for zi in (28, 29, 30, 31)], [{'Derby', 'Festival'}, {'Festival'}, {'Festival'}, set()])

    def test_pagina_evenimentului_compara_casele(self):
        e = self.agenda()[0]
        pagina = ghid_pagini.pagina_eveniment(e, [e], self.locuri, lambda c: c, 'https://valceaclar.ro/x/')
        self.assertIn('Cel mai ieftin bilet e pe <b>iaBilet</b>: 200 de lei, față de 210,50 lei pe Ticketstore', pagina)
        date_ld = json.loads(re.search(r'ld\+json">(.*?)</script>', pagina)[1])
        self.assertEqual((date_ld['startDate'], len(date_ld['offers'])), ('2027-03-20T20:00', 2))
        self.assertIn('DTSTART;TZID=Europe/Bucharest:20270320T200000\r\n', ghid_pagini.calendar(e, None, 'https://valceaclar.ro/x/'))

    def test_cat_ramane_afisat(self):
        self.assertEqual(ghid_pagini.pana({'start': '2027-01-01T23:30'}), '2027-01-02T00:30')
        self.assertEqual(ghid_pagini.pana({'start': '2027-07-30', 'sfarsit': '2027-07-31'}), '2027-07-31T23:59')

    def test_sumele(self):
        self.assertEqual([ghid_pagini.lei(s) for s in (1, 15, 20, 119, 120, 68.54)], ['1 leu', '15 lei', '20 de lei', '119 lei', '120 de lei', '68,54 lei'])

    def test_datele_din_repo(self):
        program = json.loads((ROOT / 'content' / 'program_cultural.json').read_text(encoding='utf-8'))
        ids = [e['id'] for e in program['evenimente']]
        self.assertEqual(len(ids), len(set(ids)))
        locuri = {l['id'] for l in GHID['locuri']}
        for e in program['evenimente'] + copy.deepcopy(GHID['evenimente']):
            self.assertIn(e.get('fel'), ghid_pagini.FELURI)
            self.assertTrue(e.get('loc') in locuri or e.get('loc_nume'), e['titlu'])
            self.assertRegex(e['start'], r'^\d{4}-\d\d-\d\d(T\d\d:\d\d)?$')


if __name__ == '__main__':
    unittest.main()
