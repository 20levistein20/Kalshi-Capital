#!/usr/bin/env python3
"""P1 (Crude) settle scoring and reopening gaps, 2026-12-25.  READ-ONLY research script (quant P1).

Run:  python3 -I research/notes/p1-settle-scoring-2026-12-25.py > research/notes/p1-settle-scoring-2026-12-25.out.txt

Reads only data/snaps/*/*.json.gz, data/meta/{settled,perp_tape,perp_bars}.json, data/cache/perp_candles.json, the committed
2-minute tape archive research/notes/ladderfair-108-interim-2026-12-23-tape-archive.json (cross-check only: it is a copy of
data/meta/perp_tape.json rows) and the hand-copied public connector reads in
research/notes/p1-settle-scoring-2026-12-25.connector-rungs.json.  No network, no Kalshi tool, writes nothing.

REQUESTS (pods/P1/desk/2026-12-24.md):
  1. Brent settle offset, OVERREACT-812: constant -0.52 vs trailing-3-day offset vs the ladder centre, scored on 12-21..12-24
     against the settled KXBRENTD bracket.
  2. WTI 12-24: settled KXWTI bracket vs the (80.49, 80.99] the ladder showed and the frozen ref 80.54; 19:30Z or 23:30Z clock.
  3. Reopening gap of the perps after each closure since 12-19, against the last ref and the ladder centre.

RULES FIXED BEFORE THE NUMBERS WERE LOOKED AT (the frame choices below were made after browsing the raw quotes, not after scoring):
  * A settlement is a bracket (lo, hi]: lo = highest strike that settled YES, hi = lowest strike that settled NO.  The connector gives
    no settlement value, so every "error" is interval-valued: err_mid = prediction - bracket midpoint (resolution +-half the bracket),
    err_iv = 0 if the prediction lies in (lo, hi] else the distance to the nearer edge.
  * Ref at the settle instant = last `ref` tick at or before 22:00:00Z (bars slot 21:30 for 12-21..12-23; the tape for 12-24).
  * Ladder fit: least squares of rung mids on Phi((c-K)/w), rungs with two-sided quotes, spread <= 0.05, mid in [0.03, 0.97],
    at least 3 rungs (the fund's earlier notes use >= 5; with <5 the fit is marked).  When no fit is possible the centre is inverted
    from the single best rung using the last full fit's width scaled by sqrt(time left).
  * Horizons: H3 = the frame nearest 18:45Z (about 3.25 h before the 22:00Z settle, the time the 12-24 perps froze);
    H0 = the last frame before 21:58Z (nowcast).
  * Fees (reported, no edge is claimed anywhere): taker 0.07*p*(1-p) per event contract, perps 12 bps per fill.
"""
import bisect
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import warnings

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

warnings.filterwarnings("ignore")
UTC = dt.timezone.utc
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = lambda *p: os.path.join(ROOT, "data", *p)
NOTES = os.path.join(ROOT, "research", "notes")
Z = lambda x: dt.datetime.fromtimestamp(x, UTC).strftime("%m-%d %H:%M:%S")
Zm = lambda x: dt.datetime.fromtimestamp(x, UTC).strftime("%m-%d %H:%MZ")


def T(mo, d, h, mi=0, s=0):
    return dt.datetime(2026, mo, d, h, mi, s, tzinfo=UTC).timestamp()


def hdr(s):
    print("\n" + "=" * 118 + "\n" + s + "\n" + "=" * 118)


def f(x, nd=2, sign=False):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


def med(a):
    a = [x for x in a if x is not None]
    return float(np.median(a)) if a else float("nan")


# --------------------------------------------------------------------------------------------------------------------
# load
FR = []
for fn in sorted(glob.glob(D("snaps", "*", "*.json.gz"))):
    d = json.load(gzip.open(fn))
    FR.append({"ts": d["ts"], "ok": d.get("ok"), "markets": d["markets"],
               "perps": {p["ticker"]: p for p in d["perps"].values()}})
FRT = [x["ts"] for x in FR]
TAPE = json.load(open(D("meta", "perp_tape.json")))
BARS = json.load(open(D("meta", "perp_bars.json")))
CAND = json.load(open(D("cache", "perp_candles.json")))["candles"]
SETTLED = json.load(open(D("meta", "settled.json")))
ARCH = json.load(open(os.path.join(NOTES, "ladderfair-108-interim-2026-12-23-tape-archive.json")))
CONN = json.load(open(os.path.join(NOTES, "p1-settle-scoring-2026-12-25.connector-rungs.json")))
PB, PW = "KXBRENTFUTURE", "KXWTIFUTURE"
SC = 100.0  # perp prices are quoted in contract units: price/cs with cs = 0.01 -> $/bbl (checked below)


def perp_at(i, tk):
    p = FR[i]["perps"][tk]
    return dict(ref=p["ref"] / p["cs"], bid=(p["bid"] / p["cs"]) if p.get("bid") else None,
                ask=(p["ask"] / p["cs"]) if p.get("ask") else None, last=(p["last"] / p["cs"]) if p.get("last") else None,
                open=int(p["open"]))


def frames_between(t0, t1):
    return [i for i in range(len(FR)) if t0 <= FR[i]["ts"] <= t1]


def last_frame_le(t):
    return bisect.bisect_right(FRT, t) - 1


def first_frame_ge(t):
    return bisect.bisect_left(FRT, t)


# --------------------------------------------------------------------------------------------------------------------
hdr("0. INVENTORY AND CHECKS")
print(f"repo {ROOT}")
print(f"snapshot frames {len(FR)}: {Z(FRT[0])}Z .. {Z(FRT[-1])}Z (median spacing {np.median(np.diff(FRT))/60:.1f} min)")
print("perp contract-size check (cs): ", {tk: sorted({round(x['perps'][tk]['cs'], 6) for x in FR}) for tk in (PB, PW)}, "-> price/cs = $/bbl")
print(f"perp_tape rows {len(TAPE[PB])}: {Z(TAPE[PB][0][0])}Z .. {Z(TAPE[PB][-1][0])}Z (24 h only)")
print(f"perp_bars rows {len(BARS[PB])}: {Z(BARS[PB][0][0])}Z .. {Z(BARS[PB][-1][0])}Z (slot start, [ts, mid, ref, spread, open])")
print(f"perp_candles hourly: {Z(CAND[PB][0][0])}Z .. {Z(CAND[PB][-1][0])}Z")
# candle label convention test (END of the hour), against the committed 2-min tape archive
ts_a = [r[0] for r in ARCH[PB]]
errs_end, errs_start = [], []
cmap = {r[0]: r for r in CAND[PB]}
for lab, r in cmap.items():
    if ts_a[0] + 7200 < lab < ts_a[-1] - 7200:
        i = bisect.bisect_right(ts_a, lab) - 1
        j = bisect.bisect_right(ts_a, lab + 3600) - 1
        errs_end.append(abs(ARCH[PB][i][3] - r[4]))
        errs_start.append(abs(ARCH[PB][j][3] - r[4]))
print(f"candle ts convention: median |tape last at label - candle close| = {np.median(errs_end):.5f} (END label) vs "
      f"{np.median(errs_start):.5f} (START label), n={len(errs_end)} -> label = END of the hour")

# rung results: ledger + connector
RES = {}  # ticker -> (result 1/0, source)
for k, v in SETTLED.items():
    RES[k[2:]] = (int(v[0]), "ledger settled.json")
disagree = 0
for r in CONN["rungs"]:
    v = 1 if r["result"] == "yes" else 0
    if r["ticker"] in RES and RES[r["ticker"]][0] != v:
        disagree += 1
    RES.setdefault(r["ticker"], (v, "connector get_market " + r["fetched_at"]))
print(f"settled rungs available: ledger {len(SETTLED)}, connector {len(CONN['rungs'])}; disagreements where both exist: {disagree}")


def strike_of(tk):
    s = tk.split("-")[-1]
    return float(s[1:])


def bracket(event):
    """(lo, hi, rungs used) from the settled rungs of one event; lo/hi None if open-ended."""
    rs = sorted((strike_of(t), RES[t][0], RES[t][1]) for t in RES if t.rsplit("-", 1)[0] == event and t.rsplit("-", 1)[1].startswith("T"))
    yes = [k for k, v, _ in rs if v == 1]
    no = [k for k, v, _ in rs if v == 0]
    lo = max(yes) if yes else None
    hi = min(no) if no else None
    bad = [k for k in yes if hi is not None and k >= hi] + [k for k in no if lo is not None and k <= lo]
    return lo, hi, rs, bad


# --------------------------------------------------------------------------------------------------------------------
# ladder fit
MID_LO, MID_HI, MAX_SPR = 0.03, 0.97, 0.05


def rungs_of(i, event):
    out = []
    for m in FR[i]["markets"]:
        if m["event"] != event or not m.get("strike") or m["strike"]["type"] != "greater":
            continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or yb <= 0 or ya < yb:
            continue
        mid = (yb + ya) / 2
        if MID_LO - 1e-9 <= mid <= MID_HI + 1e-9 and ya - yb <= MAX_SPR + 1e-9:
            out.append((float(m["strike"]["floor"]), mid))
    return sorted(out)


def fit_ladder(rungs):
    if len(rungs) < 3:
        return None
    K = np.array([r[0] for r in rungs])
    y = np.array([r[1] for r in rungs])
    span = max(K.max() - K.min(), 0.25)
    cint = None
    for a in range(len(K) - 1):
        if (y[a] - 0.5) * (y[a + 1] - 0.5) <= 0 and y[a] != y[a + 1]:
            cint = K[a] + (0.5 - y[a]) * (K[a + 1] - K[a]) / (y[a + 1] - y[a])
            break
    starts = [(c, w) for c in ([cint] if cint is not None else []) + [K.mean(), K.min(), K.max()] for w in (0.1, 0.3, 1.0)]

    def res(p):
        return norm.cdf((p[0] - K) / math.exp(p[1])) - y

    best = None
    for c, w in starts:
        try:
            r = least_squares(res, [c, math.log(w * span)], bounds=([K.min() - 3 * span, math.log(0.02)], [K.max() + 3 * span, math.log(10 * span + 1)]))
        except Exception:
            continue
        if best is None or r.cost < best.cost - 1e-15:
            best = r
    if best is None:
        return None
    return dict(c=float(best.x[0]), w=float(math.exp(best.x[1])), rms=math.sqrt(2 * best.cost / len(K)), n=len(K))


def invert(i, event, w_ref, tau_ref, tau):
    """centre from the single most-central two-sided rung, width = w_ref*sqrt(tau/tau_ref)."""
    rs = rungs_of(i, event)
    if not rs or w_ref is None:
        return None
    K, mid = min(rs, key=lambda r: abs(r[1] - 0.5))
    w = w_ref * math.sqrt(max(tau, 0.05) / tau_ref)
    return dict(c=K + w * norm.ppf(mid), w=w, rms=float("nan"), n=1)


# --------------------------------------------------------------------------------------------------------------------
hdr("1. REQUEST 1 INPUTS: SETTLED BRACKETS (KXBRENTD daily, 22:00Z; KXBRENTW weekly 12-24 shown too)")
BR_DAYS = {"12-15": (12, 15), "12-16": (12, 16), "12-17": (12, 17), "12-21": (12, 21), "12-22": (12, 22), "12-23": (12, 23), "12-24": (12, 24)}
BRK = {}
for k, (mo, dd) in BR_DAYS.items():
    ev = f"KXBRENTD-26DEC{dd}17"
    lo, hi, rs, bad = bracket(ev)
    BRK[k] = (lo, hi)
    print(f"{ev}: bracket ({lo}, {hi}]  width {None if lo is None or hi is None else round(hi-lo, 2)}  inconsistent rungs: {bad}")
    print("     rungs: " + "; ".join(f"T{a}={'YES' if b else 'NO'} [{c}]" for a, b, c in rs if lo is not None and hi is not None and lo - 1.01 <= a <= hi + 1.01))
loW, hiW, rsW, badW = bracket("KXBRENTW-26DEC2417")
print(f"KXBRENTW-26DEC2417 (weekly, same 22:00Z minute candle): bracket ({loW}, {hiW}]  inconsistent: {badW}")
lo24, hi24 = BRK["12-24"]
print(f"intersection of 12-24 daily and weekly: ({max(lo24, loW)}, {min(hi24, hiW)}]  -> {'consistent' if max(lo24, loW) < min(hi24, hiW) else 'CONTRADICTION'}")
BRK["12-24"] = (max(lo24, loW), min(hi24, hiW))
MID = {k: (v[0] + v[1]) / 2 for k, v in BRK.items()}

hdr("1b. REF AT THE SETTLE INSTANT (last ref tick at or before 22:00:00Z), $/bbl")
REF22 = {}
for k, (mo, dd) in BR_DAYS.items():
    t22 = T(mo, dd, 22)
    src = None
    if dd >= 24:
        rows = [r for r in TAPE[PB] if r[0] <= t22]
        REF22[k] = rows[-1][4] * SC
        src = f"perp_tape {Z(rows[-1][0])}Z"
    elif dd >= 21:
        slot = T(mo, dd, 21, 30)
        b = [r for r in BARS[PB] if r[0] == slot][0]
        REF22[k] = b[2] * SC
        src = f"perp_bars slot {Zm(slot)} (last tick of the slot) open-flag {b[4]}"
        rows = [r for r in ARCH[PB] if r[0] <= t22]
        if rows and t22 - rows[-1][0] < 300:
            print(f"   cross-check {k}: archive tape tick {Z(rows[-1][0])}Z ref {rows[-1][4]*SC:.2f} vs bars {b[2]*SC:.2f}")
    else:
        lab = T(mo, dd, 22)
        c = [r for r in CAND[PB] if r[0] == lab][0]
        REF22[k] = c[4] * SC
        src = f"hourly candle close (label {Zm(lab)}), no ref history before 12-19: LAST TRADE, not ref"
    print(f"{k}: ref@22:00Z = {REF22[k]:.2f}   [{src}]")
# connector reference prices (frozen), for the record
for p in CONN["perps"]:
    print(f"connector {p['ticker']} (fetched {p['fetched_at']}): is_open {p['is_open']}, next_open_ts {p['next_open_ts']} = {Z(p['next_open_ts'])}Z, "
          f"reference_price {p['reference_price']*SC:.2f} at {Z(p['reference_price_ts_ms']/1000)}Z")
# when did the tape ref last change on 12-24
for tk in (PB, PW):
    prev, lastchg = None, None
    for r in TAPE[tk]:
        if prev is not None and r[4] != prev:
            lastchg = r
        prev = r[4]
    print(f"{tk}: last ref change in the tape {Z(lastchg[0])}Z -> {lastchg[4]*SC:.2f}; last tape row {Z(TAPE[tk][-1][0])}Z ref {TAPE[tk][-1][4]*SC:.2f}")

OFF = {k: MID[k] - REF22[k] for k in BRK}
ORDER_ALL = ["12-15", "12-16", "12-17", "12-21", "12-22", "12-23", "12-24"]
print("\nrealised offset = bracket midpoint - ref@22:00Z (bracket half-width 0.25 on the daily grid except 12-17: 0.50):")
for k in BRK:
    lo, hi = BRK[k]
    print(f"  {k}: bracket ({lo}, {hi}]  mid {MID[k]:.3f}  ref {REF22[k]:.2f}  offset {OFF[k]:+.3f}   interval ({lo-REF22[k]:+.2f}, {hi-REF22[k]:+.2f}]")

def intersect(days):
    lo_ = max(BRK[d][0] - REF22[d] for d in days)
    hi_ = min(BRK[d][1] - REF22[d] for d in days)
    return lo_, hi_


for lab, days in (("12-21..12-24", ["12-21", "12-22", "12-23", "12-24"]), ("12-15..12-24 (all seven days; the first three use candle last trade)", ORDER_ALL)):
    lo_, hi_ = intersect(days)
    print(f"constant offsets consistent with every day's interval, {lab}: " + (f"({lo_:+.2f}, {hi_:+.2f}]" if lo_ < hi_ else f"EMPTY (lower edge {lo_:+.2f} > upper edge {hi_:+.2f})"))
print("mean offset 12-21..12-24 (bracket midpoints) " + f"{np.mean([OFF[d] for d in ['12-21','12-22','12-23','12-24']]):+.3f}, sd {np.std([OFF[d] for d in ['12-21','12-22','12-23','12-24']], ddof=1):.3f}; constant -0.52 inside every day's interval: "
      + str(all(BRK[d][0] - REF22[d] < -0.52 <= BRK[d][1] - REF22[d] for d in ['12-21', '12-22', '12-23', '12-24'])))

# --------------------------------------------------------------------------------------------------------------------
hdr("1c. LADDER FITS, Brent daily, every frame 18:00Z..22:00Z (centre c, width w, rms, n rungs; offset = c - ref in that frame)")
FITS = {}  # (day, frame idx) -> dict
tau_h = lambda i, mo, dd: (T(mo, dd, 22) - FR[i]["ts"]) / 3600.0
for k, (mo, dd) in BR_DAYS.items():
    if dd < 21:
        continue
    ev = f"K:KXBRENTD-26DEC{dd}17"
    print(f"--- {k}  event {ev}  bracket {BRK[k]}")
    for i in frames_between(T(mo, dd, 17, 40), T(mo, dd, 22)):
        ft = fit_ladder(rungs_of(i, ev))
        FITS[(k, i)] = ft
        p = perp_at(i, PB)
        if ft:
            print(f"  {Z(FRT[i])}Z tau {tau_h(i, mo, dd):4.2f}h ref {p['ref']:6.2f} open {p['open']}  n {ft['n']:2d} c {ft['c']:7.3f} w {ft['w']:5.3f} rms {ft['rms']:.3f}  c-ref {ft['c']-p['ref']:+.3f}")
        else:
            print(f"  {Z(FRT[i])}Z tau {tau_h(i, mo, dd):4.2f}h ref {p['ref']:6.2f} open {p['open']}  n {len(rungs_of(i, ev)):2d} (no fit: <3 rungs in the gate)")

H3, H0 = {}, {}
for k, (mo, dd) in BR_DAYS.items():
    if dd < 21:
        continue
    ev = f"K:KXBRENTD-26DEC{dd}17"
    cand = [i for i in frames_between(T(mo, dd, 18, 15), T(mo, dd, 19, 15)) if FITS.get((k, i))]
    H3[k] = min(cand, key=lambda i: abs(FR[i]["ts"] - T(mo, dd, 18, 45)))
    full = [i for i in frames_between(T(mo, dd, 17, 40), T(mo, dd, 21, 58)) if FITS.get((k, i))]
    H0[k] = full[-1]          # last frame with a >= 3-rung fit (the ladder is decided after it: see the mass table below)
print("\nframes chosen: " + "; ".join(f"{k}: H3 {Zm(FRT[H3[k]])}, H0 = last frame with a >=3-rung fit {Zm(FRT[H0[k]])} (tau {tau_h(H0[k], 12, int(k[3:])):.2f} h)" for k in H3))

LAD = {}
for k, (mo, dd) in BR_DAYS.items():
    if dd < 21:
        continue
    ft3, ft0 = FITS[(k, H3[k])], FITS[(k, H0[k])]
    r3, r0 = perp_at(H3[k], PB)["ref"], perp_at(H0[k], PB)["ref"]
    LAD[k] = dict(c3=ft3["c"], w3=ft3["w"], ref3=r3, c0=ft0["c"], w0=ft0["w"], ref_at_fit0=r0, ref0=REF22[k], n3=ft3["n"], n0=ft0["n"])
    print(f"{k}: H3 frame {Zm(FRT[H3[k]])}: centre {ft3['c']:.3f} (n {ft3['n']}, w {ft3['w']:.3f}) ref {r3:.2f} -> ladder offset {ft3['c']-r3:+.3f}; "
          f"H0 frame {Zm(FRT[H0[k]])}: centre {ft0['c']:.3f} (n {ft0['n']}, w {ft0['w']:.3f}) ref {r0:.2f} -> ladder offset {ft0['c']-r0:+.3f}")

# what the last frames said about the realised bracket (bounds from the rung quotes), all rungs, not only the gated ones
def pgt(i, event, K):
    """(lo, hi) bounds of P(settle > K) from the rung quote at frame i: mid when two-sided, else [bid, 1] / [0, ask]."""
    for m in FR[i]["markets"]:
        if m["event"] == event and m["strike"]["type"] == "greater" and abs(m["strike"]["floor"] - K) < 1e-9:
            yb, ya = m.get("yb"), m.get("ya")
            if yb is not None and ya is not None:
                return (yb + ya) / 2, (yb + ya) / 2
            if yb is not None:
                return yb, 1.0
            if ya is not None:
                return 0.0, ya
    return None


def mass(i, ev, a, b):
    pa, pb = pgt(i, ev, a), pgt(i, ev, b)
    if pa is None or pb is None:
        return None
    return max(0.0, pa[0] - pb[1]), min(1.0, pa[1] - pb[0])


print("\nprobability the ladder put on the realised bracket (P(>lo) - P(>hi) from the rung quotes; a range when a rung is one-sided):")
for k, (mo, dd) in BR_DAYS.items():
    if dd < 21:
        continue
    ev = f"K:KXBRENTD-26DEC{dd}17"
    lo, hi = BRK[k]
    out = []
    for lab, i in (("H3", H3[k]), ("last frame before 21:58Z", last_frame_le(T(mo, dd, 21, 58)))):
        m_ = mass(i, ev, lo, hi)
        out.append(f"{lab} {Zm(FRT[i])[6:]}: " + (f"{m_[0]:.2f}-{m_[1]:.2f}" if m_ else "n/a"))
    print(f"  {k} bracket ({lo}, {hi}]: " + "; ".join(out))

# --------------------------------------------------------------------------------------------------------------------
hdr("1d. SCORING: prediction of the 22:00Z settle bracket on 12-21..12-24 (errors in $/bbl)")
DAYS = ["12-21", "12-22", "12-23", "12-24"]
ORDER = ["12-15", "12-16", "12-17", "12-21", "12-22", "12-23", "12-24"]


def trailing3(day):
    j = ORDER.index(day)
    hist = [OFF[d] for d in ORDER[max(0, j - 3):j]]
    return med(hist), ORDER[max(0, j - 3):j]


EST_812 = {"12-21": -0.666, "12-22": -0.592, "12-23": -0.518, "12-24": -0.444}  # OVERREACT-812 text: -0.592 on 12-22, +0.074/day; -0.666 on 12-21


def iv_err(p, lo, hi):
    return 0.0 if lo < p <= hi else min(abs(p - lo), abs(p - hi))


def score(preds):
    rows = []
    for d in DAYS:
        lo, hi = BRK[d]
        p = preds[d]
        rows.append((d, p, p - MID[d], iv_err(p, lo, hi), lo < p <= hi))
    em = [r[2] for r in rows]
    return rows, math.sqrt(np.mean(np.square(em))), float(np.mean(np.abs(em))), sum(1 for r in rows if r[4])


def build(horizon):
    P = {}
    refs = {d: (LAD[d]["ref3"] if horizon == 3 else LAD[d]["ref0"]) for d in DAYS}
    P["raw ref (offset 0)"] = dict(refs)
    P["constant -0.52"] = {d: refs[d] - 0.52 for d in DAYS}
    tr = {d: trailing3(d) for d in DAYS}
    P["trailing 3-day median offset"] = {d: refs[d] + tr[d][0] for d in DAYS}
    P["OVERREACT-812 dated path (in-sample 12-21/22)"] = {d: refs[d] + EST_812[d] for d in DAYS}
    if horizon == 3:
        P["ladder centre itself"] = {d: LAD[d]["c3"] for d in DAYS}
    else:
        P["ladder offset (c - ref in its own frame) + ref@22:00"] = {d: LAD[d]["ref0"] + (LAD[d]["c0"] - LAD[d]["ref_at_fit0"]) for d in DAYS}
        P["ladder centre itself (last fit frame, not moved to 22:00)"] = {d: LAD[d]["c0"] for d in DAYS}
    return P, tr


PS = {}
for horizon, label in ((0, "H0 nowcast: ref@22:00Z; ladder = last frame with a >=3-rung fit (tau 1.8-2.7 h, the ladder is nearly decided after it)"),
                       (3, "H3: ref and ladder at the frame nearest 18:45Z (3.25 h before the settle; on 12-24 this is when the perp froze)")):
    print(f"\n--- {label}")
    P, tr = build(horizon)
    PS[horizon] = P
    if horizon == 0:
        print("trailing-3 inputs (offsets used): " + "; ".join(f"{d}: {f(tr[d][0],3,True)} from {tr[d][1]} = {[round(OFF[x],3) for x in tr[d][1]]}" for d in DAYS))
        print("   (12-15/16/17 offsets use the 22:00Z hourly-candle LAST TRADE, not ref: only series that exists before 12-19)")
    print(f"{'predictor':58s} " + " ".join(f"{d:>22s}" for d in DAYS) + "   RMS(mid)  MAE(mid)  in-bracket")
    for nm, pr in P.items():
        rows, rms, mae, hit = score(pr)
        cells = " ".join(f"{r[1]:7.2f} e{r[2]:+.2f}/iv{r[3]:.2f}{'*' if r[4] else ' '}" for r in rows)
        print(f"{nm:58s} {cells}   {rms:6.3f}   {mae:6.3f}   {hit}/4")
    print("   cell = prediction, e = prediction - bracket midpoint, iv = distance to the bracket (0 inside), * = inside (lo, hi]")

print("\nbracket-resolution caveat: the daily bracket is 0.50 wide, so any |e| <= 0.25 is inside the bracket; predictions that differ by less than that cannot be ranked on one day.")
print("out-of-sample split (the -0.52 constant and the 812 path were written on 12-22 after 12-21/22 data): RMS(mid) on 12-23 and 12-24 only, and on 12-21/22 only")
for horizon in (0, 3):
    P = PS[horizon]
    print(f"  horizon H{horizon}:")
    for nm in P:
        print(f"     {nm:58s} 12-23/24 RMS {math.sqrt(np.mean([(P[nm][d]-MID[d])**2 for d in ('12-23','12-24')])):.3f}    12-21/22 RMS {math.sqrt(np.mean([(P[nm][d]-MID[d])**2 for d in ('12-21','12-22')])):.3f}")

print("\nprobability score of each predictor's centre (normal with the ladder's own H3 width w3 for that day), mass on the realised bracket; mean log mass (higher is better):")
for horizon in (3,):
    P = PS[horizon]
    print(f"{'predictor':58s} " + " ".join(f"{d:>9s}" for d in DAYS) + "   mean log   (w3: " + ", ".join(f"{LAD[d]['w3']:.2f}" for d in DAYS) + ")")
    for nm, pr in P.items():
        ms = []
        for d in DAYS:
            lo, hi = BRK[d]
            w = LAD[d]["w3"]
            ms.append(norm.cdf((hi - pr[d]) / w) - norm.cdf((lo - pr[d]) / w))
        print(f"{nm:58s} " + " ".join(f"{x:9.3f}" for x in ms) + f"   {np.mean(np.log(ms)):+.3f}")

# cents at the centre rung
hdr("1e. ERROR IN CENTS OF FAIR AT THE CENTRE RUNG:  100*(Phi(err/sigma) - 0.5), err vs bracket midpoint, sigma = the ladder's fitted width at that horizon")
for horizon in (0, 3):
    P = PS[horizon]
    key = "w3" if horizon == 3 else "w0"
    print(f"--- horizon H{horizon}")
    print(f"{'predictor':58s} " + " ".join(f"{d:>9s}" for d in DAYS) + "   mean|c|   (sigma: " + ", ".join(f"{d} {LAD[d][key]:.2f}" for d in DAYS) + ")")
    for nm, pr in P.items():
        cs = [100 * (norm.cdf((pr[d] - MID[d]) / LAD[d][key]) - 0.5) for d in DAYS]
        print(f"{nm:58s} " + " ".join(f"{c:+8.1f}c" for c in cs) + f"   {np.mean(np.abs(cs)):6.1f}c")
print("   err is against the bracket MIDPOINT, which carries +-0.25 of resolution (about +-18c at sigma 0.45): treat differences below ~10c as ties.")
print("   a centre-rung fair of 50c moves by about 100*phi(0)/sigma = 40/sigma cents per $1: 89c/$ at sigma 0.45.")

# 12-24 specifics
hdr("1f. 12-24 DETAIL: frozen ref 88.50 vs the settled bracket vs the ladder, frame by frame (KXBRENTD; KXBRENTW is in the bracket intersection above)")
lo, hi = BRK["12-24"]
print(f"settled bracket ({lo}, {hi}]; frozen ref {REF22['12-24']:.2f}  => settle - ref in ({lo-REF22['12-24']:+.2f}, {hi-REF22['12-24']:+.2f}]; constant -0.52 predicts {REF22['12-24']-0.52:.2f} (inside: {lo < REF22['12-24']-0.52 <= hi})")
print(f"trailing-3 (12-21, 12-22, 12-23 offsets {[round(OFF[x],3) for x in ('12-21','12-22','12-23')]}) -> {f(trailing3('12-24')[0],3,True)} -> predicts {REF22['12-24']+trailing3('12-24')[0]:.2f}")
for i in frames_between(T(12, 24, 17), T(12, 24, 22)):
    p = perp_at(i, PB)
    ft = FITS.get(("12-24", i))
    rs = rungs_of(i, "K:KXBRENTD-26DEC2417")
    # rung mids around 88
    sub = {m["strike"]["floor"]: ((m.get("yb"), m.get("ya"))) for m in FR[i]["markets"] if m["event"] == "K:KXBRENTD-26DEC2417" and m["strike"]["floor"] in (87.5, 88.0, 88.5)}
    print(f"  {Z(FRT[i])}Z ref {p['ref']:.2f} open {p['open']}  T87.5 {sub.get(87.5)} T88 {sub.get(88.0)} T88.5 {sub.get(88.5)}  fit: " + (f"c {ft['c']:.3f} w {ft['w']:.3f} n {ft['n']}  c-88.50 = {ft['c']-88.50:+.3f}" if ft else "none (<3 rungs in gate)"))

# --------------------------------------------------------------------------------------------------------------------
hdr("2. REQUEST 2: WTI 12-24 (KXWTI daily close 23:30Z, KXWTIW weekly close 19:30Z)")
loW_, hiW_, rsW_, badW_ = bracket("KXWTI-26DEC2418")
print(f"KXWTI-26DEC2418 settled bracket ({loW_}, {hiW_}]; rungs: " + "; ".join(f"T{a}={'YES' if b else 'NO'} [{c}]" for a, b, c in rsW_ if 79.9 <= a <= 82))
print("KXWTIW-26DEC2414-B80.50 (bucket 80.00-80.99): YES [connector 2026-12-25T01:59:31Z]  -> consistent with the daily bracket (80.49, 80.99]")
wref = [r for r in TAPE[PW]][-1][4] * SC
print(f"frozen WTI perp ref {wref:.2f} (connector reference_price ts {Z(CONN['perps'][1]['reference_price_ts_ms']/1000)}Z); bracket contains the ref: {loW_ < wref <= hiW_}")
print(f"settle - ref lies in ({loW_-wref:+.2f}, {hiW_-wref:+.2f}]; the published settlement price itself is NOT available from the connector (result only) -> cannot be narrowed below 0.50")
# perp state at 18:45
rows = [r for r in TAPE[PW] if T(12, 24, 18, 30) <= r[0] <= T(12, 24, 19, 0)]
print("WTI tape 18:30..19:00Z (every 4th row): " + "; ".join(f"{Z(r[0])[6:]} ref {r[4]*SC:.2f} last {r[3]*SC:.2f}" for r in rows[::4]))


WTI_BR = {"12-21": ("K:KXWTI-26DEC2118", 81.49, 81.99), "12-22": ("K:KXWTI-26DEC2218", 83.99, 84.49), "12-23": ("K:KXWTI-26DEC2318", 80.99, 81.49),
          "12-24": ("K:KXWTI-26DEC2418", loW_, hiW_)}
print("\nbrackets used for the mass test (from settled rungs): " + "; ".join(f"{d} ({a}, {b}]" for d, (_, a, b) in WTI_BR.items()))
for d, (ev, a, b) in WTI_BR.items():
    lo_, hi_, rs_, bad_ = bracket(ev[2:])
    print(f"   check {d}: settled rungs give ({lo_}, {hi_}]  {'OK' if (lo_, hi_) == (a, b) else 'MISMATCH'}")

print("\nbracket mass = P(>lo) - P(>hi) read from the rung quotes (range when a rung is one-sided).  model mass = normal(frame ref, ref*0.31*sqrt(time to the clock))")
print("(0.31 = the ladder-implied vol quoted in pods/P1/NOTES.md, 0.30-0.33; a model with the perp ref as the centre, so it shows what a frame's perp information alone supports)")
VOL = 0.31
print(f"{'day':6s} {'frame':>8s} {'ref':>6s} {'mass lo':>8s} {'mass hi':>8s} | {'model if clock 19:30Z':>22s} {'model if clock 23:30Z':>22s}  perp open")
for d, (ev, a, b) in WTI_BR.items():
    dd = int(d[3:])
    for i in frames_between(T(12, dd, 17, 30), T(12, dd, 21, 0) if dd != 24 else T(12, dd, 23, 40)):
        m_ = mass(i, ev, a, b)
        if m_ is None:
            continue
        p = perp_at(i, PW)
        cells = []
        for clock in (T(12, dd, 19, 30), T(12, dd, 23, 30)):
            tauy = (clock - FRT[i]) / 3600.0 / 8760.0
            if tauy <= 0:
                cells.append("past the clock")
            else:
                sd = p["ref"] * VOL * math.sqrt(tauy)
                cells.append(f"{norm.cdf((b - p['ref'])/sd) - norm.cdf((a - p['ref'])/sd):.2f}")
        print(f"{d:6s} {Zm(FRT[i])[6:]:>8s} {p['ref']:6.2f} {m_[0]:8.3f} {m_[1]:8.3f} | {cells[0]:>22s} {cells[1]:>22s}   {p['open']}")

print("\nwhen did the ladder decide?  rule: window = (last frame with mass <= 0.60, first later frame with mass >= 0.85), lower bounds of the mass range")
DEC = {}
for d, (ev, a, b) in WTI_BR.items():
    dd = int(d[3:])
    seq = [(i, mass(i, ev, a, b)) for i in frames_between(T(12, dd, 16, 30), T(12, dd, 23, 40))]
    seq = [(i, m_) for i, m_ in seq if m_ is not None]
    first_dec = next((i for i, m_ in seq if m_[0] >= 0.85), None)
    last_live = max((i for i, m_ in seq if m_[0] <= 0.60 and (first_dec is None or i < first_dec)), default=None)
    DEC[d] = (last_live, first_dec)
    t1930, t2330 = T(12, dd, 19, 30), T(12, dd, 23, 30)
    if last_live is None or first_dec is None:
        print(f"  {d}: window not found")
        continue
    w0, w1 = FRT[last_live], FRT[first_dec]
    print(f"  {d}: last live frame {Zm(w0)[6:]} -> first decided frame {Zm(w1)[6:]}: the ladder resolved inside ({Zm(w0)[6:]}, {Zm(w1)[6:]}]; 19:30Z inside the window: {w0 < t1930 <= w1}; 19:30Z later than the window: {t1930 > w1}; 23:30Z inside: {w0 < t2330 <= w1}")
print("\nvolume check on 12-24 (vol24 of KXWTI-26DEC2418-T80.99 is a rolling 24h count; it rose after 19:30Z, so trades kept printing on the decided side):")
for i in frames_between(T(12, 24, 18, 0), T(12, 24, 23, 40)):
    m = [x for x in FR[i]["markets"] if x["id"] == "K:KXWTI-26DEC2418-T80.99"]
    if m:
        print(f"  {Z(FRT[i])}Z T80.99 yb {m[0].get('yb')} ya {m[0].get('ya')} last {m[0].get('last')} vol24 {m[0].get('vol24')}  status {m[0].get('status')}")
print("  KXWTIW (close 19:30Z) frames: last frame with quotes " + Zm(max(FRT[i] for i in range(len(FR)) if any(x['event'] == 'K:KXWTIW-26DEC2414' for x in FR[i]['markets']))))

# --------------------------------------------------------------------------------------------------------------------
hdr("3. REQUEST 3: REOPENING GAPS")


def sd1d(tk, end_ts, ndays=14):
    """sd of a one-day move, trading time: per UTC day sum of squared hourly log returns of consecutive hourly candles, trailing days."""
    rows = [r for r in CAND[tk] if end_ts - ndays * 86400 <= r[0] <= end_ts]
    byday = collections.defaultdict(list)
    for a, b in zip(rows, rows[1:]):
        if abs(b[0] - a[0] - 3600) < 1:
            byday[dt.datetime.fromtimestamp(b[0] - 1, UTC).date()].append(math.log(b[4] / a[4]))
    v = [sum(x * x for x in r) for r in byday.values() if len(r) >= 15]
    # close-to-close at the 22:00 labels as a check
    c22 = [r for r in rows if dt.datetime.fromtimestamp(r[0], UTC).hour == 22]
    c2c = [math.log(b[4] / a[4]) for a, b in zip(c22, c22[1:])]
    return (math.sqrt(np.mean(v)) if v else float("nan")), len(v), (float(np.std(c2c, ddof=1)) if len(c2c) > 2 else float("nan")), len(c2c)


print("sd of a one-day move (log), trailing 14 calendar days of hourly candles ending at the close (hourly-sum measure; close-to-close at 22:00 in brackets):")
SD = {}
for nm, tk in (("Brent", PB), ("WTI", PW)):
    for lab, t in (("Fri 12-18 22:00Z weekend close", T(12, 18, 22)), ("12-21 22:00Z", T(12, 21, 22)), ("12-22 22:00Z", T(12, 22, 22)), ("12-23 22:00Z", T(12, 23, 22)), ("12-24 18:45Z holiday close", T(12, 24, 18, 45))):
        s, n, s2, n2 = sd1d(tk, t)
        SD[(nm, lab)] = s
        print(f"  {nm:5s} {lab:32s} sd1d {s*100:5.2f}% over {n} days   [c2c {s2*100:5.2f}% n {n2}]")

# ---- closure list from the candles (perp-only samples)
print("\nclosures in the hourly candles (consecutive candle labels more than 1 h apart); gap = close of the first candle after - close of the last candle before")
print("  (candle label = END of the hour, so the first candle after a closure covers the hour AFTER reopen: up to ~1 h of ordinary variance is inside every number)")
print("  class: WEEKEND/HOLIDAY >= 40 h or the Thanksgiving early closes; THU-MAINT = the Thursday 08-10Z window (book frozen, ref keeps moving); BREAK = the daily 22:00-23:00Z break")


def sd_c2c_rms(tk, end_ts):
    rows = [r for r in CAND[tk] if end_ts - 14 * 86400 <= r[0] <= end_ts and dt.datetime.fromtimestamp(r[0], UTC).hour == 22]
    x = [math.log(b[4] / a[4]) for a, b in zip(rows, rows[1:])]
    return math.sqrt(np.mean(np.square(x))) if len(x) > 2 else float("nan")


CL = []
print(f"  {'perp':6s} {'class':13s} {'last candle before':>18s} {'first candle after':>19s} {'hours':>5s} {'close before':>12s} {'close after':>11s} {'gap $':>7s} {'gap %':>6s} {'sd1d%':>6s} {'z':>6s} {'z(c2c)':>7s}")
for nm, tk in (("Brent", PB), ("WTI", PW)):
    r = CAND[tk]
    for a, b in zip(r, r[1:]):
        h = (b[0] - a[0]) / 3600
        if h <= 1.01:
            continue
        hr = dt.datetime.fromtimestamp(a[0], UTC).hour
        cls = "WEEKEND/HOLIDAY" if (h >= 40 or (h >= 4 and hr == 20)) else ("THU-MAINT" if hr in (8, 9) else "BREAK")
        s_, _, _, _ = sd1d(tk, a[0])
        s2 = sd_c2c_rms(tk, a[0])
        g = (b[4] - a[4]) * SC
        gp = math.log(b[4] / a[4])
        CL.append((nm, cls, a[0], b[0], h, a[4] * SC, b[4] * SC, g, gp, s_, s2))
        if cls == "WEEKEND/HOLIDAY":
            print(f"  {nm:6s} {cls:13s} {Zm(a[0]):>18s} {Zm(b[0]):>19s} {h:5.0f} {a[4]*SC:12.2f} {b[4]*SC:11.2f} {g:+7.2f} {gp*100:+6.2f} {s_*100:6.2f} {gp/s_:+6.2f} {gp/s2:+7.2f}")
print("\nsummary by class (both perps pooled; z = log gap / trailing-14d one-day sd; RMS z for a random walk over the closure would be about sqrt(hours of calendar time/24) x (sd1d trading-time share))")
print(f"  {'class':16s} {'n rows':>6s} {'mean gap $':>10s} {'mean |gap| $':>12s} {'RMS z':>7s} {'RMS z(c2c)':>11s} {'max |z|':>8s}")
for cls in ("WEEKEND/HOLIDAY", "THU-MAINT", "BREAK"):
    rows = [c for c in CL if c[1] == cls]
    if rows:
        print(f"  {cls:16s} {len(rows):6d} {np.mean([c[7] for c in rows]):+10.2f} {np.mean([abs(c[7]) for c in rows]):12.2f} {math.sqrt(np.mean([(c[8]/c[9])**2 for c in rows])):7.2f} {math.sqrt(np.nanmean([(c[8]/c[10])**2 for c in rows])):11.2f} {max(abs(c[8]/c[9]) for c in rows):8.2f}")
print("  weekend/holiday: 5 closure events x 2 perps (4 of >= 40 h, 1 Thanksgiving early close of 4 h); Brent and WTI move together, so count 5 events, not 10.  c2c is n/a (nan) where fewer than 3 trailing 22:00 closes exist.")

# ---- ledger-frame closures
print("\n--- ledger closures with ladder frames (data/snaps; perps closed = frame open flag 0 or ref frozen)")


def ladder_fit_at(i, ev, w_ref=None, tau_ref=None, tau=None):
    ft = fit_ladder(rungs_of(i, ev))
    return ft


def lad_row(i, ev):
    ft = fit_ladder(rungs_of(i, ev))
    return ft


# C1: the weekend that was already running when the ledger started
i_first = 0
t_close_w1 = T(12, 18, 22)
b_first = perp_at(0, PB), perp_at(0, PW)
print(f"C1 weekend: perps last traded Fri 12-18 22:00Z (candle gap 12-18 22:00 -> 12-21 00:00); first ledger frame {Zm(FRT[0])} (25.6 h after the close) shows the frozen ref")
openi = {}
for nm, tk in (("Brent", PB), ("WTI", PW)):
    for i in range(len(FR)):
        if perp_at(i, tk)["open"] == 1:
            openi[nm] = i
            break
i_re = openi["Brent"]
print(f"   first frame with open=1: Brent {Zm(FRT[openi['Brent']])}, WTI {Zm(FRT[openi['WTI']])}  (reopen is between the previous frame {Zm(FRT[openi['Brent']-1])} and this one; frames are 30 min apart)")
print("   bars (30-min slots): first open slot " + Zm([r for r in BARS[PB] if r[4] == 1][0][0]) + " (the slot's last tick was open)")
W1 = {}
for nm, tk, ev, SDk in (("Brent", PB, "K:KXBRENTD-26DEC2117", "Fri 12-18 22:00Z weekend close"), ("WTI", PW, "K:KXWTI-26DEC2118", "Fri 12-18 22:00Z weekend close")):
    r0 = perp_at(0, tk)
    cb = [c for c in CAND[tk] if c[0] == T(12, 18, 22)][0]
    ire = openi[nm]
    r1 = perp_at(ire, tk)
    r2 = perp_at(ire + 1, tk)
    sdd = SD[(nm, SDk)]
    sdusd = sdd * r0["ref"]
    ftA = fit_ladder(rungs_of(0, ev))
    ftB = fit_ladder(rungs_of(ire - 1, ev))
    ftC = fit_ladder(rungs_of(ire, ev))
    print(f"\n   {nm}: last candle close Fri 22:00Z {cb[4]*SC:.2f}; frozen ref in all closed frames {r0['ref']:.2f}; first open frame {Zm(FRT[ire])}: ref {r1['ref']:.2f}, bid/ask {r1['bid']:.2f}/{r1['ask']:.2f}, last {r1['last']:.2f}; next frame {Zm(FRT[ire+1])}: ref {r2['ref']:.2f}")
    print(f"      gap at reopen vs last ref: {r1['ref']-r0['ref']:+.2f} $  = {100*(r1['ref']/r0['ref']-1):+.2f}%  = {(r1['ref']-r0['ref'])/sdusd:+.2f} sd of a 1-day move (sd1d {sdd*100:.2f}% = ${sdusd:.2f}, trailing 14d)")
    print(f"      same vs the candle close: {r1['ref']-cb[4]*SC:+.2f} $")
    for lab, ft, ii in (("first ledger frame (closed, 25.6 h after the close)", ftA, 0), ("last closed frame before reopen", ftB, ire - 1)):
        if ft:
            adj = (f"; with the constant -0.52 basis removed (Brent only) reopen ref - (centre + 0.52) = {r1['ref']-(ft['c']+0.52):+.2f} $ = {(r1['ref']-(ft['c']+0.52))/sdusd:+.2f} sd" if nm == "Brent" else "")
            print(f"      ladder {ev[2:]} centre at {lab} {Zm(FRT[ii])}: {ft['c']:.3f} (w {ft['w']:.2f}, n {ft['n']}); centre - frozen ref {ft['c']-r0['ref']:+.2f}; reopen ref - centre {r1['ref']-ft['c']:+.2f} $ = {(r1['ref']-ft['c'])/sdusd:+.2f} sd{adj}")
        else:
            print(f"      ladder {ev[2:]} at {lab} {Zm(FRT[ii])}: no fit")
    if ftC:
        print(f"      ladder centre in the first open frame {Zm(FRT[ire])}: {ftC['c']:.3f}; centre - ref {ftC['c']-r1['ref']:+.2f}")
    W1[nm] = dict(gap=r1["ref"] - r0["ref"], sd=sdusd, ref0=r0["ref"], ref1=r1["ref"], ftB=ftB, ftA=ftA)
print("   NOTE: no ledger frame exists before the Friday close, so 'ladder centre at its last live frame before the close' is NOT measurable for C1; the first ledger frame is 25.6 h after the close.")

# C-daily: 22:00Z breaks 12-21, 12-22, 12-23
print("\nC2-C4 the daily ~22:00-23:00Z breaks (perp book wide, ref keeps ticking; frames used: last frame <= 21:58Z, first frame with open=1 after 22:00Z)")
print(f"   {'day':6s} {'perp':6s} {'ref before':>10s} {'ref reopen':>10s} {'gap $':>7s} {'sd':>6s} | next-day ladder centre before / after (and shift)")
for dd in (21, 22, 23):
    for nm, tk, evn in (("Brent", PB, f"K:KXBRENTD-26DEC{dd+1}17"), ("WTI", PW, f"K:KXWTI-26DEC{dd+1}18")):
        ib = last_frame_le(T(12, dd, 21, 58))
        ia = next(i for i in range(first_frame_ge(T(12, dd, 22, 1)), len(FR)) if perp_at(i, tk)["open"] == 1)
        rb_bar = [r for r in BARS[tk] if r[0] == T(12, dd, 21, 30)][0][2] * SC
        ra = perp_at(ia, tk)["ref"]
        s = SD[(nm, f"12-{dd} 22:00Z")] * rb_bar if (nm, f"12-{dd} 22:00Z") in SD else float("nan")
        fb, fa = fit_ladder(rungs_of(ib, evn)), fit_ladder(rungs_of(ia, evn))
        lad = f"{fb['c']:.2f} -> {fa['c']:.2f} ({fa['c']-fb['c']:+.2f}; ref moved {ra - perp_at(ib, tk)['ref']:+.2f})" if (fb and fa) else "no fit"
        print(f"   12-{dd} {nm:6s} {rb_bar:10.2f} {ra:10.2f} {ra-rb_bar:+7.2f} {(ra-rb_bar)/s:+6.2f} | {evn[2:]}: {lad}   [frames {Zm(FRT[ib])[6:]} -> {Zm(FRT[ia])[6:]}]")

# C5: 12-24 holiday closure: not reopened
print("\nC5 the 12-24 holiday closure (perps shut 12-24 18:45Z; scheduled reopen 12-27 23:00Z): NOT YET REOPENED, the reopen gap cannot be measured.")
tc, to = T(12, 24, 18, 45), CONN["perps"][0]["next_open_ts"]
print(f"   scheduled length {(to - tc)/3600:.2f} h = {(to - tc)/86400:.2f} days (connector next_open_ts {Z(to)}Z, fetched {CONN['perps'][0]['fetched_at']}; both perps is_open false)")
print("   what the ledger can show: the move of the underlying between the freeze and the 22:00Z / 19:30Z settles, in the same units:")
for nm, tk, key, lo_, hi_, tset in (("Brent", PB, "12-24", BRK["12-24"][0], BRK["12-24"][1], T(12, 24, 22)), ("WTI", PW, "12-24", loW_, hiW_, T(12, 24, 19, 30))):
    r0 = [r for r in TAPE[tk]][-1][4] * SC
    sdd = SD[(nm, "12-24 18:45Z holiday close")] * r0
    print(f"   {nm}: frozen ref {r0:.2f}; settle bracket ({lo_}, {hi_}] => settle - ref in ({lo_-r0:+.2f}, {hi_-r0:+.2f}] = ({(lo_-r0)/sdd:+.2f}, {(hi_-r0)/sdd:+.2f}] sd of a one-day move (sd1d ${sdd:.2f})")
print("   Brent after removing the -0.52 basis the residual is (" + f"{BRK['12-24'][0]-88.50+0.52:+.2f}, {BRK['12-24'][1]-88.50+0.52:+.2f}]" + " (i.e. the 3-hour move after the index froze, if the basis is -0.52); WTI has no modelled basis.")
for nm, ev, tk in (("Brent", "K:KXBRENTD-26DEC2417", PB), ("WTI", "K:KXWTI-26DEC2418", PW)):
    i17 = last_frame_le(T(12, 24, 18, 44))
    ft = fit_ladder(rungs_of(i17, ev))
    r = perp_at(i17, tk)["ref"]
    print(f"   last live frame before the 18:45Z close = {Zm(FRT[i17])}: {nm} ladder centre " + (f"{ft['c']:.3f} (w {ft['w']:.2f}, n {ft['n']}) vs ref {r:.2f}" if ft else "no fit"))

# rung price sensitivity
print("\nsize of a gap relative to a rung's price move (fair shift of a rung at the centre of a ladder whose sd is sigma; gap g in $):")
print("   shift_c = 100*(Phi(g/sigma) - 0.5) cents; at 1 sd away from the centre: 100*(Phi(g/sigma+1) - Phi(1))")
for nm, g, sd in (("Brent weekend C1", W1["Brent"]["gap"], W1["Brent"]["sd"]), ("WTI weekend C1", W1["WTI"]["gap"], W1["WTI"]["sd"]), ("Brent 12-24 settle bracket mid-vs-ref (not a reopen)", MID["12-24"] - 88.50, SD[("Brent", "12-24 18:45Z holiday close")] * 88.50)):
    for sig_lab, sig in (("one-day ladder sigma = sd1d", sd), ("2-day ladder sigma = 1.41*sd1d", sd * math.sqrt(2)), ("3.25h-to-go ladder sigma", sd * math.sqrt(3.25 / 24))):
        print(f"   {nm:52s} g {g:+.2f}  {sig_lab:32s} sigma ${sig:.2f}: centre rung {100*(norm.cdf(g/sig)-0.5):+6.1f}c  1sd-away rung {100*(norm.cdf(g/sig+1)-norm.cdf(1)):+6.1f}c")
print("   fees for scale: taker 0.07*p*(1-p) = 1.75c at p=0.5, 1.47c at p=0.3/0.7, 0.63c at 0.1/0.9; perps 12 bps per fill = $0.106 on an $88.5 Brent per bbl per fill.")

hdr("4. SAMPLE SIZES AND LIMITS (printed so the note quotes them)")
print("Request 1: 4 settle-days (12-21..12-24), 1 underlying; every day's bracket is 0.50 wide (resolution +-0.25); -0.52 and the 812 path were written on 12-22: 2 of 4 days are out of sample for them.")
print("Request 2: 1 WTI settle (12-24) whose published value is not available from the connector; 3 earlier normal days for the clock comparison; the settle clock itself is still not in any rule text.")
n_wk = len({c[2] for c in CL if c[1] == "WEEKEND/HOLIDAY"})
n_br = len({c[2] for c in CL if c[1] == "BREAK"})
n_th = len({c[2] for c in CL if c[1] == "THU-MAINT"})
print(f"Request 3: ledger closures with BOTH a pre-close ref and a pre-close ladder frame AND an observed reopen: 0 (C1 has no frame before the close, C5 has not reopened); 1 weekend with a ladder proxy (frames during the closure); 3 daily breaks with ledger frames; candle-only: {n_wk} weekend/holiday events, {n_br} daily breaks, {n_th} Thursday maintenance windows (per perp).")
print("No edge is claimed: nothing here is a trade rule, and no result is taken to clear 0.07*p*(1-p) taker fees or 12 bps per perp fill on independent underlying-days (n = 4, 1 and 1-4 respectively).")
