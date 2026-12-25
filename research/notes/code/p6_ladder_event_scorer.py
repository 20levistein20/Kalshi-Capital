#!/usr/bin/env python3
"""P6 quant: reusable, pre-registered event-level scorer for metal threshold ladders (read-only, prints markdown).

Why: every P6 ladder test so far had 3-4 independent events, so nothing could be proven. The hourly platinum and palladium
ladders (KXPLATINUMH, KXPALLADIUMH; recorder series added 2026-12-25, no frame yet) give ~20 independent closes a day per
metal. This script is the test to run on them the moment frames exist, and it is validated here on KXGOLDD / KXSILVERD.

Reads only data/snaps/*/*.json.gz and data/meta/settled.json. Writes nothing. numpy + scipy, deterministic.
    python3 -I research/notes/code/p6_ladder_event_scorer.py --series KXGOLDD KXSILVERD
    python3 -I research/notes/code/p6_ladder_event_scorer.py --series KXPLATINUMH KXPALLADIUMH --offsets 40 20 10

Definitions, fixed before looking at outcomes (nothing is tuned; one margin, 0.05):
  * Unit of independence = one EVENT (one close). Nested rungs are not separate bets. Only events whose every recorded rung
    has a result in settled.json are scored (no selection on outcome).
  * Frame for offset m minutes = the frame nearest to close - 60 m seconds, within +-tol (default 900 s). Rungs: two-sided
    (yb and ya present, ya >= yb).
  * Fee per contract on a 100-lot = ceil(7 p (1-p) 100 - 1e-9) / 10000 dollars (engine/fees.py), at the price paid.
  * CALIBRATION: mean over rungs of (outcome - mid), cents, then the mean over events (and its t, n events).
  * LEAVE-ONE-OUT LADDER FAIR (needs >= 5 two-sided rungs): fit P(S_T > K) = Phi(ln(L/K)/sd) by least squares to the mid of the
    OTHER rungs (L, sd free, sd in [0.0005, 0.2] on the horizon scale), predict the held-out rung. Taker entry on the held-out
    rung if fair - ask - fee >= MARGIN (YES) or (1 - fair) - na - fee >= MARGIN (NO). P&L per contract = payoff - cost - fee.
    That is "does the ladder disagree with its own shape", the only fair needing no outside spot, vol or feed.
  * Per-event P&L = mean over that event's entries; summary = mean of event means, sd across events, t, and the number of
    events needed for 80% power at 5% (two-sided) to detect an effect of +2c: n = ((1.96 + 0.84) sd / 2)^2.
  * LONGSHOT / FAVOURITE buckets (the calibration table's cells): buy YES or NO on rungs with ask <= 0.10 / >= 0.90.
Verdict rule written in advance: `candidate` needs >= 30 events, mean event P&L > 0 after fee, t >= 3.34 (the fund's
Bonferroni bar, research/calibration/latest.md); fewer events = `unproven`, whatever the mean says.
"""
import argparse
import datetime
import glob
import gzip
import json
import math
import statistics
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr

ROOT = Path(__file__).resolve().parents[3]
MARGIN = 0.05


def fee(p):
    return math.ceil(7.0 * p * (1.0 - p) * 100.0 - 1e-9) / 10000.0


def load(series):
    settled = json.load(open(ROOT / "data/meta/settled.json"))
    frames = []
    for f in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
        d = json.load(gzip.open(f, "rt"))
        ms = [m for m in d["markets"] if m.get("series") in series]
        if ms:
            frames.append((float(d["ts"]), ms))
    ev = {}
    for ts, ms in frames:
        for m in ms:
            e = ev.setdefault(m["event"], {"close": m["close"], "ids": set(), "series": m["series"]})
            e["ids"].add(m["id"])
    ok = {k: v for k, v in ev.items() if all(i in settled for i in v["ids"])}
    return frames, ok, settled


def strike(m):
    return m["strike"]["floor"] if m["strike"].get("type") == "greater" else None


def loo_fair(rungs, k):
    """fit (L, sd) to every rung but k, predict k. rungs: list of (K, mid)."""
    others = [(K, mid) for j, (K, mid) in enumerate(rungs) if j != k]
    Ks = np.array([o[0] for o in others], float)
    ms = np.array([o[1] for o in others], float)
    L0 = float(np.sort(Ks)[np.argmin(abs(ms[np.argsort(Ks)] - 0.5))])

    def res(x):
        L, sd = x
        return ndtr(np.log(max(L, 1e-9) / Ks) / max(sd, 1e-6)) - ms

    r = least_squares(res, [L0, 0.003], bounds=([Ks.min() * 0.8, 5e-4], [Ks.max() * 1.2, 0.2]))
    L, sd = r.x
    return float(ndtr(math.log(L / rungs[k][0]) / sd)), float(np.sqrt(np.mean(r.fun ** 2)))


def score(series, offsets, tol):
    frames, events, settled = load(series)
    out = {}
    for off in offsets:
        rows = []
        for eid, e in sorted(events.items()):
            tgt = e["close"] - 60 * off
            cand = [(abs(ts - tgt), ts, ms) for ts, ms in frames if abs(ts - tgt) <= tol]
            if not cand:
                continue
            _, ts, ms = min(cand, key=lambda c: c[0])
            rg = [m for m in ms if m["event"] == eid and m.get("yb") is not None and m.get("ya") is not None
                  and m["ya"] >= m["yb"] and strike(m) is not None]
            if len(rg) < 3:
                continue
            rg.sort(key=strike)
            oc = {m["id"]: float(settled[m["id"]][0]) for m in rg}
            bias = float(np.mean([oc[m["id"]] - (m["yb"] + m["ya"]) / 2 for m in rg])) * 100
            ls_y, ls_n, fav_y, loo = [], [], [], []
            for m in rg:
                ya, na = m["ya"], m.get("na") if m.get("na") is not None else 1 - m["yb"]
                o = oc[m["id"]]
                if ya <= 0.10:
                    ls_y.append((o - ya - fee(ya)) * 100)
                    ls_n.append(((1 - o) - na - fee(na)) * 100)
                if ya >= 0.90:
                    fav_y.append((o - ya - fee(ya)) * 100)
            if len(rg) >= 5:
                mids = [(strike(m), (m["yb"] + m["ya"]) / 2) for m in rg]
                for k, m in enumerate(rg):
                    try:
                        fair, _ = loo_fair(mids, k)
                    except Exception:
                        continue
                    ya, na = m["ya"], m.get("na") if m.get("na") is not None else 1 - m["yb"]
                    o = oc[m["id"]]
                    if 0.02 <= ya <= 0.98 and fair - ya - fee(ya) >= MARGIN:
                        loo.append((o - ya - fee(ya)) * 100)
                    if 0.02 <= na <= 0.98 and (1 - fair) - na - fee(na) >= MARGIN:
                        loo.append(((1 - o) - na - fee(na)) * 100)
            rows.append(dict(event=eid, ts=ts, n=len(rg), bias=bias,
                             ls_y=np.mean(ls_y) if ls_y else None, ls_n=np.mean(ls_n) if ls_n else None,
                             fav_y=np.mean(fav_y) if fav_y else None, loo=np.mean(loo) if loo else None, nloo=len(loo)))
        out[off] = rows
    return out


def summ(vals):
    v = [x for x in vals if x is not None]
    if not v:
        return "n/a (0 events)"
    m = statistics.mean(v)
    if len(v) < 2:
        return f"{m:+.2f} (1 event)"
    sd = statistics.stdev(v)
    t = m / (sd / math.sqrt(len(v))) if sd > 0 else float("inf")
    need = math.ceil(((1.96 + 0.84) * sd / 2.0) ** 2) if sd > 0 else 0
    tag = "candidate" if len(v) >= 30 and m > 0 and t >= 3.34 else "unproven"
    return f"{m:+.2f}c  sd {sd:.1f}  t {t:+.2f}  events {len(v)}  need {need} events for +2c @80%  [{tag}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="+", default=["KXPLATINUMH", "KXPALLADIUMH"])
    ap.add_argument("--offsets", nargs="+", type=float, default=[120, 60])
    ap.add_argument("--tol", type=float, default=900.0)
    a = ap.parse_args()
    res = score(set(a.series), a.offsets, a.tol)
    print(f"# ladder event scorer: {', '.join(a.series)} (margin {MARGIN}, tol {a.tol:.0f}s)\n")
    for off, rows in res.items():
        print(f"## {off:g} minutes before close: {len(rows)} scored events")
        if not rows:
            print("no scored event (no frame in the window, or no fully settled event)\n")
            continue
        print("| event | frame (UTC) | rungs | bias c | LS YES c | LS NO c | FAV YES c | LOO entries | LOO net c |")
        print("|---|---|---|---|---|---|---|---|---|")
        f = lambda x: "-" if x is None else f"{x:+.2f}"
        for r in rows:
            t = datetime.datetime.fromtimestamp(r["ts"], datetime.timezone.utc).strftime("%m-%d %H:%MZ")
            print(f"| {r['event']} | {t} | {r['n']} | {r['bias']:+.2f} | {f(r['ls_y'])} | {f(r['ls_n'])} | {f(r['fav_y'])} | {r['nloo']} | {f(r['loo'])} |")
        print()
        for lab, key in [("calibration bias", "bias"), ("longshot YES", "ls_y"), ("longshot NO", "ls_n"),
                         ("favourite YES", "fav_y"), ("LOO-fair taker", "loo")]:
            print(f"- {lab}: {summ([r[key] for r in rows])}")
        print()


if __name__ == "__main__":
    main()
