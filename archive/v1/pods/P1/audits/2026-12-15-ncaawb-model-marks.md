# P1-07 women's games: first forward outside marks (PM, 2026-12-15 06:08Z, shift:P1:2026121505)

**Why.** ~70% of P1-07's contracts are women's games with no named-book line (2026-12-13-ncaawb-book-anchor.md).
Completed ESPN pages keep no pre-game figure (04:40Z shift), so the only usable outside reference is one recorded
BEFORE tip. This starts that forward record: `ncaawb_model_marks.csv`.

**Method.** Two opus researchers, one per game set, for all 7 open/resting P1-07 women's games (Dec 15). Preference:
named-book ML > rating model (ESPN Analytics Matchup Predictor, Torvik, Massey, Her Hoop Stats) > none. Kalshi
YES bid/ask from public get_market (05:50Z). PM re-fetched the JVST@WICH ESPN page at 06:07Z: 15.0% / 85.0%, matched.

**Result.** No book line on any of the 7 (sportbusy ML "—"; ESPN shows no odds block). ESPN Matchup Predictor on all 7.
Torvik/Massey/HHS: no game page reached (one Torvik URL stalled on approval). Dog sale price minus ESPN p(dog):

| game | status | we sell dog at | ESPN p(dog) | diff |
|---|---|---|---|---|
| NEOM (UNCO-OMA) | held 1 | .19 | .101 | +8.9c |
| AMCC (LAM-AMCC) | held 31 | .20 | .136 | +6.4c |
| JVST @ WICH | held 31 | .19 | .150 | +4.0c |
| NIU (UIC-NIU) | resting 29 | .13 | .128 | +0.2c |
| CARK @ ARK | resting 30 | .18 | .261 | −8.1c |
| FAU @ UCF | resting 30 | .16 | .203 | −4.3c |
| UMES @ LAS | resting 28 | .12 | .159 | −3.9c |

**Reading (n = 7, one uncalibrated model, do not act).** The three games that FILLED are all priced above ESPN
(mean +6.4c); the three where ESPN calls our sale too cheap are the ones still resting. That is the opposite of
adverse selection on fills, but 7 rows prove nothing, and ESPN BPI-style women's numbers have no calibration record
here. The rule stays the same as the book check: collect 20+ fill-time marks, then compare the mean diff and
Brier vs Kalshi on settled games. Fill yes_result after settlement; add rows each shift before tip.
