#!/usr/bin/env python3
"""P2 event-conditioned spread study (desk P2, quant research, 2026-12-22). READ-ONLY on the repo.

Run from the repo root:  python3 -W ignore research/notes/p2_event_spread.py | tee research/notes/p2_event_spread.out.txt

PRE-DECLARATIONS (written into this file before any outcome of any test was computed)
==========================================================================================
Data  : data/cache/perp_candles.json  hourly rows [ts, o, h, l, c, v]; ts = END of the period (label T covers
        T-1h..T).  data/meta/perp_bars.json 30-min bars [slot_start, mid, ref, spread, open_flag] (slot start;
        value = LAST tick in the slot).  data/meta/perp_tape.json 2-min ticks [ts, bid, ask, last, ref], last 24 h.
Legs  : $/bbl = close/cs: Brent, WTI cs 0.01 (x100); RBOB, diesel cs 1 ($/gal, x42).
Pairs : BW = Brent-WTI, DR = diesel-RBOB (42 x diff), CD = diesel crack (42 diesel - WTI), CR = RBOB crack
        (42 RBOB - WTI).  Position = dollar-neutral (long $N of the first named leg, short $N of the second);
        P&L in bps of ONE leg's notional = (simple return of leg X) - (simple return of leg Y).  Level s in $/bbl.
Cost  : taker only.  Round trip of a two-leg position = 2 legs x (2 fills x 12 bps + one full quoted spread S).
        PRIMARY S = 5 bps/leg  -> 58 bps of leg notional (about $0.49/bbl at an 85 $/bbl leg).
        SENSITIVITY S = 15 bps/leg -> 78 bps.  (Measured quoted spreads from the bars are printed in section 0.)
        net = gross - cost.  Funding ignored (holds are <= 8 h; the 12 bps/leg fee dominates).
Fills : signal and fill at the same candle CLOSE (optimistic: live, a close is only known when the bar ends).
Independence: an 'episode' is a calendar night/weekend (A) or a cluster of triggers within 2 bars (B, C).
Verdict rule (pre-declared): EDGE needs mean net > 0, bootstrap 95% CI lower bound > 0 and >= 8 independent
        episodes.  NO EDGE: >= 8 episodes and mean net <= 0, OR the largest signal in the sample is smaller
        than the cost so no trade could clear it.  Otherwise UNPROVEN.  Variants: at most 3 per test, all printed.

(A) Reopen gap.  Events = consecutive JOINT candles (both legs present) more than 1 h apart.
    classes:  daily   = last label Mon-Thu 22:00, next label 00:00 (crude break 22:00-23:00Z)
              weekend = last label Fri 22:00, next label Mon 00:00 (reopen Sun 23:00Z)
              thu_halt= last label Thu 08:00, next label Thu 11:00 (the weekly gap seen in the data)
              holiday = anything else (Thanksgiving 11-26/11-27 early closes): reported separately, not pooled.
    pre = close of the last candle before the gap (C0); post candle = first candle after (O1 = reopen print,
    C1 = its close).  gap = ret_diff(C0 -> O1); first-hour = ret_diff(O1 -> C1); SIGNAL G = ret_diff(C0 -> C1)
    (known at C1, so tradeable).  Rule FADE: if |G| >= theta enter at C1 against sign(G); exit at the candle
    close H hours after C1 (H in 1,2,4,8 = the horizon grid asked for; H is a reporting grid, not a variant).
    VARIANTS = theta in {0, 25, 50} bps.  Diagnostic ceiling (NOT tradeable at hourly resolution): enter at O1.
(B) Glitch.  Per leg, hourly return r_t on candles exactly 1 h apart; sigma_leg = 1.4826 x MAD of r over the
    sample.  Spike at t if |r_t| >= K sigma_leg and the NEXT 1 (rev1) or 2 (rev2) bars net-reverse >= 50% of
    r_t; also counted: reversal across a closure.  Also intra-candle wick spikes (high/low vs open/close).
    K in {4, 6, 8}.  RULE: at close t, d_t = r_X,t - r_Y,t; sigma_d = 1.4826 x MAD of the previous <= 168 d
    (>= 72 needed, no look-ahead); trigger if |d_t| >= K sigma_d AND one-leg (|r_other| <= 0.35 |r_big|);
    position = bet that the spread moves back (-sign(d_t)), exit at the close of t+1 (1 bar; the +2 bar result
    is descriptive).  A trigger is UNTRADEABLE if the candle at t+1h does not exist (market closed at t).
    Variants K in {4, 6, 8}; the first trigger of a cluster (within 2 bars) is the episode.
(C) Time structure of BW hourly steps (candles exactly 1 h apart, glitch steps excluded): per label hour mean,
    sd, MAD-sigma, share of sum of squares; permutation test (5,000 shuffles of the steps among the hours of
    the same UTC date, seed 20261222) of (i) max_h mean|step|_h / mean|step| and (ii) sum_h n_h (rms_h/rms-1)^2;
    EIA Wednesday: label 16:00 (covers the 15:30Z release) vs the other hours of those Wednesdays.
    RULE (time-conditioned band, walk-forward): sigma_h = 1.4826 x MAD of PRIOR steps with the same label hour
    (>= 10 prior); trigger if |step_t| >= K sigma_h; fade it for one bar; K in {2.5, 3, 4}.

CHANGE LOG (everything below was added AFTER the first full run, which had already printed outcomes; the pre-declared
rules, thresholds and variants above were not changed; each addition is also labelled in the output where it prints)
  1. Section A re-run excluding events whose pre-gap bar is a K=8 reversing spike (first run: max|G| = 1,080 bps came from the one
     known 11-24 22:00Z Brent print).  The all-events run remains the one the verdict rule was written for.
  2. Rule-B diagnostic (max |d|/sigma_d, counts without the one-leg filter) after 0 triggers.
  3. Reopen-candle wick table (Fisher), robust median permutation statistic, break-even step size, the 0.40 $/bbl big-step list,
     first-hour reversion regression, the A1 tape cross-check, per-event list.
  4. Day-of-week closes drop the glitch close (first run printed Tue -2.26 / Wed +2.19 $/bbl from that single print).
"""
from __future__ import annotations

import datetime as dt
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
UTC = dt.timezone.utc
RNG = np.random.default_rng(20261222)
FEE = 12.0
S_PRIMARY, S_SENS = 5.0, 15.0
COST = {5: 2 * (2 * FEE + S_PRIMARY), 15: 2 * (2 * FEE + S_SENS)}      # 58, 78 bps of leg notional
CELLS = {"A": 0, "B": 0, "C": 0}                                         # number of outcome cells examined
HOUR = 3600


def when(ts):
    return dt.datetime.fromtimestamp(ts, UTC)


def fmt(ts):
    return when(ts).strftime("%a %m-%d %H:%MZ")


def hdr(s):
    print("\n" + "=" * 110 + "\n" + s + "\n" + "=" * 110)


# ------------------------------------------------------------------ data
cj = json.load(open(ROOT / "data/cache/perp_candles.json"))
CAN = {}
for tk, leg in (("KXBRENTFUTURE", "B"), ("KXWTIFUTURE", "W"), ("KXRBOBFUTURE", "R"), ("KXDIESELFUTURE", "D")):
    CAN[leg] = {int(r[0]): tuple(float(x) for x in r[1:6]) for r in cj["candles"][tk]}
SC = {"B": 100.0, "W": 100.0, "R": 42.0, "D": 42.0}                       # price -> $/bbl
NAME = {"B": "Brent", "W": "WTI", "R": "RBOB", "D": "diesel"}
PAIRS = {"BW": ("B", "W"), "DR": ("D", "R"), "CD": ("D", "W"), "CR": ("R", "W")}


def joint(pair):
    x, y = PAIRS[pair]
    return sorted(set(CAN[x]) & set(CAN[y]))


def lvl(pair, ts, k=3):
    """spread level $/bbl at candle field k (0 o,1 h,2 l,3 c)."""
    x, y = PAIRS[pair]
    return CAN[x][ts][k] * SC[x] - CAN[y][ts][k] * SC[y]


def rd(pair, t0, k0, t1, k1):
    """ret_diff in bps: leg X return minus leg Y return, from field k0 at t0 to field k1 at t1."""
    x, y = PAIRS[pair]
    return ((CAN[x][t1][k1] / CAN[x][t0][k0] - 1.0) - (CAN[y][t1][k1] / CAN[y][t0][k0] - 1.0)) * 1e4


def mad_sigma(a):
    a = np.asarray(a, float)
    return 1.4826 * float(np.median(np.abs(a - np.median(a))))


def boot_ci(x, n=4000):
    x = np.asarray(x, float)
    if len(x) < 2:
        return (float("nan"), float("nan"))
    m = RNG.choice(x, size=(n, len(x)), replace=True).mean(axis=1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def summ(x):
    x = np.asarray([v for v in x if v is not None and not (isinstance(v, float) and math.isnan(v))], float)
    n = len(x)
    if n == 0:
        return dict(n=0, mean=float("nan"), sd=float("nan"), t=float("nan"), win=float("nan"), lo=float("nan"), hi=float("nan"))
    sd = float(x.std(ddof=1)) if n > 1 else float("nan")
    t = float(x.mean() / (sd / math.sqrt(n))) if n > 1 and sd > 0 else float("nan")
    lo, hi = boot_ci(x)
    return dict(n=n, mean=float(x.mean()), sd=sd, t=t, win=float((x > 0).mean()), lo=lo, hi=hi)


def srow(label, g, cost_bps=COST[5]):
    """one table row: gross stats and net (gross - cost) stats of a list of gross bps outcomes."""
    g = [v for v in g if v is not None]
    sg = summ(g)
    sn = summ([v - cost_bps for v in g])
    win = 100 * (np.array(g) - cost_bps > 0).mean() if sg["n"] else float("nan")
    return (f"{label:<36} n={sg['n']:>3}  gross mean {sg['mean']:>8.1f} sd {sg['sd']:>7.1f} | "
            f"net mean {sn['mean']:>8.1f} (t {sn['t']:>5.2f}) win {win:>3.0f}% 95%CI [{sn['lo']:>7.1f},{sn['hi']:>7.1f}]")



# ------------------------------------------------------------------ spike detector (used by A, B and C)
def hourly_returns(leg):
    ts = sorted(CAN[leg])
    return [(b, (CAN[leg][b][3] / CAN[leg][a][3] - 1) * 1e4) for a, b in zip(ts, ts[1:]) if b - a == HOUR]


sig_leg = {leg: mad_sigma([r for _, r in hourly_returns(leg)]) for leg in "BWRD"}


def detect(leg, K):
    """close-to-close spikes: |r| >= K sigma on a 1h step, classified by whether the next 1-2 bars net-reverse >= 50%."""
    ts = sorted(CAN[leg])
    rets = {b: ((CAN[leg][b][3] / CAN[leg][a][3] - 1) * 1e4, b - a == HOUR) for a, b in zip(ts, ts[1:])}
    found = {"rev1": [], "rev2": [], "across_closure": [], "no_reversal": []}
    for i, t in enumerate(ts):
        if t not in rets or not rets[t][1]:
            continue
        r = rets[t][0]
        if abs(r) < K * sig_leg[leg]:
            continue
        kind, cum, prev = "no_reversal", 0.0, t
        for m, u in enumerate(ts[i + 1: i + 3], 1):
            rr = (CAN[leg][u][3] / CAN[leg][prev][3] - 1) * 1e4
            crosses = (u - prev != HOUR)
            cum += rr
            if -math.copysign(1, r) * cum >= 0.5 * abs(r):
                kind = "across_closure" if crosses else f"rev{m}"
                break
            if crosses:
                break
            prev = u
        found[kind].append((t, r, cum))
    return found


SPIKES = {leg: detect(leg, 8) for leg in "BWRD"}
SPIKE_BARS = {t for leg in "BWRD" for k, v in SPIKES[leg].items() if k != "no_reversal" for (t, r, c) in v}

# ------------------------------------------------------------------ section 0
hdr("0. DATA AND COSTS")
print("candle cache ts:", fmt(cj["ts"]), "| errors:", cj.get("err"))
for leg in "BWRD":
    ts = sorted(CAN[leg])
    print(f"  {NAME[leg]:<7} candles {len(ts):>4}  {fmt(ts[0])} -> {fmt(ts[-1])}  median volume {np.median([CAN[leg][t][4] for t in ts]):,.0f}")
for pair in PAIRS:
    j = joint(pair)
    print(f"  joint {pair}: {len(j)} candles, {fmt(j[0])} -> {fmt(j[-1])}")
j = joint("BW")
gaps = [(a, b) for a, b in zip(j, j[1:]) if b - a > HOUR]


def classify(a, b):
    wa, ha, hb = when(a).weekday(), when(a).hour, when(b).hour
    if wa <= 3 and ha == 22 and hb == 0 and b - a == 2 * HOUR:
        return "daily"
    if wa == 4 and ha == 22 and when(b).weekday() == 0 and hb == 0:
        return "weekend"
    if wa == 3 and ha == 8 and hb == 11:
        return "thu_halt"
    return "holiday"


print(f"\nBW joint-candle gaps > 1h: {len(gaps)}")
print("  by class:", dict(Counter(classify(a, b) for a, b in gaps)))
for a, b in gaps:
    c = classify(a, b)
    if c in ("holiday", "thu_halt"):
        print(f"  {c:<9} last {fmt(a)} -> next {fmt(b)}  ({(b-a)/HOUR:.0f} h)")
print("label hours present for WTI (count over sample):",
      dict(sorted(Counter(when(t).hour for t in CAN['W']).items())))

print(f"\nCOST: fee {FEE:.0f} bps/fill. Two-leg round trip = 2 x (2 x {FEE:.0f} + S):  S=5 -> {COST[5]:.0f} bps,  S=15 -> {COST[15]:.0f} bps of leg notional.")
mean_leg = float(np.mean([CAN['B'][t][3] * 100 for t in CAN['B']]))
print(f"  in $/bbl of spread at the mean Brent leg price {mean_leg:.1f}: S=5 -> {COST[5]/1e4*mean_leg:.3f},  S=15 -> {COST[15]/1e4*mean_leg:.3f}")

bars = json.load(open(ROOT / "data/meta/perp_bars.json"))
BT = {"B": "KXBRENTFUTURE", "W": "KXWTIFUTURE", "R": "KXRBOBFUTURE", "D": "KXDIESELFUTURE"}
print("\nMeasured quoted spread on OPEN 30-min bars (bps of mid); the engine's bar file only holds", len(bars['KXWTIFUTURE']), "bars:",
      fmt(bars['KXWTIFUTURE'][0][0]), "->", fmt(bars['KXWTIFUTURE'][-1][0]))
for leg in "BWRD":
    rows = [r for r in bars[BT[leg]] if r[4] == 1 and r[3] is not None and r[1]]
    sp = np.array([r[3] / r[1] * 1e4 for r in rows])
    print(f"  {NAME[leg]:<7} open bars {len(rows):>3}: median {np.median(sp):>5.1f}  p90 {np.percentile(sp, 90):>5.1f}  max {sp.max():>6.1f} bps")

print("\nFirst valid (open flag 1) 30-min bar after each closure [slot start labels; value = last tick in slot]:")
for leg in "BWRD":
    rows = bars[BT[leg]]
    tr = []
    for p, q in zip(rows, rows[1:]):
        if p[4] == 0 and q[4] == 1:
            tr.append(f"{fmt(q[0])} ({q[3]/q[1]*1e4:.1f} bps)")
    print(f"  {NAME[leg]:<7}", "; ".join(tr) if tr else "none")
tape = json.load(open(ROOT / "data/meta/perp_tape.json"))
print("\nTape (2-min ticks, last 24 h): first tick whose book is tight (<= 30 bps) after a wide (> 100 bps) book:")


def tsp(r):
    return (r[2] - r[1]) / ((r[1] + r[2]) / 2) * 1e4 if r[1] and r[2] else float("nan")


for leg in "BWRD":
    rows = tape[BT[leg]]
    out = []
    for p, q in zip(rows, rows[1:]):
        if tsp(p) > 100 and tsp(q) <= 30:
            out.append(f"{fmt(q[0])[:-1]}:{when(q[0]).second:02d}Z")
    print(f"  {NAME[leg]:<7} {out if out else 'none (book never wide in the 24 h tape)'}")
print("\nCandles labelled 23:00 (the 22-23Z hour) per leg (crude has none = closed; products trade through):")
for leg in "BWRD":
    print(f"  {NAME[leg]:<7} {sum(1 for t in CAN[leg] if when(t).hour == 23)}")


# ------------------------------------------------------------------ section A
hdr("A. REOPEN GAPS (daily crude break, weekend, Thursday halt, holidays)")


def events(pair):
    jt = joint(pair)
    out = []
    for a, b in zip(jt, jt[1:]):
        if b - a > HOUR:
            out.append((classify(a, b), a, b))
    return out


def ok_at(pair, t):
    x, y = PAIRS[pair]
    return t in CAN[x] and t in CAN[y]


def event_rows(pair):
    rows = []
    for cls, a, b in events(pair):
        r = dict(cls=cls, a=a, b=b)
        r["gap_s"] = lvl(pair, b, 0) - lvl(pair, a, 3)
        r["gap"] = rd(pair, a, 3, b, 0)              # C0 -> O1
        r["first"] = rd(pair, b, 0, b, 3)            # O1 -> C1
        r["G"] = rd(pair, a, 3, b, 3)                # C0 -> C1 (signal)
        for h in (1, 2, 4, 8):
            t = b + h * HOUR
            r[f"f{h}"] = rd(pair, b, 3, t, 3) if ok_at(pair, t) else None          # C1 -> C(t)
            r[f"o{h}"] = rd(pair, b, 0, t, 3) if ok_at(pair, t) else None          # O1 -> C(t) ceiling
        rows.append(r)
    return rows


def a_report(pair, excl_pre=frozenset(), tag="", classes=("daily", "weekend", "pooled", "thu_halt", "holiday")):
    ev = [e for e in event_rows(pair) if e["a"] not in excl_pre]
    print(f"\n--- pair {pair} ({PAIRS[pair][0]} - {PAIRS[pair][1]}) {tag}, {len(ev)} gap events ---")
    for cls in classes:
        E = [e for e in ev if e["cls"] in (("daily", "weekend") if cls == "pooled" else (cls,))]
        if not E:
            continue
        print(f"\n[{pair} / {cls}{(' ' + tag) if tag else ''}]  n episodes = {len(E)}   (each a separate night or weekend; windows <= 8 h do not overlap)")
        gs = np.array([e["gap_s"] for e in E]); gb = np.array([e["gap"] for e in E]); G = np.array([e["G"] for e in E])
        fb = np.array([e["first"] for e in E])
        sd_gs = gs.std(ddof=1) if len(E) > 1 else float("nan")
        print(f"  level gap $/bbl (O1 - C0): mean {gs.mean():+.3f} sd {sd_gs:.3f} min {gs.min():+.3f} max {gs.max():+.3f}")
        print(f"  gap bps (C0->O1): mean {gb.mean():+.1f}  mean|.| {np.abs(gb).mean():.1f}  max|.| {np.abs(gb).max():.1f}   "
              f"first-hour bps (O1->C1): mean {fb.mean():+.1f} mean|.| {np.abs(fb).mean():.1f}")
        print(f"  signal G bps (C0->C1): mean|G| {np.abs(G).mean():.1f}  median|G| {np.median(np.abs(G)):.1f}  max|G| {np.abs(G).max():.1f}   "
              f"cost {COST[5]:.0f}/{COST[15]:.0f} bps -> events with |G| >= 58: {(np.abs(G)>=58).sum()} of {len(E)}")
        if cls == "holiday":
            for e in E:
                print(f"    {fmt(e['a'])} -> {fmt(e['b'])}  gap_s {e['gap_s']:+.3f} G {e['G']:+.1f}  f1 {e['f1']}  f4 {e['f4']}")
            continue
        if pair == "BW" and cls != "pooled":
            print("  event list (bps of ret-diff; gap = C0->O1, first = O1->C1, G = C0->C1, f_h = C1->C(+h), blank = no candle yet):")
            for e in E:
                fs = " ".join(f"f{h} {e[f'f{h}']:+7.1f}" if e[f"f{h}"] is not None else f"f{h}     n/a" for h in (1, 2, 4, 8))
                print(f"    pre {fmt(e['a'])}  level gap {e['gap_s']:+6.2f} $/bbl | gap {e['gap']:+7.1f} first {e['first']:+7.1f} G {e['G']:+7.1f} | {fs}")
        gg = np.array([e["gap"] for e in E]); ff = np.array([e["first"] for e in E])
        bb = float((gg * ff).sum() / (gg * gg).sum()); rr_ = ff - bb * gg
        print(f"  first-hour reversion of the reopen print: first (O1->C1) on gap (C0->O1), through origin: beta {bb:+.2f} "
              f"(se {math.sqrt((rr_**2).sum()/(len(gg)-1)/(gg*gg).sum()) if len(gg) > 1 else float('nan'):.2f}), corr {np.corrcoef(gg, ff)[0,1] if len(gg) > 1 else float('nan'):+.2f}, n={len(gg)}")
        print("  forward move from C1 regressed on G (through origin; -1 = full reversion, 0 = nothing, +1 = continuation):")
        for h in (1, 2, 4, 8):
            pts = [(e["G"], e[f"f{h}"]) for e in E if e[f"f{h}"] is not None]
            if len(pts) < 3:
                print(f"    h={h}: n={len(pts)} too few")
                continue
            g = np.array([p[0] for p in pts]); f = np.array([p[1] for p in pts])
            b = float((g * f).sum() / (g * g).sum())
            res = f - b * g
            se = float(math.sqrt((res ** 2).sum() / (len(g) - 1) / (g * g).sum()))
            print(f"    h={h}: n={len(pts)}  beta {b:+.2f} (se {se:.2f})  corr {np.corrcoef(g, f)[0,1]:+.2f}  sd of fwd move {f.std(ddof=1):.1f} bps")
        for theta in (0, 25, 50):
            sel = [e for e in E if abs(e["G"]) >= theta]
            if not sel:
                print(f"  FADE theta={theta}: no events")
                continue
            for h in (1, 2, 4, 8):
                CELLS["A"] += 1
                g = [-math.copysign(1, e["G"]) * e[f"f{h}"] for e in sel if e[f"f{h}"] is not None]
                if g:
                    print("  " + srow(f"FADE theta={theta:>2} H={h}h (n_sel={len(sel)})", g))
        if pair == "BW" and cls in ("daily", "weekend", "pooled") and not tag:
            for h in (1, 4):
                CELLS["A"] += 1
                g = [-math.copysign(1, e["gap"]) * e[f"o{h}"] for e in E if e[f"o{h}"] is not None]
                print("  [ceiling: enter at the reopen print O1, NOT tradeable at hourly resolution] " + srow(f"FADE gap theta=0 H={h}h", g))


a_report("BW")
print("\n##### BW again EXCLUDING events whose pre-gap bar is a K=8 reversing spike (the known 2026-11-24 22:00Z Brent print).")
print("##### This exclusion is NOT in the original pre-declaration: it was added after the first run showed max|G| = 1,080 bps from that one print.")
print("##### Both versions are reported; the pre-declared (all events) run above is the one the verdict rule was written for.")
a_report("BW", excl_pre=SPIKE_BARS, tag="ex-glitch", classes=("daily", "pooled"))
print("\n##### other pairs (product candles exist only from 2026-12-10 16:00Z, so n is small) #####")
for p in ("DR", "CD", "CR"):
    a_report(p)

hdr("A1. THE 2026-12-21 NIGHT: CANDLE REOPEN PRINT vs THE 2-MIN TAPE (the only night with both)")
t_c0 = int(dt.datetime(2026, 12, 21, 22, tzinfo=UTC).timestamp())
t_c1 = t_c0 + 2 * HOUR
for leg in "WB":
    c0, c1 = CAN[leg][t_c0], CAN[leg][t_c1]
    rows = [r for r in tape[BT[leg]] if t_c0 + 3600 - 60 <= r[0] <= t_c0 + 3600 + 600]
    print(f"  {NAME[leg]}: prior close (22:00 label) {c0[3]*100:.2f}; reopen candle (00:00 label) O {c1[0]*100:.2f} H {c1[1]*100:.2f} L {c1[2]*100:.2f} C {c1[3]*100:.2f} vol {c1[4]:,.0f}")
    print("     tape 22:59-23:10Z (bid/ask, $/bbl):", "; ".join(f"{when(r[0]).strftime('%H:%M:%S')} {r[1]*100:.2f}/{r[2]*100:.2f}" for r in rows))
print("  -> if the candle open/low/high sit far outside every tape quote, the first print lasted less than the tape interval (2 min) and could not be traded by a bot on the 2-min tick.")

hdr("A2. COST SENSITIVITY OF THE BW FADE (theta 0, H = 4 h)")
for cls in ("daily", "weekend", "thu_halt"):
    E = [e for e in event_rows("BW") if e["cls"] == cls]
    g = [-math.copysign(1, e["G"]) * e["f4"] for e in E if e["f4"] is not None]
    print(srow(f"BW {cls} S=5  (cost {COST[5]:.0f})", g, COST[5]))
    print(srow(f"BW {cls} S=15 (cost {COST[15]:.0f})", g, COST[15]))

hdr("A3. DESCRIPTIVE: does the crude reopen gap equal the product move during the break hour?")
for crude in ("B", "W"):
    for prod in ("D", "R"):
        xs, ys = [], []
        for cls, a, b in events("BW"):
            if cls != "daily":
                continue
            t23 = a + HOUR           # label 23:00 = the 22-23Z hour, products only
            if t23 in CAN[prod] and a in CAN[prod]:
                xs.append((CAN[prod][t23][3] / CAN[prod][a][3] - 1) * 1e4)
                ys.append((CAN[crude][b][0] / CAN[crude][a][3] - 1) * 1e4)
        if len(xs) >= 3:
            x = np.array(xs); y = np.array(ys)
            beta = float((x * y).sum() / (x * x).sum())
            print(f"  {NAME[crude]} reopen gap vs {NAME[prod]} 22-23Z return: n={len(x)}  corr {np.corrcoef(x, y)[0,1]:+.2f}  beta {beta:+.2f}  "
                  f"sd product {x.std(ddof=1):.1f} bps  sd crude gap {y.std(ddof=1):.1f} bps")
print("  (products trade through the crude break, so a crack 'gap' mixes a real product move with a frozen crude leg; the crude leg cannot be traded until reopen.)")

# ------------------------------------------------------------------ section B
hdr("B. GLITCH SPIKES AND THE ONE-LEG FADE RULE")


for leg in "BWRD":
    hr = hourly_returns(leg)
    print(f"  {NAME[leg]:<7} 1h returns n={len(hr)}  MAD-sigma {sig_leg[leg]:.1f} bps   plain sd {np.std([r for _, r in hr], ddof=1):.1f} bps  max|r| {max(abs(r) for _, r in hr):.0f} bps")

for leg in "BWRD":
    ts = sorted(CAN[leg])
    print(f"\n[{NAME[leg]}] close-to-close spike detector; K x sigma in bps =", {K: round(K * sig_leg[leg]) for K in (4, 6, 8)})
    for K in (4, 6, 8):
        found = detect(leg, K)
        tot = sum(len(v) for v in found.values())
        print(f"  K={K}: |r| >= {K*sig_leg[leg]:.0f} bps: {tot:>3} bars -> reversed next bar {len(found['rev1'])}, within 2 bars {len(found['rev2'])}, "
              f"reversed only across a closure {len(found['across_closure'])}, not reversed {len(found['no_reversal'])}")
        if K == 4:
            for k, v in found.items():
                for t, r, cum in v:
                    print(f"      {k:<15} bar {fmt(t)}  r {r:+8.0f} bps  net next 1-2 bars {cum:+8.0f} bps")
    print("  intra-candle wicks (high or low beyond max/min(open, close)):")
    for K in (4, 6, 8):
        ex = []
        for t in ts:
            o, h, l, c, v = CAN[leg][t]
            w = max((h / max(o, c) - 1) * 1e4, (min(o, c) / l - 1) * 1e4)
            if w >= K * sig_leg[leg]:
                ex.append((t, w, v))
        print(f"    K={K}: wick >= {K*sig_leg[leg]:.0f} bps: {len(ex)} candles" + (("  e.g. " + "; ".join(f"{fmt(t)} {w:.0f}bps vol {v:,.0f}" for t, w, v in ex[:6])) if ex else ""))

# wicks conditioned on 'first candle after a closure' (reopen candle)
print("\nREOPEN-CANDLE WICKS: first candle after any closure (gap > 1h, plus the first candle of the sample if it is a Mon 00:00) vs all other candles")
try:
    from scipy.stats import fisher_exact
except Exception:           # pragma: no cover
    fisher_exact = None
for leg in "BWRD":
    ts = sorted(CAN[leg])
    reopen = {b for a, b in zip(ts, ts[1:]) if b - a > HOUR}
    wk = {t: max((CAN[leg][t][1] / max(CAN[leg][t][0], CAN[leg][t][3]) - 1) * 1e4, (min(CAN[leg][t][0], CAN[leg][t][3]) / CAN[leg][t][2] - 1) * 1e4) for t in ts}
    for K in (4,):
        thr = K * sig_leg[leg]
        a1 = sum(1 for t in reopen if wk[t] >= thr); a0 = len(reopen) - a1
        b1 = sum(1 for t in ts if t not in reopen and wk[t] >= thr); b0 = len(ts) - len(reopen) - b1
        p = fisher_exact([[a1, a0], [b1, b0]], alternative="greater")[1] if fisher_exact else float("nan")
        vr = np.median([CAN[leg][t][4] for t in reopen]) / np.median([CAN[leg][t][4] for t in ts if t not in reopen])
        print(f"  {NAME[leg]:<7} reopen candles {len(reopen):>2}: wick >= {K} sigma ({thr:.0f} bps) in {a1}; other candles {len(ts)-len(reopen)}: {b1}; Fisher one-sided p={p:.4f}; "
              f"median wick reopen {np.median([wk[t] for t in reopen]):.0f} vs other {np.median([wk[t] for t in ts if t not in reopen]):.0f} bps; median volume ratio reopen/other {vr:.1f}")
        print("          reopen wicks >= 4 sigma: " + ("; ".join(f"{fmt(t)} wick {wk[t]:.0f} bps, O->C {(CAN[leg][t][3]/CAN[leg][t][0]-1)*1e4:+.0f} bps, vol {CAN[leg][t][4]:,.0f}" for t in sorted(reopen) if wk[t] >= thr) or "none"))
print("  CAVEAT: a wick is the extreme trade print inside the 23:00-00:00Z hour; the hourly candle cannot say whether it lasted 1 second or 30 minutes, nor whether a taker could have hit it.")

print("\nKnown print: Brent 2026-11-24 22:00Z label and neighbours")
t_k = int(dt.datetime(2026, 11, 24, 22, tzinfo=UTC).timestamp())
tsB = sorted(CAN["B"])
iB = tsB.index(t_k)
for i in range(iB - 2, iB + 3):
    t = tsB[i]
    o, h, l, c, v = CAN["B"][t]
    w = CAN["W"].get(t)
    nxt = tsB[i + 1] if i + 1 < len(tsB) else None
    print(f"  {fmt(t)}  Brent O {o*100:.2f} H {h*100:.2f} L {l*100:.2f} C {c*100:.2f} vol {v:,.0f} | WTI C {(w[3]*100 if w else float('nan')):.2f} | next candle {fmt(nxt) if nxt else None}")
print("  -> if the next candle after the spike bar is >1 h away, the market was closed at the spike close: a fade could not be entered at that close.")


def rule_B(pair, K):
    x, y = PAIRS[pair]
    jt = joint(pair)
    d = []
    for a, b in zip(jt, jt[1:]):
        if b - a == HOUR:
            rx = (CAN[x][b][3] / CAN[x][a][3] - 1) * 1e4
            ry = (CAN[y][b][3] / CAN[y][a][3] - 1) * 1e4
            d.append((b, rx - ry, rx, ry))
    trig = []
    for i, (t, dd, rx, ry) in enumerate(d):
        prior = [q[1] for q in d[max(0, i - 168):i]]
        if len(prior) < 72:
            continue
        sd = mad_sigma(prior)
        if sd <= 0 or abs(dd) < K * sd:
            continue
        big, small = (rx, ry) if abs(rx) >= abs(ry) else (ry, rx)
        if abs(small) > 0.35 * abs(big):
            continue
        trig.append((t, dd, rx, ry, sd))
    eps = []
    last = None
    for t, dd, rx, ry, sd in trig:
        if last is not None and t - last <= 2 * HOUR:
            last = t
            continue
        last = t
        t1, t2 = t + HOUR, t + 2 * HOUR
        tradeable = ok_at(pair, t1)
        g1 = -math.copysign(1, dd) * rd(pair, t, 3, t1, 3) if tradeable else None
        g2 = -math.copysign(1, dd) * rd(pair, t, 3, t2, 3) if (tradeable and ok_at(pair, t2)) else None
        eps.append(dict(t=t, d=dd, rx=rx, ry=ry, sd=sd, tradeable=tradeable, g1=g1, g2=g2))
    return len(trig), eps


for pair in ("BW", "DR", "CD", "CR"):
    print(f"\n--- RULE B on {pair} ({PAIRS[pair][0]} - {PAIRS[pair][1]}); only steps with >= 72 prior steps ---")
    for K in (4, 6, 8):
        ntrig, eps = rule_B(pair, K)
        CELLS["B"] += 1
        tr = [e for e in eps if e["tradeable"]]
        print(f"  K={K}: triggers {ntrig}, independent episodes {len(eps)}, tradeable (market open at t+1h) {len(tr)}, untradeable (closed after the spike) {len(eps)-len(tr)}")
        for e in eps:
            if e["tradeable"]:
                g2 = "n/a" if e["g2"] is None else f"{e['g2']:+.1f}"
                tail = f"gross +1h {e['g1']:+7.1f}  +2h {g2}  net(+1h) {e['g1']-COST[5]:+7.1f}"
            else:
                tail = "UNTRADEABLE"
            print(f"      {fmt(e['t'])}  d {e['d']:+7.1f} bps (sigma_d {e['sd']:.1f})  rX {e['rx']:+7.1f} rY {e['ry']:+7.1f}  {tail}")
        if tr:
            print("    " + srow(f"{pair} K={K} fade 1 bar", [e["g1"] for e in tr]))

print("\nRULE B DIAGNOSTIC (added after the first run showed 0 triggers everywhere; descriptive only, no extra rule):")
for pair in ("BW", "DR", "CD", "CR"):
    x, y = PAIRS[pair]
    jt_ = joint(pair)
    d = []
    for a, b in zip(jt_, jt_[1:]):
        if b - a == HOUR:
            rx = (CAN[x][b][3] / CAN[x][a][3] - 1) * 1e4
            ry = (CAN[y][b][3] / CAN[y][a][3] - 1) * 1e4
            d.append((b, rx - ry, rx, ry))
    zs = []
    for i, (t, dd, rx, ry) in enumerate(d):
        prior = [q[1] for q in d[max(0, i - 168):i]]
        if len(prior) >= 72 and mad_sigma(prior) > 0:
            big, small = (rx, ry) if abs(rx) >= abs(ry) else (ry, rx)
            zs.append((t, dd / mad_sigma(prior), abs(small) <= 0.35 * abs(big)))
    za = np.array([abs(z[1]) for z in zs])
    print(f"  {pair}: eligible steps {len(zs)} (>= 72 prior); sigma_d at the end ~{mad_sigma([q[1] for q in d[-168:]]):.1f} bps; max |d|/sigma_d = {za.max():.1f}; "
          f"steps with |d| >= 4/6/8 sigma_d without the one-leg filter: {(za>=4).sum()}/{(za>=6).sum()}/{(za>=8).sum()}; "
          f"with the filter: {sum(1 for z in zs if abs(z[1])>=4 and z[2])}")
    top = sorted(zs, key=lambda z: -abs(z[1]))[:4]
    print("     largest |d|/sigma_d:", "; ".join(f"{fmt(t)} {z:+.1f} (one-leg {'yes' if o else 'no'})" for t, z, o in top))
    if pair == "BW":
        # one-leg anatomy of the same four steps
        for t, z, o in top:
            rxx = (CAN[x][t][3] / CAN[x][t - HOUR][3] - 1) * 1e4
            ryy = (CAN[y][t][3] / CAN[y][t - HOUR][3] - 1) * 1e4
            print(f"       {fmt(t)}: Brent {rxx:+.0f} bps, WTI {ryy:+.0f} bps")

# ------------------------------------------------------------------ section C
hdr("C. HOUR-OF-DAY / DAY-OF-WEEK STRUCTURE OF THE BRENT-WTI SPREAD (hourly steps)")
jt = joint("BW")
steps = [(b, lvl("BW", b) - lvl("BW", a), rd("BW", a, 3, b, 3)) for a, b in zip(jt, jt[1:]) if b - a == HOUR]
glitch_ts = set()
for leg in ("B", "W"):
    for k, v in SPIKES[leg].items():
        if k != "no_reversal":
            for t, r, cum in v:
                glitch_ts.add(t)
                glitch_ts.add(t + HOUR)
step_ts = {s[0] for s in steps}
print(f"1h steps (candles exactly 1 h apart): {len(steps)}.  Glitch steps excluded (K=8 reversing spikes in Brent/WTI, spike bar and the bar after): "
      f"{sorted(fmt(t) for t in glitch_ts if t in step_ts)}")
S = [s for s in steps if s[0] not in glitch_ts]
ds = np.array([s[1] for s in S]); hrs = np.array([when(s[0]).hour for s in S]); dates = np.array([when(s[0]).date().toordinal() for s in S])
adj = np.array([(S[i][1], S[i + 1][1]) for i in range(len(S) - 1) if S[i + 1][0] - S[i][0] == HOUR])
print(f"steps used: {len(S)};  sd {ds.std(ddof=1):.3f} $/bbl, MAD-sigma {mad_sigma(ds):.3f}")
print(f"lag-1 autocorrelation of hourly spread steps (adjacent steps only): {np.corrcoef(adj[:,0], adj[:,1])[0,1]:+.3f} (n={len(adj)}; 2/sqrt(n) = {2/math.sqrt(len(adj)):.3f})")
rho_slope = float((adj[:, 0] * adj[:, 1]).sum() / (adj[:, 0] ** 2).sum())
print(f"  regression of the next step on this step (through origin): slope {rho_slope:+.3f}; break-even |step| for a 1-bar fade = cost / |slope| = ${COST[5]/1e4*mean_leg/abs(rho_slope):.2f}/bbl "
      f"(largest step in the sample ${np.abs(ds).max():.2f}, sd {ds.std(ddof=1):.3f})")
# robustness: drop the two Tuesday 08:00/09:00 label reversal pairs
drop_ts = set()
for (t, dsv, rdv) in S:
    if abs(dsv) >= 0.5 and when(t).hour in (8, 9):
        drop_ts.add(t)
adj2 = np.array([(S[i][1], S[i + 1][1]) for i in range(len(S) - 1) if S[i + 1][0] - S[i][0] == HOUR and S[i][0] not in drop_ts and S[i + 1][0] not in drop_ts])
print(f"  same without the |step| >= 0.5 steps at labels 08:00/09:00 ({sorted(fmt(t) for t in drop_ts)}): corr {np.corrcoef(adj2[:,0], adj2[:,1])[0,1]:+.3f} (n={len(adj2)}), slope {(adj2[:,0]*adj2[:,1]).sum()/(adj2[:,0]**2).sum():+.3f}")
hours = sorted(set(hrs.tolist()))
tot_ss = float((ds ** 2).sum())
print("\n label hr |  n | mean step | t(mean) |  sd    | MAD-sig | mean|step| | share of sum sq (uniform = %.1f%%)" % (100 / len(hours)))
tab = {}
for h in hours:
    x = ds[hrs == h]
    t = x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))
    tab[h] = dict(n=len(x), mean=x.mean(), t=t, ss=float((x ** 2).sum()))
    print(f"   {h:02d}:00  | {len(x):>2} | {x.mean():+8.3f}  | {t:+6.2f}  | {x.std(ddof=1):6.3f} | {mad_sigma(x):6.3f}  | {np.abs(x).mean():7.3f}    | {100*tab[h]['ss']/tot_ss:5.1f}%")
top3 = sorted(hours, key=lambda h: -tab[h]["ss"])[:3]
print(f"top 3 hours by sum of squares: {[f'{h:02d}:00' for h in top3]} hold {100*sum(tab[h]['ss'] for h in top3)/tot_ss:.1f}% of the variance (uniform expectation {300/len(hours):.1f}%)")
big = [h for h in hours if abs(tab[h]['t']) > 2]
print(f"hours with |t(mean)| > 2: {[f'{h:02d}:00' for h in big]}; expected by chance among {len(hours)} hours: {0.05*len(hours):.1f}; Bonferroni |t| threshold ~ 3.0")


def pstats(vals, h):
    ma = np.array([np.abs(vals[h == k]).mean() for k in hours])
    rms = np.array([math.sqrt((vals[h == k] ** 2).mean()) for k in hours])
    n = np.array([(h == k).sum() for k in hours])
    ok = n >= 10
    return float((ma[ok] / np.abs(vals).mean()).max()), float((n[ok] * (rms[ok] / math.sqrt((vals ** 2).mean()) - 1) ** 2).sum())


obs = pstats(ds, hrs)
cnt = [0, 0]
NP = 5000
udates = np.unique(dates)
idx_by_date = {d: np.where(dates == d)[0] for d in udates}
for _ in range(NP):
    perm = ds.copy()
    for d, idx in idx_by_date.items():
        perm[idx] = ds[RNG.permutation(idx)]
    s = pstats(perm, hrs)
    cnt[0] += s[0] >= obs[0]
    cnt[1] += s[1] >= obs[1]
print(f"permutation test of time-of-day structure of |step| (within-date shuffles, {NP}): max-hour ratio {obs[0]:.2f} p={(cnt[0]+1)/(NP+1):.3f};  "
      f"chi-like stat {obs[1]:.2f} p={(cnt[1]+1)/(NP+1):.3f}")


def pstat_med(vals, h):
    md = np.array([np.median(np.abs(vals[h == k])) for k in hours if (h == k).sum() >= 10])
    return float(md.max() / np.median(np.abs(vals)))


obs3 = pstat_med(ds, hrs)
c3 = 0
for _ in range(NP):
    perm = ds.copy()
    for d, idx in idx_by_date.items():
        perm[idx] = ds[RNG.permutation(idx)]
    c3 += pstat_med(perm, hrs) >= obs3
print(f"ROBUST version (ADDED after seeing that the 09:00 label drives the max-hour ratio): max_h median|step|_h / median|step| = {obs3:.2f}, p={(c3+1)/(NP+1):.3f}")
print(f"  mean|step| per label hour without the |step| >= 0.5 steps at labels 08:00/09:00 -> 09:00 label becomes "
      f"{np.mean([abs(v) for (t, v, _) in S if when(t).hour == 9 and t not in drop_ts]):.3f} (all hours {np.abs(ds).mean():.3f})")
CELLS["C"] += 3

print("\nEIA Wednesday (release Wed 15:30Z falls in the step labelled 16:00):")
wed = sorted({when(s[0]).date() for s in S if when(s[0]).weekday() == 2})
rows = []
for d in wed:
    st = [(when(s[0]).hour, s[1]) for s in S if when(s[0]).date() == d]
    stm = dict(st)
    if 16 in stm and len(st) >= 10:
        others = [abs(v) for h, v in st if h != 16]
        rank = 1 + sum(1 for v in others if v > abs(stm[16]))
        rows.append((d, stm[16], float(np.median(others)), len(st), rank))
        print(f"  {d}: step 16:00 = {stm[16]:+.3f} $/bbl, median |other steps| that day {np.median(others):.3f}, rank of |16:00| among {len(st)} steps = {rank}")
print(f"  n Wednesdays = {len(rows)} (11-25 is Thanksgiving week); mean |16:00 step| {np.mean([abs(r[1]) for r in rows]):.3f} vs mean of those days' median |step| {np.mean([r[2] for r in rows]):.3f}; "
      f"mean rank {np.mean([r[4] for r in rows]):.1f} (uniform expectation {np.mean([(r[3]+1)/2 for r in rows]):.1f})")
a16 = np.array([abs(s[1]) for s in S if when(s[0]).hour == 16 and when(s[0]).weekday() == 2])
b16 = np.array([abs(s[1]) for s in S if when(s[0]).hour == 16 and when(s[0]).weekday() != 2])
print(f"  mean |step| at 16:00 on Wednesdays {a16.mean():.3f} (n={len(a16)}) vs 16:00 on other weekdays {b16.mean():.3f} (n={len(b16)})")

print("\nDay-of-week: spread change between consecutive 22:00-label closes, by weekday of the later close (Mon spans the weekend):")
closes = {when(t).date(): lvl("BW", t) for t in jt if when(t).hour == 22 and t not in SPIKE_BARS}   # the glitch close is dropped
dd_ = sorted(closes)
byw = {}
for a, b in zip(dd_, dd_[1:]):
    if (b - a).days <= 3 and b.weekday() < 5:
        byw.setdefault(b.weekday(), []).append(closes[b] - closes[a])
for w in sorted(byw):
    x = np.array(byw[w])
    t = x.mean() / (x.std(ddof=1) / math.sqrt(len(x))) if len(x) > 1 else float("nan")
    print(f"  {['Mon','Tue','Wed','Thu','Fri'][w]}: n={len(x)} mean {x.mean():+.3f} $/bbl  sd {x.std(ddof=1):.3f}  t {t:+.2f}" + ("  (n < 5: t not meaningful)" if len(x) < 5 else ""))
all_d = np.concatenate([np.array(v) for v in byw.values()])
print(f"  all days: n={len(all_d)}, sd {all_d.std(ddof=1):.3f} $/bbl (vs sqrt(21) x hourly sd = {math.sqrt(21)*ds.std(ddof=1):.3f})")

print("\nHourly step sd by weekday (UTC weekday of the step label):")
wk = np.array([when(s[0]).weekday() for s in S])
for w in range(5):
    x = ds[wk == w]
    print(f"  {['Mon','Tue','Wed','Thu','Fri'][w]}: n={len(x)}  sd {x.std(ddof=1):.3f}  MAD-sigma {mad_sigma(x):.3f}")

print("\nRULE C: fade a 1h step larger than K x (same-hour walk-forward MAD-sigma); hold 1 bar; cost 58 bps")
hist_by_hour = {}
trigs = {2.5: [], 3.0: [], 4.0: []}
for (t, dss, rdb) in sorted(S):
    h = when(t).hour
    prior = hist_by_hour.get(h, [])
    if len(prior) >= 10:
        sg = mad_sigma(prior)
        if sg > 0:
            for K in trigs:
                if abs(dss) >= K * sg:
                    trigs[K].append((t, dss, rdb, sg))
    hist_by_hour.setdefault(h, []).append(dss)
for K, tl in trigs.items():
    CELLS["C"] += 1
    eps = []
    last = None
    for (t, dss, rdb, sg) in tl:
        if last is not None and t - last <= 2 * HOUR:
            last = t
            continue
        last = t
        t1 = t + HOUR
        g1 = -math.copysign(1, rdb) * rd("BW", t, 3, t1, 3) if ok_at("BW", t1) else None
        eps.append((t, dss, rdb, sg, g1))
    tr = [e for e in eps if e[4] is not None]
    mx = max([abs(e[1]) for e in tl], default=float("nan"))
    print(f"  K={K}: triggers {len(tl)}, episodes {len(eps)}, tradeable {len(tr)}, largest triggering step ${mx:.2f}/bbl (cost ${COST[5]/1e4*mean_leg:.2f}/bbl)")
    for e in eps:
        print(f"      {fmt(e[0])} step {e[1]:+.3f} $/bbl ({e[2]:+.0f} bps) sigma_h {e[3]:.3f}  " + ("untradeable" if e[4] is None else f"gross {e[4]:+.1f} net {e[4]-COST[5]:+.1f}"))
    if tr:
        print("    " + srow(f"BW rule C K={K}", [e[4] for e in tr]))
bigs = [(t, d_) for (t, d_, _) in sorted(S) if abs(d_) >= COST[5] / 1e4 * mean_leg]
print(f"\nHourly BW steps (glitch excluded) whose size alone exceeds the primary cost (${COST[5]/1e4*mean_leg:.2f}/bbl): {len(bigs)} of {len(S)}: "
      + "; ".join(f"{fmt(t)} {d_:+.2f}" for t, d_ in bigs))
print("  (a one-bar fade can never earn more than the move it fades, so with a 1-bar hold only such steps could pay)")
print("\nPOST-HOC DIAGNOSTIC (not a test; threshold 0.40 $/bbl = 77% of the cost, chosen as a round number after seeing the table above): every non-glitch 1h step >= 0.40 $/bbl and the following step")
stm = {t: (v, r) for (t, v, r) in sorted(S)}
nbig = 0
for (t, v, r) in sorted(S):
    if abs(v) >= 0.40:
        nbig += 1
        nx = stm.get(t + HOUR)
        legs = f"Brent {(CAN['B'][t][3]/CAN['B'][t-HOUR][3]-1)*1e4:+.0f} / WTI {(CAN['W'][t][3]/CAN['W'][t-HOUR][3]-1)*1e4:+.0f} bps"
        print(f"  {fmt(t)} step {v:+.2f} ({legs}); next step " + (f"{nx[0]:+.2f} -> fade gross {(-math.copysign(1, r) * nx[1]):+.0f} bps, net {(-math.copysign(1, r) * nx[1]) - COST[5]:+.0f}" if nx else "none (market closed)"))
print(f"  {nbig} such steps in {len(S)}; they cluster on only {len({when(t).date() for (t, v, r) in S if abs(v) >= 0.40})} UTC dates")
bg = [(-math.copysign(1, r) * stm[t + HOUR][1]) for (t, v, r) in sorted(S) if abs(v) >= 0.40 and (t + HOUR) in stm]
print("  " + srow("fade every such step, 1 bar (POST-HOC)", bg) + f"   positive net in {sum(1 for g in bg if g - COST[5] > 0)} of {len(bg)}")
bg2 = [-math.copysign(1, r) * stm[t + HOUR][1] for (t, v, r) in sorted(S) if abs(v) >= 0.40 and (t + HOUR) in stm and not (when(t).hour in (8, 9) and when(t).weekday() == 1)]
print("  " + srow("same without the Tue 08:00/09:00-label steps", bg2))

hdr("FOOTER: outcome cells examined (for multiple-comparison reading)")
print(CELLS, "(A: class x theta x H cells incl. ceilings, all four pairs; B: pair x K rules; C: permutation stats + K rules)")
print("POST-HOC ADDITIONS (all disclosed in the output where they appear; none changed a pre-declared rule or threshold):")
print("  1. ex-glitch re-run of section A (the known 11-24 22:00Z print gave max|G| = 1,080 bps); both versions printed.")
print("  2. rule-B diagnostic (max |d|/sigma_d etc.) after the first run showed 0 triggers.")
print("  3. reopen-candle wick table, robust (median) permutation statistic, break-even step size, 0.40 $/bbl big-step list, first-hour reversion regression, A1 tape cross-check.")
print("  4. day-of-week closes drop the glitch close (the first run printed Tue -2.26 / Wed +2.19 $/bbl from that one print).")
