---
id: OVERREACT-829
title: Signed trade flow and large prints in the ladder rungs - does a rung's own aggressor flow predict its next 30-120 minute move beyond the perp? REJECTED on the clean tape (taker net -3.1c with flow, -2.1c fading it) and UNTESTABLE at the 1-3c level because the recorded tape reconciles with cumulative volume in only 19.5% of active rung-frames
family: overreact
desk: P8
mandate: P8
author: "researcher subagent for the Head of Research (direction: overreact, corner signed trade flow and print information), 2026-12-22"
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
Two claims, cells and bar frozen in `research/notes/overreact-827-flow.py` after the counts (`overreact-827-flow-counts.out.txt`) and before any outcome.
- **Momentum (MOM).** When aggressors in a rung are net buyers (sellers) of at least 50 contracts over the previous 30-minute window (or one print of at least 100), the rung's mid keeps moving in that direction over the next 30-120 minutes by more than the perp-implied re-centring explains, enough to pay a taker (half-spread plus `ceil(0.07*C*P*(1-P))`, about 2.6c).
- **Reversal (REV).** The opposite: flow pushes the mid past fair and it reverts, so fading it pays (the overreaction arm's own reading).
**Verdict: FAIL on the frozen rule.** In the clean-tape primary cell C1 (33 rung-frames, 25 (event,frame) clusters, 9 events, 3 UTC days) the flow-signed mid move is -0.48c, taker net with the flow -3.10c (90% event-cluster [-6.05, -0.16]) and against it -2.13c ([-5.53, +1.26]); neither reaches the +1.0c bar. The zero-tape proxy (486 rung-frames, 12 events) shows a +1.1c raw continuation that the perp explains entirely (perp-adjusted -0.06c [-0.39, +0.27]).

## Mechanism (why the edge would exist and who is on the other side)
Informed or hedging takers who sweep a rung reveal a view the other quoters learn only as they re-quote; if re-quoting is slower than the next frame, the mid keeps moving (MOM) and the makers who were hit pay. If instead the sweep is liquidity demand against thin 500-lot blocks, the mid overshoots and the makers are paid back (REV). Counterparty either way: the resting makers on the ATM rungs, who on these series pay no fee. The data give no support to either: the flow-signed move is -0.5c (C1) and -0.2c (C2, 74 rung-frames), indistinguishable from 0 (sign-flip permutation p 0.80 and 0.91), and what continuation exists in the proxy cell is the perp's own re-centring (OVERREACT-810/819 measured pass-through 0.85-0.95).

## Markets and data (what the ledger holds today; every count is printed by a script)
- Ladders: KXGOLDD, KXSILVERD, KXWTI, KXBRENTD, KXCOPPERD, KXNATGASD daily `greater` rungs against their perps; frames 12-19 23:36Z to 12-22 12:07Z (119 slow frames).
- **A signed trade tape exists** in `data/episodes/*/steps.jsonl.gz` (ticker, ts, YES price, contracts, aggressor side): 9,220 prints, 750,709 contracts; no trade id. Frames also carry cumulative `vol`, `vol24`, `oi`, `last` for every rung, so the tape can be audited against the exchange's own count.
- **The tape reconciles with `vol` in only 102 of 524 (19.5%) eligible active rung-frames**; 247 have volume and no prints; pooled printed/dVol 0.26 (gold 0.20, Brent 0.57, copper 0.80, silver 0.05, natgas 0.07, WTI 0.23). Where it works it matches to the contract. Cause not established (hypothesis: `engine/fetch.py` moves `tape_ts` to `now - 600` after an empty, error-free reply, so a spurious empty reply loses the window).
- The public connector (`get_market`, `get_market_orderbook`, opened live) returns last price, bid/ask, cumulative and 24 h volume, open interest and up to ten book levels; no trade list and no print timestamps. It cannot supply signed flow.
- Clock: slow (30 min) for a signal built on the previous frame's window; a faster clock needs a tape that reconciles first.

## Expected edge net of fees and spread, and capacity
Fee: `ceil(0.07*100*p*(1-p)*100)/100` cents per contract on a 100-lot (1.75c at p = 0.50, 1.47c at 0.30/0.70; mean 1.54c in the cells; maker orders on these series pay none). Mean half-spread paid 1.08c in C1, 0.89c in C2. Entry cost 2.62c (C1) / 2.39c (C2), marked at the mid; the exit-touch mark is 0.8-0.9c worse. Measured 30-minute move in the flow direction: -0.48c (C1), -0.16c (C2), +0.82c (C3, n=19, 4 events). Net MOM -3.10c / -2.55c / -1.76c; net REV -2.13c / -2.24c / -3.38c. 60-minute and 120-minute horizons (descriptive): REV -0.76c and +0.06c in C1, +2.80c [-2.77, +8.38] in C2 at 120 min, none distinguishable from 0. Proxy cells: raw +1.08c (P3a) and +1.46c (P3b) against 2.27c and 2.24c cost; perp-adjusted -0.06c and +0.10c.
**Power:** C1 per-rung-frame sd of net 7.8c, event-cluster SE 1.58c, minimum detectable net edge (one-sided 5%, 80%) **4.35c**; C2 2.24c; C3 6.3c; proxy 1.4-1.8c. 380 independent clusters would be needed to detect 1.0c, 95 for 2.0c. Day clusters are G = 3, so the instructed day-cluster intervals (C1 MOM [-7.14, +0.94], REV [-7.06, +2.79]) certify nothing. The rejection therefore reads "no flow edge above about 4c net on the clean tape, and none beyond the perp above about 0.4c in the proxy", not "no edge".
Capacity if true: print sizes median 7.5 contracts, p90 187; a 50-contract flow cell is about 13 clean rung-frames a day today (about 29 on any tape), tens of dollars per tick.

## Kill condition (pre-declared)
**Rejected now**: C1 best net -2.13c is below the +1.0c bar in both directions and the proxy's beyond-perp part is zero within +-0.4c.
**Re-open only if** (a) Engineering makes the tape reconcile (at least 90% of active recorded rung-frames within 2% of the `vol` delta, logged per tick) and (b) at least 15 trading-day clusters (G >= 15, at least 30 events) exist after the fix. Then re-run `overreact-827-flow.py` unchanged with `CUT` moved; the earliest meaningful date is the fix date plus 21 calendar days, so not before 2027-01-15 and only if the fix lands by 12-25. Pass bar then: C1 MOM or REV net >= +1.0c with the 90% day-cluster lower bound > 0 and Y_adj >= +0.5c of the same sign. Absent the fix by 2027-01-05, close the corner "signed flow / large prints on the daily ladders" as untestable.

## Risks and failure modes
- LESSONS "a kill test the fund cannot reach": the clean-tape cell cannot see a 1-3c edge (MDE 4.35c) and G = 3; the rejection is on point estimates and cost arithmetic.
- LESSONS "edge smaller than the spread and fee": every point estimate of the flow-signed move is below 1.5c against a 2.3-2.6c cost, in both directions.
- LESSONS "fills are stamped at tick start while quotes are fetched over the next 91-121 s": entry at the frame's own touch is optimistic by that delay.
- Data artefacts: reconciling frames cluster in time (fetch health); C1 is 21 of 33 Brent and one day; one 12-20 rung-frame (-19.5c) pulls the mean by about 0.5c; the proxy's `last` is stale (62% agreement with the tape's aggressor side, 76% on reconciling frames); the perp adjustment assumes pass-through 1 with a fitted delta.
- The same completeness defect affects OVERREACT-816 and `p8-ladder-flow-markout-2026-12-22` (not re-run): their print samples are a partial, fetch-health-selected sample.

## Sources (each opened by the author; the reviewer opens them again)
No web source was opened and none is relied on. Repo and ledger: `FUND.md` section 1 and `roles/_COMMON.md` (paper-only rules); `engine/fees.py` (taker fee `ceil(0.07*C*P*(1-P))`, 100 lots at 0.50 = $1.75); `engine/fetch.py`, `engine/recorder.py`, `engine/adapters/kalshi.py` (how prints and `tape_ts` are fetched and recorded; `fetch.py` advances `tape_ts` to `now - 600` after an empty reply); `config/fund.json` (`trades_max_markets` 160, `recorder.max_markets` 160); `data/snaps`, `data/episodes`, `data/health.json` (only the latest tick's `tape_stats`); `research/ideas/OVERREACT-816.md` and `research/notes/overreact-816-build.py` (prior print-level test and ladder-fit construction); `LESSONS.md`; `ops/requests/P8-recorder-ladder-slots.md`. Kalshi public connector, `get_market` and `get_market_orderbook` on KXBRENTD-26DEC2217-T90 at 2026-12-22 12:37Z: fields listed above (no trade list). Account tools were not called. Scripts and outputs: `research/notes/overreact-827-flow-counts.py/.out.txt`, `overreact-827-flow.py/.out.txt`, `overreact-827-flow.md`.

## Review (source check, 2026-12-22, Head of Research bell B)
VERIFIED WITH CORRECTIONS. No external source is relied on (the author says so); repo/ledger citations are the evidence. I re-ran `overreact-827-flow.py` under `python3 -I`: output byte-identical to the saved `.out.txt`; frozen counts (C1 33, C2 74, C3 19, P3a 486, P3b 313) reproduce. Correction: the cause of the missing prints (`tape_ts` advanced after an empty reply) is a hypothesis, not a finding; the finding is that only about 20% of active rung-frames reconcile with the `vol` delta. Status stays `rejected` (untestable at 1-3c on this tape; re-open conditions as written). A -3c taker net on 33 rung-frames is not evidence against flow in general.

_Renumbered from OVERREACT-827 on 2026-12-22: bell D filed a different idea under that id in the same hour; the files in research/notes keep the original OVERREACT-827 names._
