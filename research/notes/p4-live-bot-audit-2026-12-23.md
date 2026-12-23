# P4 live-bot audit: P4-06 (gas ladder drift) and P4-05 (diesel M2), ledger through tick 174 (2026-12-23 16:26Z)

Researcher, desk P4, 2026-12-23. Audit only: **no edge is claimed.** Read-only on `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/`; nothing committed. Every number below comes from code in `research/notes/p4-live-bot-audit-2026-12-23/` (run from the repo root's synced `data/`) or from a file quoted by name. Kalshi connector use: two public `get_market` reads (W-28 >3.34 and >3.36, fetched 16:31:26Z, saved in `connector_reads_2026-12-23T1631Z.json`); no account tools.
Harness check: the replay drives the real bot code on all recorded slow-tick frames and **reproduces the live ledger exactly**: P4-06 `fn`/`efn`/`why` counters identical to `data/accounts/P4-06.json`, same 6 orders with the same qty/price/fair; P4-05 prints identical to its account memory, 0 orders. The override time (margin 0.75 to 0.93 at 12-22 11:10:13Z) is taken from `pods/P4/desk/2026-12-22.md` and the 12-22 replay; counters match at tick granularity.

## 0. Corrections to the brief (what the ledger says)
1. **The +$92.74 is not mostly unsettled marks.** It is +$116.26 from two **closed** round trips (exited by taker sells at the bid, not by settlement), minus $2.20 entry fees on the open book, minus $21.32 unrealised on the open YES legs. **But no fill has settled: all 6 fills are W-28 (`KXAAAGASW-26DEC28`)**, none on D-22, D-23 or M-31 (P4-06 does not trade M). `n_settled` 0; settled-event P&L $0.00.
2. P4-06 **does** exit: `thesis flipped` fired on 12-23 13:11:19Z (the 12-22 replay found 0 triggers before then).
3. P4-05 is **not** blocked by min_err any more: the third chained print landed in the 12-23 13:41Z tick. It is blocked by `max_gap` (and would have been on all 99 ticks even with min_err off).
4. First P4-06 fill 12-21 23:50:35Z (not 18:11Z).

## 1. P4-06: the 6 fills (`01_ledger_scenarios.txt`, `data/fills/2026-12-21..23.jsonl`)
Strike = W-28 rung (YES if AAA 12-28 print > strike). Margin live = 0.75 until 12-22 11:10Z, 0.93 after.

| # | time UTC | ticker | side | qty | px | fee | logged fair (YES) / edge | uncapped model fair (YES) | fate |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 12-21 23:50:35 | W28 >3.34 | buy NO | 295 | 0.20 | 3.31 | 0.655 / +0.145 | 0.625 (cap binds) | closed #3 |
| 2 | 12-21 23:50:35 | W28 >3.36 | buy NO | 149 | 0.40 | 2.51 | 0.455 / +0.145 | 0.376 (cap binds) | closed #4 |
| 3 | 12-23 13:11:19 | W28 >3.34 | sell NO (`thesis flipped`) | 295 | 0.44 | 5.09 | none logged | | +62.40 net |
| 4 | 12-23 13:11:19 | W28 >3.36 | sell NO (`thesis flipped`) | 149 | 0.79 | 1.74 | none logged | | +53.86 net |
| 5 | 12-23 13:41:57 | W28 >3.36 | buy YES | 14 | 0.19 | 0.16 | 0.33 / +0.14 | 0.405 (cap binds) | open |
| 6 | 12-23 13:41:57 | W28 >3.34 | buy YES | 118 | 0.56 | 2.04 | 0.705 / +0.145 | 0.803 (cap binds) | open |

- **All four logged edges (+14.0 to +14.5c) are the `fair_cap` 0.15 minus costs, not the model**: the cap binds on every buy. Uncapped model edge on the NO entries was +17.5c / +22.4c (12-22 replay), which exists only at margin 0.75.
- Closed trips: >3.34 NO 295 lots 0.20 to 0.44, gross +70.80, fees 8.40, **net +62.40**; >3.36 NO 149 lots 0.40 to 0.79, gross +58.11, fees 4.25, **net +53.86**. Sum **+$116.26 realised by exit.**
- Open YES book: cost $68.74 + $2.20 fees. Marks: ledger (tick 174) bids 0.39 / 0.10, connector 16:31Z bids **0.38 / 0.09** (asks 0.41 / 0.10; frame 16:14Z was 0.34/0.35 and 0.08/0.09, so the mark moved 5c in 17 min). Mark P&L on the open legs: -$21.32 (ledger) or -$22.64 (connector) before the $2.20 fees.
- Account: cash $1,295.32 + marks $47.42 = equity $1,342.74 = **+$92.74 (+7.42%)**; at the connector bids **+$91.42**. Account `real` $114.06 (closed net less open-leg fees); fees $14.85 (sum of fills agrees).
- Equity path (`data/equity`): low $1,204.16 at 12-22 16:25Z (-3.7% vs $1,250), high $1,373.09 at 12-23 13:01Z. A 21 h swing of $169 on one subject.
- **If W-28 settles (as-is book, +$114.06 already booked, YES legs pay $1 each if above strike, no settlement fee assumed):**

| W-28 settles at | X | P&L as-is | (counterfactual) if the NO book had been held, no flip |
|---|---|---|---|
| ladder centre (0.5 crossing, 16:14Z) | 3.3338 | **+45.32** | +319.58 |
| P4-06 model centre, margin 0.93 (live) | 3.3629 | **+177.32** | -124.42 |
| P4-06 model centre, margin 0.75 (prior) | 3.3433 | +163.32 | +24.58 |
| persistence, last print (12-23 mid 3.3575) | 3.3575 | **+163.32** | +24.58 |
| trend rule P as pre-registered 12-22 (3.295) | 3.2954 | +45.32 | +319.58 |
| rule P refreshed on the extended series (beta 0.54, n 41 overlapping pairs, one regime) | 3.3480 | +163.32 | +24.58 |
| any X <= 3.34 / 3.34 to 3.36 / > 3.36 | | +45.32 / +163.32 / +177.32 | +319.58 / +24.58 / -124.42 |

  Gas print series used: `p4-aaa-history-2026-12-22/gas_prints.csv` plus 12-22 (3.350, 3.355] and 12-23 (3.355, 3.360] (both read from `data/meta/settled.json`: D-22 rungs 3.34/3.345/3.35 paid, 3.355/3.36 did not; D-23 3.35/3.355 paid, 3.36+ did not; AAA rose +1.0c on 12-22 and +0.5c on 12-23 after falling on most days since 11-01). The as-is book cannot finish below **+$45.32** with no further orders (the closed legs are banked); the swing between outcomes is $132. Marked now, holding NO would be **+$183.73** (NO bids 0.59 / 0.90) against +$91.42 as-is: **the flip has cost $92 on marks so far** (one subject, ex post; not a verdict on the rule).

## 2. P4-06 funnel and what drives the edge (`02_replay_p406.txt`, `02b_pertick.csv`)
80 slow ticks since seating (12-21 23:50Z to 12-23 16:14Z). Live == replay:

| gate | ticks | meaning |
|---|---|---|
| `no_anchor` | **31** | all `no_open_daily`: D closes 04:59Z, next D lists about 13:00Z (about 8 h a day blank) |
| `shift_small` | **31** | anchored, but \|centre minus ladder\| below need; 12-22 13:08Z to 12-23 04:31Z, all at margin 0.93 |
| `held` | 16 | includes the 13:11Z exit tick |
| `sized_ok` (entered) | **2** | 12-21 23:50Z (NO, margin 0.75) and 12-23 13:41Z (YES, margin 0.93) |
| `margin_off`, `gap_too_big`, `no_cross`, `close_soon`, `blocked`, `edge_small`, `no_size` | 0 | `min_obs` is 3 and only 2 prints exist, so the margin-tolerance gate has never been evaluated (it switches on with the 12-24 print) |

(`min_err` is a P4-05 gate; P4-06 has none.)

Model centre vs W-28 ladder centre (`02b_summary.txt`):

| regime | n | model centre | ladder centre | shift | need |
|---|---|---|---|---|---|
| 12-21 23:50 to 12-22 04:57, margin 0.75 | 11 | 3.3319 to 3.3345 | 3.3627 to 3.3683 | **-3.65 to -2.82c** (mean -3.26) | 1.6c |
| 12-22 13:08 to 12-23 04:31, margin 0.93, NO book held | 31 | 3.3670 to 3.3722 | 3.3617 to 3.3738 | **-0.38 to +0.56c** (mean +0.11) | 2.5 to 2.6c |
| 12-23 13:11 to 16:14, margin 0.93 | 7 | 3.3629 to 3.3698 | 3.3338 to 3.3429 | **+2.56 to +3.24c** (mean +2.88) | 2.1c |

**Sign of the edge vs margin** (empty book, real code, shift = model centre minus W-28 crossing, cents / need, gate, order side), `03b_sign_flip_table.txt`:

| frame | m 0.75 | m 0.93 | m 1.00 | m 1.09 |
|---|---|---|---|---|
| entry 12-21 23:50 | -3.65 / 1.6 **trade NO** | -0.81 / 2.8 shift_small | +1.03 / 3.0 shift_small | +3.41 / 3.0 **trade YES** |
| 12-22 13:08 | -2.45 / 1.4 **trade NO** | -0.17 / 2.6 shift_small | +1.42 / 2.6 shift_small | +3.45 / 2.6 **trade YES** |
| 12-23 04:00 | -1.85 / 1.4 **trade NO** | +0.51 / 2.6 shift_small | +2.08 / 2.6 shift_small | +4.10 / 2.6 gap_too_big |
| 12-23 13:11 | +0.80 / 1.1 shift_small | +2.69 / 2.1 **trade YES** | +3.98 / 2.1 **trade YES** | +5.63 / 2.1 gap_too_big |
| newest 12-23 16:14 | +0.96 / 1.1 shift_small | +2.92 / 2.1 **trade YES** (empty book: YES 77 @3.32, 170 @3.34) | +4.20 / 2.1 gap_too_big | +5.84 / 2.1 gap_too_big |

Newest-frame centres: 3.3433 / **3.3629** / 3.3757 / 3.3921 against ladder 3.3338. The model centre moves 0.0966 per 1.0 of margin over the 4-day carry, so +/-0.1 margin is +/-0.97c, the size of the `need` gate. The margin that zeroes the W-28 shift was 0.93 to 0.95 on 12-22 (equal to what the ladders implied, per `p4-implied-margin-2026-12-22.md`) and is **0.64 now**. BANDS cap margin at [0.65, 1.00]: the 1.09 column is offline only.

Reading: **on 12-22 the bot's edge was the margin prior alone**: at the prior 0.75 it sells, at the implied 0.93 it does nothing (31 ticks of `shift_small`, mean +0.11c), at 1.0 or above it buys. The NO book's +$116 came from the ladder falling about 4c (3.3738 at 12-22 13:08Z to 3.3338 now) while the model centre moved about -0.9c; it was not model edge. The current YES signal (+2.9c at 0.93) is the ladder falling away from a nearly static model centre, i.e. the bot is long the reversion of the weekly ladder to a carry-forward of the daily anchor. That is the 12-28 print's question (ladder 3.334, model 3.363, last print 3.3575, trend rule 3.295). The 12-22 desk note's wrong-if for the control (crossing back below 3.35 with flat RBOB means the 0.93 reading was lag artefact) **half-fired**: the crossing is 3.334 (below 3.35) but RBOB is not flat (ref 2.4707 vs 2.4888 on 12-22, -1.8c), so lag artefact cannot be separated from a falling wholesale market.

## 3. P4-05 (diesel M2): why 0 fills (`04_p405_funnel.txt`, `04b`, `04c`)
Prints in its memory (identical to replay): D21 5.0225, D22 5.0175, D23 5.0025; margins 1.660 / 1.656 / 1.633; shrunk margin 1.678.
- Funnel, 121 ticks since seating (12-21 02:51Z): 7 `no_prints`, 15 no event listed, **93 ticks `min_err`** (60 of them with the D event also `stale_or_settle<=t0`), **6 ticks `max_gap`**. Event level: min_err 95, stale/anchor-event 66, no_prints 14, max_gap 6. Prints chained: first at 12-21 14:05Z, second 12-22 13:40Z, third **12-23 13:41Z**; `model_errors >= min_err (2)` from that same tick (hindcast errors -0.65c and -1.68c: the model over-forecast both times, rmse 1.27c, under kill_rmse 6c).
- **Earliest tick it could trade was 12-23 13:41Z, i.e. already.** Since then the binder is `max_gap` 0.05: W-28 centre 4.979 vs ladder crossing 4.9236, **gap +5.54c** (5.43 to 5.70c on the 6 ticks). With min_err switched off (hypothetical) `max_gap` stops it on **all 99 W-28 ticks** (gap 13.3c on 12-21 down to 5.43c; min 5.43c). `max_gap` is not in BANDS: no trader can change it. The D-24 event is the anchor event and is never traded by design. Idle clock: born 12-21 02:26Z, retired by the Referee at **12-26 02:26Z** if still flat (`fund/referee.py`, 5 days).
- **Side if it did trade: YES (model above ladder).** Hypothetically widening `max_gap` to 0.06 sends YES 1,804 @0.21 (>4.94, fair 0.735) and YES 596 @0.57 (>4.92, fair 0.829): about $718 (14% of the $5,000 slot, each rung under 0.9 x the $500 market limit). That is a 53c claimed edge on the first rung.
- Right side? Unknown, in-sample points the other way: the W-28 ladder prices -5.95c from the D-24 anchor level 4.9831 to 4.9236 (-1.5c/day), the model prices -0.4c; AAA diesel has printed 0 up-days in the 51-day history and fell -0.5c, -1.5c on 12-22/23; the diesel perp fell 12.5c in 24 h (3.4385 to 3.3137, perp bars) while the model smooths wholesale with tau 6 days. The pre-registered check (12-22 note: 12-28 diesel print <= 4.90 supports persistence, > 4.95 falsifies) is still the test. One subject, n=1: not evidence.

## 4. THESIS 'Wrong if' and limits
| bot | condition | status |
|---|---|---|
| P4-06 | after 30 settled trades realised edge at fill < +1c | **not testable**: 0 settled (needs 30); `edge_n` 0; logged edge is the 0.15 cap |
| P4-06 | net P&L negative after fees | no: +$92.74 (+$91.42 at 16:31Z); +$45.32 floor if W-28 settles at the ladder |
| P4-06 | margin seen on prints > 0.3 from the prior for 10 days | not fired: 2 prints, margins 1.017 (12-22) and 0.945 (12-23), median 0.981, 0.23 above the 0.75 prior (0.05 above the 0.93 override); needs 10 days |
| P4-05 | after 40 settled trades edge < +1c or net P&L negative | cannot fire: 0 fills; the live clock is the idle retire, 12-26 02:26Z |

Exposure vs locked limits (`fund/risk.py`, pod capital $100,000, room $4,975.8; worst loss via `fund.subjects.worst_loss`):

| | worst-case loss | vs market limit $500 (0.5%) | vs subject limit $1,492.7 (min(1.5%, 0.30 x room)) | vs fund-subject $30,001 (3% AUM) |
|---|---|---|---|---|
| P4-06 now (YES 118 + 14, one subject) | **$70.94** | 14.2% | 4.8% | 0.24% |
| P4-06 at entry (NO 295 + 149) | $124.42 | 24.9% | 8.3% | 0.41% |
| P4-05 | $0 (flat); hypothetical first order about $718 | each rung capped near $450 | | |

0.07% of pod capital; 5.7% of the $1,250 slot; no other account holds subject `U:AAAGAS`. Bot ladder: equity $1,342.74 vs HWM $1,373.09 = **-2.21%** (halve at -10%, retire at -15%). Pod equity $100,093 vs HWM $100,123.09 (-0.03%, Amber at 2.5%). Nothing binds.

## 5. Recommendation for the PM (6 lines)
1. **P4-06: KEEP at the Rookie $1,250, do not resize up.** +7.4% is one unsettled subject; the $45.32 floor is banked, but the bot has made 2 entries in 80 ticks and its first, edge-booked trade was the margin prior (LESSONS rule 4). Its only test is the 12-28 print (ladder 3.334 / model 3.363 / last print 3.358 / trend rule 3.295). Worst case on the open book is $70.94.
2. **P4-05: KEEP until the code's idle retire (12-26 02:26Z); do not widen `max_gap`.** It is not blocked by min_err any more; it is 0.54c from firing `max_gap`, and if it fires it buys YES against a 51-day persistent decline and a 12.5c one-day diesel drop. Do not rescue it; if you need the slot earlier, retire it (0 fills, $0 fees).
3. **One justified one-change mutant (not built, not gated by me): P4-06 PARAMS `margin` 0.75 to 0.93.** Evidence: implied-margin inversion on 50 frames 0.85-0.96, print margins 1.017/0.945, and the only entry ever taken at 0.75 has shift -3.65c vs -0.81c at 0.93 (no trade). It reproduces the live override exactly and removes the dependence on `overrides.json`; no behaviour change today. Nothing in this audit justifies any other parameter or a P4-05 mutant.
4. **Fix (P4-06): log `fair`, the W-28 crossing and the model centre per fill into `mem`, and the same funnel counters for P4-05** (I had to replay 121 frames to find its gate; `edge@fill None` in `status.py` while `data/fills` has fair/edge on the buys).
5. **Watch (P4-06 exit design): `thesis flipped` sold NO at the bid and re-bought the other side 30 min later at the ask** (cost: NO exit 0.44, YES entry 0.56 on >3.34, both taker). On marks the flip is -$92 vs holding; n=1, so no code change, but the flip fires on a sign that depends on the margin prior; consider a no-reversal cooldown only after more than one subject has settled.
6. **Do not read the desk's P&L rank as evidence** (P4 is 3rd on this one position): after 12-28 re-run `01_ledger_scenarios.py`, `04_p405_funnel.py`, and score ladder 3.334 / model 3.363 / persistence 3.358 / rule P 3.295 on the print.

## 6. Caveats and files
- Replay frames are the 30-min slow ticks (`data/snaps` drop vol24=0 markets); the replay matches live counters/orders/qty exactly, so decisions are reproduced, but perp bars are rebuilt from frames (last value per 30-min slot), not the engine's 2-min store. Counterfactual rows are hypothetical and labelled. No settlement fee is assumed in the scenario P&L (the account shows none on any closed trade). Free-book margin simulations in `03_margin_sweep.txt` (taker at the bot's limit, no depth cap) are indicative only: at 0.75 the book would exit 12-23 14:42Z and re-buy YES 15:12Z; at 0.93 and 1.00 it buys YES only at 13:11Z; at 1.09 it is long YES from 12-21 23:50Z.
- Files, all in `research/notes/p4-live-bot-audit-2026-12-23/`: `common.py` (harness), `01_ledger_scenarios.py` (+`.txt`/`.json`), `02_replay_p406.py`, `02b_pertick_csv.py`, `02b_pertick.csv`, `02b_summary.txt`, `03_margin_sweep.py`, `03b_sign_flip_table.py`, `04_p405_funnel.py`, `04b_p405_newest.py`, `04c_p405_gap_history.py` (each with `.txt`/`.json` output), `connector_reads_2026-12-23T1631Z.json`. Run order: `common.py` is imported; run `02`, `03`, `03b`, `01` (reads `02`/`03` json), `04*` from that directory.
