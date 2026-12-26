#!/usr/bin/env python3
"""What would Kalshi's commodity funding rule have charged, against what the paper engine charges?  (read-only)

The engine charges three instantaneous premiums a day at 0/8/16 ET (the CRYPTO schedule, engine/perps.py funding_rate).
Kalshi's metals perps pay ONCE a day at 10:00 ET Mon-Fri on the equal-weight mean premium of the period, deadband
0.002%, clamp 2% (docs/PERPS_SPEC.md "Funding: what the primary sources say"; ops/requests/ENG-perp-funding-rule.md).
This script replays both on data/meta/perp_bars.json (30-minute bars [ts, mid, ref, spread, open]: only OPEN, non-stale
bars count, engine.perptape.bar_flags) and prints, per ticker, the cost of holding ONE long dollar of notional:

    python3 scripts/funding_whatif.py [--data data] [--tickers KXGOLDPERP,...] [--days 5]

Units are basis points of notional (1 bp = 0.01%) per ET calendar day, long side (a short earns the negative).
The "old" column is the engine's rule applied to the bar at-or-before each 0/8/16 ET instant (a closed or stale bar
charges 0, as funding_rate does for a closed book); the "new" column is commodity_funding_rate over the bars since the
previous 10:00 ET weekday instant, charged on the weekday instant's ET date. Bars are 30 minutes, so this is the
equal-weight mean at 1/15 of Kalshi's per-minute sampling: a measurement of the size of the change, not a prediction of
the exact rate. Nothing is written; nothing in the engine reads this.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import perps as P                      # noqa: E402
from engine.perptape import bar_flags              # noqa: E402

METALS = ["KXGOLDPERP", "KXSILVERPERP", "KXPLATINUMPERP", "KXPALLADIUMPERP", "KXCOPPERPERP", "KXALUMINUMPERP"]

# ENERGY (--energy), terms per CONTRACT dollar (the bars are quoted per contract: WTI and Brent 0.01 bbl, HH 0.1 MMBtu,
# RBOB and diesel 1 gal), once a day at 14:30 ET on weekdays (the filings say "days the Reference Contract is open": no
# holiday calendar here), equal-weight mean of the premiums in dollars, deadband and clamp in dollars:
#   WTI   $0.01/bbl, $1.00/bbl   -> 0.0001, 0.01 per contract   (CFTC WTIPERP, WTIFUTURE; metadata agrees)
#   Brent $0.01/bbl, $1.00/bbl   -> 0.0001, 0.01                (CFTC Brent future ptc11132652394; metadata agrees)
#   HH    $0.001, $0.10 /MMBtu   -> 0.0001, 0.01                (CFTC HHGASFUTURE ptc11122652305; metadata agrees)
#   RBOB  $0.0001, $0.05 /gal    -> 0.0001, 0.05                (CFTC RBOBFUTURE ptc12092666588; metadata agrees)
#   diesel: NO FILING FOUND; the public perps metadata (0.0001, 0.05) is used as an ASSUMPTION.
# The filings' observation floors (3,600 per-second observations for Brent and HH; none for RBOB; WTI's 60 vs 3,600 is unsettled so none) are
# applied as 2 open 30-minute bars (energy_min_obs, from the config; an approximation, a bar open at its last tick is not 1,800 open seconds). Read through WebFetch (paraphrased, not diffed against the PDFs): docs/PERPS_SPEC.md.
ENERGY = {"KXWTIFUTURE": (0.0001, 0.01), "KXBRENTFUTURE": (0.0001, 0.01), "KXHHGASFUTURE": (0.0001, 0.01),
          "KXRBOBFUTURE": (0.0001, 0.05), "KXDIESELFUTURE": (0.0001, 0.05)}
ENERGY_HOUR_ET, ENERGY_MIN_ET = 14, 30


def energy_min_obs(tk, pc):
    """Open bars a window needs, read from the live config terms (perps.funding_commodity.ENERGY, engine.perps.min_obs_for):
    Brent and HH 2 (3,600 s on 30-minute bars), WTI none (60 vs 3,600 unsettled), RBOB none, diesel assumed like RBOB."""
    return P.min_obs_for(P.commodity_params(tk, pc))


BAR_S = 1800.0          # the bars are 30-minute slots stamped at their START; the value is the slot's last tick


def usable_bars(rows):
    """[(ts, premium)] for the open, non-stale bars with a mid and a reference, stamped at the bar's END like
    engine.perps.premium_samples: a bar's value is the last tick of its slot, so it is only known then (stamping at the slot
    start, as this script did until 2026-12-26, let a window reach up to 30 minutes past its instant)."""
    out = []
    for row, (op, stale) in zip(rows, bar_flags(rows)):
        if op and not stale and row[1] and row[2]:
            out.append((float(row[0]) + BAR_S, (row[1] - row[2]) / row[2]))
    return out


def usable_bars_abs(rows):
    """[(ts, premium in contract dollars, ref)] for the open, non-stale bars with a mid and a reference (stamped at the
    bar's END, see usable_bars)."""
    out = []
    for row, (op, stale) in zip(rows, bar_flags(rows)):
        if op and not stale and row[1] and row[2]:
            out.append((float(row[0]) + BAR_S, float(row[1]) - float(row[2]), float(row[2])))
    return out


def et_date(ts):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ts + P._et_offset_h(ts) * 3600.0, timezone.utc).strftime("%Y-%m-%d")


def old_rule(bars, t0, t1, pc):
    """{ET date: summed long rate} of the engine's 0/8/16 ET instantaneous charges in (t0, t1]."""
    out = {}
    for t in P.funding_instants(t0, t1, pc):
        prior = [b for b in bars if b[0] <= t]
        if not prior or t - prior[-1][0] > BAR_S:                 # no usable bar ended within the last 30 min: the book was closed or stale
            continue
        q = {"bid": 1.0, "ask": 1.0, "ref": 1.0 / (1.0 + prior[-1][1]), "open": 1}      # mid 1, so (mid - ref) / ref = premium
        r = P.funding_rate(q, pc)
        out[et_date(t)] = out.get(et_date(t), 0.0) + r
    return out


def new_rule(bars, t0, t1, hour_et=10, deadband=0.00002, cap=0.02):
    """{ET date: long rate} of the once-a-day weekday rule in (t0, t1]."""
    out, prev = {}, None
    allin = P.weekday_instants(t0 - 5 * 86400.0, t1, hour_et)
    for t in allin:
        if prev is not None and t > t0:
            prem = [p for ts, p in bars if prev < ts <= t]
            out[et_date(t)] = P.commodity_funding_rate(prem, deadband, cap)
        prev = t
    return out


def new_rule_energy(bars_abs, t0, t1, deadband, cap, hour_et=ENERGY_HOUR_ET, minute_et=ENERGY_MIN_ET, min_obs=1):
    """{ET date: long rate as a FRACTION of the reference} of the once-a-day weekday energy rule in (t0, t1]: the equal-weight
    mean of the dollar premiums since the previous instant, zero inside `deadband` dollars, clamped to +-`cap` dollars,
    divided by the reference at the last bar before the instant (so it is comparable with the legacy fractional rule). A window
    with fewer than `min_obs` open bars charges nothing (the filings' 3,600-second floor, 2 bars)."""
    out, prev = {}, None
    for t in P.weekday_instants(t0 - 5 * 86400.0, t1, hour_et, minute_et):
        if prev is not None and t > t0:
            window = [b for b in bars_abs if prev < b[0] <= t]
            if window:
                out[et_date(t)] = P.commodity_funding_rate([b[1] for b in window], deadband, cap, min_obs) / window[-1][2]
            else:
                out[et_date(t)] = 0.0
        prev = t
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default="data")
    ap.add_argument("--tickers", default=",".join(METALS))
    ap.add_argument("--days", type=float, default=5.0)
    ap.add_argument("--energy", action="store_true", help="the five energy perps on the 14:30 ET rule (diesel's terms are assumed)")
    a = ap.parse_args(argv)
    if a.energy and a.tickers == ",".join(METALS):
        a.tickers = ",".join(ENERGY)
    d = pathlib.Path(a.data)
    bars = json.loads((d / "meta" / "perp_bars.json").read_text())
    cfg = json.loads((ROOT / "config" / "fund.json").read_text())
    pc = cfg.get("perps") or {}
    print(f"{'ticker':<17}{'days':>5}{'old bp/day':>12}{'new bp/day':>12}{'old/new':>9}   (long side; bp of notional per ET day)")
    tot_o = tot_n = 0.0
    for tk in [t for t in a.tickers.split(",") if t]:
        ub = usable_bars(bars.get(tk) or [])
        if len(ub) < 20:
            print(f"{tk:<17}  too few usable bars ({len(ub)})")
            continue
        t1 = ub[-1][0]
        t0 = max(ub[0][0] + 86400.0, t1 - a.days * 86400.0)
        if tk in ENERGY and a.energy:
            ua = usable_bars_abs(bars.get(tk) or [])
            old, new = old_rule(ub, t0, t1, pc), new_rule_energy(ua, t0, t1, *ENERGY[tk], min_obs=energy_min_obs(tk, pc))
        else:
            old, new = old_rule(ub, t0, t1, pc), new_rule(ub, t0, t1)
        days = sorted(set(old) | set(new))
        o = sum(old.get(x, 0.0) for x in days) * 1e4 / max(1, len(days))
        n = sum(new.get(x, 0.0) for x in days) * 1e4 / max(1, len(days))
        ratio = f"{o / n:>8.1f}x" if abs(n) > 1e-9 else f"{'n/a':>9}"
        print(f"{tk:<17}{len(days):>5}{o:>12.2f}{n:>12.2f}{ratio}")
        tot_o += o
        tot_n += n
    print(f"{'sum of tickers':<17}{'':>5}{tot_o:>12.2f}{tot_n:>12.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
