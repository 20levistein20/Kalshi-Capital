#!/usr/bin/env python3
"""HO-P4-001 power note (P4 quant, 2027-01-01): can the registered look pass the bar, and how often?

Run from anywhere:  python3 research/notes/p4-ho-p4-001-power-2027-01-01.py > research/notes/p4-ho-p4-001-power-2027-01-01.out.txt
Deterministic: no clock, no random draw except one seeded cross-check (random.Random(SEED)), exact binomial sums elsewhere.

IN-SAMPLE ONLY. The data come through engine.panel / scripts/cell.py in their default mode, which return only markets
closing on or after 2026-08-22. Nothing here reads the hold-out vault (no reader is given a hold-out option, nothing
sets the hold-out, no file of the vault is opened). The only hold-out numbers used are the COUNTS that
`scripts/holdout.py check HO-P4-001` prints (KXAAAGASD 149 events / 2643 rungs, KXDIESELD 19 events / 409 rungs, first
gas close 2026-03-26), copied below as constants.

Unit = the close day (events closing on one UTC day are one bet), as in cell.py and as the look is scored.
Cell = NO on KXAAAGASD + KXDIESELD rungs with YES mid in [10c, 25c), spread <= 5c, newest frame 0.5-1.5 h before the
close, held to the print, net of the taker fee on a 100 lot.
"""
import math
import pathlib
import random
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import cell                       # noqa: E402  (scripts/cell.py: the same collect/events_of/by_day the look uses)
from engine import panel          # noqa: E402
from scipy import stats as sps    # noqa: E402

DATA = str(ROOT / "data")
SER = ("KXAAAGASD", "KXDIESELD")
BAND = (10, 25)
SIDE = "no"
WINDOW = (0.5, 1.5)
MAX_SPREAD = 5.0
BAR = 3.02                        # the one bar of every look (research/holdout/README.md)
MIN_DAYS = 20
SEED = 20270101

# Counts printed by `holdout.py check HO-P4-001` (not read from the vault by this script).
HO_GAS_EVENTS, HO_GAS_RUNGS = 149, 2643
HO_DSL_EVENTS, HO_DSL_RUNGS = 19, 409
HO_GAS_FIRST_CLOSE = "2026-03-26"

# Inputs copied from the desk's 12-26 falsify run (research/notes/p4-aaa-shoulder-falsify-2026-12-26.out.txt).
SIM_NULL_MAXT_MEDIAN_GE3 = 2.13   # l.322: family B, cells with >= 3 losing days, calibrated nested null, median null max-t
SIM_NULL_MAXT_MEDIAN_GE0 = 2.17   # l.320
SIM_FAMILY_P_GE3 = 0.210          # l.322: P(null max-t >= 2.79) over the 252-262 cells of family B
SIM_SINGLE_P = 0.0074             # the single-cell calibrated null, P(null t >= 2.79) (same file, 'SINGLE-CELL' line)
TRIED = [("cell.py --tried (HO-P4-001 registration)", 13),
         ("effective independent cells implied by the desk's own simulation (derived below)", None),
         ("family A: 20 bands x 4 horizons x 2 sides, declared (falsify (D))", 160),
         ("tested price/side/horizon cells on AAA D/W before this one (mechanism note s.2)", 170),
         ("family B: valid unions of 5c bands, 4 horizons, both sides (falsify (D))", 262),
         ("same as the 170, counting the 334 printed cells of PASSTHROUGH-416 (mechanism note s.2)", 500)]


def sec(title):
    print()
    print("=" * 110)
    print(title)
    print("=" * 110)


def fc(x, fmt="{:+.2f}"):
    return "n/a" if x is None else fmt.format(x) + "c"


def ft(x):
    return "n/a" if x is None else f"{x:.2f}"


def tstat(v):
    n = len(v)
    if n < 3:
        return None
    sd = statistics.stdev(v)
    return statistics.fmean(v) / (sd / math.sqrt(n)) if sd > 0 else None


def skew(v):
    n = len(v)
    m = statistics.fmean(v)
    m2 = sum((x - m) ** 2 for x in v) / n
    m3 = sum((x - m) ** 3 for x in v) / n
    g1 = m3 / m2 ** 1.5
    return g1, g1 * math.sqrt(n * (n - 1)) / (n - 2)


def month(day):
    return day[:7]


# ----------------------------------------------------------------------------------------------- data
results = cell.binary(panel.outcomes(DATA))
hist = cell.collect(panel.history_frames(DATA), results, list(SER), {"main": WINDOW})["main"]
events = [e for e in cell.events_of(hist, BAND, SIDE, MAX_SPREAD) if e["series"] in SER]
days = cell.by_day(events)                       # [(day, value)] in date order
vals = [v for _, v in days]
dstr = [d for d, _ in days]
ev_by_day = {}
for e in events:
    ev_by_day.setdefault(e["day"], []).append(e)
N = len(vals)

# ----------------------------------------------------------------------------------------------- 1
sec("1. THE IN-SAMPLE LINE, REPRODUCED WITH cell.py's OWN FUNCTIONS (same series, band, side, window, spread)")
pool = cell.pooled(events)
line = cell.verdict(pool)
print("cell.verdict(pool):", line)
reg = ("+8.45c a contract, t 2.79, 3 losing of 55 close days, worst -86.8c, halves +10.15c / +6.80c")
print("registration's in_sample text contains:", reg)
print("match:", reg in line)
print(f"close days {pool['n']}  events {pool['events']}  mean {pool['mean']:+.4f}c  t {pool['t']:.4f}  losing {pool['lost']}  "
      f"worst {pool['worst']:+.2f}c")
print(f"first close day {dstr[0]}  last close day {dstr[-1]}")
for s in SER:
    ev = [e for e in events if e["series"] == s]
    x = [e["net"] for e in ev]
    st = cell.stats(x)
    print(f"  {s}: {st['n']} events, mean {st['mean']:+.2f}c, t {ft(st['t'])}, losing {st['lost']}")

# ----------------------------------------------------------------------------------------------- 2
sec("2. PER-CLOSE-DAY DISTRIBUTION OF THE CELL (55 close days; unit = close day)")
mean = statistics.fmean(vals)
sd = statistics.stdev(vals)
se = sd / math.sqrt(N)
t0 = mean / se
g1, G1 = skew(vals)
srt = sorted(vals)
print(f"n {N}  mean {mean:+.3f}c  sd {sd:.3f}c  se {se:.3f}c  t {t0:.3f}  median {statistics.median(vals):+.2f}c  "
      f"min {srt[0]:+.2f}c  max {srt[-1]:+.2f}c")
print(f"skew: moment g1 {g1:+.2f}, sample-adjusted G1 {G1:+.2f}  (negative = a long left tail: rare big losses)")
q = lambda p: srt[min(N - 1, int(p * (N - 1)))]
print(f"quantiles of the day value: p10 {q(0.1):+.2f}  p25 {q(0.25):+.2f}  p50 {q(0.5):+.2f}  p75 {q(0.75):+.2f}  p90 {q(0.9):+.2f}")
wins = [v for v in vals if v >= 0]
loss = [v for v in vals if v < 0]
mw, sw = statistics.fmean(wins), statistics.stdev(wins)
ml, sl = statistics.fmean(loss), statistics.stdev(loss)
print(f"winning days {len(wins)}: mean {mw:+.2f}c sd {sw:.2f}c (min {min(wins):+.2f}, max {max(wins):+.2f});  "
      f"losing days {len(loss)}: mean {ml:+.2f}c sd {sl:.2f}c")
print("losing days:")
for d, v in days:
    if v < 0:
        for e in ev_by_day[d]:
            print(f"   {d}  day value {v:+.1f}c   event {e['event']}  net {e['net']:+.1f}c  mid {e['mid']:.1f}c  rungs {e['rungs']}")
brk = mw / (mw - ml)
print(f"break-even loss rate q* = mw/(mw-ml) = {mw:.2f}/({mw:.2f}+{-ml:.2f}) = {brk:.4f}; observed {len(loss)}/{N} = {len(loss)/N:.4f}; "
      f"each extra loss in place of a win costs {(mw - ml) / N:.2f}c of the mean")

print()
print("How much of the t comes from the best days (days in date order are unchanged; t recomputed on the rest):")
order = sorted(range(N), key=lambda i: -vals[i])
for k in (1, 3, 5, 10):
    keep = [vals[i] for i in range(N) if i not in set(order[:k])]
    top = sum(vals[i] for i in order[:k])
    print(f"   drop best {k:2d} days ({', '.join(f'{vals[i]:+.1f}' for i in order[:k]) if k <= 5 else 'best ten'}): "
          f"share of total net {100 * top / sum(vals):.1f}%  rest n {len(keep)} mean {statistics.fmean(keep):+.2f}c t {tstat(keep):.2f}")
print(f"   the best 5 days are {', '.join(dstr[i] for i in sorted(order[:5]))}")
rep = list(vals)
i_med = sorted(range(N), key=lambda i: abs(vals[i] - statistics.median(wins)))[0]
rep[i_med] = ml
print(f"   ONE MORE LOSS (the median winning day {dstr[i_med]} {vals[i_med]:+.1f}c replaced by the mean loss {ml:+.1f}c): "
      f"4 losing of 55, mean {statistics.fmean(rep):+.2f}c t {tstat(rep):.2f}")
rep2 = list(rep)
j = sorted((i for i in range(N) if rep2[i] >= 0), key=lambda i: abs(rep2[i] - statistics.median(wins)))[0]
rep2[j] = ml
print(f"   TWO MORE LOSSES: 5 losing of 55, mean {statistics.fmean(rep2):+.2f}c t {tstat(rep2):.2f}")

print()
loo = []
for i in range(N):
    rest = vals[:i] + vals[i + 1:]
    loo.append((tstat(rest), dstr[i], vals[i]))
loo.sort()
print("leave-one-day-out t (54 days each):")
print(f"   lowest  {loo[0][0]:.2f}  (drop {loo[0][1]} {loo[0][2]:+.1f}c)   2nd {loo[1][0]:.2f} (drop {loo[1][1]} {loo[1][2]:+.1f}c)   "
      f"median {statistics.median(x[0] for x in loo):.2f}   highest {loo[-1][0]:.2f} (drop {loo[-1][1]} {loo[-1][2]:+.1f}c)")
print("   each losing day dropped:", "; ".join(f"{d} -> t {tstat(vals[:i] + vals[i + 1:]):.2f}"
                                               for i, (d, v) in enumerate(days) if v < 0))
print(f"   leave-one-out t stays >= 2.0 on {sum(1 for x in loo if x[0] >= 2.0)}/{N} drops, >= 3.02 on {sum(1 for x in loo if x[0] >= BAR)}/{N}")

print()
print("Splits (first/second by index as cell.py does, 27/28 days), last 20 close days, by calendar month:")
k = N // 2
for label, part, dd in (("first half", vals[:k], dstr[:k]), ("second half", vals[k:], dstr[k:]),
                        ("first third", vals[:N // 3], dstr[:N // 3]),
                        ("middle third", vals[N // 3:2 * (N // 3)], dstr[N // 3:2 * (N // 3)]),
                        ("last third", vals[2 * (N // 3):], dstr[2 * (N // 3):]),
                        ("last 20 close days", vals[-20:], dstr[-20:])):
    st = cell.stats(part)
    print(f"   {label:18s} {dd[0]}..{dd[-1]}  n {st['n']:2d}  mean {fc(st['mean'])}  t {ft(st['t'])}  losing {st['lost']}  worst {fc(st['worst'], '{:+.1f}')}")
print("   by month of the close day:")
by_m = {}
for d, v in days:
    by_m.setdefault(month(d), []).append(v)
for m_, v in sorted(by_m.items()):
    st = cell.stats(v)
    print(f"      {m_}: n {st['n']:2d}  mean {fc(st['mean'])}  t {ft(st['t'])}  losing {st['lost']}  worst {fc(st['worst'], '{:+.1f}')}")
augsep = [v for d, v in days if month(d) in ("2026-08", "2026-09")]
octdec = [v for d, v in days if month(d) >= "2026-10"]
print(f"   Aug-Sep n {len(augsep)} mean {fc(statistics.fmean(augsep))} t {ft(tstat(augsep))} losing {sum(1 for x in augsep if x < 0)}  |  "
      f"Oct-Dec n {len(octdec)} mean {fc(statistics.fmean(octdec))} t {ft(tstat(octdec))} losing {sum(1 for x in octdec if x < 0)}")

# ----------------------------------------------------------------------------------------------- existence
sec("2b. ON HOW MANY CLOSE DAYS DOES THE CELL EXIST? (in sample, by calendar month of the close day)")
print("ladder day = a close day on which at least one KXAAAGASD/KXDIESELD event has a two-sided rung with a result at the")
print("last frame 0.5-1.5 h before the close (the candle ending ~04:00Z). cell day = a ladder day on which the cell has >= 1 rung.")
led = {}                                   # (series, event) -> dict
for (s, ev), rec in hist.items():
    if s not in SER:
        continue
    rows = rec["rows"]
    tight = [r for r in rows if round((r["ya"] - r["yb"]) * 100, 6) <= MAX_SPREAD + 1e-9]
    inb_any = [r for r in rows if BAND[0] - 1e-9 <= (r["yb"] + r["ya"]) * 50 < BAND[1] - 1e-9]
    inb_tight = [r for r in inb_any if r in tight]
    led[(s, ev)] = {"day": cell.day_of(rec["close"]), "rows": len(rows), "tight": len(tight),
                    "inb_any": len(inb_any), "inb_tight": len(inb_tight), "series": s}
ladder_days = {}
for v in led.values():
    ladder_days.setdefault(v["day"], set()).add(v["series"])
cell_days = {d for d, _ in days}
print(f"ladder days {len(ladder_days)} ({min(ladder_days)}..{max(ladder_days)}); cell days {len(cell_days)}; "
      f"fraction {len(cell_days) / len(ladder_days):.4f} (= {len(cell_days)}/{len(ladder_days)})")
print(f"events in window: KXAAAGASD {sum(1 for v in led.values() if v['series'] == SER[0])}, "
      f"KXDIESELD {sum(1 for v in led.values() if v['series'] == SER[1])}")
print()
print("| month | ladder days | cell days | share | gas events | gas w/ cell | diesel events | diesel w/ cell | two-sided rungs/event | in-band rungs/event (any spread) | in-band <=5c rungs/event |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
months = sorted({month(d) for d in ladder_days})
agg = {}
for m_ in months:
    ld = [d for d in ladder_days if month(d) == m_]
    cd = [d for d in cell_days if month(d) == m_]
    ge = [v for v in led.values() if month(v["day"]) == m_ and v["series"] == SER[0]]
    de = [v for v in led.values() if month(v["day"]) == m_ and v["series"] == SER[1]]
    al = ge + de
    print(f"| {m_} | {len(ld)} | {len(cd)} | {len(cd) / len(ld):.2f} | {len(ge)} | {sum(1 for v in ge if v['inb_tight'])} | "
          f"{len(de)} | {sum(1 for v in de if v['inb_tight'])} | {statistics.fmean(v['rows'] for v in al):.1f} | "
          f"{statistics.fmean(v['inb_any'] for v in al):.2f} | {statistics.fmean(v['inb_tight'] for v in al):.2f} |")
    agg[m_] = (len(ld), len(cd), len(ge), sum(1 for v in ge if v["inb_tight"]), len(de), sum(1 for v in de if v["inb_tight"]))
gas_ev = [v for v in led.values() if v["series"] == SER[0]]
dsl_ev = [v for v in led.values() if v["series"] == SER[1]]
f_gas = sum(1 for v in gas_ev if v["inb_tight"]) / len(gas_ev)
f_dsl = sum(1 for v in dsl_ev if v["inb_tight"]) / len(dsl_ev)
f_union = len(cell_days) / len(ladder_days)
sel = lambda ms: [x for m_, x in agg.items() if m_ in ms]
as_ = [x for x in (agg[m_] for m_ in agg if m_ in ("2026-08", "2026-09"))]
od_ = [x for x in (agg[m_] for m_ in agg if m_ >= "2026-10")]
f_gas_as = sum(x[3] for x in as_) / sum(x[2] for x in as_)
f_gas_od = sum(x[3] for x in od_) / sum(x[2] for x in od_)
f_un_as = sum(x[1] for x in as_) / sum(x[0] for x in as_)
f_un_od = sum(x[1] for x in od_) / sum(x[0] for x in od_)
print()
print(f"rate of the cell per event: KXAAAGASD {sum(1 for v in gas_ev if v['inb_tight'])}/{len(gas_ev)} = {f_gas:.4f}; "
      f"KXDIESELD {sum(1 for v in dsl_ev if v['inb_tight'])}/{len(dsl_ev)} = {f_dsl:.4f}; either (by close day) {f_union:.4f}")
print(f"Aug-Sep: gas {f_gas_as:.4f}, any {f_un_as:.4f}   |   Oct-Dec: gas {f_gas_od:.4f}, any {f_un_od:.4f}")
sep_rows = statistics.fmean(v["rows"] for v in led.values() if month(v["day"]) == "2026-09")
dec_rows = statistics.fmean(v["rows"] for v in led.values() if month(v["day"]) == "2026-12")
print(f"two-sided rungs per event at the last hourly frame: Sep {sep_rows:.1f} -> Dec {dec_rows:.1f}  (this is the '6 -> 1-2' of the registration: "
      f"it is the whole ladder's live rungs, not the 10-25c rungs; the in-band <=5c count per event is the last column: Sep "
      f"{statistics.fmean(v['inb_tight'] for v in led.values() if month(v['day']) == '2026-09'):.2f} -> Dec "
      f"{statistics.fmean(v['inb_tight'] for v in led.values() if month(v['day']) == '2026-12'):.2f})")

print()
hm = panel.history_markets(DATA)               # in-sample default: only markets closing on/after the boundary
tot = {}
for v in hm.values():
    mm = v["m"]
    if mm.get("series") in SER:
        tot.setdefault(mm["series"], {}).setdefault(mm["event"], 0)
        tot[mm["series"]][mm["event"]] += 1
for s in SER:
    e = tot[s]
    print(f"in-sample settled rungs per event, {s}: {sum(e.values())} rungs / {len(e)} events = {sum(e.values()) / len(e):.1f}")
print(f"hold-out rungs per event from the printed counts: KXAAAGASD {HO_GAS_RUNGS}/{HO_GAS_EVENTS} = {HO_GAS_RUNGS / HO_GAS_EVENTS:.1f}; "
      f"KXDIESELD {HO_DSL_RUNGS}/{HO_DSL_EVENTS} = {HO_DSL_RUNGS / HO_DSL_EVENTS:.1f}")
import calendar, time  # noqa: E402
d0 = calendar.timegm(time.strptime(HO_GAS_FIRST_CLOSE, "%Y-%m-%d"))
d1 = calendar.timegm(time.strptime("2026-08-21", "%Y-%m-%d"))
print(f"calendar days from {HO_GAS_FIRST_CLOSE} to 2026-08-21 inclusive: {(d1 - d0) // 86400 + 1}  (hold-out gas events {HO_GAS_EVENTS}: "
      f"one a day if the two agree; this is calendar arithmetic on printed numbers, not a count of the vault)")

# ----------------------------------------------------------------------------------------------- 3
sec("3. POWER: days needed for the bar (p7 favourite-power template: N_needed = N x (3.02 / t)^2)")
print(f"in sample: N {N} close days, mean {mean:+.3f}c, sd {sd:.3f}c, t {t0:.3f}; bar {BAR}; days needed scale as (bar/t)^2 at a fixed sd.")
print()
print("3a. Winner's-curse / Bonferroni shrink of the in-sample effect (arithmetic)")
p1 = float(sps.t.sf(t0, N - 1))
print(f"   one-sided p of t {t0:.3f} on {N - 1} df: {p1:.5f}")


def emax(n):
    """E[max of n iid standard normals], trapezoid on [-8, 8]."""
    if n <= 1:
        return 0.0
    h = 0.001
    tot_ = 0.0
    x = -8.0
    while x <= 8.0 + 1e-9:
        cdf = 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))
        pdf = math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)
        w = 0.5 if abs(abs(x) - 8.0) < 1e-9 else 1.0
        tot_ += w * x * n * pdf * cdf ** (n - 1)
        x += h
    return tot_ * h


neff = math.log(1.0 - SIM_FAMILY_P_GE3) / math.log(1.0 - SIM_SINGLE_P)
print(f"   effective independent cells implied by the desk's simulation: ln(1 - {SIM_FAMILY_P_GE3}) / ln(1 - {SIM_SINGLE_P}) = {neff:.1f}")
print("   (family-wise P 0.21 that noise alone gives some cell t >= 2.79, against 0.0074 for one cell: the 262 correlated cells act like ~32 independent)")
print()
print("   | cells N | Bonferroni p = min(1, N x p) | E[max null t over N] | shrink factor (t - E[max]) / t | shrunk mean | shrunk t | days for t 3.02 | days for 80% power |")
print("   |---|---|---|---|---|---|---|---|")
shr_rows = []
for label, n_ in TRIED:
    n_eff = neff if n_ is None else n_
    em = emax(n_eff) if n_ is None or n_ > 1 else 0.0
    if n_ is None:
        em = emax(int(round(neff)))
        lab = f"{int(round(neff))} (effective)"
    else:
        lab = str(n_)
    fac = max(0.0, (t0 - em) / t0)
    bp = min(1.0, (int(round(neff)) if n_ is None else n_) * p1)
    tt = fac * t0
    need = "never" if tt <= 0.05 else f"{N * (BAR / tt) ** 2:,.0f}"
    need80 = "never" if tt <= 0.05 else f"{N * ((BAR + 0.84) / tt) ** 2:,.0f}"
    print(f"   | {lab} | {bp:.3f} | {em:.2f} | {fac:.3f} | {fc(mean * fac)} | {tt:.2f} | {need} | {need80} |")
    shr_rows.append((lab, fac))
fac_sim = max(0.0, (t0 - SIM_NULL_MAXT_MEDIAN_GE3) / t0)
print(f"   desk's own simulated null (family B, cells with >= 3 losing days, median null max-t {SIM_NULL_MAXT_MEDIAN_GE3}): "
      f"factor ({t0:.2f} - {SIM_NULL_MAXT_MEDIAN_GE3}) / {t0:.2f} = {fac_sim:.3f}, shrunk mean {fc(mean * fac_sim)}, shrunk t {fac_sim * t0:.2f}")
print(f"   (with the >= 0 losing days version, median {SIM_NULL_MAXT_MEDIAN_GE0}: factor {(t0 - SIM_NULL_MAXT_MEDIAN_GE0) / t0:.3f})")
print()
print("   Bonferroni lower bound on the mean: mean - z(1 - 0.05 / N) x se (one-sided 5% family-wise), se {:.3f}c".format(se))
for n_ in (1, 13, 32, 170, 262):
    z = float(sps.norm.isf(0.05 / n_))
    print(f"      N {n_:3d}: z {z:.2f}  lower bound {mean - z * se:+.2f}c")

# effect scenarios used below
HONEST = mean * fac_sim
SCEN = [("in-sample effect", mean), ("half the in-sample mean", mean / 2.0), ("honest shrink (sim null max-t)", HONEST),
        ("zero (the cell is pure selection)", 0.0)]
print()
print("3b. Days needed (fixed sd, t scales with the mean):  N_needed = N x (3.02 / t)^2,  N_80 = N x ((3.02 + 0.84) / t)^2")
print("| true effect | mean | t at N=55 | cell days for t 3.02 (50%) | cell days for 80% power | close days needed at f_gas | at f_any |")
print("|---|---|---|---|---|---|---|")
for name, mu in SCEN[:3]:
    tt = mu / se
    n50 = N * (BAR / tt) ** 2
    n80 = N * ((BAR + 0.84) / tt) ** 2
    print(f"| {name} | {fc(mu)} | {tt:.2f} | {n50:,.0f} | {n80:,.0f} | {n50 / f_gas:,.0f} | {n50 / f_union:,.0f} |")
print(f"hold-out close days available (printed counts): KXAAAGASD {HO_GAS_EVENTS} events; plus KXDIESELD {HO_DSL_EVENTS} "
      f"(overlap with the gas days unknown) -> at most {HO_GAS_EVENTS + HO_DSL_EVENTS} close days, {HO_GAS_EVENTS} if every diesel day is also a gas day.")

# ----------------------------------------------------------------------------------------------- 4
sec("4. P(the look passes) under a day model built from the in-sample days")
print("Model: each close day has the cell with probability f (ASSUMPTION: the in-sample rate; the vault's rate is not counted);")
print("a cell day loses with probability q, else wins; win days are ~N(mw, sw) and loss days ~N(ml, sl) with the in-sample values;")
print(f"mw {mw:+.2f} sw {sw:.2f} ml {ml:+.2f} sl {sl:.2f}. A win cannot pay more than 1 - price - fee, so the effect can only shrink through q.")
print("Pass = cell days >= 20, mean > 0, >= 1 losing day, t >= 3.02. Exact binomial sums over (n cell days, k losses), no sampling.")


def t_nk(n, k):
    """t of n cell days with k losses, using the group means and sds above (within-group sum of squares kept)."""
    if n < 3 or k < 0 or k > n:
        return None
    m_ = ((n - k) * mw + k * ml) / n
    ss = max(0, n - k - 1) * sw ** 2 + max(0, k - 1) * sl ** 2 + (n - k) * (mw - m_) ** 2 + k * (ml - m_) ** 2
    var = ss / (n - 1)
    return m_ / math.sqrt(var / n) if var > 0 else None


print(f"check t_nk(55, 3) = {t_nk(55, 3):.3f} vs the real day line t {t0:.3f}")


def lpmf(n, k, p):
    if p <= 0.0:
        return 1.0 if k == 0 else 0.0
    if p >= 1.0:
        return 1.0 if k == n else 0.0
    return math.exp(math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * math.log(p) + (n - k) * math.log(1 - p))


def q_for(mu):
    return (mw - mu) / (mw - ml)


def p_pass_given_n(n, qq):
    if n < MIN_DAYS:
        return 0.0
    tot_ = 0.0
    for k in range(1, n + 1):
        tk = t_nk(n, k)
        m_ = ((n - k) * mw + k * ml) / n
        if tk is not None and m_ > 0 and tk >= BAR:
            tot_ += lpmf(n, k, qq)
    return tot_


def p_pass(n_close, f, qq):
    return sum(lpmf(n_close, n, f) * p_pass_given_n(n, qq) for n in range(MIN_DAYS, n_close + 1))


print()
print("4a. Largest number of losing days that still passes (t >= 3.02 with >= 1 loss), by number of cell days n")
print("| cell days n | max losses allowed | loss rate allowed | t at max losses | t at max+1 |")
print("|---|---|---|---|---|")
kmax = {}
for n in (20, 25, 30, 40, 50, 55, 60, 68, 80, 100, 120, 150):
    ks = [k for k in range(1, n) if t_nk(n, k) is not None and t_nk(n, k) >= BAR]
    km = max(ks) if ks else 0
    kmax[n] = km
    print(f"| {n} | {km} | {km / n:.3f} | {ft(t_nk(n, km)) if km else 'n/a'} | {ft(t_nk(n, km + 1))} |")
print(f"(in-sample: 3 of 55 = {3 / 55:.3f}; break-even q* {brk:.3f})")

print()
print("4b. Expected cell days in the vault and P(pass), by true effect. n_close and f are ASSUMPTIONS (labelled).")
FS = [("f_gas in-sample (base assumption)", f_gas, HO_GAS_EVENTS),
      ("f_gas Aug-Sep only (front-loaded, generous)", f_gas_as, HO_GAS_EVENTS),
      ("f_gas Oct-Dec only (the later ladders)", f_gas_od, HO_GAS_EVENTS),
      ("f_any-day in-sample on 168 days (most generous: no gas/diesel overlap)", f_union, HO_GAS_EVENTS + HO_DSL_EVENTS)]
print("| assumption | close days | f | E[cell days] | " + " | ".join(f"P(pass) {n}" for n, _ in SCEN) + " |")
print("|---|---|---|---|" + "---|" * len(SCEN))
table = {}
for lab, f_, ncl in FS:
    cols = []
    for name, mu in SCEN:
        pp = p_pass(ncl, f_, q_for(mu))
        table[(lab, name)] = pp
        cols.append(f"{pp:.3f}")
    print(f"| {lab} | {ncl} | {f_:.3f} | {ncl * f_:.1f} | " + " | ".join(cols) + " |")
print(f"loss rate q used: " + ", ".join(f"{name} {q_for(mu):.4f}" for name, mu in SCEN))

print()
print("4c. P(pass) at the in-sample effect if the cell exists on n cell days exactly (no randomness in n):")
print("| cell days n | P(pass | q=0.0545, in-sample) | P(pass | half effect q=%.3f) | P(pass | honest q=%.3f) | P(pass | zero effect q=%.3f) |"
      % (q_for(mean / 2), q_for(HONEST), q_for(0.0)))
print("|---|---|---|---|---|")
for n in (30, 40, 49, 55, 64, 70, 80, 100, 130, 168):
    print(f"| {n} | {p_pass_given_n(n, q_for(mean)):.3f} | {p_pass_given_n(n, q_for(mean / 2)):.3f} | "
          f"{p_pass_given_n(n, q_for(HONEST)):.3f} | {p_pass_given_n(n, q_for(0.0)):.4f} |")

print()
print("4d. Sensitivity of P(pass at the in-sample effect) to f, 149 close days:")
print("| f | E[cell days] | P(pass) in-sample | P(pass) half | P(pass) honest |")
print("|---|---|---|---|---|")
for f_ in (0.2, 0.3, f_gas, 0.4, f_union, 0.6, 0.8, 1.0):
    print(f"| {f_:.3f} | {149 * f_:.0f} | {p_pass(149, f_, q_for(mean)):.3f} | {p_pass(149, f_, q_for(mean / 2)):.3f} | {p_pass(149, f_, q_for(HONEST)):.3f} |")

print()
print("4e. Seeded Monte Carlo cross-check of 4b (sampled days, 20,000 draws, base assumption, in-sample effect and zero effect):")
for name, mu in (SCEN[0], SCEN[3]):
    rng = random.Random(SEED)
    qq = q_for(mu)
    ok = 0
    ncell_sum = 0
    for _ in range(20000):
        n = sum(1 for _ in range(HO_GAS_EVENTS) if rng.random() < f_gas)
        ncell_sum += n
        if n < MIN_DAYS:
            continue
        xs = []
        for _ in range(n):
            if rng.random() < qq:
                xs.append(rng.gauss(ml, sl))
            else:
                xs.append(rng.gauss(mw, sw))
        m_ = statistics.fmean(xs)
        tt = tstat(xs)
        if m_ > 0 and any(x < 0 for x in xs) and tt is not None and tt >= BAR:
            ok += 1
    print(f"   {name}: MC P(pass) {ok / 20000:.3f} (mean cell days {ncell_sum / 20000:.1f}) vs exact {table[(FS[0][0], name)]:.3f}")

# ----------------------------------------------------------------------------------------------- 5
sec("5. THE NUMBERS THE RECOMMENDATION RESTS ON")
base = FS[0][0]
print(f"in sample: {N} close days of {len(ladder_days)} ladder days (f_any {f_union:.3f}); gas events {sum(1 for v in gas_ev if v['inb_tight'])}/{len(gas_ev)} (f_gas {f_gas:.3f})")
print(f"expected cell days in the vault, base assumption: {HO_GAS_EVENTS} x {f_gas:.3f} = {HO_GAS_EVENTS * f_gas:.1f}; most generous {(HO_GAS_EVENTS + HO_DSL_EVENTS) * f_union:.1f}")
print(f"cell days needed for t 3.02 at the in-sample effect: {N * (BAR / t0) ** 2:.1f}; at half: {N * (BAR / (t0 / 2)) ** 2:.0f}; at the honest shrink: "
      f"{N * (BAR / (fac_sim * t0)) ** 2:,.0f}")
for name, mu in SCEN:
    print(f"P(pass) {name:36s} base {table[(base, name)]:.3f}   most generous {table[(FS[3][0], name)]:.3f}")
print(f"P(CONFIRMED) is at most the in-sample-effect row: base {table[(base, SCEN[0][0])]:.3f}, generous {table[(FS[3][0], SCEN[0][0])]:.3f}")
p_small = sum(lpmf(HO_GAS_EVENTS, n, f_gas) for n in range(0, MIN_DAYS))
print(f"P(fewer than {MIN_DAYS} cell days in the vault | base assumption, 149 days at f_gas {f_gas:.3f}) = {p_small:.2e}")
pf, phalf, phon, pz = (table[(base, s_)] for s_, _ in SCEN)
print(f"what a result is worth (base assumption): likelihood ratio of CONFIRMED, in-sample effect vs zero effect = {pf / pz:.1f}; "
      f"half effect vs zero = {phalf / pz:.1f}; honest shrink vs zero = {phon / pz:.1f}; "
      f"of NOT CONFIRMED, in-sample effect vs zero effect = {(1 - pf) / (1 - pz):.2f} "
      f"(a fail moves the odds toward zero by only {(1 - pz) / (1 - pf):.2f}x)")
W = (0.20, 0.30, 0.30, 0.20)
mix = sum(w * x for w, x in zip(W, (pf, phalf, phon, pz)))
print(f"ILLUSTRATION ONLY (weights are my arbitrary assumption, not a measurement): weights full/half/honest/zero = {W} -> "
      f"P(pass) = {mix:.3f}")
print(f"effect that Oct-Dec alone shows: {fc(statistics.fmean(octdec))} over {len(octdec)} days, so the 'half' row is close to the recent ladders")
