# P4-06 replay: exit, anchor gap, margin override (quant, 2026-12-22, desk requests 1 and 3)

Paper only. Read-only on `data/` (synced once at tick 119, last frame 12-22 12:07:29Z) and on `strategies/`. Nothing here is evidence of edge:
**n is tiny** (one weekly subject, W-28; two rungs; 24 post-fill ticks that are serially correlated and span 12 hours; nothing has settled).

Run from the repo root, in this order (each writes its `.txt` and `.json` here):
`validate_harness.py`, `q1_exit.py`, `q2_anchor_gap.py`, `q3_margin.py` (shared code in `common.py`).

## 0. Method, and proof the harness is the live bot
`common.py` imports the real `strategies/p4_fuel/p4_gas_ladder_drift.py` and calls its own `on_tick`, `candidates`, `carry_forward`, `crossing`, `survival` on every recorded frame, with a ctx stub.
No look-ahead: a frame sees its own markets and perps, RBOB hourly candle closes only after their hour has ended, and RBOB refs of frames at or before it; the stale anchor (below) is only ever a crossing seen at an earlier frame.

`validate_harness.txt`:
- On the first-fill frame (12-21 23:50:35Z), empty book, margin 0.75, the bot places NO 295 @0.20 fair 0.655 (W28 >3.34) and NO 149 @0.40 fair 0.455 (>3.36). The ledger fills are identical in qty, price and fair.
- Gate counts since the fill (margin 0.75 until the 11:10:13Z override commit, 0.93 after) are `sized_ok` 1, `held` 10, `no_anchor` 14. The live `mem['fn']` in `data/accounts/P4-06.json` is the same.

Facts in the brief that the replay corrects:
1. **First real fill is 12-21 23:50:35Z**, not 18:11Z. The bot was seated at 23:24Z (`born`). The signal was eligible from the 18:11Z frame on an empty book (pure-signal run), but the book exists only from 23:50Z. I replay from 23:50Z: 25 frames, 24 ticks after the fill tick, to 12:07Z.
2. **The bot trades only D and W ladders.** `open_events` keeps `KXAAAGASD` and `KXAAAGASW`; the monthly M-31 is not in its event set. Its only live bet is W-28.
3. **P4-06 does have an exit**: `judge` closes a held side with `thesis flipped` when the shift goes beyond +need against it. It fired on 0 ticks (`q1_exit.json['summary']['flip_check']`). What it lacks is a decay exit (edge gone but not flipped) and any exit when there is no anchor (`judge` runs only with an anchor).
4. **The D gap is 8.02 h by the clock**, not about 6 h (D opens 13:00Z every day, closes 04:59Z). See section 2.
5. **The logged +14.5c edge at fill is the fair cap, not the model.** Both fair values are rung mid minus `fair_cap` 0.15 (0.805 to 0.655, 0.605 to 0.455). Uncapped, the 0.75 model fair gives NO edge vs ask of +17.5c (>3.34) and +22.4c (>3.36).

## 1. Request 1: exit (verdict: DO NOT BUILD)
Held-side edge = bot fair_N minus mid_N, where fair is the bot's own (carry-forward centre, trust 0.5, fair_cap 0.15). Trigger (your rule): edge < -(half spread + taker fee per contract on the bid, `ceil` to the cent per order on 295 and 149 lots), which is the same as fair_N < bid_N - fee. Exit proceeds are bid-marked; hold is marked at the 12:07Z bid (0.18 and 0.36).
Anchors: `D` = what the bot does (D ladder open with a crossing, 10 of 24 ticks); `D+stale` = last daily crossing seen at an earlier frame, carried on (all 24 ticks; the bot cannot do this today).

| scenario (E1 = your rule) | model ticks | E1 trigger ticks (3.34 / 3.36) | distinct decisions | tightest headroom, edge + (hs+fee), 3.34 / 3.36 |
|---|---|---|---|---|
| margin 0.75, D | 10 | 0 / 0 | 0 | +14.3c / +17.2c |
| margin 0.75, D+stale | 24 | 0 / 0 | 0 | +13.5c / +17.1c |
| margin 0.93, D | 10 | 0 / 0 | 0 | +2.0c / +2.4c |
| margin 0.93, D+stale | 24 | 0 / 0 | 0 | +2.0c / +2.4c |
| as live (0.75 then 0.93), D, D+stale | 10, 24 | 0 / 0 | 0 | see json |
| trust 1.0 (0.75 and 0.93), D, D+stale | 10, 24 | 0 / 0 | 0 | +2.2c / +2.6c (0.93) |

**The held side's model edge is positive at every tick in all 10 scenario cells (5 margin/trust settings x 2 anchor modes), so the exit never fires and the P&L difference is exactly $0.** No tick has a negative edge, let alone one beyond fee plus half spread. Hold marked at 12:07Z: -$5.90 (3.34) and -$5.96 (3.36) ex fees; entry fees booked $5.82. NO bids ran 0.17 to 0.28 (3.34) and 0.29 to 0.46 (3.36) while the W-28 crossing moved 3.3683 to 3.3700 (peak 3.3746 at 09:32Z).

Looser exploratory rules, where something does fire (E2 = net edge at ask+fee below the bot's 4c `edge_min`, "would not re-buy"; E3 = shift no longer beyond -need, "entry gate lapsed"). They fire only because of the margin override:
- At margin 0.75 they never fire (0 ticks).
- At 0.93 they fire on all 24 ticks (D+stale), 10 ticks with D only. Exit-now vs hold-to-12:07Z mark, book total: first trigger (00:21Z) +$1.75; mean over trigger ticks +$13.80; range -$15.63 to +$37.63. That spread is the NO bid path (0.28 at 04:26Z, 0.18 at 12:07Z) as W-28 moved a cent. It is timing noise on one subject, not a measurement of exit value.
- As live (0.93 only from the 11:36Z frame, and only with the stale anchor): 2 ticks, 1 decision per rung, exit at 11:36Z = -$5.46 vs hold, which is just the two exit fees ($3.05 + $2.41) at an unchanged bid.

Verdict: the exit you asked for has zero trigger ticks, so there is nothing to build or test. "No exit" is really "no exit after the control changed": the held book is a bet the 0.93 override no longer endorses (section 3). That is a PM/trader control question (`flatten`), not a model gap, and a code exit tuned on this would be fitted to a single subject.

## 2. Request 3 (anchor gap): W anchor (verdict: DO NOT BUILD)
**A. Hours lost** (`q2_anchor_gap.txt`, from the frames and the markets' own open/close fields):
- D closes 04:59Z and next lists 13:00Z both on 12-20 and 12-21: **8.02 h/day with no open daily ladder**.
- Frame-weighted, per UTC day: 12-20: no_open_daily 8.14 h + D open but no crossing 4.05 h = 12.2 h of 23.9 blank (D anchored 11.71 h). 12-21: 7.67 + 2.56 = 10.2 h of 24.3 blank (anchored 14.10 h). 12-22 so far: 7.17 h of 12.3 blank (anchored 5.11 h); D-22 had a crossing right to close, so the "no crossing" term was 0 that night.
- So the loss is 8 h by listing time and 10 to 12 h counting the decided-ladder hours before close. A stale-anchor carry would cover both; a W anchor covers only part (below).
- The W ladder is not always there: in the 58 blank frames since 12-20 00:00Z, a W crossing exists in 39 (67%), W had no crossing in 4 and **no open W in 15**. On 12-21 (weekly roll) W-21 closed 04:59Z and W-28 listed 15:15Z, so 0% coverage of that gap. On 12-20 (W-21) and 12-22 (W-28) it covers 24 of 24 and 14 of 14.

**B. Self-reference: it holds.** Anchor = W-28 crossing, target = W-28: `carry_forward` over zero days returns the anchor, so shift = 0.000000 on all 82 frame x margin evaluations, every interior rung's fair equals its mid (max |fair - mid| = 0.000000 for 0.02 < mid < 0.98), 0 rungs pass the entry test. The W anchor on the W ladder erases the model's view and substitutes the market's. It would not trigger an exit either (edge vs mid = 0 is above -(hs+fee)). At the D-close switch (04:57Z to 05:27Z) the model centre of W-28 steps from 3.3344 to 3.3627, +2.83c at margin 0.75 (the whole signal disappears), and +0.04c at 0.93 (it was already about zero).

**C. What a W anchor could trade in the gap.**
- Events beyond the W anchor in the bot's D/W event set: **0 on all 39 W-anchored gap frames** (D not listed; next W lists Monday 15:15Z). So with the bot's code a W anchor changes no decision.
- Adding M-31 (not in the bot today, 1 event beyond on all 39): at margin 0.93 all 39 W-anchored gap frames are `shift_small`, so **0 trades**. At 0.75 they are `would_trade` 24, `edge_small` 10, `shift_small` 5, which is just the margin prior again (M-31 shift -2.8 to -3.2c on 12-20, -0.9 to -1.9c on 12-22).
- Same-date identity: W-21 vs D-21 crossings (same AAA print, same close) differ by -0.17c +/- 0.07c over 23 frames, so D and W ladders agree on one date to about 0.2c. It does not make the W anchor informative for a later date; D-anchored vs W-anchored M-31 centre: margin 0.93 mean +0.11c (sd 0.56c, -0.70 to +2.07c, 52 frames) against `need` 1.9 to 4.6c; margin 0.75 mean -1.25c (sd 1.45c, -3.41 to +0.22c), which is the longer D carry pulling harder toward the margin prior.

**D. The discontinuity.** Measurable only twice: 12-20 W-21 to D-21 (M-31 centre step -0.05c at 0.93, same date) and 12-22 D-22 to W-28 at the D close (-0.01c at 0.93, +2.63c at 0.75). 12-21 has no W to compare. The 12-22 morning (D-23 listing, 13:00Z) was not in the 12:07Z sync: re-run `q2_anchor_gap.py` after a later sync to add it.

**E. Stale-D carry** (the alternative that does not change the anchor's meaning): the gap-time centre of W-28 is constant (3.3344 at 0.75, 3.3623 at 0.93) because every lagged-RBOB lookup is already in the past. 14 gap frames on 12-22: margin 0.93 gives `shift_small` on 14 of 14 (0 entries, 0 exits); margin 0.75 gives `would_trade` on 13 and `gap_too_big` on 1, the margin prior again. At the live margin it changes no decision either.

Verdict: **do not build** a W anchor (zero edge by construction on W, no events beyond it in the bot's set, no coverage on roll days). A stale-D carry would change 0 of 14 gap decisions at the live margin, so it is not worth a mutant yet.

## 3. Request 3 / question 3: margin 0.93 vs the code default 0.75 on the held book (`q3_margin.txt`, every tick)
- At 0.75 the held-side edge vs mid is the cap, +15.0c on nearly every tick (min +11.7c on 3.34, +15.0c on 3.36). At 0.93 it is **+1.8c mean (min +0.1c, max +3.3c) on 3.34 and +2.9c mean (min +0.2c, max +7.9c) on 3.36**. The override removes about 12c per contract of model edge, or about $50 (-$36 to -$64 per tick) of modelled edge on the 444 held lots.
- It stays positive on all 24 ticks under both margins, so it never makes the exit trigger fire. It is mostly gone: hold advantage over selling at the bid, fair_N - (bid_N - fee), is +2.0c to +10.8c at 0.93 (>= +13.5c at 0.75).
- Entry gate: at 0.75 the bot is `held` on all 10 anchored ticks; at 0.93 it is `shift_small` (shift -0.0 to -0.8c vs need 2.8c), so **at 0.93 the bot would not have entered these positions**. Since 05:27Z it is `no_anchor` either way.
- The margin that would zero W-28's shift (model centre = ladder crossing) is 0.931 to 0.977 (mean 0.948) over the 24 ticks, so 0.93 sits at the low edge of that band: the held NO still shows a small positive model edge at 0.93, and none at about 0.95.
- Timing: the live bot ran 0.75 until the 11:10:13Z commit. Only the 11:36Z and 12:07Z ticks ran at 0.93, both `no_anchor`.

## 4. Verdicts
| question | verdict | one-line reason |
|---|---|---|
| 1. exit | **do not build** | 0 of 24 post-fill ticks (0 of 48 rung-ticks) trigger; exit P&L difference is $0 by construction; looser rules fire only because of the margin change and swing -$15.6 to +$37.6 by timing |
| 2. W anchor in the gap | **do not build** | W on W is zero edge by construction; no D/W event lies beyond a W anchor; M is outside the bot; no W on roll days (15 of 58 blank frames) |
| 3. margin 0.93 vs 0.75 | measured | held edge falls from +14 to +15c (cap) to +1.8c / +2.9c mean; no negative-edge tick; bot would not enter at 0.93 |

No mutant is worth building on this evidence, so there is **no `proposed_mutant.diff.txt`**.

## 5. Caveats
- n: one weekly subject, two rungs, 24 ticks. Settlement (12-28) is the only test of the bet; marks are bids, not results.
- The "model edge" is the bot's own output given its margin prior. At 0.75 it is the prior (implied margin 0.93 to 0.98); a positive held edge here means "the model says so", not "the market is wrong".
- `data/snaps` drops markets with vol24 0, so a live ctx may have shown rungs the frames lack; the harness reproducing the live fills and funnel exactly argues the W-28 rungs used here were present.
- The hourly candle stamping differs slightly from the engine's (I stamp at the end of the hour); the fill and funnel match above say it makes no decision difference.
- Standing items for the desk, not touched here: log `fair` and crossing at fill in `mem` (request 2).
