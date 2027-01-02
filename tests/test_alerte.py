import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from scripts import alerte, colectare, redactie

ACUM = datetime(2026, 12, 28, 9, 30, tzinfo=alerte.RO)
ANM = {'id': 'anm', 'name': 'ANM', 'url': 'https://www.meteoromania.ro/avertizari-xml.php', 'tier': 'T1', 'whitelist': True,
       'canal': 'anm', 'pagina_publica': 'https://www.meteoromania.ro/avertizari/', 'alerta': True}
INFP = {'id': 'infp', 'name': 'INFP', 'url': 'https://www.infp.ro/', 'tier': 'T1', 'canal': 'infp', 'alerta': True}


def nowcasting(culoare, zona, sfarsit='2026-12-28T11:00'):
    return (f'<?xml version="1.0"?><avertizariNowcasting><avertizare tipMesaj="2" numeTipMesaj="Atentionare nowcasting" '
            f'dataInceput="2026-12-28T09:00" dataSfarsit="{sfarsit}" zona="{zona}" semnalare="Ninsoare puternică" '
            f'culoare="1" numeCuloare="{culoare}"/></avertizariNowcasting>')


def generala(cod_vl, munte=''):
    return ('<?xml version="1.0"?><avertizari><avertizare numeTipMesaj="Avertizare" dataAparitiei="2026-12-28T08:00" '
            'dataExpirarii="2026-12-29T08:00" mesaj="Ninsori la munte.&lt;br&gt;Vânt puternic.">'
            f'<judet cod="AG" culoare="2"/><judet cod="VL" culoare="{cod_vl}"/>{munte}</avertizare></avertizari>')


def rand(data, mag, loc):
    return (f'<tr class="item"><td style="width:25%;">{data}</td><td><i class="fa"></i> {mag} ml</td>'
            f'<td>{loc} </td><td>10.0km</td><td style="display:none">x</td></tr>')


class AnmTests(unittest.TestCase):
    def test_fara_avertizari_nu_da_nimic(self):
        self.assertEqual(alerte.avertizari_anm('<?xml version="1.0"?>\n<avertizari/>', ANM, ACUM), [])

    def test_nowcasting_portocaliu_pastreaza_doar_zona_din_valcea(self):
        zona = 'Județul Sibiu: Avrig;&lt;br&gt;Județul Vâlcea: Brezoi, Voineasa;'
        a, = alerte.avertizari_anm(nowcasting('portocaliu', zona), ANM, ACUM)
        self.assertIn('Brezoi, Voineasa', a['text_sursa'])
        self.assertNotIn('Avrig', a['text_sursa'])
        self.assertNotIn('culoare: 1', a['text_sursa'])
        self.assertTrue(a['url'].startswith('https://www.meteoromania.ro/avertizari/#'))

    def test_nowcasting_galben_alt_judet_sau_expirat_nu_intra(self):
        for xml in (nowcasting('galben', 'Județul Vâlcea: Brezoi'), nowcasting('roșu', 'Județul Sibiu: Avrig'),
                    nowcasting('roșu', 'Județul Vâlcea: Brezoi', '2026-12-28T09:15')):
            self.assertEqual(alerte.avertizari_anm(xml, ANM, ACUM), [])

    def test_avertizarea_generala_ia_codul_judetului(self):
        self.assertEqual(alerte.avertizari_anm(generala('0'), ANM, ACUM), [])
        a, = alerte.avertizari_anm(generala('1'), ANM, ACUM)
        self.assertIn('cod pentru județul Vâlcea: galben', a['text_sursa'])
        self.assertIn('Ninsori la munte. Vânt puternic.', a['text_sursa'])

    def test_codul_dat_doar_pentru_munte_nu_se_pierde(self):
        munte = '<zona cod="AG_munte" culoare="3"/><zona cod="VL_munte_1" culoare="1"/><zona cod="VL_munte_2" culoare="2"/>'
        a, = alerte.avertizari_anm(generala('0', munte), ANM, ACUM)
        self.assertIn('ANM: cod portocaliu în zona de munte a județului Vâlcea', a['text'])
        self.assertIn('cod pentru județul Vâlcea: niciunul', a['text_sursa'])
        for zone in ('<zona cod="VL_munte" culoare="0"/>', '<zona cod="AG_munte" culoare="2"/>'):
            self.assertEqual(alerte.avertizari_anm(generala('0', zone), ANM, ACUM), [])

    def test_codul_judetului_are_intaietate_fata_de_munte(self):
        a, = alerte.avertizari_anm(generala('1', '<zona cod="VL_munte" culoare="2"/>'), ANM, ACUM)
        self.assertIn('cod galben în județul Vâlcea', a['text'])
        self.assertIn('cod pentru zona de munte a județului Vâlcea: portocaliu', a['text_sursa'])

    def test_la_munte_raman_doar_fenomenele_de_la_noi(self):
        # forma mesajelor ANM din 2 ianuarie 2027
        def p(*randuri):
            return ''.join(f'&lt;p&gt;&lt;strong&gt;{r}&lt;/strong&gt;&lt;/p&gt;' for r in randuri)
        mesaj = p('MESAJ 1/2', 'Interval de valabilitate: 2 ianuarie, ora 10', 'COD GALBEN', 'Fenomene vizate și zone afectate: ploi în Arad și Bihor',
                  'În aceste județe se vor acumula 20...25 l/mp.', 'COD GALBEN',
                  'Fenomene vizate și zone afectate: intensificări ale v&amp;acirc;ntului și ninsori viscolite în zona montană',
                  'La munte vântul va avea rafale de 70...90 km/h, iar la peste 1700 m se vor depăși 100...120 km/h. '
                  'În Munții Apuseni și în nordul Carpaților Orientali va ninge viscolit, 10...15 cm. '
                  'Duminică va ninge slab și pe crestele Carpaților Meridionali.', 'Notă: în Banat, la munte, va ploua 10...15 l/mp.')
        xml = generala('0', '<zona cod="VL_munte" culoare="1"/>').replace(
            'mesaj="Ninsori la munte.&lt;br&gt;Vânt puternic."', f'fenomeneVizate="conform textelor;" zonaAfectata="conform textelor și hărții;" catre="Guvern" mesaj="{mesaj}"')
        a, = alerte.avertizari_anm(xml, ANM, ACUM)
        text = a['text_sursa']
        for bun in ('ale vântului și ninsori viscolite', '70...90 km/h', '100...120 km/h', 'Carpaților Meridionali'):
            self.assertIn(bun, text)
        for strain in ('conform text', 'Arad', '20...25', 'Apuseni', '10...15', 'Guvern'):
            self.assertNotIn(strain, text)
        # codul pe tot județul păstrează mesajul întreg, cu avertismentul despre alte regiuni
        b, = alerte.avertizari_anm(xml.replace('cod="VL" culoare="0"', 'cod="VL" culoare="1"'), ANM, ACUM)
        self.assertIn('20...25 l/mp', b['text_sursa'])
        self.assertIn('nu se atribuie Vâlcii', b['text_sursa'])
        self.assertNotIn('conform text', b['text_sursa'])


class InfpTests(unittest.TestCase):
    def test_pragurile_pe_zone_si_vechimea(self):
        html = ''.join([
            rand('28.12.2026, 08:00:10', '3.1', 'ZONA SEISMICA FAGARAS-CAMPULUNG, VALCEA'),
            rand('28.12.2026, 07:00:10', '4.3', 'ZONA SEISMICA VRANCEA, BUZAU'),
            rand('28.12.2026, 06:30:10', '3.9', 'ZONA SEISMICA VRANCEA, VRANCEA'),
            rand('28.12.2026, 06:23:54', '6.0', 'CRETE, GREECE'),
            rand('27.12.2026, 08:00:10', '5.0', 'ZONA SEISMICA VRANCEA, BUZAU')])
        gasite = alerte.cutremure_infp(html, INFP, ACUM)
        self.assertEqual([a['text'].split(':')[0] for a in gasite], ['Cutremur de 3.1', 'Cutremur de 4.3'])

    def test_pagina_schimbata_e_semnalata(self):
        with self.assertRaises(RuntimeError):
            alerte.cutremure_infp('<html></html>', INFP, ACUM)


class FluxTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.surse = self.root / 'surse.json'
        self.surse.write_text(json.dumps({'sources': [
            ANM, {'id': 'altul', 'name': 'Altul', 'url': 'https://altul.ro/', 'tier': 'T1'}]}), encoding='utf-8')

    def colecteaza(self, xml):
        cerute = []

        def pagini(surse):
            cerute.extend(s['id'] for s in surse)
            return {s['id']: (200, xml) for s in surse}
        with patch.object(colectare, 'SURSE', self.surse), patch.object(colectare, 'PAUZA', self.root / 'x'), \
                patch.object(colectare, 'descarca_toate', pagini):
            colectare.ruleaza(self.root, False, doar_alerte=True)
        self.assertEqual(cerute, ['anm'])
        return json.loads((self.root / 'coada.json').read_text(encoding='utf-8'))

    def test_alerta_intra_de_la_prima_rulare_si_o_singura_data(self):
        viitor = generala('2').replace('2026-12-29T08:00', '2099-12-29T08:00')
        self.colecteaza(viitor)
        e, = self.colecteaza(viitor)
        self.assertEqual((e['stare'], e['alerta'], e['url']), ('de_scris', True, 'https://www.meteoromania.ro/avertizari/'))

    def ruleaza_redactia(self, coada, client=None):
        (self.root / 'coada.json').write_text(json.dumps(coada), encoding='utf-8')
        with patch.object(redactie, 'SURSE', self.surse), patch.object(redactie, 'PAUZA', self.root / 'x'):
            redactie.ruleaza(self.root, True, client=client, doar_alerte=True)
        return json.loads((self.root / 'coada.json').read_text(encoding='utf-8'))

    def test_fara_alerte_nu_se_cheama_modelul(self):
        class Interzis:
            def __getattr__(self, nume):
                raise AssertionError('modelul nu trebuia chemat')
        baza = {'id': 'a', 'sursa': 'anm', 'url': 'https://x.ro/', 'text': 't', 'tier': 'T1', 'gasit': '2026-12-28T05:00:00+00:00'}
        coada = [{**baza, 'stare': 'de_scris', 'alerta': True, 'expira': '2026-01-01T00:00:00+02:00'},
                 {**baza, 'id': 'b', 'sursa': 'altul', 'stare': 'nou'},
                 {**baza, 'id': 'c', 'stare': 'de_scris', 'triere': {'prioritate': '2'}}]
        self.assertEqual([e['stare'] for e in self.ruleaza_redactia(coada, Interzis())], ['expirat', 'nou', 'de_scris'])


if __name__ == '__main__':
    unittest.main()
