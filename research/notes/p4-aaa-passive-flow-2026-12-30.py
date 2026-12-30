#!/usr/bin/env python3
"""P4 (Retail fuel desk): what a PASSIVE quote JOINING the best bid would have got on the AAA gasoline / diesel ladders.
A MEASUREMENT, no bot, no edge claimed.  Read-only on data/ (engine.panel and engine.fees only; no network, no
account tools, nothing written).  A first look: see the window printed in the first block.

Reproduce from the repo root (about 5 s):
    python3 research/notes/p4-aaa-passive-flow-2026-12-30.py > research/notes/p4-aaa-passive-flow-2026-12-30.out.txt
The default window is PINNED (start 2026-12-29T19:00:00Z, end 2026-12-30T02:46:06Z = the last frame there was when this
was written) so the saved output re-runs byte for byte.  `--end all` reads every frame there is (the sample grows by
one evening a day).  `--selftest` runs only the hand-built checks (they run on every run too).  Section (c) reads
`panel.outcomes` with no date cut: it is the one block that changes by itself once the 12-30 daily ladders settle.

DATA.  `panel.frames(DATA, fine=True, steps=True)`: from 2026-12-29 19:00Z a near-close frame also carries, for every
market OUTSIDE its last 3 h that traded since the tick before, its row with `pv` = [ts, vol, yb, ya, ybs, yas, last] of
the tick BEFORE (about 120 s earlier).  The row is the book AFTER the trades, `pv` the book BEFORE; `vol - pv[1]` is the
contracts, `last` the last price.  ONLY these rows are used (trades inside a market's last 3 h have no such row).

SERIES.  STUDY = KXAAAGASD, KXDIESELD, KXAAAGASW, KXDIESELW, KXAAAGASM (the P4 list in config/fund.json
universe.series_by_pod['P4'] that the frames hold with rows; the others of that list, KXAAAGASMAX/MIN/MINM, KXDIESELMON
and the state ladders, are counted and not studied).  Maker fee: the market's own `fee[2]` flag (0 on all but KXAAAGASM).

THE QUOTE (all of it known at the pv book, nothing after).  An interval is ELIGIBLE when the pv book is two-sided, the
YES mid is 15..85 cents and the spread is at most 2 cents.  A YES bid JOINS the best YES bid B = pv yb (queue ahead
q = pv[4]); a NO bid JOINS the best NO bid N = 100 - pv ya (queue ahead q = pv[5], the YES ask size = the NO bid size).
Fills, on the single print the frames keep per market per tick (`--prints volume` rule of _COMMON):
    YES bid fills iff last <= B (a taker SOLD YES at or through B)    kind = "at" if last == B, "through" if last < B
    NO  bid fills iff last >= pv ya (a taker BOUGHT YES = hit the NO bid) kind = "at" if last == ya, "through" if last > ya
    contracts a joiner can get:  QUEUE rule (primary) = max(0, step - q), the part of the step that exceeds the displayed
    queue ahead;  OPTIMISTIC bound = the whole step (queue ignored).  A quote of unlimited size is assumed (a real
    quote gets min(its size, this)).  The queue is the pv book's, 120 s old when the trade came.
MARKOUT (cents a contract, + = good for the passive side).  Fill price B (YES) or N (NO).  Later mid from the first record
of the same market (any frame) at row ts + h ticks: window [h*120 - 15 s, 2*h*120 s], two-sided only.  h = 0 is the row's own
post-trade book.  h = 1 is "2 minutes later", h = 15 is "about 30 minutes later" ([29.75, 60] min).  YES side: mid_h - B.
NO side: (100 - mid_h) - N.  Half-spread kept = pv mid - B (YES), (100 - pv mid) - N (NO).  Drift = markout minus
half-spread = the move of the mid after the fill, against the pv mid.  The clock starts at the ROW ts (the end of the
interval); the trade was on average 60 s earlier.
SETTLEMENT P&L: panel.outcomes yes payout; YES fill: 100*res - B - maker fee; NO fill: 100*(1-res) - N - maker fee.
PAIR (d): within one market, a YES fill and a NO fill no more than 1800 s apart, matched first in first out in contracts;
pair P&L per contract = 100 - B - N - fees of both legs (known at the second fill, no outcome needed).  Unmatched
contracts are the naked remainder.
PULL RULE (e): signal at the instant the quote is joined (pv ts T0): the perp (KXRBOBFUTURE for KXAAAGAS*, KXDIESELFUTURE
for KXDIESEL*) `ref` of the frame BEFORE the frame of the pv book, against the `ref` of the last frame at least 600 s
before THAT frame; pull = |move| > 10 bps.  (Perp clock caveat of _COMMON: the PREVIOUS frame's value, never the same
frame's.)  Robustness: the same with the perp book mid (bid+ask)/2.
STATISTICS.  The unit is the CLOSE DAY (UTC date of the market's close).  Means are weighted by the contracts of the fill
(the queue rule's contracts, or the whole step for the optimistic bound); the SE is the cluster-robust one over close days,
sqrt(G/(G-1) * sum_g (sum_{i in g} w_i (x_i - mu))^2) / sum w, and t = mu/SE.  An SE and a t are PRINTED only with G >= 5 close
days (with 2 to 4 clusters the formula returns numbers such as t = -1900 that mean nothing; the code is selftested on G = 2).
Every cell shows its close days; fewer than 20 = LEAD.  A step under 1 contract is not a fill (counted).  Supplementary: the same SE clustered by event (series x close day).
Nothing here was tuned: the thresholds above were fixed before the first number was computed.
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
STUDY = ("KXAAAGASD", "KXDIESELD", "KXAAAGASW", "KXDIESELW", "KXAAAGASM")
PERP_OF = {"KXAAAGAS": "P:KXRBOBFUTURE", "KXDIESEL": "P:KXDIESELFUTURE"}
DEFAULT_START = "2026-12-29T19:00:00Z"
DEFAULT_END = "2026-12-30T02:46:06Z"
PERP_LOOKBACK_S = 1800.0           # read perps this long before the start, for the 10-minute baseline
MID_LO, MID_HI, MAX_SPREAD = 15.0, 85.0, 2
TICK = 120.0
SLACK = 15.0
HS = (0, 1, 15)                    # markout horizons in ticks
HLAB = {0: "post-trade", 1: "+2 min", 15: "+~30 min"}
PAIR_S = 1800.0
PULL_S = 600.0
PULL_BPS = 10.0
LEAD_DAYS = 20
MIN_G_SE = 5                       # a cluster SE and t are printed only with at least this many close days
MIN_FILL = 1.0                     # a step under one contract is not a fill (fractional-lot noise)


# ------------------------------------------------------------------------------------------------ helpers
def hms(ts):
    return time.strftime("%m-%d %H:%M:%S", time.gmtime(ts))


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def parse_time(s):
    if s is None or s == "all":
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"):
        try:
            return float(calendar.timegm(time.strptime(s.strip(), fmt)))
        except ValueError:
            continue
    raise SystemExit(f"cannot parse time {s!r}")


def cents(x):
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
    if b is None or a is None or a <= b:
        return None
    return (b + a) / 2.0


def fl(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def maker_fee_c(px, mult, applies):
    """cents per contract of the maker fee on a 100-lot at px cents (0 unless the market's maker flag is set)"""
    return fees.kalshi_fee(px / 100.0, 100, mult, maker=True, maker_applies=bool(applies))


def successor(ts_list, books, t, h):
    """first record of one market with ts in [t + h*TICK - SLACK, t + 2*h*TICK], strictly after t, two-sided -> (ts, mid)"""
    lo, hi = t + h * TICK - SLACK, t + 2.0 * h * TICK
    i = bisect.bisect_left(ts_list, lo)
    while i < len(ts_list) and ts_list[i] <= t:
        i += 1
    if i >= len(ts_list) or ts_list[i] > hi:
        return None
    m = mid_of(*books[i])
    return (ts_list[i], m) if m is not None else None


def perp_signal(ts_list, vals, pv_ts):
    """10-minute move of a perp value read from the frame BEFORE the frame of the pv book.  ts_list sorted frame times,
    vals parallel (float or None).  -> (move, status) ; move None when it cannot be formed."""
    i0 = bisect.bisect_right(ts_list, pv_ts + 0.5) - 1       # the frame of the pv book
    p = i0 - 1                                                # the PREVIOUS frame
    if p < 0:
        return None, "no previous frame"
    j = bisect.bisect_right(ts_list, ts_list[p] - PULL_S) - 1
    if j < 0:
        return None, "no 10-min baseline"
    v1, v0 = vals[p], vals[j]
    if v1 is None or v0 is None or v0 <= 0:
        return None, "no value"
    return v1 / v0 - 1.0, "ok"


def fills_of(iv):
    """-> dict(side 'Y'/'N', price, q, kind, opt, que) or None.  iv: yb0, ya0 (cents), last, contracts, ybs, yas"""
    yb0, ya0, last, step = iv["yb0"], iv["ya0"], iv["last"], iv["contracts"]
    if last <= yb0:
        side, price, q = "Y", yb0, iv["ybs"]
        kind = "at" if last == yb0 else "through"
    elif last >= ya0:
        side, price, q = "N", 100 - ya0, iv["yas"]
        kind = "at" if last == ya0 else "through"
    else:
        return None
    que = None if q is None else max(0.0, step - q)
    return {"side": side, "price": price, "q": q, "kind": kind, "opt": step, "que": que}


# ------------------------------------------------------------------------------------------------ statistics
def cstat(rows, x, w, cl="cday", min_g=None):
    """cluster-robust weighted mean.  -> dict(n, W, G, mu, se, t)"""
    rr = [r for r in rows if x(r) is not None and w(r) > 0]
    W = sum(w(r) for r in rr)
    out = {"n": len(rr), "W": W, "G": len({r[cl] for r in rr}), "mu": None, "se": None, "t": None}
    if not rr or W <= 0:
        return out
    mu = sum(w(r) * x(r) for r in rr) / W
    out["mu"] = mu
    G = out["G"]
    if G >= (MIN_G_SE if min_g is None else min_g) and G >= 2:
        by = collections.defaultdict(float)
        for r in rr:
            by[r[cl]] += w(r) * (x(r) - mu)
        se = math.sqrt(G / (G - 1.0) * sum(u * u for u in by.values())) / W
        out["se"] = se
        out["t"] = mu / se if se > 0 else None
    return out


def fmt(s, unit="c"):
    if s["mu"] is None:
        return "n/a"
    se = f"{s['se']:.2f}" if s["se"] is not None else "n/a"
    t = f"{s['t']:+.1f}" if s["t"] is not None else "n/a"
    return f"{s['mu']:+.2f}{unit} se {se} t {t}"


def lead(days):
    return "LEAD" if days < LEAD_DAYS else "ok"


# ------------------------------------------------------------------------------------------------ load
def load(start, end):
    """-> ivs (eligible trade intervals), hist, perps, info"""
    raw_hist = collections.defaultdict(list)
    perp_t = collections.defaultdict(dict)         # ticker -> {frame ts: (ref, mid, stale)}
    info = collections.Counter()
    ivs = []
    first_pv = last_ts = None
    other = collections.Counter()
    fee_seen = collections.Counter()
    by_series = collections.Counter()
    excl = collections.defaultdict(collections.Counter)
    read_from = (start - PERP_LOOKBACK_S) if start is not None else None
    for fr in panel.frames(str(DATA), start=read_from, end=end, fine=True, steps=True):
        if not fr.get("ok", True):
            continue
        ts = fr["ts"]
        last_ts = ts if last_ts is None or ts > last_ts else last_ts
        for k in PERP_OF.values():
            p = (fr.get("perps") or {}).get(k)
            if p:
                b, a = fl(p.get("bid")), fl(p.get("ask"))
                mid = (b + a) / 2.0 if (b and a) else None
                perp_t[k][ts] = (fl(p.get("ref")), mid, bool(p.get("stale_ref")), fl(p.get("ref_ts")))
        for m in fr.get("markets") or []:
            s = m.get("series") or ""
            if s not in STUDY:
                if "pv" in m and (s.startswith("KXAAAGAS") or s.startswith("KXDIESEL")) and (start is None or ts >= start):
                    other[s] += 1
                continue
            raw_hist[m["id"]].append((ts, bid_c(m.get("yb")), ask_c(m.get("ya"))))
            pv = m.get("pv")
            if not pv or (start is not None and ts < start):
                continue
            info["pv rows, study series"] += 1
            by_series[s] += 1
            first_pv = ts if first_pv is None else first_pv
            fee = m.get("fee") or ["k", 1.0, 0]
            fee_seen[(s, fee[2] if len(fee) > 2 else 0)] += 1
            vol, last = fl(m.get("vol")), cents(m.get("last"))
            pvol = fl(pv[1])
            if vol is None or pvol is None or vol - pvol <= 0:
                info["dropped: step <= 0 or missing"] += 1
                continue
            if last is None or last <= 0 or last >= 100:
                info["dropped: no last price"] += 1
                continue
            yb0, ya0 = bid_c(pv[2]), ask_c(pv[3])
            mid0 = mid_of(yb0, ya0)
            if mid0 is None:
                info["not eligible: pv book not two-sided"] += 1
                excl[s]["one-sided"] += 1
                continue
            if ya0 - yb0 > MAX_SPREAD:
                info["not eligible: pv spread > 2c"] += 1
                excl[s]["spread>2c"] += 1
                continue
            if not (MID_LO <= mid0 <= MID_HI):
                info["not eligible: pv mid outside 15-85"] += 1
                excl[s]["mid outside 15-85"] += 1
                continue
            hrs = (float(m["close"]) - ts) / 3600.0
            if hrs < 3.0:
                info["eligible rows inside the last 3 h (kept)"] += 1
            strike = m["id"].split("-")[-1]
            ivs.append({
                "id": m["id"], "event": m["event"], "series": s, "strike": strike, "close": float(m["close"]),
                "cday": day_of(float(m["close"])), "ts": ts, "pv_ts": fl(pv[0]), "contracts": vol - pvol,
                "yb0": yb0, "ya0": ya0, "mid0": mid0, "ybs": fl(pv[4]), "yas": fl(pv[5]), "last": last,
                "yb1": bid_c(m.get("yb")), "ya1": ask_c(m.get("ya")),
                "mult": fee[1] if len(fee) > 1 and fee[1] is not None else 1.0,
                "maker": int(fee[2]) if len(fee) > 2 else 0,
                "fuel": "gasoline" if s.startswith("KXAAAGAS") else "diesel"})
            info["eligible intervals"] += 1
    hist = {}
    for k, rows in raw_hist.items():
        rows.sort(key=lambda r: r[0])
        hist[k] = ([r[0] for r in rows], [(r[1], r[2]) for r in rows])
    perps = {}
    for k, d in perp_t.items():
        tl = sorted(d)
        perps[k] = (tl, [d[t][0] for t in tl], [d[t][1] for t in tl], [d[t][2] for t in tl], [d[t][3] for t in tl])
    return ivs, hist, perps, {"counts": info, "first_pv": first_pv, "last_ts": last_ts, "other": other, "fee_seen": fee_seen,
                                                         "by_series": by_series, "excl": excl}


def build(ivs, hist, perps):
    """add fills, markouts and the pull signal to each interval; -> list of fill records (one per interval with a fill)"""
    out = []
    for iv in ivs:
        f = fills_of(iv)
        if f is None:
            continue
        if iv["contracts"] < MIN_FILL:
            continue
        r = dict(iv)
        r.update(f)
        ts_l, bk = hist[iv["id"]]
        mids = {0: mid_of(iv["yb1"], iv["ya1"])}
        for h in HS[1:]:
            sc = successor(ts_l, bk, iv["ts"], h)
            mids[h] = sc[1] if sc else None
        r["hs"] = (iv["mid0"] - f["price"]) if f["side"] == "Y" else ((100 - iv["mid0"]) - f["price"])
        r["mo"] = {}
        for h, m in mids.items():
            r["mo"][h] = None if m is None else (m - f["price"] if f["side"] == "Y" else (100 - m) - f["price"])
        r["drift"] = {h: (None if r["mo"][h] is None else r["mo"][h] - r["hs"]) for h in mids}
        pk = PERP_OF["KXAAAGAS" if iv["series"].startswith("KXAAAGAS") else "KXDIESEL"]
        if pk in perps:
            tl, refs, mds, stale, rts = perps[pk]
            mv, st = perp_signal(tl, refs, iv["pv_ts"])
            mv2, _ = perp_signal(tl, mds, iv["pv_ts"])
        else:
            mv, st, mv2 = None, "no perp", None
        r["mv"], r["mv2"], r["pst"] = mv, mv2, st
        r["pull"] = None if mv is None else abs(mv) * 1e4 > PULL_BPS
        r["pull2"] = None if mv2 is None else abs(mv2) * 1e4 > PULL_BPS
        out.append(r)
    return out


def last_book(hist, mid_id, end_ts):
    ts_l, bk = hist[mid_id]
    i = bisect.bisect_right(ts_l, end_ts) - 1
    return (ts_l[i], bk[i]) if i >= 0 else None


# ------------------------------------------------------------------------------------------------ pairs
def pair_up(fills, qty):
    """FIFO match of YES and NO fills of ONE market within PAIR_S.  fills: records sorted by ts; qty(r) contracts.
    -> [(contracts, yes rec, no rec)]"""
    inv = {"Y": collections.deque(), "N": collections.deque()}     # [rec, left]
    pairs = []
    for r in fills:
        a = qty(r)
        if a <= 0:
            continue
        opp = inv["N" if r["side"] == "Y" else "Y"]
        while opp and r["ts"] - opp[0][0]["ts"] > PAIR_S:
            opp.popleft()
        while a > 1e-9 and opp:
            o = opp[0]
            m = min(a, o[1])
            yes, no = (r, o[0]) if r["side"] == "Y" else (o[0], r)
            pairs.append((m, yes, no))
            a -= m
            o[1] -= m
            if o[1] <= 1e-9:
                opp.popleft()
        if a > 1e-9:
            inv[r["side"]].append([r, a])
    return pairs


# ------------------------------------------------------------------------------------------------ selftest
def selftest():
    assert mid_of(48, 52) == 50.0 and mid_of(48, 48) is None
    iv = {"yb0": 40, "ya0": 42, "last": 40, "contracts": 100.0, "ybs": 30.0, "yas": 10.0}
    f = fills_of(iv)
    assert f["side"] == "Y" and f["price"] == 40 and f["kind"] == "at" and f["que"] == 70.0 and f["opt"] == 100.0
    f = fills_of(dict(iv, last=39))
    assert f["side"] == "Y" and f["kind"] == "through"
    f = fills_of(dict(iv, last=42))
    assert f["side"] == "N" and f["price"] == 58 and f["kind"] == "at" and f["que"] == 90.0
    assert fills_of(dict(iv, last=41)) is None                       # inside a 2c spread: no fill
    assert fills_of(dict(iv, last=43))["kind"] == "through"
    assert fills_of(dict(iv, contracts=5.0))["que"] == 0.0           # step smaller than the queue: nothing for a joiner
    # successor windows
    ts = [0.0, 100.0, 120.0, 130.0, 700.0, 1900.0, 2000.0]
    bk = [(40, 50), (40, 50), (41, 51), (None, 51), (45, 55), (47, 57), (48, 58)]
    assert successor(ts, bk, 0.0, 1) == (120.0, 46.0)
    assert successor(ts, bk, 120.0, 1) is None
    assert successor(ts, bk, 0.0, 15) == (1900.0, 52.0)
    # perp signal: frames every 120 s; pv book is frame 15 -> PREVIOUS frame 14 -> baseline frame 9 (ts <= 1680 - 600 = 1080)
    tl = [i * 120.0 for i in range(20)]
    vv = [100.0] * 10 + [100.0 + 0.1 * (i - 9) for i in range(10, 20)]
    mv, st = perp_signal(tl, vv, tl[15])
    assert st == "ok" and abs(mv - (vv[14] / vv[9] - 1)) < 1e-12, (mv, st)
    assert perp_signal(tl, vv, tl[1]) == (None, "no 10-min baseline")
    assert perp_signal(tl, vv, tl[0]) == (None, "no previous frame")
    # cluster stat: day a x=1 (2 obs), day b x=3 (2 obs), weights 1: mu 2, se = sqrt(2*(4+4))/4
    rows = [{"cday": "a", "x": 1.0, "w": 1.0}] * 2 + [{"cday": "b", "x": 3.0, "w": 1.0}] * 2
    s = cstat(rows, lambda r: r["x"], lambda r: r["w"], min_g=2)
    assert abs(s["mu"] - 2.0) < 1e-12 and s["G"] == 2
    assert abs(s["se"] - math.sqrt(2.0 * (4 + 4)) / 4.0) < 1e-12, s
    assert cstat(rows[:2], lambda r: r["x"], lambda r: r["w"], min_g=2)["se"] is None          # one day: no SE
    assert cstat(rows, lambda r: r["x"], lambda r: r["w"])["se"] is None                   # 2 days < MIN_G_SE: none printed

    # pairs (FIFO, 1800 s): YES 10@40 t0; NO 4@58 t60; YES 3@41 t100; NO 10@57 t1000
    def R(side, t, price):
        return {"side": side, "ts": t, "price": price}
    ry1, rn1, ry2, rn2 = R("Y", 0, 40), R("N", 60, 58), R("Y", 100, 41), R("N", 1000, 57)
    q = {id(ry1): 10.0, id(rn1): 4.0, id(ry2): 3.0, id(rn2): 10.0}
    pr = pair_up([ry1, rn1, ry2, rn2], lambda r: q[id(r)])
    assert [(m, y["price"], n["price"]) for m, y, n in pr] == [(4.0, 40, 58), (6.0, 40, 57), (3.0, 41, 57)], pr
    # the same with the last NO 2000 s late: no pair with it
    rn3 = R("N", 2000, 57)
    q[id(rn3)] = 10.0
    pr = pair_up([ry1, rn1, ry2, rn3], lambda r: q[id(r)])
    assert [(m, y["price"], n["price"]) for m, y, n in pr] == [(4.0, 40, 58)], pr
    print("selftest ok")


# ------------------------------------------------------------------------------------------------ report
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--start", default=DEFAULT_START)
    ap.add_argument("--end", default=DEFAULT_END, help="'all' = every frame there is")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    selftest()
    if a.selftest:
        return
    start, end = parse_time(a.start), parse_time(a.end)
    ivs, hist, perps, info = load(start, end)
    fills = build(ivs, hist, perps)
    last_ts, first_pv = info["last_ts"], info["first_pv"]
    qw = lambda r: (r["que"] if (r["que"] or 0.0) >= MIN_FILL else 0.0)      # contracts a joiner gets, queue rule
    ow = lambda r: r["opt"]                                                   # whole step, queue ignored
    print("P4 passive JOIN-the-best-bid on the AAA gasoline / diesel ladders: fills, markout, settlement, pairs, pull rule")
    print("MEASUREMENT ONLY (paper fund; no bot, no order, no account call).  A FIRST LOOK on a very short window.")
    print(f"window {hms(start)}Z .. {hms(end) + 'Z' if end else 'all frames'}; last frame used {hms(last_ts)}Z; tick {TICK:.0f} s")
    print(f"eligible: pv book two-sided, YES mid {MID_LO:.0f}-{MID_HI:.0f}c, spread <= {MAX_SPREAD}c; study series {', '.join(STUDY)}")
    print("quote model: queue rule = max(0, step - displayed queue ahead); optimistic bound = whole step (queue ignored)")

    # ------------------------------------------------------------------ 0 sample
    print("\n[0] sample")
    for k, v in sorted(info["counts"].items()):
        print(f"  {k:<46} {v:>7}")
    print(f"  {'intervals with a fill (either side, queue ignored)':<46} {len(fills):>7}")
    print(f"  {'(steps under 1 contract, not fills)':<46} {sum(1 for i in ivs if fills_of(i) is not None and i['contracts'] < MIN_FILL):>7}")
    print("  pv rows of the study series by eligibility (rows: all / eligible; a fuel's daily ladder sits outside 15-85c or 2c most of the window):")
    for sname in STUDY:
        print(f"    {sname:<10} eligible {sum(1 for i in ivs if i['series'] == sname):>4}  of {info['by_series'].get(sname, 0):>4} pv rows;  "
              f"excluded: {dict(info['excl'].get(sname, {}))}")
    print("  maker-fee flag (fee[2]) of the pv rows by series: " + ", ".join(
        f"{s}={'CHARGED' if f else 'none'} ({n})" for (s, f), n in sorted(info["fee_seen"].items())))
    print("  not studied (pv rows, other KXAAAGAS*/KXDIESEL* series): " + ", ".join(
        f"{s} {n}" for s, n in info["other"].most_common(6)) + f" ... {len(info['other'])} series, {sum(info['other'].values())} rows")
    rhrs = (last_ts - first_pv) / 3600.0
    days_pv = sorted({day_of(i["ts"]) for i in ivs})
    print(f"  first pv row {hms(first_pv)}Z, last frame {hms(last_ts)}Z: {rhrs:.2f} h of pv coverage, on trading date(s) {days_pv}")
    print("  CLOSE days of the eligible rows: " + "; ".join(
        f"{s}: {sorted({i['cday'] for i in ivs if i['series'] == s})}" for s in STUDY))
    completed = sorted({i["cday"] for i in ivs if i["close"] <= last_ts})
    print(f"  COMPLETED close days (event closed by the last frame): {len(completed)} {completed}")
    for nm in PERP_OF.values():
        tl, refs, mds, stale, rts = perps[nm]
        w = [(t, r) for t, r in zip(tl, refs) if start <= t and r]
        print(f"  perp {nm[2:]}: ref {w[0][1]:.4f} at {hms(w[0][0])}Z -> {w[-1][1]:.4f} at {hms(w[-1][0])}Z "
              f"({(w[-1][1] / w[0][1] - 1) * 1e4:+.0f} bps in the window); frames with stale_ref {sum(1 for t, s in zip(tl, stale) if s and t >= start)}")
        lag = [t - r for t, r in zip(tl, rts) if start <= t and r]
        print(f"    perp clock: frame ts - ref_ts, seconds: min {min(lag):.2f} median {statistics.median(lag):.2f} max {max(lag):.0f} "
              f"(negative = the index is NEWER than the frame; frames where it is newer: {sum(1 for x in lag if x < 0)} of {len(lag)}); the signal uses the PREVIOUS frame anyway")
    print(f"  intervals with an unknown queue (pv size missing): {sum(1 for r in fills if r['q'] is None)}")

    # ------------------------------------------------------------------ (a) fills
    print("\n[(a)] FILLS: contracts a quote joining the best bid would have got (per side, by series, close day, rung)")
    print("  elig = eligible intervals of the cell (both sides); step ct = contracts of those steps; int fill = intervals whose print was at/through the")
    print("  joined price; opt ct = contracts of those steps (optimistic bound); int>=1 = intervals where the step exceeded the queue by at least 1 contract (a 1-lot join fills);")
    print("  queue ct = sum of max(0, step - queue ahead), split into prints AT the joined price and prints THROUGH it")

    def fill_hdr():
        print(f"  {'':<26} {'elig':>5} {'step ct':>9} | {'int fill':>8} {'opt ct':>9} | {'int>=1':>6} {'queue ct':>9} "
              f"{'(at)':>8} {'(thru)':>8} | {'close days':>10}")

    def fill_block(rows_all, rows_fill, cells):
        for lab, side in cells:
            ra = rows_all
            rf = [r for r in rows_fill if side is None or r["side"] == side]
            if not ra:
                continue
            qq = [r for r in rf if r["que"] is not None]
            p = [r for r in qq if r["que"] >= MIN_FILL]
            days = len({r["cday"] for r in ra})
            print(f"  {lab:<26} {len(ra):>5} {sum(r['contracts'] for r in ra):>9.0f} | {len(rf):>8} {sum(r['opt'] for r in rf):>9.0f} | "
                  f"{len(p):>6} {sum(qw(r) for r in qq):>9.0f} {sum(qw(r) for r in qq if r['kind'] == 'at'):>8.0f} "
                  f"{sum(qw(r) for r in qq if r['kind'] == 'through'):>8.0f} | {days:>6} {lead(days)}")

    SIDES = lambda lab: [(lab, None), ("  YES bid (taker sold)", "Y"), ("  NO bid (taker bought)", "N")]
    print("\n  all study series:")
    fill_hdr()
    fill_block(ivs, fills, SIDES("all"))
    print("\n  by series:")
    fill_hdr()
    for s in STUDY:
        fill_block([i for i in ivs if i["series"] == s], [r for r in fills if r["series"] == s], SIDES(s))
    print("\n  by fuel:")
    fill_hdr()
    for fu in ("gasoline", "diesel"):
        fill_block([i for i in ivs if i["fuel"] == fu], [r for r in fills if r["fuel"] == fu], SIDES(fu))
    cd_keys = sorted({(i["cday"], i["series"]) for i in ivs})
    print("\n  by close day x series (an event; the close day is the independent unit):")
    fill_hdr()
    for cd, s in cd_keys:
        fill_block([i for i in ivs if i["cday"] == cd and i["series"] == s],
                   [r for r in fills if r["cday"] == cd and r["series"] == s], SIDES(f"{cd} {s}"))
    print("\n  by close day (pooled):")
    fill_hdr()
    for cd in sorted({i["cday"] for i in ivs}):
        fill_block([i for i in ivs if i["cday"] == cd], [r for r in fills if r["cday"] == cd], SIDES(cd))
    print("\n  by rung (series, strike): eligible rows, step contracts, then optimistic and queue-rule contracts per side, the mean pv mid and the median queue ahead:")
    for s in STUDY:
        rungs = sorted({i["strike"] for i in ivs if i["series"] == s})
        for k in rungs:
            ra = [i for i in ivs if i["series"] == s and i["strike"] == k]
            rf = [r for r in fills if r["series"] == s and r["strike"] == k]
            qy = [r for r in rf if r["side"] == "Y" and r["que"] is not None]
            qn = [r for r in rf if r["side"] == "N" and r["que"] is not None]
            medy = statistics.median([r["q"] for r in rf if r["side"] == "Y" and r["q"] is not None] or [float("nan")])
            medn = statistics.median([r["q"] for r in rf if r["side"] == "N" and r["q"] is not None] or [float("nan")])
            print(f"  {s:<10} {k:<8} elig {len(ra):>3} step {sum(r['contracts'] for r in ra):>7.0f} | opt YES {sum(r['opt'] for r in rf if r['side'] == 'Y'):>7.0f} "
                  f"NO {sum(r['opt'] for r in rf if r['side'] == 'N'):>7.0f} | queue YES {sum(qw(r) for r in qy):>7.0f} NO {sum(qw(r) for r in qn):>7.0f} "
                  f"| mid0 {statistics.mean(i['mid0'] for i in ra):>5.1f}c  q-ahead med YES {medy:>7.0f} NO {medn:>7.0f}")
    print("\n  by YES mid band of the pv book:")
    fill_hdr()
    for lo in range(15, 85, 10):
        hi = lo + 10
        inb = lambda r, lo=lo, hi=hi: lo <= r["mid0"] < hi or (hi == 85 and r["mid0"] == 85)
        fill_block([i for i in ivs if inb(i)], [r for r in fills if inb(r)], SIDES(f"mid {lo}-{hi}"))

    qf = sorted([r for r in fills if qw(r) > 0], key=lambda r: r["ts"])
    print(f"\n  CONCENTRATION of the queue-rule contracts: {len(qf)} fills, {sum(qw(r) for r in qf):.0f} contracts; the biggest fill is "
          f"{100 * max(qw(r) for r in qf) / sum(qw(r) for r in qf):.0f}% of them, the top 3 {100 * sum(sorted((qw(r) for r in qf), reverse=True)[:3]) / sum(qw(r) for r in qf):.0f}%; "
          f"effective number of fills (1/HHI) {1.0 / sum((qw(r) / sum(qw(x) for x in qf)) ** 2 for r in qf):.1f}; "
          f"{sum(1 for r in qf if r['kind'] == 'through')} of {len(qf)} are prints THROUGH the joined price")
    print("  EVERY queue-rule fill (ts of the row; px = joined price B or N; q = queue ahead; step = vol - pv vol; last = print; post = book after as yb/ya;")
    print("  mo = markout vs fill price post-trade / +2 min / +~30 min; mv = perp 10-min move in bps (ref, previous frame))")
    print(f"  {'ts':<15} {'series':<10} {'rung':<7} {'sd':<2} {'px':>3} {'q':>7} {'step':>7} {'que':>7} {'last':>4} {'pv bk':>7} {'post':>7} {'hs':>4} | {'mo0':>6} {'mo+2':>6} {'mo+30':>6} | {'mv':>6}")
    for r in qf:
        f_ = lambda v: "   n/a" if v is None else f"{v:+6.1f}"
        print(f"  {hms(r['ts']):<15} {r['series']:<10} {r['strike']:<7} {r['side']:<2} {r['price']:>3} {r['q']:>7.0f} {r['contracts']:>7.0f} {qw(r):>7.0f} {r['last']:>4} "
              f"{str(r['yb0']) + '/' + str(r['ya0']):>7} {str(r['yb1']) + '/' + str(r['ya1']):>7} {r['hs']:>4.1f} | {f_(r['mo'][0])} {f_(r['mo'][1])} {f_(r['mo'][15])} | "
              f"{(r['mv'] * 1e4 if r['mv'] is not None else float('nan')):>+6.1f}")

    # ------------------------------------------------------------------ (b) markouts
    print("\n[(b)] MARKOUT of the fills against the fill price, cents a contract (+ = the passive side keeps money)")
    print("  half-spr = pv mid - fill price (what the quote keeps if the mid does not move); drift = markout - half-spr (the mid's move after the fill).")
    print("  weights: queue rule = contracts a joiner gets (fills with a positive amount only); optimistic = whole step of every at/through print.")
    print("  cov = fills of the cell with a two-sided later book at that horizon.  The +2 min sample is a SELECTION (a market far from its close is seen")
    print("  again within 2 minutes only if it traded again); the post-trade book and the +30 min book are not.")

    def mo_table(rows, wf, label_rows):
        print(f"  {'':<26} {'fills':>5} {'days':>4} {'contracts':>9} {'half-spr':>9} | " + " | ".join(f"{HLAB[h]:^46}" for h in HS))
        for lab, key in label_rows:
            rr = [r for r in rows if key(r) and wf(r) > 0]
            if not rr:
                print(f"  {lab:<26} {0:>5}")
                continue
            days = len({r["cday"] for r in rr})
            hs = cstat(rr, lambda r: r["hs"], wf)
            cells = []
            for h in HS:
                s = cstat(rr, lambda r, h=h: r["mo"][h], wf)
                d = cstat(rr, lambda r, h=h: r["drift"][h], wf)
                cov = sum(1 for r in rr if r["mo"][h] is not None)
                dm = d["mu"] if d["mu"] is not None else float("nan")
                cells.append(f"{fmt(s):<27} drift {dm:+.2f} cov {cov}/{len(rr)}")
            print(f"  {lab:<26} {len(rr):>5} {days:>4} {sum(wf(r) for r in rr):>9.0f} {hs['mu']:>+8.2f}c | " + " | ".join(f"{c:<46}" for c in cells) + f"  [{lead(days)}]")

    labs = [("both sides", lambda r: True), ("YES bid", lambda r: r["side"] == "Y"), ("NO bid", lambda r: r["side"] == "N")]
    print("\n  QUEUE rule (primary):")
    mo_table(fills, qw, labs)
    print("\n  OPTIMISTIC bound (queue ignored):")
    mo_table(fills, ow, labs)
    print("\n  by series, queue rule:")
    mo_table(fills, qw, [(f"{s} {sd}", (lambda r, s=s, sd=sd: r["series"] == s and (sd == "both" or r["side"] == sd[0].upper())))
                         for s in STUDY for sd in ("both", "YES", "NO")])
    print("\n  by close day x series, queue rule (both sides):")
    mo_table(fills, qw, [(f"{cd} {s}", (lambda r, cd=cd, s=s: r["cday"] == cd and r["series"] == s)) for cd, s in cd_keys])
    print("\n  by fuel, queue rule:")
    mo_table(fills, qw, [(f"{fu} {sd}", (lambda r, fu=fu, sd=sd: r["fuel"] == fu and (sd == "both" or r["side"] == sd[0].upper())))
                         for fu in ("gasoline", "diesel") for sd in ("both", "YES", "NO")])
    print("\n  by kind of print, queue rule (at = last == joined price; through = the price was traded through):")
    mo_table(fills, qw, [("at", lambda r: r["kind"] == "at"), ("through", lambda r: r["kind"] == "through")])
    print("\n  OPTIMISTIC-bound fills split by what the queue rule says (contract-weighted by the WHOLE step): prints that do NOT reach a joiner (step <= queue ahead + 1)")
    print("  against prints that do.  Shows what kind of flow is left out of the primary rule.")
    mo_table(fills, ow, [("queue rule: no fill", lambda r: qw(r) == 0), ("queue rule: fill", lambda r: qw(r) > 0)])
    print("  and by size of the step (optimistic bound; contracts of the step):")
    mo_table(fills, ow, [("step 1-10", lambda r: r["contracts"] < 10), ("step 10-100", lambda r: 10 <= r["contracts"] < 100),
                         ("step 100-1000", lambda r: 100 <= r["contracts"] < 1000), ("step >= 1000", lambda r: r["contracts"] >= 1000)])
    print("\n  supplementary: SE clustered by EVENT (series x close day) instead of close day, queue rule, both sides:")
    for h in HS:
        s = cstat([r for r in fills if qw(r) > 0], lambda r, h=h: r["mo"][h], qw, cl="event")
        print(f"    {HLAB[h]:<11} {fmt(s)}  events {s['G']}")
    print("  the same with an equal weight per fill (queue-rule fills), both sides, close-day clusters:")
    for h in HS:
        s = cstat([r for r in fills if qw(r) > 0], lambda r, h=h: r["mo"][h], lambda r: 1.0)
        print(f"    {HLAB[h]:<11} {fmt(s)}  fills {s['n']}  close days {s['G']}")

    # ------------------------------------------------------------------ (c) settlement
    print("\n[(c)] P&L TO SETTLEMENT of the hypothetical fills (maker fee: the market's own flag, 0 except KXAAAGASM)")
    out = panel.outcomes(str(DATA))
    for tag, wf in (("queue rule", qw), ("optimistic bound", ow)):
        rows = [r for r in fills if wf(r) > 0]
        done = [r for r in rows if r["id"] in out]
        print(f"  {tag}: fills {len(rows)}, of them in a SETTLED market {len(done)}, settled close days {sorted({r['cday'] for r in done})}")
        if done:
            for r in done:
                res = out[r["id"]][0]
                gross = (100.0 * res - r["price"]) if r["side"] == "Y" else (100.0 * (1 - res) - r["price"])
                r["pnl"] = gross - maker_fee_c(r["price"], r["mult"], r["maker"])
            for cd in sorted({r["cday"] for r in done}):
                dd = [r for r in done if r["cday"] == cd]
                W = sum(wf(r) for r in dd)
                print(f"    close day {cd}: {len(dd)} fills, {W:.0f} contracts, P&L {sum(wf(r) * r['pnl'] for r in dd) / 100.0:+.2f} dollars "
                      f"({sum(wf(r) * r['pnl'] for r in dd) / W:+.2f}c a contract)")
            s = cstat(done, lambda r: r["pnl"], wf)
            print(f"    pooled: {fmt(s)}  close days {s['G']} [{lead(s['G'])}]")
    print("  NOT SETTLEMENT (labelled): the same fills marked at the best bid of the LAST recorded book of the market at or before the window end")
    print("  (a long YES at the YES bid, a long NO at 100 - YES ask: the fund's marking rule), minus the maker fee; those books are hours before the close:")
    for tag, wf in (("queue rule", qw), ("optimistic bound", ow)):
        rows = [r for r in fills if wf(r) > 0]
        for r in rows:
            lb = last_book(hist, r["id"], last_ts)
            yb, ya = (lb[1] if lb else (None, None))
            fee = maker_fee_c(r["price"], r["mult"], r["maker"])
            if r["side"] == "Y":
                r["mark"] = None if yb is None else yb - r["price"] - fee
            else:
                r["mark"] = None if ya is None else (100 - ya) - r["price"] - fee
        for sd in ("both", "Y", "N"):
            rr = [r for r in rows if r["mark"] is not None and (sd == "both" or r["side"] == sd)]
            s = cstat(rr, lambda r: r["mark"], wf)
            print(f"    {tag:<17} {('both' if sd == 'both' else ('YES' if sd == 'Y' else 'NO')):<5} fills {s['n']:>4} contracts {s['W']:>8.0f}  mark P&L {fmt(s)}  close days {s['G']} [{lead(s['G'])}]")
        for cd, s_ in cd_keys:
            rr = [r for r in rows if r["mark"] is not None and r["cday"] == cd and r["series"] == s_]
            if rr:
                W = sum(wf(r) for r in rr)
                print(f"      {cd} {s_:<10} {len(rr):>4} fills {W:>8.0f} contracts  mark {sum(wf(r) * r['mark'] for r in rr) / W:+.2f}c a contract = {sum(wf(r) * r['mark'] for r in rr) / 100.0:+.2f} dollars")

    # ------------------------------------------------------------------ (d) pairs
    print("\n[(d)] COMPLETED PAIRS: both sides of the SAME rung filled within 30 minutes (FIFO in contracts)")
    print("  pair P&L per contract = 100 - B - N - maker fees, fixed at the second fill (the outcome does not enter).")
    for tag, wf in (("queue rule", qw), ("optimistic bound", ow)):
        rows = sorted([r for r in fills if wf(r) > 0], key=lambda r: (r["id"], r["ts"]))
        by_m = collections.defaultdict(list)
        for r in rows:
            by_m[r["id"]].append(r)
        pairs = []
        for mk, rs in by_m.items():
            pairs += [(m, y, n, mk) for m, y, n in pair_up(rs, wf)]
        fc = sum(wf(r) for r in rows)
        pc = sum(m for m, _, _, _ in pairs)
        pnl = [(m, 100.0 - y["price"] - n["price"] - maker_fee_c(y["price"], y["mult"], y["maker"]) - maker_fee_c(n["price"], n["mult"], n["maker"]),
                y["cday"], mk, y["series"]) for m, y, n, mk in pairs]
        mk_fill = len(by_m)
        mk_both = len({mk for mk, rs in by_m.items() if {r["side"] for r in rs} == {"Y", "N"}})
        mk_pair = len({p[3] for p in pnl})
        print(f"  {tag}: fills {len(rows)} ({fc:.0f} contracts) on {mk_fill} rungs; rungs with BOTH sides filled at any time {mk_both}; "
              f"rungs with a completed 30-min pair {mk_pair} ({100 * mk_pair / max(1, mk_fill):.0f}% of rungs with a fill)")
        print(f"    paired contracts (a pair = 1 YES + 1 NO contract) {pc:.0f}; pair events {len(pairs)}; the {2 * pc:.0f} leg contracts in pairs are "
              f"{100 * 2 * pc / max(1.0, fc):.1f}% of the {fc:.0f} contracts filled; naked remainder {fc - 2 * pc:.0f} contracts")
        if pairs:
            s = cstat([{"x": p[1], "w": p[0], "cday": p[2]} for p in pnl], lambda r: r["x"], lambda r: r["w"])
            tot = sum(p[0] * p[1] for p in pnl) / 100.0
            neg = sum(p[0] for p in pnl if p[1] < 0)
            print(f"    pair P&L {tot:+.2f} dollars = {fmt(s)} a paired contract; close days {s['G']} [{lead(s['G'])}]; "
                  f"{100 * neg / pc:.0f}% of paired contracts have a negative pair P&L")
            for sname in STUDY:
                pp = [p for p in pnl if p[4] == sname]
                if pp:
                    W = sum(p[0] for p in pp)
                    print(f"      {sname:<10} paired contracts {W:>7.0f}  {sum(p[0] * p[1] for p in pp) / W:+.2f}c a contract = {sum(p[0] * p[1] for p in pp) / 100.0:+.2f} dollars, close days {len({p[2] for p in pp})}")
        first_elig = [r for r in rows if r["ts"] + PAIR_S <= min(r["close"] - 3 * 3600.0, last_ts)]
        e_ids = {id(r) for r in first_elig}
        pe = sum(m for m, y, n, mk in pairs if id(y if y["ts"] <= n["ts"] else n) in e_ids)
        fe = sum(wf(r) for r in first_elig)
        print(f"    censoring: pv rows stop 3 h before the close and the window ends at {hms(last_ts)}Z; restricted to first legs with a full 30 minutes "
              f"left ({len(first_elig)} fills, {fe:.0f} contracts): paired contracts with such a first leg {pe:.0f} = {100 * pe / fe if fe else float('nan'):.1f}% of those contracts")

    # ------------------------------------------------------------------ (e) pull rule
    print("\n[(e)] PULL RULE: the perp moved more than 10 bps in the previous 10 minutes (previous frame's `ref`) vs not")
    print("  gasoline -> KXRBOBFUTURE, diesel -> KXDIESELFUTURE.  Signal read at the pv instant from the frame BEFORE the pv book's frame.")
    cnt = collections.Counter(r["pst"] for r in fills)
    ok = [r for r in fills if r["pull"] is not None]
    print(f"  signal status of the fills: {dict(cnt)}")
    print(f"  fills with a signal {len(ok)}; pulled {sum(1 for r in ok if r['pull'])} ({100 * sum(1 for r in ok if r['pull']) / max(1, len(ok)):.0f}% of fills); "
          f"the book-mid version of the signal agrees on {sum(1 for r in ok if r['pull2'] is not None and r['pull'] == r['pull2'])}/{sum(1 for r in ok if r['pull2'] is not None)} fills")
    for tag, wf in (("QUEUE rule", qw), ("OPTIMISTIC bound", ow)):
        print(f"\n  {tag}: fills, half-spread kept (hs) and markout (cents a contract; ct-w = weighted by contracts, fill-w = one vote per fill; no SE/t here: <5 close days), by pull state")
        for fu in ("both fuels", "gasoline", "diesel"):
            for sd in ("both sides", "YES", "NO"):
                for st, sl in (("pull", True), ("no pull", False)):
                    rr = [r for r in ok if wf(r) > 0 and r["pull"] == sl and (fu == "both fuels" or r["fuel"] == fu)
                          and (sd == "both sides" or r["side"] == sd[0])]
                    if not rr:
                        print(f"    {fu:<10} {sd:<10} {st:<8} 0 fills")
                        continue
                    days = len({r["cday"] for r in rr})
                    cs = []
                    for h in HS:
                        s = cstat(rr, lambda r, h=h: r["mo"][h], wf)
                        s1 = cstat(rr, lambda r, h=h: r["mo"][h], lambda r: 1.0)
                        mm = lambda z: "  n/a" if z["mu"] is None else f"{z['mu']:+5.2f}"
                        cs.append(f"{HLAB[h]} ct-w {mm(s)} fill-w {mm(s1)} cov {sum(1 for r in rr if r['mo'][h] is not None):>3}")
                    hs = cstat(rr, lambda r: r["hs"], wf)
                    print(f"    {fu:<10} {sd:<10} {st:<8} fills {len(rr):>3} ct {sum(wf(r) for r in rr):>7.0f} days {days} hs {hs['mu']:+.2f}c | " + " | ".join(cs) + f" [{lead(days)}]")
    print("\n  pairs by the pull state of the FIRST leg (queue rule; both fuels): paired contracts and pair P&L")
    rows = sorted([r for r in ok if qw(r) > 0], key=lambda r: (r["id"], r["ts"]))
    by_m = collections.defaultdict(list)
    for r in rows:
        by_m[r["id"]].append(r)
    pt = {True: [0.0, 0.0, 0.0], False: [0.0, 0.0, 0.0]}          # fill contracts of the state, paired (as first leg), pnl cents*ct
    for mk, rs in by_m.items():
        for r in rs:
            pt[r["pull"]][0] += qw(r)
        for m, y, n in pair_up(rs, qw):
            first = y if y["ts"] <= n["ts"] else n
            pt[first["pull"]][1] += m
            pt[first["pull"]][2] += m * (100.0 - y["price"] - n["price"] - maker_fee_c(y["price"], y["mult"], y["maker"]) - maker_fee_c(n["price"], n["mult"], n["maker"]))
    for st, sl in (("pull", True), ("no pull", False)):
        c, p, pn = pt[sl]
        print(f"    first leg {st:<8}: fill contracts {c:>7.0f} in that state, paired contracts with such a first leg {p:>6.0f} ({100 * p / c if c else float('nan'):.1f}% of them), "
              f"pair P&L {pn / 100:+.2f} dollars" + (f" ({pn / p:+.2f}c a contract)" if p else ""))
    print("\n  robustness: the pull split with the perp BOOK MID instead of `ref` (queue rule, both fuels, both sides):")
    ok2 = [r for r in fills if r["pull2"] is not None]
    for st, sl in (("pull", True), ("no pull", False)):
        rr = [r for r in ok2 if qw(r) > 0 and r["pull2"] == sl]
        if rr:
            days = len({r["cday"] for r in rr})
            print(f"    {st:<8} fills {len(rr):>3} ct {sum(qw(r) for r in rr):>7.0f} days {days} | " + " | ".join(
                f"{HLAB[h]} ct-w {fmt(cstat(rr, lambda r, h=h: r['mo'][h], qw)).split(' se')[0]}" for h in HS) + f" [{lead(days)}]")
    print("\nEND")


if __name__ == "__main__":
    main()
