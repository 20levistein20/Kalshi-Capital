#!/usr/bin/env python3
"""P8 'near-close tail certainty' census (2026-12-22). READ-ONLY research script.

Run from the repo root:  python3 -I research/notes/p8-near-close-tail-2026-12-22.py
Reads only data/snaps/*/*.json.gz, data/meta/settled.json, data/cache/perp_candles.json and (read-only,
bytecode off) engine/fees.py.  Writes nothing, no network, no Kalshi tool, deterministic (no random numbers).
Every number quoted in p8-near-close-tail-2026-12-22.md is printed here.

No-look-ahead bookkeeping:
  * A rule is evaluated on one snapshot frame using only that frame (ladder quotes, perp ref/cs, perp open,
    the static `close` field) plus hourly candles that were COMPLETE at the frame (start + 3600 <= frame ts).
    That is stricter than 'candle ts <= frame'.
  * The ladder-fitted width is fitted from that frame's own rung mids (copied from p8-basis-audit).
  * Outcomes (settled.json, and results derived from it by monotonicity of the 'above K' rule) are used only
    after the rule has picked the rung-frame, to score it.  They never enter z, sigma, or the ask.
"""
import sys

sys.dont_write_bytecode = True
import collections
import datetime as dt
import glob
import gzip
import importlib.util
import json
import math
import os
import re
import warnings

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm, t as student_t

warnings.filterwarnings("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = lambda *p: os.path.join(ROOT, "data", *p)

SER = {"KXBRENTD": "KXBRENTFUTURE", "KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP",
       "KXNATGASD": "KXHHGASFUTURE", "KXCOPPERD": "KXCOPPERPERP", "KXWTI": "KXWTIFUTURE"}
ORDER = ["KXWTI", "KXBRENTD", "KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXNATGASD"]
# basis scale b (dollars of underlying), as given in the task brief ("the audit's bracket-width figures")
BASIS_B = {"KXBRENTD": 1.3, "KXNATGASD": 0.12, "KXGOLDD": 3.0, "KXWTI": 0.3, "KXSILVERD": 0.05, "KXCOPPERD": 0.01}
H_LO, H_HI = 40.0 / 60.0, 3.0           # hours to close window, inclusive
ZT = [2.0, 3.0, 4.0]
LOT = 100
MID_LO, MID_HI, MAX_SPREAD, MIN_RUNGS = 0.03, 0.97, 0.05, 5     # ladder-fit gates, as in the basis audit
PERP_MAX_SPREAD_BPS, PERP_MAX_DEV = 60.0, 0.01                  # 'open-ok' gates of the basis audit (sensitivity only)
CANDLE_WIN_S = 7 * 86400
MIN_RET = 24
T_DF = 4                                                         # Student-t tail sensitivity (unit variance)

Z = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M")


def hdr(s):
    print("\n" + "=" * 110 + "\n" + s + "\n" + "=" * 110)


def f(x, nd=3):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{nd}f}"


def med(a):
    return float(np.median(a)) if len(a) else float("nan")


def pctl(a, q):
    return float(np.percentile(a, q)) if len(a) else float("nan")


# ------------------------------------------------------------------------------------------------ fees
_spec = importlib.util.spec_from_file_location("kalshi_fees_readonly", os.path.join(ROOT, "engine", "fees.py"))
_fees = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fees)


def fee_c(p):
    """taker fee per contract on a 100-lot: ceil-to-cent of 0.07*100*P*(1-P), divided by 100 (re-implemented)."""
    raw = 0.07 * LOT * p * (1.0 - p)
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 / LOT


_mk = {"fee": ["k", 1.0, 0]}
for _c in range(1, 100):
    _p = _c / 100.0
    assert abs(fee_c(_p) - _fees.fee_per_contract(None, _mk, _p, lot=LOT)) < 1e-12, _p

# ------------------------------------------------------------------------------------------------ load
FR = []
for fn in sorted(glob.glob(D("snaps", "*", "*.json.gz"))):
    d = json.load(gzip.open(fn))
    FR.append({"ts": d["ts"], "ok": d["ok"], "markets": d["markets"], "perps": {p["ticker"]: p for p in d["perps"].values()}})
SETTLED = json.load(open(D("meta", "settled.json")))
_cj = json.load(open(D("cache", "perp_candles.json")))
CAND_TS = _cj["ts"]
CAND = {k: sorted(v, key=lambda r: r[0]) for k, v in _cj["candles"].items()}
EV_CLOSE = {}
for x in FR:
    for m in x["markets"]:
        EV_CLOSE[m["event"]] = m["close"]

hdr("0. INVENTORY AND CHECKS")
print(f"frames {len(FR)} ({Z(FR[0]['ts'])}Z .. {Z(FR[-1]['ts'])}Z), ok=True in {sum(1 for x in FR if x['ok'])}; settled.json ids {len(SETTLED)}")
print(f"candle cache stamped {Z(CAND_TS)}Z; hourly candles per perp: " + ", ".join(f"{s}={len(CAND[SER[s]])}" for s in ORDER))
print(f"fee: engine/fees.py (imported read-only, no bytecode) equals the local ceil-to-cent re-implementation at all 99 prices on a {LOT}-lot")
print(f"window: {H_LO*60:.0f} min <= minutes to close <= {H_HI*60:.0f} min (inclusive); basis scale b (dollars, from the brief): " + ", ".join(f"{s}={BASIS_B[s]}" for s in ORDER))

RXID = re.compile(r"^(K:(KX[A-Z]+)-[0-9A-Z]+)-T([0-9.]+)$")
LEDGER = collections.defaultdict(dict)  # event -> {K: payout}
for mid_, (pay, _ts) in SETTLED.items():
    mm = RXID.match(mid_)
    if mm and mm.group(2) in SER:
        LEDGER[mm.group(1)][float(mm.group(3))] = pay
BRK = {}
print("\nsettled brackets from settled.json (rule: 'above K' pays YES iff settle > K; strict):")
for e, g in sorted(LEDGER.items()):
    yes = [k for k, p in g.items() if p == 1.0]
    no = [k for k, p in g.items() if p == 0.0]
    lo = max(yes) if yes else None
    hi = min(no) if no else None
    BRK[e] = (lo, hi)
    print(f"  {e:24s} ledger rungs YES {sorted(yes)} NO {sorted(no)}  => settle in ({lo}, {hi}]" + ("" if hi is not None else "  (no upper bound)") + ("" if lo is not None else "  (no lower bound)"))
bad = 0
for x in FR:
    for m in x["markets"]:
        mm = RXID.match(m["id"])
        if mm and mm.group(2) in SER and m.get("strike") and m["strike"]["type"] == "greater":
            if abs(float(mm.group(3)) - m["strike"]["floor"]) > 1e-9:
                bad += 1
print(f"strike.floor vs id suffix disagreements over all six-series 'greater' rows: {bad}")
stypes = collections.Counter((m["series"], m["strike"]["type"] if m.get("strike") else None) for x in FR for m in x["markets"] if m["series"] in SER)
print("strike types in the six series (all frames): " + str(dict(sorted(stypes.items()))))


def outcome(event, K):
    """returns (payout or None, tag).  LEDGER if the id is in settled.json, DERIVED by monotonicity otherwise."""
    if event not in BRK:
        return None, "no result"
    if K in LEDGER[event]:
        return LEDGER[event][K], "LEDGER"
    lo, hi = BRK[event]
    if lo is not None and K <= lo:
        return 1.0, "DERIVED"
    if hi is not None and K >= hi:
        return 0.0, "DERIVED"
    return None, "inside bracket"


# ------------------------------------------------------------------------------------------------ ladder fit (copied from the basis audit)
def good_rungs(markets, event):
    out = []
    for m in markets:
        if m["event"] != event or not m.get("strike") or m["strike"]["type"] != "greater":
            continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or yb <= 0 or ya <= 0 or ya < yb:
            continue
        mid = (yb + ya) / 2
        if MID_LO - 1e-9 <= mid <= MID_HI + 1e-9 and ya - yb <= MAX_SPREAD + 1e-9:
            out.append((float(m["strike"]["floor"]), mid))
    return sorted(out)


def fit_ladder(rungs):
    K = np.array([r[0] for r in rungs]); y = np.array([r[1] for r in rungs])
    span = max(K.max() - K.min(), 1e-9)
    k0 = 0.5 * (K.max() + K.min())
    c_int = None
    for a in range(len(K) - 1):
        if (y[a] - 0.5) * (y[a + 1] - 0.5) <= 0 and y[a] != y[a + 1]:
            c_int = K[a] + (0.5 - y[a]) * (K[a + 1] - K[a]) / (y[a + 1] - y[a]); break
    starts = []
    for cc in ([c_int] if c_int is not None else []) + [k0, K.min(), K.max()]:
        for ww in (0.15, 0.5, 1.5):
            starts.append((cc, ww * span))

    def res(p):
        return norm.cdf((p[0] - K) / math.exp(p[1])) - y

    best = None
    for cc, ww in starts:
        try:
            r = least_squares(res, [cc, math.log(ww)], bounds=([K.min() - 5 * span, math.log(span * 1e-3)], [K.max() + 5 * span, math.log(span * 20)]), x_scale=[span, 1.0])
        except Exception:
            continue
        if best is None or r.cost < best.cost - 1e-15:
            best = r
    if best is None:
        return None
    c, w = float(best.x[0]), math.exp(best.x[1])
    at_bound = (abs(best.x[1] - math.log(span * 1e-3)) < 1e-6) or (abs(best.x[1] - math.log(span * 20)) < 1e-6) or \
               (abs(c - (K.min() - 5 * span)) < 1e-6) or (abs(c - (K.max() + 5 * span)) < 1e-6)
    return dict(c=c, w=w, ok=bool(best.success), bound=bool(at_bound), n=len(K))


_VOLC = {}


def sig_hour(perp, ts):
    """RMS of consecutive-hour log returns of candle closes, 7 days, candles COMPLETE at ts (start+3600 <= ts)."""
    key = (perp, ts)
    if key in _VOLC:
        return _VOLC[key]
    arr = [r for r in CAND[perp] if r[0] + 3600 <= ts + 1e-9 and r[0] >= ts - CANDLE_WIN_S]
    assert all(r[0] + 3600 <= ts + 1e-9 for r in arr)
    rets = [math.log(b[4] / a[4]) for a, b in zip(arr, arr[1:]) if abs(b[0] - a[0] - 3600) < 1e-6 and a[4] > 0 and b[4] > 0]
    out = (math.sqrt(sum(r * r for r in rets) / len(rets)), len(rets)) if len(rets) >= MIN_RET else (None, len(rets))
    _VOLC[key] = out
    return out


# ------------------------------------------------------------------------------------------------ build rows
ROWS = []
FUN = collections.defaultdict(collections.Counter)
for fi, x in enumerate(FR):
    evs = collections.defaultdict(list)
    for m in x["markets"]:
        if m["series"] in SER:
            evs[(m["series"], m["event"])].append(m)
    for (s, e), ms in evs.items():
        h = (EV_CLOSE[e] - x["ts"]) / 3600.0
        if not (H_LO - 1e-12 <= h <= H_HI + 1e-12):
            continue
        FUN[s]["event-frames in window"] += 1
        p = x["perps"][SER[s]]
        if p["open"] != 1:
            FUN[s]["perp closed -> dropped"] += 1
            continue
        FUN[s]["event-frames, perp open"] += 1
        S = p["ref"] / p["cs"]
        mid_p = (p["bid"] + p["ask"]) / 2
        spb = (p["ask"] - p["bid"]) / mid_p * 1e4
        dev = abs(mid_p - p["ref"]) / p["ref"]
        sh, nret = sig_hour(SER[s], x["ts"])
        if sh is None:
            FUN[s]["no candle vol (<24 returns) -> dropped"] += 1
            continue
        ft = None
        rg = good_rungs(ms, e)
        if len(rg) >= MIN_RUNGS:
            ft = fit_ladder(rg)
            if ft is None or not ft["ok"] or ft["bound"]:
                ft = None
        w_fit = ft["w"] if ft else None
        sig_c = S * sh * math.sqrt(h)
        if w_fit is None:
            sig_t, src = sig_c, "candle (no ladder fit)"
        elif w_fit >= sig_c:
            sig_t, src = w_fit, "ladder fit"
        else:
            sig_t, src = sig_c, "candle"
        FUN[s]["event-frames used, sigma from " + src] += 1
        b = BASIS_B[s]
        sig_pad = math.sqrt(sig_t ** 2 + b ** 2)
        for m in ms:
            if not m.get("strike") or m["strike"]["type"] != "greater":
                FUN[s]["non-'greater' rows skipped"] += 1
                continue
            K = float(m["strike"]["floor"])
            if abs(S - K) < 1e-12:
                FUN[s]["S == K skipped"] += 1
                continue
            FUN[s]["rung-frames considered"] += 1
            z = abs(S - K) / sig_pad
            side = "Y" if S > K else "N"
            yb, ya = m.get("yb"), m.get("ya")
            if side == "Y":
                ask = ya if (ya is not None and ya > 0) else None
                depth = m.get("yas")
            else:
                ask = (1.0 - yb) if (yb is not None and yb > 0) else None
                depth = m.get("ybs")
            offered = ask is not None and ask < 1.0 - 1e-9
            ask = round(ask, 4) if ask is not None else None
            out_, tag = outcome(e, K)
            win = None
            if out_ is not None:
                win = (out_ == 1.0) if side == "Y" else (out_ == 0.0)
            ROWS.append(dict(s=s, e=e, K=K, fi=fi, ts=x["ts"], h=h, S=S, b=b, sig_t=sig_t, w_fit=w_fit, sig_c=sig_c, src=src,
                             sig_pad=sig_pad, z=z, side=side, ask=ask, offered=offered, depth=depth, fee=fee_c(ask) if offered else None,
                             out=out_, tag=tag, win=win, spb=spb, dev=dev, openok=(spb < PERP_MAX_SPREAD_BPS and dev < PERP_MAX_DEV),
                             sh=sh, nret=nret, id=m["id"], close=EV_CLOSE[e]))

hdr("1. FUNNEL AND SIGMA SOURCE")
print("per series: counts through each gate (window = 40 min..3 h to close; an event-frame = one ladder event in one frame)")
for s in ORDER:
    print(f"  {s:10s} " + "; ".join(f"{k}={v}" for k, v in sorted(FUN[s].items())))
print(f"\nrung-frames in the census (window, perp open, 'greater' rungs, S != K): {len(ROWS)}; offered (a favourite ask below 1.00 exists): {sum(r['offered'] for r in ROWS)}")
print("events present in the census: " + ", ".join(f"{e[2:]}({len({r['fi'] for r in ROWS if r['e']==e})} frames)" for e in sorted({r['e'] for r in ROWS})))
print("candle hourly vol (log, per sqrt-hour) at the census frames, median [median n returns]: " + ", ".join(
    f"{s}={med([r['sh'] for r in ROWS if r['s']==s])*100:.3f}% [{med([r['nret'] for r in ROWS if r['s']==s]):.0f}]" for s in ORDER if any(r['s'] == s for r in ROWS)))
print("\nsigma source and typical magnitudes in dollars (medians)")
for s in ORDER:
    rr = [r for r in ROWS if r["s"] == s]
    if not rr:
        continue
    cnt = collections.Counter(r["src"] for r in rr)
    print(f"  {s:10s} rung-frames {len(rr):4d}: " + ", ".join(f"{k}: {v}" for k, v in sorted(cnt.items())) +
          f" | median sigma_time {med([r['sig_t'] for r in rr]):.4f} (candle-only {med([r['sig_c'] for r in rr]):.4f}; fit {f(med([r['w_fit'] for r in rr if r['w_fit'] is not None]),4)} on {sum(1 for r in rr if r['w_fit'] is not None)} rows) b {rr[0]['b']} sigma_pad {med([r['sig_pad'] for r in rr]):.4f}; "
          f"median b^2/sigma_pad^2 {med([r['b']**2/r['sig_pad']**2 for r in rr]):.2f}")
print("\nWTI calendar fact: WTI events close 23:30Z so the window is 20:30Z..22:50Z; the basis audit ASSUMED the ICE print at 19:30Z, so under that assumption every WTI window frame is after the print.")
print("perp quality of window rows: share open-ok (spread<60 bps and |mid-ref|<1%): " + ", ".join(
    f"{s}={np.mean([r['openok'] for r in ROWS if r['s']==s]):.2f}" for s in ORDER if any(r['s'] == s for r in ROWS)))

# ------------------------------------------------------------------------------------------------ section 2 census
OFF = [r for r in ROWS if r["offered"]]


def clus(rows):
    return {(r["e"], r["K"], r["side"]) for r in rows}


def dist(a):
    return (f"min {min(a):.2f} p10 {pctl(a,10):.2f} p25 {pctl(a,25):.2f} med {med(a):.2f} p75 {pctl(a,75):.2f} p90 {pctl(a,90):.2f} max {max(a):.2f}") if a else "n/a"


ABINS = [(0.0, 0.90), (0.90, 0.95), (0.95, 0.97), (0.97, 0.98), (0.98, 0.99), (0.99, 1.0)]


def abin(a):
    for lo, hi in ABINS:
        if lo - 1e-9 <= a < hi - 1e-9:
            return (lo, hi)
    return ABINS[-1]


hdr("2. CENSUS: favourite side of every rung-frame, by z = |S-K|/sigma_pad (cumulative thresholds)")
print(f"{'z>=':4s} | {'rung-frames':>11s} | {'offered':>7s} | {'no offer':>8s} | {'clusters (ev,K,side)':>20s} | {'events':>6s} | {'distinct rungs (ev,K)':>21s} | favourite ask distribution (offered)")
for zt in [0.0, 1.0] + ZT:
    rr = [r for r in ROWS if r["z"] >= zt]
    oo = [r for r in rr if r["offered"]]
    print(f"{zt:<4g} | {len(rr):11d} | {len(oo):7d} | {len(rr)-len(oo):8d} | {len(clus(oo)):20d} | {len({r['e'] for r in oo}):6d} | {len({(r['e'], r['K']) for r in oo}):21d} | {dist([r['ask'] for r in oo])}")
print("('no offer' = the favourite side has no ask, or its ask is 1.00: YES with no ask, NO with no YES bid.)")

print("\n2b. favourite-ask histogram (offered rung-frames; cumulative z thresholds); cell = rung-frames (clusters)")
print("ask bucket     | " + " | ".join(f"z>={zt:g}" for zt in ZT))
for lo, hi in ABINS:
    cells = []
    for zt in ZT:
        oo = [r for r in OFF if r["z"] >= zt and abin(r["ask"]) == (lo, hi)]
        cells.append(f"{len(oo):4d} ({len(clus(oo)):3d})")
    print(f"[{lo:.2f},{hi:.2f}) | " + " | ".join(cells))

print("\n2c. by series (offered rung-frames / clusters / events / median favourite ask), z >= 2, 3, 4")
print("series     | " + " | ".join(f"z>={zt:g}" for zt in ZT))
for s in ORDER:
    cells = []
    for zt in ZT:
        oo = [r for r in OFF if r["s"] == s and r["z"] >= zt]
        cells.append(f"{len(oo):4d} / {len(clus(oo)):3d} / {len({r['e'] for r in oo})} / {f(med([r['ask'] for r in oo]),2) if oo else ' -- '}")
    print(f"{s:10s} | " + " | ".join(cells))

print("\n2d. net edge per contract IF the favourite wins = 1 - ask - fee(ask), taker, 100-lot; and depth at the favourite ask")
print("    depth: market rows carry yas (size at the YES ask) and ybs (size at the YES bid = size of the NO ask); YES-side favourites use yas, NO-side favourites ybs. Units assumed contracts (INFERENCE). Top of book only.")
for zt in ZT:
    oo = [r for r in OFF if r["z"] >= zt]
    if not oo:
        print(f"z>={zt:g}: no offered rung-frames")
        continue
    edge = [1 - r["ask"] - r["fee"] for r in oo]
    dep = [r["depth"] for r in oo if r["depth"] is not None]
    print(f"z>={zt:g}: n={len(oo)} | edge-if-win cents: min {min(edge)*100:.2f} med {med(edge)*100:.2f} max {max(edge)*100:.2f}; share >= 1.0c {np.mean([e_ >= 0.01 - 1e-9 for e_ in edge]):.2f}, >= 2.0c {np.mean([e_ >= 0.02 - 1e-9 for e_ in edge]):.2f}, >= 3.0c {np.mean([e_ >= 0.03 - 1e-9 for e_ in edge]):.2f}"
          f" | depth: size field present {len(dep)}/{len(oo)}; min {min(dep):.2f} p25 {pctl(dep,25):.2f} med {med(dep):.2f} p75 {pctl(dep,75):.2f} max {max(dep):.2f}; rows with depth >= 100: {sum(1 for d_ in dep if d_ >= 100)}, >= 10: {sum(1 for d_ in dep if d_ >= 10)}, < 1: {sum(1 for d_ in dep if d_ < 1)}")
print("(every offered ask below 1.00 has a positive edge-if-win by arithmetic; that is NOT an edge, see section 4 for the break-even hit rate.)")

print("\n2d'. why the favourite is NOT offered (rung-frames, by favourite side): YES favourite needs a YES ask below 1.00; NO favourite needs a YES bid above 0 (NO ask = 1 - yb)")
print("z bucket   | no-offer rung-frames | YES fav: ya missing/<=0 | YES fav: ya >= 1.00 | NO fav: yb missing/<=0 | offered YES fav | offered NO fav")
for zt in [1.0] + ZT:
    rr = [r for r in ROWS if r["z"] >= zt]
    c = collections.Counter()
    for r in rr:
        if r["offered"]:
            c["off_" + r["side"]] += 1
        elif r["side"] == "Y":
            c["Y_missing" if r["ask"] is None else "Y_one"] += 1
        else:
            c["N_missing" if r["ask"] is None else "N_one"] += 1
    print(f"z>={zt:<6g} | {len(rr) - sum(1 for r in rr if r['offered']):20d} | {c['Y_missing']:23d} | {c['Y_one']:19d} | {c['N_missing'] + c['N_one']:21d} | {c['off_Y']:15d} | {c['off_N']:14d}")
print("by series, z>=2 rung-frames (offered / no offer): " + ", ".join(
    f"{s}={sum(1 for r in ROWS if r['s']==s and r['z']>=2 and r['offered'])}/{sum(1 for r in ROWS if r['s']==s and r['z']>=2 and not r['offered'])}" for s in ORDER))
print("favourite-ask minimum over offered rung-frames by z bucket: " + ", ".join(
    f"z in [{lo},{hi}): n={len([r for r in OFF if lo <= r['z'] < hi])} min {min([r['ask'] for r in OFF if lo <= r['z'] < hi]):.2f}" for lo, hi in [(0, 1), (1, 2), (2, 3), (3, 4)] if [r for r in OFF if lo <= r['z'] < hi]))
print("sigma binding: event-frames where the ladder-fitted width exceeded the candle-vol sigma (so the fit set sigma_time): "
      f"{len({(r['e'], r['fi']) for r in ROWS if r['src'] == 'ladder fit'})} of {len({(r['e'], r['fi']) for r in ROWS})}; event-frames with a usable ladder fit (>=5 two-sided mid 0.03..0.97 rungs): {len({(r['e'], r['fi']) for r in ROWS if r['w_fit'] is not None})}")

print("\n2e. per-event census: window frames, offered rung-frames/clusters at z>=2, 3, 4, and ask <= 0.97 / <= 0.98 subsets of z>=3")
EVS = sorted({r["e"] for r in ROWS})
print("event                     | frames | " + " | ".join(f"z>={zt:g} n/cl" for zt in ZT) + " | z>=3 & ask<=0.97 n/cl | z>=3 & ask<=0.98 n/cl")
for e in EVS:
    cells = []
    for zt in ZT:
        oo = [r for r in OFF if r["e"] == e and r["z"] >= zt]
        cells.append(f"{len(oo):3d}/{len(clus(oo)):2d}")
    a97 = [r for r in OFF if r["e"] == e and r["z"] >= 3 and r["ask"] <= 0.97 + 1e-9]
    a98 = [r for r in OFF if r["e"] == e and r["z"] >= 3 and r["ask"] <= 0.98 + 1e-9]
    print(f"{e[2:]:25s} | {len({r['fi'] for r in ROWS if r['e']==e}):6d} | " + " | ".join(cells) + f" | {len(a97):3d}/{len(clus(a97)):2d} | {len(a98):3d}/{len(clus(a98)):2d}")

# ------------------------------------------------------------------------------------------------ section 3 outcomes
hdr("3. OUTCOMES (ONE settlement day: the 12-21 events; results from settled.json, derived by monotonicity where marked)")
print("events with a result: " + ", ".join(f"{e[2:]} settle in {BRK[e]}" for e in sorted(BRK)))
print(f"census rung-frames whose rung has a result: LEDGER {sum(1 for r in ROWS if r['tag']=='LEDGER')}, DERIVED {sum(1 for r in ROWS if r['tag']=='DERIVED')}, inside the bracket (unresolved) {sum(1 for r in ROWS if r['tag']=='inside bracket')}, event has no result {sum(1 for r in ROWS if r['tag']=='no result')}")
print("a cluster = (event, rung, favourite side); a cluster WINS if every one of its rung-frames wins (the side can flip across frames, so a rung can be two clusters).")
print("P&L = realised, after the taker fee on a 100-lot: win +(1-ask-fee), loss -(ask+fee), per contract, cents, averaged over rung-frames (which overlap in time and are NOT independent).\n")
RES = [r for r in OFF if r["win"] is not None]
HDR_O = "bucket     | rung-frames | wins | losses | clusters | cl wins | cl losses | events | mean P&L c/contract after fee"


def outcome_rows(rr, label):
    cl = collections.defaultdict(list)
    for r in rr:
        cl[(r["e"], r["K"], r["side"])].append(r["win"])
    cw = sum(1 for v in cl.values() if all(v)); cL = len(cl) - cw
    pnl = [(1 - r["ask"] - r["fee"]) if r["win"] else -(r["ask"] + r["fee"]) for r in rr]
    w = sum(1 for r in rr if r["win"])
    print(f"{label:10s} | {len(rr):11d} | {w:4d} | {len(rr)-w:6d} | {len(cl):8d} | {cw:7d} | {cL:9d} | {len({r['e'] for r in rr}):6d} | {(np.mean(pnl)*100 if pnl else float('nan')):8.2f}")


print("A. offered favourites with a result, cumulative z buckets")
print(HDR_O)
for zt in [0.0, 1.0] + ZT:
    outcome_rows([r for r in RES if r["z"] >= zt], f"z>={zt:g}")
print("\nB. same, exclusive z bins")
print(HDR_O)
for lo, hi in [(0, 1), (1, 2), (2, 3), (3, 4), (4, 99)]:
    outcome_rows([r for r in RES if lo <= r["z"] < hi], f"[{lo},{hi})")
print("\nC. by series, z >= 2 (offered, with a result)")
print(HDR_O.replace("bucket    ", "series    "))
for s in ORDER:
    rr = [r for r in RES if r["s"] == s and r["z"] >= 2]
    if rr:
        outcome_rows(rr, s)
    else:
        print(f"{s:10s} | none with a result (offered z>=2 rung-frames: {sum(1 for r in OFF if r['s']==s and r['z']>=2)})")
print("\nD. coverage: offered z>=2 rung-frames WITHOUT a result, by event (the unscored remainder)")
for e in EVS:
    oo = [r for r in OFF if r["e"] == e and r["z"] >= 2]
    nr = [r for r in oo if r["win"] is None]
    if oo:
        print(f"  {e[2:]:24s} z>=2 offered {len(oo):3d}; no result {len(nr):3d} {dict(collections.Counter(r['tag'] for r in nr))}")

print("\nE. the z>=2 clusters with a result (one line per cluster)")
print("event                     | K        | side | frames | max z | ask min..max | fav result | tag     | settle bracket")
cl = collections.defaultdict(list)
for r in RES:
    if r["z"] >= 2:
        cl[(r["e"], r["K"], r["side"])].append(r)
for k in sorted(cl, key=lambda k: (k[0], k[1], k[2])):
    rr = cl[k]
    print(f"{k[0][2:]:25s} | {k[1]:<8g} | {'YES' if k[2]=='Y' else 'NO ':3s}  | {len(rr):6d} | {max(r['z'] for r in rr):5.2f} | {min(r['ask'] for r in rr):.2f}..{max(r['ask'] for r in rr):.2f}    | {'WON' if all(r['win'] for r in rr) else 'LOST':10s} | {rr[0]['tag']:7s} | {BRK[k[0]]}")

# ------------------------------------------------------------------------------------------------ section 3F near-miss
hdr("3F. NEAR-MISS: where the favourite (per perp S and sigma_pad at the frame) was wrong or close to wrong against the settle bracket")
print("cushion lower bound = how far inside the winning side the settle bracket lies: YES favourite: lo - K; NO favourite: K - hi (dollars; >= 0 for a win, negative for a loss).")
print("The settle is somewhere inside the bracket, so the true cushion is >= the lower bound and <= the upper bound (open if the bracket has no far end).\n")


def cushion(r):
    lo, hi = BRK[r["e"]]
    if r["side"] == "Y":
        return ((lo - r["K"]) if lo is not None else None), ((hi - r["K"]) if hi is not None else None)
    return ((r["K"] - hi) if hi is not None else None), ((r["K"] - lo) if lo is not None else None)


ALLLOSE = [r for r in ROWS if r["win"] is False]
print(f"losing favourite rung-frames with a result: {len(ALLLOSE)} in all (offered {sum(1 for r in ALLLOSE if r['offered'])}, not offered {sum(1 for r in ALLLOSE if not r['offered'])}); clusters {len(clus(ALLLOSE))}")
print("every losing favourite rung-frame (all z), z descending:")
print("event                     | K        | side | frame (Z)   | h to close | S         | sigma_pad | z     | ask  | settle bracket")
for r in sorted(ALLLOSE, key=lambda r: -r["z"]):
    print(f"{r['e'][2:]:25s} | {r['K']:<8g} | {'YES' if r['side']=='Y' else 'NO ':3s}  | {Z(r['ts'])} | {r['h']:6.2f} h   | {r['S']:9.4f} | {r['sig_pad']:9.4f} | {r['z']:5.2f} | {(f(r['ask'],2) if r['ask'] is not None else ' -- '):4s} | {BRK[r['e']]}")
lz = [r["z"] for r in ALLLOSE]
print(f"\nlargest z of any losing favourite rung-frame (offered or not): {max(lz):.3f}" if lz else "\nno losing favourite rung-frame at any z")
lzo = [r["z"] for r in ALLLOSE if r["offered"]]
print(f"largest z of a losing OFFERED favourite rung-frame: {max(lzo):.3f}" if lzo else "no losing offered favourite rung-frame at any z")
lo_z = [r["z"] for r in ALLLOSE]
print(f"smallest z of a losing favourite rung-frame: {min(lo_z):.3f}" if lo_z else "")
print(f"scored (with a result) rung-frames in total: {sum(1 for r in ROWS if r['win'] is not None)}; wins {sum(1 for r in ROWS if r['win'] is True)}; z>=1 scored {sum(1 for r in ROWS if r['win'] is not None and r['z']>=1)}, losses {sum(1 for r in ROWS if r['win'] is False and r['z']>=1)}")

print("\nthe closest winners: rows with z >= 2 (offered or not) and a result, smallest cushion lower bound in sigma_pad units")
W2 = [r for r in ROWS if r["z"] >= 2 and r["win"] is True]
cs_ = []
for r in W2:
    lb, ub = cushion(r)
    if lb is not None:
        cs_.append((lb / r["sig_pad"], lb, ub, r))
cs_.sort(key=lambda t_: t_[0])
print("event                     | K        | side | frame (Z)   | S         | z     | ask  | cushion lb $ | cushion ub $ | lb / sigma_pad")
for c_, lb, ub, r in cs_[:12]:
    print(f"{r['e'][2:]:25s} | {r['K']:<8g} | {'YES' if r['side']=='Y' else 'NO ':3s}  | {Z(r['ts'])} | {r['S']:9.4f} | {r['z']:5.2f} | {(f(r['ask'],2) if r['ask'] is not None else ' -- '):4s} | {lb:12.4f} | {(f(ub,4) if ub is not None else 'open'):>12s} | {c_:6.2f}")
print(f"(z>=2 winners with a result: {len(W2)} rung-frames, of which with a cushion lower bound: {len(cs_)})")

print("\nthe closest OFFERED winners (z >= 1, an ask below 1.00 existed): smallest cushion lower bound in sigma_pad units")
W1 = [r for r in OFF if r["z"] >= 1 and r["win"] is True]
c1 = []
for r in W1:
    lb, ub = cushion(r)
    if lb is not None:
        c1.append((lb / r["sig_pad"], lb, ub, r))
c1.sort(key=lambda t_: t_[0])
print("event                     | K        | side | frame (Z)   | S         | z     | ask  | cushion lb $ | cushion ub $ | lb / sigma_pad")
for c_, lb, ub, r in c1[:10]:
    print(f"{r['e'][2:]:25s} | {r['K']:<8g} | {'YES' if r['side']=='Y' else 'NO ':3s}  | {Z(r['ts'])} | {r['S']:9.4f} | {r['z']:5.2f} | {(f(r['ask'],2) if r['ask'] is not None else ' -- '):4s} | {lb:12.4f} | {(f(ub,4) if ub is not None else 'open'):>12s} | {c_:6.2f}")
print(f"(offered z>=1 winners with a result: {len(W1)} rung-frames)")

print("\nper settled event, at the last in-window frame: perp ref S vs the settle bracket (dollars)")
for e in sorted(BRK):
    rr = [r for r in ROWS if r["e"] == e]
    if not rr:
        continue
    last = max(r["fi"] for r in rr)
    r0 = next(r for r in rr if r["fi"] == last)
    lo, hi = BRK[e]
    print(f"  {e[2:]:24s} frame {Z(r0['ts'])}Z h={r0['h']:.2f}: S {r0['S']:.4f}, bracket ({lo}, {hi}]; S-lo {(f(r0['S']-lo,4) if lo is not None else 'n/a')}, S-hi {(f(r0['S']-hi,4) if hi is not None else 'n/a')}; sigma_pad {r0['sig_pad']:.4f}")

# ------------------------------------------------------------------------------------------------ section 4 worst case
hdr("4. WORST CASE vs EDGE: break-even hit rate of buying the favourite at ask a (taker, 100-lot)")
print("win pays 1-a-fee; a loss costs a+fee; break-even hit rate = a + fee; wins needed per loss = (a+fee)/(1-a-fee).  Fee is per contract on a 100-lot.\n")
print("4a. schedule by ask (arithmetic, no data): ask | fee/contract | gain if win | loss if lose | break-even hit rate | max tolerable loss rate | wins needed per loss")
for c in (0.90, 0.92, 0.94, 0.95, 0.96, 0.97, 0.98, 0.99):
    fe = fee_c(c)
    print(f"  {c:.2f} | {fe*100:.3f}c | {(1-c-fe)*100:.2f}c | {(c+fe)*100:.2f}c | {(c+fe)*100:.2f}% | {(1-c-fe)*100:.2f}% | {(c+fe)/(1-c-fe):.1f}")

print("\n4b. the same, bucketed by the favourite asks actually in the census (offered rung-frames). 'Gaussian' and 't4' columns are MODEL outputs, not measurements:")
print("    Gaussian P(favourite loses) = Phi(-z) with the frame's own z; t4 = unit-variance Student-t, df=4, P = T4(-z*sqrt(2)); model EV = P(win) - ask - fee.")
for zt in ZT:
    print(f"\n  z >= {zt:g}")
    print("  ask bucket     | n rung-fr | clusters | mean ask | mean fee c | gain if win c | loss if lose c | break-even hit % | wins per loss | Gauss mean P(loss) | t4 mean P(loss) | share Gauss EV>0 | share t4 EV>0 | mean Gauss EV c | mean t4 EV c")
    for item in ABINS + ["all"]:
        if item == "all":
            oo = [r for r in OFF if r["z"] >= zt]
            lab = "all offered    "
        else:
            lo, hi = item
            oo = [r for r in OFF if r["z"] >= zt and abin(r["ask"]) == (lo, hi)]
            lab = f"[{lo:.2f},{hi:.2f})"
        if not oo:
            print(f"  {lab} | 0")
            continue
        ask_ = np.array([r["ask"] for r in oo]); fe_ = np.array([r["fee"] for r in oo]); zz = np.array([r["z"] for r in oo])
        pg = norm.cdf(-zz); pt = student_t.cdf(-zz * math.sqrt(T_DF / (T_DF - 2.0)), T_DF)
        evg = (1 - pg) - ask_ - fe_; evt = (1 - pt) - ask_ - fe_
        be = ask_ + fe_
        print(f"  {lab} | {len(oo):9d} | {len(clus(oo)):8d} | {ask_.mean():.3f} | {fe_.mean()*100:.3f} | {np.mean(1-be)*100:.2f} | {be.mean()*100:.2f} | {be.mean()*100:.2f} | {np.mean(be/(1-be)):.1f} | {pg.mean()*100:.3f}% | {pt.mean()*100:.3f}% | {np.mean(evg>0):.2f} | {np.mean(evt>0):.2f} | {evg.mean()*100:+.2f} | {evt.mean()*100:+.2f}")

print("\n4c. what a clean record could prove: n independent clusters and ZERO losses give a one-sided 95% upper bound on the loss rate of 1-0.05^(1/n).")
print("    clusters needed with zero losses to push that bound under the break-even loss rate 1-(ask+fee):")
for c in (0.95, 0.97, 0.98, 0.99):
    L = 1 - (c + fee_c(c))
    print(f"  ask {c:.2f}: break-even loss rate {L*100:.2f}% -> {math.ceil(math.log(0.05)/math.log(1-L))} clusters with zero losses")
for zt in ZT:
    oo = [r for r in RES if r["z"] >= zt]
    n = len(clus(oo))
    if n:
        cl2 = collections.defaultdict(list)
        for r in oo:
            cl2[(r["e"], r["K"], r["side"])].append(r["win"])
        losses = sum(1 for v in cl2.values() if not all(v))
        ma = float(np.mean([r["ask"] + r["fee"] for r in oo]))
        ubs = f"{(1 - 0.05 ** (1.0 / n)) * 100:.2f}%" if losses == 0 else "n/a (there were losses)"
        print(f"  this sample, z>={zt:g}: {n} scored clusters, {losses} losing; zero-loss 95% upper bound on the loss rate {ubs} vs break-even loss rate at the mean scored ask {100 - ma * 100:.2f}% (mean ask+fee {ma * 100:.2f}%)")
    else:
        print(f"  this sample, z>={zt:g}: 0 scored clusters")

# ------------------------------------------------------------------------------------------------ section 5 sensitivities
hdr("5. SENSITIVITIES (z recomputed from the stored sigma_time, S and K; everything else unchanged)")
print("each cell: offered rung-frames / clusters, then scored wins/losses (rung-frames)")
print(f"{'variant':38s} | z>=2 | z>=3 | z>=4")


def sens(label, zfun, rows):
    cells = []
    for zt in ZT:
        oo = [r for r in rows if r["offered"] and zfun(r) >= zt]
        rs = [r for r in oo if r["win"] is not None]
        wn = sum(1 for r in rs if r["win"])
        ak = (f", ask min {min(r['ask'] for r in oo):.2f} med {med([r['ask'] for r in oo]):.2f}" if oo else "")
        cells.append(f"{len(oo):4d}/{len(clus(oo)):3d}, {wn}/{len(rs)-wn}{ak}")
    print(f"{label:38s} | " + " | ".join(cells))


sens("base: sigma_pad (b as given)", lambda r: r["z"], ROWS)
sens("no basis pad (b = 0)", lambda r: abs(r["S"] - r["K"]) / r["sig_t"], ROWS)
sens("double basis pad (2b)", lambda r: abs(r["S"] - r["K"]) / math.sqrt(r["sig_t"] ** 2 + (2 * r["b"]) ** 2), ROWS)
sens("candle sigma only (no fit) + b", lambda r: abs(r["S"] - r["K"]) / math.sqrt(r["sig_c"] ** 2 + r["b"] ** 2), ROWS)
sens("rows with a ladder fit only", lambda r: r["z"], [r for r in ROWS if r["w_fit"] is not None])
sens("perp open-ok only (spread/dev gates)", lambda r: r["z"], [r for r in ROWS if r["openok"]])
sens("hours to close in [1, 3] only", lambda r: r["z"], [r for r in ROWS if r["h"] >= 1.0 - 1e-12])
sens("hours to close in [40 min, 2] only", lambda r: r["z"], [r for r in ROWS if r["h"] <= 2.0 + 1e-12])
sens("energy (WTI, Brent) only", lambda r: r["z"], [r for r in ROWS if r["s"] in ("KXWTI", "KXBRENTD")])
sens("metals and gas only", lambda r: r["z"], [r for r in ROWS if r["s"] not in ("KXWTI", "KXBRENTD")])

print("\nwhy the pad matters: with b = 0, offered rung-frames at z0>=2 (z0 = |S-K|/sigma_time) whose favourite ask is below 0.50 (the ladder disagrees with the perp-implied favourite):")
_x = [r for r in OFF if abs(r["S"] - r["K"]) / r["sig_t"] >= 2 and r["ask"] < 0.5]
print(f"  {len(_x)} rung-frames, by series {dict(collections.Counter(r['s'] for r in _x))}; their padded z: max {max([r['z'] for r in _x]):.2f}" if _x else "  none")
_y = [r for r in OFF if abs(r["S"] - r["K"]) / r["sig_t"] >= 2 and r["ask"] >= 0.5]
print(f"  and with ask >= 0.50: {len(_y)} rung-frames, by series {dict(collections.Counter(r['s'] for r in _y))}")
_nat = [r for r in ROWS if r["s"] == "KXNATGASD"]

# ------------------------------------------------------------------------------------------------ section 6 expected counts
hdr("6. EXPECTED COUNTS PER SETTLEMENT DAY for the pre-declared 12-22 test (this census = ONE day: the 12-21 events)")
nev = len({r["e"] for r in ROWS})
print(f"events in the census with at least one in-window frame: {nev} (one per series, the 12-21 set)")
for zt in ZT:
    oo = [r for r in OFF if r["z"] >= zt]
    o97 = [r for r in oo if r["ask"] <= 0.97 + 1e-9]
    o95 = [r for r in oo if r["ask"] <= 0.95 + 1e-9]
    print(f"z>={zt:g}: offered rung-frames {len(oo)}, clusters {len(clus(oo))}, events {len({r['e'] for r in oo})}; ask <= 0.97: {len(o97)} rung-frames / {len(clus(o97))} clusters; ask <= 0.95: {len(o95)} / {len(clus(o95))}")
print(f"scored offered z>=3 (result known by ledger or monotonicity): {len([r for r in RES if r['z'] >= 3])} rung-frames / {len(clus([r for r in RES if r['z'] >= 3]))} clusters")
last = FR[-1]
print("12-22 ladders in the latest frame, 'greater' rungs per event (scale): " + ", ".join(
    f"{s}={sum(1 for m in last['markets'] if m['series']==s and m['event'].endswith('2217' if s != 'KXWTI' else '2218') and m.get('strike') and m['strike']['type']=='greater')}" for s in ORDER))
print("\nDONE. nothing was written; 0 network calls; 0 Kalshi tool calls.")
