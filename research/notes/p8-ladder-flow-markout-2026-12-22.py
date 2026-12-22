"""P8 passive-liquidity markout on the six commodity daily ladders (read-only; prints to stdout only).

Run from the repo root:  python3 -I research/notes/p8-ladder-flow-markout-2026-12-22.py
Design is frozen in research/notes/p8-ladder-flow-markout-2026-12-22.md (pre-registration section).
Deterministic: fixed seeds, sorted inputs. Reads only data/. Writes nothing.
"""
import glob
import gzip
import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

ROOT = os.getcwd()
SERIES = ["KXGOLDD", "KXWTI", "KXBRENTD", "KXSILVERD", "KXCOPPERD", "KXNATGASD"]
PERP = {"KXGOLDD": "P:KXGOLDPERP", "KXWTI": "P:KXWTIFUTURE", "KXBRENTD": "P:KXBRENTFUTURE",
        "KXSILVERD": "P:KXSILVERPERP", "KXCOPPERD": "P:KXCOPPERPERP", "KXNATGASD": "P:KXHHGASFUTURE"}
BUCKETS = [">12h", "3-12h", "<3h"]
MAX_GAP = 2700.0
QTY = 10
PRINT_FRACTION = 0.5          # config/fund.json execution.maker_print_fraction
EPS = 1e-9
DRAWS = 20000
ALPHA = 0.05
NCELL = 18
VARIANTS = {   # name: (offset ticks, strictly-through only)
    "A (at or through, offset 1)": (1, False),
    "B (strictly through, offset 1)": (1, True),
    "C (at or through, offset 2)": (2, False),
}


def load_gz(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def bucket(h):
    return ">12h" if h > 12 else ("3-12h" if h >= 3 else "<3h")


# ------------------------------------------------------------------ load
snap_files = sorted(glob.glob("data/snaps/*/*.json.gz"))
frames = [load_gz(p) for p in snap_files]
frames.sort(key=lambda d: d["ts"])
ts_list = [d["ts"] for d in frames]
fmk = []
for d in frames:
    fmk.append({m["id"]: m for m in d["markets"] if m.get("series") in SERIES})

steps = []
for p in sorted(glob.glob("data/episodes/*/steps.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        for line in f:
            steps.append(json.loads(line))
steps.sort(key=lambda s: float(s["ts"]))
step_ts = [float(s["ts"]) for s in steps]
assert step_ts == ts_list, "episode step timestamps differ from snap frame timestamps"

prints_all = {}                # key -> (ticker, ts, yp, n, side, set of listing step indexes)
for k, s in enumerate(steps):
    for p in s.get("trades") or []:
        key = (p["t"], p["ts"], p["yp"], p["n"], p["side"])
        if key not in prints_all:
            prints_all[key] = (p["t"], p["ts"], p["yp"], p["n"], p["side"], set())
        prints_all[key][5].add(k)
prints = defaultdict(list)     # market id 'K:<t>' -> sorted list of (ts, yp, n, side, listing steps)
for key, v in prints_all.items():
    prints["K:" + v[0]].append((v[1], v[2], v[3], v[4], v[5]))
for v in prints.values():
    v.sort(key=lambda x: (x[0], x[1], x[2], x[3]))

settled = {k: float(v[0]) for k, v in json.load(open("data/meta/settled.json")).items()}
ser = json.load(open("data/cache/kalshi_series.json"))["v"]

print("P8 LADDER FLOW MARKOUT - six commodity daily ladders")
print(f"numpy {np.__version__}, python {sys.version.split()[0]}; frames {len(frames)}; "
      f"first {datetime.fromtimestamp(ts_list[0], timezone.utc):%Y-%m-%d %H:%MZ}, "
      f"last {datetime.fromtimestamp(ts_list[-1], timezone.utc):%Y-%m-%d %H:%MZ}")
print("fee table (data/cache/kalshi_series.json):", {s: ser.get(s) for s in SERIES})
print(f"settled.json: {len(settled)} rungs; of the six series: "
      f"{sorted(k for k in settled if k.split('-')[0][2:] in SERIES)}")
intervals = [k for k in range(len(frames) - 1) if ts_list[k + 1] - ts_list[k] <= MAX_GAP]
print(f"intervals (gap <= {MAX_GAP:.0f}s): {len(intervals)} of {len(frames) - 1}")
n_six = sum(len(v) for t, v in prints.items() if t[2:].split('-')[0] in SERIES)
print(f"unique prints, all series {len(prints_all)}; six series {n_six}; "
      f"listed in an earlier step than their window end (ts > own step ts): "
      f"{sum(1 for v in prints_all.values() if v[1] > step_ts[min(v[5])])}")
for s in SERIES:
    print(f"  prints {s}: {sum(len(v) for t, v in prints.items() if t[2:].split('-')[0] == s)}")

# ------------------------------------------------------------------ perp moves
def perp_mid(frame, pid):
    q = (frame.get("perps") or {}).get(pid)
    if not q or not q.get("open") or q.get("bid") is None or q.get("ask") is None:
        return None
    return 0.5 * (q["bid"] + q["ask"])


move = {}                      # (series, k) -> signed log move or None (perp closed/missing)
thr = {}
for s in SERIES:
    vals = []
    for k in intervals:
        a, b = perp_mid(frames[k], PERP[s]), perp_mid(frames[k + 1], PERP[s])
        if a and b:
            move[(s, k)] = math.log(b / a)
            vals.append(abs(move[(s, k)]))
        else:
            move[(s, k)] = None
    thr[s] = float(np.quantile(vals, 2.0 / 3.0)) if vals else float("nan")
    print(f"perp {PERP[s][2:]:<14} valid intervals {len(vals):>3}/{len(intervals)}; "
          f"|ln move| 2/3-quantile (moving threshold) = {100 * thr[s]:.4f}%; "
          f"median {100 * float(np.median(vals)):.4f}%; max {100 * max(vals):.4f}%")


def regime(s, k):
    m = move[(s, k)]
    if m is None:
        return "perp closed"
    return "moving" if abs(m) >= thr[s] - 1e-15 else "flat"


# ------------------------------------------------------------------ simulation
def eligible_qty(plist, ts0, ts1, side_q, L, strict, only_step=None):
    tot = 0.0
    for ts, yp, n, side, listed in plist:
        if ts <= ts0 or ts > ts1:
            continue
        if only_step is not None and only_step not in listed:
            continue
        if side_q == "bid":                      # taker sold YES: side 'no', yes-price at or below our bid
            ok = side == "no" and (yp < L - EPS if strict else yp <= L + EPS)
        else:                                    # taker bought YES: side 'yes', yes-price at or above our ask
            ok = side == "yes" and (yp > L + EPS if strict else yp >= L - EPS)
        if ok:
            tot += PRINT_FRACTION * n
    return tot


def marks(nm, mid_id, side_q, L):
    """(M_mid, M_bid, M_settle) in dollars per contract, None where unavailable."""
    pay = settled.get(mid_id)
    m_settle = None if pay is None else ((pay - L) if side_q == "bid" else (L - pay))
    if nm is None:                               # rung gone at the next frame
        if pay is None:
            return None, None, m_settle
        v = m_settle
        return v, v, m_settle
    yb, ya, nb, last = nm.get("yb"), nm.get("ya"), nm.get("nb"), nm.get("last")
    m_mid = None
    if yb is not None and ya is not None:
        mid1 = 0.5 * (yb + ya)
        m_mid = (mid1 - L) if side_q == "bid" else (L - mid1)
    if side_q == "bid":                          # long YES at L, marked at the best YES bid
        b = yb if (yb is not None and yb > 0) else (0.9 * last if last is not None else None)
        m_bid = None if b is None else b - L
    else:                                        # short YES at L = long NO at 1-L, marked at the best NO bid
        nbb = nb if (nb is not None and nb > 0) else (1.0 - ya if (ya is not None and ya < 1) else None)
        if nbb is None and last is not None:
            nbb = 0.9 * (1.0 - last)
        m_bid = None if nbb is None else nbb - (1.0 - L)
    return m_mid, m_bid, m_settle


def simulate(offset, strict):
    recs, nq = [], defaultdict(int)
    for k in intervals:
        f, nxt = frames[k], frames[k + 1]
        t0, t1 = ts_list[k], ts_list[k + 1]
        for mid_id, m in sorted(fmk[k].items()):
            s = m["series"]
            if m.get("status") not in (None, "active") or m.get("stale"):
                continue
            if not m.get("close") or m["close"] <= t0:
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None:
                continue
            tick = m.get("tick") or 0.01
            spread_ticks = (ya - yb) / tick
            if spread_ticks < (offset + 1) - 1e-6:        # offset 1: >= 2 ticks; offset 2: >= 3 ticks
                continue
            mid0 = 0.5 * (yb + ya)
            if not (0.05 - 1e-9 <= mid0 <= 0.95 + 1e-9):
                continue
            h = (m["close"] - t0) / 3600.0
            bk = bucket(h)
            nm = fmk[k + 1].get(mid_id)
            for side_q in ("bid", "ask"):
                L = round(yb + offset * tick, 6) if side_q == "bid" else round(ya - offset * tick, 6)
                nq[(s, bk)] += 1
                tot = eligible_qty(prints.get(mid_id, []), t0, t1, side_q, L, strict)
                q = math.floor(min(QTY, tot) + 1e-9)
                if q < 1:
                    continue
                tot_v = eligible_qty(prints.get(mid_id, []), t0, t1, side_q, L, strict, only_step=k + 1)
                q_v = math.floor(min(QTY, tot_v) + 1e-9)
                m_mid, m_bid, m_set = marks(nm, mid_id, side_q, L)
                static = (mid0 - L) if side_q == "bid" else (L - mid0)
                recs.append(dict(series=s, bucket=bk, k=k, event=m["event"], mid=mid_id, side=side_q, L=L,
                                 q=q, q_visible=q_v, m_mid=m_mid, m_bid=m_bid, m_set=m_set, static=static,
                                 regime=regime(s, k), date=datetime.fromtimestamp(t0, timezone.utc).date().isoformat(),
                                 spread=spread_ticks))
    return recs, nq


# ------------------------------------------------------------------ statistics
def boot(recs, key, seed, lo_hi):
    """Contract-weighted mean of recs[key] (marked only) with cluster-bootstrap percentile CIs.
    Returns dict(mean, n_fills, n_contracts, n_clusters, cis={label: (lo, hi)}) in cents."""
    rr = [r for r in recs if r[key] is not None]
    if not rr:
        return None
    cl = {}
    for r in rr:
        c = cl.setdefault((r["event"], r["k"]), [0.0, 0.0])
        c[0] += r["q"] * r[key]
        c[1] += r["q"]
    num = np.array([v[0] for v in cl.values()])
    den = np.array([v[1] for v in cl.values()])
    mean = num.sum() / den.sum()
    rng = np.random.default_rng(seed)
    C = len(num)
    ests = []
    left = DRAWS
    while left > 0:
        b = min(2000, left)
        idx = rng.integers(0, C, size=(b, C))
        ests.append(num[idx].sum(1) / den[idx].sum(1))
        left -= b
    ests = np.concatenate(ests)
    cis = {lab: (100 * float(np.percentile(ests, lo)), 100 * float(np.percentile(ests, hi))) for lab, (lo, hi) in lo_hi.items()}
    return dict(mean=100 * mean, n_fills=len(rr), n_contracts=int(sum(r["q"] for r in rr)), n_clusters=C, cis=cis)


LOHI = {"raw": (2.5, 97.5), "adj": (100 * ALPHA / NCELL / 2, 100 - 100 * ALPHA / NCELL / 2)}


def fmt(b, lab="raw"):
    if b is None:
        return "      n/a"
    lo, hi = b["cis"][lab]
    return f"{b['mean']:+7.2f} [{lo:+7.2f},{hi:+7.2f}]"


def describe(recs):
    ev = {r["event"] for r in recs}
    dt = {r["date"] for r in recs}
    cl = {(r["event"], r["k"]) for r in recs}
    return len(recs), int(sum(r["q"] for r in recs)), len(cl), len(ev), len(dt)


survivors = []
for vi, (vname, (off, strict)) in enumerate(VARIANTS.items()):
    recs, nq = simulate(off, strict)
    print("\n" + "=" * 150)
    print(f"VARIANT {vname}: quote-sides posted {sum(nq.values())}; fills {len(recs)}; contracts {int(sum(r['q'] for r in recs))}")
    lost = [r for r in recs if r["q_visible"] < 1]
    print(f"  diagnostic (not a variant): fills whose prints were all listed only in the step BEFORE their window end "
          f"(ts > own step ts; engine/replay.py would drop them): {len(lost)} of {len(recs)} fills, "
          f"{int(sum(r['q'] for r in lost))} of {int(sum(r['q'] for r in recs))} contracts; "
          f"contracts if only replay-visible prints counted: {int(sum(r['q_visible'] for r in recs))}")
    print(f"  mean spread (ticks) of filled quotes {np.mean([r['spread'] for r in recs]) if recs else float('nan'):.2f}; "
          f"filled quotes at spread exactly 2 ticks (bid and ask quote the same price): "
          f"{sum(1 for r in recs if abs(r['spread'] - 2) < 1e-6)}")
    print("-" * 150)
    hdr = (f"{'series':<10}{'hours':<7}{'quotes':>7}{'fills':>6}{'ctrcts':>7}{'clust':>6}{'events':>7}{'dates':>6}"
           f"{'static':>8} | {'M_mid c/ctr [raw95 CI]':<27}{'adj99.7 CI':<19}| {'M_bid [raw95 CI]':<27}{'adj99.7 CI':<19}| "
           f"{'unmk':>5} | settled n/ctrcts/mean")
    print(hdr)
    cell_rows = []
    for si, s in enumerate(SERIES):
        for bi, bk in enumerate(BUCKETS):
            cell = [r for r in recs if r["series"] == s and r["bucket"] == bk]
            nqc = nq.get((s, bk), 0)
            if not cell:
                print(f"{s:<10}{bk:<7}{nqc:>7}{0:>6}{0:>7}{0:>6}{0:>7}{0:>6}   (no fills)")
                cell_rows.append((s, bk, None, None, 0))
                continue
            nf, nc, ncl, nev, ndt = describe(cell)
            seed = 1000 * (vi + 1) + 10 * si + bi
            b_mid = boot(cell, "m_mid", seed, LOHI)
            b_bid = boot(cell, "m_bid", seed + 5, LOHI)
            stat = 100 * sum(r["q"] * r["static"] for r in cell) / sum(r["q"] for r in cell)
            unm = sum(1 for r in cell if r["m_mid"] is None)
            st = [r for r in cell if r["m_set"] is not None]
            stxt = (f"{len(st)}/{int(sum(r['q'] for r in st))}/"
                    f"{100 * sum(r['q'] * r['m_set'] for r in st) / sum(r['q'] for r in st):+.2f}") if st else "0"
            def cols(b):
                if b is None:
                    return f"{'n/a':<27}{'n/a':<19}"
                return f"{fmt(b, 'raw'):<27}[{b['cis']['adj'][0]:+7.2f},{b['cis']['adj'][1]:+7.2f}]  "
            print(f"{s:<10}{bk:<7}{nqc:>7}{nf:>6}{nc:>7}{ncl:>6}{nev:>7}{ndt:>6}{stat:>+8.2f} | "
                  f"{cols(b_mid)}| {cols(b_bid)}| {unm:>5} | {stxt}")
            cell_rows.append((s, bk, b_mid, b_bid, ncl))
    # survival test (pre-registered): adjusted lower bound of M_mid > 0; bankable also needs M_bid adjusted lower > 0
    print("-" * 150)
    passed_mid = [(s, bk, b, bb, ncl) for s, bk, b, bb, ncl in cell_rows if b and b["cis"]["adj"][0] > 0]
    passed_bid = [(s, bk, b, bb, ncl) for s, bk, b, bb, ncl in passed_mid if bb and bb["cis"]["adj"][0] > 0]
    raw_mid = [(s, bk) for s, bk, b, bb, ncl in cell_rows if b and b["cis"]["raw"][0] > 0]
    raw_bid = [(s, bk) for s, bk, b, bb, ncl in cell_rows if bb and bb["cis"]["raw"][0] > 0]
    print(f"  cells with fills: {sum(1 for r in cell_rows if r[2])} of 18")
    print(f"  raw-95% lower bound on M_mid > 0: {raw_mid}")
    print(f"  raw-95% lower bound on M_bid > 0: {raw_bid}")
    print(f"  ADJUSTED (99.72%) lower bound on M_mid > 0: {[(s, bk, ncl) for s, bk, b, bb, ncl in passed_mid]}")
    print(f"  ADJUSTED lower bound on both M_mid and M_bid > 0 (bankable): {[(s, bk, ncl) for s, bk, b, bb, ncl in passed_bid]}")
    if vname.startswith("A"):
        survivors = [(s, bk, ncl) for s, bk, b, bb, ncl in passed_mid]

    # pooled descriptive rows (not part of the 18-cell test), raw CI only
    print("\n  descriptive pooled rows (raw CI only; not part of the 18-cell test)")
    print(f"  {'row':<22}{'fills':>6}{'ctrcts':>7}{'clust':>6}{'events':>7}{'dates':>6} | {'M_mid':<27}| {'M_bid':<27}| settled n/ctrcts/mean")
    rows = [(s, [r for r in recs if r["series"] == s]) for s in SERIES] + \
           [(bk, [r for r in recs if r["bucket"] == bk]) for bk in BUCKETS] + [("ALL", recs)]
    for ri, (lab, rr) in enumerate(rows):
        if not rr:
            print(f"  {lab:<22}{0:>6}")
            continue
        nf, nc, ncl, nev, ndt = describe(rr)
        b1 = boot(rr, "m_mid", 7000 + ri, LOHI)
        b2 = boot(rr, "m_bid", 7100 + ri, LOHI)
        st = [r for r in rr if r["m_set"] is not None]
        stxt = (f"{len(st)}/{int(sum(r['q'] for r in st))}/"
                f"{100 * sum(r['q'] * r['m_set'] for r in st) / sum(r['q'] for r in st):+.2f}") if st else "0"
        print(f"  {lab:<22}{nf:>6}{nc:>7}{ncl:>6}{nev:>7}{ndt:>6} | {fmt(b1):<27}| {fmt(b2):<27}| {stxt}")

    # flat / moving splits per cell (descriptive, raw CI only)
    print("\n  flat / moving / perp-closed splits per cell (descriptive, raw 95% CI only; contract-weighted cents)")
    print(f"  {'series':<10}{'hours':<7}{'regime':<12}{'fills':>6}{'ctrcts':>7}{'clust':>6}{'events':>7} | {'M_mid [raw95]':<27}| {'M_bid [raw95]':<27}")
    for si, s in enumerate(SERIES):
        for bi, bk in enumerate(BUCKETS):
            for ri, rg in enumerate(["flat", "moving", "perp closed"]):
                rr = [r for r in recs if r["series"] == s and r["bucket"] == bk and r["regime"] == rg]
                if not rr:
                    continue
                nf, nc, ncl, nev, ndt = describe(rr)
                seed = 20000 + 1000 * vi + 30 * si + 3 * bi + ri
                print(f"  {s:<10}{bk:<7}{rg:<12}{nf:>6}{nc:>7}{ncl:>6}{nev:>7} | "
                      f"{fmt(boot(rr, 'm_mid', seed, LOHI)):<27}| {fmt(boot(rr, 'm_bid', seed + 500, LOHI)):<27}")
    print("\n  flat / moving totals across all cells of this variant")
    for ri, rg in enumerate(["flat", "moving", "perp closed"]):
        rr = [r for r in recs if r["regime"] == rg]
        if rr:
            nf, nc, ncl, nev, ndt = describe(rr)
            print(f"  {rg:<12} fills {nf:>4} ctrcts {nc:>6} clusters {ncl:>4} events {nev:>3} | "
                  f"M_mid {fmt(boot(rr, 'm_mid', 30000 + 10 * vi + ri, LOHI))} | M_bid {fmt(boot(rr, 'm_bid', 30500 + 10 * vi + ri, LOHI))}")

print("\n" + "=" * 150)
print("VERDICT INPUT (variant A, pre-registered bar: adjusted 99.72% lower bound on M_mid > 0):",
      survivors if survivors else "NO CELL SURVIVES")
print("POST-HOC LABEL (added after the first run; it changes no number and no bar): with fewer than 5 clusters a cluster bootstrap has"
      " no meaningful variance (1 cluster gives a zero-width CI), so a literal pass with < 5 clusters is untestable, not evidence:",
      [(s, bk, ncl) for s, bk, ncl in survivors if ncl < 5] or "none",
      "; literal passes with >= 5 clusters:", [(s, bk, ncl) for s, bk, ncl in survivors if ncl >= 5] or "none")
print("Bonferroni percentiles used: raw", LOHI["raw"], "adjusted", tuple(round(x, 4) for x in LOHI["adj"]),
      f"; bootstrap draws {DRAWS}; hypothetical size {QTY}; print fraction {PRINT_FRACTION}")
