#!/usr/bin/env python3
"""Reel-ul de seară „Vâlcea, pe scurt”: 3–5 știri ale zilei, pe hârtie, fără fotografii.

Modelul e cel al primelor Reels VÂLCEA CLAR: copertă cu data, apoi câte un cadru
pe știre (bare de progres sus, „VC.” și secțiunea, locul cu roșu, un titlu
scurt serif și 2–3 puncte), apoi „Știrile Vâlcii, fără zgomot.” și îndemnul
de urmărire. Muzica e aceeași, compusă din cod.

Titlurile scurte și punctele le scrie Haiku din textul deja publicat (fără
informații noi); fără cheie API sau dacă apelul nu merge, le scoate din titlu și
din dek.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from social_vizual import ACCENT, CERNEALA, SERIF_BOLD, _font, _rupe
import reels_video

W, H, FPS = reels_video.W, reels_video.H, reels_video.FPS
HARTIE = (242, 238, 232)
GRI_TEXT, GRI_LINIE, GRI_BARA = (110, 106, 100), (205, 200, 192), (200, 196, 190)
INTER = ['/usr/share/fonts/opentype/inter/Inter-Regular.otf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']
INTER_BOLD = ['/usr/share/fonts/opentype/inter/Inter-Bold.otf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
INTER_SEMI = ['/usr/share/fonts/opentype/inter/Inter-SemiBold.otf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
M = 72
LATIME = 830   # în dreapta rămân butoanele Reels
LUNI = ['ianuarie', 'februarie', 'martie', 'aprilie', 'mai', 'iunie', 'iulie', 'august', 'septembrie',
        'octombrie', 'noiembrie', 'decembrie']
NUMERE = {3: 'Trei', 4: 'Patru', 5: 'Cinci'}

# ---------------------------------------------------------------- textele scurte

SCHEMA = {
    'type': 'object',
    'properties': {'stiri': {'type': 'array', 'items': {
        'type': 'object',
        'properties': {'id': {'type': 'string'}, 'loc': {'type': 'string'}, 'titlu': {'type': 'string'},
                       'puncte': {'type': 'array', 'items': {'type': 'string'}}},
        'required': ['id', 'loc', 'titlu', 'puncte'], 'additionalProperties': False}}},
    'required': ['stiri'], 'additionalProperties': False,
}
INSTRUCTIUNI = (
    'Ești redactorul VÂLCEA CLAR. Pentru fiecare știre scrie, în română, doar din textul dat, fără nimic nou:\n'
    '- loc: localitatea sau instituția, scurt, cu majuscule normale (ex. „Râmnicu Vâlcea”, „ISU Vâlcea”);\n'
    '- titlu: titlu scurt de cel mult 32 de caractere, la obiect, fără două puncte;\n'
    '- puncte: 2 fapte esențiale (3 doar dacă sunt date practice: zi, loc, preț), fiecare de cel mult 60 de caractere, fără punct la final.\n'
    'Cifrele, datele și numele rămân exact ca în text. Ton calm, fără senzațional.')


def _scurt(text: str, maxim: int) -> str:
    text = text.strip().rstrip('.')
    if len(text) <= maxim:
        return text
    taiat = text[:maxim].rsplit(' ', 1)[0].rstrip(' ,;:')
    return taiat + '…'


def fara_ai(art: dict) -> dict:
    """Varianta fără model: titlul (sau prima lui parte) și propozițiile scurte din text, întregi."""
    titlu = art['headline'].strip()
    if len(titlu) > 60:
        parte = re.split(r'[:;,]\s', titlu, maxsplit=1)[0]
        titlu = parte if len(parte) >= 15 else titlu
    puncte = [p.rstrip('.') for p in reels_video.propozitii(art, 4) if len(p) <= 110][:2]
    return {'id': art['id'], 'loc': '', 'titlu': titlu, 'puncte': puncte or [art['dek'].split('. ')[0].rstrip('.')]}


def condenseaza(arts: list[dict], client=None, cost=None) -> list[dict]:
    rezervă = {a['id']: fara_ai(a) for a in arts}
    if client is None:
        return [rezervă[a['id']] for a in arts]
    import redactie
    text = '\n\n'.join(f'id={a["id"]}\nsecțiune: {a.get("section", "")}\ntitlu: {a["headline"]}\n'
                       f'dek: {a.get("dek", "")}\ntext: {a.get("instagram", "")}' for a in arts)
    try:
        resp = client.messages.create(
            model=redactie.MODEL_TRIERE, max_tokens=3000, system=INSTRUCTIUNI,
            messages=[{'role': 'user', 'content': text}],
            output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': SCHEMA}})
        if cost is not None:
            cost.adauga(redactie.MODEL_TRIERE, resp.usage)
        primite = {s['id']: s for s in redactie._text_json(resp)['stiri']}
    except Exception as err:
        print(f'Haiku nu a mers ({type(err).__name__}: {str(err)[:160]}); folosesc titlurile scurtate.')
        primite = {}
    rezultat = []
    for a in arts:
        s = primite.get(a['id'])
        if s and s.get('titlu') and s.get('puncte'):
            s = {'id': a['id'], 'loc': _scurt(s['loc'], 40), 'titlu': _scurt(s['titlu'], 44),
                 'puncte': [_scurt(p, 70) for p in s['puncte'][:3]]}
        rezultat.append(s or rezervă[a['id']])
    return rezultat


# ---------------------------------------------------------------- desen

def _cadru_gol(eticheta: str, segmente: int = 0, umplute: float = 0.0) -> Image.Image:
    img = Image.new('RGB', (W, H), HARTIE)
    d = ImageDraw.Draw(img)
    sus = 250
    if segmente:
        pas, gol = (W - 2 * M) / segmente, 12
        for i in range(segmente):
            x0 = M + i * pas
            d.rectangle((x0, sus - 60, x0 + pas - gol, sus - 52), fill=GRI_BARA)
            p = max(0.0, min(1.0, umplute - i))
            if p > 0:
                d.rectangle((x0, sus - 60, x0 + (pas - gol) * p, sus - 52), fill=ACCENT)
    fv = _font(SERIF_BOLD, 58)
    d.text((M, sus), 'VC', font=fv, fill=CERNEALA)
    d.text((M + d.textlength('VC', font=fv), sus), '.', font=fv, fill=ACCENT)
    fe = _font(INTER_BOLD, 26)
    d.text((W - M - d.textlength(eticheta, font=fe), sus + 26), eticheta, font=fe, fill=CERNEALA)
    d.line((M, sus + 92, W - M, sus + 92), fill=GRI_LINIE, width=2)
    d.rectangle((M, sus + 88, M + 56, sus + 95), fill=ACCENT)
    jos = 1560
    d.line((M, jos, W - M, jos), fill=GRI_LINIE, width=2)
    d.text((M, jos + 22), 'valceaclar.ro', font=_font(INTER_BOLD, 30), fill=CERNEALA)
    d.text((M, jos + 64), 'Ce se întâmplă. Ce știm. Ce contează.', font=_font(INTER, 26), fill=GRI_TEXT)
    return img


def _strat(latime: int, inaltime: int) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new('RGBA', (latime, inaltime), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def _bloc_titlu(kicker: str, titlu: str, marime: int, sub: str = '') -> Image.Image:
    img, d = _strat(W - 2 * M, 900)
    y = 0
    if kicker:
        d.text((0, 0), kicker.upper(), font=_font(INTER_BOLD, 30), fill=ACCENT)
        y = 64
    randuri = 4 if marime > 90 else 3
    for m in range(marime, marime - 24, -4):
        f = _font(SERIF_BOLD, m)
        if not any(_rupe(d, p, f, LATIME, randuri)[-1].endswith('…') for p in titlu.split('\n')):
            break
    marime = f.size
    linii = [l for parte in titlu.split('\n') for l in _rupe(d, parte, f, LATIME, randuri)]
    for linie in linii:
        d.text((0, y), linie, font=f, fill=CERNEALA)
        y += int(marime * 1.14)
    if sub:
        fs = _font(INTER, 38)
        y += 30
        for linie in _rupe(d, sub, fs, LATIME, 3):
            d.text((0, y), linie, font=fs, fill=GRI_TEXT)
            y += 50
    return img.crop((0, 0, img.width, y + 10))


def _punct(text: str) -> Image.Image:
    img, d = _strat(W - 2 * M, 300)
    f = _font(INTER, 40)
    linii = _rupe(d, text, f, LATIME - 44, 3)
    d.rectangle((0, 20, 12, 32), fill=ACCENT)
    for i, linie in enumerate(linii):
        d.text((40, i * 54), linie, font=f, fill=CERNEALA)
    return img.crop((0, 0, img.width, len(linii) * 54 + 6))


def _final() -> Image.Image:
    img = _cadru_gol('VÂLCEA CLAR')
    d = ImageDraw.Draw(img)
    f = _font(SERIF_BOLD, 96)
    y = 560
    for linie in ('Știrile Vâlcii,', 'fără zgomot.'):
        d.text((M, y), linie, font=f, fill=CERNEALA)
        y += 112
    fb = _font(INTER_SEMI, 34)
    text = 'Urmărește pagina'
    w = d.textlength(text, font=fb)
    d.rounded_rectangle((M, y + 40, M + w + 72, y + 118), radius=39, fill=ACCENT)
    d.text((M + 36, y + 58), text, font=fb, fill=(255, 255, 255))
    fs = _font(INTER, 34)
    y += 170
    for linie in _rupe(d, 'Ai o informație din localitatea ta? Scrie-ne pe Messenger.', fs, LATIME, 3):
        d.text((M, y), linie, font=fs, fill=GRI_TEXT)
        y += 46
    return img


def _apare(t: float, start: float, durata: float = 0.4) -> float:
    x = max(0.0, min(1.0, (t - start) / durata))
    return 1 - (1 - x) ** 3


def _pune(cadru: Image.Image, strat: Image.Image, x: int, y: int, alfa: float) -> None:
    if alfa <= 0:
        return
    if alfa < 1:
        strat = strat.copy()
        strat.putalpha(strat.getchannel('A').point(lambda v: int(v * alfa)))
    cadru.paste(strat, (x, int(y + 30 * (1 - alfa))), strat)


def data_ro(zi) -> str:
    return f'{zi.day} {LUNI[zi.month - 1]}'.upper()


def randeaza(stiri: list[dict], sectiuni: dict, zi, iesire: Path, ffmpeg: str = 'ffmpeg') -> dict:
    """stiri: [{id, loc, titlu, puncte}] în ordine; sectiuni: id -> secțiune."""
    n = len(stiri)
    coperta = _bloc_titlu(data_ro(zi), 'Vâlcea,\npe scurt', 124, f'{NUMERE.get(n, n)} lucruri de știut azi')
    scene = [('coperta', 3.0)]
    straturi = {}
    for s in stiri:
        titlu = _bloc_titlu(s['loc'], s['titlu'], 84)
        puncte = [_punct(p) for p in s['puncte']]
        straturi[s['id']] = (titlu, puncte)
        scene.append((s['id'], 2.8 + 0.8 * len(puncte)))
    scene.append(('final', 3.4))
    total = sum(d for _, d in scene)
    final = _final()
    baza_coperta = _cadru_gol('PE SCURT')

    wav = iesire.with_suffix('.wav')
    reels_video.muzica(total, sum(str(zi).encode()) or 1, wav)
    cmd = [ffmpeg, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
           '-r', str(FPS), '-i', '-', '-i', str(wav), '-c:v', 'libx264', '-profile:v', 'high',
           '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '20', '-g', str(FPS * 2),
           '-c:a', 'aac', '-b:a', '128k', '-ar', str(reels_video.RATA), '-af', 'loudnorm=I=-18:TP=-2',
           '-shortest', '-movflags', '+faststart', str(iesire)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        inceput, idx = 0.0, 0
        for nume, durata in scene:
            baze = {}
            for i in range(int(round(durata * FPS))):
                t = i / FPS
                if nume == 'coperta':
                    cadru = baza_coperta.copy()
                    _pune(cadru, coperta, M, 640, _apare(t, 0.15, 0.6))
                elif nume == 'final':
                    cadru = final.copy() if t > 0.35 else Image.blend(baze.setdefault('ultim', ultim), final, t / 0.35)
                else:
                    progres = idx - 1 + t / durata
                    cadru = _cadru_gol(sectiuni.get(nume, ''), n, progres)
                    titlu, puncte = straturi[nume]
                    _pune(cadru, titlu, M, 440, _apare(t, 0.1))
                    y = 440 + titlu.height + 50
                    for k, p in enumerate(puncte):
                        _pune(cadru, p, M, y, _apare(t, 0.9 + 0.7 * k))
                        y += p.height + 34
                    ultim = cadru
                proc.stdin.write(cadru.tobytes())
            inceput += durata
            idx += 1
    finally:
        proc.stdin.close()
        cod = proc.wait()
        wav.unlink(missing_ok=True)
    if cod:
        raise RuntimeError(f'ffmpeg a eșuat (cod {cod})')
    return {'durata': round(total, 1), 'stiri': n}


if __name__ == '__main__':
    import sys
    from datetime import date
    arts = [json.loads(Path(p).read_text(encoding='utf-8')) for p in sys.argv[2:]]
    stiri = condenseaza(arts)
    print(json.dumps(stiri, ensure_ascii=False, indent=1))
    print(randeaza(stiri, {a['id']: a.get('section', '') for a in arts}, date.today(), Path(sys.argv[1])))
