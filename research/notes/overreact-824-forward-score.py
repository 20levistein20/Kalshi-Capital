#!/usr/bin/env python3
"""OVERREACT-824 forward scorer (pre-registered 2026-12-22, before any 2026-12-22 settlement existed).

Run: python3 -I research/notes/overreact-824-forward-score.py   (numpy + scipy; reads only overreact-824-forward.tsv; no network)

Input file research/notes/overreact-824-forward.tsv, one row per qualifying close, appended by the researcher the same evening:
  day  event  L  U  tape_ts  ref  bid  ask  last  candle_close
 day        YYYY-MM-DD of the close (22:00:00Z), Mon-Thu daily KXGOLDD only (not the Thursday 12-24 or 12-31 weekly/year-end events,
            not Fridays: those are other series with other clocks and grids)
 L, U       highest YES strike and lowest NO strike read with the public connector get_market (result field), U - L = 10, two-sided
 tape_ts    epoch seconds of the last data/meta/perp_tape.json KXGOLDPERP row at or before 22:00:00Z (must be <= 150 s old)
 ref,bid,ask,last   that row's values divided by 0.001 (dollars of gold); candle_close = hourly candle ending 22:00Z / 0.001

Rules (fixed now; sigma fixed at 1.5 dollars = tape timing noise plus feed noise, from the backfill sensitivity in the .out.txt):
  estimand  d_ref = S* - ref, interval-censored: day i contributes P(L < ref + d + e <= U), e ~ N(0, 1.5^2); profile 95% CI.
  CONFIRMED iff n >= 8 and CI lower bound > 0 and point estimate >= +0.75 dollars  (a ref-centred gold fair is biased low; a correction is worth 3c+ at 1 h)
  KILLED    iff n >= 6 and CI upper bound < +0.75   (a bias big enough to pay for itself is excluded; keep ref)
  otherwise UNDECIDED; at 2027-01-15 anything but CONFIRMED is closed and no correction is used.
Informational only (no verdict): the same estimate with mid and last as the centre, to say whether the settle sits with ref or with the perp's trades.
"""
import csv
import sys
from datetime import date
from pathlib import Path

import numpy as np
from scipy.stats import chi2, norm

HERE = Path(__file__).resolve().parent
SIG = 1.5
DEADLINE = date(2027, 1, 15)


def interval_ci(c, L, U):
    g = np.round(np.arange(-8.0, 8.0001, 0.05), 2)
    z = norm.cdf((U[None, :] - c[None, :] - g[:, None]) / SIG) - norm.cdf((L[None, :] - c[None, :] - g[:, None]) / SIG)
    ll = np.log(np.clip(z, 1e-300, None)).sum(axis=1)
    i = int(np.argmax(ll))
    keep = g[2 * (ll[i] - ll) <= chi2.ppf(0.95, 1)]
    return float(g[i]), float(keep.min()), float(keep.max())


def main():
    rows = list(csv.DictReader(open(HERE / "overreact-824-forward.tsv"), delimiter="\t"))
    rows = [r for r in rows if r.get("day", "").startswith("20")]
    n = len(rows)
    print("OVERREACT-824 forward scorer: %d qualifying closes in overreact-824-forward.tsv" % n)
    if n == 0:
        print("NOT YET: no 2026-12-22-or-later close recorded. Verdict UNDECIDED. Deadline %s." % DEADLINE)
        return 0
    L = np.array([float(r["L"]) for r in rows])
    U = np.array([float(r["U"]) for r in rows])
    assert np.all(U - L == 10.0), "every bracket must be one $10 cell"
    ref = np.array([float(r["ref"]) for r in rows])
    mid = np.array([(float(r["bid"]) + float(r["ask"])) / 2 for r in rows])
    last = np.array([float(r["last"]) for r in rows])
    cc = np.array([float(r["candle_close"]) for r in rows])
    for name, c in (("ref (verdict)", ref), ("mid", mid), ("last", last), ("candle close", cc)):
        d, lo, hi = interval_ci(c, L, U)
        print("%-14s d = S* - centre: estimate %+.2f, 95%% CI (%+.2f, %+.2f]; C in (L,U] on %d of %d days" % (
            name, d, lo, hi, int(np.sum((L < c) & (c <= U))), n))
    d, lo, hi = interval_ci(ref, L, U)
    if n >= 8 and lo > 0.0 and d >= 0.75:
        v = "CONFIRMED"
    elif n >= 6 and hi < 0.75:
        v = "KILLED"
    else:
        v = "UNDECIDED"
    print("VERDICT (ref centre): %s (n=%d)" % (v, n))
    return 0


if __name__ == "__main__":
    sys.exit(main())
