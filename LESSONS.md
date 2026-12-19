# LESSONS.md — v2 ledger (commodities desks)

This file starts the v2 ledger. v1's full record (crypto, weather, sports, macro, events; 2,000+ lines of post-mortems) is in `archive/v1/LESSONS.md`; read it when a lesson below needs its evidence.
Post-mortems for v2 deaths are appended at the bottom by the CRO under `## <POD>-gen<N>` or `## <BOT>`. Read this file before every shift. Format below: rule, then v1 evidence (bot id or number).

## Carried over from v1

### Measuring edge
- If your fair is a function of the price you pay (bid × 1.019, normalised mid, mid − 1c), "edge at fill" is a constant, not a measurement; judge makers by markout against an independent value (other rungs, the underlying, a model). P3-02 (logged +1.2c, realised −22.8c/ct, markout −2.5c), P4-07, P2-02.
- A complete lock or basket always settles as a win on the paper ledger, so settlement can never falsify it; count a set as evidence only if every leg priced at one instant. P8-10 (ledger +$5.07, about −$3.56 of fees at same-instant prices), P8-09, P6-04.
- A kill test the fund cannot reach, or one that cannot see the failure you fear, is no test (judging only completed sets, "300 fills" at 1 fill per 18 h); kill on markout or hedge rate. P1-03, P8-08 (hedged 33% vs its own 70% line), P3-02.
- A booked edge several times the bot's usual one is a stale input or a model error, not an opportunity; cap it and pull the quote. P2-05 (+21.6c vs usual 1.3–3.2c), P6-07 (+14.6c), P4-09 (+37c).
- Report pair P&L ex-middle and split a two-sided maker into matched pairs and residual; the residual is a directional bet and holds the adverse selection. P8-08 (+$19.62 was one +$20.00 middle), P4-07 (pairs +$9.35, residual −$36.06).
- Price-pattern takers (trend, momentum, breakout, drift, reversal) were removed in v1 because they pay full fee and spread with no structural reason to win; a mean-reversion bot needs a named counterparty and a markout. First-36-hours review.
- Outside evidence: on Kalshi takers lost 31.5% and makers 12.0% on average, with the bias significant in financials and crypto and weakened in 2025 (Bürgi, Deng & Whelan); frontier LLM traders lost 16–31% in 57 days (Prediction Arena).

### Fees and spreads
- Taker fee wall is about 7c × Σp(1−p) per unit plus up to 1c per leg: 3–3.5c for two legs. Before seating any taker arb, run its own `on_tick` over `data/snaps`; if no frame clears the wall, do not seat. P4-01 (0 of 929 ladder-frames net-positive, median wall 3.56c), P6-02, P6-06.
- Adjacent rungs of one series are quoted by the same liquidity providers and stay ordered to the cent; crosses show up between series with different quoters (bracket vs threshold). P3-03 (2 gross crosses in 1,359 subject-frames, both 1c, net −2.6c/−1.8c).
- Leaving costs spread plus taker fee, and a maker edge smaller than the spread exists only at settlement; decide before seating whether the book holds through the reveal. P1-01 (4c spread vs 1–3c edge), P8-04 (95% of −$20.41 was exit cost).
- A mid-sum "overround" is the spread; an overround exists only where the YES bids of an exclusive set sum to ≥ 1 plus fees. P8-04 (mid-sum 1.07–1.145, bid-sum 0.93–0.98 in all 56 snaps).

### Maker fills and adverse selection
- A resting bid on the favourite is filled by takers who have already seen the underlying move toward the strike, so fills are selected for the wrong moment: markout −2.5c against a +0.3c half-spread. P3-02 (index rungs rested against moving futures; −$67.53 on 153 lots), P3-01.
- A quote is exposed from its tick's start to the next tick's tape fetch (about 210 s, not 120 s); require edge > the s.d. of your own fair over that window at the worst tau. P3-01 (edge 2c vs 17–39c s.d.; 5 of 5 events lost, −$44.80).
- Price a maker from its fair with the touch only as a bound; join-plus-one on a template book copies the template, and the widest-spread books are templates with no flow. P6-01 (64% of quotes on 30c+ spreads, 0 fills).
- An eligibility filter that selects the absence of takers or competitors (vol24 cap, untraded flag, minimum spread, print pull) removes the market at the first trade; measure how long a market stays eligible. P2-02 (26 of 7,402 book-observations eligible), P6-08 (first competitor quoted fair ± 1–3c vs its ± 7c).
- A legged maker's second leg is a conditional order that fills only on reversion, so completed sets are the noise sweeps and the naked legs the informed ones; give every naked leg a time stop and size the bid as that naked bet. P8-08.
- Cap net residual per market in contracts and key the pull on the move since your first fill, not tick-to-tick, or a slow one-way drift walks you down. P4-07 (steps under the 8c pull), P2-05 (0 matched pairs).

### Model fair vs market price
- When model and market disagree, the model usually came to the market; a gate that opens only on disagreement selects the model's errors, whatever it is called. KA-008 (−2.5%), P1-06 (model above the ask on 99% of 202 legs), P2-06 (veto blocked 24 of 24 with model = market).
- Measure the sign of a model's error against the settlement source before using it as a gate or veto; a biased model passes every leg on the far side of its bias, and bots on one feed share it as one bet. P4-06 (model 5F+ cold, lost on the warm tail; two pods −$24.15).
- Score a fitted or interpolated fair leave-one-out by position (bottom, interior, top rung) and by series; quote only between anchors; treat an edge above about twice the held-out error as a bug. P6-07 (end rungs −10.8c and −2.2c, interior +3.1c), P8-05 (linear chord +4.2c toward 0.5; probit still 2.2c MAE).
- Anchors must be older than, and independent of, the rung they price; a strike inserted into a gap is where informed flow has already arrived. P8-05.
- Test a bound against the whole ladder and the latest observation: a floor implying P(≥X) ≥ 50% while the ladder sells ≥X for 6c is wrong, and inside about 2 h the observation beats the forecast; age a forecast by issue time, not fetch time. P4-09.
- Print every direct market on the same number beside a derived fair; a ladder difference sat 4–8c under its exact twin and the offer became the cheapest on the event. P5-01.

### Ladders and subjects
- A ladder is one subject (one underlying number at one close): size the ladder, not each strike; adjacent rungs and both wings of one close are one bet. First-36-hours review (paired-subject "arb" −4.3%), P3-02 (87 of 368 lots on three rungs 5 points apart; both wings = short strangle).
- Before calling legs a lock, prove one measured quantity, distinct strikes, one settlement source and one rules date; a 16c+ gross on a liquid book is a bug until both rules texts are read. P8-02 (−$11.50; same-strike legs across cities).
- Measure a contract's life by its event, not its strike; a strike listed late is where the action is. P7-01 (late strikes read progress 0.34 vs 0.96 for the ladder).
- Derive a contract's day, strike and side from the ticker or rules text, never a venue-movable schedule field such as `close`; fail closed must not mean fail silent. P4-04 (close convention changed and several bots went dark unnoticed).

### Sizing and the risk gate
- Never add into an adverse move without a fresh forecast; forecasts expire and are capped per subject. KA-014 (−$2,545, 25% of its $10,000, on one macro number).
- Size every multi-leg set as if one leg will miss and cap the worst naked leg at a loss you would take on purpose; price every leg from the book the broker fills against. P8-01 (10 of 17 sets partial; 250 lots −$67.57), P8-03 (375 lots at 0.28 = $105 naked to lock 4.9c; −$43.09).
- Stops keyed on one market's bid fire on book gaps, not news; tight stops on favourites cost more than the carry they protect. First-36-hours review.

### Process and research hygiene
- Decision time is when the answer becomes knowable, never `close` or `exp`: pull quotes before the first scheduled release or print that can move the mid more than your edge, and hold no inventory across it; if you cannot name the date for a series, do not quote it. P1-01 (placeholder close +365 d), P1-03, P7-01.
- Name the stale side of any "stale quote" thesis and check it has size; on decided ladders nobody sells a certainty, and a bid surviving on a bracket you call dead is information. P5-03, P4-03/P4-05 (0 of 1,138 decided frames had a stale-side quote).
- Before seating, replay the bot over the archive and write its eligibility calendar for the first 5 days; "Replay: 0 fills" from the gate is not that test. P5-02, P4-01 (33 of 51 memos said "Replay: 0 fills").
- When you judge a live component wrong, stop it that shift; a plumbing finding is a finding about every bot on that plumbing. P3-04 (−$67.20 after the PM's own ruling), P8-03.
- For every exclusion filter, assert it removed at least one live market and print which; prefix tests against the wrong string never fire. P8-06 (`startswith("KXRT")` vs ids `K:KXRT-…`), P1-01 (CPI under other series names).
- A safety guard must deny when it cannot evaluate; log in-window and eligible counts each tick so a patient bot is distinguishable from a blind one, and count every funnel link in a shadow bot. P6-04 (18 of 896 events failed the parse), P4-04, P3-05.
- A mutant that quotes its parent's levels sees only leftovers, and two bots on one identity split one book; seat a mutant as a replacement, and give a lock to one owner. P5-01, P8-09 (got 0 of 51 on the leg P3-04 took first).

### Engine and data pitfalls
- `ctx.tick` counts 30-minute slow ticks: write durations as seconds; a guard that re-arms on noise (hit rate above about 5% per fast step) is a switch, and the gate runs every call as a slow tick. P2-01 (`pull_ticks` 10 = 5 h; guard re-armed on 35.8% of fast steps; 0 fills).
- Fills are stamped at tick start while quotes and depth are fetched over the next 91–121 s, so audit any fill against prints in `[ts, ts + elapsed]`; the recorder keeps no frames faster than 30 min and `data/snaps` drops markets with vol24 0. P8-10, P3-05, P7-04.
- The broker gives each print to one account first (oldest resting order, ties by roster order) and fills resting orders before the strategy can cancel, so an adverse-print pause cannot protect the clip a sweep fills. P5-01, P8-05.
- Depth and summary books disagree: the depth ask was worse than the summary ask on 36% of quotes within 1 h of close, and a missed leg is silent. P8-01.
- More than 40,000 Kalshi markets close in any 3-day window: scan by series in mandate priority and re-quote held and watched markets by `tickers=` between full scans. First-36-hours review.

## v2 Post-mortems

Empty. The CRO appends a post-mortem here within 24 h of every v2 pod or bot death, newest at the bottom, as mechanisms with evidence rather than stories.
