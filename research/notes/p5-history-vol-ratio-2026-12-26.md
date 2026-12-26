# P5: ladder-implied vol / realised vol on Kalshi's own history (2026-12-26)

**Question.** Is the vol on daily/weekly terminal ladders above or below the vol that happens? R = implied / realised sets the sign of any reflection-model edge. Data: `engine.panel` history. Script and `.out.txt` alongside (re-run, byte-identical).

**Method as run.** Event = one close of one "above K" series. Hourly frame at the hour ending closest to 24 h (also 6 h) before the close, ties to the earlier hour; `yb/ya` are CLOSING quotes of that hour, sizes 0. Rung: bid > 0, mid = (bid+ask)/2 or the bid if no ask, mid 0.05..0.95; at least 4 rungs and a mid spread of at least 0.25 (guard fixed before any R). Least squares on mids for S0 and s. Realised (calendar time): trailing 10 print returns known at the frame; 14-day hourly perp closes (frozen dropped, at least 150 returns); primary = perp where held, else prints. Cluster = close day.

**Headline (24 h, primary, table A).** gm R = geometric mean over close-days; halves split at the median close-day.

| und | fits/events | n ev | n days | med R | gm R | t | t NW5 | H1 / H2 | 6 h med R |
|---|---|---|---|---|---|---|---|---|---|
| WTI | 82/82 | 70 | 69 | 1.11 | 1.11 | 3.8 | 1.9 | 1.27 / 0.98 | 1.52 |
| Brent | 71/81 | 62 | 62 | 1.15 | 1.23 | 2.4 | 1.6 | 1.50 / 1.01 | 1.27 |
| gold | 81/84 | 70 | 70 | 0.97 | 0.97 | -1.0 | -0.7 | 1.00 / 0.94 | 0.94 |
| silver | 81/84 | 70 | 70 | 0.93 | 0.94 | -2.6 | -2.0 | 0.88 / 1.00 | 0.87 |
| copper | 77/84 | 67 | 67 | 0.97 | 0.95 | -1.6 | -1.0 | 0.93 / 0.97 | 0.93 |
| natgas | 51/81 | 41 | 41 | 1.62 | 1.98 | 6.0 | 3.5 | 2.51 / 1.58 | 1.60 |
| pooled | | 380 | 72 | 1.03 | 1.10 | 3.4 | 2.1 | 1.21 / 1.00 | 1.11 |

Natgas fits are poor (28 of 51 have rms error above 3c; 6 give s above 1.5). Post-hoc table M (rms at most 3c, a round number added after seeing this): natgas 21 close-days, gm R 1.37, t 6.5, halves 1.39 / 1.35. WTI weekly ("between" brackets), diesel and AAA are not analysed.

**Checks.** Fitted centre vs prior print: sane. Perp vs prints trailing vol: 0.89 to 1.19 (n 3-26) except **Brent 1.97** (n 12), so Brent perp-based R is biased low. Outcome dispersion Q (FWD, inflated by centre error): natgas 0.78 on clean fits, agreeing with R near 1.3; metals and WTI 1.2-1.3, opposite in sign to trailing R near 0.95: unresolved.

**Weekend/holiday.** Monday closes (frame on Sunday), 13-14 per underlying, are not different (natgas 1.56, others 0.94-1.08). Holiday-adjacent closes (09-04, 09-08, 11-25..27) number 1-5 per underlying: no conclusion.

**For a touch model.** Rule fixed in advance: R above 1.10 or below 0.90, same sign in both halves, t above 2. **Only natgas clears it** (A, B, M, N). Brent clears on prints-only only; WTI and Brent exceed 1.10 in the first half only; silver's R below 1 likewise; gold and copper sit in 0.90-1.10. For WTI, Brent, gold, silver and copper the market's vol is **not told apart from realised** here. Natgas ladder vol is about 1.35-1.4 times realised in both halves, so a reflection model at realised vol prices YES touch rungs below the ladder-implied level (market YES rich): about -10c on a 0.15 rung and -14c on a 0.30 rung at R = 1.37, independent of the 5 days (R = 1.2: -6.6c, -8.6c); taker fee 1c and 2c. A ratio, not an edge: it assumes natgas touch markets carry the terminal ladders' vol (unmeasured); the 5-day horizon was not tested; no fill, depth or net P&L was computed.

**Caveats.** Closing-hour quotes, depth unknown. Perp history only from 11-26 (WTI 10-27, Brent 11-16), so primary R is mostly prints-based (natgas: 3 perp events). A 10-print vol has about 22% error per event and windows overlap, so plain t overstates. Calendar-time realised ignores weekend and intraday seasonality (WTI 6 h R 1.5 is not an edge; its Q is 1.12). A 10-return window biases R up about 5%. Front-month rolls not separated. Small n (41-70 days). Tried: 14 R tables (A-N) plus 4 diagnostic blocks, each x 6 underlyings + pool.

**Falsify.** Natgas R inside 0.90-1.10 over the next 30 recorded close-days, or recorded two-sided books with depth giving R near 1.

**Blind replica (PM, 12-26).** A second subagent that had read none of the above ran a different recipe (trailing 10 prints only, KXWTI bracket-free, RMSE-agnostic least squares): natgas gm R 1.98 (mean ln R +0.567, t 5.1, both halves positive), Brent +0.284 (first half 1.5x, second 0.94 median), WTI +0.079 (first half only, second half 0.26 t), gold +0.056, silver +0.006, copper -0.014. Pool +0.138 (t 5.5), +0.074 once fits with RMSE above 0.05 (mostly Sept natgas and Brent) are dropped. Same verdict: only natgas is told apart from realised vol; WTI and Brent are a first-half effect; the metals are about 1.0. Replica script and outputs were kept in the session scratchpad, not the repo.
