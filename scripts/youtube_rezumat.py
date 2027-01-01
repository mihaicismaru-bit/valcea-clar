#!/usr/bin/env python3
"""Rezumatul zilei pentru YouTube („Vâlcea, pe scurt”): 3–5 știri, cu fotografiile lor reale.

Înfățișarea se schimbă în fiecare zi a lunii și se reia luna următoare: 8 palete, 5 așezări și
3 treceri, alese după ziua lunii, deci nicio zi din aceeași lună nu arată ca alta. Marca „VC.”,
fonturile și ordinea informației rămân aceleași. Textele scurte vin din reels_rezumat.condenseaza.

    python3 scripts/youtube_rezumat.py iesire.mp4 2026-12-31 stiri.json   # probă, fără publicare
    (stiri.json: [{"id", "loc", "titlu", "puncte"}])
"""
from __future__ import annotations

import io
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

import reels_video
from reels_rezumat import INTER, INTER_BOLD, INTER_SEMI, LUNI
from social_vizual import ACCENT, SERIF_BOLD, _font, _rupe

W, H, FPS = reels_video.W, reels_video.H, reels_video.FPS
M, LATIME = 64, 860          # în dreapta stau butoanele Shorts
JOS = 1470                   # mai jos stau titlul și numele canalului
ALB, NEGRU = (255, 255, 255), (24, 22, 20)
HARTIE = (244, 239, 230)
# fundal, text, accent
PALETE = [
    (HARTIE, NEGRU, ACCENT),
    ((22, 48, 82), ALB, (255, 196, 84)),
    ((24, 78, 56), ALB, (244, 214, 130)),
    ((248, 205, 92), NEGRU, (150, 28, 32)),
    ((112, 28, 54), ALB, (255, 190, 150)),
    ((214, 232, 236), (16, 44, 58), (190, 40, 36)),
    ((34, 32, 36), ALB, (255, 112, 84)),
    ((232, 138, 92), NEGRU, (255, 246, 226)),
]
ASEZARI = ('plin', 'jumatate', 'hartie', 'cifra', 'rama')
TRECERI = ('lateral', 'sus', 'topire')
COPERTA, FINAL, TRECERE = 2.2, 2.4, 0.35


def infatisare(zi) -> dict:
    """Ziua lunii alege înfățișarea; 8, 5 și 3 nu au divizori comuni, deci combinațiile nu se repetă într-o lună."""
    i = zi.day - 1
    fundal, text, accent = PALETE[i % len(PALETE)]
    return {'fundal': fundal, 'text': text, 'accent': accent,
            'asezare': ASEZARI[i % len(ASEZARI)], 'trecere': TRECERI[i % len(TRECERI)]}


def durata_stire(s: dict) -> float:
    """Destul cât să se citească titlul și punctele."""
    litere = len(s['titlu']) + sum(len(p) for p in s['puncte'])
    return round(max(4.2, min(7.5, 1.6 + litere / 26)), 1)


# ---------------------------------------------------------------- piese

def _foto(date: bytes | None, marime: tuple[int, int], centru: float | None) -> Image.Image | None:
    if not date:
        return None
    img = Image.open(io.BytesIO(date)).convert('RGB')
    if centru is not None and img.width / img.height > marime[0] / marime[1]:
        lat = int(img.height * marime[0] / marime[1])
        x = int(max(0, min(img.width - lat, centru * img.width - lat / 2)))
        img = img.crop((x, 0, x + lat, img.height))
    return reels_video._acopera(img, marime)


def _antet(img: Image.Image, zi, n: int, pozitie: int, text, accent, pe_foto: bool) -> None:
    d = ImageDraw.Draw(img, 'RGBA')
    if pe_foto:
        for y in range(330):
            d.line((0, y, W, y), fill=(0, 0, 0, int(150 * (1 - y / 330))))
        text, accent = ALB, ALB
    pas = (W - 2 * M) / n
    for i in range(n):
        x = M + i * pas
        d.rounded_rectangle((x, 130, x + pas - 12, 138), 4, fill=(accent if i <= pozitie else text) + (255 if i <= pozitie else 70,))
    f = _font(SERIF_BOLD, 54)
    d.text((M, 168), 'VC', font=f, fill=text)
    d.text((M + d.textlength('VC', font=f), 168), '.', font=f, fill=ACCENT if pe_foto or sum(text) < 300 else accent)
    fe = _font(INTER_BOLD, 28)
    eticheta = f'PE SCURT · {zi.day} {LUNI[zi.month - 1].upper()}'
    d.text((W - M - d.textlength(eticheta, font=fe), 186), eticheta, font=fe, fill=text)


def _text(s: dict, culoare, accent, latime: int, inalt: int, mare: int = 88) -> tuple[Image.Image, list]:
    """Stratul cu locul și titlul, apoi câte un strat pentru fiecare punct; totul încape în `inalt`."""
    proba = ImageDraw.Draw(Image.new('RGB', (8, 8)))
    for m in range(mare, 47, -4):
        ft, fp = _font(SERIF_BOLD, m), _font(INTER_SEMI, max(36, int(m * 0.5)))
        titlu = _rupe(proba, s['titlu'], ft, latime, 4)
        puncte = [_rupe(proba, p, fp, latime - 40, 3) for p in s['puncte']]
        h_titlu = (56 if s.get('loc') else 0) + int(m * 1.14) * len(titlu) + 18
        h_puncte = [int(fp.size * 1.32) * len(p) + 18 for p in puncte]
        if h_titlu + sum(h_puncte) <= inalt and not titlu[-1].endswith('…') and not any(p[-1].endswith('…') for p in puncte):
            break
    cap = Image.new('RGBA', (latime + 20, h_titlu), (0, 0, 0, 0))
    d = ImageDraw.Draw(cap)
    y = 0
    if s.get('loc'):
        d.text((0, 0), s['loc'].upper(), font=_font(INTER_BOLD, 32), fill=accent)
        y = 56
    for linie in titlu:
        d.text((0, y), linie, font=ft, fill=culoare)
        y += int(m * 1.14)
    straturi = []
    for linii, h in zip(puncte, h_puncte):
        st = Image.new('RGBA', (latime + 20, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(st)
        d.rounded_rectangle((0, 8, 9, h - 20), 4, fill=accent)
        for k, linie in enumerate(linii):
            d.text((36, k * int(fp.size * 1.32)), linie, font=fp, fill=culoare)
        straturi.append(st)
    return cap, straturi


def _credit(img: Image.Image, text: str, x: int, y: int, latime: int) -> None:
    """Creditul fotografiei, lipit sub marginea de sus a pozei; `y` e prima linie."""
    if not text:
        return
    f = _font(INTER, 22)
    d = ImageDraw.Draw(img, 'RGBA')
    linii = _rupe(d, text, f, latime - 24, 3)
    w = max(d.textlength(linie, font=f) for linie in linii) + 24
    d.rectangle((x, y, x + w, y + 12 + 28 * len(linii)), fill=(0, 0, 0, 150))
    for k, linie in enumerate(linii):
        d.text((x + 12, y + 5 + 28 * k), linie, font=f, fill=(240, 240, 240))


# ---------------------------------------------------------------- scenele

class Scena:
    """Un fundal fix, o fotografie în mișcare lentă și straturile de text care intră pe rând."""

    def __init__(self, fundal: Image.Image, durata: float):
        self.fundal, self.durata = fundal, durata
        self.foto = self.cutie = self.masca = self.deasupra = None
        self.straturi: list[tuple[Image.Image, int, int, float]] = []

    def pune_foto(self, foto: Image.Image, cutie: tuple[int, int, int, int], masca: Image.Image | None = None):
        self.foto, self.cutie, self.masca = foto, cutie, masca

    def cadru(self, t: float) -> Image.Image:
        img = self.fundal.copy()
        if self.foto:
            x0, y0, x1, y1 = self.cutie
            z = 1 + 0.07 * min(1, t / self.durata)
            w, h = self.foto.size
            cw, ch = w / z, h / z
            box = ((w - cw) / 2, (h - ch) / 2, (w + cw) / 2, (h + ch) / 2)
            img.paste(self.foto.transform((x1 - x0, y1 - y0), Image.Transform.EXTENT, box, Image.Resampling.BILINEAR),
                      (x0, y0), self.masca)
        if self.deasupra:
            img.paste(self.deasupra, (0, 0), self.deasupra)
        for strat, x, y, start in self.straturi:
            a = reels_video._usurare((t - start) / 0.4) if start > 0 else 1
            if a <= 0:
                continue
            if a < 1:
                strat = strat.copy()
                strat.putalpha(strat.getchannel('A').point(lambda v: int(v * a)))
            img.paste(strat, (x, int(y + 36 * (1 - a))), strat)
        return img


def _strat_gol() -> Image.Image:
    return Image.new('RGBA', (W, H), (0, 0, 0, 0))


def scena_stire(s: dict, foto: tuple[bytes, dict] | None, i: int, n: int, zi, stil: dict) -> Scena:
    fundal, text, accent = stil['fundal'], stil['text'], stil['accent']
    meta = foto[1] if foto else {}
    centru = reels_video.centru_din_biblioteca(meta.get('url_imagine')) if foto else None
    credit = ' · '.join(x for x in (meta.get('marcaj'), meta.get('credit')) if x)
    asezare = stil['asezare'] if foto else 'cifra'
    sc = Scena(Image.new('RGB', (W, H), fundal), durata_stire(s))
    strat = _strat_gol()

    def scrie(culoare, acc, x, y, latime, jos, mare=88, de_jos=False):
        cap, puncte = _text(s, culoare, acc, latime, jos - y, mare)
        if de_jos:
            y = jos - cap.height - sum(p.height for p in puncte)
        sc.straturi.append((cap, x, y, 0))
        y += cap.height
        for k, p in enumerate(puncte):
            sc.straturi.append((p, x, y, 0.6 + 0.7 * k))
            y += p.height

    if asezare == 'plin':
        inchis = fundal if sum(fundal) < 330 else NEGRU
        sc.pune_foto(_foto(foto[0], (W, H), centru), (0, 0, W, H))
        strat = _umbra_jos_strat(inchis, 620, 1000)
        _antet(strat, zi, n, i, ALB, ALB, True)
        _credit(strat, credit, M, 262, W - 2 * M)
        scrie(ALB, accent if sum(accent) > 400 else (255, 196, 84), M, 800, LATIME, JOS, de_jos=True)
    elif asezare == 'jumatate':
        sc.pune_foto(_foto(foto[0], (W, 860), centru), (0, 0, W, 860))
        _antet(strat, zi, n, i, text, accent, True)
        _credit(strat, credit, 0, 860 - 12 - 28 * _linii(credit, W - 24), W)
        ImageDraw.Draw(strat).rectangle((0, 860, W, 872), fill=accent)
        scrie(text, accent, M, 926, LATIME, JOS)
    elif asezare == 'hartie':
        _antet(strat, zi, n, i, text, accent, False)
        cap, puncte = _text(s, text, accent, LATIME + 60, 620, 84)
        sc.straturi.append((cap, M, 290, 0))
        y = 290 + cap.height + 26
        h = min(620, JOS - y - sum(p.height for p in puncte) - 40)
        ImageDraw.Draw(strat).rectangle((M - 14, y - 14, W - M + 14, y + h + 14), outline=accent, width=6)
        sc.pune_foto(_foto(foto[0], (W - 2 * M, h), centru), (M, y, W - M, y + h))
        _credit(strat, credit, M, y + h - 12 - 28 * _linii(credit, W - 2 * M - 24), W - 2 * M)
        y += h + 44
        for k, p in enumerate(puncte):
            sc.straturi.append((p, M, y, 0.6 + 0.7 * k))
            y += p.height
    elif asezare == 'cifra':
        _antet(strat, zi, n, i, text, accent, False)
        d = ImageDraw.Draw(strat)
        sus = 860
        if foto:
            d.text((M - 8, 300), str(i + 1), font=_font(SERIF_BOLD, 430), fill=accent)
            masca = Image.new('L', (620, 520), 0)
            ImageDraw.Draw(masca).rounded_rectangle((0, 0, 619, 519), 44, fill=255)
            sc.pune_foto(_foto(foto[0], (620, 520), centru), (W - M - 620, 300, W - M, 820), masca)
            _credit(strat, credit, W - M - 590, 790 - 12 - 28 * _linii(credit, 560 - 24), 560)
        else:
            d.text((M - 8, 250), str(i + 1), font=_font(SERIF_BOLD, 560), fill=accent)
            sus = 900
        scrie(text, accent, M, sus, LATIME, JOS)
    else:  # rama
        if foto:
            spate = _foto(foto[0], (W // 4, H // 4), centru).filter(ImageFilter.GaussianBlur(12)).resize((W, H))
            sc.fundal = Image.blend(spate, Image.new('RGB', (W, H), (10, 10, 10)), 0.5)
        d = ImageDraw.Draw(strat)
        d.rounded_rectangle((36, 250, W - 36, JOS + 20), 36, fill=fundal)
        _antet(strat, zi, n, i, ALB, ALB, True)
        cutie = (64, 278, W - 64, 830)
        masca = Image.new('L', (cutie[2] - cutie[0], cutie[3] - cutie[1]), 0)
        ImageDraw.Draw(masca).rounded_rectangle((0, 0, masca.width - 1, masca.height - 1), 22, fill=255)
        # rama stă sub fotografie, deci se desenează în fundal
        sc.fundal.paste(strat, (0, 0), strat)
        strat = _strat_gol()
        sc.pune_foto(_foto(foto[0], masca.size, centru), cutie, masca)
        _credit(strat, credit, 84, 810 - 12 - 28 * _linii(credit, 880), 904)
        scrie(text, accent, 84, 870, 840, JOS - 20, 80)
    sc.deasupra = strat
    return sc


def _umbra_jos_strat(culoare, de_la: int, plin: int) -> Image.Image:
    masca = Image.new('L', (1, H))
    for y in range(H):
        masca.putpixel((0, y), int(236 * max(0, min(1, (y - de_la) / (plin - de_la)))))
    strat = Image.new('RGBA', (W, H), tuple(culoare) + (255,))
    strat.putalpha(masca.resize((W, H)))
    return strat


def _linii(credit: str, latime: int) -> int:
    return len(_rupe(ImageDraw.Draw(Image.new('RGB', (8, 8))), credit, _font(INTER, 22), latime, 3)) if credit else 0


def scena_coperta(stiri: list[dict], foto: tuple[bytes, dict] | None, zi, stil: dict) -> Scena:
    """Data și prima știre sunt pe ecran din primul cadru: acolo se decide dacă omul rămâne."""
    fundal, text, accent = stil['fundal'], stil['text'], stil['accent']
    sc = Scena(Image.new('RGB', (W, H), fundal), COPERTA)
    strat = _strat_gol()
    # trei coperți, după așezarea zilei: poza pe tot ecranul, sus sau jos
    fel = 'sus' if not foto or stil['asezare'] == 'jumatate' else 'tot' if stil['asezare'] in ('plin', 'rama') else 'jos'
    cutie = {'tot': (0, 0, W, H), 'sus': (0, 0, W, 820), 'jos': (0, 790, W, H)}[fel]
    if fel == 'tot':
        fundal = fundal if sum(fundal) < 330 else NEGRU
        text, accent = ALB, accent if sum(accent) > 400 else (255, 196, 84)
        strat = _umbra_jos_strat(fundal, 480, 900)
    d = ImageDraw.Draw(strat)
    if foto:
        centru = reels_video.centru_din_biblioteca(foto[1].get('url_imagine'))
        sc.pune_foto(_foto(foto[0], (cutie[2], cutie[3] - cutie[1]), centru), cutie)
        credit = ' · '.join(x for x in (foto[1].get('marcaj'), foto[1].get('credit')) if x)
        sus = {'tot': 130, 'sus': 820 - 12 - 28 * _linii(credit, W - 24), 'jos': 814}[fel]
        _credit(strat, credit, 0, sus, W)
    if fel != 'tot':
        y = 820 if fel == 'sus' else 778
        d.rectangle((0, y, W, y + 12), fill=accent)
    y = {'tot': 860, 'sus': 880, 'jos': 170}[fel]
    d.text((M, y), f'VÂLCEA, PE SCURT · {zi.day} {LUNI[zi.month - 1].upper()}', font=_font(INTER_BOLD, 38), fill=accent)
    for m in range(112, 60, -4):
        f = _font(SERIF_BOLD, m)
        linii = _rupe(d, stiri[0]['titlu'], f, LATIME + 40, 3)
        if not linii[-1].endswith('…'):
            break
    y += 70
    for linie in linii:
        d.text((M, y), linie, font=f, fill=text)
        y += int(m * 1.14)
    rest = {2: 'două', 3: 'trei', 4: 'patru'}[len(stiri) - 1]
    d.text((M, y + 24), f'și încă {rest} știri din județ', font=_font(INTER_SEMI, 44), fill=text)
    sc.deasupra = strat
    return sc


def scena_final(stil: dict) -> Scena:
    fundal, text, accent = stil['fundal'], stil['text'], stil['accent']
    img = Image.new('RGB', (W, H), fundal)
    d = ImageDraw.Draw(img)
    f = _font(SERIF_BOLD, 220)
    d.text((M, 520), 'VC', font=f, fill=text)
    d.text((M + d.textlength('VC', font=f), 520), '.', font=f, fill=accent)
    d.text((M, 810), 'Știrile Vâlcii,', font=_font(SERIF_BOLD, 88), fill=text)
    d.text((M, 912), 'în fiecare seară.', font=_font(SERIF_BOLD, 88), fill=text)
    d.text((M, 1060), 'Articolele complete și sursele:', font=_font(INTER, 38), fill=text)
    d.text((M, 1112), 'valceaclar.ro', font=_font(INTER_BOLD, 52), fill=accent)
    return Scena(img, FINAL)


def _trece(vechi: Image.Image, nou: Image.Image, x: float, fel: str) -> Image.Image:
    x = reels_video._usurare(x)
    if fel == 'topire':
        return Image.blend(vechi, nou, x)
    img = Image.new('RGB', (W, H))
    if fel == 'lateral':
        dx = int(W * x)
        img.paste(vechi, (-dx, 0))
        img.paste(nou, (W - dx, 0))
    else:
        img.paste(vechi, (0, 0))
        img.paste(nou, (0, int(H * (1 - x))))
    return img


def randeaza(stiri: list[dict], fotografii: dict, zi, iesire: Path, ffmpeg: str = 'ffmpeg') -> dict:
    """stiri: [{id, loc, titlu, puncte}]; fotografii: id -> (octeți, meta) sau None."""
    stil = infatisare(zi)
    n = len(stiri)
    scene = [scena_coperta(stiri, fotografii.get(stiri[0]['id']), zi, stil)]
    scene += [scena_stire(s, fotografii.get(s['id']), i, n, zi, stil) for i, s in enumerate(stiri)]
    scene.append(scena_final(stil))
    total = sum(s.durata for s in scene)
    wav = iesire.with_suffix('.wav')
    reels_video.muzica(total, zi.day, wav)
    cmd = [ffmpeg, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
           '-r', str(FPS), '-i', '-', '-i', str(wav), '-c:v', 'libx264', '-profile:v', 'high',
           '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '19', '-g', str(FPS * 2),
           '-c:a', 'aac', '-b:a', '160k', '-ar', str(reels_video.RATA), '-af', 'loudnorm=I=-16:TP=-1.5',
           '-shortest', '-movflags', '+faststart', str(iesire)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        ultim = None
        for sc in scene:
            for i in range(round(sc.durata * FPS)):
                t = i / FPS
                cadru = sc.cadru(t)
                if ultim is not None and t < TRECERE:
                    cadru = _trece(ultim, cadru, t / TRECERE, stil['trecere'])
                proc.stdin.write(cadru.tobytes())
            ultim = sc.cadru(sc.durata)
    finally:
        proc.stdin.close()
        cod = proc.wait()
        wav.unlink(missing_ok=True)
    if cod:
        raise RuntimeError(f'ffmpeg a eșuat (cod {cod})')
    return {'durata': round(total, 1), 'stiri': n, 'asezare': stil['asezare']}


if __name__ == '__main__':
    import json
    import sys
    from datetime import date

    import reels
    lista = json.loads(Path(sys.argv[3]).read_text(encoding='utf-8'))
    poze = {s['id']: reels.foto_reala(json.loads((reels.social.SOCIAL / f'{s["id"]}.json').read_text(encoding='utf-8')))
            for s in lista}
    print(randeaza(lista, poze, date.fromisoformat(sys.argv[2]), Path(sys.argv[1])))
