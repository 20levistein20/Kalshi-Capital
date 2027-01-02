#!/usr/bin/env python3
"""HOFUND-850: the FUND-level hold-out candidates compared, IN SAMPLE ONLY (hold-out never opened here).

Read-only. Readers are the default ones (engine.panel without holdout=...). The only hold-out touch is
scripts/holdout.py's own `do_power` (the `holdout.py power` path): it counts hold-out CLOSE DAYS (static fields) and
reads no quote and no outcome. Nothing is written to research/holdout/prereg/ (drafts are printed, not filed).

Run from the repo root: python3 -I research/notes/code/hofund850_analysis.py   (about 2 minutes)
"""
import json
import math
import pathlib
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import cell          # noqa: E402
import holdout       # noqa: E402
from engine import panel      # noqa: E402
from engine.fees import kalshi_fee   # noqa: E402

DATA = ROOT / "data"
DAILIES = ["KXAAAGASD", "KXBRENTD", "KXCOPPERD", "KXDIESELD", "KXGOLDD", "KXNATGASD", "KXSILVERD", "KXTTFD", "KXWTI"]
LEADS = json.load(open(ROOT / "research/leads/latest.json"))
ALL36 = None

results = cell.binary(panel.outcomes(str(DATA)))
_hist_cache = {}


def frames_collect(series, windows, recorded=False):
    key = (tuple(series), tuple(sorted(windows.items())), recorded)
    if key not in _hist_cache:
        fr = panel.frames(str(DATA)) if recorded else panel.history_frames(str(DATA))
        _hist_cache[key] = cell.collect(fr, results, list(series), windows)
    return _hist_cache[key]


def day_map(series, band, side, window, max_spread=5.0, recorded=False):
    """{close day: mean net cents} of the cell (events of a day are one bet), in sample."""
    got = frames_collect(series, {"main": tuple(window)}, recorded)
    ev = cell.events_of(got["main"], band, side, max_spread)
    return dict(cell.by_day(ev)), ev


def st(values):
    s = cell.stats(values)
    return s


def show(label, dm):
    v = list(dm.values())
    s = st(v)
    print(f"  {label}: n={s['n']} mean={s['mean']:+.2f}c t={s['t']:.2f} lost={s['lost']} worst={s['worst']:+.1f}"
          if s['n'] > 2 and s['t'] is not None else f"  {label}: n={s['n']} mean={s['mean']} t={s['t']} lost={s['lost']}")


def corr(a, b):
    days = sorted(set(a) & set(b))
    if len(days) < 5:
        return len(days), None
    x, y = [a[d] for d in days], [b[d] for d in days]
    mx, my = statistics.fmean(x), statistics.fmean(y)
    sx = math.sqrt(sum((i - mx) ** 2 for i in x))
    sy = math.sqrt(sum((i - my) ** 2 for i in y))
    return len(days), (sum((i - mx) * (j - my) for i, j in zip(x, y)) / (sx * sy)) if sx and sy else None


# ------------------------------------------------------------------------------------------------ A. diesel
print("== A. KXDIESELD NO 10-25c: 2h cell against the 1h cell that HO-FUND-005 already contains (candle months, in sample)")
d2, ev2 = day_map(["KXDIESELD"], (10, 25), "no", (1.5, 2.5))
d1, ev1 = day_map(["KXDIESELD"], (10, 25), "no", (0.5, 1.5))
show("2h cell (0.5 window 1.5-2.5h)", d2)
show("1h cell (0.5-1.5h), inside HO-FUND-005", d1)
both = sorted(set(d1) & set(d2))
print(f"  close days in both: {len(both)} of {len(d1)} (1h) and {len(d2)} (2h); correlation of the two days' nets: {corr(d1, d2)}")
print(f"  2h-cell days that are NOT a 1h-cell day: {len(set(d2) - set(d1))}; the 1h cell's mean on the shared days: "
      f"{statistics.fmean([d1[d] for d in both]):+.2f}c, the 2h cell's mean on the shared days: {statistics.fmean([d2[d] for d in both]):+.2f}c")
mo = {}
for d, v in d2.items():
    mo.setdefault(d[:7], []).append(v)
print("  2h cell days by month:", {k: len(v) for k, v in sorted(mo.items())}, " last cell day:", max(d2))
rd, rev = day_map(["KXDIESELD"], (10, 25), "no", (1.5, 2.5), recorded=True)
print(f"  recorded books (2h window): {len(rd)} close days with a rung in the band at spread<=5c")
rd_any, rev_any = day_map(["KXDIESELD"], (10, 25), "no", (1.5, 2.5), max_spread=100.0, recorded=True)
print(f"  same, any spread: {len(rd_any)} close days")

# ------------------------------------------------------------------------------------------------ B. copper 12h
print("\n== B. KXCOPPERD NO 2-10c: the window it lives in (candle months, in sample)")
for c in (3, 6, 9, 11, 12, 13, 15, 18, 24):
    dm, _ = day_map(["KXCOPPERD"], (2, 10), "no", (c - 0.5, c + 0.5))
    s = st(list(dm.values()))
    print(f"  {c:>2}h: n={s['n']} mean={(s['mean'] if s['mean'] is not None else float('nan')):+.2f}c "
          f"t={(s['t'] if s['t'] is not None else float('nan')):.2f} lost={s['lost']}")
dm12, ev12 = day_map(["KXCOPPERD"], (2, 10), "no", (11.5, 12.5))
print("  12h cell events: close times (UTC hour) ->", sorted({__import__('time').strftime('%H', __import__('time').gmtime(e['close'])) for e in ev12}))
print(f"  12h cell: rungs a day mean {statistics.fmean([e['rungs'] for e in ev12]):.1f}, mean YES mid {statistics.fmean([e['mid'] for e in ev12]):.2f}c, "
      f"YES hit {statistics.fmean([e['hit'] for e in ev12]):.3f}")
# what one loss does
worst = min(dm12.values())
print(f"  worst day {worst:+.1f}c; a full-rung loss at a 95c NO costs about -95c: days needed to pay for one loss at +2.11c: {95/2.11:.0f}")

# ------------------------------------------------------------------------------------------------ C. palladium
print("\n== C. KXPALLADIUMH NO, YES mid 0-10c, last 2h (recorded books only; the series has no history markets)")
pd, pev = day_map(["KXPALLADIUMH"], (0, 10), "no", (0, 2), max_spread=10.0, recorded=True)
pev_n = len(pev)
print(f"  recorded: {pev_n} events on {len(pd)} close days; mean by day {statistics.fmean(pd.values()):+.2f}c; losing days {sum(1 for v in pd.values() if v < 0)}")
print("  close days of KXPALLADIUMH (in sample history, hold-out) by holdout.close_days (static counts, no quote/outcome read):", holdout.close_days(str(DATA), ["KXPALLADIUMH"]))
hm = panel.history_markets(str(DATA))
print(f"  in-sample history markets of KXPALLADIUMH: {sum(1 for l in hm.values() if (l.get('m') or {}).get('series') == 'KXPALLADIUMH')}")
print("  fee on a NO bought at 98c (YES bid 2c): per lot size -> cents/contract:",
      {q: round(kalshi_fee(0.98, q) * 100 / q, 3) for q in (1, 5, 7, 15, 100)})
print("  fee on a NO bought at 95c:", {q: round(kalshi_fee(0.95, q) * 100 / q, 3) for q in (1, 5, 7, 15, 100)})
cal = json.load(open(ROOT / "research/calibration/latest.json"))
row = [x for x in cal["cells"] if x["series"] == "KXPALLADIUMH" and x["horizon"] == "0-2h" and x["price"] == "0-10"][0]
n_ev, gain = row["n_events"], row["no_net_ev"]
print(f"  calibration row: obs {row['n_obs']}, events {n_ev}, mid {row['mid']:.1f}c, spread {row['spread']:.1f}c, NO net/event {gain:+.2f}c, t {row['no_net_t']:.1f}, no losing event {row['no_no_losing_event']}")
px_no = 100 - (row['mid'] - row['spread'] / 2)          # NO price if the YES bid sits half a spread below the mid
print(f"  NO price about {px_no:.1f}c -> a win pays about {100 - px_no:.1f}c gross, a loss costs about {px_no:.1f}c")
be = gain / (gain + px_no)                              # loss frequency that wipes the mean out, given win ~ gain, loss ~ px
print(f"  break-even YES frequency (mean gain {gain:.2f}c against a loss of {px_no:.0f}c): {100 * be:.2f}% of events")
print(f"  rule of three: 0 losses in {n_ev} events -> 95% upper bound on the loss rate {100 * 3 / n_ev:.1f}% (break-even {100 * be:.2f}%): the data cannot tell")
for p in (0.01, 0.02, 0.03, 0.05):
    print(f"    P(0 losses in {n_ev} events | true loss rate {p:.0%}) = {(1 - p) ** n_ev:.2f}")

# ------------------------------------------------------------------------------------------------ D. group rows
print("\n== D. ALL / DAILY NO 2-10c 1h against HO-FUND-003 (NO 0-10c, 0-2h, nine dailies, CONFIRMED in the hold-out)")
cells_all = LEADS.get("cells") or []
pool_all = None
for c in cells_all:
    if c.get("pool") == "ALL":
        pool_all = c.get("series") or c.get("pool_series")
        break
print("  lead-table cell keys:", sorted(cells_all[0].keys()) if cells_all else None)
groups = LEADS.get("groups")
if isinstance(groups, dict):
    ALL36 = groups.get("ALL")
    WEEK = groups.get("WEEKLY")
    MONTH = groups.get("MONTHLY")
else:
    ALL36 = WEEK = MONTH = None
print("  pools:", {k: len(v) for k, v in (groups or {}).items()} if isinstance(groups, dict) else groups)
daily_21, _ = day_map(DAILIES, (2, 10), "no", (0.5, 1.5))
show("DAILY NO 2-10c 1h", daily_21)
f3, _ = day_map(DAILIES, (0, 10), "no", (0, 2))
show("HO-FUND-003 cell (NO 0-10c, 0-2h) in sample", f3)
print("  close days in both, correlation of the days' nets:", corr(daily_21, f3), " cell (d) days that are in HO-FUND-003's days:",
      len(set(daily_21) & set(f3)), "of", len(daily_21))
for s in DAILIES:
    dm, _ = day_map([s], (2, 10), "no", (0.5, 1.5))
    if dm:
        show(f"  {s}", dm)
ex, _ = day_map([s for s in DAILIES if s != "KXAAAGASD"], (2, 10), "no", (0.5, 1.5))
show("DAILY without KXAAAGASD", ex)
if ALL36:
    nd = [s for s in ALL36 if s not in DAILIES]
    dmn, _ = day_map(nd, (2, 10), "no", (0.5, 1.5))
    show("ALL minus the nine dailies (weeklies + monthlies) NO 2-10c 1h", dmn)
    dma, _ = day_map(ALL36, (2, 10), "no", (0.5, 1.5))
    show("ALL (36) NO 2-10c 1h", dma)

# ------------------------------------------------------------------------------------------------ E. aaagasd yes 90-98 3h
print("\n== E. KXAAAGASD YES 90-98c 3h (candle months, in sample)")
for c in (1, 2, 3, 4, 5, 6):
    dm, _ = day_map(["KXAAAGASD"], (90, 98), "yes", (c - 0.5, c + 0.5))
    s = st(list(dm.values()))
    print(f"  {c}h: n={s['n']} mean={s['mean']:+.2f}c t={s['t'] if s['t'] is None else round(s['t'], 2)} lost={s['lost']}")
e3, ev3 = day_map(["KXAAAGASD"], (90, 98), "yes", (2.5, 3.5))
print(f"  3h cell: mean YES mid {statistics.fmean([e['mid'] for e in ev3]):.2f}c, YES hit {statistics.fmean([e['hit'] for e in ev3]):.3f}, worst {min(e['net'] for e in ev3):+.1f}c")
e1m, _ = day_map(["KXAAAGASD"], (2, 10), "no", (0.5, 1.5))
print("  days shared with KXAAAGASD NO 2-10c 1h (HO-FUND-003 territory), correlation:", corr(e3, e1m))

# ------------------------------------------------------------------------------------------------ F. power of each draft
print("\n== F. holdout.do_power on each DRAFT spec (spends nothing; counts hold-out close days only; drafts are not filed)")
SPECS = {
    "A_dieseld_no_10_25_2h": dict(series=["KXDIESELD"], band=[10, 25], side="no", h=[1.5, 2.5], max_spread=5.0),
    "B_copperd_no_2_10_12h": dict(series=["KXCOPPERD"], band=[2, 10], side="no", h=[11.5, 12.5], max_spread=5.0),
    "C_palladiumh_no_0_10_2h": dict(series=["KXPALLADIUMH"], band=[0, 10], side="no", h=[0.0, 2.0], max_spread=10.0),
    "D_daily_no_2_10_1h": dict(series=DAILIES, band=[2, 10], side="no", h=[0.5, 1.5], max_spread=5.0),
    "E_aaagasd_yes_90_98_3h": dict(series=["KXAAAGASD"], band=[90, 98], side="yes", h=[2.5, 3.5], max_spread=5.0),
}
if ALL36:
    SPECS["D2_all_no_2_10_1h"] = dict(series=ALL36, band=[2, 10], side="no", h=[0.5, 1.5], max_spread=5.0)
for name, args in SPECS.items():
    reg = {"id": "DRAFT-" + name, "pod": "FUND", "author": "HOFUND-850 researcher", "tool": "cell", "args": args,
           "hypothesis": "draft", "kill": "draft"}
    try:
        pw, s, own, lines = holdout.do_power(reg, str(DATA), None, ROOT)
    except Exception as e:      # noqa: BLE001
        print(f"\n{name}: power not computed ({type(e).__name__}: {e})")
        continue
    print(f"\n{name}: in sample n={s['n']} mean={s['mean']} t={s['t']} lost={s['lost']} worst={s['worst']}")
    for ln in lines:
        print("   ", ln)
