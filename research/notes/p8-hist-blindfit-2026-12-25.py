#!/usr/bin/env python3
"""P8 blind, from-scratch measurement: do daily commodity ladders centre on the settlement print?

For every event of KXGOLDD, KXSILVERD, KXCOPPERD, KXWTI, KXBRENTD, KXNATGASD that has hourly candle frames
(engine.panel.history_frames), and for H in {2h, 4h, 24h} before the event's close:
  * take the last (global, hourly) frame with ts <= close - H            (no look-ahead: frame ts is the END of its hour)
  * keep rungs of that event with strike type 'greater', 0 < yb < ya (two-sided), mid = (yb+ya)/2, 0.03 < mid < 0.97
  * need >= 4 such rungs
  * fit mid_i = 1 - Phi((K_i - c)/s) by least squares over (c, s>0)  [scipy least_squares, trf, params (c, ln s),
    ln s bounded to [ln(1e-6*median K), ln(10*median K)], 5 starts: probit-OLS start and 4 perturbations; best SSE wins]
  * z = (print - c)/s, print = settlement print of the event (engine.panel.prints), bps = 1e4*(print-c)/c
Report per series and pooled, per horizon, per split (train: event close date (UTC) < 2026-12-01; test: >=):
  n events, mean z, sd z (ddof 1), mean bps, 95% percentile bootstrap CI resampling EVENTS (B=10000, seed 20261225).
Pooled also gets a day-cluster bootstrap (resamples UTC close dates) because commodities share shocks.
Nothing here is tuned after seeing results: the rules above were fixed before the first fit was run.
Run:  python3 research/notes/p8-hist-blindfit-2026-12-25.py   (reads data/ only; writes the .md and .csv next to it)
"""
from __future__ import annotations

import collections
import csv
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

ROOT = Path("/home/claude/kalshi-capital")
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = str(ROOT / "data")
SERIES = ["KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXWTI", "KXBRENTD", "KXNATGASD"]
HORIZONS = [2, 4, 24]
SPLIT_TS = 1796083200.0          # 2026-12-01 00:00:00 UTC (checked below)
MIN_RUNGS, LO, HI = 4, 0.03, 0.97
B, SEED = 10000, 20261225
OUT_MD = ROOT / "research/notes/p8-hist-blindfit-2026-12-25.md"
OUT_CSV = ROOT / "research/notes/p8-hist-blindfit-2026-12-25-events.csv"
assert time.strftime("%Y-%m-%d", time.gmtime(SPLIT_TS)) == "2026-12-01"
DST_END = 1793512800.0           # 2026-11-01 06:00 UTC; before it ET is EDT


def utc(ts):
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(ts))


def nominal_close(series, ts):
    """Expected UTC time-of-day of the close for the series on that date (5pm ET metals/Brent/gas, 2:30pm ET WTI)."""
    edt = ts < DST_END
    return ("18:30" if edt else "19:30") if series == "KXWTI" else ("21:00" if edt else "22:00")


# ----------------------------------------------------------------------------------------------- fit
def fit(K, y):
    """Least squares for y = 1 - Phi((K-c)/s). Returns (c, s, sse, at_bound, ok)."""
    K = np.asarray(K, float)
    y = np.asarray(y, float)
    med = float(np.median(np.abs(K))) or 1.0
    lo_ls, hi_ls = math.log(1e-6 * med), math.log(10 * med)
    zq = norm.ppf(1 - y)                       # K = c + s * zq   (probit-linear start)
    A = np.vstack([np.ones_like(zq), zq]).T
    (c0, s0), *_ = np.linalg.lstsq(A, K, rcond=None)
    if not (s0 > 0 and math.isfinite(s0)):
        s0 = max(float(np.ptp(K)) / 4.0, 1e-6 * med)
    s0 = min(max(s0, math.exp(lo_ls) * 1.01), math.exp(hi_ls) * 0.99)
    rng = float(np.ptp(K)) or 1.0

    def res(p):
        return y - norm.cdf((p[0] - K) / math.exp(p[1]))

    best = None
    for dc, ms in [(0, 1), (0, 0.5), (0, 2), (0.25 * rng, 1), (-0.25 * rng, 1)]:
        p0 = [c0 + dc, math.log(s0 * ms)]
        p0[1] = min(max(p0[1], lo_ls + 1e-6), hi_ls - 1e-6)
        try:
            r = least_squares(res, p0, bounds=([-np.inf, lo_ls], [np.inf, hi_ls]), method="trf",
                              xtol=1e-12, ftol=1e-12, gtol=1e-12, max_nfev=2000)
        except Exception:
            continue
        if best is None or r.cost < best.cost:
            best = r
    if best is None:
        return None
    c, ls = float(best.x[0]), float(best.x[1])
    at_bound = (ls - lo_ls < 1e-4) or (hi_ls - ls < 1e-4)
    return c, math.exp(ls), 2 * float(best.cost), at_bound, bool(best.success)


# ----------------------------------------------------------------------------------------------- load
def load():
    hm = panel.history_markets(DATA)
    pr = panel.prints(DATA)
    ev = collections.defaultdict(list)           # event -> history_markets rows
    for mid, r in hm.items():
        if r["m"].get("series") in SERIES:
            ev[r["m"]["event"]].append(r)
    frames = {}                                  # frame ts -> {event: [records]}
    for f in panel.history_frames(DATA):
        d = frames.setdefault(f["ts"], collections.defaultdict(list))
        for m in f["markets"]:
            if m.get("series") in SERIES:
                d[m["event"]].append(m)
    return hm, pr, ev, frames


def main():
    hm, pr, ev, frames = load()
    fts = sorted(frames)
    audit = collections.OrderedDict()
    audit["history markets (all series)"] = len(hm)
    audit["events in the six series"] = len(ev)
    audit["frames (hourly), first/last"] = f"{len(fts)}, {utc(fts[0])} / {utc(fts[-1])}"
    audit["frame ts not on the hour"] = sum(1 for t in fts if t % 3600)
    vals = [x for d in frames.values() for L in d.values() for m in L for x in (m.get("yb"), m.get("ya")) if x is not None]
    audit["yb/ya min, max (units: dollars of a $1 payout)"] = f"{min(vals)}, {max(vals)}"

    # ---- event table, dedup, flags
    E = {}
    excluded = []
    for e, rows in ev.items():
        m0 = rows[0]["m"]
        ser = m0["series"]
        closes = {r["m"]["close"] for r in rows}
        exps = {r["m"]["exp"] for r in rows}
        vs = {r.get("v") for r in rows}
        p = pr.get(e)
        types = collections.Counter((r["m"].get("strike") or {}).get("type") for r in rows)
        E[e] = dict(event=e, series=ser, close=min(closes), n_close=len(closes), n_exp=len(exps),
                    close_ne_exp=any(r["m"]["close"] != r["m"]["exp"] for r in rows),
                    rung_vs=len(vs), print=(p or {}).get("v"), print_src=(p or {}).get("src"), types=types,
                    nrung=len(rows), tod=time.strftime("%H:%M", time.gmtime(min(closes))))
        E[e]["flag_close"] = E[e]["tod"] != nominal_close(ser, min(closes))
    # duplicate events: same series and same close timestamp
    grp = collections.defaultdict(list)
    for e, x in E.items():
        grp[(x["series"], x["close"])].append(e)
    dups = {k: v for k, v in grp.items() if len(v) > 1}
    audit["(series, close) groups with >1 event id"] = {f"{k[0]} {utc(k[1])}": v for k, v in dups.items()}
    drop = set()
    for k, ids in dups.items():
        # keep the event whose rungs all have close == exp; then the one with more rungs carrying frames; then id order
        def key(e):
            nfr = sum(1 for t in fts if e in frames[t])
            return (E[e]["close_ne_exp"], -nfr, e)
        ids = sorted(ids, key=key)
        for e in ids[1:]:
            drop.add(e)
            excluded.append((e, f"duplicate of {ids[0]} (same series and close)"))
    audit["events with several prints among rungs"] = sum(1 for x in E.values() if x["rung_vs"] > 1)
    audit["events with a close that differs between rungs"] = sum(1 for x in E.values() if x["n_close"] > 1)
    audit["events with a rung whose close != exp"] = sorted(e for e, x in E.items() if x["close_ne_exp"])
    audit["events whose close time-of-day is not the series' nominal one"] = sorted(
        (e, E[e]["tod"]) for e in E if E[e]["flag_close"])
    audit["events with no print"] = sorted(e for e, x in E.items() if x["print"] is None)
    audit["print source"] = dict(collections.Counter(x["print_src"] for x in E.values()))
    audit["rung strike types (all events)"] = dict(sum((x["types"] for x in E.values()), collections.Counter()))
    # does the print agree with the venue's yes/no results? (res = 1 iff print > floor)
    mism = ties = tot = 0
    for e, rows in ev.items():
        v = E[e]["print"]
        for r in rows:
            fl = (r["m"].get("strike") or {}).get("floor")
            if v is None or fl is None or r.get("res") is None or (r["m"]["strike"].get("type") != "greater"):
                continue
            tot += 1
            ties += v == fl
            mism += (r["res"] == 1.0) != (v > fl)
    audit["rungs checked res vs (print > floor); mismatches; print == floor ties"] = f"{tot}; {mism}; {ties}"
    audit["settle ts minus close, minutes (min, median, max) over events"] = "%.0f, %.0f, %.0f" % tuple(
        np.percentile([(ev[e][0]["ts"] - E[e]["close"]) / 60 for e in E if ev[e][0].get("ts")], [0, 50, 100]))
    have_fr = {e for t in fts for e in frames[t]}
    audit["events with any candle frame"] = f"{sum(1 for e in E if e in have_fr)} of {len(E)}"
    first_cl = min(E[e]["close"] for e in E if e in have_fr)
    audit["earliest close of an event with frames"] = utc(first_cl)

    # ---- fits
    rows_out = []
    reasons = collections.Counter()
    for e, x in sorted(E.items(), key=lambda kv: kv[1]["close"]):
        if e in drop or x["print"] is None or e not in have_fr:
            continue
        for H in HORIZONS:
            target = x["close"] - H * 3600
            cand = [t for t in fts if t <= target]
            if not cand:
                reasons[(H, "no frame at/before target")] += 1
                continue
            t = cand[-1]
            assert t <= target < x["close"], "look-ahead guard"
            recs = frames[t].get(e, [])
            ok = []
            for m in recs:
                st = m.get("strike") or {}
                if st.get("type") != "greater" or st.get("floor") is None:
                    reasons[(H, "rung not 'greater'")] += 1
                    continue
                yb, ya = m.get("yb"), m.get("ya")
                if yb is None or ya is None or not (ya > yb > 0):
                    continue
                mid = (yb + ya) / 2
                if LO < mid < HI:
                    ok.append((float(st["floor"]), mid))
            if len(ok) < MIN_RUNGS:
                reasons[(H, "event has <4 usable rungs in the frame (frame holds %s)" % ("none" if not recs else "some"))] += 1
                continue
            ok.sort()
            Ks = [k for k, _ in ok]
            r = fit(Ks, [y for _, y in ok])
            if r is None:
                reasons[(H, "optimiser failed")] += 1
                continue
            c, s, sse, atb, succ = r
            z = (x["print"] - c) / s
            rows_out.append(dict(series=x["series"], event=e, close=x["close"], date=time.strftime("%Y-%m-%d", time.gmtime(x["close"])),
                                 split="train" if x["close"] < SPLIT_TS else "test", H=H, frame_ts=t,
                                 lag_h=(target - t) / 3600, actual_h=(x["close"] - t) / 3600, nrung=len(ok),
                                 dup_strikes=len(Ks) - len(set(Ks)), c=c, s=s, rmse=math.sqrt(sse / len(ok)), at_bound=atb,
                                 opt_ok=succ, print=x["print"], z=z, bps=1e4 * (x["print"] - c) / c,
                                 flag_close=x["flag_close"] or x["close_ne_exp"]))
    audit["fits"] = len(rows_out)
    audit["fits with s at optimiser bound"] = sum(r["at_bound"] for r in rows_out)
    audit["fits where optimiser reported not-success"] = sum(not r["opt_ok"] for r in rows_out)
    audit["fits with duplicate strikes in the rung set"] = sum(r["dup_strikes"] > 0 for r in rows_out)
    audit["fits with c <= 0"] = sum(r["c"] <= 0 for r in rows_out)

    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0].keys()))
        w.writeheader()
        w.writerows(rows_out)

    # ---- bootstrap summaries
    rng = np.random.default_rng(SEED)

    def boot(vals, fn, days=None):
        vals = np.asarray(vals, float)
        n = len(vals)
        if n < 2:
            return (float("nan"),) * 2
        if days is None:
            idx = rng.integers(0, n, size=(B, n))
            samp = vals[idx]
            stat = fn(samp)
        else:
            ud = sorted(set(days))
            dmap = {d: np.array([i for i, dd in enumerate(days) if dd == d]) for d in ud}
            stat = np.empty(B)
            for b in range(B):
                pick = rng.integers(0, len(ud), size=len(ud))
                ii = np.concatenate([dmap[ud[j]] for j in pick])
                stat[b] = fn(vals[ii][None, :])[0]
        return tuple(np.percentile(stat, [2.5, 97.5]))

    mean_ = lambda a: a.mean(axis=1)
    sd_ = lambda a: a.std(axis=1, ddof=1)

    def summ(rs, with_day=False):
        z = [r["z"] for r in rs]
        b = [r["bps"] for r in rs]
        n = len(z)
        if n == 0:
            return None
        out = dict(n=n, mz=float(np.mean(z)), sz=float(np.std(z, ddof=1)) if n > 1 else float("nan"),
                   mb=float(np.mean(b)), medz=float(np.median(z)), maxabs=float(np.max(np.abs(z))),
                   rm=float(np.sqrt(np.mean(np.square([r["rmse"] for r in rs])))))
        out["mz_ci"] = boot(z, mean_)
        out["sz_ci"] = boot(z, sd_)
        out["mb_ci"] = boot(b, mean_)
        if with_day and n > 1:
            out["mz_dci"] = boot(z, mean_, days=[r["date"] for r in rs])
        return out

    def f2(x):
        return "nan" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:+.2f}"

    def row(label, o, day=False):
        if o is None:
            return f"| {label} | 0 | | | | | |"
        s = (f"| {label} | {o['n']} | {f2(o['mz'])} [{f2(o['mz_ci'][0])}, {f2(o['mz_ci'][1])}] | "
             f"{o['sz']:.2f} [{o['sz_ci'][0]:.2f}, {o['sz_ci'][1]:.2f}] | "
             f"{o['mb']:+.1f} [{o['mb_ci'][0]:+.1f}, {o['mb_ci'][1]:+.1f}] | {f2(o['medz'])} | {o['maxabs']:.1f} |")
        if day:
            s += f" {f2(o['mz_dci'][0])}, {f2(o['mz_dci'][1])} |" if 'mz_dci' in o else " |"
        return s

    hdr = ("| group | n events | mean z [95% CI] | sd z [95% CI] | mean (print-c)/c, bp [95% CI] | median z | max abs z |")
    sep = "|---|---|---|---|---|---|---|"
    md = []
    md.append("# P8 blind history fit: ladder centre and width against the settlement print (2026-12-25)\n")
    md.append("Code: `research/notes/p8-hist-blindfit-2026-12-25.py` (run once, nothing tuned afterwards). Per-event rows: "
              "`p8-hist-blindfit-2026-12-25-events.csv`. Source: `engine.panel.history_frames / history_markets / prints` on `data/`. "
              "Frames are Kalshi hourly candles: `yb`/`ya` are the CLOSING best bid/ask of the hour ending at the frame ts (one quote an hour, "
              "dollar units 0.01-0.99, no sizes). Fit: mid = 1 - Phi((K-c)/s), least squares, scipy `least_squares` (trf) over (c, ln s), 5 starts, best SSE. "
              "z = (print - c)/s. Bootstrap: 10,000 resamples of events (percentile CI), seed 20261225. Train = event close (UTC date) before 2026-12-01, test = on/after.\n")
    md.append("If the ladder were an unbiased, calibrated forecast, mean z would be 0 and sd z 1 (mean (print-c)/c 0). "
              "Events are not independent across series (same day, shared macro shocks), so the pooled event-bootstrap CI is too narrow; "
              "the pooled tables add a day-cluster bootstrap column.\n")

    all_rs = rows_out
    for H in HORIZONS:
        md.append(f"\n## Horizon {H}h\n")
        for split in ["all", "train", "test"]:
            sel = [r for r in all_rs if r["H"] == H and (split == "all" or r["split"] == split)]
            md.append(f"\n### H={H}h, split={split}\n")
            md.append(hdr + " day-cluster CI of mean z (pooled) |")
            md.append(sep + "---|")
            for s in SERIES:
                o = summ([r for r in sel if r["series"] == s])
                md.append(row(s, o) + " |")
            o = summ(sel, with_day=True)
            md.append(row("**pooled**", o, day=True))
    # robustness (pre-specified): exclude flagged-close events; frames with lag<1h are always the case for hourly frames
    md.append("\n## Robustness (specified before running): pooled, excluding events with a non-nominal close or close != exp\n")
    md.append("| H | split | n | mean z [95% CI] | sd z [95% CI] | mean bp [95% CI] |")
    md.append("|---|---|---|---|---|---|")
    for H in HORIZONS:
        for split in ["train", "test"]:
            sel = [r for r in all_rs if r["H"] == H and r["split"] == split and not r["flag_close"]]
            o = summ(sel)
            if o:
                md.append(f"| {H}h | {split} | {o['n']} | {f2(o['mz'])} [{f2(o['mz_ci'][0])}, {f2(o['mz_ci'][1])}] | "
                          f"{o['sz']:.2f} [{o['sz_ci'][0]:.2f}, {o['sz_ci'][1]:.2f}] | {o['mb']:+.1f} [{o['mb_ci'][0]:+.1f}, {o['mb_ci'][1]:+.1f}] |")
    # fit quality / coverage
    md.append("\n## Fit quality and coverage\n")
    md.append("| H | series | events with frames | fitted | rms fit error (price units 0-1) | mean usable rungs | mean actual horizon, h (frame end to close) | s at bound |")
    md.append("|---|---|---|---|---|---|---|---|")
    ev_with = {s: sum(1 for e, x in E.items() if x["series"] == s and e in have_fr and e not in drop) for s in SERIES}
    for H in HORIZONS:
        for s in SERIES:
            sel = [r for r in all_rs if r["H"] == H and r["series"] == s]
            if sel:
                md.append(f"| {H} | {s} | {ev_with[s]} | {len(sel)} | {np.sqrt(np.mean([r['rmse']**2 for r in sel])):.4f} | "
                          f"{np.mean([r['nrung'] for r in sel]):.1f} | {np.mean([r['actual_h'] for r in sel]):.2f} | {sum(r['at_bound'] for r in sel)} |")
            else:
                md.append(f"| {H} | {s} | {ev_with[s]} | 0 | | | | |")
    md.append("\n### Events not fitted, by horizon and reason (events with frames, after de-duplication)\n")
    md.append("| H | reason | count |")
    md.append("|---|---|---|")
    for (H, why), n in sorted(reasons.items()):
        md.append(f"| {H} | {why} | {n} |")
    md.append("\n## Data audit (counts from the code)\n")
    for k, v in audit.items():
        md.append(f"- {k}: {v}")
    md.append("\n### Excluded as duplicates\n")
    for e, why in excluded:
        md.append(f"- {e}: {why}")
    OUT_MD.write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
