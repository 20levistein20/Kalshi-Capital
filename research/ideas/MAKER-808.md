---
id: MAKER-808
title: Post-only perp quoting and fee-structure execution edges (REJECTED, null note: perp maker proxy negative at 2 bps, fee rounding 0.4% of fees, zero-maker-fee already measured; one engine-dependent re-open condition)
family: maker
desk: P8
mandate: P8
author: Researcher (maker)
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
After MAKER-801..807 (ladder makers, AAA, lead-lag, crossed ladders: not re-tested here), four execution angles were left open. Tested on the ledger, none survives:
(a) A post-only quote at the touch on the Kalshi perps earns more than the 2 bps maker fee after adverse selection, because the paper taker fee (12 bps/fill) and spread make perps the dearest venue in the fund.
(b) Series where the maker fee is zero (thin ladders with no competition) give a structural edge.
(c) The hour around a scheduled EIA print is where stale quotes are picked off, so withdrawing or crossing early is worth money.
(d) The per-fill `ceil` to the cent makes some price levels or clip sizes materially cheaper to trade.
Verdict: (a) negative on every one of 11 perps in the recorded tape, and the paper broker cannot post to perps at all; (b) is arithmetic that MAKER-803/806 already measured; (c) is untestable on the ledger (no Wednesday frame exists) and is already a LESSONS rule; (d) is 0.4% of fees. Nothing to seat. Re-open only on the engine condition in the Kill section.

## Mechanism (why the edge would exist and who is on the other side)
The counterparty an (a) maker needs is the perp taker who pays 12 bps plus half the spread to cross. Kalshi's 24 h taker volume on aluminum is 49,619.77 contracts long vs 60,625.90 short (connector, 2026-12-22T03:30Z), so flow exists on both sides. The recorded tape says that taker is not the payer at the horizons a 30-minute bot can use: after a quote is traded through, the mid keeps going the taker's way.
- Touch-fill proxy (script A, section B), all 11 perps: a bid at bid_i (or ask at ask_i) is counted filled when the next 2-minute row shows price traded strictly through it (`ask <= our bid` or `last < our bid`: certain whatever the queue). Through-fills happen in 20.1% (aluminum) to 46.9% (WTI) of quote-intervals, so fill probability is not the problem. The problem is what follows: mean markout 6 min after the quote row, long from the quote price, is +0.27 to -5.51 bps (aluminum +0.27, Brent -1.98, gold -3.00, HH gas -5.51, silver -4.99, WTI -3.54) against a captured half-spread of 0.48 (gold) to 3.66 bps (diesel). After the 2 bps maker fee the net is negative on all 11 at both 6 min (-1.73 aluminum to -7.51 HH gas) and 32 min (-2.13 aluminum to -9.16 HH gas). mk0 (mid at the fill row) is negative by construction because the fill is defined by a price move; the 6- and 32-minute columns are the information.
- The one bucket that is positive is the widest quoted spread (> 10 bps, section D): 122 through-fills, net +0.69 bps at 32 min and -3.39 at 6 min. These are overlapping 2-minute intervals from one 24 h path per perp (mostly diesel/RBOB), so it is a sign, not a finding.
- So a passive perp quote earns the half-spread and returns it to informed or trend-following takers. This is the same pattern as the ladder note (`p8-ladder-flow-markout-2026-12-22.md`: -2.9c at the next-frame mid).
(b) The ledger's own series table shows no commodity-category series with a maker fee (script C: 167 Commodities series, 0 with a maker fee; of the 76 universe series only KXAAAGASM, `quadratic_with_maker_fees`). Zero maker fee is a given on all six P8 ladders, and MAKER-803/806 already measured that it does not create the counterparty.
(c) Candle data says the event hour is bigger but not extreme: the 15:00Z hourly candle range on the last four Wednesdays is 1.89, 1.97, 1.11, 1.22 times the same-day 13-20Z median (WTI; median 1.55) and 1.83, 1.75, 1.31, 0.82 (Brent; median 1.53); HH gas on the last four Thursdays 1.70, 1.62, 1.35, 2.84 (median 1.66). That justifies the existing rule (pull quotes before a scheduled print: LESSONS "Decision time"), not a new edge, and the ledger has no frame at or after an EIA release (data starts Saturday 12-19 23:36Z), so "stale quotes get picked off" cannot be measured; the first test day is Wed 12-23.

## Markets and data
- Perps: all 11 in `data/meta/perp_tape.json` (2-minute [ts,bid,ask,last,ref], last 24 h, 702-748 open rows each), `data/meta/perp_bars.json` (open flag), latest snap frame sizes and volume (`data/snaps/2026-12-22/0326.json.gz`).
- Event contracts: `data/fills/*.jsonl` (268 fills, 248 event-contract), `data/cache/kalshi_series.json`, `config/fund.json` (`fees`, `universe`, `perps.fees`).
- Candles: `data/cache/perp_candles.json` (hourly, about 30 days).
- Scripts (all `python3 -I`, read-only, outputs saved beside them in `research/notes/`):
  A `p8-perp-maker-economics-2026-12-22.py` (spread, taker/maker cost, touch-fill markout, queue sizes, spread buckets)
  B `p8-fee-rounding-ledger-2026-12-22.py` (rounding overhead on every fill)
  C `p8-maker-fee-series-2026-12-22.py` (which series charge a maker fee)
  D `p8-eia-hour-range-2026-12-22.py` (event-hour range; release times are the brief's, eia.gov could not be opened)
- Clock if ever built: perp tape is 2-minute; the bot would need a fast tick.

## Expected edge net of fees and spread, and capacity
Perps (script A, section A; median open-row spreads): taker round trip = 2 x 12 bps + one full spread. Aluminum 24 + 7.76 = 31.8 bps; Brent 29.6; gold 25.1 (spread 1.09); HH gas 30.2; diesel 29.9; range 25.1-31.8 bps across the 11. A maker round trip pays 2 x 2 = 4 bps before spread capture. On $10,000 of aluminum that is $31.80 taker vs $4.00 maker fees: passive entry saves about 27 bps, which is the whole value of an ENG perp-maker order type to the signal-driven desks (P2-01's 30-day replay showed gross -44 to +47 bps on 6 round trips against a cost of at least 58 bps, per LESSONS). Standing alone, though, the passive quote's measured markout is below its fee: aluminum net -1.73 bps (6 min) and -2.13 (32 min) per fill, i.e. about -$0.17 to -$0.21 per $1,000 filled, every other perp worse. Capacity is not the issue: aluminum shows about $298k of 24 h notional and 15,332 contracts at the bid (connector), the others far more.
Fee note: the 12/2 bps in `config/fund.json` is not verified by me. Kalshi's perps fee endpoint pages show 12 bps (taker) and 5 bps (maker) only as illustrative field examples, and the help article says maker fees are lower than taker, tiered by 30-day volume, and zero from $10 million; the fee-schedule page for perps could not be opened (permission). If the true tier-0 maker rate is above 2 bps the result is worse; at 0 bps aluminum is -0.13 to +0.27 bps (a coin flip).
Event contracts: taker fee ceil(0.07 x C x P x (1-P)): 100 contracts at 0.50 = ceil(1.75) = $1.75; at 0.95 = ceil(0.3325) = $0.34. Maker fee ceil(0.0175 x C x P x (1-P)) only on series that charge it (KXAAAGASM among the universe): 100 at 0.50 = $0.44; zero on KXGOLDD, KXWTI, KXBRENTD, KXNATGASD, KXSILVERD, KXCOPPERD, KXAAAGASD/W, KXDIESELD/W (fee type `quadratic`, script C). Rounding (script B, all 248 event-contract fills, 26,470 contracts): paper fee $294.03 vs unrounded model $292.98, excess $1.05 = 0.4% of fees (0.004c per contract); clips of 1-4 contracts carry 19.8% excess but total 99 contracts ($0.24). Kalshi's own rule is a centicent round plus a per-order rounding rebate (docs.kalshi.com fee_rounding), so the paper per-cent ceil is a slight overcharge, immaterial at the fund's clip sizes (90 of 228 taker fills are 100+ contracts, 0.2% excess).

## Kill condition (pre-declared)
Rejected now; nothing to kill. Re-open only if Engineering delivers post-only perp orders (`ops/requests/ENG-perp-maker.md`: fills only on public prints through or at the price, queue ahead from the displayed book). Pre-declared test on re-open: a signal-driven perp entry (a P1/P2 bot that already has a measured edge) posts passively with a 3-tick time stop; kill if after 60 maker perp fills the mean markout 30 min after fill minus 2 bps is below 0, or if fewer than 30% of signals fill within the stop (the rest being the informed moves you wanted). Not re-opened for a standalone maker. Date: not before the engine feature exists; if it lands before 2027-01-03 the standalone ladder-maker themes still wait until that date.

## Risks and failure modes
- Fill proxy risk: 2-minute tape misses intra-interval moves, so through-fill counts are a floor on fills and the markout path is coarse; 24 h of tape is one day, one regime (LESSONS "Fills are stamped at tick start..."; "Outside evidence" on makers vs takers). Overlapping intervals inflate n.
- It would repeat "A kill test the fund cannot reach": the paper broker cannot post to perps, so no ledger result can confirm or refute the standalone maker; that is why nothing is seated.
- Queue ahead is unmodelled for the touch (at-touch fills are an upper bound, 36-54% of intervals); the strictly-through fills used here are not.
- Config fee rates for perps are unverified (taker 12 / maker 2 bps); a change moves every perp cost figure above.
- Candle ratios in (c) use release times from the brief; eia.gov could not be opened, so the Dec 23/24 schedule is not source-checked.
- Lesson it could repeat if someone seats the perp quote anyway: LESSONS "Maker fills and adverse selection" (a resting bid is filled by takers who have already seen the move) and "Measuring edge" (judge makers by markout against an independent value, not the touch).

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi docs: Get Fee Tiers](https://docs.kalshi.com/margin-rest/fees/get-fee-tiers.md) — perps rates are decimal fractions of notional; no actual tier values listed (0.0005 = 5 bps and 0.0012 = 12 bps appear as illustrations only).
- [Kalshi docs: Get Fee Tier Rates](https://docs.kalshi.com/margin-rest/fees/get-fee-tier-rates.md) — maker example 0.0005 (5 bps), taker example 0.0012 (12 bps), explicitly illustrative; actual tiers need the authenticated endpoint.
- [Kalshi help: perps fees](https://help.kalshi.com/en/articles/19008082) — taker fee when an order fills immediately, maker fee when it rests; "maker fees are lower than taker fees"; tiered by trailing 30-day volume across perps and prediction markets; maker fee zero from $10 million; fees are on position size; no rates given.
- [Kalshi docs: fee rounding](https://docs.kalshi.com/getting_started/fee_rounding.md) — trade fee rounded up to $0.000001; rounding fee brings the balance to the member's precision; per-order accumulator rebated in cent increments; net fee never below zero.
- [Kalshi fee schedule PDF](https://kalshi.com/docs/kalshi-fee-schedule.pdf) — taker `round up(M x 0.07 x C x P x (1-P))`, maker `round up(M x 0.0175 x ...)` with maker multiplier default 0; round up so fee plus position cost is a centicent; KXAAAGASM, KXCPI, KXFED, sports series have maker multipliers; no oil/gold/natural gas series listed; resting orders are not charged a taker fee, cancels are free, no settlement fee. (The page is garbled in places; series flags were cross-checked against `GET /series` data in the engine cache.)
- Kalshi connector, public reads only: `get_perps_market` and `get_perps_market_orderbook` for KXALUMINUMPERP at 2026-12-22T03:30:41Z — bid 2.7074 (size 15,332.00), ask 2.7097 (8,669.49), tick 0.0001, 24 h notional volume $298,056.91, taker long/short volume 49,619.77 / 60,625.90 contracts, open interest notional $87,283.41.
- Could not open (permission not answered, not used): kalshi.com/fee-schedule?product=perps, eia.gov/petroleum/supply/weekly/schedule.php, ir.eia.gov/ngs/schedule.html.

## Review (source check, 2026-12-22, Head of Research)
**VERDICT: REJECTED stands (VERIFIED WITH CORRECTIONS on sources).** I opened these myself:
- help.kalshi.com/en/articles/16071417 (perps fees): gives NO bps rate for taker or maker; says maker is lower than taker and "drops to zero from $10 million" of trailing 30-day volume. So the 12 bps taker / 2 bps maker used in script A rest on `config/fund.json` and `docs/PERPS_SPEC.md`, not on a Kalshi page. The conclusion (maker proxy negative) is stated at 2 bps maker; the researcher's own note that at 0 bps aluminum is only about break-even stands.
- docs.kalshi.com/margin-rest/fees/get-fee-tiers.md: 0.0012 (12 bps) and 0.0005 (5 bps) appear only as labelled EXAMPLES, not as schedule values. Not evidence for 12/2.
- docs.kalshi.com/getting_started/fee_rounding.md: fees are six-decimal dollars rounded up; a per-order accumulator rebates rounding overpayment in balance-precision steps. This confirms the report's flag 2 (paper fee rounds up per fill, slightly overcharging); the 0.4% excess is immaterial either way.
- Not opened by me: kalshi-fee-schedule.pdf, help articles 19008082, eia.gov schedule pages (the 15:30Z / 17:00Z release times stay unchecked against eia.gov). Claims (c) rest on the P8 notes and are not source-checked.
- Scripts A-D were not re-run by me; the numbers are the researcher's. Tape is 24 h, so markouts are signs and scale, not statistics.
Open item: the one engine-dependent re-open (post-only perp orders, `ops/requests/ENG-perp-maker.md`) is a request for Engineering, not an idea. Do not seat anything on this file.

## Update 2026-12-25 (PM P8, restated by a subagent; I read note.md and summary.json, I did not re-run the script)
Engineering delivered `ctx.perp_quote` (the re-open condition) and set the perp maker fee to 5.0 bps. Restate on a merged tape (about 4.6 days, 7 UTC dates, 60 perp-days, 18,509 through-fills of 52,498 quote-intervals; the tape has an 18.7 h gap and no queue model): pooled gross markout -3.56 bps at 2 min, -3.73 at 30 min, -4.13 at 60; 11 of 11 perps negative at 6 and 30 min; net of the 5 bps fee one-way -8.73 at 30 min. No cell reaches the 10 bps a maker round trip needs; only diesel / thin hours / spread > 10 bps shows a sign (+6.4 gross, 114 fills, 90 on one day, 12-21). VERDICT: STILL REJECTED. Pre-registered forward test for that one cell, read only on tape stamped after 2026-12-25 09:25Z: at least 10 diesel perp-days with >= 5 through-fills each and no day over 30% of fills; perp-day-weighted gross at +30 min >= 10 bps; one-sided cluster t >= 2. Any miss closes MAKER-808 for good. The signal-bot kill test stands with the fee at 5 bps. Evidence: `research/notes/maker808-restate-2026-12-25/`. Value for other desks (passive entry vs taker entry, measured on filled quotes only): 2.3 to 10.8 bps per entry, unproven because unfilled quotes are the runaway signals.
