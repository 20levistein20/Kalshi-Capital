#!/usr/bin/env python3
"""LADDERFAIR favourite-cell audit (2026-12-25). Read-only on data/.

Question: the calibration table's one 'candidate' cell (YES, series ALL, 0-2h before close, mid 90-100c;
41 recorded events, net +1.95c per contract, t 5.96) - is it (a) real, (b) a product of the two-sided-quote filter
that drops lopsided rungs, (c) reproduced on Kalshi's own pre-fund history (disjoint dates)?

Pre-declared before any number was looked at (see the idea file):
  PRIMARY  = YES taker, observation = the ONE frame of each market nearest 1.0 h before its close (|h-1| <= 0.5 h),
             any quote state, bought at the recorded ask when the ask is in [0.90, 0.99]; fee ceil(0.07*100*p*(1-p))/100;
             held to settlement; cluster = event (nested rungs are one bet). Splits: RECORDED (the discovery sample)
             and HISTORY (hourly candle closes of Kalshi's own history, dates before 2026-12-19: disjoint).
  CHECK A  = the calibration.py definition (two-sided only, mid bucket 90-100, frame nearest 1 h among two-sided
             frames in 0-2 h), to reproduce the table cell and see what the two-sided filter removes.
  CHECK B  = the selection audit: of the rungs whose ask at ~4 h (2-6 h bucket, frame nearest 4 h) was 0.90-0.99, where
             do they stand at 1 h (ask bucket / one-sided / ask gone) and how did each group settle?
  Exploratory cuts (series, weekday) are counted and reported with the count m.
No look-ahead: a frame is used only if ts < close and ts < settle_ts; the outcome joins only after the choice of frame.
"""
import collections
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from engine import panel                         # noqa: E402
from engine.fees import kalshi_fee               # noqa: E402

DATA = ROOT / "data"
LOT = 100
HIST_END = 1797723000.0     # the first recorded frame is 2026-12-19 23:36Z (1797723380); history = candle frames only


def fee_c(px, mult=1.0):
    return kalshi_fee(px, LOT, mult) / LOT


def day_of(mt):
    return time.strftime("%Y-%m-%d", time.gmtime(mt["close"]))


def mult_of(m):
    f = m.get("fee") or []
    return f[1] if len(f) > 1 and f[1] is not None else 1.0


def collect():
    """per market: list of (hours_to_close, ts, yb, ya, yas, src) for frames with 0 < hours < 6"""
    out = collections.defaultdict(list)
    meta = {}
    outcomes = panel.outcomes(DATA)
    binary = {k: (float(v[0]), float(v[1])) for k, v in outcomes.items()
              if isinstance(v, (list, tuple)) and len(v) >= 2 and v[0] in (0.0, 1.0) and v[1] is not None}
    nfr = {"recorded": 0, "candles": 0}

    def eat(frame, src):
        if not frame.get("ok"):
            return
        ts = float(frame["ts"])
        nfr[src] += 1
        for m in frame.get("markets") or []:
            mid = m.get("id")
            if mid not in binary:
                continue
            close = m.get("close")
            if close is None or ts >= close or ts >= binary[mid][1]:
                continue
            h = (close - ts) / 3600.0
            if h >= 30.0:
                continue
            meta.setdefault(mid, {"event": m.get("event") or mid, "series": m.get("series") or "?",
                                  "close": close, "mult": mult_of(m), "strike": m.get("strike")})
            out[mid].append((h, ts, m.get("yb"), m.get("ya"), m.get("yas"), src, m.get("na")))

    for f in panel.history_frames(DATA):
        eat(f, "candles")
    for f in panel.frames(DATA):
        eat(f, "recorded")
    return out, meta, binary, nfr


def two_sided(yb, ya):
    return yb is not None and ya is not None and 0.0 < yb < ya < 1.0


def pick_nearest(frames, target, lo, hi, need=None):
    best = None
    for h, ts, yb, ya, yas, src, _na in frames:
        if not lo <= h < hi:
            continue
        if need is not None and not need(yb, ya):
            continue
        d = abs(h - target)
        if best is None or d < best[0]:
            best = (d, h, ts, yb, ya, yas, src, _na)
    return best


def cluster(pairs):
    by = collections.defaultdict(list)
    for ev, v in pairs:
        by[ev].append(v)
    means = [math.fsum(v) / len(v) for v in by.values()]
    n = len(means)
    if n < 2:
        return (means[0] if means else float("nan")), float("nan"), float("nan"), n
    mu = math.fsum(means) / n
    se = math.sqrt(math.fsum((x - mu) ** 2 for x in means) / (n - 1) / n)
    return mu, se, (mu / se if se > 1e-12 else float("nan")), n


def pb_cdf_le(ps, k):
    """P(number of 'losers' <= k) when loser i has probability ps[i] (Poisson-binomial by DP)."""
    dp = [1.0]
    for p in ps:
        nd = [0.0] * (len(dp) + 1)
        for j, v in enumerate(dp):
            nd[j] += v * (1 - p)
            nd[j + 1] += v * p
        dp = nd
    return sum(dp[: k + 1])


def summarize(label, rows):
    """rows: dicts with ask, pay, fee, event"""
    if not rows:
        print(f"{label:58s} n=0")
        return
    n = len(rows)
    net = [(r["pay"] - r["ask"] - r["fee"]) * 100 for r in rows]
    gross = [(r["pay"] - r["ask"]) * 100 for r in rows]
    mu, se, t, ne = cluster([(r["event"], v) for r, v in zip(rows, net)])
    g_mu = cluster([(r["event"], v) for r, v in zip(rows, gross)])[0]
    dmu, dse, dt, nd = cluster([(r["day"], v) for r, v in zip(rows, net)])
    losers = sum(1 for r in rows if r["pay"] == 0.0)
    lev = len({r["event"] for r in rows if r["pay"] == 0.0})
    exp_l = math.fsum(1 - r["ask"] for r in rows)
    # event level: an event "loses" if any rung in the cell lost; p(event wins) = prod of ask (nested rungs are not
    # independent, so this is only a rough, anti-conservative reference) - report the rung-level Poisson-binomial
    p_le = pb_cdf_le([1 - r["ask"] for r in rows], losers)
    print(f"{label:58s} rungs {n:4d} events {ne:4d} | ask {math.fsum(r['ask'] for r in rows)/n*100:5.1f}c "
          f"fee {math.fsum(r['fee'] for r in rows)/n*100:4.2f}c | losers rungs {losers} events {lev} "
          f"(expected at ask {exp_l:4.1f}; P(<=obs) {p_le:.3f}) | gross {g_mu:+6.2f}c net/event {mu:+6.2f}c "
          f"se {se:5.2f} t {t:+6.2f} | by close-DAY ({nd} days): {dmu:+6.2f}c t {dt:+6.2f}")


def secondary_grid(frames, meta, binary):
    """SECONDARY (m = 32 cells + the primary): favourite shelf, ask 0.90-0.99, both sides, 4 horizons, 2 sources,
    two quote rules: ANY (any quote state, the ask is the price) and TIGHT (two-sided and ask-bid <= 0.06: a stub
    quote such as bid 0.01 / ask 0.99 is not a price; this is a data-quality filter fixed before the outcomes of the
    TIGHT rows were looked at, but AFTER ANY showed 12/24-h cells that look like stub quotes: say so)."""
    print("\n=== SECONDARY GRID: buy the 0.90-0.99 favourite on either side, frame nearest the target horizon ===")
    print("    (YES = buy at ya; NO = buy at na, or 1-yb if na is absent; one frame per market per horizon; m = 32 cells)")
    grid = ((1.0, 0.5), (4.0, 1.0), (12.0, 2.0), (24.0, 3.0))
    cells = {}
    for mid, fr in frames.items():
        mt = meta[mid]
        pay = binary[mid][0]
        for tgt, tol in grid:
            b = pick_nearest(fr, tgt, tgt - tol, tgt + tol)
            if b is None:
                continue
            _, h, ts, yb, ya, yas, src, na = b
            tight = two_sided(yb, ya) and (ya - yb) <= 0.06 + 1e-9
            for rule, ok in (("ANY", True), ("TIGHT", tight)):
                if not ok:
                    continue
                if ya is not None and 0.90 <= ya <= 0.99:
                    cells.setdefault((rule, "YES", tgt, src), []).append(
                        {"event": mt["event"], "day": day_of(mt), "ask": ya, "pay": pay, "fee": fee_c(ya, mt["mult"]), "sp": (ya - yb) if yb is not None else None})
                nask = na if na is not None else (1.0 - yb if yb is not None else None)
                if nask is not None and 0.90 <= nask <= 0.99:
                    cells.setdefault((rule, "NO", tgt, src), []).append(
                        {"event": mt["event"], "day": day_of(mt), "ask": nask, "pay": 1.0 - pay, "fee": fee_c(nask, mt["mult"]), "sp": (ya - yb) if (yb is not None and ya is not None) else None})
    for k in sorted(cells, key=lambda k: (k[0], k[3], k[1], k[2])):
        sp = sorted(r["sp"] for r in cells[k] if r["sp"] is not None)
        med = f"{sp[len(sp)//2]*100:4.1f}c" if sp else " n/a"
        summarize(f"  {k[0]:5s} {k[3]:8s} {k[1]:3s} at {k[2]:4.0f} h (med spread {med})", cells[k])


def main():
    t0 = time.time()
    frames, meta, binary, nfr = collect()
    print(f"frames read: recorded {nfr['recorded']}, candles {nfr['candles']}; markets with a frame in 0-30 h: {len(frames)}; "
          f"binary outcomes {len(binary)}")

    prim, chkA, audit = [], [], []
    for mid, fr in frames.items():
        mt = meta[mid]
        pay = binary[mid][0]
        # PRIMARY: single frame nearest 1.0 h within +-0.5 h, any quote state
        b = pick_nearest(fr, 1.0, 0.5, 1.5)
        if b is not None:
            _, h, ts, yb, ya, yas, src, _na = b
            state = "two" if two_sided(yb, ya) else ("nobid" if yb is None and ya is not None else
                                                     "noask" if ya is None and yb is not None else "none")
            prim.append({"id": mid, "event": mt["event"], "day": day_of(mt), "series": mt["series"], "src": src, "ts": ts, "h": h,
                         "yb": yb, "ya": ya, "yas": yas, "state": state, "pay": pay, "mult": mt["mult"]})
        # CHECK A: calibration.py definition (two-sided frame nearest 1 h inside 0-2 h)
        a = pick_nearest(fr, 1.0, 0.0, 2.0, need=two_sided)
        if a is not None:
            _, h, ts, yb, ya, yas, src, _na = a
            mid_c = (yb + ya) / 2 * 100
            if round(mid_c, 6) >= 90.0:
                chkA.append({"event": mt["event"], "day": day_of(mt), "series": mt["series"], "src": src, "ask": ya, "pay": pay,
                             "fee": fee_c(ya, mt["mult"]), "yas": yas, "ts": ts})
        # CHECK B audit: at ~4 h
        c = pick_nearest(fr, 4.0, 2.0, 6.0)
        if c is not None:
            _, h4, ts4, yb4, ya4, yas4, src4, _na = c
            if ya4 is not None and 0.90 <= ya4 <= 0.99:
                audit.append({"id": mid, "event": mt["event"], "day": day_of(mt), "series": mt["series"], "src": src4, "ya4": ya4,
                              "pay": pay, "one": b})

    # ----- PRIMARY
    print("\n=== PRIMARY: YES taker, frame nearest 1.0 h (+-0.5 h), any quote state, ask in [0.90, 0.99] ===")
    sel = []
    for r in prim:
        if r["ya"] is not None and 0.90 <= r["ya"] <= 0.99:
            sel.append({**r, "ask": r["ya"], "fee": fee_c(r["ya"], r["mult"])})
    for name, f in (("ALL sources", lambda r: True), ("RECORDED (discovery sample, 12-19..12-25)", lambda r: r["src"] == "recorded"),
                    ("HISTORY (Kalshi candles, dates before 12-19: disjoint)", lambda r: r["src"] == "candles")):
        summarize(name, [r for r in sel if f(r)])
    for name, f in (("  same, quote two-sided only", lambda r: r["state"] == "two"),
                    ("  same, bid missing (one-sided ask)", lambda r: r["state"] == "nobid")):
        for src in ("recorded", "candles"):
            summarize(f"{name} [{src}]", [r for r in sel if f(r) and r["src"] == src])

    # ----- CHECK A
    print("\n=== CHECK A: calibration.py definition (two-sided, mid >= 90, nearest 1 h in 0-2 h) ===")
    for name, src in (("recorded", "recorded"), ("history candles", "candles")):
        summarize(f"A {name} (ask is the buy price; mid bucket >= 90)", [r for r in chkA if r["src"] == src])
    summarize("A all", chkA)

    # ----- the one-sided / missing-ask census at 1 h (what the two-sided filter drops)
    print("\n=== CENSUS at the 1-h frame: every rung whose BID is >= 0.90 or ASK is 0.90-0.99 or both (bid-or-ask favourite) ===")
    cen = collections.defaultdict(lambda: collections.Counter())
    for r in prim:
        yb, ya = r["yb"], r["ya"]
        fav = (yb is not None and yb >= 0.90) or (ya is not None and 0.90 <= ya <= 0.99)
        if not fav:
            continue
        if ya is None:
            st = "bid only, no ask (cannot buy YES)"
        elif ya >= 1.0:
            st = "ask 1.00"
        elif yb is None:
            st = "ask only, no bid (buyable)"
        else:
            st = "two-sided (buyable)"
        key = (r["src"], st)
        cen[key]["n"] += 1
        cen[key]["yes"] += r["pay"] == 1.0
    for k in sorted(cen):
        c = cen[k]
        print(f"  {k[0]:9s} {k[1]:36s} rungs {c['n']:5d}  settled YES {c['yes']:5d}  NO {c['n']-c['yes']:4d}")

    # ----- CHECK B
    print("\n=== CHECK B: rungs with ask 0.90-0.99 at ~4 h: where are they at ~1 h and how did they settle? ===")
    cnt = collections.defaultdict(collections.Counter)
    for r in audit:
        b = r["one"]
        if b is None:
            st = "no frame within +-0.5 h of 1 h"
        else:
            _, h, ts, yb, ya, yas, src, _na = b
            if ya is None:
                st = "ask gone at 1 h"
            elif 0.90 <= ya <= 0.99:
                st = "ask 0.90-0.99 at 1 h (in cell)"
            elif ya < 0.90:
                st = "ask fell below 0.90"
            else:
                st = "ask 1.00"
        cnt[(r["src"], st)]["n"] += 1
        cnt[(r["src"], st)]["yes"] += r["pay"] == 1.0
    for k in sorted(cnt):
        c = cnt[k]
        print(f"  {k[0]:9s} {k[1]:36s} rungs {c['n']:5d} YES {c['yes']:5d} NO {c['n']-c['yes']:4d}")
    # ask at 4 h as the price: hold-from-4h taker (no conditioning on what happens by 1 h at all)
    print("\n  Hold-from-4h taker (intention to treat: buy at the 4-h ask, no condition on the later quote):")
    for src in ("recorded", "candles"):
        rows = [{"event": r["event"], "day": r["day"], "ask": r["ya4"], "pay": r["pay"], "fee": fee_c(r["ya4"])} for r in audit if r["src"] == src]
        summarize(f"  ITT 4h ask 0.90-0.99 [{src}]", rows)

    # ----- losers
    print("\n=== every losing rung of the PRIMARY cell (ask 0.90-0.99 at ~1 h, settled NO) ===")
    for r in sorted(sel, key=lambda r: r["ts"]):
        if r["pay"] == 0.0:
            print(f"  {time.strftime('%F %H:%MZ', time.gmtime(r['ts']))} {r['id']} src {r['src']} bid {r['yb']} ask {r['ya']} "
                  f"h {r['h']:.2f} state {r['state']}")

    # ----- exploratory cuts, with a count
    print("\n=== exploratory cuts of the PRIMARY cell (each cut is one more test; m counts them) ===")
    m = 0
    for src in ("recorded", "candles"):
        by_series = collections.defaultdict(list)
        for r in sel:
            if r["src"] == src:
                by_series[r["series"]].append(r)
        for s in sorted(by_series):
            m += 1
            if len({r["event"] for r in by_series[s]}) >= 8:
                summarize(f"  [{src}] {s}", by_series[s])
    print(f"  (cuts attempted incl. those below the 8-event print floor: {m} series cells plus the 7 headline rows)")
    wd = collections.defaultdict(list)
    for r in sel:
        wd[(r["src"], time.strftime("%a", time.gmtime(r["ts"])))].append(r)
    for k in sorted(wd):
        if len({r["event"] for r in wd[k]}) >= 8:
            summarize(f"  [{k[0]}] weekday {k[1]}", wd[k])

    # ----- price sub-buckets (is the profit in the 99c shelf?)
    print("\n=== price sub-buckets of the PRIMARY cell, ALL sources ===")
    for lo, hi in ((0.90, 0.95), (0.95, 0.98), (0.98, 0.995)):
        summarize(f"  ask in [{lo:.2f}, {hi:.3f})", [r for r in sel if lo <= r["ask"] < hi])

    # ----- capacity on recorded frames (ask size)
    sz = sorted(r["yas"] for r in sel if r["src"] == "recorded" and r["yas"] is not None)
    if sz:
        print(f"\nRECORDED ask size at the 1-h frame in the cell: n {len(sz)}, median {sz[len(sz)//2]:.0f}, "
              f"p25 {sz[len(sz)//4]:.0f}, p75 {sz[3*len(sz)//4]:.0f} contracts; zero or missing {sum(1 for r in sel if r['src']=='recorded' and not r['yas'])}")
    secondary_grid(frames, meta, binary)
    print(f"\nruntime {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
