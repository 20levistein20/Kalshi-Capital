#!/usr/bin/env python3
"""P6 centre-lean, blind re-test: is the daily gold/silver ladders' "centre above the print" just the metal's own drift,
and is "buy NO on 10-25c rungs 6-8 h before the close" just a short-delta bet on down days?

Own engine (does NOT use scripts/cell.py or p6_hist_pit*.py). Read-only: data/ through engine.panel only.
Run:  python3 -I research/notes/code/p6_centre_lean_blind_2026-12-26.py > research/notes/p6_centre_lean_blind_2026-12-26.out.txt

What it uses and what it cannot know
  * Ladder quotes: panel.history_frames (Kalshi's hourly candles: yb/ya are the CLOSING best bid and ask of the hour,
    ONE quote an hour, sizes unknown = 0, no perps in those frames) up to 2026-12-19, plus the recorded frames
    (panel.frames, 30-minute, real sizes ignored here) after that. Same-timestamp duplicates: the recorded frame wins.
  * Settlement prints: panel.prints; results: panel.outcomes (binary only).
  * Perp reference: panel.perp_candles hourly closes (ts = period END). Perp units differ from the print's
    (gold /1000, silver /10, WTI /100, copper /1): a pure power-of-ten conversion fixed a priori and CHECKED below
    against the print at the close (the level basis perp-vs-print is reported, not removed).
  * Nothing after the reference time is used to build the reference; the print is the outcome.
Sign convention: Y = ln(print / reference) in bp. "Centre above the print" = Y negative.
Every statistic printed through stat() is counted as one look; the count and the design choices are printed at the end.
"""
import bisect
import collections
import math
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import fees as efees  # noqa: E402
from engine import panel  # noqa: E402

DATA = str(ROOT / "data")
ND = statistics.NormalDist()
LOOKS = []          # every statistic shown (hidden helper statistics are not counted)
CHECK = collections.Counter()

# series -> (perp ticker, perp->print scale)   (units fixed a priori; verified in section 0)
PERP = {"KXGOLDD": ("KXGOLDPERP", 1000.0), "KXSILVERD": ("KXSILVERPERP", 10.0),
        "KXWTI": ("KXWTIFUTURE", 100.0), "KXCOPPERD": ("KXCOPPERPERP", 1.0)}
SERIES = tuple(PERP)
METALS = ("KXGOLDD", "KXSILVERD")
PLACEBO = ("KXWTI", "KXCOPPERD")
HZ_DRIFT = (8, 24)
HZ_CELL = (6, 7, 8)
HZ_PROFILE = (4, 5, 6, 7, 8)       # profile of the same cell, shown for context only
BAND = (10.0, 25.0)               # YES mid in cents, from the claim
MIRROR_BAND = (75.0, 90.0)
HR = 3600.0


# ----------------------------------------------------------------------------------------------- generic helpers
def fee_c(p):
    """taker fee in cents per contract on a 100 lot: ceil(0.07 * 100 * p(1-p)) cents-of-dollars / 100 lots."""
    return math.ceil(7.0 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def check_fee():
    bad = 0
    for i in range(1, 100):
        p = i / 100.0
        if abs(fee_c(p) - efees.kalshi_fee(p, 100) * 100.0 / 100.0) > 1e-9:
            bad += 1
    return bad


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def stat(label, values, scale=1.0, unit="", show=True):
    """mean, sd, t (mean / (sd/sqrt n)) of one number per cluster; counted as one look."""
    v = [x * scale for x in values if x is not None and math.isfinite(x)]
    n = len(v)
    if not n:
        if show:
            print(f"  {label:<58s} n=0")
        return {"n": 0, "mean": None, "sd": None, "t": None}
    m = statistics.fmean(v)
    sd = statistics.stdev(v) if n > 1 else float("nan")
    t = m / (sd / math.sqrt(n)) if n > 2 and sd > 0 else float("nan")
    if show:
        LOOKS.append(label)
        print(f"  {label:<58s} n={n:<4d} mean={m:+9.2f}{unit} sd={sd:8.2f} se={sd / math.sqrt(n):7.2f} t={t:+6.2f}")
    return {"n": n, "mean": m, "sd": sd, "t": t, "se": sd / math.sqrt(n) if n > 1 else float("nan")}


def lag1(v):
    if len(v) < 5:
        return float("nan")
    a = np.array(v[:-1]) - np.mean(v)
    b = np.array(v[1:]) - np.mean(v)
    return float((a * b).sum() / math.sqrt((a * a).sum() * (b * b).sum()))


# ----------------------------------------------------------------------------------------------- data
def load():
    """lad[(series, event)] = {"close", "frames": {ts: (src, [(strike, yb, ya, id)])}} for ts within 26 h of the close."""
    lad = {}

    def take(fr, src):
        ts = fr.get("ts")
        if ts is None or not fr.get("ok", True):
            return
        per = {}
        for m in fr.get("markets") or []:
            s = m.get("series")
            if s not in PERP:
                continue
            c = m.get("close")
            if not c or c <= ts or c - ts > 26 * HR:
                continue
            st = m.get("strike") or {}
            if st.get("type") != "greater" or st.get("floor") is None:
                continue
            per.setdefault((s, m.get("event"), c), []).append((float(st["floor"]), m.get("yb"), m.get("ya"), m["id"]))
        for (s, ev, c), rows in per.items():
            rec = lad.setdefault((s, ev), {"close": c, "frames": {}})
            rec["frames"][ts] = (src, rows)

    for fr in panel.history_frames(DATA):
        take(fr, "hist")
    for fr in panel.frames(DATA):                 # recorded frames overwrite a same-timestamp candle frame
        take(fr, "rec")
    return lad


def binary_results():
    out = {}
    for mid, v in panel.outcomes(DATA).items():
        if isinstance(v, (list, tuple)) and v and v[0] in (0, 0.0, 1, 1.0):
            out[mid] = float(v[0])
    return out


# ----------------------------------------------------------------------------------------------- ladder centre
def pav_decreasing(ps):
    """isotonic (non-increasing in strike) fit by pool-adjacent-violators, unit weights."""
    blocks = []
    for p in ps:
        blocks.append([p, 1])
        while len(blocks) > 1 and blocks[-2][0] < blocks[-1][0]:
            b = blocks.pop()
            a = blocks.pop()
            blocks.append([(a[0] * a[1] + b[0] * b[1]) / (a[1] + b[1]), a[1] + b[1]])
    out = []
    for m, w in blocks:
        out += [m] * w
    return out


def ladder_centres(rows):
    """(interpolated median, lognormal-fit median) of one frame's ladder; None where not defined.
    rows: [(strike, yb, ya, id)]. P(above K) = mid of the YES quote. Needs yb and ya on a rung to use it."""
    pts = sorted((k, (yb + ya) / 2.0) for k, yb, ya, _ in rows if yb is not None and ya is not None and 0 < yb <= ya < 1)
    if len(pts) < 4:
        return None, None, None
    ks = [math.log(k) for k, _ in pts]
    ps = pav_decreasing([p for _, p in pts])
    med = None
    for i in range(1, len(ps)):
        if ps[i - 1] >= 0.5 > ps[i]:
            f = (ps[i - 1] - 0.5) / (ps[i - 1] - ps[i])
            med = math.exp(ks[i - 1] + f * (ks[i] - ks[i - 1]))
            break
    fit = [(ks[i], ND.inv_cdf(p)) for i, (_, p) in enumerate(pts) if 0.05 <= p <= 0.95]
    lnm, sig = None, None
    if len(fit) >= 3 and len({round(z, 6) for _, z in fit}) >= 3:
        x = np.array([z for _, z in fit])
        y = np.array([k for k, _ in fit])
        b, a = np.polyfit(x, y, 1)            # lnK = a + b z, z = (ln m - lnK)/sigma  => a = ln m, b = -sigma
        if b < 0:
            lnm, sig = float(a), float(-b)
    return med, (math.exp(lnm) if lnm is not None else None), sig


def frame_before(rec, tref, maxgap=HR):
    """newest frame with ts <= tref (+1 s) and tref - ts <= maxgap."""
    tss = sorted(rec["frames"])
    i = bisect.bisect_right(tss, tref + 1.0) - 1
    if i >= 0 and tref + 1.0 - tss[i] <= maxgap + 1.0:
        return tss[i]
    return None


def perp_at(cs, tref, maxgap=HR):
    """close of the newest hourly candle whose END <= tref (+1 s), within maxgap; cs = (ends, closes)."""
    ends, cl = cs
    i = bisect.bisect_right(ends, tref + 1.0) - 1
    if i >= 0 and tref + 1.0 - ends[i] <= maxgap + 1.0:
        return cl[i]
    return None


# ----------------------------------------------------------------------------------------------- main
def main():
    print("# P6 centre-lean blind test, run", time.strftime("%Y-%m-%d %H:%MZ", time.gmtime()))
    print(f"fee check vs engine.fees (99 prices): {check_fee()} mismatches")
    prints = panel.prints(DATA)
    res = binary_results()
    lad = load()
    cand = panel.perp_candles(DATA)
    pcs = {}
    for s, (tk, sc) in PERP.items():
        rows = cand.get(tk) or []
        pcs[s] = ([r[0] for r in rows], [r[4] * sc for r in rows])

    # events with a print, per series, sorted by close
    events = {s: [] for s in SERIES}
    for (s, ev), rec in lad.items():
        p = prints.get(ev)
        if p and p.get("v") and p["v"] > 0:
            events[s].append({"ev": ev, "close": rec["close"], "v": float(p["v"]), "day": day_of(rec["close"]), "rec": rec})
    for s in SERIES:
        events[s].sort(key=lambda e: e["close"])
        # one event per day per series is expected; flag otherwise
        dc = collections.Counter(e["day"] for e in events[s])
        dup = [d for d, c in dc.items() if c > 1]
        print(f"{s}: {len(events[s])} close days with a ladder and a print {events[s][0]['day']}..{events[s][-1]['day']}"
              f"; days with >1 event: {dup}")
        print(f"   perp {PERP[s][0]}: {len(pcs[s][0])} hourly candles {day_of(pcs[s][0][0]) if pcs[s][0] else None}.."
              f"{day_of(pcs[s][0][-1]) if pcs[s][0] else None}")
    print("Quote caveat: ladder quotes are hourly CLOSING bid/ask (candles) to 2026-12-19, 30-min recorded after; sizes unknown "
          "for the candle part; a taker fill at the touch is an ASSUMPTION.")

    # ------------------------------------------------------------------ 0. unit / basis check
    print("\n## 0. Perp units and basis at the close: ln(print / perp-at-close x scale), bp (level basis, NOT removed)")
    basis0 = {}
    for s in SERIES:
        vals = []
        for e in events[s]:
            pc = perp_at(pcs[s], e["close"])
            if pc:
                vals.append(math.log(e["v"] / pc))
        basis0[s] = vals
        stat(f"{s} ln(print/perp@close)", vals, 1e4, " bp")

    # ------------------------------------------------------------------ 1. model-free drift test
    print("\n## 1. Model-free drift test. Y = ln(print/ref) in bp; negative = reference above the print")
    print("   refs: LAD-INTERP = ladder interpolated median; LAD-LN = lognormal-fit median; PERP = hourly perp close;")
    print("   MOVE = ln(perp@close / perp@ref) (the metal's own move, no basis); LEAN = ln(LAD-INTERP/PERP) (what the ladder prices vs spot)")
    drift = {}                     # (series, h) -> per-day dicts
    for s in SERIES:
        for h in HZ_DRIFT:
            out = []
            for e in events[s]:
                tref = e["close"] - h * HR
                f = frame_before(e["rec"], tref)
                if f is None:
                    continue
                src, rows = e["rec"]["frames"][f]
                med, medln, sig = ladder_centres(rows)
                pr = perp_at(pcs[s], f)                # perp at the ladder frame's own time
                pc = perp_at(pcs[s], e["close"])
                d = {"day": e["day"], "close": e["close"], "ev": e["ev"], "tref": f, "dt": (e["close"] - f) / HR,
                     "v": e["v"], "med": med, "medln": medln, "sig": sig, "perp_ref": pr, "perp_close": pc}
                out.append(d)
            drift[(s, h)] = out

    # previous-print references (24 h exactly, no basis, whole sample): print_t / print_{t-1 day}
    pp24 = {}
    for s in SERIES:
        byclose = {e["close"]: e for e in events[s]}
        cl = sorted(byclose)
        o = {}
        for c in cl:
            for c0 in cl:
                if 22 * HR <= c - c0 <= 26 * HR:
                    o[c] = math.log(byclose[c]["v"] / byclose[c0]["v"])
        pp24[s] = o

    comp = {}                       # (series, h) -> lean numbers, for the summary table
    for s in SERIES:
        print(f"\n### {s}")
        # print-to-print
        stat(f"{s} 24h print-to-print ln(print_t/print_t-1d), whole sample", list(pp24[s].values()), 1e4, " bp")
        for h in HZ_DRIFT:
            D = drift[(s, h)]
            print(f"  -- horizon {h} h (ladder frame at close-{h}h, newest frame within 60 min before; median gap "
                  f"{statistics.median([d['dt'] for d in D]) - h if D else float('nan'):.2f} h)")
            yi = [math.log(d["v"] / d["med"]) for d in D if d["med"]]
            yl = [math.log(d["v"] / d["medln"]) for d in D if d["medln"]]
            sg = [d["sig"] for d in D if d["sig"]]
            r_i = stat(f"{s} h={h} Y vs LAD-INTERP median (all days)", yi, 1e4, " bp")
            r_l = stat(f"{s} h={h} Y vs LAD-LN median (all days)", yl, 1e4, " bp")
            if sg:
                print(f"     lognormal-fit sigma (ln units) median {statistics.median(sg):.4f} (a {h}-h sd of {statistics.median(sg) * 1e4:.0f} bp)")
            P = [d for d in D if d["perp_ref"] and d["perp_close"]]
            print(f"     perp available on {len(P)} of {len(D)} days")
            if P:
                ypr = [math.log(d["v"] / d["perp_ref"]) for d in P]
                mv = [math.log(d["perp_close"] / d["perp_ref"]) for d in P]
                ln_ = [math.log(d["med"] / d["perp_ref"]) for d in P if d["med"]]
                yi_p = [math.log(d["v"] / d["med"]) for d in P if d["med"]]
                stat(f"{s} h={h} Y vs LAD-INTERP, perp-days only", yi_p, 1e4, " bp")
                stat(f"{s} h={h} Y vs PERP (incl. basis)", ypr, 1e4, " bp")
                stat(f"{s} h={h} MOVE perp@close/perp@ref (no basis)", mv, 1e4, " bp")
                stat(f"{s} h={h} LEAN ln(LAD-INTERP/PERP)", ln_, 1e4, " bp")
            comp[(s, h)] = {"interp": r_i, "ln": r_l}

            # all-hours comparator on the same perp series, same span as the close days that have a perp reference
            ends, cl = pcs[s]
            if ends and P:
                t0 = min(d["tref"] for d in P)
                t1 = max(d["close"] for d in P)
                idx = {e_: i for i, e_ in enumerate(ends)}
                allw, wk = [], []
                for i, te in enumerate(ends):
                    if te < t0 or te + h * HR > t1:
                        continue
                    j = idx.get(te + h * HR)
                    if j is None:
                        continue
                    r = math.log(cl[j] / cl[i])
                    allw.append((te, r))
                    w0 = time.gmtime(te).tm_wday
                    w1 = time.gmtime(te + h * HR).tm_wday
                    if w0 <= 3 and w1 <= 3 and (w1 >= w0):     # both ends Mon-Thu, same or later weekday: no weekend inside
                        wk.append((te, r))
                # clusters = UTC start date
                def clus(w):
                    cc = collections.defaultdict(list)
                    for te, r in w:
                        cc[day_of(te)].append(r)
                    return [statistics.fmean(v) for v in cc.values()]
                a_all = stat(f"{s} h={h} ALL-HOURS mean {h}h perp return (windows {len(allw)}, clusters=start date)", clus(allw), 1e4, " bp")
                a_wk = stat(f"{s} h={h} INTRA-WEEK (Mon-Thu both ends) mean {h}h perp return (windows {len(wk)})", clus(wk), 1e4, " bp")
                mvv = [math.log(d["perp_close"] / d["perp_ref"]) for d in P]
                m = stat(f"{s} h={h} close-day windows (perp move to the print time)", mvv, 1e4, " bp", show=False)
                for nm, a in (("ALL-HOURS", a_all), ("INTRA-WEEK", a_wk)):
                    if a["n"] > 2 and m["n"] > 2:                      # stat() results are already in bp
                        se = math.sqrt(m["se"] ** 2 + a["se"] ** 2)
                        print(f"     close-day move minus {nm} mean = {m['mean'] - a['mean']:+8.2f} bp  (se {se:.2f}, t {(m['mean'] - a['mean']) / se:+.2f}; conservative: ignores overlap)")
                # the lean in drift units: how much of the ladder lean is what every h-hour window did
                lean = [-math.log(d["v"] / d["med"]) for d in P if d["med"]]
                if lean and a_all["n"] and a_wk["n"]:
                    ml = statistics.fmean(lean) * 1e4
                    print(f"     SUMMARY h={h}: ladder lean (centre above print, + = above) on perp-days {ml:+.1f} bp; a zero-drift centre would sit "
                          f"{-a_all['mean']:+.1f} bp above the print on average over ALL-HOURS windows ({-a_wk['mean']:+.1f} intra-week); "
                          f"excess lean = {ml + a_all['mean']:+.1f} bp (all-hours) / {ml + a_wk['mean']:+.1f} bp (intra-week)")
            # 24h print-to-print as the exact drift comparator (previous print is an exact 24h-earlier reference)
            if h == 24:
                pp = [(d, pp24[s].get(d["close"])) for d in D]
                pp = [(d, r) for d, r in pp if r is not None and d["med"]]
                if pp:
                    stat(f"{s} h=24 same days: ln(print_t/print_t-1d)", [r for _, r in pp], 1e4, " bp")
                    stat(f"{s} h=24 same days: ln(LAD-INTERP@24h / print_t-1d) (drift the ladder prices)",
                         [math.log(d["med"] / prints_prev(events[s], d)) for d, _ in pp if prints_prev(events[s], d)], 1e4, " bp")
                    stat(f"{s} h=24 same days: Y vs LAD-INTERP", [math.log(d["v"] / d["med"]) for d, _ in pp], 1e4, " bp")

    print("\n### GOLD+SILVER pooled (day-clustered: the two metals of a day averaged), Y vs LAD-INTERP, bp")
    for h in HZ_DRIFT:
        dd = collections.defaultdict(list)
        for s_ in METALS:
            for d in drift[(s_, h)]:
                if d["med"]:
                    dd[d["day"]].append(math.log(d["v"] / d["med"]))
        stat(f"GOLD+SILVER h={h} Y vs LAD-INTERP", [statistics.fmean(v) for v in dd.values()], 1e4, " bp")
        dd = collections.defaultdict(list)
        for s_ in METALS:
            for d in drift[(s_, h)]:
                if d["medln"]:
                    dd[d["day"]].append(math.log(d["v"] / d["medln"]))
        stat(f"GOLD+SILVER h={h} Y vs LAD-LN", [statistics.fmean(v) for v in dd.values()], 1e4, " bp")

    # ------------------------------------------------------------------ 2. the NO-on-10-25c cell, from first principles
    print("\n## 2. NO on YES-mid 10-25c, held to settlement; taker fee ceil(0.07*100*p(1-p)) per 100-lot at NO ask = 1 - YES bid")
    print("   one observation per rung at the NEWEST frame within +-30 min of the horizon; rungs -> event -> close day")

    def cell(s, h, side="no", band=BAND, hist_only=False):
        out = []
        for e in events[s]:
            c = e["close"]
            lo, hi = c - (h + 0.5) * HR - 1.0, c - (h - 0.5) * HR + 1.0
            tss = [t for t in e["rec"]["frames"] if lo <= t <= hi]
            if not tss:
                continue
            f = max(tss)
            src, rows = e["rec"]["frames"][f]
            nets, gross, prc, mids, fees, hits, sk = [], [], [], [], [], [], []
            for k, yb, ya, mid_id in rows:
                if yb is None or ya is None or not 0 < yb <= ya < 1:
                    continue
                mid = (yb + ya) * 50.0
                if not band[0] - 1e-9 <= mid <= band[1] + 1e-9:
                    continue
                pay = res.get(mid_id)
                if pay is None:
                    continue
                CHECK["rungs"] += 1
                CHECK["res_ne_print_gt_strike"] += int(pay != (1.0 if e["v"] > k else 0.0))
                if side == "no":
                    px, win = 1.0 - yb, 1.0 - pay
                else:
                    px, win = ya, pay
                fe = fee_c(px) / 1.0
                nets.append((win - px) * 100.0 - fe)
                gross.append((win - px) * 100.0)
                prc.append(px * 100.0)
                fees.append(fe)
                mids.append(mid)
                hits.append(win)
                sk.append(k)
            if nets:
                out.append({"series": s, "ev": e["ev"], "day": e["day"], "close": c, "net": statistics.fmean(nets),
                            "gross": statistics.fmean(gross), "px": statistics.fmean(prc), "fee": statistics.fmean(fees),
                            "hit": statistics.fmean(hits), "rungs": len(nets), "f": f, "src": src, "mid": statistics.fmean(mids)})
        return out

    def by_day(evs, key="net"):
        dd = collections.defaultdict(list)
        for e in evs:
            dd[e["day"]].append(e[key])
        return {d: statistics.fmean(v) for d, v in sorted(dd.items())}

    def report_cell(tag, evs, detail=True):
        dd = by_day(evs)
        vals = list(dd.values())
        r = stat(f"{tag} net c/contract, close-day clusters", vals, 1.0, "c")
        if not vals:
            return r, dd
        days = list(dd)
        lost = sum(1 for v in vals if v < 0)
        gr = statistics.fmean(by_day(evs, "gross").values())
        h1, h2 = vals[: len(vals) // 2], vals[len(vals) // 2:]
        a, b = stat(f"{tag}  first half ({days[0]}..{days[len(h1) - 1]})", h1, 1.0, "c", show=False), stat(f"{tag}  second half ({days[len(h1)]}..{days[-1]})", h2, 1.0, "c", show=False)
        if detail:
            print(f"      losing days {lost}/{len(vals)}; gross (pre-fee) {gr:+.2f}c; fee {statistics.fmean(by_day(evs, 'fee').values()):.2f}c; "
                  f"mean price paid {statistics.fmean(by_day(evs, 'px').values()):.1f}c; hit {statistics.fmean(by_day(evs, 'hit').values()):.3f}; "
                  f"rungs/event {statistics.fmean([e['rungs'] for e in evs]):.1f}; lag-1 autocorr of the daily series {lag1(vals):+.2f}")
            print(f"      halves: first n={a['n']} mean {a['mean']:+.2f}c t {a['t']:+.2f} | second n={b['n']} mean {b['mean']:+.2f}c t {b['t']:+.2f}")
        return r, dd

    cells = {}
    print("\n### 2a. headline cell (NO, YES-mid 10-25c) at 6, 7, 8 h: per metal and pooled (metals pooled: events of a day averaged)")
    for h in HZ_CELL:
        print(f"\n-- h = {h}")
        for s in METALS:
            evs = cell(s, h)
            cells[(s, h)] = evs
            report_cell(f"{s} NO10-25 h={h}", evs)
        pooled = cells[("KXGOLDD", h)] + cells[("KXSILVERD", h)]
        report_cell(f"GOLD+SILVER NO10-25 h={h}", pooled)
        srcs = collections.Counter(e["src"] for e in pooled)
        print(f"      frame source of the events: {dict(srcs)}")

    print("\n### 2b. profile of the same cell at other horizons (gold+silver pooled), for stability only")
    for h in HZ_PROFILE:
        if h in HZ_CELL:
            continue
        evs = []
        for s in METALS:
            evs += cell(s, h)
        report_cell(f"GOLD+SILVER NO10-25 h={h}", evs, detail=False)

    print("\n### 2c. mirror cell: YES at the ask on YES-mid 75-90c (a width error pays on both sides)")
    for h in HZ_CELL:
        evs = []
        for s in METALS:
            evs += cell(s, h, side="yes", band=MIRROR_BAND)
        report_cell(f"GOLD+SILVER YES75-90 h={h}", evs)

    # ------------------------------------------------------------------ 3. condition on the day's move
    print("\n## 3. Does the cell only pay on down days?  Day P&L against the metal's move")
    print("   move proxies (each in bp, one per metal-day): P8 = ln(print/perp@close-8h) [perp-days only];")
    print("   PP24 = ln(print_t/print_t-1d) [full sample, exact 24 h, no basis]; SURP = ln(print/ladder-median at the cell horizon) [full sample;")
    print("   MECHANICAL: it is the outcome relative to the very ladder that set the strikes, so its split and its intercept prove nothing; shown only for completeness]")

    def moves(s, h):
        """{event id: {proxy: value}} for the events of series s, horizon h (the cell's horizon for SURP)."""
        out = {}
        D8 = {d["ev"]: d for d in drift[(s, 8)]}
        for e in events[s]:
            d8 = D8.get(e["ev"])
            m = {}
            if d8 and d8["perp_ref"]:
                m["P8"] = math.log(e["v"] / d8["perp_ref"])
            if e["close"] in pp24[s]:
                m["PP24"] = pp24[s][e["close"]]
            f = frame_before(e["rec"], e["close"] - h * HR)
            if f is not None:
                med = ladder_centres(e["rec"]["frames"][f][1])[0]
                if med:
                    m["SURP"] = math.log(e["v"] / med)
            out[e["ev"]] = m
        return out

    def ols_cluster(x, y, cl):
        x, y = np.array(x), np.array(y)
        X = np.column_stack([np.ones(len(x)), x])
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        u = y - X @ beta
        XtXi = np.linalg.inv(X.T @ X)
        meat = np.zeros((2, 2))
        for g in set(cl):
            ix = [i for i, c in enumerate(cl) if c == g]
            sg = (X[ix] * u[ix, None]).sum(axis=0)
            meat += np.outer(sg, sg)
        G = len(set(cl))
        V = XtXi @ meat @ XtXi * (G / (G - 1.0))
        se = np.sqrt(np.diag(V))
        return beta, se

    def cond(tag, series_list, h, evs_by_series):
        mv = {s: moves(s, h) for s in series_list}
        for proxy in ("P8", "PP24", "SURP"):
            rows = []                        # (day, move_bp, net_c, series)
            for s in series_list:
                for e in evs_by_series[s]:
                    v = mv[s].get(e["ev"], {}).get(proxy)
                    if v is not None:
                        rows.append((e["day"], v * 1e4, e["net"], s))
            if len(rows) < 8:
                print(f"  {tag} h={h} move={proxy}: only {len(rows)} metal-days, skipped")
                continue
            # median split per series (own median) ; pooled groups clustered by day
            grp = {"above median": collections.defaultdict(list), "below median": collections.defaultdict(list),
                   "move >= 0 (up or flat)": collections.defaultdict(list), "move < 0": collections.defaultdict(list)}
            for s in series_list:
                rs = [r for r in rows if r[3] == s]
                if not rs:
                    continue
                med = statistics.median([r[1] for r in rs])
                for d, m, n, _ in rs:
                    grp["above median" if m > med else "below median"][d].append(n)
                    grp["move >= 0 (up or flat)" if m >= 0 else "move < 0"][d].append(n)
            print(f"  {tag} h={h} move={proxy}: {len(rows)} metal-days; median move per series " +
                  ", ".join(f"{s} {statistics.median([r[1] for r in rows if r[3] == s]):+.0f}bp" for s in series_list if any(r[3] == s for r in rows)))
            for g, dd in grp.items():
                stat(f"     {g}", [statistics.fmean(v) for v in dd.values()], 1.0, "c")
            b, se = ols_cluster([r[1] for r in rows], [r[2] for r in rows], [r[0] for r in rows])
            LOOKS.append(f"OLS {tag} h={h} {proxy}")
            print(f"     OLS net = a + b*move(bp): a (net at zero move) = {b[0]:+.2f}c (t {b[0] / se[0]:+.2f}); b = {b[1] * 100:+.2f}c per 100 bp (t {b[1] / se[1]:+.2f}); day-clustered SE")

    for h in HZ_CELL:
        print(f"\n-- metals pooled, h = {h}")
        cond("GOLD+SILVER", METALS, h, {s: cells[(s, h)] for s in METALS})
    print("\n-- quartiles of the day's perp 8 h move (gold+silver, h=6): mean cell net by quartile (metal-days)")
    mv = {s: moves(s, 6) for s in METALS}
    rows = [(mv[s][e["ev"]].get("P8"), e["net"], s) for s in METALS for e in cells[(s, 6)] if mv[s].get(e["ev"], {}).get("P8") is not None]
    if len(rows) >= 12:
        rows.sort()
        q = len(rows) // 4
        for i in range(4):
            sl = rows[i * q:(i + 1) * q] if i < 3 else rows[3 * q:]
            LOOKS.append(f"quartile {i}")
            print(f"     Q{i + 1}: n={len(sl):3d} move {statistics.fmean([r[0] for r in sl]) * 1e4:+7.0f} bp  mean net {statistics.fmean([r[1] for r in sl]):+7.2f}c")

    # ------------------------------------------------------------------ 4. placebo with the same code
    print("\n## 4. Placebo: the same code on KXWTI (settles 2:30 PM ET) and KXCOPPERD")
    print("\n### 4a. centre lean (section 1 numbers, repeated above per series) and the cell:")
    for h in HZ_CELL:
        print(f"\n-- h = {h}")
        pl = []
        for s in PLACEBO:
            evs = cell(s, h)
            cells[(s, h)] = evs
            report_cell(f"{s} NO10-25 h={h}", evs)
            pl += evs
        report_cell(f"WTI+COPPER NO10-25 h={h}", pl)
    print("\n### 4b. placebo mirror cell (YES 75-90)")
    for h in HZ_CELL:
        evs = []
        for s in PLACEBO:
            evs += cell(s, h, side="yes", band=MIRROR_BAND)
        report_cell(f"WTI+COPPER YES75-90 h={h}", evs, detail=False)
    print("\n### 4c. placebo conditioning on the move")
    for h in HZ_CELL:
        print(f"\n-- placebo pooled, h = {h}")
        cond("WTI+COPPER", PLACEBO, h, {s: cells[(s, h)] for s in PLACEBO})

    print(f"\nconsistency check on every rung scored above: {CHECK['rungs']} rung-observations, result != (print > strike) on {CHECK['res_ne_print_gt_strike']}")
    # ------------------------------------------------------------------ 5. counts
    print("\n## 5. Variations looked at")
    print(f"statistics shown (stat() lines, OLS lines, quartile lines): {len(LOOKS)}")
    print("design choices fixed before looking (not tuned): band 10-25 and horizons 6/7/8 from the claim; drift horizons 8/24;")
    print("  median by interpolation AND lognormal fit (2 centre definitions, both shown); perp scale = power of ten; "
          "fee = ceil(0.07 q p (1-p)); frame = newest within +-30 min; no spread filter; mirror band 75-90 (reflection of 10-25 shifted by the claim's 'about 75-90');")
    print("  horizon profile 4,5 added for stability only (context for the note's 4 h -1.94c and 5 h +2.77c).")
    print("  3 conditioning proxies (P8, PP24, SURP) x 2 sign/median splits x 3 horizons, plus OLS; all shown above.")


def prints_prev(evs, d):
    """print of the event closing 22-26 h before d['close'] (None when absent)."""
    for e in evs:
        if 22 * HR <= d["close"] - e["close"] <= 26 * HR:
            return e["v"]
    return None


if __name__ == "__main__":
    main()
