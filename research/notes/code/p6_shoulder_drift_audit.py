#!/usr/bin/env python3
"""P6 quant audit (2026-12-27): is the gold/silver last-hour 'NO on 10-25c rungs' cell just the metals' drift?

Read-only (data/ through engine.panel; imports scripts/cell.py for the cell's own collect/score code, so the cell is
scored EXACTLY as cell.py scores it). Deterministic (bootstrap seeded). Writes nothing; prints markdown.
Run:  python3 -I research/notes/code/p6_shoulder_drift_audit.py > research/notes/code/p6_shoulder_drift_audit.out.txt

Cell: buy NO on KXGOLDD/KXSILVERD rungs with YES mid 10-25c (spread <= 5c) at the newest hourly candle close 0.5-1.5 h
before the close, held to settlement, net of the taker fee. Mirror: buy YES on rungs with YES mid 75-90c.
Variables KNOWN at entry (stamped at or before the entry quote ts; a perp candle is stamped by its period END):
  m24  = ln(perp close at entry / perp close 24 h earlier), candle within 2 h of the 24 h mark (Mondays have none)
  mpr  = ln(print of the previous close / print of the close before it), the ladder's own prior-close prints
Variables NOT known at entry (diagnostics only, never a trading rule):
  mcl  = ln(perp close at the event close / perp close at entry)
  Y    = ln(settlement print / (perp close at entry * unit))   [includes the perp-vs-print basis]
"""
import bisect
import math
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import cell  # noqa: E402
from engine import panel  # noqa: E402

DATA = str(ROOT / "data")
BAND, MAXSPREAD, WINDOW = (10.0, 25.0), 5.0, (0.5, 1.5)
PERP = {"KXGOLDD": ("KXGOLDPERP", 1000.0), "KXSILVERD": ("KXSILVERPERP", 10.0),
        "KXWTI": ("KXWTIFUTURE", 100.0), "KXCOPPERD": ("KXCOPPERPERP", 1.0)}
MAIN = ("KXGOLDD", "KXSILVERD")
PLACEBO = ("KXWTI", "KXCOPPERD")
H = 3600.0


def day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


# ---------------------------------------------------------------- perp and print lookups (no look-ahead by construction)
CANDLES = panel.perp_candles(DATA)
PX = {t: ([r[0] for r in rows], [r[4] for r in rows]) for t, rows in CANDLES.items()}


def px_at(ticker, t, max_age):
    """close of the newest candle whose END is <= t, if it ended within max_age seconds of t; else None."""
    ts, cl = PX[ticker]
    i = bisect.bisect_right(ts, t) - 1
    if i < 0 or t - ts[i] > max_age:
        return None
    return cl[i]


PRINTS = panel.prints(DATA)
PBY = {}
for ev, v in PRINTS.items():
    if v.get("series") and v.get("close") and v.get("v") is not None and v.get("ts"):
        PBY.setdefault(v["series"], []).append((v["ts"], v["close"], float(v["v"]), ev))
for s in PBY:
    PBY[s].sort()


def prev_prints(series, t_entry, this_event):
    """the two newest prints of `series` SETTLED before t_entry (not this event)."""
    rows = [r for r in PBY.get(series, []) if r[0] < t_entry and r[3] != this_event]
    return rows[-2:] if len(rows) >= 2 else None


def m24_at(series, t):
    tk = PERP[series][0]
    a, b = px_at(tk, t, 3 * H), px_at(tk, t - 24 * H, 2 * H)
    return None if a is None or b is None else math.log(a / b)


def mpr_at(series, t, ev):
    pp = prev_prints(series, t, ev)
    return None if pp is None else math.log(pp[1][2] / pp[0][2])


# ---------------------------------------------------------------- the cell, scored by cell.py's own code, with entry ts kept
def build(picked, band, side, mirror=False):
    """cell.events_of with the entry frame ts and per-rung rows kept."""
    lo, hi = band
    side = side if not mirror else ("yes" if side == "no" else "no")
    out = []
    for (s, ev), rec in picked.items():
        rung = []
        for r in rec["rows"]:
            if round((r["ya"] - r["yb"]) * 100.0, 6) > MAXSPREAD + 1e-9:
                continue
            mid = (r["yb"] + r["ya"]) * 50.0
            key = 100.0 - mid if mirror else mid
            if not lo - 1e-9 <= key < hi - 1e-9:
                continue
            net, size, px = cell.score(r, side)
            rung.append({"id": r["id"], "K": float(r["id"].split("-T")[-1]), "yb": r["yb"], "ya": r["ya"], "mid": mid,
                         "pay": r["pay"], "net": net, "px": px, "mult": r["mult"],
                         "fee": cell.fee_per_contract(px, r["mult"]) * 100.0})
        if rung:
            e = {"series": s, "event": ev, "close": rec["close"], "ts": rec["ts"], "day": day(rec["close"]), "rungs": rung,
                 "net": statistics.fmean(x["net"] for x in rung), "mid": statistics.fmean(x["mid"] for x in rung),
                 "hit": statistics.fmean(x["pay"] for x in rung)}
            e["m24"] = m24_at(s, rec["ts"])
            e["mpr"] = mpr_at(s, rec["ts"], ev)
            tk, unit = PERP[s]
            p0 = px_at(tk, rec["ts"], 3 * H)
            p1 = px_at(tk, rec["close"], 1.5 * H)
            e["mcl"] = None if p0 is None or p1 is None else math.log(p1 / p0)
            pr = PRINTS.get(ev)
            e["Y"] = None if p0 is None or pr is None or pr.get("v") is None else math.log(float(pr["v"]) / (p0 * unit))
            e["print"] = None if pr is None else float(pr["v"])
            out.append(e)
    return sorted(out, key=lambda e: (e["close"], e["series"]))


def day_means(events):
    return cell.by_day(events)


def st_of(vals):
    s = cell.stats(vals)
    return s


def fmt(s, unit="c"):
    if s["n"] == 0:
        return "n=0"
    t = "n/a" if s["t"] is None else f"{s['t']:.2f}"
    return f"n={s['n']} {s['mean']:+.2f}{unit} t {t} lost {s['lost']}"


def fmt_row(label, s):
    t = "n/a" if s["t"] is None else f"{s['t']:.2f}"
    m = "n/a" if s["mean"] is None else f"{s['mean']:+.2f}c"
    w = "n/a" if s["worst"] is None else f"{s['worst']:+.1f}c"
    return f"| {label} | {s['n']} | {m} | {t} | {s['lost']} | {w} |"


HEAD = "| group | days | net/day | t | losing days | worst day |\n|---|---|---|---|---|---|"


# ---------------------------------------------------------------- day-level regime variables
def z_by_series(close_events, key):
    """standardise the variable per series by the sd over every close with data (scale only; sign untouched)."""
    sd = {}
    for s in sorted({s for s, _ in close_events}):
        vals = [v for (ss, _), v in close_events.items() if ss == s and v is not None]
        sd[s] = statistics.pstdev(vals) if len(vals) > 3 else None
    return sd


def regime_vars(series_list, all_closes):
    """{(series, day): {'m24':..., 'mpr':...}} at the NOMINAL entry (close - 1 h) for every close of the series
    in the candle history (not only the cell's events), then day-level z = mean of the standardised value over `series_list`."""
    raw = {"m24": {}, "mpr": {}}
    for (s, ev, close) in all_closes:
        if s not in series_list:
            continue
        t = close - H
        raw["m24"][(s, ev)] = m24_at(s, t)
        raw["mpr"][(s, ev)] = mpr_at(s, t, ev)
    out = {}
    for k in ("m24", "mpr"):
        sd = z_by_series(raw[k], k)
        perday = {}
        for (s, ev), v in raw[k].items():
            if v is None or not sd.get(s):
                continue
            perday.setdefault(day(PRINTS_CLOSE[ev]), []).append(v / sd[s])
        out[k] = {d: statistics.fmean(v) for d, v in perday.items()}
        out[k + "_sd"] = sd
        out[k + "_raw"] = raw[k]
    return out


# ---------------------------------------------------------------- analysis of one pool
def regime_split(label, cell_ev, mir_ev, rv, key, thr=0.5):
    """Day-level regime by z of `key`. Returns lines. Regimes: sign (z<0 / z>=0), size (z<=-thr, |z|<thr, z>=thr), none."""
    zday = rv[key]
    L = []

    def group(pred):
        c = [e for e in cell_ev if e["day"] in zday and pred(zday[e["day"]])]
        m = [e for e in mir_ev if e["day"] in zday and pred(zday[e["day"]])]
        cd, md = dict(day_means(c)), dict(day_means(m))
        both = sorted(set(cd) & set(md))
        pair = [cd[d] + md[d] for d in both]
        return st_of(list(cd.values())), st_of(list(md.values())), st_of(pair)

    groups = [("all days with the variable", lambda z: True),
              (f"{key} < 0 (metal fell over the prior 24h/close)", lambda z: z < 0),
              (f"{key} >= 0 (metal rose or flat)", lambda z: z >= 0),
              (f"{key} z <= -{thr}", lambda z: z <= -thr),
              (f"{key} |z| < {thr}", lambda z: abs(z) < thr),
              (f"{key} z >= +{thr}", lambda z: z >= thr)]
    L.append(f"**{label}: regime = {key} (known at entry), day-level z (mean over the pool's metals), cut +-{thr}**")
    L.append("")
    L.append("| regime | cell NO 10-25: days, net/day, t, lost | mirror YES 75-90: days, net/day, t, lost | pair (cell+mirror, same day, 2 contracts): days, net/day, t |")
    L.append("|---|---|---|---|")
    for name, pred in groups:
        c, m, p = group(pred)
        pt = "n/a" if p["t"] is None else f"{p['t']:.2f}"
        pm = "n/a" if p["mean"] is None else f"{p['mean']:+.2f}c"
        L.append(f"| {name} | {fmt(c)} | {fmt(m)} | n={p['n']} {pm} t {pt} |")
    nodata = [e for e in cell_ev if e["day"] not in zday]
    L.append("")
    L.append(f"cell events with no value of {key}: {len(nodata)} events on {len({e['day'] for e in nodata})} days "
             f"(excluded from the regime rows, included in 'all days' of the cell table above)")
    return L


def expost_split(label, cell_ev, mir_ev, key="mcl", thr=0.5):
    """ex-post split by the metal's move from entry to close (NOT known at entry). Event-level z by series."""
    L = []
    vals = {}
    for e in cell_ev + mir_ev:
        if e[key] is not None:
            vals.setdefault(e["series"], []).append(e[key])
    sd = {s: statistics.pstdev(v) for s, v in vals.items() if len(v) > 3 and statistics.pstdev(v) > 0}

    def sel(evs, pred):
        return [e for e in evs if e[key] is not None and e["series"] in sd and pred(e[key] / sd[e["series"]])]

    L.append(f"**{label}: ex-post split by {key} = metal move entry -> close (z by series sd; NOT known at entry)**")
    L.append("")
    L.append("| ex-post move | cell NO 10-25 | share of events | mirror YES 75-90 | share |")
    L.append("|---|---|---|---|---|")
    for name, pred in [("all", lambda z: True), ("fell (z<0)", lambda z: z < 0), ("rose/flat (z>=0)", lambda z: z >= 0),
                       (f"fell by >= {thr} sd", lambda z: z <= -thr), (f"|move| < {thr} sd", lambda z: abs(z) < thr),
                       (f"rose by >= {thr} sd", lambda z: z >= thr)]:
        c, m = sel(cell_ev, pred), sel(mir_ev, pred)
        L.append(f"| {name} | {fmt(st_of([v for _, v in day_means(c)]))} | {len(c)}/{len(sel(cell_ev, lambda z: True))} | "
                 f"{fmt(st_of([v for _, v in day_means(m)]))} | {len(m)}/{len(sel(mir_ev, lambda z: True))} |")
    L.append("")
    L.append("sd of the 1-hour move (bp): " + ", ".join(f"{s} {10000 * v:.1f}" for s, v in sd.items()))
    return L


def calibration(label, cell_ev):
    """decompose the cell's pay: realised = (mid - hit) - half-spread - fee, per rung, then rung -> event -> day."""
    rungs = [(e, r) for e in cell_ev for r in e["rungs"]]
    n = len(rungs)
    mid = statistics.fmean(r["mid"] for _, r in rungs)
    hit = 100 * statistics.fmean(r["pay"] for _, r in rungs)
    hs = statistics.fmean((r["ya"] - r["yb"]) * 50 for _, r in rungs)
    fee = statistics.fmean(r["fee"] for _, r in rungs)
    # expected net if YES hit rate == YES mid: NO win prob = 1 - mid; paid 1 - yb  => (yb - mid) - fee
    exp_cal = statistics.fmean((r["yb"] * 100 - r["mid"]) - r["fee"] for _, r in rungs)
    real = statistics.fmean(r["net"] for _, r in rungs)
    # day-level of the calibration gap (mid - hit) in c, and of the calibrated-expected net
    gap_ev = [dict(e, net=statistics.fmean(r["mid"] - 100 * r["pay"] for r in e["rungs"])) for e in cell_ev]
    exp_ev = [dict(e, net=statistics.fmean((r["yb"] * 100 - r["mid"]) - r["fee"] for r in e["rungs"])) for e in cell_ev]
    gd = st_of([v for _, v in day_means(gap_ev)])
    ed = st_of([v for _, v in day_means(exp_ev)])
    L = [f"**{label}: calibration of the cell ({len(cell_ev)} events, {n} rungs, {len({e['day'] for e in cell_ev})} days)**", ""]
    L.append(f"- mean YES mid {mid:.2f}c; YES hit rate {hit:.2f}c (so mid - hit = {mid - hit:+.2f}c, the whole 'longshot premium' in c a contract)")
    L.append(f"- mean half-spread paid {hs:.2f}c, mean taker fee {fee:.2f}c")
    L.append(f"- expected net if hit rate == mid (calibrated ladder): {exp_cal:+.2f}c per rung (= -(half-spread) - fee); day-level {fmt(ed)}")
    L.append(f"- realised net {real:+.2f}c per rung = (mid - hit) {mid - hit:+.2f} - half-spread {hs:.2f} - fee {fee:.2f} = {mid - hit - hs - fee:+.2f} (identity check)")
    L.append(f"- day-level (mid - hit): {fmt(gd)}  <- the calibration gap, its own t")
    return L, {"mid": mid, "hit": hit, "gap": mid - hit, "exp_cal": exp_cal, "real": real}


def counterfactual(label, cell_ev, mir_ev, mu_key, scale_sd=False):
    """Remove the sample-mean 1-hour drift of the metal and re-score the same rungs.
    pay_cf = 1 iff print * exp(-mu) > strike.  mu = per-series mean of `mu_key` over the cell AND mirror events
    (in-sample decomposition, not a test)."""
    mu = {}
    for s in MAIN:
        v = [e[mu_key] for e in cell_ev + mir_ev if e["series"] == s and e[mu_key] is not None and e["print"] is not None]
        mu[s] = statistics.fmean(v) if v else 0.0
    mu_se = {s: (statistics.stdev([e[mu_key] for e in cell_ev + mir_ev if e["series"] == s and e[mu_key] is not None]) /
                 math.sqrt(len([e for e in cell_ev + mir_ev if e["series"] == s and e[mu_key] is not None]))) for s in MAIN}

    def rescore(evs, side):
        out = []
        for e in evs:
            if e["print"] is None:
                continue
            nets = []
            for r in e["rungs"]:
                yes = 1.0 if e["print"] * math.exp(-mu[e["series"]]) > r["K"] else 0.0
                if side == "no":
                    nets.append(((1.0 - yes) - r["px"]) * 100 - r["fee"])
                else:
                    nets.append((yes - r["px"]) * 100 - r["fee"])
            out.append(dict(e, net=statistics.fmean(nets)))
        return out

    c0 = [dict(e) for e in cell_ev if e["print"] is not None]
    cf = rescore(cell_ev, "no")
    m0 = [dict(e) for e in mir_ev if e["print"] is not None]
    mf = rescore(mir_ev, "yes")
    # sanity: rescoring with mu=0 must reproduce the realised net (checked in main)
    L = [f"**{label}: drift removed ({mu_key}); mean per series: " +
         ", ".join(f"{s} {10000 * mu[s]:+.2f} bp (se {10000 * mu_se[s]:.2f})" for s in MAIN) + "**", ""]
    L.append("| score | cell NO 10-25 (days) | mirror YES 75-90 (days) |")
    L.append("|---|---|---|")
    L.append(f"| as realised | {fmt(st_of([v for _, v in day_means(c0)]))} | {fmt(st_of([v for _, v in day_means(m0)]))} |")
    L.append(f"| drift removed (print x exp(-mu)) | {fmt(st_of([v for _, v in day_means(cf)]))} | {fmt(st_of([v for _, v in day_means(mf)]))} |")
    return L, mu


def blocks(label, vals_by_day, lens=(1, 5, 10), n=5000, seed=7):
    """moving-block bootstrap of the mean of the day series (days in date order), plus lag-1 autocorrelation n_eff."""
    v = [x for _, x in vals_by_day]
    n0 = len(v)
    mean = statistics.fmean(v)
    L = [f"**{label}: dependence across close days (n = {n0} days, mean {mean:+.2f}c)**", ""]
    if n0 > 3:
        mu = mean
        c0 = [x - mu for x in v]
        rho = sum(c0[i] * c0[i + 1] for i in range(n0 - 1)) / sum(x * x for x in c0)
        neff = n0 * (1 - rho) / (1 + rho) if rho > -0.99 else n0
        L.append(f"- lag-1 autocorrelation of the daily net {rho:+.3f}; n_eff = n(1-rho)/(1+rho) = {neff:.1f}")
        # Newey-West t, lag 5
        lag = 5
        g0 = sum(x * x for x in c0) / n0
        s2 = g0
        for k in range(1, lag + 1):
            gk = sum(c0[i] * c0[i + k] for i in range(n0 - k)) / n0
            s2 += 2 * (1 - k / (lag + 1)) * gk
        L.append(f"- Newey-West (lag 5) t of the mean: {mean / math.sqrt(s2 / n0):.2f} (plain t {mean / (statistics.stdev(v) / math.sqrt(n0)):.2f})")
    rng = random.Random(seed)
    for b in lens:
        means = []
        for _ in range(n):
            s = []
            while len(s) < n0:
                i = rng.randrange(0, n0)
                s.extend(v[i:i + b] if i + b <= n0 else v[i:] + v[:i + b - n0])
            means.append(statistics.fmean(s[:n0]))
        means.sort()
        lo, hi = means[int(0.025 * n)], means[int(0.975 * n)]
        p = sum(1 for m in means if m <= 0) / n
        L.append(f"- moving-block bootstrap, block {b} day(s), {n} draws: 95% CI [{lo:+.2f}, {hi:+.2f}]c, P(mean <= 0) = {p:.3f}")
    return L


def main():
    results = cell.binary(panel.outcomes(DATA))
    names = list(MAIN) + list(PLACEBO)
    hist = cell.collect(panel.history_frames(DATA), results, names, {"main": WINDOW})["main"]
    # every close in the candle history for the regime variables (nominal entry = close - 1 h)
    global PRINTS_CLOSE
    PRINTS_CLOSE = {ev: v["close"] for ev, v in PRINTS.items() if v.get("close")}
    all_closes = [(v["series"], ev, v["close"]) for ev, v in PRINTS.items()
                  if v.get("series") in names and v.get("close")]
    out = []
    P = out.append
    P("# P6 shoulder-vs-drift audit: raw output of p6_shoulder_drift_audit.py\n")
    P(f"data: tick = {time.strftime('%Y-%m-%d %H:%MZ', time.gmtime(max(r[0] for r in CANDLES['KXGOLDPERP'])))} (last gold perp candle end)\n")

    # ---------------- (a) reproduction against cell.py's own functions
    P("## (a) reproduction with cell.py's own collect/score, entry ts kept\n")
    cell_all, mir_all = {}, {}
    for pool_name, pool in (("MAIN gold+silver", MAIN), ("PLACEBO KXWTI", ("KXWTI",)), ("PLACEBO KXCOPPERD", ("KXCOPPERD",))):
        c = [e for e in build(hist, BAND, "no") if e["series"] in pool]
        m = [e for e in build(hist, BAND, "no", mirror=True) if e["series"] in pool]
        # identical to cell.events_of?
        ref_c = [e for e in cell.events_of(hist, BAND, "no", MAXSPREAD) if e["series"] in pool]
        ref_m = [e for e in cell.events_of(hist, BAND, "no", MAXSPREAD, mirror=True) if e["series"] in pool]
        ok_c = [(e["event"], round(e["net"], 9)) for e in c] == [(e["event"], round(e["net"], 9)) for e in ref_c]
        ok_m = [(e["event"], round(e["net"], 9)) for e in m] == [(e["event"], round(e["net"], 9)) for e in ref_m]
        cell_all[pool_name], mir_all[pool_name] = c, m
        pc, pm = cell.pooled(c), cell.pooled(m)
        P(f"- {pool_name}: cell {len(c)} events / {pc['n']} days, net/day {pc['mean']:+.2f}c t {pc['t']:.2f}, lost {pc['lost']}; "
          f"mirror {len(m)} events / {pm['n']} days, {pm['mean']:+.2f}c t {pm['t']:.2f}, lost {pm['lost']}; "
          f"identical to cell.events_of: cell {ok_c}, mirror {ok_m}")
    P("")
    mc, mm = cell_all["MAIN gold+silver"], mir_all["MAIN gold+silver"]
    # sample accounting
    cal_days = sorted({day(v["close"]) for ev, v in PRINTS.items() if v.get("series") in MAIN and v.get("close")})
    hist_ev = {ev for ev, v in PRINTS.items() if v.get("series") in MAIN and v.get("src") == "history"}
    P(f"- gold/silver daily closes with a print: {len({ev for ev, v in PRINTS.items() if v.get('series') in MAIN})} events "
      f"(history/candle src {len(hist_ev)}; recorded {len({ev for ev, v in PRINTS.items() if v.get('series') in MAIN}) - len(hist_ev)}); "
      f"{len(cal_days)} distinct close days; first {cal_days[0]}, last {cal_days[-1]}")
    P(f"- cell events by series: " + ", ".join(f"{s} {sum(1 for e in mc if e['series'] == s)}" for s in MAIN) +
      f"; entry frame ts range {day(min(e['ts'] for e in mc))} .. {day(max(e['ts'] for e in mc))}")
    hours = sorted({round((e["close"] - e["ts"]) / H, 2) for e in mc})
    P(f"- hours between entry quote and close across cell events: {hours}")
    P("")

    # ---------------- sanity: perp vs print units
    P("## unit/basis check: ln(print / (perp close at the entry candle x unit)) over ALL gold/silver closes\n")
    for s in MAIN:
        ys = []
        for ev, v in PRINTS.items():
            if v.get("series") == s and v.get("close"):
                p0 = px_at(PERP[s][0], v["close"] - H, 3 * H)
                if p0:
                    ys.append(math.log(float(v["v"]) / (p0 * PERP[s][1])))
        P(f"- {s}: n={len(ys)} mean {10000 * statistics.fmean(ys):+.1f} bp, sd {10000 * statistics.stdev(ys):.1f} bp, "
          f"median {10000 * statistics.median(ys):+.1f} bp")
    P("")

    # ---------------- (b) regimes
    P("## (b) regime splits, gold + silver pooled by close day\n")
    rv = regime_vars(MAIN, all_closes)
    P(f"m24 sd per series (bp): " + ", ".join(f"{s} {10000 * v:.0f}" for s, v in rv["m24_sd"].items()) +
      f"; mpr sd (bp): " + ", ".join(f"{s} {10000 * v:.0f}" for s, v in rv["mpr_sd"].items()))
    mean_m24 = {s: statistics.fmean([v for (ss, _), v in rv["m24_raw"].items() if ss == s and v is not None]) for s in MAIN}
    P("mean 24h move over every close day with data (bp/day): " + ", ".join(f"{s} {10000 * v:+.1f}" for s, v in mean_m24.items()))
    P(f"day-level m24 available on {len(rv['m24'])} close days, mpr on {len(rv['mpr'])}\n")
    for key in ("m24", "mpr"):
        for line in regime_split("gold+silver", mc, mm, rv, key):
            P(line)
        P("")
    for line in expost_split("gold+silver", mc, mm, "mcl"):
        P(line)
    P("")
    for line in expost_split("gold+silver", mc, mm, "Y"):
        P(line)
    P("")

    # ---------------- (c) calibration
    P("## (c) calibration: what the cell pays if the YES hit rate equals the mid\n")
    lines, cal_main = calibration("gold+silver", mc)
    for line in lines:
        P(line)
    P("")
    P("the same by ex-ante regime (m24 day z):")
    P("")
    zd = rv["m24"]
    for name, pred in (("m24 z < 0", lambda z: z < 0), ("m24 z >= 0", lambda z: z >= 0)):
        sub = [e for e in mc if e["day"] in zd and pred(zd[e["day"]])]
        if sub:
            l2, _ = calibration(name, sub)
            for line in l2:
                P(line)
            P("")
    P("by metal:\n")
    for s in MAIN:
        sub = [e for e in mc if e["series"] == s]
        l2, _ = calibration(s, sub)
        for line in l2:
            P(line)
        P("")
    P("## (c2) drift counterfactual: re-score the SAME rungs with the sample-mean entry->close drift removed\n")
    for key in ("mcl", "Y"):
        lines, mu = counterfactual("gold+silver", mc, mm, key)
        for line in lines:
            P(line)
        P("")
    # identity check for the counterfactual machinery: mu = 0 reproduces realised
    z = {s: 0.0 for s in MAIN}
    chk = []
    for e in mc:
        if e["print"] is None:
            continue
        nets = [(((1.0 if e["print"] > r["K"] else 0.0) * -1 + 1.0) - r["px"]) * 100 - r["fee"] for r in e["rungs"]]
        chk.append(abs(statistics.fmean(nets) - e["net"]))
    P(f"identity check (mu=0 reproduces realised net, strike from id vs the recorded outcome): max |diff| {max(chk):.6f}c over {len(chk)} events; "
      f"events whose print/strike result disagrees with the venue's result: "
      f"{sum(1 for e in mc if e['print'] is not None and any((1.0 if e['print'] > r['K'] else 0.0) != r['pay'] for r in e['rungs']))}\n")

    # ---------------- n_eff
    P("## n_eff: independent close days\n")
    dm = day_means(mc)
    for line in blocks("gold+silver cell", dm):
        P(line)
    # gold/silver correlation of event nets on common days
    g = {e["day"]: e["net"] for e in mc if e["series"] == "KXGOLDD"}
    s_ = {e["day"]: e["net"] for e in mc if e["series"] == "KXSILVERD"}
    both = sorted(set(g) & set(s_))
    P(f"- gold and silver both in the cell on {len(both)} close days (of {len(dm)}); the other {len(dm) - len(both)} days have one metal")
    if len(both) > 3:
        a, b = [g[d] for d in both], [s_[d] for d in both]
        ma, mb = statistics.fmean(a), statistics.fmean(b)
        corr = sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
        P(f"- correlation of gold and silver event nets on those days: {corr:+.2f}")
    ev_t = cell.stats([e["net"] for e in mc])
    P(f"- by event (gold and silver counted separately, NOT independent): {fmt(ev_t)}")
    P("")

    # ---------------- (d) placebos
    P("## (d) placebos with the same machinery\n")
    for pool_name, series in (("PLACEBO KXWTI", "KXWTI"), ("PLACEBO KXCOPPERD", "KXCOPPERD")):
        c, m = cell_all[pool_name], mir_all[pool_name]
        P(f"### {pool_name}\n")
        P(f"cell {fmt(st_of([v for _, v in day_means(c)]))}; mirror {fmt(st_of([v for _, v in day_means(m)]))}; "
          f"first perp candle {day(PX[PERP[series][0]][0][0])}\n")
        rvp = regime_vars((series,), all_closes)
        P(f"m24 days {len(rvp['m24'])}, mpr days {len(rvp['mpr'])}\n")
        for key in ("m24", "mpr"):
            for line in regime_split(series, c, m, rvp, key):
                P(line)
            P("")
        for line in expost_split(series, c, m, "mcl"):
            P(line)
        P("")
        l2, _ = calibration(series, c)
        for line in l2:
            P(line)
        P("")
    return out


if __name__ == "__main__":
    print("\n".join(main()))
