#!/usr/bin/env python3
"""Videoclipul vertical al graficului din articol (scripts/grafice.py), animat, 1080x1920.

„Din 100 de lei”: o sută de monede se întorc pe rând și iau culoarea celui care dă banii, iar cifra crește lângă ele. Întrebarea
și monedele sunt pe ecran din primul cadru. Graficul pe etape: coloanele cresc pe rând, de la prima la ultima.
Fără voce, fără comentariu, muzica și sunetul monedelor sunt din cod.

    python3 scripts/grafic_video.py <id-articol> <ieșire.mp4>
"""
from __future__ import annotations

import json
import subprocess
import sys
import wave
from pathlib import Path

from PIL import Image, ImageDraw

import grafice
from reels_rezumat import INTER, INTER_BOLD, INTER_SEMI
from reels_video import FPS, H, M, RATA, W, _antet, _final, _usurare, muzica
from social_vizual import CERNEALA, GRI, HARTIE, SERIF_BOLD, _font, _rupe

ROOT = Path(__file__).resolve().parents[1]
PAS, MONEDA = 62, 54            # distanța dintre monede și diametrul lor
GRILA_X, GRILA_Y = M, 520
LATIME = 900                    # în dreapta rămân butoanele aplicației
RAND = 80                       # un rând din legendă
NEUTRU = (205, 199, 188)
INCEPUT, INTOARCERE, PAUZA, FINAL_GRAFIC, FINAL = 1.5, .32, .9, 3.0, 2.0


def _rgb(hexa: str) -> tuple[int, int, int]:
    return tuple(int(hexa[i:i + 2], 16) for i in (1, 3, 5))


def _moneda(bucati: list[tuple[tuple, float, float]], semn: str = '1') -> Image.Image:
    s = MONEDA * 4
    masca = Image.new('L', (s, s), 0)
    ImageDraw.Draw(masca).ellipse((0, 0, s - 1, s - 1), fill=255)
    fata = Image.new('RGB', (s, s))
    d = ImageDraw.Draw(fata)
    for culoare, a, b in bucati:
        d.rectangle((a * s, 0, b * s, s), fill=culoare)
    luciu = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    dl = ImageDraw.Draw(luciu)
    dl.ellipse((14, 14, s - 15, s - 15), outline=(255, 255, 255, 105), width=9)
    f = _font(INTER_BOLD, 108)
    dl.text((s / 2, s / 2), semn, font=f, fill=(255, 255, 255, 175), anchor='mm')
    img = fata.convert('RGBA')
    img.alpha_composite(luciu)
    img.putalpha(masca)
    return img.resize((MONEDA, MONEDA), Image.LANCZOS)


def plan(g: dict) -> tuple[list[dict], float]:
    """Când începe și se termină fiecare parte; părțile mici primesc destul timp ca să fie citite."""
    t, scene, procente, gata = INCEPUT, [], grafice.din_o_suta(g), 0.0
    for p in procente:
        prima, ultima = int(gata + 1e-9), min(99, int(gata + p - 1e-9))
        durata = min(2.6, max(.5, (ultima - prima + 1) * .05))
        scene.append({'de_la': t, 'pana': t + durata, 'prima': prima, 'ultima': ultima, 'procent': p})
        t += durata + PAUZA
        gata += p
    return scene, t - PAUZA


def _sunet(durata: float, clipe: list[float], seed: int, cale: Path) -> None:
    """Muzica obișnuită, mai încet, plus un clinchet scurt la fiecare monedă întoarsă."""
    import numpy as np
    muzica(durata, seed, cale)
    with wave.open(str(cale), 'rb') as w:
        out = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, 2).astype(float) / 32767 * .6
    n = int(.16 * RATA)
    t = np.arange(n) / RATA
    for k, moment in enumerate(clipe):
        f = 1950 + 90 * (k % 5)
        ton = (np.sin(2 * np.pi * f * t) + .5 * np.sin(2 * np.pi * f * 1.51 * t)) * np.exp(-t / .03) * .07
        a = int(moment * RATA)
        b = min(len(out), a + n)
        out[a:b] += ton[:b - a, None]
    with wave.open(str(cale), 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATA)
        w.writeframes((np.clip(out, -1, 1) * 32767).astype('<i2').tobytes())


def _ffmpeg(ffmpeg: str, wav: Path, iesire: Path) -> subprocess.Popen:
    return subprocess.Popen(
        [ffmpeg, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
         '-i', '-', '-i', str(wav), '-c:v', 'libx264', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-preset', 'medium',
         '-crf', '20', '-g', str(FPS * 2), '-c:a', 'aac', '-b:a', '128k', '-ar', str(RATA),
         '-af', 'loudnorm=I=-18:TP=-2', '-shortest', '-movflags', '+faststart', str(iesire)], stdin=subprocess.PIPE)


def _inchide(proc: subprocess.Popen, wav: Path) -> None:
    proc.stdin.close()
    cod = proc.wait()
    wav.unlink(missing_ok=True)
    if cod:
        raise RuntimeError(f'ffmpeg a eșuat (cod {cod})')


def _baza(art: dict, subtitlu: str) -> Image.Image:
    """Fundalul: marca, titlul graficului și rândul de sub el."""
    baza = Image.new('RGB', (W, H), HARTIE)
    d = ImageDraw.Draw(baza)
    antet = _antet(art.get('section') or 'BANI PUBLICI')
    baza.paste(antet, (M, 190), antet)
    for marime in range(64, 44, -4):
        f = _font(SERIF_BOLD, marime)
        linii = _rupe(d, art['grafic']['titlu'], f, LATIME, 3)
        if len(linii) <= 2 and not linii[-1].endswith('…'):
            break
    for i, linie in enumerate(linii):
        d.text((M, 300 + i * int(f.size * 1.22)), linie, font=f, fill=CERNEALA)
    d.text((M, 462), subtitlu, font=_font(INTER, 32), fill=GRI)
    return baza


def _nota(d: ImageDraw.ImageDraw, g: dict, sus: int) -> None:
    f = _font(INTER, 25)
    for i, linie in enumerate(_rupe(d, g.get('nota') or '', f, LATIME, 3)):
        d.text((M, sus + 31 * i), linie, font=f, fill=GRI)


MAX_ETAPE, JOS_COLOANE, INALTIME_COLOANE = 4, 1290, 620
CRESTE, PAUZA_ETAPA = .7, 1.5   # fiecare parte a coloanei crește atât, apoi coloana stă să fie citită


def _randeaza_etape(art: dict, iesire: Path, ffmpeg: str) -> dict:
    """Coloanele unui preț la mai multe date, împărțite pe plătitori. Prima e întreagă din primul cadru."""
    g = art['grafic']
    erori = grafice.probleme_etape(g)
    if erori:
        raise ValueError('; '.join(erori))
    etape, paleta = g['etape'][-MAX_ETAPE:], [_rgb(c) for c in grafice.culori(g)]
    maxim = max(t for _, t, _ in etape)
    pas_etapa = CRESTE * len(g['parti']) + PAUZA_ETAPA
    inceputuri = [-99.0] + [1.8 + k * pas_etapa for k in range(len(etape) - 1)]
    total = inceputuri[-1] + pas_etapa + 1.8 + FINAL
    baza = _baza(art, g.get('subtitlu') or f'în {g.get("unitate", "lei")}')
    d = ImageDraw.Draw(baza)
    pas = LATIME / len(etape)
    lat = int(min(210, pas * .74))
    f_et, f_an, f_tot, f_in = _font(INTER_SEMI, 34), _font(INTER, 30), _font(INTER_BOLD, 50), _font(INTER_SEMI, 36)
    for k, (nume, _, _) in enumerate(etape):
        x = M + pas * (k + .5)
        cuv = nume.rsplit(' ', 1)
        d.text((x, JOS_COLOANE + 14), cuv[0], font=f_et, fill=CERNEALA, anchor='ma')
        if len(cuv) > 1:
            d.text((x, JOS_COLOANE + 56), cuv[1], font=f_an, fill=GRI, anchor='ma')
    d.rectangle((M, JOS_COLOANE, M + LATIME, JOS_COLOANE + 2), fill=GRI)
    x = M
    for nume, c in zip(g['parti'], paleta):
        d.ellipse((x, 528, x + 24, 552), fill=c)
        d.text((x + 34, 520), nume, font=f_et, fill=CERNEALA)
        x += 34 + d.textlength(nume, font=f_et) + 44
    _nota(d, g, JOS_COLOANE + 116)
    final = _final().convert('RGB')
    wav = iesire.with_suffix('.wav')
    _sunet(total, [s + CRESTE * (i + k / 6) for s in inceputuri[1:] for i in range(len(g['parti'])) for k in range(6)],
           sum(art['id'].encode()) or 1, wav)
    proc = _ffmpeg(ffmpeg, wav, iesire)
    cadru = baza
    try:
        for i in range(int(total * FPS)):
            t = i / FPS
            if t >= total - FINAL:
                k = _usurare((t - (total - FINAL)) / .35)
                proc.stdin.write((final if k >= 1 else Image.blend(cadru, final, k)).tobytes())
                continue
            cadru = baza.copy()
            dc = ImageDraw.Draw(cadru)
            for k, (_, suma, valori) in enumerate(etape):
                if t < inceputuri[k]:
                    continue
                stanga, jos, facut = int(M + pas * (k + .5) - lat / 2), JOS_COLOANE - 2, 0.0
                for j, v in enumerate(valori):
                    faza = _usurare((t - inceputuri[k] - j * CRESTE) / CRESTE)
                    inalt = round(v / maxim * INALTIME_COLOANE * faza)
                    if inalt < 2:
                        continue
                    dc.rectangle((stanga, jos - inalt, stanga + lat, jos - 1), fill=paleta[j])
                    text, mijloc = grafice.numar(v, 2), jos - inalt / 2
                    if faza >= 1 and inalt >= 38:
                        dc.text((stanga + lat / 2, mijloc), text, font=f_in if inalt >= 46 else _font(INTER_SEMI, 30),
                                fill=(255, 255, 255), anchor='mm')
                    elif faza >= 1:
                        dc.text((stanga + lat + 6, mijloc), text, font=_font(INTER_SEMI, 24), fill=CERNEALA, anchor='lm')
                    jos -= inalt + 3
                    facut += v * faza
                dc.text((stanga + lat / 2, jos - 12), grafice.numar(facut if t < inceputuri[k] + CRESTE * len(valori) else suma, 2),
                        font=f_tot, fill=CERNEALA, anchor='ms')
            proc.stdin.write(cadru.tobytes())
    finally:
        _inchide(proc, wav)
    return {'durata': round(total, 1), 'etape': len(etape)}


def randeaza(art: dict, iesire: Path, ffmpeg: str = 'ffmpeg') -> dict:
    g = art['grafic']
    if g.get('etape'):
        return _randeaza_etape(art, iesire, ffmpeg)
    erori = grafice.probleme_parti(g)
    if erori:
        raise ValueError('; '.join(erori))
    scene, gata = plan(g)
    total = gata + FINAL_GRAFIC + FINAL
    suta, dupa_cifra = grafice.masura(g)
    culori = [_rgb(c) for c in grafice.culori(g)]
    moneda = {'lei': '1 leu', 'euro': '1 euro'}.get(suta)

    semn = '1' if moneda else ''
    # monede: câte o față neutră și una colorată, plus momentul întoarcerii
    neutra = _moneda([(NEUTRU, 0, 1)], semn)
    fete = [_moneda([(culori[i], a, b) for i, a, b in m], semn) for m in grafice.monede(g)]
    intoarce = [0.0] * 100
    for s in scene:
        cate = s['ultima'] - s['prima'] + 1
        for k in range(cate):  # o monedă împărțită se întoarce cu partea care o umple ultima
            intoarce[s['prima'] + k] = s['de_la'] + (s['pana'] - s['de_la']) * k / cate
    loc = [(GRILA_X + k % 10 * PAS, GRILA_Y + k // 10 * PAS) for k in range(100)]

    baza = _baza(art, f'Fiecare monedă = {moneda} din 100' if moneda else f'Fiecare cerc = 1 din 100 de {suta}')
    d = ImageDraw.Draw(baza)
    d.text((M, GRILA_Y + 10 * PAS + 5 * RAND + 36), f'Total: {grafice.suma_text(g["total"], g.get("unitate", "lei"))}',
           font=_font(INTER_SEMI, 32), fill=GRI)
    _nota(d, g, GRILA_Y + 10 * PAS + 5 * RAND + 84)

    f_nume, f_suma, f_val = _font(INTER_SEMI, 33), _font(INTER, 28), _font(INTER_BOLD, 42)
    randuri = []
    for i, ((nume, v), s) in enumerate(zip(g['parti'], scene)):
        r = Image.new('RGBA', (LATIME, 78), (0, 0, 0, 0))
        dr = ImageDraw.Draw(r)
        dr.ellipse((0, 10, 24, 34), fill=culori[i])
        valoare = grafice.la_suta_text(s["procent"]) + dupa_cifra
        loc_nume = LATIME - 40 - dr.textlength(valoare, font=f_val) - 24
        fn = f_nume
        while dr.textlength(nume, font=fn) > loc_nume and fn.size > 22:
            fn = _font(INTER_SEMI, fn.size - 2)
        dr.text((40, 2), nume, font=fn, fill=CERNEALA)
        dr.text((40, 40), grafice.suma_text(v, g.get('unitate', 'lei')), font=f_suma, fill=GRI)
        fara = r.copy()  # suma din 100 apare abia după ce s-au întors toate monedele părții
        dr.text((LATIME, 18), valoare, font=f_val, fill=CERNEALA, anchor='ra')
        randuri.append((fara, r))
    f_mare, f_sub = _font(INTER_BOLD, 92), _font(INTER, 34)
    final = _final().convert('RGB')

    wav = iesire.with_suffix('.wav')
    _sunet(total, [intoarce[k] + INTOARCERE / 2 for k in range(100)], sum(art['id'].encode()) or 1, wav)
    proc = _ffmpeg(ffmpeg, wav, iesire)
    asezate = set()  # monedele deja întoarse rămân desenate în fundal
    for x, y in loc:
        baza.paste(neutra, (x, y), neutra)
    try:
        for i in range(int(total * FPS)):
            t = i / FPS
            if t >= total - FINAL:
                k = _usurare((t - (total - FINAL)) / .35)
                proc.stdin.write((final if k >= 1 else Image.blend(baza_final, final, k)).tobytes())
                continue
            for k in range(100):
                if k not in asezate and t >= intoarce[k] + INTOARCERE:
                    ImageDraw.Draw(baza).rectangle((loc[k][0], loc[k][1], loc[k][0] + MONEDA, loc[k][1] + MONEDA), fill=HARTIE)
                    baza.paste(fete[k], loc[k], fete[k])
                    asezate.add(k)
            cadru = baza.copy()
            dc = ImageDraw.Draw(cadru)
            for k in range(100):
                if k in asezate or t < intoarce[k]:
                    continue
                x, y = loc[k]
                dc.rectangle((x, y, x + MONEDA, y + MONEDA), fill=HARTIE)
                faza = (t - intoarce[k]) / INTOARCERE
                fata = neutra if faza < .5 else fete[k]
                latime = max(2, int(MONEDA * abs(1 - 2 * faza)))
                m = fata.resize((latime, MONEDA), Image.BILINEAR)
                cadru.paste(m, (x + (MONEDA - latime) // 2, int(y - 16 * (1 - abs(1 - 2 * faza)))), m)
            activ = None
            for j, s in enumerate(scene):
                if t < s['de_la']:
                    break
                activ = j
                intrare = _usurare((t - s['de_la']) / .35)
                r = randuri[j][t >= s['pana']]
                if intrare < 1:
                    r = r.copy()
                    r.putalpha(r.getchannel('A').point(lambda v, a=intrare: int(v * a)))
                cadru.paste(r, (M, int(GRILA_Y + 10 * PAS + 24 + j * RAND + 24 * (1 - intrare))), r)
            x = GRILA_X + 10 * PAS + 24
            if activ is None:
                dc.text((x, GRILA_Y + 190), '100', font=f_mare, fill=CERNEALA)
                dc.text((x + 4, GRILA_Y + 300), f'de {suta.split()[0]}', font=f_sub, fill=GRI)
            elif t < gata + PAUZA:  # cifra crește odată cu monedele părții de acum
                s = scene[activ]
                v = s['procent'] * min(1, (t - s['de_la']) / (s['pana'] - s['de_la']))
                text = grafice.la_suta_text(s['procent']) if t >= s['pana'] else grafice.numar(v, 1)
                dc.rounded_rectangle((x + 4, GRILA_Y + 170, x + 74, GRILA_Y + 182), 6, fill=culori[activ])
                dc.text((x, GRILA_Y + 190), text, font=f_mare, fill=CERNEALA)
                dc.text((x + 4, GRILA_Y + 300), f'{suta} din 100' if moneda else 'din 100', font=f_sub, fill=GRI)
            baza_final = cadru
            proc.stdin.write(cadru.tobytes())
    finally:
        _inchide(proc, wav)
    return {'durata': round(total, 1), 'parti': len(scene)}


def main(argv: list[str]) -> int:
    articole = json.loads((ROOT / 'content' / 'articles.json').read_text(encoding='utf-8'))['articles']
    art = next(a for a in articole if a['id'] == argv[0])
    print(randeaza(art, Path(argv[1])))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
