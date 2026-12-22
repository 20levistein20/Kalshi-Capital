"""P8 passive-quote markout on the NON-DAILY commodity ladders (weekly, monthly, year-end). Read-only; prints to stdout only.

Run from the repo root:  python3 -I research/notes/p8-nondaily-markout-2026-12-22.py
Design is frozen in research/notes/p8-nondaily-markout-2026-12-22.md section 0 (pre-registration).
The fill rule, bootstrap and reporting layout follow research/notes/p8-ladder-flow-markout-2026-12-22.py.
Deterministic: fixed seeds, sorted inputs. Reads only data/ (and engine/fees.py, read-only, no bytecode written). Writes nothing.
"""
import glob
import gzip
import importlib.util
import json
import math
import os
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

sys.dont_write_bytecode = True
ROOT = os.getcwd()

WEEKLY = ["KXGOLDW", "KXBRENTW", "KXNATGASW", "KXSILVERW", "KXCOPPERW", "KXWTIW"]
MONTHLY = ["KXGOLDMON", "KXBRENTMON", "KXNATGASMON", "KXSILVERMON", "KXCOPPERMON", "KXGOLDDIRY", "KXWTIDIRY", "KXTTFMON"]
SERIES = WEEKLY + MONTHLY
# the earlier script's hard-coded perp map (daily ladders), used only to cross-check the und-derived map
EARLIER_PERP = {"GOLD": "P:KXGOLDPERP", "WTI": "P:KXWTIFUTURE", "BRENT": "P:KXBRENTFUTURE",
                "SILVER": "P:KXSILVERPERP", "COPPER": "P:KXCOPPERPERP", "NG": "P:KXHHGASFUTURE"}
BUCKETS = [">72h", "24-72h", "<24h"]
MAX_GAP = 2700.0
QTY = 10
PRINT_FRACTION = 0.5          # config/fund.json execution.maker_print_fraction
EPS = 1e-9
DRAWS = 20000
ALPHA = 0.05
NCELL = 20                    # 6 weeklies x 2 buckets + 8 monthly/year-end x 1 bucket (fixed from the closes)
MIN_CLUSTERS = 10
VARIANTS = {   # name: (offset ticks, strictly-through only)
    "A (at or through, offset 1)": (1, False),
    "B (strictly through, offset 1)": (1, True),
    "C (at or through, offset 2)": (2, False),
}


def load_gz(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def bucket(h):
    return ">72h" if h > 72 else ("24-72h" if h >= 24 else "<24h")


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%MZ")


# ------------------------------------------------------------------ load
spec = importlib.util.spec_from_file_location("kfees", os.path.join(ROOT, "engine", "fees.py"))
kfees = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kfees)
cfg = json.load(open("config/fund.json"))

snap_files = sorted(glob.glob("data/snaps/*/*.json.gz"))
frames = [load_gz(p) for p in snap_files]
frames.sort(key=lambda d: d["ts"])
ts_list = [d["ts"] for d in frames]
NF = len(frames)
fmk = [{m["id"]: m for m in d["markets"] if m.get("series") in SERIES} for d in frames]

steps = []
for p in sorted(glob.glob("data/episodes/*/steps.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        for line in f:
            steps.append(json.loads(line))
steps.sort(key=lambda s: float(s["ts"]))
assert [float(s["ts"]) for s in steps] == ts_list, "episode step timestamps differ from snap frame timestamps"
step_ts = ts_list

prints_all = {}
for k, s in enumerate(steps):
    for p in s.get("trades") or []:
        key = (p["t"], p["ts"], p["yp"], p["n"], p["side"])
        if key not in prints_all:
            prints_all[key] = (p["t"], p["ts"], p["yp"], p["n"], p["side"], set())
        prints_all[key][5].add(k)
prints = defaultdict(list)
for key, v in prints_all.items():
    prints["K:" + v[0]].append((v[1], v[2], v[3], v[4], v[5]))
for v in prints.values():
    v.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
prints_ts = {t: [x[0] for x in v] for t, v in prints.items()}

settled = {k: float(v[0]) for k, v in json.load(open("data/meta/settled.json")).items()}
intervals = [k for k in range(NF - 1) if ts_list[k + 1] - ts_list[k] <= MAX_GAP]

print("P8 NON-DAILY LADDER FLOW MARKOUT - weekly, monthly and year-end commodity ladders")
print(f"numpy {np.__version__}, python {sys.version.split()[0]}; frames {NF}; first {iso(ts_list[0])}, last {iso(ts_list[-1])}")
print(f"intervals (gap <= {MAX_GAP:.0f}s): {len(intervals)} of {NF - 1}; settled.json rungs {len(settled)}; "
      f"of the 14 series: {sorted(k for k in settled if k[2:].split('-')[0] in SERIES) or 'none'}")
print(f"unique prints, all series {len(prints_all)}; 14 series {sum(len(v) for t, v in prints.items() if t[2:].split('-')[0] in SERIES)}")
n14 = [v for v in prints_all.values() if v[0].split("-")[0] in SERIES]
print(f"  of the 14-series prints, listed in an earlier step than their own ts (ts > own step ts; engine/replay.py would drop them; added after the first run, diagnostic only): "
      f"{sum(1 for v in n14 if v[1] > step_ts[min(v[5])])} of {len(n14)}")

# ------------------------------------------------------------------ census (no markout is computed here)
und_of = {}
close_of = {}
fee_of = {}
for s in SERIES:
    und_of[s] = sorted({m.get("und") for fm in fmk for m in fm.values() if m["series"] == s})
    close_of[s] = sorted({m["close"] for fm in fmk for m in fm.values() if m["series"] == s})
    fee_of[s] = sorted({tuple(m.get("fee") or []) for fm in fmk for m in fm.values() if m["series"] == s})

print("\nDATA CENSUS (before any fill or markout is computed)")
print(f"{'series':<12}{'frames':>7}{'rung/frm':>9}{'rungfrm':>8}{'2-sided':>8}{'meanSprd':>9}{'quotable':>9}{'events':>7}{'prints':>7}{'rungs w/ prints':>16}  close (UTC)            und       fee field [kind,mult,maker]")
for s in SERIES:
    fr, rf, two, spr, quot = set(), 0, 0, [], 0
    evs = set()
    for k in range(NF):
        for m in fmk[k].values():
            if m["series"] != s:
                continue
            fr.add(k)
            rf += 1
            evs.add(m["event"])
            if m.get("yb") is not None and m.get("ya") is not None:
                two += 1
                tk = m.get("tick") or 0.01
                spr.append((m["ya"] - m["yb"]) / tk)
                mid0 = 0.5 * (m["yb"] + m["ya"])
                if (m["ya"] - m["yb"]) / tk >= 2 - 1e-6 and 0.05 - 1e-9 <= mid0 <= 0.95 + 1e-9 and m.get("status") in (None, "active") and not m.get("stale"):
                    quot += 1
    pr = [(t, v) for t, v in prints.items() if t[2:].split("-")[0] == s]
    print(f"{s:<12}{len(fr):>7}{rf / max(1, len(fr)):>9.1f}{rf:>8}{two / rf:>8.2f}{np.mean(spr):>9.2f}{quot:>9}{len(evs):>7}"
          f"{sum(len(v) for t, v in pr):>7}{len(pr):>16}  {','.join(iso(c) for c in close_of[s])}  {','.join(und_of[s]):<9} {fee_of[s]}")
print("  rung/frm = mean rungs of the series present per frame; 2-sided = share of rung-frames with yb and ya; meanSprd = mean spread in ticks over"
      " two-sided rung-frames; quotable = rung-frames with spread >= 2 ticks, mid in [0.05,0.95], active, not stale (variant A quote universe, per side x2).")
# tape coverage (added after the first run; a census item, it computes no markout and changes no number)
vol_first, vol_last = {}, {}
for fm in fmk:
    for mid_id, m in fm.items():
        if m.get("vol") is not None:
            vol_first.setdefault(mid_id, m["vol"])
            vol_last[mid_id] = m["vol"]
print("  TAPE COVERAGE: increase of the markets' cumulative `vol` field (first to last frame, rungs summed; its unit is not verified, treat as an order of magnitude)"
      " vs unique recorded print contracts, per series")
for s in SERIES:
    dv = sum(vol_last[k] - vol_first[k] for k in vol_last if k[2:].split("-")[0] == s)
    pc = sum(x[2] for t, v in prints.items() if t[2:].split("-")[0] == s for x in v)
    print(f"    {s:<12} vol increase {dv:>9.0f}   recorded print contracts {pc:>7.0f}   ratio {100 * pc / dv if dv > 0 else float('nan'):>6.1f}%")
mk_series = cfg["fees"]["kalshi"]
print(f"  config/fund.json fees.kalshi {mk_series}; maker_series (config) intersect the 14: {sorted(set(cfg['fees']['maker_series']) & set(SERIES)) or 'none'}")

# feasible cells from the closes alone (hours-to-close at the first quoting frame and at the last)
feasible = {}
for s in SERIES:
    h_hi = (min(close_of[s]) - ts_list[0]) / 3600.0
    h_lo = (min(close_of[s]) - ts_list[NF - 2]) / 3600.0
    h_hi2 = (max(close_of[s]) - ts_list[0]) / 3600.0
    h_lo2 = (max(close_of[s]) - ts_list[NF - 2]) / 3600.0
    lo, hi = min(h_lo, h_lo2), max(h_hi, h_hi2)
    feasible[s] = [bk for bk in BUCKETS if (bk == ">72h" and hi > 72) or (bk == "24-72h" and lo <= 72 and hi >= 24) or (bk == "<24h" and lo < 24)]
    print(f"  hours-to-close over the ledger {s:<12}: {lo:7.1f} to {hi:7.1f} h -> buckets that can exist: {feasible[s]}")
n_feasible = sum(len(v) for v in feasible.values())
print(f"  feasible cells = {n_feasible} (pre-registered N = {NCELL})")
assert n_feasible == NCELL, "pre-registered cell count does not match the closes"

# perp mapping, derived from `und` (market) = `und` (perp); compare with the earlier script's map
perp_und = {}
for f in frames:
    for pid, q in (f.get("perps") or {}).items():
        perp_und.setdefault(q.get("und"), set()).add(pid)
PERP_OF_UND = {}
print("\nPERP MAPPING (market und -> perp with the same und, from data/snaps)")
for u in sorted({u for s in SERIES for u in und_of[s]}):
    ids = sorted(perp_und.get(u, []))
    PERP_OF_UND[u] = ids[0] if len(ids) == 1 else None
    prev = EARLIER_PERP.get(u)
    print(f"  {u:<7} -> {ids or 'NO PERP IN data/snaps'}; earlier script's map: {prev}; agree: {prev == PERP_OF_UND[u]}")
SERIES_UND = {s: und_of[s][0] for s in SERIES}
assert all(len(und_of[s]) == 1 for s in SERIES)


def perp_mid(frame, pid):
    q = (frame.get("perps") or {}).get(pid)
    if not q or not q.get("open") or q.get("bid") is None or q.get("ask") is None:
        return None
    return 0.5 * (q["bid"] + q["ask"])


move, thr = {}, {}
for u, pid in sorted(PERP_OF_UND.items()):
    vals = []
    for k in intervals:
        a = perp_mid(frames[k], pid) if pid else None
        b = perp_mid(frames[k + 1], pid) if pid else None
        if a and b:
            move[(u, k)] = math.log(b / a)
            vals.append(abs(move[(u, k)]))
        else:
            move[(u, k)] = None
    thr[u] = float(np.quantile(vals, 2.0 / 3.0)) if vals else float("nan")
    print(f"  perp for {u:<7} valid intervals {len(vals):>3}/{len(intervals)}; |ln move| 2/3-quantile (moving threshold) = "
          f"{100 * thr[u]:.4f}%" if vals else f"  perp for {u:<7} none: regime = 'no perp'")


def regime(s, k):
    u = SERIES_UND[s]
    if PERP_OF_UND[u] is None:
        return "no perp"
    m = move[(u, k)]
    if m is None:
        return "perp closed"
    return "moving" if abs(m) >= thr[u] - 1e-15 else "flat"


# ------------------------------------------------------------------ simulation
def eligible_qty(mid_id, ts0, ts1, side_q, L, strict):
    plist = prints.get(mid_id, [])
    if not plist:
        return 0.0
    tl = prints_ts[mid_id]
    lo, hi = bisect_right(tl, ts0), bisect_right(tl, ts1)      # ts in (ts0, ts1]
    tot = 0.0
    for ts, yp, n, side, listed in plist[lo:hi]:
        if side_q == "bid":
            ok = side == "no" and (yp < L - EPS if strict else yp <= L + EPS)
        else:
            ok = side == "yes" and (yp > L + EPS if strict else yp >= L - EPS)
        if ok:
            tot += PRINT_FRACTION * n
    return tot


def total_print_qty(mid_id, ts0, ts1):
    plist = prints.get(mid_id, [])
    if not plist:
        return 0.0
    tl = prints_ts[mid_id]
    return float(sum(x[2] for x in plist[bisect_right(tl, ts0):bisect_right(tl, ts1)]))


def mark_at(nm, mid_id, side_q, L):
    """(mid markout, best-bid markout, exit price of the bid mark, settle markout), dollars per contract; None where unavailable."""
    pay = settled.get(mid_id)
    m_settle = None if pay is None else ((pay - L) if side_q == "bid" else (L - pay))
    if nm is None:
        if pay is None:
            return None, None, None, m_settle
        return m_settle, m_settle, None, m_settle
    yb, ya, nb, last = nm.get("yb"), nm.get("ya"), nm.get("nb"), nm.get("last")
    m_mid = None
    if yb is not None and ya is not None:
        mid1 = 0.5 * (yb + ya)
        m_mid = (mid1 - L) if side_q == "bid" else (L - mid1)
    if side_q == "bid":
        b = yb if (yb is not None and yb > 0) else (0.9 * last if last is not None else None)
        m_bid, px = (None, None) if b is None else (b - L, b)
    else:
        nbb = nb if (nb is not None and nb > 0) else (1.0 - ya if (ya is not None and ya < 1) else None)
        if nbb is None and last is not None:
            nbb = 0.9 * (1.0 - last)
        m_bid, px = (None, None) if nbb is None else (nbb - (1.0 - L), nbb)
    return m_mid, m_bid, px, m_settle


def mid_mark_only(nm, mid_id, side_q, L):
    return mark_at(nm, mid_id, side_q, L)[0]


def simulate(offset, strict):
    recs, nq = [], defaultdict(int)
    qsp = defaultdict(int)       # quote-sides by spread class
    tot_print = {"rungframes_quoted": 0, "rungframes_with_any_print": 0, "print_qty": 0.0}
    for k in intervals:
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
            if spread_ticks < (offset + 1) - 1e-6:
                continue
            mid0 = 0.5 * (yb + ya)
            if not (0.05 - 1e-9 <= mid0 <= 0.95 + 1e-9):
                continue
            h = (m["close"] - t0) / 3600.0
            bk = bucket(h)
            nm1 = fmk[k + 1].get(mid_id)
            k2 = k + 2
            nm2_ok = k2 < NF and (ts_list[k2] - ts_list[k + 1]) <= MAX_GAP
            nm2 = fmk[k2].get(mid_id) if nm2_ok else None
            nm_end = fmk[NF - 1].get(mid_id)
            pq = total_print_qty(mid_id, t0, t1)
            tot_print["rungframes_quoted"] += 1
            tot_print["rungframes_with_any_print"] += pq > 0
            tot_print["print_qty"] += pq
            for side_q in ("bid", "ask"):
                L = round(yb + offset * tick, 6) if side_q == "bid" else round(ya - offset * tick, 6)
                nq[(s, bk)] += 1
                qsp["2" if spread_ticks < 2.5 else ("3-4" if spread_ticks < 4.5 else ">=5")] += 1
                tot = eligible_qty(mid_id, t0, t1, side_q, L, strict)
                q = math.floor(min(QTY, tot) + 1e-9)
                if q < 1:
                    continue
                m_mid, m_bid, px_exit, m_set = mark_at(nm1, mid_id, side_q, L)
                m2 = mid_mark_only(nm2, mid_id, side_q, L) if nm2_ok else None
                if nm2_ok and nm2 is None and settled.get(mid_id) is None:
                    m2 = None
                m_end = mid_mark_only(nm_end, mid_id, side_q, L)
                static = (mid0 - L) if side_q == "bid" else (L - mid0)
                f_mk = kfees.fee(cfg, m, L, q, maker=True) / q
                f_tk = kfees.fee(cfg, m, L, q, maker=False) / q
                f_exit = (kfees.fee(cfg, m, px_exit, q, maker=False) / q) if px_exit is not None else None
                touch = m.get("ybs") if side_q == "bid" else m.get("yas")
                recs.append(dict(series=s, bucket=bk, k=k, event=m["event"], mid=mid_id, side=side_q, L=L, q=q,
                                 m_mid=m_mid, m_bid=m_bid, m2=m2, m_end=m_end, m_set=m_set, static=static,
                                 regime=regime(s, k), date=datetime.fromtimestamp(t0, timezone.utc).date().isoformat(),
                                 spread=spread_ticks, f_mk=f_mk, f_tk=f_tk, f_exit=f_exit, touch=touch, h=h,
                                 maker_flag=(m.get("fee") or ["k", 1.0, 0])[2] if len(m.get("fee") or []) > 2 else 0))
    # cluster id: rung x frame-run (fill frames of one rung at consecutive frames, both sides pooled)
    byrung = defaultdict(set)
    for r in recs:
        byrung[r["mid"]].add(r["k"])
    run_id = {}
    for mid_id, ks in byrung.items():
        ks = sorted(ks)
        rid, prev = 0, None
        for k in ks:
            if prev is not None and k - prev > 1:
                rid += 1
            run_id[(mid_id, k)] = rid
            prev = k
    for r in recs:
        r["c_rr"] = (r["mid"], run_id[(r["mid"], r["k"])])
        r["c_ef"] = (r["event"], r["k"])
    return recs, nq, qsp, tot_print


# ------------------------------------------------------------------ statistics
def boot(recs, key, seed, ckey):
    """Contract-weighted mean of recs[key] (marked only), cluster bootstrap by ckey; cents. None if nothing marked."""
    rr = [r for r in recs if r[key] is not None]
    if not rr:
        return None
    cl = {}
    for r in rr:
        c = cl.setdefault(r[ckey], [0.0, 0.0])
        c[0] += r["q"] * r[key]
        c[1] += r["q"]
    keys = sorted(cl, key=str)
    num = np.array([cl[x][0] for x in keys])
    den = np.array([cl[x][1] for x in keys])
    mean = num.sum() / den.sum()
    rng = np.random.default_rng(seed)
    C = len(num)
    ests, left = [], DRAWS
    while left > 0:
        b = min(2000, left)
        idx = rng.integers(0, C, size=(b, C))
        ests.append(num[idx].sum(1) / den[idx].sum(1))
        left -= b
    ests = np.concatenate(ests)
    a2 = 100 * ALPHA / NCELL / 2
    cis = {"raw": (100 * float(np.percentile(ests, 2.5)), 100 * float(np.percentile(ests, 97.5))),
           "adj": (100 * float(np.percentile(ests, a2)), 100 * float(np.percentile(ests, 100 - a2)))}
    return dict(mean=100 * mean, n_marked=len(rr), n_clusters=C, cis=cis)


def fmt(b, lab="raw"):
    if b is None:
        return "          n/a"
    lo, hi = b["cis"][lab]
    return f"{b['mean']:+7.2f} [{lo:+7.2f},{hi:+7.2f}]"


def describe(recs):
    return (len(recs), int(sum(r["q"] for r in recs)), len({r["c_rr"] for r in recs}), len({r["c_ef"] for r in recs}),
            len({r["event"] for r in recs}), len({r["date"] for r in recs}))


def wmean(recs, key):
    rr = [r for r in recs if r[key] is not None]
    if not rr:
        return float("nan")
    return 100 * sum(r["q"] * r[key] for r in rr) / sum(r["q"] for r in rr)


sims = {}
for vname, (off, strict) in VARIANTS.items():
    sims[vname] = simulate(off, strict)

# inclusion rule, from variant A fill clusters only (counts; no markout)
recsA = sims[list(VARIANTS)[0]][0]
clusters_by_series = {s: len({r["c_rr"] for r in recsA if r["series"] == s}) for s in SERIES}
INCLUDED = [s for s in SERIES if clusters_by_series[s] >= MIN_CLUSTERS]
EXCLUDED = [s for s in SERIES if s not in INCLUDED]
print("\nDATA-SUFFICIENCY RULE (variant A fill clusters = rung x frame-run, summed over a series' cells; counts only, no markout yet)")
for s in SERIES:
    rs = [r for r in recsA if r["series"] == s]
    nf, nc, ncl, nef, nev, ndt = describe(rs) if rs else (0, 0, 0, 0, 0, 0)
    print(f"  {s:<12} fills {nf:>4} contracts {nc:>5} clusters(rung x run) {ncl:>3} clusters(event,frame) {nef:>3} events {nev} dates {ndt}  -> "
          f"{'INCLUDED' if s in INCLUDED else 'EXCLUDED (< ' + str(MIN_CLUSTERS) + ' clusters)'}")
print(f"  included ({len(INCLUDED)}): {INCLUDED}")
print(f"  excluded ({len(EXCLUDED)}): {EXCLUDED}")

# ------------------------------------------------------------------ report
survivors = {}
for vi, (vname, (off, strict)) in enumerate(VARIANTS.items()):
    recs, nq, qsp, tp = sims[vname]
    print("\n" + "=" * 190)
    print(f"VARIANT {vname}: quote-sides posted {sum(nq.values())}; fills {len(recs)}; contracts {int(sum(r['q'] for r in recs))}; "
          f"quote-sides by spread (ticks): {dict(sorted(qsp.items()))}")
    infeas = sum(v for (s, bk), v in nq.items() if bk not in feasible[s])
    print(f"  quote-sides in cells that cannot exist by the closes: {infeas} (must be 0)")
    print("-" * 190)

    # counts table (pre-markout facts)
    print(f"{'series':<12}{'hours':<7}{'quotes':>7}{'fills':>6}{'ctrcts':>7}{'clRR':>5}{'clEF':>5}{'events':>7}{'dates':>6}{'static':>8}{'sprd':>6}{'touch(med)':>11}{'  incl':>7}")
    cell_rows = []
    for si, s in enumerate(SERIES):
        for bi, bk in enumerate(BUCKETS):
            if bk not in feasible[s]:
                continue
            cell = [r for r in recs if r["series"] == s and r["bucket"] == bk]
            nqc = nq.get((s, bk), 0)
            incl = s in INCLUDED
            if not cell:
                print(f"{s:<12}{bk:<7}{nqc:>7}{0:>6}{0:>7}{0:>5}{0:>5}{0:>7}{0:>6}   (no fills)   {'yes' if incl else 'EXCL'}")
                cell_rows.append((s, bk, None, None, None, None, None, 0, 0, incl))
                continue
            nf, nc, ncl, nef, nev, ndt = describe(cell)
            stat = wmean(cell, "static")
            tch = [r["touch"] for r in cell if r["touch"] is not None]
            print(f"{s:<12}{bk:<7}{nqc:>7}{nf:>6}{nc:>7}{ncl:>5}{nef:>5}{nev:>7}{ndt:>6}{stat:>+8.2f}{np.mean([r['spread'] for r in cell]):>6.1f}"
                  f"{(np.median(tch) if tch else float('nan')):>11.1f}{'  yes' if incl else '  EXCL':>7}")
            seed = 1000 * (vi + 1) + 10 * si + bi
            b1 = boot(cell, "m_mid", seed, "c_rr")
            b1e = boot(cell, "m_mid", seed + 1, "c_ef")
            bb = boot(cell, "m_bid", seed + 5, "c_rr")
            b2 = boot(cell, "m2", seed + 6, "c_rr")
            be = boot(cell, "m_end", seed + 7, "c_rr")
            cell_rows.append((s, bk, b1, b1e, bb, b2, be, ncl, nef, incl))

    print("\nMARKOUTS, cents per contract, contract-weighted; M1 = next frame, M2 = +2 frames, END = hold to the last frame of the ledger (2026-12-22 02:55Z).")
    print("  CIs: cluster bootstrap by rung x frame-run (RR); raw 95% then the 20-cell adjusted 99.75%; (event,frame) clustering (EF) shown for M1_mid.")
    print(f"{'series':<12}{'hours':<7}{'clRR':>5} | {'M1_mid [raw95 RR]':<25}{'adj99.75 RR':<19}{'adj99.75 EF':<19}| {'M1_bid [raw95 RR]':<25}{'adj99.75 RR':<19}| {'M2_mid [raw95 RR]':<25}| {'END_mid [raw95 RR]':<25}| unmk(M1,M2,END)")
    for (s, bk, b1, b1e, bb, b2, be, ncl, nef, incl) in cell_rows:
        if b1 is None and ncl == 0:
            continue
        cell = [r for r in recs if r["series"] == s and r["bucket"] == bk]
        unm = (sum(r["m_mid"] is None for r in cell), sum(r["m2"] is None for r in cell), sum(r["m_end"] is None for r in cell))

        def adj(b):
            return f"[{b['cis']['adj'][0]:+7.2f},{b['cis']['adj'][1]:+7.2f}]  " if b else f"{'n/a':<19}"
        print(f"{s:<12}{bk:<7}{ncl:>5} | {fmt(b1):<25}{adj(b1)}{adj(b1e)}| {fmt(bb):<25}{adj(bb)}| {fmt(b2):<25}| {fmt(be):<25}| {unm}{'' if incl else '  (series excluded)'}")

    # pre-registered bar
    print("-" * 190)

    def lb(b, lab):
        return b["cis"][lab][0] if b else None
    cells_fill = [r for r in cell_rows if r[2] is not None]
    raw_mid = [(s, bk, ncl) for s, bk, b1, b1e, bb, b2, be, ncl, nef, incl in cells_fill if lb(b1, "raw") > 0]
    passed = [(s, bk, ncl) for s, bk, b1, b1e, bb, b2, be, ncl, nef, incl in cells_fill if incl and ncl >= MIN_CLUSTERS and lb(b1, "adj") > 0]
    bank = [(s, bk, ncl) for s, bk, b1, b1e, bb, b2, be, ncl, nef, incl in cells_fill if incl and ncl >= MIN_CLUSTERS and lb(b1, "adj") > 0 and bb and lb(bb, "adj") > 0]
    robust = [(s, bk, ncl, nef) for s, bk, b1, b1e, bb, b2, be, ncl, nef, incl in cells_fill if incl and ncl >= MIN_CLUSTERS and lb(b1, "adj") > 0 and b1e and lb(b1e, "adj") > 0]
    lit = [(s, bk, ncl) for s, bk, b1, b1e, bb, b2, be, ncl, nef, incl in cells_fill if lb(b1, "adj") > 0]
    print(f"  cells with fills: {len(cells_fill)} of {NCELL} feasible; cells with >= {MIN_CLUSTERS} RR clusters in an included series: "
          f"{sum(1 for r in cells_fill if r[9] and r[7] >= MIN_CLUSTERS)}")
    print(f"  raw-95% lower bound on M1_mid > 0 (any cluster count; NOT surviving unless below passes): {raw_mid}")
    print(f"  adjusted lower bound on M1_mid > 0 with no cluster minimum (the literal bar of the earlier note): {lit}")
    print(f"  PASS (>= {MIN_CLUSTERS} RR clusters, included series, adjusted 99.75% lower bound on M1_mid > 0): {passed}")
    print(f"  BANKABLE (PASS and adjusted lower bound on M1_bid > 0): {bank}")
    print(f"  ROBUST PASS (PASS and the (event,frame)-clustered adjusted lower bound on M1_mid > 0): {robust}")
    if vname.startswith("A"):
        survivors[vname] = (passed, bank, robust, lit)

    # pooled rows
    print("\n  POOLED ROWS (descriptive; raw 95% CIs; RR clustering). 'incl' rows use included series only.")
    print(f"  {'row':<26}{'fills':>6}{'ctrcts':>7}{'clRR':>5}{'clEF':>5}{'events':>7}{'dates':>6} | {'M1_mid':<25}| {'M1_bid':<25}| {'M2_mid':<25}| {'END_mid':<25}")
    inc = [r for r in recs if r["series"] in INCLUDED]
    rows = [(f"{s}", [r for r in recs if r["series"] == s]) for s in SERIES] + \
           [(f"bucket {bk} (incl)", [r for r in inc if r["bucket"] == bk]) for bk in BUCKETS] + \
           [("weekly (incl)", [r for r in inc if r["series"] in WEEKLY]), ("monthly/year-end (incl)", [r for r in inc if r["series"] in MONTHLY]),
            ("side bid (incl)", [r for r in inc if r["side"] == "bid"]), ("side ask (incl)", [r for r in inc if r["side"] == "ask"]),
            ("ALL INCLUDED", inc), ("ALL 14 (descriptive)", recs)]
    pooled_out = {}
    for ri, (lab, rr) in enumerate(rows):
        if not rr:
            print(f"  {lab:<26}{0:>6}")
            continue
        nf, nc, ncl, nef, nev, ndt = describe(rr)
        bs = [boot(rr, key, 7000 + 100 * vi + 10 * ri + j, "c_rr") for j, key in enumerate(["m_mid", "m_bid", "m2", "m_end"])]
        print(f"  {lab:<26}{nf:>6}{nc:>7}{ncl:>5}{nef:>5}{nev:>7}{ndt:>6} | {fmt(bs[0]):<25}| {fmt(bs[1]):<25}| {fmt(bs[2]):<25}| {fmt(bs[3]):<25}")
        pooled_out[lab] = bs
    # ALL INCLUDED also under (event,frame) clustering and adjusted
    if inc:
        be1 = boot(inc, "m_mid", 8000 + vi, "c_ef")
        print(f"  ALL INCLUDED, M1_mid under (event,frame) clustering: {fmt(be1)} (clusters {be1['n_clusters']})")

    # regimes
    print("\n  FLAT / MOVING / PERP CLOSED / NO PERP (included series, descriptive, raw CI; the regime label uses the contemporaneous perp move, not tradable)")
    for ri, rg in enumerate(["flat", "moving", "perp closed", "no perp"]):
        rr = [r for r in inc if r["regime"] == rg]
        if rr:
            nf, nc, ncl, nef, nev, ndt = describe(rr)
            print(f"  {rg:<12} fills {nf:>4} ctrcts {nc:>6} clRR {ncl:>4} events {nev:>3} | M1_mid {fmt(boot(rr, 'm_mid', 30000 + 10 * vi + ri, 'c_rr'))} | M1_bid {fmt(boot(rr, 'm_bid', 30500 + 10 * vi + ri, 'c_rr'))}")

    # fees
    print("\n  FEES (cents per contract; included series; maker fee from engine/fees.py with each market's own `fee` field; taker = what crossing would cost)")
    print(f"  {'series':<12}{'maker flag':>11}{'maker fee':>10}{'taker@fill':>11}{'taker exit':>11} | {'M1_mid gross':>13}{'M1_mid net maker':>17}{'M1_mid if taker entry':>22}{'M1_bid net taker exit':>22}")
    for s in SERIES:
        rr = [r for r in recs if r["series"] == s]
        if not rr:
            continue
        mf, tf = wmean(rr, "f_mk"), wmean(rr, "f_tk")
        ex = wmean([r for r in rr if r["f_exit"] is not None], "f_exit")
        g = wmean(rr, "m_mid")
        gb = wmean(rr, "m_bid")
        print(f"  {s:<12}{sorted({r['maker_flag'] for r in rr})!s:>11}{mf:>10.3f}{tf:>11.3f}{ex:>11.3f} | {g:>+13.2f}{g - mf:>+17.2f}{g - tf:>+22.2f}{gb - ex:>+22.2f}")
    if inc:
        mfa, tfa = wmean(inc, "f_mk"), wmean(inc, "f_tk")
        exa = wmean([r for r in inc if r["f_exit"] is not None], "f_exit")
        print(f"  {'ALL INCL':<12}{'':>11}{mfa:>10.3f}{tfa:>11.3f}{exa:>11.3f} | {wmean(inc, 'm_mid'):>+13.2f}"
              f"{wmean(inc, 'm_mid') - mfa:>+17.2f}{wmean(inc, 'm_mid') - tfa:>+22.2f}{wmean(inc, 'm_bid') - exa:>+22.2f}")

    # capacity
    print("\n  CAPACITY / REALISM (filled quotes, included series)")
    if inc:
        sp = np.array([r["spread"] for r in inc])
        tch = np.array([r["touch"] for r in inc if r["touch"] is not None])
        q = np.array([r["q"] for r in inc])
        print(f"  spread in ticks at posting: mean {sp.mean():.2f}, median {np.median(sp):.1f}; share exactly 2 ticks (bid and ask are the same price, a two-sided maker could not rest both): "
              f"{100 * np.mean(np.abs(sp - 2) < 1e-6):.0f}%; share >= 4 ticks {100 * np.mean(sp >= 4 - 1e-6):.0f}%")
        print(f"  size at OUR side's touch (ybs for bids, yas for asks) at frame k, contracts: p25 {np.percentile(tch, 25):.0f}, median {np.median(tch):.0f}, "
              f"p75 {np.percentile(tch, 75):.0f}; fills with touch size >= 50: {100 * np.mean(tch >= 50):.0f}%; filled qty per fill: mean {q.mean():.1f}, share that hit the 10-lot cap {100 * np.mean(q >= QTY):.0f}%")
        print(f"  rung-frames quoted {tp['rungframes_quoted']} (all 14 series); with any print in the interval {tp['rungframes_with_any_print']} "
              f"({100 * tp['rungframes_with_any_print'] / max(1, tp['rungframes_quoted']):.1f}%); total print qty {tp['print_qty']:.0f}; "
              f"filled contracts (all 14, this variant) {int(sum(r['q'] for r in recs))}")
        both = len({(r['mid'], r['k']) for r in inc if r['side'] == 'bid'} & {(r['mid'], r['k']) for r in inc if r['side'] == 'ask'})
        print(f"  (rung, frame) pairs where BOTH the bid and the ask filled in the same interval: {both} of {len({(r['mid'], r['k']) for r in inc})} filled (rung, frame) pairs")
        halfspread = 100 * np.mean([r["spread"] for r in inc]) * 0.01 / 2
        print(f"  mean half-spread {halfspread:.2f}c; mean static edge at posting {wmean(inc, 'static'):+.2f}c; mean M1_mid {wmean(inc, 'm_mid'):+.2f}c; "
              f"-> adverse move after the fill, M1_mid - static: {wmean(inc, 'm_mid') - wmean(inc, 'static'):+.2f}c")

print("\n" + "=" * 190)
passed, bank, robust, lit = survivors[list(VARIANTS)[0]]
print("VERDICT INPUT (variant A, pre-registered bar):")
print("  PASS cells:", passed if passed else "NONE")
print("  BANKABLE cells:", bank if bank else "NONE")
print("  ROBUST PASS cells:", robust if robust else "NONE")
print("  literal adjusted-lower-bound > 0 cells, any cluster count (the earlier note's bar):", lit if lit else "NONE")
print(f"Bonferroni: N = {NCELL}; raw percentiles (2.5, 97.5); adjusted ({100 * ALPHA / NCELL / 2:.3f}, {100 - 100 * ALPHA / NCELL / 2:.3f}); bootstrap draws {DRAWS}; "
      f"hypothetical size {QTY}; print fraction {PRINT_FRACTION}; min clusters {MIN_CLUSTERS}")
