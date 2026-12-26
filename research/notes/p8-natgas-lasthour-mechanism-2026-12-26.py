#!/usr/bin/env python3
"""P8 quant: WHY is the KXNATGASD 10-25c NO cell confined to the last hour? (2026-12-26)

Read-only (data/ through engine.panel and cache/perp_candles.json, plus scripts/cell.py's own functions so the
headline is the Head of Engineering's number, asserted below). Writes nothing; stdout is the .out.txt beside it:

    python3 research/notes/p8-natgas-lasthour-mechanism-2026-12-26.py > research/notes/p8-natgas-lasthour-mechanism-2026-12-26.out.txt

Deterministic: no clock, one fixed seed (numpy default_rng 20261226). Every table is a LOOK and is counted at the end.
Candle frames are Kalshi's hourly candles (closing best bid/ask of each hour, sizes unknown, ts = END of the hour);
recorded frames (12-19 on) are the engine's own ~30 minute snapshots with real sizes.
No-look-ahead rule used throughout: a quantity used to trade or to calibrate at a frame uses only that frame, earlier
frames, and results/prints whose settle time is before that frame. Where a table uses the print of the SAME event
(ladder width, z-scores) it is a diagnostic of the ladder, labelled as such, never a trading input.
"""
import collections
import datetime as dt
import json
import math
import pathlib
import statistics
import sys
from statistics import NormalDist
from zoneinfo import ZoneInfo

import numpy as np
from scipy import stats as sps

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import cell                                   # noqa: E402  (the fund's own cell code: headline must match it)
from engine import panel                      # noqa: E402

DATA = ROOT / "data"
ET = ZoneInfo("America/New_York")
N01 = NormalDist()
SERIES = ["KXNATGASD", "KXBRENTD", "KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXWTI"]
LOOKS = []


def look(label):
    LOOKS.append(label)
    return f"[LOOK {len(LOOKS)}] {label}"


def H(t):
    print("\n" + "=" * 100 + f"\n{t}\n" + "=" * 100)


def c1(x, f="{:+.2f}"):
    return "   n/a" if x is None else f.format(x)


def hm(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")


# ------------------------------------------------------------------------------------------------ data
results = cell.binary(panel.outcomes(DATA))
prints = panel.prints(DATA)
hist = panel.history_markets(DATA)

hev = {}      # candle ladders: (series, event) -> {"close", "frames": {ts: [rows]}}
for fr in panel.history_frames(DATA):
    for m in fr["markets"]:
        if m.get("series") not in SERIES or (m.get("strike") or {}).get("type") != "greater":
            continue
        f = m.get("fee") or []
        e = hev.setdefault((m["series"], m["event"]), {"close": m["close"], "frames": {}})
        e["frames"].setdefault(fr["ts"], []).append({
            "id": m["id"], "K": m["strike"]["floor"], "yb": m.get("yb"), "ya": m.get("ya"), "last": m.get("last"),
            "volh": m.get("volh"), "pay": results.get(m["id"]),
            "mult": f[1] if len(f) > 1 and f[1] is not None else 1.0, "ybs": 0.0, "yas": 0.0})

rev = {}      # recorded ladders (engine frames, real sizes, perps): (series, event) -> {"close","frames":{ts:{"rows","perp"}}}
for fr in panel.frames(DATA):
    pf = (fr.get("perps") or {}).get("P:KXHHGASFUTURE") or {}
    for m in fr.get("markets") or []:
        if m.get("series") != "KXNATGASD" or (m.get("strike") or {}).get("type") != "greater":
            continue
        f = m.get("fee") or []
        e = rev.setdefault((m["series"], m["event"]), {"close": m["close"], "frames": {}})
        d = e["frames"].setdefault(fr["ts"], {"rows": [], "perp": pf})
        d["rows"].append({"id": m["id"], "K": m["strike"]["floor"], "yb": m.get("yb"), "ya": m.get("ya"),
                          "ybs": m.get("ybs") or 0.0, "yas": m.get("yas") or 0.0, "pay": results.get(m["id"]),
                          "mult": f[1] if len(f) > 1 and f[1] is not None else 1.0})

pc = json.loads((DATA / "cache" / "perp_candles.json").read_text())["candles"]["KXHHGASFUTURE"]
PERP = {int(r[0]): r for r in pc}             # [end_period_ts, open, high, low, close, vol]; price x10 = $/MMBtu (cs 0.1)


def perp10(ts):
    r = PERP.get(int(ts))
    return None if r is None else r[4] * 10.0


def ok_row(r):
    return (r["yb"] is not None and r["ya"] is not None and 0.0 < r["yb"] < r["ya"] < 1.0 and r["pay"] in (0.0, 1.0))


def pick(ev, series, lo, hi):
    """cell.collect's rule on the in-memory ladders: per event the NEWEST frame with lo <= hours to close <= hi."""
    out = {}
    for (s, e), d in ev.items():
        if s not in series:
            continue
        best = None
        for ts in d["frames"]:
            h = (d["close"] - ts) / 3600.0
            if d["close"] > ts and lo <= h <= hi and (best is None or ts > best):
                best = ts
        if best is not None:
            rows = d["frames"][best]
            rows = rows["rows"] if isinstance(rows, dict) else rows
            out[(s, e)] = {"ts": best, "close": d["close"], "rows": [dict(r) for r in rows if ok_row(r)]}
    return out


def fit_ladder(rows, lo=0.10, hi=0.90, maxsp=0.05, minpts=4):
    """(mu, sigma, n) of the normal CDF through the ladder's mids (probit regression of strike on mid), from the
    rungs with mid in [lo, hi] and spread <= maxsp. Uses ONE frame only. None if fewer than minpts or degenerate."""
    pts = []
    for r in rows:
        if r["yb"] is None or r["ya"] is None or not r["yb"] < r["ya"]:
            continue
        mid = (r["yb"] + r["ya"]) / 2.0
        if r["ya"] - r["yb"] <= maxsp + 1e-9 and lo <= mid <= hi:
            pts.append((r["K"], N01.inv_cdf(1.0 - mid)))
    if len(pts) < minpts:
        return None
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    mx, mz = statistics.fmean(xs), statistics.fmean(zs)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return None
    b = sum((x - mx) * (z - mz) for x, z in zip(xs, zs)) / sxx
    if b <= 0:
        return None
    return mx - mz / b, 1.0 / b, len(pts)


def zscores(series, h, **kw):
    """[(close, event, z, sigma, mu, print)] at the frame h hours before the close (window h +/- 0.5, newest):
    z = (print - mu)/sigma. DIAGNOSTIC of the ladder (uses the same event's print)."""
    out = []
    for (s, e), p in sorted(pick(hev, {series}, h - 0.5, h + 0.5).items(), key=lambda kv: kv[1]["close"]):
        v = (prints.get(e) or {}).get("v")
        f = fit_ladder(p["rows"], **kw)
        if v is not None and f:
            out.append((p["close"], e, (v - f[0]) / f[1], f[1], f[0], v, p["ts"]))
    return out


# ------------------------------------------------------------------------------------------------ 0 headline
H("0. HEADLINE reproduced with the fund's own cell code (scripts/cell.py), then with this script's picker")
BAND, WIN = (10.0, 25.0), (0.5, 1.6)
fr_hist = list(panel.history_frames(DATA))
h_c = cell.collect(iter(fr_hist), results, ["KXNATGASD"], {"main": WIN})["main"]
ev_c = cell.events_of(h_c, BAND, "no", 5.0)
pool = cell.pooled(ev_c)
print(look("headline cell NO 10-25c, 0.5-1.6 h, spread<=5c, KXNATGASD"))
print(f"cell.py: {pool['n']} close days, {pool['events']} events, net/day {pool['mean']:+.2f}c, t {pool['t']:.2f}, "
      f"losing {pool['lost']}, worst {pool['worst']:+.1f}c, halves {pool['h1']:+.2f}/{pool['h2']:+.2f}")
mine = cell.events_of(pick(hev, {"KXNATGASD"}, *WIN), BAND, "no", 5.0)
assert [round(e["net"], 9) for e in mine] == [round(e["net"], 9) for e in ev_c], "picker must reproduce cell.py"
print("this script's picker reproduces cell.py event by event: OK")
NG = mine                                    # the 37 cell events, used below
NG_BY_EVENT = {e["event"]: e for e in NG}

# ------------------------------------------------------------------------------------------------ 1 alignment
H("1. TIMESTAMP / ALIGNMENT / DST (explanation 1)")
print(look("close clock of every KXNATGASD event, in New York time"))
ngev = {k: v for k, v in list(hev.items()) + list(rev.items()) if k[0] == "KXNATGASD"}
clock = collections.Counter(dt.datetime.fromtimestamp(d["close"], ET).strftime("%H:%M %Z") for d in ngev.values())
print(f"{len(ngev)} KXNATGASD events with a ladder (candle or recorded): close clock {dict(clock)}")
allm = [v["m"] for v in hist.values() if v["m"]["series"] == "KXNATGASD"]
print(f"history markets: close == exp for {sum(1 for m in allm if m.get('close') == m.get('exp'))} of {len(allm)} rungs")
n_after = sum(1 for d in hev.values() for ts in d["frames"] if ts > d["close"])
hs = sorted({round((d["close"] - ts) / 3600.0, 3) for k, d in hev.items() if k[0] == "KXNATGASD" for ts in d["frames"]})
print(f"candle frames stamped AFTER an event's close (any series in this study): {n_after}; "
      f"smallest/largest hours-to-close seen for natgas: {hs[0]} / {hs[-1]}; non-integer offsets: {[x for x in hs if x != int(x)]}")
sel = pick(hev, {"KXNATGASD"}, *WIN)
print(f"frame chosen by the cell, hours to close: {dict(collections.Counter(round((p['close'] - p['ts']) / 3600.0, 2) for p in sel.values()))}")

print("\n" + look("does the frame stamped t carry the quote at t (end of period) or t+1h? KXNATGASD, by horizon"))
print("If stamps were period STARTS the frame at close would be a post-close quote. Tests: (a) the frame at ts == close is "
      "resolved (quotes at 0/1 on the right side); (b) |mid - result| shrinks smoothly with hours to close; "
      "(c) ladder centre moves with the perp at lag 0.")
print(" h   rungs  mean|mid-res|  Brier   share decided(mid<.05 or >.95)  of which right")
for h in (0, 1, 2, 3, 4, 6):
    tot = dec = right = 0
    ae = br = 0.0
    for (s, e), d in hev.items():
        if s != "KXNATGASD":
            continue
        for r in d["frames"].get(d["close"] - h * 3600, []):
            if r["yb"] is None or r["ya"] is None or r["pay"] not in (0.0, 1.0):      # h=0 quotes sit at 0/1: keep them
                continue
            mid = (r["yb"] + r["ya"]) / 2
            tot += 1
            ae += abs(mid - r["pay"])
            br += (mid - r["pay"]) ** 2
            if mid < 0.05 or mid > 0.95:
                dec += 1
                right += (mid > 0.5) == (r["pay"] == 1.0)
    print(f"{h:>2} {tot:>7}  {ae / tot:>10.3f}   {br / tot:>6.3f}   {dec / tot:>8.2f}   {right / max(dec, 1):>8.3f}")

print("\n" + look("candle history vs recorded frames: any market in both?"))
hid = {r["id"] for d in hev.values() for rows in d["frames"].values() for r in rows}
rid = {r["id"] for d in rev.values() for fd in d["frames"].values() for r in fd["rows"]}
print(f"market ids in candle frames {len(hid)}, in recorded frames {len(rid)}, in both {len(hid & rid)}"
      + ("  -> no overlap: the candle stamp cannot be checked against a real clock directly" if not hid & rid else ""))

print("\n" + look("lead-lag of the ladder centre against the perp (candles end_period_ts = end), KXNATGASD Nov 26 - Dec 17"))
mus = {}
for (s, e), d in hev.items():
    if s != "KXNATGASD":
        continue
    for ts, rows in d["frames"].items():
        f = fit_ladder([r for r in rows if ok_row(r)])
        if f and d["close"] > ts:
            mus[(e, ts)] = f[0]
print(" k = shift of the perp change in hours (change of perp over [ts+k-1h, ts+k]) against change of ladder centre over [ts-1h, ts]")
for k in (-2, -1, 0, 1, 2):
    xs, ys = [], []
    for (e, ts), mu in mus.items():
        m0 = mus.get((e, ts - 3600))
        a, b = perp10(ts + k * 3600), perp10(ts + (k - 1) * 3600)
        if m0 is not None and a is not None and b is not None:
            xs.append(mu - m0)
            ys.append(a - b)
    print(f" k={k:+d}  pairs {len(xs):>4}  corr {statistics.correlation(xs, ys):+.3f}")

print("\n" + look("DST split of the cell: EDT closes (21Z) vs EST closes (22Z)"))
for name, f in (("EDT (close 21:00Z, Sep 22 - Oct 29)", lambda c: dt.datetime.fromtimestamp(c, ET).dst().total_seconds() > 0),
                ("EST (close 22:00Z, Nov 2 - Dec 17)", lambda c: dt.datetime.fromtimestamp(c, ET).dst().total_seconds() == 0)):
    sub = [e for e in NG if f(e["close"])]
    st = cell.stats([e["net"] for e in sub])
    print(f" {name:<38} events {st['n']:>3}  net {c1(st['mean'])}c  t {c1(st['t'])}  losing {st['lost']}  worst {c1(st['worst'], '{:+.1f}')}c")

# ------------------------------------------------------------------------------------------------ 2 settlement source
H("2. SETTLEMENT SOURCE AND WHEN IT IS PUBLIC (explanation 2)")
rules = json.loads((DATA / "meta" / "rules.json").read_text())
rk = sorted(k for k in rules if k.startswith("K:KXNATGASD-"))
print(look("rule text and titles"))
print(f"rule text on file ({rk[-1]}):\n  {rules[rk[-1]]}")
first = min((v for v in hist.values() if v["m"]["series"] == "KXNATGASD"), key=lambda v: v["m"]["close"])
last = max((v for v in hist.values() if v["m"]["series"] == "KXNATGASD"), key=lambda v: v["m"]["close"])
print(f"title, earliest history rung: {first['m']['title']}\ntitle, latest history rung:   {last['m']['title']}")
print("The rule names the CLOSE PRICE OF THE 1-MINUTE CANDLE at 5:00 PM New York time: not Henry Hub spot, not the "
      "NYMEX 2:30 PM settlement. The text says 'EST' all year; close_time is 17:00 America/New_York in every event "
      "(table above), so the DST clock is followed.")
lag = [(p["ts"] - p["close"]) / 60.0 for e, p in prints.items() if p.get("series") == "KXNATGASD" and p.get("ts") and p.get("close")]
lag.sort()
print(f"settle time minus close, minutes: n {len(lag)}, min {lag[0]:.0f}, median {statistics.median(lag):.0f}, "
      f"p90 {lag[int(0.9 * (len(lag) - 1))]:.0f}, max {lag[-1]:.0f} (the venue's settle row; not the time the price existed)")

print("\n" + look("size of the last hour in the perp (KXHHGASFUTURE hourly candles, Nov 26 - Dec 24, all EST), mean |log return| in bp"))
by = collections.defaultdict(list)
for t, r in PERP.items():
    if t - 3600 in PERP:
        by[dt.datetime.fromtimestamp(t, dt.timezone.utc).hour].append(abs(math.log(r[4] / PERP[t - 3600][4])) * 1e4)
print(" hour ending (UTC) -> ET(EST) | mean |ret| bp | n")
for h_ in range(24):
    print(f"   {h_:>2}Z -> {(h_ - 5) % 24:>2}:00 ET        {statistics.fmean(by[h_]):>6.1f}   {len(by[h_]):>3}"
          + ("   <- hour ending at the 5:00 PM close (4-5 PM ET)" if h_ == 22 else "   <- 3-4 PM ET" if h_ == 21 else ""))
base = statistics.fmean([x for h_ in range(13, 21) for x in by[h_]])
print(f"mean over hours ending 13Z-20Z (8-3 PM ET): {base:.1f}bp; hour ending 22Z: {statistics.fmean(by[22]):.1f}bp "
      f"(ratio {statistics.fmean(by[22]) / base:.2f}); hour ending 21Z: {statistics.fmean(by[21]):.1f}bp (ratio {statistics.fmean(by[21]) / base:.2f})")

print("\n" + look("print vs perp: is the perp a usable anchor for the strikes? (print - 10*perp close), 11 candle events"))
bas = []
for (s, e), d in sorted(hev.items(), key=lambda kv: kv[1]["close"]):
    if s != "KXNATGASD":
        continue
    v = prints[e]["v"]
    p1, p0 = perp10(d["close"] - 3600), perp10(d["close"])
    if p1 is not None and p0 is not None:
        bas.append((e, v, p1, p0))
        print(f"  {e[-9:]} print {v:.3f}  perp@h1 {p1:.4f}  perp@close {p0:.4f}  print-perp@h1 {v - p1:+.4f}  perp move in last hour {p0 - p1:+.4f}")
diffs = [b[1] - b[2] for b in bas]
print(f"  print - perp@h1: mean {statistics.fmean(diffs):+.3f}, sd {statistics.stdev(diffs):.3f}, range {min(diffs):+.3f}..{max(diffs):+.3f}; "
      f"|perp move in the last hour| median {statistics.median(abs(b[3] - b[2]) for b in bas):.4f}")
print("  (the ladder's own sigma one hour out is about 0.015 per the table in section 3: the perp-to-print basis wanders "
      "10x more than that, so the perp's raw distance to a strike says nothing about the rung; only its CHANGE does)")

print("\n" + look("recorded books, three events: perp ref*10 vs ladder centre vs print at the last frame before the close"))
for e in ("K:KXNATGASD-26DEC2217", "K:KXNATGASD-26DEC2317", "K:KXNATGASD-26DEC2417"):
    d = rev[("KXNATGASD", e)]
    ts = min((t for t in d["frames"] if 0.9 <= (d["close"] - t) / 3600 <= 1.4), key=lambda t: abs((d["close"] - t) / 3600 - 1.1))
    fd = d["frames"][ts]
    f = fit_ladder([r for r in fd["rows"] if ok_row(r)], lo=0.05, hi=0.95, maxsp=0.10, minpts=3)
    ref = fd["perp"].get("ref")
    print(f"  {e[-9:]} frame {hm(ts)} ({(d['close'] - ts) / 3600:.2f} h to close): ladder centre {f[0]:.3f} (sigma {f[1]:.3f}), "
          f"perp ref*10 {ref * 10:.3f}, print {prints[e]['v']:.3f}")

# ------------------------------------------------------------------------------------------------ 3 width
H("3. LADDER WIDTH vs THE MOVE THAT FOLLOWED (explanations 3 and 5 groundwork)")
print(look("natgas: z = (print - ladder centre)/ladder sigma by hours to close (probit fit on mids 10-90c, spread<=5c, >=4 rungs)"))
print("If the ladder were calibrated z ~ N(0,1): sd(z) = 1. sd(z) < 1 = ladder too wide for the move that followed.")
print(" h  events  mean z   sd z   median sigma($)  median|print-mu|($)  implied hourly sigma  realised hourly sigma  chi2 p(sum z^2 so low)")
zrow = {}
prev_i = prev_r = 0.0
for h in (1, 2, 3, 4, 6, 12):
    z = zscores("KXNATGASD", h)
    zs = [x[2] for x in z]
    sg = statistics.median(x[3] for x in z)
    md = statistics.median(abs(x[5] - x[4]) for x in z)
    real = md / 0.6745
    p = sps.chi2.cdf(sum(v * v for v in zs), len(zs))
    inc_i = math.sqrt(max(sg * sg - prev_i ** 2, 0)) if h in (1, 2, 3) else float("nan")
    inc_r = math.sqrt(max(real * real - prev_r ** 2, 0)) if h in (1, 2, 3) else float("nan")
    if h in (1, 2, 3):
        prev_i, prev_r = sg, real
    zrow[h] = zs
    print(f"{h:>2} {len(zs):>6}  {statistics.fmean(zs):+.2f}  {statistics.pstdev(zs):.2f}  {sg:>12.4f} {md:>16.4f}   "
          f"{'' if math.isnan(inc_i) else format(inc_i, '.4f'):>12}         {'' if math.isnan(inc_r) else format(inc_r, '.4f'):>12}   {p:.2e}")
print("(hourly sigma columns: the increment in variance between consecutive horizons h-1 -> h, for h = 1, 2, 3 only; "
      "realised sigma = median|print - mu| / 0.6745)")

print("\n" + look("robustness of the width reading: loose fit (mid 3-97c, spread<=8c) and the same on events in the cell only"))
for h in (1, 2, 3):
    z = zscores("KXNATGASD", h, lo=0.03, hi=0.97, maxsp=0.08)
    zc = [x[2] for x in z if x[1] in NG_BY_EVENT] if h == 1 else []
    print(f" h={h}: loose fit events {len(z)} sd z {statistics.pstdev([x[2] for x in z]):.2f}"
          + (f"; the 37 cell events only: {len(zc)} events sd z {statistics.pstdev(zc):.2f}" if zc else ""))

print("\n" + look("sign of the miss at h=1,2,3 (natgas): share of events with z>+1, z<-1, and the cell's upper/lower side"))
for h in (1, 2, 3, 6):
    zs = zrow[h]
    n_ = len(zs)
    print(f" h={h}: n {n_}  z>+1: {sum(1 for v in zs if v > 1)}  z<-1: {sum(1 for v in zs if v < -1)}  "
          f"z>+0.67: {sum(1 for v in zs if v > 0.67)}  z<-0.67: {sum(1 for v in zs if v < -0.67)}  "
          f"(calibrated expectation: z>+1 {0.159 * n_:.1f}, z<-1 {0.159 * n_:.1f}, |z|>0.67 each side {0.251 * n_:.1f})")

z1 = zrow[1]
pu = 1 - N01.cdf(1.0)
pk_u = 1 - N01.cdf(1.0 / statistics.pstdev(z1))
print(f" h=1, z>+1 events: observed {sum(1 for v in z1 if v > 1)} of {len(z1)}; P(<= that | calibrated ladder, p={pu:.3f}) = {sps.binom.cdf(sum(1 for v in z1 if v > 1), len(z1), pu):.4f}; "
      f"P(<= that | ladder shrunk to sd z {statistics.pstdev(z1):.2f}, p={pk_u:.3f}) = {sps.binom.cdf(sum(1 for v in z1 if v > 1), len(z1), pk_u):.3f}; "
      f"z<-1 events: observed {sum(1 for v in z1 if v < -1)} (expected {len(z1) * pu:.1f} calibrated, {len(z1) * pk_u:.1f} shrunk)")

print("\n" + look("walk-forward: rung probability if the ladder's sigma is shrunk by the sd(z) of PRIOR events only (>=10, settled before the frame)"))
print("P_wf(rung) = 1 - Phi(z_rung / k), z_rung = probit(1-mid), k = sd of z over earlier events whose print was filed before this frame.")
print(" h   events scored  rungs   observed YES hits   sum of ladder mids   sum of P_wf   observed net   net if ladder fair   net if P_wf fair   median k")
zlist = {h: zscores("KXNATGASD", h) for h in (1, 2, 3)}


def walk_forward(h, mirror):
    """Rows scored with k from earlier events only. mirror=False: NO on YES mids 10-25c; mirror=True: YES on mids 75-90c."""
    zl = zlist[h]
    pk_ = pick(hev, {"KXNATGASD"}, h - 0.5, h + 0.5)
    ev_h = cell.events_of(pk_, BAND, "no", 5.0, mirror=mirror)
    n_r = s_mid = s_pwf = hits = 0.0
    obs, nl, nw, ks = [], [], [], []
    for e in ev_h:
        ts_ = pk_[("KXNATGASD", e["event"])]["ts"]
        prior = [x[2] for x in zl if x[1] != e["event"] and (prints[x[1]].get("ts") or 9e99) < ts_]
        if len(prior) < 10:
            continue
        k = statistics.pstdev(prior)
        ks.append(k)
        evn, enl, enw = [], [], []
        for r in pk_[("KXNATGASD", e["event"])]["rows"]:
            mid = (r["yb"] + r["ya"]) / 2
            key = 100 - mid * 100 if mirror else mid * 100
            if r["ya"] - r["yb"] > 0.05 + 1e-9 or not BAND[0] <= key < BAND[1]:
                continue
            zr = N01.inv_cdf(1 - mid)
            pw = 1 - N01.cdf(zr / k)                          # P(YES) after shrinking the ladder's sigma by k
            if mirror:                                        # buy YES at the ask; 'hit' = YES LOST
                px = r["ya"]
                fee = cell.fee_per_contract(px, r["mult"])
                evn.append((r["pay"] - px - fee) * 100)
                enl.append((mid - px - fee) * 100)
                enw.append((pw - px - fee) * 100)
                s_mid += 1 - mid
                s_pwf += 1 - pw
                hits += 1 - r["pay"]
            else:                                             # buy NO at 1 - bid; 'hit' = YES WON
                px = 1 - r["yb"]
                fee = cell.fee_per_contract(px, r["mult"])
                evn.append(((1 - r["pay"]) - px - fee) * 100)
                enl.append(((1 - mid) - px - fee) * 100)
                enw.append(((1 - pw) - px - fee) * 100)
                s_mid += mid
                s_pwf += pw
                hits += r["pay"]
            n_r += 1
        obs.append(statistics.fmean(evn))
        nl.append(statistics.fmean(enl))
        nw.append(statistics.fmean(enw))
    return (f" {h:>1}  {'mirror YES 75-90' if mirror else 'cell NO 10-25   '} {len(obs):>6} {n_r:>6.0f} {hits:>9.0f} {s_mid:>12.2f} {s_pwf:>10.2f} "
            f"{statistics.fmean(obs):>+10.2f}c {statistics.fmean(nl):>+11.2f}c {statistics.fmean(nw):>+11.2f}c   {statistics.median(ks):.2f}")


print(" h  side               events rungs  adverse   sum of ladder  sum of    observed   net if ladder  net if P_wf  median k")
print("                                      outcomes  adverse probs  P_wf      net        were fair      were fair")
for h in (1, 2, 3):
    for mirror in (False, True):
        print(walk_forward(h, mirror))
print("'adverse outcome' = YES won on a rung we sold (cell) or YES lost on a rung we bought (mirror). 'net if ladder were fair' = what a "
      "calibrated ladder pays (spread and fee only); 'net if P_wf were fair' = what the walk-forward width model predicts from earlier events only "
      "(a pure width error predicts a gain on BOTH rows). Only events with >=10 earlier prints are scored, so the cell rows differ from the headline tables.")

print("\n" + look("last hour of the print against the perp's own last hour, candle events with a perp (ladder centre at h=1, loose fit)"))
print(" event        ladder mu(h=1)  print   print-mu     perp move 4-5PM")
dp, dq = [], []
for (s_, e_), d_ in sorted(hev.items(), key=lambda kv: kv[1]["close"]):
    if s_ != "KXNATGASD":
        continue
    p0, p1 = perp10(d_["close"]), perp10(d_["close"] - 3600)
    f = fit_ladder([r for r in d_["frames"].get(d_["close"] - 3600, []) if ok_row(r)], lo=0.03, hi=0.97, maxsp=0.10, minpts=3)
    if p0 is None or p1 is None or not f:
        continue
    dp.append(prints[e_]["v"] - f[0])
    dq.append(p0 - p1)
    print(f" {e_[-9:]}    {f[0]:.4f}     {prints[e_]['v']:.3f}   {dp[-1]:+.4f}      {dq[-1]:+.4f}")
print(f" n {len(dp)}; median |print - mu| {statistics.median(abs(x) for x in dp):.4f}, median |perp move| {statistics.median(abs(x) for x in dq):.4f}; "
      f"corr(print-mu, perp move) {statistics.correlation(dp, dq):+.2f}")

print("\n" + look("is the ladder wide on purpose? quoted spread and missing bids on the 10-25c rungs by hours to close (natgas candles)"))
print(" h   rungs with a quote and mid 10-25c   median spread   share with spread<=5c   | rungs with ask 10-30c   share with NO bid")
for h in (1, 2, 3, 6):
    pk_ = pick(hev, {"KXNATGASD"}, h - 0.01, h + 0.01)
    sp = [(r["ya"] - r["yb"]) * 100 for p in pk_.values() for r in p["rows"] if 10 <= (r["yb"] + r["ya"]) * 50 < 25]
    nb = na = 0
    for (s_, e_), d_ in hev.items():
        if s_ != "KXNATGASD":
            continue
        for r in d_["frames"].get(d_["close"] - h * 3600, []):
            if r["ya"] is not None and 0.10 <= r["ya"] <= 0.30 and r["pay"] in (0.0, 1.0):
                na += 1
                nb += r["yb"] is None
    print(f" {h}   {len(sp):>12}                      {statistics.median(sp):>5.1f}c         {sum(1 for x in sp if x <= 5 + 1e-9) / len(sp):>5.2f}"
          f"                 | {na:>8}               {nb / na:>5.2f}")
print(" YES hit rate of the rungs asked at 10-30c, with a YES bid (tradable by a NO taker) and without one (not tradable), by hours to close:")
for h in (1, 2, 3, 6):
    wb = [], []
    for (s_, e_), d_ in hev.items():
        if s_ != "KXNATGASD":
            continue
        for r in d_["frames"].get(d_["close"] - h * 3600, []):
            if r["ya"] is not None and 0.10 <= r["ya"] <= 0.30 and r["pay"] in (0.0, 1.0):
                wb[r["yb"] is None].append((r["pay"], r["ya"]))
    print(f"  h={h}: with bid {len(wb[0]):>3} rungs, YES hit {statistics.fmean(x[0] for x in wb[0]):.3f}, mean ask {statistics.fmean(x[1] for x in wb[0]):.3f}"
          f"  | no bid {len(wb[1]):>3} rungs, YES hit {statistics.fmean(x[0] for x in wb[1]):.3f}, mean ask {statistics.fmean(x[1] for x in wb[1]):.3f}")

# ------------------------------------------------------------------------------------------------ 4 favourite/longshot
H("4. FAVOURITE / LONGSHOT PREMIUM UNRELATED TO TIMING (explanation 4)")
BUCKETS = [(0, 10), (10, 25), (25, 50), (50, 75), (75, 90), (90, 100)]


def calib(series, h):
    pk = pick(hev, set(series), h - 0.5, h + 0.5)
    rows = []
    for (s, e), p in pk.items():
        for r in p["rows"]:
            if r["ya"] - r["yb"] <= 0.05 + 1e-9:
                rows.append(((r["yb"] + r["ya"]) * 50.0, r, e))
    return rows


print(look("natgas calibration by YES-mid bucket x horizon (rung level; net = the fade side: NO below 50c, YES above)") + " 24 cells")
print(" h   bucket     rungs  events  mean mid   YES hit   hit-mid    net of the fade side (c, taker, per rung)")
for h in (1, 2, 3, 6):
    rows = calib(["KXNATGASD"], h)
    for lo, hi in BUCKETS:
        sel_ = [(m, r, e) for m, r, e in rows if lo <= m < hi or (hi == 100 and m == 100)]
        if not sel_:
            continue
        side = "no" if lo < 50 else "yes"
        nets = [cell.score(r, side)[0] for m, r, e in sel_]
        print(f"{h:>2}   {lo:>2}-{hi:<3}   {len(sel_):>5} {len({e for _, _, e in sel_}):>6}   {statistics.fmean(m for m, _, _ in sel_):>6.1f}c   "
              f"{statistics.fmean(r['pay'] for _, r, _ in sel_):>6.3f}   {statistics.fmean(r['pay'] for _, r, _ in sel_) * 100 - statistics.fmean(m for m, _, _ in sel_):>+6.1f}c   {statistics.fmean(nets):>+8.2f}")
print(look("the same for the four other 5 PM daily ladders pooled (Brent, gold, silver, copper)") + " 24 cells")
print(" h   bucket     rungs  events  mean mid   YES hit   hit-mid    net of the fade side")
for h in (1, 2, 3, 6):
    rows = calib(["KXBRENTD", "KXGOLDD", "KXSILVERD", "KXCOPPERD"], h)
    for lo, hi in BUCKETS:
        sel_ = [(m, r, e) for m, r, e in rows if lo <= m < hi or (hi == 100 and m == 100)]
        if not sel_:
            continue
        side = "no" if lo < 50 else "yes"
        nets = [cell.score(r, side)[0] for m, r, e in sel_]
        print(f"{h:>2}   {lo:>2}-{hi:<3}   {len(sel_):>5} {len({e for _, _, e in sel_}):>6}   {statistics.fmean(m for m, _, _ in sel_):>6.1f}c   "
              f"{statistics.fmean(r['pay'] for _, r, _ in sel_):>6.3f}   {statistics.fmean(r['pay'] for _, r, _ in sel_) * 100 - statistics.fmean(m for m, _, _ in sel_):>+6.1f}c   {statistics.fmean(nets):>+8.2f}")

print("\n" + look("natgas NO 10-25c net by exact hours to close, h = 1..12 (one frame per rung, spread<=5c, by event)") + " 12 cells")
print(" h   events  rungs   net/event    t    losing   YES hit   mean mid")
prof = {}
for h in range(1, 13):
    pk = pick(hev, {"KXNATGASD"}, h - 0.01, h + 0.01)
    evs = cell.events_of(pk, BAND, "no", 5.0)
    st = cell.stats([e["net"] for e in evs])
    prof[h] = [e["net"] for e in evs]
    print(f"{h:>2}  {st['n']:>6} {sum(e['rungs'] for e in evs):>6}   {c1(st['mean']):>8}c  {c1(st['t']):>6}  {st['lost']:>5}   "
          f"{statistics.fmean(e['hit'] for e in evs):>6.3f}   {statistics.fmean(e['mid'] for e in evs):>6.1f}c")
a = {e["event"]: e["net"] for e in cell.events_of(pick(hev, {"KXNATGASD"}, 0.99, 1.01), BAND, "no", 5.0)}
b = {e["event"]: e["net"] for e in cell.events_of(pick(hev, {"KXNATGASD"}, 1.99, 2.01), BAND, "no", 5.0)}
common = sorted(set(a) & set(b))
dif = [a[k] - b[k] for k in common]
print(look("paired difference, same events, h=1 minus h=2 (natgas NO 10-25c)"))
print(f" events in both {len(common)}: mean diff {statistics.fmean(dif):+.2f}c, t {statistics.fmean(dif) / (statistics.stdev(dif) / math.sqrt(len(dif))):+.2f} "
      "(the 'confined to the last hour' reading rests on this difference)")

others = [statistics.fmean(prof[h]) for h in range(2, 13)]
print(look("h=1 against the scatter of the other eleven hourly cells (h = 2..12)"))
print(f" the eleven other hourly cells: mean {statistics.fmean(others):+.2f}c, sd {statistics.stdev(others):.2f}c, range {min(others):+.2f}..{max(others):+.2f}c; "
      f"h=1 is {(statistics.fmean(prof[1]) - statistics.fmean(others)) / statistics.stdev(others):.1f} sd above their mean (cells share events, so the sd is only indicative)")

# ------------------------------------------------------------------------------------------------ 5 independence
H("5. HOW MANY INDEPENDENT BETS? (explanation 5)")
print(look("the 37 cell events: rungs, YES hits, net, month, weekday"))
print(" event                     close(ET)         rungs  mids           yes-hits   net(c)")
for e in NG:
    rows = [r for r in pick(hev, {"KXNATGASD"}, *WIN)[("KXNATGASD", e["event"])]["rows"]
            if r["ya"] - r["yb"] <= 0.05 + 1e-9 and BAND[0] <= (r["yb"] + r["ya"]) * 50 < BAND[1]]
    print(f" {e['event'][-9:]:<22} {dt.datetime.fromtimestamp(e['close'], ET).strftime('%a %m-%d %H:%M'):<18} {e['rungs']:>4}  "
          f"{','.join(f'{(r['yb'] + r['ya']) * 50:.1f}' for r in rows):<14} {sum(r['pay'] for r in rows):>6.0f}   {e['net']:+8.2f}")
days = len({e["day"] for e in NG})
print(f"events {len(NG)}, distinct UTC close days {days} (one natgas event per day: no same-day clustering inside the series), "
      f"rungs {sum(e['rungs'] for e in NG)}, rungs per event: {dict(collections.Counter(e['rungs'] for e in NG))}")
print(f"nested rungs: rung hits {sum(e['hit'] * e['rungs'] for e in NG):.0f}, events with any hit {sum(1 for e in NG if e['hit'] > 0)}: one event is the whole loss column")

print("\n" + look("by month and by weekday (regime / weekend effect)"))
for name, key in (("month", lambda e: e["day"][:7]), ("weekday", lambda e: "Mon (after a weekend)" if dt.datetime.fromtimestamp(e["close"], ET).weekday() == 0 else "Tue-Thu")):
    g = collections.defaultdict(list)
    for e in NG:
        g[key(e)].append(e["net"])
    for k in sorted(g):
        st = cell.stats(g[k])
        print(f"  {name} {k:<22} events {st['n']:>3}  net {c1(st['mean'])}c  losing {st['lost']}")

print("\n" + look("exact reading of '1 losing event in 37': Monte Carlo null with a calibrated ladder, nested rungs coupled by one uniform"))
rng = np.random.default_rng(20261226)
NSIM = 200000
pk = pick(hev, {"KXNATGASD"}, *WIN)
sim_net = np.zeros(NSIM)
sim_lost = np.zeros(NSIM)
nev = 0
for e in NG:
    rows = [r for r in pk[("KXNATGASD", e["event"])]["rows"]
            if r["ya"] - r["yb"] <= 0.05 + 1e-9 and BAND[0] <= (r["yb"] + r["ya"]) * 50 < BAND[1]]
    u = rng.random(NSIM)
    en = np.zeros(NSIM)
    anyhit = np.zeros(NSIM, dtype=bool)
    for r in rows:
        p = (r["yb"] + r["ya"]) / 2
        px = 1 - r["yb"]
        yes = u < p                             # comonotone: a lower strike has a higher p, so nested rungs hit together
        en += ((~yes).astype(float) - px - cell.fee_per_contract(px, r["mult"])) * 100 / len(rows)
        anyhit |= yes
    sim_net += en
    sim_lost += anyhit
    nev += 1
sim_net /= nev
obs_net = statistics.fmean(e["net"] for e in NG)
obs_lost = sum(1 for e in NG if e["hit"] > 0)
print(f" calibrated-ladder null, {NSIM} draws of the 37 events: mean net/event {sim_net.mean():+.2f}c (sd {sim_net.std():.2f}), "
      f"losing events {sim_lost.mean():.2f} on average")
print(f" observed: mean net {obs_net:+.2f}c, losing events {obs_lost}")
print(f" P(mean net >= observed | calibrated ladder) = {(sim_net >= obs_net - 1e-9).mean():.5f};  P(losing events <= {obs_lost}) = {(sim_lost <= obs_lost).mean():.5f}")
nb = len(NG)
cp_hi = sps.beta.ppf(0.95, obs_lost + 1, nb - obs_lost)
win = statistics.fmean(e["net"] for e in NG if e["hit"] == 0)
allpx = [(1 - r["yb"]) + cell.fee_per_contract(1 - r["yb"], r["mult"]) for e in NG for r in pk[("KXNATGASD", e["event"])]["rows"]
         if r["ya"] - r["yb"] <= 0.05 + 1e-9 and BAND[0] <= (r["yb"] + r["ya"]) * 50 < BAND[1]]
loss_all = -statistics.fmean(allpx) * 100
print(f" Clopper-Pearson 95% upper bound on the per-event loss rate: {cp_hi:.3f} (observed {obs_lost}/{nb} = {obs_lost / nb:.3f}). "
      f"Mean winning event {win:+.2f}c; an event whose every rung hits loses about {loss_all:.1f}c (the one observed loss lost only {min(e['net'] for e in NG):+.1f}c "
      f"because 1 of its 3 rungs hit)")
print(f" break-even loss rate with all rungs of a losing event hitting: {win / (win - loss_all):.3f}; edge at the upper bound: "
      f"{(1 - cp_hi) * win + cp_hi * loss_all:+.2f}c; at the observed rate with all-rung losses: {(1 - 1 / nb) * win + (1 / nb) * loss_all:+.2f}c")
print(" ('t 12.8' treats a near-constant payoff as a normal sample; the honest unit is the binomial count above)")

print("\n" + look("is the miss clustered in time? lag-1 autocorrelation of z at h=1,2,3 (events ordered by close)"))
for h in (1, 2, 3):
    zs = [x[2] for x in zlist[h]]
    print(f"  h={h}: n {len(zs)}  lag-1 corr of z {statistics.correlation(zs[:-1], zs[1:]):+.2f}  lag-1 corr of |z| {statistics.correlation([abs(v) for v in zs[:-1]], [abs(v) for v in zs[1:]]):+.2f}"
          f"  (+-{1 / math.sqrt(len(zs)):.2f} is one s.e.)")

# ------------------------------------------------------------------------------------------------ 6 other series, mirror
H("6. THE MIRROR AND THE OTHER SERIES (same code, same frame)")
print(look("cell NO 10-25c and mirror YES 75-90c, 0.5-1.6 h, per series by event; and horizon 2 and 3") + " 6 series x 3 horizons x 2 sides")
print(" series      h      cell(NO 10-25): events  net/event    t   lost | mirror(YES 75-90): events  net/event    t   lost")
for s in SERIES:
    for lab, w in (("1", WIN), ("2", (1.5, 2.5)), ("3", (2.5, 3.5))):
        pk_ = pick(hev, {s}, *w)
        ce = cell.stats([e["net"] for e in cell.events_of(pk_, BAND, "no", 5.0)])
        me = cell.stats([e["net"] for e in cell.events_of(pk_, BAND, "no", 5.0, mirror=True)])
        print(f" {s:<10} {lab:>2}      {ce['n']:>6} {c1(ce['mean']):>9}c {c1(ce['t']):>6} {ce['lost']:>5} | {me['n']:>13} {c1(me['mean']):>9}c {c1(me['t']):>6} {me['lost']:>5}")
print("(KXWTI closes at 2:30 PM ET, so its 'h=1' window 0.5-1.6 picks the 0.5 h frame; it is a different clock, not a last-hour test at 4-5 PM)")

print("\n" + look("ladder width by series and horizon: sd of z, LOOSE fit (mid 3-97c, spread<=10c, >=4 rungs) so that thin ladders count") + " 6 series x 4 horizons")
print(" series       h=1            h=2            h=3            h=6")
for s in SERIES:
    cells = []
    for h in (1, 2, 3, 6):
        z = [x[2] for x in zscores(s, h, lo=0.03, hi=0.97, maxsp=0.10)]
        cells.append(f"{len(z):>3} ev  {statistics.pstdev(z):.2f}" if len(z) >= 5 else "   too few   ")
    print(f" {s:<10}  " + "   ".join(cells))
print("sd z < 1: the ladder is wider than the move that followed. n is small where the ladder has fewer than 4 quoted rungs between 10c and 90c at that frame.")

# ------------------------------------------------------------------------------------------------ 7 post-only NO
H("7. WHAT A POST-ONLY NO BID COULD EARN (bounded: candle volume and last price only, recorded sizes for three events)")
print(look("final-hour trading on the cell's rungs (candle stamped at the close: volume of the last hour, last trade price) and a maker-fill proxy"))
pk = pick(hev, {"KXNATGASD"}, *WIN)
rows_ = []
for e in NG:
    d = hev[("KXNATGASD", e["event"])]
    final = {r["id"]: r for r in d["frames"].get(d["close"], [])}
    for r in pk[("KXNATGASD", e["event"])]["rows"]:
        if r["ya"] - r["yb"] > 0.05 + 1e-9 or not BAND[0] <= (r["yb"] + r["ya"]) * 50 < BAND[1]:
            continue
        f = final.get(r["id"]) or {}
        rows_.append((e["event"], r, f.get("volh") or 0.0, f.get("last")))
vv = sorted(x[2] for x in rows_)
print(f" cell rungs {len(rows_)}; final-hour volume (contracts) per rung: min {vv[0]:.0f}, p10 {vv[int(0.1 * (len(vv) - 1))]:.0f}, median {statistics.median(vv):.0f}, p90 {vv[int(0.9 * (len(vv) - 1))]:.0f}; "
      f"rungs whose last final-hour trade printed below the YES bid taken at 4 PM: {sum(1 for x in rows_ if x[3] is not None and x[3] < x[1]['yb'] - 1e-9)} of {sum(1 for x in rows_ if x[3] is not None)} with a last price; "
      f"median last trade {statistics.median(x[3] for x in rows_ if x[3] is not None):.2f} against median bid {statistics.median(x[1]['yb'] for x in rows_):.2f}")
print(" A YES price that falls through the last hour is hit by YES SELLERS; a resting NO bid (= a YES ask 1c above the bid) is "
      "lifted only by YES BUYERS, i.e. when the YES price rises to it.")
fill = [x for x in rows_ if x[3] is not None and x[3] >= x[1]["yb"] + 0.01 - 1e-9]
nofill = [x for x in rows_ if x not in fill]
mk = lambda r: ((1 - r["pay"]) - (1 - r["yb"] - 0.01)) * 100          # maker NO at 1 - (yb + 1c), no maker fee
print(f" maker-fill PROXY (the final hour's LAST trade at or above my YES ask = yb + 1c; imprecise: last trade only, no high/low, no queue): "
      f"proxy-filled {len(fill)} of {len(rows_)} rungs, YES hits among them {sum(x[1]['pay'] for x in fill):.0f}; not filled {len(nofill)}, hits among them {sum(x[1]['pay'] for x in nofill):.0f}")
if fill:
    print(f"   net per proxy-filled rung at the maker price (no maker fee): {statistics.fmean(mk(x[1]) for x in fill):+.2f}c; "
          f"taker net on the same rungs: {statistics.fmean(cell.score(x[1], 'no')[0] for x in fill):+.2f}c; "
          f"taker net on the others: {statistics.fmean(cell.score(x[1], 'no')[0] for x in nofill):+.2f}c")
print("\n" + look("recorded books: YES bid size on the rungs in the band at the frame nearest 1.1 h, three recorded events"))
for e in ("K:KXNATGASD-26DEC2217", "K:KXNATGASD-26DEC2317", "K:KXNATGASD-26DEC2417"):
    d = rev[("KXNATGASD", e)]
    ts = min((t for t in d["frames"] if 0.9 <= (d["close"] - t) / 3600 <= 1.4), key=lambda t: abs((d["close"] - t) / 3600 - 1.1))
    rows = [r for r in d["frames"][ts]["rows"] if ok_row(r) and BAND[0] <= (r["yb"] + r["ya"]) * 50 < BAND[1] and r["ya"] - r["yb"] <= 0.05 + 1e-9]
    print(f"  {e[-9:]} frame {hm(ts)} h {(d['close'] - ts) / 3600:.2f}: " + "; ".join(f"K {r['K']} bid {r['yb']:.2f} x{r['ybs']:.0f} ask {r['ya']:.2f} x{r['yas']:.0f} -> YES {'won' if r['pay'] else 'lost'}" for r in rows)
          + f" (print {prints[e]['v']})")
rec_c = cell.collect(panel.frames(DATA), results, ["KXNATGASD"], {"main": WIN})["main"]
rev_nets = cell.events_of(rec_c, BAND, "no", 5.0)
print(f" cell.py on the recorded frames: {len(rev_nets)} events, nets {[round(e['net'], 1) for e in rev_nets]}")

H("LOOKS TAKEN IN THIS RUN")
for i, l in enumerate(LOOKS, 1):
    print(f" {i:>2}. {l}")
print(f"{len(LOOKS)} tables. Inside them: 48 bucket x horizon cells, 12 hourly cells, 36 series x horizon x side cells, 24 width cells, "
      "plus the single-number tests. All of this comes on top of the 652-test scan and the Head of Engineering's 12 variants that produced the cell.")
