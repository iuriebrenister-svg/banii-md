# Banii mei · Moldova (actualizare automată)

Pagina `index.html` citește `data.json` la fiecare deschidere. Un script rulează automat
pe GitHub la 8:00 și 12:00 (ora Chișinăului) și reîmprospătează `data.json`.

## Ce se actualizează singur
- cursul oficial BNM (EUR, USD, RON), din XML-ul BNM;
- cursurile băncilor (bancamea.md);
- plafonul ANRE (dedus din prețurile maxime ale stațiilor), cele mai mici prețuri, mediile și toate stațiile din Chișinău (Petromap).

## Ce NU se actualizează singur
Depozite, eVMS, cashback, reduceri, cataloagele magazinelor. Acestea rămân cele din `data.json`.
Cataloagele expirate și ofertele expirate se ascund automat după data de expirare, dar ofertele noi
trebuie adăugate (prin chat cu Claude sau editând `data.json`).

## Instalare (o singură dată, ~10 minute, gratuit)
1. Creează un cont pe github.com (dacă nu ai).
2. Creează un depozit public nou, numit `banii-md` (butonul verde „New”).
3. Încarcă în depozit fișierele din acest pachet: `index.html`, `data.json`, `README.md`,
   folderul `scripts/` (cu `update.py`). Folosește „Add file → Upload files”.
4. Fișierul din folderul ascuns `.github`: la „Add file → Create new file” scrie la nume
   `.github/workflows/update.yml` și lipește conținutul fișierului `update.yml` din pachet. „Commit”.
5. Settings → Actions → General → „Workflow permissions”: alege **Read and write permissions** → Save.
6. Settings → Pages → „Build and deployment”: Source = „Deploy from a branch”, Branch = `main`, folder `/ (root)` → Save.
7. Fila Actions → „Actualizare date” → „Run workflow”, ca să testezi prima rulare.
8. Deschide `https://UTILIZATORUL-TAU.github.io/banii-md/`. Aceasta este adresa pe care o deschizi mereu, și de pe telefon.

## Dacă ceva nu merge
Fila Actions arată fiecare rulare. Mesajele `[EROARE] ...` spun care sursă a picat (site-ul și-a schimbat
structura). Scriptul păstrează atunci valorile vechi pentru acea sursă și continuă cu celelalte.

## Dacă deschizi `index.html` ca fișier local
Un fișier local nu poate citi `data.json` din același folder. Înlocuiește `UTILIZATOR` din `index.html`
(linia `DATA_URLS`) cu numele tău de utilizator GitHub; atunci pagina citește datele direct din depozit.
