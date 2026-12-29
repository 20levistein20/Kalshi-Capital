#!/usr/bin/env python3
"""P4: WHO trades the AAA gasoline / diesel ladders?  A re-runnable scorekit on the volume-step rows (`pv`).
MEASUREMENT ONLY: no bot, no edge claimed, read-only on data/ (engine.panel and engine.fees only; no network, no
account tools).

Reproduce from the repo root (about 5 s); the saved output was made with the END pinned:
    python3 research/notes/p4-aaa-flow-markout-2026-12-29.py --start 2026-12-29T19:00:00Z --end 2026-12-29T23:45:00Z \
        > research/notes/p4-aaa-flow-markout-2026-12-29.out.txt
Omit --end to score every frame there is (the sample grows by about 4,000 AAA/diesel intervals a day; the gates below
open by themselves).  `--min-days / --min-n / --smoke` override the gates for a CODE-PATH CHECK only (`--smoke` counts open events as closed); the output then carries a
banner saying its numbers are not a result.  `--selftest` runs only the hand-built checks (they run on every run too).

DATA.  `panel.frames(DATA, fine=True, steps=True)`: from 2026-12-29 19:00Z the near-close frames also carry, for every
market OUTSIDE its last 3 h that traded since the tick before, its row with `pv` = [ts, vol, yb, ya, ybs, yas, last] of the
tick BEFORE (about 120 s earlier).  The row is the book AFTER the trades, `pv` the book BEFORE.  One row = one TRADE
INTERVAL of one market (one tick long).  Trades inside the last 3 h of a market have no such row and are not in this study.
Rows are cut to 400 a tick, biggest step first (the script counts ticks at the cap).

SERIES.  core = exact names KXAAAGASD, KXAAAGASW, KXAAAGASM, KXAAAGASMAX, KXAAAGASMIN, KXAAAGASMINM, KXDIESELD,
KXDIESELW, KXDIESELMON (the names present on 2026-12-29).  other = every other series that starts KXAAAGAS or KXDIESEL
(the 43 state series KXAAAGASCD<ST>, KXAAAGASMAXFL, KXAAAGASEOYNJ, KXAAAGASMTX, KXAAAGASWNJ, KXDIESELMINY, KXDIESELMONAK,
KXDIESELYE): counted, and scored in one robustness block.  Everything else in the frames is dropped.

PRE-REGISTERED (written before any markout was computed; before it I had looked only at row counts per series, the close
dates of the rows, the ts gap between a row and its pv, and that pv[1] is never equal to the row's vol):
 Definitions.
  * contracts = vol - pv[1] (> 0, else the row is dropped and counted).  Prices in whole cents.  A side of a book is
    quoted if its price is not None, bid > 0 and ask < 100; a book is two-sided if both are and ask > bid.  mid = (yb+ya)/2.
  * side the last trade names against the pv book: last >= pv ya -> BUY (a taker lifted YES, sign +1); last <= pv yb ->
    SELL (a taker hit YES, sign -1); strictly inside, or the touched side not quoted -> UNKNOWN (never signed).
  * distance = last - pv mid (cents, and in half-spreads).  time to close = (close - row ts) hours.  price bucket on the
    PV mid (known before the trade): <10, 10-<25, 25-75 (inclusive), >75-90, >90 cents.
  * successor of an interval at row time t, horizon h in ticks (TICK = median gap of the near-close frames = 120 s):
    the first record of the SAME market, from any frame (full or near-close, with or without pv), with ts >= t + h*TICK -
    15 s and ts <= t + 2*h*TICK; its mid must be two-sided.  h = 0 is the row's own post-trade book.  h in 0, 1, 5, 15.
    A market outside its last 3 h appears again only when it trades again or at the next 30-minute full frame, so the
    h = 1 and h = 5 successors exist mostly where there was more trading (a selection, reported as coverage); h = 15
    exists whenever the market is in the full frame.  The window end cuts successors (counted as missing).
  * markout (signed in the direction of the aggressor, cents, per contract): vs pv mid = sign*(mid_h - pv mid); vs
    trade price = sign*(mid_h - last); taker net = markout vs trade price minus the taker fee of a 100-lot at `last`
    (engine.fees; 0.07*p*(1-p), ceil per lot).  UNKNOWN-side intervals are excluded from signed markouts.
  * passive quote (b): on intervals whose pv book is two-sided with spread >= 2 ticks, a hypothetical post-only YES BID at
    pv yb + 1 tick and a YES ASK at pv ya - 1 tick, each quoted alone, first in the queue at its new price.  Bid filled iff
    last <= bid price; ask filled iff last >= ask price; both true (spread 2 and a print at the one price in between) =
    AMBIGUOUS, no fill, counted.  Whole step assumed filled (the `--prints volume` rule: it counts every contract of the
    interval and ignores that 45% of intervals hold several prices: contracts are an upper bound).  Earn per contract:
    bid: mid_h - bid price; ask: ask price - mid_h; before fee, after the series' own MAKER fee (the market's fee[2]
    flag: 0 on the daily/weekly AAA and diesel series and the state series, 1 on KXAAAGASM, so before = after except there), and the stress "if the maker fee applied" (0.0175*p*(1-p) x
    fee multiplier, ceil per 100-lot).  Headline: h = 5 ticks.  Also printed: the half-spread captured vs the pv mid.
    Per-interval equal weight is the primary mean; contract-weighted is secondary.
 Tests.
  (a) does the aggressor's side predict the next mid (informed flow): mean signed markout vs pv mid at h = 1, 5, 15 > 0.
  (b) is the average trade a taker at a spread the maker earns: the aggressor's mean taker net at h = 5 < 0 and the
      passive quote's mean earn at h = 5 > 0 after fee.
  (c) concentration: shares of contracts and intervals in the top 1 / 5 markets, events and series; effective number of
      markets and events (1 / HHI of contract shares).
 Independent units.  An interval is not independent of the others in its event.  Counted and printed: intervals,
  markets, events, units = (series, close date UTC) pairs, close dates, and COMPLETED close days = distinct close
  dates (UTC) of core events that closed at or before the last frame used.  Only the completed close day is the unit
  of the gate.
 Gate (a record, not a gate on any bot).  An average markout is printed for a cell only when (the cell's intervals are
  taken from events that have CLOSED by the last frame and) they fall on >= 20 completed close days (`--min-days`) and
  number >= 100 (`--min-n`).  Then the mean is the mean over close days of the per-day means, with the t of that mean
  over days.  Below the gate only counts are printed; no mean, no t, no sign counts.
 20 days.  The date the sample reaches 20 completed close days: (i) observed pace = completed close days / days elapsed
  since the first pv row (undefined while 0 days are completed) and (ii) structural pace: the daily ladders (KXAAAGASD,
  KXDIESELD) close once per calendar day, so the 20th completed close day is the first core close + 19 days.
 Not tuned: every threshold above was written down before the first markout was computed and never changed.
"""
import argparse
import bisect
import calendar
import collections
import math
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import fees, panel  # noqa: E402

DATA = ROOT / "data"
CORE = ("KXAAAGASD", "KXAAAGASW", "KXAAAGASM", "KXAAAGASMAX", "KXAAAGASMIN", "KXAAAGASMINM",
        "KXDIESELD", "KXDIESELW", "KXDIESELMON")
PREFIXES = ("KXAAAGAS", "KXDIESEL")
HORIZONS = (0, 1, 5, 15)            # ticks; 0 = the row's own post-trade book
SLACK = 15.0                        # s: a tick is 120 +- a few seconds
PBUCKETS = ("<10", "10-25", "25-75", "75-90", ">90", "no mid")
TBUCKETS = ("3-6h", "6-12h", "12-24h", "1-3d", ">3d")
MIN_DAYS_DEFAULT, MIN_N_DEFAULT = 20, 100
CUTS = []


# ------------------------------------------------------------------------------------------------ small helpers
def cut(title):
    CUTS.append(title)
    print(f"\n[cut {len(CUTS)}] {title}")


def hms(ts):
    return time.strftime("%m-%d %H:%M:%S", time.gmtime(ts))


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def parse_time(s):
    if s is None:
        return None
    s = s.strip()
    try:
        return float(s)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%MZ", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return float(calendar.timegm(time.strptime(s, fmt)))
        except ValueError:
            continue
    raise SystemExit(f"cannot parse time {s!r} (use 2026-12-29T19:00:00Z, a date or a unix time)")


def cents(x):
    """price in whole cents, None if absent"""
    if x is None:
        return None
    try:
        return int(round(float(x) * 100.0))
    except (TypeError, ValueError):
        return None


def bid_c(x):
    c = cents(x)
    return c if (c is not None and c > 0) else None


def ask_c(x):
    c = cents(x)
    return c if (c is not None and c < 100) else None


def mid_of(b, a):
    """two-sided mid in cents (float) or None"""
    if b is None or a is None or a <= b:
        return None
    return (b + a) / 2.0


def group_of(series):
    if series in CORE:
        return "core"
    if any(series.startswith(p) for p in PREFIXES):
        return "other"
    return None


def price_bucket(mid):
    if mid is None:
        return "no mid"
    if mid < 10:
        return "<10"
    if mid < 25:
        return "10-25"
    if mid <= 75:
        return "25-75"
    if mid <= 90:
        return "75-90"
    return ">90"


def time_bucket(h):
    if h < 6:
        return "3-6h" if h >= 3 else "<3h"
    if h < 12:
        return "6-12h"
    if h < 24:
        return "12-24h"
    if h < 72:
        return "1-3d"
    return ">3d"


def classify(last, yb0, ya0):
    """+1 BUY (last at or above the pv ask), -1 SELL (at or below the pv bid), 0 unknown (inside / touched side missing)"""
    if last is None:
        return 0
    buy = ya0 is not None and last >= ya0
    sell = yb0 is not None and last <= yb0
    if buy and not sell:
        return 1
    if sell and not buy:
        return -1
    return 0


def taker_fee_c(last, mult):
    """cents per contract of a taker fee on a 100-lot at `last` cents"""
    return fees.kalshi_fee(last / 100.0, 100, mult)


def maker_fee_c(px, mult, applies):
    return fees.kalshi_fee(px / 100.0, 100, mult, maker=True, maker_applies=applies)


def maker_fee_stress_c(px, mult):
    return fees.kalshi_fee(px / 100.0, 100, mult, maker=True, maker_applies=True)


def successor(hist_ts, hist, t, h, tick):
    """first record of one market with ts >= t + h*tick - SLACK and ts <= t + 2*h*tick (h >= 1; strictly after t),
    whose book is two-sided.  hist_ts sorted list of ts, hist parallel list of (yb, ya).  Returns (ts, mid) or None."""
    lo = t + h * tick - SLACK
    hi = t + 2.0 * h * tick
    i = bisect.bisect_left(hist_ts, lo)
    while i < len(hist_ts) and hist_ts[i] <= t:
        i += 1
    if i >= len(hist_ts) or hist_ts[i] > hi:
        return None
    b, a = hist[i]
    m = mid_of(b, a)
    return (hist_ts[i], m) if m is not None else None


def passive_fills(iv):
    """hypothetical one-tick-inside quotes on interval iv; returns dict or None when the pv book has no room.
    keys: bid_px, ask_px, bid_fill, ask_fill, ambiguous"""
    yb0, ya0, tk = iv["yb0"], iv["ya0"], iv["tick_c"]
    if yb0 is None or ya0 is None or ya0 - yb0 < 2 * tk:
        return None
    bid_px, ask_px = yb0 + tk, ya0 - tk
    bf = iv["last"] is not None and iv["last"] <= bid_px
    af = iv["last"] is not None and iv["last"] >= ask_px
    amb = bf and af
    return {"bid_px": bid_px, "ask_px": ask_px, "bid_fill": bf and not amb, "ask_fill": af and not amb, "ambiguous": amb}


# ------------------------------------------------------------------------------------------------ load
def load(start, end):
    """-> (ivs, hist, info).  ivs: one dict per trade interval of a series in CORE/other; hist: {market id: (ts list,
    (yb, ya) list)} of every record of those series (full and near-close frames, pv rows included)."""
    ivs, raw_hist = [], collections.defaultdict(list)
    ticks, per_tick, info = [], collections.Counter(), collections.Counter()
    first_pv = last_ts = None
    for fr in panel.frames(str(DATA), start=start, end=end, fine=True, steps=True):
        if not fr.get("ok", True):
            continue
        ts = fr["ts"]
        last_ts = ts if last_ts is None or ts > last_ts else last_ts
        if fr.get("fine"):
            ticks.append(ts)
        for m in fr.get("markets") or []:
            if "pv" in m:
                per_tick[ts] += 1
            g = group_of(m.get("series") or "")
            if g is None:
                continue
            raw_hist[m["id"]].append((ts, bid_c(m.get("yb")), ask_c(m.get("ya"))))
            pv = m.get("pv")
            if not pv:
                continue
            info["pv rows, AAA/diesel"] += 1
            first_pv = ts if first_pv is None else first_pv
            vol, last = m.get("vol"), cents(m.get("last"))
            try:
                contracts = float(vol) - float(pv[1])
            except (TypeError, ValueError):
                info["dropped: vol missing"] += 1
                continue
            if contracts <= 0:
                info["dropped: vol - pv vol <= 0"] += 1
                continue
            if last is None or last <= 0 or last >= 100:
                info["dropped: no last price"] += 1
                continue
            yb0, ya0 = bid_c(pv[2]), ask_c(pv[3])
            hrs = (float(m["close"]) - ts) / 3600.0
            if hrs < 3.0:
                info["pv rows inside the last 3 h (kept)"] += 1
            mid0 = mid_of(yb0, ya0)
            fee = m.get("fee") or ["k", 1.0, 0]
            ivs.append({
                "id": m["id"], "event": m["event"], "series": m["series"], "group": g, "close": float(m["close"]),
                "ts": ts, "pv_ts": float(pv[0]), "contracts": contracts, "yb0": yb0, "ya0": ya0, "mid0": mid0,
                "last": last, "yb1": bid_c(m.get("yb")), "ya1": ask_c(m.get("ya")),
                "tick_c": max(1, cents(m.get("tick")) or 1), "mult": fee[1] if len(fee) > 1 and fee[1] is not None else 1.0,
                "maker": bool(fee[2]) if len(fee) > 2 else False, "hours": hrs, "side": classify(last, yb0, ya0)})
    hist = {}
    for mid_id, rows in raw_hist.items():
        rows.sort(key=lambda r: r[0])
        hist[mid_id] = ([r[0] for r in rows], [(r[1], r[2]) for r in rows])
    tick = statistics.median([b - a for a, b in zip(ticks, ticks[1:])]) if len(ticks) > 1 else 120.0
    info["ticks (near-close frames)"] = len(ticks)
    info["ticks at the 400-row cap"] = sum(1 for n in per_tick.values() if n >= 400)
    info["max step rows in a tick"] = max(per_tick.values()) if per_tick else 0
    return ivs, hist, {"counts": info, "tick": tick, "first_pv": first_pv, "last_ts": last_ts, "n_ticks": len(ticks)}


def attach(ivs, hist, tick):
    """mids at each horizon: iv['mid'][h] = mid cents or None; iv['lag'][h] = seconds or None"""
    for iv in ivs:
        iv["mid"], iv["lag"] = {}, {}
        for h in HORIZONS:
            if h == 0:
                m = mid_of(iv["yb1"], iv["ya1"])
                iv["mid"][0], iv["lag"][0] = m, (0.0 if m is not None else None)
                continue
            ts_l, h_l = hist[iv["id"]]
            r = successor(ts_l, h_l, iv["ts"], h, tick)
            iv["mid"][h] = r[1] if r else None
            iv["lag"][h] = (r[0] - iv["ts"]) if r else None


# ------------------------------------------------------------------------------------------------ statistics
def mean(x):
    return sum(x) / len(x) if x else float("nan")


def quant(x, q):
    if not x:
        return float("nan")
    s = sorted(x)
    return s[min(len(s) - 1, int(q * len(s)))]


def share(counter, k):
    tot = sum(counter.values())
    top = sum(v for _, v in counter.most_common(k))
    return top / tot if tot else float("nan")


def eff_n(counter):
    tot = sum(counter.values())
    return 1.0 / sum((v / tot) ** 2 for v in counter.values()) if tot else float("nan")


class Gate:
    def __init__(self, min_days, min_n, last_ts):
        self.min_days, self.min_n, self.last_ts = min_days, min_n, last_ts

    def stat(self, rows):
        """rows = [(value, close ts, weight)].  Only events closed by the last frame count.  Returns (n, days, text)."""
        done = [r for r in rows if r[1] <= self.last_ts]
        days = {day_of(r[1]) for r in done}
        n = len(done)
        if len(days) < self.min_days or n < self.min_n:
            return n, len(days), (f"n={len(rows)} ({n} in closed events, {len(days)} completed close days): "
                                  f"below the gate ({self.min_days} days, {self.min_n} intervals): no average printed")
        by = collections.defaultdict(list)
        for v, c, w in done:
            by[day_of(c)].append(v)
        dm = [mean(v) for v in by.values()]
        mu = mean(dm)
        se = statistics.stdev(dm) / math.sqrt(len(dm)) if len(dm) > 1 else float("nan")
        return n, len(days), (f"n={n} in {len(days)} completed close days: mean over days {mu:+.2f}c  se {se:.2f}  "
                              f"t {mu / se if se else float('nan'):+.1f}  (interval mean {mean([r[0] for r in done]):+.2f}c)")


# ------------------------------------------------------------------------------------------------ selftest
def selftest():
    # side
    assert classify(52, 48, 52) == 1 and classify(48, 48, 52) == -1 and classify(50, 48, 52) == 0
    assert classify(60, 48, None) == 0 and classify(40, None, 52) == 0 and classify(60, None, 52) == 1
    assert classify(None, 48, 52) == 0
    # a side quoted at 0 / 100 is 'not quoted'
    assert bid_c(0.0) is None and ask_c(1.0) is None and bid_c(0.48) == 48 and ask_c(0.52) == 52
    assert mid_of(48, 52) == 50.0 and mid_of(48, 48) is None and mid_of(None, 52) is None
    # buckets
    assert [price_bucket(x) for x in (9.5, 10, 24.5, 25, 75, 75.5, 90, 90.5)] == ["<10", "10-25", "10-25", "25-75", "25-75", "75-90", "75-90", ">90"]
    assert [time_bucket(x) for x in (3, 5.9, 6, 11.9, 12, 23.9, 24, 71.9, 72)] == ["3-6h", "3-6h", "6-12h", "6-12h", "12-24h", "12-24h", "1-3d", "1-3d", ">3d"]
    # successor: first record with ts >= t + h*tick - 15 and <= t + 2*h*tick, strictly after t, two-sided
    ts = [0.0, 100.0, 120.0, 130.0, 700.0, 1900.0, 2000.0]
    bk = [(40, 50), (40, 50), (41, 51), (None, 51), (45, 55), (47, 57), (48, 58)]
    assert successor(ts, bk, 0.0, 1, 120.0) == (120.0, 46.0)           # 100 is < 105; 120 is the next tick
    assert successor(ts, bk, 120.0, 1, 120.0) is None                  # 130 is under t+105, then 700 is past t+240
    assert successor(ts, bk, 0.0, 5, 120.0) == (700.0, 50.0)           # window [585, 1200]
    assert successor(ts, bk, 0.0, 15, 120.0) == (1900.0, 52.0)         # window [1785, 3600]
    assert successor(ts, [(40, 50)] * 3 + [(None, 51)] * 4, 0.0, 5, 120.0) is None   # one-sided successor: none
    # passive quotes
    iv = {"yb0": 40, "ya0": 46, "tick_c": 1, "last": 40}
    assert passive_fills(iv) == {"bid_px": 41, "ask_px": 45, "bid_fill": True, "ask_fill": False, "ambiguous": False}
    assert passive_fills(dict(iv, last=46))["ask_fill"] and not passive_fills(dict(iv, last=46))["bid_fill"]
    assert passive_fills(dict(iv, last=43)) == {"bid_px": 41, "ask_px": 45, "bid_fill": False, "ask_fill": False, "ambiguous": False}
    assert passive_fills({"yb0": 40, "ya0": 42, "tick_c": 1, "last": 41})["ambiguous"]           # spread 2, print at the one price
    assert passive_fills({"yb0": 40, "ya0": 41, "tick_c": 1, "last": 40}) is None                # one tick wide: no room
    # markout signs: a buyer at 52 (ask) and the mid then 55 gains +3 vs the trade price; a seller at 48 with the mid 45 gains +3
    assert 1 * (55 - 52) == 3 and -1 * (45 - 48) == 3
    # fees: 100-lot at 50c: taker 1.75, maker 0.44 (stress), the series' own maker fee 0 when its flag is 0
    assert abs(taker_fee_c(50, 1.0) - 1.75) < 1e-9
    assert abs(maker_fee_stress_c(50, 1.0) - 0.44) < 1e-9 and maker_fee_c(50, 1.0, False) == 0.0
    # gate
    g = Gate(2, 3, 1000.0)
    assert "below the gate" in g.stat([(1.0, 500.0, 1)] * 5)[2]                                     # one close day
    assert "below the gate" in g.stat([(1.0, 500.0, 1), (1.0, 90000.0, 1)] * 5)[2]                  # the second day is open
    g2 = Gate(2, 3, 10 ** 6)
    out = g2.stat([(1.0, 500.0, 1)] * 3 + [(3.0, 500.0 + 86400, 1)] * 3)[2]
    assert "mean over days +2.00c" in out, out
    print("selftest ok")


# ------------------------------------------------------------------------------------------------ report
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--start", default="2026-12-29T19:00:00Z", help="first frame (the pv rows start 2026-12-29 19:00Z)")
    ap.add_argument("--end", default=None, help="last frame (default: all there is); pin it to reproduce a saved output")
    ap.add_argument("--min-days", type=int, default=MIN_DAYS_DEFAULT)
    ap.add_argument("--min-n", type=int, default=MIN_N_DEFAULT)
    ap.add_argument("--smoke", action="store_true",
                    help="CODE-PATH CHECK ONLY: treat every event as closed so the averages run on the open sample")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    selftest()
    if a.selftest:
        return
    start, end = parse_time(a.start), parse_time(a.end)
    ivs, hist, info = load(start, end)
    tick, last_ts = info["tick"], info["last_ts"]
    attach(ivs, hist, tick)
    gate = Gate(a.min_days, a.min_n, float("inf") if a.smoke else (last_ts or 0.0))
    over = (a.min_days, a.min_n) != (MIN_DAYS_DEFAULT, MIN_N_DEFAULT) or a.smoke
    print("P4 AAA/diesel flow and two-minute markout (scorekit; a RECORD, not a gate on any bot)")
    if over:
        print(f"!!! GATES OVERRIDDEN (--min-days {a.min_days} --min-n {a.min_n}{' --smoke: open events counted as closed' if a.smoke else ''}): "
              f"CODE-PATH CHECK, THE NUMBERS BELOW ARE NOT A RESULT !!!")
    print(f"window {hms(start)}Z .. {hms(end) + 'Z' if end else 'all frames'}; last frame used {hms(last_ts) if last_ts else '-'}Z; "
          f"tick {tick:.1f} s; successor window [h*tick-{SLACK:.0f}s, 2*h*tick]")

    # ---------------------------------------------------------------- 1 sample
    cut("sample: rows read and rows dropped")
    for k, v in sorted(info["counts"].items()):
        print(f"  {k:<40} {v:>7}")
    print(f"  {'trade intervals kept':<40} {len(ivs):>7}")
    gaps = [iv["ts"] - iv["pv_ts"] for iv in ivs]
    if gaps:
        print(f"  row ts - pv ts: min {min(gaps):.0f} s, median {statistics.median(gaps):.0f} s, max {max(gaps):.0f} s")
    if not ivs:
        print("no intervals: nothing to score")
        return

    # ---------------------------------------------------------------- 2 counts
    cut("independent units, by group (an event's intervals are NOT independent; a close day of a series is the unit)")
    print("  group   intervals  contracts  markets  events  units(series,close day)  close dates  completed close days")
    sel = {"core": [i for i in ivs if i["group"] == "core"], "other": [i for i in ivs if i["group"] == "other"], "all": ivs}
    for g, rows in sel.items():
        closed = {day_of(i["close"]) for i in rows if i["close"] <= last_ts}
        print(f"  {g:<6} {len(rows):>9} {sum(i['contracts'] for i in rows):>10.0f} {len({i['id'] for i in rows}):>8} "
              f"{len({i['event'] for i in rows}):>7} {len({(i['series'], day_of(i['close'])) for i in rows}):>12} "
              f"{len({day_of(i['close']) for i in rows}):>17} {len(closed):>16}")
    core = sel["core"]
    mk = collections.Counter((i["series"], i["maker"]) for i in core)
    print("  maker-fee flag (fee[2]) of the core intervals: " + ", ".join(f"{s}={'charged' if f else 'none'} ({n})" for (s, f), n in sorted(mk.items())))
    print("  core, by series (intervals / contracts / markets / events / close dates):")
    for s in CORE:
        r = [i for i in core if i["series"] == s]
        if r:
            print(f"    {s:<14} {len(r):>6} {sum(i['contracts'] for i in r):>9.0f} {len({i['id'] for i in r}):>5} "
                  f"{len({i['event'] for i in r}):>4}  {sorted({day_of(i['close']) for i in r})}")
    tds = {day_of(i["ts"]) for i in core}
    print(f"  core intervals fall on {len(tds)} calendar day(s) of trading {sorted(tds)}; first pv row {hms(info['first_pv'])}Z, "
          f"last frame {hms(last_ts)}Z: {(last_ts - info['first_pv']) / 3600:.2f} h of sample")
    closed_core = sorted({day_of(i["close"]) for i in core if i["close"] <= last_ts})
    print(f"  completed core close days so far: {len(closed_core)} {closed_core}")

    # ---------------------------------------------------------------- 3 side
    cut("side the last trade named against the pv book (core): intervals / contracts")

    def side_table(rows, keyf, keys):
        print(f"  {'':<14} {'n':>6} {'BUY':>6} {'SELL':>6} {'unknown':>8} {'unk %':>6} | {'contracts':>10} {'BUY':>9} {'SELL':>9} {'unknown':>9}")
        for k in keys:
            r = [i for i in rows if keyf(i) == k]
            if not r:
                continue
            c = {s: sum(1 for i in r if i["side"] == s) for s in (1, -1, 0)}
            q = {s: sum(i["contracts"] for i in r if i["side"] == s) for s in (1, -1, 0)}
            print(f"  {k:<14} {len(r):>6} {c[1]:>6} {c[-1]:>6} {c[0]:>8} {100 * c[0] / len(r):>5.0f}% | "
                  f"{sum(q.values()):>10.0f} {q[1]:>9.0f} {q[-1]:>9.0f} {q[0]:>9.0f}")
    side_table(core, lambda i: "all", ["all"])
    print("  by pv-mid price bucket (cents):")
    side_table(core, lambda i: price_bucket(i["mid0"]), PBUCKETS)
    print("  by time to close at the row:")
    side_table(core, lambda i: time_bucket(i["hours"]), ("<3h",) + TBUCKETS)
    print("  by series:")
    side_table(core, lambda i: i["series"], CORE)

    # ---------------------------------------------------------------- 4 distance & spread
    cut("pv spread and where the last price sat against the pv mid (core, intervals with a two-sided pv book)")
    two = [i for i in core if i["mid0"] is not None]
    print(f"  intervals with a two-sided pv book: {len(two)} of {len(core)}")
    if two:
        spr = [i["ya0"] - i["yb0"] for i in two]
        tk = [(i["ya0"] - i["yb0"]) / i["tick_c"] for i in two]
        print(f"  pv spread in ticks: 1 tick {sum(1 for x in tk if x <= 1)}, 2 ticks {sum(1 for x in tk if 1 < x <= 2)}, "
              f"3-5 ticks {sum(1 for x in tk if 2 < x <= 5)}, >5 ticks {sum(1 for x in tk if x > 5)};  "
              f"cents: median {statistics.median(spr):.0f}, p90 {quant(spr, 0.9):.0f}")
        for lab, s in (("BUY", 1), ("SELL", -1), ("UNKNOWN", 0)):
            r = [i for i in two if i["side"] == s]
            if not r:
                continue
            d = [i["last"] - i["mid0"] for i in r]
            hs = [(i["last"] - i["mid0"]) / ((i["ya0"] - i["yb0"]) / 2.0) for i in r]
            print(f"  {lab:<8} n={len(r):>5}: last - pv mid (cents) median {statistics.median(d):+.1f}  p10 {quant(d, .1):+.1f}  p90 {quant(d, .9):+.1f};"
                  f"  in half-spreads median {statistics.median(hs):+.2f}")
    csz = [i["contracts"] for i in core]
    print(f"  contracts per interval (core): median {statistics.median(csz):.1f}, p90 {quant(csz, .9):.0f}, p99 {quant(csz, .99):.0f}, max {max(csz):.0f}")

    # ---------------------------------------------------------------- 5 coverage
    cut("successor coverage (core): intervals with a two-sided successor mid at h ticks")
    print(f"  {'h':>3} {'any':>6} {'signed':>7} {'signed+2-sided pv mid':>22} {'median lag s':>13}")
    for h in HORIZONS:
        have = [i for i in core if i["mid"][h] is not None]
        sg = [i for i in have if i["side"] != 0]
        sg2 = [i for i in sg if i["mid0"] is not None]
        lag = statistics.median([i["lag"][h] for i in have]) if have else float("nan")
        print(f"  {h:>3} {len(have):>6} {len(sg):>7} {len(sg2):>22} {lag:>13.0f}   of {len(core)} intervals")

    # ---------------------------------------------------------------- 6 concentration
    cut("(c) concentration of fills (core and all matched), contracts and intervals")
    for lab, rows in (("core", core), ("all matched", ivs)):
        for key, name in (("id", "market"), ("event", "event"), ("series", "series")):
            cc, ci = collections.Counter(), collections.Counter()
            for i in rows:
                cc[i[key]] += i["contracts"]
                ci[i[key]] += 1
            print(f"  {lab:<11} {name:<7} n={len(cc):>4}: top1 {share(cc, 1) * 100:>4.0f}% / top5 {share(cc, 5) * 100:>4.0f}% of contracts; "
                  f"top1 {share(ci, 1) * 100:>4.0f}% / top5 {share(ci, 5) * 100:>4.0f}% of intervals; effective number {eff_n(cc):.1f}")
    cc = collections.Counter()
    for i in core:
        cc[i["id"]] += i["contracts"]
    print("  core, top 5 markets by contracts:")
    for k, v in cc.most_common(5):
        print(f"    {k:<36} {v:>9.0f}  ({100 * v / sum(cc.values()):.0f}%)")

    # ---------------------------------------------------------------- 7 markouts (a)
    def mo_rows(rows, h, kind):
        out = []
        for i in rows:
            if i["side"] == 0 or i["mid"][h] is None:
                continue
            if kind == "pv":
                if i["mid0"] is None:
                    continue
                v = i["side"] * (i["mid"][h] - i["mid0"])
            elif kind == "trade":
                v = i["side"] * (i["mid"][h] - i["last"])
            else:   # taker net
                v = i["side"] * (i["mid"][h] - i["last"]) - taker_fee_c(i["last"], i["mult"])
            out.append((v, i["close"], i["contracts"]))
        return out

    cut("(a)/(b) markout of the aggressor (signed; BUY/SELL intervals only): printed only through the gate")
    for kind, name in (("pv", "(a) signed markout vs pv mid"), ("trade", "    signed markout vs trade price"),
                       ("net", "(b) aggressor net of the taker fee")):
        for h in HORIZONS:
            print(f"  {name:<36} +{h:>2} ticks: {gate.stat(mo_rows(core, h, kind))[2]}")

    # ---------------------------------------------------------------- 8 passive quote (b)
    def passive_block(label, rows):
        print(f"  --- {label} ---")
        room = [(i, f) for i, f in ((i, passive_fills(i)) for i in rows) if f is not None]
        print(f"  intervals {len(rows)}; two-sided pv book with room (spread >= 2 ticks) {len(room)}; "
              f"1-tick-wide or one-sided pv book (no quote inside) {len(rows) - len(room)}")
        nb = sum(1 for _, f in room if f["bid_fill"])
        na = sum(1 for _, f in room if f["ask_fill"])
        nm = sum(1 for _, f in room if f["ambiguous"])
        print(f"  hypothetical fills: bid {nb}, ask {na}, ambiguous (excluded) {nm}; contracts at the interval size: "
              f"bid {sum(i['contracts'] for i, f in room if f['bid_fill']):.0f}, ask {sum(i['contracts'] for i, f in room if f['ask_fill']):.0f}")
        for h in (1, 5, 15):
            fills = [(i, f) for i, f in room if (f["bid_fill"] or f["ask_fill"]) and i["mid"][h] is not None]
            print(f"  fills with a two-sided mid at +{h:>2} ticks: {len(fills)} in {len({i['event'] for i, _ in fills})} events")
        for lab, fn in (("earn before fee, vs mid at +5 ticks", lambda i, px, s: s * (i["mid"][5] - px)),
                        ("earn after the series' maker fee", lambda i, px, s: s * (i["mid"][5] - px) - maker_fee_c(px, i["mult"], i["maker"])),
                        ("earn if the maker fee applied (stress)", lambda i, px, s: s * (i["mid"][5] - px) - maker_fee_stress_c(px, i["mult"])),
                        ("half-spread captured vs pv mid (no markout)", None)):
            vals = []
            for i, f in room:
                for fill, px, s in ((f["bid_fill"], f["bid_px"], 1), (f["ask_fill"], f["ask_px"], -1)):
                    if not fill:
                        continue
                    if fn is None:
                        vals.append((s * (i["mid0"] - px), i["close"], i["contracts"]))
                    elif i["mid"][5] is not None:
                        vals.append((fn(i, px, s), i["close"], i["contracts"]))
            print(f"  {lab:<46}: {gate.stat(vals)[2]}")

    cut("(b) a passive quote one tick inside the pv book, +5 ticks: printed only through the gate")
    passive_block("core", core)

    cut("robustness: the same blocks on 'other' (state series and the rest)")
    for kind, name in (("pv", "(a) signed markout vs pv mid"), ("net", "(b) aggressor net of the taker fee")):
        for h in (1, 5, 15):
            print(f"  {name:<36} +{h:>2} ticks: {gate.stat(mo_rows(sel['other'], h, kind))[2]}")
    passive_block("other", sel["other"])

    # ---------------------------------------------------------------- 9 pace
    cut("when does the sample reach 20 completed close days?")
    done = len(closed_core)
    elapsed = (last_ts - info["first_pv"]) / 86400.0
    first_close = min((i["close"] for i in core), default=None)
    print(f"  completed core close days now: {done}; sample length {elapsed:.3f} days")
    if done == 0:
        print("  (i) observed pace: undefined, 0 close days have completed yet (an event counts only after its close)")
    else:
        pace = done / elapsed
        need = 20 - done
        print(f"  (i) observed pace {pace:.2f} completed close days a day -> 20 reached in {need / pace:.1f} days: "
              f"{time.strftime('%Y-%m-%d', time.gmtime(last_ts + need / pace * 86400))}")
    if first_close is not None:
        d20 = first_close + 19 * 86400.0
        print(f"  (ii) structural pace (KXAAAGASD / KXDIESELD close once a calendar day): first core close among the rows {hms(first_close)}Z "
              f"-> the 20th completed close day is {day_of(d20)} (close {hms(d20)}Z); every close is a UTC date, so a weekly or monthly close "
              f"on a date a daily already closed adds no new day")
    print(f"  the gate for an average markout is {a.min_days} completed close days and {a.min_n} intervals in the cell"
          + (" (OVERRIDDEN)" if over else ""))

    print(f"\n{len(CUTS)} cuts printed.")
    print(f"RECORD, NOT A GATE: {len(core)} core intervals, {len({i['event'] for i in core})} events, "
          f"{len({(i['series'], day_of(i['close'])) for i in core})} (series, close day) units, {len(closed_core)} completed close days.")


if __name__ == "__main__":
    main()
