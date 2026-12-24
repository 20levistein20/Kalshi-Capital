#!/usr/bin/env python3
"""SPREADMR-210 (researcher spreadmr-A, 2026-12-24): can the perp-vs-ladder TERMINAL basis be harvested net of cost?

READ-ONLY, no network.  Run: python3 -I research/notes/spreadmr210.py   (output saved as spreadmr210.out.txt)

Question.  The six daily ladders settle on a different series than the perp's `ref` (Pyth 1-minute candle at 22:00Z for gold/
silver/copper/Brent/natgas; ICE settle 19:30Z for WTI, close 23:30Z).  Three things are measured here, on every 12-21..12-23 close:
  A. settle-bracket midpoint minus each perp level at the settle instant (ref, last, mid), in price units and bps;
  B. what the perp route would cost (12 bps per fill + the quoted half spread) against that basis;
  C. the ladder route: at 180/120/60 minutes before the close, fit the ladder's own centre c (probit least squares on rung mids)
     and compare |c - bracket mid| with |ref - mid| and |ref + trailing offset - mid|, converted to cents of ATM fair with the
     ladder's fitted width w, against the taker wall (fee ceil(0.07 C P (1-P)) at P=0.5 plus half the ATM spread).
Brackets: 12-21 from research/notes/p8-settled-rungs-2026-12-22/settled_*.json (public get_market results copied by earlier
researchers); 12-22 and 12-23 from the p8-prereg-settle-*.connector-rungs.json files; WTI 12-23 (80.99 yes, 81.49 no) read by me
through get_market on 2026-12-24 02:53Z.  Tapes: union of the merged tape files and data/meta/perp_tape.json (dedup by ts).
WTI print time 19:30:00Z is the repo's ASSUMPTION (not verified here).  Uses outcomes after the fact: a yardstick, not a rule.
"""
import glob, gzip, json, math, os, bisect, statistics as st, datetime as dt
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
N = os.path.join(R, "research/notes")
CS = {"KXBRENTFUTURE": .01, "KXWTIFUTURE": .01, "KXGOLDPERP": .001, "KXSILVERPERP": .1, "KXCOPPERPERP": 1.0, "KXHHGASFUTURE": .1}
SER = [  # name, ladder prefix, perp, settle hms, sample rung step note
    ("brent", "KXBRENTD", "KXBRENTFUTURE", (22, 0, 0)), ("copper", "KXCOPPERD", "KXCOPPERPERP", (22, 0, 0)),
    ("gold", "KXGOLDD", "KXGOLDPERP", (22, 0, 0)), ("silver", "KXSILVERD", "KXSILVERPERP", (22, 0, 0)),
    ("natgas", "KXNATGASD", "KXHHGASFUTURE", (22, 0, 0)), ("wti", "KXWTI", "KXWTIFUTURE", (19, 30, 0))]
DAYS = ["2026-12-21", "2026-12-22", "2026-12-23"]
def utc(day, hms):
    y, m, d = map(int, day.split("-")); return dt.datetime(y, m, d, *hms, tzinfo=dt.timezone.utc).timestamp()

# ---------- brackets -------------------------------------------------------------------------------------------
BR = {}   # (series, day) -> (L, U]
def add(series, day, res):  # res: {strike: 0/1}
    ys = [k for k, v in res.items() if v]; ns = [k for k, v in res.items() if not v]
    assert ys and ns and max(ys) < min(ns), (series, day, res)
    BR[(series, day)] = (max(ys), min(ns))
fn = {"brent": "settled_brent_copper.json", "copper": "settled_brent_copper.json", "gold": "settled_gold.json",
      "silver": "settled_silver.json", "natgas": "settled_natgas.json", "wti": "settled_wti.json"}
pre = {s[0]: s[1] for s in SER}
for s, f in fn.items():
    rows = [r for r in json.load(open(f"{N}/p8-settled-rungs-2026-12-22/{f}")) if r["ticker"].startswith(pre[s] + "-")]
    add(s, "2026-12-21", {r["strike"]: int(r["result"] == "yes") for r in rows})
def conn(fname, day):
    d = json.load(open(f"{N}/{fname}"))
    for ev, rr in d.items():
        if not ev.startswith("KX"): continue
        for s, p in pre.items():
            if ev.startswith(p + "-") and ev.split("-")[0] == p:
                add(s, day, {float(k[1:]): v for k, v in rr.items()})
conn("p8-prereg-settle-2026-12-22.connector-rungs.json", "2026-12-22")
conn("p8-prereg-settle-2026-12-23.connector-rungs.json", "2026-12-23")
add("wti", "2026-12-23", {80.99: 1, 81.49: 0, 81.99: 0})   # read by me, get_market 2026-12-24T02:53Z

# ---------- tape -----------------------------------------------------------------------------------------------
TAPE = {}
for f in ["basismr_305_tape_merged.json.gz", "basismr304_tape_merged.json.gz"]:
    d = json.load(gzip.open(f"{N}/{f}"))
    for k, rows in d.items():
        if k in CS: TAPE.setdefault(k, {}).update({int(r[0]): r for r in rows})
for k, rows in json.load(open(f"{R}/data/meta/perp_tape.json")).items():
    if k in CS: TAPE.setdefault(k, {}).update({int(r[0]): r for r in rows})
TS = {k: sorted(v) for k, v in TAPE.items()}
def row_at(perp, t, maxage=150):
    i = bisect.bisect_right(TS[perp], t) - 1
    if i < 0 or t - TS[perp][i] > maxage: return None
    return TAPE[perp][TS[perp][i]]
print("tape rows per perp:", {k: len(v) for k, v in TS.items()}, "first/last UTC:",
      dt.datetime.fromtimestamp(min(TS['KXGOLDPERP'][0], TS['KXBRENTFUTURE'][0]), dt.UTC).strftime('%m-%d %H:%M'),
      dt.datetime.fromtimestamp(TS['KXGOLDPERP'][-1], dt.UTC).strftime('%m-%d %H:%M'))

# ---------- A + B: settle basis and perp-route wall ------------------------------------------------------------
print("\n== A/B. settle bracket vs perp at the settle instant (row at or before T, age <= 150 s). units = underlying; bps of price")
print("series day | bracket (L,U] mid | ref  last  mid  (each minus bracket mid) | bps: ref-m, last-m, mid-m | perp wall bps = 24 + spread/2")
OFF = {}   # (series, day) -> ref/cs - bracket mid
for s, p, perp, hms in SER:
    for day in DAYS:
        L, U = BR[(s, day)]; m = (L + U) / 2; r = row_at(perp, utc(day, hms))
        if r is None: print(f"{s:7s} {day} no tape row"); continue
        cs = CS[perp]; bid, ask, last, ref = [x / cs for x in r[1:5]]; mid = (bid + ask) / 2
        OFF[(s, day)] = (ref - m, last - m, mid - m, ref, U - L)
        spr_bps = (ask - bid) / mid * 1e4
        print(f"{s:7s} {day[5:]} | ({L:g},{U:g}] {m:.4f} | {ref-m:+.4f} {last-m:+.4f} {mid-m:+.4f} | {1e4*(ref-m)/m:+7.1f} {1e4*(last-m)/m:+7.1f} {1e4*(mid-m)/m:+7.1f} | {24+spr_bps/2:5.1f}"
              f"{'   [ref inside bracket]' if L < ref <= U else ''}")
print("\nperp-route verdict inputs: a perp has no settlement; it converges to its own ref, not to the ladder's series, so a perp position")
print("cannot collect (settle - ref).  The only 'collection' is a ladder rung, which is route C.")

# ---------- C: ladder centre vs perp predictors ---------------------------------------------------------------
FR = [json.load(gzip.open(p)) for p in sorted(glob.glob(f"{R}/data/snaps/*/*.json.gz"))]
FR = [f for f in FR if f.get("ok", True)]
def fit(rungs):
    K = np.array([r[0] for r in rungs]); y = np.array([r[1] for r in rungs]); span = max(K.max() - K.min(), 1e-9)
    k0 = .5 * (K.max() + K.min()); ci = None
    for a in range(len(K) - 1):
        if (y[a] - .5) * (y[a + 1] - .5) <= 0 and y[a] != y[a + 1]:
            ci = K[a] + (.5 - y[a]) * (K[a + 1] - K[a]) / (y[a + 1] - y[a]); break
    best = None
    for cc in ([ci] if ci is not None else []) + [k0, K.min(), K.max()]:
        for ww in (.15, .5, 1.5):
            try:
                r = least_squares(lambda p: norm.cdf((p[0] - K) / math.exp(p[1])) - y, [cc, math.log(ww * span)],
                                  bounds=([K.min() - 5 * span, math.log(span * 1e-3)], [K.max() + 5 * span, math.log(span * 20)]), x_scale=[span, 1.])
            except Exception: continue
            if best is None or r.cost < best.cost - 1e-15: best = r
    return float(best.x[0]), math.exp(best.x[1]), math.sqrt(2 * best.cost / len(K))
def fee_c(p, C=100): return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / C   # cents per contract at 100 lots
WALL_ATM = fee_c(0.5)   # 1.75c
print(f"\n== C. ladder-fit centre c vs perp predictors, at 180/120/60 min before the settle instant.  taker wall at P=0.5: fee {WALL_ATM:.2f}c + half spread")
print("cents = 100*(Phi(err/w)-0.5): the fair-value error each predictor would book as 'edge' on the ATM rung (w = fitted ladder width)")
print("series day cut | frame lead | rungs | c   w | m | err_c err_ref err_P1 | cents_c cents_ref cents_P1 | ATM half-spread c | verdict")
rows_out = []
for s, p, perp, hms in SER:
    for day in DAYS:
        if (s, day) not in OFF: continue
        L, U = BR[(s, day)]; m = (L + U) / 2; T = utc(day, hms)
        # trailing offset P1 = median of previous days' (ref - m) for this series
        prev = [OFF[(s, d)][0] for d in DAYS if d < day and (s, d) in OFF]
        off = st.median(prev) if prev else None
        ev_prefix = {"wti": "K:KXWTI-" + dt.datetime.fromtimestamp(T, dt.UTC).strftime("%y%b%d").upper()}.get(s, f"K:{p}-" + dt.datetime.fromtimestamp(T, dt.UTC).strftime("%y%b%d").upper())
        for cut in (180, 120, 60):
            cand = [f for f in FR if f["ts"] <= T - cut * 60]
            got = None
            for f in reversed(cand):
                if T - f["ts"] > 12 * 3600: break
                mk = [x for x in f["markets"] if x["id"].startswith(ev_prefix) and x.get("yb") is not None and x.get("ya") is not None
                      and x["yb"] > 0 and x["ya"] >= x["yb"] and x["ya"] - x["yb"] <= .10 + 1e-9 and .02 <= (x["yb"] + x["ya"]) / 2 <= .98]
                if len(mk) >= 4: got = (f, mk); break
            if not got: print(f"{s:7s} {day[5:]} {cut:3d} | no frame with >=4 qualifying rungs"); continue
            f, mk = got
            rg = sorted((float(x["strike"]["floor"]), (x["yb"] + x["ya"]) / 2) for x in mk)
            c, w, rms = fit(rg)
            pp = f["perps"].get("P:" + perp); ref = pp["ref"] / pp["cs"]
            atm = min(mk, key=lambda x: abs(float(x["strike"]["floor"]) - c)); hs = (atm["ya"] - atm["yb"]) / 2 * 100
            cents = lambda e: 100 * (norm.cdf(e / w) - .5)
            e_c, e_ref = c - m, ref - m; e_p1 = (ref - off - m) if off is not None else None
            wall = WALL_ATM + hs
            worst = max(abs(cents(e_c)), abs(cents(e_ref)), abs(cents(e_p1)) if e_p1 is not None else 0)
            verdict = "(hindsight error; NOT a P&L test, see D)"
            lead = (T - f["ts"]) / 60
            print(f"{s:7s} {day[5:]} {cut:3d} | {lead:5.0f}m | {len(mk):2d} | {c:.4f} {w:.4f} | {m:.4f} | {e_c:+.4f} {e_ref:+.4f} {('%+.4f' % e_p1) if e_p1 is not None else '  n/a  '} | "
                  f"{cents(e_c):+6.1f} {cents(e_ref):+6.1f} {('%+6.1f' % cents(e_p1)) if e_p1 is not None else '  n/a '} | {hs:.1f} | {verdict} (wall {wall:.1f}c)")
            rows_out.append((s, day, cut, abs(e_c), abs(e_ref), abs(e_p1) if e_p1 is not None else None, abs(cents(e_c)), wall))
n = len(rows_out)
print(f"\nPooled over {n} series-day-cut cells ({len(set((r[0], r[1]) for r in rows_out))} series-days; cells within a day are NOT independent):")
print("  ladder |err| < ref |err| in", sum(r[3] < r[4] for r in rows_out), "cells;  ladder |err| < P1 |err| in",
      sum(r[3] < r[5] for r in rows_out if r[5] is not None), "of", sum(r[5] is not None for r in rows_out))
print("  NOTE the 'cents' columns are hindsight errors against the realised bracket; they include the move after the frame (gold 12-23: +$14 in the last 3 h) so they")
print("  say nothing about edge.  The only valid harvest test is the realised taker P&L in D.")

# ---------- D: realised taker P&L of buying the side a perp-centred fair prefers (outcome from the bracket) -------
print("\n== D. realised taker P&L per contract, 100-lot fee ceil(0.07*C*P*(1-P)) per fill, buy at the displayed ask, hold to settlement")
print("fair for rung K = Phi((centre - K)/w), w = the ladder's OWN fitted width at that frame (so vol is not the variable), centre = ref/cs [P0] or ref/cs - trailing offset [P1]")
print("rule: buy YES if fair-ask > thr, buy NO if bid-fair > thr; one frame per (series, day, cut); outcome YES iff K <= L, NO iff K >= U (rungs inside (L,U) skipped)")
def fee_unit(p): return fee_c(p) / 100.0 * 100 / 100   # per-contract fee in $ at 100 lots = ceil(7*p*(1-p)) cents /100... below recomputed
def fee_per(p): return math.ceil(0.07 * 100 * p * (1 - p) * 100 - 1e-9) / 100 / 100   # $ per contract, 100-lot order, ceil to cent
res = {}
for s_, p, perp, hms in SER:
    for day in DAYS:
        if (s_, day) not in OFF: continue
        L, U = BR[(s_, day)]; T = utc(day, hms)
        prev = [OFF[(s_, d)][0] for d in DAYS if d < day and (s_, d) in OFF]
        off = st.median(prev) if prev else None
        ev_prefix = f"K:{p}-" + dt.datetime.fromtimestamp(T, dt.UTC).strftime("%y%b%d").upper()
        for cut in (180, 120, 60):
            cand = [f for f in FR if f["ts"] <= T - cut * 60]
            got = None
            for f in reversed(cand):
                if T - f["ts"] > 12 * 3600: break
                mk = [x for x in f["markets"] if x["id"].startswith(ev_prefix) and x.get("yb") is not None and x.get("ya") is not None and x["yb"] > 0 and x["ya"] >= x["yb"] and x["ya"] - x["yb"] <= .10 + 1e-9 and .02 <= (x["yb"] + x["ya"]) / 2 <= .98]
                if len(mk) >= 4: got = (f, mk); break
            if not got: continue
            f, mk = got
            c, w, _ = fit(sorted((float(x["strike"]["floor"]), (x["yb"] + x["ya"]) / 2) for x in mk))
            pp = f["perps"]["P:" + perp]; ref = pp["ref"] / pp["cs"]
            allr = [x for x in f["markets"] if x["id"].startswith(ev_prefix) and x.get("yb") is not None and x.get("ya") is not None and x["yb"] >= .01 and x["ya"] <= .99 and x["ya"] >= x["yb"]]
            for name, centre in (("P0 ref", ref), ("P1 ref-off", ref - off if off is not None else None), ("LAD null", c)):
                if centre is None: continue
                for thr in (0.03, 0.05):
                    pnl = []
                    for x in allr:
                        K = float(x["strike"]["floor"])
                        if K <= L: yes = 1
                        elif K >= U: yes = 0
                        else: continue
                        fair = norm.cdf((centre - K) / w)
                        if fair - x["ya"] > thr:
                            pnl.append((yes - x["ya"]) - fee_per(x["ya"]))
                        elif x["yb"] - fair > thr:
                            pn = 1 - x["yb"]; pnl.append(((1 - yes) - pn) - fee_per(pn))
                    res.setdefault((name, thr), {}).setdefault((s_, day), []).extend(pnl)
print("predictor, thr | clusters traded | contracts | mean net $/contract (pooled) | mean of per-cluster means | worst/best cluster mean | clusters >0")
for (name, thr), d in sorted(res.items()):
    cm = [np.mean(v) for v in d.values() if v]; allp = [x for v in d.values() for x in v]
    if not cm: print(name, thr, "no trades"); continue
    se = (np.std(cm, ddof=1) / math.sqrt(len(cm))) if len(cm) > 1 else float("nan")
    print(f"{name:11s} {thr:.2f} | {len(cm):2d} | {len(allp):3d} | {np.mean(allp):+.4f} | {np.mean(cm):+.4f} (cluster s.e. {se:.4f}) | {min(cm):+.3f}/{max(cm):+.3f} | {sum(x > 0 for x in cm)}")
print("\nNOTE: each cluster (series-day) is one settlement draw; rungs and cuts within it are the same bet. 18 clusters at most, 12-21 has no P1.")

print("\n== D2. P1 (ref - trailing offset), thr 0.03, by series-day cluster (mean net $/contract, contracts)")
for k, v in sorted(res[("P1 ref-off", 0.03)].items()):
    print(f"  {k[0]:7s} {k[1][5:]}: n={len(v):3d} mean {np.mean(v):+.3f}" if v else f"  {k[0]:7s} {k[1][5:]}: no trade")
print("  P1 by series (cluster means averaged):")
for s_ in [x[0] for x in SER]:
    cm = [np.mean(v) for k, v in res[("P1 ref-off", 0.03)].items() if k[0] == s_ and v]
    print(f"   {s_:7s} clusters {len(cm)} mean {np.mean(cm) if cm else float('nan'):+.3f}")
cm_ex = [np.mean(v) for k, v in res[("P1 ref-off", 0.03)].items() if v and k[0] != "natgas"]
print(f"  P1 excluding natgas: clusters {len(cm_ex)}, mean of cluster means {np.mean(cm_ex):+.4f}, s.e. {np.std(cm_ex, ddof=1)/math.sqrt(len(cm_ex)):.4f}")
cm_p0 = {k: np.mean(v) for k, v in res[("P0 ref", 0.03)].items() if v}
cm_p1 = {k: np.mean(v) for k, v in res[("P1 ref-off", 0.03)].items() if v}
com = [k for k in cm_p1 if k in cm_p0]
d = [cm_p1[k] - cm_p0[k] for k in com]
print(f"  paired P1 minus P0 on the {len(com)} common clusters: mean {np.mean(d):+.4f}, s.e. {np.std(d, ddof=1)/math.sqrt(len(d)):.4f}, P1 better in {sum(x>0 for x in d)}")
