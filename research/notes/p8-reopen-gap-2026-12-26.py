#!/usr/bin/env python3
"""P8 (flow / market making) research: what does the CME REOPEN do to a held commodity-ladder rung?  (read-only on data/)

Question (task brief): desk P8's probe bot P8-05 holds lots filled while the futures are shut THROUGH the Sunday 23:00Z reopen.
For every weekend (Friday 2026-10-30 onward) and ladder series, compare each rung's YES mid at PRE (last frame at or before
Friday 22:00Z) with POST (first frame at or after Monday 00:30Z = Sunday 23:30Z + 1 h; variant V2330 = first frame at or after
Sunday 23:30Z).  Everything in the report is printed by this script.

Data: engine.panel only.  history_frames (hourly candle frames, ts = END of the hour, yb/ya = closing best bid/ask of that hour,
only markets that traded in that hour, sizes 0, no perps) for 2026-10-29 .. 2026-12-19 04:00Z and panel.frames (recorded,
about every 30 min, all active markets, with perps) from 2026-12-19 23:36Z.  data/cache/perp_candles.json for the perps
(candle ts = END of the hour: the Fri 22:00 candle is the last hour before the 22:00Z close, the Mon 00:00 candle the first
hour after the Sunday 23:00Z reopen).

Definitions (fixed before the numbers were read):
  rung quoted     0 < yb <= ya < 1 (both sides present, not crossed) in the frame; mid = (yb+ya)/2.
  event open      the market's `close` is later than the POST frame's ts, and the rung is quoted at both PRE and POST.
  buckets (PRE mid)  near 0.40-0.60 | shoulder 0.15-0.40 and 0.60-0.85 | wing 0.03-0.15 and 0.85-0.97 (lower bound inclusive
                     except the near bucket which is closed both ends; a mid below 0.03 or above 0.97 is outside every bucket).
  cluster         (weekend, event); rungs of one event nest, so one cluster is one bet.  Bootstrap: resample clusters with
                  replacement, 4000 draws, numpy default_rng(826) re-created per cell, statistic = mean over all rungs of the
                  resampled clusters, percentile 95% interval.  A cell with < 10 clusters is labelled 'uninformative'.
  maker cost      the hypothetical P8-05 bid: buy the held side at PRE mid - 2c (YES: pre_mid-2c; NO: (1-pre_mid)-2c), hold through
                  POST, unconditional on a fill (no fill model, no adverse selection of the fill, no fees).
                  P&L mid-marked = value at POST mid - entry; bid-marked = value at the POST best bid of the held side - entry
                  (YES bid = yb, NO bid = 1-ya).  'cost' = -P&L (cents per contract, positive = loss).
  ladder centre   strike where the YES mid of the common 'greater' rungs crosses 0.50 (first crossing, linear interpolation,
                  rung pair no wider than 2x the median rung spacing).  Moved = |c_POST - c_PRE| > 1 median rung spacing.
Variants: PRIMARY (spec), SUN22 (PRE = last frame <= SUNDAY 22:00Z, POST as PRIMARY: the reopen alone, and the only variant that
reaches the Dec 18 weekend and the weekly events, which open after Friday's close), V2330 (POST = first frame >= Sun 23:30Z), ASOF (per-market latest quote within 6 h before PRE and
earliest quote within 3 h after Mon 00:30Z: more rungs on the sparse hourly history, but stale quotes), SPREAD10 (PRIMARY with
spread <= 10c at both PRE and POST).

Run (any cwd):  python3 -I research/notes/p8-reopen-gap-2026-12-26.py > research/notes/p8-reopen-gap-2026-12-26.out.txt
"""
import bisect
import collections
import datetime as dt
import json
import math
import re
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from engine import panel  # noqa: E402

DATA = "data"
UTC = dt.timezone.utc
START = dt.datetime(2026, 10, 29, tzinfo=UTC).timestamp()
MAIN = ["KXWTI", "KXWTIW", "KXBRENTD", "KXBRENTW", "KXCOPPERD", "KXCOPPERW", "KXNATGASD", "KXGOLDD", "KXSILVERD"]
EXTRA = ["KXNATGASW", "KXGOLDW", "KXSILVERW"]
ALLS = MAIN + EXTRA
ENERGY = ["KXWTI", "KXWTIW", "KXBRENTD", "KXBRENTW"]
PERP = {"KXWTI": "KXWTIFUTURE", "KXWTIW": "KXWTIFUTURE", "KXBRENTD": "KXBRENTFUTURE", "KXBRENTW": "KXBRENTFUTURE",
        "KXCOPPERD": "KXCOPPERPERP", "KXCOPPERW": "KXCOPPERPERP", "KXNATGASD": "KXHHGASFUTURE", "KXNATGASW": "KXHHGASFUTURE",
        "KXGOLDD": "KXGOLDPERP", "KXGOLDW": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP", "KXSILVERW": "KXSILVERPERP"}
BUCKETS = ["near", "shoulder", "wing"]
DRAWS, SEED, MIN_CLUSTERS = 4000, 826, 10
EDGE_C = 2.0          # the resting bid sits this far under the PRE mid


def U(t):
    return dt.datetime.fromtimestamp(t, UTC).strftime("%a %m-%d %H:%M")


def utc(y, m, d, hh=0, mm=0):
    return dt.datetime(y, m, d, hh, mm, tzinfo=UTC).timestamp()


def fridays():
    d = dt.date(2026, 10, 30)
    out = []
    while d <= dt.date(2026, 12, 25):
        out.append(d)
        d += dt.timedelta(days=7)
    return out


def bucket_of(mid):
    m = round(mid, 6)
    if 0.40 <= m <= 0.60:
        return "near"
    if 0.15 <= m < 0.40 or 0.60 < m <= 0.85:
        return "shoulder"
    if 0.03 <= m < 0.15 or 0.85 < m <= 0.97:
        return "wing"
    return None


def quote(m):
    yb, ya = m.get("yb"), m.get("ya")
    if yb is None or ya is None:
        return None, "one-sided"
    if yb <= 0 or ya >= 1:
        return None, "zero-bid-or-ask-at-1"
    if yb > ya:
        return None, "crossed"
    return (yb, ya), None


# ----------------------------------------------------------------------------------------------- load frames
WEEKS = {}
for fr in fridays():
    f0 = dt.datetime(fr.year, fr.month, fr.day, tzinfo=UTC).timestamp()
    WEEKS[fr] = {"pre_t": f0 + 22 * 3600, "sun_t": f0 + 2 * 86400 + 22 * 3600, "post_t": f0 + 3 * 86400 + 1800, "p23_t": f0 + 2 * 86400 + 23 * 3600 + 1800,
                 "frames": []}
ALL_TS = []          # (ts, src, n_markets)
DEFECTS = collections.Counter()
SERIES_SEEN = collections.defaultdict(lambda: [None, None, 0])
EVENTS_SEEN = collections.defaultdict(set)
REF = collections.defaultdict(list)       # perp id -> [(ts, ref, ref_ts)] recorded frames


CTRLF = collections.defaultdict(list)       # (date, kind) -> frames 12:30-17:30Z of a Saturday (SAT: shut) or Tue/Wed/Thu (MIDWEEK: open)


def control_key(ts):
    d = dt.datetime.fromtimestamp(ts, UTC)
    hr = d.hour + d.minute / 60
    if 12.5 <= hr <= 17.5 and d.weekday() in (1, 2, 3, 5) and ts >= START:
        return (d.date(), "SAT" if d.weekday() == 5 else "MIDWEEK")
    return None


def window_of(ts):
    for fr, w in WEEKS.items():
        if w["pre_t"] - 6 * 3600 <= ts <= w["pre_t"] or w["sun_t"] - 6 * 3600 <= ts <= w["post_t"] + 3 * 3600:
            return fr
    return None


def ingest(it, src):
    for f in it:
        ts = f["ts"]
        ALL_TS.append((ts, src, len(f["markets"]), f.get("ok")))
        if src == "rec":
            for pid, q in (f.get("perps") or {}).items():
                REF[pid].append((ts, q.get("ref"), q.get("ref_ts"), q.get("bid"), q.get("ask")))
        keep = {}
        for m in f["markets"]:
            s = m.get("series")
            if s not in ALLS:
                continue
            st = SERIES_SEEN[s]
            st[0] = ts if st[0] is None else min(st[0], ts)
            st[1] = ts if st[1] is None else max(st[1], ts)
            st[2] += 1
            EVENTS_SEEN[s].add(m["event"])
        wk = window_of(ts)
        ck = control_key(ts)
        if wk is None and ck is None:
            continue
        for m in f["markets"]:
            s = m.get("series")
            if s not in ALLS:
                continue
            q, why = quote(m)
            sk = m.get("strike") or {}
            keep[m["id"]] = {"raw": (m.get("yb"), m.get("ya")), "s": s, "ev": m["event"], "close": m.get("close"), "q": q, "why": why, "st": sk.get("type"),
                             "k": sk.get("floor") if sk.get("floor") is not None else sk.get("cap")}
        rec_ = {"ts": ts, "src": src, "ok": f.get("ok"), "n": len(f["markets"]), "mk": keep}
        if wk is not None:
            WEEKS[wk]["frames"].append(rec_)
        if ck is not None:
            CTRLF[ck].append(rec_)


ingest(panel.history_frames(DATA, start=START), "hist")
ingest(panel.frames(DATA, start=START), "rec")
ALL_TS.sort()
for w in WEEKS.values():
    w["frames"].sort(key=lambda x: x["ts"])
print("frames: %d total (%d hist, %d rec) %s .. %s" % (len(ALL_TS), sum(1 for a in ALL_TS if a[1] == "hist"),
      sum(1 for a in ALL_TS if a[1] == "rec"), U(ALL_TS[0][0]), U(ALL_TS[-1][0])))


# ----------------------------------------------------------------------------------------------- frame choice
def pick_pre(w, key="pre_t"):
    c = [f for f in w["frames"] if f["ts"] <= w[key]]
    return c[-1] if c else None


def pick_post(w, t):
    c = [f for f in w["frames"] if f["ts"] >= t]
    return c[0] if c else None


VARIANTS = ["PRIMARY", "SUN22", "V2330", "ASOF", "SPREAD10"]
PAIRS = {v: [] for v in VARIANTS}        # rung dicts (two-sided at PRE and POST)
RAWP = {"PRIMARY": [], "SUN22": []}      # rungs two-sided at PRE with ANY POST record (for the bid-marked table)
CHOSEN = []                              # diagnostics per weekend
PICK = {}                                # (variant, weekend) -> (pre ts, post ts)
NOPOST = []


def build(w, fr, prefr, postfr, variant):
    out, raw = [], []
    for i in sorted(set(prefr["mk"]) & set(postfr["mk"])):
        a, b = prefr["mk"][i], postfr["mk"][i]
        if b["close"] is None or not b["close"] > postfr["ts"]:
            DEFECTS[(variant, "rung dropped: event closes at or before POST")] += 1
            continue
        if a["q"] is not None:
            raw.append({"wk": fr, "s": a["s"], "ev": a["ev"], "i": i, "pre": a["q"], "postraw": b["raw"]})
        if a["q"] is None or b["q"] is None:
            DEFECTS[(variant, "rung dropped: %s at PRE / %s at POST" % (a["why"] or "ok", b["why"] or "ok"))] += 1
            continue
        out.append({"wk": fr, "s": a["s"], "ev": a["ev"], "i": i, "st": a["st"], "k": a["k"], "pre": a["q"], "post": b["q"],
                    "tpre": prefr["ts"], "tpost": postfr["ts"], "close": b["close"]})
    return out, raw


def build_asof(w, fr, variant):
    pre_fr = [f for f in w["frames"] if w["pre_t"] - 6 * 3600 <= f["ts"] <= w["pre_t"]]
    post_fr = [f for f in w["frames"] if w["post_t"] <= f["ts"] <= w["post_t"] + 3 * 3600]
    lastpre, firstpost = {}, {}
    for f in pre_fr:                   # ascending: later overwrite earlier
        for i, m in f["mk"].items():
            if m["q"]:
                lastpre[i] = (m, f["ts"])
    for f in reversed(post_fr):        # descending: earlier overwrite later
        for i, m in f["mk"].items():
            if m["q"]:
                firstpost[i] = (m, f["ts"])
    out = []
    for i in sorted(set(lastpre) & set(firstpost)):
        (a, ta), (b, tb) = lastpre[i], firstpost[i]
        if b["close"] is None or not b["close"] > tb:
            continue
        out.append({"wk": fr, "s": a["s"], "ev": a["ev"], "i": i, "st": a["st"], "k": a["k"], "pre": a["q"], "post": b["q"],
                    "tpre": ta, "tpost": tb, "close": b["close"]})
    return out


for fr, w in WEEKS.items():
    pre, sun, post, p23 = pick_pre(w), pick_pre(w, "sun_t"), pick_post(w, w["post_t"]), pick_post(w, w["p23_t"])
    CHOSEN.append((fr, pre, sun, post, p23))
    if post is None or post["ts"] > w["post_t"] + 3 * 3600:
        NOPOST.append(fr)
        continue
    if pre is not None and pre["ts"] >= w["pre_t"] - 2 * 3600:
        PAIRS["PRIMARY"], RAWP["PRIMARY"] = [x + y for x, y in zip((PAIRS["PRIMARY"], RAWP["PRIMARY"]), build(w, fr, pre, post, "PRIMARY"))]
        PICK[("PRIMARY", fr)] = (pre["ts"], post["ts"])
        PAIRS["ASOF"] += build_asof(w, fr, "ASOF")
        if p23 is not None and p23["ts"] <= w["p23_t"] + 3 * 3600:
            PAIRS["V2330"] += build(w, fr, pre, p23, "V2330")[0]
    if sun is not None and sun["ts"] >= w["sun_t"] - 2 * 3600:
        PAIRS["SUN22"], RAWP["SUN22"] = [x + y for x, y in zip((PAIRS["SUN22"], RAWP["SUN22"]), build(w, fr, sun, post, "SUN22"))]
        PICK[("SUN22", fr)] = (sun["ts"], post["ts"])
for r in PAIRS["PRIMARY"]:
    if (r["pre"][1] - r["pre"][0]) <= 0.10 and (r["post"][1] - r["post"][0]) <= 0.10:
        PAIRS["SPREAD10"].append(r)

# controls: the same PRE -> POST measurement over a 3 h window with NO reopen in it: Saturday 14:00 -> 16:30+ (futures shut, ladders trade) and Tue/Wed/Thu
# 14:00 -> 16:30+ (futures open).  Gives the noise floor of a mid change (bid-ask bounce, ordinary news, time decay) to compare the reopen with.
CTRL = {"SAT": [], "MIDWEEK": []}
CTRL_DAYS = {"SAT": set(), "MIDWEEK": set()}
for (day, kind), frs in sorted(CTRLF.items(), key=lambda x: (str(x[0][0]), x[0][1])):
    frs.sort(key=lambda x: x["ts"])
    t0 = dt.datetime(day.year, day.month, day.day, tzinfo=UTC).timestamp()
    pre_c = [x for x in frs if x["ts"] <= t0 + 14 * 3600]
    post_c = [x for x in frs if x["ts"] >= t0 + 16.5 * 3600]
    if not pre_c or not post_c or pre_c[-1]["ts"] < t0 + 13 * 3600 or post_c[0]["ts"] > t0 + 17.5 * 3600:
        continue
    rr_, _ = build(None, day, pre_c[-1], post_c[0], kind)
    if kind == "MIDWEEK":          # match the reopen's time to close (Monday events: about 20 h): keep events with 12-30 h left
        rr_ = [r for r in rr_ if 12 * 3600 <= r["close"] - r["tpost"] <= 30 * 3600]
    CTRL[kind] += rr_
    CTRL_DAYS[kind].add(day)

# ----------------------------------------------------------------------------------------------- stats
METRICS = ["abs", "dm", "advY", "advN", "cYm", "cYb", "cNm", "cNb", "abs>1c", "abs>2c"]


def rung_vals(r):
    pm = (r["pre"][0] + r["pre"][1]) / 2 * 100
    qm = (r["post"][0] + r["post"][1]) / 2 * 100
    dm = qm - pm
    yes_entry, no_entry = pm - EDGE_C, (100 - pm) - EDGE_C
    pnl_ym = qm - yes_entry
    pnl_yb = r["post"][0] * 100 - yes_entry
    pnl_nm = (100 - qm) - no_entry
    pnl_nb = (100 - r["post"][1] * 100) - no_entry
    return [abs(dm), dm, max(-dm, 0.0), max(dm, 0.0), -pnl_ym, -pnl_yb, -pnl_nm, -pnl_nb, 1.0 if abs(dm) > 1 else 0.0, 1.0 if abs(dm) > 2 else 0.0], pm


def cells(rungs, series_list, bucket, by_weekend=False):
    """-> {cluster: [metric vectors]}; cluster = (weekend, event), or (weekend, '*') with by_weekend."""
    cl = collections.defaultdict(list)
    for r in rungs:
        if r["s"] not in series_list:
            continue
        v, pm = rung_vals(r)
        b = bucket_of(pm / 100)
        if bucket != "all" and b != bucket:
            continue
        if b is None:
            continue
        cl[(r["wk"], "*" if by_weekend else r["ev"])].append(v)
    return cl


def boot(cl):
    keys = sorted(cl, key=lambda k: (str(k[0]), k[1]))
    k = len(keys)
    if k == 0:
        return None
    S = np.array([np.sum(cl[x], axis=0) for x in keys])
    C = np.array([len(cl[x]) for x in keys], float)
    allv = np.array([v for x in keys for v in cl[x]])
    mean = allv.mean(axis=0)
    sd = allv.std(axis=0, ddof=1) if len(allv) > 1 else np.full(allv.shape[1], np.nan)
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, k, size=(DRAWS, k))
    bm = S[idx].sum(axis=1) / C[idx].sum(axis=1)[:, None]
    lo, hi = np.percentile(bm, [2.5, 97.5], axis=0)
    wk = {x[0] for x in keys}
    ev = {x[1] for x in keys}
    return {"wk": len(wk), "ev": len(ev), "cl": k, "n": len(allv), "mean": mean, "sd": sd, "lo": lo, "hi": hi}


def lab(b):
    return " **uninformative** (<%d clusters)" % MIN_CLUSTERS if b["cl"] < MIN_CLUSTERS else ""


def f(x, d=2):
    return "nan" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%.*f" % (d, x))


def ci(b, j, d=2):
    return "%s [%s, %s]" % (f(b["mean"][j], d), f(b["lo"][j], d), f(b["hi"][j], d))


GROUPS = [(s, [s]) for s in MAIN] + [("ENERGY (KXWTI*,KXBRENT*)", ENERGY), ("ALL main", MAIN)] + [(s, [s]) for s in EXTRA]


def table_abs(rungs, title):
    print("\n### %s -- absolute YES-mid change, cents (rung-level mean and SD; 95%% cluster-bootstrap interval of the mean)" % title)
    print("| series | bucket | weekends | events | clusters | rungs | mean abs | SD abs | 95% CI of mean (clusters = weekend,event) | 95% CI with WEEKEND as the cluster (a stricter test: all commodities and nested daily events of one weekend share the gap) | flag |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    res = {}
    for name, sl in GROUPS:
        for bk in BUCKETS:
            b = boot(cells(rungs, sl, bk))
            res[(name, bk)] = b
            if b is None:
                print("| %s | %s | 0 | 0 | 0 | 0 | - | - | - | - | no data |" % (name, bk))
                continue
            wb = boot(cells(rungs, sl, bk, by_weekend=True))
            wtxt = "[%s, %s] (%d weekends)" % (f(wb["lo"][0]), f(wb["hi"][0]), wb["cl"]) if wb else "-"
            print("| %s | %s | %d | %d | %d | %d | %s | %s | [%s, %s] | %s |%s |" % (name, bk, b["wk"], b["ev"], b["cl"], b["n"],
                  f(b["mean"][0]), f(b["sd"][0]), f(b["lo"][0]), f(b["hi"][0]), wtxt, lab(b)))
    return res


def table_side(rungs, title):
    print("\n### %s -- held-side change (cents) and adverse part; YES holder = +dMid, NO holder = -dMid" % title)
    print("| series | bucket | clusters | rungs | YES-holder mean change [95% CI] | NO-holder mean change | mean adverse gap (YES / NO holder) [95% CI of YES] | flag |")
    print("|---|---|---|---|---|---|---|---|")
    for name, sl in GROUPS:
        for bk in BUCKETS:
            b = boot(cells(rungs, sl, bk))
            if b is None:
                continue
            print("| %s | %s | %d | %d | %s | %s | %s / %s [%s, %s] |%s |" % (name, bk, b["cl"], b["n"], ci(b, 1),
                  f(-b["mean"][1]), f(b["mean"][2]), f(b["mean"][3]), f(b["lo"][2]), f(b["hi"][2]), lab(b)))



def table_shares(rungs, title):
    print("\n### %s -- share of rungs whose absolute YES-mid change exceeds 1c and 2c (2c = the discount of the resting bid below PRE mid); 95%% cluster-bootstrap interval" % title)
    print("| series | bucket | clusters | rungs | share abs-chg > 1c [95% CI] | share abs-chg > 2c [95% CI] | flag |")
    print("|---|---|---|---|---|---|---|")
    for name, sl in GROUPS[:len(MAIN) + 2]:
        for bk in BUCKETS:
            b = boot(cells(rungs, sl, bk))
            if b is None:
                continue
            print("| %s | %s | %d | %d | %s | %s |%s |" % (name, bk, b["cl"], b["n"], ci(b, 8, 2), ci(b, 9, 2), lab(b)))

def table_cost(rungs, title):
    print("\n### %s -- hypothetical maker: buy the held side at PRE mid - 2c, hold to POST. Marking COST in cents per contract (positive = loss; negative = gain)" % title)
    print("| series | bucket | clusters | rungs | YES mid-marked [95% CI] | YES bid-marked [95% CI] | NO mid-marked [95% CI] | NO bid-marked [95% CI] | flag |")
    print("|---|---|---|---|---|---|---|---|---|")
    for name, sl in GROUPS:
        for bk in BUCKETS:
            b = boot(cells(rungs, sl, bk))
            if b is None:
                continue
            print("| %s | %s | %d | %d | %s | %s | %s | %s |%s |" % (name, bk, b["cl"], b["n"], ci(b, 4), ci(b, 5), ci(b, 6),
                  ci(b, 7), lab(b)))



def bidmark_vals(r):
    """r: rung two-sided at PRE with ANY POST record. Held-side bid marks: YES bid = yb (0 when absent), NO bid = 1 - ya (0 when
    absent / ya == 1).  Returns ([cost YES bid-marked, cost NO bid-marked, YES bid missing, NO bid missing], pre mid in cents)."""
    pm = (r["pre"][0] + r["pre"][1]) / 2 * 100
    yb, ya = r["postraw"]
    ybid = (yb or 0.0) * 100 if (yb or 0.0) > 0 else 0.0
    nbid = (1 - ya) * 100 if ya is not None and ya < 1 else 0.0
    return [-(ybid - (pm - EDGE_C)), -(nbid - ((100 - pm) - EDGE_C)), 1.0 if ybid == 0 else 0.0, 1.0 if nbid == 0 else 0.0], pm


def table_bidmark(raw, title):
    print("\n### %s -- BID-MARKED cost INCLUDING rungs whose POST quote is one-sided (a missing held-side bid is marked 0): hypothetical bid at PRE mid - 2c, cents per contract, positive = loss" % title)
    print("| group | bucket | clusters | rungs | share YES-holder has no POST bid | share NO-holder has no POST bid | YES bid-marked cost [95% CI] | NO bid-marked cost [95% CI] | flag |")
    print("|---|---|---|---|---|---|---|---|---|")
    for name, sl in [("ENERGY (KXWTI*,KXBRENT*)", ENERGY), ("ALL main", MAIN)] + [(s, [s]) for s in MAIN]:
        for bk in BUCKETS:
            cl = collections.defaultdict(list)
            for r in raw:
                if r["s"] not in sl:
                    continue
                v, pm = bidmark_vals(r)
                if bucket_of(pm / 100) != bk:
                    continue
                cl[(r["wk"], r["ev"])].append(v)
            b = boot(cl)
            if b is None:
                continue
            print("| %s | %s | %d | %d | %.0f%% | %.0f%% | %s | %s |%s |" % (name, bk, b["cl"], b["n"], 100 * b["mean"][2], 100 * b["mean"][3],
                  ci(b, 0), ci(b, 1), lab(b)))

# ----------------------------------------------------------------------------------------------- ladder centre
def centre(pts):
    """pts: sorted [(strike, mid)] -> interpolated strike where mid crosses 0.50 downward, spacing-limited; None if undefined."""
    ks = [p[0] for p in pts]
    if len(ks) < 3:
        return None, None
    d = [b - a for a, b in zip(ks, ks[1:]) if b - a > 1e-9]
    if not d:
        return None, None
    sp = float(np.median(d))
    for (k0, m0), (k1, m1) in zip(pts, pts[1:]):
        if m0 >= 0.5 > m1:
            if k1 - k0 > 2 * sp + 1e-9:
                return None, sp
            return k0 + (m0 - 0.5) / (m0 - m1) * (k1 - k0), sp
    return None, sp


def centres(rungs):
    byc = collections.defaultdict(list)
    for r in rungs:
        if r["st"] == "greater" and r["k"] is not None:
            byc[(r["wk"], r["s"], r["ev"])].append(r)
    out = []
    reason = collections.Counter()
    for (wk, s, ev), rr in byc.items():
        rr.sort(key=lambda r: r["k"])
        mp = lambda q: (q[0] + q[1]) / 2
        a, sp = centre([(r["k"], mp(r["pre"])) for r in rr])
        b, sp2 = centre([(r["k"], mp(r["post"])) for r in rr])
        if a is None or b is None:
            reason[(s, "centre undefined (no 0.50 crossing within 2 spacings, or <3 common rungs)")] += 1
            continue
        out.append({"wk": wk, "s": s, "ev": ev, "c0": a, "c1": b, "sp": sp, "move": b - a, "rungs": len(rr)})
    return out, reason


def table_centre(rungs, title):
    cs, reason = centres(rungs)
    print("\n### %s -- ladder-centre move PRE -> POST (centre = strike where YES mid crosses 0.50)" % title)
    print("| series | weekends | events | clusters with centre at both | share moved > 1 rung | mean abs move / spacing | mean signed move (strike units) | mean signed move bp of centre | flag |")
    print("|---|---|---|---|---|---|---|---|---|")
    for name, sl in GROUPS:
        sel = [c for c in cs if c["s"] in sl]
        if not sel:
            print("| %s | 0 | 0 | 0 | n/a | n/a | n/a | n/a | no centre (bracket or too sparse) |" % name)
            continue
        mv = np.array([abs(c["move"]) / c["sp"] for c in sel])
        sm = np.array([c["move"] for c in sel])
        bp = np.array([c["move"] / c["c0"] * 1e4 for c in sel])
        print("| %s | %d | %d | %d | %.0f%% (%d/%d) | %.2f | %s | %s |%s |" % (name, len({c["wk"] for c in sel}), len({c["ev"] for c in sel}), len(sel),
              100 * (mv > 1).mean(), int((mv > 1).sum()), len(sel), mv.mean(), f(sm.mean(), 3), f(bp.mean(), 1),
              " **uninformative** (<%d clusters)" % MIN_CLUSTERS if len(sel) < MIN_CLUSTERS else ""))
    return cs, reason


# ----------------------------------------------------------------------------------------------- perps
CAND = json.load(open("data/cache/perp_candles.json"))["candles"]
CAND_T = {k: ([r[0] for r in v], [r[4] for r in v]) for k, v in CAND.items()}


def pclose(perp, t):
    """close of the last candle with ts <= t and its ts."""
    ts, cl = CAND_T[perp]
    i = bisect.bisect_right(ts, t) - 1
    if i < 0:
        return None, None
    return cl[i], ts[i]


def perp_ret(perp, t0, t1):
    a, ta = pclose(perp, t0)
    b, tb = pclose(perp, t1)
    if a is None or b is None or a <= 0:
        return None
    return {"bp": bp(a, b), "ta": ta, "tb": tb, "stale0": (t0 - ta) / 3600, "stale1": (t1 - tb) / 3600}


def bp(x, y):
    return (y / x - 1) * 1e4


FIRST_CANDLE = min(v[0][0] for v in CAND.values())
DONE = [fr for fr in WEEKS if fr not in NOPOST]


def table_perp():
    print("\n### Perp gap per weekend (candle closes; candle ts = END of the hour).  ret_00 = Mon 00:00 candle / Fri 22:00 candle - 1 (Friday close to reopen + 1 h);")
    print("ret_post = last candle <= the PRIMARY POST frame ts, from the Fri 22:00 candle; ret_sun = last candle <= the SUN22 PRE ts to last candle <= POST ts; ret_rh = Mon 00:00 / Sun 23:00 candle (the reopen hour; n/a without a Sun 23:00 candle).")
    print("Weekends of Oct 30, Nov 6, 13, 20: no perp candles exist before %s (data defect). Weekend of Dec 25 has no POST yet." % U(FIRST_CANDLE))
    print("| weekend (Fri) | perp | ret_00 bp | ret_post bp | ret_sun bp | ret_rh bp | Fri22 candle age h | Mon00 candle age h | note |")
    print("|---|---|---|---|---|---|---|---|---|")
    for fr in DONE:
        w = WEEKS[fr]
        if w["pre_t"] < FIRST_CANDLE:
            continue
        mon0 = w["pre_t"] + 2 * 86400 + 2 * 3600
        for perp in sorted(set(PERP.values())):
            r0 = perp_ret(perp, w["pre_t"], mon0)
            if r0 is None:
                print("| %s | %s | no candles | | | | | | |" % (fr, perp))
                continue
            pp = PICK.get(("PRIMARY", fr))
            rp = perp_ret(perp, w["pre_t"], pp[1]) if pp else None
            ps = PICK.get(("SUN22", fr))
            rs = perp_ret(perp, ps[0], ps[1]) if ps else None
            sun23 = w["pre_t"] + 2 * 86400 + 3600
            c23, t23 = pclose(perp, sun23)
            rh = bp(c23, pclose(perp, mon0)[0]) if t23 == sun23 else None
            note = []
            if r0["stale0"] > 0.5:
                note.append("early close: last candle %.0f h before 22:00Z" % r0["stale0"])
            if r0["stale1"] > 0.5:
                note.append("Mon 00:00 candle missing")
            if t23 != sun23:
                note.append("no Sun 23:00 candle (no trade in the hour before the reopen)")
            print("| %s | %s | %s | %s | %s | %s | %.0f | %.0f | %s |" % (fr, perp, f(r0["bp"], 1), f(rp["bp"], 1) if rp else "-",
                  f(rs["bp"], 1) if rs else "-", f(rh, 1) if rh is not None else "n/a", r0["stale0"], r0["stale1"], "; ".join(note)))


def table_perp_vs_ladder(variant, cs):
    print("\n### Ladder-centre move vs perp, variant %s: per (weekend, series) mean over events of centre move / centre_PRE in bp, against the mapped perp's return over the SAME interval (candle closes at or before the variant's PRE and POST frame ts)" % variant)
    print("| weekend | series | perp | clusters with centre | ladder centre move bp (mean) | perp ret bp | same sign | ladder/perp |")
    print("|---|---|---|---|---|---|---|---|")
    byws = collections.defaultdict(list)
    for c in cs:
        byws[(c["wk"], c["s"])].append(c)
    X, Y, W = [], [], set()
    for (fr, s), g in sorted(byws.items(), key=lambda x: (str(x[0][0]), x[0][1])):
        if s not in MAIN or fr not in DONE or WEEKS[fr]["pre_t"] < FIRST_CANDLE:
            continue
        pk = PICK.get((variant, fr))
        r = perp_ret(PERP[s], pk[0], pk[1]) if pk else None
        if r is None or r["ta"] < WEEKS[fr]["pre_t"] - 3 * 3600 or r["stale1"] > 3:     # PRE candle must be the Friday close (it stays the last one while the futures are shut)
            continue
        lb = float(np.mean([c["move"] / c["c0"] * 1e4 for c in g]))
        X.append(r["bp"])
        Y.append(lb)
        W.add(fr)
        print("| %s | %s | %s | %d | %s | %s | %s | %s |" % (fr, s, PERP[s], len(g), f(lb, 1), f(r["bp"], 1),
              "yes" if lb * r["bp"] > 0 else ("no" if lb * r["bp"] < 0 else "zero"), f(lb / r["bp"], 2) if abs(r["bp"]) > 1 else "n/a"))
    if len(X) >= 3:
        X, Y = np.array(X), np.array(Y)
        print("\npoints n=%d (weekends %d, series-weekends are NOT independent: daily and weekly ladders of one underlying and all commodities share a weekend, so the effective n is closer to the weekend count): "
              "corr(ladder move, perp ret) = %.2f; slope through origin = %.2f; share same sign = %.0f%%; sd perp ret %.1f bp, sd ladder move %.1f bp; mean |ladder move| %.1f bp vs mean |perp ret| %.1f bp"
              % (len(X), len(W), np.corrcoef(X, Y)[0, 1], float((X @ Y) / (X @ X)), 100 * float(np.mean(X * Y > 0)), X.std(ddof=1), Y.std(ddof=1),
                 np.abs(Y).mean(), np.abs(X).mean()))
        if len(X) < MIN_CLUSTERS:
            print("**uninformative** (< %d points)" % MIN_CLUSTERS)
    else:
        print("\nfewer than 3 matched points: no correlation reported (**uninformative**)")


# ----------------------------------------------------------------------------------------------- output
print("\n## 0. Weekend frame choice (PRE = last frame <= Fri 22:00Z; SUN22 PRE = last frame <= Sun 22:00Z; POST = first >= Mon 00:30Z; P23 = first >= Sun 23:30Z)")
print("| weekend (Fri) | PRE frame | src | markets | SUN22 frame | src | markets | POST frame | src | markets | P23 frame | src | note |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for fr, pre, sun, post, p23 in CHOSEN:
    note = []
    if fr in NOPOST:
        note.append("EXCLUDED: no POST frame yet (weekend not finished)")
    if pre and post and pre["src"] != post["src"]:
        note.append("PRE hist-candle / POST recorded: mixed sources")
    if pre and WEEKS[fr]["pre_t"] - pre["ts"] > 1800:
        note.append("PRE %.1f h before 22:00" % ((WEEKS[fr]["pre_t"] - pre["ts"]) / 3600))
    if post and post["ts"] - WEEKS[fr]["post_t"] > 1800:
        note.append("POST %.1f h after 00:30" % ((post["ts"] - WEEKS[fr]["post_t"]) / 3600))
    g = lambda x, k: (U(x["ts"]) if k == "ts" else x[k]) if x else "-"
    print("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (fr, g(pre, "ts"), g(pre, "src"), g(pre, "n"), g(sun, "ts"), g(sun, "src"),
          g(sun, "n"), g(post, "ts"), g(post, "src"), g(post, "n"), g(p23, "ts"), g(p23, "src"), "; ".join(note)))

print("\n## 0b. Rungs entering each variant (two-sided at both frames, event still open, before bucketing)")
TKEY = {v: "pre_t" for v in VARIANTS}
TKEY["SUN22"] = "sun_t"
for v in VARIANTS:
    rr = PAIRS[v]
    c = collections.Counter(r["s"] for r in rr)
    wks = sorted({str(r["wk"]) for r in rr})
    print("%s: %d rungs, %d clusters (weekend,event), %d weekends %s; by series %s" % (v, len(rr), len({(r["wk"], r["ev"]) for r in rr}), len(wks), wks, dict(sorted(c.items()))))
    if rr:
        print("   hours between PRE quote and the weekend's PRE target: median %.2f max %.2f (ASOF only is stale); POST quote after the 00:30 target: median %.2f max %.2f"
              % (np.median([(WEEKS[r["wk"]][TKEY[v]] - r["tpre"]) / 3600 for r in rr]), max((WEEKS[r["wk"]][TKEY[v]] - r["tpre"]) / 3600 for r in rr),
                 np.median([(r["tpost"] - WEEKS[r["wk"]]["post_t"]) / 3600 for r in rr]), max((r["tpost"] - WEEKS[r["wk"]]["post_t"]) / 3600 for r in rr)))

CS = {}
for v, title in (("PRIMARY", "1. PRIMARY (the spec: PRE = Fri 22:00Z)"), ("SUN22", "1b. SUN22 (PRE = Sun 22:00Z: the reopen alone)"),
                 ("V2330", "1c. Variant V2330 (POST = first frame >= Sun 23:30Z)"), ("ASOF", "1d. Variant ASOF (per-market latest quote <= 6 h before PRE, earliest <= 3 h after POST target)"),
                 ("SPREAD10", "1e. Variant SPREAD10 (PRIMARY, spread <= 10c at both ends)")):
    print("\n## %s" % title)
    table_abs(PAIRS[v], v)
    table_side(PAIRS[v], v)
    table_cost(PAIRS[v], v)
    table_shares(PAIRS[v], v)
    CS[v] = table_centre(PAIRS[v], v)[0]
    if v in RAWP:
        table_bidmark(RAWP[v], v)

print("\n## 1f. CONTROLS: the same measurement over a 3 h window with no reopen (clusters = (day, event); 'weekends' column counts days). Compare with SUN22 (the reopen).")
print("SAT = Saturdays 14:00Z -> first frame >= 16:30Z (futures shut, ladders trade): %d days, %d rungs; MIDWEEK = Tue/Wed/Thu 14:00Z -> first frame >= 16:30Z (futures open; only events with 12-30 h left to close, to match the Monday events of the reopen): %d days, %d rungs"
      % (len(CTRL_DAYS["SAT"]), len(CTRL["SAT"]), len(CTRL_DAYS["MIDWEEK"]), len(CTRL["MIDWEEK"])))
for kind in ("SAT", "MIDWEEK"):
    table_abs(CTRL[kind], "CONTROL " + kind)
    table_shares(CTRL[kind], "CONTROL " + kind)

print("\n## 2. Perps vs ladder")
table_perp()
table_perp_vs_ladder("PRIMARY", CS["PRIMARY"])
table_perp_vs_ladder("SUN22", CS["SUN22"])

# ---- the three live lots: bucket of each in the newest recorded frame (information only; nothing is traded)
print("\n## 2b. The three live P8-05 energy lots in the newest recorded frame (information only)")
last = None
for fr_ in panel.frames(DATA, start=ALL_TS[-1][0] - 3600):
    last = fr_
LOTS = [("KXBRENTD", 88.5, "YES"), ("KXWTI", 81.49, "NO"), ("KXWTI", 80.99, "NO")]
print("newest frame %s" % U(last["ts"]))
for s_, k_, side in LOTS:
    for m in last["markets"]:
        sk = m.get("strike") or {}
        if m.get("series") == s_ and sk.get("floor") is not None and abs(sk["floor"] - k_) < 1e-6 and "DEC28" in m["event"]:
            q, why = quote(m)
            if q:
                mid = (q[0] + q[1]) / 2
                print("  %s T%s (%s, held %s): yb %.2f ya %.2f mid %.3f -> bucket %s; held-side entry at mid-2c would be %.1f c" %
                      (m["id"], k_, m["event"], side, q[0], q[1], mid, bucket_of(mid), ((mid if side == "YES" else 1 - mid) * 100 - EDGE_C)))
            else:
                print("  %s T%s: quote %s" % (m["id"], k_, why))

# ---- diagnostics
print("\n## 3. Data diagnostics")
print("\nrung-level drops (quote invalid or event closed):")
for k, v in sorted(DEFECTS.items()):
    print("  %s: %s = %d" % (k[0], k[1], v))
print("\ncentre undefined counts:")
for v in ("PRIMARY", "SUN22"):
    cs_, reason_ = centres(PAIRS[v])
    for k, n_ in sorted(reason_.items()):
        print("  %s: %s: %s = %d" % (v, k[0], k[1], n_))

print("\nseries first/last seen, frame-appearances, distinct events (all frames since 2026-10-29):")
for s in ALLS:
    st = SERIES_SEEN.get(s)
    print("  %-10s first %s last %s market-appearances %d events %d" % (s, U(st[0]) if st else "-", U(st[1]) if st else "-",
          st[2] if st else 0, len(EVENTS_SEEN[s])))

for v in ("PRIMARY", "SUN22"):
    print("\nclusters per series per weekend entering %s (to spot ticker / pattern changes and holes)" % v)
    tab = collections.defaultdict(collections.Counter)
    for c in {(r["wk"], r["s"], r["ev"]) for r in PAIRS[v]}:
        tab[c[0]][c[1]] += 1
    print("| weekend | " + " | ".join(MAIN) + " |")
    print("|---|" + "---|" * len(MAIN))
    for fr in WEEKS:
        print("| %s | %s |" % (fr, " | ".join(str(tab[fr][s]) for s in MAIN)))

print("\nframe gaps (consecutive hist frames > 1.6 h apart, recorded > 40 min apart, or a hist -> recorded switch):")
prev = None
for ts, src, n, ok in ALL_TS:
    if prev and ((src == "hist" and prev[1] == "hist" and ts - prev[0] > 1.6 * 3600) or (src == "rec" and prev[1] == "rec" and ts - prev[0] > 2400)
                 or (src != prev[1])):
        print("  %s -> %s (%s -> %s, %.1f h)" % (U(prev[0]), U(ts), prev[1], src, (ts - prev[0]) / 3600))
    prev = (ts, src)
print("frames with ok != True: %d" % sum(1 for a in ALL_TS if a[3] is not True))
hz = [a for a in ALL_TS if a[1] == "hist"]
print("hist frames: %d, hour-aligned %d; expected hourly count %d (first %s last %s)" % (len(hz), sum(1 for a in hz if a[0] % 3600 == 0),
      int((hz[-1][0] - hz[0][0]) / 3600) + 1, U(hz[0][0]), U(hz[-1][0])))
print("history_frames hold only markets settled before the engine's first frame (Dec 19): events closing after Dec 19 23:36Z cannot be in a hist PRE frame.")
cl_after = [r for r in PAIRS["PRIMARY"] if r["close"] > utc(2026, 12, 19, 23, 36)]
print("PRIMARY rungs with an event closing after 2026-12-19 23:36Z: %d" % len(cl_after))

print("\nspread (ya-yb, cents) of rungs at PRE and POST: percentiles 10/50/90/99")
for v in ("PRIMARY", "SUN22"):
    for s in MAIN:
        rr = [r for r in PAIRS[v] if r["s"] == s]
        if rr:
            sp0 = np.percentile([(r["pre"][1] - r["pre"][0]) * 100 for r in rr], [10, 50, 90, 99])
            sp1 = np.percentile([(r["post"][1] - r["post"][0]) * 100 for r in rr], [10, 50, 90, 99])
            print("  %s %-10s n=%d PRE %s POST %s" % (v, s, len(rr), np.round(sp0, 1).tolist(), np.round(sp1, 1).tolist()))

print("\nrungs with identical PRE and POST quote (yb and ya both unchanged) -- stale-quote check:")
for v in ("PRIMARY", "SUN22"):
    for s in MAIN:
        rr = [r for r in PAIRS[v] if r["s"] == s]
        if rr:
            print("  %s %-10s %d/%d = %.0f%%" % (v, s, sum(1 for r in rr if r["pre"] == r["post"]), len(rr), 100 * np.mean([r["pre"] == r["post"] for r in rr])))

nref = sum(1 for v in REF.values() for x in v if x[2] is not None)
print("\nperp 'ref' in recorded frames (%d of %d perp records carry a ref_ts): share of consecutive recorded-frame pairs with an UNCHANGED ref, CME-shut window (Fri 22:00 - Sun 23:00Z) vs the rest" % (nref, sum(len(v) for v in REF.values())))
shut = lambda t: (lambda d, h: (d == 4 and h >= 22) or d == 5 or (d == 6 and h < 23))(dt.datetime.fromtimestamp(t, UTC).weekday(), dt.datetime.fromtimestamp(t, UTC).hour)
for pid in ("P:KXWTIFUTURE", "P:KXBRENTFUTURE", "P:KXHHGASFUTURE", "P:KXCOPPERPERP", "P:KXGOLDPERP", "P:KXSILVERPERP"):
    rows = sorted(REF.get(pid, []))
    a = [(x[1] == y[1]) for x, y in zip(rows, rows[1:]) if x[1] is not None and y[1] is not None and shut(x[0]) and shut(y[0])]
    o = [(x[1] == y[1]) for x, y in zip(rows, rows[1:]) if x[1] is not None and y[1] is not None and not shut(x[0]) and not shut(y[0])]
    print("  %-16s shut-window pairs %d unchanged %.0f%% | other pairs %d unchanged %.0f%%" % (pid, len(a), 100 * np.mean(a) if a else float('nan'),
          len(o), 100 * np.mean(o) if o else float('nan')))
print("(recorded frames exist only from Sat 12-19 23:36: the shut windows seen are Dec 19-20 and the current weekend, which includes the Dec 25 CME holiday)")
print("\nweekends excluded (no POST frame yet): %s" % [str(x) for x in NOPOST])
