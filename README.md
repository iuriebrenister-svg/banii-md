# Banii mei · Moldova (actualizare automată completă)

Pagina `index.html` citește `data.json` la fiecare deschidere. Un robot pe GitHub îl reîmprospătează
la 8:00 și 12:00 (ora Chișinăului), în două trepte:

## Treapta 1 · surse directe (gratuit, fără cheie)
`scripts/update.py`: curs oficial BNM (XML), cursurile băncilor (bancamea.md), stațiile PECO din Chișinău
și plafonul ANRE de azi (Petromap).

## Treapta 2 · Claude cu căutare web (are nevoie de cheie API, se plătește)
`scripts/ai_update.py` actualizează ce nu se poate citi simplu dintr-o pagină:
plafonul ANRE de mâine, sesiunea eVMS, depozitele, cashbackul și campaniile pe carduri,
cataloagele supermarketurilor, reducerile din mall-uri. Fiecare secțiune este validată; dacă un rezultat
arată greșit, rămâne valoarea veche. Treapta rulează doar dacă există secretul `ANTHROPIC_API_KEY`.

Cost orientativ: 6 apeluri cu căutare web pe rulare, la 2 rulări pe zi. Poate însemna zeci de dolari pe lună;
verifică prețurile pe console.anthropic.com și pune o limită lunară de cheltuieli. Pentru a reduce costul,
șterge două dintre orele din `cron` din `.github/workflows/update.yml` (de exemplu păstrează doar `0 5,6`).

## Instalare (o singură dată)
1. Creează un depozit public `banii-md` pe github.com.
2. Încarcă `index.html`, `data.json`, `README.md` și folderul `scripts/` (cu `update.py` și `ai_update.py`).
3. Creează fișierul `.github/workflows/update.yml` (Add file → Create new file) cu conținutul din pachet.
4. Settings → Actions → General → Workflow permissions → **Read and write permissions** → Save.
5. Settings → Pages → Deploy from a branch → `main` / root → Save.
6. (Doar pentru treapta 2) Cheie API: console.anthropic.com → API keys → Create key. În GitHub:
   Settings → Secrets and variables → Actions → New repository secret, nume `ANTHROPIC_API_KEY`, valoarea = cheia.
7. Actions → „Actualizare date” → Run workflow, pentru primul test.
8. Deschide `https://UTILIZATORUL-TAU.github.io/banii-md/`.

## Dacă ceva nu merge
Fila Actions arată fiecare rulare. `[EROARE] ...` înseamnă că acea sursă a picat și a rămas valoarea veche.
Nu am putut testa scripturile pe site-urile reale, doar logica lor pe date de test, deci prima rulare poate cere ajustări.

## Dacă deschizi `index.html` ca fișier local
Un fișier local nu poate citi `data.json` din același folder. Înlocuiește `UTILIZATOR` din `index.html`
(linia `DATA_URLS`) cu numele tău de utilizator GitHub.
