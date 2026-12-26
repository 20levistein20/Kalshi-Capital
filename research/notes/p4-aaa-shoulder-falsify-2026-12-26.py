#!/usr/bin/env python3
"""Adversarial re-derivation of the P4 "AAA shoulder" cell, independent of scripts/cell.py.

CLAIM: buy NO on KXAAAGASD / KXDIESELD rungs whose YES mid is 10-25c at the last hourly quote 0.5-1.5 h before the
close, hold to settlement: +8.45c a contract after the taker fee, t 2.79, 55 close days, 3 losing days.

Run:  python3 research/notes/p4-aaa-shoulder-falsify-2026-12-26.py > research/notes/p4-aaa-shoulder-falsify-2026-12-26.out.txt
Deterministic (fixed seeds). Read-only on data/ (through engine.panel). Writes nothing itself.

PRICING CONVENTION (mine, stated; cell.py's is the same in every material respect, checked in section A):
  * Observation = one rung (market id) at the NEWEST frame whose time to the rung's close is inside the window.
    Main window: 0.5 <= (close - frame ts)/3600 <= 1.5. Hourly candle frames end on the hour and these ladders close
    at 04:59Z, so the frame is the 04:00Z candle close, 59 minutes before the close, one frame per rung.
  * Only Kalshi's history candles (panel.history_frames) are the MAIN sample (it is what the claim uses and what
    reaches back to 2026-08-22). The recorded frames (panel.frames) are scored apart (section H).
  * YES mid = (yb + ya)/2 in cents; band 10-25 is 10 <= mid < 25. Quote must be two-sided, 0 < yb < ya < 1, a binary
    result must exist. Spread filter ya - yb <= 5c (the cell's rule); variants are reported.
  * Buy NO at 1 - yb (hit the best YES bid); payoff 1 if the rung settles NO. Net = payoff - price - taker fee.
    Fee = ceil_cent(0.07 * C * P * (1-P)) on a 100 lot, per contract (engine/fees.py); 1-lot and 10-lot fees are
    reported as a sensitivity because the real ceil makes small lots dearer.
  * Nested rungs of one event = ONE bet (mean of the event's rungs). Events closing on the same UTC day (gas and
    diesel) = ONE day (mean of the day's events). Stats are on days.
"""
import sys
import math
import time
import statistics
import collections
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np                      # noqa: E402
from scipy import stats as sps          # noqa: E402
from engine import panel                # noqa: E402

DATA = str(ROOT / "data")
SERIES = ("KXAAAGASD", "KXDIESELD")
LOOKED = set()                          # every (series-set, side, lo, hi, horizon, spread, lot) cell this script scored
SEED = 26122601
LOT = 100
MY = {}


# ----------------------------------------------------------------------------------------------- basics
def fee_c(px, lot=LOT):
    """taker fee per contract, in cents, on a lot of `lot`: ceil_cent(0.07*lot*px*(1-px)) / lot."""
    raw = 0.07 * lot * px * (1.0 - px)
    return math.ceil(round(raw * 100.0, 6)) / 100.0 / lot * 100.0


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def tstat(v):
    v = list(v)
    n = len(v)
    if n < 3:
        return float("nan")
    sd = statistics.stdev(v)
    return statistics.fmean(v) / (sd / math.sqrt(n)) if sd > 0 else float("nan")


def halves(v):
    k = len(v) // 2
    return statistics.fmean(v[:k]), statistics.fmean(v[k:])


def summ(v):
    v = list(v)
    if not v:
        return dict(n=0, mean=float("nan"), t=float("nan"), lost=0, worst=float("nan"))
    return dict(n=len(v), mean=statistics.fmean(v), t=tstat(v), lost=sum(1 for x in v if x < 0), worst=min(v))


def f(x, d=2, plus=True):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:+.{d}f}" if plus else f"{x:.{d}f}"


# ----------------------------------------------------------------------------------------------- loading
def binary_results():
    out = {}
    nonbin = 0
    for mid, v in panel.outcomes(DATA).items():
        if isinstance(v, (list, tuple)) and v and v[0] in (0.0, 1.0):
            out[mid] = float(v[0])
        else:
            nonbin += 1
    return out, nonbin


def collect(frames, results, windows, series=SERIES):
    """{window: [rung records]}: per market id the newest frame inside the window."""
    got = {w: {} for w in windows}
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        ts = fr["ts"]
        for m in fr.get("markets") or []:
            if m.get("series") not in series:
                continue
            close = m.get("close")
            if not close or close <= ts:
                continue
            if (m.get("strike") or {}).get("type") != "greater":
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
                continue
            pay = results.get(m["id"])
            if pay is None:
                continue
            h = (close - ts) / 3600.0
            fee = m.get("fee") or []
            for w, (lo, hi) in windows.items():
                if lo <= h <= hi:
                    got[w][m["id"]] = dict(id=m["id"], series=m["series"], event=m["event"], close=close, ts=ts, h=h,
                                           yb=yb, ya=ya, mid=round((yb + ya) * 50.0, 6),
                                           spread=round((ya - yb) * 100.0, 6), pay=pay,
                                           strike=m["strike"]["floor"], volh=m.get("volh"),
                                           ybs=m.get("ybs") or 0.0, yas=m.get("yas") or 0.0,
                                           mult=(fee[1] if len(fee) > 1 and fee[1] is not None else 1.0),
                                           day=day_of(close))
    return {w: sorted(d.values(), key=lambda r: (r["close"], r["series"], r["strike"])) for w, d in got.items()}


def net_c(r, side, lot=LOT):
    """net cents per contract of buying `side` on rung r (taker, held to settlement)."""
    if side == "no":
        px, win = 1.0 - r["yb"], 1.0 - r["pay"]
    else:
        px, win = r["ya"], r["pay"]
    return (win - px) * 100.0 - fee_c(px, lot) * (r["mult"] or 1.0)


def pick(rows, lo, hi, max_spread=5.0, mirror=False):
    """rungs with spread ok and YES mid in [lo,hi); with `mirror` the band is reflected through 50c (key = 100-mid)."""
    out = []
    for r in rows:
        if max_spread is not None and r["spread"] > max_spread + 1e-9:
            continue
        key = 100.0 - r["mid"] if mirror else r["mid"]
        if lo - 1e-9 <= key < hi - 1e-9:
            out.append(r)
    return out


def to_days(rows, side, lot=LOT):
    """rows -> ([(day, value)], [event dicts]); event mean of its rungs, then day mean of events."""
    ev = collections.OrderedDict()
    for r in rows:
        ev.setdefault((r["series"], r["event"]), []).append(r)
    evl = []
    for (s, e), rr in ev.items():
        evl.append(dict(series=s, event=e, day=rr[0]["day"], close=rr[0]["close"],
                        net=statistics.fmean(net_c(x, side, lot) for x in rr), rungs=len(rr),
                        hit=statistics.fmean(x["pay"] for x in rr), mid=statistics.fmean(x["mid"] for x in rr)))
    days = collections.OrderedDict()
    for e in sorted(evl, key=lambda e: e["close"]):
        days.setdefault(e["day"], []).append(e["net"])
    return [(d, statistics.fmean(v)) for d, v in days.items()], evl


def cell(rows, side, lo, hi, max_spread=5.0, lot=LOT, series=SERIES, h="main", mirror=False):
    s2 = side if not mirror else ("yes" if side == "no" else "no")
    LOOKED.add((tuple(sorted(series)), s2, lo, hi, h, max_spread, lot))
    sel = pick([r for r in rows if r["series"] in series], lo, hi, max_spread, mirror)
    return to_days(sel, s2, lot)


# ============================================================================================ main
def main():
    results, nonbin = binary_results()
    print("== P4 AAA shoulder: adversarial re-derivation ==")
    wins = {"main": (0.5, 1.5)}
    for c in (2, 3, 6):
        wins[f"h{c}"] = (c - 0.5, c + 0.5)
    t0 = time.time()
    hist = collect(panel.history_frames(DATA), results, wins)
    rec = collect(panel.frames(DATA), results, wins)
    print(f"non-binary/void results ignored: {nonbin}. history rungs in main window: {len(hist['main'])}; recorded rungs: {len(rec['main'])}")
    H = hist["main"]
    print("history rungs by series:", dict(collections.Counter(r['series'] for r in H)),
          "| hours-to-close of the frames used: min %.3f max %.3f" % (min(r['h'] for r in H), max(r['h'] for r in H)))
    print("frame ts minute-of-hour set:", sorted({time.gmtime(r['ts']).tm_min for r in H}),
          "| close minute set:", sorted({time.gmtime(r['close']).tm_min for r in H}),
          "| close hour (UTC) set:", sorted({time.gmtime(r['close']).tm_hour for r in H}),
          "| first/last close day:", H[0]['day'], H[-1]['day'])
    section_A(H)
    section_B(H)
    section_C(H)
    section_D(hist)
    section_E(H)
    section_H(rec["main"])
    print(f"\n== cells scored by this script: {len(LOOKED)} distinct (series-set x side x band x horizon x spread x lot) cells ==")
    print("   distinct (series-set, side, lo, hi, horizon) ignoring the spread/lot variants:", len({k[:5] for k in LOOKED}))
    print("   of which on the claim's own band 10-25 (variants of the claim, not new cells):",
          len({k[:5] for k in LOOKED if (k[2], k[3]) == (10, 25)}))


# ---------------------------------------------------------------------------------------------- A
def section_A(H):
    print("\n" + "=" * 100 + "\n(A) INDEPENDENT NUMBER vs the claim\n" + "=" * 100)
    prints = panel.prints(DATA)
    bad = tot = 0
    for r in H:
        p = prints.get(r["event"])
        if not p or p.get("v") is None:
            continue
        tot += 1
        if (p["v"] > r["strike"]) != (r["pay"] == 1.0):
            bad += 1
    print(f"integrity: rung result == (settlement print > strike) on {tot - bad} of {tot} rungs with a print ({bad} disagree)")
    days, evl = cell(H, "no", 10, 25)
    v = [x for _, x in days]
    st = summ(v)
    h1, h2 = halves(v)
    MY["days"], MY["evl"] = days, evl
    print(f"MY CELL  NO, YES mid 10-25c, spread<=5c, 0.5-1.5h, 100-lot fee: {st['n']} close days, {len(evl)} events, {sum(e['rungs'] for e in evl)} rungs")
    print(f"   net/day {f(st['mean'])}c  t {st['t']:.2f}  losing days {st['lost']}  worst {f(st['worst'], 1)}c  halves {f(h1)}c / {f(h2)}c   (claim: +8.45c, t 2.79, 55 days, 3 losing)")
    mdays, _ = cell(H, "no", 10, 25, mirror=True)
    mv = [x for _, x in mdays]
    ms = summ(mv)
    print(f"MIRROR  YES, YES mid in (75,90], spread<=5c: {ms['n']} days, {f(ms['mean'])}c, t {ms['t']:.2f}, lost {ms['lost']}   (claim -2.37c)")
    sel = pick(H, 10, 25)
    rn = [net_c(r, "no") for r in sel]
    print(f"   rung-level: {len(rn)} rungs, mean {f(statistics.fmean(rn))}c, YES hit {statistics.fmean(r['pay'] for r in sel):.4f} vs mean mid "
          f"{statistics.fmean(r['mid'] for r in sel):.2f}c, mean spread {statistics.fmean(r['spread'] for r in sel):.2f}c, mean NO price "
          f"{statistics.fmean(1 - r['yb'] for r in sel) * 100:.1f}c, mean fee {statistics.fmean(fee_c(1 - r['yb']) for r in sel):.2f}c")
    print(f"   per-event (no day pooling): n {len(evl)} mean {f(statistics.fmean(e['net'] for e in evl))}c t {tstat([e['net'] for e in evl]):.2f}")
    cnt = collections.Counter(e["rungs"] for e in evl)
    print("   rungs per event in the band:", dict(sorted(cnt.items())))
    byday = collections.defaultdict(list)
    for e in evl:
        byday[e["day"]].append(e)
    for d, x in days:
        if x < 0:
            print(f"      LOSING DAY {d} {f(x, 1)}c  events: " + "; ".join(
                f"{e['series']} rungs {e['rungs']} net {f(e['net'], 1)} mid {e['mid']:.1f}" for e in byday[d]))
    for lot in (1, 10, 100, 1000):
        d2, _ = cell(H, "no", 10, 25, lot=lot)
        v2 = [x for _, x in d2]
        print(f"   fee sensitivity, lot {lot:>4}: net/day {f(statistics.fmean(v2))}c t {tstat(v2):.2f}")
    print("   convention probes (how far do +8.45c / 55 days move under defensible choices?):")
    for lab, ms_ in (("spread<=5 (mine)", 5.0), ("spread<=4", 4.0), ("spread<=3", 3.0), ("spread<=10", 10.0), ("no spread filter", None)):
        d2, e2 = cell(H, "no", 10, 25, max_spread=ms_)
        s2 = summ([y for _, y in d2])
        print(f"      {lab:<20} days {s2['n']:>3} events {len(e2):>3} net {f(s2['mean'])}c t {s2['t']:.2f} lost {s2['lost']}")
    d2, _ = cell(H, "no", 10, 25.0001)
    print(f"      band closed at 25 (mid<=25): days {len(d2)} net {f(statistics.fmean([y for _, y in d2]))}c t {tstat([y for _, y in d2]):.2f}")
    for s in SERIES:
        d2, _ = cell(H, "no", 10, 25, series=(s,))
        x = [y for _, y in d2]
        s2 = summ(x)
        print(f"   {s}: {s2['n']} days, {f(s2['mean'])}c, t {s2['t']:.2f}, lost {s2['lost']}, worst {f(s2['worst'], 1)}, halves {f(halves(x)[0])}/{f(halves(x)[1])}")
    print("   close days in my pool:", days[0][0], "..", days[-1][0], f"({len(days)})")


# ---------------------------------------------------------------------------------------------- B
BUCKETS = [(lo, lo + 5) for lo in range(0, 100, 5)]


def bucket_table(H, label, series, max_spread):
    print(f"\n-- {label}: series {','.join(series)}; spread filter {'none' if max_spread is None else '<=%gc' % max_spread}")
    print("  bucket   rungs events days |  mid  YES hit  hit-mid | NO net(c)   t  | YES net(c)   t  | sell-the-longshot net")
    rows = [r for r in H if r["series"] in series and (max_spread is None or r["spread"] <= max_spread + 1e-9)]
    out = []
    for lo, hi in BUCKETS:
        sel = [r for r in rows if lo - 1e-9 <= r["mid"] < hi - 1e-9]
        LOOKED.add((tuple(sorted(series)), "no", lo, hi, "main", max_spread, LOT))
        LOOKED.add((tuple(sorted(series)), "yes", lo, hi, "main", max_spread, LOT))
        if not sel:
            print(f"  {lo:>3}-{hi:<3}      0")
            continue
        dn, evn = to_days(sel, "no")
        dy, _ = to_days(sel, "yes")
        vn = [x for _, x in dn]
        vy = [x for _, x in dy]
        mid = statistics.fmean(r["mid"] for r in sel)
        hit = statistics.fmean(r["pay"] for r in sel)
        sn, sy = summ(vn), summ(vy)
        fav = sn if (lo + hi) / 2 < 50 else sy
        print(f"  {lo:>3}-{hi:<3} {len(sel):>6} {len(evn):>6} {sn['n']:>4} | {mid:5.1f} {hit:8.3f} {hit * 100 - mid:+8.1f} | "
              f"{f(sn['mean']):>8} {f(sn['t'], 1):>6} | {f(sy['mean']):>8} {f(sy['t'], 1):>6} | {'NO ' if (lo + hi) / 2 < 50 else 'YES'} {f(fav['mean'])}")
        out.append((lo, hi, sn, sy, mid, hit, len(sel)))
    return out


def section_B(H):
    print("\n" + "=" * 100 + "\n(B) CALIBRATION CURVE, 5c buckets of YES mid, 0.5-1.5 h before the close, history candles\n" + "=" * 100)
    print("net = cents per contract after the 100-lot taker fee, day-clustered (event mean -> day mean of events); t on days. 'hit-mid' = YES hit rate (in c of probability)")
    print("minus the mean YES mid, so a NEGATIVE number in a low bucket means YES is overpriced (NO wins more often than the mid says).")
    pool = bucket_table(H, "POOL gas+diesel", SERIES, 5.0)
    bucket_table(H, "POOL gas+diesel", SERIES, None)
    bucket_table(H, "GAS", ("KXAAAGASD",), 5.0)
    bucket_table(H, "DIESEL", ("KXDIESELD",), 5.0)
    print("\nNeighbour check (pool, spread<=5c, NO net by 5c bucket for mid < 50; buckets in the claim marked *):")
    print("   " + " | ".join(f"{lo}-{hi}{'*' if 10 <= lo < 25 else ''}: {f(sn['mean'], 1)}c(n{sn['n']})" for lo, hi, sn, sy, mid, hit, n in pool if hi <= 50))
    rng = np.random.default_rng(SEED)
    d_in = dict(to_days(pick(H, 10, 25), "no")[0])
    for lab, a, b in (("0-10", 0, 10), ("5-10", 5, 10), ("25-30", 25, 30), ("25-40", 25, 40), ("30-45", 30, 45), ("40-50", 40, 50)):
        d_out = dict(to_days(pick(H, a, b), "no")[0])
        common = sorted(set(d_in) & set(d_out))
        diff = np.array([d_in[x] - d_out[x] for x in common])
        bs = rng.choice(diff, size=(4000, len(diff))).mean(axis=1)
        print(f"   in-band(10-25) minus {lab:>5} NO net on the {len(common)} days both exist: {diff.mean():+.2f}c  95% CI [{np.percentile(bs, 2.5):+.2f}, {np.percentile(bs, 97.5):+.2f}]  "
              f"(flank alone {statistics.fmean(d_out.values()):+.2f}c over {len(d_out)} days)")
    rows = [r for r in H if r["spread"] <= 5.0 + 1e-9 and 5 <= r["mid"] < 50]
    mid = np.array([r["mid"] for r in rows]) / 100.0
    hit = np.array([r["pay"] for r in rows])
    x = np.log(mid / (1 - mid))
    X = np.c_[np.ones_like(x), x]
    beta = np.zeros(2)
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ beta))
        W = p * (1 - p)
        Hm = X.T @ (X * W[:, None])
        beta = beta + np.linalg.solve(Hm, X.T @ (hit - p))
    se = np.sqrt(np.diag(np.linalg.inv(Hm)))
    print(f"   logistic: YES hit ~ a + b*logit(mid) over rungs 5<=mid<50 ({len(rows)} rungs; naive SE, ignores nesting): a {beta[0]:+.3f} (se {se[0]:.3f}), b {beta[1]:.3f} (se {se[1]:.3f}); calibrated would be a 0, b 1")
    # fitted hit at 7.5, 17.5, 22.5, 27.5, 35, 45
    for m_ in (7.5, 12.5, 17.5, 22.5, 27.5, 35, 45):
        p = 1 / (1 + math.exp(-(beta[0] + beta[1] * math.log(m_ / 100 / (1 - m_ / 100)))))
        print(f"      fitted YES hit at mid {m_:>4}c: {p * 100:5.1f}c")


# ---------------------------------------------------------------------------------------------- C
def boot_mean(v, rng, draws=10000, block=1):
    v = np.asarray(v, float)
    n = len(v)
    if block == 1:
        return v[rng.integers(0, n, size=(draws, n))].mean(axis=1)
    nb = int(math.ceil(n / block))
    starts = rng.integers(0, n, size=(draws, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n      # circular moving blocks
    return v[idx.reshape(draws, -1)[:, :n]].mean(axis=1)


def clopper_upper(k, n, conf=0.95):
    return float(sps.beta.ppf(conf, k + 1, n - k)) if k < n else 1.0


def section_C(H):
    print("\n" + "=" * 100 + "\n(C) CONCENTRATION AND ROBUSTNESS (the cell: NO, YES mid 10-25c, spread<=5c, 0.5-1.5 h)\n" + "=" * 100)
    days, evl = MY["days"], MY["evl"]
    v = np.array([x for _, x in days])
    n = len(v)
    rng = np.random.default_rng(SEED)
    print(f"day series: n {n}, mean {v.mean():+.3f}c, sd {v.std(ddof=1):.2f}c, t {tstat(v):.2f}, median {np.median(v):+.2f}c")
    for blk in (1, 3, 5):
        bm = boot_mean(v, rng, 10000, blk)
        print(f"block bootstrap by close day (10000 draws, seed {SEED}, block {blk} day{'s' if blk > 1 else ''}{' circular moving' if blk > 1 else ' = iid days'}): "
              f"mean 95% CI [{np.percentile(bm, 2.5):+.2f}, {np.percentile(bm, 97.5):+.2f}]c, 99% CI [{np.percentile(bm, 0.5):+.2f}, {np.percentile(bm, 99.5):+.2f}]c, P(mean<=0) {np.mean(bm <= 0):.4f}")
    order = np.argsort(v)
    k = int((v < 0).sum())
    print(f"losing days: {k} -> {[f'{d} {x:+.1f}c' for (d, x) in days if x < 0]}")
    rest = np.delete(v, order[:k])
    print(f"leave out the {k} losing days: mean {rest.mean():+.2f}c over {len(rest)} days (by construction positive; shown for scale)")
    top5 = np.delete(v, order[-5:])
    print(f"leave out the best 5 days (they were {[round(x, 1) for x in np.sort(v)[-5:]]}): mean {top5.mean():+.2f}c over {len(top5)} days, t {tstat(top5):.2f}, losing {int((top5 < 0).sum())}")
    both = np.delete(v, np.r_[order[:k], order[-5:]])
    print(f"leave out best 5 and the {k} worst: mean {both.mean():+.2f}c over {len(both)} days")
    print(f"share of the total net from the best 5 days: {np.sort(v)[-5:].sum() / v.sum():.1%}; best 10: {np.sort(v)[-10:].sum() / v.sum():.1%}")
    print(f"day values: {(v > 0).sum()} positive, {(v == 0).sum()} zero, {(v < 0).sum()} negative; positive-day mean {v[v > 0].mean():+.2f}c, median positive day {np.median(v[v > 0]):+.2f}c")
    print("\nby calendar month of the close day:")
    bym = collections.defaultdict(list)
    for d, x in days:
        bym[d[:7]].append(x)
    for m_, x in sorted(bym.items()):
        s = summ(x)
        print(f"   {m_}: days {s['n']:>3} net {f(s['mean'])}c t {f(s['t'], 2)} lost {s['lost']} worst {f(s['worst'], 1)}")
    print("\nby series (one event a day within a series):")
    for s in SERIES:
        d2, _ = cell(H, "no", 10, 25, series=(s,))
        x = [y for _, y in d2]
        st = summ(x)
        print(f"   {s}: days {st['n']:>3} net {f(st['mean'])}c t {st['t']:.2f} lost {st['lost']} worst {f(st['worst'], 1)} halves {f(halves(x)[0])}/{f(halves(x)[1])}")
    rngf = np.random.default_rng(SEED + 3)
    sf = (rngf.choice([-1.0, 1.0], size=(200000, n)) * v[None, :]).mean(axis=1)
    print(f"sign-flip permutation of the 55 day values (200000 draws): P(mean >= {v.mean():+.2f}c) = {np.mean(sf >= v.mean() - 1e-12):.5f} one-sided")
    late = np.array([x for d, x in days if d >= "2026-10-01"])
    early = np.array([x for d, x in days if d < "2026-10-01"])
    print(f"Aug-Sep close days: n {len(early)} {early.mean():+.2f}c lost {int((early < 0).sum())} | Oct-Dec close days: n {len(late)} {late.mean():+.2f}c t {tstat(late):.2f} lost {int((late < 0).sum())} "
          f"| bootstrap 95% CI of the Oct-Dec mean [{np.percentile(boot_mean(late, rng, 10000, 1), 2.5):+.2f}, {np.percentile(boot_mean(late, rng, 10000, 1), 97.5):+.2f}]c")
    sel_ = pick(H, 10, 25)
    pm = [r["mid"] / 100.0 for r in sel_]
    print(f"rung level: {len(sel_)} rungs, YES hits {int(sum(r['pay'] for r in sel_))}, expected hits if the mids were probabilities {sum(pm):.1f}; "
          f"P(<= {int(sum(r['pay'] for r in sel_))} hits | independent rungs) = {_poisson_binom_cdf(pm, int(sum(r['pay'] for r in sel_))):.4f}")
    h1, h2 = halves(list(v))
    print(f"\nfirst/second half by day index ({n // 2}/{n - n // 2} days): {h1:+.2f}c / {h2:+.2f}c; first half {days[0][0]}..{days[n // 2 - 1][0]}, second {days[n // 2][0]}..{days[-1][0]}")
    for q, nm in ((3, "thirds"), (4, "quarters")):
        print(f"   by {nm}: " + ", ".join(f"{c.mean():+.2f}c (n{len(c)}, lost {int((c < 0).sum())})" for c in np.array_split(v, q)))
    wk, we = [], []
    for d, x in days:
        (we if time.strptime(d, "%Y-%m-%d").tm_wday >= 5 else wk).append(x)
    print(f"target date Mon-Fri: n {len(wk)} {f(statistics.fmean(wk))}c t {tstat(wk):.2f} lost {sum(1 for x in wk if x < 0)}; Sat/Sun: n {len(we)} {f(statistics.fmean(we))}c t {tstat(we):.2f} lost {sum(1 for x in we if x < 0)}")
    byd = collections.defaultdict(list)
    for d, x in days:
        byd[time.strptime(d, "%Y-%m-%d").tm_wday].append(x)
    print("   by weekday: " + ", ".join(f"{['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][k_]} n{len(x)} {statistics.fmean(x):+.1f}c lost{sum(1 for y in x if y < 0)}" for k_, x in sorted(byd.items())))
    print("\nmax-spread filter (cell rule is <=5c):")
    for lab, ms_ in (("<=2", 2.0), ("<=3", 3.0), ("<=4", 4.0), ("<=5 (cell)", 5.0), ("<=8", 8.0), ("<=10", 10.0), ("none", None)):
        d2, _ = cell(H, "no", 10, 25, max_spread=ms_)
        s = summ([y for _, y in d2])
        sel = pick(H, 10, 25, max_spread=ms_)
        print(f"   {lab:<11} days {s['n']:>3} rungs {len(sel):>3} net {f(s['mean'])}c t {s['t']:.2f} lost {s['lost']} worst {f(s['worst'], 1)} mean spread {statistics.fmean(r['spread'] for r in sel):.2f}c")
    print("\nstale-quote probe: the candle's own hourly volume (volh) of the quote taken")
    sel = pick(H, 10, 25)
    vz = [r for r in sel if (r["volh"] or 0) == 0]
    vp = [r for r in sel if (r["volh"] or 0) > 0]
    print(f"   rungs with volh == 0 (no trade in that hour): {len(vz)}/{len(sel)}; with volh > 0: {len(vp)}")
    for lab, rr in (("volh==0", vz), ("volh>0", vp)):
        if not rr:
            print(f"   {lab}: none")
            continue
        s = summ([y for _, y in to_days(rr, "no")[0]])
        print(f"   {lab:<8} days {s['n']:>3} net {f(s['mean'])}c t {s['t']:.2f} lost {s['lost']}; YES hit {statistics.fmean(r['pay'] for r in rr):.3f} vs mid {statistics.fmean(r['mid'] for r in rr):.1f}c")
    print("\nBREAK-EVEN LOSS FREQUENCY (day level, the cell's own day values):")
    pos, neg = v[v >= 0], v[v < 0]
    w, L = pos.mean(), -neg.mean()
    kk = len(neg)
    pstar = w / (w + L)
    print(f"   mean winning day {w:+.2f}c ({len(pos)} days), mean losing day {-L:+.2f}c ({kk} days); observed loss rate {kk}/{n} = {kk / n:.4f}")
    print(f"   break-even loss rate p* = w/(w+L) = {pstar:.4f} -> {pstar * n:.2f} losing days in {n} erase the profit (observed {kk}); each extra losing day (in place of a winning one) costs {(w + L) / n:.2f}c of the mean")
    for conf in (0.90, 0.95, 0.975):
        ub = clopper_upper(kk, n, conf)
        print(f"   one-sided {conf:.1%} Clopper-Pearson upper bound on the daily loss rate: {ub:.4f} ({ub * n:.1f} of {n} days); expected net/day at that loss rate {(1 - ub) * w - ub * L:+.2f}c")
    z = 1.645
    ph = kk / n
    wil = (ph + z * z / (2 * n) + z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))) / (1 + z * z / n)
    print(f"   Wilson one-sided 95% upper bound: {wil:.4f}; net/day at that rate {(1 - wil) * w - wil * L:+.2f}c")
    ev = collections.defaultdict(list)
    for r in sel:
        ev[(r["series"], r["event"], r["day"])].append(r)
    pday = {}
    for (s_, e_, d_), rr in ev.items():
        p_ = max(x["mid"] for x in rr) / 100.0           # P(at least one rung of the event hits) <= max mid under nesting... = max mid exactly if nested
        pday[d_] = 1 - (1 - pday.get(d_, 0.0)) * (1 - p_) if d_ in pday else p_
    print(f"   if the mids were true probabilities: expected losing events/days = {sum(pday.values()):.1f} in {len(pday)} days (observed {kk}); "
          f"P(<= {kk} losing days) under independent days with those probabilities: "
          f"{float(np.sum([0]) + _poisson_binom_cdf(list(pday.values()), kk)):.4f}")
    regime(H)


def _poisson_binom_cdf(ps, k):
    dist = np.zeros(len(ps) + 1)
    dist[0] = 1.0
    for p in ps:
        dist[1:] = dist[1:] * (1 - p) + dist[:-1] * p
        dist[0] *= (1 - p)
    return float(dist[:k + 1].sum())


def regime(H):
    prints = panel.prints(DATA)
    ev = collections.defaultdict(list)
    for r in H:
        ev[(r["series"], r["event"])].append(r)
    rows = []
    for (s, e), rr in ev.items():
        p = prints.get(e)
        if not p or p.get("v") is None:
            continue
        rr = sorted(rr, key=lambda r: r["strike"])
        cen = None
        for a, b in zip(rr, rr[1:]):
            if a["mid"] >= 50 > b["mid"]:
                cen = a["strike"] + (a["mid"] - 50) / (a["mid"] - b["mid"]) * (b["strike"] - a["strike"])
                break
        if cen is None:
            continue
        rows.append((s, e, rr[0]["day"], cen, p["v"]))
    print("\nREGIME: ladder centre (YES mid = 50c crossing at the last-hour quote) minus the settlement print, by month and series, cents/gal")
    bym = collections.defaultdict(list)
    for s, e, d, cen, v_ in rows:
        bym[(d[:7], s)].append((cen - v_) * 100.0)
    for k_, x in sorted(bym.items()):
        print(f"   {k_[0]} {k_[1]:<10} n {len(x):>3} mean(centre - print) {statistics.fmean(x):+.2f}c  sd {statistics.stdev(x) if len(x) > 1 else float('nan'):.2f}c")
    allx = [(cen - v_) * 100.0 for _, _, _, cen, v_ in rows]
    print(f"   all: n {len(allx)} mean {statistics.fmean(allx):+.2f}c sd {statistics.stdev(allx):.2f}c t {tstat(allx):.2f} | the centre sat ABOVE the print on {sum(1 for x in allx if x > 0)} of {len(allx)} events")
    byser = collections.defaultdict(list)
    for e, p in prints.items():
        if p.get("series") in SERIES and p.get("v") is not None:
            byser[p["series"]].append((p.get("close") or 0, p["v"]))
    print("   mean daily change of the settlement print by month (c/gal/day):")
    prevchg = {}
    for s, lst in byser.items():
        lst.sort()
        ch = collections.defaultdict(list)
        for (c0, v0), (c1, v1) in zip(lst, lst[1:]):
            if 0.5 * 86400 < c1 - c0 < 1.5 * 86400:
                ch[day_of(c1)[:7]].append((v1 - v0) * 100.0)
        print(f"   {s}: " + ", ".join(f"{m} {statistics.fmean(x):+.2f} (n{len(x)})" for m, x in sorted(ch.items())))
        for i in range(2, len(lst)):
            prevchg[(s, day_of(lst[i][0]))] = (lst[i - 1][1] - lst[i - 2][1]) * 100.0
    print("\n   the cell by the sign of the PREVIOUS print change (known before entry; change of the print the day before the target vs the day before that):")
    up, dn, na = [], [], 0
    for e in MY["evl"]:
        k_ = prevchg.get((e["series"], e["day"]))
        if k_ is None:
            na += 1
            continue
        (up if k_ > 0 else dn).append(e["net"])
    for lab, x in (("previous change > 0 (rising)", up), ("previous change <= 0 (falling/flat)", dn)):
        s = summ(x)
        print(f"      {lab:<40} events {s['n']:>3} net {f(s['mean'])}c t {s['t']:.2f} lost {s['lost']}")
    print(f"      (events without a previous-print pair: {na})")


# ---------------------------------------------------------------------------------------------- D
NB = 20


def build_arrays(rows, max_spread=5.0):
    rows = [r for r in rows if max_spread is None or r["spread"] <= max_spread + 1e-9]
    rows = sorted(rows, key=lambda r: (r["day"], r["series"], r["event"], r["strike"]))
    days = sorted({r["day"] for r in rows})
    di = {d: i for i, d in enumerate(days)}
    evs = sorted({(r["series"], r["event"]) for r in rows})
    ei = {e: i for i, e in enumerate(evs)}
    evday = {}
    for r in rows:
        evday[(r["series"], r["event"])] = di[r["day"]]
    A = dict(day=np.array([di[r["day"]] for r in rows]), ev=np.array([ei[(r["series"], r["event"])] for r in rows]),
             mid=np.array([r["mid"] for r in rows]), yb=np.array([r["yb"] for r in rows]), ya=np.array([r["ya"] for r in rows]),
             pay=np.array([r["pay"] for r in rows]),
             fee_no=np.array([fee_c(1.0 - r["yb"]) * (r["mult"] or 1.0) for r in rows]),
             fee_yes=np.array([fee_c(r["ya"]) * (r["mult"] or 1.0) for r in rows]),
             D=len(days), E=len(evs), evkey=evs, ev_day=np.array([evday[e] for e in evs]))
    A["band"] = np.minimum((A["mid"] / 5.0 + 1e-9).astype(int), NB - 1)
    return A


def cell_t_all(A, pay, min_days=20):
    """t, mean, n of the day series for every (side, 5c band): arrays [2, NB] (side 0 = NO, 1 = YES)."""
    out_t = np.full((2, NB), np.nan)
    out_m = np.full((2, NB), np.nan)
    out_n = np.zeros((2, NB), int)
    out_l = np.zeros((2, NB), int)
    g1 = A["ev"] * NB + A["band"]
    c1 = np.bincount(g1, minlength=A["E"] * NB)
    has = c1 > 0
    idx = np.nonzero(has)[0]
    dayb = A["ev_day"][idx // NB] * NB + idx % NB
    dc = np.bincount(dayb, minlength=A["D"] * NB)
    present = (dc.reshape(A["D"], NB) > 0)
    n = present.sum(axis=0)
    for si in (0, 1):
        net = ((A["yb"] - pay) * 100.0 - A["fee_no"]) if si == 0 else ((pay - A["ya"]) * 100.0 - A["fee_yes"])
        s1 = np.bincount(g1, weights=net, minlength=A["E"] * NB)
        m1 = s1[idx] / c1[idx]
        ds = np.bincount(dayb, weights=m1, minlength=A["D"] * NB)
        dm = np.where(dc > 0, ds / np.maximum(dc, 1), 0.0).reshape(A["D"], NB)
        s = (dm * present).sum(axis=0)
        ss = ((dm ** 2) * present).sum(axis=0)
        mean = np.where(n > 0, s / np.maximum(n, 1), np.nan)
        var = np.where(n > 2, (ss - n * mean ** 2) / np.maximum(n - 1, 1), np.nan)
        with np.errstate(all="ignore"):
            t = mean / np.sqrt(var / np.maximum(n, 1))
        t[(n < min_days) | ~(var > 1e-9)] = np.nan
        out_t[si], out_m[si], out_n[si] = t, mean, n
        out_l[si] = ((dm < 0) & present).sum(axis=0)
    return out_t, out_m, out_n, out_l


def section_D(hist):
    print("\n" + "=" * 100 + "\n(D) MULTIPLE TESTING: the cell inside the family of 5c-band x horizon x side cells on gas+diesel pooled\n" + "=" * 100)
    HZ = (1, 2, 3, 6)
    key = {1: "main", 2: "h2", 3: "h3", 6: "h6"}
    Aall = {h: build_arrays(hist[key[h]]) for h in HZ}
    cells = []
    for h in HZ:
        t, m, n, lo_ = cell_t_all(Aall[h], Aall[h]["pay"])
        for si in (0, 1):
            for b in range(NB):
                LOOKED.add((SERIES, "no" if si == 0 else "yes", b * 5, b * 5 + 5, f"h{h}", 5.0, LOT))
                cells.append((h, "no" if si == 0 else "yes", b * 5, b * 5 + 5, t[si, b], m[si, b], int(n[si, b]), int(lo_[si, b])))
    valid = [c for c in cells if not math.isnan(c[4])]
    tclaim = tstat([x for _, x in MY["days"]])
    mclaim = statistics.fmean([x for _, x in MY["days"]])
    print(f"family A: 20 bands x 4 horizons x 2 sides = {len(cells)} cells; valid (>= 20 close days and non-zero variance): {len(valid)} "
          f"(dropped for variance 0 or < 20 days: {len(cells) - len(valid)})")
    print("claim's three 5c components (h=1, NO):", "; ".join(f"{c[2]}-{c[3]}: net {f(c[5])}c t {c[4]:.2f} days {c[6]}" for c in cells if c[0] == 1 and c[1] == "no" and c[2] in (10, 15, 20)))
    print(f"claim cell (10-25 union, my numbers): net {f(mclaim)}c, t {tclaim:.2f}")
    for lab, sel in (("all valid cells", valid), ("NO-side cells", [c for c in valid if c[1] == "no"]), ("h=1 cells", [c for c in valid if c[0] == 1])):
        ts_ = sorted((c[4] for c in sel), reverse=True)
        print(f"   among {lab}: {len(sel)} cells; with t >= {tclaim:.2f}: {sum(1 for x in ts_ if x >= tclaim)}; claim's rank by t = {1 + sum(1 for x in ts_ if x > tclaim)}/{len(sel)}; "
              f"median t {np.median(ts_):+.2f}; cells with positive net {sum(1 for c in sel if c[5] > 0)}")
    print("   top 12 valid cells by t (horizon, side, band, t, net c/day, days):")
    for c in sorted(valid, key=lambda c: -c[4])[:12]:
        print(f"      h{c[0]} {c[1]:<3} {c[2]:>2}-{c[3]:<3} t {c[4]:+6.2f} net {f(c[5])}c days {c[6]}")
    print("   cells with t >= 2 ranked by net/day (the economically meaningful ones):")
    for c in sorted([c for c in valid if c[4] >= 2.0], key=lambda c: -c[5])[:14]:
        print(f"      h{c[0]} {c[1]:<3} {c[2]:>2}-{c[3]:<3} t {c[4]:+6.2f} net {f(c[5])}c days {c[6]}")
    # family B
    print("\n   family B: every contiguous union of 5c bands, width 10-30c, entirely below 50c, both sides, 4 horizons (the garden the claim was picked from):")
    cellsB = []
    for h in HZ:
        rows = [r for r in hist[key[h]] if r["spread"] <= 5.0 + 1e-9]
        for lo in range(0, 50, 5):
            for hi in range(lo + 10, 55, 5):
                if hi - lo > 30 or hi > 50:
                    continue
                for sd_ in ("no", "yes"):
                    LOOKED.add((SERIES, sd_, lo, hi, f"h{h}", 5.0, LOT))
                    dd = [x for _, x in to_days(pick(rows, lo, hi), sd_)[0]]
                    if len(dd) >= 20 and not math.isnan(tstat(dd)):
                        cellsB.append((h, sd_, lo, hi, tstat(dd), statistics.fmean(dd), len(dd)))
    print(f"      {len(cellsB)} valid cells; with t >= claim t: {sum(1 for c in cellsB if c[4] >= tclaim - 1e-9)}; claim's rank by t {1 + sum(1 for c in cellsB if c[4] > tclaim + 1e-9)}/{len(cellsB)}")
    nz = [c for c in cellsB if c[4] >= 2.0]
    print(f"      cells with t >= 2: {len(nz)} ({sum(1 for c in nz if c[1] == 'no')} on NO); top 12 by net/day:")
    for c in sorted(nz, key=lambda c: -c[5])[:12]:
        print(f"         h{c[0]} {c[1]:<3} {c[2]:>2}-{c[3]:<3} net {f(c[5])}c t {c[4]:+.2f} days {c[6]}")
    print("   the claim (10-25 NO) at each horizon (window = centre +- 0.5 h):")
    for h in HZ:
        rows = [r for r in hist[key[h]] if r["spread"] <= 5.0 + 1e-9]
        dd = [x for _, x in to_days(pick(rows, 10, 25), "no")[0]]
        print(f"      h{h}: days {len(dd)} net {f(statistics.fmean(dd))}c t {tstat(dd):.2f} lost {sum(1 for x in dd if x < 0)}")

    # ------------------------------ nulls
    # A t built on a cell with NO losing day is a variance artefact (the day values differ only by price, so t is 20-40);
    # the repo's own verdict calls such cells "unproven". So every statistic is reported unrestricted, with >= 1 losing
    # day, and with >= 3 losing days (what the claim has).
    ndraw = 2000
    print(f"\n   RESTRICTED REAL FAMILY (cells need >= 20 close days):")
    for L in (0, 1, 3):
        sel = [c for c in valid if c[7] >= L]
        ts_ = [c[4] for c in sel]
        print(f"      >= {L} losing days: {len(sel)} cells; with t >= {tclaim:.2f}: {sum(1 for x in ts_ if x >= tclaim - 1e-9)}; the claim would rank {1 + sum(1 for x in ts_ if x > tclaim + 1e-9)}/{len(sel) + 1} by t; "
              f"max t {max(ts_) if ts_ else float('nan'):+.2f}")
        for c in sorted(sel, key=lambda c: -c[4])[:6]:
            print(f"         h{c[0]} {c[1]:<3} {c[2]:>2}-{c[3]:<3} t {c[4]:+6.2f} net {f(c[5])}c days {c[6]} losing {c[7]}")
    print(f"\n   NULLS ({ndraw} draws each, seeded). Statistics: the family's largest t, and the number of cells with t >= the claim's t ({tclaim:.2f}).")
    rng = np.random.default_rng(SEED + 1)
    allev = sorted({e for h in HZ for e in Aall[h]["evkey"]})
    gi = {e: i for i, e in enumerate(allev)}
    evmap = {h: np.array([gi[e] for e in Aall[h]["evkey"]]) for h in HZ}
    Agross = {}
    for h in HZ:
        A2 = dict(Aall[h])
        A2["yb"] = A2["mid"] / 100.0                   # priced at the mid, no fee: every cell has a null mean of exactly 0
        A2["ya"] = A2["mid"] / 100.0
        A2["fee_no"] = np.zeros_like(A2["fee_no"])
        A2["fee_yes"] = np.zeros_like(A2["fee_yes"])
        Agross[h] = A2
    LS = (0, 1, 3)

    def fam_stats(tts):
        """tts: list of (t, lost) arrays over horizons -> {L: (max t, count >= claim t)}"""
        o = {}
        for L in LS:
            mx, ct = -np.inf, 0
            for t, lo_ in tts:
                tt = np.where(lo_ >= L, t, np.nan)
                if np.isfinite(tt).any():
                    mx = max(mx, float(np.nanmax(tt)))
                ct += int(np.nansum(tt >= tclaim - 1e-9))
            o[L] = (mx, ct)
        return o

    real = {"P1": fam_stats([cell_t_all(Aall[h], Aall[h]["pay"])[::3] for h in HZ]),
            "P2": fam_stats([cell_t_all(Aall[h], Aall[h]["pay"])[::3] for h in HZ]),
            "P2g": fam_stats([cell_t_all(Agross[h], Aall[h]["pay"])[::3] for h in HZ])}
    res = {k: [] for k in real}
    for it in range(ndraw):
        u = rng.random(len(allev))
        tts = {k: [] for k in real}
        for h in HZ:
            A = Aall[h]
            perm = np.lexsort((rng.random(len(A["pay"])), A["day"]))      # shuffle outcomes among the rungs of one close day
            pay2 = (u[evmap[h]][A["ev"]] < A["mid"] / 100.0).astype(float)
            tts["P1"].append(cell_t_all(A, A["pay"][perm])[::3])
            tts["P2"].append(cell_t_all(A, pay2)[::3])
            tts["P2g"].append(cell_t_all(Agross[h], pay2)[::3])
        for k in res:
            res[k].append(fam_stats(tts[k]))
    names = {"P1": "P1 literal within-day shuffle of outcomes among the rungs of one close day (breaks the price-outcome link AND the nesting; the shuffled YES share per day is ~half, so every low-mid NO cell turns hugely negative: not a usable null, shown because it was asked)",
             "P2": "P2 calibrated nested null (YES iff one uniform per event < the rung's mid), scored NET of spread and fee",
             "P2g": "P2g the same null scored GROSS (priced at the mid, no fee: every cell has null mean 0) -- the fair test of 'is t >= 2.79 unusual somewhere in the family'"}
    for nm in ("P1", "P2", "P2g"):
        print(f"   {names[nm]}")
        for L in LS:
            mx = np.array([r[L][0] for r in res[nm]])
            ct = np.array([r[L][1] for r in res[nm]])
            rm, rc = real[nm][L]
            print(f"      cells with >= {L} losing day(s): null max-t median {np.median(mx):+.2f}, 95th pct {np.percentile(mx, 95):+.2f}; real max-t {rm:+.2f}; "
                  f"P(null max-t >= claim t {tclaim:.2f}) = {np.mean(mx >= tclaim - 1e-9):.3f} (family-wise p of seeing a cell this good somewhere); "
                  f"cells with t >= {tclaim:.2f}: null mean {ct.mean():.2f} (95th pct {np.percentile(ct, 95):.0f}) vs real {rc}, P(null count >= real) = {np.mean(ct >= rc):.3f}")
    # ---- family B (unions of 5c bands, the real garden) under the calibrated null
    unions = [(lo, hi) for lo in range(0, 50, 5) for hi in range(lo + 10, 55, 5) if hi - lo <= 30 and hi <= 50]
    masks = {h: {(lo, hi): (Aall[h]["band"] >= lo // 5) & (Aall[h]["band"] < hi // 5) for lo, hi in unions} for h in HZ}

    def union_stats(A, pay, mask, si):
        net = ((A["yb"] - pay) * 100.0 - A["fee_no"]) if si == 0 else ((pay - A["ya"]) * 100.0 - A["fee_yes"])
        e = A["ev"][mask]
        s1 = np.bincount(e, weights=net[mask], minlength=A["E"])
        c1 = np.bincount(e, minlength=A["E"])
        ok = c1 > 0
        dd = A["ev_day"][ok]
        ds = np.bincount(dd, weights=s1[ok] / c1[ok], minlength=A["D"])
        dc = np.bincount(dd, minlength=A["D"])
        dv = ds[dc > 0] / dc[dc > 0]
        n = len(dv)
        if n < 20:
            return np.nan, 0
        sd = dv.std(ddof=1)
        return (dv.mean() / (sd / math.sqrt(n)) if sd > 1e-6 else np.nan), int((dv < 0).sum())

    def famB(AA, pays):
        out = []
        for h in HZ:
            for (lo, hi) in unions:
                for si in (0, 1):
                    out.append(union_stats(AA[h], pays[h], masks[h][(lo, hi)], si))
        return out

    def summarise(out):
        o = {}
        for L in (0, 1, 3):
            ts_ = [t for t, l_ in out if l_ >= L and not math.isnan(t)]
            o[L] = (max(ts_) if ts_ else -np.inf, sum(1 for x in ts_ if x >= tclaim - 1e-9), len(ts_))
        return o

    realB = summarise(famB(Aall, {h: Aall[h]["pay"] for h in HZ}))
    realBg = summarise(famB(Agross, {h: Aall[h]["pay"] for h in HZ}))
    nB = 1000
    rngB = np.random.default_rng(SEED + 4)
    rb, rbg = [], []
    for it in range(nB):
        u = rngB.random(len(allev))
        pays = {h: (u[evmap[h]][Aall[h]["ev"]] < Aall[h]["mid"] / 100.0).astype(float) for h in HZ}
        rb.append(summarise(famB(Aall, pays)))
        rbg.append(summarise(famB(Agross, pays)))
    print(f"\n   FAMILY B (unions of 5c bands, width 10-30c, < 50c, both sides, 4 horizons; the garden the claim was picked from) under the calibrated nested null, {nB} draws:")
    for lab, real_, null_ in (("NET of spread+fee", realB, rb), ("GROSS (priced at the mid)", realBg, rbg)):
        for L in (0, 1, 3):
            mx = np.array([r[L][0] for r in null_])
            ct = np.array([r[L][1] for r in null_])
            print(f"      {lab:<26} cells with >= {L} losing days: real {real_[L][2]} cells, real max t {real_[L][0]:+.2f}, real count with t >= {tclaim:.2f}: {real_[L][1]}; "
                  f"null max-t median {np.median(mx):+.2f} / 95th pct {np.percentile(mx, 95):+.2f}; P(null max-t >= {tclaim:.2f}) = {np.mean(mx >= tclaim - 1e-9):.3f}, P(null max-t >= real max t) = {np.mean(mx >= real_[L][0] - 1e-9):.3f}; "
                  f"null count mean {ct.mean():.2f}, P(null count >= real count) = {np.mean(ct >= real_[L][1]):.3f}")
    # single-cell calibrated null for the claim itself
    rows = [r for r in hist["main"] if r["spread"] <= 5.0 + 1e-9]
    keys_ = sorted({(r["series"], r["event"]) for r in rows})
    kidx = {k_: i for i, k_ in enumerate(keys_)}
    evid = np.array([kidx[(r["series"], r["event"])] for r in rows])
    midv = np.array([r["mid"] for r in rows]) / 100.0
    ybv = np.array([r["yb"] for r in rows])
    fee_no = np.array([fee_c(1 - r["yb"]) for r in rows])
    inb = np.array([10 <= r["mid"] < 25 for r in rows])
    days_sorted = sorted({r["day"] for r in rows})
    dmap = {d: i for i, d in enumerate(days_sorted)}
    evd = {}
    for r in rows:
        evd[(r["series"], r["event"])] = dmap[r["day"]]
    ev_day = np.array([evd[k_] for k_ in keys_])
    rng2 = np.random.default_rng(SEED + 2)
    nm_, nt_ = [], []
    for _ in range(5000):
        uu = rng2.random(len(keys_))
        pay = (uu[evid] < midv).astype(float)
        net = (ybv - pay) * 100.0 - fee_no
        s1 = np.bincount(evid[inb], weights=net[inb], minlength=len(keys_))
        c1 = np.bincount(evid[inb], minlength=len(keys_))
        ok = c1 > 0
        ds = np.bincount(ev_day[ok], weights=s1[ok] / c1[ok], minlength=len(days_sorted))
        dc = np.bincount(ev_day[ok], minlength=len(days_sorted))
        dv = ds[dc > 0] / dc[dc > 0]
        nm_.append(dv.mean())
        nt_.append(dv.mean() / (dv.std(ddof=1) / math.sqrt(len(dv))))
    nm_, nt_ = np.array(nm_), np.array(nt_)
    print(f"\n   SINGLE-CELL calibrated null for the claim cell itself (5000 draws; the quotes are right, rungs of an event share one outcome draw):")
    print(f"      null net/day: mean {nm_.mean():+.2f}c, sd {nm_.std():.2f}c; real {mclaim:+.2f}c -> z {(mclaim - nm_.mean()) / nm_.std():+.1f}; "
          f"P(null net >= real) = {np.mean(nm_ >= mclaim):.4f}; max null net seen {nm_.max():+.2f}c; P(null t >= {tclaim:.2f}) = {np.mean(nt_ >= tclaim):.4f}")


# ---------------------------------------------------------------------------------------------- E
def section_E(H):
    print("\n" + "=" * 100 + "\n(E) EXTRA: the rungs behind the number\n" + "=" * 100)
    sel = pick(H, 10, 25)
    byb = collections.defaultdict(list)
    for r in sel:
        byb[int(r["mid"] // 5) * 5].append(r)
    for lo in sorted(byb):
        rr = byb[lo]
        print(f"   mid {lo}-{lo + 5}: rungs {len(rr)}, YES hits {int(sum(r['pay'] for r in rr))}, mean mid {statistics.fmean(r['mid'] for r in rr):.1f}c, mean NO net {statistics.fmean(net_c(r, 'no') for r in rr):+.2f}c")
    hits = [r for r in sel if r["pay"] == 1.0]
    print(f"   YES hits in the band: {len(hits)} of {len(sel)} rungs; the losing rungs:")
    for r in hits:
        print(f"      {r['id']} mid {r['mid']:.1f} spread {r['spread']:.0f}c yb {r['yb']} ya {r['ya']} NO net {net_c(r, 'no'):+.1f}c")
    for k in (1, 2, 3):
        x = [e["net"] for e in MY["evl"] if (e["rungs"] == k if k < 3 else e["rungs"] >= 3)]
        if x:
            print(f"   events with {'>=3' if k == 3 else k} rung(s) in the band: n {len(x)}, mean {statistics.fmean(x):+.2f}c, losers {sum(1 for y in x if y < 0)}")
    pr = panel.history_markets(DATA)
    lag = [(v["ts"] - v["m"]["close"]) / 3600.0 for v in pr.values() if v["m"].get("series") in SERIES and v.get("ts")]
    print(f"   quote-to-close gap {statistics.fmean((r['close'] - r['ts']) / 60 for r in H):.1f} min; settle ts minus close, hours: median {statistics.median(lag):.1f}, min {min(lag):.1f}, max {max(lag):.1f} (n {len(lag)}) -> the print is published after the close")


# ---------------------------------------------------------------------------------------------- H
def section_H(R):
    print("\n" + "=" * 100 + "\n(H) RECORDED FRAMES (the engine's own quotes with displayed size), same cell\n" + "=" * 100)
    days, evl = cell(R, "no", 10, 25, h="rec")
    v = [x for _, x in days]
    sel = pick(R, 10, 25)
    print(f"recorded rungs in window {len(R)}; in cell {len(sel)}; events {len(evl)}; close days {len(days)}: " +
          (f"net {f(statistics.fmean(v))}c, losing {sum(1 for x in v if x < 0)}" if v else "none"))
    for e in evl:
        print(f"   {e['event']} rungs {e['rungs']} net {f(e['net'], 1)}c mid {e['mid']:.1f} hit {e['hit']:.2f}")
    if sel:
        sz = sorted(r["ybs"] for r in sel)
        print(f"   displayed YES-bid size at the quote taken (what a NO buyer hits): median {statistics.median(sz):.0f}, min {sz[0]:.0f}")
    print("   NOT CHECKED: the fine near-close frames (none recorded yet), fills beyond the displayed depth, price impact, any minute other than the hourly candle close.")


if __name__ == "__main__":
    main()
