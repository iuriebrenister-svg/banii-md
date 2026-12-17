#!/usr/bin/env python3
"""Actualizează data.json: curs BNM, cursuri bănci, stații PECO din Chișinău.
Fiecare sursă e în try/except: dacă una pică, rămân valorile vechi."""
import json, re, sys, datetime as dt, zoneinfo
from xml.etree import ElementTree as ET
import requests
from bs4 import BeautifulSoup

TZ = zoneinfo.ZoneInfo("Europe/Chisinau")
HDR = {"User-Agent": "Mozilla/5.0 (compatible; banii-md-updater)"}
LUNI = ["ianuarie","februarie","martie","aprilie","mai","iunie","iulie","august","septembrie","octombrie","noiembrie","decembrie"]
SCURT = ["ian","feb","mar","apr","mai","iun","iul","aug","sep","oct","noi","dec"]
ORDER = ["Rompetrol","Now Oil","Petrom","Lukoil","Bemol","Vento","E-GAZ","Fox Petrol","PrimOil","Tirex Petrol","TLX","Avante","Pemo","Altele"]
BRANDS = {"rompetrol":"Rompetrol","lukoil":"Lukoil","petrom":"Petrom","bemol":"Bemol","nowoil":"Now Oil","now-oil":"Now Oil",
          "vento":"Vento","e-gaz":"E-GAZ","egaz":"E-GAZ","tirex":"Tirex Petrol","tirex-petrol":"Tirex Petrol","interacces-oil":"Tirex Petrol",
          "fox-petrol":"Fox Petrol","fox":"Fox Petrol","primoil":"PrimOil","avante":"Avante","tlx":"TLX","pemo":"Pemo"}
BANKS = {"MAIB":"maib","maib":"maib","OTP Bank":"OTP Bank","FinComBank":"FinComBank","Comerțbank":"Comerțbank","Comertbank":"Comerțbank",
         "Eximbank":"Eximbank","Moldindconbank":"Moldindconbank","ProCredit Bank":"ProCredit Bank","EuroCreditBank":"EuroCreditBank","Victoriabank":"Victoriabank"}

def get(url):
    r = requests.get(url, headers=HDR, timeout=40); r.raise_for_status(); return r

def fnum(t):
    m = re.search(r"\d+[.,]\d+", t or "")
    return float(m.group().replace(",", ".")) if m else None

def fmt2(x): return f"{x:.2f}".replace(".", ",")

def update_bnm(d, now):
    url = f"https://www.bnm.md/ro/official_exchange_rates?get_xml=1&date={now:%d.%m.%Y}"
    root = ET.fromstring(get(url).content)
    off = {"MDL": 1}
    for v in root.iter("Valute"):
        c = v.findtext("CharCode")
        if c in ("EUR", "USD", "RON"):
            off[c] = round(float(v.findtext("Value").replace(",", ".")) / float(v.findtext("Nominal") or 1), 4)
    if len(off) == 4:
        d["FX"]["off"] = off
    else:
        raise RuntimeError("BNM: lipsesc valute")

def update_banks(d, now):
    html = get("https://bancamea.md/curs-valutar/").text
    soup = BeautifulSoup(html, "lxml")
    m = re.search(r"Curs valutar la (\d\d\.\d\d\.\d{4})", soup.get_text(" "))
    label = m.group(1) if m else f"{now:%d.%m.%Y}"
    banks = []
    for tr in soup.find_all("tr"):
        tds = tr.find_all(["td", "th"])
        if len(tds) < 7: continue
        name = tds[0].get_text(" ", strip=True)
        if name not in BANKS: continue
        v = [fnum(td.get_text(" ")) for td in tds[1:7]]
        ron = [v[4], v[5]] if v[4] and v[5] else None
        banks.append([BANKS[name], [v[0], v[1]], [v[2], v[3]], ron])
    if len(banks) < 6:
        raise RuntimeError(f"bancamea: doar {len(banks)} bănci")
    d["FX"]["banks"] = banks
    d["FX"]["d"] = f"{label} (curs oficial BNM: {now:%d.%m.%Y})"

def strip_brand(left):
    w = left.split()
    for k in (3, 2, 1):
        if len(w) > 2 * k and [x.lower() for x in w[:k]] == [x.lower() for x in w[-k:]]:
            return " ".join(w[k:-k])
    return left

def fresh_enough(text, now):
    """Prețul stației e acceptat dacă a fost actualizat în ultimele 3 zile (nu doar „azi”)."""
    md = re.search(r"Actualizat la (\d+)\s", text)
    return bool(md and (now.day - int(md.group(1))) % 31 <= 3)

def update_fuel(d, now):
    FU = d["FU"]
    capb, capm = FU["cap"]["b"], FU["cap"]["m"]      # plafonul oficial ANRE, nu max. prețurilor din stații
    stations, seen = [], set()
    for p in range(1, 10):
        url = "https://petromap.eu/country/md/chisinau" + (f"?page={p}" if p > 1 else "")
        soup = BeautifulSoup(get(url).text, "lxml")
        found = 0
        for a in soup.find_all("a", href=re.compile(r"/station/")):
            href = a["href"]
            if href in seen: continue
            seen.add(href); found += 1
            slug = href.split("/station/")[1]
            key = slug.rsplit("-chisinau-", 1)[0] if "-chisinau-" in slug else slug
            net = BRANDS.get(key, "Altele")
            text = a.get_text(" ", strip=True)
            left = text.split(" · ")[0]
            addr = strip_brand(left) or left
            mb = re.search(r"Super 95 \(E5\)\s*([\d.,]+)\s*MDL", text)
            mm = re.search(r"Diesel\s*([\d.,]+)\s*MDL", text)
            ok = fresh_enough(text, now)
            b = float(mb.group(1).replace(",", ".")) if mb and ok else None
            m = float(mm.group(1).replace(",", ".")) if mm and ok else None
            # un preț peste plafon e imposibil: e vechi sau greșit, deci se limitează la plafon
            clip = False
            if b is not None and b > capb + 0.005: b, clip = capb, True
            if m is not None and m > capm + 0.005: m, clip = capm, True
            stations.append((net, addr, b, m, clip))
        if not found: break
    priced = [s for s in stations if s[2] is not None or s[3] is not None]
    if len(priced) < 10:
        raise RuntimeError(f"petromap: prea puține stații cu preț recent ({len(priced)})")
    label = f"{now.day} {SCURT[now.month-1]}"
    real_b = [s[2] for s in priced if s[2] is not None and not s[4]] or [capb]
    real_m = [s[3] for s in priced if s[3] is not None and not s[4]] or [capm]
    minb, minm = min(real_b), min(real_m)
    who = [f"{s[0]} {s[1]}" for s in priced if s[2] == minb and not s[4]][:2]
    FU["sd"] = f"{now.day} {LUNI[now.month-1]} {now.year}"
    FU["min"] = {"d": label, "b": minb, "m": minm, "s": (" și ".join(who) or "—") + ", Chișinău"}
    bs = [s[2] for s in priced if s[2] is not None]; ms = [s[3] for s in priced if s[3] is not None]
    FU["pk"] = {"d": label, "b": round(sum(bs)/len(bs), 2), "m": round(sum(ms)/len(ms), 2),
                "s": "media stațiilor din Chișinău cu preț raportat (limitată la plafon)"}
    groups = {}
    for net, addr, b, m, clip in stations:
        both_cap = clip and (b in (None, capb)) and (m in (None, capm))
        groups.setdefault((net, b, m, bool(both_cap)), []).append(addr if (b is not None or m is not None) else addr + " (fără preț)")
    G = []
    for net in ORDER:
        for (n, b, m, flag), addrs in sorted(groups.items(), key=lambda kv: (kv[0][1] is None, kv[0][1] or 0)):
            if n == net:
                row = [n, b, m, "|".join(addrs)]
                if flag: row.append(1)
                G.append(row)
    d["G"] = G


# ---------- ANRE: plafon de azi și de mâine ----------
def parse_anre(text):
    t = re.sub(r"\s+", " ", text)
    m = re.search(r"(?:aplicabil|valabil)[^\d]{0,60}?(\d\d\.\d\d\.\d{4})(?:\s*[-–]\s*(\d\d\.\d\d\.\d{4}))?", t)
    b = re.search(r"Benzin[ăa]\s*(?:standard\s*)?(?:COR\s*)?95[^\d]{0,40}?(\d+[.,]\d{2})", t)
    mo = re.search(r"Motorin[ăa]\s*(?:standard)?[^\d]{0,40}?(\d+[.,]\d{2})", t)
    if not (m and b and mo): raise RuntimeError("ANRE: format neașteptat")
    p = lambda x: dt.datetime.strptime(x, "%d.%m.%Y").date()
    pb, pm = float(b.group(1).replace(",", ".")), float(mo.group(1).replace(",", "."))
    if not (15 < pb < 60 and 15 < pm < 60): raise RuntimeError(f"ANRE: valori imposibile {pb}/{pm}")
    start = p(m.group(1)); end = p(m.group(2)) if m.group(2) else start
    return start, end, pb, pm

def update_anre(d, now):
    text = BeautifulSoup(get("https://anre.md/").text, "lxml").get_text("\n")
    start, end, b, m = parse_anre(text)
    today = now.date(); FU = d["FU"]
    ld = lambda x: f"{x.day} {LUNI[x.month-1]} {x.year}"
    lab = lambda x: f"{x.day} {SCURT[x.month-1]}"
    def hist_set(day, b, m):
        row = [lab(day), fmt2(b), fmt2(m)]
        h = [r for r in FU.get("hist", []) if r[0] != row[0]] + [row]
        FU["hist"] = h[-14:]
    if start <= today <= end:
        FU["cap"] = {"d": f"{start.day}–{end.day} {LUNI[end.month-1]} {end.year}" if end > start else ld(start), "b": b, "m": m}
        FU["capd"] = today.isoformat()
        hist_set(today, b, m)
        if FU.get("next") and FU["next"].get("d", "").startswith(str(today.day) + " "): FU["next"] = None
    elif start > today:
        FU["next"] = {"d": ld(start), "b": b, "m": m}   # plafonul de mâine NU intră în istoric până nu devine valabil
    else:
        raise RuntimeError("ANRE: perioadă expirată")

# ---------- Cataloage: croco.md ----------
SITES = {"Linella": ("https://www.linella.md", "gama: 1% (min. 100 MDL). Mastercard salarial/social: 10% luni (max. 100 MDL/lună)"),
         "Fidesco": ("https://www.fidesco.md", "gama: 1% (min. 100 MDL)"), "Kaufland": ("https://www.kaufland.md", "–"),
         "METRO": ("https://www.metro.md", "–"), "Nr1": ("https://nr1.md", "–"), "Rogob": ("https://www.rogob.md", "–")}
def parse_croco(soup):
    rows = []
    for a in soup.find_all("a", href=re.compile(r"/catalog/")):
        t = a.get_text(" ", strip=True)
        m = re.search(r"Catalog (.+?) Supermarketuri.*?Valabil p[âa]n[ăa] la (\d\d\.\d\d\.\d{4})", t)
        if not m: continue
        name = m.group(1).replace("Local Discounter", "Local").replace("Slavena MegaMarket", "Slavena")
        name = re.sub(r"^METRO$", "Metro", name).replace("Nr1", "Nr.1")
        until = dt.datetime.strptime(m.group(2), "%d.%m.%Y").date()
        rows.append((name, until, a["href"]))
    return rows

def update_catalogs(d, now):
    rows = parse_croco(BeautifulSoup(get("https://croco.md/ro/category/supermarkets").text, "lxml"))
    if len(rows) < 5: raise RuntimeError(f"croco: doar {len(rows)} cataloage")
    today = now.date()
    keep = [r for r in d["SM"] if r[2] == "" or dt.date.fromisoformat(r[2]) >= today]   # scoate expirate, păstrează restul
    have = {(r[0].lower(), r[2]) for r in keep}
    for name, until, href in sorted(rows, key=lambda r: r[1]):
        if until < today or (name.lower(), until.isoformat()) in have: continue
        site, card = SITES.get(name.replace("Nr.1", "Nr1").replace("Metro", "METRO"), ("", "–"))
        if href.startswith("/"): href = "https://croco.md" + href
        keep.append([name, f"până la {until:%d.%m.%Y}", until.isoformat(), card, href, site])
        have.add((name.lower(), until.isoformat()))
    d["SM"] = sorted(keep, key=lambda r: (r[2] == "", r[2]))

# ---------- Depozite: finmarket.md ----------
BANKMAP = [("EuroCreditBank", "EuroCreditBank"), ("COMERŢBANK", "Comerțbank"), ("COMERȚBANK", "Comerțbank"), ("Finanţe", "FinComBank"), ("Finanțe", "FinComBank"),
           ("ENERGBANK", "Energbank"), ("Moldindconbank", "Moldindconbank"), ("VICTORIABANK", "Victoriabank"), ("AGROINDBANK", "maib"),
           ("Intesa", "Intesa Sanpaolo Bank (ex-Eximbank)"), ("ProCredit", "ProCredit Bank"), ("OTP", "OTP Bank")]
def parse_finmarket(text, links):
    flat = re.sub(r"\s+", " ", text)
    parts = re.split(r"(?=Depozit la termen fix \(Standard\))", flat)
    best = {}
    for i in range(1, len(parts)):
        ctx, body = parts[i-1][-110:], parts[i][:700]
        name = next((v for k, v in BANKMAP if k in ctx), None)
        mt = re.search(r"Verificat: \d{2}\.\d{2}\.\d{4}(?:,? \d{2}:\d{2})?\s+(?P<prod>.+?)\s+Sursă:.*?(?P<term>\d+) luni Min\. (?P<min>[\d ]+?) MDL.*?Dobândă Anuală\s+(?P<rate>\d+\.\d+)%", body)
        if not name or not mt or int(mt.group("term")) not in (12, 13): continue
        rate = float(mt.group("rate"))
        if name in best and best[name][2] >= rate: continue
        prod = mt.group("prod").strip()
        bonus = "Include bonus" in body
        cond = f"{mt.group('term')} luni, min. {mt.group('min').strip()} MDL" + (", bonus inclus" if bonus else "")
        best[name] = [f"{name} · {prod}", cond, rate, links.get(prod, "https://www.finmarket.md/depozite")]
    return list(best.values())

def update_deposits(d, now):
    soup = BeautifulSoup(get("https://www.finmarket.md/depozite").text, "lxml")
    links = {a.get_text(strip=True): a["href"] for a in soup.find_all("a", href=True)}
    dep = parse_finmarket(soup.get_text("\n"), links)
    if len(dep) < 8: raise RuntimeError(f"finmarket: doar {len(dep)} bănci")
    d["DEP"] = sorted(dep, key=lambda r: -r[2])

# ---------- eVMS: anunțurile Ministerului Finanțelor ----------
def update_evms(d, now):
    for base in ("https://mf.gov.md/ro", "https://mf.gov.md/en", "https://mf.gov.md/"):
        try: soup = BeautifulSoup(get(base).text, "lxml")
        except Exception: continue
        for a in soup.find_all("a", href=True):
            t = a.get_text(" ", strip=True)
            m = re.search(r"(\d+)\s*[-–]\s*(\d+)\s+(\w+)\s+(\d{4}).{0,12}subscri.{0,30}eVMS", t)
            if not m: continue
            href = a["href"] if a["href"].startswith("http") else "https://mf.gov.md" + a["href"]
            page = BeautifulSoup(get(href).text, "lxml").get_text(" ")
            ev = [[int(y), float(r.replace(",", "."))] for y, r in re.findall(r"maturitate de (\d+) ani?,? rata anual[ăa] a dob[âa]nzii de (\d+[.,]\d+)%", page)]
            if len(ev) < 2: continue
            mo = LUNI.index(m.group(3)) + 1 if m.group(3) in LUNI else None
            if not mo: continue
            d["EVP"] = f"{m.group(1)}–{m.group(2)} {m.group(3)} {m.group(4)}"
            d["EVEND"] = f"{m.group(4)}-{mo:02d}-{int(m.group(2)):02d}"
            d["EV"] = ev
            return
    raise RuntimeError("eVMS: anunț negăsit")

# ---------- Cashback Moldindconbank: promoțiile active ----------
MICB_KW = re.compile(r"cashback|card|mastercard|visa|apple pay|google pay", re.I)
def update_micb(d, now):
    soup = BeautifulSoup(get("https://micb.md/").text, "lxml")
    today = now.date(); new = []
    for a in soup.find_all("a", href=re.compile(r"/promotions?/")):
        title = a.get_text(" ", strip=True)
        if len(title) < 20 or not MICB_KW.search(title): continue
        ctx = (a.parent.parent or a.parent).get_text(" ", strip=True)
        m = re.search(r"(\d\d\.\d\d\.\d{4})\s*[-–]\s*(\d\d\.\d\d\.\d{4})", ctx) or re.search(r"[Pp][âa]n[ăa] (?:pe|la)\s+(\d\d\.\d\d\.\d{4})()", ctx)
        if not m: continue
        end = dt.datetime.strptime(m.group(2) or m.group(1), "%d.%m.%Y").date()
        if end < today: continue
        href = a["href"] if a["href"].startswith("http") else "https://micb.md" + a["href"]
        new.append({"g": "MICB", "t": title, "d": "Detalii și condiții pe pagina promoției.", "u": end.isoformat(), "l": href})
    links = {x["l"] for x in d["CB"]}
    added = [x for x in new if x["l"] not in links]
    if not new: raise RuntimeError("micb: nicio promoție de card găsită")
    d["CB"] = d["CB"] + added

# ---------- VMS: rezultatele licitațiilor (mf.gov.md) ----------
def update_vmsa(d, now):
    url = "https://mf.gov.md/ro/datoria-sectorului-public/pia%C8%9Ba-primar%C4%83-a-vms/licita%C8%9Bii-vms"
    soup = BeautifulSoup(get(url).text, "lxml")
    best = {}
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 5: continue
        a = tds[0].find("a")
        try: day = dt.datetime.strptime(tds[1].get_text(strip=True), "%d.%m.%Y").date()
        except ValueError: continue
        typ, term = tds[2].get_text(" ", strip=True), tds[3].get_text(" ", strip=True)
        rate = fnum(tds[4].get_text())
        if not a or rate is None: continue
        term_l = f"{term} zile" if term.isdigit() else term
        href = a["href"] if a["href"].startswith("http") else "https://mf.gov.md" + a["href"]
        key = (typ, term_l)
        if key not in best or best[key][0] < day:
            best[key] = (day, typ, term_l, rate, href)
    if len(best) < 4: raise RuntimeError(f"VMS: doar {len(best)} tipuri")
    rows = sorted(best.values(), key=lambda r: (r[0], r[2]), reverse=True)[:10]
    d["VMSA"] = [[f"{r[0]:%d.%m.%Y}", r[1], r[2], r[3], r[4]] for r in rows]

def main():
    now = dt.datetime.now(TZ)
    d = json.load(open("data.json", encoding="utf-8"))
    ok = []
    steps = (("BNM", update_bnm), ("bănci", update_banks), ("ANRE", update_anre), ("stații", update_fuel), ("cataloage", update_catalogs),
             ("depozite", update_deposits), ("eVMS", update_evms), ("VMS", update_vmsa), ("cashback MICB", update_micb))
    src = d.get("src", {})
    for name, fn in steps:
        try:
            fn(d, now); ok.append(name); src[name] = now.astimezone(dt.timezone.utc).isoformat()
        except Exception as e:
            print(f"[EROARE] {name}: {e}", file=sys.stderr)
    d["src"] = src; d["ok"] = ok
    if "BNM" in ok or "ANRE" in ok:
        d["UPD"] = f"{now.day} {LUNI[now.month-1]} {now.year}, {now:%H:%M}"
    if ok:
        d["updated"] = now.astimezone(dt.timezone.utc).isoformat()
        json.dump(d, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("Actualizat:", ", ".join(ok) or "nimic")

if __name__ == "__main__":
    main()
