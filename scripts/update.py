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

def update_fuel(d, now):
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
            md = re.search(r"Actualizat la (\d+)\s", text)
            fresh = bool(md and int(md.group(1)) == now.day)
            b = float(mb.group(1).replace(",", ".")) if mb and fresh else None
            m = float(mm.group(1).replace(",", ".")) if mm and fresh else None
            stations.append((net, addr, b, m))
        if not found: break
    priced = [s for s in stations if s[2] is not None]
    if len(priced) < 10:
        raise RuntimeError(f"petromap: prea puține stații actualizate azi ({len(priced)})")
    capb = max(s[2] for s in priced)
    capm = max(s[3] for s in priced if s[3] is not None)
    label = f"{now.day} {SCURT[now.month-1]}"
    FU = d["FU"]
    FU["cap"] = {"d": f"{now.day} {LUNI[now.month-1]} {now.year}", "b": capb, "m": capm}
    FU["sd"] = f"{now.day} {LUNI[now.month-1]} {now.year}"
    row = [label, fmt2(capb), fmt2(capm)]
    hist = FU.get("hist", [])
    if not hist or hist[-1][0] != label:
        hist.append(row)
    else:
        hist[-1] = row
    FU["hist"] = hist[-14:]
    minb = min(s[2] for s in priced)
    minm = min(s[3] for s in priced if s[3] is not None)
    who = [f"{s[0]} {s[1]}" for s in priced if s[2] == minb][:2]
    FU["min"] = {"d": label, "b": minb, "m": minm, "s": " și ".join(who) + ", Chișinău"}
    bs = [s[2] for s in priced]; ms = [s[3] for s in priced if s[3] is not None]
    FU["pk"] = {"d": label, "b": round(sum(bs)/len(bs), 2), "m": round(sum(ms)/len(ms), 2), "s": "media stațiilor din Chișinău cu preț raportat"}
    groups = {}
    for net, addr, b, m in stations:
        groups.setdefault((net, b, m), []).append(addr if b is not None or m is not None else addr + " (fără preț)")
    G = []
    for net in ORDER:
        for (n, b, m), addrs in sorted(groups.items(), key=lambda kv: (kv[0][1] is None, kv[0][1] or 0)):
            if n == net: G.append([n, b, m, "|".join(addrs)])
    d["G"] = G

def main():
    now = dt.datetime.now(TZ)
    d = json.load(open("data.json", encoding="utf-8"))
    ok = []
    for name, fn in (("BNM", update_bnm), ("bănci", update_banks), ("stații", update_fuel)):
        try:
            fn(d, now); ok.append(name)
        except Exception as e:
            print(f"[EROARE] {name}: {e}", file=sys.stderr)
    if ok:
        d["UPD"] = f"{now.day} {LUNI[now.month-1]} {now.year}, {now:%H:%M}"
        d["updated"] = now.astimezone(dt.timezone.utc).isoformat()
        json.dump(d, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("Actualizat:", ", ".join(ok) or "nimic")

if __name__ == "__main__":
    main()
