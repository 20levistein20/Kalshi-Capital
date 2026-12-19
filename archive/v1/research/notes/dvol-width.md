# DVOL width vs the Kalshi book on crypto ladders (P3 core thesis, 2026-12-09)

**Verdict: book beats DVOL width** (one day, 14 independent clock-hours; every cut has the same sign, but t = 1.6
at the most conservative unit). **Question.** A Gaussian in ln(price) centred on each ladder's own implied median m,
width DVOL/100 x sqrt(tau/365d): does it beat the book mid on settled rungs? Spot cancels: only WIDTH is tested.
**Data and its limits.**
- Only Dec 9 01:36-16:24 UTC is scorable. Dec 2 events and all daily events are unsettled in `settled.json`.
- 26 hourly underlying-closes, 52 series-events, 108 fitted ladders, 860 rung-snapshots (595 markets).
- **Every tau is < 1 h**, so the 1-6 h / 6-30 h / >30 h buckets are empty.
- 305 outcomes are Kalshi `result`. 555 are inferred from siblings: KXBTC and KXBTCD settle on the same 60-second
  BRTI average (per rules.json; 0 inconsistencies).
- DVOL is point-in-time, from the `cache/ext.json` of each ledger commit (latest <= snapshot ts, median age 4 min).
  BTC 71-75.5, ETH 74-80. Deribit itself: proxy 403 and WebFetch timed out.
- Rungs two-sided, spread <= 10c. Thresholds: probit of P(S>K) on ln K (3-97c rungs, >= 3). Brackets: direct
  least-squares (m, sigma) fit, not cumulated (snapshots hold only some brackets). fitG = book's own Gaussian.

**Width: market sigma / DVOL sigma**, median [p10, p90]. DVOL is wider in 87/108 ladders (81%).

| KXBTC | KXBTCD | KXETH | KXETHD | tau 0-10m (n=16) | 10-30m | 30-60m | all |
|---|---|---|---|---|---|---|---|
| 0.75 | 0.81 | 0.66 | 0.72 | 1.17 | 0.69 | 0.72 | 0.73 [0.53, 1.37] |

A 30-day DVOL cannot follow intraday vol: the ratio is 0.5-0.65 at 05-07 UTC and 0.9-2.0 at 13-16 UTC.

**Brier.** DVOL-mkt > 0 means the book is better. Rung standard errors ignore within-event correlation.

| cut | rungs | mkt | DVOL | fitG | DVOL-mkt (se) |
|---|---|---|---|---|---|
| all | 860 | 0.0958 | 0.1004 | 0.0964 | +0.0046 (0.0014) |
| direct-settled only | 305 | 0.1414 | 0.1484 | 0.1417 | +0.0070 (0.0030) |
| tails <15c/>85c | 581 | 0.0545 | 0.0567 | 0.0546 | +0.0022 (0.0010) |
| middle | 279 | 0.1816 | 0.1913 | 0.1833 | +0.0097 (0.0037) |

By series, DVOL-mkt is +.0036 (KXBTC), +.0048 (KXBTCD), +.0041 (KXETH) and +.0062 (KXETHD).

**Event as the unit**, mean DVOL-mkt:

| unit | n | mean | sd | t | DVOL better in |
|---|---|---|---|---|---|
| series-event | 52 | +0.0058 | 0.0147 | 2.8 | 20 |
| underlying-close | 26 | +0.0063 | 0.0141 | 2.3 | 11 |
| clock-hour (BTC+ETH) | 14 | +0.0056 | 0.0133 | 1.6 | 6 |

**Rescaling DVOL by k** does not rescue it. Brier is 0.0987 at k=0.5, 0.0982 at k=0.7 (the best), 0.1004 at k=1
and 0.1068 at k=1.5, all worse than the book's 0.0958. The book's own Gaussian (0.0964) also loses to the raw mid,
so the book's non-Gaussian shape carries information.

**Falsification: is DVOL simply wider, and does it win only on the rally?**
- Mostly wider; the width wins only on the 11 events where price ran past the book's 1.5 sigma: -0.0085 (se
  0.0032; rally hour KXBTCD-0908 -0.020). It loses on the 41 calm events: +0.0096 (se 0.0021).
- Dropping the best DVOL event gives +0.0063; the median event is +0.0027. The rally helps DVOL; it is not why
  the book wins.

**What a bot would do.** Skip the tail-NO maker that sells when the market is wider than DVOL: there, DVOL's tail
fair was still worse (+0.0029, se 0.0020; 168 rungs, 15 events). P3 bots with sigma = max(DVOL, realized, floor)
price hourlies ~1.4x wider than the book: conservative vetoes, not edge. Only lead left: intraday-seasonal DVOL
scaling, untested; it needs many more settled days.

**Re-run:** `python3 pods/P3/research/dvol_width_study.py --hist <scratch>/ledger_hist.git` (bare repo created on
first use; nothing under data/ written). Without `--hist` it uses one latest DVOL (look-ahead) and says so.

## Addendum 2026-12-10 01:20 UTC (PM, bell A): long-tau re-run
`--hist` re-run with the Dec 9 22:00Z dailies on the ledger: 3,247 rung-snaps, 86 series-events, 23 clock-hours. Book 0.0991 vs DVOL
0.1024 (fitG 0.1001); clock-hour unit +0.0049 (t +2.14). The 6–30 h bucket now has data (3 events, 1,564 rung-snaps): the book still
wins (+0.0039). 1–6 h is the only bucket DVOL leads (−0.0018, 4 events). Best rescale k≈1.3 gives 0.1010, still worse than the book.
Per the pre-registered rule the spot+vol model lane is closed for P3; only 3 long-tau events, so revisit only if a feed changes.
