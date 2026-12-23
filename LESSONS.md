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

The CRO appends a post-mortem here within 24 h of every v2 pod or bot death, newest at the bottom, as mechanisms with evidence rather than stories. All twelve below were retired by their PMs on 2026-12-20/21; none of the five that traded has settled (`n_settled` 0), so every P&L figure is the retirement exit at the bid, not an outcome. The graveyard counts entry buys; the fills file also holds the forced `retired-by-pm` exits.

### Batch 1 (CRO, 2026-12-21): the vol input, the basis and the blind funnel

Shared mechanism in one line: eleven of the twelve died of an input, not of a market. Four priced off a vol sitting on its floor or on flat weekend bars (P6-01, P8-01, P1-01, P5-01), one centred on a series its contract does not settle on (P3-01), and six never had the data they read (P2-01, P2-02, P4-01, P4-02, P4-03, P6-02); P4-04 was retired for a mutation before it could trade. Each section lists what the CRO re-measured from the ledger and what was only repeated.

## P6-01
- Book: `p6_gold_ladder_fair`, taker buys of 30 KXGOLDD/KXGOLDW rungs, fair = lognormal off the gold perp ref, vol = max(0.12 floor, 0.5 × 30-min-bar realised + 0.5 × 0.15). Seated 20:49Z 12-20, trading 3.5 h, $5,000 Rookie.
- Ledger: 3,701 lots, $3,012.34 notional, 100% taker, fees $76.92, net −$315.51 (−8.5c/lot). Stated edge +11.1c/lot ($411.80 booked). Two NO rungs on KXGOLDD (3678: 553 lots at 0.684; 3688: 561 lots at 0.79) lost −$320.51; the other 28 fills made +$5.00. Unsettled.
- Mechanism: all 30 logged fairs reproduce to 4 dp at vol 0.120, the floor. Re-priced at the 7-day trading-hour vol (25.0%) the same fills carry −3.1c/lot, at 14-day vol (30.8%) −7.3c. The bot paid 1.0c fee plus a 1.4c half-spread to sell the market a certainty it priced from a vol a quarter of the market's.
- Rule: a bot's first fills are re-priced at two independent vols (trailing 7-day trading-hour realised and ladder-implied) with the used vol printed beside them; if the edge falls below fee plus half-spread at either, it gets no second tick. A binding vol floor is a data hole, not a view.
- Not re-run by the CRO: the "68% band coverage 37%" figure (from `gold-vol-calibration-2026-12-20.md`). The retire note's −238.70 is the ledger gross −238.59 within 0.11.

## P8-01
- Book: `p8_perp_ladder_maker`, post-only bids on KXGOLDD, vol = 0.5 × 0.16 + 0.5 × realised of 96 ref bars, $300 per quote. Retired 00:40Z 12-21.
- Ledger: 15 entry fills, 256 lots, $149.91, 100% maker, net +$38.17 (+9.7c/lot stated). One subject: 227 lots of 3648 YES at 0.59, all stamped fair 0.6861 from one post, exit 0.79 (+$45.40 gross); 29 lots of 3678 NO lost −$4.09.
- Mechanism: fair 0.6861 reproduces at vol 9.25% (realised 2.49% over 43 bars, 9 of 42 return pairs flat). At 21.1%/25.0%/25.6% the same fill is −0.8c/−2.1c/−2.3c, −1.3c/lot over all 15 fills. The +$38.17 is gold rising 3656.8 to 3672.2 after the fills and the exit at the bid; the same inventory marked at the 19:43Z bid (gold 3616.9, 3648 YES bid 0.01) is about −$119 against cost. A winning bot on a wrong input is the dangerous kind.
- Rule: P&L earns credit only when settled or measured as markout against an independent value; a bot with over half its P&L in one unsettled subject is reported "unproven" and carries zero weight in rank and CIO allocation decisions.
- Note: the retire text says it was replaced by P8-03; `pods/P8/decisions.jsonl` says the maker m1 was re-seated as P8-04 (P8-03 is the fade for P8-02).

## P1-01
- Book: `p1_wti_ladder_perp`, taker rungs on KXWTI/KXWTIW against a lognormal on the WTI perp ref, vol = max(0.25, blend of realised and 0.32), 50% perp hedge. $5,000 Rookie.
- Ledger: 8 rung buys, 539 lots, $438.51, all taker; held 0.8–1.8 h, all closed at 01:50Z. Kalshi gross +$1.07, fees $13.01 (104% of the loss), net −$12.51. Stated edge 4.69c/lot, realised gross +0.2c/lot. Every buy was a sold tail (YES 78.99–79.99 under spot 81.1, NO 81.99–82.99 over): a short-vol position.
- Mechanism: realised vol of the trailing 96 bars was 0.037/0.082/0.095 at the three fill frames because 46 of the first 52 bars were closed-book flat bars; the blend 0.18–0.21 then sat under the 0.25 floor. Ladder-implied vol was about 0.285. A 4–5c taker edge against 13.0 of round-trip fees on 539 lots is not edge.
- Rule: compute vol only from open-book bars and test it against the ladder-implied vol in trading time before the first taker order; a vol on its floor means the "edge" is a bet on the floor. An unsettled caveat: at 19:43Z seven of the eight rungs bid 0.93–0.98, and a quiet day favours wing sellers without validating a 25% vol.

## P3-01
- Book: `p3_hh_ladder_fair`, buys the cheaper side of KXNATGASD/W threshold rungs when fair beats the ask by 8c; fair a fat-tailed mixture centred on the HH perp ref, vol floor 0.50 (binding). $5,000 Rookie, retired 01:50Z 12-21.
- Ledger: 19 entries over five half-hour frames, 2,818 lots, all taker YES, $1,333.41 notional (27% of its allocation at risk), 99% of lots bought after the 22:59 frame. Gross −$89.95, fees −$85.17 (49% of the loss), net −$175.12. Booked edge +$1,185 (+0.42/ct weighted) against a realised −$175. 67% of notional on one subject, KXNATGASD-26DEC2117 (12 rungs, 2,287 lots). Closed, not settled.
- Mechanism: the ladder settles on a Pyth feed and fair was centred on the perp index; the D ladder median sat 0.14 under the perp ref in all four entry frames and 0.136 at exit (4.3% of spot). Re-centred on the ladder median with the bot's own vol the same lots are −0.12/ct before fees (−0.077/ct at vol 0.65), so the whole booked edge was the basis. The only guard was `min_edge` 0.08 with no cap, so it re-bought three rungs every frame until `event_budget` $900 was spent. The 19:43Z bids on the held rungs would be roughly +$850, driven by the perp rising 3–4c; that is a mark, not a result, and it does not vindicate sizing a 0.14 basis at 27% of allocation.
- Rule: when the model's level series is not the contract's settlement series, size at probe level (about $100–150 per subject) until the basis has been measured against at least one settlement; a booked edge above 3× the desk's usual (here 42c against 3–5c) is a basis flag that caps size, not a signal to repeat each tick.
- Not verified: that Pyth feed 3265 is the HH perp index (no Pyth series in `data/`). Separate bug, no effect on these lots: `storage_in_window` keys the release to Thursday 15:30Z, not Wednesday 17:00Z.

## P2-01
- Book: `p2_brent_wti_ou`, dollar-neutral taker legs on KXBRENTFUTURE/KXWTIFUTURE at |z| ≥ 2 on a 336-bar OU fit (`min_bars` 96, `t_max` −1.5). 0 fills, 0 orders, 0 errors.
- Why it never traded: `fit_` needs 96 bars; the engine's bar store began 12-19 23:30Z and held 52 at retirement, so no fit was possible whatever the sd. Of the 90 bars now in `perp_bars.json`, 46 are closed-book at a constant 9.80 spread against 7.31–7.89 on the 44 open bars. Refit on all 90: sd 1.09, t −0.92, refused by `t_max`; open bars only: sd 0.129, t −1.98. The retire note's "sd inflated about 3×" is not reproduced (the ledger shows about 8×) and its replay (0.736 vs 0.253) was not found.
- Evidence on edge: the 30-day replay made 6 round trips, 0 winners, gross −44 to +47 bps against a cost of at least 58 bps; about 3 independent episodes, so it neither proves nor rules out an edge.
- Rule: before seating a fit-based bot, compute its first-possible-fit time from the bars the engine holds today (here 97 needed, 52 held); zero fills before that time says nothing for or against the model. Every series entering a fit drops closed-book bars at the source (ENG request `ops/requests/P2-perp-bars-open-flag.md`); until it lands every OU/z bot sees a fake level shift each weekend.

## P2-02
- Book: `p2_crack_ou`, crack = 42 × product $/gal − WTI $/bbl, barrel-matched taker legs, same fit and gates as P2-01. 0 fills, 0 orders.
- Why it never traded: same 96-bar warm-up (52 held). Contamination is leg-specific: RBOB crack closed mean 19.61 vs open 22.24 (all-bars sd 1.418 t −1.08 refused; open-only sd 0.255 t −2.66, so 5.6× inflation), but diesel only 1.2× (sd 0.758 vs 0.633). Closed-book bar spreads: RBOB 962 bps, diesel 156, WTI 174 (open 6.5/10.3/2.5). The retire note's "poisons the crack fit" holds for RBOB and is weak for diesel.
- Evidence on edge: only 6.5 trading days of product history; 0 crack trades in 55–76 evaluable bars and no |z| ≥ 2. Cracks are unproven, not disproven.
- Rule: see P2-01; a stale quote is not a price.

## P4-01
- Book: `p4_aaa_gas_passthrough`, infers the AAA print from settled KXAAAGASD/W rungs, adds 5-day-lagged RBOB plus a learned margin. $5,000 Rookie, seated 5.63 h (20:49Z 12-20 to 02:26Z 12-21). 0 fills, $0.
- Why it never traded (two defects, the second unrecorded by the PM): no `ctx.watch` call (grep: 0), and live `ctx.settled` fills only for ids held, resting or watched (`engine/adapters/kalshi.py:284-291`), so `read_prints` saw nothing and `on_tick` returned at `if not st` with `mem lvl {}`. And line 31's `ID_RE` requires `-T`; live gas ids are `KXAAAGASD-26DEC22-3.3000`, so 0 of 71 distinct ids parse (diesel parses 57 of 57). Adding `ctx.watch` alone would have left it blind.
- Why the gate passed it: `engine/sim.py` hands every bot `resolved` for every closed market with no watch filter, builds commodity ids with a `-T` (line 180), and starts perp bars from tick 1; `scripts/admit.py` warns "never traded" only if all three smoke runs have 0 fills. Nothing in the gate pushes the bot through the live input path (watch filter, live id shapes, the history depth the ledger holds at seat time).
- Cost: zero P&L; the real loss is the capture window. No bot watched the DEC21 gas rungs, so that print is not in the ledger (`settled.json` shows only diesel DEC21 first seen 14:01Z), and the gas book has had no live bot since 03:08Z. Even a working bot could not have forecast before about 12-23 14–15Z.
- Rule: before seating, name the engine call that feeds each input the bot reads and show one ledger row proving the input is non-empty live; run every regex or `startswith` on five real ids from `data/snaps`, never the sim's. If neither can be shown, the bot is not ready.

## P4-02
- Book: `p4_diesel_passthrough`, the same design on KXDIESELD/W with a 6-day EMA of ULSD. Seated 5.63 h, 0 fills.
- Why it never traded: no `ctx.watch` (grep 0), so `brackets()` read an empty `ctx.settled`; ledger mem `prints {}`. Its parser is fine (30 of 30 D and 27 of 27 W ids parse), so the watch gap was its only blind link. Earliest possible first forecast about 12-23 14–15Z (3 consecutive prints), about 65 h after seating.
- Warning ignored: its gate memo said "never traded in three synthetic worlds; confirm the entry conditions occur live", and it was seated anyway.
- Rule: a gate warning of the form "never traded, confirm the conditions occur live" blocks the seat until someone names the live date or condition that makes it trade. An unresolved warning is not a pass.

## P4-03
- Book: the one-change fix of P4-01 (adds `watch_rungs`). Seated 3.68 h (23:27Z 12-20 to 03:08Z 12-21), 0 fills.
- Why it never traded: the watch worked (6 real ids watched) but `p4_aaa_gas_passthrough_m1.py:32` kept the `-T` regex; 0 of 71 live gas ids parse, `read_prints` returned `{}`, `off` stayed at the 18000 default while diesel learned 17940. Blind for 100% of its life; the gas regex bug was live in P4 for 6.3 h before the audit (tick 53) proved it.
- Why the fix passed: the PM validated it with a watch-filter emulation on the sim ("66 AAA results captured, 7 prints inferred, 25 fills"), and the sim's ids carry `-T`, so the emulation could not show the regex. The first fix exposed the next gate and nobody re-ran the whole funnel on recorded live frames.
- Rule: after any "blind" fix, re-run the entire funnel on recorded live frames and print the count at every gate. The same `-T` defect is reported in the parked `p4_aaa_gas_passthrough_m2.py` (not re-read by the CRO): fix it (`-T?`) before it is seated.

## P4-04
- Book: the diesel twin of P4-03 (P4-02's model plus `watch_brackets`). Seated 2.98 h (23:27Z to 02:26Z), 0 fills.
- It was not blind: 4 real rung ids watched, `off` 17940, all 57 ids parse. It was killed for a mutation ("two bots on one diesel book would split it"), not for evidence, before it could reach the first gate that can pass (3 prints, earliest about 12-23 14–15Z, about 63 h after seating). The replacement P4-05 restarted the diesel Rookie and age clock at 02:26Z. The audit also found design faults in P4-04 (weekend-stale mid, truncated EMA, no counter), so it would not have been a clean test.
- Mechanism: a patient bot and a blind bot are indistinguishable in the ledger (`notes []`, `errs 0`, `prints {}`), so the PM replaced whichever it suspected first.
- Rule: every seated bot logs its funnel counters each tick (in-window events, prints held, which gate returned), and the seat memo states the earliest tick it can fill. Without them nobody can tell blind from patient.
- Note: P4-03/P4-04 are pass-through forecasters, not ladder-makers; the maker and anchor work is in separate research notes and P4-05.

## P5-01
- Book: `p5_reflect_extremum`, taker NO buys on monthly touch markets (silver low 41, Brent high 92 and 94, gold low 3500; close 12-31). Vol = max(1.15 × 30-min-bar realised, 0.12). All four slots bought in one tick (23:30Z, the first tick with 48 bars); retired 03:22Z, 3 h 52 m later.
- Ledger: 202 lots, $134.90, 100% taker, fees $6.34, net −$34.74 (−17.2c/lot); stated edge +26.8c/lot ($54.07). Net by rung: silver −$13.16, Brent 92 −$6.25, Brent 94 −$5.20, gold −$10.13. Unsettled until 12-31; the roughly $20 of spread crossed on 10c-wide books is most of the loss.
- Mechanism: logged fairs reproduce at vol 0.120 (Brent, gold) and 0.177 (silver); the market quoted 0.26–0.41 implied, so the floor was 0.43–0.47× the market's. Re-priced at 14-day hourly-candle vol × 1.15 (0.30–0.54) the NO edge is −9.5c to −24.9c/lot. Two more input holes: `month_start_day(close-1)` returns 2027-01-01 (checked by running it), so the "already touched" stand-aside never fires; and the daily-extreme memory starts at the relaunch, so it never saw silver's 12-15 perp low of 40.868, 0.32% through the 41 barrier and inside the 0.4% buffer (silver was 38% of the loss).
- Rule: a barrier or vol seller proves its inputs cover the settlement window before its first order: at least 100 trading-hour returns, applied vol at least 0.75× market-implied, the running extreme seeded back to the window open. A floor-bound vol, or a first-ever reading that fills every slot in one tick at about 3× normal edge, means stand aside.
- Not reconciled: the CRO's helper computed Brent 14-day candle vol 0.390 against 0.322 in the M1 backtest note; the sign of the NO edge is negative either way.

## P6-02
- Book: `p6_gold_silver_ratio`, OU reversion of the gold/silver perp ratio on 30-min bars, |z| ≥ 2, dollar-neutral, flat before the weekend, 51.4 bps round trip. Seated 6.81 h (20:49Z 12-20 to 03:37Z 12-21), 0 fills, `mem {}`.
- Why it never traded: `fit` reads `ctx.perp_hist(..., res="bars", n=480)` and returns None below `min_bars` 96 (line 19); the engine's own bars began 12-19 23:30Z, so 50 existed at 12-21 00:00Z and 57 at death. Bar 96 lands about 12-21 23:00Z, about 26 h after seating. The 715 hourly candles in `res="hourly"` were available all along and unread.
- Why the gate passed it: the sim accumulates bars from tick 1 so 96 is reached in 96 ticks (smoke fills 10/9/0), and the real-data replays were 1–6 steps. The replay-at-seat-time check does not exist.
- Evidence on edge (the CRO re-derived none of these): half-life 47.5 h, t −2.3; 16 of 715 hours at |z| ≥ 2; the hourly mutant P6-04 made one round trip in 30 days (+162 bps, n = 1). Even fixed it is a patient bot with little proof of edge.
- Rule: a bot's warm-up is checked against the history the engine holds today, not the sim's; seat only if the first gate can pass inside the idle window (here `born + 5d` = 12-25), else read a deeper store or delay the seat. State the expected entry count before the idle date.

### Batch 1 rules, in order of how many deaths each would have prevented
1. Re-price every first fill at two independent vols (trailing trading-hour realised and ladder-implied) before a second tick: P6-01, P8-01, P1-01, P5-01, P3-01 (four of the five hid the same floor or flat-weekend vol).
2. Replay the seated bot on recorded live frames with the engine's watch filter and the history depth it holds today, printing the count at every gate: P4-01, P4-02, P4-03, P6-02, P2-01, P2-02 (6 bots, 0 fills; P4-01, P4-02 and P6-02 were 26 to 65 h from a possible first trade).
3. Log funnel counters every tick and state the earliest tick a bot can fill in the seat memo: P4-04 and the rest.
4. A winning P&L on one unsettled subject is "unproven": P8-01.

Engineering gap for the Head of Engineering (not changed here): `scripts/admit.py` has no live-input-path check, and `engine/sim.py` supplies `ctx.settled` unfiltered with `-T` ids. The CRO filed this as a finding only.

### Batch 2 (CRO, 2026-12-21 22:15Z): the first code-killed bot

## P8-03
- Book: `p8_ladder_overreaction_fade_m1` (fork of P8-02, vol from 7 days of hourly candles), CADENCE slow (30-min ticks), $1,250 Rookie slot. Seated 20:07Z; one trade, at 21:16:06Z: 4 taker NO buys on `KXGOLDD-26DEC2117-T3618` ("gold above 3618 at 5 PM EST"), 1,071 lots, $275.39 (avg 25.7c), fees $14.33, 43.9 min before close (`stop_min` is 40). Retired by the Risk Engine's bot ladder (cause `ladder`, −15% from the HWM) at 21:49:13Z, the first bot in the fund killed by code rather than by its PM.
- Ledger (re-added from fills and account, reconciles to the cent): forced exit 1,071 @ 0.49, fee $18.74, net realised **+$216.33** (+20.2c/lot after $33.07 fees); `n_closed` 1 but `n_wins` 0 (not reconciled). Booked edge at fill 12.8–15.8c/lot (about $155); the logged `fair` 0.5925 is the YES fair (the bot passes `fair=f_now` on both sides), so the NO fair was 0.4075 and the daily report's "stated fair of 0.59" for NO is a misreading. Nothing settled. At 22:10Z Kalshi shows the market closed, `result` empty, last trade 0.94 YES: if it settles YES the held NO would have lost the whole $289.72, so the realised gain exists only because the code sold at 0.49.
- Mark path (equity − cash over 1,071 lots = NO bid): 0.28 at 21:26 → **0.81 at 21:37 (HWM $1,827.79)** → 0.61 at 21:43 (equity $1,613.59, −11.7%: halved, $806.80 returned, frozen) → 0.68 at 21:47 → sold 0.49 at 21:49. The rung's YES mid ran 0.64, 0.51, 0.32, 0.40, 0.72, 0.28, 0.51 at successive checks between 19:12 and 21:49 while the gold perp moved about $3.
- Mechanism: (1) **The HWM was an unrealised bid mark on a coin flip.** With about 44 min left a digital struck at the perp is worth about 7c per dollar of gold (sd $5.3 at vol 0.16); a $3 move is a 20c+ swing in a book 4c wide, so a lot of this size ratchets the HWM on noise and a −15% trigger then fires on a position that is, at the same instant, up 24c/lot. (2) **The reversion exit ran on the wrong clock.** The fade was undone (YES mid 0.30 against the 0.54 exit line) by 21:37, but the exit logic only runs on slow ticks: it first saw it at 21:47 and posted a post-only maker sell at 0.69 (bid 0.68 + a tick, the code path for "reverted" on a 4c spread), which did not fill before the book moved back to YES 0.51; the stop only fires on a loss, never on a gain. (3) **The edge was the size of the input error.** The 12.8–15.8c edge is about $2 of gold; the perp tape's mid minus ref gap was $1.1–1.6 across 21:00–21:55 (about 8–11c of fair), the fair uses `ref` while the ladder settles off a 1-minute candle of the underlying, and that basis was not checked. One subject, one tick, four fills at one jump: whichever way it settles it is not evidence of edge.
- Rule: a bot that holds a digital inside its last hour exits and is risk-checked on a clock faster than the swings: either price the stop and the reversion on the held side's bid every fast tick, or do not open a position in the last hour whose strike sits within about one sd of the perp. And size the first lot of any such fade so a $3 swing in the underlying cannot move its own HWM by more than the ladder's 10% step; a position that can ratchet its own HWM by 40% in one half hour will be killed by the ledger's rules, win or lose.
- Engineering note (finding only, no change made): the HWM and ladder run on bid marks; for one-subject books inside the last hour that makes the 10%/15% rungs a noise trigger. A rule change belongs to the owner (locked values), not to any desk.
- Addendum (CRO, 2026-12-23 22:35Z, from `data/meta/settled.json`): `KXGOLDD-26DEC2117-T3618` **settled YES** (1.0) at 22:12Z on 12-21, 22 minutes after the code sold. The held NO would have lost its whole $289.72 cost (about −$304 with fees), so the fade was wrong on the outcome and the booked +$216.33 is the ladder's 0.49 exit price, not measured edge. P8's life P&L of +$382 includes it: without P8-03, P8 is +$166 over two settled trades (one 250-lot Brent T88 YES is $128 of it). Rule for PMs: a realised gain on a position the code closed is "unproven" until the subject has settled and the settled side is compared with the side held.

### Batch 3 (CRO, 2026-12-23 13:20Z)

## P7-02
- Book: `p7_copper_gold_ratio`, OU reversion of ln(KXCOPPERPERP / KXGOLDPERP) on 30-min bars, `z_in` 1.8, `z_out` 0.4, $2,000 per leg, flat before the weekend, 51.75 bps round-trip cost. Seated 12-20 20:49Z with $5,000, retired by its PM at 12-22 14:52Z (42.1 h) on the PM's own request (`ops/retire/P7-02.json`, cause `retired-by-pm`, not the code). Ledger: `n_fills` 0, fees $0.00, `cash` back to 0.0, `edge_n` 0: no capital was ever at risk and nothing was measured.
- Why it had nothing to show: the entry gate (`|z| >= z_in`, plus the cost hurdle 1.5 × 51.75 bps = 77.6 bps against `(|z| − 0.4) × sd_eq`) never opened. With the 36–40 bps equilibrium sd the 30-min fit produced, the highest replayed |z| through the engine's own Context was 1.78 for the unmodified bot (0.79 once closed bars are dropped), under 1.8. The fit was reading a near-random walk: the 30-min half-life (3.6 h) is what 40 h of a random walk produces (P 0.28), while the full 30-day hourly fit is half-life 51 h, sd 217 bps, Dickey-Fuller t −1.97, so the unit root is not rejected.
- Evidence on edge (from the P7 quant's note `research/notes/p7-copper-gold-ratio-fit-2026-12-22.md`; the CRO read it and re-derived none of the numbers): 6 pre-registered walk-forward cells, 2 to 5 independent episodes each (10 needed), five of six negative net (−31 to −61 bps per trade), the sixth +17.1 bps on 2 trades (t +0.20); a random walk built from the real steps loses −44 to −67 bps in the same machine. Expected entries before the idle date: about 1, expected net −50 bps (−$10), so waiting would have carried a negative-EV probe that needs 29 to 62 episodes to show +30 bps.
- Mechanism: a seat justified by a regression on a short window of closed-market-contaminated bars (46 of 126 bars were copper-frozen weekend bars, so the ratio drifted on gold alone). Two regimes were reported from one series read through different window lengths, and a two-leg pair pays 51.75 bps of fixed cost against an edge of about 19 bps gross at best.
- Rule: before seating a pair or ratio bot, state the per-trade gross edge it needs to clear 1.5× the round-trip cost and show a walk-forward count of at least 10 independent episodes at that threshold on gap-aware data; a unit-root test that does not reject on the longer series is a reason to wait, not to seat. A retire-early by the PM costs nothing here (0 fills, $0 fees); the cost of this death was the 42 h of a slot and a Quant shift, not capital.
