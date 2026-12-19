# P1-05: transcript base-rate marks for the live book (2026-12-15 01:10–01:20 UTC)

**Why.** P1-05's fair is `max(y/2, y − 0.02)`, which is derived from the Kalshi price itself, so its "edge at fill" just restates
the 2pp over-pricing assumption. This applies the W50 King-letter rule ("price every fill against a reference Kalshi
didn't set") to the mention book. The reference is how often the company's own speakers (management or the operator; analysts don't count, per the rules)
actually said the word in the last 6 earnings calls.

**Method.** We used 3 opus researchers and WebFetch to read full transcripts (stockanalysis, Nike IR PDFs, Fool, roic, alphastreet, Benzinga).
Each researcher quoted every match with its speaker. Caveat: the shell proxy blocked raw downloads, so the counts are the fetch-model's reads, not our own grep.
Where a second source existed, they agreed. **PM spot-checks (re-fetched):** BB Sep 24 2026 has no tariff, Amazon or Hailo. CCL Sep 29 2026
has "oil" once, from analyst Wieczynski. Both match the researchers. Kalshi quotes are from public `get_event_odds`/`get_market` at 01:10Z.

| leg | our exposure | Kalshi YES bid/ask | mgmt/operator base rate (last 6 calls) | researcher P(YES) | verdict |
|---|---|---|---|---|---|
| NKE-26DEC17 "Direct to Consumer / DTC" | hold 4 NO @.80; rest 11 @.80 (fair .18) | 19/20 | 1/6 (Mar 2026, echoing an analyst's DTC question). Nike says "NIKE Direct" (does not count), and the Q1 FY27 call dropped the channel walk | ~13% | good, modest (fair NO ~.87 vs .80) |
| CCL-26DEC18 "Oil" | hold 14 NO @.87 | 10/14 | 0/6 (0/8 incl. the 2022 $100-oil calls); management says "fuel". Analysts said "oil" in 2/6 | ~5% | good (fair NO ~.95) |
| BB-26DEC17 "Tariff" | hold 3 NO @.86; rest 11 @.86 (fair .12) | 11/15 | 2/6 (0/4 in the last four; the 2025 calls had it). The Sep 2026 call said "trade tensions" during a live US–Canada tariff fight | ~11% | **marginal** (~2–3c before fees) |
| BB-26DEC17 "Amazon" | rest 11 @.92 (fair .06) | ~3/9 | 1/6 (an incidental conference-panel mention, Apr 2026). BB says "AWS", which doesn't count | ~5% | marginal-good (~3c) |
| BB-26DEC17 "Hailo" | rest 13 @.93 (fair .05) | 5/7 | 0/6 (0/8), including the first call after the Aug 27 QNX–Hailo announcement | ~3% | good (~4c) |
| KMX-26DEC17 "Sierra" (AI voice vendor; PR Aug 6 2026) | rest 12 @.84 (fair .14) | 15/16 | 0/6. The Sep 29 call described the AI voice rollout at length without naming the vendor | ~5% | good (fair NO ~.95) |

**Reading.** On all six legs the outside reference sits *at or below* the Kalshi YES price, never above. That is the
favourite-longshot direction the mandate bets on. The bot's own fair (y − 2pp) is conservative relative to the base rate on 5/6 legs
(CCL, KMX, NKE, Amazon, Hailo by 4–8pp) and about right on Tariff. The common risk is the same mechanism on every leg: **an analyst says the
word and management echoes it** (NKE Mar 2026 is the one observed case; CCL analysts already say "oil"). Transcripts can also
mislabel speakers (Fool's NKE Q3 copy did), and Kalshi settles from the video.

**Limits.** These are base rates from n=6 calls each, not a calibration of Kalshi mention prices (P1-05 has 4 settled
legs). They tell us whether the current book is mispriced against what was said before. They do not prove the bot's
2pp rule holds in general. Correlation: the CIO already flags P1-05 and P2-03 as both short YES on NKE/KMX/BB/CCL. This audit
says the shared names are, if anything, priced rich on YES. That still leaves one-call concentration (BB carries 4 legs on one call).

**Decision.** Keep P1-05, no change (logged). Next: after Dec 17–18 settle, add these six rows' results to a
`mention_marks.csv` (leg, entry, base rate, researcher P, result). Score the bot on whether the base-rate side wins, not only on P&L.
