#!/usr/bin/env python3
"""Localurile din județul Vâlcea, așa cum apar în OpenStreetMap (date deschise, ODbL).

Nu publică nimic: scrie lista brută, din care se completează content/restaurante.json.
Rulează din Actions (.github/workflows/localuri.yml), fiindcă are nevoie de Overpass.

  python3 scripts/localuri_osm.py --out localuri-osm.json
"""
import argparse
import json
import time
import urllib.parse
import urllib.request

SERVERE = (
    'https://overpass-api.de/api/interpreter',
    'https://overpass.private.coffee/api/interpreter',
)
AGENT = 'ValceaClarBot/1.0 (+https://valceaclar.ro/)'
GHID = {'restaurant', 'fast_food', 'pub', 'biergarten'}
TIPURI = 'restaurant|fast_food|cafe|bar|pub|ice_cream|biergarten|food_court'
INTEROGARE = f'''[out:json][timeout:120];
area["ISO3166-2"="RO-VL"]->.judet;
(
  nwr["amenity"~"^({TIPURI})$"]["name"](area.judet);
  nwr["shop"~"^(pastry|confectionery)$"]["name"](area.judet);
);
out center meta;
(
  node["place"~"^(city|town|village|suburb|neighbourhood)$"](area.judet);
);
out;'''
CAMPURI = (
    'name', 'amenity', 'shop', 'cuisine', 'phone', 'contact:phone', 'contact:mobile', 'mobile',
    'website', 'contact:website', 'contact:facebook', 'facebook', 'opening_hours', 'operator',
    'addr:street', 'addr:housenumber', 'addr:city', 'addr:village', 'addr:place',
    'outdoor_seating', 'delivery', 'takeaway', 'wheelchair', 'tourism', 'check_date',
)


def descarca():
    eroare = None
    for server in SERVERE:
        for incercare in range(3):
            cerere = urllib.request.Request(
                server, data=urllib.parse.urlencode({'data': INTEROGARE}).encode(),
                headers={'User-Agent': AGENT})
            try:
                with urllib.request.urlopen(cerere, timeout=180) as raspuns:
                    return json.load(raspuns)
            except (OSError, ValueError) as exc:
                eroare = exc
                print(f'{server}: {exc}')
                time.sleep(20 * (incercare + 1))
    raise SystemExit(f'Overpass nu răspunde: {eroare}')


def rezuma(date):
    localuri, asezari = [], []
    for el in date.get('elements', []):
        tags = el.get('tags') or {}
        punct = el.get('center') or el
        if 'place' in tags:
            asezari.append([tags.get('name'), tags['place'], punct.get('lat'), punct.get('lon')])
            continue
        localuri.append({
            'osm': f'{el["type"]}/{el["id"]}',
            'lat': punct.get('lat'), 'lon': punct.get('lon'),
            'editat': str(el.get('timestamp') or '')[:10],
            **{camp: tags[camp] for camp in CAMPURI if tags.get(camp)},
        })
    return {'localuri': sorted(localuri, key=lambda r: r['name'].lower()), 'asezari': asezari}


def adauga_strazi(localuri):
    """Strada cea mai apropiată, pentru localurile cu punct pe hartă, dar fără adresă scrisă."""
    for rand in localuri:
        if rand.get('amenity') not in GHID:
            continue
        url = 'https://nominatim.openstreetmap.org/reverse?' + urllib.parse.urlencode({
            'lat': rand['lat'], 'lon': rand['lon'], 'format': 'jsonv2', 'zoom': 18,
            'addressdetails': 1, 'accept-language': 'ro'})
        cerere = urllib.request.Request(url, headers={'User-Agent': AGENT})
        try:
            with urllib.request.urlopen(cerere, timeout=30) as raspuns:
                adresa = json.load(raspuns).get('address') or {}
        except (OSError, ValueError) as exc:
            print(f'{rand["name"]}: fără stradă ({exc})')
            adresa = {}
        rand['aproape'] = {cheie: adresa[cheie] for cheie in (
            'road', 'house_number', 'mall', 'suburb', 'neighbourhood', 'village', 'town', 'city',
            'municipality') if adresa.get(cheie)}
        time.sleep(1.1)  # regula Nominatim: cel mult o cerere pe secundă


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', default='localuri-osm.json')
    parser.add_argument('--strazi', action='store_true', help='caută și strada celui mai apropiat drum')
    args = parser.parse_args()
    lista = rezuma(descarca())
    if args.strazi:
        adauga_strazi(lista['localuri'])
    with open(args.out, 'w', encoding='utf-8') as fisier:
        json.dump(lista, fisier, ensure_ascii=False, indent=1)
    print(f'{len(lista["localuri"])} localuri, {len(lista["asezari"])} așezări → {args.out}')


if __name__ == '__main__':
    main()
