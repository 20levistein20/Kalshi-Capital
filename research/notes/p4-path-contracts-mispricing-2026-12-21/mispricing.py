#!/usr/bin/env python3
"""P4: are the AAA path contracts (MAXM/MINM/MAX/MIN, DIESELMAXY/MINY) mispriced against the terminal ladders?

Measurement only (paper). Reads data/snaps/*/*.json.gz, writes results/ next to this file. Fixed seed.
Run:  python3 mispricing.py            (about 2-4 minutes)

Model (per frame, per product):
  anchor  : the earliest D/W ladder in the frame -> (date d1, level A1 = its 0.5 crossing, rung mids, monotone-fixed)
  terminal: the Dec-31 ladder (gas KXAAAGASM; diesel KXDIESELMON, KXDIESELYE only where MON has no rung) -> median MT
            (probit-linear between the two rungs bracketing 0.5), and a ladder sd (least-squares probit slope)
  walk    : S_0 = A1 + N(0, 0.25c); S_j = S_{j-1} + mu + s*Z_j, j = 1..n, n = days from d1 to Dec 31, a posted AAA
            value once per day, monitored at every one of the n+1 values (exact discrete monitoring, no continuity fudge).
            mu = (MT - A1)/n  (drift implied by the ladder); s = daily sd.
  s       : EIA weekly Monday-to-Monday retail change, root-mean-square over 2019-2026 (gas 7.30c, diesel 10.47c, from
            research/notes/p4-passthrough-calibration-2026-12-21/results/out_*.json 'fit_full'.rw7), divided by sqrt(7).
            Variants: x0.7, x1.0, x1.3 (the three requested), x0.5 and x2.0 (extra), 'L' = ladder-implied sd/sqrt(n)
            (self-consistency test, uses no EIA input), 't4' = x1.0 with Student-t(4) steps scaled to the same sd.
  running extreme: not an input. A rung listed and open has not been crossed, so P(YES) depends only on the future
            path from the current print (the past is a fact, not a random variable). See the note, section 2.
Edges (per contract, taker, held to settlement):
  YES buy: p - ask - fee(ask);  NO buy: (1-p) - na - fee(na), na = 1 - yes_bid. fee = ceil_cent(0.07*100*p*(1-p))/100
  (engine/fees.py taker, lot of 100); '1-lot' fee column uses the 1-contract minimum 1c.
"""
import json, math, os, sys, csv, collections
import numpy as np
from common import *

SEED = 20261221
NP = 200_000
NSTEP = 12
ANCHOR_SD = 0.0025  # level uncertainty of the next-day print read off the D ladder (the D ladder is sharp, sd ~0.25c)
DEC31 = dt.date(2026, 12, 31)

PRODUCTS = {
    "gas": dict(label="AAA gasoline", D="KXAAAGASD", W="KXAAAGASW", term=["KXAAAGASM"],
                paths=["KXAAAGASMAXM", "KXAAAGASMINM", "KXAAAGASMAX", "KXAAAGASMIN"], s_week=0.0730170792),
    "diesel": dict(label="AAA diesel", D="KXDIESELD", W="KXDIESELW", term=["KXDIESELMON", "KXDIESELYE"],
                   paths=["KXDIESELMAXY", "KXDIESELMINY"], s_week=0.1046891972),
}
VARIANTS = ["x0.5", "x0.7", "x1.0", "x1.3", "x2.0", "L", "t4", "R0.7", "R1.0", "R1.3", "RL"]  # R* = ratio variants (below)
SIMV = ["x0.5", "x0.7", "x1.0", "x1.3", "x2.0", "L", "t4"]
RMAP = {"R0.7": "x0.7", "R1.0": "x1.0", "R1.3": "x1.3", "RL": "L"}
MULT = {"x0.5": 0.5, "x0.7": 0.7, "x1.0": 1.0, "x1.3": 1.3, "x2.0": 2.0}


def rows_of(markets, series):
    return [m for m in markets if m["series"] == series]


def anchor_for(markets, prod, prev):
    """(date, level, source) of the earliest D/W ladder with a computable median; else carry prev."""
    best = None
    for series, pri in ((prod["D"], 0), (prod["W"], 1)):
        evs = collections.defaultdict(list)
        for m in rows_of(markets, series):
            evs[m["event"]].append(m)
        for ev, rows in evs.items():
            d = ticker_date(ev)
            ks, ps = ladder_points(rows)
            med = ladder_median(ks, ps, use_probit=False)
            if d is None or med is None:
                continue
            key = (d, pri)
            if best is None or key < best[0]:
                best = (key, d, med, series)
    if best is not None:
        return best[1], best[2], best[3]
    if prev is not None:
        return prev[0], prev[1], "carry"
    return None


def terminal_for(markets, prod):
    """Terminal ladder rungs (strike, P>K) merged across prod['term'] (first series wins per strike). Median and sd."""
    seen = {}
    for series in prod["term"]:
        for m in rows_of(markets, series):
            k, p = strike_of(m), rung_prob(m)
            if k is None or p is None or k in seen:
                continue
            seen[k] = m
    ks, ps = ladder_points(list(seen.values()))
    if len(ks) < 2:
        return None
    med = ladder_median(ks, ps, use_probit=True)
    # sd from probit slope over interior rungs
    xs = [(k, _probit(p)) for k, p in zip(ks, ps) if 0.03 <= p <= 0.97]
    sd = None
    if len(xs) >= 2:
        kx = np.array([a for a, _ in xs]); zx = np.array([b for _, b in xs])
        slope = np.polyfit(kx, zx, 1)[0]
        if slope < 0:
            sd = -1.0 / slope
    return dict(ks=ks, ps=ps, median=med, sd=sd, n_rungs=len(ks))


def ladder_at(ks, ps, K, lo=0.03, hi=0.97):
    """P(S_T > K) from the terminal ladder: exact rung, or probit-linear between the two bracketing rungs.
    None unless every rung used has a mid inside [lo, hi] (floor-tick rungs at 1-2c carry no information) and K is inside the anchors."""
    from statistics import NormalDist
    nd = NormalDist()
    for i, k in enumerate(ks):
        if abs(k - K) < 1e-9:
            return ps[i] if lo <= ps[i] <= hi else None
    for i in range(len(ks) - 1):
        if ks[i] < K < ks[i + 1]:
            p0, p1 = ps[i], ps[i + 1]
            if not (lo <= p0 <= hi and lo <= p1 <= hi):
                return None
            z0, z1 = _probit(p0), _probit(p1)
            w = (K - ks[i]) / (ks[i + 1] - ks[i])
            return nd.cdf(z0 + w * (z1 - z0))
    return None


def _probit(p):
    from statistics import NormalDist
    return NormalDist().inv_cdf(min(max(p, 1e-4), 1 - 1e-4))


def simulate(Z, T4, eps, A1, mu, s, n, t4=False):
    """Return sorted arrays of running max and running min over the n+1 monitored values (common random numbers)."""
    inc = (T4[:, :n] if t4 else Z[:, :n]) * s + mu
    path = np.empty((Z.shape[0], n + 1))
    path[:, 0] = A1 + eps * ANCHOR_SD
    path[:, 1:] = path[:, [0]] + np.cumsum(inc, axis=1)
    return np.sort(path.max(axis=1)), np.sort(path.min(axis=1)), np.sort(path[:, -1])


def p_max_ge(smax, K):  # P(max >= K)
    return 1.0 - np.searchsorted(smax, K, side="left") / len(smax)


def p_min_le(smin, K):  # P(min <= K)
    return np.searchsorted(smin, K, side="right") / len(smin)


def main():
    frames = load_frames()
    print(f"{len(frames)} frames, {utc(frames[0]['ts']):%m-%d %H:%MZ} .. {utc(frames[-1]['ts']):%m-%d %H:%MZ}")
    rng = np.random.default_rng(SEED)
    Z = rng.standard_normal((NP, NSTEP))
    eps = rng.standard_normal(NP)
    T4 = rng.standard_t(4, size=(NP, NSTEP)) / math.sqrt(2.0)  # t(4) has variance 2 -> unit variance
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    cells = []
    frame_log = []
    prev = {"gas": None, "diesel": None}
    for fi, fr in enumerate(frames):
        t = utc(fr["ts"])
        for pk, prod in PRODUCTS.items():
            a = anchor_for(fr["markets"], prod, prev[pk])
            term = terminal_for(fr["markets"], prod)
            if a is None or term is None or term["median"] is None:
                frame_log.append(dict(frame=fi, t=t.isoformat(), prod=pk, status="no_anchor_or_terminal"))
                continue
            prev[pk] = (a[0], a[1])
            d1, A1, asrc = a
            n = (DEC31 - d1).days
            if n < 1:
                frame_log.append(dict(frame=fi, t=t.isoformat(), prod=pk, status="n<1"))
                continue
            MT = term["median"]
            mu = (MT - A1) / n
            s_eia = prod["s_week"] / math.sqrt(7.0)
            sims = {}
            for v in SIMV:
                if v in MULT:
                    s = s_eia * MULT[v]; t4 = False
                elif v == "t4":
                    s = s_eia; t4 = True
                else:  # ladder-implied sd
                    if term["sd"] is None:
                        continue
                    s = term["sd"] / math.sqrt(n); t4 = False
                sims[v] = simulate(Z, T4, eps, A1, mu, s, n, t4)
            frame_log.append(dict(frame=fi, t=t.isoformat(), prod=pk, status="ok", anchor_date=str(d1), anchor_src=asrc,
                                  A1=round(A1, 4), MT=round(MT, 4), mu_c_per_day=round(mu * 100, 3), n=n,
                                  s_eia_c=round(s_eia * 100, 3), ladder_sd_T_c=None if term["sd"] is None else round(term["sd"] * 100, 2)))
            for series in prod["paths"]:
                for m in rows_of(fr["markets"], series):
                    K = strike_of(m)
                    typ = m["strike"]["type"]
                    yb, ya = m.get("yb"), m.get("ya")
                    na = m.get("na") if m.get("na") is not None else (None if yb is None else round(1 - yb, 4))
                    cell = dict(frame=fi, t=t.isoformat(), day=t.strftime("%m-%d"), prod=pk, series=series, K=K, typ=typ,
                                yb=yb, ya=ya, na=na, ybs=m.get("ybs"), yas=m.get("yas"), vol24=m.get("vol24"),
                                oi=m.get("oi"), A1=A1, MT=MT, n=n, d_anchor=(K - A1))
                    for v, (smax, smin, sfin) in sims.items():
                        cell["p_" + v] = float(p_max_ge(smax, K) if typ == "greater" else p_min_le(smin, K))
                        cell["pTsim_" + v] = float(p_max_ge(sfin, K) if typ == "greater" else p_min_le(sfin, K))  # terminal P(S_T>K) / P(S_T<=K)
                    # terminal probability read from the Dec-31 ladder at this strike (probit-linear between two informative rungs)
                    pt = ladder_at(term["ks"], term["ps"], K)
                    if pt is not None:
                        cell["pT_ladder"] = pt if typ == "greater" else 1.0 - pt
                        for rv, sv in RMAP.items():
                            if sv in sims and cell.get("pTsim_" + sv, 0) > 0.002:
                                cell["p_" + rv] = min(1.0, cell["p_" + sv] / cell["pTsim_" + sv] * cell["pT_ladder"])
                    cells.append(cell)
    # ---- edges
    for c in cells:
        for v in VARIANTS:
            p = c.get("p_" + v)
            if p is None:
                continue
            ey = en = None
            if c["ya"] is not None:
                ey = p - c["ya"] - fee_per_contract(c["ya"], 100)
                ey1 = p - c["ya"] - fee_per_contract(c["ya"], 1)
                c["eY1_" + v] = ey1
            if c["na"] is not None:
                en = (1 - p) - c["na"] - fee_per_contract(c["na"], 100)
                c["eN1_" + v] = (1 - p) - c["na"] - fee_per_contract(c["na"], 1)
            c["eY_" + v] = ey
            c["eN_" + v] = en
    json.dump(frame_log, open(os.path.join(HERE, "results", "frame_log.json"), "w"), indent=0)
    cols = sorted({k for c in cells for k in c})
    with open(os.path.join(HERE, "results", "cells.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for c in cells:
            w.writerow(c)
    print("cells", len(cells), "-> results/cells.csv")


if __name__ == "__main__":
    main()
