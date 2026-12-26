#!/usr/bin/env python3
"""P8 (flow / market making) research: what does a resting maker quote on the COPPER daily and weekly ladders (KXCOPPERD, KXCOPPERW)
cost when it is held through the Sunday 23:00Z CME reopen?   Read-only on data/.  stdlib only (plus the repo's own engine.panel reader).

Standing trader request (pods/P8/desk/2026-12-26.md, "copper wing reopen cost at 12-27 23:00Z"); P8-05 quotes copper rungs T5.50/T5.52 and pulls
its quotes 20:00-23:30Z on 12-27.  The earlier PM study (research/notes/p8-reopen-gap-2026-12-26.*) measured ENERGY ladders; this repeats it for copper
and, as a second table, gold, silver and natgas.

Run (any cwd):  python3 -I research/notes/p8-copper-reopen-cost-2026-12-26.py > research/notes/p8-copper-reopen-cost-2026-12-26.out.txt

DEFINITIONS (fixed before the numbers were read)
  frames    engine.panel.history_frames (hourly, ts = END of the hour, yb/ya = CLOSING best bid/ask of that hour, one quote an hour for the markets that
            traded, sizes 0, no perps) up to 2026-12-19 04:00Z, then engine.panel.frames (recorded, every ~30 min, all active markets) from 12-19 23:36Z.
            The three differences between history and recorded frames are printed in the report header.
  rung      a 'greater' strike market of one of the series, quoted two-sided 0 < yb <= ya < 1.  YES mid = (yb+ya)/2.  Change = POST mid - PRE mid in cents.
  weekend   Friday 2026-09-18 .. 2026-12-25 (the first history frame is Fri 09-18 22:00Z).  Fri 12-25 has no POST frame yet (the 12-27 reopen is tomorrow) and is
            listed, not scored.  The reopen R is Sun 23:00Z (18:00 ET) from the 10-30 weekend on and Sun 22:00Z on the six earlier weekends (US daylight
            time lasted to Sun 11-01 02:00 local); the Friday close C is 21:00Z for Fridays up to 10-30 and 22:00Z after.  All PRE/POST times below are
            offsets from C and R, named for the standard-time case.
  PRE       variants: FRI  = last frame at or before the Friday close C (22:00Z; the literal spec),
                      SUN20 = last frame at or before R-3h = Sun 20:00Z (when P8-05 pulls its quotes: the "hold instead of pull" counterfactual),
                      SUN22 = last frame at or before R-1h = Sun 22:00Z (the prior study's reopen-only PRE),
                      SUN23 = last frame at or before R = Sun 23:00Z (the reopen instant; a history frame labelled R is the closing quote of the hour BEFORE R).
  POST      P2330 = first frame at or after R+30min = Sun 23:30Z (history: the Mon 00:00 frame, the closing quote of the first full hour after the reopen;
                    recorded: the ~23:30 frame), P0030 = first frame at or after R+90min = Mon 00:30Z (the prior study's POST; history 01:00).
  mode      STRICT: the rung is quoted in both chosen frames.  ASOF: PRE quote = the market's last valid quote at or before the PRE time within 6 h,
            POST quote = its first valid quote at or after the POST time within 3 h (more rungs on the sparse hourly history, staler quotes).
  event open  the rung's event `close` is later than the POST quote's ts.
  class     from the PRE YES mid: near |mid-0.5| <= 0.15, shoulder 0.15 < |mid-0.5| <= 0.35, wing |mid-0.5| > 0.35.
  cluster   one WEEKEND is one cluster (all series and nested events of a weekend share the gap); the (weekend,event) cluster is shown next to it.
            Bootstrap: resample clusters with replacement, 4000 draws, random.Random(826) re-created per cell, statistic = mean over all rungs of the
            resampled clusters, percentile 95% interval.  Fewer than 10 clusters is labelled 'uninformative' (desk rule); every row here has <= 9 weekends.
  maker     symmetric quotes around the PRE mid: YES bid at mid-2c and NO bid at (1-mid)-2c (= YES ask at mid+2c); half-spread 2 ticks (tick 0.01).
            A side exists only if its price is within 0.01..0.99.  d = POST mid - PRE mid.  Quote REACHED: the post mid is at or through the quote
            (YES bid: d <= -2c; NO bid: d >= +2c).  BEYOND by one tick or more: d <= -3c or d >= +3c.  Loss if the quote is picked off at its price and the
            lot is marked at the POST mid = |d| - 2c (cents per lot, no fees, no fill model).  This is a conditional loss given the quote is
            hit; whether a shut-hours quote is hit in proportion to this is NOT measured (no fills in the history).
  perp      data/cache/perp_candles.json rows [ts_end, open, high, low, close, volume], price in dollars per contract; underlying $/unit = price / cs where cs is
            the `cs` field of the recorded perp record (copper cs 1.0 -> $/lb; gold 0.001 -> $/oz; silver 0.1 -> $/oz; HH 0.1 -> $/MMBtu).  Gap in bp =
            1e4 * (price_post / price_pre - 1).  PRE candle = last candle ending at or before the PRE frame ts, POST candle = first candle ending at or after
            the POST frame ts (so a recorded ~23:30 frame is matched to the candle ending 00:00).  data/meta/perp_bars.json rows [ts, mid, ref, spread, open]
            (30-min, recorded only, 30 days) are used for the 12-18 weekend and the frozen state now.
  ladder slope  per rung, -d(mid)/d(strike) from its neighbours in the same event at PRE (central difference over the matched rungs, one-sided at the ends;
            events with < 3 matched rungs skipped), in probability per dollar.  Implied change = slope x (perp gap in $) x 100 cents.
"""
import bisect
import collections
import datetime as dt
import json
import math
import os
import random
import sys
from pathlib import Path

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from engine import panel  # noqa: E402

DATA = Path("data")
UTC = dt.timezone.utc
DRAWS, SEED, MIN_CL = 4000, 826, 10
GROUPS = collections.OrderedDict([
    ("COPPER", ["KXCOPPERD", "KXCOPPERW"]),
    ("GOLD", ["KXGOLDD", "KXGOLDW"]),
    ("SILVER", ["KXSILVERD", "KXSILVERW"]),
    ("NATGAS", ["KXNATGASD", "KXNATGASW"]),
])
PERP = {"COPPER": "KXCOPPERPERP", "GOLD": "KXGOLDPERP", "SILVER": "KXSILVERPERP", "NATGAS": "KXHHGASFUTURE"}
SERIES = [s for g in GROUPS.values() for s in g]
CLASSES = ["near", "shoulder", "wing"]
HALF = 2.0            # cents: half-spread of the symmetric quote
TICK_C = 1.0          # cents (all 'greater' rungs of these series have tick 0.01)
HOLIDAY = {dt.date(2026, 11, 27): "HOLIDAY (Thanksgiving Friday early close)"}


def utc(d, h=0, m=0):
    return dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() + h * 3600 + m * 60


def U(t):
    return dt.datetime.fromtimestamp(t, UTC).strftime("%a %m-%d %H:%M")


def fridays():
    d, out = dt.date(2026, 9, 18), []
    while d <= dt.date(2026, 12, 25):
        out.append(d)
        d += dt.timedelta(days=7)
    return out


FRI = fridays()
SOLID = [f for f in FRI if f != dt.date(2026, 12, 25)]       # weekends with a POST frame
PRIOR_WK = {f for f in SOLID if f >= dt.date(2026, 10, 30)}   # the weekends the earlier study used


def quote(m):
    yb, ya = m.get("yb"), m.get("ya")
    if yb is None or ya is None or yb <= 0 or ya >= 1 or yb > ya:
        return None
    return yb, ya


def klass(mid):
    d = round(abs(mid - 0.5), 6)
    if d <= 0.15:
        return "near"
    if d <= 0.35:
        return "shoulder"
    return "wing"


def legacy_bucket(mid):       # the prior study's buckets, used only for the reconciliation block
    m = round(mid, 6)
    if 0.40 <= m <= 0.60:
        return "near"
    if 0.15 <= m < 0.40 or 0.60 < m <= 0.85:
        return "shoulder"
    if 0.03 <= m < 0.15 or 0.85 < m <= 0.97:
        return "wing"
    return None


# ----------------------------------------------------------------------------------------------- load
FRAME_TS, FRAME_SRC, FRAME_N, FRAME_Q = [], {}, {}, {}      # ts -> {market id: (yb, ya)} for the wanted series
STATIC = {}                                                 # market id -> (series, event, strike, close)
SER = collections.defaultdict(list)                         # market id -> [(ts, yb, ya)] valid quotes, time order
PERPREC = {}                                                # ticker -> last recorded perp record
CS = collections.defaultdict(set)
HIST_N = REC_N = 0
for src, it in (("hist", panel.history_frames(DATA)), ("rec", panel.frames(DATA))):
    for f in it:
        ts = f["ts"]
        if f.get("ok") is False:
            continue
        q = {}
        for m in f["markets"]:
            s = m.get("series")
            if s not in SERIES or (m.get("strike") or {}).get("type") != "greater":
                continue
            STATIC.setdefault(m["id"], (s, m["event"], m["strike"]["floor"], m["close"]))
            v = quote(m)
            if v:
                q[m["id"]] = v
                SER[m["id"]].append((ts, v[0], v[1]))
        FRAME_TS.append(ts)
        FRAME_SRC[ts] = src
        FRAME_N[ts] = len(f["markets"])
        FRAME_Q[ts] = q
        if src == "hist":
            HIST_N += 1
        else:
            REC_N += 1
            for k, r in (f.get("perps") or {}).items():
                CS[k.split(":", 1)[-1]].add(r.get("cs"))
                PERPREC[k.split(":", 1)[-1]] = r
FRAME_TS.sort()
for k in SER:
    SER[k].sort()
SER_TS = {k: [r[0] for r in v] for k, v in SER.items()}


def last_le(t, back=3 * 3600):
    i = bisect.bisect_right(FRAME_TS, t)
    if i == 0 or t - FRAME_TS[i - 1] > back:
        return None
    return FRAME_TS[i - 1]


def first_ge(t, fwd=3 * 3600):
    i = bisect.bisect_left(FRAME_TS, t)
    if i == len(FRAME_TS) or FRAME_TS[i] - t > fwd:
        return None
    return FRAME_TS[i]


def quote_asof(mid, t, back):
    ts = SER_TS.get(mid)
    if not ts:
        return None
    i = bisect.bisect_right(ts, t)
    if i == 0 or t - ts[i - 1] > back:
        return None
    return SER[mid][i - 1]


def quote_after(mid, t, fwd):
    ts = SER_TS.get(mid)
    if not ts:
        return None
    i = bisect.bisect_left(ts, t)
    if i == len(ts) or ts[i] - t > fwd:
        return None
    return SER[mid][i]


# ----------------------------------------------------------------------------------------------- variants
DST_END = dt.date(2026, 11, 1)          # US daylight time ends Sun 2026-11-01


def close_h(fr):                       # Friday CME close (17:00 ET) in UTC hours: 21 while US daylight time lasts (Friday before Nov 1), else 22
    return 21 if fr < DST_END else 22


def reopen_h(fr):                      # Sunday CME reopen (18:00 ET) in UTC hours: 22 on Sundays before Nov 1, else 23
    return 22 if fr + dt.timedelta(days=2) < DST_END else 23


def R(fr):
    return utc(fr, 0) + 2 * 86400 + reopen_h(fr) * 3600


# offsets are relative to the reopen R (Sun 23:00Z on every weekend from 10-30 on; 22:00Z on the six earlier, daylight-time weekends)
PRE_T = {"FRI": lambda fr: utc(fr, close_h(fr)), "SUN20": lambda fr: R(fr) - 3 * 3600,
         "SUN22": lambda fr: R(fr) - 3600, "SUN23": lambda fr: R(fr)}
POST_T = {"P2330": lambda fr: R(fr) + 1800, "P0030": lambda fr: R(fr) + 5400}
PRES, POSTS, MODES = list(PRE_T), list(POST_T), ["STRICT", "ASOF"]


def build(fr, pre, post, mode):
    """Rungs of one weekend for one variant: list of dicts."""
    return build_t(fr, PRE_T[pre](fr), POST_T[post](fr), mode)


def build_t(fr, pt, qt, mode, pre_first=False):
    f_pre, f_post = (first_ge(pt) if pre_first else last_le(pt)), first_ge(qt)
    if f_pre is None or f_post is None:
        return [], f_pre, f_post, collections.Counter()
    drops = collections.Counter()
    out = []
    ids = set(FRAME_Q[f_post]) if mode == "STRICT" else {k for k in STATIC}
    for mid in sorted(ids):
        s, ev, K, close = STATIC[mid]
        if mode == "STRICT":
            a, b = FRAME_Q[f_pre].get(mid), FRAME_Q[f_post].get(mid)
            if a is None:
                drops["not quoted at PRE frame"] += 1
                continue
            tp, tq = f_pre, f_post
        else:
            ra, rb = quote_asof(mid, pt, 6 * 3600), quote_after(mid, qt, 3 * 3600)
            if ra is None or rb is None:
                if rb is not None:
                    drops["no valid quote within 6 h before PRE"] += 1
                continue
            a, b, tp, tq = ra[1:], rb[1:], ra[0], rb[0]
        if close <= tq:
            drops["event closed before POST"] += 1
            continue
        m0, m1 = (a[0] + a[1]) / 2, (b[0] + b[1]) / 2
        out.append({"wk": fr, "series": s, "event": ev, "K": K, "id": mid, "pre": m0, "post": m1, "d": (m1 - m0) * 100.0,
                    "spr0": (a[1] - a[0]) * 100.0, "spr1": (b[1] - b[0]) * 100.0, "cls": klass(m0), "tp": tp, "tq": tq})
    return out, f_pre, f_post, drops


CACHE = {}


def rungs(pre, post, mode):
    key = (pre, post, mode)
    if key not in CACHE:
        CACHE[key] = {fr: build(fr, pre, post, mode) for fr in SOLID}
    return CACHE[key]


def flat(pre, post, mode, series=None, wk=None, cls=None):
    out = []
    for fr, (rs, _, _, _) in rungs(pre, post, mode).items():
        if wk is not None and fr not in wk:
            continue
        for r in rs:
            if series is not None and r["series"] not in series:
                continue
            if cls is not None and r["cls"] != cls:
                continue
            out.append(r)
    return out


# ----------------------------------------------------------------------------------------------- statistics
def mean(x):
    return sum(x) / len(x) if x else float("nan")


def sd(x):
    if len(x) < 2:
        return float("nan")
    m = mean(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))


def boot(clusters, specs, seed=SEED):
    """clusters: list of tuples of sums; specs: [(num_idx, den_idx)]; returns [(lo, hi)] percentile 95% of sum(num)/sum(den) over resampled clusters."""
    k = len(clusters)
    if k == 0:
        return [(float("nan"), float("nan"))] * len(specs)
    rng = random.Random(seed)
    res = [[] for _ in specs]
    for _ in range(DRAWS):
        tot = [0.0] * len(clusters[0])
        for _i in range(k):
            c = clusters[rng.randrange(k)]
            for j, v in enumerate(c):
                tot[j] += v
        for j, (a, b) in enumerate(specs):
            if tot[b] > 0:
                res[j].append(tot[a] / tot[b])
    out = []
    for r in res:
        r.sort()
        out.append((r[int(0.025 * (len(r) - 1))], r[int(math.ceil(0.975 * (len(r) - 1)))]) if r else (float("nan"), float("nan")))
    return out


def clusters_of(rs, keyf, valf):
    d = collections.defaultdict(lambda: None)
    for r in rs:
        k = keyf(r)
        v = valf(r)
        if d[k] is None:
            d[k] = [0.0] * len(v)
        for j, x in enumerate(v):
            d[k][j] += x
    return [tuple(v) for _, v in sorted(d.items(), key=lambda kv: str(kv[0]))]


def f2(x, n=2):
    return "-" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{n}f}"


def ci(c, n=2):
    return f"[{f2(c[0], n)}, {f2(c[1], n)}]"


def counts(rs):
    return len({r["wk"] for r in rs}), len({(r["wk"], r["event"]) for r in rs}), len(rs)


def flag(nwk):
    return "**uninformative** (<10 weekends)" if nwk < MIN_CL else ""


def change_row(rs, label):
    """mean signed / abs change, with weekend- and event-cluster intervals."""
    nwk, nev, nr = counts(rs)
    if not rs:
        return f"| {label} | 0 | 0 | 0 | - | - | - | - | - | - | - | no data |"
    ab = [abs(r["d"]) for r in rs]
    sg = [r["d"] for r in rs]
    cw = clusters_of(rs, lambda r: r["wk"], lambda r: (abs(r["d"]), r["d"], 1.0))
    ce = clusters_of(rs, lambda r: (r["wk"], r["event"]), lambda r: (abs(r["d"]), r["d"], 1.0))
    (a_lo, a_hi), (s_lo, s_hi) = boot(cw, [(0, 2), (1, 2)])
    (ea_lo, ea_hi), = boot(ce, [(0, 2)])
    s = sorted(ab)
    med = s[len(s) // 2] if len(s) % 2 else (s[len(s) // 2 - 1] + s[len(s) // 2]) / 2
    wkmeans = [mean([abs(r["d"]) for r in rs if r["wk"] == w]) for w in sorted({r["wk"] for r in rs})]
    return (f"| {label} | {nwk} | {nev} | {nr} | {f2(mean(sg))} {ci((s_lo, s_hi))} | {f2(mean(ab))} {ci((a_lo, a_hi))} | {f2(med)} | {f2(sd(ab))} | "
            f"{f2(sd(wkmeans))} | {ci((ea_lo, ea_hi))} | {f2(max(ab))} | {flag(nwk)} |")


CH_HDR = ("| cell | weekends | events | rungs | mean signed YES-mid change, c [weekend-cluster 95% CI] | mean abs change, c [weekend-cluster 95% CI] | median abs | SD abs (rungs) | "
          "SD of weekend means of abs | abs CI, (weekend,event) clusters | max abs | flag |\n|---|---|---|---|---|---|---|---|---|---|---|---|")


def table_change(pre, post, mode, groups, wk=None, title=""):
    print(f"\n### {title or f'{pre} -> {post} {mode}'}: YES-mid change in cents (signed = POST - PRE; class from the PRE mid)")
    print(CH_HDR)
    for g in groups:
        for ser in (GROUPS[g] + [None]):
            sl = [ser] if ser else GROUPS[g]
            lab0 = ser if ser else g + " (D+W)"
            for c in CLASSES + [None]:
                rs = flat(pre, post, mode, series=sl, wk=wk, cls=c)
                print(change_row(rs, f"{lab0} {c or 'all'}"))


def table_cost(pre, post, mode, groups, wk=None, title=""):
    """(3) symmetric maker quotes held through the reopen; one row per group/class, unit = rung (a YES bid and a NO bid)."""
    print(f"\n### {title or f'{pre} -> {post} {mode}'}: symmetric YES/NO quotes at PRE mid -/+ {HALF:.0f}c held to the first post-reopen mid (unit = one rung = one YES bid + one NO bid)")
    print("| cell | weekends | events | rungs (both quotes placeable / all) | P(quote reached: abs d >= 2c) | P(beyond by >= 1 tick: abs d >= 3c) [weekend-cluster 95% CI] | of which YES bid beaten (d <= -3c) | of which NO bid beaten (d >= +3c) | "
          "mean loss given reached, c/lot | mean loss given beyond, c/lot | E[pick-off loss] per rung = mean max(0, abs d - 2c), c [CI] | in half-spreads (2c) | flag |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for g in groups:
        for ser in (GROUPS[g] + [None]):
            sl = [ser] if ser else GROUPS[g]
            lab0 = ser if ser else g + " (D+W)"
            for c in CLASSES + [None]:
                allr = flat(pre, post, mode, series=sl, wk=wk, cls=c)
                lab = f"{lab0} {c or 'all'}"
                rs = [r for r in allr if r["pre"] - HALF / 100 >= 0.0099 and r["pre"] + HALF / 100 <= 0.9901]
                if not rs:
                    print(f"| {lab} | 0 | 0 | 0 / {len(allr)} | - | - | - | - | - | - | - | - | no data |")
                    continue
                dd = [r["d"] for r in rs]
                n = len(rs)
                reached = [x for x in dd if abs(x) >= HALF - 1e-9]
                beyond = [x for x in dd if abs(x) >= HALF + TICK_C - 1e-9]
                yb = sum(1 for x in dd if x <= -(HALF + TICK_C) + 1e-9)
                nb = sum(1 for x in dd if x >= HALF + TICK_C - 1e-9)
                loss = [max(0.0, abs(x) - HALF) for x in dd]
                cw = clusters_of(rs, lambda r: r["wk"], lambda r: (1.0, 1.0 if abs(r["d"]) >= HALF - 1e-9 else 0.0, 1.0 if abs(r["d"]) >= HALF + TICK_C - 1e-9 else 0.0, max(0.0, abs(r["d"]) - HALF)))
                (b_lo, b_hi), (l_lo, l_hi) = boot(cw, [(2, 0), (3, 0)])
                nwk, nev, nr = counts(rs)
                print(f"| {lab} | {nwk} | {nev} | {nr} / {len(allr)} | {f2(100 * len(reached) / n, 1)}% | {f2(100 * len(beyond) / n, 1)}% [{f2(100 * b_lo, 1)}, {f2(100 * b_hi, 1)}] | {f2(100 * yb / n, 1)}% | {f2(100 * nb / n, 1)}% | "
                      f"{f2(mean([abs(x) - HALF for x in reached])) if reached else '-'} | {f2(mean([abs(x) - HALF for x in beyond])) if beyond else '-'} | {f2(mean(loss))} [{f2(l_lo)}, {f2(l_hi)}] | {f2(mean(loss) / HALF, 2)} | {flag(nwk)} |")


def jackknife(pre, post, mode, series, cls):
    """leave-one-weekend-out range of the mean abs change and of P(abs d >= 3c)"""
    allr = flat(pre, post, mode, series=series, cls=cls)
    wks = sorted({r["wk"] for r in allr})
    out_a, out_p = [], []
    for w in wks:
        x = [r for r in allr if r["wk"] != w]
        out_a.append(mean([abs(r["d"]) for r in x]))
        out_p.append(100 * mean([1.0 if abs(r["d"]) >= HALF + TICK_C - 1e-9 else 0.0 for r in x]))
    return min(out_a), max(out_a), min(out_p), max(out_p), len(wks)


# ----------------------------------------------------------------------------------------------- report
def main():
    print("# P8 research: what a resting copper (and gold, silver, natgas) ladder quote costs through the Sunday 23:00Z CME reopen (2026-12-26)")
    print()
    print("Paper money, read only on data/.  Every number is printed by research/notes/p8-copper-reopen-cost-2026-12-26.py.  stdlib only.")
    print()
    print("## Header: frames, the three differences between history and recorded frames, and checks")
    print(f"frames used: {HIST_N} history frames (hourly, ts = END of hour, closing bid/ask of that hour, sizes 0, no perps) {U(min(t for t in FRAME_TS if FRAME_SRC[t] == 'hist'))} .. "
          f"{U(max(t for t in FRAME_TS if FRAME_SRC[t] == 'hist'))}; {REC_N} recorded frames {U(min(t for t in FRAME_TS if FRAME_SRC[t] == 'rec'))} .. {U(max(t for t in FRAME_TS if FRAME_SRC[t] == 'rec'))}.")
    print("Differences, which apply to every number below that uses a history frame: (1) yb/ya in a history frame are the CLOSING best bid and ask of that hour, one quote an hour "
          "and only for markets that traded in the hour, not a snapshot of the book at the frame time; (2) sizes are 0 (depth unknown), so no fill or queue statement is possible; "
          "(3) history frames carry no perps (the perp side comes from data/cache/perp_candles.json and, for the recorded weekend, data/meta/perp_bars.json).")
    print(f"cs per perp (recorded records): { {k: sorted(v) for k, v in CS.items() if k in PERP.values()} }")
    print(f"markets of the {len(SERIES)} series with a 'greater' strike: {len(STATIC)}; with at least one valid two-sided quote: {len(SER)}")
    gaps = [(a, b) for a, b in zip(FRAME_TS, FRAME_TS[1:]) if b - a > 7200]
    print("gaps between frames > 2 h: " + "; ".join(f"{U(a)} -> {U(b)} ({(b - a) / 3600:.1f} h)" for a, b in gaps))

    print("\n## T0 weekends and frame choice (frame ts; src hist/rec; copper rungs quoted in the frame)")
    print("| weekend (Fri) | kind | " + " | ".join(f"{p}" for p in PRES) + " | " + " | ".join(POSTS) + " |")
    print("|---|---|" + "---|" * (len(PRES) + len(POSTS)))
    for fr in FRI:
        cells = []
        for p in PRES:
            t = last_le(PRE_T[p](fr))
            cells.append(f"{U(t)} {FRAME_SRC[t]} ({sum(1 for k in FRAME_Q[t] if STATIC[k][0] in GROUPS['COPPER'])})" if t else "none")
        for p in POSTS:
            t = first_ge(POST_T[p](fr))
            cells.append(f"{U(t)} {FRAME_SRC[t]} ({sum(1 for k in FRAME_Q[t] if STATIC[k][0] in GROUPS['COPPER'])})" if t else "none (not yet)")
        kind = HOLIDAY.get(fr, "ordinary") if fr != dt.date(2026, 12, 25) else "HOLIDAY (Dec 24 early close, Dec 25 closed): NO POST YET, not scored"
        if fr == dt.date(2026, 10, 9):
            kind = "ordinary (Mon 10-12 is Columbus Day; CME metals schedule not verified here)"
        print(f"| {fr} | {kind} | " + " | ".join(cells) + " |")
    print("Note: US daylight time lasted to Sun 11-01 02:00 local, so the Friday close C is 21:00Z for Fridays up to 10-30 and 22:00Z after, and the Sunday reopen R is 22:00Z on the six weekends of Sep 18 .. Oct 23 "
          "and 23:00Z from the Oct 30 weekend on (the label SUN22/SUN23/P2330 is relative to R: R-1h, R, R+30min).  The first history frame is Fri 09-18 22:00Z, so the 09-18 weekend has no FRI frame (C = 21:00Z, no frame within 3 h before it).")
    print("History frame labelled R is the closing quote of the hour BEFORE R; the number of markets quoted jumps at that frame on every weekend (e.g. 273 -> 384 on 11-01, 143 vs 106 on 09-20), so part of the ladder's reopen "
          "repricing is already in the SUN23 frame; SUN22 -> P2330 contains it, SUN23 -> P2330 does not.")

    print("\n## T0b rungs entering each variant (copper D+W / all four groups), and why rungs were dropped")
    print("| PRE | POST | mode | copper rungs | copper weekends | copper events | all-group rungs | drops (all 8 series, summed over weekends) |")
    print("|---|---|---|---|---|---|---|---|")
    for mode in MODES:
        for p in PRES:
            for q in POSTS:
                rs = flat(p, q, mode, series=GROUPS["COPPER"])
                allr = flat(p, q, mode)
                dr = collections.Counter()
                for fr, (_, _, _, d) in rungs(p, q, mode).items():
                    dr.update(d)
                nwk, nev, nr = counts(rs)
                print(f"| {p} | {q} | {mode} | {nr} | {nwk} | {nev} | {len(allr)} | {dict(dr)} |")

    # reconciliation with the prior study ----------------------------------------------------------------------------
    print("\n## T0c reconciliation with research/notes/p8-reopen-gap-2026-12-26.md T1 (the prior study's 8 weekends 10-30..12-18 only; SUN22 = PRE Sun 22:00Z, POST first frame >= Mon 00:30Z, STRICT, the prior buckets 0.40-0.60 / 0.15-0.40,0.60-0.85 / 0.03-0.15,0.85-0.97)")
    prior = {("KXCOPPERD", "near"): (8, 20, 11.00), ("KXCOPPERD", "shoulder"): (8, 59, 6.98), ("KXCOPPERD", "wing"): (8, 43, 1.86),
             ("KXCOPPERW", "near"): (7, 21, 4.38), ("KXCOPPERW", "shoulder"): (8, 52, 4.07), ("KXCOPPERW", "wing"): (5, 19, 1.82)}
    print("| series | bucket | prior: weekends, rungs, mean abs c | this script: weekends, rungs, mean abs c | match |")
    print("|---|---|---|---|---|")
    allmatch = True
    for (s, b), (w0, n0, m0) in prior.items():
        rs = [r for r in flat("SUN22", "P0030", "STRICT", series=[s], wk=PRIOR_WK) if legacy_bucket(r["pre"]) == b]
        w1, _, n1 = counts(rs)
        m1 = mean([abs(r["d"]) for r in rs])
        ok = (w1 == w0 and n1 == n0 and abs(m1 - m0) < 0.006)
        allmatch &= ok
        print(f"| {s} | {b} | {w0}, {n0}, {m0:.2f} | {w1}, {n1}, {m1:.2f} | {'yes' if ok else 'NO'} |")
    print(f"RECONCILE with the prior study's copper rows: {'all 6 rows match' if allmatch else 'MISMATCH (see rows)'}")

    # ------------------------------------------------------------------------------------------------ (1) change tables
    HEAD = ("SUN22", "P2330", "STRICT")
    print("\n# PART 1: the YES-mid change over the reopen, copper (T1-series) then the other groups")
    for (pre, post, mode, tag) in [("SUN22", "P2330", "STRICT", "HEADLINE reopen-only"), ("SUN20", "P2330", "STRICT", "P8-05 pull-time counterfactual"),
                                   ("FRI", "P2330", "STRICT", "literal spec: Friday close to the first frame after the reopen"),
                                   ("SUN23", "P2330", "STRICT", "after the reopen instant only"),
                                   ("SUN22", "P0030", "STRICT", "prior study's frames"), ("SUN22", "P2330", "ASOF", "ASOF sensitivity"),
                                   ("FRI", "P2330", "ASOF", "FRI ASOF sensitivity")]:
        table_change(pre, post, mode, ["COPPER"], title=f"COPPER, {pre} -> {post}, {mode} ({tag}), all {len(SOLID)} scorable weekends")
    print("\n## T1j leave-one-weekend-out range (SUN22 -> P2330 STRICT, copper D+W): mean abs change and P(abs change >= 3c) when each one weekend is dropped in turn")
    print("| class | weekends | mean abs c: min .. max | P(abs d >= 3c) %: min .. max |")
    print("|---|---|---|---|")
    for c in CLASSES + [None]:
        lo, hi, plo, phi, nw = jackknife("SUN22", "P2330", "STRICT", GROUPS["COPPER"], c)
        print(f"| {c or 'all'} | {nw} | {lo:.2f} .. {hi:.2f} | {plo:.1f} .. {phi:.1f} |")
    print("\n## T2 ordinary weekends versus the holiday weekend (Thanksgiving 11-27; the 12-24/25 holiday weekend has no POST yet)")
    ordn = [f for f in SOLID if f not in HOLIDAY]
    for (pre, post, mode) in [("SUN22", "P2330", "STRICT"), ("FRI", "P2330", "STRICT")]:
        table_change(pre, post, mode, ["COPPER"], wk=set(ordn), title=f"COPPER ORDINARY weekends only ({len(ordn)}), {pre} -> {post} {mode}")
        table_change(pre, post, mode, ["COPPER"], wk=set(HOLIDAY), title=f"COPPER HOLIDAY weekend 2026-11-27 alone (1 cluster), {pre} -> {post} {mode}")
    print("\n## T3 the second table: gold, silver, natgas (SUN22 -> P2330 STRICT, FRI -> P2330 STRICT, SUN22 -> P2330 ASOF)")
    for (pre, post, mode) in [("SUN22", "P2330", "STRICT"), ("FRI", "P2330", "STRICT"), ("SUN22", "P2330", "ASOF")]:
        table_change(pre, post, mode, ["GOLD", "SILVER", "NATGAS"], title=f"GOLD / SILVER / NATGAS, {pre} -> {post} {mode}, all {len(SOLID)} scorable weekends")

    # ------------------------------------------------------------------------------------------------ (3) maker cost
    print("\n# PART 3: the maker's cost (symmetric YES and NO quotes, half-spread 2 ticks, held through the reopen)")
    for (pre, post, mode, tag) in [("SUN22", "P2330", "STRICT", "HEADLINE reopen-only"), ("SUN20", "P2330", "STRICT", "P8-05 pull-time counterfactual"),
                                   ("FRI", "P2330", "STRICT", "literal spec"), ("SUN23", "P2330", "STRICT", "after the reopen instant only"),
                                   ("SUN22", "P2330", "ASOF", "ASOF sensitivity"), ("SUN20", "P2330", "ASOF", "SUN20 ASOF sensitivity")]:
        table_cost(pre, post, mode, ["COPPER"], title=f"COPPER, {pre} -> {post}, {mode} ({tag})")
    for (pre, post, mode) in [("SUN22", "P2330", "STRICT"), ("SUN20", "P2330", "STRICT")]:
        table_cost(pre, post, mode, ["COPPER"], wk=set(ordn), title=f"COPPER ORDINARY weekends only, {pre} -> {post} {mode}")
        table_cost(pre, post, mode, ["COPPER"], wk=set(HOLIDAY), title=f"COPPER HOLIDAY weekend 2026-11-27 alone, {pre} -> {post} {mode}")
    for (pre, post, mode) in [("SUN22", "P2330", "STRICT")]:
        table_cost(pre, post, mode, ["GOLD", "SILVER", "NATGAS"], title=f"GOLD / SILVER / NATGAS, {pre} -> {post} {mode}")

    # per-weekend copper table
    print("\n## T4 copper per weekend: rungs, mean abs and signed change by class, SUN22 -> P2330 STRICT and FRI -> P2330 STRICT")
    print("| weekend | kind | variant | near: n, signed, abs | shoulder: n, signed, abs | wing: n, signed, abs | events | PRE frame -> POST frame |")
    print("|---|---|---|---|---|---|---|---|")
    for fr in SOLID:
        for pre in ("SUN22", "FRI"):
            rs, fp, fq, _ = rungs(pre, "P2330", "STRICT")[fr]
            rs = [r for r in rs if r["series"] in GROUPS["COPPER"]]
            cells = []
            for c in CLASSES:
                x = [r["d"] for r in rs if r["cls"] == c]
                cells.append(f"{len(x)}, {f2(mean(x)) if x else '-'}, {f2(mean([abs(v) for v in x])) if x else '-'}")
            print(f"| {fr} | {HOLIDAY.get(fr, 'ordinary')} | {pre} | " + " | ".join(cells) + f" | {len({r['event'] for r in rs})} | {U(fp) if fp else '-'} -> {U(fq) if fq else '-'} |")

    control_section()
    repost_section()
    perp_section()
    live_section()
    print("\n## END")



def control_section():
    """No-reopen control: the same measurement over 2-hour windows while the futures are shut (Saturday 12:00-14:00, 16:00-18:00, Sunday 10:00-12:00 UTC), STRICT."""
    print("\n## T10 control: the same change and the same maker numbers over 2-hour windows with NO reopen (futures shut): Sat 12:00->14:00, Sat 16:00->18:00, Sun 10:00->12:00 UTC (STRICT, pooled; cluster = weekend)")
    wins = [("Sat 12-14", 1 * 86400 + 12 * 3600, 1 * 86400 + 14 * 3600), ("Sat 16-18", 1 * 86400 + 16 * 3600, 1 * 86400 + 18 * 3600), ("Sun 10-12", 2 * 86400 + 10 * 3600, 2 * 86400 + 12 * 3600)]
    rs_all = []
    for fr in SOLID:
        for lab, a, b in wins:
            rs, fp, fq, _ = build_t(fr, utc(fr) + a, utc(fr) + b, "STRICT")
            for r in rs:
                r["wk"] = fr
                r["event"] = (r["event"], lab)
                rs_all.append(r)
    print("| cell | weekends | events | rungs | mean signed c [weekend-cluster 95% CI] | mean abs c [CI] | median abs | P(abs d >= 3c) % [CI] (rungs with both quotes placeable) | E[pick-off loss] per rung, c | reopen SUN22->P2330 for comparison: mean abs c / P(abs d >= 3c) % (E loss) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for c in CLASSES + [None]:
        x = [r for r in rs_all if r["series"] in GROUPS["COPPER"] and (c is None or r["cls"] == c)]
        y = flat("SUN22", "P2330", "STRICT", series=GROUPS["COPPER"], cls=c)
        if not x:
            continue
        cw = clusters_of(x, lambda r: r["wk"], lambda r: (abs(r["d"]), r["d"], 1.0, 1.0 if abs(r["d"]) >= 3 - 1e-9 else 0.0))
        (a_lo, a_hi), (s_lo, s_hi), _unused = boot(cw, [(0, 2), (1, 2), (3, 2)])
        ab = sorted(abs(r["d"]) for r in x)
        med = ab[len(ab) // 2] if len(ab) % 2 else (ab[len(ab) // 2 - 1] + ab[len(ab) // 2]) / 2
        nwk, nev, nr = counts(x)
        plc = lambda r: r["pre"] - 0.02 >= 0.0099 and r["pre"] + 0.02 <= 0.9901
        xp, yp = [r for r in x if plc(r)], [r for r in y if plc(r)]
        cwp = clusters_of(xp, lambda r: r["wk"], lambda r: (1.0 if abs(r["d"]) >= 3 - 1e-9 else 0.0, 1.0))
        (p_lo, p_hi), = boot(cwp, [(0, 1)])
        print(f"| COPPER (D+W) {c or 'all'} | {nwk} | {nev} | {nr} | {f2(mean([r['d'] for r in x]))} {ci((s_lo, s_hi))} | {f2(mean(ab))} {ci((a_lo, a_hi))} | {f2(med)} | "
              f"{f2(100 * mean([1.0 if abs(r['d']) >= 3 - 1e-9 else 0.0 for r in xp]), 1)} [{f2(100 * p_lo, 1)}, {f2(100 * p_hi, 1)}] | {f2(mean([max(0.0, abs(r['d']) - 2) for r in xp]))} | "
              f"{f2(mean([abs(r['d']) for r in y]))} / {f2(100 * mean([1.0 if abs(r['d']) >= 3 - 1e-9 else 0.0 for r in yp]), 1)} (E loss {f2(mean([max(0.0, abs(r['d']) - 2) for r in yp]))}) |")


def repost_section():
    """What is still to come after P8-05's 23:30Z repost: first frame at or after R+30min -> first frame at or after R+90min (STRICT)."""
    print("\n## T11 repricing still to come after the 23:30Z repost: PRE = first frame at or after R+30min (history: R+1h frame), POST = first frame at or after R+90min (history: R+2h frame), STRICT, copper D+W; cluster = weekend")
    print("| cell | weekends | events | rungs | mean signed c [weekend-cluster 95% CI] | mean abs c [CI] | median abs | P(abs d >= 3c) % (both quotes placeable) | E[pick-off loss] per rung c | compare: SUN22->P2330 mean abs / P(>=3c) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    rs_all = []
    for fr in SOLID:
        rs, fp, fq, _ = build_t(fr, R(fr) + 1800, R(fr) + 5400, "STRICT", pre_first=True)
        rs_all += rs
    plc = lambda r: r["pre"] - 0.02 >= 0.0099 and r["pre"] + 0.02 <= 0.9901
    for c in CLASSES + [None]:
        x = [r for r in rs_all if r["series"] in GROUPS["COPPER"] and (c is None or r["cls"] == c)]
        y = flat("SUN22", "P2330", "STRICT", series=GROUPS["COPPER"], cls=c)
        if not x:
            continue
        cw = clusters_of(x, lambda r: r["wk"], lambda r: (abs(r["d"]), r["d"], 1.0))
        (a_lo, a_hi), (s_lo, s_hi) = boot(cw, [(0, 2), (1, 2)])
        xp = [r for r in x if plc(r)]
        ab = sorted(abs(r["d"]) for r in x)
        med = ab[len(ab) // 2] if len(ab) % 2 else (ab[len(ab) // 2 - 1] + ab[len(ab) // 2]) / 2
        nwk, nev, nr = counts(x)
        print(f"| COPPER (D+W) {c or 'all'} | {nwk} | {nev} | {nr} | {f2(mean([r['d'] for r in x]))} {ci((s_lo, s_hi))} | {f2(mean(ab))} {ci((a_lo, a_hi))} | {f2(med)} | "
              f"{f2(100 * mean([1.0 if abs(r['d']) >= 3 - 1e-9 else 0.0 for r in xp]), 1)} | {f2(mean([max(0.0, abs(r['d']) - 2) for r in xp]))} | "
              f"{f2(mean([abs(r['d']) for r in y]))} / {f2(100 * mean([1.0 if abs(r['d']) >= 3 - 1e-9 else 0.0 for r in y if plc(r)]), 1)} |")

# ----------------------------------------------------------------------------------------------- (2) perp
def load_perp():
    cand = json.load(open(DATA / "cache" / "perp_candles.json"))
    bars = json.load(open(DATA / "meta" / "perp_bars.json"))
    return cand["candles"], bars, cand["ts"]


def cs_of(tk):
    s = CS.get(tk) or {1.0}
    return sorted(s)[0]


def candle_pre(rows, t):
    """last candle ending at or before t -> row"""
    ts = [r[0] for r in rows]
    i = bisect.bisect_right(ts, t)
    return rows[i - 1] if i else None


def candle_post(rows, t):
    ts = [r[0] for r in rows]
    i = bisect.bisect_left(ts, t)
    return rows[i] if i < len(rows) else None


def perp_gap(rows, pre_ts, post_ts, cs, wk_start):
    """PRE candle = last candle ending at or before pre_ts and not earlier than the Friday 00:00Z of the weekend (a shut perp's last candle is Friday's);
    POST candle = first candle ending at or after post_ts (within 1 h)."""
    a, b = candle_pre(rows, pre_ts), candle_post(rows, post_ts)
    if a is None or b is None or a[0] < wk_start or b[0] - post_ts > 3600:
        return None
    return {"a": a, "b": b, "dS": (b[4] - a[4]) / cs, "bp": 1e4 * (b[4] / a[4] - 1), "bp_open": 1e4 * (b[1] / a[4] - 1)}


def slopes(rs):
    """attach 'slope' (prob per $) to each rung of one weekend's list, per event"""
    byev = collections.defaultdict(list)
    for r in rs:
        byev[r["event"]].append(r)
    for ev, lst in byev.items():
        lst.sort(key=lambda r: r["K"])
        n = len(lst)
        for i, r in enumerate(lst):
            if n < 3:
                r["slope"] = None
                continue
            lo, hi = (lst[i - 1], lst[i + 1]) if 0 < i < n - 1 else ((lst[0], lst[1]) if i == 0 else (lst[-2], lst[-1]))
            dk = hi["K"] - lo["K"]
            r["slope"] = (lo["pre"] - hi["pre"]) / dk if dk > 0 else None


def regress(act, imp):
    sxy = sum(a * b for a, b in zip(act, imp))
    sxx = sum(b * b for b in imp)
    syy = sum(a * a for a in act)
    b = sxy / sxx if sxx > 0 else float("nan")
    r2 = 1 - sum((a - c) ** 2 for a, c in zip(act, imp)) / syy if syy > 0 else float("nan")
    corr = float("nan")
    if len(act) > 2 and sd(act) > 0 and sd(imp) > 0:
        ma, mi = mean(act), mean(imp)
        corr = sum((a - ma) * (c - mi) for a, c in zip(act, imp)) / math.sqrt(sum((a - ma) ** 2 for a in act) * sum((c - mi) ** 2 for c in imp))
    same = sum(1 for a, c in zip(act, imp) if a * c > 0)
    return b, r2, corr, same


GAPS = {}


def perp_section():
    global GAPS
    candles, bars, cts = load_perp()
    print("\n# PART 2: the perp's own reopen gap and how much of the ladder's mid change it explains")
    print(f"perp_candles.json written {U(cts)}; field: candle row [ts_end, open, high, low, close, volume] (a candle's ts is its period END), price in dollars per contract; "
          f"$/unit = price / cs with cs {{ {', '.join(f'{k}: {sorted(CS[k])}' for k in PERP.values())} }} (copper cs 1.0: the price IS $/lb; gold $/oz; silver $/oz; HH $/MMBtu).  "
          "bp = 1e4 x (price_post / price_pre - 1) on the candle close (or open where stated).")
    first_c = min(r[0] for r in candles["KXCOPPERPERP"])
    print(f"Perp candles exist from {U(first_c)} only, so the weekends of Sep 18 .. Nov 20 have no perp comparison: 4 weekends (Nov 27, Dec 4, Dec 11, Dec 18).")
    print("\n## T5 perp gap per weekend: PRE = last candle ending at or before the Friday close C (the last print before the shut for copper and natgas), POST = the first candle ending after the Sunday reopen R "
          "(the Mon 00:00 candle = the first hour traded after 23:00Z); gold and silver trade through the weekend, so for them a 'weekend' gap includes the weekend's own moves and the reopen-hour return is shown separately")
    print("| weekend | kind | perp | PRE candle end | PRE close ($/unit) | candles between PRE and POST | POST candle end | POST open ($/unit) | POST close ($/unit) | gap to OPEN bp | gap to CLOSE (1 h) bp | to 2nd candle close bp | "
          "close of candle ending R vs POST close: reopen-hour bp | candle ending R exists |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for g, tk in PERP.items():
        rows = candles.get(tk, [])
        cs = cs_of(tk)
        for fr in SOLID:
            f0 = utc(fr)
            a = candle_pre(rows, utc(fr, close_h(fr)))
            b = candle_post(rows, R(fr) + 1)
            if not a or not b or a[0] < f0 or b[0] > R(fr) + 2 * 3600:
                continue            # weekends before the candle file starts are listed once above
            between = [r for r in rows if a[0] < r[0] < b[0]]
            c2 = candle_post(rows, R(fr) + 3601)
            cr = [r for r in rows if abs(r[0] - R(fr)) < 1]
            print(f"| {fr} | {HOLIDAY.get(fr, 'ordinary')} | {tk} | {U(a[0])} | {f2(a[4] / cs, 4)} | {len(between)} | {U(b[0])} | {f2(b[1] / cs, 4)} | {f2(b[4] / cs, 4)} | "
                  f"{f2(1e4 * (b[1] / a[4] - 1), 1)} | {f2(1e4 * (b[4] / a[4] - 1), 1)} | {f2(1e4 * (c2[4] / a[4] - 1), 1) if c2 else '-'} | "
                  f"{f2(1e4 * (b[4] / cr[0][4] - 1), 1) if cr else 'n/a'} | {'yes' if cr else 'no'} |")
    print("\n### T5s perp gap summary over the weekends with candles (cluster = weekend): signed and absolute, bp of the candle close (first traded hour after R) and of the first print (candle open)")
    print("| perp | weekends | gap to CLOSE bp: values | mean signed | mean abs | SD | gap to OPEN bp: values | mean signed | mean abs | $/unit of the close gap: values |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    GAPS = {}
    for g, tk in PERP.items():
        rows = candles.get(tk, [])
        cs = cs_of(tk)
        cl_, op_, dl_ = [], [], []
        for fr in SOLID:
            a = candle_pre(rows, utc(fr, close_h(fr)))
            b = candle_post(rows, R(fr) + 1)
            if not a or not b or a[0] < utc(fr) or b[0] > R(fr) + 2 * 3600:
                continue
            cl_.append(1e4 * (b[4] / a[4] - 1))
            op_.append(1e4 * (b[1] / a[4] - 1))
            dl_.append((b[4] - a[4]) / cs)
        GAPS[g] = (cl_, op_, dl_)
        print(f"| {tk} | {len(cl_)} | {', '.join(f'{v:.1f}' for v in cl_)} | {f2(mean(cl_), 1)} | {f2(mean([abs(v) for v in cl_]), 1)} | {f2(sd(cl_), 1)} | {', '.join(f'{v:.1f}' for v in op_)} | {f2(mean(op_), 1)} | {f2(mean([abs(v) for v in op_]), 1)} | {', '.join(f'{v:.4f}' for v in dl_)} |")
    print("\nCopper perp: last candle end before each weekend shut (holiday evidence): " + "; ".join(
        f"{fr}: {U(candle_pre(candles['KXCOPPERPERP'], utc(fr, close_h(fr)))[0])}" for fr in SOLID
        if candle_pre(candles['KXCOPPERPERP'], utc(fr, close_h(fr))) and candle_pre(candles['KXCOPPERPERP'], utc(fr, close_h(fr)))[0] >= utc(fr, 0)))
    last = candles["KXCOPPERPERP"][-1]
    print(f"Holiday weekend 12-24/25: last copper perp candle ends {U(last[0])}, close {last[4] / cs_of('KXCOPPERPERP'):.4f} $/lb; the candle file ends there, so the 12-27 gap is not in the data.")

    # bars for the 12-18 weekend and now
    print("\n## T6 copper perp 30-min bars (data/meta/perp_bars.json rows [ts, mid, ref, spread, open]; mid, ref and spread in $/lb since cs = 1) around the 12-20 reopen, and the frozen state now")
    rows = bars["KXCOPPERPERP"]
    print("| bar ts | mid $/lb | ref $/lb | spread $/lb | open |")
    print("|---|---|---|---|---|")
    t0 = utc(dt.date(2026, 12, 20), 21)
    for r in rows:
        if t0 <= r[0] <= t0 + 5 * 3600:
            print(f"| {U(r[0])} | {r[1]:.4f} | {r[2]:.4f} | {r[3]:.4f} | {r[4]} |")
    pre_b = [r for r in rows if r[0] <= utc(dt.date(2026, 12, 20), 22) and r[4] == 0]
    post_b = [r for r in rows if r[0] >= utc(dt.date(2026, 12, 20), 23, 30) and r[4] == 1]
    cc = candles["KXCOPPERPERP"]
    if pre_b and post_b:
        a, b = pre_b[-1], post_b[0]
        ca, cb = candle_pre(cc, utc(dt.date(2026, 12, 18), 22)), candle_post(cc, utc(dt.date(2026, 12, 21), 0))
        print(f"bars: last shut bar {U(a[0])} mid {a[1]:.4f} ref {a[2]:.4f}; first open bar at or after 23:30Z {U(b[0])} mid {b[1]:.4f} ref {b[2]:.4f}: mid change {1e4 * (b[1] / a[1] - 1):.1f} bp, "
              f"ref change {1e4 * (b[2] / a[2] - 1):.1f} bp; the Mon 12-21 00:00 candle close vs the Fri 12-18 22:00 candle close: {1e4 * (cb[4] / ca[4] - 1):.1f} bp, its open {1e4 * (cb[1] / ca[4] - 1):.1f} bp.")
    now = rows[-1]
    print(f"frozen state now: last bar {U(now[0])} mid {now[1]:.4f} ref {now[2]:.4f} spread {now[3]:.4f} open {now[4]} ($/lb); last candle close {last[4]:.4f} $/lb at {U(last[0])}.")

    # explained
    print("\n## T7 how much of the ladder's mid change the perp gap explains")
    print("Pair = (weekend, event): actual = mean change of the event's rungs of the class (c); implied = mean over the same rungs of  ladder slope(-d mid/d strike, per $) x perp gap ($/unit) x 100 (c).  "
          "Perp gap = POST candle close - PRE candle close (candle ending at or before the PRE frame ts and not before that Friday; candle ending at or after the POST frame ts), $/unit = price/cs.  "
          "b = least-squares slope of actual on implied through the origin (1 = the ladder moved exactly as the perp gap implies); unit-slope R2 = 1 - sum(actual-implied)^2 / sum(actual^2) (negative = worse than predicting 0); corr = Pearson.  "
          "'by weekend' rows first average the pairs of one weekend (cluster = weekend).  Weekends with perp candles: Nov 27, Dec 4, Dec 11, Dec 18 (4 clusters at most): every row is uninformative under the 10-cluster rule.")
    print("| group | variant | class | level | weekends | pairs | rungs | mean abs actual c | mean abs implied c | mean signed actual c | mean signed implied c | corr | b through origin | unit-slope R2 | same sign | flag |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    detail = []
    for g, tk in PERP.items():
        rows_c = candles.get(tk, [])
        cs = cs_of(tk)
        for (pre, post, mode) in [("SUN22", "P2330", "STRICT"), ("SUN23", "P2330", "STRICT"), ("FRI", "P2330", "STRICT"), ("SUN20", "P2330", "STRICT")]:
            for cl_ in ("near", "shoulder"):
                pairs = []
                nrung = 0
                for fr in SOLID:
                    rs, fp, fq, _ = rungs(pre, post, mode)[fr]
                    rs = [r for r in rs if r["series"] in GROUPS[g]]
                    if not rs or fp is None or fq is None:
                        continue
                    gap = perp_gap(rows_c, fp, fq, cs, utc(fr))
                    if gap is None:
                        continue
                    slopes(rs)
                    byev = collections.defaultdict(list)
                    for r in rs:
                        if r["cls"] == cl_ and r.get("slope") is not None:
                            byev[r["event"]].append(r)
                    for ev, lst in byev.items():
                        act = mean([r["d"] for r in lst])
                        imp = mean([100.0 * r["slope"] * gap["dS"] for r in lst])
                        pairs.append((fr, ev, act, imp, len(lst)))
                        nrung += len(lst)
                        detail.append((g, pre, cl_, fr, ev, act, imp, len(lst), gap["bp"], gap["dS"], mean([r["slope"] for r in lst])))
                if not pairs:
                    print(f"| {g} | {pre}->{post} {mode} | {cl_} | - | 0 | 0 | 0 | - | - | - | - | - | - | - | - | no pairs |")
                    continue
                wk = collections.defaultdict(list)
                for p_ in pairs:
                    wk[p_[0]].append(p_)
                for level, pl in (("event", pairs), ("weekend", [(w, "", mean([x[2] for x in v]), mean([x[3] for x in v]), 0) for w, v in sorted(wk.items())])):
                    act = [x[2] for x in pl]
                    imp = [x[3] for x in pl]
                    b, r2, corr, same = regress(act, imp)
                    print(f"| {g} | {pre}->{post} {mode} | {cl_} | {level} | {len(wk)} | {len(pl)} | {nrung} | {f2(mean([abs(a) for a in act]))} | {f2(mean([abs(c) for c in imp]))} | "
                          f"{f2(mean(act))} | {f2(mean(imp))} | {f2(corr)} | {f2(b)} | {f2(r2)} | {same}/{len(pl)} | uninformative (<10 clusters) |")
    print("\n### T7b the pairs behind the copper rows (near money; perp gap in bp and $/lb; slope in probability per $; actual and implied in cents)")
    print("| PRE variant | weekend | event | near rungs | actual c | implied c | perp gap bp | perp gap $/lb | mean slope per $ |")
    print("|---|---|---|---|---|---|---|---|---|")
    for d in detail:
        if d[0] == "COPPER" and d[2] == "near" and d[1] in ("SUN22", "FRI"):
            print(f"| {d[1]} | {d[3]} | {d[4]} | {d[7]} | {f2(d[5])} | {f2(d[6])} | {f2(d[8], 1)} | {f2(d[9], 4)} | {f2(d[10], 3)} |")

    print("\n## T8 copper: per weekend, the perp gap next to the ladder's mean signed change by class (SUN22 -> P2330 STRICT; gap = Fri last candle close to the Mon 00:00 candle close)")
    print("| weekend | kind | perp gap bp | perp gap $/lb | ladder near mean abs c | near mean signed c | shoulder mean signed c | wing mean signed c | rungs near/shoulder/wing |")
    print("|---|---|---|---|---|---|---|---|---|")
    rows_c = candles["KXCOPPERPERP"]
    for fr in SOLID:
        rs, fp, fq, _ = rungs("SUN22", "P2330", "STRICT")[fr]
        rs = [r for r in rs if r["series"] in GROUPS["COPPER"]]
        gap = perp_gap(rows_c, fp, fq, 1.0, utc(fr)) if fp and fq else None
        x = {c: [r["d"] for r in rs if r["cls"] == c] for c in CLASSES}
        print(f"| {fr} | {HOLIDAY.get(fr, 'ordinary')} | {f2(gap['bp'], 1) if gap else 'no candles'} | {f2(gap['dS'], 4) if gap else '-'} | "
              f"{f2(mean([abs(v) for v in x['near']])) if x['near'] else '-'} | {f2(mean(x['near'])) if x['near'] else '-'} | {f2(mean(x['shoulder'])) if x['shoulder'] else '-'} | "
              f"{f2(mean(x['wing'])) if x['wing'] else '-'} | {len(x['near'])}/{len(x['shoulder'])}/{len(x['wing'])} |")


# ----------------------------------------------------------------------------------------------- now
def live_section():
    print("\n# PART 4: the live copper rungs for the 12-27 23:00Z reopen (newest recorded frame; the pre-registered read)")
    last = max(t for t in FRAME_TS if FRAME_SRC[t] == "rec")
    q = FRAME_Q[last]
    print(f"newest recorded frame {U(last)} (every perp but gold and silver shut).  Class from the mid (near |mid-0.5|<=0.15, shoulder <=0.35, wing beyond).")
    evs = collections.defaultdict(list)
    for mid, (yb, ya) in q.items():
        s, ev, K, close = STATIC[mid]
        if s in GROUPS["COPPER"] and close > last:
            evs[(close, ev)].append((K, yb, ya, mid))
    print("| event | closes | strike | yb | ya | mid | class | spread c | slope per $ | $ gap that moves this rung 3c | bp of 5.50 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for (close, ev), lst in sorted(evs.items()):
        lst.sort()
        n = len(lst)
        for i, (K, yb, ya, mid) in enumerate(lst):
            m = (yb + ya) / 2
            if n >= 3:
                lo, hi = (lst[i - 1], lst[i + 1]) if 0 < i < n - 1 else ((lst[0], lst[1]) if i == 0 else (lst[-2], lst[-1]))
                sl = (((lo[1] + lo[2]) / 2) - ((hi[1] + hi[2]) / 2)) / (hi[0] - lo[0])
            else:
                sl = None
            g3 = 0.03 / sl if sl and sl > 0 else None
            print(f"| {ev} | {U(close)} | {K} | {yb:.2f} | {ya:.2f} | {m:.3f} | {klass(m)} | {100 * (ya - yb):.0f} | {f2(sl, 3) if sl is not None else '-'} | "
                  f"{f2(g3, 3) if g3 else '-'} | {f2(1e4 * g3 / 5.5, 0) if g3 else '-'} |")
    print("\n(P8-05 quotes T5.50 and T5.52 of KXCOPPERD-26DEC2817, the Monday 12-28 daily.)")
    # ladder centre vs frozen perp
    for (close, ev), lst in sorted(evs.items()):
        lst.sort()
        cen = None
        for a, b in zip(lst, lst[1:]):
            ma, mb = (a[1] + a[2]) / 2, (b[1] + b[2]) / 2
            if ma >= 0.5 >= mb and ma > mb:
                cen = a[0] + (ma - 0.5) / (ma - mb) * (b[0] - a[0])
                break
        print(f"ladder centre (YES mid = 0.50) of {ev}: {f2(cen, 3) if cen else 'none'} $/lb")
    print("Frozen copper perp: see T6 (bars mid/ref) and the last candle close above; the ladder centre minus the frozen perp price is the part of the reopen the ladder already carries.")
    cand = load_perp()[0]["KXCOPPERPERP"]
    lc = cand[-1][4]
    print(f"Ladder centre of the 12-28 daily minus the last perp candle close ({lc:.4f} $/lb at {U(cand[-1][0])}): see above; centre 5.510 -> {1e4 * (5.510 / lc - 1):.1f} bp.")
    # T9: today's slope x each observed copper perp gap
    ev = [(c, e) for (c, e) in evs if "26DEC2817" in e]
    if ev:
        lst = sorted(evs[ev[0]])
        n = len(lst)
        sl = {}
        for i, (K, yb, ya, mid) in enumerate(lst):
            lo, hi = (lst[i - 1], lst[i + 1]) if 0 < i < n - 1 else ((lst[0], lst[1]) if i == 0 else (lst[-2], lst[-1]))
            sl[K] = (((lo[1] + lo[2]) / 2) - ((hi[1] + hi[2]) / 2)) / (hi[0] - lo[0])
        print("\n## T9 what the observed copper perp reopen gaps would do to the two P8-05 rungs at today's ladder slope (slope per $ from the newest frame; implied change = slope x gap $ x 100; no ladder pre-pricing assumed)")
        print("| gap | bp | $/lb | T5.50 implied c | T5.52 implied c | >= 3c on either (beyond a 2-tick quote by a tick) |")
        print("|---|---|---|---|---|---|")
        cl_, op_, dl_ = GAPS.get("COPPER", ([], [], []))
        for lab, v in [("Nov 27 (holiday) close", 0), ("Dec 4 close", 1), ("Dec 11 close", 2), ("Dec 18 close", 3)]:
            if v < len(cl_):
                a550, a552 = 100 * sl.get(5.5, float("nan")) * dl_[v], 100 * sl.get(5.52, float("nan")) * dl_[v]
                print(f"| {lab} | {cl_[v]:.1f} | {dl_[v]:.4f} | {a550:.1f} | {a552:.1f} | {'yes' if max(abs(a550), abs(a552)) >= 3 else 'no'} |")
        print(f"slope per $ today: T5.50 {sl.get(5.5, float('nan')):.2f}, T5.52 {sl.get(5.52, float('nan')):.2f}; a perp gap of {1e4 * (0.02 / sl.get(5.5, 1)) / 5.5:.1f} bp ({0.02 / sl.get(5.5, 1):.4f} $/lb) moves T5.50 by 2c (the half-spread) and {1e4 * (0.03 / sl.get(5.5, 1)) / 5.5:.1f} bp ({0.03 / sl.get(5.5, 1):.4f} $/lb) by 3c (beyond the quote by one tick).")


if __name__ == "__main__":
    main()
