# p5_aaa_path (BARRIER-503) snaps re-run after the NO-side-size fix, 2026-12-25

Author: quant P5 (subagent of the PM's bell, claim-free read-only run). Nothing under data/, engine/, fund/, config/, scripts/, tests/, pods/ was touched; nothing seated; no mutant written (section 5). Kalshi connector not used: every number below comes from the synced ledger (`bash scripts/sync_data.sh`, tick 240, 2026-12-25 02:18Z) and code I ran.

**Verdict: INSUFFICIENT DATA, with no measured edge.** The re-run is no longer a harness artefact (6 fills, +$0.70 mark-to-bid), but that result rests on 2 independent settlement events (gas yearly MIN 3.20, diesel MINY 4.90) on one settlement date (2026-12-31), none settled. All 4 buy fills book an edge under 2x the held-out interpolation error of the ladder they were priced from. By the desk's rule that is model error until a settled sample says otherwise. **NOT READY** to seat.

## 1. Commands (all run by me, from /home/claude/kalshi-capital)

```
bash scripts/sync_data.sh
python3 scripts/backtest.py strategies/p5_path/p5_aaa_path.py                  # all modes; snaps default --days 14 covers every frame (5.1 days)
python3 scripts/backtest.py strategies/p5_path/p5_aaa_path.py --mode snaps --days 30 --split 0.5   # same snaps numbers
# per-fill, LOO and funnel analysis (copies of my scratch scripts, parametrised by P5_SCRATCH):
export P5_SCRATCH=<scratch dir>; D=research/notes/p5-aaa-path-snaps-rerun-2026-12-25-scripts
python3 $D/harness.py strategies/p5_path/p5_aaa_path.py - $P5_SCRATCH/base.pkl   # same loop as backtest.py _run, keeps fills, per-frame rows, orders
python3 $D/analyze.py $P5_SCRATCH/base.pkl    # fill table, FIFO round trips, P&L by half/series/side
python3 $D/loo.py                             # leave-one-out of the terminal ladder per frame
python3 $D/loo2.py $P5_SCRATCH/base.pkl       # LOO vs booked edge per fill
python3 $D/funnel.py $P5_SCRATCH/base.pkl research/notes/p5-aaa-path-snaps-rerun-2026-12-25-funnel.csv
python3 $D/extras.py $P5_SCRATCH/base.pkl
```
`harness.py` reproduces the backtester's 6 fills, $0.22 fees and +$0.70 exactly. The funnel CSV (240 rows, one per frame) is `research/notes/p5-aaa-path-snaps-rerun-2026-12-25-funnel.csv`. `scripts/backtest.py` rewrote `research/backtests/p5_aaa_path.json` (all modes, new snaps numbers).

Data: 240 frames, 2026-12-19 23:36Z to 2026-12-25 01:58Z. Split at 12-22 12:47Z (first half = in-sample, 120 frames, second = out-of-sample, 120 frames). Candles mode: applies to perps strategies only; this bot trades no perps, so 715 steps and 0 fills (re-run, nothing to judge). sim#0/#1: 0 fills (no path markets; plumbing only). Parameters: defaults. No variants run (no mutant).

## 2. Fills, fees, round trips, edge, realised (snaps mode, default params)

Backtester summary (equity curve, marks to the bid): all +$0.70 (fills 6, fees $0.22, edge at fill 0.1012); in-sample +$0.09 (2 fills, fees $0.06, edge 0.0972); out-of-sample +$0.61 (4 fills, fees $0.16, edge 0.1040). Sharpe values are not meaningful on 5 days. "Fills" counts buys and sells: 4 buys, 2 sells (the exits). Orders: 107 (4 taker buys, all filled; 101 post-only quotes, 0 filled; 2 sells). The quotes cannot fill in a replay without prints, so maker behaviour is untested.

Every buy fill (qty-weighted booked edge is 0.1012). "Booked" = engine edge at fill against the bot's mid fair; "tag" = the bot's own conservative edge (bracket end, net of fee). Markouts are the bid of the token held, minus the fill price, gross of fees. Nothing has settled (`data/meta/settled.json` has no AAA or diesel path market).

| fill (UTC) | half | series | side | rung | qty | px | fee | booked | tag | bid +30m | bid +3h | bid +24h | exit or final bid | gross/contract |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-20 09:47 | in | gas | NO | MIN 3.20 | 3 | 0.88 | 0.03 | 0.097 | 0.066 | 0.83 | 0.83 | 0.91 | final 0.98 | +0.10 |
| 12-22 00:52 | in | diesel | NO | MINY 4.90 | 2 | 0.27 | 0.03 | 0.098 | 0.055 | 0.21 | 0.20 | 0.24 | exit 0.39 (12-23 13:11) | +0.12 |
| 12-23 13:41 | out | diesel | YES | MINY 4.90 | 3 | 0.61 | 0.05 | 0.104 | 0.067 | 0.62 | 0.79 | 0.91 | exit 0.79 (12-23 15:12) | +0.18 |
| 12-24 07:34 | out | diesel | NO | MINY 4.90 | 4 | 0.10 | 0.03 | 0.104 | 0.080 | 0.08 | 0.07 | 0.06 (clipped to the last frame) | final 0.06 | -0.04 |

By entry half, series and side (FIFO lots; open lots marked at the last frame's bid; fees = entry fee, plus exit fee where sold). Cells not listed had 0 fills.

| entry half | series | side | buy fills | contracts | round trips closed | fees | gross edge at fill | realised gross/contract | net P&L |
|---|---|---|---|---|---|---|---|---|---|
| in | gas | NO | 1 | 3 | 0 | 0.03 | 0.097 | +0.10 (mark) | +0.27 |
| in | diesel | NO | 1 | 2 | 1 | 0.07 | 0.098 | +0.12 | +0.17 |
| out | diesel | YES | 1 | 3 | 1 | 0.09 | 0.104 | +0.18 | +0.45 |
| out | diesel | NO | 1 | 4 | 0 | 0.03 | 0.104 | -0.04 (mark) | -0.19 |
| all | gas | all | 1 | 3 | 0 | 0.03 | 0.097 | | +0.27 |
| all | diesel | all | 3 | 9 | 2 | 0.19 | 0.102 | | +0.43 |
| all | all | YES | 1 | 3 | 1 | 0.09 | | | +0.45 |
| all | all | NO | 3 | 9 | 1 | 0.13 | | | +0.25 |
| all | all | all | 4 | 12 | 2 | 0.22 | 0.101 | +0.077 (qty-wtd) | +0.70 |

Attribution note: the backtester halves (+0.09 / +0.61) are equity-curve marks by time; the table above attributes each lot to its entry half (+0.44 in, +0.26 out). Both sum to +0.70. vs settlement: none, no path market has settled (earliest, 2026-12-31). Realised gross per contract 0.077 vs booked 0.101: the engine's booked edge overstated what was captured by about a quarter, on a sample where two of four legs are still marks.

Watch-outs the numbers hide:
- Mark-to-bid immediately after the fill is the spread: gas NO -5c, diesel NO -6c at +30m. The gas fill only turned positive as time passed (market decay of a far-barrier YES, 0.17 ask at fill, 0.02 at the end).
- The 12-24 07:34Z diesel NO (the only losing leg) was priced with `fresh = False`: the next-day ladder is not listed 05:00-12:59Z, so the bot used its carried-forward level S = 4.9875, N = 7 (bracket P(YES) 0.778-0.814 vs market 0.90-0.91); the level then printed 4.9675 and the rung traded 0.92-0.94 YES with the model converging to 0.91-0.94. Of 913 tradeable row-frames, 236 (26%) used a carried level (gas 139, diesel 97) and 16 of the 60 rows that cleared min_edge were on a carried level (all diesel).
- Fills are 2-4 lots ($0.27-$2.64 of risk each); the three diesel fills are the same rung of the same market (one settlement event, not three).

## 3. Held-out error of the terminal ladder vs the booked edges

Method (`loo.py`): on every frame, for each underlying, take the Dec-31 terminal ladder exactly as the bot builds it (`terminal()`: two-sided, spread <= 0.03, mid in [0.01, 0.99]; diesel merges MON and YE), build its bid and ask probit curves (`curve()`), drop each interior anchor in turn, interpolate probit-linear from its two neighbours (the bot's `z_of`) and score |CDF held-out - CDF actual|. End anchors cannot be scored (LESSONS asks by position; I report interior only, which flatters the fit). "series" = pooled over all frames, bid+ask curves.

| series | frames with a scorable anchor | anchor scorings | mean abs error | median | p90 | first half | second half | mid-price variant (raw rungs) |
|---|---|---|---|---|---|---|---|---|
| gas (KXAAAGASM) | 197 of 240 | 980 | 6.5c | 5.4c | 14.4c | 6.4c | 6.5c | 5.6c (n 676) |
| diesel (MON + YE) | 240 of 240 | 1,203 | 15.3c | 13.8c | 29.2c | 13.7c | 17.2c | 8.2c, median 3.3c (n 1,261) |

Gas matches the audit's 6.0c. Diesel is 15.3c on the bot's curves, not the audit's 20.8c (different sample and definition; I did not reproduce 20.8c), but it is nearly 4x the 4c threshold and gets worse through the sample (daily mean 12.3c on 12-20 to 19.1c on 12-24, 4-5 rungs by 12-25). Gas error is 1.8c to 11c by day with the ladder down to 3.5-4.0 rungs on 12-23/24.

Booked edge against that error (4 buy fills):

| fill | booked | tag | series LOO | booked / LOO | tag / LOO | LOO of that frame | rungs scored near the strike |
|---|---|---|---|---|---|---|---|
| gas NO MIN 3.20 | 9.7c | 6.6c | 6.5c | 1.50 | 1.02 | 5.1c | 6.8c |
| diesel NO T4.90 (12-22) | 9.8c | 5.5c | 15.3c | 0.64 | 0.36 | 14.7c | 10.7c |
| diesel YES T4.90 | 10.4c | 6.7c | 15.3c | 0.68 | 0.44 | 17.3c | 12.4c |
| diesel NO T4.90 (12-24) | 10.4c | 8.0c | 15.3c | 0.68 | 0.52 | 13.8c | 13.8c |

**Fraction of fills with booked edge under 2x the held-out error: 4 of 4 (100%)**, by the series error or the frame's own error, booked or tag edge. 0 of 4 are above 2x (so none trips the "edge more than 2x the held-out error is a bug" flag either): the edges are inside the interpolation noise, which is the point. Across every row that cleared min_edge (60 row-frames, only 2 distinct markets, gas MIN 3.20 and diesel MINY 4.90): 60 of 60 are under 2x (largest edge / LOO: gas 1.16, diesel 0.91).

## 4. Funnel (every frame, `funnel.py`; counters are row-frames, a market seen in one frame)

| stage | first half (120 frames) | second half (120) | all 240 |
|---|---|---|---|
| path rows seen | 2,885 | 2,706 | 5,591 (gas 4,309; diesel 1,282) |
| blocked `few_anchors` | 20 | 769 | 789 (gas 783; diesel 6) |
| blocked `anchor_gap` (other pre-pricing) | 747 | 64 | 811 |
| priced (bridge bracket computed) | 2,118 | 1,873 | 3,991 |
| of which blocked after pricing (`one_sided_or_wide` 2,164, `outside_anchors` 914; `state_conflict`, `no_quote` 0) | 1,504 | 1,574 | 3,078 |
| tradeable (priced and passing market filters) | 614 | 299 | 913 |
| clearing min_edge 0.04 or bound_edge 0.03 | 27 | 33 | 60 |
| + price band and ask size >= 5 gates | 21 | 24 | 45 |
| taker orders (all filled) | 2 | 2 | 4 |
| resting quotes / exits | 88 / 0 | 13 / 2 | 101 / 2 |

Gas `few_anchors` was in 43 frames (12-21 22:49Z; 12-23 16:14-16:45Z; 12-23 19:49Z to 12-24 15:44Z). The audit's "gas blocked since 12-23 19:18Z" is no longer true at the end of the data: rungs re-listed and 186 of 240 frames have a tradeable gas row to 12-25 01:58Z. But no gas row cleared min_edge after 12-21: all 19 gas clearing row-frames are on one rung (MIN 3.20), in the first half.

Events, not rungs or lots:

| stage | distinct markets | distinct (underlying, UTC day) events | distinct settlement dates | settled |
|---|---|---|---|---|
| priced | 45 | 14 | 1 (2026-12-31) | 0 |
| tradeable | 8 | 14 | 1 | 0 |
| cleared min_edge | 2 | 5 (gas 12-20, 12-21; diesel 12-22, 12-23, 12-24) | 1 | 0 |
| taker orders / fills | 3 tokens on 2 markets | 4 (gas 12-20; diesel 12-22, 12-23, 12-24) | 1 | 0 |

Independent outcomes behind the +$0.70: 2 (gas yearly MIN 3.20 and diesel yearly MINY 4.90, both resolving by Dec 31). The three diesel fills are one rung.

## 5. Mutant: none written

Rule: write a diesel-less mutant only if diesel is the loser and gas carries a positive net result. The data do not show that: diesel net is +$0.43 (two closed round trips +$0.17 and +$0.45, one open leg -$0.19), gas +$0.27 on one 3-lot mark. Diesel is not the loser, and gas's positive result is one in-sample fill with no gas edge out-of-sample. Dropping diesel would remove the only profits that were realised. No `p5_aaa_path_m1.py`, no variants run. The better-supported single change, for a later quant (not built, n = 1 losing fill): stand aside when the level is carried forward (`fresh = False`). It is a hypothesis from one fill, not a measurement.

## 6. Verdict and pre-registered wrong-if (registered 2026-12-25)

**INSUFFICIENT DATA; no measured edge. NOT READY.**

- The +$0.70 is mark-to-bid on 12 contracts over 2 independent events, 0 settled; realised gross (+0.077/contract) is below booked (+0.101).
- All booked edges (~10c) are inside the held-out error of the ladders they came from (gas 6.5c, diesel 15.3c); by the desk's rule that is model error until settlement says otherwise.
- The old "no measured edge" conclusion is partly a harness artefact, but the corrected harness does not turn it into edge: it turns it into "too few independent events".

**Wrong if (the claim "this bot has edge" is wrong if, on a re-run on or after 2027-01-02 over all frames with the Dec 31 results revealed):** (a) net P&L by settlement of the entries above, after fees, is <= 0 (open legs: gas NO 3 @0.88, diesel NO 4 @0.10); or (b) fewer than 10 settled independent path events (distinct market x settlement date) exist by 2027-01-31, in which case the verdict stays INSUFFICIENT DATA and nothing is seated; or (c) any new fill books an edge above 2x its held-out error (treated as a bug) or any fill is priced on a carried-forward level that has since moved more than 1c. A positive (a) alone would be 2 events and proves nothing.

## What I did not verify
- No settlement outcome exists; nothing here is realised at settlement.
- The audit's 20.8c diesel LOO (I got 15.3c on the bot's curves, 8.2c on mid) and its other subagent counts are not reproduced; my 6-fill count equals the audit's.
- Resting quotes (101, 0 filled) cannot be tested in a snaps replay (no trade prints).
- No live book was read (the Kalshi connector was not used), so current liquidity and the Dec 31 settlement rules were not re-checked.
- `fresh` (level freshness) and the 2x test on the 60 clearing rows are in `extras.py`; interior anchors only, end rungs unscored.
