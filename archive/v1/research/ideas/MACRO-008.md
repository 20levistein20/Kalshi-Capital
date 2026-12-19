---
id: MACRO-008
title: AAA gas same-number duplicates - KXAAAGASD (daily) vs KXAAAGASW (weekly) vs KXAAAGASM (month-end) on shared settlement dates, and adjacent dates (maker only) - negative / unmeasured
family: macro
mandate: P5
author: P5 researcher (Opus)
status: open
claimed_by: null
created: 2026-12-09
---

## Hypothesis
Kalshi lists the AAA U.S. average regular gas price under three threshold series:
- KXAAAGASD, "US gas prices tomorrow": 0.5c strikes over a narrow 4-9c range.
- KXAAAGASW, "US gas prices this week": 2c strikes, settling on a Monday.
- KXAAAGASM, "Gas prices in the US in <month>": 10c strikes, settling on the month's last day.

Every market reads "If average regular gas prices for United States are strictly greater than $x on <date> according to AAA". The source (gasprices.aaa.com) and the 04:59Z close are the same in all three. So on a date that two series share, a strike that appears in both ladders is literally the same contract. A post-only maker on the thinner listing could quote around the price of the deeper one and hold to settlement. On adjacent dates, the weekly should equal the daily convolved with a small one-day change. The width of that change can be read from the daily ladder itself.

**Finding (honest negative, 2026-12-09).**
1. **The identity is real.** Rules are identical. On the two shared dates checked (Nov 30, which all three series shared, and Dec 7, shared by the daily and weekly) the series settled consistently.
2. **The tradeable gap is unmeasured.** The fund's snapshots (Dec 2 00:09-04:45Z and Dec 9 01:36-15:53Z) contain **zero shared-date windows**. I found **0 episodes** of a gap above maker fee + 2c, because there was nothing to compare. The connector has no price history.
3. **What can be measured argues against a maker.**
   - A shared date is live only during the daily's one-day life, the last ~16 h before the 04:59Z close.
   - In that window the near-money daily strikes re-price fast. The median 30-min mid move is 4.5c with 6-24 h left and 10c in the last 6 h (max 29c).
   - One near-money daily strike went from 72c to 97-99c in the final 3 hours, with 8,792 contracts printed in the last hour.
   - A quote that rests 210 s (LESSONS P3-01) is exposed to a fair-value move of about 1.5-5c. That is the same size as the 2c-plus gap the idea would have to earn.
4. **The adjacent-date variant is a forecast, not an identity.** The weekly's implied drift was off by 2.2-2.7c over 5 days in the one case I could check. That is more than the edge.

Verdict: **do not build a bot.** At most, run a no-order shadow log on the next 4 shared dates, using the engine snapshots that already record all three series. The kill condition below decides it. The useful by-product is item 3 of "Risks": a cheap anchor improvement for P5-03.

## Mechanism (why the edge exists and who is on the other side)
The claimed mechanism is segmented liquidity on one number:
- the daily ladder trades heavily for one day;
- the weekly is deep and tight (1c) but turns over slowly;
- the month-end ladder is thin in flow and charges a maker fee.

The would-be counterparty is a taker who trades one listing without looking at its twin. The evidence says the opposite about **who is informed**:
- On Dec 2 (final 5 h) and Dec 9 (first 3 h), the near-money daily strikes had flow in **every** 30-min interval.
- Their volume was 6,000-15,000 contracts/h, against 250-780/h on near-money weekly strikes and 150-190/h on the month-end ladder (computed from snapshot Δvol).
- The large late-evening repricings happen in the daily.

So on a shared date the "thin" listing is the weekly or monthly, and it is the **stale** side. A maker resting there at the daily-implied fair is hit exactly when the daily has moved and the quote has not been pulled. That is the information-timing pick-off that MACRO-004 / P5-03 exploit as a *taker*, so a maker would be on the losing side of it. A maker resting on the daily against the weekly anchor is anchored to the stale book. In either direction the counterparty is better informed than the quote.

## Markets and data
**Rules and settlement (Kalshi public MCP `get_market` / `get_event_odds`, 2026-12-09 16:30-16:33Z).**

| Series | Event title | Example rules | Close | Exp. expiration | Maker fee |
|---|---|---|---|---|---|
| KXAAAGASD | "US gas prices tomorrow" | "...strictly greater than $3.4700 on Dec 10, 2026 according to AAA" | 04:59Z on the date (23:59 ET the evening before) | 15:00Z on the date | none (`fee` ['k',1.0,0]; not in `config/fund.json` maker_series) |
| KXAAAGASW | "US gas prices this week" | "...strictly greater than $3.4600 on Dec 7, 2026 according to AAA" | 04:59Z Monday | 15:00Z Monday | none (['k',1.0,0]) |
| KXAAAGASM | "Gas prices in the US in Nov 2026?" | "...strictly greater than $3.50 on Nov 30, 2026 according to AAA" | 04:59Z on the last day (M-26NOV30 and M-26DEC31) | 15:00Z | **yes** (['k',1.0,1]; listed in maker_series) |

- All three name settlement source AAA, https://gasprices.aaa.com/. All are `mutually_exclusive: false` and DIRECNET.
- The ticker date token is the settlement date in all three series: D-26DEC07 and W-26DEC07 are "on Dec 7", M-26NOV30 is "on Nov 30".
- Settlement times came from the market metadata update after finalisation:
  - dailies settled about 12:05-12:06Z (D-26NOV30 12:06:01Z, D-26DEC02 12:05:51Z, D-26DEC09 12:05:41Z), with one exception, D-26DEC07 at 14:29Z;
  - the weekly settled at 14:00-14:17Z;
  - the monthly M-26NOV30 at 13:53Z.

  All of these are after the common 04:59Z close, so differences in settlement timing do not matter.

**Settlement consistency on shared dates (finalised markets).**
- **Nov 30, 2026 (all three shared).** D-26NOV30-3.5000 YES, W-26NOV30-3.5000 YES, M-26NOV30-3.50 YES. Lifetime volume 31,221 / 413,872 / 742,667, OI 30,250 / 80,987 / 124,833.
- **Dec 7, 2026 (D and W).**
  - Daily: D-3.4700 YES (vol 8,520), D-3.4750 YES (129,933), D-3.4800 NO (79,763).
  - Weekly: W-3.4600 YES (450,852, OI 156,967), W-3.4800 NO (366,523).
  - So AAA Dec 7 was in (3.475, 3.480], and the identical contract D-3.48 = W-3.48 settled NO in both series.
- Other AAA values pinned by finalised dailies:
  - Dec 2 at or below 3.50 (D-26DEC02-3.5000 NO);
  - Dec 9 in (3.460, 3.465] (D-26DEC09-3.4600 YES, -3.4650 NO).

**How often dates are shared.**
- D with W: every Monday. Daily events exist for Mondays: D-26NOV30 and D-26DEC07 were listed and settled. That is about 4.3 per month.
- D with M: every month-end, 12 per year. Next: D-26DEC31 vs M-26DEC31, Thursday Dec 31, 2026.
- W with M: only when a month ends on a Monday (2026-08-31, 2026-11-30, 2027-05-31; computed). D is then shared too.
- Each shared window is the daily's life only, from listing to the 04:59Z close.
  - D-26DEC10's markets carry metadata 13:00:01Z Dec 9 and first appear in the 13:21Z snapshot, so the window is about 16 h.
  - Event-metadata stamps of earlier dailies (07:09Z Dec 6, 11:00Z Nov 29) suggest the listing time varies, so 16-22 h.
- **Coinciding strikes are few.**
  - Daily range: about 3.425-3.48 on Dec 9 and 3.45-3.49 on Dec 10, so 3-4 weekly 2c strikes fall inside it.
  - A 10c monthly strike falls inside the daily range only if the price is near a multiple of 10c (D-26NOV30-3.5000 existed). Expect 0-1 shared strike per month-end.
  - Of the shared strikes, usually only 1-2 have a mid between 10c and 90c.

**Ladder-implied distributions** (probit fit of mid on strikes with spread ≤ 6c and mid in 3-97c; script `.../scratchpad/gas/ladders.py`):

| Snapshot (UTC) | Daily (date) | daily mean / sd | Weekly (date) | weekly mean / sd | Month-end Dec 31 mean / sd |
|---|---|---|---|---|---|
| Dec 2 00:09-01:41 | D-26DEC02 (final 5 h) | 3.4954-3.4961 / 0.28-0.32c | W-26DEC07 | 3.5008-3.5018 / 3.5c | 3.502-3.505 / 24.5c |
| Dec 9 01:36-12:50 | D-26DEC09 (no fit: one strike in range) | - | W-26DEC14 | 3.439-3.451 / 2.2-3.0c | 3.402-3.415 / 16.1-16.7c |
| Dec 9 13:21-15:53 | D-26DEC10 (first 3 h) | 3.4682-3.4689 / 0.62-0.75c | W-26DEC14 | 3.4405-3.4465 / 2.4-2.7c | 3.407-3.413 / 16.2-16.7c |

**Adjacent dates are not an identity.**
- The daily ladder puts the one-day change at sd ≈ 0.6-0.7c 13-16 h before close (D-26DEC10) and 0.3c in the final 5 h (D-26DEC02).
- A random walk would then give the 4-day-ahead weekly about √4 × 0.65 ≈ 1.3c. The weekly prices 2.4-2.7c, because the drift itself is uncertain.
- On Dec 9 afternoon the two ladders imply a drift of **-2.2 to -2.8c over Dec 10 → Dec 14** (daily mean 3.4689, weekly 3.4405-3.4465).
- The one testable case went the other way:
  - On Dec 2 the weekly (W-26DEC07) implied 3.501, against the daily D-26DEC02 at 3.496, i.e. a slight rise.
  - Dec 7 settled in (3.475, 3.480], so the weekly mean was **2.2-2.7c too high** over 5 days.
- A 2c weekly strike near the money changes by about 10-15c of probability per 0.3c of drift error at a 1c-wide final-day sd. An adjacent-date fair is therefore a drift forecast with error larger than any fee-clearing edge. LESSONS ("the model usually moves to Kalshi's price") applies. On the Saturday before a Monday (daily for Sunday vs weekly for Monday), only one day's drift is unknown. That is the best case, and it is still a forecast with no lock.

**Spreads, depth and flow** (30-min snapshot pairs; "near" = mid 10-90c; script `.../scratchpad/gas/flow.py`):

| Series, day | near-money spread (median; range) | near-money contracts/h | share of 30-min intervals with any flow | far strikes, contracts/h |
|---|---|---|---|---|
| D, Dec 2 (final 5 h) | 1c; 1c (n=6) | 5,969 | 1.00 | 3,318 |
| D, Dec 9 (D-26DEC10 first 3 h) | 4c; 1-8c (n=22) | 14,967 | 1.00 | 5,444 |
| W, Dec 2 (5 days out) | 1c; 1-3c | 249 | 0.58 | 43 |
| W, Dec 9 (5 days out) | 1c; 1-10c | 781 | 0.65 | 337 |
| M, Dec 2 | 2c; 1-4c | 188 | 0.33 | 29 |
| M, Dec 9 | 1c; 1-3c | 146 | 0.32 | 4 |

Live books (`get_event_odds` 16:30:13Z and 16:30:30Z; `get_market_orderbook` about 16:31Z, no timestamp):
- D-26DEC10:
  - 3.46: 93/94 (1,048 / 1,044).
  - 3.465: 76/84 (6 / 15).
  - 3.47: 27/32 (5 / 25). The book shows a best YES bid of 29 x1 and best NO bid of 68 x10, so 29/32.
  - 3.475: 2/3.
- W-26DEC14:
  - 3.42: 89/90 (1,045 / 3,037).
  - 3.44: 60/61 (3,013 / 20). The book shows YES 61 x1,027 / NO 38 x2,000, so 61/62.
  - 3.46: 26/27.
  - 3.48: 8/9 (2,062 / 2,020).
- M-26DEC31-3.400: YES 50 x3,087.57 / NO 49 x2,000, so 50/51.

So the daily is the *wide, thin-depth* book near the money (5-8c, single-digit sizes) but has the flow. The weekly and month-end books are 1c wide and thousands deep but slow.

**Information arrives inside the shared window** (episodes tape in `data/episodes/2026-12-0{1,2,9}/steps.jsonl.gz`, deduplicated, 186 gas prints; snapshots).
- D-26DEC02-3.4950 printed:
  - 0.67-0.72 at 01Z Dec 2;
  - 0.73-0.92 at 02Z (454 contracts);
  - 0.82-0.92 at 03Z (931);
  - **0.97-0.99 at 04Z (8,792 contracts, 29 prints)**, before the 04:59Z close.
- D-26DEC09-3.46 snapshot mid:
  - 32.5c at 01:36Z, 46c at 02:07Z, 37.5c at 02:37Z, 49c at 03:08Z, 78c at 03:38Z, 84.5c at 04:09Z, 97.5c at 04:39Z;
  - lifetime volume 114,768 → 197,087 over those 3 h.
- The outcome is largely revealed in the final 2-3 hours (about 21:00-23:59 ET). I could not establish the source: some public data leads the AAA print, and I did not identify it.
- On a shared Sunday or month-end, the weekly and monthly twins sit in the same reveal window.

Near-money 30-min |Δmid| (script `.../scratchpad/gas/move.py`):

| Ladder, time to close | n | median | p90 | max |
|---|---|---|---|---|
| daily, 6-24 h to close | 16 | 4.5c | 8c | 18.5c |
| daily, last 6 h | 12 | 10c | 15c | 29c |
| weekly, more than 24 h out | 144 | 0.5c | 5.5c | - |
| month-end, more than 24 h out | 157 | 0c | 1c | - |

Scaled by √(210/1800) to the fund's ~210 s maker exposure (LESSONS P3-01), the anchor moves during one exposure by:
- 6-24 h to close: median about 1.5c, p90 about 2.7c;
- last 6 h: median about 3.4c, p90 about 5.1c.

This scaling assumes diffusion. The 04Z jump on Dec 2 was not diffusive.

**Fill feasibility (LESSONS P2-02 / P6-01 rule).** No shared-date tape exists in the fund's data, so whether prints reached the levels a maker would rest at (gap ≥ 2c from the twin) is **unmeasured**. What exists:
- The weekly printed only 6 recorded times in the episodes (Dec 1 23:36Z to Dec 2 01:07Z, 6-31 contracts each). The recorder tapes only top-traded markets on slow ticks, so this is a floor.
- Weekly 30-min intervals 5 days out had flow 58-65% of the time near the money.
- Only 32-33% of month-end intervals had flow.

A maker on the month-end twin would therefore fill rarely. A maker on the weekly would fill mostly when the daily had just moved, which is adverse selection rather than an independent taker.

**Data a bot would need:** all of it is from Kalshi, with no external feed.
- Both ladders' top of book for the same date token. Match `m.series` exactly: `ctx.series("KXAAAGAS")` is a prefix match that also returns KXAAAGASMIN/MINM/MAX/MAXM and the state series KXAAAGASCD*, which are different numbers.
- `ctx.rules` to assert the same "on <date>" text.
- `ctx.watch` on the quoted twin for prints.
- Clock: fast (2 min), and it would still be too slow in the last 6 h.

## Expected edge net of fees and spread, and capacity
**Fees** (`engine/fees.py`: taker ceil(0.07·C·P(1-P)), maker ceil(0.0175·C·P(1-P)) only where the series charges it; per-series flags from `config/fund.json` maker_series and the market `fee` field):
- KXAAAGASD and KXAAAGASW makers pay **0**.
- A KXAAAGASM maker at 0.50 on C=100 pays ceil(0.4375) = $0.44, so 0.44c/contract.
- A taker at 0.50 on C=100 pays $1.75, so 1.75c/contract.
- Episode threshold, gap at mid beyond maker fee + 2c: **2.0c for a D/W twin, 2.44c for a D/M twin** (at P=0.5).

**Episode count:** **0 measured.** No snapshot ever held two listings for the same date. The only overlap in the fund's history (D-26DEC02, W-26DEC07, M-26DEC31) is three different dates.

**Maker-only rule sketch** (for the shadow log; not to be built unless the kill test passes):
1. **Pairing.** For each date token X with two of {KXAAAGASD-X, KXAAAGASW-X, KXAAAGASM-X} live, pair the identical strikes. Compare floors after `float()`: KXAAAGASM uses tickers like `-3.400` and `-3.50`, and KXAAAGASW uses `-3.4800`. Assert that both `ctx.rules` texts contain the same "on <Mon D, YYYY>" date.
2. **Anchor and target.** The anchor is the daily (it has the flow), but only if its spread on that strike is ≤ 2c. The twin is the weekly or month-end.
3. **Fair.** fair = daily mid. No convolution and no drift model: the strikes are the identical contract.
4. **Quote.** Post-only on the twin only:
   - YES bid at min(fair − 2c − maker fee, twin ask − 1c);
   - NO bid symmetrically;
   - only if the twin's own touch is at least 2c off fair, i.e. a real gap and not just a better quote.
   - Hold to settlement. No hedge leg: a taker hedge on the daily costs up to 1.75c, and `fund/subjects.py` would not net it (below).
5. **Pulls** (LESSONS P1-01: the pull is set by the reveal, not the close):
   - stop quoting 3 h before the 04:59Z close, i.e. at 01:59Z;
   - cancel on any tick where the daily mid moves ≥ 2c from the posting fair;
   - cancel after any print through our level.
   - That leaves roughly 13 h of quoting per shared date. The 6-24 h band still moves the anchor by a median of about 1.5c per exposure.

**Edge arithmetic (hypothetical, because no gap has been observed).**
- At a 3c gap on the weekly at P=0.5, the edge at fill is 3c gross with a 0c maker fee.
- Haircut for adverse selection: the 6-24 h anchor's 210 s move has p90 about 2.7c, and fills come preferentially from the moves.
- Expect +0 to +1.5c per filled contract. That is below the 2c floor.
- On a month-end twin subtract 0.44c.

**Capacity.**
- Per market: at most 0.5% of bot equity, so $50 on $10k, or about 100 contracts at 50c.
- Per subject: at most $150 on $10k.
- Shared dates: about 5.3 per month. Near-money shared strikes: 1-2 per date.
- Weekly near-money flow: about 250-780 contracts/h five days out. Its final-day flow is unknown. Under the 50%-of-print maker rule, assume at most tens of contracts per strike-day.
- Best case: about 5 dates × 1.5 strikes × 50 contracts × 1c ≈ **$4/month per $10k bot**, and possibly negative. It is not worth a seat, even before the exposure problem.

## Kill condition (pre-declared)
**Shadow log, no orders. A PM or researcher reads the engine snapshots after each date; nothing new needs building.**
- Dates: Monday Dec 14, Dec 21 and Dec 28 2026 (D vs W), and Thursday Dec 31 2026 (D vs M).
- At every 30-min snapshot where both listings of a date are live, log for each identical strike:
  - the twin's mid minus the daily's mid;
  - both spreads;
  - Δvol of each.

**Wrong if** any of the following holds over those 4 shared dates. If so, close the idea as killed and do not build.
1. Fewer than **4 episodes** where |twin mid − daily mid| ≥ 2.0c (D/W) or ≥ 2.44c (D/M), with the daily's spread ≤ 2c and the twin's touch ≥ 2c off the daily mid, on **2 or more consecutive snapshots**, between daily listing and 01:59Z.
2. In those episodes, the twin's Δvol over the following 30 min is zero in more than half of the cases. No flow means no fills (LESSONS P2-02).
3. The median 30-min |Δ daily mid| on near-money strikes in the quoting window (listing to 01:59Z) is ≥ the median episode gap. The anchor then moves more than the edge (LESSONS P3-01).

If all three pass, write a strategy only after a further pass. That pass replays the rule above on those snapshots and requires the fills implied by Δvol to show a markout of at least +1.5c per contract against the daily mid 60 min later.

Hard kill at any time: any shared-date pair that settles differently (for example D-X-3.48 YES and W-X-3.48 NO). That would mean the twins are not one number.

## Risks and failure modes
1. **Reveal inside the window (LESSONS P1-01).**
   - The daily re-prices by 25-65c in the final 3 h on 2 of 2 observed closes (Dec 2, Dec 9).
   - A resting twin quote during that window is a free option. The 01:59Z pull is a guess from two observations: record the first big move on each shared date.
2. **Exposure window (LESSONS P3-01).** At p90 about 2.7c per 210 s even 6-24 h out, the anchor's own noise is comparable to the 2-3c gap the rule needs.
3. **Overlap with P5-03, and a cheaper use of this finding.**
   - P5-03 (`p5_gas_weekly_final.py`, MACRO-004) takes stale weekly quotes in the final 18 h. It anchors on the **weekly ladder's own** 50% crossing. A stale weekly therefore anchors itself: the stale quotes are the thing P5-03 is trying to detect.
   - During the shared Sunday window (daily listing to 04:59Z Monday), the identical KXAAAGASD-<same date> ladder is a better anchor. It has 0.5c strikes, 6-15k contracts/h of flow, and is the same contract.
   - That is a one-change mutation candidate for P5-03 (W51+). It must match `m.series == "KXAAAGASD"` and the same date token exactly, not via `ctx.series` prefix, and assert the rules date.
   - pods/P5/NOTES.md says P5-03 trades only from Dec 13 10:59Z, while D-26DEC14 will likely list around 13:00Z Dec 13. Using the daily anchor would shorten the window by about 2 h.
4. **Subjects (Engineering request, precise).** `fund/subjects.py::subject_key` gives gas markets no release mapping and no `und`, so they fall to `E:<event>`. Checked by running the code:
   - `K:KXAAAGASD-26DEC14-3.4800` → `E:KXAAAGASD-26DEC14`;
   - `K:KXAAAGASW-26DEC14-3.4800` → `E:KXAAAGASW-26DEC14`;
   - `K:KXAAAGASM-26DEC31-3.40` → `E:KXAAAGASM-26DEC31`;
   - `K:KXAAAGASD-26DEC31-3.4000` → `E:KXAAAGASD-26DEC31`.

   **The three listings of one AAA print do not net into one subject.**

   Consequences:
   - **(a) Caps are not shared across the twins.** The per-subject cap min(1.5% × capital, 0.30 × room) and the 3%-of-AUM fund-wide cap apply separately to each listing. A pod (or the fund) can therefore hold 2× the cap on one Monday print (D + W), 2× on a month-end (D + M) and 3× on a month-end Monday.
   - **(b) Hedged pairs are scored at full cost.** `min_payout` treats cross-series legs as independent: `same_quantity` needs one series or one `und`. The identical-strike guard added after P8-02 would also reject two different market ids with the same strike. A true lock, YES W-3.48 at 50c plus NO D-3.48 at 48c on 100 each (cost $98, pays $100 in every outcome), is scored `worst_loss` = **$98.0** (code run). A same-series control, YES W-3.46 at 60c plus NO W-3.48 at 48c, is correctly scored $8.0. This is conservative, not dangerous.

   Proposed fix for the Head of Engineering:
   - Add `"KXAAAGASD": "AAAGAS", "KXAAAGASW": "AAAGAS", "KXAAAGASM": "AAAGAS"` to `RELEASES`. That yields `R:AAAGAS-26DEC14` for D and W, and `R:AAAGAS-26DEC31` for D and M. The date token is already the settlement date in all three, so no period normalisation is needed (unlike MACRO-007's KXECONSTAT case).
   - Do **not** map KXAAAGASMIN, KXAAAGASMINM, KXAAAGASMAX or KXAAAGASMAXM (path-dependent window extremes) or KXAAAGASCD* (state averages). These are different numbers.
   - Netting (b) would need an explicit "same release subject + same rules date ⇒ one number line" rule, tested against the KXRAIN same-strike case. It is low priority, because this idea uses no hedge.
5. **Mandate leak (LESSONS P8-06 / P1-01).** Gas bots in other pods (P1-01, P1-03 and P8 committee notes) exclude gas via the `KXAAAGAS` prefix, which covers D, W and M. Any new exclusion must be asserted against a live market record.
6. **AAA timing unknowns.**
   - Which AAA print "on Dec 7" refers to, and when AAA publishes it, is not documented in anything I opened.
   - MACRO-004 cites AAA's news page: "$3.4889, price as of 12/1/26".
   - D-26DEC02 settled ≤ 3.50, and its 3.495 strike last printed at 0.97-0.99. I did not open that strike's result, so I make no claim about the Dec 1 → Dec 2 change.

## Sources (each opened by the author; the reviewer opens them again)
- **Kalshi public MCP `get_event_odds`, 2026-12-09:**
  - KXAAAGASD-26DEC10 (16:30:13Z): rules, all 17 quotes/sizes/volumes, strike date 04:59Z, source AAA, "US gas prices tomorrow", metadata 13:00:01Z.
  - KXAAAGASW-26DEC14 (16:30:30Z): 21 strikes, "US gas prices this week".
  - KXAAAGASD-26DEC07 (16:30:30Z): event exists, strike date 04:59Z Dec 7, no open markets.
  - KXAAAGASM-26NOV30, KXAAAGASW-26NOV30, KXAAAGASD-26NOV30 (16:30:43Z): all three events exist for Nov 30. The M event title is "Gas prices in the US in Nov 2026?"; its strike_date reads 15:00Z while its market closes 04:59Z.
- **Kalshi public MCP `get_market`, 2026-12-09:**
  - 16:30:33-37Z: KXAAAGASD-26DEC07-3.4700 / -3.4750 / -3.4800 and KXAAAGASW-26DEC07-3.4600 / -3.4800.
  - 16:30:52Z: KXAAAGASM-26NOV30-3.50, KXAAAGASW-26NOV30-3.5000, KXAAAGASD-26NOV30-3.5000.
  - 16:33:06Z: KXAAAGASD-26DEC09-3.4600 / -3.4650 and KXAAAGASD-26DEC02-3.5000.
  - These calls provided the results, lifetime volume, OI, rules text, close and finalisation times quoted above.
- **Kalshi public MCP `get_market_orderbook`, about 16:31Z (no timestamp returned):** KXAAAGASD-26DEC10-3.4700, KXAAAGASW-26DEC14-3.4400, KXAAAGASM-26DEC31-3.400.
- **Fund data (read only):**
  - `data/snaps/2026-12-02/*.json.gz` (10 snaps, 00:09-04:45Z) and `data/snaps/2026-12-09/*.json.gz` (29 snaps, 01:36-15:53Z): every KXAAAGASD/W/M market.
  - `data/episodes/2026-12-0{1,2,9}/steps.jsonl.gz`: 186 deduplicated gas prints.
  - `data/meta/rules.json`: rules text for M-26DEC31 and W-26DEC14.
- **Repo code (read and run):**
  - `fund/subjects.py` (subject_key, min_payout, worst_loss: the outputs quoted above came from running it);
  - `fund/sizing.py::max_buy` (per-market, per-subject and fund-subject caps keyed on subject_key);
  - `engine/fees.py`;
  - `engine/fetch.py` (maker_series flag);
  - `engine/adapters/kalshi.py` (`fee` flag, `und` only via `_und(series)`);
  - `config/fund.json` (KXAAAGASM in maker_series; KXAAAGASD and KXAAAGASW absent);
  - `strategies/p5_macro/p5_gas_weekly_final.py`.
- **Scratch scripts (not in the repo):** `/tmp/claude-0/-home-claude-kalshi-capital/30acac65-c17f-5a73-a59c-98b628fb6981/scratchpad/gas/{dump,ladders,flow,move}.py` and `prints.txt`.
- **Internal references:**
  - LESSONS.md P1-01 (pull by reveal time), P3-01 (~210 s exposure), P2-02 (fill feasibility), P8-02 (identical-strike guard), P8-06 (prefix filters);
  - research/ideas/MACRO-004.md (weekly final-hours taker; AAA news page $3.4889 as of 12/1/26);
  - MACRO-007.md (same-number duplicate template);
  - pods/P5/bots/P5-03.md.
- **Not opened:** the AAA site and Kalshi fee schedule PDF. Fee flags are taken from the repo config and the engine's `fee` field, which MACRO-004's review verified against the PDF for KXAAAGASM (listed) and KXAAAGASW (not listed). KXAAAGASD's maker-fee status rests on the engine flag (0) and its absence from maker_series. It is **not verified against the PDF**.

## Update 2026-12-11 13:20Z (P5 PM Celeste Navarro, one Opus researcher; PM re-checked a row)
- The pre-declared shadow log is now a tested read-only script: `pods/P5/research/gas_shared_date_log.py`
  (exact-series pairing D/W/M by float strike, per-snapshot gap/spreads/Δvol, the three kill tests as written, a P5-03
  cross-check, and a "twin taker" table: weekly asks ≥ taker fee + 2c through the identical daily strike's mid with
  daily spread ≤ 2c, plus the next snapshot's markout). Mechanics run on deliberately MISMATCHED dates (D-26DEC10/11 vs
  W-26DEC14, labelled "NOT an identity"): `pods/P5/research/2026-12-11-gas-shared-date-mechanics.md`. Its verdicts are
  meaningless; it only proves the code paths. PM re-check: snapshot 12-09 15:23Z, D-26DEC10-3.46 93/94 and
  W-26DEC14-3.46 26/27 in the raw file and in the output row.
- Run it on the first real shared date, before the ~3-day snapshot retention drops it:
  `python3 pods/P5/research/gas_shared_date_log.py --date 26DEC14 --days 2026-12-13,2026-12-14 --out pods/P5/research/<day>-gas-shared-26DEC14.md`.
  Then repeat for 26DEC21, 26DEC28 and 26DEC31, and aggregate with `--date 26DEC14,26DEC21,...` (the kill test spans 4 dates).
- Facts the script surfaced:
  - `data/meta/rules.json` has no KXAAAGASD rules, so the rules-date check needs a public `get_market` call.
  - Dailies D-26DEC09/10/11 opened at 13:00Z the day before, but D-26DEC12 was still a 404 at 13:15Z Dec 11. The weekend listing time is unknown.
  - The recorder keeps only vol24 > 0 strikes. The weekly now lists 0.5c strikes (3.425/3.43/3.435 since Dec 11 00:00Z), so more strikes can coincide with the daily.
- Live W-26DEC14 at 13:16:38Z (get_event_odds, page 1): 3.425 16/18, 3.43 4/5, 3.435 1/2, and 3.46 and up at 1c asks.
  The level is ≈ 3.42, down from about 3.445 on Dec 9.

**2026-12-14 (P5, shared date 1 of 4, D/W-26DEC14):** 0 qualifying episodes (strict and loose), twin-taker table empty, the
identical 3.420 strike at the same 1/2c book in D and W throughout; both pairs settled identically (3.420 N, 3.425 N). The
weekly was decided ~17 h before the close (only one two-sided rung). Report: `pods/P5/research/2026-12-14-gas-shared-26DEC14.md`.
