#!/usr/bin/env python3
"""Actualizează cu Claude API + căutare web ce nu poate fi citit simplu dintr-o pagină:
plafonul ANRE de mâine, eVMS, depozite, cashback, cataloage, mall-uri.
Necesită secretul ANTHROPIC_API_KEY. Fiecare secțiune e validată; dacă ceva nu iese bine, rămâne valoarea veche."""
import json, os, re, sys, datetime as dt, zoneinfo
import anthropic

MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")
TZ = zoneinfo.ZoneInfo("Europe/Chisinau")
SCURT = ["ian","feb","mar","apr","mai","iun","iul","aug","sep","oct","noi","dec"]
client = anthropic.Anthropic()
TOOLS = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 8}]
SYSTEM = ("Ești un asistent care actualizează date financiare și de consum din Republica Moldova. "
          "Folosește căutarea web, preferă surse oficiale și recente, nu inventa nimic. "
          "Răspunde EXCLUSIV cu JSON valid, fără text înainte sau după, fără ```.")

def extract_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    m = re.search(r"[\[{]", text)
    if not m: raise ValueError("fără JSON")
    end = max(text.rfind("}"), text.rfind("]"))
    return json.loads(text[m.start():end + 1])

def ask(now, name, current, task, sources):
    prompt = (f"Azi este {now:%d.%m.%Y}, ora {now:%H:%M} (Chișinău).\nSecțiunea: {name}\n"
              f"Date curente (JSON):\n{json.dumps(current, ensure_ascii=False)}\n\nSarcină: {task}\n"
              f"Surse recomandate: {sources}\n"
              "Reguli: păstrează EXACT aceeași structură; modifică doar ce s-a schimbat; scoate ofertele expirate "
              "(data de expirare < azi); adaugă oferte noi doar dacă le-ai găsit pe o sursă oficială; "
              "dacă nu găsești nimic nou, returnează datele curente neschimbate. Returnează doar JSON.")
    msgs = [{"role": "user", "content": prompt}]
    for _ in range(6):
        r = client.messages.create(model=MODEL, max_tokens=8000, system=SYSTEM, tools=TOOLS, messages=msgs)
        if r.stop_reason == "pause_turn":
            msgs.append({"role": "assistant", "content": r.content}); continue
        text = "".join(b.text for b in r.content if b.type == "text")
        return extract_json(text)
    raise RuntimeError("prea multe pauze")

URL = re.compile(r"^https?://")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
def v_next(x): return x is None or (isinstance(x, dict) and isinstance(x.get("d"), str) and isinstance(x.get("b"), (int, float)) and isinstance(x.get("m"), (int, float)) and 20 < x["b"] < 60 and 20 < x["m"] < 60)
def v_ev(x): return isinstance(x, dict) and isinstance(x.get("EVP"), str) and DATE.match(x.get("EVEND", "")) and isinstance(x.get("EV"), list) and len(x["EV"]) >= 1 and all(len(r) == 2 and isinstance(r[1], (int, float)) and 0 < r[1] < 30 for r in x["EV"])
def v_dep(x): return isinstance(x, list) and len(x) >= 5 and all(len(r) == 4 and isinstance(r[2], (int, float)) and 0 < r[2] < 30 and URL.match(r[3]) for r in x)
def v_cb(x): return isinstance(x, list) and all(isinstance(r, dict) and {"g","t","d","u","l"} <= set(r) and r["g"] in ("maib","MICB","Eximbank","Moldcell","Paynet","Mastercard") and (r["u"] == "" or DATE.match(r["u"])) and URL.match(r["l"]) for r in x)
def v_sm(x): return isinstance(x, list) and len(x) >= 8 and all(len(r) == 6 and (r[2] == "" or DATE.match(r[2])) and URL.match(r[4]) for r in x)
def v_cl(x): return isinstance(x, list) and len(x) >= 1 and all(len(r) == 4 and URL.match(r[2]) for r in x)

def main():
    now = dt.datetime.now(TZ)
    d = json.load(open("data.json", encoding="utf-8"))
    ok = []
    def run(name, current, task, sources, validate, apply):
        try:
            out = ask(now, name, current, task, sources)
            if not validate(out): raise ValueError("structură invalidă")
            apply(out); ok.append(name)
        except Exception as e:
            print(f"[EROARE AI] {name}: {e}", file=sys.stderr)

    def apply_next(x):
        d["FU"]["next"] = x
        if x:
            m = re.match(r"(\d+)\s+(\w+)", x["d"])
            luni = ["ianuarie","februarie","martie","aprilie","mai","iunie","iulie","august","septembrie","octombrie","noiembrie","decembrie"]
            if m and m.group(2) in luni:
                label = f"{int(m.group(1))} {SCURT[luni.index(m.group(2))]}"
                row = [label, f"{x['b']:.2f}".replace(".", ","), f"{x['m']:.2f}".replace(".", ",")]
                h = [r for r in d["FU"].get("hist", []) if r[0] != label] + [row]
                d["FU"]["hist"] = h[-14:]
    run("plafon ANRE de mâine", d["FU"].get("next"),
        'Găsește plafonul ANRE pentru ziua următoare (benzină standard 95 și motorină standard, în lei/litru). '
        'Format: {"d":"15 decembrie 2026","b":28.21,"m":29.31}. Dacă ANRE nu l-a publicat încă, returnează null.',
        "anre.md, știri tv8.md, bani.md, realitatea.md, ipn.md de azi", v_next, apply_next)

    def apply_ev(x): d["EVP"], d["EVEND"], d["EV"] = x["EVP"], x["EVEND"], x["EV"]
    run("eVMS", {"EVP": d["EVP"], "EVEND": d["EVEND"], "EV": d["EV"]},
        'Găsește sesiunea de subscriere eVMS (titluri de stat pentru persoane fizice) în curs sau cea mai apropiată. '
        'EVP = perioada ca text, EVEND = ultima zi (YYYY-MM-DD), EV = [[ani, dobândă%], ...].',
        "evms.md, mf.gov.md, știri bani.md, ipn.md", v_ev, apply_ev)

    run("depozite", d["DEP"],
        'Actualizează cea mai bună ofertă de depozit în lei pe 12–13 luni pentru fiecare dintre cele 10 bănci licențiate din Moldova. '
        'Fiecare rând: [bancă · produs, condiții, dobândă%, link]. Ordonează descrescător după dobândă.',
        "finmarket.md/depozite și paginile oficiale ale băncilor", v_dep, lambda x: d.__setitem__("DEP", x))

    run("cashback", d["CB"],
        'Actualizează campaniile de cashback și reduceri pe carduri. Grupuri (g) permise: maib, MICB, Eximbank, Moldcell, Paynet, Mastercard. '
        'Câmpuri: g (grup), t (titlu), d (detalii și condiții), u (expirare YYYY-MM-DD sau ""), l (link sursă). '
        'Include maib gama universal, maib liber, Moldindconbank (Mastercard/Visa), Eximbank/Intesa Sanpaolo, Moldcell Money, Paynet și campaniile Mastercard (Zilele Mastercard).',
        "maib.md, gama.maib.md, micb.md, intesasanpaolobank.md, moldcell.md, paynet.md, priceless.com", v_cb, lambda x: d.__setitem__("CB", x))

    run("cataloage supermarketuri", d["SM"],
        'Actualizează cataloagele curente ale supermarketurilor din Moldova. Rând: [magazin, perioadă ca text, expirare YYYY-MM-DD sau "", avantaj card, link catalog, site magazin sau ""]. '
        'Păstrează avantajele de card (maib gama 1% la Linella/Fidesco/Dugheana; Mastercard salarial/social 10% luni la Linella) și rândurile fără dată (Green Hills, Dugheana).',
        "mooldo.com, redu.md, croco.md, reduceri.md", v_sm, lambda x: d.__setitem__("SM", x))

    run("mall-uri și haine", d["CL"],
        'Actualizează reducerile la mall-uri, haine și încălțăminte din Moldova. Rând: [nume, descriere cu date, link sursă, link site]. Păstrează rândul cu partenerii maib gama (haine).',
        "shoppingmalldova.md, gama.maib.md, siturile magazinelor", v_cl, lambda x: d.__setitem__("CL", x))

    if ok:
        d["updated"] = now.astimezone(dt.timezone.utc).isoformat()
        json.dump(d, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("AI actualizat:", ", ".join(ok) or "nimic")

if __name__ == "__main__":
    main()
