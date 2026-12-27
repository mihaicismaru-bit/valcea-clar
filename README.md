# VÂLCEA CLAR — site public

Site-ul static este publicat prin GitHub Pages la https://valceaclar.ro/.

## Sursa de publicare

Din 30 octombrie 2026, `content/articles.json` este sursa editorială a site-ului; `content/events.json`, `content/local_life.json` și resursele media păstrează datele existente. Articolele se adaugă prin schimbări revizuite, cu surse identificabile, id stabil și `current_story_ids` explicit. Articolele care nu mai sunt actuale rămân disponibile în arhivă.

Workflow-urile Pages existente construiesc și verifică datele din acest repo. Sincronizarea CIVORA nu mai este executată: vechiul director Vâlcea Clar lipsește din CIVORA main. Scripturile istorice rămân în repo, dar nu trebuie reactivate fără verificarea proprietății și prevenirea suprascrierii datelor locale. O singură cale de publicare folosește grupul de concurență `valcea-clar-civora-public-sync`.

## Redacția automată (în lucru)

Planul: [Vâlcea Clar pe pilot automat](https://claude.ai/artifact/GHDStxYup7e7UEMFZdVknx).

- `editorial/stil.md` — ghidul de stil, trimis modelelor la fiecare scriere și verificare.
- `editorial/surse.json` — paginile urmărite; `whitelist` marchează sursele oficiale care, din Faza 2, se pot publica fără aprobare.
- `scripts/colectare.py` — colectorul: un link nou pe o pagină-sursă devine un element în coadă. Nu folosește AI și nu publică. Probă locală: `python3 scripts/colectare.py --proba`.
- `.github/workflows/colectare.yml` — rulează colectorul din oră în oră și ține coada pe ramura `redactie-stare`.
- `scripts/redactie.py` + `.github/workflows/redactie.yml` — de 4 ori pe zi: triere cu Claude Haiku 5.5, scriere, verificare și o rundă de corectură cu Claude Sonnet 5.5, apoi câte un pull request pentru fiecare articol propus (fișier în `editorial/propuneri/`). Cere secretul `ANTHROPIC_API_KEY`; plafon lunar `REDACTIE_LIMITA_USD` (45 $), costul ținut în `cost.json` pe ramura de stare.
- `scripts/integreaza.py` + `.github/workflows/integrare.yml` — după merge, mută propunerea în `content/articles.json`, rulează build + verify și pornește publicarea.
- `scripts/social.py` + `.github/workflows/social.yml` — după ce articolul apare pe site, îl postează pe Facebook (text + link) și pe Instagram (card 1080x1350 + text). La publicare, `integreaza.py` scrie `editorial/social/<id>.json`; evidența și cardurile stau pe ramura de stare. Cere secretul `META_PAGE_TOKEN` (token de pagină); fără el nu postează nimic.
- `content/restaurante.json` + `scripts/ghid_restaurante.py` — ghidul „Unde ieșim → Restaurante”: lista și pagina fiecărui local. Id-ul unui local nu se schimbă, de el țin recenziile. `scripts/localuri_osm.py` și `scripts/localuri_verifica.py` (workflow `localuri.yml`) aduc localurile din OpenStreetMap și caută telefoanele pe site-urile lor; nu publică nimic.
- Prospețimea din „Unde ieșim” (regulă, nu recomandare): meniul și prețul apar doar în ziua publicării (`scripts/meniuri.py`, `content/meniuri.js`, citire la 20 de minute dimineața); „Au de obicei meniul zilei” cere o dovadă din ultimele 7 zile; programul vine numai de la local, niciodată din OpenStreetMap; telefonul și programul cer regăsire la sursă în ultimele 45 de zile (`scripts/prospetime.py`, săptămânal), iar fișele OpenStreetMap needitate de un an nu confirmă nimic. Ce expiră dispare singur.
- `content/imobiliare.json` + `scripts/imobiliare.py` — pagina „Imobiliare”: vânzările lunare (ANCPI, prelucrate de Minside) și prețurile cerute (Castela.ro), numai cifre agregate, fără anunțuri individuale. Cifrele se actualizează lunar, prin PR; după 75 de zile de la publicare dispar singure. Ambele surse cer menționarea și linkul.
- `recenzii/` + `.github/workflows/recenzii.yml` — stelele și comentariile cititorilor: Cloudflare Worker + D1, pe planul gratuit. Se publică pornind workflow-ul manual (secretele `CLOUDFLARE_API_TOKEN` și `RECENZII_CHEIE_ADMIN`), apoi adresa afișată se pune în `content/site.json` la `recenzii.api`. Cât timp e goală, site-ul nu arată stele. Comentariile se aprobă la `<adresa>/moderare`.
- **Pauză:** un fișier `sync/pauza` pe main oprește tot fluxul automat până la ștergerea lui.

## Validare

```bash
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 scripts/history_projection.py --self-test
python3 scripts/history_projection.py
python3 scripts/enrich_metadata.py
python3 scripts/verify.py
```

Pentru un PDF local, `python scripts/extract_pdf.py document.pdf --output text.json` extrage textul pe pagini; paginile scanate folosesc OCR românesc. Sunt necesare `pypdf`, `pdftoppm` și fie Tesseract cu limba română, fie Windows cu OCR românesc activ. Textul OCR poate conține erori și trebuie comparat cu paginile originale. Comanda citește documentul fără a-l publica.

Publicarea este completă numai după verificarea directă a paginii articolului, a primei pagini, a arhivei, a Local Life și a media. La nevoie, revenirea se face prin revert și o versiune Pages precedentă verificată, ținând cont de modificările apărute ulterior.
