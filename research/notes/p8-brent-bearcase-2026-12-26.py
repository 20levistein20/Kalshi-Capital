#!/usr/bin/env python3
"""P8 bear-case review of the KXBRENTD cell: buy NO on rungs whose YES mid is 10-25c, newest hourly candle quote
0.5-1.5 h before the close (claim: YES hit 3% vs a 15.6c mid, +10.4c net a contract, t 2.95, 29 close days, one loss).

Read-only on data/ and engine/ (through engine.panel and engine.fees); writes nothing; no network; the only random numbers are a seeded simulation that checks the width estimator (2b).
Run from anywhere:   python3 -I research/notes/p8-brent-bearcase-2026-12-26.py
The cell is re-implemented here (not imported) and cross-checked event by event against scripts/cell.py at the end of
section 0.  Money is cents per contract net of the taker entry fee on a 100 lot, held to settlement.
Sections: 0 reproduction, 1 timestamps and DST, 2 rungs / centre / width / basis, 3 concentration and exact bounds,
4 other series, 5 recorded engine frames, 6 forward-test sizing.
"""
import calendar
import collections
import math
import os
import statistics
import sys
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(1, os.path.join(ROOT, "scripts"))

import json                                                      # noqa: E402
import numpy as np                                               # noqa: E402
from scipy import stats as sps                                   # noqa: E402
from scipy.optimize import least_squares                         # noqa: E402

from engine import panel                                         # noqa: E402
from engine.fees import kalshi_fee                               # noqa: E402

DATA = os.path.join(ROOT, "data")
ET = ZoneInfo("America/New_York")
UTC = timezone.utc
LOT = 100
BRENT = "KXBRENTD"
SERIES = ["KXBRENTD", "KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXNATGASD", "KXWTI"]
BAND = (10.0, 25.0)


# ------------------------------------------------------------------------------------------------ helpers
def H(title):
    print("\n" + "=" * 118 + "\n" + title + "\n" + "=" * 118)


def utc(ts, f="%m-%d %H:%M"):
    return time.strftime(f, time.gmtime(ts))


def et(ts):
    return datetime.fromtimestamp(ts, UTC).astimezone(ET)


def fee_c(px, mult):
    return kalshi_fee(px, LOT, mult if mult is not None else 1.0) / LOT


def fmt(x, f="{:+.2f}", na="n/a"):
    return na if x is None or (isinstance(x, float) and math.isnan(x)) else f.format(x)


def summ(vals):
    """n, mean, sd, t (None under 3 values or zero spread), count below zero, worst."""
    n = len(vals)
    if not n:
        return dict(n=0, mean=None, sd=None, t=None, lost=0, worst=None)
    m = statistics.fmean(vals)
    sd = statistics.stdev(vals) if n > 1 else None
    t = m / (sd / math.sqrt(n)) if n >= 3 and sd else None
    return dict(n=n, mean=m, sd=sd, t=t, lost=sum(1 for v in vals if v < 0), worst=min(vals))


def row_of(label, s, extra=""):
    tt = "n/m" if (s["n"] and s["lost"] == 0) else fmt(s["t"], "{:.2f}")      # a t on a sample with no loss says nothing
    return (f"  {label:<34} n={s['n']:>3}  mean={fmt(s['mean']):>8}c  t={tt:>6}  "
            f"losing={s['lost']:>2}  worst={fmt(s['worst'], '{:+.1f}'):>7}c {extra}")


def cp_upper(k, n, alpha):
    """Clopper-Pearson upper bound of a binomial proportion, k of n, tail probability alpha."""
    return 1.0 if k >= n else float(sps.beta.ppf(1 - alpha, k + 1, n - k))


def pb_cdf(ps, k):
    """P(sum of independent Bernoulli(p_i) <= k), exact (dynamic programme)."""
    dist = [1.0]
    for p in ps:
        new = [0.0] * (len(dist) + 1)
        for j, v in enumerate(dist):
            new[j] += v * (1 - p)
            new[j + 1] += v * p
        dist = new
    return sum(dist[:k + 1])


# ------------------------------------------------------------------------------------------------ data
RES = {}
for _mid, _v in (panel.outcomes(DATA) or {}).items():
    if isinstance(_v, (list, tuple)) and _v and _v[0] in (0.0, 1.0):
        RES[_mid] = float(_v[0])
PRINTS = panel.prints(DATA)
HM = panel.history_markets(DATA)
RECORDED = list(panel.frames(DATA))

# OBS[(series, event)] = {"close", "open", "frames": {ts: [row...]}} from the hourly candle frames (rows = two-sided
# `greater` rungs with a binary result, exactly the filter scripts/cell.py applies)
OBS = {}
for fr in panel.history_frames(DATA):
    if not fr.get("ok", True) or fr.get("ts") is None:
        continue
    ts = fr["ts"]
    for m in fr.get("markets") or []:
        s = m.get("series")
        if s not in SERIES:
            continue
        close = m.get("close")
        if not close or close <= ts or (m.get("strike") or {}).get("type") != "greater":
            continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
            continue
        pay = RES.get(m.get("id"))
        if pay is None:
            continue
        f = m.get("fee") or []
        mult = f[1] if len(f) > 1 and f[1] is not None else 1.0
        o = OBS.setdefault((s, m.get("event")), {"close": close, "frames": {}})
        o["frames"].setdefault(ts, []).append(
            {"id": m["id"], "K": m["strike"]["floor"], "yb": yb, "ya": ya, "pay": pay, "mult": mult,
             "volh": m.get("volh"), "oi": m.get("oi"), "last": m.get("last")})


def pick(series, lo, hi):
    """{event: (ts, rows, close)}: the newest frame whose hours to the close lie in [lo, hi]."""
    out = {}
    for (s, ev), o in OBS.items():
        if s != series:
            continue
        best = None
        for ts in o["frames"]:
            h = (o["close"] - ts) / 3600.0
            if lo - 1e-9 <= h <= hi + 1e-9 and (best is None or ts > best):
                best = ts
        if best is not None:
            out[ev] = (best, o["frames"][best], o["close"])
    return out


def score(r, side):
    """(net cents, price paid) of buying `side` on one rung."""
    if side == "no":
        px, win = 1.0 - r["yb"], 1.0 - r["pay"]
    else:
        px, win = r["ya"], r["pay"]
    return (win - px - fee_c(px, r["mult"])) * 100.0, px


def cell_events(picked, band=BAND, side="no", max_spread=5.0, mirror=False):
    """Per-event cell results; with `mirror` the band is reflected through 50c and the side flipped."""
    lo, hi = band
    sd = side if not mirror else ("yes" if side == "no" else "no")
    out = []
    for ev, (ts, rows, close) in picked.items():
        nets, mids, hits, pxs, rungs = [], [], [], [], []
        for r in rows:
            if round((r["ya"] - r["yb"]) * 100.0, 6) > max_spread + 1e-9:
                continue
            mid = (r["yb"] + r["ya"]) * 50.0
            key = 100.0 - mid if mirror else mid
            if not lo - 1e-9 <= key < hi - 1e-9:
                continue
            n, px = score(r, sd)
            nets.append(n)
            mids.append(mid)
            hits.append(r["pay"])
            pxs.append(px)
            rungs.append(r)
        if nets:
            out.append({"event": ev, "close": close, "ts": ts, "day": utc(close, "%Y-%m-%d"), "net": statistics.fmean(nets),
                        "nets": nets, "mids": mids, "hits": hits, "px": pxs, "rungs": rungs, "mid": statistics.fmean(mids),
                        "hit": statistics.fmean(hits)})
    return sorted(out, key=lambda e: e["close"])


def by_day(events):
    d = {}
    for e in events:
        d.setdefault(e["day"], []).append(e["net"])
    return [(k, statistics.fmean(v)) for k, v in sorted(d.items())]


def pool(events):
    return summ([v for _, v in by_day(events)])


def fit_normal(rows, maxsp=5.0, mid_lo=0.0, mid_hi=1.0, min_pts=3):
    """Least-squares fit of P(YES at K) = 1 - Phi((K - mu) / sigma) to the YES mids of one frame's rungs."""
    pts = [(r["K"], (r["yb"] + r["ya"]) / 2.0) for r in rows
           if (r["ya"] - r["yb"]) * 100.0 <= maxsp + 1e-9 and mid_lo < (r["yb"] + r["ya"]) / 2.0 < mid_hi]
    if len(pts) < min_pts:
        return None
    K = np.array([p[0] for p in pts])
    y = np.array([p[1] for p in pts])
    ks = sorted(set(K.tolist()))
    sp = float(np.median(np.diff(ks))) if len(ks) > 1 else 1.0
    k0 = K[int(np.argmin(np.abs(y - 0.5)))]
    best = None
    for mu0 in (k0 - sp / 2, k0, k0 + sp / 2):
        f = least_squares(lambda p: 1 - sps.norm.cdf((K - p[0]) / abs(p[1])) - y, [mu0, sp])
        if best is None or f.cost < best.cost:
            best = f
    return float(best.x[0]), float(abs(best.x[1]))


# ================================================================================================ 0 reproduction
H("0. REPRODUCTION (own code) of the claim, and a cross-check against scripts/cell.py")
BR = pick(BRENT, 0.5, 1.5)
BR_EV = cell_events(BR)
BR_MIR = cell_events(BR, mirror=True)
WTI_EV = cell_events(pick("KXWTI", 0.5, 1.5))
s_cell = pool(BR_EV)
n_r = sum(len(e["nets"]) for e in BR_EV)
print(f"Brent events with a frame 0.5-1.5 h before the close: {len(BR)} (of {len(set(ev for (s, ev) in OBS if s == BRENT))} "
      f"events with any two-sided candle quote and result)")
print(f"cell NO 10-25c: {len(BR_EV)} events / {len(set(e['day'] for e in BR_EV))} close days / {n_r} rungs; mean mid "
      f"{statistics.fmean(e['mid'] for e in BR_EV):.1f}c; YES hit {sum(sum(e['hits']) for e in BR_EV) / n_r:.3f} per rung "
      f"({int(sum(sum(e['hits']) for e in BR_EV))} of {n_r} rungs)")
print(row_of("Brent cell (by close day)", s_cell))
print(row_of("Brent mirror (YES 75-90c)", pool(BR_MIR)))
print(row_of("WTI placebo (window 0.5-1.5h)", pool(WTI_EV)))
d_cell = [v for _, v in by_day(BR_EV)]
k = len(d_cell) // 2
print(f"  halves: first {statistics.fmean(d_cell[:k]):+.2f}c ({k} days) / second {statistics.fmean(d_cell[k:]):+.2f}c ({len(d_cell) - k} days)")
try:
    import cell as _cell                                         # scripts/cell.py, read-only reuse for the cross-check only
    _res = _cell.binary(panel.outcomes(DATA))
    _hist = _cell.collect(panel.history_frames(DATA), _res, SERIES, {"main": (0.5, 1.5)})["main"]
    worst = 0.0
    cnt = 0
    for s in SERIES:
        mine = {e["event"]: e["net"] for e in cell_events(pick(s, 0.5, 1.5))}
        theirs = {e["event"]: e["net"] for e in _cell.events_of({k2: v for k2, v in _hist.items() if k2[0] == s}, BAND, "no", 5.0)}
        assert set(mine) == set(theirs), (s, set(mine) ^ set(theirs))
        for ev in mine:
            worst = max(worst, abs(mine[ev] - theirs[ev]))
            cnt += 1
    print(f"  cross-check vs scripts/cell.py (events_of, all 6 series, {cnt} cell events): identical event sets, "
          f"max |net difference| {worst:.2e}c")
except Exception as exc:                                         # keep the review going; say so
    print(f"  cross-check vs scripts/cell.py FAILED: {exc!r}")

# ================================================================================================ 1 timestamps
H("1. TIMESTAMP ALIGNMENT, DAYLIGHT SAVING, HOLIDAYS")
brent_mk = {k: v for k, v in HM.items() if v["m"].get("series") == BRENT}
brent_ev = {}
for k, v in brent_mk.items():
    brent_ev.setdefault(v["m"]["event"], []).append(v)
print(f"history: {len(brent_mk)} KXBRENTD markets in {len(brent_ev)} events; engine-recorded events are added in section 5")
# 1a close time of day
cl_et = collections.Counter()
for ev, ms in brent_ev.items():
    c = ms[0]["m"]["close"]
    cl_et[(et(c).strftime("%H:%M %Z"), utc(c, "%H:%MZ"))] += 1
print("close time of all history events (ET clock, UTC clock): " + "; ".join(f"{a} / {b}: {n} events" for (a, b), n in sorted(cl_et.items())))
dst = None
for d in range(1, 15):
    t0 = calendar.timegm((2026, 11, d, 12, 0, 0))
    if et(t0).utcoffset() != et(t0 - 86400).utcoffset():
        dst = f"2026-11-{d:02d}"
print(f"US daylight saving ended (zoneinfo): {dst} -> close moves from 21:00Z (EDT) to 22:00Z (EST); the 5 PM ET wall clock is constant")
# 1b the stamp convention: last candle stamp vs close, first vs open (candle files)
import glob                                                      # noqa: E402
cand = {}
for p in sorted(glob.glob(os.path.join(DATA, "meta", "panel", "history", "candles", "*.jsonl"))):
    with open(p, encoding="utf-8") as fh:
        for ln in fh:
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if r.get("id") in brent_mk:
                cand[r["id"]] = r.get("c") or []
last_off = collections.Counter(round((max(x[0] for x in c) - brent_mk[i]["m"]["close"]) / 3600.0, 2) for i, c in cand.items() if c)
first_off = collections.Counter(round((min(x[0] for x in c) - brent_mk[i]["m"]["open"]) / 3600.0, 2) for i, c in cand.items() if c)
print(f"Brent markets with candles: {len(cand)} of {len(brent_mk)}")
print(f"  last candle stamp minus market close (hours), count: {last_off.most_common(5)}")
print(f"  first candle stamp minus market open (hours), count: {first_off.most_common(5)}")
at_close = [x for i, c in cand.items() for x in c if abs(x[0] - brent_mk[i]["m"]["close"]) < 1]
two = [x for x in at_close if x[1] is not None and x[2] is not None]
print(f"  candle stamped AT the close: {len(at_close)} markets, two-sided {len(two)}, with mid in 10-90c "
      f"{sum(1 for x in two if 0.1 <= (x[1] + x[2]) / 2 <= 0.9)}  -> the stamp is the END of the hour (that candle is the settled book)")
# perp candle stamp convention against the engine's recorded perp ref
pc = json.load(open(os.path.join(DATA, "cache", "perp_candles.json"), encoding="utf-8"))["candles"]
PB = {int(r[0]): r for r in pc["KXBRENTFUTURE"]}
tst = {"end": [], "start": []}
for fr in RECORDED:
    p = (fr.get("perps") or {}).get("P:KXBRENTFUTURE")
    if not p or p.get("ref") is None or 150 < fr["ts"] % 3600 < 3450:
        continue
    hb = round(fr["ts"] / 3600) * 3600
    if hb in PB:
        tst["end"].append(abs(p["ref"] - PB[hb][4]) / 0.01)
    if hb - 3600 in PB:
        tst["start"].append(abs(p["ref"] - PB[hb - 3600][4]) / 0.01)
print(f"  perp candle stamp test (recorded perp ref within 2.5 min of an hour mark vs candle close): "
      f"stamp=END mean |diff| ${statistics.fmean(tst['end']):.3f} (n={len(tst['end'])}); stamp=START ${statistics.fmean(tst['start']):.3f} "
      f"(n={len(tst['start'])})  -> perp stamps are END too; candle columns are [ts, open, high, low, close, vol]")
# 1c outcome vs print consistency
bad = tot = 0
for ev, ms in brent_ev.items():
    for v in ms:
        if v.get("res") is None or v.get("v") is None:
            continue
        tot += 1
        bad += int((v["m"]["strike"]["floor"] < v["v"]) != (v["res"] == 1.0))
print(f"  result vs print: yes payout == (print > strike) on {tot - bad} of {tot} Brent rungs ({bad} mismatches)")
# 1d the sample frames in the claim
hs = [(c - ts) / 3600.0 for (ts, rows, c) in BR.values()]
print(f"  frame offsets of ALL {len(BR)} Brent events with a frame in the window: min {min(hs):.3f} h, max {max(hs):.3f} h "
      f"(every frame is the candle stamped close-1h = the 4:00 PM ET book); cell events: "
      f"{sorted(set(round((e['close'] - e['ts']) / 3600.0, 3) for e in BR_EV))}")
print("  examples: " + "; ".join(f"{e['event'][-10:]}: close {utc(e['close'])}Z = {et(e['close']).strftime('%H:%M %Z')}, frame {utc(e['ts'])}Z = {et(e['ts']).strftime('%H:%M %Z')}" for e in (BR_EV[0], BR_EV[-1])))
print("\n  cell events, by daylight-saving regime (all frames are 16:00 local, closes 17:00 local):")
regs = {"EDT (close 21:00Z, before 2026-11-01)": [e for e in BR_EV if et(e["close"]).utcoffset().total_seconds() == -4 * 3600],
        "EST (close 22:00Z, from 2026-11-02)": [e for e in BR_EV if et(e["close"]).utcoffset().total_seconds() == -5 * 3600]}
assert all(et(e["close"]).hour == 17 and et(e["ts"]).hour == 16 and et(e["close"]).minute == 0 for e in BR_EV)
for name, evs in regs.items():
    st = summ([e["net"] for e in evs])
    hit = sum(sum(e["hits"]) for e in evs)
    print(row_of(name, st, f" YES hits {int(hit)}/{sum(len(e['hits']) for e in evs)}  mean mid {statistics.fmean(e['mid'] for e in evs):.1f}c"))
print(f"  (the losing event(s): {[utc(e['close'], '%Y-%m-%d') for e in BR_EV if e['net'] < 0]}; EDT half losses {sum(1 for e in regs['EDT (close 21:00Z, before 2026-11-01)'] if e['net'] < 0)}, EST half losses {sum(1 for e in regs['EST (close 22:00Z, from 2026-11-02)'] if e['net'] < 0)})")
# 1e weekdays, holidays, half sessions
import datetime as _dt                                          # noqa: E402
hol = {"2026-09-07": "Labor Day", "2026-10-12": "Columbus Day (CME open, banks shut)", "2026-11-11": "Veterans Day",
       "2026-11-26": "Thanksgiving", "2026-11-27": "day after Thanksgiving (early close)", "2026-12-24": "Christmas Eve (early close)",
       "2026-12-25": "Christmas"}
ev_days = sorted(set(utc(v[0]["m"]["close"], "%Y-%m-%d") for v in brent_ev.values()))
rec_days = sorted(set(utc(m["close"], "%Y-%m-%d") for fr in RECORDED for m in fr["markets"] if m.get("series") == BRENT))
wd_cnt = collections.Counter(_dt.date.fromisoformat(d).strftime("%a") for d in ev_days + rec_days)
print(f"\n  weekday of the Brent daily events (history + recorded): {dict(wd_cnt)}  -> the daily ladder is listed Mon-Thu only (no Friday event)")
have = set(ev_days) | set(rec_days)
d0, d1 = _dt.date.fromisoformat(min(ev_days)), _dt.date.fromisoformat(max(rec_days))
miss = [(d0 + _dt.timedelta(i)).isoformat() for i in range((d1 - d0).days + 1)
        if (d0 + _dt.timedelta(i)).weekday() < 4 and (d0 + _dt.timedelta(i)).isoformat() not in have]
print(f"  Mon-Thu days {d0}..{d1} without a Brent daily event: {len(miss)}: " + ", ".join(f"{d} ({hol.get(d, 'no holiday listed')})" for d in miss))
cell_days = set(e["day"] for e in BR_EV)
print(f"  cell days on a listed holiday / early-close day: {sorted(d for d in cell_days if d in hol) or 'none'}")
print("  half-session check on the recorded days (close time ET of every event in the six series that closes on 2026-12-24 UTC):")
for s_ in SERIES:
    cl = sorted(set(m["close"] for fr in RECORDED for m in fr["markets"] if m.get("series") == s_ and utc(m["close"], "%Y-%m-%d") == "2026-12-24"))
    print(f"     {s_:<10} " + (", ".join(et(c).strftime("%H:%M %Z") for c in cl) or "no event closing that day in the recorded frames"))
no_c = sorted(e for e, ms in brent_ev.items() if (BRENT, e) not in OBS)
print(f"  history events with no usable candle quote or result (in no cell): {len(no_c)}, closes {utc(brent_ev[no_c[0]][0]['m']['close'], '%Y-%m-%d')} .. {utc(brent_ev[no_c[-1]][0]['m']['close'], '%Y-%m-%d')} "
      f"(candle history starts 2026-09-18)")
# trading activity behind the sample quotes
vh = [r.get("volh") for e in BR_EV for r in e["rungs"]]
oi = [r.get("oi") for e in BR_EV for r in e["rungs"]]
print(f"  activity at the cell rungs in the sampled hour (candle volume of the 15:00-16:00 ET hour): rungs with no trade {sum(1 for v in vh if not v)}/{len(vh)}, "
      f"median contracts traded {statistics.median([v or 0 for v in vh]):.0f}; open interest median {statistics.median([o or 0 for o in oi]):.0f}, "
      f"min {min(o or 0 for o in oi):.0f}  (quote sizes are unknown in candles)")

# ================================================================================================ 2 rungs
H("2. THE RUNGS: strikes vs print and perp, fitted ladder centre and width, basis, roll")
FIT = {}
for ev, (ts, rows, close) in BR.items():
    f = fit_normal(rows)
    if f and ev in PRINTS:
        FIT[ev] = {"mu": f[0], "sig": f[1], "print": PRINTS[ev]["v"], "close": close, "ts": ts, "n": len([r for r in rows if (r["ya"] - r["yb"]) * 100 <= 5 + 1e-9])}
        FIT[ev]["d"] = FIT[ev]["print"] - f[0]
        FIT[ev]["z"] = FIT[ev]["d"] / f[1]
PERP = {int(r[0]): r[4] / 0.01 for r in pc["KXBRENTFUTURE"]}      # $/bbl (perp price / contract size 0.01), stamp = END of hour
print(f"perp candles (KXBRENTFUTURE, BRENT1M index perp) exist only from {utc(min(PERP), '%Y-%m-%d %H:%MZ')} to {utc(max(PERP), '%Y-%m-%d %H:%MZ')}: "
      f"events before that have NO perp reference at the sample time")
rows_out = []
for e in BR_EV:
    for r in e["rungs"]:
        pv = PRINTS[e["event"]]["v"]
        f = FIT.get(e["event"])
        pp = PERP.get(int(e["ts"]))
        rows_out.append((e, r, pv, f, pp))
print(f"\ncell rungs: {len(rows_out)} in {len(BR_EV)} events; distinct strike values {len(set(r['K'] for _, r, _, _, _ in rows_out))}; "
      f"distinct (event, strike) {len(set((e['event'], r['K']) for e, r, _, _, _ in rows_out))}")
print(f"{'event':<10} {'K':>7} {'yb':>5} {'ya':>5} {'mid':>5} {'print':>8} {'K-print':>8} {'YES':>3} {'mu_hat':>8} {'sig_hat':>7} {'(K-mu)/sig':>10} {'perp@-1h':>9} {'K-perp':>7} {'net':>7}")
for e, r, pv, f, pp in rows_out:
    n_, _ = score(r, "no")
    print(f"{e['event'][-10:]:<10} {r['K']:>7.2f} {r['yb']:>5.2f} {r['ya']:>5.2f} {(r['yb'] + r['ya']) * 50:>5.1f} {pv:>8.2f} {r['K'] - pv:>+8.2f} {int(r['pay']):>3} "
          f"{(f['mu'] if f else float('nan')):>8.2f} {(f['sig'] if f else float('nan')):>7.3f} {((r['K'] - f['mu']) / f['sig'] if f else float('nan')):>10.2f} "
          f"{(pp if pp else float('nan')):>9.2f} {((r['K'] - pp) if pp else float('nan')):>+7.2f} {n_:>+7.1f}")
kp = [r["K"] - pv for _, r, pv, _, _ in rows_out]
print(f"\nK - print over the {len(kp)} cell rungs: mean {statistics.fmean(kp):+.3f} $, median {statistics.median(kp):+.3f}, min {min(kp):+.2f}, max {max(kp):+.2f}; "
      f"rungs whose strike is within $0.50 of the print: {sum(1 for x in kp if abs(x) <= 0.5)}; above the print (strike > print): {sum(1 for x in kp if x > 0)}")
kz = [(r["K"] - f["mu"]) / f["sig"] for _, r, _, f, _ in rows_out if f]
print(f"(K - fitted centre)/fitted sigma over cell rungs: mean {statistics.fmean(kz):.2f}, min {min(kz):.2f}, max {max(kz):.2f} "
      f"(a 10-25c mid on a normal ladder sits 0.67-1.28 sigma above the centre, so the cell is the first rung or two above the money)")
kperp = [(e["event"], r["K"] - pp) for e, r, _, _, pp in rows_out if pp]
print(f"K - perp ref at the sample time: available for {len(kperp)} cell rungs only ({', '.join(x[0][-6:] + f' {x[1]:+.2f}' for x in kperp)})")

# 2b ladder centre / width
print("\n2b. Fitted ladder (normal CDF fitted to the YES mids of the rungs of ONE event at the SAME frame, rungs with spread <= 5c, >= 3 rungs)")
print(f"    events with a fit: {len(FIT)}; cell events with a fit: {sum(1 for e in BR_EV if e['event'] in FIT)}")


def centre_row(label, evs):
    d = [FIT[e]["d"] for e in evs]
    z = [FIT[e]["z"] for e in evs]
    sg = [FIT[e]["sig"] for e in evs]
    if len(d) < 3:
        return f"  {label:<36} n={len(d)}"
    n = len(z)
    chi = sum(x * x for x in z)
    lo = math.sqrt(sum(x * x for x in z) / sps.chi2.ppf(0.975, n))
    hi = math.sqrt(sum(x * x for x in z) / sps.chi2.ppf(0.025, n))
    return (f"  {label:<36} n={n:>2}  mean(print-mu) {statistics.fmean(d):+.3f} $ (t {statistics.fmean(d) / (statistics.stdev(d) / math.sqrt(n)):+.2f}, sd {statistics.stdev(d):.3f})  "
            f"mean sigma_hat {statistics.fmean(sg):.3f}  mean z {statistics.fmean(z):+.2f} (t {statistics.fmean(z) / (statistics.stdev(z) / math.sqrt(n)):+.2f})  "
            f"rms z {math.sqrt(chi / n):.2f} [95% {lo:.2f}-{hi:.2f}]  P(sum z^2 <= observed | rms 1) {sps.chi2.cdf(chi, n):.1e}")


cellev = set(e["event"] for e in BR_EV)
allev = sorted(FIT, key=lambda e: FIT[e]["close"])
print(centre_row("all events", allev))
print(centre_row("cell events", [e for e in allev if e in cellev]))
print(centre_row("events NOT in the cell", [e for e in allev if e not in cellev]))
print(centre_row("EDT (before 2026-11-01)", [e for e in allev if et(FIT[e]["close"]).utcoffset().total_seconds() == -4 * 3600]))
print(centre_row("EST (from 2026-11-02)", [e for e in allev if et(FIT[e]["close"]).utcoffset().total_seconds() == -5 * 3600]))
for mth in ("2026-09", "2026-10", "2026-11", "2026-12"):
    print(centre_row("close month " + mth, [e for e in allev if utc(FIT[e]["close"], "%Y-%m") == mth]))
print("  (print - mu): mean over events is the 'centre bias' ($); rms z is realised dispersion / implied sigma (1.0 = ladder width right, 0.6 = ladder 1.67x too wide)")
# robustness of the fit
print("\n   robustness of the fit specification (all events):")
for name, kw in (("A  all rungs, spread<=5c, >=3 (used above)", dict()),
                 ("B  mids in 5-95c only, >=3", dict(mid_lo=0.05, mid_hi=0.95)),
                 ("C  mids in 5-95c only, >=2 (exactly identified at 2)", dict(mid_lo=0.05, mid_hi=0.95, min_pts=2)),
                 ("D  spread<=3c, >=3", dict(maxsp=3.0)),
                 ("E  mids in 10-90c only, >=2", dict(mid_lo=0.10, mid_hi=0.90, min_pts=2))):
    zz, dd = [], []
    for ev, (ts, rows, close) in BR.items():
        f = fit_normal(rows, **kw)
        if f and ev in PRINTS:
            dd.append(PRINTS[ev]["v"] - f[0])
            zz.append(dd[-1] / f[1])
    n = len(zz)
    print(f"    {name:<56} n={n:>2} mean(print-mu) {statistics.fmean(dd):+.3f} (t {statistics.fmean(dd) / (statistics.stdev(dd) / math.sqrt(n)):+.2f})  rms z {math.sqrt(statistics.fmean([z * z for z in zz])):.2f}")
# does the estimator itself bias rms z low?  simulate ladders that ARE right (seeded)
rng = np.random.default_rng(20261226)
print("\n   estimator check (seeded simulation, $0.50 strikes, quotes = true probability +-1c or +-1.5c, only two-sided rungs with bid>=1c and ask<=99c, same fit): rms z when the ladder width is exactly right")
for sig_ in (0.25, 0.35, 0.45):
    for spr_ in (0.02, 0.03):
        zs_ = []
        for _ in range(1500):
            mu_ = 100 + rng.uniform(0, 0.5)
            Kk = np.arange(97, 103.01, 0.5)
            Pp = 1 - sps.norm.cdf((Kk - mu_) / sig_)
            bid_ = np.round(Pp - spr_ / 2, 2)
            ask_ = np.round(Pp + spr_ / 2, 2)
            ok_ = (bid_ >= 0.01) & (ask_ <= 0.99) & (ask_ > bid_)
            if ok_.sum() < 3:
                continue
            rows_ = [{"K": float(a), "yb": float(b), "ya": float(c)} for a, b, c in zip(Kk[ok_], bid_[ok_], ask_[ok_])]
            f_ = fit_normal(rows_, maxsp=5.0)
            zs_.append((mu_ + sig_ * rng.standard_normal() - f_[0]) / f_[1])
        print(f"      true sigma {sig_:.2f}, quote spread {spr_ * 100:.0f}c: {len(zs_)} simulated ladders, rms z {math.sqrt(statistics.fmean([z * z for z in zs_])):.3f}, mean z {statistics.fmean(zs_):+.3f}")
# 2c calibration of every rung (no fit)
print("\n2c. Every two-sided rung (spread <= 5c) at the same frames, by YES mid, no model (nested rungs of an event are NOT independent)")
print(f"    {'mid band':<10} {'rungs':>6} {'events':>6} {'mean mid':>9} {'YES hit':>8} {'hit-mid':>8} {'NO net/rung':>12} {'YES net/rung':>13}")
for lo, hi in ((0, 3), (3, 10), (10, 25), (25, 50), (50, 75), (75, 90), (90, 97), (97, 100)):
    rs = []
    for ev, (ts, rows, close) in BR.items():
        for r in rows:
            mid = (r["yb"] + r["ya"]) * 50
            if (r["ya"] - r["yb"]) * 100 <= 5 + 1e-9 and lo <= mid < hi:
                rs.append((ev, mid, r))
    if not rs:
        continue
    mids = [m for _, m, _ in rs]
    hits = [r["pay"] for _, _, r in rs]
    print(f"    {lo:>3}-{hi:<5} {len(rs):>6} {len(set(e for e, _, _ in rs)):>6} {statistics.fmean(mids):>8.1f}c {statistics.fmean(hits):>8.3f} {statistics.fmean(hits) * 100 - statistics.fmean(mids):>+7.1f}c "
          f"{statistics.fmean(score(r, 'no')[0] for _, _, r in rs):>+11.2f}c {statistics.fmean(score(r, 'yes')[0] for _, _, r in rs):>+12.2f}c")
# 2d model-implied edge at different width scalings
print("\n2d. What a pure WIDTH error predicts (descriptive, scale s fitted on these same events): expected net of the cell and of the mirror when true sigma = s * ladder sigma_hat")
rms = math.sqrt(statistics.fmean([FIT[e]["z"] ** 2 for e in allev]))


def expected_net(events, side, s):
    out = []
    for e in events:
        f = FIT.get(e["event"])
        if not f:
            continue
        ev_nets = []
        for r in e["rungs"]:
            p_yes = 1 - sps.norm.cdf((r["K"] - f["mu"]) / (s * f["sig"]))
            if side == "no":
                px = 1 - r["yb"]
                ev_nets.append(((1 - p_yes) - px - fee_c(px, r["mult"])) * 100)
            else:
                px = r["ya"]
                ev_nets.append((p_yes - px - fee_c(px, r["mult"])) * 100)
        out.append(statistics.fmean(ev_nets))
    return statistics.fmean(out), len(out)


mir = BR_MIR
for s_ in (1.0, 0.8, rms, 0.5):
    c_, nc = expected_net(BR_EV, "no", s_)
    m_, nm = expected_net(mir, "yes", s_)
    print(f"    s={s_:.2f}: model cell {c_:+.2f}c ({nc} events)   model mirror {m_:+.2f}c ({nm} events)")
print(f"    realised: cell {s_cell['mean']:+.2f}c (t {s_cell['t']:.2f}), mirror {pool(BR_MIR)['mean']:+.2f}c (t {pool(BR_MIR)['t']:.2f}, {pool(BR_MIR)['n']} days, "
      f"{pool(BR_MIR)['lost']} losing days)  -- s used = realised rms z = {rms:.2f}")
print(f"    mirror standard error {pool(BR_MIR)['sd'] / math.sqrt(pool(BR_MIR)['n']):.2f}c: the mirror's +{pool(BR_MIR)['mean']:.1f}c is compatible with the model value above "
      f"(it is a low-power test: 19 days, 2 losses of -86c)")

# 2e perp basis, roll, realised vs implied
print("\n2e. Index/Pyth basis: print minus the BRENT1M perp (perp candle close at the stamp = close, $/bbl), and the ladder centre minus the perp at the sample time")
bas = []
print(f"    {'event':<10} {'print':>7} {'perp@close':>10} {'print-perp':>10} {'perp@-1h':>9} {'mu_hat':>7} {'mu-perp':>8} {'perp chg -1h->close':>20}")
for ev in sorted(PRINTS, key=lambda e: PRINTS[e].get("close") or 0):
    v = PRINTS[ev]
    if v.get("series") != BRENT or v.get("close") is None:
        continue
    c = int(v["close"])
    if c in PERP and c - 3600 in PERP:
        f = FIT.get(ev)
        bas.append((ev, v["v"], PERP[c], PERP[c - 3600], f))
        print(f"    {ev[-10:]:<10} {v['v']:>7.2f} {PERP[c]:>10.2f} {v['v'] - PERP[c]:>+10.2f} {PERP[c - 3600]:>9.2f} {(f['mu'] if f else float('nan')):>7.2f} "
              f"{((f['mu'] - PERP[c - 3600]) if f else float('nan')):>+8.2f} {PERP[c] - PERP[c - 3600]:>+20.2f}")
bs = [b[1] - b[2] for b in bas]
print(f"    print - perp@close: n={len(bs)} mean {statistics.fmean(bs):+.3f} $ sd {statistics.stdev(bs):.3f}  t(mean=0) {statistics.fmean(bs) / (statistics.stdev(bs) / math.sqrt(len(bs))):+.2f}; "
      f"first half {statistics.fmean(bs[:len(bs) // 2]):+.3f}, second half {statistics.fmean(bs[len(bs) // 2:]):+.3f}")
mp = [b[4]["mu"] - b[3] for b in bas if b[4]]
print(f"    mu_hat - perp@-1h: n={len(mp)} mean {statistics.fmean(mp):+.3f} $ sd {statistics.stdev(mp):.3f}  "
      f"(ladder centre vs perp one hour before the close: the basis the ladder prices in)")
dd = [b[1] - b[4]["mu"] for b in bas if b[4]]
print(f"    print - mu_hat on those {len(dd)} events: mean {statistics.fmean(dd):+.3f} $ (t {statistics.fmean(dd) / (statistics.stdev(dd) / math.sqrt(len(dd))):+.2f})")
# recorded events: engine's own settle values and perp ref
sv = json.load(open(os.path.join(DATA, "meta", "settle_values.json"), encoding="utf-8"))
print(f"    data/meta/settle_values.json holds {sum(1 for k in sv if k.startswith('K:KXBRENTD'))} KXBRENTD events (the engine's own, from 2026-12-21); the 29 cell events come from the history (panel.prints):")
for ev in sorted(k for k in sv if k.startswith("K:KXBRENTD")):
    c = sv[ev]["close"]
    last = None
    for fr in RECORDED:
        p = (fr.get("perps") or {}).get("P:KXBRENTFUTURE")
        if p and p.get("ref") is not None and fr["ts"] <= c:
            last = (fr["ts"], p["ref"] / 0.01)
    print(f"      {ev[-10:]}: print {sv[ev]['v']:.2f}; last recorded perp ref before the close {last[1]:.2f} at {utc(last[0])}Z ({(c - last[0]) / 60:.0f} min before) -> print - perp ref {sv[ev]['v'] - last[1]:+.2f} $")
# roll adjacency
print("\n    Roll check (ICE Brent futures expire on the last business day of the 2nd month before delivery: ASSUMED 2026-08-31, 09-30, 10-30, 11-30; not in the data):")
exp = ["2026-08-31", "2026-09-30", "2026-10-30", "2026-11-30"]
near = lambda day: any(abs((datetime.strptime(day, "%Y-%m-%d") - datetime.strptime(x, "%Y-%m-%d")).days) <= 3 for x in exp)   # noqa: E731
for lab, sel in (("within 3 days of an assumed expiry", True), ("other events", False)):
    evs = [e for e in allev if near(utc(FIT[e]["close"], "%Y-%m-%d")) == sel]
    d = [FIT[e]["d"] for e in evs]
    print(f"      {lab:<36} n={len(d):>2} mean(print-mu) {statistics.fmean(d):+.3f} $" + (f" t {statistics.fmean(d) / (statistics.stdev(d) / math.sqrt(len(d))):+.2f}" if len(d) > 2 else "")
          + f"  cell events among them {sum(1 for e in evs if e in cellev)}")
print("      the ladder already prices a roll gap by 4 PM (centre vs previous print is not tested here); only a roll INSIDE the last hour could bias print - mu")
# realised vs implied hourly vol
print("\n    Realised hourly dispersion (perp candle closes, weekdays by ET clock) vs the ladder's implied sigma:")
for name, cs in (("KXBRENTFUTURE", 0.01), ("KXWTIFUTURE", 0.01), ("KXHHGASFUTURE", 0.1), ("KXGOLDPERP", 0.001), ("KXSILVERPERP", 0.1)):
    Pm = {int(r[0]): r[4] for r in pc[name]}
    byh = collections.defaultdict(list)
    for s_, v in Pm.items():
        if s_ - 3600 in Pm and Pm[s_ - 3600] > 0 and v > 0 and et(s_).weekday() < 5:
            byh[et(s_).hour].append(math.log(v / Pm[s_ - 3600]))
    allr = [x for h in byh for x in byh[h]]
    h17 = byh[17]
    print(f"      {name:<14} hour ending 17:00 ET: sd {statistics.pstdev(h17) * 1e4:5.1f} bp (n={len(h17)}), all weekday hours {statistics.pstdev(allr) * 1e4:5.1f} bp (n={len(allr)}), ratio {statistics.pstdev(h17) / statistics.pstdev(allr):.2f}")
vals = [(b[3], b[2], b[4]["sig"]) for b in bas if b[4]]
print(f"      Brent, the same {len(vals)} days: sd of the perp's $ move in the last hour {statistics.pstdev([v[1] - v[0] for v in vals]):.3f} $ vs mean ladder sigma_hat {statistics.fmean(v[2] for v in vals):.3f} $ "
      f"(ratio {statistics.pstdev([v[1] - v[0] for v in vals]) / statistics.fmean(v[2] for v in vals):.2f}); sd of print - mu_hat on them {statistics.pstdev([b[1] - b[4]['mu'] for b in bas if b[4]]):.3f} $")

# ================================================================================================ 3 concentration
H("3. CONCENTRATION AND EXACT BOUNDS")
MON = collections.defaultdict(list)
WD = collections.defaultdict(list)
for d_, v in by_day(BR_EV):
    dt = datetime.strptime(d_, "%Y-%m-%d")
    MON[d_[:7]].append(v)
    WD[dt.strftime("%a")].append(v)
print("by close month:")
for k_ in sorted(MON):
    print(row_of(k_, summ(MON[k_])))
print("by weekday of the close (ET):")
for k_ in ("Mon", "Tue", "Wed", "Thu", "Fri"):
    if k_ in WD:
        print(row_of(k_, summ(WD[k_])))
loss = [e for e in BR_EV if e["net"] < 0]
for e in loss:
    pv = PRINTS[e["event"]]["v"]
    f = FIT.get(e["event"])
    print(f"\nLOSING EVENT {e['event']}: close {utc(e['close'])}Z, frame {utc(e['ts'])}Z; rungs in the cell: "
          + "; ".join(f"K {r['K']:.2f} bid {r['yb']:.2f} ask {r['ya']:.2f} mid {(r['yb'] + r['ya']) * 50:.1f}c" for r in e["rungs"]) + f"; print {pv:.2f}")
    print("   rung beaten by $" + ", ".join(f"{pv - r['K']:.2f}" for r in e["rungs"] if r["pay"] == 1.0) + (f"; fitted centre {f['mu']:.2f}, sigma {f['sig']:.3f}, z of the print {f['z']:+.2f}" if f else ""))
    print("   full ladder at that frame: " + ", ".join(f"{r['K']:.1f}:{r['yb']:.2f}/{r['ya']:.2f}" for r in sorted(BR[e["event"]][1], key=lambda r: r["K"])))
    prev = [x for x in sorted((v for v in PRINTS.values() if v.get("series") == BRENT and v.get("close")), key=lambda v: v["close"]) if x["close"] < e["close"]][-1]
    print(f"   perp reference at the sample time: not available (perp candles start 2026-11-26). Previous event ({utc(prev['close'], '%m-%d')}) printed {prev['v']:.2f}; "
          f"this ladder's centre was {FIT[e['event']]['mu'] - prev['v']:+.2f} $ above it and the print {pv - prev['v']:+.2f} $")
# per-rung numbers
pxs = [p for e in BR_EV for p in e["px"]]
fees = [fee_c(p, 1.0) for p in pxs]
qstar = [1 - p - f for p, f in zip(pxs, fees)]
wins = [x for e in BR_EV for x, h in zip(e["nets"], e["hits"]) if h == 0.0]
losses = [x for e in BR_EV for x, h in zip(e["nets"], e["hits"]) if h == 1.0]
print(f"\nbreak-even for a NO buy (cell rungs): mean price paid {statistics.fmean(pxs):.3f}, mean taker fee {statistics.fmean(fees) * 100:.2f}c -> "
      f"break-even YES hit rate q* = 1 - price - fee = {statistics.fmean(qstar):.4f} (rungs range {min(qstar):.3f}-{max(qstar):.3f}); "
      f"at exactly 0.85: {1 - 0.85 - fee_c(0.85, 1.0):.4f}")
print(f"  average winning rung {statistics.fmean(wins):+.2f}c ({len(wins)}), losing rung {statistics.fmean(losses) if losses else float('nan'):+.2f}c ({len(losses)})")
k1, n1 = len(losses), len(BR_EV)
nr = len(pxs)
for lab, k_, n_ in (("close days", sum(1 for e in BR_EV if e["net"] < 0), len(set(e["day"] for e in BR_EV))), ("rungs", k1, nr)):
    u2 = cp_upper(k_, n_, 0.025)
    u1 = cp_upper(k_, n_, 0.05)
    print(f"Clopper-Pearson, {k_} loss in {n_} {lab}: point {k_ / n_:.4f}; two-sided 95% upper {u2:.4f}; one-sided 95% upper {u1:.4f}; "
          f"vs break-even {statistics.fmean(qstar):.4f}")
    wl = statistics.fmean(wins)
    ls = statistics.fmean(losses)
    for q_ in (u2, statistics.fmean(qstar)):
        print(f"     EV per contract if the true loss rate were {q_:.4f}: {(1 - q_) * wl + q_ * ls:+.2f}c")
p_be = pb_cdf(qstar, k1)
p_mid = pb_cdf([m / 100.0 for e in BR_EV for m in e["mids"]], k1)
print(f"exact P(<= {k1} YES hits in {nr} rungs): if each rung's hit probability is its break-even q* (no edge): {p_be:.4f};  if each hit probability equals its YES mid: {p_mid:.4f}")
print(f"  for scale: the t statistic {s_cell['t']:.2f} would be a one-sided p of {sps.t.sf(s_cell['t'], s_cell['n'] - 1):.4f} (t, {s_cell['n'] - 1} df); the loss is -86c vs wins of +10..+23c, so the normal approximation is poor")
print(f"  cells looked at before this one (caller's --tried): 14 -> Bonferroni-style p {min(1.0, 14 * p_be):.3f} for 'no edge' on the exact test")
ek = sum(sum(e["hits"]) for e in BR_EV)
print(f"  expected YES hits at the YES mids: {sum(m / 100.0 for e in BR_EV for m in e['mids']):.2f}; at the break-even q*: {sum(qstar):.2f}; observed {int(ek)}")
# leave-one-month-out
print("  drop-one-month mean (cents/day): " + ", ".join(f"without {k_}: {statistics.fmean([v for kk, vs in MON.items() if kk != k_ for v in vs]):+.2f}" for k_ in sorted(MON)))
rng_d = [v for _, v in by_day(BR_EV)]
print(f"  if the single loss had been one more win at the typical +12c: mean would be {(sum(rng_d) + 85.9 + statistics.fmean(wins)) / len(rng_d):+.2f}c; "
      f"if one more win had been a loss (two losses in 29 days): {(sum(rng_d) - statistics.fmean(wins) + statistics.fmean(losses)) / len(rng_d):+.2f}c")

# ================================================================================================ 4 other series
H("4. SAME CELL, OTHER SERIES (own code; band 10-25c NO, spread<=5c; horizon windows of +-0.1 h around the stated hours before the close)")
print("close time of day per series (ET) of the events that enter the 0.5-1.5 h window:")
for s_ in SERIES:
    pk = pick(s_, 0.5, 1.5)
    cnt = collections.Counter(et(c).strftime("%H:%M") for (_, _, c) in pk.values())
    hh = collections.Counter(round((c - ts) / 3600, 2) for (ts, _, c) in pk.values())
    print(f"  {s_:<10} closes {dict(cnt)}  hours-before-close of the picked frame {dict(hh)}")
_w = sorted(set(utc(c, "%Y-%m-%d") + " " + et(c).strftime("%H:%M") for (s_, ev), o in OBS.items() if s_ == "KXWTI" for c in [o["close"]] if et(c).strftime("%H:%M") != "14:30"))
_wr = sorted(set(utc(m["close"], "%m-%d") + " " + et(m["close"]).strftime("%H:%M") for fr in RECORDED for m in fr["markets"] if m.get("series") == "KXWTI"))
print(f"  KXWTI closes not at 14:30 ET in the history: {_w}; recorded KXWTI events close at: {', '.join(_wr)} (ET)")
print("  -> KXWTI settles at 14:30 ET, so its 0.5-1.5 h window picks the frame 30 MINUTES before the close (not 60): the placebo is a different horizon from Brent's. Matched horizons below.")
print(f"\n{'series':<10} {'h':>4} {'events':>6} {'rungs':>5} {'mid':>6} {'YES hit':>8} {'net/day':>9} {'t':>6} {'lose':>4} {'worst':>8} | {'mirror n':>8} {'mirror net':>10} {'t':>6} | {'rms z':>6} {'mean z':>7}")
ROWS = {}
for s_ in SERIES:
    for hc in (0.5, 1.0, 1.5, 2.0, 3.0):
        pk = pick(s_, hc - 0.1, hc + 0.1)
        evs = cell_events(pk)
        if len(evs) < 5:
            continue
        pl = pool(evs)
        mi = pool(cell_events(pk, mirror=True))
        nr_ = sum(len(e["nets"]) for e in evs)
        zz = []
        for ev, (ts, rows, close) in pk.items():
            f = fit_normal(rows)
            if f and ev in PRINTS:
                zz.append((PRINTS[ev]["v"] - f[0]) / f[1])
        ROWS[(s_, hc)] = (pl, evs)
        print(f"{s_:<10} {hc:>4.1f} {len(evs):>6} {nr_:>5} {statistics.fmean(e['mid'] for e in evs):>5.1f}c {sum(sum(e['hits']) for e in evs) / nr_:>8.3f} {fmt(pl['mean']):>8}c {fmt(pl['t'], '{:.2f}'):>6} {pl['lost']:>4} "
              f"{fmt(pl['worst'], '{:+.1f}'):>7}c | {mi['n']:>8} {fmt(mi['mean']):>9}c {fmt(mi['t'], '{:.2f}'):>6} | "
              f"{(math.sqrt(statistics.fmean([z * z for z in zz])) if zz else float('nan')):>6.2f} {(statistics.fmean(zz) if zz else float('nan')):>+7.2f}")
print("(rms z = realised (print - fitted centre)/fitted sigma, all events with >=3 rungs in that frame; 1.00 = ladder width right)")
# pooled 5pm-ET Pyth metals
mx = []
for s_ in ("KXGOLDD", "KXSILVERD", "KXCOPPERD"):
    mx += ROWS.get((s_, 1.0), (None, []))[1]
print("\n" + row_of("gold+silver+copper pooled by day, h=1", pool(mx)))
mx2 = mx + ROWS.get(("KXNATGASD", 1.0), (None, []))[1]
print(row_of("... plus natgas, h=1", pool(mx2)))
print(row_of("gold+silver pooled by day, h=1", pool([e for s_ in ("KXGOLDD", "KXSILVERD") for e in ROWS[(s_, 1.0)][1]])))
# natgas detail
ng = ROWS[("KXNATGASD", 1.0)][1]
print(f"\nKXNATGASD h=1: {len(ng)} events, {sum(len(e['nets']) for e in ng)} rungs ({statistics.fmean(len(e['nets']) for e in ng):.1f} rungs per event: strikes are $0.005 apart per the universe note, so the 10-25c band can hold nested rungs "
      f"that win or lose together); YES hits {int(sum(sum(e['hits']) for e in ng))} of {sum(len(e['hits']) for e in ng)} rungs, events with any hit {sum(1 for e in ng if sum(e['hits']) > 0)}; "
      f"net per event: min {min(e['net'] for e in ng):+.2f}, max {max(e['net'] for e in ng):+.2f}")
print(f"   P(0 events with a hit in {len(ng)} | per-event hit prob = event's mean mid) = {math.prod(1 - e['mid'] / 100.0 for e in ng):.2e} (nested rungs treated as one trial, a rough scale only)")
# the WTI placebo at its own matched horizons
print("\nWTI (settles 14:30 ET) at its own horizons: " + "; ".join(f"h={hc}: {fmt(ROWS[('KXWTI', hc)][0]['mean'])}c t {fmt(ROWS[('KXWTI', hc)][0]['t'], '{:.2f}')} ({ROWS[('KXWTI', hc)][0]['n']} days)" for hc in (0.5, 1.5, 2.0, 3.0) if ('KXWTI', hc) in ROWS))
print("   Brent at its horizons: " + "; ".join(f"h={hc}: {fmt(ROWS[('KXBRENTD', hc)][0]['mean'])}c t {fmt(ROWS[('KXBRENTD', hc)][0]['t'], '{:.2f}')} ({ROWS[('KXBRENTD', hc)][0]['n']} days)" for hc in (1.0, 2.0, 3.0) if ('KXBRENTD', hc) in ROWS))

# ================================================================================================ 5 recorded frames
H("5. THE ENGINE'S RECORDED FRAMES (panel.frames): any KXBRENTD rung in the band inside the window?")
rec_ev = collections.defaultdict(list)
for fr in RECORDED:
    for m in fr["markets"]:
        if m.get("series") == BRENT:
            rec_ev[(m["event"], m["close"])].append((fr["ts"], m))
gaps = [b["ts"] - a["ts"] for a, b in zip(RECORDED, RECORDED[1:])]
print(f"recorded frames {len(RECORDED)} from {utc(RECORDED[0]['ts'], '%Y-%m-%d %H:%MZ')} to {utc(RECORDED[-1]['ts'], '%Y-%m-%d %H:%MZ')}; median gap between frames {statistics.median(gaps) / 60:.1f} min")
cnt_any = cnt_band = 0
inband_frames = []
for (ev, close), L in sorted(rec_ev.items(), key=lambda x: x[0][1]):
    tss = sorted(set(t for t, _ in L))
    win = [t for t in tss if 0.5 <= (close - t) / 3600 <= 1.5]
    print(f"\n{ev[-10:]}  close {utc(close)}Z = {et(close).strftime('%a %H:%M %Z')}; frames {len(tss)} ({utc(tss[0])}Z .. {utc(tss[-1])}Z); rungs listed {len(set(m['id'] for _, m in L))}; "
          f"frames in the 0.5-1.5 h window: {len(win)}; print {PRINTS.get(ev, {}).get('v')}")
    for t in win:
        rs = sorted([m for tt, m in L if tt == t], key=lambda m: m["strike"]["floor"])
        two = [m for m in rs if m.get("yb") is not None and m.get("ya") is not None]
        parts = []
        for m in two:
            mid = (m["yb"] + m["ya"]) * 50
            tag = "  <-- IN BAND" if BAND[0] <= mid < BAND[1] and (m["ya"] - m["yb"]) * 100 <= 5 + 1e-9 else ""
            res_ = RES.get(m["id"])
            parts.append(f"{m['strike']['floor']:.1f}: {m['yb']:.2f}/{m['ya']:.2f} (mid {mid:.1f}c, spr {(m['ya'] - m['yb']) * 100:.0f}c, bid size {m.get('ybs')}, "
                         f"settled {'YES' if res_ == 1.0 else 'NO' if res_ == 0.0 else '?'}){tag}")
        one = [m for m in rs if m not in two]
        print(f"   {utc(t)}Z h={(close - t) / 3600:.2f}: rungs listed {len(rs)}, two-sided {len(two)}, one-sided {len(one)} (typically no YES bid and an ask of 1-3c); two-sided: " + " | ".join(parts))
    for t in tss:
        h = (close - t) / 3600
        for m in [m for tt, m in L if tt == t]:
            if m.get("yb") is None or m.get("ya") is None or h <= 0:
                continue
            mid = (m["yb"] + m["ya"]) * 50
            if BAND[0] <= mid < BAND[1] and (m["ya"] - m["yb"]) * 100 <= 5 + 1e-9 and h <= 6:
                inband_frames.append((ev, t, h, m))
print(f"\nrecorded Brent events whose window holds frames: {sum(1 for (ev, c), L in rec_ev.items() if any(0.5 <= (c - t) / 3600 <= 1.5 for t, _ in L))}")
print(f"in-band rungs (mid 10-25c, spread <= 5c, two-sided) in recorded frames at ANY time <= 6 h before a close: {len(inband_frames)} (frame, rung) observations")
for ev, t, h, m in inband_frames[:12]:
    print(f"    {ev[-10:]} {utc(t)}Z h={h:.2f} K {m['strike']['floor']:.1f} {m['yb']:.2f}/{m['ya']:.2f} bid size {m.get('ybs')}")
# post-sample check: the width statistic on the recorded ladders (history ends 2026-12-17; these are Dec 21-24)
print("\nrecorded ladders as a small out-of-sample width check (first frame of the window, i.e. h about 1.1-1.25; fit as in 2b, >= 2 two-sided rungs allowed because the recorded ladders are thin):")
zr = []
for (ev, close), L in sorted(rec_ev.items(), key=lambda x: x[0][1]):
    wt = [t for t in sorted(set(t for t, _ in L)) if 0.5 <= (close - t) / 3600 <= 1.5]
    if not wt or ev not in PRINTS:
        continue
    rows = [{"K": m["strike"]["floor"], "yb": m["yb"], "ya": m["ya"]} for tt, m in L if tt == wt[0] and m.get("yb") is not None and m.get("ya") is not None]
    f = fit_normal(rows, min_pts=2)
    if f:
        zr.append((PRINTS[ev]["v"] - f[0]) / f[1])
        print(f"    {ev[-10:]}: {len(rows)} two-sided rungs, centre {f[0]:.2f} sigma {f[1]:.3f}; print {PRINTS[ev]['v']:.2f}; print - centre {PRINTS[ev]['v'] - f[0]:+.2f} $, z {zr[-1]:+.2f}")
if zr:
    print(f"    rms z over {len(zr)} recorded events: {math.sqrt(statistics.fmean([z * z for z in zr])):.2f} (sample far too small to test anything; 2-rung fits are exactly identified)")
prop = len(BR_EV) / len(BR)
rec_win = sum(1 for (ev, c), L in rec_ev.items() if any(0.5 <= (c - t) / 3600 <= 1.5 for t, _ in L))
print(f"history incidence: {len(BR_EV)} of {len(BR)} events had a cell rung at h=1 -> P(none in {rec_win} recorded events) = {(1 - prop) ** rec_win:.3f}")
# nearest rungs to the band
print("nearest two-sided rung to the band in each recorded window frame (mid): see lists above; the first rung below ~30c and above ~5c sits either just inside or just outside the band")
dec = {e["event"][-4:]: e for e in BR_EV}
# why: ladder shape at the same Dec dates in the candle history
hd = [(ev, len([r for r in BR[ev][1] if (r['ya'] - r['yb']) * 100 <= 5 + 1e-9])) for ev in BR if utc(BR[ev][2], '%Y-%m') == '2026-12']
print(f"candle history, December events: two-sided rungs per ladder at h=1: {[n for _, n in hd]} (median {statistics.median([n for _, n in hd])}); "
      f"Sep-Oct: median {statistics.median([len([r for r in BR[ev][1] if (r['ya'] - r['yb']) * 100 <= 5 + 1e-9]) for ev in BR if utc(BR[ev][2], '%Y-%m') in ('2026-09', '2026-10')])}")
_k = sorted(set(round(m["strike"]["floor"], 4) for L in rec_ev.values() for _, m in L))
_sp = statistics.median([b - a for a, b in zip(_k, _k[1:])])
_sg = [FIT[e]["sig"] for e in FIT if utc(FIT[e]["close"], "%Y-%m") == "2026-12"]
print(f"  why a recorded ladder has no in-band rung: strike spacing ${_sp:.2f} (median), December fitted sigma ${statistics.fmean(_sg):.2f} (range {min(_sg):.2f}-{max(_sg):.2f}), so only 2-3 strikes carry a two-sided quote at 1 h; "
      "the first rung above the money lands either above 25c or below 10c depending on where the centre falls between strikes; every deeper strike has no YES bid (ask 1-3c: a NO buyer cannot trade it).")
by_cell_month = collections.Counter(utc(e["close"], "%Y-%m") for e in BR_EV)
print(f"cell days by month: {dict(sorted(by_cell_month.items()))}; events in the window by month: {dict(sorted(collections.Counter(utc(c, '%Y-%m') for (_, _, c) in BR.values()).items()))}")
_nx = [c for (ev, c) in rec_ev if not any(0.5 <= (c - t) / 3600 <= 1.5 for t, _ in rec_ev[(ev, c)])]
print(f"recorded event closes: {', '.join(utc(c, '%a %Y-%m-%d %H:%MZ') for (ev, c) in sorted(rec_ev, key=lambda x: x[1]))}; no event listed for Fri 2026-12-25 (holiday) or Sat 2026-12-26; "
      f"the not-yet-open window of the next event is {utc(min(_nx) - 5400, '%m-%d %H:%MZ')} to {utc(min(_nx) - 1800, '%H:%MZ')}")

# ================================================================================================ 6 forward test
H("6. SIZE OF A FORWARD TEST")
q0 = statistics.fmean(qstar)
inc = len(BR_EV) / len(BR)
print(f"H0: loss (YES hit) rate on the cell rungs = break-even q* = {q0:.4f}. One-sided exact binomial test at 5%, power 80%. Qualifying days arrive at {inc:.2f} per Brent day (history incidence).")
for q1 in (1 / 30, 0.05, 0.07, 0.10):
    for n in range(5, 1000):
        k = -1
        while sps.binom.cdf(k + 1, n, q0) <= 0.05:
            k += 1
        if k >= 0 and sps.binom.cdf(k, n, q1) >= 0.8:
            print(f"   true loss rate {q1:.3f}: {n} qualifying rungs, reject H0 if <= {k} YES hits  (~{n / inc:.0f} Brent trading days at {inc:.2f}/day, "
                  f"~{n / inc / 5 * 7:.0f} calendar days)")
            break
    else:
        print(f"   true loss rate {q1:.3f}: more than 1000 rungs")
# width test: realised/implied sigma
for v in (0.6, 0.8):
    for n in range(3, 400):
        crit = sps.chi2.ppf(0.05, n)
        if sps.chi2.cdf(crit / (v * v), n) >= 0.8:
            print(f"   WIDTH test (sum z^2 below the 5% chi-square point of H0 'rms z = 1'), true rms z {v}: {n} events (~{n / 5 * 7:.0f} calendar days) at power 80%")
            break

for n in (10, 14, 20):
    print(f"   WIDTH test with n={n} events: reject 'rms z = 1' at 5% when rms z <= {math.sqrt(sps.chi2.ppf(0.05, n) / n):.3f}")
H("KEY NUMBERS (all printed above)")
_e = summ([e["net"] for e in regs["EST (close 22:00Z, from 2026-11-02)"]])
_d = summ([e["net"] for e in regs["EDT (close 21:00Z, before 2026-11-01)"]])
print(f"EDT half {_d['n']} days {_d['mean']:+.2f}c (no loss); EST half {_e['n']} days {_e['mean']:+.2f}c t {_e['t']:.2f} (the loss is here)")
print(f"cell: {s_cell['n']} days, {s_cell['mean']:+.2f}c, t {s_cell['t']:.2f}, losing {s_cell['lost']}, worst {s_cell['worst']:+.1f}c; exact P(<=1 hit | break-even) {p_be:.3f}; "
      f"CP 95% upper loss rate (1/29) {cp_upper(1, 29, 0.025):.3f} vs break-even {q0:.3f}")
print(f"ladder: mean(print - fitted centre) {statistics.fmean([FIT[e]['d'] for e in allev]):+.3f} $ over {len(allev)} events; rms z {rms:.2f}")
