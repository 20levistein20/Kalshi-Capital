#!/usr/bin/env python3
"""MAKER-823: markout of a post-only quote that rests one tick inside the touch (or joins it), measured on the volume-step
rows (`pv`) that the engine writes since 2026-12-29 19:00Z for every market OUTSIDE its last 3 h that traded since the
tick before. Paper only, read-only on data/, a measurement and not a bot. No Kalshi tool is used.

Reproduce:  bash scripts/sync_data.sh && python3 research/notes/code/maker823_stepmarkout.py > research/notes/code/maker823_stepmarkout.out.txt

PRE-DECLARATION (written before any markout number was printed; only the row census of probe runs had been seen):
  H (primary cell P1). On the zero-maker-fee national AAA gasoline and diesel ladders (KXAAAGASD, KXAAAGASW, KXDIESELD,
     KXDIESELW), when the book BEFORE the trade was at least 3 ticks wide, a post-only quote one tick inside the touch
     (bid on a step that hit the bid, ask on a step that lifted the ask, the two sides pooled so a one-way drift cancels)
     earns >= +0.50 c per contract against the mid 5 minutes after the frame that shows the trade, net of the maker fee.
  PASS as a LEAD only if all of: >= 30 independent units (event x side x 15-minute bucket), >= 4 series-day clusters,
     cluster-robust t >= 2, and both sides of the pair individually >= 0. A lead is not a seat: a seat needs >= 10
     independent close days per cell (impossible before 2027-01-05, the window being one UTC day today).
  Everything else printed is EXPLORATORY: the number of cells looked at is printed as `looks`, and an exploratory cell
  counts only at |t| >= 3 with >= 10 clusters (none can reach that in this window; the table says so).
  Horizons: 1, 2, 5, 15, 30 minutes were asked for; the engine's grid is 2 minutes, so h = 1 is not observable (its cell
  is h = 2: the next tick). A mark is the mid of the observation nearest to t + h within a tolerance (below); a market
  that does not trade again and is not in a 30-minute frame has NO observation, so coverage is printed per horizon and
  the marks are SELECTED by "something was recorded later". `nf` = the first 30-minute full frame at least 2 minutes after
  the trade (every market is in it): unselected, but its elapsed time is 2-32 minutes, not a fixed horizon.

ADDENDUM (written AFTER the first full print, so it is post-hoc and labelled as such): the first print showed P1 failing
  (n too small and negative), and one exploratory cell with a positive mean, P2 = zero-fee series, the quoted side's touch
  holds > 100 contracts, pre-spread >= 4 ticks, improved quote. P2 is a selected lead out of `looks` cells, not a result.
  Section 9 tests it against its own selection (a permutation of the post-trade mid moves within series x side, over the
  same 44-cell family of sections 4 and 5) and freezes it for a forward test: run the script with `--from 2026-12-30T00:05`
  and every row it then reads is out of sample for P2 (the data to 00:04Z are the sample P2 was picked on).

Definitions (cents per contract; 1c = 0.01):
  step row   = a market row carrying `pv` = [ts, vol, yb, ya, ybs, yas, last] of the tick BEFORE; contracts = vol - pv[1].
  side       = `last` <= the old best bid: a taker SOLD YES into the bid ("hit": a resting bid was filled);
               `last` >= the old best ask: a taker BOUGHT YES ("lift": a resting ask was filled);
               else "inside" (not used). A step can hold several prints at both sides; only `last` is seen.
  confirmed  = the book after the step shows the print on that side (touch moved away or shrank).
  improved   = a post-only quote one tick better than the old touch (needs the old spread >= 2 ticks); fill price
               yb + tick (bid) or ya - tick (ask); it is filled by every step of its side (it is first in line).
  joined     = a quote at the old touch, behind ybs (yas) contracts: counted as filled only if the step > the queue.
  markout    = (mid_h - fill) for a bid, (fill - mid_h) for an ask.  capture = mid_pre - fill (bid) / fill - mid_pre (ask),
               adverse = markout - capture (negative = the mid moved against the quote). net = markout - maker fee.
  exit-at-touch = the same fill marked at the touch a position would be closed into (bid for a long, ask for a short) at
               the mark time, i.e. the half-spread of the mark book is paid instead of earned; no taker fee is added (it
               would be a further ceil(0.07*P*(1-P)) per contract, ~1.75c at 50c). The mid markout is the result for an
               inventory-neutral two-sided maker (every fill later offset by a fill on the other side); exit-at-touch is
               the result of a single position closed at once. Real P&L of a maker lies between them.
  maker fee  = ceil(0.0175 * M * 10 * P * (1-P) to the cent) / 10 per contract (a 10-lot, the fund's size) only where the
               market row's fee tuple has maker01 = 1 (the engine sets it from config fees.maker_series); else 0.
  unit       = (event, side, 15-minute bucket): the mean of its rows (nested rungs and bursts are ONE observation).
  cluster    = (series, UTC day): this window is ONE UTC day, so a cluster is a series. t uses cluster-robust SE.
  perp clock = this script never reads a perp. Any gate built on a perp ref must pair the ladder quote of tick k with the
               perp ref of tick k-1, never the same frame's (engine note 2026-12-29).
"""
from __future__ import annotations

import bisect
import collections
import datetime
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
T0 = datetime.datetime(2026, 12, 29, 19, 0, tzinfo=datetime.timezone.utc).timestamp()
FROM = T0
if "--from" in sys.argv:
    FROM = max(T0, datetime.datetime.fromisoformat(sys.argv[sys.argv.index("--from") + 1]).replace(
        tzinfo=datetime.timezone.utc).timestamp())
HOR = (2, 5, 15, 30)                       # minutes (h=1 is below the 2-minute grid)
TOL = {2: 60.0, 5: 60.0, 15: 120.0, 30: 300.0}
MAXGAP = 200.0                             # a step's book-before must be at most this old
EPS = 1e-9
LOOKS = [0]


def group(s):
    if s in ("KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW"):
        return "AAA/diesel national D,W"
    if s == "KXAAAGASM":
        return "AAA monthly (maker fee)"
    if s.startswith("KXAAAGASCD"):
        return "AAA state change"
    if s.startswith(("KXGOLD", "KXSILVER")):
        return "gold/silver"
    if s.startswith(("KXWTI", "KXBRENT", "KXNATGAS", "KXEIA", "KXNGAS")):
        return "oil/gas ladders"
    return "other commodity"


def mfee(px, mult, applies, lot=10):
    if not applies or px is None:
        return 0.0
    raw = 0.0175 * mult * lot * px * (1 - px)
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 / lot * 100.0      # cents per contract


def two_sided(yb, ya):
    return yb is not None and ya is not None and ya > yb


class Obs:
    """Per market: sorted (ts, mid) observations of every source, and the full-frame subset."""

    def __init__(self):
        self.a = collections.defaultdict(list)
        self.f = collections.defaultdict(list)

    def add(self, mid, ts, yb, ya, full=False):
        if two_sided(yb, ya):
            self.a[mid].append((ts, ((yb + ya) / 2, yb, ya)))
            if full:
                self.f[mid].append((ts, ((yb + ya) / 2, yb, ya)))

    def finish(self):
        for d in (self.a, self.f):
            for k in d:
                d[k].sort(key=lambda x: x[0])
                d[k] = (tuple(t for t, _ in d[k]), tuple(v for _, v in d[k]))

    def near(self, mid, tt, tol, after):
        ts, vs = self.a.get(mid, ((), ()))
        i = bisect.bisect_left(ts, tt)
        best = None
        for j in (i - 1, i):
            if 0 <= j < len(ts) and ts[j] > after + 1.0 and abs(ts[j] - tt) <= tol:
                if best is None or abs(ts[j] - tt) < abs(ts[best] - tt):
                    best = j
        return None if best is None else vs[best]

    def next_full(self, mid, after):
        ts, vs = self.f.get(mid, ((), ()))
        i = bisect.bisect_left(ts, after)
        return vs[i] if i < len(ts) else None


def load():
    obs = Obs()
    rows = []
    n_frames = 0
    first = last = None
    for fr, src in panel.frames(DATA, start=T0, fine=True, steps=True, with_source=True):   # marks may look past FROM
        n_frames += 1
        t = fr["ts"]
        first = t if first is None else first
        last = t
        full = not fr.get("fine")
        for m in fr.get("markets", []):
            mid = m["id"]
            obs.add(mid, t, m.get("yb"), m.get("ya"), full)
            pv = m.get("pv")
            if pv:
                obs.add(mid, pv[0], pv[2], pv[3])
                if t >= FROM:
                    rows.append((t, m))
    obs.finish()
    return obs, rows, n_frames, first, last


def build(obs, rows):
    ev = []
    census = collections.Counter()
    for t, m in rows:
        pv = m["pv"]
        s = m["series"]
        g = group(s)
        dv = (m.get("vol") or 0.0) - (pv[1] or 0.0)
        census[(g, "rows")] += 1
        census[(g, "contracts")] += max(dv, 0.0)
        pyb, pya, pybs, pyas, lst = pv[2], pv[3], pv[4], pv[5], m.get("last")
        if t - pv[0] > MAXGAP or dv <= 0:
            census[(g, "stale/zero")] += 1
            continue
        if not two_sided(pyb, pya) or lst is None:
            census[(g, "one-sided pre")] += 1
            continue
        tick = m.get("tick") or 0.01
        if lst <= pyb + EPS:
            side = "hit"
        elif lst >= pya - EPS:
            side = "lift"
        else:
            census[(g, "inside")] += 1
            continue
        yb, ya, ybs, yas = m.get("yb"), m.get("ya"), m.get("ybs"), m.get("yas")
        if side == "hit":
            conf = (yb is None) or yb < pyb - EPS or (abs(yb - pyb) < EPS and (ybs or 0) < (pybs or 0) - EPS)
        else:
            conf = (ya is None) or ya > pya + EPS or (abs(ya - pya) < EPS and (yas or 0) < (pyas or 0) - EPS)
        census[(g, side)] += 1
        census[(g, "confirmed")] += 1 if conf else 0
        spr = int(round((pya - pyb) / tick))
        mid_pre = (pyb + pya) / 2
        fee = m.get("fee") or ["k", 1.0, 0]
        mult, applies = (fee[1] if len(fee) > 1 and fee[1] is not None else 1.0), bool(fee[2]) if len(fee) > 2 else False
        sgn = 1 if side == "hit" else -1               # bid fill gains when the mid rises
        queue = (pybs if side == "hit" else pyas) or 0.0
        # improved quote one tick inside
        px_imp = pyb + tick if side == "hit" else pya - tick
        px_join = pyb if side == "hit" else pya
        r = dict(t=t, mid=m["id"], event=m["event"], series=s, grp=g, side=side, dv=dv, spr=spr, tick=tick, conf=conf,
                 queue=queue, mid_pre=mid_pre, px_imp=px_imp, px_join=px_join, fee_imp=mfee(px_imp, mult, applies),
                 fee_join=mfee(px_join, mult, applies), applies=applies, sgn=sgn, p=mid_pre,
                 mid_post=((yb + ya) / 2) if two_sided(yb, ya) else None, bucket=int(t // 900), clu=(s, datetime.datetime.fromtimestamp(t, datetime.timezone.utc).date().isoformat()),
                 hr=int(t // 3600))
        r["cap_imp"] = sgn * (mid_pre - px_imp) * 100 if spr >= 2 else None
        r["cap_join"] = sgn * (mid_pre - px_join) * 100
        for h in HOR:
            mh = obs.near(m["id"], t + h * 60, TOL[h], t)
            r["m%d" % h] = mh
        r["mnf"] = obs.next_full(m["id"], t + 120)
        ev.append(r)
    return ev, census


def mark(r, key, kind):
    """(markout, capture, adverse, fee) in cents for the quote kind ('imp'|'join') at mark `key`, or None."""
    mh = r.get(key)
    if mh is None:
        return None
    exit_px = mh[1] if r["sgn"] == 1 else mh[2]          # the touch a long would sell into (bid) / a short buy back at (ask)
    mh = mh[0]
    if kind == "imp":
        if r["spr"] < 2:
            return None
        px, fee = r["px_imp"], r["fee_imp"]
    else:
        if r["dv"] <= r["queue"]:
            return None
        px, fee = r["px_join"], r["fee_join"]
    mo = r["sgn"] * (mh - px) * 100
    cap = r["sgn"] * (r["mid_pre"] - px) * 100
    ex = r["sgn"] * (exit_px - px) * 100 if exit_px is not None else None
    return mo, cap, mo - cap, fee, ex


def units(rs, key, kind):
    """One observation per (event, side, bucket): equal-weight mean of its rows; cluster = series-day."""
    u = collections.defaultdict(list)
    for r in rs:
        v = mark(r, key, kind)
        if v is not None:
            u[(r["event"], r["side"], r["bucket"], r["clu"], r["hr"])].append(v)
    out = []
    for k, vs in u.items():
        n = len(vs)
        exs = [v[4] for v in vs if v[4] is not None]
        out.append((k[3], sum(v[0] for v in vs) / n, sum(v[1] for v in vs) / n, sum(v[2] for v in vs) / n,
                    sum(v[3] for v in vs) / n, n, k[4], (sum(exs) / len(exs)) if exs else None))
    return out


def tstat(us, by="series"):
    """mean of (markout - fee) over units and its cluster-robust t. clusters = series-day (default) or the clock hour
    (`by="hour"`: ALL series of one hour are one cluster, so cross-series moves of one hour count once; at most 6 hours
    here). t is reported only with >= 4 clusters, and with few clusters it must be read against t(C-1), not 1.96."""
    if not us:
        return None
    x = [(c if by == "series" else h, mo - fee) for c, mo, _, _, fee, _, h, _ in us]
    N = len(x)
    ybar = sum(v for _, v in x) / N
    by = collections.defaultdict(float)
    for c, v in x:
        by[c] += v - ybar
    C = len(by)
    if C < 4:
        return ybar, float("nan"), C
    se = math.sqrt(sum(s * s for s in by.values()) * C / (C - 1.0)) / N
    return ybar, (ybar / se if se > 0 else float("nan")), C


def cell(rs, key, kind, label, looks=True):
    us = units(rs, key, kind)
    if looks:
        LOOKS[0] += 1
    if not us:
        return "%-44s %-5s n_rows 0" % (label, key)
    nrows = sum(u[5] for u in us)
    ts = tstat(us)
    th = tstat(us, "hour")
    n = len(us)
    f = lambda i: sum(u[i] for u in us) / n
    g = lambda x: ("%+.2f" % x) if x == x else " n/a"
    exu = [u[7] - u[4] for u in us if u[7] is not None]
    return "%-44s %-5s rows %4d units %4d clus %2d hrs %d | capture %+6.2f adverse %+7.2f fee %5.2f  net %+7.2f  t_series %s t_hour %s | exit-at-touch net %s" % (
        label, key, nrows, n, ts[2], th[2], f(2), f(3), f(4), ts[0], g(ts[1]), g(th[1]),
        ("%+.2f" % (sum(exu) / len(exu))) if exu else "n/a")


def main():
    obs, rows, nfr, first, last = load()
    ev, census = build(obs, rows)
    iso = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d %H:%MZ")
    print("MAKER-823 volume-step markout.  frames %d (%s .. %s, %.2f h)  step rows %d  classified two-sided hit/lift %d" % (
        nfr, iso(first), iso(last), (last - first) / 3600, len(rows), len(ev)))
    print("WINDOW: only frames from 2026-12-29 19:00Z carry step rows; ONE UTC day; 10 full 30-minute frames; a cluster = one series.")
    print("Marks: nearest observation to t+h (tol %s s); h=1 is below the 2-minute grid. `nf` = next full frame >= 2 min later." % (
        {h: int(v) for h, v in TOL.items()},))
    print("This script reads no perp (perp-clock rule: pair a quote with the PREVIOUS frame's ref, never the same frame's).")

    print("\n=== SECTION 0: census (rows -> usable) ===")
    grs = sorted({k[0] for k in census})
    print("%-26s %6s %10s %6s %7s %6s %6s %8s %9s" % ("group", "rows", "contracts", "hit", "lift", "inside", "1side", "confirm%", "spr>=2%"))
    for g in grs:
        e = [r for r in ev if r["grp"] == g]
        hl = census[(g, "hit")] + census[(g, "lift")]
        print("%-26s %6d %10.0f %6d %7d %6d %6d %7.0f%% %8.0f%%" % (
            g, census[(g, "rows")], census[(g, "contracts")], census[(g, "hit")], census[(g, "lift")],
            census[(g, "inside")], census[(g, "one-sided pre")],
            100.0 * census[(g, "confirmed")] / hl if hl else 0, 100.0 * sum(1 for r in e if r["spr"] >= 2) / len(e) if e else 0))
    print("coverage of a mark among classified steps:", "  ".join(
        "h%d %.0f%%" % (h, 100.0 * sum(1 for r in ev if r["m%d" % h] is not None) / max(1, len(ev))) for h in HOR),
        " nf %.0f%%" % (100.0 * sum(1 for r in ev if r["mnf"] is not None) / max(1, len(ev))))
    dvs = sorted(r["dv"] for r in ev)
    print("step size (contracts) quantiles 10/50/90/99%%: %s ; spread ticks of the pre-book 10/50/90%%: %s" % (
        [round(dvs[int(p * (len(dvs) - 1))], 1) for p in (.1, .5, .9, .99)],
        [sorted(r["spr"] for r in ev)[int(p * (len(ev) - 1))] for p in (.1, .5, .9)]))
    print("maker fee applies in %d of %d classified steps (series: %s)" % (
        sum(1 for r in ev if r["applies"]), len(ev), sorted({r["series"] for r in ev if r["applies"]})))

    print("\n=== SECTION 0b: how the mid moves after a print (descriptive, rows; cents; + = further in the aggressor's direction) ===")
    print("move = mark mid - mid BEFORE the trade (includes the print's own impact); drift = mark mid - mid AFTER the trade (what a quote placed on seeing the print faces).")
    print("Marks exist only where something was recorded later (see coverage), so h2..h30 are SELECTED; nf is not.")

    def mv(rs, key):
        a = [(-r["sgn"] * (r[key][0] - r["mid_pre"]) * 100, -r["sgn"] * (r[key][0] - r["mid_post"]) * 100) for r in rs
             if r[key] is not None and r["mid_post"] is not None]
        if not a:
            return "   n 0"
        return "n %4d move %+6.2f drift %+6.2f" % (len(a), sum(x for x, _ in a) / len(a), sum(y for _, y in a) / len(a))
    print("%-22s %-5s | %s" % ("series (>=25 rows)", "side", " | ".join("%-5s %-30s" % (k, "") for k in ("h2", "h5", "h15", "h30", "nf"))))
    for s_ in sorted({r["series"] for r in ev if sum(1 for q in ev if q["series"] == r["series"]) >= 25}):
        for sd in ("hit", "lift"):
            rs = [r for r in ev if r["series"] == s_ and r["side"] == sd]
            print("%-22s %-5s | %s" % (s_, sd, " | ".join("%-36s" % mv(rs, k) for k in ("m2", "m5", "m15", "m30", "mnf"))))
    print("by step size, all classified steps (zero-fee and fee series), sides pooled by direction:")
    for zl, c, d in (("<=10", 0, 10), ("11-100", 11, 100), (">100", 101, 10 ** 9)):
        rs = [r for r in ev if c <= round(r["dv"]) <= d]
        print("%-22s %-5s | %s" % ("size " + zl, "both", " | ".join("%-36s" % mv(rs, k) for k in ("m2", "m5", "m15", "m30", "mnf"))))

    free = [r for r in ev if not r["applies"]]
    print("\n=== SECTION 1: PRE-DECLARED PRIMARY CELL P1 (zero-fee AAA/diesel national ladders, pre-spread >= 3 ticks, improved quote) ===")
    p1 = [r for r in free if r["grp"] == "AAA/diesel national D,W" and r["spr"] >= 3]
    for key in ("m5", "m2", "m15", "m30", "mnf"):
        LOOKS[0] -= 0
        print(cell(p1, key, "imp", "P1 both sides pooled"))
    for sd in ("hit", "lift"):
        print(cell([r for r in p1 if r["side"] == sd], "m5", "imp", "P1 side=%s (%s)" % (sd, "bid fills" if sd == "hit" else "ask fills")))
    print(cell([r for r in p1 if r["conf"]], "m5", "imp", "P1 confirmed steps only"))
    for s in ("KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW"):
        print(cell([r for r in p1 if r["series"] == s], "m5", "imp", "P1 series %s" % s))
    us = units(p1, "m5", "imp")
    ts = tstat(us)
    both = [tstat(units([r for r in p1 if r["side"] == sd], "m5", "imp")) for sd in ("hit", "lift")]
    ok = (len(us) >= 30 and ts and ts[2] >= 4 and ts[1] == ts[1] and ts[1] >= 2 and ts[0] >= 0.5
          and all(b and b[0] >= 0 for b in both))
    print("P1 VERDICT (rule: units>=30, clusters>=4, t>=2, net>=+0.50c, both sides >= 0): units %d, clusters %s, net %s, t %s -> %s" % (
        len(us), ts[2] if ts else None, ("%+.2f" % ts[0]) if ts else None, ("%+.2f" % ts[1]) if ts and ts[1] == ts[1] else "n/a",
        "LEAD (not a seat)" if ok else "NOT A LEAD"))

    print("\n=== SECTION 2: every series x side, improved quote, all spreads >= 2 ticks (exploratory) ===")
    for g in grs:
        for s in sorted({r["series"] for r in ev if r["grp"] == g}):
            rs = [r for r in ev if r["series"] == s]
            if len(rs) < 25:
                continue
            for sd in ("hit", "lift"):
                sub = [r for r in rs if r["side"] == sd]
                for key in ("m5", "mnf"):
                    print(cell(sub, key, "imp", "%s %s" % (s, sd)))

    print("\n=== SECTION 3: groups x horizon, improved quote, the two sides pooled; fee as charged ===")
    for g in grs:
        for key in ("m2", "m5", "m15", "m30", "mnf"):
            print(cell([r for r in ev if r["grp"] == g], key, "imp", g))

    print("\n=== SECTION 4: zero-fee pool by pre-spread x step size (improved quote, mark m5 and nf; exploratory) ===")
    sp = [("2", 2, 2), ("3", 3, 3), ("4-6", 4, 6), ("7+", 7, 10 ** 6)]
    sz = [("<=2", 0, 2), ("3-10", 3, 10), ("11-50", 11, 50), (">50", 51, 10 ** 9)]
    for sl, a, b in sp:
        for zl, c, d in sz:
            sub = [r for r in free if a <= r["spr"] <= b and c <= round(r["dv"]) <= d]
            for key in ("m5", "mnf"):
                print(cell(sub, key, "imp", "spread %s x size %s" % (sl, zl)))

    print("\n=== SECTION 5: touch depth on the quoted side (ex-ante) x spread, zero-fee pool, improved quote ===")
    for dl, c, d in (("touch<=10", 0, 10), ("touch 11-100", 10.01, 100), ("touch>100", 100.01, 1e12)):
        for sl, a, b in (("spr 2-3", 2, 3), ("spr 4+", 4, 10 ** 6)):
            sub = [r for r in free if c <= r["queue"] <= d and a <= r["spr"] <= b]
            for key in ("m5", "mnf"):
                print(cell(sub, key, "imp", "%s x %s" % (dl, sl)))

    print("\n=== SECTION 6: JOIN the touch (filled only when the step exceeds the queue ahead), zero-fee pool ===")
    for g in grs:
        for key in ("m5", "mnf"):
            print(cell([r for r in free if r["grp"] == g], key, "join", "join " + g))
    print(cell(free, "m5", "join", "join all zero-fee"))
    print(cell(free, "mnf", "join", "join all zero-fee"))

    print("\n=== SECTION 7: the same pool if the maker fee were charged on every series (fee_if), improved quote, m5 ===")
    us = units(free, "m5", "imp")
    if us:
        fi = sum(mfee(r["px_imp"], 1.0, True) for r in free if mark(r, "m5", "imp")) / max(1, sum(1 for r in free if mark(r, "m5", "imp")))
        print("mean maker fee if charged: %.2f c per contract (10-lot, ceil to the cent); zero-fee net %+.2f c -> %+.2f c" % (
            fi, tstat(us)[0], tstat(us)[0] - fi))


    print("\n=== SECTION 9: P2 (post-hoc lead): zero-fee, quoted-side touch > 100 contracts, pre-spread >= 4 ticks, improved quote ===")
    p2 = lambda r: (not r["applies"]) and r["queue"] > 100 and r["spr"] >= 4
    P2 = [r for r in ev if p2(r)]
    for key in ("m2", "m5", "m15", "m30", "mnf"):
        print(cell(P2, key, "imp", "P2 both sides", looks=False))
    for sd in ("hit", "lift"):
        print(cell([r for r in P2 if r["side"] == sd], "mnf", "imp", "P2 side=%s" % sd, looks=False))
    print(cell([r for r in P2 if r["conf"]], "mnf", "imp", "P2 confirmed steps only", looks=False))
    for g in sorted({r["grp"] for r in P2}):
        print(cell([r for r in P2 if r["grp"] == g], "mnf", "imp", "P2 " + g, looks=False))
    for hr in sorted({r["hr"] for r in P2}):
        print(cell([r for r in P2 if r["hr"] == hr], "mnf", "imp", "P2 hour %s" % iso(hr * 3600), looks=False))
    big = collections.Counter(r["series"] for r in P2).most_common(1)
    if big:
        print(cell([r for r in P2 if r["series"] != big[0][0]], "mnf", "imp", "P2 without %s" % big[0][0], looks=False))
    # contract-weighted dollars at the fund's lot of 10 (a quote of 10 contracts is filled by min(10, step))
    tot = n_c = 0.0
    for r in P2:
        v = mark(r, "mnf", "imp")
        if v is not None:
            q = min(10.0, r["dv"])
            tot += q * (v[0] - v[3]) / 100.0
            n_c += q
    print("P2 at a 10-lot: %d contracts filled over %.1f h at the nf mark, net $%.2f (%.2f c a contract, contract-weighted); a day of 24 h would be ~$%.2f if the evening were typical (it is not: US evening only)" % (
        n_c, (last - first) / 3600.0, tot, 100.0 * tot / n_c if n_c else float("nan"), tot * 24.0 / ((last - first) / 3600.0)))

    # selection test: how often does the best cell of the same family beat P2's mean by luck?
    import random
    fam = []
    for sl, a, b in sp:
        for zl, c, d in sz:
            fam.append(("spread %s x size %s" % (sl, zl), (lambda a, b, c, d: lambda r: (not r["applies"]) and a <= r["spr"] <= b and c <= round(r["dv"]) <= d)(a, b, c, d)))
    for dl, c, d in (("touch<=10", 0, 10), ("touch 11-100", 10.01, 100), ("touch>100", 100.01, 1e12)):
        for sl, a, b in (("spr 2-3", 2, 3), ("spr 4+", 4, 10 ** 6)):
            fam.append(("%s x %s" % (dl, sl), (lambda a, b, c, d: lambda r: (not r["applies"]) and c <= r["queue"] <= d and a <= r["spr"] <= b)(a, b, c, d)))

    def best(rs, key, minu=20):
        b = (-1e9, None)
        for lab, f in fam:
            us = units([r for r in rs if f(r)], key, "imp")
            if len(us) >= minu:
                m = sum(u[1] - u[4] for u in us) / len(us)
                b = max(b, (m, lab))
        return b
    rng = random.Random(823)
    NP = 150
    for key in ("m5", "mnf"):
        obsb = best(free, key)
        grp = collections.defaultdict(list)
        for i, r in enumerate(free):
            if r[key] is not None:
                grp[(r["series"], r["side"])].append(i)
        ge = 0
        for _ in range(NP):
            new = [dict(r) for r in free]
            for idx in grp.values():
                dl = [free[i][key][0] - free[i]["mid_pre"] for i in idx]
                rng.shuffle(dl)
                for i, d_ in zip(idx, dl):
                    new[i][key] = (new[i]["mid_pre"] + d_, None, None)
            if best(new, key)[0] >= obsb[0]:
                ge += 1
        print("selection test, mark %s: best cell of the %d-cell family (>= 20 units) = %s, mean net %+.2f c; permuting the mid moves within series x side, %d of %d shuffles give a best cell at least that high (p ~ %.2f)" % (
            key, len(fam), obsb[1], obsb[0], ge, NP, (ge + 1.0) / (NP + 1.0)))

    print("\n=== SECTION 8: sample size honesty ===")
    for g in grs:
        e = [r for r in ev if r["grp"] == g and r["spr"] >= 2 and r["m5"] is not None]
        u = {(r["event"], r["side"], r["bucket"]) for r in e}
        cl = {r["clu"] for r in e}
        print("%-26s improvable steps with an m5 mark %4d -> independent units %4d, series-day clusters %2d" % (g, len(e), len(u), len(cl)))
    print("\nlooks = %d cells printed in sections 1-6 (mostly overlapping: the same steps at several marks and cuts)." % LOOKS[0])
    print("Exploratory cells need |t| >= 3 with >= 10 clusters: the window has ONE UTC day, so none can count.")


if __name__ == "__main__":
    main()
