# Gold ladder level vs perp ref: rung-fit basis per close and horizon, sign stability, abstain-rule test (2026-12-24)

Desk P6 quant research, desk trader's request 1. Read-only: only new files `research/notes/code/p6_rung_fit_basis.py` and this note; nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/` touched; no Kalshi account/order tool called; nothing committed. The script reuses helpers from `research/notes/code/p6_gold_settlement_basis.py`.

**Rerun** (repo root, numpy + scipy, ~6 s, deterministic: two runs byte-identical):
```
bash scripts/sync_data.sh
python3 research/notes/code/p6_rung_fit_basis.py --extra-result K:KXGOLDD-26DEC2117-T3628=0 \
  --extra-result K:KXGOLDD-26DEC2217-T3590=1 --extra-result K:KXGOLDD-26DEC2217-T3600=0 \
  --extra-result K:KXGOLDD-26DEC2317-T3619=1 --extra-result K:KXGOLDD-26DEC2317-T3629=0     # the figures below (appendix)
python3 research/notes/code/p6_rung_fit_basis.py                                              # ledger-only settlement
```
Data snapshot used: 217 frames, 12-19 23:36Z to 12-24 14:12Z (the last frame is the "now" cut: no later frame exists); hourly candles to 12-24 00:00Z; perp_bars to 14:00Z.

## Verdict

1. **L* - ref: not stable in sign.** Per-close median (A5, >= 5 rungs) +0.93 (12-21), +0.28 (12-22), -0.67 (12-23), -0.11 (12-24 partial); pooled complete closes median +0.29, sd $1.14, 6 of 9 frames positive (R3: +0.32, sd 1.02, 9/14). Every-frame view: per-close sd $0.9-3.2; the offsets the bot traded (+6.3 RT1, -1.9 RT2) are inside that spread.
2. **L* - mid is stable negative (median -0.49, 1 of 9 positive) only because mid sits $1.0-2.0 above ref** (mid-ref in the frame table); it is the perp premium, not a ladder-vs-index basis.
3. **Abstain rule removes 100% of the bot's 5c entries (2 of 2) at both $2 and $1** on the every-frame set; on the pre-registered 6/3/2/1/0.5 h grid there were **0 entries** to remove (so the grid fraction is undefined). With 1c entry-definition slack (4 entries): $2 removes 75% (A5) / 50% (R3), $1 removes 100%.
4. **n = 3 complete closes (+1 partial), 2 settled entries in 1 close at >= 5c (4 in 2 closes at >= 4c): everything is UNPROVEN (n < 10 closes).** Removed entries paid +0.028 $/ct mean net (n = 2: +0.543 and -0.487); the $2-kept one (4c-slack set) paid +0.523.
5. **Settlement bound cannot arbitrate ref vs mid:** S* in (3618, 3628], (3590, 3600], (3619, 3629]; ref inside all three at the last pre-close frame (7-13 min stale), mid inside two (12-22 mid 0.80 above 3600). The $10 interval is wider than the basis.
6. Settlement results for 12-22 and 12-23 are NOT in the ledger (`settled.json` still holds only the two 12-21 rungs); they come from the public Kalshi `get_market` tool, flagged EXTERNAL.

## 1. Method (fixed before the outcomes were joined)

Full definitions are in the script header. In short: frame = nearest 30-min snapshot to close - h (h = 6, 3, 2, 1, 0.5; within +-15 min; missing: 12-21 1h, and 12-24 3h/2h/1h/0.5h which are in the future). Vol = the bot's `vol_est` replicated on candle closes (end-labelled, no candle later than the frame), floor 0.12, blend 0.5 with 0.15; at the last frame the replica gives 0.193 and ref 3637.8, **equal to the bot's own logged `gold 3637.8 vol 0.193`** (P6-03 account notes). Fit: zero-drift lognormal on mid prices of two-sided rungs within 3 sd of ref: **A5** = all such rungs (>= 5 required), **R3** = the 3 nearest (>= 3 required). Entries: the bot's taker rule (ask in [0.04, 0.96], cost = ask + ceil-fee on a 100-lot, fair_c from the +-30% vol band, edge >= 0.05, perp spread <= 12 bps, >= 0.75 h left). Abstain rule: block the frame's entries when a fit exists and |L* - ref| > T, **T = $2 (request) and T = $1 (one alternative, pre-registered)**; no fit means no block. No threshold was tuned on outcomes.

**Replication check (script section 4c):** the entry rule reproduces the bot's RT1 buy (12-22 09:02:22, T3600 N at 0.44: replica edge 0.0684) and misses RT2 (12-23 19:49:27, T3609 Y at 0.46) by 0.03c of edge (0.0497 vs 0.05; the bot's vol/timing differs slightly from the replica's). Hence the 4c-slack sensitivity (edge >= 0.04, declared before looking at outcomes). The replica also signals T3600 Y at 12-22 14:42 that has no ledger fill (sizing/caps are not modelled). Maker bids are not modelled at all.

## 2. L* by close and horizon (A5 and R3; `-` = fewer than the required rungs)

| close | h | frame | h_trd | vol | ref $ | mid $ | q | A5 L*-ref | A5 rmse c | A5 L*-mid | R3 L*-ref | R3 rmse c |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-21 | 6 | 16:08 | 5.86 | 0.197 | 3628.9 | 3629.9 | 11 | +0.29 | 1.84 | -0.76 | +0.26 | 0.83 |
| 12-21 | 3 | 19:12 | 2.79 | 0.196 | 3620.8 | 3622.2 | 7 | +0.93 | 2.23 | -0.42 | +1.10 | 2.97 |
| 12-21 | 2 | 20:14 | 1.76 | 0.196 | 3613.7 | 3615.2 | 5 | +1.01 | 4.18 | -0.49 | +0.93 | 5.22 |
| 12-21 | 0.5 | 21:16 | 0.73 | 0.196 | 3619.4 | 3621.0 | 3 | - | - | - | +1.38 | 6.87 |
| 12-22 | 6 | 16:14 | 5.75 | 0.194 | 3601.7 | 3601.6 | 11 | -0.49 | 1.63 | -0.39 | -0.41 | 0.93 |
| 12-22 | 3 | 18:48 | 3.19 | 0.195 | 3591.3 | 3592.6 | 7 | +0.28 | 1.71 | -1.02 | +0.39 | 2.21 |
| 12-22 | 2 | 19:50 | 2.17 | 0.193 | 3594.9 | 3596.0 | 6 | +1.50 | 2.43 | +0.40 | +1.56 | 3.24 |
| 12-22 | 1 | 20:51 | 1.14 | 0.193 | 3598.3 | 3599.7 | 4 | - | - | - | +0.74 | 3.53 |
| 12-22 | 0.5 | 21:22 | 0.63 | 0.193 | 3599.9 | 3601.9 | 3 | - | - | - | -0.69 | 2.64 |
| 12-23 | 6 | 16:14 | 5.75 | 0.195 | 3576.1 | 3577.7 | 10 | +1.51 | 1.32 | -0.09 | +1.40 | 1.91 |
| 12-23 | 3 | 18:48 | 3.20 | 0.193 | 3606.9 | 3608.4 | 7 | -0.67 | 2.54 | -2.17 | -0.84 | 3.49 |
| 12-23 | 2 | 19:49 | 2.18 | 0.193 | 3610.0 | 3611.2 | 5 | -1.93 | 3.11 | -3.13 | -1.97 | 3.90 |
| 12-23 | 1 | 20:50 | 1.15 | 0.192 | 3619.3 | 3621.2 | 4 | - | - | - | +0.02 | 3.27 |
| 12-23 | 0.5 | 21:21 | 0.64 | 0.192 | 3623.0 | 3624.8 | 3 | - | - | - | -0.28 | 5.64 |
| 12-24 (partial) | 6 | 12:40 | 6.07 | 0.194 | 3639.0 | 3640.6 | 11 | -0.11 | 4.24 | -1.66 | +0.70 | 2.65 |

(Full table with R3 L*-mid in the appendix.) Within 1 h of the close only 3-4 rungs are within 3 sd, so A5 exists in 10 of 15 frames and R3 in all 15. Fit rmse rises from 1.3-1.8c (A5, complete closes; 4.2c on the partial 12-24) at 6 h to 2.4-7c within 2 h, i.e. the lognormal at the bot's vol describes the ladder poorly close in.

Desk round-trip frames (off-grid, excluded from pooled stats): RT1 12-22 09:02Z, 12.96 trading h: A5 (16 rungs) L* = +6.33 above ref, R3 +5.92 (desk's 13-rung fit: +6.0). RT2 12-23 19:49Z: A5 (5 rungs) -1.93, R3 -1.97 (desk: -1.8). Latest frame 12-24 14:12Z, 4.54 h: A5 +3.17, R3 +2.75.

## 3. Sign stability (dollars)

| group | fit | n | median L*-ref | sd | positive | median L*-mid | L*-mid positive |
|---|---|---|---|---|---|---|---|
| 12-21 | A5 | 3 | +0.93 | 0.39 | 3/3 | -0.49 | 0/3 |
| 12-22 | A5 | 3 | +0.28 | 1.00 | 2/3 | -0.39 | 1/3 |
| 12-23 | A5 | 3 | -0.67 | 1.74 | 1/3 | -2.17 | 0/3 |
| 12-24 partial | A5 | 1 | -0.11 | n/a | 0/1 | -1.66 | 0/1 |
| pooled complete closes | A5 | 9 | +0.29 | 1.14 | 6/9 | -0.49 | 1/9 |
| pooled complete closes | R3 | 14 | +0.32 | 1.02 | 9/14 | -0.70 | 1/14 |
| every frame, 12-21 / 12-22 / 12-23 / 12-24p | A5 | 89 / 59 / 62 / 48 | +0.59 / +0.28 / -0.45 / -0.59 | 0.93 / 3.18 / 2.26 / 2.69 | 80% / 59% / 45% / 29% | | |
| every frame, complete closes pooled | A5 | 210 | +0.48 | 2.22 | 64% | | |

The per-close medians change sign (A5: 2 of 4 closes positive; R3: 3 of 4). Pooled fractions positive (60-67%) are over serially dependent frames of 3-4 closes; the per-close view is the honest unit. Vol sensitivity (A5, same frames): median d_ref +0.32 / +0.29 / +0.26 at vol x0.75 / x1 / x1.25, so the vol choice does not move the sign. The perp mid-ref gap at the frames is +1.05 to +2.00 (one exception: 12-22 6 h, -0.10), which is why L*-mid is negative in 8 of 9 A5 frames.

## 4. Settlement-implied bound and the close-frame level

| close | S* in (lo, hi] | source of lo / hi | ref at last pre-close frame (age) | mid | ref in? | mid in? |
|---|---|---|---|---|---|---|
| 12-21 22:00 | (3618, 3628] | ledger (3618 YES) / EXTERNAL (3628 NO) | 3618.0 (768 s) | 3619.5 | yes | yes |
| 12-22 22:00 | (3590, 3600] | EXTERNAL / EXTERNAL | 3598.6 (421 s) | 3600.8 | yes | no, 0.80 above |
| 12-23 22:00 | (3619, 3629] | EXTERNAL / EXTERNAL | 3624.0 (460 s); tape 3625.5 (100 s) | 3626.1; tape 3627.6 | yes | yes |
| 12-24 18:45 | unsettled (partial) | - | - | - | - | - |

Ledger-only (`settled.json` + `episodes/*/settlement.json`): 12-21 gives only S* > 3618 (T3608, T3618 YES); 12-22 and 12-23 have **no settled rung in the ledger**. The EXTERNAL results were read from the public Kalshi `get_market` tool on 2026-12-24 14:31Z (status finalized: T3628/21-Dec `no`, T3590/22-Dec `yes`, T3600/22-Dec `no`, T3619/23-Dec `yes`, T3629/23-Dec `no`); anyone can re-check them with `get_market`. With $10 rung spacing and a $10 interval, monotonicity fixes the outcome of every rung of the event (the script flags that inference). The bound is $10 wide and the close-frame levels are 1.7-13 minutes stale (about $1 of gold noise at 0.19 vol), so nothing here separates ref from mid, or measures a signed ref-to-settlement basis.

## 5. Abstain-rule test

How often it would fire: grid frames, A5: |L*-ref| > $2 in 0 of 10 frames with a fit (> $1: 4 of 10); R3: 0 of 15 (> $1: 5 of 15). Every frame: A5 > $2 in 66 of 258 (26%), > $1 in 133 of 258 (52%); R3 > $2 in 82 of 272 (30%), > $1 in 175 of 272 (64%).

| entry set | entries | T = $2 removes | T = $1 removes | kept at $2: settled n, mean net $/ct | removed (all T): mean net $/ct |
|---|---|---|---|---|---|
| grid frames, edge >= 0.05 (pre-registered) | **0** | n/a | n/a | n/a | n/a |
| grid frames, edge >= 0.04 | 1 (12-23 19:49 T3609 Y) | 0 of 1 | 1 of 1 | 1, +0.523 | $1: +0.523 |
| every frame, edge >= 0.05 | 2 (both 12-22) | 2 of 2 (100%) | 2 of 2 (100%) | 0 | +0.028 (n = 2) |
| every frame, edge >= 0.04 | 4 (12-22 x2, 12-23 x2) | A5 3 of 4 (75%); R3 2 of 4 (50%) | 4 of 4 (100%) | A5 1, +0.523; R3 2, +0.356 | A5 $2: +0.081 (n = 3) |

The two >= 5c entries: 12-22 09:02 T3600 N (the bot's RT1; L*-ref +6.33, settled NO, +0.543 $/ct net of fee) and 12-22 14:42 T3600 Y (L*-ref -5.04, settled NO, -0.487; no ledger fill). Both are at 13 h and 7.3 h to close, where the ladder level differs from ref by $5-6: that is why a $2 rule removes them, and it is also what the abstain rule would have vetoed. The RT2 entry (L*-ref -1.93 A5 / -1.97 R3) passes at $2 (|d| < 2) and is blocked at $1.

**n:** 3 complete closes in the ledger (12-21, 12-22, 12-23) plus 1 partial; settled entries exist in 1 close (>= 5c) or 2 closes (>= 4c); all contracts in one close share one S*. **Everything in sections 3-5 is unproven (n < 10 closes)**, and no number above supports turning the rule on or off.

## 6. What could not be verified

- Settlement results for 12-22/12-23 (and the 12-21 upper bound) are not in the ledger; they are from public `get_market` (EXTERNAL).
- The bot saw 40 KXGOLDD rungs at its last tick (`rungs 40` in its notes) while the snapshot holds 22: why is unknown, so the frame ladders may omit rungs the bot saw (the A5/R3 fits use only two-sided quoted rungs in the frames).
- The historical candle file the bot used on each past tick (refreshed daily) is not recoverable; the replica uses the current file truncated at the frame ts (and the engine's hourly-mark bars beyond the last candle for 12-24 frames). It matches the bot's logged vol at the last frame (0.193) and misses RT2's 5c threshold by 0.03c.
- 30-min frames are 1.7-13 min stale vs the bot's tick; the 24 h tape covers only 12-23 14:24Z onward, so the 12-21/12-22 close levels use frames; `perp_bars` timestamps do not line up with the tape and were not used for levels.
- Maker bids, Kelly/event caps and exits are not modelled; entries are signals, not fills.

# Appendix: full script output (EXTERNAL-results run)

# p6_rung_fit_basis output (every number below is printed by this script)

Inputs: 217 frames 12-19 23:36 to 12-24 14:12 UTC (last frame ts = the 'now' used: no later frame exists); hourly candles 715 rows, last ts 12-24 00:00 UTC; perp_bars 222 rows to 12-24 14:00 UTC; perp tape 745 rows 12-23 14:24 to 12-24 14:22 UTC. Settlement variant used for sections 4-5: **ledger + external results**.

## 0. Closes and settlement inputs

| close (UTC) | event | status |
|---|---|---|
| 2026-12-21 22:00 | K:KXGOLDD-26DEC2117 | closed |
| 2026-12-22 22:00 | K:KXGOLDD-26DEC2217 | closed |
| 2026-12-23 22:00 | K:KXGOLDD-26DEC2317 | closed |
| 2026-12-24 18:45 | K:KXGOLDD-26DEC2413 | PARTIAL (close after the last frame; unsettled) |

Settled KXGOLDD rungs known (`7`):

| market | result (1=YES) | source |
|---|---|---|
| K:KXGOLDD-26DEC2117-T3608 | 1 | ledger data/meta/settled.json (settled at 12-21 22:11:59Z) |
| K:KXGOLDD-26DEC2117-T3618 | 1 | ledger data/meta/settled.json (settled at 12-21 22:11:59Z) |
| K:KXGOLDD-26DEC2117-T3628 | 0 | EXTERNAL (not in ledger): --extra-result |
| K:KXGOLDD-26DEC2217-T3590 | 1 | EXTERNAL (not in ledger): --extra-result |
| K:KXGOLDD-26DEC2217-T3600 | 0 | EXTERNAL (not in ledger): --extra-result |
| K:KXGOLDD-26DEC2317-T3619 | 1 | EXTERNAL (not in ledger): --extra-result |
| K:KXGOLDD-26DEC2317-T3629 | 0 | EXTERNAL (not in ledger): --extra-result |

Sanity anchor (P6-03 account notes, read-only): bot's last logged line `gold 3637.8 vol 0.193 rungs 40`; this script's vol at the last frame (ts 12-24 14:12:34) = 0.193, ref 3637.8. (Logged `rungs 40` counts the bot's whole KXGOLDD view, the snapshot holds 22 KXGOLDD rungs: not comparable.)

Implementation check: vectorised fit vs the reused B.fit_level on 15 horizon-grid frames, max |L* difference| = $0.000000.

## 1. Rung-implied level L* vs perp ref / mid

Frame = nearest 30-min snapshot to close - h (+-15 min), hours to close are trading hours at the frame's own ts. `q` = number of two-sided rungs within 3 sd of ref (the A5 set; needs >= 5). A5 = fit on all q rungs; R3 = fit on the 3 nearest-to-ref of them. rmse in cents. `-` = fit not available. Missing frames (no snapshot within 15 min): 12-21 1 h, 12-24 3 h, 12-24 2 h, 12-24 1 h, 12-24 0.5 h.

| close | h | frame ts | h_trd | vol | ref $ | mid $ | mid-ref | q | A5 L* | A5 rmse c | A5 L*-ref | A5 L*-mid | R3 L* | R3 rmse c | R3 L*-ref | R3 L*-mid | entries |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-21 | 6 h | 12-21 16:08 | 5.86 | 0.197 | 3628.9 | 3629.9 | 1.05 | 11 | 3629.2 | 1.84 | +0.29 | -0.76 | 3629.2 | 0.83 | +0.26 | -0.79 | 0 |
| 12-21 | 3 h | 12-21 19:12 | 2.79 | 0.196 | 3620.8 | 3622.2 | 1.35 | 7 | 3621.7 | 2.23 | +0.93 | -0.42 | 3621.9 | 2.97 | +1.10 | -0.25 | 0 |
| 12-21 | 2 h | 12-21 20:14 | 1.76 | 0.196 | 3613.7 | 3615.2 | 1.50 | 5 | 3614.7 | 4.18 | +1.01 | -0.49 | 3614.6 | 5.22 | +0.93 | -0.57 | 0 |
| 12-21 | 0.5 h | 12-21 21:16 | 0.73 | 0.196 | 3619.4 | 3621.0 | 1.60 | 3 | - | - | - | - | 3620.8 | 6.87 | +1.38 | -0.22 | 0 |
| 12-22 | 6 h | 12-22 16:14 | 5.75 | 0.194 | 3601.7 | 3601.6 | -0.10 | 11 | 3601.2 | 1.63 | -0.49 | -0.39 | 3601.3 | 0.93 | -0.41 | -0.31 | 0 |
| 12-22 | 3 h | 12-22 18:48 | 3.19 | 0.195 | 3591.3 | 3592.6 | 1.30 | 7 | 3591.6 | 1.71 | +0.28 | -1.02 | 3591.7 | 2.21 | +0.39 | -0.91 | 0 |
| 12-22 | 2 h | 12-22 19:50 | 2.17 | 0.193 | 3594.9 | 3596.0 | 1.10 | 6 | 3596.4 | 2.43 | +1.50 | +0.40 | 3596.5 | 3.24 | +1.56 | +0.46 | 0 |
| 12-22 | 1 h | 12-22 20:51 | 1.14 | 0.193 | 3598.3 | 3599.7 | 1.35 | 4 | - | - | - | - | 3599.0 | 3.53 | +0.74 | -0.61 | 0 |
| 12-22 | 0.5 h | 12-22 21:22 | 0.63 | 0.193 | 3599.9 | 3601.9 | 2.00 | 3 | - | - | - | - | 3599.2 | 2.64 | -0.69 | -2.69 | 0 |
| 12-23 | 6 h | 12-23 16:14 | 5.75 | 0.195 | 3576.1 | 3577.7 | 1.60 | 10 | 3577.6 | 1.32 | +1.51 | -0.09 | 3577.5 | 1.91 | +1.40 | -0.20 | 0 |
| 12-23 | 3 h | 12-23 18:48 | 3.20 | 0.193 | 3606.9 | 3608.4 | 1.50 | 7 | 3606.2 | 2.54 | -0.67 | -2.17 | 3606.1 | 3.49 | -0.84 | -2.34 | 0 |
| 12-23 | 2 h | 12-23 19:49 | 2.18 | 0.193 | 3610.0 | 3611.2 | 1.20 | 5 | 3608.1 | 3.11 | -1.93 | -3.13 | 3608.0 | 3.90 | -1.97 | -3.17 | 0 |
| 12-23 | 1 h | 12-23 20:50 | 1.15 | 0.192 | 3619.3 | 3621.2 | 1.85 | 4 | - | - | - | - | 3619.3 | 3.27 | +0.02 | -1.83 | 0 |
| 12-23 | 0.5 h | 12-23 21:21 | 0.64 | 0.192 | 3623.0 | 3624.8 | 1.80 | 3 | - | - | - | - | 3622.7 | 5.64 | -0.28 | -2.08 | 0 |
| 12-24* | 6 h | 12-24 12:40 | 6.07 | 0.194 | 3639.0 | 3640.6 | 1.55 | 11 | 3638.9 | 4.24 | -0.11 | -1.66 | 3639.7 | 2.65 | +0.70 | -0.85 | 0 |

`*` = PARTIAL close (12-24 18:45Z, unsettled at the last frame).

Diagnostic rows (NOT in any pooled statistic below: off the horizon grid). RT1/RT2 are the desk's two round-trip times; the desk reported a 13-rung level +$6.0 above ref (RT1) and a 3-rung level $1.8 below ref (RT2) with its own fit; compare:

| close | h | frame ts | h_trd | vol | ref $ | mid $ | mid-ref | q | A5 L* | A5 rmse c | A5 L*-ref | A5 L*-mid | R3 L* | R3 rmse c | R3 L*-ref | R3 L*-mid | entries |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12-22 | RT1 12-22 09:02Z | 12-22 09:02 | 12.96 | 0.196 | 3597.9 | 3599.4 | 1.45 | 16 | 3604.2 | 3.80 | +6.33 | +4.88 | 3603.8 | 1.30 | +5.92 | +4.47 | 1 |
| 12-23 | RT2 12-23 19:49Z | 12-23 19:49 | 2.18 | 0.193 | 3610.0 | 3611.2 | 1.20 | 5 | 3608.1 | 3.11 | -1.93 | -3.13 | 3608.0 | 3.90 | -1.97 | -3.17 | 0 |
| 12-24* | latest frame | 12-24 14:12 | 4.54 | 0.193 | 3637.8 | 3639.4 | 1.55 | 10 | 3641.0 | 3.26 | +3.17 | +1.62 | 3640.5 | 1.86 | +2.75 | +1.20 | 0 |

## 2. Sign stability (dollars; d = L* - ref and L* - mid)

Frames within a close are serially correlated (same rungs, same settlement, minutes apart): the effective n is closer to the number of closes than to the number of frames. Pooled rows are over horizon-grid frames only. `pos` = fraction with d > 0.

**A5 (>= 5 rungs)**

| group | d | n | median $ | mean $ | sd $ | pos % | pos k/n |
|---|---|---|---|---|---|---|---|
| 12-21 | L*-ref | 3 | 0.93 | 0.74 | 0.39 | 100% | 3/3 |
| 12-21 | L*-mid | 3 | -0.49 | -0.56 | 0.18 | 0% | 0/3 |
| 12-22 | L*-ref | 3 | 0.28 | 0.43 | 1.00 | 67% | 2/3 |
| 12-22 | L*-mid | 3 | -0.39 | -0.33 | 0.71 | 33% | 1/3 |
| 12-23 | L*-ref | 3 | -0.67 | -0.36 | 1.74 | 33% | 1/3 |
| 12-23 | L*-mid | 3 | -2.17 | -1.79 | 1.55 | 0% | 0/3 |
| 12-24 PARTIAL | L*-ref | 1 | -0.11 | -0.11 | n/a | 0% | 0/1 |
| 12-24 PARTIAL | L*-mid | 1 | -1.66 | -1.66 | n/a | 0% | 0/1 |
| pooled, complete closes | L*-ref | 9 | 0.29 | 0.27 | 1.14 | 67% | 6/9 |
| pooled, complete closes | L*-mid | 9 | -0.49 | -0.89 | 1.10 | 11% | 1/9 |
| pooled, all incl. partial | L*-ref | 10 | 0.29 | 0.23 | 1.08 | 60% | 6/10 |
| pooled, all incl. partial | L*-mid | 10 | -0.62 | -0.97 | 1.06 | 10% | 1/10 |

**R3 (3 nearest rungs)**

| group | d | n | median $ | mean $ | sd $ | pos % | pos k/n |
|---|---|---|---|---|---|---|---|
| 12-21 | L*-ref | 4 | 1.02 | 0.92 | 0.48 | 100% | 4/4 |
| 12-21 | L*-mid | 4 | -0.41 | -0.46 | 0.27 | 0% | 0/4 |
| 12-22 | L*-ref | 5 | 0.39 | 0.32 | 0.91 | 60% | 3/5 |
| 12-22 | L*-mid | 5 | -0.61 | -0.81 | 1.17 | 20% | 1/5 |
| 12-23 | L*-ref | 5 | -0.28 | -0.33 | 1.23 | 40% | 2/5 |
| 12-23 | L*-mid | 5 | -2.08 | -1.92 | 1.09 | 0% | 0/5 |
| 12-24 PARTIAL | L*-ref | 1 | 0.70 | 0.70 | n/a | 100% | 1/1 |
| 12-24 PARTIAL | L*-mid | 1 | -0.85 | -0.85 | n/a | 0% | 0/1 |
| pooled, complete closes | L*-ref | 14 | 0.32 | 0.26 | 1.02 | 64% | 9/14 |
| pooled, complete closes | L*-mid | 14 | -0.70 | -1.11 | 1.10 | 7% | 1/14 |
| pooled, all incl. partial | L*-ref | 15 | 0.39 | 0.29 | 0.99 | 67% | 10/15 |
| pooled, all incl. partial | L*-mid | 15 | -0.79 | -1.09 | 1.07 | 7% | 1/15 |

**By horizon, complete closes only**

| h | d | n | median $ | mean $ | sd $ | pos % | pos k/n |
|---|---|---|---|---|---|---|---|
| 6 h | A5 L*-ref | 3 | 0.29 | 0.44 | 1.01 | 67% | 2/3 |
| 6 h | R3 L*-ref | 3 | 0.26 | 0.42 | 0.92 | 67% | 2/3 |
| 3 h | A5 L*-ref | 3 | 0.28 | 0.18 | 0.80 | 67% | 2/3 |
| 3 h | R3 L*-ref | 3 | 0.39 | 0.22 | 0.98 | 67% | 2/3 |
| 2 h | A5 L*-ref | 3 | 1.01 | 0.20 | 1.85 | 67% | 2/3 |
| 2 h | R3 L*-ref | 3 | 0.93 | 0.18 | 1.88 | 67% | 2/3 |
| 1 h | A5 L*-ref | 0 | - | - | - | - | - |
| 1 h | R3 L*-ref | 2 | 0.38 | 0.38 | 0.51 | 100% | 2/2 |
| 0.5 h | A5 L*-ref | 0 | - | - | - | - | - |
| 0.5 h | R3 L*-ref | 3 | -0.28 | 0.14 | 1.10 | 33% | 1/3 |

**Per-close median of L*-ref (closes as the unit)**

| fit | per-close medians | closes with median > 0 |
|---|---|---|
| A5 | 12-21 +0.93 (n=3); 12-22 +0.28 (n=3); 12-23 -0.67 (n=3); 12-24 -0.11 (n=1)* | 2 of 4 |
| R3 | 12-21 +1.02 (n=4); 12-22 +0.39 (n=5); 12-23 -0.28 (n=5); 12-24 +0.70 (n=1)* | 3 of 4 |

**Vol sensitivity of A5 d_ref, same frames (rung set held at the bot-vol 3 sd filter)**

| vol multiplier | n | median $ | mean $ | sd $ | pos % | pos k/n |
|---|---|---|---|---|---|---|
| x0.75 | 10 | 0.32 | 0.23 | 1.08 | 60% | 6/10 |
| x1.00 | 10 | 0.29 | 0.23 | 1.08 | 60% | 6/10 |
| x1.25 | 10 | 0.26 | 0.24 | 1.08 | 60% | 6/10 |

### 2b. Same statistic on every frame (all 282 frames with >= 0.4 trading hours to a close; the full 30-min opportunity set)

Strongly serially dependent (consecutive frames share the ladder and the settlement): use the per-close rows, not the pooled n, as the unit of evidence. Buckets are trading hours to close.

| fit | group | d | n | median $ | mean $ | sd $ | pos % | pos k/n |
|---|---|---|---|---|---|---|---|---|
| A5 | 12-21 | L*-ref | 89 | 0.59 | 0.49 | 0.93 | 80% | 71/89 |
| A5 | 12-22 | L*-ref | 59 | 0.28 | -0.56 | 3.18 | 59% | 35/59 |
| A5 | 12-23 | L*-ref | 62 | -0.45 | -0.46 | 2.26 | 45% | 28/62 |
| A5 | 12-24 PARTIAL | L*-ref | 48 | -0.59 | -1.13 | 2.69 | 29% | 14/48 |
| A5 | pooled, complete closes | L*-ref | 210 | 0.48 | -0.08 | 2.22 | 64% | 134/210 |
| A5 | pooled complete, < 1.5 h | L*-ref | 1 | -0.96 | -0.96 | n/a | 0% | 0/1 |
| A5 | pooled complete, 1.5-4 h | L*-ref | 15 | 0.10 | 0.11 | 1.08 | 60% | 9/15 |
| A5 | pooled complete, 4-8 h | L*-ref | 24 | 0.41 | -0.20 | 1.74 | 62% | 15/24 |
| A5 | pooled complete, 8 h + | L*-ref | 170 | 0.51 | -0.08 | 2.36 | 65% | 110/170 |
| R3 | 12-21 | L*-ref | 90 | 1.68 | 1.29 | 1.09 | 87% | 78/90 |
| R3 | 12-22 | L*-ref | 66 | 0.36 | -0.87 | 3.40 | 56% | 37/66 |
| R3 | 12-23 | L*-ref | 67 | -0.01 | -0.27 | 1.95 | 49% | 33/67 |
| R3 | 12-24 PARTIAL | L*-ref | 49 | -0.33 | -0.22 | 3.01 | 43% | 21/49 |
| R3 | pooled, complete closes | L*-ref | 223 | 0.86 | 0.18 | 2.43 | 66% | 148/223 |
| R3 | pooled complete, < 1.5 h | L*-ref | 6 | -0.13 | 0.03 | 0.89 | 50% | 3/6 |
| R3 | pooled complete, 1.5-4 h | L*-ref | 15 | 0.03 | 0.08 | 1.14 | 53% | 8/15 |
| R3 | pooled complete, 4-8 h | L*-ref | 24 | 0.35 | -0.17 | 1.63 | 62% | 15/24 |
| R3 | pooled complete, 8 h + | L*-ref | 178 | 1.04 | 0.24 | 2.63 | 69% | 122/178 |

## 3. Settlement-implied bound on S* and the level at the close frame

**ledger only**

| close | event | lo (highest settled-YES strike; S* > lo) | hi (lowest settled-NO strike; S* <= hi) | bound |
|---|---|---|---|---|
| 12-21 22:00 | K:KXGOLDD-26DEC2117 | 3618 | none | one-sided |
| 12-22 22:00 | K:KXGOLDD-26DEC2217 | - | - | no settled rung in this variant |
| 12-23 22:00 | K:KXGOLDD-26DEC2317 | - | - | no settled rung in this variant |
| 12-24 18:45 | K:KXGOLDD-26DEC2413 | - | - | unsettled (PARTIAL) |

**ledger + external results**

| close | event | lo (highest settled-YES strike; S* > lo) | hi (lowest settled-NO strike; S* <= hi) | bound |
|---|---|---|---|---|
| 12-21 22:00 | K:KXGOLDD-26DEC2117 | 3618 | 3628 | (lo, hi], width $10 |
| 12-22 22:00 | K:KXGOLDD-26DEC2217 | 3590 | 3600 | (lo, hi], width $10 |
| 12-23 22:00 | K:KXGOLDD-26DEC2317 | 3619 | 3629 | (lo, hi], width $10 |
| 12-24 18:45 | K:KXGOLDD-26DEC2413 | - | - | unsettled (PARTIAL) |

Level at the last frame at or before each close (frame ts, age, ref, mid) against (lo, hi] of the **ledger + external results** variant; for the close inside the 24 h tape the 2-min tape row at or before the close is shown too. `excl` = lower bound on |S* - level| when outside, signed (+ = S* above level), 0 when inside.

| close | src | row ts | age before close | ref $ | ref vs (lo,hi] | mid $ | mid vs (lo,hi] | (lo, hi] |
|---|---|---|---|---|---|---|---|---|
| 12-21 | frame | 21:47:11 | 768s | 3618.0 | inside | 3619.5 | inside | 3618.0 - 3628.0 |
| 12-22 | frame | 21:52:58 | 421s | 3598.6 | inside | 3600.8 | OUTSIDE excl -0.80 | 3590.0 - 3600.0 |
| 12-23 | frame | 21:52:19 | 460s | 3624.0 | inside | 3626.1 | inside | 3619.0 - 3629.0 |
| 12-23 | tape | 21:58:20 | 100s | 3625.5 | inside | 3627.6 | inside | 3619.0 - 3629.0 |

## 4. Abstain-rule test (entries = the bot's own 5c taker signals; see header)

### 4a. Horizon-grid frames (6, 3, 2, 1, 0.5 h; pre-registered) (entries = edge >= 0.05)

Entry signals: **0** entries in 0 frames (of 15 frames); grid-horizon counts: 6.0: 0, 3.0: 0, 2.0: 0, 1.0: 0, 0.5: 0. Entries at 0.5 h: 0 (the bot's min_hours = 0.75 forbids them). Settled outcome known (by the interval inference) for 0 of them (0 closes).

**How often the rule fires (frames in this set)**

| fit | T | frames | frames with a fit | frames |L*-ref| > T | % of frames with a fit |
|---|---|---|---|---|---|
| A5 | $2 | 15 | 10 | 0 | 0% |
| A5 | $1 | 15 | 10 | 4 | 40% |
| R3 | $2 | 15 | 15 | 0 | 0% |
| R3 | $1 | 15 | 15 | 5 | 33% |

**Entries removed and what the remainder paid** (per contract, net of the taker fee; `settled` = entries whose rung outcome is known; entries are correlated: same rung re-signalled in several frames and all rungs of a close share one S*)

| fit | T | entries | removed | % removed | entries w/o a fit (kept) | frames w/ entries blocked | kept | kept settled n | closes in kept settled | kept mean net $/ct | kept sum net $ (1 ct each) | removed settled n | removed mean net $/ct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A5 | $2 | 0 | 0 | - | 0 | 0/0 | 0 | 0 | 0 | - | - | 0 | - |
| A5 | $1 | 0 | 0 | - | 0 | 0/0 | 0 | 0 | 0 | - | - | 0 | - |
| R3 | $2 | 0 | 0 | - | 0 | 0/0 | 0 | 0 | 0 | - | - | 0 | - |
| R3 | $1 | 0 | 0 | - | 0 | 0/0 | 0 | 0 | 0 | - | - | 0 | - |

All entries, settled ones: n = 0, mean net n/a $/contract, sum 0.00.

**Every entry signal** (A5/R3 columns = L*-ref of that frame; rows sorted by close, horizon)

| close | h | frame | rung/side | ask | edge | A5 d_ref | R3 d_ref | rung settled | net $/ct |
|---|---|---|---|---|---|---|---|---|---|

Closes with any settled entry: 0 (complete closes in the ledger: 3). **n = 0 settled closes: everything in this section is UNPROVEN (n < 10 closes).**

### 4a-ii. Horizon-grid frames, entry-definition sensitivity (1c slack, see 4c) (entries = edge >= 0.04)

Entry signals: **1** entries in 1 frames (of 15 frames); grid-horizon counts: 6.0: 0, 3.0: 0, 2.0: 1, 1.0: 0, 0.5: 0. Entries at 0.5 h: 0 (the bot's min_hours = 0.75 forbids them). Settled outcome known (by the interval inference) for 1 of them (1 closes).

**How often the rule fires (frames in this set)**

| fit | T | frames | frames with a fit | frames |L*-ref| > T | % of frames with a fit |
|---|---|---|---|---|---|
| A5 | $2 | 15 | 10 | 0 | 0% |
| A5 | $1 | 15 | 10 | 4 | 40% |
| R3 | $2 | 15 | 15 | 0 | 0% |
| R3 | $1 | 15 | 15 | 5 | 33% |

**Entries removed and what the remainder paid** (per contract, net of the taker fee; `settled` = entries whose rung outcome is known; entries are correlated: same rung re-signalled in several frames and all rungs of a close share one S*)

| fit | T | entries | removed | % removed | entries w/o a fit (kept) | frames w/ entries blocked | kept | kept settled n | closes in kept settled | kept mean net $/ct | kept sum net $ (1 ct each) | removed settled n | removed mean net $/ct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A5 | $2 | 1 | 0 | 0% | 0 | 0/1 | 1 | 1 | 1 | +0.523 | 0.52 | 0 | - |
| A5 | $1 | 1 | 1 | 100% | 0 | 1/1 | 0 | 0 | 0 | - | - | 1 | +0.523 |
| R3 | $2 | 1 | 0 | 0% | 0 | 0/1 | 1 | 1 | 1 | +0.523 | 0.52 | 0 | - |
| R3 | $1 | 1 | 1 | 100% | 0 | 1/1 | 0 | 0 | 0 | - | - | 1 | +0.523 |

All entries, settled ones: n = 1, mean net +0.523 $/contract, sum 0.52.

**Every entry signal** (A5/R3 columns = L*-ref of that frame; rows sorted by close, horizon)

| close | h | frame | rung/side | ask | edge | A5 d_ref | R3 d_ref | rung settled | net $/ct |
|---|---|---|---|---|---|---|---|---|---|
| 12-23 | 2 h | 19:49 | T3609 Y | 0.46 | 0.050 | -1.93 | -1.97 | YES | +0.523 |

Closes with any settled entry: 1 (complete closes in the ledger: 3). **n = 1 settled closes: everything in this section is UNPROVEN (n < 10 closes).**

### 4b. Every frame of every close with >= 0.4 trading hours to go (the bot's full 30-min opportunity set; secondary, declared before the outcomes were joined)

282 frames over 4 closes. Frames within a close are strongly dependent.

### 4b-i. all such frames (entries = edge >= 0.05)

Entry signals: **2** entries in 2 frames (of 282 frames); grid-horizon counts: 6.0: 0, 3.0: 0, 2.0: 0, 1.0: 0, 0.5: 0. Entries at 0.5 h: 0 (the bot's min_hours = 0.75 forbids them). Settled outcome known (by the interval inference) for 2 of them (1 closes).

**How often the rule fires (frames in this set)**

| fit | T | frames | frames with a fit | frames |L*-ref| > T | % of frames with a fit |
|---|---|---|---|---|---|
| A5 | $2 | 282 | 258 | 66 | 26% |
| A5 | $1 | 282 | 258 | 133 | 52% |
| R3 | $2 | 282 | 272 | 82 | 30% |
| R3 | $1 | 282 | 272 | 175 | 64% |

**Entries removed and what the remainder paid** (per contract, net of the taker fee; `settled` = entries whose rung outcome is known; entries are correlated: same rung re-signalled in several frames and all rungs of a close share one S*)

| fit | T | entries | removed | % removed | entries w/o a fit (kept) | frames w/ entries blocked | kept | kept settled n | closes in kept settled | kept mean net $/ct | kept sum net $ (1 ct each) | removed settled n | removed mean net $/ct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A5 | $2 | 2 | 2 | 100% | 0 | 2/2 | 0 | 0 | 0 | - | - | 2 | +0.028 |
| A5 | $1 | 2 | 2 | 100% | 0 | 2/2 | 0 | 0 | 0 | - | - | 2 | +0.028 |
| R3 | $2 | 2 | 2 | 100% | 0 | 2/2 | 0 | 0 | 0 | - | - | 2 | +0.028 |
| R3 | $1 | 2 | 2 | 100% | 0 | 2/2 | 0 | 0 | 0 | - | - | 2 | +0.028 |

All entries, settled ones: n = 2, mean net +0.028 $/contract, sum 0.06.

**Every entry signal** (A5/R3 columns = L*-ref of that frame; rows sorted by close, horizon)

| close | h | frame | rung/side | ask | edge | A5 d_ref | R3 d_ref | rung settled | net $/ct |
|---|---|---|---|---|---|---|---|---|---|
| 12-22 | 13.0 h | 09:02 | T3600 N | 0.44 | 0.068 | +6.33 | +5.92 | NO | +0.543 |
| 12-22 | 7.3 h | 14:42 | T3600 Y | 0.47 | 0.057 | -5.04 | -4.68 | NO | -0.487 |

Closes with any settled entry: 1 (complete closes in the ledger: 3). **n = 1 settled closes: everything in this section is UNPROVEN (n < 10 closes).**

### 4b-ii. first signal only: each (close, rung, side) counted once, at its earliest frame (entries = edge >= 0.05)

Entry signals: **2** entries in 2 frames (of 282 frames); grid-horizon counts: 6.0: 0, 3.0: 0, 2.0: 0, 1.0: 0, 0.5: 0. Entries at 0.5 h: 0 (the bot's min_hours = 0.75 forbids them). Settled outcome known (by the interval inference) for 2 of them (1 closes).

**How often the rule fires (frames in this set)**

| fit | T | frames | frames with a fit | frames |L*-ref| > T | % of frames with a fit |
|---|---|---|---|---|---|
| A5 | $2 | 282 | 258 | 66 | 26% |
| A5 | $1 | 282 | 258 | 133 | 52% |
| R3 | $2 | 282 | 272 | 82 | 30% |
| R3 | $1 | 282 | 272 | 175 | 64% |

**Entries removed and what the remainder paid** (per contract, net of the taker fee; `settled` = entries whose rung outcome is known; entries are correlated: same rung re-signalled in several frames and all rungs of a close share one S*)

| fit | T | entries | removed | % removed | entries w/o a fit (kept) | frames w/ entries blocked | kept | kept settled n | closes in kept settled | kept mean net $/ct | kept sum net $ (1 ct each) | removed settled n | removed mean net $/ct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A5 | $2 | 2 | 2 | 100% | 0 | 2/2 | 0 | 0 | 0 | - | - | 2 | +0.028 |
| A5 | $1 | 2 | 2 | 100% | 0 | 2/2 | 0 | 0 | 0 | - | - | 2 | +0.028 |
| R3 | $2 | 2 | 2 | 100% | 0 | 2/2 | 0 | 0 | 0 | - | - | 2 | +0.028 |
| R3 | $1 | 2 | 2 | 100% | 0 | 2/2 | 0 | 0 | 0 | - | - | 2 | +0.028 |

All entries, settled ones: n = 2, mean net +0.028 $/contract, sum 0.06.

**Every entry signal** (A5/R3 columns = L*-ref of that frame; rows sorted by close, horizon)

| close | h | frame | rung/side | ask | edge | A5 d_ref | R3 d_ref | rung settled | net $/ct |
|---|---|---|---|---|---|---|---|---|---|
| 12-22 | 13.0 h | 09:02 | T3600 N | 0.44 | 0.068 | +6.33 | +5.92 | NO | +0.543 |
| 12-22 | 7.3 h | 14:42 | T3600 Y | 0.47 | 0.057 | -5.04 | -4.68 | NO | -0.487 |

Closes with any settled entry: 1 (complete closes in the ledger: 3). **n = 1 settled closes: everything in this section is UNPROVEN (n < 10 closes).**

### 4b-iii. all frames, entry-definition sensitivity (1c slack, see 4c) (entries = edge >= 0.04)

Entry signals: **4** entries in 4 frames (of 282 frames); grid-horizon counts: 6.0: 0, 3.0: 0, 2.0: 0, 1.0: 0, 0.5: 0. Entries at 0.5 h: 0 (the bot's min_hours = 0.75 forbids them). Settled outcome known (by the interval inference) for 4 of them (2 closes).

**How often the rule fires (frames in this set)**

| fit | T | frames | frames with a fit | frames |L*-ref| > T | % of frames with a fit |
|---|---|---|---|---|---|
| A5 | $2 | 282 | 258 | 66 | 26% |
| A5 | $1 | 282 | 258 | 133 | 52% |
| R3 | $2 | 282 | 272 | 82 | 30% |
| R3 | $1 | 282 | 272 | 175 | 64% |

**Entries removed and what the remainder paid** (per contract, net of the taker fee; `settled` = entries whose rung outcome is known; entries are correlated: same rung re-signalled in several frames and all rungs of a close share one S*)

| fit | T | entries | removed | % removed | entries w/o a fit (kept) | frames w/ entries blocked | kept | kept settled n | closes in kept settled | kept mean net $/ct | kept sum net $ (1 ct each) | removed settled n | removed mean net $/ct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A5 | $2 | 4 | 3 | 75% | 0 | 3/4 | 1 | 1 | 1 | +0.523 | 0.52 | 3 | +0.081 |
| A5 | $1 | 4 | 4 | 100% | 0 | 4/4 | 0 | 0 | 0 | - | - | 4 | +0.192 |
| R3 | $2 | 4 | 2 | 50% | 0 | 2/4 | 2 | 2 | 1 | +0.356 | 0.71 | 2 | +0.028 |
| R3 | $1 | 4 | 4 | 100% | 0 | 4/4 | 0 | 0 | 0 | - | - | 4 | +0.192 |

All entries, settled ones: n = 4, mean net +0.192 $/contract, sum 0.77.

**Every entry signal** (A5/R3 columns = L*-ref of that frame; rows sorted by close, horizon)

| close | h | frame | rung/side | ask | edge | A5 d_ref | R3 d_ref | rung settled | net $/ct |
|---|---|---|---|---|---|---|---|---|---|
| 12-22 | 13.0 h | 09:02 | T3600 N | 0.44 | 0.068 | +6.33 | +5.92 | NO | +0.543 |
| 12-22 | 7.3 h | 14:42 | T3600 Y | 0.47 | 0.057 | -5.04 | -4.68 | NO | -0.487 |
| 12-23 | 8.8 h | 13:11 | T3629 N | 0.80 | 0.043 | +2.39 | +1.70 | NO | +0.189 |
| 12-23 | 2.2 h | 19:49 | T3609 Y | 0.46 | 0.050 | -1.93 | -1.97 | YES | +0.523 |

Closes with any settled entry: 2 (complete closes in the ledger: 3). **n = 2 settled closes: everything in this section is UNPROVEN (n < 10 closes).**

### 4b-iv. first signal only, entry-definition sensitivity (1c slack) (entries = edge >= 0.04)

Entry signals: **4** entries in 4 frames (of 282 frames); grid-horizon counts: 6.0: 0, 3.0: 0, 2.0: 0, 1.0: 0, 0.5: 0. Entries at 0.5 h: 0 (the bot's min_hours = 0.75 forbids them). Settled outcome known (by the interval inference) for 4 of them (2 closes).

**How often the rule fires (frames in this set)**

| fit | T | frames | frames with a fit | frames |L*-ref| > T | % of frames with a fit |
|---|---|---|---|---|---|
| A5 | $2 | 282 | 258 | 66 | 26% |
| A5 | $1 | 282 | 258 | 133 | 52% |
| R3 | $2 | 282 | 272 | 82 | 30% |
| R3 | $1 | 282 | 272 | 175 | 64% |

**Entries removed and what the remainder paid** (per contract, net of the taker fee; `settled` = entries whose rung outcome is known; entries are correlated: same rung re-signalled in several frames and all rungs of a close share one S*)

| fit | T | entries | removed | % removed | entries w/o a fit (kept) | frames w/ entries blocked | kept | kept settled n | closes in kept settled | kept mean net $/ct | kept sum net $ (1 ct each) | removed settled n | removed mean net $/ct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A5 | $2 | 4 | 3 | 75% | 0 | 3/4 | 1 | 1 | 1 | +0.523 | 0.52 | 3 | +0.081 |
| A5 | $1 | 4 | 4 | 100% | 0 | 4/4 | 0 | 0 | 0 | - | - | 4 | +0.192 |
| R3 | $2 | 4 | 2 | 50% | 0 | 2/4 | 2 | 2 | 1 | +0.356 | 0.71 | 2 | +0.028 |
| R3 | $1 | 4 | 4 | 100% | 0 | 4/4 | 0 | 0 | 0 | - | - | 4 | +0.192 |

All entries, settled ones: n = 4, mean net +0.192 $/contract, sum 0.77.

**Every entry signal** (A5/R3 columns = L*-ref of that frame; rows sorted by close, horizon)

| close | h | frame | rung/side | ask | edge | A5 d_ref | R3 d_ref | rung settled | net $/ct |
|---|---|---|---|---|---|---|---|---|---|
| 12-22 | 13.0 h | 09:02 | T3600 N | 0.44 | 0.068 | +6.33 | +5.92 | NO | +0.543 |
| 12-22 | 7.3 h | 14:42 | T3600 Y | 0.47 | 0.057 | -5.04 | -4.68 | NO | -0.487 |
| 12-23 | 8.8 h | 13:11 | T3629 N | 0.80 | 0.043 | +2.39 | +1.70 | NO | +0.189 |
| 12-23 | 2.2 h | 19:49 | T3609 Y | 0.46 | 0.050 | -1.93 | -1.97 | YES | +0.523 |

Closes with any settled entry: 2 (complete closes in the ledger: 3). **n = 2 settled closes: everything in this section is UNPROVEN (n < 10 closes).**

### 4c. Replication check: does this script's entry rule reproduce the bot's own ledger buys? (data/fills, P6-03, tag 'rung cheap')

Edge here = this script's fair_c - cost on the frame whose ts is within 120 s of the fill; the ledger's own `edge` field is fair(p0) - px without the vol bump or fee, so it is larger by construction.

| fill ts | instrument | fill px | frame ts | frame ask | replica edge (fair_c - cost) |
|---|---|---|---|---|---|
| 12-22 09:02:22 | K:KXGOLDD-26DEC2217-T3600:N | 0.44 | 09:02:22 | 0.44 | 0.0684 |
| 12-23 19:49:27 | K:KXGOLDD-26DEC2317-T3609:Y | 0.46 | 19:49:27 | 0.46 | 0.0497 |

