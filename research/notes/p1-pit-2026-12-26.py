#!/usr/bin/env python3
"""P1 quant: probability integral transform of the crude ladders (KXWTI, KXBRENTD dailies; KXWTIW/KXBRENTW as a check) at 24/8/4 h.

Executes research/notes/p1-pit-2026-12-26.prereg.txt exactly as frozen. Read-only, deterministic (seeds 20261226), numpy + scipy.
    python3 -I research/notes/p1-pit-2026-12-26.py > research/notes/p1-pit-2026-12-26.out.txt      (from the repo root; about 1-2 min)
Reads data/ only through engine.panel (history_markets, history_frames, prints) and engine.fees. Writes nothing. No network.
"""
import calendar
import collections
import math
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import fees, panel  # noqa: E402

DATA = str(ROOT / "data")
SEED = 20261226
B_BOOT, B_NULL = 10000, 200000
HORIZONS = [24, 8, 4]
STALE_S = 5400
SPREAD_CAP = 0.10
MIN_RUNGS = 5
SPLIT_DATE = date(2026, 11, 7)
HOLIDAYS = {date(2026, 9, 7), date(2026, 10, 12), date(2026, 11, 11), date(2026, 11, 26), date(2026, 12, 25)}
ROLLS = [date(2026, 9, 30), date(2026, 10, 30), date(2026, 11, 30)]
PRIMARY = {"WTI": "KXWTI", "BRENT": "KXBRENTD"}
WEEKLY = {"WTIW": "KXWTIW", "BRENTW": "KXBRENTW"}
SIZE = 20


def utc(ts):
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(ts))


# ------------------------------------------------------------------ calendar
def is_td(d):
    return d.weekday() < 5 and d not in HOLIDAYS


def prev_td(d):
    d = d - timedelta(days=1)
    while not is_td(d):
        d -= timedelta(days=1)
    return d


def next_tds(d, k):
    out = []
    while len(out) < k:
        d += timedelta(days=1)
        if is_td(d):
            out.append(d)
    return out


def last3(d):
    if not is_td(d):
        return False
    nd = calendar.monthrange(d.year, d.month)[1]
    tds = [date(d.year, d.month, i) for i in range(1, nd + 1) if is_td(date(d.year, d.month, i))]
    return d in tds[-3:]


POSTROLL = set(x for r in ROLLS for x in next_tds(r, 5))
WD = ["Mon", "Tue", "Wed", "Thu", "Fri"]
CELLS = {
    **{w: (lambda d, i=i: d.weekday() == i) for i, w in enumerate(WD)},
    "LAST3": last3,
    "AFTERGAP": lambda d: (d - prev_td(d)).days >= 2,
    "POSTROLL": lambda d: d in POSTROLL,
}
CELLS_BY_SERIES = {"WTI": WD + ["LAST3", "AFTERGAP"], "BRENT": WD[:4] + ["LAST3", "AFTERGAP", "POSTROLL"]}


# ------------------------------------------------------------------ the fit
def pava_dec(y):
    """Least squares non-increasing fit (equal weights), y ordered by increasing strike."""
    z = [-v for v in y]                      # non-decreasing fit of -y
    vals, wts = [], []
    for v in z:
        vals.append(v)
        wts.append(1)
        while len(vals) > 1 and vals[-2] > vals[-1]:
            v2, w2 = vals.pop(), wts.pop()
            v1, w1 = vals.pop(), wts.pop()
            vals.append((v1 * w1 + v2 * w2) / (w1 + w2))
            wts.append(w1 + w2)
    out = []
    for v, w in zip(vals, wts):
        out += [-v] * w
    return np.clip(np.array(out), 0.0, 1.0)


class Ladder:
    def __init__(self, K, mids, pchip=False):
        order = np.argsort(K)
        self.K = np.asarray(K, float)[order]
        self.mid = np.asarray(mids, float)[order]
        self.S = pava_dec(list(self.mid))
        d = float(np.median(np.diff(self.K)))
        self.D = d
        self.xs = np.concatenate([[self.K[0] - d], self.K, [self.K[-1] + d]])
        self.ss = np.concatenate([[1.0], self.S, [0.0]])
        self.pchip = PchipInterpolator(self.K, self.S) if pchip else None

    def eligible(self):
        return self.S[0] >= 0.75 and self.S[-1] <= 0.25

    def Fcdf(self, x):
        if self.pchip is not None and self.K[0] <= x <= self.K[-1]:
            return 1.0 - float(self.pchip(x))
        return 1.0 - float(np.interp(x, self.xs, self.ss))

    def inv(self, q):
        F = 1.0 - self.ss
        for i in range(len(F) - 1):
            if F[i] >= q:
                return float(self.xs[i])
            if F[i + 1] >= q:
                return float(self.xs[i] + (q - F[i]) / (F[i + 1] - F[i]) * (self.xs[i + 1] - self.xs[i]))
        return float(self.xs[-1])

    def outside(self, x):
        return x < self.K[0] or x > self.K[-1]


# ------------------------------------------------------------------ load
def load():
    hm = panel.history_markets(DATA)
    pr = panel.prints(DATA)
    want = set(PRIMARY.values()) | set(WEEKLY.values())
    ev = collections.defaultdict(list)
    for mid, r in hm.items():
        if r["m"].get("series") in want:
            ev[r["m"]["event"]].append(r)
    frames = {}
    fts = []
    for f in panel.history_frames(DATA):
        fts.append(f["ts"])
        d = collections.defaultdict(list)
        for m in f["markets"]:
            if m.get("series") in want:
                d[m["event"]].append(m)
        frames[f["ts"]] = d
    return hm, pr, ev, frames, sorted(fts)


def build_events(ev, pr, frames):
    E = {}
    for e, rows in ev.items():
        m0 = rows[0]["m"]
        close = min(r["m"]["close"] for r in rows)
        p = pr.get(e)
        E[e] = dict(event=e, series=m0["series"], close=close, print=(p or {}).get("v"), rows=rows,
                    date=date(*time.gmtime(close)[:3]), nfr=sum(1 for t in frames if e in frames[t]))
    grp = collections.defaultdict(list)
    for e, x in E.items():
        grp[(x["series"], x["close"])].append(e)
    dropped = []
    for k, ids in grp.items():
        if len(ids) > 1:
            ids = sorted(ids, key=lambda e: (-E[e]["nfr"], e))
            for e in ids[1:]:
                dropped.append((e, ids[0]))
                del E[e]
    return E, dropped


def rungs_at(x, h, frames, fts):
    """(status, [(K, yb, ya, res_of_rung)]) for event x at horizon h hours. frame = last global frame ts <= close - h."""
    tgt = x["close"] - h * 3600
    cand = [t for t in fts if t <= tgt]
    if not cand or tgt - cand[-1] > STALE_S:
        return "no_frame", None, None
    t = cand[-1]
    assert t <= tgt < x["close"]
    res = {r["m"]["strike"]["floor"]: r.get("res") for r in x["rows"]}
    out = {}
    for m in frames[t].get(x["event"], []):
        st = m.get("strike") or {}
        if st.get("type") != "greater" or st.get("floor") is None:
            continue
        yb, ya = m.get("yb"), m.get("ya")
        out[st["floor"]] = (yb, ya)
    return "frame", t, (out, res)


def select(rd, cap):
    out = []
    for K, (yb, ya) in rd.items():
        if yb is None or ya is None or yb > ya:
            continue
        if cap is not None and ya - yb > cap + 1e-9:
            continue
        out.append((K, yb, ya))
    return sorted(out)


def event_pit(x, h, frames, fts, cap=SPREAD_CAP, pchip=False):
    """dict(status, u, ladder rungs...). status in no_frame | few_rungs | not_eligible | ok."""
    st, t, pay = rungs_at(x, h, frames, fts)
    if st == "no_frame":
        return dict(status="no_frame")
    rd, res = pay
    rg = select(rd, cap)
    if len(rg) < MIN_RUNGS:
        return dict(status="few_rungs", nr=len(rg))
    L = Ladder([r[0] for r in rg], [(r[1] + r[2]) / 2 for r in rg], pchip=pchip)
    if not L.eligible():
        return dict(status="not_eligible", nr=len(rg))
    v = x["print"]
    if v is None:
        return dict(status="no_print")
    u = L.Fcdf(v)
    q1, med, q3 = L.inv(0.25), L.inv(0.5), L.inv(0.75)
    return dict(status="ok", u=u, nr=len(rg), median=med, q1=q1, q3=q3, sig=(q3 - q1) / 1.349, outside=L.outside(v),
                rungs=rg, res=res, ts=t, print=v)


# ------------------------------------------------------------------ statistics
_rng = np.random.default_rng(SEED)
_null = {}


def null_stats(n):
    if n not in _null:
        r = np.random.default_rng(SEED + n)
        U = r.random((B_NULL, n))
        _null[n] = (np.abs(U.mean(1) - 0.5), U.var(1, ddof=1))
    return _null[n]


def p_values(u):
    n = len(u)
    if n < 5:
        return 1.0, 1.0
    am, va = null_stats(n)
    u = np.asarray(u)
    dm = abs(u.mean() - 0.5)
    v = u.var(ddof=1)
    pm = (1 + np.sum(am >= dm - 1e-12)) / (1 + B_NULL)
    pv = 2 * min((1 + np.sum(va <= v + 1e-12)) / (1 + B_NULL), (1 + np.sum(va >= v - 1e-12)) / (1 + B_NULL))
    return float(pm), float(min(pv, 1.0))


def boot_ci(u, days, seed):
    """day-block percentile bootstrap of mean(u) and var(u, ddof 1)."""
    u = np.asarray(u, float)
    ud = sorted(set(days))
    if len(u) < 2 or len(ud) < 2:
        return (float("nan"),) * 4
    ix = {d: i for i, d in enumerate(ud)}
    s1 = np.zeros(len(ud)); s2 = np.zeros(len(ud)); c = np.zeros(len(ud))
    for v, d in zip(u, days):
        i = ix[d]
        s1[i] += v; s2[i] += v * v; c[i] += 1
    r = np.random.default_rng(seed)
    idx = r.integers(0, len(ud), (B_BOOT, len(ud)))
    S1, S2, C = s1[idx].sum(1), s2[idx].sum(1), c[idx].sum(1)
    mean = S1 / C
    ok = C > 1
    var = (S2 - C * mean ** 2)[ok] / (C[ok] - 1)
    return (float(np.percentile(mean, 2.5)), float(np.percentile(mean, 97.5)),
            float(np.percentile(var, 2.5)), float(np.percentile(var, 97.5)))


def holm(ps):
    """ps: dict key->p. Returns dict key->adjusted p (step-down, monotone)."""
    items = sorted(ps.items(), key=lambda kv: kv[1])
    m = len(items)
    adj, run = {}, 0.0
    for i, (k, p) in enumerate(items):
        run = max(run, min(1.0, (m - i) * p))
        adj[k] = run
    return adj


def fmt_cell(u, days, seed):
    n = len(u)
    if n == 0:
        return "n=0"
    mlo, mhi, vlo, vhi = boot_ci(u, days, seed)
    mu = float(np.mean(u))
    va = float(np.var(u, ddof=1)) if n > 1 else float("nan")
    return mu, va, mlo, mhi, vlo, vhi


def sd_u():
    return math.sqrt(1 / 12)


# ------------------------------------------------------------------ pricing (step 3)
def leg_net(price_ask_yes, side, K, yb, ya, v):
    """net cents per contract of one taker leg held to settlement. side YES pays if print > K."""
    if side == "YES":
        px = ya
        win = 1.0 if v > K else 0.0
    else:
        px = round(1.0 - yb, 6)
        win = 1.0 if not v > K else 0.0
    fee = fees.kalshi_fee(px, SIZE) / SIZE
    return (win - px - fee) * 100.0, px, fee * 100.0


def rule_legs(rd, kind, sign):
    """rd = [(K, yb, ya)]. Returns [(side, K, yb, ya)]. kind: 'centre' (sign>0: u mean >0.5), 'width' (sign>0: var>1/12)."""
    def near(target):
        best = None
        for K, yb, ya in rd:
            mid = (yb + ya) / 2
            key = (abs(mid - target), K)
            if best is None or key < best[0]:
                best = (key, (K, yb, ya))
        return best[1] if best and best[0][0] <= 0.05 + 1e-9 else None
    legs = []
    if kind == "centre":
        r = near(0.50)
        if r:
            legs.append(("YES" if sign > 0 else "NO",) + r)
    else:
        lo, hi = near(0.10), near(0.90)
        # mid 0.10 = upper tail (print above a high strike), mid 0.90 = lower tail
        if lo:
            legs.append(("YES" if sign > 0 else "NO",) + lo)
        if hi:
            legs.append(("NO" if sign > 0 else "YES",) + hi)
    return legs


def cluster_boot_mean(vals, days, seed):
    if len(vals) < 2:
        return float("nan"), float("nan")
    ud = sorted(set(days))
    ix = {d: i for i, d in enumerate(ud)}
    s = np.zeros(len(ud)); c = np.zeros(len(ud))
    for v, d in zip(vals, days):
        s[ix[d]] += v; c[ix[d]] += 1
    r = np.random.default_rng(seed)
    idx = r.integers(0, len(ud), (B_BOOT, len(ud)))
    m = s[idx].sum(1) / c[idx].sum(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


# ------------------------------------------------------------------ main
def main():
    hm, pr, ev, frames, fts = load()
    E, dropped = build_events(ev, pr, frames)
    print("# P1 PIT of the crude ladders: executes p1-pit-2026-12-26.prereg.txt (frozen)")
    print(f"history frames {len(fts)}: {utc(fts[0])} .. {utc(fts[-1])}; events kept {len(E)}; duplicate events dropped {dropped}")
    print(f"seed {SEED}, bootstrap {B_BOOT}, exact-null draws {B_NULL}, spread cap {SPREAD_CAP}, min rungs {MIN_RUNGS}, stale limit {STALE_S}s, split {SPLIT_DATE}")
    print("VARIANTS TRIED: V1 (primary: PAVA mid, linear, spread<=0.10), V2 (PCHIP inside the strike range), V3 (no spread cap). Nothing else.")
    # check print vs res
    mism = tot = 0
    for x in E.values():
        v = x["print"]
        for r in x["rows"]:
            fl = (r["m"].get("strike") or {}).get("floor")
            if v is None or fl is None or r.get("res") is None or (r["m"].get("strike") or {}).get("type") != "greater":
                continue
            tot += 1
            mism += (r["res"] == 1.0) != (v > fl)
    print(f"print vs res check: {tot} rungs, {mism} mismatches")
    print("post-roll window dates (Brent):", sorted(d.isoformat() for d in POSTROLL))
    print("federal holidays used:", sorted(d.isoformat() for d in HOLIDAYS))

    variants = {"V1": dict(cap=SPREAD_CAP, pchip=False), "V2": dict(cap=SPREAD_CAP, pchip=True), "V3": dict(cap=None, pchip=False)}
    R = {}   # (variant, short, h, event) -> result
    names = {**PRIMARY, **WEEKLY}
    for vn, kw in variants.items():
        for short, ser in names.items():
            for x in sorted((x for x in E.values() if x["series"] == ser), key=lambda x: x["close"]):
                for h in HORIZONS:
                    R[(vn, short, h, x["event"])] = event_pit(x, h, frames, fts, **kw)

    # ---------- (1) usable ladders
    print("\n## (1) USABLE LADDERS (V1). events listed; frame found; >=5 two-sided tight rungs (usable); quartiles inside strike range (PIT-eligible); print outside the strike range (tail convention used)")
    print("| series | h | listed (frames exist) | frame | usable | PIT-eligible | print outside strikes | median rungs | implied sigma_IQR median [min,max] | |print-median|/sigma median |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for short, ser in names.items():
        evs = [x for x in E.values() if x["series"] == ser and x["nfr"] > 0]
        for h in HORIZONS:
            rr = [R[("V1", short, h, x["event"])] for x in evs]
            fr = sum(r["status"] != "no_frame" for r in rr)
            us = sum(r["status"] in ("ok", "not_eligible") for r in rr)
            ok = [r for r in rr if r["status"] == "ok"]
            sig = [r["sig"] for r in ok]
            zs = [abs(r["print"] - r["median"]) / r["sig"] for r in ok if r["sig"] > 0]
            print(f"| {ser} | {h} | {len(evs)} | {fr} | {us} | {len(ok)} | {sum(r['outside'] for r in ok)} | "
                  f"{np.median([r['nr'] for r in ok]) if ok else float('nan'):.0f} | "
                  f"{(np.median(sig) if sig else float('nan')):.3f} [{(min(sig) if sig else float('nan')):.3f},{(max(sig) if sig else float('nan')):.3f}] | "
                  f"{(np.median(zs) if zs else float('nan')):.2f} |")
    print("(events with no history frame at all, i.e. closing before candles start, are not 'listed'; total events per series incl. those:",
          {s: sum(1 for x in E.values() if x['series'] == ser) for s, ser in names.items()}, ")")

    # ---------- per-event table for primary V1
    print("\n## PER-EVENT PIT (V1, primary series). u = F(print)")
    print("series h event close_utc weekday print median q1 q3 u nrungs")
    for short in PRIMARY:
        for h in HORIZONS:
            for x in sorted((x for x in E.values() if x["series"] == PRIMARY[short]), key=lambda x: x["close"]):
                r = R[("V1", short, h, x["event"])]
                if r["status"] == "ok":
                    print(f"{short} {h} {x['event']} {utc(x['close'])} {WD[x['date'].weekday()]} {r['print']:.2f} {r['median']:.2f} {r['q1']:.2f} {r['q3']:.2f} {r['u']:.3f} {r['nr']}")

    def sample(vn, short, h):
        out = []
        for x in sorted((x for x in E.values() if x["series"] == names[short]), key=lambda x: x["close"]):
            r = R[(vn, short, h, x["event"])]
            if r["status"] == "ok":
                out.append((x, r))
        return out

    # ---------- (2) tests
    fam84, fam12 = {}, {}
    table = {}
    for vn in variants:
        for short in PRIMARY:
            for h in HORIZONS:
                S = sample(vn, short, h)
                # overall
                u = [r["u"] for x, r in S]
                days = [x["date"] for x, r in S]
                pm, pv = p_values(u)
                table[(vn, short, h, "ALL")] = dict(n=len(u), u=u, days=days, pm=pm, pv=pv)
                if vn == "V1":
                    fam12[(short, h, "centre")] = pm
                    fam12[(short, h, "width")] = pv
                for c in CELLS_BY_SERIES[short]:
                    sel = [(x, r) for x, r in S if CELLS[c](x["date"])]
                    u = [r["u"] for x, r in sel]
                    days = [x["date"] for x, r in sel]
                    pm, pv = p_values(u)
                    table[(vn, short, h, c)] = dict(n=len(u), u=u, days=days, pm=pm, pv=pv, ev=[x["event"] for x, r in sel],
                                                    dts=days)
                    if vn == "V1":
                        fam84[(short, h, c, "centre")] = pm
                        fam84[(short, h, c, "width")] = pv
    assert len(fam84) == 84 and len(fam12) == 12, (len(fam84), len(fam12))
    adj84, adj12 = holm(fam84), holm(fam12)

    def row(vn, short, h, c, seedoff):
        t = table[(vn, short, h, c)]
        n = t["n"]
        nd = len(set(t["days"]))
        if n == 0:
            return f"| {short} | {h} | {c} | 0 | 0 | | | | | | | |"
        mu, va, mlo, mhi, vlo, vhi = fmt_cell(t["u"], t["days"], SEED + seedoff)
        a_m = adj84.get((short, h, c, "centre")) if vn == "V1" and c != "ALL" else (adj12.get((short, h, "centre")) if vn == "V1" else None)
        a_v = adj84.get((short, h, c, "width")) if vn == "V1" and c != "ALL" else (adj12.get((short, h, "width")) if vn == "V1" else None)
        flag = "n<5 untested" if n < 5 else ""
        am = f"{a_m:.3f}" if a_m is not None else "-"
        av = f"{a_v:.3f}" if a_v is not None else "-"
        return (f"| {short} | {h} | {c} | {n} | {nd} | {mu:.3f} [{mlo:.3f},{mhi:.3f}] | {va:.4f} [{vlo:.4f},{vhi:.4f}] | "
                f"{t['pm']:.4f} | {am} | {t['pv']:.4f} | {av} | {flag} |")

    hdr = ("| series | h | cell | n events | n days | mean(u) [95% day-boot CI] (null 0.5) | var(u) [95% CI] (null 0.0833) | p centre | Holm adj | p width | Holm adj | note |\n"
           "|---|---|---|---|---|---|---|---|---|---|---|---|")
    for vn in variants:
        print(f"\n## (2) PIT CELLS, variant {vn}" + (" (PRIMARY; Holm families: calendar cells 84, overall cells 12)" if vn == "V1" else " (sensitivity; no Holm column)"))
        print(hdr)
        k = 0
        for short in PRIMARY:
            for h in HORIZONS:
                for c in ["ALL"] + CELLS_BY_SERIES[short]:
                    k += 1
                    print(row(vn, short, h, c, k))
        # pooled
        print(f"\n### pooled WTI+BRENT, variant {vn} (day-block bootstrap; p ignores same-day dependence; NOT in any Holm family)")
        print("| h | cell | n events | n days | mean(u) [95% day-boot CI] | var(u) [95% CI] | p centre (naive) | p width (naive) |\n|---|---|---|---|---|---|---|---|")
        for h in HORIZONS:
            for c in ["ALL"] + WD + ["LAST3", "AFTERGAP"]:
                u, days = [], []
                for short in PRIMARY:
                    S = sample(vn, short, h)
                    for x, r in S:
                        if c == "ALL" or CELLS[c](x["date"]):
                            u.append(r["u"]); days.append(x["date"])
                if not u:
                    continue
                pm, pv = p_values(u)
                mu, va, mlo, mhi, vlo, vhi = fmt_cell(u, days, SEED + 500 + h)
                print(f"| {h} | {c} | {len(u)} | {len(set(days))} | {mu:.3f} [{mlo:.3f},{mhi:.3f}] | {va:.4f} [{vlo:.4f},{vhi:.4f}] | {pm:.4f} | {pv:.4f} |")

    # exact binomial descriptive
    print("\n### descriptive exact binomial sign test of #(u>0.5), V1, single-series cells with n>=5 whose two-sided p < 0.05 (nominal)")
    for (short, h, c), t in sorted(((k[1:], v) for k, v in table.items() if k[0] == "V1"), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
        if t["n"] >= 5:
            kk = sum(1 for u in t["u"] if u > 0.5)
            p = binomtest(kk, t["n"], 0.5).pvalue
            if p < 0.05:
                print(f"{short} h={h} {c}: {kk}/{t['n']} above 0.5, binomial p {p:.4f}")

    # ---------- Holm summary
    print("\n## HOLM SUMMARY (V1)")
    top = sorted(adj84.items(), key=lambda kv: fam84[kv[0]])[:12]
    print("family of 84: smallest raw p -> Holm adjusted (cell: series, horizon, cell, statistic)")
    for k, a in top:
        t = table[("V1", k[0], k[1], k[2])]
        print(f"  {k}: n={t['n']} raw p {fam84[k]:.5f} adjusted {a:.4f}")
    print(f"family of 84: count with raw p < 0.05: {sum(1 for p in fam84.values() if p < 0.05)} (expected by chance among the {sum(1 for k in fam84 if table[('V1',k[0],k[1],k[2])]['n']>=5)} testable ones: about {0.05*sum(1 for k in fam84 if table[('V1',k[0],k[1],k[2])]['n']>=5):.1f}); adjusted < 0.05: {sum(1 for a in adj84.values() if a < 0.05)}")
    print("family of 12 (overall cells):")
    for k, a in sorted(adj12.items(), key=lambda kv: fam12[kv[0]]):
        print(f"  {k}: raw p {fam12[k]:.5f} adjusted {a:.4f}")

    # ---------- survivors
    print("\n## SURVIVORS (all of: Holm-adj p<0.05 in the 84, n>=12, bootstrap CI excludes null, stable in both halves)")
    survivors, below_bar = [], []
    x_by = {x["event"]: x for x in E.values()}
    for k, a in sorted(adj84.items(), key=lambda kv: kv[1]):
        short, h, c, stat = k
        t = table[("V1", short, h, c)]
        if a >= 0.05:
            continue
        mu, va, mlo, mhi, vlo, vhi = fmt_cell(t["u"], t["days"], SEED + 77)
        excl = (mlo > 0.5 or mhi < 0.5) if stat == "centre" else (vlo > 1 / 12 or vhi < 1 / 12)
        halves = [[u for u, d in zip(t["u"], t["days"]) if (d >= SPLIT_DATE) == bool(hv)] for hv in (0, 1)]
        null = 0.5 if stat == "centre" else 1 / 12
        stt = (lambda z: np.mean(z)) if stat == "centre" else (lambda z: np.var(z, ddof=1))
        full = stt(t["u"]) - null
        dh = [stt(z) - null if len(z) >= 4 else None for z in halves]
        stable = all(x is not None for x in dh) and all(np.sign(x) == np.sign(full) and abs(x) >= 0.5 * abs(full) for x in dh)
        nok = t["n"] >= 12
        print(f"  Holm-adj<0.05: {k}: n={t['n']} adj p {a:.4f}; n>=12 {nok}; CI excludes null {excl}; half sizes {[len(z) for z in halves]} "
              f"half deviations {[None if x is None else round(float(x), 4) for x in dh]} full deviation {full:.4f}; stable {stable}")
        (survivors if (nok and excl and stable) else below_bar).append((k, float(np.sign(full)), nok, excl, stable))
    if not survivors:
        print("  NONE passes the pre-registered bar.")
        print("\nVERDICT (pre-registered bar): NULL. No calendar cell is a SURVIVOR; step (3) is not a verdict-bearing result.")
        nom = [(k, p) for k, p in fam84.items() if p < 0.05]
        print(f"(information only) cells with NOMINAL p<0.05, uncorrected, V1: {len(nom)} of 84 tests: " +
              "; ".join(f"{k[0]} h{k[1]} {k[2]} {k[3]} n={table[('V1',k[0],k[1],k[2])]['n']} p={p:.4f}" for k, p in sorted(nom, key=lambda kp: kp[1])))
    else:
        print("  SURVIVORS:", survivors)
    # V2 / V3 sign check for every Holm-adj<0.05 cell
    for (k, sg, nok, excl, stable) in survivors + below_bar:
        short, h, c, stat = k
        for vn in ("V2", "V3"):
            t = table[(vn, short, h, c)]
            u = np.asarray(t["u"])
            dev = (u.mean() - 0.5) if stat == "centre" else (u.var(ddof=1) - 1 / 12)
            pm, pv = p_values(list(u))
            print(f"  {k} under {vn}: n={t['n']} deviation {dev:+.4f} (V1 sign {sg:+.0f}) nominal p {(pm if stat == 'centre' else pv):.4f}")

    def price_cell(short, h, c, stat, sign, label):
        t = table[("V1", short, h, c)]
        tr, te, trd, ted = [], [], [], []
        print(f"  {label}: {short} h={h} {c} {stat} rule sign {sign:+.0f}; per-event legs (K, side, yb, ya, price paid, fee c/contract, net c/contract):")
        for e in t["ev"]:
            r = R[("V1", short, h, e)]
            legs = rule_legs(r["rungs"], stat, sign)
            tot, parts = 0.0, []
            for side, K, yb, ya in legs:
                net, px, fc = leg_net(None, side, K, yb, ya, r["print"])
                tot += net
                parts.append(f"{side}@K{K:g} bid{yb:.2f}/ask{ya:.2f} paid {px:.2f} fee {fc:.2f}c net {net:+.1f}c")
            if not legs:
                print(f"    {e}: no leg (no rung with mid within 0.05 of target)")
                continue
            d = x_by[e]["date"]
            (te if d >= SPLIT_DATE else tr).append(tot)
            (ted if d >= SPLIT_DATE else trd).append(d)
            print(f"    {e} {d} {'test' if d >= SPLIT_DATE else 'train'} u={r['u']:.3f} print {r['print']:.2f}: " + "; ".join(parts) + f" => {tot:+.1f}c")
        for nm, v, dd in (("train", tr, trd), ("test", te, ted)):
            lo, hi = cluster_boot_mean(v, dd, SEED + 99)
            print(f"  RESULT {nm}: n events {len(v)}, net cents per event per contract {np.mean(v) if v else float('nan'):+.2f}, 95% cluster(day)-bootstrap CI [{lo:+.2f},{hi:+.2f}] (x{SIZE} contracts = ${np.mean(v) * SIZE / 100 if v else float('nan'):+.2f} per event)")

    for (k, sg, nok, excl, stable) in survivors:
        price_cell(k[0], k[1], k[2], k[3], sg, "SURVIVOR RULE")
    if below_bar:
        print("\n## BELOW-BAR EXTENSION (NOT a verdict; the cell passes Holm but fails another frozen bar item; priced with the rule frozen in the prereg, one cell only, nothing tuned)")
        for (k, sg, nok, excl, stable) in below_bar:
            print(f"  cell {k}: n>=12 {nok}, CI excludes null {excl}, stable {stable}")
            price_cell(k[0], k[1], k[2], k[3], sg, "BELOW-BAR")
            t = table[("V1", k[0], k[1], k[2])]
            print("  the same cell's events (V1): event date print median sigma_IQR u")
            for e in t["ev"]:
                r = R[("V1", k[0], k[1], e)]
                print(f"    {e} {x_by[e]['date']} {r['print']:.2f} {r['median']:.2f} {r['sig']:.2f} {r['u']:.3f}")

    # ---------- post-hoc forward look at the recorded Monday 2026-12-21 (not pre-registered)
    print("\n## POST-HOC, NOT PRE-REGISTERED, NOT VERDICT-BEARING: u of the recorded daily events closing 2026-12-21..23 (recorded 30-min frames, real two-sided books; the history stops 12-19)")
    rf, rts = {}, []
    for f in panel.frames(DATA, start=1797724800, end=1798070400):
        rts.append(f["ts"])
        d = collections.defaultdict(list)
        for m in f["markets"]:
            if m.get("series") in PRIMARY.values():
                d[m["event"]].append(m)
        rf[f["ts"]] = d
    rts.sort()
    seen = {}
    for f in rf.values():
        for e, ms in f.items():
            seen.setdefault(e, ms[0])
    for e, m in sorted(seen.items(), key=lambda kv: kv[1]["close"]):
        v = (pr.get(e) or {}).get("v")
        if v is None:
            continue
        xx = dict(event=e, close=m["close"], print=v, rows=[])
        out = []
        for h in HORIZONS:
            r = event_pit(xx, h, rf, rts)
            out.append(f"h{h}: " + (f"u={r['u']:.3f} median {r['median']:.2f} ({r['nr']} rungs)" if r["status"] == "ok" else r["status"]))
        print(f"  {e} {utc(m['close'])} {WD[date(*time.gmtime(m['close'])[:3]).weekday()]} print {v:.2f}: " + "; ".join(out))

    # ---------- weeklies check
    print("\n## WEEKLY CHECK (V1; KXWTIW / KXBRENTW; descriptive; a KXWTIW Friday and the KXWTI Friday daily share ONE print)")
    dclose = {(x["series"], x["close"]) for x in E.values()}
    print("| series | h | n | mean(u) [95% CI] | var(u) [95% CI] | p centre | p width | events sharing a daily's close (same print) |\n|---|---|---|---|---|---|---|---|")
    for short in WEEKLY:
        for h in HORIZONS:
            S = sample("V1", short, h)
            u = [r["u"] for x, r in S]
            days = [x["date"] for x, r in S]
            if not u:
                print(f"| {names[short]} | {h} | 0 | | | | | |")
                continue
            pm, pv = p_values(u)
            mu, va, mlo, mhi, vlo, vhi = fmt_cell(u, days, SEED + 900 + h)
            shared = sum(1 for x, r in S if ("KXWTI", x["close"]) in dclose) if short == "WTIW" else 0
            print(f"| {names[short]} | {h} | {len(u)} | {mu:.3f} [{mlo:.3f},{mhi:.3f}] | {va:.4f} [{vlo:.4f},{vhi:.4f}] | {pm:.4f} | {pv:.4f} | {shared} |")
    print("\n## DONE")


if __name__ == "__main__":
    main()
