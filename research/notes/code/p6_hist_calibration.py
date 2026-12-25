#!/usr/bin/env python3
"""P6 quant: PRE-REGISTERED calibration + taker-economics study of KXGOLDD / KXSILVERD / KXGOLDW / KXSILVERW on Kalshi's own
history (engine.panel.history_*) plus the recorded events (engine.panel.frames). Read-only, deterministic, prints markdown.
Pre-registration (written before any outcome statistic was computed, not changed): research/notes/p6-hist-calibration-2026-12-25.prereg.txt

    python3 research/notes/code/p6_hist_calibration.py > research/notes/p6_hist_calibration.out.txt

Needs only numpy (scipy is not needed: the bar is the fund's t >= 3.34, no p-values) plus the repo's engine.panel / engine.fees.
Reads data/ (never writes); writes nothing; no network; no Kalshi connector.
"""
import collections
import datetime
import math
import statistics
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

DATA = ROOT / "data"
SERIES = ["KXGOLDD", "KXSILVERD", "KXGOLDW", "KXSILVERW"]
HORIZONS = [1, 2, 4, 8, 24]
TOL_S = 5400.0
SPREAD_MAX, MID_LO, MID_HI = 0.10, 0.02, 0.98
BAR_T = 3.34
CELLS = ["FAV", "LONG", "MID"]
GROUPS = {"KXGOLDD": ["KXGOLDD"], "KXSILVERD": ["KXSILVERD"], "KXGOLDW": ["KXGOLDW"], "KXSILVERW": ["KXSILVERW"],
          "DAILY": ["KXGOLDD", "KXSILVERD"], "ALL4": SERIES}
PRIMARY = SERIES


def fee(p):
    return math.ceil(7.0 * p * (1.0 - p) * 100.0 - 1e-9) / 10000.0


def utc(ts, f="%m-%d %H:%MZ"):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime(f)


def cell_of(mid):
    return "FAV" if mid >= 0.90 else ("LONG" if mid <= 0.10 else "MID")


# --------------------------------------------------------------------------------------------- load
def load():
    outc = panel.outcomes(DATA)
    prints = panel.prints(DATA)
    hm = panel.history_markets(DATA)
    ev = {}   # eid -> dict(series, close, src, ids:set, strikes:dict id->K, frames: {ts: {id: rec}})
    diag = collections.Counter()

    def get(eid, series, close, src):
        e = ev.get(eid)
        if e is None:
            e = ev[eid] = dict(series=series, close=float(close), src=src, ids=set(), strikes={}, frames={})
        return e

    for mid, ln in hm.items():
        m = ln["m"]
        if m.get("series") in SERIES and (m.get("strike") or {}).get("type") == "greater":
            e = get(m["event"], m["series"], m["close"], "hist")
            e["ids"].add(mid)
            e["strikes"][mid] = float(m["strike"]["floor"])
    hist_ts, rec_ts = set(), set()
    seen_hist = set()
    for fr in panel.history_frames(DATA):
        ts = fr["ts"]
        hist_ts.add(ts)
        for m in fr["markets"]:
            if m.get("series") not in SERIES or (m.get("strike") or {}).get("type") != "greater":
                continue
            e = ev.get(m["event"])
            if e is None:
                diag["hist frame record of an event missing from history_markets"] += 1
                continue
            d = e["frames"].setdefault(ts, {})
            if m["id"] in d:
                diag["duplicate (ts,id) history record"] += 1
            d[m["id"]] = (m.get("yb"), m.get("ya"), m.get("nb"), m.get("na"))
            if ts > m["close"] + 1e-6:
                diag["history record with frame ts after the market's close"] += 1
            seen_hist.add((m["event"], ts))
    n_rec_frames = 0
    rec_dup_ts = 0
    for fr in panel.frames(DATA):
        n_rec_frames += 1
        ts = fr["ts"]
        if ts in rec_ts:
            rec_dup_ts += 1
        rec_ts.add(ts)
        for m in fr["markets"]:
            if m.get("series") not in SERIES or (m.get("strike") or {}).get("type") != "greater":
                continue
            eid = m["event"]
            e = ev.get(eid)
            if e is None:
                e = get(eid, m["series"], m["close"], "rec")
            elif e["src"] == "hist":
                raise SystemExit(f"event {eid} has history AND recorded frames: prereg says recorded wins; not expected")
            e["ids"].add(m["id"])
            e["strikes"][m["id"]] = float(m["strike"]["floor"])
            d = e["frames"].setdefault(ts, {})
            if m["id"] in d:
                diag["duplicate (ts,id) recorded record"] += 1
            d[m["id"]] = (m.get("yb"), m.get("ya"), m.get("nb"), m.get("na"))
            if ts > m["close"] + 1e-6:
                diag["recorded record with frame ts after the market's close"] += 1
    diag["recorded frames read"] = n_rec_frames
    diag["recorded frames with a duplicated ts"] = rec_dup_ts
    return ev, outc, prints, hm, hist_ts, rec_ts, diag


def settled_ok(e, outc):
    return all(i in outc and outc[i][0] in (0, 1, 0.0, 1.0) for i in e["ids"])


def pick_frame(e, h):
    target = e["close"] - 3600.0 * h
    c = [ts for ts in e["frames"] if ts <= target + 1e-6]
    if not c:
        return None
    ts = max(c)
    return ts if target - ts <= TOL_S else None


def rungs_at(e, ts, outc, drops):
    out = []
    for rid, (yb, ya, nb, na) in e["frames"][ts].items():
        if yb is None or nb is None or na is None:
            drops["missing side"] += 1
            continue
        ask = round(1.0 - nb, 6)
        spread = round(ask - yb, 6)
        if spread < -1e-9:
            drops["crossed"] += 1
            continue
        if spread > SPREAD_MAX + 1e-9:
            drops["spread > 0.10"] += 1
            continue
        mid = round((yb + ask) / 2.0, 6)
        if mid < MID_LO - 1e-9 or mid > MID_HI + 1e-9:
            drops["mid outside 0.02-0.98"] += 1
            continue
        o = float(outc[rid][0])
        r = dict(id=rid, K=e["strikes"][rid], yb=yb, ask=ask, na=na, mid=mid, spread=spread, o=o, cell=cell_of(mid))
        r["cal"] = 100.0 * (o - mid)
        for side, price, pay in (("YES", ask, o), ("NO", na, 1.0 - o)):
            if 0.01 - 1e-9 <= price <= 0.99 + 1e-9:
                r[side] = 100.0 * (pay - price - fee(price))
                r[side + "g"] = 100.0 * (pay - price)
            else:
                r[side] = r[side + "g"] = None
        out.append(r)
    out.sort(key=lambda r: r["K"])
    return out


# --------------------------------------------------------------------------------------------- stats
def cluster_means(vals):
    d = collections.defaultdict(list)
    for close, _eid, v in vals:
        d[close].append(v)
    return sorted((c, sum(v) / len(v)) for c, v in d.items())


def summ(vals):
    """vals: list of (close epoch, event id, event value). Returns the cluster summary."""
    cl = cluster_means(vals)
    n = len(cl)
    xs = [v for _, v in cl]
    s = dict(nev=len(vals), n=n)
    if n == 0:
        return dict(s, mean=None, sd=None, t=None, n80=None, h1=None, h2=None, same=None, n1=0, n2=0, se=None)
    m = sum(xs) / n
    sd = statistics.stdev(xs) if n > 1 else None
    se = sd / math.sqrt(n) if sd is not None else None
    t = m / se if se else None
    n80 = math.ceil(((1.96 + 0.84) * sd / 2.0) ** 2) if sd is not None else None
    k = n // 2
    h1 = sum(xs[:k]) / k if k else None
    h2 = sum(xs[k:]) / (n - k) if n - k else None
    same = (h1 is not None and h2 is not None and ((h1 > 0 and h2 > 0) or (h1 < 0 and h2 < 0)))
    return dict(s, mean=m, sd=sd, se=se, t=t, n80=n80, h1=h1, h2=h2, same=same, n1=k, n2=n - k)


def verdict_taker(s):
    if s["n"] >= 30 and s["mean"] is not None and s["mean"] > 0 and s["t"] is not None and s["t"] >= BAR_T \
            and s["h1"] is not None and s["h1"] > 0 and s["h2"] > 0:
        return "candidate"
    if s["n"] >= 10 and s["se"] is not None and s["mean"] + 1.645 * s["se"] < 2.0:
        return "no edge"
    return "unproven"


def label_bias(s):
    if s["n"] >= 30 and s["t"] is not None and abs(s["t"]) >= BAR_T and s["same"] \
            and ((s["mean"] > 0) == (s["h1"] > 0)):
        return "bias confirmed (%s)" % ("+" if s["mean"] > 0 else "-")
    if s["n"] >= 10 and s["se"] is not None and s["mean"] - 1.96 * s["se"] > -2.0 and s["mean"] + 1.96 * s["se"] < 2.0:
        return "no bias"
    return "unproven"


def f(x, d=2, sign=True):
    if x is None:
        return "-"
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


def row_stats(s):
    return (f"{s['nev']} | {s['n']} | {f(s['mean'])} | {f(s['sd'], 1, False)} | {f(s['t'])} | "
            f"{f(s['h1'])} ({s['n1']}) | {f(s['h2'])} ({s['n2']}) | {'yes' if s['same'] else 'no' if s['same'] is not None else '-'}")


# --------------------------------------------------------------------------------------------- main
def main():
    ev, outc, prints, hm, hist_ts, rec_ts, diag = load()
    out = []
    P = out.append

    # fee identity
    bad = [p / 100 for p in range(1, 100) if abs(fee(p / 100) - kalshi_fee(p / 100, 100) / 100.0) > 1e-12]

    # eligibility
    el = {eid: e for eid, e in ev.items() if e["frames"] and settled_ok(e, outc)}
    unsettled = [eid for eid, e in ev.items() if e["frames"] and not settled_ok(e, outc)]
    noframe = [eid for eid, e in ev.items() if not e["frames"]]

    P("# P6 historical calibration of the metal ladders (KXGOLDD, KXSILVERD, KXGOLDW, KXSILVERW)\n")
    P("Pre-registration: research/notes/p6-hist-calibration-2026-12-25.prereg.txt. Script: research/notes/code/p6_hist_calibration.py. "
      "Read-only; numbers below are the script's only.\n")
    P("CAVEATS (carried by every table): (1) history `yb`/`ya` are the CLOSING best bid and ask of that hour, one quote an hour; "
      "(2) sizes are 0, so depth is unknown and a taker fill at the touch is an assumption; (3) no perps in the history frames. "
      "A rung with no candle in the chosen hour is absent (never carried forward). Recorded frames (source `rec`) are real "
      "snapshots every ~30 min with depth; they are the 12-21..12-24 events only.\n")
    P(f"Fee check (scorer formula vs engine.fees.kalshi_fee(p,100)/100 on the 99 prices 0.01..0.99): {len(bad)} mismatches.\n")

    # ------------------------------------------------------------------ sample
    P("## 0. Sample\n")
    P("| series | events in history_markets | of which with any history frame | recorded events with frames | of which settled (eligible) | eligible total | clusters (distinct closes) |")
    P("|---|---|---|---|---|---|---|")
    for s in SERIES:
        hist_all = [eid for eid, e in ev.items() if e["series"] == s and e["src"] == "hist"]
        hist_fr = [eid for eid in hist_all if ev[eid]["frames"]]
        rec = [eid for eid, e in ev.items() if e["series"] == s and e["src"] == "rec"]
        rec_ok = [eid for eid in rec if eid in el]
        elig = [eid for eid in el if el[eid]["series"] == s]
        P(f"| {s} | {len(hist_all)} | {len(hist_fr)} | {len(rec)} | {len(rec_ok)} | {len(elig)} | {len({el[i]['close'] for i in elig})} |")
    P("")
    P("Recorded events not eligible (not fully settled): " + (", ".join(sorted(f"{i} (close {utc(ev[i]['close'])})" for i in unsettled if ev[i]['src'] == 'rec')) or "none"))
    P("History events with a result but NO quote frame (usable for prints only, not here): "
      f"{sum(1 for i in noframe if ev[i]['series'] in SERIES)}; first close with a history frame: "
      f"{utc(min(e['close'] for e in el.values() if e['src']=='hist'), '%Y-%m-%d')}, last: {utc(max(e['close'] for e in el.values() if e['src']=='hist'), '%Y-%m-%d')}\n")

    # ------------------------------------------------------------------ per (event, h) selection
    sel = {}
    drops_h = {h: collections.Counter() for h in HORIZONS}
    skipped = {h: collections.Counter() for h in HORIZONS}
    for eid, e in el.items():
        for h in HORIZONS:
            ts = pick_frame(e, h)
            if ts is None:
                skipped[h][e["series"]] += 1
                continue
            rg = rungs_at(e, ts, outc, drops_h[h])
            sel[(eid, h)] = (ts, rg)
    P("### 0b. Usable events per horizon (frame within 90 min and >= 1 eligible rung) / frame found / eligible events; mean eligible rungs")
    P("| series | h | eligible events | frame found | >=1 eligible rung | mean eligible rungs per event | skipped (no frame within 90 min) |")
    P("|---|---|---|---|---|---|---|")
    for s in SERIES:
        for h in HORIZONS:
            evs = [eid for eid in el if el[eid]["series"] == s]
            fnd = [eid for eid in evs if (eid, h) in sel]
            ok = [eid for eid in fnd if sel[(eid, h)][1]]
            mr = (sum(len(sel[(eid, h)][1]) for eid in ok) / len(ok)) if ok else None
            P(f"| {s} | {h} | {len(evs)} | {len(fnd)} | {len(ok)} | {f(mr, 1, False)} | {skipped[h][s]} |")
    P("")
    P("Rungs dropped by the rung filter, by reason (all series, events found):")
    P("| h | " + " | ".join(["missing side", "crossed", "spread > 0.10", "mid outside 0.02-0.98"]) + " | kept |")
    P("|---|---|---|---|---|---|")
    for h in HORIZONS:
        kept = sum(len(rg) for (eid, hh), (_, rg) in sel.items() if hh == h)
        P(f"| {h} | " + " | ".join(str(drops_h[h][k]) for k in ["missing side", "crossed", "spread > 0.10", "mid outside 0.02-0.98"]) + f" | {kept} |")
    P("")

    def vals(group, h, kind, cell="ALL", src=None):
        """list of (close, eid, event value) for the group at horizon h."""
        res = []
        for eid, e in el.items():
            if e["series"] not in GROUPS[group] or (src and e["src"] != src) or (eid, h) not in sel:
                continue
            rg = [r for r in sel[(eid, h)][1] if cell == "ALL" or r["cell"] == cell]
            xs = [r[kind] for r in rg if r.get(kind) is not None]
            if xs:
                res.append((e["close"], eid, sum(xs) / len(xs)))
        return res

    # ------------------------------------------------------------------ (a)+(b) calibration
    P("## 1. Calibration: mean over rungs of (outcome - mid), cents, then mean over clusters (d, e: clusters = distinct closes)\n")
    P("Columns: events | clusters | mean c | sd across clusters | t | first-half mean (n) | second-half mean (n) | same sign | label. "
      "Positive = outcomes above mids. Labels are descriptive (prereg): `bias confirmed` needs >= 30 clusters, |t| >= 3.34 and the halves to agree.\n")
    cal = {}
    for cell in ["ALL", "FAV", "LONG", "MID"]:
        P(f"### 1.{['ALL','FAV','LONG','MID'].index(cell)+1} cell {cell}" + ("" if cell == "ALL" else {"FAV": " (mid >= 0.90)", "LONG": " (mid <= 0.10)", "MID": " (0.10 < mid < 0.90)"}[cell]))
        P("| group | h | events | clusters | mean c | sd | t | half 1 (n) | half 2 (n) | same sign | label |")
        P("|---|---|---|---|---|---|---|---|---|---|---|")
        for g in GROUPS:
            for h in HORIZONS:
                s = summ(vals(g, h, "cal", cell))
                cal[(g, h, cell)] = s
                P(f"| {g}{' (extra)' if g not in PRIMARY else ''} | {h} | {row_stats(s)} | {label_bias(s)} |")
        P("")

    # ------------------------------------------------------------------ source split
    P("## 2. Source split of the calibration bias (hist = Kalshi candles; rec = recorded frames 12-21..12-24)\n")
    P("| group | h | source | events | clusters | mean c | sd | t | half 1 (n) | half 2 (n) | same sign |")
    P("|---|---|---|---|---|---|---|---|---|---|---|")
    for g in ["DAILY", "ALL4", "KXGOLDD", "KXSILVERD", "KXGOLDW", "KXSILVERW"]:
        for h in HORIZONS if g in ("DAILY", "ALL4") else [2]:
            for src in ("hist", "rec"):
                s = summ(vals(g, h, "cal", "ALL", src))
                P(f"| {g} | {h} | {src} | {row_stats(s)} |")
    P("")
    P("Reconciliation with the earlier scorer (9 recorded events, frame nearest close-2h +-15 min, no spread/mid filter): "
      "the `rec` rows at h = 2 above are the same recorded events (the scorer's 9 plus the KXSILVERW weekly = 10 events) under this study's frame rule and filters.\n")

    # ------------------------------------------------------------------ (c) taker
    P("## 3. Taker economics, net of the Kalshi fee, held to settlement (cents per contract; verdict per the prereg)\n")
    P("YES = buy YES at 1 - nb; NO = buy NO at na. FAV cell: NO is the longshot side; LONG cell: YES is the longshot side. "
      "`gross` = before the fee. Verdict: candidate = >= 30 clusters, mean > 0 net, t >= 3.34, both halves > 0; no edge = >= 10 clusters and mean + 1.645 se < +2c; else unproven. "
      "Pooled DAILY/ALL4 rows are extra looks and are never `candidate`.\n")
    taker = {}
    P("| group | h | cell | side | events | clusters | mean net c | sd | t | half 1 (n) | half 2 (n) | same sign | gross c | n80 (+2c) | verdict |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for g in GROUPS:
        for h in HORIZONS:
            for cell in CELLS:
                for side in ("NO", "YES"):
                    s = summ(vals(g, h, side, cell))
                    gs = summ(vals(g, h, side + "g", cell))
                    v = verdict_taker(s)
                    if g not in PRIMARY and v == "candidate":
                        v = "unproven (extra look; would be candidate)"
                    taker[(g, h, cell, side)] = (s, v)
                    P(f"| {g}{' (extra)' if g not in PRIMARY else ''} | {h} | {cell} | {side} | {row_stats(s)} | {f(gs['mean'])} | {s['n80'] if s['n80'] is not None else '-'} | {v} |")
    P("")
    prim = {k: v for k, v in taker.items() if k[0] in PRIMARY}
    cnt = collections.Counter(v for _, v in prim.values())
    P("### 3b. Verdict count over the 120 confirmatory taker cells (5 horizons x 4 series x 3 price cells x 2 sides)\n")
    P(f"- looked at: {len(prim)} cells; verdicts: " + ", ".join(f"{k} {v}" for k, v in sorted(cnt.items())))
    P(f"- cells with >= 30 clusters: {sum(1 for s, _ in prim.values() if s['n'] >= 30)}; with >= 10 clusters: {sum(1 for s, _ in prim.values() if s['n'] >= 10)}; with 0 events: {sum(1 for s, _ in prim.values() if s['n'] == 0)}")
    withT = [(k, s) for k, (s, _) in prim.items() if s["t"] is not None]
    withT.sort(key=lambda kv: -kv[1]["t"])
    big = [(k, s) for k, s in withT if s["n"] >= 30]
    bigpos = [(k, s) for k, s in big if s["mean"] > 0]
    P(f"- among the {len(big)} cells with >= 30 clusters: positive net mean in {len(bigpos)}; positive mean AND both halves > 0: "
      f"{sum(1 for k, s in bigpos if s['h1'] > 0 and s['h2'] > 0)}; largest t = {f(big[0][1]['t'])} ({big[0][0][0]} h={big[0][0][1]} {big[0][0][2]} {big[0][0][3]}, "
      f"mean {f(big[0][1]['mean'])}c, {big[0][1]['n']} clusters); the primary cells with >= 30 clusters and t >= {BAR_T}: {sum(1 for k, s in big if s['t'] >= BAR_T)}")
    P(f"- cells with t >= {BAR_T} (any cluster count): {sum(1 for _, s in withT if s['t'] >= BAR_T)}; with a positive mean and t >= 2: {sum(1 for _, s in withT if s['t'] >= 2 and s['mean'] > 0)}")
    for lab, cs in (("FAV/MID", ("FAV", "MID")), ("LONG", ("LONG",))):
        nn = [s["n80"] for k, s in big if k[2] in cs and s["n80"] is not None]
        if nn:
            P(f"- n80 (clusters for 80% power at 5% to detect +2c) among the {len(nn)} {lab} cells with >= 30 clusters: min {min(nn)}, max {max(nn)}")
    P("- ten highest t among the confirmatory cells:")
    P("| group | h | cell | side | clusters | mean net c | t | verdict |")
    P("|---|---|---|---|---|---|---|---|")
    for k, s in withT[:10]:
        P(f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | {s['n']} | {f(s['mean'])} | {f(s['t'])} | {prim[k][1]} |")
    P("- ten lowest t:")
    P("| group | h | cell | side | clusters | mean net c | t | verdict |")
    P("|---|---|---|---|---|---|---|---|")
    for k, s in withT[-10:]:
        P(f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | {s['n']} | {f(s['mean'])} | {f(s['t'])} | {prim[k][1]} |")
    P("")
    P("- every confirmatory cell with t >= 3.34, whatever its cluster count (added after the first run for transparency; it changes no verdict):")
    P("| group | h | cell | side | clusters | mean net c | sd | t | half 1 (n) | half 2 (n) | verdict |")
    P("|---|---|---|---|---|---|---|---|---|---|---|")
    for k, s in withT:
        if s["t"] >= BAR_T:
            P(f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | {s['n']} | {f(s['mean'])} | {f(s['sd'], 1, False)} | {f(s['t'])} | {f(s['h1'])} ({s['n1']}) | {f(s['h2'])} ({s['n2']}) | {prim[k][1]} |")
    P("")
    P(f"Total looks at the data: 120 confirmatory taker cells + 80 calibration cells (5 x 4 x 4, descriptive) + 60 pooled taker looks + 40 pooled calibration looks "
      f"(+ the source and centre-gap tables, descriptive) = {120 + 80 + 60 + 40} stat cells before the descriptive extras. "
      f"The bar t >= 3.34 is the fund's (one-sided Bonferroni, 0.05/120) and was not loosened for the extra looks.\n")

    # ------------------------------------------------------------------ ladder centre gap at 2h
    P("## 4. Ladder-centre gap at 2h: strike where the interpolated mid crosses 0.50 minus the settlement print\n")
    P("Sign: if outcomes exceed mids on average (bias > 0) the print is above the centre, so the gap is NEGATIVE. "
      "Crossing = linear interpolation between the first adjacent pair (strike ascending) of eligible rungs with mid_i >= 0.5 > mid_j; "
      "skipped if no such pair or the bracket is wider than 4 median strike spacings.\n")
    gaps = {}
    skipped_gap = collections.Counter()
    for eid, e in el.items():
        if (eid, 2) not in sel:
            continue
        rg = sel[(eid, 2)][1]
        pr = prints.get(eid)
        if pr is None or pr.get("v") is None:
            skipped_gap["no print"] += 1
            continue
        pair = None
        for a, b in zip(rg, rg[1:]):
            if a["mid"] >= 0.5 > b["mid"]:
                pair = (a, b)
                break
        if pair is None:
            skipped_gap["no bracket"] += 1
            continue
        ks = sorted(set(e["strikes"].values()))
        med = float(np.median(np.diff(ks))) if len(ks) > 1 else None
        a, b = pair
        width = b["K"] - a["K"]
        if med is None or width > 4 * med + 1e-9:
            skipped_gap["bracket too wide"] += 1
            continue
        c = a["K"] + width * (a["mid"] - 0.5) / (a["mid"] - b["mid"])
        gaps[eid] = dict(close=e["close"], series=e["series"], src=e["src"], gap=c - pr["v"], pct=100.0 * (c - pr["v"]) / pr["v"],
                         width=width, c=c, v=pr["v"], n=len(rg))
    P(f"Events with a gap: {len(gaps)} of {sum(1 for (eid, h) in sel if h == 2)} at h = 2; skipped: " + (", ".join(f"{k} {v}" for k, v in sorted(skipped_gap.items())) or "none") + "\n")
    P("| group | unit | events | clusters | mean gap | sd across clusters | t | half 1 (n) | half 2 (n) | same sign | median bracket width $ |")
    P("|---|---|---|---|---|---|---|---|---|---|---|")
    for g in GROUPS:
        for unit in (("$", "gap"), ("%", "pct")):
            if unit[0] == "$" and g in ("DAILY", "ALL4"):
                continue
            vs = [(d["close"], eid, d[unit[1]]) for eid, d in gaps.items() if d["series"] in GROUPS[g]]
            s = summ(vs)
            wd = [d["width"] for d in gaps.values() if d["series"] in GROUPS[g]]
            P(f"| {g}{' (extra)' if g not in PRIMARY else ''} | {unit[0]} | {row_stats(s)} | {f(float(np.median(wd)), 2, False) if wd else '-'} |")
    P("")
    P("Per event (h = 2): close, series, source, rungs, crossing, print, gap $, gap %.\n")
    P("| close (UTC) | series | src | eligible rungs | crossing | print | gap $ | gap % | bracket $ |")
    P("|---|---|---|---|---|---|---|---|---|")
    for eid, d in sorted(gaps.items(), key=lambda kv: (kv[1]["close"], kv[1]["series"])):
        P(f"| {utc(d['close'])} | {d['series']} | {d['src']} | {d['n']} | {d['c']:.2f} | {d['v']:.2f} | {d['gap']:+.2f} | {d['pct']:+.3f} | {d['width']:.2f} |")
    P("")

    # ------------------------------------------------------------------ diagnostics
    P("## 5. Data diagnostics (descriptive; no event was dropped for any of these)\n")
    # rung counts per event
    rc = collections.Counter()
    for eid, e in ev.items():
        rc[(e["series"], len(e["ids"]))] += 1
    P("Events whose rung count is not 40: " + "; ".join(f"{eid} {e['src']} {len(e['ids'])} rungs close {utc(e['close'])}" for eid, e in sorted(ev.items(), key=lambda kv: (kv[1]['series'], kv[1]['close'])) if len(e['ids']) != 40))
    P("Events whose close is not on the hour (the id's trailing hh is the ET hour, the minutes are only in `close`): " + "; ".join(f"{eid} close {utc(e['close'])}" for eid, e in sorted(ev.items(), key=lambda kv: (kv[1]['series'], kv[1]['close'])) if int(e['close']) % 3600 != 0))
    P("Rungs per event (series, rung count): " + ", ".join(f"{k[0]} {k[1]}: {v}" for k, v in sorted(rc.items())))
    # monotone results, print vs res
    nonmono, mism, ties, vdiff, nprint_missing = 0, 0, 0, 0, 0
    mism_list = []
    for eid, e in ev.items():
        if not settled_ok(e, outc):
            continue
        ks = sorted(e["strikes"].items(), key=lambda kv: kv[1])
        res = [float(outc[i][0]) for i, _ in ks]
        if any(b > a for a, b in zip(res, res[1:])):
            nonmono += 1
        vs = {hm[i]["v"] for i, _ in ks if i in hm and hm[i].get("v") is not None}
        if len(vs) > 1:
            vdiff += 1
        pr = prints.get(eid)
        if pr is None or pr.get("v") is None:
            nprint_missing += 1
            continue
        for i, K in ks:
            r = float(outc[i][0])
            if pr["v"] == K:
                ties += 1
            if (1.0 if pr["v"] > K else 0.0) != r:
                mism += 1
                mism_list.append((eid, K, pr["v"], r))
    P(f"- settled events whose rung results are not non-increasing in strike: {nonmono}")
    P(f"- events whose rungs carry different history prints: {vdiff}; settled events with no print: {nprint_missing}")
    P(f"- rung results that disagree with `res = 1 iff print > strike`: {mism}; prints exactly on a strike: {ties}" + ("; first: " + str(mism_list[:5]) if mism_list else ""))
    # duplicates / after close
    for k in ["duplicate (ts,id) history record", "duplicate (ts,id) recorded record", "history record with frame ts after the market's close",
              "recorded record with frame ts after the market's close", "hist frame record of an event missing from history_markets",
              "recorded frames read", "recorded frames with a duplicated ts"]:
        P(f"- {k}: {diag[k]}")
    P(f"- history frames timestamps: {len(hist_ts)} distinct, {utc(min(hist_ts), '%Y-%m-%d %H:%MZ')} to {utc(max(hist_ts), '%Y-%m-%d %H:%MZ')}; "
      f"recorded: {utc(min(rec_ts), '%Y-%m-%d %H:%MZ')} to {utc(max(rec_ts), '%Y-%m-%d %H:%MZ')}; overlapping timestamps: {len(hist_ts & rec_ts)}; "
      f"recorded frames within the history span (same hour bucket): {len({int(t // 3600) for t in rec_ts} & {int(t // 3600) for t in hist_ts})} hour buckets in common")
    # quote identities, one-sided, staleness (history frames)
    ident = collections.Counter()
    last_seen = {}
    stale = collections.Counter()
    for eid, e in sorted(ev.items()):
        for ts in sorted(e["frames"]):
            for rid, (yb, ya, nb, na) in e["frames"][ts].items():
                src = e["src"]
                ident[(src, "records")] += 1
                if yb is not None and ya is not None and ya < yb - 1e-9:
                    ident[(src, "crossed (ya < yb)")] += 1
                if yb is not None and ya is None:
                    ident[(src, "bid without ask")] += 1
                if ya is not None and yb is None:
                    ident[(src, "ask without bid")] += 1
                if yb is None and ya is None:
                    ident[(src, "neither side")] += 1
                if yb is not None and na is not None and abs(na - (1 - yb)) > 1e-6:
                    ident[(src, "na != 1 - yb")] += 1
                if ya is not None and nb is not None and abs(nb - (1 - ya)) > 1e-6:
                    ident[(src, "nb != 1 - ya")] += 1
                prev = last_seen.get(rid)
                if prev is not None and src == "hist" and ts - prev[0] <= 3600.0 + 1e-6 and yb is not None and prev[1] is not None:
                    stale[(src, "pairs of consecutive-hour two-sided records")] += 1
                    if (yb, ya) == (prev[1], prev[2]):
                        stale[(src, "of which unchanged (yb, ya)")] += 1
                last_seen[rid] = (ts, yb, ya)
    P("- quote field checks (history = candles, rec = recorded): " + "; ".join(f"{k[0]} {k[1]}: {v}" for k, v in sorted(ident.items())))
    P("- staleness proxy: " + "; ".join(f"{k[0]} {k[1]}: {v}" for k, v in sorted(stale.items())))
    # mid monotonicity
    nm = tot = 0
    for (eid, h), (ts, rg) in sel.items():
        if len(rg) >= 2:
            tot += 1
            if any(b["mid"] > a["mid"] + 1e-9 for a, b in zip(rg, rg[1:])):
                nm += 1
    P(f"- (event, horizon) frames with >= 2 eligible rungs whose mids rise with strike somewhere: {nm} of {tot}")
    # near-close convergence
    P("- near-close convergence (clock-convention check, enters no verdict): mean |outcome - mid| over eligible two-sided rungs in the last frame with close-3600 < ts <= close, vs the h = 1 frame, cents")
    P("| series | events | last-frame mean abs err c | h=1 mean abs err c (same events) |")
    P("|---|---|---|---|")
    for s in SERIES:
        a0, a1, n0 = [], [], 0
        for eid, e in el.items():
            if e["series"] != s:
                continue
            c = [ts for ts in e["frames"] if e["close"] - 3600.0 < ts <= e["close"] + 1e-6]
            if not c or (eid, 1) not in sel:
                continue
            r0 = rungs_at(e, max(c), outc, collections.Counter())
            r1 = sel[(eid, 1)][1]
            if r0 and r1:
                n0 += 1
                a0.append(sum(abs(100 * (r["o"] - r["mid"])) for r in r0) / len(r0))
                a1.append(sum(abs(100 * (r["o"] - r["mid"])) for r in r1) / len(r1))
        P(f"| {s} | {n0} | {f(sum(a0)/len(a0) if a0 else None, 2, False)} | {f(sum(a1)/len(a1) if a1 else None, 2, False)} |")
    P("")

    # ------------------------------------------------------------------ post-hoc (not pre-registered)
    P("## 6. POST-HOC (added after the first run; NOT pre-registered; descriptive; no verdict)\n")
    P("### 6a. Why the cluster t is degenerate in the FAV and LONG cells: observed YES wins against the sum of mids (rung level)\n")
    P("If almost no longshot ever pays, `outcome - mid` is just `-mid` and its sd across clusters is the sd of the PRICES, so a huge t does not measure sampling risk. "
      "Below: rungs, YES wins observed, expected under calibration (sum of mids), and exact Poisson-binomial tails treating rungs as independent "
      "(they are NOT: nested rungs of one event move together, so these tails overstate the evidence; read them as a lower bound on the p).\n")
    P("| group | h | cell | rungs | events | YES wins | expected (sum mid) | P(X <= obs) | P(X >= obs) |")
    P("|---|---|---|---|---|---|---|---|---|")

    def pb_tails(ps, k):
        dist = np.zeros(len(ps) + 1)
        dist[0] = 1.0
        for p in ps:
            dist[1:] = dist[1:] * (1 - p) + dist[:-1] * p
            dist[0] *= (1 - p)
        return float(dist[:k + 1].sum()), float(dist[k:].sum())

    for g in ["KXGOLDD", "KXSILVERD", "KXGOLDW", "KXSILVERW", "DAILY"]:
        for h in HORIZONS:
            for cell in ("LONG", "FAV"):
                rs, nev = [], 0
                for eid, e in el.items():
                    if e["series"] in GROUPS[g] and (eid, h) in sel:
                        rr = [r for r in sel[(eid, h)][1] if r["cell"] == cell]
                        if rr:
                            nev += 1
                            rs += rr
                if not rs:
                    continue
                k = int(sum(r["o"] for r in rs))
                lo, hi = pb_tails([r["mid"] for r in rs], k)
                P(f"| {g} | {h} | {cell} | {len(rs)} | {nev} | {k} | {sum(r['mid'] for r in rs):.2f} | {lo:.3f} | {hi:.3f} |")
    P("")
    P("### 6b. Gold-silver co-movement on the same day (why they share a cluster): correlation across days of the per-event calibration value at each horizon\n")
    P("| h | days with both | corr(GOLDD, SILVERD) |")
    P("|---|---|---|")
    for h in HORIZONS:
        a = {c: v for c, _, v in vals("KXGOLDD", h, "cal")}
        b = {c: v for c, _, v in vals("KXSILVERD", h, "cal")}
        ks = sorted(set(a) & set(b))
        r = float(np.corrcoef([a[k] for k in ks], [b[k] for k in ks])[0, 1]) if len(ks) > 2 else None
        P(f"| {h} | {len(ks)} | {f(r)} |")
    P("")
    P("### 6c. Near-close convergence WITHOUT the 0.02-0.98 mid filter (the near-close table in section 5 is mid-filtered, so it selects the undecided rungs): last frame with close-3600 < ts <= close, every two-sided rung\n")
    P("| series | events | rungs | mean abs(outcome - mid) c | rungs with mid < 0.5 and outcome 1, or mid > 0.5 and outcome 0 |")
    P("|---|---|---|---|---|")
    for s in SERIES:
        errs, wrong, nev = [], 0, 0
        for eid, e in el.items():
            if e["series"] != s:
                continue
            c = [ts for ts in e["frames"] if e["close"] - 3600.0 < ts <= e["close"] + 1e-6]
            if not c:
                continue
            rr = []
            for rid, (yb, ya, nb, na) in e["frames"][max(c)].items():
                if yb is None or nb is None:
                    continue
                mid = (yb + round(1 - nb, 6)) / 2.0
                rr.append((mid, float(outc[rid][0])))
            if rr:
                nev += 1
                errs += [abs(100 * (o - m)) for m, o in rr]
                wrong += sum(1 for m, o in rr if (m < 0.5 and o == 1.0) or (m > 0.5 and o == 0.0))
        P(f"| {s} | {nev} | {len(errs)} | {f(sum(errs)/len(errs) if errs else None, 2, False)} | {wrong} |")
    P("")
    print("\n".join(out))


if __name__ == "__main__":
    main()
