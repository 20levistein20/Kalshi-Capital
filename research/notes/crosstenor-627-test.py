#!/usr/bin/env python3
"""CROSSTENOR-627 step 2: perp level vs ladder centre as the better centre of the print, by tenor (D vs W) and pool.
Pre-registration: crosstenor-627-prereg.txt (sha256 printed). Read-only on data/. Needs the table from crosstenor-627-build.py.
Usage: python3 -I crosstenor-627-test.py TABLE.json [--thr 0.25] [--tried N]
State in any use: history frames have ONE quote an hour (closing bid/ask of the hour), sizes 0, perps are hourly candle closes
(not an index, not a book); recorded frames (2026-12-19 on) are 30-minute frames with the perp's own ref and are a separate check.
"""
import collections, hashlib, json, math, random, statistics as st, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel          # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

DATA = ROOT / "data"
TABLE = Path(sys.argv[1])
THR = float(sys.argv[sys.argv.index("--thr") + 1]) if "--thr" in sys.argv else 0.25
TRIED = int(sys.argv[sys.argv.index("--tried") + 1]) if "--tried" in sys.argv else 0
SQ2 = math.sqrt(2.0)
POOL = {"M": ("KXGOLDD", "KXGOLDW", "KXSILVERD", "KXSILVERW", "KXCOPPERD", "KXCOPPERW"),
        "E": ("KXWTI", "KXBRENTD", "KXBRENTW", "KXNATGASD", "KXNATGASW")}
HBINS = {"D": (2, 4, 8, 24), "W": (8, 24, 48, 72)}
UND = {"KXGOLDD": "G", "KXGOLDW": "G", "KXSILVERD": "S", "KXSILVERW": "S", "KXCOPPERD": "C", "KXCOPPERW": "C",
       "KXBRENTD": "B", "KXBRENTW": "B", "KXWTI": "T", "KXNATGASD": "N", "KXNATGASW": "N"}


def Phi(x): return 0.5 * (1 + math.erf(x / SQ2))
def inv(p):
    lo, hi = -9.0, 9.0
    for _ in range(80):
        m = (lo + hi) / 2
        if Phi(m) < p: lo = m
        else: hi = m
    return (lo + hi) / 2
def ols(pts):
    n = len(pts); xm = math.fsum(x for x, _ in pts) / n; ym = math.fsum(y for _, y in pts) / n
    sxx = math.fsum((x - xm) ** 2 for x, _ in pts)
    if sxx < 1e-12: return None
    b = math.fsum((x - xm) * (y - ym) for x, y in pts) / sxx
    return ym - b * xm, b
def usable(r):
    K, yb, ya = r[0], r[1], r[2]
    if yb is None or ya is None or not 0.0 < yb < ya < 1.0 or ya - yb > 0.06 + 1e-9: return None
    m = (yb + ya) / 2
    return (K, inv(m)) if 0.02 < m < 0.98 else None
def fit_pts(pts):
    if len(pts) < 3: return None
    f = ols(pts)
    if not f or f[1] >= 0: return None
    return -f[0] / f[1], -1.0 / f[1]
def fee_c(px): return kalshi_fee(px, 100, 1.0) / 100
def day(ts): return time.strftime("%F", time.gmtime(ts))
def tstat(v):
    n = len(v)
    if n < 2: return float("nan")
    s = st.stdev(v)
    return st.mean(v) / (s / math.sqrt(n)) if s > 0 else float("nan")

def cluster_slope(rows):
    """rows [(day, x, y)] -> (slope, se, t, n_days, intercept) with day-clustered sandwich SE."""
    n = len(rows); xm = sum(r[1] for r in rows) / n; ym = sum(r[2] for r in rows) / n
    sxx = sum((r[1] - xm) ** 2 for r in rows)
    if sxx < 1e-12: return None
    b = sum((r[1] - xm) * (r[2] - ym) for r in rows) / sxx
    a = ym - b * xm
    g = collections.defaultdict(float)
    for d, x, y in rows: g[d] += (x - xm) * (y - a - b * x)
    G = len(g)
    if G < 3: return None
    var = sum(v * v for v in g.values()) / sxx ** 2 * G / (G - 1)
    se = math.sqrt(var)
    return b, se, b / se if se > 0 else float("nan"), G, a

def main():
    pre = hashlib.sha256((Path(__file__).parent / "crosstenor-627-prereg.txt").read_bytes()).hexdigest()
    print("prereg sha256", pre, "| threshold", THR, "| tried (extra looks, declared)", TRIED)
    rows = json.load(open(TABLE))
    outcomes = panel.outcomes(DATA)
    prints = panel.prints(DATA)
    byev = collections.defaultdict(list)
    for r in rows: byev[(r["ev"], r["src"])].append(r)
    # --- audit: print vs rung results
    bad, ok_ev = [], {}
    for (ev, src), rs in byev.items():
        pv = (prints.get(ev) or {}).get("v")
        if pv is None: bad.append((ev, "no print")); continue
        mism = 0; nchk = 0
        for k, yb, ya, ybs, yas, mid in rs[0]["rungs"]:
            o = outcomes.get(mid)
            if o is None or o[0] not in (0.0, 1.0): continue
            nchk += 1
            if (pv > k) != (o[0] == 1.0): mism += 1
        if nchk == 0: bad.append((ev, "no results")); continue
        if mism: bad.append((ev, f"print {pv} disagrees with {mism}/{nchk} rungs")); continue
        ok_ev[(ev, src)] = pv
    print("events with a print: audited ok", len(ok_ev), "dropped", len(bad)); [print("  drop", b) for b in bad[:12]]
    # --- causal offsets from DAILY events of the same underlying
    ev_gap = collections.defaultdict(list)   # und -> [(close, median(P-c))]
    for (ev, src), rs in byev.items():
        s = rs[0]["s"]
        if rs[0]["t"] != "D": continue
        g = [r["perp"] - r["c"] for r in rs if r["h"] <= 30]
        if len(g) >= 3: ev_gap[UND[s]].append((rs[0]["close"], st.median(g)))
    def offset(s, ts):
        L = [g for c, g in ev_gap[UND[s]] if ts - 7 * 86400 <= c <= ts]
        return st.median(L) if len(L) >= 3 else None
    # --- observations
    obs = []
    for (ev, src), rs in byev.items():
        if (ev, src) not in ok_ev: continue
        s = rs[0]["s"]; ten = rs[0]["t"]
        pool = "M" if s in POOL["M"] else "E"
        for hb in HBINS[ten]:
            cand = [r for r in rs if abs(r["h"] - hb) <= 0.75]
            if not cand: continue
            r = min(cand, key=lambda q: abs(q["h"] - hb))
            off = offset(s, r["ts"])
            if off is None: continue
            x = (r["perp"] - off - r["c"]) / r["sd"]
            y = (ok_ev[(ev, src)] - r["c"]) / r["sd"]
            obs.append({"ev": ev, "s": s, "t": ten, "pool": pool, "hb": hb, "src": src, "x": x, "y": y, "r": r, "off": off,
                        "day": day(r["close"]), "pv": ok_ev[(ev, src)]})
    print("observations", len(obs))

    def trade(o, flip=False):
        r = o["r"]; x = o["x"]
        best = None
        for rg in r["rungs"]:
            k, yb, ya = rg[0], rg[1], rg[2]
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0 or ya - yb > 0.06 + 1e-9: continue
            m = (yb + ya) / 2
            if not 0.25 <= m <= 0.75: continue
            if best is None or abs(m - 0.5) < abs(best[3] - 0.5): best = (k, yb, ya, m, rg[5])
        if best is None: return None
        k, yb, ya, m, mid_id = best
        res = outcomes.get(mid_id)
        if res is None or res[0] not in (0.0, 1.0): return None
        yes = (x > 0) != flip
        px = ya if yes else 1.0 - yb
        pay = res[0] if yes else 1.0 - res[0]
        net = pay - px - fee_c(px)
        # leave-one-out
        others = [p for p in (usable(q) for q in r["rungs"] if q[5] != mid_id) if p]
        loo = fit_pts(others)
        stated = shape = None
        if loo:
            c_l, sd_l = loo
            p_perp = Phi((r["perp"] - o["off"] - k) / sd_l); p_loo = Phi((c_l - k) / sd_l)
            if yes: stated = p_perp - px - fee_c(px); shape = p_loo - px - fee_c(px)
            else: stated = (1 - p_perp) - px - fee_c(px); shape = (1 - p_loo) - px - fee_c(px)
        return {"net": net, "stated": stated, "loo": shape, "cost": px + fee_c(px) - (ya + yb) / 2 * (1 if yes else 1) if False else None,
                "yes": yes, "spread": ya - yb, "ya": ya}

    def daymean(items, key):
        d = collections.defaultdict(list)
        for it in items: d[it["day"]].append(key(it))
        return {k: sum(v) / len(v) for k, v in d.items()}

    print("\n== OUTCOME-FREE: how far the ladder sits from the perp by tenor (offset-adjusted |x|, sd units) and how often the signal fires ==")
    for pool in ("M", "E"):
        for ten in ("D", "W"):
            for hb in HBINS[ten]:
                sub = [o for o in obs if o["pool"] == pool and o["t"] == ten and o["hb"] == hb and o["src"] == "candles"]
                if not sub: continue
                big = [o for o in sub if abs(o["x"]) >= THR]
                print(f"{pool} {ten} {hb:>3}: events {len(sub):>3} median |x| {st.median(abs(o['x']) for o in sub):.3f} p90 |x| {sorted(abs(o['x']) for o in sub)[int(0.9*(len(sub)-1))]:.3f} | |x|>={THR}: {len(big)} events on {len({o['day'] for o in big})} close days")

    rng = random.Random(627)
    print("\n== regressions y=(print-c)/sd on x=(perp-off-c)/sd, day-clustered; history frames only (src candles) ==")
    print("pool tenor hb | events days | lambda  se   t | min detectable (2.8se) | centre bias mean y (t) | Bonferroni z 2.73 / primary: M D 4")
    res = {}
    for src in ("candles", "recorded"):
        print("-- source", src)
        for pool in ("M", "E"):
            for ten in ("D", "W"):
                for hb in HBINS[ten]:
                    sub = [o for o in obs if o["pool"] == pool and o["t"] == ten and o["hb"] == hb and o["src"] == src]
                    if len(sub) < 6: continue
                    cs = cluster_slope([(o["day"], o["x"], o["y"]) for o in sub])
                    if not cs: continue
                    dm = list(daymean(sub, lambda o: o["y"]).values())
                    print(f"{pool} {ten} {hb:>3} | {len(sub):>3} {cs[3]:>3} | {cs[0]:+.3f} {cs[1]:.3f} {cs[2]:+.2f} | {2.8*cs[1]:.2f} | {st.mean(dm):+.3f} ({tstat(dm):+.2f}) | x sd {st.pstdev([o['x'] for o in sub]):.2f}")
                    res[(src, pool, ten, hb)] = (sub, cs)
    print("\n== per-series regressions (candles), D and W pooled by hb for D only ==")
    for s in sorted(set(o["s"] for o in obs)):
        for hb in (2, 4, 8, 24):
            sub = [o for o in obs if o["s"] == s and o["hb"] == hb and o["src"] == "candles"]
            if len(sub) < 8: continue
            cs = cluster_slope([(o["day"], o["x"], o["y"]) for o in sub])
            if cs: print(f"{s:10s} hb {hb:>2} n {len(sub):>3} days {cs[3]:>3} lambda {cs[0]:+.3f} (se {cs[1]:.3f}, t {cs[2]:+.2f}) |x|med {st.median([abs(o['x']) for o in sub]):.2f}")

    print(f"\n== trade layer: |x| >= {THR}, rung nearest 0.5 (mid .25-.75, spread<=.06), side of x, hold, net of fee on a 100 lot ==")
    print("cell | events days | net c (t) | mirror c (t) | x>0 half / x<0 half | date halves | stated edge LOO-centre-P (c) | LOO unshifted (c) | spread c | perm p (dir shuffle)")
    for src in ("candles", "recorded"):
        print("-- source", src)
        for pool in ("M", "E"):
            for ten in ("D", "W"):
                for hb in HBINS[ten]:
                    sub = [o for o in obs if o["pool"] == pool and o["t"] == ten and o["hb"] == hb and o["src"] == src and abs(o["x"]) >= THR]
                    T = []
                    for o in sub:
                        t1 = trade(o); t2 = trade(o, flip=True)
                        if t1 and t2: T.append((o, t1, t2))
                    if len({o["day"] for o, _, _ in T}) < 3: continue
                    items = [dict(day=o["day"], net=t1["net"], mir=t2["net"], up=o["x"] > 0, st=t1["stated"], lo=t1["loo"], sp=t1["spread"]) for o, t1, t2 in T]
                    dn = daymean(items, lambda i: i["net"]); dmir = daymean(items, lambda i: i["mir"])
                    days = sorted(dn); half = len(days) // 2
                    h1 = [dn[d] for d in days[:half]]; h2 = [dn[d] for d in days[half:]]
                    up = daymean([i for i in items if i["up"]], lambda i: i["net"]); dw = daymean([i for i in items if not i["up"]], lambda i: i["net"])
                    stl = [i["st"] for i in items if i["st"] is not None]; lol = [i["lo"] for i in items if i["lo"] is not None]
                    obsmean = st.mean(dn.values())
                    # direction-shuffle placebo
                    cnt = 0; R = 1000
                    nets = [(o, trade(o), trade(o, True)) for o, _, _ in T]
                    for _ in range(R):
                        tot = collections.defaultdict(list)
                        for o, a, b in nets:
                            tot[o["day"]].append(a["net"] if rng.random() < 0.5 else b["net"])
                        if st.mean(sum(v) / len(v) for v in tot.values()) >= obsmean: cnt += 1
                    print(f"{src[:3]} {pool} {ten} {hb:>2} | {len(T):>3} {len(dn):>3} | {100*obsmean:+.2f} ({tstat(list(dn.values())):+.2f}) | {100*st.mean(dmir.values()):+.2f} ({tstat(list(dmir.values())):+.2f}) | "
                          f"{(100*st.mean(up.values()) if up else float('nan')):+.2f} (d{len(up)}) / {(100*st.mean(dw.values()) if dw else float('nan')):+.2f} (d{len(dw)}) | "
                          f"{100*st.mean(h1):+.2f} / {100*st.mean(h2):+.2f} | {100*st.mean(stl) if stl else float('nan'):+.2f} | {100*st.mean(lol) if lol else float('nan'):+.2f} | {100*st.mean(i['sp'] for i in items):.1f} | {cnt/R:.3f}")

    if "--diag" in sys.argv:
        print("\n== DIAGNOSTICS on the primary cell (pool M, tenor D, h 4, candles) and its neighbours; each is one declared extra look ==")
        for hb in (2, 4, 24):
            sub = [o for o in obs if o["pool"] == "M" and o["t"] == "D" and o["hb"] == hb and o["src"] == "candles"]
            full = cluster_slope([(o["day"], o["x"], o["y"]) for o in sub])
            # (a) sign test: print on the perp's side of the ladder centre (|x| >= THR and all x != 0)
            for lab, S in (("all", sub), (f"|x|>={THR}", [o for o in sub if abs(o["x"]) >= THR])):
                dd = collections.defaultdict(list)
                for o in S: dd[o["day"]].append(1.0 if (o["x"] > 0) == (o["y"] > 0) else 0.0)
                v = [sum(a) / len(a) for a in dd.values()]
                n = len(v)
                print(f"hb {hb} sign test {lab}: days {n} share of days where the print sits on the perp's side of the centre {st.mean(v):.3f} (z vs 0.5 = {(st.mean(v)-0.5)/(0.5/math.sqrt(n)):+.2f})")
            # (b) leave the 3 days with the largest |x*y| leverage out
            lev = sorted(sub, key=lambda o: -abs(o["x"]))
            drop_days = {o["day"] for o in lev[:3]}
            cs2 = cluster_slope([(o["day"], o["x"], o["y"]) for o in sub if o["day"] not in drop_days])
            print(f"hb {hb} full lambda {full[0]:+.3f} (t {full[2]:+.2f}, {full[3]} days) | without the 3 largest-|x| days {sorted(drop_days)}: lambda {cs2[0]:+.3f} (t {cs2[2]:+.2f})")
            # (c) date halves
            days = sorted({o["day"] for o in sub}); mid = days[len(days) // 2]
            for lab, S in (("first half", [o for o in sub if o["day"] < mid]), ("second half", [o for o in sub if o["day"] >= mid])):
                c3 = cluster_slope([(o["day"], o["x"], o["y"]) for o in S])
                print(f"hb {hb} {lab} (split at {mid}): days {c3[3]} lambda {c3[0]:+.3f} (se {c3[1]:.3f}, t {c3[2]:+.2f})")
            # (d) without copper
            S = [o for o in sub if not o["s"].startswith("KXCOPPER")]
            c4 = cluster_slope([(o["day"], o["x"], o["y"]) for o in S])
            print(f"hb {hb} gold+silver only: days {c4[3]} lambda {c4[0]:+.3f} (se {c4[1]:.3f}, t {c4[2]:+.2f})")
        sub = [o for o in obs if o["pool"] == "M" and o["t"] == "D" and o["hb"] == 4 and o["src"] == "candles" and abs(o["x"]) >= THR]
        print("primary-cell traded events (|x|>=thr): mean |x| %.2f, series %s, days %d" % (st.mean(abs(o["x"]) for o in sub), dict(collections.Counter(o["s"] for o in sub)), len({o["day"] for o in sub})))
        for o in sorted(sub, key=lambda o: o["day"]):
            t1 = trade(o)
            print("   ", o["day"], o["s"], "x %+.2f y %+.2f off %.4g h %.1f" % (o["x"], o["y"], o["off"], o["r"]["h"]), "net %+.1fc" % (100 * t1["net"]) if t1 else "no rung")

if __name__ == "__main__":
    main()
