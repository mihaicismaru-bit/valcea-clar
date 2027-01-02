"""Eticheta „Verificat de VC”: o afirmație publică, pusă față în față cu documentele, și rezultatul.

Câmpul `verdict` al articolului:
  {"cine": "Primarul …", "afirmatie": "citatul exact", "rezultat": "nu-se-confirma", "motiv": "de ce, în 1–3 propoziții",
   "surse": ["https://…"], "data": "2 ianuarie 2027"}
Scara e fixă, ca aceeași etichetă să însemne mereu același lucru. `surse` sunt linkuri din lista de surse a articolului.
"""
from __future__ import annotations

import html

# rezultat: (textul etichetei, semnul, culoarea, ce înseamnă)
SCARA = {
    'se-confirma': ('Se confirmă', '✓', '#12724f', 'Documentele găsite arată același lucru.'),
    'partial': ('Parțial adevărat', '≈', '#8a5a00', 'O parte se confirmă, dar lipsește ceva care schimbă înțelesul.'),
    'nu-se-confirma': ('Nu se confirmă', '✕', '#b8334a', 'Documentele găsite nu o susțin sau arată altceva.'),
    'nu-se-poate-verifica': ('Nu se poate verifica', '?', '#5c574e', 'Nu există documente publice din care să reiasă.'),
}
OBLIGATORII = ('cine', 'afirmatie', 'rezultat', 'motiv', 'surse', 'data')


def _h(v) -> str:
    return html.escape(str(v), quote=True)


def probleme(article: dict) -> list[str]:
    v = article.get('verdict')
    if not v:
        return []
    erori = [f'verdict: lipsește „{c}”' for c in OBLIGATORII if not v.get(c)]
    if v.get('rezultat') and v['rezultat'] not in SCARA:
        erori.append(f'verdict: „{v["rezultat"]}” nu e pe scară ({", ".join(SCARA)})')
    ale_articolului = {s.get('url') for s in article.get('sources') or []}
    erori += [f'verdict: sursa nu e în lista articolului: {s}' for s in v.get('surse') or [] if s not in ale_articolului]
    return erori


def verdict_html(article: dict, adresa_scarii: str) -> str:
    v = article.get('verdict')
    if not v:
        return ''
    if erori := probleme(article):
        raise ValueError(f'{article.get("id")}: {"; ".join(erori)}')
    text, semn, culoare, _ = SCARA[v['rezultat']]
    nume = {s['url']: s['name'] for s in article['sources']}
    surse = ''.join(f'<li><a href="{_h(s)}" rel="nofollow noopener">{_h(nume[s])}</a></li>' for s in v['surse'])
    return (
        f'<section class="verdict" style="--verdict:{culoare}" aria-label="Verificarea unei afirmații">'
        f'<h2>Verificat de VC</h2><p class="verdict-cine">{_h(v["cine"])} a afirmat:</p>'
        f'<blockquote>„{_h(v["afirmatie"])}”</blockquote>'
        f'<p class="verdict-eticheta"><span aria-hidden="true">{semn}</span>{_h(text)}</p>'
        f'<p>{_h(v["motiv"])}</p><details><summary>Documentele comparate</summary><ul>{surse}</ul></details>'
        f'<p class="verdict-nota">Verificat la {_h(v["data"])}. <a href="{_h(adresa_scarii)}">Cum dăm eticheta</a></p></section>')


def scara_html() -> str:
    """Secțiunea din pagina „Despre” care explică scara."""
    randuri = ''.join(
        f'<li><strong style="color:{culoare}"><span aria-hidden="true">{semn}</span> {_h(text)}.</strong> {_h(sens)}</li>'
        for text, semn, culoare, sens in SCARA.values())
    return ('<section id="verificari"><h2>Cum verificăm afirmațiile</h2><p>Luăm o afirmație publică, așa cum a fost spusă, și o comparăm '
            f'cu documente oficiale. Eticheta este despre afirmație, nu despre persoană.</p><ul>{randuri}</ul>'
            '<p>Aceeași scară se aplică oricui. Dacă apare un document nou, schimbăm eticheta și scriem data.</p></section>')
