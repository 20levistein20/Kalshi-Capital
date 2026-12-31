---
id: HORMUZ-701
title: Weekly Hormuz transit-count ladder: buy the rungs the count has cleared (YES 85-97c) a day before the week ends
family: NEW:weekfav
desk: P7
mandate: P7
author: Quant P7
status: open
claimed_by: null
created: 2026-12-30
---

## Hypothesis
UNPROVEN. Registered for a hold-out look; no seat. On KXHORMUZWEEKLY ('more than K transit calls in the week') the rungs the count has already cleared, YES mid 85-97c at 26 to 20 hours before the end of the named
week, are under-priced favourites: the ladder is quoted for the whole week's range and is too wide for the move left in the last day. Taking YES at the ask on them and holding to settlement earned about +6.1c a
contract net of fee over 14 in-sample weeks with no loss on the desk's first read (loss-rate bound 19%, break-even loss rate 6.2%). The bot file's own replay on the same candles shows one lost week (below), so the
"0 lost" is not robust to the rung chosen. Size claim limited to in-sample hourly candle quotes: no displayed size exists in them (the replay ASSUMES 20 contracts a side).

## Mechanism (why the edge exists and who is on the other side)
Untested. Candidate: the other side is retail and makers pricing the week's full range off the last print, not the hours left; makers keep a wide ask on thin weekly books and the favourite earns it back. If the
displayed ask is not there, or the quotes are stale hourly closes (8 of 17 history fills were on an hour in which the rung did not trade), the mechanism is a data artefact. Fair in the bot is the rung's
leave-one-out monotone (PAV) ladder fit, about the mid by construction: it makes no claim that the edge exists, so the stated edge at fill is about -fee and the evidence is the outcome only.

## Markets and data
- KXHORMUZWEEKLY only (settles on the PortWatch count; the PortWatch daily series is never fetched). Close read from the ticker (end of the named week, UTC), not the venue `close` (about 2.5 days later).
- Hourly history candles (`panel.history_frames`, in-sample window only, never holdout) and the recorded frames (2 events, 2026-12-27 on).
- Bot: `strategies/p7_industrial/p7_hormuz_week_fav.py`, gate SHIP (full run, hash in `research/gate/p7_hormuz_week_fav.json`). Clock slow (30 min): the window is 6 hours wide.

## Expected edge net of fees and spread, and capacity
Taker fee on a 100 lot is 0.74c a contract at 88c, 0.46c at 93c, 0.27c at 96c. A win pays 100 - ask - fee, about +3 to +11c; a loss costs ask + fee, about -88 to -97c, so break-even loss rate is 6 to 11% by rung,
6.2% at the sample's mean. In-sample (bot replay, `--mode history`, default params): 15 close days, 14 won, 1 lost, net 2.09 on the assumed 20-contract books, mean 0.14, t 0.21, the best week 103% of the
profit; the lost week is the one-rung T20 favourite bought at 0.90 to 0.93 in the early-October week. Capacity: unknown. Recorded books held 6,943 contracts displayed at the one fill (150 taken, 2%), on 1 event.
Sizing in the file: at most 2 rungs per event, worst-case loss budget $250 a week (2.5% of a $10,000 slot) and inside 0.9 of the market and subject limits, at most 150 contracts, once per event, no add.

## Kill condition (pre-declared)
Dead at the first losing week-event (a bought favourite settles NO) once the bot is live, or at two lost favourites in different weeks, or if the median displayed size at the ask is under 10 contracts in half of
the bets. No seat before the hold-out look is run and clears, 20 independent close days are scored, and the replay verdict is no longer 'not evidence yet'.

## Risks and failure modes
- One loss already shows in the same candles (the early-October week) under the ticker-dated close; 'no loss yet' is a property of which rung and which close, not a measured rate. A different rung choice (one rung a
  week) shows 0 lost of 15 (mean +0.71, t 8.7) and two other parameter variants show 1 lost: a rung-selection effect on 15 weeks, not evidence.
- Nested rungs of one week are one bet: n_eff is the number of weeks (15 to 17). Candle quotes may be stale; sizes are assumed. 24+ cells looked at by the desk before this one (LESSONS: P7-01, P8-05).
- Fair about equals the mid: the bot cannot show 'edge at fill' and the risk gate sees no positive stated edge; the case rests on settlement outcomes alone.
- The weekly count has few calls (12 to 35) and the venue settles on an IMF PortWatch revision: a settlement dispute is a loss the model cannot see.

## Sources (each opened by the author)
- Own ledger reads only: `panel.history_frames`, `panel.outcomes`, recorded frames; replay lines in `research/backtests/p7_hormuz_week_fav.json`. Parameter variants tried (history mode, same series): `mid_lo` 0.90
  (13 close days, 12 won, 1 lost, net -1.75, verdict LOSES); `max_rungs` 1 (15 close days, 15 won, net +10.60, not evidence yet); `mid_hi` 0.95 with `max_ask` 0.95 (13 close days, 12 won, 1 lost, net +1.08).
