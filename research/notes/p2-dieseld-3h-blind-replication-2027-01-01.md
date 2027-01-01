# KXDIESELD: blind replication of the "3 h before close, YES mid 50-75c, spread <= 5c" cell (2027-01-01)

Independent re-measurement by a researcher who was given only the cell definition (not the earlier result, and I did not open
`research/notes/p2-dieseld-yes-50-75-3h-cell-2027-01-01.md`, which sits untracked in the tree). Own script, `engine.panel` default
readers only (`history_frames`, `frames`, `outcomes`; hold-out excluded by the default; no `holdout=` argument, no `set_holdout`,
no direct read of `data/meta/panel/history/`). No `scripts/cell.py`. Nothing under `data/` written. One disclosure: I called
`panel.coverage(data)` once for orientation; it prints aggregate counts that include the hold-out (history markets / events /
candle days, all series) and I extracted no per-cell number from it.
Data as of the last recorded frame, 2027-01-01 10:48Z (`git pull` cannot run on this detached HEAD and I did not fetch/rebase; I did not run `sync_data.sh`).

## Result (primary definition)

One bet = one rung per event (nearest YES mid to 62.5c; mirror: nearest to 37.5c). An event is one close day (max one KXDIESELD
event per UTC close day in this sample, so day = event and n days = n events). Net = 100c x payoff - ask - fee, per contract.

| horizon | cell | close days | mean net c/contract/day | sd | t | losing days | worst day | hit rate | mean mid | mean ask | mean fee |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 h | YES 50-75 | 16 | +6.11 | 43.3 | +0.56 | 4 | -73.4 (2026-09-16) | 0.750 | 0.657 | 67.4 | 1.52 |
| 1 h | NO (YES mid 25-50) | 19 | -0.09 | 45.0 | -0.01 | 6 | -67.6 (2026-10-31) | 0.684 | 0.653 | 67.0 | 1.51 |
| 2 h | YES 50-75 | 24 | +8.15 | 46.1 | +0.87 | 6 | -74.4 (2026-09-08) | 0.750 | 0.639 | 65.3 | 1.56 |
| 2 h | NO | 19 | +5.48 | 41.9 | +0.57 | 5 | -68.5 (2026-10-23) | 0.737 | 0.651 | 66.7 | 1.52 |
| **3 h** | **YES 50-75** | **23** | **+18.39** | 32.3 | **+2.73** | **3** | **-69.5 (2026-09-08)** | **0.870 (20/23)** | **0.656** | 67.0 | 1.53 |
| **3 h** | **NO** | **23** | **-2.10** | 45.1 | **-0.22** | **8** | **-78.2 (2026-09-19)** | **0.652 (15/23)** | **0.642** | 65.8 | 1.54 |
| 6 h | YES 50-75 | 29 | +2.84 | 44.1 | +0.35 | 9 | -69.5 (2026-10-15) | 0.690 | 0.628 | 64.6 | 1.57 |
| 6 h | NO | 41 | -3.21 | 46.4 | -0.44 | 16 | -72.5 (2026-09-27) | 0.610 | 0.611 | 62.6 | 1.60 |

(NO cell: hit = NO wins, mid = NO mid, ask = 100 - YES bid.) Total close days available in sample: 133 events (120 from candle
history 2026-08-22..2026-12-19, 13 recorded 2026-12-20..2027-01-01); the filters, not the data, cut it to 16-41 days.

Reading, exactly as measured:
- 3 h YES is the only cell with a real-looking number: +18.4c/contract/day, t = +2.73 (n = 23 days, 3 losers at -55 to -70c, 20 winners at +24 to +44c),
  hit rate 87.0% against a mean mid of 65.6% (+21.3 pt). Bootstrap over the 23 days: 95% CI of the mean +4.4c to +30.2c, P(mean <= 0) = 0.007.
  Halves by date: +11.9c (first 11 days), +24.4c (last 12).
- The mirror 3 h NO cell is null/negative (-2.1c, t -0.22; hit 65.2% vs mid 64.2%): the market is not simply mispricing favourites at both ends;
  the NO side of the 25-50c band is priced about right.
- The neighbouring YES horizons have the same sign but are far from significant: 1 h +6.1c (t 0.56), 2 h +8.2c (t 0.87), 6 h +2.8c (t 0.35).
  Every YES hit rate exceeds its mean mid (by 9, 11, 21, 6 pt), every NO cell does not clearly (+3, +9, +1, 0 pt).
- Multiplicity: 8 cells (4 horizons x 2 sides) were asked for; 3 h YES t 2.73 at 22 df is one-sided p ~ 0.006, about 0.05 after x8. It does not reach the fund's
  vault bar (t 3.02 on close days, one-sided over 40 looks). It is an in-sample lead, not a confirmation. I did not spend a hold-out look.
- Not pre-specified, context only (same code, other windows, YES 50-75): 3.5 h +11.2c (t 1.52, n 29), 4 h +14.3c (t 2.07, n 28), 4.5 h +14.4c (t 1.61, n 18),
  5 h +10.9c (t 1.18), 8 h +11.4c (t 1.77, n 38), 10 h +10.8c (t 1.65, n 36), 12 h +6.3c (t 1.03, n 49). NB the hourly candle grid makes the windows
  overlap heavily (one candle per rung per window, ages x.98 h), so these are not independent samples; they say the 3 h number is the best of a
  broadly positive but noisy YES-favourite picture, not a sharp 3 h feature.

## The recorded-book question (the important caveat)

Qualifying rungs (all rungs passing the mid/spread filter, before the one-per-event choice) and what sources they come from:

| horizon | cell | qualifying rungs (events) | from the engine's recorded frames | of those: two-sided with size on both sides | rungs with ANY recorded frame |
|---|---|---|---|---|---|
| 1 h | YES | 18 (16) | 0 | 0 | 0 |
| 1 h | NO | 20 (19) | 0 | 0 | 0 |
| 2 h | YES | 26 (24) | 1 | 1 | 1 |
| 2 h | NO | 20 (19) | 0 | 0 | 0 |
| 3 h | YES | 26 (23) | 0 | 0 | 0 |
| 3 h | NO | 24 (23) | 0 | 0 | 0 |
| 6 h | YES | 30 (29) | 1 | 1 | 1 |
| 6 h | NO | 44 (41) | 1 | 1 | 1 |

So at 3 h, **0 of 26 YES and 0 of 24 NO qualifying rungs have a recorded two-sided book**: every 3 h observation is an hourly candle (closing best bid/ask
of the hour, sizes 0 = depth unknown, so nothing says any size was available at that ask). The candle era (closes up to 2026-12-19 04:59Z) and the recorded
era (first frame 2026-12-19 23:36Z) do not overlap: no rung is in both sources. In the 13 recorded events (12-20 to 01-01), at the 3 h window the recorded books hold only
2-5 two-sided rungs a day and nearly all are at 2-12c or 84-98c mids; none has a two-sided rung with mid 50-75 and spread <= 5c (12-22 has a 71c mid with a 6c spread, 12-28 a 58c mid with a 12c spread). Even with the 2-minute fine frames merged in (`fine=True`; horizon 3 h so they cover only the last half of the window) the 3 h result is unchanged.
The recorded-era part of the sample therefore contributes nothing at 3 h: the +18.4c is entirely a candle-era number, 2026-08-27 to 2026-12-12, and untestable against a real book so far.
The recorded-era observations that do qualify: 2 h YES 12-27 (T4.915, mid 69.5) lost -71.5c; 6 h YES 12-31 (T4.875, mid 73.5) won +24.7c; 6 h NO 12-23 (T5.005) won +46.3c.

## Method / code path

Script (kept in the session scratchpad; the full code is reproduced at the bottom): `/tmp/claude-0/-home-claude-kalshi-capital/4a92d7aa-3271-599f-9ae7-446fd50603c3/scratchpad/dz.py`.
1. Quotes: every KXDIESELD market record from `panel.history_frames(data)` (hourly candles: `yb`/`ya` are the CLOSING best bid/ask of the hour, frame `ts` = end of
   the hour, so a quote is never newer than its ts) and from `panel.frames(data)` (recorded frames, about 30 min apart; `yb`/`ya` in dollars, absent = no such side).
2. Window: quote age = market close - frame ts, kept if h-0.5 <= age <= h+0.5 hours (h = 1, 2, 3, 6), status active (or absent). Newest quote per rung across both
   sources (tie -> recorded). Closes are at xx:59 UTC and candles are stamped on the hour, so every window holds exactly one candle per rung (age x.98 h).
3. Filter: both sides present, spread = ya - yb <= 5c, YES mid = (ya+yb)/2 in [50, 75]c (mirror: [25, 50]c), boundaries inclusive.
4. One rung per event: nearest mid to 62.5c (mirror 37.5c); ties broken by tighter spread, then strike id. Events whose chosen rung has no outcome would be dropped and counted: none were.
5. Price: YES at the quoted ya; NO at 1 - yb (the NO ask). Hold to settlement; result from `panel.outcomes(data)` (default hold-out exclusion) `[yes payout, ts]`, payoff 100c if it wins.
6. Fee: 0.07 x p x (1-p) x 100 contracts, rounded UP to the whole cent per 100-lot (so per contract in steps of 0.01c), p = price paid in dollars.
   Unrounded fee changes no mean by more than 0.01c.
7. Day aggregation: mean over the events of a UTC close day (always 1), then mean / sd (n-1) / t = mean/(sd/sqrt(n)) over days.

## Ambiguities and how I resolved them
- "Newest quote inside the window": newest of any kind; a rung with only one side in it does not qualify. Using the newest two-sided quote instead gives identical results
  (checked all 8 cells). Candles only: same as primary except 2 h YES 23 days +11.6c (t 1.27) and 6 h 28/40 days (+2.1c t 0.24 / -4.4c t -0.61), i.e. the recorded-era events account for the differences.
- Mid = 50 or 75 exactly is in; a rung at exactly 50c could sit in both the YES and NO cells (they are separate cells).
- Window edge cases: none, because no candle falls on a window edge (ages x.98 h).
- Ask for NO: 1 - YES bid, not a separately recorded NO ask (candle frames set `na = 1 - yb`; I did not compare against the recorded `na`).
- "Events closing on the same UTC day": never happens in this series in sample (133 events, 133 distinct close days), so the day rule is moot.
- Close days fall before/after DST (close 03:59/04:59/05:59Z); it only changes the clock hour, not the age arithmetic.

## Limits
- n = 16-41 days per cell, heavy-tailed payoffs (win +25-45c, loss -55 to -78c), a t of 2.73 on 23 days is fragile; one more loser moves it a lot.
- Candle quotes are one observation an hour (closing bid/ask), with unknown size and possibly stale at the timestamp; a taker may not have been able to buy at that ask.
- The recorded era (13 events) has produced no qualifying 3 h observation, so there is no real-book check yet; it accrues about one event a day and 1 in ~5 events qualified
  at 3 h in the candle era (23/120), so roughly one qualifying day every five days if the recorded books looked like the candle ones, which so far they do not.
- 3 h was one of four horizons and two sides; the 3 h YES cell being the best of the 8 is itself a selection effect.

## Code (dz.py, verbatim)

```python
"""Blind replication, KXDIESELD cell. Own code, engine.panel default (in-sample) readers only."""
import sys, math, time, json, statistics, collections, pickle, os
sys.path.insert(0, "/home/claude/kalshi-capital")
from engine import panel
D = "/home/claude/kalshi-capital/data"
SER = "KXDIESELD"
CACHE = "/tmp/claude-0/-home-claude-kalshi-capital/4a92d7aa-3271-599f-9ae7-446fd50603c3/scratchpad/quotes.pkl"

def load():
    if os.path.exists(CACHE):
        return pickle.load(open(CACHE, "rb"))
    out = outcomes = None
    q = []   # (src, rung id, event, close, ts, yb, ya, ybs, yas, status)
    for fr in panel.history_frames(D):           # default holdout = exclude
        for m in fr["markets"]:
            if m.get("series") == SER:
                q.append(("candle", m["id"], m["event"], m["close"], fr["ts"], m.get("yb"), m.get("ya"), m.get("ybs"), m.get("yas"), m.get("status")))
    for fr in panel.frames(D):
        for m in fr.get("markets") or []:
            if m.get("series") == SER:
                q.append(("rec", m["id"], m["event"], m["close"], fr["ts"], m.get("yb"), m.get("ya"), m.get("ybs"), m.get("yas"), m.get("status")))
    res = panel.outcomes(D)                      # default holdout = exclude
    res = {k: v for k, v in res.items() if SER in k}
    pickle.dump((q, res), open(CACHE, "wb"))
    return q, res

def fee_c(p, rnd=True):
    """taker fee in cents per contract, p in dollars. rnd: round the 100-lot fee up to the cent (=> per-contract fee in 1/100 c)."""
    f = 0.07 * p * (1 - p) * 100      # cents / contract
    if not rnd: return f
    lot = f * 100                      # cents per 100-lot
    return math.ceil(round(lot, 6) - 1e-9) / 100.0   # 100-lot rounded up to whole cent

def observe(q, h, srcs=("candle", "rec"), two_sided_newest=False):
    """{rung: quote tuple} newest in [close-(h+.5)h, close-(h-.5)h]."""
    best = {}
    for (src, rid, ev, close, ts, yb, ya, ybs, yas, st) in q:
        if src not in srcs: continue
        age = (close - ts) / 3600.0
        if not (h - 0.5 <= age <= h + 0.5): continue
        if st not in (None, "active"): continue
        if two_sided_newest and (yb is None or ya is None): continue
        key = (ts, 1 if src == "rec" else 0)
        cur = best.get(rid)
        if cur is None or key > cur[0]:
            best[rid] = (key, src, ev, close, ts, yb, ya, ybs, yas)
    return best

def cells(best, res, side, rnd=True, spread_max=5.0, lo=None, hi=None, centre=None):
    """one rung per event. side 'Y' buys YES at ya; 'N' buys NO at 1-yb. returns per-event rows."""
    by_ev = collections.defaultdict(list)
    for rid, (key, src, ev, close, ts, yb, ya, ybs, yas) in best.items():
        if yb is None or ya is None: continue
        sp = round((ya - yb) * 100, 6); mid = round((ya + yb) / 2 * 100, 6)
        if sp > spread_max + 1e-9 or sp < 0: continue
        lo_, hi_ = (50, 75) if side == "Y" else (25, 50)
        if lo is not None: lo_, hi_ = lo, hi
        if not (lo_ - 1e-9 <= mid <= hi_ + 1e-9): continue
        by_ev[ev].append((rid, src, close, ts, yb, ya, ybs, yas, mid, sp))
    rows = []
    for ev, lst in by_ev.items():
        tgt = centre if centre is not None else (62.5 if side == "Y" else 37.5)
        # nearest mid to target; ties -> tighter spread, then lower strike id (string order)
        lst.sort(key=lambda r: (abs(r[8] - tgt), r[9], r[0]))
        rid, src, close, ts, yb, ya, ybs, yas, mid, sp = lst[0]
        r = res.get(rid)
        if r is None: rows.append(dict(ev=ev, rid=rid, unsettled=True, nq=len(lst))); continue
        y = float(r[0])
        if side == "Y":
            p = ya; win = y; midc = mid
        else:
            p = 1 - yb; win = 1 - y; midc = 100 - mid
        fee = fee_c(p, rnd)
        net = 100 * win - 100 * p - fee
        two = (src == "rec" and yb is not None and ya is not None and (ybs or 0) > 0 and (yas or 0) > 0)
        rows.append(dict(ev=ev, rid=rid, src=src, close=close, ts=ts, price=100 * p, fee=fee, win=win, mid=midc, sp=sp, net=net, gross=100*win-100*p, two=two, nq=len(lst), unsettled=False))
    return rows

def daily(rows):
    byd = collections.defaultdict(list)
    for r in rows:
        if r.get("unsettled"): continue
        byd[time.strftime("%Y-%m-%d", time.gmtime(r["close"]))].append(r)
    return byd

def stats(rows):
    byd = daily(rows)
    days = sorted(byd)
    if not days: return dict(n_days=0)
    dn = [statistics.mean(r["net"] for r in byd[d]) for d in days]
    n = len(dn)
    m = statistics.mean(dn)
    sd = statistics.stdev(dn) if n > 1 else float("nan")
    t = m / (sd / math.sqrt(n)) if n > 1 and sd > 0 else float("nan")
    ev = [r for d in days for r in byd[d]]
    worst = min(range(n), key=lambda i: dn[i])
    dhit = statistics.mean(statistics.mean(r["win"] for r in byd[d]) for d in days)
    dmid = statistics.mean(statistics.mean(r["mid"] for r in byd[d]) for d in days)
    dprice = statistics.mean(statistics.mean(r["price"] for r in byd[d]) for d in days)
    dfee = statistics.mean(statistics.mean(r["fee"] for r in byd[d]) for d in days)
    return dict(n_days=n, n_ev=len(ev), mean=m, sd=sd, t=t, losing=sum(1 for x in dn if x < 0),
                worst=dn[worst], worst_day=days[worst], hit=dhit, mid=dmid, ask=dprice, fee=dfee,
                ev_hit=statistics.mean(r["win"] for r in ev), ev_mid=statistics.mean(r["mid"] for r in ev),
                n_cand=sum(1 for r in ev if r["src"]=="candle"), n_rec=sum(1 for r in ev if r["src"]=="rec"),
                first=days[0], last=days[-1])

def fmt(s):
    if not s.get("n_days"): return "no days"
    return (f"days={s['n_days']} ev={s['n_ev']} (candle {s['n_cand']}/rec {s['n_rec']}) mean={s['mean']:+.2f}c sd={s['sd']:.1f} t={s['t']:+.2f} "
            f"losing={s['losing']} worst={s['worst']:+.1f}c({s['worst_day']}) hit={s['hit']:.3f} vs mid={s['mid']/100:.3f} (gap {100*(s['hit']-s['mid']/100):+.1f}pt) ask={s['ask']:.1f} fee={s['fee']:.2f} span {s['first']}..{s['last']}")

if __name__ == "__main__":
    q, res = load()
    print("quote rows", len(q), collections.Counter(x[0] for x in q), "outcomes", len(res))
    for h in (1, 2, 3, 6):
        best = observe(q, h)
        for side in ("Y", "N"):
            rows = cells(best, res, side)
            print(f"h={h} side={side}", fmt(stats(rows)), "unsettled", sum(1 for r in rows if r.get('unsettled')))
```
