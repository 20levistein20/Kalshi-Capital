#!/usr/bin/env python3
"""CROSSTENOR-612 -- path-vs-terminal bounds inside one expiry (all path series, incl. WTI MAX/MIN, WHEN-HIT touch markets)
and the 12-22/23/24 expiry calendar.  Read-only: data/snaps/*/*.json.gz, data/meta/rules.json,
research/notes/p4-aaa-history-2026-12-22/gas_prints.csv.  Run:  python3 -I research/notes/crosstenor-612-pathterm-calendar.py

PRE-DECLARATION (written before the numbers below were printed by THIS script; disclosure: the author had already run the older
research/notes/barrier_bounds_scan.py (BARRIER-504) on the same frames and had eyeballed 36 frames of the WHENWTIHIT-90 / WTIDIRY-T90
quotes, so the hard-bound null in section 2 is a re-measurement, not an independent discovery).
 H612-A (hard bound).  For a path market P ("max >= Kp" / "touched Kp") and a terminal rung T ("settle > Kt") on one underlying with the terminal
   reading date inside P's window and Kt >= Kp:  P(P) >= P(T).  Package YES(P)+NO(T) pays >= $1 in every state, so it is a lock when
   ya_P + (1 - yb_T) + fees < 1.  Mirror for a min market: YES(P:'less' Kp) + YES(T:'greater' Kt) with Kt <= Kp.
   Net per contract = 1 - cost - fee_P/C - fee_T/C, fee = ceil(0.07*C*p*(1-p) to the cent) per leg on C = floor(min of the two top-of-book sizes).
 PASS BAR (to call it an idea): >= 3 distinct (pair, UTC-day) clusters with net > 0 at C >= 10, each persisting >= 2 consecutive frames,
   spanning >= 2 UTC days that include a weekday.  (>= 8 independent clusters needed to call anything proven.)
 KILL: any other result -> status rejected.
 H612-B (calendar).  A ladder that is still quoted after the number that decides it has printed (or another event on the same print has
   closed) is the only structure where one side holds resolved information.  Census every event closing 12-22..12-24 by (close, expected
   expiration) from the last frame; anything new vs CROSSTENOR-605 (WTI) is a candidate.  KILL: no candidate besides WTI.
 Inexact tier = path and terminal read different feeds (Pyth vs ICE/other); a lock there is not riskless, so it can only ever be a flag.
"""
import csv
import datetime as dt
import glob
import gzip
import json
import math
import os
import re
import statistics as st
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
UTC = dt.timezone.utc


def U(ts):
    return dt.datetime.fromtimestamp(ts, UTC)


def kfee(px, qty, mult=1.0):
    """engine/fees.py taker rule: round_up_to_cent(M*0.07*C*P*(1-P)); all series here have maker flag 0."""
    if qty <= 0 or px is None:
        return 0.0
    raw = 0.07 * mult * qty * max(0.0, px * (1.0 - px))
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0


# series -> (group, kind, window id, tier)
S = {}


def add(series, group, kind, win=None, tier="exact"):
    for s in series:
        S[s] = (group, kind, win, tier)


add(["KXAAAGASD", "KXAAAGASW", "KXAAAGASM"], "AAAUS", "term")
add(["KXAAAGASMAXM", "KXAAAGASMINM"], "AAAUS", "path", "AAA_DEC")
add(["KXAAAGASMAX", "KXAAAGASMIN"], "AAAUS", "path", "AAA_YR")
add(["KXDIESELD", "KXDIESELW", "KXDIESELMON", "KXDIESELYE"], "DSLUS", "term")
add(["KXDIESELMAXY", "KXDIESELMINY"], "DSLUS", "path", "DSL_YR")
add(["KXGOLDD", "KXGOLDW", "KXGOLDMON", "KXGOLDEVENT"], "GOLD", "term")
add(["KXGOLDHIGHM", "KXGOLDLOWM"], "GOLD", "path", "PYTH_DEC")
add(["KXGOLDDIRY"], "GOLD", "term", None, "inexact")
add(["KXBRENTD", "KXBRENTW", "KXBRENTMON"], "BRENT", "term")
add(["KXBRENTHIGHM", "KXBRENTLOWM"], "BRENT", "path", "PYTH_DEC")
add(["KXNATGASD", "KXNATGASW", "KXNATGASMON"], "NATGAS", "term")
add(["KXNATGASHIGHM", "KXNATGASLOWM"], "NATGAS", "path", "PYTH_DEC")
add(["KXNGASMAX"], "NATGAS", "path", "PYTH_YR", "inexact")
add(["KXCOPPERD", "KXCOPPERW", "KXCOPPERMON", "KXCOPPEREVENT"], "COPPER", "term")
add(["KXCOPPERHIGHM", "KXCOPPERLOWM"], "COPPER", "path", "PYTH_DEC")
add(["KXSILVERD", "KXSILVERW", "KXSILVERMON", "KXSILVEREVENT"], "SILVER", "term")
add(["KXSILVERHIGHM", "KXSILVERLOWM"], "SILVER", "path", "PYTH_DEC")
add(["KXWTI", "KXWTIDIRY"], "WTI", "term", None, "inexact")                       # ICE settle
add(["KXWTIHIGHM", "KXWTILOWM"], "WTI", "path", "PYTH_DEC", "inexact")           # Pyth feed
add(["KXWTIMAX", "KXWTIMIN"], "WTI", "path", "ICE_YR", "inexact")                # ICE settle max/min of the year
add(["KXWHENWTIHIT"], "WTI", "path", "WHEN", "inexact")                          # Pyth WTI touch (id carries strike + deadline)

WIN = {"AAA_DEC": (dt.date(2026, 12, 1), dt.date(2026, 12, 31)), "AAA_YR": (dt.date(2026, 3, 23), dt.date(2026, 12, 31)),
       "DSL_YR": (dt.date(2026, 1, 1), dt.date(2026, 12, 31)), "PYTH_DEC": (dt.date(2026, 12, 9), dt.date(2026, 12, 31)),
       "PYTH_YR": (dt.date(2026, 1, 1), dt.date(2026, 12, 31)), "ICE_YR": (dt.date(2026, 1, 1), dt.date(2026, 12, 31))}


def term_date(event):
    seg = event.split(":", 1)[-1].split("-")
    if len(seg) < 2:
        return None
    m = re.match(r"^(\d\d)([A-Z]{3})(\d\d)", seg[1])
    if not m or m.group(2) not in MON:
        return None
    return dt.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))


def claim(m):
    s = m["series"]
    if s not in S:
        return None
    group, kind, win, tier = S[s]
    st_ = m.get("strike")
    if s == "KXWHENWTIHIT":
        mm = re.match(r"^K:KXWHENWTIHIT-(\d+)-\d+[A-Z]{3}\d+-(\d\d)([A-Z]{3})(\d\d)", m["id"])
        if not mm:
            return None
        K, d_ = float(mm.group(1)), "gt"
        dead = dt.date(2000 + int(mm.group(4)), MON[mm.group(3)], int(mm.group(2)))
        w = (dt.date(2026, 12, 14), dead - dt.timedelta(days=1))
    else:
        if not st_:
            return None
        if st_["type"] == "greater":
            d_, K = "gt", st_["floor"]
        elif st_["type"] == "less":
            d_, K = "lt", st_["cap"]
        else:
            return None
        w = WIN.get(win)
    c = dict(id=m["id"], series=s, event=m["event"], g=group, kind=kind, tier=tier, d=d_, K=K, w=w, m=m,
             yb=m.get("yb"), ya=m.get("ya"), ybs=m.get("ybs") or 0.0, yas=m.get("yas") or 0.0)
    if kind == "term":
        c["tr"] = term_date(m["event"])
        if c["tr"] is None:
            return None
    return c


def lock(P, T):
    """P path claim, T terminal claim.  Returns (cost, lots, net_per_contract, mode) or None."""
    if P["d"] == "gt":                         # YES(P) + NO(T), Kt >= Kp
        if T["d"] != "gt" or not (T["K"] >= P["K"]) or P["ya"] is None or T["yb"] is None:
            return None
        pa, pb = P["ya"], 1.0 - T["yb"]
        qty = min(P["yas"], T["ybs"])
        mode = "YES(P)+NO(T)"
    else:                                      # path-min 'less' Kp: YES(P) + YES(T gt Kt), Kt <= Kp
        if T["d"] != "gt" or not (T["K"] <= P["K"]) or P["ya"] is None or T["ya"] is None:
            return None
        pa, pb = P["ya"], T["ya"]
        qty = min(P["yas"], T["yas"])
        mode = "YES(P)+YES(T)"
    lots = int(math.floor(qty + 1e-9))
    gross = 1.0 - pa - pb
    if lots >= 1:
        fq = kfee(pa, lots, (P["m"].get("fee") or ["k", 1.0])[1]) + kfee(pb, lots, (T["m"].get("fee") or ["k", 1.0])[1])
        net = (gross * lots - fq) / lots
    else:
        net = gross - kfee(pa, 1) - kfee(pb, 1)
    return gross, lots, net, mode, pa, pb


files = sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz")))
print("=" * 100)
print("CROSSTENOR-612  frames: %d  %s -> %s" % (len(files), os.path.relpath(files[0], ROOT), os.path.relpath(files[-1], ROOT)))
day_frames = defaultdict(int)
frames = []
for fp in files:
    d = json.load(gzip.open(fp))
    frames.append(d)
    day_frames[U(d["ts"]).strftime("%a %Y-%m-%d")] += 1
print("frames per UTC day:", dict(day_frames))

# ---------------------------------------------------------------- section 2: hard-bound scan
print("\n" + "=" * 100)
print("SECTION 2  H612-A hard path-vs-terminal bound (all pairs inside one group, terminal date inside the path window)")
agg = defaultdict(lambda: dict(n=0, gross_pos=0, net_pos=0, net_pos10=0, best=(-9,), mid_viol=0, mid_n=0))
clusters = defaultdict(list)        # (tier, P id, T id, UTC day) -> list of frame idx with net>0 at lots>=10
mid_viol = defaultdict(lambda: defaultdict(list))   # (class, pair) -> day -> list of (frame idx, mid_P - mid_T)
for fi, d in enumerate(frames):
    ts = d["ts"]
    day = U(ts).strftime("%m-%d")
    cl = [c for c in (claim(m) for m in d["markets"]) if c]
    byg = defaultdict(list)
    for c in cl:
        byg[c["g"]].append(c)
    for g, L in byg.items():
        Ps = [c for c in L if c["kind"] == "path"]
        Ts = [c for c in L if c["kind"] == "term"]
        for P in Ps:
            if P["w"] is None:
                continue
            for T in Ts:
                if not (P["w"][0] <= T["tr"] <= P["w"][1]):
                    continue
                r = lock(P, T)
                if r is None:
                    continue
                gross, lots, net, mode, pa, pb = r
                tier = "exact" if (P["tier"] == "exact" and T["tier"] == "exact") else "inexact"
                key = (tier, g, P["series"], T["series"], P["d"])
                a = agg[key]
                a["n"] += 1
                if gross > 1e-9:
                    a["gross_pos"] += 1
                if net > 1e-9 and lots >= 1:
                    a["net_pos"] += 1
                    if lots >= 10:
                        a["net_pos10"] += 1
                        clusters[(tier, P["id"], T["id"], day)].append(fi)
                if gross > a["best"][0]:
                    a["best"] = (gross, net, lots, P["id"].split(":")[-1], T["id"].split(":")[-1], U(ts).strftime("%m-%d %H:%MZ"))
                # mid-based diagnostic (both books two-sided, spread <= 8c): 'gt' pairs only
                if P["d"] == "gt" and P["yb"] is not None and P["ya"] is not None and T["yb"] is not None and T["ya"] is not None \
                        and P["ya"] - P["yb"] <= 0.08 and T["ya"] - T["yb"] <= 0.08:
                    dm = (P["yb"] + P["ya"]) / 2 - (T["yb"] + T["ya"]) / 2
                    a["mid_n"] += 1
                    if dm < -0.01:
                        a["mid_viol"] += 1
                        mid_viol[(P["series"] + "->" + T["series"], P["id"].split(":")[-1] + " vs " + T["id"].split(":")[-1])][day].append((fi, round(dm, 3)))
hdr = "tier    group  path series -> terminal series (dir)            pair-frames gross>0 net>0@>=1lot net>0@>=10lots  mid(P)<mid(T)-1c   best gross / net / lots / pair @frame"
print(hdr)
tot = defaultdict(int)
for key in sorted(agg):
    a = agg[key]
    b = a["best"]
    btxt = "-" if b[0] == -9 else "%+.3f / %+.3f / %d / %s vs %s @%s" % (b[0], b[1], b[2], b[3], b[4], b[5])
    print("%-7s %-6s %-14s -> %-12s (%s)  %9d %8d %12d %15d %10d/%-6d   %s" % (key[0], key[1], key[2], key[3], key[4], a["n"], a["gross_pos"], a["net_pos"], a["net_pos10"], a["mid_viol"], a["mid_n"], btxt))
    tot[key[0] + " pair-frames"] += a["n"]
    tot[key[0] + " gross>0"] += a["gross_pos"]
    tot[key[0] + " net>0@>=1"] += a["net_pos"]
    tot[key[0] + " net>0@>=10"] += a["net_pos10"]
print("\nTOTALS", dict(tot))
print("\nclusters with net>0 at >=10 lots, by tier (pair x UTC day, frames listed):")
if not clusters:
    print("  NONE")
for k, v in clusters.items():
    print("  ", k, "frames", v)
n_clu = len(clusters)
print("=> distinct (pair, UTC-day) clusters with net>0 at >=10 lots: %d (bar: >= 3, >= 2 UTC days, persisting >= 2 frames)" % n_clu)

print("\nMID-level soft violations (mid(path) < mid(terminal) - 1c where the hard bound says mid(path) >= mid(terminal)); two-sided books only")
if not mid_viol:
    print("  NONE")
for k, byday in sorted(mid_viol.items(), key=lambda kv: -sum(len(v) for v in kv[1].values())):
    n = sum(len(v) for v in byday.values())
    print("  %-34s %-62s frames %3d  days %s  worst dmid %+.3f" % (k[0], k[1], n, {dd: len(v) for dd, v in sorted(byday.items())}, min(x[1] for v in byday.values() for x in v)))

# ---------------------------------------------------------------- WTI touch vs ICE terminal
print("\n" + "=" * 100)
print("SECTION 3  WTI: Pyth touch (KXWHENWTIHIT-90, deadline Jan 1) vs ICE terminal KXWTIDIRY T90 (Dec 31 settle); reflection says touch ~ 2x terminal")
rows = []
for fi, d in enumerate(frames):
    q = {}
    for m in d["markets"]:
        i = m["id"]
        if i.startswith("K:KXWHENWTIHIT-90-14DEC261700-01JAN27"):
            q["W"] = m
        elif i.startswith("K:KXWTIDIRY-26DEC31H1430-T90"):
            q["D"] = m
    if "W" in q and "D" in q and None not in (q["W"].get("yb"), q["W"].get("ya"), q["D"].get("yb"), q["D"].get("ya")):
        rows.append((fi, d["ts"], q["W"], q["D"]))
print("frames with both two-sided: %d of %d" % (len(rows), len(frames)))
byday = defaultdict(list)
for fi, ts, W, D in rows:
    mw, md = (W["yb"] + W["ya"]) / 2, (D["yb"] + D["ya"]) / 2
    byday[U(ts).strftime("%m-%d")].append((mw, md, W["ya"] - W["yb"], D["ya"] - D["yb"], W["ya"], D["yb"], W["yas"], D["ybs"]))
print("UTC day  n   median mid WHEN90   median mid DIRY T90   median ratio   median WHEN spread   median DIRY spread   min cost of YES(WHEN)+NO(DIRY)   (>1.00 = no lock)")
for dd, v in sorted(byday.items()):
    print("%s  %3d   %.3f              %.3f                 %.2f           %.3f               %.3f               %.3f" % (dd, len(v), st.median(x[0] for x in v), st.median(x[1] for x in v), st.median(x[0] / x[1] for x in v), st.median(x[2] for x in v), st.median(x[3] for x in v), min(x[4] + 1 - x[5] for x in v)))
if rows:
    fi, ts, W, D = rows[-1]
    pa, pb = W["ya"], 1 - D["yb"]
    lots = int(min(W["yas"], D["ybs"]))
    fq = kfee(pa, max(lots, 1)) + kfee(pb, max(lots, 1))
    print("last frame %s: WHEN90 yes %.2f/%.2f (sizes %.1f/%.1f), DIRY T90 yes %.2f/%.2f (sizes %.1f/%.1f); package YES(WHEN)+NO(DIRY) cost %.2f, lots %d, fee at those lots $%.2f"
          % (U(ts).strftime("%m-%d %H:%MZ"), W["yb"], W["ya"], W["ybs"], W["yas"], D["yb"], D["ya"], D["ybs"], D["yas"], pa + pb, lots, fq))
    pT = (D["yb"] + D["ya"]) / 2
    ev_refl = 1.0 + pT      # payoff 2 only if touched and ended <= 90: P = P(touch) - P(end>90) = (2-1) * pT under exact reflection
    print("  payoff is 1 in every state except 2 when the path touches 90 and the Dec-31 settle ends <= 90.  Under exact reflection (touch = 2 x terminal) E[payoff] = 1 + P(terminal>90) = %.3f vs cost %.3f + fees/lot %.3f" % (ev_refl, pa + pb, fq / max(lots, 1)))
    print("  => the package is a model bet (BARRIER-501's reflection trade), not a lock; its capacity is the WHEN ask size %.0f lots and one settlement cluster (Dec 31)." % W["yas"])

# ---------------------------------------------------------------- section 4: calendar census
print("\n" + "=" * 100)
print("SECTION 4  H612-B expiry calendar from the last frame (events closing 2026-12-22 .. 12-24 plus the AAA/EIA/Hormuz events that settle in that window)")
d = frames[-1]
ev = defaultdict(list)
for m in d["markets"]:
    ev[(m["series"], m["event"], m["close"], m.get("exp"))].append(m)
groups = defaultdict(list)
lo, hi = dt.datetime(2026, 12, 22, tzinfo=UTC).timestamp(), dt.datetime(2026, 12, 25, tzinfo=UTC).timestamp()
for (s, e, c, x), L in ev.items():
    if x is not None and lo <= x < hi:
        groups[x].append((s, e.split(":")[-1], c, len(L), sum(m.get("oi") or 0 for m in L)))
print("expected-expiration group | events (series event close n_rungs OI)")
for x, L in sorted(groups.items()):
    closes = sorted({c for _, _, c, _, _ in L})
    flag = "  <-- same expiration, DIFFERENT close times" if len(closes) > 1 else ""
    print(" ", U(x).strftime("%m-%d %H:%MZ"), flag)
    for s, e, c, n, oi in sorted(L, key=lambda t: t[2]):
        print("       %-16s %-24s close %s  rungs %3d  OI %9.0f%s" % (s, e, U(c).strftime("%m-%d %H:%MZ"), n, oi, "   (close - exp = %+.1f h)" % ((c - x) / 3600.0)))
print("""
Reading (every line above is printed by this script; the rest is the rules text in data/meta/rules.json and CROSSTENOR-605 / OVERREACT-812 / OVERREACT-828):
 * close - exp is -6 h for KXHORMUZ* (they close 15:00Z, settle 21:00Z): the PortWatch print arrives inside that gap -> OVERREACT-822 (one weekly, Tuesday print).
 * close - exp is -10 h for KXAAAGASD (close 04:59Z, expiry 15:00Z): the market closes BEFORE AAA publishes -> no stale quote after the print (the 45 state books close at AAA's publication: OVERREACT-828).
 * The 45 KXAAAGASCD<state> day-change books show close 12-30 15:00Z (+168 h) in the frame: that is the NOMINAL close. OVERREACT-828 read the connector's real close_time for the
   settled ones (RI 12-22 08:43:38Z, i.e. AAA's publication) and CROSSTENOR-611's live read of KXAAAGASCDTX-26DEC23 still shows 12-30T15:00Z while the event is open
   (research/notes/crosstenor-611-live-KXAAAGASCDTX-26DEC23.json); I did not re-verify the early close myself. Max OI per state book is 88 contracts: dust either way.
 * KXWTI daily (close 23:30Z) vs KXWTIW (19:30Z) is the only pair on one print with the longer-lived ladder AFTER the print: CROSSTENOR-605. Nothing else in the census shares a print with a different close.
 * The Pyth weeklies (gold/silver/copper 18:45Z, Brent/natgas 22:00Z on Dec 24) replace the Thursday daily: no Dec-24 daily is listed (frame list above), so there is no same-print pair to test.""")

# ---------------------------------------------------------------- section 5: AAA term structure (descriptive; not a lock)
print("\n" + "=" * 100)
print("SECTION 5  AAA gas D / W / M implied location and sd per UTC day (descriptive; normal fit through two-sided mids with 0.02 < mid < 0.98; M has only 3 informative rungs on a 10c grid)")
try:
    import numpy as np
    from scipy.optimize import least_squares
    from scipy.stats import norm

    def fit(pts):
        K = np.array([k for k, _ in pts])
        P = np.array([p for _, p in pts])
        o = np.argsort(K)
        mu0 = float(np.interp(0.5, P[o][::-1], K[o][::-1]))
        sd0 = max((K.max() - K.min()) / 3, 1e-9)
        best = None
        for s0 in (sd0 * 0.3, sd0, sd0 * 3):
            r = least_squares(lambda x: 1 - norm.cdf((K - x[0]) / abs(x[1])) - P, [mu0, s0])
            if best is None or r.cost < best.cost:
                best = r
        return float(best.x[0]), float(abs(best.x[1])), float(np.sqrt(2 * best.cost / len(K)))

    perday = defaultdict(lambda: defaultdict(list))
    for fi, d in enumerate(frames):
        evp = defaultdict(list)
        for m in d["markets"]:
            if m["series"] in ("KXAAAGASD", "KXAAAGASW", "KXAAAGASM") and m["close"] > d["ts"] and (m.get("strike") or {}).get("type") == "greater" \
                    and m.get("yb") is not None and m.get("ya") is not None and m["ya"] - m["yb"] <= 0.08:
                p = (m["yb"] + m["ya"]) / 2
                if 0.02 < p < 0.98:
                    evp[(m["series"], m["close"])].append((m["strike"]["floor"], p))
        for (s, c), pts in evp.items():
            if len(pts) >= 3:
                mu, sd, rms = fit(pts)
                if rms <= 0.03:
                    perday[U(d["ts"]).strftime("%m-%d")][(s, U(c).strftime("%m-%d"))].append((mu, sd))
    print("UTC day  event (series, settle date)    frames   median location   median sd (cents)")
    for dd in sorted(perday):
        for k in sorted(perday[dd]):
            v = perday[dd][k]
            print("%s    %-10s %s            %3d       %.4f            %.2f" % (dd, k[0], k[1], len(v), st.median(x[0] for x in v), 100 * st.median(x[1] for x in v)))
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, "research", "notes", "p4-aaa-history-2026-12-22", "gas_prints.csv")))]
    px = {}
    for r in rows:
        px[r["date"]] = float(r["mid"])
    ds = sorted(px)
    print("\nrealised AAA national regular, h-calendar-day changes (cents) from gas_prints.csv (%s .. %s, %d dates; 12-19/12-20 are page figures):" % (ds[0], ds[-1], len(ds)))
    dd_ = [dt.date.fromisoformat(x) for x in ds]
    idx = {d_: i for i, d_ in enumerate(dd_)}
    for lab, start in (("all dates", dd_[0]), ("December only", dt.date(2026, 12, 1))):
        for h in (1, 3, 6, 9):
            ch = [100 * (px[(d_ + dt.timedelta(days=h)).isoformat()] - px[d_.isoformat()]) for d_ in dd_ if d_ >= start and (d_ + dt.timedelta(days=h)).isoformat() in px]
            if len(ch) > 2:
                print("  %-14s h=%d  n=%2d  mean %+6.2f  sd %5.2f  (overlapping windows: independent clusters about %d)" % (lab, h, len(ch), st.mean(ch), st.stdev(ch), max(1, len(ch) // h)))
except Exception as e:  # numpy/scipy missing
    print("section 5 skipped:", type(e).__name__, e)

print("\n" + "=" * 100)
print("VERDICT (script): H612-A clusters with net>0 at >=10 lots = %d (bar >= 3) -> %s ; H612-B new same-print/different-close pair beyond WTI = none printed -> KILL" % (n_clu, "KILL" if n_clu < 3 else "PASS (check persistence)"))
