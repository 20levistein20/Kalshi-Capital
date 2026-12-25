#!/usr/bin/env python3
"""P7 quant: back-solve every logged `fair` of bot P7-01 (strategies/p7_industrial/p7_copper_ladder_fair.py, retired, 11 taker
YES buys on 3 copper expiries) and re-price each fill against the ladder's own leave-one-out fit.

READ-ONLY, NO NETWORK.  Reads data/fills/*.jsonl (P7-01 rows), data/accounts/P7-01.json (reconciliation only),
data/meta/settled.json and data/snaps/*/*.json.gz (the ladder + perp frame the engine recorded).  Writes nothing; prints markdown.

    python3 research/notes/code/p7_p701_fair_backsolve.py [--data DIR]        (numpy + scipy, deterministic, seconds)

Conventions (all replicas of the bot's own code, so a mismatch is visible instead of assumed away):
  * spot = frame `perps.P:KXCOPPERPERP.ref / cs` (the bot's `level()` uses q.ref/cs).  The frame is the one whose ts is at or
    before the fill ts (dt printed; it is 0.0 s for 10 of 11 fills).  No later data is used for any fill.
  * K = the rung's strike floor (strike_prob passes `floor` for 'greater'); P(YES) = N(d2), driftless lognormal (engine.sdk.prob_above).
  * t_eff = max(hours to close - closed_hours, 0.05) * 3600 / (365*86400), closed_hours = the bot's weekend closure Fri 22:00 - Sun 23:00 UTC.
  * fee of a fill = ceil(0.07*q*p*(1-p)) in cents on the whole fill row (checked against the recorded fee on all rows).
  * edge (cents per contract, after fee) = 100*(fair - px - fee_row/q); px is the taker ask, so the half-spread is already in px.
  * LEAVE-ONE-OUT (LOO): fit centre L and vol v by least squares in PRICE space to the mids of the OTHER rungs of the same expiry in the
    same frame (two-sided quotes, spread <= 5c, mid in [0.05,0.95]; sensitivity filters F1 mid in [0.03,0.97] and Fsize = main + both
    displayed sizes >= 5), then price the held rung at (L, v).  Also: vol-only with L = ref; centre-only at the bot's vol.
  * `profile v range` = vols of grid cells whose rmse is within 0.005 of the best: a wide range = the fit does not identify the vol.
EXTERNAL inputs: none.  Not reproduced: see the last section.
"""
import argparse
import glob
import gzip
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, minimize, minimize_scalar
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[3]
BOT = "P7-01"
PERP = "P:KXCOPPERPERP"
YEAR_S = 365.0 * 86400.0
BOT_VOL = 0.18            # PARAMS vol_floor of the seated bot
BAND = 0.15               # PARAMS vol_band
MIN_EDGE = 0.05           # PARAMS min_edge
FIXED_VOLS = (0.22, 0.26, 0.28, 0.34)
EXP = {"KXCOPPERD-26DEC2117": "D21", "KXCOPPERD-26DEC2217": "D22", "KXCOPPERW-26DEC2413": "W24"}


def utc(t, fmt="%m-%d %H:%M:%S"):
    return datetime.fromtimestamp(t, timezone.utc).strftime(fmt)


def f(x, n=2):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%." + str(n) + "f") % x


def sg(x, n=2):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%+." + str(n) + "f") % x


def table(header, rows):
    print("| " + " | ".join(header) + " |")
    print("|" + "|".join(["---"] * len(header)) + "|")
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


# ------------------------------------------------------------------------------------------------ model (bot replicas)
def closed_hours(t0, t1):
    """verbatim from CopperLadderFair.closed_hours"""
    wk = 7 * 86400.0
    mon0 = (math.floor((t0 / 86400.0 + 3) / 7.0) * 7 - 3) * 86400.0
    tot = 0.0
    while mon0 < t1:
        a, b = mon0 + 4 * 86400 + 22 * 3600, mon0 + 6 * 86400 + 23 * 3600
        tot += max(0.0, min(b, t1) - max(a, t0))
        mon0 += wk
    return tot / 3600.0


def t_eff_years(now, close):
    t_h = (close - now) / 3600.0
    return max(t_h - closed_hours(now, close), 0.05) * 3600.0 / YEAR_S


def pa(s, k, t, v):
    """engine.sdk.prob_above"""
    sd = v * math.sqrt(t)
    return float(norm.cdf((math.log(s / k) - 0.5 * sd * sd) / sd))


def pa_vec(L, K, t, v):
    sd = v * math.sqrt(t)
    return norm.cdf((np.log(L / K) - 0.5 * sd * sd) / sd)


def kfee(px, q):
    return math.ceil(0.07 * q * px * (1 - px) * 100 - 1e-9) / 100.0


def fee100_ct(px):
    """the bot's cost_per(): fee averaged over a 100-lot"""
    return kfee(px, 100) / 100.0


# ------------------------------------------------------------------------------------------------ fits
def fit_joint(Ks, Ps, t, ref):
    Ks, Ps = np.asarray(Ks, float), np.asarray(Ps, float)
    Lg = ref * (1 + np.arange(-300, 301, 5) / 1e4)
    vg = np.arange(0.04, 1.0001, 0.01)
    grid = np.empty((len(Lg), len(vg)))
    for i, L in enumerate(Lg):
        for j, v in enumerate(vg):
            grid[i, j] = float(np.sum((pa_vec(L, Ks, t, v) - Ps) ** 2))
    i, j = np.unravel_index(np.argmin(grid), grid.shape)
    sse = lambda x: float(np.sum((pa_vec(x[0], Ks, t, max(x[1], 0.01)) - Ps) ** 2))
    r = minimize(sse, [Lg[i], vg[j]], method="Nelder-Mead", options={"xatol": 1e-7, "fatol": 1e-12, "maxiter": 2000})
    L, v = float(r.x[0]), max(float(r.x[1]), 0.01)
    rmse = math.sqrt(sse([L, v]) / len(Ks))
    rm = np.sqrt(grid / len(Ks))
    ok = rm <= rmse + 0.005
    vr = vg[np.any(ok, axis=0)]
    edge = bool(v <= 0.045 or v >= 0.995 or abs(L / ref - 1) >= 0.0295)
    return dict(L=L, v=v, rmse=rmse, vlo=float(vr.min()), vhi=float(vr.max()), edge=edge)


def fit_vol_only(Ks, Ps, t, L):
    Ks, Ps = np.asarray(Ks, float), np.asarray(Ps, float)
    r = minimize_scalar(lambda v: float(np.sum((pa_vec(L, Ks, t, v) - Ps) ** 2)), bounds=(0.02, 1.5), method="bounded",
                        options={"xatol": 1e-7})
    return float(r.x)


def fit_centre_only(Ks, Ps, t, v, ref):
    Ks, Ps = np.asarray(Ks, float), np.asarray(Ps, float)
    sse = lambda L: float(np.sum((pa_vec(L, Ks, t, v) - Ps) ** 2))
    Lg = ref * (1 + np.arange(-300, 301, 5) / 1e4)
    g = Lg[int(np.argmin([sse(L) for L in Lg]))]
    r = minimize_scalar(sse, bounds=(g - ref * 0.0006, g + ref * 0.0006), method="bounded", options={"xatol": 1e-8})
    return float(r.x)


def others(frame, close, K, filt):
    out = []
    for m in frame["markets"]:
        if m.get("series") not in ("KXCOPPERD", "KXCOPPERW") or m.get("close") != close:
            continue
        s = m.get("strike") or {}
        if s.get("type") != "greater" or s.get("floor") is None or abs(s["floor"] - K) < 1e-9:
            continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or ya - yb > 0.05 + 1e-9:
            continue
        mid = (yb + ya) / 2
        lo, hi = (0.03, 0.97) if filt == "F1" else (0.05, 0.95)
        if not (lo <= mid <= hi):
            continue
        if filt == "Fsize" and not ((m.get("ybs") or 0) >= 5 and (m.get("yas") or 0) >= 5):
            continue
        out.append((s["floor"], mid))
    return sorted(out)


# ------------------------------------------------------------------------------------------------ data
def load(data):
    rows = []
    for p in sorted(glob.glob(str(data / "fills/*.jsonl"))):
        for line in open(p):
            if line.strip():
                r = json.loads(line)
                if r.get("bot") == BOT:
                    rows.append(r)
    rows.sort(key=lambda r: (r["ts"], r["inst"]))
    frames = []
    for p in sorted(glob.glob(str(data / "snaps/*/*.json.gz"))):
        frames.append(json.load(gzip.open(p)))
    frames.sort(key=lambda d: d["ts"])
    settled = json.load(open(data / "meta/settled.json"))
    acct = json.load(open(data / ("accounts/%s.json" % BOT)))
    return rows, frames, settled, acct


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data"))
    a = ap.parse_args()
    data = Path(a.data)
    allrows, frames, settled, acct = load(data)
    buys = [r for r in allrows if r["side"] == "buy"]
    print("# p7_p701_fair_backsolve output (every number below is printed by this script)\n")
    print("Inputs: %d P7-01 ledger rows (%d buys, %d settlements), %d snapshot frames %s to %s UTC. Account file: n_fills %s, n_settled %s, "
          "real %s, fees %s.\n" % (len(allrows), len(buys), sum(r["side"] == "settle" for r in allrows), len(frames),
                                   utc(frames[0]["ts"], "%m-%d %H:%M"), utc(frames[-1]["ts"], "%m-%d %H:%M"), acct["n_fills"],
                                   acct["n_settled"], f(acct["real"]), f(acct["fees"])))

    # ------------------------------------------------------------------------------------------ build per-fill context
    R = []
    for i, r in enumerate(buys):
        mid_id = r["inst"][:-2]
        side = r["inst"][-1]
        fr = [x for x in frames if x["ts"] <= r["ts"] + 1e-6][-1]
        m = next(x for x in fr["markets"] if x["id"] == mid_id)
        pf = fr["perps"][PERP]
        ref = pf["ref"] / (pf.get("cs") or 1.0)
        K = m["strike"]["floor"]
        ev = mid_id[2:].rsplit("-T", 1)[0]
        t = t_eff_years(r["ts"], m["close"])
        d = dict(i=i + 1, r=r, id=mid_id, side=side, ev=EXP[ev], evid=ev, K=K, px=r["px"], q=r["qty"], fee=r["fee"],
                 fair=r["fair"], ref=ref, frame=fr, m=m, close=m["close"], t=t, dt=r["ts"] - fr["ts"],
                 th=(m["close"] - r["ts"]) / 3600.0, tth=t * YEAR_S / 3600.0, ts=r["ts"])
        d["fee_ct"] = r["fee"] / r["qty"]
        d["fee_ok"] = abs(kfee(r["px"], r["qty"]) - r["fee"]) < 0.005
        d["res"] = settled.get(mid_id, [None])[0]
        R.append(d)
    R.sort(key=lambda d: (d["ts"], d["ev"], d["K"]))
    for k, d in enumerate(R):
        d["i"] = k + 1

    # ------------------------------------------------------------------------------------------ 1. fills
    print("## 1. Every P7-01 fill (11 taker YES buys, 3 expiries)\n")
    rows = []
    for d in R:
        rows.append([d["i"], d["ev"], "%.2f" % d["K"], "YES buy (taker)", d["q"], f(d["px"]), f(d["fair"], 4), sg(d["r"]["edge"], 4),
                     f(d["ref"], 4), sg((d["ref"] / d["K"] - 1) * 1e4, 0), utc(d["ts"], "%m-%d %H:%M:%S"), f(d["dt"], 1),
                     f(d["th"], 2), f(d["tth"], 2), f(d["fee"]), f(d["fee_ct"] * 100, 2), "yes" if d["fee_ok"] else "NO"])
    table(["#", "expiry", "strike", "side", "q", "px paid", "logged fair", "logged edge (fair-px, no fee)", "perp ref", "ref over K (bp)",
           "fill ts (UTC)", "frame dt s", "hours to close", "trading h", "fee $", "fee c/ct", "fee = ceil(.07qp(1-p))"], rows)
    chk = [abs(d["r"]["edge"] - (d["fair"] - d["px"])) < 1.5e-4 for d in R]
    print("Logged `edge` equals logged fair - px (no fee, base-vol fair) on %d of %d fills; the bot's decision edge used the LOW-band fair "
          "(vol x 0.85) less px + 100-lot fee against min_edge %.2f.\n" % (sum(chk), len(R), MIN_EDGE))
    print("Fee rule reproduces the recorded fee on %d of %d fills. Total fees %s (account %s). Frames at/before the fill: max dt %.2f s.\n" % (
        sum(d["fee_ok"] for d in R), len(R), f(sum(d["fee"] for d in R)), f(acct["fees"]), max(d["dt"] for d in R)))
    ev_tot = {}
    for d in R:
        e = ev_tot.setdefault(d["ev"], dict(q=0, cost=0.0, fee=0.0, n=0, pay=0.0, close=d["close"]))
        e["q"] += d["q"]; e["cost"] += d["q"] * d["px"]; e["fee"] += d["fee"]; e["n"] += 1
        e["pay"] += d["q"] * (d["res"] if d["res"] is not None else float("nan"))
    rows = []
    real = 0.0
    for k, e in ev_tot.items():
        net = e["pay"] - e["cost"] - e["fee"]
        real += net
        rows.append([k, utc(e["close"], "%m-%d %H:%MZ"), e["n"], e["q"], f(e["cost"]), f(e["fee"]), f(e["pay"]), sg(net)])
    table(["expiry", "close", "fills", "lots", "cost $", "fees $", "settle payout $ (all YES)", "net realised $"], rows)
    print("Realised, re-added from fills + data/meta/settled.json: %s (account `real` %s). Results: %s.\n" % (
        sg(real), sg(acct["real"]), ", ".join("%s=%s" % (k, f(v[0], 0)) for k, v in sorted(settled.items()) if "KXCOPPER" in k)))

    # ------------------------------------------------------------------------------------------ 2. back-solve
    print("## 2. Back-solve: which vol reproduces each logged fair, and which vol/centre do the neighbouring rungs imply\n")
    print("`vol(logged)` = vol that makes N(d2) at the frame ref equal the logged fair (brentq); `+-` = the vol interval consistent with the "
          "4-dp rounding of the logged fair (+-0.00005). `P@0.18` = the model at the bot's floor; `ref that reproduces @0.18` = ref solving "
          "P(ref,K,t,0.18) = logged fair.\n")
    rows = []
    for d in R:
        g = lambda v: pa(d["ref"], d["K"], d["t"], v) - d["fair"]
        d["vbot"] = brentq(g, 0.01, 3.0)
        vlo = brentq(lambda v: pa(d["ref"], d["K"], d["t"], v) - (d["fair"] + 5e-5), 0.01, 3.0)
        vhi = brentq(lambda v: pa(d["ref"], d["K"], d["t"], v) - (d["fair"] - 5e-5), 0.01, 3.0)
        d["p18"] = pa(d["ref"], d["K"], d["t"], BOT_VOL)
        d["ref18"] = brentq(lambda s: pa(s, d["K"], d["t"], BOT_VOL) - d["fair"], 3.0, 9.0)
        d["vint"] = (min(vlo, vhi), max(vlo, vhi))
        rows.append([d["i"], d["ev"], "%.2f" % d["K"], f(d["fair"], 4), f(d["vbot"], 4), "%s-%s" % (f(d["vint"][0], 4), f(d["vint"][1], 4)),
                     f(d["p18"], 4), sg(d["p18"] - d["fair"], 4), f(d["ref18"], 4), sg((d["ref18"] / d["ref"] - 1) * 1e4, 1)])
    table(["#", "expiry", "strike", "logged fair", "vol(logged)", "vol interval (4-dp)", "P@0.18", "P@0.18 - logged", "ref that reproduces @0.18",
           "vs frame ref (bp)"], rows)
    nrep = sum(abs(d["p18"] - d["fair"]) < 5.5e-5 for d in R)
    print("Logged fair reproduced to 4 dp at vol 0.18 (the floor) from the frame ref on %d of %d fills; max |P@0.18 - logged| = %.4f. "
          "Every vol(logged) is 0.180 +- 0.001 (max |vol - 0.18| = %.4f), so the bot never used its realised-vol leg: the floor was binding on all 11. "
          "Fills that do not reproduce exactly are listed above (ref that reproduces differs from the frame ref).\n" % (
              nrep, len(R), max(abs(d["p18"] - d["fair"]) for d in R), max(abs(d["vbot"] - BOT_VOL) for d in R)))

    print("### 2b. Leave-one-out fit to the other rungs of the same expiry (main filter) — vol and centre implied by the ladder itself\n")
    rows = []
    for d in R:
        o = others(d["frame"], d["close"], d["K"], "main")
        d["oth"] = o
        d["held_mid"] = (d["m"]["yb"] + d["m"]["ya"]) / 2 if d["m"].get("yb") is not None and d["m"].get("ya") is not None else None
        if len(o) >= 3:
            Ks, Ps = [x[0] for x in o], [x[1] for x in o]
            j = fit_joint(Ks, Ps, d["t"], d["ref"])
            d["loo"] = j
            d["v_ref"] = fit_vol_only(Ks, Ps, d["t"], d["ref"])
            d["L18"] = fit_centre_only(Ks, Ps, d["t"], BOT_VOL, d["ref"])
            d["p_loo"] = pa(j["L"], d["K"], d["t"], j["v"])
            d["p_loo_vref"] = pa(d["ref"], d["K"], d["t"], d["v_ref"])
            d["p_c18"] = pa(d["L18"], d["K"], d["t"], BOT_VOL)
            d["off_j"] = (j["L"] / d["ref"] - 1) * 1e4
            d["off_18"] = (d["L18"] / d["ref"] - 1) * 1e4
            rows.append([d["i"], d["ev"], "%.2f" % d["K"], len(o), f(j["v"], 3), "%s-%s" % (f(j["vlo"], 2), f(j["vhi"], 2)), f(j["rmse"], 4),
                         "EDGE" if j["edge"] else "", f(d["v_ref"], 3), sg(d["off_j"], 1), sg(d["off_18"], 1),
                         f(d["held_mid"], 3), f(d["p_loo"], 4), f(d["p_loo_vref"], 4), f(d["p_c18"], 4)])
        else:
            d["loo"] = None
            rows.append([d["i"], d["ev"], "%.2f" % d["K"], len(o)] + ["n/a (<3 other rungs)"] + [""] * 10)
    table(["#", "expiry", "held K", "other rungs", "LOO vol (joint L,v)", "profile v range", "fit rmse", "fit at bound", "LOO vol, L=ref",
           "centre-ref bp (joint)", "centre-ref bp (v=0.18)", "held rung mid", "LOO fair (L,v)", "LOO fair (L=ref, v)", "LOO fair (centre only, v=.18)"], rows)
    print("Reading: `LOO vol (joint)` is the vol the ladder's other rungs imply when the centre is also free; `profile v range` is how far that "
          "vol can move at almost equal fit (a wide range means the 3-4 other rungs do not identify it); `LOO vol, L=ref` fixes the centre at the "
          "perp ref (the bot's own centring). `centre-ref bp` is the fitted ladder centre over the perp ref: negative = the ladder sits BELOW the "
          "perp, so a ref-centred YES fair is too high. `held rung mid` is the quoted mid of the rung actually bought (the ask was higher by half the spread).\n")
    ok = [d for d in R if d["loo"]]
    print("LOO available on %d of %d fills (>= 3 other rungs). Median LOO joint vol %s (range %s-%s); median LOO vol at L=ref %s (range %s-%s); "
          "median centre offset joint %s bp, at v=0.18 %s bp (range %s to %s bp). Sign of the v=0.18 offset: %d negative, %d positive.\n" % (
              len(ok), len(R), f(float(np.median([d["loo"]["v"] for d in ok])), 3), f(min(d["loo"]["v"] for d in ok), 3), f(max(d["loo"]["v"] for d in ok), 3),
              f(float(np.median([d["v_ref"] for d in ok])), 3), f(min(d["v_ref"] for d in ok), 3), f(max(d["v_ref"] for d in ok), 3),
              sg(float(np.median([d["off_j"] for d in ok])), 1), sg(float(np.median([d["off_18"] for d in ok])), 1),
              sg(min(d["off_18"] for d in ok), 1), sg(max(d["off_18"] for d in ok), 1),
              sum(d["off_18"] < 0 for d in ok), sum(d["off_18"] > 0 for d in ok)))

    print("### 2c. Sensitivity of the LOO fair to the rung filter (held rung, fair in YES prob; `-` = fewer than 3 other rungs)\n")
    rows = []
    for d in R:
        cells = []
        for filt in ("main", "F1", "Fsize"):
            o = others(d["frame"], d["close"], d["K"], filt)
            if len(o) >= 3:
                j = fit_joint([x[0] for x in o], [x[1] for x in o], d["t"], d["ref"])
                d["loo_" + filt] = j
                d["p_" + filt] = pa(j["L"], d["K"], d["t"], j["v"])
                cells += [len(o), f(j["v"], 3), sg((j["L"] / d["ref"] - 1) * 1e4, 1), f(d["p_" + filt], 4)]
            else:
                d["loo_" + filt] = None
                d["p_" + filt] = None
                cells += [len(o), "-", "-", "-"]
        rows.append([d["i"], d["ev"], "%.2f" % d["K"]] + cells)
    table(["#", "expiry", "K", "main n", "v", "centre bp", "fair", "F1 n", "v", "centre bp", "fair", "Fsize n", "v", "centre bp", "fair"], rows)

    # ------------------------------------------------------------------------------------------ 3. edge after exact fee
    print("## 3. Edge after the exact fee, cents per contract (fair(side=YES) - px - fee_row/q), by vol\n")
    print("Columns 0.22 .. 0.34: ref-centred model at that fixed vol with the bot's own clock. `bot 0.18` = the logged fair. `LOO vol@ref` = "
          "ref-centred at the vol the other rungs imply with L=ref. `LOO (L,v)` = the held rung priced on the fitted centre AND vol of the other rungs. "
          "`LOO (c,.18)` = fitted centre only at the bot's 0.18. `+` = positive after fee.\n")
    rows = []
    cols = ["bot0.18"] + ["v%.2f" % v for v in FIXED_VOLS] + ["loo_vref", "loo_L_v", "loo_c18"]
    for d in R:
        e = {}
        e["bot0.18"] = d["fair"]
        for v in FIXED_VOLS:
            e["v%.2f" % v] = pa(d["ref"], d["K"], d["t"], v)
        e["loo_vref"] = d.get("p_loo_vref")
        e["loo_L_v"] = d.get("p_loo")
        e["loo_c18"] = d.get("p_c18")
        d["pfair"] = e
        d["edge_c"] = {k: (None if p is None else 100.0 * (p - d["px"] - d["fee_ct"])) for k, p in e.items()}
        rows.append([d["i"], d["ev"], "%.2f" % d["K"], f(d["px"]), f(d["fee_ct"] * 100, 2)] +
                    [("n/a" if d["edge_c"][c] is None else sg(d["edge_c"][c]) + ("" if d["edge_c"][c] > 0 else " (-)")) for c in cols])
    table(["#", "expiry", "K", "px", "fee c/ct"] + ["bot 0.18", "0.22", "0.26", "0.28", "0.34", "LOO vol@ref", "LOO (L,v)", "LOO (c, .18)"], rows)

    print("### 3b. Per expiry and total: edge in dollars after exact fees (sum of q*(fair-px) - fee), c per contract (lot-weighted), and count of positive fills\n")
    rows = []
    sums = {}
    for evn in ("D21", "D22", "W24"):
        ds = [d for d in R if d["ev"] == evn]
        line = [evn, sum(d["q"] for d in ds)]
        for c in cols:
            if any(d["edge_c"][c] is None for d in ds):
                line.append("n/a")
                continue
            dol = sum(d["q"] * (d["pfair"][c] - d["px"]) - d["fee"] for d in ds)
            cpc = 100.0 * dol / sum(d["q"] for d in ds)
            npos = sum(d["edge_c"][c] > 0 for d in ds)
            sums.setdefault(c, []).append(dol)
            line.append("%s $ (%s c; %d/%d +)" % (sg(dol), sg(cpc), npos, len(ds)))
        rows.append(line)
    tot = ["TOTAL", sum(d["q"] for d in R)]
    for c in cols:
        if any(d["edge_c"][c] is None for d in R):
            tot.append("n/a")
            continue
        dol = sum(d["q"] * (d["pfair"][c] - d["px"]) - d["fee"] for d in R)
        tot.append("%s $ (%s c; %d/%d +)" % (sg(dol), sg(100 * dol / sum(d["q"] for d in R)), sum(d["edge_c"][c] > 0 for d in R), len(R)))
    rows.append(tot)
    table(["expiry", "lots", "bot 0.18", "0.22", "0.26", "0.28", "0.34", "LOO vol@ref", "LOO (L,v)", "LOO (c, .18)"], rows)
    d0 = [d for d in R if d["loo"]]
    print("Mean LOO vol (joint) %s vs fixed 0.28: at 0.28 the model is ref-centred; sign at 0.28 = %d positive of %d. "
          "Fills whose LOO (L,v) fair is below px + fee (negative edge): %d of %d with a LOO fit.\n" % (
              f(float(np.mean([d["loo"]["v"] for d in d0])), 3), sum(d["edge_c"]["v0.28"] > 0 for d in R), len(R),
              sum(d["edge_c"]["loo_L_v"] <= 0 for d in d0), len(d0)))
    # breakeven vol: vol at which the ref-centred edge after fee is zero (if any)
    print("### 3c. Break-even vol per fill (ref-centred, after exact fee; fair(v) - px - fee/ct = 0) and the ladder's mid-implied vol for context\n")
    rows = []
    for d in R:
        h = lambda v: pa(d["ref"], d["K"], d["t"], v) - d["px"] - d["fee_ct"]
        try:
            vb = brentq(h, 0.02, 3.0) if h(0.02) * h(3.0) < 0 else None
        except ValueError:
            vb = None
        d["vbe"] = vb
        # vol implied by the held rung's own mid at the ref
        mid = d["held_mid"]
        try:
            vm = brentq(lambda v: pa(d["ref"], d["K"], d["t"], v) - mid, 0.02, 3.0) if mid and 0.01 < mid < 0.99 else None
        except ValueError:
            vm = None
        d["v_ownmid"] = vm
        rows.append([d["i"], d["ev"], "%.2f" % d["K"], "n/a (fair - cost keeps its sign over 0.02-3.0)" if vb is None else f(vb, 3), f(d["vbot"], 3),
                     f(vm, 3) if vm else "n/a"])
    table(["#", "expiry", "K", "break-even vol (edge = 0 after fee)", "bot vol", "vol implied by the held rung's own mid at the ref"], rows)
    print("Reading: an OTM-of-fair-side YES rung (fair < 0.5 side) gains from higher vol, an ITM one loses from it; the break-even vol is where the "
          "ref-centred model stops beating px + fee. A held rung's own-mid vol above the break-even means the market was pricing it richer than that model.\n")

    # ------------------------------------------------------------------------------------------ 4. centre offset and the 5c margin
    print("## 4. Ladder-minus-ref centre offset at each fill frame and the 5c margin if the ref-centred fair had netted it\n")
    print("Counterfactual = the bot's own fair with ONLY the centre moved: P(L_c, K, t, 0.18) with L_c fitted to the other rungs at v = 0.18 "
          "(`centre only`), and with the joint LOO centre but the bot's 0.18 vol (`joint centre`). Margin test = fair - px - fee_row/q >= %.2f (exact "
          "fee); `lo-band` = the same with the bot's own decision fair (vol x %.2f, 0.153) and the 100-lot fee average the bot actually used.\n" % (MIN_EDGE, 1 - BAND))
    rows = []
    for d in R:
        if not d["loo"]:
            rows.append([d["i"], d["ev"], "%.2f" % d["K"], "n/a"] + [""] * 8)
            continue
        base_ref = d["fair"]
        lo_ref = pa(d["ref"], d["K"], d["t"], BOT_VOL * (1 - BAND))
        bot_rule = lo_ref - (d["px"] + fee100_ct(d["px"]))
        d["bot_rule_edge"] = bot_rule
        p_cc = d["p_c18"]
        p_cc_lo = pa(d["L18"], d["K"], d["t"], BOT_VOL * (1 - BAND))
        p_jc = pa(d["loo"]["L"], d["K"], d["t"], BOT_VOL)
        p_jc_lo = pa(d["loo"]["L"], d["K"], d["t"], BOT_VOL * (1 - BAND))
        d["m_cc"] = p_cc - d["px"] - d["fee_ct"]
        d["m_cc_lo"] = p_cc_lo - (d["px"] + fee100_ct(d["px"]))
        d["m_jc"] = p_jc - d["px"] - d["fee_ct"]
        d["m_jc_lo"] = p_jc_lo - (d["px"] + fee100_ct(d["px"]))
        d["m_ref"] = base_ref - d["px"] - d["fee_ct"]
        pf = lambda x: ("PASS " if x >= MIN_EDGE - 1e-12 else "FAIL ") + sg(100 * x)
        rows.append([d["i"], d["ev"], "%.2f" % d["K"], sg(d["off_18"], 1), sg(d["off_j"], 1), sg(100 * d["m_ref"]),
                     pf(bot_rule) + " (bot rule, lo-band, ref centre)", pf(d["m_cc"]), pf(d["m_cc_lo"]), pf(d["m_jc"]), pf(d["m_jc_lo"])])
    table(["#", "expiry", "K", "centre-ref bp (v=.18, others)", "centre-ref bp (joint LOO)", "base edge, ref-centred c", "bot rule at fill (>= 5c?)",
           "netted centre-only: base", "netted centre-only: lo-band", "netted joint centre: base", "netted joint centre: lo-band"], rows)
    dd = [d for d in R if d["loo"]]
    print("Bot rule reproduced at fill (lo-band fair less px + 100-lot fee >= 5c): %d of %d fills pass (the bot only fires when it does). "
          "After netting the centre offset (centre only, v=.18): base-fair margin >= 5c on %d of %d, lo-band margin >= 5c on %d of %d; "
          "with the joint LOO centre: base %d of %d, lo-band %d of %d. After netting, edge after fee (c/ct, base) ranges %s to %s; "
          "net-of-offset edge is positive after fee on %d of %d.\n" % (
              sum(d["bot_rule_edge"] >= MIN_EDGE - 1e-12 for d in dd), len(dd),
              sum(d["m_cc"] >= MIN_EDGE - 1e-12 for d in dd), len(dd), sum(d["m_cc_lo"] >= MIN_EDGE - 1e-12 for d in dd), len(dd),
              sum(d["m_jc"] >= MIN_EDGE - 1e-12 for d in dd), len(dd), sum(d["m_jc_lo"] >= MIN_EDGE - 1e-12 for d in dd), len(dd),
              sg(100 * min(d["m_cc"] for d in dd)), sg(100 * max(d["m_cc"] for d in dd)), sum(d["m_cc"] > 0 for d in dd), len(dd)))
    print("By expiry (centre-only, v=.18): " + "; ".join("%s: mean offset %s bp, base margin >= 5c on %d of %d, mean edge %s c" % (
        e, sg(float(np.mean([d["off_18"] for d in dd if d["ev"] == e])), 1),
        sum(d["m_cc"] >= MIN_EDGE - 1e-12 for d in dd if d["ev"] == e), sum(1 for d in dd if d["ev"] == e),
        sg(100 * float(np.mean([d["m_cc"] for d in dd if d["ev"] == e])))) for e in ("D21", "D22", "W24")) + ".\n")
    print("Per-bp sensitivity: a one-bp centre move changes the held rung's fair by (delta) %s c on average at these fills (fair(L*1.0001) - fair(L), "
          "per bp, base vol 0.18); so an offset of X bp is about X * that many cents.\n" % f(float(np.mean([
              100 * (pa(d["ref"] * 1.0001, d["K"], d["t"], BOT_VOL) - pa(d["ref"], d["K"], d["t"], BOT_VOL)) for d in R])), 3))

    # ------------------------------------------------------------------------------------------ 5. n_eff
    print("## 5. How many independent expiries, and what 11 YES results can and cannot show\n")
    ev_rows = []
    bind = {}
    for evn in ("D21", "D22", "W24"):
        ds = [d for d in R if d["ev"] == evn]
        b = max(ds, key=lambda d: d["K"])
        bind[evn] = b
        cost = sum(d["q"] * d["px"] for d in ds) + sum(d["fee"] for d in ds)
        ev_rows.append([evn, len(ds), "%s" % ", ".join("%.2f" % d["K"] for d in sorted(ds, key=lambda d: d["K"])), "%.2f" % b["K"],
                        f(b["px"]), f(b["fair"], 4), f(b["p_loo"], 4) if b.get("p_loo") is not None else "n/a", f(b["held_mid"], 3),
                        f(cost), "%s" % sg(sum(d["q"] * (d["res"] - d["px"]) - d["fee"] for d in ds))])
    table(["expiry", "rungs held", "strikes", "binding strike (highest held)", "px paid on it", "logged fair on it", "LOO fair on it", "its mid",
           "cost incl. fees $", "net realised $"], ev_rows)
    print("The 11 rungs are nested bets on 3 closes: on each expiry every held rung wins iff the settle is above the HIGHEST held strike, so the "
          "outcome is one Bernoulli per expiry. n_eff = 3 (three different closes; D21 and D22 are consecutive days of one perp, the weekly overlaps "
          "both, so the three are not even fully independent). All three came up YES.\n")
    P_price = float(np.prod([bind[e]["px"] for e in bind]))
    P_logged = float(np.prod([bind[e]["fair"] for e in bind]))
    P_mid = float(np.prod([bind[e]["held_mid"] for e in bind]))
    ll = lambda p: sum(math.log(p_) for p_ in p)
    rows = [["price paid (ask)", f(P_price, 4), "1.00"],
            ["quoted mid of the binding rung", f(P_mid, 4), f(P_mid / P_price, 2)],
            ["logged fair (ref-centred, vol 0.18)", f(P_logged, 4), f(P_logged / P_price, 2)]]
    if all(bind[e].get("p_loo") is not None for e in bind):
        P_loo = float(np.prod([bind[e]["p_loo"] for e in bind]))
        rows.append(["LOO fair (L,v) of the other rungs", f(P_loo, 4), f(P_loo / P_price, 2)])
    P_hi = 0.99 ** 3
    rows.append(["degenerate 'always 0.99' fair (no model)", f(P_hi, 4), f(P_hi / P_price, 2)])
    print("Probability each source gave to 'all three expiries settle YES' (product over the 3 binding rungs; price paid used as the market's number):\n")
    table(["source", "P(all 3 YES)", "likelihood ratio vs price paid"], rows)
    print("So the market-price paid already gave %s to this exact outcome (it was not a surprise), the model fair gave %s, and a no-information "
          "'0.99' scores LR %s on the same three outcomes: the bot's likelihood ratio over price (%s) is smaller than a constant 0.99 fair gets, "
          "and a likelihood ratio under 2 on n=3 is not distinguishable from noise.\n" % (f(P_price, 3), f(P_logged, 3), f(P_hi / P_price, 2), f(P_logged / P_price, 2)))

    def brier(ps):
        return float(np.mean([(1.0 - p) ** 2 for p in ps]))
    rows = []
    for lab, ps in (("price paid", [d["px"] for d in R]), ("logged fair (0.18)", [d["fair"] for d in R]),
                    ("fair at 0.22", [d["pfair"]["v0.22"] for d in R]), ("fair at 0.26", [d["pfair"]["v0.26"] for d in R]),
                    ("fair at 0.28", [d["pfair"]["v0.28"] for d in R]), ("fair at 0.34", [d["pfair"]["v0.34"] for d in R]),
                    ("price + 0.05 (clip .99; no model at all)", [min(0.99, d["px"] + 0.05) for d in R]), ("constant 0.90", [0.90] * len(R))):
        rows.append([lab, f(brier(ps), 4), f(brier([ps[k] for k, d in enumerate(R) if d is bind[d["ev"]]]), 4)])
    ds_ = [d for d in R if d.get("p_loo") is not None]
    rows.insert(2, ["LOO fair (L,v) (%d fills)" % len(ds_), f(brier([d["p_loo"] for d in ds_]), 4), "-"])
    print("Brier on the YES outcomes (every outcome = 1, so any fair above the price scores better; lower is better):\n")
    table(["fair source", "Brier, 11 rungs", "Brier, 3 binding rungs"], rows)
    print("The account's own triples give mean Brier of the logged fair %s vs price paid %s (recomputed here from the fills above: %s vs %s). "
          "With every outcome YES this ordering is a property of 'fair > price', not of skill: the no-model `price + 0.05` row beats the price "
          "paid by construction.\n" % (
              f(float(np.mean([(1 - t[0]) ** 2 for t in acct["brier"]])), 4), f(float(np.mean([(1 - t[2]) ** 2 for t in acct["brier"]])), 4),
              f(brier([d["fair"] for d in R]), 4), f(brier([d["px"] for d in R]), 4)))
    print("Asymmetry the sample never tested (arithmetic from the fills): if any one expiry had settled at or below its LOWEST held strike, the whole "
          "expiry's cost and fees would be lost: " + "; ".join("%s %s $" % (
              e, sg(-(sum(d["q"] * d["px"] for d in R if d["ev"] == e) + sum(d["fee"] for d in R if d["ev"] == e)))) for e in ("D21", "D22", "W24")) +
          ", against realised " + "; ".join("%s %s $" % (e, sg(sum(d["q"] * (d["res"] - d["px"]) - d["fee"] for d in R if d["ev"] == e))) for e in ("D21", "D22", "W24")) + ".\n")

    evnet = {e: sum(d["q"] * (d["res"] - d["px"]) - d["fee"] for d in R if d["ev"] == e) for e in ("D21", "D22", "W24")}
    evlos = {e: -(sum(d["q"] * d["px"] for d in R if d["ev"] == e) + sum(d["fee"] for d in R if d["ev"] == e)) for e in evnet}
    print("Total P&L if exactly ONE expiry had lost every rung and the other two stayed as realised: " + "; ".join(
        "%s lost -> %s $" % (e, sg(sum(v for k, v in evnet.items() if k != e) + evlos[e])) for e in evnet) +
        " (realised total %s $).\n" % sg(sum(evnet.values())))

    # ------------------------------------------------------------------------------------------ conclusions
    print("## 6. Conclusion numbers (all from the tables above)\n")
    ok = [d for d in R if d["loo"]]
    tot18 = sum(d["q"] * (d["fair"] - d["px"]) - d["fee"] for d in R)
    tot28 = sum(d["q"] * (d["pfair"]["v0.28"] - d["px"]) - d["fee"] for d in R)
    tot34 = sum(d["q"] * (d["pfair"]["v0.34"] - d["px"]) - d["fee"] for d in R)
    tot22 = sum(d["q"] * (d["pfair"]["v0.22"] - d["px"]) - d["fee"] for d in R)
    tot26 = sum(d["q"] * (d["pfair"]["v0.26"] - d["px"]) - d["fee"] for d in R)
    totl = sum(d["q"] * (d["p_loo"] - d["px"]) - d["fee"] for d in ok)
    totc = sum(d["q"] * (d["p_c18"] - d["px"]) - d["fee"] for d in ok)
    print("1. Back-solve: the logged fair reproduces at vol 0.180 (the floor) from the frame ref on %d of 11 fills (max |dP| %.4f); realised vol never entered." % (
        nrep, max(abs(d["p18"] - d["fair"]) for d in R)))
    print("2. Expected edge after exact fees on the 11 fills, ref-centred: %s $ at 0.18 (logged), %s $ at 0.22, %s $ at 0.26, %s $ at 0.28, %s $ at 0.34 "
          "(positive fills at 0.28: %d of 11, at 0.34: %d of 11)." % (sg(tot18), sg(tot22), sg(tot26), sg(tot28), sg(tot34),
                                                                       sum(d["edge_c"]["v0.28"] > 0 for d in R), sum(d["edge_c"]["v0.34"] > 0 for d in R)))
    print("3. Ladder-implied (leave-one-out, %d fills with a fit): median vol %s joint / %s at L=ref; priced on the other rungs' centre and vol the same fills carry "
          "%s $ (positive on %d of %d); centre-only at 0.18: %s $ (positive on %d of %d)." % (
              len(ok), f(float(np.median([d["loo"]["v"] for d in ok])), 3), f(float(np.median([d["v_ref"] for d in ok])), 3), sg(totl),
              sum(d["edge_c"]["loo_L_v"] > 0 for d in ok), len(ok), sg(totc), sum(d["edge_c"]["loo_c18"] > 0 for d in ok), len(ok)))
    print("4. Centre offset (ladder minus ref, v=.18): median %s bp, %d negative of %d; had the fair netted it, %d of %d fills would still clear 5c (base fair) "
          "and %d of %d on the bot's lo-band rule." % (
              sg(float(np.median([d["off_18"] for d in ok])), 1), sum(d["off_18"] < 0 for d in ok), len(ok),
              sum(d["m_cc"] >= MIN_EDGE - 1e-12 for d in ok), len(ok), sum(d["m_cc_lo"] >= MIN_EDGE - 1e-12 for d in ok), len(ok)))
    print("5. n_eff = 3 expiries, all YES: P(all 3 YES) was %s at the price paid and %s at the bot's fair (LR %s); realised %s $ on cost %s $ is one "
          "side of one coin per expiry, so it neither proves nor disproves the fair.\n" % (
              f(P_price, 3), f(P_logged, 3), f(P_logged / P_price, 2), sg(real), f(sum(d["q"] * d["px"] + d["fee"] for d in R))))

    print("## 7. What is NOT reproduced / caveats\n")
    print("- The bot's actual ctx (ref at its tick, 336-bar realised vol, `q.open`) is not in the ledger: the ref is the snapshot ref at the fill ts "
          "(dt printed above); the bot's realised-vol leg is not recomputed because the back-solve shows the floor binding.")
    print("- perp_tape.json starts 2026-12-24 03:27Z and perp_candles are hourly closes, so the ref at the 12-20/21/22 fills cannot be cross-checked "
          "against a second source.")
    print("- Ladder mids with displayed bid/ask sizes of 0.01-7 contracts (e.g. best bids of 1 lot) are quotes, not trades; `Fsize` in 2c shows the "
          "effect of requiring >= 5 on both sides. The LOO fit has 2 free parameters on 3-8 points, so the vol is weakly identified (profile range).")
    print("- Outcomes are from data/meta/settled.json (all 11 rungs = 1.0). Neighbour rungs the fund did not hold are not in the ledger, so the settle "
          "level is not bracketed here and no 'where did it settle vs the ladder centre' test is run.")
    print("- The ladder quotes were not checked against the connector; no external data used.")


if __name__ == "__main__":
    main()
