#!/usr/bin/env python3
"""CROSSTENOR-625 / holiday-gap census: every event whose rule text (data/meta/rules.json) names a print date from 2026-12-24 to 2027-01-05 (or a window that
contains Dec 25 / Jan 1), with its print instant, its underlying venue's holiday status on that date, and how many rungs the ledger saw alive in the last frame.
Venue calendar = ONLY what the pages opened by the author say (CME Christmas settlement times 2026; CME New Year's Eve settlement times 2027; ICE IFEU Christmas and New Year 2026), stored in VEN below.
A venue/date not in VEN prints 'no source opened'. Run: python3 -I research/notes/crosstenor-625-census.py
"""
import glob, gzip, json, os, re, collections, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
UTC = dt.timezone.utc
ET = dt.timedelta(hours=-5)  # EST all dates here
rules = json.load(open(ROOT + "/data/meta/rules.json"))
last = sorted(glob.glob(ROOT + "/data/snaps/*/*.json.gz"))[-1]
fr = json.load(gzip.open(last))
alive = collections.Counter(m["event"] for m in fr["markets"])
MON = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
dre = re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? (\d{1,2}),? (\d{4})")
tre = re.compile(r"at (\d{1,2}):(\d{2})(?::(\d{2}))? ?(AM|PM) (?:EST|ET)", re.I)
# venue calendar: (venue, 'YYYY-MM-DD') -> (status text, minutes-after-midnight-ET of the venue's last scheduled event that day, or None)
VEN = {
 ("COMEX_GOLD", "2026-12-24"): ("early settlement 12:30 ET (CME Christmas PDF)", 12 * 60 + 30),
 ("COMEX_SILVER", "2026-12-24"): ("early settlement 12:25 ET (CME Christmas PDF)", 12 * 60 + 25),
 ("COMEX_COPPER", "2026-12-24"): ("early settlement 12:00 ET (CME Christmas PDF)", 12 * 60),
 ("NYMEX_ENERGY", "2026-12-24"): ("energy settlement 13:30 ET (CME Christmas PDF; CL/NG not named on the page)", 13 * 60 + 30),
 ("ICE_BRENT", "2026-12-24"): ("settle 13:28-13:30 ET, trading ceases 14:00 ET (ICE IFEU PDF)", 14 * 60),
 ("ICE_WTI", "2026-12-24"): ("settle 13:28-13:30 ET, trading ceases 14:00 ET (ICE IFEU PDF)", 14 * 60),
 ("COMEX_GOLD", "2026-12-25"): ("CME will not derive or disseminate settlement prices (CME PDF)", None),
 ("COMEX_SILVER", "2026-12-25"): ("same", None), ("COMEX_COPPER", "2026-12-25"): ("same", None), ("NYMEX_ENERGY", "2026-12-25"): ("same", None),
 ("ICE_BRENT", "2026-12-25"): ("exchange closed (ICE IFEU PDF)", None), ("ICE_WTI", "2026-12-25"): ("exchange closed (ICE IFEU PDF)", None),
 ("ICE_BRENT", "2026-12-28"): ("open, regular hours (not on the ICE exception list)", None), ("ICE_WTI", "2026-12-28"): ("open, regular hours (not on the ICE exception list)", None),
 ("ICE_BRENT", "2026-12-31"): ("settle 14:28-14:30 ET, trading ceases 15:00 ET (ICE IFEU PDF)", 15 * 60),
 ("ICE_WTI", "2026-12-31"): ("settle 14:28-14:30 ET, trading ceases 15:00 ET (ICE IFEU PDF)", 15 * 60),
 ("COMEX_GOLD", "2026-12-31"): ("normal settlement times (CME NYE PDF)", None), ("COMEX_SILVER", "2026-12-31"): ("normal settlement times (CME NYE PDF)", None),
 ("COMEX_COPPER", "2026-12-31"): ("normal settlement times (CME NYE PDF)", None), ("NYMEX_ENERGY", "2026-12-31"): ("normal settlement times (CME NYE PDF)", None),
 ("COMEX_GOLD", "2027-01-01"): ("no settlement prices (CME NYE PDF)", None), ("NYMEX_ENERGY", "2027-01-01"): ("no settlement prices (CME NYE PDF)", None),
 ("ICE_BRENT", "2027-01-01"): ("exchange closed (ICE IFEU PDF)", None), ("ICE_WTI", "2027-01-01"): ("exchange closed (ICE IFEU PDF)", None),
}
def venue(series):
    s = series
    for pre, v in (("KXGOLD", "COMEX_GOLD"), ("KXSILVER", "COMEX_SILVER"), ("KXCOPPER", "COMEX_COPPER"), ("KXBRENT", "ICE_BRENT"), ("KXWTI", "ICE_WTI"),
                   ("KXNATGAS", "NYMEX_ENERGY"), ("KXNGAS", "EIA"), ("KXTTF", "TTF(no table row opened)"), ("KXAAA", "AAA (not an exchange)"), ("KXDIESEL", "AAA (not an exchange)"),
                   ("KXHORMUZ", "PortWatch"), ("KXEIA", "EIA"), ("KXSPR", "EIA"), ("KXOILRIGS", "BakerHughes"), ("KXUSGASCPI", "BLS"), ("KXPLATINUM", "COMEX_other"), ("KXPALLADIUM", "COMEX_other"),
                   ("KXERCOT", "ERCOT"), ("KXPOWER", "ERCOT"), ("KXBARRELS", "annual"), ("KXMAXSHIPS", "PortWatch")):
        if s.startswith(pre): return v
    return "other"
out = []
by = collections.OrderedDict()
for tk, txt in rules.items():
    ev = re.sub(r"-(T|B|A|P)?[\d.]+(P\d+)?$", "", tk)
    by.setdefault(ev, []).append(txt)
for ev, txts in by.items():
    t0 = txts[0]
    ds = [dt.date(int(y), MON[m.lower()], int(d)) for m, d, y in dre.findall(t0)]
    if not ds: continue
    end = max(ds)
    if not (dt.date(2026, 12, 24) <= end <= dt.date(2027, 1, 5)): continue
    series = ev[2:].split("-")[0]
    tm = tre.search(t0)
    pr = None
    if tm:
        h = int(tm.group(1)) % 12 + (12 if tm.group(4).upper() == "PM" else 0)
        pr = (h, int(tm.group(2)))
    ven = venue(series)
    key = (ven, end.isoformat())
    stat = VEN.get(key, ("no source opened for this venue/date", None))
    gap = ""
    if pr and stat[1] is not None:
        gap = f"{pr[0]*60+pr[1]-stat[1]:+d} min vs venue's last scheduled event"
    start = min(ds)
    m_src = re.search(r"(Pyth - [A-Za-z ]+?)(?: is| per|,|\.)|(ICE reports)|(Energy Information Administration)|(according to AAA|AAA national average)|(IMF PortWatch)|(settlement price)|(Baker Hughes)|(Bureau of Labor)", t0)
    src = next((g for g in m_src.groups() if g), "text names no source") if m_src else "text names no source"
    window = bool(re.search(r"\b(after|between|any one-minute|on any day|at any time|from Issuance)\b", t0)) and "settlement price" not in t0
    out.append((end.isoformat(), series, ev, len(txts), alive.get(ev, 0), f"{pr[0]:02d}:{pr[1]:02d}ET" if pr else "(no clock in text)", ven, stat[0], gap, start.isoformat(), src, "window" if window else "print"))
out.sort()
print(f"census from data/meta/rules.json ({len(by)} events in file) and last frame {os.path.basename(os.path.dirname(last))}/{os.path.basename(last)}; events with a rule-text date in 2026-12-24..2027-01-05: {len(out)}")
# collapse per series family (state-level AAA series KXAAAGASCD?? and KXAAAGASMAX??/MIN?? are one family each)
def fam(series):
    if re.match(r"KXAAAGASCD[A-Z]{2}$", series): return "KXAAAGASCD<state>"
    if re.match(r"KXAAAGAS(MAX|MIN)[A-Z]{2}$", series): return "KXAAAGAS(MAX|MIN)<state>"
    return series
G = collections.OrderedDict()
for end, series, ev, n, a, clock, ven, stat, gap, start, src, kind in out:
    k = (end, fam(series), kind, src, clock, ven, stat, gap, start)
    g = G.setdefault(k, [0, 0, 0, ev])
    g[0] += 1; g[1] += n; g[2] += a
print("end_date | series family | kind | source named in the rule text | print clock | venue | venue status that date | gap | earliest date in text || events | rungs in rules | rungs alive in last frame | example event")
for k, g in G.items(): print(" | ".join(str(x) for x in k), "||", g[0], "|", g[1], "|", g[2], "|", g[3])
print()
cls = collections.Counter(); ex = {}
for end, series, ev, n, a, clock, ven, stat, gap, start, src, kind in out:
    nonex = ven.startswith("AAA") or ven in ("PortWatch", "EIA", "BLS", "ERCOT", "BakerHughes", "annual")
    if nonex: c = "N non-exchange source (AAA / EIA / PortWatch ...): no exchange calendar applies; release calendar not opened here (STORAGE-312 owns EIA)"
    elif kind == "window" and src.startswith("Pyth"): c = "P path window over Pyth 1-minute closes that contains Dec 25 and Jan 1 (whether Pyth publishes in closed hours: not shown by any page opened)"
    elif kind == "window" and src == "ICE reports": c = "S path window over ICE daily SETTLES: Dec 25 and Jan 1 carry no settle (ICE and CME closed, pages opened)"
    elif kind == "window": c = "W other window contract (source: %s)" % src
    elif ven.startswith("TTF"): c = "T TTF print: no venue row in the pages opened (ICE page names TTF only in the Jan 1 key)"
    elif "open, regular hours" in stat: c = "F FIRST PRINT AFTER THE CHRISTMAS CLOSURE on an exchange commodity (ICE open Mon Dec 28)"
    elif gap and int(gap.split()[0]) > 0 and end in ("2026-12-24", "2026-12-31"): c = "E print AFTER the venue's early settle/cessation on the holiday-affected day (venue calendar from pages opened)"
    elif end in ("2026-12-24", "2026-12-31"): c = "O print at the venue's own settle, or on a normal-settle day (no holiday shift in the pages opened)"
    else: c = "X other"
    cls[c] += 1; ex.setdefault(c, set()).add(fam(series))
for k, v in sorted(cls.items()): print(f"{v:4d} events  {k}\n          series: {sorted(ex[k])[:16]}")
