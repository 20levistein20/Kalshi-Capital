#!/usr/bin/env python3
"""Hard-bound scan between path/touch markets and terminal ladders on the same underlying (read-only).

Reads data/snaps/*/*.json.gz (every recorded frame) and engine/fees.py. Writes nothing under data/.
Usage: python3 research/notes/barrier_bounds_scan.py [--json out.json]

Logic. Two claims A and B with B => A (B true forces A true) give a lock: buy YES(A) at its ask and buy NO(B) at
1 - yes_bid(B). Payoff is >= 1 in every state, so profit/contract >= yb_B - ya_A - fees. For a "less than" path
market A and a "greater than" terminal ladder T with Kt < Kp: {path-lt(Kp)} or {term-gt(Kt)} always holds, so
buy YES(A) + buy YES(T): cost = ya_A + ya_T. Fees use engine.fees.fee on each leg at the lot actually available
(min of the two top-of-book sizes, whole contracts). NO-side sizes are not stored in snaps: the NO ask size is the
YES bid size and the NO bid size is the YES ask size.
"""
import glob
import gzip
import json
import math
import os
import re
import sys
import datetime as dt
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from engine.fees import fee as kfee  # noqa: E402

MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}

# series -> (group, kind, window id, exactness tier)
# kind: term = one reading; path = running extreme over a window
S = {}


def add(series, group, kind, win=None, tier="exact"):
    for s in series:
        S[s] = (group, kind, win, tier)


add(["KXAAAGASD", "KXAAAGASW", "KXAAAGASM"], "AAAUS", "term")
add(["KXAAAGASMAXM", "KXAAAGASMINM"], "AAAUS", "path", "AAA_DEC")
add(["KXAAAGASMAX", "KXAAAGASMIN"], "AAAUS", "path", "AAA_YR")
add(["KXDIESELD", "KXDIESELW", "KXDIESELMON", "KXDIESELYE"], "DSLUS", "term")
add(["KXDIESELMAXY", "KXDIESELMINY"], "DSLUS", "path", "DSL_YR")
add(["KXAAAGASMTX"], "AAATX", "term")
add(["KXAAAGASMAXTX", "KXAAAGASMINTX"], "AAATX", "path", "TX_YR")
add(["KXGOLDD", "KXGOLDW", "KXGOLDMON", "KXGOLDEVENT"], "GOLD", "term")
add(["KXGOLDHIGHM", "KXGOLDLOWM"], "GOLD", "path", "PYTH_DEC")
add(["KXGOLDDIRY"], "GOLD", "term", None, "inexact")  # Pyth XAU/USD feed 346, not 3712
add(["KXBRENTD", "KXBRENTW", "KXBRENTMON"], "BRENT", "term")
add(["KXBRENTHIGHM", "KXBRENTLOWM"], "BRENT", "path", "PYTH_DEC")
add(["KXNATGASD", "KXNATGASW", "KXNATGASMON"], "NATGAS", "term")
add(["KXNATGASHIGHM", "KXNATGASLOWM"], "NATGAS", "path", "PYTH_DEC")
add(["KXCOPPERD", "KXCOPPERW", "KXCOPPERMON", "KXCOPPEREVENT"], "COPPER", "term")
add(["KXCOPPERHIGHM", "KXCOPPERLOWM"], "COPPER", "path", "PYTH_DEC")
add(["KXSILVERD", "KXSILVERW", "KXSILVERMON", "KXSILVEREVENT"], "SILVER", "term")
add(["KXSILVERHIGHM", "KXSILVERLOWM"], "SILVER", "path", "PYTH_DEC")
# WTI: the Pyth-feed path markets have no Pyth terminal ladder; the only terminals are ICE settles (another source)
add(["KXWTI", "KXWTIDIRY"], "WTI", "term", None, "inexact")
add(["KXWTIHIGHM", "KXWTILOWM"], "WTI", "path", "PYTH_DEC", "inexact")
add(["KXWTIMAX", "KXWTIMIN"], "WTI", "path", "ICE_YR", "inexact")  # ICE front-month settles vs Feb-27 contract

# window (start, end) as dates; a terminal reading date inside it is nested
WIN = {"AAA_DEC": (dt.date(2026, 12, 1), dt.date(2026, 12, 31)), "AAA_YR": (dt.date(2026, 3, 23), dt.date(2026, 12, 31)),
       "DSL_YR": (dt.date(2026, 1, 1), dt.date(2026, 12, 31)), "TX_YR": (dt.date(2026, 1, 1), dt.date(2026, 12, 31)),
       "PYTH_DEC": (dt.date(2026, 12, 9), dt.date(2026, 12, 31)), "ICE_YR": (dt.date(2026, 1, 1), dt.date(2026, 12, 31))}
# narrower window id -> wider window id (same measure)
NEST = {("AAA_DEC", "AAA_YR")}


def term_date(event, series):
    seg = event.split(":", 1)[-1].split("-")
    if len(seg) < 2:
        return None
    m = re.match(r"^(\d\d)([A-Z]{3})(\d\d)", seg[1])
    if not m or m.group(2) not in MON:
        return None
    return dt.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))


def claim(m):
    s = m["series"]
    if s not in S or not m.get("strike"):
        return None
    st = m["strike"]
    if st["type"] == "greater":
        d, K = "gt", st["floor"]
    elif st["type"] == "less":
        d, K = "lt", st["cap"]
    else:
        return None
    g, kind, win, tier = S[s]
    c = {"id": m["id"], "series": s, "event": m["event"], "g": g, "kind": kind, "win": win, "tier": tier, "d": d, "K": K,
         "yb": m.get("yb"), "ya": m.get("ya"), "ybs": m.get("ybs") or 0.0, "yas": m.get("yas") or 0.0, "m": m}
    if kind == "term":
        c["tr"] = term_date(m["event"], s)
        if c["tr"] is None:
            return None
    return c


def fee(m, px, q):
    return kfee({}, m, px, q)


def nested(A, B):
    """True if a B-true outcome forces A true given strikes (hard bound). A, B claims in one group, same direction."""
    if A["d"] != B["d"] or A["id"] == B["id"]:
        return False
    ok_k = A["K"] <= B["K"] if A["d"] == "gt" else A["K"] >= B["K"]
    if not ok_k:
        return False
    if A["kind"] == "term" and B["kind"] == "term":
        return A["event"] == B["event"]  # one reading, strike monotone
    if A["kind"] == "path" and B["kind"] == "term":
        w0, w1 = WIN[A["win"]]
        return w0 <= B["tr"] <= w1
    if A["kind"] == "path" and B["kind"] == "path":
        if A["win"] == B["win"]:
            return A["event"] == B["event"]
        return (B["win"], A["win"]) in NEST
    return False


def lock_eval(A, B, mode):
    """mode 'yn': buy YES(A) at ya_A + buy NO(B) at 1-yb_B.  mode 'yy': buy YES(A) + buy YES(B)."""
    if mode == "yn":
        if A["ya"] is None or B["yb"] is None:
            return None
        pA, pB = A["ya"], 1.0 - B["yb"]
        qty = min(A["yas"], B["ybs"])
    else:
        if A["ya"] is None or B["ya"] is None:
            return None
        pA, pB = A["ya"], B["ya"]
        qty = min(A["yas"], B["yas"])
    gross = 1.0 - pA - pB
    qi = math.floor(qty + 1e-9)
    f1 = fee(A["m"], pA, 1) + fee(B["m"], pB, 1)
    fq = fee(A["m"], pA, qi) + fee(B["m"], pB, qi) if qi >= 1 else None
    net1 = gross - f1
    netq = (gross * qi - fq) if qi >= 1 else None
    return {"gross": gross, "net1": net1, "lots": qi, "net_usd": netq, "pA": pA, "pB": pB, "qty": qty}


FAMILIES = {}


def fam(name):
    return FAMILIES.setdefault(name, {"compared": 0, "gross_pos": 0, "net1_pos": 0, "netq_pos": 0, "frames": set(),
                                      "frames_gross": set(), "pairs": set(), "pairs_gross": set(), "events": set(),
                                      "usd": 0.0, "best_gross": -9, "best": None, "hits": [], "within1c": 0, "pairs_all": set()})


def record(name, fi, ts, A, B, mode, r):
    f = fam(name)
    f["compared"] += 1
    f["pairs_all"].add((A["id"], B["id"]))
    if r["gross"] >= -0.0100001:
        f["within1c"] += 1
    if r["gross"] > f["best_gross"]:
        f["best_gross"] = r["gross"]
        f["best"] = (fi, A["id"], B["id"], round(r["gross"], 4), round(r["net1"], 4), r["lots"], r["pA"], r["pB"])
    if r["gross"] > 1e-9:
        f["gross_pos"] += 1
        f["frames_gross"].add(fi)
        f["pairs_gross"].add((A["id"], B["id"]))
    if r["net1"] > 1e-9:
        f["net1_pos"] += 1
    if r["net_usd"] is not None and r["net_usd"] > 1e-9:
        f["netq_pos"] += 1
        f["frames"].add(fi)
        f["pairs"].add((A["id"], B["id"]))
        f["events"].add((A["event"], B["event"]))
        f["usd"] += r["net_usd"]
        f["hits"].append((fi, ts, A["id"], B["id"], mode, round(r["pA"], 4), round(r["pB"], 4), r["lots"],
                          round(r["net_usd"], 2), A["ya"], A["yas"], B["yb"], B["ybs"], B["ya"], B["yas"]))


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz")))
    nframes = 0
    seen_series = defaultdict(set)
    for fi, fp in enumerate(files):
        d = json.load(gzip.open(fp))
        ts = d["ts"]
        nframes += 1
        cl = [c for c in (claim(m) for m in d["markets"]) if c]
        for c in cl:
            seen_series[c["series"]].add(fi)
        byg = defaultdict(list)
        for c in cl:
            byg[c["g"]].append(c)
        for g, L in byg.items():
            for A in L:
                for B in L:
                    if A is B:
                        continue
                    pre = "" if (A["tier"] == "exact" and B["tier"] == "exact") else "X(inexact: other feed/source) "
                    if nested(A, B):
                        r = lock_eval(A, B, "yn")
                        if r:
                            if A["kind"] == "path" and B["kind"] == "term":
                                nm = "i path-%s vs terminal ladder (YES path + NO terminal)" % ("max" if A["d"] == "gt" else "min")
                            elif A["kind"] == "path" and B["kind"] == "path" and A["win"] == B["win"]:
                                nm = "ii-s strike monotonicity inside one path event"
                            elif A["kind"] == "path" and B["kind"] == "path":
                                nm = "ii-w wider path window vs narrower window, same measure"
                            else:
                                nm = "ii-t strike monotonicity inside one terminal ladder"
                            record(pre + nm + " [%s]" % g, fi, ts, A, B, "yn", r)
                            record(pre + nm + " [ALL]", fi, ts, A, B, "yn", r)
                    if A["kind"] == "path" and A["d"] == "lt" and B["kind"] == "term" and B["d"] == "gt":
                        w0, w1 = WIN[A["win"]]
                        if w0 <= B["tr"] <= w1 and B["K"] <= A["K"]:
                            tie = abs(B["K"] - A["K"]) < 1e-12
                            r = lock_eval(A, B, "yy")
                            if r:
                                nm = "iv path-min YES + terminal YES, " + ("same strike (tie risk)" if tie else "terminal strike below")
                                record(pre + nm + " [%s]" % g, fi, ts, A, B, "yy", r)
                                record(pre + nm + " [ALL]", fi, ts, A, B, "yy", r)
        # (v) nested deadlines in one KXWHEN*HIT event: touch by an earlier deadline => touch by a later one
        # (vi) KXWHENWTIHIT earliest deadline (before Jan 1 2027 00:00 ET) => KXWTIHIGHM strictly above any K < strike (same Pyth feed 3063,
        #      WHEN window starts Dec 14 17:00 ET, inside the HIGHM window Dec 9 17:20 ET - Jan 1 00:00 ET)
        whens = []
        for m in d["markets"]:
            mm = re.match(r"^K:(KXWHEN[A-Z]+HIT)-(\d+)-(\w+)-(\d\d)([A-Z]{3})(\d\d)\d{4}$", m["id"])
            if mm:
                dl = dt.date(2000 + int(mm.group(6)), MON[mm.group(5)], int(mm.group(4)))
                whens.append({"id": m["id"], "event": m["event"], "K": float(mm.group(2)), "dl": dl, "yb": m.get("yb"), "ya": m.get("ya"),
                              "ybs": m.get("ybs") or 0.0, "yas": m.get("yas") or 0.0, "m": m, "series": m["series"]})
        for A in whens:
            for B in whens:
                if A["event"] == B["event"] and B["dl"] < A["dl"]:
                    r = lock_eval(A, B, "yn")  # YES(later) + NO(earlier)
                    if r:
                        record("v nested deadlines inside one WHEN*HIT event (YES later + NO earlier)", fi, ts, A, B, "yn", r)
        for B in whens:
            if B["series"] == "KXWHENWTIHIT" and B["dl"] == dt.date(2027, 1, 1):
                for A in cl:
                    if A["series"] == "KXWTIHIGHM" and A["K"] < B["K"]:
                        r = lock_eval(A, B, "yn")  # YES(HIGHM K<90) + NO(WHEN Jan 1)
                        if r:
                            record("vi WHENWTIHIT(Jan 1 deadline) vs KXWTIHIGHM strike below (YES HIGHM + NO WHEN)", fi, ts, A, B, "yn", r)
        # twin lock on AAA (soft tier): MINM(K) YES + yearly MIN(K) NO, or MAXM(K) YES + MAX(K) NO. Needs no pre-window breach.
        by_id = {c["id"]: c for c in cl}
        for c in cl:
            if c["series"] in ("KXAAAGASMINM", "KXAAAGASMAXM"):
                yr = "KXAAAGASMIN" if c["series"] == "KXAAAGASMINM" else "KXAAAGASMAX"
                for y in cl:
                    if y["series"] == yr and abs(y["K"] - c["K"]) < 1e-9:
                        # lock: buy narrow YES (c) + buy wide NO (y): payoff 1 unless wide hit before window start
                        r = lock_eval(c, y, "yn")
                        if r:
                            record("iii twin lock (SOFT: loses if yearly breached before Dec 1): narrow YES + yearly NO, same strike [AAA]", fi, ts, c, y, "yn", r)

    out = {}
    print("frames scanned:", nframes, "from", files[0].split("snaps/")[1], "to", files[-1].split("snaps/")[1])
    for name in sorted(FAMILIES):
        f = FAMILIES[name]
        print("\n== %s" % name)
        print("  distinct pairs %d, pair-frames within 1c of a lock (gross >= -1c) %d" % (len(f["pairs_all"]), f["within1c"]))
        print("  pair-frames compared %d | gross>0 %d (frames %d, distinct pairs %d) | net>0 at 1 lot %d | net>0 at depth %d (frames %d, pairs %d, events %d) | sum $ at depth %.2f | best gross %.3f"
              % (f["compared"], f["gross_pos"], len(f["frames_gross"]), len(f["pairs_gross"]), f["net1_pos"], f["netq_pos"], len(f["frames"]), len(f["pairs"]), len(f["events"]), f["usd"], f["best_gross"]))
        print("  best:", f["best"])
        out[name] = {k: (sorted(v) if isinstance(v, set) else v) for k, v in f.items() if k not in ("hits", "pairs_all")}
        out[name]["hits"] = f["hits"]
    print("\nseries seen (frames present): ", {k: len(v) for k, v in sorted(seen_series.items())})
    if "--json" in sys.argv:
        json.dump(out, open(sys.argv[sys.argv.index("--json") + 1], "w"), default=str)


if __name__ == "__main__":
    main()
