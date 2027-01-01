---
id: PASSTHROUGH-436
title: Documented null (bandit pick passthrough, 2026-12-31 to 01-01) - three new structure angles on the AAA gas/diesel ladders and the wholesale perps; the only statistical finding (the weekly ladder's centre follows the daily ladder's by about an hour, Granger t +3.8 gas / +3.5 diesel, reverse 0.04) is unconfirmed on recorded books and 1 to 5c short of the cost wall; the other two are flat zeros
family: passthrough
desk: P4
mandate: P4
author: "Sonnet researcher for the Head of Research (bandit pick: passthrough)"
status: rejected
claimed_by: null
created: 2027-01-01
---

## Hypothesis
Three angles that no PASSTHROUGH / CROSSTENOR / CRACK idea or bazaar "do not rebuild" line names, each a relation between two
ladders or a ladder and a perp, each written as a script docstring before its first number printed:

- **A. The weekly ladder lags the daily ladder.** KXAAAGASW / KXDIESELW (listed 7 days ahead, 2c grid) and the day-ahead
  KXAAAGASD / KXDIESELD (listed about 14 h ahead, 0.5c or 1c grid) read the same AAA series. If the weekly's quoters reprice after
  the daily's, a taker who buys the weekly rung nearest 50c in the direction of the daily centre's last hourly move is paid when the
  weekly catches up. Claim: the hourly change of the weekly centre at t+1 loads on the daily centre's change at t (slope >= 0.2,
  cluster t >= 2.5) while the reverse does not, AND the follow trade nets more than 0 after the fee at +2 h or held to the print.
- **B. Gas leads diesel (or the reverse) inside the day-ahead ladders of one date** (same wholesale drivers, different grids).
- **C. The wholesale perps lead the AAA ladders by an hour or two** (WTI, Brent, RBOB for gas, ULSD for diesel; hourly perp candle
  return against the next hours' change of the weekly and daily centre).

**Verdict: none clears the bar; rejected, nothing seated.** A is a real statistical lead in the hourly Kalshi history candles for gas
(stable in both halves) that does not reproduce on the engine's recorded 30-minute books, is not stable for diesel, and whose best
tradable cell is inside the wall (details below). B and C are zeros.

## Mechanism (why the edge would exist and who is on the other side)
Candidate counterparty for A: the weekly book's resting quoters (1,000 to 3,000 lots a level on the 2c grid, Brent-style template
sizes per CROSSTENOR-616 / 609) who re-centre on an hourly rhythm, against the daily book's quoters who see the next print's
information first. Measured: the weekly's centre does follow, about 0.57 of the daily's hourly centre move arriving in the next
hour. **Nothing shows that they keep paying after costs**: at the touch, entry plus exit, the follow trade loses 1.4c (gas, +2 h) and
5.1c (diesel, +2 h). For B and C there is no counterparty to name because there is no measurable lead. The total response of the weekly
to a 1c daily-centre move is about 2.3c over four hours (sum of the lag slopes), which is the lag-1 persistence of the AAA print
(PASSTHROUGH-433 measured the same persistence) reaching the longer tenor, not an error.

## Markets and data
- Series: KXAAAGASW, KXAAAGASD, KXDIESELW, KXDIESELD (centre = the 0.5 crossing of the YES mids between two rungs whose spreads are
  30c or less, the same centre function as `research/notes/code/fable_fuel_centre_vs_momentum.py`); perp candles KXWTIFUTURE,
  KXBRENTFUTURE, KXRBOBFUTURE, KXDIESELFUTURE (`panel.perp_candles`; RBOB and diesel hold only 2026-12-10 on, 312 hourly candles).
- Data: `panel.history_frames` (Kalshi's hourly candles, **closing** bid and ask of each hour, sizes 0, in-sample months 2026-08-22 on)
  plus `panel.frames` (recorded, 30 minutes, 2026-12-19 on), `panel.outcomes`. Default readers only: the hold-out months were not read
  (no `holdout=` argument anywhere, no `data/meta/panel/history/` access). 20 weekly and 133 daily events per fuel.
- Caveat stated for every A number: a history frame is one closing quote an hour; the recorded sample has only 11 to 12 days with a
  bracketed centre on both ladders.
- Clock: slow (30 min) would be the only one that could act; the lead, where it exists, is about one hour.
- Scripts and outputs (all `python3 -I`, repo root, read-only; run in this order):
  `research/notes/code/passthrough436_weekly_daily_leadlag.py` (.out.txt, 11 s), `passthrough436_granger_markout.py` (.out.txt),
  `passthrough436_granger_halves.py` (.out.txt), `passthrough436_cross_fuel_and_perps.py` (.out.txt).
- **Cells tried: 84** (A: 14 lag cells + 4 Granger + 28 markout + 12 split; B: 2; C: 24). Bonferroni bars used: 3.0 to 3.1 for the
  families of 24-28, 2.5 for the four Granger cells. The lag cells were widened from 6 to 14 after the first run (declared in the
  docstring); the recorded hourly-step rerun (n 49 to 58 rows) is post-hoc and empty.

## Results
**A. Weekly follows daily (slope of dW on dD, cents per cent of centre; cluster-by-UTC-day t; n hour rows).**
- Lag profile, gas (weekly change at t+k on daily change at t), k = -3..+3: -0.10, -0.02, **+0.46**, **+0.64**, **+0.59**, **+0.46**, +0.17
  (t -0.7, -0.1, +3.7, +5.4, +5.0, +3.7, +1.8; 124 days). Diesel: -0.01, +0.39, +0.07, **+0.56**, **+0.64**, +0.31, +0.26 (t 2.9 to 3.8 at
  k = 0, +1). The hump is centred 0.6 to 0.7 hour after the daily move.
- **Granger (own lags and the other series' lag controlled; 1,256 gas / 949 diesel hour rows on 123 / 106 days):** weekly on daily
  `a = +0.569 (t +3.83)` gas, `+0.606 (t +3.49)` diesel; daily on weekly (reverse) `+0.039 (t +2.66)` gas, `+0.014 (t +0.59)` diesel.
  So the lead runs one way and is 15 to 43 times larger than the reverse.
- **Stability:** gas Aug-Oct +0.556 (t +3.05, 68 days), Nov-Dec +0.548 (t +3.63, 53 days): stable. Diesel Aug-Oct +0.792 (t +3.99),
  **Nov-Dec +0.077 (t +0.33)**: not stable. **Recorded 30-minute books (12-19 on): gas -0.353 (t -0.82, 144 rows, 11 days), diesel -0.387
  (t -1.80, 142 rows, 12 days)**: the wrong sign, thin. So the lead is unconfirmed on the only books the fund can trade, and the
  candle version may reflect thin weekly rungs whose hourly closing quote is stale rather than a tradable lag.
- **Trade (|daily centre move| >= 0.3c, weekly rung nearest 50c, taker, C = 30, fee `ceil(0.07*C*p*(1-p))` = 53c on 30 lots at p 0.5
  = 1.77c a contract; cents a contract net, mean of UTC-day means):**

  | cell | gas (59 trades, 35 days) | diesel (40 trades, 26 days) |
  |---|---|---|
  | marked at the mid +1 h / +2 h / +4 h, entry fee only | -0.53 (t -0.4) / +1.77 (t +0.7) / +3.38 (t +1.5) | -1.77 (t -1.9) / -1.45 (t -1.1) / +0.98 (t +0.5) |
  | exit at the touch +1 h / +2 h / +4 h, entry and exit fee | **-3.48 (t -2.4) / -1.41 / +0.39** | **-4.86 (t -5.3) / -5.09 (t -3.3) / -2.96** |
  | held to the print, entry fee only | +1.16 (t +0.14, 30 days) | +6.01 (t +0.73, 26 days) |

  At |move| >= 0.5c (gas 16 trades on 10 days, diesel 14 on 8): mid +2 h +3.90 (t +2.24) gas, held to the print +10.82 / +17.54 with
  t 0.87 / 1.11. None of the 28 cells reaches the 3.0 bar; the only |t| above it are negative (diesel touch exits).
- Why it is dust: a 0.2c weekly-centre catch-up is 2 to 4c of probability at the weekly's steepest rung, against an entry fee of 1.77c
  and a half-spread, and a round trip pays both.

**B. Gas vs diesel day-ahead ladders of one date (1,093 hour rows, 119 days, 133 dates):** diesel on gas `+0.028 (t +0.58)`, gas on
diesel `+0.074 (t +0.96)`. No cross-fuel lead.

**C. Perp return (%) to ladder centre change (cents), t+1 and t+2, 24 cells, cluster t:** the largest |t| is 2.44 (gas daily on the RBOB perp at +2,
**negative** -0.038) and the largest slope is diesel weekly on WTI at +1: +0.089 c per 1% (t +1.79). 0 of 24 reach 3.1. Typical slope
0.00 to 0.05 c per 1%: a 1% WTI move shifts a weekly centre by about 0.03c, 0.3 to 0.5 points of probability, inside any wall
(PASSTHROUGH-433 measured the same dust with daily crude prints; the hourly perps add nothing). RBOB and diesel cells have only 10 to 15
days of overlap: underpowered, not "no effect".

## Expected edge net of fees and spread, and capacity
None. Arithmetic for the best A cell (gas, |move| >= 0.3c, +2 h): gross mark at the mid +1.77c after the entry fee (t +0.7); a taker exit
adds the spread and a second fee and the net is -1.41c. Holding to the print keeps only the entry fee and gives +1.16c on 30 close days (t +0.14): no signal above the noise. Capacity if real: 59 signals in 35 days on one rung, 1,000+ lots displayed
(CROSSTENOR-616), i.e. not the limit.

## Kill condition (pre-declared; status is rejected, so this is the reopen rule)
Reopen A only if on RECORDED 30-minute frames, 2026-12-19 through **2027-02-17 (60 days)**, the gas Granger cell (`passthrough436_granger_halves.py`,
"recorded" line) gives `a >= +0.30` with cluster t >= 3.0 and the reverse `a' <= 0.10`, AND the declared follow trade (|move| >= 0.3c, +2 h mark at
the touch, entry and exit fees) nets above 0 on at least 20 close days. If the recorded coefficient is below +0.10 at that date, the candle lead
was a stale-quote artefact: delete the idea. B and C reopen only on `KXRBOBFUTURE` / `KXDIESELFUTURE` with 40 overlapping days (about 2027-01-22,
the same date PASSTHROUGH-433 names), and only if a slope exceeds 0.1 c per 1% with t >= 3.

## Risks and failure modes
- The A lead is measured on hourly closing quotes; a weekly rung that did not trade in the hour keeps an old quote, which gives a lag with no
  trader behind it. The recorded books (two-sided, displayed size) do not show it. That is the LESSONS rule "fills are stamped at tick start
  while quotes come over the next 91-121 s" applied to candles.
- Gas weekly and gas daily share the same print on Mondays; the pairing rule (weekly closing at least 1 h after the daily) drops that twin, but
  Sunday-to-Monday pairs are one day apart and the two books share quoters (CROSSTENOR-403: twins identical to the cent).
- Repeats LESSONS "Measure the sign of a model's error" (it is here the sign that fails on recorded books) and "count closes, not rungs" (unit is the UTC day).
- Not tested, so not claimed: a maker that pulls weekly quotes after a daily move of 0.3c or more (the lead, if real, is the adverse selection a weekly maker meets).

## Sources (each opened by the author)
- Repo files read in this shift: `CLAUDE.md`, `FUND.md` section 1, `roles/_COMMON.md`, `research/IDEA_TEMPLATE.md`, `research/notes/bazaar-2026-12-28.md`,
  `-12-30.md`, `-12-31.md`, `LESSONS.md` (carried-over sections and P4-01..04), `DATA_SOURCES.md` (AAA page: no API, terms unknown),
  `research/notes/fuel-centre-and-weekly-favourites-2026-12-30.md` (centre rmse 0.32c at 2 days out; AR loses), PASSTHROUGH-408, -433
  (lag-1 pass-through 0.15c per 1% crude, absorbed by 4 h), CROSSTENOR-403, -609, -616 (weekly-to-month-end bridge), OVERREACT-834 (quote noise
  reverts about 40% a frame, shared by siblings), the titles of every PASSTHROUGH, CROSSTENOR and CRACK idea on file.
- `scripts/markout.py --brief` (run 2027-01-01 00:10Z): KXAAAGASD taker -1.36c at +600 s (0 of 5 days), join -0.91c; KXAAAGASW taker -0.90c; no AAA line is a LEAD.
- No external page was opened (WebFetch was not used: AAA, FRED and Kalshi pages are refused per the 12-31 bazaar; the Kalshi connector was not needed).
