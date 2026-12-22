#!/usr/bin/env python3
"""P8 settlement-source basis audit (2026-12-22). READ-ONLY research script.

Run from anywhere:  python3 -I research/notes/p8-basis-audit-2026-12-22.py
It reads only data/snaps/*/*.json.gz, data/meta/{settled,rules,perp_tape}.json and data/fills/*.jsonl,
writes nothing, imports nothing from engine/, strategies/ or fund/, uses no network and no Kalshi tool.
Every number quoted in research/notes/p8-basis-audit-2026-12-22.md is printed here.

No-look-ahead bookkeeping (also stated in the note):
  * Section 1 compares settlement outcomes with the perp ref: it uses information from AFTER the frame it
    describes by construction (the outcome).  Lines marked HINDSIGHT in section 1 use settled outcomes to
    judge a pre-settlement ladder fit.
  * Section 2 fits each frame from that frame's own snapshot (ladder quotes and the perp quote stored in the
    same snapshot file) and nothing else.  Hours-to-close uses the static `close` field.  The WTI "post-print"
    flag uses an ASSUMED 19:30Z print time (a calendar assumption from the brief, not an outcome).
  * Section 3 predicts frame j from the basis of earlier frames (j-12..j-1) plus frame j's own perp ref.
    Lines marked LOOK-AHEAD use the whole sample and are only a noise-floor reference.
  * Section 4 numbers re-use the section 2 fits (no new information).
"""
import bisect
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import re
import sys
import warnings

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

warnings.filterwarnings("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = lambda *p: os.path.join(ROOT, "data", *p)

SER = {  # daily ladder series -> perp ticker (checked against the `und` fields in section 0)
    "KXBRENTD": "KXBRENTFUTURE",
    "KXGOLDD": "KXGOLDPERP",
    "KXSILVERD": "KXSILVERPERP",
    "KXNATGASD": "KXHHGASFUTURE",
    "KXCOPPERD": "KXCOPPERPERP",
    "KXWTI": "KXWTIFUTURE",
}
ORDER = ["KXBRENTD", "KXWTI", "KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXNATGASD"]
Z = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M:%S")
Zm = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M")
T_ASSUMED_WTI_PRINT_UTC = (19, 30)  # brief: "ICE WTI settle about 19:30Z" -- an ASSUMPTION, not read from data

# fixed analysis rules (decided before looking at fit results)
MID_LO, MID_HI, MAX_SPREAD, MIN_RUNGS = 0.03, 0.97, 0.05, 5
PERP_MAX_SPREAD_BPS, PERP_MAX_DEV = 60.0, 0.01
TRAIL_N, TRAIL_MAX_AGE_H, MAX_FRAME_GAP_S = 12, 8.0, 50 * 60
BOOT_B, BOOT_BLOCK, BOOT_SEED = 4000, 4, 20261222


def hdr(s):
    print("\n" + "=" * 100 + "\n" + s + "\n" + "=" * 100)


def f(x, nd=3):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{nd}f}"


def pct(a, q):
    return float(np.percentile(a, q)) if len(a) else float("nan")


def med(a):
    return float(np.median(a)) if len(a) else float("nan")


def sd(a):
    return float(np.std(a, ddof=1)) if len(a) >= 3 else float("nan")


# ------------------------------------------------------------------------------------------------ load
FILES = sorted(glob.glob(D("snaps", "*", "*.json.gz")))
FR = []
for fn in FILES:
    d = json.load(gzip.open(fn))
    FR.append({"fn": fn, "ts": d["ts"], "ok": d["ok"], "markets": d["markets"],
               "perps": {p["ticker"]: p for p in d["perps"].values()}})
TAPE = json.load(open(D("meta", "perp_tape.json")))
SETTLED = json.load(open(D("meta", "settled.json")))
RULES = json.load(open(D("meta", "rules.json")))
FILLS = []
for fn in sorted(glob.glob(D("fills", "*.jsonl"))):
    for line in open(fn):
        if line.strip():
            FILLS.append(json.loads(line))

# ------------------------------------------------------------------------------------------------ section 0
hdr("0. DATA INVENTORY AND CHECKS")
print(f"repo root: {ROOT}")
print(f"snapshot frames: {len(FR)}  first {Z(FR[0]['ts'])}Z  last {Z(FR[-1]['ts'])}Z  ok=True in {sum(1 for x in FR if x['ok'])}")
gaps = [round((b["ts"] - a["ts"]) / 60, 1) for a, b in zip(FR, FR[1:])]
print(f"frame spacing minutes: min {min(gaps)} median {med(gaps)} max {max(gaps)}; spacings > 40 min: {sum(1 for g in gaps if g > 40)} {[g for g in gaps if g > 40]}")
print(f"total market rows: {sum(len(x['markets']) for x in FR)}")
und_ladder = collections.defaultdict(set)
for x in FR:
    for m in x["markets"]:
        if m["series"] in SER:
            und_ladder[m["series"]].add(m.get("und"))
print("ladder `und` vs perp `und` and cs (last frame):")
for s in ORDER:
    p = FR[-1]["perps"][SER[s]]
    print(f"  {s:10s} und={sorted(und_ladder[s])}  perp {SER[s]} und={p['und']} cs={p['cs']}  match={und_ladder[s] == {p['und']}}")
types = collections.Counter(m["strike"]["type"] for x in FR for m in x["markets"] if m["series"] in SER and m.get("strike"))
print(f"strike types in the six series (all frames): {dict(types)}")

# tape column order
print("\nperp_tape column order, verified against snapshot perps entries (rows with |ts diff| < 1 s):")
tape_ts = {k: [r[0] for r in v] for k, v in TAPE.items() if k != "_spread"}
hyp = collections.Counter()
nchk = 0
for x in FR:
    for tk, p in x["perps"].items():
        if tk not in tape_ts:
            continue
        i = bisect.bisect_left(tape_ts[tk], x["ts"] - 1.0)
        if i < len(tape_ts[tk]) and abs(tape_ts[tk][i] - x["ts"]) < 1.0:
            r = TAPE[tk][i]
            nchk += 1
            for name, col, val in (("c1==bid", 1, p["bid"]), ("c2==ask", 2, p["ask"]), ("c3==last", 3, p["last"]),
                                   ("c3==mark", 3, p["mark"]), ("c3==(bid+ask)/2", 3, (p["bid"] + p["ask"]) / 2),
                                   ("c4==ref", 4, p["ref"]), ("c4==mark", 4, p["mark"])):
                if abs(r[col] - val) < 1e-9:
                    hyp[name] += 1
print(f"  perp-frame pairs with a same-second tape row: {nchk}")
for k in ("c1==bid", "c2==ask", "c3==last", "c3==mark", "c3==(bid+ask)/2", "c4==ref", "c4==mark"):
    print(f"  {k:18s} {hyp[k]:5d} / {nchk}")
print("  => tape row = [ts, bid, ask, LAST, ref]  (column 3 is the last trade, not a mid)")
print(f"  tape coverage: {Z(TAPE['KXBRENTFUTURE'][0][0])}Z .. {Z(TAPE['KXBRENTFUTURE'][-1][0])}Z, {len(TAPE['KXBRENTFUTURE'])} rows/perp; "
      f"row spacing median {med([b[0]-a[0] for a,b in zip(TAPE['KXBRENTFUTURE'], TAPE['KXBRENTFUTURE'][1:])])} s, "
      f"largest gap {max(b[0]-a[0] for a,b in zip(TAPE['KXBRENTFUTURE'], TAPE['KXBRENTFUTURE'][1:]))} s")

# settled.json vs fills settlement rows
settle_rows = [r for r in FILLS if r["side"] == "settle"]
print(f"\nsettled.json: {len(SETTLED)} market ids; data/fills settlement rows: {len(settle_rows)}")
bad = 0
for r in settle_rows:
    mid_, side = r["inst"].rsplit(":", 1)
    yes_pay = SETTLED[mid_][0]
    held_pay = r["px"]
    expect = yes_pay if side == "Y" else 1.0 - yes_pay
    if abs(expect - held_pay) > 1e-9:
        bad += 1
        print("  MISMATCH", r["inst"], r["px"], SETTLED[mid_])
print(f"  settlement rows whose payout of the held side disagrees with settled.json: {bad}")
print(f"  fills settlement rows touching ids that are NOT in settled.json: {sum(1 for r in settle_rows if r['inst'].rsplit(':',1)[0] not in SETTLED)}")
print(f"  settled.json ids that no fills row confirms: {sorted(set(SETTLED) - {r['inst'].rsplit(':',1)[0] for r in settle_rows})}")

# ------------------------------------------------------------------------------------------------ section 1
hdr("1. SETTLEMENT BRACKETS vs PERP REF AT THE SETTLEMENT-SOURCE TIME")
RX = re.compile(r"above \$?([0-9.]+)")
groups = collections.defaultdict(dict)  # (series,event) -> {threshold: payout}
for mid_, (pay, ts_) in SETTLED.items():
    m = re.match(r"K:(KX[A-Z]+)-(\d\d[A-Z]{3}\d\d\d?\d?)", mid_)
    ser = m.group(1)
    event = "K:" + mid_[2:].rsplit("-", 1)[0]
    thr = float(RX.search(RULES[mid_]).group(1))
    groups[(ser, event)][thr] = (pay, mid_)
print("rules text thresholds vs id suffix vs snapshot strike.floor (any frame holding the id):")
floors = {}
for x in FR:
    for m in x["markets"]:
        if m["id"] in SETTLED and m.get("strike"):
            floors.setdefault(m["id"], set()).add(m["strike"]["floor"])
for mid_ in sorted(SETTLED):
    thr = float(RX.search(RULES[mid_]).group(1))
    suffix = float(mid_.rsplit("-T", 1)[1]) if "-T" in mid_ else None
    print(f"  {mid_:40s} payout {SETTLED[mid_][0]:.0f}  rules thr {thr:<8g} id suffix {suffix}  snap floors {sorted(floors.get(mid_, []))}")

ev_close = {}
for x in FR:
    for m in x["markets"]:
        ev_close[m["event"]] = m["close"]
INSTR = {  # series -> (name, perp ticker, cs, settle-source description)
    "KXBRENTD": "Brent", "KXGOLDD": "Gold", "KXCOPPERD": "Copper", "KXWTI": "WTI"}
print("\nPer instrument-day (strict inequalities: 'above K' = settle > K; payout 1 means settle > K, payout 0 means settle <= K):")
BR = {}
for (ser, event), g in sorted(groups.items()):
    if ser not in INSTR:
        print(f"  [skipped, not in the brief] {event}: thresholds {sorted(g)} payouts {[g[k][0] for k in sorted(g)]}"
              f" (AAA/diesel-type source, no Pyth feed; the perp is a different quantity)")
        continue
    perp = SER[ser]
    cs = FR[-1]["perps"][perp]["cs"]
    yes = sorted(k for k, (p, _) in g.items() if p == 1.0)
    no = sorted(k for k, (p, _) in g.items() if p == 0.0)
    lo = max(yes) if yes else None
    hi = min(no) if no else None
    close = ev_close[event]
    if ser == "KXWTI":
        day = dt.datetime.fromtimestamp(close, dt.timezone.utc).replace(hour=T_ASSUMED_WTI_PRINT_UTC[0], minute=T_ASSUMED_WTI_PRINT_UTC[1], second=0, microsecond=0)
        t_src = day.timestamp()
        src_note = "ASSUMED 19:30Z (brief); rules text says only 'daily settlement price ... (February 2027 contract)'"
    else:
        t_src = close
        src_note = "close field = 22:00Z = 5:00 PM EST"
    rows = TAPE[perp]
    tts = [r[0] for r in rows]
    i_b = bisect.bisect_right(tts, t_src) - 1
    i_a = bisect.bisect_left(tts, t_src)
    rb, ra = rows[i_b], rows[i_a]
    ref_b, ref_a = rb[4] / cs, ra[4] / cs
    win = [r for r in rows if t_src - 300 <= r[0] <= t_src + 300]
    refs = [r[4] / cs for r in win]
    spread_bps = (rb[2] - rb[1]) / ((rb[1] + rb[2]) / 2) * 1e4
    # snapshot open flags just before/after t_src
    ib = max((k for k, x in enumerate(FR) if x["ts"] <= t_src), default=None)
    ia = min((k for k, x in enumerate(FR) if x["ts"] > t_src), default=None)
    open_b = FR[ib]["perps"][perp]["open"] if ib is not None else None
    open_a = FR[ia]["perps"][perp]["open"] if ia is not None else None
    BR[ser] = dict(lo=lo, hi=hi, ref=ref_b, t=t_src, cs=cs, refs=refs)
    print(f"\n  {INSTR[ser]} {event}  ({len(g)} settled rungs: YES {yes} / NO {no})")
    print(f"    settlement-source time {Z(t_src)}Z ({src_note})")
    print(f"    perp {perp} cs={cs}: tape row at/before {Z(rb[0])}Z ({t_src - rb[0]:.0f}s earlier): ref/cs = {f(ref_b,4)}; first row at/after {Z(ra[0])}Z: {f(ref_a,4)}; "
          f"+-5 min window ({len(refs)} rows): min {f(min(refs),4)} max {f(max(refs),4)}")
    print(f"    perp book at that tape row: bid {rb[1]} ask {rb[2]} spread {spread_bps:.1f} bps; snapshot open flag before/after: {open_b}/{open_a}"
          f"  (frames {Zm(FR[ib]['ts']) if ib is not None else None} / {Zm(FR[ia]['ts']) if ia is not None else None})")
    if lo is not None and hi is not None:
        w_ = hi - lo
        print(f"    bracket: settle in ({lo:g}, {hi:g}]  width ${w_:.2f} = {w_/ref_b*1e4:.0f} bps of ref")
        b_lo, b_hi = lo - ref_b, hi - ref_b
        print(f"    basis (settle - ref) interval at the tape row: ({b_lo:+.4f}, {b_hi:+.4f}]  = ({b_lo/ref_b*1e4:+.0f}, {b_hi/ref_b*1e4:+.0f}] bps")
        s_lo, s_hi = lo - max(refs), hi - min(refs)
        print(f"    same, widened for the +-5 min ref range: ({s_lo:+.4f}, {s_hi:+.4f}]  = ({s_lo/ref_b*1e4:+.0f}, {s_hi/ref_b*1e4:+.0f}] bps")
        for lab, rf in (("ref row before", ref_b), ("ref row after", ref_a)):
            print(f"    [{lab}] ref {rf:.4f}: ref {'INSIDE' if lo < rf <= hi else 'OUTSIDE'} the settle bracket; distance to bracket {0 if lo < rf <= hi else (lo - rf if rf <= lo else rf - hi):+.4f}; "
                  f"basis interval with this ref ({lo - rf:+.4f}, {hi - rf:+.4f}] = ({(lo - rf) / rf * 1e4:+.0f}, {(hi - rf) / rf * 1e4:+.0f}] bps")
    else:
        which = "lower bound only (no NO rung settled)" if hi is None else "upper bound only"
        print(f"    bracket: ONE-SIDED, {which}: settle > {lo:g}")
        b_lo = lo - ref_b
        print(f"    basis (settle - ref) > {b_lo:+.4f}  = > {b_lo/ref_b*1e4:+.0f} bps  (no upper bound; widened for +-5 min ref range: > {lo - max(refs):+.4f})")
        print(f"    ref at/before the source time is {'above' if ref_b > lo else 'below'} the lower bound by {abs(ref_b-lo):.4f}")
    BR[ser]["open_b"] = open_b
    print(f"    (engine-recorded settlement time in settled.json: {Z(SETTLED[next(iter(v[1] for v in g.values()))][1])}Z -- the time the engine processed it, not the source time)")

print("\nHINDSIGHT (uses outcomes that were unknown at the frame): the last pre-settlement frame with a ladder fit, centre vs bracket vs ref")
# relaxed to >= 4 rungs for this one-off check, printed rung counts so nothing hides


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
    """least squares of mid on Phi((c-K)/w); free centre c and width w>0. Returns dict or None."""
    K = np.array([r[0] for r in rungs])
    y = np.array([r[1] for r in rungs])
    span = max(K.max() - K.min(), 1e-9)
    k0 = 0.5 * (K.max() + K.min())
    # centre where the mids cross 0.5 (linear interpolation, if bracketed)
    c_int = None
    for a in range(len(K) - 1):
        if (y[a] - 0.5) * (y[a + 1] - 0.5) <= 0 and y[a] != y[a + 1]:
            c_int = K[a] + (0.5 - y[a]) * (K[a + 1] - K[a]) / (y[a + 1] - y[a])
            break
    starts = []
    for cc in ([c_int] if c_int is not None else []) + [k0, K.min(), K.max()]:
        for ww in (0.15, 0.5, 1.5):
            starts.append((cc, ww * span))

    def res(p):
        c, lw = p
        return norm.cdf((c - K) / math.exp(lw)) - y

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
    rms = math.sqrt(2 * best.cost / len(K))
    return dict(c=c, w=w, rms=rms, n=len(K), in_range=bool(K.min() <= c <= K.max()), bound=bool(at_bound), ok=bool(best.success), K=K, y=y)


for ser in ("KXBRENTD", "KXGOLDD", "KXCOPPERD", "KXWTI"):
    b = BR[ser]
    event = [e for (s, e) in groups if s == ser][0]
    cand = [x for x in FR if x["ts"] <= b["t"] and len(good_rungs(x["markets"], event)) >= 4]
    if not cand:
        print(f"  {INSTR[ser]}: no frame before the source time with >= 4 qualifying rungs")
        continue
    x = cand[-1]
    rg = good_rungs(x["markets"], event)
    ft = fit_ladder(rg)
    p = x["perps"][SER[ser]]
    ref_f = p["ref"] / p["cs"]
    lo, hi = b["lo"], b["hi"]
    inside = (lo is not None and ft["c"] > lo) and (hi is None or ft["c"] <= hi)
    print(f"  {INSTR[ser]:7s} frame {Zm(x['ts'])}Z ({(b['t']-x['ts'])/60:.1f} min before the source time), {len(rg)} rungs, perp open={p['open']}: "
          f"centre {ft['c']:.4f} w {ft['w']:.4f} rms {ft['rms']*100:.1f}c; perp ref {ref_f:.4f}; centre-ref {ft['c']-ref_f:+.4f}; "
          f"bracket ({lo}, {hi}]: centre {'INSIDE' if inside else 'OUTSIDE'}; ref(frame) {'inside' if (lo is not None and ref_f>lo and (hi is None or ref_f<=hi)) else 'outside'}")

print("\nHINDSIGHT, WTI only: ladder after the assumed 19:30Z print (frames with >= 3 two-sided rungs; centre vs the settled bracket (81.49, 81.99], ref in the same frame)")
ev_w = [e for (s, e) in groups if s == "KXWTI"][0]
for x in FR:
    if BR["KXWTI"]["t"] - 3600 <= x["ts"] <= ev_close[ev_w]:
        rg = good_rungs(x["markets"], ev_w)
        p = x["perps"][SER["KXWTI"]]
        if len(rg) >= 3:
            ft = fit_ladder(rg)
            print(f"  {Zm(x['ts'])}Z rungs {len(rg)} ({'pre' if x['ts'] < BR['KXWTI']['t'] else 'post'}-print) centre {ft['c']:.3f} w {ft['w']:.3f}; perp ref {p['ref']/p['cs']:.3f} open={p['open']}; centre-ref {ft['c']-p['ref']/p['cs']:+.3f}")
        else:
            print(f"  {Zm(x['ts'])}Z rungs {len(rg)} ({'pre' if x['ts'] < BR['KXWTI']['t'] else 'post'}-print) too few for a fit; perp ref {p['ref']/p['cs']:.3f} open={p['open']}")

# ------------------------------------------------------------------------------------------------ section 2
hdr("2. LADDER CENTRE vs PERP REF, EVERY ELIGIBLE FRAME")
FITS = []  # one per (series, event, frame)
cnt = collections.Counter()
RUNGCNT = collections.defaultdict(list)
for fi, x in enumerate(FR):
    evs = collections.defaultdict(list)
    for m in x["markets"]:
        if m["series"] in SER:
            evs[(m["series"], m["event"])].append(m)
    for (s, e), ms in evs.items():
        p = x["perps"][SER[s]]
        rg = good_rungs(ms, e)
        cnt[(s, "event-frames seen")] += 1
        _h = (ev_close[e] - x["ts"]) / 3600.0
        RUNGCNT[(s, ">6" if _h > 6 else ("2-6" if _h > 2 else "<2"))].append(len(rg))
        if len(rg) < MIN_RUNGS:
            cnt[(s, "< 5 qualifying rungs")] += 1
            continue
        mid_p = (p["bid"] + p["ask"]) / 2
        spb = (p["ask"] - p["bid"]) / mid_p * 1e4
        dev = abs(mid_p - p["ref"]) / p["ref"]
        if p["open"] == 0:
            cls = "closed"
        elif spb < PERP_MAX_SPREAD_BPS and dev < PERP_MAX_DEV:
            cls = "open-ok"
        else:
            cls = "open-failing"
        ft = fit_ladder(rg)
        if ft is None or not ft["ok"] or ft["bound"]:
            cnt[(s, "fit failed or at bound")] += 1
            continue
        ref_u = p["ref"] / p["cs"]
        close = ev_close[e]
        hrs = (close - x["ts"]) / 3600.0
        bucket = ">6" if hrs > 6 else ("2-6" if hrs > 2 else "<2")
        post = None
        if s == "KXWTI":
            day = dt.datetime.fromtimestamp(close, dt.timezone.utc).replace(hour=T_ASSUMED_WTI_PRINT_UTC[0], minute=T_ASSUMED_WTI_PRINT_UTC[1], second=0, microsecond=0)
            post = x["ts"] >= day.timestamp()
        FITS.append(dict(fi=fi, ts=x["ts"], s=s, e=e, cls=cls, c=ft["c"], w=ft["w"], rms=ft["rms"], n=ft["n"], in_range=ft["in_range"],
                         ref=ref_u, b=ft["c"] - ref_u, bps=(ft["c"] - ref_u) / ref_u * 1e4, hrs=hrs, bucket=bucket, post=post,
                         rungs=rg, spb=spb, dev=dev, close=close, perp_open=p["open"]))
        cnt[(s, "fit kept " + cls)] += 1
print("funnel per series (event-frames = one ladder event in one frame):")
for s in ORDER:
    print(f"  {s:10s} " + ", ".join(f"{k[1]}={v}" for k, v in sorted(cnt.items()) if k[0] == s))
print(f"gate note: open-failing (perp open but spread >= {PERP_MAX_SPREAD_BPS:g} bps or |mid-ref|/ref >= {PERP_MAX_DEV:.0%}) fits kept: {sum(1 for r in FITS if r['cls']=='open-failing')}"
      f"  (the perp-quality gates removed {sum(1 for r in FITS if r['cls']=='open-failing')} fits beyond open==1)")
print(f"fits with centre outside the rung strike range (extrapolated): {sum(1 for r in FITS if not r['in_range'])} of {len(FITS)}")
print(f"fit rms (cents) over all kept fits: median {med([r['rms']*100 for r in FITS]):.2f}  p90 {pct([r['rms']*100 for r in FITS],90):.2f}")

# front-event selection: per (series, frame) the qualifying event with the earliest close
by_sf = collections.defaultdict(list)
for r in FITS:
    by_sf[(r["s"], r["fi"])].append(r)
FRONT = []
BACK = []
for k, lst in by_sf.items():
    lst.sort(key=lambda r: r["close"])
    FRONT.append(lst[0])
    BACK.extend(lst[1:])
print(f"series-frames with a kept fit: {len(FRONT)} (front event = earliest close), plus {len(BACK)} extra later-day event fits (not used in the primary tables)")


print("\nqualifying-rung count by hours to close (all events; qualifying = two-sided 'greater' rung, mid 0.03..0.97, spread <= 5c): event-frames, median qualifying rungs, share with >= 5")
for s in ORDER:
    print("  " + f"{s:10s} " + "; ".join(f"{bk}h: n={len(RUNGCNT[(s, bk)])} med={med(RUNGCNT[(s, bk)]):.1f} share>=5={np.mean([c >= MIN_RUNGS for c in RUNGCNT[(s, bk)]]):.2f}" for bk in (">6", "2-6", "<2") if RUNGCNT[(s, bk)]))

print("\nfit self-checks")
rng0 = np.random.default_rng(7)
errs_c, errs_w, nfail = [], [], 0
for _ in range(300):
    c0 = rng0.uniform(-3, 3); w0 = rng0.uniform(0.3, 3.0)
    Ks = np.sort(c0 + rng0.uniform(-3, 3) * w0 + np.arange(-4, 5) * w0 * rng0.uniform(0.2, 0.6))
    ys = norm.cdf((c0 - Ks) / w0)
    keep = (ys >= MID_LO) & (ys <= MID_HI)
    if keep.sum() < 5:
        continue
    r_ = fit_ladder(list(zip(Ks[keep], ys[keep])))
    if r_ is None or r_["bound"]:
        nfail += 1
        continue
    errs_c.append(abs(r_["c"] - c0) / w0); errs_w.append(abs(r_["w"] - w0) / w0)
print(f"  synthetic noise-free ladders (300 draws, rungs kept only if mid in 0.03..0.97): fits {len(errs_c)}, failures {nfail}, max |c err|/w {max(errs_c):.2e}, max |w err|/w {max(errs_w):.2e}")
rng1 = np.random.default_rng(11)
pick = rng1.choice(len(FITS), size=60, replace=False)
worse = 0
maxgap = 0.0
for i in pick:
    r_ = FITS[int(i)]
    K = np.array([q[0] for q in r_["rungs"]]); y = np.array([q[1] for q in r_["rungs"]])
    span = K.max() - K.min()
    cg = np.linspace(K.min() - span, K.max() + span, 401)
    wg = span * np.logspace(-3, 1.3, 300)
    cost_grid = min(0.5 * np.sum((norm.cdf((c_ - K) / wg[:, None]) - y) ** 2, axis=1).min() for c_ in cg)
    cost_fit = 0.5 * np.sum((norm.cdf((r_["c"] - K) / r_["w"]) - y) ** 2)
    if cost_fit > cost_grid + 1e-9:
        worse += 1
    maxgap = max(maxgap, cost_fit - cost_grid)
print(f"  real fits vs brute-force grid minimum (60 random kept fits): optimiser worse than the grid in {worse}; max (fit cost - grid cost) = {maxgap:.2e} (negative = fit better)")

def deltas(rows):
    """frame-to-frame changes of b within the same event between consecutive global frames of the same class."""
    byev = collections.defaultdict(list)
    for r in rows:
        byev[r["e"]].append(r)
    out = []
    for e, lst in byev.items():
        lst.sort(key=lambda r: r["fi"])
        for a, b in zip(lst, lst[1:]):
            if b["fi"] == a["fi"] + 1 and a["cls"] == b["cls"] and b["ts"] - a["ts"] <= MAX_FRAME_GAP_S:
                out.append((b["b"] - a["b"], (b["b"] - a["b"]) / b["ref"] * 1e4, b))
    return out


def table(rows_all, title):
    print(f"\n{title}")
    print("series     | perp class | hrs to close | n fits | n frames | median c-ref ($) | IQR p25..p75 ($) | median bps | sd of frame-to-frame change $ (bps) [n chg] | median w $ | median rms c")
    for s in ORDER:
        for cls in ("open-ok", "closed", "open-failing"):
            sub_cls = [r for r in rows_all if r["s"] == s and r["cls"] == cls]
            if not sub_cls:
                continue
            for bk in ("all", ">6", "2-6", "<2"):
                sub = sub_cls if bk == "all" else [r for r in sub_cls if r["bucket"] == bk]
                if not sub:
                    continue
                b = [r["b"] for r in sub]
                dl = deltas(sub_cls)
                dl = [d for d in dl if bk == "all" or d[2]["bucket"] == bk]
                print(f"{s:10s} | {cls:12s} | {bk:4s} | {len(sub):4d} | {len({r['fi'] for r in sub}):4d} | {f(med(b),4):>9s} | {f(pct(b,25),4):>9s}..{f(pct(b,75),4):<9s} | {f(med([r['bps'] for r in sub]),1):>7s} | "
                      f"{f(sd([d[0] for d in dl]),4):>8s} ({f(sd([d[1] for d in dl]),1)}) [{len(dl)}] | {f(med([r['w'] for r in sub]),4):>8s} | {f(med([r['rms']*100 for r in sub]),2)}")


table(FRONT, "2a. PRIMARY: one fit per (series, frame) = the front event (earliest close). c - perp ref/cs, dollars of underlying; bucket by (event close - frame ts); change buckets by the later frame")
table(BACK, "2b. SECONDARY: the later-day events only (their frames are the same frames as 2a, so NOT independent of 2a)")

# WTI pre/post print split (assumed 19:30Z print)
print("\n2c. WTI front-event fits split by the ASSUMED 19:30Z settlement print on the event's date (post-print frames: the ladder is pricing a number that exists)")
for cls in ("open-ok", "closed"):
    for post in (False, True):
        sub = [r for r in FRONT if r["s"] == "KXWTI" and r["cls"] == cls and r["post"] is post]
        if sub:
            dl = deltas([r for r in FRONT if r["s"] == "KXWTI" and r["cls"] == cls and r["post"] is post])
            b = [r["b"] for r in sub]
            print(f"  WTI {cls:8s} {'post' if post else 'pre '}-print: n fits {len(sub)} frames {len({r['fi'] for r in sub})}  median c-ref {f(med(b),4)} IQR {f(pct(b,25),4)}..{f(pct(b,75),4)}  sd of changes {f(sd([d[0] for d in dl]),4)} [{len(dl)}]  hours-to-close range {min(r['hrs'] for r in sub):.1f}..{max(r['hrs'] for r in sub):.1f}")

print("\n2d. per event (front events only): number of fits, first/last frame, median c-ref, drift check (median of first half vs second half of open-ok fits)")
evs = collections.defaultdict(list)
for r in FRONT:
    evs[(r["s"], r["e"], r["cls"])].append(r)
for k in sorted(evs, key=lambda k: (ORDER.index(k[0]), k[1], k[2])):
    lst = sorted(evs[k], key=lambda r: r["fi"])
    h = len(lst) // 2
    print(f"  {k[0]:10s} {k[1][2:]:22s} {k[2]:12s} n={len(lst):3d} {Zm(lst[0]['ts'])}Z..{Zm(lst[-1]['ts'])}Z median {f(med([r['b'] for r in lst]),4)}  first half {f(med([r['b'] for r in lst[:h]]),4) if h else 'n/a'} second half {f(med([r['b'] for r in lst[h:]]),4)}  min {f(min(r['b'] for r in lst),4)} max {f(max(r['b'] for r in lst),4)}")

# ------------------------------------------------------------------------------------------------ section 3
hdr("3. IS THE BASIS A CORRECTABLE CONSTANT?  ref + trailing median basis (previous 12 eligible frames of the same event) vs raw ref")
print("Target = ladder centre at frame j.  Predictors available at frame j: ref_j/cs (contemporaneous perp) and the basis b of frames j-12..j-1 only (same event).")
print(f"Gates: perp class open-ok at j and at all 12 history frames; frame j is the immediately next snapshot after j-1 (gap <= {MAX_FRAME_GAP_S//60} min); "
      f"history spans <= {TRAIL_MAX_AGE_H:g} h; front event only.  Units: dollars and share of the fitted width w_j.  n = target frames (independent in the sense of distinct snapshots; consecutive frames are still autocorrelated).")


def block_boot(x, B=BOOT_B, L=BOOT_BLOCK, seed=BOOT_SEED):
    x = np.asarray(x, float)
    n = len(x)
    if n < 2 * L:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    nb = int(math.ceil(n / L))
    means = np.empty(B)
    for i in range(B):
        st = rng.integers(0, n - L + 1, size=nb)
        idx = np.concatenate([np.arange(s, s + L) for s in st])[:n]
        means[i] = x[idx].mean()
    return float(np.percentile(means, 5)), float(np.percentile(means, 95))


PRED = {}
gate = collections.Counter()
for s in ORDER:
    byev = collections.defaultdict(list)
    for r in FRONT:
        if r["s"] == s and r["cls"] == "open-ok":
            byev[r["e"]].append(r)
    rows = []
    for e, lst in byev.items():
        lst.sort(key=lambda r: r["fi"])
        for j in range(len(lst)):
            gate[(s, "open-ok fits (potential targets)")] += 1
            if j < TRAIL_N:
                gate[(s, "fewer than 12 earlier open-ok fits in the event")] += 1
                continue
            hist = lst[j - TRAIL_N:j]
            tgt = lst[j]
            if tgt["fi"] != lst[j - 1]["fi"] + 1 or tgt["ts"] - lst[j - 1]["ts"] > MAX_FRAME_GAP_S:
                gate[(s, "target not the immediately next frame")] += 1
                continue
            if tgt["ts"] - hist[0]["ts"] > TRAIL_MAX_AGE_H * 3600:
                gate[(s, "history older than 8 h")] += 1
                continue
            mb = med([h["b"] for h in hist])
            last = hist[-1]["b"]
            rows.append(dict(t=tgt, med=mb, last=last, ev=e))
            gate[(s, "targets kept")] += 1
    PRED[s] = rows
print("\ngate counts:")
for s in ORDER:
    print(f"  {s:10s} " + "; ".join(f"{k[1]}: {v}" for k, v in sorted(gate.items()) if k[0] == s))

print("\nresults (dollars unless stated). raw = ref_j; med12 = ref_j + median(b_{j-12..j-1}); last1 = ref_j + b_{j-1}. share-of-w = mean(|err|/w_j).")
print("series     | n target frames | events | MAE raw $ | MAE med12 $ | MAE last1 $ | share-of-w raw | share-of-w med12 | share-of-w last1 | med12 wins (frames) | mean(|raw|-|med12|) $ [90% block-boot CI] | mean signed err raw $ | mean signed err med12 $ | median w $ | MAE raw bps | MAE med12 bps")
SUMM = {}
for s in ORDER:
    rows = PRED[s]
    if not rows:
        print(f"{s:10s} | 0 | - | no targets")
        continue
    er = np.array([r["t"]["b"] for r in rows])
    em = np.array([r["t"]["b"] - r["med"] for r in rows])
    el = np.array([r["t"]["b"] - r["last"] for r in rows])
    w = np.array([r["t"]["w"] for r in rows])
    refs_ = np.array([r["t"]["ref"] for r in rows])
    dlt = np.abs(er) - np.abs(em)
    ci = block_boot(dlt)
    wins = int((np.abs(em) < np.abs(er)).sum())
    ties = int((np.abs(em) == np.abs(er)).sum())
    SUMM[s] = dict(n=len(rows), mae_raw=float(np.abs(er).mean()), mae_med=float(np.abs(em).mean()))
    print(f"{s:10s} | {len(rows):4d} | {len({r['ev'] for r in rows})} | {np.abs(er).mean():.4f} | {np.abs(em).mean():.4f} | {np.abs(el).mean():.4f} | "
          f"{(np.abs(er)/w).mean():.3f} | {(np.abs(em)/w).mean():.3f} | {(np.abs(el)/w).mean():.3f} | {wins}/{len(rows)} (ties {ties}) | {dlt.mean():+.4f} [{ci[0]:+.4f}, {ci[1]:+.4f}] | "
          f"{er.mean():+.4f} | {em.mean():+.4f} | {np.median(w):.4f} | {(np.abs(er)/refs_*1e4).mean():.1f} | {(np.abs(em)/refs_*1e4).mean():.1f}")

print("\nautocorrelation of the med12 errors (target-frame order) and the implied effective number of independent frames n_eff = n (1-rho)/(1+rho) (rho > 0)")
for s in ORDER:
    rows = PRED[s]
    if len(rows) < 5:
        continue
    e_ = np.array([r["t"]["b"] - r["med"] for r in rows])
    r0_ = np.array([r["t"]["b"] for r in rows])
    rho = float(np.corrcoef(e_[:-1], e_[1:])[0, 1])
    rho_raw = float(np.corrcoef(r0_[:-1], r0_[1:])[0, 1])
    print(f"  {s:10s} n={len(rows)}  lag-1 autocorr of med12 error {rho:+.2f} (n_eff {len(rows) * (1 - rho) / (1 + rho) if rho > 0 else len(rows):.0f}); of raw error {rho_raw:+.2f}; target frames span {Zm(rows[0]['t']['ts'])}Z..{Zm(rows[-1]['t']['ts'])}Z")

print("\nLOOK-AHEAD reference (NOT usable by a bot): whole-sample median basis of the same targets' events, applied to every target, to show the noise floor")
for s in ORDER:
    rows = PRED[s]
    if not rows:
        continue
    er = np.array([r["t"]["b"] for r in rows])
    m_all = float(np.median(er))
    ee = er - m_all
    w = np.array([r["t"]["w"] for r in rows])
    print(f"  {s:10s} whole-sample median basis {m_all:+.4f}: MAE {np.abs(ee).mean():.4f} $ = {(np.abs(ee)/w).mean():.3f} of w   (raw MAE {np.abs(er).mean():.4f} $ = {(np.abs(er)/w).mean():.3f} of w)")

print("\nSensitivity: the same test with the 12-frame median replaced by a 6-frame median, and with ref_{j-1} (a stale ref: true one-frame-ahead forecast) -- same gates as above")
for s in ORDER:
    byev = collections.defaultdict(list)
    for r in FRONT:
        if r["s"] == s and r["cls"] == "open-ok":
            byev[r["e"]].append(r)
    e6, e6raw, e1, e1raw = [], [], [], []
    for e, lst in byev.items():
        lst.sort(key=lambda r: r["fi"])
        for j in range(TRAIL_N, len(lst)):
            tgt, prev = lst[j], lst[j - 1]
            if tgt["fi"] != prev["fi"] + 1 or tgt["ts"] - prev["ts"] > MAX_FRAME_GAP_S or tgt["ts"] - lst[j - TRAIL_N]["ts"] > TRAIL_MAX_AGE_H * 3600:
                continue
            h6 = med([h["b"] for h in lst[j - 6:j]])
            h12 = med([h["b"] for h in lst[j - TRAIL_N:j]])
            e6.append(tgt["b"] - h6)
            e6raw.append(tgt["b"])
            # forecast with stale ref_{j-1}: predicted c_j = ref_{j-1} + h12 ; error vs c_j
            e1.append(tgt["c"] - (prev["ref"] + h12))
            e1raw.append(tgt["c"] - prev["ref"])
    if e6:
        print(f"  {s:10s} n={len(e6):3d}  6-frame median MAE {np.mean(np.abs(e6)):.4f} vs raw {np.mean(np.abs(e6raw)):.4f};  stale-ref forecast: 12-frame correction MAE {np.mean(np.abs(e1)):.4f} vs raw ref_(j-1) {np.mean(np.abs(e1raw)):.4f}")

# ------------------------------------------------------------------------------------------------ section 4
hdr("4. WHAT THE MEASURED BASIS DOES TO TWO KINDS OF FAIR (computed from the section-2 fits; not an edge claim)")
print("4a. A ref-based fair that uses the ladder's own width but assumes basis 0 prices the rung struck AT the ladder centre (K = c) at Phi(-b/w) instead of 0.50.")
print("    Error in cents of probability = Phi(-b/w) - 0.5, per open-ok front fit.  Positive = the ref-based YES fair is too HIGH.")
print("series     | n fits | median b/w | median error c | median |error| c | p90 |error| c | share of fits with |error| > 5c | same, hrs<2 only: n, median |error| c")
for s in ORDER:
    sub = [r for r in FRONT if r["s"] == s and r["cls"] == "open-ok"]
    if not sub:
        continue
    err = np.array([(norm.cdf(-r["b"] / r["w"]) - 0.5) * 100 for r in sub])
    bw = np.array([r["b"] / r["w"] for r in sub])
    sub2 = np.array([(norm.cdf(-r["b"] / r["w"]) - 0.5) * 100 for r in sub if r["bucket"] == "<2"])
    print(f"{s:10s} | {len(sub):4d} | {np.median(bw):+.3f} | {np.median(err):+.2f} | {np.median(np.abs(err)):.2f} | {np.percentile(np.abs(err),90):.2f} | {(np.abs(err)>5).mean():.2f} | "
          f"{len(sub2)}, {f(np.median(np.abs(sub2)) if len(sub2) else float('nan'),2)}")

print("\n4b. Ladder-fit fair: how well does the fit reproduce the ladder it is fitted on?  Leave-one-out by rung position (hold out one rung, refit the rest, predict its mid).")
print("    This tests the fit against the ladder's own quotes (interpolation error), NOT against any settlement. Open-ok front fits; frames with 5 rungs leave 4 points for 2 parameters.")
LOO = collections.defaultdict(lambda: collections.defaultdict(list))
nloo = collections.Counter()


def refit_from(rungs, c0, w0):
    K = np.array([r[0] for r in rungs])
    y = np.array([r[1] for r in rungs])
    span = max(K.max() - K.min(), 1e-9)

    def res(p):
        return norm.cdf((p[0] - K) / math.exp(p[1])) - y

    best = None
    for cc, ww in ((c0, w0), (float(K.mean()), 0.3 * span), (c0, 0.1 * span), (c0, 1.0 * span)):
        try:
            r = least_squares(res, [cc, math.log(max(ww, span * 2e-3))], bounds=([K.min() - 5 * span, math.log(span * 1e-3)], [K.max() + 5 * span, math.log(span * 20)]), x_scale=[span, 1.0])
        except Exception:
            continue
        if best is None or r.cost < best.cost - 1e-15:
            best = r
    return float(best.x[0]), math.exp(best.x[1])


for r in FRONT:
    if r["cls"] != "open-ok":
        continue
    rg = r["rungs"]
    for i, (K, mid) in enumerate(rg):
        rest = rg[:i] + rg[i + 1:]
        c, w = refit_from(rest, r["c"], r["w"])
        pred = float(norm.cdf((c - K) / w))
        pos = "end" if i in (0, len(rg) - 1) else "interior"
        LOO[r["s"]][pos].append(abs(pred - mid) * 100)
        LOO[r["s"]]["all"].append(abs(pred - mid) * 100)
    nloo[r["s"]] += 1
print("series     | n frames | held-out predictions | MAE all c | MAE interior c | MAE end rungs c | p90 abs err c | in-sample rms median c")
for s in ORDER:
    if not nloo[s]:
        continue
    a = LOO[s]["all"]
    rms_ = [r["rms"] * 100 for r in FRONT if r["s"] == s and r["cls"] == "open-ok"]
    print(f"{s:10s} | {nloo[s]:4d} | {len(a):5d} | {np.mean(a):.2f} | {np.mean(LOO[s]['interior']):.2f} | {np.mean(LOO[s]['end']):.2f} | {np.percentile(a,90):.2f} | {np.median(rms_):.2f}")

print("\n4c. Centre jitter of the ladder fit itself: sd of frame-to-frame change in c MINUS the change in ref (= change in b, section 2a) vs the fitted width w, open-ok front fits")
print("series     | sd of change in b $ | median w $ | sd(change in b)/median w | median |b| / median w")
for s in ORDER:
    sub = [r for r in FRONT if r["s"] == s and r["cls"] == "open-ok"]
    dl = deltas(sub)
    if len(dl) >= 3 and sub:
        print(f"{s:10s} | {sd([d[0] for d in dl]):.4f} | {med([r['w'] for r in sub]):.4f} | {sd([d[0] for d in dl])/med([r['w'] for r in sub]):.3f} | {med([abs(r['b']) for r in sub])/med([r['w'] for r in sub]):.3f}")

print("\n4d. Timing-noise floor: LESSONS say ladder quotes are fetched up to ~90-160 s after the frame stamp while the perp is read at the stamp (not re-verified here).")
print("    sd of the perp's own 2-minute move (tape rows 100-140 s apart, open-ok-looking rows = bid/ask spread < 60 bps), in underlying units, vs the sd of the frame-to-frame change in b (4c):")
print("series     | n 2-min moves | sd of 2-min ref move $ | sd of 30-min change in b $ (open-ok) | ratio")
for s in ORDER:
    perp = SER[s]; cs = FR[-1]["perps"][perp]["cs"]
    rows = TAPE[perp]
    mv = []
    for a, b_ in zip(rows, rows[1:]):
        if 100 <= b_[0] - a[0] <= 140 and (a[2] - a[1]) / ((a[1] + a[2]) / 2) * 1e4 < PERP_MAX_SPREAD_BPS and (b_[2] - b_[1]) / ((b_[1] + b_[2]) / 2) * 1e4 < PERP_MAX_SPREAD_BPS:
            mv.append((b_[4] - a[4]) / cs)
    dl = deltas([r for r in FRONT if r["s"] == s and r["cls"] == "open-ok"])
    print(f"{s:10s} | {len(mv):4d} | {sd(mv):.4f} | {sd([d[0] for d in dl]):.4f} | {sd(mv) / sd([d[0] for d in dl]):.2f}")

print("\nDONE. nothing was written; 0 network calls; 0 Kalshi tool calls.")
