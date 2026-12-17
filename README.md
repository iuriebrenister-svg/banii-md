# Banii mei · Moldova (actualizare automată, fără chei, gratuit)

Pagina `index.html` citește `data.json` la fiecare deschidere. Un robot gratuit pe GitHub rulează
`scripts/update.py` în fiecare oră și reîmprospătează `data.json`.

## Ce se actualizează singur și de unde
| Rubrică | Sursă |
|---|---|
| Curs oficial BNM | bnm.md (XML) |
| Cursuri la bănci | bancamea.md |
| Plafon ANRE de azi și de mâine | anre.md |
| Stații PECO din Chișinău, prețuri minime | petromap.eu |
| Cataloage supermarketuri | croco.md |
| Depozite în lei | finmarket.md |
| eVMS (sesiune, dobânzi) | anunțurile de pe mf.gov.md |
| Promoții Moldindconbank | micb.md |
| Licitații VMS | mf.gov.md |

## Ce NU se actualizează singur
- Cashbackul maib gama, Paynet, Moldcell, Mastercard (Zilele Mastercard), reducerile din mall-uri și haine:
  paginile lor nu au o structură pe care s-o pot citi sigur. Rămân cele din `data.json`; cele expirate se
  ascund automat. Pentru ofertele noi îmi scrii „actualizează” în chat.
- evms.md se încarcă doar cu JavaScript (nu poate fi citit de un script simplu), așa că eVMS se ia de pe mf.gov.md.

## Instalare (o singură dată, gratuit)
1. Cont pe github.com. Depozit public nou: `banii-md`.
2. Încarcă `index.html`, `data.json`, `README.md` și folderul `scripts/`.
3. Add file → Create new file: `.github/workflows/update.yml`, cu conținutul din pachet. Commit.
4. Settings → Actions → General → Workflow permissions → **Read and write permissions** → Save.
5. Settings → Pages → Deploy from a branch → `main` / root → Save.
6. Actions → „Actualizare date” → Run workflow (primul test).
7. Deschide `https://UTILIZATORUL-TAU.github.io/banii-md/`.

## Dacă ceva nu merge
Fila Actions arată fiecare rulare. `[EROARE] ...` înseamnă că acea sursă a picat și a rămas valoarea veche;
celelalte continuă. Scripturile au fost testate doar pe text de probă, nu pe site-urile reale, deci prima rulare
poate cere mici ajustări: trimite-mi mesajul de eroare.

## Opțional: Gemini + Google Search (nivel gratuit)
`scripts/ai_update.py` folosește Gemini 2.5 Flash cu Google Search pentru rubricile care nu pot fi extrase simplu.
Nu este necesară cheia Anthropic și nu trebuie activată facturarea. Creează o cheie în Google AI Studio: https://aistudio.google.com/app/apikey
Apoi adaug-o în GitHub: Settings → Secrets and variables → Actions → New repository secret, cu numele `GEMINI_API_KEY`.
Nivelul gratuit are limite de utilizare care se pot schimba; verifică-le în Google AI Studio. Pe nivelul gratuit, Google poate folosi prompturile și răspunsurile pentru îmbunătățirea produselor sale.
Fără secret, etapa AI este sărită, iar actualizarea directă a surselor continuă normal.

## Ce s-a reparat (16 decembrie 2026)
- **Plafonul ANRE** vine doar de pe anre.md. Înainte, `update.py` îl calcula ca maximul prețurilor din stații, deci putea fi greșit. Plafonul de mâine nu mai intră în istoric până nu devine valabil.
- **Prețurile din stații** peste plafon sunt limitate la plafon (un preț peste plafon e vechi sau greșit). Se acceptă prețuri actualizate în ultimele 3 zile, nu doar „azi”; înainte, dimineața aproape toate stațiile rămâneau „fără preț” și pasul pica.
- **Gemini nu mai suprascrie** depozitele, cataloagele și eVMS când au fost actualizate direct din surse în aceeași rulare. Cashbackul și mall-urile se îmbină după link: rândurile bune nu se mai șterg.
- Gemini avea limita de 8000 de tokeni cu „gândire” activă, deci JSON-ul ieșea tăiat. Limita e 16000, cu gândirea oprită.
- **Cataloagele** se îmbină cu lista existentă; înainte lista era înlocuită cu ce găsea croco.md și se pierdeau cardurile asociate.
- **MICB** adaugă doar promoții de card, nu orice promoție de pe pagină, și nu mai șterge descrierile existente.
- Ora din „Ultima actualizare” se schimbă doar dacă BNM sau ANRE au reușit. Fiecare sursă are propria oră în `data.json` → `src`.
- `data.json` conține deja datele din 16 decembrie.
