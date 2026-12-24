"""STORAGE-314 step 1: what the 2026 SPR weekly series says about the trough and the pace evidence.

Deterministic, stdlib only, reads storage-314-spr-weekly-2026.csv (52 weekly levels, oilpriceapi.com stored copy,
cross-checked in the idea file against four other opened pages).  Run: python3 -I research/notes/storage-314-spr-series.py
Every number printed here is quoted in research/ideas/STORAGE-314.md.
"""
import csv
import datetime as dt
import statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = [(dt.date.fromisoformat(r["week_ending"]), float(r["spr_mbbl"])) for r in csv.DictReader(open(HERE / "storage-314-spr-weekly-2026.csv"))]
assert all((b[0] - a[0]).days == 7 for a, b in zip(rows, rows[1:])), "weekly spacing broken"
print("n weekly levels:", len(rows), rows[0], rows[-1])

# cross-checks against figures quoted in other opened pages (value, source label)
checks = {
    dt.date(2026, 2, 27): (415.4, "tradersunion: 415.4 on Feb 27"),
    dt.date(2026, 7, 3): (319.5, "khaleejtimes: 319.5 week to Jul 3"),
    dt.date(2026, 9, 18): (284.6, "atlanticcouncil: 284.6 week ending Sep 18"),
    dt.date(2026, 12, 11): (263.1, "tradersunion/davemanuel: 263.1 Dec 11"),
    dt.date(2026, 12, 18): (259.4, "tradingeconomics: 259.4 Dec 18"),
    dt.date(2026, 7, 10): (316.5, "tradingeconomics: 316.5 Jul 10"),
}
lv = dict(rows)
for d, (v, lab) in checks.items():
    print(f"check {d} series {lv[d]:.1f} vs {v:.1f} ({lab}) -> {'OK' if abs(lv[d]-v) < 0.051 else 'MISMATCH'}")

ch = [(b[0], round(b[1] - a[1], 3)) for a, b in zip(rows, rows[1:])]
draws = [(d, -c) for d, c in ch if c < 0]
print("weekly changes: min %.1f (%s)  max %+.1f (%s)" % (min(c for _, c in ch), min(ch, key=lambda x: x[1])[0], max(c for _, c in ch), max(ch, key=lambda x: x[1])[0]))
print("weeks with a rise in 2026 series:", sum(1 for _, c in ch if c > 0), "of", len(ch), "(largest rise %+.1f in week ending %s)" % max((c, d) for d, c in ch))

peak_since = max(v for d, v in rows)
print("peak level %.1f; Feb-27 level %.1f; Dec-18 level %.1f" % (peak_since, lv[dt.date(2026, 2, 27)], lv[dt.date(2026, 12, 18)]))
delivered = lv[dt.date(2026, 2, 27)] - lv[dt.date(2026, 12, 18)]
print("delivered since Feb 27: %.1f Mbbl" % delivered)
PROGRAM = 172.0  # DOE: 172 Mbbl release (energy.gov awards page; tradersunion)
remaining = PROGRAM - delivered
trough_doe = lv[dt.date(2026, 2, 27)] - PROGRAM
print("DOE 172M program remaining after Dec-18 week: %.1f -> arithmetic trough %.1f (Atlantic Council quotes DOE 'about 243')" % (remaining, trough_doe))
last4 = [c for _, c in ch[-4:]]
last3 = [c for _, c in ch[-3:]]
print("last 4 weekly changes", last4, "mean %.2f ; last 3 mean %.2f" % (st.mean(last4), st.mean(last3)))
wk_to_trough = remaining / -st.mean(last4)
print("weeks to deliver the remaining %.1f at the last-4-week mean draw: %.1f" % (remaining, wk_to_trough))
d0 = dt.date(2026, 12, 18)
for k in (4, 5, 6):
    print("  week ending %s is week +%d after Dec 18" % (d0 + dt.timedelta(days=7 * k), k))
print("=> deliveries end about the week ending 2027-01-22 (+/- 1 week); first possible net rise week ending 2027-01-29")

# pace evidence: best US refill years (davemanuel year-end levels) and Aug-Sep 2025 weekly (EIA stored copy)
ye = {2022: 372.0, 2023: 354.7, 2024: 393.6, 2025: 413.5}
for y in (2024, 2025):
    print("year %d: %+.1f Mbbl = %.3f Mbbl/week" % (y, ye[y] - ye[y - 1], (ye[y] - ye[y - 1]) / 52.0))
w25 = [404.201, 404.710, 405.224, 405.728, 405.958, 406.700]
print("EIA weekly 2025-08-22..09-26: %+.3f Mbbl/week over %d weeks" % ((w25[-1] - w25[0]) / (len(w25) - 1), len(w25) - 1))
print("2026 drawdown: peak weekly draw %.1f (week ending %s); mean draw Apr-3..Dec-18 %.2f/week" % (
    max((-c, d) for d, c in ch)[0], max((-c, d) for d, c in ch)[1], st.mean([-c for d, c in ch if d >= dt.date(2026, 4, 3)])))

# GAO fill capability (Mbbl/day) -> Mbbl/week
for lab, mbd in (("GAO effective (Dec 2025, Big Hill 0)", 0.440), ("design ex Big Hill (0.110+0.225+0.225)", 0.560), ("design all sites", 0.785)):
    print("fill rate %-40s %.3f Mb/d = %.2f Mbbl/week" % (lab, mbd, mbd * 7))
