#!/usr/bin/env python3
"""P4 shoulder, low band: independent falsification of 'sell NO on the first 'greater' rung of KXAAAGASD/KXDIESELD
whose YES mid is 3-10c, 0.5-1.25 h before the close'. Written from the raw panel; does not import or copy
scripts/cell.py. Run from the repo root:  PYTHONPATH=. python3 research/notes/p4-shoulder-lowband-falsify-2026-12-28.py

Frames used (stated, as the fund's rules require):
  H = engine.panel.history_frames: HOURLY CLOSING quotes (yb/ya = closing best bid/ask of the hour ending at ts,
      one quote an hour, sizes 0, no depth). Events closing 2026-08-21 .. ~12-19.
  R = engine.panel.frames(fine=False): RECORDED full frames, one per ~30 min, real displayed size. 2026-12-19 on.
  F = engine.panel.frames(fine=True) frames flagged fine=1: RECORDED near-close frames, ~2 min apart, real size,
      only markets within 3 h of close. 2026-12-26 on. Used only in section 4.
  An event is scored from R if R has a frame inside the window, else from H. They are never averaged together.
Definitions: window = 0.5 <= h <= 1.25 hours to the rung's close; the observation is the LAST frame inside it.
  rung = strike type 'greater', both yb and ya quoted, spread <= 5c, YES mid in the band (integer mills, so the band
  edges are exact), taker NO at 1 - yb, held to the print. Fee per contract = ceil_to_cent(0.07*100*p*(1-p))/100 on a
  100-lot (p = the NO price), the engine's convention. One bet per event = the rung with the highest mid in the band.
  Events closing on one UTC day are one day. Outcome = engine.panel.outcomes (YES payout).
"""
import calendar
import collections
import math
import statistics
import time

import scipy.stats as st

from engine import panel

DATA = "data"
SER = ("KXAAAGASD", "KXDIESELD")
TRIED = []          # every cell that is printed with a result goes here


def pr(*a):
    print(*a)


def mills(x):
    return None if x is None else int(round(x * 1000))


def fee_pc(p, lot=100):
    """taker fee per contract on a `lot`, p in dollars (symmetric in p and 1-p)."""
    raw = 0.07 * lot * p * (1.0 - p)
    return (math.ceil(raw * 100.0 - 1e-9) / 100.0) / lot if raw > 0 else 0.0


def fee_total(q, p):
    raw = 0.07 * q * p * (1.0 - p)
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0


def utcday(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def isoweek(ts):
    return time.strftime("%G-W%V", time.gmtime(ts))


# ----------------------------------------------------------------------------------------------- load
OUT = panel.outcomes(DATA)
PRINTS = panel.prints(DATA)
T_H0 = calendar.timegm((2026, 8, 20, 0, 0, 0))
T_R0 = calendar.timegm((2026, 12, 18, 0, 0, 0))
T_END = calendar.timegm((2026, 12, 30, 0, 0, 0))

# EV[event] = {"series","close","H":[frames],"R":[frames],"F":[frames]}; frame = (ts, h, rows)
EV = {}


def rows_of(ms):
    rows = []
    for m in ms:
        if (m.get("strike") or {}).get("type") != "greater":
            continue
        rows.append({"id": m["id"], "fl": (m["strike"] or {}).get("floor"), "yb": mills(m.get("yb")),
                     "ya": mills(m.get("ya")), "ybs": m.get("ybs") or 0.0, "yas": m.get("yas") or 0.0,
                     "volh": m.get("volh"), "vol": m.get("vol")})
    return rows


def scan(frames, tag_fn):
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        ts = fr["ts"]
        per = collections.defaultdict(list)
        for m in fr.get("markets") or []:
            if m.get("series") in SER and m.get("close") and m["close"] > ts:
                per[m["event"]].append(m)
        for ev, ms in per.items():
            close = ms[0]["close"]
            h = (close - ts) / 3600.0
            if not (0.4 <= h <= 1.6):
                continue
            e = EV.setdefault(ev, {"series": ms[0]["series"], "close": close, "H": [], "R": [], "F": []})
            e[tag_fn(fr)].append((ts, h, rows_of(ms)))


scan(panel.history_frames(DATA, start=T_H0, end=T_END), lambda fr: "H")
scan(panel.frames(DATA, start=T_R0, end=T_END, fine=True), lambda fr: "F" if fr.get("fine") else "R")


def primary(e, lo=0.5, hi=1.25):
    """(source, (ts,h,rows)) = last frame in [lo,hi]; R beats H; fine frames are not used here."""
    for src in ("R", "H"):
        fs = [f for f in e[src] if lo <= f[1] <= hi]
        if fs:
            return src, max(fs, key=lambda f: f[0])
    return None, None


def pay_of(rid):
    v = OUT.get(rid)
    if isinstance(v, (list, tuple)) and v and v[0] in (0.0, 1.0):
        return float(v[0])
    return None


def pick(rows, lo_m, hi_m, max_spread=50):
    """The rung of the band with the highest mid (ties: lowest strike), both quotes, spread <= max_spread mills."""
    best = None
    for r in rows:
        if r["yb"] is None or r["ya"] is None or not (0 < r["yb"] < r["ya"] < 1000):
            continue
        if r["ya"] - r["yb"] > max_spread:
            continue
        mid2 = r["yb"] + r["ya"]            # twice the mid, in mills
        if not (2 * lo_m <= mid2 <= 2 * hi_m):
            continue
        key = (mid2, -(r["fl"] or 0))
        if best is None or key > best[0]:
            best = (key, r)
    return None if best is None else best[1]


def nlive(rows):
    return sum(1 for r in rows if r["yb"] is not None and r["ya"] is not None and 0 < r["yb"] < r["ya"] < 1000
               and 20 <= (r["yb"] + r["ya"]) / 2 <= 980)


def spacing(rows):
    fl = sorted(set(r["fl"] for r in rows if r["fl"] is not None))
    gaps = [round(b - a, 4) for a, b in zip(fl, fl[1:]) if b > a]
    return statistics.median(gaps) if gaps else None


def centre(rows):
    """ladder-implied 50% strike: linear interpolation between adjacent two-sided rungs bracketing a 50c mid."""
    pts = sorted((r["fl"], (r["yb"] + r["ya"]) / 2000.0) for r in rows
                 if r["yb"] is not None and r["ya"] is not None and 0 < r["yb"] < r["ya"] < 1000)
    for (f0, p0), (f1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 >= p1 and p0 > p1:
            return f0 + (f1 - f0) * (p0 - 0.5) / (p0 - p1)
    return None


def make_bets(lo_c, hi_c, max_spread=50, lo=0.5, hi=1.25, ev_filter=None):
    bets, unresolved, noprint = [], 0, 0
    for ev, e in EV.items():
        if ev_filter and not ev_filter(ev, e):
            continue
        src, f = primary(e, lo, hi)
        if f is None:
            continue
        ts, h, rows = f
        r = pick(rows, lo_c * 10, hi_c * 10, max_spread)
        if r is None:
            continue
        y = pay_of(r["id"])
        if y is None:
            unresolved += 1
            continue
        no_ask = 1.0 - r["yb"] / 1000.0
        fee = fee_pc(no_ask)
        net = (1.0 - y) - no_ask - fee
        qty = int(math.floor(50.0 / (no_ask + fee)))
        dollars = qty * (1.0 - y) - qty * no_ask - fee_total(qty, no_ask)
        pv = (PRINTS.get(ev) or {}).get("v")
        sp = spacing(rows)
        b = {"ev": ev, "series": e["series"], "close": e["close"], "day": utcday(e["close"]),
             "month": utcday(e["close"])[:7], "src": src, "ts": ts, "h": h, "fl": r["fl"], "yb": r["yb"],
             "ya": r["ya"], "mid_c": (r["yb"] + r["ya"]) / 20.0, "no_ask": no_ask, "fee": fee, "y": y, "net": net,
             "qty": qty, "usd": dollars, "nlive": nlive(rows), "ybs": r["ybs"], "volh": r["volh"],
             "print": pv, "sp": sp, "nrungs": len(rows), "centre": centre(rows), "id": r["id"]}
        bets.append(b)
    bets.sort(key=lambda b: b["close"])
    return bets, unresolved


def stats(bets):
    n = len(bets)
    if n == 0:
        return None
    nets = [b["net"] for b in bets]
    days = collections.defaultdict(list)
    for b in bets:
        days[b["day"]].append(b["net"])
    dm = [sum(v) / len(v) for v in days.values()]

    def tt(x):
        if len(x) < 2:
            return float("nan")
        sd = statistics.stdev(x)
        return statistics.mean(x) / (sd / math.sqrt(len(x))) if sd > 0 else float("inf")
    wins = sum(1 for b in bets if b["y"] == 0.0)
    return {"n": n, "days": len(days), "wins": wins, "losses": n - wins, "mean": statistics.mean(nets),
            "t_ev": tt(nets), "t_day": tt(dm), "mean_day": statistics.mean(dm),
            "usd": statistics.mean(b["usd"] for b in bets), "usd_sum": sum(b["usd"] for b in bets),
            "worst_usd": min(b["usd"] for b in bets), "worst_c": min(nets) * 100, "best_c": max(nets) * 100}


def line(label, bets, count=True):
    s = stats(bets)
    if count:
        TRIED.append(label)
    if s is None:
        pr(f"  {label:<42} n=0")
        return s
    pr(f"  {label:<42} n={s['n']:3d} days={s['days']:3d} W={s['wins']:3d} L={s['losses']:2d} "
       f"mean={s['mean']*100:+6.2f}c mid={statistics.mean(b['mid_c'] for b in bets):4.1f}c t_ev={s['t_ev']:+5.2f} t_day={s['t_day']:+5.2f} "
       f"$/ev@50={s['usd']:+6.2f} worst$={s['worst_usd']:+7.2f}")
    return s


# ===================================================================================== 0. frame inventory
pr("=" * 110)
pr("0. FRAME INVENTORY  (H = hourly CLOSING quotes, sizes 0; R = recorded 30-min frames; F = recorded ~2-min near-close frames)")
cnt = collections.Counter()
for ev, e in EV.items():
    p_src, f = primary(e)
    cnt[p_src or "none"] += 1
pr(f"  events seen in the 0.4-1.6 h look-back: {len(EV)}  | scored from R: {cnt['R']}  from H: {cnt['H']}  no frame in 0.5-1.25 h: {cnt['none']}")
hs = [f[1] for e in EV.values() for f in e["H"]]
rs = [f[1] for e in EV.values() for f in e["R"]]
pr(f"  H frames h range {min(hs):.2f}..{max(hs):.2f}; the last H frame in the window sits at h = "
   f"{sorted(set(round(primary(e)[1][1], 2) for e in EV.values() if primary(e)[0] == 'H'))[:5]}")
pr(f"  R frames in window: mean h of the last-in-window frame = "
   f"{statistics.mean(primary(e)[1][1] for e in EV.values() if primary(e)[0]=='R'):.2f} h (30-min grid)")
first_R = min(f[0] for e in EV.values() for f in e["R"])
pr(f"  first recorded event frame {time.strftime('%Y-%m-%d %H:%M', time.gmtime(first_R))}Z")

# ===================================================================================== 1. the cell, blind
pr("=" * 110)
pr("1. THE 3-10c NO CELL, RE-DERIVED BLIND (KXAAAGASD + KXDIESELD, spread <= 5c, last frame in 0.5-1.25 h)")
B, unres = make_bets(3, 10)
pr(f"  unresolved (rung selected, no outcome yet): {unres}")
s = line("3-10c NO, all", B)
pr(f"  events {s['n']}, close days {s['days']}, wins {s['wins']}, losses {s['losses']}, mean net {s['mean']*100:+.2f}c/contract "
   f"(day-weighted {s['mean_day']*100:+.2f}c), t by event {s['t_ev']:.2f}, t by close day {s['t_day']:.2f}")
pr(f"  per event at the $50 cap: mean {s['usd']:+.2f}$, total {s['usd_sum']:+.2f}$, worst event {s['worst_usd']:+.2f}$ "
   f"({s['worst_c']:+.1f}c/contract), best {s['best_c']:+.1f}c")
pr(f"  mean mid {statistics.mean(b['mid_c'] for b in B):.2f}c, mean NO ask {statistics.mean(b['no_ask'] for b in B)*100:.1f}c, "
   f"mean fee {statistics.mean(b['fee'] for b in B)*100:.2f}c, mean qty at $50 {statistics.mean(b['qty'] for b in B):.1f}")
for ser in SER:
    line(f"  by series {ser}", [b for b in B if b["series"] == ser])
for src in ("H", "R"):
    line(f"  by source {src}", [b for b in B if b["src"] == src])
half = len(B) // 2
line("  first half of events (by close)", B[:half])
line("  second half of events", B[half:])
pr("  the losing events:")
for b in B:
    if b["y"] == 1.0:
        pr(f"    {b['ev']} src {b['src']} h {b['h']:.2f} strike {b['fl']} bid/ask {b['yb']/10:.0f}/{b['ya']/10:.0f}c "
           f"NO ask {b['no_ask']*100:.0f}c print {b['print']} net {b['net']*100:+.1f}c nlive {b['nlive']}")
# stale-quote share: history quote of an hour in which that rung did not trade
hb = [b for b in B if b["src"] == "H"]
pr(f"  history bets whose rung had no trade in the quoted hour (volh == 0): {sum(1 for b in hb if not b['volh'])} of {len(hb)}")
# outcome vs print consistency
bad = [b for b in B if b["print"] is not None and ((b["print"] > b["fl"]) != (b["y"] == 1.0))]
pr(f"  outcome vs print (YES iff print > floor) disagreements on the selected rungs: {len(bad)} of {len(B)}")

# what the bot's own filters would pass (px_cap 0.92, edge_min 0.03, shrink 0.5, from the stock PARAMS)
passing = 0
for b in B:
    mid = b["mid_c"] / 100.0
    edge = (1 - 0.5 * mid) - b["no_ask"] - b["fee"]
    if b["no_ask"] <= 0.92 + 1e-9 and edge >= 0.03:
        passing += 1
pr(f"  STOCK bot filters (px_cap 0.92, edge_min 0.03, shrink 0.5) on these {len(B)} selected rungs: {passing} pass")
for cap in (0.92, 0.95, 0.97):
    pc = sum(1 for b in B if b["no_ask"] <= cap + 1e-9)
    pr(f"    NO ask <= {cap}: {pc} of {len(B)} selected rungs")
pr(f"  NO ask distribution (c): " + str(sorted(collections.Counter(round(b['no_ask'] * 100) for b in B).items())))

line("  selected rung mid < 5c (3-4.5c)", [b for b in B if b["mid_c"] < 5])
line("  selected rung mid >= 5c", [b for b in B if b["mid_c"] >= 5])
MID_NOV = calendar.timegm((2026, 11, 15, 0, 0, 0))
pr(f"  hit rate of YES on the selected rung vs its mean mid: all {sum(1 for b in B if b['y']==1)/len(B)*100:.2f}% vs "
   f"{statistics.mean(b['mid_c'] for b in B):.2f}c; from 11-15: {sum(1 for b in B if b['y']==1 and b['close']>=MID_NOV)/max(1,sum(1 for b in B if b['close']>=MID_NOV))*100:.2f}% vs "
   f"{statistics.mean(b['mid_c'] for b in B if b['close']>=MID_NOV):.2f}c")

# ===================================================================================== 2. the tail
pr("=" * 110)
pr("2. THE TAIL")
n, k = s["n"], s["losses"]
w_c = [b["net"] for b in B if b["y"] == 0.0]
l_c = [-b["net"] for b in B if b["y"] == 1.0]
w_mean = statistics.mean(w_c)
L_obs = statistics.mean(l_c) if l_c else 0.955
cost = statistics.mean(b["no_ask"] + b["fee"] for b in B)
cp95 = st.beta.ppf(0.95, k + 1, n - k) if k < n else 1.0
cp975 = st.beta.ppf(0.975, k + 1, n - k)
pr(f"  n {n}, losses {k}; observed loss rate {k/n*100:.2f}%")
pr(f"  Clopper-Pearson one-sided 95% upper bound on the loss rate: {cp95*100:.2f}%   (two-sided 95%: upper {cp975*100:.2f}%)")
pr(f"  mean win {w_mean*100:+.2f}c/contract, mean loss {-L_obs*100:+.1f}c (observed), -95.0c (PM's figure)")
for lab, L in (("observed loss size", L_obs), ("-95c", 0.95)):
    q_be = w_mean / (w_mean + L)
    post = st.beta.cdf(q_be, 1 + k, 1 + n - k)
    pr(f"  break-even loss rate at win {w_mean*100:.2f}c / loss {L*100:.1f}c ({lab}): {q_be*100:.2f}% "
       f"; P(true loss rate < break-even | Beta({1+k},{1+n-k})) = {post:.3f}")
q_be = w_mean / (w_mean + L_obs)
pr(f"  one loss more in the same {n}: loss rate {(k+1)/n*100:.2f}% -> break-even {q_be*100:.2f}%: "
   f"{'still above' if (k+1)/n < q_be else 'BELOW (edge gone)'}")
pr(f"  posterior mean loss rate {(1+k)/(2+n)*100:.2f}%; 90% credible {st.beta.ppf(0.05,1+k,1+n-k)*100:.2f}%..{st.beta.ppf(0.95,1+k,1+n-k)*100:.2f}%")
qty = statistics.mean(b["qty"] for b in B)
pr(f"  expected $ per event at the $50 cap (mean qty {qty:.1f}, win {w_mean*qty:+.2f}$/win, loss {-L_obs*qty:+.2f}$/loss):")
for q in (0.01, 0.02, 0.04, 0.06):
    ev_usd = qty * ((1 - q) * w_mean - q * L_obs)
    pr(f"    loss rate {q*100:.0f}%: {ev_usd:+.3f}$/event ({ev_usd/50*100:+.2f}% of the stake)")
pr(f"    at the observed {k/n*100:.2f}%: {qty*((1-k/n)*w_mean-(k/n)*L_obs):+.3f}$/event ; at the 95% upper bound {cp95*100:.1f}%: "
   f"{qty*((1-cp95)*w_mean-cp95*L_obs):+.3f}$/event")
pr("  THE SAME TAIL MATH IN THE REGIME THE BOT WOULD TRADE (closes from 11-15; and from 12-01), 3-10c:")
for lab, sub in (("from 11-15", [b for b in B if b["close"] >= MID_NOV]),
                 ("from 12-01", [b for b in B if b["close"] >= calendar.timegm((2026, 12, 1, 0, 0, 0))]),
                 ("density <= 3 (all dates)", [b for b in B if b["nlive"] <= 3])):
    TRIED.append("tail: " + lab)
    n2, k2 = len(sub), sum(1 for b in sub if b["y"] == 1.0)
    w2 = statistics.mean(b["net"] for b in sub if b["y"] == 0.0)
    L2 = statistics.mean(-b["net"] for b in sub if b["y"] == 1.0) if k2 else 0.955
    qbe = w2 / (w2 + L2)
    ub = st.beta.ppf(0.95, k2 + 1, n2 - k2)
    pr(f"    {lab}: n {n2}, losses {k2}, win {w2*100:.2f}c, loss {L2*100:.1f}c, break-even loss rate {qbe*100:.2f}%, observed {k2/n2*100:.2f}%, "
       f"CP95 upper {ub*100:.1f}%, P(edge>0 | Beta({1+k2},{1+n2-k2})) = {st.beta.cdf(qbe, 1+k2, 1+n2-k2):.3f}, "
       f"EV/event at $50 = {qty*((1-k2/n2)*w2-(k2/n2)*L2):+.2f}$ (at the CP95 upper: {qty*((1-ub)*w2-ub*L2):+.2f}$)")
B5_ = [b for b in make_bets(5, 10)[0]]
for lab, sub in (("5-10c all", B5_), ("5-10c from 11-15", [b for b in B5_ if b["close"] >= MID_NOV])):
    TRIED.append("tail: " + lab)
    n2, k2 = len(sub), sum(1 for b in sub if b["y"] == 1.0)
    w2 = statistics.mean(b["net"] for b in sub if b["y"] == 0.0)
    qbe = w2 / (w2 + 0.95)
    ub = st.beta.ppf(0.95, k2 + 1, n2 - k2)
    pr(f"    {lab}: n {n2}, losses {k2}, win {w2*100:.2f}c, break-even loss rate at -95c {qbe*100:.2f}%, CP95 upper on the loss rate {ub*100:.1f}% "
       f"-> EV/event at $50 when the loss rate sits at that upper bound: {qty*((1-ub)*w2-ub*0.95):+.2f}$")
# near misses
pr("  Independent tail observations (selected rungs: distance of the print BELOW the strike, in strike steps of that ladder):")
dist = []
for b in B:
    if b["print"] is None or not b["sp"]:
        continue
    dist.append((b["fl"] - b["print"]) / b["sp"])
pr(f"    bets with a print and a step: {len(dist)} ; print above strike (losses): {sum(1 for d in dist if d < 0)}")
for lo_, hi_ in ((0, 0.25), (0.25, 0.5), (0.5, 1), (1, 2), (2, 3), (3, 5), (5, 1e9)):
    pr(f"    print {lo_}-{hi_ if hi_ < 1e8 else 'inf'} steps below strike: {sum(1 for d in dist if lo_ <= d < hi_)}")
nm = [b for b in B if b["print"] is not None and b["sp"] and 0 <= (b["fl"] - b["print"]) / b["sp"] < 1]
pr(f"    NEAR MISSES (print within 1 step below the strike): {len(nm)}: " +
   ", ".join(f"{b['ev'][-8:]}({b['fl']} vs {b['print']})" for b in nm))
losses_ev = [b for b in B if b["y"] == 1.0]
pr(f"    losses: {len(losses_ev)} -> independent observations of the tail = losses + near misses = {len(losses_ev)+len(nm)}")
pr(f"    their close days: " + ", ".join(sorted(set(b['day'] for b in losses_ev + nm))))
for b in losses_ev:
    e = EV[b["ev"]]
    pv_prev = sorted(((v["close"], v["v"]) for ev_, v in PRINTS.items() if v["series"] == b["series"] and v["close"] < b["close"]))[-1]
    pr(f"    LOSS TRACE {b['ev']}: previous print {pv_prev[1]} ({utcday(pv_prev[0])}), this print {b['print']}, strike {b['fl']}; "
       f"quote volume that hour (volh) {b['volh']}; frames of the event (H hourly closing quotes) with live rungs (floor yb/ya):")
    for ts_, h_, rows_ in sorted(e["H"] + e["R"], key=lambda f: f[0]):
        live_ = sorted((r["fl"], r["yb"], r["ya"]) for r in rows_ if r["yb"] is not None and r["ya"] is not None and 20 <= (r["yb"] + r["ya"]) / 2 <= 980)
        near_ = sorted((r["fl"], r["yb"], r["ya"]) for r in rows_ if r["yb"] is not None and r["ya"] is not None and r["fl"] is not None and abs(r["fl"] - b["fl"]) < 0.0151)
        pr(f"      h {h_:.2f} live {[(a, c / 10, d / 10) for a, c, d in live_]}  rungs within 3 steps of the strike {[(a, c / 10, d / 10) for a, c, d in near_]}")
pr("  Days on which the PRINT ITSELF did not change from the day before (the one loss is such a day):")
for ser in SER:
    q_ = sorted((v["close"], ev_, v["v"]) for ev_, v in PRINTS.items() if v["series"] == ser and v.get("v") is not None)
    same = [(a_[1][-7:], b_[1][-7:], b_[2]) for a_, b_ in zip(q_, q_[1:]) if b_[2] == a_[2] and 0.5 * 86400 < b_[0] - a_[0] < 1.5 * 86400]
    pr(f"    {ser}: {len(q_)} prints, unchanged-vs-previous-day: {len(same)} {same}")
# the whole sample: how often does the print land >= 1 step above the ladder's implied centre, by regime
pr("  All events with a ladder centre (any quote set, not only the cell): print minus ladder-implied 50% strike, in steps")
allc = []
for ev, e in EV.items():
    src, f = primary(e)
    if f is None:
        continue
    pv = (PRINTS.get(ev) or {}).get("v")
    ce = centre(f[2])
    sp = spacing(f[2])
    if pv is None or ce is None or not sp:
        continue
    allc.append((ev, e["close"], (pv - ce) / sp, nlive(f[2])))
for lab, f_ in (("all", lambda x: True), ("since 11-15", lambda x: x[1] >= calendar.timegm((2026, 11, 15, 0, 0, 0)))):
    sub = [x for x in allc if f_(x)]
    if sub:
        d_ = [x[2] for x in sub]
        pr(f"    {lab}: {len(sub)} events; print >= 1 step above centre: {sum(1 for d in d_ if d >= 1)}, >= 2 steps: "
           f"{sum(1 for d in d_ if d >= 2)}, <= -1 step: {sum(1 for d in d_ if d <= -1)}; mean {statistics.mean(d_):+.2f} steps, "
           f"sd {statistics.pstdev(d_):.2f}")
# daily moves of the national average itself from the prints
pr("  day-over-day change of the print itself (the national average), in steps of 0.5c (gas) / 1c (diesel):")
for ser, stp in (("KXAAAGASD", 0.005), ("KXDIESELD", 0.005)):
    ps = sorted(((v["close"], v["v"]) for ev, v in PRINTS.items() if v["series"] == ser and v.get("v") is not None))
    ds = [(b[1] - a[1]) / stp for a, b in zip(ps, ps[1:]) if 0.5 * 86400 < b[0] - a[0] < 1.5 * 86400]
    since = [(b[1] - a[1]) / stp for a, b in zip(ps, ps[1:]) if 0.5 * 86400 < b[0] - a[0] < 1.5 * 86400 and a[0] >= calendar.timegm((2026, 11, 15, 0, 0, 0))]
    pr(f"    {ser}: {len(ds)} day pairs; up >= 1 step {sum(1 for d in ds if d >= 1)}, up >= 2 steps {sum(1 for d in ds if d >= 2)}, "
       f"up >= 4 steps (2c) {sum(1 for d in ds if d >= 4)}; since 11-15: {len(since)} pairs, up >= 1 step {sum(1 for d in since if d >= 1)}, "
       f">= 2 steps {sum(1 for d in since if d >= 2)}, >= 4 steps {sum(1 for d in since if d >= 4)}")

# ===================================================================================== 3. regime
pr("=" * 110)
pr("3. REGIME: calendar month and ladder density (live rungs 2-98c at the entry frame)")


def split(label, bets):
    pr(f" -- {label}")
    for m in sorted(set(b["month"] for b in bets)):
        line(f"  month {m}", [b for b in bets if b["month"] == m])
    line("  density <=1 live rung", [b for b in bets if b["nlive"] <= 1])
    line("  density 2-3", [b for b in bets if 2 <= b["nlive"] <= 3])
    line("  density >=4", [b for b in bets if b["nlive"] >= 4])
    mid_nov = calendar.timegm((2026, 11, 15, 0, 0, 0))
    line("  closes before 11-15", [b for b in bets if b["close"] < mid_nov])
    line("  closes from 11-15", [b for b in bets if b["close"] >= mid_nov])
    line("  closes from 12-01", [b for b in bets if b["close"] >= calendar.timegm((2026, 12, 1, 0, 0, 0))])


split("band 3-10c", B)
B5, un5 = make_bets(5, 10)
pr(f" (5-10c: unresolved {un5})")
line("5-10c all", B5)
split("band 5-10c", B5)
# the old band, same method, for reference
B1025, un1025 = make_bets(10, 25)
pr(" -- reference: band 10-25c, same method")
line("10-25c all", B1025)
line("  10-25c closes before 11-15", [b for b in B1025 if b["close"] < calendar.timegm((2026, 11, 15, 0, 0, 0))])
line("  10-25c closes from 11-15", [b for b in B1025 if b["close"] >= calendar.timegm((2026, 11, 15, 0, 0, 0))])
pr("  density mix of the 3-10c bets: " + str(sorted(collections.Counter(b['nlive'] for b in B).items())) + "  (nlive: count)")
pr("  density mix of the 10-25c bets: " + str(sorted(collections.Counter(b['nlive'] for b in B1025).items())))
pr(" -- the losses by density and month: " + str([(b['ev'][-7:], b['nlive'], b['month']) for b in B if b['y'] == 1.0]))

pr(" -- calibration of the price paid: hits expected if the rung were priced right (sum of YES bid = the YES probability the NO buyer pays for) vs observed, band 3-10c")
for lab, sub in (("closes before 11-15", [b for b in B if b["close"] < MID_NOV]),
                 ("closes from 11-15", [b for b in B if b["close"] >= MID_NOV]),
                 ("closes from 12-01", [b for b in B if b["close"] >= calendar.timegm((2026, 12, 1, 0, 0, 0))])):
    TRIED.append("calibration: " + lab)
    exp_bid = sum(b["yb"] / 1000.0 for b in sub)
    exp_mid = sum(b["mid_c"] / 100.0 for b in sub)
    obs = sum(1 for b in sub if b["y"] == 1.0)
    pr(f"  {lab}: n {len(sub)}, expected YES hits at the bid {exp_bid:.2f}, at the mid {exp_mid:.2f}, observed {obs}; "
       f"Poisson P(X <= {obs} | {exp_bid:.2f}) = {st.poisson.cdf(obs, exp_bid):.4f}; P(X >= {obs} | {exp_bid:.2f}) = {st.poisson.sf(obs-1, exp_bid):.3f}")
# per-day density x months table
pr(" -- mean net by density x (before 11-15 / from 11-15), 3-10c")
for lab, flt in (("<=1", lambda x: x <= 1), ("2-3", lambda x: 2 <= x <= 3), (">=4", lambda x: x >= 4)):
    for per, pf in (("before", lambda c: c < calendar.timegm((2026, 11, 15, 0, 0, 0))), ("from", lambda c: c >= calendar.timegm((2026, 11, 15, 0, 0, 0)))):
        line(f"  density {lab} x {per} 11-15", [b for b in B if flt(b['nlive']) and pf(b['close'])])

# ===================================================================================== 4. recorded books
pr("=" * 110)
pr("4. RECORDED-BOOK CHECK (events closing 12-19 .. 12-28; R slow frames from 12-19, F near-close frames ~2 min from 12-26)")
pr("   `bot-like` = first R frame (30-min grid) of the 0.5-1.25 h window with a 3-10c rung (spread<=5c): the slow-clock bot's first look.")
pr("   fine = F frames in the window with such a rung. qty = min(floor(50/(ask+fee)), floor(0.4*ybs)); ybs = contracts bid for YES = offered as NO.")
rec_events = [(ev, e) for ev, e in EV.items() if e["R"] or e["F"]]
rec_events.sort(key=lambda x: x[1]["close"])
tot_ev = with_rung = with_fine = 0
bought = []
for ev, e in rec_events:
    if e["close"] < calendar.timegm((2026, 12, 19, 0, 0, 0)):
        continue
    tot_ev += 1
    win_R = sorted([f for f in e["R"] if 0.5 <= f[1] <= 1.25], key=lambda f: f[0])
    win_F = sorted([f for f in e["F"] if 0.5 <= f[1] <= 1.25], key=lambda f: f[0])
    qR = [(f, pick(f[2], 30, 100)) for f in win_R]
    qR = [(f, r) for f, r in qR if r]
    qF = [(f, pick(f[2], 30, 100)) for f in win_F]
    qF = [(f, r) for f, r in qF if r]
    any1025 = any(pick(f[2], 100, 250) for f in win_R + win_F)
    nl = [nlive(f[2]) for f in (win_R + win_F)]
    msg = f"  {ev[2:]:<22} frames R {len(win_R):2d} F {len(win_F):3d} | nlive {min(nl) if nl else '-'}..{max(nl) if nl else '-'} | 10-25c rung in any frame: {'yes' if any1025 else 'no '}"
    if qR or qF:
        with_rung += 1
    if qF:
        with_fine += 1
    chosen = qR[0] if qR else (qF[0] if qF else None)
    if chosen:
        f, r = chosen
        no_ask = 1 - r["yb"] / 1000.0
        fee = fee_pc(no_ask)
        q = min(int(50 // (no_ask + fee)), int(math.floor(r["ybs"] * 0.4)))
        y = pay_of(r["id"])
        pnl = None if y is None else q * ((1 - y) - no_ask) - fee_total(q, no_ask)
        msg += (f"\n      first {'R' if qR else 'F'} look {time.strftime('%m-%d %H:%M', time.gmtime(f[0]))}Z h {f[1]:.2f}: strike {r['fl']} "
                f"bid/ask {r['yb']/10:.0f}/{r['ya']/10:.0f}c NO ask {no_ask*100:.0f}c ybs {r['ybs']:.0f} -> qty {q} (cost ${q*(no_ask+fee):.2f}) "
                f"outcome YES={y if y is not None else 'unknown'} pnl {pnl if pnl is None else round(pnl, 2)} "
                f"| print {(PRINTS.get(ev) or {}).get('v')} = strike minus print {((r['fl'] - (PRINTS.get(ev) or {}).get('v', float('nan'))) * 100):+.2f}c")
        if qF:
            asks = [1 - rr['yb'] / 1000.0 for ff, rr in qF]
            msg += (f"\n      fine: {len(qF)} of {len(win_F)} frames qualify; NO ask {min(asks)*100:.0f}-{max(asks)*100:.0f}c; "
                    f"ybs min/median/max {min(rr['ybs'] for ff, rr in qF):.0f}/{statistics.median(rr['ybs'] for ff, rr in qF):.0f}/{max(rr['ybs'] for ff, rr in qF):.0f}; window of availability "
                    f"{time.strftime('%H:%M', time.gmtime(qF[0][0][0]))}-{time.strftime('%H:%M', time.gmtime(qF[-1][0][0]))}Z")
        bought.append((ev, q, q * (no_ask + fee), pnl))
    pr(msg)
pr(f"  events closing 12-19..12-28 with a recorded window: {tot_ev}; with a 3-10c rung (spread<=5c) in some frame: {with_rung}; "
   f"(of which seen in fine frames: {with_fine})")
res = [b for b in bought if b[3] is not None]
pr(f"  $50 at fill_frac 0.4 would have bought: total {sum(b[1] for b in bought)} contracts for ${sum(b[2] for b in bought):.2f} "
   f"over {len(bought)} events; resolved {len(res)}: pnl ${sum(b[3] for b in res):+.2f}")
d12 = calendar.timegm((2026, 12, 17, 0, 0, 0))
b12 = [b for b in B if b["close"] >= d12]
e12 = [ev for ev, e in EV.items() if e["close"] >= d12 and primary(e)[1] is not None]
pr(f"  last 12 days (closes 12-17 .. 12-28, recorded + hourly history, last frame in the window): {len(e12)} events, "
   f"{len(b12)} with a 3-10c rung ({len(b12)/max(1,len(e12))*100:.0f}%), wins {sum(1 for b in b12 if b['y']==0)}, losses {sum(1 for b in b12 if b['y']==1)}, "
   f"mean net {statistics.mean(b['net'] for b in b12)*100:+.2f}c, $/event at $50 {statistics.mean(b['usd'] for b in b12):+.2f}")
# the same 12 days under the old 10-25c band
o_n = sum(1 for ev, e in rec_events if e["close"] >= calendar.timegm((2026, 12, 19, 0, 0, 0)) and
          any(pick(f[2], 100, 250) for f in e["R"] + e["F"] if 0.5 <= f[1] <= 1.25))
pr(f"  same events, any 10-25c rung (spread<=5c) in any window frame: {o_n} of {tot_ev}")

# ===================================================================================== 5. density claim
pr("=" * 110)
pr("5. THE DENSITY CLAIM, BY ISO WEEK OF THE CLOSE (events with a frame in the window; no outcome needed)")
pr("   A = this note's frame (last in 0.5-1.25 h). B = the PM's (frame nearest 1.0 h in 0.4-1.6 h).")


def nearest_one(e):
    for src in ("R", "H"):
        fs = [f for f in e[src] if 0.4 <= f[1] <= 1.6]
        if fs:
            return min(fs, key=lambda f: abs(f[1] - 1.0))
    return None


def has(rows, lo, hi):
    return pick(rows, lo * 10, hi * 10) is not None


for lab, getf in (("A", lambda e: primary(e)[1]), ("B", nearest_one)):
    wk = collections.defaultdict(list)
    for ev, e in EV.items():
        f = getf(e)
        if f is None:
            continue
        rows = f[2]
        wk[isoweek(e["close"])].append((nlive(rows), has(rows, 10, 25), has(rows, 3, 10), has(rows, 3, 25), len(rows), spacing(rows)))
    pr(f" -- frame {lab}")
    pr(f"  {'week':<9}{'events':>7}{'mean live':>10}{'median':>7}{'<=1 live':>9}{'any 10-25c':>11}{'any 3-10c':>10}{'3-25c':>7}{'rungs listed':>13}{'step':>7}")
    for w in sorted(wk):
        L = wk[w]
        n_ = len(L)
        pr(f"  {w:<9}{n_:>7}{statistics.mean(x[0] for x in L):>10.1f}{statistics.median(x[0] for x in L):>7.0f}"
           f"{sum(1 for x in L if x[0] <= 1)/n_*100:>8.0f}%{sum(1 for x in L if x[1])/n_*100:>10.0f}%{sum(1 for x in L if x[2])/n_*100:>9.0f}%"
           f"{sum(1 for x in L if x[3])/n_*100:>6.0f}%{statistics.mean(x[4] for x in L):>13.1f}{statistics.median(x[5] or 0 for x in L):>7.3f}")
    # last 6 weeks pooled and since 11-15
    for lab2, c0 in (("since 11-15", calendar.timegm((2026, 11, 15, 0, 0, 0))), ("since 12-01", calendar.timegm((2026, 12, 1, 0, 0, 0))),
                     ("since 12-19 (recorded)", calendar.timegm((2026, 12, 19, 0, 0, 0)))):
        L = []
        for ev, e in EV.items():
            f = getf(e)
            if f is not None and e["close"] >= c0:
                L.append((nlive(f[2]), has(f[2], 10, 25), has(f[2], 3, 10)))
        if L:
            pr(f"  pooled {lab2}: {len(L)} events, mean live {statistics.mean(x[0] for x in L):.2f}, share with a 10-25c rung "
               f"{sum(1 for x in L if x[1])/len(L)*100:.0f}% ({sum(1 for x in L if x[1])}), with a 3-10c rung {sum(1 for x in L if x[2])/len(L)*100:.0f}% ({sum(1 for x in L if x[2])})")

# float-edge check of the PM's scripts: bands tested with float mids vs exact mills
pr(" -- band-edge check: rungs with mid exactly 10c or 25c (float compare of (yb+ya)/2 in the PM's scripts can drop them)")
miss = tot = 0
for ev, e in EV.items():
    f = primary(e)[1]
    if f is None:
        continue
    for r in f[2]:
        if r["yb"] is None or r["ya"] is None or not (0 < r["yb"] < r["ya"] < 1000) or r["ya"] - r["yb"] > 50:
            continue
        exact_in = 100 <= (r["yb"] + r["ya"]) / 2 <= 250
        yb, ya = r["yb"] / 1000.0, r["ya"] / 1000.0
        flt_in = 0.10 <= (yb + ya) / 2 <= 0.25
        if exact_in:
            tot += 1
        if exact_in != flt_in:
            miss += 1
pr(f"    10-25c rungs on the primary frames: {tot}; classified differently by float compare: {miss}")

pr("=" * 110)
pr("6. HOW MANY SETTLED EVENTS A FORWARD TEST NEEDS (break-even loss rate 3.70% = from-11-15 win 3.70c vs loss 96.3c; one-sided 95% Clopper-Pearson upper bound below it)")
for k_ in (0, 1, 2):
    n_ = k_ + 1
    while st.beta.ppf(0.95, k_ + 1, n_ - k_) >= 0.037:
        n_ += 1
    pr(f"  {k_} losses: n = {n_} events")
d28 = [b for b in B if b["close"] >= calendar.timegm((2026, 12, 1, 0, 0, 0))]
pr(f"  pace since 12-01: {len(d28)} bets in 28 days = {len(d28)/28:.2f} a day -> 80 events take {80/(len(d28)/28):.0f} days")
pr("=" * 110)
pr(f"TRIED (every cell printed with a result in this run, sections 1-3): {len(TRIED)}")
