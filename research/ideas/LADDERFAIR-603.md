---
id: LADDERFAIR-603
title: Silver daily/weekly ladders (KXSILVERD, KXSILVERW) priced off the silver perp with a weekday-only, horizon-matched vol; conservative maker-first variant
family: ladderfair
desk: P6
mandate: P6
author: "quant P6 (sonnet subagent)"
status: open
claimed_by: null
created: 2026-12-20
---

## Hypothesis
KXSILVERD (daily, 5pm ET close, $0.25 strikes) and KXSILVERW (weekly, Thursday 1:45pm ET) rungs are quoted by a
few resting clips (sizes 40 / 500 at the touch) plus round-strike retail flow. The silver perp (same Pyth silver
index, 1-2 bp book) gives the live level; a lognormal on TRADING time, with a vol estimated from consecutive
weekday hourly candles only, gives a fair for every rung. A rung is bought only when its edge survives the vol
band x0.8 .. x1.2 around the estimate (and around a second, horizon-matched estimate), so it is a bet that the
ladder's vol is out of line with silver's, not a bet on one vol number.

**Honest first finding: today the ladder is NOT shown to be mispriced.** The numbers (below) say the ladder's
implied vol sits on the last-7-day realised vol and on the 17:00 ET close-to-close vol, and below only the
30-day hourly vol, which has been decaying. The bot is therefore built as the conservative variant: it
rests post-only bids at the robust fair less 3c (maker fee is 0 on this series) and takes only an
edge of 4c+ at the worst corner of the vol band. It will often be idle; that is by design and is the main risk
to the bot (see Kill condition).

## Mechanism (why the edge would exist and who is on the other side)
Counterparty: the ladder's resting liquidity providers (the 40/500-contract clips at the touch) and retail
round-strike flow. They would keep paying only if their vol input lags a regime change: silver's vol has
moved from 0.80 (first 10 days of the 30-day window) to 0.63 to 0.57 and 0.44 (last 7 days), so a ladder quoted
on a slower-moving vol is cheap on the wings when vol re-expands and rich when it compresses. The perp is the
faster, independent price for the LEVEL (it is not set by the ladder). The edge is conditional on a vol
disagreement that survives +/-20%; at the last tick it did not exist (ladder IV 0.447 vs bot vol 0.555 -> band
0.44 .. 0.67 contains the ladder). No claim that retail is "wrong" is made without a settled sample.

## Markets and data
- Series (exact match on `m.series`): KXSILVERD, KXSILVERW. Perp: KXSILVERPERP (underlying $/oz = ref / cs, cs 0.1).
- Settlement: Pyth silver close at 5pm ET (daily) / 1:45pm ET Thursday (weekly); the perp reference is the same
  silver index family, but basis at the close is a risk, not an edge (not measured here).
- Data: `ctx.perp_hist(KXSILVERPERP, 'mid', 'hourly', und=True)` (30 days). ONLY steps that are exactly 1 h apart
  and whose span does not touch the weekend closure (Fri 22:00 to Sun 23:00 UTC, under either timestamp
  convention: candle ts is the open time, stitched bars carry the close time) enter the estimate. Vol =
  0.5 x (last 7 days) + 0.5 x (30 days), annualised per trading hour (x8760), clamped to [0.15, 1.2].
  A second, horizon-matched vol (log returns over the rung's own trading-hours horizon, rounded to 6 h, >= 48 windows)
  is used for rungs with >= 12 trading hours left; the band is min(vols) x0.8 .. max(vols) x1.2.
- Trading-time clock: T = (close - now - weekend closure seconds) / 365 d. No orders at all inside the closure
  (the perp quotes but its reference index is stale/flat; the ladder re-priced at the Sunday reopen).
- Guards: skip a rung when |fair - rung mid| > 15c (logged); skip when edge > 12c (logged); skip when perp
  spread > 15 bp or |mid - ref| > 40 bp; need >= 120 weekday hourly steps of history.
- Clock: slow (30 min). The ladder is a terminal distribution; 2-minute ticks add nothing at this edge size.

## Measurements (all from the repo ledger; commands at the end)
Ladder book, last snapshot (Sun 23:30 UTC, perp ref 43.267, daily close Mon 22:00 UTC = 22.5 trading h):
- Daily event: 11 two-sided rungs plus 1 one-sided (the recorder drops vol24 == 0 rungs; 4 two-sided rungs at 23:36 Sat rising to 11), spread
  1c on 5 rungs, 2c on 3, 3c on 2 near-money rungs, 4c on the 45.50 wing; touch depth 40 or 500 contracts on most
  rungs (1-4 on some touches); vol24 per rung 18 to 3,350 (43.00 rung 3,350), OI 60 to 2,705.
- Weekly event: only 2 rungs recorded (41.99 and 43.99; vol24 54 and 522), spread 1c and 2c, depth 254-1,502.
- Ladder-implied vol (one vol fitted to rung mids in [5c,95c] against the perp ref): trading-time basis
  0.39-0.47 across the 46 weekend snapshots (ref stale at 42.895), 0.434 at 22:59 and 0.447 at 23:30 after the reopen
  (rmse 1.8c); calendar basis 0.30-0.40 on the weekend snapshots (they converge once the market is open). Per-rung
  IV at 23:30: 0.37 (43.00) to 0.53 (43.50) on the daily; 0.36-0.38 on the weekly (T = 91 trading h; 2 rungs).
- Candle-realised vol (silver, 30 days of hourly candles, annualised per elapsed hour): weekday steps 0.662
  (n 489), weekend-closure steps 0.191 (n 222), all hours 0.560; last 7 days weekday 0.442 (n 117), last 14 days
  0.556; first/second/third 10-day blocks 0.80 / 0.63 / 0.57.
- Horizon term structure (trading-time, overlapping windows): 1 h 0.665, 4 h 0.694, 24 h 0.633, 48 h 0.565, 96 h 0.363
  (n 92 windows, about 6 independent: weak). 17:00 ET close-to-close weekday sd 2.78% (n 29) = 0.442 annualised.
- So: ladder IV 0.45 ~ 7-day vol 0.44 ~ close-to-close 0.44; 30-day hourly 0.66 is the only measure the ladder
  disagrees with, and it is the one that is decaying. The weekly's 0.37 is close to the 96 h realised 0.36.
- Gold comparison (same script): weekday 0.348, weekend 0.108, last 7 days 0.249, close-to-close 0.233.

Edge table at the last snapshot (best taker edge after fee at the worst corner of the band, vol 0.555 with the
horizon band): none positive. Best was weekly 41.99 NO at about +1c before the horizon-matched vol was added; after
it, none. At vol 0.445 (7-day) none either. The bot therefore posted one maker bid (23 NO at 0.18 on the 42.50 rung).

## Expected edge net of fees and spread, and capacity
Fee: taker `ceil(0.07*C*P*(1-P))` with this series' multiplier 1.0 (`fee = ['k', 1.0, 0]`; maker flag 0 = NO maker fee).
`ctx.cost_per` at a 100-lot: 0.63c at 10c or 90c, 1.12c at 20c, 1.47c at 30c, 1.75c at 50c; a 1-lot rounds
up to 1-2c. Taker hurdle = ask + fee + 4c edge at the worst corner of the vol band, i.e. about 5.5-6c from
the fair at 50c, versus a 1-3c quoted spread. A taker edge of that size needs the ladder IV outside the band
by more than about 25% of vol on near-money rungs: not seen in this sample. Maker bid: at (worst-corner fair
- 3c), no fee, never crossing the ask; fills happen only on a print at or through the price, each print
counts at 50%, and the fill is selected for the moment the underlying moved against the rung (LESSONS: maker
adverse selection, P3-02), which the 3c margin and the corner-fair are meant to pay for; markout is the test.
Capacity: event cap $500 (band 0-800) x size_mult, 0.25 Kelly of equity, 90% of market_loss: tens of contracts
per rung; the book is 40-500 per clip. The whole ladder is ONE subject (event cap counted across rungs).

## Parameter variants tested (pre-declared; at most 3 besides the default; ALL listed)
Run of `python3 scripts/backtest.py strategies/p6_metals/p6_silver_ladder_fair.py [--params ...]`: every one prints
`snaps: 48 steps, pnl 0.0 (0.0), ... fills 0 ... out-of-sample half: pnl 0.0 ... fills 0` and the same for sim#0, sim#1
and candles (candles mode has no ladder markets). The snaps mode gives the bot only ~24 h of bars (the backtester
sandbox has no candle cache), so the bot's 120-step history guard keeps it out: this run proves plumbing only.
To see what the bot WOULD post with the real 30-day candles, `research/notes/code/silver_replay_with_candles.py`
replays the same 48 snapshots with the candle cache copied in (candles end 12-19 23:00 UTC, before the first
snapshot: no look-ahead). Only the final snapshot (Sun 23:30 UTC) is inside trading hours, the earlier 46 are
weekend closure (the bot stands aside by design) and no ladder event has settled yet, so NO settled trade, no
fill and no edge number exists for any variant.

| variant | params | bot vol at last tick | replay result (candles seeded) | official backtest snaps |
|---|---|---|---|---|
| default | edge_min 0.04, maker_edge 0.03, vol_bump 0.2, vol_blend 0.5 | 0.555 | 1 resting maker bid (23 NO @0.18, 42.50 rung), 0 fills | 0 fills, pnl 0.0 |
| A looser edge | edge_min 0.03, maker_edge 0.02 | 0.555 | 1 resting bid (21 NO @0.19, 42.50 rung), 0 fills | 0 fills, pnl 0.0 |
| B narrower vol band | vol_bump 0.1 | 0.555 | 6 resting bids (NO 43.00 @0.37, 43.25 @0.46, 42.75 @0.28, 42.50 @0.19, 42.25 @0.14; YES 44.00 @0.21), 0 fills | 0 fills, pnl 0.0 |
| C 7-day vol only | vol_blend 1.0 | 0.444 | 0 orders (ladder IV 0.447 = bot vol) | 0 fills, pnl 0.0 |

Reading: no variant has a measured edge. Variant C is the clearest: when the bot uses the 7-day vol the ladder is
fairly priced and it posts nothing. The default and A/B only differ in how much of the 30-day vol (0.66) they
trust. A variant is not "better" on these numbers; none can be ranked without settled outcomes.

## Kill condition (pre-declared)
1. After 40 settled ladder trades (fills, makers included), mean realised edge at fill versus outcome below
   +1c per contract, or net P&L after fees below 0 after 21 days: kill.
2. Markout: if the mean 30-minute and 2-hour markout of maker fills (rung mid vs fill price, against the perp-implied
   fair at that time) is below -1c on 20+ fills: kill (adverse selection beats the 3c margin).
3. Idle: the fund's locked idle rule retires a bot with no fills for 5 days; if by 2026-12-27 there are 0 fills AND the
   median |ladder IV (fitted per tick) - bot vol| stays inside 20% of the bot vol, the ladder is fairly priced and the
   bot should be retired rather than loosened (do not widen edge_min or the vol band to buy fills).
4. Model error alarm: any booked edge at fill above 8c is a bug (cap is 12c in code and logged); a persistent
   (model fair - ladder mid) mean beyond +/-6c over 10 events means the vol/level input is wrong: pull the quote.

## Risks and failure modes
- This repeats the failure P6-01 hit (gold ladder bot, vol 12% from ~49 weekend-flat bars; booked 10-13c "edge"
  that was a model error; LESSONS: a booked edge several times the usual one is a stale input or model error).
  Guards here: weekday consecutive hourly steps only, weekend excluded from both vol and T, band x0.8/x1.2, 15c gap
  cap, 12c edge cap, no orders in the closure.
- Hourly-scaled vol (0.66) overstates multi-hour horizons relative to the 24 h / close-to-close measures (0.63 /
  0.44) and the 96 h (0.36): the second, horizon-matched vol and the two-sided band are the guard; the 96 h number
  rests on ~6 independent windows and the 30-day sample is a single regime.
- Ladder and perp settle off different timestamps/feeds (Pyth 5pm ET close vs the perp's index; basis not
  measured here); there is no perp delta hedge; thin ladder (2 weekly rungs recorded) and the recorder drops
  vol24 == 0 rungs, so a rung that is untraded does not appear (selection).
- Maker bids sit behind 40-500 clips; fills are selected for adverse moves (markout is the kill test).
- Backtest cannot judge this bot: no settled silver ladder in the ledger, 46 of 48 snapshots are in the closure,
  and backtest.py's sandbox lacks the candle cache. Gold's sibling bot (P6-01) has the same limitation.
- Event days (PCE/GDP Dec 23 9:30am ET is a listed KXSILVEREVENT) move silver vol; the bot has no event calendar
  (not needed for the daily if the vol band holds, but the Dec 23-24 weekly rungs span it).

## Sources
No external source was opened for this idea. All numbers come from this repo's synced ledger (`data/snaps/*/*.json.gz`,
`data/cache/perp_candles.json`) and the repo notes `research/notes/commodity-universe-2026-12-19.md`, `LESSONS.md`,
`STRATEGY_GUIDE.md`. The first-hand finding on the gold bot's 12% vol was given by the lead (not independently
re-measured here beyond the gold candle vol in the same script: weekday 0.348, last 7 days 0.249).

Reproduce:
- `python3 research/notes/code/silver_ladder_vol.py` (candle vol, horizon term structure, per-snapshot ladder IV)
- `python3 scripts/admit.py strategies/p6_metals/p6_silver_ladder_fair.py` (SHIP)
- `python3 scripts/backtest.py strategies/p6_metals/p6_silver_ladder_fair.py [--params '{"edge_min":0.03,"maker_edge":0.02}' | '{"vol_bump":0.1}' | '{"vol_blend":1.0}']`
- `python3 research/notes/code/silver_replay_with_candles.py strategies/p6_metals/p6_silver_ladder_fair.py ['{...}']`
