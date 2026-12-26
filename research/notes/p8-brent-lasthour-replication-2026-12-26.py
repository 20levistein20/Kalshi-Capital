#!/usr/bin/env python3
"""Blind replication of the Brent last-hour shoulder cell (written without scripts/cell.py or the notes).

Run from the repo root:  python3 -I research/notes/p8-brent-lasthour-replication-2026-12-26.py
Deterministic, no randomness. Reads only through engine.panel (data/ is read-only) and engine.fees.

Definitions (fixed before looking at any result):
  * universe  : strike type 'greater', binary outcome (payout exactly 0.0 or 1.0), both yb and ya present.
  * observation: per rung, the NEWEST frame whose time to that market's `close` h = (close-ts)/3600 satisfies
                 lo <= h <= hi; the observation is dropped if that frame is one-sided (no fall-back to an older
                 frame). Sensitivity: newest TWO-SIDED frame, and the lower-open window lo < h <= hi.
  * cell      : YES mid (yb+ya)/2 in [0.10,0.25) and spread ya-yb <= 0.05 (small epsilon for float noise).
  * NO trade  : net = (1 if YES lost else 0) - (1-yb) - fee ; MIRROR: net = (1 if YES won else 0) - ya - fee,
                fee = engine.fees.kalshi_fee(px, 100, 1.0)/100 on the traded price (100 lot).
  * aggregation: rungs of one event are averaged (one bet); events closing the same UTC calendar day are averaged
                 (one day). t = mean/(sd/sqrt(n)) of the daily means, sd with ddof=1.
  * halves    : close days sorted; first half = first n//2 days, second half = the rest.
History (hourly candle) frames and recorded frames are never mixed.
"""
import math
import os
import statistics as st
import sys
import time
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from engine import panel  # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

DATA = "data"
EPS = 1e-9
SERIES = ("KXBRENTD", "KXWTI")
WINDOWS = {"A": (0.5, 1.5), "B": (1.5, 2.5), "C": (2.5, 3.5), "D": (5.5, 6.5)}
BAND_NO = (0.10, 0.25)
BAND_YES = (0.75, 0.90)
MAXSPREAD = 0.05


def utc(t):
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(t))


def day(t):
    return time.strftime("%Y-%m-%d", time.gmtime(t))


def fee100(px):
    return kalshi_fee(round(px, 6), 100, 1.0) / 100.0


def two_sided(m):
    return m.get("yb") is not None and m.get("ya") is not None


def mean(x):
    return sum(x) / len(x) if x else float("nan")


def pb_cdf(ps, k, upper=False):
    """Exact Poisson-binomial: P(X<=k) (or P(X>=k) if upper) for independent Bernoulli(p_i)."""
    dist = [1.0]
    for p in ps:
        new = [0.0] * (len(dist) + 1)
        for i, q in enumerate(dist):
            new[i] += q * (1 - p)
            new[i + 1] += q * p
        dist = new
    return sum(dist[k:]) if upper else sum(dist[: k + 1])


def tstat(x):
    n = len(x)
    if n < 2:
        return float("nan")
    sd = st.stdev(x)
    return mean(x) / (sd / math.sqrt(n)) if sd > 0 else float("nan")


# ----------------------------------------------------------------------------------- observation picking
def collect(frames, series_set, out):
    """Single pass. Returns obs[series][win][variant][market id] = (h, ts, rec).
    variants: 'new' newest frame in [lo,hi]; 'ts2' newest two-sided frame in [lo,hi]; 'open' newest frame in (lo,hi]."""
    obs = {s: {w: {"new": {}, "ts2": {}, "open": {}} for w in WINDOWS} for s in series_set}
    stat = Counter()
    for fr in frames:
        ts = fr["ts"]
        seen = set()
        for m in fr["markets"]:
            s = m.get("series")
            if s not in series_set:
                continue
            if m["id"] in seen:
                stat["dup_market_in_frame"] += 1
                continue
            seen.add(m["id"])
            h = round((m["close"] - ts) / 3600.0, 9)
            for w, (lo, hi) in WINDOWS.items():
                if lo <= h <= hi:
                    d = obs[s][w]
                    cur = d["new"].get(m["id"])
                    if cur is None or h < cur[0]:
                        d["new"][m["id"]] = (h, ts, m)
                    if two_sided(m):
                        cur = d["ts2"].get(m["id"])
                        if cur is None or h < cur[0]:
                            d["ts2"][m["id"]] = (h, ts, m)
                if lo < h <= hi:
                    d = obs[s][w]["open"]
                    cur = d.get(m["id"])
                    if cur is None or h < cur[0]:
                        d[m["id"]] = (h, ts, m)
    return obs, stat


# ----------------------------------------------------------------------------------- cell evaluation
def cell_rows(obsmap, outc, side, band, closed="left", strict_spread=False):
    """Rows for every rung in the cell: dicts with event, close, strike, yb, ya, mid, res, net, sizes."""
    rows = []
    for mid_id, (h, ts, m) in obsmap.items():
        if m.get("strike", {}).get("type") != "greater" or not two_sided(m):
            continue
        o = outc.get(mid_id)
        if not o or o[0] not in (0.0, 1.0):
            continue
        yb, ya = round(m["yb"], 6), round(m["ya"], 6)
        mid = (yb + ya) / 2.0
        if closed == "left":
            inband = band[0] - EPS <= mid < band[1] - EPS      # [lo, hi) : the spec
        else:
            inband = band[0] + EPS < mid <= band[1] + EPS      # (lo, hi] : mirror-image edges
        wide = (ya - yb >= MAXSPREAD - EPS) if strict_spread else (ya - yb > MAXSPREAD + EPS)
        if not inband or wide:
            continue
        res = o[0]
        if side == "no":
            px = round(1.0 - yb, 6)
            net = (1.0 if res == 0.0 else 0.0) - px - fee100(px)
            size = m.get("ybs")
        else:
            px = ya
            net = (1.0 if res == 1.0 else 0.0) - px - fee100(px)
            size = m.get("yas")
        rows.append({"id": mid_id, "event": m["event"], "close": m["close"], "strike": m["strike"].get("floor"),
                     "yb": yb, "ya": ya, "mid": mid, "res": res, "net": net, "px": px, "h": h, "ts": ts,
                     "size": size, "ybs": m.get("ybs"), "yas": m.get("yas"), "volh": m.get("volh"),
                     "last": m.get("last")})
    return rows


def aggregate(rows):
    ev = defaultdict(list)
    for r in rows:
        ev[r["event"]].append(r)
    evs = []
    for e, rs in ev.items():
        evs.append({"event": e, "close": rs[0]["close"], "rows": sorted(rs, key=lambda r: r["strike"]),
                    "net": mean([r["net"] for r in rs]), "mid": mean([r["mid"] for r in rs]),
                    "hit": mean([r["res"] for r in rs])})
    evs.sort(key=lambda x: x["close"])
    days = defaultdict(list)
    for e in evs:
        days[day(e["close"])].append(e)
    dl = [{"day": d, "net": mean([e["net"] for e in es]), "events": es} for d, es in sorted(days.items())]
    return evs, dl


def split_halves(dl):
    n = len(dl)
    return dl[: n // 2], dl[n // 2:]


def fmt_c(x):
    return "   nan" if x != x else f"{x * 100:+7.2f}"


def summarize(label, rows, side, detail=True, out=print):
    evs, dl = aggregate(rows)
    out(f"--- {label}")
    if not rows:
        out("    no rungs")
        return {"n_ev": 0}
    nets_e = [e["net"] for e in evs]
    nets_d = [d["net"] for d in dl]
    pooled = [r["net"] for r in rows]
    losing_days = [d for d in dl if d["net"] < 0]
    losing_ev = [e for e in evs if e["net"] < 0]
    hit_e = mean([e["hit"] for e in evs])
    mid_e = mean([e["mid"] for e in evs])
    hit_r = mean([r["res"] for r in rows])
    mid_r = mean([r["mid"] for r in rows])
    out(f"    events={len(evs)} rungs={len(rows)} close_days={len(dl)}   (rungs/event mean {len(rows) / len(evs):.2f})")
    out(f"    YES hit rate vs mean YES mid: rung-pooled {hit_r * 100:.2f}% vs {mid_r * 100:.2f}% | event-averaged "
        f"{hit_e * 100:.2f}% vs {mid_e * 100:.2f}%   (avg price paid {mean([r['px'] for r in rows]) * 100:.2f}c, "
        f"avg fee {mean([fee100(r['px']) for r in rows]) * 100:.2f}c)")
    out(f"    mean net c/contract: by event {mean(nets_e) * 100:+.2f} | by close day {mean(nets_d) * 100:+.2f} | "
        f"rung-pooled {mean(pooled) * 100:+.2f}")
    ps = [r["mid"] for r in rows]
    k = int(round(sum(r["res"] for r in rows)))
    if side == "no":
        out(f"    exact test (rungs independent, p=own YES mid): YES hits {k}, expected {sum(ps):.2f}; P(X<={k}) = {pb_cdf(ps, k):.4f}")
    else:
        out(f"    exact test (rungs independent, p=own YES mid): YES hits {k}, expected {sum(ps):.2f}; P(X>={k}) = {pb_cdf(ps, k, True):.4f}")
    sd = st.stdev(nets_d) if len(nets_d) > 1 else float("nan")
    out(f"    daily: sd {sd * 100:.2f}c  t={tstat(nets_d):+.2f} (n={len(nets_d)})   losing days {len(losing_days)}/{len(dl)}"
        f"   losing events {len(losing_ev)}/{len(evs)}   best day {max(nets_d) * 100:+.1f}c worst day {min(nets_d) * 100:+.1f}c")
    h1, h2 = split_halves(dl)
    for nm, hh in (("first half ", h1), ("second half", h2)):
        if hh:
            v = [d["net"] for d in hh]
            out(f"    {nm}: {hh[0]['day']}..{hh[-1]['day']} days={len(hh)} mean {mean(v) * 100:+.2f}c t={tstat(v):+.2f} "
                f"losing {sum(1 for x in v if x < 0)}")
    if losing_ev:
        out("    LOSING EVENTS (event mean net < 0):")
        for e in losing_ev:
            out(f"      {utc(e['close'])} {e['event']}: event net {e['net'] * 100:+.2f}c, {len(e['rows'])} rungs, "
                f"YES hit {e['hit'] * 100:.0f}%")
            for r in e["rows"]:
                out(f"         strike {r['strike']:>7} yb {r['yb']:.2f} ya {r['ya']:.2f} h={r['h']:.2f} ts={utc(r['ts'])} "
                    f"res {r['res']:.0f} net {r['net'] * 100:+.1f}c")
    if detail:
        out("    per event (date UTC close | rungs | mean YES mid | YES hit | net c):")
        for e in evs:
            out(f"      {utc(e['close'])} {e['event'][2:]:<22} n={len(e['rows']):>2} mid {e['mid'] * 100:5.1f} hit {e['hit'] * 100:5.1f} "
                f"net {e['net'] * 100:+7.2f}")
    return {"n_ev": len(evs), "mean_day": mean(nets_d), "t": tstat(nets_d)}


def compact(label, rows, out=print):
    evs, dl = aggregate(rows)
    if not rows:
        out(f"    {label:<34} no rungs")
        return
    nd = [d["net"] for d in dl]
    h1, h2 = split_halves(dl)
    m1 = mean([d["net"] for d in h1]) * 100 if h1 else float("nan")
    m2 = mean([d["net"] for d in h2]) * 100 if h2 else float("nan")
    out(f"    {label:<34} ev={len(evs):>3} rungs={len(rows):>3} days={len(dl):>3} hit {mean([r['res'] for r in rows]) * 100:5.1f}% "
        f"mid {mean([r['mid'] for r in rows]) * 100:5.1f}% | net/event {mean([e['net'] for e in evs]) * 100:+6.2f} "
        f"net/day {mean(nd) * 100:+6.2f} t={tstat(nd):+5.2f} lose {sum(1 for x in nd if x < 0)}/{len(nd)} | "
        f"halves {m1:+6.2f}/{m2:+6.2f}")


# ----------------------------------------------------------------------------------- drift
def drift(obsB, obsA, outc, require_band, label, out=print):
    """YES-mid change of the same rung, late frame (window A) minus early frame (window B), in cents.
    require_band='B': rungs in the band, two-sided, spread<=.05 at the EARLY frame (no look-ahead selection);
    require_band='A': rungs in the cell at the LATE frame (selected on the late value)."""
    ev = defaultdict(list)
    lost = Counter()
    for mid_id, (hb, tb, mb) in obsB.items():
        a = obsA.get(mid_id)
        if require_band == "B" and two_sided(mb):
            mm = (mb["yb"] + mb["ya"]) / 2.0
            if BAND_NO[0] - EPS <= mm < BAND_NO[1] - EPS and mb["ya"] - mb["yb"] <= MAXSPREAD + EPS:
                lost["early_in_band"] += 1
                if a is None:
                    lost["no_late_frame"] += 1
                elif not two_sided(a[2]):
                    lost["late_one_sided"] += 1
        if a is None or not two_sided(mb) or not two_sided(a[2]):
            continue
        o = outc.get(mid_id)
        if not o or o[0] not in (0.0, 1.0):
            continue
        m_early = (mb["yb"] + mb["ya"]) / 2.0
        m_late = (a[2]["yb"] + a[2]["ya"]) / 2.0
        ref = (mb, m_early) if require_band == "B" else (a[2], m_late)
        rm, rmid = ref
        if not (BAND_NO[0] - EPS <= rmid < BAND_NO[1] - EPS) or rm["ya"] - rm["yb"] > MAXSPREAD + EPS:
            continue
        ev[mb["event"]].append((m_late - m_early) * 100.0)
    closes = {}
    for mid_id, (hb, tb, mb) in obsB.items():
        closes[mb["event"]] = mb["close"]
    out(f"--- {label}")
    if lost:
        out(f"    early-frame rungs in band: {lost['early_in_band']}; with no late frame {lost['no_late_frame']}, late frame one-sided {lost['late_one_sided']} (these cannot be measured)")
    if not ev:
        out("    no pairs")
        return
    rows = sorted(ev.items(), key=lambda kv: closes[kv[0]])
    em = [mean(v) for _, v in rows]
    emed = [st.median(v) for _, v in rows]
    allv = [x for _, v in rows for x in v]
    out(f"    events={len(rows)} pairs={len(allv)} | mean over events: mean {mean(em):+.2f}c median-of-event-medians {st.median(emed):+.2f}c"
        f" | pooled rungs: mean {mean(allv):+.2f}c median {st.median(allv):+.2f}c | events with mean<0: {sum(1 for x in em if x < 0)}/{len(em)}")
    for e, v in rows:
        out(f"      {utc(closes[e])} {e[2:]:<22} n={len(v):>2} mean {mean(v):+6.2f}c median {st.median(v):+6.2f}c")


# ----------------------------------------------------------------------------------- report per sample
def report(sample, obs, outc, series, out=print):
    o = obs[series]
    out("")
    out("=" * 118)
    out(f"{sample.upper()} FRAMES | {series}")
    out("=" * 118)
    n_obs = {w: len(o[w]["new"]) for w in WINDOWS}
    out(f"rung observations (any quote state) by window: {n_obs}")
    for w, (lo, hi) in WINDOWS.items():
        rows_all = []
        for mid_id, (h, ts, m) in o[w]["new"].items():
            rows_all.append((m, h))
        one = sum(1 for m, h in rows_all if not two_sided(m))
        out(f"  window {w} [{lo},{hi}]h: obs {len(rows_all)}  one-sided/dropped {one}  h values seen "
            f"{sorted(Counter(round(h, 2) for m, h in rows_all).items())[:6]}")
    out("")
    out(f"## PRIMARY: buy NO, YES mid in [0.10,0.25), spread<=0.05, window A (0.5-1.5h before close)")
    rows = cell_rows(o["A"]["new"], outc, "no", BAND_NO)
    summarize("NO cell, window A", rows, "no", True, out)
    if sample == "history":
        z = [r for r in rows if not r["volh"]]
        out(f"    quotes taken from an hour with no trade (volh 0/None): {len(z)}/{len(rows)}")
    elif rows:
        out(f"    displayed YES-bid size at obs (contracts we would hit): mean {mean([r['ybs'] for r in rows]):.1f} "
            f"median {st.median([r['ybs'] for r in rows]):.1f} min {min(r['ybs'] for r in rows):.0f}")
    out("")
    out(f"## MIRROR: buy YES at ya, YES mid in [0.75,0.90), spread<=0.05, window A")
    rowsm = cell_rows(o["A"]["new"], outc, "yes", BAND_YES)
    summarize("MIRROR cell, window A", rowsm, "yes", True, out)
    out("")
    out("## Other horizons (NO cell, same band/spread) and mirror, compact lines")
    for w in "ABCD":
        lo, hi = WINDOWS[w]
        compact(f"NO   {lo}-{hi}h", cell_rows(o[w]["new"], outc, "no", BAND_NO), out)
        compact(f"MIR  {lo}-{hi}h", cell_rows(o[w]["new"], outc, "yes", BAND_YES), out)
    out("")
    out("## Sensitivity of the primary cell to the observation rule (NO cell / mirror, window A)")
    for var, nm in (("new", "newest frame (primary)"), ("ts2", "newest TWO-SIDED frame"), ("open", "lower-open window (0.5,1.5]")):
        compact(f"NO  {nm}", cell_rows(o["A"][var], outc, "no", BAND_NO), out)
        compact(f"MIR {nm}", cell_rows(o["A"][var], outc, "yes", BAND_YES), out)
    out("")
    out("## Sensitivity to the band edges / spread rule (window A)")
    for nm, kw in (("band (lo,hi] instead of [lo,hi)", {"closed": "right"}), ("spread < 5c strictly", {"strict_spread": True})):
        compact(f"NO  {nm}", cell_rows(o["A"]["new"], outc, "no", BAND_NO, **kw), out)
        compact(f"MIR {nm}", cell_rows(o["A"]["new"], outc, "yes", BAND_YES, **kw), out)
    out("")
    out("## Drift of the YES mid into the close (late frame = window A, early frame = window B), cents")
    drift(o["B"]["new"], o["A"]["new"], outc, "B", "rungs in band [0.10,0.25) & spread<=0.05 at the EARLY (1.5-2.5h) frame (no look-ahead)", out)
    drift(o["B"]["new"], o["A"]["new"], outc, "A", "rungs in the CELL at the LATE (0.5-1.5h) frame (selected on the late value: biased toward 'no drift' by construction)", out)


# ----------------------------------------------------------------------------------- recorded Brent book
def recent_events(series, nlast=5):
    """The nlast most recent events of `series` in the recorded frames, with the frames of the 0.5-1.5h window."""
    ev = {}
    for fr in panel.frames(DATA):
        for m in fr["markets"]:
            if m.get("series") != series:
                continue
            e = ev.setdefault(m["event"], {"close": m["close"], "frames": defaultdict(dict), "rungs": set()})
            e["rungs"].add(m["id"])
            e["frames"][fr["ts"]][m["id"]] = m
    evs = sorted(ev.items(), key=lambda kv: kv[1]["close"])[-nlast:]
    return evs


def recorded_book(out=print):
    out("")
    out("=" * 118)
    out("RECORDED BOOKS: the most recent Brent events, rungs ever in the NO band (mid in [0.10,0.25), spread<=0.05, two-sided)"
        " inside the 0.5-1.5h window")
    out("=" * 118)
    outc = panel.outcomes(DATA)
    for e, d in recent_events("KXBRENTD", 5):
        lo, hi = WINDOWS["A"]
        wf = sorted(ts for ts in d["frames"] if lo <= round((d["close"] - ts) / 3600.0, 9) <= hi)
        out(f"{e} close {utc(d['close'])} UTC: rungs ever quoted {len(d['rungs'])}, frames in window {len(wf)}, "
            f"first frame at {utc(min(d['frames'])) if d['frames'] else '-'} last {utc(max(d['frames']))}")
        if not wf:
            out("    (the 0.5-1.5h window has not been reached by any recorded frame yet)")
            continue
        ever, last_in = [], []
        for rid in sorted(d["rungs"]):
            hits = []
            for ts in wf:
                m = d["frames"][ts].get(rid)
                if m and two_sided(m):
                    mid = (m["yb"] + m["ya"]) / 2.0
                    if BAND_NO[0] - EPS <= mid < BAND_NO[1] - EPS and m["ya"] - m["yb"] <= MAXSPREAD + EPS:
                        hits.append((ts, m))
            if hits:
                ever.append((rid, hits))
        lastf = d["frames"][wf[-1]]
        for rid, m in lastf.items():
            if two_sided(m):
                mid = (m["yb"] + m["ya"]) / 2.0
                if BAND_NO[0] - EPS <= mid < BAND_NO[1] - EPS and m["ya"] - m["yb"] <= MAXSPREAD + EPS:
                    last_in.append(rid)
        in_band_any_spread = sum(1 for rid, m in lastf.items() if two_sided(m) and BAND_NO[0] - EPS <= (m["yb"] + m["ya"]) / 2 < BAND_NO[1] - EPS)
        out(f"    rungs ever in the cell inside the window: {len(ever)} | in the cell at the newest window frame: {len(last_in)} | "
            f"two-sided in band at newest frame ignoring spread: {in_band_any_spread}")
        for rid, hits in ever:
            o = outc.get(rid)
            out(f"      {rid.split('-')[-1]:>8} result {None if not o else o[0]}")
            for ts, m in hits:
                out(f"         {utc(ts)} h={(d['close'] - ts) / 3600.0:.2f} yb {m['yb']:.2f} ya {m['ya']:.2f} ybs {m.get('ybs')} yas {m.get('yas')} "
                    f"(NO bought at {1 - m['yb']:.2f} would hit YES bid size {m.get('ybs')})")
        # what the whole ladder looked like at the newest frame in the window
        out(f"    ladder at newest window frame {utc(wf[-1])} (h={(d['close'] - wf[-1]) / 3600.0:.2f}):")
        for rid, m in sorted(lastf.items(), key=lambda kv: kv[1]["strike"].get("floor") or 0):
            o = outc.get(rid)
            out(f"         strike {m['strike'].get('floor'):>6} yb {m.get('yb')} ya {m.get('ya')} ybs {m.get('ybs')} yas {m.get('yas')} res {None if not o else o[0]}")


# ----------------------------------------------------------------------------------- data checks
def data_checks(out=print):
    out("=" * 118)
    out("DATA CHECKS")
    out("=" * 118)
    hm = panel.history_markets(DATA)
    outc = panel.outcomes(DATA)
    for s in SERIES:
        ms = {k: v for k, v in hm.items() if v["m"].get("series") == s}
        evd = defaultdict(list)
        for k, v in ms.items():
            evd[v["m"]["event"]].append(v)
        out(f"{s}: history events {len(evd)}, rungs {len(ms)}, strike types {dict(Counter(v['m']['strike']['type'] for v in ms.values()))}, "
            f"results {dict(Counter(v['res'] for v in ms.values()))}")
        out(f"   close time-of-day UTC: {dict(Counter(utc(v['m']['close'])[11:] for v in ms.values()))}  first {utc(min(v['m']['close'] for v in ms.values()))} last {utc(max(v['m']['close'] for v in ms.values()))}")
        evs_close = sorted((vs[0]["m"]["close"], e, len(vs)) for e, vs in evd.items())
        chg = []
        prev = None
        for c, e, n in evs_close:
            tod = utc(c)[11:]
            if prev is not None and tod != prev:
                chg.append((utc(c)[:10], prev, tod))
            prev = tod
        out(f"   close time-of-day changes between consecutive events: {chg}")
        out(f"   events closing on the same UTC day: {sorted([d for d, c in Counter(day(c) for c, e, n in evs_close).items() if c > 1])}")
        out(f"   weekday of closes: {dict(sorted(Counter(time.strftime('%a', time.gmtime(c)) for c, e, n in evs_close).items()))}")
        out(f"   rungs per event (min/median/max): {min(n for *_, n in evs_close)}/{st.median([n for *_, n in evs_close])}/{max(n for *_, n in evs_close)}")
        bad = [k for k, v in ms.items() if outc.get(k, [None])[0] not in (0.0, 1.0)]
        out(f"   rungs without a binary outcome: {len(bad)}; settle before close: {sum(1 for v in ms.values() if v['ts'] < v['m']['close'])}")
    cnt = Counter()
    lastf = {}
    for fr in panel.history_frames(DATA):
        cnt["hist_frames"] += 1
        if int(fr["ts"]) % 3600:
            cnt["hist_ts_not_on_hour"] += 1
        for m in fr["markets"]:
            if m.get("series") in SERIES:
                cnt[f"hist_recs_{m['series']}"] += 1
                if not two_sided(m):
                    cnt[f"hist_one_sided_{m['series']}"] += 1
                h = (m["close"] - fr["ts"]) / 3600.0
                lastf[m["event"]] = min(lastf.get(m["event"], 99), h)
    out(f"history frames: {dict(cnt)}")
    agree = Counter()
    for fr in panel.history_frames(DATA):
        for m in fr["markets"]:
            if m.get("series") in SERIES and two_sided(m):
                h = round((m["close"] - fr["ts"]) / 3600.0, 9)
                o = outc.get(m["id"])
                if o and h in (0.0, 1.0):
                    mid = (m["yb"] + m["ya"]) / 2.0
                    if mid != 0.5:
                        agree[(m["series"], h, "agree" if (mid > 0.5) == (o[0] == 1.0) else "disagree")] += 1
    out(f"   timestamp sanity (two-sided frames at h=0 and h=1: does mid>0.5 agree with the result?): {dict(sorted(agree.items()))}")
    out(f"   smallest h among frames per Brent event (distribution): {dict(Counter(round(v, 2) for e, v in lastf.items() if 'BRENT' in e))}")
    out(f"   smallest h among frames per WTI event (distribution): {dict(Counter(round(v, 2) for e, v in lastf.items() if 'WTI' in e))}")
    cnt = Counter()
    ids = set()
    for fr in panel.frames(DATA):
        cnt["rec_frames"] += 1
        cnt[f"ok_{fr.get('ok')}"] += 1
        for m in fr["markets"]:
            if m.get("series") in SERIES:
                ids.add(m["id"])
                cnt[f"rec_recs_{m['series']}"] += 1
                if not two_sided(m):
                    cnt[f"rec_one_sided_{m['series']}"] += 1
    out(f"recorded frames: {dict(cnt)}; ids shared between recorded and history frames: {len(ids & set(hm))}")


def main():
    out = print
    out("Blind replication: Brent last-hour shoulder cell (deterministic; data = repo data/ via engine.panel)")
    out("Fee: engine.fees.kalshi_fee(px,100,1.0)/100 on the traded price. Frames sample: history = hourly candle CLOSING quotes (sizes 0),"
        " recorded = real quotes.")
    out("")
    data_checks(out)
    outc = panel.outcomes(DATA)
    sset = set(SERIES)
    hobs, hst = collect(panel.history_frames(DATA), sset, outc)
    robs, rst = collect(panel.frames(DATA), sset, outc)
    out(f"collect stats: history {dict(hst)} recorded {dict(rst)}")
    for s in SERIES:
        report("history", hobs, outc, s, out)
        report("recorded", robs, outc, s, out)
    recorded_book(out)


if __name__ == "__main__":
    main()
