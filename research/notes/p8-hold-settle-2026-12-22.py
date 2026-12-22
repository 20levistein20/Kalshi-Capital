"""P8 hold-to-settlement of the simulated passive fills + calibration of the six commodity daily ladders
(read-only; prints to stdout only).

Run from the repo root:  python3 -I research/notes/p8-hold-settle-2026-12-22.py
Deterministic: fixed seeds, sorted inputs. Reads only data/ (plus engine/fees.py, imported read-only with
bytecode writing switched off). Writes nothing. No network, no Kalshi tool.

Part 1-2: the fill simulation of research/notes/p8-ladder-flow-markout-2026-12-22.py is COPIED here (variant A =
one tick inside the touch, fill at or through, 10 lots, print fraction 0.5; B and C as summaries), fills are kept
only on rungs whose result is in data/meta/settled.json, and each is held to settlement.
Part 3-4: calibration of the ladder mid at 12h/6h/3h/1h before close vs a perp-implied lognormal fair, and the
longshot check. The perp fair uses only data available at the frame (snapshot perp ref; trailing hourly candles
that were COMPLETE at the frame; ladder-fit offsets from EARLIER frames only).
"""
import glob
import gzip
import importlib.util
import json
import math
import os
import sys
import warnings
from collections import defaultdict
from datetime import datetime, timezone

sys.dont_write_bytecode = True
warnings.filterwarnings("ignore")
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

SERIES = ["KXGOLDD", "KXWTI", "KXBRENTD", "KXSILVERD", "KXCOPPERD", "KXNATGASD"]
PERP = {"KXGOLDD": "P:KXGOLDPERP", "KXWTI": "P:KXWTIFUTURE", "KXBRENTD": "P:KXBRENTFUTURE",
        "KXSILVERD": "P:KXSILVERPERP", "KXCOPPERD": "P:KXCOPPERPERP", "KXNATGASD": "P:KXHHGASFUTURE"}
BUCKETS = [">12h", "3-12h", "<3h"]
MAX_GAP = 2700.0
QTY = 10
PRINT_FRACTION = 0.5
EPS = 1e-9
DRAWS = 10000
RUN_GAP = 2                    # frames: a new fill-run starts when more than 2 frames pass without a fill on the rung+side
VARIANTS = {"A": (1, False), "B": (1, True), "C": (2, False)}
VARIANT_NAMES = {"A": "A (one tick inside, at or through; pre-registered base)", "B": "B (one tick inside, strictly through)",
                 "C": "C (two ticks inside, at or through)"}
ORIG_A_FILLS, ORIG_A_CTRCTS = 208, 1474     # counts printed by the original markout script, variant A (consistency check only)

TARGET_H = (12, 6, 3, 1)
TARGET_TOL_H = 0.4             # nearest frame to close-h must be within 24 minutes
MID_LO, MID_HI, MAX_SPREAD = 0.03, 0.97, 0.05   # ladder-fit rung gates (same as p8-basis-audit)
MIN_FIT_RUNGS = 5
SIG_WINDOW, SIG_MIN = 48, 24   # hourly returns
MIN_OFF = 6                    # earlier ladder-fit frames needed before an offset is used
FAIR_CLIP = (0.01, 0.99)
WTI_PRINT_UTC_H, WTI_PRINT_UTC_M = 19, 30
BINS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0001)]

ROOT = os.getcwd()
assert os.path.isdir(os.path.join(ROOT, "data")), "run from the repo root"


def zt(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%m-%d %H:%MZ")


def load_gz(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


# ------------------------------------------------------------------ fees (engine/fees.py, read-only import)
_spec = importlib.util.spec_from_file_location("kalshi_fees_ro", os.path.join(ROOT, "engine", "fees.py"))
fees = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fees)

# ------------------------------------------------------------------ load
frames = sorted((load_gz(p) for p in sorted(glob.glob("data/snaps/*/*.json.gz"))), key=lambda d: d["ts"])
ts_list = [d["ts"] for d in frames]
fmk = [{m["id"]: m for m in d["markets"] if m.get("series") in SERIES} for d in frames]
steps = []
for p in sorted(glob.glob("data/episodes/*/steps.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        for line in f:
            steps.append(json.loads(line))
steps.sort(key=lambda s: float(s["ts"]))
assert [float(s["ts"]) for s in steps] == ts_list, "episode step timestamps differ from snap frame timestamps"

prints_all = {}
for k, s in enumerate(steps):
    for p in s.get("trades") or []:
        key = (p["t"], p["ts"], p["yp"], p["n"], p["side"])
        if key not in prints_all:
            prints_all[key] = (p["t"], p["ts"], p["yp"], p["n"], p["side"], set())
        prints_all[key][5].add(k)
prints = defaultdict(list)
for key, v in prints_all.items():
    prints["K:" + v[0]].append((v[1], v[2], v[3], v[4], v[5]))
for v in prints.values():
    v.sort(key=lambda x: (x[0], x[1], x[2], x[3]))

settled_raw = json.load(open("data/meta/settled.json"))
settled = {k: float(v[0]) for k, v in settled_raw.items()}
tape_meta = json.load(open("data/meta/perp_tape.json"))
candles = json.load(open("data/cache/perp_candles.json"))["candles"]
for tk in candles:
    candles[tk].sort(key=lambda r: r[0])

print("P8 HOLD-TO-SETTLEMENT OF SIMULATED PASSIVE FILLS + LADDER CALIBRATION - six commodity daily ladders")
print(f"numpy {np.__version__}, python {sys.version.split()[0]}; frames {len(frames)}; first {zt(ts_list[0])}, last {zt(ts_list[-1])}")
six_settled = sorted(k for k in settled if k.split("-")[0][2:] in SERIES)
print(f"settled.json: {len(settled)} rungs in total (value = [result, engine processing ts]); of the six series: {len(six_settled)} rungs")
ev_settled = defaultdict(list)
for k in six_settled:
    ev_settled[k.rsplit("-", 1)[0]].append(k)
for e in sorted(ev_settled):
    print(f"  {e[2:]:<22} rungs {len(ev_settled[e])}: " + ", ".join(f"{k.rsplit('-T', 1)[1]}={int(settled[k])}" for k in sorted(ev_settled[e])))
print(f"settlement day(s) covered by those events: 2026-12-21 only (event ids ...26DEC21..); newest settled.json processing stamp {zt(max(v[1] for v in settled_raw.values()))}")
print(f"fee check: maker flag in the `fee` field of the six series (third element), over all snapshot markets: "
      f"{sorted({tuple(m.get('fee') or []) for f in fmk for m in f.values()})}")


# ------------------------------------------------------------------ bootstrap helpers
def cboot(num, den, seed, lo=2.5, hi=97.5):
    """ratio estimator sum(num)/sum(den) over clusters with percentile cluster bootstrap. Returns (mean, lo, hi, C)."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    C = len(num)
    if C == 0 or den.sum() <= 0:
        return None
    mean = num.sum() / den.sum()
    if C < 2:
        return mean, None, None, C
    rng = np.random.default_rng(seed)
    ests, left = [], DRAWS
    while left > 0:
        b = min(2000, left)
        idx = rng.integers(0, C, size=(b, C))
        d = den[idx].sum(1)
        ests.append(np.where(d > 0, num[idx].sum(1) / np.where(d > 0, d, 1), np.nan))
        left -= b
    ests = np.concatenate(ests)
    ests = ests[~np.isnan(ests)]
    return mean, float(np.percentile(ests, lo)), float(np.percentile(ests, hi)), C


def clusters(rows, keyf, valf, wf):
    cl = {}
    for r in rows:
        c = cl.setdefault(keyf(r), [0.0, 0.0])
        c[0] += wf(r) * valf(r)
        c[1] += wf(r)
    ks = sorted(cl, key=str)
    return [cl[k][0] for k in ks], [cl[k][1] for k in ks]


def fmtc(b, scale=100.0, nd=2):
    """format cboot result scaled (cents)."""
    if b is None:
        return "n/a"
    m, lo, hi, C = b
    if lo is None:
        return f"{scale * m:+.{nd}f} [1 cluster: no CI]"
    return f"{scale * m:+.{nd}f} [{scale * lo:+.{nd}f},{scale * hi:+.{nd}f}]"


def derive_results(ev_id):
    """monotone inference from the settled.json rungs of an event: strikes <= highest YES are YES, >= lowest NO are NO."""
    rs = {}
    for k in ev_settled.get(ev_id, []):
        rs[float(k.rsplit("-T", 1)[1])] = settled[k]
    yes = [K for K, v in rs.items() if v >= 0.5]
    no = [K for K, v in rs.items() if v < 0.5]
    lo = max(yes) if yes else None
    hi = min(no) if no else None
    assert lo is None or hi is None or lo < hi, "inconsistent settled rungs"
    return lo, hi


# ================================================================== PART 1: fill simulation (copied from the markout script)
def bucket(h):
    return ">12h" if h > 12 else ("3-12h" if h >= 3 else "<3h")


def eligible_qty(plist, ts0, ts1, side_q, L, strict):
    tot = 0.0
    for ts, yp, n, side, listed in plist:
        if ts <= ts0 or ts > ts1:
            continue
        if side_q == "bid":
            ok = side == "no" and (yp < L - EPS if strict else yp <= L + EPS)
        else:
            ok = side == "yes" and (yp > L + EPS if strict else yp >= L - EPS)
        if ok:
            tot += PRINT_FRACTION * n
    return tot


intervals = [k for k in range(len(frames) - 1) if ts_list[k + 1] - ts_list[k] <= MAX_GAP]


def simulate(offset, strict):
    recs = []
    nq = 0
    for k in intervals:
        t0, t1 = ts_list[k], ts_list[k + 1]
        for mid_id, m in sorted(fmk[k].items()):
            if m.get("status") not in (None, "active") or m.get("stale"):
                continue
            if not m.get("close") or m["close"] <= t0:
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None:
                continue
            tick = m.get("tick") or 0.01
            spread_ticks = (ya - yb) / tick
            if spread_ticks < (offset + 1) - 1e-6:
                continue
            mid0 = 0.5 * (yb + ya)
            if not (0.05 - 1e-9 <= mid0 <= 0.95 + 1e-9):
                continue
            h = (m["close"] - t0) / 3600.0
            nm = fmk[k + 1].get(mid_id)
            mid1 = None
            if nm is not None and nm.get("yb") is not None and nm.get("ya") is not None:
                mid1 = 0.5 * (nm["yb"] + nm["ya"])
            for side_q in ("bid", "ask"):
                L = round(yb + offset * tick, 6) if side_q == "bid" else round(ya - offset * tick, 6)
                nq += 1
                tot = eligible_qty(prints.get(mid_id, []), t0, t1, side_q, L, strict)
                q = math.floor(min(QTY, tot) + 1e-9)
                if q < 1:
                    continue
                recs.append(dict(series=m["series"], bucket=bucket(h), h=h, k=k, ts=t0, event=m["event"], mid=mid_id,
                                 strike=m["strike"]["floor"], side=side_q, L=L, q=q, mid0=mid0, mid1=mid1, mkt=m,
                                 spread=spread_ticks))
    return recs, nq


# ================================================================== PART 2: hold to settlement
def pnl_fields(r, res=None):
    res = settled[r["mid"]] if res is None else res
    r["res"] = res
    if r["side"] == "bid":              # long YES at L
        r["hold"] = res - r["L"]
        r["imp0"] = r["mid0"] - r["L"]
        r["imp1"] = None if r["mid1"] is None else r["mid1"] - r["L"]
        r["buy_px"] = r["L"]            # price of the token bought (YES at L)
    else:                               # short YES at L = long NO at 1-L
        r["hold"] = (1.0 - res) - (1.0 - r["L"])
        r["imp0"] = r["L"] - r["mid0"]
        r["imp1"] = None if r["mid1"] is None else r["L"] - r["mid1"]
        r["buy_px"] = 1.0 - r["L"]
    r["resid"] = r["hold"] - r["imp0"]              # = side-signed (result - mid at posting): the ladder's calibration miss at the fill
    r["fee_maker"] = fees.fee(None, r["mkt"], r["L"], r["q"], maker=True) / r["q"]
    r["fee_taker"] = fees.fee(None, r["mkt"], r["L"], r["q"], maker=False) / r["q"]


def add_runs(rows):
    by = defaultdict(list)
    for r in rows:
        by[(r["mid"], r["side"])].append(r)
    for key, lst in by.items():
        lst.sort(key=lambda r: r["k"])
        run, prev = 0, None
        for r in lst:
            if prev is not None and r["k"] - prev > RUN_GAP:
                run += 1
            r["run"] = (r["event"], r["strike"], r["side"], run)
            prev = r["k"]


def cw(rows, f):
    q = sum(r["q"] for r in rows)
    return sum(r["q"] * f(r) for r in rows) / q if q else float("nan")


def stat_line(rows, label, seed):
    """pooled row: counts + contract-weighted means with run-cluster bootstrap CIs (cents)."""
    if not rows:
        return f"  {label:<26}{0:>6}"
    nrun = len({r["run"] for r in rows})
    nev = len({r["event"] for r in rows})
    def bs(fn, off):
        n, d = clusters(rows, lambda r: r["run"], fn, lambda r: r["q"])
        return cboot(n, d, seed + off)
    b_hold = bs(lambda r: r["hold"], 0)
    b_res = bs(lambda r: r["resid"], 1)
    imp0 = 100 * cw(rows, lambda r: r["imp0"])
    ft = 100 * cw(rows, lambda r: r["fee_taker"])
    fm = 100 * cw(rows, lambda r: r["fee_maker"])
    return (f"  {label:<26}{len(rows):>6}{int(sum(r['q'] for r in rows)):>7}{nrun:>6}{nev:>5} | {imp0:+7.2f} | {fmtc(b_hold):<30}| "
            f"{fmtc(b_res):<30}| {fm:5.2f} {ft:5.2f}")


HDR = (f"  {'row':<26}{'fills':>6}{'ctrcts':>7}{'runs':>6}{'evts':>5} | {'implied':>7} | {'hold P&L c/ctrct [95% CI]':<30}| "
       f"{'hold - implied [95% CI]':<30}| {'mkr':>5} {'tkr':>5}")

all_results = {}
for vi, (vn, (off, strict)) in enumerate(VARIANTS.items()):
    recs, nq = simulate(off, strict)
    all_results[vn] = (recs, nq)
recsA, nqA = all_results["A"]
assert len(recsA) == ORIG_A_FILLS and sum(r["q"] for r in recsA) == ORIG_A_CTRCTS, \
    f"variant A does not reproduce the original markout script ({len(recsA)} fills, {sum(r['q'] for r in recsA)} contracts)"

print("\n" + "=" * 140)
print("PART 1. FILL SIMULATION (copied from p8-ladder-flow-markout-2026-12-22.py) AND THE SETTLED FILTER")
print(f"intervals (gap <= {MAX_GAP:.0f}s): {len(intervals)} of {len(frames) - 1}; hypothetical size {QTY}; print fraction {PRINT_FRACTION}")
print(f"reproduction check, variant A: {len(recsA)} fills / {sum(r['q'] for r in recsA)} contracts = the original script's {ORIG_A_FILLS} / {ORIG_A_CTRCTS} (assert passed)")
kept = {}
for vn in VARIANTS:
    recs, nq = all_results[vn]
    ks = [r for r in recs if r["mid"] in settled]
    for r in ks:
        pnl_fields(r)
    add_runs(ks)
    kept[vn] = ks
    print(f"variant {VARIANT_NAMES[vn]}: quote-sides {nq}; fills {len(recs)}; contracts {sum(r['q'] for r in recs)}; "
          f"with a settled result in settled.json: fills {len(ks)}, contracts {int(sum(r['q'] for r in ks))}, "
          f"(event,frame) clusters {len({(r['event'], r['k']) for r in ks})}, fill-runs {len({r['run'] for r in ks})}, "
          f"ladder-events {len({r['event'] for r in ks})}, distinct settled rungs {len({r['mid'] for r in ks})}")
A = kept["A"]
print(f"  fills dropped because the rung is not in settled.json: {len(recsA) - len(A)} of {len(recsA)} "
      f"({sum(1 for r in recsA if r['series'] in ('KXSILVERD', 'KXNATGASD'))} of them silver/natgas: no result anywhere)")
print(f"  fill dates (UTC date of the posting frame) among kept fills: {sorted({datetime.fromtimestamp(r['ts'], timezone.utc).date().isoformat() for r in A})}; "
      f"all kept rungs settle on 2026-12-21: {sorted({r['event'][2:] for r in A})}")
print(f"  by series (variant A): " + "; ".join(f"{s} fills {sum(1 for r in A if r['series'] == s)} / rungs {len({r['mid'] for r in A if r['series'] == s})}"
                                              for s in SERIES))
print(f"  RUN = consecutive fill frames on one rung and side (a gap of more than {RUN_GAP} frames starts a new run); "
      f"CLUSTER levels: run (requested, event x rung-run), event x rung, event.")

print("\n" + "=" * 140)
print("PART 2. HOLD-TO-SETTLEMENT P&L PER CONTRACT (cents), variant A kept fills")
print("hold = result - L for a YES buy at L (bid fill); (1-result) - (1-L) for a NO buy at 1-L (ask fill). implied = ladder mid at the posting frame "
      "minus the fill price (side-signed), what the ladder's own price said the fill was worth. hold - implied = side-signed (result - mid): "
      "the ladder's miss at the fill. mkr/tkr = fee per contract from engine/fees.py (maker flag in the market's `fee` field; taker shown "
      "separately and is illustrative: a taker would also pay the spread).")
print(HDR)
print(stat_line(A, "ALL variant A", 100))
for i, sd in enumerate(["bid", "ask"]):
    print(stat_line([r for r in A if r["side"] == sd], f"side {sd} ({'long YES' if sd == 'bid' else 'long NO'})", 110 + 10 * i))
for i, s in enumerate(SERIES):
    rr = [r for r in A if r["series"] == s]
    if rr:
        print(stat_line(rr, f"series {s}", 200 + 10 * i))
for i, b in enumerate(BUCKETS):
    rr = [r for r in A if r["bucket"] == b]
    if rr:
        print(stat_line(rr, f"hours to close {b}", 300 + 10 * i))
for i, e in enumerate(sorted({r["event"] for r in A})):
    print(stat_line([r for r in A if r["event"] == e], f"event {e[2:]}", 400 + 10 * i))
print("\n  pooled variant A, three cluster levels (contract-weighted hold P&L, cents; 95% percentile cluster bootstrap, "
      f"{DRAWS} draws)")
for lab, kf in [("event x rung-run (requested)", lambda r: r["run"]), ("event x rung", lambda r: (r["event"], r["strike"])),
                ("event", lambda r: r["event"])]:
    n, d = clusters(A, kf, lambda r: r["hold"], lambda r: r["q"])
    n2, d2 = clusters(A, kf, lambda r: r["resid"], lambda r: r["q"])
    print(f"    {lab:<30} clusters {len(n):>3} | hold {fmtc(cboot(n, d, 501)):<34} | hold - implied {fmtc(cboot(n2, d2, 502))}")
ev_means = []
for e in sorted({r["event"] for r in A}):
    ev_means.append(100 * cw([r for r in A if r["event"] == e], lambda r: r["hold"]))
tcrit = float(__import__("scipy.stats", fromlist=["t"]).t.ppf(0.975, len(ev_means) - 1))
em, es = float(np.mean(ev_means)), float(np.std(ev_means, ddof=1))
print(f"    event-level t interval (unweighted mean of the {len(ev_means)} event means {', '.join('%+.2f' % x for x in ev_means)}; t crit {tcrit:.2f} on {len(ev_means) - 1} df; "
      f"a percentile bootstrap on 4 clusters is too narrow): {em:+.2f} [{em - tcrit * es / math.sqrt(len(ev_means)):+.2f},{em + tcrit * es / math.sqrt(len(ev_means)):+.2f}]")
bid_m = 100 * cw([r for r in A if r["side"] == "bid"], lambda r: r["hold"])
ask_m = 100 * cw([r for r in A if r["side"] == "ask"], lambda r: r["hold"])
print(f"    side-balanced (equal weight to the bid-fill mean {bid_m:+.2f} and the ask-fill mean {ask_m:+.2f}): {(bid_m + ask_m) / 2:+.2f}c; "
      f"net inventory of the kept fills: long YES {int(sum(r['q'] for r in A if r['side'] == 'bid'))} ctrcts, short YES {int(sum(r['q'] for r in A if r['side'] == 'ask'))} ctrcts "
      f"(net {int(sum(r['q'] for r in A if r['side'] == 'bid')) - int(sum(r['q'] for r in A if r['side'] == 'ask')):+d}); the pooled number is partly the day's drift on a net-short-YES book")
n, d = clusters(A, lambda r: r["run"], lambda r: r["hold"] - r["fee_taker"], lambda r: r["q"])
print(f"    taker-fee-net hold, run clusters: {fmtc(cboot(n, d, 503))}   (maker fee is {100 * cw(A, lambda r: r['fee_maker']):.2f}c: net maker = gross)")
n, d = clusters([r for r in A if r["imp1"] is not None], lambda r: r["run"], lambda r: r["imp1"], lambda r: r["q"])
print(f"    for reference, the next-frame-mid markout (rung present at the next frame; fills {sum(1 for r in A if r['imp1'] is not None)}): "
      f"{fmtc(cboot(n, d, 504))}")

print("\n  ladder calibration AT THE FILL, by side (contract-weighted): the mid at posting vs how often YES settled")
for sd in ("bid", "ask"):
    rr = [r for r in A if r["side"] == sd]
    if not rr:
        continue
    n, d = clusters(rr, lambda r: r["run"], lambda r: r["res"] - r["mid0"], lambda r: r["q"])
    print(f"    {sd} fills: fills {len(rr)} ctrcts {int(sum(r['q'] for r in rr))} runs {len({r['run'] for r in rr})} | mean mid0 {cw(rr, lambda r: r['mid0']):.3f} "
          f"| realised YES freq {cw(rr, lambda r: r['res']):.3f} | YES minus mid {fmtc(cboot(n, d, 600 if sd == 'bid' else 601), 100)}c "
          f"| mean fill price L {cw(rr, lambda r: r['L']):.3f}")

print("\n  per fill-run (variant A kept fills): event, strike, side, frames, ctrcts, mean L, mean mid0, YES=1, hold c/ctrct, implied c/ctrct")
runs = defaultdict(list)
for r in A:
    runs[r["run"]].append(r)
for key in sorted(runs, key=lambda k: (k[0], k[1], k[2], k[3])):
    rr = runs[key]
    print(f"    {key[0][2:]:<22}{key[1]:>8g} {key[2]:<4} frames {len(rr):>2} ctrcts {int(sum(r['q'] for r in rr)):>3} | L {cw(rr, lambda r: r['L']):.3f} "
          f"mid0 {cw(rr, lambda r: r['mid0']):.3f} | YES={int(rr[0]['res'])} | hold {100 * cw(rr, lambda r: r['hold']):+7.2f} | implied {100 * cw(rr, lambda r: r['imp0']):+6.2f}"
          f" | first fill {zt(rr[0]['ts'])}, {rr[0]['h']:.1f}h to close")

print("\n  variants B and C, pooled (run clusters)")
print(HDR)
for vn in ("B", "C"):
    print(stat_line(kept[vn], f"ALL variant {vn}", 700 + (10 if vn == "C" else 0)))


# ---- Part 2b: sensitivity, fills on rungs whose result is DERIVED (Brent and WTI two-sided brackets), not in settled.json
print("\nPART 2b (sensitivity, DERIVED results): the kept fills PLUS variant-A fills on Brent/WTI rungs that are not in settled.json but whose result follows by")
print("monotonicity from the settled bracket (Brent YES <= 88, NO >= 89; WTI YES <= 81.49, NO >= 81.99). This removes the 'only rungs next to the settle' selection for those two events.")
extra = []
for r in recsA:
    if r["mid"] in settled:
        continue
    ev = r["event"]
    if ev not in ev_settled:
        continue
    lo_, hi_ = derive_results(ev)
    if lo_ is None or hi_ is None:
        continue
    K = float(r["strike"])
    res_ = 1.0 if K <= lo_ + 1e-9 else (0.0 if K >= hi_ - 1e-9 else None)
    if res_ is None:
        continue
    pnl_fields(r, res_)
    extra.append(r)
both = A + extra
add_runs(both)
print(f"  derived-result fills: {len(extra)} fills, {int(sum(r['q'] for r in extra))} contracts, {len({r['run'] for r in extra})} runs, events {sorted({r['event'][2:] for r in extra})}, "
      f"distinct rungs {len({r['mid'] for r in extra})}")
print(HDR)
print(stat_line(extra, "derived-result fills only", 800))
print(stat_line([r for r in both if r["series"] in ("KXBRENTD", "KXWTI")], "Brent+WTI settled+derived", 810))
for i, sd in enumerate(["bid", "ask"]):
    print(stat_line([r for r in both if r["series"] in ("KXBRENTD", "KXWTI") and r["side"] == sd], f"Brent+WTI {sd}", 820 + 10 * i))
print(stat_line(A, "settled.json fills (again)", 100))

# ================================================================== PART 3: calibration
def perp_ok(q):
    if not q or not q.get("open") or q.get("bid") is None or q.get("ask") is None or q.get("ref") is None:
        return False
    mid = 0.5 * (q["bid"] + q["ask"])
    return (q["ask"] - q["bid"]) / mid < 0.006 and abs(mid - q["ref"]) / q["ref"] < 0.01


def perp_ref(k, ser):
    q = (frames[k].get("perps") or {}).get(PERP[ser])
    if not perp_ok(q):
        return None
    return q["ref"] / q["cs"]


def sigma_h(ser, ts):
    """trailing hourly RMS log return from candles COMPLETE at ts (start + 3600 <= ts), consecutive hours only."""
    c = candles[PERP[ser][2:]]
    done = [r for r in c if r[0] + 3600.0 <= ts]
    assert all(r[0] + 3600.0 <= ts for r in done)
    rets = []
    for a, b in zip(done[:-1], done[1:]):
        if abs(b[0] - a[0] - 3600.0) < 1.0 and a[4] > 0 and b[4] > 0:
            rets.append(math.log(b[4] / a[4]))
    rets = rets[-SIG_WINDOW:]
    if len(rets) < SIG_MIN:
        return None, len(rets), (done[-1][0] + 3600.0 if done else None)
    return math.sqrt(sum(x * x for x in rets) / len(rets)), len(rets), done[-1][0] + 3600.0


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
    """least squares of mid on Phi((c-K)/w); free centre c and width w>0 (copied from p8-basis-audit)."""
    K = np.array([r[0] for r in rungs])
    y = np.array([r[1] for r in rungs])
    span = max(K.max() - K.min(), 1e-9)
    k0 = 0.5 * (K.max() + K.min())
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
            r = least_squares(res, [cc, math.log(ww)], bounds=([K.min() - 5 * span, math.log(span * 1e-3)],
                                                               [K.max() + 5 * span, math.log(span * 20)]), x_scale=[span, 1.0])
        except Exception:
            continue
        if best is None or r.cost < best.cost - 1e-15:
            best = r
    if best is None:
        return None
    return float(best.x[0]), math.exp(best.x[1])


# ladder-fit offsets (centre - ref/cs), front event only, perp ok only, one record per series-frame
offsets = {s: [] for s in SERIES}        # (frame ts, c - ref/cs)
for k, f in enumerate(frames):
    for s in SERIES:
        ref = perp_ref(k, s)
        if ref is None:
            continue
        evs = defaultdict(list)
        for m in f["markets"]:
            if m.get("series") == s and not m.get("stale") and m.get("status") in (None, "active") and m.get("close") and m["close"] > f["ts"]:
                evs[m["event"]].append(m)
        cand = []
        for e, ms in evs.items():
            gr = good_rungs(ms, e)
            if len(gr) >= MIN_FIT_RUNGS:
                cand.append((ms[0]["close"], e, gr))
        if not cand:
            continue
        cand.sort()
        fit = fit_ladder(cand[0][2])
        if fit is not None:
            offsets[s].append((f["ts"], fit[0] - ref))
print("\n" + "=" * 140)
print("PART 3. CALIBRATION OF THE LADDER MID AT 12h / 6h / 3h / 1h BEFORE CLOSE")
print("ladder-fit offset records (front event, perp open and quality-gated, >= 5 two-sided rungs with mid 0.03-0.97 and spread <= 5c): "
      + "; ".join(f"{s} {len(offsets[s])}" for s in SERIES))
print("  median centre - ref/cs over ALL those records (hindsight summary only, NOT used by the causal offset): "
      + "; ".join(f"{s} {np.median([d for _, d in offsets[s]]):+.4f}" for s in SERIES if offsets[s]))


def offset_at(s, ts):
    ds = [d for t, d in offsets[s] if t < ts - 1e-9]       # strictly earlier frames
    if len(ds) < MIN_OFF:
        return None, len(ds)
    return float(np.median(ds)), len(ds)


def fair(F, K, sig, T):
    if sig is None or F is None or T is None:
        return None
    if T <= 0:
        p = 1.0 if F > K else 0.0
    else:
        z = (math.log(K / F) + 0.5 * sig * sig * T) / (sig * math.sqrt(T))
        p = 1.0 - float(norm.cdf(z))
    return min(max(p, FAIR_CLIP[0]), FAIR_CLIP[1])


def rung_frames(sample):
    """rows: one per (event, target horizon, rung) with a two-sided ladder mid. sample 'strict' = rungs in settled.json;
    'bracket' = every rung of events with a two-sided settled bracket (results derived by monotonicity; Brent and WTI)."""
    rows = []
    for e in sorted(ev_settled):
        ser = e.split("-")[0][2:]
        lo, hi = derive_results(e)
        if sample == "bracket" and (lo is None or hi is None):
            continue
        close = None
        for f in fmk:
            for m in f.values():
                if m["event"] == e:
                    close = m["close"]
                    break
            if close:
                break
        for h in TARGET_H:
            tgt = close - h * 3600.0
            k = min(range(len(frames)), key=lambda i: abs(ts_list[i] - tgt))
            if abs(ts_list[k] - tgt) > TARGET_TOL_H * 3600.0:
                continue
            ts = ts_list[k]
            ref = perp_ref(k, ser)
            sig, nret, last_end = sigma_h(ser, ts)
            if last_end is not None:
                assert last_end <= ts + 1e-9, "candle look-ahead"
            offv, noff = offset_at(ser, ts)
            T = (close - ts) / 3600.0
            T_print = None
            if ser == "KXWTI":
                p = datetime.fromtimestamp(ts, timezone.utc).replace(hour=WTI_PRINT_UTC_H, minute=WTI_PRINT_UTC_M, second=0, microsecond=0)
                T_print = max((p.timestamp() - ts) / 3600.0, 5.0 / 60.0)
            for mid_id, m in sorted(fmk[k].items()):
                if m["event"] != e or not m.get("strike") or m["strike"]["type"] != "greater" or m.get("stale"):
                    continue
                K = float(m["strike"]["floor"])
                if sample == "strict":
                    if mid_id not in settled:
                        continue
                    res = settled[mid_id]
                else:
                    res = 1.0 if K <= lo + 1e-9 else (0.0 if K >= hi - 1e-9 else None)
                    if res is None:
                        continue
                yb, ya = m.get("yb"), m.get("ya")
                two = yb is not None and ya is not None and ya >= yb
                mid = 0.5 * (yb + ya) if two else None
                onesided = None
                if two:
                    onesided = mid
                elif yb is not None:
                    onesided = yb
                elif ya is not None:
                    onesided = ya
                rows.append(dict(series=ser, event=e, mid_id=mid_id, K=K, h=h, ts=ts, T=T, mid=mid, onesided=onesided, two=two, res=res,
                                 ref=ref, sig=sig, nret=nret, off=offv, noff=noff, cl=(e, K),
                                 f_raw=fair(ref, K, sig, T) if ref is not None else None,
                                 f_off=fair(ref + offv, K, sig, T) if (ref is not None and offv is not None) else None,
                                 f_raw_p=fair(ref, K, sig, T_print) if (ref is not None and T_print is not None) else None,
                                 f_off_p=fair(ref + offv, K, sig, T_print) if (ref is not None and offv is not None and T_print is not None) else None))
    return rows


def brier(rows, key):
    return float(np.mean([(r[key] - r["res"]) ** 2 for r in rows])) if rows else float("nan")


def bin_table(rows, label):
    print(f"    {label}")
    print(f"      {'mid bin':<12}{'n':>4}{'clusters':>9}{'mean mid':>10}{'YES freq':>10}{'freq-mid (c)':>14}   YES/n")
    for lo, hi in BINS:
        rr = [r for r in rows if lo <= r["mid"] < hi]
        if not rr:
            print(f"      [{lo:.1f},{min(hi, 1.0):.1f}){'':<2}{0:>4}")
            continue
        yes = sum(1 for r in rr if r["res"] > 0.5)
        print(f"      [{lo:.1f},{min(hi, 1.0):.1f}){'':<2}{len(rr):>4}{len({r['cl'] for r in rr}):>9}{np.mean([r['mid'] for r in rr]):>10.3f}"
              f"{yes / len(rr):>10.3f}{100 * (yes / len(rr) - np.mean([r['mid'] for r in rr])):>+14.1f}   {yes}/{len(rr)}")


def decile_table(rows, label):
    print(f"    {label}")
    print(f"      {'mid decile':<12}{'n':>4}{'clusters':>9}{'mean mid':>10}{'YES freq':>10}{'freq-mid (c)':>14}   YES/n")
    for d in range(10):
        lo, hi = d / 10.0, (d + 1) / 10.0 + (1e-9 if d == 9 else 0)
        rr = [r for r in rows if lo <= r["mid"] < hi]
        if not rr:
            continue
        yes = sum(1 for r in rr if r["res"] > 0.5)
        mm = np.mean([r["mid"] for r in rr])
        print(f"      [{lo:.1f},{min(hi, 1.0):.1f}){'':<2}{len(rr):>4}{len({r['cl'] for r in rr}):>9}{mm:>10.3f}{yes / len(rr):>10.3f}{100 * (yes / len(rr) - mm):>+14.1f}   {yes}/{len(rr)}")


def brier_block(rows, label, seed):
    """Brier of ladder / 50% / perp raw / perp + causal offset, with like-for-like subsets and cluster CIs of the differences."""
    two = [r for r in rows if r["two"]]
    print(f"  {label}: rung-frames with a two-sided mid {len(two)} of {len(rows)}; clusters (event x rung) {len({r['cl'] for r in two})}; "
          f"events {len({r['event'] for r in two})}; distinct rungs {len({r['mid_id'] for r in two})}")
    subsets = [("all two-sided", two),
               ("perp fair available", [r for r in two if r["f_raw"] is not None]),
               ("perp fair + causal offset available", [r for r in two if r["f_off"] is not None])]
    for sname, rr in subsets:
        if not rr:
            print(f"    {sname}: n=0")
            continue
        print(f"    subset '{sname}': n {len(rr)}, clusters {len({r['cl'] for r in rr})}, events {len({r['event'] for r in rr})}")
        fc = [("ladder mid", "mid"), ("naive 0.50", None)]
        if sname != "all two-sided":
            fc.append(("perp fair, raw ref", "f_raw"))
        if sname.endswith("available") and "offset" in sname:
            fc.append(("perp fair + causal offset", "f_off"))
        base_sq = {}
        for nm, key in fc:
            sq = {id(r): ((0.5 if key is None else r[key]) - r["res"]) ** 2 for r in rr}
            base_sq[nm] = sq
            n_, d_ = clusters(rr, lambda r: r["cl"], lambda r: sq[id(r)], lambda r: 1.0)
            print(f"      Brier {nm:<28}{np.mean(list(sq.values())):.4f}   95% cluster CI {fmtc(cboot(n_, d_, seed), 1, 4)}")
            seed += 1
        for nm, _ in fc[1:]:
            n_, d_ = clusters(rr, lambda r: r["cl"], lambda r: base_sq["ladder mid"][id(r)] - base_sq[nm][id(r)], lambda r: 1.0)
            b = cboot(n_, d_, seed)
            seed += 1
            print(f"      ladder minus {nm:<28}{fmtc(b, 1, 4)}   (negative = ladder better)")


samples = {"strict": rung_frames("strict"), "bracket": rung_frames("bracket")}
for sname in ("strict", "bracket"):
    rows = samples[sname]
    print("\n" + "-" * 140)
    if sname == "strict":
        print(f"SAMPLE S1 (primary): rungs with a result in settled.json (Brent 4, copper 4, gold 2, WTI 4), one row per rung-frame at the frame nearest "
              f"close-{'/'.join(str(h) for h in TARGET_H)}h (within {TARGET_TOL_H * 60:.0f} min)")
    else:
        print("SAMPLE S2 (sensitivity, DERIVED results, not in settled.json): every rung of the two events with a two-sided settled bracket "
              "(Brent: YES <= 88, NO >= 89; WTI: YES <= 81.49, NO >= 81.99), result inferred by monotonicity of the 'above K' rules; gold and copper "
              "have only a YES anchor so their unresolved upper rungs are NOT included (that would select on outcome)")
    print(f"  rung-frames {len(rows)}; per horizon: " + ", ".join(f"{h}h {sum(1 for r in rows if r['h'] == h)}" for h in TARGET_H))
    fr = sorted({(r["event"], r["h"], r["ts"], r["T"], r["ref"], r["sig"], r["nret"], r["off"], r["noff"]) for r in rows}, key=lambda x: (x[0], -x[1]))
    print("  frames used: event, h, frame, hours to close, perp ref/cs (None = perp not ok/closed), hourly sigma [%] (n returns), causal offset (n earlier fits)")
    for e, h, ts, T, ref, sig, nret, off, noff in fr:
        print(f"    {e[2:]:<22}{h:>3}h {zt(ts)} T {T:5.2f}h ref {('%.4f' % ref) if ref is not None else 'None':>10} sigma "
              f"{('%.4f%%' % (100 * sig)) if sig else 'None':>9} ({nret}) offset {('%+.4f' % off) if off is not None else 'None':>9} (n {noff})")
    print("\n  Reliability (five mid bins; pooled over the four horizons, rows repeat the same rung at different horizons, so clusters < n):")
    two = [r for r in rows if r["two"]]
    bin_table(two, "pooled, all horizons")
    if sname == "bracket":
        decile_table(two, "pooled, deciles")
    for h in TARGET_H:
        bin_table([r for r in two if r["h"] == h], f"{h}h before close")
    print("\n  Brier scores (lower is better); fair clipped to [0.01, 0.99]; differences are rung-frame means; CI = cluster bootstrap by event x rung:")
    brier_block(rows, "pooled, all horizons", 900 if sname == "strict" else 950)
    for h in TARGET_H:
        rr = [r for r in rows if r["h"] == h and r["two"]]
        pf = [r for r in rr if r["f_raw"] is not None]
        of = [r for r in rr if r["f_off"] is not None]
        print(f"  {h}h: n {len(rr)} | ladder {brier(rr, 'mid'):.4f} | naive 0.50 {np.mean([(0.5 - r['res']) ** 2 for r in rr]) if rr else float('nan'):.4f}"
              f" | perp-available n {len(pf)}: ladder {brier(pf, 'mid'):.4f} perp raw {brier(pf, 'f_raw'):.4f}"
              f" | offset-available n {len(of)}: ladder {brier(of, 'mid'):.4f} perp raw {brier(of, 'f_raw'):.4f} perp+offset {brier(of, 'f_off'):.4f}")
    wt = [r for r in two if r["series"] == "KXWTI" and r["f_raw_p"] is not None]
    if wt:
        print(f"  WTI sensitivity (the market's close field is 23:30Z but the ICE settle print is ASSUMED 19:30Z, see p8-basis-audit; T = hours to 19:30Z "
              f"floored at 5 min): n {len(wt)}: ladder {brier(wt, 'mid'):.4f} | perp raw T-to-close {brier(wt, 'f_raw'):.4f} vs T-to-print {brier(wt, 'f_raw_p'):.4f}")
    print("  per-series pooled Brier (two-sided rows, perp-available subset):")
    for s in ("KXBRENTD", "KXWTI", "KXGOLDD", "KXCOPPERD"):
        rr = [r for r in two if r["series"] == s and r["f_raw"] is not None]
        of = [r for r in rr if r["f_off"] is not None]
        if rr:
            print(f"    {s:<10} n {len(rr)} rungs {len({r['mid_id'] for r in rr})}: ladder {brier(rr, 'mid'):.4f} perp raw {brier(rr, 'f_raw'):.4f} | "
                  f"offset-available n {len(of)}: ladder {brier(of, 'mid') if of else float('nan'):.4f} perp raw {brier(of, 'f_raw') if of else float('nan'):.4f} "
                  f"perp+off {brier(of, 'f_off') if of else float('nan'):.4f}")
    if sname == "strict":
        print("  mean of (ladder mid - perp fair raw) by series [perp-available rows]: " + "; ".join(
            f"{s} {np.mean([r['mid'] - r['f_raw'] for r in two if r['series'] == s and r['f_raw'] is not None]):+.3f}"
            for s in ("KXBRENTD", "KXWTI", "KXGOLDD", "KXCOPPERD") if any(r['series'] == s and r['f_raw'] is not None for r in two)))


def pb_tail(ps, obs):
    """Poisson-binomial: probability of a count at least as far from the mean as observed, on the side of the observation
    (P(X <= obs) if obs <= mean else P(X >= obs)), assuming independent rungs (optimistic: same-event outcomes are strongly dependent)."""
    dist = np.zeros(len(ps) + 1)
    dist[0] = 1.0
    for p_ in ps:
        dist[1:] = dist[1:] * (1 - p_) + dist[:-1] * p_
        dist[0] *= (1 - p_)
    mean = float(sum(ps))
    return float(dist[: obs + 1].sum()) if obs <= mean else float(dist[obs:].sum())


# ================================================================== PART 4: longshots
print("\n" + "=" * 140)
print("PART 4. LONGSHOT CHECK: rungs with mid <= 0.10 or >= 0.90 at 3h and 1h before close (two-sided mid)")
print("  freq - mid is in cents; CI = cluster bootstrap by event x rung (degenerate when every outcome in the cell agrees: shown as the range of the "
      "resamples); YES/n = raw counts. A calibrated ladder has freq = mean mid.")
for sname, label in (("strict", "S1 settled.json rungs"), ("bracket", "S2 derived Brent+WTI full ladders")):
    rows = [r for r in samples[sname] if r["two"]]
    print(f"\n  {label}")
    print(f"    {'cell':<26}{'n':>4}{'clusters':>9}{'mean mid':>10}{'YES freq':>10}{'freq-mid (c) [95% CI]':>34}   YES/n  expected YES  tail P (indep.)")
    seed = 1200 if sname == "strict" else 1300
    for side, test in (("mid <= 0.10", lambda r: r["mid"] <= 0.10 + 1e-9), ("mid >= 0.90", lambda r: r["mid"] >= 0.90 - 1e-9)):
        for hl, hs in (("3h", (3,)), ("1h", (1,)), ("3h+1h", (3, 1))):
            rr = [r for r in rows if r["h"] in hs and test(r)]
            if not rr:
                print(f"    {side + ' ' + hl:<26}{0:>4}")
                continue
            n_, d_ = clusters(rr, lambda r: r["cl"], lambda r: r["res"] - r["mid"], lambda r: 1.0)
            b = cboot(n_, d_, seed)
            seed += 1
            yes = sum(1 for r in rr if r["res"] > 0.5)
            print(f"    {side + ' ' + hl:<26}{len(rr):>4}{len({r['cl'] for r in rr}):>9}{np.mean([r['mid'] for r in rr]):>10.3f}{yes / len(rr):>10.3f}"
                  f"{fmtc(b):>34}   {yes}/{len(rr)}  {sum(r['mid'] for r in rr):>10.2f}  {pb_tail([r['mid'] for r in rr], yes):>10.3f}")
    # one-sided-quote variant (approximation: price = mid if two-sided, else the only quote)
    allrows = samples[sname]
    print("    one-sided-quote variant (price = mid if two-sided, else the only quote present; for a bid-only rung the true price is >= that bid, for an "
          "ask-only rung <= that ask, so this is a bound, not a mid):")
    for side, test in (("price <= 0.10", lambda r: r["onesided"] is not None and r["onesided"] <= 0.10 + 1e-9),
                       ("price >= 0.90", lambda r: r["onesided"] is not None and r["onesided"] >= 0.90 - 1e-9)):
        for hl, hs in (("3h+1h", (3, 1)),):
            rr = [r for r in allrows if r["h"] in hs and test(r)]
            if not rr:
                print(f"    {side + ' ' + hl:<26}{0:>4}")
                continue
            n_, d_ = clusters(rr, lambda r: r["cl"], lambda r: r["res"] - r["onesided"], lambda r: 1.0)
            b = cboot(n_, d_, seed)
            seed += 1
            yes = sum(1 for r in rr if r["res"] > 0.5)
            print(f"    {side + ' ' + hl:<26}{len(rr):>4}{len({r['cl'] for r in rr}):>9}{np.mean([r['onesided'] for r in rr]):>10.3f}{yes / len(rr):>10.3f}"
                  f"{fmtc(b):>34}   {yes}/{len(rr)}  {sum(r['onesided'] for r in rr):>10.2f}  {pb_tail([r['onesided'] for r in rr], yes):>10.3f}")

print("\n" + "=" * 140)
print("SCOPE: every number above is from ONE settlement day (2026-12-21) and "
      f"{len(ev_settled)} settled six-series events ({', '.join(sorted(e[2:] for e in ev_settled))}); silver and natgas have no settled rung. "
      "Intervals are wide and several cells have one cluster. Nothing here is an edge claim.")
print(f"bootstrap draws {DRAWS}; seeds fixed; hypothetical size {QTY}; print fraction {PRINT_FRACTION}; run gap {RUN_GAP} frames; "
      f"offset needs >= {MIN_OFF} earlier fits; sigma window {SIG_WINDOW} hourly returns (min {SIG_MIN}); fair clip {FAIR_CLIP}")
