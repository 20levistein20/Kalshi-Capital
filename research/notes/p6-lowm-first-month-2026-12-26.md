# P6: KXGOLDLOWM has no settled month to test the YES-always reading against; the trigger check on recorded perp candles, 2026-12-26

Quant P6, bell A (claim quant:P6:2026122620). Measurement shift, no bot built or seated. Closes the open item in the 12-26 PM/quant notes ("no LOWM/HIGHM month has ever settled, n = 0").

## 1. n = 0 is structural, not a gap in the ledger
- Connector public reads, 12-26 20:10Z: `get_market KXGOLDLOWM-31DEC26-T3650` has `metadata_updated_at` 2026-12-09T22:20:01Z and rule window "after 5:20 PM ET on Dec 9, 2026 and before 12 AM ET on Jan 1, 2027": the December event is the series' FIRST month, and its window opens on the launch day (17:20 ET = 22:20Z).
- `get_event_odds` returns HTTP 404 for the 30-Nov-26 event of KXGOLDLOWM, KXGOLDHIGHM, KXSILVERLOWM and KXCOPPERLOWM (the 31DEC26 naming gives 30NOV26 for November). A 404 does not prove that no November event ever existed (the API may not serve closed events), so I say "no earlier month found", not "none exists". `search_markets` for the series returns only the 31DEC26 events.
- Consequence: the "YES once triggered" reading of the rule cannot be checked on a settled month before 2027-01-01 00:00 ET. It is the rule text (`rules_primary`: any one-minute close of Pyth Metal.Index.1OZGOLD/USD, feed 3712, STRICTLY below the strike in the window resolves YES) plus the fact that the price has been under the strike, nothing else. P6-05's break-even P(NO) of 4% (follow-the-bid note) is still an assumption about settlement mechanics, not a measured rate.

## 2. Trigger check on the recorded perp (read-only, `research/notes/code/p6_lowm_trigger_check.py`, reproduces the trader's 12-26 numbers)
Hourly GOLD perp candles ending after 2026-12-09 22:20Z: 384. Lowest hourly close 3,572.7 (ts_end 1797944400); lowest hourly low 3,505.0 (ts_end 1798066800).

| strike | min hourly close, % under strike | min hourly low, % under strike |
|---|---|---|
| T3650 | 2.12% | 3.97% |
| T3700 | 3.44% | 5.27% |
| T3750 | 4.73% | 6.53% |
| T3800 | 5.98% | 7.76% |

What this does and does not show: the perp is not the settlement feed (Pyth gold index); it is a PROXY. The perp-to-print gap has been measured at a few bp to tens of bp (`p6_gold_settlement_basis.py`, silver feed-tie note), the smallest cushion above is 212 bp on a hourly CLOSE (a one-minute close can only be lower or higher than the hourly one by the intra-hour range, and the hourly low is 397 bp under), so a basis of the observed size cannot flip T3650 and the others; a basis of 2% could. I did not open the Pyth feed itself (the shell cannot reach it), so "triggered on the settlement feed" stays an inference from the perp. Condition at risk: a feed outage or a different print source, not market direction.

## 3. What this changes
Nothing in the seat. P6-05's worst case stays $115.50, its expected value stays about $0-2, its fill probability stays low (1.77 expected fills in 5 days). The scoring plan stands: 12-31 22:00Z settle -> after 2027-01-01 00:00 ET read the four results. If all four resolve YES that is the first n = 1 month for the rule (one month, one series: still one observation, not a rate).
