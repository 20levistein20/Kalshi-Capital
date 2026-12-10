# P2 maker census: where can a passive post-only maker earn on maker-fee-free Kalshi series?

*2026-12-10, P2 researcher (Opus), for PM Dev Ranganathan. Read-only on `data/`. Every figure below was computed by
`pods/P2/research/maker_census.py` or `pods/P2/research/nba1h_fair_check.py` on the snapshots named here. A figure marked
"est." is a model estimate.*

**Bottom line.** I found no maker-free series where a passive touch maker clearly earns under the engine's fill model in
this sample. Most of the mid-price flow is in-play sports, and it picks off resting quotes by 7–15c a fill. Pre-game and
other pre-reveal flow scores about zero: the half-spread is roughly cancelled by adverse selection. The best candidate is
narrow: a **pre-game NBA 1st-half (and 1st-quarter) winner maker (KXNBA1H / KXNBA1Q), priced from the KXNBAGAME line**.
Its markout is +1.75c (h2, n 59 fills, 6 events), it has an independent fair that tracks the market within about 1c, and
its flow is thin. My recommendation is to replay it, not seat it (§6).

## 1. Data and method
- **Snaps.** 53 engine snaps from 2026-12-09 01:36Z to 2026-12-10 04:07Z, covering **26.5 h**. They give 52 windows, each
  30–32 min long (all ≤ 45 min).
  - The snaps are compact: top of book, `vol`, `last` and `exp`. They carry no prints and no depth.
  - Coverage is filtered. Non-mandate markets need vol24 ≥ 25 and a spread ≤ 25c, and only the top 900 by vol24 are kept
    (`engine/adapters/kalshi.py` `_finish`). Thin markets are therefore missing, and the census is biased toward flow.
- **Maker-free.** I used the engine's own test: `fee[2] == 0`. That means the series' GET /series `fee_type` has no
  "maker" in it **and** the series is not in `config/fund.json` `fees.maker_series` (`engine/fetch.py`, `kalshi.normalise`).
  - The snapshot flag and the cache rule disagree 0 times.
  - KXNEWOUTBREAK is missing from the cache, so I excluded it.
  - Of the 17,773 series in the cache, 160 are `quadratic_with_maker_fees` and 3 are combo-maker.
- **Engine fill model** (`engine/broker.py` `process_resting`):
  - A post-only order rests behind the size displayed at its price (`q_ahead`).
  - Only real trade **prints** that carry a taker side fill it. Prints at its price first consume `q_ahead` at
    `execution.maker_print_fraction` = 0.5, and the rest fill the order at 0.5 per print. Prints through its price fill it
    directly at 0.5.
  - Snaps carry no prints, so the census approximates this as follows:
    - *Join-touch* (25 lots): fills `min(25, 0.5·Δvol − touch size)` when the window's last print is at or through our
      side (side rule as in the P5 census).
    - *1c-inside* (spread ≥ 2c, first in queue): fills `min(25, 0.5·Δvol)` when `last` ≤ bid + 1c (or ≥ ask − 1c).
    - Quotes are placed only at 6–94c.
- **Markout** (cents per contract, maker P&L): h1 = mid at the next snap (~+30 min after the quote, ~+15 min after the
  average fill); h2 = mid one snap later (~+60 min).
  - If the market has vanished and its result is known, the result is used. Otherwise the fill is counted as "lost"; a high
    lost share means the flow came just before the reveal.
  - SE is event-clustered (CR1).
- **Two filters a bot can compute without look-ahead:**
  - *calm*: the mid moved ≤ 2c in each of the two windows before the quote.
  - *hours-to-exp*: `exp − t`.
  - I changed the method here: the brief asked for hours-to-close, but sports `close` is about a week after the game, and
    markets close early once the outcome is known. For NBA, tip ≈ exp − 3 h (NOTES 12-09).
- **Tape check.** The recorder's real tape (`data/episodes/*/steps.jsonl.gz`, with taker side) covers about 15 maker-free
  series. On those market-windows I ran the **exact** broker logic on the real prints and compared it with the snap
  approximation.

### Calibration: the snap model is pessimistic
| tape-covered join-touch quotes | snap-model fill markout h1 | exact engine fill markout on real prints, h1 |
|---|---|---|
| all 15 series | −5.12c (n 734 / 99 ev, se 0.80) | **−2.89c** (n 729 / 85 ev, se 0.52) |
| KXHIGHLAX / AUS / NY / DEN | −2.4 / −4.3 / −3.3 / −3.3 | −0.9 / −0.7 / −1.9 / −2.0 |
| KXBTC / KXBTCD | −8.4 / −13.1 | −3.7 / −4.8 |
| KXEARNINGSMENTIONCOST | +0.36 | +0.84 |
| KXTSAD | +3.2 | +3.5 (n 5) |

The snap model credits a fill only when the window's *last* print sits at or through our level. That selects windows where
the price moved against the quote. As a result, **absolute snap markouts understate the engine's by about 1–3c on calm
1c books, and by more on fast books.** I use the snap markouts only to rank series and compare regimes, not as a P&L
estimate.

## 2. Census: top 25 maker-free series by flow at 6–94c (excluding what P2 already quotes or has ruled out)
All figures cover 26.5 h. "c/h" is contracts per hour; "any-flow" is the share of market-windows with Δvol > 0; "tmpl" is
the share of windows with a spread ≥ 15c and no flow; "h-to-exp" gives the two largest buckets of 6–94c flow; "side" is
bid / ask / inside by last print.

| series | cat | mkts | ev | c/h 6–94c | c/h all | any-flow | spr p50 | touch b/a p50 | tmpl | flow by h-to-exp | side b/a/in | mandate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXITFWMATCH | Sports | 251 | 130 | 967,108 | 1,227,681 | 94% | 1 | 599/583 | 0% | 1–6h 35%, <1h 33% | 47/53/1 | – |
| KXITFMATCH | Sports | 228 | 125 | 723,710 | 1,156,063 | 75% | 1 | 214/325 | 0% | 1–6h 43%, <1h 17% | 43/56/1 | – |
| KXATPCHALLENGERMATCH | Sports | 73 | 41 | 584,576 | 770,744 | 86% | 1 | 772/1,305 | 0% | 1–6h 70%, <1h 18% | 50/50/0 | – |
| KXTIME | Entertainment | 54 | 1 | 352,308 | 629,258 | 42% | 1 | 2,449/1,796 | 0% | >10d 100% | 43/54/3 | P7 |
| KXUCLTOTAL | Sports | 57 | 9 | 119,081 | 150,312 | 66% | 1 | 14,468/24,673 | 0% | 1–6h 95% | 60/39/0 | – |
| KXDIMAYORGAME | Sports | 12 | 4 | 92,017 | 100,075 | 78% | 1 | 3,301/3,790 | 0% | 1–6h 100% | 55/45/0 | – |
| KXNHLTOTAL | Sports | 191 | 28 | 83,296 | 112,292 | 35% | 1 | 279/528 | 0% | 1–6h 83% | 42/58/0 | P6 |
| KXNBAPTS | Sports | 266 | 13 | 73,478 | 105,206 | 39% | 2 | 24/76 | 0% | 1–6h 83% | 49/50/1 | P6 |
| KXT20MATCH | Sports | 21 | 11 | 72,573 | 118,553 | 84% | 1 | 48/293 | 0% | 1–6h 98% | 48/46/6 | – |
| KXNCAAWBTOTAL | Sports | 522 | 46 | 67,701 | 83,203 | 37% | 5 | 10/10 | 4% | 1–6h 93% | 46/44/10 | P6 |
| KXCS2GAME | Sports | 38 | 19 | 65,862 | 79,282 | 89% | 1 | 193/456 | 0% | 1–6h 93% | 44/55/0 | – |
| KXNHLSPREAD | Sports | 138 | 27 | 64,560 | 78,287 | 34% | 2 | 349/452 | 0% | 1–6h 86% | 30/69/0 | P6 |
| KXNCAAWBSPREAD | Sports | 407 | 47 | 48,629 | 58,638 | 32% | 6 | 10/13 | 4% | 1–6h 92% | 49/45/6 | P6 |
| KXNCAAMB1HSPREAD | Sports | 95 | 14 | 44,867 | 50,307 | 46% | 2 | 130/92 | 0% | 1–6h 100% | 50/41/10 | P6 |
| KXLIGAFGAME | Sports | 8 | 3 | 44,248 | 45,360 | 100% | 1 | 437/1,352 | 0% | 1–6h 100% | 46/54/0 | – |
| KXODIMATCH | Sports | 7 | 4 | 39,611 | 47,261 | 95% | 1 | 64/129 | 0% | 1–6h 80% | 47/52/1 | – |
| KXUCLSPREAD | Sports | 35 | 9 | 39,507 | 55,231 | 77% | 1 | 14,626/18,879 | 0% | 1–6h 90% | 39/60/0 | – |
| KXUCLBTTS | Sports | 9 | 9 | 37,963 | 42,173 | 90% | 1 | 13,501/24,007 | 0% | 1–6h 83% | 56/44/0 | – |
| KXUCLGOAL | Sports | 58 | 8 | 30,909 | 47,348 | 94% | 1 | 187/2,150 | 0% | 1–6h 100% | 61/39/0 | – |
| KXNCAAFNEXTCOACH | Sports | 19 | 1 | 29,199 | 44,255 | 40% | 1 | 15,985/15,752 | 0% | >10d 100% | 23/71/6 | – |
| KXNCAAMB1HTOTAL | Sports | 118 | 14 | 26,983 | 34,576 | 28% | 3 | 45/49 | 9% | 1–6h 99% | 70/29/1 | P6 |
| KXINTLFRIENDLYGAME | Sports | 3 | 1 | 23,621 | 54,865 | 75% | 1 | 2,335/7,003 | 0% | 1–6h 98% | 12/88/0 | – |
| KXUCLSCORE | Sports | 92 | 9 | 21,827 | 39,503 | 57% | 1 | 7,208/15,257 | 0% | 1–6h 88% | 22/78/0 | – |
| KXRT | Entertainment | 101 | 10 | 21,137 | 44,418 | 25% | 1 | 3,539/7,705 | 0% | >10d 90% | 42/52/6 | P7 |
| KXJENSENOUT | Financials | 4 | 1 | 20,649 | 20,649 | 86% | 1 | 1,001/2,149 | 0% | >10d 100% | 76/23/1 | – |

Maker-free mid-price flow is overwhelmingly **in-play sports**: tennis (ITF/Challenger), cricket, football, esports, NHL
and college lines. It trades in the last 1–6 h before `exp`, which is during the match. Outside sports, the big flow came
from news-driven one-offs (Time Person of the Year announced in-sample, the Michigan coach search, Jensen).

## 3. Fill-conditional markouts (snap model, cents per contract; mean, then median / clustered se / n fills / events)
| series | join fills/d | join h2 | 1c-in fills/d | 1c-in h2 | calm fills/d | calm h2 | calm & ≥6h-to-exp h2 | lost (join/in) |
|---|---|---|---|---|---|---|---|---|
| KXITFWMATCH | 495 | −7.94 (−2.0 / 1.52 / 355 / 88) | 198 | −5.21 (1.87 / 162 / 62) | 80 | −1.54 (0.81 / 80 / 18) | +0.22 (n 9) | 0.27/0.16 |
| KXITFMATCH | 396 | −10.10 (1.63 / 271 / 68) | 186 | −5.23 (1.82 / 149 / 55) | 102 | +1.35 (2.00 / 99 / 27) | −0.20 (n 15) | 0.27/0.18 |
| KXATPCHALLENGERMATCH | 168 | −4.86 (2.29 / 134 / 28) | 43 | −0.94 (1.99 / 44 / 16) | 82 | −4.22 (1.50 / 87 / 19) | −0.26 (n 23) | 0.24/0.06 |
| KXTIME | 224 | −2.64 (– / 228 / 1) | 177 | −2.09 (– / 185 / 1) | 219 | −1.56 (1 event) | −1.56 | 0/0 |
| KXUCLTOTAL | 62 | −11.68 (3.01 / 46 / 9) | 24 | −6.42 (4.71 / 24 / 8) | 36 | −2.88 (1.28 / 38 / 8) | −0.17 (n 27 / 8) | 0.20/0.07 |
| KXNHLTOTAL | 165 | −10.10 (3.56 / 108 / 12) | 62 | −8.28 (4.04 / 56 / 16) | 83 | −5.90 (2.53 / 84 / 12) | −0.14 (n 48 / 11) | 0.23/0.04 |
| KXNBAPTS | 229 | −7.75 (1.44 / 155 / 11) | 213 | −4.08 (1.76 / 161 / 11) | 79 | −5.76 (3.22 / 68 / 10) | −0.04 (n 34 / 9) | 0.22/0.14 |
| KXT20MATCH | 71 | +0.10 (1.80 / 64 / 7) | 58 | +1.27 (1.69 / 55 / 8) | 49 | −1.56 (1.08 / 54 / 6) | −0.02 (n 30 / 4) | 0.11/0.08 |
| KXNCAAWBTOTAL | 676 | −10.72 (1.72 / 437 / 43) | 726 | −9.08 (1.39 / 497 / 43) | 281 | −2.50 (1.41 / 310 / 38) | −2.63 (n 89 / 24) | 0.27/0.25 |
| KXCS2GAME | 144 | −9.70 (2.18 / 106 / 16) | 81 | −8.69 (3.15 / 59 / 15) | 20 | −2.38 (n 21 / 4) | −0.50 (n 7) | 0.19/0.20 |
| KXNHLSPREAD | 138 | −8.78 (1.82 / 97 / 13) | 72 | −0.89 (1.21 / 73 / 19) | 95 | −2.03 (1.19 / 102 / 15) | −0.03 (n 59 / 13) | 0.21/0.03 |
| KXNCAAWBSPREAD | 626 | −4.70 (1.31 / 455 / 39) | 769 | −3.84 (1.09 / 593 / 42) | 404 | −2.30 (1.11 / 435 / 37) | −0.61 (n 133 / 26) | 0.24/0.21 |
| KXNCAAMB1HSPREAD | 108 | −0.43 (2.48 / 57 / 11) | 124 | +0.76 (1.46 / 78 / 9) | 114 | +1.28 (2.02 / 90 / 8) | +0.20 (n 22 / 5) | 0.41/0.32 |
| KXUCLSPREAD | 36 | −6.58 (2.06 / 31 / 7) | 27 | −0.63 (0.61 / 30 / 5) | 38 | −1.55 (0.70 / 42 / 4) | +0.02 (n 31 / 4) | 0.20/0.00 |
| KXRT | 180 | −2.23 (0.34 / 194 / 6) | 419 | −1.07 (0.34 / 455 / 8) | 376 | −1.08 (0.45 / 408 / 7) | −1.08 | 0/0 |
| KXJENSENOUT | 43 | −0.64 (1 ev) | 12 | +0.27 (1 ev) | 45 | −0.65 (1 ev) | −0.65 | 0/0 |

The full 25-row table, along with sections C–H, is printed by the script.

**Pooled by category × hours-to-exp** (join + 1c-inside; not P2-done; h2; event-clustered se):

| cell | fills/d (est.) | h2 | calm h2 |
|---|---|---|---|
| Sports, <1 h | 1,075 | −6.81 (se 1.58, n 475 / 89 ev) | −1.00 |
| Sports, 1–6 h (in-play and tip window) | 7,523 | **−7.68** (se 0.53, n 4,864 / 564 ev) | −4.22 (se 0.71) |
| Sports, 6–24 h (game day, pre-tip) | 977 | −0.59 (se 0.29, n 1,043 / 217 ev) | −0.53 (se 0.32) |
| Sports, 1–3 d | 558 | **+0.19** (se 0.13, n 571 / 90 ev) | +0.32 (se 0.17, n 363 / 70) |
| Sports, 3–10 d | 449 | −0.45 (se 0.29, n 469 / 48 ev) | +0.41 (se 0.25, n 287 / 39) |
| Weather, 1–3 d (KXHIGHT\*, KXLOWT\*, KXRAIN) | 872 | −2.80 (se 0.56, n 912 / 25 ev) | −1.07 (se 0.44) |
| Entertainment, >10 d | 1,704 | −1.18 (se 0.31, n 1,801 / 79 ev) | −0.74 (se 0.20) |
| Politics, >10 d | 295 | −1.21 (se 0.86) | −1.26 |
| Crypto, <1 h | 278 | −11.93 (se 2.24) | – |

**Pooled by spread at quote, fills ≥ 24 h before exp, calm only:**

| spread | quote | calm h2 | median half-spread |
|---|---|---|---|
| 1c | join | −0.91c (se 0.17, n 873) | 0.5c |
| 2c | 1c-inside | −0.75c (se 0.09, n 1,128) | 1.0c |
| 3–4c | 1c-inside | −0.42c (se 0.14, n 776) | 1.5c |
| 5–9c | 1c-inside | +0.32c (se 0.26, n 330 / 118 ev) | 3.0c |
| 10c+ | 1c-inside | +1.41c (se 1.06, n 44 / 24 ev) | 6.5c |

Adverse selection costs about 1.5–2c on the snap model even pre-reveal; the tape check says about 1–3c of that is
model pessimism. A touch maker without a better fair than the market earns about 0 on a 1–4c book. Only wide books leave
room, and those are where the "template" and "fair-from-the-book" lessons apply.

**Settlement markouts** are sparse: results are known only for markets the fund touched (481 + episodes). ITF join +0.2c
(n 29 / 4 ev), ITF men −30.9c (n 7 / 1 ev), KXNCAAWBGAME −2.8c (n 115 / 10 ev), KXBTC −11.3c (n 76 / 23 ev). There is too
little to use beyond confirming the sign on crypto.

## 4. Calibration: what P2 already quotes or has ruled out (snap model, h2, calm)
| series | calm fills/d | calm h2 | tape-exact h1 | consistent with what P2 found |
|---|---|---|---|---|
| KXHIGHLAX / NY / CHI / AUS / DEN / MIA / PHIL | 24–87 | −0.7 to −2.9 | −0.7 to −2.1 | weather makers lose slightly at +1 h; settlement is their real test |
| KXTSAD | 21 | **+2.71** (se 0.95, n 21 / 2 ev) | +3.5 (n 5) | P2-04 TSA ladder: positive, tiny flow (32 c/h) |
| KXTSAW | 21 | −1.91 (1 ev) | +1.5 (n 2) | – |
| KXEARNINGSMENTIONCOST / CIEN / CHWY | 27–134 | +0.73 / +0.45 / −0.75 (1 ev each) | +0.84 / +0.58 / −1.47 | P2-03's field; the single-call risk shows at settlement (CHWY −21c) |
| KXNCAAWBGAME | 513 | −0.06 (se 0.09, n 382 / 53 ev) | – | matches the MAKER-005 "marginal" bench verdict |
| KXBTCD / KXETHD | 61 / 25 | −4.33 / −2.70 | −4.8 / −8.5 | crypto tails picked off (LESSONS CRYPTOVOL-002) |
| KXINXU / KXNASDAQ100U | 60 / 40 | −0.45 / −0.57 | n<10 | index tails: the edge is at settlement, not at +1 h |

The method reproduces what P2 already learned: TSA and mention books are the only positive cells, weather is slightly
negative at +1 h, crypto is picked off, and WCBB pre-game sits at about 0. That is why I trust its ranking.

## 5. Mechanism notes on the top candidates
1. **In-play tennis, cricket and football (KXITFWMATCH, KXITFMATCH, KXATPCHALLENGERMATCH, KXT20MATCH, KXUCL\*).** The
   takers are live bettors with a point-by-point feed; the reveal is continuous. The markets close early when the match
   ends.
   - *Live check:* KXITFWMATCH-26DEC09SATTSA-SAT was 0.69/0.70 with 13.8k/22.2k at the touch in the 04:07Z snap.
     `get_market` at 04:36Z shows `close_time` 04:15:48Z, `result` yes, 498k contracts in 24 h, and an empty book. A
     resting 0.70 offer lost 30c within 8 minutes.
   - Pre-match (≥ 6 h to exp, calm), these markets show about 0 (+0.22, −0.20, −0.26c; n 9–23).
   - *Live check:* the pre-match book KXITFWMATCH-26DEC10BERCHO-BER is 0.33/0.34 with 5 lots on the YES bid and
     1,275 on the NO bid. The flow there is thin.
   - **Not for a slow-tick bot.** ctx.tick advances only on slow ticks (~15 min), so a quote cannot be pulled faster than
     a tennis point.
2. **KXTIME / KXNCAAFNEXTCOACH / KXJENSENOUT.** These are news-reveal one-offs. In-sample, KXTIME's flow spiked on the
   announcement (Dec 9 ~21:30–22:00Z, mids 0.05 → 0.01). Markouts are −0.6 to −2.6c, and every one is 1 event. There is
   no repeatable edge.
3. **KXNBA1H / KXNBA1Q (NBA 1st-half / 1st-quarter winner, maker-free; KXNBAGAME itself charges maker fees).**
   - Flow: 94% of KXNBA1H's 6–94c flow (5,359 c/h) is in the tip-to-half window. Pre-game flow is only about 6% (est.
     ~320 c/h).
   - Pre-game (1–3 d to exp), the markout is **+1.75c** h2 (se 0.75, n 59 / 6 ev) and calm **+2.20c** (se 0.87, n 47 /
     6 ev). One game (SAS@MEM, filled in the 1–6 h tip window) went −12c.
   - Books: spread p50 5c, touch 17/20 lots, template share 5%.
   - *Independent fair* (`nba1h_fair_check.py`, a priori, not fitted): fair = 0.97·Φ(Φ⁻¹(p_game)/√2), with p_game from the
     KXNBAGAME mid when that book is ≤ 2c wide, pre-tip only. Results:
     - On ≤ 2c 1H books the mid minus the fair is −0.6c (MAD 0.8c, 106 obs / 8 events).
     - On 3–7c books it is −1.3c (MAD 1.2c).
     - Wide books bracket the fair 93–100% of the time: they are LP quotes around the fair, with real prints.
   - *Live check* (04:36Z): KXNBA1H-26DEC10DETPHI-PHI was 0.58/0.59 with 35/144 at the touch (vol24 5,081). The
     KXNBAGAME PHI book was 0.65/0.66, so the fair = 0.97·Φ(0.399/√2) = **0.593**. The 1H book sits on the fair.
   - Reveal = tip (≈ exp − 3 h). Pull at tip − 60 min. Lineup and injury news is the main pre-tip risk: game-day (6–24 h)
     sports flow already shows −0.59c.
   - Caveats: one slate (Dec 10), 6–9 events, and thin pre-game flow. **KXNBA1H falls under P6's prefix mandate**
     (`series_prefixes_by_pod.P6`), but no P6 bot quotes it: p6_altline_band_maker uses KXNBA1HSPREAD/TOTAL only.
     KXNBA1Q is in no mandate.
4. **KXNFL1HFT (NFL 1H/game double result).** h2 +0.59c (se 0.25, n 55 / 10 ev), 3–10 d out, 3c spreads. Almost all of it
   is ask-side (selling YES, +0.67c), and flow is only 351 c/h. It falls under P6's prefix (KXNFL1H). This is a watch item:
   the edge looks real but too small to carry a bot alone.
5. **KXBOXING / KXBOXINGMOV** (+0.59c, n 48 / 2 ev) is a single fight weekend. **KXGGWINNER** (+0.17c, 18 ev, P7/P8) and
   **KXGAMEAWARDS** (+0.17c calm, P7/P8, the reveal is the show) belong to other pods' mandates and are too small.

## 6. Recommendation
- **Seat nothing now.** No maker-free series shows a positive pre-reveal markout with ≥ 10 events, a positive lower bound
  and flow worth a seat. The large flow is in-play sports, and the census says a resting quote there is a free option
  (−7.7c, n 4,864 / 564 events).
- **Candidate 1 (replay, then decide): `p2_nba_half_maker`.**
  - Markets: KXNBA1H + KXNBA1Q.
  - Fair: from KXNBAGAME (read-only), using the formula above. A 1Q tie rate of 6% is assumed.
  - Quotes: post-only, 1c inside only on books ≥ 3c wide, never closer than 1c to the fair, 25 lots per side, max one
    side per market.
  - Window: quote only while exp − t ≥ 4 h, and pull everything at **tip − 60 min = exp − 4 h**. Skip any game whose
    KXNBAGAME book is wider than 2c, or whose game mid moved > 3c in the last hour (news guard).
  - Prerequisites: the CIO must assign KXNBA1H (it is in P6's prefix space), and Engineering must add KXNBA1H/KXNBA1Q/
    KXNBAGAME to `universe.series_by_pod.P2`. Today these markets reach the snaps only through P6's prefix and the
    top-900 rank.
  - **Pre-registered seat rule:** replay the quote function on ≥ 5 NBA slate days of *new* snaps (after
    2026-12-10 04:07Z), with tape-exact fills where the recorder has them and the snap model otherwise. Seat only if all of
    the following hold:
    - ≥ 100 fills across ≥ 25 games;
    - the markout vs the mid 60 min later has mean ≥ +0.5c and (mean − 1 clustered SE) > 0;
    - the mean (fair − price paid) at fill is ≥ 0;
    - the settlement markout on ≥ 25 settled games is ≥ −1c;
    - 0 fills inside tip − 60 min.
  - **Kill rule (live):** retire if, after 100 fills, the markout vs the +60-min mid is < 0, or the settlement P&L is
    < −1c per contract. Also retire on any fill later than tip − 60 min, which would be a code defect. The engine's bot
    ladder applies as usual.
- **Candidate 2 (watch only):** a pre-game NFL 1H/double-result maker (KXNFL1HFT) in P6's space. Re-census after 2 NFL
  weekends; it needs ≥ 20 events at h2 ≥ +0.5c.
- **Not recommended:** in-play tennis, cricket and football (every regime ≤ −5c); news one-offs (KXTIME, coach search,
  CEO-out); KXHIGHT\*/KXLOWT\* weather extensions (−2.8c at 1–3 d, about 400 c/h); NBA player props pre-game (KXNBAPTS
  −0.39c, n 87 / 10 ev).
- **Honesty:** 26.5 h of snaps, one NBA slate, and sports-day timing (no weekend NFL in-play). The snap fill model is a
  biased approximation of the engine: about 2c pessimistic on average, and 1–3c on calm books. Settlement results exist
  for only ~5% of fills. Read every number as a ranking with wide error bars.

## 7. Rerun
```
python3 pods/P2/research/maker_census.py --top 25 --pool-detail Sports 1-3d --series KXNBA1H KXNFL1HFT KXITFWMATCH
python3 pods/P2/research/maker_census.py --json pods/P2/research/maker_census.json   # optional, ~1 MB, not committed
python3 pods/P2/research/nba1h_fair_check.py
```
