#!/usr/bin/env python3
"""Coperte Facebook Vâlcea Clar: 3 variante la 1640x624 + previzualizări cu zonele sigure."""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1640, 624
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
OUT.mkdir(parents=True, exist_ok=True)

ROSU, HARTIE, CERNEALA, ALB = (196, 27, 35), (247, 246, 243), (20, 20, 20), (255, 255, 255)
SERIF_B = '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
INTER = '/usr/share/fonts/opentype/inter/Inter-Medium.otf'
INTER_B = '/usr/share/fonts/opentype/inter/Inter-Bold.otf'
INTER_SB = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
TAG = 'Ce se întâmplă. Ce știm. Ce contează.'
RUBRICI = ['ADMINISTRAȚIE', 'SIGURANȚĂ', 'OAMENI', 'EVENIMENTE', 'UNDE IEȘIM']

# zona sigură: pe mobil se taie lateralele (rămân ~1110 px centrali);
# jos-centru e acoperit de poza de profil.
SAFE_W = 1110
SX0 = (W - SAFE_W) // 2
SX1 = SX0 + SAFE_W


def f(path, size):
    return ImageFont.truetype(path, size)


def spaced(d, xy, text, font, fill, track=0.0, anchor_center=False):
    """Text cu spațiere între litere (track în em)."""
    extra = font.size * track
    widths = [d.textlength(c, font=font) for c in text]
    total = sum(widths) + extra * (len(text) - 1)
    x, y = xy
    if anchor_center:
        x -= total / 2
    for c, w in zip(text, widths):
        d.text((x, y), c, font=font, fill=fill)
        x += w + extra
    return total


def width_spaced(d, text, font, track):
    return sum(d.textlength(c, font=font) for c in text) + font.size * track * (len(text) - 1)


def wordmark(d, cx, y, size, ink, dot=ROSU, track=-0.01):
    """VÂLCEA CLAR centrat, cu punct roșu după."""
    fo = f(SERIF_B, size)
    t = 'VÂLCEA CLAR'
    w = width_spaced(d, t, fo, track)
    dw = d.textlength('.', font=fo)
    x = cx - (w + dw) / 2
    spaced(d, (x, y), t, fo, ink, track)
    d.text((x + w + fo.size * track, y), '.', font=fo, fill=dot)
    return x, w + dw


# ------------------------------------------------------------- A: Ziar
def varianta_ziar():
    im = Image.new('RGB', (W, H), HARTIE)
    d = ImageDraw.Draw(im)
    cx = W // 2
    # filet dublu sus
    d.rectangle((SX0, 70, SX1, 76), fill=CERNEALA)
    d.rectangle((SX0, 84, SX1, 85), fill=CERNEALA)
    fs = f(INTER_SB, 19)
    spaced(d, (SX0, 102), 'ȘTIRI LOCALE VERIFICATE', fs, CERNEALA, 0.14)
    t = 'JUDEȚUL VÂLCEA'
    spaced(d, (SX1 - width_spaced(d, t, fs, 0.14), 102), t, fs, CERNEALA, 0.14)
    d.rectangle((cx - 4, 107, cx + 4, 115), fill=ROSU)
    wordmark(d, cx, 158, 128, CERNEALA, track=-0.03)
    d.rectangle((SX0, 336, SX1, 337), fill=CERNEALA)
    # tagline italic-ish: Inter medium, centrat
    ft = f(INTER, 30)
    tw = d.textlength(TAG, font=ft)
    d.text((cx - tw / 2, 358), TAG, font=ft, fill=(60, 60, 60))
    # rubrici în benzile laterale (vizibile pe desktop), sus de poza de profil
    fr = f(INTER_B, 16)
    rub = '   ·   '.join(RUBRICI)
    rw = width_spaced(d, rub, fr, 0.12)
    spaced(d, (cx - rw / 2, 418), rub, fr, ROSU, 0.12)
    d.rectangle((SX0, 456, SX1, 456), fill=(200, 196, 188))
    fd = f(INTER_B, 22)
    dom = 'valceaclar.ro'
    d.text((SX1 - d.textlength(dom, font=fd), 476), dom, font=fd, fill=CERNEALA)
    return im


# ------------------------------------------------------------- B: Roșu
def varianta_rosu():
    im = Image.new('RGB', (W, H), ROSU)
    d = ImageDraw.Draw(im)
    # marca VC. uriașă, albă, tăiată de marginea dreaptă — element grafic
    big = f(SERIF_B, 520)
    bx, by = 900, -40
    d.text((bx, by), 'VC', font=big, fill=(209, 52, 59))
    vw = d.textlength('VC', font=big)
    d.text((bx + vw, by), '.', font=big, fill=ALB)
    # bloc de text în zona sigură, aliniat la stânga
    x = SX0 + 60
    fk = f(INTER_B, 20)
    spaced(d, (x, 70), 'ȘTIRI LOCALE · JUDEȚUL VÂLCEA', fk, ALB, 0.16)
    d.rectangle((x, 108, x + 80, 113), fill=ALB)
    fo = f(SERIF_B, 118)
    d.text((x - 6, 128), 'Vâlcea', font=fo, fill=ALB)
    d.text((x - 6, 250), 'Clar', font=fo, fill=ALB)
    cw = d.textlength('Clar', font=fo)
    d.text((x - 6 + cw, 250), '.', font=fo, fill=CERNEALA)
    ft = f(INTER, 30)
    d.text((x, 400), TAG, font=ft, fill=(255, 225, 225))
    fd = f(INTER_B, 24)
    d.text((x, 446), 'valceaclar.ro', font=fd, fill=ALB)
    return im


# ------------------------------------------------------------- C: Relief
FUNDAL_C = (16, 18, 22)


def varianta_relief():
    im = Image.new('RGB', (W, H), FUNDAL_C)
    d = ImageDraw.Draw(im)
    rnd = random.Random(11)
    n = 16
    for i in range(n):
        base = 335 + i * 20
        p = [rnd.uniform(0, 6.28) for _ in range(4)]
        pts = []
        for x in range(-10, W + 11, 5):
            t = x / W
            h = (math.sin(t * 5.3 + p[0]) * .45 + math.sin(t * 11.7 + p[1]) * .3
                 + math.sin(t * 23.9 + p[2]) * .15 + math.sin(t * 47 + p[3]) * .1 + 1) / 2
            # munții urcă spre margini, valea Oltului la mijloc
            margine = min(1, (abs(t - .5) / .5) ** 1.3 * 1.25)
            amp = (60 + 170 * margine) * (1 - i / (n + 4))
            pts.append((x, base - amp * h))
        poly = pts + [(W + 10, H + 10), (-10, H + 10)]
        d.polygon(poly, fill=FUNDAL_C)
        g = int(70 + i * 7)
        d.line(pts, fill=(g, g + 1, g + 4), width=2)
    cx = W // 2
    fk = f(INTER_B, 19)
    spaced(d, (cx, 74), 'ȘTIRI LOCALE VERIFICATE · JUDEȚUL VÂLCEA', fk, (180, 180, 180), 0.16, anchor_center=True)
    d.rectangle((cx - 30, 110, cx + 30, 114), fill=ROSU)
    wordmark(d, cx, 132, 118, ALB, track=-0.03)
    ft = f(INTER, 29)
    tw = d.textlength(TAG, font=ft)
    d.text((cx - tw / 2, 276), TAG, font=ft, fill=(215, 215, 215))
    return im


# ------------------------------------------------------------- previzualizări
def previzualizare(cop, nume):
    """Cum arată pe desktop (toată lățimea) și pe mobil (lateralele tăiate), cu poza de profil."""
    pad = 40
    dw = 1000
    dh = round(dw * H / W)
    mw = 420
    mh = round(mw * H / SAFE_W)
    canvas = Image.new('RGB', (pad * 3 + dw + mw, pad * 2 + max(dh, mh) + 120 + 60), (228, 230, 235))
    d = ImageDraw.Draw(canvas)
    fl = f(INTER_SB, 20)
    d.text((pad, 18), 'DESKTOP', font=fl, fill=(80, 80, 80))
    d.text((pad * 2 + dw, 18), 'MOBIL', font=fl, fill=(80, 80, 80))
    desk = cop.resize((dw, dh), Image.LANCZOS)
    canvas.paste(desk, (pad, pad + 10))
    mob = cop.crop((SX0, 0, SX1, H)).resize((mw, mh), Image.LANCZOS)
    canvas.paste(mob, (pad * 2 + dw, pad + 10))
    # poza de profil, centrată, suprapusă pe marginea de jos (ca pe pagină)
    for (x0, w, h) in ((pad, dw, dh), (pad * 2 + dw, mw, mh)):
        r = int(w * 0.09) if w == dw else int(w * 0.16)
        cxp, cyp = x0 + w // 2, pad + 10 + h + int(r * 0.35)
        d.ellipse((cxp - r - 4, cyp - r - 4, cxp + r + 4, cyp + r + 4), fill=ALB)
        d.ellipse((cxp - r, cyp - r, cxp + r, cyp + r), fill=(240, 239, 235))
        fo = f(SERIF_B, int(r * 0.8))
        tw = d.textlength('VC', font=fo) + d.textlength('.', font=fo)
        tx, ty = cxp - tw / 2, cyp - fo.size * 0.62
        d.text((tx, ty), 'VC', font=fo, fill=CERNEALA)
        d.text((tx + d.textlength('VC', font=fo), ty), '.', font=fo, fill=ROSU)
    canvas.save(OUT / f'previzualizare-{nume}.png')


for nume, fn in (('A-ziar', varianta_ziar), ('B-rosu', varianta_rosu), ('C-relief', varianta_relief)):
    cop = fn()
    cop.save(OUT / f'coperta-{nume}.png')
    previzualizare(cop, nume)
    print(nume)
