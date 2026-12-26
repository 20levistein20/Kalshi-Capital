#!/usr/bin/env python3
"""P7 copper far-OTM YES wing: sell the wing (buy NO as a taker, hold to settlement), net of the taker fee.

Pre-registered design (fixed before any result was looked at; see research/notes/p7-copper-wing-no-B-2026-12-26.md):
  series KXCOPPERD, KXCOPPERW; cluster = one close timestamp (daily+weekly sharing a close are ONE cluster).
  Horizon H in {24h, 8h, 2h}: per event the last frame at or before close-H that holds a quote of that event,
  no more than 90 minutes older than that instant (else the event has no observation at H).
  Candidate rung: two-sided quote, YES bid >= 2c and YES mid <= 10c (mid = (yb+ya)/2).
  Entry: buy 1 NO at the taker NO ask = 1 - YES bid (engine/panel.py builds na = 1 - yb), fee = engine.fees
  fee_per_contract on a 100-lot, hold to settlement, payout from panel.outcomes. Cluster P&L = equal-weight mean
  over its candidate rungs. PRIMARY cell: H=24h, DAILY+WEEKLY pooled; 9 cells in the multiple-comparison family.

Run from anywhere:  python3 research/notes/code/p7_copper_wing_no_B.py [--data data]
Read-only on data/. No look-ahead: a quote counts only if its frame ts <= close - H < close. Output is deterministic.
"""
import argparse
import math
import pathlib
import statistics
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel                      # noqa: E402
from engine.fees import fee_per_contract      # noqa: E402

SERIES = ("KXCOPPERD", "KXCOPPERW")
HORIZONS = ((24, "24h"), (8, "8h"), (2, "2h"))
MAXAGE = 90 * 60
YB_MIN = 2            # cents
MID_MAX = 10.0        # cents
NCELLS = 9
ALPHA = 0.05
T_FUND = 3.34
T_BONF = statistics.NormalDist().inv_cdf(1 - ALPHA / (2 * NCELLS))
T_CAND = max(T_FUND, T_BONF)


def utc(ts):
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(ts))


def wd(ts):
    return time.strftime("%a", time.gmtime(ts))


# ------------------------------------------------------------------ statistics
def binom_cdf(k, n, p):
    if p <= 0:
        return 1.0
    if p >= 1:
        return 1.0 if k >= n else 0.0
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, k + 1))


def cp_upper(x, n, alpha=ALPHA):
    """Exact one-sided (1-alpha) Clopper-Pearson upper bound on a binomial proportion: x hits in n."""
    if n <= 0:
        return float("nan")
    if x >= n:
        return 1.0
    if x == 0:
        return 1.0 - alpha ** (1.0 / n)
    lo, hi = x / n, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if binom_cdf(x, n, mid) > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def mean_se_t(v):
    n = len(v)
    if n == 0:
        return float("nan"), float("nan"), float("nan")
    m = sum(v) / n
    if n < 2:
        return m, float("nan"), float("nan")
    sd = statistics.stdev(v)
    se = sd / math.sqrt(n)
    return m, se, (m / se if se > 0 else float("nan"))


def f(x, d=2):
    return "nan" if x != x else f"{x:.{d}f}"


# ------------------------------------------------------------------ data
def load(data):
    outs = panel.outcomes(data)
    events = {}      # event -> {"series","close","mk": {mid: fee field}}
    obs = {}         # event -> [(ts, {mid: (yb_c, ya_c)})] in time order
    nframes = {"recorded": 0, "history": 0}
    bad_ok = 0

    def eat(fr, kind):
        nonlocal bad_ok
        sel = {}
        for m in fr.get("markets") or []:
            if m.get("series") not in SERIES or not m.get("event"):
                continue
            ev = m["event"]
            e = events.setdefault(ev, {"series": m["series"], "close": m.get("close"), "mk": {}})
            e["mk"].setdefault(m["id"], m.get("fee"))
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None:
                continue
            sel.setdefault(ev, {})[m["id"]] = (int(round(yb * 100)), int(round(ya * 100)))
        if sel and fr.get("ok") is False:
            bad_ok += 1
            return
        if sel:
            nframes[kind] += 1
        for ev, q in sel.items():
            obs.setdefault(ev, []).append((fr["ts"], q))

    for fr in panel.history_frames(data):
        eat(fr, "history")
    for fr in panel.frames(data):
        eat(fr, "recorded")
    for ev in obs:
        obs[ev].sort(key=lambda r: r[0])
    return outs, events, obs, nframes, bad_ok


def candidates(data_pack, hours, shift_c=0):
    """Rungs per event at horizon `hours`: list of dicts. Returns (rows, stats)."""
    outs, events, obs, _, _ = data_pack
    rows, st = [], {"events": 0, "no_obs": 0, "crossed": 0, "no_outcome": 0, "no_close": 0}
    for ev, e in sorted(events.items()):
        close = e["close"]
        if close is None:
            st["no_close"] += 1
            continue
        st["events"] += 1
        target = close - hours * 3600
        got = None
        for ts, q in obs.get(ev, []):
            if ts <= target:
                got = (ts, q)
            else:
                break
        if got is None or target - got[0] > MAXAGE:
            st["no_obs"] += 1
            continue
        ts, q = got
        for mid in sorted(q):
            yb, ya = q[mid]
            if ya < yb:
                st["crossed"] += 1
                continue
            if yb < YB_MIN or (yb + ya) / 2.0 > MID_MAX:
                continue
            o = outs.get(mid)
            if o is None or o[0] is None:
                st["no_outcome"] += 1
                continue
            if o[1] is not None and o[1] <= ts:
                continue                                  # look-ahead guard (never triggers in practice)
            price_c = 100 - yb + shift_c                  # NO ask in cents (1c worse when shift_c = 1)
            fee_c = 100.0 * fee_per_contract(None, {"fee": e["mk"][mid]}, price_c / 100.0)
            hit = 1 if float(o[0]) >= 0.5 else 0           # YES paid: the NO loses
            net = 100.0 * (1 - hit) - price_c - fee_c
            rows.append({"ev": ev, "series": e["series"], "close": close, "mid": mid, "ts": ts, "yb": yb,
                         "price": price_c, "fee": fee_c, "hit": hit, "net": net})
    return rows, st


def clusters(rows, which):
    by = {}
    for r in rows:
        if which == "POOLED" or (which == "DAILY" and r["series"] == "KXCOPPERD") or \
                (which == "WEEKLY" and r["series"] == "KXCOPPERW"):
            by.setdefault(r["close"], []).append(r)
    return [by[c] for c in sorted(by)]


def extra_closes(x, n, rungs_per_cluster, target):
    """Further loss-free rungs (and closes) until the 95% upper bound falls under `target`."""
    if cp_upper(x, n) < target:
        return 0, 0
    m = 0
    step = 1
    while cp_upper(x, n + m) >= target and m < 100000:
        m += step
    # refine downward
    lo = max(0, m - step)
    while cp_upper(x, n + lo) >= target:
        lo += 1
    return lo, math.ceil(lo / rungs_per_cluster)


def cell(rows, which):
    cl = clusters(rows, which)
    flat = [r for c in cl for r in c]
    d = {"n_cl": len(cl), "n_r": len(flat)}
    if not cl:
        return d
    cnet = [sum(r["net"] for r in c) / len(c) for c in cl]
    d["cnet"] = cnet
    d["cl"] = cl
    d["hit_r"] = sum(r["hit"] for r in flat)
    d["hit_cl"] = sum(1 for c in cl if any(r["hit"] for r in c))
    d["mean"], d["se"], d["t"] = mean_se_t(cnet)
    d["lose_cl"] = sum(1 for v in cnet if v < 0)
    d["worst_r"] = min(r["net"] for r in flat)
    d["avg_price"] = sum(r["price"] for r in flat) / len(flat)
    d["avg_fee"] = sum(r["fee"] for r in flat) / len(flat)
    d["be"] = 1.0 - (d["avg_price"] + d["avg_fee"]) / 100.0          # break-even YES hit rate
    d["ub_r"] = cp_upper(d["hit_r"], d["n_r"])
    d["ub_cl"] = cp_upper(d["hit_cl"], d["n_cl"])
    d["rpc"] = d["n_r"] / d["n_cl"]
    d["gross_mean_rung"] = sum(r["net"] + r["fee"] for r in flat) / len(flat)
    return d


def verdict(d):
    if not d.get("n_cl"):
        return "unproven (no clusters)"
    n, t, m, lose = d["n_cl"], d["t"], d["mean"], d["lose_cl"]
    if n >= 30 and m > 0 and t == t and t >= T_CAND and lose >= 1:
        return "candidate"
    if n >= 10 and t == t and abs(t) < 1:
        return "no edge"
    if t != t and n >= 10:
        return "unproven (t undefined: zero variance)"
    return "unproven"


def line(label, d):
    if not d.get("n_cl"):
        return f"| {label} | 0 | 0 | - | - | - | - | - | - | - | - | - | - |"
    return (f"| {label} | {d['n_cl']} | {d['n_r']} | {d['hit_r']}/{d['n_r']} ({100*d['hit_r']/d['n_r']:.2f}%) | "
            f"{d['hit_cl']}/{d['n_cl']} | {f(d['mean'])} | {f(d['se'])} | {f(d['t'])} | {d['lose_cl']} | "
            f"{f(d['worst_r'],1)} | {100*d['ub_r']:.2f}% | {100*d['be']:.2f}% | {verdict(d)} |")


HDR = ("| cell | clusters | rungs | YES hits (rungs) | YES hits (clusters) | mean net c (by cluster) | SE | t | "
       "losing clusters | worst rung c | 95% CP upper (per rung) | break-even hit rate | verdict |\n"
       "|---|---|---|---|---|---|---|---|---|---|---|---|---|")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    a = ap.parse_args()
    data = a.data if pathlib.Path(a.data).is_absolute() else str(ROOT / a.data)
    pack = load(data)
    outs, events, obs, nframes, bad_ok = pack
    print("# P7 copper far-OTM YES wing, buy NO as taker, hold to settlement (script p7_copper_wing_no_B.py)")
    print(f"frames with a copper D/W quote: history {nframes['history']}, recorded {nframes['recorded']}; "
          f"frames with ok=False skipped: {bad_ok}")
    cl_all = sorted({e["close"] for e in events.values() if e["close"] is not None})
    nd = sum(1 for e in events.values() if e["series"] == "KXCOPPERD")
    nw = sum(1 for e in events.values() if e["series"] == "KXCOPPERW")
    print(f"events {len(events)} (daily {nd}, weekly {nw}); distinct close timestamps {len(cl_all)}; "
          f"first close {utc(cl_all[0])} UTC, last close {utc(cl_all[-1])} UTC")
    shared = {c for c in cl_all
              if {e['series'] for e in events.values() if e['close'] == c} == set(SERIES)}
    print(f"closes shared by a daily and a weekly: {len(shared)}")
    near = [(cl_all[i], cl_all[i + 1]) for i in range(len(cl_all) - 1) if 0 < cl_all[i + 1] - cl_all[i] < 3600]
    print(f"close timestamps less than 1h apart that were NOT merged (clustering is by exact close): {len(near)}")
    print(f"T_CAND = max({T_FUND}, Bonferroni z over {NCELLS} cells = {T_BONF:.2f}) = {T_CAND:.2f}")

    results = {}
    rows_by_h = {}
    print("\n## Coverage per horizon")
    for h, lab in HORIZONS:
        rows, st = candidates(pack, h)
        rows_by_h[h] = rows
        print(f"H={lab}: events {st['events']}, no observation within 90 min {st['no_obs']}, crossed quotes skipped "
              f"{st['crossed']}, candidate rungs without outcome {st['no_outcome']}, candidate rungs {len(rows)}")

    print("\n## The 9 cells (net cents per contract, after the entry taker fee)")
    print(HDR)
    for h, lab in HORIZONS:
        for which in ("DAILY", "WEEKLY", "POOLED"):
            d = cell(rows_by_h[h], which)
            results[(h, which)] = d
            tag = " PRIMARY" if (h, which) == (24, "POOLED") else ""
            print(line(f"H={lab} {which}{tag}", d))

    P = results[(24, "POOLED")]
    print("\n## Primary cell details (H=24h, DAILY+WEEKLY pooled)")
    if not P.get("n_cl"):
        print("no clusters")
        return
    print(f"clusters {P['n_cl']}, rungs {P['n_r']}, mean rungs per cluster {P['rpc']:.2f}")
    print(f"YES hit rate: rungs {P['hit_r']}/{P['n_r']} = {100*P['hit_r']/P['n_r']:.3f}%, "
          f"clusters {P['hit_cl']}/{P['n_cl']}")
    print(f"mean net {f(P['mean'],3)}c, SE {f(P['se'],3)}, t {f(P['t'],2)} (one-sided p-level at the fund bar "
          f"T_CAND {T_CAND:.2f})")
    print(f"losing clusters {P['lose_cl']}, worst single rung {f(P['worst_r'],1)}c")
    print(f"95% CP upper bound on per-rung YES hit rate: {100*P['ub_r']:.3f}% (rungs are nested, so this is "
          f"optimistic); on clusters-with-a-hit: {100*P['ub_cl']:.3f}%")
    print(f"break-even YES hit rate at the average price paid: {100*P['be']:.3f}%")
    print("by close weekday (clusters): " + ", ".join(
        f"{w} {sum(1 for c in P['cl'] if wd(c[0]['close'])==w)}" for w in ("Mon", "Tue", "Wed", "Thu", "Fri")))
    print("cluster list: close UTC | series | rungs | hits | cluster net c")
    for c, v in zip(P["cl"], P["cnet"]):
        ser = "+".join(sorted({"D" if r["series"] == "KXCOPPERD" else "W" for r in c}))
        print(f"  {utc(c[0]['close'])} {wd(c[0]['close'])} | {ser} | {len(c)} | {sum(r['hit'] for r in c)} | {v:.2f}")

    print("\n## Primary cell: halves by date, and entry 1c worse")
    cls = P["cl"]
    k = (len(cls) + 1) // 2
    print(HDR)
    for lab, part in (("first half", cls[:k]), ("second half", cls[k:])):
        flat = [r for c in part for r in c]
        print(line(lab + f" ({utc(part[0][0]['close'])[:10]}..{utc(part[-1][0]['close'])[:10]})" if part else lab,
                   cell(flat, "POOLED")))
    rows_w, st_w = candidates(pack, 24, shift_c=1)
    W = cell(rows_w, "POOLED")
    print(line("entry 1c worse (NO ask + 1c, fee at the worse price)", W))

    print("\n## (1) The fee wall (primary cell, rung-weighted)")
    print(f"average NO price paid {P['avg_price']:.2f}c, average fee {P['avg_fee']:.3f}c per contract, "
          f"so a winning NO earns {100-P['avg_price']-P['avg_fee']:.2f}c on average and a losing one loses "
          f"{P['avg_price']+P['avg_fee']:.2f}c; gross (pre-fee) mean per rung {P['gross_mean_rung']:.3f}c, "
          f"fee takes {P['avg_fee']:.3f}c of it")
    cost = P["avg_price"] + P["avg_fee"]
    print("\n## (2) Expected net cents per contract if the true YES hit rate were h (same prices)")
    for hr in (0.01, 0.02, 0.03):
        print(f"h = {100*hr:.0f}%: {(1-hr)*(100-cost) - hr*cost:+.2f}c   (break-even h = {100*P['be']:.2f}%)")

    print("\n## (3) Fund-rule verdict")
    print(f"primary cell: {verdict(P)} (clusters {P['n_cl']} >= 30: {P['n_cl']>=30}; mean>0: {P['mean']>0}; "
          f"t {f(P['t'])} vs {T_CAND:.2f}: {P['t']==P['t'] and P['t']>=T_CAND}; losing clusters {P['lose_cl']} >= 1: "
          f"{P['lose_cl']>=1})")
    m_r, m_c = extra_closes(P["hit_r"], P["n_r"], P["rpc"], P["be"])
    print(f"further loss-free rungs for the per-rung 95% bound to fall under {100*P['be']:.2f}%: {m_r} "
          f"(= about {m_c} closes at {P['rpc']:.1f} rungs per close; rungs are nested so this understates)")
    cm_r, cm_c = extra_closes(P["hit_cl"], P["n_cl"], 1.0, P["be"])
    print(f"same, treating each close as one Bernoulli trial (cluster hit = any rung hit) against the same "
          f"break-even: {cm_c} further loss-free closes (current cluster-level bound {100*P['ub_cl']:.2f}%)")
    print("\nall cells:")
    for h, lab in HORIZONS:
        for which in ("DAILY", "WEEKLY", "POOLED"):
            print(f"  H={lab} {which}: {verdict(results[(h, which)])}")


if __name__ == "__main__":
    main()
