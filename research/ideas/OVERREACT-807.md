---
id: OVERREACT-807
title: Ladder-anchored basis correction for the overreaction fade (m4 of the fade; gated SHIP; recommendation: do not seat)
family: overreact
desk: P8
mandate: P8
author: "Quant P8 (Sonnet), 2026-12-22 bell A"
status: gated
claimed_by: null
created: 2026-12-22
---

## Hypothesis
The m3 fade prices rungs from S = perp ref/cs. The ladders do not centre on the ref (Brent about -$0.67, natgas -$0.109; `p8-basis-audit-2026-12-22.md`), so on Brent the fair is biased about 15-20c at the money and a fade there trades the basis. m4 = m3 plus one change: S and S_prev are shifted by a causal offset (median of ladder-fit centre minus ref over earlier open-perp frames, gated on count, IQR and a 200 bp cap; fails closed).

## Mechanism (who is on the other side)
Unchanged from the fade: an impatient taker sweeps a thin rung and makers refill. m4 claims no new counterparty; it only stops the bot paying a basis as if it were an overreaction.

## Markets and data
KXGOLDD, KXWTI, KXBRENTD vs their perps. `data/snaps` (99 frames, 12-19 23:36Z to 12-22 01:54Z), `data/episodes`, `data/meta/perp_tape.json`, `settled.json`. Clock: slow.

## Evidence (all scripts read-only, `python3 -I`; every number printed in the .out.txt next to each note)
- Gate: SHIP, hash d09a575df5c893cc (`research/gate/p8_ladder_overreaction_fade_m4.json`); with `off_enable` false its orders equal m3's on 4 worlds (3 sim seeds, recorded ledger), checked by the developer subagent with a harness not committed (scratchpad).
- Offset persistence (`p8-offset-persistence-2026-12-22.md`, subagent): only Brent passes (MAE of the implied centre -90 to -92%, n_eff 18-20); natgas and copper fail on sample (n_eff 2-9); WTI, gold, silver are worse than zero offset. The 12-22 evidence overlaps the 12-21 frames; only 5-8 own-day frames per series are new. Brent's offset drifts (-0.77 to -0.54 over 12-21), so a constant is wrong by 0.14. No 12-22 rung has settled.
- Fade reversion (`p8-fade-basis-reversion-2026-12-22.md`, subagent): raw rule (a) 17 takes, 4 ladder-events, one day: +2.3c per contract round trip at +1 frame, 90% cluster interval [-3.9, +9.3]; offset rule (b): -3.7c at +1, -5.6c at +2 (7 extra Brent NO takes on one event all lost, -39c settled on one rung); fading every jump of 4c or more: -4.4c [-5.7, -3.2]. Not a result: one trading day.
- Engine replay (`p8_fade_replay_2026_12_22.py`, `.m1/.m3/.m4.out.txt`, subagent): replays m1 and the P8-02 parent reproduce the live P8-02 and P8-03 entries (parent 3 of 3 plus the exit); m4 buys 14, fills 5 (44 contracts) vs m3 10 fills (2,171 contracts); 25 Brent and 38 WTI jump events are held back by the offset gate. Bid-marked markout +0.8/+2.4/+4.8c at +1/+2/+3 frames on 5 fills; meaningless at that n. Harness defect found: the sandbox perp tape holds only frame rows stamped round(ts), so `tape_at(prev)` is wrong in 50 of 99 frames in `scripts/backtest.py` style replays (the replay repairs it with the real 2-minute rows). I did not re-verify the 50-of-99 count or the harness's parent-replay entries the ledger lacks (5 unexplained).
- Variants tested: 1 (params default). I ran no backtest.py modes: the snaps mode has no prints and cannot fill a taker either way, and the replay is the closer measurement.

## Expected edge net of fees and spread, and capacity
None demonstrated. Booked edge at fill under (b) 9.4c against a round trip of -3.7c at +1 frame; displayed ask size is the binding constraint (median 32 contracts vs 1,111 ordered; (b) fills 2.5% of ordered contracts in the depth replay). Fee: 0.07 x p x (1-p) taker, about 1.3c per contract at fill.

## Kill condition (pre-declared)
Re-open for seating only when the 12-22 and later settlements are in `settled.json` and the offset script, rerun, shows the Brent offset predicts the settled bracket on at least 3 event-days (centre inside the bracket on all, ref outside on most), and the fade's (b) takes have at least 30 clusters on at least 8 ladder-events with a cluster interval above zero after fees. Earliest sensible rerun: 2026-12-24 (Thu gives same-source D/W identities).

## Risks and failure modes
LESSONS "model usually came to the market" and "booked edge several times usual is a basis flag": 9 of 17 raw takes carry >9c booked edge and realise a sixth of it. A learned offset is a bet that the drift stays slow. m4 removes few winners and adds Brent NO losers in one event, so the gate is not clearly an improvement.
