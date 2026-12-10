# P4 zero-fill funnels: P4-01, P4-03, P4-04, P4-05 (researcher for PM P4, 2026-12-10 ~18:45 UTC)

The question: four bots have 0 fills since they were born (2026-12-09 01:56Z). The Referee's idle rule (5 days, no
positions or orders) retires all four at **2026-12-14 01:56Z**, which is before the W51 Monday evolution. For each
bot: keep, retire, or a one-parameter mutant.

**Method.** I wrote `research/zerofill_replay.py <scratch> <01|03|04|05> ['{param overrides}']`, following the
tailno_replay pattern. It replays 80 snapshot frames from Dec 9 02:07Z to Dec 10 18:21Z. Frame 01:36 is dropped
because no data commit precedes it. Each frame gets the `cache/ext.json` of the latest of the 461 data commits at
or before it. The newest feed fetch was 113 s before the frame it was used in, so nothing comes from the future.

How the replay is kept faithful:
- **Same orders as the bot.** Each funnel follows on_tick's filter order with the module's own helpers and PARAMS.
  Every frame is also run through the bot's **real `on_tick`** in an engine `Context` (account = the live alloc,
  so equity is $1,250 for P4-01/04 and $5,000 for P4-03/05). **Funnel and on_tick agreed on 9/9 runs × 80 frames,
  with 0 mismatches.**
- **Same memory as the live bot.** P4-03's running-min memory is carried across every data commit using its own
  `running_low()`. At the end of the replay it equals the live bot's memory in `data/accounts/P4-03.json` for
  **7/7 cities**.
- **Fees.** Taker fees use engine/fees.py: ceil(0.07·q·p(1−p)) to the cent, with multiplier 1. KXHIGH/KXLOW
  makers pay no fee, but every one of these four bots is a taker.
- **Outcomes.** Results come from `data/meta/settled.json`, then nws_obs_forward (KXHIGH Dec 9 settled bucket, LAX
  decided). For 11 Dec 9 markets I read Kalshi's `result` with the public `get_market` tool and saved them in
  `research/zerofill_results.json`.

**Caveats.**
1. Snapshots run every 30 min, while fast ticks were ~6 min apart (375 ticks). PASS counts under relaxed
   parameters are therefore lower bounds. At live parameters the live record is the full-resolution check: 0
   orders, 0 rejects and 0 errors on all four bots.
2. Snapshots keep only markets with vol24 > 0. The live view keeps every quoted market in P4's series (they are on
   the priority list), so the universe counts below are lower bounds.
3. **Replay artifact found and corrected:** `engine/runner._compact` drops `nbs`/`nas` from snapshots. I restore
   them the way `adapters/kalshi.normalise` sets them (nas = ybs, nbs = yas). Without this, every NO-ask depth
   reads 0. `tailno_replay.py` builds `nbs` from snapshots too (`quote_for` line 138 uses it), so it may need the
   same fix.

## P4-01 bucket-sum basket — verdict: **RETIRE** (confidence: high)

| Stage (ladder-frames, KXHIGH* incl. KXHIGHT*) | live (min_px 0.02) | mutant min_px 0.01 |
|---|---|---|
| Ladders seen / in scope (≥ 2 legs, mutually exclusive) | 1,662 / 1,424 | 1,662 / 1,424 |
| NO-basket: < 2 legs with yb ≥ min_px and size ≥ 2 | 655 | 578 |
| NO-basket: net per unit < min_profit (after fees, at the feasible q) | 769 | 846 |
| YES-basket: strikes do not tile the line | 513 | 513 |
| YES-basket: some leg ya < min_px or yas < 2 | 906 | 468 |
| YES-basket: net per unit < min_profit | 5 | 443 |
| **PASS** | **0** | **0** |

The binding constraint is the **fee wall**, and no parameter moves it. Taker fees on a basket come to about
0.07·Σp(1−p) per unit: 4.2–4.7c at q = 100 and 7–8c at q = 1, because of the cent ceilings. The largest
dislocations seen were:
- **NO-basket:** +4.0c gross on 900 ladder-frames (53 frames > 0, 9 frames > 3c).
- **YES-basket:** +3.0c gross on 676 complete ladders (25 frames > 0, 3 frames > 3c).

Even with no min_px floor and unlimited size, **0 frames are net-positive**. Excluding a degenerate decided ladder
(KXHIGHTSEA, 0 gross), the best NO-basket net is −0.66c and the best YES-basket net is −1.24c.

Arithmetic on the best NO-basket frame, KXHIGHAUS-26DEC09 at 09:46Z:
- The YES bids are 0.48, 0.35, 0.15, 0.05 and 0.01. Buying NO on all five costs 3.96 and pays 4, so the gross
  edge is +0.040 per unit.
- Fees are $0.07 at q = 1, $0.48 at q = 10 and $4.66 at q = 100, giving a net of **−3.0c, −0.8c and −0.66c** per
  unit.
- The bot itself could not take it anyway: the B67.5 leg showed only 1.00 contract and the 0.01 leg is below
  min_px.

Arithmetic on the best YES-basket frame, KXHIGHDEN-26DEC09 at 09:16Z: the six asks sum to 0.97, so the gross edge
is +0.030. Fees at q = 100 are 4.24c, leaving **−1.24c** net.

The mutant min_px 0.01 makes 443 ladder-frames eligible for a YES-basket. The best of them nets −1.8c at q = 5.
To pass, the bot needs a dislocation of about 4.5c or more on top of book, with at least 2 contracts showing on
every leg. That never happened in 1,424 ladder-frames.

## P4-03 KXLOW running min — verdict: **RETIRE** (let the idle rule do it; no mutant) (confidence: medium-high)

**KXLOWT is in the universe.** All 7 cities are in `config/fund.json` series_by_pod[P4] (priority-fetched). In
the snapshots: AUS 23, CHI 21, DEN 24, LAX 24, MIA 20, NYC 24, PHIL 24 distinct markets, each over 4 city-days.

| Stage | live (buffer_f 1) | mutant buffer_f 0 |
|---|---|---|
| Ladder-frames seen / inside LST day | 881 / 588 | 881 / 588 |
| Obs feed present / ≥ 2 readings (running low exists) | 588 / 553 | 588 / 553 |
| Market-frames in day with a low | 3,299 | 3,299 |
| Not decided | 3,053 | 2,886 |
| Decided (all dead → NO; 0 low-tail YES) | 246 (12 mkts) | 413 (16 mkts) |
| No YES bid on the decided market (nothing to take) | **246** | 409 |
| NO ask > max_px 0.97 / conflict (opp bid > 0.25) / qty < 1 | 0 / 0 / 0 | 2 / 1 / 1 |
| **PASS** | **0** | **0** |

The binding constraint is the **market**: no dead KXLOW bracket showed any YES bid at the live buffer (246 of
246). Relaxing buffer_f to 0 surfaces exactly one real mispricing, KXLOWTCHI-26DEC09-B31.5, at 05:18–05:48 CST:
- The running low was 30F. The market still bid YES 0.26 then 0.22, so the NO ask was 0.74 then 0.78.
- At 0.74 the conflict guard (opponent bid > 0.25) blocked it. At 0.78 the YES bid showed only 1.06 contracts,
  so qty = int(0.5 × 1.06) = 0.
- It settled NO, so the trade would have made **+24.7c per contract**, on less than 1 contract.

All decided calls were correct where settled: 8/8 at buffer 1 and 10/10 at buffer 0. **buffer_f 0 is unsafe by
construction, though.** 79–84% of station readings are whole °C (every station except NYC, which is 17%). A whole
°C reading spans about ±0.9F, so the settled low can sit 1F away from the converted reading. Not recommended.

## P4-04 pre-dawn window floor — verdict: **KEEP** to the idle rule; no mutant (confidence: low, n = 0 window days)

| Stage (ladder-frames) | live (flag_gap_f 1) | flag_gap_f 5 | flag off (99) |
|---|---|---|---|
| In act window (LST day start − 6 h to + 6 h) | 308 | 308 | 308 |
| Not a window day | 302 | 227 | 0 |
| Flagged / market-frames | 6 / 36 | 81 / 486 | 308 / 1,848 |
| Open upper tail / bracket not below floor (u + 0.5 ≥ floor) | 6 / 30 | 81 / 405 | 308 / 1,540 |
| **PASS** | **0** | **0** | **0** |

The binding constraint is the **weather**. Dec 9 and 10 had no pre-dawn-warm day: across 13 of the 14 city-days
the night max ran 4–13F below the day max. The exception, CHI Dec 10 at +0F, is the evening case below. Even with the flag switched off, the lowest bracket top sits at least
+3.5F above the floor (median +11.5F), and those brackets are already priced NO 0.97–0.99, above max_no_px 0.95.
No single parameter would have traded.

Design finding (not a parameter): the only flagged city-day, CHI Dec 10, was flagged on **evening** hours (40F
after 19 LST, while pre-dawn was 35F). The floor uses pre-dawn hours only, so the flag fired on warmth that the
floor cannot use.

The **forecast outlook** below is current NWS data, not look-ahead. Each figure is the pre-dawn max minus the day
max:
- **CHI Dec 13: +3F.** This is a genuine window day, and its act window ends Dec 13 12:00Z, before the idle cut.
- MIA Dec 11: +1F.
- DEN Dec 12: −1F (flagged).
- NY and PHIL Dec 15: +4F, but that is after the idle cut.

The bot gets one real test before the rule rules. If it does not trade then, accept idle retirement.

## P4-05 station floor (KXHIGH dead brackets) — verdict: **RETIRE** (accept idle); mutant buffer_f 1→0 not recommended (confidence: medium)

| Stage | live (buffer_f 1) | mutant buffer_f 0 |
|---|---|---|
| Ladder-frames seen / in window (LST day to end + 3 h) | 896 / 588 | 896 / 588 |
| Obs feed present / ≥ 2 readings (station max exists) | 588 / 553 | 588 / 553 |
| Market-frames with a max / not dead | 3,311 / 2,885 | 3,311 / 2,777 |
| Dead | 426 (29 mkts) | 534 (37 mkts) |
| No YES bid (no NO ask to take) | **426** | 533 |
| **PASS** | **0** | **1** (KXHIGHPHIL-26DEC09-B50.5) |

The binding constraint is again the market: 0 of 426 dead market-frames had a YES bid. Duty-cycle doc check: that
doc's "0/67 had YES bid ≥ 2c" understated it, because none had any YES bid at all.

At buffer_f 0 the bot buys one trade: PHIL B50.5 at 19:57Z (station max 52F), NO at 0.97 × 15. It settled NO
(winner B52.5) and made **+2.73c per contract net of the 0.27c fee, +$0.41**. All 17 Dec 9 decided calls were
correct at buffer 0, and 15/15 at buffer 1.

That is n = 1 for $0.41 of upside, against a −$0.97 per contract loss if a whole-°C reading (79% of PHL's
readings) rounds 1F above the CLI max. The +EV is not shown, and the buffer exists for exactly this case.

## Summary for the PM

| Bot | PASS live | Binding filter | Best one-param relaxation | Recommendation |
|---|---|---|---|---|
| P4-01 | 0 / 1,424 ladder-frames | fee wall (~4.5c/unit) vs max dislocation 4.0c | min_px 0.02→0.01: 0 PASS, best net −1.8c | retire |
| P4-03 | 0 / 3,299 mkt-frames | no YES bid on dead brackets (246/246) | buffer_f 1→0: 0 PASS (one +24.7c miss at 1 ct) | retire (idle) |
| P4-04 | 0 / 308 ev-frames | no window day; floor ≥ 3.5F below every bracket | flag_gap_f 1→5 or off: 0 PASS | keep to idle; CHI Dec 13 is its test |
| P4-05 | 0 / 3,311 mkt-frames | no YES bid on dead brackets (426/426) | buffer_f 1→0: 1 PASS, won +$0.41 (n = 1, unsafe) | retire (idle) |

**On sample size.** This is 2 days, 14 city-days per series and 30-minute frames. The P4-03 and P4-05 "no YES bid"
finding is the most solid: it holds across every frame, and the live fast ticks agree. P4-04's verdict rests on
zero relevant weather days.
