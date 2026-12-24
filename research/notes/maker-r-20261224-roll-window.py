"""MAKER-815: the expiry / roll window of the daily commodity ladders. Read-only research script.

Run from the repo root:  python3 -I research/notes/maker-r-20261224-roll-window.py > research/notes/maker-r-20261224-roll-window.out.txt
Reads only data/snaps (yb/ya/ybs/yas/vol/close/event), data/episodes (recorded prints) and
data/cache/kalshi_series.json.  No network, no Kalshi tool, writes nothing.  Deterministic (fixed seed).

Question (fixed before the first number was printed):
  H: when a daily ladder expires, holders of the expiring rungs ROLL into the next-day ladder (already listed since
  ~10:30Z).  Roll flow is exposure-motivated, so for the first 3 hours after the previous front's close a post-only
  quote one tick inside the touch on the NEW front ladder ('roll' cell) earns >= +0.30 c per contract at the
  next-frame mid, with a zero maker fee.
  Pass bar (pre-declared): roll cell, variant A, group SIX (KXGOLDD KXWTI KXBRENTD KXSILVERD KXNATGASD KXCOPPERD):
  mid markout >= +0.30 c AND event-level 95% bootstrap lower bound > 0 AND >= 10 events AND >= 3 UTC dates.
  Anything else is a rejection.
Cells (per two-sided rung with mid in [0.05, 0.95], by the rung's event at frame k):
  roll   = the event is the series' front (earliest close still open) and frame time is < 3 h after the close of the
           previous front event of that series (the previous event must be present in the data);
  last3h = front event, <= 3 h to its own close, not roll;   mid = front, 3-12 h to close;   far = front, > 12 h;
  second = any event that is not the front (the next-day ladder while today's is still open).
Flow = change in cumulative `vol` over the 30-minute interval (every contract, no tape needed).
TR = sum(flow*|mid(k+1)-mid(k)|) / sum(flow*half-spread)  (the MAKER-810 toxicity ratio).
Passive-fill simulation = the paper broker's rule as in maker810_tr_gate.py / p8-ladder-flow-markout: a post-only 10-lot
quote is filled by recorded prints of the right taker side at or through the limit, each print counts 50%, queue ahead
= 0 when the quote improves the touch by one tick (variant A, needs spread >= 2 ticks) or the displayed size when
joining the touch (variant Q).  Markout per contract at the next frame: mid, and best-bid mark.  Maker fee 0 on every
series used (checked below).
"""
import glob
import gzip
import json
import math
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone

SIX = ("KXGOLDD", "KXWTI", "KXBRENTD", "KXSILVERD", "KXNATGASD", "KXCOPPERD")
AAA = ("KXAAAGASD", "KXDIESELD")
SERIES = SIX + AAA
GROUP = {**{s: "SIX" for s in SIX}, **{s: "AAA/DIESEL" for s in AAA}}
MIN_GAP, MAX_GAP = 1200.0, 2700.0
ROLL_H, LAST_H, MID_H = 3.0, 3.0, 12.0
QTY, PRINT_FRACTION, EPS = 10, 0.5, 1e-9
DRAWS, SEED = 5000, 20261224

frames = []
for p in sorted(glob.glob("data/snaps/*/*.json.gz")):
    with gzip.open(p, "rt") as f:
        d = json.load(f)
    if d.get("ok", True):
        frames.append(d)
frames.sort(key=lambda d: d["ts"])
ts = [d["ts"] for d in frames]
fm = [{m["id"]: m for m in d["markets"] if m.get("series") in SERIES} for d in frames]
ser = json.load(open("data/cache/kalshi_series.json"))["v"]
iso = lambda t: datetime.fromtimestamp(t, timezone.utc)

steps = []
for p in sorted(glob.glob("data/episodes/*/steps.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        for line in f:
            steps.append(json.loads(line))
prints_all = {}
for s in steps:
    for p in s.get("trades") or []:
        prints_all.setdefault((p["t"], p["ts"], p["yp"], p["n"], p["side"]), (p["t"], p["ts"], p["yp"], p["n"], p["side"]))
prints = defaultdict(list)
for t, tsx, yp, n, side in prints_all.values():
    prints["K:" + t].append((tsx, yp, n, side))
for v in prints.values():
    v.sort()

intervals = [k for k in range(len(frames) - 1) if MIN_GAP <= ts[k + 1] - ts[k] <= MAX_GAP]
print("MAKER-815 roll-window measurement (read-only)")
print(f"python {sys.version.split()[0]}; frames {len(frames)} {iso(ts[0]):%Y-%m-%d %H:%MZ} .. {iso(ts[-1]):%Y-%m-%d %H:%MZ}; "
      f"intervals {len(intervals)}; unique prints {len(prints_all)}")
mk = sorted({(s, ser.get(s, {}).get("f"), ser.get(s, {}).get("m")) for s in SERIES})
print("series fee type / multiplier:", mk)
assert all(f == "quadratic" for _, f, _ in mk), "a series with a maker fee is in the set"

# event close table per series, from the data
close_of = {}
for fmk in fm:
    for m in fmk.values():
        close_of[(m["series"], m["event"])] = m["close"]
ev_by_series = defaultdict(list)
for (s, e), c in close_of.items():
    ev_by_series[s].append((c, e))
for s in ev_by_series:
    ev_by_series[s].sort()


def front_and_prev(s, t, present):
    """front = earliest-closing event of series s present at this frame with close > t; prev = latest event of s
    (in the whole data) with close <= t and close >= first frame (so it was observed), or None."""
    evs = sorted((c, e) for (c, e) in ev_by_series[s] if e in present and c > t)
    front = evs[0] if evs else None
    prev = None
    for c, e in ev_by_series[s]:
        if c <= t:
            prev = (c, e)
    return front, prev


def cell_of(s, event, c, t, front, prev):
    if front is None or event != front[1]:
        return "second"
    if prev is not None and prev[0] >= ts[0] and t - prev[0] < ROLL_H * 3600:
        return "roll"
    ttc = (c - t) / 3600.0
    if ttc <= LAST_H:
        return "last3h"
    if ttc <= MID_H:
        return "mid"
    return "far"


# cell label per (frame k, market id)
cell = {}
for k in range(len(frames)):
    t = ts[k]
    present = defaultdict(set)
    for m in fm[k].values():
        present[m["series"]].add(m["event"])
    fp = {s: front_and_prev(s, t, present[s]) for s in SERIES}
    for mid_id, m in fm[k].items():
        f, pv = fp[m["series"]]
        cell[(k, mid_id)] = cell_of(m["series"], m["event"], m["close"], t, f, pv)

CELLS = ("roll", "last3h", "mid", "far", "second")
days = (ts[-1] - ts[0]) / 86400.0

# ---- section 1: flow-complete census by group x cell and by series for the roll cell
F = defaultdict(lambda: [0.0, 0.0, 0.0, 0])          # flow, flow*hs, flow*jump, rung-intervals
Fs = defaultdict(lambda: [0.0, 0.0, 0.0, 0])         # series x cell
Fev = defaultdict(float)                              # (event, cell) flow
for k in intervals:
    a, b = fm[k], fm[k + 1]
    for mid_id, m in a.items():
        n = b.get(mid_id)
        if not n:
            continue
        yb, ya, yb1, ya1 = m.get("yb"), m.get("ya"), n.get("yb"), n.get("ya")
        if None in (yb, ya, yb1, ya1) or ya <= yb or ya1 <= yb1:
            continue
        mid = 0.5 * (yb + ya)
        if not (0.05 <= mid <= 0.95):
            continue
        dv = (n.get("vol") or 0.0) - (m.get("vol") or 0.0)
        if dv <= 0:
            continue
        jump = abs(0.5 * (yb1 + ya1) - mid)
        hs = 0.5 * (ya - yb)
        c = cell[(k, mid_id)]
        for tab, key in ((F, (GROUP[m["series"]], c)), (Fs, (m["series"], c))):
            x = tab[key]
            x[0] += dv
            x[1] += dv * hs
            x[2] += dv * jump
            x[3] += 1
        Fev[(m["event"], c)] += dv

print(f"\n== 1. flow-complete census, whole window {days:.2f} days (flow = contracts from cumulative vol)")
print(f"{'group':<12}{'cell':<8}{'flow':>10}{'share%':>8}{'hs c':>7}{'jump c':>8}{'TR':>7}{'ceil$':>9}{'rung-int':>9}")
for g in ("SIX", "AAA/DIESEL"):
    tot = sum(F[(g, c)][0] for c in CELLS)
    for c in CELLS:
        x = F[(g, c)]
        if x[0] > 0:
            print(f"{g:<12}{c:<8}{x[0]:>10.0f}{100 * x[0] / tot:>8.1f}{100 * x[1] / x[0]:>7.2f}{100 * x[2] / x[0]:>8.2f}"
                  f"{x[2] / x[1]:>7.2f}{x[1]:>9.1f}{x[3]:>9d}")
print("\nroll cell by series (flow, half-spread c, TR, ceiling $ over the window) next to the same series' last3h cell:")
print(f"{'series':<12}{'roll flow':>10}{'hs c':>7}{'TR':>7}{'ceil$':>8}   {'last3h flow':>11}{'hs c':>7}{'TR':>7}{'ceil$':>8}{'roll/last3h flow':>18}")
for s in SERIES:
    r, l = Fs.get((s, "roll")), Fs.get((s, "last3h"))
    if not r or r[0] <= 0:
        print(f"{s:<12}{'-':>10}")
        continue
    lf = l[0] if l else 0.0
    print(f"{s:<12}{r[0]:>10.0f}{100 * r[1] / r[0]:>7.2f}{r[2] / r[1]:>7.2f}{r[1]:>8.1f}   "
          f"{lf:>11.0f}{(100 * l[1] / l[0]) if l and l[0] else float('nan'):>7.2f}{(l[2] / l[1]) if l and l[1] else float('nan'):>7.2f}"
          f"{(l[1] if l else 0):>8.1f}{(r[0] / lf if lf else float('nan')):>18.3f}")

# per event-day roll vs previous-front last3h flow (SIX)
print("\nper (series, roll-event): roll-window flow on the new front vs last3h flow of the previous front (contracts)")
rows = []
for s in SERIES:
    evs = ev_by_series[s]
    for i in range(1, len(evs)):
        c0, e0 = evs[i - 1]
        c1, e1 = evs[i]
        if c0 < ts[0]:
            continue
        rf, lf = Fev.get((e1, "roll"), 0.0), Fev.get((e0, "last3h"), 0.0)
        if rf or lf:
            rows.append((s, e1, rf, lf))
for s, e1, rf, lf in rows:
    print(f"  {e1:<28} roll {rf:>9.0f}   previous front last3h {lf:>9.0f}   ratio {(rf / lf if lf else float('nan')):.3f}")
sr = sum(r[2] for r in rows if r[0] in SIX)
sl = sum(r[3] for r in rows if r[0] in SIX)
ratios = sorted(r[2] / r[3] for r in rows if r[0] in SIX and r[3] > 0)
print(f"  SIX events with a previous-front last3h flow > 0: {len(ratios)}; ratio median {ratios[len(ratios) // 2]:.3f}, max {ratios[-1]:.3f}")
cs = sum(F[("SIX", c)][1] for c in CELLS)
print(f"  SIX flow-spread ceiling per day: all cells ${cs / days:.0f}, roll cell ${F[('SIX', 'roll')][1] / days:.1f} ({100 * F[('SIX', 'roll')][1] / cs:.1f}%), "
      f"last3h cell ${F[('SIX', 'last3h')][1] / days:.0f}")
print(f"  SIX total: roll {sr:.0f} vs previous-front last3h {sl:.0f}: ratio {sr / sl if sl else float('nan'):.3f}; "
      f"events with roll flow > 0: {sum(1 for r in rows if r[0] in SIX and r[2] > 0)} of {sum(1 for r in rows if r[0] in SIX)}")

# ---- section 2: the passive-fill simulation by cell


def eligible_qty(plist, t0, t1, side_q, L):
    tot_ = 0.0
    for tsx, yp, n, side in plist:
        if tsx <= t0 or tsx > t1:
            continue
        ok = (side == "no" and yp <= L + EPS) if side_q == "bid" else (side == "yes" and yp >= L - EPS)
        if ok:
            tot_ += PRINT_FRACTION * n
    return tot_


def simulate(variant):
    recs, nq = [], defaultdict(int)
    for k in intervals:
        t0, t1 = ts[k], ts[k + 1]
        for mid_id, m in sorted(fm[k].items()):
            if m.get("status") not in (None, "active") or m.get("stale"):
                continue
            if not m.get("close") or m["close"] <= t0:
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or ya <= yb:
                continue
            tick = m.get("tick") or 0.01
            nspr = (ya - yb) / tick
            mid0 = 0.5 * (yb + ya)
            if not (0.05 - 1e-9 <= mid0 <= 0.95 + 1e-9):
                continue
            if variant == "A" and nspr < 2 - 1e-6:
                continue
            nm = fm[k + 1].get(mid_id)
            c = cell[(k, mid_id)]
            for side_q in ("bid", "ask"):
                if variant == "A":
                    L = round(yb + tick, 6) if side_q == "bid" else round(ya - tick, 6)
                    ahead = 0.0
                else:
                    L = yb if side_q == "bid" else ya
                    ahead = float((m.get("ybs") if side_q == "bid" else m.get("yas")) or 0.0)
                nq[(variant, c)] += 1
                tot_ = eligible_qty(prints.get(mid_id, []), t0, t1, side_q, L)
                q = math.floor(min(QTY, max(0.0, tot_ - ahead)) + 1e-9)
                if q < 1 or nm is None or nm.get("yb") is None or nm.get("ya") is None:
                    continue
                mid1 = 0.5 * (nm["yb"] + nm["ya"])
                if side_q == "bid":
                    m_mid, m_bid = mid1 - L, nm["yb"] - L
                else:
                    m_mid = L - mid1
                    nbb = nm.get("nb")
                    m_bid = (nbb - (1 - L)) if nbb is not None else (1 - nm["ya"]) - (1 - L)
                recs.append(dict(series=m["series"], group=GROUP[m["series"]], event=m["event"], k=k, q=q, cell=c,
                                 m_mid=m_mid, m_bid=m_bid, date=iso(t0).strftime("%m-%d"),
                                 static=(mid0 - L) if side_q == "bid" else (L - mid0)))
    return recs, nq


def wmean(rs, key):
    q = sum(r["q"] for r in rs)
    return sum(r["q"] * r[key] for r in rs) / q if q else float("nan")


def boot(rs, key, unit, seed):
    cl = defaultdict(list)
    for r in rs:
        cl[unit(r)].append(r)
    keys = sorted(cl)
    if len(keys) < 2:
        return float("nan"), float("nan")
    rnd = random.Random(seed)
    out = []
    for _ in range(DRAWS):
        pick = [cl[keys[rnd.randrange(len(keys))]] for _ in keys]
        num = sum(r["q"] * r[key] for c in pick for r in c)
        den = sum(r["q"] for c in pick for r in c)
        out.append(num / den)
    out.sort()
    return out[int(0.025 * DRAWS)], out[int(0.975 * DRAWS) - 1]


def report(rs, label, nquotes=None):
    if not rs:
        print(f"  {label:<26} fills 0")
        return
    cl = {(r["event"], r["k"]) for r in rs}
    evs = {r["event"] for r in rs}
    dts = {r["date"] for r in rs}
    lo, hi = boot(rs, "m_mid", lambda r: r["event"], SEED)
    lo2, hi2 = boot(rs, "m_mid", lambda r: (r["event"], r["k"]), SEED + 1)
    print(f"  {label:<26} fills {len(rs):>4} contracts {sum(r['q'] for r in rs):>5} clusters {len(cl):>4} events {len(evs):>3} dates {len(dts)}"
          f"  mid {100 * wmean(rs, 'm_mid'):>+7.2f}c event95[{100 * lo:>+6.2f},{100 * hi:>+6.2f}] cluster95[{100 * lo2:>+6.2f},{100 * hi2:>+6.2f}]"
          f"  bid-mark {100 * wmean(rs, 'm_bid'):>+7.2f}c  static {100 * wmean(rs, 'static'):>+5.2f}c")


print("\n== 2. passive-fill markout by cell (cents per contract at the next 30-minute frame; event-level and (event,frame)-cluster bootstrap)")
RES = {}
for variant in ("A", "Q"):
    recs, nq = simulate(variant)
    RES[variant] = recs
    print(f"\nvariant {variant}  ({'one tick inside the touch, queue 0' if variant == 'A' else 'join the touch behind the displayed size'}); quote-sides offered per cell: "
          + ", ".join(f"{c} {nq[(variant, c)]}" for c in CELLS))
    for g in ("SIX", "AAA/DIESEL", "ALL"):
        for c in CELLS:
            rs = [r for r in recs if r["cell"] == c and (g == "ALL" or r["group"] == g)]
            report(rs, f"{g}/{c}")
        print()

print("== 3. pre-declared pass test: SIX, roll cell, variant A")
rs = [r for r in RES["A"] if r["cell"] == "roll" and r["group"] == "SIX"]
if rs:
    lo, hi = boot(rs, "m_mid", lambda r: r["event"], SEED)
    ev = len({r["event"] for r in rs})
    dt_ = len({r["date"] for r in rs})
    mean = 100 * wmean(rs, "m_mid")
    ok = mean >= 0.30 and lo > 0 and ev >= 10 and dt_ >= 3
    print(f"  mid markout {mean:+.2f}c, event-level 95% lower bound {100 * lo:+.2f}c, events {ev}, dates {dt_}")
    print(f"  PASS = {ok}   (needs >= +0.30c, lower bound > 0, >= 10 events, >= 3 dates)")
else:
    print("  no roll-cell fills at all (variant A, SIX): PASS = False")

# ---- section 4: taker cost schedule: what crossing costs by cell (flow-weighted half-spread + fee at the ask)
print("\n== 4. what a TAKER pays by cell: flow-weighted half-spread plus the ceil-rounded taker fee for 100 lots at the ask, cents per contract")


def taker_fee_c(p):
    return math.ceil(0.07 * 100 * p * (1 - p) * 100 - 1e-9) / 100.0   # dollars for 100 lots == cents per contract


T = defaultdict(lambda: [0.0, 0.0, 0.0])
for k in intervals:
    for mid_id, m in fm[k].items():
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or ya <= yb:
            continue
        mid = 0.5 * (yb + ya)
        if not (0.05 <= mid <= 0.95):
            continue
        n = fm[k + 1].get(mid_id)
        if not n:
            continue
        dv = (n.get("vol") or 0.0) - (m.get("vol") or 0.0)
        if dv <= 0:
            continue
        x = T[(GROUP[m["series"]], cell[(k, mid_id)])]
        x[0] += dv
        x[1] += dv * 0.5 * (ya - yb)
        x[2] += dv * taker_fee_c(ya)
print(f"{'group':<12}{'cell':<8}{'half-spread c':>14}{'fee c':>8}{'wall c (hs+fee)':>17}")
for g in ("SIX", "AAA/DIESEL"):
    for c in CELLS:
        x = T[(g, c)]
        if x[0] > 0:
            print(f"{g:<12}{c:<8}{100 * x[1] / x[0]:>14.2f}{x[2] / x[0]:>8.2f}{100 * x[1] / x[0] + x[2] / x[0]:>17.2f}")
