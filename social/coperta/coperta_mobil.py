#!/usr/bin/env python3
"""Coperta Facebook Vâlcea Clar (1640x624), cu tot textul în zona vizibilă pe telefon.

Măsurat pe o captură de telefon din 27 decembrie 2026: se văd doar coloanele 351-1289,
iar poza de profil acoperă cercul cu centrul (834, 561) și raza 205. Pe calculator se
vede toată coperta. Scrie coperta și previzualizarea în folderul dat ca argument.
"""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, S = 1640, 624, 2
VIZ = (351, 1289)
PROFIL = (834, 561, 205)
ROSU, HARTIE, CERNEALA, ALB = (196, 27, 35), (247, 246, 243), (20, 20, 20), (255, 255, 255)
SERIF_B = '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
INTER = '/usr/share/fonts/opentype/inter/Inter-'


def font(cale, marime):
    return ImageFont.truetype(cale, marime * S)


def dealuri(d):
    """Relieful județului, ton pe ton: munții spre margini, valea Oltului la mijloc."""
    rnd = random.Random(11)
    for i in range(4):
        faze = [rnd.uniform(0, 6.28) for _ in range(3)]
        puncte = []
        for x in range(0, W + 1, 4):
            t = x / W
            val = (math.sin(t * 6 + faze[0]) * .5 + math.sin(t * 13 + faze[1]) * .33 + math.sin(t * 29 + faze[2]) * .17 + 1) / 2
            margine = min(1, abs(t - .5) * 2.1) ** 1.4
            puncte.append((x * S, (430 + i * 48 - (30 + 170 * margine) * (1 - i * .17) * val) * S))
        d.polygon(puncte + [(W * S, H * S), (0, H * S)], fill=(186 - i * 11, 23 - i * 2, 31 - i * 3))


def coperta():
    im = Image.new('RGB', (W * S, H * S), ROSU)
    d = ImageDraw.Draw(im)
    dealuri(d)
    cx = W // 2 * S
    f = font(INTER + 'Bold.otf', 25)
    text, spatiu = 'ȘTIRI LOCALE · JUDEȚUL VÂLCEA', 25 * S * .14
    x = cx - (sum(d.textlength(c, font=f) for c in text) + spatiu * (len(text) - 1)) / 2
    for c in text:
        d.text((x, 62 * S), c, font=f, fill=ALB, anchor='ls')
        x += d.textlength(c, font=f) + spatiu
    f = font(SERIF_B, 124)
    lat = d.textlength('Vâlcea Clar', font=f)
    x = cx - (lat + d.textlength('.', font=f)) / 2
    d.text((x, 196 * S), 'Vâlcea Clar', font=f, fill=ALB, anchor='ls')
    d.text((x + lat, 196 * S), '.', font=f, fill=CERNEALA, anchor='ls')
    d.text((cx, 262 * S), 'Ce se întâmplă. Ce știm. Ce contează.', font=font(INTER + 'Medium.otf', 38), fill=(255, 232, 232), anchor='ms')
    d.text((cx, 318 * S), 'valceaclar.ro', font=font(INTER + 'Bold.otf', 34), fill=ALB, anchor='ms')
    return im.resize((W, H), Image.LANCZOS)


def previzualizare(cop):
    tel = cop.copy()
    d = ImageDraw.Draw(tel)
    cx, cy, r = PROFIL
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=HARTIE, outline=ALB, width=9)
    d.text((cx, cy + 30), 'VC.', font=ImageFont.truetype(SERIF_B, 120), fill=CERNEALA, anchor='ms')
    tel = tel.crop((VIZ[0], 0, VIZ[1], H))
    foaie = Image.new('RGB', (W + 80, H * 2 + 120), (228, 230, 235))
    foaie.paste(cop, (40, 40))
    foaie.paste(tel, ((W + 80 - tel.width) // 2, H + 80))
    return foaie


if __name__ == '__main__':
    iesire = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
    iesire.mkdir(parents=True, exist_ok=True)
    cop = coperta()
    cop.save(iesire / 'coperta-fb-mobil.png')
    previzualizare(cop).save(iesire / 'previzualizare-mobil.png')
