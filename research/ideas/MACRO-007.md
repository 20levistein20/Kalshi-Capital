---
id: MACRO-007
title: Same-number duplicates - KXECONSTAT "exact value" buckets quoted against the liquid threshold ladder of the same release (maker only; taker arbs do not clear fees)
family: macro
mandate: P5
author: P5 researcher (Opus)
status: open
claimed_by: null
created: 2026-12-09
---

## Hypothesis
Kalshi lists the same published macro number under several series. For one BLS release, the
liquid "above x" ladder (KXCPI, KXCPICORE, KXCPIYOY, KXCPICOREYOY, KXU3) and the thin
mutually exclusive "exact value" series (KXECONSTATCPI, KXECONSTATCPICORE, KXECONSTATCPIYOY,
KXECONSTATCORECPIYOY, KXECONSTATU3) settle on the identical single-decimal value. So
P(exactly k) = P(> k-0.1) - P(> k) must hold.

**Finding.** No live inconsistency cleared taker fees in any pair (survey 2026-12-09
08:10-08:19Z). This is a negative result for taker arbitrage. A 3-leg cross costs about 3.5-4.5c
in taker fees for a mid-priced bucket. Inside that band, the thin exact buckets drift several cents
from the ladder-implied value and nobody arbitrages them.

Two examples:
- Core CPI MoM "exactly 0.2%" was 44/45. The ladder implied 38/40 (mid 39), so the bucket was
  5.5c rich at mid.
- CPI YoY "exactly 3.6%" was 27/28 against a ladder-implied 23/25, so 3.5c rich.

The core CPI gap was unchanged 7.7 minutes later. A post-only maker can rest quotes on the exact
bucket at least 3c away from the ladder fair and hold to settlement. That earns the gap that takers
in the thin series pay, at the maker fee or zero, with no forecast of the release.

## Mechanism (why the edge exists and who is on the other side)
- **Segmented liquidity.** On 2026-12-09:
  - KXCPICORE-26NOV-T0.2 had OI 83,190 and lifetime volume 131,448.
  - KXECONSTATCPICORE-26NOV-T0.2 had OI 2,542 and volume 7,559.
  - Exact-value buyers ("will core be exactly 0.2?") trade the bucket series, which few makers
    quote and which nobody quotes against the ladder.
- **The no-arbitrage band is the fee band.** Locking a mispriced bucket needs 3 taker legs: the
  bucket plus two ladder rungs. At 0.43/0.83/0.57 that is 4.43c of fees at C=100. Any bucket within
  about 4c of the ladder-implied value is therefore safe from takers. The observed gaps (2-3c at
  the real touch, 3.5-5.5c at mid) sit exactly inside this band.
- **Counterparty.** The retail taker who lifts the exact bucket's ask (or hits its bid) at a price
  the ladder says is wrong. Example: exact 0.2 had 24h volume 1,737 and last trade 0.45, against a
  ladder value of 39.
- **Our fair comes from a book 30-40x deeper on the same number.** "Our model is smarter" is not
  claimed. The claim is that the deep book is right and the shallow book is noisy.

## Markets and data
**Survey (search_markets, then get_event_odds, get_market and get_market_orderbook; all
2026-12-09).** Rules were read for each pair. Verdicts:

| Number (release) | Listings | Same value? | Live check (UTC) | Inconsistency beyond spread+fees? |
|---|---|---|---|---|
| CPI MoM Nov (Dec 10, 13:30Z) | KXCPI-26NOV ladder; KXECONSTATCPI-26NOV exact | Yes. Both are the BLS single-decimal value. The ladder adds a shutdown-delay clause; the exact series' Nov rules text is one line | 08:10:32 | None. Gaps 0c (see below) |
| Core CPI MoM Nov | KXCPICORE-26NOV; KXECONSTATCPICORE-26NOV | Yes. Note: the ladder closes 13:25Z, the exact series 13:29Z | 08:10:51, re-check 08:18:33 | None for takers (-1.43c). Mid gap +5.5c on 0.2 and -2.5c on 0.3 |
| CPI YoY Nov | KXCPIYOY-26NOV; KXECONSTATCPIYOY-26NOV | Yes | 08:11:29 (+ books) | None for takers (-1.52c). Mid gap +3.5c on 3.6 |
| Core CPI YoY Nov | KXCPICOREYOY-26NOV; KXECONSTATCORECPIYOY-26NOV | Yes. The ladder closes 13:25Z | 08:11:48 / 08:11:51 | None (largest gap 0c on 2.8) |
| Core CPI MoM Dec (Jan 13) | KXCPICORE-26DEC; KXECONSTATCPICORE-27JAN13 | Yes. The new exact rules say "first reported ... rounded to one decimal place; revisions do not affect settlement" | 08:19:23 | None. The ladder is 20/59 on T0.2, too wide to anchor anything |
| U-3 Dec (Jan 8, 2027) | KXU3-26DEC; KXU3EOY-27JAN08; KXECONSTATU3-27JAN08; KXEMPLOYMENTCOMBO-26DEC | Yes (see notes 1-2) | 08:12:01 | None among the three U3 series (books 6-9c wide, one MM). Combo vs ladder: see below |
| Payrolls Dec (Jan 8) | KXPAYROLLS-26DEC; KXEMPLOYMENTCOMBO-26DEC columns | Nearly. Boundary mismatch at exactly 25k and 100k (note 3) | 08:12:37 | +1.14c net on 5 contracts only |
| AAA gas, low since issuance vs December low | KXAAAGASMIN-26DEC31 (window Mar 23-Dec 31) vs KXAAAGASMINM-26DEC31 (Dec 1-31) | Conditionally the same for K <= 3.40 (note 4) | 08:12:14 | None. Closest is MIN-3.20 bid 14 vs MINM-3.20 ask 15 |
| AAA gas, weekly vs month-end | KXAAAGASW (Mondays, e.g. 26DEC14) vs KXAAAGASM-26DEC31 ("on Dec 31") | **No.** Different dates, so this is not a duplicate | 08:12:30 | n/a |
| Claims, GDP Q4, PCE, retail sales, 30y mortgage | Only one US series each in my searches: KXJOBLESSCLAIMS, KXGDP-27JAN28, KXPCECORE/KXPCEHEAD, KXUSRETAIL, KX30YMORTW | No duplicate found. KXGDPYEAR (annual) and KXMORTGAGERATE (yearly max) are different numbers | 08:10-08:12 | n/a. Searches were first pages of 10 only, so I may have missed listings |

Notes to the survey table:
1. KXU3EOY says "compared as published without rounding". BLS publishes one decimal, so this is
   the same as KXU3's "one decimal place, first official release".
2. KXU3EOY-T4.0 and KXU3-26DEC-T4.0 are literally the same contract.
3. In KXEMPLOYMENTCOMBO, "Below 25k" vs "25-99k" and "100k or above" do not match KXPAYROLLS'
   "above 25,000" and "above 100,000" exactly at 25,000 and 100,000. KXPAYROLLS-26DEC's
   settlement-source URL points to the PPI news release (ppi.nr0.htm), while its rules text says the
   Employment Situation report. That is a metadata error to watch.
4. MIN-3.40 still trades 89/90, so the window low has not yet been below $3.40. Given that, "below
   K at any time" over Mar 23-Dec 31 is the same event as over Dec 1-31 for K <= 3.40. Both
   windows include Dec 31. Closes differ: 06:25Z vs 04:59Z on Dec 31.

**Arithmetic for each CPI pair.** Synthetic bucket: bid = bid(T_{k-0.1}) - ask(T_k) and
ask = ask(T_{k-0.1}) - bid(T_k). Quotes are in cents.

**Headline MoM** (08:10:32Z)
- Ladder: T-0.3 92/94, T-0.2 69/71, T-0.1 23/24, T0.0 2/3, T0.1 1/2.
- Synthetic vs exact:

  | Bucket | Synthetic | Exact |
  |---|---|---|
  | -0.2 | 21/25 | 25/28 |
  | -0.1 | 45/48 | 45/47 |
  | 0.0 | 20/22 | 20/21 |
  | 0.1 | 0/2 | 2/3 |

- Largest cross: 0c (exact -0.2 bid 25 = synthetic ask 25).
- The exact event lists no "-0.3 or below" bucket (9 open outcomes). The ladder prices that tail
  at 6-8%, so the exact series is not exhaustive.

**Core MoM** (08:10:51Z; books about 08:11Z; unchanged at 08:18:33Z)
- Ladder: T0.0 96/97, T0.1 82/83 (YES ask 0.83 x1,740), T0.2 43/44 (YES bid 0.43 x4,218), T0.3 4/5.
- Synthetic vs exact:

  | Bucket | Synthetic | Exact |
  |---|---|---|
  | 0.1 | 13/15 | 13/15 |
  | 0.2 | 38/40 | 44 (0.01 contracts) / 45 x250; real bid 43 x416 |
  | 0.3 | 38/40 | 36 x560 / 37 x1,000 |
  | 0.4 | 3/5 | 1/3 |

- Locking the 0.2 gap: sell exact 0.2 at 0.43, buy YES T0.1 at 0.83, buy NO T0.2 at 0.57.
  - The basket costs 1.97 and pays 2 in every outcome, so it is 3c gross.
  - Taker fees at C=100 are 1.72 + 0.99 + 1.72 = 4.43c, so the net is **-1.43c**.
- The 0.3 cross is 1c gross with 3.68c of fees, so **-2.68c**.
- The exact event has no "0.6 or above" bucket.

**YoY** (08:11:29Z; books about 08:11:35-08:12Z)
- Ladder: T3.4 98/99, T3.5 90/91 (NO bid 0.09 x5,810), T3.6 66/67 (YES bid 0.66 x4,517),
  T3.7 19/21, T3.8 1/3.
- Synthetic vs exact:

  | Bucket | Synthetic | Exact |
  |---|---|---|
  | 3.5 | 7/9 | 7/8 |
  | 3.6 | 23/25 | 27 x309 / 28 |
  | 3.7 | 45/48 | 45/46 |
  | 3.8 | 16/20 | 15/16 |

- Locking 3.6: sell exact at 0.27, buy YES T3.5 at 0.91, buy NO T3.6 at 0.34. That costs 1.98, so
  it is 2c gross. Fees are 3.52c, so **-1.52c**.

**Core YoY** (08:11:48Z)
- Ladder: T2.7 93/94, T2.8 63/64, T2.9 14/21, T3.0 1/2.
- Synthetic vs exact:

  | Bucket | Synthetic | Exact |
  |---|---|---|
  | 2.8 | 29/31 | 31/32 |
  | 2.9 | 42/50 | 40/46 |
  | 3.0 | 12/20 | 17/21 |

- No cross.

**Jobs combo vs ladders** (08:12:01-08:12:37Z). Two real crosses exist, but only on dust-sized
touches.

1. Combo "U3 >= 4.2%" row vs KXU3-26DEC-T4.1.
   - The row's three cells are bid 6/9/7, with 6.9k-10.5k behind each. Selling them means buying
     NO at 0.94/0.91/0.93.
   - KXU3-26DEC-T4.1 YES asks: 0.18 x0.38, 0.19 x124, 0.20 x239.
   - The set pays 3 in every outcome.
   - At 0.18: cost 2.96, fees 2.48c, net +1.52c. Only 0.38 contracts are available.
   - At 0.19: net +0.48c on 62 fillable contracts, about $0.30 in total.
2. Combo "NFP >= 100k" column vs KXPAYROLLS-26DEC-T100000.
   - The column's four cells ask 8/7/8/11, so 0.34 in total.
   - Sell T100000 at the 0.39 bid (x10), i.e. buy NO at 0.61.
   - The set pays at least 1, and 2 if payrolls are exactly 100,000.
   - Gross 5c, fees 3.86c, net **+1.14c on 5 fillable contracts**. The next level (0.38 x10) nets
     +0.16c.
3. The 12 combo cells all sit at 5-11c, which looks like a near-uniform placeholder from one MM.
   Mispricing the combo against the ladders' marginals belongs to MACRO-002's combo-maker
   approach and is passed to that owner, not traded here.

**Within-ladder monotonicity.** All checked ladders were monotone at the touch, with no
violations. Checked: KXCPI-26NOV, KXCPICORE-26NOV, KXCPICORE-26DEC, KXCPIYOY-26NOV (T3.4-T5.0),
KXCPICOREYOY-26NOV, KXU3-26DEC, KXU3EOY-27JAN08, KXPAYROLLS-26DEC (T-100k..T200k),
KXAAAGASMIN-26DEC31 and KXAAAGASMINM-26DEC31.

**Data the bot needs.** All of it comes from Kalshi; there is no external feed:
- top of book on both ladder rungs adjacent to each bucket;
- the exact bucket's book and prints (`ctx.watch`) for the queue fill model;
- the `fee` field per series;
- `ctx.rules` to assert "single-decimal, first release" on both series.

**Clock.** Fast (2 min). A quote must be cancelled when its anchor moves.

## Expected edge net of fees and spread, and capacity
**Trading rule (P5 "exact-bucket anchor maker").**

1. **Pairing.** Pair each KXECONSTAT{CPI,CPICORE,CPIYOY,CORECPIYOY,U3} bucket k with the same
   reference month's ladder. The mapping is pre-registered per series. The ticker periods differ:
   KXECONSTATCPICORE-27JAN13 is the Dec 2026 release, while KXCPICORE-26DEC is the same month.
2. **Fair value.** fair_k = mid(T_{k-0.1}) - mid(T_k).
   - Use it only if both rungs are two-sided with a spread of 2c or less. This rules out every
     pair one month out, such as Dec core T0.2 at 20/59, and U3/payrolls today.
   - Also define the ladder band: syn_bid = bid(T_{k-0.1}) - ask(T_k) and
     syn_ask = ask(T_{k-0.1}) - bid(T_k).
3. **Quotes** (post-only, on the exact bucket only, held to settlement):
   - Sell YES (rest a NO bid) at the lowest non-crossing price that is at least
     max(fair + 3c, syn_ask + 1c).
   - Buy YES at the highest non-crossing price that is at most min(fair - 3c, syn_bid - 1c).
   - Only fair between 0.10 and 0.90. Tails are left to MACRO-003 and LONGSHOT-003.
4. **No taker legs and no ladder hedge.**
   - A taker hedge costs about 2.7c on the two ladder legs. That is half the edge.
   - The risk engine would not net the hedge anyway: `fund/subjects.py` `min_payout` only builds
     a number line within one series.
   - The single-leg taker exception applies only when
     exact_bid - syn_ask >= taker_fee + 2c. It never fired in the survey: 43 - 40 = 3c against
     1.72 + 2 = 3.72c.
5. **Cancel and pull rules.**
   - Cancel on any fast tick where fair moves 2c or more from the posting fair.
   - Cancel after a print through our level.
   - Pull everything 60 min before the earlier close. For CPI the ladders close 13:25Z, so pull at
     12:25Z on release day.

**Worked example (snapshot).** Core exact 0.2, fair 39, syn_ask 40.
- The rule rests a NO bid at 0.55 (YES 0.45), joining 256 contracts. Improving to 0.44 would cross
  the 0.01-contract YES bid at 0.44.
- Edge at fill against fair: 45 - 39 = **+6.0c gross**.
- Maker fee, if KXECONSTATCPICORE charges one, at C=50: ceil(0.0175 x 50 x 0.45 x 0.55) =
  ceil(0.2166) = $0.22, or 0.44c/contract. Net **+5.56c**, or +6.0c if there is no maker fee.
- On the other side, exact 0.3 at fair 39 / syn_bid 38: a buy at 36 or lower joins the 0.36 bid
  (x560). Edge +3.0c gross, about +2.6c net.
- I could not open the fee schedule PDF in this session (fetch blocked), so I do not know whether
  KXECONSTAT* charges maker fees. The engine's `fee` field decides at runtime. Kill if the maker
  multiplier is above 1.

**Adverse selection haircut.** The anchor is the deeper book, but part of a gap can be the thin
book being right first. I plan on half the gap: **+2.5 to +3c per filled contract**.

**Exposure-window lesson (LESSONS P3-01).** A resting quote is exposed for about 210 s.
- At the touch, the core ladder rungs did not move at all between 08:10:51Z and 08:18:33Z. Fair
  over 210 s on a quiet pre-release day is plausibly well under 1c, against a 3c minimum edge.
- The danger windows are scheduled data that re-price CPI expectations (other BLS releases, the
  daily Cleveland nowcast update around 10:00 ET) and the last hour before close. The 2c anchor
  cancel cannot beat a jump inside one exposure.
- Hence the 3c floor, the 60-minute pull, and a pre-seating requirement: measure the 210 s change
  of fair_k from the shadow log and require its 95th percentile to be below the quoted edge.

**Capacity.**
- Worst case per contract is the price paid (0.55 for the NO), so the 0.5%-of-$10k market cap
  allows about 90 contracts per bucket.
- Fills: exact 0.2's 24h volume was 1,737 with 256 queued ahead at 0.45. Under the engine's
  50%-of-print rule, I expect tens to low hundreds of contracts per release on a mispriced bucket.
- The CPI release gives 4 pairs a month. One or two buckets were 3.5c or more off at mid in this
  snapshot, out of about 25 quoted buckets.
- Estimate: **$3-$10 per CPI release, so roughly $5-$15 a month per $10k bot**, if the gap
  pattern repeats.
- Recurrence: about 1 release-window a month, active in the last 1-5 days when the ladders
  tighten. That is **about 0.5 tradeable bucket-episodes a week**, from one snapshot. It must be
  measured before seating.

## Kill condition (pre-declared)
1. **Gate before seating (shadow log, no orders).** Over the Dec 10 2026, Jan 13 2027 and Feb 2027
   CPI releases, log every fast tick's (exact mid - fair_k) and the 210 s change in fair_k for
   every bucket with a tight anchor.
   - Do not build the bot if fewer than 6 bucket-episodes show |gap| >= 3c for 2 or more
     consecutive slow ticks.
   - Do not build it if the 95th percentile of the 210 s fair move is 2c or more.
2. **After seating.** Kill if, after 40 maker fills or 3 releases (whichever comes first, by
   2027-04-15 at the latest), either of these is below its floor:
   - the realised markout to settlement is below +1c/contract;
   - the markout against fair_k 60 minutes before close is below +1.5c/contract.
3. **Hard kills.**
   - Kill at once if an exact bucket and its ladder rungs settle inconsistently, for example
     exact 0.2 YES while T0.1 YES and T0.2 YES. That means the pair is not one number.
   - Kill at once if the fee field shows a maker multiplier above 1 on KXECONSTAT*.

## Risks and failure modes
- **Not a lock.** Held exact-bucket positions are directional on the print. Each contract carries
  up to its price at risk, so variance is high. The edge is only relative to the ladder.
- **Rule drift between series.** Do not assume a pair still holds; check `ctx.rules` every tick.
  - The Nov exact series has a one-line rule with no shutdown clause.
  - The Dec exact series spells out "first reported, rounded to one decimal".
  - The ladders have a shutdown-delay extension.
  - In a shutdown the two series could settle at different times or differently.
- **Close mismatch.** CPICORE and CPICOREYOY close at 13:25Z while their exact twins close at
  13:29Z. For 4 minutes the anchor is gone. The 60-minute pull covers this.
- **Exhaustiveness.** KXECONSTATCPI-26NOV has no "-0.3 or below" bucket, and KXECONSTATCPICORE-26NOV
  has no "0.6 or above". Never sum the exact buckets to 1 or use a YES-basket on them
  (STRUCTARB-001 trap).
- **Subject and mandate leak (LESSONS: P1-01 and P8-06).**
  - `fund/subjects.py` RELEASES has no KXECONSTAT*, KXU3EOY or KXEMPLOYMENTCOMBO. Those markets
    fall into separate `E:<event>` subjects, so caps are not shared with the ladder bots (MACRO-002,
    MACRO-003, p5_ladder_band_maker).
  - Even if added, the period token differs: KXECONSTATU3-27JAN08 and KXU3-26DEC are the same
    month.
  - These are engineering items for the Head of Engineering. The researcher only flags them.
  - Until they are fixed, the bot must self-cap per release across both series.
- **Reveal risk.** The CPI print is at 13:30Z, after both closes, so there is no in-market reveal.
  Other macro data in the final days can jump the anchor, which is why the 3c floor and the cancel
  exist. Payrolls and U-3: KXPAYROLLS' settlement-source URL is wrong (PPI page). Do not quote jobs
  pairs until it is corrected, and the anchors are too wide today anyway.
- **Gas pair.** MIN and MINM are the same number only while the window low stays at or above K.
  That premise is read from the market itself and is not verified against AAA history: the AAA site
  has unknown terms and may not be a bot source. Excluded from the bot.
- **Overlap.**
  - MACRO-002 (CPI combo maker anchored to the ladders) uses the same anchor on a different
    target series.
  - STRUCTARB-002 (P8) covers generic ladder-vs-bucket mappings with taker trades, and this survey
    shows those do not clear fees here.
  - p5_ladder_band_maker covers thin rungs within one ladder.

## Sources (each opened by the author; the reviewer opens them again)
- **Kalshi public MCP `search_markets`, 2026-12-09 08:10:01-08:12:31Z.** Queries: gas prices
  AAA; nonfarm payrolls; unemployment rate; US gas price year-end; GDP growth Q4; initial jobless
  claims; CPI inflation November 2026; economic stat CPI YoY; PCE inflation; exact value
  unemployment payrolls GDP; retail sales; mortgage rates 30-year; core PCE exact value. These
  found the series listed in the survey table.
- **Kalshi public MCP `get_event_odds`, 2026-12-09.**
  - KXCPI-26NOV and KXECONSTATCPI-26NOV (08:10:32Z).
  - KXCPICORE-26NOV and KXECONSTATCPICORE-26NOV (08:10:51Z).
  - KXCPIYOY-26NOV and KXECONSTATCPIYOY-26NOV (08:11:29Z).
  - KXCPICOREYOY-26NOV (08:11:48Z) and KXECONSTATCORECPIYOY-26NOV (08:11:51Z).
  - KXU3-26DEC, KXECONSTATU3-27JAN08 and KXU3EOY-27JAN08 (08:12:01Z).
  - KXAAAGASMIN-26DEC31 and KXAAAGASMINM-26DEC31 (08:12:14Z).
  - KXPAYROLLS-26DEC and KXEMPLOYMENTCOMBO-26DEC (08:12:37Z).
  - KXECONSTATCPICORE-27JAN13 and KXCPICORE-26DEC (08:19:23Z).
  - All quotes, sizes, OI, volumes, closes and rules text above come from these calls.
- **Kalshi public MCP `get_market`.** KXAAAGASM-26DEC31-3.30 (08:12:30Z): "strictly greater than
  $3.30 on Dec 31, 2026 according to AAA", 74/76. Re-checks at 08:18:33Z:
  - KXECONSTATCPICORE-26NOV-T0.2 44 (0.01) / 45 x256;
  - KXCPICORE-26NOV-T0.2 43/44;
  - KXCPICORE-26NOV-T0.1 82/83;
  - KXECONSTATCPICORE-26NOV-T0.3 36/37.
- **Kalshi public MCP `get_market_orderbook`, about 08:11-08:14Z.** The tool returns no
  timestamp; these calls fall between the event calls above. Books read:
  - KXECONSTATCPICORE-26NOV-T0.2 and -T0.3;
  - KXCPICORE-26NOV-T0.1 and -T0.2;
  - KXCPIYOY-26NOV-T3.4 to T3.8;
  - KXU3-26DEC-T4.1;
  - KXPAYROLLS-26DEC-T100000.
- [Kalshi Help - Fees](https://help.kalshi.com/en/articles/13823805-fees.md) (stored copy dated
  2026-10-20). Maker fees apply to resting orders that were not immediately matched, are "only
  charged when a trade is ultimately executed", and apply only on some markets. It gives no formula
  and no list; it points to the fee-schedule PDF.
- **Not opened: [Kalshi fee schedule PDF](https://kalshi.com/docs/kalshi-fee-schedule.pdf?).** The
  fetch was blocked in this session. The taker formula ceil(0.07CP(1-P)) and maker formula
  ceil(0.0175CP(1-P)) used above come from the task brief. Whether KXECONSTAT*, KXU3EOY and
  KXEMPLOYMENTCOMBO charge maker fees is **unverified**.
- **Internal references (repo, not external sources).**
  - LESSONS.md P3-01: the roughly 210 s exposure window.
  - LESSONS.md P1-01: the KXECONSTAT mandate leak.
  - `fund/subjects.py`: RELEASES map and `min_payout` same-series netting.
  - `research/ideas/MACRO-002.md` and `STRUCTARB-002.md`: overlap.

## Shadow log - Dec 10 release, pass set 2026-12-09 (P5 researcher, live)

**Method.** Kalshi public MCP `get_event_odds` on all 8 events, three passes (pass 1 12:50:08-12:50:24Z,
pass 2 12:54:10-12:54:15Z, pass 3 12:57:56-12:58:01Z). Every event's consecutive calls are 225-247 s apart
(minimum 225.3 s, KXCPICOREYOY pass 2 to 3). KXCPIYOY-26NOV lists rungs high to low, so pass 1 read
T3.3-T3.8 from page 2 (12:50:24Z); passes 2-3 used `limit=30` for one page. The first KXCPICOREYOY call
returned HTTP 429 and was retried at 12:50:24Z. The exact-series tickers in the brief are correct. Rule
per this idea: fair_k = mid(T_{k-0.1}) - mid(T_k), only when both rungs are two-sided with a spread of
2c or less and 10 <= fair <= 90. The syn band is bid(T_{k-0.1}) - ask(T_k) / ask(T_{k-0.1}) - bid(T_k),
and gap = exact mid - fair_k. Quote: S = lowest post-only YES sell >= max(fair+3, syn_ask+1) and above
the exact bid. B = highest YES buy <= min(fair-3, syn_bid-1) and below the exact ask. Y means the
level is at or inside the exact touch; N means it sits behind the touch. All prices are in cents
(YES bid/ask).
Excluded:
- Core YoY 2.9 and 3.0, because the T2.9 rung is 13/16 (3c wide).
- All buckets with fair below 10, such as YoY 3.5 at 8.5 and core 0.4.

**Pass 1**


Headline MoM (KXCPI-26NOV / KXECONSTATCPI-26NOV), ladder 12:50:08.55Z, exact 12:50:08.94Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| -0.2 | 92/94 | 69/70 | 23.5 | 22/25 | 26/28 | +3.5 | S27 Y / B20 N |
| -0.1 | 69/70 | 22/23 | 47 | 46/48 | 46/47 | -0.5 | S50 N / B44 N |
| 0.0 | 22/23 | 2/3 | 20 | 19/21 | 19/20 | -0.5 | S23 N / B17 N |

Core MoM (KXCPICORE-26NOV / KXECONSTATCPICORE-26NOV), ladder 12:50:08.50Z, exact 12:50:08.57Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 0.1 | 96/97 | 82/83 | 14 | 13/15 | 13/17 | +1 | S17 Y / B11 N |
| 0.2 | 82/83 | 43/44 | 39 | 38/40 | 42/44 | +4 | S43 Y / B36 N |
| 0.3 | 43/44 | 4/5 | 39 | 38/40 | 37/39 | -1 | S42 N / B36 N |

CPI YoY (KXCPIYOY-26NOV / KXECONSTATCPIYOY-26NOV), ladder 12:50:24.11Z, exact 12:50:08.52Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 3.6 | 89/91 | 66/67 | 23.5 | 22/25 | 26/27 | +3 | S27 Y / B20 N |
| 3.7 | 66/67 | 21/22 | 45 | 44/46 | 45/46 | +0.5 | S48 N / B42 N |
| 3.8 | 21/22 | 2/3 | 19 | 18/20 | 16/17 | -2.5 | S22 N / B16 Y |

Core YoY (KXCPICOREYOY-26NOV / KXECONSTATCORECPIYOY-26NOV), ladder 12:50:24.22Z, exact 12:50:08.54Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 2.8 | 93/94 | 63/64 | 30 | 29/31 | 29/35 | +2 | S33 Y / B27 N |

**Pass 2**


Headline MoM (KXCPI-26NOV / KXECONSTATCPI-26NOV), ladder 12:54:10.73Z, exact 12:54:10.71Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| -0.2 | 92/94 | 69/70 | 23.5 | 22/25 | 26/28 | +3.5 | S27 Y / B20 N |
| -0.1 | 69/70 | 22/23 | 47 | 46/48 | 46/47 | -0.5 | S50 N / B44 N |
| 0.0 | 22/23 | 2/3 | 20 | 19/21 | 19/20 | -0.5 | S23 N / B17 N |

Core MoM (KXCPICORE-26NOV / KXECONSTATCPICORE-26NOV), ladder 12:54:10.75Z, exact 12:54:10.77Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 0.1 | 96/97 | 82/83 | 14 | 13/15 | 13/17 | +1 | S17 Y / B11 N |
| 0.2 | 82/83 | 43/44 | 39 | 38/40 | 42/44 | +4 | S43 Y / B36 N |
| 0.3 | 43/44 | 4/5 | 39 | 38/40 | 37/39 | -1 | S42 N / B36 N |

CPI YoY (KXCPIYOY-26NOV / KXECONSTATCPIYOY-26NOV), ladder 12:54:15.11Z, exact 12:54:15.06Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 3.6 | 89/91 | 66/67 | 23.5 | 22/25 | 26/27 | +3 | S27 Y / B20 N |
| 3.7 | 66/67 | 21/22 | 45 | 44/46 | 45/46 | +0.5 | S48 N / B42 N |
| 3.8 | 21/22 | 2/3 | 19 | 18/20 | 16/17 | -2.5 | S22 N / B16 Y |

Core YoY (KXCPICOREYOY-26NOV / KXECONSTATCORECPIYOY-26NOV), ladder 12:54:15.04Z, exact 12:54:15.11Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 2.8 | 93/94 | 63/64 | 30 | 29/31 | 28/35 | +1.5 | S33 Y / B27 N |

**Pass 3**


Headline MoM (KXCPI-26NOV / KXECONSTATCPI-26NOV), ladder 12:57:56.41Z, exact 12:57:56.79Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| -0.2 | 92/94 | 69/70 | 23.5 | 22/25 | 26/28 | +3.5 | S27 Y / B20 N |
| -0.1 | 69/70 | 22/23 | 47 | 46/48 | 46/47 | -0.5 | S50 N / B44 N |
| 0.0 | 22/23 | 2/3 | 20 | 19/21 | 19/20 | -0.5 | S23 N / B17 N |

Core MoM (KXCPICORE-26NOV / KXECONSTATCPICORE-26NOV), ladder 12:57:56.37Z, exact 12:57:56.40Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 0.1 | 96/97 | 82/83 | 14 | 13/15 | 13/17 | +1 | S17 Y / B11 N |
| 0.2 | 82/83 | 43/44 | 39 | 38/40 | 42/44 | +4 | S43 Y / B36 N |
| 0.3 | 43/44 | 4/5 | 39 | 38/40 | 37/39 | -1 | S42 N / B36 N |

CPI YoY (KXCPIYOY-26NOV / KXECONSTATCPIYOY-26NOV), ladder 12:58:00.72Z, exact 12:58:00.32Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 3.6 | 89/91 | 66/67 | 23.5 | 22/25 | 26/27 | +3 | S27 Y / B20 N |
| 3.7 | 66/67 | 21/22 | 45 | 44/46 | 45/46 | +0.5 | S48 N / B42 N |
| 3.8 | 21/22 | 2/3 | 19 | 18/20 | 16/17 | -2.5 | S22 N / B16 Y |

Core YoY (KXCPICOREYOY-26NOV / KXECONSTATCORECPIYOY-26NOV), ladder 12:58:00.34Z, exact 12:58:00.34Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 2.8 | 93/94 | 63/64 | 30 | 29/31 | 28/35 | +1.5 | S33 Y / B27 N |

**210 s+ fair move (pass 1 to 2, pass 2 to 3).** Every ladder touch used was identical in all three
passes.

| Bucket | fair p1 / p2 / p3 | change 1-2 | change 2-3 |
|---|---|---|---|
| MoM -0.2 / -0.1 / 0.0 | 23.5 / 47 / 20, unchanged | 0, 0, 0 | 0, 0, 0 |
| Core MoM 0.1 / 0.2 / 0.3 | 14 / 39 / 39, unchanged | 0, 0, 0 | 0, 0, 0 |
| YoY 3.6 / 3.7 / 3.8 | 23.5 / 45 / 19, unchanged | 0, 0, 0 | 0, 0, 0 |
| Core YoY 2.8 | 30, unchanged | 0 | 0 |

Across n = 20 intervals of 225-247 s, max |change in fair_k| = 0c and median = 0c.

**Episode count.** Three bucket-episodes had |gap| >= 3c in 2 or more consecutive passes. Each was
present in all 3 passes:
- MoM -0.2: +3.5.
- Core MoM 0.2: +4.0.
- YoY 3.6: +3.0, exactly on the threshold.

All three are rich, so all are sell-side. No bucket was 3c or more cheap. Core YoY 2.8 was +2.0, +1.5,
+1.5, and the rest were within 2.5c.

**Real-size depth check (`get_market_orderbook`, 12:58:00-12:58:42Z; the tool gives no timestamp).**
- Core 0.2 exact: the 42 bid is 0.01 contracts, then 41 x500 and 39 x965. The ask is 44 x1,006, then
  45 x330. Measured from the 41 bid (real size), the mid is 42.5 and the gap is +3.5.
- MoM -0.2 exact: the bid is 26 x39, then 25 x24.68 and 24 x2,275.75. The ask is 28 x32, then 29 x148.79.

**Findings.**
1. On this pre-release morning the anchor was frozen. Over 8 minutes the fair move was 0c on every
   bucket, so the 95th percentile is 0c and passes the 2c gate. This sample says nothing about the
   danger windows: it ran 07:50-07:58 ET, before the 10:00 ET nowcast and before the final hour.
   Release morning (Dec 10, 12:25Z pull) is the sample that matters.
2. The same three buckets flagged at 08:10Z are still rich about 4.7 h later. So the gaps persist;
   they are not noise. But core 0.2 narrowed from +5.5 to +4.0 (+3.5 at real size): the 43 x416 bid
   seen in the survey is gone, and the best real bid is now 41. YoY 3.6 narrowed from +3.5 to +3.0.
3. Against the idea: these episodes may not get filled. Core 0.2 exact had OI 2,541.83 and lifetime
   volume 7,558.53. The survey at 08:10Z recorded 2,542 and 7,559, so there was **no trade in about
   4.7 h**. MoM -0.2 exact shows 24h volume 0.00. The "retail taker" counterparty did not show up
   today on two of the three rich buckets. YoY 3.6 (24h volume 2,772.54) is the only one with flow.
4. A sell-at-touch is mostly an artifact of the wide exact book. The rule's levels reach the exact
   touch on 5 of 10 buckets per pass:
   - S27 on MoM -0.2;
   - S17 on core 0.1;
   - S43 on core 0.2;
   - S27 on YoY 3.6;
   - S33 on core YoY 2.8;
   - also B16 on YoY 3.8 (fair 19, joins a bid of about 1-2k).

   S17 (core 0.1) and S27 (YoY 3.6) join an existing ask, and the other three sells improve the ask.
   Core 0.1 reaches the touch with only a +1 gap, so being at the touch is not evidence of a
   mispricing. Edge at fill is +3 to +4c against fair before adverse selection.
5. Structure:
   - No crossed or locked books.
   - All ladders were monotone at the touch.
   - No rule changes. The exact series still have one-line rules with an empty rules_secondary.
   - KXCPI and KXCPIYOY close at 13:29Z, the same as the exact twins. Only KXCPICORE and
     KXCPICOREYOY close at 13:25Z.
   - KXECONSTATCPI-26NOV still has no "-0.3 or below" bucket.
   - Episode count toward Kill 1: 3 from this pass set. Running tally for the Dec 10 release (updated
     2026-12-10 02:38Z): 8 bucket-episodes over two pass sets (3 here + 5 in the release-eve set below),
     covering 6 distinct buckets. The gate needs 6 or more over three releases. Not decisive.

## Shadow log - Dec 10 release, pass set 2026-12-10 release-eve (P5 researcher, live)

**Method.** Same as the 2026-12-09 set above: Kalshi public MCP `get_event_odds` on the same 8 events,
three passes (pass 1 02:29:34-02:29:37Z, pass 2 02:33:30-02:33:32Z, pass 3 02:37:25-02:37:28Z, i.e.
21:29-21:37 ET on Dec 9, about 11 h before the 13:30Z print). Every event's consecutive calls are
232.8-237.4 s apart (minimum 232.8 s, KXCPI pass 1 to 2). KXCPIYOY-26NOV used `limit=30` in all passes
and returned all 21 rungs (T5.0 down to T3.0) on one page. HTTP 429 three times, each retried once and
answered about 2 s later: KXCPI pass 1 (retry 02:29:37.24Z), KXCPIYOY pass 2 (retry 02:33:32.40Z) and
KXCPIYOY pass 3 (retry 02:37:27.83Z). Timestamps are the tool's `fetched_at`. fair_k rule, syn band, gap,
quote rule (S / B, Y / N) and the fair < 10 exclusion are exactly as in the set above. Change in
inclusions: core YoY 2.9 and 3.0 are now included because the T2.9 rung tightened to 20/21 (it was
13/16). Excluded for fair below 10 or a one-sided rung: MoM 0.1 (T0.1 is -/1), core MoM 0.4, YoY 3.5
(fair 6) and 3.9, core YoY 2.7 (fair 4).

**Pass 1**

Headline MoM (KXCPI-26NOV / KXECONSTATCPI-26NOV), ladder 02:29:37.24Z, exact 02:29:34.97Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| -0.2 | 92/93 | 71/72 | 21 | 20/22 | 24/25 | +3.5 | S25 Y / B18 N |
| -0.1 | 71/72 | 23/24 | 48 | 47/49 | 46/51 | +0.5 | S51 Y / B45 N |
| 0.0 | 23/24 | 3/4 | 20 | 19/21 | 19/20 | -0.5 | S23 N / B17 N |

Core MoM (KXCPICORE-26NOV / KXECONSTATCPICORE-26NOV), ladder 02:29:34.99Z, exact 02:29:35.03Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 0.1 | 97/98 | 80/81 | 17 | 16/18 | 14/15 | -2.5 | S20 N / B14 Y |
| 0.2 | 80/81 | 45/46 | 35 | 34/36 | 41/42 | +6.5 | S42 Y / B32 N |
| 0.3 | 45/46 | 5/6 | 40 | 39/41 | 35/36 | -4.5 | S43 N / B35 Y |

CPI YoY (KXCPIYOY-26NOV / KXECONSTATCPIYOY-26NOV), ladder 02:29:34.95Z, exact 02:29:35.03Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 3.6 | 92/93 | 69/70 | 23 | 22/24 | 25/26 | +2.5 | S26 Y / B20 N |
| 3.7 | 69/70 | 30/32 | 38.5 | 37/40 | 41/42 | +3 | S42 Y / B35 N |
| 3.8 | 30/32 | 5/6 | 25.5 | 24/27 | 22/25 | -2 | S29 N / B22 Y |

Core YoY (KXCPICOREYOY-26NOV / KXECONSTATCORECPIYOY-26NOV), ladder 02:29:34.97Z, exact 02:29:34.99Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 2.8 | 94/95 | 67/68 | 27 | 26/28 | 29/31 | +3 | S30 Y / B24 N |
| 2.9 | 67/68 | 20/21 | 47 | 46/48 | 43/46 | -2.5 | S50 N / B44 Y |
| 3.0 | 20/21 | 1/2 | 19 | 18/20 | 18/19 | -0.5 | S22 N / B16 N |

**Pass 2**

Headline MoM (KXCPI-26NOV / KXECONSTATCPI-26NOV), ladder 02:33:30.02Z, exact 02:33:30.42Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| -0.2 | 92/93 | 71/72 | 21 | 20/22 | 24/25 | +3.5 | S25 Y / B18 N |
| -0.1 | 71/72 | 23/24 | 48 | 47/49 | 47/51 | +1 | S51 Y / B45 N |
| 0.0 | 23/24 | 3/4 | 20 | 19/21 | 19/20 | -0.5 | S23 N / B17 N |

Core MoM (KXCPICORE-26NOV / KXECONSTATCPICORE-26NOV), ladder 02:33:30.42Z, exact 02:33:30.01Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 0.1 | 97/98 | 80/81 | 17 | 16/18 | 14/15 | -2.5 | S20 N / B14 Y |
| 0.2 | 80/81 | 45/46 | 35 | 34/36 | 41/42 | +6.5 | S42 Y / B32 N |
| 0.3 | 45/46 | 5/6 | 40 | 39/41 | 35/37 | -4 | S43 N / B36 Y |

CPI YoY (KXCPIYOY-26NOV / KXECONSTATCPIYOY-26NOV), ladder 02:33:32.40Z, exact 02:33:30.04Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 3.6 | 92/93 | 69/70 | 23 | 22/24 | 25/26 | +2.5 | S26 Y / B20 N |
| 3.7 | 69/70 | 30/32 | 38.5 | 37/40 | 41/42 | +3 | S42 Y / B35 N |
| 3.8 | 30/32 | 5/6 | 25.5 | 24/27 | 23/25 | -1.5 | S29 N / B22 N |

Core YoY (KXCPICOREYOY-26NOV / KXECONSTATCORECPIYOY-26NOV), ladder 02:33:30.03Z, exact 02:33:30.05Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 2.8 | 94/95 | 67/68 | 27 | 26/28 | 29/31 | +3 | S30 Y / B24 N |
| 2.9 | 67/68 | 20/21 | 47 | 46/48 | 43/47 | -2 | S50 N / B44 Y |
| 3.0 | 20/21 | 1/2 | 19 | 18/20 | 18/19 | -0.5 | S22 N / B16 N |

**Pass 3**

Headline MoM (KXCPI-26NOV / KXECONSTATCPI-26NOV), ladder 02:37:25.47Z, exact 02:37:25.49Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| -0.2 | 92/93 | 71/72 | 21 | 20/22 | 24/25 | +3.5 | S25 Y / B18 N |
| -0.1 | 71/72 | 23/24 | 48 | 47/49 | 47/51 | +1 | S51 Y / B45 N |
| 0.0 | 23/24 | 3/4 | 20 | 19/21 | 19/20 | -0.5 | S23 N / B17 N |

Core MoM (KXCPICORE-26NOV / KXECONSTATCPICORE-26NOV), ladder 02:37:25.49Z, exact 02:37:25.47Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 0.1 | 97/98 | 80/81 | 17 | 16/18 | 14/15 | -2.5 | S20 N / B14 Y |
| 0.2 | 80/81 | 45/46 | 35 | 34/36 | 41/42 | +6.5 | S42 Y / B32 N |
| 0.3 | 45/46 | 5/6 | 40 | 39/41 | 35/37 | -4 | S43 N / B36 Y |

CPI YoY (KXCPIYOY-26NOV / KXECONSTATCPIYOY-26NOV), ladder 02:37:27.83Z, exact 02:37:25.48Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 3.6 | 92/93 | 69/70 | 23 | 22/24 | 25/26 | +2.5 | S26 Y / B20 N |
| 3.7 | 69/70 | 30/32 | 38.5 | 37/40 | 41/42 | +3 | S42 Y / B35 N |
| 3.8 | 30/32 | 5/6 | 25.5 | 24/27 | 24/25 | -1 | S29 N / B22 N |

Core YoY (KXCPICOREYOY-26NOV / KXECONSTATCORECPIYOY-26NOV), ladder 02:37:25.46Z, exact 02:37:25.89Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) |
|---|---|---|---|---|---|---|---|
| 2.8 | 94/95 | 67/68 | 27 | 26/28 | 29/31 | +3 | S30 Y / B24 N |
| 2.9 | 67/68 | 20/21 | 47 | 46/48 | 43/46 | -2.5 | S50 N / B44 Y |
| 3.0 | 20/21 | 1/2 | 19 | 18/20 | 18/19 | -0.5 | S22 N / B16 N |

**210 s+ fair move (pass 1 to 2, pass 2 to 3).** Every ladder touch used was identical in all three
passes, so fair_k was unchanged on all 12 buckets: n = 24 intervals of 232.8-237.4 s, max |change| = 0c,
median 0c. Ladder rungs did trade in the window (lifetime volume between pass 2 and 3: KXCPI-26NOV-T-0.3
109,849.00 to 110,436.18; earlier, KXCPI T0.1 225,269.09 to 225,507.09, KXCPICORE T0.2 134,798.94 to
134,815.94, KXCPIYOY T3.7 289,299.78 to 289,305.78) without moving any touch.

**Overnight fair move (Dec 9 12:58Z set to this set, about 13.5 h; not a 210 s statistic).** The ladders
did re-price: MoM -0.2 23.5 to 21 (-2.5), -0.1 47 to 48, 0.0 20 to 20; core 0.1 14 to 17 (+3), 0.2 39 to 35
(-4), 0.3 39 to 40; YoY 3.6 23.5 to 23, 3.7 45 to 38.5 (-6.5), 3.8 19 to 25.5 (+6.5); core YoY 2.8 30 to 27
(-3).

**Episode count (this set).** Five bucket-episodes had |gap| >= 3c in 2 or more consecutive passes; each
was present in all 3 passes:
- MoM -0.2: +3.5 / +3.5 / +3.5, rich.
- Core MoM 0.2: +6.5 / +6.5 / +6.5, rich.
- Core MoM 0.3: -4.5 / -4.0 / -4.0, **cheap** (the first cheap episode in this log).
- YoY 3.7: +3.0 / +3.0 / +3.0, rich, exactly on the threshold.
- Core YoY 2.8: +3.0 / +3.0 / +3.0, rich, exactly on the threshold.

YoY 3.6 (+3.0 on Dec 9) is now +2.5 in all passes and drops out. Every other bucket was within 2.5c.

**Real-size depth check (`get_market_orderbook`, about 02:37:46Z; the tool gives no timestamp).**
- Core 0.2 exact: the 41 bid is 0.01 contracts, then 40 x327 and 29 x114. The ask is 42 x23, then
  43 x69.51 and 44 x250. Measured from the 40 bid, the mid is 41 and the gap is +6.0.
- Core 0.3 exact: bid 35 x85, then 34 x31; ask 37 x254, then 38 x81.29. Gap -4.0 at real size.
- Event-odds touch sizes in pass 1: MoM -0.2 24 x2,363.75 / 25 x140; YoY 3.7 41 x481 / 42 x160.86;
  core YoY 2.8 29 x674 / 31 x391.

**Lifetime volume of the gapped exact buckets** (identical in all three passes, so no exact-bucket trade
in this 8-minute window):

| Bucket | Lifetime volume | OI | 24h volume | Dec 9 figure | Changed? |
|---|---|---|---|---|---|
| Core MoM 0.2 | 8,591.93 | 3,206.27 | 1,058.40 | 7,558.53 (OI 2,541.83), 12:50Z set | Yes, +1,033.40 (OI +664.44) |
| Core MoM 0.3 | 8,373.03 | 3,511.47 | 1,347.31 | not recorded | n/a |
| MoM -0.2 | 6,185.50 | 3,104.56 | 141.00 | lifetime not recorded (24h was 0.00) | n/a; 24h now 141.00 |
| YoY 3.7 | 8,782.32 | 4,941.77 | 525.73 | not recorded | n/a |
| Core YoY 2.8 | 6,769.09 | 2,531.92 | 14.00 | not recorded | n/a |

**Findings.**
1. Overnight the anchor was again frozen over 8 minutes (0c fair move), so the 95th-percentile 210 s
   check still passes trivially. This window (21:30 ET) is quiet by construction; release morning before
   the 12:25Z pull is still the sample that matters.
2. Compared with the Dec 9 12:50Z set, the gaps widened where the ladder moved and the exact book did
   not follow fully: core 0.2 +4.0 to +6.5 (fair -4, exact mid 43 to 41.5), core 0.3 -1 to -4.5/-4.0 (fair
   +1, exact mid 38 to 35.5/36), YoY 3.7 +0.5 to +3.0 (fair -6.5, exact mid 45.5 to 41.5), core YoY 2.8
   +2.0/+1.5 to +3.0 (fair -3, exact mid 32/31.5 to 30). MoM -0.2 held at +3.5 (exact followed fair down
   2.5c). YoY 3.6 narrowed +3.0 to +2.5. Count went from 3 to 5 episodes.
3. The core 0.2 / 0.3 pair is the clearest case: the ladder moved about 4c of mass from 0.2 to 0.3, while
   the exact series moved both buckets down (sum of mids 77.5 vs ladder 75). This fits "thin book lags
   the anchor", but it is equally what a thin book holding a different view would look like. Neither is
   tested here.
4. Fill evidence is mixed. Core 0.2 traded about 1,033 contracts since Dec 9 12:50Z (last 0.41, near the
   current bid, i.e. sellers hit at or below 41, not buyers lifting a rich ask). No exact bucket printed
   during the 8 minutes of this set.
5. Structure: no crossed or locked books inside a pair; ladders monotone at the touch; exact-series rules
   still one line with empty rules_secondary; closes unchanged (KXCPICORE and KXCPICOREYOY 13:25Z, all
   others 13:29Z). KXCPI-26NOV-T0.1 is one-sided (-/1) while T0.2 is two-sided 1/2, a tail oddity outside
   the fair band.
6. Toward Kill 1: 5 bucket-episodes in this set. Counted once per bucket per pass set, as above, the Dec 10
   release now has 8 (3 + 5); MoM -0.2 and core 0.2 appear in both sets, so it has 6 distinct buckets.
   Whether repeat buckets in two sets of one release count twice is a convention for the PM to fix before
   the gate is read. The gate spans three releases; status stays open.

**PM check and counting ruling (Celeste Navarro, 2026-12-10 02:39:49Z).** PM re-pulled both core books: ladder T0.1 80/81,
T0.2 45/46, T0.3 5/6, so fair_0.2 = 35 and fair_0.3 = 40. Exact 0.2 is 41/42 (the bid is 0.01 lots), so the gap is +6.5. Exact 0.3
is 35/37, so the gap is -4.0. Both match pass 3. Ruling for the kill and seat gate: **a bucket counts at most once per release**, whatever the
number of pass sets. The Dec 10 release therefore counts **6 distinct bucket-episodes** (headline MoM -0.2, core 0.2, core 0.3, YoY 3.6,
YoY 3.7, core YoY 2.8), not 8. The gate still needs three releases, and the status stays open.

## Shadow log - Dec 10 release, pass set 2026-12-10 release-morning (P5 researcher, live)

**Method.** Same as the two sets above: Kalshi public MCP `get_event_odds` on the same 8 events, three passes
(pass 1 11:28:55.77-11:28:55.84Z, pass 2 11:32:57.71-11:32:57.74Z, pass 3 11:36:55.18-11:36:55.26Z, i.e.
06:29-06:37 ET, about 2 h before the 13:30Z print and before the 12:25Z pull). Every event's consecutive calls are
237.4-242.0 s apart (pass 1 to 2 about 241.9-242.0 s, pass 2 to 3 about 237.4-237.5 s). All 8 events were called
with `limit=30`, and each returned every open outcome on one page (KXCPIYOY 21 rungs, KXECONSTATCPIYOY 26 buckets);
no HTTP 429. Timestamps are the tool's `fetched_at`. fair_k rule, syn band, gap, quote rule (S / B, Y / N), the
two-sided-and-2c anchor test and the fair < 10 / > 90 exclusion are exactly as in the 2026-12-09 set; S rounds up
and B rounds down to whole cents, which is what the earlier tables imply (e.g. eve YoY 3.7, fair 38.5 gives S42).
One column is added at the right: the exact bucket's lifetime volume / 24h volume / OI from the same call.
Excluded in all three passes: MoM 0.1 (fair 5), core MoM 0.4 (T0.4 is -/1), YoY 3.5 (fair 3), YoY 3.9 (T3.9 is
-/1), core YoY 2.7 (T2.6 is 99/-). **New exclusion in passes 2-3:** KXCPI-26NOV-T-0.2 widened from 76/77 to 74/77
(3c), so headline MoM -0.2 and -0.1 have no admissible anchor in passes 2 and 3 (see the note under pass 3).

**Pass 1**

Headline MoM (KXCPI-26NOV / KXECONSTATCPI-26NOV), ladder 11:28:55.84Z, exact 11:28:55.80Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) | exact vol / 24h / OI |
|---|---|---|---|---|---|---|---|---|
| -0.2 | 95/97 | 76/77 | 19.5 | 18/21 | 21/24 | +3 | S23 Y / B16 N | 7,005.49 / 960.99 / 3,104.56 |
| -0.1 | 76/77 | 25/26 | 51 | 50/52 | 47/49 | -3 | S54 N / B48 Y | 6,459.95 / 19.99 / 3,689.82 |
| 0.0 | 25/26 | 6/7 | 19 | 18/20 | 20/21 | +1.5 | S22 N / B16 N | 6,205.00 / 735.10 / 2,145.97 |

Core MoM (KXCPICORE-26NOV / KXECONSTATCPICORE-26NOV), ladder 11:28:55.82Z, exact 11:28:55.77Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) | exact vol / 24h / OI |
|---|---|---|---|---|---|---|---|---|
| 0.1 | 97/98 | 81/82 | 16 | 15/17 | 15/20 | +1.5 | S19 Y / B13 N | 7,853.66 / 17.00 / 626.40 |
| 0.2 | 81/82 | 42/43 | 39 | 38/40 | 39/43 | +2 | S42 Y / B36 N | 8,863.94 / 1,305.41 / 3,473.30 |
| 0.3 | 42/43 | 7/8 | 35 | 34/36 | 32/37 | -0.5 | S38 N / B32 Y | 8,373.03 / 1,347.31 / 3,511.47 |

CPI YoY (KXCPIYOY-26NOV / KXECONSTATCPIYOY-26NOV), ladder 11:28:55.80Z, exact 11:28:55.81Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) | exact vol / 24h / OI |
|---|---|---|---|---|---|---|---|---|
| 3.6 | 95/96 | 70/71 | 25 | 24/26 | 24/25 | -0.5 | S28 N / B22 N | 20,584.07 / 2,784.02 / 9,054.58 |
| 3.7 | 70/71 | 24/25 | 46 | 45/47 | 43/47 | -1 | S49 N / B43 Y | 8,793.01 / 486.42 / 4,941.77 |
| 3.8 | 24/25 | 4/6 | 19.5 | 18/21 | 20/22 | +1.5 | S23 N / B16 N | 23,411.92 / 2,618.72 / 6,264.76 |

Core YoY (KXCPICOREYOY-26NOV / KXECONSTATCORECPIYOY-26NOV), ladder 11:28:55.79Z, exact 11:28:55.78Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) | exact vol / 24h / OI |
|---|---|---|---|---|---|---|---|---|
| 2.8 | 95/96 | 68/70 | 26.5 | 25/28 | 25/26 | -1 | S30 N / B23 N | 6,769.09 / 14.00 / 2,531.92 |
| 2.9 | 68/70 | 23/24 | 45.5 | 44/47 | 47/50 | +3 | S49 Y / B42 N | 6,183.27 / 29.99 / 2,792.67 |
| 3.0 | 23/24 | 1/2 | 22 | 21/23 | 18/19 | -3.5 | S25 N / B18 Y | 5,576.01 / 8.00 / 1,208.93 |

**Pass 2**

Headline MoM (KXCPI-26NOV / KXECONSTATCPI-26NOV), ladder 11:32:57.73Z, exact 11:32:57.73Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) | exact vol / 24h / OI |
|---|---|---|---|---|---|---|---|---|
| -0.2 | 95/97 | **74/77** | excluded (3c rung) | - | 21/25 | - | - | 7,005.49 / 960.99 / 3,104.56 |
| -0.1 | **74/77** | 25/26 | excluded (3c rung) | - | 47/49 | - | - | 6,459.95 / 19.99 / 3,689.82 |
| 0.0 | 25/26 | 6/7 | 19 | 18/20 | 20/21 | +1.5 | S22 N / B16 N | 6,205.00 / 735.10 / 2,145.97 |

Core MoM (KXCPICORE-26NOV / KXECONSTATCPICORE-26NOV), ladder 11:32:57.71Z, exact 11:32:57.74Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) | exact vol / 24h / OI |
|---|---|---|---|---|---|---|---|---|
| 0.1 | 97/98 | 81/82 | 16 | 15/17 | 15/20 | +1.5 | S19 Y / B13 N | 7,853.66 / 17.00 / 626.40 |
| 0.2 | 81/82 | 42/43 | 39 | 38/40 | 39/45 | +3 | S42 Y / B36 N | 8,963.94 / 1,305.41 / 3,573.30 |
| 0.3 | 42/43 | 7/8 | 35 | 34/36 | 32/37 | -0.5 | S38 N / B32 Y | 8,373.03 / 1,347.31 / 3,511.47 |

CPI YoY (KXCPIYOY-26NOV / KXECONSTATCPIYOY-26NOV), ladder 11:32:57.74Z, exact 11:32:57.72Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) | exact vol / 24h / OI |
|---|---|---|---|---|---|---|---|---|
| 3.6 | 95/96 | 70/71 | 25 | 24/26 | 24/25 | -0.5 | S28 N / B22 N | 20,584.07 / 2,784.02 / 9,054.58 |
| 3.7 | 70/71 | 24/25 | 46 | 45/47 | 43/47 | -1 | S49 N / B43 Y | 8,793.01 / 486.42 / 4,941.77 |
| 3.8 | 24/25 | 4/6 | 19.5 | 18/21 | 20/22 | +1.5 | S23 N / B16 N | 23,411.92 / 2,618.72 / 6,264.76 |

Core YoY (KXCPICOREYOY-26NOV / KXECONSTATCORECPIYOY-26NOV), ladder 11:32:57.74Z, exact 11:32:57.74Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) | exact vol / 24h / OI |
|---|---|---|---|---|---|---|---|---|
| 2.8 | 95/96 | 68/70 | 26.5 | 25/28 | 25/26 | -1 | S30 N / B23 N | 6,769.09 / 14.00 / 2,531.92 |
| 2.9 | 68/70 | 23/24 | 45.5 | 44/47 | 47/50 | +3 | S49 Y / B42 N | 6,183.27 / 29.99 / 2,792.67 |
| 3.0 | 23/24 | 1/2 | 22 | 21/23 | 18/19 | -3.5 | S25 N / B18 Y | 5,576.01 / 8.00 / 1,208.93 |

**Pass 3**

Headline MoM (KXCPI-26NOV / KXECONSTATCPI-26NOV), ladder 11:36:55.24Z, exact 11:36:55.25Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) | exact vol / 24h / OI |
|---|---|---|---|---|---|---|---|---|
| -0.2 | 95/97 | **74/77** | excluded (3c rung) | - | 24/26 | - | - | 7,499.49 / 960.99 / 3,598.56 |
| -0.1 | **74/77** | 25/26 | excluded (3c rung) | - | 47/49 | - | - | 6,459.95 / 19.99 / 3,689.82 |
| 0.0 | 25/26 | 6/7 | 19 | 18/20 | 20/21 | +1.5 | S22 N / B16 N | 6,205.00 / 735.10 / 2,145.97 |

Core MoM (KXCPICORE-26NOV / KXECONSTATCPICORE-26NOV), ladder 11:36:55.20Z, exact 11:36:55.22Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) | exact vol / 24h / OI |
|---|---|---|---|---|---|---|---|---|
| 0.1 | 97/98 | 81/82 | 16 | 15/17 | 15/24 | +3.5 | S19 Y / B13 N | 7,853.66 / 17.00 / 626.40 |
| 0.2 | 81/82 | 42/43 | 39 | 38/40 | 39/45 | +3 | S42 Y / B36 N | 8,963.94 / 1,305.41 / 3,573.30 |
| 0.3 | 42/43 | 7/8 | 35 | 34/36 | 32/37 | -0.5 | S38 N / B32 Y | 8,373.03 / 1,347.31 / 3,511.47 |

CPI YoY (KXCPIYOY-26NOV / KXECONSTATCPIYOY-26NOV), ladder 11:36:55.25Z, exact 11:36:55.23Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) | exact vol / 24h / OI |
|---|---|---|---|---|---|---|---|---|
| 3.6 | 95/96 | 70/71 | 25 | 24/26 | 24/25 | -0.5 | S28 N / B22 N | 20,584.07 / 2,784.02 / 9,054.58 |
| 3.7 | 70/71 | 24/25 | 46 | 45/47 | 43/47 | -1 | S49 N / B43 Y | 8,793.01 / 486.42 / 4,941.77 |
| 3.8 | 24/25 | 4/6 | 19.5 | 18/21 | 20/25 | +3 | S23 Y / B16 N | 23,411.92 / 2,618.72 / 6,264.76 |

Core YoY (KXCPICOREYOY-26NOV / KXECONSTATCORECPIYOY-26NOV), ladder 11:36:55.25Z, exact 11:36:55.18Z

| k | T(k-0.1) | T(k) | fair_k | syn band | exact | gap | quote (sell / buy) | exact vol / 24h / OI |
|---|---|---|---|---|---|---|---|---|
| 2.8 | 95/96 | 68/70 | 26.5 | 25/28 | 23/26 | -2 | S30 N / B23 Y | 6,769.09 / 14.00 / 2,531.92 |
| 2.9 | 68/70 | 23/24 | 45.5 | 44/47 | 47/50 | +3 | S49 Y / B42 N | 6,183.27 / 29.99 / 2,792.67 |
| 3.0 | 23/24 | 1/2 | 22 | 21/23 | 18/19 | -3.5 | S25 N / B18 Y | 5,576.01 / 8.00 / 1,208.93 |

**Headline anchor note (not counted).** The rule says a 3c rung is not an anchor, so headline -0.2 and -0.1 have no
fair in passes 2-3 and are not scored. For information only, using the 3c rung's mid anyway: fair_-0.2 = 96 - 75.5 =
20.5, giving gaps +2.5 (pass 2, exact 21/25) and +4.5 (pass 3, exact 24/26); fair_-0.1 = 75.5 - 25.5 = 50, giving
-2 in both passes. These do not enter the episode count. The method does not say whether a bot should keep a
last-good fair through a temporary 3c spread; I applied the stated rule (no anchor, no quote).

**210 s+ fair move (pass 1 to 2, pass 2 to 3).** Every ladder touch used for an admissible bucket was identical in
all three passes (core T0.0-T0.3, YoY T3.5-T3.8, core YoY T2.7-T3.0, headline T-0.1/T0.0). Over n = 20 intervals
of 237.4-242.0 s with a defined fair at both ends (10 buckets x 2 intervals), max |change in fair_k| = 0c, median
0c. The only anchor change in the window was KXCPI-26NOV-T-0.2's bid stepping 76 to 74 between pass 1 and 2 (mid
-1c; the relaxed fair_-0.2 / fair_-0.1 moved +1 / -1). Under the rule this is an anchor loss, i.e. a cancel, not a
measured fair move. The ladders did trade without moving the touch: KXCPI-26NOV-T-0.3 lifetime volume
118,443.81 / 118,528.06 / 118,904.26 across the passes; KXCPICORE-26NOV-T0.3 96,362.92 to 96,862.92 between pass 1
and 2; KXCPIYOY-26NOV-T3.7 301,914.55 / 301,952.55 / 301,955.66.

**Episode count (this set).** Three bucket-episodes had |gap| >= 3c in 2 or more consecutive passes:
- Core MoM 0.2: +2 / +3 / +3, rich (passes 2-3), exactly on the threshold. Repeat of the Dec 9 and eve episodes.
- Core YoY 2.9: +3 / +3 / +3, rich, exactly on the threshold. **New bucket** (it was -2.5 / -2 / -2.5 at eve).
- Core YoY 3.0: -3.5 / -3.5 / -3.5, **cheap**. **New bucket** (it was -0.5 at eve).

Not episodes: headline MoM -0.2 (+3 in pass 1 only, then no anchor) and -0.1 (-3 in pass 1 only, then no anchor);
core MoM 0.1 (+1.5 / +1.5 / +3.5, a one-pass jump caused by its ask widening 20 to 24); YoY 3.8 (+1.5 / +1.5 / +3,
one pass, ask widened 22 to 25). Every other bucket was within 2c in every pass.

**Real-size depth check (`get_market_orderbook`, called together with `get_market` calls whose fetched_at is
11:37:57.71-11:37:57.78Z; the orderbook tool gives no timestamp).**
- Core 0.2 exact: YES bids 39 x129, 38 x10, 37 x39.57, 36 x447; YES asks (from NO bids) 45 x40, 46 x100, 51 x48,
  52 x25. The touch 39/45 is real size; mid 42, gap +3.0.
- Core YoY 2.9 exact: YES bids 47 x137, 43 x39, 42 x80; YES asks 50 x47, 51 x290, 52 x180. Gap +3.0 at a 47-lot
  ask; +3.5 measured to the 290-lot 51.
- Core YoY 3.0 exact: YES bids 18 x650, 16 x20, 15 x60, 14 x538; YES asks **19 x10.10**, 21 x56.82, 22 x18, 23
  x330. The -3.5 gap rests on a 10-lot ask; measured to the 21 ask (57 lots) the mid is 19.5 and the gap -2.5, to
  the 330-lot 23 it is -1.5. So the cheap episode is thin: a buyer at the touch gets about 10 contracts at 19
  against fair 22. The rule's B18 joins the 650-lot bid and would be behind it.

**Comparison with the release-eve set (02:29-02:37Z) -> this set (11:28-11:36Z), about 9 h.**

| Bucket | Eve fair | Morning fair | Fair move | Eve exact | Morning exact (p1 / p3) | Eve gap | Morning gap (p1/p2/p3) | Outcome |
|---|---|---|---|---|---|---|---|---|
| MoM -0.2 | 21 | 19.5 (p1) | -1.5 | 24/25 | 21/24 / 24/26 | +3.5 | +3 / - / - | Persisted in p1, then unscorable (anchor 3c) |
| MoM -0.1 | 48 | 51 (p1) | +3 | 47/51 | 47/49 / 47/49 | +1 | -3 / - / - | Flipped in p1 (fair moved), then unscorable |
| MoM 0.0 | 20 | 19 | -1 | 19/20 | 20/21 / 20/21 | -0.5 | +1.5 x3 | Small flip, inside band |
| Core 0.1 | 17 | 16 | -1 | 14/15 | 15/20 / 15/24 | -2.5 | +1.5 / +1.5 / +3.5 | Flipped; exact book widened |
| Core 0.2 | 35 | 39 | +4 | 41/42 | 39/43 / 39/45 | +6.5 | +2 / +3 / +3 | **Persisted, narrowed**: ladder moved 4c toward the exact book; exact mid 41.5 to 41-42 |
| Core 0.3 | 40 | 35 | -5 | 35/37 | 32/37 / 32/37 | -4 | -0.5 x3 | **Closed**: ladder moved 5c toward the exact book (exact mid 36 to 34.5) |
| YoY 3.6 | 23 | 25 | +2 | 25/26 | 24/25 / 24/25 | +2.5 | -0.5 x3 | Closed (both moved) |
| YoY 3.7 | 38.5 | 46 | +7.5 | 41/42 | 43/47 / 43/47 | +3 | -1 x3 | **Closed**: ladder moved 7.5c, past the exact book (exact mid +3.5) |
| YoY 3.8 | 25.5 | 19.5 | -6 | 24/25 | 20/22 / 20/25 | -1 | +1.5 / +1.5 / +3 | Flipped; exact followed most of the move |
| Core YoY 2.8 | 27 | 26.5 | -0.5 | 29/31 | 25/26 / 23/26 | +3 | -1 / -1 / -2 | **Closed by the exact book** (mid 30 to 25.5 / 24.5) with fair unchanged |
| Core YoY 2.9 | 47 | 45.5 | -1.5 | 43/46 | 47/50 / 47/50 | -2.5 | +3 x3 | **Flipped to a rich episode**: exact mid +4 against fair -1.5 |
| Core YoY 3.0 | 19 | 22 | +3 | 18/19 | 18/19 / 18/19 | -0.5 | -3.5 x3 | **New cheap episode**: fair +3, exact book did not move |

Ladder touches behind the fair moves (eve pass 3 -> morning pass 3): KXCPICORE T0.1 80/81 -> 81/82, T0.2 45/46 ->
42/43, T0.3 5/6 -> 7/8; KXCPIYOY T3.6 69/70 -> 70/71, T3.7 30/32 -> 24/25, T3.8 5/6 -> 4/6; KXCPICOREYOY T2.7 94/95
-> 95/96, T2.8 67/68 -> 68/70, T2.9 20/21 -> 23/24; KXCPI T-0.3 92/93 -> 95/97, T-0.2 71/72 -> 74/77, T-0.1
23/24 -> 25/26. (MACRO-005's 07:48Z record shows core T0.2 still at 44/45 then, so most of the core move came after
07:48Z.)

**Hypothetical markout of the eve quotes to this morning's fair (no fills are known; this only asks whether the
eve-side quote would now be on the right side of the anchor).** Eve pass-3 rule quotes on the five eve episodes
(all were Y, at or inside the exact touch): MoM -0.2 S25 (morning fair 19.5: +5.5), core 0.2 S42 (fair 39: +3), core 0.3 B36 (fair 35: -1), YoY 3.7 S42 (fair 46:
**-4**), core YoY 2.8 S30 (fair 26.5: +3.5). Mean +1.4c per bucket, range -4 to +5.5. Two of the five eve episodes
(core 0.3, YoY 3.7) closed because the anchor moved toward or through the thin book, i.e. the thin book was "right
first" there. That is the adverse-selection case the idea's half-gap haircut is meant to cover, and it happened in
2 of 5 cases overnight.

**Fill evidence this morning (lifetime volume and OI from the same calls).**
- MoM -0.2 exact: 6,185.50 at eve -> 7,005.49 (pass 1, +819.99) -> 7,499.49 (pass 3). Between pass 2 and 3 the 25 x494
  ask disappeared, volume and OI both rose exactly 494.00, and last price went 0.21 -> 0.25: about 494 contracts
  printed at 25, against a relaxed ladder fair of 20.5 (strict rule: no anchor). A rich-side taker did show up.
- Core 0.2 exact: 8,591.93 at eve -> 8,863.94 (pass 1) -> 8,963.94 (pass 2). Between pass 1 and 2 the 43 x100 ask
  disappeared, volume and OI rose 100.00 and last went 0.42 -> 0.43: about 100 contracts lifted at 43 against fair
  39 (+4c).
- No change across the three passes or since eve: core 0.3 (8,373.03), core YoY 2.8 (6,769.09). YoY 3.7 rose
  8,782.32 -> 8,793.01 since eve and not during the set.
- These two lifts are the first direct evidence in this log of the "retail taker pays the rich exact ask"
  counterparty; both were on rich sell-side buckets, both 4-4.5c over the ladder mid-fair.

**Findings.**
1. The 210 s fair statistic is again 0c (n = 20), now in the release-morning window, but the morning sample has a
   failure mode the night sets did not: the headline anchor rung widened to 3c, which under the rule removes the
   anchor rather than moving it. The kill gate measures fair moves only; it should also report the share of ticks on
   which an anchor is lost (here 2 of 12 bucket-anchors in passes 2-3).
2. Persistence vs eve: 1 of 5 eve episodes persisted as an episode (core 0.2, narrowed +6.5 to +3); MoM -0.2 was still
   +3 in pass 1 before its anchor went; core 0.3, YoY 3.7 and core YoY 2.8 closed; two new episodes appeared (core
   YoY 2.9 rich, core YoY 3.0 cheap).
3. How the gaps closed matters for the hypothesis. Core 0.3 and YoY 3.7 closed because the deep ladder moved toward
   the thin book, core 0.2 narrowed the same way, and only core YoY 2.8 closed because the thin book moved. The
   "deep book is right, thin book lags" premise held in 1 of 4 overnight closes. One release is too small to conclude,
   but the post-print markout (Kill 2) is now the decisive test, and it can be scored today from the pass-3 quotes.
4. Fill evidence improved: two rich asks were lifted this morning (about 494 lots at 25 on MoM -0.2 and 100 at 43 on
   core 0.2), both 4-4.5c above the ladder mid-fair.
5. Structure: no crossed or locked books inside a pair; exact-series rules still one line with empty
   rules_secondary; closes unchanged (KXCPICORE, KXCPICOREYOY 13:25Z; KXCPI, KXCPIYOY and all four exact series
   13:29Z). Tail oddities, outside the fair band: KXCPI-26NOV-T0.5 is 1/2 while T0.2-T0.4 are -/1, and
   KXCPICOREYOY-26NOV-T3.2 is 1/2 while T3.1 is -/1 (bid of the higher strike equals the ask of the lower; not a
   cross).
6. Toward Kill 1, counted per the PM ruling (a bucket counts at most once per release): this set adds 2 new distinct
   buckets (core YoY 2.9, core YoY 3.0); core 0.2 was already counted. The Dec 10 release now has **8 distinct
   bucket-episodes** (headline MoM -0.2, core 0.2, core 0.3, YoY 3.6, YoY 3.7, core YoY 2.8, core YoY 2.9, core YoY
   3.0). Two of the three morning episodes sit exactly on the 3c threshold and the third (core YoY 3.0) is a 10-lot
   touch. The gate still spans three releases; status stays open.
7. The frozen pre-print ladders, bucket probabilities and combo books for scoring after 13:30Z are in
   `pods/P5/research/2026-12-10-nov-cpi-preprint.md` (pass-3 data, 11:36:55Z).

## Post-print score - Dec 10 release (P5 researcher, 2026-12-10T15:18Z)
Outcome (Kalshi finalized `result`): headline MoM -0.1, core MoM 0.2, YoY 3.7, core YoY 2.9. The hard kill was
not triggered (every exact bucket settled consistently with its ladder rungs). Of the 8 distinct buckets, the thin
exact book was closer on 5 (core 0.2, core 0.3, YoY 3.7, core YoY 2.9, core YoY 3.0) and the ladder on 3 (MoM -0.2,
YoY 3.6, core YoY 2.8). Over all 11 logged episodes, Brier was 2.068 exact vs 2.278 ladder and log 6.105 vs 6.520.
A one-lot rich-side maker at the exact touch, before fees, would have made -1c (Dec 9 set), -95c (eve) and -123c
(morning); -131c on the 8 distinct buckets. On the full 11:37Z 17-row table it is a tie (Brier 1.652 exact vs
1.668 ladder): the ladder is better on headline, the exact book on core. One release, about 4 independent outcomes,
about 1 sigma: this contradicts "deep ladder right, thin book lags" but does not decide it. Kill 1 count unchanged
(8). Details: `pods/P5/research/2026-12-10-nov-cpi-preprint.md`, "Scoring after the print".
