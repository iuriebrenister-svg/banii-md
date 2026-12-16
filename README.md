# Banii mei · Moldova (actualizare automată, fără chei, gratuit)

Pagina `index.html` descarcă `data.json` fără cache la fiecare deschidere și când revii în filă. Butonul „Reîncarcă datele” permite verificarea manuală a celui mai recent fișier publicat. Un robot gratuit pe GitHub rulează `scripts/update.py` în fiecare oră și reîmprospătează `data.json`.

Important: deschiderea paginii reîncarcă pachetul publicat, dar GitHub Pages este un serviciu static; browserul nu poate interoga în siguranță toate site-urile bancare și comerciale direct la fiecare vizită. Datele din surse sunt colectate în fundal de GitHub Actions, iar frecvența reală depinde de program și de disponibilitatea fiecărei surse.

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

## Ce NU se actualizează complet automat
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
6. Actions → „Actualizare date” → Run workflow (test manual).
7. Verifică rezultatul ultimei rulări: trebuie să apară verde „Success”, iar `data.json` să primească un commit nou dacă datele s-au schimbat.
8. Deschide `https://iuriebrenister-svg.github.io/banii-md/`.

## Dacă ceva nu merge
Fila Actions arată fiecare rulare. `[EROARE] ...` înseamnă că acea sursă a picat și a rămas valoarea veche;
celelalte continuă. Scripturile au fost testate doar pe text de probă, nu pe site-urile reale, deci prima rulare
poate cere mici ajustări: trimite-mi mesajul de eroare.

## Opțional: Claude + căutare web (cu cheie API, se plătește)
`scripts/ai_update.py` poate completa și cashbackul. Rulează doar dacă adaugi secretul `ANTHROPIC_API_KEY`
(Settings → Secrets and variables → Actions). Fără cheie, pasul este sărit.
