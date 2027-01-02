#!/usr/bin/env python3
"""P4 quant, 2027-01-02: how much is displayed on the deep AAA / diesel rungs a NO taker hits, do P4-07 and P4-08
quote the same event, and how often does a rung leave the 1-10c band between two frames.

Read-only on data/. Recorded frames only: `panel.frames(data, start=, fine=True)` (30-minute full frames + the
two-minute near-close frames of engine/fine.py). No reader of the locked months is used (no hold-out argument to any reader, no
setter call, nothing opened in the history partition); every frame here is from 2026-12-26 on.
No look-ahead: a frame is judged on its own quote; the printed AAA / diesel settlement prints are used ONLY in
section B to say which bot a print would have hurt, never to choose a rung.

Field semantics (engine/fetch.py normalise: `na = 1 - yb` with `nas = ybs`; strategies' own comment: "contracts
bid for YES = contracts offered as NO"): the NO ask is 1 - yb and the depth a NO taker gets at it is `ybs`, the
displayed size of the best YES bid. Recorded near-close rows keep `yb, ya, ybs, yas` (no `nas`). The paper broker
fills a taker at most `execution.fill_fraction` (0.5) of a level's displayed size, shared by every bot in the tick.

Run:  python3 research/notes/p4-deepfav-recorded-books-2027-01-02.py > research/notes/p4-deepfav-recorded-books-2027-01-02.out.txt
"""
import calendar
import collections
import importlib
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel                    # noqa: E402
from engine.fees import fee_per_contract    # noqa: E402

DATA = ROOT / "data"
CFG = json.loads((ROOT / "config" / "fund.json").read_text())
FILL_FRACTION = float(((CFG.get("execution") or {}).get("fill_fraction")) or 0.5)
SERIES = ("KXAAAGASD", "KXDIESELD")
T0 = calendar.timegm((2026, 12, 26, 13, 0, 0))        # the near-close recorder starts 2026-12-26 13:30Z
EPS = 1e-9
SAME_TICK = 1.0                                       # seconds: a full frame and a fine frame of one tick share ts
MAX_STEP = 240.0                                      # two consecutive two-minute frames are at most 4 min apart


def load_bot(modname, cls, bot_id):
    mod = importlib.import_module(modname)
    params = dict(getattr(mod, cls).PARAMS)
    ov = json.loads((ROOT / "pods" / "P4" / "overrides.json").read_text()).get(bot_id, {})
    params.update(ov.get("params") or {})
    return params


P07 = load_bot("strategies.p4_fuel.p4_aaa_lasthour_shoulder", "AaaLastHourShoulder", "P4-07")   # event cap $37
P08 = load_bot("strategies.p4_fuel.p4_aaa_deepfav_no", "AaaDeepFavNo", "P4-08")                   # event cap $20
OLD_CAP_08 = 75.0                                                                                 # the file's own cap


def utc(ts, fmt="%m-%d %H:%M:%SZ"):
    return time.strftime(fmt, time.gmtime(ts))


def pct(xs, q):
    """Linear-interpolated percentile (q in 0..100) of a non-empty list."""
    s = sorted(xs)
    if not s:
        return float("nan")
    k = (len(s) - 1) * q / 100.0
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def share(xs, thr):
    return 100.0 * sum(1 for x in xs if x >= thr - EPS) / len(xs) if xs else float("nan")


# --------------------------------------------------------------------------------------------- load
class Row:
    __slots__ = ("ts", "slow", "mid_id", "event", "series", "close", "h", "yb", "ya", "ybs", "yas", "floor", "fee",
                 "last")


def load():
    """rows[event] = {ts: {market id: Row}} for every recorded frame of the two series within 3 h of the close."""
    rows = collections.defaultdict(lambda: collections.defaultdict(dict))
    slow_ts = collections.defaultdict(set)
    nfine = nfull = 0
    for f in panel.frames(DATA, start=T0, fine=True):
        ts = f.get("ts")
        if ts is None:
            continue
        is_fine = bool(f.get("fine"))
        touched = False
        for m in f.get("markets", ()):
            if m.get("series") not in SERIES:
                continue
            close = m.get("close")
            h = (close - ts) / 3600.0
            if not (0.0 < h <= 3.0 + EPS):
                continue
            r = Row()
            r.ts, r.slow, r.mid_id, r.event, r.series, r.close, r.h = ts, (not is_fine), m["id"], m["event"], m["series"], close, h
            r.yb, r.ya, r.ybs, r.yas = m.get("yb"), m.get("ya"), m.get("ybs"), m.get("yas")
            r.floor = (m.get("strike") or {}).get("floor")
            r.fee = m.get("fee")
            r.last = m.get("last")
            if (m.get("strike") or {}).get("type") != "greater":
                continue
            book = rows[m["event"]][ts]
            old = book.get(m["id"])
            if old is not None:
                r.slow = r.slow or old.slow      # the full frame and the fine frame of one tick are the same book
            book[m["id"]] = r
            touched = True
        if touched:
            if is_fine:
                nfine += 1
            else:
                nfull += 1
    for ev, frames in rows.items():
        for ts, book in frames.items():
            if any(r.slow for r in book.values()):
                slow_ts[ev].add(ts)
    return rows, slow_ts, nfine, nfull


def fee_pc(r, px):
    return fee_per_contract(CFG, {"fee": r.fee}, px)


def rung_eval(r, P, bot08):
    """The bot's own rung_row test. Returns dict or None (no two-sided quote / spread / band)."""
    yb, ya = r.yb, r.ya
    if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
        return None
    if round(ya - yb, 4) > P["max_spread"] + EPS:
        return None
    mid = round(0.5 * (yb + ya), 6)
    if not (P["mid_lo"] - EPS <= mid <= P["mid_hi"] + EPS):
        return None
    no_ask = round(1.0 - yb, 4)
    p_yes = max(P["floor"], P["shrink"] * mid) if bot08 else P["shrink"] * mid
    fee = fee_pc(r, no_ask)
    edge = (1.0 - p_yes) - no_ask - fee
    passes = edge >= P["edge_min"] and no_ask <= P["px_cap"] + EPS
    return dict(mid=mid, no_ask=no_ask, fee=fee, edge=edge, passes=passes, ybs=r.ybs or 0.0, row=r)


def sizing(ev, P, bot08):
    """(qty, stake $) the bot would send for an evaluated rung: floor(cap/unit) capped at floor(fill_frac x ybs)."""
    unit = ev["no_ask"] + ev["fee"]
    q_cap = int(math.floor(P["event_cap_usd"] / unit))
    q_size = int(math.floor((ev["ybs"] or 0.0) * P["fill_frac"]))
    return min(q_cap, q_size), q_cap, q_size, unit


def stake(r, qty, no_ask):
    from engine.fees import fee as fee_fn
    return qty * no_ask + fee_fn(CFG, {"fee": r.fee}, no_ask, qty)


def in_window(h, lo, hi):
    return lo - EPS <= h < hi - EPS or (abs(h - hi) < EPS and hi == 1.9)


def days_of(events):
    return sorted({utc(ev_close[e], "%m-%d") for e in events})


rows, slow_ts, NFINE, NFULL = load()
ev_close = {}
for ev, frames in rows.items():
    for ts, book in frames.items():
        for r in book.values():
            ev_close[ev] = r.close
EVENTS = {s: sorted([e for e in rows if e.startswith("K:" + s + "-") and len(rows[e]) >= 60], key=lambda e: ev_close[e])
          for s in SERIES}
PRINTS = panel.prints(DATA)


def print_of(ev):
    p = PRINTS.get(ev)
    return None if p is None else p.get("v")


def sfmt(x, n=0):
    return "   n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:{6 + n}.{n}f}"


# ------------------------------------------------------------------------------------------- header
print("P4 deep-favourite book depth, overlap and band swings on RECORDED frames  (script run %s)" % utc(time.time(), "%Y-%m-%d %H:%MZ"))
print("data: panel.frames(data, start=2026-12-26 13:00Z, fine=True); recorded-frame sample, NOT the hold-out")
print("frames used: %d near-close (two-minute) frames + %d full 30-minute frames carrying a market of the two series "
      "within 3 h of its close" % (NFINE, NFULL))
for s in SERIES:
    evs = EVENTS[s]
    print("  %-10s events %d, close days %d (%s): %s" % (s, len(evs), len(days_of(evs)), ", ".join(days_of(evs)),
                                                        ", ".join(e.split("-")[-1] for e in evs)))
print("P4-07 params used (file PARAMS + pods/P4/overrides.json): " + json.dumps({k: P07[k] for k in (
    "h_lo", "h_hi", "max_spread", "mid_lo", "mid_hi", "shrink", "edge_min", "event_cap_usd", "px_cap", "fill_frac")}))
print("P4-08 params used: " + json.dumps({k: P08[k] for k in (
    "h_lo", "h_hi", "max_spread", "mid_lo", "mid_hi", "shrink", "floor", "edge_min", "event_cap_usd", "px_cap", "fill_frac")}))
print("paper broker: a taker fills at most %.0f%% of a level's displayed size (config/fund.json execution.fill_fraction)"
      % (100 * FILL_FRACTION))
print()

# field-semantics check on the one live fill of P4-08
ev0, mid0 = "K:KXAAAGASD-27JAN02", "K:KXAAAGASD-27JAN02-3.3400"
fill_ts = 1798859351
print("== 0. Field semantics check: the recorded book at P4-08's one fill (77 NO on >3.340 at 0.97, 03:09:11Z)")
for ts in sorted(rows[ev0]):
    if abs(ts - fill_ts) < 1.0 or abs(ts - fill_ts) in (120.0,):
        pass
near = [ts for ts in sorted(rows[ev0]) if abs(ts - fill_ts) <= 130 and mid0 in rows[ev0][ts]]
for ts in near:
    r = rows[ev0][ts][mid0]
    print("  %s %-5s yb %.2f ya %.2f  ybs %9.2f  yas %9.2f   -> NO ask %.2f with %.0f displayed (broker takes at most %.0f)"
          % (utc(ts), "full" if ts in slow_ts[ev0] else "fine", r.yb, r.ya, r.ybs, r.yas, 1 - r.yb, r.ybs, FILL_FRACTION * r.ybs))
print("  -> the bot's 77 lots at 0.97 = a NO ask of 1 - 0.03 = 0.97, so the fill is against `ybs` (the YES bid size), not `yas`.")
print("     77 lots under the file's own $75 cap needs floor(75/0.9716)=77 and 0.3 x ybs >= 77, i.e. ybs >= 257; the cap, not the")
print("     displayed size, set that quantity. The NO ask the bot lifted had about %.0fx the lots it took on show." %
      (rows[ev0][near[0]][mid0].ybs / 77.0 if near else float("nan")))
print()

# ---------------------------------------------------------------------------------------------- A
HORIZONS = [("0.25-0.75 h", 0.25, 0.75), ("0.75-1.25 h", 0.75, 1.25), ("1.25-1.9 h", 1.25, 1.9), ("0.25-1.9 h", 0.25, 1.9)]
BANDS = [("YES mid 1-10c", 0.01, 0.10), ("YES mid 1-4c", 0.01, 0.04)]


def collect(series, slow_only, lo_h, hi_h, lo_m, hi_m, bot_pass):
    """Every rung-frame of `series` in the horizon with a two-sided quote, spread <= 5c and mid in band."""
    out = []
    for ev in EVENTS[series]:
        for ts, book in rows[ev].items():
            if slow_only and ts not in slow_ts[ev]:
                continue
            for r in book.values():
                h = r.h
                if not (lo_h - EPS <= h < hi_h - EPS or (hi_h >= 1.9 and h <= hi_h + EPS and h >= lo_h - EPS)):
                    continue
                if r.yb is None or r.ya is None or not (0.0 < r.yb < r.ya < 1.0):
                    continue
                if round(r.ya - r.yb, 4) > 0.05 + EPS:
                    continue
                mid = round(0.5 * (r.yb + r.ya), 6)
                if not (lo_m - EPS <= mid <= hi_m + EPS):
                    continue
                if bot_pass:
                    e = rung_eval(r, P08, True)
                    if e is None or not e["passes"]:
                        continue
                out.append(r)
    return out


def table_a(series, slow_only, bot_pass):
    tag = ("%s, %s, %s" % (series, "slow ticks only (the bot's 30-min cadence)" if slow_only else "every two-minute frame",
                           "rungs the P4-08 file would pass (edge >= 0.004, NO ask <= 0.99)" if bot_pass
                           else "raw cell (two-sided quote, spread <= 5c)"))
    print("-- %s" % tag)
    hdr = ("%-13s %-13s %6s %5s %4s %4s | %8s %7s %7s %7s | %6s %6s %6s %6s | %17s" %
           ("YES mid", "horizon", "n", "rungs", "ev", "days", "median", "p10", "p25", "p75", ">=20", ">=67", ">=77", ">=257", "NO ask min/med/max"))
    print(hdr)
    for bname, blo, bhi in BANDS:
        for hname, hlo, hhi in HORIZONS:
            rs = collect(series, slow_only, hlo, hhi, blo, bhi, bot_pass)
            if not rs:
                print("%-13s %-13s %6d  (none)" % (bname, hname, 0))
                continue
            v = [r.ybs or 0.0 for r in rs]
            ask = [round(1 - r.yb, 2) for r in rs]
            evs = {r.event for r in rs}
            print("%-13s %-13s %6d %5d %4d %4d | %8.0f %7.0f %7.0f %7.0f | %5.1f%% %5.1f%% %5.1f%% %5.1f%% |  %.2f / %.2f / %.2f" % (
                bname, hname, len(rs), len({r.mid_id for r in rs}), len(evs), len({utc(r.close, '%m-%d') for r in rs}),
                pct(v, 50), pct(v, 10), pct(v, 25), pct(v, 75), share(v, 20), share(v, 67), share(v, 77), share(v, 257),
                min(ask), pct(ask, 50), max(ask)))
    print()


print("== A. Displayed size at the NO-taker side (ybs = size of the best YES bid = size of the NO ask 1 - yb)")
print("   unit of n: rung-frames (strongly autocorrelated: one rung sits in the same book for many frames); `rungs`, `ev` and")
print("   `days` say how many distinct rungs, events and close days (UTC) stand behind the row. Nested rungs of an event are")
print("   ONE bet; events closing on one UTC day are ONE day. Horizons are hours to the 04:59Z close, lower bound included.")
print("   >=67 is the displayed size at which 0.3 x displayed reaches the 20 lots a $20 cap buys at 0.97; >=257 is what the")
print("   77-lot fill needed under the old $75 cap; >=77 is the trader's question; >=20 the bot's kill threshold.")
print()
for s in SERIES:
    for slow_only in (False, True):
        table_a(s, slow_only, False)
for s in SERIES:
    table_a(s, False, True)
    table_a(s, True, True)

# ---- A2. per event: does any qualifying rung reach a size, per horizon
print("-- A2. Per EVENT (the bet): share of events with at least one qualifying rung-frame in the horizon whose displayed size")
print("   reaches N (raw cell YES mid 1-10c / 1-4c, spread <= 5c; every two-minute frame).")
print("%-10s %-13s %-13s %3s | %8s %8s %8s %8s %8s" % ("series", "YES mid", "horizon", "ev", "with any", ">=20", ">=67", ">=77", ">=257"))
for s in SERIES:
    for bname, blo, bhi in BANDS:
        for hname, hlo, hhi in HORIZONS:
            per = {}
            for r in collect(s, False, hlo, hhi, blo, bhi, False):
                per[r.event] = max(per.get(r.event, 0.0), r.ybs or 0.0)
            n = len(EVENTS[s])
            print("%-10s %-13s %-13s %3d | %5d/%-2d %5d/%-2d %5d/%-2d %5d/%-2d %5d/%-2d" % (
                s, bname, hname, n, len(per), n, sum(1 for v in per.values() if v >= 20), n,
                sum(1 for v in per.values() if v >= 67), n, sum(1 for v in per.values() if v >= 77), n,
                sum(1 for v in per.values() if v >= 257), n))
print()

# ---- A3. what the $20 cap allows
print("== A3. What the caps allow (P4-08 sizing: qty = min(floor(cap / (NO ask + fee)), floor(0.3 x ybs)); the paper broker's own")
print("   limit is floor(0.5 x ybs) and the bot asks for less, so the 0.3 rule binds, not the broker)")
for ask in (0.90, 0.95, 0.97, 0.98, 0.99):
    e = dict(no_ask=ask, fee=0.0, ybs=0)
    fee_c = fee_per_contract(CFG, {"fee": ["k", 1.0, 0]}, ask)
    unit = ask + fee_c
    print("   NO ask %.2f: unit %.4f (fee %.4f), $20 cap = %d lots (needs ybs >= %d), $75 cap = %d lots (needs ybs >= %d), $37 cap = %d lots" % (
        ask, unit, fee_c, math.floor(20 / unit), math.ceil(math.floor(20 / unit) / 0.3 - 1e-9),
        math.floor(75 / unit), math.ceil(math.floor(75 / unit) / 0.3 - 1e-9), math.floor(37 / unit)))
print("   qty the P4-08 file would send on the rungs it passes, at $20 and $75 (bot-passing rungs, 1-10c band, every frame,")
print("   all 0.25-1.9 h; AAA only because the file trades KXAAAGASD only; KXDIESELD shown for reference):")
for s in SERIES:
    rs = collect(s, False, 0.25, 1.9, 0.01, 0.10, True)
    for cap in (20.0, 75.0):
        P = dict(P08, event_cap_usd=cap)
        qs = []
        for r in rs:
            e = rung_eval(r, P08, True)
            qs.append(sizing(e, P, True)[0])
        if not qs:
            continue
        print("   %-10s cap $%-3.0f n %5d rung-frames: qty median %3.0f  p10 %3.0f  p25 %3.0f  share at the cap-lots (cap binds) %5.1f%%  share qty < 20 %5.1f%%  share 0 lots %5.1f%%" % (
            s, cap, len(qs), pct(qs, 50), pct(qs, 10), pct(qs, 25),
            100.0 * sum(1 for r, q in zip(rs, qs) if q >= sizing(rung_eval(r, P08, True), P, True)[1]) / len(qs),
            100.0 * sum(1 for q in qs if q < 20) / len(qs), 100.0 * sum(1 for q in qs if q < 1) / len(qs)))
print()


# ---- A4. the same question for P4-07's own cell (YES mid 10-25c), for contrast
print("== A4. For contrast, P4-07's cell (YES mid 10-25c, spread <= 5c, 0.5-1.25 h, file passes edge >= 0.03 and NO ask <= 0.92), displayed")
print("   size at the NO-taker side and the lots the file would send at its $37 cap and 0.4 x displayed")
for s_ in SERIES:
    rs = []
    for ev in EVENTS[s_]:
        for ts, book in rows[ev].items():
            for r in book.values():
                if 0.5 - EPS <= r.h <= 1.25 + EPS:
                    e = rung_eval(r, P07, False)
                    if e is not None and e["passes"]:
                        rs.append((r, e))
    if not rs:
        print("   %-10s no rung-frame in the cell" % s_)
        continue
    v = [r.ybs or 0.0 for r, _ in rs]
    q = [sizing(e, P07, False)[0] for _, e in rs]
    print("   %-10s n %d rung-frames, %d rungs, %d events, %d days: displayed median %.0f p10 %.0f p25 %.0f p75 %.0f; >=20 %.0f%% >=77 %.0f%%; NO ask %.2f-%.2f; "
          "lots at $37: median %.0f p10 %.0f, at the cap-lots (37-40) %.0f%%" % (
              s_, len(rs), len({r.mid_id for r, _ in rs}), len({r.event for r, _ in rs}), len({utc(r.close, '%m-%d') for r, _ in rs}),
              pct(v, 50), pct(v, 10), pct(v, 25), pct(v, 75), share(v, 20), share(v, 77),
              min(e["no_ask"] for _, e in rs), max(e["no_ask"] for _, e in rs), pct(q, 50), pct(q, 10),
              100.0 * sum(1 for (r, e), qq in zip(rs, q) if qq >= sizing(e, P07, False)[1]) / len(q)))
print()

# ---------------------------------------------------------------------------------------------- B
def first_hit(ev, P, bot08, lo, hi, slow_only, passes_only=True):
    """(ts, evaluation) of the first frame of the event in [lo, hi) hours to close where the bot's rung_row passes;
    the bot takes the best-edge rung at a tick and then holds the event."""
    for ts in sorted(rows[ev]):
        if slow_only and ts not in slow_ts[ev]:
            continue
        book = rows[ev][ts]
        h = next(iter(book.values())).h
        if not (lo - EPS <= h <= hi + EPS):
            continue
        cand = []
        for r in book.values():
            e = rung_eval(r, P, bot08)
            if e is not None and (e["passes"] or not passes_only):
                cand.append(e)
        if cand:
            cand.sort(key=lambda e: -e["edge"])
            return ts, cand[0], cand
    return None


def any_hit(ev, P, bot08, lo, hi, slow_only):
    return first_hit(ev, P, bot08, lo, hi, slow_only) is not None


print("== B. Do P4-07's cell (YES mid 10-25c, spread <= 5c, 0.5-1.25 h, edge >= 0.03, NO ask <= 0.92; KXAAAGASD and KXDIESELD)")
print("      and P4-08's cell (YES mid 1-10c, spread <= 5c, 0.25-1.9 h, edge >= 0.004, NO ask <= 0.99; KXAAAGASD only) both have a")
print("      rung on the SAME event?  (a rung 'in the cell' = the bot's own rung_row + edge/price tests pass at that frame)")
print()


def classify(series, slow_only, bot08_on_series=True):
    res = {}
    for ev in EVENTS[series]:
        a = any_hit(ev, P07, False, P07["h_lo"], P07["h_hi"], slow_only)
        b = any_hit(ev, P08, True, P08["h_lo"], P08["h_hi"], slow_only)
        res[ev] = (a, b)
    return res


def cls_name(a, b):
    return "both" if a and b else "07 only" if a else "08 only" if b else "neither"


for slow_only in (False, True):
    print("-- B1. per EVENT, cell seen at %s" % ("a slow tick (the bots' 30-minute live cadence)" if slow_only
                                                  else "any two-minute frame in its window"))
    for s in SERIES:
        res = classify(s, slow_only)
        cnt = collections.Counter(cls_name(*v) for v in res.values())
        note = "" if s == "KXAAAGASD" else "   (P4-08 does not trade diesel; its cell shown as if it did)"
        print("   %-10s events %2d: 07 only %d | 08 only %d | both %d | neither %d%s" % (
            s, len(res), cnt["07 only"], cnt["08 only"], cnt["both"], cnt["neither"], note))
        for ev in EVENTS[s]:
            a, b = res[ev]
            print("      %-22s close %s  07 %-3s  08 %-3s  -> %s" % (ev[2:], utc(ev_close[ev], "%m-%d"), "yes" if a else "no",
                                                                 "yes" if b else "no", cls_name(a, b)))
    print()

print("-- B2. per CLOSE DAY (events of one UTC close day are one day). 07 = its cell on AAA or diesel that day; 08 = its cell on AAA.")
for slow_only in (False, True):
    days = sorted({utc(ev_close[e], "%m-%d") for s in SERIES for e in EVENTS[s]})
    cnt = collections.Counter()
    lines = []
    for d in days:
        a = any(any_hit(e, P07, False, P07["h_lo"], P07["h_hi"], slow_only) for s in SERIES for e in EVENTS[s] if utc(ev_close[e], "%m-%d") == d)
        b = any(any_hit(e, P08, True, P08["h_lo"], P08["h_hi"], slow_only) for e in EVENTS["KXAAAGASD"] if utc(ev_close[e], "%m-%d") == d)
        cnt[cls_name(a, b)] += 1
        lines.append((d, a, b))
    print("   %s: %d close days: 07 only %d | 08 only %d | both %d | neither %d" % (
        "slow ticks " if slow_only else "every frame", len(days), cnt["07 only"], cnt["08 only"], cnt["both"], cnt["neither"]))
    for d, a, b in lines:
        print("      %s  07 %-3s 08 %-3s -> %s" % (d, "yes" if a else "no", "yes" if b else "no", cls_name(a, b)))
print()

print("-- B3. on KXAAAGASD events where both cells are met at some slow tick: the rungs each bot would take FIRST (slow ticks,")
print("   first tick in its own window where its cell passes, best-edge rung, sizing at the real caps and at the recorded size)")
print("   07 acts %.2f-%.2f h before the close, 08 %.2f-%.2f h. Both rungs are 'greater' (YES = print above the strike), so any two" %
      (P07["h_lo"], P07["h_hi"], P08["h_lo"], P08["h_hi"]))
print("   are nested: a print above the HIGHER strike loses both NOs, a print between the two strikes loses the lower strike's NO only.")
tot_cap = P07["event_cap_usd"] + P08["event_cap_usd"]
print("   worst case at the caps: $%.0f (07) + $%.0f (08) = $%.0f an event; with the recorded sizes:" %
      (P07["event_cap_usd"], P08["event_cap_usd"], tot_cap))
hdr = "   %-9s %-7s | %-42s | %-42s | %-9s | %-12s | %-18s | %s" % (
    "event", "print", "07 rung: hours, yb/ya, ybs, qty, $ (strike)", "08 rung: hours, yb/ya, ybs, qty, $ (strike)", "K08 vs K07",
    "print > max K", "between the two K", "outcome at the print")
print(hdr)
pairs = 0
for ev in EVENTS["KXAAAGASD"]:
    f7 = first_hit(ev, P07, False, P07["h_lo"], P07["h_hi"], True)
    f8 = first_hit(ev, P08, True, P08["h_lo"], P08["h_hi"], True)
    if not (f7 and f8):
        continue
    pairs += 1
    t7, e7, _ = f7
    t8, e8, _ = f8
    q7 = sizing(e7, P07, False)[0]
    q8 = sizing(e8, P08, True)[0]
    s7 = stake(e7["row"], q7, e7["no_ask"])
    s8 = stake(e8["row"], q8, e8["no_ask"])
    k7, k8 = e7["row"].floor, e8["row"].floor
    pr = print_of(ev)
    if pr is None:
        out = "not settled yet"
    else:
        lose7, lose8 = pr > k7 + EPS, pr > k8 + EPS
        out = "07 %s, 08 %s" % ("LOSES -$%.2f" % s7 if lose7 else "wins", "LOSES -$%.2f" % s8 if lose8 else "wins")
    if abs(k7 - k8) < 1e-9:
        rel, mid_loss = "SAME K", "none (one strike)"
    elif k8 > k7:
        rel, mid_loss = "K08 > K07", "-$%.2f (07 only)" % s7
    else:
        rel, mid_loss = "K08 < K07", "-$%.2f (08 only)" % s8
    print("   %-9s %-7s | %.2fh %.2f/%.2f %5.0f q%3d $%5.2f (K %.3f) | %.2fh %.2f/%.2f %5.0f q%3d $%5.2f (K %.3f) | %-9s | -$%-10.2f | %-18s | %s" % (
        ev.split("-")[-1], "%.3f" % pr if pr is not None else "n/a", (e7["row"].close - t7) / 3600, e7["row"].yb, e7["row"].ya,
        e7["ybs"], q7, s7, k7, (e8["row"].close - t8) / 3600, e8["row"].yb, e8["row"].ya, e8["ybs"], q8, s8, k8,
        rel, s7 + s8, mid_loss, out))
print("   pairs: %d of %d AAA events. Bots' own caps: $%.0f + $%.0f = $%.0f worst case if a print lands above the higher strike." % (
    pairs, len(EVENTS["KXAAAGASD"]), P07["event_cap_usd"], P08["event_cap_usd"], tot_cap))
print()

print("-- B4. same frame: how many two-minute frames of AAA events have a rung in 07's cell AND a rung in 08's cell at the")
print("   same instant (inside the hours where the two windows overlap, 0.5-1.25 h)?")
nb = nb7 = nb8 = nfr = 0
per_event = collections.Counter()
for ev in EVENTS["KXAAAGASD"]:
    for ts, book in rows[ev].items():
        h = next(iter(book.values())).h
        if not (P07["h_lo"] - EPS <= h <= P07["h_hi"] + EPS):
            continue
        nfr += 1
        e7 = any((e := rung_eval(r, P07, False)) is not None and e["passes"] for r in book.values())
        e8 = any((e := rung_eval(r, P08, True)) is not None and e["passes"] for r in book.values())
        nb7 += e7
        nb8 += e8
        if e7 and e8:
            nb += 1
            per_event[ev] += 1
print("   frames in 0.5-1.25 h: %d; 07's cell met in %d (%.0f%%), 08's in %d (%.0f%%), both in %d (%.0f%%); events with a both-frame: %d of %d" % (
    nfr, nb7, 100.0 * nb7 / max(1, nfr), nb8, 100.0 * nb8 / max(1, nfr), nb, 100.0 * nb / max(1, nfr), len(per_event), len(EVENTS["KXAAAGASD"])))
print()

# ---------------------------------------------------------------------------------------------- C swings
print("== C. Swings: how often does a rung leave the band between two CONSECUTIVE recorded frames inside the window?")
print("   start state: rung in the band (mid 1-10c, two-sided, spread <= 5c) at a frame inside 0.25-1.9 h; next frame = the next")
print("   recorded frame of the same market (consecutive two-minute frames, gap <= %.0f s, also inside the window)." % MAX_STEP)
print("   'leaves' = at the next frame the rung is not in that band (mid > 10c, or mid < 1c, or a side of the book gone, or")
print("   spread > 5c). The same is shown for the 10-25c band of P4-07 (0.5-1.25 h).")


def swings(series, lo_m, hi_m, lo_h, hi_h, only_passing=False):
    tr = collections.Counter()
    by_ev = collections.defaultdict(lambda: [0, 0])
    big = []
    for ev in EVENTS[series]:
        ts_list = sorted(rows[ev])
        ids = collections.defaultdict(list)
        for ts in ts_list:
            for mid_id, r in rows[ev][ts].items():
                ids[mid_id].append(r)
        for mid_id, rs in ids.items():
            for a, b in zip(rs, rs[1:]):
                if b.ts - a.ts > MAX_STEP or a.ts == b.ts:
                    tr["gap-skipped"] += 1 if b.ts - a.ts > MAX_STEP else 0
                    continue
                if not (lo_h - EPS <= a.h <= hi_h + EPS and lo_h - EPS <= b.h <= hi_h + EPS):
                    continue
                ea = (a.yb is not None and a.ya is not None and 0.0 < a.yb < a.ya < 1.0 and round(a.ya - a.yb, 4) <= 0.05 + EPS
                      and lo_m - EPS <= round(0.5 * (a.yb + a.ya), 6) <= hi_m + EPS)
                if not ea:
                    continue
                if only_passing:
                    e0 = rung_eval(a, P08, True)
                    if e0 is None or not e0["passes"]:
                        continue
                by_ev[ev][0] += 1
                tr["start in band"] += 1
                two = b.yb is not None and b.ya is not None and 0.0 < b.yb < b.ya < 1.0
                if two:
                    mb = round(0.5 * (b.yb + b.ya), 6)
                    sp = round(b.ya - b.yb, 4)
                    if lo_m - EPS <= mb <= hi_m + EPS and sp <= 0.05 + EPS:
                        tr["stays"] += 1
                        continue
                    kind = "leaves: mid above band" if mb > hi_m + EPS else "leaves: mid below band" if mb < lo_m - EPS else "leaves: spread > 5c"
                    ma = 0.5 * (a.yb + a.ya)
                    big.append((abs(mb - ma), ev, mid_id, a.ts, b.ts, ma, mb, a.h))
                else:
                    kind = "leaves: side of the book gone"
                    ma = 0.5 * (a.yb + a.ya)
                    big.append((float("nan"), ev, mid_id, a.ts, b.ts, ma, None, a.h))
                tr[kind] += 1
                tr["leaves (all)"] += 1
                by_ev[ev][1] += 1
    return tr, by_ev, big


for s in SERIES:
    for (nm, lo_m, hi_m, lo_h, hi_h, onlyp) in (("P4-08 band YES mid 1-10c, 0.25-1.9 h", 0.01, 0.10, 0.25, 1.9, False),
                                               ("P4-08 band, starts restricted to rungs the file passes (edge >= 0.004)", 0.01, 0.10, 0.25, 1.9, True),
                                               ("P4-07 band YES mid 10-25c, 0.5-1.25 h", 0.10, 0.25, 0.5, 1.25, False)):
        tr, by_ev, big = swings(s, lo_m, hi_m, lo_h, hi_h, onlyp)
        n = tr["start in band"]
        print("-- %s, %s" % (s, nm))
        print("   rung-steps starting in the band: %d (on %d events, %d close days); leave at the next frame: %d (%.2f%%)" % (
            n, len(by_ev), len({utc(ev_close[e], '%m-%d') for e in by_ev}), tr["leaves (all)"], 100.0 * tr["leaves (all)"] / max(1, n)))
        for k in ("leaves: mid above band", "leaves: mid below band", "leaves: spread > 5c", "leaves: side of the book gone"):
            if tr[k]:
                print("      %-32s %d" % (k, tr[k]))
        evl = [e for e, (a, b) in by_ev.items() if b]
        print("   events with at least one such exit: %d of %d; per event exits/steps: %s" % (
            len(evl), len(EVENTS[s]), ", ".join("%s %d/%d" % (e.split("-")[-1], v[1], v[0]) for e, v in sorted(by_ev.items(), key=lambda kv: ev_close[kv[0]]))))
        jumps = sorted([b for b in big if b[0] == b[0] and b[0] >= 0.10], reverse=True)
        print("   exits where the mid moved >= 10c in one step: %d" % len(jumps))
        for mv, ev, mid_id, ta, tb, ma, mb, ha in jumps[:8]:
            print("      %s %s  %s -> %s  mid %.3f -> %.3f (%.0fc in %.0f s, %.2f h before the close)" % (
                ev.split("-")[-1], mid_id.split("-")[-1], utc(ta), utc(tb), ma, mb, 100 * mv, tb - ta, ha))
print()

# ---- C2. the big swings: any rung with a >= 15c mid move within 10 minutes, start in 1-10c
print("-- C2. Swings to look for by name: a rung that starts with a mid <= 10c (two-sided, spread <= 5c) and whose mid is >= 20c at")
print("   any frame within the next 10 minutes, both frames inside 0.25-1.9 h (the '5c -> 27c within minutes' shape).")
for s in SERIES:
    seen = []
    for ev in EVENTS[s]:
        ids = collections.defaultdict(list)
        for ts in sorted(rows[ev]):
            for mid_id, r in rows[ev][ts].items():
                ids[mid_id].append(r)
        for mid_id, rs in ids.items():
            for i, a in enumerate(rs):
                if a.yb is None or a.ya is None or not (0.0 < a.yb < a.ya < 1.0) or round(a.ya - a.yb, 4) > 0.05 + EPS:
                    continue
                ma = 0.5 * (a.yb + a.ya)
                if not (0.01 - EPS <= ma <= 0.10 + EPS and 0.25 - EPS <= a.h <= 1.9 + EPS):
                    continue
                for b in rs[i + 1:]:
                    if b.ts - a.ts > 600:
                        break
                    if b.yb is None or b.ya is None or not (0.0 < b.yb < b.ya < 1.0):
                        continue
                    mb = 0.5 * (b.yb + b.ya)
                    if mb >= 0.20 and b.h >= 0.25 - EPS:
                        seen.append((ev, mid_id, a, b, ma, mb))
                        break
    bye = collections.OrderedDict()
    for ev, mid_id, a, b, ma, mb in seen:
        bye.setdefault((ev, mid_id), (a, b, ma, mb))
    print("   %-10s episodes (distinct rungs): %d on %d events" % (s, len(bye), len({k[0] for k in bye})))
    for (ev, mid_id), (a, b, ma, mb) in list(bye.items())[:10]:
        print("      %s %s: %s mid %.3f -> %s mid %.3f (%.0f s)" % (ev.split("-")[-1], mid_id.split("-")[-1], utc(a.ts), ma, utc(b.ts), mb, b.ts - a.ts))
print()
# ---- C3: size of the moves from a band start (1 step = 2 min, 5 steps = 10 min), and the same past the window edge
print("-- C3. How far does the mid of a rung that STARTS in the 1-10c band (two-sided, spread <= 5c, inside 0.25-1.9 h) go in the next")
print("   1 frame (2 min) and in the next 5 frames (10 min)? Up-moves of the mid, in cents; n = rung-frames that start in the band.")
for s in SERIES:
    for tag, lo_h in (("inside the window (next frames also >= 0.25 h)", 0.25), ("to the close (next frames down to h > 0)", 0.0)):
        n = 0
        up1 = collections.Counter()
        up5 = collections.Counter()
        ex = []
        for ev in EVENTS[s]:
            ids = collections.defaultdict(list)
            for ts in sorted(rows[ev]):
                for mid_id, r in rows[ev][ts].items():
                    ids[mid_id].append(r)
            for mid_id, rs in ids.items():
                for i, a in enumerate(rs):
                    if a.yb is None or a.ya is None or not (0.0 < a.yb < a.ya < 1.0) or round(a.ya - a.yb, 4) > 0.05 + EPS:
                        continue
                    ma = 0.5 * (a.yb + a.ya)
                    if not (0.01 - EPS <= ma <= 0.10 + EPS and 0.25 - EPS <= a.h <= 1.9 + EPS):
                        continue
                    n += 1
                    best1 = best5 = 0.0
                    for k, b in enumerate(rs[i + 1:i + 6]):
                        if b.ts - a.ts > 600 or b.h < lo_h - EPS or b.yb is None or b.ya is None or not (0.0 < b.yb < b.ya < 1.0):
                            continue
                        d = 0.5 * (b.yb + b.ya) - ma
                        best5 = max(best5, d)
                        if k == 0:
                            best1 = max(best1, d)
                    for thr in (0.03, 0.05, 0.10, 0.15):
                        up1[thr] += best1 >= thr - EPS
                        up5[thr] += best5 >= thr - EPS
                    if best5 >= 0.05:
                        ex.append((best5, ev, mid_id, a.ts, ma))
        print("   %-10s %s: n %d; next frame up >= 3c/5c/10c/15c: %d/%d/%d/%d; within 10 min up >= 3c/5c/10c/15c: %d/%d/%d/%d" % (
            s, tag, n, up1[0.03], up1[0.05], up1[0.10], up1[0.15], up5[0.03], up5[0.05], up5[0.10], up5[0.15]))
        if lo_h == 0.0 and ex:
            seen_r = set()
            for d, ev, mid_id, ts, ma in sorted(ex, reverse=True):
                if (ev, mid_id) in seen_r:
                    continue
                seen_r.add((ev, mid_id))
                print("        largest: %s %s from %s mid %.3f, up %.0fc within 10 min" % (ev.split("-")[-1], mid_id.split("-")[-1], utc(ts), ma, 100 * d))
                if len(seen_r) >= 4:
                    break
print()

# ---- B5: why P4-07 has no diesel rung
print("-- B5. Diagnostic: KXDIESELD rung-frames in P4-07's window (0.5-1.25 h) with a two-sided quote, by mid bucket (why the diesel")
print("   10-25c cell is empty); same for KXAAAGASD.")
for s in SERIES:
    bk = collections.Counter()
    sp = collections.Counter()
    for ev in EVENTS[s]:
        for ts, book in rows[ev].items():
            for r in book.values():
                if not (0.5 - EPS <= r.h <= 1.25 + EPS) or r.yb is None or r.ya is None or not (0.0 < r.yb < r.ya < 1.0):
                    continue
                md = 0.5 * (r.yb + r.ya)
                b = "<1c" if md < 0.01 else "1-10c" if md <= 0.10 else "10-25c" if md <= 0.25 else "25-75c" if md < 0.75 else "75c+"
                bk[b] += 1
                if b == "10-25c":
                    sp[round(r.ya - r.yb, 2)] += 1
    print("   %-10s two-sided rung-frames by mid: %s; 10-25c spreads: %s" % (
        s, ", ".join("%s %d" % (k, bk[k]) for k in ("<1c", "1-10c", "10-25c", "25-75c", "75c+")), dict(sorted(sp.items())) or "none"))
print()

# ---- C1b: where the 'side of the book gone' exits start, and how many slow ticks fall in each bot's window
print("-- C1b. 'Side gone' exits of the AAA 1-10c band by the YES bid the rung had at the start (a 1c bid is a NO ask of 0.99 that fails")
print("   the P4-08 file's edge test), and slow ticks (live looks) per event inside each bot's window:")
gone = collections.Counter()
for ev in EVENTS["KXAAAGASD"]:
    ids = collections.defaultdict(list)
    for ts in sorted(rows[ev]):
        for k, r in rows[ev][ts].items():
            ids[k].append(r)
    for k, rs in ids.items():
        for a, b in zip(rs, rs[1:]):
            if b.ts - a.ts > MAX_STEP or a.ts == b.ts or not (0.25 - EPS <= a.h <= 1.9 + EPS and 0.25 - EPS <= b.h <= 1.9 + EPS):
                continue
            if a.yb is None or a.ya is None or not (0.0 < a.yb < a.ya < 1.0) or round(a.ya - a.yb, 4) > 0.05 + EPS:
                continue
            if not (0.01 - EPS <= 0.5 * (a.yb + a.ya) <= 0.10 + EPS):
                continue
            if b.yb is None or b.ya is None:
                gone[(a.yb, "YES bid gone" if b.yb is None else "YES ask gone")] += 1
print("   exits by (start YES bid, what disappeared): %s" % dict(gone))
for nm, lo, hi in (("P4-07 window 0.5-1.25 h", 0.5, 1.25), ("P4-08 window 0.25-1.9 h", 0.25, 1.9)):
    cnts = [sum(1 for ts in slow_ts[ev] if lo - EPS <= next(iter(rows[ev][ts].values())).h <= hi + EPS) for ev in EVENTS["KXAAAGASD"]]
    print("   %s: slow ticks per AAA event %s" % (nm, cnts))
print()

# ---- C4: the 30-minute full frames, all hours to the close (covers 3-18 h out, where the near-close frames do not reach)
print("-- C4. Same question on the 30-minute FULL frames only (every hour to the close, 2026-12-26 on): a rung with a two-sided")
print("   quote, mid <= 10c, whose mid at the NEXT full frame (25-35 min later) is >= 20c. Frames between are not recorded there.")
last = {}
n_start = 0
hits = []
for f in panel.frames(DATA, start=T0):            # full frames only (no fine=True)
    ts = f.get("ts")
    if ts is None:
        continue
    for m in f.get("markets", ()):
        if m.get("series") not in SERIES or (m.get("strike") or {}).get("type") != "greater":
            continue
        yb, ya = m.get("yb"), m.get("ya")
        cur = None
        if yb is not None and ya is not None and 0.0 < yb < ya < 1.0:
            cur = (ts, 0.5 * (yb + ya), yb, ya, (m["close"] - ts) / 3600.0)
        prev = last.get(m["id"])
        if prev is not None and cur is not None and ts - prev[0] <= 2100 and prev[1] <= 0.10 + EPS:
            n_start += 1
            if cur[1] >= 0.20:
                hits.append((m["id"], prev, cur))
        last[m["id"]] = cur
print("   consecutive full-frame pairs starting at mid <= 10c: %d; ending >= 20c: %d" % (n_start, len(hits)))
for mid_id, a, b in hits[:10]:
    print("      %s %s mid %.3f (%.1f h out) -> %s mid %.3f" % (mid_id.split(":")[1], utc(a[0]), a[1], a[4], utc(b[0]), b[1]))
print()

print("LIMITS: 7 close days (2026-12-27 to 2027-01-02) of two-minute near-close frames; recorded since 2026-12-19, near-close only from")
print("2026-12-26 13:30Z. Rung-frames are not independent draws: a size is a fact about an event's book on a day, not a sample of")
print("thousands. No claim of an edge is made here. Other bots' takes in the same tick reduce what the broker leaves (`taken` is shared).")
