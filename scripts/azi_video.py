#!/usr/bin/env python3
"""Imaginea și Reel-ul articolului „Vâlcea azi”, desenate din câmpul „azi” al articolului (scripts/azi.py).

Două desene: fila de calendar, în fiecare zi, și omul zilei, la ocazii. Scena e SVG (scripts/azi/scena.js), fotografiată
cadru cu cadru în Chrome; muzica și sunetele sunt compuse din cod.

    python3 scripts/azi_video.py <propunere-sau-articol.json> <ieșire.png|ieșire.mp4>
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCENA = Path(__file__).resolve().parent / 'azi' / 'scena.html'
W, H, H_CARD, FPS, RATA = 1080, 1920, 1350, 30, 48000


def _pagina(pw, azi: dict):
    cale = os.environ.get('CHROME_PATH') or next((c for c in ('/opt/pw-browsers/chromium', '/usr/bin/google-chrome') if Path(c).exists()), None)
    browser = pw.chromium.launch(executable_path=cale)
    pagina = browser.new_page(viewport={'width': W, 'height': H})
    erori = []
    pagina.on('pageerror', lambda e: erori.append(str(e)))
    pagina.goto(SCENA.as_uri())
    incarcate = pagina.evaluate("async () => { await Promise.all([...document.fonts].map(f => f.load())); return [...document.fonts].every(f => f.status == 'loaded') }")
    if erori or not incarcate:
        raise RuntimeError(f'Scena nu s-a încărcat: {erori or "fonturi"}')
    pagina.evaluate('a => pune(a)', azi)
    return browser, pagina


def card(azi: dict, iesire: Path) -> Path:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser, pagina = _pagina(pw, azi)
        pagina.evaluate('deseneaza(1, 0)')
        fel = {} if iesire.suffix == '.png' else {'type': 'jpeg', 'quality': 93}
        pagina.screenshot(path=str(iesire), clip={'x': 0, 'y': 0, 'width': W, 'height': H_CARD}, **fel)
        browser.close()
    return iesire


def _cadre(azi: dict, folder: Path, parte: int, parti: int) -> dict:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser, pagina = _pagina(pw, azi)
        plan = pagina.evaluate('plan()')
        for i in range(parte, round(plan['durata'] * FPS), parti):
            pagina.evaluate('t => deseneaza(0, t)', i / FPS)
            pagina.screenshot(path=str(folder / f'{i:04d}.jpg'), type='jpeg', quality=94)
        browser.close()
    return plan


def sunet(fel: str, plan: dict, cale: Path) -> Path:
    """Vals mic cu hârtie ruptă și ștampilă la fila de calendar; pizzicato la omul zilei."""
    import numpy as np
    T, clipe = plan['durata'], plan['clipe']
    o, rng = np.zeros(int((T + 3) * RATA)), np.random.default_rng(1)

    def pune(t, w, g):
        i = int(max(0, t) * RATA)
        e = min(len(o), i + len(w))
        o[i:e] += g * w[:e - i]
    axa = lambda d: np.arange(int(d * RATA)) / RATA  # noqa: E731
    f = lambda n: 440 * 2 ** ((n - 69) / 12)  # noqa: E731

    def mar(t, n, g=.25, d=9):
        x = axa(.6)
        pune(t, (np.sin(2 * np.pi * f(n) * x) * np.exp(-d * x) + .35 * np.sin(8 * np.pi * f(n) * x) * np.exp(-26 * x)) * np.minimum(1, x / .002), g)

    def bas(t, n, g=.25):
        x = axa(.4)
        pune(t, np.tanh(1.6 * np.sin(2 * np.pi * f(n) * x)) * np.exp(-6 * x) * np.minimum(1, x / .004), g)

    def toba(t, g=.5):
        x = axa(.25)
        pune(t, np.sin(2 * np.pi * (50 * x + 90 * (1 - np.exp(-30 * x)) / 30)) * np.exp(-14 * x), g)

    def zgomot(t, d, g):
        x = axa(5 / d)
        w = rng.normal(size=len(x))
        w[1:] -= .9 * w[:-1]
        pune(t, w * np.exp(-d * x), g)

    def acordeon(t, n, d, g):
        x = axa(d)
        pune(t, sum(np.sin(2 * np.pi * k * f(n) * (1 + e) * x) / k for k in (1, 2, 3, 5) for e in (0, .004)) * np.minimum(1, x / .01) * np.minimum(1, (d - x) / .04), g)

    if fel == 'fila':
        acorduri = [(55, 59, 62), (50, 57, 60), (50, 57, 60), (55, 59, 62)]
        melodie = [74, 79, 83, 81, 79, 78, 76, 74, 72, 71, 69, 74]
        for q in range(int(T / .75)):
            t, c, n = q * .75, acorduri[q % 4], melodie[q % 12]
            bas(t, c[0] - 12)
            for k in (.25, .5):
                for nota in c[1:]:
                    mar(t + k, nota, .09, 12)
            acordeon(t, n, .5, .05)
            mar(t, n, .16, 7)
        for q in clipe:
            x = axa(.38)
            w = rng.normal(size=len(x))
            w[1:] -= .8 * w[:-1]
            pune(q, w * (.4 + .6 * (np.sin(2 * np.pi * 31 * x) > 0)) * np.sin(np.pi * x / .38) ** .6, .15)
        for q in {1.16, clipe[-1] + .65} if len(clipe) > 1 else {1.16}:
            toba(q, .6)
            zgomot(q, 30, .2)
            for k in (0, 4, 7, 12):
                mar(q + .15 + k * .02, 79 + k, .11, 5)
    else:
        game = {'cafea': [60, 64, 67, 72, 67, 64], 'umbrela': [57, 60, 64, 69, 64, 60], 'zapada': [65, 69, 72, 77, 72, 69],
                'munca': [48, 55, 51, 55, 48, 55], 'bucurie': [60, 67, 72, 76, 79, 84]}
        for i, (q, s) in enumerate(zip(clipe, plan['scene'])):
            sfarsit = clipe[i + 1] if i + 1 < len(clipe) else T
            pas, t, j = .3 if s == 'munca' else .19, q, 0
            while t < sfarsit - .05:
                mar(t, game[s][j % 6] + (0 if s == 'munca' else 12), .22, 13)
                if j % 2 == 0:
                    bas(t, game[s][0] - 12)
                else:
                    zgomot(t, 48, .06)
                t, j = t + pas, j + 1
            if i:
                toba(q + .12, .5)
                zgomot(q + .14, 28, .16)
            if s == 'umbrela':
                x = axa(sfarsit - q)
                pune(q, np.convolve(rng.normal(size=len(x)), np.ones(4) / 4, 'same') * np.minimum(1, x / .15) * np.minimum(1, (x[-1] - x) / .2), .07)
            if s == 'munca':
                for k, n in enumerate((55, 54, 53, 52)):
                    acordeon(q + 1 + k * .24, n, .22 if k < 3 else .5, .09)
            if s == 'bucurie':
                for k, n in enumerate((72, 76, 79)):
                    acordeon(q + .1 + k * .2, n, .16 if k < 2 else .5, .09)
    o = o[:int(T * RATA)]
    o[-int(.3 * RATA):] *= np.linspace(1, 0, int(.3 * RATA))
    o = np.tanh(o * 1.3)
    o *= .7 / abs(o).max()
    with wave.open(str(cale), 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATA)
        w.writeframes((np.stack([o, o], 1) * 32767).astype('<i2').tobytes())
    return cale


def randeaza(azi: dict, iesire: Path, ffmpeg: str = 'ffmpeg') -> dict:
    parti = min(4, os.cpu_count() or 1)
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        with ThreadPoolExecutor(parti) as ex:
            plan = list(ex.map(lambda k: _cadre(azi, folder, k, parti), range(parti)))[0]
        wav = sunet(azi['fel'], plan, folder / 'm.wav')
        subprocess.run([ffmpeg, '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', str(folder / '%04d.jpg'), '-i', str(wav),
                        '-c:v', 'libx264', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '18', '-g', str(FPS * 2),
                        '-c:a', 'aac', '-b:a', '160k', '-ar', str(RATA), '-af', 'loudnorm=I=-17:TP=-2', '-shortest', '-movflags', '+faststart', str(iesire)], check=True)
    return {'durata': round(plan['durata'], 1)}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    azi, iesire = json.loads(Path(argv[0]).read_text(encoding='utf-8'))['azi'], Path(argv[1])
    print(randeaza(azi, iesire) if iesire.suffix == '.mp4' else card(azi, iesire))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
