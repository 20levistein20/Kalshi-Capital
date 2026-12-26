# Silver barrier / ladder settlement source vs the silver perp (P6, 2026-12-26)

Quant P6, answering trader request 1 (`pods/P6/desk/2026-12-26.md`, shifts 08:56Z, 12:56Z, 15:18Z) and the silver
condition of the P6-05 IC. Read-only: public Kalshi connector reads at 15:49-15:50Z, `data/meta/settle_values.json`,
`engine.panel.prints`, `data/cache/perp_candles.json` (last bar 12-26 01:00Z), `data/meta/perp_tape_archive`, recorded
frames via `panel.frames`. Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` was touched.

## 1. What the rules text says (connector `get_market`, 12-26 15:49Z)

| market | rules_primary (window / test) | rules_secondary (source) |
|---|---|---|
| `KXSILVERLOWM-31DEC26-T43` | "If **any one-minute closing price** for silver published by **Pyth - Silver** is strictly below $43 per ounce after 5:20 PM ET on Dec 9, 2026 and before 12 AM ET on Jan 1, 2027, the market resolves to Yes." | "Settlement uses the close of each one-minute candlestick from Pyth - Silver (**Metal.Index.SILVER/USD, feed 3154**). An ounce is a troy ounce. A candle counts if it closes after 5:20 PM ET on Dec 9, 2026 and before 12 AM ET on Jan 1, 2027. The same window applies to every strike." |
| `KXSILVERLOWM-31DEC26-T45` | same text, $45 | same text, feed 3154 |
| `KXSILVERHIGHM-31DEC26-T48` (control) | "strictly above $48", same window | same text, feed 3154 |
| `KXSILVERD-26DEC2817-T42.75` | "If the close price of the 1-minute candlestick for silver on December 28, 2026 at 5:00 PM EST is above 42.75 USD/t.oz, then Yes." | **No source and no feed id.** Only: value rounded to 2 dp; the candle timestamped 4:59 PM closes at 5:00:00 PM; "if no data is published by the specified source agency ... the most recently available published data will be used". The "specified source agency" is not named. |
| `KXGOLDLOWM-31DEC26-T3650` (control) | "any one-minute closing price for gold published by Pyth - Gold strictly below $3,650" | "Pyth - Gold (Metal.Index.1OZGOLD/USD, feed 3712)", same window |

Answers:
- Silver barrier markets (LOWM and HIGHM, every strike seen: T43, T45, T48): source **Pyth - Silver, symbol `Metal.Index.SILVER/USD`, feed id 3154**,
  stated in the text. Test: **ANY single one-minute candle close** inside the window (candles closing after 12-09 17:20 ET = 22:20Z and before
  2027-01-01 00:00 ET = 05:00Z); strict inequality; not a daily value.
- `KXSILVERD` daily ladder: **one** value, the close of the 1-minute candle ending 17:00 ET (22:00Z in December), 2 dp. Its rules text **does not state a
  source or a feed id**; that it is the same Pyth feed 3154 is **not shown by any text I could read**.
  (The ledger's `KXSILVERMON`/`W` texts say the same "close price of the 1-minute candlestick for silver", also no source.)

## 2. What the silver perp says it references (`get_perps_market KXSILVERPERP`, 15:49Z)

- `underlying_ticker` **`Metal.XAG/USD`**; `contract_size` 0.1; `underlying_multiplier` 1.0; `reporting_contract_size` 1000.
  The gold perp (same call): `underlying_ticker` **`Metal.Index.1OZGOLD/USD`**, `contract_size` 0.001.
- **Gold's perp symbol equals the gold LOWM rules symbol (`Metal.Index.1OZGOLD/USD`, feed 3712). Silver's does not: perp `Metal.XAG/USD` vs barrier
  `Metal.Index.SILVER/USD` (3154).** No tool returns a Pyth feed id for the perp, so "same feed id" is **not shown** and the names differ. The perp
  endpoint has no rules text and no "reference source" field beyond `underlying_ticker`.
- Units: quote = underlying x contract_size, so silver price = perp x 10. Check: perp mid 4.2736 (bid 4.2730 / ask 4.2742) = $42.74;
  frozen ref 4.2621 = $42.621; gold 3.6427 x 1000 = $3,642.7 against the gold ref 3.6421.
- Frozen reference: `reference_price` 4.2621, `ts_ms` 1798137899800 = **2026-12-24 18:44:59.8Z**, 45.1 h old at the read. `status` active,
  `halt_sources` [], `settlement_mark_price` 4.2730 (ts 12-26 15:49:49Z, live), `liquidation_mark_price` 4.2731 live. The gold `reference_price` is live (ts 12-26 15:50:03Z). So
  only silver's ref is stale; the marks and book are live. The perp mid is $42.73 vs the frozen ref $42.62 (+26 bp).

## 3. Does the perp track the KXSILVERD print?

Prints: `panel.prints(data)` has 71 KXSILVERD events (67 from Kalshi's history, 4 recorded; latest finalized
`KXSILVERD-26DEC2413` = 42.62, close 12-24 18:45:00Z, n 20 rungs; 12-21 42.10, 12-22 41.58, 12-23 42.11). Nothing since 12-24 (12-25 holiday, 12-28 event still open).

**(a) Perp hourly candle close at the settle minute** (candle stamped close-1h, close x 10) minus the print. Candles start 11-26 02:00Z, so the
prints with a candle on the settle hour are n = 15 (12 history, 3 ledger); 12-24 closed at 18:45Z, mid-candle, and is excluded here.

| event | print | perp 1h close | diff $ | bp |
|---|---|---|---|---|
| 11-30 | 42.99 | 43.002 | +0.012 | +2.8 |
| 12-01 | 43.18 | 43.233 | +0.053 | +12.3 |
| 12-02 | 44.53 | 44.610 | +0.080 | +18.0 |
| 12-03 | 45.93 | 46.052 | +0.122 | +26.6 |
| 12-07 | 45.31 | 45.325 | +0.015 | +3.3 |
| 12-08 | 45.09 | 45.162 | +0.072 | +16.0 |
| 12-09 | 47.00 | 47.146 | +0.146 | +31.1 |
| 12-10 | 43.14 | 43.573 | +0.433 | +100.4 |
| 12-14 | 41.96 | 41.877 | -0.083 | -19.8 |
| 12-15 | 42.78 | 42.792 | +0.012 | +2.8 |
| 12-16 | 42.40 | 42.392 | -0.008 | -1.9 |
| 12-17 | 43.41 | 43.530 | +0.120 | +27.6 |
| 12-21 | 42.10 | 42.005 | -0.095 | -22.6 |
| 12-22 | 41.58 | 41.474 | -0.106 | -25.5 |
| 12-23 | 42.11 | 42.017 | -0.093 | -22.1 |

n = 15: mean +$0.045 (+9.9 bp), median +$0.015 (+3.3 bp), sd $0.136, mean |diff| $0.097 (22.2 bp), max |diff| $0.433 (100 bp, 12-10). Without 12-10 (n = 14):
mean +$0.018 (+3.5 bp), median +$0.013, sd $0.086, mean |diff| $0.073 (16.6 bp), max 31 bp. The three recorded events all sit 22-26 bp BELOW the print
(mean -$0.098, -23.4 bp), the history months mostly above it; I do not claim a bias, n is small and the sign changed. The median 1-hour perp range is 51 bp, so the
candle close is a noisy point estimate of the 22:00Z minute: it tracks the print to within about one hourly range, not tighter. The perp trades through the 22:00-23:00Z break; the print is the index at one minute.

**(b) The perp's own `ref` field against the print** (recorded frames, `perps["P:KXSILVERPERP"]["ref"]` x 10; these frames are 3.5-24 min AFTER the settle minute, when the metals session
has paused, so the ref is a stopped value):

| event | print | ref x10 (frame dt after close) | diff $ |
|---|---|---|---|
| 12-21 | 42.10 | 42.100 (+18 min) | 0.000 |
| 12-22 | 41.58 | 41.583 (+24 min) | +0.003 |
| 12-23 | 42.11 | 42.105 (+23 min) | -0.005 |
| 12-24 | 42.62 | 42.621 (+3.5 min; tape: ref 42.620 at 18:44:29Z, 42.621 from 18:46:29Z) | +0.001 |

n = 4, all within $0.005 (1.2 bp) of the 2-dp print, while the perp mid sat 0.7c to 5.6c from the print at the same frames (12-21 +0.007, 12-22 +0.033, 12-23 -0.016, 12-24 +0.056; mid = (bid+ask)/2 x 10). The 12-24 case is the cleanest: the ref moved with the live tape until 18:44:59.8Z and froze at 42.621, the
print for the candle that closed at 18:45:00Z. **The perp's reference value equals the KXSILVERD print in 4 of 4 settles to within rounding, and it stopped updating at the minute the 12-24 ladder closed.** That is
evidence that the ref and the ladder print come from the same price source; it is not proof that the source is Pyth feed 3154 (the perp calls it `Metal.XAG/USD`), and 4 points are a small sample.

## 4. The bot's triggered rule on the silver strikes (hourly perp CLOSE at or beyond strike x (1 - 1.0%), closes only, bars stamped after open+60 s; `strategies/p6_metals/p6_triggered_barrier_gold.py` rule, silver perp x 10)

Candles 12-09 23:00Z to 12-26 01:00Z, n = 383 hourly closes (the cache is 15 h old; live spot 42.73 is above the lowest close). **Minimum hourly close this month: 40.804 (12-23 14:00Z)**; lowest wick 40.711.

| strike | threshold (x 0.99) | triggered | closes <= threshold | first | closes < strike | deepest close under strike |
|---|---|---|---|---|---|---|
| T43 | 42.570 | YES | 120 | 12-11 03:00Z | 257 | 5.11% |
| T44 | 43.560 | YES | 301 | 12-10 22:00Z | 360 | 7.26% |
| T45 | 44.550 | YES | 367 | 12-10 16:00Z | 367 | 9.32% |
| T46 | 45.540 | YES | 373 | 12-10 02:00Z | 380 | 11.30% |
| T47 | 46.530 | YES | 380 | 12-10 02:00Z | 383 | 13.18% |

Matches the 12-26 08:56Z and 12:56Z trader arithmetic. Silver's perp-vs-print gap (max 31 bp in the 14 non-outlier events, 100 bp once) is far smaller than the 5.11% cushion at T43.
Independent of the perp, the **KXSILVERD prints themselves** sit below all five strikes on seven post-window days (12-14 41.96, 12-15 42.78, 12-16 42.40, 12-21 42.10, 12-22 41.58, 12-23 42.11, 12-24 42.62); IF the ladder uses the same
feed as the barrier markets (not stated), a $43 close alone would already trigger T43. Direct tie of the prints to the barrier feed is the part still open.

## What this does and does not settle

- Stated in text: silver barrier source = Pyth - Silver, `Metal.Index.SILVER/USD`, feed 3154, any one-minute close in the window. Not stated: any source or id for KXSILVERD; any feed id for the perp.
- The perp names `Metal.XAG/USD`, the barrier names `Metal.Index.SILVER/USD`. For gold the two names are identical. The IC already kept silver out of the seat for lack of a tie; the names differ, so that stays right until a silver barrier settles or Kalshi states the perp's feed.
- Empirical: perp `ref` = ladder print to $0.005 (n = 4); the perp's hourly close is within about $0.1 (22 bp mean |diff|, n = 15) of the print. Both support the claim "same market", neither is a feed id.
- The frozen ref is a perp-reference problem, not a ladder one: the perp ref stopped at 12-24 18:44:59.8Z, the ladder event closed at 18:45:00Z, and it has not restarted in 45 h (gold's did). If the silver ref reads `Metal.XAG/USD` and that feed is session-bound, then `Metal.Index.SILVER/USD` may behave differently over the holiday; nothing I can read shows either.
- A cheap decisive test exists and is outside what the connector shows: the 12-31 settlement of `KXSILVERLOWM`, or `KXSILVERD-26DEC2817` at 22:00Z on 12-28 (print vs ref/mid), would add the first post-freeze point. Until then, silver rules read the perp mid (as P6-04 does), not `ref`.

## Correction (PM P6, bell E, 2026-12-26 23:5xZ): section 3(a) is aligned one hour early
`perp_candles` rows are stamped at the bar END. Section 3(a) took the candle ending an hour before the settle minute. Re-run by me with `engine.panel.prints` and `panel.perp_candles` (python3 -I), all 61 KXSILVERD events that have a perp candle, perp close x 10 against the print, by offset from the close hour: -1 h mean |diff| 22.8 bp (max 247); **0 h mean |diff| 5.0 bp (max 31.3)**; +1 h 8.8 bp (max 43). Offset 0 is the right one. So the perp tracks the ladder print to about 5 bp on average and 31 bp at worst over 61 closes, not 22 bp and 100 bp. The 5.1% cushion over KXSILVERLOWM T43 is unchanged; the feed-id tie (perp `Metal.XAG/USD` vs barrier feed 3154) is still not shown by any text. First pointed out by the PM's investment-committee subagent, then reproduced.
