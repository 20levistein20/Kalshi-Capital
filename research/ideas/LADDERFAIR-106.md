---
id: LADDERFAIR-106
title: First settlement scorecard of the daily commodity ladders (perp-implied digital vs ladder mid vs outcome) - pre-registered, claims no edge
family: ladderfair
desk: P1, P6, P8
mandate: P1, P6, P8
author: "researcher subagent for the Head of Research (direction: the first settlement scorecard)"
status: open
claimed_by: null
created: 2026-12-22
---

## Hypothesis
**No edge is claimed.** The ladder family (LADDERFAIR-101/601/603/104/105) has never been scored against a settled outcome. The only settled
day in the ledger is Monday 2026-12-21 (12-19 and 12-20 were the weekend: no commodity price ladder closed; the 12-20 retail-fuel dailies
settle on a survey and are out of scope), so the sample is **6 ladders on 1 date**. On that sample the perp-implied digital (level from the
perp ref, two independent vols, lognormal on trading time, free of every Kalshi price) was **not** a better forecast than the ladder mid in
any of the 6 ladders (pooled over horizons), and a taker that bought whatever the perp called cheap lost money per contract after fees at every margin tried (-3.5c to -11.0c pooled; the ladder-level mean was +1.2c and +5.8c at the 0c and 3c margins, with 3 of 6 ladders positive, and -9.1c at 5c). The idea is a **pre-registered scorecard**:
the same script, run on every settled daily ladder from 2026-12-22, with kill conditions (K1-K3 below) that can fire before 2026-12-31 and
an explicit statement that an edge of +1c to +3c is not detectable before mid-2027 (Results 5) and that even the seating gate cannot be tested before early February 2027.

## Mechanism (why the edge exists and who is on the other side)
There is no edge mechanism to name, because none showed. What the data say about each candidate counterparty:
- **Slow makers (the ladder lags the perp):** not supported. At the 18 ladder-horizons that have a 0.5 crossing, the ladder centre was closer
  to the settled interval than the perp ref in 7, the perp ref closer in 5, and both were inside the interval in 6 (script section 7). The ladder was
  the better level at Brent's 2 h and 1 h frames and at all three natural-gas frames (ref 2.4-3.6 sd off the settle); the perp ref was better at Brent's 4 h frame
  (ladder centre 88.11, ref 88.65, settle above 88.50).
- **Favourite-longshot bias (retail overpays for far wings):** the day looks like the textbook pattern (ask below 10c: 286 rung-side
  observations, 0 won, mean net -2.60c/contract; ask 80-90c: 21 of 21 won, +13.57c; 90-99c: 47 of 47, +4.01c; 99c+: 37 of 37, +0.93c), but the
  rung-sides are 6 settle values, not 400 draws. Simulated under the null that each ladder is calibrated (settle drawn from the ladder's own
  mids), the favourite result is **not** extreme: 4h p = 0.178, 2h p = 0.263, 1h p = 0.447; longshots 4h p = 0.267 (script section 4b; ladders
  drawn independently, so these p-values are if anything too small). The outside evidence is the published Kalshi result that contracts
  priced at 10c or under lose more than 60% of the time and takers lose 31.46% on average (Source 1); that paper tests financials, weather,
  crypto and others, and does **not** mention commodities, so it cannot be assumed to hold here.
- **Retail round-strike flow:** not tested (needs trade prints by strike; `data/` holds none for these ladders).
- **The one real mispricing the scorecard found is in the perp, not the ladder:** the perp ref is not the settlement series for Brent and
  natural gas (Results 3). Anyone pricing off the ref pays for that basis; nobody was shown to be collecting it.

## Markets and data
- Series scored (all `greater`, YES iff the settle S* > K): KXWTI (event 26DEC2118, ICE daily settle, Feb-2027 contract; settle taken as 14:30 ET =
  19:30Z per LADDERFAIR-104, **not verified from the rule text**), KXBRENTD, KXGOLDD, KXSILVERD, KXCOPPERD (1-minute candle close at 5:00 PM ET =
  22:00Z, rule text read through the public `get_market`), and KXNATGASD (same rule; P3's series, reported but treated separately).
- Data: `data/snaps/*/*.json.gz` (ladder `yb/ya/ybs/yas/nb/na` and the same-frame `perps` ref/bid/ask), `data/meta/settled.json`,
  `data/meta/perp_tape.json` (2-min tape), `data/cache/perp_candles.json` (hourly candles), `data/meta/rules.json`. Outcomes: 27 known rung
  results (14 from the ledger, 13 from public `get_market`, listed in the script's `EXT`) bracket each settle in an interval (lo, hi]; the other
  141 of 168 rung results are inferred by monotonicity (a YES at K means a YES at every lower strike). The script asserts no rung falls inside an
  interval and every known result agrees with its bracket.
- Settled intervals: WTI (81.49, 81.99]; Brent (88.50, 89.00]; gold (3618, 3628]; silver (42.00, 42.25]; copper (5.48, 5.50]; natural gas
  (3.130, 3.135].
- Perp-implied digital: P(S>K) = Phi((ln(L/K) - 0.5 sd^2)/sd), sd = vol * sqrt(tau/8760), L = same-frame perp ref / cs, tau = actual hours from the
  frame to the settle. **Two independent vols:** V7 = trailing 7 days of hourly candle closes, consecutive hours only, annualised per trading hour
  (WTI 0.301-0.305, Brent 0.304-0.306, gold 0.205, silver 0.357-0.359, copper 0.296, gas 0.595-0.617); VT = the 2-min perp tape on a 10-min grid
  over the prior 6 h, no candles (WTI 0.357-0.457, Brent 0.364-0.417, gold 0.221-0.274, silver 0.332-0.462, copper 0.176-0.233, gas 0.514-0.775).
  A 14-day vol is shown only as a sensitivity (it overlaps V7). No ladder price enters either vol or the level.
- Frames: the latest 30-min frame at or before settle minus 4 h / 2 h / 1 h (actual tau 4.32-4.38 / 2.28-2.32 / 1.25-1.31 h; the 12-21 recorder
  produced frames at about 31-minute spacing). Brier sets: rungs quoted on both sides with spread <= 5c ("all"; 3-28 per ladder-horizon), and the
  subset where the ladder mid or the V7 fair lies in [0.05, 0.95] ("either"), the latter so that neither side's selection flatters it.
- Taker fee: ceil(0.07 * C * P * (1 - P)) rounded up so that fee + cost is a centicent (Source 2; per contract at C = 100: 0.89c at 85c,
  1.75c at 50c, 0.07c at 99c). Taker buys at the ask only where the top-of-book ask size is at least 1 contract; depth beyond the touch is not in the frames.
- Clock: slow (30 min). No orders are placed by this idea; it is a passive scorer.
- Rerun (read-only on `data/`; `python3 research/notes/ladderfair106_scorecard.py`, output `research/notes/ladderfair106_scorecard.out.txt`,
  deterministic, seeds fixed). `--dates` and `--ext TICKER=0|1` extend it to later settles. `data/meta/perp_tape.json` is a rolling 24 h window,
  so I archived the 12-21 slice in `research/notes/ladderfair106_tape_archive.json` (the script unions it back in). Later days need the run within
  about 24 h of each settle or the tape-based items (VT, basis at the settle) are lost.

## Results
All figures are in `research/notes/ladderfair106_scorecard.out.txt`; section numbers below are that file's. **n = 6 ladders on 1 date.** Gold,
silver and copper co-move and WTI and Brent co-move, so the independent draws are fewer than 6. The "90% CI" are bootstrap intervals **over
the 6 ladders** (20,000 resamples) and ignore the common-day factor: they are not evidence of significance, and with n dates = 1 there is no
date-level interval at all.

**1. Brier, ladder mid vs perp-implied digital (section 3).** Each ladder is one subject: its mean over its scored rungs, then over the
three horizons. D = Brier(ladder) - Brier(perp); positive would mean the perp fair is better.

| rung set | pool | ladders | mean Brier ladder | mean Brier perp V7 | mean D7 [90% CI over ladders] | ladders where V7 is better | mean DT (VT) [90% CI] | ladders where VT is better |
|---|---|---|---|---|---|---|---|---|
| all | all 6 | 6 | 0.0582 | 0.1283 | -0.0701 [-0.1808, -0.0069] | 0 of 6 | -0.0663 [-0.1737, -0.0044] | 1 of 6 |
| all | ex natgas (post hoc) | 5 | 0.0593 | 0.0724 | -0.0131 [-0.0244, -0.0047] | 0 of 5 | -0.0106 [-0.0231, -0.0009] | 1 of 5 |
| all | ex natgas and Brent (post hoc) | 4 | 0.0566 | 0.0633 | -0.0067 [-0.0101, -0.0030] | 0 of 4 | -0.0035 [-0.0078, +0.0028] | 1 of 4 |
| either | all 6 | 6 | 0.0814 | 0.1681 | -0.0867 [-0.2137, -0.0110] | 0 of 6 | -0.0803 [-0.2030, -0.0065] | 1 of 6 |
| either | ex natgas (post hoc) | 5 | 0.0816 | 0.1021 | -0.0205 [-0.0385, -0.0078] | 0 of 5 | -0.0162 [-0.0352, -0.0021] | 1 of 5 |

By horizon (all, 6 ladders): D7 = -0.0153 [-0.0752, +0.0326] at 4 h (perp better in 2 of 6), -0.0883 [-0.2105, -0.0193] at 2 h (0 of 6), -0.1067
[-0.2411, +0.0018] at 1 h (2 of 6). Ex natgas and Brent the two are a tie at 4 h (D7 +0.0008, 1 of 4) and 1 h (+0.0023, 2 of 4); the ladder wins
only at 2 h (-0.0230, 0 of 4), where the WTI ref sat 1.0-2.2 sd below the settle (script section 2). Natural gas is the outlier: ladder 0.053 vs
perp 0.408 (the perp ref is 0.082-0.087 above the settlement, Results 3). The "ex" rows were chosen after seeing section 6 and are labels, not
tests. Reading: the perp-implied digital is never better in the pooled number, and where the perp ref is a faithful level (4 ladders) it is
about as good at 4 h and 1 h and worse at 2 h. No Kalshi price was needed for the perp fair; the ladder simply knows the settlement series.

**2. Calibration by price bucket (section 4, 4b).** On ladder mids (3 horizons pooled, two-sided <= 5c rungs): mid 0.00-0.05 (n 27, mean mid
0.027) YES rate 0.000; 0.05-0.15 (n 15, 0.085) 0.000; 0.15-0.35 (n 15, 0.235) 0.133; 0.35-0.65 (n 22, 0.495) 0.545; 0.65-0.85 (n 17, 0.724)
0.941; 0.85-0.95 (n 23, 0.901) 1.000; 0.95-1.00 (n 40, 0.972) 1.000. Longshots were overpriced and favourites underpriced, as the favourite-longshot
literature says. The perp V7 fair in the same buckets was far worse (0.361 vs 0.000 in the lowest bucket, 0.475 in the next; natural gas
dominates). Taker economics by side price, fee included (per contract): ask < 0.10: 286 obs, 0 wins, -2.60c; 0.10-0.20: 28 obs, 0 wins,
-14.16c; 0.20-0.35: 16 obs, 2 wins, -16.77c; 0.35-0.65: 44 obs, 21 wins, -2.71c; 0.65-0.80: 23 obs, 19 wins, +10.60c; 0.80-0.90: 21 of 21,
+13.57c; 0.90-0.99: 47 of 47, +4.01c; 0.99+: 37 of 37, +0.93c. These are 6 settle values replayed across rungs. Under the calibrated-ladder
null, buying favourites (ask >= 0.80) earned +6.09c / +4.41c / +2.83c at 4 / 2 / 1 h against a null mean of -1.37c / -1.30c / -1.12c, with
the observed value equal to the null's best case (every favourite won) and p = 0.178 / 0.263 / 0.447; longshots -7.98c / -7.86c / -5.06c vs
null -1.59c / -1.45c / -1.15c, p(<=) = 0.267 / 0.197 / 0.457. **Consistent with luck on one day and with a real bias; the sample cannot say which.**

**3. Settlement-source basis (section 6, 8).** Perp ref at the last tape row at or before the settle, against the settled interval:

| ladder | settle | perp ref | S* in | ref - S* range | verdict | rungs the ref would resolve wrongly |
|---|---|---|---|---|---|---|
| WTI | 19:30Z | 81.68 (age 78 s) | (81.49, 81.99] | -0.31 to +0.19 | inside | 0 of 23 |
| Brent | 22:00Z | 89.32 | (88.50, 89.00] | +0.32 to +0.82 | **outside by 0.32 (0.36%) = 1.1 one-hour sd; about 44c of an at-the-money digital** | 1 of 19 (K = 89) |
| gold | 22:00Z | 3618.80 | (3618, 3628] | -9.2 to +0.8 | inside, but the interval is $10 wide | 0 of 28 |
| silver | 22:00Z | 42.10 | (42.00, 42.25] | -0.15 to +0.10 | inside | 0 of 27 |
| copper | 22:00Z | 5.4986 | (5.48, 5.50] | -0.0014 to +0.0186 | inside; tightest interval ($0.02) | 0 of 13 |
| natural gas | 22:00Z | 3.217 | (3.130, 3.135] | +0.082 to +0.087 | **outside by 0.082 (2.55%) = 4.0 sd** | 13 of 58 (3.135 to 3.195) |

The ladder centre in the 21:47Z frame was inside the interval for Brent (88.75; ref minus centre +0.65, matching LADDERFAIR-105's 0.63-0.74
offset) and for natural gas (3.134; ref minus centre +0.084), and WTI (81.51 at 19:12Z). **The $1-2 gold basis of P8-03 cannot be tested:** a $10
interval has no power against it (ref minus S* spans -9.2 to +0.8), and the settlement series itself (Pyth 1-minute candle) is not in `data/`.
Mid sits above ref on the perps at 22:00Z by 0.46 (Brent, the book widens at the 22:00 daily break), so ref, not mid, is the level used.

**4. The perp-fair taker bot against outcomes (section 5).** Rule: at each of the three frames buy any side whose perp fair exceeds the ask plus fee by
the margin (ROBUST = the smaller edge of V7 and VT), one contract per (rung, side), bought once; margins 0 / 3 / 5 / 8c are a fixed grid
(3c is P1-01's margin, 5c is P6's `edge_min`), not selected on outcomes.

| rule, margin | trades | ladders | stated edge at fill | realised net per contract (pooled) | ladder-level mean net [90% CI over ladders] | ladders with net > 0 |
|---|---|---|---|---|---|---|
| ROBUST 0c | 65 | 6 | +15.48c | -3.73c | +1.22c [-5.62, +9.05] | 3 of 6 |
| ROBUST 3c | 41 | 6 | +24.20c | -3.48c | +5.84c [-2.97, +14.31] | 3 of 6 |
| ROBUST 5c | 32 | 5 | +30.30c | -9.44c | -9.09c [-19.41, +4.43] | 1 of 5 |
| ROBUST 8c | 26 | 4 | +35.82c | -10.97c | -5.41c [-18.02, +13.48] | 1 of 4 |
| V7 5c | 36 | 5 | +29.89c | -6.43c | -1.86c [-11.64, +8.64] | 2 of 5 |
| VT 5c | 38 | 6 | +26.76c | -10.12c | -7.78c [-19.10, +4.33] | 2 of 6 |

At 5c ROBUST, per ladder (trades; net per contract; $ on one contract per rung): WTI 2, -24.82c, -$0.50; Brent 5, +21.65c, +$1.08; gold 2, -9.56c,
-$0.19; silver 0; copper 1, -17.99c, -$0.18; natural gas 22, -14.71c, -$3.24; total -$3.02. **22 of the 32 trades (69%) are natural gas, the
series whose ref is 4 sd off the settlement; the only profitable ladder is Brent, and its 5 trades are one subject (the 4 h frame, three YES buys
that won because the settle landed above 88.50 (perp ref 88.65, ladder centre 88.11 at that frame); at the 2 h frame the same rule bought Brent 89 / 89.50 YES at 4-12c and lost).** The stated edge is
6-10 times the usual 3-5c of this desk and the realised result is the wrong sign: LESSONS "a booked edge several times the usual one is a stale
input or a model error". Post-hoc subsets (labels only): ex natgas ROBUST 5c: 10 trades on 4 ladders, pooled +2.15c, ladder-mean -7.68c, 1 of 4 ladders
positive; ex natgas and Brent: 5 trades, -17.35c, 0 of 3. Section 7 adds that the sign of the perp-versus-ladder disagreement flips within the
same day (Brent: ref right at 4 h, ladder right at 2 h and 1 h).

**5. What this sample can detect (section 6b).** With the across-ladder sd of net P&L per contract (18.1c at the 5c margin, 11.9c at 0c; estimated from only
5-6 ladders): 20 ladder-days detect a mean of 6.6c (5c margin) or 4.4c (0c) at one-sided 5% if the ladder-days were independent; 14.8c / 9.8c if
the unit is the date (5 series co-move). 35 ladder-days: 5.0c / 3.3c independent, 11.2c / 7.4c by date. The edges at stake (+1c to +3c) are below all
of these: detecting +1c with these sds needs (1.645 x 11.9 / 1)^2 = 383 to (1.645 x 18.1 / 1)^2 = 887 independent ladder-days, i.e. 77-177 dates of 5 series if the series were independent (they are not): not before mid-2027.

## Expected edge net of fees and spread, and capacity
**Claimed edge: none (0c).** The arithmetic that backs "none": taker fee at an 85c ask = ceil(0.07 * 100 * 0.85 * 0.15) = $0.8925 per 100 = 0.89c; a
perp-fair 5c margin leaves a stated edge of +30.30c at fill and a realised -9.44c (32 trades, Results 4), a 39.7c gap that is the settlement basis and
one day's draw, not a measurement of mispricing. Buying 80-99c favourites netted +0.93c to +13.57c per contract on 105 observations, but those are 6
settle values (null mean -1.1 to -1.4c, p 0.18-0.45), the fee at 99c is only 0.07c while one loss costs 99c (a 1% miss rate pays nothing), and top-of-book
sizes were not scored. Capacity: none to size; the scorecard places no orders. Cost of the scorecard: one script run per settle date.

## Kill condition (pre-declared)
**Pre-registered on 2026-12-22, before any 12-22 settle. The evaluation sample is ladder-days from 12-22 on; 12-21 is the design sample and is excluded** (every "today" figure below is the 12-21 design sample and already meets K1-K3, so a pass on new dates would have to overturn it). Unit = ladder-day (series, settle date) for KXWTI, KXBRENTD, KXGOLDD, KXSILVERD, KXCOPPERD
(KXNATGASD is reported, excluded from K1-K3: P3's series, known perp basis since P3-01). Scored with `ladderfair106_scorecard.py --dates ...`, same
frames (4 / 2 / 1 h), same two vols, outcomes from the public `result`. Evaluated once, **after the last settle on or before 2026-12-31 (22:00Z)**, on
whatever has settled by then; expected 6-7 settle dates (12-22, 23, 24, 28, 29, 30, 31; whether 12-24/12-25 list a ladder is unverified), so about 30-35
ladder-days, and the evaluation needs at least 20 ladder-days on at least 4 dates or it is deferred to the next 5 dates. **Kill the idea family "price rungs
off the perp ref as fair and take" (LADDERFAIR-101/601-style takers and any mutant of them), and close this idea, if any one of:**
- **K1 (money):** the mean over ladder-days of the per-ladder-day net P&L per contract of the ROBUST 5c rule is <= +1.0c (the +1c bar of LADDERFAIR-601's own
  kill rule). Today on the same 5 ladders: -7.68c (ex natgas, 4 traded).
- **K2 (settlement basis):** on at least 20% of ladder-days the perp ref at the settle lies outside the settled interval by at least 0.5 one-hour sd, or
  resolves at least one rung the wrong way. Today ex natgas: 1 of 5 ladders (Brent, 1.1 sd) = 20%; with natgas 2 of 6.
- **K3 (accuracy):** the perp-implied digital (V7 and VT both) has a worse Brier than the ladder mid ("either" set, three horizons pooled) in at least 70% of
  ladder-days. Today ex natgas: V7 5 of 5, VT 4 of 5 worse.
None of K1-K3 can be met by "no data": a missing settle result is fetched from the public `get_market`, and a day that cannot be scored (no frame
within 4 h) counts as a failure of the recorder, reported, not as a pass. **The scorecard cannot pass anything before 2026-12-31:** surviving K1-K3 is not
evidence of edge (Results 5: the smallest detectable mean at 35 ladder-days is 5-11c).

**What the first 20 settled ladder-days must show for the family to stay alive** (necessary, not sufficient; reachable at the 12-28 settle if 12-25 is not
a settle date): (a) none of K1-K3 triggered at that point; (b) at least 25 ROBUST-5c trades spread over at least 4 series and no series above 40% of
trades (today natural gas 69%); (c) the gap between stated edge at fill and realised net under 5c (today 39.7c); (d) the perp ref inside the settled interval
(or within 0.5 sd) on at least 80% of ladder-days (today 4 of 6 = 67%, 4 of 5 = 80% ex natgas). Any seating decision additionally needs a date-level
bootstrap with at least 30 settled dates (about early February 2027) and a lower 80% bound above +1c.

**Earliest tick a bot could fill:** none is needed for the scorecard. The first scored frames of the next settles are the last frames at or before 15:30Z on 12-22 (4 h before the 19:30Z
WTI settle) and before 18:00Z (4 h before the 22:00Z settle). This idea is open and unclaimed at about 04:30Z on 12-22; a quant would have to claim, gate and seat a
bot before then, which I cannot see happening, so the earliest realistic first fill is the 4 h tick of 12-23 (frames at or before 15:30Z and 18:00Z), and that bot would
be a test of K1 only, at probe size.

## Risks and failure modes
- **n.** 6 ladders on 1 date (LESSONS "a ladder is one subject"; P3-02). Rung observations (286 + 105 + ...) are not draws; every claim above is at ladder level, and the
  date-level interval does not exist. Treat all of Results 1-4 as a description of one Monday.
- **Inferred outcomes.** 141 of 168 rung results are monotone inferences from 27 known ones. If a rung settled non-monotonically (a rules or feed anomaly) the scoring of
  that rung is wrong; the script asserts consistency with every known result only.
- **Post-hoc subsets.** "Ex natgas" and "ex Brent" were chosen after seeing section 6. They are labels; the headline rows use all 6. The Brent 4 h cell (+21.65c) is the
  only positive cell and is exactly the cherry-picked one-subject kind LESSONS P8-01 calls "unproven".
- **WTI settle clock (LESSONS P4-04, P1-01).** The 19:30Z settle time rests on LADDERFAIR-104's evidence (the ladder froze after 19:30Z) and KXWTIDIRY's text; the KXWTI
  rule text names no time. If the true settle is later, WTI's tau and the 2 h and 1 h frames shift. Not re-run under the other clock.
- **Basis limits.** Intervals are $10 for gold, $0.25 silver, $0.02 copper, 0.005 gas: gold cannot confirm or refute a $1-2 basis; the settlement series (Pyth 1-minute candle)
  is not in `data/`; tape rows are stamped at engine fetch time (about 1-2 min of timing noise, $0.20 of gold, $0.05 of Brent), so "at the settle" is approximate.
- **Quote timing.** Frame quotes are fetched over the 91-121 s after the frame `ts` (LESSONS "fills are stamped at tick start"); top-of-book only, no depth (LESSONS "depth and
  summary books disagree"), so the bot rows overstate what a taker could have filled and say nothing about size.
- **Vol.** V7 and VT differ by up to 1.6x (silver 2 h: 0.358 vs 0.462; copper 1 h: 0.296 vs 0.176); the result that the perp fair is not better holds under both and under
  V14, but I did not test vol floors, a fat-tailed fair or a basis-corrected level, which are what LADDERFAIR-103/105 try.
- **Overfitting by repetition.** Rerunning on 12-22 and then choosing which variants to keep would be selection; the cuts above (K1-K3, margins, frames) are fixed before 12-22.
- **Lessons this could repeat:** P8-01 (one unsettled/one-subject P&L treated as proof; the Brent +$1.08), P3-01 (a booked edge 3x+ the usual is a basis flag; natural gas +37c stated),
  P1-01 and P6-01 (vol inputs: both vols are shown beside every edge), P8-03 (a gold interval too wide to test the basis it is cited for), and "a kill test the fund cannot reach":
  K1-K3 are reachable by 12-31 by design, and the promotion test is stated as unreachable rather than quietly watered down.

## Sources (each opened by the author; the reviewer opens them again)
- [Makers and Takers: The Economics of the Kalshi Prediction Market (Burgi, Deng, Whelan, CESifo WP 12122)](https://www.ifo.de/DocDL/cesifo1_wp12122.pdf) - fetched 2026-12-22 (the fetch tool returned a stored copy dated 2026-12-21). "The average return on contracts for Makers was -11.99% while for Takers it was -31.46%"; "Average loss rates for contracts costing 10c and under are over 60%"; sample 313,972 prices, 46,282 contracts, 12,403 events; Table 8 tests financials, climate and weather, crypto, politics, entertainment, economics, other and does not mention commodities; the favourite-longshot coefficient is largest for crypto (0.058).
- [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf?) - fetched 2026-12-22. Taker fee = round up(M x 0.07 x C x P x (1 - P)), M the per-contract multiplier (default 1); rounding "such that the fee + positionCost is rounded to a centicent"; the listed zero-taker-fee series (KXBTCY, KXETHY and a few event series) do not include any commodity ladder here.
- Kalshi public `get_market` (connector, read-only, fetched 2026-12-22T04:29Z; status finalized, field `result`): KXGOLDD-26DEC2117-T3628 = no; KXBRENTD-26DEC2117-T88.50 = yes; KXCOPPERD-26DEC2117-T5.50 = no; KXSILVERD-26DEC2117-T42 = yes, T42.25 = no, T42.50 = no; KXNATGASD-26DEC2117-T3.050 = yes, T3.100 = yes, T3.125 = yes, T3.130 = yes, T3.135 = no, T3.140 = no, T3.150 = no. Rule text (all of them): "If the close price of the 1-minute candlestick for <commodity> on December 21, 2026 at 5:00 PM EST is above <K> ..., then the market resolves to Yes"; "The settlement value is rounded to the nearest 2 decimal places" (3 for natural gas). (`get_event_odds` returned HTTP 429 and was not used.)
- `FUND.md` (section 1), `roles/_COMMON.md`, `LESSONS.md` (read in full), `research/IDEA_TEMPLATE.md`.
- `research/ideas/LADDERFAIR-101.md`, `LADDERFAIR-103.md`, `LADDERFAIR-104.md`, `LADDERFAIR-105.md`, `LADDERFAIR-601.md`, `LADDERFAIR-603.md` (the first 2-6 kB of each read; used for the WTI 19:30Z settle clock, the Brent ladder offset of 0.63-0.74, the +1c kill bar and the 5c `edge_min`).
- `research/notes/gold-settlement-basis-2026-12-22.md` (first 150 lines: the $10 gold interval and P8-03's $1.3 mid-over-ref median) and `research/notes/code/p6_gold_settlement_basis.py` (conventions: candle `ts` = end label, weekend closure).
- Data, read-only: `data/snaps/2026-12-19` to `2026-12-22` (103 frames, 2026-12-19 23:36Z to 2026-12-22 03:56Z), `data/meta/settled.json` (17 entries), `data/meta/rules.json`, `data/meta/perp_tape.json`, `data/cache/perp_candles.json`.
- Produced here: `research/notes/ladderfair106_scorecard.py`, `research/notes/ladderfair106_scorecard.out.txt`, `research/notes/ladderfair106_tape_archive.json`.

## Review (source check, 2026-12-22)
VERIFIED WITH CORRECTIONS. Re-opened: Burgi, Deng and Whelan CESifo WP 12122 (makers -11.99%, takers -31.46%; contracts under 10c lose over 60%; commodities not mentioned) - matches, and the idea correctly does not claim commodity evidence. Kalshi fee schedule - matches. Connector `get_market` results not re-run (stored in the idea with ids). Corrections: (1) n is 6 ladders on one date (12-21) with a common-day factor the bootstrap ignores, so every interval is descriptive; the favourite/longshot split (p = 0.18-0.45 under the calibrated null) is not evidence of bias. (2) Natgas (22 of 32 trades) and Brent drive the pooled loss; the 'ex natgas/Brent' cut is post hoc, as labelled. (3) All three kill conditions already fire on the design sample, by design; they only matter on 12-22 onward. (4) perp_tape.json is a rolling 24 h window: the archive file must be kept and the scorecard re-run within 24 h of each settle. status stays open.
