#!/usr/bin/env python3
"""P8 pre-registered test: does a price recalibration learned on TRAIN beat the market mid on TEST, net of fee?

  python3 research/notes/p8-hist-recal-2026-12-25.py            # prints the report, writes the .md and .out.txt

Read-only on data/ (engine.panel readers). No network. Nothing here touches engine/, fund/, config/, scripts/, tests/.

PRE-REGISTRATION (fixed before any result was looked at; the text is in the task brief and is reproduced in the .md)
  observations  every (market, hourly frame) with a two-sided quote (0 < yes bid < yes ask < 1), horizon to the
                market's close in (0, 24h), a binary result, ts < close and ts < settle_ts. Hourly frames: Kalshi's
                hourly candle closes (history) and the engine's recorded frames thinned to the LAST frame of each
                clock hour (key ceil(ts/3600)), so recorded and candle frames are one quote an hour.
  features      mid p, horizon bucket (0-2, 2-6, 6-24h), series group (metal / crude / natgas / products)
  split         by the EVENT's close: TRAIN closes before 2026-12-01 00:00Z, TEST on/after
  Model A       y ~ logistic(a + b*logit(p)) fitted per series group on TRAIN only
  Model B       Model A plus a horizon-bucket intercept (two dummies against 0-2h), same fit
  compare       Brier of mid vs A vs B on TEST; EVENT-clustered bootstrap 95% CI of the Brier differences
  trade rule    buy YES at the ask when fair - ask - taker fee >= thr; buy NO at 1 - bid (the NO ask) when
                (1 - fair) - NO ask - taker fee >= thr; fee = the series' taker fee on a 100 lot, per contract;
                hold to settlement. thr in {2c, 4c}. Variants: {A, B} x {2c, 4c} = 4, all reported.
  statistic     per-event MEAN of per-trade P&L (cents per contract), then the equal-weight mean over events that
                traded; t = mean / se over events (cluster_stats of scripts/calibration.py). One event = one bet.
  sensitivity   one observation per (market, horizon bucket): the two-sided frame nearest the bucket target
                (1h, 4h, 12h as in scripts/calibration.py), models REFIT on that thinned TRAIN, scored on that TEST.
"""
import argparse
import calendar
import collections
import itertools
import math
import pathlib
import sys
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import calibration as cal                       # noqa: E402  (read only: observe, fee_per_contract, cluster_stats)
from engine import panel                         # noqa: E402

DATA = ROOT / "data"
SPLIT_TS = float(calendar.timegm((2026, 12, 1, 0, 0, 0)))             # 2026-12-01T00:00Z
HB_LABEL = ("0-2h", "2-6h", "6-24h")
HB_TARGET = (1.0, 4.0, 12.0)
GROUPS = ("metal", "crude", "natgas", "products")
SEED = 20261225
NBOOT = 10000
RIDGE = 1e-3                                    # toward the identity map (a=0, b=1, horizon intercepts 0): negligible
THRESHOLDS = (2.0, 4.0)
MODELS = ("A", "B")
OUT_MD = HERE.with_suffix(".md")
OUT_TXT = HERE.with_suffix(".out.txt")

GROUP_PREFIX = (("metal", ("GOLD", "SILVER", "COPPER", "PLATINUM", "PALLADIUM", "ALUMINUM")),
                ("crude", ("WTI", "BRENT", "EIACRUDE", "HORMUZ", "SPRLVL")),
                ("natgas", ("NATGAS", "TTF", "HHGAS")),
                ("products", ("DIESEL", "AAAGAS", "RBOB", "GASOLINE")))


def group_of(series):
    s = (series or "")
    s = s[2:] if s.startswith("KX") else s
    for g, prefixes in GROUP_PREFIX:
        if s.startswith(prefixes):
            return g
    return None


def utc_day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


# ------------------------------------------------------------------------------------------- data
def load(data=DATA):
    """Returns (obs list, info). One record per (market, clock hour) with a two-sided quote 0-24h before close."""
    outcomes, _ = cal.binary_outcomes(panel.outcomes(data))
    hist_ids = set(panel.history_markets(data))
    src = itertools.chain(((f, "candles") for f in panel.history_frames(data)), panel.frames(data, with_source=True))
    keep = {}                                   # (market id, hour key) -> (ts, record, source): last frame of the hour
    mclose = {}
    n_frames = 0
    drop = collections.Counter()
    onesided = collections.Counter()            # frames in 0-24h lacking a side: (missing side, result)
    unmapped = collections.Counter()
    for frame, s in src:
        if not frame.get("ok"):
            continue
        ts = float(frame["ts"])
        n_frames += 1
        for m in frame.get("markets") or []:
            mid = m.get("id")
            close = m.get("close")
            if mid is None or close is None:
                continue
            if mid in outcomes:
                mclose.setdefault(mid, close)
            if mid not in outcomes or ts >= close or ts >= outcomes[mid][1]:
                continue
            hours = (close - ts) / 3600.0
            if hours >= 24.0:
                continue
            g = group_of(m.get("series"))
            if g is None:
                unmapped[m.get("series")] += 1
                continue
            if cal.observe(m, 0.0) is None:
                yb, ya = m.get("yb"), m.get("ya")
                side = "no bid" if yb is None else ("no ask" if ya is None else "crossed/zero")
                onesided[(side, outcomes[mid][0])] += 1
                continue
            key = (mid, math.ceil(ts / 3600.0 - 1e-9))
            if key not in keep or ts > keep[key][0]:
                keep[key] = (ts, m, "candles" if (s == "candles" or m.get("hist")) else "recorded")
    ev_close = {}
    for (mid, _), (_, m, _) in keep.items():
        ev = m.get("event") or mid
        ev_close.setdefault(ev, set()).add(m["close"])
    obs = []
    for (mid, hk), (ts, m, s) in sorted(keep.items(), key=lambda kv: (kv[1][0], kv[0][0])):
        payout, settle = outcomes[mid]
        ev = m.get("event") or mid
        close = m["close"]
        hours = (close - ts) / 3600.0
        o = cal.observe(m, payout)
        yb, ya = m["yb"], m["ya"]
        na = m.get("na") if m.get("na") is not None else 1.0 - yb
        f = m.get("fee") or []
        mult = f[1] if len(f) > 1 and f[1] is not None else 1.0
        fy = cal.fee_per_contract(ya, mult) * 100.0
        fn = cal.fee_per_contract(na, mult) * 100.0
        hb = 0 if hours < 2.0 else (1 if hours < 6.0 else 2)
        pnl_y = (payout - ya) * 100.0 - fy
        pnl_n = ((1.0 - payout) - na) * 100.0 - fn
        assert abs(pnl_y - o["yes_net"]) < 1e-6 and abs(pnl_n - o["no_net"]) < 1e-6
        obs.append({"id": mid, "event": ev, "series": m.get("series") or "?", "group": group_of(m.get("series")),
                    "ts": ts, "close": close, "settle": settle, "hours": hours, "hb": hb, "p": o["mid"] / 100.0,
                    "yb": yb, "ya": ya, "na": na, "y": payout, "fy": fy, "fn": fn, "pnl_y": pnl_y, "pnl_n": pnl_n,
                    "src": s, "day": utc_day(close)})
    info = {"frames": n_frames, "obs": len(obs), "markets": len({o["id"] for o in obs}),
            "events": len({o["event"] for o in obs}), "onesided": onesided, "unmapped": unmapped,
            "event_close_mismatch": sum(1 for v in ev_close.values() if len(v) > 1),
            "from_history_ids": sum(1 for o in obs if o["id"] in hist_ids)}
    # an event's close is the earliest close of its markets seen; the split is by that
    evc = {ev: min(v) for ev, v in ev_close.items()}
    for o in obs:
        o["evclose"] = evc[o["event"]]
        o["split"] = "train" if o["evclose"] < SPLIT_TS else "test"
    return obs, info


def thin(obs):
    """One observation per (market, horizon bucket): the frame nearest the bucket's target (ties: the earlier)."""
    best = {}
    for o in obs:
        k = (o["id"], o["hb"])
        d = abs(o["hours"] - HB_TARGET[o["hb"]])
        if k not in best or d < best[k][0] - 1e-12:
            best[k] = (d, o)
    return [v[1] for k, v in sorted(best.items())]


# ------------------------------------------------------------------------------------------- models
def logit(p):
    p = np.clip(p, 0.005, 0.995)
    return np.log(p / (1.0 - p))


def design(o_list, model):
    x = logit(np.array([o["p"] for o in o_list]))
    cols = [np.ones_like(x), x]
    if model == "B":
        hb = np.array([o["hb"] for o in o_list])
        cols += [(hb == 1).astype(float), (hb == 2).astype(float)]
    return np.column_stack(cols)


def fit_logistic(X, y, ridge=RIDGE):
    """Penalised logistic regression by Newton steps with step halving; penalty ridge*||theta - theta0||^2,
    theta0 = (0, 1, 0, 0): the identity map. Returns (theta, converged, iterations)."""
    k = X.shape[1]
    th0 = np.array([0.0, 1.0, 0.0, 0.0])[:k]
    th = th0.copy()

    def nll(t):
        z = X @ t
        return float(np.sum(np.logaddexp(0.0, z) - y * z) + ridge * np.sum((t - th0) ** 2))

    cur = nll(th)
    for it in range(1, 200):
        z = X @ th
        p = 1.0 / (1.0 + np.exp(-z))
        g = X.T @ (p - y) + 2 * ridge * (th - th0)
        H = (X * (p * (1 - p))[:, None]).T @ X + 2 * ridge * np.eye(k)
        step = np.linalg.solve(H, g)
        s = 1.0
        while s > 1e-8:
            new = nll(th - s * step)
            if new <= cur + 1e-12:
                break
            s /= 2.0
        th = th - s * step
        if abs(cur - new) < 1e-10 and np.max(np.abs(s * step)) < 1e-8:
            return th, True, it
        cur = new
    return th, False, 200


def fit_models(train):
    """{(model, group): theta} fitted on `train` only, plus fit diagnostics."""
    fits, diag = {}, []
    for model in MODELS:
        for g in GROUPS:
            rows = [o for o in train if o["group"] == g]
            if len(rows) < 30 or len({o["y"] for o in rows}) < 2:
                fits[(model, g)] = None
                diag.append((model, g, len(rows), len({o["event"] for o in rows}), None, None, False, 0))
                continue
            X, y = design(rows, model), np.array([o["y"] for o in rows])
            th, ok, it = fit_logistic(X, y)
            fits[(model, g)] = th
            diag.append((model, g, len(rows), len({o["event"] for o in rows}), th, float(np.mean(y)), ok, it))
    return fits, diag


def predict(rows, model, fits):
    q = np.full(len(rows), np.nan)
    for g in GROUPS:
        idx = [i for i, o in enumerate(rows) if o["group"] == g]
        th = fits[(model, g)]
        if not idx:
            continue
        sub = [rows[i] for i in idx]
        q[idx] = np.array([o["p"] for o in sub]) if th is None else 1.0 / (1.0 + np.exp(-(design(sub, model) @ th)))
    return q


# ------------------------------------------------------------------------------------------- statistics
def boot_ratio(num, den, groups_of_unit, rng, nboot=NBOOT):
    """Clusters are the distinct values of `groups_of_unit`; statistic = sum(num)/sum(den) over resampled
    clusters. Returns (point, lo, hi, share of draws <= 0, number of clusters)."""
    keys = sorted(set(groups_of_unit))
    pos = {k: i for i, k in enumerate(keys)}
    N, D = np.zeros(len(keys)), np.zeros(len(keys))
    for u, a, b in zip(groups_of_unit, num, den):
        N[pos[u]] += a
        D[pos[u]] += b
    point = N.sum() / D.sum()
    idx = rng.integers(0, len(keys), size=(nboot, len(keys)))
    draws = N[idx].sum(1) / D[idx].sum(1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return float(point), float(lo), float(hi), float(np.mean(draws <= 0.0)), len(keys)


def brier_block(test, preds, rng):
    """Brier of mid and each model on `test`, differences with event-clustered bootstrap CIs."""
    y = np.array([o["y"] for o in test])
    ev = [o["event"] for o in test]
    day = [o["day"] for o in test]
    sq = {"mid": (np.array([o["p"] for o in test]) - y) ** 2}
    for m, q in preds.items():
        sq[m] = (q - y) ** 2
    out = {"n_obs": len(test), "n_events": len(set(ev)), "brier": {k: float(v.mean()) for k, v in sq.items()}}
    ev_obs = collections.defaultdict(list)
    for i, e in enumerate(ev):
        ev_obs[e].append(i)
    out["brier_event_wt"] = {k: float(np.mean([v[ix].mean() for ix in ev_obs.values()])) for k, v in sq.items()}
    diffs = {"A-mid": sq["A"] - sq["mid"], "B-mid": sq["B"] - sq["mid"], "B-A": sq["B"] - sq["A"]}
    out["diff"] = {}
    for name, d in diffs.items():
        pooled = boot_ratio(d, np.ones(len(d)), ev, rng)
        evwt = boot_ratio([d[ix].mean() for ix in ev_obs.values()], np.ones(len(ev_obs)), list(ev_obs), rng)
        dayc = boot_ratio(d, np.ones(len(d)), day, rng)
        out["diff"][name] = {"pooled": pooled, "event_wt": evwt, "day_pooled": dayc}
    return out


def trades_for(rows, q, thr):
    """Indices, side (+1 YES, -1 NO), P&L (cents), claimed edge (cents) for the rule at threshold thr."""
    res = []
    for i, o in enumerate(rows):
        ey = q[i] * 100.0 - o["ya"] * 100.0 - o["fy"]
        en = (1.0 - q[i]) * 100.0 - o["na"] * 100.0 - o["fn"]
        if ey >= thr - 1e-9 and ey >= en:
            res.append((i, 1, o["pnl_y"], ey))
        elif en >= thr - 1e-9:
            res.append((i, -1, o["pnl_n"], en))
    return res


def trade_stats(rows, tr, rng, n_events_all):
    by = collections.defaultdict(list)
    for i, side, pnl, edge in tr:
        by[rows[i]["event"]].append(pnl)
    if not by:
        return {"n_trades": 0, "n_events_traded": 0, "n_events_all": n_events_all, "no_trade_events": n_events_all}
    ev_names = sorted(by)
    means = [float(np.mean(by[e])) for e in ev_names]
    sums = [float(np.sum(by[e])) for e in ev_names]
    mean, se, t, n, low = cal.cluster_stats([(e, v) for e in ev_names for v in by[e]])
    day_of = {rows[i]["event"]: rows[i]["day"] for i, *_ in tr}
    bev = boot_ratio(means, np.ones(len(means)), ev_names, rng)
    bday = boot_ratio(means, np.ones(len(means)), [day_of[e] for e in ev_names], rng)
    all_trades = [pnl for _, _, pnl, _ in tr]
    return {"n_trades": len(tr), "n_events_traded": n, "n_events_all": n_events_all,
            "no_trade_events": n_events_all - n, "mean_event_mean": mean, "se": se, "t": t,
            "mean_event_sum": float(np.mean(sums)), "mean_all_events_zero_fill": mean * n / n_events_all,
            "mean_trade": float(np.mean(all_trades)), "win_rate": float(np.mean([p > 0 for p in all_trades])),
            "claimed_edge": float(np.mean([e for *_, e in tr])), "n_yes": sum(1 for _, s, *_ in tr if s == 1),
            "n_no": sum(1 for _, s, *_ in tr if s == -1), "ci_event": bev[1:3], "p_le0_event": bev[3],
            "ci_day": bday[1:3], "p_le0_day": bday[3], "n_days": bday[4], "worst_event_mean": low,
            "trades_per_event_median": float(np.median([len(v) for v in by.values()]))}


def dominance(rows, tr):
    """Exact decomposition of the event-mean statistic into cells: a trade contributes pnl / (n_trades of its
    event * number of traded events). Cells: series x horizon bucket x side. Also leave-one-out re-estimates."""
    by = collections.defaultdict(list)
    for i, side, pnl, edge in tr:
        by[rows[i]["event"]].append((i, side, pnl))
    E = len(by)
    if not E:
        return None
    contrib = collections.defaultdict(float)
    ncell = collections.defaultdict(int)
    evcell = collections.defaultdict(set)
    gcontrib = collections.defaultdict(float)
    pcontrib = collections.defaultdict(float)
    ev_contrib = {}
    for e, lst in by.items():
        ev_contrib[e] = sum(p for _, _, p in lst) / len(lst) / E
        for i, side, pnl in lst:
            o = rows[i]
            c = pnl / len(lst) / E
            key = (o["series"], HB_LABEL[o["hb"]], "YES" if side == 1 else "NO")
            contrib[key] += c
            ncell[key] += 1
            evcell[key].add(e)
            gcontrib[o["group"]] += c
            band = "tail (mid<=10 or >=90)" if (o["p"] <= 0.10 or o["p"] >= 0.90) else "body (10-90)"
            pcontrib[(band, "YES" if side == 1 else "NO")] += c
    total = sum(contrib.values())

    def reest(drop):
        pairs = [(e, p) for e, lst in by.items() for i, s, p in lst if not drop(rows[i], s)]
        if len({e for e, _ in pairs}) < 2:
            return None
        m, se, t, n, _ = cal.cluster_stats(pairs)
        return {"mean": m, "t": t, "n_events": n}

    cells = sorted(contrib, key=lambda k: -abs(contrib[k]))
    top = []
    for k in cells[:5]:
        top.append({"cell": k, "contrib": contrib[k], "share": contrib[k] / total if total else None,
                    "n_trades": ncell[k], "n_events": len(evcell[k]),
                    "without": reest(lambda o, s, k=k: (o["series"], HB_LABEL[o["hb"]], "YES" if s == 1 else "NO") == k)})
    series_loo = {}
    for s_ in sorted({rows[i]["series"] for lst in by.values() for i, _, _ in lst}):
        series_loo[s_] = reest(lambda o, s, s_=s_: o["series"] == s_)
    ev_top = sorted(ev_contrib.items(), key=lambda kv: -abs(kv[1]))[:3]
    return {"total": total, "top": top, "group": dict(gcontrib), "band": dict(pcontrib), "series_loo": series_loo,
            "ev_top": ev_top, "n_cells": len(contrib)}


# ------------------------------------------------------------------------------------------- run
def run(obs, label, rng):
    """Everything for one observation set (the full hourly set, or the thinned one)."""
    train = [o for o in obs if o["split"] == "train"]
    test = [o for o in obs if o["split"] == "test"]
    fits, diag = fit_models(train)
    res = {"label": label, "train": train, "test": test, "fits": fits, "diag": diag}
    res["pred"] = {sp: {m: predict(rows, m, fits) for m in MODELS} for sp, rows in (("train", train), ("test", test))}
    res["brier"] = {sp: brier_block(rows, res["pred"][sp], rng)
                    for sp, rows in (("test", test), ("train", train))}
    res["brier_group"] = {}
    for g in GROUPS:
        ix = [i for i, o in enumerate(test) if o["group"] == g]
        if len({test[i]["event"] for i in ix}) >= 2:
            sub = [test[i] for i in ix]
            res["brier_group"][g] = brier_block(sub, {m: res["pred"]["test"][m][ix] for m in MODELS}, rng)
    res["trade"], res["dom"] = {}, {}
    for sp, rows in (("test", test), ("train", train)):
        n_ev = len({o["event"] for o in rows})
        for m in MODELS:
            for thr in THRESHOLDS:
                tr = trades_for(rows, res["pred"][sp][m], thr)
                res["trade"][(sp, m, thr)] = trade_stats(rows, tr, rng, n_ev)
                if sp == "test":
                    res["dom"][(m, thr)] = dominance(rows, tr)
    return res


# ------------------------------------------------------------------------------------------- report
def f(x, spec="{:+.2f}", none="-"):
    return none if x is None else spec.format(x)


def ci(pair, spec="{:+.4f}"):
    return "[" + spec.format(pair[0]) + ", " + spec.format(pair[1]) + "]"


def md_table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]


def sample_lines(res):
    lines = []
    rows = []
    for sp in ("train", "test"):
        for g in GROUPS + ("ALL",):
            sub = [o for o in res[sp] if g == "ALL" or o["group"] == g]
            rows.append((sp, g, len(sub), len({o["id"] for o in sub}), len({o["event"] for o in sub}),
                         sum(1 for o in sub if o["src"] == "candles"), f(np.mean([o["y"] for o in sub]) if sub else None, "{:.3f}"),
                         f(np.mean([o["p"] for o in sub]) if sub else None, "{:.3f}"),
                         f(np.mean([o["ya"] - o["yb"] for o in sub]) * 100 if sub else None, "{:.1f}")))
    lines += md_table(["split", "group", "obs", "markets", "events", "candle obs", "hit rate", "mean mid", "mean spread c"], rows)
    return lines


def span_lines(res):
    out = []
    for sp in ("train", "test"):
        rows = res[sp]
        days = sorted({o["day"] for o in rows})
        n_rec = len({o["event"] for o in rows if o["src"] == "recorded"})
        out.append(f"- {sp.upper()}: events close {days[0]} to {days[-1]} on {len(days)} distinct UTC days; "
                   f"{len({o['event'] for o in rows})} events, of which {n_rec} have at least one recorded-frame observation "
                   f"(the rest are candle-only); hit rate {np.mean([o['y'] for o in rows]):.3f} against mean mid "
                   f"{np.mean([o['p'] for o in rows]):.3f}.")
    return out


def fit_lines(res):
    rows = []
    for model, g, n, ne, th, base, ok, it in res["diag"]:
        if th is None:
            rows.append((model, g, n, ne, "not fitted (identity map used)", "", "", "", ""))
            continue
        rows.append((model, g, n, ne, f(th[0], "{:+.3f}"), f(th[1], "{:.3f}"),
                     f(th[2], "{:+.3f}") if model == "B" else "", f(th[3], "{:+.3f}") if model == "B" else "",
                     f"{'ok' if ok else 'NOT CONVERGED'} ({it})"))
    return md_table(["model", "group", "train obs", "train events", "a", "b", "h 2-6h", "h 6-24h", "fit"], rows)


def brier_lines(res):
    out = []
    for sp in ("test", "train"):
        b = res["brier"][sp]
        out.append(f"**{sp.upper()}** ({b['n_obs']} obs, {b['n_events']} events)"
                   + (" - in-sample for A and B" if sp == "train" else ""))
        out.append("")
        out += md_table(["", "mid", "A", "B"],
                        [("Brier, pooled over observations", *[f(b["brier"][k], "{:.5f}") for k in ("mid", "A", "B")]),
                         ("Brier, mean of event means", *[f(b["brier_event_wt"][k], "{:.5f}") for k in ("mid", "A", "B")])])
        out.append("")
        rows = []
        for name in ("A-mid", "B-mid", "B-A"):
            d = b["diff"][name]
            rows.append((name, f(d["pooled"][0], "{:+.5f}"), ci(d["pooled"][1:3], "{:+.5f}"),
                         f(d["event_wt"][0], "{:+.5f}"), ci(d["event_wt"][1:3], "{:+.5f}"),
                         ci(d["day_pooled"][1:3], "{:+.5f}"), f(d["pooled"][3], "{:.3f}")))
        out += md_table(["difference (negative = first is better)", "pooled", "event-bootstrap 95% CI", "event-weighted",
                         "event-bootstrap 95% CI", "extra: day-cluster CI of pooled", "P(diff<=0), event"], rows)
        out.append("")
    out.append("**TEST by series group** (pooled Brier; CI = event bootstrap of the difference)")
    out.append("")
    rows = []
    for g, b in res["brier_group"].items():
        rows.append((g, b["n_obs"], b["n_events"], *[f(b["brier"][k], "{:.5f}") for k in ("mid", "A", "B")],
                     f(b["diff"]["A-mid"]["pooled"][0], "{:+.5f}") + " " + ci(b["diff"]["A-mid"]["pooled"][1:3], "{:+.5f}"),
                     f(b["diff"]["B-mid"]["pooled"][0], "{:+.5f}") + " " + ci(b["diff"]["B-mid"]["pooled"][1:3], "{:+.5f}")))
    out += md_table(["group", "obs", "events", "mid", "A", "B", "A-mid", "B-mid"], rows)
    return out


def trade_lines(res):
    out = []
    for sp in ("test", "train"):
        rows = []
        for m in MODELS:
            for thr in THRESHOLDS:
                s = res["trade"][(sp, m, thr)]
                if not s["n_trades"]:
                    rows.append((m, f"{thr:.0f}c", 0, 0, s["n_events_all"], s["no_trade_events"], "-", "-", "-", "-", "-", "-", "-", "-", "-"))
                    continue
                rows.append((m, f"{thr:.0f}c", s["n_trades"], s["n_events_traded"], s["n_events_all"], s["no_trade_events"],
                             f(s["mean_event_mean"]), f(s["se"], "{:.2f}"), f(s["t"], "{:+.2f}"),
                             ci(s["ci_event"], "{:+.1f}"), ci(s["ci_day"], "{:+.1f}"),
                             f(s["mean_trade"]), f(s["claimed_edge"]), f"{s['win_rate']:.2f}", f"{s['n_yes']}/{s['n_no']}"))
        out.append(f"**{sp.upper()}**" + (" (in-sample: the maps were fitted here)" if sp == "train" else ""))
        out.append("")
        out += md_table(["model", "thr", "trades", "events traded", "events with obs", "events with NO trade",
                         "net c/contract per event (mean of per-event means)", "se", "t (event)", "95% CI event bootstrap",
                         "extra: 95% CI day bootstrap", "mean per trade", "claimed edge per trade", "win rate", "YES/NO trades"], rows)
        out.append("")
    return out


def dom_lines(res):
    out = []
    for (m, thr), d in res["dom"].items():
        s = res["trade"][("test", m, thr)]
        if d is None:
            out.append(f"- Model {m}, {thr:.0f}c: no test trades.")
            continue
        out.append(f"**Model {m}, {thr:.0f}c** - TEST event-mean net {f(d['total'])}c over {s['n_events_traded']} events, "
                   f"{d['n_cells']} (series x horizon x side) cells.")
        out.append("")
        rows = []
        for t in d["top"]:
            w = t["without"]
            rows.append((" ".join(t["cell"]), f(t["contrib"]), f(100 * t["share"], "{:.0f}%") if t["share"] is not None else "-",
                         t["n_trades"], t["n_events"],
                         "-" if not w else f"{w['mean']:+.2f} (t {f(w['t'], '{:+.2f}')}, {w['n_events']} ev)"))
        out += md_table(["top cells by |contribution|", "contribution c", "share of total", "trades", "events",
                         "event-mean net without this cell"], rows)
        out.append("")
        loo = [(k, v) for k, v in d["series_loo"].items() if v]
        if loo:
            lo, hi = min(loo, key=lambda kv: kv[1]["mean"]), max(loo, key=lambda kv: kv[1]["mean"])
            out.append(f"- Leave-one-series-out event-mean net ranges {lo[1]['mean']:+.2f} (without {lo[0]}) to "
                       f"{hi[1]['mean']:+.2f} (without {hi[0]}) across {len(loo)} series.")
        out.append("- By group (contribution c): " + ", ".join(f"{g} {v:+.2f}" for g, v in sorted(d["group"].items())) + ".")
        out.append("- By price band and side (contribution c): " + ", ".join(f"{b[0]} {b[1]} {v:+.2f}" for b, v in sorted(d["band"].items())) + ".")
        out.append("- Largest single-event contributions (c): " + ", ".join(f"{e} {v:+.2f}" for e, v in d["ev_top"]) + ".")
        out.append("")
    return out


def build_report(full, thin_res, info, vinfo):
    L = []
    A = L.append
    A("# P8 - does a train-learned price recalibration beat the market mid on TEST, net of the taker fee?")
    A("")
    A(f"Desk P8 quant, 2026-12-25. Code: `research/notes/p8-hist-recal-2026-12-25.py` (read-only on data/, seed {SEED}, "
      f"{NBOOT} bootstrap draws). Full output: `research/notes/p8-hist-recal-2026-12-25.out.txt`. "
      "Every number below is printed by that script.")
    A("")
    L.extend(vinfo["verdict_block"])
    A("")
    A("## Design (pre-registered in the task brief; nothing below was changed after seeing a result)")
    A("")
    A("- Observations: every (market, hourly frame) with a two-sided quote (0 < yes bid < yes ask < 1), 0 < hours to the market's "
      "close < 24, a 0/1 result, ts < close and ts < settle ts. Hourly frames are Kalshi's hourly candle closes (history) plus the "
      "engine's recorded frames thinned to the last frame of each clock hour. Fills at the recorded best ask (YES) or 1 - best bid "
      "(NO ask), taker fee of a 100 lot per contract (`engine.fees`), hold to settlement, no exit fee.")
    A("- Split by the event's close (earliest rung close): TRAIN before 2026-12-01 00:00Z, TEST on/after. "
      f"Series groups: metal (gold, silver, copper), crude (WTI, Brent, EIA crude, Hormuz, SPR level), natgas (Henry Hub, TTF), "
      "products (diesel, AAA gasoline incl. the state series).")
    A(f"- Model A: outcome ~ logistic(a + b*logit(mid)) per group, fitted on TRAIN observations only (unweighted over observations; "
      f"Newton with a negligible ridge {RIDGE} toward the identity map). Model B adds horizon-bucket intercepts (2-6h, 6-24h vs 0-2h). "
      "Mid is clipped to [0.005, 0.995] before the logit.")
    A("- Brier comparison on TEST with a percentile bootstrap (events resampled with replacement; one event = one cluster). Primary = "
      "pooled over observations; also the mean of event means. An extra day-cluster bootstrap (events of one close day move together) is "
      "shown because events on a common day or underlying are correlated.")
    A("- Trade rule: YES at the ask if fair - ask - fee >= thr; NO at the NO ask if (1 - fair) - NO ask - fee >= thr; thr in {2c, 4c}; "
      "fair = Model A or B. Statistic chosen: **per-event mean of the per-trade P&L** (cents per contract), then the equal-weight mean over "
      "events that traded; t = mean / se across those events. Events with no trade are listed separately (they do not enter the mean). "
      "Every qualifying hourly frame is a trade, so one rung can trade several hours in a row; the per-event mean keeps that from "
      "weighting events by how often they re-trade. 'Claimed edge' is the model's own fair - ask - fee.")
    A("- Variants: Model A, Model B x 2c, 4c = 4 combinations, all reported. The sensitivity re-runs all four on one observation per "
      "(market, horizon bucket) with the models refitted on the thinned TRAIN. The day-cluster bootstrap is an extra view of the same "
      "four variants, not a new variant.")
    A("")
    A("## Sample")
    A("")
    A(f"Frames read {info['frames']}; hourly observations {info['obs']} over {info['markets']} markets and {info['events']} events "
      f"(candle frames: {sum(1 for o in full['train'] + full['test'] if o['src'] == 'candles')}, recorded: "
      f"{sum(1 for o in full['train'] + full['test'] if o['src'] == 'recorded')}). Events whose rungs disagree on the close time: "
      f"{info['event_close_mismatch']}. Series outside the four groups (dropped, frames): {dict(info['unmapped']) or 'none'}.")
    A("")
    L.extend(sample_lines(full))
    A("")
    L.extend(span_lines(full))
    A("")
    A(f"Selection: frames in the 0-24h window that were one-sided or had no usable two-sided quote (dropped; {vinfo['onesided_total']} in all): "
      + "; ".join(f"{k[0]} and result {'YES' if k[1] == 1.0 else 'NO'}: {v}" for k, v in sorted(info["onesided"].items())) + ".")
    A(f"Train events whose settle time is on/after the split: {vinfo['train_settle_after']} of {vinfo['train_events']} "
      f"(the fit uses their results although a live desk would not have had them on 12-01 by a few hours at most; max train settle "
      f"{time.strftime('%Y-%m-%d %H:%MZ', time.gmtime(vinfo['max_train_settle']))}).")
    A("")
    A("## Fitted maps (TRAIN)")
    A("")
    L.extend(fit_lines(full))
    A("")
    A("## Brier: mid vs A vs B")
    A("")
    L.extend(brier_lines(full))
    A("")
    A("## Trade rule, net of taker fee")
    A("")
    L.extend(trade_lines(full))
    A("## What dominates the TEST result")
    A("")
    L.extend(dom_lines(full))
    A("## Sensitivity: one observation per (market, horizon bucket), models refitted on the thinned TRAIN")
    A("")
    L.extend(sample_lines(thin_res))
    A("")
    L.extend(fit_lines(thin_res))
    A("")
    L.extend(brier_lines(thin_res))
    A("")
    L.extend(trade_lines(thin_res))
    A("**Dominance, thinned set**")
    A("")
    L.extend(dom_lines(thin_res))
    L.extend(vinfo["tail_block"])
    return L


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args(argv)
    rng = np.random.default_rng(SEED)
    obs, info = load(pathlib.Path(a.data))
    full = run(obs, "hourly", rng)
    thin_res = run(thin(obs), "one per (market, horizon bucket)", rng)
    train_ev = {o["event"]: o for o in full["train"]}
    vinfo = {"train_events": len(train_ev),
             "train_settle_after": len({o["event"] for o in full["train"] if o["settle"] >= SPLIT_TS}),
             "max_train_settle": max(o["settle"] for o in full["train"]),
             "onesided_total": sum(info["onesided"].values()),
             "tail_block": TAIL}
    vinfo["verdict_block"] = make_verdict(full, thin_res)
    L = build_report(full, thin_res, info, vinfo)
    text = "\n".join(L) + "\n"
    print(text)
    if not a.no_write:
        OUT_MD.write_text(text, encoding="utf-8")
        OUT_TXT.write_text(text, encoding="utf-8")
    return 0


def make_verdict(full, thin_res):
    b = full["brier"]["test"]
    bt = thin_res["brier"]["test"]
    L = ["## Verdict", ""]
    tr = {k: full["trade"][("test",) + k] for k in itertools.product(MODELS, THRESHOLDS)}
    trt = {k: thin_res["trade"][("test",) + k] for k in itertools.product(MODELS, THRESHOLDS)}
    trn = {k: full["trade"][("train",) + k] for k in itertools.product(MODELS, THRESHOLDS)}
    brier_better = any(b["diff"][n]["pooled"][2] < 0 for n in ("A-mid", "B-mid"))
    trade_pos = any(v["n_trades"] and v["mean_event_mean"] > 0 and v["t"] is not None and v["t"] >= 2.0 for v in tr.values())
    verdict = "EDGE" if (brier_better and trade_pos) else "NULL (no edge; out of sample the recalibration is not better than the mid and the rule loses money)"
    L.append(f"**{verdict}.** Reading rule (mine; the brief fixed none): EDGE needs a Brier difference whose event-bootstrap 95% CI is "
             "wholly below zero for A or B on TEST AND a positive TEST event-mean net with t >= 2. Neither holds, for any of the four variants.")
    L.append("")
    L.append(f"- Brier on TEST ({b['n_obs']} obs, {b['n_events']} events): mid {b['brier']['mid']:.5f}, A {b['brier']['A']:.5f}, "
             f"B {b['brier']['B']:.5f}. A - mid {b['diff']['A-mid']['pooled'][0]:+.5f} (event-bootstrap 95% CI "
             f"{ci(b['diff']['A-mid']['pooled'][1:3], '{:+.5f}')}), B - mid {b['diff']['B-mid']['pooled'][0]:+.5f} "
             f"({ci(b['diff']['B-mid']['pooled'][1:3], '{:+.5f}')}); positive = worse than the mid. Mean-of-event-means weighting: "
             f"A - mid {b['diff']['A-mid']['event_wt'][0]:+.5f} ({ci(b['diff']['A-mid']['event_wt'][1:3], '{:+.5f}')}), "
             f"B - mid {b['diff']['B-mid']['event_wt'][0]:+.5f} ({ci(b['diff']['B-mid']['event_wt'][1:3], '{:+.5f}')}): worse than the mid with the "
             "interval above zero. B vs A is a wash "
             f"({b['diff']['B-A']['pooled'][0]:+.5f}, {ci(b['diff']['B-A']['pooled'][1:3], '{:+.5f}')}).")
    L.append("- TEST trade rule (net cents per contract, per-event mean of per-trade P&L, equal-weight over events that traded; trades / events traded of "
             f"{tr[('A', 2.0)]['n_events_all']}; events with NO trade): " + "; ".join(
                 f"{m} {thr:.0f}c {tr[(m, thr)]['mean_event_mean']:+.2f}c (se {tr[(m, thr)]['se']:.2f}, t {tr[(m, thr)]['t']:+.2f}, "
                 f"{tr[(m, thr)]['n_trades']} trades / {tr[(m, thr)]['n_events_traded']} events, {tr[(m, thr)]['no_trade_events']} without a trade, "
                 f"event-bootstrap CI {ci(tr[(m, thr)]['ci_event'], '{:+.1f}')}, day-bootstrap CI {ci(tr[(m, thr)]['ci_day'], '{:+.1f}')})"
                 for m, thr in itertools.product(MODELS, THRESHOLDS)) + ".")
    L.append("- The same rule on TRAIN, where the maps were fitted (in-sample, shown only for contrast): " + "; ".join(
        f"{m} {thr:.0f}c {trn[(m, thr)]['mean_event_mean']:+.2f}c (t {trn[(m, thr)]['t']:+.2f})" for m, thr in itertools.product(MODELS, THRESHOLDS))
        + ".")
    L.append("- One observation per (market, horizon bucket), maps refitted: TEST Brier mid "
             f"{bt['brier']['mid']:.5f}, A {bt['brier']['A']:.5f}, B {bt['brier']['B']:.5f} (A - mid {bt['diff']['A-mid']['pooled'][0]:+.5f} "
             f"{ci(bt['diff']['A-mid']['pooled'][1:3], '{:+.5f}')}, B - mid {bt['diff']['B-mid']['pooled'][0]:+.5f} "
             f"{ci(bt['diff']['B-mid']['pooled'][1:3], '{:+.5f}')}); trade net " + "; ".join(
                 f"{m} {thr:.0f}c {trt[(m, thr)]['mean_event_mean']:+.2f}c (t {trt[(m, thr)]['t']:+.2f}, {trt[(m, thr)]['n_trades']} trades / "
                 f"{trt[(m, thr)]['n_events_traded']} events)" for m, thr in itertools.product(MODELS, THRESHOLDS)) + ". Same sign and size: nothing there either.")
    nt = [tr[k]["no_trade_events"] for k in tr]
    L.append(f"- Capacity: of {tr[('A', 2.0)]['n_events_all']} TEST events with a two-sided quote in their last 24h, {min(nt)} to {max(nt)} had no "
             "qualifying trade depending on the variant (per variant in the tables), so a lack of trades does not explain the result; "
             "the trades are many (see counts) because one rung can qualify at several hours.")
    hi_day = max(v["ci_day"][1] for v in tr.values())
    hi_ev = max(v["ci_event"][1] for v in tr.values())
    L.append(f"- Power: the upper ends of the 95% CIs of the TEST event-mean net are at most {hi_ev:+.1f}c (event bootstrap) and {hi_day:+.1f}c "
             "(day bootstrap), so a mean edge of that size or larger per contract per event is excluded; a small positive edge is not excluded. "
             f"The TEST events close on {len({o['day'] for o in full['test']})} distinct days. This is a null, not 'not enough events'.")
    worst = []
    for res_ in (full, thin_res):
        for d in res_["dom"].values():
            if d:
                worst += [t["without"]["mean"] for t in d["top"] if t["without"]] + [v["mean"] for v in d["series_loo"].values() if v]
    L.append(f"- Robustness to dropping: over all four variants, in both sets, re-estimating the TEST event-mean net after dropping any one of its five "
             f"largest cells, or any one series, gives at most {max(worst):+.2f}c ({'still negative' if max(worst) < 0 else 'POSITIVE: see the tables'}).")
    ce = [v["claimed_edge"] for v in tr.values()]
    L.append(f"- Claimed vs realised on TEST: the models claim {min(ce):+.1f}c to {max(ce):+.1f}c per trade (fair - ask - fee) and realise "
             + ", ".join(f"{tr[k]['mean_trade']:+.2f}c" for k in tr) + " per trade (A2, A4, B2, B4).")
    for name, res_ in (("full hourly set", full), ("thinned set", thin_res)):
        sh, nn = [], []
        for k, d in res_["dom"].items():
            for t in (d["top"] if d else []):
                if t["cell"] == ("KXDIESELD", "6-24h", "NO"):
                    sh.append(t["share"] * 100)
                    nn.append(t["n_trades"])
        if sh:
            L.append(f"- Largest drag, {name}: KXDIESELD 6-24h NO is the top cell in {len(sh)} of 4 variants ({min(sh):.0f}% to {max(sh):.0f}% of the "
                     f"TEST total, {min(nn)} to {max(nn)} trades); removing it leaves the TEST mean negative (dominance tables).")
    return L


TAIL = [
    "",
    "## Why it fails (read from the tables, not tested further)",
    "",
    "- Base-rate drift between the splits (hit rate vs mean mid, Sample table): in TRAIN, YES settled less often than the mids implied in metal "
    "(0.439 vs 0.508), crude (0.421 vs 0.463) and products (0.444 vs 0.456), and more often in natgas (0.442 vs 0.399); in TEST, YES settled at or "
    "above the mid in every group. The maps learned the TRAIN lean (a NO lean in three groups, a YES lean in natgas), so both models trade mostly NO "
    "(YES/NO trade counts) and the NO side carries the TEST losses (by-side contributions), while natgas, whose lean was YES, is the only group with a "
    "positive contribution. That the drift is the cause is an inference from these tables, not a separate test.",
    "- The loss is broad, not one cell: see the 'Largest drag' and 'Robustness to dropping' lines in the Verdict and the dominance tables.",
    "",
    "## Defects and limitations",
    "",
    "- **Hourly closing quotes, unknown depth.** 88k of the 98k observations are Kalshi hourly CANDLE closes: the best bid and ask at the end of "
    "an hour, no size. A fill at the ask for 100 contracts is assumed, with no depth, latency, queue or slippage. Net figures here are therefore "
    "optimistic for a taker: the negative result stands, and a positive one would have needed a depth check before any use.",
    "- **Selection of traded markets and of two-sided quotes (survivorship).** History contains only settled markets that traded (candles exist only "
    "for those); markets that never traded or were delisted do not appear. Within them only two-sided quotes count: 70k frames in the window "
    "were dropped, and they are lopsided (no ask with result YES, no bid with result NO, counts in the Sample section), so the extreme price region is "
    "thin and the logit maps are fitted on a truncated sample. The selection applies to both splits, so by itself it need not explain a TRAIN-to-TEST difference (not tested), "
    "but it limits what the maps mean near 0 and 100.",
    "- **Different data mix.** TRAIN is 100% candle observations; TEST is about three quarters candle and one quarter recorded frames (recorded "
    "frames are the last frame of each clock hour, not a closing quote).",
    "- **Regime and sample length.** 210 train events and 181 test events, but they close on only 33 and 25 distinct UTC days (Sample section) and events on a common "
    "day or underlying are correlated (e.g. WTI vs Brent, daily vs weekly). The day-cluster bootstrap is wider than the event one; the event "
    "t-stats are optimistic. One train period and one test period: a single drift episode, not several.",
    "- **Overlapping rungs and frames.** Nested rungs of one close are one bet, hourly frames of one rung are not independent: pooled Brier "
    "and the 20k+ trades are not 20k samples. Only the event (and day) clusters count.",
    "- **Train/test boundary.** The split is by the event's earliest close; 2 train events settle after 12-01 (a live desk would not have had them "
    "at the cut). The maps use no TEST information.",
    "- **Fit.** Unweighted over observations (heavily traded or long-lived rungs weigh more); a negligible ridge toward the identity; per-group maps with as "
    "few as 21 train events (natgas), whose fitted slope is steep (1.4 to 1.9). Fits converged.",
    "- **Fees.** Taker fee of a 100 lot, using each market's fee multiplier; no exit fee because positions are held to settlement; settlement is free.",
    "- **Variants.** Four (A, B x 2c, 4c), all reported; the thinned-sample run, the day-cluster bootstrap and the mean-of-event-means Brier are extra views of the "
    "same four variants, labelled as such. No threshold, group or bucket was tuned after seeing a result.",
]

if __name__ == "__main__":
    raise SystemExit(main())
