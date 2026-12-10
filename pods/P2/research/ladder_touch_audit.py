"""P2-05 against LESSONS P8-04 mechanism 1 ("the overround was the spread"), read-only on the engine's snaps.

The rule: an overround exists only AT THE TOUCH (sum of YES bids >= 1). P2-05's fair is f_k = micro_k / sum(micro).
For every P2 city ladder (AUS/DEN/LAX, CIO split) in every snap BEFORE the bot's own observation-day cutoff:
  - sum of YES bids, sum of YES asks, sum of plain mids, sum of the bot's microprice mids
  - for every bucket the bot could quote (two-sided, fair 20-70c, spread >= 2c): fair - plain mid (the
    normalisation shift), and how it splits by price level (favourite vs the rest)
Then every P2-05 fill, joined to the last snap at or before it: plain mid, bot fair, shift, booked edge, and the
edge with the shift taken out (edge vs the plain mid). If the booked edge is mostly the shift, the bot is P8-04.
Usage: python3 pods/P2/research/ladder_touch_audit.py
"""
import bisect
import collections
import glob
import gzip
import json
import os
import statistics as st
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)
from strategies.p2_maker import p2_wx_ladder as W  # noqa: E402

P = W.WeatherLadderMaker.PARAMS
SER = {"KXHIGHAUS", "KXHIGHDEN", "KXHIGHLAX"}


def micro(m):
    b = m.get("yb") if (m.get("ybs") or 0) >= P["min_level"] else None
    a = m.get("ya") if (m.get("yas") or 0) >= P["min_level"] else None
    if b is not None and a is not None and (m["ybs"] + m["yas"]) > 0:
        return (b * m["yas"] + a * m["ybs"]) / (m["ybs"] + m["yas"])
    return ((m.get("yb") or 0.0) + (m["ya"] if m.get("ya") is not None else 1.0)) / 2.0


def plain_mid(m):
    return ((m.get("yb") or 0.0) + (m["ya"] if m.get("ya") is not None else 1.0)) / 2.0


snaps = []           # (ts, {market id: (plain mid, fair, yb, ya)})
lad_rows = []        # per ladder-snap
shifts = []          # per quotable bucket: (plain mid, fair - plain mid)
for f in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
    s = json.load(gzip.open(f))
    now = s["ts"]
    lad = collections.defaultdict(list)
    for m in s["markets"]:
        if m.get("cat") == "weather" and m.get("series") in SER and m.get("event"):
            lad[m["event"]].append(m)
    book = {}
    for ev, ms in lad.items():
        if len(ms) < P["min_legs"]:
            continue
        rng = [W.bucket_range(m["strike"]) for m in ms]
        if any(r is None for r in rng):
            continue
        date = W.obs_date(ev[2:])
        close = min(m["close"] for m in ms)
        off = ((int(close // 3600) % 24) - 1) % 24
        cutoff = min(W.day_ts(date) + off * 3600.0, close - 3600.0)
        if date is None or now >= cutoff:
            continue
        mc = [micro(m) for m in ms]
        sm = sum(mc)
        sb = sum(m.get("yb") or 0.0 for m in ms)
        sa = sum(m["ya"] if m.get("ya") is not None else 1.0 for m in ms)
        sp = sum(plain_mid(m) for m in ms)
        lad_rows.append({"ev": ev, "ts": now, "sum_bid": sb, "sum_ask": sa, "sum_mid": sp, "sum_micro": sm,
                         "half_spreads": sum(((m["ya"] if m.get("ya") is not None else 1.0) - (m.get("yb") or 0.0)) / 2
                                             for m in ms)})
        ok = P["sum_ok"][0] <= sm <= P["sum_ok"][1]
        for m, x in zip(ms, mc):
            fair = x / sm if ok else None
            book[m["id"]] = (plain_mid(m), fair, m.get("yb"), m.get("ya"))
            if (ok and m.get("yb") is not None and m.get("ya") is not None and P["band"][0] <= fair <= P["band"][1]
                    and m["ya"] - m["yb"] >= P["min_spread"] - 1e-9):
                shifts.append((plain_mid(m), fair - plain_mid(m)))
    snaps.append((now, book))

print(f"snaps {len(snaps)}  P2 ladder-snaps before the observation-day cutoff: {len(lad_rows)}")
q = lambda xs, p: sorted(xs)[min(len(xs) - 1, int(p * len(xs)))]
for k in ("sum_bid", "sum_mid", "sum_micro", "sum_ask", "half_spreads"):
    xs = [r[k] for r in lad_rows]
    print(f"  {k:12s} p10 {q(xs, .1):.3f}  median {st.median(xs):.3f}  p90 {q(xs, .9):.3f}")
n_clear = sum(r["sum_bid"] >= 1.0 for r in lad_rows)
over = [r["sum_micro"] - 1 for r in lad_rows]
print(f"  sum of YES bids >= 1 in {n_clear}/{len(lad_rows)} ladder-snaps; micro overround > sum of half-spreads in "
      f"{sum(o > r['half_spreads'] for o, r in zip(over, lad_rows))}/{len(lad_rows)}")
by_ev = collections.defaultdict(list)
for r in lad_rows:
    by_ev[r["ev"]].append(r)
print("  per event (median): sum_bid / sum_micro / sum_ask")
for ev in sorted(by_ev):
    rs = by_ev[ev]
    print(f"    {ev[2:]:22s} n={len(rs):2d}  {st.median(r['sum_bid'] for r in rs):.3f} / "
          f"{st.median(r['sum_micro'] for r in rs):.3f} / {st.median(r['sum_ask'] for r in rs):.3f}")

print(f"\nquotable buckets (two-sided, fair 20-70c, spread >= 2c): {len(shifts)} bucket-snaps; fair - plain mid:")
for lo, hi in ((0.15, 0.35), (0.35, 0.50), (0.50, 0.75)):
    xs = [d for pm, d in shifts if lo <= pm < hi]
    if xs:
        print(f"  mid {lo:.2f}-{hi:.2f}: n={len(xs):4d}  mean {100 * st.mean(xs):+.2f}c  median {100 * st.median(xs):+.2f}c")

ts = [t for t, _ in snaps]
print("\nP2-05 fills (joined to the last snap at or before the fill):")
print("  inst                              side q   px    fair  mid   shift  edge_booked  edge_vs_mid")
tot_b = tot_m = tot_q = 0.0
mos = []
for f in sorted(glob.glob(os.path.join(ROOT, "data/fills/*.jsonl"))):
    for line in open(f):
        r = json.loads(line)
        if r.get("bot") != "P2-05" or r.get("side") != "buy":
            continue
        mid_id, tok = r["inst"].rsplit(":", 1)
        i = bisect.bisect_right(ts, r["ts"]) - 1
        if i < 0 or mid_id not in snaps[i][1]:
            print(f"  {r['inst']:34s} no snap"); continue
        pm, fair_s, yb, ya = snaps[i][1][mid_id]
        fair = r["fair"] if tok == "Y" else 1 - r["fair"]   # the fill logs the bucket's YES fair for both sides
        mid_tok = pm if tok == "Y" else 1 - pm
        j = bisect.bisect_left(ts, r["ts"] + 3600)          # first snap >= 60 min after the fill
        mo = mo_f = None
        if j < len(snaps) and mid_id in snaps[j][1]:
            pm2, f2, _, _ = snaps[j][1][mid_id]
            mo = (pm2 if tok == "Y" else 1 - pm2) - r["px"]
            if f2 is not None:
                mo_f = (f2 if tok == "Y" else 1 - f2) - r["px"]
            mos.append((r["qty"], mo, mo_f))
        e_mid = mid_tok - r["px"]
        print(f"  {r['inst'][2:]:34s} {tok:2s}  {r['qty']:3.0f} {r['px']:.2f}  {fair:.3f} {mid_tok:.3f} "
              f"{100 * (fair - mid_tok):+5.1f}c  {100 * r['edge']:+5.1f}c       {100 * e_mid:+5.1f}c"
              + (f"   mo60 mid {100 * mo:+5.1f}c fair {100 * mo_f:+5.1f}c" if mo is not None and mo_f is not None else
                 (f"   mo60 mid {100 * mo:+5.1f}c fair n/a (obs day)" if mo is not None else "   mo60 n/a")))
        tot_b += r["qty"] * r["edge"]; tot_m += r["qty"] * e_mid; tot_q += r["qty"]
if tot_q:
    print(f"  qty-weighted: booked {100 * tot_b / tot_q:+.2f}c/contract, vs plain mid {100 * tot_m / tot_q:+.2f}c/contract "
          f"({tot_q:.0f} contracts)")
if mos:
    qm = sum(q for q, _, _ in mos)
    print(f"  60-min markout (n={len(mos)} fills, {qm:.0f} contracts): vs plain mid "
          f"{100 * sum(q * m for q, m, _ in mos) / qm:+.2f}c/contract", end="")
    mf = [(q, x) for q, _, x in mos if x is not None]
    if mf:
        print(f"; vs normalised fair {100 * sum(q * x for q, x in mf) / sum(q for q, _ in mf):+.2f}c/contract "
              f"({sum(q for q, _ in mf):.0f} contracts)")
    else:
        print()
