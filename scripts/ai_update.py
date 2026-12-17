#!/usr/bin/env python3
"""Actualizează secțiunile greu de extras folosind Gemini API (nivel gratuit).
Necesită secretul GEMINI_API_KEY; nu necesită Anthropic și nu configurează facturare.
Fiecare secțiune este validată; la eroare, datele existente sunt păstrate.
"""
import json, os, re, sys, datetime as dt, zoneinfo
from google import genai
from google.genai import types

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
TZ = zoneinfo.ZoneInfo("Europe/Chisinau")
SCURT = ["ian","feb","mar","apr","mai","iun","iul","aug","sep","oct","noi","dec"]
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

SYSTEM = ("Ești un asistent care actualizează date financiare și de consum din Republica Moldova. "
          "Folosește Google Search pentru informații recente, preferă sursele oficiale și nu inventa date. "
          "Returnează exclusiv JSON valid, fără explicații și fără blocuri Markdown.")

def extract_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    m = re.search(r"[\[{]", text)
    if not m: raise ValueError("răspuns fără JSON")
    end = max(text.rfind("}"), text.rfind("]"))
    return json.loads(text[m.start():end + 1])

def ask(now, name, current, task, sources):
    prompt = (f"{SYSTEM}\nAzi este {now:%d.%m.%Y}, ora {now:%H:%M} (Chișinău).\n"
              f"Secțiunea: {name}\nDate curente (JSON):\n{json.dumps(current, ensure_ascii=False)}\n\n"
              f"Sarcină: {task}\nSurse recomandate: {sources}\n"
              "Reguli: păstrează EXACT structura datelor; modifică doar informațiile confirmate; "
              "elimină ofertele expirate; adaugă oferte numai dacă există o sursă verificabilă. "
              "Dacă nu găsești informații noi, returnează datele curente neschimbate. "
              "Nu inventa dobânzi, date, linkuri sau promoții. Returnează doar JSON.")
    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.1,
            max_output_tokens=16000,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        ),
    )
    return extract_json(response.text)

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
    done = set(d.get("ok", []))     # secțiuni deja actualizate direct din surse de update.py
    def run(name, current, task, sources, validate, apply, skip_if=None):
        if skip_if and skip_if in done:
            print(f"[AI] {name}: sărit (actualizat direct din sursă)"); return
        try:
            out = ask(now, name, current, task, sources)
            if not validate(out): raise ValueError("structură invalidă")
            apply(out); ok.append(name)
        except Exception as e:
            print(f"[EROARE AI] {name}: {e}", file=sys.stderr)

    def apply_next(x):
        d["FU"]["next"] = x      # istoricul se completează doar când plafonul devine valabil

    def merge_cb(x):
        new = {r["l"]: r for r in x}
        keep = [r for r in d["CB"] if r["l"] not in new]
        d["CB"] = keep + list(new.values())
    def merge_cl(x):
        new = {r[2]: r for r in x}
        keep = [r for r in d["CL"] if r[2] not in new]
        d["CL"] = keep + list(new.values())

    run("plafon ANRE de mâine", d["FU"].get("next"),
        'Găsește plafonul ANRE pentru ziua următoare (benzină standard 95 și motorină standard, în lei/litru). '
        'Format: {"d":"15 decembrie 2026","b":28.21,"m":29.31}. Dacă ANRE nu l-a publicat încă, returnează null.',
        "anre.md, știri tv8.md, bani.md, realitatea.md, ipn.md de azi", v_next, apply_next,
        skip_if=None if dt.datetime.now(TZ).hour >= 12 else "ANRE")

    def apply_ev(x): d["EVP"], d["EVEND"], d["EV"] = x["EVP"], x["EVEND"], x["EV"]
    run("eVMS", {"EVP": d["EVP"], "EVEND": d["EVEND"], "EV": d["EV"]},
        'Găsește sesiunea de subscriere eVMS (titluri de stat pentru persoane fizice) în curs sau cea mai apropiată. '
        'EVP = perioada ca text, EVEND = ultima zi (YYYY-MM-DD), EV = [[ani, dobândă%], ...].',
        "evms.md, mf.gov.md, știri bani.md, ipn.md", v_ev, apply_ev, skip_if="eVMS")

    run("depozite", d["DEP"],
        'Actualizează cea mai bună ofertă de depozit în lei pe 12–13 luni pentru fiecare dintre cele 10 bănci licențiate din Moldova. '
        'Fiecare rând: [bancă · produs, condiții, dobândă%, link]. Ordonează descrescător după dobândă.',
        "finmarket.md/depozite și paginile oficiale ale băncilor", v_dep, lambda x: d.__setitem__("DEP", x), skip_if="depozite")

    run("cashback", d["CB"],
        'Actualizează campaniile de cashback și reduceri pe carduri. Grupuri (g) permise: maib, MICB, Eximbank, Moldcell, Paynet, Mastercard. '
        'Câmpuri: g (grup), t (titlu), d (detalii și condiții), u (expirare YYYY-MM-DD sau ""), l (link sursă). '
        'Include maib gama universal, maib liber, Moldindconbank (Mastercard/Visa), Eximbank/Intesa Sanpaolo, Moldcell Money, Paynet și campaniile Mastercard (Zilele Mastercard).',
        "maib.md, gama.maib.md, micb.md, intesasanpaolobank.md, moldcell.md, paynet.md, priceless.com", v_cb, merge_cb)

    run("cataloage supermarketuri", d["SM"],
        'Actualizează cataloagele curente ale supermarketurilor din Moldova. Rând: [magazin, perioadă ca text, expirare YYYY-MM-DD sau "", avantaj card, link catalog, site magazin sau ""]. '
        'Păstrează avantajele de card (maib gama 1% la Linella/Fidesco/Dugheana; Mastercard salarial/social 10% luni la Linella) și rândurile fără dată (Green Hills, Dugheana).',
        "mooldo.com, redu.md, croco.md, reduceri.md", v_sm, lambda x: d.__setitem__("SM", x), skip_if="cataloage")

    run("mall-uri și haine", d["CL"],
        'Actualizează reducerile la mall-uri, haine și încălțăminte din Moldova. Rând: [nume, descriere cu date, link sursă, link site]. Păstrează rândul cu partenerii maib gama (haine).',
        "shoppingmalldova.md, gama.maib.md, siturile magazinelor", v_cl, merge_cl)

    if ok:
        d["updated"] = now.astimezone(dt.timezone.utc).isoformat()
        json.dump(d, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("AI actualizat:", ", ".join(ok) or "nimic")

if __name__ == "__main__":
    main()
