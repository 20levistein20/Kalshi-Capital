# P5-02 race branch, M1: price-martingale ruin (trader request 1 of 2026-12-24 22:40Z)

Author: quant P5 (developer subagent), 2026-12-25 ~02:20Z. Data: ledger synced 2026-12-25 02:18Z (tick 240), 240 frames,
2026-12-19 23:36Z to 2026-12-25 01:58Z. Paper money only; nothing under data/, engine/, fund/, config/, scripts/, tests/ or pods/ was touched.

**One-line verdict.** The change removes a real, measured model bias (+0.8c to +1.5c on P(YES = lower barrier first) at every priced
gold and silver row, confirmed against a 400k-path Monte Carlo to within 1.5 SE where the parent is 7 to 17 SE off). It does not
create edge: the best net edge over all frames falls from 7.3c to 6.1c, the 06:33Z live order would not have been placed at the
file's `min_edge` 0.06, and 1 frame of 240 (0.42%) clears a 6c net hurdle. **NOT READY** as an edge-bearing seat (see the end).

## 1. The change (exactly one, inside the EVOLVE-BLOCK of `strategies/p5_path/p5_touch_race.py`)

File: `strategies/p5_path/p5_touch_race_m1.py` (class `TouchRaceM1`, NAME "Touch and first-passage race, martingale").
Diff against the parent (`diff strategies/p5_path/p5_touch_race.py strategies/p5_path/p5_touch_race_m1.py`) is: module docstring
(outside the block: says what changed), class name and NAME (identity), and in the block only `exit_up` gains a drift `nu` and
`race` passes `nu = -1/2` up and `+1/2` for the mirrored lower exit. PARAMS and BANDS are unchanged (`min_edge` 0.06 is the file default).

Maths. In units of tau = vol^2 T the log price is Brownian motion with unit vol and drift nu. A price martingale has
log drift -vol^2/2, so nu = -1/2. For exit at w (band width w = ln(U/L), start x = ln(S/L)):

    P(exit at w by tau) = P_inf(x) - e^{nu (w-x)} * sum_n (-1)^(n+1) (n pi / w^2) sin(n pi x / w) e^{-lam_n tau} / lam_n,
    lam_n = n^2 pi^2 / (2 w^2) + nu^2 / 2,     P_inf = (1 - e^{-2 nu x}) / (1 - e^{-2 nu w}).

With nu = -1/2, P_inf = (S - L)/(U - L) for the upper exit and (U - S)/(U - L) for the lower (the mirror, nu = +1/2). With nu = 0 the
series is the parent's, term for term. The deadline stays in the series, so a short deadline still shrinks the probability.
`touch` (the single-barrier KXWHEN reflection) already uses the martingale `v2` term; only the race was driftless in log space.
The KXWHEN `parse_when` bug is NOT touched (second change, follow-up below). The closed form is exactly what the series tends to when
tau/w^2 is large; no separate branch is coded.

Checks (`scripts/check_math.py` in the scripts folder; all numbers from that run):
- Deadline negligible (T 1.019 y, vol 0.17): mutant = (U-S)/(U-L) to 6 decimals (S 3656.5: 0.552857; S 3640: 0.600000; 3675: 0.500000;
  73/81 band at 80: 0.125000). Parent at S 3656.5: 0.541041.
- `exit_up(nu=0)` vs parent `exit_up`: max |diff| 1.3e-8 over 2,000 random (x, w, tau). Upper + lower <= 1 and monotone in tau: 0 violations in 2,000 draws.
- Pre-existing, left alone: the series loop stops when `|term| < 1e-7 and n > 3`; at x/w exactly 0.5 the even-n terms are 0 and it can stop early. Not hit on any recorded row.

## 2. Verification on every recorded frame (re-run by me)

Command: `python3 -I research/notes/p5-touch-race-m1-martingale-2026-12-25-scripts/replay_rows.py <out.json>` (real `run_tick` through the
backtest sandbox with the mutant, `model()` instrumented to also call the parent's `model()` on the same inputs). Re-run twice, rows byte-identical.
Per-row CSV (292 rows): `research/notes/p5-touch-race-m1-martingale-2026-12-25-rows.csv`.

Priced rows: 190 KXGOLDHIT and 102 KXSILVERHIT over 240 frames. On the first 233 frames (to 12-24 22:23Z) that is 183 and 95, the trader's counts, reproduced.
Each series has one band in the ledger (gold 3500V3850, silver 40V45); WTIHIT has 0 priced rows. P(YES) = YES is the lower barrier.

| series (band) | rows | S range | parent P(YES) | mutant P(YES) | change in P(YES): mean [min, max] |
|---|---|---|---|---|---|
| KXGOLDHIT 3500V3850 | 190 | 3574.7 to 3684.9 | 0.458 to 0.778 | 0.470 to 0.787 | +1.06c [+0.81c, +1.19c] |
| KXSILVERHIT 40V45 | 102 | 40.87 to 43.58 | 0.272 to 0.818 | 0.284 to 0.826 | +1.23c [+0.87c, +1.47c] |

At gold 3,650 the change is about +1.2c, as the trader expected. **The trader's second expectation does not hold:** the change is not about 0 for
symmetric bands. It is positive everywhere inside the band, largest in the middle (about w/8 of probability) and vanishing only near a barrier
or as w goes to 0 (`scripts/delta_table.py`):

| band | w = ln(U/L) | f=0.05 | 0.10 | 0.25 | 0.50 | 0.75 | 0.90 | 0.95 | max (f) |
|---|---|---|---|---|---|---|---|---|---|
| 3500/3850 | 0.095 | +0.23c | +0.44c | +0.91c | +1.19c | +0.88c | +0.42c | +0.22c | +1.19c (0.49) |
| 40/45 | 0.118 | +0.29c | +0.55c | +1.13c | +1.47c | +1.08c | +0.51c | +0.27c | +1.47c (0.49) |
| 100/110 | 0.095 | +0.23c | +0.44c | +0.91c | +1.19c | +0.88c | +0.42c | +0.22c | +1.19c (0.49) |
| 100/150 | 0.406 | +1.09c | +2.03c | +4.05c | +5.03c | +3.54c | +1.64c | +0.85c | +5.06c (0.47) |

(f = (S-L)/(U-L); the change in P(upper first) is the negative of these.) The vol input does not matter for these rows: with a one-year deadline the
deadline term is about 1e-10, so lo = hi in `model()` and the +-25% vol bracket (`vol_unc`) adds **zero** model-risk margin on races. The
12-20 to 12-21 frames priced at the 0.12 vol floor give the same race value as any other vol.

### Independent Monte Carlo (GBM, zero price drift, 400,000 paths each, seed 20261225)

Command: `P5M1_OUT=<dir> python3 -I .../scripts/mc.py`. Exact log-normal steps with sigma*sqrt(dt) = w/40 and a Brownian-bridge barrier-crossing
correction per step (a fair coin if both barriers cross in one step, which is vanishingly rare). Outcome = lower barrier first AND before the deadline.
Re-run, identical to 5 decimals. SE = sqrt(p(1-p)/N).

| case | T (y) | vol | parent | mutant | (U-S)/(U-L) | MC | SE | mutant z | parent z |
|---|---|---|---|---|---|---|---|---|---|
| R1 gold 12-24 06:33Z (the live fill row, S 3656.5) | 1.019 | 0.2011 | 0.54104 | 0.55286 | 0.55286 | 0.55311 | 0.00079 | -0.3 | -15.3 |
| R2 silver, median-S frame (S 41.494, 40V45) | 1.023 | 0.4008 | 0.68867 | 0.70120 | 0.70120 | 0.70103 | 0.00072 | +0.2 | -17.1 |
| R3 gold, max-S frame (S 3684.9) | 1.028 | 0.1282 | 0.45980 | 0.47165 | 0.47171 | 0.47276 | 0.00079 | -1.4 | -16.4 |
| S1 gold band, 30-day deadline (synthetic, deadline matters) | 0.082 | 0.20 | 0.43502 | 0.44456 | 0.55286 | 0.44413 | 0.00079 | +0.5 | -11.6 |
| S2 gold band, 10-day deadline | 0.027 | 0.20 | 0.18621 | 0.19031 | 0.55286 | 0.19066 | 0.00062 | -0.6 | -7.2 |
| S3 silver band, 21-day deadline, vol 0.40 | 0.057 | 0.40 | 0.46117 | 0.47518 | 0.50000 | 0.47454 | 0.00079 | +0.8 | -16.9 |

The mutant is inside 1.5 SE on all six; the parent is 7 to 17 SE low on all six. Not modelled in the MC or the formula: the
one-minute-close monitoring of the Pyth feed (discrete monitoring pushes each barrier out by about 0.58*vol*sqrt(1 min), about $0.6 on gold, roughly 0.1c of probability), and the GC-hours-only
rule (a barrier can only be crossed while COMEX is open, which slows the race in calendar time and does not change the order of the barriers).

### Caveat the trader should weigh: "zero price drift" is an assumption, and it is the whole 1.2c

The parent's driftless-log value is the same as a price drift of +vol^2/2 per year (about +2.0%/yr at vol 0.2011). The sensitivity at the live gold row
(`delta_table.py`, S 3656.5, T 1.019 y): P(YES = lower first) = 0.5645 at -2%/yr price drift, **0.5529 at 0% (the mutant)**, 0.5470 at +1%,
0.5412 at +2% (= the parent), 0.5295 at +4%. Each +1%/yr of price drift moves P(lower first) by about -0.6c. Spot gold has a cost-of-carry
tilt, so a true price drift above zero is plausible and would take back some or all of the 1.2c; I did not measure it and cannot from this sample
(6 days of frames; the standard error of an annualised drift estimate is about vol/sqrt(years) = 0.2/sqrt(0.016), roughly 160%/yr, my arithmetic, not a script). The mutant is the zero-drift
model the trader asked for; it is not proven to be closer to the settlement feed than the parent.

## 3. Edge: with and without the change (all 240 frames, code's own definitions)

Net edge = lo - cost (YES) or (1 - hi) - cost (NO), cost = ask + fee per contract (`ctx.cost_per`), price window 0.03 to 0.97, NO only when the YES bid <= 0.70 and
the YES spread <= 0.15 (as `on_tick`). `scripts/analyse.py`.

| series | model | best net edge (frame) | frames >= 6c net | frames >= 7.5c | frames > 0 |
|---|---|---|---|---|---|
| GOLDHIT | parent | +7.31c (12-24 09:06Z, S 3660.2) | 2 / 240 (0.83%) | 0 | 30 |
| GOLDHIT | **mutant** | **+6.12c** (12-24 09:06Z, S 3660.2) | **1 / 240 (0.42%)** | 0 | 24 |
| SILVERHIT | parent | -1.97c (12-21 00:01Z) | 0 | 0 | 0 |
| SILVERHIT | **mutant** | -2.33c (12-22 13:40Z) | 0 | 0 | 0 |

The only frame that clears 6c under the mutant clears it by 0.12c. No YES-side edge exists on any frame; every positive edge is the NO on the gold race.

## 4. Replay of the live gold order under the mutant

Ledger (re-read in `data/fills`): P5-02, 2026-12-24 06:33:47Z, NO buy 10 @ 0.38, fee 0.17, fair 0.541, edge 0.079 gross / tag 0.062 net, taker.
Frame at 06:33Z: S 3656.5, vol 0.2011, YES 0.62/0.63, NO 0.37/0.38, NO ask size 20 (so 10 filled at 50% of the level; 75 requested).

| | parent | mutant |
|---|---|---|
| P(YES = $3,500 first) | 0.5410 | 0.5529 |
| NO fair | 0.4590 | 0.4471 |
| NO cost per lot (0.38 + fee) | 0.3965 | 0.3965 |
| net edge | +6.25c | **+5.06c** |
| order at `min_edge` 0.06? | yes (it happened) | **no** |
| at the trader's live `min_edge` 0.075? | no | no |

Under the mutant the same trade would have been placed 2.5 h later: 12-24 09:06Z, S 3660.2, NO ask 0.38 (YES 0.62/0.75, NO bid 0.25), NO fair 0.4577, net edge 6.12c, 10 lots (NO ask size 20), the same price and fee, so the same -$0.77 at the final marks. The backtest below shows exactly this one fill.
Exit levels for a NO held at 0.38 (fair < bid - 0.01 or fair < avg - 0.15): the parent exits at gold about 3,605 (bid 0.32) to 3,622 (bid 0.37) and stops at 3,577.6;
the mutant at about 3,608.5 to 3,626.0 and 3,580.5. Marked at the fair of 3,640 the position is worth 0.4115 under the parent and 0.4000 under the mutant, against 0.38 paid.

## 5. Gate and backtests (exact commands, all run by me)

Gate, first run: `python3 scripts/admit.py strategies/p5_path/p5_touch_race_m1.py --parent P5-02` -> **SHIP** (0.958 similar to the parent, exempt as the declared
parent; the usual warning "never traded in three synthetic worlds"). 0 REWORKs. Record: `research/gate/p5_touch_race_m1.json`.

Backtest: `python3 scripts/backtest.py strategies/p5_path/p5_touch_race_m1.py` (all modes) and `--mode snaps` for the parent and variants. Variants tried: 3 (all recorded).
Each run overwrites `research/backtests/<stem>.json`; I kept the mutant's default-run file and restored the parent's tracked file with `git checkout`.

| run | snaps result (240 frames; second half = out of sample) | fill |
|---|---|---|
| mutant, defaults (min_edge 0.06) | pnl -$0.77, 1 fill, fees $0.17, edge@fill 7.77c gross, Sharpe -3.3; in-sample half 0 fills; out-of-sample half pnl -$0.77, 1 fill | 12-24 09:06Z (inferred from the edge table: edge@fill = 0.4577 - 0.38) |
| parent, defaults | pnl -$0.77, 1 fill, edge@fill 7.9c, Sharpe -3.61; out-of-sample half pnl -$0.77, 1 fill | 12-24 06:33Z (matches the ledger) |
| parent, min_edge 0.075 (the trader's live setting) | 0 fills, pnl 0 | none |
| variant 1: mutant, min_edge 0.075 | 0 fills, pnl 0 | none |
| variant 2: mutant, min_edge 0.05 | pnl -$0.77, 1 fill, edge@fill 6.71c gross | 06:33Z (inferred: 0.4471 - 0.38) |
| variant 3: mutant, min_edge 0.04 | pnl -$0.77, 1 fill, edge@fill 6.71c gross | 06:33Z, same fill |

Other modes for the mutant at defaults: sim #0 and #1 480 steps each, 0 fills (plumbing only; no touch markets in the synthetic world); **candles** 715 steps,
0 fills, uninformative (candles mode feeds perps only, no event ladders, so a race bot cannot trade in it). Judged on the snaps half: n = 1 fill, one position, one
settlement cluster, an unsettled mark at the bid; Sharpe and P&L from one trade mean nothing and no test of the NO edge is possible until the race settles. Variants 2 and 3 only
lower the bar; they do not add fills because the first fill holds the only gold race market (the bot skips a market it holds).

## 6. What this does not fix (follow-ups, none done here)

1. `parse_when` reads `segs[1]` (the series name); all KXWHEN* rungs parse to None. Fix is `segs[-1]` (event id `K:KXWHEN...-<strike>`), shipped only with M1-style hourly-candle vol and `min_bars` >= 100 and a replay (the trader's replay shows the bare fix repeats P5-01's floor-vol NO buys). Second change, separate mutant.
2. Request 4: `model()` returns None inside `band_buf` of the losing barrier, so a lost race cannot be exited. Unchanged.
3. Request 3 (perp 24/7 tape vs GC-hours-only Pyth closes): not done here.
4. The race's `vol_unc` margin is zero (lo = hi) for year-long deadlines, so the "model-risk" margin the thesis promises does not exist for races; the only protection is `min_edge`. A drift band (price drift -2% to +4%/yr moves P(lower first) from 0.5645 to 0.5295 at the live row, i.e. +1.2c to -2.3c around the mutant) would be the honest margin: a third change, not made.
5. Two race markets exist in the ledger (one gold, one silver); any edge claim rests on those and on one settlement cluster (2027-12-30 deadline for both, though the band exit is expected in weeks).

## 7. Pre-registered "Wrong if ..." (registered 2026-12-25; checked on 2027-01-31 23:59Z)

Wrong if, on 2027-01-31, replaying every frame recorded from 2026-12-19 through that date with `replay_rows.py` and `analyse.py`:
(a) fewer than 1.0% of frames show a net edge >= 6c on any race row (2026-12-25 baseline: gold 0.42%, silver 0%), meaning the mutant prices nothing the market pays for; or
(b) any seated copy has >= 3 fills and the mean of (NO bid one hour later - fill price) is <= 0; or
(c) a race in this series has settled and the mutant's last-frame P(YES) put the realised side below 0.30 (one settlement is a data point, not a test, and cannot confirm the model); or
(d) the Monte Carlo cross-check `mc.py` run on any later frame deviates from `race()` by more than 3 SE at 200k+ paths (code defect).
If (a) or (b) fires, the mutant is dropped as "bias fix with no tradable edge". The zero-drift premise cannot be tested on a six-week sample, so it is
not part of the test: it is a stated assumption (section 2).

## 8. Honest verdict

- Proved by code and a 400k-path Monte Carlo: the parent's race value is low by +0.8c to +1.5c at every priced gold and silver row (up to w/8 of probability mid-band); the mutant matches the zero-price-drift GBM, including with short deadlines.
- Not proved: that zero price drift is the right premise for the Pyth gold index (+2%/yr of drift would erase the whole bias), or any edge. After the change the best net edge is 6.12c at one frame of 240 (margin 0.12c), 0 silver frames, 24 gold frames with a positive net edge (30 before).
- Seating consequence: with this mutant the trader could return `min_edge` to 0.06 and would still have a single fill at the edge of the hurdle; at 0.075 neither model trades. The change makes the formula consistent with the stated premise; it does not make P5-02 a source of alpha.

## Files

- `strategies/p5_path/p5_touch_race_m1.py`, `research/gate/p5_touch_race_m1.json`, `research/backtests/p5_touch_race_m1.json` (default run)
- `research/notes/p5-touch-race-m1-martingale-2026-12-25.md` (this), `...-rows.csv` (292 priced rows), `...-scripts/` (`check_math.py`, `replay_rows.py`, `analyse.py`, `mc.py`, `delta_table.py`, `rows_csv.py`; set `P5M1_OUT` to a writable directory)

## Not verified / not re-run

Not re-run: the live ledger P&L and the 12-24 22:40Z desk-book narrative beyond the fill line in `data/fills`; the perps funding or basis views; the KXWHEN branch. Not measured: spot carry/drift of the Pyth index; the candles mode cannot test event ladders.

**NOT READY**: the formula fix is correct under its stated zero-drift premise and gated SHIP, but it leaves 1 of 240 frames at the 6c hurdle by a 0.12c margin, rests on an untested drift assumption, and P5-02's other branch is still dead, so there is no measured edge to seat.
