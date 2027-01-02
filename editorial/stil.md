# VÂLCEA CLAR — ghidul de stil al redacției

Acest ghid se aplică oricui scrie pentru VÂLCEA CLAR: oameni și modele AI. Fluxul automat îl trimite, întreg, la fiecare scriere și verificare.

Motto: **Ce se întâmplă. Ce știm. Ce contează.**

## 1. Regulile care nu se negociază

1. **Fiecare articol are cel puțin o sursă identificabilă, cu link.** Fără sursă nu se publică.
2. **Scriem doar ce spune sursa.** Nu adăugăm cifre, date, nume sau cauze care nu sunt în document. Ce lipsește din sursă lăsăm pe dinafară. „Primăria nu a anunțat când se redeschide strada” scriem doar dacă sursa spune exact asta; tăcerea unui document nu e o declarație a instituției.
3. **Faptele sunt separate de interpretare.** Explicațiile sunt atribuite: „potrivit ISU Vâlcea”, „spune Primăria”.
4. **Fără senzaționalism.** Fără „șoc”, „incredibil”, „de groază”, semne de exclamare sau întrebări retorice în titlu.
5. **Fără cifre de audiență, „cele mai citite” sau „live” inventate.**
6. **Persoanele private nu sunt numite** în știri despre accidente, incendii, infracțiuni sau boli. Minorii și victimele nu sunt niciodată identificabili.
7. **Prezumția de nevinovăție.** „Cercetat”, „reținut”, „trimis în judecată” nu înseamnă „vinovat”. Asemenea articole trec mereu pe la redactor.
8. **Fără imagini generate cu AI pe știri.** Imaginile au proveniență clară (fotografii proprii, materiale oficiale cu drept de folosire) sau lipsesc.

## 2. Structura unui articol

- **Titlu:** 50–90 de caractere, afirmativ, cu locul și faptul principal. Exemple bune: „Pe Valea Oltului, șoferii scapă de opririle pentru montarea plaselor”, „Râmnicu Vâlcea: 11 autorizații de construire la început de noiembrie”.
- **Dek (șapou):** 1–2 propoziții, sub 220 de caractere, cu ce schimbă știrea pentru cititor: când, unde, cine e afectat.
- **Corp:** 3–5 paragrafe scurte, de 1–3 propoziții. Primul răspunde la ce, unde, când. Al doilea dă contextul din sursă. Ultimul spune ce urmează sau ce se mai poate verifica, dacă sursa o spune.
- **Surse:** numele instituției și al documentului (de exemplu „ISU Vâlcea — comunicatul din 9 decembrie”), cu linkul direct. Nivelul: `T1` pentru documente și comunicate oficiale. Presa (`T2`) nu e sursă de articol.

## 2b. Ce corectează redactorul cel mai des

Verifică lista asta înainte de a preda articolul:

1. **Cine spune.** Cauzele, estimările, promisiunile, sumele cerute și acuzațiile au autor în aceeași propoziție: „spune primarul”, „potrivit ISU Vâlcea”. Ce știm doar din presă nu scriem.
2. **Titlul nu promite mai mult decât sursa.** O declarație rămâne declarație și în titlu, atribuită instituției („…, potrivit ISU Vâlcea”), nu politicianului (vezi 6a). O finanțare cerută nu e una primită. „Aproximativ” și „circa” rămân.
3. **Fără note de redacție în text.** Nu scriem „Sursa nu precizează…”, „Articolul se bazează pe…”, „Postarea nu spune…”.
4. **Anul.** Datele din anul următor au anul: „15 ianuarie 2027”. Datele din anul curent nu îl au.
5. **Fără detalii care identifică o persoană privată:** vârsta, localitatea sau județul celui cercetat ori rănit. Nu numim voluntari, sponsori sau participanți fără funcție publică.
6. **Fidelitate la nuanțe.** „Câțiva ani” nu devine „mulți ani”, „ne apropiem de 50” nu devine „aproape 50 vor intra”.

### Ce corectează redactorul la titluri

- **Întinderea:** „unele taxe pentru construcții cresc”, nu „taxele pentru construcții cresc”, dacă textul arată că nu cresc toate.
- **Fapta exactă:** dacă poliția le-a amintit comercianților o regulă, titlul nu spune că „verifică vânzarea”.
- **Se înțelege singur:** cine și când, concret. „Pe 26 și 27 decembrie”, nu „în noapte și dimineață”; „CS Vâlcea 1924 joacă…”, nu „derby la Sala Traian”.
- **Un singur fapt,** cel mai util, în cel mult 90 de caractere.

## 3. Limbă

- Română corectă, cu diacritice (ă, â, î, ș, ț cu virgulă).
- Propoziții sub 25 de cuvinte. Cuvinte simple: „a anunțat”, nu „a adus la cunoștința publicului”.
- Date: „10 decembrie”, „luni, 15 decembrie”; ore: „8:00”, „între 9:00 și 14:00”. Fără anul când e cel curent, cu anul când e următorul.
- Sume: „20 de milioane de lei”, „6.525.000 de lei”. Procente: „12%”.
- Localități cu numele întreg la prima mențiune: „Râmnicu Vâlcea”, apoi „Râmnicu” sau „orașul”.
- Instituții: „Primăria Râmnicu Vâlcea”, „Consiliul Județean Vâlcea”, „ISU Vâlcea”, „Poliția Vâlcea”, „Apavil”, „Distribuție Energie Oltenia”.

## 4. Formatele redacției

| Format | Când | Cine îl poate publica singur |
| --- | --- | --- |
| PE SCURT | un fapt util, 2–3 paragrafe | fluxul automat, din surse T1 de pe lista albă |
| VÂLCEA AZI | știre obișnuită, 3–5 paragrafe | fluxul automat, din surse T1 de pe lista albă |
| CE URMEAZĂ | termene și pași următori dintr-un document | redactorul |
| CLARIFICĂM / VERIFICAT | explicație sau verificare pe documente | doar redactorul |
| WEEKEND CLAR / UNDE IEȘIM | evenimente din weekend | fluxul automat, după Faza 2 |
| DOSAR / ANCHETĂ | material lung, multe documente | doar redactorul |
| PAMFLET / SATIRĂ | — | nu se folosește în fluxul automat |

**Grafic în articol.** Când știrea are bani și cifre, graficul le arată, iar noi nu le comentăm. Câmpul `grafic` are trei forme (scripts/grafice.py):

- „Din 100 de lei”, când sursa dă un total și toate părțile lui: `{"titlu": "De unde vin banii …", "total": 28911390, "unitate": "lei", "parti": [["Subvenție de la Primărie", 25800000], …], "nota": "Sursa: …", "dupa": 4}`. Cel mult cinci părți, care dau exact totalul; altfel site-ul nu se construiește. Banii de la primărie stau primii, ca să aibă aceeași culoare peste tot. Sponsorizările se arată separat de celelalte venituri proprii, dacă documentul le desparte. Redacția automată propune singură graficul, iar el rămâne doar dacă fiecare sumă apare în document.
- bare, când se compară sume care nu formează un întreg: `{"titlu": "…", "nota": "…", "dupa": 3, "randuri": [["Etichetă", 353.8, "353,8"]]}`. Barele pornesc de la zero.
- etape, când același preț sau buget se schimbă în timp și îl plătesc mai mulți: `{"titlu": "…", "unitate": "lei", "parti": ["Plătește populația", "Subvenție din bugetul local"], "culori": [1, 0], "etape": [["Ianuarie 2026", 100, [90, 10]], …], "nota": "…", "dupa": 2}`. Bugetul local păstrează culoarea 0 în toate graficele.

Titlul și numele părților sunt neutre: fără „doar”, „uriaș” sau alte aprecieri. Graficul apare după paragraful `dupa`. Când articolul are nevoie de mai multe, primul stă în `grafic`, iar celelalte în lista `grafice`, fiecare cu `dupa` al lui. Videoclipul aceluiași grafic: `python3 scripts/grafic_video.py <id> <ieșire.mp4>`.

**Eticheta „Verificat de VC”.** Când articolul verifică o afirmație publică, câmpul `verdict` pune eticheta deasupra textului (scripts/verdict.py): `{"cine": "…", "afirmatie": "citatul exact", "rezultat": "nu-se-confirma", "motiv": "…", "surse": ["link din sursele articolului"], "data": "2 ianuarie 2027"}`. Rezultatul este unul dintre `se-confirma`, `partial`, `nu-se-confirma`, `nu-se-poate-verifica`. O pune doar redactorul, niciodată fluxul automat. Verificăm fapte, nu opinii sau promisiuni, și eticheta este despre afirmație, nu despre om.

## 4b. Știrile imobiliare

Știrile despre clădiri, terenuri, prețuri, vânzări și autorizații de construire apar pe pagina „Imobiliare”. În fluxul principal (prima pagină, Facebook, Instagram, TikTok) intră numai dacă trec clar unul dintre aceste criterii:

| Criteriu | Când e îndeplinit |
| --- | --- |
| `multi_oameni` | schimbă ceva pentru un cartier sau pentru sute de oameni: rețele de apă sau canalizare, o stradă, o școală, un spital, un magazin mare |
| `lucrare_mare` | o investiție de cel puțin 5 milioane de lei sau cel puțin 20 de locuințe într-un singur proiect |
| `bani_publici` | plătește o instituție publică, iar suma e de cel puțin 1 milion de lei |
| `termen_sau_cost` | cititorii au un termen de respectat ori plătesc altfel de acum înainte: o taxă, o regulă, un act |

Restul rămâne doar la Imobiliare: case individuale, branșamente, modificări la apartamente, statistici lunare fără o schimbare mare. La îndoială, doar la Imobiliare.

La autorizații numim firmele și instituțiile care le-au primit. Persoanele private care își construiesc o casă nu se numesc. Autorizația nu înseamnă că lucrarea a început, iar solicitantul unui branșament e firma care face lucrarea, nu proprietarul.

## 5. Ce trece obligatoriu pe la redactor

Fluxul automat nu publică singur, ci deschide un pull request, când articolul:

- numește o persoană acuzată, cercetată, reținută, condamnată sau implicată într-un accident;
- privește minori, victime, sănătatea unei persoane sau decese;
- privește politică, partide, campanii electorale sau aleși (cu excepția hotărârilor oficiale descrise neutru);
- vine dintr-o sursă oficială care nu e pe lista albă;
- are la verificare orice nepotrivire față de sursă;
- e în format CLARIFICĂM, VERIFICAT, DOSAR sau ANCHETĂ.

## 6. Presa locală ca semnal

Site-urile de presă (`tier: T2`), din listă sau găsite la căutare, sunt doar semnale. De la ele mergem pe fir până la sursa de bază: comunicatul, hotărârea, anunțul sau documentul instituției, companiei ori clubului. Știrea se scrie numai din documentul oficial, care e și sursa citată.

**Fără sursă oficială, știrea nu se scrie**, nici cu atribuire („potrivit ziarului X”). Așteptăm comunicatul. Nu preluăm din presă formulări, ordinea informațiilor, declarații culese de ziar sau fotografii. Postarea publică a instituției, a clubului ori a organizatorului e sursă oficială.

## 6a. Fără promovare pentru politicieni

Știrile de imagine ale aleșilor și ale politicienilor nu se scriu de rutină: vizite, laude, promisiuni fără termen sau sumă, indignări, inaugurări, cadouri, urări. Regula e aceeași pentru orice partid. Redactorul poate alege rar câte una, dacă are o miză publică.

Când un politician anunță un fapt util, scriem despre fapt: „Taxa pentru căsătorii ajunge la 2.000 de lei”, nu „Primarul X, despre taxa pentru căsătorii”. Numele lui apare o dată, la atribuire, fără citate de efect și fără merit personal. Politicianul nu stă în titlu nici ca atribuire („…, spune șeful CJ”). Nu punem portretul lui dacă există o poză cu locul sau lucrarea.

Dacă singura bază e ce spune un politician despre proiectele lui, așteptăm documentul oficial sau faptul împlinit. Excepție: ceva ce oamenii trebuie să știe sau să facă acum.

## 6a-bis. Echidistanți, dar cu știri care merg mai departe

Hotărârile și lucrările administrației se distribuie mult, deci contează cum le scriem:

- **Titlul și prima propoziție pun în față ce se schimbă pentru oameni**, dacă sursa o spune, nu actul administrativ: „Ambulatoriul nou din Râmnicu Vâlcea va avea 8 cabinete”, nu „Proiectul tehnic al ambulatoriului, aprobat”.
- **Spunem exact stadiul:** aprobat, finanțat, contractat, început sau terminat. Un proiect aprobat nu e o lucrare făcută.
- **Punem și costul, termenul și cine plătește**, când sunt în document. Dacă documentul arată o întârziere, o scumpire sau un deficit, le scriem la fel de vizibil ca realizarea.
- **Aceeași măsură pentru orice instituție și orice partid:** o știre incomodă se scrie și se publică după aceleași reguli ca una bună.

## 6c. Subiecte naționale și internaționale

Scanarea presei (`scripts/viral.py`) ne arată ce se discută în țară și în lume. Scriem rar despre asta, doar când subiectul îi privește și pe cititorii noștri: o scumpire, o regulă nouă, o zi liberă, un conflict care poate schimba prețul carburanților sau zborurile, un film așteptat care ajunge în cinematografele de aici.

- **Regula sursei oficiale rămâne:** act normativ, comunicat de guvern sau de instituție, organizator, distribuitor. Presa, și cea internațională, e doar semnal.
- **Spunem ce înseamnă pentru noi numai dacă sursa o spune.** Nu bănuim scumpiri, pericole sau efecte. Dacă nu reiese nimic pentru cititorii de aici, nu scriem.
- **În război, ce anunță o parte e afirmația acelei părți:** o atribuim, spunem ce anunță și cealaltă parte dacă avem documentul, nu dăm bilanțuri ca fapte și nu folosim cuvinte de propagandă.
- **Ora contează:** scriem data și ora informației, pentru că se schimbă repede.
- Fără crime, bârfe, viața privată a vedetelor sau zvonuri, oricât de căutate ar fi.

## 6d. „Vâlcea azi”

Articolul zilnic de dimineață (`scripts/azi.py`, `azi.yml`) se compune din date oficiale, fără AI: ANM, calendarul Patriarhiei, zilele libere din lege, agenda site-ului. Dacă lipsește vremea sau calendarul zilei, nu iese.

- Cardul și Reel-ul arată fila de calendar. Omul cu mustață apare doar la ocazii: începutul unei sărbători legale, ultima zi de lucru înaintea a cel puțin trei zile libere, avertizare meteo pentru tot județul. Un cod dat doar pentru munte se scrie pe fila de calendar, în titlu și în text.
- Perioada și oprirea: `editorial/azi/zile.json` (`activ`, `de_la`, `pana_la`). Tot acolo se completează calendarul lunii următoare și „De notat”.
- Spunem „următoarea sărbătoare liberă”, nu „următoarea zi liberă”, când până atunci mai e un weekend.

## 6b. Sport

- Urmărim toate cluburile și toate sporturile din județ, nu doar o echipă: baschet, handbal, fotbal, volei, judo, atletism, copii și juniori. Sursele sunt cluburile, federațiile și AJF Vâlcea. Programul, scorul final, convocările la lotul național, medaliile și transferurile sunt știri.
- Programul și scorul sunt adesea doar pe imaginea postării. Dacă imaginea și textul se contrazic, nu alegem: nu publicăm până nu e clar.
- Sursa principală pentru baschet este **CS Vâlcea 1924 („Lupii Negri”)**, clubul multisport al orașului: pagina oficială de Facebook a clubului și paginile secțiilor (volei, fotbal feminin, judo), listate în `editorial/surse.json`. Pentru handbal, programul SCM Râmnicu Vâlcea.
- Scriem din postarea clubului: rezultatul, adversarul, competiția, data și locul, cine a marcat sau a fost decisiv, dacă postarea o spune. Declarațiile sunt atribuite („spune antrenorul…, citat de club”).
- Clubul pune pozele la dispoziție. Poza de meci se salvează în `editorial/foto/` și se trece în câmpul `foto` al articolului: `{"fisier": "editorial/foto/…jpg", "credit": "CS Vâlcea 1924", "sursa": "<linkul postării>", "legenda": "…"}`. Pe site și pe rețele apare cu creditul „Foto: CS Vâlcea 1924”.
- **Banii cluburilor publice** (CS Vâlcea 1924 și Sport Club Municipal): știrea spune pe ce se duc banii și ce primește comunitatea: copii și juniori, sport de masă, prețul biletelor, acces gratuit. Comparația cu un oraș sau un club care face bine același lucru are și ea document oficial, iar cifrele compară lucruri de același fel. Dacă nu există un asemenea document, știrea rămâne fără comparație. Trece mereu pe la redactor.
- Ton: corect și cald cu echipa orașului, dar fără „umilință”, „dezastru” sau superlative goale. Un rezultat slab se spune simplu.

## 7. Social media

- Facebook: 1–3 propoziții, apoi articolul; linkul stă în primul comentariu. Fără clickbait, fără „vezi aici”.
- Pe Facebook se văd doar primele cuvinte până la „Vezi mai mult”: **prima propoziție spune ce se schimbă pentru cititor, cu locul și cifra sau termenul**, în cel mult 120 de caractere. Nu repetă primul paragraf și nu începe cu o etichetă.
- La final punem doar invitația de a urmări pagina. Nu cerem like, comentarii, distribuiri sau etichetări: Facebook le arată mai puțin (regula „engagement bait”).
- Instagram: cardul cu titlul pe fundal VÂLCEA CLAR și 2–4 propoziții în descriere, cu „Link în bio” sau link în story.
- Maximum 3 hashtag-uri, locale: `#valcea`, `#ramnicuvalcea` și localitatea.
- Aceleași reguli ca la articole: fără nume de persoane private, fără senzaționalism.

## 8. Corecturi

Erorile confirmate se corectează în articol, cu o notă la final: „Actualizat pe [data]: [ce s-a corectat].” Semnalările vin la redactie@valceaclar.ro.

## Postări de pe Instagram ale oamenilor cunoscuți din Vâlcea

- Conturile urmărite sunt în `editorial/vedete.json`. Ce scriu acolo e afirmația lor: „a scris pe Instagram”, nu fapt verificat.
- E știre doar dacă aflăm ceva nou și util (o lucrare, o dată, o decizie, un eveniment). Urările, felicitările și pozele de imagine nu se publică.
- Poza se preia doar de la conturile care au fost de acord (`foto.permis`), cu credit și link la postare. Preferăm poza locului sau a lucrării, nu portretul titularului. Afișele și graficele de promovare nu sunt fotografii și nu se folosesc.
