#!/usr/bin/env python3
"""SPREADMR-250 (bell E, 2026-12-25): model-free constraint audit between Kalshi commodity ladders, all recorded frames.

Read-only. Reads data/snaps/*/*.json.gz (every frame) and engine/fees.py. Writes nothing under data/.
Run:  python3 -I -W ignore research/notes/spreadmr-20261225-e-constraint-audit.py

PRE-DECLARED (written before the first number was printed; the owners are BARRIER-504, CROSSTENOR-606/610/612/613,
P8 hormuz note; this is an independent re-implementation on every frame through 12-25 00:26Z, including the frames
after the 12-24 12:40Z cut-off of CROSSTENOR-610/RATIOMR-610 and the 12-24/12-25 holiday regime):

Every lock is a two-leg taker package whose payoff is >= $1 in every state if the stated implication holds
(A is implied by B  =>  buy YES(A) at ask, buy NO(B) at 1 - yes_bid(B); gross = yb_B - ya_A per contract).
 F1 strike monotonicity inside one ladder / one same-print class (greater-than rungs: higher strike <= lower strike;
    PMIN 'less' rungs: lower strike <= higher strike). Same-strike twins (D vs W on one close) are both directions.
 F2 path >= terminal: touch/max (any print >= Kp) >= terminal 'above Kt' for Kt >= Kp ; touch/min (any print <= Kp)
    OR terminal 'above Kt' (Kt <= Kp) is certain  -> buy both YES, gross = 1 - ya_P - ya_T.
 F3 nested windows: Dec-window max (min) >= K  =>  year-window max (min) >= K  (AAA).
 F4 Hormuz sum/max bounds: WEEKLY total > Kw >= 7N => PEAK > N ; PEAK > N => total > Kw for Kw <= N.
 F5 (c) 'convexity / butterfly': a digital butterfly is a difference of two adjacent rung differences, so a negative
    butterfly *price* is not an arbitrage on its own; the only executable form is the F1 pair. Reported: adjacent
    mid-price non-monotone count vs executable F1 crossings (the gap between them is the spread).
Fee: engine.fees.fee = ceil_to_cent(0.07*M*C*P*(1-P)) per leg on the leg's own price (NO leg price = 1 - yb).
Sizes: YES ask size = yas; NO ask size = YES bid size ybs (snaps store no NO sizes). Cmax = floor(min leg size);
net is maximised over C in {1,2,5,10,20,50,100,200,500,Cmax<=500} (fee rounding makes small C expensive).
Tests: gross>0 count, executable (Cmax>=1 both legs) count, net>0 count, persistence (consecutive frames).
"""
import datetime as dt
import glob
import gzip
import json
import math
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from engine.fees import fee as kfee  # noqa: E402

CFG = {}  # series -> (underlying, role T|PMAX|PMIN, tier)


def add(series, und, role, tier="exact"):
    for s in series:
        CFG[s] = (und, role, tier)


for u in ("GOLD", "SILVER", "COPPER", "BRENT", "NATGAS"):
    add([f"KX{u}D", f"KX{u}W", f"KX{u}MON"], u, "T")
    add([f"KX{u}HIGHM"], u, "PMAX")
    add([f"KX{u}LOWM"], u, "PMIN")
add(["KXGOLDDIRY"], "GOLD", "T", "inexact")
add(["KXWTI", "KXWTIDIRY"], "WTI", "T", "inexact")
add(["KXWTIHIGHM", "KXWTIMAX"], "WTI", "PMAX", "inexact")
add(["KXWTILOWM", "KXWTIMIN"], "WTI", "PMIN", "inexact")
add(["KXNGASMAX"], "NATGAS", "PMAX", "inexact")
add(["KXNGASMIN"], "NATGAS", "PMIN", "inexact")
add(["KXAAAGASD", "KXAAAGASW", "KXAAAGASM"], "AAA", "T")
add(["KXAAAGASMAXM", "KXAAAGASMAX"], "AAA", "PMAX")
add(["KXAAAGASMINM", "KXAAAGASMIN"], "AAA", "PMIN")
add(["KXDIESELD", "KXDIESELW", "KXDIESELYE"], "DSL", "T")
add(["KXDIESELMON"], "DSL", "T", "inexact")
add(["KXDIESELMAXY"], "DSL", "PMAX")
add(["KXDIESELMINY"], "DSL", "PMIN")
add(["KXTTFD", "KXTTFW", "KXTTFMON"], "TTF", "T")
NEST = {"KXAAAGASMAXM": "KXAAAGASMAX", "KXAAAGASMINM": "KXAAAGASMIN"}  # narrow window -> wide window


def strike_id(mid):
    suf = mid.split("-")[-1]
    suf = re.sub(r"^[A-Z]+(?=\d)", "", suf)
    if re.match(r"^\d+P\d+$", suf):
        suf = suf.replace("P", ".")
    try:
        return float(suf)
    except ValueError:
        return None


def strike_sem(m):
    b = re.search(r"\[\$?([\d,\.]+) or (above|below)\]", m["title"])
    if b:
        return float(b.group(1).replace(",", ""))
    return strike_id(m["id"])


def fee_c(m, px, c):
    return kfee(None, m, px, c)


def best_net(ma, pa, sa, mb, pb, sb, g):
    """Legs A (price pa, size sa) and B (price pb, size sb); gross per contract g. -> (bestC, best net $, net@C=1, Cmax)."""
    if sa is None or sb is None:
        return 0, None, None, 0
    cmax = int(math.floor(min(sa, sb) + 1e-9))
    if cmax < 1:
        return 0, None, None, 0
    best, n1 = (0, -1e9), None
    for c in sorted(set([1, 2, 5, 10, 20, 50, 100, 200, 500, min(cmax, 500)])):
        if c > cmax:
            continue
        net = c * g - fee_c(ma, pa, c) - fee_c(mb, pb, c)
        if c == 1:
            n1 = net
        if net > best[1]:
            best = (c, net)
    return best[0], best[1], n1, cmax


def load():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        d = json.load(gzip.open(f))
        if d.get("ok", True):
            out.append((d["ts"], d["markets"]))
    return out


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else float("nan")


def main():
    frames = load()
    print(f"frames {len(frames)}  first {dt.datetime.utcfromtimestamp(frames[0][0])}Z  last {dt.datetime.utcfromtimestamp(frames[-1][0])}Z")
    rows = defaultdict(list)  # fam -> (fi, key, g, C, net, n1, tier, desc)
    mid_bad = mid_all = 0
    parsed, unparsed = defaultdict(int), defaultdict(int)
    for fi, (ts, mk) in enumerate(frames):
        items = []
        for m in mk:
            s = m["series"]
            if s not in CFG or m.get("status") not in ("active", None) or ts >= (m.get("exp") or 9e18):
                continue
            k = strike_sem(m)
            if k is None:
                unparsed[s] += 1
                continue
            parsed[s] += 1
            und, role, tier = CFG[s]
            items.append((m, s, und, role, tier, k))
        # F1
        cls = defaultdict(list)
        for it in items:
            cls[("T", it[2], it[0]["exp"]) if it[3] == "T" else (it[3], it[2], it[1])].append(it)
        for key, lst in cls.items():
            for a in lst:
                for b in lst:
                    ma, _, _, ra, ta, ka = a
                    mb, _, _, rb, tb, kb = b
                    if ma["id"] == mb["id"]:
                        continue
                    ok = (kb <= ka) if ra == "PMIN" else (kb >= ka)
                    if not ok:
                        continue
                    ya, ybb = ma.get("ya"), mb.get("yb")
                    if ya is None or ybb is None:
                        continue
                    g = ybb - ya
                    tier = "inexact" if "inexact" in (ta, tb) else "exact"
                    C, net, n1, cmax = best_net(ma, ya, ma.get("yas"), mb, 1 - ybb, mb.get("ybs"), g)
                    rows["F1"].append((fi, (ma["id"], mb["id"]), g, C, net, n1, tier, f"{ma['id']} <- {mb['id']}"))
            # F5: adjacent distinct-strike mids inside one series of the class
            byser = defaultdict(list)
            for x in lst:
                if x[0].get("yb") is not None and x[0].get("ya") is not None:
                    byser[x[1]].append(x)
            for s, l2 in byser.items():
                l2.sort(key=lambda x: x[5])
                for i in range(len(l2) - 1):
                    a, b = l2[i], l2[i + 1]
                    if a[5] == b[5]:
                        continue
                    ma_, mb_ = (a[0]["yb"] + a[0]["ya"]) / 2, (b[0]["yb"] + b[0]["ya"]) / 2
                    mid_all += 1
                    bad = (mb_ < ma_ - 1e-12) if key[0] == "PMIN" else (mb_ > ma_ + 1e-12)
                    mid_bad += bad
        # F2
        for p in [x for x in items if x[3] in ("PMAX", "PMIN")]:
            mp, sp, up, rp, tp, kp = p
            for t in [x for x in items if x[3] == "T" and x[2] == up]:
                mt, st, ut, rt, tt, kt = t
                tier = "inexact" if "inexact" in (tp, tt) else "exact"
                if rp == "PMAX":
                    if not kt >= kp:
                        continue
                    ya, ybb = mp.get("ya"), mt.get("yb")
                    if ya is None or ybb is None:
                        continue
                    g = ybb - ya
                    C, net, n1, cmax = best_net(mp, ya, mp.get("yas"), mt, 1 - ybb, mt.get("ybs"), g)
                else:
                    if not kt <= kp:
                        continue
                    yap, yat = mp.get("ya"), mt.get("ya")
                    if yap is None or yat is None:
                        continue
                    g = 1 - yap - yat
                    C, net, n1, cmax = best_net(mp, yap, mp.get("yas"), mt, yat, mt.get("yas"), g)
                rows["F2"].append((fi, (mp["id"], mt["id"]), g, C, net, n1, tier, f"{mp['id']} vs {mt['id']}"))
        # F3
        byser = defaultdict(list)
        for x in items:
            byser[x[1]].append(x)
        for narrow, wide in NEST.items():
            for a in byser.get(narrow, []):
                for b in byser.get(wide, []):
                    ma, _, _, ra, _, ka = a
                    mb, _, _, rb, _, kb = b
                    if (ra == "PMAX" and not kb <= ka) or (ra == "PMIN" and not kb >= ka):
                        continue
                    ya_w, yb_n = mb.get("ya"), ma.get("yb")
                    if ya_w is None or yb_n is None:
                        continue
                    g = yb_n - ya_w
                    C, net, n1, cmax = best_net(mb, ya_w, mb.get("yas"), ma, 1 - yb_n, ma.get("ybs"), g)
                    rows["F3"].append((fi, (ma["id"], mb["id"]), g, C, net, n1, "exact", f"{mb['id']} <- {ma['id']}"))
        # F4
        hw = [m for m in mk if m["series"] == "KXHORMUZWEEKLY" and ts < m["exp"]]
        hp = [m for m in mk if m["series"] == "KXHORMUZPEAK" and ts < m["exp"]]
        for w in hw:
            for p in hp:
                if w["event"].split("-")[-1] != p["event"].split("-")[-1]:
                    continue
                kw, kq = strike_id(w["id"]), strike_id(p["id"])
                if kw is None or kq is None:
                    continue
                if kw >= 7 * kq and w.get("yb") is not None and p.get("ya") is not None:
                    g = w["yb"] - p["ya"]
                    C, net, n1, cmax = best_net(p, p["ya"], p.get("yas"), w, 1 - w["yb"], w.get("ybs"), g)
                    rows["F4"].append((fi, (p["id"], w["id"]), g, C, net, n1, "exact", f"PEAK{kq:g} <- WEEKLY{kw:g}"))
                if kw <= kq and p.get("yb") is not None and w.get("ya") is not None:
                    g = p["yb"] - w["ya"]
                    C, net, n1, cmax = best_net(w, w["ya"], w.get("yas"), p, 1 - p["yb"], p.get("ybs"), g)
                    rows["F4"].append((fi, (w["id"], p["id"]), g, C, net, n1, "exact", f"WEEKLY{kw:g} <- PEAK{kq:g}"))

    print("\nparsed market-frames by series:", dict(sorted(parsed.items())))
    print("unparsed:", dict(unparsed))
    for fam in ("F1", "F2", "F3", "F4"):
        print(f"\n===== {fam}: {len(rows[fam])} pair-frames")
        for tier in ("exact", "inexact"):
            r = [x for x in rows[fam] if x[6] == tier]
            if not r:
                continue
            gs = [x[2] for x in r]
            gp = [x for x in r if x[2] > 1e-12]
            ex = [x for x in gp if x[3] >= 1]
            npos = [x for x in ex if x[4] is not None and x[4] > 0]
            n10 = [x for x in npos if x[3] >= 10]
            print(f" tier {tier}: pair-frames {len(r)}  distinct pairs {len(set(x[1] for x in r))}  frames {len(set(x[0] for x in r))}")
            print(f"   gross g (c): p50 {100*pct(gs,.5):.1f}  p90 {100*pct(gs,.9):.1f}  p99 {100*pct(gs,.99):.1f}  max {100*max(gs):.2f}")
            print(f"   gross>0: {len(gp)}  executable (Cmax>=1 both legs): {len(ex)}  net>0 at best C: {len(npos)}  of which C>=10: {len(n10)}")
            seq = defaultdict(set)
            for x in gp:
                seq[x[1]].add(x[0])
            runs = []
            for v in seq.values():
                v = sorted(v)
                n = 1
                for i in range(1, len(v)):
                    if v[i] == v[i - 1] + 1:
                        n += 1
                    else:
                        runs.append(n)
                        n = 1
                runs.append(n)
            if runs:
                print(f"   gross>0 runs: {len(runs)} over {len(seq)} pairs; longest {max(runs)} frames; runs>=2: {sum(1 for q in runs if q >= 2)}")
            for x in sorted(gp, key=lambda x: -(x[4] if x[4] is not None else -9))[:8]:
                nb = float("nan") if x[4] is None else x[4]
                n1 = float("nan") if x[5] is None else x[5]
                print(f"   top: frame {x[0]:3d} g={100*x[2]:.2f}c C={x[3]} bestnet=${nb:.2f} net@C1=${n1:.3f}  {x[7]}")
    print(f"\n===== F5 adjacent-rung mid non-monotone: {mid_bad} of {mid_all} adjacent pairs ({100*mid_bad/max(1,mid_all):.2f}%)")
    print("\nF1 gross>0 by (series of low-strike leg, series of high-strike leg):")
    c = defaultdict(int)
    for x in rows["F1"]:
        if x[2] > 1e-12:
            a, b = x[7].split(" <- ")
            c[(a.split("-")[0], b.split("-")[0])] += 1
    for k, v in sorted(c.items(), key=lambda kv: -kv[1]):
        print("  ", k, v)


if __name__ == "__main__":
    main()
