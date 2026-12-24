# P4-06 after D-25 listed (desk request #1, 2026-12-24)

Paper only. Read-only on `data/`, `strategies/`. **No edge is claimed; nothing here has settled.** n: one weekly event (W-28), two held rungs, 5 D-25 frames (13:11-15:13Z) of one day, serially correlated.

Run from the repo root: `python3 research/notes/p4-p406-d25-2026-12-24/0N_*.py` (N = 1..6, in order; 04 reads 03's json). Each `.txt` is the script's output.

## Harness check (`02_validate_replay.txt`)
Real `p4_gas_ladder_drift.py` (`on_tick`) on 125 frames 12-21 23:50Z..12-24 15:13Z, live fills as the book, margin schedule 0.75 / 0.93 (from 12-22 11:10Z) / 0.75 (from 12-23 17:20Z). Harness is that of `p4-p406-margin-state-2026-12-24`.
- Match: `fn` (sized_ok 2, held 18, no_anchor 47, shift_small 58), `efn`, `why`, `last`, `need`, `wat`, `want`, `prt`, anchor 3.3474, margin 0.7547, gate; 4 of 4 buys (qty, price, fair), 2 of 2 closes, book and cash 1295.32.
- Do not match: `ids` (24 rungs vs 42 live) and RBOB bar count (219/368 vs 224/373). `data/snaps` drops vol24=0 markets and the engine holds more bars. The last decision record is identical to 4 dp. So the script counts 4 mismatches, all in these input counts.
- Counters are cumulative: they support, but do not prove, a frame-by-frame match.

## (1) D-25 listing (`01_d25_frames.txt`)
First frame with `KXAAAGASD-26DEC25`: **13:11Z** (12:40Z had none; listing time is bounded only, because of the vol24 filter).

| frame | 13:11 | 13:41 | 14:12 | 14:43 | 15:13 |
|---|---|---|---|---|---|
| D-25 crossing | 3.3480 | 3.3458 | 3.3467 | 3.3474 | 3.3474 |
| half-spread at crossing (c) | 5.25 | 4.00 | 2.75 | 2.25 | 2.50 |

## (2) Replay of 12-24 (30 frames; `03_replay_1224.txt`, `.json`)
0.93 is a counterfactual: memory forked at 00:00Z, same live book. Override shrunk with 3 prints gives 0.7538-0.7547 and 0.9304-0.9308.

| frames | margin | gate | centre W-28 | W-28 crossing | shift (c) | need (c) | orders / closes |
|---|---|---|---|---|---|---|---|
| 00:24-04:30 (9, D-24 anchor) | 0.75 | shift_small | 3.3418-3.3421 | 3.3326-3.3338 | +0.82..+0.94 | 1.08-1.16 | 0 / 0 |
| same | 0.93 | held | 3.3616-3.3618 | same | +2.80..+2.92 | 2.08-2.16 | 0 / 0 |
| 05:01-12:40 (16) | both | no_anchor | - | 3.3312-3.3341 | - | - | 0 / 0 |
| 13:11-15:13 (5, D-25) | 0.75 | shift_small | 3.3379-3.3399 | 3.3325-3.3342 | +0.37..+0.63 | 0.84-0.85 | 0 / 0 |
| same | 0.93 | held | 3.3537-3.3555 | same | +1.95..+2.20 | 1.62-1.63 | 0 / 0 |

Held rungs at 15:13Z (model fair uses trust 0.5 and the 0.15 cap; "vs mid" = fair - mid; "entry" = fair - ask - fee):

| rung | bid / ask | fair 0.75 | vs mid / entry (c) | fair 0.93 | vs mid / entry (c) |
|---|---|---|---|---|---|
| >3.34 | 0.17 / 0.18 | 0.307 | +13.2 / +11.6 | 0.325 | +15.0 (cap) / +13.5 |
| >3.36 | none / 0.02 | not computed (bot has no value for a rung with no bid) | | | |

These "edges" are the bot's own output under its margin prior, not evidence of mispricing.
Empty book (flat bot): 0.75 sends nothing on any of the 30 frames. 0.93 would buy YES W-28 rungs on all 14 anchored frames (`03` txt, bottom). The live bot holds, so it sends nothing.

## (3) Wrong-if (`04_wrongif_exit.txt`)
**Not fired.** First tick out of `no_anchor` after D-25 (13:11Z): gate shift_small, no order, no close; same on all 5 D-25 frames. `data/fills` since 12-24 00:00Z: 0 records for P4-06 (2 for other bots). No resting orders.
- It is not closed for good: the >3.34 bid is already **0.17**, below the trader's 0.25 (the desk's 0.25 / 0.04 marks are stale).
- The "adds to YES" branch cannot happen on W-28 while the legs are held: `judge` returns `held` for any rung of a subject already held. A different event date (not listed in these frames) would be a separate subject.

## (4) Centre vs ladder; hold or exit
- At 0.75 the centre is within 0.5c of the ladder on **1 of 5** D-25 frames; latest is **+0.61c** (3.3395 vs 3.3334). The trader's condition is mostly not met, but the answer is the same.
- Rule: **hold**. A YES leg is closed only if `shift <= -need`. At 15:13Z that is <= -0.84c, so the shift must fall **1.45c**.
- The 2.1c "need" is the 0.93-margin value on the D-24 anchor (2.08-2.16c). `need` depends on margin (the model uses k_up vs k_down) and on days to W-28. It is a distance between model centre and ladder crossing, **not a price or a bid level**.
- Ways to reach -need: (A) ladder crossing rises to >= 3.3479 with centre fixed. A rough translation of today's curve puts >3.34 near 0.79, so that sale would be far above 0.25. (B) the D anchor falls about **1.6c** with W-28 fixed. That would sell near today's bid and **would fire the wrong-if**.
- Margin sweep on the newest frame: no override in 0.65-1.00 produces a close (0.65 gives shift -0.02c). >=0.80 reads `held`, <=0.75 `shift_small`.
- A flip close on >3.36 would find no bid at present.

## (5) Settlement scenarios, held legs (`05_scenarios.txt`)
118 x >3.34 @0.56 and 14 x >3.36 @0.19; cost $68.74, entry fees $2.20. Ladder mids at 15:13Z (>3.36 has no bid; ask/2 used).

| 12-28 print | ladder P | P&L net of entry fees | bot equity |
|---|---|---|---|
| <= 3.34 | 0.825 | -$70.94 | $1,295.32 |
| 3.34 < x <= 3.36 | 0.165 | +$47.06 | $1,413.32 |
| > 3.36 | 0.010 | +$61.06 | $1,427.32 |

Expected under the ladder: **-$50.15** (-$50.88 at bids, -$49.42 at asks). The desk book's -68.74 / +49.26 / +63.26 are before the $2.20 fees.
Sell now: >3.34 at 0.17 = $18.89 after $1.17 fee; >3.36 unsellable; book P&L -$52.05. Holding is worth $1.90 more than selling at the ladder's own mids (spread and fee only, not edge). Realised +$114.06 is unaffected either way.

## (6) Persistence (`06_persistence.txt`)
| print date | bracket | change (c, bracket mids) |
|---|---|---|
| 12-21 | (3.340, 3.345] | +0.0 |
| 12-22 | (3.350, 3.355] | +1.0 |
| 12-23 | (3.355, 3.360] | +0.5 |
| 12-24 | (3.350, 3.355] | -0.5 |

- Flat "last print": **3.3525** for 12-28, which is the middle row (+$47.06). Ladder crossing 3.3334 is **1.91c below** it.
- Drift variants give 3.3325 (1-day), 3.3425 (7-day), 3.3658 (3-day): all three rows of the table, so the choice of window decides.
- History from 3.3525: a print <= 3.34 needs about -1.25c or more in 4 days. 4-day changes <= -1.5c: **0.88** of 50 overlapping windows (about 12 independent), **0.73** of the 11 windows starting in the last 14 days (about 2 independent). One falling regime; the recent 12-21..24 stretch is flat-to-up and has no comparable base rate here. This is not a probability estimate for 12-28.

## Recommendation
**Hold; no control change (no pause, no margin move, no flatten); score at the 12-28 print.** Grounds: 0 orders on 30 frames at either margin with the live book; no margin in band triggers an exit now; the most that can still be lost against selling now is about $19 (the sale proceeds), against a ladder-valued difference of $1.90 in favour of holding. This is not support for the thesis: the ladder puts 0.825 on losing the legs. If a flip close ever fires because the D anchor dropped, the trader's wrong-if applies. Retire/keep should be decided after settlement (n_settled is 0 today).

Seen in passing, not analysed: `data/fills/2026-12-24.jsonl` shows a P4-05 buy (13 x diesel W-28 T4.92 YES @0.44), so the desk's "P4-05 0 fills" is out of date.
