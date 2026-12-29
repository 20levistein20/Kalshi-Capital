#!/usr/bin/env python3
"""CROSSTENOR-628: deconstruction of the calibration cell "YES ALL 0-2h 90-100" (taker YES bought at a mid of 90-100c
in the last two hours, held to settlement, nested rungs of one event = one bet).  Read-only on data/.
Run:  python3 research/notes/crosstenor-628-2026-12-28.py > research/notes/crosstenor-628-2026-12-28.out.txt

PRE-DECLARATION (written before any history or split number was looked at; the recorded-sample cell numbers had
been seen in research/calibration/latest.md):
  * Observation = scripts/calibration.py's rule exactly: per market and horizon bucket, the two-sided frame nearest
    the bucket target (0-2h -> 1 h, 2-6h -> 4 h, 6-24h -> 12 h), ts < close and ts < settle, taker price = the
    recorded best ask, fee = ceil(0.07*mult*C*P*(1-P)) on a 100 lot, held to settlement.
  * Unit = the UTC close day (events of one close day are one bet-day); nested rungs of one event are one bet.
  * Walk-forward (ONE pre-declared split): the history panel's close days (hourly closing quotes, 2026-08-14 .. 12-19)
    are cut at their median close day.  Grid = {0-2h, 2-6h, 6-24h} x {YES, NO} x {YES-mid bands 0-10, 10-25, 75-90,
    90-100} = 24 cells.  FIT on the first half: among cells with >= 15 close days and >= 30 events take the largest
    net-per-close-day t.  SCORE that cell on the second half.  The assigned cell (YES 0-2h 90-100) is scored on both
    halves whatever the fit picks.  Cells looked at in the whole study are counted at the end (TRIED).
  * Kill/accept bars fixed in advance: a cell is a seat only if (a) >= 20 independent close days, (b) it still earns
    > +1c net after dropping its best close day AND its best series, (c) the calibrated-quote null (one uniform
    draw per event decides every nested rung) gives p <= 0.05 for the mean AND for the count of losing events,
    (d) the mirror cell does not pay the same sign for the same reason, (e) displayed size at the ask >= 50.
"""
import collections
import math
import pathlib
import random
import statistics
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
from _common import DATA                       # noqa: E402
from engine import panel                       # noqa: E402
from engine.fees import kalshi_fee             # noqa: E402
import calibration as cal                      # noqa: E402
import cell as cellmod                         # noqa: E402

TRIED = 0
HORIZ = cal.HORIZONS
PRICES = cal.PRICES


def P(*a, **k):
    print(*a, **k)


def fee_pc(px, mult=1.0, lot=100):
    return kalshi_fee(px, lot, mult) / lot


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def tenor_of(series, life_h):
    s = series
    if s.endswith("15M"):
        return "15min"
    if s in ("KXPLATINUMH", "KXPALLADIUMH") or (s.endswith("H") and life_h is not None and life_h <= 3.0):
        return "hourly"
    if any(k in s for k in ("MAX", "MIN", "HIT", "PEAK")):
        return "path"
    if "MON" in s or s.endswith("M") and "AAAGASC" not in s:
        return "monthly"
    if "WEEKLY" in s or s.endswith("W") or "GASW" in s or "GASCDW" in s or s.endswith("WNJ"):
        return "weekly"
    if s.startswith("KXAAAGASCD"):
        return "state-daily"
    return "daily"


# ------------------------------------------------------------------------------------------- scanning
def scan(frames, results):
    """calibration.py's selection for every horizon bucket. Returns {(id, label): dict}."""
    best = {}
    for fr in frames:
        if not fr.get("ok"):
            continue
        ts = float(fr["ts"])
        for m in fr.get("markets") or []:
            mid = m.get("id")
            r = results.get(mid)
            if r is None:
                continue
            close = m.get("close")
            if close is None or ts >= close or ts >= r[1]:
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
                continue
            h = (close - ts) / 3600.0
            label, target = cal.horizon_of(h)
            key, dist = (mid, label), abs(h - target)
            cur = best.get(key)
            if cur is None or dist < cur["dist"]:
                f = m.get("fee") or []
                best[key] = {"dist": dist, "id": mid, "ts": ts, "h": h, "event": m.get("event") or mid,
                             "series": m.get("series") or "?", "close": close, "open": m.get("open"),
                             "yb": yb, "ya": ya, "ybs": m.get("ybs") or 0.0, "yas": m.get("yas") or 0.0,
                             "stype": (m.get("strike") or {}).get("type"), "floor": (m.get("strike") or {}).get("floor"),
                             "mult": f[1] if len(f) > 1 and f[1] is not None else 1.0, "pay": r[0], "label": label,
                             "src": "candles" if m.get("hist") else "recorded"}
    out = []
    for (mid, label), o in best.items():
        o["mid"] = (o["yb"] + o["ya"]) * 50.0
        o["price"] = cal.price_of(o["mid"])
        o["spread"] = (o["ya"] - o["yb"]) * 100.0
        o["tenor"] = tenor_of(o["series"], (o["close"] - o["open"]) / 3600.0 if o.get("open") else None)
        o["day"] = day_of(o["close"])
        na = 1.0 - o["yb"]
        o["yes_net"] = (o["pay"] - o["ya"] - fee_pc(o["ya"], o["mult"])) * 100.0
        o["no_net"] = ((1.0 - o["pay"]) - na - fee_pc(na, o["mult"])) * 100.0
        out.append(o)
    return out


def ladders(frames, need):
    """{(event, ts): [(floor, yb, ya, ybs, yas, id)]} for 'greater' rungs, only for the (event, ts) pairs in `need`
    (all rungs with a bid or an ask, one-sided included)."""
    got = collections.defaultdict(list)
    for fr in frames:
        if not fr.get("ok"):
            continue
        ts = float(fr["ts"])
        for m in fr.get("markets") or []:
            ev = m.get("event")
            if (ev, ts) in need and (m.get("strike") or {}).get("type") in ("greater", "greater_or_equal"):
                got[(ev, ts)].append(((m["strike"] or {}).get("floor"), m.get("yb"), m.get("ya"),
                                      m.get("ybs") or 0.0, m.get("yas") or 0.0, m["id"]))
    return got


def centre_and_scale(rungs):
    """(implied median strike, half the 16-84 width) from the two-sided rungs of a ladder at one frame, or None."""
    pts = sorted((f, (yb + ya) / 2.0) for f, yb, ya, *_ in rungs if f is not None and yb is not None and ya is not None
                 and 0.0 < yb < ya < 1.0)
    if len(pts) < 4:
        return None

    def cross(level):
        for (f0, p0), (f1, p1) in zip(pts, pts[1:]):
            if p0 >= level >= p1 and p0 > p1:
                return f0 + (f1 - f0) * (p0 - level) / (p0 - p1)
        return None
    c, lo, hi = cross(0.5), cross(0.84), cross(0.16)
    if c is None:
        return None
    s = (hi - lo) / 2.0 if lo is not None and hi is not None and hi > lo else None
    return c, s


def rung_rank(o, rungs):
    """1 = the favourite rung nearest the ladder centre (lowest YES mid >= 50 among two-sided rungs), counted over
    the event's two-sided greater-type rungs at the observation frame; None when there are < 3 such rungs."""
    mids = sorted((yb + ya) * 50.0 for f, yb, ya, *_ in rungs if yb is not None and ya is not None and 0 < yb < ya < 1)
    fav = [x for x in mids if x >= 50.0]
    if len(mids) < 3:
        return None, len(mids)
    return 1 + sum(1 for x in fav if x < o["mid"] - 1e-9), len(mids)


# ------------------------------------------------------------------------------------------- statistics
def by_event(obs, key):
    ev = collections.defaultdict(list)
    for o in obs:
        ev[o["event"]].append(o)
    return ev


def event_rows(obs, key):
    """[(event, close_day, series, event mean of `key`, n rungs)] sorted by close."""
    rows = []
    for e, lst in by_event(obs, key).items():
        rows.append((e, lst[0]["day"], lst[0]["series"], statistics.fmean(o[key] for o in lst), len(lst), lst[0]["close"]))
    return sorted(rows, key=lambda r: (r[5], r[0]))


def day_means(rows):
    d = collections.defaultdict(list)
    for r in rows:
        d[r[1]].append(r[3])
    return {k: statistics.fmean(v) for k, v in sorted(d.items())}


def tstat(vals):
    n = len(vals)
    if n < 3:
        return None
    sd = statistics.stdev(vals)
    return None if sd == 0 else statistics.fmean(vals) / (sd / math.sqrt(n))


def fm(x, f="{:+.2f}"):
    return "n/a" if x is None else f.format(x)


def summ(obs, key, label, show_t=True):
    """one line: events, close days, event-weighted mean, day-weighted mean, t by day, losing events/days."""
    rows = event_rows(obs, key)
    if not rows:
        return f"{label:<34} (no observations)"
    dm = day_means(rows)
    em = [r[3] for r in rows]
    dv = list(dm.values())
    return (f"{label:<34} obs {len(obs):>4} events {len(rows):>3} days {len(dv):>3} | event-mean {statistics.fmean(em):+7.2f}c"
            f" day-mean {statistics.fmean(dv):+7.2f}c t(day) {fm(tstat(dv))} | losing events {sum(1 for x in em if x < 0)}"
            f" days {sum(1 for x in dv if x < 0)} worst event {min(em):+.1f}c")


def calnull(rows_by_event, n=20000, seed=7, share_day=False):
    """The calibrated-quote null: for each event one uniform u decides every nested rung (YES iff u < the rung's YES
    mid).  rows_by_event: {event: (day, [(mid_prob, net_if_win, net_if_lose)])}.  Returns the null distribution of
    (event-weighted mean, day-weighted mean, number of losing events) as lists."""
    rng = random.Random(seed)
    events = list(rows_by_event.values())
    means, dmeans, losses = [], [], []
    for _ in range(n):
        tot, lost = 0.0, 0
        dd = collections.defaultdict(list)
        us = {}
        for day, rungs in events:
            if share_day:                       # the extreme: every event of a close day moves together
                u = us.setdefault(day, rng.random())
            else:
                u = rng.random()
            nets = [(w if u < p else l) for p, w, l in rungs]
            m = sum(nets) / len(nets)
            tot += m
            lost += m < 0
            dd[day].append(m)
        means.append(tot / len(events))
        dmeans.append(statistics.fmean(statistics.fmean(v) for v in dd.values()))
        losses.append(lost)
    return means, dmeans, losses


def null_report(obs, key, label, side="yes", n=20000, share_day=False):
    """p-values of the observed event-weighted mean, day-weighted mean and losing-event count against the null."""
    ev = collections.defaultdict(list)
    for o in obs:
        px = o["ya"] if side == "yes" else 1.0 - o["yb"]
        fee = fee_pc(px, o["mult"])
        if side == "yes":
            w, l, p = (1 - px - fee) * 100, (-px - fee) * 100, o["mid"] / 100.0
        else:
            w, l, p = (-px - fee) * 100, (1 - px - fee) * 100, o["mid"] / 100.0      # net if YES settles / if NO settles
        ev[o["event"]].append((o["day"], (p, w, l)))
    rows = {e: (v[0][0], [x[1] for x in v]) for e, v in ev.items()}
    means, dmeans, losses = calnull(rows, n, share_day=share_day)
    rr = event_rows(obs, key)
    obs_mean = statistics.fmean(r[3] for r in rr)
    obs_day = statistics.fmean(day_means(rr).values())
    obs_lost = sum(1 for r in rr if r[3] < 0)
    p_mean = sum(1 for x in means if x >= obs_mean - 1e-9) / len(means)
    p_day = sum(1 for x in dmeans if x >= obs_day - 1e-9) / len(dmeans)
    p_lost = sum(1 for x in losses if x <= obs_lost) / len(losses)
    return (f"{label:<34} observed event-mean {obs_mean:+.2f}c day-mean {obs_day:+.2f}c losing events {obs_lost} of {len(rr)} | "
            f"null mean {statistics.fmean(means):+.2f}c (sd {statistics.pstdev(means):.2f}), null losing events "
            f"{statistics.fmean(losses):.2f} | p(mean>=obs) {p_mean:.4f}  p(day-mean>=obs) {p_day:.4f}  p(losing<=obs) {p_lost:.4f}")


def cell_obs(obs, label, price, side="yes"):
    return [o for o in obs if o["label"] == label and o["price"] == price]


# ------------------------------------------------------------------------------------------- main
def main():
    global TRIED
    t0 = time.time()
    results = {k: v for k, v in panel.outcomes(DATA).items() if isinstance(v, (list, tuple)) and len(v) >= 2
               and v[0] in (0.0, 1.0) and v[1] is not None}
    hist_ids = set(panel.history_markets(DATA))
    rec_results = {k: v for k, v in results.items() if k not in hist_ids}
    rec = scan(panel.frames(DATA), rec_results)
    P("# CROSSTENOR-628 deconstruction, generated", time.strftime("%Y-%m-%d %H:%MZ", time.gmtime()))
    P(f"recorded observations (all horizons) {len(rec)}; first/last recorded close day "
      f"{min(o['day'] for o in rec)} .. {max(o['day'] for o in rec)}")
    cellrec = cell_obs(rec, "0-2h", "90-100")
    P()
    P("## 0. Reproduction of the calibration cell (recorded frames, calibration.py's selection)")
    P(f"cell obs {len(cellrec)} events {len({o['event'] for o in cellrec})}   (latest.md: 182 obs, 75 events, YES net +1.80c obs / +2.15c event, t 10.38)")
    rows = event_rows(cellrec, "yes_net")
    em = [r[3] for r in rows]
    P(f"event-weighted mean {statistics.fmean(em):+.3f}c; t over events {tstat(em):.2f}; losing events {sum(1 for x in em if x<0)}; "
      f"obs-weighted mean {statistics.fmean(o['yes_net'] for o in cellrec):+.3f}c; hit rate {statistics.fmean(o['pay'] for o in cellrec):.4f}; "
      f"mean mid {statistics.fmean(o['mid'] for o in cellrec):.2f}c; mean spread {statistics.fmean(o['spread'] for o in cellrec):.2f}c")
    losers = [o for o in cellrec if o["pay"] == 0.0]
    for o in losers:
        pr = panel.prints(DATA).get(o["event"], {})
        P(f"the only losing rung: {o['id']} strike {o['floor']} mid {o['mid']:.1f} ask {o['ya']:.2f} net {o['yes_net']:.2f}c; "
          f"settlement print {pr.get('v')} (missed the strike by {None if pr.get('v') is None else round(o['floor']-pr['v'], 4)}), {o['h']:.2f} h before close")

    # ---------------------------------------------------------------- (1) deconstruction
    P()
    P("## 1. By series, tenor, close day, rung position (recorded frames)")
    P("-- by series (cell obs / events / days; share of the sum of event means)")
    tot = sum(em)
    bys = collections.defaultdict(list)
    for o in cellrec:
        bys[o["series"]].append(o)
    for s, lst in sorted(bys.items(), key=lambda kv: -len(kv[1])):
        rr = event_rows(lst, "yes_net")
        share = sum(r[3] for r in rr) / tot
        P(summ(lst, "yes_net", s) + f" | share of summed event means {share:6.1%}")
    P("-- by tenor (series suffix + market life)")
    byt = collections.defaultdict(list)
    for o in cellrec:
        byt[o["tenor"]].append(o)
    for s, lst in sorted(byt.items(), key=lambda kv: -len(kv[1])):
        P(summ(lst, "yes_net", s))
    P("-- by close day (UTC date of the close). The independent unit.")
    byd = collections.defaultdict(list)
    for o in cellrec:
        byd[o["day"]].append(o)
    for s, lst in sorted(byd.items()):
        P(summ(lst, "yes_net", s) + f" | series {sorted({o['series'] for o in lst})}")
    P("-- by mid sub-band (YES mid)")
    for a, b in ((90, 93), (93, 96), (96, 98), (98, 100.01)):
        lst = [o for o in cellrec if a <= o["mid"] < b]
        P(summ(lst, "yes_net", f"mid {a}-{min(b,100):g}") + f" | hit {statistics.fmean(o['pay'] for o in lst):.3f}  mean net/rung {statistics.fmean(o['yes_net'] for o in lst):+.2f}c")
    P("-- by strike type")
    for st in sorted({o["stype"] for o in cellrec}):
        P(summ([o for o in cellrec if o["stype"] == st], "yes_net", f"strike type {st}"))
    P("-- by hours to close at the observation frame")
    for a, b in ((0, 0.5), (0.5, 1.0), (1.0, 1.5), (1.5, 2.0)):
        P(summ([o for o in cellrec if a <= o["h"] < b], "yes_net", f"h {a}-{b}"))

    # rung position: second pass for the ladders at the observation frames (all 0-2h obs, for the centre test too)
    need = {(o["event"], o["ts"]) for o in rec if o["label"] == "0-2h"}
    lad = ladders(panel.frames(DATA), need)
    for o in rec:
        if o["label"] == "0-2h":
            rungs = lad.get((o["event"], o["ts"]), [])
            o["rank"], o["nrungs"] = rung_rank(o, rungs)
    P("-- by rung position: rank among the event's two-sided favourite rungs at the frame (1 = nearest the ladder centre)")
    for a, b, name in ((1, 2, "rank 1 (next to centre)"), (2, 4, "rank 2-3"), (4, 7, "rank 4-6"), (7, 99, "rank 7+ (deep ITM)")):
        lst = [o for o in cellrec if o.get("rank") and a <= o["rank"] < b]
        if lst:
            P(summ(lst, "yes_net", name) + f" | mean mid {statistics.fmean(o['mid'] for o in lst):.1f} hit {statistics.fmean(o['pay'] for o in lst):.3f}")
    lst = [o for o in cellrec if not o.get("rank")]
    P(summ(lst, "yes_net", "no ladder (<3 two-sided rungs)"))
    P("-- the deep-ITM mechanical check: of the cell's rungs, those with a YES mid >= 97 earn at most (100 - ask - fee):")
    deep = [o for o in cellrec if o["mid"] >= 97]
    P(f"   {len(deep)} rungs, mean net {statistics.fmean(o['yes_net'] for o in deep):+.2f}c, all hit {statistics.fmean(o['pay'] for o in deep):.3f}; max possible per rung "
      f"{max(o['yes_net'] for o in deep):+.2f}c (ask 98-99c: the whole gain is the 1-2c to par, fee {fee_pc(0.98):.4f}-{fee_pc(0.99):.4f}$ per contract)")

    # ---------------------------------------------------------------- centre bias test
    P()
    P("## 1b. Is it 'the ladder centre sits low'?  Implied median (ladder, 1 h out) against the settlement print")
    prints = panel.prints(DATA)
    zs, step_units = [], []
    zrows = []
    seen = set()
    for o in rec:
        if o["label"] != "0-2h" or o["event"] in seen:
            continue
        seen.add(o["event"])
        rg = lad.get((o["event"], o["ts"]))
        pr = prints.get(o["event"])
        if not rg or not pr or pr.get("v") is None:
            continue
        cs = centre_and_scale(rg)
        if not cs or not cs[1]:
            continue
        zrows.append((o["event"], o["day"], o["series"], (pr["v"] - cs[0]) / cs[1], 1))
    P(f"recorded events with a usable ladder and a print: {len(zrows)} on {len({r[1] for r in zrows})} close days")
    dz = list(day_means([(r[0], r[1], r[2], r[3], 1) for r in zrows]).values())
    P(f"mean (print - implied median)/(half 16-84 width): event-mean {statistics.fmean(r[3] for r in zrows):+.3f}, day-mean {statistics.fmean(dz):+.3f}, t(day) {fm(tstat(dz))}")
    for s in sorted({r[2] for r in zrows}):
        v = [r[3] for r in zrows if r[2] == s]
        P(f"   {s:<12} n {len(v):>3} mean z {statistics.fmean(v):+.3f}")
    TRIED += 1

    # ---------------------------------------------------------------- (2) fee and spread
    P()
    P("## 2. Fee, spread, displayed size")
    asks = [o["ya"] for o in cellrec]
    P(f"mean ask {statistics.fmean(asks)*100:.2f}c, mean mid {statistics.fmean(o['mid'] for o in cellrec):.2f}c, mean half-spread {statistics.fmean(o['spread'] for o in cellrec)/2:.2f}c, "
      f"mean fee per contract on a 100 lot {statistics.fmean(fee_pc(o['ya'], o['mult']) for o in cellrec)*100:.3f}c")
    P(f"fee multipliers present in the cell: {sorted({o['mult'] for o in cellrec})}")
    P("fee per contract by lot size at a 95c ask, ceil(0.07*C*P*(1-P)) in dollars then /C:")
    for lot in (1, 5, 10, 25, 50, 100, 250, 500):
        P(f"   C={lot:>3}: total ${kalshi_fee(0.95, lot):.2f}  per contract {kalshi_fee(0.95, lot)/lot*100:.3f}c")
    P("   at 98c ask C=100:", f"{fee_pc(0.98)*100:.3f}c;  at 91c ask C=100: {fee_pc(0.91)*100:.3f}c")
    P("gross edge against the MID (hit - mid):", f"{statistics.fmean(o['pay']*100 - o['mid'] for o in cellrec):+.2f}c obs-weighted;",
      "less half spread and fee leaves the net above. Under a CALIBRATED book the same cell nets about "
      f"{statistics.fmean(o['mid'] - o['ya']*100 - fee_pc(o['ya'], o['mult'])*100 for o in cellrec):+.2f}c (cost of crossing + fee).")
    sz = sorted(o["yas"] for o in cellrec)
    P(f"displayed ask size at the observation frame: n {len(sz)}, median {statistics.median(sz):.0f}, p10 {sz[int(0.1*(len(sz)-1))]:.0f}, min {sz[0]:.0f}, "
      f"share with size >= 50: {sum(1 for x in sz if x>=50)/len(sz):.2f}, share with size 0: {sum(1 for x in sz if x==0)/len(sz):.2f}")
    for s in ("KXPLATINUMH", "KXPALLADIUMH", "KXNATGASD", "KXCOPPERD", "KXGOLDD", "KXSILVERD", "KXDIESELD", "KXAAAGASD", "KXBRENTD"):
        v = sorted(o["yas"] for o in cellrec if o["series"] == s)
        if v:
            P(f"   {s:<14} n {len(v):>3} median ask size {statistics.median(v):>8.0f} p10 {v[int(0.1*(len(v)-1))]:>8.0f}")
    P("-- entry time on the engine's own books (cell.py: full + near-close frames, YES mid 90-100, spread <= 10c, all cell series)")
    names = sorted({o["series"] for o in cellrec} | {"KXWTI", "KXWTIW", "KXAAAGASD", "KXGOLDW", "KXSILVERW"})
    res_all = cellmod.binary(panel.outcomes(DATA))
    et = cellmod.entry_times(DATA, res_all, names, (90.0, 100.0), "yes", 10.0)
    P("   min-to-close | close days | net/day | lost days | rungs | mean YES mid | size median | size p10")
    for x in et:
        P(f"   {x['minutes']:>6g} | {x['n']:>3} | {fm(x['mean'])} | {x['lost']} | {x['rungs']:>4} | {fm(x['mid'], '{:.1f}')} | {fm(x['size_median'], '{:.0f}')} | {fm(x['size_p10'], '{:.0f}')}")
    # displayed contracts per close day at the 45 minute mark (all band rungs), what the half-fill rule gives
    got = cellmod.collect(panel.frames(DATA, fine=True), res_all, names, {"m45": (40 / 60.0, 50 / 60.0), "m20": (15 / 60.0, 25 / 60.0)})
    for w in ("m45", "m20"):
        evs = cellmod.events_of(got[w], (90.0, 100.0), "yes", 10.0)
        perday = collections.defaultdict(float)
        for e in evs:
            perday[e["day"]] += sum(e["sizes"])
        if perday:
            vals = sorted(perday.values())
            P(f"   {w}: displayed ask contracts summed over the band rungs per close day: median {statistics.median(vals):.0f}, "
              f"min {vals[0]:.0f}, max {vals[-1]:.0f} over {len(vals)} days (the paper engine fills half; sizes of nested rungs of one event are one bet)")
    dw_names = sorted({o["series"] for o in cellrec if o["tenor"] in ("daily", "weekly", "state-daily")})
    et2 = cellmod.entry_times(DATA, res_all, dw_names, (90.0, 100.0), "yes", 10.0)
    P("-- same table, DAILY/WEEKLY series only (hourly and 15-minute metals removed): " + ", ".join(dw_names))
    P("   min-to-close | close days | net/day | lost days | rungs | mean YES mid | size median | size p10")
    for x in et2:
        P(f"   {x['minutes']:>6g} | {x['n']:>3} | {fm(x['mean'])} | {x['lost']} | {x['rungs']:>4} | {fm(x['mid'], '{:.1f}')} | {fm(x['size_median'], '{:.0f}')} | {fm(x['size_p10'], '{:.0f}')}")
    dwo = [o for o in cellrec if o["tenor"] in ("daily", "weekly", "state-daily")]
    kinds = [o["yas"] for o in dwo]
    P(f"   daily/weekly cell rungs at the observation frame: displayed ask size median {statistics.median(kinds):.0f}, p10 {sorted(kinds)[int(0.1*(len(kinds)-1))]:.0f}; "
      f"displayed contracts summed per close day (half fillable): " +
      ", ".join(f"{d} {sum(o['yas'] for o in dwo if o['day']==d)/2:.0f}" for d in sorted({o['day'] for o in dwo})))
    TRIED += 1

    # ---------------------------------------------------------------- (3) independence
    P()
    P("## 3. Independence: close days, best day, best series, the losing event, the calibrated-quote null")
    rr = event_rows(cellrec, "yes_net")
    dm = day_means(rr)
    P(f"distinct close days {len(dm)}; events {len(rr)}; distinct (series, close day) clusters {len({(r[2], r[1]) for r in rr})}")
    P("day-mean by close day: " + ", ".join(f"{d} {v:+.2f}" for d, v in dm.items()))
    dv = list(dm.values())
    sm = sum(dv)
    best = max(dm, key=dm.get)
    P(f"day-weighted mean {statistics.fmean(dv):+.3f}c (t {fm(tstat(dv))}); best day {best} {dm[best]:+.2f}c = {dm[best]/sm:.1%} of the sum of day means; "
      f"day-mean without the best day {statistics.fmean([v for d,v in dm.items() if d!=best]):+.3f}c")
    P("   leave-one-day-out day-weighted means: " + ", ".join(f"-{d}: {statistics.fmean([v for k,v in dm.items() if k!=d]):+.2f}" for d in dm))
    worst = min(dm, key=dm.get)
    P(f"   worst day {worst} {dm[worst]:+.2f}c; without it the day-mean is {statistics.fmean([v for d,v in dm.items() if d!=worst]):+.2f}c")
    # best series (the one contributing the most to the event sum): drop it
    contrib = collections.defaultdict(float)
    for r in rr:
        contrib[r[2]] += r[3]
    bs = max(contrib, key=contrib.get)
    rr2 = [r for r in rr if r[2] != bs]
    P(f"best series by summed event means: {bs} ({contrib[bs]/tot:.1%} of the sum). Without it: events {len(rr2)}, event-mean {statistics.fmean(r[3] for r in rr2):+.2f}c, day-mean {statistics.fmean(day_means(rr2).values()):+.2f}c")
    top2 = sorted(contrib, key=contrib.get, reverse=True)[:2]
    rr3 = [r for r in rr if r[2] not in top2]
    P(f"without the best two series {top2}: events {len(rr3)}, event-mean {statistics.fmean(r[3] for r in rr3):+.2f}c, day-mean {statistics.fmean(day_means(rr3).values()):+.2f}c")
    nl = [r for r in rr if r[3] > 0]
    P(f"the one losing event ({[r[0] for r in rr if r[3] < 0]}) removes: event-mean without it {statistics.fmean(r[3] for r in nl):+.2f}c "
      f"(the +2.15c of the table is {len(nl)} tiny wins less one event whose 4 nested rungs average {min(r[3] for r in rr):+.1f}c)")
    rw = [o["yes_net"] for o in cellrec if o["pay"] == 1.0]
    rl = [o["yes_net"] for o in cellrec if o["pay"] == 0.0]
    w, L = statistics.fmean(rw), -statistics.fmean(rl)
    P(f"rung level: {len(rw)} winners average {w:+.2f}c, {len(rl)} loser {-L:+.1f}c; break-even loss rate = w/(w+L) = {w:.2f}/({w:.2f}+{L:.1f}) = {w/(w+L):.2%} of rungs; "
      f"the quotes imply {statistics.fmean(1 - o['mid']/100.0 for o in cellrec):.2%}; observed {len(rl)}/{len(cellrec)} = {len(rl)/len(cellrec):.2%} of rungs, 1/{len(rr)} events", end="")
    # exact upper bound by bisection
    def binom_cdf(k, n, p):
        return sum(math.comb(n, i) * p**i * (1-p)**(n-i) for i in range(k+1))
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo+hi)/2
        if binom_cdf(1, len(rr), mid) > 0.025:
            lo = mid
        else:
            hi = mid
    P(f"  [exact one-sided 97.5% upper bound on the loss rate: {lo:.1%}]")
    P("-- calibrated-quote null (one uniform draw per event decides every nested rung; events independent; 20,000 draws, seed 7)")
    P(null_report(cellrec, "yes_net", "cell YES 0-2h 90-100"))
    P(null_report(cellrec, "yes_net", "  same, one draw per CLOSE DAY (extreme)", share_day=True))
    for s in ("KXPLATINUMH", "KXNATGASD"):
        P(null_report([o for o in cellrec if o["series"] == s], "yes_net", f"  {s} only"))
    P(null_report([o for o in cellrec if o["tenor"] in ("daily", "weekly", "state-daily")], "yes_net", "  daily+weekly tenors only"))
    P(null_report([o for o in cellrec if o["tenor"] in ("hourly", "15min")], "yes_net", "  hourly+15min only"))
    TRIED += 4

    # ---------------------------------------------------------------- (4) mirror, other cells
    P()
    P("## 4. The MIRROR (NO bought at a YES mid of 0-10c) and the neighbours, recorded frames")
    mir = cell_obs(rec, "0-2h", "0-10")
    P(summ(mir, "no_net", "mirror NO 0-2h 0-10"))
    P(null_report(mir, "no_net", "mirror calibrated null", side="no"))
    P(f"   mirror mean mid {statistics.fmean(o['mid'] for o in mir):.2f}c, YES hit {statistics.fmean(o['pay'] for o in mir):.4f}; by series:")
    bm = collections.defaultdict(list)
    for o in mir:
        bm[o["series"]].append(o)
    for s, lst in sorted(bm.items(), key=lambda kv: -len(kv[1]))[:8]:
        P("   " + summ(lst, "no_net", s))
    for lab, price, key in (("0-2h", "75-90", "yes_net"), ("2-6h", "75-90", "yes_net"), ("6-24h", "90-100", "yes_net"), ("72h+", "90-100", "yes_net"), ("0-2h", "10-25", "no_net")):
        P(summ(cell_obs(rec, lab, price), key, f"recorded {lab} {price} {key[:3].upper()}"))
    TRIED += 6

    # ---------------------------------------------------------------- (5) history
    P()
    P("## 5. The history panel (hourly CLOSING best bid / ask, sizes unknown, the 4 months before 2026-12-19)")
    P("Caveats: one closing quote an hour (not the quote at an exact minute), sizes 0 (no fill is proven), no perps used here, only the venue's daily/weekly")
    P("ladders and path markets it still serves (WTI, Brent, gas, gold, silver, copper, AAA gas/diesel), no hourly or 15-minute series, one-sided hours dropped.")
    hist = scan(panel.history_frames(DATA), results)
    hist = [o for o in hist if o["id"] in hist_ids]
    P(f"history observations {len(hist)}; close days {min(o['day'] for o in hist)} .. {max(o['day'] for o in hist)}; distinct close days {len({o['day'] for o in hist})}")
    hc = cell_obs(hist, "0-2h", "90-100")
    P(summ(hc, "yes_net", "HISTORY YES 0-2h 90-100"))
    rows_h = event_rows(hc, "yes_net")
    dmh = day_means(rows_h)
    dvh = list(dmh.values())
    h1, h2 = dvh[: len(dvh)//2], dvh[len(dvh)//2:]
    P(f"   halves by close day: first {statistics.fmean(h1):+.2f}c ({len(h1)} days, {sum(1 for x in h1 if x<0)} losing) / second {statistics.fmean(h2):+.2f}c ({len(h2)} days, {sum(1 for x in h2 if x<0)} losing)")
    P(f"   hit {statistics.fmean(o['pay'] for o in hc):.4f}, mean mid {statistics.fmean(o['mid'] for o in hc):.2f}c, mean spread {statistics.fmean(o['spread'] for o in hc):.2f}c, mean fee {statistics.fmean(fee_pc(o['ya'],o['mult']) for o in hc)*100:.2f}c")
    bm = max(dmh, key=dmh.get)
    P(f"   best close day {bm} {dmh[bm]:+.2f}c; day-mean without it {statistics.fmean([v for d,v in dmh.items() if d!=bm]):+.2f}c; worst day {min(dmh, key=dmh.get)} {min(dvh):+.1f}c")
    P("   by series (events, days):")
    bsr = collections.defaultdict(list)
    for o in hc:
        bsr[o["series"]].append(o)
    for s, lst in sorted(bsr.items(), key=lambda kv: -len(kv[1])):
        P("     " + summ(lst, "yes_net", s))
    P("   by tenor:")
    for t in sorted({o["tenor"] for o in hc}):
        P("     " + summ([o for o in hc if o["tenor"] == t], "yes_net", t))
    contribh = collections.defaultdict(float)
    for r in rows_h:
        contribh[r[2]] += r[3]
    bsh = max(contribh, key=contribh.get)
    rrh2 = [r for r in rows_h if r[2] != bsh]
    P(f"   best series by summed event means: {bsh}; without it event-mean {statistics.fmean(r[3] for r in rrh2):+.2f}c, day-mean {statistics.fmean(day_means(rrh2).values()):+.2f}c over {len(day_means(rrh2))} days")
    P("   sub-bands (YES mid):")
    for a, b in ((90, 93), (93, 96), (96, 98), (98, 100.01)):
        lst = [o for o in hc if a <= o["mid"] < b]
        if lst:
            P("     " + summ(lst, "yes_net", f"mid {a}-{min(b,100):g}") + f" | hit {statistics.fmean(o['pay'] for o in lst):.3f}")
    P("   calibrated-quote null on history:")
    P("   " + null_report(hc, "yes_net", "HISTORY cell"))
    hm = cell_obs(hist, "0-2h", "0-10")
    P("   mirror on history:")
    P("   " + summ(hm, "no_net", "HISTORY NO 0-2h 0-10"))
    P("   " + null_report(hm, "no_net", "HISTORY mirror null", side="no"))
    for lab, price, key in (("2-6h", "75-90", "yes_net"), ("6-24h", "90-100", "yes_net"), ("72h+", "90-100", "yes_net"), ("0-2h", "75-90", "yes_net")):
        P("   " + summ(cell_obs(hist, lab, price), key, f"HISTORY {lab} {price} {key[:3].upper()}"))
    # centre bias in history
    needh = {(o["event"], o["ts"]) for o in hist if o["label"] == "0-2h" and o["tenor"] != "path"}
    ladh = ladders(panel.history_frames(DATA), needh)
    for o in hist:
        if o["label"] == "0-2h":
            o["rank"], o["nrungs"] = rung_rank(o, ladh.get((o["event"], o["ts"]), []))
    zr, seen = [], set()
    for o in hist:
        if o["label"] != "0-2h" or o["event"] in seen or o["tenor"] == "path":
            continue
        seen.add(o["event"])
        rg = ladh.get((o["event"], o["ts"]))
        pr = prints.get(o["event"])
        if not rg or not pr or pr.get("v") is None:
            continue
        cs = centre_and_scale(rg)
        if cs and cs[1]:
            zr.append((o["event"], o["day"], o["series"], (pr["v"] - cs[0]) / cs[1], 1))
    dzh = list(day_means(zr).values())
    P(f"   centre test, history: {len(zr)} ladders on {len(dzh)} close days: mean z (print - implied median)/half-width {statistics.fmean(r[3] for r in zr):+.3f}, day-mean {statistics.fmean(dzh):+.3f}, t(day) {fm(tstat(dzh))}")
    for s in sorted({r[2] for r in zr}):
        v = [r[3] for r in zr if r[2] == s]
        if len(v) >= 10:
            P(f"      {s:<12} n {len(v):>3} mean z {statistics.fmean(v):+.3f}")
    P("   rung position on history (YES 0-2h 90-100):")
    for a, b, name in ((1, 2, "rank 1"), (2, 4, "rank 2-3"), (4, 7, "rank 4-6"), (7, 99, "rank 7+")):
        lst = [o for o in hc if o.get("rank") and a <= o["rank"] < b]
        if lst:
            P("     " + summ(lst, "yes_net", name) + f" | mean mid {statistics.fmean(o['mid'] for o in lst):.1f}")
    TRIED += 12

    # ---------------------------------------------------------------- (5b) decay, mirror detail, forward scorer, causal variant, tenor
    P()
    P("## 5b. Decay by month, the mirror's detail, LADDERFAIR-718's forward scorer, a causal one-frame variant, weekly against daily")
    allobs = hist + rec
    _d = sorted({o["day"] for o in hist})
    cut = _d[len(_d)//2]
    P("-- YES 0-2h 90-100 and its mirror NO 0-2h 0-10 by close month (history + recorded), by close day")
    for mon in sorted({o["day"][:7] for o in allobs if o["day"] <= "2026-12-31"}):
        a_ = [o for o in cell_obs(allobs, "0-2h", "90-100") if o["day"][:7] == mon]
        b_ = [o for o in cell_obs(allobs, "0-2h", "0-10") if o["day"][:7] == mon]
        P("   " + summ(a_, "yes_net", f"{mon} YES 90-100"))
        P("   " + summ(b_, "no_net", f"{mon} NO 0-10 (mirror)"))
    P("-- the same cell by tenor in HISTORY, with the calibrated-quote null")
    for t in ("daily", "weekly"):
        lst = [o for o in hc if o["tenor"] == t]
        P("   " + null_report(lst, "yes_net", f"HISTORY YES 90-100 {t}"))
    P("-- mirror in HISTORY by series, and without its best series; second half only against the null")
    hm = cell_obs(hist, "0-2h", "0-10")
    bsm = collections.defaultdict(list)
    for o in hm:
        bsm[o["series"]].append(o)
    cm = {}
    for s_, lst in sorted(bsm.items(), key=lambda kv: -len(kv[1])):
        if len(lst) >= 20:
            P("     " + summ(lst, "no_net", s_))
        cm[s_] = sum(r[3] for r in event_rows(lst, "no_net"))
    bsm_best = max(cm, key=cm.get)
    rest = [o for o in hm if o["series"] != bsm_best]
    P("   " + summ(rest, "no_net", f"mirror without {bsm_best}"))
    P("   " + null_report([o for o in hm if o["day"] >= cut], "no_net", "mirror, history 2nd half", side="no"))
    P("   " + null_report([o for o in hc if o["day"] >= cut], "yes_net", "cell, history 2nd half"))
    # LADDERFAIR-718 forward scorer (frozen rule): frame nearest 1.0 h within +-0.5 h, two-sided, ask-bid <= 6c, NO ask 0.90-0.99
    P("-- LADDERFAIR-718's pre-declared forward rule (NO ask 0.90-0.99, two-sided, spread <= 6c, 0.5-1.5 h), recorded frames; its forward window starts 2026-12-26")
    fw = [o for o in rec if o["label"] == "0-2h" and 0.5 <= o["h"] <= 1.5 and o["spread"] <= 6.0 + 1e-9 and 0.90 <= 1.0 - o["yb"] <= 0.99 + 1e-9]
    for name, pool in (("recorded all", fw), ("recorded from 12-26", [o for o in fw if o["close"] >= 1798243200])):
        rl_ = [o for o in pool if o["pay"] == 1.0]
        P(f"   {name}: rungs {len(pool)} events {len({o['event'] for o in pool})} losing rungs {len(rl_)} (priced {sum(1-(1-o['yb'])*0 - (1-o['yb']) for o in pool):.2f} expected at the NO ask) | " + summ(pool, "no_net", name))
    # causal one-frame variant: the single frame nearest 1.0 h (any quote state) decides; trade only if two-sided and in the band
    def one_frame(frames, rs):
        best = {}
        for fr in frames:
            if not fr.get("ok"):
                continue
            ts = float(fr["ts"])
            for m in fr.get("markets") or []:
                r = rs.get(m.get("id"))
                if r is None:
                    continue
                close = m.get("close")
                if close is None or ts >= close or ts >= r[1]:
                    continue
                h = (close - ts) / 3600.0
                if not 0.5 <= h <= 1.5:
                    continue
                d = abs(h - 1.0)
                cur = best.get(m["id"])
                if cur is None or d < cur[0]:
                    best[m["id"]] = (d, ts, h, m, r[0])
        out = []
        for mid, (d, ts, h, m, pay) in best.items():
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
                continue
            f = m.get("fee") or []
            mult = f[1] if len(f) > 1 and f[1] is not None else 1.0
            na = 1.0 - yb
            out.append({"id": mid, "event": m.get("event") or mid, "series": m.get("series"), "close": m["close"], "day": day_of(m["close"]),
                        "mid": (yb + ya) * 50.0, "ya": ya, "yb": yb, "mult": mult, "pay": pay, "h": h, "price": cal.price_of((yb + ya) * 50.0),
                        "yes_net": (pay - ya - fee_pc(ya, mult)) * 100.0, "no_net": ((1 - pay) - na - fee_pc(na, mult)) * 100.0})
        return out
    P("-- CAUSAL variant: the one frame nearest 1.0 h (within 0.5-1.5 h) decides, trade only if it is two-sided and in the band (no later-frame fallback)")
    oh = one_frame(panel.history_frames(DATA), {k: v for k, v in results.items() if k in hist_ids})
    orc = one_frame(panel.frames(DATA), rec_results)
    for nm, pool in (("history", oh), ("recorded", orc)):
        P("   " + summ([o for o in pool if o["price"] == "90-100"], "yes_net", f"{nm} YES 90-100"))
        P("   " + summ([o for o in pool if o["price"] == "0-10"], "no_net", f"{nm} NO 0-10 (mirror)"))
    # weekly vs daily paired on the same close (same underlying root, same close time)
    P("-- weekly against daily on the SAME close (one settlement): history events of the cell with a weekly and a daily sibling closing together")
    root = lambda sname: sname.rstrip("D").rstrip("W") if sname else sname
    byclose = collections.defaultdict(dict)
    for r_ in event_rows(hc, "yes_net"):
        t_ = "weekly" if r_[2].endswith("W") else "daily"
        byclose[(root(r_[2]), r_[5])].setdefault(t_, []).append(r_[3])
    pairs = [(k, statistics.fmean(v["daily"]), statistics.fmean(v["weekly"])) for k, v in byclose.items() if "daily" in v and "weekly" in v]
    P(f"   closes where both the daily and the weekly ladder have a cell rung: {len(pairs)}; weekly - daily mean {statistics.fmean(w_-d_ for _, d_, w_ in pairs) if pairs else float('nan'):+.2f}c" +
      (f" (daily {statistics.fmean(d_ for _, d_, w_ in pairs):+.2f}c, weekly {statistics.fmean(w_ for _, d_, w_ in pairs):+.2f}c)" if pairs else ""))
    TRIED += 14

    # ---------------------------------------------------------------- (6) walk-forward
    P()
    P("## 6. The one pre-declared walk-forward split (history close days cut at the median; fit first half, score second)")
    days = sorted({o["day"] for o in hist})
    cut = days[len(days)//2]
    P(f"history close days {len(days)}, cut: first half {days[0]}..{days[len(days)//2-1]} ({len(days)//2} days), second half {cut}..{days[-1]}")
    grid = [(lab, side, band) for lab in ("0-2h", "2-6h", "6-24h") for side in ("yes", "no") for band in ("0-10", "10-25", "75-90", "90-100")]

    def cellstat(pool, lab, side, band):
        # YES cells are scored on YES-mid bands; NO cells on the same YES-mid band (buy NO at 1 - bid)
        lst = [o for o in pool if o["label"] == lab and o["price"] == band]
        rows = event_rows(lst, side + "_net")
        if not rows:
            return None
        dm_ = day_means(rows)
        return {"events": len(rows), "days": len(dm_), "mean": statistics.fmean(dm_.values()), "t": tstat(list(dm_.values())),
                "lost": sum(1 for r in rows if r[3] < 0)}
    first = [o for o in hist if o["day"] < cut]
    second = [o for o in hist if o["day"] >= cut]
    P("cell (horizon side YES-mid band) | FIRST half: events days net/day t lost | SECOND half: events days net/day t lost")
    fits = []
    for lab, side, band in grid:
        a, b = cellstat(first, lab, side, band), cellstat(second, lab, side, band)
        fa = "none" if not a else f"{a['events']:>4} {a['days']:>3} {a['mean']:+7.2f} {fm(a['t'])} {a['lost']}"
        fb = "none" if not b else f"{b['events']:>4} {b['days']:>3} {b['mean']:+7.2f} {fm(b['t'])} {b['lost']}"
        P(f"   {lab:<6} {side:<3} {band:<7} | {fa:<32} | {fb}")
        if a and a["days"] >= 15 and a["events"] >= 30 and a["t"] is not None:
            fits.append((a["t"], (lab, side, band)))
    TRIED += len(grid)
    if fits:
        fits.sort(reverse=True)
        pick = fits[0][1]
        a, b = cellstat(first, *pick), cellstat(second, *pick)
        P(f"FIT picks (largest first-half t among eligible cells): {pick} first-half t {fits[0][0]:.2f}, net/day {a['mean']:+.2f}c over {a['days']} days")
        P(f"SCORE on the second half: events {b['events'] if b else 0}, days {b['days'] if b else 0}, net/day {fm(b['mean'] if b else None)}c, t {fm(b['t'] if b else None)}, losing events {b['lost'] if b else 'n/a'}")
        P("   second-best three for reference: " + "; ".join(f"{c} t {t:.2f}" for t, c in fits[1:4]))
        # the same pick on the recorded days (strictly later than history): out-of-time, but the recorded cell is what named the idea
        lab, side, band = pick
        r_ = cellstat(rec, lab, side, band)
        P(f"The same picked cell on the recorded frames (12-19 on): {r_}")
    a, b = cellstat(first, "0-2h", "yes", "90-100"), cellstat(second, "0-2h", "yes", "90-100")
    P(f"ASSIGNED cell YES 0-2h 90-100: first half {a}; second half {b}")
    a, b = cellstat(first, "0-2h", "no", "0-10"), cellstat(second, "0-2h", "no", "0-10")
    P(f"MIRROR NO 0-2h 0-10: first half {a}; second half {b}")

    # ---------------------------------------------------------------- sizing arithmetic
    P()
    P("## 7. Edge arithmetic and capacity if one insisted (recorded cell, hourly metals excluded and included)")
    for name, pool in (("all series", cellrec), ("daily+weekly only", [o for o in cellrec if o['tenor'] in ('daily', 'weekly', 'state-daily')])):
        rr_ = event_rows(pool, "yes_net")
        P(f"   {name}: events {len(rr_)} on {len(day_means(rr_))} days; mean ask {statistics.fmean(o['ya'] for o in pool)*100:.2f}c, fee {statistics.fmean(fee_pc(o['ya'],o['mult']) for o in pool)*100:.2f}c, "
          f"net {statistics.fmean(r[3] for r in rr_):+.2f}c; per 100 contracts per event ${statistics.fmean(r[3] for r in rr_):.2f}; one loss costs {-min(r[3] for r in rr_):.1f}c a contract = "
          f"{-min(r[3] for r in rr_)/statistics.fmean(r[3] for r in rr_):.0f} average events of profit")
    P(f"   risk cap: worst-case loss <= 0.5% of a $100,000 desk = $500 a market -> {500/0.95:.0f} contracts at a 95c ask; <= 1.5% a subject = $1,500 -> {1500/0.95:.0f} contracts across nested rungs of one underlying")
    P()
    P(f"## TRIED: {TRIED} cells/variants looked at in this script (plus the 82 tests of the calibration scan that named the cell)")
    P(f"elapsed {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
