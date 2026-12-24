"""MAKER-816: who pays the maker - the taker of the CHEAP token (longshot-taker) vs the taker of the dear token.
Read-only research script.  Run from the repo root:
    python3 -I research/notes/maker_816_longshot_taker.py > research/notes/maker_816_longshot_taker.out.txt
Reads only data/snaps (yb/ya/ybs/yas/vol/close/fee), data/episodes (recorded prints) and data/meta/settled.json.
No network, no Kalshi tool, writes nothing.  Deterministic (fixed seed).

Question (fixed BEFORE the first number was printed):
  H: a post-only quote is paid by the taker of the token priced < 0.50 at the fill price ("longshot-taker"),
     not by the taker of the token priced >= 0.50 ("favourite-taker").  A YES ask on a rung with mid < 0.50 is hit by a
     YES buyer of a cheap token; a YES bid on a rung with mid >= 0.50 is hit by a YES seller = a NO buyer of a cheap
     token.  Those two quote-sides (the 'LS' cell) are drift-neutral as a pair (an up-move hurts the ask and helps the
     bid).  The other two quote-sides (YES bid on mid < 0.50, YES ask on mid >= 0.50) are the 'FAV' cell.
  Pass bar (pre-declared, variant A, all non-fee commodity series, mid in [0.05, 0.95], spread >= 2 ticks):
     LS cell mid markout at the next 30-min frame >= +0.30c per contract AND event-level 95% bootstrap lower bound > 0
     AND >= 10 events AND >= 3 UTC dates AND LS minus FAV >= +1.0c.   Anything else is a rejection.
  Secondary (descriptive, no pass bar): by taker-token price band; by hours to close; settlement markout where settled.
Fill rule = the paper broker's, as in maker-r-20261224-roll-window.py / p8-ladder-flow-markout: post-only 10-lot quote one
tick inside the touch (variant A, queue ahead 0) is filled by recorded prints of the right taker side at or through the
limit, each print counts 50% (config maker_print_fraction); variant Q joins the touch behind the displayed size.
Information used at decision time: the book at frame k only (yb, ya, ybs, yas, mid).  Fills use prints in (t_k, t_k+1].
Markout: mid at frame k+1 minus fill price (sign-flipped for an ask) and the best-bid mark.  Maker fee 0 on every series
used (asserted from the snapshot fee flag).  Prints cover only part of the volume, so fills are a floor.
"""
import glob
import gzip
import json
import math
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone

MIN_GAP, MAX_GAP = 1200.0, 2700.0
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


def keep(m):
    return m.get("cat") == "commodities" and (m.get("fee") or [None, None, 0])[2] == 0


fm = [{m["id"]: m for m in d["markets"] if keep(m)} for d in frames]
iso = lambda t: datetime.fromtimestamp(t, timezone.utc)
settled = {k: float(v[0]) for k, v in json.load(open("data/meta/settled.json")).items()}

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
print("MAKER-816 longshot-taker vs favourite-taker (read-only)")
print(f"python {sys.version.split()[0]}; frames {len(frames)} {iso(ts[0]):%Y-%m-%d %H:%MZ} .. {iso(ts[-1]):%Y-%m-%d %H:%MZ}; "
      f"intervals {len(intervals)}; unique prints {len(prints_all)}; settled rungs {len(settled)}")
fees = {tuple(m["fee"]) for f in fm for m in f.values()}
print("fee flags in universe (maker flag must be 0):", sorted(fees))
assert all(x[2] == 0 for x in fees)
print("series in universe:", len({m['series'] for f in fm for m in f.values()}))

BANDS = [(0.05, 0.20, "tok 0.05-0.20"), (0.20, 0.50, "tok 0.20-0.50"), (0.50, 0.80, "tok 0.50-0.80"), (0.80, 0.9501, "tok 0.80-0.95")]


def band_of(pt):
    for lo, hi, n in BANDS:
        if lo - 1e-9 <= pt < hi:
            return n
    return None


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
            htc = (m["close"] - t0) / 3600.0
            for side_q in ("bid", "ask"):
                if variant == "A":
                    L = round(yb + tick, 6) if side_q == "bid" else round(ya - tick, 6)
                    ahead = 0.0
                else:
                    L = yb if side_q == "bid" else ya
                    ahead = float((m.get("ybs") if side_q == "bid" else m.get("yas")) or 0.0)
                pt = (1.0 - L) if side_q == "bid" else L          # price of the token the TAKER buys
                cellname = "LS" if pt < 0.5 - 1e-9 else "FAV"      # decided from the book at frame k only
                bnd = band_of(pt)
                nq[(variant, cellname)] += 1
                nq[(variant, bnd)] += 1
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
                pay = settled.get(mid_id)
                m_set = None if pay is None else ((pay - L) if side_q == "bid" else (L - pay))
                recs.append(dict(series=m["series"], event=m["event"], mid=mid_id, k=k, q=q, cell=cellname, band=bnd, side=side_q,
                                 m_mid=m_mid, m_bid=m_bid, m_set=m_set, date=iso(t0).strftime("%m-%d"), htc=htc,
                                 static=(mid0 - L) if side_q == "bid" else (L - mid0)))
    return recs, nq


def wmean(rs, key):
    rs = [r for r in rs if r[key] is not None]
    q = sum(r["q"] for r in rs)
    return sum(r["q"] * r[key] for r in rs) / q if q else float("nan")


def boot(rs, key, unit, seed):
    rs = [r for r in rs if r[key] is not None]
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
        print(f"  {label:<24} fills 0" + (f" of {nquotes} quote-sides" if nquotes is not None else ""))
        return
    cl = {(r["event"], r["k"]) for r in rs}
    evs = {r["event"] for r in rs}
    dts = {r["date"] for r in rs}
    lo, hi = boot(rs, "m_mid", lambda r: r["event"], SEED)
    lo2, hi2 = boot(rs, "m_mid", lambda r: (r["event"], r["k"]), SEED + 1)
    fr = f" fill-rate {100 * len(rs) / nquotes:.2f}%" if nquotes else ""
    print(f"  {label:<24} fills {len(rs):>4} ctrcts {sum(r['q'] for r in rs):>5} clus {len(cl):>4} ev {len(evs):>3} dates {len(dts)}"
          f"  mid {100 * wmean(rs, 'm_mid'):>+7.2f}c ev95[{100 * lo:>+6.2f},{100 * hi:>+6.2f}] cl95[{100 * lo2:>+6.2f},{100 * hi2:>+6.2f}]"
          f"  bidmk {100 * wmean(rs, 'm_bid'):>+7.2f}c static {100 * wmean(rs, 'static'):>+5.2f}c{fr}")


# ---- section 0: print-flow by taker-token price band, with the taker's settlement return where settled
print("\n== 0. recorded print flow by price of the token the taker bought (all commodity prints; settled rungs only for the return)")
agg = defaultdict(lambda: [0.0, 0.0, 0.0, set(), 0])
ever = set()
for f in fm:
    ever.update(f)
for mid_id, pl in prints.items():
    if mid_id not in ever:
        continue
    pay = settled.get(mid_id)
    for tsx, yp, n, side in pl:
        pt = yp if side == "yes" else 1.0 - yp
        b = band_of(pt) or ("tok <0.05" if pt < 0.05 else "tok >0.95")
        a = agg[b]
        a[0] += n
        a[4] += 1
        if pay is not None:
            ret = (pay - yp) if side == "yes" else ((1.0 - pay) - (1.0 - yp))
            a[1] += n
            a[2] += n * ret
            a[3].add(mid_id.split("-")[0] + "-" + mid_id.split("-")[1])
print(f"  {'band':<16}{'ctrcts':>10}{'prints':>8}{'settled ctrcts':>16}{'taker ret c/ct (before fee)':>30}{'settled events':>16}")
for b in sorted(agg):
    a = agg[b]
    print(f"  {b:<16}{a[0]:>10.0f}{a[4]:>8d}{a[1]:>16.0f}{(100 * a[2] / a[1]) if a[1] else float('nan'):>30.2f}{len(a[3]):>16d}")

# ---- section 1/2: simulation
RES = {}
for variant in ("A", "Q"):
    recs, nq = simulate(variant)
    RES[variant] = recs
    print(f"\n== {1 if variant == 'A' else 2}. variant {variant} "
          f"({'one tick inside the touch, queue 0' if variant == 'A' else 'join the touch behind the displayed size'}); "
          f"quote-sides offered: LS {nq[(variant, 'LS')]}, FAV {nq[(variant, 'FAV')]}")
    for c in ("LS", "FAV"):
        rs = [r for r in recs if r["cell"] == c]
        report(rs, f"{c} (all)", nq[(variant, c)])
        for sd in ("bid", "ask"):
            report([r for r in rs if r["side"] == sd], f"  {c} {sd}")
    print("  by taker-token price band:")
    for lo, hi, n in BANDS:
        report([r for r in recs if r["band"] == n], n, nq[(variant, n)])
    print("  by hours to close at posting:")
    for lo, hi, n in ((0, 3, "<3h"), (3, 12, "3-12h"), (12, 1e9, ">12h")):
        for c in ("LS", "FAV"):
            report([r for r in recs if r["cell"] == c and lo <= r["htc"] < hi], f"{c} {n}")
    print("  settlement markout (rungs in settled.json only; payoff minus fill price for the side held):")
    for c in ("LS", "FAV"):
        rs = [r for r in recs if r["cell"] == c and r["m_set"] is not None]
        if rs:
            lo_, hi_ = boot(rs, "m_set", lambda r: r["event"], SEED + 2)
            print(f"   {c}: fills {len(rs)} ctrcts {sum(r['q'] for r in rs)} events {len({r['event'] for r in rs})} "
                  f"mean {100 * wmean(rs, 'm_set'):+.2f}c ev95[{100 * lo_:+.2f},{100 * hi_:+.2f}]")
        else:
            print(f"   {c}: no settled fills")

print("\n== 3. pre-declared pass test: variant A, LS cell")
A = RES["A"]
ls = [r for r in A if r["cell"] == "LS"]
fav = [r for r in A if r["cell"] == "FAV"]
if ls:
    lo, hi = boot(ls, "m_mid", lambda r: r["event"], SEED)
    ev = len({r["event"] for r in ls})
    dt_ = len({r["date"] for r in ls})
    mean = 100 * wmean(ls, "m_mid")
    diff = mean - 100 * wmean(fav, "m_mid")
    # event-level bootstrap of the LS-FAV difference
    cl = defaultdict(lambda: ([], []))
    for r in ls:
        cl[r["event"]][0].append(r)
    for r in fav:
        cl[r["event"]][1].append(r)
    keys = sorted(cl)
    rnd = random.Random(SEED + 3)
    ds = []
    for _ in range(DRAWS):
        pk = [cl[keys[rnd.randrange(len(keys))]] for _ in keys]
        a_ = [r for c in pk for r in c[0]]
        b_ = [r for c in pk for r in c[1]]
        qa, qb = sum(r["q"] for r in a_), sum(r["q"] for r in b_)
        if qa and qb:
            ds.append(sum(r["q"] * r["m_mid"] for r in a_) / qa - sum(r["q"] * r["m_mid"] for r in b_) / qb)
    ds.sort()
    dlo, dhi = ds[int(0.025 * len(ds))], ds[int(0.975 * len(ds)) - 1]
    ok = mean >= 0.30 and lo > 0 and ev >= 10 and dt_ >= 3 and diff >= 1.0
    print(f"  LS mid markout {mean:+.2f}c, event-level 95% lower bound {100 * lo:+.2f}c, events {ev}, dates {dt_}")
    print(f"  FAV mid markout {100 * wmean(fav, 'm_mid'):+.2f}c; LS minus FAV {diff:+.2f}c, event-level 95% [{100 * dlo:+.2f},{100 * dhi:+.2f}]")
    print(f"  PASS = {ok}   (needs >= +0.30c, lower bound > 0, >= 10 events, >= 3 dates, LS-FAV >= +1.0c)")
else:
    print("  no LS fills: PASS = False")

# ---- section 4: flow-complete ceiling for the LS cell (no tape needed): flow x half-spread by taker-token side of the rung
print("\n== 4. flow-complete (cumulative vol, every contract) LS-vs-FAV split of the flow-spread ceiling and toxicity ratio")
print("   rung-interval is 'LS-priced' when mid < 0.5 (the taker of the cheap side is on that rung's buy-YES flow) -")
print("   volume has no side, so this section can only bucket by rung mid, not by taker side; reported as a ceiling only.")
Fm = defaultdict(lambda: [0.0, 0.0, 0.0, 0])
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
        bk = "mid<0.20" if mid < 0.2 else "0.20-0.50" if mid < 0.5 else "0.50-0.80" if mid < 0.8 else "mid>=0.80"
        x = Fm[bk]
        x[0] += dv
        x[1] += dv * 0.5 * (ya - yb)
        x[2] += dv * abs(0.5 * (yb1 + ya1) - mid)
        x[3] += 1
days = (ts[-1] - ts[0]) / 86400.0
print(f"   window {days:.2f} days")
print(f"   {'rung mid':<12}{'flow':>11}{'hs c':>7}{'TR':>7}{'ceil $/day':>12}{'rung-int':>10}")
for bk in ("mid<0.20", "0.20-0.50", "0.50-0.80", "mid>=0.80"):
    x = Fm[bk]
    if x[0]:
        print(f"   {bk:<12}{x[0]:>11.0f}{100 * x[1] / x[0]:>7.2f}{x[2] / x[1]:>7.2f}{x[1] / days:>12.1f}{x[3]:>10d}")

# ---- section 5: concentration of the settled print-flow return for takers of cheap tokens (token price < 0.50)
print("\n== 5. settled print flow, takers of tokens priced 0.05-0.50 (before fee): per event, contracts and return (c/ct), event-level bootstrap")
ev_ret = defaultdict(lambda: [0.0, 0.0])
ev_all = defaultdict(lambda: [0.0, 0.0])
for mid_id, pl in prints.items():
    pay = settled.get(mid_id)
    if pay is None or mid_id not in ever:
        continue
    ev = mid_id.rsplit("-", 1)[0]
    for tsx, yp, n, side in pl:
        pt = yp if side == "yes" else 1.0 - yp
        ret = (pay - yp) if side == "yes" else ((1.0 - pay) - (1.0 - yp))
        ev_all[ev][0] += n
        ev_all[ev][1] += n * ret
        if 0.05 <= pt < 0.5:
            ev_ret[ev][0] += n
            ev_ret[ev][1] += n * ret
tot = sum(v[0] for v in ev_ret.values())
for ev, v in sorted(ev_ret.items(), key=lambda kv: -kv[1][0]):
    print(f"  {ev:<30} ctrcts {v[0]:>8.0f} ({100 * v[0] / tot:>5.1f}%)  taker return {100 * v[1] / v[0]:>+7.2f}c/ct  dollars {v[1]:>+9.1f}")
keys = sorted(ev_ret)
rnd = random.Random(SEED + 5)
bs = []
for _ in range(DRAWS):
    pk = [ev_ret[keys[rnd.randrange(len(keys))]] for _ in keys]
    bs.append(sum(v[1] for v in pk) / sum(v[0] for v in pk))
bs.sort()
print(f"  pooled {100 * sum(v[1] for v in ev_ret.values()) / tot:+.2f}c/ct over {len(keys)} events; event-level 95% [{100 * bs[int(.025 * DRAWS)]:+.2f},{100 * bs[int(.975 * DRAWS) - 1]:+.2f}]")
print(f"  leave-top-event-out: {100 * (sum(v[1] for v in ev_ret.values()) - max(ev_ret.values(), key=lambda v: v[0])[1]) / (tot - max(v[0] for v in ev_ret.values())):+.2f}c/ct")
