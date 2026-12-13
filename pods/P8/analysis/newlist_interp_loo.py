"""P8-05 fair-model check: leave-one-out interpolation on every traded strike of its 8 series (2026-12-13, PM Kenji Albrecht).

Why: the Head of Research (NEWLIST-002, 12-13) found P8-05's linear sibling interpolation missed the 3 inserted
KXAAAGASW-26DEC14 rungs by a median 23c, always high. n = 1 event. This tests the fair model itself on many more
cases: hide each *known* strike (P8-05's own definition: two-sided, spread <= 12c, vol > 0), rebuild its fair from its
nearest known neighbours exactly as targets() does (linear in the strike), and compare with its own mid. A second
column interpolates in probit space (Phi^-1 of P(X > T) linear in T), the natural shape for a CDF ladder.
Read-only on data/snaps. Usage: python3 pods/P8/analysis/newlist_interp_loo.py
"""
import collections, glob, gzip, json, statistics as st
from statistics import NormalDist

SERIES = {"KXNUMSHUTDOWNS", "KXSTOPGAPLEN", "KXAAAGASW", "KXAAAGASM", "KXFED", "KXCPI", "KXPAYROLLS", "KXU3"}
MAX_DAYS, BAND, MAX_SIB, MAX_GAP, MIN_EDGE = 14, (0.06, 0.94), 0.12, 0.25, 0.015
N = NormalDist()


def up_point(m):
    s = m.get("strike") or {}; t = s.get("type")
    if t in ("greater", "greater_or_equal") and s.get("floor") is not None: return float(s["floor"]), 1
    if t in ("less", "less_or_equal") and s.get("cap") is not None: return float(s["cap"]), -1
    return None


def z(p): return N.inv_cdf(min(0.995, max(0.005, p)))


rows_out = []          # (series, market id, true P(X>T), linear fair, probit fair)
for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
    d = json.load(gzip.open(f)); now = d["ts"]; lad = collections.defaultdict(list)
    for m in d["markets"]:
        if m.get("series") not in SERIES or m.get("und"): continue
        t = m.get("exp") or m.get("close")
        if m.get("status") not in (None, "active") or not (t and now < t <= now + MAX_DAYS * 86400): continue
        pt = up_point(m)
        if pt is None: continue
        if m.get("yb") is None or m.get("ya") is None or m["ya"] - m["yb"] > MAX_SIB or not (m.get("vol") or 0) > 0: continue
        mid = (m["yb"] + m["ya"]) / 2
        lad[m["event"]].append((pt[0], mid if pt[1] > 0 else 1 - mid, m["id"], m["series"]))
    for e, known in lad.items():
        known.sort()
        for i in range(1, len(known) - 1):
            (tl, pl, _, _), (t, p, mid_id, ser), (tu, pu, _, _) = known[i - 1], known[i], known[i + 1]
            if not (BAND[0] <= p <= BAND[1]) or pl < pu or pl - pu > MAX_GAP or tu == tl: continue
            w = (t - tl) / (tu - tl)
            lin = pl + (pu - pl) * w
            pro = N.cdf(z(pl) + (z(pu) - z(pl)) * w)
            rows_out.append((ser, mid_id, p, lin, pro))


def summ(label, rs):
    if not rs: print(f"{label:16s} n=0"); return
    el = [r[3] - r[2] for r in rs]; ep = [r[4] - r[2] for r in rs]
    # signed toward 0.5: + means the fair is pulled toward 0.5 (longshot side overpriced by the model)
    tl = [(r[3] - r[2]) * (1 if r[2] < 0.5 else -1) for r in rs]
    tp = [(r[4] - r[2]) * (1 if r[2] < 0.5 else -1) for r in rs]
    big = sum(abs(x) > MIN_EDGE for x in el) / len(el)
    print(f"{label:16s} n={len(rs):5d} mkts={len({r[1] for r in rs}):4d} | linear MAE {st.mean(map(abs, el))*100:5.2f}c "
          f"toward-0.5 {st.mean(tl)*100:+5.2f}c |err|>1.5c {big:4.0%} | probit MAE {st.mean(map(abs, ep))*100:5.2f}c "
          f"toward-0.5 {st.mean(tp)*100:+5.2f}c")


by = collections.defaultdict(list)
for r in rows_out: by[r[0]].append(r)
for s in sorted(by): summ(s, by[s])
summ("ALL", rows_out)
summ("ALL p<0.5", [r for r in rows_out if r[2] < 0.5])
summ("ALL p>=0.5", [r for r in rows_out if r[2] >= 0.5])
