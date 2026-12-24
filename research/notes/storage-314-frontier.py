"""STORAGE-314 step 2: can the SPR cross 300 Mbbl before each KXSPRLVLDATE deadline?  Feasibility frontier, EIA STEO path,
contract arithmetic, a pre-declared scenario grid, the single-mixture consistency test across the three quotes, and fee arithmetic.

Deterministic (no randomness).  Run from the repo root: python3 -I research/notes/storage-314-frontier.py
Inputs (all in research/notes): storage-314-quotes-2026-12-24.json (Kalshi connector read), the constants below (each cited in
research/ideas/STORAGE-314.md).  Nothing here reads data/.  No look-ahead: every input is dated on or before 2026-12-24.
"""
import datetime as dt
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from engine.fees import kalshi_fee  # taker ceil(0.07*C*P*(1-P)); maker 0 on this series class

D = dt.date
Q = json.load(open(HERE / "storage-314-quotes-2026-12-24.json"))["markets"]

# ---------------- constants with sources (see idea file) ----------------
TARGET = 300.0
TROUGH_DOE = 415.4 - 172.0          # 243.4: Feb-27 level less the 172 Mbbl release (energy.gov, tradersunion); matches Atlantic Council "about 243"
TROUGH_STEO = 241.4                 # EIA STEO Dec-2026 Table 4a, 1Q27 and 2Q27
CAP_GAO = 0.440 * 7                 # GAO-26-106918 effective fill, Dec 2025 (Big Hill 0), Mbbl/week
CAP_DESIGN_NOBH = 0.560 * 7
CAP_DESIGN = 0.785 * 7
BEST_YEAR = (393.6 - 354.7) / 52.0  # 2024, year-end levels (davemanuel): Mbbl/week
STEO = [(D(2026, 12, 31), 253.8), (D(2027, 3, 31), 241.4), (D(2027, 6, 30), 241.4), (D(2027, 9, 30), 293.0), (D(2027, 12, 31), 344.6)]
RETURN_TOTAL = 216.0                # DOE: >216 Mbbl returned incl. 44 premium, "beginning early next year"
EIA_Q3_PACE = (293.0 - 241.4) / ((D(2027, 9, 30) - D(2027, 6, 30)).days / 7.0)  # Mbbl/week implied by STEO Q3
P_FLOOR = 0.75                      # lower end of the pace prior = the best US refill year (2024), Mbbl/week

def last_print_week_ending(close_utc_date):
    """Latest Friday week-ending F whose Wednesday release (F+5d, 15:30Z) is before the market close (close_utc_date 03:59Z or 04:59Z)."""
    d = close_utc_date - dt.timedelta(days=1)  # releases on the previous calendar day or earlier (close is 03:59-04:59Z)
    while d.weekday() != 2:                    # step back to a Wednesday
        d -= dt.timedelta(days=1)
    return d - dt.timedelta(days=5)

DEAD = {"Jul1_2027": D(2027, 7, 1), "Oct1_2027": D(2027, 10, 1), "Jan1_2028": D(2028, 1, 1)}
E = {k: last_print_week_ending(v) for k, v in DEAD.items()}
print("== A. last eligible print per deadline (week ending; release = +5 days, Wednesday)")
for k in DEAD:
    print(f"  {k}: week ending {E[k]} (release {E[k] + dt.timedelta(days=5)}, {(E[k] + dt.timedelta(days=5)).strftime('%a')})")
assert E["Jul1_2027"] == D(2027, 6, 25) and E["Oct1_2027"] == D(2027, 9, 24) and E["Jan1_2028"] == D(2027, 12, 24)

def weeks_incl(s0, e):  # number of weekly prints from first rise week s0 through e inclusive
    return (e - s0).days // 7 + 1

# ---------------- B. STEO path ----------------
def steo_level(d):
    for (d0, v0), (d1, v1) in zip(STEO, STEO[1:]):
        if d0 <= d <= d1:
            return v0 + (v1 - v0) * (d - d0).days / (d1 - d0).days
    return None

print("\n== B. EIA STEO Dec-2026 Table 4a SPR path (end-of-quarter, Mbbl): " + ", ".join(f"{d}:{v}" for d, v in STEO))
print(f"  implied Q3-2027 pace {EIA_Q3_PACE:.2f} Mbbl/week = {EIA_Q3_PACE/7:.3f} Mb/d (GAO effective cap {CAP_GAO:.2f}/wk = 0.440 Mb/d; ratio {EIA_Q3_PACE/CAP_GAO:.2f})")
for k, e in E.items():
    lv = steo_level(e)
    print(f"  STEO path level at last eligible week-ending {e} ({k}): {lv:.1f}  -> shortfall vs 300: {TARGET - lv:+.1f} Mbbl = {(TARGET - lv)/EIA_Q3_PACE:+.1f} weeks of STEO's own pace")
cross = D(2027, 9, 30) + dt.timedelta(days=(TARGET - 293.0) / ((344.6 - 293.0) / 92.0))
print(f"  STEO straight-line crossing of 300: {cross} -> first eligible weekly print covering it: week ending {cross + dt.timedelta(days=(4 - cross.weekday()) % 7)}")

# ---------------- C. feasibility frontier ----------------
print("\n== C. hard-bound frontier: level must rise from the trough to >300 by the last eligible print")
for tname, T0 in (("DOE arithmetic 243.4", TROUGH_DOE), ("STEO 241.4", TROUGH_STEO)):
    gap = TARGET - T0 + 0.001
    print(f" trough {tname}: gap {gap:.1f} Mbbl")
    for capn, cap in (("GAO eff 3.08", CAP_GAO), ("design-ex-BigHill 3.92", CAP_DESIGN_NOBH), ("design 5.50", CAP_DESIGN)):
        wk = math.ceil(gap / cap)
        row = []
        for k, e in E.items():
            latest_s0 = e - dt.timedelta(days=7 * (wk - 1))
            row.append(f"{k}: need {wk} straight cap-weeks -> first rise must be week ending <= {latest_s0}")
        print(f"   cap {capn}/wk: " + " | ".join(row))
print("  earliest first rise (deliveries end ~2027-01-22, series script): week ending 2027-01-29")
S_EARLY = D(2027, 1, 29)
print("  required average weekly gain if the first rise is week ending 2027-01-29 / 2027-02-26 / 2027-04-02 / 2027-07-02  (gap from 243.4):")
gap = TARGET - TROUGH_DOE + 0.001
for k, e in E.items():
    parts = []
    for s0 in (D(2027, 1, 29), D(2027, 2, 26), D(2027, 4, 2), D(2027, 7, 2)):
        n = weeks_incl(s0, e)
        if n <= 0:
            parts.append(f"{s0}: n/a")
            continue
        p = gap / n
        parts.append(f"{s0}: {p:.2f}/wk ({100*p/CAP_GAO:.0f}% GAO cap, {p/BEST_YEAR:.1f}x best year)")
    print(f"   {k}: " + " | ".join(parts))
print(f"  best US refill year (2024) {BEST_YEAR:.3f} Mbbl/wk; Aug-Sep 2025 0.50/wk; cap(GAO) {CAP_GAO:.2f}; STEO Q3 {EIA_Q3_PACE:.2f}")

# ---------------- D. contract arithmetic ----------------
print("\n== D. contract arithmetic: 216 Mbbl back by the end of the stated return windows")
for s0 in (D(2027, 1, 29), D(2027, 7, 2)):
    for end in (D(2028, 9, 30), D(2028, 12, 31), D(2029, 12, 31)):
        n = (end - s0).days / 7.0
        p = RETURN_TOTAL / n
        print(f"  start {s0} end {end}: {n:.0f} weeks -> {p:.2f}/wk uniform = {100*p/CAP_GAO:.0f}% of GAO cap; level after 47 weeks from {s0}: {TROUGH_DOE + p*min(47, n):.1f}")

# ---------------- E. scenario grid ----------------
def p_ge(x, cap):
    """P(pace >= x) for pace ~ U(P_FLOOR, cap)."""
    if x <= P_FLOOR:
        return 1.0
    if x >= cap:
        return 0.0
    return (cap - x) / (cap - P_FLOOR)

DOE_STARTS = [D(2027, 1, 29) + dt.timedelta(days=7 * i) for i in range(9)]  # Jan 29 .. Mar 26 ("early 2027")
EIA_START = [D(2027, 7, 2)]                                                  # STEO: flat through 2Q27, refill from 3Q27

def p_cross(deadline_key, starts, cap, T0):
    e = E[deadline_key]
    g = TARGET - T0 + 0.001
    acc = 0.0
    for s0 in starts:
        n = weeks_incl(s0, e)
        acc += 0.0 if n <= 0 else p_ge(g / n, cap)
    return acc / len(starts)

def p_yes(deadline_key, w_doe, cap, d, T0=TROUGH_DOE):
    return (1 - d) * (w_doe * p_cross(deadline_key, DOE_STARTS, cap, T0) + (1 - w_doe) * p_cross(deadline_key, EIA_START, cap, T0))

CAPS = (("GAO3.08", CAP_GAO), ("EIA3.93", EIA_Q3_PACE), ("design5.50", CAP_DESIGN))
print("\n== E. scenario grid P(YES) (pace ~ U(0.75, cap); worlds: DOE-literal start uniform Jan29..Mar26 vs EIA start Jul 2; trough 243.4 = the YES-favouring one; d = share of returns deferred past the deadline)")
print("  P(YES): rows = (cap, d, w_DOE) ; cols Jul1 / Oct1 / Jan1")
GRID = []
for cn, cap in CAPS:
    for d in (0.0, 0.25):
        for w in (0.0, 0.25, 0.5, 0.75, 1.0):
            ps = [p_yes(k, w, cap, d) for k in DEAD]
            GRID.append((cn, d, w, ps))
            print(f"  {cn:10s} d={d:.2f} w_DOE={w:.2f}:  {ps[0]:.3f}  {ps[1]:.3f}  {ps[2]:.3f}")

# ---------------- F. single-mixture consistency test across the three mids ----------------
mids = {k: (Q[k]["yes_bid"] + Q[k]["yes_ask"]) / 2 for k in DEAD}
print("\n== F. is there ONE world-mixture w_DOE that reproduces all three quotes?  market mids", {k: round(v, 3) for k, v in mids.items()})
print("  for each (cap, d): w_DOE implied by each mid (clipped to [0,1]; 'n/a' if the model range cannot reach the mid), and the Jul-vs-others gap")
def implied_w(k, cap, d, target):
    lo, hi = 0.0, 1.0
    f = lambda w: p_yes(k, w, cap, d)
    if target < f(0.0) - 1e-9 or target > f(1.0) + 1e-9:
        return None if target > f(1.0) + 1e-9 else 0.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if f(mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2
rows = []
for cn, cap in CAPS:
    for d in (0.0, 0.25):
        iw = {k: implied_w(k, cap, d, mids[k]) for k in DEAD}
        rows.append((cn, d, iw))
        print("  " + f"{cn:10s} d={d:.2f}  " + "  ".join(f"{k}: " + ("n/a(>max)" if v is None else f"{v:.2f}") for k, v in iw.items()))
# the bid/ask band version: lowest YES price that would not be 'rich' = bid; report the P(YES) the model gives at w=0.5 vs the bid
print("  note: n/a(>max) means even w_DOE=1 (every start in Jan-Mar) cannot produce a probability as high as that quote at that cap/d")

# ---------------- G. fee arithmetic and EV per contract, at touch, 200 lots ----------------
print("\n== G. edge arithmetic at the touch (200 lots; taker fee ceil(0.07*C*P*(1-P)) via engine.fees; series maker fee 0)")
def ev_no(k, p_yes_model, qty=200):
    ask_no = 1 - Q[k]["yes_bid"]
    fee = kalshi_fee(ask_no, qty) / qty
    return (1 - p_yes_model) - ask_no - fee, ask_no, fee
def ev_yes(k, p_yes_model, qty=200):
    ask = Q[k]["yes_ask"]
    fee = kalshi_fee(ask, qty) / qty
    return p_yes_model - ask - fee, ask, fee
for k in ("Jul1_2027", "Oct1_2027"):
    ask_no = 1 - Q[k]["yes_bid"]
    fee = kalshi_fee(ask_no, 200) / 200
    print(f"  NO {k}: ask {ask_no:.2f}, fee {fee*100:.2f}c/ct on 200 lots (${kalshi_fee(ask_no,200):.2f}), break-even P(YES) = {1-ask_no-fee:.3f}")
ky = "Jan1_2028"
ask = Q[ky]["yes_ask"]; fee = kalshi_fee(ask, 200) / 200
print(f"  YES {ky}: ask {ask:.2f}, fee {fee*100:.2f}c/ct on 200 lots, break-even P(YES) = {ask+fee:.3f}")
print("  EV per contract (model P from the grid):")
for cn, d, w, ps in GRID:
    if (cn, d) in (("GAO3.08", 0.0), ("GAO3.08", 0.25), ("EIA3.93", 0.0), ("EIA3.93", 0.25)) and w in (0.0, 0.25, 0.5, 0.75):
        e1 = ev_no("Jul1_2027", ps[0])[0]; e2 = ev_no("Oct1_2027", ps[1])[0]; e3 = ev_yes("Jan1_2028", ps[2])[0]
        print(f"  {cn:8s} d={d:.2f} w={w:.2f}: NO-Jul {100*e1:+6.1f}c   NO-Oct {100*e2:+6.1f}c   YES-Jan {100*e3:+6.1f}c")
print("  capacity: top-of-book 200 lots each (YES bid Jul .15, Oct .31; YES ask Jan .62); next level 60 lots Jul (NO .92), 13 lots Oct (NO .85), 11 lots Jan (YES .83)")
for k, nm in (("Jul1_2027", "NO"), ("Oct1_2027", "NO")):
    ask_no = 1 - Q[k]["yes_bid"]
    print(f"  {nm}-{k}: 200 lots stake ${200*ask_no:.0f} fee ${kalshi_fee(ask_no,200):.2f}; worst-case loss ${200*ask_no + kalshi_fee(ask_no,200):.0f}")

# ---------------- H. lock-date rules (pre-declared) ----------------
print("\n== H. lock dates: NO on a deadline is physically locked at the first print where L + cap*(weeks left to the last eligible week) <= 300")
for k, e in E.items():
    for capn, cap in (("GAO 3.08", CAP_GAO), ("EIA 3.93", EIA_Q3_PACE)):
        for L in (TROUGH_STEO, TROUGH_DOE):
            # first week-ending w (Friday) such that L + cap*weeks_after(w..e) <= 300 : weeks after w = (e-w)/7
            need_weeks = (TARGET - L) / cap
            w = e - dt.timedelta(days=int(math.floor(need_weeks) * 7 + 7))
            # at week w the level is still L (no rise yet) and weeks remaining after w is (e-w)/7 < need_weeks
            while L + cap * ((e - w).days / 7.0) > TARGET:
                w += dt.timedelta(days=7)
            print(f"  {k} cap {capn} level still {L}: locked at the print for week ending {w} (released {w + dt.timedelta(days=5)})")

# ---------------- I. summary of the pre-declared central grid ----------------
import statistics as _st
cells = [(cn, d, w, ps) for cn, d, w, ps in GRID if cn in ("GAO3.08", "EIA3.93") and w in (0.25, 0.5, 0.75)]
print("\n== I. central grid = caps {GAO3.08, 3.93 (=EIA STEO Q3 pace = design rate of the 3 working sites 3.92)} x w_DOE {.25,.5,.75} x d {0,.25}: %d cells" % len(cells))
for nm, idx, f in (("NO-Jul", 0, ev_no), ("NO-Oct", 1, ev_no), ("YES-Jan", 2, ev_yes)):
    k = ("Jul1_2027", "Oct1_2027", "Jan1_2028")[idx]
    evs = sorted(100 * f(k, ps[idx])[0] for cn, d, w, ps in cells)
    print(f"  {nm}: min {evs[0]:+.1f}c  median {_st.median(evs):+.1f}c  max {evs[-1]:+.1f}c  cells with EV>0: {sum(1 for e in evs if e > 0)}/{len(evs)}  cells with EV>5c: {sum(1 for e in evs if e > 5)}/{len(evs)}")
pj = sorted(ps[0] for cn, d, w, ps in cells)
print(f"  P(YES Jul1) over the central grid: min {pj[0]:.3f} median {_st.median(pj):.3f} max {pj[-1]:.3f}; market bid 0.15 mid 0.195 ask 0.24; break-even for NO 0.141")
