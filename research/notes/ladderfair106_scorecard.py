#!/usr/bin/env python3
"""LADDERFAIR-106: the first settlement scorecard of the daily commodity ladders (12-21 closes).

READ-ONLY on data/ (data/snaps, data/meta/{settled,perp_tape}.json, data/cache/perp_candles.json). Writes nothing; prints to stdout.
Rerun from the repo root:   python3 research/notes/ladderfair106_scorecard.py > research/notes/ladderfair106_scorecard.out.txt
Later dates (pre-registered scorecard): python3 research/notes/ladderfair106_scorecard.py --dates 2026-12-21,2026-12-22 --ext KXGOLDD-26DEC2217-T3600=0 ...
  where each --ext is a public get_market `result` (1 = yes) for the rungs that bracket that day's settle (event codes are built from the date).
  WARNING: data/meta/perp_tape.json is a rolling 24 h window (745 rows on 12-22), so section 6 (basis at the settle) and the VT vol
  need the run to happen within about 24 h of each settle; archive each day's stdout, do not rely on re-running later.
Needs numpy and scipy. Deterministic (bootstrap seed 106).

WHAT IT SCORES
  Subjects: the six price-level daily ladders with recorded 30-min frames that settled on Monday 2026-12-21:
  KXWTI (ICE settle, taken at 14:30 ET = 19:30Z, see LADDERFAIR-104), KXBRENTD, KXGOLDD, KXSILVERD, KXCOPPERD, KXNATGASD
  (1-minute candle close at 5 PM ET = 22:00Z). 12-19 and 12-20 are the weekend: no commodity daily closed. 12-20 and 12-21 retail
  fuel ladders (AAAGASD, DIESELD) settle on a survey, not on a perp-priceable level, so they are out of scope.
  Per ladder: the ladder mid and the perp-implied digital at the latest 30-min frame at or before settle-4h / -2h / -1h.
  Perp-implied digital: zero-drift lognormal P(S>K) = Phi((ln(L/K) - 0.5 sd^2)/sd), sd = vol*sqrt(tau/8760), L = perp ref/cs of the
  SAME frame, vol from hourly perp candles ending at or before the frame: V7 = trailing 7 days, V14 = trailing 14 days, only
  consecutive-hour steps (so weekend and daily-break gaps never enter), annualised per trading hour (x8760). Neither vol, nor L,
  uses any Kalshi price, so the fair is free of the rung's own price AND of the ladder.
  Outcomes: every rung is `greater`; YES iff S* > K. Known results (ledger settled.json plus EXTERNAL public get_market reads
  listed below) bracket the settlement value S* in (lo, hi]; every other rung's result is INFERRED by monotonicity.
"""
import glob
import gzip
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[2]
HRS_YR = 8760.0
rng = np.random.default_rng(106)
SUMMARY = {}


def utc(t, f="%m-%d %H:%M"):
    return datetime.fromtimestamp(t, timezone.utc).strftime(f)


# EXTERNAL results: public Kalshi get_market, status finalized, fetched 2026-12-22T04:29Z (field `result`). 1 = yes, 0 = no.
EXT = {
    "K:KXGOLDD-26DEC2117-T3628": 0,
    "K:KXBRENTD-26DEC2117-T88.50": 1,
    "K:KXCOPPERD-26DEC2117-T5.50": 0,
    "K:KXSILVERD-26DEC2117-T42": 1, "K:KXSILVERD-26DEC2117-T42.25": 0, "K:KXSILVERD-26DEC2117-T42.50": 0,
    "K:KXNATGASD-26DEC2117-T3.050": 1, "K:KXNATGASD-26DEC2117-T3.100": 1, "K:KXNATGASD-26DEC2117-T3.125": 1,
    "K:KXNATGASD-26DEC2117-T3.130": 1, "K:KXNATGASD-26DEC2117-T3.135": 0, "K:KXNATGASD-26DEC2117-T3.140": 0,
    "K:KXNATGASD-26DEC2117-T3.150": 0,
}
# ladder name = "<SERIES> <MM-DD>"; the date is the SETTLE date. Event code: KXWTI closes 18:30 ET (code 18), the rest 5 PM ET (code 17).
SERIES_SPEC = {  # name: (series prefix, close code, perp, cs, settle offset from 22:00Z in seconds)
    "WTI": ("KXWTI", "18", "KXWTIFUTURE", 0.01, -9000),     # ICE settle 14:30 ET = 19:30Z (LADDERFAIR-104; not verified from the rule text)
    "BRENT": ("KXBRENTD", "17", "KXBRENTFUTURE", 0.01, 0),
    "GOLD": ("KXGOLDD", "17", "KXGOLDPERP", 0.001, 0),
    "SILVER": ("KXSILVERD", "17", "KXSILVERPERP", 0.1, 0),
    "COPPER": ("KXCOPPERD", "17", "KXCOPPERPERP", 1.0, 0),
    "NATGAS": ("KXNATGASD", "17", "KXHHGASFUTURE", 0.1, 0),
}
import argparse
ap = argparse.ArgumentParser()
ap.add_argument("--dates", default="2026-12-21", help="comma-separated settle dates (UTC calendar day of the 22:00Z close)")
ap.add_argument("--archive-tape", action="store_true", help="write the union of data/meta/perp_tape.json and the archive to research/notes/ladderfair106_tape_archive.json (the ONLY write; the live tape is a rolling 24 h window)")
ap.add_argument("--ext", action="append", default=[], help="extra public results, TICKER=0|1 (K: prefix optional); repeat")
args = ap.parse_args()
for e in args.ext:
    k, v = e.split("=")
    EXT[k if k.startswith("K:") else "K:" + k] = int(v)
LADDERS = {}
for ds in args.dates.split(","):
    d0 = datetime.strptime(ds, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    t22 = int(d0.timestamp()) + 22 * 3600
    for nm, (pre, code, perp, cs, off) in SERIES_SPEC.items():
        LADDERS["%s %s" % (nm, d0.strftime("%m-%d"))] = ("K:%s-%s%s" % (pre, d0.strftime("%y%b%d").upper(), code), perp, cs, t22 + off)
HORIZONS = [4.0, 2.0, 1.0]
MAX_SPREAD = 0.05  # a rung enters the Brier sets only with yb and ya quoted and ya - yb <= 5c


def fee_pc(p, C=100):
    """taker fee per contract: Kalshi rounds fee + position cost up to a centicent (fee schedule); here ceil(0.07*C*p*(1-p)) to 1e-4 $, / C"""
    return math.ceil(round(0.07 * C * p * (1 - p) * 1e4, 6)) / 1e4 / C


def bs_p(L, K, tau_h, vol):
    sd = vol * math.sqrt(max(tau_h, 1e-6) / HRS_YR)
    return float(norm.cdf((math.log(L / K) - 0.5 * sd * sd) / sd))


# ------------------------------------------------------------------ data
candles = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"]
tape = json.load(open(ROOT / "data/meta/perp_tape.json"))
ARCH = ROOT / "research/notes/ladderfair106_tape_archive.json"
if ARCH.exists():  # union by timestamp with the archived slice, so the 2-min tape for earlier settles survives the roll
    _a = json.load(open(ARCH))
    for k, rows_ in _a.items():
        have = {r[0] for r in tape.get(k, [])}
        tape[k] = sorted(tape.get(k, []) + [r for r in rows_ if r[0] not in have])
if args.archive_tape:
    json.dump({k: v for k, v in tape.items() if k in {s_[2] for s_ in SERIES_SPEC.values()}}, open(ARCH, "w"))
settled = json.load(open(ROOT / "data/meta/settled.json"))
frames = []
for f in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
    d = json.load(gzip.open(f))
    frames.append(d)
frames.sort(key=lambda d: d["ts"])


def vol_asof(perp, asof, days):
    """annualised per-trading-hour vol from consecutive-hour candle-close log returns, candle ts = END label, ts <= asof"""
    c = [r for r in candles[perp] if asof - days * 86400 < r[0] <= asof]
    c.sort()
    r2 = []
    for a, b in zip(c, c[1:]):
        if abs(b[0] - a[0] - 3600) < 1 and a[4] > 0 and b[4] > 0:
            r2.append(math.log(b[4] / a[4]) ** 2)
    return (math.sqrt(sum(r2) / len(r2) * HRS_YR) if r2 else float("nan")), len(r2)


def vol_tape(perp, cs, asof, hours=6.0, step=600):
    """independent second vol: realised vol of the 2-min perp TAPE ref sampled on a 10-min grid over the prior `hours` hours (no candles,
    no 7-day window); a grid pair is used only if both rows are <= 200 s old at their grid time; annualised x8760 per trading hour"""
    rows = tape[perp]
    ts = [r[0] for r in rows]
    import bisect

    def px(g):
        i = bisect.bisect_right(ts, g) - 1
        return rows[i][4] / cs if i >= 0 and g - ts[i] <= 200 else None
    r2 = []
    g = asof - hours * 3600
    while g + step <= asof:
        a, b = px(g), px(g + step)
        if a and b:
            r2.append(math.log(b / a) ** 2)
        g += step
    n = len(r2)
    return (math.sqrt(sum(r2) / n * (HRS_YR * 3600 / step)) if n else float("nan")), n


# ------------------------------------------------------------------ settlement intervals and outcomes
ev_rungs = {}
for fr in frames:
    for m in fr["markets"]:
        for nm, (ev, *_rest) in LADDERS.items():
            if m["event"] == ev:
                ev_rungs.setdefault(nm, {})[m["id"]] = m["strike"]["floor"]
known = {}
for k, v in settled.items():
    known[k] = int(v[0])
for k, v in EXT.items():
    assert k not in known or known[k] == v
    known[k] = v
interval, outcome, src = {}, {}, {}
SKIP = []
print("## 0. Settlement intervals (YES at K means S* > K strictly; NO means S* <= K)\n")
print("| ladder | highest YES strike lo | lowest NO strike hi | S* in (lo, hi] | width | known results used (L=ledger, X=external) | rungs | inferred |")
print("|---|---|---|---|---|---|---|---|")
for nm, (ev, perp, cs, st) in LADDERS.items():
    rs = ev_rungs.get(nm, {})
    kn = {i: known[i] for i in rs if i in known}
    if not any(r == 1 for r in kn.values()) or not any(r == 0 for r in kn.values()):
        print("| %s | NOT SETTLED/BRACKETED: skipped | | | | | %d | |" % (nm, len(rs)))
        SKIP.append(nm)
        continue
    lo = max(rs[i] for i, r in kn.items() if r == 1)
    hi = min(rs[i] for i, r in kn.items() if r == 0)
    assert lo < hi
    interval[nm] = (lo, hi)
    for i, K in rs.items():
        assert K <= lo or K >= hi, ("undetermined rung", i)
        outcome[i] = 1 if K <= lo else 0
        if i in kn:
            assert kn[i] == outcome[i], ("known result contradicts monotone bracket", i)
    nl = sum(1 for i in kn if i in settled)
    nx = sum(1 for i in kn if i in EXT)
    print("| %s | %s | %s | (%s, %s] | %s | L %d / X %d | %d | %d |" % (nm, lo, hi, lo, hi, round(hi - lo, 4), nl, nx, len(rs), len(rs) - len(kn)))
print()
for nm in SKIP:
    del LADDERS[nm]

# ------------------------------------------------------------------ frame selection
def frame_for(settle_ts, h):
    cands = [fr for fr in frames if fr["ts"] <= settle_ts - h * 3600 and fr["ts"] > settle_ts - h * 3600 - 3600]
    return cands[-1] if cands else None


obs = []  # rung observations
for nm, (ev, perp, cs, st) in LADDERS.items():
    for h in HORIZONS:
        fr = frame_for(st, h)
        if fr is None:
            continue
        p = fr["perps"]["P:" + perp]
        L = p["ref"] / cs
        Lmid = (p["bid"] + p["ask"]) / 2 / cs
        tau = (st - fr["ts"]) / 3600.0
        v7, n7 = vol_asof(perp, fr["ts"], 7)
        v14, n14 = vol_asof(perp, fr["ts"], 14)
        vt, nt = vol_tape(perp, cs, fr["ts"])
        for m in fr["markets"]:
            if m["event"] != ev:
                continue
            K = m["strike"]["floor"]
            yb, ya, nb, na = m.get("yb"), m.get("ya"), m.get("nb"), m.get("na")
            o = dict(ladder=nm, h=h, ts=fr["ts"], tau=tau, id=m["id"], K=K, y=outcome[m["id"]], L=L, Lmid=Lmid, v7=v7, v14=v14, vt=vt, nt=nt,
                     perp_open=p["open"], yb=yb, ya=ya, nb=nb, na=na, ybs=m.get("ybs") or 0, yas=m.get("yas") or 0)
            o["two"] = (yb is not None and ya is not None and yb > 0 and ya > 0 and ya - yb <= MAX_SPREAD + 1e-9)
            o["mid"] = (yb + ya) / 2 if o["two"] else None
            o["f7"] = bs_p(L, K, tau, v7)
            o["f14"] = bs_p(L, K, tau, v14)
            o["ft"] = bs_p(L, K, tau, vt)
            o["f7m"] = bs_p(Lmid, K, tau, v7)
            obs.append(o)

print("## 1. Frames and inputs used (latest frame at or before settle - h; tau = actual hours to settle)\n")
print("| ladder | h | frame UTC | tau h | perp ref | perp mid | perp open | V7 (n steps) | VT tape 6h (n pairs) | V14 (n steps) | rungs in frame | two-sided <=5c |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
seen = set()
for o in obs:
    key = (o["ladder"], o["h"])
    if key in seen:
        continue
    seen.add(key)
    rr = [x for x in obs if (x["ladder"], x["h"]) == key]
    cs = LADDERS[o["ladder"]][2]
    n7 = vol_asof(LADDERS[o["ladder"]][1], o["ts"], 7)[1]
    n14 = vol_asof(LADDERS[o["ladder"]][1], o["ts"], 14)[1]
    print("| %s | %g | %s | %.2f | %.4g | %.4g | %d | %.3f (%d) | %.3f (%d) | %.3f (%d) | %d | %d |" % (o["ladder"], o["h"], utc(o["ts"]), o["tau"], o["L"], o["Lmid"], o["perp_open"], o["v7"], n7, o["vt"], o["nt"], o["v14"], n14, len(rr), sum(1 for x in rr if x["two"])))
print()

# ------------------------------------------------------------------ move diagnostic
print("## 2. What the perp level did from each frame to the settle (in model sd units; uses the settlement interval, so a range)\n")
print("| ladder | h | tau | L (ref) | S* interval | ln(S*/L) range % | sd of move at V7 % | z range (V7) |")
print("|---|---|---|---|---|---|---|---|")
seen = set()
for o in obs:
    key = (o["ladder"], o["h"])
    if key in seen:
        continue
    seen.add(key)
    lo, hi = interval[o["ladder"]]
    sd = o["v7"] * math.sqrt(o["tau"] / HRS_YR)
    a, b = math.log(lo / o["L"]), math.log(hi / o["L"])
    print("| %s | %g | %.2f | %.4g | (%s, %s] | %+.2f to %+.2f | %.2f | %+.2f to %+.2f |" % (o["ladder"], o["h"], o["tau"], o["L"], lo, hi, a * 100, b * 100, sd * 100, a / sd, b / sd))
print()

# ------------------------------------------------------------------ Brier
def brier_sets(rows, which):
    """which: 'all' = two-sided rungs; 'either' = two-sided and (ladder mid or perp fair in [.05,.95])"""
    out = []
    for o in rows:
        if not o["two"]:
            continue
        if which == "either" and not (0.05 <= o["mid"] <= 0.95 or 0.05 <= o["f7"] <= 0.95):
            continue
        out.append(o)
    return out


def boot_ci(vals, B=20000):
    v = np.array(vals, float)
    n = len(v)
    idx = rng.integers(0, n, size=(B, n))
    m = v[idx].mean(axis=1)
    return float(np.percentile(m, 5)), float(np.percentile(m, 95))


print("## 3. Brier: ladder mid vs perp-implied digital (per ladder-horizon; mean over that ladder's scored rungs)\n")
print("Two independent vols: V7 (hourly candles, trailing 7 days) and VT (2-min perp tape on a 10-min grid, prior 6 h). V14 is a third, overlapping with V7, shown only as a sensitivity (D14).\n")


def pct(x):
    return "%+.4f" % x


for which in ("all", "either"):
    print("### rung set: %s (two-sided, spread <= %dc%s)\n" % (which, int(MAX_SPREAD * 100), "; ladder mid or V7 fair in [0.05, 0.95]" if which == "either" else ""))
    print("| ladder | h | n rungs | Brier ladder | Brier perp V7 | Brier perp VT | D7 = ladder - V7 | DT = ladder - VT | D14 |")
    print("|---|---|---|---|---|---|---|---|---|")
    D = {}
    for nm in LADDERS:
        for h in HORIZONS:
            rr = brier_sets([o for o in obs if o["ladder"] == nm and o["h"] == h], which)
            if not rr:
                print("| %s | %g | 0 | - | - | - | - | - | - |" % (nm, h))
                continue
            bl = np.mean([(o["mid"] - o["y"]) ** 2 for o in rr])
            b7 = np.mean([(o["f7"] - o["y"]) ** 2 for o in rr])
            bt = np.mean([(o["ft"] - o["y"]) ** 2 for o in rr])
            b14 = np.mean([(o["f14"] - o["y"]) ** 2 for o in rr])
            D[(nm, h)] = dict(d7=bl - b7, dt=bl - bt, d14=bl - b14, bl=bl, b7=b7, bt=bt, n=len(rr))
            print("| %s | %g | %d | %.4f | %.4f | %.4f | %s | %s | %s |" % (nm, h, len(rr), bl, b7, bt, pct(bl - b7), pct(bl - bt), pct(bl - b14)))
    print()
    print("Per ladder, mean over the three horizons (one number per subject):\n")
    print("| ladder | Brier ladder | Brier perp V7 | Brier perp VT | perp better (V7)? |")
    print("|---|---|---|---|---|")
    for nm in LADDERS:
        ks = [D[(nm, hh)] for hh in HORIZONS if (nm, hh) in D]
        if ks:
            print("| %s | %.4f | %.4f | %.4f | %s |" % (nm, np.mean([k["bl"] for k in ks]), np.mean([k["b7"] for k in ks]), np.mean([k["bt"] for k in ks]), "yes" if np.mean([k["d7"] for k in ks]) > 0 else "no"))
    print()
    print("Subject-level summary (each ladder is ONE subject; mean of ladder-level differences; positive = perp-implied better; 90% interval = bootstrap over ladders, which ignores the common-day factor: n days = 1):\n")
    print("| set | ladders | h | mean Brier ladder | mean Brier V7 | mean D7 | 90% CI D7 | ladders V7 better | mean DT | 90% CI DT | ladders VT better | mean D14 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for pool, lads in (("all %d" % len(LADDERS), list(LADDERS)), ("ex NATGAS (post hoc)", [n for n in LADDERS if not n.startswith("NATGAS")]), ("ex NATGAS, BRENT (post hoc)", [n for n in LADDERS if not n.startswith(("NATGAS", "BRENT"))])):
        for h in HORIZONS + ["pooled"]:
            def col(key):
                if h == "pooled":
                    return [np.mean([D[(nm, hh)][key] for hh in HORIZONS if (nm, hh) in D]) for nm in lads if any((nm, hh) in D for hh in HORIZONS)]
                return [D[(nm, h)][key] for nm in lads if (nm, h) in D]
            d7, dt, d14, bl, b7 = col("d7"), col("dt"), col("d14"), col("bl"), col("b7")
            c7, ct = boot_ci(d7), boot_ci(dt)
            SUMMARY[(which, pool, h)] = (np.mean(d7), c7, sum(1 for x in d7 if x > 0), len(d7))
            print("| %s | %d | %s | %.4f | %.4f | %s | [%s, %s] | %d of %d | %s | [%s, %s] | %d of %d | %s |" % (
                which + ", " + pool, len(d7), h, np.mean(bl), np.mean(b7), pct(np.mean(d7)), pct(c7[0]), pct(c7[1]), sum(1 for x in d7 if x > 0), len(d7),
                pct(np.mean(dt)), pct(ct[0]), pct(ct[1]), sum(1 for x in dt if x > 0), len(dt), pct(np.mean(d14))))
    print()

# ------------------------------------------------------------------ calibration
print("## 4. Calibration by price bucket (all three horizons pooled; a rung observation is NOT independent: within one ladder the outcomes are one settle value)\n")
print("Buckets on the ladder mid (two-sided <= 5c rungs). `ladders` = distinct ladders contributing; `YES rate` = realised share of rung-observations with S* > K.\n")
edges = [0, 0.05, 0.15, 0.35, 0.65, 0.85, 0.95, 1.0001]
rows = [o for o in obs if o["two"]]
print("| ladder-mid bucket | n obs | ladders | mean ladder mid | mean perp V7 fair | YES rate | ladder mid - YES rate | perp V7 - YES rate | n YES |")
print("|---|---|---|---|---|---|---|---|---|")
for a, b in zip(edges, edges[1:]):
    rr = [o for o in rows if a <= o["mid"] < b]
    if not rr:
        continue
    yr = np.mean([o["y"] for o in rr])
    print("| [%.2f, %.2f) | %d | %d | %.3f | %.3f | %.3f | %+.3f | %+.3f | %d |" % (a, min(b, 1), len(rr), len({o["ladder"] for o in rr}), np.mean([o["mid"] for o in rr]), np.mean([o["f7"] for o in rr]), yr, np.mean([o["mid"] for o in rr]) - yr, np.mean([o["f7"] for o in rr]) - yr, sum(o["y"] for o in rr)))
print()
print("Favourite-longshot cut: buy the SIDE priced at its ask (side price q) and hold to settle; mean (outcome - ask - fee) per contract, by side-price bucket.\n")
side_rows = []
for o in obs:
    if o["ya"] is not None and o["yas"] >= 1:
        side_rows.append(dict(o, side="Y", q=o["ya"], w=o["y"]))
    if o["na"] is not None and o["ybs"] >= 1:
        side_rows.append(dict(o, side="N", q=o["na"], w=1 - o["y"]))
print("| side-price bucket (ask) | n obs | ladders | wins | win rate | mean ask | mean (win - ask) c | mean fee c | mean (win - ask - fee) c | ladder-level mean net c [90% CI over ladders] |")
print("|---|---|---|---|---|---|---|---|---|---|")
sedges = [0.01, 0.10, 0.20, 0.35, 0.65, 0.80, 0.90, 0.99, 1.0001]
for a, b in zip(sedges, sedges[1:]):
    rr = [o for o in side_rows if a <= o["q"] < b]
    if not rr:
        continue
    net = [o["w"] - o["q"] - fee_pc(o["q"]) for o in rr]
    per_l = [np.mean([o["w"] - o["q"] - fee_pc(o["q"]) for o in rr if o["ladder"] == nm]) for nm in LADDERS if any(o["ladder"] == nm for o in rr)]
    ci = boot_ci(per_l) if len(per_l) > 1 else (float("nan"), float("nan"))
    print("| [%.2f, %.2f) | %d | %d | %d | %.3f | %.3f | %+.2f | %.2f | %+.2f | %+.2f [%+.2f, %+.2f] |" % (
        a, min(b, 1), len(rr), len({o["ladder"] for o in rr}), sum(o["w"] for o in rr), np.mean([o["w"] for o in rr]), np.mean([o["q"] for o in rr]),
        100 * np.mean([o["w"] - o["q"] for o in rr]), 100 * np.mean([fee_pc(o["q"]) for o in rr]), 100 * np.mean(net), 100 * np.mean(per_l), 100 * ci[0], 100 * ci[1]))
print()

# ------------------------------------------------------------------ null simulation
print("## 4b. Is the day's favourite/longshot pattern extreme if the ladder itself were calibrated? (cluster-level simulation)\n")
print("Null: each ladder's settle is drawn from that ladder's OWN two-sided mids at that horizon (monotone-fixed, one uniform u per ladder: rung YES iff mid > u). Statistic: for side-asks >= 0.80 (favourites) and <= 0.20 (longshots) at taker price, the mean of (outcome - ask - fee) per ladder, then the mean over the 6 ladders. 20,000 draws; ladders drawn independently (they are not: the real day shares a common factor, so these p-values are too small); horizons simulated separately.\n")
print("| h | bucket | observed (c/ct) | null mean (c/ct) | null 5-95% | share of null draws >= observed | share <= observed |")
print("|---|---|---|---|---|---|---|")
rng2 = np.random.default_rng(1060)
for h in HORIZONS:
    per = {}
    for nm in LADDERS:
        rr = sorted([o for o in obs if o["ladder"] == nm and o["h"] == h and o["two"]], key=lambda o: o["K"])
        if len(rr) < 3:
            continue
        mids = np.minimum.accumulate(np.array([o["mid"] for o in rr]))
        rows_ = []
        for i, o in enumerate(rr):
            if o["ya"] and o["yas"] >= 1:
                rows_.append((i, "Y", o["ya"]))
            if o["na"] and o["ybs"] >= 1:
                rows_.append((i, "N", o["na"]))
        per[nm] = (rr, mids, rows_)

    def stat(yfun, lo_, hi_):
        vals = []
        for nm, (rr, mids, rows_) in per.items():
            xs = []
            for i, side, q in rows_:
                if lo_ <= q <= hi_:
                    y = yfun(nm, i)
                    xs.append((y if side == "Y" else 1 - y) - q - fee_pc(q))
            if xs:
                vals.append(np.mean(xs))
        return np.mean(vals) if vals else float("nan")
    for label, lo_, hi_ in (("favourites ask >= 0.80", 0.80, 0.99), ("longshots ask <= 0.20", 0.01, 0.20)):
        obs_v = stat(lambda nm, i: per[nm][0][i]["y"], lo_, hi_)
        draws = []
        for _ in range(20000):
            u = {nm: rng2.random() for nm in per}
            draws.append(stat(lambda nm, i: 1 if per[nm][1][i] > u[nm] else 0, lo_, hi_))
        draws = np.array(draws)
        print("| %g | %s | %+.2f | %+.2f | [%+.2f, %+.2f] | %.3f | %.3f |" % (h, label, 100 * obs_v, 100 * np.nanmean(draws), 100 * np.nanpercentile(draws, 5), 100 * np.nanpercentile(draws, 95), np.mean(draws >= obs_v - 1e-12), np.mean(draws <= obs_v + 1e-12)))
print()

# ------------------------------------------------------------------ bot
print("## 5. The fair-from-perp taker bot scored against outcomes\n")
print("Rule: at each of the three horizon frames, for every rung with a quoted ask and top-of-book ask size >= 1 contract, buy any side with")
print("edge = perp fair(side) - ask - taker fee, if edge >= margin m under the vol rule. Vol rules: V7, VT, or ROBUST = the worse of the two independent vols (edge computed at the vol that gives the smaller edge).")
print("Each (rung, side) is bought once, at the first horizon where it qualifies, 1 contract. P&L = outcome - ask - fee. Margins 0c/3c/5c/8c are a fixed grid taken from earlier notes (3c: P1-01 margin; 5c: P6 edge_min), not chosen on outcomes.\n")


def run_bot(m, rule, ladders=None):
    bought = {}
    trades = []
    for h in HORIZONS:
        for o in obs:
            if o["h"] != h or (ladders and o["ladder"] not in ladders):
                continue
            for side in ("Y", "N"):
                if side == "Y":
                    ask, size = o["ya"], o["yas"]
                else:
                    ask, size = o["na"], o["ybs"]
                if ask is None or ask <= 0 or ask >= 1 or size < 1:
                    continue
                fs = {"V7": [o["f7"]], "VT": [o["ft"]], "ROBUST": [o["f7"], o["ft"]]}[rule]
                if side == "N":
                    fs = [1 - f for f in fs]
                edge = min(fs) - ask - fee_pc(ask)
                key = (o["id"], side)
                if edge >= m and key not in bought:
                    w = o["y"] if side == "Y" else 1 - o["y"]
                    bought[key] = 1
                    trades.append(dict(ladder=o["ladder"], id=o["id"], side=side, h=h, ask=ask, edge=edge, pnl=w - ask - fee_pc(ask), w=w, tau=o["tau"]))
    return trades


print("| rule | margin | trades | ladders traded | stated edge at fill c/ct | realised net c/ct (pooled) | ladder-level mean net c/ct | 90% CI over ladders c | ladders with net > 0 | $ net (1 ct/rung) |")
print("|---|---|---|---|---|---|---|---|---|---|")
BOT = {}
for rule in ("V7", "VT", "ROBUST"):
    for m in (0.0, 0.03, 0.05, 0.08):
        tr = run_bot(m, rule)
        BOT[(rule, m)] = tr
        if not tr:
            print("| %s | %dc | 0 | 0 | - | - | - | - | - | - |" % (rule, m * 100))
            continue
        lad = sorted({t["ladder"] for t in tr})
        per = [np.mean([t["pnl"] for t in tr if t["ladder"] == nm]) for nm in lad]
        ci = boot_ci(per) if len(per) > 1 else (float("nan"), float("nan"))
        print("| %s | %dc | %d | %d | %+.2f | %+.2f | %+.2f | [%+.2f, %+.2f] | %d of %d | %+.2f |" % (
            rule, m * 100, len(tr), len(lad), 100 * np.mean([t["edge"] for t in tr]), 100 * np.mean([t["pnl"] for t in tr]), 100 * np.mean(per), 100 * ci[0], 100 * ci[1],
            sum(1 for x in per if x > 0), len(per), sum(t["pnl"] for t in tr)))
print()
print("Per-ladder detail of the ROBUST rule at 5c and at 0c (trades, wins, stated edge, realised net):\n")
print("| margin | ladder | trades | sides (Y/N) | wins | stated edge c/ct | realised net c/ct | $ net |")
print("|---|---|---|---|---|---|---|---|")
for m in (0.05, 0.0):
    for nm in LADDERS:
        tr = [t for t in BOT[("ROBUST", m)] if t["ladder"] == nm]
        if not tr:
            print("| %dc | %s | 0 | - | - | - | - | - |" % (m * 100, nm))
            continue
        print("| %dc | %s | %d | %d/%d | %d | %+.2f | %+.2f | %+.2f |" % (m * 100, nm, len(tr), sum(1 for t in tr if t["side"] == "Y"), sum(1 for t in tr if t["side"] == "N"), sum(t["w"] for t in tr),
                                                                         100 * np.mean([t["edge"] for t in tr]), 100 * np.mean([t["pnl"] for t in tr]), sum(t["pnl"] for t in tr)))
print()
print("Trade list, ROBUST rule at 5c margin:\n")
print("| ladder | rung | side | h | tau | ask | stated edge c | outcome (side wins) | net c |")
print("|---|---|---|---|---|---|---|---|---|")
for t in BOT[("ROBUST", 0.05)]:
    print("| %s | %s | %s | %g | %.2f | %.2f | %+.1f | %d | %+.1f |" % (t["ladder"], t["id"].split("-")[-1], t["side"], t["h"], t["tau"], t["ask"], 100 * t["edge"], t["w"], 100 * t["pnl"]))
print()
for label, excl in (("POST-HOC: ex NATGAS", ("NATGAS",)), ("POST-HOC: ex NATGAS and BRENT", ("NATGAS", "BRENT"))):
    keep = [nm for nm in LADDERS if not nm.startswith(excl)]
    for m in (0.0, 0.05):
        tr = run_bot(m, "ROBUST", ladders=keep)
        if not tr:
            print("%s, ROBUST %dc: 0 trades" % (label, m * 100))
            continue
        lad = sorted({t["ladder"] for t in tr})
        per = [np.mean([t["pnl"] for t in tr if t["ladder"] == nm]) for nm in lad]
        print("%s, ROBUST %dc: %d trades on %d ladders, pooled net %+.2f c/ct, ladder-mean %+.2f c/ct, ladders > 0: %d of %d" % (label, m * 100, len(tr), len(lad), 100 * np.mean([t["pnl"] for t in tr]), 100 * np.mean(per), sum(1 for x in per if x > 0), len(per)))
print()

# ------------------------------------------------------------------ basis
print("## 6. Settlement-source basis: perp ref / mid at the settle instant vs the settled interval\n")
print("Tape row = last 2-min row with ts <= settle (ts is the engine's fetch time; +-1 min of timing noise = about $0.2 gold, $0.05 Brent). `basis range` = level - S* over S* in (lo, hi] (a range because only the interval is known).\n")
print("| ladder | settle UTC | tape row | perp ref | perp mid | S* in | ref - S* range | mid - S* range | ref outside interval by | rungs the ref would resolve wrongly | of rungs | ref outside, in 1h sd (V7) |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
BAS = {}
for nm, (ev, perp, cs, st) in LADDERS.items():
    rows_ = [r for r in tape[perp] if r[0] <= st]
    r = rows_[-1]
    ref, mid = r[4] / cs, (r[1] + r[2]) / 2 / cs
    lo, hi = interval[nm]
    outside = 0.0 if lo < ref <= hi else (ref - hi if ref > hi else ref - lo)
    wrong = sum(1 for i, K in ev_rungs[nm].items() if (ref > K) != bool(outcome[i]))
    v7 = vol_asof(perp, st - 3600, 7)[0]
    sd1h = ref * v7 * math.sqrt(1 / HRS_YR)
    BAS[nm] = (ref, mid, lo, hi, outside, wrong, sd1h)
    print("| %s | %s | %s (age %ds) | %.6g | %.6g | (%s, %s] | %+.4g to %+.4g | %+.4g to %+.4g | %s | %d | %d | %s |" % (
        nm, utc(st, "%H:%M:%S"), utc(r[0], "%H:%M:%S"), st - r[0], ref, mid, lo, hi, ref - hi, ref - lo, mid - hi, mid - lo,
        "inside" if outside == 0 else "%+.4g (%.2f%%)" % (outside, 100 * outside / ref), wrong, len(ev_rungs[nm]), ("%.1f" % (abs(outside) / sd1h)) if outside else "0"))
print()
print("Ladder centre (the strike where the YES mid crosses 0.5, linear between adjacent rungs quoted both sides with spread <= 10c) at the last frame before the settle vs the settled interval and vs the perp ref in the same frame:\n")
print("| ladder | last frame UTC | tau h | ladder centre | perp ref (same frame) | ref - centre | centre vs S* interval | ref vs S* interval (same frame) |")
print("|---|---|---|---|---|---|---|---|")
for nm, (ev, perp, cs, st) in LADDERS.items():
    fr = [f for f in frames if f["ts"] <= st - 600][-1]  # at least 10 min before the settle
    rs = sorted([(m["strike"]["floor"], (m["yb"] + m["ya"]) / 2) for m in fr["markets"] if m["event"] == ev and m.get("yb") and m.get("ya") and m["ya"] - m["yb"] <= 0.10 + 1e-9])
    cen = None
    for (k1, p1), (k2, p2) in zip(rs, rs[1:]):
        if p1 >= 0.5 > p2:
            cen = k1 + (p1 - 0.5) / (p1 - p2) * (k2 - k1)
            break
    ref = fr["perps"]["P:" + perp]["ref"] / cs
    lo, hi = interval[nm]
    cs_txt = "n/a" if cen is None else ("inside" if lo < cen <= hi else "%+.4g" % (cen - (hi if cen > hi else lo)))
    rf_txt = "inside" if lo < ref <= hi else "%+.4g" % (ref - (hi if ref > hi else lo))
    print("| %s | %s | %.2f | %s | %.4g | %s | %s | %s |" % (nm, utc(fr["ts"], "%H:%M:%S"), (st - fr["ts"]) / 3600, "n/a" if cen is None else "%.4g" % cen, ref, "n/a" if cen is None else "%+.4g" % (ref - cen), cs_txt, rf_txt))
print()

# ------------------------------------------------------------------ power
print("## 6b. What a sample of this kind can detect (order of magnitude, from the 5-6 ladder-level numbers above; the sd itself is estimated from n = 5-6)\n")
print("| quantity | sd across ladders | n ladder-days | minimum detectable mean, one-sided 5%, if ladder-days were independent | same, if the unit is the DATE (5 series per date co-move; n dates = n/5) |")
print("|---|---|---|---|---|")
for lab, tr in (("ROBUST 5c net c/ct per ladder", BOT[("ROBUST", 0.05)]), ("ROBUST 0c net c/ct per ladder", BOT[("ROBUST", 0.0)])):
    lad = sorted({t["ladder"] for t in tr})
    per = np.array([100 * np.mean([t["pnl"] for t in tr if t["ladder"] == nm]) for nm in lad])
    sd = per.std(ddof=1)
    for n in (20, 35):
        print("| %s (n=%d ladders now) | %.1f | %d | %.1f c | %.1f c |" % (lab, len(lad), sd, n, 1.645 * sd / math.sqrt(n), 1.645 * sd / math.sqrt(n / 5)))
print()

# ------------------------------------------------------------------ centre error
print("## 7. Who was closer to the settle, the ladder or the perp ref? (centre error in sd units; 0 if inside the settled interval)\n")
print("Ladder centre = strike where the YES mid crosses 0.5, linear between adjacent rungs with quotes on both sides and spread <= 10c. Error = distance from the centre (or the perp ref) to the nearest edge of S* in (lo, hi], in model sd of the move from the frame to the settle (V7). Positive-signed distance = level above the interval.\n")
print("| ladder | h | tau | ladder centre | perp ref | S* in | centre err (level) | ref err (level) | centre err sd | ref err sd | closer |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
CLOSER = {"ladder": 0, "ref": 0, "tie": 0}
for nm, (ev, perp, cs, st) in LADDERS.items():
    for h in HORIZONS:
        fr = frame_for(st, h)
        rs = sorted([(m["strike"]["floor"], (m["yb"] + m["ya"]) / 2) for m in fr["markets"] if m["event"] == ev and m.get("yb") and m.get("ya") and m["ya"] - m["yb"] <= 0.10 + 1e-9])
        cen = None
        for (k1, p1), (k2, p2) in zip(rs, rs[1:]):
            if p1 >= 0.5 > p2:
                cen = k1 + (p1 - 0.5) / (p1 - p2) * (k2 - k1)
                break
        ref = fr["perps"]["P:" + perp]["ref"] / cs
        tau = (st - fr["ts"]) / 3600
        lo, hi = interval[nm]
        v7 = vol_asof(perp, fr["ts"], 7)[0]
        sd = ref * v7 * math.sqrt(tau / HRS_YR)

        def err(x):
            return 0.0 if lo < x <= hi else (x - hi if x > hi else x - lo)
        if cen is None:
            print("| %s | %g | %.2f | n/a (no 0.5 crossing) | %.4g | (%s, %s] | n/a | %+.4g | n/a | %+.2f | n/a |" % (nm, h, tau, ref, lo, hi, err(ref), err(ref) / sd))
            continue
        ec, er = err(cen), err(ref)
        who = "tie" if abs(abs(ec) - abs(er)) < 1e-12 else ("ladder" if abs(ec) < abs(er) else "ref")
        CLOSER[who] += 1
        print("| %s | %g | %.2f | %.4g | %.4g | (%s, %s] | %+.4g | %+.4g | %+.2f | %+.2f | %s |" % (nm, h, tau, cen, ref, lo, hi, ec, er, ec / sd, er / sd, who))
print("\nCloser to the settle: ladder centre %d, perp ref %d, tie (both inside) %d, of the %d ladder-horizons with a 0.5 crossing.\n" % (CLOSER["ladder"], CLOSER["ref"], CLOSER["tie"], sum(CLOSER.values())))

print("## 8. Size of the basis in cents of fair for an at-the-money rung 1 h before the settle (V7)\n")
print("| ladder | ref outside S* interval by | in 1h sd | ATM digital moves about 39.9c per 1 sd of level | verdict |")
print("|---|---|---|---|---|")
for nm, (ev, perp, cs, st) in LADDERS.items():
    ref, mid, lo, hi, outside, wrong, sd1h = BAS[nm]
    z = abs(outside) / sd1h
    print("| %s | %s | %.2f | %s | %s |" % (nm, "inside" if outside == 0 else "%+.4g" % outside, z, "0 c" if outside == 0 else "%.0f c (of a 50 c ATM price)" % min(50, 39.9 * z), "ref within interval" if outside == 0 else "ref fails the settle"))
print()
print("Sample size, plainly: %d ladders on %d settle date(s) (%s); metals co-move and WTI/Brent co-move, so the number of independent draws is below the ladder count; n days = %d." % (len(LADDERS), len(args.dates.split(",")), args.dates, len(args.dates.split(","))))
