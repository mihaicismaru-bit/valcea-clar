#!/usr/bin/env python3
"""Videoclipul vertical (Reel) VÂLCEA CLAR pentru o știre: 1080x1920, ~8–12 s.

Statisticile din decembrie 2026 au arătat că lumea se uită în medie 3–5 s, deci
titlul e pe ecran din primul cadru, urmează o singură propoziție și un final scurt
cu îndemnul de a urmări pagina.

Fotografia reală a știrii în mișcare lentă, titlul și 2–3 propoziții care apar
pe rând pe hârtie, marca „VC.”, creditul foto mereu vizibil și, la final,
valceaclar.ro. Muzica e compusă aici, din cod (acorduri simple, fără mostre),
deci nu are drepturi de terți. Fără voce, fără fețe generate, fără imagini AI.

Cadrele se desenează cu Pillow și se codează cu ffmpeg (H.264 + AAC, 30 fps),
în formatul cerut de Meta pentru Reels.
"""
from __future__ import annotations

import io
import json
import math
import re
import subprocess
import wave
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from social_vizual import (ACCENT, ALB, CERNEALA, FOTO_CONTEXT, GRI, HARTIE, SANS, SANS_BOLD, SERIF_BOLD, TAGLINE,
                           _adresa, _font, _rupe, culoare_zi)

W, H, FPS = 1080, 1920, 30
M = 64                     # marginea din stânga
LATIME_PANOU = 900         # în dreapta rămân butoanele Reels
JOS_PANOU = 1450           # sub el stau legenda și butoanele aplicației
RATA = 48000
SERIE = 'CE S-A ÎNTÂMPLAT AZI ÎN VÂLCEA'  # același început la fiecare Reel de știri


# ---------------------------------------------------------------- text

def propozitii(art: dict, maxim: int = 3) -> list[str]:
    """2–3 propoziții scurte: textul pentru Instagram, apoi dek-ul, fără să repete titlul."""
    vazute, rezultat = {art.get('headline', '').strip().lower()}, []
    for sursa in (art.get('instagram', ''), art.get('dek', '')):
        for p in re.split(r'(?<=[.!?])\s+(?=[A-ZĂÂÎȘȚŞŢ0-9„])', sursa or ''):
            p = p.strip()
            cheie = p.lower()
            if len(p) < 25 or len(p) > 170 or cheie in vazute:
                continue
            vazute.add(cheie)
            rezultat.append(p)
            if len(rezultat) == maxim:
                return rezultat
    return rezultat


def durata_text(text: str) -> float:
    return max(3.4, min(6.0, 1.6 + len(text) / 22))


# ---------------------------------------------------------------- straturi

def _panou(eticheta: str | None, text: str, titlu: bool, culoare=ACCENT) -> Image.Image:
    """Panoul de hârtie cu bara în culoarea zilei, ca un strat RGBA de lățimea LATIME_PANOU."""
    d = ImageDraw.Draw(Image.new('RGB', (10, 10)))
    interior = LATIME_PANOU - 2 * 48 - 10
    if titlu:
        for marime in range(70, 50, -4):
            f = _font(SERIF_BOLD, marime)
            linii = _rupe(d, text, f, interior, 5)
            if not linii[-1].endswith('…'):
                break
    else:
        f = _font(SANS, 54)
        linii = _rupe(d, text, f, interior, 6)
    pas = int(f.size * 1.28)
    fe = _font(SANS_BOLD, 26)
    sus = 44 + (54 if eticheta else 0)
    h = sus + pas * len(linii) + 36
    img = Image.new('RGBA', (LATIME_PANOU, h), HARTIE + (255,))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 9, h), fill=culoare)
    if eticheta:
        d.text((58, 40), eticheta, font=fe, fill=culoare)
    for i, linie in enumerate(linii):
        d.text((58, sus + i * pas), linie, font=f, fill=CERNEALA)
    return img


def _antet(sectiune: str) -> Image.Image:
    """„VC.” și secțiunea, pe o bandă albă mică, sus în stânga."""
    fv, fs = _font(SERIF_BOLD, 52), _font(SANS_BOLD, 26)
    d = ImageDraw.Draw(Image.new('RGB', (10, 10)))
    wv, ws = d.textlength('VC', font=fv), d.textlength(sectiune, font=fs)
    w = int(24 + wv + d.textlength('.', font=fv) + 26 + 2 + 22 + ws + 26)
    img = Image.new('RGBA', (w, 84), ALB + (255,))
    d = ImageDraw.Draw(img)
    d.text((24, 10), 'VC', font=fv, fill=CERNEALA)
    d.text((24 + wv, 10), '.', font=fv, fill=ACCENT)
    x = int(24 + wv + d.textlength('.', font=fv) + 26)
    d.rectangle((x, 20, x + 2, 64), fill=(200, 196, 188))
    d.text((x + 24, 28), sectiune, font=fs, fill=CERNEALA)
    return img


def _credit(text: str) -> Image.Image:
    f = _font(SANS, 24)
    d = ImageDraw.Draw(Image.new('RGB', (10, 10)))
    linii = _rupe(d, text, f, W - 2 * M - 28, 3)  # locul, anul, autorul și licența pot trece de un rând
    w = int(max(d.textlength(x, font=f) for x in linii)) + 28
    img = Image.new('RGBA', (w, 14 + 30 * len(linii)), (20, 20, 20, 215))
    for i, linie in enumerate(linii):
        ImageDraw.Draw(img).text((14, 8 + 30 * i), linie, font=f, fill=(238, 238, 238))
    return img


def _final() -> Image.Image:
    img = Image.new('RGBA', (W, H), HARTIE + (255,))
    d = ImageDraw.Draw(img)
    fv = _font(SERIF_BOLD, 230)
    wv = d.textlength('VC.', font=fv)
    x, y = (W - wv) / 2, 560
    d.text((x, y), 'VC', font=fv, fill=CERNEALA)
    d.text((x + d.textlength('VC', font=fv), y), '.', font=fv, fill=ACCENT)
    for text, f, culoare, yy in (('valceaclar.ro', _font(SERIF_BOLD, 74), CERNEALA, 880),
                                  (TAGLINE, _font(SANS, 38), GRI, 990),
                                  ('Urmărește Vâlcea Clar pentru știrile din județ', _font(SANS_BOLD, 34), ACCENT, 1110),
                                  ('Articolul complet: link în bio', _font(SANS, 30), GRI, 1170)):
        d.text(((W - d.textlength(text, font=f)) / 2, yy), text, font=f, fill=culoare)
    d.rectangle(((W - 120) / 2, 1060, (W + 120) / 2, 1066), fill=ACCENT)
    return img


# ---------------------------------------------------------------- fotografie

INALTIME_DECUPAJ = 750  # sub atât, o fotografie mărită pe tot ecranul se vede neclar


def centru_din_biblioteca(adresa: str | None) -> float | None:
    """`centru` din foto_context.json: unde e subiectul pe orizontală (0 = stânga, 1 = dreapta).

    Se alege cu ochiul, pentru fiecare poză. Fără el, poza rămâne întreagă: un decupaj automat ar putea
    tăia un om, o emblemă sau un text, cum sunt cele din pozele primite de la surse."""
    if not adresa:
        return None
    try:
        lista = json.loads(FOTO_CONTEXT.read_text(encoding='utf-8'))['fotografii']
    except (OSError, KeyError, ValueError):
        return None
    return next((f.get('centru') for f in lista if adresa in (f.get('fisier'), _adresa(f))), None)


def _coloana(img: Image.Image, centru: float, sus: int) -> Image.Image:
    """O bucată 9:16 în jurul lui `centru`, de la `sus` până jos."""
    inaltime = img.height - sus
    lat = round(inaltime * W / H)
    x = int(max(0, min(img.width - lat, centru * img.width - lat / 2)))
    return img.crop((x, sus, x + lat, img.height))


def _cer_de_taiat(img: Image.Image) -> int:
    """Câți pixeli de cer se pot tăia de sus, ca subiectul să stea deasupra casetei cu titlul, nu sub ea."""
    mic = img.convert('L').resize((90, 160)).filter(ImageFilter.GaussianBlur(1))
    detalii = ImageChops.difference(mic.crop((0, 0, 89, 160)), mic.crop((1, 0, 90, 160))).tobytes()
    brut = [sum(detalii[r * 89:(r + 1) * 89]) for r in range(160)]
    randuri = [sum(brut[max(0, r - 2):r + 3]) for r in range(160)]
    inceput = next(r for r in range(160) if randuri[r] >= 0.4 * max(randuri)) / 160
    taiat = max(0.0, min(0.3, (inceput - 0.17) / 0.83))
    return int(max(0, min(taiat * img.height, img.height - INALTIME_DECUPAJ)))


class Fotografie:
    """Pe tot ecranul (verticală sau decupată), altfel întreagă, peste fundalul ei estompat; în mișcare lentă."""

    def __init__(self, date: bytes, seed: int, centru: float | None = None):
        img = Image.open(io.BytesIO(date)).convert('RGB')
        if centru is not None and img.width / img.height >= 0.85 and img.height >= INALTIME_DECUPAJ:
            img = _coloana(img, centru, 0)
            sus = _cer_de_taiat(img)
            if sus:
                img = _coloana(Image.open(io.BytesIO(date)).convert('RGB'), centru, sus)
        raport = img.width / img.height
        self.plin = raport < 0.85  # fotografiile verticale umplu tot ecranul
        fundal = img.copy()
        fundal = _acopera(fundal, (W // 4, H // 4)).filter(ImageFilter.GaussianBlur(14)).resize((W, H))
        self.fundal = Image.blend(fundal, Image.new('RGB', (W, H), (12, 12, 12)), 0.45)
        if self.plin:
            self.cutie = (0, 0, W, H)
        else:
            h = min(int(W / raport), 1060)
            self.cutie = (0, 300, W, 300 + h)
        bw, bh = self.cutie[2] - self.cutie[0], self.cutie[3] - self.cutie[1]
        self.sursa = _acopera(img, (int(bw * 1.16), int(bh * 1.16)))
        self.directie = (-1, 1)[seed % 2]

    def cadru(self, t: float) -> Image.Image:
        """t de la 0 la 1: zoom 1.0 → 1.14 și o deplasare laterală mică."""
        e = 0.5 - 0.5 * math.cos(math.pi * t)
        bw, bh = self.cutie[2] - self.cutie[0], self.cutie[3] - self.cutie[1]
        sw, sh = self.sursa.size
        z = 1.0 + 0.14 * e
        cw, ch = sw / 1.16 / z * 1.0, sh / 1.16 / z
        cx = sw / 2 + self.directie * (sw - cw) * 0.35 * (e - 0.5)
        cy = sh / 2
        box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
        bucata = self.sursa.transform((bw, bh), Image.Transform.EXTENT, box, Image.Resampling.BICUBIC)
        cadru = self.fundal.copy()
        cadru.paste(bucata, self.cutie[:2])
        return cadru


def _acopera(img: Image.Image, marime: tuple[int, int]) -> Image.Image:
    tinta, sursa = marime[0] / marime[1], img.width / img.height
    if sursa > tinta:
        w = int(img.height * tinta)
        img = img.crop(((img.width - w) // 2, 0, (img.width - w) // 2 + w, img.height))
    else:
        h = int(img.width / tinta)
        sus = int((img.height - h) * 0.4)
        img = img.crop((0, sus, img.width, sus + h))
    return img.resize(marime, Image.Resampling.LANCZOS)


# ---------------------------------------------------------------- muzică

PROGRESII = [  # în semitonuri față de La (A2 = 110 Hz); acorduri minore/majore liniștite
    [(0, 3, 7), (-4, 0, 3), (3, 7, 10), (-2, 2, 5)],    # Am F C G
    [(0, 3, 7), (5, 8, 12), (-4, 0, 3), (-2, 2, 5)],    # Am Dm F G
    [(0, 3, 7), (-2, 2, 5), (-4, 0, 3), (-5, -1, 2)],   # Am G F E
]


def muzica(durata: float, seed: int, cale: Path) -> Path:
    """Un fundal discret: pad, arpegiu în optimi și un puls moale. Compus din cod."""
    import numpy as np
    rng = np.random.default_rng(seed)
    progresie = PROGRESII[seed % len(PROGRESII)]
    bpm = (84, 90, 96)[seed // 3 % 3]
    bataie = 60 / bpm
    n = int(durata * RATA)
    t = np.arange(n) / RATA
    out = np.zeros(n)
    hz = lambda s: 110.0 * 2 ** (s / 12)  # noqa: E731

    masura = 4 * bataie
    for i in range(int(durata / masura) + 1):
        acord = progresie[i % len(progresie)]
        a, b = int(i * masura * RATA), min(n, int((i + 1) * masura * RATA + 0.8 * RATA))
        if a >= n:
            break
        tt = t[a:b] - t[a]
        env = np.minimum(1, tt / 0.9) * np.exp(-np.maximum(0, tt - masura) / 0.35)
        for s in acord:
            for det in (-0.08, 0.08):
                f = hz(s + 12) * 2 ** (det / 12)
                out[a:b] += 0.055 * env * (np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(4 * np.pi * f * tt))
        out[a:b] += 0.07 * env * np.sin(2 * np.pi * hz(acord[0] - 12) * tt)
        note = [acord[0] + 24, acord[1] + 24, acord[2] + 24, acord[1] + 24]
        for k in range(8):
            start = a + int(k * bataie / 2 * RATA)
            if start >= n:
                break
            m = min(n - start, int(0.9 * RATA))
            tn = np.arange(m) / RATA
            f = hz(note[k % 4] + (12 if k == 6 and rng.random() < 0.5 else 0))
            ton = np.sin(2 * np.pi * f * tn) + 0.3 * np.sin(6 * np.pi * f * tn) / 3
            out[start:start + m] += 0.05 * ton * np.exp(-tn / 0.22) * np.minimum(1, tn / 0.004)
    for k in range(int(durata / bataie)):
        start = int(k * bataie * RATA)
        m = min(n - start, int(0.35 * RATA))
        tn = np.arange(m) / RATA
        faza = 2 * np.pi * (45 * tn + (70 / 18) * (1 - np.exp(-18 * tn)))
        out[start:start + m] += (0.16 if k % 2 == 0 else 0.09) * np.sin(faza) * np.exp(-tn / 0.11)
    out *= np.minimum(1, t / 0.8) * np.minimum(1, (durata - t) / 1.8)
    out /= max(1e-9, np.abs(out).max()) / 0.6
    stereo = np.stack([out, np.roll(out, 240)], axis=1)
    with wave.open(str(cale), 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATA)
        w.writeframes((stereo * 32767).astype('<i2').tobytes())
    return cale


# ---------------------------------------------------------------- montaj

def _usurare(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def plan(art: dict) -> list[dict]:
    """Scenele: titlul (vizibil din primul cadru), o propoziție, finalul. Durata în secunde."""
    scene = [{'eticheta': SERIE, 'text': art['headline'], 'titlu': True, 'durata': 3.6}]
    for p in propozitii(art, maxim=1):
        scene.append({'eticheta': None, 'text': p, 'titlu': False, 'durata': min(4.5, durata_text(p))})
    scene.append({'final': True, 'durata': 2.2})
    return scene


def randeaza(art: dict, foto: tuple[bytes, dict], iesire: Path, ffmpeg: str = 'ffmpeg') -> dict:
    """Scrie videoclipul în `iesire` și întoarce {'durata': s, 'scene': n}."""
    date, meta = foto
    seed = sum(art['id'].encode()) or 1
    scene = plan(art)
    total = sum(s['durata'] for s in scene)
    fotografie = Fotografie(date, seed, centru_din_biblioteca(meta.get('url_imagine')))
    antet = _antet(art.get('section') or 'ȘTIRI')
    credit_text = ' · '.join(x for x in (meta.get('marcaj'), meta.get('credit')) if x)
    credit = _credit(credit_text) if credit_text else None
    final = _final()
    for s in scene:
        if not s.get('final'):
            s['strat'] = _panou(s['eticheta'], s['text'], s['titlu'], culoare_zi(art))

    wav = iesire.with_suffix('.wav')
    muzica(total, seed, wav)
    cmd = [ffmpeg, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
           '-r', str(FPS), '-i', '-', '-i', str(wav),
           '-c:v', 'libx264', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '20',
           '-g', str(FPS * 2), '-c:a', 'aac', '-b:a', '128k', '-ar', str(RATA),
           '-af', 'loudnorm=I=-18:TP=-2', '-shortest', '-movflags', '+faststart', str(iesire)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cadre = int(total * FPS)
    inceput = 0.0
    limite = []
    for s in scene:
        limite.append((inceput, inceput + s['durata'], s))
        inceput += s['durata']
    try:
        for i in range(cadre):
            t = i / FPS
            cadru = fotografie.cadru(t / total).convert('RGBA')
            cadru.alpha_composite(antet, (M, 190))
            if credit and not fotografie.plin:
                # sus pe fotografie: jos o poate acoperi caseta
                cadru.alpha_composite(credit, (W - credit.width - 24, fotografie.cutie[1] + 18))
            elif credit:
                cadru.alpha_composite(credit, (M, 300))
            for a, b, s in limite:
                if not a <= t < b + 0.35:
                    continue
                intrare = 1.0 if a == 0 else _usurare((t - a) / 0.45)  # titlul: fără intrare
                iesire_ = 1 - _usurare((t - (b - 0.3)) / 0.3) if t > b - 0.3 else 1.0
                alfa = max(0.0, min(intrare, iesire_))
                if alfa <= 0:
                    continue
                if s.get('final'):
                    strat = final
                    pozitie = (0, 0)
                else:
                    strat = s['strat']
                    sus = JOS_PANOU - strat.height
                    if not fotografie.plin:  # sub fotografie, dar niciodată sub butoanele aplicației
                        sus = min(sus, fotografie.cutie[3] + 40)
                    pozitie = (M, int(sus + 60 * (1 - intrare)))
                if alfa < 1:
                    strat = strat.copy()
                    strat.putalpha(strat.getchannel('A').point(lambda v, a_=alfa: int(v * a_)))
                cadru.alpha_composite(strat, pozitie)
            proc.stdin.write(cadru.convert('RGB').tobytes())
    finally:
        proc.stdin.close()
        cod = proc.wait()
        wav.unlink(missing_ok=True)
    if cod:
        raise RuntimeError(f'ffmpeg a eșuat (cod {cod})')
    return {'durata': round(total, 1), 'scene': len(scene)}
